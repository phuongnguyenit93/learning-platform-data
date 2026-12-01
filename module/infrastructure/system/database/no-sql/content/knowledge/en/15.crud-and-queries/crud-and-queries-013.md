# Query Languages, APIs, and Input Safety Conditions in NoSQL

## 1. Why writing valid query syntax is not enough

Suppose an e-commerce system exposes the endpoint:

```http
GET /api/orders?status=PAID&minTotalVnd=200000&limit=20
```

Users expect a list of **paid** orders with totals **at least 200,000 VND**, capped at **20 results**. Real applications, however, must also answer:

- Which tenant does the authenticated user belong to, and which orders may they view?
- May `status` accept arbitrary values?
- What if the client sends an **object containing NoSQL operators** instead of a string?
- What if `limit` is `-1`, `10000000`, or an oversized string?
- If the client supplies arbitrary column names, query expressions, or graph paths, will the app execute them?
- If a query is authorization-safe yet scans millions of documents, is that acceptable?
- When data was just written to the source while the read model lags, what should the API return?

A safe query must satisfy three goals simultaneously:

1. **Semantic correctness:** return data matching the access pattern and business predicates.
2. **Access-scope correctness:** never allow user input to alter tenant boundaries, resources, or permissions.
3. **Bounded cost:** prevent broad scans, heavy regexes, deep graph traversals, or oversized aggregations triggered by unbounded input.

Unlike purely SQL applications, the NoSQL ecosystem spans diverse query models: **key–value commands, document query DSLs, key expressions, CQL, Cypher, JSON search DSLs, and SDK APIs**. Each carries distinct risks, yet the core principle is identical: **never let client-supplied data turn into command structure that the application did not explicitly intend to allow**.

## 2. Overview of NoSQL query languages and APIs

| Data engine | Typical query style | Primary query inputs | Preferred safety mechanism |
|---|---|---|---|
| **Redis** | Commands `GET`, `HGET`, `SCAN`, `SINTER`… | Keys and command arguments | Pass arguments separately via client; build keys from validated IDs and authorized namespaces |
| **MongoDB** | MongoDB Query Language (MQL), aggregation pipelines | BSON filters, operators `$eq`, `$in`, `$gte`… | Construct filters via driver APIs and allowlists; never accept raw query objects from clients |
| **DynamoDB** | `GetItem`, `Query`, `UpdateItem` APIs and expressions | Partition/sort keys, attribute names/values | Query aligned keys; use placeholders and cap filters/projections |
| **Cassandra** | Cassandra Query Language (CQL) | CQL statements, partition/clustering keys | Prepared statements and bind values; allowlist identifiers/tables |
| **Neo4j** | Cypher, driver API | Node–edge patterns, `MATCH`, `WHERE` | Parameterize values; pick only from approved templates/labels/types |
| **Elasticsearch/OpenSearch** | JSON Query DSL, Search API | Query structure, fields, filters, sort | Build DSL server-side; never forward raw DSL or scripts from clients |

**Different query language names do not imply equivalent APIs.** For the exact same predicate `status = PAID`:

- MongoDB can filter the field directly if a suitable index exists.
- Pure key–value Redis usually needs an app-managed index or a companion search engine.
- DynamoDB `FilterExpression` does not turn a field into an efficient access key like a GSI.
- Cassandra typically needs a table whose partition key matches the query.
- Neo4j filters node properties after anchoring on a node and traversing edges.

Therefore you must understand both **syntax** and **how the storage engine accesses data**.

## 3. Separating two parts: query structure and input values

A query can be viewed as:

```text
QUERY = STRUCTURE + VALUES

STRUCTURE:
  collection = orders
  condition = tenantId EQ ? AND status EQ ? AND totalVnd GTE ?
  sort = createdAt DESC, _id DESC
  limit <= 100

VALUES:
  tenantId = "T01"          (from verified identity)
  status = "PAID"           (passed enum validation)
  minTotalVnd = 200000      (passed numeric validation)
```

**Structure** covers collection names, filterable fields, comparison operators, sort order, projection, graph hop counts, or aggregation shapes. **Values** are concrete literals like `PAID`, `200000`, or `C007`.

Applications should **fix structure server-side** and bind **validated values** into data slots. This approach:

1. Reduces **query/operator injection** risk.
2. Preserves predictable, indexed query shapes.
3. Simplifies authorization and cost enforcement.
4. Makes real query patterns easy to unit-test and monitor.

Do not assume "parameterization" handles every part of a query. Most APIs only parameterize **values**—not arbitrary table names, labels, sort fields, or operator structures. Dynamic structural pieces require **allowlists** or fixed server templates.

## 4. Sample data and query contract

Suppose a MongoDB `orders` collection contains:

```javascript
db.orders.insertMany([
  {
    _id: "ORD-1001",
    tenantId: "T01",
    customerId: "C007",
    status: "PAID",
    totalVnd: 520000,
    createdAt: ISODate("2026-11-10T08:00:00Z"),
    shipping: { city: "Hanoi" },
    items: [{ sku: "P10", quantity: 2 }]
  },
  {
    _id: "ORD-1002",
    tenantId: "T01",
    customerId: "C007",
    status: "PENDING",
    totalVnd: 150000,
    createdAt: ISODate("2026-11-11T09:00:00Z"),
    shipping: { city: "Da Nang" },
    items: [{ sku: "P20", quantity: 1 }]
  },
  {
    _id: "ORD-2001",
    tenantId: "T02",
    customerId: "C007",
    status: "PAID",
    totalVnd: 900000,
    createdAt: ISODate("2026-11-12T10:00:00Z"),
    shipping: { city: "Hanoi" },
    items: [{ sku: "P10", quantity: 4 }]
  }
]);
```

