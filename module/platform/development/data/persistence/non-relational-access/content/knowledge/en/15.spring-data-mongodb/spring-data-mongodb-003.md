# MongoTemplate for Operations Requiring Fine-Grained Control

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications must access multiple NoSQL models: document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j). In the **Spring Data MongoDB** chapter, the question is not just "how do I create a repository to save a document?", but also: **when read/write requirements go beyond CRUD by ID, how do we precisely control filters, projections, sorts, updates, race conditions, and transaction boundaries?**

Spring Data MongoDB offers two common approaches:

- **`MongoRepository`** with built-in methods, query methods, and `@Query`, convenient for stable operations easily expressed via method names or annotations.
- **`MongoTemplate`**, a lower-level imperative API than repositories, allowing explicit construction of **`Query`, `Criteria`, `Update`, `Aggregation`**, collection selection, conditional reads/writes, and access to various MongoDB-specific operations.

`MongoTemplate` **is not a different database** and does not automatically make queries faster: both approaches ultimately go through the MongoDB Java Driver and MongoDB Server. The template is useful when you need **control over command shapes** and returned results that derived queries or `save()` cannot clearly express.

This lesson builds a running `Order` example, progressing from queries/projections to optimistic concurrency, array updates, upserts, bulk writes, aggregations, and transactions. Each Java snippet states its assumptions and preconditions so **not found**, **conflict**, and **infrastructure error** are never accidentally collapsed into the same outcome.

## 1. When to Choose MongoTemplate Over MongoRepository?

Suppose an application exposes the API:

~~~text
GET   /orders/{id}
GET   /customers/{customerId}/orders?status=NEW&before=...&limit=20
PATCH /orders/{id}/status
POST  /orders/{id}/items/{sku}/increase
POST  /orders/rebuild-projections
~~~

`findById(id)` or `save(order)` may fit simple operations, but other cases require explicit choices:

| Need | Repository Is Convenient When | MongoTemplate Is Useful When |
| --- | --- | --- |
| Read by key | `findById` or a query method is clear enough | Must combine tenant, conditions, projection, collation, hint |
| Filter/sort/paginate | Query method or `Pageable` suffices at acceptable cost | Dynamic filters, stable sort, keyset cursor, fetching only needed fields |
| Edit a few fields | `@Query`/`@Update` is clear and stable | Want `$set`/`$inc`/`arrayFilters` in **one atomic update** |
| Conditional updates | Repository conventions and `@Version` fit | Filter includes version/status/tenant; need `matchedCount` |
| Upsert/idempotent create | Save/insert suffices per identity contract | Need to distinguish insert vs. update, `$setOnInsert`, unique keys |
| Aggregation | Short aggregation method or `@Aggregation` | Dynamic pipelines, multiple stages, custom result mapping |
| Bulk/migration | Small data, independent operations | Want to batch multiple `UpdateOneModel`/`InsertOneModel` equivalents |
| Driver-specific operations | Repository API suffices | Need access to `MongoCollection` via callback within clear bounds |

**You do not have to pick only one for the entire project.** An `OrderRepository` can keep common CRUD while `OrderCustomRepository` uses `MongoTemplate` for controlled access paths. The key issue is **responsibility**: do not allow the same use case to be updated via two different write paths without sharing the same invariants.

### 1.1. What Does MongoTemplate Do Underneath?

~~~mermaid
flowchart TD
    A["REST / Application Service"] --> B["Domain rule, authorization"]
    B --> C["Custom Mongo adapter"]
    C --> D["MongoTemplate: Query / Update / Aggregation"]
    D --> E["MappingMongoConverter"]
    E --> F["MongoDB Java Driver"]
    F --> G["MongoDB server / replica set / sharded cluster"]
~~~

`MappingMongoConverter` maps between Java objects and BSON documents, handling `@Id`, `@Field`, temporal types, nested objects, and custom converters. **How `Criteria` is written in Java does not replace designing indexes, write concern, read concern, or topology.** To understand performance and consistency, you must still inspect execution results on the server.

### 1.2. Imperative and Reactive Are Two Different Models

This lesson uses **`MongoTemplate`** (imperative, blocking API). If the application uses a reactive stack, Spring Data provides **`ReactiveMongoTemplate`** and `Mono`/`Flux` results with different scheduling, cancellation, and transaction rules. Do not wrap a blocking `MongoTemplate` call inside a reactive handler and expect it to become non-blocking automatically.

## 2. Mapping Setup, Beans, and Java Configuration

In Spring Boot, the Spring Data MongoDB starter matching **the selected Boot version** typically auto-configures `MongoClient`, `MongoDatabaseFactory`, converters, and `MongoTemplate`. Without Spring Boot, the corresponding beans can be wired manually per Spring Data MongoDB documentation.

In a Boot environment using `spring.data.mongodb.uri`, an illustrative example:

~~~yaml
# Example for a Spring Boot line supporting these properties.
spring:
  data:
    mongodb:
      uri: "${MONGODB_URI}"
      database: "orders_db"
~~~

This is a **configuration sample**, not a file to create in the workspace. Property names may vary across Spring Boot releases; verify against the exact version/BOM in use. Do not embed real usernames/passwords in lessons or source control, and do not assume a URI alone configures connection pools, timeouts, or TLS for production requirements.

### 2.1. Defining a Document to Illustrate Mapping

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import java.time.Instant;
import java.util.List;

@Document(collection = "orders")
public class OrderDocument {
    @Id
    private String id;          // Mapped to MongoDB _id.

    @Field("tenantId")
    private String tenantId;

    private String customerId;
    private String status;
    private long version;       // Manual CAS in this example.
    private Instant createdAt;
    private Instant updatedAt;
    private List<OrderItem> items;

    public OrderDocument() {}
    // Full getters/setters/constructors omitted for brevity.
}

public class OrderItem {
    private String sku;
    private int quantity;
    public OrderItem() {}
    // Corresponding getters/setters.
}
~~~

In real project code, classes are typically split into separate Java files with appropriate modifiers/accessors and mapping unit tests. This example focuses on Spring Data annotations. If using `record` or immutable aggregates, follow the constructor mapping mechanism supported by Spring Data.

**Versioning choice:** in the CAS examples below, `version` is simply a regular `long` field incremented manually by updates. Spring Data also supports `@Version` to manage **optimistic locking** for entity operations like `save`. Do not arbitrarily mix automatic `@Version` mechanics with separate `$inc("version", 1)` logic without verifying the semantics of the update API in use and writing concurrency tests.

### 2.2. Inject Template in the Adapter, Keep Queries Out of Controllers

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class MongoOrderAdapter {
    private final MongoTemplate template;

    public MongoOrderAdapter(MongoTemplate template) {
        this.template = template;
    }

    // DB access methods are presented in the following sections.
}
~~~

