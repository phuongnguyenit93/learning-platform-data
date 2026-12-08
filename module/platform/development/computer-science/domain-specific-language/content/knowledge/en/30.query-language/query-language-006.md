# Ordering and Pagination

In a query DSL, users often need to select a set of records, sort them by business criteria, and then retrieve a slice of results for display or processing. **Ordering** determines the sequence of rows in the result; **pagination** divides results into smaller chunks that can be retrieved sequentially. These two capabilities are typically used together in data tables, search lists, APIs, and reports.

For example, an order query might retrieve pending orders, sort them by most recent creation time, and return 20 orders per page:

```text
query pendingOrders {
    from Order
    where status == PENDING
    orderBy createdAt descending, id ascending
    page size 20
}
```

For accurate and stable results, the DSL must clearly define precedence across multiple sort keys, null handling, string collation, tie-breakers, page size limits, and how the next position is determined. When translated to SQL or executed across multiple data sources, the compiler and runtime must preserve these exact semantics.

## 1. What Are Ordering and Pagination?

Ordering transforms a result set into an ordered sequence based on one or more expressions. Pagination selects a slice of that sequence or resumes from a known position.

This can be modeled as:

```text
filtered = filter(source, predicate)
ordered = sort(filtered, ordering)
page = slice(ordered, offset, limit)
```

The conceptual order is usually filter, then sort, then paginate. Paginating before sorting can yield pages containing records that are not in global order.

### 1.1. Ordering

Ordering defines which record precedes another. A sort criterion typically includes:

- An expression producing the comparison value, such as `createdAt` or `total`.
- Sort direction: ascending or descending.
- Rules for null values.
- Comparison rules for strings, numbers, dates/times, or domain types.

### 1.2. Pagination

Pagination bounds the number of records returned in a single query execution. It reduces payload size, transfer time, and the volume of data the client must render or process.

### 1.3. Why Must They Be Designed Together?

Pagination is meaningful only when result order is well defined. If data has no stable order, the same page can return different records across two requests, causing duplicates or skipped items when users turn pages.

## 2. Default Ordering and Determinism

Many data sources do not guarantee a natural order. A database may return rows in different orders depending on query plans, indexes, partitions, or runs. Thus, if a DSL omits `orderBy`, never assume results are stably ordered.

For example:

```text
query customers {
    from Customer
    page size 20
}
```

This query limits the row count without specifying which customers belong on page one. If order matters, the DSL should require or recommend `orderBy`.

### 2.1. Total Order

A total order can compare every pair of records and decide which comes first. If sorting by a non-unique field like `createdAt`, multiple records may tie, leaving their relative order undetermined.

To establish a total order, add a unique key as a tie-breaker:

```text
orderBy createdAt descending, id ascending
```

`createdAt` defines the primary order; when timestamps tie, `id` decides the secondary order. This is especially important for pagination.

### 2.2. Stable Sort

A stable sort preserves the relative order of elements with equal sort keys. Stability is useful when sorting an already-ordered collection, but does not replace a tie-breaker when the initial source lacks guaranteed ordering.

### 2.3. Deterministic Ordering

Deterministic ordering means the same dataset and criteria always yield the same sequence. Achieving this requires specifying:

- Sort keys and their precedence.
- How equal values are resolved.
- Null rules.
- String collation and locale.
- Numeric comparison types and precision.
- Timezone or timestamp normalization where applicable.

## 3. Ascending and Descending Sort

Basic criteria have two directions:

| Direction | Meaning | Numeric example |
|---|---|---|
| Ascending (ASC) | Smallest to largest | `2, 5, 9, 12` |
| Descending (DESC) | Largest to smallest | `12, 9, 5, 2` |

DSL examples:

```text
query productsByPrice {
    from Product
    orderBy price ascending
}
```

```text
query newestProducts {
    from Product
    orderBy createdAt descending
}
```

### 3.1. Default Direction

The DSL may require writing `ascending` or `descending` explicitly, or default to ascending. If a default exists, document it and ensure the parser and editor display it consistently.

