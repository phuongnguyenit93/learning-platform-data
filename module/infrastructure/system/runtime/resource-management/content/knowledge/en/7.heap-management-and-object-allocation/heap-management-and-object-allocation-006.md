# Limiting request, payload, and query result sizes

A request can look small at the HTTP layer yet create a massive number of objects inside the JVM. For example, a JSON body of a few megabytes can turn into hundreds of thousands of objects; a query returning hundreds of thousands of rows can create entity lists, strings, collections, and linked objects; a small compressed file can expand to many times its size. If an application reads the entire dataset into a byte array, String, List, or object graph before checking size, the heap is already under pressure before business limits are applied.

**Size limiting** is part of heap and object allocation management. Applications must place ceilings on request bodies, decompressed payloads, element counts, individual field sizes, file uploads, query row counts, and total data retained concurrently. Limits must be enforced before or while reading and constructing objects, combined with concurrency limits, timeouts, and backpressure.

This lesson falls under **RUNTIME_RESOURCE_MANAGEMENT**: controlling CPU, heap and off-heap, threads, files, sockets, connection pools, and buffers; monitoring JVM/container metrics to prevent bottlenecks or leaks. The focus here is preventing a single request, payload, or query result from consuming excessive memory and impacting other work within the same process.

## 1. Why must sizes be limited?

Input data size does not map directly to the amount of heap an application consumes. A JSON payload containing many small objects can produce:

- Byte buffers used to receive data.
- Strings and char/byte arrays after decoding.
- Objects for each element, field, and collection.
- Intermediate objects during parsing, validation, mapping, and deserialization.
- Data copies when converting from DTOs to entities or domain models.
- Buffers and objects retained by logs, traces, retry queues, or asynchronous tasks.

Query results carry similar costs. A single data row can become multiple objects, entity relationships, collections, and strings. An ORM may retain entities in the persistence context; the application then copies them into DTOs or result lists. Therefore, limiting row count is necessary but insufficient if individual row sizes vary widely.

Lack of limits can lead to:

- Sharp heap spikes and more frequent GC runs.
- Prolonged Full GCs or OutOfMemoryError.
- Containers getting OOMKilled even before heap hits Xmx due to buffer/native memory growth.
- Large requests holding workers, connections, and buffers longer.
- Queues holding large payloads turning backlog into retained memory.
- One tenant or request monopolizing resources, reducing capacity for the entire system.

Size limiting is part of admission control: only accepting work the system can handle within its resource budget.

## 2. Distinguishing size layers

A payload passes through multiple stages and can have different sizes at each stage. Clarify which quantity is being bounded.

| Data layer | Quantity to limit | Example |
|---|---|---|
| HTTP request | Total body bytes received from the network | JSON body, multipart upload |
| Decompressed payload | Bytes after content-encoding decoding | Gzip body expanding many times larger |
| Multipart | Total request bytes, bytes per file, file count, field sizes | Form uploading multiple files |
| Parsed structure | Nesting depth, token count, element count, string lengths | Very large JSON array or deeply nested object |
| Business data | Record count, items per batch, allowed fields | One request creating at most 500 orders |
| Query result | Row count, estimated bytes/row, total bytes, page size | Report query |
| Retained data | Concurrent requests and memory per request | Multiple requests uploading files or parsing JSON simultaneously |

Do not substitute character count for byte count. A UTF-8 string can use different numbers of bytes depending on characters. Do not rely on Content-Length as sole proof because a request may use chunked transfer encoding or the header may not reflect decompressed size. Check Content-Length to reject early when possible, then still count actual bytes while reading.

## 3. Enforcing limits from ingress to the application layer

Limits should be applied across multiple layers with clear responsibilities:

1. **Reverse proxy or API gateway:** block bodies exceeding global limits before forwarding to the application; apply header limits, body reception timeouts, and send-rate limits.
2. **HTTP server/framework:** configure max request size, multipart size, part count, and appropriate buffer limits.
3. **Application boundary:** check actual size while reading the stream, even if Content-Length is missing or untrusted.
4. **Parser/deserializer:** limit depth, token count, string size, element count, and allowed data types.
5. **Business validation:** limit item count, record count, filter criteria count, or batch size per business rules.
6. **Database/query layer:** limit page size, max rows, query duration, and data fetching strategy.
7. **Concurrency layer:** limit concurrent heavy requests and total payload currently retained.

Proxy-level limits help shed load early but do not replace application checks. An application may be called internally, sit behind a different gateway, or receive a body of unknown upfront size. Conversely, checking only in the controller may be too late if the framework has already read the entire body into memory before invoking the controller.

Find the earliest point where the system can count actual bytes and enforce the limit there. Ensure all entry paths—HTTP, message consumers, file imports, and internal APIs—adhere to corresponding budgets.

## 4. Content-Length and actual byte limits

Content-Length can be used to reject a request early if its value exceeds the limit. This is a useful optimization, but insufficient to protect the heap:

- Requests may omit Content-Length.
- Bodies may be sent using chunked transfer encoding.
- The header may mismatch actual data sent by a client or intermediary.
- Content-Encoding can make decompressed data far larger than bytes received over the network.
- Frameworks may buffer or deserialize the body before business code executes.

Therefore, count bytes while reading. If the body exceeds the limit, stop reading and return an appropriate error, typically HTTP 413 Payload Too Large. Do not keep reading the rest of the body solely to detect an oversized request if doing so increases resource usage or connection hold time.

### 4.1. Bounded stream example

For small data that may be processed in memory, a wrapper limiting read bytes prevents downstream code from exceeding the budget:

~~~java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

final class PayloadTooLargeException extends IOException {
    PayloadTooLargeException(long limit) {
        super("Payload exceeded limit of " + limit + " bytes");
    }
}

final class LimitedInputStream extends FilterInputStream {
    private final long maxBytes;
    private long bytesRead;

    LimitedInputStream(InputStream input, long maxBytes) {
        super(input);
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be non-negative");
        }
        this.maxBytes = maxBytes;
    }

    @Override
    public int read() throws IOException {
        if (bytesRead == maxBytes) {
            int extra = in.read();
            if (extra == -1) {
                return -1;
            }
            throw new PayloadTooLargeException(maxBytes);
        }

        int value = in.read();
        if (value != -1) {
            bytesRead++;
        }
        return value;
    }

    @Override
    public int read(byte[] buffer, int offset, int length)
            throws IOException {
        if (buffer == null) {
            throw new NullPointerException("buffer");
        }
        if (offset < 0 || length < 0 || length > buffer.length - offset) {
            throw new IndexOutOfBoundsException();
        }
        if (length == 0) {
            return 0;
        }

        if (bytesRead == maxBytes) {
            int extra = in.read();
            if (extra == -1) {
                return -1;
            }
            throw new PayloadTooLargeException(maxBytes);
        }

        int allowed = (int) Math.min((long) length, maxBytes - bytesRead);
        int count = in.read(buffer, offset, allowed);
        if (count > 0) {
            bytesRead += count;
        }
        return count;
    }

    @Override
    public long skip(long amount) throws IOException {
        if (amount <= 0) {
            return 0;
        }

        byte[] discard = new byte[(int) Math.min(8192L, amount)];
        long skipped = 0;
        while (skipped < amount) {
            int count = read(
                    discard, 0,
                    (int) Math.min((long) discard.length, amount - skipped));
            if (count == -1) {
                break;
            }
            skipped += count;
        }
        return skipped;
    }

    @Override
    public boolean markSupported() {
        return false;
    }

    @Override
    public synchronized void reset() throws IOException {
        throw new IOException("mark/reset is not supported");
    }
}
~~~

The wrapper counts bytes during reads and attempts to read one extra byte to distinguish a body exactly at the limit from one exceeding the limit. The parser must read until EOF or the application must actively check remaining data; if code stops partway through the body, it cannot tell whether the unread remainder exceeds the limit. When used in an HTTP server, coordinate with the server's request-body close/drain mechanism to avoid holding sockets or corrupting connection state.

