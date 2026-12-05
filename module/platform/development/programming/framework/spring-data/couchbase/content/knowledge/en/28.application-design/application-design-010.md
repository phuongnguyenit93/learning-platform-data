# Managing Multiple Buckets or Clusters Without Mixing Configurations in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **multiple scopes/collections within one bucket**, **multiple buckets within one cluster**, and **multiple independent clusters**, picking the model matching business, data, access, and operational boundaries.
2. Design a typed resource-routing table: business capability → cluster → bucket → scope → collection → repository/template/SDK adapter.
3. Isolate connection strings, credentials, TLS, timeouts, bucket names, and keyspaces per cluster in Spring Boot configuration without relying on globals or ambiguous bean injection.
4. Register multiple `Cluster` and SDK `Collection` beans with explicit `@Qualifier`s and manage single-execution disconnect lifecycles properly.
5. Map Spring Data repositories to different buckets via `RepositoryOperationsMapping` / `ReactiveRepositoryOperationsMapping`, understanding that this mapping **governs only repositories**.
6. Design `CouchbaseTemplate`/`ReactiveCouchbaseTemplate`, `CouchbaseClientFactory`, and SDK adapters across multiple real clusters without assuming `@Collection` or `@Primary` switches clusters automatically.
7. Maintain proper boundaries for SQL++, indexes, TTL, CAS, durability, transactions, and reactive data access.
8. Write integration tests catching wrong-bucket/cluster writes, bad credentials, keyspace query bugs, or tenant leaks, and verifying rollout/failover behavior.
9. Apply checklists for RBAC, secret rotation, metrics, health checks, capacity, backups, migrations, and rollbacks.

This lesson belongs to the **Application Design** chapter of **SPRING_DATA_COUCHBASE**, covering the Couchbase access layer via Spring Data document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection layout, indexes, TTL, CAS, transactions, and reactive APIs. In this environment, **being able to connect does not mean connecting to the right destination**.

> **Core rule:** Every repository and data adapter must have an **explicit, verifiable data target**. Never use a mutable global bucket/cluster, never fall back silently to a default when a target's configuration is missing, and never automatically reroute writes to another cluster just because a request timed out.

## 1. Three Separation Levels Most Often Confused

Couchbase is structured as:

~~~text
Cluster
  ├─ Bucket
  │    ├─ Scope
  │    │    ├─ Collection
  │    │    └─ Collection
  │    └─ Scope
  │         └─ Collection
  └─ Bucket
       └─ Scope
            └─ Collection
~~~

The Java SDK's `Cluster` connects to **one Couchbase cluster**. From a cluster you obtain `Bucket` → `Scope` → `Collection`. In Spring Data, `CouchbaseClientFactory` and templates bind to a specific connection/bucket/scope, while `@Scope`/`@Collection` on entities primarily select sub-levels inside the chosen bucket.

| Model | SDK connection | Boundary | When to choose? |
| --- | --- | --- | --- |
| Multiple collections, one bucket | One `Cluster` | `bucket.scope.collection` | Distinct domain types, shared policies |
| Multiple buckets, one cluster | One `Cluster` | `bucket-a` / `bucket-b` | Distinct quotas, retention, bucket policies, or RBAC |
| Multiple clusters | **Multiple `Cluster` objects** | Separate endpoints and identities | Separate regions, compliance, ownership, topology, or DR |
| Multiple tenants | Per threat model | Scope/collection/bucket/cluster | Verifiable tenant isolation boundary |
| Cross-cluster replication | Multiple SDK connections or XDCR | Usually asynchronous | DR/analytics; no automatic cross-cluster transactions |

**Identical names do not represent the same data.** For instance, two different clusters can both have `shop_live.commerce.orders` and document key `order::123`; they remain **two distinct documents**. An SDK `Cluster` never automatically discovers buckets on another cluster.

~~~mermaid
flowchart LR
    S["Order service"] --> R["OrderStore"]
    S --> A["AuditStore"]
    R --> P["Primary Cluster"]
    A --> Q["Audit Cluster"]
    P --> O["shop_live.commerce.orders"]
    Q --> E["audit_history.events.order_events"]
~~~

### 1.1. Comparing Architectural Options

| Criterion | Collections | Buckets in same cluster | Independent clusters |
| --- | --- | --- | --- |
| Schema / keyspace | Collection isolation | Bucket isolation | Complete isolation |
| Indexes | Per collection | Per bucket/collection | Separate indexes per cluster |
| Bucket quota / retention | Shared bucket | Separable | Fully separate |
| RBAC | Per bucket/scope/collection where supported | Per bucket | Per identity/cluster |
| Failure domain | Shared cluster | Shared cluster | Independent if infrastructure is separated |
| Connection pools / health endpoints | Few | Fewer than multi-cluster | Many |
| Multi-document transactions | Per cluster transaction semantics | Within Server/SDK supported scope | **No single Couchbase transaction spans two clusters** |
| SQL++ queries | Same cluster | Can query multiple keyspaces in same cluster if supported/permitted | Cannot join automatically via one `cluster.query` |
| Operations | Simplest | Moderate | Most complex |

Pick the **fewest separation levels that satisfy business policy**. Never provision a separate cluster merely because an entity is named "Audit" when a separate bucket or scope already satisfies isolation.

### 1.2. Why Use Multiple Buckets?

- Different retention policies, document lifetimes, backups, and quotas.
- One dataset has heavy Query/Index workloads affecting capacity.
- Isolating access privileges by bucket or operations team.
- Independent migration/retention rollouts compared to co-located bucket data.

### 1.3. Why Use Multiple Clusters?

- Different data residency or geographic regions.
- Separate trust boundaries, secrets/identities, and maintenance schedules.
- Isolating failure/capacity domains and independent version upgrades.
- Audit/reporting/DR has different replication and restore procedures than production.
- Distinct administrative ownership across organizations.

**A new cluster is another distributed system:** it increases monitoring, connection, TLS, credential rotation, migration, and operational testing costs.

## 2. Routing Contract: One Capability, One Intentional Write Destination

Example shop data capabilities:

| Capability | Logical cluster | Bucket | Scope | Collection | Operation |
| --- | --- | --- | --- | --- | --- |
| Orders | `primary` | `shop_live` | `commerce` | `orders` | KV/SQL++ read-write |
| Inventory | `primary` | `shop_live` | `warehouse` | `stocks` | KV + CAS |
| Audit events | `audit` | `audit_history` | `events` | `order_events` | Insert/query |
| Reporting | `reporting` | `shop_snapshot` | `reports` | `daily_sales` | Mostly read |
| Integration test | `test-primary` | `shop_it` | `commerce` | `orders` | Test fixtures |

A logical alias like `primary` or `audit` is **deployment configuration**, never a value users may freely submit in HTTP requests. Never let clients pass a connection string or bucket name to write to arbitrary keyspaces.

### 2.1. Invariant to Test

> Changing the audit cluster/bucket configuration must never alter where `OrderStore` writes data. Conversely, primary connection errors must never turn into writing Orders into the audit cluster.

To uphold this invariant:

1. Each data adapter receives its **pre-selected client/collection at startup**.
2. Zero mutable `currentBucket`/`currentCluster` variables shared across requests.
3. Missing required routes must **fail startup**; never fall back silently to a default.
4. Write adapters never auto-retry onto a secondary/fallback cluster unless an explicit protocol defines it.
5. Tests write to A and assert B **does not contain the key**.
6. RBAC acts as a second guardrail: audit credentials must not hold write privileges on orders unintentionally.

### 2.2. Anti-Pattern: Static Global Cluster

~~~java
// Never use in a multi-threaded application.
static Cluster currentCluster;
static String currentBucket;

void process(String requestType) {
    if ("AUDIT".equals(requestType)) {
        currentCluster = auditCluster;
        currentBucket = "audit_history";
    } else {
        currentCluster = primaryCluster;
        currentBucket = "shop_live";
    }

    // Two concurrent requests can overwrite each other's currentCluster.
}
~~~

Likewise, never mutate `spring.data.couchbase.bucket-name` after Spring has built repositories and expect beans to switch buckets automatically.

## 3. Explicit Spring Boot Multi-Cluster Configuration

Spring Boot provides `spring.couchbase.*` for one default connection and `spring.data.couchbase.bucket-name` for one default bucket. Those properties **do not automatically create two independent SDK Cluster beans**.

Define application namespaces:

~~~yaml
app:
  couchbase:
    primary:
      connection-string: ${APP_COUCHBASE_PRIMARY_URL}
      username: ${APP_COUCHBASE_PRIMARY_USER}
      password: ${APP_COUCHBASE_PRIMARY_PASSWORD}
      bucket: shop_live
      scope: commerce
      collection: orders
    audit:
      connection-string: ${APP_COUCHBASE_AUDIT_URL}
      username: ${APP_COUCHBASE_AUDIT_USER}
      password: ${APP_COUCHBASE_AUDIT_PASSWORD}
      bucket: audit_history
      scope: events
      collection: order_events
