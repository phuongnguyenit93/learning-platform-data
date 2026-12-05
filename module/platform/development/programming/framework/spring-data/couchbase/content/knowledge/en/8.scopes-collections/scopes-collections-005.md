# DynamicProxyable and Switching Repository Targets in Spring Data Couchbase

In a **Spring Data Couchbase** application, a repository is normally mapped to a fixed scope and collection via configuration or annotations. However, there are cases where the same document type and the same set of repository methods must work across multiple datasets: active orders and archived orders, data in different environments, or data partitions authorized per customer.

Spring Data Couchbase's **`DynamicProxyable<REPO>`** interface solves this scenario by letting a repository produce an **access proxy with the scope/collection chosen at call time**. The two most important methods are `withScope(String)` and `withCollection(String)`.

This lesson belongs to the **Scopes and Collections** chapter of the `SPRING_DATA_COUCHBASE` module. You will learn how to declare a repository supporting dynamic selection, understand the precedence order of routing mechanisms, execute CRUD and queries on the right keyspace, apply it to reactive repositories, and identify risks around indexes, permissions, TTL, CAS, and consistency.

## 1. The Problem: One Repository, Multiple Document Locations

Suppose the `shop` bucket contains the following scopes and collections:

```text
Bucket: shop
├── Scope: _default
│   └── Collection: _default
├── Scope: commerce
│   ├── Collection: orders
│   └── Collection: customers
└── Scope: archive
    └── Collection: orders_history
```

The standard order repository uses `shop.commerce.orders`. When the historical lookup feature runs, we want to use **the same repository methods** to read `shop.archive.orders_history`.

Example of two locations sharing the same document key `order::1001`:

| Keyspace | Document Key | Sample `status` Value |
| --- | --- | --- |
| `shop.commerce.orders` | `order::1001` | `CONFIRMED` |
| `shop.archive.orders_history` | `order::1001` | `ARCHIVED` |

These are **two independent documents**. A Couchbase key is unique only within a single collection; changing the scope or collection changes the keyspace being accessed.

You could create two separate repositories with `@Scope` and `@Collection`, but when collections share the same model and operations, repeating multiple interfaces makes the codebase less concise. `DynamicProxyable` is an option for cases that require **routing a repository based on the invocation context**.

## 2. What Is DynamicProxyable?

`DynamicProxyable<REPO>` is an interface in the package:

```java
import org.springframework.data.couchbase.repository.DynamicProxyable;
```

Main methods according to the Spring Data Couchbase Javadoc:

| Method | Return Type | Meaning |
| --- | --- | --- |
| `withScope(String scope)` | `REPO` | Returns a repository instance with the specified scope. |
| `withCollection(String collection)` | `REPO` | Returns a repository instance with the specified collection. |
| `withOptions(CommonOptions<?> options)` | `REPO` | Returns a repository with common SDK options, for advanced use cases. |

The generic type parameter **`REPO` must be the exact repository interface type** you are defining. For example:

```java
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<OrderRepository> {
}
```

Here, `DynamicProxyable<OrderRepository>` ensures the return type of `withScope()` and `withCollection()` remains **`OrderRepository`**, so you can still invoke `findById()`, `save()`, and custom finders.

This approach is documented in Spring Data Couchbase for both **imperative** (`CouchbaseRepository`) and **reactive** (`ReactiveCouchbaseRepository`) repositories. The baseline requirements for Scopes/Collections are Couchbase Server **7.0 or later** and Spring Data Couchbase **4.3.1 or later**; verify your project's exact versions when applying this.

**Distinction:** `DynamicProxyable` is a **Spring Data repository** mechanism, not a class that creates new Couchbase scopes/collections and not the Java SDK `Collection`.

## 3. Complete Example: Declaring the Entity and Repository

### 3.1. Order Entity

A shared document for active orders and archived records:

```java
package example.shop;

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

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getCustomerId() {
        return customerId;
    }

    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

The entity does not hardcode `@Scope` or `@Collection`. The default scope comes from configuration and annotations at other levels; when needed, `withScope()`/`withCollection()` calls select a different target.

### 3.2. A Repository Supporting Both CRUD and Dynamic Routing

```java
package example.shop;

