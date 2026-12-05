# Separating Repositories or Templates for Multiple Buckets in Spring Data Couchbase

When developing a system with **Spring Data Couchbase**, data organization does not stop at scopes and collections. There are cases where **active orders**, **audit events**, and **archived data** must reside in **different buckets** to enforce distinct resource allocations, access permissions, or operational lifecycles. In those scenarios, changing `@Scope`, `@Collection`, or calling `inScope()` is **not enough**: the application must select the right **`CouchbaseClientFactory`**, **`CouchbaseTemplate`**, or **repository mapped to the corresponding bucket**.

This lesson belongs to the **Scopes and Collections** chapter of the `SPRING_DATA_COUCHBASE` module. We will design a multi-bucket access architecture, explain Spring Data APIs for mapping repositories, separate Templates at the service layer, and extend the pattern to reactive flows. The final sections analyze SQL++, indexes, TTL, CAS, transactions, authorization, and testing scenarios so you never read from or write to the wrong bucket.

After this lesson, you will be able to:

- Distinguish **bucket selection** from **scope/collection selection**.
- Understand why one `CouchbaseClientFactory` is bound to one bucket.
- Create separate Templates per bucket and inject them via `@Qualifier`.
- Use `RepositoryOperationsMapping` with `map`, `mapEntity`, and `setDefault`.
- Understand the role of `@EnableCouchbaseRepositories(couchbaseTemplateRef = ...)` as an alternative strategy.
- Design safe routing, even when one entity has multiple repositories or when using reactive APIs.
- Evaluate the impact of multiple buckets on indexes, permissions, consistency, expiry, CAS, transactions, and migration.

## 1. When Should You Separate Buckets?

Suppose an e-commerce platform has three data groups:

```text
Couchbase cluster
├── bucket: shop-live
│   ├── scope: commerce
│   │   ├── collection: orders
│   │   └── collection: customers
│   └── scope: catalog
│       └── collection: products
├── bucket: shop-audit
│   └── scope: operations
│       └── collection: audit_events
└── bucket: shop-archive
    └── scope: archive
        └── collection: orders_history
```

Example business requirements:

| Data | Keyspace | Notable Characteristics |
| --- | --- | --- |
| Active orders | `shop-live.commerce.orders` | Frequent reads/writes, low-latency requirements. |
| Customers | `shop-live.commerce.customers` | Business data requiring access control. |
| Audit events | `shop-audit.operations.audit_events` | Append-heavy writes, audit queries, distinct retention policy. |
| Historical orders | `shop-archive.archive.orders_history` | Infrequent writes, periodic queries, distinct storage lifecycle. |

Separating buckets is useful when distinct **bucket-level** settings are required—such as storage resources, replicas, default expiry, backup schedules, quotas, or permissions. However, **never create a separate bucket just because another Java entity was added**. If two datasets share the same resource and operational policies, separate scopes/collections inside one bucket are usually simpler.

### Differences Between Multiple Collections and Multiple Buckets

| What You Want to Do | How to Implement |
| --- | --- |
| Same bucket, switch from `commerce.orders` to `archive.orders_history` | `@Scope/@Collection`, `inScope/inCollection`, or `withScope/withCollection`. |
| Switch from `shop-live` to `shop-audit` | Select a **client factory/Template/repository mapped to the other bucket**. |
| Query SQL++ across multiple collections | Use full keyspaces in the query with appropriate permissions. |
| Move data to another bucket | Requires a **copy/migrate workflow**; changing mappings does not move data. |

**Core limitation:** `inScope("operations")` and `inCollection("audit_events")` only select a scope/collection **within the bucket already bound to the Template**. They do not turn `shop-live` into `shop-audit`.

## 2. Spring Data Components Involved in Bucket Selection

A repository/Template operation typically passes through these components:

```mermaid
flowchart TD
    A["Service / Repository call"] --> B{"Repository or Template?"}
    B -->|Repository| C["RepositoryOperationsMapping / repository config"]
    B -->|Template| D["Injected CouchbaseTemplate"]
    C --> D
    D --> E["CouchbaseClientFactory"]
    E --> F["Bucket bound to factory"]
    F --> G["Mapped/selected Scope + Collection"]
    G --> H["KV or SQL++"]
```

### 2.1. CouchbaseClientFactory

`CouchbaseClientFactory` is the Spring Data abstraction used to access managed Couchbase SDK objects. According to the Spring Data Couchbase Javadoc, **one client factory is bound to one bucket**.

You can picture it as:

```text
CouchbaseClientFactory(shop-live)  -> bucket shop-live
CouchbaseClientFactory(shop-audit) -> bucket shop-audit
CouchbaseClientFactory(shop-archive) -> bucket shop-archive
```

A factory can provide a default scope or produce scope-specific variants, but **`withScope()` on a factory is not `withBucket()`**.

### 2.2. CouchbaseTemplate and ReactiveCouchbaseTemplate

`CouchbaseTemplate` uses a factory and converter to perform entity mapping. If a Template is constructed with the `shop-audit` factory, its operations target the `shop-audit` bucket.

`ReactiveCouchbaseTemplate` plays the analogous role in the reactive model, returning `Mono` and `Flux`.

