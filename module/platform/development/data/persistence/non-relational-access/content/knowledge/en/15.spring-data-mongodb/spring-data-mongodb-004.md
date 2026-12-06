# Building Queries with Query, Criteria, and Update

## 1. Framing the Problem in Java and MongoDB Applications

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses NoSQL storage models including document, key-value, wide-column, and graph. MongoDB is a **document** system, alongside Redis, Cassandra, and Neo4j. In the **Spring Data MongoDB** chapter, the goal of this lesson is to build queries and updates using the trio **Query, Criteria, and Update**.

Suppose an Order Service needs to:

1. Return a customer's 20 newest PAID orders, scoped to the right tenant.
2. Find orders containing an order line with a specific SKU and minimum quantity.
3. Confirm an order if it is still in CREATED status and its version has not changed.
4. Execute a multi-document storage operation or initialize a read model if it does not yet exist.
5. Prevent duplicate updates after timeouts, cross-tenant updates, and loading too much BSON into the JVM.

Spring Data MongoDB uses:

- <code>Criteria</code>: expresses predicates (equality, range, AND/OR, array, exists).
- <code>Query</code>: wraps predicates with sort, limit, skip, and projection.
- <code>Update</code>: describes document modification operations such as <code>$set</code>, <code>$inc</code>, <code>$unset</code>, <code>$push</code>.
- <code>MongoTemplate</code>: translates these descriptions into MongoDB commands and maps results.

Simple example:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

Query q = Query.query(
        Criteria.where("id").is("ord-1001")
                .and("status").is("CREATED"));
Update u = new Update().set("status", "CONFIRMED");

mongoTemplate.updateFirst(q, u, OrderDocument.class);
~~~

This snippet requests updating **one document** matching the filter; it does not automatically create a shared transaction across Redis, Cassandra, and Neo4j.

### Target Outcomes

After this lesson, learners can explain the execution path of a query, write complete filters with Java/BSON type mapping, choose the right update APIs, design concurrency overwrite protection, and build integration tests to prove correctness and performance.

## 2. Query, Criteria, and Update in Spring Architecture

~~~mermaid
flowchart LR
    A["Java API / service"] --> B["Repository adapter"]
    B --> C["Criteria + Query / Update"]
    C --> D["MongoTemplate"]
    D --> E["MongoConverter / mapping metadata"]
    E --> F["MongoDB Java Driver"]
    F --> G[("MongoDB collection")]
~~~

| Component | Responsibility | What It Is Not |
|---|---|---|
| <code>Criteria</code> | Describes BSON filter conditions | An executed command |
| <code>Query</code> | Filter, sort, projection, skip/limit | A ResultSet or transaction |
| <code>Update</code> | Set of document modification operators | A write that has already run |
| <code>MongoTemplate</code> | Sends commands and maps entities | A new MongoClient per request |
| <code>MongoConverter</code> | Converts between Java properties and BSON | A comprehensive business validator |
| <code>MongoTransactionManager</code> | Manages MongoDB transactions when properly configured | Automatic XA transaction across multiple stores |

Query/Criteria/Update objects are built in Java first. Commands are actually sent to MongoDB when calling <code>find</code>, <code>findOne</code>, <code>updateFirst</code>, <code>upsert</code>, <code>findAndModify</code>, or an appropriate template method.

### 2.1. How Does It Differ from the MongoDB Java Sync Driver?

Direct driver:

~~~java
collection.find(
    com.mongodb.client.model.Filters.eq("status", "PAID"));
~~~

Spring Data MongoDB:

~~~java
Query q = Query.query(
        Criteria.where("status").is("PAID"));
List<OrderDocument> result =
        template.find(q, OrderDocument.class);
~~~

Both approaches send filters to MongoDB. Spring Data adds mapping, abstractions, and Spring integration, but does not eliminate requirements for indexing, timeouts, consistency, or query design. Do not confuse <code>com.mongodb.client.model.Filters</code> with <code>org.springframework.data.mongodb.core.query.Criteria</code>.

## 3. Dependencies, Configuration, and Lifecycle

A **synchronous** Spring Boot application can use the starter (e.g., Boot 3.x):

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-mongodb</artifactId>
</dependency>
~~~

Or Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-mongodb")
}
~~~

To keep driver and Spring Data versions consistent, use the dependency management/BOM of your Spring Boot version. Do not treat a version in examples as the latest; when upgrading major versions, check package/configuration/compatibility changes.

Illustrative local configuration:

~~~yaml
spring:
  data:
    mongodb:
      uri: mongodb://localhost:27017
      database: shop
~~~

The configuration above is only suitable for appropriate local environments; production must obtain URIs/credentials from secure configuration or a secret manager, enable TLS/least-privilege roles, and configure timeouts/connection pools per SLA. Never commit real passwords to a repository.

Injecting <code>MongoTemplate</code>:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class MongoOrderRepository {
    private final MongoTemplate template;

    public MongoOrderRepository(MongoTemplate template) {
        this.template = template;
    }
}
~~~

Spring Boot can auto-configure MongoClient/connection pools, MongoDatabaseFactory, and MongoTemplate. Keep client/template aligned with the application lifecycle; do not create clients per HTTP request. In reactive projects, <code>ReactiveMongoTemplate</code> is a separate Publisher-based API; do not call blocking MongoTemplate on an event loop without an appropriate threading strategy.

## 4. Entity Mapping: Java Property Names and BSON Fields

Suppose the database holds the document:

~~~javascript
{
  _id: "ord-1001",
  tenant_id: "tenant-a",
  customer_id: "cust-01",
  status: "PAID",
  created_at: ISODate("2026-11-29T03:15:30Z"),
  total_cents: NumberLong(259000),
  version: NumberLong(7),
  lines: [
    { sku: "P-101", quantity: 2 },
    { sku: "P-102", quantity: 1 }
  ]
}
~~~

