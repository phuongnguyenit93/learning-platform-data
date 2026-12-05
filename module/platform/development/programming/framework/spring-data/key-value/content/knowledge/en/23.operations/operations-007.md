# Data Isolation by Usage Group and Security Limits of Keyspaces

In Spring Data KeyValue, a **keyspace** is a namespace used to group entities of the same type or storage purpose. An entity can declare a keyspace with `@KeySpace` and then be manipulated via `KeyValueTemplate`, `KeyValueOperations`, or repositories. Keyspaces help organize data and avoid mixing entity groups, but by themselves they are not authentication, authorization, or encryption mechanisms.

With the `SPRING_DATA_KEY_VALUE` module, data is commonly stored in the Map adapter during learning and testing; other adapters may connect to an external store. Regardless of the adapter used, the application must still control who is allowed to read, create, update, or delete data. Especially in multi-tenant applications, tenant filtering must be present on every data-access path, including direct calls to `KeyValueTemplate`.

## 1. Keyspaces Group Data

A keyspace is the storage region name an adapter uses to distinguish groups of entities. An entity can declare its keyspace explicitly:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public long getPrice() { return price; }
}
```

`@KeySpace("products")` defines the namespace of `Product`; `@Id` identifies each entity's key within that namespace. Another entity can use its own keyspace:

```java
@KeySpace("audit-events")
public class AuditEvent {
    @Id
    private String id;

    private String eventType;
    private String actorId;
}
```

Separating `products` and `audit-events` organizes data by type and lifecycle. For example, product data may be updated frequently, whereas audit events require separate retention and access policies.

Keyspaces can be used to separate:

- Entity groups by business domain.
- Data with different lifecycles or retention policies.
- Temporary data and longer-lived data, if the adapter/store supports separate configuration.
- Data regions with different query patterns or sizes.

Do not create a keyspace from arbitrary client-supplied values. A keyspace name is part of configuration/mapping; if partitioning by tenant is needed, explicitly design routing and verify adapter limits.

## 2. Keyspaces Are Not Security Boundaries

A keyspace helps categorize data, but it does not by itself answer:

- Is the current user allowed to read this entity?
- Does the user belong to the tenant that owns the entity?
- Is the current role permitted to update or delete the data?
- Is the request allowed to access the `audit-events` keyspace?

These decisions belong to application or store authentication and authorization. `@KeySpace` does not automatically create ACLs, check principals, or encrypt data.

Responsibility boundary diagram:

```text
HTTP request
    |
    v
Authentication: who is calling?
    |
    v
Authorization: what are they allowed to do?
    |
    v
Tenant scope: which tenant does the data belong to?
    |
    v
Service / repository policy
    |
    v
KeyValueTemplate / KeyValueOperations
    |
    v
Keyspace + KeyValueAdapter + store
```

If a controller or service calls `repository.findAll()` and returns all results, the keyspace does not automatically filter by user. If a bean has access to `KeyValueOperations`, that bean can operate directly on data without going through tenant rules in another service. Therefore, control where access to repositories/templates is granted as well.

## 3. Data Isolation Models

There are multiple isolation levels; choose based on security requirements, tenant scale, and adapter capabilities.

| Model | Organization | Suitable when | Limitations |
|---|---|---|---|
| Shared keyspace, with `tenantId` | Entity has a tenant property; queries always filter by tenant | Many tenants, same schema, shared adapter | Every access path must apply the tenant filter |
| Shared keyspace, tenant-prefixed ID | Storage ID includes tenant ID and entity ID | Clear tenant-scoped ID lookups are desired | ID construction must be standardized and service checks are still required |
| Separate keyspace/store per usage group | Entities or adapters use separate namespaces | Data groups have different lifecycles/policies | Static per-entity keyspaces do not change dynamically per request tenant |
| Separate physical store or namespace per tenant | Each tenant has its own adapter/database/namespace | Strong isolation or separate operational policies required | Increases operational cost and requires accurate routing |

Models can be combined. For instance, an application might use dedicated stores for large tenant groups while still using `tenantId` and composite IDs inside each store for application-level access protection.

## 4. Shared Keyspace: Storing tenantId on Each Entity

A common approach is storing multiple tenants in the same keyspace while recording the owning tenant on each entity:

```java
@KeySpace("tenant-products")
public class TenantProduct {

    @Id
    private String storageKey;

    private String tenantId;
    private String productId;
    private String category;

    protected TenantProduct() {
    }

    public TenantProduct(
            String storageKey,
            String tenantId,
            String productId,
            String category
    ) {
        this.storageKey = storageKey;
        this.tenantId = tenantId;
        this.productId = productId;
        this.category = category;
    }

