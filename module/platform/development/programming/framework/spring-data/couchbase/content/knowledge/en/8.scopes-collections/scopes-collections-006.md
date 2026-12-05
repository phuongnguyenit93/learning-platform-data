# Precedence Order Between Configuration, Annotations, and Call-Time Selection in Spring Data Couchbase

When an application uses multiple **scopes** and **collections**, the same Java document class can be accessed through a repository, `CouchbaseTemplate`, or their reactive counterparts. Spring Data Couchbase allows specifying scope/collection at multiple levels: global configuration, entity, repository, repository method, and directly at the call site. These levels can conflict. Without knowing the **precedence order**, an application can easily read the wrong data, write to an unintended collection, or fail during deployment.

This lesson belongs to the **Scopes and Collections** chapter of the `SPRING_DATA_COUCHBASE` module. It focuses on the rules for determining the **final keyspace** of an operation, how to reason when multiple configurations appear together, and how to verify behavior with repositories, Templates, SQL++, and reactive flows.

After this lesson, you will be able to:

- Name the **six precedence levels** documented by Spring Data Couchbase.
- Determine the effective scope/collection from code combining configuration, annotations, and runtime selection.
- Distinguish the outcome when overriding **only the scope**, **only the collection**, or both.
- Recognize when annotations do not govern the keyspace of a custom SQL++ query.
- Diagnose data, index, permission, TTL, CAS, and consistency issues caused by selecting the wrong collection.

## 1. Context: The Same ID Does Not Mean the Same Document

Suppose the `shop` bucket has the following structure:

```text
bucket: shop
├── scope: _default
│   ├── collection: _default
│   └── collection: orders
├── scope: commerce
│   └── collection: orders
├── scope: commerce_dev
│   └── collection: orders
├── scope: archive
│   └── collection: orders_history
└── scope: reporting
    └── collection: orders_snapshot
```

A document with ID `order::1001` in `shop.commerce.orders` is completely independent of a document with the same ID in `shop.archive.orders_history`. KV keys are scoped to a collection; therefore, answering "where does this repository look up the document?" requires knowing the full **bucket, scope, and collection**.

| Component | Example | Where It Comes From |
| --- | --- | --- |
| Bucket | `shop` | Connection/Spring Data configuration or the selected Template. |
| Scope | `commerce` | Default configuration, annotation, or runtime selection API. |
| Collection | `orders` | Mapping/annotation or runtime selection API. |
| Document ID | `order::1001` | `@Id` property or method argument. |

The `@Scope` and `@Collection` annotations select scope/collection; they **do not automatically change the bucket**. Likewise, selecting a different collection does not automatically create resources, copy documents, or migrate indexes.

### One Mandatory Condition: The Scope–Collection Pair Must Be Valid

Couchbase provides the `_default` scope and its corresponding `_default` collection. An administrator-created scope **does not contain a special `_default` collection**.

| Scope | Collection | Usable? |
| --- | --- | --- |
| `_default` | `_default` | Yes. |
| `_default` | `orders` | Yes, if the `orders` collection has been created. |
| `commerce` | `orders` | Yes, if both scope and collection have been created. |
| `commerce` | `_default` | **No**. |

This is why you should never simply switch the scope to a domain scope and assume every operation will find a `_default` collection.

## 2. Official Precedence Order Table

Spring Data Couchbase documents the precedence order **from highest to lowest** as follows:

| Level | Where Specified | API or Syntax | When It Takes Effect |
| --- | --- | --- | --- |
| **1 – highest** | Fluent API on a **single Template operation** | `inScope(...)`, `inCollection(...)` | When `findById`, `findByQuery`, `upsertById`, etc. directly choose a keyspace. |
| **2** | Scope-switched Template/repository instance | `withScope(...)`, `withCollection(...)` | When the operation runs through an object with a selected scope/collection. |
| **3** | Annotation on a **repository method** | `@Scope`, `@Collection` on a finder | For that annotated method. |
| **4** | Annotation on a **repository interface** | `@Scope`, `@Collection` on the interface | For repository operations when not overridden by a higher level. |
| **5** | Annotation on an **entity** | `@Scope`, `@Collection` on the `@Document` class | Baseline value for the document type. |
| **6 – lowest** | Application scope configuration | `getScopeName()` or corresponding Spring Boot property | When no higher-level scope selection is present. |

This order governs **operations managed by Spring Data Couchbase**. It does not mean arbitrary SQL++ strings or direct Couchbase Java SDK calls outside Spring Data automatically apply Java annotations.

