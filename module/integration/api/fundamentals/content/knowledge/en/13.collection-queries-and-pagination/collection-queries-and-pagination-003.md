# Defining Multi-Field Sorting and Stable Default Ordering

When an API returns a list of orders, many integrators ask: **"Which record comes first?"** If the contract does not answer clearly, the same request can yield different results across calls, across replicas, or between two pages. That breaks user interfaces, data synchronization, testing, pagination, and business reconciliation.

Suppose a client requests:

~~~http
GET /v1/orders?status=confirmed&limit=3 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

The backend may return any three orders if the query lacks a **well-defined order**. If the client fetches the next page with offset, records sharing the same creation time can swap positions and appear duplicated or skipped. Simply stating "sorted by newest creation date" is also insufficient, because multiple orders can share the exact same `createdAt` value.

This lesson belongs to the chapter **Designing Queries, Collections, and Pagination** of the **INTEGRATION_API_FUNDAMENTALS** module. Its focus is treating sorting as part of the **communication contract between systems**, covering multi-field syntax, sort direction, tie-breaking rules, handling special values, integration with filters and pagination, plus compatibility, reliability, security, and performance.

Learning outcomes:

1. Specify a multi-field sort accurately in priority order.
2. Design a deterministic default order independent of physical database storage order.
3. Distinguish **stable ordering at a point in time** from **consistency when data mutates between calls**.
4. Combine sorting, filtering, and pagination without unintended data loss or duplication.
5. Design cursors, sort field bounds, indexes, and edge cases.
6. Publish and test sorting rules as a public contract.

## 1. Why Is a List Without `ORDER BY` Dangerous?

A collection endpoint:

~~~text
GET /v1/orders
~~~

does not automatically guarantee record order. If the backend runs SQL:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE status = 'confirmed'
LIMIT 20;
~~~

then **without an `ORDER BY` clause**, the database engine makes no commitment to return rows by primary key, insertion order, or creation time. Execution plans, chosen indexes, partitioning, and database upgrades can all alter observed ordering.

Even if results "usually appear ordered by creation date" in a test environment, that never becomes a contract guarantee.

### Three Practical Risks

- **Jumping UI rows:** users refresh a list and orders matching the same filter swap places without an obvious business change.
- **Duplicate or missing pagination items:** page 1 and page 2 fail to partition a set in a consistent order.
- **Hard-to-reconcile syncs:** clients paginate across multiple pages and cannot tell whether every ID has been processed.

A well-defined sort mitigates these issues, though continuous data changes require additional handling. The following sections distinguish those two layers of guarantees.

## 2. Defining Multi-Field Sort Syntax in the API

A straightforward convention is a `sort` query parameter with comma-separated fields, where a `-` prefix denotes descending order.

~~~text
GET /v1/orders?sort=-createdAt
GET /v1/orders?sort=priority,-createdAt
GET /v1/orders?sort=customerName,-totalAmountMinor
~~~

In **this lesson's illustrative convention**:

- `sort=field` means **ascending** by `field`.
- `sort=-field` means **descending** by `field`.
- Terms apply **from left to right**; earlier items have higher priority.
- Field names are case-sensitive and must belong to an allowlist.
- When the client omits `sort`, the server applies the **published default**.
- If requested keys do not fully determine order, the server appends a **unique tie-breaker key**.

Example:

~~~http
GET /v1/orders?status=confirmed&sort=priority,-createdAt&limit=20 HTTP/1.1
Accept: application/json
~~~

Meaning:

1. Filter `confirmed` orders per permissions and query predicates.
2. Sort by `priority` **ascending** (e.g., `1` is highest priority).
3. When `priority` ties, sort by `createdAt` **descending**.
4. If both still tie, apply the tie-breaker, such as `id` **descending**.
5. Finally, limit to 20 items for the page.

The `sort` syntax above is an **API design choice**, not a mandatory universal HTTP sorting syntax. Other APIs may use `orderBy`, repeated parameters, or JSON; never guess when integrating.

### Recommended Convention Table

| Topic | Published Rule | Example |
| --- | --- | --- |
| Multi-field syntax | Comma-separated list | `sort=priority,-createdAt` |
| Default direction of a field | No `-` prefix means ASC | `sort=priority` |
| Descending direction | Leading `-` before field name | `sort=-createdAt` |
| Priority | Left to right | `priority` before `createdAt` |
| Endpoint default | `createdAt DESC, id DESC` | Omitting `sort` |
| Tie-breaking | Append `id DESC` if no unique key is already in sort | `sort=priority,-createdAt` effectively appends `-id` |
| Field names | Only allowlisted names, exact case | `createdAt`, not `CreatedAt` |
| Duplicate fields | Reject as invalid request | `sort=priority,-priority` |
| Unsupported fields | `400` error with stable code | `sort=internalCost` |
| Maximum fields | Explicit limit, e.g., 3 client-specified fields | Prevents overly expensive queries |
| Empty parameter | Reject `sort=` per illustrative convention | Distinct from omitting `sort` |

Invalid-input handling must be implemented consistently. Never have one service ignore unknown fields while another silently falls back to default, because the client may assume a requested order was applied when it was not.

## 3. Multi-Field Sorting Is Left-to-Right Tuple Comparison

Consider orders within the same organization, where smaller `priority` means higher importance:

| ID | Priority | CreatedAt (UTC) | Total Amount |
| --- | ---: | --- | ---: |
| `ord_901` | 1 | `2026-11-27T10:00:00Z` | 450.000 |
| `ord_906` | 1 | `2026-11-27T09:00:00Z` | 900.000 |
| `ord_902` | 2 | `2026-11-27T12:00:00Z` | 150.000 |
| `ord_903` | 2 | `2026-11-27T12:00:00Z` | 210.000 |
| `ord_904` | 2 | `2026-11-27T08:00:00Z` | 100.000 |

With:

~~~text
sort=priority,-createdAt
~~~

and default tie-breaker `-id`, the effective order is:

~~~text
priority ASC → createdAt DESC → id DESC
~~~

Result:

| Position | ID | Why Here? |
| ---: | --- | --- |
| 1 | `ord_901` | `priority = 1`, created later than `ord_906` |
| 2 | `ord_906` | `priority = 1` |
| 3 | `ord_903` | `priority = 2`, same `createdAt` as `ord_902` but higher ID per key rule |
| 4 | `ord_902` | `priority = 2`, same timestamp, lower ID |
| 5 | `ord_904` | `priority = 2`, created earlier |

Switching to `sort=-createdAt,priority` yields a different order because **`createdAt` becomes the highest-priority key**. Two sort strings are not equivalent merely because they use the same set of fields.

### Lexicographic Tuple Comparison

Think of each order as carrying a tuple of keys:

~~~text
(priority, createdAt, id)
~~~

The server compares the first key; only on a tie does it compare the second key; and so forth until a difference is found. ASC/DESC direction applies **independently** to each key.

Never interpret `sort=priority,-createdAt` as "sort by priority and createdAt separately and merge," nor as "compute a combined priority score" unless the contract explicitly defines such a formula.

## 4. Default Order Must Be Explicit and Independent of Storage Origin

A good API publishes an ordering when the client **omits `sort`**. For example:

~~~text
GET /v1/orders

Default order:
createdAt DESC, id DESC
~~~

In SQL:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

Here `created_at` is non-null and `id` is unique within the queried set. For an **unchanged** dataset and identical comparison rules, these two keys uniquely determine the order of every record.

### Why Is `createdAt DESC` Alone Insufficient?

Two orders can be created within the same instant at the system's timestamp resolution:

~~~text
ord_902: createdAt = 2026-11-27T12:00:00Z
ord_903: createdAt = 2026-11-27T12:00:00Z
~~~

Sorting solely by `createdAt DESC` leaves their relative order **undefined**. The database might return `ord_902` first on page 1 yet `ord_903` first on page 2, depending on the query plan.

Adding a unique key:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

resolves timestamp ties within a fixed dataset.

**IDs do not need to encode time.** If `id` is a UUID or opaque string, its lexicographic order is still a valid tie-breaker as long as comparison rules are consistently defined. Never advertise random IDs as "newer order" merely because some IDs sort earlier in string comparison.

### A "Stable Sort Algorithm" Does Not Replace a Tie-Breaker

A library may use a *stable* sort algorithm (preserving relative input order when comparison keys are equal). However, if the input order from the database is **non-deterministic**, a stable algorithm still fails to produce a repeatable **total order**.

The API-level guarantee should be: **records are ordered by a key tuple sufficient to determine total order**, not merely "the backend uses a stable sort."

### Uniqueness Scope of the Tie-Breaker

If `id` is unique only per tenant or per project, ensure queries are already scoped to that tenant/project before using `id` as a tie-breaker. If an API aggregates data across tenants (e.g., an admin account), it may need a composite unique key like `(tenantId, id)` or a globally unique ID. Never choose a tie-breaker based on a uniqueness assumption that does not hold for the collection scope.

## 5. When the Client Specifies `sort`, the Server Must Still Break Ties

An often-overlooked flaw: the default order is stable, yet **client-specified sorts are unstable**.

~~~text
GET /v1/orders?sort=priority
~~~

If hundreds of orders share `priority = 1`, ordering among them remains undefined when sorting only by `priority`. Therefore adopt the policy:

> Every valid sort is extended into a fully deterministic order via a published unique key.

Under the illustrative contract:

~~~text
Client sends:    sort=priority
Effective order: priority ASC, id DESC

Client sends:    sort=priority,-createdAt
Effective order: priority ASC, createdAt DESC, id DESC

Client sends:    sort=-createdAt
Effective order: createdAt DESC, id DESC

Client sends:    sort=id
Effective order: id ASC
~~~

If the client already specified `id`, the server **does not append** a conflicting `id DESC`. If another key combination is provably unique, appending may be unnecessary, though having a **fixed tie-breaking rule** is simpler and easier to test.

### Must the Tie-Breaker Appear in the Query String?

Not necessarily. The API can append `id DESC` automatically and document it. However, to aid debugging, the response may disclose:

~~~json
{
  "sort": {
    "requested": ["priority", "-createdAt"],
    "effective": ["priority", "-createdAt", "-id"]
  }
}
~~~

This is **contract-optional metadata**, not an HTTP requirement. If the API uses cursors, it must keep the effective key tuple consistent across pages, including the implicit tie-breaker.

## 6. Stable Default Order Does Not Mean Immutable Pages

**Two concepts must be separated**:

1. **Deterministic ordering:** given the same dataset, filters, comparison rules, and sort keys, the resulting order is identical.
2. **Snapshot consistency:** pages in a pagination sequence observe a dataset at the same logical state or defined snapshot.

Adding `id` as a tie-breaker satisfies the first. It **does not guarantee** the second while orders are continuously created, deleted, or updated.

Example:

~~~text
At t0, default createdAt DESC, id DESC:
[A, B, C, D, E, F]

Client fetches page 1, limit=3:
[A, B, C]

At t1, a new order X arrives with a newer createdAt than A:
[X, A, B, C, D, E, F]

Client fetches page 2 with offset=3:
[C, D, E]
~~~

Result: **C is duplicated** even though each individual query has a completely deterministic `ORDER BY`. The cause is that **the dataset changed between requests**, not a missing tie-breaker.

Cursor/keyset pagination can avoid some shifts caused by prepended inserts, yet if records change sort keys or are deleted, expectations must still be defined. To "observe the exact same set" across pages, consider snapshots, watermarks, dataset versions, or dedicated export mechanisms.

## 7. Combining Filtering, Sorting, and Pagination in Proper Logical Order

A collection query typically follows these logical steps:

~~~mermaid
flowchart TD
    A["Accessible dataset"] --> B["Apply permissions and tenant scope"]
    B --> C["Apply client filters"]
    C --> D["Sort by effective key list"]
    D --> E["Select page via offset or cursor"]
    E --> F["Build response + pagination metadata"]