### 3.2. Sort Direction Does Not Mutate Values

Descending merely reverses comparison order; it does not transform data. Never treat `orderBy price descending` as computing `-price`, as that breaks on non-numeric types and boundary values.

### 3.3. Types Without a Natural Order

Some domain types like `Money` can be compared only within the same currency. Status types may have a custom business ordering or no order at all. The DSL must define a comparator or reject sorting when no valid semantics exist.

## 4. Multi-Key Ordering

Many queries require primary and secondary sort criteria. Keys are evaluated in declaration order: the next key is consulted only when preceding keys tie.

For example:

```text
query tickets {
    from Ticket
    orderBy priority descending, createdAt ascending, id ascending
}
```

Meaning:

1. Higher-priority tickets appear first.
2. When priority ties, older tickets appear first.
3. When both priority and `createdAt` tie, `id` breaks the tie.

### 4.1. Lexicographic Ordering

This is lexicographic ordering across a tuple of keys. Each record can be represented as a tuple:

```text
(priority DESC, createdAt ASC, id ASC)
```

Tuple comparison starts at the first element. Once a key pair differs, that key decides the order; later keys have no effect.

### 4.2. Per-Key Directions

Keys within a single `orderBy` can have independent directions:

```text
orderBy status ascending, total descending, id ascending
```

Do not assume a single direction applies to the entire list unless the DSL syntax explicitly defines it.

### 4.3. Tie-Breakers

A tie-breaker is a secondary key added to distinguish records sharing identical values on primary keys. A unique key such as a primary key is usually a good choice.

### 4.4. Secondary Keys and Pagination

If a page boundary falls between multiple records sharing the same primary key, missing a tie-breaker can cause records to shift between requests. Consequently, a record may appear on two pages or disappear entirely.

## 5. Sorting by Expressions

A DSL may permit sorting by computed expressions rather than only raw field names.

For example:

```text
orderBy lower(customer.name) ascending
orderBy quantity * unitPrice descending
orderBy date(createdAt) ascending
```

Sort expressions must be type-checked and executable on the target. If the DSL allows function calls in `orderBy`, the database or runtime must provide matching implementations.

### 5.1. Computed Keys

Sort keys can be computed once per record and used for comparisons. For database queries, expressions are typically translated into SQL `ORDER BY` expressions, leaving execution strategy to the database.

### 5.2. Projection Aliases

If a query computes `totalWithTax`, the DSL may permit `orderBy totalWithTax`. Define whether sorting by projection alias is allowed or if the original expression must be repeated.

### 5.3. Aggregation and Grouping

In `groupBy` queries, ordering can apply to grouping keys or aggregate results such as `count()` and `sum(amount)`. The DSL must specify that sorting occurs after aggregation and define which expressions are valid.

### 5.4. Expressions with Side Effects

Sort key expressions should be pure and deterministic. If an expression mutates state or returns different values per invocation, ordering can become unstable and the database may evaluate it unpredictably.

## 6. Null Values in Ordering

When a sort key is nullable, define whether nulls appear before or after normal values.

Example data:

| Customer | lastLogin |
|---|---|
| An | 2026-01-10 |
| Bình | null |
| Chi | 2026-02-02 |

Possible policies include:

- `NULLS FIRST`: nulls appear first.
- `NULLS LAST`: nulls appear last.
- Target/database dialect default.
- Disallowing sorting on nullable fields unless explicitly specified.

DSL example:

```text
orderBy lastLogin descending nulls last
```

### 6.1. Default Null Ordering

Databases differ on default null placement in `ASC` vs. `DESC` sorts. For portable DSL behavior, define null ordering independently of the target or require explicit declarations.

### 6.2. Null Is Not the Minimum Value

Never assume null equals `0`, an empty string, or the earliest date. Null denotes absence or unknown state; comparators must treat it as a distinct state.

### 6.3. Optional Values

For `Optional<T>` or `T?`, sort rules must specify unwrapping behavior and where absent values land. If the DSL distinguishes missing from null, separate rules may be needed for each.

## 7. Collation and String Ordering