You can visualize the target selection process:

```mermaid
flowchart TD
    A["Document read/write operation"] --> B{"Does Fluent Template have inScope/inCollection?"}
    B -->|Yes| C["Use operation's selection"]
    B -->|No| D{"Does object have withScope/withCollection?"}
    D -->|Yes| E["Use selection on object"]
    D -->|No| F{"Annotation on repository method?"}
    F -->|Yes| G["Use value on method"]
    F -->|No| H{"Annotation on repository interface?"}
    H -->|Yes| I["Use value on interface"]
    H -->|No| J{"Annotation on entity?"}
    J -->|Yes| K["Use value on entity"]
    J -->|No| L["Use config/default"]
    C --> M["Combine effective scope + collection"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
    M --> N{"Keyspace pair exists and is valid?"}
    N -->|Yes| O["Execute operation"]
    N -->|No| P["Report error / fix mapping or create resource"]
```

The diagram illustrates the **reasoning precedence path**. In practice, scope and collection may be declared at different levels; evaluate each component separately before combining them into the keyspace.

## 3. Level 6: Application Configuration as the Baseline Value

Spring Boot example:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
  data:
    couchbase:
      bucket-name: shop
      scope-name: commerce_dev
```

Here, `spring.data.couchbase.scope-name` sets the **baseline scope** to `commerce_dev`. Connection, authentication, and cluster access credentials are configured separately per application.

In a project managing `AbstractCouchbaseConfiguration` directly, the baseline scope can be provided via `getScopeName()`:

```java
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;

public class CouchbaseDataConfig extends AbstractCouchbaseConfiguration {

    // Cluster, credentials, and bucket configuration methods omitted.

    @Override
    protected String getScopeName() {
        return "commerce_dev";
    }
}
```

These are **two configuration styles suited to different application setups**; do not assume YAML automatically overrides custom Couchbase configuration beans created by the project.

When an entity carries only `@Collection("orders")` without `@Scope`, the scope typically comes from baseline configuration. For example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;

@Document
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

With the configuration above and no overrides, this entity is read/written at **`shop.commerce_dev.orders`**. If no scope is configured, Spring Data uses Couchbase's default scope per its default configuration.

**Remember:** global configuration is a starting point, not a mandatory rule forced onto every entity and method.

## 4. Level 5: Entity Annotations Beat Global Configuration

If `OrderDocument` also declares `@Scope`:

```java
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    // Fields, constructors, and getters/setters as in the previous example.
}
```

then the entity's selection is **`commerce.orders`**, which takes precedence over `scope-name: commerce_dev` in YAML.

This is useful when a document type always belongs to a fixed scope, but can be surprising when an application uses the same build artifact across multiple environments. For example, production uses scope `commerce` while dev uses scope `commerce_dev`: if `@Scope("commerce")` is written on the entity, the dev profile property alone will not switch that entity to `commerce_dev`.

**Design rule:** if you want the scope to vary by profile, consider declaring only `@Collection` on the entity and letting the scope come from configuration. If the entity truly must always live in one fixed scope, declaring `@Scope` explicitly makes sense.

> Regarding imports: Couchbase's `@Scope` and `@Collection` annotations belong to the `org.springframework.data.couchbase.repository` package. Do not confuse this `@Scope` with `org.springframework.context.annotation.Scope` used for Spring bean lifecycle configuration.

## 5. Level 4: Repository Interface Annotations Beat Entity Annotations

A repository can specify its own scope:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Scope("reporting")
@Collection("orders_snapshot")
public interface OrderReportRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByStatus(String status);
}
```

Assuming `OrderDocument` declares `@Scope("commerce")` and `@Collection("orders")`, when calling:

```java
OrderDocument snapshot = orderReportRepository
    .findById("order::1001")
    .orElseThrow();
```

the repository selects **`shop.reporting.orders_snapshot`**, because repository interface annotations take precedence over entity annotations.

The advantage of this level is that **the same entity** can be used through two repositories targeting two keyspaces with compatible schemas. The drawback is that anyone reading a service must know which repository is injected; sharing an ID and Java class does not mean the data lives in the same collection.

One non-negotiable condition: document metadata, indexes, permissions, and data structure in the target collection must match the operation. Annotations do not copy documents from `commerce.orders` to `reporting.orders_snapshot`.

## 6. Level 3: Method Annotations Beat Repository Interface Annotations

