# Collecting Paginated Data with Quotas and Resumability

An integration system needs to download an entire product catalog from a partner to synchronize it into an internal data store. The API returns pages containing a list of items and a cursor for the next page. The provider enforces a limit of **60 requests per minute per API key**; when the quota is exceeded, the API returns **HTTP 429** with a **`Retry-After`** header. A job may run for tens of minutes, survive redeployments, experience network drops, or crash between writing data and saving its reading position.

A simple `while (hasNext) { callApi(); save(items); }` loop is not enough. Retrying without bounds worsens quota exhaustion. Saving the cursor before committing data risks losing records on a crash. Committing data first and crashing before saving the checkpoint causes a page to be re-read; the sink must handle duplicates safely. If two instances run the same job simultaneously, they can race on cursors and blow through the quota even when each instance rate-limits itself properly.

In this hands-on exercise, you will build a **synchronous, resource-bounded, quota-compliant, resumable collector**. Each page is fetched sequentially by cursor, persisted to the sink via idempotent upserts, and only then is the checkpoint committed. On 429, the client parses `Retry-After`, waits within its deadline, or persists a paused state to resume later. An active job must hold an owner/lease so two workers never advance the same checkpoint concurrently.

This lesson belongs to module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, chapter **Hands-on Exercises**. The module teaches how to design reliable HTTP clients for service integrations: URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, observability, and testing abnormal network conditions. Examples use **Java 21+, Spring Framework 6.1+ `RestClient`, JUnit 5, and MockWebServer**. No additional `SPECIAL_NOTE` applies.

Upon completion, you will be able to:

- Distinguish **offset/page-number, keyset, and cursor pagination** and pick the right model for a provider contract.
- Build a collector with bounded page size, max pages, deadline, cancellation, and bounded memory.
- Read **429, `Retry-After`, `RateLimit-Limit`, `RateLimit-Remaining`, and `RateLimit-Reset`**.
- Apply bounded retries/backoff/jitter, never retrying earlier than permitted by the provider and never exceeding the overall deadline.
- Distinguish a **per-process rate limiter** from a quota shared across multiple instances/API keys.
- Design a **durable checkpoint** holding query fingerprint, cursor, snapshot, page count, and version.
- Persist page data before advancing the checkpoint, using idempotent upserts to tolerate crashes and replays.
- Coordinate concurrent jobs with leases/optimistic locking and prevent processing the same cursor twice.
- Write integration tests for pagination, 429, `Retry-After`, crash/replay, cursor loops, and quotas.
- Monitor progress, attempts, remaining quota, lag, duplicate records, and pause/failure states.

> **Example scope:** The `/v1/items` API, headers, and JSON payloads here are synthetic contracts. `RateLimit-*` per RFC 9333 or provider `X-RateLimit-*` headers may differ in syntax and semantics; always follow the target API documentation. Retry delays, page sizes, and quotas are illustrative numbers, not universal production defaults. Code fragments are practice guides requiring compilation and testing against an actual dependency BOM. No real provider credentials or production data appear in this lesson.

## 1. Problem Statement and Acceptance Criteria

### 1.1. Scenario

~~~http
GET /v1/items?limit=100
Accept: application/json
Authorization: Bearer <token>
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
RateLimit-Limit: 60
RateLimit-Remaining: 57
RateLimit-Reset: 42

{
  "items": [
    {"id":"item-001","name":"Cable"},
    {"id":"item-002","name":"Adapter"}
  ],
  "nextCursor":"opaque-cursor-2",
  "hasMore":true,
  "snapshotId":"catalog-snapshot-2026-12-11"
}
~~~

Next page:

~~~http
GET /v1/items?limit=100&cursor=opaque-cursor-2
~~~

When quota is exceeded:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 12
RateLimit-Limit: 60
RateLimit-Remaining: 0
RateLimit-Reset: 12
Content-Type: application/problem+json
~~~

Sample responses represent **100 records per page in the real API**, though the snippet shows two records for readability. The cursor is an **opaque token**: the client stores and returns the exact string issued by the provider without decoding, incrementing numbers, or concatenating strings.

### 1.2. Acceptance Criteria

The collector is considered complete only when:

1. All pages belonging to the same query/snapshot are read in contract order.
2. Pages are never skipped on 429, 503, or transient transport errors.
3. Retry counts, page counts, total duration, response bytes, and concurrency stay within bounds.
4. Every item is upserted by a stable identity; replaying a page never creates duplicate business records.
5. Checkpoints advance only after page data is committed.
6. Restarting from a checkpoint does not restart from the beginning while the cursor remains valid.
7. If the cursor expires or the snapshot changes, the job halts in a restart/reconcile-required state rather than silently skipping pages.
8. Two workers never own the same job/checkpoint simultaneously.
9. The job honors quotas **across all instances sharing a credential**, not merely within a single JVM.
10. Metrics/logs report pages/items/attempts, remaining quota, last cursor fingerprint, pause/failure states, and runtime duration.

### 1.3. Lab Deliverables

At the end of the lab, you should have:

- A `PageSource` issuing HTTP calls and returning pages + quota metadata.
- A `QuotaGate` regulating request starts.
- A `RetryPolicy` handling 429/503/transport failures under a deadline.
- A `CheckpointStore` persisting resume positions.
- An `IdempotentSink` writing data by stable item ID.
- A `PageCollector` orchestrating pagination and commit order.
- JUnit tests for success, 429, crash/replay, invalid cursor, concurrency conflict, and cancellation.

## 2. Pagination: Choosing the Right Model Before Writing the Loop

### 2.1. Offset/Page-Number Pagination

Example:

~~~http
GET /items?page=3&size=100
~~~

Pros: easy to checkpoint (`page=3`), easy to estimate page count if the provider returns a total count, and sometimes fetchable in parallel. Cons: if records are inserted or deleted between pages, offsets **drift**, causing duplicates or missing records. A page-number checkpoint is safe only if the provider guarantees snapshot/stable ordering or underlying data does not shift offsets.

### 2.2. Keyset Pagination

Example:

~~~http
GET /items?afterId=SKU-00999&limit=100
~~~

The provider selects records with keys greater than the current cursor. With stable ordering and unique keys, inserts at the head are far less likely to shift pages than offsets. However, the sort key must include a **unique tie-breaker**; if sorting by `createdAt` where multiple rows share timestamps, sort by `(createdAt, id)` rather than timestamp alone.

### 2.3. Cursor Pagination

Example:

~~~json
{
  "items": [],
  "nextCursor": "opaque-cursor-2",
  "hasMore": true
}
~~~

A cursor can encode server-side snapshot IDs, filters, sort position, tenant, expiry, or cryptographic signatures. The client must:

- Store the cursor verbatim without modifying it.
- Bind the cursor to its exact **query fingerprint** and snapshot.
- Never reuse a cursor from one API/tenant/filter on another query.
- Never log raw cursors if they may contain sensitive data or access capabilities.
- Handle expired cursors per contract (restart snapshot, full rescan with deduplication, or manual recovery).

### 2.4. Quick Comparison

| Model | Minimum checkpoint | Key considerations |
| --- | --- | --- |
| **Page number/offset** | Page index, page size | Data mutations can cause skips/duplicates. |
| **Keyset** | Last unique sort key | Stable ordering and unique tie-breaker required. |
| **Cursor** | Opaque `nextCursor` + snapshot | Tokens can expire/invalidate and cannot be synthesized. |

### 2.5. Choosing Cursor Pagination in This Exercise

We use `nextCursor` because it models providers that maintain snapshots and control traversal. A `null` cursor means **the first page**. `nextCursor == null` and `hasMore == false` denote the terminal page per contract. If `hasMore == true` while `nextCursor == null`, the response is invalid: stop the job instead of looping forever or marking complete.

### 2.6. Never Infer hasMore From Item Count

A page with fewer than `pageSize` items can still have subsequent pages, and an empty page can be either terminal or a provider anomaly depending on contract. Rely on `hasMore`/`nextCursor` or link relations defined by the API. Never assume `hasMore = items.size() == pageSize` unless the provider explicitly guarantees it.

## 3. Quotas and HTTP Rate Limiting

### 3.1. 429 Is a Throttling Signal, Not an Error to Retry Immediately

**HTTP 429 Too Many Requests** indicates the client exceeded the server's request rate policy. Responses may include **`Retry-After`** hinting when to retry. An immediate retry loop:

~~~text
GET page 8 -> 429
retry immediately -> 429
retry immediately -> 429
... thousands of requests
~~~

creates a retry storm, increases quota pressure, and disrupts other callers sharing the credential. Upon receiving 429, the collector must **stop issuing new requests**, compute delay from `Retry-After`, update the quota gate, and retry only if budget remains.

### 3.2. Two Common Forms of Retry-After

~~~http
Retry-After: 12
~~~

Delta seconds: wait at least 12 seconds.

~~~http
Retry-After: Fri, 11 Dec 2026 10:30:00 GMT
~~~

HTTP-date: compute remaining duration until that timestamp using a wall clock. Once the delay duration is computed, use a **monotonic clock** to time the in-process wait. If the header is unparseable, fall back to a bounded policy; never fail parsing and retry immediately.

### 3.3. RateLimit Headers

~~~http
RateLimit-Limit: 60
RateLimit-Remaining: 57
RateLimit-Reset: 42
~~~

These fields communicate the quota limit, remaining requests, and time until reset per standard or provider semantics. RFC 9333 defines `RateLimit-*` fields; real APIs may use `X-RateLimit-*` or custom schemas. **Read the provider docs**—never assume every reset value is a Unix timestamp or every header value is an integer.

### 3.4. Quota Keys Must Reflect Server Scoping

Quotas may be enforced per:

- API key or OAuth client ID.
- Tenant/merchant/account.
- Endpoint family or resource.
- IP address or organization.
- Aggregate requests across all regions/instances.

A local JVM rate limiter throttles **only that process**. If 10 instances share one API key, each permitting 60 requests/minute emits up to 600 requests/minute total, blowing past a 60/minute provider quota. Use a distributed limiter / shared coordinator or explicitly partitioned quotas approved by the provider.

### 3.5. Distinguishing Request Rate From Page Rate

One page may require:

- 1 page GET.
- 1 retry GET after 429.
- 1 token refresh call.
- 1 status reconciliation GET.

Provider quotas normally count **HTTP attempts**, not committed pages. Metrics must separate `pages_committed` from `http_attempts` and `retry_attempts`.

### 3.6. Quota Gate Sits Before Every HTTP Attempt

~~~mermaid
flowchart TD
    A["Next page cursor"] --> B["Overall deadline check"]
    B --> C["Acquire shared quota permit"]
    C --> D["HTTP attempt"]
    D --> E{"Status"}
    E -->|200| F["Persist page then checkpoint"]
    E -->|429| G["Parse Retry-After / update quota gate"]
    E -->|503/transient| H["Bounded retry decision"]
    G --> I["Wait or durably pause"]
    H --> B
    I --> B
    F --> J{"hasMore?"}
    J -->|Yes| A
    J -->|No| K["Complete job"]
~~~

