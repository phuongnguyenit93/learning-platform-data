# Bounding Resources Against Abnormal Input or Load

A reporting API accepts a `size` parameter to choose how many records to export. With `size=100`, the system runs normally. Yet if a client sends `size=10000000`, the application may query millions of rows, load all data into memory, build a huge file, and hold connections open for a long time. Meanwhile, legitimate requests slow down or fail. Similar situations occur with oversized uploads, decompression expansion, deeply nested JSON, or relentless retries against an overloaded service.

In the **Security** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, resource control is part of keeping source code **reliable, understandable, and maintainable**. A system that validates data format without bounding **processing cost** can still exhaust CPU, RAM, connections, disk storage, or queues. Causes include misconfiguration, user mistakes, legitimate traffic spikes, or intentional resource exhaustion. Designs must protect availability in all these scenarios.

This lesson teaches how to **set resource budgets at the right boundaries**, reject or shed load in a controlled manner, and verify limits with tests.

After this lesson, you will be able to:

- Identify inputs and flows capable of unbounded resource consumption.
- Distinguish limits on **data size**, **computational cost**, **concurrent tasks**, **processing time**, and **request rate**.
- Apply limits across HTTP layers, parsers, business logic, databases, queues, and dependent services.
- Write Java code illustrating bounded data reading, bounded pagination, and bounded concurrency.
- Design clear overload responses without disrupting other requests.
- Test thresholds and exhaustion scenarios without generating destructive load.

## 1. Availability Is Also a Security Concern

Security goals are commonly expressed as confidentiality, integrity, and **availability**. A feature that never leaks data yet lets a single request consume all memory is still insecure. When a service cannot serve legitimate users under large inputs or traffic surges, availability is compromised.

A simple processing flow consumes multiple resources in sequence:

```text
Client
  |
  v
HTTP server ----> request receive memory, connections, concurrent requests
  |
  v
Parser ---------> CPU, nesting depth, objects allocated in memory
  |
  v
Business logic -> CPU, processing duration, intermediate objects
  |
  v
Database -------> connection pool, row counts, queries, locks
  |
  v
External API ---> connections, timeouts, dependent service quotas
  |
  v
Response -------> output construction memory, bandwidth, send duration
```

Limiting one place does not automatically protect the rest. An API might cap request body size while leaving an enormous `pageSize` allowed in the query string. An HTTP timeout might stop the client from waiting, yet server-side work keeps running without proper cancellation.

**Fundamental question:** For each input and processing step, is there an upper bound on how much resource a single request or group of requests may consume?

## 2. Identifying Which Resources Risk Exhaustion

| Resource | Cost-Amplifying Input/Scenario | Typical Consequence | Boundary Control |
| --- | --- | --- | --- |
| Memory | Request bodies, files, collections, unbounded query results | GC pressure, out-of-memory | Byte/element limits, streaming, pagination |
| CPU | High-complexity algorithms, regex, deeply nested JSON | Latency spikes, CPU starvation for other requests | Input bounds, depth limits, algorithm choice |
| Threads/concurrency | Slow external I/O blocking workers, excess background tasks | Worker exhaustion, queued requests | Semaphores, bounded pools, timeouts |
| Connections | Many HTTP requests, slow DB queries | Exhausted connection pool | Concurrency caps, timeouts, resource closing |
| Storage space | Uploads, temp files, logs, uncleaned job records | Disk/quota exhaustion | Quotas, data lifecycles, upload limits |
| Bandwidth | Unbounded downloads, oversized responses | System-wide slowdowns, higher costs | Pagination, appropriate compression, transfer quotas |
| Queues | Work arrives faster than processed | Growing backlog, RAM/disk exhaustion | Bounded queues, backpressure, load shedding |
| External services | Aggressive retries, high parallel fan-out | Quota exhaustion, cascading overload | Deadlines, retry budgets, concurrency and rate limits |

