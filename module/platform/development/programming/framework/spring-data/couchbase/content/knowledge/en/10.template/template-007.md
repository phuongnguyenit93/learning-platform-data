# Specifying Scope, Collection, Timeouts, and Operation Options

## Learning Objectives

After this lesson, you will be able to:

1. Explain Couchbase's **bucket → scope → collection → document ID** hierarchy and how Spring Data chooses where to access data.
2. Distinguish an entity's default location configuration from overriding `inScope(…)` and `inCollection(…)` on a fluent operation of `CouchbaseOperations`.
3. Configure application-level timeouts and select per-operation timeouts using the appropriate Couchbase SDK APIs, while recognizing the boundaries of each fluent builder.
4. Choose options appropriate to each operation type: expiry/TTL, durability, query consistency, and CAS control.
5. Properly handle timeouts, non-existent collection errors, wrong permissions, stale indexes, and write conflicts when building the data access layer.
6. Make sound performance and consistency decisions across KV, SQL++, repositories, Template, and the reactive API.

**Context:** The `SPRING_DATA_COUCHBASE` module targets the Couchbase data access layer with Spring Data through document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries. In the **Template** chapter, it is essential to clearly understand how to specify bucket/scope/collection, indexes, TTL, CAS, transactions, and the reactive API to fine-tune each access and operate the system safely.

## 1. What Does a Couchbase Operation Need to Know?

Suppose an application manages orders in bucket `appdata`, scope `commerce`, and collection `orders`. When a service reads a document, it not only passes the ID but also needs to know **where that ID resides**:

```text
Cluster
└── Bucket: appdata
    ├── Scope: commerce
    │   ├── Collection: orders
    │   │   ├── order::1001
    │   │   └── order::1002
    │   └── Collection: carts
    │       └── cart::44
    └── Scope: archive
        └── Collection: orders
            └── order::1001
```

Two documents can exist with the same ID `order::1001` in `commerce.orders` and `archive.orders`; they are **two distinct documents in two different collections**.

A fluent call typically answers four groups of questions:

| Decision Group | Question | Example |
| --- | --- | --- |
| **Operation + entity** | Read, write, delete, or query which entity? | `findById(OrderDocument.class)` |
| **Location** | Which scope and collection? | `inScope("commerce").inCollection("orders")` |
| **Operation policy** | Does it need TTL, durability, scan consistency, or a custom timeout? | `withExpiry(…)` or `withDurability(…)` |
| **Execution** | Retrieve by key or return a result set? | `one("order::1001")` or `matching(query).all()` |

```mermaid
flowchart TD
    A["Application service"] --> B["CouchbaseOperations"]
    B --> C["Select operation and entity type"]
    C --> D["Locate scope / collection"]
    D --> E["Select options supported by the operation"]
    E --> F["Terminal: one(...) or all()"]
    F --> G{"Access path"}
    G --> H["KV Service: ID"]
    G --> I["Query Service: SQL++ and index"]
    H --> J["Bucket / Scope / Collection"]
    I --> J
```

Some options belong to **connection and SDK configuration**, some to **write operations**, and some to **SQL++**. Do not assume every builder exposes the exact same methods. For example, `withExpiry` applies to write operations that support expiry; `withConsistency` is for index-based queries; scan consistency is not an option on KV `findById`.

## 2. Selecting Bucket, Scope, and Collection at the Right Level

### 2.1. Bucket Is Configured at the Connection Layer

In a standard Spring Boot application, the bucket is usually chosen via configuration:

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

The values above are examples for a development environment. Never commit real passwords to a repository; grant least-privilege access to the application user. Bucket configuration lives at the Spring Boot/Couchbase client factory level; do **not** express it by adding `.inBucket("…")` to an arbitrary fluent operation assuming such a method exists.

If the system uses multiple buckets, design separate beans/templates/client factories or an appropriate routing mechanism, and check the capabilities of your Spring Data version. Do not mix bucket selection with switching scope/collection inside one service without establishing clear data boundaries.

