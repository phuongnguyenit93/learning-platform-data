# Limiting Request Body, Page Size, and Batch Size

An API can authenticate and authorize requests properly yet still be slowed down or taken offline if it allows clients to send oversized requests, request too many records in a single page, or process batches containing tens of thousands of elements. Such requests can exhaust memory, CPU, database connections, bandwidth, threads, and storage capacity. An attacker does not necessarily need to exploit a code vulnerability; simply repeating valid but resource-intensive requests can cause a Denial of Service (DoS) or drive up operational costs.

Limiting request body, page size, and batch size are fundamental controls for protecting API availability. Limits must be defined based on business requirements, enforced across multiple layers, return consistent error messages, and be tested under load. There is no single maximum suitable for every endpoint: file uploads, searches, report exports, and bulk updates have different resource profiles.

## 1. Why must APIs limit resources?

Every request consumes a share of finite resources:

- **Network:** Bandwidth, sockets, and data transfer time.
- **Memory:** Buffers receiving the body, deserialized objects, result lists, and pending responses.
- **CPU:** Parsing JSON/XML, validation, compression/decompression, computation, and serialization.
- **Database:** Connections, query execution, sorting, joins, locks, transactions, and temporary storage.
- **Thread/concurrency:** Worker threads, event loops, task queues, and connection pools.
- **Storage:** Uploaded files, exports, batch records, caches, and intermediate data.

A 100 MB request body can produce a much larger object graph after deserialization. A query with `pageSize=1000000` can force the database to read, sort, and serialize hundreds of thousands of records. A batch of 50,000 updates can hold transactions and locks for too long, blocking other requests.

### 1.1. Resource exhaustion and unrestricted resource consumption

Unrestricted Resource Consumption occurs when an API fails to adequately limit resource usage per request, user, client, or tenant. Consequences can include:

- Slow API responses, timeouts, or out-of-memory errors.
- Exhausted database connection pools, growing request queues, and degraded unrelated endpoints.
- CPU spikes due to parsing, validation, regexes, compression, or expensive business logic.
- Storage filled with files, batches, or exports.
- Abnormal spikes in cloud, database, bandwidth, or third-party service costs.
- One tenant or client consuming most of the resources in a multi-tenant system.

Rate limiting only restricts call frequency within a time window. It is not enough if a single request can ask for millions of records or send a massive body. You must limit frequency, size, element count, processing time, and concurrency.

## 2. Designing limits per endpoint

Before choosing numbers, determine what the endpoint does and which resources dominate its cost. For example:

| Endpoint type | Limits to consider |
|---|---|
| Create/update a JSON object | Body bytes, JSON depth, field count, string length |
| Document upload | Total request bytes, file bytes, part count, per-part size, upload duration |
| Search/list | Page size, filter count, filter length, sort depth, query duration |
| Bulk update/import | Batch item count, total bytes, error count, transaction duration, concurrency |
| Export/report | Record count, execution time, output size, concurrent jobs, storage quota |
| Compute-heavy endpoint | CPU budget, timeout, concurrency, request complexity |

Each endpoint should have an appropriate *resource budget*. Limits should be published in API documentation, enforced server-side, and may vary by plan, client, or tenant if business policy permits. Never let the client choose limits via an unchecked parameter.

## 3. Request body limits

The request body is a direct source of memory and CPU consumption. The server must cap received bytes before parsing, then limit the structure and complexity of parsed data.

### 3.1. Total byte limits

For example, a profile creation endpoint only needs a small JSON payload and may set a 256 KB body limit. A file upload endpoint may have separate limits, such as 10 MB per file and 12 MB for the entire multipart request. These numbers are only examples; determine values based on valid payloads and system capacity.

Limits must be enforced at:

1. **CDN/load balancer/API gateway/reverse proxy:** Block oversized requests before forwarding to the application.
2. **Web server/container:** Limit requests and buffering according to server capacity.
3. **Application/framework:** Control actual body size before or during reading, especially for streaming endpoints.
4. **Business validation:** Limit field count, string length, element count, and nested structure.

