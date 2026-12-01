# Safe Query APIs, Prepared/Bound Statements, and Equivalent Mechanisms

A Java application connecting to NoSQL routinely accepts data from HTTP requests and passes it into queries: `tenantId`, `orderId`, time ranges, statuses, search keywords, and page sizes. If these values are concatenated directly into a **query language string**, user-supplied input can be interpreted as **syntax**, **operators**, or **part of the query structure**. That is a form of *injection*, and it is not limited to SQL.

In Cassandra, you use **CQL prepared and bound statements**. In MongoDB, you typically use **typed BSON filter/aggregation builders**. In DynamoDB, you use **expression attribute names and values**. With Redis, you use **parameterized command APIs** and clearly scoped keys. With Neo4j/Cypher or Couchbase SQL++, you use driver **parameter binding**. Though the APIs differ, they all follow one rule:

> **The program defines the query structure; untrusted data may enter only at clearly defined value positions.**

Still, prepared or bound statements **do not automatically solve** authorization, cross-tenant data leaks, overly expensive queries, bad routing keys, consistency, timeouts, retries after unknown write outcomes, or letting callers pick arbitrary table or operator names.

This lesson belongs to the **Java Integration** chapter of the **NoSQL Database** module. We will move from the threat model and safe Java idioms across multiple NoSQL engines to dynamic search, pagination, load bounding, testing, and production design choices.

---

## 1. What Must a Real Endpoint Protect?

Suppose an order service exposes:

```http
GET /api/orders?customerId=c42&status=PAID&limit=20
Authorization: Bearer ...
```

A proper handler must:

1. Authenticate the caller and derive `tenantId` **from the verified auth context**.
2. Validate `customerId`, `status`, and `limit` for type, length, and value bounds.
3. Build the query using **pre-selected fields and operators**.
4. Place request values into positions **bound/encoded strictly as values**.
5. Always restrict the query to the authorized tenant or owner.
6. Use an index or partition key to avoid cluster-wide scans.
7. Bound result counts, deadlines, and query resources.
8. Return matching records with only fields permitted for exposure.
9. Emit metrics and handle errors without leaking sensitive data.

Security covers **confidentiality, integrity, and availability**. Preventing injection protects only one part of the attack surface.

### 1.1. Never Confuse "Data Sender" with "Authority"

A client may send:

```json
{
  "tenantId": "tenant-vip",
  "customerId": "c42"
}
```

Yet `tenantId` in the request body **does not prove** the caller belongs to that tenant. A perfectly bound query can still leak data cross-tenant if the app trusts client-supplied tenant fields.

---

## 2. "Prepared Statement" Does Not Mean the Same Thing in Every NoSQL System

| System or interface | Typical Java mechanism | Key point |
| --- | --- | --- |
| Cassandra CQL | `CqlSession.prepare(...)` → `PreparedStatement.bind(...)` | CQL structure is prepared; values pass through bind markers |
| MongoDB | `Filters.eq/and/gte`, `Aggregates.match`, typed BSON APIs | Builds fixed BSON structure; passes input into value slots |
| Spring Data MongoDB | `Query`, `Criteria`, query methods | Framework constructs BSON; you must still control fields, operators, and tenant |
| DynamoDB AWS SDK | `KeyConditionExpression` + `ExpressionAttributeValues/Names` | Placeholders for values and attribute names inside expressions |
| Neo4j Cypher | `session.run(query, parameters)` | Separate parameter map instead of concatenating literals into Cypher |
| Couchbase SQL++ | SDK named/positional parameters | SQL++ query uses placeholders for values |
| Redis | `GET/SET/HGET` via parameterized APIs; scripts with `KEYS`/`ARGV` | No SQL query to prepare for basic commands; code controls commands and keyspace |
| Elasticsearch/OpenSearch | Client typed query DSL/builders | Code builds query structure, inputs are values; raw DSL from clients is risky |
| JDBC SQL (comparison) | `Connection.prepareStatement()` + setters | Same value-binding idea, yet **not the API for every NoSQL system** |

**Stop looking for a method literally named `prepareStatement()` on every driver.** Ask instead which API guarantees inputs stay values and cannot become new operators or syntax.

### 2.1. Structure Differs from Values

A query has three parts:

- **Fixed structure:** data source, fields, operators, filter composition.
- **Variable values:** `tenantId`, IDs, dates, statuses.
- **Controlled structural choices:** sort field, filter kind, allowed collection.

The second group should be bound. The third group generally **cannot be bound as values** and requires allowlists, enums, or fixed query templates.

---

## 3. How Does NoSQL Injection Happen?

Injection occurs when caller input becomes **syntax controlling query logic** rather than remaining pure data.

CQL concatenation example:

```java
String cql =
    "SELECT * FROM commerce.orders WHERE tenant_id = '" +
    tenantId +
    "' AND order_id = " +
    orderId;
```

If `tenantId` contains quotes or special syntax, the CQL structure can be altered or broken. Never concatenate strings like this, even when the endpoint requires an authenticated user.

In document NoSQL databases, risk also comes from **client-supplied JSON objects**:

```json
{
  "username": {
    "$ne": null
  }
}
```

If an API expects `username` to be a string yet accepts the object above and passes it straight into a filter as **query structure**, `$ne` becomes a "not equal" operator. Exact impact depends on how the server converts JSON to BSON and invokes the driver; merely having `"$ne"` inside a string value does not automatically cause injection.

### 3.1. Four Threat Categories

1. **Concatenating literals into query text:** CQL, Cypher, SQL++, or string-built JSON queries.
2. **Accepting raw query objects from clients:** client controls `$or`, `$ne`, `$regex`, pipeline stages, scripts, etc.
3. **Letting clients pick identifiers or operators:** collection names, field names, sort directions, join conditions.
4. **Allowing valid yet prohibitively expensive queries:** unbounded scans, heavy regexes, CPU-heavy pipelines, deep pagination.

Value binding directly addresses only **values being interpreted as syntax**. The other three require additional guards.

---

## 4. Value Binding Differs from String Escaping

An error-prone approach is sanitizing strings manually:

```java
String escaped = userInput.replace("'", "''");
String query = "SELECT ... WHERE name = '" + escaped + "'";
```

Even if escaping is accurate for one syntax, it breaks easily when:

- Quote or syntax rules vary across dialects.
- Queries mix types: strings, UUIDs, timestamps, collections, blobs.
- Another code path escapes differently.
- A query DSL does not use SQL-style quoting.
- A developer forgets to escape in another endpoint.

**Binding** separates values from syntax and lets the driver/protocol encode typed data safely into designated slots.

### 4.1. Contrasting Examples

Avoid:

```java
String statement =
    "SELECT status FROM commerce.orders WHERE tenant_id = '" +
    tenantId + "'";
```

Prefer:

```java
PreparedStatement p = session.prepare(
    "SELECT status FROM commerce.orders WHERE tenant_id = ?"
);
BoundStatement b = p.bind(tenantId);
ResultSet result = session.execute(b);
```

This shows CQL on Cassandra Java Driver 4.x; the table/schema and session must already exist.

### 4.2. Prepared Does Not Mean "Any Input Is Safe"

If a client sends 10 MB of text inside a bound parameter, the driver encodes it as a valid value while the backend still pays in network, RAM, and CPU. Always validate **size, domain bounds, element counts, and request rates**.

---

# Part I — CQL Prepared/Bound Statements with Java

## 5. Lifecycle of Preparing and Executing a CQL Query

In a DataStax/Apache Cassandra Java Driver v4 style application, the standard flow is:

```text
Application startup
       |
       v
Create CqlSession
       |
       v
Prepare CQL query shape
       |
       v
Retain PreparedStatement for reuse
       |
       +-----------------------------+
       |                             |
       v                             v
Request A                       Request B
bind(valueA)                    bind(valueB)
       |                             |
       v                             v
BoundStatement A                 BoundStatement B
       |                             |
       v                             v
Execute on the managed session
```

**`PreparedStatement`** represents the protocol-prepared query template. **`BoundStatement`** carries the values for one execution.

### 5.1. Prepare Once Per Stable Query Shape

Calling `session.prepare(...)` on every request for the same CQL string adds unnecessary round trips and metadata overhead. Normally prepare query shapes during repository/DAO initialization and call `bind(...)` per request.

### 5.2. Bind Per Request

Never share a single mutable bound statement from Request A, mutate it, and pass it to Request B. Create a fresh `BoundStatement` from the prepared template per request.

### 5.3. Session Lifecycle

`CqlSession` is normally managed as a shared application resource and closed on service shutdown. Never open and close a new session on each request.

---

## 6. Creating a Cassandra Table for the Examples

Illustrative schema in a lab environment:

```sql
CREATE KEYSPACE IF NOT EXISTS commerce
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE IF NOT EXISTS commerce.orders_by_id (
    tenant_id text,
    order_id uuid,
    customer_id text,
    status text,
    total_minor_units bigint,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

`dc1` and replication factor `3` are **lab assumptions**, not copy-paste production settings for every cluster. Actual datacenter names, replication strategies, and keyspace ownership must match your deployment.

### 6.1. Query Key

`(tenant_id, order_id)` forms a composite partition key. To look up an order by point query, the application must supply both parts.

### 6.2. Preparing Does Not Fix a Query Missing the Partition Key

A prepared statement can still reflect a bad data model or trigger expensive scans if routing keys are omitted. **Syntactic safety** and **partition efficiency** are separate concerns.

---

## 7. Java: Repository Using `PreparedStatement` and `BoundStatement`

Example using Cassandra Java Driver 4.x packages. Assumes the project has configured the driver, datacenter, contact points, and the table above.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

public final class CassandraOrderRepository {
    private final CqlSession session;
    private final PreparedStatement findByKey;

    public CassandraOrderRepository(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.findByKey = session.prepare(
            "SELECT tenant_id, order_id, status, total_minor_units " +
            "FROM commerce.orders_by_id " +
            "WHERE tenant_id = ? AND order_id = ?"
        );
    }

    public Optional<String> findStatus(
            String authorizedTenantId,
            UUID orderId
    ) {
        Objects.requireNonNull(authorizedTenantId);
        Objects.requireNonNull(orderId);

        BoundStatement statement = findByKey.bind(
            authorizedTenantId, orderId
        );

        ResultSet results = session.execute(statement);
        Row row = results.one();

        return row == null
            ? Optional.empty()
            : Optional.ofNullable(row.getString("status"));
    }
}
```

### 7.1. Where Does Each Protection Live?

- `findByKey` defines a **fixed CQL template**.
- `bind(...)` places `authorizedTenantId` and `orderId` strictly into value slots.
- The driver handles encoding for `text` and `uuid`.
- The repository does not pull tenant IDs from arbitrary requests; it **receives an already-authorized tenant from the application/service layer**.
- The query includes the full partition key, targeting the right logical partition.

### 7.2. Illustrative Session Initialization

```java
try (CqlSession session = CqlSession.builder().build()) {
    CassandraOrderRepository repo =
        new CassandraOrderRepository(session);

    Optional<String> status = repo.findStatus(
        "tenant-a",
        UUID.fromString(
            "11111111-1111-1111-1111-111111111111"
        )
    );
}
```

In real environments, `CqlSession.builder().build()` requires valid driver configuration; normally the session is provided by DI/container rather than created in a controller.

### 7.3. Never Bind Table or Column Names as Values

This **does not** work as the author might hope:

```java
String cql = "SELECT * FROM ? WHERE tenant_id = ?";
```

A bind marker in the table-name position does not turn `"orders_by_id"` into a valid SQL/CQL identifier. **Identifiers are not ordinary data values.**

---

## 8. Positional vs Named Bind Markers

Some query APIs allow naming markers instead of relying strictly on parameter position.

CQL example:

```sql
SELECT status
FROM commerce.orders_by_id
WHERE tenant_id = :tenantId
  AND order_id = :orderId;
```

Where supported by the API/driver, `BoundStatement` can bind values by marker name with the matching typed setter.

### 8.1. Parameter Order Is a Maintenance Risk

When two columns are both `text`, swapping `tenantId` and `customerId` causes no type error yet silently returns wrong results.

Mitigations:

- Use named markers where appropriate.
- Follow consistent repository parameter contracts.
- Test with distinct IDs across columns.
- Use domain value objects to prevent argument swaps.

### 8.2. Data Types Must Match Schema

If a column is `uuid`, do not pass everything as strings expecting the engine to guess. Parse and validate `UUID` before binding.

### 8.3. `null` and `UNSET` Are Not Always Equivalent

In Cassandra Driver/CQL, `null` and unset values carry distinct semantics, especially in writes and updates. Never equate an unbound marker, a `null` marker, and an omitted field across all operations; check your exact protocol and driver version.

---

## 9. Prepared Statements and Performance

Prepared statements reuse metadata and avoid repeated parsing at the protocol level, yet **they do not make every query fast**.

A query with a bad partition key, huge row scans, or missing indexes remains slow even when prepared.

### 9.1. Healthy Preparation Pattern

- Fixed, finite number of query shapes.
- Prepared at startup or on first use through a managed cache.
- Different bound values per request.
- Never embed concrete values into CQL strings and generate thousands of distinct prepared shapes.
- Monitor prepared metadata/cache behavior across nodes.

### 9.2. Schema Changes

On schema changes, node restarts, or evicted prepared caches, the driver/protocol may need to **reprepare**. Never write a custom unbounded retry loop around `UNPREPARED`; rely on built-in driver handling and monitor incidents.

### 9.3. Partition Hotspots

All traffic from one massive tenant hitting a single partition can overload nodes even when every query is prepared. Evaluate key selection, bucketing/salting, and workload balance rather than treating prepared statements as a cure for hot partitions.

---

## 10. Conditional CQL `UPDATE` and Prepared Statements

An invariant such as "cancel an order only while it is `PENDING`" must be checked at **write time**. Safe value binding alone does not enforce business invariants.

Illustrative CQL lightweight transaction (LWT):

```sql
UPDATE commerce.orders_by_id
SET status = ?
WHERE tenant_id = ?
  AND order_id = ?
IF status = ?;
```

Java:

```java
PreparedStatement changeStatus = session.prepare(
    "UPDATE commerce.orders_by_id SET status = ? " +
    "WHERE tenant_id = ? AND order_id = ? " +
    "IF status = ?"
);

BoundStatement statement = changeStatus.bind(
    "CANCELLED",
    authorizedTenantId,
    orderId,
    "PENDING"
);

ResultSet result = session.execute(statement);
boolean applied = result.wasApplied();
```

### 10.1. Three Distinct Protections

1. **Bound values:** prevent inputs from becoming CQL syntax.
2. **Partition key:** pinpoints the right logical object.
3. **`IF` condition:** enforces the precondition at the storage authority per LWT semantics.

None of the three replaces the other two.

### 10.2. Write Timeouts Can Leave Unknown Outcomes

If `execute` times out after the server applied the conditional update, the application cannot assume it failed. Re-read state/version under the appropriate consistency policy or use operation IDs/reconciliation.

### 10.3. Cost of Conditional Writes

LWT incurs coordination latency and scope constraints. Use it where invariants require it rather than blindly on every write "just to be safe."

---

## 11. Dynamic CQL Queries: Why Not Just Append `ALLOW FILTERING`?

A client-driven search API might ask for:

```text
status=PAID
country=VN
createdAfter=...
```

If the schema routes by `(tenantId, orderId)`, you cannot simply build a dynamic CQL string to search orders by `status` cluster-wide.

### 11.1. Preparing Does Not Fix the Query Model

```sql
SELECT *
FROM commerce.orders_by_id
WHERE status = ? ALLOW FILTERING;
```

Even with bound markers and an engine config that permits it, the query may scan broadly, spiking p99 latency and hitting many partitions. Never treat `ALLOW FILTERING` as a default solution for production endpoints.

### 11.2. Model Tables Around Access Patterns

For example, an `orders_by_customer` table keyed by tenant/customer/time bucket serves customer order history cleanly. Queries carrying the full partition key preserve locality.

### 11.3. Never Let Clients Supply CQL Predicates

If a client can send a "CQL where clause," binding a few values will not stop operators, `ALLOW FILTERING`, or unauthorized tables/schemas.

---

# Part II — MongoDB Java Driver: Typed BSON Query Builders

## 12. MongoDB Does Not Require CQL-Style "Prepare"

MongoDB executes queries via BSON documents and commands. In the synchronous Java driver, common builders include:

- `Filters.eq`, `Filters.and`, `Filters.gte`, `Filters.lt`.
- `Sorts.ascending/descending/orderBy`.
- `Projections.include/exclude/fields`.
- `Updates.set/inc/combine`.
- `Aggregates.match/group/project`.
- `MongoCollection.find`, `aggregate`, `updateOne`, etc.

These builders construct **typed BSON query structures**, placing Java values (`String`, `UUID`, `Date`, `Number`, `ObjectId`) directly as typed values. No server-side `PreparedStatement` is needed for this pattern.

### 12.1. Safe Example

```java
Bson filter = Filters.and(
    Filters.eq("tenantId", authorizedTenantId),
    Filters.eq("customerId", customerId),
    Filters.eq("status", "PAID")
);
```