A small-looking request can trigger massive cost: for instance, a search expression forcing a full scan of a large table, or a small compressed file expanding into huge decompressed data. Hence **input size is only part of the budget**.

No universal threshold fits every product. An avatar upload API differs from an analytics import API; a background report export differs from an interactive query needing a response in seconds. Limits must reflect product needs, system capacity, and real measurements.

## 3. Setting Limits at Multiple Boundaries Instead of a Single Gate

Split limits by layer of responsibility:

1. **Request ingress:** cap request bodies, headers, rates, connection counts, and connection hold times according to reverse proxy/server capacity.
2. **Parser:** cap element counts, token counts, nesting depth, and decompressed data sizes.
3. **Business logic:** cap exported rows, cart items, search date ranges, or items per transaction.
4. **Processing resources:** cap active in-flight tasks, queue capacities, and time budgets.
5. **Dependencies:** enforce timeouts, concurrent call caps, quotas, retry budgets, and DB row limits.
6. **Output and storage:** cap response sizes, temporary file lifetimes, and pending record backlogs.

Setting limits at the outer boundary enables cheap, early rejection. Adding limits near resource consumers protects against alternate entry points like message brokers, batch jobs, or internal APIs bypassing the HTTP gateway.

For instance, never rely solely on the UI to cap `pageSize` at 100: other clients can submit larger values. The server must enforce its own constraints.

### Limits Must Be Expressed Precisely

A rule saying "files up to 5 MB" should specify:

- Binary bytes (MiB) or decimal MB?
- Does the cap apply before compression, after decompression, or both?
- Per file or across the whole request?
- Per single upload or total quota per user?
- When exceeded, does the system reject before saving or clean up temp files afterward?

Constant names should reflect units: `MAX_REQUEST_BODY_BYTES`, `MAX_PAGE_SIZE`, `MAX_ACTIVE_EXPORTS`. Generic names like `LIMIT = 100` obscure what is being protected.

## 4. Reading Request Bodies Boundedly Instead of Unbounded Loading

In Java, `InputStream.readAllBytes()` is convenient. Yet when the source is a user-controlled request or file, calling it directly can try pulling the entire stream into memory.

Illustrative example of a reader capping **maximum configured bytes**:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

final class PayloadTooLargeException extends IOException {
    PayloadTooLargeException(int maxBytes) {
        super("Payload exceeds " + maxBytes + " bytes");
    }
}

final class BoundedBodyReader {
    static byte[] read(InputStream source, int maxBytes) throws IOException {
        Objects.requireNonNull(source, "source");
        if (maxBytes < 0) {
            throw new IllegalArgumentException("Negative maxBytes");
        }

        byte[] buffer = new byte[8 * 1024];
        ByteArrayOutputStream result =
                new ByteArrayOutputStream(Math.min(maxBytes, buffer.length));
        int consumed = 0;
        int count;

        while ((count = source.read(buffer)) != -1) {
            if (count > maxBytes - consumed) {
                throw new PayloadTooLargeException(maxBytes);
            }
            result.write(buffer, 0, count);
            consumed += count;
        }
        return result.toByteArray();
    }
}
```

Usage:

```java
private static final int MAX_JSON_BODY_BYTES = 64 * 1024;

