# Offset abuse: preventing pagination position abuse to bypass processing limits

In the **Pagination Security** chapter, offset abuse is exploiting pagination position parameters to force the system to process excessive data, probe results outside the intended scope, or corrupt an action that depends on a page of data. A request returning only a few records can still incur heavy cost if the server has to search, sort, or skip a substantial amount of prior data.

In the business logic protection module, pagination must preserve object-level permissions, tenant scope, resource bounds, and the semantics of the data the user intends to act upon. `offset` is a position within a result set, not an access permission, an approved snapshot, or an identifier of a business intent.

This lesson uses an expense request list with filters and department-level permissions. Numeric limits only illustrate the contract; they are not benchmark measurements or universal safety thresholds for every database.

After this lesson, you can:

- Explain why a small `limit` does not automatically bound the cost of a large offset.
- Validate arithmetic and result windows before executing a query.
- Keep tenant, permissions, and filters inside the exact dataset being paginated.
- Evaluate when to use bounded offset versus cursors or dedicated export jobs.
- Prevent dynamic pages from being used as proof for approval or bulk processing actions.
- Test cost, responses, metadata, and side effects of abnormal pagination requests.

## 1. Response size does not represent full query cost

An endpoint may receive:

```http
GET /expense-requests?offset=9000000&limit=1&status=PENDING_APPROVAL
```

Illustrative SQL:

```sql
SELECT id, created_at, amount, currency
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND state = 'PENDING_APPROVAL'
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

Syntax and execution plans depend on the database engine. For many query types, deep offsets increase the work to find or skip results, especially when sorts, joins, and non-selective filters are involved.

Do not conclude that every engine always reads exactly `offset + limit` rows. Indexes, statistics, filters, and the optimizer can make costs vary. Equally, do not assume returning one row only costs one row's worth of work.

A caller with valid credentials can repeat many such queries to exhaust shared resources, even without trying to read unauthorized data.

## 2. Boundaries to preserve during pagination

For every request, establish:

```text
actor and tenant are verified
dataset has full permissions and allowed filters applied
offset, limit, and arithmetic are within contract
query cost and cumulative usage are controlled
response and metadata do not leak out-of-scope data
no business mutations are triggered from a self-declared page position
```

Distinguish three bounds:

| Bound | Meaning |
| --- | --- |
| Page size | Number of items requested to be returned in one page |
| Result window | Range of positions permitted to be accessed via this pagination mechanism |
| Usage quota | Total requests, work, or data permitted to be read by scope and time |

A page size of 20 does not mean the caller can only obtain 20 records. A finite result window also does not guarantee the caller cannot harvest large volumes of data across different filters. If the product has extraction limits, model and enforce those limits separately.

## 3. Common offset abuse variants

| Variant | Example | Risk |
| --- | --- | --- |
| Huge offset, small limit | Skip millions of positions to return one row | High search, sort, or scan cost |
| Negative offset | `offset=-1` | Fallback or casting produces out-of-contract semantics |
| Integer overflow converting page to offset | `(page - 1) * pageSize` exceeds range | Offset wraps, returns wrong page, or silently drops bounds |
| Sentinel values | `limit=0`, `limit=-1`, `all=true` | A branch treats it as unbounded |
| Conflicting sources | Two offsets or both offset and cursor | Validation and query use different values |
| Probing multiple positions or filters | Scanning many consecutive valid pages | Harvesting or consumption exceeding usage quota |
| Triggering page-based processing | "Approve every item at offset 100" | Processed set may differ from the set the user saw |

Not every deep-page request has malicious intent. Legacy clients, page calculation bugs, or legitimate reporting needs can also generate them. The system still needs bounds and clear responses rather than leaving cost unconstrained.

## 4. Designing arithmetic bounds and result windows

Suppose an endpoint chooses:

```text
1 <= limit <= 100
offset >= 0
offset + limit <= 10,000
```

This bounds the end of the requested slice, not just the offset ceiling alone. A request `offset=9,999, limit=100` exceeds the window even though offset is below 10,000.

Checking the addition must avoid integer overflow. Once `limit` is already bounded, this can be expressed equivalently as:

```text
offset <= MAX_RESULT_WINDOW - limit
```

With 1-based page numbering:

```text
offset = (page - 1) × pageSize
```

Validate page and page size first, and detect multiplication overflow. Do not downcast a large number to a smaller type before checking or turn negative numbers into 0 to let the request proceed.

Do not use `abs` to fix a negative offset. Do not turn a number parsing error into an unpaginated query. Out-of-contract values require a controlled error before creating database work.

## 5. Java illustration: a bounded pagination type

The snippet uses Java 16+ records. It checks the example's bounds on every `BoundedPage` construction and provides a conversion path from a 1-based page index contract.

```java
record BoundedPage(long offset, int limit) {
    private static final int MAX_LIMIT = 100;
    private static final long MAX_RESULT_WINDOW = 10_000;