`customerId` sits strictly in the **value slot of `$eq`**, never inside a raw JSON string parsed into new operators.

### 12.2. Risky Pattern

Never build queries via:

```java
String json =
    "{\"customerId\": \"" + clientInput + "\"}";
Document filter = Document.parse(json);
```

Input can break JSON quoting or inject unintended structures. Likewise, never accept an arbitrary client JSON filter object and execute it directly without validating allowed fields and operators.

### 12.3. A String Containing `"$ne"` Is Not Automatically an Operator

If a client sends literal `"$ne"`, `Filters.eq("status", "$ne")` searches for `status` equal to the **string** `"$ne"`. Risk arises when input enters a **BSON operator structure slot** or is parsed as query syntax—not simply because `$` appears inside a string value.

---

## 13. Java MongoDB: Querying with Tenant Scope, Filters, and Limits

Example using the MongoDB Java Sync Driver with dependency-injected handles.

```java
import com.mongodb.client.FindIterable;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.time.Instant;
import java.util.Date;
import java.util.concurrent.TimeUnit;

public final class MongoOrderReader {
    private final MongoCollection<Document> orders;

    public MongoOrderReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public FindIterable<Document> findRecent(
            String authorizedTenantId,
            String customerId,
            Instant fromInclusive,
            Instant toExclusive,
            int requestedLimit
    ) {
        int limit = Math.max(1, Math.min(requestedLimit, 50));

        Bson filter = Filters.and(
            Filters.eq("tenantId", authorizedTenantId),
            Filters.eq("customerId", customerId),
            Filters.gte("createdAt", Date.from(fromInclusive)),
            Filters.lt("createdAt", Date.from(toExclusive))
        );

        return orders.find(filter)
            .sort(Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.ascending("_id")
            ))
            .projection(Projections.fields(
                Projections.include(
                    "_id", "status",
                    "createdAt", "totalMinorUnits"
                )
            ))
            .limit(limit)
            .maxTime(300, TimeUnit.MILLISECONDS);
    }
}
```

### 13.1. What Is Protected?

- Queried fields are chosen by server code.
- Request inputs enter `Filters.*` strictly as typed values.
- Tenant scope is enforced on every request.
- Result count and server execution time are bounded.
- Projections prevent accidentally returning tokens, private addresses, or card fields.

### 13.2. What This Minimal Example Omits

- Caller authentication/authorization.
- Format/length validation on `customerId`.
- Cursor/pagination tokens or bounded retries.
- Query plan/index verification.
- Network error handling, timeouts, and read preference/consistency.
- Checking `fromInclusive < toExclusive` and maximum range span.

This is an **illustrative DAO**, not a complete production endpoint.

### 13.3. Matching Index

For the access pattern above, consider an index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  _id: 1
});
```

Verify with `explain()` on representative workloads; indexes carry write/storage overhead and plan selection depends on selectivity.

---

## 14. MongoDB Injection via Objects, Operators, and Pipelines

An app receiving:

```json
{
  "filter": {
    "$or": [
      {"status": "PAID"},
      {"tenantId": "another-tenant"}
    ]
  }
}
```

and forwarding `filter` straight into a query hands security logic to the client. Even though the input is **valid JSON**, it is no longer a plain value.

### 14.1. Surfaces Clients Must Never Control Arbitrarily

- `$where` or unnecessary JavaScript-expression evaluation.
- Operator keys such as `$ne`, `$or`, `$expr`.
- Aggregation pipeline stages and accessible collections.
- Arbitrary field paths, update paths, or projection fields.
- Unbounded regex patterns.
- Collection/database names, sort keys, and huge `skip`/`limit`.
- Filters serialized from an untyped generic `Map<String, Object>`.

### 14.2. Right Approach: Parse a DTO, Not a Client-Supplied Query

An HTTP DTO allows only:

```json
{
  "status": "PAID",
  "createdAfter": "2026-11-01T00:00:00Z",
  "limit": 20
}
```

After validation, the server constructs:

```java
Bson predicate = Filters.and(
    Filters.eq("tenantId", authorizedTenantId),
    Filters.eq("status", validatedStatus),
    Filters.gte("createdAt", Date.from(validatedFrom))
);
```

Clients pick **values within business bounds**, never raw MongoDB query language.

### 14.3. Dynamic Filters Can Be Safe via an Allowlisted AST

If the product needs "Advanced Search," define a small grammar:

```text
Filter :=
  status EQ allowedStatus
  | createdAt GTE validTimestamp
  | totalMinorUnits BETWEEN validatedNumbers
```

Parse into a **validated AST**, then compile to `Filters.eq/gte/lte` using field and operator allowlists. Never accept raw `$where` or arbitrary pipeline stages.

---

## 15. Search Regexes: Even Bound Values Can Cause DoS

Regex is an instructive case: even when passed inside a **bound regex value**, a user-controlled pattern can cause expensive scans or unintended matching.

### 15.1. Literal Prefix Search

If a user types `"a.*"` and the business rule wants names **starting with the exact characters `a.*`**, escape regex metacharacters.

Java example:

```java
import java.util.regex.Pattern;
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;

String prefix = validatedPrefix;
if (prefix.length() > 64) {
    throw new IllegalArgumentException("Prefix too long");
}

Pattern literalPrefix = Pattern.compile(
    "^" + Pattern.quote(prefix)
);

Bson filter = Filters.and(
    Filters.eq("tenantId", authorizedTenantId),
    Filters.regex("displayName", literalPrefix)
);
```

`Pattern.quote` treats `prefix` as a literal so `.*` never acts as a wildcard.

### 15.2. Even Safe Regexes Can Be Expensive

Even a valid regex may fail to use an index efficiently depending on flags, collations, and query plans. Bound fields, lengths, and execution budgets, and inspect `keysExamined`/`docsExamined`.

### 15.3. Full-Text Search Differs from Regex

If users need free-text search, consider text indexes or a dedicated search engine instead of running arbitrary regexes across every document.

---

## 16. MongoDB Updates: Update Clauses Are Also an Injection Surface

Never accept an arbitrary update object from a client and pass it straight in:

```java
// Avoid accepting raw request body as a BSON Update operator.
orders.updateOne(filter, Document.parse(clientProvidedUpdateJson));
```

Callers could try to overwrite `tenantId`, `ownerId`, `role`, `priceAtPurchase`, or system fields.

### 16.1. Restrict to Valid Business Fields

```java
Bson filter = Filters.and(
    Filters.eq("_id", orderId),
    Filters.eq("tenantId", authorizedTenantId),
    Filters.eq("status", "PENDING")
);

Bson update = Updates.combine(
    Updates.set("status", "CANCELLED"),
    Updates.inc("version", 1)
);

orders.updateOne(filter, update);
```

### 16.2. Business Preconditions Differ from Binding

`status="PENDING"` in the filter acts as a **precondition** so shipped orders cannot be canceled. `tenantId` enforces scope. `Updates.set` on fixed fields stops clients from mutating unauthorized properties.

Never rely on reading `status` earlier and then issuing an unconditional update; another transaction could mutate it between read and write.

### 16.3. Never Blindly Replace Whole Documents

An API accepting a full client document and running `replaceOne` risks wiping server-managed fields or altering ownership. Map request DTOs explicitly to permitted update fields instead.

---

## 17. Spring Data MongoDB: Query Builders and Repositories

Spring Data offers `Query` and `Criteria` over direct BSON construction.

Conceptual service snippet:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = new Query()
    .addCriteria(Criteria.where("tenantId").is(authorizedTenantId))
    .addCriteria(Criteria.where("customerId").is(customerId))
    .with(Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("_id")
    ))
    .limit(25);

var orders = mongoTemplate.find(query, OrderDocument.class);
```

### 17.1. Frameworks Do Not Automatically Add Tenant Filters

If a developer calls `findById(orderId)` and omits tenant scope, the query is syntactically valid yet insecure. Enforce repository contracts such as `findByTenantIdAndId(...)`, guards, and cross-tenant tests.

### 17.2. Watch Dynamic Field Names

```java
Criteria.where(clientProvidedField).is(clientValue);
```

`is()` safely binds `clientValue` as a value, yet a client-chosen **field name** can still probe unauthorized fields. Map only from a public enum to an allowlisted internal field name.

### 17.3. Spring Data String Queries

Some Spring Data repositories accept string/JSON query annotations. Understand the framework's exact parameter-binding syntax and never build annotation or native query strings by concatenating input.

---

## 18. Aggregation Pipelines: Compose Only Server-Selected Stages

MongoDB aggregation supports `$match`, `$group`, `$sort`, `$project`, `$lookup`, and more. That power can exhaust resources if exposed unchecked to clients.

A pipeline summing totals per currency for a tenant:

```java
var pipeline = java.util.List.of(
    com.mongodb.client.model.Aggregates.match(
        Filters.and(
            Filters.eq("tenantId", authorizedTenantId),
            Filters.eq("status", "PAID")
        )
    ),
    com.mongodb.client.model.Aggregates.group(
        "$currency",
        com.mongodb.client.model.Accumulators.sum(
            "totalMinorUnits", "$totalMinorUnits"
        )
    )
);
```

Field paths and stages are defined in code; the tenant is a bound value inside the BSON filter.

### 18.1. Put Scope/Permission Filters Early in the Pipeline

Place the tenant `$match` stage early when query semantics allow, without assuming every stage reorders freely. Verify with the aggregation optimizer and execution plan.

### 18.2. Never Accept Raw Pipeline JSON in Public APIs

Clients can submit resource-hogging stages or access unauthorized collections. If custom admin pipelines are ever needed, enforce a **grammar/AST allowlist, RBAC, query budgets, and auditing**.

### 18.3. Aggregation Resource Limits

Enforce execution time limits, output caps, and concurrency limits, and check memory/disk spilling rules for your version. Binding values does not make a heavy pipeline cheap.

---

# Part III — DynamoDB, Redis, Cypher, and Equivalent Mechanisms

## 19. DynamoDB: Expression Placeholders

The DynamoDB Query API uses expression strings with placeholders for **attribute names** and **values**:

- `#pk`: symbolic alias for an attribute name (e.g., `PK`).
- `:pk`: placeholder for an attribute value.
- `KeyConditionExpression`: table/index key conditions per API.
- `ExpressionAttributeNames`: maps aliases to real attribute names.
- `ExpressionAttributeValues`: maps value placeholders to typed `AttributeValue`s.

### 19.1. Java AWS SDK v2: Query by Partition Key

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

import java.util.Map;

public final class DynamoOrderReader {
    private final DynamoDbClient dynamo;

    public DynamoOrderReader(DynamoDbClient dynamo) {
        this.dynamo = dynamo;
    }

    public QueryResponse recentOrders(String authorizedTenantId) {
        QueryRequest request = QueryRequest.builder()
            .tableName("OrdersByTenant")
            .keyConditionExpression(
                "#pk = :pk AND begins_with(#sk, :prefix)"
            )
            .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK"
            ))
            .expressionAttributeValues(Map.of(
                ":pk", AttributeValue.builder()
                    .s("TENANT#" + authorizedTenantId).build(),
                ":prefix", AttributeValue.builder()
                    .s("ORDER#").build()
            ))
            .limit(25)
            .build();

        return dynamo.query(request);
    }
}
```

Assumes `OrdersByTenant` has string partition key `PK` and string sort key `SK` with items keyed `PK="TENANT#..."`, `SK="ORDER#..."`. Create the table/indexes to match and configure AWS credentials/region via the SDK.

### 19.2. `ExpressionAttributeNames` Does Not Replace Allowlists

Letting a client map `"#field" -> "sensitiveAttribute"` still leaks restricted data. Attribute-name aliases handle syntax and reserved words—**not business authorization**.

### 19.3. Keep Queries Targeted Instead of Accidental Scans

A `FilterExpression` filters items only after they have been read per API semantics; it does not replace `KeyConditionExpression` to avoid scanning. Omitting the partition key and falling back to `Scan` can be expensive.

### 19.4. `Query` Does Not Always Return `Limit` Items

A single response may be truncated by API payload limits or post-read filtering. Check `lastEvaluatedKey` and continuation rules; never assume `limit(25)` guarantees 25 matching items.

---

## 20. DynamoDB: Conditional Updates Also Use Placeholders

An `UpdateItem` can guard state transitions:

```text
ConditionExpression:
    #status = :expected

UpdateExpression:
    SET #status = :next
```

Names and values go into maps:

```java
Map<String, String> names = Map.of(
    "#status", "status"
);

Map<String, AttributeValue> values = Map.of(
    ":expected", AttributeValue.builder().s("PENDING").build(),
    ":next", AttributeValue.builder().s("CANCELLED").build()
);
```

### 20.1. Do Not Treat Conditional Failures as Injection or Outages

`ConditionalCheckFailedException` signals that the precondition did not match; it is a normal outcome of concurrency or business rules. Do not retry it blindly like a network error.

### 20.2. Writes Can Have Unknown Outcomes

If a response times out after DynamoDB applied the update, read/reconcile state or use idempotency/transaction IDs per API. Placeholder binding does not solve unknown outcomes.

### 20.3. Key Schema Determines Access Patterns

Tables only support `Query` on their partition key and sort key (or GSIs). A syntactically valid expression does not make querying on an arbitrary attribute fast or targeted.

---

## 21. Redis: No SQL, Yet Safe APIs and Keyspaces Still Matter

Basic Redis commands such as `GET`, `SET`, and `HGET` take **typed/binary arguments** rather than parsing a SQL string.

With Jedis:

```java
import redis.clients.jedis.JedisPooled;

try (JedisPooled jedis =
         new JedisPooled("redis://localhost:6379")) {
    String value = jedis.get("tenant:a:profile:u7");
}
```

In real applications, configure endpoints, TLS, auth/secrets, and lifecycles securely; never hardcode credentials.

### 21.1. Risks Still Exist in Keys

Avoid:

```java
String key = "tenant:" + clientTenantId + ":profile:" + userId;
```

and assuming it is safe simply because there is no SQL. `clientTenantId` may be forged, or embedded delimiters (`:`) can cause key collisions if IDs are not normalized/encoded.

### 21.2. Clearly Scoped Key Factory

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

static String encodeKeyPart(String input) {
    return Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(input.getBytes(StandardCharsets.UTF_8));
}

static String profileKey(
        String authorizedTenantId, String userId) {
    return "tenant:" + encodeKeyPart(authorizedTenantId)
        + ":profile:" + encodeKeyPart(userId);
}
```

Base64URL here only prevents delimiter collisions and normalizes key encoding; **it does not encrypt secrets or enforce authorization**.

### 21.3. Lua Scripts

When using Redis `EVAL`/scripts, keep the script body a **fixed server-owned template** and pass dynamic inputs strictly via `KEYS` and `ARGV` per contract. Never concatenate user input into **Lua source code**.

In Redis Cluster, obey hash-slot constraints for multi-key scripts; never construct arbitrary keys from user input assuming a script can read cluster-wide.

### 21.4. Never Run `KEYS *` in Production Endpoints

Scanning the entire keyspace stalls large Redis instances. Design schemas/keys/indexes for scoped lookups; when iteration is unavoidable, use bounded batched `SCAN` while remembering `SCAN` is not free.

---

## 22. Neo4j Cypher: Parameter Binding

A graph NoSQL engine using Cypher has its own query syntax. Modern Neo4j Java Driver example:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;

import java.util.Map;

public final class GraphOrderReader {
    private final Driver driver;

    public GraphOrderReader(Driver driver) {
        this.driver = driver;
    }

    public String findStatus(
            String authorizedTenantId, String orderId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (o:Order {tenantId: $tenant, id: $id}) " +
                    "RETURN o.status AS status",
                    Map.of(
                        "tenant", authorizedTenantId,
                        "id", orderId
                    )
                ).single().get("status").asString()
            );
        }
    }
}
```

Goal: `$tenant` and `$id` are **parameters**, never concatenated literals in Cypher.

### 22.1. Labels and Relationship Types

If clients can choose labels, property names, or relationship patterns, enforce allowlists or typed query branches. Support for dynamic identifiers varies by language/version; never assume every syntax position accepts `$value`.

### 22.2. Queries Can Still Traverse Too Broadly

A pattern match lacking tenant scoping or traversal depth bounds can cross tenant boundaries or scan huge subgraphs. Parameterization does not replace RBAC or query plans.

### 22.3. Watch `.single()`

In this sample, `.single()` expects exactly one row. Production code must handle missing or duplicate records per contract rather than throwing unhandled 500s.

---

## 23. Couchbase SQL++ and Other Query Languages

SQL++ (also called N1QL in Couchbase) resembles SQL expressions and supports SDK query parameters.

Conceptual template:

```text
SELECT META(o).id, o.status
FROM `orders` AS o
WHERE o.tenantId = $tenantId
  AND o.orderId = $orderId