Services should perform **authorization, validation, and business rules**, while the adapter is responsible for translating valid inputs into `Query`/`Update`, mapping MongoDB results, and handling infrastructure errors. Do not pass client-supplied collection names, property paths, or `Criteria` directly to the adapter.

## 3. Reading Exactly One Document with Criteria and Query

Build a query from conditions:

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = Query.query(
    Criteria.where("_id").is("order-91")
            .and("tenantId").is("shop-a")
);

OrderDocument order = template.findOne(
    query, OrderDocument.class
);
~~~

When `findOne` finds no matching record, the result is **`null`**. A connection/timeout/auth/codec error **is not** a valid "record not found" outcome and must be propagated via an exception.

Here `_id` is the document's BSON ID, assumed stored as a String; if the application stores ObjectId/Binary UUID, the input type must match. Do not assume a String shaped like a UUID/ObjectId will always be handled by converters the way the application expects; run round-trip tests.

### 3.1. Using Optional at the Adapter Boundary

~~~java
import java.util.Optional;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;

Optional<OrderDocument> findOrder(
        MongoTemplate template, String tenantId, String orderId) {
    Query query = Query.query(Criteria.where("_id").is(orderId)
        .and("tenantId").is(tenantId));

    return Optional.ofNullable(
        template.findOne(query, OrderDocument.class)
    );
}
~~~

`Optional.empty()` here **only represents a completed query with no matching document**. Never write:

~~~java
try {
    return Optional.ofNullable(template.findOne(query, OrderDocument.class));
} catch (Exception ignored) {
    return Optional.empty(); // WRONG: timeout gets turned into NotFound.
}
~~~

In multi-tenant applications, `tenantId` must come from a **trusted authentication/authorization context** or be verified, never blindly trusting a user-supplied parameter.

### 3.2. Optional Filters: Building Controlled Queries

Suppose the API supports optional status and createdFrom:

~~~java
import java.time.Instant;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query recentOrdersQuery(
        String tenantId, String customerId,
        String optionalStatus, Instant optionalCreatedFrom) {

    Criteria criteria = Criteria.where("tenantId").is(tenantId)
        .and("customerId").is(customerId);

    if (optionalStatus != null) {
        criteria.and("status").is(optionalStatus);
    }
    if (optionalCreatedFrom != null) {
        criteria.and("createdAt").gte(optionalCreatedFrom);
    }
    return Query.query(criteria);
}
~~~

Before calling, **allowlist** status/enum values, validate dates, and bound ranges. If a query builder allows attaching arbitrary fields/operators from a request, users can trigger expensive or unauthorized queries.

Do not fetch all documents via `template.find(new Query(), OrderDocument.class)` and then filter in Java with `stream().filter(...)`. Doing so shifts filtering work to the application, wastes network/memory, and bypasses MongoDB indexes.

## 4. Projection: Fetching Only Needed Fields

MongoDB documents often contain many fields; an order list only needs ID, status, and timestamp. `MongoTemplate` lets you select returned fields:

~~~java
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;

Query q = Query.query(Criteria.where("tenantId").is("shop-a"));
q.fields()
    .include("_id")
    .include("status")
    .include("createdAt");

var documents = template.find(q, org.bson.Document.class, "orders");
~~~

In this example, the result is BSON `Document` instances, suitable when you do not want to map a partially populated entity. Note that `_id` is normally included by default in projections unless explicitly excluded.

### 4.1. Projection Does Not Mean the Source Data Lacks Those Fields

When a query projection omits `customerId`, Java must not infer that the source document has no customer. If a partial document is mapped to `OrderDocument`, unreturned properties may become `null`/defaults; if `save(partialOrder)` is later called, there is a risk of **overwriting/losing unloaded data**, depending on mapping and API.

It is better to separate read types:

~~~java
record OrderSummary(
    String id,
    String status,
    Instant createdAt
) {}
~~~

You can use a mapped projection DTO or `Document` and convert explicitly after verifying field mapping. Never pass a "list" DTO back into the full aggregate `save` path.

### 4.2. Good Projections Must Align with Indexes and Queries

Projection reduces bytes transferred over the network; however, a **covered query** also depends on whether the index contains all filter/sort/projection fields and whether the server can use it. Do not add every field to an index just to avoid document reads if index maintenance costs outweigh the benefit.

When using `@Field("db_name")`, Spring Data mapping can translate Java property paths to actual BSON fields. When using raw `Document` or driver callbacks, **automatic mapping behavior may differ**. When debugging, inspect the final BSON query and actual indexes in MongoDB.

## 5. Sorting and Pagination: Small Pages Do Not Mean Cheap Queries

To get a customer's 20 newest orders:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query q = Query.query(
    Criteria.where("tenantId").is("shop-a")
            .and("customerId").is("customer-12")
);
q.with(Sort.by(Sort.Direction.DESC, "createdAt", "_id"));
q.limit(20);

var ordersPage = template.find(q, OrderDocument.class);
~~~

The ordering **`createdAt DESC, _id DESC`** uses `_id` as a tie-breaker when multiple orders share the same creation timestamp. Sorting only by timestamp provides no deterministic order guarantee for documents with identical timestamps.

Candidate MongoDB index:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  _id: -1
});
~~~

**Field order in a compound index matters.** With equality prefixes for tenant/customer and sort on createdAt/ID, an appropriate index can reduce scanning and eliminate a separate sort stage; still verify with `explain` and measure on real data.

### 5.1. Offset Pagination and Limits of `skip`

~~~java
q.skip(100_000L);
q.limit(20);
~~~

Deep `skip` values can force the server to walk through a large number of index entries before returning 20 results. In data experiencing continuous inserts/deletes, offset-based pages also risk position shifting between requests.

For large lists, **keyset pagination** retains a cursor from the last record of the previous page:

~~~text
sort = (createdAt DESC, _id DESC)
cursor = (lastCreatedAt, lastId)

Next page only considers records satisfying:
  createdAt < lastCreatedAt
  OR (createdAt = lastCreatedAt AND _id < lastId)
~~~

Spring Data `Criteria` example:

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.domain.Sort;
import java.time.Instant;

Query pageAfter(String tenantId, String customerId,
                Instant lastAt, String lastId, int requestedLimit) {
    int pageSize = Math.min(Math.max(requestedLimit, 1), 100);
    Criteria scope = Criteria.where("tenantId").is(tenantId)
        .and("customerId").is(customerId);

    Criteria older = new Criteria().orOperator(
        Criteria.where("createdAt").lt(lastAt),
        new Criteria().andOperator(
            Criteria.where("createdAt").is(lastAt),
            Criteria.where("_id").lt(lastId)
        )
    );

    Query q = Query.query(new Criteria().andOperator(scope, older));
    q.with(Sort.by(Sort.Direction.DESC, "createdAt", "_id"));
    return q.limit(pageSize);
}
~~~