A quota permit must be acquired **before every HTTP send**, including retries. Never acquire one permit outside the retry loop and let retries bypass the limiter.

## 4. Defining Job and Checkpoint Contracts

### 4.1. Job Key and Query Fingerprint

A checkpoint holds more than just a cursor—it binds to the job's identity:

~~~text
jobKey = "catalog-sync:tenant-42"
queryFingerprint = SHA-256(
  endpointVersion + tenant + filters + sort + pageSize + snapshotPolicy
)
pageSize = 100
snapshotId = "catalog-snapshot-2026-12-11"
nextCursor = "opaque-cursor-2"
pagesCommitted = 7
complete = false
version = 8
~~~

If restarting with a **different filter, different tenant, incompatible page size, or different API version**, never resume from the old cursor. Cursors are usually valid only within their original query context. Compute `queryFingerprint` by hashing canonical query configuration—never include access tokens or secrets in the fingerprint.

### 4.2. Illustrative Checkpoint Schema

~~~sql
CREATE TABLE pagination_checkpoint (
    job_key             VARCHAR(200) PRIMARY KEY,
    query_fingerprint   VARCHAR(128) NOT NULL,
    next_cursor         TEXT,
    snapshot_id         VARCHAR(200),
    pages_committed     BIGINT NOT NULL,
    complete            BOOLEAN NOT NULL,
    version              BIGINT NOT NULL,
    fencing_token       BIGINT NOT NULL DEFAULT 0,
    updated_at           TIMESTAMP NOT NULL
);
~~~

This schema is illustrative; production dialects may need `TIMESTAMPTZ`, encrypted cursor columns, length bounds, or JSON metadata. If cursors hold sensitive state, **encrypt at rest** and redact from logs.

### 4.3. Checkpoints Must Store the Next Page's Cursor

After fetching `opaque-cursor-7` and committing its items:

~~~text
current request cursor = opaque-cursor-7
response nextCursor    = opaque-cursor-8
sink commit            = page 8 data durable
checkpoint nextCursor  = opaque-cursor-8
pagesCommitted         = 8
~~~

On restart, the collector requests **`opaque-cursor-8`**. Saving the current request cursor instead re-reads page 8 (safe with an idempotent sink, though wasting quota). Saving the next cursor **before the sink commits** risks skipping the current page and losing data on a crash.

### 4.4. Checkpoint and Sink: Commit Order Matters

~~~mermaid
sequenceDiagram
    participant C as Collector
    participant P as Provider
    participant S as Data Sink
    participant K as Checkpoint Store
    C->>P: GET page with cursor N
    P-->>C: items + nextCursor N+1
    C->>S: Upsert page N items
    S-->>C: Commit successful
    C->>K: Save nextCursor N+1
    K-->>C: Checkpoint committed
~~~

**Sink commits first, checkpoint second.** If the process crashes between commits, the page replays and idempotent upserts deduplicate safely. If the checkpoint commits before the sink and the process crashes, the page is skipped and data is lost. When sink and checkpoint share one database, committing both in **a single transaction** gives stronger atomicity.

### 4.5. At-Least-Once Is the Realistic Guarantee

When the provider, sink, and checkpoint do not share a single distributed transaction, collectors normally provide **at-least-once page processing**. A page may be read and processed again. With an idempotent sink, the resulting business state is effectively once per business identity. Never claim end-to-end exactly-once solely because a checkpoint is persisted.

### 4.6. Leases/Locks to Prevent Two Workers on One Job

A versioned checkpoint row enables optimistic locking to catch update races, yet you still need a **job lease** or ownership token to stop two collectors from fetching cursors simultaneously. Leases should carry an owner ID, expiry/heartbeat, and a monotonic fencing/version token. A worker whose lease expired must not persist writes/checkpoints after a newer worker takes ownership.

### 4.7. Cursor Expiration

Providers may return 400/410 when a cursor or snapshot expires. Follow the contract:

- If the provider supports restarting/resuming snapshots, start a new run/snapshot with deduplication.
- If a status endpoint exists for cursors, inspect job/provider state first.
- If a full rescan is required, mark **`RESTART_REQUIRED`**; never silently reset the checkpoint.
- If data lacks idempotency or stable keys, stop and request reconciliation.

### 4.8. Never Expose Cursors in Logs or Metrics

Cursors can embed filter/snapshot state or signed tokens. Log a **cursor hash/fingerprint** and page index, never raw cursors. Never use cursors as metric labels, as cardinality explodes with every page.

## 5. Designing Collector Components

### 5.1. Separation of Responsibilities

~~~mermaid
flowchart TD
    A["PageCollector"] --> B["PageSource / RestClient"]
    A --> C["QuotaGate"]
    A --> D["RetryExecutor"]
    A --> E["IdempotentSink"]
    A --> F["CheckpointStore"]
    A --> G["JobLease"]
    B --> H["Provider API"]
    E --> I["Target database"]
    F --> I
    C --> J["Shared quota coordinator"]
~~~

`PageCollector` orchestrates order and the state machine; `PageSource` owns only the HTTP contract; `QuotaGate` paces request starts; `RetryExecutor` governs delays/attempts; the sink writes records idempotently; the checkpoint store persists resume positions. Decoupling allows unit testing quotas/checkpoints without an HTTP server, and integration testing HTTP without a production database.

### 5.2. Data Types

~~~java
import java.util.List;

public record CatalogItem(String id, String name) {
}

public record PageResponse<T>(
        List<T> items,
        String nextCursor,
        Boolean hasMore,
        String snapshotId) {
    public PageResponse {
        if (items == null) {
            throw new IllegalArgumentException("items field is required");
        }
        if (hasMore == null) {
            throw new IllegalArgumentException("hasMore field is required");
        }
        if (snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("snapshotId is required");
        }
        items = List.copyOf(items);
    }
}

public record QuotaSnapshot(
        Long limit,
        Long remaining,
        Long resetAfterSeconds) {
}

public record FetchedPage<T>(
        PageResponse<T> page,
        QuotaSnapshot quota) {
}
~~~

If the provider permits `null` item entries, `List.copyOf` rejects them—usually desirable for catalog records, though verify the contract. **`snapshotId`** should remain constant throughout a run when the provider promises snapshot consistency.

### 5.3. Component Interfaces

~~~java
import java.time.Duration;
import java.util.List;

public interface PageSource<T> {
    FetchedPage<T> fetch(String cursor, int pageSize);
}

public interface IdempotentSink<T> {
    void upsertPage(String jobKey, List<T> items);
}

public interface CheckpointStore {
    Checkpoint loadOrCreate(
            String jobKey, String queryFingerprint);

    void saveAfterSinkCommit(
            Checkpoint next, long expectedVersion,
            long fencingToken);
}

public interface QuotaGate {
    void acquire(Deadline deadline);
    void observe(QuotaSnapshot snapshot);
    void deferFor(Duration delay);
}

public interface JobLease extends AutoCloseable {
    void assertOwned();
    long fencingToken();
    @Override
    void close();
}
~~~

**`saveAfterSinkCommit`** runs only after the sink confirms a durable commit. The store must check both expected version and owner fencing token so stale workers cannot overwrite newer checkpoints. If sink and checkpoint share a database, combine them in one transaction rather than two separate commits.

### 5.4. Checkpoint Record

~~~java
public record Checkpoint(
        String jobKey,
        String queryFingerprint,
        String nextCursor,
        String snapshotId,
        long pagesCommitted,
        boolean complete,
        long version) {

    public static Checkpoint initial(
            String jobKey, String queryFingerprint) {
        return new Checkpoint(
                jobKey, queryFingerprint, null,
                null, 0, false, 0);
    }
}
~~~

A `null` cursor in the initial checkpoint fetches the first page. Once the terminal page commits, `complete=true` and `nextCursor=null`. On restart, an already-complete job does not re-fetch. Query fingerprint mismatches must fail explicitly without overwriting prior checkpoints.

### 5.5. Job Specification

~~~java
import java.time.Duration;

public record JobSpec(
        String jobKey,
        String queryFingerprint,
        int pageSize,
        long maxPages,
        Duration maxRunDuration) {

    public JobSpec {
        if (jobKey == null || jobKey.isBlank()) {
            throw new IllegalArgumentException("jobKey required");
        }
        if (queryFingerprint == null || queryFingerprint.isBlank()) {
            throw new IllegalArgumentException("queryFingerprint required");
        }
        if (pageSize < 1 || pageSize > 500) {
            throw new IllegalArgumentException("pageSize out of range");
        }
        if (maxPages < 1 || maxRunDuration.isNegative()
                || maxRunDuration.isZero()) {
            throw new IllegalArgumentException("invalid job limits");
        }
    }
}
~~~

The 500-item `pageSize` cap and `maxRunDuration` are **application/provider-specific policies**, not universal HTTP limits. If the provider caps pages at 100, set max=100; if payloads are huge, reduce page size and bound response bytes.

## 6. RestClient PageSource: Status, Body, and Quota Headers

### 6.1. Exception Retaining Metadata

~~~java
public final class RetryablePageFailure
        extends RuntimeException {
    private final int status;
    private final String retryAfter;
    private final QuotaSnapshot quota;

    public RetryablePageFailure(
            int status,
            String retryAfter,
            QuotaSnapshot quota) {
        super("Retryable provider response: HTTP " + status);
        this.status = status;
        this.retryAfter = retryAfter;
        this.quota = quota;
    }

    public int status() { return status; }
    public String retryAfter() { return retryAfter; }
    public QuotaSnapshot quota() { return quota; }
}
~~~

Never place raw error bodies in exception messages. You may include a sanitized provider request ID for tracing, but never expose `Authorization` or cursors.

### 6.2. Parsing Quota Snapshots

~~~java
import org.springframework.http.HttpHeaders;

static QuotaSnapshot readQuota(HttpHeaders headers) {
    return new QuotaSnapshot(
            parseLong(headers.getFirst("RateLimit-Limit")),
            parseLong(headers.getFirst("RateLimit-Remaining")),
            parseLong(headers.getFirst("RateLimit-Reset")));
}

static Long parseLong(String value) {
    if (value == null) return null;
    try {
        return Long.parseLong(value.trim());
    } catch (NumberFormatException ignored) {
        return null;
    }
}
~~~

This parses simple numeric headers used in the fixture. Providers using Structured Fields or epoch-second `X-RateLimit-Reset` need dedicated contract parsers. Never turn `null`/invalid headers into `quota=0`; **unknown** must remain distinct from **exhausted**.

### 6.3. Complete RestClientPageSource