~~~

Example:

~~~http
GET /v1/orders?status=confirmed&customerId=cus_104&sort=-createdAt&limit=20 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

The server must determine **which data the caller is authorized to view**, filter by `status` and `customerId`, and then sort and paginate within the remaining set.

Avoid:

- Taking 20 arbitrary rows first and then sorting them in memory.
- Paginating first and filtering client-side, resulting in unpredictable page counts.
- Using `sort` as a way to bypass tenant filters or access control.
- Returning a requested sort field without actually sorting by it.

### Sorting Differs from Filtering

~~~text
?status=confirmed&sort=-createdAt
~~~

`status=confirmed` selects **which records qualify**; `sort=-createdAt` decides **which records come first**. Parameter order in the URI does not alter the precedence of these two operations.

If a client wants "the highest-value order among confirmed orders," the correct flow filters `confirmed` first, then applies `sort=-totalAmountMinor` and takes page 1. Sorting an unfiltered page does not satisfy the requirement.

### Total Count Does Not Determine Order

The response may provide `totalCount` if supported by the API, but that number does not replace sorting rules. On large datasets, counting can be costly and vary over time; clarify whether `totalCount` is exact at a point in time, approximate, or omitted.

## 8. Offset Pagination: Requires `ORDER BY` and Understanding Its Limits

An API may allow:

~~~text
GET /v1/orders?sort=-createdAt&limit=20&offset=0
GET /v1/orders?sort=-createdAt&limit=20&offset=20
~~~

Each request applies the effective sort:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

### What Must Be Published

- Default and maximum `limit`, e.g., default `20`, max `100`.
- Whether `offset` starts at `0` or follows another convention.
- Effective ordering when `sort` is omitted.
- That `offset` is a positional count after **filtering and sorting**, not an ID.
- That filters and sort must stay constant while paging through the same query.
- Behavior when `offset` exceeds the result set: typically an empty page, not a 404 error on the collection resource.

### Limitations on Continuously Written Data

Offset is a position in the **list at query time**, not a pointer anchored to a record. Inserts, deletes, and sort-key updates shift positions, causing duplicates or skipped records across pages.

Large offsets can also force the database to scan/skip many rows depending on the execution plan and indexes. For large lists read sequentially or for data syncing, cursor/keyset pagination is often worth considering.

**Never claim that adding `id` to `ORDER BY` fixes all offset pagination issues.** It only eliminates ordering ambiguity among tied keys in a fixed dataset.

## 9. Keyset/Cursor Pagination Depends Tightly on Sort Keys

With the default order:

~~~text
createdAt DESC, id DESC
~~~

a cursor can record **the key tuple of the last item on the page**. Suppose page 1 ends at:

~~~json
{
  "createdAt": "2026-11-27T10:00:00Z",
  "id": "ord_901"
}
~~~

To fetch items **after** this position under the same sort, the logical predicate is:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND id < :last_id
       )
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

Because both fields sort **descending**, smaller values appear after the cursor. The example assumes `created_at` is non-null, `id` is unique, and comparison rules are identical across calls.

### Why Must Both Timestamp and ID Be Saved?

If the cursor stored only `createdAt`:

~~~text
createdAt = 2026-11-27T10:00:00Z
~~~

and multiple orders shared that timestamp, `created_at < :last_created_at` would skip **orders with the same timestamp not yet returned on the previous page**. Using `<=` could instead return earlier orders again. The `id` tie-breaker establishes an exact boundary.

### Response Example Using an Opaque Cursor

~~~http
GET /v1/orders?status=confirmed&sort=-createdAt&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {
      "id": "ord_903",
      "createdAt": "2026-11-27T12:00:00Z",
      "status": "confirmed"
    },
    {
      "id": "ord_902",
      "createdAt": "2026-11-27T12:00:00Z",
      "status": "confirmed"
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "cur_opaque_example_1"
  }
}
~~~

The client fetches the next page:

~~~http
GET /v1/orders?status=confirmed&sort=-createdAt&limit=2&cursor=cur_opaque_example_1 HTTP/1.1
~~~

`cur_opaque_example_1` is only an **illustrative placeholder**, not a cursor encoding algorithm. The API should generate real cursors with appropriate payload and integrity protection, and never require clients to derive key tuples from received IDs.

### What Should a Cursor Bind To?

A cursor may carry or reference:

- Cursor schema/format version.
- **Effective** sort tuple, including tie-breaker keys.
- Last-page key values and NULL handling rules.
- Filters, tenant/permission scope, or a corresponding query fingerprint.
- Snapshot/watermark if the API supports cross-page consistency.
- Expiration time and comparison-algorithm version where needed.

Everything does not have to be embedded verbatim in the query parameter. A cursor can be a signed token or map to server-side state. If using Base64, **Base64 is not security encryption**; decoded contents remain readable. If sensitive data must be kept confidential, choose a suitable mechanism—such as authenticated encryption or a server-side reference token—alongside integrity verification.

**Never trust client-modified cursors.** If a client alters key values, tenant, or filters, the server must detect or prevent escaping the authorized data scope.

## 10. Cursors with Multiple Fields and Mixed Directions

With effective sort:

~~~text
priority ASC, createdAt DESC, id DESC
~~~

a cursor after an order having:

~~~text
lastPriority   = 2
lastCreatedAt  = 2026-11-27T12:00:00Z
lastId         = ord_902
~~~

has the left-to-right continuation predicate:

~~~sql
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
       priority > :last_priority
       OR (
            priority = :last_priority
            AND created_at < :last_created_at
          )
       OR (
            priority = :last_priority
            AND created_at = :last_created_at
            AND id < :last_id
          )
  )
ORDER BY priority ASC, created_at DESC, id DESC
LIMIT :page_size;
~~~

This assumes `priority` and `created_at` are **NOT NULL**, `id` is unique, and types/indexes match. Comparison direction depends on **each field's ASC or DESC**:

- ASC: larger values come later.
- DESC: smaller values come later.
- Check the second field only when the first field is equal.
- Check the ID key only when all preceding fields are equal.

You cannot mechanically apply a simple predicate like `createdAt < lastCreatedAt` to every sort, especially with mixed ASC/DESC, NULLs, non-trivial collations, or computed sort keys.

### Combining with NULL Values

When sorting on nullable fields, the keyset predicate must handle the **NULL group** explicitly, typically via an auxiliary ordering term or dedicated branch. Never simply use `field > :lastValue` when `lastValue IS NULL`, because SQL NULL comparisons do not behave like ordinary numbers or strings.

If the API supports many complex sorts, consider using a thoroughly tested keyset query builder or **restricting which sorts support cursor pagination**. Do not advertise "cursors work with every sort" unless the implementation actually guarantees it.

## 11. NULLs, Missing Fields, and Empty Values Need Explicit Ordering

An orders table may have `shippedAt = NULL` for unshipped orders. If allowing:

~~~text
sort=shippedAt
sort=-shippedAt
~~~

the API must state whether **NULLs appear first or last** in each direction. Default NULL ordering in SQL varies across databases and query types; do not rely on database accidents.

A consistent policy might be:

> NULL values appear last in both ascending and descending sorts; records with equal values or both NULL break ties by `id DESC`.

Example SQL on databases supporting that syntax:

~~~sql
ORDER BY shipped_at ASC NULLS LAST, id DESC;
~~~

~~~sql
ORDER BY shipped_at DESC NULLS LAST, id DESC;
~~~

`NULLS LAST` syntax is not supported identically across all databases; a `CASE` expression or alternative formulation may be needed. The API must commit to **observable behavior**, not a specific SQL syntax.

### Distinguishing Cases

| Value | Identical in Sorting? | Decision Required |
| --- | --- | --- |
| `null` | Indicates absence of value on a nullable field | NULL first/last |
| Absent field in JSON | Not always equivalent to NULL in underlying data | Schema and projection |
| Empty string `""` | A string of length 0 | Position in collation, whether accepted |
| Whitespace `" "` | Distinct from empty string | Whether trimmed before sorting |
| `0` | Valid number, not null | Numeric sorting |
| String `"0"` | String type | Collation/string sort if schema allows |

Never silently "fill NULL with 0" for amounts or dates just to simplify sorting if doing so alters business meaning.

### Honest JSON Responses

If the API returns `shippedAt: null` for unshipped orders, the sort contract must reflect that value's semantics. If the API hides a field based on permissions, allowing sorting on that hidden field can leak information indirectly; review authorization policies for sort keys as well.

## 12. Unicode Strings, Case, Diacritics, and Collation Affect Ordering

Sorting by `customerName` can be trickier than sorting integers.

~~~text
An
Án
anh
Bình
binh
Đạt
dat
~~~

Ordering depends on:

- Code-point/byte comparison vs. linguistic collation rules.
- Case sensitivity.
- Vietnamese diacritic sensitivity.
- Unicode NFC/NFD normalization.
- Trimming leading/trailing spaces or special characters.
- Unicode/ICU version or database collation.
- Tie-breaking when collation treats two distinct strings as equal.

There is no single "universally right" alphabetical order across languages. For lists displayed to Vietnamese users, Vietnamese collation may fit. For integration APIs needing stable cursors, document or rigorously test comparison behavior and **always break ties with a unique ID**.

### Display Order vs. Identity

Two names `An` and `an` may compare equal under a case-insensitive collation, yet belong to two distinct customers with different IDs. Thus:

~~~text
sort=customerName
→ customerName by chosen collation, then id DESC
~~~

Never treat name equality under sorting as proof two resources are the same. Similarly, an unaccented search key must not replace an identity key.

### Changing Collation Can Be Breaking

If the backend switches from byte comparison to locale-aware collation, record order can change even though the JSON schema stays unchanged. Old cursors may point to boundaries that no longer mean the same thing. This is a contract change in **ordering semantics**, potentially requiring new cursor versions, expiring old cursors, or a migration period.

## 13. Timestamps, Monetary Amounts, Enums, and Computed Fields

### Timestamps

For `createdAt`:

- Compare by **actual instant in time**, not locale-formatted display strings.
- Specify precision (seconds, milliseconds, microseconds...) and never assume timestamps are unique.
- Normalize timezones in storage/comparison (typically UTC) and represent timestamps clearly.
- If data only has local calendar dates, define timezone/date semantics before comparing.
- Break ties using `id` or another unique key.

For example, `2026-11-27T10:00:00Z` and `2026-11-27T17:00:00+07:00` represent the **same instant**, and must not be treated as distinct points in time merely due to string differences.

### Monetary Amounts and Decimals

~~~text
"100" < "20"  (can hold under string comparison)
100   > 20    (holds under numeric comparison)
~~~

If `totalAmountMinor` is an integer in minor currency units, sort numerically. If monetary amounts are decimals, use an accurate numeric type; never convert to strings and sort lexicographically.

In multi-currency lists, `sort=totalAmountMinor` may **have no direct economic comparison meaning** without conversion. The contract must clarify whether sorting uses raw numbers, per-currency grouping, or converted values at a defined exchange rate.

### Status Enums and Business Priority

Statuses such as:

~~~text
draft
confirmed
fulfilled
cancelled
~~~

do not inherently have a business order matching alphabetical order. If the API supports `sort=status`, define whether it sorts alphabetically by enum name or by a business-defined priority order. For `priority`, state clearly whether `1` is higher or lower than `3` so clients do not misinterpret.

### Computed Values and Volatile Data

Sorting by `estimatedDeliveryTime`, `stockAvailable`, or `riskScore` can be expensive and change rapidly. A record may shift positions across pages because **its sort key was recomputed**. If permitted, document data freshness, query limits, and consistency guarantees; if keyset pagination cannot be guaranteed, disallow cursors for that sort.

