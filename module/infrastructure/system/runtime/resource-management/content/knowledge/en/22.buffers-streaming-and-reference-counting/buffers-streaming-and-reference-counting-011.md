# Limiting Data After Decompression and Decoding

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. Data received over networks or files may be compressed, encoded, packaged, or serialized. Pre-processing byte size does not reflect the memory and CPU needed after decompression, decoding, or parsing.

A 2 MiB compressed payload can expand into hundreds of MiB; a tiny JSON string can instantiate millions of objects; a small image file can declare a raster of hundreds of millions of pixels. Limiting input size alone leaves applications vulnerable to decompression bombs, memory exhaustion, CPU exhaustion, or queue backlogs. Separate budgets must be set at each stage: raw bytes, expanded bytes, decoded bytes, parsed structures, element/object counts, CPU/time, concurrency, and total retained memory.

## 1. Input Size vs. Post-Processing Size

A payload processing pipeline typically looks like:

```text
Network / file
    |
    v
Raw bytes (compressed / encoded)
    |
    v
Decompression (gzip, zip, zstd, ...)
    |
    v
Expanded bytes
    |
    v
Decoding (Base64, charset, image codec, ...)
    |
    v
Decoded bytes / characters
    |
    v
Parsing / deserialization
    |
    v
Objects, collections, frames, pixels
    |
    v
Application processing
```

Each step can amplify size or object counts. For instance:

- Gzip/ZIP decompresses byte streams into vastly larger data.
- Base64 converts text into binary bytes; decoded sequences may be materialized into `byte[]`.
- UTF-8 bytes become `String`/character data and parser tokens.
- JSON/XML/Protocol Buffers expand into object graphs, lists, maps, strings, and nested objects.
- JPEG/PNG expands into pixel rasters; a small compressed image can require hundreds of MiB when decoded.
- Archives can contain nested archives, multiplying cost across nesting depth.

No single `maxRequestBytes` setting protects every stage. Limits must be enforced right where data expands or decodes.

## 2. Why Is Bounding Compressed Bytes Alone Insufficient?

Suppose a server receives a 1 MiB gzip file. With a 300:1 expansion ratio, decompressed data is roughly 300 MiB. If the application parses it into an object graph with an average overhead of 2–5× payload bytes, peak memory can exceed 600 MiB to over 1 GiB depending on structure.

Cost-amplifying factors:

- High compression ratios.
- Repetitive or highly compressible data.
- Parsers allocating many small objects with header/reference overhead.
- Strings, maps/lists, and boxed primitives consuming memory beyond payload bytes.
- Buffer copies across network, decompressor, decoder, and parser.
- Many requests executing concurrently.
- Queues holding decoded payloads awaiting downstream processing.

Thus, bounding compressed bytes controls only ingress. It does not bound expanded bytes, decoded bytes, or object counts.

## 3. Required Budgets

A single request may require multiple independent bounds:

| Budget | Measurement | Control example |
|---|---|---|
| Raw input bytes | Bytes received from network/file | HTTP body limit, upload limit |
| Compressed bytes | Bytes of compressed representation | File/archive input cap |
| Expanded bytes | Bytes after decompression | Counting stream after decompressor |
| Decoded bytes | Bytes after Base64 or binary codec transform | Counting stream after decoder |
| Character count | Characters/code points after charset decode per contract | Text field/document cap |
| Parser depth | Nesting depth | JSON/XML parser constraints |
| Element/object count | Nodes, entries, tokens, or items | Max array length, map entries, archive entries |
| Image dimensions | Pixels, frames, layers | Max width/height/pixels/frames |
| CPU/time | Processing duration and deadline | Timeouts, worker isolation, cancellation |
| Concurrency | Operations concurrently decoding/decompressing | Semaphores/bulkheads |
| Aggregate in-flight bytes | Total bytes retained service-wide | Byte-weighted admission control |

