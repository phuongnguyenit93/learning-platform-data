# Controlling Compressor `flush()` for Continuous Data Streaming

In `java.util.zip`, `write()` feeds data into the compressor, **but does not guarantee that sufficient compressed bytes immediately appear on the destination stream**. The DEFLATE compressor may buffer data to encode more efficiently. When streaming events, records, or response chunks over an open connection, the receiver sometimes needs to decompress what has already been sent **before the entire stream ends**.

Since Java 7, `DeflaterOutputStream` and `GZIPOutputStream` support a `syncFlush` option directly in their constructors. This mechanism remains available in modern Java: when constructed with `syncFlush = true`, calling `flush()` instructs the compressor to perform `Deflater.SYNC_FLUSH` and then flushes the destination stream. This is the right tool when balancing latency against compression efficiency.

## 1. Why Is Plain `flush()` Often Insufficient?

A data path typically has multiple layers:

```text
Application data -> DEFLATE compressor -> destination stream/I/O buffer -> socket/HTTP -> receiver
                            ^                    ^
                    compression buffer     possible extra buffer
```

- `write(bytes)`: supplies data to the compressor. Some compressed bytes may be emitted, but there is no guarantee that each `write()` call produces an independently decompressible chunk.
- `flush()` when `syncFlush = false` (the default): flushes only the destination stream; pending data **inside the compressor** may remain buffered.
- `flush()` when `syncFlush = true`: tells the compressor to emit all pending data using `SYNC_FLUSH`, then flushes the destination stream. The receiver can decompress up to that point **without terminating the compressed stream**.
- `finish()`: terminates the compressed stream and emits the final format bytes without closing the destination stream. Do not call after every event if you intend to keep writing to the same compressed stream.
- `close()`: finalizes the compressed stream and closes the destination stream. Use at the end of a transmission session or via `try-with-resources`.

**Distinction:** flushing at the compressor makes compressed bytes available to the next I/O layer; it does not by itself guarantee that the network, HTTP server, proxy, or receiver will immediately deliver/read each packet. Actual latency also depends on those layers.

## 2. Current APIs and How to Enable Sync Flush

| Class / Constructor | Output Data | When to Use |
| --- | --- | --- |
| `new DeflaterOutputStream(out, true)` | DEFLATE stream with default zlib wrapper, **not a .zip file** | Continuous compressed streaming between two sides agreeing on zlib format |
| `new DeflaterOutputStream(out, deflater, bufferSize, true)` | DEFLATE/zlib configured with `Deflater` | Need custom compression level or settings while explicitly managing `Deflater` lifecycle |
| `new GZIPOutputStream(out, true)` | GZIP stream (`.gz`) | When the protocol/receiver supports GZIP and incremental delivery is needed |
| `new GZIPOutputStream(out, bufferSize, true)` | GZIP with explicit buffer size | When tuning compression buffer size for real workloads |
| `new ZipOutputStream(out)` | ZIP archive containing `ZipEntry` items | When creating multi-entry ZIP files; **no public `syncFlush` constructor** |

Corresponding constructors without `true` use `syncFlush = false`. This flag is set at stream construction time, not toggled dynamically by a later `flush()` call.

At a lower level, `Deflater.deflate(output, offset, length, Deflater.SYNC_FLUSH)` also lets you control flush modes directly when using `Deflater` manually. The modes to distinguish:

- `NO_FLUSH`: typically yields better compression efficiency, suitable when the receiver does not need immediate processing.
- `SYNC_FLUSH`: flushes pending data so the receiver can continue decompressing while preserving compression state/dictionary for subsequent data.
- `FULL_FLUSH`: besides flushing data, resets compression state to support restart points in certain protocols; not equivalent to `SYNC_FLUSH` and can sharply degrade compression ratio.

When you simply need to flush data in `DeflaterOutputStream` or `GZIPOutputStream`, **choose the `syncFlush = true` constructor and call `flush()`** rather than writing a manual `Deflater` loop.

## 3. Runnable Example: Decompressing Data Immediately After `flush()`

This example uses `ByteArrayOutputStream` to simulate bytes already delivered to the transport layer. The program creates a zlib compressor, writes the first part, calls `flush()`, and verifies that the first part can be decompressed immediately even though the compressed stream **has not finished**. After closing the compressor, the full message is completely decompressed.

Create `SyncFlushDemo.java`:

```java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.zip.DataFormatException;
import java.util.zip.DeflaterOutputStream;
import java.util.zip.Inflater;

public class SyncFlushDemo {
    public static void main(String[] args) throws Exception {
        ByteArrayOutputStream wire = new ByteArrayOutputStream();

        try (DeflaterOutputStream compressed =
                     new DeflaterOutputStream(wire, true)) {
            compressed.write("part-1|".getBytes(StandardCharsets.UTF_8));
            compressed.flush(); // SYNC_FLUSH, compressed stream not yet finished

            byte[] firstSnapshot = wire.toByteArray();
            inspect(firstSnapshot, "After flush: ");

            compressed.write("part-2".getBytes(StandardCharsets.UTF_8));
        } // close(): writes trailer and closes compressed stream

        inspect(wire.toByteArray(), "After close: ");
    }

    private static void inspect(byte[] compressed, String label)
            throws DataFormatException {
        Inflater inflater = new Inflater();
        try {
            inflater.setInput(compressed);
            byte[] decoded = new byte[128];
            int length = inflater.inflate(decoded);

            System.out.println(label + new String(
                    decoded, 0, length, StandardCharsets.UTF_8));
            System.out.println("Finished: " + inflater.finished());
        } finally {
            inflater.end();
        }
    }
}
```

Compile and run with Java 17+:

```bash
javac SyncFlushDemo.java
java SyncFlushDemo
```

Output:

```text
After flush: part-1|
Finished: false
After close: part-1|part-2
Finished: true
```

Explanation:

1. After `flush()`, the decompressor can extract `part-1|` from the bytes already emitted; `Inflater.finished()` remains `false` because the zlib stream trailer/end has not appeared yet.
2. After `close()`, the compressor has finalized the stream; decompression yields `part-1|part-2` and `finished()` is `true`.
3. `inspect()` intentionally calls `inflate()` only once because the sample payload is tiny; that is an illustrative check, **not a production decompressor**. For real streams, reuse a single `Inflater` across incoming chunks, loop according to `needsInput()`/`finished()`, and process decompressed output according to protocol message boundaries. Do not create a new `Inflater` for arbitrary byte chunks.

Do not rely on the exact compressed byte count in the example: size depends on input data and compression library version. What matters is the **decompressed content and unfinished/finished state**.

## 4. Applying GZIP for Streaming Events or Long Responses

If both sides have agreed on a **GZIP** stream, you can keep one `GZIPOutputStream` open for the session, write each record, and flush at points where the receiver must process data. The snippet below is **illustrative integration code**, assuming `networkOut` is an already-open `OutputStream` and `events` is a collection of event strings supplied by the application:

```java
try (GZIPOutputStream gzip =
         new GZIPOutputStream(networkOut, 8192, true)) {
    for (String event : events) {
        byte[] record = (event + "\n").getBytes(StandardCharsets.UTF_8);
        gzip.write(record);
        gzip.flush(); // push pending GZIP data while keeping the stream open
    }
} // terminates GZIP member and closes networkOut
```

This integration snippet requires importing `java.util.zip.GZIPOutputStream` and `java.nio.charset.StandardCharsets`. If `networkOut` is a socket or framework-managed response body, obey the framework's stream ownership/closing contract: do not prematurely close a shared resource.

**Receiver note:** an in-progress GZIP stream does not yet have its terminating trailer; the receiver can incrementally decompress flushed data, but can only verify final GZIP integrity once the end trailer arrives. Never treat a mid-stream GZIP snapshot as a complete `.gz` file, and do not use `readAllBytes()` when the goal is incremental processing over an open connection.

Over HTTP, you must also agree on `Content-Encoding: gzip`/client capabilities, response type, and server streaming mechanics. Enabling `syncFlush` **does not replace** response flushing, event framing, or proxy buffering policies.

## 5. Clearly Distinguishing DEFLATE/GZIP Streams from ZIP Archives

Although in the same `java.util.zip` package, `ZipOutputStream` writes a **ZIP file format with entries and a central directory**, unlike `DeflaterOutputStream` or `GZIPOutputStream` which write a single compressed data stream.

`ZipOutputStream` inherits `flush()` but provides no `syncFlush = true` constructor. Therefore, **do not assume `zip.flush()` will force the current entry's compressor to push out all uncompressed data**. The standard structure for creating a ZIP is:

```java
try (ZipOutputStream zip = new ZipOutputStream(destination)) {
    zip.putNextEntry(new ZipEntry("events.txt"));
    zip.write(content);
    zip.closeEntry(); // finish current entry
    zip.finish();     // write ZIP terminating structure
}
```

This is an **integration snippet** requiring `ZipOutputStream`/`ZipEntry` imports; `destination` is the output stream and `content` is an application byte array. `closeEntry()` completes the current entry, whereas `finish()` finalizes the ZIP file (including the central directory). Do not call `finish()` to mark the end of individual chunks on an ongoing open stream. While some ZIP readers support sequential entry reading, many tools require a complete ZIP file; thus a ZIP archive is not the default choice for event data that must be incrementally decompressed chunk by chunk.

