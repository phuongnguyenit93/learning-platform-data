# Selecting Scope and Collection via the Template API in Spring Data Couchbase

In Spring Data Couchbase, `CouchbaseTemplate` provides an API for interacting directly with documents and SQL++ queries through Java entity types. When an application manages multiple datasets within the same bucket, we need to specify the **scope** and **collection** directly on individual read/write calls. The two fluent methods `inScope()` and `inCollection()` enable this without changing the entity's global mapping or creating separate repositories for every collection.

This lesson belongs to the **Scopes and Collections** chapter of the `SPRING_DATA_COUCHBASE` module, focusing on how to select the keyspace when using `CouchbaseTemplate` and `ReactiveCouchbaseTemplate`. The examples connect to bucket/scope/collection design, document mapping, SQL++, indexes, TTL, CAS, and choosing reactive APIs so the application behaves correctly and remains easy to operate.

## 1. Why Select Scope and Collection at the Operation Level?

Suppose an e-commerce application uses a single bucket `shop`:

```text
shop  (bucket)
├── _default  (scope)
│   └── _default  (collection)
├── commerce  (scope)
│   ├── orders  (collection)
│   └── customers  (collection)
└── archive  (scope)
    └── orders_history  (collection)
```

For an order with key `order::1001`, the following paths are **two independent data locations**:

- `shop.commerce.orders`: active orders.
- `shop.archive.orders_history`: historical archive.

Although both documents can share the same key, they do not automatically synchronize and do not share a single CAS value. If code accesses the wrong scope or collection, a key-based KV command may report document not found, and a SQL++ statement may return unexpected results.

There are three common ways to determine where data is stored in Spring Data Couchbase:

| Selection Method | Scope | Appropriate When |
| --- | --- | --- |
| Application baseline scope configuration | Default for operations without overrides | Most data uses a single scope. |
| `@Scope` and `@Collection` on entity/repository | Per model or repository | Each domain group maps to a stable collection. |
| Template's `inScope()` and `inCollection()` | **Per individual operation** | A flow needs to access multiple collections or scopes. |

**Key takeaway:** `inScope("archive")` and `inCollection("orders_history")` specify the location for a single specific Template operation chain. They do not move documents, create Couchbase resources, or permanently alter the entire application's configuration.

## 2. How the CouchbaseTemplate Fluent API Works

Spring Data Couchbase implements read/write operations via a **fluent API**: start with the operation type, specify options, specify the scope/collection, and then invoke a terminal method to execute.

```text
couchbaseTemplate
    .<operation type>(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .<terminal call>
```

Complete example:

```java
OrderDocument found = couchbaseTemplate
    .findById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one("order::1001");
```

Each part has a distinct role:

1. `findById(OrderDocument.class)` selects key/value (KV) access and the entity type for Spring Data's JSON conversion.
2. `inScope("commerce")` selects the scope inside the configured bucket.
3. `inCollection("orders")` selects the collection belonging to that scope.
4. `one("order::1001")` executes the operation for the supplied key.

In this example, if the Template's bucket is `shop`, the actual path is **`shop.commerce.orders`**.

### Distinguishing the Bucket Name from Scope and Collection

The `inScope()` and `inCollection()` methods **do not select the bucket**. The bucket comes from configuration or the Template instance in use. If you need to access a different bucket, you must use an appropriate configuration/client factory or Template rather than passing a bucket name into `inScope()`.

Some valid scope/collection pairs:

| Scope | Collection | Result |
| --- | --- | --- |
| `_default` | `_default` | The built-in default collection in the bucket. |
| `_default` | `audit` | A custom collection in the default scope. |
| `commerce` | `orders` | A custom collection in a custom scope. |
| `commerce` | `_default` | **Invalid** because a custom scope has no `_default` collection. |

With an application-created scope, explicitly specify a pre-created collection rather than expecting the `_default` name to work automatically.

## 3. Preparing Sample Configuration and Entity

Example Spring Boot application with basic configuration:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
  data:
    couchbase:
      bucket-name: shop
      scope-name: commerce
