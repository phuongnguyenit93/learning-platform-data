# Selecting Data for Queries, Pagination, and Sorting

A query test suite needs to specify the source dataset, filter conditions, sort order, pagination rules, and the state of the data at query time. Tests must explicitly state which IDs are returned, which IDs are excluded, and the exact order of records. Checking only the element count is insufficient to catch missing, duplicated, or misordered records.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson turns query requirements into test cases with clear inputs, expected results, and traceability. Examples should be adapted to the system's query contract, access permissions, and consistency model.

## 1. Query Processing Model

A list query typically:
1. Determines the authorized data scope.
2. Applies filter conditions.
3. Joins or aggregates data.
4. Sorts the result set.
5. Paginates.
6. Returns data and metadata.

Filters must be applied before page slicing. If a slice of rows is fetched first and filtered afterward, pages may return too few records even when plenty of qualifying data remains.

## 2. Query Contract

| Component | Questions to Clarify |
|---|---|
| Scope | Which tenant, owner, or permission restricts the data? |
| Filter | Which fields and operators are supported? |
| Combination | Do multiple conditions combine with AND or OR? |
| Sort | Which fields, directions, and default order? |
| Tie-breaker | When sort keys tie, which secondary key breaks the tie? |
| Pagination | Offset/page or cursor? |
| Page size | Default, minimum, and maximum? |
| Count | Is total computed before or after filtering? |
| Consistency | Snapshot or latest data on each request? |
| Null | How are nulls filtered and sorted? |

Do not define expected results while rules directly affecting the result set remain ambiguous.

## 3. Purposeful Fixtures

The dataset should span more than one page and include duplicate sort values, boundary-adjacent records, nulls (if supported), qualifying and non-qualifying records, cross-tenant data, and one-to-many relationships.

| ID | Tenant | Status | CreatedAt | Total |
|---|---|---|---|---:|
| O-01 | T-A | PAID | 2026-05-01 | 500 |
| O-02 | T-A | PENDING | 2026-05-02 | 300 |
| O-03 | T-A | PAID | 2026-05-02 | 700 |
| O-04 | T-A | PAID | 2026-05-03 | 500 |
| O-05 | T-A | CANCELLED | 2026-05-04 | 900 |
| O-06 | T-A | PAID | 2026-05-04 | 200 |
| O-07 | T-A | PAID | 2026-05-04 | 500 |
| O-08 | T-B | PAID | 2026-05-05 | 1000 |
| O-09 | T-A | PAID | 2026-05-06 | 0 |
| O-10 | T-A | PAID | 2026-05-07 | 500 |

Express expected results using ordered lists of concrete IDs. Stable IDs expose missing, duplicated, and mispositioned records.

## 4. Testing Filters

### 4.1. Combined Condition Matrix

For two conditions A and B, prepare data covering at least all four combinations:

| A | B | AND | OR |
|---|---|---|---|
| True | True | Keep | Keep |
| True | False | Exclude | Keep |
| False | True | Exclude | Keep |
| False | False | Exclude | Exclude |

This matrix catches mixing up AND with OR or dropping a condition. For many conditions, use a decision table or pairwise testing to pick high-value combinations rather than generating all combinations mechanically.

### 4.2. Testing Date and Time Boundaries

If a filter accepts a time range, clarify timezone, precision, and boundary inclusivity. With a half-open interval from the start of a day to the start of the next day, records at the exact start timestamp are included, while records at the exact end timestamp are excluded. Prepare data immediately before, exactly at, and immediately after each boundary.

Do not substitute display date strings for instants when comparing. Two timestamps with different offsets can represent the exact same instant. Include daylight saving time transitions if the deployment region observes DST, or confirm fixed-offset/UTC behavior if it does not.

Test equality filters, ranges, multi-condition filters, nulls, empty values, and text search.

For a total amount range from 300 up to (excluding) 700:
- 299 is excluded.
- 300 is included.
- 699 is included.
- 700 is excluded.