import java.util.List;

import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.DynamicProxyable;
import org.springframework.data.couchbase.repository.Scope;

@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<OrderRepository> {

    List<OrderDocument> findByStatus(String status);

    List<OrderDocument> findByCustomerId(String customerId);
}
```

Three points to note:

1. `CouchbaseRepository<OrderDocument, String>` provides standard operations such as `save`, `findById`, `existsById`, and `deleteById`.
2. `DynamicProxyable<OrderRepository>` adds `withScope` and `withCollection` returning the exact interface type.
3. `@Scope("commerce")` and `@Collection("orders")` declare the repository's **default target**. These two annotations belong to the `org.springframework.data.couchbase.repository` package, distinct from `org.springframework.context.annotation.Scope` used for Spring beans.

With the application bucket configured as `shop`, a regular `orderRepository.findById(id)` call reads from `shop.commerce.orders`.

## 4. Using withScope() and withCollection() to Switch Targets

Example of a service that reads both active and historical orders:

```java
package example.shop;

import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {

    private final OrderRepository orderRepository;

    public OrderLookupService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    public Optional<OrderDocument> findCurrent(String id) {
        return orderRepository.findById(id);
    }

    public Optional<OrderDocument> findArchived(String id) {
        return orderRepository
                .withScope("archive")
                .withCollection("orders_history")
                .findById(id);
    }
}
```

Assuming bucket `shop`, the routing result is:

| Call | Scope | Collection |
| --- | --- | --- |
| `orderRepository.findById(id)` | `commerce` | `orders` |
| `orderRepository.withScope("archive").withCollection("orders_history").findById(id)` | `archive` | `orders_history` |

`withScope(...)` and `withCollection(...)` return **a repository proxy configured with the selected scope**. Use the returned object for the operation that needs the target change. There is no need to alter interface annotations, and this should not be treated as changing the global application configuration.

You can extract the proxy into a variable for readability:

```java
OrderRepository historicalOrders = orderRepository
        .withScope("archive")
        .withCollection("orders_history");

Optional<OrderDocument> oldOrder =
        historicalOrders.findById("order::1001");
```

The `historicalOrders` variable can continue calling `OrderRepository` methods, including custom finders declared on the interface.

**Good practice:** create a proxy with a clear target within the processing scope where it is needed, or pass the configured proxy to the responsible layer. Avoid sharing a single dynamically routed proxy reference across multiple flows with different access requirements unless its usage is explicitly designed, tested, and managed.

## 5. Selecting Both Scope and Collection: Do Not Split the Keyspace

Spring Data can inherit the collection name from annotations or configuration if you call only `withScope(...)`. This works only when **the effective collection name actually exists in the new scope**.

For example, a repository defaulting to `commerce.orders`:

```java
OrderRepository archive = orderRepository.withScope("archive");
```

If there is no other collection override, `archive` may continue using the collection name `orders`. However, our example structure only has `archive.orders_history`. Therefore, the explicit approach is:

```java
OrderRepository archive = orderRepository
        .withScope("archive")
        .withCollection("orders_history");
```

Similarly, if changing only the collection within the current scope:

```java
OrderRepository anotherCollection =
        orderRepository.withCollection("orders_backup");
```

This call only makes sense if `commerce.orders_backup` **already exists** and matches the business intent. Do not assume `withCollection` creates the collection or copies data.

### Valid Scope and Collection Pairs

| Scope | Collection | Valid? |
| --- | --- | --- |
| `_default` | `_default` | Yes, the bucket's default collection. |
| `_default` | `audit` | Yes, if `audit` has already been created. |
| `commerce` | `orders` | Yes, if both resources have been created. |
| `archive` | `orders_history` | Yes, if both resources have been created. |
| `archive` | `_default` | **No**: custom scopes do not have a `_default` collection. |

Selecting a custom scope requires a valid custom collection. The full storage path is `bucket.scope.collection`; getting any component wrong can prevent reads/writes from finding the expected data.

## 6. Not Just Reads: save, delete, and Finders Also Switch Targets

Because the proxy has type `OrderRepository`, it exposes all original repository commands as well.

### Saving a Document to the Archive Collection

```java
OrderDocument snapshot = new OrderDocument(
        "order::1001",
        "customer::42",
        "ARCHIVED"
);