### 2.3. RepositoryOperationsMapping

Spring Data repositories do not all have to use the same Template. `RepositoryOperationsMapping` determines **which repository interface or domain entity is backed by which `CouchbaseOperations`**.

There are three ways to map:

- `map(RepositoryInterface.class, operations)`: maps **a specific repository interface**.
- `mapEntity(Entity.class, operations)`: maps **repositories without a direct mapping** that manage that entity.
- `setDefault(operations)`: replaces the default Template for repositories with no specific mapping.

This is the **Template/bucket selection order for repositories**. It is separate from the **scope/collection selection order within a bucket** via annotations or fluent APIs.

## 3. Defining Entities and Repositories for Each Bucket

First, create simple entities. The Java examples use the illustrative package `example.shop`; in real projects, place them according to your architecture conventions.

### 3.1. Active Orders in the shop-live Bucket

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

    public OrderDocument() {}

    // Constructors, getters, and setters omitted.
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerId(String customerId);
}
```

### 3.2. Audit Events in the shop-audit Bucket

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("operations")
@Collection("audit_events")
public class AuditEventDocument {

    @Id
    private String id;

    private String actorId;
    private String action;
    private Instant occurredAt;

    public AuditEventDocument() {}

    // Constructors, getters, and setters omitted.
}
```

Repository:

```java
import java.time.Instant;
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface AuditEventRepository
        extends CouchbaseRepository<AuditEventDocument, String> {

    List<AuditEventDocument> findByActorId(String actorId);

    List<AuditEventDocument> findByOccurredAtAfter(
        Instant from
    );
}
```

**Note:** Spring Data Couchbase's `@Scope` and `@Collection` annotations belong to `org.springframework.data.couchbase.repository`, **not** `org.springframework.data.couchbase.core.mapping`.

When repositories are configured to use the right buckets:

| Repository | Entity | Bucket | Scope | Collection |
| --- | --- | --- | --- | --- |
| `OrderRepository` | `OrderDocument` | `shop-live` | `commerce` | `orders` |
| `AuditEventRepository` | `AuditEventDocument` | `shop-audit` | `operations` | `audit_events` |

What determines the **bucket** name is the Template mapped to the repository; entity annotations only select the scope/collection.

## 4. Default Configuration in Spring Boot: One Bucket First

A typical Spring Boot application can configure the primary bucket:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: ${COUCHBASE_USERNAME}
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: shop-live
```

This configuration selects the primary bucket `shop-live`. It does **not** mean Spring Boot will automatically detect extra buckets simply by listing more bucket names without defining their corresponding factories/Templates.

In a multi-bucket design:

1. Pick one default bucket for repositories without custom routing.
2. Create dedicated ClientFactories and Templates for additional buckets.
3. Map the required repositories to the Templates bound to the right buckets.
4. If services call Templates directly, inject them explicitly by bean name.

When an application extends `AbstractCouchbaseConfiguration`, it defines `getBucketName()` for the default bucket; additional Templates/factories are created in Java configuration. Choose **one configuration strategy consistent** with how Spring Boot manages beans in your project to avoid duplicate beans or unintended auto-configuration overrides.

## 5. Approach 1: RepositoryOperationsMapping for Different Buckets

This is the mechanism directly documented by Spring Data Couchbase for multi-bucket repositories.

### 5.1. Official Hook

When using `AbstractCouchbaseConfiguration`, override the hook:

```java
@Override
protected void configureRepositoryOperationsMapping(
        RepositoryOperationsMapping mapping) {

    // Map repository/entity to CouchbaseOperations on another bucket.
}
```

Import package:

```java
import org.springframework.data.couchbase.repository.config.RepositoryOperationsMapping;
```

The hook receives a mapping pre-populated with the **default Template** for repositories. You add the mappings you need without rebuilding the entire repository infrastructure manually.

### 5.2. Complete Illustrative Configuration Example

The example below intentionally uses `shop-live` as the default bucket and creates a second Template for `shop-audit`. It follows the API structure described in Spring Data Couchbase documentation; when adapting to a real project, verify security configuration, bean lifecycles, and your Spring Data version.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.CouchbaseClientFactory;
import org.springframework.data.couchbase.SimpleCouchbaseClientFactory;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.convert.MappingCouchbaseConverter;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;
import org.springframework.data.couchbase.repository.config.RepositoryOperationsMapping;

@Configuration
@EnableCouchbaseRepositories(basePackages = "example.shop")
public class MultiBucketCouchbaseConfig
        extends AbstractCouchbaseConfiguration {

    @Override
    public String getConnectionString() {
        return "couchbase://localhost";
    }

    @Override
    public String getUserName() {
        return System.getenv("COUCHBASE_USERNAME");
    }

    @Override
    public String getPassword() {
        return System.getenv("COUCHBASE_PASSWORD");
    }

    @Override
    public String getBucketName() {
        return "shop-live";
    }

    @Override
    protected void configureRepositoryOperationsMapping(
            RepositoryOperationsMapping mapping) {

        // This factory is bound to the shop-audit bucket.
        CouchbaseClientFactory auditFactory =
            new SimpleCouchbaseClientFactory(
                getConnectionString(),
                authenticator(),
                "shop-audit"
            );

        CouchbaseTemplate auditOperations =
            new CouchbaseTemplate(
                auditFactory,
                new MappingCouchbaseConverter()
            );

        // Specific mapping for AuditEventRepository takes precedence.
        mapping.map(AuditEventRepository.class, auditOperations);

        // OrderRepository and other unmapped repositories:
        // continue using the default template for shop-live.
    }
}
```