### 2.2. Scope and Collection Represent Data Grouping

A scope is a namespace within a bucket; a collection holds the actual documents. Spring Data can read default scope/collection from entity annotations:

```java
package com.example.orders;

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
    public void setStatus(String status) {
        this.status = status;
    }

    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) {
        this.totalVnd = totalVnd;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }
}
```

Here:

- `@Document` marks an entity mapped to a JSON document.
- `@Scope("commerce")` and `@Collection("orders")` indicate the default location.
- `@Id` is the **document key**, not necessarily present inside the JSON as a regular field.
- `@Version` maps Couchbase's **CAS** to support optimistic locking on operations that check CAS. CAS is not an application-incremented version counter.

If scope/collection are omitted on the entity, Spring Data uses the default configuration or repository/template-level settings depending on the current version; Couchbase Server has `_default` scope and `_default` collection. Do not assume every collection named `orders` belongs to `_default` without verifying the mapping.

## 3. inScope() and inCollection(): Overriding Location for One Call

With the entity above, reading from the default location:

```java
import org.springframework.data.couchbase.core.CouchbaseOperations;

OrderDocument order = operations
        .findById(OrderDocument.class)
        .one("order::1001");
```

When reading an archived copy in another scope:

```java
OrderDocument archived = operations
        .findById(OrderDocument.class)
        .inScope("archive")
        .inCollection("orders")
        .one("order::1001");
```

Chain breakdown:

1. `findById(OrderDocument.class)` selects the KV operation and result mapping.
2. `inScope("archive")` overrides the default scope for **this read only**.
3. `inCollection("orders")` selects the collection within the chosen scope.
4. `one("order::1001")` executes the read by document ID.

These options do not modify annotations, do not mutate the Template bean, and do not cause subsequent calls to switch to `archive`. If `archive.orders` does not exist or the account lacks permissions, the operation fails; having a document with the same ID in `commerce.orders` does not grant access to `archive.orders`.

### 3.1. When Should Overrides Be Used?

| Situation | Recommendation | Reason |
| --- | --- | --- |
| All orders reside in `commerce.orders` | Use default `@Scope`/`@Collection` | Readable, avoids repeating string names |
| An admin feature reads orders moved to `archive.orders` | Use `inScope`/`inCollection` explicitly at the callsite | Makes overriding the default clearly visible |
| Multiple tenants have separate collections | Use a verified tenant → collection mapping | Prevents accessing wrong data or crossing tenant boundaries |
| A module always works with one dedicated collection | Configure consistently at entity or data access layer | Reduces risk of each service specifying differently |
| Must switch to a different bucket | Design separate client factories/templates architecturally | Scope/collection overrides do not change the bucket |

### 3.2. Example Writing to Another Collection

When saving an archived order using the same entity type and a compatible schema:

```java
OrderDocument archivedSnapshot = new OrderDocument(
        "order::1001", "customer::42", "ARCHIVED", 350_000L);

OrderDocument stored = operations
        .upsertById(OrderDocument.class)
        .inScope("archive")
        .inCollection("orders")
        .one(archivedSnapshot);
```

**Note:** `upsertById` can overwrite a document with a colliding key in the target collection. Saving the archive copy and deleting the active record are **two separate operations**, and do not automatically form a cross-collection transaction. If moving data must be atomic, design Couchbase Transactions and appropriate reconciliation/recovery steps.

### 3.3. Never Accept Arbitrary Collection Names from Clients

Risky example:

```java
// Do NOT pass collection names supplied directly by the HTTP client.
operations.findById(OrderDocument.class)
        .inScope(scopeFromRequest)
        .inCollection(collectionFromRequest)
        .one(orderId);
```

A caller could specify a storage location belonging to a different tenant. Even if Couchbase enforces RBAC, the application must still map the tenant from the security context to an allowed scope/collection. Maintain an allowlist or resolver controlled by the data layer rather than trusting raw input.