    BoundedPage {
        require(limit >= 1 && limit <= MAX_LIMIT, "INVALID_PAGE_SIZE");
        require(offset >= 0, "NEGATIVE_OFFSET");
        require(offset <= MAX_RESULT_WINDOW - limit,
                "RESULT_WINDOW_EXCEEDED");
    }

    static BoundedPage fromPage(long pageNumber, int pageSize) {
        require(pageNumber >= 1, "INVALID_PAGE_NUMBER");
        require(pageSize >= 1 && pageSize <= MAX_LIMIT,
                "INVALID_PAGE_SIZE");

        final long offset;
        try {
            offset = Math.multiplyExact(
                    Math.subtractExact(pageNumber, 1), pageSize);
        } catch (ArithmeticException overflow) {
            throw new IllegalArgumentException("PAGE_RANGE_OVERFLOW", overflow);
        }
        return new BoundedPage(offset, pageSize);
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new IllegalArgumentException(code);
        }
    }
}
```

The HTTP parser must still validate number format, string length, duplicate parameters, and input sources. A number beyond representable range must be rejected before constructing the type, not truncated or cast into another value.

The example only bounds position and item count. It does not check tenant, object permissions, sort cost, or cross-request quotas. The repository must receive both the authoritative context and the validated pagination, never re-reading raw offset from another source.

Production limits should be configured or modeled for the real workload. If multiple tiers exist, values must come from server policy, not from caller-declared flags.

## 6. Permissions and tenant must define the result set before pagination

Queries must paginate over permitted data, not load globally and filter afterward in the application.

```sql
SELECT id, created_at, amount, currency
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND department_id IN (:authorized_department_ids)
  AND state = :requested_state
ORDER BY created_at DESC, id DESC
LIMIT :validated_limit OFFSET :validated_offset;
```

The department list must be bound and handled appropriately. An empty permission set must not mean dropping the department condition and returning all data in the tenant.

With OR filters, keep tenant and permissions outside the caller-proposed condition group:

```sql
WHERE tenant_id = :authorized_tenant_id
  AND department_id IN (:authorized_department_ids)
  AND (state = 'PENDING_APPROVAL' OR priority = 'HIGH')
