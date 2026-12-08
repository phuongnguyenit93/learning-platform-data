# Page size limits: bounding page size on the server side

## 1. Page size is a resource limit, not a UI hint

A UI only lets users select 10, 25, or 50 rows. The backend receives `pageSize` and passes it straight to the repository. A caller sends a huge value, or a sentinel value that the query layer interprets as unbounded, causing the application to read and serialize an unexpected volume of data.

In multi-tenant systems, such a query can slow down other users. If scope conditions are wrong, it also amplifies the rate of exfiltrating unauthorized data.

**Page size limits** are the bounds the server enforces on the number of root objects returned in a single page, along with input interpretation rules and associated processing budgets.

Limits must hold when calling the API directly, reusing old cursors, switching accounts, going through caches, or bypassing the UI completely.

In business logic protection, page size helps limit part of the impact of each request. It does not replace authorization, tenant isolation, rate limiting, or sensitive data query rules.

## 2. What does limiting item count protect?

| Issue | Does page size help? | What is still needed separately |
| --- | --- | --- |
| Reading/serializing too many objects in one page | Yes, if the limit is pushed down to the actual read path | Byte limits, nested relations, and memory bounds |
| Querying wrong tenant or owner | Only reduces volume per call, does not fix permission bugs | Proper scope and authorization |
| Calling many pages or concurrent requests | Does not prevent on its own | Quotas, rate limits, and appropriate concurrency control |
| Expensive sort, search, or count | Does not guarantee low cost | Query plans, indexes, time/cost budgets |
| Single item with huge payload | Not enough | Lean projections, response and auxiliary resource budgets |
| Client tries modifying limit/cursor | Yes if every path enforces current policy | Parser, contract, and context checks |

### 2.1. A small page does not make data permitted to view

An API returning 1 record of another tenant still violates isolation. Do not use `maxPageSize = 1` as a substitute for a missing permission predicate.

Conversely, a user permitted to view many records can still cause overload by reading them unconstrained. Read permissions and resource usage budgets must coexist.

### 2.2. LIMIT does not mean processing only that exact number of rows

The database may need to scan, join, or sort large amounts of data before producing a small page. A count query may scan a broad range even though the page contains only 25 items.

Do not promise cost is always proportional to page size without checking query plans, data, and actual filter policies.

## 3. Writing the min, default, max, and unit contract

### 3.1. An illustrative contract

Suppose a list endpoint chooses:

```text
Parameter name: pageSize
Location: query string, at most one occurrence
Representation: ASCII decimal digits, unsigned, no leading zeros
Minimum value: 1
Default when absent: 25
Maximum value: 100
Out of bounds or invalid representation: reject request
```

These are illustrative values for the lesson. Real limits must be based on data size, query cost, concurrency, and endpoint requirements, rather than merely copying a common number.

"100 items" here means 100 root objects. If child collections exist, there must be a separate budget for total expanded data.

### 3.2. Use default only when truly absent

Distinguish:

```http
GET /expense-requests
GET /expense-requests?pageSize=
GET /expense-requests?pageSize=0
GET /expense-requests?pageSize=-1
```

In the contract above, the first request uses the default. The remaining requests are invalid; do not silently turn them into an unlimited mode or mask parse errors with the default value.

Do not use numbers like `0`, `-1`, or the string `all` to bypass limits on a normal endpoint unless that is a distinct, authorized, and resource-managed capability.

### 3.3. Reject and clamp are two different choices

An API may reject a `pageSize` exceeding max, or clamp it down to max per contract. Both must be consistent; the lesson's sample chooses reject.

If clamping, the response should inform the client of the effective size, and cursors/next links must compute from the data actually returned. Do not let the client advance offset by 10,000 while the server only returned 100 without knowing it was capped.

Clamping is not an excuse to parse an infinite digit string or allow type overflow before applying the bound. Size and representation checks still need to precede conversion.

### 3.4. Max per actor or query type must come from the server

If different service tiers or projection types have different caps, the server resolves the cap from trusted policy/context. Do not accept `isAdmin`, `plan = enterprise`, or an arbitrary max in body/query to raise the limit.

Administrative permission to read data also does not by default mean unlimited resource consumption.

## 4. Parsers must block representations that invite divergent interpretation

### 4.1. Do not coerce permissively

Per the illustrative contract, the following values are unacceptable:

```text
0, -1, +10, 10.5, 1e3, NaN, Infinity
empty string, whitespace, numbers with leading zeros, digits outside the published set
overly long numeric strings or integer overflow
```

A general-purpose parser might understand several items in that list, but the endpoint does not need to support them just because a library can parse them.

Do not convert via floating-point and round/truncate fractional parts into page size. Do not let integer overflow turn a large value into a negative number or a special default.

