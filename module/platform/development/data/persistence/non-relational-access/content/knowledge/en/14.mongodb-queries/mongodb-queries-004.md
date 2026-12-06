# Single-Field, Compound, Unique, Multikey, and TTL Indexes

## 1. Why Is Index Design Part of MongoDB Query Design?

A Java application has a screen showing "a customer's 20 newest paid orders", an account registration flow that must prevent duplicate emails, a product filter by tags, and a set of login sessions that auto-expire. Writing syntactically valid <code>find()</code> queries without designing indexes may work fine with a few hundred documents, yet become painfully slow or fail business invariants as data grows.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, MongoDB represents the **document** storage model alongside Redis (key-value), Cassandra (wide-column), and Neo4j (graph). This lesson in the **MongoDB Queries** chapter covers **Single-Field, Compound, Unique, Multikey, and TTL Indexes**, focusing on designing indexes for MongoDB access from Java, verifying effectiveness, and clarifying each index type's costs and limitations.

An **index** is an auxiliary data structure that helps the database locate or order records faster under matching conditions. MongoDB's standard B-tree/B-tree-like indexes store index keys and pointers to documents; internal implementations depend on server version and storage engine. Scanning fewer documents usually reduces CPU, I/O, and latency, at the cost of storage space and index maintenance during writes.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **single-field**, **compound**, **unique**, **multikey**, and **TTL indexes**, and understand how a single index can combine multiple traits.
2. Translate access patterns into appropriate fields, key ordering, sort directions, and index options.
3. Apply the index prefix rule and **Equality–Sort–Range (ESR)** guideline while knowing when empirical measurement is required.
4. Handle uniqueness properly with <code>null</code>, missing fields, multi-tenancy, partial indexes, and concurrent writes.
5. Understand how MongoDB creates multikey indexes for array fields and use <code>$elemMatch</code> when conditions must apply to the same element.
6. Use TTL indexes properly with BSON Date values and understand that cleanup runs **asynchronously**.
7. Create indexes, write matching filters/sorts/projections, and inspect execution plans using the MongoDB Java Sync Driver.
8. Test data boundaries, migrations, index build failures, and write overhead introduced by additional indexes.
9. Distinguish **reducing returned data**, **reducing scanned documents**, and **enforcing business invariants**: no single index replaces the others.

## 2. Start from Access Patterns Before Writing createIndex

Suppose the MongoDB database <code>shop</code> has four collections:

~~~javascript
// shop.orders
{
  _id: "ord-1001",
  customerId: "cust-01",
  status: "PAID",
  createdAt: ISODate("2026-11-29T08:12:00Z"),
  totalCents: NumberLong(259000),
  lines: [
    { sku: "P-101", qty: 2 },
    { sku: "P-102", qty: 1 }
  ]
}

// shop.users
{
  _id: "usr-101",
  tenantId: "tenant-a",
  emailNormalized: "a@example.com",
  active: true
}

// shop.products
{
  _id: "P-101",
  category: "book",
  tags: ["java", "database", "nosql"],
  priceCents: NumberLong(159000)
}

// shop.sessions
{
  _id: "sess-101",
  userId: "usr-101",
  expiresAt: ISODate("2026-11-29T10:00:00Z")
}
~~~

Instead of indexing every field, list the queries and invariants:

| Access pattern / invariant | Collection | Condition | Sort / output | Index direction to evaluate |
|---|---|---|---|---|
| Read one order by ID | orders | <code>_id = ?</code> | Single document | Built-in <code>_id</code> index |
| Customer's 20 newest PAID orders | orders | Equality on customerId/status | <code>createdAt DESC, _id DESC</code> | Compound index matching filter + sort |
| Orders newer than a timestamp | orders | customerId/status and createdAt range | Return up to 20 | Compound index; inspect plan |
| Register email per tenant | users | tenantId/emailNormalized must be unique | No sort needed | Compound **unique** index |
| Find products by a tag | products | <code>tags</code> contains value | Possibly by category | Multikey index on array |
| Orders with a line matching SKU and qty | orders | Same-element conditions on <code>lines</code> | Matching orders | Multikey and <code>$elemMatch</code> |
| Delete expired sessions | sessions | expiresAt in the past | Not for normal queries | Single-field TTL index |

An index is chosen based on **key queries** and data distribution, not merely because a field name looks useful. If only 1% of queries filter on <code>status</code> while all filter on <code>customerId</code>, field ordering and selectivity must be evaluated against real workload.

## 3. How MongoDB Stores and Uses Indexes

### 3.1. Collection Scan vs. Index Scan

Without a suitable index, MongoDB can use <code>COLLSCAN</code> to inspect many documents and filter them. With an index, the engine can use <code>IXSCAN</code> to walk index keys matching the condition, then optionally <code>FETCH</code> documents to read fields not present in the index.

~~~mermaid
flowchart LR
  A["Java find(filter)"] --> B{"Access path"}
  B -->|No suitable index| C["COLLSCAN: inspect many documents"]
  B -->|Helpful index| D["IXSCAN: scan matching keys"]
  D --> E{"Need fields outside index?"}
  E -->|Yes| F["FETCH document"]
  E -->|No| G["Potentially covered query"]
  C --> H["Filter / sort / limit"]
  F --> H
  G --> H
  H --> I["BSON over network to Java"]
~~~

This diagram is conceptual; the optimizer can combine, reorder stages, and pick varied execution plans. A good index improves access-path choices, yet an index **does not guarantee** every query reads only the exact number of documents returned.

### 3.2. One Index Does Not Serve Every Query Shape

An index on <code>customerId</code> helps equality lookups by customerId. It does not automatically optimize queries sorting the whole collection by <code>createdAt</code> or performing unrelated text lookups. Key order, direction, selectivity, collation, data types, arrays, sorting, and projections all influence the access path.

### 3.3. Default Index on _id

MongoDB creates a unique index on <code>_id</code> when creating standard collections. There is no need to manually create an <code>{_id: 1}</code> index for ID lookups. This index supports lookup and uniqueness of `_id`, but does not enforce uniqueness on other business fields.

Example:

~~~javascript
db.orders.findOne({ _id: "ord-1001" });
~~~

If an order reuses an existing <code>_id</code>, inserting fails with a duplicate-key error. Yet two orders with duplicate <code>orderNumber</code> values can still exist without a dedicated invariant or unique index for that field.

## 4. Single-Field Indexes

### 4.1. Creating an Index on One Field

~~~javascript
db.orders.createIndex({ customerId: 1 });
~~~

In the index specification, <code>1</code> means ascending and <code>-1</code> means descending for standard indexes. Equality lookups can use the index regardless of direction. For single-field sorts, the engine can walk the index forward or backward as appropriate.

Example query:

~~~javascript
db.orders.find({ customerId: "cust-01" });
~~~

