# Designing Filters with Explicit Operators, Data Types, and Condition Composition

An order management application needs to find **paid orders** created in November, with a value of **500,000 VND or more**, belonging to one of two warehouses. If an API merely states "supports `filter`," each consumer may interpret it differently: is a comma an **OR** or a literal string, are two repeated parameters **AND** or **OR**, is the end date inclusive of the full day, is `500000` an integer or a string, and how does case sensitivity work?

In that situation, the endpoint may still return `200 OK` and valid JSON, yet **the result set differs from the caller's intent**. Especially when combined with pagination, an ambiguous filter leads to skipped orders, skewed reports, or acting on the wrong resources.

This lesson belongs to the chapter **Designing Queries, Collections, and Pagination** of the **INTEGRATION_API_FUNDAMENTALS** module. In this module, an API is a **communication contract between systems**, spanning request–response, data representation, and HTTP through errors, security, reliability, performance, and compatibility. The focus here is designing filters as **a small query language with explicit syntax and semantics**, rather than an ad-hoc collection of parameters.

All examples use `GET /v1/orders`. Every URI, schema, status, limit, and error code below is merely **one illustrative contract option**, not a filter syntax standardized by default in HTTP.

## 1. Filters Are Truly Part of the Contract

Imagine the authorized tenant's order dataset consists of:

| Order | Status | `createdAt` (UTC) | `totalAmount` (VND) | Warehouse | Tag |
| --- | --- | --- | --- | --- | --- |
| `ord_101` | `paid` | `2026-11-02T08:00:00Z` | `650000` | `WH-HCM` | `priority` |
| `ord_102` | `fulfilled` | `2026-11-15T11:30:00Z` | `520000` | `WH-HN` | `gift` |
| `ord_103` | `pending` | `2026-11-20T15:00:00Z` | `900000` | `WH-HCM` | `priority` |
| `ord_104` | `paid` | `2026-12-01T00:00:00Z` | `750000` | `WH-HCM` | — |
| `ord_105` | `paid` | `2026-11-25T04:00:00Z` | `300000` | `WH-DN` | — |

Business requirement:

> "Retrieve orders with status `paid` **or** `fulfilled`, created from the start of November to **before** the start of December UTC, with an amount **not less than 500,000 VND**, and at warehouse `WH-HCM` **or** `WH-HN`."

A URL following the example syntax:

```http
GET /v1/orders?filter[status][in]=paid,fulfilled&filter[createdAt][gte]=2026-11-01T00%3A00%3A00Z&filter[createdAt][lt]=2026-12-01T00%3A00%3A00Z&filter[totalAmount][gte]=500000&filter[warehouseId][in]=WH-HCM,WH-HN HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
Accept: application/json
```

Under the example contract, the result is **`ord_101` and `ord_102`**. Order `ord_103` has the wrong status; `ord_104` is outside the time range; `ord_105` fails both the amount threshold and warehouse condition.

To achieve that outcome, both sides must agree on at least: **filterable fields, operators, value types and parsing rules, AND/OR composition, null handling, comparison semantics, timezones, authorization, and pagination order**.

## 2. Choosing a Consistent Filter Syntax

HTTP does not predefine a filter language for APIs. The URI query component merely carries data; interpreting `filter[status][eq]`, `status=paid`, or `filter=status eq 'paid'` is **an application convention or a query standard deliberately chosen by the API**.

In this lesson's examples, we choose the form:

```text
filter[<field>][<operator>]=<value>
```

Examples:

```text
filter[status][eq]=paid
filter[createdAt][gte]=2026-11-01T00:00:00Z
filter[totalAmount][lt]=1000000
filter[warehouseId][in]=WH-HCM,WH-HN
```

Specific conventions:

1. `field` is a public field name on the endpoint's **allowlist**, case-sensitive.
2. `operator` may only be chosen from the list allowed **for that field**.
3. Each `(field, operator)` pair in the GET syntax takes **exactly one value**. If the same key is repeated, the server returns an error instead of silently picking the first or last value.
4. Multiple distinct conditions in one GET are combined using **AND**.
5. `in` creates an **OR within the same field** over a list of values.
6. In this example, `in` is used only on fields whose value domain **cannot contain commas**. Values are comma-separated; escaping commas inside an element is not supported in the GET profile.
7. Expressions with **OR across two different fields**, nested groups, or complex filters use a structured query mechanism introduced later.

Do not let clients assume that sending `filter[status][eq]=paid` twice means `status IN (...)`. Frameworks may pick the first value, the last value, or build an array; if the API does not specify this, the client and gateway easily disagree on parsing.

### 2.1. Bracketed Parameter Names Need Encoding

`[` and `]` in query parameter names should be percent-encoded when building standards-compliant URIs:

```text
Human-readable:
filter[status][eq]=paid

Encoded on the URI:
filter%5Bstatus%5D%5Beq%5D=paid
```

Similarly, colons in timestamps may become `%3A`. In strings with a `+07:00` time offset, `+` must be encoded as `%2B` when using form-style query decoders, because many frameworks interpret an unencoded `+` as a space:

```text
Timestamp value:
2026-11-27T16:00:00+07:00

Safe query value:
2026-11-27T16%3A00%3A00%2B07%3A00
```

**Never concatenate URLs manually from user-supplied strings.** Use your SDK's URL/query builder and test the actual URI transmitted; also standardize percent-encoding and Unicode handling across both gateway and service.

### 2.2. Why Not Use an Undefined `filter` Parameter?

```http
GET /v1/orders?filter=paid%20and%20november HTTP/1.1
Host: api.sales.example
```

Such a string makes it hard to guarantee both sides interpret it identically. If an API wants a **DSL**, it must fully specify grammar, escaping, operators, precedence, data types, depth limits, and syntax errors; it cannot simply say "`filter` is a string."

An essential criterion: **the same request, the same data state, and the same permissions must yield the same logical result**, regardless of which query-parsing library the caller uses.

## 3. The Operator Catalog Must Have Exact Meanings