This example assumes `_id` is stored as a **String** and the cursor holds the exact `Instant`/`String` from the previous read, using the same filter and sort. If the real `_id` is an `ObjectId` or Binary UUID, the cursor and `Criteria` must match that type; if there is a status filter, the cursor must be bound to that status as well. Keyset pagination **does not automatically guarantee a consistent snapshot** if data changes between pages.

Do not take an unbounded `limit` from requests. For interactive endpoints, capping record count, field count, and query execution time is an important part of database protection policy.

## 6. Insert, Save, and Update: Three Different Meanings

In Spring Data MongoDB, common write operations are:

~~~java
template.insert(order);       // Requests inserting a new document.
template.save(order);         // Saves entity by identity; may replace existing document.
template.updateFirst(query, update, OrderDocument.class);
~~~

**`insert`** is the choice when the intent is clearly **create new**; if the identifier key already exists, MongoDB can report a duplicate key error. **`save`** is convenient for entity persistence, but for existing records its semantics involve replacement and optimistic locking of mapped entities; do not use it as an automatic all-field PATCH. **`updateFirst`** modifies only the fields specified by `Update` and exposes `matchedCount`.

In partial-update APIs, avoid:

~~~java
OrderDocument partial = new OrderDocument();
// Only sets id and status from the request.
template.save(partial); // Risks losing unloaded fields.
~~~

Instead, use `Update.set("status", ...)` alongside a filter checking the proper identifier/tenant/version.

### 6.1. Updating Specific Fields and Timestamps

~~~java
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

Query q = Query.query(Criteria.where("_id").is("order-91")
    .and("tenantId").is("shop-a"));

Update u = new Update()
    .set("status", "PACKING")
    .currentDate("updatedAt")
    .inc("version", 1L);

UpdateResult result = template.updateFirst(q, u, OrderDocument.class);
~~~

MongoDB updates **one document** atomically, including status, updatedAt, and version. If only `_id` is in the filter without the tenant, a multi-tenant API could inadvertently modify another tenant's data; always enforce permissions in the service and bind scope in appropriate queries.

### 6.2. Matched Count and Modified Count

~~~java
if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Write unacknowledged");
}
long matched = result.getMatchedCount();
long modified = result.getModifiedCount();

if (matched == 0) {
    // No document matched ALL filter conditions.
} else if (modified == 0) {
    // A document matched, but the operation made no data changes.
}
~~~

`matchedCount=0` may result from **NotFound, different tenant, changed version, or status no longer matching**. `modifiedCount=0` does not necessarily mean failure: `$set` with the same existing value is usually a no-op. In the `inc("version", 1L)` example, if the condition matches then version usually changes, so interpret the result based on the actual update performed.

`UpdateResult` should only be used to inspect counters when writes are acknowledged. A write concern error or timeout must not be treated as `matchedCount=0` because the client may not know whether the server committed the operation.

### 6.3. Using updateMulti with Clear Responsibility

~~~java
Query q = Query.query(Criteria.where("tenantId").is("shop-a")
    .and("status").is("ARCHIVED"));

Update u = new Update().set("rebuildRequested", true);
UpdateResult result = template.updateMulti(q, u, OrderDocument.class);
~~~

`updateMulti` can modify multiple documents. Each individual document update is atomic, yet **the whole multi-document set does not automatically become an atomic transaction**. If an outage occurs mid-write, some documents may have changed while others have not. Therefore, migration/rebuild jobs need replayability, checkpoints, and reconciliation rather than assuming all-succeed or all-rollback.

## 7. Conditional Updates and Optimistic Concurrency with MongoTemplate

When two requests update an Order concurrently, `save` without a version guard or `updateFirst` lacking conditions easily causes lost updates.

~~~text
Initial Order: status=NEW, version=7

Client A reads version=7         Client B reads version=7
Client A wants PACKING           Client B wants CANCELLED
            |                               |
     UPDATE WHERE version=7         UPDATE WHERE version=7
            |                               |
     wins and version=8             no match -> conflict
~~~

### 7.1. CAS: Filtering by Identifier + Status + Version

~~~java
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

UpdateResult transitionStatus(
        MongoTemplate template,
        String tenantId,
        String orderId,
        long expectedVersion,
        String nextStatus) {

    Query q = Query.query(
        Criteria.where("_id").is(orderId)
            .and("tenantId").is(tenantId)
            .and("version").is(expectedVersion)
            .and("status").is("NEW")
    );

    Update u = new Update()
        .set("status", nextStatus)
        .inc("version", 1L)
        .currentDate("updatedAt");

    return template.updateFirst(q, u, OrderDocument.class);
}
~~~

The conditions `status=NEW` and `version=expectedVersion` are evaluated by MongoDB at **the time the update is applied** to the document. If A updated first, B receives zero matches and **does not overwrite** the new version. The service layer must classify the outcome and verify whether the post-update transition remains valid.

Do not let clients pass arbitrary `nextStatus` values straight to write: enforce a **state machine**, transition permissions, and payment/inventory conditions in the service first; if conditions must be protected against races, put them in the **same update filter** or an appropriate transaction.

### 7.2. `@Version` and Manual CAS Differ

Spring Data MongoDB provides `@Version` and supports optimistic locking for entity operations such as `save`, typically throwing `OptimisticLockingFailureException` when versions differ in supported cases.

~~~java
import org.springframework.data.annotation.Version;

@Version
private Long version;
~~~

In this lesson, examples use a regular `version` field incremented manually via `$inc`. **Do not add `@Version` to the same field and assume every update will increment version exactly once**: mapped update APIs have their own version-management rules when the version property is not written directly. Choose one consistent convention and write concurrency tests for `save`, `updateFirst`, and bulk writes in use.

If applying `@Version`, use an appropriate acknowledged write concern; optimistic-locking signals are only meaningful if the client receives and reads write results. For updates going directly through the driver, verify whether Spring Data callbacks/version mapping apply.

### 7.3. Example: Keeping Inventory Non-Negative

Suppose `Inventory` is a document keyed by `(tenantId, sku)` with an `available` (Long) field. Reserving `quantity` must occur in a conditional update:

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

long requested = 3L;
if (requested <= 0) throw new IllegalArgumentException("Invalid quantity");

Query q = Query.query(
    Criteria.where("tenantId").is("shop-a")
        .and("sku").is("SKU-01")
        .and("available").gte(requested)
);
Update u = new Update().inc("available", -requested);

var result = template.updateFirst(q, u, InventoryDocument.class);
if (result.getMatchedCount() == 0L) {
    // SKU not found in tenant or insufficient stock.
}
~~~

