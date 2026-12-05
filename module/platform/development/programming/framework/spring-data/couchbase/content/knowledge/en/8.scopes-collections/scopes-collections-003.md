# @Scope and @Collection on Entities, Repositories, and Methods

In **Spring Data Couchbase**, every document resides in a specific **bucket, scope, and collection**. The `@Scope` and `@Collection` annotations allow you to declare read/write targets at three levels: entity, repository, and repository method. Placing annotations at the right level helps a system reuse the same document type across multiple scenarios while maintaining control over where data is saved, queried, and updated.

This lesson belongs to the **Scopes and Collections** chapter of the `SPRING_DATA_COUCHBASE` module. Beyond document and repository mapping, it illustrates how they relate to `CouchbaseTemplate`, SQL++, indexes, reactive APIs, as well as consistency, TTL, CAS, and operational considerations.

## 1. What Are These Two Annotations Used For?

Suppose the `shop` bucket is organized as follows:

```text
Bucket: shop
├── Scope: _default
│   ├── Collection: _default
│   └── Collection: audit
├── Scope: commerce
│   ├── Collection: orders
│   └── Collection: customers
└── Scope: archive
    └── Collection: orders_history
```

When you write:

```java
@Scope("commerce")
@Collection("orders")
```

Spring Data Couchbase understands that the corresponding operation targets the `commerce` scope and the `orders` collection in the configured bucket. With the `shop` bucket, the actual keyspace is **`shop.commerce.orders`**.

| Annotation | Responsibility | Example |
| --- | --- | --- |
| `@Scope("commerce")` | Selects the scope | `commerce` |
| `@Collection("orders")` | Selects the collection within the active scope | `orders` |
| `@Document` | Marks a Java type mapped as a Couchbase document | `OrderDocument` |
| `@Id` | Identifies the property used as the document key | `order::1001` |

**Important distinction:** the same document key `order::1001` in `shop.commerce.orders` and `shop.archive.orders_history` represents **two independent documents**. Changing annotations does not automatically move data from one collection to another.

The three valid scope–collection combinations in Couchbase are:

1. The `_default` scope and the `_default` collection.
2. The `_default` scope and an application-created collection, such as `audit`.
3. An application-created scope and an application-created collection, such as `commerce.orders`.

You **cannot** use the `_default` collection inside a custom scope like `commerce`. You must declare a valid domain collection when selecting a custom scope.

## 2. Importing the Right Annotations

In modern Spring Data Couchbase, both annotations reside in the **`org.springframework.data.couchbase.repository`** package:

```java
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;
```

Other imports commonly needed:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
```

Do not confuse `org.springframework.data.couchbase.repository.Scope` with `org.springframework.context.annotation.Scope`, because the Spring Framework annotation configures bean lifecycle scope, not a Couchbase scope.

Similarly, `org.springframework.data.couchbase.repository.Collection` is an annotation, distinct from the `java.util.Collection` interface in Java. According to the Spring Data Couchbase Javadoc, the Couchbase annotations can be applied at the **type** and **method** levels.

This section applies to Couchbase Server 7.0 and later along with Spring Data Couchbase versions that support scopes/collections (from 4.3.1 onward). When working on a specific project, verify your dependency version against the corresponding Javadoc.

## 3. Placing @Scope and @Collection on an Entity

Entity-level declarations are appropriate when a document type is almost always stored in the same collection:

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
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }

    public void setId(String id) { this.id = id; }
    public void setCustomerId(String customerId) { this.customerId = customerId; }
    public void setStatus(String status) { this.status = status; }
}
```

The corresponding repository does not need to repeat the annotations:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

With the default bucket `shop` and no higher-precedence override configuration:

```java
OrderDocument order =
    new OrderDocument("order::1001", "customer::42", "NEW");

orderRepository.save(order);

OrderDocument restored = orderRepository
    .findById("order::1001")
    .orElseThrow();
```

Both `save` and `findById` operate on **`shop.commerce.orders`**.

**Advantages:** storage location information is tightly coupled with the document type, making the code easy to read.

**Considerations:** if an entity is reused across multiple environments (dev, staging, production) with different scope names, hardcoding `@Scope("commerce")` on the entity may override the default scope declared in application configuration.

## 4. Placing @Scope and @Collection on a Repository Interface

If you need to specify the storage target per specific access path, you can place the annotations on the repository interface:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