This is test data; both T01 and T02 have a customer `C007`, so **`customerId` alone does not identify a tenant**.

API contract:

```http
GET /api/orders?status=PAID&minTotalVnd=200000&sort=newest&limit=20
Authorization: Bearer <access-token>
```

Rules:

- Tenant ID comes from the **authenticated principal**, never from query strings.
- `status` accepts only `PENDING`, `PAID`, or `CANCELLED`.
- `minTotalVnd` is a non-negative integer within supported bounds.
- `sort` accepts only `newest` or `oldest`.
- `limit` is an integer from 1 to 100; default 20.
- Responses return only fields needed by the screen.
- Every document must satisfy **`tenantId`** and read permissions per policy.

If the user belongs to T01, the example query must return **ORD-1001**, never ORD-2001 even though T02's order also matches status and total.

## 5. MongoDB MQL: filters are structured data, not just strings

MongoDB expresses queries as BSON/JSON-like documents. A valid filter:

```javascript
db.orders.find({
  tenantId: "T01",
  status: "PAID",
  totalVnd: { $gte: 200000 }
});
```

Here:

- `tenantId`, `status`, `totalVnd` are fields.
- `$gte` is a **MongoDB operator** interpreted by the engine.
- `"PAID"` and `200000` are **values**.

### 5.1. NoSQL operator injection

A severe design flaw is taking an object from an HTTP request and passing it straight as a filter:

```javascript
// UNSAFE if request.body is a client-controlled object:
const userFilter = request.body.filter;
const orders = await db.collection("orders")
  .find(userFilter)
  .toArray();
```

A client can submit an expression totally different from what the UI intended:

```json
{
  "filter": {
    "status": { "$ne": "PAID" }
  }
}
```

Instead of "find PAID orders," this asks for **statuses other than PAID**. If the endpoint also lacks a tenant guard or allows dangerous operators, read scope widens unintentionally.

Another common variant:

```javascript
// Broken when status can be parsed as an object:
const filter = { status: request.body.status };
```

If the JSON parser lets `status` be an object and the client sends `{"status":{"$ne":"PAID"}}`, the resulting filter embeds an operator rather than a scalar string. **Saying "I placed `status` inside an object, so it's safe" is false**; you must still validate type and enum membership.

### 5.2. Safe pattern: accept only allowlisted scalar values

```javascript
const ALLOWED_STATUS = new Set(["PENDING", "PAID", "CANCELLED"]);

function parseStatus(raw) {
  if (typeof raw !== "string" || !ALLOWED_STATUS.has(raw)) {
    throw new Error("Invalid status");
  }
  return raw;
}

const status = parseStatus(request.query.status);
const tenantId = authenticatedPrincipal.tenantId;

const filter = {
  tenantId,
  status
};

const result = await db.collection("orders")
  .find(filter)
  .limit(20)
  .toArray();
```

Here the client can only pick **one valid status value**. Operators and field names are locked by the application; tenant comes from identity. The example omits per-order authorization checks, error mapping, and request lifecycle management.

### 5.3. Building filters with the MongoDB Java Driver

In Java, use the driver's typed builder API rather than concatenating JSON query strings:

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Sorts.descending;

import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.conversions.Bson;

// tenantId comes from principal; status passed enum validation;
// minTotalVnd was parsed into a valid integer.
Bson filter = and(
    eq("tenantId", tenantId),
    eq("status", status),
    gte("totalVnd", minTotalVnd)
);

MongoCollection<Document> orders = database.getCollection("orders");

orders.find(filter)
    .sort(descending("createdAt", "_id"))
    .limit(20)
    .forEach(order -> {
        // Process only permitted output fields.
    });
```

`Filters.eq`/`gte` produce properly typed BSON filters. However, **the driver does not check whether the user is allowed to choose that field or value**. If the `fieldName` passed to `eq(fieldName, value)` comes straight from client input without an allowlist, unintended queries remain possible.

### 5.4. Never pass arbitrary input to `$where` or scripts

Some query engines support expression/script evaluation. In MongoDB, never build `$where` predicates from user input. There is no reason for a standard order-filter endpoint to let clients supply JavaScript predicates or arbitrary aggregation pipelines.

**The safe approach is eliminating unapproved operations entirely**, rather than trying to "escape" strings into executable database code.

## 6. Dynamic queries: allowlist fields, operators, and sorts

An admin screen may support dynamic filtering:

```json
{
  "filters": [
    { "field": "status", "op": "eq", "value": "PAID" },
    { "field": "totalVnd", "op": "gte", "value": 200000 }
  ],
  "sort": "newest",
  "limit": 20
}
```

This is an **application-defined query description**, not raw MQL/Cypher/CQL. The server maps it to database expressions via an allowlist table.

Example:

| Public field | Stored field | Allowed operators | Value type |
|---|---|---|---|
| `status` | `status` | `eq`, `in` | Enum |
| `minTotalVnd` | `totalVnd` | `gte` | Non-negative integer |
| `maxTotalVnd` | `totalVnd` | `lte` | Non-negative integer |
| `customerId` | `customerId` | `eq` | Normalized ID string |
| `city` | `shipping.city` | `eq` | Bounded-length string |
| `createdFrom` | `createdAt` | `gte` | Valid timestamp |
| `createdBefore` | `createdAt` | `lt` | Valid timestamp |

Never expose `tenantId` as a free-form filter field for clients to alter. Likewise, internal fields like `fraudScore`, `internalNotes`, or `deletedAt` must not become readable/filterable merely because they exist in the schema.

### 6.1. A builder supporting only approved query shapes

Pseudocode:

```text
buildOrderQuery(authenticatedUser, request):
    tenantId = authorization.resolveTenant(authenticatedUser)

    filter = AND(
        EQ("tenantId", tenantId),
        EQ("status", parseAllowedStatus(request.status))
    )

    if request.minTotalVnd is present:
        filter += GTE("totalVnd", parseMoney(request.minTotalVnd))

    if request.city is present:
        filter += EQ("shipping.city", normalizeCity(request.city))

    sort = {
        "newest": [createdAt DESC, _id DESC],
        "oldest": [createdAt ASC, _id ASC]
    }[parseAllowedSort(request.sort)]

    limit = parseBoundedInteger(request.limit, 1, 100, default=20)

    return TrustedQuery(filter, sort, limit, allowedProjection)
