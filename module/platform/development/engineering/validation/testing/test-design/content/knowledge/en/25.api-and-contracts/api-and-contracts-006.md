# Pagination, Sorting, Filtering, and Result Stability

APIs returning lists typically need to support pagination, sorting, and filtering so clients can query large datasets in a controlled way. These three capabilities are tightly coupled: filtering determines the subset of records to view, sorting determines their order, and pagination selects a slice of the sorted set. If the contract fails to specify ordering, total calculation, page limits, or behavior when data mutates, clients may miss records, receive duplicate records, or display inconsistent results.

Test design for list APIs therefore goes beyond checking whether one request returns HTTP success. It must verify relationships across pages, record ordering, filter impact, pagination metadata, and result repeatability. These checks must be grounded in the API contract and business rules, with clear inputs, expected results, and traceability.

Within **VALIDATION_TESTING_TEST_DESIGN**, this article presents how to design tests for pagination, sorting, filtering, and result stability, covering offset pagination, cursor/keyset pagination, deterministic sorting, filter combinations, boundary data, data mutations between queries, and error cases.

## 1. Processing Model of a List API

A list API can generally be understood in this logical order:

1. Determine the scope of data the caller is authorized to view.
2. Apply filter conditions.
3. Sort the result set in a deterministic order.
4. Select the page or slice of data to return.
5. Generate metadata such as total count, next cursor, or page links.

This processing order is critical. If pagination runs before filtering, a page might return fewer records even when later pages still hold matching records; total record counts can also be wrong. If total count is computed before applying access permissions or filters, the API may disclose information outside the permitted scope.

~~~text
Request
  -> Validate query parameters
  -> Apply authorization / tenant scope
  -> Apply filters
  -> Apply deterministic sorting
  -> Apply pagination
  -> Build response and pagination metadata
~~~

For each step, define input conditions and expected results. Tests should inspect not just the `data` list, but also `total`, page metadata, cursors, links, and contract-dependent fields.

## 2. Finalize the Query Contract Before Writing Tests

Different APIs use different parameter names and conventions. For instance, one API uses 1-based `page`, another uses 0-based `offset`; one defaults to sorting by `createdAt` descending, another requires clients to supply `sort`. Never guess conventions from parameter names.

The contract must define at least:

| Component | Questions that must be answered |
|---|---|
| Page / offset | Is `page` 0-based or 1-based? Is `offset` counted in records or pages? |
| Page size / limit | What are the default value and maximum limit? Is size `0` allowed? |
| Cursor | Is the cursor opaque? Does it expire or bind to filter/sort context? |
| Default sort | If client omits `sort`, what is the default order? |
| Sort fields | Which fields are allowed for sorting? Are multiple fields supported? |
| Sort direction | How are `asc`/`desc` written? What is the default? |
| Tie-breaker | When two records share the same sort value, which field determines final order? |
| Filter syntax | Does it use equality, range, prefix, list, or which operators? |
| Filter combination | Do multiple filters combine with AND or OR? Are condition groups supported? |
| Null handling | Do `null` values sort first or last? How is filtering for null expressed? |
| Count semantics | Is `total` the post-filter record count or total across the whole resource? |
| Consistency | Must pages reflect the same data snapshot? |
| Error behavior | What status and error schema do invalid parameters return? |

If the contract leaves a correctness-critical detail undefined, record the gap for clarification. Tests should not invent expected results for unconfirmed rules.

## 3. Offset Pagination

Offset pagination selects records using a starting position and count to fetch. For example, with page size 20, the first page takes offset 0, and the next takes offset 20.

~~~http
GET /orders?offset=20&limit=20
~~~

Some APIs use `page` and `size`:

~~~http
GET /orders?page=2&size=20
~~~

Confirm whether `page` starts at 0 or 1 and how `page` maps to `offset`. With 1-based `page`, offset is typically `(page - 1) * size`; with 0-based `page`, offset is typically `page * size`.

### 3.1. Basic Cases to Test

- First page.
- Middle page with full element count.
- Last page with fewer elements than page size.
- Last page with exact page size elements.
- Empty result set.
- Offset equal to 0.
- Offset right at the end of the dataset.
- Offset exceeding existing record count.
- Limit at default value and at maximum limit.