## 4. Timeouts: Understanding Timeouts Before Setting Values

**Timeout** is the client-side time limit allocated to an operation, such as a KV read or a SQL++ execution. There is no single timeout for every access path and every architectural layer.

```text
HTTP request (API / reverse proxy deadline)
  └── Application service
      ├── Spring Data Couchbase operations
      │   └── Couchbase Java SDK
      │       ├── KV timeout: get / insert / upsert / replace / remove
      │       └── Query timeout: SQL++ via Query Service
      └── Retry / validation / business processing
```

Distinguish clearly:

- **KV timeout:** expected limit for ID-based operations on the Data Service.
- **Query timeout:** expected limit for SQL++ queries, which may include planning, index scanning, sorting, and streaming results.
- **HTTP/API deadline:** the entire request may involve multiple Couchbase commands, business logic, and external service calls.
- **Server or infrastructure timeouts:** may impose limits independently of the client. Increasing a timeout in one layer does not automatically raise timeouts in other layers.

For instance, if a service runs a SQL++ query followed by a KV command, and each has a 3-second timeout, total latency is not automatically capped at 3 seconds. Conversely, a 2-second HTTP timeout may expire before the Query Service finishes.

### 4.1. Setting Defaults in Spring Boot

Illustrative configuration for an environment needing fast KV while allowing SQL++ more time:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: app_user
    password: ${COUCHBASE_PASSWORD}
    env:
      timeouts:
        kv: 1500ms
        query: 8s
  data:
    couchbase:
      bucket-name: appdata
```

In Spring Boot versions supporting these properties, `spring.couchbase.env.timeouts.kv` and `spring.couchbase.env.timeouts.query` configure the default timeouts of the Couchbase Java SDK. Check the configuration metadata of your **exact Spring Boot version** when deploying; property names or configuration options can differ across versions.

The values in the example are illustrative only, **not a universal SLA recommendation**. They must come from measured latencies, p95/p99 percentiles, Couchbase cluster characteristics, load tolerance, and the request's latency budget.

### 4.2. Per-Operation Timeouts: Checking the Builder Contract

Some Spring Data Couchbase versions and fluent operation types provide dedicated request-tuning options; low-level SDK options may also be exposed through option-passing hooks. **Do not assume `withTimeout(Duration)` can be called on every branch** just because another builder supports it. Check the Javadoc for that exact operation in your project's locked library version.

When an operation requires a custom timeout and the Template path in use does not expose a clear way to express it, you can invoke the **Couchbase Java SDK** for that case. Example reading a raw document with a 750 ms timeout:

```java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.kv.GetOptions;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

public class RawOrderLookup {

    private final Cluster cluster;

    public RawOrderLookup(Cluster cluster) {
        this.cluster = cluster;
    }

    public JsonObject loadRawDocument(String id) {
        GetResult result = cluster
                .bucket("appdata")
                .scope("commerce")
                .collection("orders")
                .get(id, GetOptions.getOptions()
                        .timeout(Duration.ofMillis(750)));

        return result.contentAsObject();
    }
}
```

This example intentionally receives a `JsonObject` from the SDK. It does **not** automatically apply Spring Data entity converters, `@Document`, `@Version`, or custom mappings managed by `CouchbaseTemplate`. If you need to return `OrderDocument`, map the data per your rules or use Template with an appropriate timeout setup.

### 4.3. SQL++ Queries with Custom SDK Timeouts

```java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;

public class DirectOrderQuery {

    private final Cluster cluster;