~~~java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestClientPageSource
        implements PageSource<CatalogItem> {
    private final RestClient client;
    private final ObjectMapper mapper;

    public RestClientPageSource(
            RestClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public FetchedPage<CatalogItem> fetch(
            String cursor, int pageSize) {
        return client.get()
                .uri(builder -> {
                    var uri = builder.path("/v1/items")
                            .queryParam("limit", pageSize);
                    if (cursor != null) {
                        uri.queryParam("cursor", cursor);
                    }
                    return uri.build();
                })
                .accept(MediaType.APPLICATION_JSON)
                .exchange((request, response) -> {
                    int status =
                            response.getStatusCode().value();
                    HttpHeaders headers = response.getHeaders();
                    QuotaSnapshot quota = readQuota(headers);

                    if (status == 429 || status == 503) {
                        throw new RetryablePageFailure(
                                status,
                                headers.getFirst(HttpHeaders.RETRY_AFTER),
                                quota);
                    }
                    if (status < 200 || status >= 300) {
                        throw new IllegalStateException(
                                "Provider HTTP status " + status);
                    }

                    PageResponse<CatalogItem> page =
                            mapper.readValue(
                                    response.getBody(),
                                    new TypeReference<
                                            PageResponse<CatalogItem>>() {});
                    if (page == null) {
                        throw new IllegalStateException(
                                "Empty page response");
                    }
                    return new FetchedPage<>(page, quota);
                });
    }
}
~~~

Here **`exchange`** reads status and `Retry-After` before decoding a success body. The callback handles status classification directly rather than relying on `retrieve()` status handlers. Spring closes the response when the callback returns; retaining streams/buffers outside the callback requires different ownership handling. Production should distinguish 400 cursor-expired, 401/403, 404, 429/503, and response schema errors in an explicit taxonomy.

### 6.4. Building the Upstream RestClient Bean

~~~java
import org.springframework.web.client.RestClient;

RestClient catalogClient = RestClient.builder()
        .baseUrl("https://catalog.example.test")
        .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .requestFactory(configuredPooledRequestFactory)
        .build();

PageSource<CatalogItem> source =
        new RestClientPageSource(catalogClient, objectMapper);
~~~

**`configuredPooledRequestFactory`** and **`objectMapper`** are managed and injected by the application. Never build a new `RestClient`, request factory, or connection pool per page. Auth interceptors must fetch valid tokens per request and enforce origin boundaries. Never log raw cursors or Bearer tokens.

### 6.5. Body and Error Responses

429/503 are classified before decoding the success DTO. If parsing problem bodies, read bounded bytes and preserve the actual status. On HTTP 200 with an empty body, malformed JSON, or missing `nextCursor` when `hasMore=true`, halt the job as **`PROVIDER_CONTRACT_FAILURE`**—never treat it as the final page. Cap response body bytes/decoder limits and fail safely when exceeded.

### 6.6. Cursors in Query Strings

Cursors are opaque strings and must be encoded as query parameters via `UriBuilderFactory`. Never manually concatenate query strings or double-encode. Test cursors containing `+`, `/`, `=`, `%`, and Unicode; the provider must receive the exact original logical token after URI decoding. If cursors are very long or sensitive, a provider may offer POST-based pagination or token headers instead of query strings.

## 7. Deadlines, Retry-After, and Bounded Retries

### 7.1. Deadline for a Single Job Run

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

public record Deadline(long atNanos) {
    public static Deadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("positive budget required");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = atNanos - System.nanoTime();
        return nanos <= 0 ? Duration.ZERO : Duration.ofNanos(nanos);
    }

    public void requireRemaining() {
        if (remaining().isZero()) {
            throw new IllegalStateException(
                    "Job run deadline exceeded");
        }
    }
}
~~~

`Deadline` uses **`System.nanoTime()`** to measure elapsed time within one JVM. Never persist `atNanos` or send it across HTTP to another process; when pausing/resuming, persist a wall-clock `nextRunAt` in a durable job scheduler and create a fresh deadline on the next run. For extremely long durations, guard against overflow; synchronous runs should typically stay bounded to minutes or hours.

### 7.2. Retry-After Parser for Delta Seconds and HTTP-Date

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String value, Clock clock) {
        if (value == null || value.isBlank()) {
            return Optional.empty();
        }

        String trimmed = value.trim();
        try {
            long seconds = Long.parseLong(trimmed);
            if (seconds < 0) return Optional.empty();
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Try HTTP-date below.
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    trimmed,
                    DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration delay = Duration.between(
                    clock.instant(), retryAt);
            return Optional.of(
                    delay.isNegative() ? Duration.ZERO : delay);
        } catch (DateTimeParseException ignored) {
            return Optional.empty();
        }
    }
}
~~~

If `Retry-After` is unparseable, apply bounded exponential backoff per policy; never retry immediately. With HTTP-dates, clock skew between client and provider affects computed delays. Maintain accurate clock sync and **never retry earlier** than the server-requested timestamp when valid; add positive-only jitter afterward to spread herds. Cap inline waits; when the server asks for a long wait, persist `nextRunAt` instead of holding a thread asleep for minutes.

### 7.3. Retry Policy

Illustrative policy:

~~~text
maxAttempts       = 4 (including the first attempt)
baseBackoff       = 250 ms
maxBackoff        = 5 s
maxInlineWait     = 3 s
overallRunBudget  = 20 s
jitter            = 0..200 ms, positive only
retry statuses    = 429, 503 (GET pagination only)
retry transport   = selected transient connect/reset failures
never retry       = 400 cursor invalid, 401/403, schema error
~~~

If a valid `Retry-After` is 30 seconds while `maxInlineWait=3` seconds, **never shorten 30 seconds down to 3 seconds**. Persist the job as `PAUSED`/`DEFERRED` with `nextRunAt` at least 30 seconds ahead, and release the worker/lease per policy. If the current run deadline has only 2 seconds left, do not hold the thread waiting; exit the run and let the scheduler resume later.

### 7.4. Sample RetryExecutor for 429/503

~~~java
import java.time.Clock;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.function.DoubleSupplier;
import java.util.function.Supplier;

public final class RetryExecutor {
    private final int maxAttempts;
    private final Duration baseBackoff;
    private final Duration maxBackoff;
    private final Duration maxInlineWait;
    private final Clock clock;
    private final DoubleSupplier jitter;

    public RetryExecutor(
            int maxAttempts,
            Duration baseBackoff,
            Duration maxBackoff,
            Duration maxInlineWait,
            Clock clock,
            DoubleSupplier jitter) {
        this.maxAttempts = maxAttempts;
        this.baseBackoff = baseBackoff;
        this.maxBackoff = maxBackoff;
        this.maxInlineWait = maxInlineWait;
        this.clock = clock;
        this.jitter = jitter;
    }

    public <T> T execute(
            Deadline deadline,
            QuotaGate quota,
            Supplier<T> operation) {
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            deadline.requireRemaining();
            quota.acquire(deadline);
            deadline.requireRemaining();
            try {
                return operation.get();
            } catch (RetryablePageFailure failure) {
                quota.observe(failure.quota());
                Duration serverDelay = RetryAfterParser
                        .parse(failure.retryAfter(), clock)
                        .orElse(null);
                Duration delay = chooseDelay(attempt, serverDelay);
                boolean sharedDefer = failure.status() == 429
                        || (failure.status() == 503
                            && failure.retryAfter() != null);
                if (attempt == maxAttempts) {
                    if (sharedDefer) quota.deferFor(delay);
                    throw new JobDeferredException(
                            failure.status(), delay);
                }
                waitOrDefer(
                        deadline, quota, failure.status(), delay,
                        sharedDefer);
            } catch (RetryableTransportFailure failure) {
                Duration delay = chooseDelay(attempt, null);
                if (attempt == maxAttempts) {
                    throw new JobDeferredException(null, delay);
                }
                waitOrDefer(deadline, quota, null, delay, false);
            }
        }
        throw new IllegalStateException("unreachable retry state");
    }

    private void waitOrDefer(
            Deadline deadline,
            QuotaGate quota,
            Integer status,
            Duration delay,
            boolean sharedDefer) {
        // A 429 (or provider-wide 503 Retry-After) pauses the quota scope.
        if (sharedDefer) quota.deferFor(delay);
        Duration remaining = deadline.remaining();
        if (delay.compareTo(remaining) >= 0
                || delay.compareTo(maxInlineWait) > 0) {
            throw new JobDeferredException(status, delay);
        }
        try {
            TimeUnit.NANOSECONDS.sleep(delay.toNanos());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new JobInterruptedException(ex);
        }
    }

    private Duration chooseDelay(
            int attempt, Duration serverDelay) {
        if (serverDelay != null
                && serverDelay.compareTo(maxInlineWait) > 0) {
            return serverDelay;
        }
        long multiplier = 1L << Math.min(attempt - 1, 20);
        Duration exponential = baseBackoff.multipliedBy(multiplier);
        if (exponential.compareTo(maxBackoff) > 0) {
            exponential = maxBackoff;
        }
        Duration floor = serverDelay == null
                ? exponential
                : serverDelay.compareTo(exponential) > 0
                    ? serverDelay : exponential;

        long jitterMillis =
                Math.max(0, Math.min(200, (long) (jitter.getAsDouble() * 200)));
        return floor.plusMillis(jitterMillis);
    }
}
~~~

**`JobDeferredException`** and **`JobInterruptedException`** are application exceptions to define. This example retries 429/503 and transient transport errors classified in section 7.5. Never catch every `RuntimeException` or every `ResourceAccessException` and retry. Validate constructor parameters (`maxAttempts >= 1`, non-negative durations, jitter in `[0,1]`) in a complete implementation. When `Retry-After` exceeds `maxInlineWait`, defer durably; never trim down the server-requested delay.

### 7.5. Classifying Transient Transport Failures

Wrap only failures judged transient and safe to replay for **GET pagination**:

~~~java
import org.springframework.web.client.ResourceAccessException;
import java.util.function.Predicate;

public final class ClassifiedPageSource<T>
        implements PageSource<T> {
    private final PageSource<T> delegate;
    private final Predicate<Throwable> transientClassifier;

    public ClassifiedPageSource(
            PageSource<T> delegate,
            Predicate<Throwable> transientClassifier) {
        this.delegate = delegate;
        this.transientClassifier = transientClassifier;
    }

    @Override
    public FetchedPage<T> fetch(String cursor, int pageSize) {
        try {
            return delegate.fetch(cursor, pageSize);
        } catch (ResourceAccessException ex) {
            if (transientClassifier.test(ex)) {
                throw new RetryableTransportFailure(ex);
            }
            throw ex;
        }
    }
}
~~~

`RetryableTransportFailure` is an application exception:

~~~java
public final class RetryableTransportFailure
        extends RuntimeException {
    public RetryableTransportFailure(Throwable cause) {
        super("Transient HTTP transport failure", cause);
    }
}
~~~

The classifier must inspect the cause chain and allowlist only transport/JDK transient faults; **never** retry SSL certificate/hostname failures, invalid URIs, auth errors, JSON decode errors, expired cursors, or all `IOException`s blanketly. If a request body is non-replayable or the operation has side effects, use a different policy. `RetryExecutor` catches only `RetryablePageFailure` (429/503) and `RetryableTransportFailure`; other exceptions halt the job.

### 7.6. Quota Gate Must Throttle Retries Too

### 7.5. Quota Gate Must Throttle Retries Too