OrderRepository archiveRepo = orderRepository
        .withScope("archive")
        .withCollection("orders_history");

archiveRepo.save(snapshot);
```

`save(snapshot)` writes to `shop.archive.orders_history`, according to the repository mapping and active proxy. **It does not automatically delete the record in `shop.commerce.orders`**.

If a true archival workflow is needed, you may need to read the active record, write the archive copy, verify the result, and handle the active record according to policy. When multiple documents must be updated atomically, examine Couchbase's corresponding transaction mechanisms.

### Querying by Property

```java
List<OrderDocument> current = orderRepository
        .findByStatus("CONFIRMED");

List<OrderDocument> archived = orderRepository
        .withScope("archive")
        .withCollection("orders_history")
        .findByStatus("ARCHIVED");
```

The `findByStatus` finder is derived by Spring Data from the method name, usually uses SQL++, and requires **an appropriate index on the exact selected collection**. A dynamic repository does not make the active collection's index valid for the archive collection.

### Deleting by ID in the Right Place

```java
orderRepository
        .withScope("archive")
        .withCollection("orders_history")
        .deleteById("order::1001");
```

This operation does not touch the document sharing the same key in `commerce.orders`. In a real system, verify permissions and business preconditions before deleting.

**Technical conclusion:** dynamic scope selection affects repository operations executed through that proxy. It is not a read-only trick; write operations are also routed to the new target.

## 7. Precedence Relative to Annotations and Configuration

Spring Data Couchbase provides multiple ways to select a scope/collection, and they follow a precedence order. According to the official documentation, from highest to lowest:

| Order | Mechanism | Example |
| --- | --- | --- |
| **1** | Fluent API on a Template operation | `inScope(...).inCollection(...)` |
| **2** | Repository/Template proxy with selected scope | `withScope(...).withCollection(...)` |
| **3** | Annotation on a repository method | `@Scope` / `@Collection` on a finder |
| **4** | Annotation on a repository interface | `@Scope` / `@Collection` on the interface |
| **5** | Annotation on an entity | `@Scope` / `@Collection` on the `@Document` class |
| **6** | Application configuration | `getScopeName()` or the corresponding scope property |

Example repository with annotations:

```java
@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<OrderRepository> {

    @Scope("archive")
    @Collection("orders_history")
    List<OrderDocument> findByStatus(String status);
}
```

When calling `orderRepository.findByStatus("ARCHIVED")` directly, the **method-level** annotation takes precedence over the interface-level annotation, so the method selects `archive.orders_history`.

However, with:

```java
List<OrderDocument> result = orderRepository
        .withScope("commerce")
        .withCollection("orders")
        .findByStatus("CONFIRMED");