Java entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

import java.time.Instant;
import java.util.List;

@Document("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_id")
    private String customerId;

    private String status;

    @Field("created_at")
    private Instant createdAt;

    @Field("total_cents")
    private Long totalCents;

    private Long version;
    private List<OrderLine> lines;

    public OrderDocument() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }
    public String getCustomerId() { return customerId; }
    public void setCustomerId(String value) { customerId = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
    public Long getTotalCents() { return totalCents; }
    public void setTotalCents(Long value) { totalCents = value; }
    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }
    public List<OrderLine> getLines() { return lines; }
    public void setLines(List<OrderLine> value) { lines = value; }
}
~~~

And the element type:

~~~java
public class OrderLine {
    private String sku;
    private Integer quantity;

    public OrderLine() {}

    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }
    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer value) { quantity = value; }
}
~~~

Each public class is placed in its own Java file. Spring Data also supports constructor mapping, immutable types, or records in appropriate versions; test real mapping when using them.

### 4.1. Querying by Entity Property Names

~~~java
Query q = Query.query(
        Criteria.where("customerId").is("cust-01"));
List<OrderDocument> orders =
        template.find(q, OrderDocument.class);
~~~

When passing <code>OrderDocument.class</code>, Spring Data maps <code>customerId</code> to BSON <code>customer_id</code> via <code>@Field</code>, and <code>id</code> to <code>_id</code> via <code>@Id</code>.

Conversely, with raw BSON Document, you must use actual field names:

~~~java
List<org.bson.Document> raw =
        template.find(
            Query.query(
                Criteria.where("customer_id").is("cust-01")),
            org.bson.Document.class,
            "orders");
~~~

Do not arbitrarily mix property conventions and BSON fields. This is a common mistake that causes queries to return empty even when data exists.

### 4.2. BSON Types and Time

BSON Date represents an instant to millisecond precision; it does not store timezone names or full nanosecond precision. Spring Data converts <code>java.time</code> according to converters/configuration; run round-trip tests for <code>Instant</code>, <code>Long</code>, <code>Decimal128</code>, null/missing, and enums. Avoid legacy data mixing BSON Date with ISO Strings if range queries need accurate ordering.

## 5. Criteria with Equality, AND, IN, and Range

Equality:

~~~java
Query one = Query.query(
        Criteria.where("id").is("ord-1001"));
OrderDocument order =
        template.findOne(one, OrderDocument.class);
~~~

<code>findOne</code> returns null when no document satisfies the condition; network or authorization errors must be handled via exceptions, not turned into "does not exist".

Simple AND:

~~~java
Criteria c = Criteria.where("customerId").is("cust-01")
        .and("status").is("PAID");
Query q = Query.query(c);
~~~

Or explicit grouping:

~~~java
Criteria group = new Criteria().andOperator(
        Criteria.where("tenantId").is(tenantId),
        Criteria.where("customerId").is(customerId),
        Criteria.where("status").is("PAID")
);
~~~

<code>tenantId</code> must come from a trusted authentication context; never let callers arbitrarily choose tenants to view or edit data.

IN:

~~~java
Criteria statuses = Criteria.where("status")
        .in("PAID", "SHIPPED");
~~~

Range:

~~~java
import java.time.Instant;
import java.util.Date;

Instant start = Instant.parse("2026-11-01T00:00:00Z");
Instant end = Instant.parse("2026-12-01T00:00:00Z");

Criteria inNovember = Criteria.where("createdAt")
        .gte(Date.from(start))
        .lt(Date.from(end));
~~~

The interval <code>[start, end)</code> avoids end-of-day approximations like "23:59:59.999". For entities with Instant, Spring mapping can convert Instant according to the chosen converter; this example uses Date to illustrate BSON Date. Verify round-trip and precision on real MongoDB.

## 6. Criteria Logic: OR/AND, Null, and Missing

Condition "FAILED or PENDING for too long" within the right tenant:

~~~java
Criteria pendingOld = new Criteria().andOperator(
        Criteria.where("status").is("PENDING"),
        Criteria.where("createdAt").lt(
                Date.from(Instant.parse(
                    "2026-11-20T00:00:00Z")))
);

Criteria statusRule = new Criteria().orOperator(
        Criteria.where("status").is("FAILED"),
        pendingOld
);

Query q = Query.query(new Criteria().andOperator(
        Criteria.where("tenantId").is(tenantId),
        statusRule
));
~~~

If the tenant condition is placed only inside the PENDING branch, FAILED orders from other tenants could be returned. Verify logical grouping when translating requirements into Criteria.

Null and missing:

~~~java
Criteria nullOrMissing =
        Criteria.where("cancellationReason").is(null);

Criteria missing =
        Criteria.where("cancellationReason").exists(false);
~~~

In MongoDB, null equality can match both **explicit null and missing fields**. Do not assume it equals Java's <code>Objects.equals</code>. <code>ne</code> also has missing-related semantics; if a field must be present, add extra conditions or schema validation.

## 7. Nested Fields and Arrays with Criteria

Address document:

~~~javascript
{
  _id: "ord-2001",
  shipping: { city: "Ho Chi Minh City", country: "VN" }
}
~~~

Query:

~~~java
Query q = Query.query(
        Criteria.where("shipping.city")
                .is("Ho Chi Minh City"));
~~~

If nested fields are mapped with <code>@Field</code>, use the right property path and integration tests. Do not assume all raw path expressions map identically to typed Criteria.

### 7.1. Arrays Containing a Value

For a product with <code>tags: ["java","nosql"]</code>:

~~~java
Criteria tag = Criteria.where("tags").is("nosql");
~~~