~~~

These are **environment-variable placeholders**, with no real passwords. Never log full configuration beans or place `@ToString` on objects containing passwords. Use a Secret Manager, Kubernetes Secrets, or identity provider per deployment policy.

### 3.1. Configuration Fields Have Different Scopes

| Field | Bound to | Notes |
| --- | --- | --- |
| `connection-string` | Cluster | `couchbase://` or `couchbases://`, bootstrap hosts, TLS |
| `username/password` | Cluster identity | Least-privilege credentials |
| `bucket` | Bucket on that cluster | Never infer from Java entity type |
| `scope/collection` | Keyspace in bucket | Never assume identical names across clusters hold the same data |
| `timeouts` | `ClusterEnvironment` or request | Tuned to each route's workload and SLO |
| `durability` | Mutation / bucket policy | Replica topology and bucket type |
| `index scan consistency` | Query policy | `NOT_BOUNDED`, `REQUEST_PLUS`, `AT_PLUS` |
| `health/metrics tags` | Operations | Tag logical alias; avoid usernames or PII hostnames |

Never pack everything into a manually parsed `cluster/bucket/scope/collection` string passed around the application layer; that breeds configuration bugs and SQL++ identifier injection.

### 3.2. Typed `@ConfigurationProperties`

~~~java
package com.example.shop.config;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.couchbase.primary")
public record PrimaryCouchbaseProperties(
    @NotBlank String connectionString,
    @NotBlank String username,
    @NotBlank String password,
    @NotBlank String bucket,
    @NotBlank String scope,
    @NotBlank String collection
) {}

@Validated
@ConfigurationProperties(prefix = "app.couchbase.audit")
public record AuditCouchbaseProperties(
    @NotBlank String connectionString,
    @NotBlank String username,
    @NotBlank String password,
    @NotBlank String bucket,
    @NotBlank String scope,
    @NotBlank String collection
) {}
~~~

Registration:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties({
    PrimaryCouchbaseProperties.class,
    AuditCouchbaseProperties.class
})
class CouchbasePropertiesConfiguration {}
~~~

This example requires Spring Boot 3.x / Java 17+ with `spring-boot-starter-validation` for Jakarta Validation. Distinct record types help the compiler prevent mis-injecting properties, though YAML can still copy the wrong URL—verify via startup checks and integration tests.

### 3.3. Startup Guards

- When two independent clusters are required, verify actual route identities, topologies, and permissions; **identical connection strings** should trigger review.
- Sharing one cluster for primary and audit can be intentional; do not reject it if your architecture allows it.
- Never use `@Primary` to mask a missing `@Qualifier`; ambiguous bean injection should fail fast.
- Never fall back from `app.couchbase.audit.*` to `spring.couchbase.*` when the audit route is missing.
- Never dump environment variables or secrets into startup logs.

## 4. Managing Multiple Cluster Beans with `@Qualifier`

For **two real clusters**, instantiate two independent SDK `Cluster` beans. Never share a mutable variable and swap endpoints per request.

### 4.1. Explicit Routing Java Configuration

~~~java
package com.example.shop.config;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties({
    PrimaryCouchbaseProperties.class,
    AuditCouchbaseProperties.class
})
public class MultiClusterCouchbaseConfiguration {

    @Bean(name = "primaryCluster", destroyMethod = "disconnect")
    Cluster primaryCluster(PrimaryCouchbaseProperties p) {
        return Cluster.connect(
            p.connectionString(), p.username(), p.password());
    }

    @Bean(name = "auditCluster", destroyMethod = "disconnect")
    Cluster auditCluster(AuditCouchbaseProperties p) {
        return Cluster.connect(
            p.connectionString(), p.username(), p.password());
    }

    @Bean(name = "ordersCollection")
    Collection ordersCollection(
            @Qualifier("primaryCluster") Cluster primary,
            PrimaryCouchbaseProperties p) {

        return primary.bucket(p.bucket())
            .scope(p.scope())
            .collection(p.collection());
    }

    @Bean(name = "auditEventsCollection")
    Collection auditEventsCollection(
            @Qualifier("auditCluster") Cluster audit,
            AuditCouchbaseProperties p) {

        return audit.bucket(p.bucket())
            .scope(p.scope())
            .collection(p.collection());
    }
}
~~~

This is a clean way to **use SDK adapters with explicit targets** in multi-cluster setups. Spring Boot's default auto-configuration often expects **a single `Cluster` candidate**; if you register two `Cluster` beans yourself, **do not assume** Boot knows which cluster to wire into `CouchbaseClientFactory`, `CouchbaseTemplate`, or repositories. Configure Spring Data routing explicitly if using repositories across both clusters.

### 4.2. `@Qualifier` Directly on Adapter Constructors

~~~java
package com.example.shop.storage;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Repository;

@Repository
public final class AuditEventStore {

    private final Collection auditEvents;

    public AuditEventStore(
        @Qualifier("auditEventsCollection")
        Collection auditEvents) {
        this.auditEvents = auditEvents;
    }

    public void append(String eventId, String aggregateId,
                       String eventType) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId required");
        }

        auditEvents.insert(
            "event::" + eventId,
            JsonObject.create()
                .put("aggregate_id", aggregateId)
                .put("event_type", eventType));
    }
}
~~~

Another adapter receives `@Qualifier("ordersCollection")`. Writing to the wrong store requires an explicit **wiring code change** or deployment config error rather than runtime shared mutable state.

### 4.3. Never Slap On `@Primary` Just to Silence Injection Errors

~~~java
@Autowired Cluster cluster; // Ambiguous when both primaryCluster and auditCluster exist.
@Autowired Collection collection; // Ambiguous when two Collections exist.
~~~

Adding `@Primary` to one Cluster causes that injection to **silently pick primary** even inside an audit service missing its qualifier. Some apps genuinely have a primary default; in that case, use `@Primary` intentionally **together with strict `@Qualifier` conventions at adapter boundaries**, verified by integration tests.

### 4.4. Lifecycle and Connection Pool Management

The SDK recommends **reusing** `Cluster`, `Bucket`, `Scope`, and `Collection` across the entire application lifetime; they are thread-safe. Never call `Cluster.connect` per request.

~~~java
// Anti-pattern: creating a new SDK connection per API call.
public JsonObject load(String key) {
    Cluster cluster = Cluster.connect(url, user, pass);
    try {
        return cluster.bucket(bucket).defaultCollection()
            .get(key).contentAsObject();
    } finally {
        cluster.disconnect();
    }
}
~~~

Create one `Cluster` per target at startup and reuse it. Spring `@Bean(destroyMethod = "disconnect")` disconnects cleanly on context shutdown. **Collection handles do not own the Cluster**, so never call `disconnect` after creating a collection bean.

### 4.5. Shared `ClusterEnvironment`: Use Deliberately

If clusters share **identical** timeout, security, and network policies, the Java SDK lets you share a `ClusterEnvironment` to save thread and timer resources:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.java.env.ClusterEnvironment;

ClusterEnvironment shared = ClusterEnvironment.builder()
    .timeoutConfig(t -> t.kvTimeout(Duration.ofSeconds(5)))
    .build();

Cluster a = Cluster.connect(
    primaryUrl,
    ClusterOptions.clusterOptions(primaryUser, primaryPassword)
        .environment(shared));

Cluster b = Cluster.connect(
    auditUrl,
    ClusterOptions.clusterOptions(auditUser, auditPassword)
        .environment(shared));

// Shut down in the proper order on app stop:
// a.disconnect();
// b.disconnect();
// shared.shutdown();
~~~

**Warning:** a manually constructed shared environment **is not shut down automatically** by `Cluster.disconnect()`. Disconnect both clusters first, then call `shared.shutdown()`, e.g., via a Spring bean `destroyMethod="shutdown"` with verified dependency ordering. When two clusters need different TLS trust stores, timeouts, or network settings, **never share an environment blindly**; configure one per cluster.

### 4.6. TLS/Certificates and Secrets

- Use `couchbases://`/TLS with proper CA trust when required by deployment, and verify hostnames.
- Never disable certificate verification "just to connect quickly."
- Primary and audit may use different CAs; configure each environment accordingly.
- Load secrets from a vault or Kubernetes Secrets and never expose them in `toString`, exception payloads, health checks, or logs.
- Enforce bucket/scope/collection RBAC so audit credentials cannot write to orders.
- Secret rotation requires swapping clients/credentials without dropping in-flight requests.
- Listing multiple bootstrap nodes improves resilience if one node is down; connection strings alone are not trusted cluster IDs.

## 5. Multiple Buckets in One Cluster via SDK

When sharing one `Cluster`:

~~~java
Cluster cluster = Cluster.connect(
    connectionString, username, password);

var orderCollection = cluster.bucket("shop_live")
    .scope("commerce").collection("orders");

var eventCollection = cluster.bucket("shop_audit")
    .scope("events").collection("order_events");
~~~

**Do not open two `Cluster` connections** solely for two buckets in the same cluster. `Bucket` is a handle under one connection with its own keyspaces, quotas, and permissions.

### 5.1. Explicit `Collection` Injection Is Safer Than Runtime Strings

~~~java
public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("orderId required");
        }
    }
}

public final class OrderKvStore {
    private final Collection orderCollection;

    public OrderKvStore(Collection orderCollection) {
        this.orderCollection = orderCollection;
    }

    public JsonObject findBody(OrderId orderId) {
        return orderCollection
            .get("order::" + orderId.value())
            .contentAsObject();
    }
}
~~~

`OrderKvStore` needs no connection string or bucket name; it **receives only the exact `Collection` handle** from configuration. A dedicated routing layer can be tested without leaking raw endpoints or credentials into domain services.

### 5.2. Never Let Request Collection Names Select Arbitrary Data

Wrong:

~~~java
Collection target = cluster.bucket(request.getBucket())
    .scope(request.getScope())
    .collection(request.getCollection());
target.upsert(request.getKey(), body);
~~~

If client requests dictate keyspaces, callers can attempt unauthorized writes. RBAC still helps, yet domain authorization must block it **before** calling the SDK.

Better:

~~~java
enum Capability {
    ORDERS, AUDIT_EVENTS
}

// Static, allowlisted routing by role/business use case.
Collection resolve(Capability capability) {
    return switch (capability) {
        case ORDERS -> orderCollection;
        case AUDIT_EVENTS -> auditEventsCollection;
    };
}
~~~

At very large multi-tenant scales requiring dynamic keyspaces, use a **registry tracking owners, tenant authorization, schema versions, and quotas**, never passing unvalidated bucket/scope names from clients.

## 6. Multi-Bucket Spring Data Repositories: `RepositoryOperationsMapping`

Spring Data Couchbase provides:

~~~java
protected void configureRepositoryOperationsMapping(
    RepositoryOperationsMapping mapping)
~~~

and the reactive counterpart:

~~~java
protected void configureReactiveRepositoryOperationsMapping(
    ReactiveRepositoryOperationsMapping mapping)
~~~

These callbacks live in configuration classes extending `AbstractCouchbaseConfiguration`. They map a **repository interface or entity type** to a `CouchbaseOperations`/`ReactiveCouchbaseOperations` backed by the corresponding template.

### 6.1. Mapping Precedence Order

| API | Purpose | Precedence |
| --- | --- | --- |
| `mapping.map(OrderRepository.class, template)` | Target by specific repository interface | Highest |
| `mapping.mapEntity(OrderDocument.class, template)` | Repositories not mapped by interface sharing that entity | Medium |
| `mapping.setDefault(defaultTemplate)` | Default for unmapped repositories | Fallback |

**This is not a per-tenant or per-request router.** Repository beans bind to templates at startup; they do not dynamically switch clusters per incoming request.

### 6.2. Mapping by Repository, Not Bucket Strings in Methods

Suppose two `CouchbaseTemplate` instances with different factories/buckets are provisioned:

~~~java
// Override inside a class extending AbstractCouchbaseConfiguration.
// ordersTemplate targets bucket shop_live.
// auditTemplate targets bucket shop_audit.

@Override
protected void configureRepositoryOperationsMapping(
        RepositoryOperationsMapping mapping) {

    mapping.map(OrderRepository.class, ordersTemplate);
    mapping.map(AuditEventRepository.class, auditTemplate);

    // mapEntity can be used when multiple repos share one entity:
    // mapping.mapEntity(AuditEvent.class, auditTemplate);

    // For a fail-closed policy, verify every repository is explicitly
    // mapped rather than relying silently on a default.
}
~~~

**Important:** `ordersTemplate` and `auditTemplate` must be created **before** this method runs, using the right `CouchbaseClientFactory` and converter. Inside an `AbstractCouchbaseConfiguration` subclass, avoid naming helper methods after overridden `@Bean` names like `couchbaseTemplate` or `couchbaseClientFactory`, or Spring may resolve the default bean instead of your intended factory. Use distinct names like `auditTemplateForRepositoryMapping`.

### 6.3. Assembling Templates and Client Factories

Spring Data Couchbase 5.x/6.x provides `SimpleCouchbaseClientFactory` overloads, including:

~~~java
// Constructor reusing an existing Cluster (explicit scopeName):
new SimpleCouchbaseClientFactory(
    cluster, "shop_audit", "_default");
~~~

plus overloads taking connection string + authenticator + bucket name. `CouchbaseTemplate` has a constructor accepting `CouchbaseClientFactory` and `MappingCouchbaseConverter`:

~~~java
CouchbaseClientFactory auditFactory =
    new SimpleCouchbaseClientFactory(
        cluster, "shop_audit", "_default");

MappingCouchbaseConverter converter =
    new MappingCouchbaseConverter();

// Sketch: initialize converter, mapping context, and custom conversions
// consistently with your project's Spring Data setup before use.
CouchbaseTemplate auditTemplate =
    new CouchbaseTemplate(auditFactory, converter);
~~~

**Do not copy this sketch verbatim into production if you use custom converters, type aliases, entity callbacks, scope mappings, or a different Spring Data version.** Reuse the application's configured `MappingCouchbaseConverter`/mapping context or construct an equivalent converter bean, then test real JSON round-trips.

### 6.4. Mapping Governs Only Calls Through Repositories

A common misunderstanding of Spring Data docs:

> `configureRepositoryOperationsMapping` applies when the framework creates/resolves **repositories**. It **does not reroute** code calling a `couchbaseTemplate` bean directly or `cluster.bucket(...)`.

Example:

~~~java
auditRepository.save(event);   // Routed per operations mapping.
couchbaseTemplate.upsertById(AuditEvent.class).one(event);
                              // Routed to THIS specific template bean!
auditCluster.bucket("shop_live").defaultCollection();
                              // Direct SDK call routes to that cluster/bucket.
~~~

If the injected `couchbaseTemplate` bean still defaults to `shop_live`, the second line **will not automatically use `auditTemplate`** just because `AuditEvent` is mapped for `auditRepository`. Wrap the dedicated template inside its own adapter:

~~~java
public final class AuditTemplateStore {
    private final CouchbaseTemplate auditTemplate;

    public AuditTemplateStore(CouchbaseTemplate auditTemplate) {
        this.auditTemplate = auditTemplate;
    }

    public void save(AuditEvent event) {
        auditTemplate.upsertById(AuditEvent.class).one(event);
    }
}
~~~

## 7. Multi-Cluster with Spring Data Repositories: Requires Explicit Wiring

`RepositoryOperationsMapping` solves **choosing `CouchbaseOperations`** for repositories. However, standard `AbstractCouchbaseConfiguration` defines **one default bean set** from one connection string and bucket. With two distinct clusters, do not assume adding `@EnableCouchbaseRepositories` alone generates two complete connection contexts.

### 7.1. Two Organizational Patterns to Review

| Approach | Design | When to choose |
| --- | --- | --- |
| **Separate SDK adapters** | `@Qualifier` `Cluster`/`Collection`, wrapper type per capability | Few data stores; strict control over cluster targeting |
| **Multiple Spring Data templates/factories** | Dedicated `CouchbaseClientFactory`, converter, operations mapping, or repository factory per target | Derived queries / entity mapping needed across multiple targets |
| **Split Spring apps / processes** | Each service connects to one cluster, communicating via events/APIs | Strict trust boundaries, compliance, independent operations |
| **Dynamic per-request configuration** | Multi-target route registry | Only with strong tenancy/authorization design; never default |

An application can use **Spring Data for the primary cluster** and **a dedicated SDK adapter for the audit cluster**. That fits cleanly if audit only inserts events and needs no repository queries. Never force identical abstractions onto every cluster if doing so obscures routing.

### 7.2. What a Multi-Cluster Spring Data Setup Must Bind Explicitly

~~~text
primaryCluster
  ├─ primaryClientFactory (bucket shop_live)
  ├─ primaryMappingConverter
  ├─ primaryCouchbaseTemplate
  ├─ primaryReactiveTemplate (if needed)
  └─ OrderRepository -> primary operations

auditCluster
  ├─ auditClientFactory (bucket audit_history)
  ├─ auditMappingConverter
  ├─ auditCouchbaseTemplate
  ├─ auditReactiveTemplate (if needed)
  └─ AuditEventRepository -> audit operations
~~~

Components to verify:

- **SDK `Cluster` instance**: connection string, credentials, TLS, environment.
- **Client factory**: bucket/scope on the **right cluster**.
- **Mapping converter**: mapping context, custom converters, type aliases, encryption.
- **Template**: bound factory/converter; default scope/collection per entity/operation.
- **Repository mapping/factory**: which repository interface uses which template.
- **Queries/indexes**: queries execute against the cluster holding the entity.
- **Transaction manager**: bound to the right cluster/context; never spans clusters automatically.
- **Metrics/health**: tagged with logical store alias rather than one generic `couchbase`.

### 7.3. When Using Multiple `@EnableCouchbaseRepositories`

You can split repository packages by capability, yet **specifying `basePackages` alone is not enough** if both still point to the same default `CouchbaseTemplate`:

~~~java
// Illustrates package layout ONLY, NOT a complete configuration.
@EnableCouchbaseRepositories(
    basePackages = "com.example.shop.orders.repository")
class PrimaryRepositoriesConfiguration {}

@EnableCouchbaseRepositories(
    basePackages = "com.example.shop.audit.repository")
class AuditRepositoriesConfiguration {}
~~~

Without binding the right factory/reference/template per repository infrastructure for your Spring Data release, both scans can share the same default operations or trigger bean conflicts. Use tested **operations mapping**, or customized repository infrastructure referencing the proper templates per version; never assume JPA's `entityManagerFactoryRef` habits carry over directly, as Couchbase uses its own wiring.

To prevent configuration drift, add a test asserting resolved mappings:

~~~java
// Assertion idea when wiring RepositoryOperationsMapping:
assertSame(
    expectedAuditOperations,
    mapping.resolve(AuditEventRepository.class, AuditEvent.class)
);
~~~

`resolve` and `map` belong to `RepositoryOperationsMapping`; do not rely on unverified bean name strings.

### 7.4. Be Careful Sharing Converters

If audit entities use different custom JSON encryption or type aliases than order entities, sharing one `MappingCouchbaseConverter` may be wrong. Conversely, instantiating `new MappingCouchbaseConverter()` ad hoc without the app's setup drops custom conversions, entity callbacks, auditing, and mapping contexts.

| Component | Safe to share when | Must separate when |
| --- | --- | --- |
| Domain model class | Schema, lifecycle, and ownership truly match | Prevent accidental cross-routing of the same class |
| Mapping converter | Identical type policies and conversions | Differing encryption, type aliases, or field names |
| `ClusterEnvironment` | Identical timeout, TLS, and network policies | Differing trust stores or timeouts |
| Credentials | Least-privilege RBAC and policy permit | Separate trust boundaries |
| Spring template | Same factory, cluster, and bucket policy | Different cluster or bucket |
| Transaction manager | Fits same transaction domain/context | Never share blindly across clusters |

**Never confuse "same Java entity" with "same physical storage target."** One entity type might also read from a replica, yet code must clearly distinguish read models from command models, especially regarding CAS and TTL.

## 8. SQL++: Keyspace Names, Indexes, and Permissions Must Match the Route

On a multi-bucket cluster, SQL++ uses fully qualified keyspaces:

~~~sql
SELECT META(o).id AS orderKey,
       o.customer_id, o.status
FROM `shop_live`.`commerce`.`orders` AS o
WHERE o.customer_id = $customerId
  AND o.status = $status
ORDER BY META(o).id;
~~~

On the audit cluster, queries target the keyspace **actually existing on the audit cluster**:

~~~sql
SELECT META(e).id AS eventKey, e.aggregate_id, e.event_type
FROM `audit_history`.`events`.`order_events` AS e
WHERE e.aggregate_id = $aggregateId;
~~~

### 8.1. Which Cluster Receives a Query?

~~~java
var primaryRows = primaryCluster.query(
    primaryQuery, queryOptions().parameters(primaryParams));

var auditRows = auditCluster.query(
    auditQuery, queryOptions().parameters(auditParams));
~~~

`primaryCluster.query` cannot fetch records from the audit cluster merely because the SQL++ string names `audit_history`. If the primary cluster lacks that bucket, the query fails—or worse, hits an identically named bucket holding completely different data.

### 8.2. Never Concatenate Identifiers from HTTP Requests

SQL++ parameter binding supplies **values** like `$customerId`, not bucket/scope/collection identifiers in `FROM`.

Wrong:

~~~java
String statement = "SELECT * FROM " + request.getBucket()
    + "." + request.getScope()
    + "." + request.getCollection();
~~~

Right in principle:

~~~java
enum QueryRoute { ORDER_SEARCH, AUDIT_SEARCH }

String sqlFor(QueryRoute route) {
    return switch (route) {
        case ORDER_SEARCH -> """
            SELECT META(o).id, o.status
            FROM `shop_live`.`commerce`.`orders` AS o
            WHERE o.customer_id = $customerId
            """;
        case AUDIT_SEARCH -> """
            SELECT META(e).id, e.event_type
            FROM `audit_history`.`events`.`order_events` AS e
            WHERE e.aggregate_id = $aggregateId
            """;
    };
}
~~~

The route enum is an **application-defined allowlist**; users choose only authorized capabilities rather than passing raw bucket names. Always bind values via `QueryOptions.parameters`.

### 8.3. Indexes Must Exist on the Right Cluster, Bucket, and Collection

~~~sql
CREATE INDEX ix_orders_customer_status
ON `shop_live`.`commerce`.`orders`(
    customer_id, status
);
~~~

Execute this DDL on `primaryCluster`. Running DDL with the same name on the audit cluster **does not fix queries on primary**. Identically named indexes on two clusters can have different definitions; tests must verify both indexed keys and keyspaces.

| Check | Primary | Audit |
| --- | --- | --- |
| Bucket/scope/collection | `shop_live.commerce.orders` | `audit_history.events.order_events` |
| Query Service / Index Service | Per workload | Per workload |
| Index definitions | Per Order queries | Per Audit queries |
| `watchIndexes` ONLINE | On primary | On audit |
| `EXPLAIN` | Actual primary queries | Actual audit queries |
| `QueryScanConsistency` | Per order read semantics | Per audit read semantics |

**An ONLINE index does not guarantee it has caught up to new KV mutations.** `REQUEST_PLUS` and mutation-token policies are per-route query consistency decisions; never blindly apply primary's defaults to audit.

### 8.4. Querying Multiple Buckets in One Cluster Differs from Querying Multiple Clusters

Couchbase SQL++ can access multiple keyspaces in the same cluster when Server/roles/indexes permit, yet:

- Cross-keyspace queries can be resource-heavy and require broad privileges.
- They do not resolve application transaction boundaries automatically.
- They should not mask an overly fragmented storage model.
- They do not work across two independent `Cluster` objects; cross-cluster work requires API-level aggregation, replication, Analytics links, or batch pipelines.

**XDCR between clusters is typically asynchronous.** Querying a reporting cluster right after writing to primary can return stale state; never infer from primary read-your-writes that reporting has caught up.

## 9. CAS, TTL, and Durability: Metadata Must Also Route Properly

Couchbase `@Id` identifies a document key **within a collection**. `@Version` tracks CAS metadata **of the document at that target**.

~~~text
Primary: shop_live.commerce.orders / order::123 CAS = C1
Audit:   audit_history.events.order_events / event::order123 CAS = C2
~~~

CAS C1 and C2 **do not share a version space**. Never copy `@Version Long` from a primary entity onto an audit record expecting `replace` to work as if they were the same document.

### 9.1. TTLs Differ Across Buckets

- `shop_live` may retain Orders indefinitely or per order retention rules.
- `shop_audit` may enforce multi-year event retention.
- Reporting snapshots may use short TTLs.
- Collection `maxTTL` / bucket settings can affect actual expiry.

Never put `@Document(expiry = 3600)` on a shared entity assuming every target bucket should expire in one hour. When the same Java class writes to two buckets, verify **effective expiry** on each bucket, not just source annotations.

### 9.2. Durability Requires Compatible Target Cluster Topology

SDK mutation options:

~~~java
primaryCollection.insert(
    orderId, orderJson,
    insertOptions().durability(DurabilityLevel.MAJORITY));

auditCollection.insert(
    eventId, auditJson,
    insertOptions().durability(DurabilityLevel.MAJORITY));
~~~

Both operations request the same durability level against **different replica topologies**. If the audit cluster lacks quorum, audit writes fail even while primary succeeds. Never define a global `durability=MAJORITY` flag without verifying every target cluster/bucket topology supports it.

### 9.3. CAS Does Not Prevent Updating the Wrong Cluster

A `replace` with a valid CAS on the audit cluster is still a **business bug** if the request was supposed to update an Order on primary. CAS prevents stale updates only on that document; it never proves routing correctness.

### 9.4. Mutation Tokens / `AT_PLUS` Do Not Replace Cross-Cluster Replication Guarantees

`QueryOptions.consistentWith(MutationState)` relies on mutation tokens from the bucket/cluster where the write occurred. Never pass primary's mutation token to the audit cluster expecting the audit index to reflect it; XDCR lag and mutation histories are completely separate.