// At the request boundary, use try-with-resources or framework/server
// closing mechanisms to ensure the stream is released.
byte[] body = BoundedBodyReader.read(inputStream, MAX_JSON_BODY_BYTES);
```

Points to understand:

- Each read uses an 8 KiB buffer rather than allocating an array sized by a client claim.
- Before appending to `ByteArrayOutputStream`, code verifies total bytes stay within limit.
- Checking `count > maxBytes - consumed` avoids integer overflow when adding before comparing.
- When oversize is detected, it throws immediately and **stops accumulating data**.
- Returning `byte[]` fits small bounded payloads. Legitimate large files should be streamed with appropriate quotas and storage.

The cap governs how many bytes the method reads, yet `ByteArrayOutputStream` and `toByteArray()` can still hold **multiple copies** in memory during resizing and copying. Thus 64 KiB is an illustrative request budget, not a guarantee that total heap used is strictly 64 KiB.

The reader **does not set timeouts**, validate JSON syntax, or choose HTTP statuses. Callers must close streams, bound read duration, map `PayloadTooLargeException` to an appropriate response, and handle connection teardown per server behavior.

### Why Not Trust `Content-Length` Alone?

The `Content-Length` header helps reject early when the declared value already exceeds the limit. However, bodies can arrive via chunked encoding or pass through intermediate layers; receivers must not rely solely on the header to protect memory.

A sound policy is **rejecting early when declared size is available while still measuring actual bytes read**. Behind a reverse proxy, align limits between proxy and application, especially when compression or payload transformations differ.

## 5. Compressed Data and Parsers: Small Input Does Not Mean Low Cost

A tiny compressed file can expand into massive uncompressed data, countless sub-files, or deeply nested structures. Checking only the compressed size leaves memory or disk budgets vulnerable after decompression.

For compressed content or archives, consider:

- Capping **compressed input size** and **total decompressed size**.
- Capping entry counts, directory/nesting depth, and per-entry size.
- Capping decompression CPU/time and concurrent decompression jobs.
- Writing only to quota-bounded temp spaces with path controls and cleanup on failure.
- Streaming rather than materializing entire extracted file lists or contents in memory when possible.

For JSON/XML or tree formats, byte count is also insufficient. Many small nodes or deep nesting can build huge object trees or consume excessive parser CPU. Use parser/framework limits: **depth, token counts, element counts, field lengths, and entity expansion** where applicable.

**Do not simply raise heap or timeouts** to "fix" a parser receiving unbounded inputs. Scaling resources delays symptoms without establishing a per-request cost ceiling.

### Bytes, Characters, and Element Counts Are Three Separate Limits

In Java, `String.length()` counts UTF-16 code units, which does not directly equal UTF-8 byte size or user-perceived characters. When capping network bytes, measure bytes at intake. When capping display names by characters, define the character policy and validate at the corresponding data layer.

For instance, a string with `String.length() == 100` does not mean its UTF-8 encoding occupies exactly 100 bytes.

## 6. Bounding Lists and Pagination Right in Business Contracts

Returning to the reporting API: letting clients pick arbitrary `pageSize` or `maxRows` allows syntactically valid queries to exhaust connections, memory, and CPU.

Java 17 `record` enforcing limits:

```java
record PageRequest(int size, String cursor) {
    static final int MAX_PAGE_SIZE = 100;

    PageRequest {
        if (size < 1 || size > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                    "Page size must be between 1 and " + MAX_PAGE_SIZE);
        }
        if (cursor != null && cursor.length() > 512) {
            throw new IllegalArgumentException("Cursor is too long");
        }
    }
}
```

Here, the 1–100 range is an **illustrative policy**. If a product supports larger pages, base limits on real requirements and measured costs.

To make the constraint real, the query layer must enforce the cap on fetched rows:

```java
String sql = """
        SELECT id, customer_id, total_vnd
        FROM orders
        WHERE id > ?
        ORDER BY id
        LIMIT ?
        """;