### 4.2. Duplicate parameters must have one clear meaning

```http
GET /expense-requests?pageSize=10&pageSize=1000000
```

If middleware reads the first value while the repository uses the last, outer-layer validation does not protect the query.

The sample chooses rejecting duplicate parameters, even when both values are identical. If the framework supports aliases like `limit`, establish one clear canonical source and conflict handling. Do not let a secondary parameter bypass the main validator.

### 4.3. Decode and normalize uniformly

The HTTP adapter must preserve the distinction between absent and empty, as well as all occurrences of the parameter. Do not just take one value from a multi-map and forget other values exist.

Data decoded by the HTTP stack per contract should not be re-interpreted by a downstream layer using different rules. Validation and enforcement must apply to the exact same representation.

### 4.4. Validate before incurring expensive work

Length limits, parameter counts, and numeric formats can be checked early. For actor-specific caps, perform appropriate authentication/context resolution before selecting that cap.

Do not execute a large query and only afterward check that the client requested too much. An error response after already consuming resources fails the goal of bounding processing.

## 5. Java illustration for a validated page size value

Example for a fixed contract of min 1, default 25, max 100. Exceptions are application types.

```java
record PageSize(int value) {
    static final int DEFAULT = 25;
    static final int MAX = 100;

    public PageSize {
        if (value < 1 || value > MAX) {
            throw new InvalidPageSize("INVALID_PAGE_SIZE");
        }
    }

    static PageSize fromQueryValues(List<String> values) {
        if (values == null || values.isEmpty()) {
            return new PageSize(DEFAULT);
        }
        if (values.size() != 1) {
            throw new InvalidPageSize("DUPLICATE_PAGE_SIZE");
        }

        String raw = values.get(0);
        if (raw == null || raw.isEmpty() || raw.length() > 3
                || raw.charAt(0) == '0') {
            throw new InvalidPageSize("INVALID_PAGE_SIZE");
        }

        for (int i = 0; i < raw.length(); i++) {
            char digit = raw.charAt(i);
            if (digit < '0' || digit > '9') {
                throw new InvalidPageSize("INVALID_PAGE_SIZE");
            }
        }

        return new PageSize(Integer.parseInt(raw));
    }

    int fetchLimitWithLookahead() {
        return Math.addExact(value, 1);
    }
}
```

Key points to understand:

- The adapter must pass the complete list of values and not turn `pageSize=` into an "absent parameter".
- The 3-character limit specifically fits max 100 and the sample grammar. If changing cap/grammar, update consistently rather than copying constants independently.
- After length and digit checks, parsing never runs on a numeric string that can overflow `int`.
- The canonical constructor still checks the value domain, so internal code cannot do `new PageSize(-1)` to bypass the HTTP path.
- `fetchLimitWithLookahead` supports reading one extra row to determine whether there is a next page; the count returned to the client remains at most `value`.

A value object does not check read permissions or query cost by itself. It makes the quantity limit an explicit contract at the application/repository boundary.

## 6. Push limits down to the actual read path

### 6.1. Do not read everything and slice in memory

The following pattern does not protect resources at the data layer:

```text
repository.findAll(...)
→ load all entities and relationships
→ stream.limit(pageSize)
→ return small response
```

The client only sees a small page, yet the server may have spent massive DB I/O, memory, and intermediate serialization time.

The repository must receive the bounded value and apply the limit inside the corresponding query/read mechanism before materializing out-of-budget data.

### 6.2. Scope must precede page selection

If filtering owner/tenant after reading a global page, results may be incomplete, metadata may leak, and the server may have to scan many pages to find enough viewable items.

Prefer placing the read scope into the input dataset of pagination. If a policy cannot be pushed completely to the source, budget the number of candidates inspected and use proper continuation, never looping indefinitely to fill the page size.

Authorization must never be dropped to fill out a page.

### 6.3. Example owner-only query with keyset

This example assumes a policy allowing reads only for records belonging to the verified membership:

```sql
SELECT id, state, created_at, amount, currency
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND owner_membership_id = :verified_membership_id
  AND (
      :after_created_at IS NULL
      OR created_at < :after_created_at
      OR (created_at = :after_created_at AND id < :after_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :bounded_fetch_limit;
```

Specific syntax and execution plans must fit the database. Tenant/membership come from verified sources, the cursor is validated, and `bounded_fetch_limit` is not a raw client-sent number.

If sharing or department scope exists, the predicate must express that policy in full. Variable names containing `authorized` do not automatically create a permission check.

### 6.4. Bounded lookahead

You can fetch `pageSize + 1` rows within the permitted set to compute `hasNext`, then return at most page size. With the sample max of 100, the maximum root rows for lookahead is 101.

Do not conclude there is a next page merely because a row outside the permission scope exists. Do not compute `hasNext`, count, or totals from the global set and only filter items in the response.

