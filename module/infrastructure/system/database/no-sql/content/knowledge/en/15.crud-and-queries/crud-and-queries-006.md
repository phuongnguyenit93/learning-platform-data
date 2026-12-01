# Range, Prefix, and Sort-Order Queries

In a NoSQL application, a requirement like "fetch the 20 newest orders whose code starts with `ORD-2026-` and whose total falls within a range" combines three problems: **range filtering**, **prefix matching**, and **sort-order specification**. The syntax looks short, yet correctness depends on data types, comparison bounds, collation, indexes, and pagination strategy.

MongoDB lets you filter across multiple fields and build compound indexes. DynamoDB centers on partition keys and sort keys; Cassandra relies on partition keys and clustering keys. The same business question may require **different data models** on each engine.

This lesson uses MongoDB/mongosh as the main illustration and contrasts it with DynamoDB and Cassandra. Technical examples assume a test environment and normalized schemas; exact guarantees depend on engine version, topology, and configuration.

## 1. Sample dataset

Suppose an `orders` collection in a multi-tenant system:

~~~javascript
db.orders.insertMany([
  {
    _id: "ord-101",
    tenantId: "shop-17",
    orderCodeKey: "ORD-2026-0001",
    status: "CONFIRMED",
    totalMinor: NumberLong("250000"),
    createdAt: ISODate("2026-11-01T08:00:00Z")
  },
  {
    _id: "ord-102",
    tenantId: "shop-17",
    orderCodeKey: "ORD-2026-0002",
    status: "PENDING",
    totalMinor: NumberLong("450000"),
    createdAt: ISODate("2026-11-02T09:30:00Z")
  },
  {
    _id: "ord-103",
    tenantId: "shop-17",
    orderCodeKey: "ORD-2026-0003",
    status: "CONFIRMED",
    totalMinor: NumberLong("150000"),
    createdAt: ISODate("2026-11-02T09:30:00Z")
  },
  {
    _id: "ord-104",
    tenantId: "shop-17",
    orderCodeKey: "ORD-2025-0199",
    status: "CANCELLED",
    totalMinor: NumberLong("900000"),
    createdAt: ISODate("2026-11-04T10:00:00Z")
  },
  {
    _id: "ord-105",
    tenantId: "shop-42",
    orderCodeKey: "ORD-2026-0001",
    status: "CONFIRMED",
    totalMinor: NumberLong("300000"),
    createdAt: ISODate("2026-11-03T11:00:00Z")
  },
  {
    _id: "ord-106",
    tenantId: "shop-17",
    orderCodeKey: "ORD-2026-0004",
    status: "CONFIRMED",
    totalMinor: NumberLong("600000"),
    createdAt: ISODate("2026-11-05T08:00:00Z")
  }
]);
~~~

Field roles:

| Field | Type | Meaning |
|---|---|---|
| `_id` | string | Immutable technical ID, unique in the collection |
| `tenantId` | string | Data boundary and access-control scope |
| `orderCodeKey` | string | Normalized code for comparison and prefix search |
| `status` | string enum | Business status |
| `totalMinor` | BSON Int64 | Total amount in agreed smallest currency units |
| `createdAt` | BSON Date | Creation timestamp, stored in UTC |

Two orders in `shop-17` share `createdAt = 2026-11-02T09:30:00Z`. That detail highlights why a **tie-breaker key** is needed when sorting and paginating.

## 2. Ranges and comparison operators

MongoDB provides:

| Operator | Meaning | Bounds |
|---|---|---|
| `$gt` | Greater than | Exclusive |
| `$gte` | Greater than or equal to | Inclusive |
| `$lt` | Less than | Exclusive |
| `$lte` | Less than or equal to | Inclusive |
| `$eq` | Equal to | Single value |
| `$ne` | Not equal to | Watch out for missing fields |

Example for totals from **200,000 (inclusive) to under 500,000**:

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  totalMinor: {
    $gte: NumberLong("200000"),
    $lt: NumberLong("500000")
  }
});
~~~

In the sample data, `ord-101` and `ord-102` match. `ord-105` has 300,000 but belongs to another tenant, so it is excluded.

### State interval types explicitly

In mathematical notation:

- `[a,b]`: includes both endpoints.
- `(a,b)`: excludes both endpoints.
- `[a,b)`: includes lower bound, excludes upper bound.
- `(a,b]`: excludes lower bound, includes upper bound.

Correspondingly:

~~~javascript
// Closed interval [a,b]
{ value: { $gte: a, $lte: b } }

// Open interval (a,b)
{ value: { $gt: a, $lt: b } }

// Half-open interval [a,b)
{ value: { $gte: a, $lt: b } }

// Half-open interval (a,b]
{ value: { $gt: a, $lte: b } }
~~~

The API must specify clearly which bounds are inclusive. If a user submits `minPrice > maxPrice`, return a contract error or apply a documented policy rather than producing unpredictable results.

## 3. Time ranges: prefer `[start, end)`