`RetryExecutor` calls `quota.acquire` before **every attempt**. When `RateLimit-Remaining` drops low, `QuotaGate` can pace request starts before hitting 429. On 429 (or 503 with provider-wide `Retry-After`), `deferFor(delay)` updates the shared `not-before` timestamp for all workers sharing that quota key. Transport-failure backoff applies to the current job without blocking other workers' quotas. Across multiple replicas, store shared `not-before` in Redis, a database, a distributed rate limiter, or a quota coordinator service; a local sleep blocks only one worker.

### 7.7. Choose Retry Rules by Operation Semantics

Pagination GET is read-only under this sample contract, permitting bounded retries. Never blindly apply this `RetryExecutor` to order-creation or payment-charge POSTs. A POST timeout after sending may have committed; use idempotency keys and provider reconciliation. Place retry policy behind a **retry eligibility** layer aware of method, request replayability, provider contract, remaining deadline, and operation state.

### 7.8. Retry-After and Quota Headers Jointly Update the Gate

When a 200/429/503 response carries a quota snapshot:

- Low remaining count: slow permit issuance.
- Reset approaching: schedule the next allowed attempt per provider contract.
- 429 + `Retry-After`: set shared `not-before` at least as far as the delay.
- Missing/unparseable headers: keep the limiter conservative; never assume unlimited quota.

`RateLimit-Reset` may only be a **hint for reset timing** and does not override `Retry-After` when the server sent `Retry-After` on 429.

## 8. QuotaGate: Local vs. Distributed

### 8.1. An Interface Alone Does Not Protect Cluster-Wide Quotas

~~~java
public interface QuotaGate {
    void acquire(Deadline deadline);
    void observe(QuotaSnapshot snapshot);
    void deferFor(Duration delay);
}
~~~

The interface is just a contract. Implementations need a **quota key** matching the provider's enforcement scope, for example:

~~~text
provider = catalog
credentialId = catalog-service-account-1
quotaScope = API_KEY + /v1/items
region = global (if provider quota is global)
~~~

Never use the raw API key as a Redis key or log field; use a stable non-secret credential identifier or HMAC fingerprint.

### 8.2. Token Bucket

A token bucket defines:

- Capacity: maximum accumulated tokens.
- Refill rate: token generation rate.
- Acquire: one HTTP attempt consumes one token.
- Empty bucket: wait or reject per deadline.

For a 60 requests/minute quota, a simple limiter refills on average 1 token/second. Yet if the provider uses sliding windows, burst limits, or per-endpoint/per-tenant quotas, a token bucket is only an approximation. **Never exceed burst limits** by saving up 60 tokens and firing all 60 at once if the provider forbids bursts.

### 8.3. Leaky Bucket / Fixed Window / Sliding Window

| Mechanism | Characteristics | Risks |
| --- | --- | --- |
| **Fixed window** | Resets on fixed minute boundaries. | Boundary bursts across adjacent windows can double rate. |
| **Sliding window** | Counts requests in a rolling window. | Requires state, memory, and distributed coordination. |
| **Token bucket** | Allows bursts up to capacity with steady refill. | Unsuitable if the provider forbids bursts. |
| **Leaky bucket** | Emits requests at a steady pace. | Can add queue latency; requires bounded queues. |

Pick an algorithm matching provider quota semantics and latency requirements. Observed server quota headers calibrate the limiter, not replace it.

### 8.4. Distributed Coordination

With 4 instances sharing one API key, a local rate of 1 req/s per instance still emits 4 req/s total. If the provider quota is 1 req/s globally, use a shared limiter or partition the quota into fenced/leased slices. A shared limiter should offer:

- Atomic acquire across instances.
- TTL/cleanup on quota keys.
- Clock/time drift handling.
- Bounded waits and deadlines.
- Fail-closed or conservative fallback behavior during Redis/network outages.
- Fairness across jobs/tenants sharing a credential.

If the quota service goes down, failing open risks a 429 storm while failing closed stalls syncing. Choose based on data criticality and provider contracts.

### 8.5. Do Not Hold a Job Lease During Long Waits

If `Retry-After` is 60 seconds, a worker should not sleep while holding a job lease and thread. Instead:

1. Persist state `PAUSED` and `nextRunAt`.
2. Keep the current checkpoint (cursor unadvanced).
3. Release the worker and job lease.
4. Have the scheduler reacquire the lease when due.
5. Re-verify query fingerprint, snapshot, and lease token before resuming.

If holding a lease, maintain heartbeats and set lease expiry long enough; a worker crash must never lock the job forever.

## 9. PageCollector: Fetch, Persist, Checkpoint, Resume

### 9.1. Processing Order for One Page

~~~text
1. Assert job lease still owned.
2. Check run deadline and maxPages.
3. Acquire quota permit.
4. Fetch current cursor (with bounded retries).
5. Validate page schema, cursor progression, and snapshot.
6. Upsert page items into durable sink.
7. Assert lease/fencing token still valid.
8. Save nextCursor and increment checkpoint version.
9. Continue, or mark complete when hasMore=false.
~~~

If step 6 succeeds and step 8 fails, the next run re-fetches the same page. The sink must upsert by identity so replays are safe. If step 8 ran before step 6, a crash could drop records—**never invert this order**.

### 9.2. Collector Implementation

~~~java
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;

public final class PageCollector {
    private final PageSource<CatalogItem> source;
    private final IdempotentSink<CatalogItem> sink;
    private final CheckpointStore checkpoints;
    private final QuotaGate quota;
    private final RetryExecutor retries;

    public PageCollector(
            PageSource<CatalogItem> source,
            IdempotentSink<CatalogItem> sink,
            CheckpointStore checkpoints,
            QuotaGate quota,
            RetryExecutor retries) {
        this.source = source;
        this.sink = sink;
        this.checkpoints = checkpoints;
        this.quota = quota;
        this.retries = retries;
    }

    public void collect(JobSpec spec, JobLease lease) {
        Deadline deadline = Deadline.after(spec.maxRunDuration());
        Checkpoint checkpoint = checkpoints.loadOrCreate(
                spec.jobKey(), spec.queryFingerprint());

        if (!checkpoint.queryFingerprint()
                .equals(spec.queryFingerprint())) {
            throw new IllegalStateException(
                    "Checkpoint belongs to another query");
        }
        if (checkpoint.complete()) return;

        Set<String> cursorsSeenThisRun = new HashSet<>();
        if (checkpoint.nextCursor() != null) {
            cursorsSeenThisRun.add(checkpoint.nextCursor());
        }

        while (!checkpoint.complete()) {
            lease.assertOwned();
            deadline.requireRemaining();

            if (checkpoint.pagesCommitted() >= spec.maxPages()) {
                throw new JobPageLimitReached(
                        checkpoint.pagesCommitted());
            }

            String requestCursor = checkpoint.nextCursor();
            FetchedPage<CatalogItem> fetched =
                    retries.execute(
                            deadline,
                            quota,
                            () -> source.fetch(
                                    requestCursor, spec.pageSize()));

            PageResponse<CatalogItem> page = fetched.page();
            validatePage(page, requestCursor, checkpoint,
                    cursorsSeenThisRun, spec.pageSize());
            quota.observe(fetched.quota());

            // Durable and idempotent. Must commit before checkpoint.
            sink.upsertPage(spec.jobKey(), page.items());

            // If lease was lost while writing, don't let stale worker
            // advance the cursor. A replay is safe because sink upserts.
            lease.assertOwned();

            boolean complete = !page.hasMore();
            Checkpoint next = new Checkpoint(
                    checkpoint.jobKey(),
                    checkpoint.queryFingerprint(),
                    complete ? null : page.nextCursor(),
                    page.snapshotId() != null
                            ? page.snapshotId()
                            : checkpoint.snapshotId(),
                    checkpoint.pagesCommitted() + 1,
                    complete,
                    checkpoint.version() + 1);

            checkpoints.saveAfterSinkCommit(
                    next, checkpoint.version(),
                    lease.fencingToken());
            checkpoint = next;
        }
    }

    private static void validatePage(
            PageResponse<CatalogItem> page,
            String requestCursor,
            Checkpoint checkpoint,
            Set<String> cursorsSeen,
            int pageSize) {
        if (page == null || page.items() == null) {
            throw new IllegalStateException("Invalid page payload");
        }
        if (page.hasMore() == null
                || page.items().size() > pageSize) {
            throw new IllegalStateException(
                    "Invalid page fields or page size");
        }
        Set<String> itemIds = new HashSet<>();
        for (CatalogItem item : page.items()) {
            if (item.id() == null || item.id().isBlank()
                    || !itemIds.add(item.id())) {
                throw new IllegalStateException(
                        "Missing or duplicate item id within page");
            }
        }
        if (page.hasMore()) {
            if (page.nextCursor() == null
                    || page.nextCursor().isBlank()) {
                throw new IllegalStateException(
                        "hasMore=true but nextCursor is missing");
            }
            if (page.nextCursor().equals(requestCursor)
                    || !cursorsSeen.add(page.nextCursor())) {
                throw new IllegalStateException(
                        "Provider returned a repeated cursor");
            }
        } else if (page.nextCursor() != null) {
            throw new IllegalStateException(
                    "Terminal page must not return nextCursor");
        }

        String previousSnapshot = checkpoint.snapshotId();
        if (previousSnapshot != null
                && page.snapshotId() != null
                && !previousSnapshot.equals(page.snapshotId())) {
            throw new IllegalStateException(
                    "Provider snapshot changed during pagination");
        }
    }
}
~~~

**`JobPageLimitReached`** is an application exception to define; reaching `maxPages` before completion should move the job to `PAUSED`/`CONTINUE_REQUIRED`, never mark it complete. Production `PageCollector` must distinguish **`JobDeferredException`**, deadlines, lease loss, cursor expiry, contract errors, and permanent HTTP failures to persist accurate job states. `cursorsSeenThisRun` catches loops within one invocation; `maxPages` and persisted cursor history/hashes guard across resumes.

### 9.3. Why Fetch Pages Sequentially?

Page `N+1`'s cursor is only learned after receiving page `N`. Fetching unknown future cursors in parallel is impossible, and fabricating cursors breaks the contract. For cursor pagination, **sequential fetching is the default**. When an API provides page-number pagination over a stable snapshot supporting concurrency, bounded parallel fetching is possible, provided the checkpoint advances only to a **contiguous committed watermark** (never mark page 8 complete if page 7 has not committed).

### 9.4. Snapshot Consistency

If page 1 returns `snapshotId` `S1`, subsequent pages should belong to `S1`. If the provider switches to `S2` mid-run, the dataset risks mixing two snapshots and dropping/duplicating rows. Stop the job and follow policy: restart a fresh snapshot with an idempotent full rescan, or use a provider cursor/snapshot recovery API. Never silently overwrite `snapshotId` and keep going.

### 9.5. Empty Pages Can Still Advance Cursors

A page with `items=[]`, `hasMore=true`, and a fresh `nextCursor` can be valid when the provider filters records or shards internally. The collector must advance the cursor if allowed by contract, backed by `maxPages` and repeated-cursor guards against infinite loops. If the provider contract forbids empty pages when `hasMore=true`, enforce that rule explicitly.

## 10. Idempotent Sinks and Crash Consistency

### 10.1. Upserting by Stable Key

