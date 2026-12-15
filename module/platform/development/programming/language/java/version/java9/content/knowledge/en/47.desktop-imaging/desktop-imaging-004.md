# Reading and Writing TIFF with Standard Image I/O in Java 9+

## 1. What Is TIFF and Why Is Java 9 Notable?

**TIFF (Tagged Image File Format)** is an image format built around information fields (*tags*) describing dimensions, pixel organization, color type, compression, resolution, and many kinds of metadata. TIFF is widely used in document scanning, high-quality image archiving, multi-page image processing, and systems that need to preserve technical image attributes.

Unlike a typical PNG file containing a single image, **a TIFF file can contain multiple images/pages** (*multi-page TIFF*), where each page can have its own dimensions, metadata, and compression.

Since **JDK 9**, TIFF plugins for both **reading and writing** have been built into the **standard Java Image I/O API** in the `java.desktop` module. In modern JDKs, you can directly use:

- `javax.imageio.ImageIO` for simple **single-image** reading and writing.
- `javax.imageio.ImageReader` and `ImageWriter` for **multi-page** reading/writing, configuring codecs, image regions, and metadata.
- `javax.imageio.plugins.tiff` to work with TIFF fields such as `TIFFDirectory`, `TIFFField`, `BaselineTIFFTagSet`, and other tag sets.

For typical TIFF tasks, you **do not need legacy TIFF libraries or internal `com.sun.*` APIs**. However, standard TIFF support does not imply support for every TIFF variant or every compression/color space. When third-party plugins are installed, support can also depend on the actual plugin selected.

This lesson uses **Java 17+**, calling only standard, currently supported APIs; the examples also run on newer JDKs.

## 2. Distinguishing Single Images, Multi-Page Files, Pixels, and Metadata

Keep these four concepts distinct:

| Component | Meaning |
| --- | --- |
| `BufferedImage` | Image data in Java memory: pixels, raster, color model; **does not represent the entire page set or all TIFF tags**. |
| `ImageIO.read(...)` | Convenience utility that reads the **first image** supported by a reader from a file/stream. |
| `ImageReader` | Decoder exposing per-image details: `getNumImages`, `getWidth`, `getHeight`, `read(index)`, `getImageMetadata(index)`. |
| `ImageWriter` | Encoder capable of writing a single image or a sequence of images via `prepareWriteSequence` / `writeToSequence` / `endWriteSequence`. |
| `IIOMetadata`, `TIFFDirectory` | Reads or configures TIFF metadata fields (such as compression, resolution, orientation, Exif). |

A helpful mental model:

```text
scan.tif
├── TIFF header
├── Image File Directory (IFD) page 0
│   ├── Tags: dimensions, compression, color, resolution...
│   └── Pixel data page 0
├── IFD page 1
│   ├── Page 1's own tags
│   └── Pixel data page 1
└── ...
```

An **IFD (Image File Directory)** is the structure holding the tags of an image/page. Multi-page TIFFs chain multiple IFDs together. Consequently, `ImageIO.read(file)` returns **a single `BufferedImage`**, not a list of all IFDs, and does not automatically preserve metadata if you write that image back out.

## 3. Fastest Way: Reading and Writing Single-Page TIFF

`ImageIO` selects a registered Image I/O plugin via the SPI mechanism. Two concise calls:

```java
BufferedImage image = ImageIO.read(Path.of("source.tif").toFile());
if (image == null) {
    throw new IOException("No suitable ImageReader available");
}

boolean written = ImageIO.write(
        image, "TIFF", Path.of("copy.tif").toFile());
if (!written) {
    throw new IOException("No TIFF ImageWriter available");
}
```

**This is an illustrative snippet, not a standalone Java class**: you must import `java.awt.image.BufferedImage`, `java.nio.file.Path`, `javax.imageio.ImageIO`, and `java.io.IOException`, and have a valid `source.tif`.

Key points:

1. `ImageIO.read` detects the format from file content/header when a suitable reader exists. Undecodable files can throw `IOException`; if no reader matches, `null` may be returned.
2. `ImageIO.write(image, "TIFF", file)` requests a writer with format name `TIFF` and returns `false` if none is found; I/O errors can throw exceptions.
3. `BufferedImage` holds only pixels and color model. **Do not expect metadata, all pages, EXIF, orientation, ICC profiles, DPI, or custom tags to be copied automatically** when reading and writing this way.
4. `File` is convenient for tutorials; for streams and strict resource control, use `ImageInputStream` and `ImageOutputStream` with `try-with-resources`.

When you need multi-page TIFF handling or compression control, switch to the APIs in the following sections.

## 4. Complete Example: Creating and Reading Single-Page and Two-Page TIFFs

The program below **generates its own image data**, writes `single.tif` (one page) and `pages.tif` (two pages), then reads them back to verify dimensions and pixels. No sample file downloads, desktop UI, database, or external dependencies are needed.

Save the complete code as **`TiffImageIODemo.java`**:

```java
import java.awt.image.BufferedImage;
import java.nio.file.Path;
import java.util.Iterator;
import javax.imageio.IIOImage;
import javax.imageio.ImageIO;
import javax.imageio.ImageReader;
import javax.imageio.ImageWriter;
import javax.imageio.stream.ImageInputStream;
import javax.imageio.stream.ImageOutputStream;

public class TiffImageIODemo {
    public static void main(String[] args) throws Exception {
        BufferedImage first = solidImage(8, 6, 0x336699);
        BufferedImage second = solidImage(4, 3, 0xcc8844);

        Path single = Path.of("single.tif");
        if (!ImageIO.write(first, "TIFF", single.toFile())) {
            throw new IllegalStateException("TIFF writer unavailable");
        }
        BufferedImage readSingle = ImageIO.read(single.toFile());
        if (readSingle == null) {
            throw new IllegalStateException("TIFF reader unavailable");
        }
        System.out.println("Single page: " +
                readSingle.getWidth() + "x" + readSingle.getHeight());
        System.out.println("Single pixel matches: " +
                (readSingle.getRGB(0, 0) == first.getRGB(0, 0)));

        Path multi = Path.of("pages.tif");
        Iterator<ImageWriter> writers =
                ImageIO.getImageWritersByFormatName("TIFF");
        if (!writers.hasNext()) {
            throw new IllegalStateException("TIFF writer unavailable");
        }
        ImageWriter writer = writers.next();

        try (ImageOutputStream output =
                     ImageIO.createImageOutputStream(multi.toFile())) {
            if (output == null) {
                throw new IllegalStateException("No output stream");
            }
            writer.setOutput(output);
            if (!writer.canWriteSequence()) {
                throw new IllegalStateException(
                        "TIFF writer cannot write sequence");
            }

            writer.prepareWriteSequence(null);
            writer.writeToSequence(new IIOImage(first, null, null), null);
            writer.writeToSequence(new IIOImage(second, null, null), null);
            writer.endWriteSequence();
        } finally {
            writer.dispose();
        }

        try (ImageInputStream input =
                     ImageIO.createImageInputStream(multi.toFile())) {
            if (input == null) {
                throw new IllegalStateException("No input stream");
            }
            Iterator<ImageReader> readers = ImageIO.getImageReaders(input);
            if (!readers.hasNext()) {
                throw new IllegalStateException("TIFF reader unavailable");
            }

            ImageReader reader = readers.next();
            try {
                reader.setInput(input, false, false);
                int pages = reader.getNumImages(true);
                BufferedImage page0 = reader.read(0);
                BufferedImage page1 = reader.read(1);

                System.out.println("Pages: " + pages);
                System.out.println("Page 0: " + page0.getWidth() +
                        "x" + page0.getHeight());
                System.out.println("Page 1: " + page1.getWidth() +
                        "x" + page1.getHeight());
                System.out.println("Page 1 pixel matches: " +
                        (page1.getRGB(0, 0) == second.getRGB(0, 0)));
            } finally {
                reader.dispose();
            }
        }
    }

    private static BufferedImage solidImage(int width, int height, int rgb) {
        BufferedImage image =
                new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB);
        for (int y = 0; y < height; y++) {
            for (int x = 0; x < width; x++) {
                image.setRGB(x, y, rgb);
            }
        }
        return image;
    }
}
```