    public DirectOrderQuery(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult findOrdersForCustomer(String customerId) {
        String statement = """
            SELECT META(o).id AS documentId,
                   o.customerId, o.status, o.totalVnd
            FROM `appdata`.`commerce`.`orders` AS o
            WHERE o.customerId = $customerId
            """;

        return cluster.query(
                statement,
                QueryOptions.queryOptions()
                        .parameters(JsonObject.create()
                                .put("customerId", customerId))
                        .timeout(Duration.ofSeconds(3)));
    }
}
```

In the Java example, the bucket, scope, and collection names are wrapped in backticks per SQL++ syntax. The corresponding FROM clause is:

```sql
FROM `appdata`.`commerce`.`orders` AS o
```

Here `$customerId` is a SQL++ parameter; do **not** concatenate user values directly into the statement. The SDK path gives control over `QueryOptions.timeout`, but requires handling JSON, mapping, and errors in the application layer. When using Spring Data, prefer the Template API if it meets requirements and drop down to the SDK only when low-level control is genuinely needed.

### 4.4. Choosing Timeouts Using a Latency Budget

Suppose a lookup API's target SLA is 400 ms at p95. An example budget breakdown:

| Component | Illustrative Target Budget |
| --- | --- |
| Validation, serialization, business processing | 40 ms |
| One KV read | 150 ms |
| Network, queueing, load variance, and overhead | 110 ms |
| Remaining safety margin | 100 ms |
| **Total** | **400 ms** |

This is a planning table, not measured metrics or a latency guarantee. Do not set a 10-second timeout on an operation and expect the API to always respond within 400 ms. On the other hand, too-low timeouts cut off valid requests during slight cluster load spikes.

For background jobs querying large volumes, deadlines can differ significantly from interactive APIs. Never arbitrarily raise every timeout to mask missing indexes, poor query plans, or an overloaded cluster.

## 5. Write-Specific Options: Expiry and Durability

### 5.1. TTL/Expiry

Suppose cart data should only live for 30 minutes:

```java
import java.time.Duration;

CartDocument saved = operations
        .insertById(CartDocument.class)
        .inScope("commerce")
        .inCollection("carts")
        .withExpiry(Duration.ofMinutes(30))
        .one(cart);
```

In this example, `CartDocument` and `cart` are the entity/instance from a cart management module; proper `@Document` mapping and ID must be defined when used. `withExpiry` sets expiration time in document metadata. It does not store an auto-generated `expiresAt` field inside the JSON.

You can also declare a default TTL on an appropriate entity:

```java
@Document(expiry = 1800)
@Scope("commerce")
@Collection("temporary_carts")
public class TemporaryCartDocument {
    @Id
    private String id;
    // Other temporary attributes...
}
```

TTL on the annotation expresses an entity-type default, whereas `withExpiry` is a per-write policy when supported by the operation. In real applications, check interactions among annotation expiry, operation values, bucket/collection maxTTL, and how TTL is preserved or reset on updates.

**Real-world scenario:** If a document expires between the service's read and `replace`, the replace command may report not-found. If retried using `upsert`, the application might recreate a record that the retention policy already expired; therefore, never automatically switch `replace` to `upsert` on error.

### 5.2. Durability

For critical orders, you can require the cluster to acknowledge a higher durability level upon creation:

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

OrderDocument created = operations
        .insertById(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .withDurability(DurabilityLevel.MAJORITY)
        .one(new OrderDocument(
                "order::1001", "customer::42", "NEW", 350_000L));
```

`MAJORITY` requires acknowledgment from a majority of active replicas per Couchbase's durability mechanism. This level alters the write acknowledgment condition; it does **not** turn a single command into a multi-document transaction, does not prevent lost-update overwrites, and does not force secondary indexes to immediately reflect the new mutation.

Durability has a cost: under heavy load or node failures, acknowledgment time can increase. Choose based on data durability requirements and measured SLAs instead of defaulting to the highest level for every cache document.

### 5.3. Options Only Make Sense on Compatible Operations

| Option Group | Example | Meaningful For |
| --- | --- | --- |
| Location | `inScope`, `inCollection` | Many KV and query operations |
| Time-to-live | `withExpiry(Duration)` | Write operations supporting expiry |
| Durability acknowledgment | `withDurability(DurabilityLevel)` | Mutation operations supporting durability |
| Query consistency | `withConsistency(QueryScanConsistency.REQUEST_PLUS)` | Query Service/SQL++, not KV reads by key |
| Conditional queries | `matching(Query)` | `findByQuery`, `removeByQuery`, and matching branches |
| SDK timeouts | `GetOptions.timeout(…)`, `QueryOptions.timeout(…)` | Corresponding SDK operation; each operation has its own options object |
| CAS/version | `@Version`, or corresponding SDK CAS option | Writes needing to verify the read version |
| Projection | API projection options | Reading a subset of fields if supported |

Do not copy the same fluent option chain blindly across all operations. Each builder interface has a specific contract described by the Java compiler and Javadoc.

## 6. Query Consistency: REQUEST_PLUS Is Only for the Query Service

A common diagnostic mistake is seeing the new value when reading by ID, while `findByQuery` by `status` or `customerId` does not see it yet. The cause may be asynchronous SQL++ index updates.

Example filtering paid orders:

```java
import java.util.List;

import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query query = Query.query(
        QueryCriteria.where("customerId").is("customer::42")
                .and("status").is("PAID"))
        .limit(50);

List<OrderDocument> paidOrders = operations
        .findByQuery(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .withConsistency(QueryScanConsistency.REQUEST_PLUS)
        .matching(query)
        .all();
```

`REQUEST_PLUS` asks the Query Service to wait until the index reaches the corresponding scan consistency before running the SQL++ query. This **can increase latency** and lead to timeouts if the index has a backlog; it does not guarantee a consistent snapshot across multiple independent queries.

There is no need to attach `withConsistency` to `findById`: reading by document ID uses KV and involves no secondary index scan step. If you just want to read a known key, prefer `findById(OrderDocument.class).one(id)`.

### Indexes Determine Performance

For the query above, an illustrative index:

```sql
CREATE INDEX `idx_orders_customer_status`
ON `appdata`.`commerce`.`orders`(customerId, status);
```

The index must be created on the exact collection accessed by the query. Creating an index on `archive.orders` does not give `commerce.orders` queries an index. Inspect `EXPLAIN`, index status, and the actual SQL++ generated by Spring Data. Spring Data may add entity-type metadata conditions such as `_class`, so index tuning must be measured against real queries.

## 7. CAS and Optimistic Locking Are Neither Timeouts Nor Durability

`CAS` (*compare-and-swap*) is a document metadata value that changes whenever the document undergoes a mutation. It helps answer: **"Is this document still the exact version I read?"**

Pattern for updating after a read:

```java
import java.util.NoSuchElementException;

public OrderDocument markPaid(String id) {
    OrderDocument current = operations
            .findById(OrderDocument.class)
            .one(id);

    if (current == null) {
        throw new NoSuchElementException(
                "Order not found: " + id);
    }

    current.setStatus("PAID");

    // @Version maps CAS: save uses optimistic locking when version is present.
    return operations.save(current);
}
```

The `OrderDocument` entity has `@Version` as shown in section 2. When another thread modifies the document between read and write, the CAS-checked operation can fail with optimistic locking. The service must decide to re-read, re-evaluate business rules, and perform a bounded retry.

Distinguishing the mechanisms:

- **CAS:** version condition of **one** document.
- **Durability:** write acknowledgment level from the cluster.
- **Scan consistency:** index catch-up level when running SQL++.
- **Timeout:** client time limit for waiting on / executing a request.
- **Transaction:** atomic boundary for coordinated operations, per the transaction capabilities and configuration in use.

None of the first four mechanisms replaces multi-document transactions. Choose each for its true purpose to avoid trading away latency without gaining the required consistency.

## 8. Complete Service: Access Boundaries Explicitly Expressed

The following service illustrates common decisions when operating on the same entity:

```java
package com.example.orders;

import java.util.List;
import java.util.NoSuchElementException;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.stereotype.Service;

@Service
public class OrderAccessService {

    private final CouchbaseOperations operations;

    public OrderAccessService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    // Create new order; explicit scope/collection and durability.
    public OrderDocument createOrder(OrderDocument order) {
        return operations.insertById(OrderDocument.class)
                .inScope("commerce")
                .inCollection("orders")
                .withDurability(DurabilityLevel.MAJORITY)
                .one(order);
    }

    // By ID: KV path, no secondary index needed.
    public OrderDocument loadActive(String id) {
        return operations.findById(OrderDocument.class)
                .inScope("commerce")
                .inCollection("orders")
                .one(id);
    }

    // Same ID, different scope: reads a separate archived copy.
    public OrderDocument loadArchived(String id) {
        return operations.findById(OrderDocument.class)
                .inScope("archive")
                .inCollection("orders")
                .one(id);
    }

    // SQL++ query: requires up-to-date index at REQUEST_PLUS level.
    public List<OrderDocument> paidOrders(String customerId) {
        Query query = Query.query(
                QueryCriteria.where("customerId").is(customerId)
                        .and("status").is("PAID"))
                .limit(50);

        return operations.findByQuery(OrderDocument.class)
                .inScope("commerce")
                .inCollection("orders")
                .withConsistency(QueryScanConsistency.REQUEST_PLUS)
                .matching(query)
                .all();
    }

    // @Version carries CAS to detect concurrent updates.
    public OrderDocument changeStatus(String id, String newStatus) {
        OrderDocument current = loadActive(id);

        if (current == null) {
            throw new NoSuchElementException(
                    "Order does not exist: " + id);
        }

        current.setStatus(newStatus);
        return operations.save(current);
    }
}
```

The code above shows how to separate methods with clear contracts. It does not yet include authorization and state-transition validation, retry management, idempotency, or integration testing against a real Couchbase cluster.

**Technical note on overrides and `save`:** `operations.save(current)` relies on default entity/Template mapping; if you read from **another collection** and then call `save` without managing the location, there is a risk of writing back to the default location. In the example, `changeStatus` only works with the default `commerce.orders` collection. For archive/dynamic-collection update flows, keep location decisions consistent across both read and write, while preserving CAS and contract-compliant mapping.

## 9. When to Choose the SDK Instead of Template?

Spring Data provides entity converters, repositories, and a consistent calling style. However, low-level SDK options may be necessary when:

- A single operation needs a significantly different timeout from the default, and the current fluent builder does not expose an equivalent hook.
- You need KV/sub-document APIs or specialized tuning options not fully expressed by Template.
- You need parameterized raw SQL++ with custom timeouts, profiling, or query options beyond the high-level API.
- You need to compose SDK operations within a dedicated workflow with explicitly designed mapping, transaction, and error-handling boundaries.

Using the SDK directly does not mean abandoning Spring Data. You can keep standard CRUD tasks in `CouchbaseOperations` and isolate specialized SDK calls in a dedicated adapter. However, explicitly handle JSON mapping, timeouts, CAS, collection selection, retries, and observability; never assume the raw SDK throws the same exception types or returns entities like Template.

## 10. Timeouts and Retries in Real Operations

### 10.1. Timeouts Do Not Always Prove an Operation Failed

For **reads**, a timeout usually means the client did not receive a result within the configured limit. For **writes**, the client may time out **after the server has already accepted or completed the mutation**. Thus a write outcome can be **ambiguous**, especially under network failures or retried requests.

Example:

```text
Client                Couchbase Data Service
  |  INSERT order::1001           |
  |------------------------------>|
  |                   write succeeded
  |                 x               |
  |  response lost, client timed out |
  |                                 |
  |  retry INSERT order::1001       |
  |------------------------------>|
  |       key already exists        |
```

A "key already exists" error on retry cannot by itself distinguish whether the **original request's** first attempt succeeded or another process wrote that key. Design idempotency keys and business-level state reconciliation before drawing a final conclusion.

The Couchbase Java SDK can distinguish certain timeout groups such as ambiguous and unambiguous, though the exception seen by the Spring Data layer also depends on library error translation. Do not catch all timeouts and automatically retry every kind of mutation.

### 10.2. Retries Consume Latency Budget

If an HTTP request has a short deadline, three query retries after a timeout can push the API past its SLA and increase cluster load. Retry only when:

1. The error is recoverable.
2. The operation is idempotent or has a state-verification mechanism.
3. Enough deadline remains and retry counts are bounded.
4. Appropriate backoff/jitter is used to prevent thundering herds of retrying clients.

For CAS conflicts, re-read fresh data and recompute business changes. For queries missing indexes or lacking permissions, repeated retries will not fix the root cause.

### 10.3. Layer-by-Layer Error Diagnosis

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| KV `findById` finds nothing despite document existing | Bucket/scope/collection, exact key, TTL | Verify mapping, tenant context, expiry |
| Scope/collection not found error | Object names, creation status, environment | Create the right objects, check deployment/migration |
| `PermissionDenied` or equivalent permission error | RBAC, user roles, bucket/scope/collection | Grant least-privilege scoped access, never open cluster-wide |
| SQL++ query is slow while KV is fast | Secondary index, query plan, sort, `REQUEST_PLUS` | Run `EXPLAIN`, check index backlog and latency |
| Query times out despite small result set | Wide index scan, missing filters, contention | Measure scanned items and CPU instead of just raising timeouts |
| Slow writes when `MAJORITY` is enabled | Durability, topology, Data Service nodes | Measure p95/p99, check against SLA and data requirements |
| Update fails with optimistic locking | CAS changed | Re-read, validate rules, bounded retry |
| Document vanishes after write | TTL from entity/operation/bucket | Check expiry policy and mutation timestamp |
| API is slow even though Couchbase responds fast | Other processing, thread pools, HTTP deadlines | Break down traces step-by-step instead of blaming the DB |

Monitor KV and Query Service latencies **separately**, along with timeout rates, retries, CAS conflicts, query plans, index resources, throughput, and per-collection errors. Never log passwords or payloads containing sensitive data.

## 11. Reactive API and Timeout Policies

`ReactiveCouchbaseOperations` provides a similar fluent API for Reactor pipelines, where terminals return publishers instead of direct entities:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import reactor.core.publisher.Mono;

public class ReactiveOrderReader {