// Prepare statement and bind parameters; never concatenate client strings:
preparedStatement.setLong(1, lastSeenId);
preparedStatement.setInt(2, pageRequest.size());
```

This SQL illustrates a DBMS supporting `LIMIT ?` and ascending-ID keyset pagination. Real cursors must ensure stable ordering, cursor integrity, and access scope for the user. In Java, `PageRequest`'s constructor checks only size and cursor length—it **does not authenticate cursor contents or access rights**.

Avoid "query everything then `subList(0, 100)`." Even if the response returns 100 items, the database and application may have processed the entire dataset. Caps must sit **before expensive work**.

### Pagination Does Not Fix Every Slow Query

A query with `LIMIT 100` can still scan or sort huge numbers of rows without proper indexes or with heavy filters. Inspect query plans, filter predicates, execution timeouts, and cursor mechanics. Full-text searches or large aggregations may require bounded time ranges or asynchronous background jobs.

## 7. Algorithmic Complexity Determines Input Cost

A single pass over `n` items typically grows linearly; nested loops over the same data can scale comparisons quadratically (`n²`). For small `n`, both look fine. For large client-controlled `n`, quadratic work can burn significant CPU.

Example finding duplicate IDs by comparing all pairs:

```java
boolean hasDuplicatesSlow(List<String> ids) {
    for (int i = 0; i < ids.size(); i++) {
        for (int j = i + 1; j < ids.size(); j++) {
            if (ids.get(i).equals(ids.get(j))) {
                return true;
            }
        }
    }
    return false;
}
```

With bounded data and sufficient memory, use a set:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

boolean hasDuplicates(List<String> ids) {
    Set<String> seen = new HashSet<>();
    for (String id : ids) {
        if (!seen.add(id)) {
            return true;
        }
    }
    return false;
}
```

The second approach generally reduces average comparisons while trading some memory, and still requires capping element counts. Contracts must specify whether `ids` may contain nulls or oversized strings. Improving algorithmic complexity **does not replace** input bounds.

### For Regex and Parsers, Watch Complexity on Unusual Inputs

Some regular expressions with nested quantifiers or overlapping alternations can take catastrophic time on user-supplied strings. Keep expressions simple, bound input length, and avoid running expensive general-purpose analyzers on untrusted data.

Example validating short codes with an explicit character class:

```java
private static final Pattern SAFE_CODE =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

boolean isValidCode(String value) {
    return value != null && SAFE_CODE.matcher(value).matches();
}
```

This snippet requires `import java.util.regex.Pattern;`. The 1–64 ASCII constraint is concise, readable, and bounds processing. When business rules require Unicode or different formats, update the rule accordingly; **never reuse this regex blindly for person names or general text**.

## 8. Bounding Concurrency So One Request Group Cannot Exhaust Workers

Suppose a report-generation service uses 8 workers for heavy tasks. Accepting hundreds of concurrent tasks without bounding active execution can overload memory and CPU even when each individual task has limits.

A semaphore can guard synchronous work:

```java
import java.util.Objects;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

final class ServiceBusyException extends RuntimeException {
    ServiceBusyException() {
        super("Too many active operations");
    }
}

final class ConcurrencyGate {
    private final Semaphore permits;

    ConcurrencyGate(int maxInFlight) {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.permits = new Semaphore(maxInFlight);
    }

    <T> T call(Supplier<T> operation) {
        Objects.requireNonNull(operation, "operation");

        if (!permits.tryAcquire()) {
            throw new ServiceBusyException();
        }
        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }
}
```

Usage:

```java
ConcurrencyGate reportGate = new ConcurrencyGate(8);

String reportId = reportGate.call(() -> reportGenerator.create(request));
```

Key characteristics:

- At most 8 calls enter the guarded section **per `ConcurrencyGate` instance** simultaneously.
- When saturated, new requests fail fast instead of piling up endlessly.
- `finally` guarantees permit release even when the operation throws.

This bounds **concurrency**, not requests per minute. Across 4 application instances with 8 permits each, total concurrency reaches 32 unless coordinated. Multi-instance deployments must consider global budgets and downstream dependency limits.

If `operation.get()` merely **starts async work and returns immediately**, the permit would release too early. In async flows, hold permits until actual completion or cancellation, covering every failure path. Do not copy this synchronous wrapper verbatim around a `CompletionStage`.

### Semaphores Do Not Replace Timeouts and Queue Caps

A stuck operation holding a permit indefinitely can cause all subsequent requests to be rejected. Pair concurrency gates with timeouts, proper cancellation, and monitoring of permit-hold duration. Any waiting queue must also be bounded.