In an empty directory containing the Java file, compile and run:

```bash
javac --release 17 -encoding UTF-8 TiffImageIODemo.java
java TiffImageIODemo
```

**Exact stdout** on a JDK with the standard TIFF plugin:

```text
Single page: 8x6
Single pixel matches: true
Pages: 2
Page 0: 8x6
Page 1: 4x3
Page 1 pixel matches: true
```

After running, the directory contains two new files, `single.tif` and `pages.tif`. This result was verified by compiling with `--release 17` and running on OpenJDK 24.

### Understanding the write path

- `ImageIO.write(first, "TIFF", ...)` writes **one page**, not a sequence.
- `getImageWritersByFormatName("TIFF")` returns a writer iterator; the code checks `hasNext()` before calling `next()` rather than assuming a plugin is always present.
- `ImageIO.createImageOutputStream` creates a stream for the plugin, and `writer.setOutput` attaches the writer to that stream.
- `writer.canWriteSequence()` checks multi-image write capability. Modern standard TIFF plugins support this.
- `prepareWriteSequence(null)` initializes the TIFF container; `writeToSequence(new IIOImage(...), null)` appends each page with default metadata and write parameters. `endWriteSequence()` closes the sequence, finalizing the required TIFF link structures.
- `writer.dispose()` frees internal writer resources, whereas `try-with-resources` closes the `ImageOutputStream`. The two operations are **distinct**.

### Understanding the read path

- `ImageIO.getImageReaders(input)` locates a reader able to recognize the stream's contents (independent of file extension).
- `reader.setInput(input, false, false)` configures the stream for indexed page access, not "seek-forward-only", and without ignoring metadata.
- `reader.getNumImages(true)` allows scanning the stream to determine the true page count. Scanning can be expensive on large files.
- `reader.read(0)` and `reader.read(1)` decode each page using **0-based** indexing. Each page can have different dimensions.
- `reader.dispose()` releases the decoder; `ImageInputStream.close()` is guaranteed by `try-with-resources` even when exceptions occur.

**Note:** This program runs for demonstration in a dedicated directory. In production, handle I/O errors during sequence writes (which can leave partial files), avoid overwriting existing files, and write to a temporary file before moving it into its final location.

## 5. API Call Sequence for Multi-Page TIFF

To read all pages, the typical sequence is:

```text
ImageInputStream
   → ImageIO.getImageReaders(input)
   → ImageReader.setInput(input)
   → ImageReader.getNumImages(true)
   → loop index 0 .. pages-1
        ├── getWidth(index) / getHeight(index) before decoding
        ├── read(index[, param]) to obtain pixels
        └── getImageMetadata(index) if tags are needed
   → reader.dispose() and close input
```

To write multiple pages:

```text
ImageOutputStream
   → ImageWriter.setOutput(output)
   → canWriteSequence()
   → prepareWriteSequence(null)
   → writeToSequence(IIOImage(page0), params)
   → writeToSequence(IIOImage(page1), params)
   → ...
   → endWriteSequence()
   → writer.dispose() and close output
```

Several common pitfalls:

1. `ImageIO.read("pages.tif")` **reads only one image**, usually the first page. If your goal is to process a multi-page document, use `ImageReader` and iterate through the indices.
2. `reader.getNumImages(false)` **may return -1** if the page count cannot be known without scanning; `true` allows scanning when necessary. Do not call `getNumImages(true)` if `seekForwardOnly=true` was set, as the API can throw `IllegalStateException`.
3. Do not assume every writer supports writing sequences; always check `canWriteSequence()`.
4. Do not hold a large array of huge `BufferedImage` instances in memory when pages can be processed sequentially. Read and discard each page according to business needs.
5. If original image attributes must be preserved, handle per-page metadata rather than writing pixels alone.