String sorting is more complex than numeric comparison because it depends on alphabets, locales, casing, diacritics, and Unicode rules.

Example strings:

```text
"An", "Ánh", "Binh", "bình", "Đạt"
```

Ordering varies with collation. A database using binary byte ordering yields a different order than a case- and accent-insensitive Vietnamese collation.

### 7.1. Locale

Locale defines language and regional rules. A DSL can support:

```text
orderBy customer.name ascending collate "vi-VN"
```

Locales must be normalized and restricted to collations supported by the target.

### 7.2. Case Sensitivity

Sorting can be case-sensitive or case-insensitive. One approach uses an appropriate collation; another uses expressions such as `lower(name)`. The two are not always equivalent under Unicode.

### 7.3. Accent Sensitivity

A collation may treat `a` and `á` as equal at a primary comparison level or distinguish them. Rules must be specified when users expect consistent ordering across environments.

### 7.4. Natural Sorting

Natural sort treats embedded digit sequences numerically—for example, placing `item2` before `item10` even though pure lexicographic order places `item10` first. This is a specialized feature and should not be the default for all strings.

## 8. Data Types and Comparators

Ordering must use a comparator tailored to each data type.

| Type | Rules to define |
|---|---|
| Integer | Arithmetic comparison; overflow does not affect stored sort keys |
| Decimal | Precision and scale |
| Date | Calendar date order |
| Instant/DateTime | Timezone or instant normalization |
| String | Collation, locale, case/accent sensitivity |
| Enum | Declaration order vs. business order |
| Money | Whether currencies must match |
| Duration | Unit normalization |
| Custom type | Registered comparator or rejection |

### 8.1. Decimals

Do not convert `Decimal` to floating point just to sort if precision could be lost. Comparators must follow source type semantics.

### 8.2. Date and Instant

`Date` represents a calendar date, whereas `Instant` represents an absolute point in time. Sorting both types must match their respective semantics; never compare arbitrarily formatted date strings assuming all strings sort chronologically.

### 8.3. Money

Comparing `Money` may require matching currencies. With multiple currencies, the DSL must define conversion using specific exchange rates and timestamps or disallow direct comparison.

### 8.4. Custom Comparators

A DSL can allow registering comparators for domain types. Comparators must be consistent, deterministic, and compatible across targets if a query can run in multiple environments.

## 9. Offset and Limit Pagination

Offset pagination picks a slice of results by starting position and maximum row count.

```text
query orders {
    from Order
    orderBy createdAt descending, id ascending
    offset 40
    limit 20
}
```

The query skips the first 40 rows and retrieves at most the next 20 rows.

### 9.1. Page Number and Page Size

APIs can accept page number and page size and compute offset:

```text
offset = (pageNumber - 1) * pageSize
```

With 1-based page numbers, the first page has offset `0`. With zero-based indexing, the first page has page number `0`. Document the convention clearly.

### 9.2. Limit

`Limit` is the maximum number of rows returned. Enforce a maximum page size to prevent clients from requesting millions of rows and overloading the system.

### 9.3. Deep Offsets

Large offsets can be expensive because the database must still identify and discard many rows before returning results. On large tables, deeper pages become progressively slower.

### 9.4. When Is Offset Appropriate?

Offset fits when:

- Datasets are moderate in size.
- Users need to jump directly to page N.
- Order is stable and mid-traversal mutations are not critical.
- The database handles offsets efficiently enough.

## 10. Keyset Pagination (Seek Pagination)

Keyset pagination resumes from the key values of the last record on the previous page rather than counting and skipping rows.

For example, sorting by `createdAt DESC, id ASC`. The next page retrieves rows after the last cursor:

```text
where createdAt < lastCreatedAt
   or (createdAt == lastCreatedAt and id > lastId)
orderBy createdAt descending, id ascending
limit 20
```

Comparison operators must match each key's sort direction. With multiple keys, the cursor carries values for every key needed to identify the next position.

### 10.1. Advantages

