# Verifying Tenants and Preventing Wrong-Collection Access

## Lesson Objectives

In a multi-tenant (**multi-tenant**) application using **Spring Data Couchbase**, a valid database connection **does not mean** user A may view user B's orders, sessions, or invoices. The `orders-api` account may hold permission to read a **shared collection** serving many tenants; therefore, the application must verify **which tenant is authorized**, **which tenant owns each document**, and **which bucket/scope/collection each access path targets**.

This lesson belongs to the **Security** chapter of `SPRING_DATA_COUCHBASE`. The focus is not how to create a new Couchbase username, but **enforcing tenant data boundaries across every API**: document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, SQL++ queries, key-based KV operations, TTL/CAS, transactions, and reactive APIs. A common mistake is adding `tenantId` to a `SELECT` while forgetting to check `findById` or `deleteById`; another is letting HTTP input choose the collection passed to the SDK.

After this lesson, you will be able to:

- Distinguish **tenant identity**, **end user**, **Couchbase service account**, and **collection-level RBAC**.
- Identify **Broken Object Level Authorization (BOLA/IDOR)** and **cross-tenant data exposure**.
- Choose between **shared collection**, **collection/scope per tenant**, and **bucket per tenant** based on isolation, operational cost, and product limits.
- Build a `VerifiedTenantContext` from **server-verified** authentication and membership, never trusting client-asserted headers, query parameters, or JSON fields.
- Design a collection resolver that picks only **resources from a trusted registry/allowlist**, never concatenating raw bucket/scope/collection names from requests.
- Verify tenant ownership on **KV GET, insert, replace, and delete**, using **CAS** to prevent stale updates while keeping `tenantId` immutable.
- Bind `tenantId` into **SQL++ parameters** and repository methods, ensuring every query, count, page, export, and batch job applies the same tenant policy.
- Write positive/negative tests distinguishing **app-level denial** from **Couchbase RBAC denial**, while avoiding leaking the existence of another tenant's documents.
- Audit RBAC, logging, indexes, TTL, transaction metadata, and new-tenant onboarding prior to deployment.

> **Prerequisites:** Examples use Couchbase Server supporting scopes/collections (7.0+), bucket `training`, scope `commerce`, and collection `orders`. Use compatible Spring Boot, Java SDK 3.x, and Spring Data Couchbase versions. All sample data is synthetic. **Never run cross-tenant tests against production data.** Collection-level role names apply to supported Enterprise Server/Capella environments; Community Edition has RBAC limitations.

## 1. Three Identity Layers That Must Not Be Conflated

A request passes through at least three distinct entities:

1. **End user / client principal:** the person or system calling the HTTP API, authenticated via session/token/mTLS at the API gateway or application.
2. **Tenant:** the organization/data space the principal is currently authorized to represent. One user may belong to **multiple** tenants yet selects one active tenant per request.
3. **Database identity:** the Couchbase account (e.g., `orders-api`) used by Spring Boot to connect; in a shared collection, it typically holds privileges across **many users' and tenants' documents**.

```mermaid
flowchart LR
    CLIENT["Client / End user"]
    AUTH["Authentication: verified JWT/session"]
    TENANT["Membership + authorized tenant context"]
    API["Orders service"]
    SDK["Couchbase SDK: orders-api credential"]
    TARGET["Bucket / Scope / Collection + Document"]
    CLIENT --> AUTH --> TENANT --> API --> SDK --> TARGET
```

**Example:** Alice is authorized for `tenant-a`. The API may share `orders-api` to serve both Alice and Bob from `tenant-b`. When Alice calls `GET /orders/order::b-123`, the Couchbase account can still read that document if both tenants live in `orders`; **the application must deny access before returning any result**.

### 1.1. BOLA/IDOR in Couchbase

**Broken Object Level Authorization (BOLA)** occurs when an endpoint accesses an object by ID without verifying the caller is authorized for that object. In Couchbase, a document key like `order::a-1001` is a **data address**, not proof of ownership.

**Dangerous scenarios:**

- `repository.findById(id)` fetches an order by client-supplied ID and the controller returns the JSON without checking `tenantId`.
- `repository.deleteById(id)` directly deletes another tenant's document.
- `CouchbaseTemplate` queries by `status` while omitting `tenantId`; a reporting endpoint returns multiple tenants.
- `PATCH /orders/{id}` accepts JSON containing `tenantId` and calls `save`, allowing forged ownership transfer.
- A client parameter `collection=sessions` is passed into `bucket.scope(collection)`, diverting the app account into unrelated data.
- Batch exports run with admin credentials and skip the HTTP API's tenant filter.

**Distinguishing the bugs:** Properly bound SQL++ still leaks data if `tenantId` comes unverified from the client. Conversely, Couchbase RBAC at the collection level **does not enforce per-document authorization by `tenantId`**.

### 1.2. Invariants for Tenant Access

A secure system maintains:

| Invariant | Meaning |
| --- | --- |
| **Tenant verified before access** | Never construct `tenantContext` solely from `X-Tenant-Id` or JSON body. |
| **Collection chosen from trusted config** | Callers never supply bucket/scope/collection names directly to the SDK. |
| **Document tenant owner is unforgeable** | Tenant is stamped server-side at creation; updates cannot arbitrarily reassign tenant. |
| **All reads/writes check the same tenant** | KV, SQL++, templates, repositories, batch jobs, and reactive flows all enforce it. |
| **DB privileges are a secondary layer** | Collection RBAC limits account scope; app policy enforces tenant isolation inside shared collections. |
| **Fail closed** | Unverified tenant or missing mapping → deny, never fall back to `_default`. |
| **No cross-tenant existence leakage** | Out-of-scope IDs do not reveal existence, body, or metadata in responses. |