### 3.2. Example Checking a 45-Record Dataset

With `limit` equal to 20 and stably sorted data:

| Request | Offset | Expected element count |
|---|---:|---:|
| Page 1 | 0 | 20 |
| Page 2 | 20 | 20 |
| Page 3 | 40 | 5 |
| Page 4 | 60 | 0 |

If the API returns a total count, `total` must equal 45 across all four responses assuming unchanged data and post-filter count semantics. Page 4 may still return valid page metadata even with an empty `data` list.

### 3.3. Invalid Page and Limit Values

Check negative `page`, negative `limit`, `limit=0`, oversized `page`, `limit` exceeding max, and non-numeric values. The contract may specify rejecting, falling back to default, or clamping to the limit. Tests must verify the exact policy.

Do not silently assume an over-max limit is automatically clamped to max. If the API returns 400, expected results must check status, error code, and no unexpected data query. If the API clamps, verify metadata reflects the actual applied limit.

## 4. Cursor and Keyset Pagination

Cursor pagination returns a token representing the continuation point in the sorted set. Clients use the cursor to fetch the next page rather than computing offsets.

~~~http
GET /orders?limit=20
~~~

Illustrative response:

~~~json
{
  "data": [
    { "id": "O-104", "createdAt": "2026-12-01T10:00:00Z" },
    { "id": "O-103", "createdAt": "2026-12-01T09:58:00Z" }
  ],
  "pageInfo": {
    "nextCursor": "opaque-token",
    "hasNextPage": true
  }
}
~~~

Next request:

~~~http
GET /orders?limit=20&after=opaque-token
~~~

In keyset pagination, the cursor is typically built from sort field values plus a unique tie-breaker. For instance, if sorting by `createdAt` descending then `id` descending, the next page query continues after the value pair of the previous page's last record.

### 4.1. Cursor Behaviors to Test

- Valid cursor returns the exact next slice without repeating the prior page's last record.
- Empty or absent cursor returns the first page per contract.
- Malformed, tampered, or invalidated cursor is handled properly.
- Whether a cursor used with a different filter or sort is rejected.
- Expired cursors are handled per policy.
- Last page returns `nextCursor: null` or `hasNextPage: false` per contract.
- Cursors leak no internal info or sensitive data.

Cursors should typically be treated as opaque to clients. Clients should not need to decode or craft tokens themselves. If cursors are signed or encrypted, tests must check tampered tokens cannot jump to arbitrary query positions.

### 4.2. Binding Cursors to Filters and Sorts

A cursor only has meaning within the query context that produced it. If a cursor was issued for sorting by `createdAt` and filtering `status=PAID`, reusing it with sorting by `total` or filtering `status=CANCELLED` can yield wrong results or skip data.

The contract must state whether the cursor encodes or references a fingerprint of the filter/sort context. Tests should try reusing an old cursor with:

- Different filter.
- Different sort field.
- Different sort direction.
- Different tenant or permission scope.
- Different API version or schema if cursor depends on it.

Expected results may be rejecting incompatible cursors or executing queries per documented rules. Never silently accept stale tokens if doing so corrupts ordering or data scope.

## 5. Deterministic Sorting and Stable Ordering

A paginated API requires deterministic ordering. If multiple records share the same primary sort value without a tie-breaker, the database may return them in varying order across queries. That can cause records to duplicate or vanish across page boundaries.

For example, sorting by `createdAt` descending when 5 orders share the same timestamp leaves the order among those 5 undefined without a secondary key.

### 5.1. Using a Unique Tie-Breaker

A deterministic ordering could be:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

`created_at` is the business sort key; `id` is the unique tie-breaker. Over the same dataset, ordering remains identical across repeated queries.

When designing tests:

- Create multiple records sharing the same primary sort value.
- Split them across a page boundary.
- Repeat the same query multiple times.
- Concatenate pages and verify no duplicate or missing IDs.
- Verify tie-breaker ordering matches the specified direction.

### 5.2. Null Ordering

If a sortable field can be `null`, the contract must specify whether `null` comes first or last. Null handling can vary across databases or sort configurations.

Test seeds should include:

- Records with `null` sort value.
- Record with minimum value.
- Record with maximum value.
- Multiple records sharing equal values.

