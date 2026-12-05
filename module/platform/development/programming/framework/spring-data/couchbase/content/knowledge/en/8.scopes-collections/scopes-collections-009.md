# Tenant Routing and Access Control for Authorized Tenants

In a **multi-tenant SaaS** platform, multiple companies share a single application while each company may view and modify only data within its own boundary. Couchbase provides buckets, scopes, and collections to organize data; **Spring Data Couchbase** provides `@Scope`, `@Collection`, `CouchbaseRepository`, `CouchbaseTemplate`, and `DynamicProxyable` to select where data is stored at runtime.

However, **data routing is not the same as authorization**. A user can tamper with `tenantId` in a URL, submit another organization's document ID, or call a reporting endpoint missing a filter predicate. If the system connects with a Couchbase account holding permissions across multiple tenants, simply naming separate scopes will not prevent cross-tenant access bugs.

This lesson belongs to the **Scopes and Collections** chapter of the `SPRING_DATA_COUCHBASE` module. We will design a safe path from **authenticated user → authorized tenant → provisioned keyspace → repository/query**, while analyzing scope-per-tenant, collection-per-tenant, and shared-collection models, IDOR prevention, RBAC, indexes, TTL, CAS, transactions, and reactive flows.

## 1. Distinguishing Tenant, User, and Keyspace

A **tenant** is an independent business unit that owns or manages data—for instance, companies `acme` and `globex` sharing an ordering platform. Each tenant can have many users; a single user can also belong to multiple tenants with different roles.

| Concept | Example | Role |
| --- | --- | --- |
| Internal Tenant ID | `t_01J8ACME` | Stable, system-managed tenant identifier. |
| User / principal | `user-123` | Authenticated identity. |
| Membership | `user-123` has permission to read orders for tenant `t_01J8ACME` | Determines whether the user is allowed to perform an action. |
| Keyspace | `shop.tenant_acme.orders` | Where documents are stored in Couchbase. |
| Document ID | `order::1001` | Unique key **within a single collection**. |

Never infer a tenant solely from a username, domain name, query string, or document ID. `requestedTenantId` from a URL is a **client request**, not proof that the caller is authorized to access it.

Example:

```text
GET /api/tenants/t_01J8ACME/orders/order-1001
Authorization: Bearer <access-token>
```

The system must verify:

1. Is the token valid and can a trusted principal be established?
2. Does the principal hold an **active** membership in `t_01J8ACME`?
3. Does the principal hold the **READ_ORDER** permission within this tenant?
4. Which keyspace is this tenant currently mapped to?
5. Only after all steps above pass may the document be read from that keyspace.

**Key point:** a `tenantId` claim inside a token, a path parameter, or a client-supplied header does not replace authorization. The system must decide using trusted policies and memberships.

## 2. Multi-Tenant Data Organization Models

No single model fits every scale. Couchbase lets you choose an isolation level suited to tenant count, security regulations, indexing needs, and operational capacity.

### 2.1. Scope per Tenant

```text
bucket: shop
├── scope: tenant_acme
│   ├── collection: orders
│   ├── collection: customers
│   └── collection: invoices
└── scope: tenant_globex
    ├── collection: orders
    ├── collection: customers
    └── collection: invoices
```

**How to access:** tenant `acme` uses `shop.tenant_acme.orders`, while tenant `globex` uses `shop.tenant_globex.orders`.

**Advantages:** collection names stay identical across tenants, making entities/repositories easy to share; permissions can be scoped per scope; per-collection indexes and certain operational policies can be managed independently.

**Trade-offs:** every tenant adds a scope and its collections. The total number of scopes/collections, indexes, provisioning steps, backup/restore operations, and tenant lifecycle tasks can become heavy; resource limits depend on the Couchbase Server/Capella version and cluster configuration.

**Best for:** a manageable number of tenants requiring clear logical boundaries or scope-level RBAC.

### 2.2. Collection per Tenant in a Shared Scope

```text
bucket: shop
└── scope: commerce
    ├── collection: orders_acme
    ├── collection: orders_globex
    ├── collection: customers_acme
    └── collection: customers_globex
```

This model isolates data at the collection level, but the number of collections grows with both tenant count and document types. As tenants or domains grow, collection count increases rapidly.

**Best for:** a small number of tenants, few data types, and a need for collection-level differences in permissions or TTL. When each tenant has many collections, a **dedicated scope per tenant** is usually clearer and easier to manage.

### 2.3. All Tenants Sharing Collections

```text
bucket: shop
└── scope: commerce
    ├── collection: orders
    └── collection: customers
```

Order documents contain a tenant ID field:

```json
{
  "tenantId": "t_01J8ACME",
  "customerId": "customer::42",
  "status": "CONFIRMED",
  "total": 1250000
}
```

**Advantages:** collection count scales with domain entities rather than tenant count; index management and provisioning scale easily to many small tenants.