`InventoryDocument` is a corresponding mapped class; the example focuses on the write condition. If two requests compete for the remaining stock, neither can rely on a **stale read value** and omit the `available >= requested` condition. However, a **timeout after decrementing** is an indeterminate outcome: retrying `$inc(-requested)` could deduct twice. An operation ID and dedupe/decision ledger are needed if reservation must be exactly-once by business intent.

### 7.4. Do Not Equate matchedCount=0 with HTTP 404

If the filter includes tenant, version, and status, `matchedCount=0` only tells you **no document matched the entire filter**, not the specific cause. A workflow:

1. If an exact response is needed, re-read by key `(tenantId, orderId)`.
2. Not present in the authoritative source: `NotFound`.
3. Document exists but version differs: `VersionConflict`; can return `409` or `412` per HTTP contract.
4. Document exists but transition violates business rules: `BusinessConflict`.
5. If evidence shows the old operation ID already committed: return **the already decided outcome** without creating a new effect.

If the re-read also times out, **do not turn it into NotFound**. If read-your-writes consistency is required, consider read preference/concern, sessions, and MongoDB topology, not just Java code.

## 8. Array Updates and arrayFilters

Suppose `items` is the list of items in an Order. Replacing the entire array with `Update.set("items", newItems)` could lose items just added by another request. Spring Data `Update` offers several operators:

~~~java
Update pushTag = new Update().push("tags", "vip");
Update addTag = new Update().addToSet("tags", "vip");
Update removeTag = new Update().pull("tags", "vip");
~~~

`push` allows duplicates; `addToSet` only avoids adding duplicates based on BSON comparison and **does not clean existing duplicates**; `pull` removes **all** elements matching the condition. For document arrays, `addToSet` does not automatically understand uniqueness by `sku` alone.

### 8.1. Updating One Item with Positional `$`

~~~java
Query q = Query.query(
    Criteria.where("_id").is("order-91")
        .and("tenantId").is("shop-a")
        .and("items").elemMatch(
            Criteria.where("sku").is("SKU-01")
                .and("quantity").gte(1)
        )
);
Update u = new Update()
    .inc("items.$.quantity", -1)
    .inc("version", 1L);

var result = template.updateFirst(q, u, OrderDocument.class);
~~~

`$` references **the first array element matching the query condition**. `elemMatch` forces `sku` and `quantity` to be checked on **the same item**, preventing two different elements from satisfying each condition separately. If multiple items share the same SKU, this still does not guarantee a single unique item; line-item identity should be designed.

### 8.2. Updating All Elements with `$[]`

~~~java
Update u = new Update().set("items.$[].reviewed", false);
template.updateFirst(
    Query.query(Criteria.where("_id").is("order-91")),
    u,
    OrderDocument.class
);
~~~

MongoDB applies the operation to all matching elements in the array of the found document. If the array is huge, the write cost remains high even though the update is a single-document atomic operation. Do not use unbounded arrays to store long-term event logs.

### 8.3. Filtered Positional Operator `$[line]`

When needing to increment quantity on every item with a specific `sku`:

~~~java
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;

String sku = "SKU-01";
Query q = Query.query(
    Criteria.where("_id").is("order-91")
        .and("tenantId").is("shop-a")
        .and("items.sku").is(sku)
);

Update u = new Update()
    .inc("items.$[line].quantity", 1)
    .inc("version", 1L)
    .filterArray("line.sku", sku);

var result = template.updateFirst(q, u, OrderDocument.class);
~~~

Spring Data `Update.filterArray(identifier, expression)` passes the array filter condition down to the driver; the expression **does not necessarily map Java property names to BSON field names** the way a mapped `Query` normally does. If `@Field("product_code")` renames a property, `line.sku` might fail to match real data. Use **actual BSON names** in filters when required by the API and test against written documents.

The `items.sku` condition in the query restricts selection to documents having that SKU, while `arrayFilters` decides **which elements** get modified. If the query only filters `_id`, the document can match while zero elements change. `matchedCount` is the **number of documents**, not the number of modified elements.

If you want only one specific item by ID, give it a stable `itemId` or enforce uniqueness in the schema rather than assuming SKU is always unique. The filtered positional operator can modify **multiple elements** in the same document if multiple match the filter.

## 9. findAndModify: Read and Modify in One Operation

A problem requiring **returning the post-update state**:

~~~text
Change status NEW -> PACKING
If successful, return the actual version and updatedAt after update.
~~~

If you execute `updateFirst(...)` followed by `findOne(...)` in two round trips, another writer might alter the document between the two operations; the subsequent read is not guaranteed to be the exact state created by your update.

`findAndModify` finds, modifies, and returns the document in a single operation:

~~~java
import org.springframework.data.mongodb.core.FindAndModifyOptions;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

Query q = Query.query(Criteria.where("_id").is("order-91")
    .and("tenantId").is("shop-a")
    .and("status").is("NEW")
    .and("version").is(7L));

Update u = new Update()
    .set("status", "PACKING")
    .inc("version", 1L)
    .currentDate("updatedAt");

OrderDocument updated = template.findAndModify(
    q,
    u,
    FindAndModifyOptions.options()
        .returnNew(true)
        .upsert(false),
    OrderDocument.class
);

if (updated == null) {
    // No document matched the entire filter.
}
~~~

`returnNew(true)` requests the document **after the update**; the default of some overloads returns the **pre-update** version. `upsert(false)` prevents silently creating a new order when the intent is strictly a status transition.

To update "the first item in a queue", you can combine sorting with a suitable filter; however, check selection criteria and indexes to avoid picking an unintended document. `findAndModify` is not a transaction solution across multiple documents or datastores.

### 9.1. findAndRemove When You Need to Fetch and Delete

`MongoTemplate.findAndRemove(query, Entity.class)` can find a document, return its content, and delete it in a corresponding operation. It fits simple queues/work-units, but when implementing durable queues with worker retries, you must design leases/visibility timeouts, idempotency, and crash recovery. **Deleting from the queue right before performing side effects** can lose work if the worker dies.

## 10. Upsert and $setOnInsert: Avoiding Unwanted Duplicates

`upsert` updates a matching document if one exists, or creates a new document if none matches. When fields should only be assigned upon creation, use `setOnInsert`:

~~~java
import java.time.Instant;
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Update;

Query q = Query.query(
    Criteria.where("tenantId").is("shop-a")
        .and("sku").is("SKU-01")
);

Update u = new Update()
    .setOnInsert("available", 0L)
    .setOnInsert("createdAt", Instant.now())
    .currentDate("updatedAt");

UpdateResult result = template.upsert(q, u, InventoryDocument.class);

if (result.getUpsertedId() != null) {
    // Created a new document.
} else if (result.getMatchedCount() == 1L) {
    // Document existed and matched conditions.
}
~~~

`InventoryDocument` is a mapped class defined in the project (e.g., having tenantId, sku, available). `Instant.now()` reads the JVM clock, unlike `Update.currentDate` which uses the server clock. If timestamps must originate from a single source, design consistently.

