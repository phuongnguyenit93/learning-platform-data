# Authorization and Tenant Isolation at Service Boundaries

## 1. The Problem: A Valid Login Can Still Read the Wrong Data

A sales platform exposes APIs to multiple stores (*tenants*). A user from store A calls:

```http
GET /api/orders/order-482?tenantId=store-B
Authorization: Bearer <access-token-of-user-in-store-A>
```

The user is validly authenticated, yet that **does not mean** they are permitted to view `store-B`'s order. If the Controller forwards `tenantId` and `orderId` straight to `repository.findById`, or if the Service checks only "is authenticated," the application suffers from **Broken Object Level Authorization (BOLA/IDOR)**.

Subtler variants include:

- `GET /api/orders` returns 20 orders belonging to store A, yet `totalElements` counts **cluster-wide**, leaking store B's order volume.
- Dynamic filters build `tenantId = A AND status = PAID OR status = SHIPPED`; the `OR` branch leaks store B's orders.
- `DELETE /api/orders/{id}` calls `deleteById` on a guessable ID without reading and checking the owner.
- A queue event carries an unverified `tenantId`, tricking a background worker into writing to another tenant's collection or cache.
- A user belonging to two tenants can **actively switch working tenants**, yet the client must never grant itself access to a third tenant.
- A document belongs to the right tenant but to **another customer or branch** the actor is not authorized to view.

This lesson belongs to the **Application Design** chapter in **SPRING_DATA_COUCHBASE**: building the Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection layout, indexes, TTL, CAS, transactions, and reactive APIs. Here we focus on placing **authentication, authorization, tenant selection, and data scoping** at the right boundaries while protecting **every read and write path**.

**Learning objectives:**

1. Distinguish identity authentication, business permission checks, and tenant data partitioning.
2. Design the flow from a trusted principal to `AuthorizedTenantScope` and application services.
3. Prevent IDOR across `findById`, `deleteById`, `@Query`, `CouchbaseTemplate`, raw SQL++, counts, pagination, and JOINs.
4. Compare Couchbase multi-tenancy models, RBAC scopes, and safe keyspace selection.
5. Integrate CAS, transactions, TTL, soft deletes, and outbox without omitting authorization predicates.
6. Propagate security and tenant context cleanly in reactive pipelines and background jobs.
7. Test cross-tenant access, resource ownership, cache leakage, query injection, and concurrent requests.

> **Scope:** Examples use Java 17+, modern Spring Security, Spring Data Couchbase, and Java SDK 3.x with compatible versions. Illustrative classes in separate packages belong in separate Java files. This lesson focuses on **application design**; JWT validation, identity providers, and concrete authorization policies must be configured and tested for your deployment.

## 2. Four Protective Layers That Must Not Collapse Into One

| Layer | Question to answer | Example checks | What cannot replace it |
| --- | --- | --- | --- |
| **Authentication** | Who is the caller really? | JWT signature, issuer, audience, expiry, principal | A `tenantId` in request body |
| **Tenant authorization** | May the actor operate in the selected tenant? | Active membership/roles, granted service identity | A `tenant_id` field on documents |
| **Resource authorization** | Which **specific orders** in the tenant may the actor read/edit? | Ownership, team, branch, policy/state | Bucket/scope access privileges |
| **Storage authorization** | What is the backend credential allowed to do in Couchbase? | RBAC read/write/query privileges on required keyspaces | HTTP `@PreAuthorize` |

An app with tight Couchbase RBAC that connects via **one service account able to read all documents** must still enforce tenant and owner checks in the application. Conversely, a Service with sound policies backed by an overly broad database credential magnifies blast radius if injection or credential leaks happen.

```mermaid
flowchart TB
    CLIENT["Client: token + requested tenant/resource"]
    GATE["Gateway/Spring Security: authenticate"]
    SELECT["Tenant selector + membership authorization"]
    SERVICE["Application Service: action + resource policy"]
    PORT["Authorized application port"]
    DATA["Couchbase adapter: scoped key/query + CAS"]
    RBAC["Couchbase RBAC: least privileges"]
    DB["Bucket / Scope / Collection / Documents"]
    CLIENT --> GATE --> SELECT --> SERVICE --> PORT --> DATA --> DB
    RBAC -. "Storage guardrail" .-> DATA
```

### 2.1. Authenticated Information Differs From Client-*Requested* Information

Suppose an API lets users switch active stores via a header:

```http
X-Tenant-ID: store-02
```

That header is only the **requested tenant**, never proof of permission. The server must:

1. Authenticate the token/session and extract the actor from a trusted source.
2. Verify the actor holds active membership/authorization for `store-02`.
3. Verify the specific action, such as `ORDER_READ`, `ORDER_DELETE`, or `CUSTOMER_EXPORT`.
4. For document-level actions, further check **owner, branch, customer, and state**.
5. Construct a verified internal scope and pass it to Services and repository adapters.

If tokens carry `tenants` or `roles` claims, trust those claims **only after** verifying cryptographic signature, issuer, audience, expiry, and claim contracts. Depending on immediate revocation needs, claims in tokens can go stale; use policy lookups or short-TTL caches with invalidations alongside token lifetimes.

### 2.2. Roles Do Not Automatically Grant Access to Every Resource

A user with `role=MANAGER` in store A is not necessarily allowed to inspect VIP customers managed by another department. You may need:

```text
allow(actor, READ_ORDER, order) =
    actor.isActive
    AND memberOf(actor, order.tenantId)
    AND hasActionRole(actor, READ_ORDER, order.tenantId)
    AND (actor.isTenantAdmin
         OR order.customerId IN actor.allowedCustomerIds
         OR order.branchId IN actor.allowedBranchIds)
```

This combines **RBAC** (roles/actions) and **ABAC** (actor/resource attributes). Policies must **deny by default**, and every entitlement attribute must come from a trusted authority. Never trust `allowedCustomerIds` passed in a query string merely because it parses as `List<String>`.

## 3. Where Are Tenants Isolated in Couchbase?

No single tenant layout is optimal for all applications. Common options:

| Model | Data layout | Strengths | Responsibilities / limits |
| --- | --- | --- | --- |
| **Shared collection, tenant field** | All `orders` in `shop.sales.orders` with `tenant_id` | Simple, convenient for analytics and scaling many small tenants | Must filter by tenant on **every** query/KV path; indexes carry tenant prefix |
| **Collection per tenant** | `tenantA.orders`, `tenantB.orders` in a configured scope | Supports per-collection RBAC and storage isolation | Collection counts, DDL/connections, routing, migrations, cluster limits |
| **Scope/bucket per tenant** | Dedicated keyspace per tenant | Stronger isolation, quotas, and operability per tenant | Admin overhead, keyspace/index counts, credential/cluster topology |
| **Cluster per tenant / group** | Separate clusters | Stronger isolation at operational boundaries | Cost, deployment, backups, routing, multi-region overhead |

In a **shared collection**, Couchbase RBAC on `shop.sales.orders` does not restrict a credential to `tenant_id = store-01`. Applications still need predicates and key validation. In multi-collection models, querying the wrong collection can still leak data if selectors are client-controlled without authorization.

### 3.1. Scope and Collection Do Not Equal Tenant

```java
@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    // ...
}
```

These two annotations specify **keyspace mapping** only; they do not inject `tenantId` filters into `findAll` or `findById`. When tenants share the `orders` collection, you still need tenant predicates and ID validation.

### 3.2. Never Let Clients Choose Keyspace Identifiers in SQL++

```java
// DO NOT DO THIS:
String collection = request.getParameter("collection");
String sql = "SELECT * FROM `shop`.`sales`.`"
        + collection + "` WHERE ...";
```

SQL++ named parameters bind **values**, not keyspace identifiers. Select tenant-specific keyspaces through a **server-managed mapping/registry** after membership and authorization succeed, accepting only allowlisted deployed identifiers:

```text
requestedTenant: "store-02" (untrusted selection)
       ↓ authorizeMembership(actor, requestedTenant)
authorizedTenant: "store-02"
       ↓ TenantKeyspaceRegistry (server-controlled)
bucket/scope/collection + CouchbaseClientFactory/template
       ↓ prepared query, bound values
```

Never build bucket or collection names by concatenating client strings into queries; also handle tenant moves/migrations, scope renames, and suspended tenants.

### 3.3. Tenant-Prefixed IDs Reduce Key Collisions, Not Authorization Risks

Example namespaced document ID:

```text
order::store-01::ORD-1024
```

Including the tenant in the ID aids routing, auditing, and preventing key collisions across tenants in a shared collection. Yet prefixes **are not proof of authorization**: clients can guess or submit `order::store-02::ORD-1024`. After KV gets, verify the body's tenant and resource permissions.

If tenant IDs or business IDs can contain delimiters, use canonical/length-prefixed encoding or digests and check key byte limits. Never concatenate raw IDs arbitrarily in ways that create ambiguity or leak personal data in document keys.

## 4. Identity Model and Authorized Scope

Design flow:

```text
Trusted principal ──> tenant selection request
          │                   │
          └──> TenantMembershipPolicy.check(...)
                              │
                     AuthorizedTenantScope
                              │
                 Application Service (action)
                              │
                       Data access port
```

### 4.1. Types to Keep Separate

```java
package com.example.shop.security;

import java.util.Set;

/** Principal already verified by the authentication framework. */
public record AuthenticatedActor(
        String subjectId,
        Set<String> globalAuthorities
) {
    public AuthenticatedActor {
        if (subjectId == null || subjectId.isBlank()) {
            throw new IllegalArgumentException("Blank subjectId");
        }
        globalAuthorities = Set.copyOf(globalAuthorities);
    }
}

/** Result of tenant membership/role checks, not an HTTP DTO. */
public record AuthorizedTenantScope(
        String tenantId,
        String actorId,
        Set<String> permittedActions,
        Set<String> permittedBranches
) {
    public AuthorizedTenantScope {
        if (tenantId == null || tenantId.isBlank()
                || actorId == null || actorId.isBlank()) {
            throw new IllegalArgumentException("Invalid scope");
        }
        permittedActions = Set.copyOf(permittedActions);
        permittedBranches = Set.copyOf(permittedBranches);
    }
}
```

Place **both public records in separate Java files**. These are application data types, not security barriers by themselves: code inside the same application could invoke `new AuthorizedTenantScope(...)` if left open. **Trust comes from Services accepting scopes only via the authorization gateway with no bypass paths**; restrict constructor/package visibility, use an opaque capability factory, or re-verify policies at enforcement points depending on your threat model.

`globalAuthorities` never grant blanket permissions across every tenant. `permittedActions` and `permittedBranches` must come from **policy evaluation**, never copied from user request bodies.

### 4.2. Tenant Policy Port

```java
package com.example.shop.security;

