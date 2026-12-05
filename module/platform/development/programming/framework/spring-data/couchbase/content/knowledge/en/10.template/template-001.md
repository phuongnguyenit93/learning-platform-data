# CouchbaseTemplate and the CouchbaseOperations Interface

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `CouchbaseOperations` and `CouchbaseTemplate` in the Spring Data Couchbase data access layer.
2. Choose between key-value (KV) operations by document ID or SQL++ queries by condition; distinguish `insert`, `upsert`, `replace`, and `save`.
3. Write a service class using the fluent API to manipulate documents and understand how entities, scopes, and collections are mapped.
4. Decide when indexes, scan consistency, CAS/`@Version`, TTL, durability, and the reactive API are needed.

> **Context:** In the `SPRING_DATA_COUCHBASE` module, the data access layer needs to coordinate document mapping, repositories, `CouchbaseTemplate`, and SQL++; while understanding bucket/scope/collection design, indexes, TTL, CAS, transactions, and the reactive model to ensure performance, consistency, and operability. The **Template** chapter focuses on controlling data operations at a lower level than repositories.

## 1. Why Do We Need Template When We Already Have Repository?

`CouchbaseRepository<OrderDocument, String>` is suitable when performing simple CRUD operations or queries that can be clearly expressed via method names. However, sometimes you need to explicitly control durability, TTL, scope/collection, the type of KV command, dynamic query conditions, or partial document updates.

Spring Data Couchbase provides two related components:

- **`CouchbaseOperations`**: an interface abstracting Couchbase access operations in synchronous (*imperative*) applications. Services should depend on this interface to make replacement or testing easier.
- **`CouchbaseTemplate`**: the implementation class of `CouchbaseOperations`; it converts between Java entities and JSON documents, coordinates operations with the Couchbase SDK, and serves as the foundation for repositories.
- **`ReactiveCouchbaseOperations` / `ReactiveCouchbaseTemplate`**: the reactive variant using `Mono` and `Flux`, intended for asynchronous, non-blocking processing flows.

`CouchbaseTemplate` is not a bucket, a collection, or a SQL table. It is an application-side data access class managed by Spring as a bean.

```mermaid
flowchart TD
    A["Controller / Application Service"] --> B["Repository or CouchbaseOperations"]
    B --> C["CouchbaseTemplate"]
    C --> D["Entity Mapping / Converter"]
    C --> E["Couchbase Java SDK"]
    D --> E
    E --> F["Couchbase: Bucket → Scope → Collection"]
    E --> G["KV Service / Query Service"]
```

| Need | Tool to Consider | Reason |
| --- | --- | --- |
| Common CRUD, fixed queries, convention-based pagination | `CouchbaseRepository` | Less boilerplate code, clearly expresses data semantics |
| Read/write by ID, custom expiry and durability | `CouchbaseOperations` | Fluent API for each operation |
| Dynamic filter conditions using Spring Query API | `CouchbaseOperations.findByQuery` | Construct `Query`/`QueryCriteria` directly in the service |
| SQL++ queries or specific SDK features beyond Template | Couchbase Java SDK | Finer-grained control; requires manual management of mapping and corresponding options |
| Non-blocking I/O flows with Reactor | `ReactiveCouchbaseOperations` | Returns publishers and integrates with WebFlux/reactive pipelines |

## 2. Preparing the Connection and Data Structure

The running example is an order processing service for an online store:

- Bucket: `appdata`.
- Scope: `commerce`.
- Collection: `orders`.
- Document ID: `order::1001`, `order::1002`, ...
- JSON fields: `customerId`, `status`, `totalVnd`.

With Spring Boot, the application needs the `spring-boot-starter-data-couchbase` dependency and corresponding connection configuration. Example configuration for a test environment:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: app_user
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata
```

The password is read from an environment variable; the user `app_user` must have appropriate permissions on the bucket/collection. Before running the example, pre-create the `appdata` bucket and the following objects via Couchbase Query Workbench or an appropriate admin tool:

```sql
CREATE SCOPE `appdata`.`commerce`;
CREATE COLLECTION `appdata`.`commerce`.`orders`;