- Avoids skipping large offsets.
- More efficient when backed by matching indexes.
- Less disrupted by new records inserted at the top of the list.
- Suited for feeds, large-dataset traversal APIs, and sequential scanning.

### 10.2. Limitations

- Hard to jump directly to an arbitrary page number.
- Requires a total order and a cursor carrying all relevant keys.
- Cursors must be securely encoded and serialized.
- Sort keys must remain stable during traversal.
- Seek conditions with multiple keys and nulls are more complex.

### 10.3. Cursors

A cursor is a token representing the continuation position. It may contain:

- Sort key values of the page's final record.
- Unique tie-breaker.
- Sort directions and definition version.
- Query/filter fingerprint to reject mismatched queries.
- Snapshot or version if supported by the system.

Conceptual payload example:

```json
{
  "createdAt": "2026-02-12T10:00:00Z",
  "id": "order-1042",
  "sort": "createdAt:desc,id:asc",
  "queryHash": "..."
}
```

Public cursors should generally be opaque to clients. The server can encode and sign tokens so users cannot tamper with internal fields.

### 10.4. Forward and Backward Pagination

Forward pagination fetches records after the cursor; backward pagination fetches records before the cursor. When querying backward, invert comparison directions and reverse the resulting slice before returning to keep display order consistent.

## 11. Cursors and Multi-Key Conditions

For multi-key ordering, the keyset condition is a lexicographic expression matching each key's direction.

Suppose:

```text
orderBy priority descending, createdAt ascending, id ascending
```

Given cursor `(p, t, id)`, subsequent records are described by:

```text
priority < p
or (priority == p and createdAt > t)
or (priority == p and createdAt == t and id > cursorId)
```

This is the conceptual form for non-null keys. If keys can be null, the condition must reflect the chosen null ordering policy. Never generate cursor predicates by applying the same comparison operator uniformly to every key.

### 11.1. Cursors Must Include the Tie-Breaker

If a cursor stores only `createdAt` and multiple records share that timestamp, the server cannot uniquely locate the continuation point. A unique key such as `id` must be stored as well.

### 11.2. Cursors Bound to Queries

Never allow a cursor from query A to be reused with query B having different filters or sorts. The server can embed a query fingerprint in the cursor and reject mismatches.

### 11.3. Signed Cursors

Signing cursors or using server-side opaque tokens detects client tampering. Cursors should not contain secrets; if sensitive fields are present, encrypt them or keep only opaque server-side identifiers.

## 12. Page Metadata and Total Counts

Paginated APIs commonly return data alongside metadata:

```json
{
  "items": [
    {"id":"o-101"},
    {"id":"o-102"}
  ],
  "page": 3,
  "pageSize": 20,
  "hasNext": true,
  "totalCount": 248
}
```

Common fields:

- `items`: records on the current page.
- `page` or `cursor`: page position.
- `pageSize`: requested or actual page size.
- `hasNext`/`hasPrevious`: whether additional records exist in either direction.
- `totalCount`: total records matching the filter.
- `totalPages`: total pages when `totalCount` and `pageSize` are known.

### 12.1. Count Queries

`totalCount` usually requires a separate count query with the exact same filters without pagination. With joins or `group by`, count must measure result items accurately rather than simply counting base-table rows.

### 12.2. Counting Can Be Expensive

On large datasets or complex queries, an exact count can cost more than fetching one page. APIs may return only `hasNext` or make total counts optional.

### 12.3. Total Pages

If `totalCount = 0`, `totalPages` is usually `0`. When data exists:

```text
totalPages = ceil(totalCount / pageSize)
```

`pageSize` must be greater than `0`. Define whether out-of-range page numbers return an empty list, raise an error, or clamp to the last page.

### 12.4. Consistency Between Count and Data

If count and page queries execute against different snapshots, `totalCount` can mismatch actual pages while data changes. When high consistency is needed, use appropriate transactions/snapshots or document approximate metadata.

## 13. Execution Order and Position of Pagination in a Query

A query DSL must define operator execution order. A common relational pipeline:

```text
FROM / JOIN
     |
     v
WHERE
     |
     v
GROUP BY / AGGREGATE
     |
     v
HAVING
     |
     v
ORDER BY
     |
     v
OFFSET / LIMIT
     |
     v
SELECT / RESULT
```

This is a logical model; database optimizers may alter physical execution order while preserving observable results.

### 13.1. Filter Before Pagination

Results are normally filtered first, then sorted and paginated. Limiting before filtering can underfill a page even when matching records exist further down.

### 13.2. Sort After Aggregation

In grouped queries, sorting usually applies to groups or aggregate results rather than raw input rows. For example, `orderBy sum(amount) descending` must run after grouping.

### 13.3. Projection and Sort Keys

Sorting by a field absent from projection may be allowed if query semantics support it. The DSL must specify this, especially alongside `distinct`, `groupBy`, or multi-target execution.

### 13.4. Distinct

When `distinct` is present, specify that ordering applies over the deduplicated set. If a sort key is omitted from projection, some targets forbid it or require dedicated rules.

## 14. Mapping to SQL

For relational backends, `orderBy`, `offset`, and `limit` typically map to SQL `ORDER BY`, `OFFSET`, and `FETCH`/`LIMIT` depending on dialect.

DSL example:

```text
query recentOrders {
    from Order
    where status == PAID
    orderBy createdAt descending, id ascending
    offset 20
    limit 10
}
```

Illustrative SQL:

```sql
SELECT id, created_at, total
FROM orders
WHERE status = ?
ORDER BY created_at DESC, id ASC
OFFSET 20 ROWS
FETCH NEXT 10 ROWS ONLY;
```

Exact SQL depends on dialect. Some databases use `LIMIT 10 OFFSET 20`; others use `FETCH FIRST` or alternative syntax.

### 14.1. Never Interpolate User Values into SQL

Filter values must be bound as parameters. Sort fields and directions usually cannot be bound as value parameters, so resolve them from the validated AST and schema allowlist—never insert raw client strings.

### 14.2. Dialect Portability

Null ordering, collation, offset syntax, and cursor predicates can differ across databases. The backend must translate DSL semantics to the target dialect or report unsupported features.

### 14.3. Keyset Predicates

The backend can generate a `WHERE` clause matching the cursor. For multi-dimensional keys, construct nested `OR` expressions respecting directions and null policies.

### 14.4. LIMIT Without ORDER BY Is Unstable

SQL guarantees no row order without `ORDER BY`. `LIMIT` or `OFFSET` alone does not establish a stable sequence.

## 15. Performance and Indexes

Ordering and pagination can dominate query cost. DSL design should allow backends to leverage indexes and avoid unnecessary large sorts.

### 15.1. Indexes on Sort Keys

Indexes on filtered and sorted columns help databases locate and return rows quickly. For multi-key ordering, composite indexes help when column order and directions align with query patterns.

### 15.2. Combining Filters with Ordering

Suppose a query always filters `status` and sorts `createdAt DESC, id ASC`. A composite index such as `(status, createdAt, id)` may outperform separate indexes depending on the database and selectivity.

### 15.3. In-Memory Sorting

When a DSL runs on in-memory collections, sorting typically takes $O(n \log n)$ time and up to $O(n)$ memory depending on the algorithm. For large datasets, push sorting to the data source or use streaming strategies when possible.

### 15.4. Deep Offsets

Large offsets force databases to scan and discard many rows. Keyset pagination is usually much faster for sequential traversal with a suitable index.

### 15.5. Query Plans

Inspect execution plans to verify whether the database uses an index, sort operator, temporary disk spill, or full scan. This optimizes performance, though it does not replace correctness testing.

## 16. Pagination When Data Changes

Between viewing page 1 and page 2, records may be inserted, deleted, or updated. Desired semantics must be defined.

### 16.1. Offset Pagination and Page Drift

Suppose page 1 holds 20 records. Before page 2 loads, a new record is inserted at the top of the list. `Offset 20` can duplicate an already-seen record or skip one because row positions shifted.

### 16.2. Keyset Pagination and Data Changes