```

Offset does not grant read permission on its own. However, if the backend only protects items appearing on the first screen or trusts IDs presented by the UI, callers can use other positions to reach data that normal flows do not display. Permissions must hold across all pages.

Fields used for sorting or filtering also need appropriate policies. Letting callers control position or ordering by a secret attribute can create an inference channel even when the attribute does not appear in JSON.

## 7. Count, joins, and auxiliary data also carry cost and scope

A query returning 20 items may accompany `COUNT(*)`, group totals, and multiple relationship loads. Bounding only the main query is not enough.

Verify that:

- Count and statistics use the same tenant, permissions, and filters.
- No subquery or union branch drops scope.
- Relationships are loaded with the same tenant and exact parent object.
- Child item counts and response sizes do not expand beyond expected ceilings.
- An expensive count is not executed on every page flip when the contract does not need it.

A join can multiply rows for a single request. If `LIMIT` applies to joined rows while the API reports it as the number of requests, results can duplicate, omit items, or incur cost out of line with page size.

Query design must clarify the pagination unit: requests, line items, or result groups. You can select the permitted ID set first and then load bounded relationships, while ensuring subsequent queries keep proper scope and relations.

If omitting totals or using estimates, the contract must state so clearly. An estimate must also never include out-of-permission data just because it is not strictly exact.

## 8. Stable ordering and data changing between pages

Offset depends on the order of the result set. Without deterministic ordering, the same offset may not represent the same records across two calls.

Even with `ORDER BY created_at`, multiple records can share the same timestamp. Adding a stable tie-breaker key such as ID within the result set makes ordering clearer:

```sql
ORDER BY created_at DESC, id DESC
```

However, inserts, deletes, or updates to sort fields between two requests can still shift record positions. Callers can see duplicates or skip an item even without changing parameters.

A maximum creation timestamp watermark can exclude new records added after that point, but does not automatically freeze all modifications or deletions. If an exact snapshot is needed for a report, an appropriate snapshot mechanism or job must be designed.

Do not hold a transaction open while the user reads and flips pages for an indeterminate time just to try preserving positions. Long-lived consistency requirements need their own model and bounds.

In particular, page position is not evidence of the content a user agreed to approve or execute. Bulk actions are addressed separately in a later section.

## 9. Cursors or keyset pagination can reduce the need for deep skipping

When the primary need is advancing sequentially in a stable order, queries can rely on the last seen key instead of large offsets.

Descending order example:

```sql
SELECT id, created_at, amount, currency
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND department_id IN (:authorized_department_ids)
  AND state = :requested_state
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :validated_limit;
```

Matching predicates with an index can avoid skipping through large numbers of prior results. It does not make every query cheap on its own: filters, permissions, joins, and data distribution still affect the execution plan.

Cursors need clear semantics for sort, filters, and scope. If carrying metadata whose integrity the server must protect, use a server-stored reference or evidence verified via an appropriate mechanism. Base64 alone does not protect content.

Do not use tenant A's cursor for tenant B or skip permission checks because a cursor has a valid signature. If an anchor must be loaded, do not do a global lookup and use it as grounds to open scope.

Cursors also do not prevent bulk scraping or quota abuse. Callers can still request many consecutive pages; usage limits and data permissions still need to exist.

## 10. Cumulative limits must not reset per offset

A caller can use many requests with individually valid `offset` and `limit` values to generate large amounts of work. Simple request-count rate limits may fail to reflect the difference between a light first page and an expensive deep page.

You can combine:

- Rate limits per actor, tenant, and query type.
- Caps on in-flight or queued requests.
- Processing budgets based on server-validated factors.
- Policy limits on data read or exported if the business requires it.
- Controls on repeated scanning patterns or continuously shifting filters to amplify work.

A cost model may account for depth, page size, sort, and filters, but it must be measured and calibrated. Do not treat a linear formula in offset as a universal law across all databases.

Actor- or tenant-level limits need to take effect across sessions, devices, and instances if that is the policy scope. Do not let a new `deviceId` or idempotency key reset the query budget.

Separate permission to read a single record from dataset extraction policy if the product needs that distinction. Bounding only page size or the UI does not create a reliable data-export limit.

## 11. Timeouts and capacity protection across layers

Offset bounds are one layer of defense, not proof that every accepted query is cheap.

```mermaid
flowchart TD
    A["Parser and parameter bounds"] --> B["Actor, tenant, and query permissions"]
    B --> C["Page size and result window"]
    C --> D["Admission, quota, and concurrency limits"]
    D --> E["Scoped query with appropriate sort and index"]
    E --> F["Deadlines and control at execution source"]
    F --> G["Response and actual cost observability"]