## 7. Byte limits, nested relationships, and query counts

### 7.1. One item can be very large

100 records containing only ID/status differ from 100 records embedding attachments, history, and long text. Page size cannot bound bytes if individual items lack appropriate limits.

Use summary projections, references to download documents separately under permission checks, long-field limits, and response budgets. Do not return large BLOBs in every item just because the item count is already small.

### 7.2. Child collections expand data across multiple dimensions

If 100 parents each expand 100 children, total data far exceeds 100 root items. Bound child size, depth, and total node/byte count per contract.

An `include` or `expand` parameter also needs an allowlist and field permissions. Do not let clients select an arbitrary graph while keeping the same cap as a compact view.

### 7.3. Avoiding N+1 does not mean dropping bounds

Batch-fetching or joins can reduce query counts but can also increase intermediate row counts. Measure real behavior and maintain limits per root object along with relationship budgets.

Do not blindly assert that `LIMIT 100` on a join always yields exactly 100 parents or bounds all child data. Its meaning depends on the query and how results are assembled.

### 7.4. If a response hits the byte budget

Choose clear behavior: use a leaner view, return an appropriate error, or return a shorter page with an accurate continuation if the contract permits.

Never truncate JSON mid-stream. If stopping early, the cursor must advance according to items actually returned, not across all loaded candidates the client never saw.

If a single item cannot fit the budget, do not create an infinite empty-page loop with a non-advancing cursor. A contract-defined handling outcome is required.

## 8. Offset, count, and sort have separate budgets

### 8.1. Small pages can still have huge offsets

A request of size 10 with a gigantic page number can cause expensive scans/skips or overflow offset arithmetic if an insufficiently wide type is used.

Check page/offset ranges, use overflow-detecting arithmetic, and bound the pagination window appropriately. Do not let a negative number after overflow turn into unlimited behavior or skip conditions.

Keyset/cursor can suit deep reads, though efficiency still depends on indexes, sorts, and permission predicates. It does not guarantee a cheap query in all cases.

### 8.2. Total count is not bounded by page size

`includeTotal=true` may trigger a full-scope count. Decide whether to support it, what frequency/cost is allowed, and whether count is exact or estimated.

If estimated, state the semantics clearly. If computing count, apply the exact same permission scope before counting. Do not return the whole tenant's total when the caller is only allowed to view their own portion.

### 8.3. Sorts and filters affect cost

Allowlist supported sort fields and filters. A sort on a field poorly suited to data/indexes can be expensive even when returning only a few rows.

Do not inject client-sent field names or query expressions directly into queries. Map to server-supported options and validate bounds on ranges, searches, and nested conditions.

### 8.4. Time and connection budgets

Control query duration, concurrent requests, and read resource lifecycles per architecture. Slow or disconnected clients must not hold resources indefinitely.

Do not treat streaming as a way to bypass all caps. A large stream still consumes connections, bandwidth, CPU, and can prolong access to sensitive data.

## 9. Cursors, caches, and context-dependent limits

### 9.1. A cursor must not override the current cap

A cursor may contain a prior page size or read parameters. Even if signed, a cursor does not by itself grant permission to keep an old cap after current policy has lowered it.

Each request must apply the currently permitted bounds per contract. If the cursor binds size, a size change must be handled as a mismatch. If the cursor only binds position, changing size may be permitted while still enforcing the new min/max.

Choose one approach clearly; do not block the query param in the controller while letting `cursor.limit` pass straight to the repository.

### 9.2. A cursor is also not a credential

Verify tenant, subject/scope, filters, sort, and necessary cursor bindings per design. Still check read permissions for the next page.

Users who lose membership or object permissions must not use an old cursor to restore lost scope. A valid page size does not make an out-of-context cursor valid.

### 9.3. Next links use the server-accepted value

If clamping or returning a shorter page due to budget, the response must reflect the effective size and proper continuation. Do not assemble the next link from an unvalidated raw limit.

Next-page position must rely on returned items in deterministic order. Use a stable tie-breaker when needed to prevent loops or skips from ambiguous ordering.

### 9.4. Caches must not serve pages exceeding new context permissions or caps

Caches need scoping appropriate to tenant, actor/read permissions, filters, sort, cursor, and effective size per contract. An entry created under a larger cap must not be used to return more than the current cap to another user.

Verify cache conditions and permissions before returning data. Deleting one key or keeping a short TTL does not automatically guarantee instant revocation; freshness must match permission sources and policy.

## 10. Rate limits, exports, and error behavior

### 10.1. A hundred small pages can still be heavy load

Page size only limits individual requests. Apply quotas/rate limits, concurrency controls, or cost budgets per actor/tenant when the system requires them.