## 6. Choosing TIFF Compression with `ImageWriteParam`

TIFF is a container supporting multiple image data encodings. Compression can be **lossless** (such as LZW/Deflate/PackBits in suitable configurations) or **lossy** (such as JPEG-in-TIFF). Support depends on the plugin, image type, bit depth, and color space; do not assume all algorithms are mandatory.

API for choosing compression:

```java
ImageWriteParam param = writer.getDefaultWriteParam();
if (param.canWriteCompressed()) {
    String[] types = param.getCompressionTypes();
    if (types != null && Arrays.asList(types).contains("LZW")) {
        param.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
        param.setCompressionType("LZW");
    }
}
writer.write(null, new IIOImage(image, null, null), param);
```

This is an **illustrative snippet**, assuming `writer` has an `ImageOutputStream` attached, `image` is a `BufferedImage`, and `ImageWriteParam`, `ImageWriter`, `IIOImage`, and `Arrays` are imported. Remember the control sequence:

- Call `canWriteCompressed()` first.
- Retrieve `getCompressionTypes()`; names like `"LZW"` must **match the exact string advertised by the writer**.
- Set `MODE_EXPLICIT` **before** calling `setCompressionType(...)`.
- If the writer does not support `LZW`, pick another advertised compression type or keep the default instead of forcing an arbitrary string.
- For 1-bit black-and-white images, fax compression has specific rules; for many RGB images, LZW/Deflate are common pixel-preserving choices. Do not draw conclusions about file size before measuring actual output.

### LZW compression and reading the compression tag — standalone program

To verify metadata, the following file **uses only the JDK libraries**. Save as `TiffDetailsDemo.java`:

```java
import javax.imageio.*;
import javax.imageio.stream.*;
import javax.imageio.plugins.tiff.*;
import java.awt.image.BufferedImage;
import java.io.File;
import java.util.Arrays;

public class TiffDetailsDemo {
    public static void main(String[] args) throws Exception {
        BufferedImage image =
                new BufferedImage(8, 6, BufferedImage.TYPE_INT_RGB);
        image.setRGB(0, 0, 0x336699);

        File file = new File("lzw.tiff");
        ImageWriter writer =
                ImageIO.getImageWritersByFormatName("TIFF").next();

        try (ImageOutputStream output =
                     ImageIO.createImageOutputStream(file)) {
            writer.setOutput(output);
            ImageWriteParam param = writer.getDefaultWriteParam();

            System.out.println("Compression available: " +
                    param.canWriteCompressed());
            System.out.println("LZW available: " +
                    (param.getCompressionTypes() != null &&
                     Arrays.asList(param.getCompressionTypes())
                             .contains("LZW")));

            param.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
            param.setCompressionType("LZW");
            writer.write(null, new IIOImage(image, null, null), param);
        } finally {
            writer.dispose();
        }

        try (ImageInputStream input =
                     ImageIO.createImageInputStream(file)) {
            ImageReader reader = ImageIO.getImageReaders(input).next();
            try {
                reader.setInput(input);
                TIFFDirectory directory = TIFFDirectory.createFromMetadata(
                        reader.getImageMetadata(0));
                TIFFField tag = directory.getTIFFField(
                        BaselineTIFFTagSet.TAG_COMPRESSION);

                System.out.println("Compression tag: " + tag.getAsInt(0));
                System.out.println("Read pixel matches: " +
                        (reader.read(0).getRGB(0, 0) ==
                         image.getRGB(0, 0)));
            } finally {
                reader.dispose();
            }
        }
    }
}
```

Run command:

```bash
javac --release 17 -encoding UTF-8 TiffDetailsDemo.java
java TiffDetailsDemo
```

Output on **OpenJDK 24's standard TIFF plugin**:

```text
Compression available: true
LZW available: true
Compression tag: 5
Read pixel matches: true
```