The <code>{customerId:1}</code> index narrows candidates compared to scanning all orders. Still, if one customer has hundreds of thousands of orders, the result set remains huge: use pagination/limit and projection rather than dumping every document into a Java <code>List</code>.

### 4.2. Indexing a Timestamp Field

~~~javascript
db.orders.createIndex({ createdAt: -1 });
~~~

This index helps queries fetching the newest orders **across the whole collection** or filtering/ranging by time. It is not necessarily best for "the newest PAID orders of **one customer**", because other customers' and statuses' orders are interleaved.

### 4.3. Do Not Index Fields Merely Because They Exist in the Schema

Every insert, update, or delete affecting an indexed key requires maintaining the index. Indexing every field burdens writes, storage, memory pressure, and build times. For rarely queried fields or tiny datasets, costs can outweigh benefits.

**Questions to ask:** Which queries will use this index, how often do they run, what is their selectivity, what are the SLAs, and what is the write impact?

### 4.4. Java Sync Driver: Creating a Single-Field Index

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

MongoCollection<Document> orders =
        database.getCollection("orders");

// Infrastructure/migration setup; never call on every HTTP request.
String indexName =
        orders.createIndex(Indexes.ascending("customerId"));

System.out.println(indexName);
~~~

<code>createIndex()</code> is a schema management operation communicating with the server. Run it during deployment or migration, never on hot request paths.

## 5. Compound Indexes: Key Order Is Design

A compound index contains multiple fields in order:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
~~~

This order matters: the index sorts keys first by <code>customerId</code>, then <code>status</code>, then <code>createdAt</code> and <code>_id</code> in the specified directions within each prefix group.

### 5.1. Primary Query

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
~~~

With equality on the leading two fields and sorting on the trailing two fields, the index can serve both filtering and sorting efficiently. Always inspect the execution plan to confirm; effectiveness depends on data and the optimizer—never promise latency from index shape alone.

### 5.2. Prefix Rule: Indexes Serve Contiguous Prefixes

Given index:

~~~text
{ customerId: 1, status: 1, createdAt: -1, _id: -1 }
~~~

Several patterns:

| Filter / sort | Observation |
|---|---|
| <code>customerId = ?</code> | Can use the leading prefix |
| <code>customerId = ? AND status = ?</code> | Can use the first two keys to narrow results |
| Above two equalities, sort createdAt DESC, _id DESC | Matches the sort direction of the remaining keys |
| Only <code>status = ?</code> | Missing leading <code>customerId</code>; cannot default to an efficient seek like an index starting with status |
| Only <code>createdAt &gt;= ?</code> | Missing first two prefix fields; inspect plan or evaluate separate index |
| Equality customerId, sort createdAt DESC without status filter | Status groups sit in between; no single chronological order across all statuses |
| Sort createdAt DESC, _id ASC | Mixed sort directions do not match stored key pair; measure index usability |

The prefix rule is an **important heuristic**, not the optimizer's sole rigid algorithm. MongoDB supports multiple query/index strategies; never claim "only one plan is possible". What matters is proving **the chosen plan has acceptable cost**.

### 5.3. Do Not Cram Every Field into One Giant Index

A long compound index is not always better than multiple smaller indexes. It:

- Is larger, consuming cache, storage, and write bandwidth.
- Helps less for queries skipping prefix fields.
- May not match opposite/mixed sort directions.
- Faces constraints in sharded environments or with array fields.
- Slows down schema/index migrations on large datasets.

Index choices should target **high-priority access patterns**, backed by measurements and maintenance plans.

## 6. ESR Principle: Equality, Sort, Range

A common compound index design guideline is **Equality – Sort – Range (ESR)**:

- **Equality (E):** fields filtered by exact equality or suitable set-membership predicates.
- **Sort (S):** fields to order results by.
- **Range (R):** fields constrained by bounds such as <code>$gte</code>/<code>$lt</code>.

Example:

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Here <code>customerId</code> and <code>status</code> are equalities; <code>createdAt</code> participates in both the range and sort. Putting equalities first, followed by time and tie-breaker, is a reasonable candidate.

### 6.1. ESR Is a Starting Point, Not an Immutable Truth

When a range predicate is extremely selective, placing range before part of the sort (sometimes called ERS) can perform better by shrinking candidate records; the trade-off is that the server may need an in-memory sort or alternative plan.

Example query:

~~~javascript
db.orders.find({
  customerId: "cust-01",
  totalCents: { $gte: NumberLong(10000000) }
}).sort({ createdAt: -1 }).limit(20);
~~~

Two alternatives to compare:

~~~javascript
// Prioritize sort after customerId.
db.orders.createIndex({
  customerId: 1, createdAt: -1, totalCents: 1
});

// Prioritize totalCents range after customerId.
db.orders.createIndex({
  customerId: 1, totalCents: 1, createdAt: -1
});
~~~

Do not conclude either the first or second index wins in every case. If very few orders meet the high total threshold, pruning candidates via <code>totalCents</code> can outweigh sorting cost. If most orders qualify and the page only needs the newest 20, scanning in time order can be faster. Use <code>explain("executionStats")</code> and benchmark on representative data.

### 6.2. Sort Directions in Compound Indexes

For <code>{createdAt:-1, _id:-1}</code>, MongoDB can traverse the index forward or fully in reverse once the equality prefix is fixed. However, sorting by <code>{createdAt:-1, _id:1}</code> is a **mixed** direction pattern, not equivalent to reversing the entire existing index.

When multiple documents share <code>createdAt</code>, adding <code>_id</code> or another unique secondary key ensures deterministic ordering. When querying Date fields (BSON Date), keep write and read precision consistent; never store arbitrary date strings and expect Date index ordering.

## 7. Covered Queries: When the Index Suffices to Answer

A query can be a **covered query** when both filter predicates and returned fields can be satisfied solely from the index under MongoDB's applicable constraints and rules. The engine can then avoid reading full documents.

Given index:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  createdAt: -1
});
~~~

And query:

~~~javascript
db.orders.find(
  {
    customerId: "cust-01",
    status: "PAID"
  },
  {
    _id: 0,
    customerId: 1,
    status: 1,
    createdAt: 1
  }
).sort({ createdAt: -1 }).limit(20);
~~~

This query has a **chance** of being covered because filter, sort, and projection fields are all inside the index and <code>_id</code> is excluded. Verify via `explain`; multikey indexes, collations, special filters, or execution plans can prevent covering.

### 7.1. Why Is `_id: 0` Needed?

MongoDB returns <code>_id</code> by default unless excluded. If the index does not include <code>_id</code>, returning that field can force a document fetch. Likewise, adding <code>totalCents</code> to the projection when the index lacks it means you cannot call the query covered merely because it used `IXSCAN`.

### 7.2. Optimizing Payload and Optimizing Scans Are Different Goals

- **Projection** shrinks fields sent over the wire and deserialized in Java.
- **Index lookup** reduces keys/documents examined.
- **Limit** caps returned items when executed with proper semantics.
- **Covered query** avoids reading full documents when all conditions hold.