| Illustrative Operator | Meaning | Example | Notes |
| --- | --- | --- | --- |
| `eq` | Equal to | `filter[status][eq]=paid` | Compares using the field's **type and normalization rules**. |
| `ne` | Not equal to | `filter[status][ne]=cancelled` | Must publish how missing/null fields are handled. |
| `gt` | **Strictly** greater than | `filter[totalAmount][gt]=500000` | Excludes the value 500000. |
| `gte` | Greater than or equal to | `filter[totalAmount][gte]=500000` | Includes 500000. |
| `lt` | **Strictly** less than | `filter[createdAt][lt]=2026-12-01T00:00:00Z` | Commonly used as the upper bound of a time interval. |
| `lte` | Less than or equal to | `filter[totalAmount][lte]=1000000` | Includes 1000000. |
| `in` | Value belongs to a set | `filter[status][in]=paid,fulfilled` | OR within the **same field**; elements must be valid type and non-empty. |
| `nin` | Value **does not belong** to set | `filter[status][nin]=cancelled,failed` | Do not assume null/missing records are included. |
| `contains` | String contains substring | `filter[displayName][contains]=Minh` | Must state case sensitivity, Unicode, and escaping. |
| `startsWith` | String starts with prefix | `filter[orderCode][startsWith]=WEB-` | Does not imply regex querying. |
| `has` | Collection/tag contains element | `filter[tags][has]=priority` | Distinct from `contains` on a string. |
| `isNull` | Whether value is null, per schema | `filter[archivedAt][isNull]=true` | Not synonymous with an absent field if the API distinguishes them. |
| `exists` | Whether attribute is present | `filter[optionalNote][exists]=false` | Useful only if the data model distinguishes missing from null. |

**Not every field supports every operator.** For example, `status` only supports `eq`/`in`/`ne`/`nin`, `totalAmount` supports order comparisons, `createdAt` supports time ranges, and `tags` supports `has`. Allowing `gt` on an ID that has no business ordering can mislead users into inferring a nonexistent ordering.

### 3.1. Numeric Comparison: `gt` vs. `gte`

Suppose `totalAmount` is `500000`:

```text
totalAmount > 500000    => false
totalAmount >= 500000   => true
totalAmount < 500000    => false
totalAmount <= 500000   => true
```

One character more or less in an operator can determine whether an order enters a report. The contract must state both **whether boundaries are inclusive** and the unit in which values are compared.

### 3.2. `in` Is Not Matching a Comma-Containing String

Under this lesson's GET profile:

```text
filter[status][in]=paid,fulfilled
```

means:

```text
status = "paid" OR status = "fulfilled"
```

not `status = "paid,fulfilled"`. For fields whose string values **may contain commas** such as product names, do not use this CSV syntax: use a **structured array** representation in a dedicated search request or another defined query format.

Clients must know how empty lists are handled. For example, this API **rejects** `filter[status][in]=` and `filter[status][in]=paid,,fulfilled` rather than silently treating them as "all" or dropping empty elements.

### 3.3. `contains`, `startsWith`, and Text Matching

`contains=Minh` can be interpreted in multiple ways: case-sensitive, accent-folded, Unicode-normalized, locale-collated, or token-based full-text search. These are **distinct behaviors**.

In the example contract:

- `displayName[contains]` is a **substring match** over a server-normalized Unicode form.
- The API must state whether matching is case-sensitive and diacritic-sensitive; do not assume searching "Minh" matches "Mình."
- `%` and `_` in filter values are **literal data characters**, not client-controlled SQL wildcards.
- If full-text search with relevance, stemming, or fuzzy matching is needed, provide a `q` parameter or a dedicated search API with explicit semantics—do not silently turn `contains` into full-text search.

Normalization/language choices can affect results and ordering, so they are part of the contract requiring compatibility management.

## 4. Data Types Are a Prerequisite for Comparisons

### 4.1. Filterable Field Catalog

| Public Field | Type / Unit | Allowed Operators | Valid Example | Invalid Example |
| --- | --- | --- | --- | --- |
| `status` | enum: `pending`, `paid`, `fulfilled`, `cancelled` | `eq`, `ne`, `in`, `nin` | `paid,fulfilled` for `in` | `PAID` if enum is case-sensitive |
| `createdAt` | RFC 3339 instant with offset | `eq`, `gt`, `gte`, `lt`, `lte` | `2026-11-27T09:00:00Z` | `27/11/2026 09:00` |
| `totalAmount` | non-negative decimal, unit VND | `eq`, `gt`, `gte`, `lt`, `lte` | `500000.00` | `500k` |
| `warehouseId` | identifier string | `eq`, `in` | `WH-HCM` | `gt=WH-HCM` |
| `customerId` | identifier string | `eq` | `cust_872` | `contains=872` in this example |
| `isGift` | boolean | `eq` | `true` or `false` | `1` or `yes` |
| `orderCode` | string | `eq`, `startsWith` | `WEB-` | arbitrary regex pattern |
| `tags` | normalized string set | `has` | `priority` | `gt=priority` |
| `archivedAt` | instant or null | `isNull`, and time comparisons when non-null | `isNull=true` | `eq=null` if disallowed by contract |

Never allow clients to specify an arbitrary path to internal fields such as `paymentCardNumber`, `internalCost`, or `tenantId`. **The response schema may contain more fields than the filterable field allowlist.**

### 4.2. Booleans Are Not Truthy/Falsy

For `isGift`, the illustrative convention accepts **only two exact strings** after URI decoding:

```text
filter[isGift][eq]=true
filter[isGift][eq]=false
```

Do not silently treat `"false"` as true because it is a non-empty string in some programming languages. Do not accept `yes`, `1`, `FALSE`, or whitespace unless the contract explicitly specifies normalization rules.

If the client sends `filter[isGift][eq]=`, that is an **invalid empty value**, not "no filter."

### 4.3. Decimals, Integers, and Comparison

For money, specify:

- Is `totalAmount` before or after tax, refunds, shipping fees, and promotions?
- Is the unit VND, minor units, or an `amount/currency` structure?
- Are `500000.00` and `500000` treated as numerically equal decimals?
- Are negative signs, currency symbols, thousands separators, or scientific notation accepted?
- Are there limits on digits, scale, and range? Could conversion overflow or lose precision?

One example policy: accept decimals in standard decimal notation without grouping separators or currency units in the string, comparing by **numeric decimal value** rather than lexicographical order. If the API manages multiple currencies, it must **require or define the currency of comparison** rather than comparing/summing amounts in different currencies as if they shared one unit.