An individual method can specify a different scope and collection from the rest of the repository:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    // No separate annotation: uses commerce.orders.
    List<OrderDocument> findByCustomerId(String customerId);

    // This specific query uses archive.orders_history.
    @Scope("archive")
    @Collection("orders_history")
    List<OrderDocument> findByStatus(String status);
}
```

Prediction table assuming bucket `shop`:

| Call | Selected Target | Why? |
| --- | --- | --- |
| `orderRepository.findById("order::1001")` | `shop.commerce.orders` | No override on the `findById` method. |
| `orderRepository.findByCustomerId("customer::42")` | `shop.commerce.orders` | Interface selects `commerce`/`orders`. |
| `orderRepository.findByStatus("ARCHIVED")` | `shop.archive.orders_history` | Method annotation overrides the interface. |

Only the `findByStatus` method targets the archive. `save`, `findById`, and other methods do not automatically switch to the archive.

**Easy to miss in code reviews:** the method name `findByStatus` does not indicate that it reads from the archive. In real projects, choose a descriptive name such as `findArchivedByStatus` if supported by query derivation, or extract a dedicated repository to avoid accidental access.

## 7. Level 2: withScope()/withCollection() Beat Method Annotations

A repository can extend `DynamicProxyable<RepositoryType>` to create a repository instance with a scope/collection chosen at call time:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.DynamicProxyable;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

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

Normally:

```java
List<OrderDocument> archived =
    orderRepository.findByStatus("ARCHIVED");
```

returns results from `shop.archive.orders_history` due to the method-level annotation.

If you need to invoke the same finder on the active collection:

```java
List<OrderDocument> confirmed = orderRepository
    .withScope("commerce")
    .withCollection("orders")
    .findByStatus("CONFIRMED");
```

the results come from **`shop.commerce.orders`**, because `withScope/withCollection` takes **higher precedence than method annotations**.

You can store the configured proxy in a variable for use within a processing scope:

```java
OrderRepository historyRepository = orderRepository
    .withScope("archive")
    .withCollection("orders_history");

List<OrderDocument> history =
    historyRepository.findByStatus("ARCHIVED");
```

The generic parameter in `DynamicProxyable<OrderRepository>` must be **the current repository interface type**, ensuring return values remain of type `OrderRepository` with all its finders available.

**Do not misunderstand:** calling `withScope()` does not update a global configuration variable; it returns an object used to execute operations with the corresponding selection. The original repository instance retains the routing defined by its mapping/configuration.

### Do withScope()/withCollection() Apply to Templates Too?

Spring Data Couchbase may also support `withScope()/withCollection()` methods on compatible Template/operations objects. Unlike the highest-precedence fluent operation, this sets the scope for the **operations instance**; a specific `inScope()/inCollection()` call still takes higher precedence.

Only use APIs present on the exact Template type and Spring Data version you are deploying; check the Javadoc if refactoring from a repository to a Template or vice versa.

## 8. Level 1: Template's inScope()/inCollection() Beat All Lower Levels

`CouchbaseTemplate` provides fluent operations. When selecting a scope directly on a single operation, that choice holds the highest precedence in the table.

Suppose the `OrderDocument` entity is mapped to `commerce.orders`; a single archive lookup can be written as:

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

OrderDocument archived = couchbaseTemplate
    .findById(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .one("order::1001");
```

The target is **`shop.archive.orders_history`**, even though the entity has `@Scope("commerce")` and `@Collection("orders")`.

Similarly, a property-based query:

```java
import java.util.List;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query filter = Query.query(
    QueryCriteria.where("status").is("ARCHIVED")
);

List<OrderDocument> archived = couchbaseTemplate
    .findByQuery(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .matching(filter)
    .all();
```

Method ordering in the fluent chain must also match the returned interfaces in your specific Spring Data version; do not assume fluent options can be chained in arbitrary order.

### How Long Does a Template Selection Last?

```java
OrderDocument archived = couchbaseTemplate
    .findById(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .one("order::1001");

OrderDocument current = couchbaseTemplate
    .findById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one("order::1001");
```

Two consecutive operations target **two different collections**. The first call does not modify entity annotations or permanently "lock" the Template to the archive.

## 9. Building the Result Table: When All Levels Appear Together

To solidify precedence, consider an example containing every level.

**Baseline configuration:**

```yaml
spring:
  data:
    couchbase:
      bucket-name: shop
      scope-name: commerce_dev
```

**Entity:**