-- Index supporting queries by customerId and status in later sections.
CREATE INDEX `idx_orders_customer_status`
ON `appdata`.`commerce`.`orders`(customerId, status);
```

The scope/collection creation statements only run once when preparing the environment; do not put them in the HTTP request handling flow. If the objects already exist, skip the corresponding creation steps.

### Mapping an Entity to a Document

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String status;

    @Field
    private long totalVnd;

    @Version
    private Long version;

    public OrderDocument() {
    }

    public OrderDocument(
            String id, String customerId, String status, long totalVnd) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.totalVnd = totalVnd;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) { this.totalVnd = totalVnd; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

Meaning of the annotations:

- `@Document` marks the class as mappable to a JSON document.
- `@Scope` and `@Collection` select the storage location for the document within the configured bucket.
- `@Id` identifies the document key managed by Couchbase in metadata; the ID is not merely a JSON field.
- `@Field` identifies a property to be mapped; the JSON field name can be changed with `@Field("other_name")`.
- `@Version` holds the **CAS** (compare-and-swap) of the document to support optimistic locking. This value is not an application-managed auto-incrementing version counter and must not be modified manually.

> **Note on data types:** Use the smallest appropriate integer type or `BigDecimal`/the monetary representation agreed upon in the system. In this example, `totalVnd` uses `long` because the stored unit is whole VND and it is solely meant to illustrate Template.

## 3. Fluent API: Choosing the Operation Type Before Execution

Unlike calling a single `save` method for every situation, the fluent API expresses a chain of decisions:

```text
operations
  .<operation>(EntityClass.class)
  .inScope("...")         // if overriding the configured scope
  .inCollection("...")    // if overriding the configured collection
  .with...(...)           // options supported by that operation
  .one(...) / .all()      // execute
```

Some common operations:

| Fluent API | Semantics | Couchbase Service |
| --- | --- | --- |
| `findById(T.class).one(id)` | Retrieve a document by ID | KV |
| `existsById(T.class).one(id)` | Check whether an ID exists | KV |
| `insertById(T.class).one(entity)` | Create a new document only; fails if ID already exists | KV |
| `upsertById(T.class).one(entity)` | Create new or overwrite document with the same ID | KV |
| `replaceById(T.class).one(entity)` | Replace an existing document; fails if ID does not exist | KV |
| `removeById(T.class).one(id)` | Delete by ID | KV |
| `findByQuery(T.class).matching(query).all()` | Filter a set of documents by condition | Query Service (SQL++) |
| `mutateInById(T.class)...one(entity)` | Modify selected JSON paths | KV / sub-document |

**Two easily confused distinctions:**

1. `insert` and `upsert` differ on existence conditions: if creating a new order and an ID accidentally collides, `insert` detects the error, whereas `upsert` may overwrite it.
2. `save(entity)` is a convenience method whose behavior depends on the `@Version` state and transaction context: for an entity with `@Version` that has no CAS yet, it typically performs `insert`; with an existing CAS, it performs `replace` for concurrency control; for an entity without version outside a transaction, it is typically `upsert`. Therefore, when you need to guarantee an ID will not be overwritten, explicitly choose `insertById`.

## 4. Building a Service Class with CouchbaseOperations

Use constructor injection to depend on the interface. The following example uses the entity from section 2:

```java
import java.util.List;
import java.util.NoSuchElementException;

import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.stereotype.Service;

@Service
public class OrderDocumentService {

    private final CouchbaseOperations operations;

    public OrderDocumentService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    // Insert guarantees not silently overwriting an existing order.
    public OrderDocument create(OrderDocument order) {
        return operations.insertById(OrderDocument.class).one(order);
    }