Choose thresholds around business requirements, heap/container limits, and realistic concurrency. A reasonable per-request limit can still exhaust memory if hundreds of requests run simultaneously.

## 4. Absolute Limits and Compression-Ratio Limits

Combine two limit types:

- **Absolute expanded limit:** total bytes after decompression must never exceed a fixed cap.
- **Expansion ratio limit:** ratio of expanded bytes to compressed bytes must not exceed an allowed threshold.

The ratio can be approximated as:

\[
ratio = \frac{expandedBytes}{compressedBytes}
\]

For example, 1 MiB compressed expanding to 100 MiB yields a 100:1 ratio. Yet a low ratio does not guarantee safety: a 500 MiB file compressed to 400 MiB has only a 1.25:1 ratio while still blowing past memory/disk budgets.

### Why Are Both Needed?

- Ratio limits block payloads with abnormal expansion amplification.
- Absolute limits block huge payloads even at low ratios.
- Per-entry limits stop a single entry from consuming the entire budget.
- Aggregate limits stop multiple entries/requests from jointly exhausting the budget.

Never trust `ZipEntry.getSize()` or `getCompressedSize()` alone: metadata may be unknown (`-1`), missing, inaccurate, or spoofed by untrusted input. Count actual bytes while reading the stream.

## 5. Placing Limits at the Right Pipeline Position

Byte counter placement dictates which representation is measured:

```text
raw source
  -> raw-byte counter
  -> decompressor
  -> expanded-byte counter
  -> decoder
  -> decoded-byte counter
  -> parser constraints
  -> object/element budget
```

Placing a counter before the decompressor measures only compressed input. Placing one after the decompressor measures expanded output. If Base64 or image decoding follows, add another counter after that step. Putting one counter at the end will not prevent an earlier decompressor from materializing a massive buffer.

### Check Before Allocating

When formats carry length prefixes, declared sizes, or dimensions, validate values before allocating arrays/buffers. For instance, check `width * height` via overflow-safe arithmetic. Still count actual bytes/pixels while reading because metadata is untrusted.

## 6. Stream Instead of Materializing Everything

Never read untrusted payloads into one large array when chunked processing is feasible. Streaming keeps peak memory near buffer sizes and parser state rather than total payload size.

```java
try (InputStream input = requestBody;
     OutputStream output = boundedTemporarySink()) {
    byte[] buffer = new byte[16 * 1024];
    int read;
    while ((read = input.read(buffer)) != -1) {
        output.write(buffer, 0, read);
    }
}
```

This snippet only illustrates the streaming loop; `boundedTemporarySink()` must count bytes, cap disk usage, and clean up temp files on error/cancel. The 16 KiB buffer bounds memory per copy step, not total payload size.

### Streaming Does Not Automatically Mean Bounded

A stream can still grow memory if:

- Consumers collect every chunk into `ByteArrayOutputStream`.
- Producers submit chunks into an unbounded queue.
- Parsers retain the entire object graph.
- Decompressors or image decoders materialize full outputs.
- Downstream runs slower than upstream without backpressure.

Control buffers, queues, parsers, and consumers together. For queues holding variable-sized payloads, bound total retained bytes rather than message counts alone.

## 7. BoundedInputStream to Count Actual Bytes

Wrap streams downstream of decompressors/decoders with a byte-counting stream that fails once budget is exceeded:

```java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

final class BoundedInputStream extends FilterInputStream {
    private final long maxBytes;
    private long count;

    BoundedInputStream(InputStream input, long maxBytes) {
        super(input);
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be non-negative");
        }
        this.maxBytes = maxBytes;
    }

    private void account(long bytes) throws IOException {
        if (bytes > maxBytes - count) {
            throw new IOException("Expanded data limit exceeded");
        }
        count += bytes;
    }

    @Override
    public int read() throws IOException {
        int value = in.read();
        if (value != -1) account(1);
        return value;
    }

    @Override
    public int read(byte[] buffer, int offset, int length) throws IOException {
        int read = in.read(buffer, offset, length);
        if (read > 0) account(read);
        return read;
    }

    @Override
    public long skip(long amount) throws IOException {
        if (amount <= 0) return 0;
        byte[] discard = new byte[(int) Math.min(8192, amount)];
        long skipped = 0;
        while (skipped < amount) {
            int read = read(discard, 0,
                (int) Math.min(discard.length, amount - skipped));
            if (read == -1) break;
            skipped += read;
        }
        return skipped;
    }

    @Override
    public boolean markSupported() {
        return false;
    }

    @Override
    public synchronized void reset() throws IOException {
        throw new IOException("mark/reset not supported");
    }

    long bytesRead() {
        return count;
    }
}
```

Place `BoundedInputStream` **after** the decompressor to measure expanded bytes:

```java
try (InputStream expanded = new BoundedInputStream(
        new GZIPInputStream(openUpload()), 64L * 1024 * 1024)) {
    parseStreaming(expanded);
}
```

The example enforces a 64 MiB output limit; the wrapper owns the stream chain and closes `GZIPInputStream` and its source upon exit. This wrapper counts bytes read by the consumer; the decompressor may still decompress a small internal chunk before handing it to the wrapper. Hence, decoder buffers/chunks must also be bounded and full-materialization APIs avoided. If the parser calls `skip()`, the override above still accounts for skipped bytes. Parsers should read to EOF or confirm no trailing data remains; stopping after a first object leaves remaining bytes uncounted/unverified.

## 8. Measuring Compressed Bytes and Expansion Ratios

To compute the ratio, place one counter at the compressed source and one counter after the decompressor:

```text
source -> compressed counter -> GZIPInputStream
                              -> expanded counter -> parser
```

At inspection time:

\[
ratio_{observed} = \frac{expandedBytesRead}{compressedBytesConsumed}
\]

The compressed counter must measure bytes actually read from the source rather than relying solely on `Content-Length`. Due to buffering, the source may read ahead data not yet consumed by the decompressor, making instantaneous ratios fluctuate. Evaluate ratios only when `compressedBytesConsumed > 0`; you may enforce ratio limits after a minimum compressed-byte threshold while keeping the absolute expanded limit active from byte one.

When the stream ends, verify the final overall ratio if policy requires. Never wait until the end to enforce the absolute limit; by then the app may already have consumed excessive memory/CPU.

## 9. Gzip and HTTP Content-Encoding

HTTP requests/responses can use `Content-Encoding: gzip`, `br`, `zstd`, or other encodings depending on client/server. `Content-Length` normally reflects the transferred representation per message semantics; if middleware or clients auto-decompress, bytes read by the application can be far larger.

Verify:

- Which layer performs decompression: proxy, HTTP client, framework middleware, or application code?
- Does the body handler receive compressed bytes or expanded bytes?
- Are body limits applied before or after decompression?
- Can automatic decompression be disabled or a decompressed-body cap configured?
- Are content-encoding layer counts and decode ordering bounded?

Never assume every HTTP client auto-decompresses. Behavior depends on the client/framework and `Accept-Encoding` settings. When libraries auto-decompress, locate where to apply post-decode body limits or use a custom streaming body subscriber/handler.

### Do Not Trust Content-Length

Bodies may use chunked transfer, HTTP/2 framing, omit Content-Length, or send untrusted headers. Even when Content-Length is present, it is not expanded size. Counting bytes as they are read is the real safeguard.

## 10. ZIP Archives: Bounding Each Entry and Total Archive

ZIP files can hold many entries, directories, and nested archives. A small ZIP can declare or expand into massive data. Do not inspect total ZIP file size alone; bound:

- Compressed archive bytes.
- Total expanded bytes across all entries.
- Expanded bytes per entry.
- Entry count.
- Nested archive depth.
- Entry paths/names and total path length.
- Decompression duration and CPU.
- Created file count and total disk usage.