    public String getStorageKey() { return storageKey; }
    public String getTenantId() { return tenantId; }
    public String getProductId() { return productId; }
    public String getCategory() { return category; }
}
```

The repository declares queries that always include tenant in the condition:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface TenantProductRepository
        extends CrudRepository<TenantProduct, String> {

    List<TenantProduct> findByTenantIdAndCategory(
            String tenantId,
            String category
    );

    List<TenantProduct> findByTenantIdAndProductId(
            String tenantId,
            String productId
    );
}
```

This example uses `List` for the `productId` query so it does not implicitly assume uniqueness is already enforced. If business rules guarantee each tenant has only one product with that `productId`, you can switch to a single-value return type and add a corresponding uniqueness safeguard.

When reading a list by category, always pass the tenant ID into the query. A `findByCategory(category)` method without a tenant filter risks returning data across multiple tenants.

## 5. Embedding the Tenant ID in the Storage Key

For reading a single entity by ID, `CrudRepository.findById(id)` is the dedicated key-lookup method. It does not automatically add a `tenantId` condition. You can build a storage key that includes the tenant ID:

```java
public final class TenantKeys {

    private TenantKeys() {
    }

    public static String productKey(String tenantId, String productId) {
        // Example assumes both components are normalized and do not contain ':'.
        return tenantId + ":" + productId;
    }
}
```

If components can contain the delimiter, use an unambiguous encoding or length-prefixed representation; never concatenate strings arbitrarily and assume two distinct pairs always produce two distinct keys.

The service obtains the tenant from the authenticated context, not arbitrarily from the request body:

```java
public interface CurrentTenant {
    String requireTenantId();
}
```

```java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class TenantProductService {

    private final TenantProductRepository repository;
    private final CurrentTenant currentTenant;

    public TenantProductService(
            TenantProductRepository repository,
            CurrentTenant currentTenant
    ) {
        this.repository = repository;
        this.currentTenant = currentTenant;
    }

    public TenantProduct get(String productId) {
        String tenantId = currentTenant.requireTenantId();
        String storageKey = TenantKeys.productKey(tenantId, productId);

        TenantProduct product = repository.findById(storageKey)
                .orElseThrow(() -> new ProductNotFoundException(productId));

        // Defensive check in case legacy data or key mapping is wrong.
        if (!tenantId.equals(product.getTenantId())) {
            throw new ProductNotFoundException(productId);
        }

        return product;
    }

    public TenantProduct create(String productId, String category) {
        String tenantId = currentTenant.requireTenantId();
        String storageKey = TenantKeys.productKey(tenantId, productId);

        return repository.save(new TenantProduct(
                storageKey,
                tenantId,
                productId,
                category
        ));
    }

    public List<TenantProduct> findByCategory(String category) {
        String tenantId = currentTenant.requireTenantId();
        return repository.findByTenantIdAndCategory(tenantId, category);
    }
}
```

`CurrentTenant` is an application abstraction; its implementation can read a verified tenant claim from the security principal or a tenant context established after authentication. Do not trust a client-supplied tenant ID without verifying the caller is permitted to act for that tenant.

Composite IDs allow `findById` to hit the exact tenant-scoped key. The `tenantId` check on the entity is an extra defensive layer, helpful when legacy data or key-generation code is buggy. It does not replace authorization and does not protect other queries if those queries lack a tenant filter.

## 6. Wrapping Repositories to Avoid Missing Tenant Filters

If controllers, batch jobs, and multiple services all call a repository directly, any caller might forget the tenant condition. Place the repository behind a service or gateway exposing a tenant-aware API:

```java
public interface ProductCatalog {
    TenantProduct get(String productId);
    List<TenantProduct> findByCategory(String category);
    TenantProduct create(String productId, String category);
    void delete(String productId);
}
```

The `ProductCatalog` implementation always obtains the tenant from `CurrentTenant`, constructs storage keys properly, and uses tenant-filtered queries. Controllers inject only `ProductCatalog`, not `TenantProductRepository` or `KeyValueTemplate` directly.

For batch jobs or message consumers without an HTTP principal, establish a dedicated tenant context mechanism: the tenant can come from an authenticated message, job partition, or authorized tenant list. Do not fall back to a default tenant when there is no clear identity.

If an operation needs to access data across multiple tenants (such as an administrative task), create a separate API, require explicit administrative permissions, and record an audit trail. Never omit the tenant filter in a shared method hoping callers will always pass the right parameter.

## 7. Static Keyspaces and Per-Tenant Isolation

