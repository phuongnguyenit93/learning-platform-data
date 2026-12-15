# Pagination limit

## 1. Pagination limit is a security requirement

Pagination splits a result set into smaller chunks. In APIs, a pagination limit typically caps how many items a request may ask for or receive in one page.

Example:

```http
GET /api/documents?limit=25&offset=0
```

If the server passes the client-supplied limit directly, a single request could ask for millions of records. Impact can surface across multiple layers:

- Databases read, sort, or join excessive data.
- Applications hold huge object sets in memory.
- Mapping and serialization consume heavy CPU.
- Responses consume bandwidth, connection duration, and proxy resources.
- Other requests slow down due to shared connection pools, threads, or quotas.

Therefore, pagination limits are not just UI convenience. They form part of resource-consumption control and availability protection.

However, "at most 100 records per page" still does not prove an API has appropriately bounded cost. One hundred huge records, deep nested relationships, or a query scanning millions of rows can still exert heavy load.

Good security requirements need to specify page size, pagination type, permitted depth, related costs, and handling when hitting limits.

### 1.1. Limits are decided by the server

Clients may request a page size, yet the server must enforce the actual cap.

An illustrative contract:

```text
Default size: 25 items
Minimum size: 1 item
Maximum size: 100 items
Maximum offset: 10,000
Out-of-range values: return validation error before querying data
```

These numbers merely illustrate specification style. A product's values must rest on response structure, real data sizes, system capacity, and endpoint latency targets.

Do not assume the same limit fits document title lists, aggregate reports, and lists with embedded files. Cost per item can differ vastly.

### 1.2. Pagination limits differ from rate limits

| Control | Question |
|---|---|
| Pagination limit | How many items may one request retrieve? |
| Response size limit | How many bytes at most may one response generate? |
| Query budget | How much resource or time may a query consume? |
| Rate limit | How many requests may a principal send in a time period? |
| Concurrency limit | How many jobs may execute simultaneously? |

A single huge request can cause trouble even without exceeding rate limits. Conversely, thousands of requests with tiny limits can still exhaust resources.

Controls complement each other. Do not use the presence of rate limiting to permit arbitrary limits, and do not treat small page limits as proof against bulk scraping of all data.

## 2. Factors that increase per-page cost

### 2.1. Rows returned do not equal rows read

A query with LIMIT 100 may still have to:

- Scan a huge dataset to find 100 matching rows.
- Sort many rows before taking results.
- Skip past a very deep offset.
- Evaluate expensive expressions or joins.
- Check permissions across many records.
- Run a separate count query over the entire set.

LIMIT caps query output, not a universal guarantee that the database only touches that exact row count.

Requirements need to tie pagination to filter conditions, sort orders, suitable indexes, and endpoint execution budgets.

### 2.2. One item can contain a lot of data

For example, a document containing:

```json
{
  "id": "doc-example",
  "title": "Document",
  "content": "...",
  "comments": [],
  "attachments": [],
  "history": []
}
```

If every item holds long content and large child collections, capping at 100 documents fails to cap total comments, attachments, or content length.

List endpoints should define projections: which fields return per item. Large contents or high-cardinality relationships may require separate endpoints with independent pagination.

### 2.3. Fan-out multiplies the budget

If each document triggers the service to call another API or run a detail query, 100 documents can trigger 100 subtasks.

With nested data:

```text
50 projects × 100 documents per project × 50 comments per document
```

child item counts can vastly exceed the top-level limit.

Requirements should cap item counts per collection, expansion depth, and total request cost. In GraphQL or field-selecting APIs, a limit on a root list does not automatically bound all child branches.

## 3. Input contract for pagination parameters

### 3.1. Specify names and semantics

Common styles:

| Style | Example | Points to specify |
|---|---|---|
| Limit and offset | limit=25&offset=50 | Size and depth caps |
| Page and size | page=3&size=25 | 0-based or 1-based pages; overflow-checked multiplication |
| Cursor | limit=25&cursor=... | Structure, integrity, scope, and cursor lifetime |
| Forward/backward | first, after, last, before | Allowed combinations and limits per direction |

Do not allow mixing every style simultaneously without conflict-resolution rules. For instance, a request providing both offset and cursor must be rejected or handled per a published rule.

Confusion between 0-based and 1-based paging can produce unexpected requests. Specifications must stay consistent across APIs, SDKs, and documentation.

### 3.2. Defaults must be finite

Missing limit must resolve to a bounded default, never "return everything."

Distinguish:

- Missing parameter: use default.
- Empty parameter value: error or default.
- Value 0: allowed or rejected.
- Negative values: rejected.
- Oversized values: rejected or clamped down.
- Non-integer values: rejected.

For example, one API may specify limit=0 as invalid, while another uses it to fetch metadata only. Both require explicit specification; never let 0 accidentally mean "unlimited" due to library behavior.

### 3.3. Choose reject or clamp

Two contracts may be used:

| Handling | Example when limit=1000 and cap is 100 |
|---|---|
| Reject | Return validation error without querying data |
| Clamp | Process with effectiveLimit=100 and publish actual value |

Reject helps catch client bugs and enforces strict contracts. Clamp can be convenient for some APIs yet must be implemented consistently.

If clamping:

- Very large or malformed values must still be parsed safely.
- Responses should state the actual size or provide accurate next links.
- Queries, prefetching, and serialization must all use effectiveLimit.
- Never execute work for the original value and truncate the response down to 100 afterward.

Whichever option is chosen, internal limits must always take effect.

### 3.4. Duplicate parameters and unusual data types

A request:

```http
GET /api/documents?limit=10&limit=1000000
```

can be interpreted differently across layers: taking first, last, or a list. Define a unified policy, such as rejecting duplicate pagination parameters.

Similarly, when parameters live in JSON, do not accept arbitrarily typed inputs:

```json
{
  "limit": [10, 1000000],
  "offset": {"value": 0}
}
```

Some frameworks support permissive binding; security contracts should enforce exact types, exact multiplicity, and zero coercions that alter meaning.

### 3.5. Integer overflow and offset arithmetic

With page and size:

```text
offset = page × size
```

validate both operands and the multiplication. A value parsed into a large integer can overflow when cast to a narrower type or multiplied prior to checks.

Avoid this order:

```text
parse → unchecked multiply → cast → check offset afterward
```

Instead, bound input ranges first, use checked arithmetic or sufficiently wide types, and validate the result before calling the repository.

Representations such as floats, scientific notation, leading plus signs, or strings with whitespace require clear rules. Accepting or rejecting them is a contract choice rather than an accidental artifact of each layer's parser.

## 4. Java example: turning raw input into a bounded window

The example below targets Java 17 or later, adopts a reject policy, and accepts only unsigned ASCII decimals without whitespace or leading zeros, except for the value 0 itself.

```java
public final class Pagination {
    public static final int DEFAULT_LIMIT = 25;
    public static final int MAX_LIMIT = 100;
    public static final int MAX_OFFSET = 10_000;

    private Pagination() {
    }

    public record Window(int limit, int offset) {
        public Window {
            if (limit < 1 || limit > MAX_LIMIT) {
                throw new IllegalArgumentException("Invalid limit");
            }
            if (offset < 0 || offset > MAX_OFFSET) {
                throw new IllegalArgumentException("Invalid offset");
            }
        }

        public int fetchLimit() {
            return limit + 1;
        }
    }

    public static Window parse(String rawLimit, String rawOffset) {
        int limit = rawLimit == null
                ? DEFAULT_LIMIT
                : parseDecimal(rawLimit, "limit", 3);

        int offset = rawOffset == null
                ? 0
                : parseDecimal(rawOffset, "offset", 5);

        return new Window(limit, offset);
    }

    private static int parseDecimal(
            String raw,
            String parameter,
            int maxDigits
    ) {
        if (raw.isEmpty() || raw.length() > maxDigits) {
            throw new IllegalArgumentException(
                    "Invalid " + parameter
            );
        }

        if (raw.length() > 1 && raw.charAt(0) == '0') {
            throw new IllegalArgumentException(
                    "Invalid " + parameter
            );
        }

        int result = 0;

        for (int i = 0; i < raw.length(); i++) {
            char current = raw.charAt(i);

            if (current < '0' || current > '9') {
                throw new IllegalArgumentException(
                        "Invalid " + parameter
                );
            }

            result = Math.addExact(
                    Math.multiplyExact(result, 10),
                    current - '0'
            );
        }

        return result;
    }
}
```

Contract behavior:

| Input | Outcome |
|---|---|
| Missing limit and offset | limit=25, offset=0 |
| limit=1 | Accepted |
| limit=100 | Accepted |
| limit=101 | Rejected |
| limit=0 | Rejected |
| limit=-1 | Rejected |
| Empty limit | Rejected |
| limit=01 | Rejected per example representation convention |
| offset=10000 | Accepted |
| offset=10001 | Rejected |
| Very long digit string | Rejected prior to query |