This example limits bytes read through the stream. It does not limit the number of objects a parser creates, JSON depth, decompressed size, or total memory retained by multiple concurrent requests. Those limits must be enforced separately.

## 5. Controlling compressed and decompressed data

If a request uses gzip or another content encoding, a network byte limit is not enough. A small compressed payload can decompress into huge data, creating heap or CPU pressure.

Apply at least two limits:

- **Compressed-byte limit:** bytes received over the network or after decoding transfer framing, before content decompression.
- **Decompressed-byte limit:** output bytes after decompression that the parser may consume.

Decompression ratio limits and processing time limits can also be added. A high ratio is not automatically an attack, but combined with a large payload and prolonged decompression time it can pose risk. Set limits according to valid workloads and reject when budget is exceeded.

The processing flow should count bytes on both sides:

~~~text
HTTP body
   |
   v
Limit bytes received from network
   |
   v
Decompress with bounded output
   |
   v
Enforce parser structural limits
   |
   v
Business validation and processing
~~~

Do not call a decompression function that constructs the entire byte array first and checks length afterward. Read as a stream, bound output during decompression, and stop immediately when the threshold is exceeded.

## 6. Limiting parsed payload structure

A total byte limit is still insufficient to control object counts. A small JSON payload can contain many empty elements or deeply nested structures; the parser can create a large volume of objects relative to source size.

Control the following:

- Maximum nesting depth.
- Total parsed tokens or nodes.
- Maximum elements in an array/list.
- Maximum fields in an object.
- Maximum length of each string and field name.
- Size of numbers or text values if the parser may hold large representations.
- Multipart file count and field count.
- Allowed data types and disallowed fields.

JSON parsers may offer configuration limits for nesting depth, string length, number length, or stream constraints depending on the library and version. Check the capabilities of the parser in use. If the parser lacks necessary bounds, use a streaming parser or a token-counting layer before materializing into an object graph.

Do not deserialize an arbitrary payload directly into a complex graph and check element counts afterward. Validate structure during parsing or read in small chunks.

### 6.1. Business-level limits

Byte size does not replace business limits. For example, a batch order-creation API may limit:

- At most 200 orders in one request.
- At most 100 line items per order.
- At most 64 KiB for a note.
- At most 20 filter fields in a query.
- At most 50 identifiers in a bulk lookup operation.

These limits help bound object count and work volume. Set both per-element limits and total limits, because a single request can contain many small elements that still exceed the budget when summed.

## 7. Limiting multipart and file uploads

Uploads require multiple simultaneous limits:

| Limit | Purpose |
|---|---|
| Total request bytes | Block overly large multipart bodies overall |
| Per-file bytes | Limit individual file sizes |
| Maximum file count | Prevent a single request from creating too many files |
| Field count and field size | Avoid forms with excessive metadata or large fields |
| Header/part metadata | Limit filenames, content types, and per-part headers |
| Body reception duration | Avoid holding sockets and workers too long |
| Temporary storage capacity | Protect disk or temporary storage regions |

Do not assume uploads are always written to disk. Some frameworks may hold small files in memory or buffer a portion before spilling to disk. Check threshold configurations, temporary directories, disk quotas, and temp file cleanup behavior.

For large files, stream directly to quota-controlled storage instead of reading completely into a byte array. Write chunks to a temporary file or object storage, compute checksums while streaming, and confirm completion only when all data is valid. If an upload fails, delete temporary files and release buffers per lifecycle rules.

Do not trust client-supplied filenames, extensions, or Content-Type headers to determine safe content. Validate data types per business requirements, bound archive extraction if the application processes zip/tar files, and limit entry count as well as total decompressed bytes.

## 8. Limiting query row count and result size

Unbounded queries can bring too much data into the heap. A single result page may contain entities, DTOs, Strings, collections, and additional relationships loaded by an ORM. Row limits are the baseline defense:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