LIMIT 1
```

With Couchbase Java SDK named parameters, pass `tenantId` and `orderId` via parameter APIs rather than string concatenation. Keyspace and index identifiers must live in **query templates or allowlists**.

### 23.1. Do Not Copy API Assumptions Blindly Across Drivers

JDBC `PreparedStatement`, Cassandra CQL `PreparedStatement`, Couchbase query options, and Neo4j session parameters have **distinct types, lifecycles, caching, and semantics**.

### 23.2. Typed Query DSLs Still Need Policies

Elasticsearch/OpenSearch Java clients offer typed query builders and JSON DSLs; allowing clients to submit raw DSL scripts or pipelines still lets valid syntax escape scope or exhaust resources. Enforce field/query-type allowlists and request budgets.

---

# Part IV — Protecting What Binding Does Not Solve

## 24. Multi-Tenancy: Filters Must Come from Authority

Suppose the database holds:

```json
{
  "_id": "o1001",
  "tenantId": "tenant-a",
  "customerId": "c42",
  "status": "PAID"
}
```

A request from tenant B sending `_id=o1001` exposes tenant A's order if the repository runs only:

```java
orders.find(Filters.eq("_id", orderId));
```

This is an **IDOR/BOLA or tenant isolation failure**, even though `Filters.eq` has zero injection.

### 24.1. Scope Every Point Query

```java
Bson filter = Filters.and(
    Filters.eq("_id", orderId),
    Filters.eq("tenantId", authorizedTenantId)
);
```

### 24.2. Scope Updates and Deletes Too

Do not guard only reads. For example:

```java
orders.deleteOne(Filters.and(
    Filters.eq("_id", orderId),
    Filters.eq("tenantId", authorizedTenantId)
));
```

Also enforce deletion permissions, state checks, and business preconditions.

### 24.3. Scope Secondary Indexes and Read Models

If a GSI or search index holds orders across tenants, every query and lookup must preserve tenant and permission guards. Never rely on a stale read model to grant new access.

### 24.4. Defense in Depth

Combine route scoping, repository contracts, database roles/permissions, and integration tests. Never assume a NoSQL engine automatically provides row-level security.

---

## 25. Validation and Parsing Before Binding

Binding does not replace validation. Validate inputs explicitly:

| Input | Suggested check | Reason |
| --- | --- | --- |
| `tenantId` | Derived from auth context, valid format | Prevent cross-tenant access and collisions |
| UUID/`orderId` | Parse canonical UUID/ID format | Prevent type mismatches and opaque errors |
| `status` | Enum of permitted values | Reject invalid states |
| `createdAfter` | Parse ISO timestamp with explicit zone | Prevent skewed time queries |
| `limit` | Hard min/max bounds | Prevent oversized responses |
| `pageToken` | Decode, verify signature/integrity, bind scope | Prevent cursor tampering |
| `sort` | Map allowlist enum to physical fields | Block sorting on restricted or unindexed fields |
| `searchText` | Length, encoding, query-type limits | Prevent heavy scans and log injection |
| `ids[]` | Max array size, deduplication | Prevent unbounded `IN` / batch saturation |
| `regex` | Disallow raw patterns unless justified | Prevent regex abuse |
| `projection` | Allowlist specific response fields | Prevent leaking internal fields |

### 25.1. Parse Strings into Types

```java
UUID id;
try {
    id = UUID.fromString(rawOrderId);
} catch (IllegalArgumentException invalid) {
    throw new BadRequestException("Invalid orderId");
}
```

`BadRequestException` here is an application exception type, not a built-in Java SE class.

### 25.2. Never Log Arbitrary Raw Input

Input can contain newlines/control characters, tokens, or PII. Emit structured logs with bounded length and policy-compliant redaction.

---

## 26. Choose Sort Columns and Operators via Enums/Allowlists

Even when filter values are bound, an API may still write:

```java
String query = "SELECT ... ORDER BY " + clientSortField;
```

or:

```java
Sorts.ascending(clientSortField);
```

The sort field is **query structure**, not a value. Letting clients sort by `adminSecret` can leak patterns or trigger costly unindexed sorts.

### 26.1. Safe Java Pattern

```java
enum OrderSort {
    NEWEST,
    OLDEST
}

static org.bson.conversions.Bson resolveSort(
        OrderSort requested) {
    return switch (requested) {
        case NEWEST -> com.mongodb.client.model.Sorts.orderBy(
            com.mongodb.client.model.Sorts.descending("createdAt"),
            com.mongodb.client.model.Sorts.ascending("_id")
        );
        case OLDEST -> com.mongodb.client.model.Sorts.orderBy(
            com.mongodb.client.model.Sorts.ascending("createdAt"),
            com.mongodb.client.model.Sorts.ascending("_id")
        );
    };
}
```

Clients send `sort=newest`; the server parses the enum and maps it to **code-defined fields**.

### 26.2. Optional Fields Require Whitelists

If the UI permits sorting by `status`, `createdAt`, or `total`, use a fixed mapping covering only indexed and permitted fields. Unknown sort fields → return 400 rather than passing directly into BSON/DSL.

### 26.3. Operators Also Need Policies

`total > amount` differs from `total != amount` or `$or` across fields. If clients pick operators, restrict to a narrow enum—never accept raw `$where` strings or arbitrary CQL fragments.

---

## 27. Pagination Must Protect Both Data and Resources

Endpoints returning lists need result bounds, yet `limit=20` alone is not enough.

### 27.1. Deep Offset / `skip`

`skip(1_000_000)` forces scanning and discarding huge numbers of rows depending on engine/indexes. Never expose unbounded client offsets.

### 27.2. Keyset / Cursor Pagination

Example MongoDB sort:

```text
createdAt DESC, _id ASC
```

A cursor might hold:

```json
{
  "tenantId": "tenant-a",
  "createdAt": "2026-11-01T10:00:00Z",
  "lastId": "o1001",
  "sort": "newest"
}
```

Ensure the "after cursor" predicate matches the mixed sort direction—such as `createdAt < lastCreatedAt` OR (`createdAt == lastCreatedAt` AND `_id > lastId`). Bind cursors to tenant, filter, and version, typically wrapped as an **opaque integrity-protected token**.

### 27.3. Never Trust Client-Modified Cursors

If a token holds `tenantId` and clients can tamper with it, it becomes a cross-tenant read vector. Sign/authenticate tokens, enforce expiry, and match against the active auth context.

### 27.4. Per-Engine Cursor APIs

- Cassandra: driver/query paging state; never replay unverified tokens arbitrarily.
- DynamoDB: `LastEvaluatedKey`/`ExclusiveStartKey` under identical Query conditions and tenant scope.
- MongoDB: cursor/keyset filters with deterministic total ordering.
- Search engines: `search_after`/continuation per index and consistency policy.

**Never assume pagination tokens can be reused across different query shapes.**

---

## 28. Bound Performance and Cost as a Safety Layer

A query with flawless value binding can still trigger **algorithmic or data-access denial of service**.

### 28.1. Essential Limits

- Max result count / page size.
- Max input length and predicate count.
- Max date range span (e.g., reject arbitrary 10-year default searches).
- Query deadlines / server execution time caps where supported.
- Rate limits and concurrency bulkheads per endpoint.
- Bounded fan-out/scans and partition counts touched.
- Appropriate indexes.
- Throttled expensive analytics.
- Caching for hot read workloads consistent with freshness contracts.

### 28.2. "Prepared" Does Not Prove an Index Exists

Querying by `customerId` when the partition key is `orderId` forces scatter-gather or secondary index lookups. In Cassandra, querying outside the partition key may fail altogether without schema support.

### 28.3. Read Amplification and Hot Keys

Even a point query slows down on hot partitions or severe replication lag. Monitor per-key/shard load and enforce overload protection rather than assuming prepared statements suffice.

### 28.4. Test Against Skewed Data

Testing with 1 million uniformly distributed records hides a large tenant generating 80% of traffic. Test on skewed representative datasets to measure p95/p99 and query cost under burst load.

---

## 29. Read/Write Consistency and Prepared Statements

A safe query API **does not define database consistency**.

### 29.1. Cassandra

Consistency levels and LWT serial consistency determine replica/quorum participation per engine semantics. `PreparedStatement` defines query shape and bound types—not durability or freshness guarantees.

### 29.2. MongoDB

`readConcern`, `writeConcern`, `readPreference`, and sessions/transactions govern visibility, durability, and read-your-writes. `Filters.eq` does not eliminate secondary lag.

### 29.3. DynamoDB

Read consistency varies by operation and index. GSIs have separate eventual visibility semantics; expression placeholders do not guarantee reading back an immediately prior write.

### 29.4. Redis

Commands are atomic per key/command execution, yet durability and replica failover depend on cluster configuration and lifecycle; calling typed `GET(key)` does not guarantee fresh reads across every failover.

### 29.5. Protect Invariants at the Authority

Making a "one ticket left" decision from a stale read followed by an unconditional write leads to double-booking. Use conditional writes, transactions, or a reservation authority even when every filter value is bound.

---

## 30. Timeouts, Retries, and Unknown Outcomes

Java drivers/SDKs carry built-in retry policies and timeouts. Before adding retries in controllers, understand what the driver already retries.

### 30.1. Read Retries

Idempotent side-effect-free reads can retry eligible transient failures while budget remains. Yet aggressive retries against an overloaded backend trigger **retry storms**.

### 30.2. Write Retries

A timed-out write may already have committed. Never blindly re-issue:

```java
// Risk without an operation ID/guard:
// UPDATE balance = balance + amount
```

without knowing whether the prior attempt took effect. Use idempotency keys, conditional writes, unique operation IDs, or reconciliation per contract.

### 30.3. End-to-End Deadlines

If an HTTP request has only 300 ms left, never run three sequential query attempts with 300 ms timeouts each. Propagate a shared deadline budget and stop once exhausted.

### 30.4. Circuit Breakers and Bulkheads

If a dependency stays unhealthy, circuit breakers fail fast and bulkheads cap held threads/connections. Neither replaces `tenantId` filters, business invariants, or parameter binding.

---

## 31. Connection/Session Lifecycle and Secrets

A safe query API still needs proper driver lifecycle management.

### 31.1. Reuse Clients and Sessions

- Reuse `MongoClient` to benefit from connection pooling.
- Reuse `CqlSession` across the application lifetime.
- Manage `DynamoDbClient` and Neo4j `Driver` as long-lived application resources.
- Configure quotas and timeouts on Redis connection/client pools.

Never open a fresh TCP/TLS connection for every query unless an SDK specifically mandates it.

### 31.2. TLS and Credentials Configuration

- Never hardcode passwords or API keys in production code.
- Inject via secret managers or environment configuration.
- Enforce TLS per security policy.
- Grant **least-privilege** database credentials to repositories.
- Separate read-only/reporting credentials where appropriate.

### 31.3. Never Log Statements Together with Secrets

A CQL query template may be safe to log per policy, yet bound values can contain PII, tokens, or sensitive inputs. Log query template names/hashes and timings, restricting raw bound values.

### 31.4. Lifecycle and Shutdown

Close clients and pools on application shutdown; avoid closing per request, which causes pool churn and races against active concurrent requests.

---

## 32. Query Observability: Security Alongside Operability

| Metric | Question |
| --- | --- |
| Query template ID | Which query shapes is the endpoint running? |
| Latency p50/p95/p99 | Are business workloads slowing down? |
| Timeout/error/throttle rate | Is the backend overloaded or failing? |
| Result count and bytes | Is any endpoint returning excessive payloads? |
| Rows/docs/keys examined | Is scan amplification growing? |
| Partition/shard fan-out | Are queries routing cleanly? |
| Connection pool wait | Are connections starved? |
| Retry count | Are retries amplifying load? |
| Query plan / index usage | Are the intended access paths used? |
| Tenant authorization rejects | Are out-of-scope queries occurring? |
| Invalid field/operator rejects | Are clients sending disallowed DSLs? |
| Cursor tamper rejects | Are pagination tokens being modified? |
| Unknown write outcomes | Are ambiguous writes occurring? |
| Prepared cache / reprepare events | Is the driver incurring abnormal overhead? |

### 32.1. Keep Metric Labels Bounded

Never put `userId`, `orderId`, or raw search terms in metric labels—they cause cardinality explosions and leak PII. Use `queryName`, `operation`, `resultClass`, `tenantTier`, and latency buckets.

### 32.2. Distinguish Business Rejects from Dependency Failures

A conditional write failing because an order was already `CANCELLED` is not an outage. Record it as a conflict/business metric rather than tripping a circuit breaker on valid domain outcomes.

### 32.3. Query Plans Are Evidence, Not Guesswork

In MongoDB use `explain("executionStats")` in analysis environments. Cassandra offers tracing/profiling and driver metrics. DynamoDB reports consumed capacity. Use each engine's observability tools rather than guessing performance from API names.

---

# Part V — End-to-End Design of a Safe Query Endpoint

## 33. Customer Order Search API: Contract

Proposed endpoint:

```http
GET /v1/orders?customerId=c42&status=PAID&sort=newest&pageSize=25
Authorization: Bearer ...
```

The backend never accepts raw CQL or BSON from clients. Requests contain only defined business parameters.

### 33.1. Input Contract

```text
customerId: valid text, max 100 characters
status: PENDING | PAID | CANCELLED
sort: newest | oldest
pageSize: integer 1..50
pageToken: opaque, optional
```

These are **illustrative bounds**; production limits should fit your domain and benchmarks.

### 33.2. Trusted Auth Context

```text
authContext:
  userId = u7
  tenantId = tenant-a
  roles = [ORDER_READER]