The example checks string length before parsing and checks bounds inside `Window`. `fetchLimit` reaches at most 101 so addition never nears integer overflow in this contract.

Responsibilities outside this parse function include:

- The HTTP adapter must reject duplicate parameters before picking rawLimit.
- Validation failures must map to controlled client error responses.
- Repositories must use `Window`, never re-reading raw values from requests.
- Systems still need URL and request length limits at the right boundaries.
- `MAX_OFFSET` must be evaluated against real data and query plans.

Do not echo huge raw input strings in error messages or logs. Record only error codes and needed details per operational policy.

## 5. Enforce limits at the query layer

### 5.1. Do not load everything and slice the list

Handling that fails resource goals:

```text
allRows = repository.findAllMatching(...)
return allRows.take(validatedLimit)
```

Even if the response holds 100 items, the application and database may have processed the entire dataset.

Desired pattern:

```text
window = validatePagination(request)
rows = repository.findVisiblePage(
    trustedContext,
    validatedFilters,
    window
)
return buildPage(rows, window)
```

Limits must pass down into the query or underlying data reader, not solely the presentation layer.

### 5.2. Scoped query example

A simple example listing documents owned by the caller:

```sql
SELECT id, title, created_at
FROM document
WHERE tenant_id = :trusted_tenant_id
  AND owner_id = :authenticated_user_id
ORDER BY created_at DESC, id DESC
LIMIT :fetch_limit
OFFSET :validated_offset;
```

Values must be bound via parameterized data-access mechanisms, never concatenated into SQL from request strings.

The `owner_id` predicate illustrates only a simple ownership policy. If the product supports group sharing or grants, queries must reflect that actual scope.

Authorization must be applied before pagination and metadata calculation. Filtering permissions after fetching a global page can leak counts, yield unstable pages, or pull out-of-scope data into intermediate layers.

### 5.3. Ordering must be deterministic

`ORDER BY created_at` without a tie-breaker may yield non-deterministic ordering when multiple records share timestamps.

Adding a stable tie-breaker, such as `id`, defines clear page boundaries:

```text
created_at DESC, id DESC
```

Sort columns must be chosen from an allowlist. Never take an arbitrary `ORDER BY` snippet or column name from a cursor or request and concatenate it into the query.

Even with unique ordering, insertions or deletions between requests can shift offset pagination results. If a feature needs a consistent snapshot, build a dedicated design; deterministic ordering does not create snapshots by itself.

### 5.4. Fetch one extra item to determine hasNext

If a client asks for L items, the server can query up to L+1 items:

```text
fetchLimit = L + 1
hasNext = fetched items > L
items = at most the first L items
```

The probe item must not be returned or counted as an item of the current page.

For cursors, the next cursor should reference the last item actually returned, not the probe item. Using the probe item's position as the boundary can cause the next page to skip it.

This technique avoids a global count just to check whether more pages remain, yet does not automatically make the underlying query cheap. Appropriate scoping, indexes, and budgets remain mandatory.

## 6. Deep offsets and cursor pagination

### 6.1. Why bound offsets?

A huge offset can force the engine to skip past vast numbers of results before returning a small page. Exact cost depends on engine, indexes, and query plans, yet never assume a small limit makes deep offsets cheap.

Contracts can:

- Cap the maximum offset.
- Support offsets only for moderately sized lists.
- Switch to cursors for long traversal flows.
- Provide quota-controlled asynchronous exports for bulk retrieval needs.

When exceeding the offset ceiling, responses should guide clients toward documented supported access paths. Never drop limits simply because a client wants the "last page."

### 6.2. Keyset pagination

Ordered descending by `created_at` and `id`, subsequent pages can resume from the last returned position:

```sql
SELECT id, title, created_at
FROM document
WHERE tenant_id = :trusted_tenant_id
  AND owner_id = :authenticated_user_id
  AND (
      created_at < :last_created_at
      OR (
          created_at = :last_created_at
          AND id < :last_id
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT :fetch_limit;
```

This example assumes non-null columns and an ID type supporting ordered comparison. Real designs must align sort order, timestamp precision, data types, and indexes.

Keyset avoids representing position via large offsets, yet does not make every filter cheap. Filters misaligned with indexes or complex joins still require cost evaluation.

### 6.3. Cursors are untrusted data

A cursor typically carries pagination state. It might hold:

```json
{
  "version": 1,
  "tenant": "tenant-reference",
  "filterFingerprint": "fingerprint-of-normalized-query",
  "sort": "createdAtDesc",
  "lastCreatedAt": "2026-01-01T10:00:00Z",
  "lastId": "object-reference",
  "expiresAt": "2026-01-01T10:15:00Z"
}
```

This structure illustrates only logical payload, not a complete token.

Requirements must specify:

- Maximum cursor length before decoding or parsing.
- Accepted schema, version, and data types.
- Integrity protection or server-side state storage.
- Tenant, filter, and sort scope the cursor belongs to.
- Expiration if the cursor has a finite lifetime.
- Handling of malformed, stale, or mismatched cursors.

Base64 provides neither integrity nor confidentiality. If a cursor holds sensitive data, a signature only prevents tampering without hiding contents. Encryption or random server-state tokens may be needed depending on the model.

Do not invent a custom token cryptography scheme just for cursors. Use established cryptographic components or server-state mechanisms with proper key management.

### 6.4. Cursors do not replace authorization

Even a validly signed cursor is not permission to read resources.

Every page must enforce current permissions per the function's contract. If membership is revoked, old cursors must not continue granting access outside policy.

If responses depend individually on the subject, bind the cursor or query to the appropriate subject. A cursor must not transfer one user's authorized view to another user.

If a system intentionally uses capability tokens to grant access, that is a dedicated authorization mechanism with its own scope, lifetime, revocation, and security requirements; do not assume every cursor plays that role.

### 6.5. Never let cursors drive arbitrary queries

After verifying a cursor, the server must still map values into allowed structures:

- Sort comes from a finite allowlist, never a SQL fragment.
- Last position uses fixed data types.
- Limit is always checked against current policy.
- Tenant still comes from trusted context.
- Filters match cursor context or are re-validated.

A signed cursor carrying a large page size issued under an old configuration must not unexpectedly bypass current safety ceilings.

## 7. Counts, projections, and response budgets

### 7.1. Total counts have their own budget

An API returning:

```json
{
  "items": [],
  "total": 1234567
}
```

may execute a costly count query even when `items` is tiny.

Decide:

- Is an exact total truly needed on every request?
- Does the count apply the same permission scope and filters?
- Can count be omitted in favor of `hasNext` only?
- Are estimates or capped counts used, and how are clients informed?
- Does count have appropriate timeouts or caching?

Never present estimates as exact figures. Never return tenant-wide counts if callers may see only a subset, unless a dedicated statistics permission exists.

### 7.2. Projections cap per-item cost

A list endpoint might return only:

```json
{
  "id": "doc-example",
  "title": "Document Title",
  "updatedAt": "2026-01-01T10:00:00Z"
}
```

Document body, history, and files are retrieved via separate controlled operations.

If clients can choose `fields` or `include`, apply allowlists and corresponding budgets. Do not let `include=all` open every nested relationship even when the root limit remains small.

Field-length caps or child-item caps may be necessary to keep total response size predictable.

### 7.3. Byte counts must be clearly defined

When setting response budgets, clarify whether you measure:

- Uncompressed UTF-8 JSON.
- Compressed bytes on the wire.
- Total volume read from data sources.
- Or a combination of limits.

A small compressed response can still demand substantial memory and CPU to build prior to compression. Thus, capping compressed bytes alone misses important goals.

When exceeding budget, the API needs designed behavior. Do not stream half a JSON document and abruptly change status codes. Bounded buffering, early measurement, or streaming protocols with dedicated error frames may be required.

If permitted to return fewer items than `requestedLimit` due to byte budgets, the next cursor must point to the last item actually returned to prevent skipping data across pages.

## 8. Time budgets, cancellation, and concurrent load

### 8.1. Client timeouts are not enough

A client giving up waiting does not stop database queries or downstream requests automatically.

Requirements should specify:

- Query or statement timeouts at the data layer.
- Request deadlines.
- Timeouts for downstream calls.
- Cancellation signal propagation and resource limits when cancellation lags.
- Concurrency limits for heavy operations.

These budgets must align so work does not linger long after the request fails.

Do not promise instant cancellation across every layer. Guarantee remaining work stays bounded and observable.

### 8.2. Limits by endpoint type

A metadata endpoint may allow 100 items while an aggregation endpoint allows only 20. Permission to call an API does not grant permission to bypass resource ceilings.

If higher quotas exist for specific service accounts, establish explicit policies with finite bounds. Avoid an "unlimited admin" branch that undermines availability protection.

### 8.3. Export is not unbounded pagination

Bulk data retrieval needs should be modeled as dedicated workflows when appropriate:

```text
Export request
    → check permissions and quotas
    → enqueue with bounded limits
    → process in finite chunks
    → store time-bounded artifact
    → check permissions when downloading results
```

Exports still need row or byte caps, timeouts, concurrency limits, and storage bounds. Never turn a synchronous endpoint into `limit=-1` to satisfy bulk exports.

Pagination is also not an anti-scraping control for entire datasets. Authorized users can still page repeatedly; curbing bulk harvesting requires quotas, behavioral detection, and proper access policies.

## 9. Consistent enforcement architecture

A request flow can be structured as:

```mermaid
flowchart LR
    A["Raw request"] --> B["Validate params & combinations"]
    B --> C["Verified window / cursor"]
    C --> D["Apply authz, allowed filters & sort"]
    D --> E["Bounded query & deadline"]
    E --> F["Projection & response budget"]
    F --> G["Items with pagination metadata"]
```

Proxy or gateway limits help, yet services must not depend solely on them. Internal callers, jobs, or new paths may bypass that gateway.

Shared policies can define parsing and baseline caps while permitting individual endpoints lower ceilings matching their cost.

Components to keep aligned:

| Component | Responsibility |
|---|---|
| HTTP adapter | Type checking, duplicate params, invalid combinations |
| Pagination policy | Defaults, min, max, offset ceiling, versioning |
| Cursor component | Integrity, schema, and scope verification |
| Service | Permissions, filters, query selection, and deadlines |
| Repository | Real bounds at the data source |
| Mapper/serializer | Projection, item counts, and byte budgets |
| Response builder | Accurate `next` cursor, `hasNext`, and effective limit |
| Operations | Monitoring violations, timings, row counts, and resources |

Do not have controllers enforce `max=100` while a repository helper treats `0` as "unlimited." Normalized values must keep identical semantics end-to-end.

## 10. Turning risks into verifiable requirements

### 10.1. Vague vs. concrete requirements

Vague requirement:

> The API must support pagination to prevent overload.

Concrete requirement for a list endpoint:

> The document list endpoint uses a default limit of 25 and accepts only integers from 1 to 100. Offset ranges from 0 to 10,000. Empty, duplicate, wrong-type, or out-of-range parameters are rejected before executing data queries. No special value is interpreted as returning all results.

Enforcement requirement:

> The service must pass the validated `Window` to the repository. The repository fetches at most `limit+1` records to determine `hasNext`; responses return at most `limit` records. Never load the full set and slice at the application layer.

Authorization requirement:

> Query predicates, counts, and cursors must apply the caller's current data scope. Cursors must not substitute for membership or read permission evidence.

Cost requirement:

> Supported filters, sorts, projections, and expansions must carry explicit execution budgets. Every child collection has its own ceiling; total responses and sub-calls must fit within the endpoint budget.

Latency, size, and cost thresholds must be populated from evaluated architectural decisions. Do not leave phrases like "reasonably bounded" in place of measurable numbers or mechanisms.

### 10.2. Traceability requirement template

```text
ID: API-PAGE-01
Asset: API and data-system availability
Endpoint: document list
Inputs:
    limit, offset
Rules:
    default 25
    1 <= limit <= 100
    0 <= offset <= 10,000
    no duplicate parameters
    no return-all mode
Enforcement points:
    adapter + Window type + repository
Response:
    at most limit items
    accurate hasNext from probe item
Evidence:
    boundary values, anomalous inputs, and query inspection
Owner:
    document list API team
```

This is a requirement template, not mandatory configuration for every API.

### 10.3. Risk and evidence table

| Risk | Control | Acceptance evidence |
|---|---|---|
| Client requests huge page | Finite server ceiling | Zero data queries executed for out-of-range values |
| Overflow calculating offset | Checked parsing and arithmetic | Large inputs produce no negative offset or bypass |
| Deep offset causes high cost | Offset cap or cursor | Requests above ceiling follow published behavior |
| Loading all rows then slicing | Bounded at repository | Materialized row counts stay properly bounded |
| Unauthorized or costly counts | Permission scope and count budget | Metadata computes strictly over permitted scope |
| Nested expansion multiplies data | Per-branch caps and total cost cap | No unbounded child collections |
| Tampered cursor | Integrity check or server state | Invalid cursors rejected before query |
| Cross-tenant or cross-filter cursor | Scope binding | Cannot reuse cursor to switch context outside contract |
| Oversized response | Projection and byte budget | No responses exceed defined bounds |
| Many small requests drain pool | Rate and concurrency limits | Concurrent load stays within designed quota |