Keyset pagination is less sensitive to new insertions before the cursor because the next page hinges on the last key values. However, if a record's sort key changes or a record is deleted, the result set can still shift.

### 16.3. Snapshot Consistency

To traverse a consistent dataset across pages, systems can use snapshot IDs, transaction snapshots, or version watermarks. Subsequent requests read from the same snapshot or version bound.

### 16.4. Eventual Consistency

In search indexes or distributed stores, updates propagate asynchronously. Pagination must tolerate approximate views or rely on snapshots/versions if skipping records is unacceptable.

### 16.5. Snapshot-Bound Cursors

A cursor can carry a snapshot token or watermark so pages belong to a consistent traversal session. Snapshots may expire; the server should return a clear error instructing the client to restart.

## 17. Pagination in Distributed Systems

When data spans multiple shards or partitions, global ordering is harder than single-table sorting.

### 17.1. Local Ordering vs. Global Ordering

Each shard can return locally sorted streams. The coordinator must merge sorted streams to produce global order using a heap or k-way merge rather than pulling everything and re-sorting.

### 17.2. Global Tie-Breakers

The tie-breaker must be globally unique across the entire dataset, not merely unique within a shard. A global ID or `(shardId, localId)` tuple works if guaranteed unique.

### 17.3. Offsets Across Multiple Shards

Large offsets can force every shard to read large volumes of rows before the coordinator discards unneeded ones. Keyset pagination and pushed predicates reduce this overhead.

### 17.4. Distributed Cursors

Cursors may need to store each shard's continuation position or a global merge key. Tokens must be protected and can carry partition snapshots/versions.

### 17.5. Consistent Ordering Across Shards

Shards must use compatible comparators, especially for collation, null ordering, and numeric/date types. If shards sort strings under different locales, the global merge will be wrong.

## 18. Syntax Design in a Query DSL

Syntax should make ordering, direction, and policies explicit without cluttering queries.

Example DSL syntax:

```text
query orders {
    from Order
    where status in [PAID, SHIPPED]
    orderBy {
        createdAt descending
        total descending nulls last
        id ascending
    }
    paginate {
        limit 25
        offset 50
    }
}
```

Or compact syntax:

```text
orderBy createdAt desc, id asc
limit 25 offset 50
```

### 18.1. Grammar and AST

The AST can model:

```text
Query
├── source
├── predicate
├── orderings: List<Ordering>
│   ├── expression
│   ├── direction
│   ├── nullPolicy
│   └── collation?
└── pagination
    ├── offset?
    ├── limit?
    └── cursor?
```

Representing each ordering clause as a distinct node keeps validation, optimization, and backend code generation consistent.

### 18.2. One Pagination Mechanism Per Query?

A DSL can permit offset/limit or cursor pagination without necessarily allowing both simultaneously. If both are permitted, define precedence or reject combinations to avoid ambiguous semantics.

### 18.3. Dynamic Values

Page size can come from a parameter like `:pageSize`. Validate type, positivity, and maximum limits at the appropriate phase.

### 18.4. Default Page Size

A default page size can be configured, provided compiler, runtime, and APIs agree. Too large a default causes unnecessary load; too small a default forces excessive client round trips.

## 19. Validation and Common Errors

The query validator should verify:

- Sort expressions resolve and have orderable types.
- Direction accepts only `ASC` or `DESC`.
- Null policy applies only to nullable types or follows clear rules.
- Collation is valid and supported by the target.
- Offset is non-negative.
- Limit is positive and does not exceed maximum.
- Cursor is well-formed, matches the query, and matches the version.
- Disallowed pagination combinations are rejected.
- For cursor pagination, ordering defines a total order.
- Sort keys avoid non-deterministic or side-effecting expressions when purity is required.

Diagnostic examples:

```text
Invalid pagination limit: 0
Expected a positive integer between 1 and 500.
```

```text
Cursor pagination requires a deterministic ordering.
Add a unique tie-breaker such as "id" to the ORDER BY clause.
```

### 19.1. Negative Offsets

Negative offsets are typically invalid. The DSL should raise an error rather than deferring to database behavior or silently clamping to `0`.

