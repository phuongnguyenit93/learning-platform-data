# TIFF Metadata and Checking Supported Readers and Writers (Java 9+)

## Objectives

Since Java 9, the JDK includes a TIFF reader and writer via Java Image I/O and public APIs in `javax.imageio.plugins.tiff`, part of the `java.desktop` module. These APIs remain current on modern JDKs. This lesson explains TIFF structure, how to inspect readers and writers, reading and modifying metadata, inspecting multi-page files, tag/compression compatibility, and practical testing workflows.

After this lesson, you will be able to verify accurately whether a runtime has a TIFF reader/writer; distinguish "a provider registered for TIFF" from "capable of reading/writing a specific file"; work with `TIFFDirectory`, `TIFFTag`, and `TIFFField`; create a TIFF containing `ImageDescription`; and avoid losing Exif/GPS, orientation, or information from other pages.

## 1. How Are TIFF and Its Metadata Structured?

TIFF (Tagged Image File Format) can contain one or more **Image File Directories (IFDs)**. Each IFD holds **entries** associated with a tag number, type, count, and value, describing the data of an image/page and sometimes pointing to another IFD. Raster data may be stored in strips or tiles and may be compressed.

```text
TIFF
├── Header / byte order
├── IFD 0
│   ├── ImageWidth, ImageLength
│   ├── Compression, PhotometricInterpretation
│   ├── Orientation, XResolution, YResolution
│   ├── ImageDescription
│   └── Strip/Tile offsets + image data
├── IFD 1, IFD 2... if multi-page
└── Sub-IFD/extension if Exif, GPS... present
```

Common tags in `BaselineTIFFTagSet`:

| Tag number | Java constant | Contents |
| --- | --- | --- |
| 256 / 257 | `TAG_IMAGE_WIDTH` / `TAG_IMAGE_LENGTH` | Image dimensions |
| 259 | `TAG_COMPRESSION` | Image data compression type |
| 270 | `TAG_IMAGE_DESCRIPTION` | TIFF ASCII description string |
| 274 | `TAG_ORIENTATION` | Display orientation |
| 282 / 283 | `TAG_X_RESOLUTION` / `TAG_Y_RESOLUTION` | Rational resolution values |
| 296 | `TAG_RESOLUTION_UNIT` | Resolution unit |

Metadata and raster data are related but separate: reading `Orientation` does not mean the library has rotated the pixels; editing `ImageWidth` in metadata does not resize the image. A TIFF file can be valid yet require a compression scheme, pixel layout, or extension unsupported by the current reader.

## 2. Current APIs to Use

| API | Purpose |
| --- | --- |
| `ImageIO` | Discover Image I/O plug-ins, create streams, find readers/writers |
| `ImageReader` | Read dimensions, page count, `IIOMetadata`, and per-page pixels |
| `ImageWriter` | Write an image or image sequence, attach metadata |
| `ImageTypeSpecifier` | Describe an image type to check writer capabilities |
| `ImageReadParam` / `ImageWriteParam` | Configure source region, compression, quality… if supported by the provider |
| `IIOMetadata` | Metadata in provider-native or standard format |
| `TIFFDirectory` | An IFD allowing reading/writing `TIFFField` objects |
| `TIFFField` | Tag, type, count, and value data of a field |
| `TIFFTag` / `TIFFTagSet` | Tag and tag-set definitions |
| `BaselineTIFFTagSet` | Baseline TIFF tags |
| `ExifTIFFTagSet` / `ExifGPSTagSet` / `GeoTIFFTagSet` | Extension tag sets |
| `TIFFImageReadParam` | Tag-set options and reading unknown tags in compatible TIFF plugins |

`javax.imageio.plugins.tiff` starts with `javax`, but it is **not a deprecated API**; use these public classes rather than depending on internal JDK implementation classes. Java 17+ programs running on the classpath require no external libraries. With named modules, declare `requires java.desktop;`.

## 3. Detecting TIFF Read/Write Capabilities

Provider discovery APIs:

```java
Iterator<ImageReader> readers =
        ImageIO.getImageReadersByFormatName("TIFF");
Iterator<ImageWriter> writers =
        ImageIO.getImageWritersByFormatName("TIFF");
```

These two calls **only discover providers registered under that format name**; they do not prove a provider can decode every TIFF variant.

To verify more thoroughly:

- **Specific file:** open an `ImageInputStream` and call `ImageIO.getImageReaders(input)` to choose a reader based on actual data; a `.tif` or `.tiff` extension is not enough.
- **Raster type:** use `ImageIO.getImageWriters(imageType, "TIFF")` or `ImageWriterSpi.canEncodeImage(imageType)`.
- **Compression:** query `ImageWriteParam.canWriteCompressed()`; when appropriate, switch to `ImageWriteParam.MODE_EXPLICIT` and inspect `getCompressionTypes()`.
- **Multi-page:** check `writer.canWriteSequence()`; read multiple pages via `reader.getImageMetadata(i)`, `getWidth(i)`, `getHeight(i)`.
- **Metadata:** inspect `reader.getImageMetadata(i)`, `writer.getDefaultImageMetadata(...)`, and advertised metadata format names.

Seeing a compression name in `getCompressionTypes()` does not guarantee the writer supports that compression with **every** pixel type. In particular, fax compression applies to 1-bit images, and JPEG-in-TIFF has its own compatibility constraints. Verify with representative samples and read back the output.

### Java 17+ example: inspecting providers

Save as `TiffSupportCheck.java`:

```java
import java.awt.image.BufferedImage;
import java.util.Arrays;
import java.util.Iterator;
import javax.imageio.ImageIO;
import javax.imageio.ImageReader;
import javax.imageio.ImageTypeSpecifier;
import javax.imageio.ImageWriteParam;
import javax.imageio.ImageWriter;

public class TiffSupportCheck {
    public static void main(String[] args) throws Exception {
        Iterator<ImageReader> readers =
                ImageIO.getImageReadersByFormatName("TIFF");
        boolean hasReader = false;
        while (readers.hasNext()) {
            ImageReader reader = readers.next();
            try {
                hasReader = true;
                System.out.println("reader=" + reader.getClass().getName());
            } finally {
                reader.dispose();
            }
        }
        System.out.println("readerAvailable=" + hasReader);

        Iterator<ImageWriter> writers =
                ImageIO.getImageWritersByFormatName("TIFF");
        boolean hasWriter = false;
        while (writers.hasNext()) {
            ImageWriter writer = writers.next();
            try {
                hasWriter = true;
                System.out.println("writer=" + writer.getClass().getName());

                ImageTypeSpecifier rgb =
                        ImageTypeSpecifier.createFromBufferedImageType(
                                BufferedImage.TYPE_INT_RGB);
                boolean rgbSupported =
                        writer.getOriginatingProvider() != null
                        && writer.getOriginatingProvider().canEncodeImage(rgb);
                System.out.println("RGB supported=" + rgbSupported);
                System.out.println("multi-page="
                        + writer.canWriteSequence());

                ImageWriteParam param = writer.getDefaultWriteParam();
                if (param.canWriteCompressed()) {
                    param.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
                    System.out.println("compression types="
                            + Arrays.toString(param.getCompressionTypes()));
                } else {
                    System.out.println("compression not configurable");
                }
            } finally {
                writer.dispose();
            }
        }
        System.out.println("writerAvailable=" + hasWriter);
    }
}
```

Run:

```sh
javac --release 17 -encoding UTF-8 TiffSupportCheck.java
java TiffSupportCheck
```

Output depends on the providers registered on the machine, so there is no fixed list. Tested equivalently on OpenJDK 24: the built-in TIFF reader and writer are present; the writer advertises support for RGB, sequence writing, and multiple compression types. Do not hardcode implementation class names or compression ordering/names observed on one machine into production configuration.

## 4. Native TIFF Metadata and Tags

`ImageReader.getImageMetadata(0)` returns an `IIOMetadata` for page 0 if the reader supports metadata, or `null`. `TIFFDirectory.createFromMetadata(metadata)` converts a compatible TIFF metadata object into an IFD. `TIFFDirectory.getTIFFField(number)` fetches a field by tag; if the tag is absent, it returns `null`.

```java
// Illustrative: reader has setInput(...) on a TIFF and is still open.
IIOMetadata metadata = reader.getImageMetadata(0);
if (metadata != null) {
    TIFFDirectory directory = TIFFDirectory.createFromMetadata(metadata);
    TIFFField description = directory.getTIFFField(
            BaselineTIFFTagSet.TAG_IMAGE_DESCRIPTION);
    if (description != null
            && description.getType() == TIFFTag.TIFF_ASCII
            && description.getCount() > 0) {
        System.out.println(description.getAsString(0));
    }
}
```