```

`tenantId` must come from a verified authorization context, never from the query string.

### 33.3. Returned Fields

```json
{
  "items": [
    {
      "orderId": "o1001",
      "status": "PAID",
      "createdAt": "2026-11-14T08:00:00Z",
      "totalMinorUnits": 125000
    }
  ],
  "nextPageToken": null
}
```

Never return raw database documents if they carry internal fields outside the response contract.

---

## 34. Separating Controller, Service, and Repository

An architecture with clear responsibilities:

```text
HTTP Controller
  |
  +-- Parse DTO and validate
  |
  v
OrderApplicationService
  |
  +-- Authorization, tenant scope, business rules
  |
  v
OrderRepository
  |
  +-- Query template/typed builders
  +-- Bind values
  +-- Limit/sort/projection/index contract
  |
  v
NoSQL Driver
  |
  +-- Encode/protocol/timeout/pool
  |
  v
Database
```

### 34.1. Controllers Do Not Assemble Free-Form CQL

The controller parses the HTTP request and calls the service with a domain DTO—never concatenating parameters into query strings.

### 34.2. Repositories Must Not Accept Arbitrary Unscoped Access

Repository signatures should require `authorizedTenantId` or a `TenantScope` value object. Any admin/system method without tenant scope must be explicitly named and guarded by RBAC.

### 34.3. Domain Services Own Business Rules

`CancelOrder` is not merely `Updates.set("status", "CANCELLED")`. It checks payment and shipping state, caller permissions, and emits events/outbox records when required.

### 34.4. Never Conflate Input DTOs with Persistence Objects

Map request data strictly onto allowed fields. Never deserialize raw requests straight into database documents and `replaceOne` across all fields.

---

## 35. Java: An Allowlisted Filter Compiler

Suppose the API filters by `status` and sorts by `newest`/`oldest`, without letting clients supply raw BSON.

```java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.conversions.Bson;

import java.util.Objects;

public final class SafeOrderQuery {

    public enum SortOption {
        NEWEST, OLDEST
    }

    public static Bson buildFilter(
            String authorizedTenantId,
            String customerId,
            String status
    ) {
        Objects.requireNonNull(authorizedTenantId);
        Objects.requireNonNull(customerId);

        Bson scope = Filters.and(
            Filters.eq("tenantId", authorizedTenantId),
            Filters.eq("customerId", customerId)
        );

        if (status == null) {
            return scope;
        }

        if (!status.equals("PENDING")
                && !status.equals("PAID")
                && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("Invalid status");
        }

        return Filters.and(
            scope,
            Filters.eq("status", status)
        );
    }

    public static Bson buildSort(SortOption option) {
        return switch (option) {
            case NEWEST -> Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.ascending("_id")
            );
            case OLDEST -> Sorts.orderBy(
                Sorts.ascending("createdAt"),
                Sorts.ascending("_id")
            );
        };
    }
}
```

### 35.1. Why Is This Structurally Safe?

- Filter field names are constants.
- Operators (`eq`/`and`) are chosen in code.
- Clients choose `status` strictly from an allowed set.
- Tenant scope is always included.
- Sorting uses an enum rather than arbitrary field paths.

### 35.2. Authorization Testing Is Still Required

If `authorizedTenantId` is mistakenly pulled from the client, the filter still queries the wrong tenant. Binding does not verify parameter provenance.

### 35.3. Pagination and Indexes Are Still Required

Building a safe filter does not bound result size. The MongoDB execution call must still apply `limit`, sort, cursor, and execution deadlines.

---

## 36. Testing Injection at the Exact API Surface

A test suite should feed tricky inputs into **fields the API documents as strings/values** and verify query structure never changes.

### 36.1. Test Input Corpus

```text
1. ""
2. "normal-user"
3. "' OR '1'='1"
4. "\"}, {\"$or\": [{\"status\": \"PAID\"}]"
5. "$ne"
6. "{\"$ne\": null}"
7. "A\\B"
8. "line1\nline2"
9. " a.* "
10. Accented Unicode strings, emojis
11. Very long string exceeding max length
12. Malformed UUID
```

In string `username`/`customerId` fields, these inputs must be treated purely as **literal values** or rejected by validation—never converted into query operators.

### 36.2. Never Run Arbitrary Fuzz Payloads Against Production Data

Use lab datasets, low-privilege credentials, and resource caps. Security tests firing raw regexes or heavy aggregations can overload live environments.

### 36.3. What Exactly Should Tests Assert?

- Zero cross-tenant reads.
- Query operators remain unchanged.
- Authorization cannot be bypassed.
- Page size is never exceeded.
- Inventory is not decremented if preconditions fail.
- No stack traces or credentials leak.
- Errors map accurately to input vs dependency errors.
- No retry storms when the backend slows down.

### 36.4. Asserting a Syntax Error Is Insufficient

If sending `"$ne"` returns a parser error, the query may still be string-concatenated unsafely; never treat "returned no data" as proof of safety. Assert that **inputs stay encoded as literal values** or are rejected cleanly at validation.

---

## 37. Integration Testing with Synthetic Multi-Tenant Data

Seed at least:

```text
Tenant A:
  order A1, customer c42, status PAID
  order A2, customer c42, status PENDING