Do not rely solely on `Content-Length`. This header may be missing, inaccurate, or not reflect total data read across all transfer modes. For chunked transfers or streaming, the server/gateway must count actual bytes read and stop reading once the limit is exceeded. Never pre-allocate a buffer sized by a client-provided `Content-Length` before verifying the limit.

### 3.2. Post-decompression limits

If the API accepts `Content-Encoding: gzip` or another coding, a small compressed body can decompress into huge data (*decompression bomb*). Limit all of the following:

- Bytes received before decompression.
- Bytes after decompression.
- Maximum compression ratio if appropriate.
- Time and CPU spent decompressing.
- Number of allowed nested compression layers.

Only support content codings that are genuinely needed. If an endpoint does not support a coding, reject it explicitly. Do not decompress repeatedly or without limits simply because a header was sent.

### 3.3. JSON/XML structure limits

Byte limits alone do not prevent all malicious payloads. A small, deeply nested JSON document can exhaust parser or validator CPU/stack. An object with tens of thousands of fields, large arrays, or extremely long strings can also cause memory pressure.

Set appropriate limits for:

- Maximum nesting depth.
- Number of array elements and object fields.
- Individual string length and total document size.
- Number of validation errors collected/returned.
- Number of referenced items requiring database lookups.

If XML is supported, configure the parser securely and disable DTDs/external entities when unnecessary; limit depth, node count, and document size. If JSON polymorphic deserialization is supported, avoid allowing arbitrary payload-controlled class types.

### 3.4. Multipart upload limits

Multipart requests can contain many parts, each with its own headers and body. Limiting total request size alone is insufficient if a single request has thousands of small parts. Limit total bytes, per-file size, part count, metadata size, upload duration, and storage capacity.

Example Spring Boot configuration for multipart:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

These properties apply to multipart in the Servlet stack; they are not general limits for all JSON requests. Configure additional limits at the reverse proxy/container and verify against the exact Spring Boot version in use. Do not leave temporary files stored indefinitely; clean up failed/expired files and enforce per-tenant quotas.

### 3.5. Streaming instead of buffering entirely in memory

For large files or sequential data, streaming reduces peak memory by processing chunks incrementally. However, streaming does not replace limits on total bytes, duration, minimum transfer rate, connection count, and destination capacity. If the consumer is slow, apply backpressure so the producer does not build an unbounded queue.

Avoid calling `readAllBytes()` or deserializing an entire large file into memory when the workflow can stream. Set limits and verify before writing the final file; use secure temporary files and only publish once upload and validation succeed.

### 3.6. Status codes when the body exceeds limits

`413 Content Too Large` (formerly known as Payload Too Large) is the appropriate response when request content exceeds the server-allowed limit. Errors should follow a consistent format and never expose stack traces or internal configuration.

Example:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/request-too-large",
  "title": "Content Too Large",
  "status": 413,
  "detail": "Request body exceeds the 256 KB limit for this endpoint."
}
```

If the body size is valid but JSON syntax is malformed, typically return `400 Bad Request`. If the media type is unsupported, return `415 Unsupported Media Type`. Do not use the same error code for every cause when clients need to know how to fix their requests.

## 4. Page size and pagination limits

Pagination allows clients to fetch data in chunks, yet the API must still cap the size of each page. If arbitrary page sizes are allowed, clients can request too many records in a single call.

### 4.1. Setting default and maximum page sizes

For example, an endpoint with a default page size of 20 and maximum of 100:

```http
GET /api/orders?page=0&size=20 HTTP/1.1
Authorization: Bearer <access-token>
```

If a client sends `size=100000`, the server must reject it or clamp it to 100 per the API contract. Choose an explicit behavior:

- **Clamp:** Cap the value to the maximum and return the actual page size used in response metadata.
- **Reject:** Return `400 Bad Request` when `size` exceeds the maximum, letting the client know it must adjust the request.

Never silently process a page size vastly different from what the client requested without reflecting it in the response.

Example response:

```json
{
  "items": [],
  "page": 0,
  "size": 100,
  "totalElements": 2450,
  "totalPages": 25
}
```

Metadata must reflect the actual applied page size, not the unvalidated input value.

### 4.2. Validating page, size, and integer overflow

Do not validate only `size`. Also check:

- Page index is non-negative.
- Page size is positive and does not exceed the maximum.
- Offset calculation cannot suffer integer overflow.
- Sort fields are in an allowlist; never concatenate client-supplied sort strings directly into SQL.
- Filters have bounded count and length.
- Total page count or `COUNT(*)` does not trigger overly expensive queries on large datasets.

For example, `page=2147483647` and `size=100` can overflow when computing `page * size` with standard integers. Use appropriate numeric types, check before multiplying, and reject invalid values.

### 4.3. Offset pagination and deep pagination

Simple offset pagination:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :page_size OFFSET :offset;
```