### Do Not Rely on Entry Metadata

`ZipEntry.getSize()` and `getCompressedSize()` can be `-1` or untrustworthy metadata. Count actual bytes while reading each entry. An empty entry or tiny declared metadata does not prove output will be small.

### Example: Counting Bytes per Entry

```java
long totalExpanded = 0;
int entries = 0;
ZipEntry entry;
byte[] buffer = new byte[16 * 1024];

while ((entry = zipInput.getNextEntry()) != null) {
    if (++entries > MAX_ENTRIES) {
        throw new IOException("Too many archive entries");
    }

    long entryExpanded = 0;
    int read;
    while ((read = zipInput.read(buffer)) != -1) {
        if (read > MAX_ENTRY_BYTES - entryExpanded
                || read > MAX_ARCHIVE_EXPANDED_BYTES - totalExpanded) {
            throw new IOException("Archive expanded size limit exceeded");
        }
        entryExpanded += read;
        totalExpanded += read;
        writeEntryChunk(entry, buffer, read);
    }
    zipInput.closeEntry();
}
```

This is illustrative logic; `MAX_ENTRY_BYTES`, `MAX_ARCHIVE_EXPANDED_BYTES`, and `MAX_ENTRIES` must be non-negative configured bounds tailored to the workload. Comparing before adding prevents `long` counter overflow. Production code must also handle partial writes, path traversal, symlink policies, duplicate entries, CRC/format errors, and cleaning up created files when archive extraction fails.

## 11. Nested Archives and Depth Limits

An entry inside a ZIP can itself be a ZIP, gzip, or another archive format. Unbounded recursion multiplies total expansion across layers.

Define:

- `maxArchiveDepth`: maximum nesting depth.
- `maxEntriesTotal`: total entries across the entire archive tree.
- `maxExpandedBytesTotal`: total bytes across all decompression layers.
- `maxExpandedBytesPerEntry`: per-entry byte limit.
- `maxNestingCpuTime`: time budget for processing the archive.

Share **one aggregate budget** across recursion; creating fresh budgets per layer lets nested archives breach overall bounds. To bound decompression work, sum output bytes across every decompression layer (including child-archive bytes emitted at outer layers and their extracted contents); this is conservative because intermediate bytes may be counted at multiple stages. Also keep per-stage/per-entry limits to pinpoint which stage breached thresholds. For example, depth 3 with 100 MiB per layer does not mean the entire pipeline uses only 100 MiB.

## 12. Base64 and Text Decoding Steps

Base64 encodes binary data as text characters. Decoded binary data is normally ~3/4 the size of Base64 text, yet materializing both the input string and output byte array keeps both on heap simultaneously.

Estimated decoded size from valid Base64:

\[
decodedBytes \approx 3 \times \frac{encodedChars}{4} - padding
\]

This is only an estimate for valid Base64 input; the decoder must still validate syntax and count actual bytes.

Java provides a streaming decoder:

```java
import java.io.InputStream;
import java.util.Base64;

try (InputStream bounded = new BoundedInputStream(
        Base64.getDecoder().wrap(encodedInput), MAX_DECODED_BYTES)) {
    parseBinaryPayload(bounded);
}
```

Place the limit after the Base64 decoder to measure actual binary bytes. Bounding encoded input beforehand remains necessary to reject giant Base64 strings. When calling `Base64.getDecoder().decode(String)`, the API returns a full `byte[]`; check encoded length and estimate output prior to calling, then still verify output length.

### Charset Decoding

UTF-8 bytes decode into character data; byte count and character count are not identical. One Unicode code point can span multiple UTF-8 bytes, and Java `String.length()` counts UTF-16 code units rather than code points or grapheme clusters. When enforcing display-character limits, define the unit explicitly. Cap bytes prior to decoding and characters/code points after decoding.