Example target table:

~~~sql
CREATE TABLE catalog_item (
    tenant_id       VARCHAR(100) NOT NULL,
    provider_item_id VARCHAR(200) NOT NULL,
    item_name       VARCHAR(500) NOT NULL,
    source_version  BIGINT,
    synced_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, provider_item_id)
);
~~~

The sink uses composite unique key `(tenant_id, provider_item_id)`. Replaying a page updates the same row rather than inserting duplicates. If the provider supplies `sourceVersion`/`updatedAt`, update conditionally only on newer versions so replaying an older page never overwrites fresher state.

### 10.2. Writing a Page in a Transaction

~~~text
BEGIN
  validate each item id
  UPSERT item-001
  UPSERT item-002
  ...
COMMIT
~~~

If one item is invalid, decide between **atomic page failure** or record quarantine per contract. If committing item-by-item while checkpointing per page, crashes can replay a partial page; sink upserts must remain idempotent per item. For page-level atomicity, wrap the entire page in one transaction.

### 10.3. Failure Windows

| Crash point | Sink state | Checkpoint state | Resume behavior |
| --- | --- | --- | --- |
| Before HTTP response | Unchanged | Current cursor | Re-fetch current page. |
| After fetch, before sink commit | Unchanged | Current cursor | Re-fetch current page. |
| Mid-sink transaction before commit | Rolled back | Current cursor | Re-fetch current page. |
| After sink commit, before checkpoint | Page persisted | Current cursor | Re-fetch current page; upsert deduplicates. |
| After checkpoint commit | Page persisted | Next cursor | Fetch next page. |
| After terminal page commit/checkpoint | Final page persisted | `complete=true` | No further fetches. |

### 10.4. Atomic Sink + Checkpoint When Sharing One Database

When sink and checkpoint live in the same database, a stronger pattern is:

~~~text
BEGIN TRANSACTION
  UPSERT all items from page
  UPDATE pagination_checkpoint
    SET next_cursor=?, pages_committed=?, version=version+1
    WHERE job_key=? AND version=? AND lease_token=?
COMMIT
~~~

If updating the checkpoint affects 0 rows due to version/lease mismatch, roll back the entire transaction so a stale worker writes no data. This requires both upsert and checkpoint to share the same transactional resource. You cannot span one ACID transaction across a remote HTTP provider and your local DB via a default Spring transaction.

### 10.5. At-Least-Once vs. Exactly-Once

- **At-least-once page processing:** pages may be re-fetched/re-written after crashes.
- **Idempotent sink:** replays do not duplicate business state.
- **Exactly-once effect:** can only be claimed at a proven boundary (e.g., unique key + single-DB transactional upsert/checkpoint), never extrapolated to the HTTP provider, event buses, or downstream side effects.

### 10.6. If Items Trigger Other Side Effects

If syncing an item also emits downstream events, emails, or payments, an idempotent DB upsert is insufficient. Use a **transactional outbox** and consumer deduplication keyed by stable event ID; never emit side effects mid-transaction before checkpointing, as crashes can duplicate or drop events.

### 10.7. Handling Duplicate Items Across Pages

A provider might return the same item on two pages due to concurrent mutations or cursor semantics. Sink unique keys prevent duplicate rows, yet you also need policies for `sourceVersion`/`updatedAt` and tombstones/deletions. When targeting an exact snapshot, consider a staging table keyed by `snapshotId` and atomically promote once all pages complete; items absent from the new snapshot are handled by explicit rules.

### 10.8. Deletions and Full Syncs

Never delete records simply because they did not appear on a single page. For full snapshot syncs, mark prior-snapshot items absent from the new snapshot as inactive/deleted only after the entire job completes—or consume a provider tombstone feed. If a job pauses mid-run due to quota, existing data must stay valid; never delete based on an incomplete scan.

## 11. Integration Testing: Multi-Page, 429, and Resume

### 11.1. Test Dependencies

Example using Spring Test, JUnit Jupiter, and OkHttp MockWebServer:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>com.squareup.okhttp3</groupId>
    <artifactId>mockwebserver</artifactId>
    <version>4.12.0</version>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Manage Spring/JUnit versions via your project's dependency BOM. Jackson Databind must be on the classpath to run `RestClientPageSource` in this example.

### 11.2. Fake Checkpoint Store and Sink

~~~java
import java.util.HashMap;
import java.util.Map;

final class MemoryCheckpointStore implements CheckpointStore {
    private final Map<String, Checkpoint> rows = new HashMap<>();
    private boolean failNextSave;
    private final long acceptedFencingToken;

    MemoryCheckpointStore(long acceptedFencingToken) {
        this.acceptedFencingToken = acceptedFencingToken;
    }

    @Override
    public Checkpoint loadOrCreate(
            String jobKey, String queryFingerprint) {
        Checkpoint current = rows.computeIfAbsent(
                jobKey,
                key -> Checkpoint.initial(key, queryFingerprint));
        if (!current.queryFingerprint().equals(queryFingerprint)) {
            throw new IllegalStateException("query fingerprint mismatch");
        }
        return current;
    }

    @Override
    public void saveAfterSinkCommit(
            Checkpoint next,
            long expectedVersion,
            long fencingToken) {
        Checkpoint current = rows.get(next.jobKey());
        if (fencingToken != acceptedFencingToken) {
            throw new IllegalStateException("stale job lease");
        }
        if (current.version() != expectedVersion) {
            throw new IllegalStateException("checkpoint version conflict");
        }
        if (failNextSave) {
            failNextSave = false;
            throw new CheckpointStoreUnavailable();
        }
        rows.put(next.jobKey(), next);
    }

    void failOneSave() {
        failNextSave = true;
    }

    Checkpoint current(String jobKey) {
        return rows.get(jobKey);
    }
}

final class MemoryCatalogSink
        implements IdempotentSink<CatalogItem> {
    private final Map<String, CatalogItem> rows = new HashMap<>();

    @Override
    public void upsertPage(
            String jobKey, java.util.List<CatalogItem> items) {
        for (CatalogItem item : items) {
            if (item.id() == null || item.id().isBlank()) {
                throw new IllegalArgumentException("item id required");
            }
            rows.put(item.id(), item);
        }
    }

    int size() {
        return rows.size();
    }
}
~~~

The fake sink upserts by item ID, so replaying the same page does not grow row count. Production sinks must key by tenant/provider/item ID, use transactions, and apply source-version policies.

### 11.3. Fake Quota Gate and Job Lease

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class TestQuotaGate implements QuotaGate {
    int permits;
    final List<QuotaSnapshot> observed = new ArrayList<>();
    Duration deferred = Duration.ZERO;

    @Override
    public void acquire(Deadline deadline) {
        deadline.requireRemaining();
        permits++;
    }

    @Override
    public void observe(QuotaSnapshot snapshot) {
        if (snapshot != null) observed.add(snapshot);
    }

    @Override
    public void deferFor(Duration delay) {
        deferred = delay;
    }
}

final class TestJobLease implements JobLease {
    private final long token;
    private boolean owned = true;

    TestJobLease(long token) {
        this.token = token;
    }

    @Override
    public void assertOwned() {
        if (!owned) throw new IllegalStateException("lease lost");
    }

    @Override
    public long fencingToken() {
        assertOwned();
        return token;
    }

    @Override
    public void close() {
        owned = false;
    }
}
~~~

The test gate only counts permits and records snapshots; it does not simulate distributed atomicity. Production `QuotaGate` needs atomic shared state and bounded waits.

### 11.4. Test: 3 Pages, 429, Then Successful Retry

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

class CatalogCollectorIntegrationTest {
    @Test
    void followsCursorsAndRetries429WithinQuotaPolicy()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(page(
                    "[{\"id\":\"a\",\"name\":\"A\"}]",
                    "cursor-2", true));
            server.enqueue(new MockResponse()
                    .setResponseCode(429)
                    .setHeader(HttpHeaders.RETRY_AFTER, "0")
                    .setHeader("RateLimit-Limit", "60")
                    .setHeader("RateLimit-Remaining", "0")
                    .setHeader("RateLimit-Reset", "1"));
            server.enqueue(page(
                    "[{\"id\":\"b\",\"name\":\"B\"}]",
                    "cursor-3", true));
            server.enqueue(page(
                    "[{\"id\":\"c\",\"name\":\"C\"}]",
                    null, false));

            RestClient client = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            PageSource<CatalogItem> source =
                    new RestClientPageSource(
                            client, new ObjectMapper());

            MemoryCatalogSink sink = new MemoryCatalogSink();
            MemoryCheckpointStore store =
                    new MemoryCheckpointStore(17);
            TestQuotaGate quota = new TestQuotaGate();
            RetryExecutor retries = new RetryExecutor(
                    3,
                    Duration.ZERO,
                    Duration.ZERO,
                    Duration.ofSeconds(1),
                    Clock.systemUTC(),
                    () -> 0.0);

            PageCollector collector = new PageCollector(
                    source, sink, store, quota, retries);
            JobSpec spec = new JobSpec(
                    "catalog-sync:test",
                    "sha256-query-fingerprint",
                    2,
                    10,
                    Duration.ofSeconds(10));

            collector.collect(spec, new TestJobLease(17));

            Checkpoint done = store.current(spec.jobKey());
            assertTrue(done.complete());
            assertEquals(3, done.pagesCommitted());
            assertEquals(3, sink.size());
            assertEquals(4, server.getRequestCount());
            assertEquals(4, quota.permits);

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest third =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest fourth =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertNotNull(third);
            assertNotNull(fourth);
            assertEquals("/v1/items?limit=2", first.getPath());
            assertTrue(second.getPath().contains("cursor=cursor-2"));
            assertTrue(third.getPath().contains("cursor=cursor-2"));
            assertTrue(fourth.getPath().contains("cursor=cursor-3"));
        }
    }

    private static MockResponse page(
            String items, String nextCursor, boolean hasMore) {
        String cursorJson = nextCursor == null
                ? "null"
                : "\"" + nextCursor + "\"";
        String json = "{\"items\":" + items
                + ",\"nextCursor\":" + cursorJson
                + ",\"hasMore\":" + hasMore
                + ",\"snapshotId\":\"snapshot-1\"}";
        return new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setHeader("RateLimit-Limit", "60")
                .setHeader("RateLimit-Remaining", "50")
                .setHeader("RateLimit-Reset", "30")
                .setBody(json);
    }
}
~~~

The test asserts 4 **HTTP attempts** for 3 committed pages: page 2 hits one 429 and retries to 200. Every attempt consumes a quota permit. The test uses `Retry-After=0` to avoid sleeping; production must honor actual server-requested delays. This fixture tests only the cursor chain and sink result, not multi-instance distributed quotas.

### 11.5. Test: Crash After Sink Commit Before Checkpoint

Place this test method inside the same test class where `page()` is defined in section 11.4, or copy `page()` into a separate test class.