## 10. Transactions and Cross-Cluster Workflows

A `cluster.transactions().run(ctx -> {...})` belongs strictly to **that cluster/Transactions instance**. Never do this:

~~~java
primaryCluster.transactions().run(ctx -> {
    // These operations participate in the transaction ONLY
    // when using ctx on the same transaction domain.
    var order = ctx.get(primaryOrderCollection, orderId);

    // Wrong: auditEventsCollection on another cluster
    // cannot join the primary transaction via plain
    // auditEventsCollection.insert(...).
    auditEventsCollection.insert(auditKey, auditBody);
});
~~~

Here, the audit write happens **outside the transaction**; rolling back primary does not undo the audit write. If audit fails, primary does not automatically perform a two-phase rollback across clusters either.

### 10.1. Why Is There No Normal Couchbase Transaction Across Clusters?

The Transactions SDK relies on transaction metadata/ATRs and KV/Query operations scoped to one cluster. Two clusters have independent:

- Availability, replication/quorums, configs, and versions.
- Transaction logs and ATRs.
- Failures and timeouts.
- Credentials and security boundaries.

A Java lambda containing calls to two `Cluster` objects is not a distributed cross-cluster transaction.

### 10.2. Outbox, Sagas, or Idempotent Replication

~~~mermaid
sequenceDiagram
    participant App as Order Service
    participant Primary as Primary Cluster
    participant Relay as Outbox Relay
    participant Audit as Audit Cluster
    App->>Primary: Transaction Order + OutboxEvent
    Primary-->>App: Commit
    Relay->>Primary: Read pending OutboxEvent
    Relay->>Audit: Idempotent INSERT eventId
    Audit-->>Relay: Ack or duplicate
    Relay->>Primary: Mark delivered / checkpoint
~~~

This provides **eventual consistency**, not a system-wide ACID transaction. If the relay disconnects after audit accepted the event yet before checkpointing, it will resend—so the audit consumer must be idempotent by `eventId`.

### 10.3. What Never to Do

- Never "dual write" Order and Audit back-to-back and claim they are atomic.
- Never blindly retry cross-cluster writes after response timeouts (ambiguous outcomes).
- Never fall back reads to audit when primary fails unless audit is defined as authoritative.
- Never promote a reporting cluster to command store without a formal failover/cutover and consistency check.
- Never assume Spring `@Transactional` wraps two clusters simply because both are Couchbase.

## 11. Reactive Multi-Cluster: Publishers and Resource Ownership

The reactive SDK also requires explicit routing:

~~~java
ReactiveCollection primaryOrders = primaryCluster
    .bucket("shop_live")
    .scope("commerce")
    .collection("orders")
    .reactive();

ReactiveCollection auditEvents = auditCluster
    .bucket("audit_history")
    .scope("events")
    .collection("order_events")
    .reactive();
~~~

These two `ReactiveCollection` handles belong to different `Cluster`s. When composing:

~~~java
Mono<JsonObject> order = primaryOrders.get(orderId)
    .map(r -> r.contentAsObject());

Mono<JsonObject> audit = auditEvents.get(eventId)
    .map(r -> r.contentAsObject());

Mono<Tuple2<JsonObject, JsonObject>> both =
    Mono.zip(order, audit);
~~~

`Mono.zip` **does not create a cross-cluster transaction**. Failure in one publisher fails the zip; cancellation, timeouts, and retries affect each cluster independently. Reactive tests must subscribe with `StepVerifier` and verify completion/errors for each operation.

### 11.1. `ReactiveRepositoryOperationsMapping` Also Maps Only Repositories

When using `ReactiveCouchbaseRepository` across multiple buckets, configure the matching callback:

~~~java
@Override
protected void configureReactiveRepositoryOperationsMapping(
        ReactiveRepositoryOperationsMapping mapping) {
    mapping.map(AuditEventReactiveRepository.class,
        auditReactiveTemplate);
}
~~~

Just like blocking mapping, this **does not reroute** a `ReactiveCouchbaseTemplate` injected directly into another component. Always use typed routes/`@Qualifier` or verified repository mappings.

### 11.2. Never Block the Event Loop to Switch Routes

Wrong:

~~~java
return auditMono.block(); // Blocking on a reactive request thread.
~~~

Keep operations reactive end-to-end by injecting the right SDK client or `ReactiveCouchbaseTemplate`. Use blocking calls only in test setup/teardown or well-defined boundaries, never to paper over missing cross-cluster orchestration.

## 12. Multi-Tenancy: Never Pick Clusters or Buckets by Raw Tenant Name

A multi-tenant system can choose:

| Model | Pros | Risks |
| --- | --- | --- |
| Shared collection, `tenant_id` field + key prefix | Low resource overhead; scales tenant counts easily | Every query/update requires tenant filtering and authorization |
| Scope/collection per tenant | Clearer keyspace isolation | High resource/index counts, quotas, and migrations |
| Bucket per tenant | Per-bucket policies and RBAC | Large bucket/index/resource counts; complex operations |
| Cluster per tenant | Strong trust/failure domain separation | Significantly higher infra, SDK pool, and ops cost |

**Tenant IDs must come from a trusted auth context**, never taken from an arbitrary body field to select a bucket.

### 12.1. Allowlisted `TenantRoutingRegistry`

~~~java
public enum TenantTier {
    SHARED, DEDICATED
}

public record TenantRoute(
    String tenantId,
    TenantTier tier,
    String logicalCluster,
    String bucket,
    String scope,
    String collection
) {
    public TenantRoute {
        if (tenantId == null || tenantId.isBlank()
                || logicalCluster == null || logicalCluster.isBlank()
                || bucket == null || bucket.isBlank()
                || scope == null || scope.isBlank()
                || collection == null || collection.isBlank()) {
            throw new IllegalArgumentException("Invalid route");
        }
    }
}

public interface TenantRoutingRegistry {
    TenantRoute authorizedRouteFor(
        String authenticatedTenantId);
}
~~~

The registry can read trusted config/metadata and cache per policy, while the auth layer must still prove the user/session is authorized for that tenant. Checking only that a `TenantRoute` exists is insufficient if a user can write into any tenant.

### 12.2. Shared Collections Still Require Tenant in Keys and Queries

~~~text
Document key: tenant::<tenantId>::order::<orderId>
JSON: { "tenant_id": "...", "status": "..." }
Index: (tenant_id, status, created_at)
~~~

Query:

~~~sql
SELECT META(o).id, o.status
FROM `shop_live`.`commerce`.`orders` AS o
WHERE o.tenant_id = $authorizedTenantId
  AND o.status = $status;
~~~

`$authorizedTenantId` must come from the authentication context, never an unverified `request.tenantId`. KV `findById` lookups still require tenant-prefixed keys and post-read authorization checks because KV does not apply SQL++ `WHERE` tenant filters.

### 12.3. Never Use `ThreadLocal` to Swap Default Buckets in Reactive Pipelines

In imperative request threads, `ThreadLocal` leaks across thread pools if cleanup fails; in Reactor, pipelines hop threads. Store `TenantRoute` in your framework's request-scoped context or Reactor Context, while the adapter still **validates the route** and resolves resources from an immutable registry.

Never store a mutable `currentTenantBucket` on a singleton `CouchbaseTemplate`. For dedicated tenant databases, pool/cache per-tenant client handles with caps, expiry, and cleanup—**never call `Cluster.connect` per HTTP request**.

### 12.4. Testing Against Cross-Tenant Data Leaks

- With identical logical `orderId=42` in tenants A and B, physical keys must differ or reside in separate collections/buckets.
- Tenant A users must never read B's documents via `findById` or SQL++.
- Queries missing `tenant_id` must be caught by contract tests or static policy checks.
- RBAC must limit blast radius if an application routing bug occurs.
- When migrating a tenant from a shared to a dedicated bucket, fallback behavior must never serve another tenant's data.
- Cache keys must include tenant/route identity; never cache `order::42` globally.

## 13. Security: Limiting Blast Radius When Misconfigured

**A syntactically valid SQL++ query can still touch the wrong data** when clients hold overly broad privileges. Multi-bucket and multi-cluster setups require defense in depth.

### 13.1. Per-Capability RBAC

| Identity | Recommended privileges | Should not have |
| --- | --- | --- |
| `shop-primary-app` | KV/Query on `shop_live.commerce.orders` and required resources | Cluster-wide admin unless strictly needed |
| `shop-audit-writer` | Insert/read per policy on `audit_history.events.order_events` | Update/delete on production Orders |
| `shop-report-reader` | Read-only on allowed reporting keyspaces | Production write access |
| `shop-migration` | Temporary privileges to provision/copy resources | Long-lived unrotated credentials |
| `shop-it-runner` | Provision/read/write on test clusters only | Any production access |