public interface TenantMembershipPolicy {
    AuthorizedTenantScope authorize(
            AuthenticatedActor actor,
            String requestedTenantId,
            String action);
}
```

Implementations query an authoritative membership/role store or permission service with explicit cache/TTL policies. They must:

- Reject nonexistent or suspended tenants, or actors lacking active membership.
- Reject actions outside the actor's permissions in that tenant.
- Verify the actor is currently active, not merely relying on stale roles inside a token.
- Return branch/customer constraints required to filter data prior to pagination.
- Audit significant denials without logging tokens or PII.

If an actor administers **multiple tenants**, each request still requires an **explicit tenant scope** or a dedicated cross-tenant reporting authorization. Never turn `role=SUPER_ADMIN` into `WHERE 1=1` inside normal user queries.

## 5. Selecting Tenant at the HTTP Boundary: Request vs. Permission

Example using Spring MVC and a Resource Server validating JWTs via Spring Security:

```java
package com.example.shop.orders.api;

import com.example.shop.security.AuthenticatedActor;
import com.example.shop.security.JwtActorMapper;
import com.example.shop.orders.application.OrderSearchService;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final JwtActorMapper actors;
    private final OrderSearchService service;

    public OrderController(
            JwtActorMapper actors, OrderSearchService service) {
        this.actors = actors;
        this.service = service;
    }

    @GetMapping
    public OrderSearchResponse list(
            Authentication authentication,
            @RequestHeader("X-Tenant-ID") String requestedTenant,
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {

        AuthenticatedActor actor = actors.from(authentication);
        return service.list(
                actor, requestedTenant, status, page, size);
    }
}
```

`OrderSearchResponse` is a project-defined API DTO, **not a Couchbase entity**. `JwtActorMapper` is an application component converting an `Authentication` already verified by Spring Security. Safe mapper example:

```java
package com.example.shop.security;

import java.util.stream.Collectors;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component
public class JwtActorMapper {
    public AuthenticatedActor from(Authentication authentication) {
        if (!(authentication instanceof JwtAuthenticationToken jwt)
                || !authentication.isAuthenticated()) {
            throw new IllegalArgumentException(
                    "No authenticated JWT principal");
        }
        var authorities = jwt.getAuthorities().stream()
                .map(a -> a.getAuthority())
                .collect(Collectors.toUnmodifiableSet());
        return new AuthenticatedActor(
                jwt.getToken().getSubject(), authorities);
    }
}
```

**Critical prerequisite:** `Authentication` is trustworthy only if the filter chain enforces **JWT resource server verification** (signature/JWKS, issuer, audience, expiry, accepted algorithms, and revocation policy where required). Mapper code does not perform cryptographic validation itself. Configuring JWT issuer/audience is mandatory security configuration—never hardcode secrets or rely on unverified Base64 token decoding.

### 5.1. Endpoint Security Alone Does Not Protect Resources

```java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public OrderSearchResponse list(...) { ... }
```

Method security helps gate **coarse capabilities**, yet cannot answer:

- Does `orders.read` apply to `store-01` or is it only a generic OAuth scope?
- May the user see **all** orders or only branch A's orders?
- Was the user's membership revoked after the JWT was issued?
- Could an `orderId` belonging to tenant B still be fetched?

You still need **tenant/action policies and resource-level policies** in application services, not just HTTP annotations.

### 5.2. Endpoint Design Choices

| Surface | Tenant meaning | Must verify |
| --- | --- | --- |
| `/tenants/{tenantId}/orders` | Tenant requested via path | Membership/action; path grants zero authority |
| `X-Tenant-ID` | Selected working tenant in UI | Membership/action |
| Tenant in token claim | Identity/tenant attested by issuer at token mint time | Signature/issuer/audience, claim freshness, action |
| Subdomain `store-01.example` | Host routing / tenant selection | Host header / proxy trust, membership |
| mTLS / service identity | Service-to-service tenant context | Delegation authority, source attestation, concrete scope |

**Never pick a tenant arbitrarily from one field when clients send multiple copies.** If path, header, and body all carry tenant fields, designate **one authoritative selection source**, validate redundant fields, and reject mismatches rather than picking one arbitrarily.

## 6. Application Services Are the Checkpoint for Permissions and Scopes

From the Controller, pass the actor and **requested tenant** to the Service. The Service invokes the membership policy to obtain a scope:

```java
package com.example.shop.orders.application;

import com.example.shop.security.AuthenticatedActor;
import com.example.shop.security.AuthorizedTenantScope;
import com.example.shop.security.TenantMembershipPolicy;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

@Service
public class OrderSearchService {
    private final TenantMembershipPolicy membership;
    private final OrderReadPort orderReads;

    public OrderSearchService(
            TenantMembershipPolicy membership, OrderReadPort orderReads) {
        this.membership = membership;
        this.orderReads = orderReads;
    }

    public OrderSearchResponse list(
            AuthenticatedActor actor,
            String requestedTenant,
            String requestedStatus,
            int page,
            int size) {

        AuthorizedTenantScope scope = membership.authorize(
                actor, requestedTenant, "ORDER_READ");

        if (page < 0 || size < 1 || size > 100
                || (long) page * size > 10_000L) {
            throw new IllegalArgumentException("Invalid pagination");
        }

        String status = validateStatus(requestedStatus);
        var matches = orderReads.listVisible(
                scope, status, PageRequest.of(page, size));

        // Map application read model -> API DTO; never return OrderDocument.
        return OrderSearchResponse.from(matches);
    }

    private static String validateStatus(String requested) {
        if (requested == null) return null;
        return switch (requested) {
            case "NEW", "PAID", "SHIPPED", "CANCELLED" -> requested;
            default -> throw new IllegalArgumentException("Invalid status");
        };
    }
}
```

`OrderReadPort` is an application port; `OrderSearchResponse.from(...)` is an illustrative mapper. `membership.authorize` must verify **actor, tenant, and action** and construct branch/customer constraints from an authorized source. Never trust `scope` solely because its type is `AuthorizedTenantScope` if untrusted code can instantiate it directly.

### 6.1. Port Contracts Must Have No "Skip Tenant Filter" Flag

```java
package com.example.shop.orders.application;

import com.example.shop.security.AuthorizedTenantScope;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderReadPort {
    Page<OrderSummary> listVisible(
            AuthorizedTenantScope scope,
            String normalizedStatus,
            Pageable pageable);

    OrderSummary getVisibleById(
            AuthorizedTenantScope scope,
            String publicOrderId);
}

public record OrderSummary(
        String id,
        String tenantId,
        String customerId,
        String branchId,
        String status,
        long totalMinor) {}
```

The interface and record belong in **two separate Java files**. Never add a boolean `skipTenantFilter` parameter as an "admin shortcut." For legitimate cross-tenant reporting, create a **separate port and action** (`CrossTenantOrderReportPort`) with dedicated service identities, authorization, and audit logging.

### 6.2. Branch Constraints Can Be an Empty Set

Rule here:

```text
scope.permittedActions contains ORDER_READ_ALL_BRANCHES
    -> allowed to view all branches in the tenant

otherwise:
    -> allowed to view only order.branchId in permittedBranches
       (an empty set means ZERO documents visible)
```

**Never turn an empty branch set into "omit the branch filter"**: that is a severe privilege-escalation bug. Likewise, `customerIds=[]` from policy means the user can see zero customers, not "all customers."

### 6.3. Return 403 or 404 for Out-of-Scope Resources?

When fetching a specific ID, many systems intentionally return **404 Not Found** both when a resource does not exist and when **the caller lacks permission to know it exists**, reducing enumeration risk. Some admin endpoints choose `403` with detailed auditing.

Ensure:

- Never leak tenant IDs, customer emails, or other owners in error bodies.
- Error timing and technical details do not facilitate resource probing.
- Never return data and check permissions only after serialization.
- Log denials internally for investigation without dumping raw JWTs or PII.

The API contract chooses the status code, yet **never** changes the requirement to authorize before returning data.

## 7. Entity Mapping and Safe Tenant-Scoped Identifiers

An Order in shared collection `shop.sales.orders`:

```java
package com.example.shop.orders.persistence;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.*;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_id")
    private String customerId;

    @Field("branch_id")
    private String branchId;

    @Field("status")
    private String status;

    @Field("total_minor")
    private Long totalMinor;

    @Field("lifecycle_state")
    private String lifecycleState;

    @Field("created_at_ms")
    private Long createdAtMillis;

    @Version
    private Long version;

    public OrderDocument() {}
    // Mapping constructors/getters/setters needed in real files.
}
```

**`@Scope` and `@Collection` only pick the keyspace; `@Version` only maps CAS.** Neither annotation injects `tenant_id` or `branch_id` into queries, DELETEs, or UPDATEs. Application filters remain mandatory per policy.

### 7.1. Document Keys Can Combine Tenant and Public ID

Example:

```text
publicOrderId = ORD-482
trustedTenant = store-01

document key = order::store-01::ORD-482
```

Accept only format-validated public IDs combined with the **trusted tenant**:

```java
public final class OrderKeys {
    private OrderKeys() {}