~~~java
@Test
void replayAfterCheckpointFailureDoesNotDuplicateItems()
        throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.start();
        server.enqueue(page(
                "[{\"id\":\"a\",\"name\":\"A\"}]",
                "cursor-2", true));
        server.enqueue(page(
                "[{\"id\":\"a\",\"name\":\"A\"}]",
                "cursor-2", true));
        server.enqueue(page(
                "[{\"id\":\"b\",\"name\":\"B\"}]",
                null, false));

        RestClient client = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();
        PageSource<CatalogItem> source =
                new RestClientPageSource(client, new ObjectMapper());
        MemoryCatalogSink sink = new MemoryCatalogSink();
        MemoryCheckpointStore store =
                new MemoryCheckpointStore(17);
        store.failOneSave();
        TestQuotaGate quota = new TestQuotaGate();
        RetryExecutor retries = new RetryExecutor(
                1, Duration.ZERO, Duration.ZERO,
                Duration.ofSeconds(1), Clock.systemUTC(),
                () -> 0.0);
        PageCollector collector = new PageCollector(
                source, sink, store, quota, retries);
        JobSpec spec = new JobSpec(
                "catalog-sync:crash-test",
                "query-fingerprint",
                2, 10, Duration.ofSeconds(10));

        assertThrows(
                CheckpointStoreUnavailable.class,
                () -> collector.collect(
                        spec, new TestJobLease(17)));
        assertEquals(1, sink.size());
        assertEquals(0L,
                store.current(spec.jobKey()).pagesCommitted());

        // A new invocation resumes from the unchanged checkpoint.
        collector.collect(spec, new TestJobLease(17));
        assertTrue(store.current(spec.jobKey()).complete());
        assertEquals(2, store.current(spec.jobKey()).pagesCommitted());
        assertEquals(2, sink.size());
        assertEquals(3, server.getRequestCount());
    }
}
~~~

**`CheckpointStoreUnavailable`** is a synthetic exception to define. First, page `a` is upserted while the checkpoint fails to advance. On resume, the provider returns page `a` again; sink upserts retain one row, followed by page `b` and completion. This proves **at-least-once fetch + idempotent sink** across this failure window.

### 11.6. Parser Test With Fixed Clock

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    private final Clock clock = Clock.fixed(
            Instant.parse("2026-12-11T10:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void parsesDeltaSeconds() {
        assertEquals(
                Duration.ofSeconds(12),
                RetryAfterParser.parse("12", clock).orElseThrow());
    }

    @Test
    void parsesHttpDate() {
        assertEquals(
                Duration.ofSeconds(30),
                RetryAfterParser.parse(
                        "Fri, 11 Dec 2026 10:00:30 GMT",
                        clock).orElseThrow());
    }

    @Test
    void rejectsMalformedAndNegativeValues() {
        assertTrue(RetryAfterParser.parse("soon", clock).isEmpty());
        assertTrue(RetryAfterParser.parse("-1", clock).isEmpty());
    }
}
~~~

A fixed clock decouples tests from wall time. Add tests for past HTTP-dates, whitespace, missing headers, and huge delays deferred rather than overflowing.

### 11.7. Exceptions Required in the Lab

~~~java
import java.time.Duration;

public final class JobDeferredException extends RuntimeException {
    private final Integer httpStatus;
    private final Duration retryAfter;

    public JobDeferredException(
            Integer httpStatus, Duration retryAfter) {
        super("Job deferred; HTTP status=" + httpStatus);
        this.httpStatus = httpStatus;
        this.retryAfter = retryAfter;
    }

    public Integer httpStatus() { return httpStatus; }
    public Duration retryAfter() { return retryAfter; }
}

public final class JobInterruptedException extends RuntimeException {
    public JobInterruptedException(Throwable cause) {
        super("Job interrupted while waiting for quota", cause);
    }
}

public final class JobPageLimitReached extends RuntimeException {
    public JobPageLimitReached(long pages) {
        super("Maximum pages reached: " + pages);
    }
}

public final class CheckpointStoreUnavailable
        extends RuntimeException {
}
~~~

In production, the scheduler catches `JobDeferredException` to persist **`PAUSED` + `nextRunAt`**, never marking `FAILED` or `COMPLETE`. `JobInterruptedException` must preserve the thread interrupt flag. Reaching the page limit before finishing also moves to `PAUSED`/`CONTINUE_REQUIRED`—never drop the remaining pages.

### 11.8. Minimum Test Matrix

| Test | Setup | Expected result |
| --- | --- | --- |
| 1. First page | `cursor` null, 200, `hasMore=true` | Fetches page 1 and checkpoints `nextCursor`. |
| 2. Multiple pages | cursor c1 → c2 → terminal | All items saved, exact `pagesCommitted`. |
| 3. 429 delta seconds | `Retry-After: 12` | No retry before 12 seconds. |
| 4. 429 HTTP-date | `Retry-After` date | Computes delay via fixed clock. |
| 5. 429 missing header | No `Retry-After` | Bounded fallback backoff, no immediate retry. |
| 6. 429 huge delay | Delay > inline wait | Persists `PAUSED`/`nextRunAt`, releases worker. |
| 7. 503 transient | 503 then 200 | Retries GET within `maxAttempts`. |
| 8. 401/403 | Auth failure | No infinite retries; alert credential/scope. |
| 9. 400 invalid cursor | Provider rejects cursor | `RESTART_REQUIRED`/manual recovery. |
| 10. 410 expired cursor | Expired snapshot | Never skips cursor silently. |
| 11. Repeated cursor | `nextCursor` equals current cursor | Contract failure, stops. |
| 12. Cursor cycle | c1 → c2 → c1 | Detected within run or stopped by `maxPages`. |
| 13. `hasMore` true, no cursor | Malformed response | Contract failure, checkpoint unadvanced. |
| 14. Empty page, new cursor | Empty items, `hasMore=true` | Continues if contract allows. |
| 15. Snapshot changes | snap-1 then snap-2 | Stops and requires restart/reconcile. |
| 16. Crash before sink | No page committed | Resume re-fetches current cursor. |
| 17. Crash after sink before checkpoint | Data durable, stale cursor | Safely replays via upsert. |
| 18. Crash after checkpoint | Next cursor durable | Resumes at next page. |
| 19. Query fingerprint mismatch | Changed filter/tenant | Refuses resume. |
| 20. Two job owners | Same job key | Lease/fencing rejects stale worker. |
| 21. Duplicate item in sink | Same item across two pages | Unique key/upsert, no duplicate row. |
| 22. Sink transaction fails | Rolls back page | Checkpoint stays current. |
| 23. Checkpoint version conflict | Stale version | Stale worker cannot advance. |
| 24. Shared replica quota | Concurrent requests same key | Aggregate starts stay within policy. |
| 25. Caller/job cancellation | Interrupted while waiting | No new page; checkpoint stays safe. |
| 26. Oversized response | Body exceeds cap | Fails safely; no OOM/checkpoint advance. |
| 27. Slow response body | Read deadline | Retry/defer only if policy deems safe. |
| 28. `RateLimit-Remaining=0` on 200 | Quota exhausted after call | Gate pauses subsequent requests. |

### 11.9. Never Let Retry Tests Slow Down the Suite

Unit tests use a fixed `Clock` and deterministic jitter. Integration tests use `Retry-After: 0` for the 429 recovery path; tests for a 12-second delay assert the **decision/deferred state** rather than sleeping 12 real seconds. Never use `Thread.sleep` in tests to prove exact ordering; use latches, fake schedulers/clocks, or bounded awaits.

### 11.10. Multi-Instance Testing

An in-memory fake `QuotaGate` does not test distributed atomicity. With a Redis/database limiter, run an integration test with at least two parallel workers sharing a quota key:

- Total HTTP starts stay within the allocation/window.
- Acquire is atomic when two workers arrive simultaneously.
- Lease expiry and process crashes never retain tokens or job locks forever.
- `Retry-After` seen by worker A pauses worker B when the provider quota is global.
- Other tenants' or API keys' quota keys remain unaffected.

Without a distributed limiter, explicitly document the deployment constraint: run at most one active collector per credential or use provider-approved quota partitions.

## 12. Job Orchestration, Resumption, and Concurrency

### 12.1. Job State Machine

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: acquire lease
    RUNNING --> RUNNING: page committed
    RUNNING --> PAUSED: Retry-After / quota wait
    RUNNING --> PAUSED: run budget or page limit
    PAUSED --> READY: nextRunAt reached
    RUNNING --> COMPLETE: terminal page committed
    RUNNING --> FAILED: permanent contract/auth error
    RUNNING --> RESTART_REQUIRED: cursor/snapshot expired
    RUNNING --> CANCELLED: operator request
    PAUSED --> CANCELLED: operator request
    FAILED --> READY: explicit retry/recovery
    RESTART_REQUIRED --> READY: new snapshot/run approved
~~~

Never represent all states with a single `running`/`finished` boolean. `PAUSED` due to quota can auto-resume; `FAILED` due to invalid credentials needs operator remediation; `RESTART_REQUIRED` due to expired cursors may need a fresh full scan; `CANCELLED` is an explicit operator decision.

### 12.2. Lease and Fencing Token

A job lease record typically holds:

~~~text
job_key
lease_owner
lease_until
fencing_token
heartbeat_at
~~~

Acquiring a lease must be atomic: only one owner wins, and each takeover increments `fencing_token`. Workers must verify the token on **every checkpoint commit**. If an old lease expires while an HTTP request is still in flight, the stale worker must be prevented from updating the checkpoint after a new worker starts.

### 12.3. Checkpoint Optimistic Locking

SQL concept:

~~~sql
UPDATE pagination_checkpoint
SET next_cursor = :nextCursor,
    pages_committed = :pagesCommitted,
    snapshot_id = :snapshotId,
    complete = :complete,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE job_key = :jobKey
  AND version = :expectedVersion
  AND fencing_token = :fencingToken;
~~~

If affected rows = 0, a checkpoint conflict or lease loss occurred. Never blindly retry the update with the newer version; reload state, verify ownership, and check whether the page sink already committed. If sink and checkpoint share a DB transaction, roll back the sink page when the checkpoint CAS fails; if separate resources, rely on idempotent sink upserts for replay.

### 12.4. Scheduler and nextRunAt

When quota requires a long wait:

1. Persist job state `PAUSED`.
2. Persist `nextRunAt` using `Retry-After` + positive jitter policy.
3. Keep the current cursor; do not advance the checkpoint.
4. Release the worker thread and job lease per policy.
5. Scheduler picks up the job when due and reacquires the lease.
6. Re-verify query fingerprint, snapshot, and cursor validity.
7. Create a new deadline and continue.

Never sleep a Java thread for 30 minutes across thousands of jobs. Brief waits (a few hundred milliseconds) can be inline; long waits belong in durable scheduling.

### 12.5. Parallelism

With an opaque cursor chain, each next page is known only after reading the current page, so fetching is **sequential**. Item transforms within a page may run in parallel provided:

- You use a bounded executor/concurrency cap.
- The sink ensures idempotency and commits before the checkpoint.
- Page ordering requirements are preserved.
- Overall deadline and cancellation propagate to tasks.

With page-number APIs over a stable snapshot, bounded parallel page fetches are possible, provided the checkpoint advances only to the **contiguous completed page**. For instance, if page 8 finishes before page 7, never checkpoint `nextPage=9` until page 7 commits.