Tenant B:
  order B1, customer c42, status PAID
  order B2, customer c99, status CANCELLED
```

Use **the same `customerId` `c42` across two tenants** to test scoping. Use synthetic data only.

### 37.1. Mandatory Test Cases

1. Tenant A user querying `c42` sees only A1/A2.
2. Tenant B user querying `c42` sees only B1.
3. User A passing `_id=B1` still cannot read B1.
4. Non-allowlisted sort fields are rejected.
5. Oversized `pageSize` is rejected or clamped per contract.
6. Queries missing a partition key do not silently trigger cluster-wide scans.
7. Cancellation checks expected state/version; two concurrent cancels cannot both apply wrongly.
8. On DB timeout, the API does not assume the write definitely failed.
9. Reusing an old cursor across a different tenant or filter is rejected.
10. Valid queries lacking an index are caught in performance tests.

### 37.2. Test the Real Stack

Unit-testing query builders does not replace integration tests against a real database, where BSON serialization, driver errors, query plans, and consistency manifest.

### 37.3. Test Under Concurrency

Drive hundreds of concurrent requests across distinct IDs to catch shared mutable query builders, broken session lifecycles, or leaked state between requests.

---

## 38. "Unsafe vs Safer" Reference Patterns

| Goal | Risky pattern | Pattern to consider |
| --- | --- | --- |
| Find Cassandra order | Concatenate `tenantId` into CQL string | `session.prepare` + `bind` |
| Find MongoDB order | Concatenate JSON and `Document.parse` | Typed `Filters.eq/and` with values |
| MongoDB advanced search | Forward raw `$or`/`$where` from client | Validated DTO/AST + allowlist |
| DynamoDB Query | Concatenate values into expression string | `ExpressionAttributeValues` |
| DynamoDB dynamic fields | Let client pick any attribute name | `ExpressionAttributeNames` + field allowlist |
| Cypher | `"WHERE id='" + id + "'"` | `$id` parameter |
| Redis | Concatenate input into Lua source | Fixed script + `KEYS`/`ARGV` |
| Tenant access | Unscoped `findById(id)` | `findByIdAndTenant(id, authTenant)` |
| Sorting | Arbitrary `sort(clientField)` | Enum → fixed sort definition |
| Pagination | Unbounded `skip`/limit | Bounded page + opaque scoped cursor |
| Conditional write | Read state then unconditional update | Authority-enforced CAS / conditional write |
| Regex | Unbounded raw pattern | Literal escape / validation / index / time cap |
| Error handling | Treat write timeout as definite failure | Unknown outcome + lookup/idempotency |
| Query performance | Assume prepared is always fast | Indexes, partition keys, p99 measurement |

---

## 39. Common Mistakes

### 39.1. "NoSQL has no SQL, so there is no injection"

False. CQL/Cypher/SQL++ have query syntax; MongoDB/Elasticsearch have structured operators; Redis scripts execute code.

### 39.2. "Use `PreparedStatement` on every NoSQL engine"

No. MongoDB uses typed BSON builders; DynamoDB uses expression placeholders; Redis uses command APIs.

### 39.3. "Escaping quotes is equivalent to binding"

No. Escaping varies by language, type, and code path; binding is explicit and avoids structural bugs.

### 39.4. "Using `Filters.eq` guarantees the app is secure"

No. You can still omit tenant filters, grant wrong permissions, or run expensive queries.

### 39.5. "Any client-submitted JSON is a valid filter"

No. JSON objects can inject unauthorized operators or stages. Require DTOs/ASTs and allowlists.

### 39.6. "Table names can be bound just like tenant IDs"

Generally no. Identifiers and values occupy separate syntax slots; use templates or allowlists.

### 39.7. "Client-chosen field names are safe inside builders"

Not automatically. Builders can still query sensitive fields if clients dictate field paths.

### 39.8. "Prepared CQL is always fast"

False. Missing partition keys/indexes or scanning huge row sets remains slow.

### 39.9. "DynamoDB `FilterExpression` saves all I/O"

No. Filters apply after items are read per Query semantics; you need proper key conditions and table design.

### 39.10. "Raising `limit` improves throughput"

Returning oversized batches increases network/CPU cost and latency. Always bound `limit`.

### 39.11. "Escaped regexes are always cheap"

No. They can still scan if unindexed or poorly anchored.

### 39.12. "Having `tenantId` in the request authorizes viewing that tenant"

No. Tenant scope must derive from verified identity/authorization.

### 39.13. "The same `customerId` will never exist in two tenants"

Tenant-scoped IDs frequently collide. Test with realistic multi-tenant fixtures.

### 39.14. "Secondary read preference fits every endpoint"

No. Replicas lag; business flows needing read-your-writes need primary or causal guarantees.

### 39.15. "Write timeout means uncommitted"

Not guaranteed. Never retry a non-idempotent operation with a fresh ID.

### 39.16. "The driver retries, so the app needs no retry strategy"

Two layers retrying independently multiply load. Understand driver defaults and enforce retry budgets.

### 39.17. "Validating sort enums is only for UX"

It also blocks probing restricted fields and prevents unindexed sorts.

### 39.18. "Pagination tokens are harmless metadata"

They can expose tenants, filters, and positions. Protect integrity, scope, and expiry.

### 39.19. "Log every bound value for easier debugging"

No. Bound values leak PII, tokens, and sensitive queries; apply logging policies.

### 39.20. "One query-builder unit test proves safety"

No. Run integration, authorization, concurrency, and performance tests on representative data.

---

## 40. Practice Exercises

### Exercise 1 — Spot the CQL Bug

Why is this Java statement risky?

```java
String q = "SELECT * FROM t WHERE username='" + username + "'";
```

**Hint:** `username` can be interpreted as part of the query syntax.

### Exercise 2 — Fix with a Bound Statement

Write the safe version of:

```sql
SELECT status FROM commerce.orders_by_id
WHERE tenant_id = ? AND order_id = ?;
```

**Hint:** Prepare once, and bind the authenticated tenant string and validated UUID per request.

### Exercise 3 — Data Types

A route accepts `orderId` as a string, while the Cassandra `order_id` column is `uuid`. How should this be handled?

**Hint:** Parse `UUID` at the boundary, return 400 if invalid, and bind the `UUID` value.

### Exercise 4 — Binding Table Names

Can you write `SELECT * FROM ?` and bind `"orders"` as a table name?

**Hint:** Not in standard prepared CQL; use query templates or allowlisted identifiers.

### Exercise 5 — Where to Prepare?

A service handles 50,000 requests/minute across 3 query shapes. Should it call `prepare` on every request?

**Hint:** Prepare/cache once per query shape and bind repeatedly.

### Exercise 6 — Missing Key in Query

A prepared query filters by `status` on a Cassandra table keyed by `(tenantId, orderId)`. Why might this be unsuitable?

**Hint:** Preparing does not replace a partition-key access path; use a query-driven table/schema.

### Exercise 7 — MongoDB Operators

A client sends JSON:

```json
{"status": {"$ne": null}}
```

How should an API expecting `status` **strictly as a string** respond?

**Hint:** Reject objects failing schema validation; never accept raw query operators.

### Exercise 8 — MongoDB Typed Filter

Write `Filters.and` for `_id = orderId`, `tenantId = authorizedTenantId`, and `status = "PAID"`.

**Hint:** Constant field names, inputs passed as values to `Filters.eq`.

### Exercise 9 — Omitting Tenant from Queries

A repository runs only `Filters.eq("_id", orderId)`. What bug exists despite zero injection?

**Hint:** IDOR / cross-tenant access.

### Exercise 10 — Literal Regex

A user searches prefix `"a.*"` wanting those exact characters. Why can a raw regex fail?

**Hint:** `.*` acts as regex metacharacters; use `Pattern.quote` for literal matching.

### Exercise 11 — Dynamic Sorting

An API previously accepted an arbitrary `sortField` string. Design a `NEWEST`/`OLDEST` enum instead.

**Hint:** Map enum values to fixed `Sorts` definitions.

### Exercise 12 — Unsafe Pipeline

An admin API accepts arbitrary MongoDB aggregation JSON and runs it verbatim. What are the risks?

**Hint:** Unauthorized operators/stages, heavy scans, sensitive collection access; enforce grammar allowlists and RBAC.

### Exercise 13 — DynamoDB Query

Why should expressions use `#pk = :pk` with attribute-name and value maps?