Then check ascending and descending order per null policy. Do not deduce that switching `asc` to `desc` automatically flips `null` placement unless stated by the contract.

### 5.3. Data Types and Collation

String sorting can depend on collation, case sensitivity, diacritics, and locale. Numeric sorting must follow numeric value, not lexicographical order. Datetimes must compare by instant or defined timezone rules.

For example, strings `"2"`, `"10"`, `"100"` sorted lexicographically differ from numeric order. Tests must pick data that distinguishes both behaviors and verify according to the field's data type.

### 5.4. Multi-Field Sorting

If the API supports sorting by multiple fields, check:

- Precedence order of sort fields.
- Individual direction per field.
- Final tie-breaker.
- Repeated fields or invalid sort fields.
- Field names containing special characters or attempted disallowed expressions.

Allow sorting only by the API's published allowlist of fields. Never concatenate client-sent field names directly into SQL or query expressions without allowlist validation.

## 6. Filtering and Condition Combinations

Filters narrow the record set prior to pagination. Each filter requires defining comparison type, normalization, valid values, and how it combines with other filters.

Example:

~~~http
GET /orders?status=PAID&customerId=C-100
~~~

If the contract states multiple filters combine with AND, results must satisfy both `status=PAID` and `customerId=C-100`. If OR or condition grouping is supported, syntax and precedence must be explicitly documented.

### 6.1. Common Filter Types

| Type | Example | Points to verify |
|---|---|---|
| Equality | status=PAID | Exact enum or value match |
| Multi-value | status=PAID,SHIPPED | OR semantics within field or list syntax |
| Range | createdFrom, createdTo | Inclusive vs. exclusive bounds |
| Prefix | nameStartsWith=An | Case sensitivity, diacritics, and collation |
| Contains | descriptionContains=blue | Special-character escaping and performance |
| Boolean | active=true | Parsing true/false and invalid values |
| Null / exists | ownerIsNull=true | Distinguishing null, absent, and empty string |
| Nested field | address.city=Hanoi | Nested access rules and data permissions |

### 6.2. Combining Multiple Filters

With two conditions A and B, if the contract specifies AND, results must be the intersection; if OR, the union. Seed data so records satisfy only A, only B, both, and neither.

| Record | Satisfies A | Satisfies B | Expected under AND | Expected under OR |
|---|---|---|---|---|
| R1 | Yes | Yes | Included | Included |
| R2 | Yes | No | Excluded | Included |
| R3 | No | Yes | Excluded | Included |
| R4 | No | No | Excluded | Excluded |

This catches faulty condition-joining defects, such as the backend accidentally using OR instead of AND or vice versa.

### 6.3. Range Filters and Boundary Values

For date ranges or monetary amounts, check the operator at each endpoint. For example, `createdAt` from T1 to T2 may be closed `[T1, T2]`, half-open `[T1, T2)`, or follow another rule.

Create records:

- Immediately before T1.
- Exactly at T1.
- Immediately after T1.
- Immediately before T2.
- Exactly at T2.
- Immediately after T2.

Expected results must match the operator. For timestamps stored at millisecond or microsecond precision, construct data matching the persisted comparison precision.

### 6.4. Absent, Null, and Empty Filter Values

These three states can differ:

- Parameter omitted.
- Parameter sent without a value.
- Parameter sent with an empty string or encoded `null` value.

The contract must state whether the API ignores the filter, filters by `null`, or returns an error. Never assume they are equivalent.

### 6.5. Encoding and Special Characters

Test values containing spaces, commas, plus signs, percent signs, quotes, Unicode, and URL-encoded characters. Verify the client sends proper encoding and the server parses the exact intended value. If a filter supports comma-separated lists, clarify how a value containing a literal comma is represented or escaped.

## 7. Combining Filtering, Sorting, and Pagination

Defects often appear when features work in isolation yet fail together. For example, sorting works without pagination, pagination works without filters, yet combining all three breaks order or `total`.

Verify these relationships:

- Filters apply before computing `total` and slicing pages.
- Sorting applies before selecting the page slice.
- Pages share the same filter and sort context.
- Cursors or page tokens cannot be misused across different queries.
- `total` accurately reflects the post-filter, pre-pagination set if defined that way by contract.
- Sort/filter fields do not bypass access permission scopes.