    // KV access by ID, does not require a SQL++ index.
    public OrderDocument findById(String id) {
        return operations.findById(OrderDocument.class).one(id);
    }

    // @Version captures CAS from the read; save uses CAS to prevent lost updates.
    public OrderDocument changeStatus(String id, String newStatus) {
        OrderDocument current =
                operations.findById(OrderDocument.class).one(id);

        if (current == null) {
            throw new NoSuchElementException("Order not found: " + id);
        }

        current.setStatus(newStatus);
        return operations.save(current);
    }

    // Requires an appropriate index because it executes via SQL++.
    public List<OrderDocument> findPaidByCustomer(String customerId) {
        Query query = Query.query(
                QueryCriteria.where("customerId").is(customerId)
                        .and("status").is("PAID"))
                .limit(50);

        return operations.findByQuery(OrderDocument.class)
                .matching(query)
                .all();
    }

    public void deleteById(String id) {
        operations.removeById(OrderDocument.class).one(id);
    }
}
```

Example service invocation:

```java
OrderDocument saved = service.create(
        new OrderDocument("order::1001", "customer::42", "NEW", 350_000L));

OrderDocument loaded = service.findById(saved.getId());
OrderDocument paid = service.changeStatus(saved.getId(), "PAID");
List<OrderDocument> orders = service.findPaidByCustomer("customer::42");
```

To read and verify the actual state after each command, you need a running Couchbase Server, an authorized bucket/collection, and the index from section 2 in the `ONLINE` state. Depending on the situation, `findById` may not find a document: do not assume you will always receive a valid entity. For business logic requiring existence, translate it to a `404` or an appropriate application exception at the API boundary.

### Selecting Scope and Collection Per Operation

When you need to access a different collection from the annotation or configuration, you can specify it explicitly via the fluent API:

```java
OrderDocument archived = operations
        .findById(OrderDocument.class)
        .inScope("archive")
        .inCollection("orders")
        .one("order::1001");
```

This example **can only run** when the `archive` scope and `orders` collection actually exist, have read permissions, and contain the corresponding document. In multi-tenant applications, you must control the set of allowed scopes/collections to prevent HTTP input data from arbitrarily specifying storage locations.

The location declaration precedence order is generally: `inScope()/inCollection()` options on each fluent operation, followed by appropriate configuration/annotations at the repository, entity, and global configuration levels. Check the precedence rules for the specific Spring Data version in use when combining multiple configuration sources.

## 5. How Do KV and SQL++ Differ?

A `findById` command directly accesses the document by key in the exact collection. It typically has low latency and **does not require a secondary index**. Conversely, `findByQuery` queries multiple documents via the Query Service, usually compiled into SQL++ (formerly called N1QL), so an index matching the filter and sort conditions must be designed.

Conceptual SQL++ equivalent of the `findPaidByCustomer` query (omitting metadata conditions that Spring Data may automatically add):

```sql
SELECT o.*
FROM `appdata`.`commerce`.`orders` AS o
WHERE o.customerId = "customer::42"
  AND o.status = "PAID"
LIMIT 50;
```

Differences to remember:

- `QueryCriteria` queries operate on property names via Spring Data's mapping mechanism; avoid concatenating user input into SQL++ strings.
- For Spring Data-generated queries, an entity type discriminator condition (such as a `_class`-style metadata field) may be added. You must inspect the actual query and use `EXPLAIN` to ensure an appropriate index is used.
- The index declared above on `(customerId, status)` is a starting example and does not guarantee optimal performance for all queries. If filters, sorting, and document sets change, you need to measure latency and inspect the query plan.
- Document modifications via KV may not immediately appear in SQL++ query results due to index update latency. This differs from reading the document directly by ID.

### Scan Consistency

If business logic requires a SQL++ query to see writes indexed up to the moment the query starts, you can request a stronger scan consistency level:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

List<OrderDocument> freshView = operations
        .findByQuery(OrderDocument.class)
        .consistentWith(QueryScanConsistency.REQUEST_PLUS)
        .matching(Query.query(
                QueryCriteria.where("customerId").is("customer::42")))
        .all();
```