## 9. Unbounded Queues and Retries Can Amplify Overload

Suppose 2,000 report requests arrive per minute while the system completes only 1,500. Adding leftovers to an unbounded queue accumulates backlog over time, risking RAM or disk exhaustion even without individual task errors.

A thread pool with a bounded queue in Java can be created as:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
);
```

This illustrative setup has 4 workers and at most 100 queued tasks. When full, `AbortPolicy` throws `RejectedExecutionException` at submission. Callers must map rejection to an appropriate response, track rejection metrics, and shut down the executor cleanly at application shutdown.

Do not replace `AbortPolicy` by silently spilling into a second **unbounded** queue—that merely relocates overload. Work needing durability past the request lifecycle belongs in persistent storage with job lifecycles, yet persistent storage also needs quotas, expiration, and full-queue policies.

### Retries Must Have a Budget

When a heavily loaded service returns errors, clients retrying immediately can multiply traffic. A safe retry policy requires:

- Defining which transient errors merit retrying.
- Maximum retry counts, total deadline, and backoff with jitter.
- Honoring `Retry-After` when provided by servers and supported by clients.
- Avoiding blind retries on operations with side effects lacking idempotency.
- Avoiding multiplicative retries stacked across layers (gateway, service, HTTP client).

**No retry policy cures sustained overload.** Bounded retries must pair with load shedding or work deferral.

## 10. Rate Limiting: Bounding Speed Differs from Bounding Concurrency

A user can send 10,000 tiny requests per minute even if each takes milliseconds. Semaphores cap how many run **at the same time**; when requests finish quickly, semaphores do not cap **total requests over time**.

Rate limiters typically enforce time-window budgets or token buckets. Illustrative API policy:

```text
Per-API-key limit:
- Max 60 requests per minute on interactive endpoints.
- Burst capacity explicitly configured in token bucket.
- When budget exhausted: return 429 and retry guidance if available.

System resource limits:
- Max 8 reports generating concurrently.
- Max 100 reports queued per worker pool.
- When capacity exhausted: reject or defer processing.
```

The two budgets defend against different failure modes. Real policies must identify who gets metered: account, tenant, API key, IP address, route, or a combination. IP-only limits can penalize legitimate users behind shared networks; account-only limits may miss unauthenticated endpoints.

Across multiple servers, independent per-instance counters allow higher total rates than intended. Consider centralized counters, gateway enforcement, or distributed rate-limiting schemes with concurrency-safe updates.

A rate limiter must also protect **its own state**: creating unbounded counter entries for arbitrary unauthenticated keys supplied by clients can exhaust limiter memory. Cap tracked keys, expire entries, and define policies for unauthenticated keys.

## 11. Timeouts, Deadlines, and Cancellation: Stopping Waiting Does Not Stop Work

An external service call can hang longer than the parent request's budget. Timeouts cap how long the caller waits, yet distinguish:

- **Connection timeout:** max time to establish the network connection.
- **Request/call timeout:** client-side operation budget per library semantics.
- **End-to-end deadline:** wall-clock time by which business work must complete or abort.
- **Cancellation:** a request to stop, not guaranteed to take effect immediately.

Java HTTP Client timeout configuration example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://shipping.example.test/quote"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
```

This only configures timeouts—**it is not complete request-sending code**. Chosen `BodyHandler`s affect how response bodies are consumed. When streaming bodies after headers arrive, check API docs to protect body-read duration and response size as well. Do not assume a single timeout config automatically caps bytes and parsing cost.

Once the outer request hits its deadline, letting background tasks continue burning resources adds overload. However, `Future.cancel(true)` is only an interrupt signal; processing code and I/O libraries must support safe interruption. Side effects such as DB writes or charges may already have happened, so timeouts never prove "nothing executed."

### Time Budgets Must Propagate Down the Call Chain