A query returning 20 documents while scanning 500,000 keys still stresses the server. Conversely, a query with an efficient scan that returns 100 MB due to missing projection will still be slow over the network.

## 8. Unique Indexes: Protecting Data Invariants

### 8.1. Unique Index on a Single Field

~~~javascript
db.users.createIndex(
  { emailNormalized: 1 },
  { unique: true }
);
~~~

When a unique index is valid and active, no two documents can share the same <code>emailNormalized</code> index key per index comparison rules. This is a vital safeguard against race conditions: two Java instances concurrently checking that an email is unused and inserting cannot create duplicate unique keys under a naive "check-then-write" pattern.

However, a single-field unique index **is inappropriate** if the same email may exist in both tenant A and tenant B. In that case, the key must include the tenant.

### 8.2. Compound Unique Index for Multi-Tenancy

~~~javascript
db.users.createIndex(
  { tenantId: 1, emailNormalized: 1 },
  {
    unique: true,
    name: "uq_users_tenant_email"
  }
);
~~~

Meaning: the pair <code>(tenantId, emailNormalized)</code> must be unique. One email can appear in two different tenants if business rules allow.

Request behavior:

~~~text
Tenant A, a@example.com  -> OK
Tenant B, a@example.com  -> OK
Tenant A, a@example.com  -> DUPLICATE KEY
~~~

On sharded collections, unique indexes face restrictions tied to the shard key and cluster configuration; in many cases, a unique index must include the shard key as a prefix per MongoDB rules. Never assume any compound unique index carries identical guarantees across all sharding strategies.

### 8.3. Null and Missing Fields: A Common Trap

A standard MongoDB single-field unique index records missing fields as a <code>null</code> index key per index semantics. Thus, a normal **single-field unique index** does not allow unlimited documents missing the indexed field or having null: duplicate-key errors can occur.

Example:

~~~javascript
db.users.insertOne({
  _id: "u1", name: "Anonymous 1"
});

db.users.insertOne({
  _id: "u2", name: "Anonymous 2"
});

// With a standard unique index on emailNormalized,
// two documents missing emailNormalized can conflict.
~~~

With compound unique indexes, **key tuples** are evaluated: documents with missing/null on one component can coexist if other tuple components differ; do not blindly extrapolate single-field behavior to every compound index.

**Lesson:** If email is optional, decide explicitly whether uniqueness applies only to users who have an email or also to null/missing. Never rely on implicit missing-field behavior.

### 8.4. Partial Unique Index

To enforce uniqueness only on documents where `emailNormalized` is a string:

~~~javascript
db.users.createIndex(
  { tenantId: 1, emailNormalized: 1 },
  {
    unique: true,
    name: "uq_users_tenant_email_present",
    partialFilterExpression: {
      emailNormalized: { $type: "string" }
    }
  }
);
~~~

Only documents **matching the partial filter** are indexed and constrained by uniqueness here. Documents lacking `emailNormalized` or having another type are excluded, though schema validation is still needed to reject bad types if business rules forbid them.

You cannot rely on a partial index to enforce uniqueness across the whole collection if its filter covers only a subset. Furthermore, the query planner only uses a partial index when query predicates imply the index's filter condition, since using an incomplete index otherwise risks incomplete results.

### 8.5. Unique Does Not Handle Normalization Automatically

Are <code>"Alice@Example.com"</code> and <code>"alice@example.com"</code> the same account? That is decided by **business rules and collation/normalization**, not solely by a unique index.

Two approaches:

1. Store <code>emailNormalized</code> via an agreed normalization rule and place the unique index on that field.
2. Use a collation matching case-insensitive comparison requirements, and create/query the index with that collation.

Collation example:

~~~javascript
db.users.createIndex(
  { email: 1 },
  {
    unique: true,
    collation: { locale: "en", strength: 2 }
  }
);
~~~

A query aiming to use an index with a custom collation usually must specify a compatible collation, unless the collection default collation already matches. Collation only governs locale/strength comparison rules; it does not replace domain-specific email normalization rules. In particular, do not assume every email address should always be treated case-insensitively across all protocol contexts.

### 8.6. Unique Index Builds Fail if Duplicates Already Exist

If a collection already has two users with colliding keys, creating a unique index fails. Never randomly delete "duplicates" in production; instead:

1. Identify the business owner, key fields, and canonical value rules.
2. Detect duplicates and missing/null values.
3. Decide how to merge, reject, or fix data with an audit trail.
4. Halt or guard writes producing duplicates during migration.
5. Create and verify the index before deploying code relying on that invariant.

### 8.7. Java: Unique Index and Handling Duplicate Keys

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import com.mongodb.MongoWriteException;
import org.bson.Document;

MongoCollection<Document> users =
        database.getCollection("users");

users.createIndex(
        Indexes.ascending("tenantId", "emailNormalized"),
        new IndexOptions()
                .name("uq_users_tenant_email")
                .unique(true));

try {
    users.insertOne(new Document("_id", "usr-201")
            .append("tenantId", "tenant-a")
            .append("emailNormalized", "a@example.com"));
} catch (MongoWriteException failure) {
    // In production: inspect the error code before deciding
    // whether this is a unique conflict or another write failure.
    throw failure;
}
~~~

Catching <code>MongoWriteException</code> and returning "email already exists" for **every** failure is wrong: inspect the duplicate key error code (commonly 11000) and the offending index, and also account for other exception types (bulk write, write concern, timeout).

A unique index protects key sets yet does not automatically make every command **idempotent**. For retries after timeouts, use stable IDs/operation keys and verify whether an existing document matches the same payload and business intent.

## 9. Multikey Indexes: Array Fields

### 9.1. When a Field Is an Array, the Index Can Be Multikey

~~~javascript
db.products.createIndex({ tags: 1 });
~~~

If <code>tags</code> holds an array, MongoDB creates a multikey index across matching element values. Example document:

~~~javascript
{
  _id: "P-101",
  tags: ["java", "nosql", "database"]
}
~~~

Query:

~~~javascript
db.products.find({ tags: "nosql" });
~~~

can use the index to find products containing <code>"nosql"</code>. MongoDB manages array index entries and deduplicates document results per proper semantics rather than returning the same document multiple times for duplicate entries.

### 9.2. Compound Multikey Index

When frequently filtering products by category and tag:

~~~javascript
db.products.createIndex({
  category: 1,
  tags: 1
});
~~~

Query:

~~~javascript
db.products.find({
  category: "book",
  tags: "database"
});
~~~

This is a compound index where <code>tags</code> is an array, making it multikey once array documents exist. One index can be both **compound** and **multikey**; the five index categories in this lesson are not mutually exclusive.

### 9.3. The "Parallel Arrays" Restriction

MongoDB enforces a major restriction on compound multikey indexes: a single document cannot have **multiple independent indexed fields that are arrays**, as indexing parallel arrays is unsupported.