MongoDB matches arrays containing the element "nosql"; an index on the array becomes a multikey index.

### 7.2. `$elemMatch` Protects "Same Element" Requirements

Document:

~~~javascript
{
  _id: "ord-2002",
  lines: [
    { sku: "P-101", quantity: 1 },
    { sku: "P-102", quantity: 8 }
  ]
}
~~~

Suppose you want lines with SKU P-101 **and** quantity at least 5. Querying <code>lines.sku</code> and <code>lines.quantity</code> separately can match across two different elements. Use:

~~~java
Criteria lineRule = Criteria.where("sku").is("P-101")
        .and("quantity").gte(5);

Query q = Query.query(
        Criteria.where("lines").elemMatch(lineRule));

List<OrderDocument> found =
        template.find(q, OrderDocument.class);
~~~

If the query is frequent, evaluate a multikey index on <code>lines.sku</code>/<code>lines.quantity</code>. Do not create compound multikey indexes on independent parallel arrays without checking MongoDB restrictions.

## 8. Projection: Reading Only the Needed Fields

~~~java
Query q = Query.query(
        Criteria.where("customerId").is(customerId));

q.fields()
        .include("id")
        .include("status")
        .include("createdAt")
        .include("totalCents");

List<OrderDocument> cards =
        template.find(q, OrderDocument.class);
~~~

Projection reduces bytes over the network and fields deserialized on the JVM, but **does not reduce server scanning** if an index is missing.

Critically important: an <code>OrderDocument</code> read via projection only contains a few fields; others may be null/default. Never call <code>save()</code> to update a partial entity because it can overwrite unloaded fields. Use DTOs for reading, <code>Update</code> for targeted changes, and enforce field-level read permissions appropriately.

## 9. Sort, Limit, and Skip

~~~java
import org.springframework.data.domain.Sort;