Choose based on your goal:

| Requirement | Appropriate Choice |
| --- | --- |
| Continuous streaming where both sides agree on zlib | `DeflaterOutputStream(..., true)` with matching `Inflater` |
| Continuous streaming using GZIP supported by the client | `GZIPOutputStream(..., true)` with a streaming GZIP decompressor |
| Packaging multiple files or entries for download | `ZipOutputStream` with `putNextEntry()`, `closeEntry()`, and `finish()` |
| Only saving a file after writing finishes, no mid-stream reading needed | Usually no need to enable `syncFlush` |

## 6. Operational Considerations

### Latency, Bandwidth, and Flush Frequency

`SYNC_FLUSH` must create a boundary for the decompressor to consume available data. Each flush can emit extra control bytes, reduce opportunities to group data for better compression, and increase I/O write calls. Calling it after every character or byte can cost more than it helps.

Pick flush points based on actual needs: after each **message that must appear immediately**, on a timer with a clear latency target, or after batching a group of records. Benchmark under realistic load using metrics: latency from event creation to client decompression, compression ratio, bytes sent, and flush/network write counts. When transferring large files read only after completion, continuous flushing is unnecessary.

### Message Boundaries and Lifecycle

- `SYNC_FLUSH` only creates a point where **decompression** can resume; it does **not** create business message boundaries. If a record can contain newlines or binary data, use explicit framing (e.g., length prefixes, delimited records with escaping, or an appropriate event format).
- Layer buffers and encoders in the right order. For instance, with a `Writer` wrapping `GZIPOutputStream`, flush the `Writer` to push buffered characters down to the compressor; flushing only the compressor directly may miss data buffered inside the `Writer`.
- `flush()` **does not** acknowledge that the receiver got or processed the record. For slow networks or clients, implement proper backpressure, timeouts, cancellation, and I/O error handling.
- `finish()` and `close()` must occur on normal completion to emit the compressed format trailer. Disconnecting beforehand can leave an invalid ending; the receiver must distinguish a stream awaiting more data from a truncated stream.
- When passing a custom `Deflater` into `DeflaterOutputStream`, the creator of the `Deflater` is responsible for releasing it after the stream ends. With a compressor created internally by the default constructor, the stream manages it.

### Common Mistakes

1. **Using the default constructor and just calling `flush()`:** flushes only buffers downstream of the compressor; small messages may remain stuck inside DEFLATE.
2. **Calling `close()`/`finish()` after every record:** terminates the compressed stream prematurely and loses the benefit of a continuous compression session.
3. **Confusing `ZipOutputStream` with GZIP/zlib:** the ZIP API has no matching `syncFlush` switch, and ZIP structure differs in entries and metadata.
4. **Relying on a single `read()` delivering a full message:** networks and decompression streams do not preserve `write()` boundaries in `read()`; use framing and a read loop.
5. **Flushing too frequently:** increases overhead and can degrade compression ratio; measure before choosing frequency.
6. **Checking only whether bytes arrived on the socket:** bytes might be headers or an incomplete compressed block; test incremental decompression with multi-part data and verify integrity after stream completion.

## 7. Tests You Should Have

For a continuous compressed streaming pipeline, test at least three cases: (1) after `write` + `flush` with `syncFlush=true`, the receiver decompresses the first record and knows the stream has not ended; (2) after subsequent records and `finish`/`close`, the entire payload decompresses accurately and end-of-stream is confirmed; (3) when the connection drops or truncated data arrives, the receiver does not treat partial data as valid. Benchmark different flush frequencies to find the right balance between latency and payload size.

**Remember:** For DEFLATE/GZIP streams that must be read incrementally, enable `syncFlush` right in the constructor and call `flush()` at the exact **points where data must be published**. Still call `finish()`/`close()` at the end to complete the format; if a complete ZIP file is required, use the `ZipEntry` lifecycle instead of relying on `flush()`.

## Official References

- [DeflaterOutputStream — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/zip/DeflaterOutputStream.html): `syncFlush` constructors, `flush()`, `finish()`, and compressor closing responsibility.
- [GZIPOutputStream — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/zip/GZIPOutputStream.html): writing GZIP with the `syncFlush` option.
- [Deflater — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/zip/Deflater.html): `NO_FLUSH`, `SYNC_FLUSH`, `FULL_FLUSH`.
- [ZipOutputStream — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/zip/ZipOutputStream.html): ZIP entries, `closeEntry()`, `finish()`, and constructors.