```java
@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;
    // Other fields omitted.
}
```

**Repository:**

```java
@Scope("reporting")
@Collection("orders_snapshot")
public interface OrderReportRepository
        extends CouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<OrderReportRepository> {

    @Scope("archive")
    @Collection("orders_history")
    List<OrderDocument> findByStatus(String status);
}
```

**Operations to compare:**

| Case | Call or Selection Level | Effective Scope | Effective Collection |
| --- | --- | --- | --- |
| A | Entity accessed via Template with no overrides | `commerce` | `orders` |
| B | `orderReportRepository.findById(id)` | `reporting` | `orders_snapshot` |
| C | `orderReportRepository.findByStatus("ARCHIVED")` | `archive` | `orders_history` |
| D | `orderReportRepository.withScope("commerce").withCollection("orders").findByStatus("CONFIRMED")` | `commerce` | `orders` |
| E | Template `findById(OrderDocument.class).inScope("archive").inCollection("orders_history").one(id)` | `archive` | `orders_history` |

Explanation:

- A: configuration `commerce_dev` is overridden by `@Scope("commerce")` on the entity.
- B: repository interface overrides the entity.
- C: method overrides the interface.
- D: repository instance created via `withScope/withCollection` overrides even the method.
- E: fluent operation on Template picks the exact keyspace; this is the highest level.

**Be careful when comparing A and E:** those are Template operations, while B/C/D are repository operations. Sharing the same entity class does not create a "single unified scope" across all access paths.

### A Practical Tip for Reading Code

When encountering a confusing call, trace these in order:

1. **The invoked object:** original repository, repository with `withScope`, baseline Template, or separately configured Template?
2. **Call level:** are `inScope()/inCollection()` present directly on the fluent operation?
3. **Repository method:** does it have its own annotations?
4. **Repository interface:** does it have annotations?
5. **Entity:** does it have annotations?
6. **Config:** which profile's baseline scope is currently loaded?

Then determine the **effective scope and effective collection**, combine them with the object's bucket, and verify the resources on the server.

## 10. Partial Overrides: Scope and Collection Must Be Evaluated Separately

This is where mistakes happen most often. Spring Data allows some mechanisms to specify **only scope** or **only collection** without requiring both. Therefore, do not treat every selection as an atomic `bucket.scope.collection` string replaced all at once.

Example repository:

```java
@Scope("commerce")
@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<OrderRepository> {
}
```

If you call only:

```java
OrderRepository selected =
    orderRepository.withScope("archive");
```

you have requested the `archive` scope, while the collection may still be taken from the repository's effective annotation or default (such as `orders`). The example structure above does not have `archive.orders`, only `archive.orders_history`. Consequently, the operation may fail or read the wrong place if you do not check the final collection.

A clearer approach:

```java
OrderRepository selected = orderRepository
    .withScope("archive")
    .withCollection("orders_history");
```

Conversely, overriding only the collection:

```java
OrderRepository selected =
    orderRepository.withCollection("orders_snapshot");
```

only makes sense if the `orders_snapshot` collection actually exists in the **effective scope** of that object. Never assume the collection name alone causes the system to pick the `reporting` scope.

### Rules to Avoid Conflicts

- Treat scope and collection as **two separate values to determine** when analyzing an operation.
- When switching from one business domain to another, specify **both `withScope` and `withCollection`**, or both `inScope` and `inCollection`.
- When overriding only one component, verify the other component in active metadata/configuration and confirm the resulting pair exists.
- Never use the `_default` collection inside a custom scope; Couchbase does not support that pair.

## 11. Custom SQL++ Queries Are a Special Case to Distinguish

The precedence order above applies to **Spring Data's** keyspace selection mechanisms. However, a hand-written SQL++ statement with a hardcoded path in `FROM` is sent to the Query Service with that exact SQL++ text.

Query Workbench examples:

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "CONFIRMED";
```

and:

```sql
SELECT META(h).id AS documentId, h.status
FROM `shop`.`archive`.`orders_history` AS h
WHERE h.status = "ARCHIVED";
```

When a repository method uses `@Query` and hardcodes a keyspace in `FROM`, you cannot assume `@Scope` or `withCollection` will automatically rewrite the SQL++ string. Inspect **the final generated query** or the query you wrote.

For queries where Spring Data should generate the entity's `SELECT/FROM` portion, use documented SpEL expressions such as `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` instead of manually concatenating paths. Example:

```java
import org.springframework.data.couchbase.repository.Query;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND status = $1")
List<OrderDocument> findWithStatus(String status);
```

Depending on version and entity mapping, Spring Data may add type-discriminator fields such as `_class`. When migrating data via the raw SDK, ensure metadata is preserved so repository queries continue mapping documents properly.

### Indexes Follow the Collection, Not Annotations

```sql
CREATE INDEX ix_current_status
ON `shop`.`commerce`.`orders`(status);