Dangerous example:

~~~javascript
{
  _id: "P-201",
  tags: ["java", "nosql"],
  colors: ["red", "blue"]
}
~~~

A compound index <code>{tags:1, colors:1}</code> may fail to build when a document has arrays in both fields; if the index is created first on clean data, subsequent writes violating the rule can be rejected.

Do not assume arbitrary array fields can be freely combined into compound indexes. Model data around queries and verify multikey limits on the target server version.

### 9.4. Arrays of Embedded Documents and $elemMatch

Suppose an order has product lines:

~~~javascript
{
  _id: "ord-3001",
  lines: [
    { sku: "P-101", qty: 1 },
    { sku: "P-102", qty: 8 }
  ]
}
~~~

Requirement: orders where **the same order line** has <code>sku="P-101"</code> and <code>qty &gt;= 5</code>.

The following query can be **semantically wrong**:

~~~javascript
db.orders.find({
  "lines.sku": "P-101",
  "lines.qty": { $gte: 5 }
});
~~~

Because the SKU condition can match the first element while `qty` matches the second, the document still matches under independent multi-dot-path query semantics.

Use <code>$elemMatch</code> to bind conditions to the same array element:

~~~javascript
db.orders.find({
  lines: {
    $elemMatch: {
      sku: "P-101",
      qty: { $gte: 5 }
    }
  }
});
~~~

Consider an index along two paths within the same array of embedded documents:

~~~javascript
db.orders.createIndex({
  "lines.sku": 1,
  "lines.qty": 1
});
~~~

When index keys traverse **one shared array path**, this differs from two independent parallel arrays. However, how well the index builds compound bounds depends on <code>$elemMatch</code>, index shape, and the query plan. Use <code>explain</code> to measure keys and documents examined.

### 9.5. Multikey Does Not Guarantee Every Sort Order

Arrays hold multiple elements and can generate multiple index entries per document. Sorting on array fields or combining filters/ranges has dedicated rules. Never assume a compound multikey index will always eliminate a sort stage or produce a covered query. Inspect the plan, especially when projections return array fields.

### 9.6. Unique Multikey Indexes Have Easily Misunderstood Semantics

Placing <code>unique:true</code> on an array field enforces uniqueness across **index keys between different documents**. Duplicate elements inside **the same document** do not necessarily violate a unique multikey index the way people expect when thinking "every element in the array must be unique".

For example, a user with <code>aliases:["a","a"]</code> is not automatically rejected by a unique multikey index as an intra-document array-uniqueness validator. If business rules require each alias inside a document's array to be distinct, enforce separate update/validation rules. If uniqueness across users is required, define boundaries and schema explicitly.

## 10. TTL Indexes: Automatically Deleting Expired Documents

TTL (**Time To Live**) indexes let MongoDB automatically purge old documents over time. They suit sessions, temporary tokens, intermediate state, or events with clear retention policies.

### 10.1. Two Expiration Models

**Model A — Expire after a fixed duration from a timestamp**

~~~javascript
db.sessions.createIndex(
  { createdAt: 1 },
  { expireAfterSeconds: 3600 }
);
~~~

A document becomes eligible for expiration once <code>createdAt + 3600 seconds</code> has elapsed. <code>createdAt</code> must be stored as a valid BSON Date.

**Model B — Expire at a precomputed `expiresAt` timestamp**

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

With <code>expireAfterSeconds:0</code>, MongoDB uses <code>expiresAt</code> directly as the expiration timestamp. This suits sessions or tokens with varying lifetimes.

### 10.2. Field Must Be a BSON Date

~~~javascript
db.sessions.insertOne({
  _id: "sess-101",
  userId: "usr-101",
  expiresAt: ISODate("2026-11-29T10:00:00Z")
});
~~~

A string like <code>"2026-11-29T10:00:00Z"</code> is not a BSON Date. If a document lacks the TTL field or stores an incompatible type, do not expect it to expire as designed. For arrays of Dates, MongoDB uses specific semantics based on the earliest date element; use a single-valued Date field to avoid accidental premature deletion.

### 10.3. TTL Monitor Deletes Asynchronously

**A TTL index is not a millisecond-exact deletion timer.** MongoDB runs a background task checking and deleting eligible documents, subject to server load, backlog size, and deletion progress. Documents can persist for some time after <code>expiresAt</code>.

For access tokens or security-sensitive sessions, the API must still check expiration at read/validation time:

~~~javascript
db.sessions.findOne({
  _id: "sess-101",
  expiresAt: { $gt: new Date() }
});
~~~

The <code>$gt</code> check actively excludes expired sessions even when the TTL monitor has not physically deleted them yet. Use a **trusted clock**, accounting for clock skew and timezones; MongoDB BSON Date represents a UTC instant to millisecond precision and carries no zone ID.

### 10.4. TTL Indexes Primarily Use a Single Date Field

Standard MongoDB TTL indexes require a **single-field** specification. Do not design a compound TTL like <code>{tenantId:1, expiresAt:1}</code> expecting MongoDB to expire documents by tenant and `expiresAt` like a compound query index. Special/partial TTL cases exist depending on time-series features and versions, which require verifying exact support boundaries.

If queries frequently filter on <code>userId</code> and <code>expiresAt</code>, maintain **a separate query index** alongside the single-field TTL index:

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);

// Separate index for querying active sessions per user.
db.sessions.createIndex({
  userId: 1, expiresAt: 1
});
~~~

More indexes add write and memory costs; only add the query index if real access patterns warrant it.

### 10.5. Java: Creating a TTL Index and Storing Date with the Right Type

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;
import java.util.concurrent.TimeUnit;

MongoCollection<Document> sessions =
        database.getCollection("sessions");

sessions.createIndex(
        Indexes.ascending("expiresAt"),
        new IndexOptions()
                .name("ttl_sessions_expiresAt")
                .expireAfter(0L, TimeUnit.SECONDS));

Instant expiry = Instant.now().plusSeconds(3600);

sessions.insertOne(
        new Document("_id", "sess-101")
                .append("userId", "usr-101")
                .append("expiresAt", Date.from(expiry)));
~~~

This example uses the **MongoDB Java Sync Driver** and <code>java.util.Date</code> so the driver writes a BSON Date. If the application maps <code>java.time.Instant</code> via POJOs, verify the codec/mapping configuration. Never convert <code>Instant</code> to String and expect TTL to treat it as a date.

### 10.6. TTL and Retention Are Not Legal Data Erasure

TTL-expired data may still reside in backups, replicas, logs, or other event streams per retention policies. If compliance requires erasing personal data across the whole system, design full lifecycle management, backup retention, and verifiable deletion policies. TTL only deletes eligible documents **within its collection scope**.

### 10.7. Enabling TTL on Collections with Large Expired Backlogs