## 13. JSON/XML and Parser Constraints

A small JSON document can instantiate many objects via millions of tiny elements, repeated keys, or deeply nested arrays/maps. Enforce limits on:

- Total input bytes after decompression.
- Max nesting depth.
- Max string length and number length.
- Max object properties and array elements.
- Max token count or total nodes.
- Max parse duration/CPU and concurrency.

Prefer streaming parsers when full object graphs are unnecessary. For instance, modern Jackson versions offer `StreamReadConstraints` to cap nesting depth, string length, and number length; exact APIs depend on version. Check your library version and configure parser constraints before parsing.

### XML Entity Expansion

XML parsers can expand entities or fetch external entities if misconfigured. Disable DTDs/external entities when unused; bound entity expansion, depth, element counts, and text lengths. Enable secure processing and configure per JAXP/provider documentation. File byte limits alone do not stop entity expansion or external resource fetches.

Never enable external DTD/schema resolution for untrusted input without explicit allowlists/catalogs and strict network bounds.

## 14. Image Decoding and Pixel Budgets

Image file size does not reveal raster memory. A 10,000 × 10,000 RGBA image requires roughly:

\[
10{,}000 \times 10{,}000 \times 4 \approx 400\ MB
\]

This covers raw pixel data alone, excluding object/row overhead, color models, temp buffers, mipmaps, or multiple frames. A compressed image of just a few MiB can expand into a multi-hundred-MiB raster.

Limit:

- Max width and max height.
- Max total pixels (`width × height`) using overflow-safe arithmetic.
- Max frame count for GIF/APNG/animated formats.
- Max layers/pages if supported by the format.
- Max decoded bytes and processing time.
- Max concurrent image decoders.

Check total pixels via division to avoid overflow:

```java
if (width <= 0 || height <= 0 || width > MAX_PIXELS / height) {
    throw new IOException("Image pixel budget exceeded");
}
```

Perform division only after confirming `height > 0`; validate width/height individually before computing buffer sizes.

Calling `ImageIO.read()` directly can materialize the entire image. For untrusted inputs, inspect metadata/dimensions via `ImageReader` before decoding the raster, check budgets, and only then read the image. Metadata itself must be parsed safely and decoders/providers kept updated. `MAX_PIXELS` in the snippet should be `long` so division operates in `long` arithmetic.

## 15. Serialization and Object Graph Expansion

Small payloads can produce huge object graphs via repeated references, collection capacities, nested structures, or formats supporting object references. When deserializing untrusted data, bound:

- Object/reference count.
- Graph depth.
- Array lengths and collection sizes.
- Class/type allowlists.
- Total bytes and CPU/time.

Avoid Java native serialization on untrusted input if safer formats exist. If unavoidable, configure `ObjectInputFilter` to cap classes, depth, references, array lengths, and stream bytes per policy. Verify the filter is actually attached to the exact `ObjectInputStream` used.

Protobuf/Avro/CBOR and other formats also need bounds on message bytes, nesting depth, repeated field counts, and decoded string/byte lengths. Even parsers that do not allocate unbounded objects can burn massive CPU on pathological inputs.

## 16. CPU Budget and Processing Time

Expanded byte caps bound memory, yet do not guarantee bounded CPU. A payload can demand heavy CPU during decompression, regex evaluation, parsing, image transforms, or validation even if output is small.

Safeguards:

- Overall deadline for the entire pipeline.
- Concurrency caps on CPU-intensive tasks.
- Isolate decompression/parsing off event loops and request I/O threads.
- Use bounded executor queues and admission control.
- Cancel on client disconnect or deadline expiry; verify decoders actually stop.
- Apply circuit breakers/rate limits per tenant or source.
- Cap nesting/complexity to reject pathological inputs.

Caller timeouts do not necessarily halt running native decompressors or decoders. If a library ignores interrupts, run in isolated workers, bound concurrency, and release buffers/resources only after the operation truly completes.