For example, a dataset has 100 orders, of which 30 are PAID. Filtering by PAID with `limit=10` must return `total=30` and at most 10 records. Do not return `total=100` if `total` is defined as the post-filter count.

### 7.1. Aggregate Verification Across Pages

On a static dataset:

1. Fetch all pages using the same filter and sort.
2. Concatenate returned IDs in order.
3. Verify total collected IDs equals `total` when traversing the entire set.
4. Verify no duplicate IDs.
5. Verify no missing IDs belonging to the filtered set.
6. Verify global sort order holds across page boundaries, not only within each page.

If the API uses cursors, iterate until `hasNextPage=false` or empty `nextCursor` per contract. Place a loop guard in tests to detect infinite cursor loops.

## 8. Stability When Data Changes Between Pages

Deterministic ordering does not guarantee stable pages if data mutates between requests. Offset pagination is especially sensitive to inserts and deletes ahead of the current offset.

For example, a client fetches page 1 containing A, B, C with `limit=3`. Before fetching page 2, a new record X is inserted at the top of the list. If the client proceeds with `offset=3`, page 2 may return C, D, E; record C is duplicated.

If a record is deleted before the offset, the client may skip a record that previously belonged on page 2. This is not necessarily a bug if the contract specifies live state per page; however, it must be clearly defined and tested.

### 8.1. Consistency Models

| Model | Meaning | Expectation when data changes |
|---|---|---|
| Live / best effort | Each request reads current state | Duplicates or skips can occur across offset pages; contract must document |
| Snapshot pagination | Pages reflect a shared snapshot | No duplicates/skips from post-snapshot inserts/deletes within snapshot TTL |
| Keyset pagination | Continues based on last record's sort key | Less shift from inserts ahead of cursor, though sort-key updates still affect results |
| Versioned cursor | Cursor carries snapshot/version or watermark | Continues against a defined data version if supported by system |

No single model fits every API automatically. Choose based on business requirements, snapshot storage cost, update frequency, and tolerance for shifting results.

### 8.2. Testing Inserts, Deletes, and Updates

Design scenarios:

- Insert a new record ahead of the current offset.
- Insert a new record behind the current offset.
- Delete a record on an earlier page.
- Delete a record on an unread page.
- Update a sort field causing a record to shift position.
- Update a filter field causing a record to enter or leave the result set.

For snapshot pagination, expected results must preserve the old snapshot per contract. For live pagination, expected results must reflect current policy; do not enforce snapshot invariants if the API does not guarantee them.

### 8.3. Cursor/Keyset Under Data Mutation

Keyset pagination avoids many shifts from inserts/deletes ahead of the cursor, yet still requires testing mutable sort keys. If `createdAt` is immutable with `id` as tie-breaker, inserting new records with newer `createdAt` might not affect traversed pages; if sorting by `updatedAt`, records can jump across the cursor.

Tests must use the API's actual sort fields and verify policy when records update their sort keys. Never assume cursor pagination automatically guarantees a consistent snapshot.

## 9. Access Permissions and Data Scope

Client-supplied filters never replace access scopes. The API must enforce tenant, owner, organization, or access scope from the authenticated identity before returning data.

Critical tests:

- User A cannot view tenant B's records by changing filters.
- `total` count does not leak out-of-scope record counts.
- Cursors from another user or tenant cannot be used to read data.
- Sorting/filtering on sensitive fields is allowed only when permitted by contract and authorization.
- Nested filters do not bypass permission conditions.
- Exports or large list endpoints enforce the exact same scope as regular endpoints.

If the API encounters sorting on an unauthorized field, return an error per contract or ignore per published policy. Never allow arbitrary field names to trigger unauthorized data queries or injection.

## 10. Sample Test Cases for Pagination, Sorting, and Filtering

The examples below assume an order listing API with 1-based `page`, default `size=20`, max `100`; default sort `createdAt` descending then `id` descending; `status` and `customerId` filters combined with AND; `total` equal to post-filter, pre-pagination record count. Replace these assumptions with your system's real contract.