Find orders created on November 2, 2026 **in UTC**:

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  createdAt: {
    $gte: ISODate("2026-11-02T00:00:00Z"),
    $lt: ISODate("2026-11-03T00:00:00Z")
  }
});
~~~

Using the start of the next day as an exclusive upper bound is better than writing `23:59:59`, because timestamps may include milliseconds or finer precision. Adjacent day intervals never overlap:

~~~text
Nov 02: [2026-11-02T00:00Z, 2026-11-03T00:00Z)
Nov 03: [2026-11-03T00:00Z, 2026-11-04T00:00Z)
~~~

Exactly `00:00` on Nov 03 belongs only to the Nov 03 interval.

### Business day and time zones

"November 2 in Vietnam" is not UTC `00:00` to `00:00` the next day. In timezone `Asia/Ho_Chi_Minh` (UTC+07 on that example day), November 2, 2026 corresponds to:

~~~javascript
db.orders.find({
  createdAt: {
    $gte: ISODate("2026-11-01T17:00:00Z"),
    $lt: ISODate("2026-11-02T17:00:00Z")
  }
});
~~~

Applications should use a date-time library backed by a timezone database to compute day boundaries **in the business timezone**, then convert them to UTC. For timezones with daylight saving time, a calendar day can be 23 or 25 hours long: blindly adding 24 hours to a UTC timestamp is not always right.

Distinguish `createdAt`, `paidAt`, `fulfilledAt`, `eventTime`, and `ingestedAt`; each answers a different temporal question.

## 4. Data types are part of the range predicate

Three values that look alike:

~~~javascript
{ totalMinor: NumberLong("100000") }
{ totalMinor: "100000" }
{ totalMinor: 100000 }
~~~

do not share the same BSON type. Strings are not treated as integers during filtering and sorting; MongoDB applies BSON type comparison rules and type bracketing.

If some records store monetary amounts as strings, numeric range queries can miss or misbehave. Contracts must pick a stable type, such as BSON Int64 for `totalMinor`, and migrate legacy data.

### Numeric ranges and currency

Never compare `100 USD` and `100 VND` using only the `amount` field. If a collection holds multiple currencies, filter by currency or convert using business rules with an explicit exchange-rate timestamp.

### Null and missing

A document missing `totalMinor` is not equivalent to one with `totalMinor: null` or `totalMinor: 0`. Never coerce missing to 0 unless specified by the contract. For monetary data, validation should usually require the field with the proper type.

## 5. String range queries are not numeric comparisons

Suppose codes are:

~~~text
INV-2
INV-10
INV-100
INV-9
~~~

Lexicographic string sorting puts `INV-10` before `INV-2`. If you want numeric ascending order:

- Store a numeric `sequenceNumber`; or
- Zero-pad numbers to a fixed width: `INV-0002`, `INV-0010`; or
- Choose a collation with numeric ordering if supported by engine/query/index.

Never assume values that "look like numbers" automatically sort like numbers.

## 6. Prefix queries have different meanings

"Prefix search" can mean:

1. The entire field **starts** with a string: `ORD-2026-0001` starts with `ORD-2026-`.
2. A **token/word** inside text starts with a string: word-level autocomplete; may require a search index.
3. A **composite sort key** starts with a component such as `ORDER#2026#`.
4. Matching a string **anywhere inside**: that is substring/contains, not prefix.

Example:

~~~text
Prefix = "ORD-2026-"

Matches:
  ORD-2026-0001
  ORD-2026-0002

Does not match:
  ORD-2025-0199
  X-ORD-2026-0001
~~~

Clarify the exact API meaning before choosing operators and indexes.

## 7. MongoDB: start-anchored regex

One way to match prefixes:

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  orderCodeKey: { $regex: "^ORD-2026-" }
});
~~~

The `^` anchor matches **start of string**. An unanchored regex:

~~~javascript
{ orderCodeKey: { $regex: "ORD-2026-" } }
~~~

can match strings containing `ORD-2026-` in the middle, violating the prefix requirement.

### Regex and B-tree indexes

For a case-sensitive regex anchored at the start with a simple literal prefix, MongoDB can leverage an appropriate index to bound the scan range. Still, effectiveness depends on:

- Whether the regex is truly a literal prefix or contains broad patterns.
- Collation and index structure.
- Prefix selectivity.
- Other equality fields such as `tenantId`.
- Result count and requested sort.

Comparison examples:

| Regex | Meaning | Notes |
|---|---|---|
| `^ORD-2026-` | Starts with literal prefix | Can use index bounds |
| `ORD-2026-` | Contains anywhere | No longer a prefix |
| `.*2026` | Arbitrary characters before 2026 | Usually cannot use prefix index bounds |
| `^ORD-.*A` | Short prefix then broad pattern | Can scan many candidates |
| `^ord-` with `i` | Case-insensitive | Not automatically equivalent to standard index bounds |

**Never guess index usage; inspect `explain` on real data.**

## 8. Normalizing codes for consistent prefixes