**Important for production:**

- The example constructs factory/template inside the hook directly to highlight the mapping mechanism; real projects should manage factory/connection **lifecycles**, reuse a converter configured with custom conversions/callbacks/encryption if needed, and verify Spring Boot auto-configuration semantics.
- Never hardcode real usernames/passwords. Use a secrets manager or environment-specific Spring configuration.
- Do not name helper beans `couchbaseTemplate` or `couchbaseClientFactory` arbitrarily if they could collide with default bean creation.
- If you also define extra Templates via `@Bean`, avoid accidentally creating **two** out-of-sync Templates for the same bucket unintentionally.
- Provision buckets, scopes, collections, and permissions beforehand; this hook does not provision them automatically.

### 5.3. map, mapEntity, and setDefault: How Do They Differ?

Suppose the system has `OrderRepository`, `AuditEventRepository`, and `AuditSearchRepository`.

```java
// auditOps and liveOps are configured CouchbaseOperations instances.
// Illustrative lines placed inside configureRepositoryOperationsMapping.

mapping.map(
    AuditEventRepository.class, auditOps
);

mapping.mapEntity(
    AuditEventDocument.class, auditOps
);

// Call only when changing the default for the remaining repositories:
mapping.setDefault(liveOps);
```

Mapping resolution order for a repository:

| Precedence | Mechanism | Example |
| --- | --- | --- |
| **1** | `map(Repository.class, operations)` | `AuditEventRepository` uses `auditOps`. |
| **2** | `mapEntity(Entity.class, operations)` | Unmapped repositories using `AuditEventDocument` will use `auditOps`. |
| **3** | `setDefault(operations)` | Repositories without a specific mapping use `liveOps`. |

We can express the rule as a decision function:

```text
When creating a repository:
  If the repository interface has a specific mapping -> choose those operations.
  Else if the entity type has a mapping              -> choose the entity's operations.
  Otherwise                                          -> default operations.
```

This is the **Template and bucket selection** order, not the precedence order of `@Scope`/`@Collection`. Only after the bucket has been chosen does Spring Data apply the operation's scope/collection mapping.

### 5.4. Sharing One Entity Across Multiple Repositories

If one entity type is used for both an active-data repository and an archival-data repository, `mapEntity` cannot distinguish the two repositories because both share the same entity class. Use `map` by **interface**:

```java
mapping.map(
    CurrentOrderRepository.class, liveOps
);

mapping.map(
    ArchivedOrderRepository.class, archiveOps
);
```

This lets the same `OrderDocument` map to different buckets **through two different repositories**, provided documents in both locations have compatible schemas and mapping metadata.

Also verify `@Scope`/`@Collection` on the entity and repositories: the same entity can be reused, though scope/collection names in the two buckets may differ.

## 6. Approach 2: Separate CouchbaseTemplate Beans per Bucket

In services that prefer not to rely on repository mapping, you can create explicitly named Templates and inject them with `@Qualifier`.

### 6.1. Creating Additional Factories and Templates

The example below uses a Spring-managed SDK `Cluster` to create two factories bound to two buckets. Converters and translation services are injected from existing Spring Data configuration.

```java
import com.couchbase.client.java.Cluster;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.CouchbaseClientFactory;
import org.springframework.data.couchbase.SimpleCouchbaseClientFactory;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.convert.MappingCouchbaseConverter;
import org.springframework.data.couchbase.core.convert.translation.TranslationService;

@Configuration
public class ExtraBucketTemplatesConfig {

    @Bean("liveClientFactory")
    public CouchbaseClientFactory liveClientFactory(Cluster cluster) {
        return new SimpleCouchbaseClientFactory(
            cluster, "shop-live", "_default"
        );
    }

    @Bean("auditClientFactory")
    public CouchbaseClientFactory auditClientFactory(Cluster cluster) {
        return new SimpleCouchbaseClientFactory(
            cluster, "shop-audit", "_default"
        );
    }

    @Bean("liveCouchbaseTemplate")
    public CouchbaseTemplate liveCouchbaseTemplate(
            @Qualifier("liveClientFactory") CouchbaseClientFactory factory,
            MappingCouchbaseConverter converter,
            TranslationService translationService) {

        return new CouchbaseTemplate(
            factory, converter, translationService
        );
    }

    @Bean("auditCouchbaseTemplate")
    public CouchbaseTemplate auditCouchbaseTemplate(
            @Qualifier("auditClientFactory") CouchbaseClientFactory factory,
            MappingCouchbaseConverter converter,
            TranslationService translationService) {

        return new CouchbaseTemplate(
            factory, converter, translationService
        );
    }
}
```