Never compare `"1000000" < "500000"` as strings; lexicographical ordering produces wrong numeric results.

### 4.4. Time, Timezones, and Date Ranges

To fetch orders created in **November 2026 UTC**, use a half-open interval:

```text
createdAt >= 2026-11-01T00:00:00Z
createdAt <  2026-12-01T00:00:00Z
```

Corresponding request:

```http
GET /v1/orders?filter%5BcreatedAt%5D%5Bgte%5D=2026-11-01T00%3A00%3A00Z&filter%5BcreatedAt%5D%5Blt%5D=2026-12-01T00%3A00%3A00Z HTTP/1.1
Host: api.sales.example
```

The `[start, end)` interval (inclusive start, exclusive end) avoids the "`23:59:59.999`" bug when the backend has sub-millisecond precision. If the requirement is "November in Vietnam time," both endpoints must be converted accurately to their corresponding instants—for instance, November starts at `2026-10-31T17:00:00Z` and December starts at `2026-11-30T17:00:00Z`—**do not use the UTC boundaries of November**.

A **calendar date** field like `businessDate=2026-11-27` differs from an instant `createdAt=2026-11-27T00:00:00Z`. Calendar dates carry no timezone; mapping them to instants requires defining timezone, DST rules, and business-day cutoffs. The contract should not accept an ambiguous date string and silently apply the server's local timezone.

### 4.5. Null, Missing, and Empty Strings

Three distinct states exist:

```json
{"archivedAt": null}
```

```json
{}
```

```json
{"archivedAt": ""}
```

Respectively, `archivedAt` is **present with null**, **absent**, and **present with an empty string**. An API may normalize the first two into the same state if its data schema is designed that way, but this cannot be assumed because JSON and databases can distinguish them.

In the illustrative profile, for `archivedAt` which is always present in the representation:

- `isNull=true` selects objects whose value is `null`.
- `isNull=false` selects objects with a valid timestamp.
- `eq=null` is rejected.
- `exists` applies only to fields that can genuinely be **absent**, and missing-field rules must be published separately.

`ne=paid` does not by default select records where `status=null`, matching SQL three-valued logic for negations. **Do not infer null behavior across all backends from operator symbols**; the server must publish and standardize handling regardless of whether storage is SQL, NoSQL, or a search engine.

## 5. Combining Conditions: AND, OR, NOT, and Precedence

### 5.1. AND Across Different Parameters

Under the GET profile:

```text
filter[status][eq]=paid
filter[totalAmount][gte]=500000
```

is interpreted as:

```text
status = "paid"
AND totalAmount >= 500000
```

There is no implicit "OR because two parameters appear at the same level" or "server picks one of the two." Parameter order in the URL **does not change logical meaning**.

### 5.2. OR Within the Same Field via `in`

```text
filter[status][in]=paid,fulfilled
filter[warehouseId][in]=WH-HCM,WH-HN
```

means:

```text
(status = "paid" OR status = "fulfilled")
AND
(warehouseId = "WH-HCM" OR warehouseId = "WH-HN")
```

It **does not** mean "paid orders in WH-HCM **or** fulfilled orders in WH-HN," because the two `in` sets are combined with AND across distinct fields.

### 5.3. Multiple Conditions on the Same Field

```text
filter[totalAmount][gte]=500000
filter[totalAmount][lt]=1000000
```

is interpreted as:

```text
totalAmount >= 500000 AND totalAmount < 1000000
```

If contradictory conditions like `gte=1000000` and `lt=500000` are sent, one contract option is returning **`200 OK` with an empty list**, since the expression is valid though unsatisfiable; another option is **`422`** to report logical contradiction actively checked by the API. Publish one choice consistently; this lesson chooses **`200 []` for valid ranges with no matches**, and **`422` for invalid syntax/values/conditions**.

### 5.4. NOT Cannot Simply Be an Ambiguous `!` Sign

```text
filter[status][nin]=cancelled,failed
```

is **negated set membership** on the same field per the lesson convention. When data includes null, missing values, or new enums, publish how missing values behave; avoid silently translating every NOT condition into a "not X" check whose semantics differ across storage engines.

For mixed expressions:

```text
(status = paid OR status = fulfilled)
AND NOT (warehouseId = WH-DN OR isGift = true)
```

the simple GET syntax here **is insufficient to express arbitrary NOT/OR groupings**. Do not force clients to concatenate long query strings with parentheses hoping a parser understands. When needed, adopt an explicit structured grammar.

### 5.5. OR Across Multiple Fields: Using a Structured Filter Tree

One design option for complex queries is a search endpoint:

```http
POST /v1/orders/search HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "filter": {
    "and": [
      {
        "or": [
          {"field": "status", "op": "eq", "value": "paid"},
          {"field": "status", "op": "eq", "value": "fulfilled"}
        ]
      },
      {"field": "totalAmount", "op": "gte", "value": "500000.00"},
      {"field": "createdAt", "op": "gte", "value": "2026-11-01T00:00:00Z"},
      {"field": "createdAt", "op": "lt", "value": "2026-12-01T00:00:00Z"}
    ]
  },
  "sort": [{"field": "createdAt", "direction": "desc"}],
  "pageSize": 50
}
```

In this JSON profile:

- Every node is **`and`**, **`or`**, **`not`**, or a `field/op/value` predicate; the server rejects nodes specifying multiple types simultaneously.
- `and` requires all branches to hold; `or` requires at least one branch to hold; `not` negates **a single node**.
- The tree structure defines **unambiguous precedence**, independent of implicit parenthesis guessing rules.
- You must cap **depth, node count, and total set elements** to prevent overly expensive queries.
- `value` is typed according to each field's schema; for example, `totalAmount` uses a decimal string and `createdAt` uses an RFC 3339 instant.

`POST /search` here acts as an **application-level read-only query**, yet it remains HTTP `POST`—**not a safe HTTP method**—and does not automatically benefit from `GET` caching/prefetching. If a system adopts another query standard such as OData, select and document the **exact version and grammar subset**, without mixing ad-hoc syntax.

### 5.6. Bounding Condition Tree Complexity