## 14. Sorting and Performance: Every Field Has a Cost

Letting clients sort by any arbitrary attribute can cause:

- Large in-memory or on-disk sorts.
- Inability to use indexes matching both `WHERE` and `ORDER BY`.
- Multi-table JOINs just to fetch a sort value.
- Expensive locale/expression collations that cannot use standard indexes.
- Rapid latency spikes under large offsets.
- System-wide load if clients deliberately issue expensive sorts.

Example for a common query:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

An index to consider (illustrative syntax for some databases):

~~~sql
CREATE INDEX orders_tenant_status_created_id_idx
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

Indexes must be chosen based on **real queries**, selectivity, database version, data size, and write amplification. This is neither a promise that the index above is always optimal nor a mandate to create an index for every possible sort combination.

### Limiting the Sort Surface

A practical contract might restrict:

- At most **3 client-specified sort fields**.
- Only published fields, e.g., `createdAt`, `priority`, `totalAmountMinor`, `id`.
- No sorting on arrays, JSON blobs, secret fields, or unsupported expressions.
- Appropriate query timeouts and rate limits for load protection.
- Bounded `limit` and refusing deep offsets if performance does not scale.
- Monitoring latency metrics and execution plans for common sorts.

Intentional restrictions are far better than advertising "sort on any field" while only a few perform acceptably.

## 15. Security: Never Interpolate Raw Sort Names into SQL

A dangerous mistake when handling `sort` is treating client input as a SQL fragment:

~~~python
# Wrong example, never use in production:
query = "SELECT * FROM orders ORDER BY " + user_sort
~~~

Even when query filter values are parameter-bound, column names and ASC/DESC directions **cannot be bound as ordinary data values** in most SQL drivers. Concatenating `sort` directly into SQL risks SQL injection, query errors, or executing expensive expressions.

### Using an Allowlist and Fixed Mapping

~~~python
SORT_COLUMNS = {
    "createdAt": "created_at",
    "priority": "priority",
    "totalAmountMinor": "total_amount_minor",
    "id": "id",
}

def parse_sort(raw: str | None):
    if raw is None:
        return [("createdAt", "DESC"), ("id", "DESC")]

    if not raw:
        raise ValueError("INVALID_SORT")

    tokens = raw.split(",")
    if len(tokens) > 3:
        raise ValueError("TOO_MANY_SORT_FIELDS")

    result = []
    seen = set()
    for token in tokens:
        if not token:
            raise ValueError("INVALID_SORT")

        descending = token.startswith("-")
        field = token[1:] if descending else token
        if field not in SORT_COLUMNS or field in seen:
            raise ValueError("INVALID_SORT_FIELD")

        seen.add(field)
        result.append((field, "DESC" if descending else "ASC"))

    if "id" not in seen:
        result.append(("id", "DESC"))

    return result

def order_by_sql(parsed_sort):
    # These fragments are built solely from trusted mappings and fixed ASC/DESC.
    return ", ".join(
        SORT_COLUMNS[field] + " " + direction
        for field, direction in parsed_sort
    )
~~~

Examples:

~~~python
assert order_by_sql(parse_sort("priority,-createdAt")) == (
    "priority ASC, created_at DESC, id DESC"
)

assert order_by_sql(parse_sort(None)) == (
    "created_at DESC, id DESC"
)
~~~

This is **illustrative parser and `ORDER BY` construction code**, not a complete query executor. Production queries must still bind `tenantId`, `status`, `limit`, and other values, while enforcing valid types and field bounds.

### Protecting Data via Permissions

A column may exist in the database yet must not be exposed as a sort key if the caller is unauthorized to learn it. For instance, `fraudRiskScore` or `internalMargin` could be inferred relatively from result order even if omitted from the response body.

Sort permissions must align with data access policies. Tenant filters and resource authorization must run **before sorting and pagination**. Nor should a cursor ever reopen another tenant's dataset.

## 16. Error Contract for Invalid Sort Parameters

An API must decide how to respond when the client sends:

~~~text
?sort=unknownField
?sort=createdAt,createdAt
?sort=-createdAt,
?sort=
?sort=createdAt,-id,priority,totalAmountMinor
~~~

Under the illustrative convention, the server **rejects invalid requests** rather than silently ignoring unsupported fields.

~~~http
GET /v1/orders?sort=unknownField HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-sort",
  "title": "Invalid sort parameter",
  "status": 400,
  "code": "INVALID_SORT_FIELD",
  "detail": "The sort field is not supported.",
  "allowedFields": [
    "createdAt",
    "priority",
    "totalAmountMinor",
    "id"
  ]
}
~~~

`code` and `allowedFields` are API-defined extensions, not mandatory Problem Details members. Never return sensitive internal column names or SQL in errors. Another API may use `422` if consistent with its validation policy; what matters is that clients can distinguish request errors from transient server overload.

### Invalid Cursor Differs from Invalid Sort

If a client changes sort/filter while reusing an old cursor:

~~~text
Page 1: ?status=confirmed&sort=-createdAt&limit=20
Page 2: ?status=cancelled&sort=priority&cursor=<cursor-from-page-1>
~~~

the server should reject it or follow an explicit contract check rather than applying an incompatible cursor to a new query.

Depending on design, `400 Bad Request` fits malformed/mismatched cursors, while expired cursors can use `400` or another **consistently published** status. Do not assume `410 Gone` is mandatory for all expired cursors; it is an API choice when fitting resource semantics.

## 17. Paginating Over Mutating Data: Choosing Guarantees

An orders API rarely has an immutable list: users create, modify, and cancel orders while clients page through.

| Guarantee Level | Meaning | Limitations |
| --- | --- | --- |
| Default order + unique tie-breaker | Same data, same sort, same order | Does not prevent shifts over time |
| Offset pagination | Easy to jump to page N | Prone to duplicates/skips on inserts/deletes before offset |
| Keyset/cursor pagination | Navigates by key boundaries, often efficient for long lists | Mutating sort keys can still cause duplicates/skips |
| Snapshot/watermark | Reads a defined logical state or cutoff timestamp | Requires infrastructure/cost to store or query historical state |
| Export job | Produces an export with an ID and finalized cutoff | No longer an immediate synchronous response |