**Read the example's constraints carefully:** it requires `Cluster`, `MappingCouchbaseConverter`, and `TranslationService` beans from Spring Data infrastructure, along with a lifecycle management policy for the factories. If a project relies completely on auto-configuration, manually adding `CouchbaseClientFactory` beans may alter default bean conditions. Configure completely, verify the context, and avoid having multiple unqualified beans of the same type; this snippet demonstrates **binding one factory to one bucket**, not a standalone Boot setup for every project.

For projects using `AbstractCouchbaseConfiguration`, many default beans are already created by that base class. Do not add a second configuration class recreating `Cluster` or another `couchbaseTemplate` with the same name without clearly defining ownership.

### 6.2. Injecting the Right Bucket's Template with @Qualifier

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class TwoBucketStore {

    private final CouchbaseTemplate liveTemplate;
    private final CouchbaseTemplate auditTemplate;

    public TwoBucketStore(
            @Qualifier("liveCouchbaseTemplate")
            CouchbaseTemplate liveTemplate,
            @Qualifier("auditCouchbaseTemplate")
            CouchbaseTemplate auditTemplate) {

        this.liveTemplate = liveTemplate;
        this.auditTemplate = auditTemplate;
    }

    public OrderDocument findOrder(String id) {
        return liveTemplate
            .findById(OrderDocument.class)
            .inScope("commerce")
            .inCollection("orders")
            .one(id);
    }

    public AuditEventDocument findAuditEvent(String id) {
        return auditTemplate
            .findById(AuditEventDocument.class)
            .inScope("operations")
            .inCollection("audit_events")
            .one(id);
    }
}
```

When the service calls `liveTemplate`, the bucket is `shop-live`. When it calls `auditTemplate`, the bucket is `shop-audit`. Both calls select scope/collection **inside their respective Template's bucket**.

### 6.3. Why Not Rely Solely on @Primary?

With two Templates of the same type, relying solely on `@Primary` makes it easy for a service to accidentally inject the default bucket's Template if a qualifier is forgotten. For sensitive write paths (audit, archive), prefer injecting **explicitly by name or via dedicated wrappers**.

For example, you can define a domain-level `AuditStore` interface exposing only audit write methods rather than exposing a raw `CouchbaseTemplate` everywhere in the codebase.

## 7. Another Option: @EnableCouchbaseRepositories per Package

Spring Data Couchbase supports the `couchbaseTemplateRef` attribute on `@EnableCouchbaseRepositories`. It specifies the bean name of the `CouchbaseTemplate` that the scanned group of repositories will use.

Example package layout:

```text
example.shop
├── repository
│   ├── live
│   │   └── OrderRepository.java
│   └── audit
│       └── AuditEventRepository.java
└── config
    ├── LiveRepositoriesConfiguration.java
    └── AuditRepositoriesConfiguration.java
```

Configuration for the live group:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;

@Configuration
@EnableCouchbaseRepositories(
    basePackages = "example.shop.repository.live",
    couchbaseTemplateRef = "liveCouchbaseTemplate"
)
public class LiveRepositoriesConfiguration {
}
```

Configuration for the audit group:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;

@Configuration
@EnableCouchbaseRepositories(
    basePackages = "example.shop.repository.audit",
    couchbaseTemplateRef = "auditCouchbaseTemplate"
)
public class AuditRepositoriesConfiguration {
}
```

With this approach, repositories must reside in **non-overlapping packages**. If the same interface is scanned by multiple configurations, duplicate beans or unexpected wiring can occur.

**Two strategies to distinguish:**

- `RepositoryOperationsMapping` fits when you want to control mapping per **interface/entity** inside Spring Data configuration.
- `couchbaseTemplateRef` fits when you want to control mapping per **repository package group**.

Do not blindly combine both "just to be safer" without understanding how each mechanism registers repositories. Pick one consistent strategy, document which repositories belong to which bucket, and verify with integration tests. When using `@EnableCouchbaseRepositories` manually in Spring Boot, ensure default auto-configuration backs off or is narrowed appropriately to avoid duplicate scanning.

## 8. Reactive: Separating ReactiveCouchbaseTemplate and Repository Mapping

For Reactive processing flows, `ReactiveCouchbaseTemplate` also needs a factory bound to its corresponding bucket. Changing the return type to `Mono`/`Flux` does not change the bucket automatically.

Example creating a Reactive Template:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;

// auditFactory, converter, and translationService are already configured.
ReactiveCouchbaseTemplate reactiveAuditTemplate =
    new ReactiveCouchbaseTemplate(
        auditFactory, converter, translationService
    );
```

When using `AbstractCouchbaseConfiguration`, the hook for reactive repositories is:

```java
@Override
protected void configureReactiveRepositoryOperationsMapping(
        ReactiveRepositoryOperationsMapping mapping) {

    mapping.map(
        ReactiveAuditEventRepository.class,
        reactiveAuditTemplate
    );
}
```

In the snippet above, `reactiveAuditTemplate` references an initialized/managed `ReactiveCouchbaseTemplate`, and requires importing:

```java
import org.springframework.data.couchbase.repository.config.ReactiveRepositoryOperationsMapping;
```

