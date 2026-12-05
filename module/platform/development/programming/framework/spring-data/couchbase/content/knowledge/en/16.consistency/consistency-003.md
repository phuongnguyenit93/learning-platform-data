# Configuring @ScanConsistency for Repositories in Spring Data Couchbase

## 1. Lesson Objectives

In **Spring Data Couchbase**, a Repository can provide both operations that **read by document ID** and methods that **query via SQL++ by JSON fields**. These two access paths do not use the same data-lookup mechanism: reading by ID typically goes through the **Key–Value (KV)** service, while querying by field typically relies on a **secondary index**. Because the index is updated from data changes, a default query may not yet see a mutation that just completed.

The **`@ScanConsistency`** annotation lets you configure the freshness required for **queries executed by the Repository**. The key syntax is:

~~~java
@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
~~~

Here, `ScanConsistency` belongs to Spring Data Couchbase Repository, while `QueryScanConsistency` is an enum from the Couchbase Java SDK. Simply placing the annotation is not enough for a properly consistent system: developers must also know which operations actually go through SQL++, which index is scanned, and the cost of waiting for the index.

This lesson belongs to the **Consistency** chapter of the **SPRING_DATA_COUCHBASE** module. After completing it, you will be able to:

- Import the right `@ScanConsistency` annotation and use its `query` attribute.
- Choose `NOT_BOUNDED` or `REQUEST_PLUS` for **individual repository queries** based on business requirements.
- Explain why placing the annotation on `findById` does not turn KV into SQL++.
- Know when you can configure it on a method, repository type, or `@Document(queryScanConsistency = ...)` entity, along with the trade-offs of broader scopes.
- Combine this configuration with SQL++ indexes, bucket/scope/collection, `@Query`, synchronous Repositories, and Reactive Repositories.
- Build integration tests that **do not assume the index always lags**, observe latency, and handle other reasons a query returns no rows.
- Distinguish scan consistency from CAS, TTL, durability, transactions, and Search/Analytics consistency.

## 2. Opening Problem: Order Saved, Yet Repository Search Does Not Find It

Suppose an ordering application writes documents into:

~~~text
Bucket: shop
Scope: sales
Collection: orders
Document ID: order::o-1001
~~~

Illustrative JSON body:

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 350000
}
~~~

A service calls these two methods right after creating an order:

~~~java
OrderDocument saved = orders.save(order);

Optional<OrderDocument> detail =
        orders.findById(saved.getId());

List<OrderDocument> history =
        orders.findByCustomerId("c-1001");
~~~

- `findById` knows the **metadata key** and typically uses KV; no secondary index on `customerId` is needed.
- `findByCustomerId` searches a **set of documents by JSON field**, typically generating SQL++ and using a secondary index.
- If the SQL++ query runs with the default `NOT_BOUNDED` scan consistency, the index may not have finished updating for `save`'s mutation, so `history` may not yet contain the new Order.

~~~mermaid
flowchart TB
    SAVE["repository.save(order)"] --> DATA[("Data Service: document written")]
    DATA --> KV["findById: KV by ID"]
    DATA --> STREAM["Mutation streamed to Index Service"]
    STREAM --> INDEX[("Secondary index")]
    INDEX --> SQL["findByCustomerId: SQL++"]
    KV --> NEW["Can read newly written document"]
    SQL --> STALE["May miss mutation if index lags"]
~~~

**There is no rule saying `NOT_BOUNDED` always returns stale data.** On an idle cluster, the index may catch up right before the first query. The issue is that the application **does not ask** the Query Service to wait until the index is fresh enough.

## 3. Two Scan Consistency Modes to Master

| Property | `NOT_BOUNDED` | `REQUEST_PLUS` |
| --- | --- | --- |
| Principle | Does not actively wait for the index to reach a new request mutation bound before scanning | Waits for relevant indexes to catch up to the consistency bound when the query starts |
| Result right after insert | May miss newly inserted document | Has basis to see mutations completed before the request bound if query is valid and index is active |
| Result right after update/delete | May be affected by an index that has not caught up | Index must catch up to the required bound before scanning |
| Index wait time | Usually lower | Can increase when the Index Service is lagging |
| Suitable situations | Lists/reports tolerating brief delay | Field queries required to reflect writes acknowledged before the request |
| Creates missing indexes? | No | No |
| Prevents lost updates? | No | No |
| Creates a transaction? | No | No |

**`REQUEST_PLUS` is not "reading everything under a global lock"**. It places a constraint on **index progress for the query**, does not block new mutations after the query starts, and does not create a fixed historical snapshot.