This snippet requires a properly initialized `reader` and imports for `javax.imageio.metadata.IIOMetadata` plus the `javax.imageio.plugins.tiff` classes.

Important points:

- A field exposes `getTagNumber()`, `getType()`, `getCount()`, and its data. Use `getAsString` for TIFF ASCII, `getAsInt` for appropriate integers, and `getAsRational` for rational numbers; check type and count first.
- `TIFFDirectory.getTIFFFields()` returns only the fields of that directory. Exif/GPS tags may reside in a sub-IFD referenced from a parent field, requiring traversal of the corresponding structure.
- Do not dump large tag payloads or untrusted binary data to logs.
- `TIFFDirectory.createFromMetadata` requires a metadata format compatible with the TIFF Image I/O plugin. Passing metadata from an incompatible provider can throw `IllegalArgumentException` or `IIOInvalidTreeException`.

Two metadata format names to recognize:

| Metadata format | Meaning |
| --- | --- |
| `javax_imageio_tiff_image_1.0` | Native TIFF metadata, structured around `TIFFIFD` and `TIFFField` |
| `javax_imageio_1.0` | Generic Image I/O standard format; does not losslessly represent all TIFF-specific fields |

A `TIFFTagSet` describes how tags are interpreted; it **does not guarantee** all TIFF extensions can be read or written. For example, the public API includes `GeoTIFFTagSet` and `ExifGPSTagSet`, yet a specific reader may still not support the variant in the file you are processing.

## 5. Complete Runnable Java Example: Writing Metadata and Reading Back in Memory

This example creates a 2 × 1 RGB TIFF, attaches an `ImageDescription` tag, and reads back the written bytes to verify metadata, dimensions, page count, and pixel value. No input TIFF file or external library is required.

Save as `TiffMetadataRoundTrip.java`:

```java
import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Iterator;
import javax.imageio.IIOImage;
import javax.imageio.ImageIO;
import javax.imageio.ImageReader;
import javax.imageio.ImageTypeSpecifier;
import javax.imageio.ImageWriteParam;
import javax.imageio.ImageWriter;
import javax.imageio.metadata.IIOMetadata;
import javax.imageio.plugins.tiff.BaselineTIFFTagSet;
import javax.imageio.plugins.tiff.TIFFDirectory;
import javax.imageio.plugins.tiff.TIFFField;
import javax.imageio.plugins.tiff.TIFFTag;
import javax.imageio.stream.ImageInputStream;
import javax.imageio.stream.ImageOutputStream;

public class TiffMetadataRoundTrip {
    public static void main(String[] args) throws Exception {
        Iterator<ImageReader> knownReaders =
                ImageIO.getImageReadersByFormatName("TIFF");
        Iterator<ImageWriter> knownWriters =
                ImageIO.getImageWritersByFormatName("TIFF");
        if (!knownReaders.hasNext() || !knownWriters.hasNext()) {
            System.out.println("TIFF reader/writer not available");
            return;
        }
        ImageWriter writer = knownWriters.next();

        BufferedImage image =
                new BufferedImage(2, 1, BufferedImage.TYPE_INT_RGB);
        image.setRGB(0, 0, 0x00AA22);

        ImageWriteParam param = writer.getDefaultWriteParam();
        IIOMetadata defaults = writer.getDefaultImageMetadata(
                ImageTypeSpecifier.createFromRenderedImage(image), param);
        TIFFDirectory directory =
                TIFFDirectory.createFromMetadata(defaults);

        TIFFTag descriptionTag = BaselineTIFFTagSet.getInstance()
                .getTag(BaselineTIFFTagSet.TAG_IMAGE_DESCRIPTION);
        directory.addTIFFField(new TIFFField(
                descriptionTag, TIFFTag.TIFF_ASCII, 1,
                new String[]{"Demo TIFF"}));

        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try {
            try (ImageOutputStream output =
                    ImageIO.createImageOutputStream(buffer)) {
                writer.setOutput(output);
                writer.write(null,
                        new IIOImage(image, null, directory.getAsMetadata()),
                        param);
            }
        } finally {
            writer.dispose();
        }

        try (ImageInputStream input =
                ImageIO.createImageInputStream(
                        new ByteArrayInputStream(buffer.toByteArray()))) {
            Iterator<ImageReader> candidates = ImageIO.getImageReaders(input);
            if (!candidates.hasNext()) {
                throw new IOException("No reader accepts generated TIFF");
            }
            ImageReader reader = candidates.next();
            try {
                reader.setInput(input);
                TIFFDirectory parsed = TIFFDirectory.createFromMetadata(
                        reader.getImageMetadata(0));
                TIFFField description = parsed.getTIFFField(
                        BaselineTIFFTagSet.TAG_IMAGE_DESCRIPTION);

                System.out.println("size="
                        + reader.getWidth(0) + "x" + reader.getHeight(0));
                System.out.println("description="
                        + (description == null ? "(missing)"
                                : description.getAsString(0)));
                System.out.println("pages=" + reader.getNumImages(true));
                System.out.println("pixelOk="
                        + (reader.read(0).getRGB(0, 0)
                                == image.getRGB(0, 0)));
            } finally {
                reader.dispose();
            }
        }
    }
}
```