When multiple conditions combine via AND, include records failing just one condition to isolate bugs. With OR, include records satisfying only one condition at a time.

Do not conflate null, missing, and empty string if the schema distinguishes them. For Vietnamese text search, determine whether diacritics, case sensitivity, and Unicode normalization apply.

## 5. Testing Sorting

### 5.1. Multi-Key and Mixed-Direction Sorting

An ordering may combine opposing directions, such as `priority DESC, createdAt ASC, id ASC`. The comparator must evaluate keys left to right: only when earlier keys are equal is the next key compared. Include records sharing `priority` with differing timestamps, and records sharing both `priority` and timestamp with differing IDs.

### 5.2. Data Types Affect Comparators

Do not sort numbers lexicographically as strings when numeric ordering is contracted. The string `"100"` can sort before `"20"` lexicographically. For currency, use decimal or integer minor units instead of uncontrolled floating-point numbers. For datetimes, compare by instant and stored precision.

### 5.3. Stable Sort Does Not Replace a Tie-Breaker

A stable sort preserves input order among equal elements during a single sort, but a database does not guarantee input order without a complete `ORDER BY`. For deterministic pagination, the sort tuple must end with a unique key or unique combination of keys.

Test `ASC`, `DESC`, multiple keys, nulls, and collation. When the primary sort key is non-unique, relative ordering among tied records is unguaranteed without a tie-breaker.

SQL example:

~~~sql
SELECT id, created_at, total
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

The `id` key enforces deterministic ordering when timestamps collide. Fixtures must include at least two records sharing the primary sort key to exercise the tie-breaker.

Nulls may sort first or last depending on the database and configuration. The contract must clarify this; include null records under both `ASC` and `DESC`.

Sort fields accepted from clients must map through an allow-list. Never concatenate column names or sort directions directly into SQL.

## 6. Offset Pagination

Offset pagination slices a sorted result set. If page index is 0-based:

\[
offset = page \times size
\]

With 7 records and size 3:
- Page 0 has 3 records.
- Page 1 has 3 records.
- Page 2 has 1 record.
- Page 3 is empty or errors per contract.

### 6.1. Exact Multiple of Page Size

With N = 6 and size = 3, there must be exactly two full pages; page 2 is out of range. With N = 0, the first page is empty. These two cases catch off-by-one `totalPages` rounding bugs or trailing empty pages when totals divide evenly.

### 6.2. Large Offsets and Integer Overflow

Test very large offsets, large page indexes, and `page × size` exceeding numeric type bounds. The API must reject or handle safely per contract—never overflowing into negative offsets, invalid queries, or unbounded resource load. Also verify maximum page size to protect memory and database performance.

Verify:
- First, middle, final, and out-of-bounds pages.
- Sizes: default, 1, maximum, above maximum, 0, and negative.
- No page exceeds page size.
- No duplicate or missing IDs on a stable snapshot.
- Total count equals matching records after filters and scope, before pagination, if contracted.

## 7. Cursor and Keyset Pagination

Cursor pagination uses the sort tuple of the previous page's final record to fetch the next page. With `CreatedAt DESC` and `ID DESC`:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND (
    created_at < :last_created_at
    OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

Cursors must encode all sort keys and bind to the filter/sort context per contract. Test valid cursors, tampered cursors, expired cursors, cursors reused with different filters, and the final page. With multi-column keys, continuation predicates must follow each column's exact sort direction.

Cursors reduce disruption from inserts at the head of the list, though they do not automatically guarantee a snapshot if sort keys mutate or records are deleted.

### 7.1. Cursors with Mixed Sort Directions

With `priority DESC` and `createdAt ASC`, the continuation predicate cannot use the same comparison operator for both keys. Given cursor `priority = P` and `createdAt = T`, subsequent records have either `priority < P`, or `priority = P` and `createdAt > T`. If an ID key follows, compare ID per its specified direction. Place fixture data in each comparison branch to catch faulty cursor predicates.