### 12.6. Page Size Is a Trade-Off

| Page size | Advantages | Costs/risks |
| --- | --- | --- |
| Small | Light responses, cheaper replays, low memory. | More HTTP requests, burns quota faster. |
| Large | Fewer requests, better quota efficiency. | Larger bodies, higher decode/GC load, costlier replays, timeout risk. |

Choose page size based on response bytes, API max limits, quotas, and sink capacity. Never enlarge page size to game quotas if the provider bills by record count or payload bytes. Include page size in the query fingerprint/checkpoint.

### 12.7. Bounded Memory

Never accumulate the entire catalog in one `List` before persisting:

~~~java
List<CatalogItem> allItems = new ArrayList<>();
while (hasMore) {
    allItems.addAll(fetchNextPage());
}
repository.saveAll(allItems);
~~~

A catalog of millions of rows grows heap linearly, spikes GC pauses, and loses all progress on crash. Persist page-by-page into the sink, holding only **one page + metadata** in memory. If downstream consumers need aggregates, use DB queries/materialized views or bounded streaming aggregation.

### 12.8. Response Size and Parser Limits

Enforce limits on:

- Max page size per provider.
- Max response body bytes after decompression.
- Max JSON nesting depth and field lengths if supported by the parser.
- Max items per page.
- Max pages and run duration.
- Max retry attempts and max inline wait.

HTTP `Content-Length` may be missing or reflect compressed bytes; count actual decoded bytes. If exceeded, never checkpoint that page and never write partial data unless the sink has an explicit partial/quarantine contract.

## 13. Observability and Runbook for Pagination Jobs

### 13.1. Metrics per Logical Job and HTTP Attempt

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `catalog_job_started_total` | Job runs started. |
| `catalog_job_completed_total` | Jobs reaching terminal snapshot completion. |
| `catalog_job_paused_total{reason}` | Jobs paused due to quota/deadline/page limit. |
| `catalog_job_failed_total{reason}` | Permanent or contract errors. |
| `catalog_pages_committed_total` | Pages committed by both sink and checkpoint. |
| `catalog_items_upserted_total` | Items processed; may exceed unique count during replays. |
| `catalog_http_attempts_total{status}` | All HTTP attempts, including retries. |
| `catalog_http_429_total` | Rate-limited responses received. |
| `catalog_retry_total{reason}` | Retries categorized by 429/503/transport. |
| `catalog_retry_delay_seconds` | Delays before retry or resume. |
| `catalog_quota_remaining` | Latest observed remaining quota snapshot. |
| `catalog_page_fetch_duration_seconds` | Page fetch latency. |
| `catalog_sink_commit_duration_seconds` | Page sink write latency. |
| `catalog_checkpoint_commit_duration_seconds` | Checkpoint save latency. |
| `catalog_job_last_success_timestamp` | Timestamp of last full completion. |
| `catalog_job_lag_seconds` | Data freshness lag by source watermark if available. |
| `catalog_checkpoint_conflict_total` | Fencing/version conflicts. |
| `catalog_cursor_expired_total` | Expired cursor/snapshot occurrences. |

Metric names are design suggestions, not Micrometer defaults. Labels should stay bounded to **provider, operation, status family, pause reason, and client version**. Never use `jobKey` containing tenant IDs, raw cursors, item IDs, access tokens, or full URLs as labels due to cardinality and security.

### 13.2. Structured Logs

~~~json
{
  "event": "catalog_page_committed",
  "job": "catalog-sync",
  "tenantRef": "tenant-hash-42",
  "pageNumber": 8,
  "cursorFingerprint": "sha256:ab12...",
  "snapshotId": "snapshot-1",
  "items": 100,
  "httpAttempts": 2,
  "lastHttpStatus": 200,
  "quotaRemaining": 47,
  "checkpointVersion": 8,
  "elapsedMs": 230
}
~~~

Never log raw cursors, tokens, request/response bodies, or PII. Page numbers and cursor fingerprints support correlation without leaking opaque cursors. Distinguish `page_fetched`, `sink_committed`, and `checkpoint_committed` events; emit `page_committed` only after **both sink and checkpoint** commit.

### 13.3. Progress Must Reflect Durable State

~~~text
job: catalog-sync:tenant-42
state: RUNNING
snapshot: snapshot-1
pages committed: 8
items upserted: 800
next cursor fingerprint: sha256:ab12...
quota remaining: 47
last page duration: 230 ms
last checkpoint version: 8
~~~

Never increment `pagesCommitted` right after HTTP 200; increment only after sink + checkpoint commit. If the sink commits while the checkpoint fails, the UI should show the prior durable checkpoint alongside `RECOVERY_REQUIRED`/`REPLAY_PENDING`.

### 13.4. Suggested Alerts

- Sustained 429s within the same quota scope.
- `RateLimitRemaining` repeatedly hitting 0.
- Job making zero progress past SLO threshold.
- `PAUSED`/`DEFERRED` jobs aging past threshold.
- Expired cursors or unexpected snapshot changes.
- Checkpoint version conflicts or unusual lease takeovers.
- Elevated HTTP attempts per committed page (retry amplification).
- Rising sink commit or checkpoint latency.
- Job lag breaching freshness objectives.
- Rising error body / schema contract failures.

Base alert thresholds on quota/provider contracts and freshness SLOs; a single 429 is not necessarily an incident if the system deferred properly.

### 13.5. Runbook: Receiving 429

1. Identify the quota scope: API key, tenant, endpoint, or organization.
2. Inspect sanitized `Retry-After` and `RateLimit` headers.
3. Check total HTTP attempts across **all instances** sharing that quota.
4. Verify retries pass through `QuotaGate`.
5. Persist `nextRunAt` if wait exceeds `maxInlineWait`; release worker.
6. Check whether multiple jobs share the same key concurrently.
7. After resuming, verify cursors/checkpoints did not advance for uncommitted pages.

Never raise `maxAttempts` or spin up more instances to "push through" 429s.

### 13.6. Runbook: Job Stalled With No Page Progress

Check:

- Pool acquire queues and connection availability.
- DNS/TLS/connect/read timeout phases.
- Worker lease heartbeats and expiration.
- Whether `QuotaGate` is blocking on a `not-before` timestamp.
- Whether `RetryExecutor` is sleeping inline too long.
- Sink transaction locks or contention.
- Checkpoint version conflicts causing stale workers to spin.
- Oversized page bodies or CPU-bound parsing/sink writes.

If a job is legitimately `PAUSED` waiting on `Retry-After`, stagnant `pagesCommitted` is expected; surface `nextRunAt` and pause reason in the UI.

### 13.7. Runbook: Resume Reports Expired Cursor

1. Preserve the old checkpoint for auditing.
2. Record provider status/request ID and snapshot metadata.
3. Mark the job `RESTART_REQUIRED`.
4. Determine whether the provider supports snapshot restarts, delta feeds, or full rescans.
5. Create a new run/snapshot ID and new query fingerprint when applicable.
6. Full rescans must deduplicate/upsert by stable item ID.
7. Reconcile/delete stale items only after the new snapshot finishes.

Never immediately reset `nextCursor` to null in place and rerun without preserving run history; doing so destroys auditability for duplicates or missing records.

### 13.8. Runbook: Duplicate or Missing Records After a Crash

Compare:

- Last sink commit ID / page hash.
- Checkpoint version / cursor fingerprint before and after the crash.
- Upsert keys and source-version policies.
- Whether any checkpoint advanced prior to sink commit.
- Whether two job owners ran concurrently.
- Whether the provider mutated snapshots or expired cursors.

If the checkpoint advanced while page data is missing, commit ordering was violated. If replaying a page created duplicates, the sink is not idempotent or its unique key omits tenant/provider scope.

### 13.9. Runbook: Multiple Instances Sharing One API Key

Inspect the shared limiter key, global token bucket/sliding window, per-instance allocations, retry gate, and credential identity. A crashed instance must never hold a quota lease forever; a taking-over worker must never write checkpoints under an older fencing token. Without a distributed limiter, cap active workers per quota scope to one.

## 14. Failure Modes and Recovery Decisions

| Failure | Retry? | Checkpoint | Job state |
| --- | --- | --- | --- |
| HTTP 429 + `Retry-After` | Yes, after delay | Keep current cursor | `PAUSED` or bounded retry |
| HTTP 503 transient GET | Yes, bounded | Keep current cursor | `RUNNING`/`PAUSED` |
| Transient DNS/connect reset | Per classifier, bounded | Keep cursor | `RUNNING`/`PAUSED` |
| 401/403 | No loop; fix credentials | Keep cursor | `FAILED`/`AUTH_REQUIRED` |
| 400 invalid cursor | No | Keep audit checkpoint | `RESTART_REQUIRED` |
| 410 expired cursor | No blind retry | Keep audit checkpoint | `RESTART_REQUIRED` |
| 200 malformed JSON | No by default | Do not advance | `FAILED`/`CONTRACT_ERROR` |
| `hasMore=true`, cursor null | No | Do not advance | `FAILED`/`CONTRACT_ERROR` |
| Repeated cursor | No | Do not advance | `FAILED`/`CONTRACT_ERROR` |
| Snapshot changed | Stop old snapshot | Keep audit checkpoint | `RESTART_REQUIRED` |
| Sink transaction failure | Retry sink per policy | Do not advance | `RUNNING`/`FAILED` |
| Checkpoint store failure after sink | Resume/replay page | Keeps old cursor | `RECOVERY_REQUIRED` |
| Lease lost | Halt stale worker | CAS/fencing blocks advance | Another owner resumes |
| Max pages reached | Do not mark complete | Keep `nextCursor` | `PAUSED`/`CONTINUE_REQUIRED` |
| Run deadline expired | Stop current run | Keep `nextCursor` | `PAUSED` |
| Operator cancel | Stop per cancellation policy | Keep last durable checkpoint | `CANCELLED` |
| Response exceeds max bytes | Never retry unboundedly | Do not advance | `FAILED`/`CONTRACT_ERROR` |

Retry decisions depend on **HTTP status + failure stage + operation semantics + remaining budget**. Never retry parse failures or invalid cursors simply because an exception inherits from `RuntimeException`.

## 15. Extension Exercises

### 15.1. Exercise A — Offset Pagination Drift

Create a fake provider with 500 records, page size 100. After the client fetches page 1, insert 20 records at the front of the list. Observe offset page 2 skipping or duplicating items. Then switch to keyset `(createdAt, id)` or snapshot cursor pagination and compare outcomes. Document ordering and consistency assumptions.

### 15.2. Exercise B — Cluster-Wide Quota

Run two collector workers sharing one credential. Each worker self-limits to 1 request/second; without a shared limiter, aggregate rate hits 2 requests/second. Add a distributed gate and verify aggregate HTTP starts over a sliding window. Verify a 429 on worker A pauses worker B when provider quota scope is global.

### 15.3. Exercise C — Long Retry-After