When turning on TTL on a collection that already holds huge numbers of expired documents, MongoDB may begin deleting many records, generating heavy write/I/O load and impacting other queries. Before rollout, estimate expired counts, verify backups, and perform bounded cleanup or staged migration per plan.

## 11. Five Index Categories: Quick Comparison

| Type / trait | Example | Purpose | Key limitations |
|---|---|---|---|
| **Single-field** | <code>{customerId:1}</code> | Filter/sort on one field | Insufficient for arbitrary multi-field filters + sorts |
| **Compound** | <code>{customerId:1,status:1,createdAt:-1}</code> | Combine filters and sort; leverage prefix | Key order and sort directions govern benefit |
| **Unique** | <code>{tenantId:1,emailNormalized:1}</code>, unique | Prevent duplicate business keys | Null/missing, collation, partial, sharded constraints |
| **Multikey** | <code>{tags:1}</code> when tags is an array | Query by array elements | Parallel arrays, bounds, sorting, and special uniqueness rules |
| **TTL** | <code>{expiresAt:1}</code>, expireAfterSeconds=0 | Time-based document cleanup | Non-instant deletion, requires BSON Date, never replaces validation |

An index can combine multiple traits: <code>{tenantId:1, aliases:1}</code> can be compound, multikey, and unique at once if data and options allow. TTL has dedicated constraints and cannot be arbitrarily attached to ordinary compound indexes.

## 12. A Java Class Managing Indexes per Collection

The following illustrates the MongoDB Java Sync Driver 5.x series with a <code>MongoDatabase</code> obtained from a **shared `MongoClient`**. Index creation is an administrative operation to run during migration or startup, not per request.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

final class ShopIndexBootstrap {
    private final MongoDatabase database;

    ShopIndexBootstrap(MongoDatabase database) {
        this.database = database;
    }

    void ensureIndexes() {
        MongoCollection<Document> orders =
                database.getCollection("orders");

        MongoCollection<Document> users =
                database.getCollection("users");

        MongoCollection<Document> products =
                database.getCollection("products");

        MongoCollection<Document> sessions =
                database.getCollection("sessions");

        // Query: latest PAID orders of a customer.
        orders.createIndex(
                Indexes.compoundIndex(
                        Indexes.ascending("customerId", "status"),
                        Indexes.descending("createdAt", "_id")),
                new IndexOptions()
                        .name("idx_orders_customer_status_recent"));

        // Uniqueness within a tenant.
        users.createIndex(
                Indexes.ascending("tenantId", "emailNormalized"),
                new IndexOptions()
                        .name("uq_users_tenant_email")
                        .unique(true));

        // MongoDB automatically detects multikey when tags is an array.
        products.createIndex(
                Indexes.compoundIndex(
                        Indexes.ascending("category"),
                        Indexes.ascending("tags")),
                new IndexOptions()
                        .name("idx_products_category_tags"));

        // Document expires at its expiresAt timestamp.
        sessions.createIndex(
                Indexes.ascending("expiresAt"),
                new IndexOptions()
                        .name("ttl_sessions_expiry")
                        .expireAfter(0L, TimeUnit.SECONDS));
    }
}
~~~

### 12.1. Caveats When Using a Bootstrap Class

- If <code>users.emailNormalized</code> is optional, **the standard unique index above is unsuitable** for every dataset. Require the field in the schema or switch to the partial unique index discussed earlier.
- An existing index with the same name but different specification or options can fail; <code>createIndex</code> does not automatically "repair divergent indexes".
- When running multiple service instances, avoid letting all instances launch heavy index builds concurrently without migration/schema ownership coordination.
- Building indexes on large collections consumes substantial resources. Check <code>createIndex</code> permissions, production load, and rollback plans.
- The Java driver merely submits the create command; inspect metadata and execution plans afterward to confirm the index actually exists and is used.

### 12.2. Partial Unique Variant in Java

~~~java
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

users.createIndex(
        Indexes.ascending("tenantId", "emailNormalized"),
        new IndexOptions()
                .name("uq_users_tenant_email_present")
                .unique(true)
                .partialFilterExpression(
                        new Document("emailNormalized",
                                new Document("$type", "string"))));
~~~

Keep only **one primary uniqueness strategy** for the same requirement: if a standard unique index already exists, adding a partial unique index does not remove the old one. Migrate the old index cleanly after verifying the impact of changing the invariant.

## 13. Java: Using Filter, Sort, Projection, and Limit Matching the Index

After creating the compound index for orders, push all conditions down to MongoDB:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

final class MongoRecentPaidOrders {
    private final MongoCollection<Document> orders;

    MongoRecentPaidOrders(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> findRecent(
            String customerId,
            Instant fromInclusive,
            int pageSize) {

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                    "pageSize must be between 1 and 100");
        }

        return orders.find(Filters.and(
                    Filters.eq("customerId", customerId),
                    Filters.eq("status", "PAID"),
                    Filters.gte("createdAt",
                            Date.from(fromInclusive))))
                .projection(Projections.include(
                        "_id", "createdAt", "totalCents"))
                .sort(Sorts.orderBy(
                        Sorts.descending("createdAt"),
                        Sorts.descending("_id")))
                .limit(pageSize)
                .into(new ArrayList<>());
    }
}
~~~

Explanation:

1. <code>Filters</code> creates BSON predicates; user input is never concatenated into JSON strings.
2. <code>sort</code> follows the key directions of the compound index.
3. <code>limit</code> bounds returned documents server-side instead of calling Java <code>stream().limit()</code> after loading everything.
4. <code>projection</code> returns only needed fields; here <code>totalCents</code> **is not in the index** created earlier, so the query is not automatically covered.
5. <code>createdAt</code> is a BSON Date: pass <code>Date.from(Instant)</code> to preserve typed temporal comparisons with millisecond precision.

### 13.1. Why Might the Index Still Require FETCH?

Selected fields are <code>_id</code>, <code>createdAt</code>, and <code>totalCents</code>. The index covers <code>customerId</code>, <code>status</code>, <code>createdAt</code>, <code>_id</code>, yet **lacks `totalCents`**. MongoDB can use the index to filter and sort, then `FETCH` qualifying documents to read the total amount.

If this query is a hot path and a covering index delivers measurable wins, consider including <code>totalCents</code> in an index. Yet every added field enlarges the index and increases write cost. Never change indexes without measurements.

### 13.2. Java: Querying Same-Element Arrays

~~~java
import com.mongodb.client.model.Filters;
import org.bson.Document;

var matchingLines = orders.find(
        Filters.elemMatch(
                "lines",
                Filters.and(
                        Filters.eq("sku", "P-101"),
                        Filters.gte("qty", 5))));

for (Document order : matchingLines.limit(100)) {
    System.out.println(order.getString("_id"));
}
~~~

With <code>$elemMatch</code>, both conditions apply to **the same embedded document** inside the <code>lines</code> array. Having a matching multikey index can reduce scans, yet inspect the plan rather than assuming optimal index usage automatically.