References: [OWASP API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/), [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 2. Choose a Tenant Isolation Model Before Writing Repositories

In Couchbase, data models can isolate by **document**, **collection**, **scope**, or **bucket**. No single choice fits every workload: weigh blast radius, tenant count, RBAC, and operational overhead.

### 2.1. Three Common Models

| Model | Resource Example | Pros | Risks / Costs |
| --- | --- | --- | --- |
| **Shared collection** | `training.commerce.orders` holds all tenants, each doc has `tenantId` | Minimal schema/index overhead; easy controlled aggregate queries | RBAC stops at collection level, so every API must check tenant per op; high BOLA risk if missed. |
| **Collection or scope per tenant** | `training.commerce.orders_a` and `orders_b`; or one scope per tenant | Clearer resource boundary; Enterprise/Capella support collection/scope roles | Multiplies collections/scopes, indexes/provisioning, migrations, and configs; wrong routing still crosses boundaries. |
| **Bucket per tenant** | `tenant_a.orders`, `tenant_b.orders` | Stronger admin/resource isolation; per-tenant policies/quotas | High RAM/ops overhead for buckets/indexes/backups; must manage limits and lifecycles. |

**Do not assume hierarchy names equal complete security domains.** A user holding `data_reader[training]` can still read multiple scopes/collections inside bucket `training`. A process sharing a credential authorized on both `orders_a` and `orders_b` can still route to the wrong collection despite collection-level RBAC.

### 2.2. When to Choose a Shared Collection

A shared collection usually fits when tenant count is large, per-tenant data is small, schemas and retention policies are uniform, and the team can reliably enforce and test **mandatory tenant predicates** on every query and mutation.

**Minimum requirements:**

- Every tenant-owned document carries a **non-empty, unforgeable, immutable** `tenantId` field throughout its normal lifecycle.
- ID-based reads check ownership **after KV GET and before returning any body**; updates/deletes check ownership before mutating.
- Multi-document queries include `WHERE o.tenantId = $tenantId`, with `$tenantId` verified server-side.
- Exports, scheduled jobs, and admin reports have explicit boundaries: tenant-scoped or separately approved cross-tenant operations.
- Indexes lead with tenant predicates and supported filters/sorts.
- Negative tests use **two real tenants in fixtures**, never testing just one tenant.

A shared collection **does not provide database row-level RBAC** by tenant. If contractual or regulatory rules mandate isolation at the DB credential layer, choose separate resources/credentials rather than relying solely on `tenantId` checks in code.

### 2.3. When to Choose Per-Tenant Collection/Scope/Bucket

Resource separation fits when you need role-based access limits, distinct data residency/lifecycles, stronger isolation, or very large tenants. However:

1. Check **bucket/scope/collection limits** for your Server version/Capella plan and cluster capacity before creating one collection per tenant.
2. Indexes, backups, monitoring, and migrations must be managed across many resources; operational cost scales with tenant count.
3. Never create scopes/collections **inline during HTTP requests** using the app account. Onboarding belongs to an approved provisioning identity with retries, idempotency, and audit trails.
4. Resolve resource mappings from a **trusted tenant registry**, never an unverified user header.
5. If one shared `Cluster`/credential still holds access to all tenant resources, a routing bug can read across tenants. **Per-tenant or per-boundary credentials** add defense at the cost of managing more secrets and connection pools.

### 2.4. Threat-Model Decision Flow

```mermaid
flowchart TD
    A["Data isolation requirement"]
    B{"Need DB-level isolation per tenant?"}
    C["Evaluate bucket/scope/collection per tenant + RBAC"]
    D["Shared collection with mandatory tenant predicates"]
    E["Provisioning registry + cross-tenant tests"]
    F["Check quotas, indexes, cost, backups, and ops"]
    A --> B
    B -->|"Yes"| C --> E
    B -->|"No, app-level suffices"| D --> E
    E --> F
```

In both branches, **API authentication and tenant authorization remain mandatory**. A Couchbase account merely having read access to a collection does not prove the end user is allowed to use that collection.

Source: [Couchbase Server — Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html), [Couchbase Server — Roles](https://docs.couchbase.com/server/current/learn/security/roles.html).

## 3. Building Tenant Context from Verified Identity

### 3.1. Never Trust Client-Asserted Input

All of these are **untrusted request data**, insufficient on their own to establish a tenant:

```text
GET /orders?tenantId=tenant-b
X-Tenant-Id: tenant-b
POST /orders {"tenantId":"tenant-b","status":"NEW"}
GET /tenants/tenant-b/orders
```

An API may let a user belonging to multiple tenants specify `tenant-b` in a URL, provided the server **verifies membership for `tenant-b` first**. Taking `@RequestParam String tenantId` and binding it straight into SQL++ does not perform authorization.

### 3.2. Two Verification Scenarios

**Scenario A — single tenant per principal:** After verifying the token/session, take the tenant ID from verified claims or a server-side user record. Token claims are trustworthy only once the resource server verifies **signature**, **issuer**, **audience**, **expiry**, token status, and issuance policy. For JWTs, "Base64-decoding and reading `tenant_id`" is **not verification**.

**Scenario B — one principal belongs to multiple tenants:** The client may send a selected tenant; the backend must match it against valid membership/entitlements:

```text
principal = user-17
allowedTenants = [tenant-a, tenant-c]   <- from trusted authorization service
requestedTenant = tenant-b              <- HTTP input
=> DENY (not in membership)

requestedTenant = tenant-c
=> ALLOW after verifying active account role + membership
```

When membership can be revoked mid-JWT lifetime, weigh claim TTL, authorization caching, token revocation, and server-side membership lookups. **A validly signed token can still carry stale entitlements**; design according to product risk and revocation SLAs.

### 3.3. Defining an Immutable Per-Request Context

```java
package com.example.orders.security;

public record VerifiedTenantContext(String tenantId, String principalId) {
    public VerifiedTenantContext {
        if (tenantId == null || tenantId.isBlank()
                || principalId == null || principalId.isBlank()) {
            throw new IllegalArgumentException(
                "Verified tenant and principal are required");
        }
    }
}
```

**Note:** A `record` provides **data immutability**, not **authorization**. Instantiate it **only after** authentication and tenant membership/permission checks pass; never call `new VerifiedTenantContext(request.tenantId(), request.userId())` inside a Controller. In high-risk systems, restrict construction via an internal resolver/factory and boundary tests.

A safe resolver contract:

```java
package com.example.orders.security;

import org.springframework.security.core.Authentication;

public interface VerifiedTenantResolver {
    // requestedTenantId may be null if the product has 1 tenant per user.
    // Implementations must verify the principal and real tenant membership/roles.
    VerifiedTenantContext resolve(
        Authentication authenticatedPrincipal,
        String requestedTenantId
    );
}
```

This is a **design interface**, not a built-in Spring Data Couchbase implementation. With Spring Security, `Authentication` comes from the verified security context; implementations must check `isAuthenticated()` and applicable entitlements. Without Spring Security, replace the argument type with your system's verified principal type—**never a raw header**.

### 3.4. Choosing 403 vs. 404 Responses

- If the user is unauthenticated: per API contract, typically return **401**.
- If the user lacks access to the specified tenant: **403** is appropriate when it does not leak sensitive resources.
- When a request references **another tenant's document ID**, returning **404 indistinguishable from a missing document** avoids creating an ID/tenant enumeration oracle.
- Network errors, DB authorization errors, timeouts, and malformed inputs must be classified properly; **never swallow every exception into 404** and hide broken infrastructure.

Review message consistency, response bodies, logging, and timing against your threat model; never include the real owner's `tenantId` in error responses.

Source: [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

## 4. Preventing Routing to the Wrong Bucket/Scope/Collection

### 4.1. Anti-Pattern: Taking Resource Identifiers from Requests

```java
// DO NOT DO THIS — none of the values below are verified:
String bucketName = request.getParameter("bucket");
String scopeName = request.getParameter("scope");
String collectionName = request.getParameter("collection");

var collection = cluster.bucket(bucketName)
    .scope(scopeName)
    .collection(collectionName);
```

The issue here is not just SQL++ injection. With the KV SDK, `collection(...)` takes a **real resource name**, so if the database credential has rights on multiple collections, a caller can steer the API into reading the wrong collection via an **authorization logic flaw**. In SQL++, keyspace names in `FROM` are **query structure** and cannot be substituted directly with a named parameter like `$collection`.

### 4.2. Option A: Fixed Resource for a Shared Collection

For a shared collection, the app/deployment fixes the resource target:

```java
package com.example.orders.storage;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public final class OrdersCollectionProvider {
    private final Collection orders;

    public OrdersCollectionProvider(
            Cluster cluster,
            @Value("${spring.data.couchbase.bucket-name}") String bucketName) {
        this.orders = cluster.bucket(bucketName)
            .scope("commerce")
            .collection("orders");
    }

    public Collection orders() {
        return orders;
    }
}
```

No `collectionName`, `scopeName`, or `bucketName` originates from Controller requests. `bucketName` comes from trusted environment config; validate deployment targets in production to avoid hitting the wrong cluster/bucket. A repository with `@Scope("commerce")` and `@Collection("orders")` also fixes the default resource, yet **annotations do not prove tenant ownership**.

### 4.3. Option B: Registry for Per-Tenant Collections

When each tenant has its own collection, a **governed tenant registry** maps verified tenants to resources:

```java
package com.example.orders.storage;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import java.util.Map;
import java.util.NoSuchElementException;

public final class TenantCollectionRouter {
    // Illustrative only: production loads a verified/controlled registry
    // from config/provisioning store, never from HTTP requests.
    private static final Map<String, String> ORDER_COLLECTIONS = Map.of(
        "tenant-a", "orders_a",
        "tenant-b", "orders_b"
    );
    private final Cluster cluster;

    public TenantCollectionRouter(Cluster cluster) {
        this.cluster = cluster;
    }

    public Collection ordersForVerifiedTenant(String verifiedTenantId) {
        String collection = ORDER_COLLECTIONS.get(verifiedTenantId);
        if (collection == null) {
            throw new NoSuchElementException("Tenant resource unavailable");
        }
        return cluster.bucket("training")
            .scope("commerce")
            .collection(collection);
    }
}
```

**Important:** This method accepts `verifiedTenantId` from `VerifiedTenantResolver`, never raw `request.tenantId`. `Map.of` merely illustrates an **allowlist**, not a large-scale registry storage design. In production, a registry needs owners, auditing, mapping versions, onboarding/offboarding states, suspended-tenant locks, and drift detection on resource names. Never fall back to `_default._default` or `orders` when a tenant is missing.

### 4.4. Checking Database Identity Permissions

If one `orders-api` account holds both `data_reader[training:commerce:orders_a]` and `data_reader[training:commerce:orders_b]`, a registry reduces bugs yet **cannot stop compromised code inside the same process from calling `orders_b`**. If your threat model requires **credential-level isolation**, use dedicated accounts/roles per tenant or security boundary with managed secrets and connection lifecycles. Do not spawn thousands of connections indiscriminately; evaluate load, cost, and plan limits first.

Source: [Couchbase Java SDK — Collections](https://docs.couchbase.com/java-sdk/current/howtos/working-with-collections.html), [Couchbase Server — Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html).

## 5. KV GET: Verify Ownership Before Returning Data

The KV path `collection.get(documentId)` reads directly by key—it **does not run `WHERE tenantId = ...`**. `CouchbaseRepository.findById` also typically uses KV. With a **shared collection**, any document can be read by a database account holding Data Reader, so the application must verify the document's tenant.

### 5.1. Vulnerable Pattern

```java
// DO NOT DO THIS: missing tenant ownership check.
@GetMapping("/orders/{id}")
public Order getOne(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
```

An attacker who guesses or knows another tenant's valid ID can retrieve the document whenever the repository's account can read the collection. **Unpredictable keys (UUIDs)** reduce guessing yet **do not replace authorization**; IDs still leak via logs, referrers, emails, or linked records.

### 5.2. Service Checking Ownership Without Leaking Bodies

Example service using the fixed collection from `OrdersCollectionProvider` (Section 4) and `VerifiedTenantContext` resolved at the security boundary:

```java
package com.example.orders.service;

import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.example.orders.security.VerifiedTenantContext;
import com.example.orders.storage.OrdersCollectionProvider;
import org.springframework.stereotype.Service;
import java.util.NoSuchElementException;
import java.util.Objects;

@Service
public final class TenantOrderReader {
    public record OrderView(String id, String status, Long total) {}

    private final Collection orders;

    public TenantOrderReader(OrdersCollectionProvider provider) {
        this.orders = provider.orders();
    }

    public OrderView getOne(
            String documentId, VerifiedTenantContext tenant) {
        Objects.requireNonNull(tenant, "Verified tenant required");
        if (documentId == null || documentId.isBlank()) {
            throw new IllegalArgumentException("Document ID required");
        }

        JsonObject body;
        try {
            body = orders.get(documentId).contentAsObject();
        } catch (DocumentNotFoundException ex) {
            throw new NoSuchElementException("Order not found");
        }

        // NEVER serialize or log the body to HTTP before this point.
        if (!tenant.tenantId().equals(body.getString("tenantId"))) {
            throw new NoSuchElementException("Order not found");
        }
        return new OrderView(
            documentId, body.getString("status"), body.getLong("total")
        );
    }
}
```

**Why use the identical "Order not found" message?** When an ID belongs to another tenant, returning its contents, owner, or "belongs to tenant-b" creates an **existence oracle**. An HTTP exception handler can map `NoSuchElementException` to the exact same **404** response as a non-existent document. Do not map every exception to 404: network timeouts, KV permission denials, and Server errors require distinct handling and monitoring.

**Shared-collection limitation:** This code reads another tenant's document body **into server memory** before checking ownership because KV GET has no document-field predicate. Therefore, never log or trace raw bodies and perform no side effects prior to the check. If your threat model prohibits even in-memory reads, isolate resources or avoid shared-collection direct-key KV reads.

### 5.3. Wiring Controller to Tenant Resolver

```java
// Inside a Spring @RestController with constructor injection:
// tenantResolver: application-implemented VerifiedTenantResolver;
// tenantOrderReader: service above.
@GetMapping("/orders/{id}")
public TenantOrderReader.OrderView getOne(
        @PathVariable String id,
        org.springframework.security.core.Authentication authentication) {
    VerifiedTenantContext tenant = tenantResolver.resolve(
        authentication, null
    );
    return tenantOrderReader.getOne(id, tenant);
}
```

This is a **method snippet**, not a standalone Java class. In architectures where users belong to multiple tenants, pass `requestedTenantId` from the route **through the resolver to verify membership first**, never straight to `getOne`. Never expose `TenantOrderReader` or `OrderRepository` via an endpoint that bypasses the tenant resolver.

## 6. KV CREATE/UPDATE/DELETE: Never Let Clients Alter Tenant

Reading is half the problem. Writes are even riskier: attackers can **create documents under another tenant**, **overwrite a document's `tenantId`**, **delete documents**, or **clobber concurrent changes**.

### 6.1. CREATE: Stamp Tenant Server-Side, Never from Payload

A DTO accepts business fields from clients, **with no `tenantId` or keyspace**:

```java
package com.example.orders.api;

public record CreateOrderRequest(String status, long total) {}
```

Service creating the document:

```java
// Service method with "Collection orders" and VerifiedTenantContext tenant.
public String create(CreateOrderRequest payload, VerifiedTenantContext tenant) {
    if (!java.util.Set.of("NEW", "PAID").contains(payload.status())
            || payload.total() < 0) {
        throw new IllegalArgumentException("Invalid order data");
    }

    String id = "order::" + java.util.UUID.randomUUID();
    var body = com.couchbase.client.java.json.JsonObject.create()
        .put("tenantId", tenant.tenantId())
        .put("status", payload.status())
        .put("total", payload.total());

    orders.insert(id, body);
    return id;
}
```

**Scope of example:** This is a method snippet for a collection-configured service, not a full class. `tenant` is resolved and authorized server-side beforehand. In real systems, also check order-type permissions, quotas, and idempotency keys. `UUID` generates hard-to-guess IDs yet **does not provide row-level RBAC**. `Collection.insert` refuses to overwrite existing keys; if idempotent creates are needed, build an explicit idempotency design rather than blindly switching to `upsert`.

### 6.2. UPDATE: Read → Verify Owner → CAS Replace

`CAS (Compare-And-Swap)` ensures the document has not changed since it was read. To update status in a **shared collection**:

```java
import com.couchbase.client.java.kv.ReplaceOptions;
import com.couchbase.client.core.error.DocumentNotFoundException;

// Service method using Collection orders and VerifiedTenantContext tenant.
public void changeStatus(String id, String newStatus,
                         VerifiedTenantContext tenant) {
    if (!java.util.Set.of("NEW", "PAID", "CANCELLED")
            .contains(newStatus)) {
        throw new IllegalArgumentException("Invalid status");
    }

    var fetched = orders.get(id);
    var body = fetched.contentAsObject();
    if (!tenant.tenantId().equals(body.getString("tenantId"))) {
        throw new java.util.NoSuchElementException("Order not found");
    }

    // Never take tenantId from payload; update only allowed fields.
    body.put("status", newStatus);
    orders.replace(
        id, body, ReplaceOptions.replaceOptions().cas(fetched.cas())
    );
}
```

**Why avoid `repository.save` with full client JSON?** If a DTO carries `tenantId`, `id`, and arbitrary fields, an attacker can overwrite ownership or protected attributes. Safe updates **accept only allowed business fields**, load the current state, verify the tenant, and mutate under concurrency control.

**CAS is not authorization:** CAS checks only the document version. Calling `replace` with CAS without checking `tenantId` still mutates another tenant's document if the caller supplies or triggers fetching that CAS. You need **both ownership verification and CAS**.

**Race condition:** If another writer could alter `tenantId` between read and write, CAS rejects stale replaces **assuming every mutation updates CAS**; never auto-retry blindly. Enforce `tenantId` immutability across all writers. On `CasMismatchException`, return **409 Conflict** or perform bounded retries that **re-read and re-verify tenant ownership on every attempt**.

### 6.3. DELETE: Verify First, Then Remove with CAS

```java
import com.couchbase.client.java.kv.RemoveOptions;

// Execute only from a handler that resolved VerifiedTenantContext.
public void delete(String id, VerifiedTenantContext tenant) {
    var fetched = orders.get(id);
    if (!tenant.tenantId().equals(
            fetched.contentAsObject().getString("tenantId"))) {
        throw new java.util.NoSuchElementException("Order not found");
    }
    orders.remove(id, RemoveOptions.removeOptions().cas(fetched.cas()));
}
```

**Never call `repository.deleteById(id)` directly from HTTP** in a shared collection without verifying ownership. Depending on workflow, also check order status/retention rules before deleting; if `CAS` mismatches, never fall back to an unconditional delete by `id`.

### 6.4. Constraints at the Schema and Repository Layers

On entities, omit public `tenantId` setters where possible. Marking fields creation-only helps, yet **Java immutability alone is insufficient** if SQL++ `UPDATE`, templates, or batch jobs can still rewrite JSON documents. Maintain consistent policy across **all writers**, backed by negative tests and audits on ownership changes.

If a **tenant transfer** feature exists (e.g., migrating ownership after an org merger), treat it as a **separate administrative business workflow**: dual-side authorization, approvals, transactional/migration logic, ID mapping, auditing, and rollback. Never permit it via `PATCH /orders/{id} {"tenantId":"..."}`.

### 6.5. TTL, CAS, and Soft Deletes

- **TTL:** expired documents disappear; a 404 does not prove tenant denial. For sessions/tokens, tenant and owner checks remain mandatory **before expiration**.
- **CAS:** guards optimistic concurrency; it never checks tenant, role, or end-user identity.
- **Soft delete:** queries/repositories may need `deleted = false`; that predicate **supplements**, never replaces `tenantId`. Ensure soft-deleted records from other tenants never leak through reports, exports, or unchecked admin endpoints.
- **Append-only event data:** if events carry `tenantId`, ensure every consumer, search index, and subscriber also filters by tenant rather than relying solely on the producing API.

Source: [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html), [Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html).

## 7. SQL++: Mandatory Tenant Predicates and Parameterization

For SQL++ on a shared collection, holding `Query Select` is not enough. **Every tenant business query must include a tenant predicate sourced from the verified context.**

### 7.1. Safe `SELECT` in the Java SDK

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import java.util.List;

// verifiedTenantId comes from the server-side authorization resolver.
public List<JsonObject> listOrders(
        Cluster cluster,
        String verifiedTenantId,
        String status,
        int limit) {
    if (verifiedTenantId == null || verifiedTenantId.isBlank()) {
        throw new IllegalArgumentException("Tenant must be verified");
    }
    if (!java.util.Set.of("NEW", "PAID", "CANCELLED").contains(status)) {
        throw new IllegalArgumentException("Invalid status");
    }
    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid limit");
    }

    String statement = """
        SELECT META(o).id AS documentId, o.status, o.createdAt, o.total
        FROM `training`.`commerce`.`orders` AS o
        WHERE o.tenantId = $tenantId AND o.status = $status
        ORDER BY o.createdAt DESC, META(o).id ASC
        LIMIT $limit
        """;

    return cluster.query(statement, QueryOptions.queryOptions()
        .parameters(JsonObject.create()
            .put("tenantId", verifiedTenantId)
            .put("status", status)
            .put("limit", limit))
        .readonly(true)
    ).rowsAsObject();
}
```

**Core detail:** `$tenantId` is a **parameter value**; `"tenantId"` in `JsonObject` has **no `$` prefix**. Never write:

```java
// DO NOT DO THIS:
String query = "SELECT o.* FROM `training`.`commerce`.`orders` AS o " +
    "WHERE o.tenantId = '" + requestTenantId + "'";
```

Client strings can alter syntax (SQL++ injection). Even when bound cleanly, an unverified `requestTenantId` still lets an attacker query **`tenant-b`** without authorization.

### 7.2. Query DML Must Enforce Tenant Predicates

If an application genuinely uses **SQL++ `UPDATE`** instead of KV:

```sql
-- Illustrative statement; execute only with a verified tenantId.
UPDATE `training`.`commerce`.`orders` AS o
USE KEYS $id
SET o.status = $newStatus
WHERE o.tenantId = $tenantId;
```

Here `$id`, `$newStatus`, and `$tenantId` are all **values**. The statement cannot mutate another tenant's document just because a caller knows the ID. Note the service account needs matching **Query Update** privileges; **Data Writer (KV)** does not grant SQL++ `UPDATE`. Check mutation counts and return 404/409 per API contract without revealing another tenant's record.

**Never run mutation examples on production** just to demonstrate tenant restrictions. Use test fixtures, an appropriately scoped test account, and negative assertions confirming the other tenant's data stayed untouched. KV mutations and transactions require equivalent owner checks.

### 7.3. Multi-Collection Queries and `JOIN`

Example joining `orders` with `payments`:

```sql
SELECT META(o).id AS orderId, o.status, p.amount
FROM `training`.`commerce`.`orders` AS o
JOIN `training`.`commerce`.`payments` AS p
  ON p.orderId = META(o).id
 AND p.tenantId = o.tenantId
WHERE o.tenantId = $tenantId
LIMIT $limit;
```

**Both sides must hold:** `o.tenantId = $tenantId` restricts orders to the verified context, while `p.tenantId = o.tenantId` blocks joining a payment belonging to another tenant (even with ID collisions or bad data). `WHERE o.tenantId = $tenantId` alone is **insufficient** if the join condition omits tenant and data can cross-link. Grant Query Select only on the **exact required collections** (`orders` and `payments`); never open cluster-wide Query Select just to make a JOIN work.

### 7.4. Counts, Search, Pagination, Exports, and Reporting

When APIs support search and pagination:

- `COUNT(*)` must share the exact `tenantId` and business filters as the page query; never count across other tenants and leak record volumes.
- Sort fields and `ASC/DESC` must come from a service allowlist; SQL++ placeholders **cannot swap identifiers or keywords directly**.
- `LIMIT/OFFSET` are bindable values yet must be capped; deep offsets are costly. Use a unique tie-breaker for deterministic paging.
- Exports, CSVs, async jobs, and admin reports require tenant policies **independent of HTTP requests**. A job `exportTenant(tenant)` must verify who authorized the export rather than trusting an arbitrary tenant string queued in a message.
- Cursor pagination must be bound to tenant/filter/sort with expiry/validation. Never accept an editable cursor allowing callers to hop to another tenant.

### 7.5. Tenant-First Indexes to Reduce Cost

An illustrative index for tenant + status + timestamp queries:

```sql
-- Execute only by a migration/provisioning job with index privileges.
CREATE INDEX idx_orders_tenant_status_created
ON `training`.`commerce`.`orders`
    (tenantId, status, createdAt DESC);
```

**Tenant predicates are not only for security**—they also narrow index scans when properly indexed. However, having an index on `tenantId` **does not inject a tenant predicate** into queries: the backend must still supply the filter. Verify `EXPLAIN`/plans, scan consistency, and latencies per query shape; never grant `Query Manage Index` to runtime just to run queries.

Source: [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html), [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html), [Couchbase Server — JOIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html).

## 8. Spring Data Repositories: Ensuring Every Method Enforces Tenant Boundaries

### 8.1. Entity for a Shared Collection

```java
package com.example.orders.domain;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class Order {
    @Id
    private String id;
    private String tenantId;
    private String status;
    private String createdAt;
    private Long total;

    protected Order() {}

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getCreatedAt() { return createdAt; }
    public Long getTotal() { return total; }
}
```

Omitting a public `setTenantId(...)` setter **reduces accidental bugs**, yet is not an absolute barrier if other code uses reflection, templates, the KV SDK, or SQL++ `UPDATE`. Enforce tenant policy at the **service/data-access boundary**, rather than relying solely on entity setters.

### 8.2. Derived and Inline Queries with Tenant Predicates

```java
package com.example.orders.domain;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends CouchbaseRepository<Order, String> {

    // Spring Data generates WHERE from entity properties.
    List<Order> findByTenantIdAndStatus(
        String tenantId, String status);

    // Inline query: tenantId and status are both bound parameters.
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $tenantId AND status = $status")
    List<Order> findByTenantAndStatusQuery(
        @Param("tenantId") String tenantId,
        @Param("status") String status);
}
```

**Never call the repository straight from a Controller with a user-chosen tenant ID.** Wrap it in a service:

```java
// Service method with injected OrderRepository repository.
public java.util.List<Order> listByStatus(
        VerifiedTenantContext tenant, String status) {
    if (!java.util.Set.of("NEW", "PAID", "CANCELLED").contains(status)) {
        throw new IllegalArgumentException("Invalid status");
    }
    return repository.findByTenantIdAndStatus(tenant.tenantId(), status);
}
```

**Important note:** `repository.findById(id)` and `repository.deleteById(id)` inherited from `CouchbaseRepository` **do not automatically add a tenant predicate**. On a shared collection, never expose them directly in APIs; route through an ownership-checking service (Sections 5–6), or build a narrow repository/data-access adapter exposing only tenant-safe methods. Likewise, `findAll()` and `deleteAll()` are especially dangerous when the account accesses a shared collection.

Spring Data may append entity type metadata filters such as `_class`. If documents are seeded directly via KV without matching metadata, repository queries can return empty even when raw SQL++ returns rows. **Never delete `tenantId` or type filters just to "make queries return rows"**; verify entity mapping, seed data, and the actual generated query.

### 8.3. A Base Repository Is Not a Security Policy

Extending `CouchbaseRepository<Order, String>` brings along many inherited methods. You can hide them from higher layers via a narrow repository interface or custom adapter, yet that **does not prevent** other code in the same process from calling the SDK directly with the database credential.

Define safe contracts at the service layer:

```text
getOrder(verifiedTenant, id)
listOrders(verifiedTenant, filters, safeSort)
createOrder(verifiedTenant, validatedDto)
changeOrderStatus(verifiedTenant, id, validatedStatus, expectedVersion)
deleteOrder(verifiedTenant, id)
```

Never expose public service methods like `getById(id)`, `save(userSuppliedOrder)`, or `listAll()` for tenant-scoped APIs. When org-wide admins genuinely need multi-tenant views, build a **separate use case** with explicit authorization rather than adding an HTTP-controlled `ignoreTenant=true` flag.

Source: [Spring Data Couchbase — Repository Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html), [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).

## 9. `CouchbaseTemplate`, Reactive APIs, and Context Propagation

### 9.1. `CouchbaseTemplate` Does Not Automatically Add Tenant Predicates

`CouchbaseTemplate` and its fluent operations offer multiple ways to read and write documents, yet there is **no automatic guarantee** that operations on an entity attach a `tenantId` filter from the HTTP principal. For example, calling `findByQuery(Order.class)` across all entities without a tenant filter returns multi-tenant data:

```java
// NEVER create a tenant-scoped endpoint returning all entities like this.
var allOrders = couchbaseTemplate.findByQuery(Order.class).all();
```

The framework may apply type metadata (`_class`) and mapping, yet **a type filter is not a tenant filter**. For template queries, add `tenantId` criteria from `VerifiedTenantContext` and bound results per your Spring Data version. If you are unsure what SQL++ a fluent API emits, enable **controlled query statement tracing in tests** and inspect the generated statement and **redacted** parameters—never ship a query with only `WHERE status = ...` missing tenant filtering.

For template **KV by ID**, the same rule from Section 5 applies: GET takes no tenant predicate; verify the owner on the result before responding and before any mutation.

### 9.2. Reactive Does Not Make Tenant Context Trustworthy

`ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, and the Java SDK reactive API change only the **asynchronous execution model**, not RBAC or ownership boundaries. A `Mono<Order>` carrying another tenant's document is still a leak if serialized to HTTP.

A classic hazard in reactive code is storing `tenantId` in a **`ThreadLocal`** and assuming Reactor stays on one thread. Reactor switches schedulers/threads; context can vanish or bleed across callbacks.

**Implementation guidance:**

1. Verify authentication/tenant membership in the request security layer.
2. Pass `VerifiedTenantContext` as an **explicit parameter** through service methods, or use **Reactor Context / `ReactiveSecurityContextHolder`** per supported patterns.
3. For reactive KV `get`, validate the `tenantId` field **inside the pipeline before mapping to a response**; never use `doOnNext` to log raw documents prior to checking.
4. For reactive SQL++ queries, bind `$tenantId` from the verified context; never read tenant from raw request state in a downstream operator.
5. Never call manual `subscribe()` in a controller to fire off mutations outside the request's authorization lifecycle. Return publishers properly and manage cancellation/retries.
6. When retrying on CAS/network errors, every retry must retain the **same verified tenant** and re-check ownership if state changed; never adopt the tenant of a returned resource.

**Flow to review:**

```text
HTTP principal
   -> verifyTenant(authentication, requestedTenant)
   -> Mono/Flux with explicit VerifiedTenantContext
   -> collection.get(id)
   -> validate document.tenantId == context.tenantId
   -> map allowed fields
   -> send HTTP response
```

With Kotlin coroutines or virtual threads, evaluate context propagation per framework; never swap `Reactor Context` for a mutable shared singleton.

### 9.3. Batch/Async Jobs Without an Active HTTP Principal

Scheduled jobs typically have no HTTP `Authentication`. Never default "no principal → tenant = all." Instead:

- A tenant-scoped job must carry a **job authorization record** verified at creation and at execution time (in case access was revoked).
- The job payload carries `tenantId` as a **reference**, not proof of authority; workers verify it against service identity, purpose, and tenant status in the registry.
- Cross-tenant reconciliation/reporting must use a **separate privileged use case**, dedicated roles, and audited approvals—never reuse an `orders-api` endpoint with an `ignoreTenant=true` flag.
- Export files, object storage paths, cache keys, notifications, and search results must also carry tenant namespaces; isolation bugs do not stop at Couchbase.

## 10. Transactions, CAS, and Multi-Collection Access

### 10.1. Transactions Do Not Understand "Same Tenant"

A transaction can read `orders`, write `payments`, and update `inventory`. Couchbase SDK transactions guarantee atomicity under technical prerequisites, **yet never verify** that all documents touched belong to the caller's tenant.

**Transaction invariant:** verify ownership before every document mutation, and include tenant predicates in every multi-row query. If a transaction executes SQL++ and switches to **query mode**, subsequent KV operations may be checked against **Query roles** instead of Data roles; verify permissions on all collections and the actual transaction metadata collection.

```mermaid
flowchart TD
    START["Verified tenant-a request"]
    TX["Begin transaction"]
    ORDER["Read order: tenantId == tenant-a?"]
    PAY["Read payment: tenantId == tenant-a?"]
    INV["Check resource/stock per policy"]
    WRITE["Mutate inside transaction"]
    ABORT["Abort / deny / not found"]
    START --> TX --> ORDER
    ORDER -->|"No"| ABORT
    ORDER -->|"Yes"| PAY
    PAY -->|"No"| ABORT
    PAY -->|"Yes"| INV
    INV -->|"No"| ABORT
    INV -->|"Yes"| WRITE
```

**Checking tenant only on the first order is insufficient** when a payment ID or invoice ID comes from the client; linked records must also belong to the same tenant or satisfy explicit business rules.

### 10.2. Metadata/ATR Collection and Least Privilege

Couchbase transactions maintain metadata such as **Active Transaction Records (ATR)**, potentially in a custom-configured collection. If production restricts roles by collection, the transactional account needs permissions on the **actual metadata collection** in addition to data collections. Never conclude from a transaction failure that you must grant `admin` or `data_writer[training]` across all tenants.

When each tenant has its own collection, a shared transaction metadata collection introduces a **supporting resource** whose permission scope differs from tenant data. Review RBAC, logging, retention, and policies for the metadata collection instead of letting dynamic tenant routing pick ATR locations arbitrarily.

### 10.3. Cross-Tenant Transfers Are Sensitive Operations

Occasionally an order must move from tenant A to tenant B. **Never** support this by letting `changeStatus(...)` or `updateOrder(...)` accept a new `tenantId`. A legitimate transfer requires:

- Authorization from both source/target sides or special admin authority per product policy.
- Snapshot/migration checks for referential consistency, ID collisions, outbox/events, indexes, and related caches/search indexes.
- Verified transaction/migration and rollback strategies—never delete the source before the target is confirmed.
- Audits recording approver, reason, before/after resources, and outcome.

With per-tenant collections/buckets, moving a document across collections may require **creating the target document and then deleting the source** with state checks. Never assume KV can atomically "rename a key" across collections as an ownership transfer.

### 10.4. TTL, Versioning, Deletes, and Consistency

- **TTL:** expiration removes sessions/documents over time; a missing ID does not prove tenant denial. For sessions/tokens, tenant and owner checks still apply **before expiration**.
- **CAS:** guards against document races; it does not verify ownership or replace tenant membership.
- **SQL++ index lag:** after KV mutations, queries may lag. If a test querying newly seeded tenant data returns empty, check `REQUEST_PLUS`/mutation consistency and metadata instead of deleting the tenant predicate.
- **Soft deletes:** enforce both `tenantId` **and** `deleted = false` on all reads; mutations and undeletes must also verify tenant.
- **Backup/restore:** restoring snapshots can resurrect offboarded tenants; restore workflows must honor retention and isolation policies across the whole dataset.

Source: [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html), [Couchbase Server — Transaction Concepts](https://docs.couchbase.com/server/current/learn/data/transactions.html).

## 11. RBAC: Defense When Code Picks the Wrong Collection

Couchbase RBAC grants roles **by bucket, scope, or collection** depending on Server edition/Capella plan. This limits the impact of a collection-routing bug, yet **cannot replace** application-level ownership checks in a shared collection.

### 11.1. Illustrative Role Matrix

| Identity | Allowed Resource | Appropriate Roles in Enterprise | Must Be Denied |
| --- | --- | --- | --- |
| `orders-api` (shared collection) | `training.commerce.orders` | `data_reader`/`data_writer` for KV, `query_select` if SQL++ used | `sessions`, index DDL, user/cluster management |
| `tenant-a-orders-api` (dedicated resource) | `training.commerce.orders_a` | Data/Query roles **on `orders_a` only** | `orders_b` |
| `tenant-b-orders-api` (dedicated resource) | `training.commerce.orders_b` | Data/Query roles **on `orders_b` only** | `orders_a` |
| `tenant-provisioner` | Approved resources/schemas | Appropriate scope/collection/index management | Credentials never mounted in runtime |
| `cross-tenant-report` | Policy-approved collections | Separate reporting identity, accountability, and audit | Never exposed as default API |

**Runtime accounts** should never hold `Administrator` just because SQL++ queries use the Index Service. Query Select differs from Query Manage Index; indexes are pre-created by the provisioner. On **Community Edition**, collection-scoped roles are unavailable; never claim collection-level least privilege was verified on CE when the user actually holds bucket-wide `bucket_full_access`. On Capella, verify Basic/Advanced Cluster Access Credentials against your plan.

### 11.2. Groups Can Unintentionally Widen Scope

Suppose `tenant-a-orders-api` holds direct roles only on `orders_a` yet belongs to group `commerce-readers` with `data_reader[training:commerce]`. Its **effective** permissions allow reading `orders_b` through the broader group grant, breaking DB isolation.

When auditing:

1. Inspect the user's **direct roles**.
2. Inspect **groups, external groups, and role origins**.
3. Check wildcards / All Buckets / All Scopes / All Collections.
4. Run **positive** tests on allowed resources and **negative** tests on other resources using **the exact runtime credential**.
5. Re-verify after onboarding new collections or modifying groups.

### 11.3. Two Types of Negative Tests That Must Not Be Confused

**Shared collection:** `orders-api` holds Data Reader on `orders`, so calling `collection.get("order::b-1001")` directly **will succeed** under Couchbase RBAC. Negative tests must run through the **service/controller with `VerifiedTenantContext` for `tenant-a`**, expecting **404/deny** from the ownership check. Do not call `SDK GET success` an "RBAC failure" when the schema is intentionally shared.

**Per-tenant collection + per-tenant credential:** when `tenant-a-orders-api` holds roles solely on `orders_a`, SDK access to `orders_b` must be **rejected by Server authorization**. If it succeeds, inspect the active account, inherited roles, bucket-wide grants, or whether tests ran as Administrator. **Never** treat `DocumentNotFound`/`CollectionNotFound`/timeouts as proof of RBAC denial.

### 11.4. TLS, Networking, and Secrets Do Not Replace Authorization

TLS, IP allowlists, private endpoints, and secret managers protect transport and credentials. They **do not determine** which documents an end user may view. Never distribute a shared Couchbase credential to mobile/web clients; end users talk only to the authenticated API, which enforces tenant authorization before touching the database.

Source: [Couchbase Server — Authorization](https://docs.couchbase.com/server/current/learn/security/authorization.html), [Couchbase Server — Roles](https://docs.couchbase.com/server/current/learn/security/roles.html), [Couchbase Capella — Cluster Access](https://docs.couchbase.com/cloud/clusters/cluster-rbac.html).

## 12. Cross-Tenant Testing with Two Independent Fixtures

A test with only tenant A and a few "authorized" documents cannot detect BOLA. You need **at least two tenants**, predictable/lookup keys, and clarity on **which layer must DENY**. Run all mutating tests on an **isolated test cluster/bucket**.

### 12.1. Provisioning Fixtures for a Shared Collection

In test bucket `it_tenants`, scope `commerce`, collection `orders`, the provisioner creates:

| Document Key | `tenantId` | `status` | `total` |
| --- | --- | --- | ---: |
| `order::a-1001` | `tenant-a` | `NEW` | 120000 |
| `order::a-1002` | `tenant-a` | `PAID` | 90000 |
| `order::b-1001` | `tenant-b` | `NEW` | 88000 |
| `order::b-1002` | `tenant-b` | `PAID` | 150000 |

Example JSON for `order::b-1001`:

```json
{
  "tenantId": "tenant-b",
  "status": "NEW",
  "total": 88000,
  "createdAt": "2026-10-01T10:00:00Z"
}
```

The **document key** lives in Couchbase metadata, not necessarily as an `id` field in the JSON body. Seed all fixtures via a test provisioning identity; never give the API `Administrator` just to seed "faster". If tests use Spring Data repository queries, ensure matching `_class` metadata; raw SDK SQL++ `USE KEYS` can inspect data without depending on secondary indexes.

### 12.2. Safe Integration Test Profile

```yaml
# src/test/resources/application-tenant-it.yml
spring:
  config:
    activate:
      on-profile: tenant-it
  couchbase:
    connection-string: ${CB_IT_CONNECTION_STRING}
    username: ${CB_IT_USERNAME}
    password: ${CB_IT_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_IT_BUCKET_NAME}
```

`CB_IT_*` must come from a test secret store, **never production credentials**. Outside the Spring profile, CI needs network policies preventing integration jobs from reaching production. Use `CB_IT_BUCKET_NAME=it_tenants`; if the bucket differs, tests must **FAIL** before mutating anything.

### 12.3. JUnit: Proving the Service Never Returns Another Tenant's Document

Assuming the Spring Boot test context has `OrdersCollectionProvider` and `TenantOrderReader` from Sections 4–5, construct `VerifiedTenantContext` **inside the trusted test fixture**:

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.example.orders.security.VerifiedTenantContext;
import com.example.orders.service.TenantOrderReader;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import java.util.NoSuchElementException;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@ActiveProfiles("tenant-it")
class TenantIsolationIT {

    @Autowired TenantOrderReader reader;
    @Autowired Cluster cluster;

    @Value("${spring.data.couchbase.bucket-name}")
    String bucketName;

    private final VerifiedTenantContext tenantA =
        new VerifiedTenantContext("tenant-a", "alice-test");

    @Test
    void ownerCanReadOwnOrder() {
        assertEquals("it_tenants", bucketName);
        var order = reader.getOne("order::a-1001", tenantA);
        assertEquals("NEW", order.status());
    }

    @Test
    void anotherTenantsOrderIsNotVisibleThroughService() {
        assertEquals("it_tenants", bucketName);
        assertThrows(NoSuchElementException.class,
            () -> reader.getOne("order::b-1001", tenantA));
    }

    @Test
    void boundQueryReturnsOnlyAuthorizedTenant() {
        assertEquals("it_tenants", bucketName);
        var rows = cluster.query(
            "SELECT META(o).id AS id " +
            "FROM `it_tenants`.`commerce`.`orders` AS o " +
            "USE KEYS $keys WHERE o.tenantId = $tenantId",
            QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                    .put("keys", JsonArray.from(
                        "order::a-1001", "order::b-1001"))
                    .put("tenantId", tenantA.tenantId()))
                .readonly(true)
        ).rowsAsObject();

        assertEquals(1, rows.size());
        assertEquals("order::a-1001", rows.get(0).getString("id"));
    }
}
```

**Why this passes:** the first test checks positive reads; the second checks the **application-level ownership guard** (not Server RBAC); the third confirms SQL++ binds the tenant predicate even when the key list mixes tenants A and B. `USE KEYS` avoids secondary index dependencies in read-only tests.

**Limitation:** This test **does not test `VerifiedTenantResolver`** because it constructs the context directly; add **HTTP/security integration tests** proving JWT/session/membership verification works end-to-end. Also, the test account can hold Data Reader across the shared collection, so raw SDK `get("order::b-1001")` succeeding does not mean API authorization failed.

### 12.4. Complete End-to-End Matrix

| ID | Identity / Condition | Operation | Expected |
| --- | --- | --- | --- |
| A1 | Alice belongs to `tenant-a` | GET `order::a-1001` | **ALLOW**, approved fields only. |
| A2 | Alice belongs to `tenant-a` | GET `order::b-1001` | **DENY/404** at service, never reveal `tenant-b`. |
| A3 | Alice belongs to `tenant-a` | SELECT status NEW | Only `tenant-a` rows; count/paging share filter. |
| A4 | Alice sends `X-Tenant-Id: tenant-b` | GET/SELECT | **DENY** when resolver finds no membership. |
| A5 | Alice sends JSON `tenantId = tenant-b` on create | CREATE | Server **ignores/rejects field**; doc belongs to `tenant-a`. |
| A6 | Alice edits `tenantId` on document A | PATCH | **DENY**; owner field unchanged. |
| A7 | Alice passes ID B to update/delete | KV mutation | **DENY/404**, doc B untouched. |
| A8 | Concurrent update on order A with stale CAS | Replace/remove | **409 conflict** or retry re-verifying owner. |
| A9 | Alice passes `collection=sessions` in URL | Any API | **Reject** or ignore per contract; never route raw. |
| A10 | Unknown/suspended tenant in registry | GET/POST | **Fail closed**, never fall back to `_default`. |
| B1 | Bob belongs to `tenant-b` | GET `order::b-1001` | **ALLOW** to prove fixture exists. |
| B2 | Bob belongs to `tenant-b` | GET `order::a-1001` | **DENY/404**. |
| R1 | Credential holds only `orders_a` | KV get on `orders_b` | **DB authorization denied**, not missing key. |
| E1 | Export job assigned tenant A | Export data | Only tenant A; never dumps full collection if context missing. |

**When a negative test returns `DocumentNotFound`:** verify first via the provisioning identity that the fixture document actually exists. A missing or TTL-expired document proves nothing about tenant denial. When the API returns 404 due to ownership mismatch, verify the same ID **is readable by Bob** to confirm the denial is meaningful.

### 12.5. Never Get "Green Tests" Using Administrator

Maintain an evidence log recording test environment, cluster/bucket alias, principal, Couchbase username, expected owner, HTTP/DB status, and timestamp—never passwords or full PII JSON. In shared-collection tests, sharing one DB account across tenants is expected by design; **HTTP security principals must still differ** and pass through the resolver.

With per-tenant credentials, re-run direct SDK access tests using the **narrowly scoped user** and compare denied/allowed collections. Never smoke-test as `Administrator` and claim per-tenant isolation is verified.

## 13. Onboarding, Offboarding, and Tenant Structure Changes

### 13.1. New Tenant Provisioning Flow

```mermaid
flowchart TD
    R["Tenant enrollment approved"]
    REG["Provision registry entry in PENDING state"]
    DB["Create resources/indexes if model requires"]
    RBAC["Grant RBAC/secrets via provisioning identity"]
    TEST["Positive and cross-tenant negative tests"]
    ACTIVE["Activate registry mapping"]
    FAIL["Fail closed / rollback / audit"]
    R --> REG --> DB --> RBAC --> TEST
    TEST -->|"PASS"| ACTIVE
    TEST -->|"FAIL"| FAIL
```

With a shared collection, no new collection is created, yet you must still confirm the tenant is activated, memberships are valid, seed IDs do not collide, cache namespaces are distinct, and retention policies apply. With per-tenant collections, a provisioning job creates collections, indexes, and roles; **the runtime API account holds no `scope_admin`/`query_manage_index` privileges**.

**Activation gate:** Mark a tenant ACTIVE only after registry, resources, indexes, RBAC, and tests all pass. If provisioning fails, reject requests for the new tenant cleanly—never route temporarily to the shared `orders` collection or `_default` just to "keep things running".

### 13.2. Offboarding and Revoking Access

When a tenant leaves the system:

1. Transition the registry entry to **SUSPENDED/DELETING** and block new requests/jobs per policy.
2. Revoke user memberships and service-to-service entitlements, handling cached entries and active tokens within revocation SLAs.
3. Pause exports/jobs, message consumers, and scheduled tasks carrying that tenant; never let stale jobs keep writing after offboarding.
4. Per legal/retention policies, archive, delete, or transfer data; verify backups, analytics, search indexes, object storage, and caches.
5. For per-tenant resources, use the **provisioning identity** to revoke roles/credentials and drop collections/buckets once approved; never let the API runtime drop resources itself.
6. Audit final state and outcomes, preserving recovery controls where data must be retained.

**Eventual consistency note:** Caches, search indexes, analytics, and secondary indexes can lag behind KV. Offboarding must cover secondary stores to avoid serving locked tenants' data; for immediate revocation, enforce checks at the API before hitting caches or queries.

### 13.3. ID Naming, Cache Keys, and External Integrations

If generating keys like `order::<uuid>`, never infer tenant from client-supplied prefixes. If using structured keys like `tenant::<tenantId>::order::<id>`, the `tenantId` inside the key must come from the **verified context**; still check ownership on reads because key formats can be forged or legacy data inconsistent.

Likewise, namespace cache keys by tenant and resource (`tenantId:orderId`), keeping in mind **namespacing only partitions**—still verify user authorization before serving cache hits. For message/event payloads, verify `tenantId` against producer identity or job authorization records rather than trusting a JSON field at face value.

### 13.4. Registry Changes and Rollback

Every tenant → resource mapping change requires a **versioned change record**. When migrating `tenant-a` from `orders_a` to `orders_a_v2`:

- Never activate the new mapping before data, indexes, and RBAC are verified.
- Avoid pod A running the old registry version and pod B running the new version mutating two places without a migration mode.
- After rollout, verify reads/writes and audits on the new resource before retiring the old mapping.
- When rolling back, coordinate schema, secrets, permissions, and any data written during transition rather than flipping a single string.

## 14. Logging, Monitoring, and Responding to Cross-Tenant Incidents

### 14.1. Log Decisions, Not Sensitive Data

A safe log event records:

```text
event=tenant_authorization_denied
route=/orders/{id}
principal_ref=<pseudonymous-reference>
requested_tenant_ref=<approved-pseudonymous-reference>
resource_type=order
decision=deny
request_id=<correlation-id>
reason_code=TENANT_OWNERSHIP_MISMATCH
```

**Never log** document bodies, account numbers, session tokens, raw JWTs, Couchbase passwords, another tenant's owner name, or unnecessary PII. If record IDs are needed for investigation, use hashed IDs or strictly access-controlled audit logs per policy; never echo owner details into HTTP responses.

### 14.2. Metrics to Monitor

- Cross-tenant authorization denials by route/version; spikes may indicate code regressions, crawlers, or ID probing.
- Rate of queries lacking a tenant predicate via **redacted** query-template checks/telemetry, including batch/export paths.
- Connections targeting collections absent from the resource registry, or unexpected role/query scope expansions.
- Unusual 404/403 spikes after registry migrations, role edits, or releases.
- Slow queries due to missing `tenantId`/sort indexes, oversized offsets, or multi-collection fanout.
- Unexpected `tenantId`/owner edits, role changes, collection/index DDL, or membership changes.

**Do not assume every denial is an attack.** It can stem from stale IDs after tenant merges, stale caches, or routing bugs. Investigate using correlation IDs and access-controlled audits without hoarding raw PII.

### 14.3. When Cross-Tenant Exposure Is Detected

1. **Containment:** disable affected routes/jobs or flip feature flags to a safe state; never turn off authorization globally to "reduce errors".
2. **Scope impact:** identify release versions, affected principals/tenants, collections/IDs, timeframe, and operations (read, update, delete, export).
3. **Audit database credentials:** if the app held overly broad privileges, tighten roles/networks where operationally safe and rotate secrets if exposure is suspected.
4. **Verify data integrity:** detect modified `tenantId` fields, unauthorized updates/deletes, cached/exported copies, and downstream consumers.
5. **Fix root cause:** resolver/membership, collection routing, missing predicates, repository methods, or job authorization; add two-tenant regression tests.
6. **Recovery and notification:** follow organizational incident-response and privacy obligations, preserving evidence cleanly without pasting sensitive data into tickets.

**Tenant isolation is system-wide:** fixing `WHERE tenantId = ...` in Couchbase is insufficient if caches, message consumers, search, or exports still cross boundaries.

## 15. Troubleshooting Table for Tenant Isolation Issues

| Symptom | Primary Suspect | Verification and Fix |
| --- | --- | --- |
| Alice reads `order::b-1001` | `findById`/KV GET skips `tenantId` check before serializing | Add ownership guard, uniform 404 response, BOLA tests. |
| Alice blocked on SQL++ yet succeeds via KV | SQL++ has tenant predicate, KV has no WHERE | Enforce tenant policy on **every data access path**, not just repository queries. |
| JSON update alters `tenantId` | DTO/entity lets client set owner | Remove owner field from DTO, stamp from verified context, check before CAS replace. |
| Delete on ID B succeeds | Controller calls `deleteById` directly | Read/verify owner before mutation, CAS remove, regression test. |
| `collection=sessions` accesses sessions | Dynamic routing accepts raw resource | Use fixed resource or verified-tenant registry/enum. |
| Unknown tenant writes to `_default` | Unsafe fallback on registry miss | Fail closed and alert; remove fallback resource. |
| `orders_a` has narrow role yet reads `orders_b` | Group/bucket-wide grants or running as Admin | Check direct/group/origins, active credential, DB negative tests. |
| Query has `WHERE tenantId` yet leaks another tenant | Tenant came unverified from HTTP without membership check | Resolve tenant from authenticated principal and auth service. |
| SQL++ JOIN returns another tenant's payment | JOIN matches only `orderId` without tenant on both sides | Add `p.tenantId = o.tenantId` alongside query tenant filter. |
| Page shows 20 tenant rows yet total count spans cluster | Count query omits tenant filter | Apply identical tenant predicate across SELECT/COUNT/Slice/exports. |
| `repository.findByTenantIdAndStatus` returns 0 while raw SELECT works | `_class` metadata or wrong property/scope name | Inspect generated query, mapping, fixtures, and indexes. |
| Query right after KV insert misses record | Index consistency/lag, not necessarily tenant bug | Use scan consistency where needed; verify data and indexes. |
| Transaction fails after SQL++ | Query mode/RBAC/ATR metadata or missing tenant check | Audit every collection/op, Query roles, and metadata permissions. |
| App A/B hit mismatched resources after rollout | Registry cache/version skew | Canary, atomic activation/migration plan, version checks. |
| 403 from Couchbase after role revocation | DB identity lacks role | Inspect user/group and target keyspace; never elevate to Admin. |
| 404 from API while direct SDK GET succeeds | Expected in shared collection with app-level denial | Separate DB-level roles from app-level tenant guards. |
| Negative test marked PASS on timeout | Never reached DB / missing fixture / network issue | Assert exact error type; never treat arbitrary exceptions as auth denial. |
| Export job has no HTTP principal and dumps all tenants | Missing job authorization context | Enforce dedicated job principal/entitlements; never default to "all". |
| Cache returns another tenant's data despite valid Couchbase query | Cache key lacks tenant namespace or pre-cache auth check | Partition cache keys and verify permission before returning cache hits. |

### 15.1. Six-Step Investigation Process

1. **Principal:** who made the request, was the token/session verified, did membership change?
2. **Tenant context:** where did the active tenant come from, was entitlement checked for the requested tenant?
3. **Route:** are SDK/repository/template pointing to the exact tenant bucket/scope/collection?
4. **Operation:** KV by key, SQL++ SELECT/DML, transaction, or reactive; where is ownership/predicate enforced?
5. **Rights/data:** what direct/group roles does the DB user hold; what `tenantId` is in the real document; does the fixture exist?
6. **Evidence:** two-tenant positive/negative tests, redacted HTTP/DB results, role/index/registry versions; fix the exact broken layer.

**Never "fix" by:** deleting the tenant predicate to return rows, enabling Administrator in runtime, trusting unverified tenant headers, accepting raw collection names from query parameters, or catching all exceptions into 404.

## 16. Scenario Exercises and Solutions

### Exercise 1 — Shared Collection, Guessed KV ID

Alice belongs to `tenant-a`. `orders-api` holds Data Reader on `training.commerce.orders`. Alice calls `GET /orders/order::b-1001` and gets document B's body. What is the root cause?

**Suggested answer:** BOLA vulnerability: `collection.get(id)`/`repository.findById(id)` read by key without verifying `document.tenantId == verifiedTenantId` before responding. Shared-collection RBAC intentionally lets the DB account read the whole collection; add a service ownership guard, uniform 404 matching missing IDs, and negative tests.

### Exercise 2 — SQL++ Bound Tenant Yet Still Leaked Data

`cluster.query` uses `WHERE o.tenantId = $tenantId`, taking `$tenantId` from `X-Tenant-Id`. A user changes the header to another tenant and sees data. Did parameter binding fail?

**Suggested answer:** Binding worked syntactically, yet **`tenantId` authorization failed**. The server must verify the principal's membership/entitlement for that tenant or derive tenant from verified identity. Binding a value never proves the caller is authorized for that value.

### Exercise 3 — Per-Tenant Collection Still Allows Cross-Access

Tenant A has `orders_a`, tenant B has `orders_b`. The app reads `?collection=orders_b` from the client and calls `cluster.bucket("training").scope("commerce").collection(collectionFromRequest)`, returning B's data.

**Suggested answer:** Resource names came from untrusted input. Splitting collections helps little if one credential accesses multiple collections and the Controller accepts arbitrary choices. Use a registry mapping **verified tenant → approved collection**, fail closed, and consider per-tenant credentials for DB-level isolation.

### Exercise 4 — Header Matches Format Regex

A developer adds a regex requiring `X-Tenant-Id` to match `tenant-[a-z]+` and trusts the header afterward. Is this secure?

**Suggested answer:** No. A regex checks **format only**, not whether the caller belongs to that tenant. Always verify tenant membership/roles from trusted sources; tokens require signature/issuer/audience/expiry verification per your security architecture.

### Exercise 5 — Changing `tenantId` via `save`

Alice sends PATCH JSON with `id=order::a-1001`, `tenantId=tenant-b`, `status=PAID`. The controller binds the entire JSON to the entity and calls `repository.save`. What is the risk?

**Suggested answer:** Clients can reassign ownership or overwrite restricted fields. Use a DTO excluding `tenantId`, load the current document, verify owner and business state, update only allowed fields, and use CAS/optimistic locking. Legitimate tenant transfers belong in an approved workflow.

### Exercise 6 — Is CAS Enough to Prevent BOLA?

A developer calls `replace(id, newJson, cas)` using CAS fetched from a preceding `get(id)` without checking tenant. They claim CAS prevents wrong-tenant edits. Is that true?

**Suggested answer:** False. CAS prevents concurrent version overwrites, not unauthorized ownership access. Because the shared DB credential can read document B, code can fetch B's CAS and replace it. Verify ownership before replacing and on every retry; keep `tenantId` immutable.

### Exercise 7 — JOIN Query Missing Tenant on Second Table

A query filters orders with `o.tenantId = $tenantId` and JOINs payments on `p.orderId = META(o).id`. When data has a mismatched payment link, the response exposes payment B. How do you fix it?

**Suggested answer:** Enforce tenant conditions on **both sides**, e.g. `p.tenantId = o.tenantId`, verify keys/mappings, and add cross-tenant payment fixtures in tests. Separate roles/collections if needed. A tenant filter on the primary table does not guarantee every joined row shares that tenant.

### Exercise 8 — `findAll` in a Reporting Job

HTTP endpoints safely call `findByTenantIdAndStatus`, yet a scheduled CSV export calls `repository.findAll()` and emails the file to tenant A. Why is this dangerous?

**Suggested answer:** Scheduled jobs do not inherit HTTP tenant context, and `findAll()` applies no tenant filter. Jobs need an explicit purpose, authenticated/authorized job context, and verified tenant ID; exports must filter strictly to the authorized tenant and namespace storage/files accordingly.

### Exercise 9 — Requests Still Run After Offboarding

Tenant B is locked in the registry, yet one pod holds a stale mapping cache and a background worker keeps processing B's messages. How should you address this?

**Suggested answer:** Offboarding must reject requests/jobs **at the policy boundary**, invalidate/sync registry caches, revoke memberships/tokens as required, stop workers, and clean up caches/replicas. Never just drop a collection while consumers are still writing to it.

### Exercise 10 — Distinguishing DB Denial from App Denial

In a shared collection, direct SDK `get(order::b-1001)` with the app credential returns the document, while Alice's API call returns 404. Is the system secure?

**Suggested answer:** This **can be valid** under a shared-collection design where the DB user holds collection-wide read privileges. Confirm the endpoint/service denies properly, never logs the other tenant's body, and apply the same checks across writes, exports, reports, and the auth resolver. If policy forbids the DB credential from reading other tenants at all, move to per-tenant resources/credentials; app guards alone will not satisfy that requirement.

### Exercise 11 — Count Query Forgets Tenant

Tenant A's list of 10 orders is accurate, yet the endpoint returns `totalElements=200000` because the count query counts the entire collection. Is this a data leak?

**Suggested answer:** It can leak metadata about other tenants' order volumes. Count queries must apply the **exact same tenant and filter predicates** as the page query. With Spring Data `Page`, inspect the generated count query and side paths; consider `Slice` when total counts are unnecessary.

### Exercise 12 — False PASS Because Fixture Does Not Exist

A test expects Alice's `GET /orders/order::b-1001` to return 404, yet document B was never seeded or expired via TTL. Does a passing test prove isolation?

**Suggested answer:** Not yet. A 404 could simply mean a missing document. Seed B with the provisioning account, verify Bob can read B, and then confirm Alice gets 404; distinguish application denial from network, DB authorization, and missing-key errors.

## 17. Tenant Isolation GO/NO-GO Checklist

### Identity and Membership

- [ ] End-user authentication verifies signatures/sessions, issuer/audience/expiry, and related policies.
- [ ] Tenant context is built **server-side** after verifying membership/entitlements; raw `tenantId` from headers/query/body is never trusted directly.
- [ ] Multi-tenant users can pick only tenants in their active allowed list; revoked memberships take effect within SLA.
- [ ] Every request/job carries an immutable tenant context passed explicitly or via verified context propagation.
- [ ] Missing principals, unknown tenants, suspended tenants, and missing mappings all **fail closed**.

### Collection Routing and Couchbase Permissions

- [ ] Explicitly chose shared collection, per-tenant collection/scope, or bucket per threat model and scale.
- [ ] Bucket/scope/collection come from **config or a trusted registry**, never raw HTTP request strings.
- [ ] No fallback to `_default`, a default tenant, or a cross-tenant collection on registry miss.
- [ ] For per-tenant resources, registry onboarding/migration/rollback have owners, versions, and audit logs.
- [ ] Runtime account holds minimal Data/Query roles per edition/plan; never uses `Administrator` or provisioning credentials.
- [ ] Inspected direct roles, group-inherited roles, and wildcards across bucket/scope/collection.
- [ ] Where database-level isolation is required, tested directly with **per-tenant credentials** to confirm other collections fail authorization.

### Data, Queries, and Mutations

- [ ] All tenant-scoped documents stamp `tenantId` server-side; clients cannot alter ownership.
- [ ] KV `get`/`findById` verify ownership **before returning data**.
- [ ] KV `replace`/`remove`/`save`/`deleteById` cannot mutate another tenant's ID; CAS/retries preserve ownership checks.
- [ ] SQL++ SELECT/UPDATE/DELETE, derived queries, `@Query`, templates, and reactive pipelines enforce tenant predicates/ownership.
- [ ] JOINs/subqueries/CTEs check tenant across **every joined table/collection**, not just the primary one.
- [ ] COUNT, pagination, sorting, search, exports, and background jobs enforce identical tenant-scoping rules.
- [ ] Inputs bind via SQL++ parameters; collection names and sort expressions come from allowlists, never raw requests.
- [ ] Indexes are provisioned for tenant/filters, with query plans and scan consistency verified separately; indexes are never treated as authorization.
- [ ] Multi-document/collection transactions verify tenant per resource, plus ATR/metadata permissions and Query mode for SQL++.

### Testing, Observability, and Operations

- [ ] Test fixtures include **at least two tenants**, with positive/negative tests separating app-level denial from DB-level denial.
- [ ] HTTP tests with tenant A tokens/memberships cannot read/write/delete ID B; Bob can read fixture B to prove the key exists.
- [ ] Unknown/suspended tenants and bad collection routing have negative tests with zero fallback.
- [ ] Tests cover CAS mismatch/retry, creates ignoring forged owners, and deletes enforcing ownership guards.
- [ ] Tests cover COUNT, exports, batch jobs, and caches to prevent metadata or non-HTTP data leaks.
- [ ] Logs/traces are redacted—never recording other tenants' docs, PII, or credentials—with alerts on cross-tenant anomalies.
- [ ] Runbooks cover onboarding/offboarding, registry migrations, backup/restore, and search/cache consumers.
- [ ] CI/test accounts and networks cannot reach production or delete production buckets/collections for negative tests.

**GO:** Every request holds a verified tenant, KV/SQL++ and auxiliary paths enforce ownership, collection routing pulls solely from a trusted registry, two-tenant negative tests pass, and RBAC matches the intended isolation tier. **NO-GO:** Any endpoint accepts client-supplied resources/tenants without membership checks, `findById`/`deleteById` allows cross-tenant access, or registry misses fall back to default collections.

## 18. Official and Security References

1. [OWASP API1:2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — enforcing ownership on object identifiers.
2. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default, check permissions on every request.
3. [OWASP — Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html) — cross-layer tenant isolation.
4. [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) — authentication, JWT, and API protection.
5. [Couchbase Server — Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html) — bucket/scope/collection hierarchy.
6. [Couchbase Server — Roles](https://docs.couchbase.com/server/current/learn/security/roles.html) — RBAC by operation type and resource.
7. [Couchbase Server — Authorization](https://docs.couchbase.com/server/current/learn/security/authorization.html) — authorization model.
8. [Couchbase Java SDK — Working with Collections](https://docs.couchbase.com/java-sdk/current/howtos/working-with-collections.html) — collection routing.
9. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html) — GET/insert/replace/remove.
10. [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html) — CAS and conflict handling.
11. [Couchbase Java SDK — SQL++ Querying](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html) — parameters/QueryOptions.
12. [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html) — indexes for tenant predicates.
13. [Couchbase Server — JOIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html) — join predicates across collections.
14. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html) — derived queries, `@Query`, and inherited methods.
15. [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html) — mapping entities to scopes/collections.
16. [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html) — direct/fluent data operations.
17. [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html) — ATR/metadata and transaction semantics.
18. [Couchbase Capella — Cluster Access](https://docs.couchbase.com/cloud/clusters/cluster-rbac.html) — Capella credentials/roles.
19. [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — enforcing authorization at service boundaries.
20. [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html) — reactive security context and method rules.

## Summary

**Verifying tenants and preventing wrong-collection access** demands more than a `WHERE tenantId = ...` clause. Tenant identity must come from **server-side authentication and authorization**; target collections must come from **trusted configuration/registries**; and every key lookup, query, mutation, transaction, and asynchronous job must enforce the same ownership policy.

In a **shared collection**, Couchbase Data/Query roles typically grant the backend account access across the **entire collection**, leaving the application responsible for verifying each document and never leaking data beforehand. In **per-tenant resources**, RBAC provides an extra boundary, provided resolvers, secrets, and roles never bridge across tenants. CAS guards concurrent versions, SQL++ binding guards syntax, and TLS guards transport—**none of them replaces tenant authorization**.

An implementation only succeeds when backed by clear proof: Alice reads/writes tenant A, Bob reads/writes tenant B, neither can cross over via KV/SQL++/templates/reactive/exports, and even a registry misconfiguration fails closed rather than defaulting to another collection.