| Test ID | Input / condition | Expected result |
|---|---|---|
| API-LIST-001 | Omit page/size | Use contract defaults; metadata reflects applied values |
| API-LIST-002 | page=1, size=20, 45 records | Return first 20 records |
| API-LIST-003 | page=3, size=20, 45 records | Return final 5 records |
| API-LIST-004 | page=4, size=20, 45 records | Empty `data`, valid metadata, `total=45` |
| API-LIST-005 | page=0 | Validation error assuming 1-based page contract |
| API-LIST-006 | size=101 | Validation error for exceeding assumed max size=100 |
| API-SORT-001 | sort=createdAt, direction=desc | Descending chronological order |
| API-SORT-002 | Multiple records with identical createdAt | `id` tie-breaker enforces deterministic order |
| API-SORT-003 | Sort field not on allowlist | Validation error per contract |
| API-SORT-004 | Sort field contains null | Null placed accurately per contract |
| API-FILTER-001 | status=PAID | Every record has status PAID |
| API-FILTER-002 | status=PAID and customerId=C-100 | Every record satisfies both conditions |
| API-FILTER-003 | createdFrom at exact boundary timestamp | Included/excluded accurately per range rule |
| API-FILTER-004 | Filter matching nothing | Empty `data`, `total=0` |
| API-COMBO-001 | Filter + sort + pagination | Ordering and `total` accurate on filtered set |
| API-COMBO-002 | Traverse all pages on static dataset | No duplicates, no gaps, globally sorted |
| API-CURSOR-001 | Use `nextCursor` from previous page | Continues cleanly after last record, no overlap |
| API-CURSOR-002 | Reuse cursor with different filter | Reject incompatible cursor because cursor binds to filter/sort context |
| API-CURSOR-003 | Malformed or tampered cursor | Controlled error, no arbitrary data access |
| API-CONS-001 | Insert before offset between two requests | Behavior matches published consistency model |
| API-CONS-002 | Update sort key of unread record | Record appears or disappears per defined policy |
| API-AUTH-001 | Change filter to request another tenant | Returns no out-of-scope data; `total` leaks nothing |

Every test needs fixtures with stable IDs and concrete expected results. If time-dependent, use fixed clocks or timestamps. If testing consistency under mutating data, document operation order and pre/post state per request.

## 11. Creating Discriminating Test Data

Test datasets should be designed to expose bugs in sorting, filtering, and pagination. If every record has a distinct sort value and every filter matches only one record, tests will miss tie-breakers or condition-combining bugs.

Seed data containing:

- Multiple records sharing the primary sort value.
- `null` values if permitted by field.
- Records sitting on both sides of filter boundaries.
- Records satisfying A, B, both, and neither.
- Record counts below, equal to, and above page size.
- Data spanning multiple pages with tied sort keys straddling page boundaries.
- Records belonging to multiple tenants/owners to verify permission scope.
- String, numeric, and datetime sort fields with values exposing ordering bugs.

Avoid overly simplistic datasets such as three records with distinct timestamps. Datasets should be rich enough to expose defects yet small enough to verify visually.

## 12. Checking Metadata and Response Contracts

Beyond the `data` list, inspect metadata fields:

| Field | What to verify |
|---|---|
| total / totalCount | Accurately counts post-filter, in-scope records |
| page / size | Reflects requested or clamped values |
| offset / limit | Units not confused and within limits |
| hasNextPage | Matches remaining data per consistency model |
| nextCursor / previousCursor | Valid when pages remain; no bogus cursor on final page |
| links | Next URL preserves required filters and sorting |
| sort metadata | Reflects actual order or default convention |
| appliedFilters | If returned, reflects normalized active filters |

If the API returns `totalPages`, verify ceiling division and the `total=0` case. If `size=0` is permitted, clarify `totalPages` and `hasNextPage`; ideally define behavior explicitly so clients need not guess.

## 13. Checking Errors and Safety of Query Parameters

Query parameters are client-controlled input. Beyond business validation, test:

- Wrong data types, blank values, and repeated parameters.
- Disallowed sort or filter fields.
- Out-of-enum directions.
- Malformed range syntax or `from > to`.
- Lists containing empty or duplicate elements.
- Invalid URL encoding.
- Oversized strings or filter counts exceeding limits.
- Malformed cursors or cursors belonging to another user/tenant.
- Field names containing query syntax or injection payloads.

The API must reject or handle them per contract without exposing internal queries, stack traces, out-of-scope data, or sensitive cursor internals. Tests can assert stable error codes and schemas rather than brittle detailed technical messages.