## 14. Reading `explain`: Evidence Instead of Guessing

### 14.1. Running `explain("executionStats")` in `mongosh`

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20).explain("executionStats");
~~~

Metrics typically worth inspecting:

| Field | Practical meaning |
|---|---|
| <code>winningPlan</code> | Plan chosen by the optimizer; inspect stages and index used |
| <code>IXSCAN</code> | Index scan step present |
| <code>COLLSCAN</code> | Collection scan step present |
| <code>FETCH</code> | Document lookup step for fields outside index |
| <code>SORT</code> | Sort step; inspect cost and whether it is blocking |
| <code>totalKeysExamined</code> | Index keys scanned |
| <code>totalDocsExamined</code> | Documents examined |
| <code>nReturned</code> | Results returned |
| <code>executionTimeMillis</code> | Server timing for that plan run, not equivalent to HTTP latency |

Stage names and plan structures vary across MongoDB versions and query execution engines. Do not expect every server version to output identical JSON structures.

### 14.2. Inferring from Metrics: Example

Suppose two query executions both return 20 documents:

| Metric | No suitable index | Suitable compound index |
|---|---:|---:|
| <code>nReturned</code> | 20 | 20 |
| <code>totalDocsExamined</code> | 400,000 | 20 |
| <code>totalKeysExamined</code> | 0 | 20 |
| Sort step | May need large sort | Satisfied from index |
| Returned payload | Similar if projection/limit match | Similar |

Numbers in the table are **illustrative**, not live benchmarks or guarantees across all MongoDB workloads. They demonstrate that even when two queries return identical network payloads, server CPU and I/O can differ drastically because of the index.

### 14.3. Avoid Looking at Only One Metric

Small <code>nReturned</code> is not enough: a query could still scan vast numbers of keys. Seeing <code>IXSCAN</code> is not enough either: scanning the entire index or fetching massive numbers of documents to filter afterward remains expensive.

Also inspect:

- Ratio of keys/docs examined to `nReturned`.
- Presence of blocking sorts.
- Number of documents fetched.
- p95/p99 latency under load.
- Index size, cache pressure, and write volume.
- Selectivity differences across tenants/statuses.
- Behavior on typical queries vs. outlier/large customers.

## 15. Java: Inspecting Indexes and Observing Metadata

The MongoDB Sync Driver supports listing indexes:

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> orders =
        database.getCollection("orders");

for (Document index : orders.listIndexes()) {
    System.out.println(index.toJson());
}
~~~

Metadata documents contain name, specification, and options such as <code>unique</code>, <code>expireAfterSeconds</code>, <code>partialFilterExpression</code>, and more depending on the index. Use this metadata to detect schema drift across dev, staging, and production.

### 15.1. Do Not Start with `hint()`

Hints can help in controlled experiments or troubleshooting to force the planner onto a specific index, yet should not be hardcoded into every query upfront. If an index is renamed or dropped, hinted queries fail; forcing a poor index worsens plans. Let the optimizer pick by default and measure carefully before ever applying a hint.

### 15.2. Index Stats and Unused Indexes

MongoDB provides diagnostic tools like <code>$indexStats</code> and profiling/monitoring to observe index usage. An index "unused" for a few hours is not necessarily useless: it might serve monthly/quarterly jobs or enforce uniqueness. Unique indexes provide **data integrity protection** even when rarely queried.

Never drop an index purely because its query access counter looks low without checking data integrity invariants and all workloads.

## 16. Production Costs of Creating and Maintaining Indexes

### 16.1. Indexes Speed Reads at the Expense of Writes

Every insert into <code>orders</code> must update applicable indexes. Modifying indexed fields triggers index key updates. Deletes update indexes too. Large indexes consume storage and memory cache, increasing write amplification and backup/restore durations.

Having ten indexes on a write-heavy collection carries very different overhead than two essential indexes. There is no universal "maximum N indexes for all collections"; measure throughput and latency against real data.

### 16.2. Index Builds on Large Collections

Creating an index on a collection with tens of millions of documents can:

- Consume substantial CPU, memory, disk, and I/O.
- Add replication and storage load.
- Take significant build time, especially with uniqueness validation or large multikey arrays.
- Fail due to duplicates, insufficient disk, or invalid specifications.
- Impact concurrent reads and writes differently depending on server version and topology.

Rollouts need staging rehearsal, resource monitoring, scheduled maintenance windows, rollback plans, and clear migration ownership. Never let autoscaling service pods automatically fire heavy index builds at startup.

### 16.3. Changing Indexes Is Not Just Updating Java Code

Suppose the old index is:

~~~javascript
db.orders.createIndex({ customerId: 1 });
~~~

And must be replaced with:

~~~javascript
db.orders.createIndex({
  customerId: 1, status: 1, createdAt: -1
});
~~~

Do not drop the old index immediately when deploying new code. First build the new index, verify query plans and metrics, audit workloads using the old index, and only then drop the old index if no longer needed. At large scale, account for resource pressure and concurrent operations during transitions.

### 16.4. Unique Migrations Require Data Cleanup

If `emailNormalized` already contains duplicates, adding a unique index will not magically fix the data. Count duplicates and define explicit cleanup rules first, especially for null/missing values and normalization discrepancies. Index migrations serve **data correctness**, not only read speed.

### 16.5. TTL Rollouts Can Trigger Heavy Delete Load

Before enabling TTL on <code>expiresAt</code> on a collection holding years of data, count or sample already-expired records, ensure backups, and estimate I/O and retention impact. A new TTL index can trigger massive background backlog deletions.

## 17. Data Discipline That Governs Index Effectiveness

### 17.1. Data Types Must Be Consistent

If <code>createdAt</code> is a BSON Date in some documents and a String in others, Date range queries will behave inconsistently across documents. Indexes do not coerce Strings into Dates. Standardize schemas and migrate legacy data.

### 17.2. Collation Must Match Comparison Intent

A case-insensitive index may not serve queries omitting the matching collation. Pick product comparison rules and apply them uniformly at index creation, write time, and query time. Never blindly rely on locale-dependent <code>toLowerCase()</code> across Unicode if business logic demands specific normalization.

### 17.3. Null and Missing Can Differ in Business Rules

MongoDB defines specific query and index semantics for null/missing, yet business logic may differentiate "never registered an email" from "email removed" or "null email from mapping bug". Standard unique indexes do not replace schema validators.

### 17.4. Larger Arrays Make Multikey Indexes Heavier

A document with thousands of array elements generates massive numbers of index entries, impacting update times and storage. If arrays grow unbounded or elements need independent querying, consider splitting into a separate collection matching access patterns.

### 17.5. Non-Sargable Expressions or Regex

Expressions transforming fields at query time, unanchored regexes, or complex computed filters may fail to use B-tree indexes like simple equality/range predicates. Do not add a B-tree index expecting every search query to accelerate; if full search is a core use case, evaluate dedicated search indexing mechanisms and deployment scale.