    public static String documentId(
            String trustedTenant, String publicOrderId) {
        if (trustedTenant == null
                || !trustedTenant.matches("[A-Za-z0-9_-]{1,64}")
                || publicOrderId == null
                || !publicOrderId.matches("[A-Za-z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid ID format");
        }
        return "order::" + trustedTenant + "::" + publicOrderId;
    }
}
```

This example assumes tenant IDs allow only ASCII characters without `::`. For UUID or Unicode tenant IDs, define explicit encoding/canonicalization. Never treat a valid key prefix as "automatically safe": **after reading the document, verify `doc.tenantId` and owner/branch permissions**, since legacy data, migration bugs, or legacy writers could cause key/body mismatches.

### 7.2. KV Reads Are a Frequent Source of IDOR

```java
// UNSAFE:
return repository.findById(requestedId).orElseThrow();
```

The repository does not know the current actor. A key-and-content-guarded adapter:

```java
public OrderSummary getVisibleById(
        AuthorizedTenantScope scope, String publicOrderId) {

    if (!scope.permittedActions().contains("ORDER_READ")) {
        throw new AccessDeniedException("Missing read permission");
    }

    String key = OrderKeys.documentId(
            scope.tenantId(), publicOrderId);
    OrderDocument doc = repository.findById(key)
            .orElseThrow(OrderNotFoundException::new);

    if (!scope.tenantId().equals(doc.getTenantId())
            || !"ACTIVE".equals(doc.getLifecycleState())) {
        throw new OrderNotFoundException();
    }
    boolean allBranches = scope.permittedActions()
            .contains("ORDER_READ_ALL_BRANCHES");
    if (!allBranches
            && (doc.getBranchId() == null
                || !scope.permittedBranches()
                       .contains(doc.getBranchId()))) {
        throw new OrderNotFoundException();
    }

    return new OrderSummary(
            publicOrderId, doc.getTenantId(),
            doc.getCustomerId(), doc.getBranchId(),
            doc.getStatus(), doc.getTotalMinor());
}
```

This method lives in a persistence adapter injecting `OrderRepository`; `OrderNotFoundException` is project-defined, and `AccessDeniedException` uses Spring Security's type. **Assuming** `scope` was minted by a trusted `TenantMembershipPolicy`, the adapter still double-checks `ORDER_READ` for defense in depth. If per-customer/order ownership restrictions apply, enforce them **before returning the summary**, not only branch checks.

In real code, `getBranchId`, `getLifecycleState`, etc. must be declared on the entity. Never return `OrderDocument` directly so `@Version`, schema metadata, and internal fields stay hidden.

## 8. List Queries: Every Branch Must Carry Tenant and Permission Predicates

In a shared `shop.sales.orders` collection, a query **filtering only status** is unsafe:

```sql
SELECT *
FROM `shop`.`sales`.`orders` AS o
WHERE o.status = $status;
```

Queries need at least tenant, visibility lifecycle, and branch/customer restrictions:

```sql
SELECT META(o).id AS documentId,
       o.customer_id, o.branch_id, o.status, o.total_minor
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.lifecycle_state = "ACTIVE"
  AND ($allBranches = TRUE OR o.branch_id IN $branches)
  AND ($status IS NULL OR o.status = $status)
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT $size OFFSET $offset;
```

`$allBranches`, `$branches`, and `$tenantId` must be **derived from server-side authorization results**, never HTTP query params or bodies. `$status` can come from clients **after allowlist validation**. If `scope` lacks `ORDER_READ_ALL_BRANCHES` and the branch list is empty, return **zero rows** rather than omitting the predicate.

### 8.1. `OR` Grouping Rules Are Critical

Wrong example:

```sql
WHERE o.tenant_id = $tenantId
  AND o.status = "PAID"
   OR o.status = "SHIPPED"
```

Due to operator precedence, this evaluates like:

```sql
WHERE (o.tenant_id = $tenantId AND o.status = "PAID")
   OR (o.status = "SHIPPED")
```

The second branch lacks tenant filtering. Correct:

```sql
WHERE o.tenant_id = $tenantId
  AND (o.status = "PAID" OR o.status = "SHIPPED")
```

With branch permissions, the full predicate must preserve the shape:

```text
tenantConstraint
  AND resourceVisibilityConstraint
  AND (optionalFilterA OR optionalFilterB)
```

Never write `(tenant AND branch AND A) OR B` when `B` is merely a status filter.

### 8.2. Java SDK SQL++: Bind Values Only; Never Take Permission Booleans from Clients

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import java.util.ArrayList;
import java.util.List;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public Page<OrderSummary> listVisible(
        AuthorizedTenantScope scope,
        String normalizedStatus,
        Pageable pageable) {

    if (!scope.permittedActions().contains("ORDER_READ")) {
        throw new AccessDeniedException("Missing read permission");
    }
    boolean allBranches = scope.permittedActions()
            .contains("ORDER_READ_ALL_BRANCHES");
    if (!allBranches && scope.permittedBranches().isEmpty()) {
        return new PageImpl<>(List.of(), pageable, 0);
    }
    if (pageable.isUnpaged()
            || pageable.getPageSize() > 100
            || pageable.getOffset() > 10_000L) {
        throw new IllegalArgumentException("Page too large");
    }

    JsonArray branches = JsonArray.create();
    scope.permittedBranches().stream().sorted()
            .forEach(branches::add);

    JsonObject params = JsonObject.create()
            .put("tenantId", scope.tenantId())
            .put("allBranches", allBranches)
            .put("branches", branches)
            .put("status", normalizedStatus)
            .put("size", pageable.getPageSize())
            .put("offset", pageable.getOffset());

    String fromWhere = """
        FROM `shop`.`sales`.`orders` AS o
        WHERE o.tenant_id = $tenantId
          AND o.lifecycle_state = "ACTIVE"
          AND ($allBranches = TRUE OR o.branch_id IN $branches)
          AND ($status IS NULL OR o.status = $status)
        """;

    String rowsSql = """
        SELECT META(o).id AS documentId,
               o.customer_id AS customerId,
               o.branch_id AS branchId,
               o.status AS status,
               o.total_minor AS totalMinor
        """ + fromWhere + """
        ORDER BY o.created_at_ms DESC, META(o).id DESC
        LIMIT $size OFFSET $offset
        """;

    String countSql = "SELECT RAW COUNT(1) "
            + fromWhere;

    var rows = cluster.query(
            rowsSql,
            queryOptions().parameters(params).readonly(true))
            .rowsAsObject();

    long total = cluster.query(
            countSql,
            queryOptions().parameters(params).readonly(true))
            .rowsAs(Long.class).get(0);

    List<OrderSummary> mapped = new ArrayList<>();
    String prefix = "order::" + scope.tenantId() + "::";
    for (JsonObject row : rows) {
        String docId = row.getString("documentId");
        if (!docId.startsWith(prefix)) {
            throw new IllegalStateException(
                    "Unexpected key namespace in data");
        }
        mapped.add(new OrderSummary(
                docId.substring(prefix.length()),
                scope.tenantId(),
                row.getString("customerId"),
                row.getString("branchId"),
                row.getString("status"),
                row.getLong("totalMinor")));
    }

    return new PageImpl<>(mapped, pageable, total);
}
```

This illustrative method belongs in an adapter injecting `Cluster` and implementing `OrderReadPort`; `AccessDeniedException` can be `org.springframework.security.access.AccessDeniedException`. It executes two independent **query calls** without a shared snapshot guarantee. Production needs status validation (Service in section 6), active tenant/branch checks, handling of legacy missing fields, query timeouts/scan consistency, and metrics.

In environments **requiring newly revoked permissions or soft deletes to hide records immediately**, consider `scanConsistency(QueryScanConsistency.REQUEST_PLUS)` on relevant SQL++ queries, trading off latency. Never mistake it for authorization: index consistency **does not verify actor permissions**.

Per-customer rules beyond branches must also go into `fromWhere`, **never** filtering `mapped` after `LIMIT/OFFSET`. For example, `customer_id IN $authorizedCustomerIds` supplied by policy. Avoid passing tens of thousands of IDs into SQL++ if permissions are complex; design a scalable read model, ACL index, or entitlement service instead.

### 8.3. Counts and Pagination Are Part of the Security Boundary

If the list query filters tenant A, while count runs across all tenants:

```sql
-- Wrong: leaks metadata and produces wrong page totals.
SELECT RAW COUNT(1)
FROM `shop`.`sales`.`orders` AS o
WHERE o.status = "PAID";
```

even though response items omit B's orders, `totalElements` leaks activity levels of other tenants. Both page and count queries must apply **identical tenant, state, branch, customer, and filter predicates**. `EXISTS`, `COUNT`, aggregations, facets/search suggestions, and exports are all data-observation channels—not just entity `SELECT`s.

If totals are unnecessary, return `Slice` with `size + 1` instead of counting. Even then, apply permission filters **before** pagination with deterministic sorting to avoid page duplicates. Never accept unbounded `size`/offset from clients; cap them and consider keyset pagination for deep pages.

### 8.4. Indexes Improve Performance, Not Row-Level Security

```sql
CREATE INDEX ix_orders_tenant_branch_time
ON `shop`.`sales`.`orders`(
    tenant_id,
    branch_id,
    created_at_ms DESC
);
```

This index fits tenant + branch queries, whereas a manager query unfiltered by branch may need a different index:

```sql
CREATE INDEX ix_orders_tenant_state_time
ON `shop`.`sales`.`orders`(
    tenant_id,
    lifecycle_state,
    created_at_ms DESC
);
```

Do not mechanically create indexes for every combination. Run `EXPLAIN` against **actual SQL++** (including any Spring Data type discriminator), check index scans/sorts/fetches, tenant and branch cardinality, and measure p95/p99 latency. **Never treat a tenant-prefixed index as a permission policy**: a query omitting `WHERE tenant_id = ...` can still scan cross-tenant data if the DB credential allows it.

## 9. Spring Data Repositories, `@Query`, Template, and Fragments

Spring Data abstractions reduce boilerplate SQL++, yet **do not automatically make repositories tenant-aware**.