In standard TIFF, **tag 259** (`Compression`) with value **5** means LZW. The program extracts that tag from `reader.getImageMetadata(0)` and converts the metadata into a `TIFFDirectory` to look up `BaselineTIFFTagSet.TAG_COMPRESSION`.

This example **intentionally requires LZW** and assumes the standard plugin provides a TIFF writer/reader supporting LZW. When applying this with other plugins, switch to checking `hasNext()` and `LZW` support as in the previous snippet to emit clear errors instead of assuming `next()` or `setCompressionType` always succeeds.

## 7. TIFF Metadata: Tags, DPI, Orientation, Exif, and Information to Preserve

When reading TIFF, pixels and metadata form two branches of information:

```text
ImageReader
  ├── read(0)                 → BufferedImage: pixels
  └── getImageMetadata(0)     → IIOMetadata: tags
                                 ↓
                     TIFFDirectory.createFromMetadata(...)
                                 ↓
                           TIFFField by tag number
```

Common tags:

| Tag or property | Meaning and what to check |
| --- | --- |
| `ImageWidth` / `ImageLength` | Page width/height. Can be queried faster via `reader.getWidth(i)` / `getHeight(i)`. |
| `BitsPerSample` / `SamplesPerPixel` | Bit depth per color channel and channel count; tied to `ColorModel` and color precision. |
| `Compression` | Page compression type, e.g., 5 = LZW. |
| `PhotometricInterpretation` | Interprets pixel samples as grayscale, RGB, or another model. |
| `XResolution` / `YResolution` / `ResolutionUnit` | Print/scan resolution; not synonymous with pixel dimensions. |
| `Orientation` | Display orientation; decoded pixels are not always pre-rotated for display. |
| Exif / GPS / ICC profile | Camera info, coordinates, or color management; depends on file, plugin, and supported tag sets. |

The standard `javax.imageio.plugins.tiff` API provides `TIFFDirectory` and `TIFFTagSet` classes, avoiding ad-hoc DOM metadata tree manipulation. `getImageMetadata(index)` returns the `IIOMetadata` for the specified page, from which individual `TIFFField` values can be retrieved. When writing or updating tags, you can start with `ImageWriter.getDefaultImageMetadata(...)`, convert to a `TIFFDirectory`, modify valid fields, and convert back to `IIOMetadata` via `getAsMetadata()` to pass inside `IIOImage`.

**Do not treat metadata as decorative data:** changing DPI, Orientation, ICC, or workflow tags can alter display or processing outcomes. A "read image then write to another file" operation that omits `IIOMetadata` can **lose original metadata**. For scanned documents or archival files, compare attributes before and after, or use a tested metadata-preserving pipeline.

## 8. Reading a Subregion and Subsampling During Decoding

A large TIFF can have tens of thousands of pixels per side. Instead of decoding the entire image when you only need a thumbnail or inspection region, `ImageReadParam` supports:

- `setSourceRegion(Rectangle)`: selects a rectangular source region.
- `setSourceSubsampling(xSub, ySub, 0, 0)`: subsamples pixels by horizontal/vertical step.
- `reader.getWidth(index)`, `getHeight(index)`: check dimensions **before** allocating a multi-megapixel image.

Illustrative snippet (not standalone; requires an `ImageReader reader` with valid input and page 0 at least 800×600):

```java
ImageReadParam param = reader.getDefaultReadParam();
param.setSourceRegion(new Rectangle(100, 50, 400, 300));
param.setSourceSubsampling(2, 2, 0, 0);

BufferedImage preview = reader.read(0, param);
System.out.println(preview.getWidth() + "x" +
                   preview.getHeight()); // 200x150
```

Import `javax.imageio.ImageReadParam`, `java.awt.Rectangle`, and `java.awt.image.BufferedImage`. With a 400×300 region and 2×2 subsampling, the output dimensions are 200×150.