The application must validate client-supplied page sizes and enforce a server-side maximum page size. Do not let clients request an arbitrarily huge page size simply because the parameter is an integer.

### 8.1. Bounded pagination

A paginated API should have:

- A default page size and a maximum page size.
- A stable sort order with a unique tie-breaker key.
- Filters bounded in quantity and size.
- Projections selecting only required columns.
- Query timeout and returned-row limits.
- A continuation mechanism that does not require materializing the entire result set.

Offset pagination is easy to understand, but very large offsets can force the database to scan or skip many rows before returning the desired page. For large or continuously growing datasets, keyset pagination is often more suitable:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = ?
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

The next cursor carries the values of the last row on the previous page. Tuple syntax and conditions depend on the database; multi-column comparison expressions can be written if the DBMS does not support tuple syntax. Ordering must be deterministic and backed by an appropriate index to avoid overly broad scans.

### 8.2. Do not use LIMIT in place of all bounds

LIMIT caps returned row count, not individual row size. A BLOB column, large JSON column, or long text column can cause even a small page to occupy substantial heap. Therefore:

- Select only needed columns; avoid SELECT *.
- Do not load BLOBs/CLOBs if the screen only needs metadata.
- Set field size limits at the write layer if business rules permit.
- Stream large content instead of materializing into Strings or byte arrays.
- Limit total bytes or total content processed during report exports.

If large files need to be downloaded, return metadata and a separate bounded download stream instead of embedding the entire content in normal query results.

### 8.3. ORMs and persistence context

ORMs may retain loaded entities in the persistence context or first-level cache. Even when a query uses a page size, code might accidentally accumulate multiple pages into a List or hold entities long-term inside a transaction.

When processing large datasets:

- Use projections/DTOs if full entities are unnecessary.
- Bound page size, process one page at a time, and drop references.
- With ORMs having long-lived persistence contexts, consider clearing/detaching via the API at appropriate transaction boundaries.
- Avoid unnecessary eager relationship loading that triggers N+1 queries or huge object graphs.
- Verify whether the driver and ORM genuinely stream/fetch in batches or still buffer everything.

A Java Stream API does not automatically mean rows are fetched one by one from the database. The driver may buffer results, the ORM may retain entities in context, and application code might call collect(toList()). Inspect actual driver, fetch size, cursor, and transaction behavior.

## 9. Reading results in batches or via streaming

When processing hundreds of thousands of records, split into bounded batches or read via cursor rather than building a giant List.

Batch pattern:

~~~java
int pageSize = 500;
long cursor = 0L;

while (true) {
    List<OrderRow> page = repository.fetchAfter(cursor, pageSize);
    if (page.isEmpty()) {
        break;
    }

    for (OrderRow row : page) {
        process(row);
        cursor = row.id();
    }
}
~~~

This example illustrates keyset pagination by ascending ID. The repository must actually bound row count and filter by ID greater than cursor; ordering and cursor must match business semantics. If processing fails mid-batch, define checkpointing and idempotency for safe reruns.

With streaming results, cursors, statements, and connections stay open while reading. Close them with try-with-resources, set query timeouts, and prevent slow downstream steps from holding connections indefinitely. A streaming pipeline can still accumulate a backlog if the consumer is slower than the producer; use bounded queues or backpressure.

Avoid:

~~~java
List<OrderRow> allRows = repository.fetchAll();
byte[] report = serialize(allRows);
return report;
~~~

The snippet above holds all rows and the serialized result in the heap simultaneously. For large reports, read in batches and write incrementally to an OutputStream or temporary file; retain only a bounded amount of data in memory.

## 10. Estimating heap budgets for requests and queries

A simple estimation model:

\[
\text{Heap held by work}
\approx
\text{concurrency}
\times
\text{retained bytes per work}
\]

Here, retained bytes per work should be measured via heap profiling or representative load testing. Do not substitute network body size because parsers and object graphs add overhead.

Hypothetical example:

- A 1 MiB JSON request creates about 4 MiB of objects and intermediate data.
- At most 20 concurrent requests of this type are allowed.
- Reference heap for this request group is about 80 MiB.