Annotations on a repository interface take **higher precedence** than the corresponding annotations on an entity. Thus, assuming the entity has `@Scope("commerce")` and `@Collection("orders")`, a repository dedicated to accessing historical data can be written as:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Scope("archive")
@Collection("orders_history")
public interface HistoricalOrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

When using `HistoricalOrderRepository`, default operations point to **`shop.archive.orders_history`**. When using `OrderRepository`, default operations still point to **`shop.commerce.orders`**.

These are two independent data sources even though both map to the `OrderDocument` class. Sharing an entity requires that document structures in both collections match the Java mapping and required metadata.

**When to choose the repository level:**

- Separating access paths for active orders and historical orders.
- The same entity needs to be used across multiple collections with similar structures.
- You want the entity to describe the data, while the repository describes the storage location.
- You want to avoid tying every operation on the entity to a single fixed scope.

Maintainers must clearly distinguish which repository is being injected into a service, because calling the same `findById` method on two repositories can return different documents.

## 5. Placing @Scope and @Collection on a Repository Method

The two annotations can also be applied directly to a repository method. They override interface-level and entity-level configuration **for that method**.

For example, most queries fetch active orders, while one finder fetches historical data:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    // Uses shop.commerce.orders
    List<OrderDocument> findByStatus(String status);

    // Only this method uses shop.archive.orders_history
    @Scope("archive")
    @Collection("orders_history")
    List<OrderDocument> findByCustomerId(String customerId);
}
```

Result table:

| Repository Call | Effective Scope/Collection |
| --- | --- |
| `save(order)` | `shop.commerce.orders` |
| `findById("order::1001")` | `shop.commerce.orders` |
| `findByStatus("NEW")` | `shop.commerce.orders` |
| `findByCustomerId("customer::42")` | `shop.archive.orders_history` |

The annotations on `findByCustomerId` apply only to this call and do not change the storage target for `save`, `findById`, or other finders.

This example intentionally highlights **precedence**. In production code, the method name should make clear that it queries the archive to avoid confusion, or a separate historical repository can be extracted. With query derivation supported by your Spring Data version, the descriptive part before `By` can clarify intent, such as `findArchivedByCustomerId`.

### Combining with Method-Level @Query

When using custom SQL++, Spring Data Couchbase provides SpEL expressions such as `#{#n1ql.selectEntity}`, `#{#n1ql.filter}`, and positional parameter `$1`.

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    @Scope("archive")
    @Collection("orders_history")
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND customerId = $1")
    List<OrderDocument> findArchivedByCustomerId(String customerId);
}
```

Here:

- `#{#n1ql.selectEntity}` generates the appropriate SELECT/FROM clause for entity mapping.
- `#{#n1ql.filter}` adds the document type filter condition used by Spring Data.
- `$1` is the first parameter of the method.
- The method annotations select the `archive` scope and `orders_history` collection for the query.

**Warning:** if you write custom SQL++ with a `FROM` clause hardcoded to a different collection, annotations cannot be expected to rewrite the SQL++ body automatically. Use Spring Data-supported SpEL or inspect the final generated query.

## 6. Precedence Order for Overlapping Declarations

Spring Data Couchbase defines precedence from **highest to lowest** as follows:

| Order | Selection Mechanism | Example |
| --- | --- | --- |
| **1** | Fluent API on a template operation | `inScope("archive").inCollection("orders_history")` |
| **2** | Scope-switching API on a supported template/repository | `withScope("archive").withCollection("orders_history")` |
| **3** | Annotation on a repository method | `@Scope`/`@Collection` on a finder |
| **4** | Annotation on a repository interface | `@Scope`/`@Collection` on the interface |
| **5** | Annotation on an entity | `@Scope`/`@Collection` on the `@Document` class |
| **6** | Global application configuration | `getScopeName()`, or the corresponding Spring Boot property |

Example:

```text
Configured bucket                : shop
Configured scope                 : _default
Entity                           : commerce / orders
Repository                       : commerce / orders
findByCustomerId method          : archive / orders_history
=> Target of findByCustomerId    : shop.archive.orders_history
=> Target of save/findById       : shop.commerce.orders
```

When a level does not specify a scope/collection, Spring Data evaluates the effective values at lower levels according to that version's mapping mechanism. If a method changes the scope without specifying a collection, verify that **the resulting collection actually exists in the new scope**.

Example of what to avoid—omitting details when two scopes have different collection names:

```java
@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    // Ambiguous if archive only has the orders_history collection.
    @Scope("archive")
    List<OrderDocument> findByStatus(String status);
}
```