**Risks:** collection-level RBAC **cannot isolate individual documents by tenant**. Every read, search, write, update, delete, export, and report path must enforce tenant filtering in the application layer. A single query missing `tenantId` can cause cross-tenant data leakage.

**Best for:** very large numbers of small tenants where isolation is enforced in application code with rigorous review and testing.

### 2.4. Bucket per Tenant

Separate buckets can be used when tenants require dedicated resource allocations, governance policies, or bucket-level operational isolation. In return, bucket count and infrastructure complexity rise; never create a bucket just because a user or entity was added.

| Criterion | Scope / Tenant | Collection / Tenant | Shared Collection | Bucket / Tenant |
| --- | --- | --- | --- | --- |
| Data boundary | Scope | Collection | `tenantId` field | Bucket |
| Tenant-specific RBAC | Possible at scope level | Possible at collection level | Not at the tenant document level | Possible at bucket level |
| Indexes | Per collection inside scope | Per individual collection | Shared, requires tenant filter key | Per collection/bucket |
| Resources per tenant | Increases | Increases rapidly per data type | Virtually constant | Increases sharply |
| Provisioning/offboarding cost | Medium | Medium to high | Usually lower | High |
| Physical resource isolation | Not complete | Not complete | None | Additional configuration boundary, still cluster-dependent |
| Risk of query missing tenant filter | Lower with proper keyspace | Lower with proper keyspace | **High**, requires strict control | Lower with proper connection |

**Selection principle:** start from actual security and operational requirements; never claim that a dedicated scope provides absolute resource isolation or that query context acts as an authorization mechanism.

## 3. Secure Architecture: Authorize First, Route Second

A multi-tenant API should pass through the following layers:

```mermaid
flowchart TD
    A["HTTP request: tenantId + operation"] --> B["Authenticate caller"]
    B --> C{"Valid principal?"}
    C -->|No| X["Reject"]
    C -->|Yes| D["Check membership + operation permission"]
    D --> E{"Authorized for that tenant?"}
    E -->|No| X
    E -->|Yes| F["Look up ACTIVE tenant registry"]
    F --> G{"Valid keyspace provisioned?"}
    G -->|No| X
    G -->|Yes| H["Select scope + collection from registry"]
    H --> I["Repository / Template"]
    I --> J["Couchbase account RBAC"]
    J --> K["Document or SQL++ in the right keyspace"]
```

Three layers must remain distinct:

1. **Authentication:** who is calling? This comes from a system-verified token/session, not a self-asserted client string.
2. **Application authorization:** is this user allowed to perform the specific operation on the requested tenant?
3. **Storage authorization:** which scopes/collections is the application's Couchbase account permitted to read/write/query?

Only after step 2 should you select the keyspace. If verification returns indeterminate, the membership system is unreachable, or the tenant is disabled, the policy should **fail closed**: never fall back to accessing data in an arbitrary default scope.

### Never Use Arbitrary Tenant Names Directly as Scope Names

The following snippet is **unsafe**:

```java
// No membership check, no registry lookup.
OrderRepository selected = orderRepository
    .withScope(request.getTenantId())
    .withCollection("orders");

return selected.findById(orderId);
```

The issue is not merely string formatting: a caller can know or guess another tenant's scope name and cause the application—running under a broad-privilege Couchbase account—to read the wrong tenant's data.

The proper flow turns a **requested tenant ID** into a **trusted route** via policies and a registry, rather than treating client-supplied tenant names as scope names.

## 4. Designing the Tenant Registry and Operation-Level Permissions

The registry manages the mapping from tenant → provisioned data location and tenant status. Example internal configuration records:

| Tenant ID | Status | Scope | Orders Collection |
| --- | --- | --- | --- |
| `t_01J8ACME` | `ACTIVE` | `tenant_acme` | `orders` |
| `t_01J8GLOBEX` | `ACTIVE` | `tenant_globex` | `orders` |
| `t_01J8LEGACY` | `SUSPENDED` | `tenant_legacy` | `orders` |

This mapping must come from a system-controlled source. If a tenant moves to a new scope, that is an administrative change with data verification and configuration sync—not a side effect of a client passing a different ID.

You can model the contract using Java 17:

```java
public record TenantOrderRoute(String scope, String collection) {
    public TenantOrderRoute {
        if (scope == null || scope.isBlank()
                || collection == null || collection.isBlank()) {
            throw new IllegalArgumentException("Invalid tenant route");
        }
    }
}

public interface TenantRegistry {
    // Returns only routes for ACTIVE and provisioned tenants.
    java.util.Optional<TenantOrderRoute> findActiveOrdersRoute(
        String tenantId
    );
}

public interface TenantAccessPolicy {
    // The principalId parameter must come from an authenticated identity.
    void requireReadOrders(String principalId, String tenantId);
    void requireWriteOrders(String principalId, String tenantId);
}
```