On the other hand, `NOT_BOUNDED` never demands returning stale data; it merely **does not guarantee the index waits**. Therefore tests should not assert that a `NOT_BOUNDED` query must miss a document.

### 3.1. Illustrative timeline

~~~text
T0: Save new Order -> KV write acknowledged
T1: KV get(key) -> sees Order
T2: Index on customerId has not reflected mutation yet
T3: Query NOT_BOUNDED -> may miss Order
T4: Query REQUEST_PLUS -> waits for index to reach query bound
T5: Index catches up with mutation
T6: Query REQUEST_PLUS -> results matching query condition
~~~

If after T0 the document is modified or deleted, the query at T6 may reflect the latest version; `REQUEST_PLUS` does not force returning a fixed `CREATED` state from T0.

## 4. @ScanConsistency: Import Package, Attributes, and Annotation Scope

Here is the distinction between the **Spring Data annotation** and the **SDK option**:

~~~java
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;
~~~

Spring Data Couchbase publishes the annotation in package:

~~~text
org.springframework.data.couchbase.repository.ScanConsistency
~~~

The annotation can be placed on a **method**, **annotation type**, or **type** per the API, with attributes:

| Attribute | Type | Default | Purpose |
| --- | --- | --- | --- |
| `query` | `QueryScanConsistency` | `NOT_BOUNDED` | Scan consistency level for **SQL++/Query Service** |
| `analytics` | `AnalyticsScanConsistency` | `NOT_BOUNDED` | Consistency level for the **Analytics** API, not regular SQL++ |

To configure **repository SQL++**, you must use `query`:

~~~java
@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
~~~

Do not confuse it with a non-existent annotation in a JPA package or invented syntax such as:

~~~java
// WRONG: Not the @ScanConsistency syntax illustrated here.
@ScanConsistency(value = "REQUEST_PLUS")
~~~

You do not need to configure `analytics` if your business logic only queries SQL++ via Repository. **Search/FTS** uses its own Search index and consistency mechanism; it is not automatically affected by the `query` attribute of this annotation.

### 4.1. Why use the Java SDK's enum?

Spring Data Couchbase builds on the Couchbase Java SDK. On the SQL++ path, the framework passes query requests and appropriate options down to the client SDK. Using the `com.couchbase.client.java.query.QueryScanConsistency` enum avoids inventing string policy conventions that do not match the API names.

### 4.2. Version verification

Examples in this lesson use the API style of modern Spring Data Couchbase lines with Java SDK 3.x. When implementing, verify the exact matrix of **Java – Spring Boot – Spring Data Couchbase – Couchbase Java SDK – Couchbase Server** versions to ensure they actually support the annotations, operations, and mappings you use. Do not manually override the SDK version outside Spring Boot's BOM just to fix an import error without checking compatibility.

## 5. Preparing the Entity and Connection for Illustration

Gradle example in Spring Boot:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
~~~

Illustrative connection configuration:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: YOUR_COUCHBASE_USERNAME
    password: YOUR_COUCHBASE_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

Replace placeholders with credentials via secrets/environment variables; do not commit real usernames/passwords into repository code. The bucket/scope/collection and an account with appropriate permissions must be created beforehand. Configuring the bucket **does not automatically select `sales.orders`**; you must map the scope and collection on the entity according to your version.

Entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String status;

    @Field
    private String createdAt;

    @Field
    private long totalVnd;

    @Version
    private Long version;

    public OrderDocument() {}

    public OrderDocument(String id, String customerId,
                         String status, String createdAt,
                         long totalVnd) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.createdAt = createdAt;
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

    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String createdAt) {
        this.createdAt = createdAt;
    }

    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) {
        this.totalVnd = totalVnd;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
~~~

Explanation:

- `@Id` represents the metadata document key, e.g., `order::o-1001`.
- `@Field` maps Java properties to JSON.
- `@Version` supports optimistic locking via CAS; **not directly related to scan consistency**.
- `createdAt` is stored in JSON in UTC ISO 8601 format in this example; reliable sorting requires consistent storage across all documents.
- Spring Data may store a type discriminator such as `_class` depending on mapping; generated queries and indexes should be checked against the actual JSON.

## 6. Putting @ScanConsistency on a Derived Query

This is the recommended starting point: **mark only the queries that require a fresh index**, rather than enabling it broadly for every use case.

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    // Query by field; if not overridden, usually NOT_BOUNDED.
    List<OrderDocument> findByCustomerId(String customerId);

    // For screens that must see acknowledged writes.
    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

In this example:

- `findByCustomerId` uses a derived query on `customerId` and typically receives the default consistency.
- `findByCustomerIdAndStatus` requests `REQUEST_PLUS` when executed as a SQL++ query; it still requires an index satisfying the predicates.
- `findById` from `CouchbaseRepository` remains a key-based operation in normal cases, not a SQL++ query.
- The annotation does not create a transaction, modify JSON, or adjust the durability of a `save` call.

### 6.1. Choosing methods by business meaning

Method names should reflect not only fields but also intent:

~~~java
@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
List<OrderDocument> findByCustomerIdAndStatus(
        String customerId, String status);
~~~

If only one endpoint requires a stronger-consistency query, you can separate interfaces or custom repositories so not every query with the same `customerId` has to wait on the index. Avoid adding multiple near-identical methods without documenting why their consistency differs; this is a business and SLO decision that should be documented.

### 6.2. Should you put @ScanConsistency on findById?

Do not treat that as a way to "make `findById` fresher". With a Repository, `findById` typically uses **KV**, so the scan consistency of a **SQL++ index** is not the mechanism governing that call's freshness. The annotation does not turn a KV get into an index query.

Instead of:

~~~java
// Not helpful for freshening a normal KV get:
@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
Optional<OrderDocument> findById(String id);
~~~

identify the proper **read path**. If you know the ID of the document just written, reading KV by key or using the entity returned by `save` is usually simpler. In environments with replica reads, caches, or cross-cluster replication, examine the freshness of each path separately.

## 7. Annotating an Inherited findAll Method

An easily overlooked point: custom derived queries are not the only ones that can generate SQL++. An operation like `findAll()` may need to query the entire set of documents by type and index.

Spring Data Couchbase documentation describes how to **override an inherited method** to add the annotation. Example repository based on `CrudRepository`:

~~~java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;

public interface OrderFindAllRepository
        extends CrudRepository<OrderDocument, String> {

    @Override
    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    Iterable<OrderDocument> findAll();
}
~~~

This illustrates **the technique** of adding the annotation to an inherited repository query, not a recommendation to expose an unbounded `findAll()` on a production endpoint.

**Warning:** Returning all Orders can cause massive scans and data transfers; high consistency **does not** replace `WHERE`, `LIMIT`, pagination, or well-designed indexes. If your project uses a base repository providing a different return type (e.g., `List<T>` instead of `Iterable<T>`), override using a signature/return type compatible with your exact version.

## 8. Configuring on Repository Type and @Document

The annotation has `@Target(TYPE)`, so the API allows placing it on a repository type:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;

@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
public interface FreshOrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerId(String customerId);
}
~~~

However, consider the **broad scope**:

- All SQL++ queries belonging to the Repository may have to wait for the index even if not every endpoint needs that freshness.
- KV methods by ID do not become queries simply because the annotation is on the type.
- When using inheritance, meta-annotations, or different entity configurations, verify annotation resolution and precedence in your running version via integration tests.

Spring Data Couchbase also offers an attribute on `@Document` to configure a type-level default:

~~~java
import org.springframework.data.couchbase.core.mapping.Document;
import com.couchbase.client.java.query.QueryScanConsistency;

@Document(queryScanConsistency =
        QueryScanConsistency.REQUEST_PLUS)
public class InventoryDocument {
    // Entity mapping and fields...
}
~~~

In supported versions, `queryScanConsistency` is an **alias** for the `query` attribute in `@ScanConsistency`. This is a broad-scope option: queries for the entity may use the declared consistency level, depending on the Spring Data operation and active metadata.

**Management guideline:** prefer declaring it **on the method** when the requirement belongs to one use case; use an entity/repository-wide policy when all related queries truly share the same freshness SLO. Do not assume an exact precedence order among method annotations, repository type, entity annotations, and runtime options without checking your version and testing conflict scenarios.

## 9. @ScanConsistency with Manual SQL++ @Query

A Repository can use `@Query` to define SQL++ instead of only derived queries. In that case, if the method runs via the Query Service and is supported by Spring Data as a repository query, scan consistency can be configured similarly.

Structural example:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;