### Inserting New Records

With a cursor sorted by `createdAt DESC, id DESC`, a new record with a timestamp newer than the first position usually lands **before the cursor** and does not enter subsequent pages. This avoids offset-shift duplication, though the new record **will not appear in the ongoing traversal** either. That may be the desired behavior: the client starts a fresh load later.

### Updating Sort Keys

If an order on a later page has its `priority` raised so it moves before the cursor, the client may miss it while continuing forward. If a previously returned order has its priority lowered so it moves past the cursor, it may appear again. Cursors do not turn a mutable list into a snapshot.

### Snapshots and Replica Consistency

If a workflow requires **zero duplicates and zero omissions over a finalized dataset**, consider:

- Querying a backend-maintained snapshot or historical data store.
- A well-defined time/version watermark paired with rules for post-cutoff mutations.
- An export job producing an immutable output resource that is easy to download and reconcile.
- Synchronization built on an event log or change feed instead of paging a mutable list.

A condition `createdAt <= watermark` **does not guarantee a complete snapshot** if older records can still be updated/deleted or backfilled with past timestamps. Clearly define when and how the dataset is frozen.

## 18. Sorting Across Multiple Services and Replicas

Sometimes a list merges data from multiple sources: orders across warehouses, branches, or regions.

~~~mermaid
flowchart LR
    A["Client"] --> G["Collection API"]
    G --> S1["Region A"]
    G --> S2["Region B"]
    G --> S3["Region C"]
    S1 --> M["Merge using shared comparator"]
    S2 --> M
    S3 --> M
    M --> R["Sorted result + page"]
~~~

If each region uses a different collation, timezone, or timestamp precision, simply concatenating pre-sorted lists from each source is not enough to form a correct global order.

The federated merge contract must specify:

- A uniform comparator across all fields.
- Shared data types and precision, especially for timestamps and numbers.
- A unique tie-breaker **across the entire merged set**.
- How enough elements are fetched from each source to select the global top-N, rather than taking N arbitrary rows per source.
- Policy when one source temporarily fails: fail the entire request or return explicitly flagged partial data?
- Cursors encoding per-source positions or a suitable global continuation strategy.

**Never return `200 OK` as if results were complete when a region was omitted without a partial-result contract.** If partial success is supported, publish status semantics, missing-data metadata, and continuation behavior.

### Breaking Ties When IDs Are Not Globally Unique

If both region A and region B have an order `ord_17`, `id` alone is insufficient as a tie-breaker. Use a global ID or a stable `(regionId, id)` tuple. If access permissions are scoped by region, enforce them consistently throughout sorting and pagination.

## 19. Documenting Sorting in OpenAPI and Integration Docs

An illustrative OpenAPI 3.0.3 excerpt:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

paths:
  /v1/orders:
    get:
      summary: List orders
      parameters:
        - in: query
          name: status
          required: false
          schema:
            type: string
        - in: query
          name: sort
          required: false
          description: >
            Comma-separated list of up to three fields.
            No prefix means ASC, - prefix means DESC.
            Allowed fields: createdAt, priority,
            totalAmountMinor, id.
            Default when omitted: -createdAt,-id.
            When sort omits id, server appends -id as tie-breaker.
            NULL values sort last in both directions for nullable fields.
          schema:
            type: string
          example: priority,-createdAt
        - in: query
          name: limit
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - in: query
          name: cursor
          required: false
          description: >
            Opaque cursor received from page.nextCursor.
            Must be reused only with the same filter and sort.
          schema:
            type: string
      responses:
        '200':
          description: Ordered and paginated list per contract
        '400':
          description: Invalid sort or cursor parameter
~~~

This is a **teaching excerpt**, lacking complete body schemas, authorization, and error contracts. In production docs, include request–response examples for multiple sorts, NULL rules, cursor expiration cases, and consistency under mutation.

### Documentation Should List Truly Sortable Fields

| Field | Type | Allowed Directions | Null Policy | Notes |
| --- | --- | --- | --- | --- |
| `createdAt` | Timestamp | ASC, DESC | Non-NULL | Compared by UTC instant |
| `priority` | Integer | ASC, DESC | NULLS LAST | Smaller number means higher priority |
| `totalAmountMinor` | Integer | ASC, DESC | Non-NULL | Minor currency unit, single currency or explicit rule |
| `id` | Opaque string | ASC, DESC | Non-NULL | Stable lexical order for tie-breaking |

If `customerName` is supported, also document collation/locale and cursor impact. Do not include `customerName` in sort examples unless the implementation has actually defined how it compares strings.

## 20. Contract Testing: Do Not Just Check That Results "Look Right"

Test suites must verify both **final ordering** and pagination across ties:

| Test Case | Input | What to Verify |
| --- | --- | --- |
| Omitting sort | `GET /orders` | Default `createdAt DESC, id DESC` |
| Single ascending field | `sort=priority` | `priority ASC`, tie-breaker `id DESC` |
| Single descending field | `sort=-createdAt` | Newest first, ID tie-breaker |
| Two mixed-direction fields | `sort=priority,-createdAt` | Accurate left-to-right comparison |
| Reordering sort fields | `sort=-createdAt,priority` | Produces distinct expected order |
| Multiple records sharing timestamp | Seed 10 orders with identical `createdAt` | No non-deterministic reordering on static data |
| Opaque ID strings | Seed non-sequential lookalike IDs | Consistent comparator, never assumes IDs encode dates |
| NULL fields | `sort=priority` with NULLs | NULLS LAST and ID tie-breaker |
| Unicode/locale strings | `sort=customerName` if supported | Published comparator/collation |
| Numeric vs. string | Values 2, 10, 100 | Numeric order, not lexical order |
| No matching records | Filter returning 0 rows | `200` with empty array per contract |
| Invalid sort | `sort=unknownField` | Structured error, not silently ignored |
| Duplicate sort | `sort=priority,-priority` | Error per chosen rule |
| Exceeding field count | 4 fields when max is 3 | Sort limit error |
| Mismatched cursor and sort | Cursor created from different sort | Rejected from semantically invalid continuation |
| Keyset across timestamp tie | Cursor after a row inside a tie group | Does not skip remaining tied rows |
| New insert during traversal | Page 1 then insert | Documented live pagination limitation |
| Priority updated between pages | Mutate sort key | Observed limitation or committed snapshot behavior |
| Multiple replicas | Query different replicas over same dataset | Same effective order |
| Tenant filter | Two tenant tokens | Never leaks records or unauthorized sort keys |
| Query performance | Large dataset, common sorts | Latency and resource usage meet SLO |