## 14. Performance and Operational Limits

Pagination is partly designed to bound response size and query cost. Functional tests should verify page size limits and behavior with large parameters. Dedicated performance tests can measure:

- Query latency on early pages vs. deep pages.
- High-offset cost compared to keyset pagination.
- Whether indexes support common filters and sorts.
- Whether `COUNT` queries incur significant cost.
- Response payload size and serialization duration.
- Impact of many filters or multi-field sorts.

Do not turn arbitrary latency thresholds into functional test assertions. If SLAs exist, specify environment, load, percentiles, dataset size, and measurement criteria. For large page sizes, functional tests verify the API stays within published limits and returns no unauthorized data.

## 15. Test Design and Execution Process

1. **Read the API contract:** lock down page/offset/cursor, sort, filter, total, and consistency conventions.
2. **Build purposeful datasets:** prepare ties, nulls, boundaries, filter combinations, multiple pages, and multiple tenants.
3. **Design isolated feature tests:** pagination, sorting, and filtering individually.
4. **Design combined tests:** filter-before-count, sort-before-pagination, and cursor context.
5. **Design stability tests:** repeat calls, stitch pages, test inserts/deletes/updates between requests.
6. **Design negative tests:** invalid parameters, invalid cursors, disallowed sort/filter fields.
7. **Check permissions:** verify both data and metadata stay inside scope.
8. **Run and reconcile:** compare IDs, ordering, counts, metadata, and side effects.
9. **Log discrepancies:** classify bugs as contract, query, data, consistency, or configuration defects.
10. **Trace and maintain:** link tests to requirements, API operations, fields, and contract versions.

### 15.1. Review Checklist

- Are page index, offset, and limit conventions clear?
- Are default size and max size tested?
- Does sorting have deterministic ordering and a unique tie-breaker?
- Do nulls, collation, timezones, and multi-field sorts have expected results?
- Are AND/OR, range, and null semantics defined for filters?
- Are filters applied before count and pagination?
- Are cursors bound to sort/filter context and permission scope?
- Does the dataset include ties, boundaries, multiple pages, and condition combinations?
- Is the consistency model under mutating data defined?
- Do tests check duplicates, gaps, and global order when stitching pages?
- Does metadata match returned data?
- Are invalid parameters rejected safely?
- Is tenant/owner scope verified on both data and total?
- Are results reproducible and traceable to the contract?

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sorting on non-unique field without tie-breaker | Unstable order; pages duplicate or drop records | Add unique secondary key and test ties |
| Testing each feature only in isolation | Bugs when filter, sort, and pagination interact go missed | Add integrated query tests |
| Computing total before filtering | Metadata mismatches filtered dataset | Define count post-filter and within permission scope |
| Assuming offset is stable across inserts/deletes | Multi-page traversal duplicates or skips records | Choose consistency model and test data mutations |
| Treating cursor as encoded offset | Ignores sort keys, filter context, or versions | Define cursor contract and test compatibility |
| Comparing full JSON responses to verify sorting | Changing metadata causes unrelated test failures | Compare projections of IDs and relevant fields |
| Skipping null/collation checks | Ordering differs across environments or databases | Document semantics and seed discriminating fixtures |
| Allowing clients to sort/filter arbitrary fields | Risk of bad queries or data leakage | Enforce allowlists and validation |
| Checking only data while ignoring total/links/cursor | Clients navigate pages incorrectly | Verify full response contract |
| Skipping permission checks in counts | Leaks record counts outside scope | Enforce authorization before data and counts |

## 17. Conclusion

Pagination, sorting, and filtering must be tested as one unified query contract. Filters define the dataset; sorting requires deterministic order, usually with a unique tie-breaker; pagination slices the filtered and sorted set. Metadata like `total`, `hasNextPage`, and cursors must reflect that same contract accurately.

To evaluate stability, test tied sort keys, stitch pages over static datasets, and simulate inserts, deletes, or updates between requests. Offset pagination can shift under mutations; cursor/keyset reduces certain issues yet does not automatically create snapshots unless committed by the system. Every test must specify the consistency model, inputs, operation sequence, expected results, and permission scope. Only then will test suites catch the pagination, ordering, filtering, and consistency defects users actually encounter.