These are **illustrative application contracts**, not built-in Spring Data interfaces. A production implementation must evaluate memberships, roles, tenant status, resource policies, denial handling, and cache lifecycles.

Avoid naive implementations like `"tenant_" + tenantId` as a scope name without validating it against a registered mapping. Even with a predictable naming convention, **tenant authorization must still run first**.

## 5. Routing Repositories with DynamicProxyable

This is an appropriate option when **the same document type and set of finders** are used across different scopes.

### 5.1. Shared Order Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class OrderDocument {

    @Id
    private String id;

    // Can be retained for verification and auditing even when tenants use separate scopes.
    private String tenantId;

    private String status;

    @Version
    private Long version;

    public OrderDocument() {
    }

    // Constructors, getters, and setters omitted.
}
```

`@Version` supports optimistic locking on the corresponding document. It does **not** replace authorization and does not merge documents across two tenants into a shared version.

### 5.2. Repository Supporting Scope and Collection Switching

```java
import java.util.List;

import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.DynamicProxyable;

@Collection("orders")
public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<OrderRepository> {

    List<OrderDocument> findByStatus(String status);
}
```

- `CouchbaseRepository` provides CRUD and query finders.
- `DynamicProxyable<OrderRepository>` allows `withScope()` and `withCollection()` to return the exact repository type.
- `@Collection("orders")` provides a baseline value; runtime calls still explicitly specify the collection to avoid relying on inherited mapping.
- In this design, the base repository **must not be exposed directly** to controllers or services that might bypass authorization.

To avoid package mistakes, Couchbase's `@Scope` and `@Collection` annotations live in `org.springframework.data.couchbase.repository`. Do not confuse this `@Scope` with Spring Framework's bean lifecycle annotation.

### 5.3. Service Checking Permissions Before Selecting the Repository

```java
import java.util.Optional;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;

@Service
public class TenantOrderService {

    private final OrderRepository baseRepository;
    private final TenantRegistry registry;
    private final TenantAccessPolicy accessPolicy;

    public TenantOrderService(
            OrderRepository baseRepository,
            TenantRegistry registry,
            TenantAccessPolicy accessPolicy) {
        this.baseRepository = baseRepository;
        this.registry = registry;
        this.accessPolicy = accessPolicy;
    }

    public Optional<OrderDocument> findOrder(
            String principalId,
            String requestedTenantId,
            String documentId) {

        // 1. Authorization before keyspace lookup.
        accessPolicy.requireReadOrders(
            principalId, requestedTenantId
        );

        // 2. Accept only ACTIVE routes from the trusted registry.
        TenantOrderRoute route = registry
            .findActiveOrdersRoute(requestedTenantId)
            .orElseThrow(() ->
                new AccessDeniedException("Tenant unavailable")
            );

        // 3. Set both scope and collection for this call.
        OrderRepository scoped = baseRepository
            .withScope(route.scope())
            .withCollection(route.collection());

        // 4. Access Couchbase only after all steps above succeed.
        return scoped.findById(documentId)
            .filter(doc ->
                requestedTenantId.equals(doc.getTenantId())
            );
    }
}
```

In the snippet above, `getTenantId()` is a getter on `OrderDocument` (omitted from the class declaration for brevity). The example uses Spring Security to illustrate access denial; an application may use another exception/domain policy class.

**Critical considerations for production:**

- `principalId` must come from an authenticated security context (never accepted verbatim from a request body).
- `requireReadOrders` must verify active membership and the specific permission. Read permission does not imply update/delete permissions.
- `registry.findActiveOrdersRoute` returns only provisioned mappings. If a mapping is missing or the tenant is suspended, never fall back to `_default`.
- The tenant ID `filter` is an **extra defense-in-depth check**, not a substitute for authorization or routing to the right scope.
- `documentId` still requires business validation; never assume knowing an ID implies ownership.
- For writes, verify write permissions and ensure the persisted document carries the selected tenant, never letting clients overwrite `tenantId` in the payload.

Example of an authorized call path:

```text
Principal: user-123
Requested tenant: t_01J8ACME
Policy: user-123 has READ_ORDER in t_01J8ACME
Registry: t_01J8ACME -> tenant_acme / orders
Final target: shop.tenant_acme.orders
```

If `user-123` tries to select `t_01J8GLOBEX` without belonging to that tenant, execution must stop at `requireReadOrders` and **never execute a query**.

## 6. Writing Data: Preventing Tenant Spoofing and Cross-Tenant Updates

In multi-tenant systems, the risk is not only unauthorized reads, but also modifying or deleting documents belonging to another tenant. When designing write commands, derive the tenant from a trusted context.

### 6.1. Creating Documents

Never take `tenantId` from a client-submitted entity and persist it verbatim:

```java
// Unsafe: the client can set another organization's tenantId.
OrderDocument input = request.toDocument();
baseRepository.save(input);
```

Proper flow:

1. Determine `principalId` from authentication.
2. Verify order-creation permission in `requestedTenantId`.
3. Resolve the route of the ACTIVE tenant.
4. Let the application generate the ID and assign the tenant ID from the verified context.
5. Save using the tenant's repository proxy.

Example handler after obtaining an authorized route:

```java
OrderDocument order = new OrderDocument();
order.setId("order::" + java.util.UUID.randomUUID());
order.setTenantId(authorizedTenantId);
order.setStatus("NEW");