```

Every field name and operator is **selected server-side**. Clients send business intent, never arbitrary code or database structure.

### 6.2. Bounding predicate counts

Even when individual filters are valid, a client can send **thousands of OR/IN clauses** or deep nesting. Dynamic filter APIs should also cap:

- Maximum filter count, e.g., 10 predicates.
- Maximum elements in an `in` list, e.g., 50 IDs.
- Maximum AND/OR nesting depth if boolean grouping is supported.
- Maximum string length.
- Maximum sort and projection fields.
- Maximum cost or permitted aggregation types.

These numbers are **illustrative product contract examples**, not built-in limits across all NoSQL engines.

## 7. Regex, wildcards, and text search: inputs can cause massive load

A name-search feature might reach for regex:

```javascript
// Risky if userText enters regex unchecked:
db.products.find({
  name: { $regex: userText, $options: "i" }
});
```

Two distinct issues arise:

1. **Semantics:** inputs containing `.`, `*`, `^`, `$`, `[`, or `(` are interpreted as **regex syntax**, no longer literal text.
2. **Resources:** complex patterns can burn CPU, or unanchored/case-insensitive predicates miss indexes and scan huge record sets.

When the requirement is **matching literal text**, escape regex metacharacters properly for the engine and cap string length; never expose arbitrary regex power just by passing raw user text.

JavaScript example:

```javascript
function escapeRegexLiteral(value) {
  return [...value]
    .map(ch => "\\^$.*+?()[]{}|".includes(ch) ? "\\" + ch : ch)
    .join("");
}

function buildLiteralPrefixPattern(raw) {
  if (typeof raw !== "string" || raw.length < 1 || raw.length > 60) {
    throw new Error("Invalid search text");
  }
  return "^" + escapeRegexLiteral(raw);
}
```

This illustrates literal escaping; real regex behavior depends on engine and driver string handling. For large-scale text search, **text indexes or dedicated search engines** fit far better than unbounded regexes. Escaping does not replace resource limits and timeouts.

### Do not turn every text field into a regex

For an order code like `ORD-1001`, prefer **exact matching** on an indexed ID. Using "contains" regexes for ID lookups forfeits exact-lookup benefits and introduces ambiguity. Use regexes only when pattern matching is genuinely required and backed by aligned indexes and limits.

## 8. Array and path predicates must also stay server-controlled

In MongoDB, two predicates on an array of objects can match two different elements:

```javascript
// May match SKU=P10 on line A and quantity>=2 on line B.
db.orders.find({
  "items.sku": "P10",
  "items.quantity": { $gte: 2 }
});
```

When requiring **the same line item**, write:

```javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "P10",
      quantity: { $gte: 2 }
    }
  }
});
```

Similarly, never let clients pass paths like `items.$[].secretField` or arbitrary dot paths into updates. Dot notation, array filters, and update operators are **expressive query structures** that must be chosen by application code with per-field authorization.

### Missing fields, null, and empty values

Never check `if (value)` to decide whether to apply a filter, because `0`, `false`, and `""` can be **intentional user inputs**.

In MongoDB:

```javascript
{ couponCode: null }                       // null or missing
{ couponCode: { $exists: false } }         // missing
{ couponCode: { $type: "null" } }           // explicit null
{ couponCode: "" }                         // empty string
```

API contracts must define what each state means; a query builder must not silently collapse `null`, missing, and empty string into "no filter" when the domain distinguishes them.

## 9. DynamoDB: expression placeholders and filter limits

In DynamoDB, `Query` should start from a table or index partition key. Example key design:

```text
PK = "TENANT#T01#CUSTOMER#C007"
SK = "ORDER#2026-11-10T08:00:00Z#ORD-1001"
```

Illustrative Query API call using **low-level attribute values**:

```json
{
  "TableName": "Orders",
  "KeyConditionExpression": "#pk = :pk AND begins_with(#sk, :prefix)",
  "FilterExpression": "#status = :paid",
  "ExpressionAttributeNames": {
    "#pk": "PK",
    "#sk": "SK",
    "#status": "status"
  },
  "ExpressionAttributeValues": {
    ":pk": { "S": "TENANT#T01#CUSTOMER#C007" },
    ":prefix": { "S": "ORDER#" },
    ":paid": { "S": "PAID" }
  },
  "Limit": 25
}
```

Placeholders:

- `#pk`, `#sk`, `#status` reference server-chosen **attribute names**.
- `:pk`, `:prefix`, `:paid` are **typed DynamoDB attribute values**.
- `KeyConditionExpression` governs the key-based access path.
- `FilterExpression` filters **after `Query` reads items matching the key condition**; it does not turn `status` into a secondary index.

**Correctness:** a `Query` page can return fewer items than `Limit` after filtering, or an empty array while `LastEvaluatedKey` remains set. Clients must paginate with the token to gather complete results; never treat one empty page as "end of data."

**Safety:** never let clients supply `TableName`, `ExpressionAttributeNames`, `KeyConditionExpression`, or arbitrary table-wide `Scan`s. Validate value types and bounds even when bound via placeholders.