CREATE INDEX ix_history_status
ON `shop`.`archive`.`orders_history`(status);
```

If a method is routed to `archive.orders_history`, an index on `commerce.orders` will not help the Query Service query the history collection. Property-based query finders require appropriate indexes on the exact keyspace; meanwhile, `findById` is a key-based KV operation and typically does not require a secondary SQL++ index.

## 12. Does This Mechanism Stay the Same in Reactive Mode?

Yes. Spring Data Couchbase supports `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate` for non-blocking processing models. Scope/collection selection rules still apply.

Example reactive repository:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.couchbase.repository.DynamicProxyable;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;
import reactor.core.publisher.Flux;

@Scope("commerce")
@Collection("orders")
public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<ReactiveOrderRepository> {

    @Scope("archive")
    @Collection("orders_history")
    Flux<OrderDocument> findByStatus(String status);
}
```

Two calls:

```java
Flux<OrderDocument> history = reactiveOrderRepository
    .findByStatus("ARCHIVED");

Flux<OrderDocument> current = reactiveOrderRepository
    .withScope("commerce")
    .withCollection("orders")
    .findByStatus("CONFIRMED");
```

- `history` uses the method-level selection.
- `current` uses the runtime proxy, which has higher precedence than the method.
- The return type is `Flux`, consumed under Reactor semantics; merely creating the publisher does not confirm the query has run and completed.

Keyspace selection **does not change** merely by switching from synchronous to reactive. However, SQL++ queries still require appropriate indexes, permissions, and consistency, and the application must handle reactive streams properly.

## 13. Operational Consequences of Choosing the Wrong Precedence Level

### Wrong Data Location

If a flow expects `shop.commerce.orders` but is overridden by a repository annotation to `shop.reporting.orders_snapshot`, `findById` may return empty even though the key exists elsewhere. Checking the full `bucket.scope.collection` tuple is faster than searching by ID alone.

### Missing or Mismatched Indexes

A property-based finder may work on the default collection yet fail on a collection chosen via `withCollection` because the index exists only on the old collection. Prepare independent indexes for the new keyspace.

### Access Permissions

Couchbase RBAC can restrict access at the bucket/scope/collection level. A service account with permissions on `commerce.orders` does not necessarily have permissions on `archive.orders_history`. Runtime selection **does not elevate privileges**.

### TTL, CAS, and Transactions

- **TTL/expiry:** expiration is tied to the document and active policy; switching collections does not automatically preserve an old document's expiry.
- **CAS:** documents in each collection have independent CAS values. Two documents sharing a key in two locations do not share a version.
- **Transactions:** use appropriate transaction APIs if multiple operations must succeed or fail together; selecting scope/collection does not create transactions.
- **Consistency:** after a KV write, a SQL++ query may take time for indexes to catch up. Do not jump to "wrong collection" if you have already verified the keyspace and the query simply has not seen the new data yet.

### Do Not Pass Arbitrary Keyspaces from Requests

If an application lets HTTP users pass arbitrary `scopeName` and `collectionName` values straight into `withScope()/withCollection()`, the system may expose data outside intended business boundaries if service account permissions are too broad. Map allowed selections from business context, enforce authorization checks, and apply least-privilege RBAC in Couchbase.

## 14. Verification and Troubleshooting Methodology

Quick symptom reference table:

| Symptom | Likely Precedence-Related Cause | How to Verify |
| --- | --- | --- |
| Dev profile sets `commerce_dev`, yet operations still read `commerce`. | Entity/repository/method has `@Scope("commerce")` overriding config. | Check annotations and active profile. |
| Repository `findById` and a finder return data from two different collections. | The finder has method-level annotations. | Inspect method annotations and compare with interface. |
| A finder call ignores its method-level annotation. | Repository is invoked through `withScope()/withCollection()`. | Inspect the proxy object being used. |
| Template queries a different collection than the entity's annotations. | Fluent `inScope()/inCollection()` overrides entity annotations. | Inspect the exact Template operation chain. |
| Switching scope at runtime throws collection-not-found. | Only scope was overridden, leaving an invalid collection name. | Verify the effective scope/collection pair. |
| KV `findById` succeeds, but `findByStatus` query fails. | Missing index or permissions on the target collection. | Check SQL++, indexes, and RBAC. |
| `@Query` still reads the old keyspace despite annotation changes. | `FROM` clause is hardcoded. | Inspect the final SQL++ and consider SpEL. |
| `save` in archive does not affect active data. | Two collections are independent; annotations are not migrations. | Build a separate copy/move workflow. |