Exact role names vary by Couchbase Server edition/version, RBAC scope, and Key-Value, Query/Index, and collection-management features. Test privileges against **real operations**; never grant cluster admin just to silence a deployment access-denied error.

### 13.2. Separate Migration Credentials from Runtime Credentials

Runtime apps generally need CRUD/query access, not `Manage Buckets`, `Manage Scopes`, or `CREATE INDEX` if deployment pipelines provision resources. Run schema migrations under a separate audited CI identity, then run the app with least privilege.

**Avoid this anti-pattern:** the app catches `CollectionNotFoundException` and creates scopes/indexes itself using production admin rights. Missing resources belong in migration/readiness checks, not runtime admin privileges.

### 13.3. TLS, mTLS, and Certificate Rotation

- Use `couchbases://` with verified CA trust and hostname verification for TLS.
- If clusters A and B use different trust roots, separate or explicitly manage TLS configs per policy.
- Support certificate authentication where organizations mandate mTLS.
- Never log passwords or secret-bearing connection strings in exception logs.
- Certificate/credential rotation requires testing new connections and draining old clients rather than mutating an initialized SDK `Cluster` in unsupported ways.
- Never assume identical config URLs guarantee identical cluster identity; bootstrap DNS/load balancers and cluster topologies can shift.

### 13.4. Routing Audit Trails

A safe log entry might contain:

~~~json
{
  "logical_store": "audit",
  "resource_alias": "audit-events",
  "operation": "insert",
  "operation_id": "evt-123",
  "result": "success"
}
~~~

Never put `password`, `username`, raw connection strings, document bodies/PII, or sensitive internal hostnames in logs. Metrics typically tag **logical aliases** like `primary` or `audit` rather than high-cardinality document keys or tenant IDs.

## 14. Readiness and Failure Isolation Per Cluster

Never lump everything into one `couchbase: UP` health check. An app with Primary and Audit must report **which target is unavailable**, and failure handling must follow business policy.

### 14.1. Per-Route Readiness

~~~mermaid
flowchart TD
    START["App startup"] --> P["Connect primary"]
    START --> A["Connect audit"]
    P --> PK{"Primary keyspace usable?"}
    A --> AK{"Audit keyspace usable?"}
    PK -->|No| PF["Primary unavailable"]
    AK -->|No| AF["Audit unavailable"]
    PK -->|Yes| PR["Primary ready"]
    AK -->|Yes| AR["Audit ready"]
    PR --> DEC["Apply capability readiness policy"]
    AR --> DEC
    PF --> DEC
    AF --> DEC
~~~

| Capability | When primary is down | When audit is down |
| --- | --- | --- |
| Order create | Never write Orders to audit; fail/retry per policy | Can continue **if** outbox is durable and audit is async |
| Order read | Never silently serve stale audit copies | Can continue since orders live on primary |
| Synchronous compliance audit | Can block writes per policy | Can block action or queue until audit recovers |
| Reporting dashboard | Can serve snapshots per freshness SLA | Can degrade reporting independently |
| Background reconciliation | Retry with backoff/deadlines | Report lag and checkpoints |

**Never fail over writes to another cluster simply because one cluster temporarily timed out.** That creates split-brain data, and when the original cluster recovers, neither side knows which is authoritative.

### 14.2. Bootstrap and Health Probes

~~~java
primaryCluster.waitUntilReady(Duration.ofSeconds(60));
auditCluster.waitUntilReady(Duration.ofSeconds(60));

primaryCluster.bucket(primaryBucket)
    .waitUntilReady(Duration.ofSeconds(60));
auditCluster.bucket(auditBucket)
    .waitUntilReady(Duration.ofSeconds(60));
~~~

Cluster/bucket readiness does not prove **named collections** exist or write/query permissions are valid. Verify:

- Keyspace manifests and operation-specific privileges.
- Query/Index Services when routes use derived repositories or SQL++.
- Secondary indexes `ONLINE` where queries require them.
- "Missing index" failures are not masked by primary index scans.
- Durability/quorum health when routes require synchronous durable mutations.

### 14.3. Isolated Timeouts and Circuit Breaking

A slow audit cluster must never exhaust thread pools serving primary traffic. Configure:

- Per-route SDK operation timeouts.
- Error-specific retries/backoff; never retry authorization or missing-keyspace errors.
- Concurrency quotas and circuit breakers on the audit event publisher.
- Backpressure and outbox queue limits.
- Separate SLOs for `orders_write_latency` and `audit_event_delivery_lag`.
- Bulkheads when one JVM hosts multiple external dependencies.

When sharing a `ClusterEnvironment`, verify shared resource policies do not cause cross-route contention; widely differing workloads may warrant separate environments.

## 15. Observability: Always Tag the Logical Store Instead of One Generic Metric

| Suggested metric | Core labels | Meaning |
| --- | --- | --- |
| `couchbase_store_request_total` | `store=primary/audit`, operation, result | Traffic and errors per route |
| `couchbase_store_latency_seconds` | store, operation | p50/p95/p99 latency |
| `couchbase_store_timeout_total` | store, exception category | Timeouts per cluster |
| `couchbase_store_connection_health` | store | Readiness status |
| `couchbase_index_lag_seconds` | store, collection alias | Query freshness |
| `couchbase_durable_write_error_total` | store, level | Durability/quorum issues |
| `outbox_pending_events` | source, destination | Cross-cluster backlog |
| `outbox_oldest_pending_age_seconds` | route | RPO / delivery lag |
| `routing_mismatch_failures_total` | operation, route | Catches wrong endpoint/resource |
| `tenant_access_denied_total` | capability | Unauthorized cross-tenant attempts |

These are **illustrative application-defined metric names**, not built-in SDK defaults. Never put raw tenant IDs, document keys, or credentialed URLs in Prometheus labels.

### 15.1. Cross-Cluster Tracing

An order-placement trace might show:

~~~text
POST /orders
  -> OrderStore(primary) write order + outbox
  -> OutboxPublisher(primary) read event
  -> AuditStore(audit) insert event idempotent
  -> Checkpoint(primary)
~~~

Attach span attribute `db.system=couchbase` alongside `logical_store` and operation category. Never turn an audit timeout into a generic "database timeout" that misleads on-call engineers into blaming primary.

### 15.2. Alerts Aligned with Business Criticality

- Primary order write error rate breaches SLO → high-severity page.
- Audit lag breaches regulatory RPO/SLA → alert per severity tier.
- Reporting snapshot lags while order path is healthy → degrade reporting separately.
- Elevated `DocumentNotFound` may reflect normal misses or TTLs rather than dropped connections.
- Quotas, index failures, RBAC denials, and X.509 expiry need per-route alerts.

## 16. Integration Tests: Seed Matching Keys at Both Destinations to Catch Misrouting

Unit tests mocking `Collection` verify logic, yet **cannot prove the SDK routes to the right cluster/bucket**. You need Testcontainers or real test clusters.

### 16.1. Minimal Test Topology

~~~text
Test Cluster PRIMARY:
  bucket shop_live_test
  scope commerce
  collection orders

Test Cluster AUDIT:
  bucket audit_history_test
  scope events
  collection order_events
~~~

Two options:

1. **One `CouchbaseContainer`, two buckets:** verifies multi-bucket routing within one cluster.
2. **Two separate `CouchbaseContainer`s, optionally sharing bucket names:** verifies multi-cluster routing and distinct endpoints/credentials.

Two independent containers catch bugs hidden by a single-container/two-bucket test: wrong `Cluster` bean wiring, SSL/credential mismatches, and cross-endpoint writes.

### 16.2. Testcontainers Does Not Auto-Create Named Collections or Indexes

~~~java
CouchbaseContainer primary = new CouchbaseContainer(primaryImage)
    .withBucket(new BucketDefinition("shop_it"));

CouchbaseContainer audit = new CouchbaseContainer(auditImage)
    .withBucket(new BucketDefinition("audit_it"));
~~~

Provision `scope/collection` via `CollectionManager` and indexes via `QueryIndexManager` on **the right container/cluster**, then await KV/Index readiness. Key-based KV tests do not require the Index Service; Spring Data derived/`@Query` tests require Query/Index Services and matching secondary indexes.

### 16.3. A/B Tests Using the Same Logical ID Eliminate False Positives

~~~java
@Test
void orderWriteCannotLeakIntoAuditCluster() {
    String logicalId = "order::shared-logical-id";
    String physicalId =
        "it::" + UUID.randomUUID() + "::" + logicalId;

    orderStore.insert(physicalId, orderJson);

    assertTrue(primaryOrders.exists(physicalId).exists());
    assertFalse(auditEvents.exists(physicalId).exists());
}
~~~