public interface OrderQueryRepository
        extends CouchbaseRepository<OrderDocument, String> {

    @Query("#{#n1ql.selectEntity} WHERE " +
           "#{#n1ql.filter} AND customerId = $1")
    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<OrderDocument> findOrdersForCustomer(String customerId);
}
~~~

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` help Spring Data build a query with the metadata needed for entity mapping/type filtering per configuration. The `$1` parameter in the illustration is one way of positional parameter binding supported by Spring Data depending on version; verify the generated SQL++ and results with your exact library stack.

**Never write**:

~~~java
// Unsafe: concatenating user input into SQL++.
String sql = "SELECT * FROM orders WHERE customerId = '"
        + customerId + "'";
~~~

Query parameter binding prevents injection and separates values from statement structure. `@ScanConsistency` only controls index freshness; it does not make query string concatenation safe.

### 9.1. When should you avoid @Query?

If `findByCustomerIdAndStatus` clearly expresses the condition, a derived query is usually easier to maintain. `@Query` is useful when specific queries or projections are needed; you do not need `@Query` just to attach `@ScanConsistency`.

## 10. Create Secondary Indexes Before Verifying Consistency

In the Order example, suppose a query needs to filter by `customerId` and `status`, then sort by date:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

A starter index:

~~~sql
CREATE INDEX ix_orders_customer_status_date
ON `shop`.`sales`.`orders`(customerId, status, createdAt DESC);
~~~

Keep in mind:

1. This index is an **initial design example**. Queries generated from a Repository may add conditions on the `_class` discriminator and projections needing CAS/metadata; inspect the actual plan.
2. `@ScanConsistency(query = REQUEST_PLUS)` **does not create indexes**. Queries lacking an index may error or run slowly depending on the plan.
3. `ORDER BY`, `LIMIT`, and projections affect query cost. Requiring a fresh index will not fix a query that scans too many rows.
4. If datetime data is stored as strings, standardize on UTC/ISO 8601 so comparisons/sorting remain meaningful.
5. The runtime account needs proper read/Query permissions; index administration privileges should be separated from application credentials where possible.

Use `EXPLAIN` to analyze the query:

~~~sql
EXPLAIN
SELECT META(o).id AS documentId, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = "c-1001"
  AND o.status = "CREATED"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

If the query does not use the right index or performs wide sorts/fetches, improve the query plan before blaming performance on `REQUEST_PLUS`.

## 11. Choosing by Use Case: Keeping Consistency a Product Decision

| Situation | Document ID already available? | Access path | Usually suitable policy |
| --- | --- | --- | --- |
| Show newly created Order on confirmation page | Yes | Saved entity or KV `findById` | No need for `@ScanConsistency` just to read one ID |
| Order history must immediately contain newly saved order | Do not know all list IDs | SQL++ by `customerId` | Consider `REQUEST_PLUS` for that query method |
| Summary report updated periodically | No | SQL++/aggregate | `NOT_BOUNDED` if SLA allows |
| Find orders by status after confirmation step | Field query | SQL++ | `REQUEST_PLUS` if changes before query bound must be seen |
| Attempt to confirm an Order while two people edit concurrently | Have Order ID | KV read + CAS/conditional write | CAS, do not use scan consistency as a substitute |
| Check if email is unique before creation | By email | Query assists UX, write needs its own guard | Fresher query is still insufficient to guarantee uniqueness |
| List sessions for administration | Field query | SQL++ | Policy per SLA |
| Decide whether a session is still valid for auth | Have session token/key | KV + expiry/revocation | Do not use a lagging index query as the sole source |

If the user just created an order, **immediately returning the saved representation and Order ID** often avoids an expensive extra query. Only request `REQUEST_PLUS` for lists when UX or business logic genuinely requires it.

### 11.1. Distinguish "written" from "must appear in LIMIT"

Even when the index is completely fresh, an Order may not appear in a `LIMIT 20` result because there are newer Orders, because of tenant/status filters, or because `ORDER BY` behaves differently than expected. Do not treat a missing row as proof that `@ScanConsistency` is broken before checking query semantics.

## 12. Synchronous Service: Read-Your-Write Done Right

Suppose the Repository has an annotated method:

~~~java
@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
List<OrderDocument> findByCustomerIdAndStatus(
        String customerId, String status);
~~~

Service:

~~~java
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {

    private final OrderRepository orders;

    public OrderReadService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderDocument createOrder(OrderDocument newOrder) {
        return orders.save(newOrder);
    }

    public OrderDocument getByKey(String orderId) {
        return orders.findById(orderId)
                .orElseThrow();
    }

    public List<OrderDocument> latestCreatedForCustomer(
            String customerId) {
        return orders.findByCustomerIdAndStatus(
                customerId, "CREATED");
    }
}
~~~

Here `createOrder` simply saves a document. To build the HTTP response, the service should return the saved ID/entity; do not force a list query just to verify whether the write succeeded. If the UI requires a fresher list, `latestCreatedForCustomer` calls the method with explicit consistency.

**Important:** `@ScanConsistency` does not make the application automatically guarantee every read-after-write across another cluster, replicas, or caches. It sets a policy on the corresponding SQL++ query; replication/caching layers must be evaluated separately.

## 13. Reactive Repository Can Also Use @ScanConsistency

In reactive Spring Data Couchbase, the Repository returns `Mono` or `Flux`, yet the Query Service and secondary indexes still share the same freshness semantics as synchronous SQL++ queries.

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;
import reactor.core.publisher.Flux;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    Flux<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

Service:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ReactiveOrderReadService {
    private final ReactiveOrderRepository orders;

    public ReactiveOrderReadService(ReactiveOrderRepository orders) {
        this.orders = orders;
    }

    public Mono<OrderDocument> get(String orderId) {
        return orders.findById(orderId);
    }

    public Flux<OrderDocument> createdForCustomer(
            String customerId) {
        return orders.findByCustomerIdAndStatus(
                customerId, "CREATED");
    }
}
~~~

- `Flux<OrderDocument>` is a 0..n stream of results; pagination/limits are still needed when history has many documents.
- `@ScanConsistency` does not make a query faster simply because it returns `Flux`.
- `REQUEST_PLUS` can make the Publisher wait longer on the index before emitting rows; configure appropriate timeouts and monitoring.
- Do not call `block()` on the WebFlux event loop and do not manually call `subscribe()` inside a service while dropping errors.
- A pipeline that creates an Order and then queries a list must use `flatMap`/`thenMany` to enforce subscription/operation ordering; do not create two independent Publishers and expect the query to always run after the mutation.

Example:

~~~java
public Flux<OrderDocument> saveThenQuery(
        OrderDocument order) {

    return orders.save(order)
            .thenMany(orders.findByCustomerIdAndStatus(
                    order.getCustomerId(), "CREATED"));
}
~~~

The `findByCustomerIdAndStatus` method has `REQUEST_PLUS`; `thenMany` chains the query after `save` completes. This illustrates the read flow and does **not** replace transactions or idempotency for order creation.

## 14. What If You Use CouchbaseTemplate or the SDK Instead of Repository?

### 14.1. CouchbaseTemplate

`CouchbaseTemplate` offers a Spring Data-level query API. In versions that have `Query.scanConsistency(...)`, you can set the policy on the query object:

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.query.Query;

// Pseudocode for building the query:
// Query query = Query.query(criteria...)
//         .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
// template.findByQuery(OrderDocument.class).matching(query).all();
~~~

This is a **suggestive pattern**, not standalone compilable Java: you must choose criteria, mapping type/keyspace, and methods compatible with your Spring Data version. For fluent operations, some APIs also offer `withConsistency(...)`. Do not assume all Template methods share identical signatures.

### 14.2. Couchbase Java SDK

SDK queries can set the option directly:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public class OrderSqlppGateway {
    private final Cluster cluster;

    public OrderSqlppGateway(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult listFresh(String customerId) {
        String sql = """
                SELECT META(o).id AS documentId,
                       o.customerId, o.status
                FROM `shop`.`sales`.`orders` AS o
                WHERE o.customerId = $customerId
                """;

        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS);

        return cluster.query(sql, options);
    }
}
~~~

The SDK is suitable when you need options not conveniently exposed by Repository/Template. However, the SDK returns raw rows/`JsonObject` and **does not automatically run all Spring Data entity converters**. If the system needs full mapping with `@Version`, discriminator fields, or custom converters, design a compatible mechanism.

**Do not call `Cluster.connect` per request**; let Spring manage and reuse the client connection.

### 14.3. Do not confuse mutation-based consistency with @ScanConsistency

The Java SDK can also support freshness by **mutation state/token** (`consistentWith` / `at_plus` mechanism), letting a query wait specifically for observed mutations. `@ScanConsistency(query = REQUEST_PLUS)` is a **request-bound** policy and does not take a dynamic mutation token as an annotation value. If you need token-based consistency for a specialized flow, check the Template/SDK API in your version and design how to pass the token/state.

## 15. @ScanConsistency Does Not Solve CAS, Transactions, or Durability

A brief comparison table:

| Requirement | Appropriate mechanism | Role of @ScanConsistency |
| --- | --- | --- |
| Just saved Order, query by `customerId` must see data up to query bound | `REQUEST_PLUS` for SQL++ query | Has direct effect |
| Read the exact Order by ID just saved | KV by ID | Usually unnecessary |
| Two staff members change Order status concurrently | `@Version` / CAS | Does not prevent lost updates |
| Creating Order and deducting inventory must be atomic | Appropriate Couchbase transaction or compensating workflow | Does not create a transaction |
| Writing Order must meet desired durability | Durability options | Does not change write acknowledgment |
| Session auto-expires | TTL/expiry metadata | Does not set TTL |
| Reading from replica or another cluster | Replica/replication semantics | Does not control freshness of every read path |
| Full-text search with ranking | Separate Search index/API | Does not automatically adjust Search consistency |

### 15.1. CAS

`@Version` in Spring Data Couchbase can use CAS metadata to detect competing mutations:

~~~text
A reads Order, CAS=C1
B reads Order, CAS=C1
A saves -> succeeds, CAS=C2
B saves with C1 -> optimistic locking conflict
~~~

Enabling `REQUEST_PLUS` on a find-by-status method does **not** make B's write safer. Conflicts must be detected/resolved on the write path itself.

### 15.2. Transactions

If Order and Inventory are two documents that must succeed/fail together, calling `save` twice does not automatically ensure atomicity. A transaction must be executed through an API/transaction manager compatible with your version and encompassing the boundaries of all operations. `@ScanConsistency` only speaks to query index freshness; it does not define commit or rollback boundaries.

### 15.3. TTL

Sessions have TTL, whereas a JSON field `expiresAt` does not automatically cause Couchbase to expire a document. Expiry is metadata/configuration; index queries may lag in reflecting mutations/expiry. Never use a potentially stale query as the sole authority deciding whether a user is still logged in.

### 15.4. Durability

Durability requires durable persistence/replication confirmation when a mutation succeeds; `REQUEST_PLUS` requires the index to catch up with mutations to serve a query. A system may need both, but they do not substitute for one another.

## 16. Performance Impact: Trade-offs of Annotating Too Broadly

Suppose 100% of an application's Order-listing APIs are annotated with `REQUEST_PLUS`, whereas only 10% of requests require seeing mutations just written. When the Index Service has a backlog, **even requests that do not need high freshness** may wait on the index, raising p95/p99 latency and timeouts.

~~~text
Total SQL++ time may include:
  - HTTP/SDK request and network
  - Wait for index to reach required consistency
  - Index scan
  - Fetch, filter, sort, projection
  - Transfer rows back to application
~~~

Metrics to observe:

| Metric | Meaning |
| --- | --- |
| Query p50/p95/p99 | How much are users impacted under load? |
| Query timeouts and cancellations | Is index waiting exceeding the request budget? |
| Index mutation backlog/lag | How well is the Index Service keeping up with the Data Service? |
| Query plan/scan/fetch/sort | Are there bottlenecks outside consistency? |
| KV latency | Is the issue on the key-based read path instead? |
| JVM threads/heap, SDK metrics | Is the sync/reactive pipeline hitting resource bottlenecks? |
| REQUEST_PLUS ratio per endpoint | Is it applied only where needed or too broadly? |

### 16.1. Setting timeouts with proper boundaries

If a `REQUEST_PLUS` query must wait for the index to catch up while an HTTP request only budgets 200 ms, queries can time out frequently as load rises. Coordinate SDK query timeout, HTTP timeout, retry policy, and cluster sizing. Do not blindly retry a list endpoint if each retry triggers another index wait while the backend is already overloaded.

### 16.2. Optimization in the right order

1. Verify the query has the correct keyspace and semantics.
2. Prepare efficient secondary indexes; run `EXPLAIN`.
3. Add pagination/result limits.
4. Choose `@ScanConsistency` only where freshness SLAs demand it.
5. Re-measure under write load, comparing freshness/latency/error rate.
6. Evaluate UX adjustments: the confirmation page can return the saved Order instead of querying a list.

## 17. Testing @ScanConsistency with Integration Tests

**Index freshness cannot be verified by mocking the Repository alone.** You need a Couchbase Server or equivalent test environment, the exact bucket/scope/collection, online secondary indexes, and Spring Boot Test dependencies.

### 17.1. A non-flaky verification method

1. Create a test Order with a random ID and customerId.
2. Write the Order via Repository or SDK, confirming `save` succeeds.
3. Read `findById` by key to confirm the source data exists.
4. Call the `NOT_BOUNDED` derived query and record the result, **without requiring it to miss the row**.
5. Call the derived query annotated with `@ScanConsistency(query = REQUEST_PLUS)` using matching fields and verify the Order appears provided there are no competing mutations and it is not excluded by `LIMIT`.
6. Delete test data, check error paths, and repeat under background write load.
7. Measure p95/p99 and timeouts of both policies under representative workload.

Do not write tests like:

~~~text
save(Order)
assert !repositoryNotBoundedQuery.contains(Order)  // Flawed mindset!
~~~

The index can catch up very fast. `NOT_BOUNDED` **permits** returning an unrefreshed index state; it does not force it to be stale.

### 17.2. Testing a Spring Boot repository with the annotation

Suppose the application already has `OrderRepository` from section 6 and injects it successfully:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderScanConsistencyIT {

    @Autowired
    private OrderRepository orders;

    @Test
    void annotatedMethodSeesPreviouslySavedOrder() {
        String id = "order::it-" + UUID.randomUUID();
        String customerId = "customer-it-" + UUID.randomUUID();

        OrderDocument order = new OrderDocument(
                id, customerId, "CREATED",
                Instant.now().toString(), 150000L);

        boolean saved = false;
        try {
            OrderDocument inserted = orders.save(order);
            saved = true;

            assertEquals(id,
                    orders.findById(inserted.getId())
                            .orElseThrow().getId());

            assertTrue(
                    orders.findByCustomerIdAndStatus(
                            customerId, "CREATED")
                            .stream()
                            .anyMatch(row -> id.equals(row.getId()))
            );
        } finally {
            if (saved) {
                orders.deleteById(id);
            }
        }
    }
}
~~~

This is an **integration test template**, not a promise that it runs standalone without environment configuration:

- Collection `shop.sales.orders` must exist and entity mapping must be accurate.
- Indexes on `customerId`/`status` must be active, including type/discriminator fields if the generated query requires them.
- `OrderDocument` needs constructors/getters as in section 5.
- If `save` times out with an uncertain outcome, cleanup relying on the `saved` flag is insufficient to guarantee removing all fixtures; real suites need a safe independent cleanup strategy.
- When tests use random data with no concurrent mutations, asserting the Order exists is a good check for `REQUEST_PLUS`.
- To confirm **the annotation was actually applied**, inspect query configuration/SDK tracing alongside the test result. Immediate appearance could happen naturally as the index catches up, even without the annotation.

**Do not run this test against production**. Isolate it in a dedicated environment to avoid deleting or exposing real data.

### 17.3. Distinguishing behavior verification from configuration verification

A post-write query returning the expected row **does not by itself prove** that `@ScanConsistency` was passed to SQL++ `QueryOptions`: the index may have been fresh enough even with `NOT_BOUNDED`. To verify configuration, inspect traces/query request metadata via SDK/Query Service observability or a dedicated integration test for annotation resolution on your exact version.

Therefore, collect **two kinds of evidence**:

- **Behavior:** The query sees mutations prior to the request bound when required and without competing changes.
- **Configuration:** The annotated method genuinely drives the corresponding scan consistency.

## 18. Common Configuration Mistakes

| Symptom | Possible cause | Direction to resolve |
| --- | --- | --- |
| Cannot import `@ScanConsistency` | Wrong package, wrong Spring Data version | Use `org.springframework.data.couchbase.repository.ScanConsistency` and check BOM |
| Enum not found | Wrong import or mismatched SDK version | Use `com.couchbase.client.java.query.QueryScanConsistency` |
| Placing annotation on `findById` shows no difference | Call uses KV, does not scan an index | Do not use scan consistency to tune KV |
| Annotated query still misses rows | Filter, `LIMIT`, wrong keyspace, concurrent update, or annotation not applied | Inspect generated query, source data, tracing |
| `REQUEST_PLUS` query times out | Index backlog, index not online, or timeout too low | Check Index Service, timeouts, and query plan |
| Index exists yet query is slow | Unsuitable index, heavy sort/fetch | `EXPLAIN`, projection, pagination |
| Annotation on type slows down many queries | Policy scope too broad | Move down to methods needing high consistency |
| Using `@ScanConsistency(value=...)` | Wrong annotation attribute | Use `query = QueryScanConsistency.REQUEST_PLUS` |
| Thinking annotation protects concurrent writes to one doc | Confusing scan consistency with CAS | Use `@Version`/CAS, handle conflicts |
| Thinking Search index also follows REQUEST_PLUS | Search has a different consistency API | Check Search Service separately |
| Default test insists on seeing a stale row | Non-deterministic race timing | Do not assert mandatory staleness; observe index lag |
| Duplicate Order created after retry | Check-then-insert, missing idempotency | Guard on the write path; do not treat query index as uniqueness constraint |

### 18.1. Debugging workflow when annotation is present yet behavior looks wrong

~~~mermaid
flowchart TD
    A["Query misses Order after write"] --> B{"Order ID already known?"}
    B -->|Yes| C["Read KV by key to confirm source"]
    B -->|No| D["Check keyspace / filter"]
    C --> D
    D --> E{"Index online and EXPLAIN correct?"}
    E -->|No| F["Fix index/query plan"]
    E -->|Yes| G{"Does method run SQL++ via annotation?"}
    G -->|Unsure| H["Check trace/version/annotation resolution"]
    G -->|Yes| I["Check REQUEST_PLUS, timeout, and concurrent mutations"]
    I --> J["Measure p95/p99 and verify business contract"]
~~~

Do not just add `REQUEST_PLUS` and consider the issue solved. A row can be filtered out by a mismatched `WHERE`, tenant filter, or sort/limit even when the index is completely up to date.

## 19. Self-Check Questions

**1. Which import is correct for the repository configuration annotation?**

`org.springframework.data.couchbase.repository.ScanConsistency`; SQL++ enum values come from `com.couchbase.client.java.query.QueryScanConsistency`.

**2. How do you enable REQUEST_PLUS for a derived method?**

~~~java
@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
List<OrderDocument> findByCustomerId(String customerId);
~~~

**3. Why does findById usually not need the annotation?**

Because reading by a known ID typically uses KV; scan consistency is an **index waiting policy for SQL++ queries**.

**4. Does NOT_BOUNDED always return stale documents?**

No. It simply does not require waiting for the index to catch up to a new request bound; the index may have already caught up.

**5. Does REQUEST_PLUS prevent two people from overwriting an Order?**

No. You need optimistic locking via CAS/`@Version` or appropriate conditional writes.

**6. What are the pros and cons of placing the annotation on the repository type?**

Less repetitive configuration when all queries need the same policy, but it can force queries that do not need freshness to wait on the index; apply according to SLOs and test.

**7. When do you use `@Document(queryScanConsistency = ...)`?**

When you want an entity-level default policy in supported versions, while understanding it has broad scope and checking precedence with other annotations/options.

**8. Why is a test asserting "NOT_BOUNDED must not see the row just saved" flawed?**

Because the index can update very rapidly, making an assumption of mandatory lag flaky.

**9. Does REQUEST_PLUS give a query an index automatically?**

No. Suitable secondary indexes and query plans are still required.

**10. Why does reactive not change the consistency choice?**

Reactive changes how I/O and `Flux`/`Mono` results are orchestrated; the Query Service and Index Service still require the corresponding data policy.

## 20. Pre-Project Checklist

- [ ] Confirmed the method actually uses SQL++ rather than KV?
- [ ] Imported `ScanConsistency` and `QueryScanConsistency` properly?
- [ ] Each method has a freshness SLO, rather than enabling REQUEST_PLUS out of habit?
- [ ] Annotation scope (method/type/entity) is appropriate and does not unintentionally affect other queries?
- [ ] Document mapping targets the right bucket/scope/collection; ID is metadata?
- [ ] Secondary indexes are accurate, online, and verified with `EXPLAIN`?
- [ ] Generated queries/`@Query` have proper filters, projections, and bindings?
- [ ] Queries use `LIMIT`/pagination for potentially large results; no unbounded loads?
- [ ] Timeouts factor in index wait time? Measured p95/p99 and error rates?
- [ ] Not relying on query indexes to guarantee uniqueness or write contention safety?
- [ ] CAS, TTL, durability, and transactions designed independently?
- [ ] Reactive pipelines are non-blocking and avoid misplaced manual subscribes?
- [ ] Integration tests verify read-after-write without forcing NOT_BOUNDED to always be stale?
- [ ] Verified annotation application in your exact version stack via logs/traces/tests?
- [ ] Index lag metrics in place to diagnose real incidents?

## 21. Official Documentation for API Reference

The sources below help verify signatures and capabilities for the version you use; prefer the page matching your exact version instead of copying code across multiple SDK generations:

- [Spring Data Couchbase — Repositories, Querying with consistency section](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html)
- [`@ScanConsistency` — Java API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/ScanConsistency.html)
- [`@Document` — Java API, queryScanConsistency attribute](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/Document.html)
- [Spring Data Couchbase Query — scanConsistency API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/Query.html)

## 22. Conclusion

**`@ScanConsistency` is the declarative way to set scan consistency for repository queries in Spring Data Couchbase**, commonly used to switch a SQL++ query with high freshness requirements from `NOT_BOUNDED` to `REQUEST_PLUS`. The key syntax is `@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)`, using the right Spring Data package and Couchbase SDK enum.

Prefer **method-level configuration** when only specific endpoints need to read recently written mutations, confirm whether the query uses a secondary index, prepare solid indexes, and measure index-wait cost. For documents whose key is already known, KV reads are usually simpler; for transactions, CAS, TTL, or durability, use dedicated mechanisms. Combining the right annotation, query plan, testing, and observability ensures the Couchbase access layer meets freshness SLAs without unnecessary latency.