### Why parameters alone do not enforce tenant boundaries

`:pk` can be syntactically bound yet still violate authorization if taken from the client:

```text
client sends :pk = "TENANT#T02#CUSTOMER#C007"
-> request can read another tenant's data without authorization
```

The application must **construct PK from the verified principal and validated IDs**, alongside IAM and access controls where supported by architecture. Parameterization prevents values from becoming expressions; it does not grant or check business permissions.

## 10. Cassandra CQL: prepared statements and partition keys

Example Cassandra table:

```sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Query using **bind markers**:

```sql
SELECT order_id, status, total_vnd, created_at
FROM orders_by_customer
WHERE tenant_id = ?
  AND customer_id = ?
  AND created_at >= ?
  AND created_at < ?
LIMIT ?;
```

Once prepared, runtime values bind into parameter slots. Java example with DataStax Java Driver 4.x (illustrative driver syntax):

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import java.time.Instant;

String cql = """
    SELECT order_id, status, total_vnd, created_at
    FROM orders_by_customer
    WHERE tenant_id = ?
      AND customer_id = ?
      AND created_at >= ?
      AND created_at < ?
    LIMIT ?
    """;

PreparedStatement prepared = session.prepare(cql);
BoundStatement bound = prepared.bind(
    trustedTenantId,
    validatedCustomerId,
    Instant.parse("2026-11-01T00:00:00Z"),
    Instant.parse("2026-12-01T00:00:00Z"),
    20
);

session.execute(bound);
```

This uses Java text blocks (Java 15+) and the matching driver. Bound values must match Cassandra schema types. If your driver/engine version restricts binding `LIMIT`, adapt the template per API rules—**never concatenate unvalidated client numbers directly**.

### Never parameterize arbitrary identifiers

In CQL, table and column names must not be interpolated from requests:

```java
// UNSAFE if tableName is client-controlled:
String cql = "SELECT * FROM " + tableName + " WHERE tenant_id = ?";
```

Prepared statements bind **values**, not arbitrary identifiers via bind markers. When multiple tables exist, map a **business selector enum** to predefined server-side CQL templates.

### Safety also means proper partition key design

A properly parameterized CQL query can still hammer the cluster if it lacks a partition key or relies on broad `ALLOW FILTERING` scans. For "list all PAID orders by month for a tenant," a customer-keyed table fits poorly; design a **query-aligned table** or appropriate index.

**Prepared statements cannot fix a data model with the wrong partition key.**

## 11. Neo4j Cypher: parameters for values, templates for patterns

Cypher expresses graph queries using node/edge patterns:

```cypher
MATCH (c:Customer)-[:PLACED]->(o:Order)
WHERE c.tenantId = $tenantId
  AND c.customerId = $customerId
  AND o.tenantId = $tenantId
  AND o.status = $status
RETURN o.orderId AS orderId, o.status AS status
ORDER BY o.orderId
LIMIT $limit;
```

`$tenantId`, `$customerId`, `$status`, and `$limit` are driver-passed parameters. Java example:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

String cypher = """
    MATCH (c:Customer)-[:PLACED]->(o:Order)
    WHERE c.tenantId = $tenantId
      AND c.customerId = $customerId
      AND o.tenantId = $tenantId
      AND o.status = $status
    RETURN o.orderId AS orderId
    ORDER BY o.orderId
    LIMIT $limit
    """;

try (Session session = driver.session()) {
    var result = session.run(
        cypher,
        Values.parameters(
            "tenantId", trustedTenantId,
            "customerId", validatedCustomerId,
            "status", "PAID",
            "limit", 20
        )
    );
    result.list();
}
```

This shows common Java driver parameter binding; production code must also manage target database, timeouts, transactions, permissions, and result streaming.

### Why never concatenate input into Cypher?

```java
// UNSAFE:
String cypher = "MATCH (c:Customer {customerId: '" 
    + requestCustomerId
    + "'}) RETURN c";
```

Input is spliced **inside the query source code**. Special characters alter how the parser reads the statement or raise syntax errors, whereas parameterization isolates values as data.

### Labels, relationship types, and traversal depth

Clients may want to choose "which relationship to traverse." Never interpolate:

```text
MATCH (a)-[:<clientRelationshipType>*1..<clientDepth>]->(b)
```

Some Cypher versions support dynamic label/type syntax, yet parameter support, index usage, and planner behavior vary by version. The safe, predictable approach is letting clients pick a **business enum** that selects from approved server query templates:

```text
relationMode = "PURCHASES"
  -> MATCH (c:Customer)-[:PLACED]->(o:Order) ...

relationMode = "MEMBERSHIP"
  -> MATCH (u:User)-[:MEMBER_OF]->(t:Team) ...
```

For variable-length traversals, always bound:

- Starting node with verified/authorized ID.
- Allowed relationship types.
- Maximum hop count.
- Result limit.
- Fan-out and query timeout.

Even a syntactically spotless parameterized graph query can exhaust resources if clients can choose unbounded depth.

## 12. Redis: safe command arguments and key namespaces

Redis differs from document/graph engines because operations target **keys**. Example:

```redis
HSET order:T01:ORD-1001 status PAID totalVnd 520000
HGET order:T01:ORD-1001 status
HGETALL order:T01:ORD-1001
```

Applications should call Redis clients passing **command name and separate arguments**, never assembling a shell/CLI string from user input. Illustrative Java snippet:

```java
String tenantId = authenticatedPrincipal.tenantId();
String orderId = parseOrderId(requestedOrderId);
String key = "order:" + encodeKeySegment(tenantId)
           + ":" + encodeKeySegment(orderId);