An ordered verification process:

1. **Identify the actual object invoked:** base repository, proxy with `withScope`, base Template, or separately configured Template? Trace the code branch leading to the call.
2. **Check direct call-site selection:** are `inScope/inCollection` or `withScope/withCollection` present?
3. **Read annotations in order:** method → repository interface → entity.
4. **Check baseline configuration:** active profile, properties, and Java config.
5. **Assemble the keyspace:** determine the bucket from Template/config, plus effective scope and collection; verify they exist on the server.
6. **Test KV by ID** with a known key; if property queries fail, inspect the final SQL++, indexes, RBAC, and consistency.
7. **Check old/new write paths:** if changing the target across a deployment, has old data been migrated or synchronized yet?

In internal logs, you may log permitted metadata such as bucket, scope, collection, repository name, operation type, and error codes. Avoid logging credentials or sensitive personal data.

## 15. Precedence Reasoning Exercises

### Scenario 1: Configuration vs. Entity Conflict

Configuration has `scope-name: commerce_dev`; entity has `@Scope("commerce")` and `@Collection("orders")`. No other overrides exist.

**Question:** Where does a repository based on this entity read from?

**Answer:** `shop.commerce.orders` (assuming bucket `shop`). Entity annotations take precedence over configuration.

### Scenario 2: Interface vs. Method Conflict

Interface has `@Scope("commerce")`, `@Collection("orders")`; method `findByStatus` has `@Scope("archive")`, `@Collection("orders_history")`.

**Question:** Do `findById` and `findByStatus` use the same keyspace?

**Answer:** No. `findById` uses `commerce.orders`, whereas `findByStatus` uses `archive.orders_history`.

### Scenario 3: DynamicProxyable Overriding Method

Same repository as above, but called as:

```java
orderRepository.withScope("commerce")
    .withCollection("orders")
    .findByStatus("CONFIRMED");
```

**Answer:** `shop.commerce.orders`. Proxy selection overrides method annotations.

### Scenario 4: Template Overriding Entity

Entity is positioned at `commerce.orders`, yet called as:

```java
couchbaseTemplate.findById(OrderDocument.class)
    .inScope("archive")
    .inCollection("orders_history")
    .one("order::1001");
```

**Answer:** `shop.archive.orders_history`. Fluent Template operations hold the highest precedence.

### Scenario 5: Changing Only the Scope

Repository defaults to `commerce.orders`. At runtime `withScope("archive")` is called, while `archive` only has the `orders_history` collection.

**Answer:** You cannot assume the call is valid. You must determine the effective collection; the explicit approach is pairing it with `withCollection("orders_history")`.

### Scenario 6: Hardcoded Keyspace in Query

Method has `@Scope("archive")`, yet a custom `@Query` uses `FROM` with the path `shop.commerce.orders`.

**Answer:** You must inspect the final SQL++. Never assume annotations rewrite a hardcoded `FROM` clause; use Spring Data-supported keyspace mapping in queries or update the SQL++.

## Key Takeaways

**Precedence order in Spring Data Couchbase:** Fluent Template's `inScope()/inCollection()` → Template/repository instance's `withScope()/withCollection()` → repository method annotations → repository interface annotations → entity annotations → baseline scope configuration.

In practice, deduce the **scope and collection of each operation**, verify that the pair has been provisioned, and then verify permissions, SQL++, indexes, and data in that collection. Annotations or target-selection APIs do not automatically create collections, migrate documents, or guarantee consistency across multiple operations.

## References

- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): documented precedence order and ways to select scope/collection.
- [Spring Data Couchbase — @Scope Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/Scope.html): package, targets, and attributes of the annotation.
- [Spring Data Couchbase — @Collection Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/Collection.html): package, targets, and attributes of the annotation.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `spring.data.couchbase.scope-name`, `spring.data.couchbase.bucket-name`.
- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): ID-based KV operations, SQL++ for finders, and index requirements.