If producers store `ord-2026-0001`, `ORD-2026-0001`, and ` Ord-2026-0001 ` inconsistently, a case-sensitive regex on the raw value will miss records or return erratic results.

One design stores:

~~~javascript
{
  orderCode: "ord-2026-0001",
  orderCodeKey: "ORD-2026-0001"
}
~~~

`orderCode` is for display; `orderCodeKey` is normalized for searching and uniqueness. The normalization contract should specify:

- Trim or preserve leading/trailing whitespace?
- Case folding/uppercasing under which locale?
- Are Unicode characters and diacritics allowed?
- Are hyphens or spaces treated as equivalent?
- How is existing data handled if the normalization algorithm changes version?

Never mechanically apply ASCII SKU rules to human names, email addresses, or Vietnamese words.

## 9. Escaping literal regex input

If a client enters prefix `AB.12`, the `.` in regex means any character. Query `^AB.12` could also match `ABX12`, violating a literal prefix search.

Metacharacters must be escaped before constructing a regex.

Conceptual Java example:

~~~java
import java.util.regex.Pattern;
import org.bson.Document;

public Document buildPrefixFilter(String prefixKey) {
    if (prefixKey == null || prefixKey.isBlank() ||
        prefixKey.length() > 40) {
        throw new IllegalArgumentException("Invalid prefix");
    }

    return new Document("orderCodeKey",
        new Document("$regex", "^" + Pattern.quote(prefixKey)));
}
~~~

Verify how your stack's driver/server interprets regex escaping. If business keys contain only `A-Z`, `0-9`, and `-`, allowlist validation can simplify this. Never allow clients to supply arbitrary regexes when the API promises only prefix search.

Beyond escaping, enforce prefix length limits, page size caps, query timeouts, and allowlisted fields/operators. **Escaping does not replace resource protection or tenant authorization.**

## 10. String-range prefixes: only when comparison order is known

For a controlled ASCII alphabet with known ordering, a prefix can be converted into a lexicographic range.

Example prefix `ORD-2026-`:

~~~text
Lower inclusive: "ORD-2026-"
Upper exclusive: "ORD-2026."
~~~

`.` immediately follows `-` in ASCII order, so under simple binary ordering, strings starting with `ORD-2026-` fall inside this interval.

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  orderCodeKey: {
    $gte: "ORD-2026-",
    $lt: "ORD-2026."
  }
});
~~~

**This is a conditional example**, not a universal upper-bound algorithm for all prefixes. To use it broadly, specify:

1. Collation and BSON types used.
2. Permitted alphabet.
3. How the next upper bound after the prefix is derived.
4. Edge case when the last character is at its maximum code value.
5. Unicode normalization and code-point/byte comparison behavior.
6. Whether results remain valid if query and index use different collations.

Never blindly "increment the last character by 1" for arbitrary Unicode or natural languages. For complex requirements, an anchored literal regex or dedicated search index is safer and clearer.

## 11. String collation

Collation controls string comparison and sorting in engines that support it. Human names require linguistic rules; normalized business keys usually need predictable ordering under a simple convention.

Example sorting display names:

~~~javascript
db.customers.find({
  tenantId: "shop-17"
})
.sort({ displayName: 1, _id: 1 })
.collation({ locale: "vi", strength: 2 });
~~~

An index supporting a collated sort must match the query's collation. **Regexes in MongoDB are not collation-aware in the same way as standard comparisons**; a case-insensitive index does not automatically accelerate a regex with the `i` flag. For business codes, a normalized key field is easier to control.

Collation affects diacritics, case sensitivity, and numeric ordering. It is **part of the query contract**, not merely a presentation setting.

## 12. Sorting in MongoDB

Newest orders first:

~~~javascript
db.orders.find({
  tenantId: "shop-17"
})
.sort({ createdAt: -1 })
.limit(20);
~~~

In `sort`:

- `1`: ascending.
- `-1`: descending.

However, `createdAt` can collide; two Orders with identical timestamps have no guaranteed relative order when sorting by timestamp alone.

### Tie-breaker keys create total order

~~~javascript
db.orders.find({
  tenantId: "shop-17"
})
.sort({
  createdAt: -1,
  _id: -1
})
.limit(20);
~~~

When timestamps tie, `_id` breaks the tie. In the sample data, `ord-102` and `ord-103` share the same timestamp: sorting `_id` descending places `ord-103` before `ord-102`.

Tie-breaker keys should be stable and unique within the result set. Deterministic ordering prevents skipped or duplicated items on equal timestamps during pagination.

## 13. Business-order sorting vs alphabetical sorting

Suppose you want to display statuses in order:

~~~text
PENDING -> CONFIRMED -> CANCELLED
~~~

Sorting by `status: 1` follows string/collation order, not business priority. Options include:

- Storing a `statusPriority` field backed by a clear mapping contract.
- Computing priority from `status` in aggregation.
- Building a dedicated read model if queried heavily.

If you store derived priority, keep it synchronized whenever `status` changes. Never silently rely on the alphabetical order of enum names.