When the offset is very large, the database may have to scan or skip many rows before returning results. This consumes CPU/I/O and can slow down the entire system. Cap maximum page/offset, create indexes matching common filters and sorts, and inspect query plans.

For large datasets or when stable pagination is needed, consider cursor/keyset pagination:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND (created_at, id) < (:cursor_created_at, :cursor_id)
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
```

Cursors must rely on a stable sort order with a unique tie-breaker and be validated server-side. Even if a cursor is signed or encrypted against tampering, still verify tenant, filters, and permissions; a cursor is not an access-granting credential. Decide whether cursors expire and how to handle data changes between pages.

### 4.4. Avoiding data leakage via total count and sort/filter

`totalElements` can reveal data volume of another tenant if the count query lacks a tenant filter. Certain filters or sort fields can produce extremely expensive queries. Allow only indexed/supported fields, cap condition count, filter depth, and search date ranges. For large datasets, consider omitting exact total record counts or using cached/estimated counts if business requirements allow.

### 4.5. Example of clamping page size in Java

```java
public record PageRequestSpec(int page, int size) {
    public static PageRequestSpec of(int page, int requestedSize) {
        if (page < 0) {
            throw new IllegalArgumentException("page must be non-negative");
        }
        if (requestedSize <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }

        int maxSize = 100;
        int actualSize = Math.min(requestedSize, maxSize);
        return new PageRequestSpec(page, actualSize);
    }
}
```

This example clamps `size` to 100. In a real application, you may choose to reject instead of clamp, and you must verify offset calculations with safe arithmetic before constructing a `PageRequest` or running a query. Tenant filters and object authorization must still be enforced in the query.

## 5. Batch size limits

Batch APIs allow sending multiple operations in one request to reduce round trips. However, oversized batches increase memory consumption, processing time, locks, transaction logs, and blast radius on failure.

Example:

```http
POST /api/orders/batch-update HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "items": [
    {"id": "O-100", "status": "CANCELLED"},
    {"id": "O-101", "status": "CANCELLED"}
  ]
}
```

If the API does not limit item count, a single request can contain tens of thousands of operations. The server must enforce maximum item count, total bytes, per-item size, and maximum cost.

### 5.1. Essential limits for batches

- Maximum number of items in a batch.
- Total request bytes and per-item size.
- Number of fields and string lengths within each item.
- Number of database operations or external service calls triggered.
- Maximum processing time and number of concurrent batches.
- Number of detailed errors returned to avoid oversized responses.
- Number of batches per user/client/tenant over a time period.

Maximum batch size should be based on load measurements and operation characteristics. A batch updating a single field has a different cost than a batch creating transactions or calling multiple external services. Different limits can apply per endpoint type and plan, but the server must decide and enforce them.

### 5.2. Per-item and overall validation

Do not validate only that the array is non-empty. Also check:

- `items` does not exceed the maximum and contains no nulls.
- Each item matches the schema, has a valid ID, and contains only modifiable fields.
- No duplicate IDs if disallowed by business rules.
- Every object belongs to the tenant and scope the principal is permitted to access.
- Total operations and dependency calls stay within budget.
- Items are compatible with current business state.

Example DTO:

```java
public record BatchUpdateRequest(
        @NotEmpty
        @Size(max = 100)
        List<@NotNull @Valid OrderUpdateItem> items) {
}