// Pseudocode: call the concrete Redis client.
String status = redisClient.hget(key, "status");
```

Here `encodeKeySegment` is an **application-defined helper** ensuring IDs contain no delimiters or characters that could confuse namespaces; it is not a built-in Redis API.

### Key injection and tenant crossover

If keys follow `order:<tenant>:<orderId>` while clients can supply raw tenants or unnormalized delimiters in IDs, constructed keys can point to unintended resources. Always:

- Take tenant from a trusted principal.
- Validate ID format strictly.
- Apply consistent namespaces.
- Restrict Redis user commands/ACLs to least privilege.
- Never let clients pick command names, key patterns, or Lua scripts.

### `KEYS` and `SCAN`

A prefix lookup like:

```redis
KEYS order:*
```

scans the entire keyspace and can stall responsiveness at scale. `SCAN` iterates incrementally, **yet does not turn key scanning into a secondary index** or provide a consistent snapshot across live writes.

If your system routinely searches orders by `status` or `customerId`, build dedicated access structures (sets/sorted sets/indexes) or use a query-capable datastore—keeping main data and app indexes consistent.

## 13. JSON search DSL: never accept a raw query engine from clients

Search engines like Elasticsearch/OpenSearch expose a JSON query DSL:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "T01" } },
        { "term": { "status": "PAID" } },
        { "range": { "totalVnd": { "gte": 200000 } } }
      ]
    }
  },
  "sort": [{ "createdAt": { "order": "desc" } }],
  "size": 20
}
```

This is an expressive DSL supporting nested `bool`s, wildcards, aggregations, scripts, query strings, and more. When an endpoint only searches orders by status and price range, never accept **raw user DSL** and forward it straight to the search engine.

Risks include:

- Dropping tenant/ACL filters.
- Reading sensitive fields or other indexes.
- Running costly wildcards, regexes, or scripts.
- Requesting huge aggregations or deep sorts.
- Restructuring `bool` clauses so permission filters apply to only one branch.

**Solution:** construct the JSON DSL server-side from allowlisted fields/operators, enforce permission filters at top scope, cap `size`/sort/aggregations, enforce query cost limits, and apply role/index permissions. Sending valid JSON never makes a query safe by itself.

### Distinguishing search text from query syntax

A UI `queryText` box usually holds **plain user search words**, not a query-string expression with operators. Passing raw user input to `query_string` lets special characters act as operators. For standard text search, use plain full-text APIs configured for safe text handling instead of exposing full query syntax.

## 14. Validation: checking type, range, and meaning

Validation must run before building queries. For Section 4's API:

| Parameter | Valid example | Inputs to reject | Check |
|---|---|---|---|
| `status` | `PAID` | Object `{"$ne":"PAID"}`, unknown enum | String in allowlist |
| `minTotalVnd` | `200000` | `-10`, `NaN`, out-of-bounds number | Bounded non-negative integer |
| `limit` | `20` | `0`, `-1`, `1000000` | Integer 1–100 |
| `sort` | `newest` | `internalScore`, query object | Enum `newest/oldest` |
| `customerId` | `C007` | Object, oversized string | String type, format, length |
| `city` | `Hanoi` | Regex/script sent as object | Normalized literal string |
| `createdFrom` | ISO 8601 timestamp | Invalid date, ambiguous timezone | Strict parse, timezone rules |

### 14.1. Never let type coercion create surprises

In JavaScript:

```javascript
function parseLimit(raw) {
  if (raw === undefined) return 20;

  if (typeof raw !== "string" || !/^[0-9]+$/.test(raw)) {
    throw new Error("limit must be a decimal integer");
  }

  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 1 || value > 100) {
    throw new Error("limit out of range");
  }
  return value;
}
```

With HTTP query-string parsers, specify behavior when clients send **repeated parameters**, such as `limit=20&limit=1000`. Frameworks may return a string, an array, or the last value; APIs should define expectations explicitly and **reject unexpected structures**.

### 14.2. Time zones and date intervals

When filtering "all orders in November in Vietnam time," never apply UTC midnight directly to local date strings without conversion. Identify the business timezone and compute exact instants:

\[
\text{createdAt} \ge \text{start}
\quad \land \quad
\text{createdAt} < \text{nextStart}
\]

Half-open intervals avoid depending on millisecond resolution at day ends. All readers and writers must agree on timestamp types and units.

### 14.3. String normalization must be intentional

Trimming, lowercasing, Unicode normalization, collation, and accent/case folding alter search semantics. For **identifiers**, enforce explicit ID normalization rules; for **human names**, avoid silently merging distinct strings when exactness matters.

**Validation checks what a value means, not merely whether it parses.**

## 15. API contracts: limiting the query surface exposed to clients

Two API styles:

### Task-oriented business APIs

```http
GET /api/orders/{orderId}
GET /api/customers/{customerId}/orders?status=PAID&cursor=...&limit=20
GET /api/orders/summary?month=2026-11
```

Explicit endpoints let the backend choose keys, indexes, query shapes, and permission rules proactively. Usually the easiest style to govern for product APIs.

### Generic query APIs

```http
POST /api/query
Content-Type: application/json

{
  "collection": "orders",
  "where": { "...": "..." },
  "sort": { "...": "..." }
}
```

Generic query APIs can help in tightly protected internal admin/analytics tools, yet expose a **much larger attack surface**. They demand a restricted DSL, dedicated parser/validator, dataset/field authorization, cost caps, and datastore access controls. Never expose a full database query proxy to end-user applications.

### Choose safe response projections

Returning full documents and trimming fields in the frontend leaks sensitive data over the wire. Project permitted fields on the server:

```javascript
db.orders.find(
  { tenantId: "T01", status: "PAID" },
  {
    _id: 1,
    status: 1,
    totalVnd: 1,
    createdAt: 1
  }
);
```