If an outer request has only 1 second remaining, do not start an external call allowed 10 seconds. Layers should check remaining time and reserve margin for error handling, cleanup, and responding. For operations with side effects, "unknown outcome" states may need reconciliation before retrying.

## 12. Overload Responses: Reject Clearly and Degrade Safely

When limits are exceeded, rejection behavior needs a stable contract:

| Situation | Usually Appropriate Response | Meaning |
| --- | --- | --- |
| Request body exceeds published limit | HTTP `413 Payload Too Large` | Submitted payload too big |
| Client/account exceeds rate quota | HTTP `429 Too Many Requests` | Slow down or retry per policy |
| Server temporarily out of capacity | HTTP `503 Service Unavailable` | Insufficient current capacity |
| Input violates business rules | HTTP `400` or `422` per API | Data invalid against contract |
| External dependency fails to reply in time | Potentially `504 Gateway Timeout` when acting as gateway | Upstream or transit failure |

These are common conventions; not every framework maps them automatically without configuration. `Retry-After` helps with some 429 or 503 responses when meaningful guidance exists. Avoid inventing arbitrary retry delays if recovery time is unknown.

**Graceful degradation** keeps essential capabilities running without breaking invariants. Hiding product recommendations when the recommendation service is overloaded can make sense. However, never skip authorization checks or payment verification just to answer faster.

Resource-protection rejections must communicate failure clearly; never turn errors into fake successes like empty lists, zero fees, or "saved" statuses when work did not complete.

## 13. Fairness Across Users and Workloads

Global request caps alone allow one tenant submitting heavy tasks to consume the entire system's capacity. Multi-tenant designs may need:

- Per-tenant or per-API-key quotas and concurrency caps.
- System-wide caps protecting shared infrastructure.
- Appropriate priority for interactive work over large batch jobs.
- Caps keeping one large job from monopolizing connections or CPU.
- Queue management and fair capacity scheduling.

**Global and per-tenant limits can coexist.** For example, tenant A gets at most 3 concurrent reports while the system allows 12 total. Multi-instance deployments must specify whether limits apply per instance, per cluster, or globally.

Never assume "100 requests/minute per account" costs the same for every request. Exporting a year's reports is far heavier than checking one order's status. **Cost-weighted budgets** may help, provided complexity stays justified by real load evidence.

## 14. Putting It Together: A Reporting API Example

Suppose product requirements call for an order report over a date range, returning one page at a time. Trace risks along the path:

```text
GET /reports/orders?from=...&to=...&size=...
  |
  +-- Validate:
  |     size from 1 to 100
  |     max date range per policy
  |     tenant authorized to view data
  |
  +-- Admission control:
  |     per-tenant rate quota
  |     cap on active concurrent queries
  |
  +-- Query:
  |     parameterized statement
  |     stable ORDER BY and LIMIT
  |     query timeout and appropriate indexes
  |
  +-- Build response:
  |     serialize single bounded page
  |     never load entire table into memory
  |
  +-- Return:
        data + next-page cursor
        or clear limit-exceeded / overload error
```

If users need CSV downloads of millions of rows, interactive paginated APIs are usually the wrong path. Offload to background export jobs returning a job ID and status endpoint—while still applying **quotas, active-job caps, max file sizes, TTLs, and file cleanup** to background exports.

### Combining Limits into a Verifiable Budget

| Boundary | Illustrative Policy | What to Test |
| --- | --- | --- |
| Query parameter | `size` in 1–100 | 0 and 101 rejected |
| Date range | Max 31 days | Start date > end date; oversized span |
| Concurrent queries | Max 8 per instance | 9th request does not consume a worker |
| Database | Read only one ordered page | Row count never exceeds 100 |
| Response | Byte/item caps | Oversized results blocked or offloaded to export job |
| Tenant rate | Policy-defined quota | Excess rate rejected without starving other tenants |
| Background jobs | Bounded queue and TTL | Full queues or expired jobs handled cleanly |