Like imperative mapping, the reactive API also supports `map`, `mapEntity`, and `setDefault` in supported versions. When designing the application context, manage reactive beans separately and verify the hook receives the right Template.

Reactive repository:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveAuditEventRepository
        extends ReactiveCouchbaseRepository<AuditEventDocument, String> {

    Flux<AuditEventDocument> findByActorId(String actorId);
}
```

Service using the injected reactive Template:

```java
import reactor.core.publisher.Mono;

public Mono<AuditEventDocument> loadAudit(String id) {
    return reactiveAuditTemplate
        .findById(AuditEventDocument.class)
        .inScope("operations")
        .inCollection("audit_events")
        .one(id);
}
```

To prevent context leakage, never store a mutable "current bucket" Template across concurrent requests. Prefer creating and injecting immutable bucket-specific Templates per configuration, or routing requests through a registry of allowed buckets and their corresponding beans.

**Note on reactive execution:** `Mono` and `Flux` must be consumed within a Reactor pipeline; merely constructing a publisher does not confirm a write/read has finished. Avoid abusing `block()` on the event loop.

## 9. One Entity Across Multiple Buckets: Decide by Access Path

A common problem is active and historical order documents sharing nearly identical schemas while living in two buckets:

```text
shop-live.commerce.orders
shop-archive.archive.orders_history
```

The same `OrderDocument` can be used for both repositories:

```java
public interface CurrentOrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}

public interface ArchivedOrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

Then use repository-interface mapping:

```java
mapping.map(CurrentOrderRepository.class, liveOperations);
mapping.map(ArchivedOrderRepository.class, archiveOperations);
```

**Issue to watch out for:** if the entity has `@Scope("commerce")` and `@Collection("orders")`, those values may still be used on the archive repository even though its Template switched buckets. The archive repository could try accessing `shop-archive.commerce.orders`, whereas the real resource is `shop-archive.archive.orders_history`.

Solve this by choosing one of these options:

- Place scope/collection on each repository interface to override the entity when needed.
- Use dedicated entities (`CurrentOrderDocument`, `ArchivedOrderDocument`) once schemas or lifecycles diverge significantly.
- For specific Template operations, specify `inScope()/inCollection()`.
- Ensure every bucket/scope/collection combination is tested.

Example on the archive repository:

```java
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Scope("archive")
@Collection("orders_history")
public interface ArchivedOrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

This illustrates the independence between two concerns: mapping **repository → bucket** and mapping **repository/entity → scope + collection**.

## 10. Why Doesn't DynamicProxyable Solve Bucket Switching?

`DynamicProxyable<RepositoryType>` adds methods such as `withScope()` and `withCollection()`. They serve to select scope/collection once a repository is already bound to a Template/bucket.

Example:

```java
OrderRepository selected = orderRepository
    .withScope("commerce")
    .withCollection("orders");
```

Suppose `OrderRepository` is mapped to `shop-live`. The chain above stays in the `shop-live` bucket; it has **no** ability to switch to `shop-audit` merely because a scope or collection shares a name.

If deliberate bucket-level routing is required, the service should select **the repository/Template configured for the corresponding bucket**, and then select scope/collection if needed.

### Never Accept Arbitrary Bucket Names from Requests

Wrong example:

```java
// Unsafe and not how a repository changes buckets:
String requestedBucket = request.getBucketName();
// Then trying to concatenate requestedBucket into scope/collection.
```

Map business-allowed values (such as `LIVE`, `AUDIT`, `ARCHIVE`) to the exact managed bean/repository and enforce authorization before executing.

## 11. SQL++ and Indexes in a Multi-Bucket Architecture

SQL++ can reference collections via their full paths:

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop-live`.`commerce`.`orders` AS o
WHERE o.status = "CONFIRMED";
```

```sql
SELECT META(a).id AS documentId, a.actorId, a.action
FROM `shop-audit`.`operations`.`audit_events` AS a
WHERE a.actorId = "user::42";
```

Wrap `shop-live` in backticks because it contains a hyphen. A query using a full keyspace name **does not depend on query context to select that collection**.

### Query Context Is Not Template Bucket Selection

In the Java SDK, you can run `scope.query(...)` within the context of a chosen bucket/scope, or `cluster.query(...)` with a full keyspace. Neither alters the factory bound to Spring Data's `CouchbaseTemplate`.

Especially with custom `@Query`:

```java
@Query("SELECT META(a).id AS id, a.actorId " +
       "FROM `shop-audit`.`operations`.`audit_events` AS a " +
       "WHERE a.actorId = $1")
List<AuditEventDocument> findAuditByActorId(String actorId);
```

If an author hardcodes `FROM` to a specific bucket, changing the Template/repository mapping will not automatically rewrite that SQL++ path. For entity-mapped queries, prefer query derivation or supported SpEL expressions like `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` so Spring Data generates the appropriate SELECT/FROM and mapping conditions.

### Indexes on the Exact Keyspace

```sql
CREATE INDEX ix_live_orders_status
ON `shop-live`.`commerce`.`orders`(status);