### Testing Order Using the Contract's Comparator

Do not check only item counts or HTTP `200`. Write tests seeding a small fixture **intentionally containing colliding keys**, then assert the returned ID list matches the exact expected sequence.

~~~python
# Illustrative fixture:
orders = [
    {"id": "ord_902", "priority": 2, "createdAt": 12},
    {"id": "ord_901", "priority": 1, "createdAt": 10},
    {"id": "ord_903", "priority": 2, "createdAt": 12},
    {"id": "ord_906", "priority": 1, "createdAt": 9},
]

# Under priority ASC, createdAt DESC, id DESC:
expected_ids = ["ord_901", "ord_906", "ord_903", "ord_902"]

# Real tests call the API, collect returned IDs in order,
# and assert equality with expected_ids; never check just status 200.
~~~

This fixture is small enough to verify by hand yet catches the exact **tie** scenario that a buggy query missing `id` overlooks.

## 21. When Is Changing Default Sort a Breaking Change?

Suppose an API defaulted to:

~~~text
-createdAt,-id
~~~

If later changed to:

~~~text
priority,-createdAt,-id
~~~

clients omitting `sort` can receive a **completely different initial list**. Even with an unchanged JSON schema, this can be a **behavioral breaking change** for dashboards, sync pipelines, automation bots, and consumers relying on the prior contract.

Similarly, the following can impact compatibility:

- Flipping ASC to DESC.
- Changing NULL placement from first to last.
- Changing collation or Unicode normalization.
- Changing numeric/timestamp units used as sort keys.
- Removing a supported sort field.
- Changing tie-breaking rules so cursors or pages yield different orders.
- Changing cursor structure without versioning or a transition period.
- Changing invalid-sort handling from error to silent ignore.

### Safer Rollout Practices

1. Document current behavior and which clients rely on it.
2. Add the new sort as an opt-in option first before changing defaults when possible.
3. Analyze impact on cursors, cache keys, and paginated outputs.
4. Publish an API version or migration plan when needed.
5. Keep tests for the old order during the support window.
6. Monitor errors, partner feedback, and request counts using the legacy mode.
7. Never change sort data/semantics implicitly just because the backend swapped databases.

Changing an internal index need not break the contract if **observed ordering remains identical**. Conversely, changing collation can break the contract even with no endpoint or DTO change.

## 22. Case Study: Order Lists for Sales and Warehouse Systems

**Business requirement:** The sales system needs to display confirmed orders by processing priority. The warehouse system needs to page through pending-shipment orders for sync; the list may update continuously.

### Chosen Contract

- Endpoint: `GET /v1/orders`.
- Filters: `status`, `customerId`, scoped to caller permissions.
- Default sort: `createdAt DESC, id DESC`.
- Supported sorts: `createdAt`, `priority`, `totalAmountMinor`, `id`.
- Syntax: `sort=priority,-createdAt`.
- Tie-breaker: `id DESC` when client omits ID.
- NULL for `priority`: always last.
- Page limit: default 20, max 100.
- Cursor: opaque, bound to effective filter and sort.
- Live pagination: ordering applies to data observed per request; **no full-list snapshot promised** unless the client uses the published export mechanism.
- Export job: provided when a finalized dataset is required for reconciliation.

### Order Display Flow

~~~mermaid
sequenceDiagram
    participant C as Sales UI
    participant A as Orders API
    C->>A: GET /orders?status=confirmed&sort=priority,-createdAt&limit=2
    A-->>C: 200 + data + nextCursor
    C->>A: GET ... same filter/sort + cursor
    A-->>C: 200 + next data
~~~

When displaying results, the UI preserves the chosen `sort` so users see why high-priority orders appear first; if sort keys update during browsing, the UI can prompt the user to refresh for the latest order.

### Sync Flow Requiring Zero Omissions

If the warehouse must guarantee **exporting the complete list as of a fixed cutoff**, do not assume repeated offset GETs over a mutating set suffice. Design:

~~~http
POST /v1/order-export-jobs HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "status": "confirmed",
  "sort": ["-createdAt", "-id"]
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-export-jobs/job_913
Content-Type: application/json

{
  "id": "job_913",
  "status": "queued"
}
~~~

When the job completes, the backend provides the file or output per schema and snapshot policy. This is **one architectural option** when reconciliation demands are strict; not every paginated API needs an export job.

Key takeaway from the case study: **pagination for live reading** and **consistent data export/sync** may require two distinct mechanisms.

## 23. Common Misconceptions