Before setting `Rectangle`, confirm the region falls within source dimensions, has non-zero width/height, and does not overflow integers. Decoding a smaller region **does not guarantee** the codec avoids reading or decompressing enclosing strips/tiles; CPU and RAM efficiency depends on the plugin and file layout. For extremely large scans, check memory limits and actual streaming behavior.

## 9. Resource Management and Proper Error Handling

Reading/writing TIFF via Image I/O involves two kinds of resources:

1. **I/O streams**: `ImageInputStream` / `ImageOutputStream` should be closed with `try-with-resources`.
2. **Codec instances**: `ImageReader` / `ImageWriter` hold internal resources and should have `dispose()` called in `finally`.

`dispose()` does not replace `ImageInputStream.close()` / `ImageOutputStream.close()`. Conversely, closing the stream while forgetting `dispose()` is also unsafe for plugins managing native or internal resources.

For sequences:

- Call `prepareWriteSequence` once at the start.
- Call `writeToSequence` for each page.
- Call `endWriteSequence` after the last page to finalize the file structure.
- If an error occurs while writing, the output file may be incomplete. Delete temporary files or let error handling clean up; never mark a partial file as successfully published.
- For existing output files, establish an overwrite policy. This example uses `Path.of(...)` directly because it runs in a clean folder; real applications should actively manage filenames, permissions, atomicity, and temporary-to-final file moves.

Distinguish between **missing plugin** errors (`iterator.hasNext()==false` or `ImageIO.write(...)==false`), **file content** errors (`IOException`/`IIOException`), and **parameter configuration** errors (`IllegalArgumentException`, `UnsupportedOperationException`). Handling depends on the error category; never assume a corrupt file can be fixed just by renaming its `.tif` extension.

## 10. Limitations and Safety When Handling Untrusted TIFFs

TIFF is a flexible format, so **having a TIFF plugin does not guarantee reading every TIFF flavor**. Considerations include:

- **Compression:** actual readers/writers may lack a codec or accept a compression type only for 1-bit, RGB, or specific grayscale images. Query the writer with `canWriteCompressed()` and `getCompressionTypes()`, and test with real files.
- **Color model and bit depth:** 1-bit, 8-bit, 16-bit, palette, CMYK, multi-channel, alpha, or ICC-tagged images can produce different `BufferedImage` types; do not coerce everything to `TYPE_INT_RGB` if scientific precision or color data must be preserved.
- **Multi-page and metadata:** do not rely solely on `ImageIO.read`, and do not discard `IIOMetadata` when attributes matter; each page can have different dimensions and resolution.
- **Extended TIFF variants:** do not assume BigTIFF, GeoTIFF, or specialized device tags are fully handled by the JDK plugin, even though classes like `GeoTIFFTagSet` exist.
- **Security and resources:** files declaring huge dimensions, compressed data causing memory expansion, malformed metadata, or large page counts can exhaust CPU, disk cache, and RAM. Enforce limits on input file size, page count, per-page dimensions, and total pixel count before decoding; apply service-level timeouts/quotas and keep the JDK updated.
- **Sensitive metadata:** Exif/GPS, scanner operator names, device info, location, or workflow details can be embedded in TIFFs. When publishing images, explicitly decide whether to retain or strip metadata per business requirements.
- **Trimmed runtime images:** these plugins and APIs belong to `java.desktop`; when building a custom runtime with `jlink`, include that module. With explicit Java modules, declare `requires java.desktop;`.

A good question before implementing is: do you need to **view/transform pixels** or **preserve the TIFF file intact** (all pages, tags, color, scan provenance)? Those two requirements lead to different strategies.

## 11. Common Misconceptions