## 11. Acceptance scenarios

The scenarios below describe implementation verification methods, not test results run on a specific system.

### 11.1. Boundary values

For the illustrative 1..100 contract:

- Missing limit defaults to 25.
- `limit=1` and `limit=100` are accepted.
- `limit=0`, `limit=-1`, and `limit=101` are rejected.
- Long digit strings are handled safely.
- Empty values, spaces, floats, and scientific notation follow exact rules.
- Duplicate `limit` parameters are never interpreted differently across layers.
- Offset at ceiling works; exceeding ceiling is rejected.
- If using `page × size`, results never overflow.

When verifying rejected requests, confirm no expensive list or count query ran prior to validation. Auth or logging may still occur per architecture, yet invalid data work must not start.

### 11.2. Results and metadata

| Data state | Expected outcome |
|---|---|
| No matching items | Empty items; consistent metadata |
| Fewer than limit | Returns exact permitted items |
| Exactly limit with no more data | `hasNext=false` per chosen mechanism |
| More than limit | Returns at most limit, `hasNext=true` |
| Multiple rows with equal sort key | Tie-breaker preserves deterministic order |
| Probe item present | Probe item excluded from current page |
| Page truncated by byte budget | Next cursor omits no unreturned items |
| Data changes between two pages | Behavior aligns with API consistency commitments |

### 11.3. Cursors and permission changes

Cover:

- Truncated, oversized, or malformed cursors.
- Unsupported cursor versions.
- Cursors with invalid integrity.
- Expired cursors if lifetimes apply.
- Cursors reused with different filters or sorts.
- Cursors from another tenant.
- Cursors used after permission revocation.
- Old cursors when current limit ceilings tighten.
- Two requests reusing a cursor per published policy.

Do not assume cursors must be single-use. Replay can be valid for read pagination; if preventing replay is needed, justify it and build dedicated state tracking.

### 11.4. Cost verification

Do not count only items in JSON. Inspect:

- Rows or data read, materialized, and serialized.
- Query plans on representative data volumes.
- Cost of the heaviest supported counts and filters.
- Number of queries or downstream calls per page.
- Memory and CPU when fields are large.
- Response sizes as defined pre- or post-compression.
- Connection hold durations during query timeouts or client drops.
- Concurrent load within designed budgets.

Testing on a table with a handful of rows cannot certify safe ceilings for much larger production datasets.

## 12. Common mistakes and operations

### 12.1. Limiting only in the frontend

Clients can call APIs directly and ignore UI page-size dropdowns. Servers must enforce independently.

### 12.2. Small default without a maximum

A default of 25 helps nothing against `limit=1000000` if the server accepts it. Defaults and ceilings are two separate decisions.

### 12.3. Capping responses after doing all the work

Slicing lists after `findAll` or truncating JSON after building everything fails to protect upstream layers. Limits must reach data sources and workflows.

### 12.4. Trusting Base64 cursors

Base64 is merely encoding. Cursor data still requires schemas, length bounds, and appropriate protection mechanisms.

### 12.5. Counting everything to return one small page

If counts are unnecessary for the feature, omit or separate them. If needed, apply budgets, permission scope, and accuracy disclosures.

### 12.6. Overlooking nested elements

Capping root lists does not cap embedded content, history, or comments. Projections and expansions require dedicated policies.

### 12.7. Monitoring and tuning

Useful metrics include:

- Distribution of `requestedLimit` and `effectiveLimit`.
- Rejection rates from pagination parameters.
- Offset depths used.
- Response sizes.
- Query, count, and serialization durations.
- Downstream sub-calls per page.
- Timeouts, cancellations, and work continuing past deadlines.
- Invalid cursors grouped by cause.

Do not log raw cursors if they hold sensitive data or act as tokens. Log error types, endpoints, and correlation IDs per logging policy.

When changing ceilings, update policies, docs, SDKs, and cursors in sync if affected. Raising maximums for a business request must rest on fresh cost evaluation rather than merely changing a constant.

## 13. Key takeaways

Pagination limits form part of the resource-usage contract: the server controls page size, data traversal, and work volume.

A complete design combines input validation, bounded queries, deterministic ordering, offset ceilings or cursors, authorization scoping, projections, response budgets, and deadlines. Rate limits, concurrency limits, and controlled exports address complementary needs.

Verifiable requirements must specify defaults, ceilings, over-limit behavior, enforcement points, and resource evidence. Small item counts in responses provide protection only when the entire pipeline obeys the designed budget.