| Misconception | Why Wrong | Remediation |
| --- | --- | --- |
| "Without `ORDER BY`, the DB still returns by primary key" | SQL guarantees no unspecified order | Publish explicit `ORDER BY` |
| "Sorting by `createdAt` suffices because timestamps are always unique" | Timestamps collide under resolution limits or batch inserts | Add a unique tie-breaker |
| "A stable sort algorithm guarantees API order" | Input order can be non-deterministic | Establish total order with key tuple |
| "Field order in `sort` does not matter" | Priority runs left to right | Test reversing field order |
| "Adding `id` tie-breaker fixes all pagination problems" | Data can mutate between requests | Distinguish deterministic order from snapshots |
| "Offset 20 always means page 2 of an immutable set" | Inserts/deletes shift positions | Consider cursors or snapshots |
| "Cursor only needs to store `createdAt`" | Tied timestamps cause skips/duplicates | Store all sort keys, including ID |
| "ASC/DESC can share the same cursor comparison operator" | Predicate direction differs | Use direction-aware lexicographic predicate |
| "Default NULL ordering is identical across DBs" | Databases differ | Define `NULLS LAST`/`FIRST` explicitly |
| "Case-insensitive always means accent-insensitive" | Two separate rules | Publish exact collation |
| "Sorting money as strings equals numeric sorting" | Lexical order differs from numeric | Use proper numeric types |
| "Every DB column is safe to expose for sorting" | Leaks info and causes heavy queries | Permission-checked allowlists |
| "Binding a string in `ORDER BY` prevents SQL injection" | Identifiers/directions are not normal bound values | Fixed field-name mapping |
| "Base64 cursors are secret and tamper-proof" | Base64 is merely encoding | Sign/verify and protect sensitive data |
| "Changing default sort is a UI tweak that won't affect clients" | Ordering is part of API behavior | Evaluate as a breaking change |

## 24. Pre-Release Checklist for Sorted Queries

- [ ] Collection endpoint has a clearly documented **default order**.
- [ ] Every allowed sort has a **unique tie-breaker** sufficient for the dataset scope.
- [ ] Field syntax, `-` prefix, left-to-right priority, duplicate fields, and empty params are specified.
- [ ] Field/direction allowlists, max field count, page size, and load limits exist.
- [ ] Filters, permissions, and tenant scope apply before sorting and pagination.
- [ ] Value types and comparators are explicit: timestamps, numbers, enums, Unicode/collation.
- [ ] NULL, absent fields, empty strings, and special characters have consistent rules.
- [ ] Never assumes physical DB storage order, hash-map order, or upstream service order.
- [ ] Offset pagination documents its limitations under mutating data.
- [ ] Keyset cursors carry or preserve all keys needed to locate the page boundary.
- [ ] Cursors bind to sort/filter/tenant and include integrity protection, TTL, and versioning if needed.
- [ ] Does not advertise stable cursors when sort keys can mutate without stating limitations.
- [ ] Provides snapshot/export/change feed when zero-skip/zero-duplicate sync is required.
- [ ] Indexes and query plans are evaluated on realistic datasets, not tiny test tables.
- [ ] Never interpolates raw `sort` input into SQL; uses allowlist mapping and bound values.
- [ ] Contract tests cover timestamp ties, mixed directions, NULLs, cursors, mutating data, and multiple replicas.
- [ ] Compatibility impact is assessed before changing defaults, collation, tie-breakers, or cursor formats.
- [ ] Documentation/OpenAPI includes request–response examples and `INVALID_SORT` errors.

## 25. Self-Practice

**Scenario A.** An API uses `ORDER BY created_at DESC`; 50 records share the same timestamp. Dev tests always return one order, yet production occasionally reorders them. Explain why.

**Hint:** Records tied on `created_at` have no guaranteed order. Add a unique key such as `id DESC` with consistent comparator rules.

**Scenario B.** A client sends `sort=priority,-createdAt`. The server only sorts by `createdAt DESC` and lets the client prioritize `priority=1` records by filtering client-side. Does that satisfy the contract?

**Hint:** No. `priority` is the primary sort key; it must sort by `priority ASC` first, then `createdAt DESC` on ties.

**Scenario C.** A client fetches `limit=3&offset=0`, a new record is inserted, and it then fetches `offset=3`. One ID duplicates even though the backend uses `ORDER BY created_at DESC, id DESC`. Is this a tie-breaker bug?

**Hint:** Not necessarily. Offset shifts when data is inserted; deterministic ordering is not snapshot consistency.

**Scenario D.** A cursor for `createdAt DESC` saves only the last timestamp. The next page skips records sharing that timestamp. What must change?

**Hint:** Include `id` or another unique key in both the effective sort and the cursor, and use the corresponding lexicographic predicate.

**Scenario E.** Under `sort=priority,-createdAt` with tie-breaker `-id`, the cursor sits at priority 2, createdAt 12:00, ID `ord_902`. Does a record with priority 3 come after it?

**Hint:** Yes, because `priority ASC` is the highest-priority key. Within priority 2, earlier timestamps come after; when timestamps tie, smaller IDs come after.

**Scenario F.** A user sends `sort=internalCost`. The backend has that column but omits it from JSON. Should sorting on it be allowed?

**Hint:** Not by default. Ordering can leak values or cause load; sort fields must go through allowlists and permission policies.

**Scenario G.** Sorting by `customerName` changes order after an ICU upgrade, even though all IDs and creation dates stay unchanged. Is the data contract unchanged?

**Hint:** Ordering is contract behavior. Changing collation/comparators can be a breaking change, especially for existing cursors.

**Scenario H.** An API promises every record appears exactly once across multi-page traversal, yet sort keys can be updated at any time and there is no snapshot. Is that promise credible?

**Hint:** Unique tie-breakers and cursors alone cannot guarantee that. Either strictly constrain mutations or add snapshots/exports/change feeds with fitting consistency guarantees.

## Key Takeaways

**Multi-field sorting is a left-to-right prioritized comparison.** Each field has an explicit ASC/DESC direction; the **default order** must be published and include a **unique tie-breaker** to eliminate ambiguity within a dataset. NULLs, Unicode collations, timestamps, monetary values, and enums can all yield different outcomes unless fully specified in the contract.

**Deterministic ordering does not equal a snapshot.** When data changes between requests, offset can duplicate or skip records, and cursors also have limits if sort keys mutate. Reliable integration APIs design **filtering + sorting + pagination** together, govern cursors, secure sort fields, optimize queries, and manage compatibility when rules evolve. Only when these are explicit can clients browse lists, render views, and synchronize data without guessing about order.