Provider returns 429 with `Retry-After` of 120 seconds while the job run budget is 10 seconds. Instead of `Thread.sleep`, persist `PAUSED` + `nextRunAt`, release the lease, and verify the scheduler resumes with the same cursor once eligible. Use a fixed `Clock` in unit tests.

### 15.4. Exercise D — Crash Windows

Inject crashes/failures at:

1. After response, before sink.
2. Mid-sink transaction.
3. After sink commit, before checkpoint.
4. After checkpoint commit.
5. After terminal page.

Across every restart, assert the final unique item set is exact, zero pages are skipped, and replay counts are observed.

### 15.5. Exercise E — Expired Cursor

Mock provider returns 410 for the checkpoint cursor. Design `RESTART_REQUIRED` state, preserve the old checkpoint, create a new snapshot/run, and execute a full rescan via upsert. Mark stale/deleted items only after the new run completes.

### 15.6. Exercise F — Page Size vs. Memory

Compare page sizes 20, 100, and 500 across different item payload sizes. Measure requests/minute, response bytes, decode time, sink commits, heap/GC, and replay cost. Choose a size balanced for provider max limits, quotas, and resource budgets.

### 15.7. Exercise G — Bounded Parallel Processing

Keep HTTP cursor fetching sequential while running per-item transforms inside a page on a bounded executor. Ensure all item processing finishes before committing the checkpoint. Inject one failing item mid-page to compare atomic page transactions against per-item idempotent upserts.

### 15.8. Exercise H — Idempotent Full Snapshot Promotion

Sync into a staging table keyed by `snapshotId`. Once all pages commit and the checkpoint completes, atomically promote the new snapshot. If a job pauses on 429, the in-progress staging run never disrupts production data. Inject a crash right before promotion and verify resumption.

## 16. Lab Completion Checklist and Acceptance Criteria

### 16.1. API and Pagination Checklist

1. **Read the exact pagination contract:** offset, keyset, or opaque cursor.
2. **Use stable ordering/snapshots** if provider data can mutate during scans.
3. **Preserve cursors verbatim**, encode via URI builders, and never synthesize tokens.
4. **Bind cursors to query fingerprints**, tenant, filters, sort, page size, and API version.
5. **Validate `hasMore`/`nextCursor`**, detect repeated cursors, and enforce `maxPages`.
6. **Never infer `hasMore` from `items.size()`** without an explicit provider guarantee.
7. **Bound page size, response bytes, and parser depth**.
8. **Never accumulate the full dataset in heap**.

### 16.2. Quota and Retry Checklist

9. **Acquire a quota permit before every HTTP attempt**, including retries.
10. **Scope quotas accurately** by API key/tenant/endpoint/organization.
11. **Distinguish local limiters from distributed limiters** across multiple instances.
12. **Parse HTTP 429 and `Retry-After`** as delta seconds or HTTP-dates.
13. **Parse `RateLimit` headers per provider/RFC contract**, never guessing formats.
14. **Never retry immediately when `Retry-After` is missing/invalid**; use bounded fallback backoff.
15. **Never retry before a valid `Retry-After`**; add positive-only jitter.
16. **Enforce `maxAttempts`, `maxBackoff`, `maxInlineWait`, and overall deadlines**.
17. **For long waits, persist `PAUSED`/`nextRunAt` and release the worker**.
18. **Retry only classified transient transport failures**, never all exceptions.
19. **Never retry 401/403, invalid cursors, malformed JSON, or permanent validation errors**.
20. **Separate HTTP attempts from committed pages** in metrics.

### 16.3. Checkpoint and Data Consistency Checklist

21. **Persist sink before checkpoint** or commit in the same DB transaction.
22. **Use upserts with stable unique keys** so page replays create zero duplicates.
23. **Save the next page's `nextCursor`** after the current page is durable.
24. **Persist `snapshotId`, `queryFingerprint`, and `version`**.
25. **Use optimistic versioning + fencing tokens/job leases** against stale workers.
26. **If checkpoint save fails after sink commit**, resume replays safely.
27. **Expired cursors/changed snapshots** transition to `RESTART_REQUIRED` per contract.
28. **Never delete stale items before full snapshot completion**.
29. **If emitting events/side effects**, use a dedicated outbox/deduplication mechanism.
30. **Never claim end-to-end exactly-once** based solely on local checkpoints.

### 16.4. Operations Checklist

31. **Metrics separate jobs, pages, items, and HTTP attempts**.
32. **Logs store only cursor fingerprints**, never raw cursors, tokens, or PII.
33. **Progress increments only after durable sink + checkpoint commits**.
34. **Alerts cover 429 spikes, stalled jobs, checkpoint conflicts, expired cursors, and lag**.
35. **Runbooks cover quota pauses, cursor restarts, and crash replays**.
36. **Cancellation/shutdown behavior** and bounded job ownership are defined.
37. **Test at least two workers** if production runs multiple instances.
38. **Use canary/quota allocations** before raising concurrency.
39. **Maintain audit trails** for job restarts, new snapshots, and operator cancellations.
40. **Define rollback/recovery procedures** without arbitrarily resetting checkpoints.

### 16.5. Sample Learner Deliverables

A complete submission should include:

~~~text
PageSource + RestClient integration
RetryAfterParser + RetryExecutor
QuotaGate (local test + distributed design)
CheckpointStore + JobLease/fencing
IdempotentSink
PageCollector
JUnit tests:
  - 3 pages + 429 retry
  - Retry-After seconds/date
  - crash after sink before checkpoint
  - query fingerprint mismatch
  - repeated cursor/snapshot change
  - two workers/fencing conflict
README/runbook:
  - quota pause/resume
  - cursor expired recovery
  - data reconciliation
  - metrics and alerts
~~~

### 16.6. Final Acceptance Test

Run a 5-page fixture (2 records per page); page 3 returns 429 once with `Retry-After: 0` in the test. Inject a checkpoint save failure right after the sink commits page 4, then restart the job. Expected outcome:

- HTTP attempts exceed committed pages due to retry and replay.
- Unique item count equals 10.
- Final checkpoint `pagesCommitted` is 5 and `complete=true`.
- Zero cursors are skipped.
- All retry attempts pass through the quota gate.
- Two valid owners never hold the job simultaneously.
- Metrics distinguish 429 retries from checkpoint-failure replays.

Then re-run with `Retry-After: 60` and `maxInlineWait=3` seconds: the job must become `PAUSED`/deferred, never sleep a worker for 60 seconds, and never advance the cursor.

## 17. Self-Check Questions

1. How can **offset pagination** skip records when inserts occur at the front of the list?
2. When does keyset pagination require a unique tie-breaker?
3. Why must cursors be treated as opaque tokens?
4. What information should a query fingerprint include?
5. Why must tenant A's cursor never be reused for tenant B?
6. How do HTTP 429 and HTTP 503 differ in quota vs. transient semantics?
7. What two formats can `Retry-After` take?
8. Why use a wall clock to parse HTTP-dates but a monotonic clock for deadlines?
9. What does `RateLimit-Remaining=0` imply for the next request?
10. Why can local rate limiters across 10 instances breach a global quota?
11. Why must retries also acquire quota permits?
12. If `Retry-After` exceeds the overall deadline, what should happen?
13. Why avoid sleeping job worker threads for many minutes?
14. Should a page checkpoint store the current cursor or the next cursor?
15. Why must the sink commit precede the checkpoint commit?
16. What situation arises from crashing after sink commit but before checkpoint commit?
17. How do upserts by stable key make resumes safe?
18. Why can't you claim end-to-end exactly-once between an HTTP provider and a DB using a local checkpoint alone?
19. Which race condition do job leases and fencing tokens solve?
20. If an older worker loses its lease while its HTTP call completes, may it advance the checkpoint?
21. Why must cursor chains normally be fetched sequentially?
22. When page-number pagination allows parallel fetching, why does the checkpoint need a contiguous watermark?
23. Is an empty page with a new `nextCursor` automatically an error?
24. How can a mid-run `snapshotId` change corrupt the collected dataset?
25. When a cursor expires, why prefer `RESTART_REQUIRED` over silently resetting the cursor?
26. Why avoid deleting absent records before a full scan completes?
27. Should quota metrics count pages or HTTP attempts?
28. Why never use raw cursors or item IDs as metric labels?
29. When should a single 429 not page an incident alert?
30. What should you inspect when a job shows no page progress without throwing errors?
31. How do you test crashing after sink commit without `Thread.sleep`?
32. Does a unit test for 12-second `Retry-After` need to sleep 12 real seconds?
33. Why do retries usually not fix malformed JSON?
34. When is retrying a transport timeout safe for GET pagination?
35. Why must this retry policy never be applied automatically to payment POSTs?
36. How can larger page sizes reduce quota usage while increasing memory/replay costs?
37. When is snapshot staging + atomic promotion better than direct upserts?
38. On a checkpoint version conflict, why not simply fetch the latest version and overwrite?
39. At what exact moment should `page_committed` be logged?
40. Which conditions prove a job finished and may be marked `COMPLETE`?

**Conclusion:** Reliable paginated collection is a distributed workflow governed by **quotas, state, and failure windows**—not a simple GET loop. The collector must acquire permits before every HTTP attempt, honor `Retry-After`, bound retries and deadlines, and stop safely on exhaustion. Each page must be **durably persisted before advancing the checkpoint**, the sink must be idempotent for replays, checkpoints must bind query fingerprints/snapshots/versions, and job leases must use fencing to block stale workers. With cursor pagination, fetch sequentially using provider-issued tokens; on pauses or process restarts, resume from the last committed `nextCursor`. Metrics must separate logical pages, HTTP attempts, and durable progress. The realistic guarantee is **at-least-once processing + idempotent sink + durable checkpoint/reconciliation**; claim exactly-once only within boundaries proven by transactions and unique constraints.

### References

- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — HTTP 429 Too Many Requests.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — `Retry-After`, status codes, methods, and response semantics.
- [RFC 9333 — RateLimit Fields for HTTP](https://www.rfc-editor.org/rfc/rfc9333) — `RateLimit-Limit`, `RateLimit-Remaining`, and `RateLimit-Reset`.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) — link relations for pagination when APIs use `Link` headers.
- [Google AIP-158 — Pagination](https://google.aip.dev/158) — page size, page tokens, and pagination API conventions.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient` synchronous API, `retrieve`, and `exchange`.
- [Spring Framework API — RestClient](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — builder, URI, headers, body, and response callbacks.
- [Spring Framework API — ClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/ClientHttpRequestFactory.html) — synchronous transport abstraction.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — scripted responses, recorded requests, and fault tests.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — tests, lifecycle, and assertions.
- [Micrometer — Reference](https://docs.micrometer.io/micrometer/reference/) — counters, timers, gauges, and observations.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/) — span context and correlation.
- [AWS Builders Library — Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — retry budgets, exponential backoff, and jitter.
- [Redis — Rate Limiting](https://redis.io/learn/howtos/ratelimiting) — distributed rate-limiting patterns.
- [PostgreSQL — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — unique constraints and idempotent upsert pattern.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) — atomic sink/checkpoint commits in one database.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — redaction, safe logs, and data minimization.