CREATE INDEX ix_audit_actor
ON `shop-audit`.`operations`.`audit_events`(actorId);
```

An index on `shop-live.commerce.orders` is not automatically used for `shop-audit.operations.audit_events`. Inspect repository-generated queries with `EXPLAIN` and create suitable indexes in the actual bucket/collection.

**KV and SQL++ differ:** `findById` typically uses key/value lookup and needs no secondary index; property-based finders generally use SQL++ and require indexes. Do not mistake an index error for a bucket-routing error.

## 12. Operations: RBAC, Expiry, CAS, Transactions, and Backups

### 12.1. RBAC: Permissions by Bucket and Sub-Scopes

The account running the Order Service can be granted read/write permissions on `shop-live`; the Audit Service can be granted append-restricted permissions on `shop-audit`. If an application uses a shared credential holding permissions on both buckets, DB RBAC alone will not stop a developer from calling the wrong Template in code.

Combine these practices:

1. Grant Couchbase accounts least-privilege permissions per bucket/scope/collection.
2. Have services use vetted beans/repositories encapsulated behind domain interfaces.
3. When dynamic routing exists, authenticate and authorize before picking a bucket.
4. Audit the actual bucket/scope/collection accessed, without logging tokens or secrets.

### 12.2. TTL/Expiry Under Bucket Policies

Separating buckets fits well when audit, cache, or session data need different retention policies. However:

- Expiry can be set at the document level, collection level, or via bucket policy depending on version/configuration.
- Switching buckets or Templates **does not transfer expiry** from a document in the old location.
- If the target collection has a different `maxTTL` policy, expiry behavior on re-write may change.
- Critical audit data requires an appropriate retention policy; never apply short TTLs simply because it lives in a separate bucket.

### 12.3. CAS and Optimistic Locking

CAS is tied to **a document's version at a specific keyspace**. Two documents with the same ID in `shop-live.commerce.orders` and `shop-archive.archive.orders_history` do not share CAS.

Spring Data supports `@Version` for optimistic locking per use case. However, you cannot use the live record's CAS as proof that updating the archived copy preserves the same version.

### 12.4. Transactions Across Multiple Buckets

Never assume calling `save()` on two repositories in two buckets forms an atomic transaction. Use the version-appropriate transaction API, verify support requirements when touching multiple collections/buckets, and handle retries and idempotency.

If two buckets reside on **two different Couchbase clusters**, never assume a single atomic Couchbase transaction spans both clusters. For distributed workflows, you may need **outbox, saga, or eventual consistency** patterns depending on business requirements.

### 12.5. Backup and Recovery

Separating buckets can support aligned governance policies, yet actual backup/restore behavior depends on Couchbase Server/Capella and operational tooling. Verify backup scope, index definitions, cluster credentials, and recovery point objectives before claiming a bucket can be restored completely independently.

## 13. Same Cluster vs. Different Clusters: Two Different Problems

### 13.1. Multiple Buckets in the Same Couchbase Cluster

A single SDK `Cluster` can be shared across multiple `SimpleCouchbaseClientFactory` instances, each bound to its own bucket:

```java
CouchbaseClientFactory liveFactory =
    new SimpleCouchbaseClientFactory(
        cluster, "shop-live", "_default"
    );

CouchbaseClientFactory auditFactory =
    new SimpleCouchbaseClientFactory(
        cluster, "shop-audit", "_default"
    );
```

When using the same cluster, base connections and the environment can be managed centrally. However, the cluster credential must hold sufficient permissions for every bucket the application accesses.

### 13.2. Buckets Belonging to Two Different Couchbase Clusters

If audit resides on a separate cluster, you need **two `Cluster` instances or two independent client configurations**, each with its own connection string, authentication, lifecycle, and policies.

```text
Cluster A                 Cluster B
  shop-live                shop-audit
    liveFactory              auditFactory
      liveTemplate             auditTemplate
```

Never pass Cluster B's bucket name to a factory bound to Cluster A and expect it to connect across clusters. Selection happens **cluster first, bucket second**, then scope/collection.

For reliability, operations against two clusters have independent latencies, timeouts, and network states. Implement controlled retries, idempotency, and separate error observability per flow.

## 14. Practical Scenario: Writing an Order and Emitting an Audit Event

A service receives a request to update an order status and must record an audit event. One code structure:

```java
@Service
public class OrderCommandService {

    private final OrderRepository orderRepository;
    private final AuditEventRepository auditEventRepository;

    public OrderCommandService(
            OrderRepository orderRepository,
            AuditEventRepository auditEventRepository) {
        this.orderRepository = orderRepository;
        this.auditEventRepository = auditEventRepository;
    }