`REQUEST_PLUS` instructs the Query Service to wait for the index to catch up with relevant mutations before executing; this can increase latency and does not replace transactions or a consistent snapshot across an entire business operation sequence. If you only need a specific ID, reading via KV is usually simpler and more appropriate.

## 6. Write Controls: CAS, Durability, TTL

### 6.1. CAS and Preventing Lost Updates

Suppose two tasks concurrently read order version A:

1. Task 1 reads the document with CAS A.
2. Task 2 also reads the document with CAS A.
3. Task 1 changes `status` and `save` succeeds; CAS becomes B.
4. Task 2 attempts to `save` the entity holding CAS A; Couchbase detects the stale CAS and Spring Data may throw `OptimisticLockingFailureException`.

`@Version` helps prevent a later update from silently overwriting an earlier change in an entity read–modify–write flow. Conflict handling should return an appropriate message or re-read the fresh data, recompute the business logic, and then retry the **entire** operation sequence a bounded number of times. Do not simply retry the write command with stale state.

Note: an `upsertById` command does not inherently mean "only update if CAS is unchanged". Choose `save`/`replace` and manage version/CAS properly according to the API used; for sub-document operations, explicit CAS options may be required.

### 6.2. Durability: Waiting for Higher Write Durability When Needed

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

OrderDocument durableOrder = operations
        .insertById(OrderDocument.class)
        .withDurability(DurabilityLevel.MAJORITY)
        .one(new OrderDocument(
                "order::1002", "customer::42", "NEW", 199_000L));
```

`MAJORITY` requires a majority of Data Service nodes to acknowledge the write according to Couchbase durability levels. Increasing durability can increase write latency; this choice should align with business requirements, cluster topology, and fault tolerance needs. You can set a default on the `@Document` annotation or override it only for critical operations.

### 6.3. TTL: Document Time-to-Live

TTL is appropriate for temporary sessions, tokens, or expirable cache data, but typically should **not** be applied arbitrarily to orders or records that must be retained.

You can set TTL directly on an entity meant for temporary data:

```java
@Document(expiry = 1800)  // 1,800 seconds = 30 minutes
public class TemporaryDocument {
    @Id
    private String id;
    // Remaining fields...
}
```

Or control expiration at write time using the fluent API for the appropriate entity type:

```java
operations.insertById(TemporaryDocument.class)
        .withExpiry(java.time.Duration.ofMinutes(30))
        .one(temporaryDocument);
```

These are two alternative ways for illustration: `TemporaryDocument` and the `temporaryDocument` variable need to be defined in the application. When combining TTL on annotations, options on fluent operations, and bucket default settings, check the actual precedence rules, expiry refresh behavior, and data retention policies.

## 7. Sub-document and Transactions: When Are Additional Mechanisms Needed?

If you only update a few fields of a large JSON document, `mutateInById` can reduce network payload size and process changes within the same document atomically:

```java
OrderDocument partial = new OrderDocument();
partial.setId("order::1001");
partial.setStatus("SHIPPED");

operations.mutateInById(OrderDocument.class)
        .withUpsertPaths("status")
        .one(partial);
```

The command above uses the exact JSON path `status`. It does not mean all business rules are protected; when concurrent tasks modify the document, evaluate using CAS with sub-document operations or incorporating checks into the appropriate workflow. Do not confuse the atomicity of **a single sub-document command** with **multi-document** atomicity.

For example, transferring money between two wallets or updating an order alongside inventory may require Couchbase Transactions. Two consecutive Template calls do **not** form a multi-document transaction by default. When using transactions, follow the transaction API and configuration requirements of the deployed Spring Data Couchbase/Couchbase Server version, while handling retries and ambiguous commit results per SDK recommendations.

## 8. ReactiveCouchbaseTemplate: Same Concepts, Different Execution Model

In Reactor/WebFlux applications, `ReactiveCouchbaseOperations` enables composing non-blocking operations:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import reactor.core.publisher.Mono;

public class ReactiveOrderReader {
    private final ReactiveCouchbaseOperations operations;

    public ReactiveOrderReader(ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Mono<OrderDocument> find(String id) {
        return operations.findById(OrderDocument.class).one(id);
    }
}
```