Numbers in this table **are not production defaults to copy**. Measure real traffic, concurrency, and per-operation cost to choose system thresholds.

## 15. Testing Resource Boundaries with Controlled Inputs

Testing limits does not require sending massive data to "see if it crashes." Use small thresholds in tests and verify exact behavior around the boundary.

JUnit 5 example for `BoundedBodyReader` from Section 4:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.io.ByteArrayInputStream;

class BoundedBodyReaderTest {
    @Test
    void acceptsExactlyTheAllowedBytes() throws Exception {
        byte[] data = new byte[] {1, 2, 3, 4};

        byte[] result = BoundedBodyReader.read(
                new ByteArrayInputStream(data), 4);

        assertArrayEquals(data, result);
    }

    @Test
    void rejectsOneByteOverTheLimit() {
        byte[] data = new byte[] {1, 2, 3, 4, 5};

        assertThrows(PayloadTooLargeException.class, () ->
                BoundedBodyReader.read(
                        new ByteArrayInputStream(data), 4));
    }

    @Test
    void rejectsInvalidLimit() {
        assertThrows(IllegalArgumentException.class, () ->
                BoundedBodyReader.read(
                        new ByteArrayInputStream(new byte[0]), -1));
    }
}
```

Pagination tests:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PageRequestTest {
    @Test
    void allowsBoundarySizes() {
        assertEquals(1, new PageRequest(1, null).size());
        assertEquals(100, new PageRequest(100, null).size());
    }

    @Test
    void rejectsOversizedPage() {
        assertThrows(IllegalArgumentException.class, () ->
                new PageRequest(101, null));
        assertThrows(IllegalArgumentException.class, () ->
                new PageRequest(0, null));
    }
}
```

These tests verify **logical limits**. They do not fully test HTTP servers, decompressed bodies, connection pools, or real databases. Complement them with appropriate test types:

- **Unit tests:** below threshold, at threshold, above threshold, null/negative args, rejection when permits run out.
- **Integration tests:** HTTP statuses for oversized bodies, query timeouts, stream cleanup, real proxy/server limits, temp-file cleanup.
- **Controlled concurrency tests:** hold N in-flight tasks, verify task N+1 is rejected, verify capacity recovers once tasks finish.
- **Load tests in isolated environments:** ramp toward expected limits while tracking CPU, RAM, threads, connections, queues, and error rates without touching production.
- **Failure tests:** slow external services or full queues; verify clean rejection and recovery once load subsides.

Set **explicit assertions** for outcomes. A test asserting only "no exception thrown" does not prove resource limits hold.

## 16. Observing, Measuring, and Tuning Limits

No limit stays right forever as traffic or product features evolve. Measure to decide whether to tighten, raise, or split budgets.

Useful telemetry signals:

- Rejection counts by reason: body too large, over quota, out of permits, queue full.
- Request/response sizes and payload percentiles, with enough context to understand cost.
- Active task counts, queue depth, queue wait time, and processing time.
- Heap memory, GC frequency, CPU, thread counts, and active connections.
- Latency/error rates of databases and external services; retry counts.
- Growth rate of temp files, logs, storage usage, and pending jobs.
- Differences across tenant tiers and operation types.

Never log full request bodies or sensitive payloads just to analyze overload. Log **byte counts, operation types, rejection reason codes, and correlation IDs** under appropriate logging policies.

When raising limits, consider impacts on legitimate clients: some users may need large exports served via background jobs rather than opening interactive APIs indefinitely. Re-test real load before raising caps; if underlying queries or algorithms are inefficient, raising limits can make outages worse.

## 17. Practices That Seem Reasonable Yet Increase Risk

**"Just check `Content-Length`."** Data can pass through layers, use chunked transfer, or expand during decompression. Measure actual bytes at consumption time.