### 9.1. Derived Queries: Tenant Must Be Part of the Signature

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import java.util.List;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndLifecycleState(
            String trustedTenantId, String lifecycleState);
}
```

This derived method includes tenant and lifecycle, yet remains **insufficient** if the actor can view only specific branches/customers. Never expose derived methods directly to Controllers; Services/adapters enforce full entitlement predicates and map safely to DTOs.

### 9.2. Repository `@Query` Needs Accurate JSON Names and Type Filters

Spring Data Couchbase pattern example:

```java
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import java.util.List;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenant_id = $1 AND lifecycle_state = 'ACTIVE' " +
           "AND status = $2")
    List<OrderDocument> findActiveByTenantAndStatus(
            String trustedTenantId, String status);
}
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` are Spring Data Couchbase SpEL placeholders for entity selection and type filtering; **verify exact behavior against your dependency version and `@Field` mappings**. `tenant_id` in the SQL++ string is the **stored JSON field**, not the Java property `tenantId`. Values `$1` and `$2` use parameter binding rather than string concatenation.

This method still assumes permission to view **all branches**. If an actor is branch-restricted, never call it and filter the returned `List` afterward; write a dedicated method/query filtering branches prior to pagination.

### 9.3. `CouchbaseTemplate` and `QueryCriteria`

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query query = Query.query(
        QueryCriteria.where("tenantId")
                .is(authorizedScope.tenantId()));
query.addCriteria(
        QueryCriteria.where("lifecycleState")
                .is("ACTIVE"));
query.addCriteria(
        QueryCriteria.where("branchId")
                .in(authorizedScope.permittedBranches()
                        .toArray(String[]::new)));

var result = template.findByQuery(OrderDocument.class)
        .matching(query)
        .all();
```

This example applies only when the actor **lacks** `ORDER_READ_ALL_BRANCHES`, has a non-empty branch set, and has passed `ORDER_READ` authorization. If the branch set is empty, return empty results **before querying** rather than accidentally dropping `in(...)`. When combining `OR` criteria, inspect how your version's `QueryCriteria` groups parentheses so `tenant AND branch AND (A OR B)` holds without leaking outside policy.

**Verify query paths with `@Field` aliases**: Criteria often uses Java property names mapped by converters, whereas raw SQL++ strings use JSON keys. Avoid mixing property names, nested paths, and API field names without inspecting generated SQL++.

### 9.4. Repository Fragments Encapsulate Dynamic Queries

When filters vary by UI controls, define:

```java
public interface ScopedOrderSearchFragment {
    org.springframework.data.domain.Page<OrderDocument> search(
            AuthorizedTenantScope scope,
            OrderSearchFilter filter,
            org.springframework.data.domain.Pageable pageable);
}
```

```text
OrderRepository
  extends CouchbaseRepository<OrderDocument, String>,
          ScopedOrderSearchFragment

ScopedOrderSearchFragmentImpl
  implements ScopedOrderSearchFragment
  injects CouchbaseTemplate
  builds NEW Query per invocation
```

In the implementation, construct separate queries for page and count sharing **identical** tenant/action/branch/filter predicates, never store mutable `Query` instances in singletons, never accept `QueryCriteria` from Controllers, and never accept raw `whereSql` from callers. In architectures isolating domain from storage, wrap the fragment inside an `OrderReadPort` adapter so Services never see `OrderDocument`.

## 10. Write Paths: Authorize Before Mutating and Guard Races with CAS

A serious mistake is thinking writes need only a key:

```java
// UNSAFE: no tenant or resource ownership check.
repository.deleteById(documentId);
```

In a shared collection, `deleteById`, `save`, `upsert`, `replace`, `remove`, and `mutateIn` all require **authorization prior to mutation**. Beyond tenant, enforce domain state, branch/customer permissions, and version preconditions.

### 10.1. An Authorized Address-Change Command

```java
public record ChangeShippingAddressCommand(
        String requestedTenantId,
        String publicOrderId,
        String newAddress,
        String idempotencyKey
) {}
```

Never trust `requestedTenantId` as already authorized. Service flow:

```text
AuthenticatedActor
  ↓ authorize(actor, requestedTenant, ORDER_EDIT)
AuthorizedTenantScope
  ↓ OrderStore.getByTenantAndPublicId
OrderDocument + @Version/CAS
  ↓ assertMayEditOrder(actor, document, scope)
Domain.validateStateTransition/changeAddress
  ↓ save/replace WITH CAS
Updated document / outbox intent
```

Adapter example using Spring Data:

```java
import org.springframework.dao.OptimisticLockingFailureException;

public void updateShippingAddress(
        AuthorizedTenantScope scope,
        String publicOrderId,
        String newAddress) {

    if (!scope.permittedActions().contains("ORDER_EDIT")) {
        throw new AccessDeniedException("Missing edit permission");
    }

    String key = OrderKeys.documentId(
            scope.tenantId(), publicOrderId);
    OrderDocument doc = repository.findById(key)
            .orElseThrow(OrderNotFoundException::new);

    if (!scope.tenantId().equals(doc.getTenantId())
            || doc.getBranchId() == null
            || !scope.permittedBranches()
                     .contains(doc.getBranchId())) {
        throw new OrderNotFoundException();
    }
    if (!"NEW".equals(doc.getStatus())
            || !"ACTIVE".equals(doc.getLifecycleState())) {
        throw new IllegalStateException("Order cannot be edited");
    }

    doc.setShippingAddress(newAddress);
    try {
        repository.save(doc); // @Version -> CAS if mapping matches.
    } catch (OptimisticLockingFailureException conflict) {
        // Re-read, re-check permissions/state, then decide between
        // bounded retry or returning conflict to the caller.
        throw conflict;
    }
}
```

This illustrates one method inside a persistence adapter; section 7's entity needs `shippingAddress` getters/setters when implemented. It intentionally **fails closed** when the branch is outside scope. If managers can edit across all branches, require an explicit **ORDER_EDIT_ALL_BRANCHES** permission rather than reusing `ORDER_READ_ALL_BRANCHES` (read permission never implies write permission).

**Key point:** even when `doc.tenantId` matches `scope.tenantId`, the caller may still lack permission to modify that specific order—e.g., already shipped, belonging to an out-of-scope customer, or read-only role. **Action and resource checks** cannot be replaced by comparing tenants alone.

### 10.2. CAS Prevents Lost Updates, Not Unauthorized Access

`@Version` maps Couchbase CAS to detect whether a document changed since it was read. It **does not** verify whether the current actor holds edit rights. After a CAS conflict:

1. Re-read the entity using a trusted key.
2. Re-verify the actor's tenant and resource permissions **against the new state**.
3. Check business status, command ID, and `If-Match` if required by the API.
4. Perform bounded retries only if the transformation remains valid.

Never resolve conflicts by dropping CAS and calling `upsert`: that can overwrite a soft delete, change owners, or resurrect a locked order.

### 10.3. Soft Delete, TTL, and Permission States

On soft delete, the Service verifies `ORDER_DELETE`, state transitions, tenant, and resource ownership, then updates `lifecycle_state="DELETED"` with CAS. Standard GET paths filter out `DELETED`, while audit/admin endpoints have separate permissions.

TTL **never performs permission checks** on document expiration. For records requiring archival, legal holds, or refunds prior to purging, build explicit workflows rather than using `@Document(expiry=...)` as an authorized `DELETE` command. When mutations keep or modify TTLs, record audits and avoid shortening retention below tenant policy.

### 10.4. Idempotency Keys Do Not Replace Authorization

Create/cancel commands can carry `Idempotency-Key` for safe retries. Someone guessing another user's key **must never** read receipts/results or drive workflows. Scope receipt keys by:

```text
tenant + actor/resource scope + operation + idempotencyKey
```

On duplicate keys, verify actor permissions, payload fingerprint, and owner before replaying. Never write `catch (DocumentExistsException) { return previousResult; }` without authorization checks. Deduplication and authorization are two independent layers.

## 11. JOINs, Nested Arrays, Aggregations, and Projections Need the Same Scope

Multi-collection queries can still leak data even when the primary collection filters by tenant.

### 11.1. JOINs Must Constrain Tenants on All Sides

Suppose Order carries a `customer_id` unique only **per tenant**, and Customer also carries `tenant_id`. An unsafe JOIN:

```sql
-- INSUFFICIENT if customer_id can collide across tenants.
SELECT o.status, c.email
FROM `shop`.`sales`.`orders` AS o
JOIN `shop`.`sales`.`customers` AS c
  ON c.customer_id = o.customer_id
WHERE o.tenant_id = $tenantId;
```

Safer JOIN predicate:

```sql
SELECT o.status, c.email
FROM `shop`.`sales`.`orders` AS o
JOIN `shop`.`sales`.`customers` AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
WHERE o.tenant_id = $tenantId
  AND o.lifecycle_state = "ACTIVE"
  AND ($allBranches = TRUE OR o.branch_id IN $branches);
```

**What is still missing?** If `email` is personal data requiring `CUSTOMER_PII_READ`, matching tenant alone does not authorize returning `c.email`. Apply field-level projections/policies so queries fetch only authorized fields rather than loading entire Customer documents and inconsistently stripping fields in mappers.

When using `JOIN ... ON KEYS` by document ID, remember IDs do not grant authorization: still verify `c.tenant_id = o.tenant_id` or proven key/owner invariants and validation.

### 11.2. `ANY` / Nested Documents Must Bind Conditions to the Same Element

Finding orders containing a line item SKU:

```sql
WHERE o.tenant_id = $tenantId
  AND o.lifecycle_state = "ACTIVE"
  AND ($allBranches = TRUE OR o.branch_id IN $branches)
  AND ANY line IN o.line_items
      SATISFIES line.sku = $sku
             AND line.quantity >= $minQuantity
      END;
```

Using one `ANY` for SKU and a separate `ANY` for quantity can match across **two different line items**. That is a logic bug independent of tenant, and when mixed with `OR`, it can also bypass tenant filters. Bind values, validate SKU/quantity, and test with multi-item documents.

### 11.3. Aggregations Are Not Harmless

```sql
SELECT o.status, COUNT(1) AS count
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND ($allBranches = TRUE OR o.branch_id IN $branches)
  AND o.lifecycle_state = "ACTIVE"
GROUP BY o.status;
```

A report counting orders across all tenants and returning only totals still leaks sales volume and activity of other tenants. **Aggregations, counts, sums, distinct values, autocomplete/facets, exports, and search indexes** all fall under permission policies—not just entity listings.

### 11.4. Keep Admin Queries Strictly Separate

```text
OrderReadPort.listVisibleForTenant(...)
    ↳ enforces tenant + resource constraints

AdminAuditPort.listDeletedAcrossTenants(...)
    ↳ separately granted AUDIT_CROSS_TENANT action
    ↳ dedicated credentials/keyspace/policy if needed
    ↳ audit reason, paging cap, approval workflow
```

Never add an `X-Admin: true` header or `skipTenant=true` parameter to regular user APIs. Admin routes must also verify principals, action permissions, tenant scopes, reasons, and logging per policy.