Compile and run with JDK 17+:

```sh
javac --release 17 -encoding UTF-8 TiffMetadataRoundTrip.java
java TiffMetadataRoundTrip
```

Output verified on OpenJDK 24 with the built-in TIFF reader/writer:

```text
size=2x1
description=Demo TIFF
pages=1
pixelOk=true
```

Analysis: `getDefaultImageMetadata(...)` obtains compatible metadata from the chosen writer; `TIFFDirectory.addTIFFField(...)` adds the description to the IFD; `getAsMetadata()` converts it back to metadata for `writer.write(...)`. Afterwards, a reader is selected from the **actual bytes** and the metadata and pixel are verified, confirming both write and read succeeded.

`TIFFTag.TIFF_ASCII` is intended for ASCII data. The example uses `"Demo TIFF"` rather than non-ASCII Unicode text. Do not write unstandardized Unicode text into a TIFF ASCII field assuming other software will display it properly; agree on an encoding/metadata standard supported by both sides.

## 6. Program to Read Metadata from a Real File

To inspect a real TIFF file, create an `ImageInputStream`, select a reader with `ImageIO.getImageReaders(input)`, verify the format, and then inspect `reader.getImageMetadata(i)` and per-page fields.

Save `TiffInspector.java`:

```java
import java.io.File;
import java.io.IOException;
import java.util.Arrays;
import java.util.Iterator;
import javax.imageio.ImageIO;
import javax.imageio.ImageReader;
import javax.imageio.metadata.IIOMetadata;
import javax.imageio.plugins.tiff.BaselineTIFFTagSet;
import javax.imageio.plugins.tiff.TIFFDirectory;
import javax.imageio.plugins.tiff.TIFFField;
import javax.imageio.stream.ImageInputStream;

public class TiffInspector {
    private static void printField(TIFFDirectory dir, int tagNumber) {
        TIFFField f = dir.getTIFFField(tagNumber);
        if (f != null && f.getCount() > 0) {
            System.out.println("  " + f.getTag().getName()
                    + "=" + f.getValueAsString(0));
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println("Usage: java TiffInspector <path-to-tiff>");
            return;
        }
        File file = new File(args[0]);
        if (!file.isFile()) {
            throw new IOException("File not found: " + file);
        }

        try (ImageInputStream input = ImageIO.createImageInputStream(file)) {
            if (input == null) {
                throw new IOException("Cannot open image input");
            }
            Iterator<ImageReader> candidates = ImageIO.getImageReaders(input);
            if (!candidates.hasNext()) {
                throw new IOException("No reader accepts file");
            }
            ImageReader reader = candidates.next();

            try {
                reader.setInput(input, false, false);
                String format = reader.getFormatName();
                if (!format.equalsIgnoreCase("TIFF")
                        && !format.equalsIgnoreCase("TIF")) {
                    throw new IOException("Not TIFF: " + format);
                }

                int pages = reader.getNumImages(true);
                System.out.println("reader=" + reader.getClass().getName());
                System.out.println("pages=" + pages);
                for (int i = 0; i < Math.min(pages, 3); i++) {
                    System.out.println("page=" + i + " size="
                            + reader.getWidth(i) + "x" + reader.getHeight(i));

                    IIOMetadata meta = reader.getImageMetadata(i);
                    if (meta == null) {
                        System.out.println("  metadata unavailable");
                        continue;
                    }
                    String[] names = meta.getMetadataFormatNames();
                    boolean nativeTiff = names != null
                            && Arrays.asList(names).contains(
                                    "javax_imageio_tiff_image_1.0");
                    if (!nativeTiff) {
                        System.out.println("  native TIFF metadata unavailable");
                        continue;
                    }

                    TIFFDirectory dir = TIFFDirectory.createFromMetadata(meta);
                    printField(dir, BaselineTIFFTagSet.TAG_IMAGE_DESCRIPTION);
                    printField(dir, BaselineTIFFTagSet.TAG_ORIENTATION);
                    printField(dir, BaselineTIFFTagSet.TAG_X_RESOLUTION);
                    printField(dir, BaselineTIFFTagSet.TAG_Y_RESOLUTION);
                    printField(dir, BaselineTIFFTagSet.TAG_RESOLUTION_UNIT);
                }
            } finally {
                reader.dispose();
            }
        }
    }
}
```