Projection limits only which fields are fetched or emitted by the query; **access permissions must be enforced at the proper authorization layer**, alongside least-privilege DB credentials where possible.

## 16. Authorization: parameterization is not access control

Suppose a query is parameterized:

```cypher
MATCH (o:Order {orderId: $orderId})
RETURN o;
```

This query is **structurally safer**, yet a T01 user can still submit a T02 `orderId` and read it if the app omits ownership checks. That is **broken object-level authorization (BOLA/IDOR)**, distinct from injection.

Rule to enforce:

```text
allowRead(user, order) =
    user.isAuthenticated
    AND order.tenantId == user.tenantId
    AND authorization.canReadOrder(user, order)
```

### 16.1. Enforcing permission predicates inside the query path

MongoDB example:

```javascript
const order = await orders.findOne({
  _id: validatedOrderId,
  tenantId: authenticatedPrincipal.tenantId
});
```

If access also depends on owner or role, include those predicates or verify against an authoritative source. In systems with lagging read models, **permission metadata may lag**; verify current permissions before returning sensitive data.

### 16.2. Never let OR drop the tenant condition

Broken authorization:

```javascript
// Second branch lacks tenant constraint.
{
  $or: [
    { tenantId: "T01", status: "PAID" },
    { status: "PENDING" }
  ]
}
```

Conceptually correct:

```javascript
{
  tenantId: "T01",
  $or: [
    { status: "PAID" },
    { status: "PENDING" }
  ]
}
```

The example hardcodes T01 for illustration; real code reads it from the principal. Tenant constraints must govern **every branch** of a query, including dynamic filters, sorts, aggregations, and search modes.

### 16.3. Defense in depth

Beyond the query builder:

- Least-privilege database accounts.
- Separate databases/collections/indexes/namespaces when strong isolation is required.
- Restricted network access and client secrets.
- Authorization checks on every read path, including direct ID lookups.
- Avoid leaking existence of cross-tenant IDs via overly detailed error messages.
- Guard caches, search indexes, and export paths.

**No single `tenantId` filter alone replaces a complete authorization model.**

## 17. Safety conditions for write operations

Query inputs affect not just `find`, but also `update`, `delete`, and `upsert`.

### 17.1. Updates must use identity filters and business preconditions

Dangerous:

```javascript
// UNSAFE: user supplies arbitrary filter and update.
await orders.updateMany(request.body.filter, request.body.update);
```

An order-status endpoint should specify:

```javascript
const result = await orders.updateOne(
  {
    _id: validatedOrderId,
    tenantId: authenticatedPrincipal.tenantId,
    status: "PENDING",
    version: expectedVersion
  },
  {
    $set: {
      status: "PAID",
      paidAt: new Date()
    },
    $inc: { version: 1 }
  }
);

if (result.matchedCount !== 1) {
  // Not found, unauthorized, different status, or version conflict.
  // Return response per API contract; never assume update succeeded.
}
```

Even this only illustrates **single-document atomic write**. Real payment finalization also requires transaction verification, deduplication, and cross-service coordination; never let a client call an endpoint to set `PAID` directly without genuine payment verification.

### 17.2. Preventing mass assignment

If an API passes the whole request body into `$set: request.body`, clients can inject forbidden fields like `tenantId`, `role`, `paidAt`, `adminOnly`, or `balance`.

Map **only explicitly permitted fields**:

```javascript
const patch = {};

if (typeof request.body.shippingNote === "string") {
  patch.shippingNote = request.body.shippingNote;
}

// Never place tenantId/status/paidAt from body into $set.
await orders.updateOne(
  {
    _id: validatedOrderId,
    tenantId: authenticatedPrincipal.tenantId
  },
  { $set: patch }
);
```

In production, handle empty patches, length limits, and **missing vs `null` vs empty string** semantics per API contract.

### 17.3. Conditional deletes

`deleteMany({})` is catastrophic if a query builder can emit an empty filter from user input. Order-delete APIs should require exact identifiers and allowed states, e.g.:

```javascript
db.orders.deleteOne({
  _id: validatedOrderId,
  tenantId: trustedTenantId,
  status: "DRAFT",
  version: expectedVersion
});
```

Here `DRAFT` illustrates a deletion policy condition. Check `deletedCount`, and never fall back to `deleteMany({})` on misses.

### 17.4. PUT/PATCH vs replace

Do not confuse patching a few fields with replacing an entire document. Omitting `shipping.city` in a PATCH body means "leave unchanged," whereas in a full replacement it removes the field. That is a question of **API semantics** and data integrity, not just injection safety.

## 18. Query cost: input constraints must bound resources

An authorization-valid query can still become a **resource Denial of Service** if clients can pick overly broad shapes.

### 18.1. Bounding pagination

Set a max `limit`, e.g., 100. For large datasets, prefer keyset/continuation tokens over deep `skip`/offset.

```text
GET /api/orders?limit=20&cursor=<opaque-cursor>
```

Bind cursors to filters, sort order, and permission scope. If tampering with a cursor could jump to another tenant, sign/integrity-protect the cursor or store cursor state server-side. Never treat plain Base64 as a security signature.

### 18.2. Bounding value sets and query breadth

For `$in`/OR, cap list/branch counts; for aggregations, cap time spans, group counts, payload sizes, and permitted operators. Never expose heavy compute like scripts, deep traversals, or massive joins on public endpoints.

### 18.3. Timeouts and cancellation

Where supported by DB/driver, enforce **operation timeouts**, request deadlines, connection caps, and query cancellation when clients disconnect. Tune timeouts to SLAs and query profiles; timeouts never turn an unindexed query into a good design.