```

Layers to consider include connection counts, wait times, concurrency levels, DB work limits, and appropriate dependency timeouts.

An HTTP request timeout does not automatically prove the underlying DB query has stopped running. Understand the actual timeout or cancellation mechanism of the driver, pool, and database in use, and test it in the corresponding environment.

If a query is rejected due to limits or overload, do not let the client jump to another offset and retry endlessly. Responses need enough information to distinguish out-of-contract input from transient errors.

Parameterizing offset and limit does not prevent cost abuse on its own, though it remains necessary to avoid mixing raw input into SQL. Sorts should be mapped from a set of allowed choices to controlled query structures.

## 12. Caches and parsers must share the same interpretation

A request may contain two offsets or both an offset and a cursor. If the validation layer reads the first value while the repository uses the last, the checked ceiling no longer protects the actual query.

Specify:

- How many times each scalar parameter may appear.
- Whether offset or cursor is used on a request; if combinations are unsupported, reject them.
- The meaning of absent fields, empty values, negative signs, and number parsing errors.
- Legacy aliases if any, and how they normalize to one canonical command.
- Every layer consuming the exact same validated pagination object.

Cache keys must reflect tenant, permission scope, and result-affecting inputs such as filters, sort, offset or cursor, page size, and appropriate projection.

A cached response must never bypass permission checks. At the same time, do not treat caching as the sole defense for deep offsets: callers can generate many uncached combinations, or a single cache fill can still be too expensive.

If caching counts, preserve scope and metadata staleness semantics. Returning a system-wide count alongside a tenant-filtered list remains a leak.

## 13. Do not use page position as the target of a business decision

A dangerous design:

```http
POST /expense-requests/approve-page
Content-Type: application/json