OrderRepository scoped = baseRepository
    .withScope(route.scope())
    .withCollection(route.collection());

scoped.save(order);
```

You can use explicit `insert` instead of upsert semantics if strict rules require that a new document **must not overwrite** an existing key. With repository `save`, understand how version/ID mapping determines insert vs. replace.

### 6.2. Updating and Deleting

- Authorization must distinguish `READ_ORDER`, `WRITE_ORDER`, and `DELETE_ORDER` per policy.
- Before updating, verify the existing document actually belongs to the right tenant; do not let the payload change `tenantId` or keyspace.
- Use `@Version`/CAS or appropriate update conditions to prevent concurrent overwrites when needed.
- For deletes, do not trust the ID alone; in a shared collection, enforce tenant scoping or composite keys plus ownership verification.
- Multi-document operations do not become transactional simply by belonging to the same tenant; use transaction APIs when atomicity is required.

**Never store a scope-switched repository proxy in a mutable field on a singleton service and mutate it per request.** Keep the proxy in a local variable scoped to the current call so tenant A's request thread never accidentally uses tenant B's route.

## 7. Shared Collection: Every Query Must Include a Tenant Predicate

If multiple tenants share `shop.shared.orders`, data must carry a tenant identifier in every document and follow strict application access rules.

### 7.1. Entity and Finders

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("shared")
@Collection("orders")
public class SharedOrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String status;

    public SharedOrderDocument() {}

    // Getters, setters, and constructors omitted.
}
```

Repository designed with mandatory tenant-scoped finders:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SharedOrderRepository
        extends CouchbaseRepository<SharedOrderDocument, String> {

    List<SharedOrderDocument> findByTenantIdAndStatus(
        String tenantId, String status
    );
}
```

**Mandatory service rule:** pass the authorized `tenantId`, never a value taken straight from a query parameter. In a shared collection, a finder such as `findByStatus("CONFIRMED")` lacking a tenant predicate could return orders belonging to every tenant.

### 7.2. Safer Scoped SQL++ Queries

```sql
SELECT META(o).id AS documentId,
       o.tenantId,
       o.status
FROM `shop`.`shared`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status;
```

Use named parameters for the **values** of `tenantId` and `status` supplied from the server-side authorization context. Query parameters are not a mechanism for choosing identifiers in `FROM`.

Index with tenant ID as the leading key:

```sql
CREATE INDEX ix_orders_tenant_status
ON `shop`.`shared`.`orders`(tenantId, status);
```

This index is a sensible starting point when queries commonly filter by tenant and status. Final index design must be based on `EXPLAIN`, data distribution, Spring Data's type discriminator predicates, and active queries/reports.

### 7.3. Reading by ID Requires Dedicated Guards

A simple document key like `order::1001` does not identify a tenant on its own. In a shared collection, keys can be structured as:

```text
tenant::<internalTenantId>::order::<uuid>
```

Examples:

```text
tenant::t_01J8ACME::order::4c6f3d2a
tenant::t_01J8GLOBEX::order::4c6f3d2a
```

From the authorized tenant and validated business ID, the application constructs the composite key; never accept an arbitrary key and trust that it belongs to the current tenant.

Even with tenant-prefixed keys, ensure you:

- Verify the document's tenant ID on read and update where appropriate.
- Never expose `findAll()` or `findById()` directly to controllers lacking a tenant guard.
- Protect exports, background jobs, event consumers, and admin APIs just like HTTP endpoints.
- Ensure ID generation, document writes, and updates cannot be manipulated across tenants via another payload or path.
- Never rely on hard-to-guess IDs as a sole security control.

### 7.4. Aggregated Reporting and Cross-Tenant Permissions

Sometimes operations staff are allowed to generate reports across multiple tenants. Define a **dedicated permission**, such as `REPORT_CROSS_TENANT`, rather than dropping the predicate when a client passes `tenantId = "*"`. Provide separate APIs/permission sets and audit every operation that widens data scope.

## 8. Couchbase RBAC and Application Permissions

Couchbase protects data via **Role-Based Access Control (RBAC)**. Roles grant permissions at the bucket, scope, or collection level depending on role type.

| Role Type (Example) | Typical Effect |
| --- | --- |
| `data_reader` | Read data via KV within the granted scope. |
| `data_writer` | Write data via KV within the granted scope. |
| `query_select` | Execute SQL++ `SELECT` on granted collections. |
| Scope/index management roles | Reserved for provisioning or admin pipelines; never granted broadly to normal services. |

Example role notation per RBAC documentation:

```text
data_reader[shop:tenant_acme:orders]
data_writer[shop:tenant_acme:orders]
query_select[shop:tenant_acme:orders]
```

This is **role-scope syntax**, not a complete user-creation configuration. System accounts can be granted varying privileges according to organizational policy.

### One Service Account or One Credential per Tenant?

**One service account shared across tenants:** simple to deploy and pool connections, yet the Couchbase account can read multiple scopes. In this setup, application-level membership/authorization checks are mandatory; if bypassed, DB RBAC cannot block cross-scope access among scopes granted to that account.

**Separate credentials per tenant or tenant group:** enforces stricter DB-level RBAC, but requires managing multiple accounts, secrets, rotation, connections/clients, and provisioning. This fits when isolation requirements are high and operational scale permits.

**Do not misunderstand query context:** SQL++ `query_context` resolves shorthand collection names; it **does not grant or restrict permissions**. A query with a full keyspace path can still access another collection if the credential has permission. Therefore, never cite "set query context to tenant A" as proof that tenant B cannot be read.

## 9. Spring Data @Query, Template, and Custom Queries

With tenant-per-scope, entity or repository annotations may set a baseline scope. However, when routing dynamically per tenant, `DynamicProxyable`'s `withScope()/withCollection()` takes higher precedence than annotations.

Spring Data Couchbase precedence from highest to lowest:

1. `inScope()/inCollection()` on a single fluent Template operation.
2. `withScope()/withCollection()` on a configured Template or repository.
3. `@Scope/@Collection` on a repository method.
4. `@Scope/@Collection` on a repository interface.
5. `@Scope/@Collection` on an entity.
6. Baseline scope from application configuration.

### 9.1. Using Template After Authorization

```java
// route was retrieved from the registry after authorization.
OrderDocument order = couchbaseTemplate
    .findById(OrderDocument.class)
    .inScope(route.scope())
    .inCollection(route.collection())
    .one(documentId);