| Misconception | Correct understanding or approach |
| --- | --- |
| "Java only reads PNG/JPEG; TIFF requires an external plugin." | Since JDK 9, standard Java Image I/O includes a TIFF reader and writer. Check the runtime/registry as plugins can be added or altered. |
| "`ImageIO.read(file)` reads all pages of a TIFF." | No. Use `ImageReader` with `read(index)` to read individual pages. |
| "`ImageIO.write(..., "TIFF", file)` keeps all Exif/DPI." | Not guaranteed. `BufferedImage` primarily holds pixels; manage `IIOMetadata` if tags must be preserved. |
| "If `ImageIO.write` doesn't throw, it must have written." | For the overload returning `boolean`, check for `false` when no writer exists; I/O errors can throw exceptions. |
| "`writer.writeToSequence` can be called without setup." | Requires `canWriteSequence()` and `prepareWriteSequence(...)` first, followed by `endWriteSequence()`. |
| "`getNumImages(false)` always knows the page count." | Can return `-1`; pass `getNumImages(true)` when scanning is acceptable, or read sequentially with bounds. |
| "The `LZW` compression name works with every writer." | Check `getCompressionTypes()` and pixel format compatibility. |
| "`Compression=5` means lossy compression." | In TIFF, 5 is LZW, which is lossless compression. |
| "`dispose()` closes the file stream." | Close I/O streams separately with `try-with-resources`. |
| "Identical pixels mean everything was preserved." | Tags, ICC, DPI, extra pages, pixel layout, and compression may have changed. |
| "A compressed TIFF cannot cause memory exhaustion." | Decompression can trigger huge allocations; enforce quotas based on page count and dimensions. |

## 12. Verification Checklist for TIFF Applications

Evaluate functionality beyond checking file extensions:

1. **Capabilities:** Do `ImageIO.getImageReadersByFormatName("TIFF")` and `getImageWritersByFormatName("TIFF")` return providers? Do they support the required image types?
2. **Pixels:** Re-read written pages and compare dimensions, representative pixels, color model, and channel count.
3. **Page count:** For multi-page files, do `getNumImages(true)` and `read(i)` match the expected order and per-page dimensions?
4. **Compression:** Inspect supported compression names; write in explicit mode, read back the `Compression` tag, and verify the result.
5. **Metadata:** When tag preservation is required, compare resolution, orientation, ICC/Exif, and mandatory tags before and after.
6. **Edge cases and errors:** Test empty files, non-TIFFs, corrupt TIFFs, large single pages, large multi-page files, and unwritable destinations.
7. **Resources:** Run repeated loops and confirm streams close, readers/writers are disposed, temporary files are cleaned up, and RAM/disk cache stay bounded.
8. **Interoperability:** Test on the **actual deployment JDK**, active SPI plugins, and external tools that exchange TIFF files.

Self-check question: Given a 10-page TIFF file, which API call retrieves page 7? **`ImageReader.read(6)`** after setting the input appropriately. If you need to preserve DPI tags when exporting to another file, is `ImageIO.read` followed by `ImageIO.write` sufficient? **No**: you need to read and write metadata using a verified approach.

## Official Documentation (Current APIs)

- Java SE 26 — [`javax.imageio` package, standard format reader/writer list](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/package-summary.html): TIFF is supported for both reading and writing.
- Java SE 26 — [`javax.imageio.plugins.tiff`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/plugins/tiff/package-summary.html): TIFF package introduced in Java 9, containing `TIFFDirectory`, `TIFFField`, `TIFFTagSet`, and `TIFFImageReadParam`.
- Java SE 26 — [`ImageReader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/ImageReader.html): image counts, page indices, input sources, `seekForwardOnly` constraints, and metadata.
- Java SE 26 — [`ImageWriter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/ImageWriter.html): writing images, writing sequences, metadata, and resources.
- Java SE 26 — [`ImageWriteParam`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/ImageWriteParam.html): compression modes, compression types, tiling, and subsampling.
- Java SE 26 — [`TIFFDirectory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/plugins/tiff/TIFFDirectory.html): accessing individual tags and converting metadata.

**Remember:** For single-page TIFFs, `ImageIO.read/write` gets you started quickly. For **multi-page TIFFs, explicit compression, metadata, or strict resource control**, use `ImageReader`/`ImageWriter` and standard streams, always verify plugin capabilities, and re-read written outputs.