Query q = Query.query(
        Criteria.where("customerId").is(customerId)
                .and("status").is("PAID"))
        .with(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")))
        .limit(20);
~~~

Add <code>id</code> as a secondary sort key because multiple orders can share the same createdAt. Conditions must filter **before picking 20 orders**; fetching 20 orders of any status and filtering PAID in Java can return too few results.

Offset:

~~~java
q.skip(10_000).limit(20);
~~~

Deep pages can still skip past huge numbers of results and are prone to duplicates/skips when data changes. Do not treat skip as a free "jump to row 10001".

### 9.1. Keyset Pagination

With order <code>createdAt DESC, id DESC</code>, the previous page's cursor is <code>lastCreatedAt,lastId</code>. Condition for the next page:

~~~text
createdAt < lastCreatedAt
OR (createdAt = lastCreatedAt AND id < lastId)
~~~

Spring Data:

~~~java
Criteria cursor = new Criteria().orOperator(
        Criteria.where("createdAt")
                .lt(Date.from(lastCreatedAt)),
        new Criteria().andOperator(
                Criteria.where("createdAt")
                        .is(Date.from(lastCreatedAt)),
                Criteria.where("id").lt(lastId)
        )
);

Query next = Query.query(
        new Criteria().andOperator(
                Criteria.where("tenantId").is(tenantId),
                Criteria.where("customerId").is(customerId),
                Criteria.where("status").is("PAID"),
                cursor
        ))
        .with(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")))
        .limit(pageSize);
~~~

The cursor must preserve exact datatypes and precision. Keyset avoids deep offsets but **does not automatically create a consistent snapshot** across multiple reads. Cap pageSize and validate/protect the cursor so it cannot cross tenant boundaries.

## 10. Regex, Collation, and Limiting Dynamic Filters

If users search by display name prefix, avoid passing uncontrolled raw regex:

~~~java
import java.util.regex.Pattern;

String safePrefix = userPrefix; // Length already validated.
String expression =
        "^" + Pattern.quote(safePrefix);

Query q = Query.query(
        Criteria.where("displayName").regex(expression));
~~~

Regex can cause expensive queries, especially unanchored or complex patterns; some patterns cannot use B-tree indexes efficiently. Case-insensitive or diacritic-insensitive search requires normalization/collation and indexes matching the need. Do not assume case-insensitive regex performs like an equality lookup.

If an API supports dynamic filters, allowlist field names/operators and cap inputs; a Query object safe with respect to values does not protect against callers picking sensitive fields or very expensive expressions.

## 11. Update: Changing Specific Fields Instead of the Whole Document

<code>Update</code> describes MongoDB modification operators, letting you change a few fields without loading the entire document into Java.

| Spring Data API | MongoDB Operator | Purpose |
|---|---|---|
| <code>set("status","PAID")</code> | <code>$set</code> | Assign a value |
| <code>inc("attempts",1)</code> | <code>$inc</code> | Increment a numeric field |
| <code>unset("legacyField")</code> | <code>$unset</code> | Remove a field |
| <code>rename("old","new")</code> | <code>$rename</code> | Field name migration |
| <code>setOnInsert("createdAt",...)</code> | <code>$setOnInsert</code> | Set value only when upsert inserts |
| <code>push("events",value)</code> | <code>$push</code> | Append element to array |
| <code>addToSet("tags",value)</code> | <code>$addToSet</code> | Add if no equivalent element exists |
| <code>pull("tags",value)</code> | <code>$pull</code> | Remove matching elements from array |
| <code>currentDate("updatedAt")</code> | <code>$currentDate</code> | Set server timestamp |
| <code>mul("amount",factor)</code> | <code>$mul</code> | Multiply numeric field when appropriate |

Example:

~~~java
Update update = new Update()
        .set("status", "PAID")
        .set("paymentMethod", "BANK_TRANSFER")
        .unset("legacyFlag")
        .currentDate("updatedAt");
~~~

<code>unset</code> differs from <code>set("field", null)</code>: one **deletes the field**, while the other keeps a null field. This affects <code>exists</code>, unique/partial indexes, schema validation, and mapping.

### 11.1. Array Updates

~~~java
Update tagOnce =
        new Update().addToSet("tags", "nosql");

Update appendAudit =
        new Update().push("auditEvents", "VIEWED");

Update removeTag =
        new Update().pull("tags", "obsolete");
~~~

<code>addToSet</code> only checks existing equivalent elements per MongoDB semantics; it does not deduplicate legacy array entries and does not prevent duplicate side effects in external systems.

**Idempotency warning:** <code>$inc</code> is atomic on one document, yet not idempotent. If an increment succeeds and the response is lost, retrying the increment can turn one business event into two counts.

### 11.2. Update Differs from save/Replacement

<code>Update.set(...)</code> modifies only specified fields and leaves others untouched. <code>save()</code> on an existing entity has insert/replace semantics governed by mapping and version rules. If an entity was loaded with a projection, <code>save()</code> can drop unloaded fields. Choose update operators when modifying part of a document.

## 12. updateFirst: Updating One Matching Document

~~~java
import com.mongodb.client.result.UpdateResult;

Query query = Query.query(
        Criteria.where("id").is(orderId)
                .and("status").is("CREATED"));

Update change = new Update()
        .set("status", "CONFIRMED")
        .currentDate("updatedAt");

UpdateResult result = template.updateFirst(
        query, change, OrderDocument.class);
~~~

<code>updateFirst</code> updates **one** document matching the query; when nothing matches, it normally does not insert a new document. Do not confuse it with upsert.

### 12.1. Matched Count Does Not Equal Modified Count

~~~java
long matched = result.getMatchedCount();
long modified = result.getModifiedCount();
~~~

| matched | modified | Interpretation |
|---:|---:|---|
| 0 | 0 | No document satisfied all predicates |
| 1 | 0 | A document matched, though values after update may be unchanged |
| 1 | 1 | One document matched and was modified |

If the filter includes <code>tenantId</code>, ID, status, and version, matched=0 could mean missing ID, wrong tenant, changed status, or version conflict. Never infer a single cause from matched=0.

### 12.2. Do Not Assume the "First" Document Follows Business Order

If a filter matches multiple documents and the requirement is "pick the oldest job and claim it", do not rely on the arbitrary order of <code>updateFirst</code>. Use <code>findAndModify</code> with an explicit filter and sort when you need to select a document in order and return it.

## 13. updateMulti: Bulk Updates by Filter

~~~java
Query expired = Query.query(
        Criteria.where("tenantId").is(tenantId)
                .and("status").is("EXPIRED"));

Update archive = new Update().set("archived", true);

UpdateResult result = template.updateMulti(
        expired, archive, SessionDocument.class);
~~~

<code>updateMulti</code> applies the update to matching documents. It does not automatically create a multi-document transaction with full isolation simply because all changes reside in one template command.

### 13.1. Risks of Overly Broad Filters

If tenant scoping is missing, the update can alter other users' data. For bulk updates, always:

1. Verify filters on tenant/ID/range.
2. Perform a dry-run or preflight count in appropriate environments.
3. Bound resources, duration, and blast radius.
4. Record matched/modified counts and trace operations.
5. Prepare a business recovery/rollback plan for critical migrations.

<code>updateMulti</code> with <code>set("archived",true)</code> can converge to the same end state when repeated under proper conditions; <code>inc("retryCount",1)</code> does not. Every retry strategy must be evaluated by its business effect, not just whether the driver returned a timeout.

## 14. upsert: Modify if Present, Create if Absent

~~~java
import java.time.Instant;
import java.util.Date;

Query q = Query.query(
        Criteria.where("tenantId").is("tenant-a")
                .and("externalId").is("ext-1001"));

Update change = new Update()
        .set("displayName", "Sample product")
        .set("status", "ACTIVE")
        .setOnInsert("createdAt", Date.from(Instant.now()))
        .currentDate("updatedAt");

UpdateResult result = template.upsert(
        q, change, ProductDocument.class);
~~~

If the query matches, the specified fields are updated. If nothing matches, MongoDB inserts a new document per upsert semantics.

### 14.1. setOnInsert and set

- <code>set</code> can modify fields on both existing and newly inserted documents.
- <code>setOnInsert</code> applies only when the upsert **inserts**.
- Do not use two conflicting operators on the same field path.
- Queries with ranges, ORs, or regex do not copy every predicate as fields onto the newly created document.

### 14.2. Concurrent Upserts Need a Unique Index

If two requests run concurrently with the same business key <code>(tenantId,externalId)</code>, using upsert alone is not proof that duplicate documents will never appear. Design an appropriate unique index on the business key and handle duplicate key/conflict exceptions. For sharded collections, also verify unique index restrictions tied to the shard key.

Reading the result:

~~~java
boolean inserted = result.getUpsertedId() != null;
long matched = result.getMatchedCount();
~~~

If a timeout/duplicate occurs during a race, do not assume the insert failed or completed with your intended payload. Reconcile using operation IDs and business keys; verify payload before returning success on retry.

## 15. findAndModify: Select One Document, Update, and Return It

Multiple workers want to claim the oldest <code>PENDING</code> job. Doing an unconditional <code>findOne</code> then <code>updateFirst</code> lets two workers read and process the same job.

<code>findAndModify</code> performs selection and modification in a single document-scoped atomic operation.

~~~java
import org.springframework.data.mongodb.core.FindAndModifyOptions;
import org.springframework.data.domain.Sort;

Query oldest = Query.query(
        Criteria.where("state").is("PENDING"))
        .with(Sort.by(
                Sort.Order.asc("createdAt"),
                Sort.Order.asc("id")));

Update claim = new Update()
        .set("state", "PROCESSING")
        .set("workerId", workerId)
        .currentDate("claimedAt");

FindAndModifyOptions options =
        new FindAndModifyOptions().returnNew(true);

JobDocument claimed = template.findAndModify(
        oldest, claim, options, JobDocument.class);
~~~

If nothing matches, the result can be null. With <code>returnNew(true)</code>, the method returns the post-update document. Sorting should include a stable tie-breaker and a matching filter/sort index to avoid large scans.

### 15.1. Distinguishing the APIs

| API | Result | Goal |
|---|---|---|
| <code>updateFirst</code> | UpdateResult | Modify one document |
| <code>updateMulti</code> | UpdateResult | Modify multiple documents |
| <code>upsert</code> | UpdateResult | Modify or create |
| <code>findAndModify</code> | Old/new Document per options | Select, modify, and return document |

### 15.2. Claiming Jobs Still Needs a Lease

If a worker dies after flipping a job to PROCESSING, the job can stay stuck. Design <code>leaseUntil</code>, owner/attempt IDs, and reclaim rules. <code>findAndModify</code> does not by itself guarantee the job's side effects execute exactly once.

## 16. Preventing Lost Updates with Expected State and Version

Two requests both read <code>version=7</code>; one wants to confirm, the other to cancel. If the update filters only by ID, the later request can overwrite the earlier one.

Put the version in the **write filter**, not just a Java check:

~~~java
import java.util.ConcurrentModificationException;

Query q = Query.query(
        Criteria.where("id").is(orderId)
                .and("tenantId").is(tenantId)
                .and("status").is("CREATED")
                .and("version").is(expectedVersion));

Update change = new Update()
        .set("status", "CONFIRMED")
        .inc("version", 1L)
        .currentDate("updatedAt");

UpdateResult result = template.updateFirst(
        q, change, OrderDocument.class);

if (result.getMatchedCount() == 0) {
    throw new ConcurrentModificationException(
            "Order missing, invalid state or stale version");
}
~~~

Because evaluating the predicate and updating **one document** is atomic per MongoDB semantics, two writers cannot both succeed using the same stale version if every writer properly increments version and targets the same document.

### 16.1. Spring Data MongoDB's `@Version`

Spring Data provides optimistic locking via <code>@Version</code>, particularly when calling <code>save</code> on an entity with its read version:

~~~java
import org.springframework.data.annotation.Version;

@Version
private Long version;
~~~

On mismatch, supported framework paths can throw <code>OptimisticLockingFailureException</code> or a subtype. Check write concern and behavior for the Spring Data version in use.

**Do not arbitrarily mix** framework-managed <code>@Version</code> with manual <code>Update.inc("version",1)</code> on the same entity. Pick one consistent versioning strategy, test with real MongoDB, and document which operations auto-increment version.

### 16.2. Version Guards Differ from Idempotency

Versions prevent two **different commands** from writing over the same stale snapshot. Idempotency keys prevent a **single command retried after a timeout** from creating a second effect. For charging money, incrementing counters, or publishing events, distinguish both mechanisms and apply them where appropriate.

If matched=0, never return "order exists in another tenant", which leaks authorization info; map results according to security contracts.

## 17. Updating Array Elements with arrayFilters

Suppose you want to increment the quantity of the line with <code>sku=P-101</code> without replacing the entire array. You can use positional updates and <code>arrayFilters</code> alongside a version guard:

~~~java
Query q = Query.query(
        Criteria.where("id").is(orderId)
                .and("version").is(7L)
                .and("lines.sku").is("P-101"));

Update update = new Update()
        .inc("lines.$[line].quantity", 1)
        .inc("version", 1L)
        .filterArray("line.sku", "P-101");

UpdateResult result = template.updateFirst(
        q, update, OrderDocument.class);
~~~

<code>Update.filterArray</code> expresses MongoDB array filters in supported Spring Data versions. Note that field names in array filter expressions may be **raw BSON paths** and are not automatically mapped like entity Criteria; test against actual <code>@Field</code> mappings.

If an order contains multiple lines with the same SKU, the expression can modify **multiple elements**, not just one. If only one specific line should change, assign line IDs or enforce schema uniqueness.

### 17.1. Why Not Read the List and Save the Whole Entity?

~~~text
T0: A and B read order with lines=[P101,P102]
T1: A adds P103 and saves
T2: B increments quantity of P101 on stale snapshot and saves
Result can lose P103 because B overwrites the entire document.
~~~

Use field-specific update operators, version guards, or appropriate transactions; avoid lost updates when unrelated operations run concurrently.

## 18. find/count and When to Use Aggregation

~~~java
Query paid = Query.query(
        Criteria.where("customerId").is(customerId)
                .and("status").is("PAID"));

OrderDocument first =
        template.findOne(paid, OrderDocument.class);

List<OrderDocument> list =
        template.find(paid, OrderDocument.class);

long count = template.count(
        paid, OrderDocument.class);
~~~

If you only need a count, do not load a List and count in Java. <code>count</code> still incurs cost proportional to filters/indexes; it is not automatically O(1).

When an API only needs to know whether a next page exists, you can fetch <code>pageSize+1</code> records to determine <code>hasNext</code>; building a Page with a total count may require a separate count query. Independent find and count commands do not automatically share a snapshot when data mutates.

When you need grouping, summing, unwinding, lookup, faceting, or complex transformations, evaluate **Spring Data Aggregation**:

~~~java
import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.aggregation.AggregationResults;
import org.bson.Document;

Aggregation pipeline = Aggregation.newAggregation(
        Aggregation.match(
                Criteria.where("status").is("PAID")),
        Aggregation.group("customerId")
                .count().as("paidOrderCount")
);

AggregationResults<Document> summary = template.aggregate(
        pipeline, OrderDocument.class, Document.class);
~~~

Use typed inputs so mapping metadata applies along the execution path. Basic queries cannot replace all aggregation computations, yet an aggregation returning few rows can still scan many documents; always measure actual cost.

## 19. Indexes, Query Plans, and Transfer Costs

A Spring Data query:

~~~java
Query q = Query.query(
        Criteria.where("customerId").is(customerId)
                .and("status").is("PAID"))
        .with(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")))
        .limit(20);
~~~

With the entity mapping from section 4, a candidate MongoDB index:

~~~javascript
db.orders.createIndex({
  customer_id: 1,
  status: 1,
  created_at: -1,
  _id: -1
});
~~~

In mongosh, use the actual **BSON field names**, not Java property names when <code>@Field</code> is present. Compound indexes ordered by equality then sort are a standard design pattern, yet must be verified against query plans and real data.

~~~javascript
db.orders.find({
  customer_id: "cust-01",
  status: "PAID"
}).sort({
  created_at: -1,
  _id: -1
}).limit(20).explain("executionStats");
~~~

| Metric | What to Inspect |
|---|---|
| <code>IXSCAN</code>, <code>COLLSCAN</code> | Index scan vs. full collection scan |
| <code>totalKeysExamined</code> | Are too many index keys being scanned? |
| <code>totalDocsExamined</code> | Are many documents being fetched/examined? |
| <code>nReturned</code> | How many records were returned |
| <code>SORT</code> | Is there an expensive blocking sort? |
| <code>executionTimeMillis</code> | Server cost under test conditions |

<code>Criteria</code> reduces returned documents by filtering server-side, but **does not guarantee** an index lookup. A query returning 20 results while scanning 500,000 documents can still be very costly.

Projection reduces payload/deserialization; if the index lacks all returned fields (e.g., <code>total_cents</code>), the engine may still perform a FETCH on documents. Do not add every field to indexes without measuring write amplification, memory, and workload.

## 20. Transactions and Atomicity Boundaries of MongoTemplate

If an application must update an Order **and** insert an outbox event across two MongoDB documents, multi-document transactions can be used when the MongoDB deployment supports them and Spring Data has a transaction manager configured.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
class MongoTxConfig {
    @Bean
    MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory factory) {
        return new MongoTransactionManager(factory);
    }
}
~~~

With proper setup, MongoDB operations actually enlisted in the Spring transaction can commit/abort together per MongoDB guarantees and transaction settings.

**Do not assume:** a service method annotated with <code>@Transactional</code> calling MongoDB, Redis, Cassandra, and Neo4j will roll everything back. MongoTransactionManager does not govern commits of other drivers.

For side effects outside MongoDB, use transactional outbox/saga/idempotent consumers for recoverable synchronization. Never place payment charges or email sends inside a transaction callback that may rerun under retries unless idempotency is guaranteed.

Timeouts after writes can produce an **unknown outcome**; the command committed, yet the response was lost. Never blindly retry <code>$inc</code> or payment operations without an operation ID.

## 21. Security, Validation, and Error Classification

### 21.1. Query Injection and Operator Injection

~~~java
// Correct: code controls fields/operators, input is only the value.
Query q = Query.query(
        Criteria.where("customerId").is(customerIdFromAuth));
~~~

Never concatenate raw JSON queries from user input or let users select fields/operators without an allowlist. Users could probe sensitive fields, filter across tenants, or construct costly regex/queries.

### 21.2. Resource Limits

- Cap pageSize, string lengths, and IN-list sizes.
- Configure timeouts, request deadlines, and connection pools.
- Keep filtering/projection/limiting server-side.
- Avoid mass updates missing tenant or range bounds.
- Never log secrets, tokens, or raw queries holding personal data.
- Use schema validation/migrations when BSON types diverge.

### 21.3. Distinct Failure Modes

| Symptom | Appropriate Conclusion |
|---|---|
| <code>findOne</code> returns null | No match after operation succeeded |
| <code>matchedCount=0</code> | Did not match full predicate; exact reason not yet isolated |
| <code>modifiedCount=0</code> | Matched, though data may not have changed |
| Duplicate key | Unique constraint violated or concurrent upsert race |
| Optimistic lock error | Version mismatch on supported API |
| Authorization error | Missing privileges to run MongoDB command |
| Timeout | Outcome may be unknown, especially for writes |
| Codec/conversion error | Property mapping or BSON type mismatch |
| Pool/server selection timeout | No connection/server available before deadline |

Never catch every exception and return "document does not exist". Retries require backoff/deadlines, separation of transient vs. permanent errors, and idempotency protection.

## 22. Integration Tests: Verifying Queries and Updates on Real MongoDB

Mocking <code>MongoTemplate</code> only proves which Java methods were invoked; it cannot verify:

- Whether <code>@Field("customer_id")</code> maps to BSON properly.
- Whether null/missing and OR conditions have the intended semantics.
- Whether <code>elemMatch</code> avoids cross-element false matches in arrays.
- How UpdateResult, unique indexes, array filters, upserts, and findAndModify execute.
- Whether concurrent writers are blocked by version guards.
- Which index is selected and how many documents are actually scanned.

Use an isolated MongoDB test instance (such as Testcontainers) and appropriate Spring Data test configuration.

### 22.1. JUnit 5 Example with `@DataMongoTest`

With Spring Boot 3.x, compatible Testcontainers version, and Docker runtime:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.mongo.DataMongoTest;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@DataMongoTest
class OrderQueryIntegrationTest {

    @Container
    static final MongoDBContainer MONGO =
            new MongoDBContainer("mongo:7.0");

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.data.mongodb.uri",
                MONGO::getReplicaSetUrl);
    }

    @Autowired
    MongoTemplate template;

    @BeforeEach
    void reset() {
        // ONLY run against an isolated test MongoDB container.
        template.dropCollection(OrderDocument.class);
    }

    @Test
    void conditionalUpdateRejectsStaleVersion() {
        OrderDocument order = new OrderDocument();
        order.setId("ord-test-1");
        order.setTenantId("tenant-test");
        order.setCustomerId("cust-test");
        order.setStatus("CREATED");
        order.setVersion(7L);
        template.insert(order);

        Query q = Query.query(
                Criteria.where("id").is("ord-test-1")
                        .and("tenantId").is("tenant-test")
                        .and("status").is("CREATED")
                        .and("version").is(7L));

        Update change = new Update()
                .set("status", "CONFIRMED")
                .inc("version", 1L);

        var first = template.updateFirst(
                q, change, OrderDocument.class);

        var repeated = template.updateFirst(
                q, change, OrderDocument.class);

        assertEquals(1L, first.getMatchedCount());
        assertEquals(0L, repeated.getMatchedCount());

        OrderDocument actual = template.findById(
                "ord-test-1", OrderDocument.class);

        assertNotNull(actual);
        assertEquals("CONFIRMED", actual.getStatus());
        assertEquals(8L, actual.getVersion());
    }
}
~~~