    public void confirmOrder(String orderId) {
        OrderDocument order = orderRepository
            .findById(orderId)
            .orElseThrow();

        order.setStatus("CONFIRMED");
        orderRepository.save(order);

        AuditEventDocument audit = new AuditEventDocument();
        audit.setId("audit::" + java.util.UUID.randomUUID());
        audit.setActorId("order-service");
        audit.setAction("ORDER_CONFIRMED");
        auditEventRepository.save(audit);
    }
}
```

This snippet illustrates two repositories configured for two buckets. Entity getters/setters were omitted in the earlier model section. **Do not treat this example as a complete production transactional workflow**: if saving the order succeeds while writing the audit event fails, the system ends up in a partial state.

If auditing is mandatory, design a reliable event-emission mechanism—such as a transactional outbox or asynchronous processing with retries and idempotency. Consistency and atomicity guarantees must match the limits of your chosen infrastructure.

### Immediate Service-Layer Verification Checklist

- Order repository maps to `shop-live`.
- Audit repository maps to `shop-audit`.
- `@Scope/@Collection` on each entity points to an existing scope/collection in its respective bucket.
- Indexes and permissions are provisioned for query finders.
- Write calls have appropriate timeouts/retries and partial-failure handling.
- Logs exclude credentials, payment details, and unnecessary user data.

## 15. Testing to Catch Wrong-Bucket Mappings

Integration tests should run against two real buckets in the test environment, not solely mocked repositories. A simple strategy is storing the same document ID in two different keyspaces with distinguishing values.

Example:

```text
shop-live.commerce.orders
  key: order::1001
  status: CONFIRMED

shop-archive.archive.orders_history
  key: order::1001
  status: ARCHIVED
```

Then verify:

1. `CurrentOrderRepository.findById("order::1001")` returns `CONFIRMED`.
2. `ArchivedOrderRepository.findById("order::1001")` returns `ARCHIVED`.
3. Writing via the archive repository does not alter the record in live.
4. A Template injected with `@Qualifier("auditCouchbaseTemplate")` cannot accidentally read `shop-live` just because an entity shares a collection name.
5. Property-based query finders use indexes in the right bucket/collection without Query Service errors.
6. Missing a role on the audit bucket produces an appropriate permission error rather than falling back to the live bucket.
7. When a bucket name is misconfigured or a Template bean is missing, application context startup fails clearly or tests catch it before serving traffic.
8. Reactive paths also route to the intended bucket and are verified with proper subscribers.

**Especially important:** when using `RepositoryOperationsMapping` with multiple levels, write tests covering repository-specific mapping, entity mapping, and default; verify the exact resolution order:

```text
repo-specific map -> entity map -> default operations
```

Do not conflate this order with the `inScope()/withScope()/@Scope` precedence order. One selects the **Template/bucket**; the other selects the **scope/collection**.

## 16. Common Issues and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Added `@Scope("operations")`, yet audit still writes to the live bucket. | Annotation only changes scope, not bucket. | Create an audit Template/factory and map the repository or inject the right bucket's Template. |
| Called `withCollection("audit_events")` but cannot find audit records. | Repository is still on the default bucket. | Check `RepositoryOperationsMapping` and the factory's bucket. |
| A repository hits the wrong bucket despite `mapEntity` being configured. | A higher-precedence `map(Repository.class, ...)` exists. | Check mapping resolution order. |
| `@EnableCouchbaseRepositories` has two configs and creates duplicate repositories. | Overlapping `basePackages` or auto-configuration rescanning. | Narrow scanned packages and check bean/ref names. |
| Multiple `CouchbaseTemplate` beans cause ambiguous injection on startup. | Missing qualifier or clear primary. | Inject with `@Qualifier` and design a consistent default. |
| Adding a custom factory causes the default Template to disappear. | Spring Boot auto-configuration conditions change when custom beans exist. | Inspect the bean graph; declare required Couchbase infrastructure explicitly when needed. |
| `findById` works, while SQL++ finders fail. | Missing index in the new bucket or missing Query permissions. | Inspect the query/`EXPLAIN` and create indexes on the effective keyspace. |
| `@Query` still reads the old bucket. | Custom SQL++ hardcodes `FROM`. | Use SpEL or fix the path, and inspect the final generated query. |
| Writing to the archive bucket does not delete the live record. | Switching Templates is not a migration. | Execute verified copy/move steps with a rollback plan. |
| Reading the same ID across two buckets yields different results. | Each bucket/collection has its own keyspace. | Verify keyspaces and business requirements. |
| Data in one bucket has an unexpected expiry. | Target bucket/collection has a different TTL policy. | Check `maxTTL` and write-time expiry. |
| Audit write fails after order save succeeds. | Two independent commands are not atomic. | Design supported transactions or outbox/saga patterns. |
| Reactive repo returns `Mono` without executing the operation. | Publisher was never consumed; or reactive mapping was not configured separately. | Verify subscription and `configureReactiveRepositoryOperationsMapping`. |
| A bucket lives on another cluster while sharing the same `Cluster` bean. | Factory is bound to the wrong cluster. | Use separate client configuration and manage its lifecycle properly. |

## 17. Code-Reading Exercises

Suppose default bucket `shop-live` contains `commerce.orders` and second bucket `shop-audit` contains `operations.audit_events`. A configuration defines:

```java
@Override
protected void configureRepositoryOperationsMapping(
        RepositoryOperationsMapping mapping) {

    mapping.map(
        AuditEventRepository.class, auditOperations
    );
}
```

where `auditOperations` is a `CouchbaseTemplate` bound to `shop-audit`.

**Question 1:** Which bucket does `OrderRepository.findById(id)` use if no extra mapping exists?

**Answer:** The default bucket `shop-live`, with scope/collection chosen from entity/repository/config.

**Question 2:** Which bucket does `AuditEventRepository.findById(id)` use?

**Answer:** `shop-audit`, because the repo-specific mapping selects `auditOperations`.

**Question 3:** If you add `@Scope("operations")` to `AuditEventDocument` but remove the audit mapping, is it guaranteed to read `shop-audit`?

**Answer:** No. Scope annotations do not switch buckets; the repository may continue targeting `shop-live.operations.audit_events` if the default Template is live.

**Question 4:** Two repositories share `OrderDocument` yet need two different buckets. Is `mapEntity(OrderDocument.class, ops)` enough to distinguish them?

**Answer:** No, because both share the domain entity. Use `map(CurrentOrderRepository.class, liveOps)` and `map(ArchivedOrderRepository.class, archiveOps)`.

**Question 5:** Given a Template call:

```java
auditTemplate.findById(AuditEventDocument.class)
    .inScope("operations")
    .inCollection("audit_events")
    .one("audit::1");