## 12. Couchbase RBAC Is an Additional Defense Layer

Couchbase Server provides RBAC roles governing data/query access at bucket/scope/collection granularity alongside administrative/observability roles. As a rule:

- Grant **application service accounts** least-privilege permissions on only the keyspaces they own.
- Never use cluster-administrator credentials for API CRUD traffic.
- Separate report-reading service accounts from writers/purgers where architecture warrants it.
- Keep index DDL, bucket configuration, and backup privileges under **deployment/operations identities**, never user-facing services.
- Enable TLS and enforce secret management, network controls, rotation, and auditing per security requirements.

### 12.1. A Shared Credential Does Not Create Row-Level Tenant Isolation

```text
RBAC: service-order has READ/WRITE on shop.sales.orders

Order A: tenant_id = store-01
Order B: tenant_id = store-02
```

A credential authorized to read the collection can physically read both A and B; Couchbase RBAC **never injects `tenant_id` predicates** into SQL++ or SDK KV calls. In shared collections, Services must enforce tenant permissions and every path must filter/check tenant.

If your organization requires hard storage-privilege isolation, evaluate collection/scope/bucket-per-tenant or cluster-per-tenant **against actual scale and server limits**. Even then, tenant routing must stay trustworthy—never let clients pick another tenant's credential.

### 12.2. Never Derive Couchbase Privileges Directly from End-User Roles

A JWT carrying `role=SALES_MANAGER` does not mean the backend should map that string directly to a Couchbase RBAC role or bucket selector. Applications typically connect using a **service identity**, while application policies enforce actor and domain authorization.

Where architectures require delegated per-tenant keyspace credentials, drive selection through an **authorized tenant registry** with safe connection-pool and secret lifecycle management—never mint dynamic admin users per HTTP request.

### 12.3. Connection/Template Routing Must Match the Query's Tenant

If an application holds multiple `CouchbaseClientFactory` / `CouchbaseTemplate` beans or multiple clusters, a wiring bug can run a correctly predicated SQL++ query against **the wrong cluster**. Test that:

1. Authorized tenant A routes to the right cluster/bucket/scope/collection.
2. Tenant B under a different context is never misrouted via a mutable singleton `currentTenant`.
3. Tenant rebalances/migrations follow versioned mappings cleanly.
4. Tenant registry caches invalidate when tenants move or suspend.
5. Revoked/rotated credentials never silently fall back to admin credentials.

**Never store `tenantId` in a mutable field on a singleton repository or Template** and mutate it per request. Templates can be reused per configuration, while tenant selectors/scopes must be passed explicitly with zero leakage across threads or reactive subscriptions.

## 13. Reactive WebFlux: Tenant Scope Travels With the Publisher, Not the Thread

In Spring WebFlux, multiple requests share event-loop threads over time. Never design:

```java
// UNSAFE:
static final ThreadLocal<String> TENANT = new ThreadLocal<>();
TENANT.set(requestedTenant);

return reactiveRepository.findAll(); // crosses async boundaries
```

`ThreadLocal` breaks across `flatMap`, `publishOn`, `subscribeOn`, and I/O callbacks. Storing tenant in static or singleton mutable fields lets concurrent requests A and B overwrite each other's context.

### 13.1. Obtaining Security Context in Reactor

Spring Security WebFlux provides `ReactiveSecurityContextHolder` backed by Reactor Context:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public Mono<OrderSearchResponse> searchReactive(
        String requestedTenant,
        String requestedStatus,
        int page,
        int size) {

    return ReactiveSecurityContextHolder.getContext()
            .switchIfEmpty(Mono.error(
                    new AccessDeniedException("Missing security context")))
            .map(ctx -> ctx.getAuthentication())
            .map(jwtActorMapper::from)
            .flatMap(actor ->
                reactiveMembership.authorize(
                        actor, requestedTenant, "ORDER_READ"))
            .flatMap(scope ->
                reactiveOrders.listVisible(
                        scope, validateStatus(requestedStatus),
                        page, size))
            .map(OrderSearchResponse::from);
}
```

`reactiveMembership` is a **reactive port** returning `Mono<AuthorizedTenantScope>`; `reactiveOrders` returns `Mono<Page<OrderSummary>>` or an application page model. Helpers match earlier examples; configure Spring Security WebFlux properly and back DAO/permission lookups with genuinely non-blocking APIs. `map(jwtActorMapper::from)` assumes an authenticated JWT principal; swap the adapter for mTLS or sessions.

**Never treat Reactor Context itself as an authorization authority** if arbitrary libraries or workers can write raw `tenantId` strings into the context. Reactor Context is only a **context-propagation mechanism**, not verification. Derive scopes only after verifying principal, membership, and action.

### 13.2. `Mono.defer` Avoids Sharing Mutable Queries, Not Authorization Checks

```java
return Mono.defer(() -> {
    // Use the scope already authorized for the current subscription.
    var query = newScopedQuery(scope, filter);
    return reactiveTemplate.findByQuery(OrderDocument.class)
            .matching(query)
            .all()
            .collectList();
});
```

`newScopedQuery` must construct a **fresh Query object** and always include tenant/resource predicates. `Mono.defer` does not stop buggy callers from constructing `AuthorizedTenantScope` manually; the authorization boundary still owns that. When `retryWhen` re-subscribes a publisher, re-evaluate permissions per policy if membership could be revoked during the wait.

### 13.3. Never Turn Blocking Into Reactive by Wrapping `Mono.just`

```java
// Wrong: the blocking query already executed eagerly.
return Mono.just(blockingTemplate
        .findByQuery(OrderDocument.class)
        .matching(query)
        .all());
```

In WebFlux, use `ReactiveCouchbaseTemplate`, `ReactiveCouchbaseRepository`, or reactive SDK APIs. If you must call a blocking permission provider, isolate it on a bounded scheduler with timeouts and metrics—never block event-loop threads or call `.block()` on request paths.

### 13.4. Concurrent Subscriptions and Retries Must Not Share Tenant Queries

Write tests exercising:

```text
Publisher A: actor A, tenant store-01, branch B1
Publisher B: actor B, tenant store-02, branch B1

Subscribe A and B concurrently many times
  → A sees only store-01 documents
  → B sees only store-02 documents
  → zero Query/params from B ever appear in A
```

Never cache mutable `Query`, `JsonObject params`, or `currentTenant` inside singleton reactive adapters. Cache only **immutable query templates** or fixed prepared SQL++ if needed; create parameters fresh per invocation/subscription.

## 14. Background Jobs, Queue Consumers, and Service-to-Service Delegation

HTTP requests receive principals from a Resource Server; background workers lack user JWTs yet still require **verified actor identities and tenant/action scopes**.

### 14.1. Event Envelopes Carry Tenant for Routing, Not Self-Authorization

```json
{
  "event_id": "evt-891",
  "event_type": "OrderPaid",
  "tenant_id": "store-01",
  "order_id": "ORD-482",
  "aggregate_revision": 12,
  "producer": "payments-service",
  "occurred_at_ms": 1795595400000
}
```

`tenant_id` here is a **routing claim in the event**. Consumers trust it only after:

- Verifying producer/service identity at the transport layer (mTLS, broker ACLs, signatures/authorization).
- Confirming that producer is authorized to emit that event type and target that tenant.
- Looking up the resource by routed key and cross-checking `tenant_id` inside the document.
- Checking event ID/revision/state to prevent duplicates, out-of-order updates, and replays.

If any producer can publish to a shared broker topic, never use `event.tenant_id` directly to derive Couchbase keys or transfer funds. Require trust contracts/ACLs and scoped command execution.

### 14.2. Service Identities Do Not Automatically Grant Every Action

```text
HTTP actor: user-17 ── ORDER_READ in store-01
Queue actor: payments-service ── ORDER_MARK_PAID in tenant X
Purge actor: retention-worker ── PURGE_OLD_ORDERS in approved scope
```

Each identity class has its own **action policy**. Never write `if (actor.isService()) return allow;`: a compromised worker credential could wipe all data.

For service delegation (e.g., API A calling API B on behalf of a user), define explicitly:

1. Who executes the call (*service actor*)?
2. Who is the originating user (*on-behalf-of actor*)?
3. Which tenant/resource scope may be forwarded?
4. Can downstream verify delegation via token exchange, mTLS, or signed context?
5. Could the originating user's permissions be revoked while queued?

Never blindly forward inbound `X-Tenant-ID` headers to every outbound call without downstream authorization.

### 14.3. Outbox and Transactions Must Preserve Tenant Invariants on Write

When `OrderService` updates order status and records an `OrderPaid` outbox event:

```text
Transaction:
  read Order (tenant=store-01, id=ORD-482)
  authorize actor + state transition
  replace Order with CAS
  insert Outbox event (tenant=store-01, stable order ID + event ID)
Commit
```

If transactions may retry callbacks, **never** make HTTP, payment, or email calls inside them. Every read/mutation inside the transaction must target verified collections/keys under the same tenant policy; Couchbase multi-document transactions **do not automatically prevent** developers from accidentally editing another tenant's document.

On commit ambiguity, reconcile using **the stable key/command ID and exact tenant**, never minting new IDs or replaying another tenant's result. Outbox consumers must also check owner and event ID; at-least-once delivery never guarantees exactly-once effects automatically.

### 14.4. Scheduled Jobs May Need Cross-Tenant Access, Strictly Bounded

For instance, a retention worker scanning all tenants to purge soft-deleted documents. Never reuse `OrderReadPort.listVisible` with `scope=null` as a "skip filter" hack. Build a dedicated job port with its own service account, tenant/retention/legal-hold predicates, batch limits, auditing, rate limits, CAS rechecks, and runbooks.

When jobs partition by tenant, store `tenantId` alongside cursors/checkpoints. Never resume tenant A's checkpoint against tenant B. Route keyspaces/collections from job manifests through a verified registry rather than arbitrary message paths.

## 15. Caches, Search, Exports, and Logs Can Also Cross Tenant Boundaries

Even with airtight SQL++, an unpartitioned cache or search index creates leaks.

### 15.1. Cache Keys Must Reflect Every Permission Affecting Results

```text
UNSAFE:
  cacheKey = "order:list:" + status

CONSIDER:
  cacheKey = tenantId + actor/policyScopeVersion
             + branchSetHash + status + page + size + sort