`@KeySpace("tenant-products")` binds a keyspace name to an entity type. It does not automatically become `tenant-products-<tenantId>` per request. If each tenant needs its own physical namespace, you need routing or an adapter/store designed to select the namespace per tenant.

Possible implementation approaches include:

- A separate adapter/store instance per tenant.
- A separate database or namespace within the store, selected via a tenant-aware routing layer.
- A custom adapter that reads the verified tenant context and applies the corresponding namespace to every operation.

These approaches are architectural choices for the application and adapter. Verify whether the adapter supports creating/selecting namespaces, connection lifecycles, and cleanup. Never assume that appending a tenant ID to `@KeySpace` causes Spring Data to create dynamic isolation automatically.

If using `ThreadLocal` to pass the tenant to a routing layer, clean up the context after every request and ensure propagation across executor/async/reactive boundaries. Missing cleanup can cause subsequent requests to use the wrong tenant. In reactive systems, use proper context propagation instead of relying on ordinary thread locals.

## 8. Security Limits When Using KeyValueTemplate Directly

Repositories are a convenient abstraction, whereas `KeyValueTemplate` and `KeyValueOperations` allow lower-level operations. For example:

```java
Product product = keyValueTemplate.findById(id, Product.class)
        .orElseThrow();
```

This snippet looks up only by ID and entity type. It does not infer the current tenant, check principal permissions, or add a tenant filter. When using the template directly in a service, apply the exact same key-construction or permission-checking rules as with repositories.

Do not inject `KeyValueTemplate` into controllers to accept arbitrary keyspaces, IDs, or class names from requests. Callers could attempt to access out-of-scope data if the application permits arbitrary namespace selection. Keep templates in the internal persistence/service layer and expose only controlled business operations.

A helpful rule is: every read/write path must cross a policy boundary. When multiple repositories or template beans exist, clearly define which components may access each data group and tenant.

## 9. Controlling Access by Data Group

Not every entity in an application has the same sensitivity. You can define policies by group:

| Data group | Example | Recommended controls |
|---|---|---|
| Public data | Published product catalog | Allow reading only public fields; control write permissions |
| Tenant data | Tenant-specific profiles, orders, configs | Mandatory tenant scope on every query and ID operation |
| Internal data | Operational configs, integration details | Dedicated role/service account; not exposed via regular APIs |
| Audit/security events | Access history, permission changes | Restricted read/write permissions; separate retention and audit policies |
| Temporary data | Caches or session state | TTL/eviction per adapter capability; never use as a durable source |

Keyspace names can reflect data groups for operational clarity, but a keyspace name must never be treated as a permission policy. For example, `audit-events` only aids classification; permission to read audits must still be enforced at the service and/or store.

## 10. Protecting CRUD Operations

Tenant scoping must be applied to every category of operation:

| Operation | Risk without tenant scope | Protection |
|---|---|---|
| `findById` | Reading another tenant's entity if IDs are guessable | Use tenant-prefixed IDs and verify owning tenant |
| `findAll` | Returning entities from all tenants | Do not expose directly; use tenant-aware queries |
| `findAllById` | An ID batch could include another tenant's keys | Build keys from current tenant and filter results |
| `save` | Overwriting another tenant's entity if reusing their ID | Build storage key from current tenant; check update permission |
| `deleteById` | Deleting an entity outside the tenant | Use tenant-scoped key and verify ownership |
| Property queries | Query returns cross-tenant data | Every predicate must include tenant ID |
| Bulk operations | Updating/deleting over too broad a scope | Require tenant filter or dedicated admin permission |

For update operations, do not validate only the tenant in the input payload. Load the existing entity by its tenant-scoped key, verify permission, and only then update allowed fields. Never allow clients to overwrite `tenantId` or `storageKey` in the payload.

## 11. Testing Isolation Between Two Tenants

An important test creates two entities with the same `productId` belonging to two different tenants. Their storage keys must differ, and tenant A's query must never return tenant B's data.

Example of testing a service with a test-mutable tenant context:

In the test class, create a `MutableCurrentTenant` and pass that same instance into `TenantProductService` when instantiating the service. `repository` is the Map-backed `TenantProductRepository` injected from the test context.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

@Test
void tenantsMustNotReadEachOthersProducts() {
    currentTenant.set("tenant-a");
    service.create("p-100", "hardware");

    currentTenant.set("tenant-b");
    service.create("p-100", "books");

    currentTenant.set("tenant-a");
    assertEquals("hardware", service.get("p-100").getCategory());

    currentTenant.set("tenant-b");
    assertEquals("books", service.get("p-100").getCategory());
}
```

In tests, `currentTenant` can be a fake implementation of `CurrentTenant`:

```java
final class MutableCurrentTenant implements CurrentTenant {