### 7.2. Securing and Binding Cursors

Cursors may contain internal data. APIs should treat cursors as opaque tokens and validate integrity if clients pass them back. Test tampered tokens, empty tokens, oversized tokens, another user's token, and tokens applied to different filters or sorts. Never let a cursor bypass tenant scope or leak sensitive internal keys.

## 8. Data Changing Between Pages

Offset pagination can duplicate or skip records when rows are inserted or deleted ahead of the offset. Tests must clarify the contract:
- Each request reflects the latest data.
- Pages share a consistent snapshot.
- Cursors use watermarks or snapshot tokens.

Simulate inserts, deletes, and sort-key updates after fetching the first page. Compare results against the published consistency model; do not file a defect if changing data is explicitly allowed by the contract.

### 8.1. Snapshots and Isolation

If the API guarantees all pages belong to the same snapshot, tests must check how that snapshot is maintained: long-lived transactions, snapshot tokens, watermarks, or data versioning. In an integration test, fetch page 1, run inserts/updates in another transaction, fetch page 2, and compare against the initial snapshot.

If each request reads fresh data, document the bounds of that guarantee. Do not assume `READ COMMITTED`, `REPEATABLE READ`, or `SNAPSHOT` behave identically across all databases; test against the target engine and isolation level. For long-lived transactions, also consider snapshot lifetimes and held resources.

### 8.2. Point-in-Time Alignment of Count and Page

If total count and page items run as two separate SQL queries, data can change between them. Tests should verify whether they share a snapshot or if the contract allows approximate totals. If counts are eventual or approximate, metadata should document that guarantee rather than being tested as an exact count.

## 9. Joins and Aggregates

One-to-many joins can multiply parent rows. If an API lists orders, the pagination unit is orders, not order items. Prepare fixtures containing orders with single and multiple items, then verify:
- Order IDs are not duplicated.
- Page size counts orders.
- Total count counts unique orders.
- Groups/aggregates are sorted and paginated after computation per exact semantics.

Distinguish pre-aggregate filters from post-aggregate filters (`HAVING`). Include data where the two produce different outcomes.

### 9.1. Paginating Resources After Selecting IDs

A common pattern is selecting resource IDs by filter, sort, and page first, then loading related data for display. Tests must verify that hydrating relationships does not reorder selected IDs, drop resources with empty relationships, or return duplicate resources. If related data changes between the two steps, clarify snapshot semantics.

## 10. Search and Multi-Parameter Queries

Search can combine with filters, sorting, and pagination. Tests verify search and filters apply before sorting and pagination, page metadata reflects the filtered set, and empty search queries behave per contract.

Vietnamese text fixtures should include mixed case, with/without diacritics, whitespace, and decomposed vs. precomposed Unicode if the application performs normalization.

## 11. Parameter Validation and Security

| Parameter | Values to Test |
|---|---|
| page/offset | 0, 1, negative, very large, non-numeric string |
| size/limit | 1, default, max, max+1, 0, negative |
| sort field | Valid, unsupported, unusual characters |
| direction | `asc`, `desc`, invalid value |
| filter enum | Valid and non-existent values |
| date range | `start = end`, `start > end`, differing timezones |
| cursor | Valid, malformed, expired, tampered |

Tenant scope must derive from authenticated identity, never trusting a client-supplied `tenantId`. Total counts and aggregates must also respect permission scopes so they do not leak data existence.

### 11.1. Dynamic Sort and Filter Parameters

Filter values should be bound as query parameters. Column names, table names, and sort directions are SQL identifiers or clauses and must map through allow-lists. Tests with unexpected payloads must verify rejection or invalid-value handling—not only checking HTTP status, but also confirming queries never access out-of-scope data and responses leak no internal SQL.

### 11.2. Distinguishing Non-Existent vs. Unauthorized Data