```

If user A can view branch B1 while user B views B1+B2 in the same tenant, caching by **tenant alone** leaks B's data to A. Cache keys can hash **authorization scope versions** instead of raw branch IDs to avoid leaking sensitive metadata or oversized keys, paired with invalidation when memberships or permissions change.

For CDN/API gateway caching, check `Cache-Control`, `Vary`, private vs. public headers, and tenant-switching flows. Never let a customer-order response be cached publicly simply because HTTP GET returned `200`.

### 15.2. Search Indexes and Read Models Must Share the Same Scope

Systems syncing Couchbase to Elasticsearch/OpenSearch or vector/search backends must propagate `tenantId`, branch/ACL metadata, and document revisions, and must:

- Filter permissions inside search queries before pagination and facets.
- Avoid indexing sensitive PII fields beyond access-control boundaries.
- Handle soft deletes and revocations via events, tombstones, or reconciliation.
- Budget and monitor sync lag; if immediate revocation is required, verify authorization against the source of truth on reads.

Whether using SQL++/FTS or external search engines, **backend index privileges never replace document-level permission policies**. Search suggestions, autocomplete, and facets can all leak existence.

### 15.3. CSV/Excel Exports and Background Reports

Large exports usually run asynchronously. Permissions at **job creation** may differ from permissions at **file download**:

1. Verify the creator is authorized for the selected tenants/branches at enqueue time.
2. Run the worker under a service identity using a signed/verified bounded scope.
3. Verify actual exported data scope before finalizing the file.
4. At download time, re-check the actor's current permissions on the export and object-storage key.
5. Give download links short TTLs and avoid exposing other tenants in filenames or predictable IDs.
6. Define cancel/recheck policies if membership is revoked mid-job.

Never issue permanent download tokens merely because the initial SQL++ query filtered tenant properly at job start.

### 15.4. Telemetry and Error Handling

Logs and traces should record safe fields such as `requestId`, anonymized `tenantRef`, `action`, `decision`, `policyVersion`, and `resourceType`; omit raw tokens, passwords, emails, full SQL++ parameters, and full documents.

Metrics should avoid **unbounded raw `tenantId`/`actorId` labels** when tenant counts are large; use bounded labels like operation, error class, region, tenant tier, or sampling. Alert on suspicious signals:

- Spikes in `tenant.denied`.
- Non-zero `kv.tenant_mismatch`.
- `query.no_tenant_predicate` from lint/observability checks.
- `query.cross_tenant_result` from canary/integration checks.
- `cache.authorization_scope_mismatch`.
- High `membership.stale_cache_age`.

Never dump sensitive customer records into logs merely to debug an authorization incident.

## 16. Testing Authorization Across Two Tenants and Multiple Permission Tiers

A test checking "valid token calls API and gets 200" **does not prove** tenant isolation. You need symmetric adversarial fixtures: two tenants with **identical `publicOrderId`, status, and branch names**, a user belonging to both tenants with differing roles, a revoked user, service actors, and a document with mismatched key/body tenant.

### 16.1. Minimum Fixture Set

| ID | Tenant | Branch | Status | Lifecycle | Scenario |
| --- | --- | --- | --- | --- | --- |
| A1 | store-A | B1 | PAID | ACTIVE | User A can view |
| A2 | store-A | B2 | PAID | ACTIVE | User A lacks permission for branch B2 |
| A3 | store-A | B1 | SHIPPED | ACTIVE | Status filter test |
| A4 | store-A | B1 | PAID | DELETED | Must not appear in normal listings |
| B1 | **store-B** | B1 | PAID | ACTIVE | Other tenant, identical branch name |
| B2 | **store-B** | B2 | SHIPPED | ACTIVE | Other tenant, different status |
| X | key has store-A | B1 | PAID | ACTIVE yet body `tenant_id=store-B` | Detects key/body mismatch |
| L | store-A | MISSING | PAID | ACTIVE | Missing branch permission field |

Fixtures A1 and B1 can share `publicOrderId = ORD-482` while stored under **two separate document keys**:

```text
order::store-A::ORD-482
order::store-B::ORD-482
```

When user A calls `GET /orders/ORD-482`, routing/validation must scope to store-A rather than blindly fetching any matching ID across the collection. If user A guesses store-B's full key, reject passing a raw internal key as `publicOrderId`.

### 16.2. Mandatory Test Matrix

| Actor and request | Expectation | Bug caught |
| --- | --- | --- |
| User A selects tenant A, branch B1 only | Only A1/A3 depending on status | Branch scoping |
| User A selects tenant B without membership | Denied **before data I/O** | Trusting headers/paths |
| User A guesses B1's ID | Receives no B1 content/metadata | KV IDOR |
| User A uses stale token after revocation | Denied per revocation SLA after authority updates | Stale membership cache/JWT |
| User A filters `PAID OR SHIPPED` | Neither B1 nor B2 appears | `OR` precedence bug |
| Status contains SQL injection payload | Validation fails; SQL++ unaltered | Input concatenation |
| User A requests arbitrary sort `META().id` | Rejected / server allowlist enforced | Identifier injection |
| User A calls list and count | Totals count only authorized rows | Metadata leakage |
| User A queries status aggregation | Counts exclude B1/B2 | Aggregate leakage |
| User A runs Customer JOIN | Never joins tenant B's customer | Cross-tenant JOIN |
| Order has key A yet body tenant B | Fails closed + audits | Key/body mismatch |
| Order branch MISSING when user has only B1 | Denied / excluded | Null/MISSING escalation |
| Order DELETED | Absent from standard read APIs | Lifecycle bypass |
| User has READ without EDIT | Write denied | Action confusion |
| User has EDIT without DELETE | Soft/hard delete denied | Delete escalation |
| Cross-tenant admin with granted role | Runs only via audited admin port | Unscoped backdoor |
| Caches A/B share status/page | Never serves another actor/tenant's cached response | Cache poisoning |
| Concurrent reactive subscriptions A/B | Zero cross-tenant param mixing | Mutable shared state |
| Export permission revoked before download | Download denied per export policy | Stale export access |

**The core value of this dataset is symmetry:** when both tenants share branch B1 and status PAID, a query missing tenant predicates will **never** pass "by luck" just because tenant B lacked matching data.

### 16.3. Unit Test: Never Invoke Data Ports When Membership Fails

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.*;
import org.junit.jupiter.api.Test;
import org.springframework.security.access.AccessDeniedException;

@Test
void deniedTenantNeverReachesOrderPort() {
    AuthenticatedActor actor =
            new AuthenticatedActor("user-A", java.util.Set.of());

    when(membership.authorize(
            actor, "store-B", "ORDER_READ"))
            .thenThrow(new AccessDeniedException("Denied"));

    assertThatThrownBy(() ->
            service.list(actor, "store-B", "PAID", 0, 20))
            .isInstanceOf(AccessDeniedException.class);

    verifyNoInteractions(orderReads);
}
```

This snippet belongs inside a JUnit + Mockito test class with `membership`, `service`, and `orderReads` wired; it is not a standalone Java file. Expand policy unit tests to cover **empty branch sets**, suspended users, READ-only roles, malformed token claims, and valid tenant switching when a user belongs to both tenants.

### 16.4. Unit Test: Public Keys Have Clear Tenant Namespacing

```java
import static org.assertj.core.api.Assertions.*;

@Test
void samePublicOrderIdNeverResolvesToSameKeyAcrossTenants() {
    String idA = OrderKeys.documentId("store-A", "ORD-482");
    String idB = OrderKeys.documentId("store-B", "ORD-482");

    assertThat(idA).isNotEqualTo(idB);
    assertThat(idA).isEqualTo("order::store-A::ORD-482");
    assertThat(idB).isEqualTo("order::store-B::ORD-482");
}
```

Key tests prevent routing mistakes, yet **do not** replace integration tests checking `doc.tenantId` and permissions. If using hashed/length-prefixed keys instead of plain prefixes, test key builders with versioned vectors.

### 16.5. Integration Tests Against Real Repository/Template/SQL++

In `@SpringBootTest` or Testcontainers, seed A1–B2 and run:

```java
@Test
void countAndRowsAreScopedToAuthorizedBranch() {
    // Given: fixtures seeded in test collection,
    // index ONLINE, and scan consistency controlled.
    AuthorizedTenantScope scope = testPolicy
            .authorized("user-A", "store-A", "ORDER_READ",
                    java.util.Set.of("B1"));

    Page<OrderSummary> page = orderReadAdapter.listVisible(
            scope, "PAID", PageRequest.of(0, 20));

    assertThat(page.getContent())
            .extracting(OrderSummary::id)
            .containsExactlyInAnyOrder("A1");
    assertThat(page.getTotalElements()).isEqualTo(1L);
}
```

This is an **integration-test skeleton**: fixture IDs must match your naming conventions, `testPolicy`/adapters must be wired, and exact seeded IDs must be cleaned up afterward. Here `A1` is an illustrative public ID; if you stored `ORD-A1`, assert that exact ID. To prove true end-to-end authorization, add tests **through the real Service** rather than only constructing `AuthorizedTenantScope` via test helpers.

With `@Field` aliases, raw SDK fixtures may lack Spring Data's type discriminator (`_class`). Compare actual queries and mappings so you do not mistake a document filtered out by type discriminator for one blocked by permission policies.

### 16.6. Unit and Integration Tests Must Distinguish Granted Entitlements from Data Filters

Test two cases **separately**:

1. User **lacks membership in tenant B** → denied before any query, even if the collection is empty.
2. User holds membership in B yet **zero authorized branches** → empty list/count result, never falling back to all branches.

Common buggy implementation:

```java
if (allowedBranches.isEmpty()) {
    // Wrong: drops branch predicate and queries everything in the tenant.
    return findByTenantId(tenantId);
}
```

**Fail-closed** on empty entitlement sets is an invariant that must be explicitly tested.

### 16.7. Write-Permission Tests Must Exercise Concurrency

Two requests:

```text
A: actor with EDIT reads order at CAS V1
B: actor with DELETE soft-deletes order, writes CAS V2
A: attempts to update address with CAS V1
```

Expect A to receive an optimistic-lock conflict, **re-read, and be refused editing a `DELETED` document**. Never bypass CAS "to succeed"; after every retry, re-check current state and authorization.