### 10.1. Unique Indexes Are the Foundation of Concurrent Upserts

A candidate unique index in MongoDB:

~~~javascript
db.inventory.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true, name: "inventory_identity" }
);
~~~

If two clients concurrently upsert the same key, MongoDB's race handling depends on the query/index and update shape. Unique indexes help **prevent two documents with the same logical key**; however, one client may receive a duplicate key exception or need to reconcile existing data. Never catch `DuplicateKeyException` and blindly return success: the other command might have created a record with a different decision or value.

If an upsert contains `$inc`, calling it again after a lost ACK risks **double incrementing**. `$setOnInsert` only runs on insert, yet **does not by itself make the entire workflow idempotent**. Correctness stems from business keys, operation IDs, constraints, and write contracts.

### 10.2. When Not to Upsert

`PATCH /orders/{id}/status` typically **must not create a new Order** when the ID is missing; it should return NotFound/Conflict. For sensitive updates like inventory deduction, upserting could create an incomplete document and corrupt business state. Enable upsert only when creating new records is an **allowed and controlled** part of the use case.

## 11. BulkOperations: Many Write Commands, Not One Transaction

When updating thousands of documents for migrations/projections, calling `updateFirst` per record incurs many round trips. `MongoTemplate.bulkOps` batches multiple write operations together:

~~~java
import com.mongodb.bulk.BulkWriteResult;
import org.springframework.data.mongodb.core.BulkOperations;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

BulkOperations bulk = template.bulkOps(
    BulkOperations.BulkMode.UNORDERED,
    OrderDocument.class
);

bulk.updateOne(
    Query.query(Criteria.where("_id").is("order-91")
        .and("tenantId").is("shop-a")),
    new Update().set("projectionVersion", 2)
);
bulk.updateOne(
    Query.query(Criteria.where("_id").is("order-92")
        .and("tenantId").is("shop-a")),
    new Update().set("projectionVersion", 2)
);

BulkWriteResult result = bulk.execute();
~~~

`BulkMode.ORDERED` and `BulkMode.UNORDERED` instruct the server/driver on ordering and error handling for write models, not an "all-or-nothing batch" promise. In an ordered bulk, an error stops subsequent operations per its semantics; an unordered bulk may attempt to process remaining operations without guaranteeing execution order.

**Key points to remember:**

- Bulk writes **are not automatically an atomic multi-document transaction**.
- Some operations may succeed before the bulk encounters an error; inspect `BulkWriteResult`, write error details, and know how to retry idempotently.
- Entity lifecycle callbacks, automatic optimistic locking/version handling, and mapping can differ from entity-level `save` paths; do not assume bulk automatically enforces all `@Version` rules.
- Large bulks consume RAM and can overload servers; split into reasonably sized batches with checkpoints and metrics.
- For **upserts in bulk**, unique indexes on identity are required; do not equate duplicate key errors with "command already completed properly".

### 11.1. Designing Replayable Bulk Jobs

Example rebuilding a computed field for legacy orders:

~~~text
Job ID + schema version
      |
      v
Read one batch by stable key
      |
      v
Bulk update with version/schema condition
      |
      v
Write checkpoint after verifying result
      |
      +-- more batches? continue
      |
      v
Reconcile counts + checksums/business expressions
~~~

If the process dies mid-batch, rerunning the job must not duplicate an `$inc` or append events; `set(value)` updates conditioned on a fixed version are generally easier to replay. Still, **idempotent sets** must ensure they do not overwrite newer business transactions. Filtering by `schemaVersion`, conditional updates, or migration watermarks help define exact scope.

Do not use bulk writes as a substitute for transactions if all documents must change simultaneously and partial states are unacceptable.

## 12. Aggregation with MongoTemplate: Computing Statistics in the Database

`MongoTemplate.aggregate` lets you build aggregation pipelines using the Spring Data API, pushing filtering/grouping/sorting to the database instead of loading every `OrderDocument` into the JVM to aggregate.

Example counting orders by status within a tenant:

~~~java
import org.bson.Document;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.aggregation.AggregationResults;
import org.springframework.data.mongodb.core.query.Criteria;

Aggregation pipeline = Aggregation.newAggregation(
    Aggregation.match(Criteria.where("tenantId").is("shop-a")),
    Aggregation.group("status").count().as("orders"),
    Aggregation.sort(Sort.Direction.DESC, "orders")
);

AggregationResults<Document> stats = template.aggregate(
    pipeline,
    OrderDocument.class,
    Document.class
);

for (Document doc : stats.getMappedResults()) {
    System.out.println(doc.get("_id") + ": " + doc.get("orders"));
}
~~~

`group("status")` creates the `_id` group key in MongoDB's output along with an `orders` count field. In real APIs, map results to a strongly typed projection DTO and test the mapping rather than returning database `Document` objects directly over HTTP.

### 12.1. Stage Ordering Changes Cost

A typical pipeline:

~~~text
$match by tenant and date range
       |
$project needed fields
       |
$group by status
       |
$sort summary results
       |
$limit displayed groups
~~~

An early `$match` can allow an index to reduce the documents processed. However, how the MongoDB optimizer reorders stages, uses indexes, allocates memory, and spills to disk depends on the pipeline and version. **Do not conclude a pipeline is fast just because the Java code is short**; measure the query plan, documents examined, execution time, and memory.

Stages like `$lookup` (MongoDB join), `$unwind`, `$facet`, and `$group` can greatly inflate intermediate records; evaluate access paths, array sizes, and when precomputing a read model is better.

### 12.2. Aggregate Output Is No Longer an OrderDocument

A `$group` returns summary records, not full `OrderDocument` entities. Never pass a projection containing only `_id` and `orders` to `template.save(...)` as if it were an Order; the risk of overwriting data or corrupting IDs is severe.

When the output is a revenue report, consider Decimal128/`BigDecimal`, date bucket timezones, concurrent data mutations during aggregation, and snapshot requirements. An aggregation reading from a lagging replica does not necessarily yield an exact real-time business figure.

## 13. Streaming and Memory for Large Result Sets

`find(Query, Entity.class)` returns a List; if a query matches millions of documents, loading everything into JVM memory can spike GC or cause an `OutOfMemoryError`. `MongoTemplate.stream` provides a closeable iterator to process documents one by one:

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.util.CloseableIterator;

Query q = Query.query(
    Criteria.where("tenantId").is("shop-a")
);
q.cursorBatchSize(500);

try (CloseableIterator<OrderDocument> cursor =
         template.stream(q, OrderDocument.class)) {
    while (cursor.hasNext()) {
        OrderDocument order = cursor.next();
        // Process/write output in small batches.
    }
}
~~~

The cursor must be **closed**, even if data parsing fails or the worker is cancelled. Batch size is a hint for how the server/driver streams data, not a limit on total records. Set deadlines, access controls, backpressure, and monitor long-lived cursors.