Some APIs return identical responses for non-existent IDs and out-of-scope IDs to prevent resource enumeration. Fixtures should include both ID classes, comparing status, error codes, and disclosed details against policy. Total counts, facets, and cursors must likewise avoid leaking hidden data.

## 12. Expected Results and Oracles

Use the fixture, filter rules, comparator, and pagination rules to compute expected outcomes independently of the implementation.

Separate:
- Expected set: exact IDs that must appear.
- Expected order: exact ID sequence.
- Expected metadata: `total`, `page`, `size`, `pageCount`, `hasNext`, and `hasPrevious`.
- Invariants: no duplicate IDs, no missing IDs within a snapshot, never exceeding page size.
- Evidence: responses, data snapshots, cursors, and query logs.

Never copy an actual response and treat it as the expected result.

### 12.1. Independent Count Verification

Compute expected count from the fixture after applying scope and filters, prior to pagination. For one-to-many joins, count unique resources rather than joined rows. For grouped queries, count groups post-aggregation. Document whether counts are exact, approximate, or potentially delayed per consistency model.

### 12.2. Full-Page-Sweep Invariant Checks

On a stable snapshot, concatenate IDs across all pages and verify:
- Unique ID count equals expected count.
- No IDs outside the expected set.
- No missing IDs from the expected set.
- Every ID appears exactly once.
- Concatenated order matches the complete comparator.

This is a strong end-to-end check, though smaller isolated tests for filters, sorting, and metadata remain essential so failures pinpoint the root cause quickly.

## 13. Order Query Example

Illustrative contract:
- Return only orders belonging to the current tenant.
- Filter `status=PAID` prior to sorting.
- Sort `CreatedAt DESC, ID DESC`.
- Page index is 0-based.
- Size is 3.
- Out-of-range pages return 200 with an empty list.

Fixture `T-A` has `PAID` orders: `O-01, O-03, O-04, O-06, O-07, O-09, O-10`. `O-08` belongs to `T-B` and must be excluded; `O-02` and `O-05` do not have `PAID` status.

Expected ordered set:
`[O-10, O-09, O-07, O-06, O-04, O-03, O-01]`

| Page | Expected IDs |
|---:|---|
| 0 | O-10, O-09, O-07 |
| 1 | O-06, O-04, O-03 |
| 2 | O-01 |
| 3 | Empty |

Metadata: `totalElements=7`, `totalPages=3`. Page 0 has `hasNext=true`; page 2 has `hasNext=false`.

This fixture catches filtering after pagination, missing tenant scoping, reversed sort direction, missing tie-breakers, wrong total counts, and page-boundary bugs.

## 14. Sample Test Case Suite

| Test ID | Condition | Expected Result |
|---|---|---|
| TC-QRY-01 | No filter, scope `T-A` | Only `T-A` records returned |
| TC-QRY-02 | `status=PAID` | All `PAID` IDs and no other statuses |
| TC-QRY-03 | `status=PAID` and `total>=500` | AND applied properly |
| TC-QRY-04 | Date range `[start, end)` | Includes `start`, excludes `end` |
| TC-QRY-05 | Filter matching nothing | Empty result and valid metadata |
| TC-SRT-01 | Sort `total ASC` | Values strictly non-decreasing |
| TC-SRT-02 | Sort `total DESC` | Values strictly non-increasing |
| TC-SRT-03 | Tied `CreatedAt` | Tie-breaker ID ordering correct |
| TC-SRT-04 | Unsupported sort field | Error or default per contract |
| TC-SRT-05 | Sort with nulls | Nulls positioned properly |
| TC-PAG-01 | First page | Starts at exact index |
| TC-PAG-02 | Size equals 1 | One exact ID |
| TC-PAG-03 | Partial final page | Returns remaining records |
| TC-PAG-04 | Out-of-bounds page | Empty or error per contract |
| TC-PAG-05 | Concatenate all pages on snapshot | No duplicates, no gaps |
| TC-PAG-06 | Insert before next page | Matches consistency model |
| TC-CUR-01 | Valid cursor | Returns records following last sort tuple |
| TC-CUR-02 | Tampered cursor | Safely rejected |
| TC-CUR-03 | Cursor reused with different filter | Rejected or restarted per contract |
| TC-JOIN-01 | Order with multiple items | Orders not duplicated |
| TC-SEC-01 | Client supplies another tenant | Cannot access other tenant's data |
| TC-SEC-02 | Total count with tenant scope | Does not count out-of-scope data |