Also test membership or branch ownership changing between read and write. If business rules forbid writes when permissions change in that window, enforce policy/version checks or coordinated transactions/guards—Order's CAS alone does not protect a separately edited membership document.

### 16.8. Reactive Concurrency Tests Across Two Scopes

```text
Create two Mono/Flux flows with two actors:
  A -> tenant A, branches {B1}
  B -> tenant B, branches {B1,B2}

Subscribe concurrently, repeat 100 times:
  A never sees tenant B documents
  B never sees tenant A documents
  query parameters remain isolated across subscriptions
```

`StepVerifier` verifies emissions and errors; integration tests with the Query Service prove `WHERE` clauses bind cleanly. Never rely on `Thread.sleep` to claim races occurred; use barriers/latches/test hooks to guarantee real overlap.

## 17. Policy Freshness, Tenant Migration, and Operational Failure Modes

### 17.1. Permissions Revoked After a JWT Was Issued

If a JWT carries membership/roles valid for 60 minutes and a user is removed from the tenant at minute 5, should subsequent requests still access data?

The answer depends on your **revocation contract**:

- If staleness up to token lifetime is accepted, document and assess that risk explicitly.
- If near-real-time revocation is required, query the membership/authority store or use short-TTL caches, event invalidations, and token/session revocation.
- For high-sensitivity operations (`PURGE`, `EXPORT`, `PAYMENT_REFUND`), perform **fresh authorization checks** before committing rather than trusting login-time claims.
- Track `authorization.cache_age` and test users losing membership while exports/jobs are running.

Do not issue N+1 membership calls for every row in a large page when scopes/entitlements can be resolved once before querying. Yet **never optimize caching by skipping permission checks**.

### 17.2. Tenant Suspension, Transfers, and Cluster Moves

When suspending a tenant or migrating from cluster X to Y:

1. Block new commands per tenant lifecycle state.
2. Drain/coordinate in-flight writes, preserving CAS and idempotency.
3. Update routing registries with version numbers; never let two independent writers claim the same source of truth.
4. Rebuild indexes and catch up at the destination, verifying tenant + resource ACLs.
5. Invalidate tenant-scoped caches and credential/template selectors.
6. Ensure outbox and consumer checkpoints do not accidentally point back to the old cluster.

Moving a tenant must never turn user B into a member of tenant A just because a path or cluster name changed. Tenant identity stays **business-stable**, while keyspace routing evolves via the registry.

### 17.3. Legacy Documents Lacking `tenant_id`

In a shared collection, a document missing `tenant_id` has **unknown ownership**—never assume it belongs to the current caller's tenant:

```sql
-- Never use in regular APIs:
WHERE o.tenant_id = $tenantId
   OR o.tenant_id IS MISSING
```

That `OR` branch lets user A read all legacy records. Instead:

1. Isolate legacy records or read them strictly from an admin migration pipeline.
2. Resolve owners from trusted provenance: key namespaces, historical mappings, audits.
3. Backfill `tenant_id` with CAS/transactions after verifying provenance.
4. Run invariant and cross-tenant query tests before enabling normal reads.
5. Never assign tenant from a client request during migration just because a document lacked the field.

### 17.4. Policy Rollouts Must Be Compatible and Fail-Closed

Suppose v1 had `ORDER_READ` for all branches while v2 introduces per-branch restrictions. Deploying Service v2 while a v1 worker or adapter still reads without branch filters breaks the boundary.

Process:

- Inventory all writers and readers (Controllers, scheduled jobs, SDK scripts, reports/exports, caches/search).
- Version policies and use controlled feature flags that never widen access mid-migration.
- Share API contract and permission test suites across entrypoints.
- Retire or upgrade unsafe legacy read paths before enabling the stricter policy.
- Audit authorization outcomes and plan rollbacks without exposing data.

Never patch one Controller and declare the whole application tenant-safe while legacy SDK scripts or unscoped admin endpoints remain live.

## 18. Troubleshooting: Check Scope Bugs Before Optimizing Queries

| Symptom | Possible causes | How to check |
| --- | --- | --- |
| Tenant A user reads B's ID | `findById` uses raw key without checking body tenant/ownership | Inspect `OrderKeys` and post-KV-get policies |
| List shows only A, yet `totalElements` is too large | Count query omits tenant/branch predicates | Compare page and count `WHERE` clauses |
| `SHIPPED` orders leak from another tenant | Unparenthesized `OR` | Inspect generated SQL++ and run cross-tenant fixtures |
| Same user switches tenants and sees stale cached data | Cache key omits tenant/permission version | Check cache keys, `Vary`, invalidation |
| Missing branch treated as "no filter needed" | Fallback turns null/empty set into all access | Enforce fail-closed and remediate schema |
| `@PreAuthorize` passes yet API still violates permissions | Coarse method role lacks membership/resource policy | Trace every authN/authZ layer |
| Document has key prefix A yet body tenant B | Legacy data/migration bug or bad write | Quarantine, audit writers, enforce invariants |
| `@Query` differs from raw SQL++ | Type discriminator, `@Field` aliases, collection mapping | Safely print final SQL++, compare converters/fixtures |
| Raw SQL++ joins tenant B's Customer | JOIN matches `customer_id` without tenant | Add tenant equality to JOIN `ON` clause |
| GET by ID works; list leaks or fails | KV path checks scope; query path omits/misfilters tenant | Integration test both paths |
| Revoked user still calls API | Stale JWT or permission cache | Check revocation SLA, invalidation, token TTL |
| Manager sees zero branches | Policy grants `ORDER_READ_ALL_BRANCHES` while adapter checks only set | Handle `allBranches` separately from empty branch set |
| Unauthorized export gets downloaded | Download route skips re-authorization | Enforce signed URLs and fresh access checks |
| Reactive responses mix tenants | `ThreadLocal`/static mutable state or reused `Query` | Use Reactor Context, immutable scopes, per-subscription Queries |
| Consumer writes to wrong tenant | Trusted `tenantId` in event without verifying producer | Enforce broker ACLs, service identity, resource verification |
| Queries time out after adding permission filters | Suboptimal index/sort or oversized entitlement list | Inspect `EXPLAIN`, indexes, read models, metrics |
| Admin accesses all tenants unnecessarily | Shared bypass flag or overly broad credential | Dedicated admin port, approvals, audits, RBAC |
| Tenant cluster move reads stale data | Stale registry/template/cache routing | Check mapping versions and flush caches |

### 18.1. Steps to Investigate a Cross-Tenant Leak Report

1. **Contain impact:** temporarily disable the suspect route/path and revoke compromised credentials/routes without exporting more sensitive data.
2. **Reproduce safely:** use tenant A/B fixtures and test accounts with matching roles instead of querying extra real customer data unnecessarily.
3. **Trace identity:** verify authenticated subject, issuer/audience, tenant selection, membership, and action policy evaluated.
4. **Trace service:** where was `AuthorizedTenantScope` minted? Can any code path construct it outside the policy?
5. **Trace data:** exact document keys, keyspaces, `tenant_id` in bodies, SQL++ `WHERE`/`JOIN`, type discriminators, counts, exports, caches.
6. **Trace timing:** permission revocation, cache TTLs, index lag, in-flight transactions, or tenant migrations?
7. **Fix and verify:** add regression tests covering all paths (KV, list, count, JOIN, aggregation, workers).
8. **Audit and remediate:** document blast radius and follow incident/privacy procedures—never just patch one SQL++ string and close the ticket.

Never blame Couchbase indexes when a query omitted tenant/branch predicates from the start. Conversely, if a soft-delete mutation succeeded and a list temporarily still displays it, distinguish **index lag** from an **authorization bug**, then pick scan consistency aligned with SLA and sensitivity.

## 19. Pre-Merge Checklist

### 19.1. Identity and Service Boundaries

1. Do both HTTP endpoints and background jobs verify actor identities from trusted sources?
2. Are JWT signatures, issuers, audiences, expiries, and revocation policies enforced?
3. Are tenant headers/paths/subdomains used strictly for **selection**, never self-authorization?
4. Do Services call membership/action policies before invoking data ports?
5. Are branch/customer/order scopes derived from an **authority**, never copied from request inputs?
6. Must multi-tenant users still select one explicit scope per request?
7. Are service identities, delegation, and cross-tenant admin paths handled separately?
8. Is `AuthorizedTenantScope` protected from untrusted instantiation outside the authorization gateway?

### 19.2. Data Access

1. Do all `findById`, `deleteById`, `save`, `replace`, and `mutateIn` paths enforce tenant + resource authorization?
2. Do key builders take authorized tenants and validate IDs, and do KV reads verify **body tenant**?
3. Do list, page, count, aggregation, JOIN, nested `ANY`, export, and search paths enforce policy predicates?
4. Are `OR` clauses parenthesized so tenant/resource predicates apply to **every branch**?
5. Do empty entitlement sets return zero data rather than expanding to `ALL`?
6. Are sort/field/keyspace identifiers server-allowlisted, with values bound as parameters?
7. Are `@Field` aliases, `@Query` SpEL placeholders, type discriminators, and collection routing tested for your version?
8. Do page and count queries share permissions and filters, with zero post-`LIMIT`/`OFFSET` permission filtering?
9. Are indexes and scan consistency properly tuned without mistaking them for permission checks?

### 19.3. Writes and Consistency

1. Are `READ`, `EDIT`, `DELETE`, `EXPORT`, `REFUND`, and `PURGE` distinct, with `READ` never granting `WRITE`?
2. Do writes enforce CAS/`@Version`, state transitions, bounded retries, and re-authorization when needed?
3. Do soft deletes and TTLs avoid prematurely deleting records under retention or legal hold?
4. Do transactions and outboxes carry exact tenants, stable command/event IDs, and zero external calls inside retryable callbacks?
5. Do idempotency receipts verify scope, fingerprint, and owner before replaying?
6. Do purge/admin workers use dedicated service identities, audit reasons, and batch/checkpoint isolation?
7. Does the system fail closed if tenant/branch fields are `NULL`/`MISSING`, membership services error, or registries are unreachable?

### 19.4. Infrastructure and Operations