The test uses **manually managed** versions. If attaching <code>@Version</code> to an entity, check the semantics of versioned update operations rather than assuming manual examples apply unchanged.

Image tags, Testcontainers dependencies, and drivers must fit CI requirements; illustrative code does not claim this MongoDB version is the latest. Tests containing <code>dropCollection</code> must only target isolated databases, never production URIs.

### 22.2. Testing Deliberately Ambiguous Array Data

~~~text
Order A:
  lines = [
    {sku: "P-101", quantity: 1},
    {sku: "P-102", quantity: 8}
  ]
  Expected: NO match when searching P-101 quantity >= 5.

Order B:
  lines = [
    {sku: "P-101", quantity: 7}
  ]
  Expected: MATCH.
~~~

Querying with two independent dot-paths can falsely match A. Using <code>elemMatch</code> ensures A does not match and B matches.

### 22.3. Testing Concurrent Updates

1. Insert an order with <code>CREATED, version=7</code>.
2. Two workers concurrently request updates based on version 7.
3. One worker confirms, the other cancels.
4. Verify only one operation can win under the status/version filter.
5. Read final data, verifying version incremented exactly once.
6. Also test post-write timeout: the application must reconcile rather than treating exceptions as rollbacks.

### 22.4. Testing Upsert, findAndModify, and Tenant Scope