```

Username and password should be configured securely via environment variables or your project's secrets management mechanism. Values in YAML are illustrative only; a running Couchbase Server and an authorized account are required.

Suppose an order entity has an identifier, customer ID, and status:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class OrderDocument {

    @Id
    private String id;

    private String customerId;
    private String status;

    public OrderDocument() {
    }

    public OrderDocument(String id, String customerId, String status) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

This entity does not carry `@Scope` or `@Collection`; the examples below choose the storage target using the fluent API. Even if an entity has its own annotations, `inScope()` / `inCollection()` on a Template operation can override them according to Spring Data's precedence order.

Inject the Template into a service:

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderStore {

    private final CouchbaseTemplate couchbaseTemplate;

    public OrderStore(CouchbaseTemplate couchbaseTemplate) {
        this.couchbaseTemplate = couchbaseTemplate;
    }

    public OrderDocument loadCurrent(String id) {
        return couchbaseTemplate
            .findById(OrderDocument.class)
            .inScope("commerce")
            .inCollection("orders")
            .one(id);
    }
}
```

When using `findById().one(id)`, handle the document-not-found case according to the API contract of the version you are using; never assume the method always returns a valid entity.

## 4. Performing CRUD on a Specified Collection

The Template's KV operations use document IDs and therefore generally do not require a SQL++ secondary index. The critical point is that **all commands must select the same keyspace if they operate on the same document**.

### 4.1. Insert: Create Only If It Does Not Exist

```java
OrderDocument order =
    new OrderDocument("order::1001", "customer::42", "NEW");

couchbaseTemplate
    .insertById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one(order);
```

`insertById` is appropriate when the application wants to avoid accidentally overwriting an existing document. If the key already exists **in that collection**, the insert operation fails. Having the same key in a different collection does not cause a key collision for this insert.

### 4.2. Upsert: Insert or Update by ID

```java
OrderDocument order =
    new OrderDocument("order::1001", "customer::42", "CONFIRMED");

OrderDocument saved = couchbaseTemplate
    .upsertById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one(order);
```

`upsertById` saves the document under the key determined from `@Id`; it creates a new document if the key does not exist, or updates the corresponding document if it already exists. Therefore, use upsert only when business logic accepts this overwrite behavior; for updates requiring conflict detection, consider replace/CAS and `@Version`.

### 4.3. Find by ID: Retrieve the Exact Document

```java
OrderDocument current = couchbaseTemplate
    .findById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one("order::1001");

OrderDocument archived = couchbaseTemplate
    .findById(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .one("order::1001");
```

The two variables may hold two different versions of data, or one of them may return no result. Never conclude a "document is lost" without checking the exact bucket, scope, collection, and key.

### 4.4. Exists: Check Existence

```java
boolean present = couchbaseTemplate
    .existsById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one("order::1001");
```

The result reflects only the key's existence in the **selected collection**. It does not search for that key across all collections in the bucket.

### 4.5. Remove: Delete from a Specific Collection

```java
couchbaseTemplate
    .removeById(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .one("order::1001");
```

The statement above deletes from `archive.orders_history`; a document with the same ID in `commerce.orders` is unaffected merely by sharing the key. This is a destructive operation, so production applications should enforce authorization checks, deletion guards, and appropriate logging.

### Quick Operations Reference

| Purpose | Fluent API | Terminal Call |
| --- | --- | --- |
| Insert | `insertById(Entity.class)` | `.one(entity)` |
| Upsert | `upsertById(Entity.class)` | `.one(entity)` |
| Find by key | `findById(Entity.class)` | `.one(id)` |
| Check key | `existsById(Entity.class)` | `.one(id)` |
| Remove by key | `removeById(Entity.class)` | `.one(id)` |
| SQL++ query | `findByQuery(Entity.class)` | `.all()`, `.one()`, or other options |

All examples in the table can attach `inScope(...)` and `inCollection(...)` to their corresponding API chain when supported by your Spring Data version.

## 5. Querying Multiple Documents with findByQuery

The KV API works well when you already have an ID; however, if you need to find orders by status or customer ID, you must use a query. Spring Data Couchbase uses **SQL++** (formerly N1QL) for `findByQuery`.

### 5.1. Specifying Scope/Collection in a Query

```java
import java.util.List;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query query = Query.query(
    QueryCriteria.where("status").is("CONFIRMED")
);

List<OrderDocument> confirmed = couchbaseTemplate
    .findByQuery(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .matching(query)
    .all();
```

Meaning:

- `QueryCriteria.where("status").is("CONFIRMED")` constructs the filter criterion.
- `findByQuery(OrderDocument.class)` uses SQL++ and maps results into entities.
- `inScope(...)` / `inCollection(...)` selects **the keyspace targeted by the Template query**.
- `matching(query)` applies the filter condition.
- `all()` executes and returns the list of results.

A conceptually equivalent query in Query Workbench:

```sql
SELECT META(o).id AS documentId, o.customerId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "CONFIRMED";
```