### 18.4. Rate limits, quotas, and concurrency

Enforce per-user/tenant/API-key limits on expensive queries. One tenant hammering heavy aggregations must not starve other tenants. Route large analytical computations through queues or async report endpoints.

### 18.5. Aligned indexes and access paths

- MongoDB: inspect `explain("executionStats")` and compound indexes matching filter/sort.
- DynamoDB: design partition/sort keys and GSIs around access patterns; never rely on `FilterExpression` to save item reads.
- Cassandra: design tables around partition keys; never rely on `ALLOW FILTERING` as a default fix.
- Neo4j: locate start nodes via indexed IDs and cap hops/fan-out.
- Redis: look up by key; avoid scanning keyspaces for frequent queries.

**Input validation is the safety layer; query planning and indexing are the performance layer. You need both.**

## 19. Safe end-to-end endpoint pattern from HTTP to MongoDB

Node.js example showing the full request path. Assumes upstream middleware authenticated the request and populated `req.auth.tenantId` from trusted server identity, never client payload.

```javascript
const ALLOWED_STATUS = new Set(["PENDING", "PAID", "CANCELLED"]);

function parseEnum(value, options, fallback) {
  if (value === undefined) return fallback;
  if (typeof value !== "string" || !options.has(value)) {
    throw new Error("Invalid enum value");
  }
  return value;
}

function parseIntInRange(value, min, max, fallback) {
  if (value === undefined) return fallback;
  if (typeof value !== "string" || !/^[0-9]+$/.test(value)) {
    throw new Error("Expected unsigned decimal integer");
  }
  const number = Number(value);
  if (!Number.isSafeInteger(number) || number < min || number > max) {
    throw new Error("Integer out of range");
  }
  return number;
}

async function listOrders(req, res) {
  const tenantId = req.auth.tenantId; // Trusted identity context.
  const status = parseEnum(req.query.status, ALLOWED_STATUS, "PAID");
  const minTotalVnd = parseIntInRange(
    req.query.minTotalVnd, 0, 1_000_000_000_000, 0
  );
  const limit = parseIntInRange(req.query.limit, 1, 100, 20);

  const SORT_OPTIONS = {
    newest: { createdAt: -1, _id: -1 },
    oldest: { createdAt: 1, _id: 1 }
  };
  const sortName = req.query.sort ?? "newest";
  if (typeof sortName !== "string"
      || !Object.prototype.hasOwnProperty.call(SORT_OPTIONS, sortName)) {
    throw new Error("Invalid sort");
  }

  const filter = {
    tenantId,
    status,
    totalVnd: { $gte: minTotalVnd }
  };

  const result = await req.app.locals.db.collection("orders")
    .find(filter, {
      projection: {
        _id: 1, status: 1, totalVnd: 1, createdAt: 1
      }
    })
    .sort(SORT_OPTIONS[sortName])
    .limit(limit)
    .maxTimeMS(2000)
    .toArray();

  res.json({ items: result });
}
```

**Design highlights:**

1. Parsers accept only scalar strings for query params and validate bounds.
2. Clients cannot supply raw MQL operators, field names, or sort objects.
3. Tenant comes from the authenticated principal.
4. Projection restricts output fields.
5. Sort picks only from two fixed server templates.
6. Limit and timeout are bounded.

This is an **educational example**, not a complete route: production needs HTTP 400 error mapping, sanitized error responses, per-order role checks, connection management, cursor pagination, rate limiting, request cancellation, and monitoring. Across driver versions, timeout configuration methods vary—check your active driver docs.

### Matching index design

For a query filtering `tenantId`, `status`, ranging `totalVnd`, and sorting `createdAt`, **measure with `explain`** to choose indexes. No single compound index is universally optimal for every filter/range/sort combination; key order trades off selectivity vs sort avoidance, especially with range predicates.

Two candidate designs to benchmark:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});