```

Direct selection on a fluent operation holds the highest precedence. It is a **routing capability**, not a policy engine; callers must authorize before reaching this point.

### 9.2. @Query Should Respect Keyspace Mapping

For a repository whose scope is chosen at runtime, custom queries can use Spring Data-supported SpEL:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND status = $1")
List<OrderDocument> findByStatusCustom(String status);
```

`#{#n1ql.selectEntity}` builds the SELECT/FROM matching the entity and effective keyspace; `#{#n1ql.filter}` appends document-type mapping conditions. In a shared collection, **you must add the tenant predicate** or use a finder like `findByTenantIdAndStatus`. Never assume `#n1ql.filter` automatically adds a business tenant ID.

Avoid hardcoding a different collection in `FROM` and expecting `withScope()` to rewrite the SQL++:

```java
// Easy to read the wrong tenant when storage target is chosen dynamically:
@Query("SELECT o.* FROM `shop`.`tenant_acme`.`orders` AS o " +
       "WHERE o.status = $1")
List<OrderDocument> unsafeHardcodedQuery(String status);
```

Queries with hardcoded keyspaces must be audited separately. In practice, use query derivation, appropriate SpEL, or templates with a keyspace selected from a trusted registry.

### 9.3. Never Concatenate User-Supplied Collection Names into SQL++

```java
// Do not do this:
String sql = "SELECT o.* FROM " + requestedScope
           + "." + requestedCollection
           + " AS o";
```

Beyond unauthorized routing risks, this builds SQL++ identifiers from untrusted input. Query parameters are suited for **values**, not arbitrary keyspace substitution in `FROM`. Choose routes from a system-managed mapping and use proper Spring Data/SDK APIs.

## 10. Reactive APIs: Do Not Rely on Uncontrolled ThreadLocal Tenant State

In `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate`, execution may hop across threads. Storing a tenant in a mutable `ThreadLocal` and reading it inside the repository layer is error-prone without a verified context propagation strategy.

A clearer pattern is **passing the authorized tenant through the reactive pipeline**:

```java
import reactor.core.publisher.Mono;

public interface ReactiveTenantAccessPolicy {
    // Mono completes if allowed; emits an error if denied.
    Mono<Void> requireReadOrders(String principalId, String tenantId);
}

public interface ReactiveTenantRegistry {
    // Emits only the route of an ACTIVE tenant.
    Mono<TenantOrderRoute> activeOrdersRoute(String tenantId);
}
```

Reactive repository:

```java
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.DynamicProxyable;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

@Collection("orders")
public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String>,
                DynamicProxyable<ReactiveOrderRepository> {
}
```

Reactive service:

```java
import org.springframework.security.access.AccessDeniedException;
import reactor.core.publisher.Mono;

public Mono<OrderDocument> findOrderReactive(
        String principalId,
        String requestedTenantId,
        String documentId) {

    return reactiveAccessPolicy
        .requireReadOrders(principalId, requestedTenantId)
        .then(reactiveRegistry.activeOrdersRoute(requestedTenantId))
        .switchIfEmpty(Mono.error(
            new AccessDeniedException("Tenant unavailable")
        ))
        .flatMap(route ->
            reactiveOrderRepository
                .withScope(route.scope())
                .withCollection(route.collection())
                .findById(documentId)
        )
        .filter(order ->
            requestedTenantId.equals(order.getTenantId())
        );
}
```

`reactiveAccessPolicy`, `reactiveRegistry`, and `reactiveOrderRepository` are service dependencies (constructor-injected in production code). This method merely illustrates how to *compose* the pipeline.

**Note:** if membership checks or registry lookups perform blocking calls, never invoke them directly on the event loop; use reactive access or offload deliberately. Never call `block()` inside a reactive request pipeline to "wait" for authorization decisions.

When using reactive Spring Security, extract the principal from the validated security context. Never read `principalId` from a body field and let callers impersonate someone else.

## 11. Indexes and Consistency Across Tenant Models

### Tenant-per-Scope

With separate scopes:

```sql
CREATE INDEX ix_orders_status_acme
ON `shop`.`tenant_acme`.`orders`(status);

CREATE INDEX ix_orders_status_globex
ON `shop`.`tenant_globex`.`orders`(status);
```

Each collection has its own indexes. When provisioning a new tenant, provision both scopes/collections **and indexes** before opening traffic.

Full SQL++ statement:

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop`.`tenant_acme`.`orders` AS o
WHERE o.status = "CONFIRMED";
```

Even if the Query Service has a `query_context` set for another tenant, the full keyspace path still points to `tenant_acme.orders`. **Query context does not enforce tenant isolation.**

### Shared Collection

With multiple tenants in `shop.shared.orders`, every business query needs the corresponding `tenantId` predicate and indexes leading with `tenantId` where appropriate:

```sql
CREATE INDEX ix_orders_tenant_status
ON `shop`.`shared`.`orders`(tenantId, status);
```

Use `EXPLAIN` to inspect query plans and verify tenant queries do not widen into scans outside their intended scope.

### KV and SQL++ Have Different Characteristics

- `findById` is typically key-based KV and needs no SQL++ secondary index.
- Property-based finders run over SQL++ and require matching indexes on the exact collection.
- After a KV write, an index may not update immediately; SQL++ queries may miss the document under default scan consistency.
- Stronger consistency for queries (such as `REQUEST_PLUS` where appropriate) can increase latency. Balance against business requirements and measure.

If a document is not found, verify **tenant authorization → route → keyspace → KV → query/index** in order before assuming data was lost.

## 12. TTL, CAS, and Transactions in Multi-Tenant Systems

### 12.1. TTL and Data Lifecycle

Collections can have different document expiration policies depending on Couchbase version/configuration. Tenants may also have different retention needs: for example, enterprise tenants retaining orders longer than trial tenants.

- With tenant-per-scope, TTL can be configured per **collection** or per document; scopes have no `maxTTL` of their own.
- With a shared collection, collection policy applies uniformly; tenant-specific lifetimes must be controlled by the application on write and must respect bucket/collection upper limits.
- Never apply short expiries to data that must be retained long-term under contracts or regulations.

### 12.2. CAS and Optimistic Locking

Couchbase CAS detects conflicts on **a specific document within a collection**. Spring Data's `@Version` can support optimistic locking during updates.

CAS does not authenticate users or prove tenant ownership. If two tenants have key `order::1001` in two separate collections, they remain two independent documents with independent versions.

### 12.3. Multi-Document Transactions

Creating an order, deducting inventory, and recording a business event via separate `save` calls do not automatically form a transaction. When business rules require atomicity, use the appropriate Couchbase/Spring Data transaction API, handle retries, and check version support requirements.

**Never use transactions as a tenant-validation measure.** Authorization must occur before assembling the operation sequence; every document/keyspace inside a transaction must belong to resources allowed by policy.

## 13. Tenant Lifecycle: Onboarding, Suspension, Relocation, and Offboarding

Tenant routing is part of system operations, not just repository code.

### 13.1. Onboarding a New Tenant

1. Create a **stable** tenant ID in the registry with status `PROVISIONING`.
2. Choose the storage model and keyspace from a system-managed policy.
3. Provision scopes/collections and indexes if using tenant-per-scope.
4. Grant DB permissions or configure service permissions within the required scope.
5. Test permissions and reads/writes on the newly created keyspace.
6. Transition registry status to `ACTIVE` once all resources are ready.
7. Create initial membership for the tenant administrator through a verified approval workflow.

Never mark a tenant `ACTIVE` before all resources and permissions are provisioned, avoiding routing to nonexistent collections or falling back to `_default`.