### 19.2. Excessive Limits

Limits above the maximum can be rejected or clamped by policy. Rejecting makes client bugs easier to detect; clamping must be documented so clients do not misinterpret returned counts.

### 19.3. Invalid or Expired Cursors

Malformed cursors, invalid signatures, mismatched query fingerprints, or expired snapshots must produce dedicated diagnostics or API errors. Never ignore a bad cursor and silently return page one, as that causes clients to duplicate data.

### 19.4. Unsupported Sort Expressions

A backend may not support a function or collation inside `ORDER BY`. Report clearly that the target cannot express it instead of emitting a query with different semantics.

## 20. Security and Resource Limits

Pagination is also a resource-protection control. Allowing arbitrary limits or forged cursors can overload the system.

Controls:

- Cap maximum page size.
- Cap deep offsets or recommend cursor pagination.
- Bind filter values and restrict sort fields via allowlists.
- Sign or encrypt cursors containing internal metadata.
- Bind cursors to user/tenant/query scope where needed.
- Enforce query timeouts and cost budgets.
- Apply authorization before pagination so counts and positions never leak unauthorized records.

### 20.1. Client-Chosen Sort Fields

Never inject client-sent column names raw into SQL. Clients send logical sort keys like `createdAt`; the server resolves them through the schema/AST and maps them to approved expressions.

### 20.2. Cursor Tampering

Clients might alter cursor values to jump to unauthorized positions or cross tenant boundaries. The server must verify signatures, query fingerprints, authorization, and cursor bounds.

### 20.3. Authorization Before Pagination

Access control must filter data before determining pages and total counts. Paginating first and filtering afterward produces underfilled pages, inaccurate metadata, and potential information leaks about hidden records.

## 21. API Responses and User Experience

APIs should return enough metadata for clients to navigate without guessing.

Offset response example:

```json
{
  "items": [],
  "page": 2,
  "pageSize": 25,
  "totalCount": 132,
  "totalPages": 6,
  "hasNext": true,
  "hasPrevious": true
}
```

Cursor response example:

```json
{
  "items": [],
  "nextCursor": "opaque-token",
  "previousCursor": "opaque-token",
  "hasNext": true
}
```

### 21.1. Offset UI

Offset pagination suits interfaces with page numbers, first/last buttons, and direct page jumps. When total count is unavailable, UIs can display Next/Previous controls.

### 21.2. Cursor UI

Cursor pagination suits "Load more" buttons, infinite scroll, and feeds. Clients hold the opaque token and send it back for the next slice.

### 21.3. Empty Pages

An empty result can mean zero matching records or a page number past the end. APIs should keep semantics distinct so clients display appropriate states.

### 21.4. Changing Page Size

If a client changes page size mid-cursor session, the existing cursor may remain valid while returning a different number of items. The query contract must clarify whether cursors bind to page size.

## 22. Testing Ordering and Pagination

Tests must cover comparator semantics and multi-page traversal behavior.

Key test cases:

1. Ascending and descending sorts across numbers, strings, and dates.
2. Multi-key ordering with multiple records tying on primary keys.
3. Unique tie-breakers establishing a total order.
4. Nulls first and nulls last.
5. Collation, case, and accent sensitivity.
6. Sorting by expressions and aggregates.
7. First, middle, last, and out-of-range offsets.
8. Minimum, maximum, and invalid limits.
9. Zero-based vs. one-based page numbering per contract.
10. Keyset pagination with multi-dimensional keys.
11. Malformed, tampered, expired, or cross-query cursors.
12. Insertions, deletions, and updates between page requests.
13. Snapshot consistency and concurrent updates.
14. Count queries matching filter and grouping semantics.
15. SQL dialect differences for null ordering and pagination.
16. Authorization enforced prior to pagination.
17. Query plans and performance with suitable indexes.
18. Distributed data across multiple shards.

### 22.1. Property Tests

Given a fixed dataset and total order, verify that:

- Sorted output is non-decreasing or non-increasing under the comparator.
- Every record appears exactly once when concatenating all pages over a fixed snapshot.
- Pages neither overlap nor skip records.
- Total item count across pages matches total matching rows when exact counting applies.
- Cursors resume immediately after the prior page's final key.

### 22.2. Testing Duplicate Key Data

Do not test solely with unique sort keys. Create multiple records sharing the same `createdAt`, name, or priority to verify that tie-breakers actually take effect.

### 22.3. Testing Concurrent Data Changes

Insert and delete records between page requests to confirm documented semantics: best-effort traversal, keyset behavior, or snapshot consistency.

## 23. Common Design Pitfalls

| Mistake | Consequence | Remedy |
|---|---|---|
| Paginating without ordering | Unstable pages, duplicates, or skipped records | Require deterministic ordering |
| Sorting by non-unique keys | Undefined order among tied rows | Add a unique tie-breaker |
| Sorting after limit | Pages do not reflect global order | Filter, sort, then paginate |
| Leaving null ordering unspecified | Results differ across database dialects | Declare null policy explicitly |
| Leaving collation unspecified | String order varies across environments | Pick collation/locale explicitly |
| Deep offsets | Slow queries scanning and discarding rows | Use keyset/cursor when suitable |
| Cursors holding only primary key | Cannot pinpoint position in multi-key sorts | Store all sort keys and tie-breakers |
| Cursors unbound to query | Tokens usable across wrong filters/sorts | Embed query fingerprint and signature |
| Count using different filters | Metadata mismatches returned rows | Share predicate and appropriate snapshot |
| Mandatory count on every query | Unnecessary overhead | Support `hasNext` or optional totals |
| Client sending raw sort columns | Injection or unauthorized field access | Resolve via allowlist/schema |
| Authorization after pagination | Data leaks or underfilled pages | Enforce permissions before sort/page |
| Ignoring concurrent changes | Traversal skips or duplicates items | Use snapshots or document consistency |

## 24. Design Principles for Ordering and Pagination in a DSL

When building a query DSL, apply these principles:

1. **Define ordering explicitly.** Each key specifies expression, direction, null policy, and collation where needed.
2. **Support multiple keys.** Define key precedence and per-key directions.
3. **Ensure total order when paginating.** Add a unique tie-breaker or reject non-deterministic cursor queries.
4. **Never assume natural order.** Without `orderBy`, result order is unstable.
5. **Place pagination after filtering and ordering.** With grouping, apply over groups per published semantics.
6. **Choose an appropriate pagination strategy.** Offset for random page jumps; keyset/cursor for sequential traversal at scale.
7. **Bound page size.** Define clear defaults, minimums, and maximums.
8. **Design secure cursors.** Include all sort keys, tie-breakers, and query identity; verify signatures/versions.
9. **Define count semantics.** Count must match filters, groups, and snapshot when accuracy is required.
10. **Handle concurrent mutations.** Pick best-effort, keyset, or snapshot consistency per requirements.
11. **Preserve cross-target portability.** Standardize null ordering, collation, and dialect translations.
12. **Leverage indexes.** Consider composite filter/order indexes and execution plans.
13. **Enforce authorization before pagination.** Never let pagination leak restricted records.
14. **Test tied keys and edge cases.** Cover cursors, nulls, changing data, and multiple shards.

## 25. Conclusion

Ordering defines the sequence of a result set; pagination selects slices of that sequence for incremental retrieval. In a query DSL, both features must be modeled together because pagination is reliable only when ordering has clear, stable semantics.

For simple queries, offset/limit is intuitive and supports arbitrary page jumps. For large datasets or sequential traversal, keyset/cursor pagination is typically more efficient and resilient to position shifts. Either way, you need unique tie-breakers, null/collation rules, query-bound cursors, bounded page sizes, and clear semantics under concurrent mutations.

When the compiler or runtime translates a query DSL into SQL or distributed backends, it must preserve logical order, bind parameters safely, enforce authorization before pagination, and leverage appropriate indexes. A sound design makes results predictable, APIs ergonomic, and queries resilient as data grows.