Run with an existing TIFF file:

```sh
javac --release 17 -encoding UTF-8 TiffInspector.java
java TiffInspector "scan.tif"
```

This program's output varies by file and provider, so no hypothetical stdout is shown. For multi-page files, `getNumImages(true)` may scan the entire file; the program caps **display** at the first three pages, yet counting pages still incurs scanning cost. Use this example on controlled files; for uploads or large files, enforce size and complexity limits before reading.

Fetching only `reader.getImageMetadata(i)` usually avoids decoding all pixels, whereas `reader.read(i)` decodes the image. `ImageIO.read(file)` is convenient for one `BufferedImage`, but **unsuitable when full metadata and multi-page TIFF handling are needed**.

## 7. Modifying Metadata Without Corrupting the Image

You can convert `IIOMetadata` into a `TIFFDirectory`, replace an allowed field, and convert back:

```java
// Illustrative snippet: metadata is a compatible TIFF IIOMetadata.
TIFFDirectory dir = TIFFDirectory.createFromMetadata(metadata);
dir.removeTIFFField(BaselineTIFFTagSet.TAG_IMAGE_DESCRIPTION);

TIFFTag tag = BaselineTIFFTagSet.getInstance()
        .getTag(BaselineTIFFTagSet.TAG_IMAGE_DESCRIPTION);
dir.addTIFFField(new TIFFField(
        tag, TIFFTag.TIFF_ASCII, 1, new String[]{"Checked"}));

IIOMetadata updatedMetadata = dir.getAsMetadata();
```

This snippet requires importing `javax.imageio.metadata.IIOMetadata` and `javax.imageio.plugins.tiff.*`. `updatedMetadata` is only an in-memory object; it must be placed into an `IIOImage` passed to the writer to be saved into a TIFF.

**Rules to verify:**

1. **Tag and data type:** do not assign a tag with the wrong data type or count. `TIFF_ASCII` differs from `TIFF_SHORT`, `TIFF_LONG`, `TIFF_RATIONAL`, and sub-IFD entries.
2. **Raster-coupled tags:** when resizing or changing compression/strips/tiles, the writer must recalculate width, height, offsets, byte counts, and structural fields. Do not blindly copy structural tags from an old image.
3. **Format-specific data:** `javax_imageio_1.0` metadata is a generic representation and can drop Exif/GeoTIFF/custom tags. If those tags matter, use an appropriate native TIFF path and test it.
4. **Multiple pages:** each page has its own IFD; modifying page 0 does not change metadata on remaining pages.
5. **Orientation:** modifying orientation does not rotate pixels; if you actually rotated the raster, update orientation metadata consistently to avoid double rotation.
6. **Resolution:** `XResolution` and `YResolution` are rationals; inspect `ResolutionUnit` to know the unit.
7. **Exif/GPS:** may contain private information; define a retention/removal policy before sharing files.

Always write to a new file or verified temporary location, then **re-open the output and verify the tag/count/type/value you needed to preserve**. `writer.write` succeeding without throwing does not prove metadata was preserved.

## 8. Multi-Page TIFFs and Extensions

For multiple images/pages, a reader exposes `getNumImages(...)`, `getImageMetadata(i)`, `getWidth(i)`, `getHeight(i)`, and `read(i)`. Plain `ImageIO.read` returns only one `BufferedImage`, so you cannot derive page count or all metadata from it.

If `writer.canWriteSequence()` reports support, the multi-image write flow is typically:

```java
// Illustrative snippet: writer has setOutput(...), valid pages and writeParam.
writer.prepareWriteSequence(null);
for (IIOImage page : pages) {
    writer.writeToSequence(page, writeParam);
}
writer.endWriteSequence();
```