    private String tenantId;

    void set(String tenantId) {
        this.tenantId = tenantId;
    }

    @Override
    public String requireTenantId() {
        if (tenantId == null) {
            throw new IllegalStateException("Tenant is not set");
        }
        return tenantId;
    }
}
```

`currentTenant.set(...)` is a test-fixture API; in the real application, the tenant must come from the authenticated security context. If the fixture uses a thread local, reset the tenant in `@AfterEach` so it does not leak to other tests.

Add negative tests as well:

- Tenant A cannot read Tenant B's storage key.
- Tenant A's category query does not return Tenant B's entities.
- Tenant A cannot update or delete Tenant B's entities.
- Requests missing a tenant identity are rejected before touching the repository.
- Users with the right tenant but insufficient roles are still denied sensitive operations.
- Direct template paths cannot be used to bypass service policies.

If the adapter supports separate namespaces, test routing to confirm tenants A and B route to their respective namespaces. If production uses an external store, run these tests against the real adapter rather than relying solely on Map tests.

## 12. Common Mistakes

**Treating keyspaces as ACLs.** `@KeySpace` categorizes namespaces; it does not authenticate or authorize callers. Add authorization in services/stores.

**Using `findById` without considering tenant.** Repository CRUD lookup searches by ID without adding a tenant predicate automatically. Use composite keys or tenant-aware lookups.

**Filtering by tenant only in the controller.** Batch jobs or other services can call repositories directly and skip the filter. Place policy at a shared service/gateway layer.

**Trusting tenant IDs from requests.** Clients can alter tenant IDs to probe other users' data. Obtain tenant from the verified principal/claim and enforce permissions.

**Exposing `findAll()` or `KeyValueTemplate` directly.** These APIs can read beyond the current tenant's scope. Never expose them through controllers or public services.

**Assuming `@KeySpace` changes per request.** An entity's keyspace mapping does not automatically become a per-tenant namespace. Intentional routing/adapter support is required to separate physical namespaces.

**Using composite IDs without encoding rules.** Two distinct component pairs can collide if the delimiter appears in data. Normalize or use unambiguous encoding.

**Forgetting tenant scope on delete or bulk operations.** A delete query missing a tenant predicate can affect multiple tenants. Always enforce scope verification before execution.

**Leaking tenant context across requests.** Thread-local or custom contexts must be cleared and propagated properly across async/reactive boundaries.

## 13. Design Process for Keyspaces and Tenant Isolation

When designing an application with multiple data groups or tenants, follow these steps:

1. Classify entities by business domain, sensitivity, lifecycle, and retention.
2. Assign stable keyspaces for each entity group; never take arbitrary keyspace names from clients.
3. Choose a tenant model: shared keyspace with tenant field, tenant-prefixed ID, or separate store/namespace.
4. Derive tenant identity from the authenticated principal or trusted source.
5. Place repositories behind services/gateways so all operations enforce tenant policy.
6. Protect `findById`, `findAll`, query methods, updates, deletes, and bulk operations.
7. Restrict `KeyValueTemplate`/`KeyValueOperations` beans to the internal persistence layer.
8. If routing namespaces dynamically, verify adapter support and manage tenant context safely.
9. Test cross-tenant access, unauthorized actions, and administrative operations.
10. Verify production adapters for ACLs, encryption, network security, durability, and cleanup.

## 14. Keyspace Security Checklist

- [ ] Keyspaces have fixed names aligned with entity groups or storage purposes.
- [ ] Keyspaces are never treated as authentication, authorization, or encryption mechanisms.
- [ ] Tenant IDs come from authenticated identity rather than trusting payloads directly.
- [ ] Storage IDs are tenant-scoped or lookups always verify the owning tenant.
- [ ] Every list query includes a tenant predicate.
- [ ] Updates, deletes, and bulk operations are all tenant-scoped.
- [ ] Controllers do not expose `findAll()` or arbitrary template APIs.
- [ ] Access to repositories/templates is restricted to the appropriate layer.
- [ ] Tenant context is cleaned up and propagated properly across async/reactive execution.
- [ ] Negative tests exist for cross-tenant access and missing permissions.
- [ ] Production stores have appropriate ACLs, credentials, network protection, and encryption.
- [ ] Retention, backups, and data deletion are defined per usage group.

Keyspaces organize entities and route operations in a key-value store. Security boundaries must be enforced through authentication, authorization, tenant-aware keys/queries, and store access controls. By distinguishing these two roles, an application can leverage keyspaces for data organization without mistakenly relying on them as a user isolation mechanism.