If a filter tree is supported, the contract may enforce:

| Illustrative Limit | Value | Purpose |
| --- | --- | --- |
| Maximum depth | 4 | Blocks deeply nested logic trees. |
| Condition node count | 20 | Bounds parsing and execution cost. |
| `in` element count | 20 | Prevents huge value lists. |
| Filter string length | 200 chars/value | Controls memory and query cost. |
| Minimum `contains` length | 2 chars | Reduces overly broad scans, per business rules. |
| Query duration | Endpoint timeout/budget | Prevents saturating the data source. |

These are **example limits**, not universal thresholds. Do not merely cap maximum URL length while ignoring **expression cost**; a short filter with unbounded full-text or regex predicates can still be very expensive.

## 6. Filtering Arrays or Nested Objects: "Same Element" vs. "Any Element"?

An order has two line items:

```json
{
  "id": "ord_106",
  "items": [
    {"sku": "SKU-A", "quantity": 1},
    {"sku": "SKU-B", "quantity": 10}
  ]
}
```

Requirement:

> "Find orders **having a line item** that is both `SKU-A` **and** has `quantity >= 5`."

If the API splits the two conditions:

```text
items.sku = "SKU-A"
AND items.quantity >= 5
```

and evaluates each condition independently as "exists any element," it may return `ord_106` because **the first line** matches the SKU and **the second line** matches the quantity. That is a **false positive** since **no single line item satisfies both conditions**.

When supporting array filtering, distinguish:

- **`any` with a shared predicate:** there exists **at least one element** satisfying **all** conditions together.
- **`all`:** **every element** satisfies the condition; must state behavior on empty arrays.
- **`none`:** no element satisfies the condition.
- **`has`:** the array/set contains a specific value.

Illustrative filter tree example:

```json
{
  "filter": {
    "any": {
      "path": "items",
      "where": {
        "and": [
          {"field": "sku", "op": "eq", "value": "SKU-A"},
          {"field": "quantity", "op": "gte", "value": 5}
        ]
      }
    }
  }
}
```

This expression **does not match `ord_106`**. It matches an order containing an element `{"sku":"SKU-A","quantity":5}` or higher, per published rules.

Do not assume dotted paths like `items.sku` always imply "same element" semantics. JSONPath, SQL JOINs, document databases, and search indexes can interpret them differently. **The API contract must stand above backend implementation details**, especially when swapping storage engines.

## 7. Absent, Empty, Duplicate, or Unsupported Parameters

### 7.1. Four Distinct Cases

| Request | Meaning Under Illustrative Contract |
| --- | --- |
| `GET /v1/orders` | No optional filter; returns **authorized** orders per default. |
| `GET /v1/orders?filter[status][eq]=paid` | Filters strictly for `paid` status. |
| `GET /v1/orders?filter[status][eq]=` | **Validation error**; not treated as unfiltered. |
| `GET /v1/orders?filter[unknown][eq]=x` | **Unsupported field error**; not silently ignored. |

Why not silently ignore an invalid filter? Because the caller may assume results were narrowed while the server actually **returns a broader set**, causing display bugs, acting on the wrong records, or leaking data if authorization is also flawed.

### 7.2. Duplicate Query Parameters

```http
GET /v1/orders?filter[status][eq]=paid&filter[status][eq]=cancelled HTTP/1.1
Host: api.sales.example
```

In the example profile, this is a **duplicate condition key error**. HTTP has no default rule that two such keys mean `paid OR cancelled`, `paid AND cancelled`, or "last value wins." Gateway, framework, and backend must **decode identically** and have tests for repeated keys.

To filter for multiple values on a field, use `in` with a valid list; do not mix `in` with duplicate keys to avoid inconsistent behavior.

### 7.3. Unknown Operators and Wrong Value Types

```text
filter[createdAt][after]=2026-11-01
filter[totalAmount][gte]=five-hundred
filter[status][gt]=paid
```

All three can be rejected: `after` is not in the profile's operator vocabulary, `five-hundred` is not a valid decimal, and `gt` is disallowed on enum `status`. The API should return a **stable error code** and **field/operator path** for machine handling, rather than `200 []` which misleads the caller into thinking "no matching orders exist."

### 7.4. Valid Conditions with Zero Matches

```http
GET /v1/orders?filter[status][eq]=paid&filter[totalAmount][gte]=999999999 HTTP/1.1
Host: api.sales.example
```

If no records satisfy the condition, the appropriate response is `200 OK` with an empty list matching the collection schema:

```json
{
  "data": [],
  "page": {
    "nextCursor": null,
    "hasMore": false
  }
}
```

**Never return `404 Not Found` solely because the filtered result set is empty**. `404` is appropriate when the target resource does not exist or is undisclosed; an existing collection yielding zero matches for a query is normal.

## 8. Filters Must Align with Sorting and Pagination

Filtering only determines **which elements are selected**; for consistent pages, the API must also define **ordering** and **page boundaries**.

### 8.1. Stable Ordering and Tie-Breakers

If sorting uses only `createdAt desc`, two orders sharing the same timestamp can swap positions across calls. With cursor pagination, append a unique key such as `id desc`:

```text
ORDER BY createdAt DESC, id DESC
```

`createdAt` must have clear semantics and time type; `id` is a stable tie-breaker. SQL ordering here is merely an **illustrative implementation**, not permission for clients to submit raw SQL.

Example:

```http
GET /v1/orders?filter%5Bstatus%5D%5Beq%5D=paid&sort=-createdAt,-id&pageSize=2 HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {"id": "ord_105", "status": "paid", "createdAt": "2026-11-25T04:00:00Z"},
    {"id": "ord_101", "status": "paid", "createdAt": "2026-11-02T08:00:00Z"}
  ],
  "page": {
    "pageSize": 2,
    "nextCursor": null,
    "hasMore": false
  }
}
```

The illustrative result is based solely on the small dataset at the start of the lesson. On larger sets, `nextCursor` can be an opaque token representing the position after the last item. The API must publish the max `pageSize`, default sort, and sortable fields.

### 8.2. Cursors Must Be Bound to Filters and Sort

Suppose a client fetches page 1 with:

```text
filter[status][eq]=paid
sort=-createdAt,-id
pageSize=50
```