public record OrderUpdateItem(
        @NotNull UUID id,
        @NotNull OrderStatus status) {
}
```

`@Size(max = 100)` limits item count after the body is parsed. It does not replace request byte limits at the gateway/server because the application has already received and parsed the body to run Bean Validation. Both layers must be enforced.

### 5.3. Atomic batch or partial success?

The API must clearly document semantics when an item fails:

- **Atomic:** All operations succeed or the entire batch rolls back. Suitable when changes must stay consistent together, though large batches can hold transactions/locks for a long time.
- **Partial success:** Processes each item independently and returns per-item success/failure results. Suitable for imports or independent updates, though clients must handle retries and non-uniform outcomes.
- **Asynchronous job:** Accepts the request, performs preliminary validation, creates a job, and processes it in the background. Suitable for long or large tasks; requires job status, quotas, cancellation, retries, and result retention limits.

Do not hold a single long database transaction for tens of thousands of items unless atomicity is truly required. You can split into small chunks, commit per chunk, and track progress. If business rules require atomicity, cap batch size small enough for the transaction to finish within budget.

### 5.4. Idempotency and retries

Clients may retry upon timeout even when the server has processed part or all of the batch. For operations creating transactions or side effects, require an idempotency key or unique operation identifier. The server stores processing results keyed by principal/client, endpoint, and idempotency key for an appropriate retention period; repeated requests must return the corresponding result instead of re-executing side effects.

For partial success, each item may need its own item ID or idempotency key. Do not blindly retry an entire batch if some items already succeeded. The response must clearly indicate which items succeeded and which can be safely retried.

### 5.5. Controlling concurrency and backpressure

Small batches running thousands of times concurrently can still exhaust resources. Limit concurrent jobs per tenant/client, queue depth, worker count, and database connections. Use backpressure or reject early when overloaded; never push requests into an unbounded queue.

For background jobs, limit pending job count and total input size. Set timeouts, retries with backoff, and maximum retry counts. Dead-letter queues need quotas and cleanup processes; endlessly retrying a failing payload creates a resource-consuming loop.

## 6. Combining size, count, and time limits

A single isolated limit is insufficient. For example, a 1 MB body can contain an array of thousands of small elements; a 100-item batch can cause each item to call a slow external API; a page size of 100 can execute an unindexed query and time out.

Enforce multiple layers:

| Layer | Controls | Goal |
|---|---|---|
| Gateway/proxy | Request bytes, header bytes, connections, timeouts, rate limits | Block large or slow requests before the application |
| HTTP server | Read timeout, max connections, request limits | Protect sockets, threads, and buffers |
| Parser/validation | Depth, field count, array count, string length | Limit parsing cost and object graph size |
| API contract | Page size, batch size, file size, filter count | Cap work per request |
| Service | Business budget, dependency calls, concurrency | Prevent overly expensive business operations |
| Database | Query timeout, indexes, connection pool, row limits | Protect database and locks |
| Background worker | Queue capacity, job concurrency, retry budget | Prevent backlogs and retry storms |
| Tenant/client policy | Quotas, rate limits, storage budgets | Prevent one actor from monopolizing shared resources |

### 6.1. Timeouts and deadlines

Set separate timeouts for reading requests, database queries, external service calls, and the entire request. Timeouts across layers must be coordinated so requests are not held indefinitely. Propagate an overall deadline so downstream steps stop executing once the request has expired. Cancel work when the client disconnects whenever feasible and safe.

### 6.2. Rate limits, quotas, and concurrency limits

- **Rate limit:** Number of requests within a time window.
- **Quota:** Total usage per day/month or service tier.
- **Concurrency limit:** Number of requests/jobs running simultaneously.
- **Resource budget:** Total allowed bytes, rows, CPU time, dependency calls, or cost.

Apply by principal, API client, tenant, and IP depending on the endpoint. Do not limit by IP alone because multiple users may share NAT; nor by user alone if a key/service account can act across many users. Global protection is needed to safeguard the system when many clients spike together.

### 6.3. Fair limits across tenants

In multi-tenant systems, a single tenant can send a high volume of valid requests and exhaust database connections or workers. Use per-tenant quotas/concurrency limits, caps on export jobs and storage, and global capacity limits. When a tenant hits a quota, return a clear response indicating when to retry if determinable.

Never let a client-supplied tenant ID determine the quota bucket. Buckets must bind to the verified tenant context; otherwise, callers can alter the ID to evade limits or exhaust another tenant's quota.

## 7. Implementation with Spring Boot/Spring MVC

Spring provides several control layers, though no single property covers all request body types. Combine proxy/container configuration, multipart settings, validation, and endpoint logic.

### 7.1. Multipart configuration

Example:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

These limit multipart files and total multipart requests in the Servlet stack. For JSON bodies, configure limits at the gateway/web server or use a byte-counting request reader; do not assume these two multipart properties restrict all body types.

### 7.2. Limiting page size

When using Spring Data `Pageable`, you can configure a resolver to cap maximum page size. Example MVC configuration skeleton:

```java
@Configuration
class WebConfiguration implements WebMvcConfigurer {