### 13.2. Suspending a Tenant or Revoking Membership

When a tenant is `SUSPENDED` or a user's membership is revoked:

- Policies must block operations promptly according to product consistency requirements.
- The registry must not return active routes for suspended tenants.
- Membership and route caches must have invalidation/TTL strategies aligned with revocation SLAs.
- Background jobs or queued tasks must re-check tenant permissions/status at execution time when required.

**Never treat empty or unknown status as "select default tenant."** Unknown or inactive tenants must fail safely.

### 13.3. Moving a Tenant to Another Scope/Bucket

If a tenant needs to move to a different keyspace:

1. Provision target keyspace, indexes, and permissions.
2. Copy documents, verifying schema, keys, expiry, mapping metadata, and related data.
3. Establish a write strategy during transition: controlled write pause or suitable synchronization.
4. Verify data at the target and execute a controlled route cutover.
5. Refresh caches and monitor errors/latency.
6. Clean up the old keyspace only after confirming rollback/retention requirements.

Changing a registry mapping or calling `withScope` **does not automatically migrate data**.

### 13.4. Offboarding

Define retention, backup, data deletion, and access policies in line with applicable regulations. Do not blindly drop a scope on request: active transactions, retention requirements, or running jobs may still exist.

## 14. Testing Against Cross-Tenant Access

Multi-tenancy requires **negative tests**, not just happy-path tests for valid users.

| Scenario | Data | Expected Outcome |
| --- | --- | --- |
| User A reads Tenant A orders | Valid membership and read permission | Allowed; hits Tenant A's collection. |
| User A requests Tenant B | No membership in Tenant B | Rejected before calling the repository. |
| User A has read permission but attempts delete | Lacks `DELETE_ORDER` | Rejected. |
| User A passes Tenant B order ID on Tenant A route | ID from another tenant | Neither returns nor modifies Tenant B data. |
| User alters `tenantId` in JSON on create | Spoofed payload | Server ignores or rejects the value; assigns authorized tenant. |
| `SUSPENDED` tenant | Registry is inactive | Rejected; no fallback. |
| Shared collection: query missing tenant predicate | Unscoped `findByStatus` or export | Tests must catch this; endpoint must never return cross-tenant data. |
| User A invokes SQL++ targeting another scope | Broad-privilege service credential | App policy must block unauthorized keyspace selection. |
| Attempt to update same key in Tenant B | Matching key, different scope | Tenant B's document remains untouched. |
| Membership revoked while cached | User A loses access | New calls blocked per revocation SLA. |
| Reactive flow handles requests A and B concurrently | Two different tenants | No context/proxy leakage between streams. |
| Tenant provisioned without collection/index | Registry not yet ACTIVE | Read/write APIs blocked until target is ready. |

**Effective testing technique:** seed two tenants with identical document IDs containing different payloads. That way, if a route is misapplied, tests observe a clear mismatch rather than merely an empty result.

Beyond HTTP APIs, also test scheduled jobs, message consumers, batch exports, admin endpoints, and ETL tools—these data paths can bypass controller authorization.

## 15. Common Design Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Using `tenantId` from the URL directly as a scope name. | Allows accessing other tenants if the service account has broad permissions. | Check authorization and trusted registry before choosing the route. |
| Relying on `query_context` to isolate tenants. | Full SQL++ keyspaces can bypass context if credentials allow. | Use app authorization + RBAC and never expose arbitrary queries. |
| Failing to check **operation-level** permissions. | Users with READ can still WRITE/DELETE. | Enforce distinct permissions for read/write/delete/export. |
| Using a shared collection with finders lacking `tenantId`. | Cross-tenant data leakage. | Require tenant predicates from trusted context and matching indexes. |
| Calling `findById(id)` directly in a shared collection. | Can read another tenant's document if ID is known. | Use tenant-namespaced IDs + verify ownership before returning/updating. |
| Persisting `tenantId` verbatim from request body. | Ownership spoofing. | Server assigns tenant ID from the authorized route. |
| Registry lacks tenant status. | Unprovisioned or suspended tenants remain accessible. | Track `PROVISIONING/ACTIVE/SUSPENDED` status and fail closed. |
| Changing scope while forgetting collection. | Hits wrong collection or "not found." | Specify both `withScope` and `withCollection`. |
| Creating scopes/collections for every tenant without scale limits. | Exhausts resource limits, spikes index/provisioning cost. | Compare with shared-collection model and verify version limits. |
| Storing mutable global tenant context in a singleton service. | One tenant's request leaks into another tenant's route. | Explicit routing, local proxies, tested context propagation. |
| Using a bucket-wide Couchbase account and skipping app policies. | DB RBAC does not separate scopes the account is allowed to access. | Apply least privilege and service-layer authorization. |
| Changing tenant route without migrating data. | Reads/writes hit the wrong location; inconsistent state. | Follow a verified data migration and cutover process. |

