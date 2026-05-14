#!/usr/bin/env python3
"""
Extract all images from a PDF and save them to an output folder.

Usage:
    python extract_pdf_images.py input.pdf
    python extract_pdf_images.py input.pdf --output ./my_images
    python extract_pdf_images.py input.pdf --min-size 100

Dependencies:
    pip install pymupdf
"""

import fitz  # PyMuPDF
import io
import os
import sys
import argparse


def recover_image(doc, item):
    """
    Handle special cases: soft masks (/SMask) and non-RGB color spaces.
    Falls back to a direct extract if no special handling is needed.
    """
    xref = item[0]
    smask = item[1]  # xref of /SMask (transparency mask), 0 if none

    # Case 1: image has a soft mask — merge them into an RGBA PNG
    if smask > 0:
        try:
            pix_base = fitz.Pixmap(doc.extract_image(xref)["image"])
            if pix_base.alpha:
                pix_base = fitz.Pixmap(pix_base, 0)  # strip existing alpha
            mask = fitz.Pixmap(doc.extract_image(smask)["image"])
            pix = fitz.Pixmap(pix_base, mask)
            ext = "pam" if pix_base.n > 3 else "png"
            return {"ext": ext, "image": pix.tobytes(ext)}
        except Exception:
            pass  # fall through to default extraction

    # Case 2: non-standard color space — convert to RGB PNG
    if "/ColorSpace" in doc.xref_object(xref, compressed=True):
        pix = fitz.Pixmap(doc, xref)
        pix = fitz.Pixmap(fitz.csRGB, pix)
        return {"ext": "png", "image": pix.tobytes("png")}

    # Default: extract as-is, keeping the original format (jpeg, png, etc.)
    return doc.extract_image(xref)


def extract_images(pdf_path: str, output_dir: str, min_size: int = 50):
    """
    Extract all images from a PDF file.

    Args:
        pdf_path:   Path to the input PDF.
        output_dir: Directory where extracted images will be saved.
        min_size:   Minimum pixel dimension (width or height) to save an image.
                    Helps skip tiny decorative elements like bullets or icons.
    """
    if not os.path.isfile(pdf_path):
        print(f"[ERROR] File not found: {pdf_path}")
        sys.exit(1)

    os.makedirs(output_dir, exist_ok=True)

    doc = fitz.open(pdf_path)
    total_pages = doc.page_count
    seen_xrefs = set()   # avoid saving the same embedded image twice
    saved_count = 0
    skipped_count = 0

    print(f"[*] Processing '{os.path.basename(pdf_path)}' ({total_pages} pages)")
    print(f"[*] Output folder: {os.path.abspath(output_dir)}\n")

    for page_num in range(total_pages):
        page = doc.load_page(page_num)
        image_list = page.get_images(full=True)

        if not image_list:
            continue

        print(f"  Page {page_num + 1}: {len(image_list)} image(s) found")

        for img_info in image_list:
            xref = img_info[0]

            # Skip duplicates (same image reused across pages)
            if xref in seen_xrefs:
                skipped_count += 1
                continue

            seen_xrefs.add(xref)
            width, height = img_info[2], img_info[3]

            # Skip images that are too small (decorative elements, etc.)
            if min(width, height) < min_size:
                print(f"    [skip] xref={xref} too small ({width}x{height})")
                skipped_count += 1
                continue

            try:
                image_data = recover_image(doc, img_info)
                img_bytes = image_data["image"]
                img_ext = image_data["ext"]

                # Name pattern: page{page}-xref{xref}.ext
                filename = f"page{page_num + 1:04d}-xref{xref:05d}.{img_ext}"
                out_path = os.path.join(output_dir, filename)

                with open(out_path, "wb") as f:
                    f.write(img_bytes)

                saved_count += 1
                print(f"    [saved] {filename}  ({width}x{height})")

            except Exception as e:
                print(f"    [error] xref={xref}: {e}")

    doc.close()
    print(f"\n[✓] Done — {saved_count} image(s) saved, {skipped_count} skipped.")
    print(f"[✓] Output: {os.path.abspath(output_dir)}")


def main():
    parser = argparse.ArgumentParser(
        description="Extract all images from a PDF into a folder."
    )
    parser.add_argument("pdf", help="Path to the PDF file")
    parser.add_argument(
        "--output", "-o",
        default="extracted_images",
        help="Output directory (default: ./extracted_images)"
    )
    parser.add_argument(
        "--min-size", "-m",
        type=int,
        default=50,
        help="Min pixel dimension to save an image (default: 50)"
    )

    args = parser.parse_args()
    extract_images(args.pdf, args.output, args.min_size)


if __name__ == "__main__":
    main()