### 13.1. Streaming Does Not Replace Checkpointed Pagination

A migration job running for 2 hours can lose its connection, and a cursor cannot resume at the exact position. For recoverable work, use **keyset/checkpoints** by ID or timestamp+ID, persist checkpoints after each confirmed batch, and process idempotently. Never assume a cursor kept open for hours will survive node failovers, session timeouts, or sharded topologies.

If you just need a "next page" for users, use bounded pagination; do not keep long-lived server streams open per HTTP request without considering connection pooling.

## 14. Transactions: Coordinating Multiple Documents Within MongoDB

Single-document updates in MongoDB are atomic, but sometimes business logic requires two documents to commit together, such as transferring ownership of an asset between two records. MongoDB supports multi-document transactions on compatible deployments; Spring Data MongoDB integrates via **`MongoTransactionManager`**.

### 14.1. Declaring MongoTransactionManager

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
class MongoTxConfiguration {

    @Bean
    MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory factory) {
        return new MongoTransactionManager(factory);
    }
}
~~~

Example service using a transaction:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Update;

@Service
class OrderTransferService {
    private final MongoTemplate template;

    OrderTransferService(MongoTemplate template) {
        this.template = template;
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public void transfer(String fromId, String toId) {
        var from = template.updateFirst(
            Query.query(Criteria.where("_id").is(fromId)),
            new Update().inc("balance", -1L),
            AccountDocument.class
        );
        var to = template.updateFirst(
            Query.query(Criteria.where("_id").is(toId)),
            new Update().inc("balance", 1L),
            AccountDocument.class
        );
        if (from.getMatchedCount() != 1 || to.getMatchedCount() != 1) {
            throw new IllegalStateException("Account missing");
        }
    }
}
~~~

This is an **example of a transaction boundary**, not a safe money-transfer implementation: it does not verify non-negative balances, does not check tenants, lacks operation ID/idempotency, and does not fully handle commit errors. Financial implementations need conditional balance checks, access controls, a decision ledger, and rollback/failover testing.

**Limits to remember:**

- MongoDB multi-document transactions require a **supported deployment and version**, sessions, and proper configuration; do not assume a standalone test server supports all these features.
- `@Transactional` only applies through an appropriate proxy/Spring transaction boundary; internal calls within the same class may bypass proxies by default.
- The Spring transaction manager only wraps **operations participating in the same MongoDB transaction**. It **does not atomically commit** with Redis, Cassandra, Neo4j, Kafka, or HTTP payment calls.
- Transactions incur coordination overhead, memory/lock contention, and latency; avoid keeping transactions open while calling external APIs or performing slow work.
- A transaction retry can rerun internal commands; side effects like sending emails must happen post-commit/via outbox or be deduplicated.

### 14.2. Transaction Rollback Does Not Undo Cross-Store Workflows

~~~text
@Transactional MongoDB
  update Order
  call payment gateway   <-- external side effect outside MongoDB
  update Inventory
  throw error            <-- MongoDB rolls back, payment may still succeed
~~~

Instead of calling external services inside a transaction, establish **an authoritative decision source** and an outbox/event mechanism for consumers to execute side effects by stable command ID; consumers require idempotency and reconciliation. This does not make every step automatically exactly-once, but it enables recovery and clarifies responsibility.

### 14.3. Handling Transient Errors and Ambiguous Commit Outcomes

MongoDB defines transaction error categories to distinguish, such as `TransientTransactionError` and `UnknownTransactionCommitResult` per driver semantics. Some situations call for **retrying the entire transaction**, while others call for **retrying commit/reconciling results**; never blindly retry an entire business workflow when unsure whether a commit already succeeded.

Do not catch every `DataAccessException` and rerun `@Transactional` indefinitely. Bound attempts, set deadlines, enforce idempotency, and account for driver-level retries underneath. For critical decisions, store an operation ID/unique constraint to look up outcomes after timeouts.

## 15. Dropping Down to the Driver: MongoTemplate.execute

Some specialized features may not be fully exposed via builders in the active Spring Data version. `MongoTemplate.execute` provides a callback to the driver collection, though remember it operates at a **lower level** and may not apply entity class mapping rules.

~~~java
import com.mongodb.client.model.Filters;

Long countRaw = template.execute(
    "orders",
    collection -> collection.countDocuments(
        Filters.eq("tenantId", "shop-a")
    )
);
~~~

Inside the callback, `collection` is a `MongoCollection<Document>`/corresponding driver collection. Field names must be **actual BSON names**; do not expect the converter to translate every property alias. If an operation depends on sessions/transactions/custom codecs, verify lifecycle and matching APIs; do not retain collection or callback state outside the callback.

### 15.1. When Not to Use Driver Callbacks?

If `MongoTemplate.updateFirst`, `findAndModify`, or `aggregate` already expresses the requirement cleanly, stick to Spring Data's mapped APIs. Using raw callbacks for routine tasks easily bypasses schema converters, conventions, exception boundaries, or application-level metric interceptors. **A lower-level path is not automatically faster**, and can raise maintenance cost.

The native driver path also requires care with **BSON types**, `@Id`/`@Field` mapping, and passing the active MongoDB session; testing only with simple String data can miss bugs involving Decimal128, Binary UUIDs, ZonedDateTime, or embedded documents.

## 16. Indexes, Query Plans, and Cost Control

`MongoTemplate` helps write exact queries, yet **does not automatically create an optimal index** for every query. Filtering by tenant/customer and sorting by time on a collection with millions of records requires reviewing data structure and actual compound indexes.

### 16.1. Intentional Index Creation

MongoDB provides the `_id` index by default. For a customer's order list, newest first:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.index.Index;

String indexName = template.indexOps(OrderDocument.class)
    .ensureIndex(
        new Index()
            .on("tenantId", Sort.Direction.ASC)
            .on("customerId", Sort.Direction.ASC)
            .on("createdAt", Sort.Direction.DESC)
            .on("_id", Sort.Direction.DESC)
    );
~~~

In many production applications, index creation should be coordinated by a **migration/deployment plan** rather than each app instance creating indexes on startup. Choose index names, monitor build status, assess I/O cost, and ensure backward compatibility when multiple application versions run concurrently.

Annotations like `@Indexed` and `@CompoundIndex` can declare indexes on mapped entities, yet **declaring annotations does not mean indexes are always auto-created** in all Spring Data setups. Verify auto-index creation/index migration behavior in the deployed Spring Data version.

### 16.2. Reading Execution Stats to Know the Real Query

From the MongoDB shell, inspect the equivalent query:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "customer-12"
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
~~~

Observe `totalKeysExamined`, `totalDocsExamined`, `nReturned`, whether the plan uses an index scan or collection scan, whether a separate sort stage occurs, and latency on realistic data. A query returning 20 documents while scanning 200,000 entries can still be very expensive.

When queries are generated via Spring Data mapping, **do not assume from Java field names** that server BSON keys are identical. Inspect command logs safely, the profiler, or monitoring tools; avoid logging full filters containing personal data.

### 16.3. Factors Beyond Indexes to Consider

| Symptom | Possible Cause | Action Needed |
| --- | --- | --- |
| Many `COLLSCAN`s | No index matches filter, or planner estimates scan is cheaper | Inspect query plan and match ratio |
| Slow sort / high memory | Index does not support sort order, many intermediate records | Design matching compound index/filter, keyset pagination |
| Order has huge item array | Large document, multikey index, hot aggregate | Consider splitting items/events into another collection |
| High p99 update latency | Hot keys, transaction contention, I/O | Measure contention, limit concurrency, change data model |
| Sharded query hits many shards | Filter cannot route via shard key | Evaluate shard key and targeted operations |
| Adding indexes slows writes | Every update maintains extra index entries | Measure full-workload tradeoff, drop redundant indexes |
| Stale reads after write | Read preference/concern, replica lag, or projection | Design freshness/causal reads, not just more indexes |

### 16.4. Query Objects Must Have Safety Limits

A dynamic filtering endpoint needs limits on `limit`, date ranges, sort fields, number of `$or` clauses, and input types. Unbounded client queries can exhaust MongoDB CPU/RAM and starve critical requests.

For long-running exports/reports, consider asynchronous jobs with checkpoints instead of holding an HTTP connection and long cursor open. For large write/admin tasks, cap batch sizes and rates to prevent sudden write amplification.

## 17. Error Classification, Retries, and API Behavior

Spring Data translates many MongoDB Driver errors into subtypes of **`org.springframework.dao.DataAccessException`**, providing a relatively stable service boundary. However, not every subtype means you should retry.

| Outcome/Situation | Common Signal | Correct Handling |
| --- | --- | --- |
| Query completed with no document | `findOne(...) == null` | `Optional.empty()`/NotFound per contract |
| Update filter did not match | `matchedCount=0` | Distinguish NotFound, version conflict, status conflict |
| Unique index rejected | `DuplicateKeyException` or equivalent error | Reconcile identity/operation ID; do not blindly assume success |
| `@Version` changed on save | `OptimisticLockingFailureException` on supported APIs | Re-read and re-evaluate business rules; bounded retry |
| Connection/timeout/cluster unavailable | Translated data access/resource/timeout error | Return infrastructure error or unknown state for writes |
| Incompatible mapping/codec | Mapping/conversion exception | Fix schema/serializer, do not return NotFound |
| Reading un-updated projection | May not appear on read model | Check authoritative source/freshness, do not jump to conclusions |

Never write:

~~~java
try {
    template.updateFirst(query, update, OrderDocument.class);
} catch (Exception ignored) {
    // WRONG: Database outage does not mean the order does not exist.
    return false;
}
~~~

Errors considered for retry must be classified by **operation type and safe replayability**. For read-only queries, bounded retries are usually straightforward. For `$inc`, `$push`, upserts, or transactions with side effects, timeouts can happen **after the update already committed**.

### 17.1. Operation ID Is the Prerequisite for Business Retries

A contract:

~~~java
import java.util.UUID;

record ConfirmOrder(
    UUID operationId,
    String tenantId,
    String orderId,
    long expectedVersion
) {}

sealed interface ConfirmOutcome
    permits ConfirmOutcome.Committed,
            ConfirmOutcome.Rejected,
            ConfirmOutcome.Indeterminate {

    record Committed(UUID operationId) implements ConfirmOutcome {}
    record Rejected(String reason) implements ConfirmOutcome {}
    record Indeterminate(UUID operationId) implements ConfirmOutcome {}
}
~~~

**Having a UUID alone does not create idempotency.** The backend needs a unique constraint/decision record within an appropriate write boundary and must return the prior decision when a caller retries with the same ID. If an `UPDATE` successfully increments a count and the server loses the response, the client must not send a new request with a different operation ID.

When the same operation ID is reused with a different payload, detect and reject it. At the primary store, the decision record can live alongside the aggregate or in a command ledger within an appropriate transaction scope; retention must cover at least the retry and reconciliation window.

### 17.2. HTTP Should Reflect Outcomes Honestly

- `200 OK`/`204 No Content`: update confirmed per contract; no need to claim "unknown".
- `404 Not Found`: confirmed no accessible document exists within scope; never return 404 for database timeouts.
- `409 Conflict`: invalid business transition; `412 Precondition Failed` if API uses `If-Match`/ETag and the precondition no longer holds.
- `400 Bad Request`: invalid input types or out-of-bounds values.
- `503 Service Unavailable` or appropriate 5xx when MongoDB is unavailable.
- For **ambiguous commits**, return the operation ID and a decision lookup path rather than falsely claiming failure or success.

Timeout/retry policies need an **overall deadline**, bounded attempts, and backoff where suitable. The driver, Spring Retry, and API gateways might each have their own retries; if uncoordinated, actual retry counts multiply and overload an already struggling cluster.

## 18. Testing MongoTemplate and Concurrency Correctness

What must be verified is not just which Java methods were called, but that **MongoDB actually writes the right BSON, uses the right indexes, and enforces the right conditions**. Mocking `MongoTemplate` helps unit test service branches, but cannot prove server-side transaction/CAS/arrayFilters behavior.

### 18.1. Unit Tests and Integration Tests Have Different Roles

| Test Level | Purpose | Cannot Replace |
| --- | --- | --- |
| **Service unit** | Authorization, business rules, retry classification, domain result mapping | Query planner, BSON converters, atomic behavior |
| **`@DataMongoTest` or real-server slice test** | Entity mapping, `Query`/`Update`, converters, schema/index | All cluster/failover behaviors if running a single server |
| **Testcontainers/MongoDB replica set** | Integration with compatible server/driver, transactions, retries, concerns | Real multi-AZ networks if topology differs |
| **Fault injection in staging** | Lost ACKs, elections, timeouts, partial bulks, replica lag | Requires a carefully designed and safe failure model |
| **Load tests** | Read/write p95/p99, lock contention, index/write amplification | Business invariant correctness without assertions |

Do not assume `@DataMongoTest` embeds a MongoDB server automatically. Depending on your stack, tests may need a MongoDB service/Testcontainers and dedicated connection setup. For transactions, the server needs a topology supporting sessions/multi-document transactions.

### 18.2. Example Test for Two Concurrent Version Updates

This example uses `org.bson.Document` to keep setup brief; Spring Data APIs execute against a real MongoDB (provided by test fixtures):

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.bson.Document;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

// Seed one document in an isolated test database before running.
template.insert(new Document("_id", "test-order-91")
    .append("tenantId", "shop-a")
    .append("status", "NEW")
    .append("version", 7L), "orders");

CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(2);

Callable<Long> attempt = () -> {
    start.await();
    Query q = Query.query(
        Criteria.where("_id").is("test-order-91")
            .and("tenantId").is("shop-a")
            .and("status").is("NEW")
            .and("version").is(7L)
    );
    Update u = new Update().set("status", "PAID")
        .inc("version", 1L);
    return template.updateFirst(q, u, "orders").getMatchedCount();
};

try {
    Future<Long> a = pool.submit(attempt);
    Future<Long> b = pool.submit(attempt);
    start.countDown();

    long winners = a.get() + b.get();
    if (winners != 1L) {
        throw new AssertionError("Expected exactly one CAS winner");
    }
} finally {
    pool.shutdown();
}
~~~

`MongoTemplate` is typically shared as a singleton bean in applications; each operation builds its own query/update objects so the test does not share mutable builder state across threads. Run against an **isolated test database** with seeded data cleaned up before/after. This test only proves single-document CAS on a specific server/topology; it does not simulate network partitions or post-commit timeouts.

### 18.3. Mandatory Test Matrix for Detailed MongoTemplate Paths

| Case | Key Assertion |
| --- | --- |
| `findOne` missing ID | Returns empty, does not turn timeout into empty |
| Tenant A requests tenant B's order | Cannot read or modify B's order |
| Projection with only three fields | Summary DTO accurate; never save partial entity |
| Sort with tied timestamps | Stable tie-breaker order, cursor neither skips nor duplicates on static data |
| Two CAS updates with same version | Only one wins; version increments once |
| Concurrent upserts | Unique index blocks duplicates; exception classified |
| Array with two items of same SKU | `$[line]` may modify multiple; test clarifies intent |
| `$push` vs. `$addToSet` | Distinguishes allowing duplicates vs. avoiding new duplicates |
| `findAndModify` return value | `returnNew(true)` returns post-update document |
| `bulkOps` mid-batch error | Does not assume whole batch rolls back; job has checkpoint/replay |
| Transaction rollback | Both documents roll back when exception occurs inside proper transaction |
| Lost response after write | No duplicate side effects; reconciled by operation ID |
| Legacy codec/schema | Decimal128/UUID/Instant and field aliases round-trip cleanly |
| Lagging replica read | Verify read preference/read concern/freshness contract |

## 19. Practical Exercise: Building OrderCustomRepository

Suppose a Java application uses MongoDB as the **authoritative source** for Orders; Redis caches OrderView; Cassandra stores historical read models; and Neo4j stores the Customer–Order graph. Build `OrderCustomRepository` on `MongoTemplate`, allowing reads/writes only for the authenticated tenant.

**Requirements:**

1. Create `@Document("orders")` with `id`, `tenantId`, `customerId`, `status`, `version`, `createdAt`, and an `items` array. Document BSON types for ID, timestamp, quantity, and money.
2. Implement `findByKey(tenantId, orderId)` using `Query`/`Criteria`; distinguish not found from `DataAccessException`.
3. Implement `findRecentOrders(customerId, status?, cursor?, limit)` enforcing `limit<=100`, summary projection, and `createdAt DESC, _id DESC` sorting.
4. Propose compound indexes supporting read paths; verify with `explain("executionStats")` and explain why `limit(20)` does not guarantee examining only 20 records.
5. Implement `changeStatus(orderId, expectedVersion, NEW -> PACKING)` filtering by tenant/status/version with `Update.set`/`inc`/`currentDate` in one operation.
6. Implement `increaseItemQuantity(orderId, sku)` using `$` or `$[line]` and explain behavior if an array contains multiple elements with the same SKU.
7. Implement `findAndModify` returning the new Order after update; demonstrate why a second query is not needed to obtain values from that atomic update.
8. Design `upsert` creating default Inventory via `setOnInsert` and a unique index; test concurrency and duplicate handling.
9. Implement a bulk migration for `projectionVersion` with checkpoints and idempotency; explain why bulk is not automatically a transaction.
10. Write an aggregation counting orders by status and test streaming large datasets; measure memory and cursor lifetime.
11. Create a transaction updating two MongoDB documents; point out what `@Transactional` **does not** cover across Redis, Cassandra, Neo4j, and payment gateways.
12. Test two concurrent requests with the same version, post-commit timeouts, codec type changes, and migrations occurring alongside new writes.

A strong solution **enforces access controls and invariants inside queries/updates**, rather than reading a snapshot first and writing blindly. It should document matched/modified/upserted outcomes, transaction preconditions, and recovery procedures when commits are uncertain.

## 20. Application Principles and References

`MongoTemplate` is appropriate when a use case demands **precise control over filters, projections, sorts, updates, arrays, upserts, aggregations, bulk operations, or transactions**. Use repositories for sufficiently simple CRUD, use the template for reads/writes requiring controlled shapes, and decouple business decisions from the adapter.

When designing, keep in mind:

- **Reads:** filter accurately by tenant/ID, filter/sort on the server, project only needed fields, paginate with tie-breakers and query limits.
- **Writes:** preconditions must live inside the atomic update operation; know `matchedCount` differs from `modifiedCount`; never use full-document `save` on partial documents as a PATCH.
- **Arrays:** `$` finds the first element, `$[]` modifies all elements, `$[identifier]` filters elements; avoid unbounded arrays and untrusted field names.
- **Concurrency:** version/CAS, unique indexes, operation IDs, and bounded retries protect different invariants; a timeout after commit does not prove failure.
- **Distributed systems:** MongoDB transactions do not commit alongside Redis/Cassandra/Neo4j; caches and projections need outbox/event replay and idempotent consumers as appropriate.
- **Operations:** inspect plans, measure latency/throughput, test failovers and restores, monitor driver/server versions, and verify behavior against real MongoDB.

Consult documentation matching the **Spring Data MongoDB, Spring Boot, Java Driver, and MongoDB Server versions** in use:

- [Spring Data MongoDB Reference — MongoTemplate and CRUD](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html).
- [Spring Data MongoDB Reference — Query Operations](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-query-operations.html).
- [Spring Data MongoDB Reference — Aggregation Framework](https://docs.spring.io/spring-data/mongodb/reference/mongodb/aggregation-framework.html).
- [Spring Data MongoDB Reference — Transactions](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html).
- [MongoDB Manual — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/).
- [MongoDB Manual — Update Operators](https://www.mongodb.com/docs/manual/reference/operator/update/).

**Fine-grained control is valuable when it clarifies statement correctness and concurrency consequences**, not simply because the code uses more APIs. Using `MongoTemplate` effectively means knowing **which documents are read, which fields are modified, which conditions guard writes, which outcomes are confirmed, and which failures still require reconciliation**.