```

**Question:** Which bucket is used?

**Answer:** The bucket bound to `auditTemplate`, namely `shop-audit`. `inScope/inCollection` do not select buckets.

**Question 6:** A SQL++ finder on `shop-audit.operations.audit_events` fails with an index error, while KV `findById` works. What should you check?

**Answer:** Create an appropriate secondary index **on the collection in the audit bucket**, and verify Query Service/RBAC and the actual SQL++ query.

**Question 7:** Writing to live succeeds and then writing to audit fails. Does using two Templates automatically roll back the live write?

**Answer:** No. Two separate commands do not create a transaction; design consistency guarantees based on infrastructure capabilities and business requirements.

**Question 8:** Does calling Couchbase Java SDK's `scope.query()` on the audit bucket automatically change Spring Data's `OrderRepository` mapping?

**Answer:** No. They are two independent access paths; the repository resolves its bucket from Spring Data infrastructure.

## 18. Pre-Deployment Multi-Bucket Checklist

1. **Reason for splitting buckets:** confirm resource, backup, retention, permission, or cluster separation needs; do not split just for a different Java class.
2. **Data model:** document `bucket.scope.collection` explicitly for every entity, repository, and domain flow.
3. **Client factories:** ensure each factory binds to the right bucket; if on different clusters, configure separate clients.
4. **Templates:** create and manage Templates per bucket with proper converters, translation services, and lifecycles.
5. **Repository routing:** choose `RepositoryOperationsMapping` or `couchbaseTemplateRef` per codebase layout, avoiding overlapping scans.
6. **Precedence:** test `map` before `mapEntity`, then fallback/default.
7. **Scope/collection:** verify annotations/fluent APIs still point to real collections inside the selected bucket.
8. **Dependency injection:** use qualifiers; inspect the application context and prevent ambiguous beans.
9. **SQL++ and indexes:** inspect actual queries and verify indexes/RBAC on every keyspace.
10. **Security:** grant accounts only required permissions; never accept arbitrary bucket names from requests.
11. **Data lifecycle:** check expiry, CAS, and differing bucket policies.
12. **Transactions/workflows:** handle partial failures, retries, and idempotency across multiple buckets/clusters.
13. **Testing:** test identical IDs across two buckets, KV/query/reactive paths, and missing permissions.
14. **Migration:** prepare copy workflows, data verification, cutover, and rollback when changing legacy structures.

## Key Takeaways

**The bucket is determined by the `ClientFactory`/Template or repository mapping; scope and collection are selected inside that bucket.** Consequently, `@Scope`, `@Collection`, `inScope`, and `withScope` do not replace multi-bucket configuration. When multiple repositories need different buckets, use `RepositoryOperationsMapping.map/mapEntity/setDefault` or separate repository scanning packages with `couchbaseTemplateRef`; when services use Templates directly, inject beans explicitly with `@Qualifier`. Always verify permissions, indexes, TTL, CAS, transactions, and migration steps on the right bucket.

## References

- [Spring Data Couchbase — Installation & Configuration: Configuring Multiple Buckets](https://docs.spring.io/spring-data/couchbase/reference/couchbase/configuration.html): `configureRepositoryOperationsMapping` and `configureReactiveRepositoryOperationsMapping` hooks with multi-bucket examples.
- [Spring Data Couchbase — RepositoryOperationsMapping Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/config/RepositoryOperationsMapping.html): rules for `map`, `mapEntity`, `setDefault`, and `resolve`.
- [Spring Data Couchbase — CouchbaseClientFactory Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/CouchbaseClientFactory.html): one factory bound to one bucket.
- [Spring Data Couchbase — SimpleCouchbaseClientFactory Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/SimpleCouchbaseClientFactory.html): constructors for cluster, bucket, and scope.
- [Spring Data Couchbase — EnableCouchbaseRepositories Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/config/EnableCouchbaseRepositories.html): `couchbaseTemplateRef` and `basePackages` attributes.
- [Spring Data Couchbase — CouchbaseTemplate Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/CouchbaseTemplate.html): constructors and fluent operations.
- [Spring Data Couchbase — ReactiveCouchbaseTemplate Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ReactiveCouchbaseTemplate.html): reactive Template configuration.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): scope/collection selection mechanisms and precedence order.