**Accurate tests must use two independent `Cluster` handles.** If `primaryOrders` and `auditEvents` were accidentally pulled from `primaryCluster` via copy-paste, "audit does not see it" can falsely PASS simply because they hit two collections on the same cluster. Also test **read/write sentinel markers across distinct clusters**.

### 16.4. Sentinel Markers Proving Cluster Identity

~~~text
Primary cluster:
  it::<runId>::sentinel::cluster = {"origin":"PRIMARY"}

Audit cluster:
  it::<runId>::sentinel::cluster = {"origin":"AUDIT"}
~~~

Read through each configured adapter and assert `origin` matches. Never use sentinel documents in production without policy approval; test fixtures can use isolated synthetic keys and clean up afterward.

### 16.5. Required Tests by Layer

| Test | Setup | Assertion |
| --- | --- | --- |
| Same cluster, two buckets | `shop_it` + `audit_it` | Order writes never appear in audit bucket |
| Two independent clusters | Two containers | Audit adapter never writes to primary |
| Bean wiring | Two `Cluster`/`Collection` beans | `@Qualifier` selects exact instance |
| Repository operations map | Mapped repos/entities | `resolve(repo, entity)` returns intended template |
| Direct template | Inject template by explicit bean name | Template upserts into intended keyspace |
| Wrong credentials | Audit user lacks order permissions | Intentional access denied |
| Missing config | Blank audit endpoint/bucket | Startup fails; no fallback |
| Derived SQL++ | Index on target cluster | Query finds right type and keyspace |
| Same key in both clusters | Seed different payloads | Each route reads its own payload |
| Async audit replication | Outbox/replay | Exactly one event per `eventId` |
| Audit timeout | Fault injection | Primary behaves per declared policy |
| Tenant A/B | Shared logical ID | Cross-tenant read/write rejected |

## 17. Migrating From One Bucket to Multiple Buckets or Clusters

Changing data routes is not just editing connection strings—for example, moving audit events from `shop_live.commerce.audit` to `audit_history.events.order_events` on another cluster.

~~~mermaid
flowchart TD
    A["Inventory sources/routes/schema"] --> B["Provision destination + RBAC + indexes"]
    B --> C["Checkpoint-backed snapshot/backfill"]
    C --> D["CDC/XDCR/outbox catches up changes"]
    D --> E["Shadow-read/compare"]
    E --> F{"Lag / data parity / permissions OK?"}
    F -->|No| G["Pause cutover + reconcile"]
    F -->|Yes| H["Switch read route via release flag"]
    H --> I["Switch authoritative write per protocol"]
    I --> J["Observe + rollback window"]
    J --> K["Retire old route after retention"]
~~~

### 17.1. Six Mandatory Pre-Cutover Checks

1. Destination bucket/scope/collection exists with proper TTL, replica, and quota settings.
2. Destination indexes are built, `ONLINE`, and verified via `EXPLAIN`.
3. Runtime credentials hold **least-privilege permissions** on the destination.
4. Backfill uses checkpoints/idempotency and verifies record counts, checksums, and schema parity.
5. Updates, deletes, and expirations occurring during backfill are captured, not just an initial snapshot.
6. A **rollback plan** is ready if post-cutover reads/writes hit wrong routes or missing records.

### 17.2. Never Just Copy Raw Document JSON

When migrating documents across buckets or clusters:

| Attribute | Preserved automatically when copying JSON? | Required action |
| --- | --- | --- |
| Document key | If caller sets properly | Preserve/namespace per contract |
| JSON fields | Possibly, via converter or SDK | Verify schemas and type aliases |
| `_class` | If body copied verbatim | Ensure Spring Data mapping handles it |
| CAS | **Never** transfers across target writes | Never carry old `@Version` as target CAS |
| Expiry / TTL | Not by default | Read deadline, compute remaining TTL, or reset intentionally |
| Bucket/scope/collection | Not inferred from body | Route destination explicitly |
| Secondary indexes | No | Provision and build separately |
| RBAC | No | Provision principals and roles |
| Durability | No | Configure mutation options + target topology |
| Transaction metadata | No | Never copy/edit internal ATR/XATTR transaction state |
| Tombstones / deletes | Single snapshot usually misses them | Use CDC/XDCR/change logs and reconcile |

**CAS is a version token on the target document**, not a copyable business field. If old entities carry `@Version`, instantiate clean target entities or clear version metadata per mapper/migration protocol before inserting/replacing at the destination.

### 17.3. Never Unintentionally Reset TTL

If an Order/session has 15 minutes remaining at the source when copied to a new bucket, decide explicitly:

- Preserve the absolute expiry deadline per policy.
- Compute remaining TTL at copy time.
- Reset TTL per destination policy (risking extended or shortened retention).
- Skip already-expired records.

For immutable audit data with legal retention, source and target TTLs may intentionally differ; document the migration policy and test expiration post-cutover.

### 17.4. Dual-Write Phases Are Not Automatically Safe

This can partially succeed:

~~~java
primaryOrders.upsert(key, orderBody);
auditEvents.upsert(eventKey, eventBody);
~~~

If the audit write fails after primary succeeds, data diverges. If a timeout occurs after the audit mutation, blind retries duplicate side effects. Never call two writes across two clusters an atomic transaction.

Prefer:

- Order + outbox transaction inside **one authoritative cluster**.
- Idempotent relay with stable event IDs.
- Retries/backoff plus dead-letter/reconciliation.
- Checkpointing and monitoring replication lag.
- Read-route cutover only after parity and freshness policies pass.
- Cutback/rollback anchored to a single authoritative source to prevent split-brain.

### 17.5. Switching Authoritative Writes Is Riskier Than Switching Reads

**Read cutover** can roll out gradually once the destination is fresh enough and accepts no independent mutations there. **Write cutover** changes the source of truth. Before flipping writes, verify:

- Which writers still target the old source?
- Do fencing/versions/leases prevent two writers from acting as authoritative simultaneously?
- Where do in-flight requests write?
- Are message queues or outboxes draining delayed items?
- If rolling back, how will writes created on the new source replay back?

Never auto-"failback" to the old cluster when the new cluster hits a timeout without reverse-sync and conflict-resolution rules.

## 18. Common Configuration Mistakes and How to Spot Them

| Symptom | Possible root cause | How to diagnose |
| --- | --- | --- |
| `OrderRepository` writes to audit bucket | Broken operations mapping or silent default fallback | Check `resolve`, raw SDK reads by keyspace |
| `AuditTemplateStore` writes to primary even though repo works | Mapping covers repositories only, not direct template calls | Inject exact `@Qualifier`/template bean |
| All `Cluster` beans hit the same endpoint | Copy-pasted YAML, `@Primary`, wrong property prefix | Two-container sentinel tests |
| Repository `findById` works yet derived query fails | KV works; Query/Index Services or keyspace misconfigured | Check indexes on right cluster and `EXPLAIN` |
| `@Collection` set yet hits wrong bucket | Annotation picks collection, never switches bucket | Check ClientFactory / default template |
| Fails only in CI | Missing config vars, Testcontainers port mapping, secrets | Fail startup on missing config |
| Same ID reads the wrong record | ID lacks tenant/cluster namespacing | Verify route identity + key format |
| Unexpected CAS conflicts post-migration | Reusing source CAS on target writes | Use fresh target CAS |
| Audit TTL unexpectedly shortened | Destination `maxTTL` differs from source | Inspect expiry metadata |
| Primary down causes app to write to reporting | Dangerous fallback routing | Forbid implicit write failover |
| Two clusters use different TLS trust CAs | Inappropriate shared `ClusterEnvironment` | Separate environments / trust policies |
| Audit misses newly emitted event | Eventual XDCR/outbox/index lag | Monitor checkpoints and replication lag |
| Duplicate audit events | Relay retried after ambiguous ack | Stable `eventId` + insert-only/idempotency |
| `@Transactional` fails to roll back audit write | Cross-cluster write outside transaction | Outbox/saga; test state on both clusters |
| Reactive app mixes tenants | `ThreadLocal` lost across schedulers | Reactor Context + authorization |
| Metrics show only generic `couchbase_errors` | Missing logical route labels | Add route-labelled observability |
| Later test class hits stopped container | Spring context caching vs. Testcontainers lifecycle | Align context/container lifetimes |

### 18.1. Fail Closed vs. Fail Open

When a route is missing or invalid:

- **Fail closed** for operations demanding strict data accuracy or compliance.
- **Controlled degradation** only where business contracts permit—e.g., a reporting UI displaying "data may lag 10 minutes."
- **Never** mask audit/primary errors by writing into another default bucket.
- **Never** catch `RuntimeException` and return `Collections.emptyList()` when users could mistake it for "no data."
- **Never** widen credentials "for a quick fix" to permission denied errors.

### 18.2. Distinguishing Connectivity, Authorization, and Routing

Three distinct failure classes:

1. `primaryCluster` unreachable → network, bootstrap, or availability failure.
2. Connected, yet `shop_live.commerce.orders` denies access → RBAC failure.
3. Access succeeds, yet hits `audit_history.events.order_events` → **routing bug**.

`cluster.waitUntilReady` health checks will not catch case (3); write contract tests checking route identity and permissions.

## 19. Capstone Practice: Orders and Audit Across Two Clusters

**Requirement:** a Spring Boot application must write Orders to the primary cluster and audit events to the audit cluster. There must be no path for an Order request to accidentally write into the audit bucket.

### 19.1. Scenario Setup

~~~text
Primary Cluster:
  URI      couchbases://primary.example.invalid
  Bucket   shop_live
  Scope    commerce
  Col      orders

Audit Cluster:
  URI      couchbases://audit.example.invalid
  Bucket   audit_history
  Scope    events
  Col      order_events
~~~

The `example.invalid` hosts are **unreachable placeholders**, not real endpoints.

Sample Order:

~~~json
{
  "order_id": "order-123",
  "customer_id": "customer-100",
  "status": "CREATED",
  "amount_vnd": 150000
}
~~~

Audit event:

~~~json
{
  "event_id": "evt-order-123-created",
  "aggregate_id": "order-123",
  "event_type": "ORDER_CREATED",
  "schema_version": 1
}
~~~

### 19.2. Implementation Steps

1. Write `PrimaryCouchbaseProperties` and `AuditCouchbaseProperties`, loading secrets from environment variables.
2. Instantiate two `Cluster` beans named `primaryCluster` and `auditCluster`.
3. Create `ordersCollection` and `auditEventsCollection` from **their respective clusters**.
4. Build `OrderStore` and `AuditEventStore` injecting Collections via `@Qualifier`, never reading properties directly in domain services.
5. Write `OrderRepository`/`AuditEventRepository` if using Spring Data; map each repository to its exact template/factory, or use SDK adapters for clearer routing.
6. Provision keyspaces and indexes on the exact cluster hosting each resource—never run migrations against a default connection by mistake.
7. Write outbox events on primary inside the order transaction or matching workflow, relaying to audit by `eventId`.
8. Write Testcontainers tests with two clusters carrying **the same logical key** yet distinct markers.
9. Assert Order writes exist only on primary and Audit writes exist only on audit.
10. Test Audit downtime: primary order behavior follows contract without silently switching routes.
11. Test read/sync lag: reporting/audit is never treated as authoritative before catching up to primary.
12. Test cleanup, RBAC denials, missing secrets, and rollback/cutover logic.

### 19.3. Design Review Questions

- Does one `Cluster` with two buckets constitute multi-cluster? **No.**
- Do `@Scope`/`@Collection` automatically switch buckets? **No.**
- Does `configureRepositoryOperationsMapping` affect direct `CouchbaseTemplate` calls? **No.**
- Can `mapping.map` target by repository interface? **Yes.**
- Can `mapping.mapEntity` cover all repositories sharing an entity? **Yes**, unless a higher-precedence interface mapping overrides it.
- What happens when mapping finds neither repository nor entity? **Falls back to default operations**, so verify fail-closed policies.
- Can two clusters share identical bucket names and document keys? **Yes**, yet they remain distinct documents.
- Does a query on primary automatically search audit data? **No.**
- Can primary's CAS replace an audit document? **No.**
- Does one `@Transactional` wrap writes across two clusters? **Not by default.**
- Can XDCR or outboxes lag? **Yes**, so measure lag and reconcile.
- Can writes auto-failover to reporting on primary timeout? **No**, unless a rigorously designed and verified failover protocol exists.
- Does `Mono.zip` over two cluster calls form a transaction? **No.**
- Why avoid `ThreadLocal currentTenant` as the sole routing source? Thread reuse, reactive scheduling, and lack of authorization.
- Does changing a connection string in a ConfigMap auto-redirect an existing SDK `Cluster` object? Never assume so; use controlled reloads, bean recreation, or cutovers.
- Why do integration tests need two containers? To prove distinct clusters, not merely distinct buckets.

## 20. Production Application Checklist

### A. Boundary Design

- [ ] Capability → logical cluster → bucket/scope/collection table documented.
- [ ] Collection vs. bucket vs. cluster needs distinguished without gratuitous over-splitting.
- [ ] Zero mutable global cluster/bucket variables used for request routing.
- [ ] Zero raw bucket/collection names accepted directly from HTTP inputs.
- [ ] Authoritative source defined clearly alongside replication/XDCR or read replicas.
- [ ] No assumption that cross-cluster operations form atomic transactions.

### B. Wiring and Spring Data

- [ ] Typed properties separate `primary`/`audit`; missing config fails startup.
- [ ] Every `Cluster` bean is named and properly closed via `disconnect`.
- [ ] Every adapter uses explicit `@Qualifier`; never mask ambiguities with implicit `@Primary`.
- [ ] One `Cluster` shared across multiple buckets in the same cluster without extra pools.
- [ ] Right `CouchbaseClientFactory`/`CouchbaseTemplate` wired to target bucket and cluster.
- [ ] Tests cover `RepositoryOperationsMapping.map`/`mapEntity`/`resolve`.
- [ ] Team understands repository mappings do not reroute direct template/SDK calls.
- [ ] Reactive mappings tested with real subscriptions.
- [ ] Custom converters, type aliases, and encryption applied consistently per target.

### C. Data Access and Security

- [ ] SQL++ queries run on the right cluster with fully qualified keyspaces.
- [ ] Indexes match each cluster's scope/collection, provisioned and `ONLINE`.
- [ ] `@Id`/`@Version`/CAS scoped per target document; CAS metadata never copied across clusters.
- [ ] TTL, bucket `maxTTL`, and durability policies tested per destination.
- [ ] Target cluster topology/replicas support requested durability levels.
- [ ] Least-privilege RBAC; runtime never uses migration or admin credentials.
- [ ] TLS, trust stores, hostname verification, and secret rotation procedures in place.
- [ ] Zero credentials, PII, or high-cardinality dynamic tenant labels in logs/metrics.
- [ ] Tenant authorization enforced on both KV and SQL++, not just one.

### D. Testing, Operations, and Change Management

- [ ] Integration tests cover both 1-cluster/2-bucket and 2-independent-cluster topologies.
- [ ] Sentinel markers, shared logical IDs, and negative cross-target assertions present.
- [ ] Tests never use production credentials.
- [ ] Per-route health, latency, error, index-lag, and outbox-backlog metrics collected.
- [ ] Audit timeouts/failures never cause Orders to write into another cluster.
- [ ] Outbox, idempotency, and reconciliation cover cross-cluster flows.
- [ ] Migrations/cutovers include backfills, checksum/parity checks, and rollback plans.
- [ ] Split-brain prevention enforced when switching authoritative writers.
- [ ] Spring test context caching and Testcontainers lifecycles synchronized cleanly.
- [ ] Mockito tests or SDK bootstrap checks alone are never treated as routing proof.
- [ ] Dedicated Content QA runs as a separate step, not conflated with completing Markdown drafts.

## Official Reference Documentation

- [Spring Data Couchbase — Installation & Configuration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/configuration.html): multi-bucket, `configureRepositoryOperationsMapping`/`configureReactiveRepositoryOperationsMapping`.
- [Spring Data Couchbase — AbstractCouchbaseConfiguration API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/config/AbstractCouchbaseConfiguration.html): client factory, template, mapping callbacks.
- [Spring Data Couchbase — RepositoryOperationsMapping API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/config/RepositoryOperationsMapping.html): `map`, `mapEntity`, `setDefault`, `resolve`.
- [Spring Data Couchbase — SimpleCouchbaseClientFactory API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/SimpleCouchbaseClientFactory.html): creating factories by bucket/scope/cluster.
- [Spring Data Couchbase — Template and Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate` and `ReactiveCouchbaseTemplate`.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): mapping, queries/indexes.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): `@Scope`/`@Collection` and keyspaces.
- [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): multiple clusters, shared `ClusterEnvironment`, lifecycle.
- [Couchbase Java SDK — SDK Authentication](https://docs.couchbase.com/java-sdk/current/howtos/sdk-authentication.html): RBAC, authenticators, TLS.
- [Couchbase Java SDK — Provisioning Cluster Resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): buckets/scopes/collections/indexes.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): query parameters and scan consistency.
- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): cluster-bound transaction contexts.
- [Couchbase Server — XDCR](https://docs.couchbase.com/server/current/learn/clusters-and-availability/xdcr-overview.html): cross-cluster asynchronous replication.
- [Couchbase Server — Roles](https://docs.couchbase.com/server/current/learn/security/roles.html): role-based access control.
- [Spring Boot — Couchbase Auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): default `spring.couchbase`/`spring.data.couchbase.bucket-name`.
- [Spring Boot — Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html): typed properties, validation, secrets.
- [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): isolated integration tests.