Then sends `nextCursor` while changing the filter to `status=cancelled`. A cursor from the `paid` set **must not be arbitrarily reused** on the `cancelled` set. The provider can:

- Embed **normalized filter, sort, tenant, and necessary snapshot/version** inside a tamper-resistant, scope-checked token; or
- Store cursor state server-side and link it to the original request.

On mismatch, return a clear error code such as `CURSOR_FILTER_MISMATCH` or `INVALID_CURSOR` per contract, rather than jumping to an arbitrary position in the new set. Never let callers tamper with cursor tokens to bypass permission scopes.

### 8.3. Concurrent Updates Can Alter the Result Set

`sort=-createdAt,-id` and a valid cursor do not by themselves create a **fixed snapshot**. If between two pages an order transitions `pending → paid` or is deleted, the filtered set has changed. Depending on the consistency model, results may differ from a point-in-time report.

The contract must choose:

1. **Live pagination:** each page reads current state, so discrepancies can arise while data mutates; state limitations clearly.
2. **Snapshot pagination:** binds the query to a snapshot/transaction or read version for a published TTL so pages observe a consistent set, with associated storage/compute costs.

If the business requires financial reconciliation counting every order exactly once, consider a snapshot/export job or an endpoint designed for consistency rather than assuming all cursor APIs are strictly invariant.

### 8.4. Total Count Can Be Expensive or Not Immediately Accurate

`totalCount` under complex filters can require a costly count query, especially on large datasets or eventually consistent search indexes. The API should specify whether it is **exact, approximate, optional, or unsupported**. Never present `totalCount=1000` as exact when it is only an estimate.

Offset page numbers can also shift when inserts/deletes occur before the offset position. For large collections with stable ordering, **keyset/cursor pagination** is often better suited for sequential traversal, though you must evaluate page-jumping needs, random access, and data models.

## 9. Filters and Security: Valid Data Does Not Imply Valid Access

### 9.1. Every Query Must Be Bounded by Server-Verified Permissions

Suppose a user in `tenant-A` sends:

```http
GET /v1/orders?filter%5BtenantId%5D%5Beq%5D=tenant-B HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
```

If the API does not support public filtering on `tenantId`, reject that field; even if supported internally, the server **must never trust a caller-supplied `tenantId` as the source of authorization**. Resource scope must come from verified identity and authorization rules:

```text
authorizedScope(caller)
AND validatedClientFilters
```

Never allow complex OR/NOT filters to **override** the scope predicate:

```text
WRONG (due to precedence):
tenant = A AND status = paid OR status = fulfilled

CORRECT:
tenant = A AND (status = paid OR status = fulfilled)
```

In the equivalent SQL, grouping must be preserved so `fulfilled` orders from other tenants are not returned. Permission scope must be enforced across every execution path, including JSON search queries, counts, exports, caches, and cursors.

### 9.2. Never Let Clients Inject SQL or Arbitrary Column Names

Anti-pattern:

```javascript
// Dangerous illustration: directly concatenating field/operator/value into SQL
const sql = "SELECT * FROM orders WHERE " +
  req.query.field + " " + req.query.operator + " '" + req.query.value + "'";
```

The proper design is to **parse and validate into a typed intermediate structure**, map field/operator names from an allowlist, and pass values via **parameter binding**. Parameterizing values alone is insufficient if column names and operators are still concatenated from untrusted input.

**Conceptual** example:

```text
Input: filter[totalAmount][gte]=500000
Validate field: totalAmount -> orders.total_amount (allowlist)
Validate operator: gte -> >= (allowlist)
Parse value: Decimal("500000")
Authorization: tenant from verified identity
Parameterized predicate:
  WHERE tenant_id = :authorizedTenant
    AND total_amount >= :minimumAmount
```

Never expose every database column via `filter[anything]`. Sensitive fields may be visible to certain roles yet forbidden as filters because empty/count responses can leak information via inference.

### 9.3. Query Cost Is a Security Boundary

`contains` on long strings, leading wildcards, arbitrary regexes, excessive OR branches, `in` lists with thousands of items, or sorting on unindexed columns can exhaust CPU/I/O and cause denial of service.

Include:

- Per-endpoint and per-role field/operator allowlists.
- Limits on `pageSize`, URL length, filter count, `in` list size, tree depth, and total nodes.
- Timeouts, execution budgets, rate limits, and slow-query monitoring.
- Appropriate indexes for common filter + sort combinations; do not promise uniform latency for every combination.
- Policies curbing full scans/exports, especially for multi-tenant callers.

URL queries can end up in access logs, browser histories, and analytics systems. **Do not send tokens, sensitive identifiers, or secrets as URL filters** without proper controls. Using a POST body for sensitive queries can reduce URL exposure channels, though it **does not automatically ensure privacy**: body logging, access control, and retention still require governance.

## 10. Separating Steps: Parse, Validate, Compile, and Execute

A pipeline can be designed as follows:

```mermaid
flowchart TD
    A["GET /v1/orders?..."]
    B["URI decode & parse<br/>query keys/values"]
    C{"Do syntax and keys<br/>match profile?"}
    D["400 / 422<br/>Invalid filter syntax"]
    E["Validate allowlist<br/>field, operator, type"]
    F{"Are values/complexity<br/>valid?"}
    G["400 / 422<br/>Invalid filter value"]
    H["Build typed AST<br/>AND / IN / comparison"]
    I["Attach authorization scope<br/>and sort/page policy"]
    J["Compile parameterized predicate<br/>and execute within budget"]
    K["Collection response + cursor<br/>or stable error code"]
    A --> B --> C
    C -->|"No"| D
    C -->|"Yes"| E --> F
    F -->|"No"| G
    F -->|"Yes"| H --> I --> J --> K
```

In this pipeline, the **AST** (*abstract syntax tree*) is the parsed, normalized expression model before translation into database/search-engine commands. Example:

```json
{
  "and": [
    {"field": "status", "op": "in", "values": ["paid", "fulfilled"]},
    {"field": "totalAmount", "op": "gte", "value": "500000"},
    {"field": "createdAt", "op": "lt", "value": "2026-12-01T00:00:00Z"}
  ]
}
```