This is only an initial estimate. Add receive buffers, response buffers, caches, thread contexts, shared objects, and framework overhead; also inspect p95/p99 request sizes rather than only the mean.

For queries:

\[
\text{Query result memory}
\approx
\text{rows materialized}
\times
\text{retained bytes per row}
\]

If each mapped row retains an average of 2 KiB and a page has 500 rows, row data can take around 1 MiB for one active query. If 30 such queries run concurrently and each request holds one page, reference row data is around 30 MiB. Entity relationships, collections, duplicate objects, and buffers can push actual usage higher.

Budget for total concurrent work, not a single isolated request. A 10 MiB/request limit can still be dangerous if hundreds of requests are allowed concurrently.

## 11. Combining size limits with concurrency and timeouts

Body or page size limits reduce per-task cost, but are insufficient if concurrent tasks are unbounded. Combine:

- Max request body bytes.
- Max decompressed bytes.
- Max element or row count.
- Max page size and batch size.
- Max concurrent heavy requests.
- Queue limits by item count and total bytes.
- Timeouts for body reception, parsing, querying, and processing.
- Rate limits per client or tenant.

For example, an import endpoint might allow a max body of 5 MiB and at most 1,000 records, while allowing only 4 concurrent imports per instance. The fifth request can be rejected early or placed in a small bounded queue.

Do not hold large payloads in a queue merely waiting for a worker. If long queuing is needed, store data in quota-controlled storage and enqueue small metadata/paths. Control file/object storage lifecycles and expiration to avoid shifting leaks from heap to disk.

Timeouts must cover reading, parsing, resource waiting, and querying according to business deadlines. If only a query timeout is set while the request still holds a worker and payload during waits, heap and threads remain occupied. Upon timeout or client disconnect, cancel cancellable work, close cursors/streams, and release resources.

## 12. Behavior when limits are exceeded

Applications need consistent, diagnosable responses when data exceeds budgets:

| Scenario | Appropriate behavior |
|---|---|
| HTTP body exceeds max bytes | Reject early, typically returning 413 Payload Too Large |
| Multipart contains oversized file | Reject upload, delete created temporary data |
| JSON too deep or too many elements | Return clear validation error, do not continue materializing |
| Page size exceeds maximum | Reject or clamp to maximum per API contract |
| Query exceeds max rows/timeout | Stop query, close cursor/statement/connection per lifecycle |
| Queue byte budget full | Backpressure, reject, or persist durably per business rules |
| Concurrency budget exhausted | Return retryable overload error or enqueue in bounded queue |

Do not automatically retry oversized requests. Retrying the same payload repeats the cost and does not shrink the data. For transient overload errors, if retries are permitted, provide appropriate retry signals and recommend backoff; do not retry infinitely.

Client error responses should not expose stack traces, internal class names, or configuration details. Internal logs may record the violated limit type, observed value, and configured threshold, while avoiding logging full payloads or sensitive data.

## 13. Measurement and alerting

To verify whether limits are appropriate, track both data sizes and runtime impact.

| Group | Suggested metrics |
|---|---|
| Request | Body bytes, decompressed bytes, requests rejected for size |
| Parser | Token/node count, max depth, elements/fields, parse duration |
| Multipart | Total bytes, file count, bytes/file, temp file space |
| Query | Rows returned, page size, estimated bytes/row, query duration, timeouts |
| Concurrency | Active heavy requests, active imports, active queries |
| Queue | Queue depth, queued bytes, oldest item age, rejections |
| Heap | Allocation rate, heap used/committed, live heap after GC, GC pauses |
| Container | RSS/working set, memory limit, OOM/restarts, CPU throttling |

Record histograms for request bytes, payload bytes, page size, rows returned, and query duration. Histograms reveal p95/p99 and data distributions; averages can mask a subset of very large requests.

Set alerts when:

- The rate of size-based request rejections spikes abnormally.
- p95/p99 sizes frequently approach configured limits.
- Queue bytes or item age grows steadily.
- Allocation rate, post-GC live heap, or RSS climbs with workload.
- Query duration, pending connections, or timeouts rise alongside page size.
- Multiple concurrent large requests degrade latency for small requests.

Do not include user IDs, request IDs, free-form filenames, or payload values in metric labels due to high cardinality. Use route templates, operations, tenant tiers, or normalized data types; per-request details belong in controlled traces/logs.

## 14. Process for establishing limits

Build the limit suite using these steps:

1. **Inventory data paths:** HTTP, uploads, messages, batch imports, queries, reports, and internal APIs.
2. **Measure actual sizes:** collect distributions of body bytes, decompressed bytes, element counts, page sizes, rows, and field sizes.
3. **Measure heap expansion factor:** use JFR/heap profilers to compare input bytes against allocation and retained memory after parsing/mapping.
4. **Determine total budget:** account for heap, native/off-heap, RSS, concurrent requests, workers, queues, and headroom.
5. **Apply layered limits:** gateway, server, stream reader, parser, validation, query layer, and concurrency.
6. **Choose overflow behavior:** rejection, backpressure, pagination, streaming, or durable storage per business requirements.
7. **Test boundary data:** payloads at exact threshold, one byte over, chunked bodies, compressed bodies, deep JSON, large arrays, multi-file multiparts, and multi-row queries.
8. **Test concurrent load:** multiple large requests running together, mixed with small requests and background jobs.
9. **Observe heap/container:** inspect allocation rate, live heap, GC, RSS, queues, and latency; tune thresholds from data.
10. **Document API contracts:** publish request limits, page sizes, item caps, and limit-exceeded responses.

When testing byte limits, verify both requests with Content-Length and without Content-Length. For compressed data, test limits before and after decompression. For queries, test both page size and columns containing large data.

## 15. Common mistakes

1. **Checking only Content-Length:** misses chunked bodies, missing headers, or decompressed data.
2. **Reading the full body before checking:** heap is already allocated before the limit takes effect.
3. **Using character counts instead of bytes:** multi-byte data makes actual size differ from expectations.
4. **Limiting only compressed bytes:** payloads can expand many times larger.
5. **Limiting only row count:** a single row may hold a large BLOB or JSON value.
6. **Using LIMIT then collecting all pages into one List:** total heap still grows across the entire dataset.
7. **Assuming Stream APIs always stream from the database:** drivers or ORMs may buffer results; verify fetch/cursor behavior.
8. **Bounding queues only by item count:** variable payload sizes can push total bytes past budget.
9. **Not limiting concurrency:** individually valid requests can still exhaust the heap when run simultaneously.
10. **Failing to close cursors, streams, or temp files:** memory limits work, yet off-heap resources remain held.
11. **Retrying oversized requests:** repeats the same cost and can amplify overload.
12. **Skipping boundary tests:** payloads at exact threshold, one byte over, or multi-part uploads may hit different code paths.

## 16. Completion criteria

A reliable size-limiting system must satisfy:

- Total byte limits exist for requests and separate limits exist for decompressed data.
- Bodies are counted by actual bytes while reading; Content-Length is only an early check.
- Parsers have appropriate limits on depth, token count, element count, and field length.
- Multipart uploads limit total body, individual files, file count, fields, and temp storage.
- Business APIs cap item counts, batch sizes, and page sizes.
- Queries limit row counts, select only needed columns, and have timeouts.
- Large results are processed in batches or streams; cursors/streams/connections are closed per lifecycle.
- Queues are bounded by element count and total bytes; heavy-work concurrency is capped.
- Rejection or backpressure behavior is clear, with metrics and logs sufficient for investigation.
- Load tests confirm heap, GC, RSS, latency, and connection pools stay within budget when multiple large requests run concurrently.

Limiting requests, payloads, and query results helps applications control how much data enters the heap before object graphs and buffers grow beyond expectations. By counting actual bytes, bounding parser structures, paginating or streaming results, and capping concurrency and queues, systems can handle large data within predictable budgets and protect other requests from interference.