- Have two threads upsert the same business key backed by a unique index; verify no duplicate documents exist.
- Claim a PENDING job from two workers simultaneously; verify only one worker claims the job under that state/lease.
- Omit tenant scope in a negative test to demonstrate the risk, then verify production code blocks that path.
- Create documents with missing fields and explicit nulls to verify predicates.
- Create two orders with identical createdAt to test sort tie-breakers.

### 22.5. Inspecting Freshness and Query Plans

Using filters/sorts/limits matching the Java commands, run <code>explain("executionStats")</code> with MongoDB tools. Track keys/docs examined, nReturned, blocking sorts, server duration, JVM bytes/objects, and p95 latency under increasing concurrency.

Never use a passing test on a handful of documents as proof of production performance. Test data must reflect tenant ratios, statuses, array sizes, and write frequencies.

## 23. Common Mistakes and How to Spot Them

| Mistake | Consequence | Fix |
|---|---|---|
| Querying Java properties against raw Document without BSON mapping | Empty or wrong results | Choose typed queries or consistent BSON names |
| Using <code>is(null)</code> expecting explicit null only | Also matches missing fields | Explicitly separate null/missing and test |
| Tenant filter applied to only one OR branch | Can read another tenant's data | AND tenant with the entire OR expression |
| Fetching 20 records then filtering in Java | Returns fewer valid results than requested | Filter server-side before sort/limit |
| Sorting by timestamp only | Unstable page ordering | Add ID tie-breaker |
| Deep skip | High scan cost, duplicates/skips when data mutates | Keyset pagination where appropriate |
| Calling <code>save()</code> on partial entity | Can drop unloaded fields | Use DTOs and Update operators |
| Using updateMulti instead of updateFirst | Alters unintended documents | Specify scope/cardinality clearly |
| Upserting without a unique index on business key | Race creates duplicate business documents | Unique index and idempotency |
| Treating modified=0 as not found | Ignores matched=1/no-op | Inspect both counters |
| Retrying inc without deduplication | Counter increments twice | Operation ID, CAS, outbox |
| Mixing manual version and @Version | Unpredictable mapping/concurrency | One unified versioning strategy |
| Claiming jobs with findAndModify without lease | Stuck job if worker crashes | Lease/owner/attempt ID |
| Array filter on non-unique SKU | May modify multiple elements | Line ID or constraint |
| Raw user regex | Expensive queries or wrong matches | Validate, quote, rate-limit, index/search |
| Using @Transactional expecting cross-store atomicity | MongoDB rollback does not undo Redis/Cassandra/Neo4j | Outbox/saga and consistency contracts |
| Only mocking MongoTemplate | Misses mapping/index/array semantics | Integration tests with real MongoDB |