## 14. Sorting by an array field does not pick the matched element

Example:

~~~javascript
{
  variants: [
    { color: "red", priceMinor: 200000 },
    { color: "blue", priceMinor: 900000 }
  ]
}
~~~

A query filtering `"variants.color": "blue"` and sorting `"variants.priceMinor": 1` does not necessarily sort by the price of **the blue variant**. The engine picks array sort keys per direction rules, and the element driving the sort need not be the element that matched the filter.

If you need "lowest price among blue variants," compute the exact scalar over **the filtered blue variants** via aggregation or maintain a meaningful derived scalar field. Never infer element pairing from two separate dot paths.

## 15. Ranges on arrays and `$elemMatch`

Given document:

~~~javascript
{
  _id: "prod-1",
  scores: [1, 10]
}
~~~

Requirement: "the array contains **an element** between 4 and 7."

A naive query:

~~~javascript
db.products.find({
  scores: { $gte: 4, $lte: 7 }
});
~~~

can match because different elements satisfy each bound separately. To force a single element:

~~~javascript
db.products.find({
  scores: {
    $elemMatch: {
      $gte: 4,
      $lte: 7
    }
  }
});
~~~

`[1,10]` has no element in 4–7, so it does not match `$elemMatch`.

### Arrays of objects

~~~javascript
{
  offers: [
    { region: "HN", priceMinor: 300000 },
    { region: "HCM", priceMinor: 900000 }
  ]
}
~~~

Requirement: "has an offer in HCM priced under 500,000":

~~~javascript
db.products.find({
  offers: {
    $elemMatch: {
      region: "HCM",
      priceMinor: { $lt: 500000 }
    }
  }
});
~~~

Two separate dot-path predicates can match across two different objects. `$elemMatch` accurately expresses **the same array element**.

## 16. Combining filter, sort, projection, and limit

~~~javascript
db.orders.find(
  {
    tenantId: "shop-17",
    status: "CONFIRMED",
    createdAt: {
      $gte: ISODate("2026-11-01T00:00:00Z"),
      $lt: ISODate("2026-12-01T00:00:00Z")
    }
  },
  {
    _id: 1,
    orderCodeKey: 1,
    totalMinor: 1,
    createdAt: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Role of each part:

1. `find` filter selects matching documents.
2. Projection limits returned fields.
3. `sort` establishes order.
4. `limit` caps documents in the response.

`limit(20)` does not guarantee the database reads only 20 documents. Without a suitable index, the engine may scan and sort many candidates before taking the top 20.

Projection also does not replace access checks: returning fewer fields does not mean the caller is authorized to access the resource.

## 17. A query combining all three needs

Requirement:

> Fetch CONFIRMED orders for `shop-17` with codes starting with `ORD-2026-`, created from Nov 1 to before Nov 6, 2026, newest first, at most 20 orders.

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  status: "CONFIRMED",
  orderCodeKey: { $regex: "^ORD-2026-" },
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-11-06T00:00:00Z")
  }
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Each piece has its own contract:

- Tenant is a security boundary.
- Status is a business enum.
- Prefix is a normalized literal string.
- Time range is a half-open UTC interval.
- Sort includes an ID tie-breaker.
- Limit caps page size.

The query contains **multiple range-like predicates** (prefix and `createdAt` range), so no arbitrary single index is guaranteed to optimize both filtering and sorting simultaneously.

## 18. Compound indexes and field order

If you frequently query a tenant's orders chronologically:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  createdAt: -1,
  _id: -1
});
~~~

Query:

~~~javascript
db.orders.find({
  tenantId: "shop-17"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

can leverage index ordering under appropriate conditions.

Field order inside a compound index matters greatly:

~~~javascript
// Index A
{ tenantId: 1, status: 1, createdAt: -1, _id: -1 }

// Index B
{ createdAt: -1, tenantId: 1, status: 1, _id: -1 }
~~~

Both indexes contain the same fields yet offer different filtering/sorting capabilities. Index A usually fits better when queries have equality on `tenantId` and `status` followed by chronological sort.

## 19. ESR: Equality, Sort, Range

A useful heuristic when designing MongoDB compound indexes:

1. **Equality:** fields matched by exact equality, e.g., `tenantId`, `status`.
2. **Sort:** fields defining sort order, e.g., `createdAt`, `_id`.
3. **Range:** fields constrained by ranges, e.g., `totalMinor`.

Example index:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1,
  totalMinor: 1
});
~~~

Query:

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  status: "CONFIRMED",
  totalMinor: {
    $gte: NumberLong("200000"),
    $lt: NumberLong("700000")
  }
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

An ESR-ordered index can deliver results in sort order without a large separate sort step. However, if the `totalMinor` range is highly selective, placing the range earlier can shrink the scanned entries.

An alternative index:

~~~javascript
{
  tenantId: 1,
  status: 1,
  totalMinor: 1,
  createdAt: -1,
  _id: -1
}
~~~