The AST is an **illustrative internal model** and need not appear in responses. The compilation layer must preserve operator and null semantics even when migrating between SQL, document databases, or search indexes.

### 10.1. Never Turn a Parser Error into an "Unfiltered All" Query

Wrong:

```text
try parse filter
catch:
  filters = []
execute GET /orders (unfiltered)
```

If a caller supplied a filter intending to narrow orders, swallowing a parse error produces an unexpectedly broad result set. Instead, **fail fast** with a structured error; never apply a partial filter when the full expression is meant to be evaluated as a unit.

### 10.2. Conditions Conflicting with Authorization

Do not apply authorization only in memory after fetching everything: that can trigger huge queries, waste resources, or leak data via logs. Enforce scope at the query/authoritative data layer and test OR/NOT combinations, nested arrays, aggregations, counts, and page cursors.

## 11. Error Contract for Invalid Filters

An API may choose `400 Bad Request` for invalid query syntax and `422 Unprocessable Content` for syntactically valid values/conditions disallowed by the profile. This is **an example API convention**; some APIs use `400` for both. What matters is consistent mapping, with error codes and paths so consumers can fix requests.

Type mismatch example:

```http
GET /v1/orders?filter%5BtotalAmount%5D%5Bgte%5D=abc HTTP/1.1
Host: api.sales.example
Accept: application/problem+json
```

Response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.sales.example/problems/invalid-filter",
  "title": "Invalid filter",
  "status": 422,
  "code": "INVALID_FILTER_VALUE",
  "invalidParams": [
    {
      "name": "filter[totalAmount][gte]",
      "reason": "Value must be a valid decimal.",
      "expectedType": "decimal"
    }
  ]
}
```

This is an example of **Problem Details (RFC 9457)**; `code`, `invalidParams`, `name`, `reason`, and `expectedType` are API-defined extension members. Consumers should branch on `code` and published structure, **not parse human-readable `reason` strings**.

### 11.1. Error Taxonomy to Distinguish

| Illustrative Application Code | Scenario | Client Remediation |
| --- | --- | --- |
| `INVALID_FILTER_SYNTAX` | Malformed parameter name/grammar or unbalanced brackets | Fix query serialization. |
| `UNKNOWN_FILTER_FIELD` | Field not in allowlist | Fix field name or upgrade contract. |
| `UNSUPPORTED_FILTER_OPERATOR` | Operator not supported for field | Pick a documented valid operator. |
| `INVALID_FILTER_VALUE` | Wrong value type, unknown enum, invalid timestamp | Fix value before resending. |
| `DUPLICATE_FILTER_KEY` | Same field+operator repeated | Use `in` or a single valid expression. |
| `FILTER_TOO_COMPLEX` | Exceeds node/depth/`in` limits | Simplify query or use export workflow. |
| `INVALID_DATE_RANGE` | Range invalid per policy | Adjust bounds; distinguish valid empty ranges if permitted. |
| `INVALID_CURSOR` | Corrupted/expired/wrong-scope cursor | Restart query or fetch a fresh cursor. |
| `CURSOR_FILTER_MISMATCH` | Changed filter/sort while reusing old cursor | Resend matching filter or restart from page 1. |

HTTP statuses and error codes must be **documented in the contract**. Never return stack traces, SQL, table names, or other tenants' details to explain filter errors; support diagnostics can be looked up by authorized staff via request ID.

### 11.2. Unknown Fields Must Not Be Ignored with a 200

```text
filter[sttaus][eq]=paid   # typo
```

If the server does not recognize `sttaus`, "returning all orders" is dangerous. Under a strict profile, return `UNKNOWN_FILTER_FIELD` rather than treating typos as harmless optional parameters. Especially in reporting systems, clients might sum amounts or automatically export the returned set.

## 12. Representing the Contract in OpenAPI and Documentation

Not all OpenAPI tools handle **arbitrarily nested bracketed** query grammars well. For a bounded GET profile, you can declare **each concrete parameter** instead of relying on a vague object.

Abbreviated OpenAPI 3.1 example:

```yaml
paths:
  /v1/orders:
    get:
      summary: List orders by supported filters
      parameters:
        - in: query
          name: filter[status][in]
          required: false
          description: >
            Comma-separated enum list; OR within the same field.
            Example: paid,fulfilled. Empty elements are rejected.
          schema:
            type: string
            pattern: '^(pending|paid|fulfilled|cancelled)(,(pending|paid|fulfilled|cancelled))*$'
        - in: query
          name: filter[createdAt][gte]
          required: false
          description: Start time bound, inclusive; RFC 3339 instant.
          schema:
            type: string
            format: date-time
        - in: query
          name: filter[createdAt][lt]
          required: false
          description: End time bound, exclusive; RFC 3339 instant.
          schema:
            type: string
            format: date-time
        - in: query
          name: filter[totalAmount][gte]
          required: false
          description: VND decimal; compared numerically.
          schema:
            type: string
            pattern: '^[0-9]+([.][0-9]{1,2})?$'
        - in: query
          name: sort
          required: false
          description: Example -createdAt,-id; allowed fields published by API.
          schema:
            type: string
        - in: query
          name: pageSize
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
      responses:
        '200':
          description: Paginated collection.
        '400':
          description: Invalid filter syntax.
        '422':
          description: Invalid filter value or operator.
```

The snippet above declares only **a subset of the filters** illustrated in this lesson. For production publication, add all supported parameters, response schemas, Problem Details, security, pagination, length limits, and composition rules. **Parameter names containing `[`/`]` must be percent-encoded by clients when constructing URIs**; code generation tools must be tested against such query names.

### 12.1. Sample Request for Testing with cURL

```bash
curl --get 'https://api.sales.example/v1/orders' \
  --header 'Authorization: Bearer <access-token>' \
  --header 'Accept: application/json' \
  --data-urlencode 'filter[status][in]=paid,fulfilled' \
  --data-urlencode 'filter[createdAt][gte]=2026-11-01T00:00:00Z' \
  --data-urlencode 'filter[createdAt][lt]=2026-12-01T00:00:00Z' \
  --data-urlencode 'filter[totalAmount][gte]=500000'