With the reactive API, calling a method returning `Mono` only builds the pipeline; the operation executes when there is a subscriber. Avoid calling `block()` inside non-blocking processing threads. Also, do not assume that two subscriptions will reuse a single I/O result if the pipeline does not yet have an appropriate sharing or caching mechanism.

Do not choose reactive solely expecting every query to be faster. Its primary benefit is the ability to handle many concurrent I/O tasks with fewer blocked threads; consider the overall application architecture, resources, and operational observability tools.

## 9. Common Errors and How to Diagnose Them

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| `findById` returns nothing even though JSON exists in Couchbase | Wrong ID, bucket, scope, collection, or permissions | Print the selected context, verify exact byte-for-byte key and access permissions |
| `findByQuery` reports missing index or is slow | Missing secondary index, index not `ONLINE`, wide scan query plan | Create/adjust index for WHERE/ORDER BY; run `EXPLAIN` |
| Just wrote via KV but SQL++ does not see the data yet | Asynchronous index updates | Choose `REQUEST_PLUS` for queries that require it; consider KV when ID is known |
| Write fails with `OptimisticLockingFailureException` | CAS changed due to concurrent operation | Re-read, re-apply valid changes, perform bounded retry |
| Duplicate ID creation causes data loss | Used `upsert` when creating new records was intended | Use `insertById` and handle the ID-already-exists error |
| Document disappears on its own | TTL on entity, operation, or bucket | Check expiry policy and mutation timestamp |
| Write latency increases | High durability, network, cluster, or overloaded index/workload | Measure p95/p99, determine required durability level, monitor nodes |
| Service using `CouchbaseTemplate` is hard to mock | Direct dependency on the implementation class | Inject `CouchbaseOperations`, test via integration tests when real behavior is needed |

**Operations checklist:** Monitor KV and SQL++ latencies separately; CAS error/retry counts; index wait times; timeouts and durability; `EXPLAIN` plans for critical queries. When handling errors, prefer using Spring's `DataAccessException` hierarchy to classify business errors versus transient connection failures. Avoid logging passwords or full payloads containing sensitive data.

## 10. Recommended Hands-On Practice

In a Spring Boot project connected to Couchbase, perform these steps in order:

1. Create `appdata.commerce.orders` and an index on `customerId`, `status`. Verify the index is `ONLINE`.
2. Use `insertById` to create `order::1001`, then try creating the same ID again. Note the difference compared to `upsertById`.
3. Use `findById` to retrieve the order, update its status with `save`, then filter `PAID` orders using `findByQuery`.
4. Run two tasks that read the same document before both write to it; observe how `@Version` prevents lost updates via a CAS conflict error.
5. Compare default query scan consistency and `REQUEST_PLUS` in a test that writes via KV and immediately queries via SQL++, while measuring latency and observing the query plan.
6. Create a temporary document type with a short TTL to observe expiry. Use test data only.

**Self-check criteria:** Explain why reading by ID does not require an index, when `insert` is safer than `upsert`, why `@Version` is not an auto-incrementing version counter, and why two consecutive Template commands do not automatically become a transaction.

## Official Documentation for Further Reference

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html).
- [Javadoc — CouchbaseOperations](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/CouchbaseOperations.html).
- [Javadoc — QueryCriteria](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/QueryCriteria.html).

> The code snippets use the modern fluent API style of Spring Data Couchbase. When integrating into a project, cross-reference the Javadoc for your exact locked dependency version, actual bucket/scope/collection names, and Couchbase permissions.