## 17. Aggregate Memory Budget Under Concurrent Requests

A single request can occupy memory across multiple stages:

\[
M_{request} \approx M_{raw} + M_{expanded} + M_{decoded} + M_{objects} + M_{queues}
\]

With `C` concurrent requests:

\[
M_{inflight} \approx C \times M_{request}
\]

This is an approximation. Streaming pipelines may avoid holding all stages simultaneously; pipelines with copies or queues may hold multiple representations at once. Measure peak retained/allocated bytes on realistic workloads.

### Bound by Bytes, Not Just Request Count

A semaphore allowing 20 concurrent decode requests is unsafe if each request can use 500 MiB. Use a byte-weighted budget: small requests consume fewer permits/byte quota, large requests consume more; total in-flight expanded/decoded budget stays within service thresholds.

Combine per-request caps, per-tenant caps, global in-flight byte caps, and concurrency caps. Prevent one tenant sending many near-limit payloads from starving the service's memory.

## 18. Bounded Queues and Backpressure Between Stages

Pipelines typically connect network producers, decompressors, parsers, and business consumers. If producers outpace consumers, queues accumulate expanded/decoded buffers.

Design principles:

- Queues bounded by both total bytes and item counts.
- Pause upstream reads when queues approach capacity.
- Allocate new buffers only when downstream has capacity.
- Return/release buffers after consumers complete.
- Drop or reject new payloads once budget runs out.
- Set deadlines on queue waits; never hold payloads indefinitely.

Reactive Streams backpressure lets downstream request the item count it can handle, yet a single item can be huge. Pair demand counts with max bytes per element and an aggregate byte budget.

## 19. Buffer Pooling and Direct Memory

Buffer pools cut allocation churn, yet can retain allocated memory after requests end. Direct buffers and Netty pooled allocators may hold arenas/chunks for reuse; RSS may not drop right when buffers release back to the pool.

Distinguish:

- **Logical buffer ownership:** who currently has permission to read/write the buffer?
- **Reference count:** how many owners still hold the buffer?
- **Capacity:** backing memory allocated.
- **Pool retention:** memory kept for reuse after logical buffers release.
- **In-flight bytes:** payloads actively retained by requests/queues.

`clear()` typically resets position/limit without freeing backing memory. Direct `ByteBuffer` has no portable `close()` API to release immediately; avoid relying on GC/cleaners for critical lifecycles. Use pools/allocators with explicit contracts and monitor direct/native memory.

## 20. Netty ByteBuf Reference Counting

Netty `ByteBuf` uses reference counting to manage buffers, particularly pooled/direct buffers. When reference count drops to 0, the buffer releases back to the allocator/pool or is freed per implementation.

Key operations:

- `refCnt()`: inspect current reference count.
- `retain()`: increment reference count when adding an owner.
- `release()`: decrement reference count; each ownership must release exactly once.
- `retainedSlice()`/`retainedDuplicate()`: create views that retain an additional reference.
- `slice()`/`duplicate()`: create views sharing memory without necessarily incrementing reference count.
- `touch(hint)`: assist leak tracking by recording usage breadcrumbs.

Never hold a `ByteBuf` after the current owner releases it. Never call `release()` more times than references retained/granted to your ownership. Double release can trigger `IllegalReferenceCountException` or unpredictable failures; missing release leaks direct memory.

### Ownership When Handing Off to Async Tasks

If a handler receives a buffer that the framework auto-releases after the callback, yet the application needs the buffer in an async task afterward, retain before transferring ownership. The new task must release in `finally` when finished, including on exception/cancellation.

```java
ByteBuf retained = message.retain();
try {
    executor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
```

This snippet assumes the current handler still owns the original reference; `retain()` creates an extra reference for the task. If the executor rejects, the task never took ownership, so the caller releases the newly retained reference. Upon successful submission, the task releases once. Also handle tasks cancelled before running; executor/queue cancellation must return buffers to owners or clean up via task wrappers.