## 15. Performance and Resource Limits

Functionally accurate queries can still degrade under large datasets or deep offsets. Evaluate indexes for filters/sorts, multi-key sorting, count queries, joins, aggregates, and maximum page sizes.

Compare first page, mid-range offsets, deep offsets, and cursors near the tail using representative data volumes. Document database engine, version, indexes, cache state, and fixture scale. Use agreed latency thresholds rather than arbitrary numbers.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only item counts | Misses missing or duplicate IDs | Compare expected IDs and order |
| No duplicate sort keys | Fails to test tie-breakers | Seed duplicate sort keys |
| No non-matching records | Broken filter still passes | Include both matching and non-matching records |
| Paginating before filtering | Pages lack expected items | Test filters across datasets exceeding page size |
| Sorting without secondary key | Unstable order | Add a unique tie-breaker |
| Testing only page 0 | Misses tail-page bugs | Test all page boundaries |
| Undefined consistency | Hard-to-explain duplicates or skips | Define snapshot semantics |
| Counting joined rows | Wrong total | Count unique resources |
| Ignoring null/collation | Sort varies across environments | Publish explicit semantics |
| Trusting client-supplied `tenantId` | Data leakage | Derive scope from identity |
| Concatenating sort fields into SQL | Injection risk | Allow-list identifiers |
| Unreset shared fixtures | Order-dependent tests | Isolate data |
| Ignoring metadata | Wrong `total`/page flags | Assert all metadata fields |

## 17. Review Checklist

**Query Contract**
- Are filters, operators, and AND/OR explicit?
- Is tenant/owner scope explicit?
- Are null semantics explicit?
- Are sort fields, directions, and tie-breakers published?
- Are page index, size, max size, and cursor semantics clear?
- Are total count and consistency model defined?

**Fixtures**
- Does data span multiple pages?
- Are there duplicate sort keys?
- Are there boundary and out-of-boundary values?
- Are null/missing values included where applicable?
- Are multiple tenants and one-to-many relationships represented?
- Is data reproducible?

**Filtering, Sorting, and Pagination**
- Does filtering precede pagination?
- Are AND/OR correct?
- Are `ASC`/`DESC` and tie-breakers correct?
- Do nulls and collation match contract?
- Are first, middle, last, empty, and out-of-bounds pages covered?
- Are there zero duplicates/gaps across a snapshot?
- Do cursors handle tie-breakers, tampering, and filter mismatches?
- Does inter-page data mutation match the consistency model?

**Security, Performance, and Traceability**
- Do total counts respect tenant scope?
- Are query parameters validated and allow-listed?
- Are page size/offset capped?
- Do performance tests use representative data volumes?
- Are expected sets and expected orders explicit?
- Are Fixture ID, Requirement ID, contract version, and evidence linked?

## 18. Conclusion

Selecting data for queries, pagination, and sorting is a vital aspect of test design because bugs frequently hide along dataset, page, and sort-key boundaries. A meaningful test suite clearly defines the source set, filtered set, complete ordering, tie-breaker rules, pagination scheme, and data state at query time.

Construct fixtures containing matching and non-matching records, duplicate sort keys, nulls, boundaries, multiple tenants, and one-to-many relationships. Expected results should specify exact IDs and ordering while verifying metadata, completeness without duplicates, cursors, counts, and behavior under data changes. When query contracts, fixtures, test cases, and evidence are linked, teams can systematically detect filtering, sorting, pagination, join, security, and performance defects.