```

`--data-urlencode` combined with `--get` safely transmits query values with colons and bracketed keys without manual URL concatenation. This is only an example; the host and token are non-real.

### 12.2. Prose Documentation Remains Essential

JSON Schema/OpenAPI can validate **type, enum, and pattern** for individual parameters, yet cannot fully express:

- AND/OR across different parameters and multiple operators on one field.
- Null and missing handling, string collation, case sensitivity, and timezones.
- Complexity limits, authorization, and cursor consistency.
- Query costs and whether total counts are exact or estimated.
- Behavior when valid filters produce empty sets vs. when invalid filters are sent.

Include expected-result examples over a small dataset and corresponding contract tests.

## 13. Compatibility When Adding Operators or Changing Semantics

### 13.1. Adding Capabilities Can Be Smooth, Yet Not Always Safe

Suppose server v1 accepts only `eq` and `in` on `status`, and v2 adds `nin`. If older consumers do not send the new operator, that is usually a non-breaking extension. However, **changing the default** from "AND across fields" to "OR" is a major behavioral change, even if parameter names remain identical.

Changes requiring careful evaluation:

| Change | Compatibility Risk | Mitigation |
| --- | --- | --- |
| Add a filterable field | Usually minimal impact on clients not using it | Publish semantics, permissions, and query cost. |
| Add a new operator | Usually minimal impact if old keys stay unchanged | Lock syntax and per-field limits. |
| Change `gte` to `gt` | **Breaking**: alters results right on the boundary | Never alter old operator meaning; introduce a different operator/version. |
| Switch `createdAt` from UTC instant to local date | **Breaking** for time filters | Add a field/mode with explicit timezone. |
| Change `in` from OR to AND | Clearly **breaking** | Do not redefine; create a new operator. |
| Start ignoring unknown filters | Turns malformed requests into broad queries | Maintain strict error contract. |
| Switch search from case-sensitive to insensitive | Changes result sets | Publish a distinct mode/field or version. |
| Change default sort | Impacts pagination and page comparisons | Consider versioning or explicit sort commitment. |
| Change `totalAmount` definition | Changes nature of filtered values | Version business semantics. |

### 13.2. Maintaining a Compatibility Test Suite

A useful approach is running the same fixed dataset against the old and new server versions to compare:

1. **Result ID sets** under published conditions.
2. **Ordering** under identical sorts.
3. **Errors** for invalid values/unknown fields.
4. **Permission scope** and potential data leakage.
5. **Cursor behavior** with identical filters and static data.

An index optimization must never alter boolean logic or boundary selection. When changing backends, run contract tests on the **new engine**, especially for `NULL`, Unicode, arrays, and decimals.

## 14. Filter Testing Matrix

| ID | Request / Condition | Expected Result |
| --- | --- | --- |
| FIL-01 | `status[eq]=paid` | Only `paid` orders within caller's authorized scope. |
| FIL-02 | `status[in]=paid,fulfilled` | Proper OR within field, not parsed as one comma-containing string. |
| FIL-03 | `status[in]=paid,,fulfilled` | Invalid list value error. |
| FIL-04 | `status[eq]` with `totalAmount[gte]` | AND across fields. |
| FIL-05 | `totalAmount[gt]=500000` when amount is 500000 | Excludes record right on the boundary. |
| FIL-06 | `totalAmount[gte]=500000` when amount is 500000 | Includes record right on the boundary. |
| FIL-07 | `createdAt[gte]=2026-11-01T00:00:00Z` and `createdAt[lt]=2026-12-01T00:00:00Z` | Includes start of Nov, excludes exact start of Dec UTC. |
| FIL-08 | Percent-encoded `+07:00` timestamp | Parses to expected instant without `+` turning into a space. |
| FIL-09 | `totalAmount[gte]=abc` | `INVALID_FILTER_VALUE`; does not return default set. |
| FIL-10 | `status[gt]=paid` | `UNSUPPORTED_FILTER_OPERATOR`. |
| FIL-11 | `sttaus[eq]=paid` (typo) | `UNKNOWN_FILTER_FIELD`; not ignored. |
| FIL-12 | `isGift[eq]=false` | True boolean false match, not string truthiness. |
| FIL-13 | `isGift[eq]=yes` | Validation fails. |
| FIL-14 | `archivedAt[isNull]=true` | Correctly distinguishes null from timestamp; handles missing per policy. |
| FIL-15 | Unsupported `archivedAt[eq]=null` | Error; does not coerce string `null`. |
| FIL-16 | Sending `filter[status][eq]` twice | `DUPLICATE_FILTER_KEY`; does not implicitly pick first/last. |
| FIL-17 | `status=paid` with no orders in amount range | `200` with `data=[]`, not `404`. |
| FIL-18 | String `contains` with Vietnamese diacritics and Unicode | Matches per published normalization/case rules. |
| FIL-19 | `items.any(sku=SKU-A AND quantity>=5)` over two separately matching items | Does not return order unless one item satisfies both. |
| FIL-20 | Filter tree with `and/or/not` | Respects tree structure and precedence accurately. |
| FIL-21 | Filter tree exceeding depth/node limits | `FILTER_TOO_COMPLEX`; does not run unbounded query. |
| FIL-22 | Tenant A caller tries filtering tenant B | Never returns tenant B records, even with OR/NOT. |
| FIL-23 | Filter value containing SQL-injection-like string | Treated as literal value, never alters query syntax. |
| FIL-24 | Sort `createdAt` with multiple colliding timestamps | Tie-breaker ensures deterministic ordering. |
| FIL-25 | Old cursor with new filter/sort | `CURSOR_FILTER_MISMATCH` error or equivalent policy. |
| FIL-26 | Pages 1 and 2 over continuously mutating collection | Live/snapshot behavior matches contract; does not claim absolute consistency. |
| FIL-27 | API computes `totalCount` by estimation | Count field marked approximate, not disguised as exact. |
| FIL-28 | Duplicate or malformed filters across different gateways | Gateway and service parse consistently without unintended broadening. |

### 14.1. Given–When–Then Tests

```text
AC-FILTER-01: AND across fields and OR within `in`
Given dataset ord_101, ord_102, ord_103, ord_104, ord_105
When  client calls GET /v1/orders with:
      status[in]=paid,fulfilled
      createdAt[gte]=2026-11-01T00:00:00Z
      createdAt[lt]=2026-12-01T00:00:00Z
      totalAmount[gte]=500000
      warehouseId[in]=WH-HCM,WH-HN