**"Read everything into RAM first, then check size."** Memory is already consumed before rejection can happen. Enforce limits while reading.

**"Timeouts are enough."** Timeouts do not bound payload size, CPU complexity, or concurrent tasks; nor do they guarantee remote work stopped.

**"Unbounded queues never lose work."** Unbounded queues can exhaust RAM/disk and drive wait times past usefulness. Quotas, caps, and overload policies are required.

**"Retrying every error makes the system resilient."** Aggressive retries amplify load on struggling services and risk duplicating operations with side effects.

**"Return an empty list when the database is overloaded."** This masks system errors as valid business results, corrupting displayed data and hindering diagnosis.

**"Giving every account the exact same quota is fair."** Operations vary wildly in cost; limits by operation type or actual cost may be needed.

**"Adding more heap or pool connections fixes it."** Scaling resources helps legitimate demand, yet cannot replace bounds, backpressure, and efficient algorithms.

**"Having a rate limiter eliminates DoS risk."** Rate limiters are only one layer. Single requests can still be costly, alternate data sources can bypass caps, and limiter state itself needs resource bounds.

## 18. Applied Scenarios

### Scenario A: Search API with Arbitrary Pagination

`/products/search?pageSize=...` queries the database and loads all matches into a `List` before slicing the page. When a client requests 100,000 results, memory spikes.

Identify the missing boundary, where `MAX_PAGE_SIZE` belongs, and why database `LIMIT` beats fetching everything and slicing. Which values just below, at, and above the threshold should be tested?

### Scenario B: Deeply Nested JSON Import

An endpoint caps requests at 1 MB, yet the parser can build a very deep JSON tree. Repeated unusual payloads spike CPU and latency.

Propose additional parser limits, ways to bound concurrency, and metrics showing parser CPU saturation. No destructive payloads are needed to answer.

### Scenario C: Email-Sending Queue

An email service processes 100 tasks/minute, yet a campaign enqueues 20,000 tasks at once. Its in-memory queue is unbounded, risking OOM.

Design queue caps, durable storage, and rejection responses when full. If senders retry, what mechanism prevents duplicate tasks?

### Scenario D: Per-Tenant Limits

One legitimate enterprise customer runs many heavy exports simultaneously, tying up all workers and stalling other tenants.

Distinguish per-tenant limits from global limits, propose a fair capacity-sharing mechanism, and describe how to measure impact after rollout.

### Scenario E: Compressed File Uploads

A system caps uploaded archives at 10 MB without checking decompressed size, entry counts, or temporary disk space.

List needed budgets and validation points before business processing begins. If a limit trips mid-way, which resources must be released?

### Scenario F: Slow Shipping Quotes

An API calls a carrier with a 15-second timeout, while the whole interactive request must respond within 3 seconds. Clients immediately retry on failures.

Identify issues with deadlines, concurrency, and retries. If the external call has side effects, how do you distinguish "timed out" from "never executed"?

For each scenario, structure answers as: **input/load flow → exhaustible resource → where to bound → behavior when exceeded → tests/metrics proving effectiveness**.

## 19. Key Takeaways

A reliable system knows **how much resource each input can consume** and **what it does when it cannot accept more work**.

- Bound data sizes **before and during reading**, while controlling decompressed sizes and parser complexity.
- Bound item counts in business contracts and queries, not just by slicing already-loaded lists.
- Distinguish **rate**, **concurrency**, **queue capacity**, **timeouts**, and **deadlines**; each protects a different dimension.
- Use quotas, admission control, backpressure, and budgeted retries to prevent heavy load from degrading the entire system.
- Reject overload with explicit contracts; never skip critical security checks or return fake success data.
- Monitor resource usage and test boundaries with controlled inputs.
- Base thresholds on real requirements and measured capacity rather than copying illustrative numbers into production policies.

Source code with explicit resource limits helps maintainers understand an operation's cost, predict overload behavior, and protect system availability even under abnormal inputs or request rates.