In this SQL++ query, the full path is **`shop.commerce.orders`**. Spring Data may add required mapping fields/conditions, such as entity type-discriminator metadata, so you should not assume the generated SQL++ matches the Workbench example verbatim.

### 5.2. Querying the Archive Collection Without Changing the Entity

```java
Query historyQuery = Query.query(
    QueryCriteria.where("customerId").is("customer::42")
);

List<OrderDocument> history = couchbaseTemplate
    .findByQuery(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .matching(historyQuery)
    .all();
```

This uses the same `OrderDocument.class` while querying a different collection. This is useful for archived data, though it requires documents in the target collection to have a structure compatible with the entity and metadata expected by Spring Data.

### 5.3. Preparing Indexes on the Exact Collection

SQL++ relies on suitable indexes to build query plans. For example, an index on `status` on the active orders collection:

```sql
CREATE INDEX ix_orders_status
ON `shop`.`commerce`.`orders`(status);
```

And on `customerId` on the history collection:

```sql
CREATE INDEX ix_history_customer
ON `shop`.`archive`.`orders_history`(customerId);
```

An index on `commerce.orders` is not automatically used for `archive.orders_history`. If you change `inCollection("orders")` to `inCollection("orders_history")` without creating an index on the new keyspace, the query may fail to run or produce a suboptimal plan.

**Distinction:** `findById`/`upsertById` are key-based KV operations and generally do not need secondary indexes. `findByQuery` is a SQL++ query, requiring attention to indexes, Query permissions, and scan consistency.

## 6. Tuning Consistency for SQL++ Queries

Sometimes an application writes a document via KV and immediately searches for it via SQL++. Query results might not yet include the new document due to **index update lag**, even though `findById` can already read it.

Depending on requirements, the Template provides scan consistency options. For example, when the index must catch up before executing the query:

```java
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query query = Query.query(
    QueryCriteria.where("status").is("CONFIRMED")
);

List<OrderDocument> found = couchbaseTemplate
    .findByQuery(OrderDocument.class)
    .withConsistency(QueryScanConsistency.REQUEST_PLUS)
    .inScope("commerce")
    .inCollection("orders")
    .matching(query)
    .all();
```

`REQUEST_PLUS` waits for the index to catch up with mutations prior to the query, which can increase latency. Choose the consistency level based on business requirements and measure actual performance.

**Order in the API chain matters for Java typing:** some methods return narrower fluent interfaces. Therefore, if a chain includes both `withConsistency(...)` and `inScope(...).inCollection(...)`, place the consistency option **before** selecting the collection as shown in the example, rather than assuming every method can be called in any order.

## 7. Combining Scope/Collection Selection with TTL and Durability

Collection selection also works alongside write options such as expiry (TTL) and durability.

For example, saving a trial document with a 2-hour expiration:

```java
import java.time.Duration;

OrderDocument trial =
    new OrderDocument("order::trial-1", "customer::42", "PENDING");

OrderDocument saved = couchbaseTemplate
    .upsertById(OrderDocument.class)
    .withExpiry(Duration.ofHours(2))
    .inScope("commerce")
    .inCollection("orders")
    .one(trial);
```

For applications requiring a higher durability level on writes, the API also allows specifying it:

```java
import com.couchbase.client.java.durability.DurabilityLevel;

OrderDocument saved = couchbaseTemplate
    .upsertById(OrderDocument.class)
    .withDurability(DurabilityLevel.MAJORITY)
    .inScope("commerce")
    .inCollection("orders")
    .one(order);
```

Meaning of each option:

| API | What It Selects | What It Does Not Guarantee |
| --- | --- | --- |
| `inScope()` | Target scope | Does not create the scope or migrate data. |
| `inCollection()` | Target collection | Does not create the collection or indexes. |
| `withExpiry()` | Document expiration for supported operations | Does not set a bucket-wide TTL policy. |
| `withDurability()` | Durability confirmation requirement for the mutation | Does not create a multi-document transaction. |

Be aware of expiry limits enforced by the bucket/collection/server and durability support requirements in your runtime environment. For CAS, use `@Version` mapping with appropriate update operations or APIs supporting version checks; do not treat unversioned upserts as protection against concurrent overwrites.

## 8. Using ReactiveCouchbaseTemplate in the Same Way