can narrow the range better, though it does not directly yield `createdAt` ordering across **the entire `totalMinor` range**. This is a trade-off between **candidate set size** and **sort cost**.

**ESR is a rule of thumb, not an optimality guarantee**. Measure via query plans and real workloads.

## 20. Prefix and sort can compete for the same index

Two candidates:

~~~javascript
// Focus on prefix
db.orders.createIndex({
  tenantId: 1,
  orderCodeKey: 1,
  createdAt: -1,
  _id: -1
});

// Focus on time
db.orders.createIndex({
  tenantId: 1,
  createdAt: -1,
  _id: -1,
  orderCodeKey: 1
});
~~~

When a prefix spans many distinct `orderCodeKey` values, the first index does not directly supply global `createdAt` ordering. The second index favors time sorting yet may examine many candidates to filter the prefix.

Questions to answer:

- Is the prefix long or short?
- Is the date window narrow or wide?
- How many orders does a tenant have?
- Is page size 20 or 10,000?
- Is default sort by time or by code?
- Which query carries the bulk of traffic?
- How much write overhead does an extra index add?

You may need **two indexes for two distinct access patterns** rather than one giant compound index.

## 21. Using `explain` to inspect execution plans

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  status: "CONFIRMED",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z")
  }
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
~~~

Useful metrics to check:

| Metric | Meaning |
|---|---|
| `winningPlan` | Selected execution plan |
| `IXSCAN` | Index entry scan |
| `COLLSCAN` | Collection scan |
| `FETCH` | Source document retrieval |
| `SORT` | Sort step not fully satisfied by index order |
| `nReturned` | Documents returned |
| `totalKeysExamined` | Index entries examined |
| `totalDocsExamined` | Documents examined |
| `executionTimeMillis` | Reported test execution time |

Stage names and formats can vary across versions/query engines. An `IXSCAN` scanning millions of keys for one result is not inherently good; a `COLLSCAN` on a tiny collection can be reasonable.

Never look at only one metric. Measure p95/p99 latency, concurrent load, index write count, and data skew on large tenants.

## 22. Resource-heavy sorts and top-k

If a query pulls hundreds of thousands of documents and sorts on an unindexed field, it can consume heavy resources and cause significant latency.

Typical mitigations:

- Restrict by tenant and equality predicates.
- Bound date windows per business needs.
- Index common filter and sort paths.
- Cap `limit` and query execution time.
- Project only required fields.
- Avoid sorting on arrays or complex expressions when a well-defined scalar field can be stored.
- Monitor execution stats and query latency.

You cannot assume `limit(20)` means every query reads only 20 items.

## 23. Offset pagination with `skip`

~~~javascript
const pageSize = 20;
const pageNumber = 3;

db.orders.find({
  tenantId: "shop-17"
})
.sort({ createdAt: -1, _id: -1 })
.skip((pageNumber - 1) * pageSize)
.limit(pageSize);
~~~

This is easy to implement and supports jumping to page N. However, large offsets force the engine to walk past many prior results, and inserts/deletes between requests can shift positions.

For example, a user views page 1, then a new order is inserted at the top. `skip(20)` on page 2 can repeat an order already shown on page 1.

For large histories or infinite scrolling, **keyset/cursor pagination** is usually preferable.

## 24. Keyset pagination: using the sort tuple as cursor

With descending sort:

~~~javascript
{ createdAt: -1, _id: -1 }
~~~

and the last document of the previous page being:

~~~javascript
{
  _id: "ord-103",
  createdAt: ISODate("2026-11-02T09:30:00Z")
}
~~~

the next page requires:

\[
createdAt < cursorDate
\;\lor\;
(createdAt = cursorDate \land \_id < cursorId)
\]

Query:

~~~javascript
const cursorDate = ISODate("2026-11-02T09:30:00Z");
const cursorId = "ord-103";