### 23.1. A Minimal Metric Set

- Fixed operation names; never put orderId in metric labels.
- Query and update p50/p95/p99 latency.
- Matched/modified/upserted counts by operation type.
- Retry attempts, timeouts, duplicate keys, and optimistic conflicts.
- Returned rows/documents and transferred bytes where measurable.
- MongoDB keys/docs examined and indexes used.
- Connection pool wait, server selection, JVM throughput/CPU/GC.

Avoid logging raw URIs containing passwords, tokens, payment details, or PII. Maintain runbooks for mapping errors, query scans, write timeouts, and index migrations.

## 24. Practical Exercise: Building OrderRepository with Query–Criteria–Update

**Context:** A Java Order Service has orders and jobs collections in MongoDB. Learners implement queries and updates with Spring Data without using Java Streams to filter entire collections.

### Part A — Building Queries

~~~java
interface OrderQueryPort {
    List<OrderDocument> recentPaid(
            String tenantId,
            String customerId,
            Instant fromInclusive,
            int pageSize);

    Optional<OrderDocument> findOne(
            String tenantId,
            String orderId);

    List<OrderDocument> findWithLine(
            String tenantId,
            String sku,
            int minQuantity);
}
~~~

Requirements:

1. Every query enforces tenant scope from the auth context.
2. <code>recentPaid</code> filters customerId, status, createdAt; sorts by createdAt DESC, ID DESC; enforces an upper limit.
3. Use an appropriate summary projection; never re-save partial entities.
4. <code>findWithLine</code> uses <code>elemMatch</code>.
5. Write a properly parenthesized OR query, testing missing/null and ranges.
6. Propose indexes, inspect explain, and measure read costs.