Here `pages` is a prepared `IIOImage` collection, not a built-in Java variable. In real applications, handle exceptions and sequence state, avoid calling `endWriteSequence` if sequence preparation failed, close image streams, and **read back page count and metadata** after writing. `canWriteSequence()==true` does not imply support for every pixel type or compression method.

TIFF includes extensions such as Exif, GeoTIFF, and BigTIFF. The JDK exposes public tag sets for Exif/GPS/GeoTIFF, yet that **does not guarantee all TIFF extensions, sub-IFDs, or BigTIFF files are fully handled by the built-in plugin**. For unknown tags, `TIFFImageReadParam` provides `addAllowedTagSet(...)` and `setReadUnknownTags(true)` when supported by the provider. Enable them based on actual format needs rather than blindly turning on reading of all untrusted tags.

## 9. Safety and Common Errors

A small TIFF file can declare huge raster dimensions or many pages/fields, causing excessive memory or time consumption when processed. For untrusted files, enforce limits on file size, page count, pixel count (multiplying `width * height` using `long`), compression types, processing time, and accepted metadata volume. Restrict temporary directory permissions and validate read results; EXIF/GPS metadata can expose unintended private data.

Always close `ImageInputStream`/`ImageOutputStream` with try-with-resources, and call `reader.dispose()` and `writer.dispose()` when finished. `ImageIO` may use a disk cache depending on configuration; verify container/permission settings rather than assuming purely in-memory operation.

| Error/symptom | Possible cause | Solution |
| --- | --- | --- |
| No TIFF reader/writer | Missing module/provider or different runtime configuration | Check `getImageReadersByFormatName`/`getImageWritersByFormatName` on the target runtime |
| Reader exists, but file fails to open | Corrupt file, unsupported compression/extension | Use `getImageReaders(input)` and inspect `IIOException` details |
| Metadata returns `null` | Reader does not provide it or was told to ignore it | Check `setInput(input, seekForwardOnly, ignoreMetadata)` |
| `TIFFDirectory.createFromMetadata` fails | Incompatible metadata format or invalid tree | Check `getMetadataFormatNames()` and native TIFF metadata |
| `getTIFFField` returns `null` | Tag absent or located in another IFD | Locate the right IFD and check the tag set |
| Writing loses description/Exif | Writer omitted fields or metadata conversion dropped info | Start from the writer's default metadata and re-read output |
| Wrong DPI | Ignored unit or rational type | Read `XResolution`, `YResolution`, and `ResolutionUnit` |
| Image appears rotated | Orientation tag and pixel orientation are out of sync | Verify raster pixels against orientation metadata |
| Only page 1 is read | Used single-image `ImageIO.read` | Use `ImageReader` by index and enforce page limits |
| Compression fails to write | Compression unsupported for raster type/provider | Inspect write param and test encode/decode |
| Slow or out-of-memory | Too many pages, pixels, or huge strips/tiles | Bound input dimensions, process incrementally, monitor resources |

## 10. Implementation Checklist

- [ ] Verify TIFF reader/writer availability on the actual deployment runtime, not just the IDE.
- [ ] Distinguish registration by format name from the ability to decode a real file.
- [ ] Verify pixel type, compression, and multi-page support per application needs.
- [ ] Read metadata per page; check for native TIFF metadata and handle missing tags.
- [ ] Write metadata via `TIFFDirectory.getAsMetadata`, ensuring valid types and counts.
- [ ] Re-read written output to confirm pixels, dimensions, page count, and key tags.
- [ ] Govern EXIF/GPS, orientation, resolution, and custom metadata requiring preservation.
- [ ] Enforce input bounds, manage streams properly, and call `dispose()`.

## Official Documentation

- [Java SE 26 — javax.imageio.plugins.tiff](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/plugins/tiff/package-summary.html)
- [Java SE 26 — TIFFDirectory](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/plugins/tiff/TIFFDirectory.html)
- [Java SE 26 — TIFFField](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/plugins/tiff/TIFFField.html)
- [Java SE 26 — TIFFImageReadParam](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/plugins/tiff/TIFFImageReadParam.html)
- [Java SE 26 — ImageIO](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/ImageIO.html)
- [Java SE 26 — TIFF Metadata Format Specification and Usage Notes](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/metadata/doc-files/tiff_metadata.html)

In production systems, always consult the documentation matching the running JDK/provider version and test against real TIFF files; do not extrapolate from the behavior of another runtime.