    @Override
    public void addArgumentResolvers(
            List<HandlerMethodArgumentResolver> resolvers) {
        PageableHandlerMethodArgumentResolver resolver =
                new PageableHandlerMethodArgumentResolver();
        resolver.setMaxPageSize(100);
        resolver.setFallbackPageable(PageRequest.of(0, 20));
        resolvers.add(resolver);
    }
}
```

This is a resolver configuration example; verify how your application registers default resolvers to avoid duplicate registration or inadvertently overriding other resolvers. Even when the framework caps page size, services/repositories must still enforce tenant scope, sort/filter allowlists, and deep offset controls.

### 7.3. Limiting batches with validation

```java
public record BatchCancelRequest(
        @NotEmpty
        @Size(max = 100)
        List<@NotNull UUID> orderIds) {
}
```

The controller can accept the validated DTO:

```java
@PostMapping("/api/orders/batch-cancel")
ResponseEntity<BatchResult> cancelBatch(
        @Valid @RequestBody BatchCancelRequest request,
        AuthenticatedPrincipal principal) {

    BatchResult result = orderService.cancelBatch(
            principal, request.orderIds());
    return ResponseEntity.ok(result);
}
```

The service must still verify tenant/object authorization, order state, and business limits. Validation annotations do not enforce rate limits, body byte limits, timeouts, or concurrency limits.

### 7.4. Do not use async to evade limits

Offloading work to `@Async` or a queue does not make the cost disappear. Cap executor queue capacity, worker threads, job concurrency, job deadlines, and retry counts. Using an unbounded queue merely shifts the failure from the HTTP request to a background backlog.

## 8. Status codes and error responses

Choose status codes based on the cause:

| Status | When to use |
|---|---|
| `400 Bad Request` | Malformed page/size/batch parameters or API rule violations when policy chooses rejection |
| `413 Content Too Large` | Request body/file exceeds byte limit |
| `414 URI Too Long` | URI exceeds server/proxy limit |
| `415 Unsupported Media Type` | Unsupported media type or content coding |
| `422 Unprocessable Content` | Payload is parseable but invalid per schema/business rules |
| `429 Too Many Requests` | Rate limit or policy quota exceeded; may include `Retry-After` |
| `503 Service Unavailable` | System temporarily overloaded or unable to accept work; may include `Retry-After` |
| `504 Gateway Timeout` | Gateway did not receive a timely upstream response |

Do not use `413` for page size or batch item count if body bytes are within limits; these are typically parameter/contract errors and should return `400` or `422` per API conventions. When a rate limit is exceeded, `429` is more appropriate than `503`; when the system is globally overloaded and temporarily unable to serve, `503` may be used.

Error responses should have stable error codes, minimal disclosure, and actionable guidance:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit-exceeded",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Concurrent batch processing limit exceeded.",
  "retryAfterSeconds": 30
}
```

Never return stack traces, SQL queries, sensitive internal limits, or data about other tenants/clients. If page size is clamped, response metadata must reflect the actual applied page size.

## 9. Monitoring and alerting

To verify whether limits are appropriate, measure both usage and system impact.

Useful metrics:

- Request body bytes: p50/p95/p99, rejected request count, long-running streaming requests.
- Page size, offset/cursor depth, rows read/returned, query duration, and count query duration.
- Batch item count, total bytes, processing duration, item failure rate, and retry count.
- CPU, heap/memory, GC pauses, thread pools, queue depth, and connection pool saturation.
- Upload bytes, temporary files, storage quotas, and file retention times.
- Rate limits/quotas by principal/client/tenant and count of `429`/`503` responses.
- Dependency latency, timeouts, query cancellations, and serialization errors.