## 21. Auto-Release Handlers and Netty Pipelines

`SimpleChannelInboundHandler` by default auto-releases messages after `channelRead0()` finishes (unless configured otherwise via `autoRelease`). If a buffer must outlive the callback, call `retain()` before storing/forwarding. With `ChannelInboundHandlerAdapter`, ownership/release is usually managed manually by the handler per contract.

Never apply one rule blindly to every handler. Verify:

- Does the framework auto-release the message?
- Which handler receives ownership?
- Is the buffer forwarded via `fireChannelRead()`?
- Are references retained when fanning out to multiple consumers?
- Which consumer is responsible for final release?

When fanning one buffer out to `N` independent consumers, each consumer needs a valid reference/ownership and must release when done. Never share one mutable buffer across consumers without synchronization/immutability contracts.

## 22. Reference Counting Does Not Replace Byte Budgets

A buffer with a spotless reference count can still pin 500 MiB too long. Reference counting answers "when can we release," not "should a payload be allowed to grow that large." Combine:

- Max buffer capacity and max message bytes.
- Expanded/decoded byte limits.
- Max retained buffers and aggregate in-flight bytes.
- Queue byte budgets.
- Retain durations/operation deadlines.
- Leak detection and ownership audits.

Conversely, byte limits do not stop leaks if buffers below the limit remain retained forever. The two mechanisms solve different problems.

## 23. Cleanup on Parse Errors, Timeouts, or Cancellations

Every exit path requires cleanup:

- Close input/output streams and decompressors/decoders.
- Close archive entries and file handles.
- Delete temporary files if the operation did not commit.
- Release `ByteBuf`s per ownership.
- Cancel tasks and stop enqueuing buffers once deadlines expire.
- Clear parser state and temporary object references.
- Return semaphores/byte quotas exactly once.
- Close/evict network resources if protocol state is no longer safe to reuse.

Never release buffers solely because a caller timed out while workers still read them. Only the actual owner releases once confirmed no consumers remain. For async cancellation, distinguish cancel requested from task terminated.

## 24. Observability and Leak Detection

Track by payload class, tenant tier, and pipeline stage:

| Metric | Meaning |
|---|---|
| Raw bytes received | Actual ingress size |
| Compressed bytes consumed | Compressed bytes read |
| Expanded bytes produced | Bytes after decompression |
| Decoded bytes/characters | Bytes/characters after decoding |
| Expansion ratio | Ratio of expanded/compressed |
| Parser tokens/depth/elements | Structural complexity |
| Image pixels/frames | Raster size after decode |
| Decompression/parse duration | CPU and elapsed time |
| In-flight decode count/bytes | Active processing load |
| Queue bytes and wait | Backpressure and backlog |
| Buffer allocation/retained bytes | Memory allocated and retained |
| ByteBuf refCnt/leak reports | Ownership/lifecycle anomalies |
| Direct/native memory and RSS | Off-heap memory |
| Limit rejection count/reason | Payloads rejected by which budget |

Never attach arbitrary filenames, raw URLs, user IDs, or payload contents as metric labels; cardinality and privacy become issues. Record standardized rejection reasons like `expanded_limit`, `ratio_limit`, `max_depth`, `pixel_limit`, `queue_bytes`.

### Netty Leak Detection

Netty provides a leak detector with configurable levels such as `SIMPLE`, `ADVANCED`, and `PARANOID`. Detailed levels incur overhead; typically use an appropriate level in production and higher detail in staging/tests or during investigations. Leak detection is a diagnostic aid—not a substitute for ownership discipline—and is not guaranteed to catch every bug on every run.

## 25. Testing Pathological Payloads

Tests should cover:

1. Valid compressed payloads just below and just above expanded-byte limits.
2. Extremely high compression ratios with tiny compressed inputs.
3. Large payloads with low ratios to verify absolute limits.
4. Truncated Gzip/ZIP streams, invalid CRCs, or corrupted headers.
5. Multi-entry ZIPs, oversized entries, and nested archives exceeding depth.
6. Missing/spoofed ZIP metadata vs. actual read bytes.
7. Invalid Base64 padding, illegal characters, and decoded outputs breaching limits.
8. Long UTF-8/UTF-16 inputs with multi-byte code points and surrogates.
9. Huge JSON arrays, deep nesting, oversized strings/numbers.
10. Blocked XML entity expansion/DTDs/external entities.
11. Images whose dimensions/pixels/frames breach budgets despite tiny file sizes.
12. Object graphs with many references/arrays and deserialization filters.
13. Slow consumers saturating queue byte budgets.
14. Mid-decompression/parse cancellation verifying streams/temp files/buffers are cleaned up.
15. Netty async handoffs, executor rejections, exceptions, and double-release/leak scenarios.
16. Multiple concurrent near-limit payloads verifying aggregate memory caps.

Limit tests must assert actual byte counts, peak heap/RSS, CPU, queue depth, ref counts, and remaining open files/FDs after operations finish.

## 26. Runbook for Investigating Memory Spikes After Upload or Decode

1. Identify raw input size, content type, content encoding, and sender source.
2. Measure compressed bytes, expanded bytes, and decoded bytes separately.
3. Compute expansion ratio while still checking absolute limits.
4. Check parser depth, element count, object count, or image pixel count.
5. Inspect heap histograms/dumps for abnormally growing `byte[]`, `char[]`, `String`, collections, and DTOs.
6. Check direct/native memory, Netty allocator metrics, and RSS.
7. Inspect queue byte counts and concurrent decode request counts.
8. Check for buffer copies, `ByteArrayOutputStream`, `readAllBytes()`, and materializing APIs.
9. Audit `ByteBuf` retain/release, auto-release handlers, and leak detector reports.
10. Verify whether timeouts/cancellations actually stop workers and perform cleanup.
11. Enforce per-request, per-tenant, and global byte/concurrency caps; re-run load tests.

Never raise `-Xmx` to mask unbounded payload expansion. Raising heap merely delays failure; if ingress, concurrency, or object graphs remain unbounded, resources will still exhaust.

## 27. Key Takeaways

- Raw/compressed bytes do not represent post-decompression, post-decoding, or post-parse sizes.
- Combine absolute expanded/decoded byte limits with expansion-ratio limits; low-ratio payloads can still be huge.
- Place counters after each transform to measure the exact representation; count actual bytes as streams are read.
- Never trust Content-Length, archive metadata, declared dimensions, or length prefixes from untrusted input.
- Bound ZIPs by entry size, total bytes, entry count, nesting depth, paths, and disk usage.
- Base64, charsets, JSON/XML, images, and object deserialization need dedicated caps on bytes, characters, depth, elements, pixels, or references.
- Streaming cuts materialization yet still requires bounded buffers, bounded queues, and backpressure.
- CPU/time, concurrency, and aggregate in-flight bytes are budgets too; single-byte caps alone are insufficient.
- Reference counting manages when to release; it does not replace payload-size limits.
- In Netty, retain when crossing async boundaries and release once along all success/error/cancel/rejection paths.
- Close streams, decompressors, and temp files and release buffers on error or cancellation; release only when no consumers remain.
- Monitor expanded bytes, decoded bytes, ratios, parser complexity, queue bytes, heap/RSS, direct memory, and buffer leaks.

Limiting data after decompression and decoding is part of runtime resource management. By setting budgets at every stage, streaming with backpressure, bounding CPU/concurrency, and managing ownership/reference counts cleanly, applications can reject dangerous payloads before they exhaust heap, direct memory, file descriptors, or processing capacity.