1. Do Couchbase service accounts follow least privilege, with zero cluster-admin credentials in user-facing services?
2. Are TLS, secret rotation, network access controls, and auditing enabled?
3. Was shared vs. isolated keyspace chosen deliberately without assuming RBAC enforces row-level filtering?
4. Do tenant registry/keyspace caches support versioning and invalidation on moves/suspensions?
5. Do caches, CDNs, search indexes, and exports enforce the same tenant/authorization scopes, including revocations?
6. Are alerts set for tenant mismatches, cache scope mismatches, denial spikes, unauthorized workers, and legacy migration issues?
7. Do integration tests exercise at least two tenants sharing identical status/public ID/branch values with differing permissions?
8. Are security reviews and incident runbooks in place matching data sensitivity?

## 20. Practice Exercises

### Exercise 1 — Distinguishing Authentication from Authorization

An API validates a JWT via Spring Security containing `sub=user-01`. The user sends `X-Tenant-ID: store-99`, a tenant they do not belong to. Why does a valid JWT **not** allow querying `store-99`? Trace the steps from the HTTP boundary to the application.

**Suggested answer:** authentication proves only identity. The server must check `user-01`'s membership in `store-99`, action `ORDER_READ`, resource scope, and tenant routing. Mint `AuthorizedTenantScope` only after passing policy; if denied, never call `OrderReadPort`.

### Exercise 2 — Fixing an IDOR in `findById`

Current code:

```java
@GetMapping("/{id}")
public OrderDocument get(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
```

Rewrite the flow safely using principal, requested tenant, `OrderKeys.documentId`, `doc.tenantId` check, and branch/customer permissions. Why is a tenant-prefixed `id` still insufficient for authorization?

**Hint:** clients can guess or submit another tenant's ID; legacy data or bugs can cause key/body mismatches. Return an allowlisted DTO instead of entity/CAS, and pick a `404`/`403` policy that avoids leaking out-of-scope details.

### Exercise 3 — `OR` Bypassing Tenant Filters

Analyze and fix:

```sql
WHERE tenant_id = $tenantId AND status = "PAID"
   OR status = "SHIPPED"
```

Create fixtures with `store-A` PAID and `store-B` SHIPPED to demonstrate the leak.

**Answer:**

```sql
WHERE tenant_id = $tenantId
  AND (status = "PAID" OR status = "SHIPPED")
```

Then append lifecycle/branch/customer predicates at the top `AND` level outside the parentheses.

### Exercise 4 — Empty Entitlement Sets

The membership policy returns `permittedBranches=[]` without `ORDER_READ_ALL_BRANCHES`. What should the adapter return? Why is `if (branches.isEmpty()) skipBranchFilter` a vulnerability?

**Answer:** an empty result. An empty set means **zero granted resources**, not a wildcard. Only an explicitly granted `ORDER_READ_ALL_BRANCHES` permission allows omitting branch constraints.

### Exercise 5 — Resource Permissions vs. Tenant Permissions

An actor has `ORDER_READ` in tenant A but may view only customer `C-42`. A `WHERE tenant_id=A` query returns 100 orders, and the Service filters `C-42` after fetching a 20-item page. What breaks in the page contents and `totalElements`? Push customer constraints into SQL++ **before** `LIMIT/OFFSET`.

### Exercise 6 — Broken JOIN When IDs Are Unique Only Per Tenant

Customer `C-1` exists in both tenant A and tenant B. An Order–Customer JOIN matches only `customer_id`. Write the safe JOIN condition and address field-level permissions for reading `email`.

**Hint:** `o.tenant_id = c.tenant_id AND o.customer_id = c.customer_id`, plus Order tenant/branch filters and Customer PII policies.

### Exercise 7 — Derived Query, `@Query`, or Fragment?

Given three needs: (a) find `PAID` orders in an authorized tenant; (b) search by dynamic statuses, branches, and date ranges; (c) compute system-wide revenue stats for an auditor. Choose among derived methods, `@Query`, fragments, or dedicated adapters/report ports.

**Suggested answer:** (a) derived/`@Query` with explicit tenant and suitable branch constraints; (b) fragment + parameterized Template/SQL++ constructing fresh criteria per request; (c) dedicated auditor port with separate action, credentials, and audit policy—never a bypass flag on normal methods.

### Exercise 8 — `COUNT` Leaking Metadata

A list API filters tenant A and branch B1, yet `count` filters only tenant A. The page returns 5 orders while total reports 900. Explain why this is both a UX bug and an information leak. Write two queries sharing **identical `FROM`/`WHERE`** and compare `Page` vs. `Slice`.

### Exercise 9 — Writing with CAS After Permissions Change

User A reads an Order belonging to branch B1, then a manager moves the Order to B2 before A updates a note. What happens when `repository.save` submits the old CAS? If A re-reads after the conflict, what must be re-checked?

**Hint:** CAS conflict prevents the lost update; on re-read, re-check tenant, resource ownership/branch, action permission, state transitions, and `If-Match`. Never force writes using CAS-less `upsert`.

### Exercise 10 — Multi-Tenant and Branch Caching

Two users in the same tenant view different branch sets. The cache key uses only `tenantId + status + page`. The broader-privileged user calls first, followed by the restricted user. What happens? Design minimal keys/invalidation and note JWT/membership revocation implications.

### Exercise 11 — Worker Trusting Event Tenants

A queue consumer reads:

```json
{"event_type":"OrderPaid","tenant_id":"store-B","order_id":"ORD-1"}
```

The producer is unauthenticated. May the worker call `OrderKeys.documentId("store-B","ORD-1")` and write `PAID` right away? Outline steps to authenticate the producer, check service action rights, verify ownership, deduplicate event IDs, and wrap in transactions/outbox where needed.

**Answer:** no. `tenant_id` in an event is untrusted until transport/producer identity and permission to emit that command are verified. Also verify resource tenant/state/CAS and enforce event ID/revision deduplication.

### Exercise 12 — Reactive Context

A `ThreadLocal<String> currentTenant` is set in a `WebFilter` while the Service uses `flatMap` and the reactive SDK. Name two hazards when requests A and B run concurrently. Rewrite using `ReactiveSecurityContextHolder`, reactive membership policy, and an immutable scope passed to the adapter. Test two concurrent subscriptions.

### Exercise 13 — Legacy Documents Missing Tenant

An old document lacks `tenant_id`. A developer proposes:

```sql
WHERE tenant_id = $tenantId OR tenant_id IS MISSING
```

Why does this risk leaking all legacy documents? Propose a backfill from trusted owner mappings, CAS, and quarantine rather than trusting the current request's tenant.

### Exercise 14 — Tenant Per Collection

An enterprise wants a separate collection per tenant. Does that remove the need for application authorization? Analyze keyspace selectors, credential RBAC, tenant registries, API paths/headers, multi-tenant admin reports, cluster limits/maintenance, and shared services.

**Hint:** storage isolation improves, yet routing can still pick the wrong collection if clients influence selectors; resource policies and operator access still require enforcement.

### Exercise 15 — Queries with `NULL`/`MISSING`

Some legacy Orders lack `branch_id`; a user may view only B1. Predict how `o.branch_id IN $branches` evaluates when branch is `MISSING` and explain why you must **never** treat `"MISSING = all branches"`. Outline a migration policy when `branch_id` is genuinely optional.

### Exercise 16 — Building an End-to-End Test Matrix

Write an integration test with two tenants A/B both having `publicOrderId=ORD-482`, each having branch B1, one `DELETED` document, and a user with `READ` but not `DELETE`. Assert:

1. `GET` by ID returns only the matching tenant and authorized record.
2. List/count exclude other tenants, other branches, and `DELETED` items.
3. Switching status filters to an `OR` branch still never leaks across tenants.
4. `DELETE` is rejected prior to mutation.
5. Backend service identity hits the right keyspace without admin bypasses.
6. With WebFlux, two concurrent subscriptions never share query params.

## 21. Conclusion

**Tenant isolation is not an optional filter; it is an invariant across every data-access path.** Before forwarding any request to `CouchbaseRepository`, `CouchbaseTemplate`, or the SDK, the Service must know **who is calling, what action they are permitted to perform, in which tenant, and on which resources**.

A design is trustworthy when:

- Authentication verifies identity; membership/action/resource policies mint scopes from trusted authorities, never client-asserted headers.
- Both **KV ID lookups** and **SQL++ list/count/JOIN/aggregation** queries always enforce tenant, resource permissions, and visibility state.
- Empty entitlement sets **deny by default**; `OR` clauses are always grouped inside mandatory predicates.
- `@Field`/keyspace mappings, CAS, TTL, indexes, and transactions stay within their proper roles rather than being mistaken for authorization.
- Couchbase RBAC constrains backend service accounts, yet in shared collections **never provides automatic row-level tenant filtering**.
- Reactive contexts, workers, caches, search indexes, exports, and outboxes preserve verified scopes with zero mutable `currentTenant` shared across requests.
- Multi-tenant tests use **colliding public IDs/branches/statuses** to prove isolation, alongside fault injection for revocations, CAS conflicts, tenant moves, and background jobs.

For sensitive actions like delete, refund, export, or purge, "querying the right tenant" is insufficient: verify **action and resource policies**, permission freshness, preconditions, and audits. Multi-tenant security is a **cross-layer chain of invariants**, never a single annotation or index.

## 22. Official Reference Documentation

- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): token validation, issuer, audience, and security integration.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): route authorization, request matching, defense-in-depth.
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): securing WebFlux requests.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` and method-level authorization.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Field`, `@Scope`, `@Collection`, `@Version`.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate`, `Query`/`QueryCriteria`.
- [Spring Data Couchbase — Repository Query Methods](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html): derived/`@Query`, paging, and sorting.
- [Spring Data Couchbase — Custom Repository Implementations](https://docs.spring.io/spring-data/couchbase/reference/repositories/custom-implementations.html): repository fragment composition.
- [Couchbase Server — Authorization Overview](https://docs.couchbase.com/server/current/learn/security/authorization-overview.html): RBAC and data privilege scopes.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): parameter binding, scan consistency, and the Query Service.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): key lookups, CAS, and mutations.
- [Couchbase Server — Indexing Overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html): secondary indexes and `EXPLAIN`.
- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): IDOR/BOLA threat model.
- [OWASP Cheat Sheet — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege, authorization testing.