db.orders.createIndex({
  tenantId: 1,
  status: 1,
  totalVnd: 1
});
```

One emphasizes chronological ordering; the other emphasizes total-amount range filtering. Keeping one or both depends on dominant traffic, data distribution, write rate, and `explain` output—never create indexes blindly from examples.

## 20. Logging and observing queries without leaking data

When protecting a query API, know **which query shapes run and which drive load**, without logging sensitive user data.

An observation record might contain:

```json
{
  "queryName": "ListOrdersByStatus",
  "requestId": "req-1234",
  "filterShape": "tenantId:eq,status:eq,totalVnd:gte",
  "sortMode": "newest",
  "limit": 20,
  "durationMs": 48,
  "resultCount": 12,
  "status": "OK"
}
```

Never log `Authorization` headers, PII, addresses, full document contents, or raw user filters by default. For incident investigation, use access-controlled audit logs with proper retention.

### Signals to monitor

| Metric | Meaning |
|---|---|
| p50/p95/p99 query latency by endpoint name | User-perceived latency |
| Requests rejected for invalid filters | Input quality or probing attempts |
| Rate-limited or timed-out requests | Query cost exceeding budgets |
| Documents/keys/index entries read vs returned | Access-path efficiency |
| Collection scan / heavy query ratio | Candidates for indexing or API caps |
| Authorization failure counts | Out-of-scope probing |
| Cursor/pagination error rate | Cursor contract mismatches |
| Search/read-model lag | Read freshness expectations |

Avoid placing `userId`, `orderId`, or long query strings into **metric labels**, which explodes cardinality; keep detailed IDs in access-controlled audit logs.

## 21. Security testing for query APIs

Testing only the "happy path" is insufficient. Build test suites covering input safety and query correctness.

### 21.1. Unexpected types and operators

Cases to reject or handle per contract:

```json
{ "status": { "$ne": "PAID" } }
{ "status": ["PAID", "PENDING"] }
{ "limit": "-1" }
{ "limit": "99999999" }
{ "minTotalVnd": "NaN" }
{ "sort": { "$natural": 1 } }
```

If `status` expects a single string enum, reject objects and arrays. To support multiple statuses, create an explicit `statuses` parameter with capped array length and per-item enum checks.

### 21.2. Structurally dangerous inputs

Test sending raw MongoDB operators, sensitive field names, many OR branches, complex regexes, internal-field projections, unsupported sort fields, excessive graph depths, or query-string syntax tricks. Verify the **server never turns inputs into arbitrary operators, identifiers, or scripts**.

### 21.3. Tenant and object authorization

A T01 user tries reading a T02 ID:

```text
GET /api/orders/ORD-2001
authenticated tenant: T01
expected: never return T02's document
```

Test not only list endpoints, but also by-ID lookups, exports, analytics, search, graph traversals, caches, and internal helper routes.

### 21.4. Performance and large-data cases

- Final page of paginated/cursor results.
- Filters matching very few records.
- Huge partitions or high-degree graph nodes.
- Many concurrent heavy queries.
- Queries exceeding timeout; client disconnects mid-stream.
- Lagging indexes or read models right after writes.

### 21.5. Updates and deletes

- PATCH sending forbidden fields like `tenantId` or `paidAt`.
- PATCH omitting fields vs sending `null`/`""`.
- Concurrent writes with stale versions; ensure conflicts do not overwrite newer state.
- Empty delete filters; must never fall back to wiping the collection.
- Retried write requests; verify idempotency and business state.

These tests verify **structural safety, authorization, data accuracy, and resource caps**, not just one narrow injection vector.

## 22. Practice exercises

### Exercise 1 — Classify mutable vs fixed query parts

Examine query:

```javascript
{
  tenantId: "T01",
  status: "PAID",
  totalVnd: { $gte: 200000 }
}
```

Classify which parts are field names, operators, and values; which parts must stay server-controlled; and where `tenantId` should originate.

### Exercise 2 — Blocking operator injection

An endpoint runs `find({status: req.body.status})`. Client sends:

```json
{ "status": { "$ne": "PAID" } }
```

Explain why this is no longer filtering `status = PAID`. Write a validator accepting only `PENDING`, `PAID`, or `CANCELLED` and rejecting any non-scalar-string input.

### Exercise 3 — Designing a filter builder

An API accepts `status`, `minTotalVnd`, `city`, and `sort`. Design an allowlist table, data types, bounds, and MongoDB field mappings. Add a fixed tenant predicate sourced from the authenticated principal.

### Exercise 4 — Key conditions vs filters

In DynamoDB, one partition holds 10,000 orders for a customer, only 100 of which are `PAID`. A developer uses `FilterExpression` on status. Why are many items still read before filtering? When should you add a GSI or status-aligned copy? Why is `Items=[]` insufficient to conclude pagination ended?

### Exercise 5 — Prepared statements in CQL

Write a CQL query fetching orders by `tenant_id`, `customer_id`, and a `created_at` range using bind markers. Why must you never concatenate table names from client input even when using prepared statements for values?

### Exercise 6 — Cypher and traversal bounds

Given graph `Customer -PLACED-> Order -HAS_LINE-> OrderLine`. Write a parameterized Cypher query finding `PAID` Orders for a Customer within the current tenant. Explain how to bound hops if the app allows indirect relationship searches.

### Exercise 7 — Regex and text search

A user types `.*` into a product-name search box. If the app passes it directly into `$regex`, how does query meaning change? Propose literal-text matching with validation and escaping, or switching to a proper text search index.

### Exercise 8 — Testing by-ID endpoints

User T01 requests `GET /api/orders/ORD-2001`, where the order belongs to T02. The query parameterized the ID yet omitted tenant filtering. Identify the vulnerability and fix the access path.

### Exercise 9 — Guarding delete operations

An API accepts an arbitrary `filter` and runs `deleteMany(filter)`. Propose a safe contract for deleting draft orders by `orderId`, tenant, status, and `expectedVersion`. Why must it never wipe the whole collection if the filter misses?

### Exercise 10 — Query budgets

Design a product search endpoint allowing filters on price, category, and name. Specify bounds for page size, search text length, category count, timeout, rate limit, sort options, and handling overly wide time ranges.

## 23. Summary

NoSQL spans diverse query languages and APIs: **MQL** for documents, **Redis commands** for key–value, **DynamoDB expressions** for keys/items, **CQL** for wide-column, **Cypher** for graphs, and **JSON DSLs** for search. Each differs in how conditions are expressed, indexes are used, pages are traversed, and queries are constrained.

Universal principles for safe input handling:

1. **Separate query structure from values:** structure is server-defined; values are validated then bound.
2. **Parameterization does not replace authorization:** tenant, roles, and object permissions must be enforced on every read/write path.
3. **Allowlist fields, operators, and sorts:** never let clients turn raw objects, identifiers, scripts, or graph patterns into arbitrary queries.
4. **Cap resources:** pagination, input lengths, filter counts, hop depth, timeouts, and rate limits.
5. **Align access patterns with the datastore:** indexes, partition keys, GSIs, bounded graph traversals, or app-managed indexes.
6. **Protect the write path too:** conditional updates/deletes, version guards, mass-assignment prevention, and idempotency.
7. **Measure and test:** invalid types, cross-tenant probes, overly broad shapes, and lagging read states.

A **syntactically valid** query is not automatically **semantically right**, **properly authorized**, or **cost-safe**. Safe API design means defining precisely **what users may ask**, **which operations the database may execute**, and **which results may leave the system**.