### Part B — Updates

~~~java
interface OrderUpdatePort {
    boolean confirmIfExpected(
            String tenantId,
            String orderId,
            long expectedVersion);

    long archiveExpired(
            String tenantId, Instant cutoff);

    boolean upsertProductProjection(
            String tenantId, String externalId);

    Optional<JobDocument> claimPendingJob(
            String workerId, Instant now);
}
~~~

Choose the right API:

- <code>confirmIfExpected</code>: <code>updateFirst</code> with ID, tenant, status, and version.
- <code>archiveExpired</code>: <code>updateMulti</code> clearly bounded by tenant and time.
- <code>upsertProductProjection</code>: <code>upsert</code> with <code>setOnInsert</code> and unique business key.
- <code>claimPendingJob</code>: <code>findAndModify</code> with sort and lease.

### Part C — Deliberately Induced Failures

1. Two concurrent requests confirming version 7.
2. Client alters tenantId in the request.
3. Order has SKU on line 1 and high quantity on line 2.
4. Two concurrent upserts on the same key across two threads.
5. Counter increment times out after server may have applied it.
6. Worker claims a job and immediately crashes.
7. Deep pages using skip vs. keyset.
8. Unindexed query and projection returning large payloads.

### Part D — Reporting

| Criterion | Evidence |
|---|---|
| Mapping | @Document, @Field, sample BSON document, round-trip test |
| Query | Equality/range/AND/OR, nested, elemMatch, null/missing |
| Page/sort | Stable secondary key, bounded pageSize, accurate cursor |
| Update | Right choice of updateFirst/updateMulti/upsert/findAndModify |
| Concurrency | Version guard, two-writer test |
| Idempotency | Retry/timeout with operation ID |
| Security | Tenant scope, allowlists, no leaked secrets |
| Performance | Indexes, explain, docs/keys examined, p95 |
| Integration | Real MongoDB tests, never touching production |
| Boundaries | Does not promise shared transactions with the other three NoSQL stores |

**Passing criteria:** the repository sends accurate filters to MongoDB, updates only intended fields, distinguishes matched/modified and upsert/claim behavior, protects concurrency, handles retries safely, and provides test/measurement evidence.

## 25. Self-Assessment Questions

1. How do Criteria, Query, and Update differ in responsibility?
2. When is a Query actually executed?
3. With @Field("customer_id"), how does Criteria.where("customerId") map in a typed entity query?
4. How do raw Document and mapped OrderDocument differ when choosing field names?
5. Does is(null) distinguish explicit null from missing?
6. How do you write tenant AND (FAILED OR old PENDING) correctly?
7. Why is elemMatch needed when two conditions must match the same array element?
8. What costs does projection reduce, and what does it not reduce if an index is missing?
9. Why must you not save a partially loaded entity?
10. Why does sorting by createdAt need ID as a secondary key?
11. What is the keyset pagination condition for createdAt DESC and id DESC?
12. How do updateFirst and updateMulti differ in scope?
13. Does modifiedCount=0 mean the document does not exist?
14. When does upsert use setOnInsert?
15. Why do concurrent upserts still require a unique index?
16. When is findAndModify better than a find + update pair?
17. Why does job claiming need leases and idempotency?
18. How does a version guard prevent lost updates?
19. Can @Version and manual inc(version) be mixed arbitrarily?
20. Is atomic $inc idempotent under retries after a timeout?
21. How does unset differ from set(null)?
22. Can an array filter by SKU modify multiple elements?
23. Does MongoTransactionManager roll back Redis and Neo4j?
24. When should you switch from Query to Aggregation?
25. Which semantics cannot be verified by mocking MongoTemplate?
26. What does nReturned=20 with docsExamined=500000 indicate?
27. Why does a write timeout not prove a rollback?
28. What performance/security risks come from user-supplied regex?
29. Why is omitting tenantId from an update filter more dangerous than a typical search bug?
30. Which metrics should be monitored to detect degrading queries or updates?

**Conclusion:** <code>Criteria</code> expresses conditions; <code>Query</code> combines filters, sorting, projection, and pagination; <code>Update</code> controls document mutations. <code>updateFirst</code>, <code>updateMulti</code>, <code>upsert</code>, and <code>findAndModify</code> have **distinct semantics** and must be chosen according to business requirements. A reliable MongoDB repository must map field names/types accurately, enforce tenant filters, use reasonable sorts/limits, perform conditional/versioned updates, have measurable indexes, support idempotent retries, and run integration tests against real MongoDB. These mechanisms do not automatically create cross-store transactions with Redis, Cassandra, or Neo4j.