    private final ReactiveCouchbaseOperations operations;

    public ReactiveOrderReader(ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Mono<OrderDocument> loadArchived(String id) {
        return operations
                .findById(OrderDocument.class)
                .inScope("archive")
                .inCollection("orders")
                .one(id);
    }
}
```

Publishers execute when subscribed. In Reactor, you can put a time limit on a pipeline:

```java
Mono<OrderDocument> result = reactiveReader.loadArchived("order::1001")
        .timeout(java.time.Duration.ofSeconds(2));
```

**Important distinction:** Reactor's `timeout(…)` limits how long the subscriber waits for signals from the publisher; it does not necessarily configure the internal Couchbase SDK timeout option or guarantee that a server-side mutation is canceled. When an operation requires a specific Couchbase timeout, the corresponding SDK/Template configuration remains the source of truth. Avoid calling `block()` on a WebFlux event loop to turn a publisher into synchronous style.

When a reactive request chains multiple consecutive queries, manage the **overall deadline** and retry policy of the whole pipeline. A timeout on an outer publisher does not automatically roll back mutations that already succeeded.

## 12. Integration Testing and Scenarios to Verify

You do not need tests just to check that builders return method names; test behaviors carrying business risk or depending on Couchbase Server:

| Scenario | Steps | Expected Verification |
| --- | --- | --- |
| Same ID in two scopes | Insert `order::X` into `commerce.orders` and `archive.orders` | Each scope yields independent content |
| Override does not leak to next call | Read archive, then read default | Subsequent call still uses default mapping |
| Wrong collection or missing permissions | Access non-existent or unauthorized collection | Error is classified, not turned into an empty result |
| Low KV timeout | Set custom timeout in a latency-simulated environment | Caller receives appropriate timeout signal; not mistaken for business error |
| Slow query index | Run SQL++ with/without suitable index | Observe latency, EXPLAIN, and timeout impact |
| REQUEST_PLUS after mutation | Write KV, then query filtering by new field | Measure index catch-up time and expected accuracy |
| Very short TTL | Insert temporary document with expiry | After expiration, KV finds nothing |
| High durability | Write with `MAJORITY` | Succeeds when cluster satisfies durability or yields diagnosable error |
| CAS conflict | Two workers read same document then both edit | Stale write rejected when optimistic locking is active |
| Ambiguous write timeout | Simulate lost response after mutation | Idempotency and reconciliation prevent duplicate records |

Do not recreate scopes, collections, or indexes on every lab run if those objects already exist. Use test data only and never disrupt production data.

## 13. Comprehensive Hands-On Lab

Prepare bucket `appdata`, scopes `commerce` and `archive`, and collection `orders` in each scope; grant appropriate read/write permissions. Perform:

1. **Default mapping:** Create an `OrderDocument` in `commerce.orders` and read it with `findById(OrderDocument.class).one(id)`.
2. **Override:** Create a different document with the **same ID** in `archive.orders`, and read it using `inScope("archive").inCollection("orders")`. Prove the two values are independent.
3. **Timeout configuration:** Configure KV/query defaults in Spring Boot; measure latencies of both operation types and explain why their timeouts differ.
4. **Per-operation SDK:** Read a raw document with `GetOptions.timeout(Duration.ofMillis(750))`; compare the `JsonObject` return type against Template entity mapping.
5. **Expiry:** Create a temporary cart document with `withExpiry(Duration.ofMinutes(1))`, verify it expires; do not apply expiry to orders that must be retained.
6. **Durability:** Try `insertById` with `MAJORITY` and measure latency against the default policy in a test environment.
7. **Consistency:** Write via KV and immediately filter via SQL++ with `NOT_BOUNDED` and `REQUEST_PLUS` where supported; observe index catch-up.
8. **CAS:** Read the same document from two tasks, update status via the optimistic-locking path, observe the conflict, and propose a proper retry.
9. **Reactive:** Read from archive using `ReactiveCouchbaseOperations`, apply Reactor `timeout`, and explain why it does not replace SDK timeouts for mutations.
10. **Operations:** Draft a timeout budget table for an API using two Couchbase operations, including an overall deadline and retry handling for ambiguous write outcomes.

### Self-Check Questions

- Why can the same document ID in different collections hold two independent documents?
- When an entity has `@Scope`/`@Collection`, when do you need `inScope`/`inCollection` and when do you not?
- Why is a query timeout usually different from a KV timeout? Does raising query timeout fix a bad index?
- Why are `withExpiry`, `withDurability`, and `withConsistency` not interchangeable in purpose?
- Why does a timed-out write command not necessarily mean the server failed to write?
- What does `@Version`/CAS protect that `REQUEST_PLUS` does not?
- When should you choose the Couchbase SDK API directly even when the application already uses `CouchbaseTemplate`?
- How does Reactor's `Mono.timeout()` differ from Couchbase SDK timeouts?

## References for Version Cross-Checking

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html).
- [Javadoc — CouchbaseOperations](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/CouchbaseOperations.html).
- [Spring Boot — Couchbase auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.couchbase).
- [Couchbase Java SDK — Timeouts](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html).
- [Couchbase Java SDK — KV operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Couchbase Java SDK — SQL++ Query](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).

> **Technical boundary:** Examples present common APIs of modern Spring Data Couchbase and the Couchbase Java SDK. Before adopting them in a project, cross-check builder method names, Spring Boot configuration, expiry/durability semantics, timeouts, and query consistency against your exact locked dependency versions. STEP 4 output is learning material; academic verification and integration testing belong to the subsequent QA step.