Then  the returned ID set is {ord_101, ord_102}
And   no out-of-scope orders are included

AC-FILTER-02: Do not ignore invalid fields
Given the API only supports the status field
When  client calls GET with filter[sttaus][eq]=paid
Then  it receives 4xx with code UNKNOWN_FILTER_FIELD
And   the API does not silently query all orders

AC-FILTER-03: Cursor bound to query
Given page 1 was fetched with status[eq]=paid and sort=-createdAt,-id
When  client reuses that cursor while changing status[eq]=cancelled
Then  it receives a cursor/filter mismatch error per contract
And   the server does not return data from an ambiguous paginated set
```

These tests must use controlled fixtures, deterministic permissions, and fixed timestamps, asserting the **actual ID set** rather than merely HTTP `200` or list length.

## 15. Practical Scenarios with Solutions

### Scenario A — "From the 1st through the end of the 30th"

The frontend sends `createdAt[lte]=2026-11-30T23:59:59Z` to filter all of November.

**Solution:** Records at `23:59:59.500Z` can be missed. For instants, prefer half-open intervals `gte=2026-11-01T00:00:00Z` and `lt=2026-12-01T00:00:00Z`, adjusting for the business timezone if needed.

### Scenario B — Both `status=paid` and `status=cancelled`

The gateway uses a parser taking the first value, while the service uses one taking the last value.

**Solution:** Never rely on implicit parser behavior. Document duplicate keys as errors; for multiple statuses use `status[in]=paid,cancelled` under the agreed grammar.

### Scenario C — Invalid filter silently ignored

An application sends `filter[customerld][eq]=cust_872` (lowercase `l` instead of uppercase `I`) and the server returns all orders.

**Solution:** This is a serious design flaw. Return `UNKNOWN_FILTER_FIELD` instead of defaulting to a broad filter. Still enforce permissions on every query so other tenants' orders are never leaked.

### Scenario D — Comma inside a name

A customer has display name `"Nguyễn, Minh"`, and the client sends `displayName[in]=Nguyễn, Minh`.

**Solution:** Simple CSV cannot represent comma-containing strings without explicit escaping rules. This lesson's GET profile limits CSV to comma-free domains; use a JSON filter tree or an array mechanism with a dedicated schema for names.

### Scenario E — OR breaks tenant scope

The backend compiles `tenant=A AND status=paid OR status=fulfilled`.

**Solution:** Group explicitly as `tenant=A AND (status=paid OR status=fulfilled)`. Authorization is an invariant predicate wrapping the entire tree, not a filter clients can drop or negate.

### Scenario F — Filtering money as strings

The database stores `"900"` and `"1200"` as strings; the API compares lexicographically against `>= 1000`.

**Solution:** Compare as **numeric decimals** in the published unit; string comparison yields wrong results. Verify parsing/scale rules and suitable indexes.

### Scenario G — Two conditions on the line-items array

An order contains `SKU-A, quantity=1` and `SKU-B, quantity=10`; the filter asks for `SKU-A` with quantity at least 5, yet the API returns the order.

**Solution:** Two independent existence checks were applied. Support `any(items, sku=SKU-A AND quantity>=5)` over the **same element**, or restrict the API from accepting that query pattern.

### Scenario H — Next page uses a new filter

The client obtains a cursor for `paid` orders, switches the UI filter to `cancelled`, and reuses the old token.

**Solution:** The cursor belongs to the original filter/sort/scope. The client must restart from page 1; the server validates and rejects incompatible tokens instead of returning a corrupt page.

### Scenario I — Displayed field disallowed in filters

The API response includes `customerEmail`; a consumer tries `filter[customerEmail][contains]=@example.com` to enumerate accounts.

**Solution:** It can be rejected even though the response contains that field. The filter allowlist is a **separate catalog** evaluated for authorization, inference risk, and cost—do not expose all representation fields.

## 16. Filter Design Checklist Before Publishing an API

1. **Resource semantics:** Which collection is filtered, what is the default scope, and where are data permissions enforced?
2. **Syntax:** Are parameter names, encoding, duplicate keys, `in` lists, and empty cases precisely specified?
3. **Field allowlist:** Does each field specify its name, type, unit, valid values, and filterability separately?
4. **Operators:** Do `eq/ne/gt/gte/lt/lte/in/contains/isNull` have clear meanings and boundary inclusivity?
5. **Data types:** Are booleans, decimals, enums, timestamps, timezones, and Unicode parsed and compared consistently?
6. **Null/missing:** Are absent fields, nulls, and empty strings distinguished and tested?
7. **Logical composition:** Are AND/OR/NOT, precedence, `in`, multiple bounds on one field, and nested arrays clearly documented?
8. **Errors:** Are unknown fields, unknown operators, duplicate keys, wrong types, and overly complex filters rejected rather than ignored?
9. **Sorting/pagination:** Are stable ordering, tie-breakers, filter/sort-bound cursors, and consistency rules defined?
10. **Security:** Are tenant scope, field-level access, SQL injection, privacy, and URL logging addressed?
11. **Performance:** Are page size, indexes, query budget, timeouts, rate limits, and count policy published?
12. **Compatibility:** Are adding fields/operators and changing case/collation, timezones, or default sort managed via contract tests and versioning?
13. **Examples:** Are properly encoded requests, realistic responses, Problem Details errors, and verification datasets included?
14. **Testing:** Are boundary tests, boolean composition, null, arrays, duplicate keys, concurrency, and consistent gateway parsing covered?

## Key Takeaways

**Filters are not just a few query parameters; they are a query language with a contract.** Publish **which fields can be filtered, which operators are valid, the type and unit of each value, AND/OR/NOT composition, null rules, and cost limits**. Invalid filters must be rejected with clear errors rather than silently ignored to return a broader dataset.

When combined with pagination, filters must also tie into **stable sorting, cursors, permission scopes, and data consistency levels**. A sufficiently precise contract ensures clients in different languages, gateways with different parsers, and backends on different engines select **the exact intended resource set**, while safeguarding security, performance, and long-term evolvability.