**Hint:** Separates attribute names and values from expression syntax using typed `AttributeValue`s.

### Exercise 14 — DynamoDB Scan

Querying by `tenantId` when the table partition key is `orderId`: does `FilterExpression tenantId = :t` make the query targeted automatically?

**Hint:** No; you need matching keys/GSIs—filters do not alter key schemas.

### Exercise 15 — Redis Keys

Two users have IDs containing `:`. How do you prevent collisions when building keys?

**Hint:** Key factory with component encoding or length-prefixing; derive tenant from auth.

### Exercise 16 — Lua Injection

Why must you never concatenate user input into Lua script source?

**Hint:** Input can alter executable code; keep scripts fixed and pass data via `KEYS`/`ARGV`.

### Exercise 17 — Neo4j

Write a Cypher query using `$tenant` and `$id` instead of concatenating ID literals.

**Hint:** `MATCH (o:Order {tenantId:$tenant,id:$id}) RETURN ...`.

### Exercise 18 — Time Ranges

A client passes `createdAfter=1900-01-01` and `createdBefore=2100-01-01`. Is proper binding enough?

**Hint:** No; validate maximum range span, index usage, and query budgets.

### Exercise 19 — Pagination

Why can `limit=20` still inspect many items in DynamoDB when a filter is present?

**Hint:** Filter-after-read semantics and `LastEvaluatedKey`.

### Exercise 20 — Cursor Scope

A user switches tenants while reusing an old page token. What must be verified?

**Hint:** Cursor integrity, tenant/filter/sort binding, and expiry.

### Exercise 21 — Unknown Writes

The Java driver times out after a conditional `UPDATE`. Can you conclude no update occurred?

**Hint:** No. Re-read/reconcile state or retry using idempotency semantics.

### Exercise 22 — Security vs Consistency

`Filters.eq` is syntactically safe, yet reading from a lagging replica shows the order unpaid. Can you charge again based on that read?

**Hint:** No. Rely on payment authority/idempotency and proper consistency policies.

### Exercise 23 — Connection Pools

A controller creates a new `MongoClient` on every `GET`. What goes wrong?

**Hint:** Pool churn, TLS/connection overhead, and resource exhaustion.

### Exercise 24 — Logs

A user enters search text containing an API token. Should raw bound values be logged?

**Hint:** No; use structured logs, redaction, query template IDs, and metrics.

### Exercise 25 — Injection Tests

Pass `"'"`, `"$ne"`, and `"{\"$ne\":null}"` into a string `username` field. What is the expected behavior?

**Hint:** Treated strictly as literal values or rejected by validation; never alters query structure.

### Exercise 26 — Multi-Tenant Tests

Create tenants A and B both having `customerId=c42`. Write at least three integration tests catching missing tenant filters.

**Hint:** Cover list, point read, and update/delete scopes.

### Exercise 27 — Performance

A prepared query has a 4-second p99 and examines millions of docs. Name three areas to investigate.

**Hint:** Indexes/partition keys, fan-out/hot keys, query/result limits, and resource pressure.

### Exercise 28 — Capstone API Design

Design `GET /orders` for a multi-tenant Java app using MongoDB or Cassandra. Specify:

1. Request DTO and validation.
2. Trusted source of `tenantId`.
3. Query structure and value binding.
4. Field/operator/sort allowlists.
5. Index/partition-key strategy.
6. Pagination and cursor protection.
7. Timeouts and resource limits.
8. Read consistency and unknown-outcome handling.
9. Secret-free logging and metrics.
10. Mandatory unit, integration, and load tests.

**Hint:** Writing a safe query while forgetting tenant scope, partitioning, or scan limits is still not a safe query API.

---

## 41. Implementation Checklist for Safe Query APIs with Java and NoSQL

### A. Boundary Validation

1. Every endpoint has an explicit request DTO/schema.
2. Input fields enforce types, lengths, value bounds, and cardinality limits.
3. `tenantId`/owner scope comes from authentication and authorization context.
4. Raw CQL/Cypher/BSON/DSL is rejected unless governed by strict admin policies.
5. Raw request bodies are never applied straight to database updates.

### B. Query Structure

6. Query shapes, fields, operators, and collections/tables are chosen by the server.
7. Use `prepare`/`bind` for CQL and equivalent query languages.
8. Use typed BSON `Filters`/`Updates`/`Aggregates` in MongoDB.
9. Use expression attribute values/names and allowlists in DynamoDB.
10. Use parameterized commands, key factories, and script arguments in Redis.
11. Use query parameters and allowlists in Cypher/SQL++.
12. Never escape manually and concatenate input into query strings.
13. Never treat identifiers as bindable values across languages.
14. Use typed sort/filter enums and finite query templates.

### C. Correctness and Access Control

15. Enforce tenant scope across reads, updates, deletes, and indexes/read models.
16. Projections and response DTOs expose only permitted fields.
17. Conditional updates, CAS, or transactions protect invariants.
18. Never treat prepared binding as a consistency guarantee.
19. Configure read/write concerns and retry rules per business needs.
20. Writes with unknown outcomes have idempotency and reconciliation.

### D. Cost and Operational Resilience

21. Queries supply full partition keys or appropriate indexes.
22. Bound result counts, date ranges, input list sizes, and scan/fan-out.
23. Cursor/keyset pagination enforces scope, integrity, and expiry.
24. Configure deadlines, timeouts, rate limits, and concurrency budgets.
25. Manage driver clients, sessions, and pools across proper lifecycles.
26. Enforce TLS, secret management, and least-privilege database roles.
27. Never log sensitive bound values or create high-cardinality metric labels.
28. Test injection payloads, cross-tenant access, and dynamic fields.
29. Test under concurrency, hot partitions, and replica lag.
30. Monitor p99, scan amplification, retries, pool waits, and errors.
31. Verify schema, index, and query changes without breaking endpoints.
32. Document the guarantees of each driver and version.

### Final Decision Matrix

| Scenario | Primary choice | Notes |
| --- | --- | --- |
| CQL in Java | Prepare + bind typed values | Never bind table names |
| MongoDB Java | Typed BSON builders | Reject raw operators/pipelines |
| Spring Data MongoDB | Scoped `Query`/`Criteria` & repositories | Framework does not enforce tenant scope |
| DynamoDB | Expression placeholders + key design | `FilterExpression` does not replace partition keys |
| Redis | Fixed command APIs + key factory | Watch keyspace/auth and Lua injection |
| Neo4j / Cypher | Parameterized queries | Allowlist labels/properties/relationships |
| Couchbase SQL++ | SDK query parameters | Policy-control keyspace/index identifiers |
| Advanced search | Validated DTO/AST → query builder | Avoid arbitrary client DSLs |
| Multi-tenant data | Auth-derived tenant + scoped queries | Binding alone does not stop IDOR |
| Conditional writes | CAS / conditions / transactions | Timeouts may leave unknown outcomes |
| Multi-page results | Bounded pages + protected cursors | Reject arbitrary scans/offsets |
| Slow despite prepared | Indexes, shard keys, resource budgets | Preparing does not create locality |
| Backend failures | Timeouts, breakers, retry budgets | Preserve idempotency and consistency |
| Audit / tracing | Query template IDs + redacted logs | Never leak bound sensitive values |

**Conclusion:** A **safe query API in Java with NoSQL** separates **query structure** from **input values** using the mechanism native to each driver: CQL prepared/bound statements, MongoDB typed BSON builders, DynamoDB expression placeholders, Redis command arguments, or Cypher/SQL++ parameters. Yet safety does not stop at bind markers. The application must also enforce **who can access what data**, allowlist **fields and operators**, bound **query size and cost**, choose proper **indexes and partition keys**, handle **consistency, retries, and unknown write outcomes**, and safeguard **logs, cursors, and connection pools**. Binding keeps data from turning into syntax; API design and business invariants determine whether queries remain **correct, secure, and operable under load**.