Spring Data Couchbase provides a reactive Template for non-blocking Reactor processing flows. Selecting scope/collection still uses `inScope()` and `inCollection()`; the main difference lies in the return types.

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ReactiveOrderStore {

    private final ReactiveCouchbaseTemplate template;

    public ReactiveOrderStore(ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    public Mono<OrderDocument> find(String id) {
        return template
            .findById(OrderDocument.class)
            .inScope("commerce")
            .inCollection("orders")
            .one(id);
    }

    public Mono<OrderDocument> save(OrderDocument order) {
        return template
            .upsertById(OrderDocument.class)
            .inScope("commerce")
            .inCollection("orders")
            .one(order);
    }

    public Flux<OrderDocument> findAllConfirmed() {
        Query query = Query.query(
            QueryCriteria.where("status").is("CONFIRMED")
        );

        return template
            .findByQuery(OrderDocument.class)
            .inScope("commerce")
            .inCollection("orders")
            .matching(query)
            .all();
    }
}
```

The snippet above uses `Query` and `QueryCriteria` imported just as in the previous query example.

- `Mono<OrderDocument>` represents at most one entity.
- `Flux<OrderDocument>` represents a stream of multiple entities.
- Executing reactive operations is tied to Reactor's subscription mechanism; merely creating a publisher does not mean a write has been executed.
- Do not call `block()` inside an application's reactive pipeline just to obtain familiar synchronous types, unless at a clearly designed synchronous boundary.

Reactive helps model asynchronous processing, but it does not reduce query cost or replace index creation. With the same `inScope`/`inCollection`, reactive and imperative applications target the exact same keyspace.

## 9. Precedence of the Fluent API Over Annotations and Configuration

An application may declare scope/collection in multiple places simultaneously. According to Spring Data Couchbase documentation, higher-precedence mechanisms override lower ones:

| Precedence | Scope/Collection Selection Location |
| --- | --- |
| 1 – highest | `inScope()` / `inCollection()` on a Template fluent operation. |
| 2 | `withScope()` / `withCollection()` on a supported Template or repository. |
| 3 | Annotation on a repository method. |
| 4 | Annotation on a repository interface. |
| 5 | Annotation on an entity. |
| 6 – baseline | Application configuration, such as `getScopeName()`. |

Example entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;
    // Other fields and getters/setters omitted.
}
```

Even though the entity defaults to `commerce.orders`, the following statement still reads from `archive.orders_history`:

```java
OrderDocument history = couchbaseTemplate
    .findById(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .one("order::1001");
```

The reason is that the selection in the **operation's fluent API** has higher precedence than the entity annotations.

When multiple declaration sources exist, determine the effective keyspace for **each operation**, rather than inspecting only the bucket config or annotations and concluding every call reads from the same place.

### Can You Specify Only Scope or Only Collection?

The API allows some operations to call only `inScope(...)` or only `inCollection(...)` to override part of the target. However, the remaining value comes from effective mapping/configuration, which can easily produce an invalid pair.

For example, if an entity maps to the `orders` collection, calling only `inScope("archive")` makes sense only if the `archive` scope actually contains an `orders` collection. If the archive collection is named `orders_history`, it is safer and clearer to declare both:

```java
.inScope("archive")
.inCollection("orders_history")
```

## 10. Practical Scenario: Reading Active vs. Historical Data

A service returns active orders by ID, yet needs to look up archived records when a customer inspects old orders. Both collections share the `OrderDocument` structure.

```java
public OrderDocument loadCurrent(String id) {
    return couchbaseTemplate
        .findById(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .one(id);
}

public OrderDocument loadArchived(String id) {
    return couchbaseTemplate
        .findById(OrderDocument.class)
        .inScope("archive")
        .inCollection("orders_history")
        .one(id);
}
```

When the two datasets are clearly separated like this:

- The active-order read flow does not need to switch repositories or create new entity classes.
- The archival flow can use the history collection with its own indexes and permissions.
- Documents sharing the same key across both locations are handled independently.

However, if business logic requires **moving** an order from current to archive, merely calling `inScope`/`inCollection` on the new operation is insufficient. You must implement copying/migration, validate data, and handle concurrent updates; where atomicity across multiple documents is required, evaluate transaction APIs and Couchbase's support conditions.

### Avoid Passing Scope/Collection Directly from Untrusted Input

Never allow HTTP clients to pass arbitrary scope and collection names directly into `inScope(userInput)` and `inCollection(userInput)`. Instead, use an application-allowed set of values—for example, `CURRENT` mapping to `commerce.orders`, `ARCHIVED` mapping to `archive.orders_history`—and grant least-privilege permissions to the service account.

Template flexibility must be paired with access restrictions and appropriate logging, especially in multi-tenant systems.

## 11. Common Errors and How to Fix Them

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `findById` returns no data, yet the Console shows the key. | Wrong scope or collection selected. | Compare the full `bucket.scope.collection` of the document and the code. |
| Collection/scope not found error occurs. | Resource not created, misspelled name, or invalid scope/collection pair. | Check bucket structure and permissions on Couchbase Server. |
| `findById` works, `findByQuery` reports an index error. | No index exists on the actually selected collection. | Check the keyspace in SQL++ and create an appropriate index. |
| Immediately after `upsertById`, SQL++ query does not see the document. | Index has not caught up with the mutation. | Check KV by ID and the query's scan consistency. |
| Writing to the history collection does not update the active collection. | The two collections store independent documents. | Design synchronization/migration according to business requirements. |
| Compilation fails when calling `withExpiry` after `inCollection`. | The fluent API returns narrower interfaces depending on call order. | Place `withExpiry` before `inScope`/`inCollection` and check the Javadoc. |
| Fluent API uses the right collection but throws a permission error. | Account lacks permissions on that keyspace. | Inspect RBAC at the bucket/scope/collection level. |
| Reactive method returns `Mono` without performing the write. | Publisher was never subscribed to in the execution flow. | Check the Reactor chain and where the subscriber triggers it. |
| Changing entity annotations leaves Template commands querying the old scope. | The operation's fluent API overrides annotations. | Inspect `inScope`/`inCollection` directly at the call site. |

For systematic troubleshooting, follow these steps:

1. Identify the bucket of the injected `CouchbaseTemplate`.
2. Record the scope and collection chosen in the fluent chain.
3. Check annotations/baseline configuration if either was not directly specified.
4. Use KV by ID to confirm whether the document exists in the expected keyspace.
5. Inspect the Query Service, indexes, and permissions if the error originates from `findByQuery`.
6. Verify TTL, CAS, transactions, or consistency if the error involves data state.

## 12. Practice Exercises

Given the structure:

```text
shop
├── commerce
│   ├── orders
│   └── customers
└── archive
    └── orders_history
```

The `OrderDocument` entity has `@Scope("commerce")` and `@Collection("orders")`. Determine the target of the following operations:

**Question 1**

```java
couchbaseTemplate.findById(OrderDocument.class)
    .one("order::1001");
```

**Answer:** `shop.commerce.orders`, because there is no override on the Template and the entity declares the scope/collection.

**Question 2**

```java
couchbaseTemplate.findById(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .one("order::1001");
```

**Answer:** `shop.archive.orders_history`, because the operation's fluent API takes precedence over entity annotations.

**Question 3**

```java
couchbaseTemplate.upsertById(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .one(order);
```

**Question:** Does the statement above automatically move the old document out of `commerce.orders`?

**Answer:** No. Upserting into the new collection does not delete or synchronize the corresponding document in the old collection.

**Question 4**

```java
couchbaseTemplate.findByQuery(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .matching(Query.query(
        QueryCriteria.where("status").is("CONFIRMED")))
    .all();
```

**Question:** Is the index `ix_orders_status` on `commerce.orders` sufficient?

**Answer:** No. The query targets `archive.orders_history`, so an appropriate index on the history collection (or another index qualifying for that query) is required.

**Question 5**

The application needs to perform a reactive write to `commerce.orders`. How must the following call be used?

```java
Mono<OrderDocument> result = reactiveCouchbaseTemplate
    .upsertById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one(order);
```

**Answer:** `result` is a Reactor publisher. It must be wired into a reactive pipeline and subscribed to by the appropriate runtime/caller; simply constructing the publisher does not confirm that the write has completed.

## Key Takeaways

- **`inScope()` and `inCollection()`** select the actual location for each fluent Template operation.
- Use `findById`/`upsertById` for key-based KV access; use `findByQuery` for filtering via SQL++ with appropriate indexes.
- The Template fluent API has higher precedence than entity annotations and baseline configuration. If switching scopes, verify the corresponding collection.
- Combine `withExpiry()`, `withDurability()`, and `withConsistency()` according to the API return types and method ordering.
- Reactive Template uses the same scope/collection selection pattern, but returns `Mono`/`Flux` and follows subscription semantics.
- Selecting a collection does not automatically create resources, migrate documents, or replace permission, consistency, CAS, or transaction policies.

## References

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): fluent API model, KV operations, and SQL++ queries.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): scope/collection selection and precedence order.
- [Spring Data Couchbase — CouchbaseTemplate Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/CouchbaseTemplate.html): fluent operations of the Template.
- [Spring Data Couchbase — Query Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/query/Query.html): constructing `Query` conditions and scan consistency.
- [Spring Data Couchbase — QueryCriteria Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/query/QueryCriteria.html): API for building query criteria.