```

Values from `withScope/withCollection` have **higher precedence than method-level annotations**, so the call via the proxy selects `commerce.orders`.

**Read code in precedence order:** check whether the repository being invoked is a proxy created via `withScope/withCollection`, and only then check method, interface, entity annotations, and baseline configuration. Avoid looking solely at `@Scope` on a class and assuming every operation targets that scope.

## 8. DynamicProxyable vs. Fixed Repositories and CouchbaseTemplate

| Approach | Strengths | When to Use |
| --- | --- | --- |
| Repository with fixed `@Scope/@Collection` | Easy-to-trace code, clear data boundaries | A domain always uses the same collection. |
| Repository extending `DynamicProxyable` | Reuses the same repository API, chooses target at call time | Same entity/finders used for both current and archive. |
| `CouchbaseTemplate` with `inScope/inCollection` | Per-operation control, flexible query or KV construction | Specialized operations not conveniently expressed via a repository. |
| `ReactiveCouchbaseRepository` + `DynamicProxyable` | Similar target-selection mechanism, returns publishers | Reactive data flows requiring scope/collection selection. |

Example selection via Template:

```java
OrderDocument current = couchbaseTemplate
        .findById(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .one("order::1001");
```

Conceptually equivalent example via dynamic repository:

```java
Optional<OrderDocument> current = orderRepository
        .withScope("commerce")
        .withCollection("orders")
        .findById("order::1001");
```

The return types differ by API; the keyspace-selection goal is the same. When multi-condition queries are required, `CouchbaseTemplate` APIs provide finer-grained control over query criteria.

**Do not convert every repository to dynamic routing just because the feature exists.** If the entire system always uses `commerce.orders`, static annotations are simpler and easier to maintain. Use dynamic selection only when multiple targets truly exist and selection rules are explicit.

## 9. Using with ReactiveCouchbaseRepository

`DynamicProxyable` can also be attached to a `ReactiveCouchbaseRepository` interface. Example template:

```java
package example.shop;

import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.DynamicProxyable;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.couchbase.repository.Scope;

import reactor.core.publisher.Flux;

@Scope("commerce")
@Collection("orders")
public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<ReactiveOrderRepository> {

    Flux<OrderDocument> findByStatus(String status);
}
```

Calls:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<OrderDocument> one = reactiveOrderRepository
        .withScope("archive")
        .withCollection("orders_history")
        .findById("order::1001");

Flux<OrderDocument> many = reactiveOrderRepository
        .withScope("archive")
        .withCollection("orders_history")
        .findByStatus("ARCHIVED");
```

- `Mono<OrderDocument>` represents a stream of at most one document.
- `Flux<OrderDocument>` represents a stream of multiple documents.
- Scope/collection selection must still match where the data actually exists and what permissions are granted.
- Constructing a `Mono` or `Flux` does not confirm an operation has completed; the reactive stream must be subscribed to/consumed by the appropriate caller layer.
- Do not call `block()` on the event loop of a reactive application simply to obtain synchronous results.

You can combine a dynamic repository with Reactor inside a service:

```java
public Mono<OrderDocument> loadArchived(
        ReactiveOrderRepository repository, String id) {

    return repository
            .withScope("archive")
            .withCollection("orders_history")
            .findById(id);
}
```

There is no need to create a separate entity just because you are using reactive. Reactive affects the asynchronous processing model; document bucket/scope/collection rules remain unchanged.

## 10. Indexes and SQL++ When a Repository Switches Collections

Couchbase typically uses **KV** access when operating on a document with a known ID, such as `findById`. Property-based finders such as `findByCustomerId` or `findByStatus` are generally translated by Spring Data into **SQL++** (formerly N1QL) queries.

Example of the same filter condition across two keyspaces:

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.customerId = "customer::42";
```

```sql
SELECT META(h).id AS documentId, h.status
FROM `shop`.`archive`.`orders_history` AS h
WHERE h.customerId = "customer::42";
```

SQL++ statements should specify the bucket, scope, and collection if executed outside a preconfigured query context. Indexes must also be created **on the corresponding collection**:

```sql
CREATE INDEX ix_orders_customer
ON `shop`.`commerce`.`orders`(customerId);

CREATE INDEX ix_history_customer
ON `shop`.`archive`.`orders_history`(customerId);
```

If a repository runs a finder on `orders_history` while the index exists only on `commerce.orders`, the query may lack a suitable index to execute or suffer performance issues.

**Mapping note:** Spring Data may store entity type-discriminator metadata. If historical data was copied using the raw SDK and lost the required metadata, a repository query may return different results than a hand-written SQL++ query. When moving documents between collections, verify the actual structure and metadata.

### Consistency When Querying Immediately After a Write

After `save` writes a new document via KV, a SQL++ query might temporarily miss the document if the index has not yet caught up with the mutation. Therefore, when querying immediately after a write, check both the **keyspace path** and the scan consistency level; do not assume every "data not found" symptom means `DynamicProxyable` picked the wrong location.

## 11. Designing Safe Target Selection in Multi-Tenant Applications

Suppose an application supports two order datasets: current and archive. Instead of accepting arbitrary scope and collection names from an HTTP request, the service should map from an allowed set of options:

```java
public enum OrderDataSet {
    CURRENT,
    ARCHIVED
}
```

```java
public OrderRepository selectRepository(
        OrderRepository base, OrderDataSet dataSet) {

    return switch (dataSet) {
        case CURRENT -> base
                .withScope("commerce")
                .withCollection("orders");

        case ARCHIVED -> base
                .withScope("archive")
                .withCollection("orders_history");
    };
}
```

The example above uses modern Java `switch` expression syntax. If the application uses an older Java version, it can be replaced with a standard `switch`.

Dataset selection must still be paired with **user authorization checks** in the service: not every user is allowed to view archived orders. The service account's Couchbase permissions should also be appropriately restricted at the bucket/scope/collection level.

In multi-tenant systems, do not take `tenantId` from a request and interpolate it directly into a scope name:

```java
// Do not pass untrusted input directly:
OrderRepository selected = orderRepository
        .withScope(requestedScope)
        .withCollection(requestedCollection);
```

Verify that the user is authorized to access the requested tenant, use a system-controlled tenant → keyspace mapping, and allow only provisioned names. **`DynamicProxyable` only selects the data location; it does not enforce tenant isolation or authorization.**

## 12. TTL, CAS, Transactions, and Data Migration

Several data properties **do not automatically change** just because a repository switched keyspaces:

| Aspect | Meaning When Switching Scope/Collection |
| --- | --- |
| **TTL/expiry** | Each document can have its own expiry. Choosing another collection does not automatically preserve the old record's expiry. |
| **CAS** | Each document has its own version/CAS within its collection. Two documents with the same ID in two collections do not share CAS. |
| **Transactions** | Atomic writes across multiple documents/collections require an appropriate transaction mechanism supported by your Couchbase version and application API. |
| **Indexes** | Indexes are built per collection; separate indexes must be created for the new keyspace. |
| **RBAC** | The service account must have permissions to operate on the selected keyspace. |
| **Migration** | `withScope()`/`withCollection()` do not create scopes, do not create collections, and do not move old documents. |

For example, if the system wants to move an order from current to archive, merely calling:

```java
orderRepository
        .withScope("archive")
        .withCollection("orders_history")
        .save(order);
```

is **not enough to "move" it**: the document in `commerce.orders` still exists unless another step handles it. A data migration process must define how to handle concurrent writes, success criteria, TTL policies, document structure, and rollback capability.

When preventing concurrent overwrites is necessary, consider entity versioning with `@Version` or appropriate CAS APIs. Writing through a repository proxy in one collection cannot use the CAS of a different document in another collection to form an atomic update workflow.

## 13. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Cannot call `withScope()` or `withCollection()` on a repository. | The interface does not extend `DynamicProxyable<ThisRepository>` or the dependency version does not support it. | Check interface definition, imports, and Spring Data Couchbase version. |
| `DynamicProxyable` is present, but return type errors occur. | The generic argument is not the current repository type. | Use `DynamicProxyable<OrderRepository>` when the interface is `OrderRepository`. |
| `findById` does not find the document even though the Console shows the same key. | The proxy selects a different scope/collection from where the data exists. | Compare the full `bucket.scope.collection` and ID. |
| Calling only `withScope("archive")` causes a collection error. | The inherited collection name is `orders`, while `archive` only has `orders_history`. | Call both `withScope` and `withCollection`. |
| `findById` works, `findByStatus` fails. | SQL++ query lacks an index or Query permissions on the new collection. | Check indexes, keyspace, and permissions. |
| Right after saving, property-based search does not see the document. | Secondary index update lag. | Verify via KV by ID, then check scan consistency. |
| Repository does not use method annotation as expected. | A dynamic proxy with `withScope/withCollection` has higher precedence than annotations. | Check the precedence order and where the proxy is created. |
| One tenant sees another tenant's data. | Incorrect tenant → keyspace mapping or application authorization. | Review authorization, allowlists, and RBAC configuration. |
| Data saved to archive still remains in current. | `save` is not a move operation. | Design migration/copying and a separate deletion step if required by business logic. |
| Data created via raw SDK does not appear in repository finders. | Mapping metadata or document structure mismatch. | Inspect actual document fields and the SQL++ generated by Spring Data. |

### Development Checklist

1. Confirm the exact bucket and scope/collection names for each use case.
2. Confirm the repository extends `CouchbaseRepository` or `ReactiveCouchbaseRepository` **alongside** `DynamicProxyable<SpecificRepository>`.
3. Check annotations on entity, repository, and method; compare precedence against `withScope/withCollection`.
4. Provision all scopes/collections and grant appropriate permissions before running the application.
5. Create suitable indexes for every query finder on each routed collection.
6. Test both read and write flows, especially when the same ID exists in multiple locations.
7. If using dynamic tenant/dataset selection, restrict choices via authorization and managed mappings.
8. If migrating data, implement an independent migration and verification workflow; do not treat switching proxy targets as moving documents.

## 14. Practice Exercises

Given bucket `shop` and the repository:

```java
@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<OrderRepository> {

    List<OrderDocument> findByCustomerId(String customerId);

    @Scope("archive")
    @Collection("orders_history")
    List<OrderDocument> findByStatus(String status);
}
```

Determine the target of the following operations.

**Question 1:**

```java
orderRepository.findById("order::1001");
```

**Answer:** `shop.commerce.orders`. There is no override at the call site; the repository declares the active scope and collection.

**Question 2:**

```java
orderRepository.withScope("archive")
        .withCollection("orders_history")
        .findById("order::1001");
```

**Answer:** `shop.archive.orders_history` because the proxy selected the scope at runtime.

**Question 3:**

```java
orderRepository.findByStatus("ARCHIVED");
```

**Answer:** `shop.archive.orders_history`, because `@Scope` and `@Collection` on the `findByStatus` method take precedence over interface annotations.

**Question 4:**

```java
orderRepository.withScope("commerce")
        .withCollection("orders")
        .findByStatus("CONFIRMED");
```

**Answer:** `shop.commerce.orders`. `withScope/withCollection` on the proxy has higher precedence than method annotations.

**Question 5:** After calling `save(order)` through the `archive.orders_history` proxy, does the same key in `commerce.orders` disappear automatically?

**Answer:** No. Both collections are independent; an explicit migration or deletion workflow is needed if business logic requires it.

**Question 6:** A finder runs on `commerce.orders` but fails with a Query Service error when switched to `archive.orders_history`. What should be checked first?

**Answer:** Verify the new keyspace, Query permissions, and indexes on `archive.orders_history`; indexes on the active collection do not substitute for the archive collection.

## Key Takeaways

- **`DynamicProxyable<REPO>`** gives a repository the ability to return a repository proxy with a scope/collection chosen via `withScope()` and `withCollection()`.
- The generic parameter `REPO` is **the specific repository interface type**, e.g., `DynamicProxyable<OrderRepository>`.
- Dynamic selection at the repository level has higher precedence than annotations on methods, interfaces, entities, and baseline configuration.
- Call both `withScope()` and `withCollection()` when switching between keyspaces that have different collection names.
- A dynamic repository preserves CRUD and finder methods; ID-based KV operations and property-based SQL++ queries have different operational requirements.
- `DynamicProxyable` **does not automatically create collections, migrate documents, or grant access permissions**. Verify RBAC, indexes, TTL, CAS, and transactions according to business requirements.

## References

1. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): using `DynamicProxyable` and precedence order of scope/collection selection mechanisms.
2. [Spring Data Couchbase — DynamicProxyable Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/DynamicProxyable.html): generic type and signatures of `withScope`, `withCollection`, and `withOptions`.
3. [Spring Data Couchbase — Couchbase repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): ID-based KV characteristics, SQL++ in repository queries, and index requirements.
4. [Couchbase — Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html): data organization structure and collection scopes.