db.orders.find({
  tenantId: "shop-17",
  $or: [
    { createdAt: { $lt: cursorDate } },
    {
      createdAt: cursorDate,
      _id: { $lt: cursorId }
    }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

In the sample data, `ord-102` shares the cursor's timestamp with a smaller ID, so it appears on the next page.

For **ascending** sorts, switch to `$gt` on aligned components. For mixed ascending/descending sorts across fields, construct predicates matching **each field's individual direction**.

### Cursor ID types

The sample data uses string `_id`. If the database uses `ObjectId`, the cursor must preserve and deserialize back to BSON `ObjectId` properly. Never mix strings and `ObjectId`s just because they display similarly.

## 25. Keyset pagination must preserve original filters

Suppose page 1 filters:

~~~javascript
{
  tenantId: "shop-17",
  status: "CONFIRMED",
  orderCodeKey: { $regex: "^ORD-2026-" },
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
}
~~~

The next page must **keep all of those conditions** and add the cursor predicate:

~~~javascript
const start = ISODate("2026-11-01T00:00:00Z");
const end = ISODate("2026-12-01T00:00:00Z");
const cursorDate = ISODate("2026-11-02T09:30:00Z");
const cursorId = "ord-103";

db.orders.find({
  tenantId: "shop-17",
  status: "CONFIRMED",
  orderCodeKey: { $regex: "^ORD-2026-" },
  createdAt: { $gte: start, $lt: end },
  $or: [
    { createdAt: { $lt: cursorDate } },
    {
      createdAt: cursorDate,
      _id: { $lt: cursorId }
    }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Cursors must be built from the last document returned on the previous page. If a client changes filters while reusing an old cursor, results lose consistency. APIs can embed a filter fingerprint inside the cursor token.

### Cursors are untrusted client data

Clients can tamper with tokens. To protect integrity, encrypt/sign tokens per server policy and validate tenant, sort, filter, version, and expiry. A cursor **never grants access permissions**; every page still requires authentication and authorization.

## 26. Keyset pagination does not automatically create an immutable snapshot

Keyset walks along the sort tuple position, so if data mutates:

- A new order created ahead of the cursor does not retroactively insert into already-viewed pages.
- A deleted order disappears from subsequent pages.
- An order changing status can enter or leave the filter.
- An updated sort field can shift a document's position.
- Reads across replicas may vary in freshness.

If business logic requires a frozen point-in-time view for an entire report, design an explicit snapshot/cutoff policy and matching read consistency rather than relying on cursors alone.

For order listings, `createdAt` should be immutable by contract to minimize positional churn.

## 27. Prefix and keyset pagination by code

When sorting ascending by code then ID:

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  orderCodeKey: { $regex: "^ORD-2026-" }
})
.sort({ orderCodeKey: 1, _id: 1 })
.limit(20);
~~~

The next page uses cursor `(orderCodeKey, _id)`:

~~~javascript
const cursorCode = "ORD-2026-0002";
const cursorId = "ord-102";

db.orders.find({
  tenantId: "shop-17",
  orderCodeKey: { $regex: "^ORD-2026-" },
  $or: [
    { orderCodeKey: { $gt: cursorCode } },
    {
      orderCodeKey: cursorCode,
      _id: { $gt: cursorId }
    }
  ]
})
.sort({ orderCodeKey: 1, _id: 1 })
.limit(20);
~~~

Sort, comparison, cursor, and index must share the same collation and normalized data. If `orderCodeKey` is unique within a tenant, ID is theoretically unnecessary as a tie-breaker in the current set, yet keeping it makes the contract explicit.

## 28. DynamoDB: Query centered on primary keys

DynamoDB `Query` requires a **partition key equality** condition; if a sort key exists, you can apply supported sort key conditions including comparisons, `BETWEEN`, and `begins_with`.

Illustrative key design:

~~~text
PK = TENANT#shop-17
SK = ORDER#2026-11-02T09:30:00Z#ord-102

status = CONFIRMED
totalMinor = 450000
~~~

Conceptual key condition:

~~~text
PK = :tenant AND begins_with(SK, :prefix)

:tenant = "TENANT#shop-17"
:prefix = "ORDER#2026-11-"
~~~

Only items in the selected partition whose sort key starts with the prefix are queried.

### Ranges on the sort key

If timestamps are encoded in standard lexicographically comparable ISO format, sort keys support time-range queries. Keep in mind:

- `BETWEEN` in DynamoDB is inclusive on both ends.
- `begins_with` applies to the sort key in `KeyConditionExpression` per API rules.
- `Query` reads directly within a matching partition/index; querying by status or customer may require a GSI or separate projection.
- `FilterExpression` filters after reading items matching the key condition; it does not turn a non-key field into an efficient key range.
- DynamoDB `Query` returns items ordered by sort key and can reverse direction via `ScanIndexForward`.

DynamoDB paginates via `LastEvaluatedKey`. With `FilterExpression`, `Limit` applies to items evaluated by `Query`, so a page can return **fewer items than `Limit`**, or even zero items while still returning `LastEvaluatedKey`. Consumers must follow the token per contract.

Never port MongoDB `skip(10000)` logic directly to DynamoDB assuming an equivalent API.

## 29. Cassandra: partitioning and clustering

Cassandra optimizes queries around the primary key, composed of **partition key** and **clustering columns**.

Example table serving a tenant's orders for a given day:

~~~sql
CREATE TABLE orders_by_tenant_day (
    tenant_id text,
    order_day date,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY ((tenant_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

Query:

~~~sql
SELECT order_id, created_at, status, total_minor
FROM orders_by_tenant_day
WHERE tenant_id = 'shop-17'
  AND order_day = '2026-11-02'
  AND created_at >= '2026-11-02T00:00:00Z'
  AND created_at < '2026-11-03T00:00:00Z';
~~~

Meaning:

- Partition is identified by `(tenant_id, order_day)`.
- Clustering keys follow the configured ordering.
- Ranges generally fit clustering columns when the query satisfies key constraints.
- `ORDER BY` in Cassandra is not an arbitrary sort on any field.
- Querying across multiple days may require reading and merging multiple partitions or designing a dedicated query table.

Prefix search on an arbitrary string does not work like MongoDB's anchored regex + B-tree. Consider key design, search indexes, or separate query tables. Never use `ALLOW FILTERING` as a blanket fix for queries misaligned with key design without understanding scan scope and cost.

## 30. Comparing the three NoSQL query approaches

| Need | MongoDB | DynamoDB | Cassandra |
|---|---|---|---|
| Date range filter | `$gte`/`$lt` on BSON Date | Range on sort key in `Query` | Range on clustering column under key rules |
| Prefix filter | Anchored regex or conditioned lexical range | `begins_with` on sort key | Depends on key/index/search model |
| Sort by arbitrary field | `sort`, index-assisted if aligned | Mainly sort key within one `Query` | Mainly clustering order within partition |
| Compound sort | Multiple fields and compound indexes | Encode ordering into sort key/index | Clustering columns by design |
| Offset pagination | `skip`/`limit` with deep-page cost | No MongoDB offset equivalent | Driver paging state |
| Cursor pagination | Sort tuple + filter cursor | `LastEvaluatedKey` | Paging state and CQL keys |
| Optimization | Query planner + indexes | PK/SK + GSIs per access pattern | Partition/clustering + query-first tables |

This is an orientation table, not a substitute for version-specific API documentation.

## 31. Building safe queries in Java/Spring Data MongoDB

Example API:

~~~http
GET /orders?from=2026-11-01&toExclusive=2026-12-01&codePrefix=ORD-2026-&limit=20
~~~

The application must parse dates in the business timezone into UTC `Instant`s, normalize the prefix, validate ranges, and cap page size.

~~~java
import java.time.Instant;
import java.util.regex.Pattern;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

public Query buildSearch(
        String authenticatedTenantId,
        Instant fromInclusive,
        Instant toExclusive,
        String prefixKey,
        int limit) {

    if (!fromInclusive.isBefore(toExclusive)) {
        throw new IllegalArgumentException("Invalid time range");
    }
    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }

    Query query = new Query();
    query.addCriteria(
        Criteria.where("tenantId").is(authenticatedTenantId)
    );
    query.addCriteria(
        Criteria.where("createdAt")
            .gte(fromInclusive)
            .lt(toExclusive)
    );

    if (prefixKey != null && !prefixKey.isBlank()) {
        if (prefixKey.length() > 40) {
            throw new IllegalArgumentException("Prefix too long");
        }
        query.addCriteria(
            Criteria.where("orderCodeKey")
                .regex("^" + Pattern.quote(prefixKey))
        );
    }

    query.with(Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("_id")
    ));
    query.limit(limit);
    return query;
}
~~~

This illustrates query construction without a full controller/repository, BSON mapping, or cursor strategy. Verify library version, regex escaping behavior, and concrete ID types.

**Never trust `tenantId` from client parameters unless the caller is authorized to pick tenants**; take it from the verified authentication/authorization context. Never accept raw filter objects, raw operators, or arbitrary sort fields from clients; enforce allowlists.

## 32. API contracts for time ranges

An API like:

~~~http
GET /orders?startDate=2026-11-01&endDate=2026-11-30
~~~

is ambiguous: is `endDate` inclusive, in which timezone, and against which date field? A clearer contract:

~~~text
createdFrom:        ISO 8601 instant, inclusive
createdBefore:      ISO 8601 instant, exclusive
businessTimeZone:   supplied or defined by tenant
defaultSort:        createdAt desc, id desc
maxPageSize:        100
~~~

If calendar dates are accepted instead of Instants, the server must convert **day starts in the business timezone** to UTC, accounting for 23/25-hour local days.

The API contract should also state maximum range span, pagination mode, cursor expiry, inverted bounds behavior, and default status filters.

## 33. Security and resource limits

A very short prefix like `"A"` can match millions of codes. A multi-year range filter can also be overly broad. Limits to consider:

- Minimum/maximum prefix length if permitted by business rules.
- Escaping regex inputs and forbidding arbitrary user patterns.
- Bounding time-window span and page size.
- Query timeouts/`maxTimeMS` or resource caps.
- Mandatory tenant scoping, even when IDs are random UUIDs.
- Allowlisting sort fields and directions.
- Query rate limiting if endpoints are abused.
- Never exposing sensitive data merely because a projection includes it.
- Tracking slow queries, broad scans, and large-tenant hotspots.

A syntactically valid query can still overload the cluster or leak data if scoping is omitted.

## 34. Practice exercises

### Exercise A — Total amount range

Find `shop-17` orders from 250,000 (inclusive) to under 600,000:

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  totalMinor: {
    $gte: NumberLong("250000"),
    $lt: NumberLong("600000")
  }
});
~~~

Sample results include `ord-101`, `ord-102`; `ord-106` at 600,000 is excluded by the open upper bound.

### Exercise B — Order code prefix

Find codes starting with `ORD-2026-`:

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  orderCodeKey: { $regex: "^ORD-2026-" }
});
~~~

Explain why omitting `^` changes the semantics, and why inputs containing `.` must be escaped.

### Exercise C — Two identical timestamps

Sort descending by `createdAt` then `_id`:

~~~javascript
db.orders.find({
  tenantId: "shop-17"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Explain why `ord-102` and `ord-103` have deterministic order once the ID tie-breaker is added.

### Exercise D — Keyset after a cursor

Previous page cursor is `(2026-11-02T09:30Z, ord-103)`. Fetch the next page:

~~~javascript
db.orders.find({
  tenantId: "shop-17",
  $or: [
    {
      createdAt: {
        $lt: ISODate("2026-11-02T09:30:00Z")
      }
    },
    {
      createdAt: ISODate("2026-11-02T09:30:00Z"),
      _id: { $lt: "ord-103" }
    }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Why would using only `createdAt < cursorDate` skip `ord-102`?

### Exercise E — Array range

`scores = [1,10]`. Requirement: one element between 4 and 7:

~~~javascript
db.products.find({
  scores: {
    $elemMatch: {
      $gte: 4,
      $lte: 7
    }
  }
});
~~~

`[1,10]` does not match because no element falls in that interval.

### Exercise F — Compound index

Two queries:

~~~javascript
// Query 1: newest PENDING list
db.orders.find({
  tenantId: "shop-17",
  status: "PENDING"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);

// Query 2: high-value orders
db.orders.find({
  tenantId: "shop-17",
  totalMinor: { $gte: NumberLong("1000000") }
})
.sort({ totalMinor: -1, _id: -1 })
.limit(20);
~~~

Discuss why an index `(tenantId,status,createdAt,_id)` fits Query 1 better than Query 2. Query 2 may need another index; inspect the query planner rather than guessing from field names.

### Exercise G — DynamoDB missing access pattern

A table has only `PK = orderId` and no GSI. You need the 20 newest Orders for a tenant. Can you `Query` efficiently directly by tenant/time?

Not with this primary key alone. You need keys/indexes/projections designed for tenant and time, or accept scanning which is unsuitable at scale.

### Exercise H — Cassandra multi-day queries

A table has partition key `(tenantId, orderDay)`. Does a single query to one partition automatically return the 20 newest orders across 30 days?

No; it covers only the chosen day partition. You must query/merge multiple partitions or design a better-suited query table.

## 35. Pre-implementation design checklist

1. Identify filtered fields and exact BSON types.
2. Specify open/closed bounds, units, and timezones.
3. Choose prefix semantics: whole-field start, token start, or substring.
4. Normalize codes and escape literal inputs when using regex.
5. Define sort fields, directions, and a unique tie-breaker key.
6. Choose offset or keyset pagination based on scale and UX.
7. Preserve filters across pages; protect cursor tokens if needed.
8. Define consistency expectations when data mutates between pages.
9. Design indexes and partition/sort keys around the engine's access patterns.
10. Measure query plans, candidate counts, sort stages, and p95/p99 latency.
11. Test missing/null values, mixed BSON types, arrays, and Unicode/collation.
12. Enforce tenant authorization, field allowlists, and load limits.
13. Document the query contract so readers and writers agree.
14. Test day boundaries, tied timestamps, special prefixes, and large datasets.

A query decision record might look like:

~~~yaml
query: ListTenantOrders
owner: OrderService
filters:
  tenantId: "from authenticated context"
  status: "optional enum"
  createdAt:
    start: inclusive
    end: exclusive
    type: utc-instant
  orderCodeKey:
    type: literal-normalized-prefix
sort:
  - { field: createdAt, direction: desc }
  - { field: _id, direction: desc }
pagination:
  type: keyset
  pageSizeMax: 100
  cursorFields: [createdAt, _id]
consistency:
  fixedSnapshot: false
indexes:
  candidates:
    - [tenantId, status, createdAt, _id]
    - [tenantId, orderCodeKey]
security:
  tenantScopeRequired: true
  fieldAllowlist: true
~~~

This YAML only documents the contract; it is not executable MongoDB/DynamoDB config. Indexes and constraints must be deployed and benchmarked on the real system.

## 36. Conclusion

**Range queries** need the right data types, units, and inclusive/exclusive bounds. **Prefix queries** require clarifying whole-field vs token search, normalization and collation, regex escaping, and index efficiency. **Sorting** requires directions, tie-breaker keys, and pagination that preserves predictable order.

In NoSQL, query design is also data design: MongoDB optimizes via compound indexes and its query planner; DynamoDB leans heavily on partition/sort keys; Cassandra relies on partitioning and clustering. Never assume every engine can sort or filter efficiently on arbitrary fields.

A reliable sequence is **define semantics → write accurate filters → establish deterministic ordering → align keys/indexes with access patterns → measure performance → enforce concurrency, pagination, and authorization controls**. Followed thoroughly, range, prefix, and sort become a query contract that is both business-accurate and operable at real scale.