{
  "offset": 100,
  "limit": 20,
  "status": "PENDING_APPROVAL"
}
```

The user may have viewed 20 requests earlier, but by the time the POST is processed, inserts or updates make page 100 contain different requests. The client can also alter the offset to target a set never viewed.

The server must receive an intent bound to specific objects and content, such as:

```text
list of request IDs
expected version of each item
snapshot of content intended for approval
or an authoritative selection snapshot with clear scope and expiration
```

Afterward, still verify permissions, tenant, no self-approval, status, and batch limits on each item. A selection snapshot does not automatically replace guards needed at the enforcement boundary.

Idempotency must also bind to real intent. The same `offset=100` at two different times does not necessarily refer to the same set of objects; do not use an offset–limit pair as a unique identifier to infer that the user is retrying an old decision.

## 14. Deep access and data export need separate bounded paths

Some legitimate needs require large amounts of data: reconciliation, auditing, or reporting. Do not solve this with a `limit=all` value or an unbounded exception on an interactive list endpoint.

An export job can be designed with:

- Appropriate permissions to create and download reports.
- Clear tenant scope, filters, and dataset.
- Snapshot or consistency contract matching the need.
- Maximum item count, byte size, duration, and concurrency.
- Durable state and output, resumable or cancellable per policy.
- Protection of sensitive data in files and access expiration.

Splitting an export into multiple chunks only bounds each processing slice. Total job size and usage quotas still need ceilings so a caller cannot enqueue unbounded work with one small request.

Offset can still fit small sets, page-jumping needs, and controlled costs. Deciding between offset, keyset, or export should be based on contract and workload, rather than assuming one style is always safe for every case.

When changing limits on an existing API, clearly communicate how clients can narrow queries or use permitted alternatives. Do not silently truncate data and leave clients thinking they received the full result.

## 15. Error contracts and result window boundaries

An out-of-window error can look like:

```json
{
  "code": "RESULT_WINDOW_EXCEEDED",
  "maxResultWindow": 10000,
  "maxPageSize": 100
}
```

The endpoint's public limits can help clients adjust. There is no need to run a query or look up out-of-scope resources to produce this response.

Distinguish between:

- Offset with no data within the valid range.
- Offset outside the API's allowed window.
- Query throttled by quota or load.
- Query with unsupported filters or sort.
- Invalid permission or scope.

Do not return an empty array as if no data remains when the request was actually blocked by the result window. Clients need to know this is an access mechanism limit, not proof that the entire result set has been traversed.

If using `limit + 1` to compute whether a next page exists, include that extra read in processing ceilings and clearly define behavior at the end of the window. Do not let metadata promise a page the API will reject, or assert data has completely ended when only the offset-accessible portion is exhausted.

Transient errors and input errors must differ enough that clients do not retry an invalid offset infinitely. Specific HTTP status codes and error schemas must align with the system's API contract.

## 16. Arithmetic and input test matrix

With the example policy of max page size 100 and window 10,000:

| Input | Expectation |
| --- | --- |
| `offset=0, limit=1` | Valid if other query conditions are valid |
| `offset=9900, limit=100` | Exact window boundary |
| `offset=9901, limit=100` | Blocked because slice end exceeds window |
| `offset=9999, limit=1` | Valid at the last permitted position |
| `offset=10000, limit=1` | Outside window |
| Negative offset | Rejected, never converted to 0 or global query |
| Limit 0, negative, or over 100 | Rejected per contract |
| Page 100, size 100 with 1-based numbering | Offset 9,900, within window |
| Page 101, size 100 | Outside window |
| Very large page overflowing multiplication | Controlled error, does not wrap into small offset |
| Out-of-range numeric string, empty, or malformed | Does not run query with dangerous fallback values |
| Two offsets or both cursor and offset against contract | No divergence in interpretation between validation and query |

Verify the repository is not invoked for requests rejected at the input boundary where appropriate. Also include valid query control cases so route or fixture failures are not mistaken for proper protection.

Expected results must be derived from an independent contract, not by calling the production function itself to generate expected outputs and comparing against itself.

## 17. Testing scope, cost, data mutations, and auditing

Integration cases should cover:

| Scenario | What to verify |
| --- | --- |
| User A changes offset to reach positions with B's data if query lacked scope | Every page still contains only permitted data |
| List scoped by tenant but count is wrong | Metadata contains no out-of-permission figures |
| Complex OR filters, joins, or subqueries | Scope is not dropped in any branch |
| Insert or delete between two pages | Behavior matches contract; dynamic page is not used to decide for the user |
| One parent with many children | Response and cost ceilings do not fan out uncontrolled |
| Repeated deep offsets within bounds across multiple sessions | Quotas and concurrency limits hold at the configured level |
| Cache holds response from another tenant or permission set | Does not return wrong data or bypass authorization |
| HTTP timeout while DB is processing | Actual work-limiting mechanism is verified |
| Cursor with altered scope, filter, or sort | Not used outside contract and does not drop current permissions |
| Approve command receives ID set after user viewed page | Only processes confirmed objects, versions, and snapshots |

Evaluate queries with representative data and appropriate observability tools: execution plans, rows processed where measurable, latency, memory, sub-calls, and wait times. Do not infer plans from the offset number or a single run on a tiny table.

Audit logs and metrics should include verified actor, tenant, query type, offset, limit, relevant sort or filter group, limit outcome, and correlation ID. Avoid logging tokens or full predicates containing private data.

For read endpoints, expect no business mutations merely because a caller changed page position. If mandatory side work such as access logging exists, distinguish it from approval decisions, resource reservations, or operation creation.

Concurrency tests require controlled execution schedules and appropriate storage environments. A unit test on numeric bounds does not prove the actual query has the right scope, index, or timeout.

## 18. How to protect an offset-based endpoint

1. Define the permitted result set and the true pagination unit.
2. Explicitly bound page size, result window, and numeric formats.
3. Detect overflow before casting or building queries; never use fallbacks that drop pagination.
4. Apply tenant, object permissions, and allowed filters and sorts inside the dataset being paginated.
5. Control counts, joins, child data, and accompanying metadata.
6. Use deterministic ordering and document the impact of data changing between requests.
7. Combine cumulative quotas, concurrency limits, and actual work limits at the processing source.
8. Choose cursors or separate export jobs when needs exceed the interactive offset contract.
9. Separate data pages from approval or bulk-processing intent, and test both cost and side effects.

Safe offsets must be bounded within the exact right dataset and processing budget. A client-sent position cannot replace access permissions, proof of viewed content, or the resource controls the business requires.