A clearer approach:

```java
@Scope("archive")
@Collection("orders_history")
List<OrderDocument> findByStatus(String status);
```

**Recommendation:** when overriding to another scope and the collection name also changes, declare both `@Scope` and `@Collection` at the same level. This allows anyone reading the code to immediately see the storage path in place.

## 7. Overriding at Runtime with Template and DynamicProxyable

### CouchbaseTemplate

In addition to annotations, Spring Data Couchbase allows a template operation to select the scope directly:

```java
List<OrderDocument> archived = couchbaseTemplate
    .findByQuery(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .all();
```

`inScope(...)` and `inCollection(...)` take higher precedence than entity annotations for **this call only**. Other `CouchbaseTemplate` operations are not altered simply because one call targeted the archive.

### DynamicProxyable

A repository that supports `DynamicProxyable` can use `withScope(...)` and `withCollection(...)`:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.DynamicProxyable;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<OrderRepository> {
}
```

A scope-switching call:

```java
OrderDocument historical = orderRepository
    .withScope("archive")
    .withCollection("orders_history")
    .findById("order::1001")
    .orElseThrow();
```

Not every repository object exposes this API automatically: the interface must declare support according to the contract and Spring Data Couchbase version in use. Caller-supplied scope/collection values must be controlled, especially in multi-tenant applications or where permission boundaries differ.

## 8. Spring Boot Profiles: When to Use Only @Collection?

Suppose the dev environment uses scope `commerce_dev` and production uses scope `commerce`, while both have an `orders` collection.

```yaml
# application-dev.yml
spring:
  data:
    couchbase:
      bucket-name: shop
      scope-name: commerce_dev
```

```yaml
# application-prod.yml
spring:
  data:
    couchbase:
      bucket-name: shop
      scope-name: commerce
```

If an entity needs to use the environment-configured scope, you can declare only the collection:

```java
@Document
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;
    // Other fields and methods omitted.
}
```

Assuming no higher-precedence scope annotation or override exists:

- **Dev:** `shop.commerce_dev.orders`.
- **Production:** `shop.commerce.orders`.

Conversely, if the entity has `@Scope("commerce")`, that annotation may override `scope-name: commerce_dev`. Therefore, profile-based scope selection and hardcoding scope on the entity are two strategies that must be coordinated deliberately.

**Design rule:** for repositories that need to switch scopes by profile, keep the scope in baseline configuration and declare only `@Collection` when appropriate. If they should always point to a specific business scope, declaring both annotations on the entity or repository can be easier to read.

## 9. Relation to SQL++, Indexes, and Reactive Repositories

### SQL++ Queries Reading the Right Keyspace

When verifying repository results, you can run the following explicit SQL++ queries in Couchbase Query Workbench:

```sql
SELECT META(o).id AS documentId, o.customerId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.customerId = "customer::42";

SELECT META(h).id AS documentId, h.customerId, h.status
FROM `shop`.`archive`.`orders_history` AS h
WHERE h.customerId = "customer::42";
```

In actual SQL++, each bucket/scope/collection name component should be wrapped in backticks when escaping is needed, and the snippet uses backticks instead of ordinary quotes.

Indexes are per-collection resources; for example:

```sql
CREATE INDEX ix_orders_customer
ON `shop`.`commerce`.`orders`(customerId);

CREATE INDEX ix_history_customer
ON `shop`.`archive`.`orders_history`(customerId);
```

Changing `@Collection` does not move indexes from the old collection to the new one. SQL++-based finders/queries require an appropriate index on the effective keyspace, whereas ID-based KV operations like `findById` generally do not require a secondary index.

Note that indexed queries can exhibit **eventual consistency** depending on the scan consistency level: immediately after a `save`, a SQL++ query might not yet see the newly written document. When troubleshooting, distinguish this behavior from a wrong scope/collection configuration error.

### ReactiveCouchbaseRepository

The scope/collection mechanism also applies when building a reactive layer:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;
import reactor.core.publisher.Flux;

@Scope("commerce")
@Collection("orders")
public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    @Scope("archive")
    @Collection("orders_history")
    Flux<OrderDocument> findByCustomerId(String customerId);
}
```

The reactive API changes how results are returned and consumed, but **does not change the keyspace selection rules**. You must prepare scopes, collections, permissions, and indexes for reactive operations just as you do for synchronous repositories.

## 10. Impact on TTL, CAS, Transactions, and Permissions

The two annotations determine the **operation target**; they do not automatically enforce expiry, CAS, or transaction policies:

- **TTL/expiry:** documents in two collections can have different expiration times depending on each write and server policy. Changing an annotation does not automatically copy documents or preserve previous expiry values.
- **CAS:** compare-and-swap protects updates on each document in a specific collection. Two documents with the same key in two different collections do not share a single CAS value.
- **Transactions:** if multiple documents must be updated atomically, you must use the appropriate transaction APIs under Couchbase/Spring Data's supported conditions; annotations do not automatically create transactions.
- **Permissions:** the application account must be granted permissions on the exact collection that the repository/method targets. For example, an account authorized only to read `commerce.orders` is not automatically allowed to read `archive.orders_history`.
- **Operations:** a new collection has its own indexes, access rules, and data within the bucket; changing annotations in code must be coordinated with provisioning resources and testing actual queries.

When transitioning a repository from current to archive, a migration/copy process is needed if the business requires retaining historical data. Changing annotations alone does not perform that step.

## 11. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Wrong `Scope`/`Collection` import type. | Used Spring context annotation or imported the wrong package. | Use `org.springframework.data.couchbase.repository.Scope` and `Collection`. |
| `findById` does not find the document, yet the Console shows the same ID. | The repository points to a different collection. | Compare the full `bucket.scope.collection` against the document location. |
| Two finders on the same repository return data from different scopes. | One finder has method-level annotations. | Inspect annotations on each method and the precedence table. |
| Changing an annotation throws a collection-not-found error. | The scope/collection has not been created or the scope–collection pair is invalid. | Check resources, names, and permissions on Couchbase Server. |
| Query finder fails while `findById` still works. | Missing SQL++ index or Query permissions on the target collection. | Check the query, indexes, and permissions. |
| Dev profile sets a new scope, yet the repository still reads the old scope. | Entity/interface/method annotations override configuration. | Trace the precedence order and runtime configuration. |
| `@Query` reads a different collection than specified by annotations. | Custom query hardcodes the keyspace. | Use appropriate SpEL or fix the source SQL++ statement. |
| `save` to archive does not appear in current. | Both collections store documents independently. | Design a synchronization/migration flow if actually needed. |

### Checklist Before Finalizing Changes

1. Identify the expected bucket, scope, and collection for each group of operations.
2. Check annotations on entities, repository interfaces, and individual methods.
3. Check runtime overrides via `CouchbaseTemplate` or `DynamicProxyable`.
4. Verify that the scope/collection exists and has proper permissions granted.
5. Create/verify SQL++ indexes on the effective collection for query finders.
6. Inventory existing data; if changing storage targets, plan migration/copying and handle concurrent writes during the transition.

## 12. Code-Reading Exercise

Assume bucket `shop`, baseline configured scope `_default`, and the following code:

```java
@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;
}

@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByStatus(String status);

    @Scope("archive")
    @Collection("orders_history")
    List<OrderDocument> findByIdStartingWith(String prefix);
}
```

Answer:

1. Where does `orderRepository.findById("order::1001")` read from?
2. Where does `orderRepository.findByStatus("NEW")` read from?
3. Where does `orderRepository.findByIdStartingWith("order::")` read from?
4. If the baseline configured scope changes from `_default` to `commerce_dev`, do those three calls automatically change their scope?
5. If `archive.orders_history` does not yet exist on the server, do the annotations automatically create it?

**Answers:**

1. `shop.commerce.orders`: the repository declares the active collection.
2. `shop.commerce.orders`: the method does not override it.
3. `shop.archive.orders_history`: method annotations take higher precedence than interface annotations.
4. No. The entity/interface already chose `commerce`, and the third method chose `archive`; both have higher precedence than baseline configuration.
5. No. You must create the scope/collection, grant permissions, and create indexes when required by queries.

## Key Takeaways

An **entity** declares the default storage target for a document type. A **repository interface** can override the entity for all operations via that repository. A **repository method** can override the interface just for calls to that method. When dynamic scope selection is needed, template APIs or repositories supporting `withScope`/`withCollection` take even higher precedence. Always determine the effective keyspace before troubleshooting data, SQL++, index, or permission issues.

### References

- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): annotation placement, valid combinations, and precedence order.
- [Spring Data Couchbase — Scope Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/Scope.html): package and valid annotation targets.
- [Spring Data Couchbase — Collection Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/Collection.html): package and valid annotation targets.
- [Spring Data Couchbase — Repository Queries](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): query derivation, `@Query`, SQL++, and indexes.