Alert when large requests or page/batch sizes frequently hit maximums, query p95/p99 rises, queue backlogs grow, database pools near exhaustion, or one tenant consumes an abnormal share of resources. Distinguish legitimate clients hitting limits from abusive behavior; contracts or quotas can be adjusted after measuring real-world data.

Logs should capture request ID, endpoint, verified principal/client/tenant ID, size and element counts, limit decision, processing time, and error code. Do not log full bodies, tokens, cookies, or sensitive data solely to investigate resource consumption.

## 10. Testing resource limits

Testing must cover cases just below, exactly at, and above the limit. Also verify that the system recovers properly after rejecting requests.

| Category | Test case | Expected result |
|---|---|---|
| Body bytes | Body below, equal to, and above maximum | Valid requests succeed; oversized bodies receive `413` |
| Missing Content-Length | Chunked/streaming body exceeding limit | Server counts actual bytes and stops when exceeded |
| Decompression | Small compressed body expanding past limit | Rejected before exhausting memory/CPU |
| JSON depth | Nested object exceeding allowed depth | Parse/validation rejected cleanly |
| Array/field count | Oversized array or too many fields | Rejected per schema/resource limit |
| Multipart | Too many parts or file exceeding max-file-size | Rejected and temporary files cleaned up |
| Page size | `size=0`, negative, equal to max, and above max | Clamp/reject behavior matches contract |
| Page offset | Huge page index causing overflow/deep pagination | Rejected or cursor flow maintains bounded cost |
| Sort/filter | Unknown fields, too many filters, or complex sorts | Only allowlisted options accepted |
| Batch count | 0, 1, max, and max+1 items | Validation and maximum enforced properly |
| Duplicate items | Same ID repeated in batch | Handled per published semantics without unintended side effects |
| Partial failure | Some items fail mid-batch | Clear per-item results; safe retry |
| Atomic failure | One item fails in an atomic batch | Full rollback if contract requires atomicity |
| Concurrency | Multiple large batches running simultaneously | Concurrency/queue limits enforced, no unbounded backlog |
| Tenant fairness | One tenant sends sustained high load | Tenant quota enforced, other tenants retain resources |
| Recovery | After limit-exceeding or timed-out requests | Connections, threads, temp files, and transactions released |

Load tests should use production-like data and queries, including large and small tenants, complex object graphs, failing batches, and slow dependencies. Verify not only throughput but also memory, GC, database pools, queue depth, and recovery time after spikes.

## 11. Pre-release design checklist

- [ ] Each endpoint has clear body byte limits at both the gateway/proxy and application as appropriate.
- [ ] Bodies are counted by actual bytes; do not trust `Content-Length` alone.
- [ ] Limits exist for post-decompression size, parser depth, field count, array count, and string length.
- [ ] Multipart caps total request size, per-file size, part count, upload duration, and storage quota.
- [ ] Large files use streaming/backpressure appropriately; temporary files are cleaned up.
- [ ] Pagination defines default/max page sizes, valid page indices, and handles offset overflow/deep pagination.
- [ ] Sort/filter fields are allowlisted and queries have appropriate indexes/timeouts.
- [ ] Batches enforce maximum item counts, bytes, per-item validation, and clear atomic/partial semantics.
- [ ] Batches/jobs have idempotency, retry budgets, concurrency limits, and queue capacity.
- [ ] Quotas/rate limits/concurrency apply per principal, client, tenant, and global capacity.
- [ ] Timeouts/deadlines exist for requests, queries, and dependency calls.
- [ ] `400`, `413`, `422`, `429`, and `503` are used consistently and responses do not leak internals.
- [ ] Metrics track body/page/batch sizes, query latency, memory, queues, and database pools.
- [ ] Tests cover boundaries, limit violations, concurrency, tenant fairness, and recovery.

Request body limits protect data ingestion and parsing; page sizes bound query and response volume; batch sizes cap operations per call. Combining them with timeouts, quotas, concurrency controls, backpressure, and monitoring helps APIs maintain availability even when clients send large payloads, run expensive queries, or generate high concurrent load.