## 18. Pagination and Indexes: Avoiding Unstable Sorts

Offset pagination:

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).skip(10000).limit(20);
~~~

This still traverses many skipped entries. On deep pages, cost rises and concurrent changes can cause duplicates or skipped items.

### 18.1. Keyset Pagination

After the previous page ends at <code>(lastCreatedAt, lastId)</code>, the next page in descending order needs a lexicographic condition:

~~~javascript
db.orders.find({
  customerId: "cust-01",
  status: "PAID",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T10:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T10:00:00Z"),
      _id: { $lt: "ord-0900" }
    }
  ]
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
~~~

The data types of <code>createdAt</code> and <code>_id</code> must match the sort and cursor. If IDs are <code>ObjectId</code>, the cursor must preserve ObjectId rather than comparing as strings. A compound index on customer/status/createdAt/_id can assist the filter branches, though inspect the real plan because `$or` optimization varies.

Keyset pagination typically beats deep offsets, yet **does not automatically provide a consistent snapshot** when writes continue concurrently. Establish an explicit contract for mutations during pagination.

## 19. Testing Correctness: Indexes Never Replace Result Verification

### 19.1. Essential Test Cases

| Index group | Basic tests | Boundary tests |
|---|---|---|
| Single-field | customerId filter returns right documents | Zero matches, missing field, heavily skewed distribution |
| Compound | Equality filter, sort, and limit accurate | Tied createdAt, reversed sort directions, query skipping prefix |
| Unique | Duplicate key rejected across two documents | Null/missing, distinct tenants, concurrent inserts, partial filter |
| Multikey | Tag query finds matching element | Empty array, duplicate tags, two conditions on different elements |
| TTL | Document with Date expiresAt eligible for removal | String/missing expiresAt, exact boundary instant, TTL delayed |
| Covered query | Explain shows reduced FETCH where applicable | Adding unindexed projection field alters plan |
| Migration | New index built and used by queries | Legacy duplicates, missing privileges, index spec conflicts |

**Important:** Testing merely that "MongoDB returns the right data" does not prove an index is used effectively. Test correctness **and** inspect query plans/performance separately.

### 19.2. Unit Tests vs. Integration Tests Serve Different Goals

Unit tests verify predicate builders and validators. Integration tests against a real MongoDB instance are required to verify unique indexes, multikey semantics, TTL monitoring, collation, BSON types, query plans, and concurrency behavior.

Example test architecture:

~~~text
JUnit 5
  |
  +-- MongoDB Testcontainers / isolated test deployment
       |
       +-- Seed test data, indexes, versions
       +-- Insert/query and assert results
       +-- Verify DuplicateKeyException / write error codes
       +-- Inspect listIndexes and explain
       +-- Clean up isolated test database
~~~

When running Testcontainers, pin compatible MongoDB, driver, and JDK versions. Never point destructive or TTL tests at production databases.

### 19.3. TTL Tests Must Accommodate Asynchronous Execution

Do not write brittle tests like:

~~~text
Insert expiresAt = now - 1 second
sleep(100)
assert document == null
~~~

The TTL monitor runs in the background and may not have deleted the document yet. For real TTL tests, poll within a **generous deadline** and fail if the deadline expires; avoid fixed single sleeps as proof of TTL semantics. For expiration security logic, test separately that queries/APIs **never return expired sessions**, even while the document physically remains.

### 19.4. Testing Uniqueness Under Concurrent Writes

Two threads concurrently insert users with <code>(tenant-a, emailNormalized=a@example.com)</code>. Neither may commit **two distinct documents with the same unique key**. However, a timeout leaves an ambiguous outcome; inspect the final document/operation ID state rather than blindly treating every exception as a duplicate.

### 19.5. Measuring on Representative Data

Test with:

- Few documents vs. millions of documents.
- One tenant holding 50% of the data while other tenants are tiny.
- Status PAID accounting for 1%, 50%, and 99%.
- Tag arrays of 2 elements vs. 200 elements.
- Large backlogs of expired sessions when enabling TTL.
- Multiple concurrent writers and queries during index builds.

Data skew and concurrency often make an index look great in dev yet perform poorly in production.

## 20. Troubleshooting by Symptom

### 20.1. "Created an index, yet the query is still slow"

Inspect <code>explain("executionStats")</code>, checking key order, prefix, filters, sorts, collations, and keys/docs examined. An index mismatched with the query shape will not optimize it automatically. Also inspect server load, memory/cache, and network.

### 20.2. "Unique index build failed"

Check for duplicate data, missing/null values, field types, and collations. For compound unique indexes, check key **tuples**. On sharded collections, check shard key restrictions. Never randomly delete data just to get an index build to pass.

### 20.3. "Two users without email caused a duplicate key error"

Standard single-field unique indexes follow null/missing semantics. Consider requiring email in the schema or switching to a partial unique index covering only valid emails. Inspect legacy indexes and existing data too.

### 20.4. "A document could not be indexed due to an array field"

Normally arrays create multikey entries; however, compound indexes spanning **parallel arrays** are restricted. Inspect field schemas, array types, and index key paths. Never fix this by dropping uniqueness or swallowing write errors if the invariant still matters.

### 20.5. "Queries on lines.sku and lines.qty return wrong orders"

The two conditions may be matching two different elements in the same array. Use <code>$elemMatch</code> whenever the same element must satisfy all conditions.

### 20.6. "Sessions still exist past expiresAt"

TTL cleanup is asynchronous; verify the TTL index actually exists, `expireAfterSeconds` is configured properly, <code>expiresAt</code> is a BSON Date, and the TTL monitor is running without a massive delete backlog. For access control, filter expiration at query/API level rather than relying on physical deletion.

### 20.7. "After adding an index, writes slowed down or disk filled up"

Inspect total index count, sizes, multikey entry counts, update frequency on indexed fields, disk I/O, cache pressure, and index builds/backfills. Consider pruning redundant indexes based on workload, yet **never** drop a unique index merely due to low query counts.

### 20.8. "Index is used locally but not in production"

Data distribution, statistics, workload, engine version, collation, query parameters, or plan caches may differ. Use safe production metrics and explain, check for schema drift, and never force hints from a single local benchmark.

## 21. Designing a Minimal Index Set for the Store

Based on the four primary use cases, an illustrative setup:

| Collection | Index | Reason | Cost / condition |
|---|---|---|---|
| orders | <code>{_id:1}</code> built-in | Order lookup by ID | Mandatory uniqueness on `_id` |
| orders | <code>{customerId:1,status:1,createdAt:-1,_id:-1}</code> | Filter and sort customer orders | Write amplification; prefix-skipping queries may suffer |
| users | <code>{tenantId:1,emailNormalized:1}</code>, unique | Unique email per tenant | Must define null/missing and collation rules |
| products | <code>{category:1,tags:1}</code> | Search products by category/tag | Multikey entries; avoid parallel arrays |
| sessions | <code>{expiresAt:1}</code>, TTL 0s | Clean up expired sessions | Non-instant removal; security must check expiry |
| sessions | <code>{userId:1,expiresAt:1}</code> if needed | List active sessions per user | Extra index; add only if workload justifies |