Do not rely solely on IP across all environments since many users can share a network and a single principal can use multiple addresses. Choose appropriate control dimensions and maintain fairness across tenants.

### 10.2. Exports are not `pageSize=all`

If bulk data export is needed, design a dedicated job with clear permissions, scope, quotas, chunks, and artifact expiration. Jobs must still protect data and resources.

Do not open a secret query flag to bypass caps for every request labeled admin. Operational tools or internal services also need specific authority and budgets.

### 10.3. Limit failures must not trigger unbounded fallbacks

If dynamic cap config or a required source fails, do not use `Integer.MAX_VALUE`, drop `LIMIT`, or switch to `findAll` to keep the request succeeding.

Use a policy-permitted fallback cap that remains well-founded, or return an appropriate service error. Missing authorization must never be compensated by simply picking a small page size.

### 10.4. Error responses and observability

Invalid representations or out-of-bounds values in the sample can return `400` with a stable code. Never return stack traces or internal query plan details.

Track requested/effective size within valid bounds, rejection reasons, query cost, response bytes, and verified tenant/actor as needed. Bound logged value lengths; never store giant numeric strings or sensitive payloads verbatim.

Hit rates or blocked request counts do not by themselves prove the system is protected. Understand the cost and impact of valid queries running at the maximum cap.

## 11. Testing page size limits

| Scenario | Expectation per sample contract |
| --- | --- |
| Missing parameter | Uses 25, not unlimited |
| Values 1 and 100 | Accepted; up to corresponding number of root items |
| Value 101 or above max | Rejected before unnecessary expensive business queries |
| Empty, 0, negative, signed, or whitespace | Does not turn into default/unlimited |
| Fractional, scientific notation, non-finite, or non-grammar digits | Not permissively coerced |
| Overly long numeric string or out of type range | No overflow, no unbounded parsing cost |
| Duplicate pageSize parameter, even identical values | Handled per duplicate contract, no unintended first/last-wins |
| Aliases or secondary limit sources | Does not bypass canonical cap |
| Direct PageSize instantiation outside HTTP | Constructor still rejects invalid values |
| Repository called at max | Enforces actual limit; lookahead strictly within defined budget |
| Permission filtering and count/hasNext | Does not leak out-of-scope range or drop filters to fill page |
| Huge single item or child collection | Byte/depth/child budgets preserved |
| Small size but expensive offset/sort/count | Additional limits enforced per design |
| Cursor containing old limit higher than current cap | Does not override new cap or permitted policy |
| Cache populated under different actor/cap | Does not return wrong scope or exceed effective size |
| Many parallel requests at max | Enforces quotas/concurrency and verified resource levels |
| Configuration/data source error | Does not fall back to full query |
| Valid page under cap | Returns data and continuation properly, without over-blocking |

### 11.1. Check read volume as well as returned volume

Do not assert only `items.size() <= 100`. Verify the query/repository does not load everything and slice, and does not materialize an out-of-budget data graph.

Valid lookahead may read one extra row. Tests must match the actual design rather than treating max returned items to the client as an absolute ceiling on every intermediate row without considering meaning.

### 11.2. Test real HTTP boundaries

Send duplicate, empty, and varied representations through the actual HTTP stack. Unit testing a method taking `int` does not prove the parser didn't pick the wrong value or preserved the absent/empty distinction.

For scope, fixtures need multiple owners/tenants to detect pagination or counts running before filtering. For cursor/cache, try switching accounts or policies between pages.

### 11.3. Evaluate cost with representative data

Test queries at the maximum cap with realistic data, relationships, and concurrency. Inspect plans/indexes and cost sources like count, sort, expand, and serialization.

Do not treat a fast run on a small table as proof a cap is always safe. Choose bounds from measured budgets and keep monitoring as data or views evolve.

## 12. Design self-review

Before publishing a paginated endpoint, answer:

1. Are min, default, max, unit, and reject/clamp behavior explicit?
2. How are absent, empty, negative, oversized, overflow, and duplicate parameters handled?
3. Can secondary sources like cursors, aliases, or admin flags bypass the validator?
4. Is the limit applied before materialization rather than just slicing the response in memory?
5. Does permission scope precede pagination, count, and hasNext?
6. Do bytes, child collections, depth, and query count have appropriate budgets?
7. Can offset, sort, search, or total count make small requests expensive?
8. Do cursors/caches re-apply appropriate caps and permissions in every context?
9. Do repeated requests, parallel requests, or exports have dedicated resource guardrails?
10. Do tests prove both actual read volume and what data the caller is permitted to receive?

A page size limit is only valuable when the server enforces it consistently from parser to query and response. It must work alongside permission scopes, data budgets, and cost controls so a valid page never becomes an unauthorized read path or an unexpected resource drain.