## 16. Scenario Exercises

### Question 1. Two Tenants with Separate Collections Share an ID

Tenants `acme` and `globex` both have document key `order::1001`. An API receives:

```text
GET /tenants/globex/orders/order::1001
```

The caller holds membership only in tenant `acme`.

**Answer:** reject before querying. Duplicate IDs are not the issue; **requesting unauthorized tenant B** is the issue.

### Question 2. Service Account Has Access to Every Scope

An application uses `shop.tenant_acme.orders` and `shop.tenant_globex.orders`. The Couchbase account can read both. A developer allows the frontend to pass the scope directly to `withScope()`.

**Answer:** unsafe. RBAC on the same account cannot prevent switching to another scope within its granted set. Check membership and permissions, then resolve the route from a controlled registry.

### Question 3. Tens of Thousands of Small Tenants

Each tenant has only a few hundred orders, yet the application plans to create three collections per tenant.

**Answer:** evaluate limits and management overhead for your version. A shared collection with `tenantId`, tenant-leading indexes, and strict authorization layers may be a much better fit; never assume tenant-per-scope scales infinitely.

### Question 4. Shared Collection and a Query Missing tenantId

Repository:

```java
List<SharedOrderDocument> findByStatus(String status);
```

A service calls this method for a Tenant A user.

**Answer:** the query can return orders across multiple tenants. Use a finder taking `tenantId` from the authorization context or enforce tenant predicates in the data access layer; block unscoped methods on tenant endpoints.

### Question 5. Request B Reuses Request A's Proxy

A singleton service stores a `currentRepository` field and overwrites it per tenant on every request.

**Answer:** prone to race conditions. Never store tenant selection on a mutable singleton; keep the returned proxy in a request-local variable or pass the route explicitly.

### Question 6. Does Changing Query Context Prevent SQL++ from Reading Another Tenant?

**Answer:** no. Query context only resolves shorthand collection names. A full path still reads another collection if the account has permissions. Authorization must be enforced in the application and/or via restricted RBAC credentials.

## 17. Design and Code Review Checklist

1. **Data model:** choose scope-per-tenant, collection-per-tenant, shared collection, or bucket-per-tenant based on scale and isolation requirements.
2. **Tenant identity:** use a stable internal tenant ID; never accept arbitrary scope names from requests.
3. **Authentication:** derive principal from a verified authentication source.
4. **Authorization:** check active membership and operation-specific permissions before touching the DB.
5. **Tenant Registry:** return routes only for ACTIVE, provisioned tenants mapped by the system.
6. **Repository/Template:** select both scope and collection; never expose unguarded raw access.
7. **Shared collection:** every read/query/export path must carry a tenant predicate; ID-based KV operations must enforce ownership checks and key conventions.
8. **RBAC:** least privilege per scope/collection; understand the risk of broad-privilege service accounts.
9. **SQL++ and indexes:** index the right collections; never treat query context as a security boundary.
10. **Writes and concurrency:** server assigns tenant ID, validates payloads, and uses CAS/optimistic locking when needed.
11. **Reactive:** never rely on mutable `ThreadLocal`; pass context explicitly and test concurrent requests.
12. **Tenant lifecycle:** model onboarding, suspension, revocation, migration, and offboarding with explicit states and workflows.
13. **Testing:** include cross-tenant negative tests for CRUD, finders, admin/exports, background jobs, and reactive flows.
14. **Audit:** log internal tenant ID, actor, and policy outcome at appropriate detail levels without logging tokens or unnecessary sensitive data.

## Key Takeaways

**Tenant routing only answers "where to access"; authorization answers "who is allowed to do what."** With Spring Data Couchbase, `DynamicProxyable` and `CouchbaseTemplate` allow selecting scope/collection per request, but that selection must originate from an **authorized** registry lookup. When using a shared collection, `tenantId` must be enforced in both queries and document ID management rules. RBAC, indexes, TTL, CAS, transactions, and reactive flows must all align with your chosen tenant model—never expect annotations or query context to build a security wall on their own.

## References

- [Couchbase Server — Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html): data organization, tenant separation, permissions, and scope/collection limits.
- [Couchbase Server — Roles](https://docs.couchbase.com/server/current/learn/security/roles.html): `data_reader`, `data_writer`, `query_select`, and resource permissions.
- [Couchbase Server — RBAC REST API](https://docs.couchbase.com/server/current/rest-api/rbac.html): representing permissions on buckets, scopes, and collections.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): `DynamicProxyable`, `inScope`/`inCollection`, `withScope`/`withCollection`, and precedence order.
- [Spring Data Couchbase — DynamicProxyable Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/DynamicProxyable.html): generic types and dynamic routing API signatures.
- [Spring Data Couchbase — Repository Queries](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): query derivation, SpEL, and index requirements.