This is a **testable starting point**, not an immutable optimal set. Depending on workload, additional indexes may be needed for analytics, admin consoles, archiving, or background jobs. What matters is that **every index has a measurable query or invariant justifying its existence**.

## 22. Practice Exercise: From Requirements to Indexes, Java Queries, and `explain`

**Scenario:** A Java application manages orders, users, products, and sessions in MongoDB as the document store. Read/write requirements:

- Display a customer's 20 newest PAID orders.
- Prevent duplicate normalized emails within the same tenant; email may be optional for users who have not completed registration.
- Find products tagged <code>nosql</code> in category <code>book</code>.
- Find orders containing an order line with SKU P-101 and quantity at least 5 **on the same line**.
- Disallow session usage after <code>expiresAt</code>; expired data should clean up automatically, with bounded cleanup delay acceptable.

### Part A — Schema/Index Design

1. Write the MongoDB queries identifying equality, range, sort, limit, and projection.
2. Design the compound index for orders; explain why the order <code>customerId</code>, <code>status</code>, <code>createdAt</code>, <code>_id</code> fits.
3. Design a **partial unique index** for optional emails; test null/missing and two distinct tenants.
4. Create the multikey index for products; verify tag queries match a single array element.
5. Write the <code>$elemMatch</code> query for order lines; create a matching multikey index if measurements show benefit.
6. Create the TTL index on BSON Date <code>expiresAt</code>; explain why the API still needs an unexpired predicate.

### Part B — Java Sync Driver

Write an <code>IndexBootstrap</code> class and repositories:

~~~text
MongoClient singleton
  -> MongoDatabase("shop")
     -> orders: recentPaid(customerId, from, pageSize)
     -> users: createUniqueUser(tenantId, emailNormalized)
     -> products: findByCategoryAndTag(category, tag)
     -> orders: findWithMatchingLine(sku, minQty)
     -> sessions: findActiveSession(sessionId, now)
~~~

Use proper driver APIs and types; store BSON Dates for timestamps, check duplicate key error codes, and avoid creating clients or indexes per request.

### Part C — Performance Evidence

1. Seed hundreds of thousands of orders across varied status and customer distributions.
2. Measure the query without a specialized index (on a test collection—never drop production indexes).
3. Create the compound index and run <code>explain("executionStats")</code>.
4. Record keys/docs examined, `nReturned`, blocking sorts, and latency.
5. Test narrow projections and explain why they shrink payloads without necessarily eliminating `FETCH`.
6. Test page 1 and deep pages; compare `skip` with keyset pagination where applicable.

### Part D — Correctness Evidence

| Test | Expected outcome |
|---|---|
| Two users with same email/tenant | Cannot create two documents violating unique index |
| Two users with same email, different tenants | Allowed if business rules permit |
| Multiple users missing email | No duplicate error when partial index and schema are properly designed |
| `lines` array with SKU on element 1, qty on element 2 | <code>$elemMatch</code> query does not falsely match |
| Session `expiresAt` passed while document still present | API treats session as expired |
| Delayed TTL monitor | Not a security bug because API checks expiry |
| Sorted query with tied `createdAt` | Uses `_id` tie-breaker for deterministic order |
| Unique index build on duplicate data | Migration detects and resolves before enforcing invariant |
| Every insert/update | Evaluate overhead across all indexes |
| Dropping old index in test | Verify related plans/queries do not unexpectedly regress |

### Part E — Report

Submit a table containing: query pattern, index specification, type/unique/TTL/multikey options, documentation of when the index applies, `explain` outputs, bytes returned, p95 benchmarks, and write throughput impact. For index builds/migrations, document data cleanup risks, rollback, and backward compatibility.

**Passing criteria:** Select indexes from queries and invariants rather than "indexing every field"; interpret prefix/ESR correctly; handle unique/null/missing, arrays/<code>$elemMatch</code>, and async TTL accurately; and prove decisions with query plans and integration tests rather than speculation.

## 23. Self-Assessment Questions

1. Why is seeing a query return 20 documents insufficient to conclude it is efficient?
2. For which access patterns does <code>{customerId:1}</code> differ from <code>{customerId:1,status:1,createdAt:-1}</code>?
3. Why does field order inside a compound index matter?
4. What does the prefix rule say if a query filters only on the second field of a compound index?
5. What is the ESR rule, and when should you compare placing range before sort?
6. Why is sorting by <code>{createdAt:-1,_id:1}</code> not equivalent to traversing a <code>{createdAt:-1,_id:-1}</code> index in reverse?
7. When can a query be covered, and why can default <code>_id</code> break covering?
8. Does a unique index on `emailNormalized` prevent two concurrent HTTP requests from inserting the same email?
9. Why can a unique index on an optional field fail when multiple documents omit that field?
10. How does a partial unique index change the enforcement scope?
11. Why should multi-tenant systems consider compound unique indexes instead of single-field email uniqueness?
12. Are collation and email normalization the same mechanism?
13. How does a <code>tags</code> array make a single-field index multikey?
14. Why can't you freely create a compound multikey index across two parallel arrays?
15. Which operator is required when two conditions must hold on the same array element?
16. Does a unique multikey index guarantee that all elements inside a single document's array are distinct?
17. How must the timestamp field be typed for a TTL index with <code>expireAfterSeconds:0</code>?
18. Why does a TTL-expired document still existing in the collection neither prove a database bug nor mean the session is valid?
19. Why does adding a compound index on <code>userId</code> and <code>expiresAt</code> not replace a single-field TTL index?
20. What evidence do <code>IXSCAN</code>, <code>COLLSCAN</code>, <code>FETCH</code>, and <code>SORT</code> provide?
21. Why can adding a new index slow down writes and expand disk usage sharply?
22. What steps should precede enabling a unique index on an existing collection with legacy data?
23. Why should <code>createIndex</code> never run on every HTTP request?
24. Why might an index rarely used by queries still be critical?
25. In a sharded collection, how must unique index creation align with the shard key?

**Conclusion:** MongoDB indexes are a design element of **queries, data invariants, and lifecycle**, not just a speed switch. **Single-field** indexes aid single-field access; **compound** indexes leverage prefixes and sorting for access patterns; **unique** indexes protect business keys within defined scopes; **multikey** indexes serve arrays with <code>$elemMatch</code> semantics and specific restrictions; and **TTL** indexes clean up documents over time without instant deletion or replacing API expiration checks. When building Java applications on MongoDB, tie every index to measured justification, roll out via controlled migrations, verify with <code>explain</code> and integration tests, and account for write cost, storage, security, and recovery.
