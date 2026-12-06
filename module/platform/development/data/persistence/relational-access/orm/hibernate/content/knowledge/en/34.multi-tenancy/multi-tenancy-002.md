# Resolving the Current Organization and Propagating Context Across Processing Tasks

In software serving **multiple organizations** (*multi-organization*, typically implemented as *multi-tenancy*), a single user may belong to multiple enterprises, branches, or workspaces. The same endpoint `GET /orders/123` must return data for the **exact current organization**, even if two organizations both have Order ID 123 in different databases or schemas. An import job, an `@Async` task, or a message consumer must also know which organization it is processing for.

The challenge does not stop at adding `organization_id` to a table. The system must do three things correctly:

1. **Resolve** which organization the request or task actually intends to process.
2. **Authorize**: verify that the actor or service account has permission to perform the operation within that organization.
3. **Safely propagate context** across boundaries: HTTP request, Spring service, Hibernate `Session`, transaction, executor thread, batch job, message queue, and downstream service.

If done wrong, the consequences can include **cross-organization data leakage**, writing to the wrong database/schema, reading stale/wrong caches, or a worker using leftover context from a previous task.

This lesson belongs to the **Multi-Tenancy** chapter in Hibernate/JPA. Examples use modern Java, Spring Boot/Spring Security, Hibernate/JPA, and several SQL snippets. They illustrate architectural contracts; exact Hibernate multi-tenancy declarations and supporting APIs depend on the version in use.

## 1. Distinguishing Organization, User, and Tenant

In many SaaS applications:

- **Organization**: a business unit that owns or is permitted to access a dataset.
- **User/actor**: the person or service making the request.
- **Membership**: the relationship between an actor and an organization, along with roles and permissions.
- **Current organization**: the organization selected for **a specific task**, not implicitly every organization the actor has access to.
- **Tenant identifier**: the key used at the persistence layer to isolate data. It may match the organization ID, but does not have to.
- **Organization context**: an immutable object containing the organization identifier and related metadata needed to process a task.

Example:

~~~text
User: user-17
Memberships:
    org-A -> ADMIN
    org-B -> VIEWER

Request:
    actor = user-17
    selected organization = org-B
    action = DELETE ORDER
~~~

The user has a membership in `org-B` but only with the `VIEWER` role. Therefore, the resolver may determine `org-B` as the selected organization, yet **authorization for the DELETE action must still deny the request**.

### 1.1. The Current Organization Is Not a Fixed Attribute of the User

A user can switch between multiple organizations in the UI. If the backend stores a global variable:

~~~java
static String currentOrganizationId;
~~~

then concurrent requests from two users can read the wrong value, causing severe cross-tenant bugs.

**Current organization is a per-task/request/transaction context**, not shared singleton state.

### 1.2. Organization ID Differs from Database/Schema ID

Example:

~~~text
organizationId = "org-42"
tenantKey      = "tenant-zone-03"
schema         = "tenant_0042"
database       = "cluster-eu-2"
~~~

An organization may be moved between database clusters without its business ID changing. You should separate:

- Business identity `organizationId`.
- Routing metadata `TenantRoute`: datasource, schema, shard.
- Authorization scope.

Never allow clients to pass schema/database names directly into SQL identifiers without server-side allowlisting/mapping.

## 2. End-to-End Flow from HTTP to Hibernate

~~~mermaid
flowchart TD
    A["HTTP request: selected org"] --> B["Authentication: who is calling?"]
    B --> C["Resolve requested organization"]
    C --> D{"Has membership/permission?"}
    D -->|"No"| E["403 / reject"]
    D -->|"Yes"| F["Verified OrganizationContext"]
    F --> G["Bind context for request scope"]
    G --> H["Service / transaction boundary"]
    H --> I["Hibernate tenant resolver + connection routing"]
    I --> J["Query with tenant isolation"]
    J --> K["Commit / rollback"]
    K --> L["Clear context in finally"]
~~~

For async workers or message consumers, a similar pipeline must be established, **without relying on an HTTP request scope still existing**.

### 2.1. Three Layers of Defense

| Layer | Responsibility | Example |
| --- | --- | --- |
| Authentication | Confirm who the actor is | Spring Security principal, service identity |
| Authorization | Confirm which organization the actor can operate on | Membership + role + policy |
| Data isolation | Prevent SQL/ORM from touching another organization | `organization_id` filter, Hibernate tenant routing, RLS, or DB/schema-per-tenant |

Having one layer does not replace the other two. A query with a tenant filter but broken authorization can still leak data; proper authorization with a query missing a tenant predicate can also leak data.

### 2.2. Fail Closed

When an organization cannot be determined in a tenant-required operation, **reject the operation**. Never pick the first organization in the database or fall back to a shared default tenant.

Especially dangerous:

~~~java
String tenant = OrganizationContextHolder.getOrNull();

if (tenant == null) {
    tenant = "default";
}
~~~

If `"default"` holds real data, a propagation bug becomes unauthorized data access. Fail loudly instead of continuing in the wrong scope.

## 3. Sources That Can Supply an Organization ID

An application may receive an organization choice from:

- URL: `/organizations/{orgId}/orders`.
- Header: `X-Organization-Id: org-42`.
- Subdomain: `org-42.example.com`.
- JWT claim containing the active organization or list of memberships.
- Server-managed session state.
- Organization ID inside a message payload.
- Scheduler configuration or a job record.
- Organization inferred from the target resource being operated on.

### 3.1. A Submitted Value Is Not Automatically Trusted

~~~http
GET /orders
Authorization: Bearer <token>
X-Organization-Id: org-admin
~~~

Clients can tamper with headers. A header is only a **proposed selection**; the server must check membership and permissions before turning it into a verified context.

Similarly, URLs, subdomains, and JSON messages must never be trusted by default.

### 3.2. Choose One Authoritative Source and Define Conflicts

If the URL states `org-A` while the header states `org-B`, you should either:

- Have a rule to pick one primary source and ignore the other, or
- Reject the request due to inconsistency.

Do not use the URL in service A, the header in repository B, and a JWT claim in cache C without a unified contract. Different layers could inadvertently access different organizations.

### 3.3. Is a JWT Containing a Membership List Enough?

A validly signed JWT may carry claims like:

~~~json
{
  "sub": "user-17",
  "organizations": [
    { "id": "org-A", "role": "ADMIN" },
    { "id": "org-B", "role": "VIEWER" }
  ]
}
~~~

Considerations:

- Is the token expired or unverified?
- Was membership just revoked while the JWT is still valid?
- Are the token issuer and audience trusted?
- Is the role sufficient for the **current operation**?
- Is an organization locked or suspended?

Claims can be used as signals, but the authorization policy must define membership freshness/revocation semantics, especially for sensitive operations.

## 4. Designing an Immutable `OrganizationContext`

A minimal context:

~~~java
package com.example.tenant;

public record OrganizationContext(
    String organizationId,
    String actorId,
    String correlationId
) {
    public OrganizationContext {
        if (organizationId == null || organizationId.isBlank()) {
            throw new IllegalArgumentException(
                "organizationId is required");
        }
        if (actorId == null || actorId.isBlank()) {
            throw new IllegalArgumentException(
                "actorId is required");
        }
    }
}
~~~

It should hold **verified identifiers**, not entire JPA entities like `Organization`, `User`, or an `EntityManager`.

### 4.1. Why Immutable?

The context must not be partially mutated while the ORM is executing SQL. An immutable record prevents bugs like:

~~~text
transaction starts with org-A
  -> code accidentally changes context.organizationId to org-B
  -> next query switches to a different tenant
~~~

Switching organizations mid-transaction is fundamentally different from updating an ordinary field. Open a separate transaction/session if another organization genuinely needs to be processed.

### 4.2. Context Is Not an Access Credential

An `OrganizationContext("org-A", "user-17", ...)` can be constructed by arbitrary code if its constructor is public. Thus **the mere existence of the object does not prove authorization**.

Distinguish between:

- `RequestedOrganization`: client-supplied ID.
- `VerifiedOrganizationContext`: result of authentication/authorization.
- `TenantRoutingKey`: server-mapped key derived from the organization.

Dedicated types or internal factories can prevent accidental misuse. Even so, authorization must still be enforced at the trust boundary.

## 5. Resolver and Membership Authorization

A service receiving an authenticated actor and a proposed org:

~~~java
@Service
public class OrganizationSelectionService {

    private final OrganizationMembershipService membership;

    public OrganizationSelectionService(
            OrganizationMembershipService membership) {
        this.membership = membership;
    }

    public OrganizationContext select(
            String authenticatedUserId,
            String requestedOrganizationId,
            String correlationId) {

        if (requestedOrganizationId == null
                || requestedOrganizationId.isBlank()) {
            throw new MissingOrganizationException();
        }

        OrganizationAccess access =
            membership.requireActiveMembership(
                authenticatedUserId,
                requestedOrganizationId
            );

        // Action-level policy will check specific permissions
        // when executing the use case, e.g., VIEW_ORDER or DELETE_ORDER.
        return new OrganizationContext(
            access.organizationId(),
            authenticatedUserId,
            correlationId
        );
    }
}
~~~

The `OrganizationMembershipService`, `OrganizationAccess`, and exception types above are application abstractions. Crucially, the membership check **must not depend on an as-yet-unresolved tenant context**, otherwise a circular dependency occurs:

~~~text
Need tenant to query membership
  -> need membership to know which tenant is valid
~~~

### 5.1. Where Does Authorization Bootstrap?

There is usually a shared **identity/organization catalog**, or a verified membership source:

~~~text
Global identity database:
    users
    organizations
    memberships
    roles
    tenant-routing-map

Tenant-bound operational database:
    orders
    invoices
    inventory
~~~

The resolver verifies the organization through the global catalog before opening a tenant-scoped `EntityManager`/transaction for business data.

### 5.2. Not Every Endpoint Has the Same Permission

A viewer membership can read orders but cannot delete orders. Context selection does not replace action-level authorization:

~~~java
authorization.requirePermission(
    context.actorId(),
    context.organizationId(),
    Permission.DELETE_ORDER
);
~~~

Resource ownership must also be checked: does the requested Order ID belong to that organization?

### 5.3. When `orgId` Is Missing?

If a user belongs to exactly one organization, the product may define a server-determined default selection. However, that must be an **explicit, verified business rule**, not a silent fallback when context propagation fails.

For high-risk mutation/cross-tenant operations, requiring an explicit organization choice is usually preferable.

## 6. `ThreadLocal` for Storing Per-Thread Context

In synchronous HTTP Servlet applications, a common implementation is `ThreadLocal`:

~~~java
package com.example.tenant;

public final class OrganizationContextHolder {

    private static final ThreadLocal<OrganizationContext> CURRENT =
        new ThreadLocal<>();

    private OrganizationContextHolder() {}

    public static OrganizationContext require() {
        OrganizationContext context = CURRENT.get();
        if (context == null) {
            throw new IllegalStateException(
                "Organization context has not been set");
        }
        return context;
    }

    public static OrganizationContext currentOrNull() {
        return CURRENT.get();
    }

    public static void set(OrganizationContext context) {
        if (context == null) {
            throw new IllegalArgumentException("context");
        }
        CURRENT.set(context);
    }

    public static void clear() {
        CURRENT.remove();
    }

    public static void runWith(
            OrganizationContext context,
            Runnable action) {

        OrganizationContext previous = CURRENT.get();
        try {
            set(context);
            action.run();
        } finally {
            if (previous == null) {
                clear();
            } else {
                set(previous);
            }
        }
    }
}
~~~

### 6.1. Why Is `finally` Necessary?

Web servers use **thread pools**. A worker thread handles a request for `org-A` and can then be reused for `org-B`.

If the context is not cleared:

~~~text
Thread worker-7:
  Request 1: org-A → CURRENT=org-A
  Request 1 finishes without clearing
  Request 2: missing header → accidentally uses org-A
~~~

This is not just a memory leak; it can be a **cross-tenant data leak**.

### 6.2. Why Does `runWith()` Save and Restore `previous`?

Some code paths have nested scopes:

~~~java
OrganizationContextHolder.runWith(contextA, () -> {
    // Scope A
    OrganizationContextHolder.runWith(contextB, () -> {
        // Scope B
    });
    // Restore A
});
~~~

Restoring the previous value prevents corrupting the outer scope's context. However, **you must not arbitrarily switch tenants within the same active Hibernate Session/transaction**; nested scopes are only a thread-state management mechanism and do not guarantee persistence isolation on their own.

### 6.3. `ThreadLocal` Does Not Automatically Propagate to Other Threads

~~~java
OrganizationContextHolder.set(contextA);

new Thread(() -> {
    OrganizationContext current =
        OrganizationContextHolder.currentOrNull();
    // Normally null, does not automatically inherit contextA.
}).start();
~~~

Using `InheritableThreadLocal` does not solve thread pools well either: workers are created at different times and reused, easily inheriting stale contexts. For executors, explicitly **capture–install–clear** per task or pass the context as a parameter.

### 6.4. `ThreadLocal` Is Only a Carrier, Not a Security Model

Any code able to call `set()` can install a forged context if trust boundaries are unclear. Ensure only verified entry points establish context for sensitive operations, with full authorization and tenant-level data isolation.

## 7. Servlet Filter Setting and Cleaning Context

A Spring Web filter is the natural place to wrap synchronous HTTP processing.

~~~java
@Component
public class OrganizationContextFilter
        extends OncePerRequestFilter {

    private final OrganizationSelectionService selection;

    public OrganizationContextFilter(
            OrganizationSelectionService selection) {
        this.selection = selection;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        Authentication authentication =
            SecurityContextHolder.getContext()
                .getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()) {
            response.sendError(401, "Unauthenticated");
            return;
        }

        String requestedOrg =
            request.getHeader("X-Organization-Id");

        OrganizationContext verified =
            selection.select(
                authentication.getName(),
                requestedOrg,
                request.getHeader("X-Correlation-Id")
            );

        OrganizationContextHolder.runWith(verified, () -> {
            try {
                chain.doFilter(request, response);
            } catch (IOException | ServletException ex) {
                throw new FilterInvocationFailure(ex);
            }
        });
    }
}
~~~

This is a **flow illustration**, not a copy-paste production filter: `FilterInvocationFailure` is a hypothetical runtime wrapper, and exceptions need to be translated into proper HTTP responses handling `401/403`. More importantly, **filter ordering** must be configured so Spring Security has authenticated the principal before the filter reads `SecurityContextHolder` and before any tenant-bound persistence operation happens.

### 7.1. Minimal Version with `try/finally`

The same idea can be written more clearly as:

~~~java
OrganizationContext previous =
    OrganizationContextHolder.currentOrNull();

try {
    OrganizationContextHolder.set(verified);
    chain.doFilter(request, response);
} finally {
    if (previous == null) {
        OrganizationContextHolder.clear();
    } else {
        OrganizationContextHolder.set(previous);
    }
}
~~~

`try/finally` ensures the context is not retained when an exception occurs.

### 7.2. Filter Ordering Is Architectural Design, Not a Minor Detail

Never allow a tenant-bound JPA query to run **before** the org context has been established. This affects:

- Authentication filters.
- Custom organization filters.
- `OpenEntityManagerInView` or resource filters.
- Interceptors that open transactions early.
- Request-body deserialization performing DB lookups.
- AOP/security advice executing authorization queries.

If a filter must read membership from a DB, use the **global identity datasource**, not the tenant-bound datasource waiting for an organization identifier.

### 7.3. Async Servlet Dispatch

`OncePerRequestFilter` and Servlet async request handling have special dispatch semantics. Do not assume the request thread's filter scope stays intact across all async dispatches. Async tasks still require an explicit propagation strategy.

## 8. Reading Organization Context at the Service Boundary

Inside a service:

~~~java
@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final AuthorizationService authorization;

    public OrderApplicationService(
            OrderRepository orders,
            AuthorizationService authorization) {
        this.orders = orders;
        this.authorization = authorization;
    }

    @Transactional(readOnly = true)
    public OrderView getOrder(Long id) {
        OrganizationContext org =
            OrganizationContextHolder.require();

        authorization.requireCanViewOrder(
            org.actorId(),
            org.organizationId(),
            id
        );

        PurchaseOrder order = orders
            .findByOrganizationIdAndId(
                org.organizationId(), id
            )
            .orElseThrow(NotFoundException::new);

        return OrderView.from(order);
    }
}
~~~

Illustrative repository:

~~~java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByOrganizationIdAndId(
        String organizationId, Long id
    );
}
~~~

### 8.1. Select the Organization Before Opening a Transaction

If Hibernate multi-tenancy is configured to choose a connection/schema when opening a Session or acquiring a connection, the organization context must be **ready before the tenant is resolved/bound**.

Do not do:

~~~java
@Transactional
public void handle(String requestedOrg) {
    OrganizationContextHolder.set(
        new OrganizationContext(requestedOrg, "system", null)
    );
    // The transaction interceptor may have already opened a Session
    // before the method body runs.
}
~~~

Right approach: verify and set the context in an **outer layer** outside the transactional method, then invoke the transactional bean through its Spring proxy.

### 8.2. Do Not Switch Tenants Mid-Transaction

An `EntityManager` already bound to tenant A should not continue being used after `ThreadLocal` changes to tenant B. Session identity, first-level cache, and connection routing do not mutate dynamically along with a thread variable.

Rule:

> **Each unit of work/transaction/session has one immutable tenant identity.**

If two organizations must be processed, split them into two independent transactions/sessions—and do not treat those two operations as a single ACID transaction if they actually reside in different DBs/schemas.

## 9. Hibernate Multi-Tenancy: Three Data Separation Patterns

| Model | Where does data live? | Selection mechanism |
| --- | --- | --- |
| Shared table, discriminator | Same table, each row has `organization_id` | Tenant predicate/filter/`@TenantId`/RLS |
| Schema per organization | Same DB, different schemas | Tenant routing/connection schema |
| Database per organization | Separate databases or pools | Tenant identifier → datasource/connection |

Each model carries its own isolation responsibilities.

### 9.1. Shared Table

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    organization_id VARCHAR(64) NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(19,2) NOT NULL
);
~~~

Queries require scoping:

~~~sql
SELECT id, status, total_amount
FROM purchase_orders
WHERE organization_id = :organizationId
  AND id = :orderId;
~~~

If code omits the predicate in a native query, data can leak. ORM-enforced tenancy where suitable, database RLS, and defensive tests are needed.

### 9.2. Schema per Organization

~~~text
DB cluster
    tenant_a.purchase_orders
    tenant_b.purchase_orders
    tenant_c.purchase_orders
~~~

Hibernate selects the corresponding tenant/schema when opening/acquiring a connection. Changing `search_path`/schema on a connection **must be reset** when returning the connection to the pool, preventing a subsequent worker from reading the wrong schema.

### 9.3. Database per Organization

~~~text
org-A → DataSource A
org-B → DataSource B
org-C → DataSource C
~~~

Physical isolation can be stronger, but operational, migration, connection pool, and cross-tenant reporting costs are higher. The resolver must still be controlled by authorization.

### 9.4. Tenant Isolation Does Not Solve Authorization by Itself

Even if `org-A` and `org-B` are in separate DBs, a user without `org-B` permissions can still access it if the resolver trusts raw headers. **Authorization before routing** is mandatory.

## 10. Hibernate's `CurrentTenantIdentifierResolver`

Hibernate provides an integration point to determine the tenant identifier for the current session. An illustrative implementation on Hibernate versions supporting the generic interface:

~~~java
import org.hibernate.context.spi.CurrentTenantIdentifierResolver;

public final class OrganizationTenantResolver
        implements CurrentTenantIdentifierResolver<String> {

    @Override
    public String resolveCurrentTenantIdentifier() {
        return OrganizationContextHolder
            .require()
            .organizationId();
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
~~~

Package names/signatures and configuration integration depend on the Hibernate version. Example property:

~~~properties
hibernate.tenant_identifier_resolver=com.example.tenant.OrganizationTenantResolver
~~~

Some applications provide the resolver as a bean/instance via Hibernate properties instead of a class name. Check the exact Spring Boot/Hibernate bootstrapping behavior.

### 10.1. What Is `validateExistingCurrentSessions()` For?

It helps verify which tenant an existing current session is attached to in situations where Hibernate uses current-session validation. It does **not**:

- Verify membership automatically.
- Derive a tenant from an HTTP header.
- Guarantee every repository/native SQL includes a tenant predicate.
- Allow safely changing the tenant on an already open Session.

### 10.2. Do Not Return a Default Tenant When Context Is Missing

A resolver for tenant-scoped workloads should **fail closed** when context is missing. If the application has a global administration workload, use a dedicated transaction/session/connection path with explicit permissions; do not unconditionally return `"master"` as a fallback.

### 10.3. Bootstrapping and Schema Metadata

Hibernate may request a connection to read metadata before an HTTP organization exists. The multi-tenant connection provider mechanism includes the concept of `getAnyConnection()` for bootstrap, distinct from choosing a tenant for a user operation. Do not conflate a "bootstrap connection" with a default tenant usable by any request missing context.

## 11. `MultiTenantConnectionProvider`

For schema-per-tenant or database-per-tenant, Hibernate has the `MultiTenantConnectionProvider<T>` SPI in corresponding versions, typically featuring these operations:

~~~java
Connection getAnyConnection() throws SQLException;

void releaseAnyConnection(Connection connection)
    throws SQLException;

Connection getConnection(String tenantIdentifier)
    throws SQLException;

void releaseConnection(
    String tenantIdentifier,
    Connection connection
) throws SQLException;
~~~

These are **abbreviated signatures to explain the mechanism**, not a complete implementation of the interface across all Hibernate versions.

### 11.1. Safe Routing Mechanism

~~~text
Verified OrganizationContext
    ↓
organizationId = org-A
    ↓
Server-side route catalog:
    org-A → db-cluster-2 / schema tenant_a
    ↓
Hibernate MultiTenantConnectionProvider
    ↓
Connection with proper isolation for org-A
~~~

The route catalog must be server-controlled; never concatenate a raw organization ID into SQL:

~~~java
connection.createStatement()
    .execute("SET search_path TO " + requestedOrg);
~~~

This snippet is dangerous without proper identifier allowlisting/mapping, and also suffers from pool state issues.

### 11.2. Resetting Connection State

If the provider calls `Connection.setSchema(...)` or SQL `SET search_path`, ensure:

- Connections are released to the pool only after state is safely restored.
- Transactions, schemas, and session variables do not leak across tenants.
- Error paths also clean up.
- Connections are returned to the right pool.
- A tenant A connection is never shared concurrently with tenant B.

A connection pool can retain session-level state longer than a single request. **Cleanup is an isolation requirement**, not mere hygiene.

### 11.3. A Tenant May Have Multiple Physical Routes Over Time

Organization `org-A` may move databases during a migration. Map through a stable tenant catalog with versioning/operational controls. Retry jobs should look up the current route safely rather than hardcoding a database server inside stale messages.

## 12. Hibernate `@TenantId` and Discriminator Tenancy

Modern Hibernate versions support `@TenantId` for partition/discriminator multi-tenancy:

~~~java
import org.hibernate.annotations.TenantId;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @TenantId
    @Column(name = "organization_id", nullable = false)
    private String organizationId;

    private String status;
}
~~~

This is a **Hibernate-specific** example, not a standard JPA annotation. Automatic field population/filtering, applicability to queries/DML, and limitations must be verified on the actual Hibernate version and dialect.

### 12.1. Do Not Treat `@TenantId` as Authorization

A tenant field/predicate can restrict data by tenant identifier, but **who is allowed to select that identifier** remains an application security responsibility.

### 12.2. Do Not Mix Multiple Isolation Techniques Without a Contract

A system that manually adds `organization_id` in HQL, uses Hibernate `@TenantId`, enables a custom filter, and applies DB RLS can end up with unsynchronized context values.

Defense in depth is good when every layer uses the **same verified organization**, but consistency must be tested and each layer's responsibility must be clear.

### 12.3. Native Queries and Bulk Operations

Do not assume every native SQL or bulk HQL/JPQL query will automatically be rewritten to add an org predicate by all multitenancy mechanisms. Any raw SQL targeting a shared table must be reviewed and cross-tenant tested.

## 13. Shared-Table Multitenancy: Avoid Relying on Developers Remembering `WHERE`

An anti-pattern:

~~~java
Optional<Order> findById(Long id);
~~~

on a shared table: if `id` is system-wide unique, the method can retrieve an Order from another org if the caller knows the ID. If ID is only unique within an org, the query is not even uniquely identifying.

Safer approach:

~~~java
Optional<Order> findByOrganizationIdAndId(
    String organizationId, Long id
);
~~~

Combined with other protections like DB RLS, constraints, and tests. Also consider:

~~~sql
CREATE INDEX idx_orders_org_status_created
ON purchase_orders (
    organization_id,
    status,
    created_at DESC,
    id DESC
);
~~~

### 13.1. Unique Constraints Must Include the Organization

If a business key is only unique within one org:

~~~sql
ALTER TABLE purchase_orders
ADD CONSTRAINT uk_orders_org_external
UNIQUE (organization_id, external_order_id);
~~~

Do not accidentally define `UNIQUE(external_order_id)` and block different organizations from using the same external order code.

### 13.2. Composite Foreign Keys Prevent Cross-Tenant Links

Suppose `OrderLine` has `organization_id` and `order_id`. An FK on `order_id` alone could allow a child of `org-B` to reference a parent of `org-A` in certain ID designs.

A DB design can use:

~~~sql
ALTER TABLE purchase_orders
ADD CONSTRAINT uk_orders_org_id
UNIQUE (organization_id, id);

ALTER TABLE order_lines
ADD CONSTRAINT fk_line_order_same_org
FOREIGN KEY (organization_id, order_id)
REFERENCES purchase_orders (organization_id, id);
~~~

DB constraints catch cross-tenant references even when the ORM/application has a bug.

### 13.3. Do Not Let Clients Set `entity.organizationId`

In a create API, the server populates `orgId` from the verified context. Never accept it directly from the request body without verification.

~~~java
Order entity = new Order(
    orgContext.organizationId(),
    request.externalOrderId(),
    request.totalAmount()
);
~~~

## 14. PostgreSQL Row-Level Security as Additional Defense

In a shared-table architecture, PostgreSQL RLS helps the DB enforce per-organization policies:

~~~sql
ALTER TABLE purchase_orders
ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_org_isolation
ON purchase_orders
USING (
    organization_id =
        current_setting('app.organization_id', true)
)
WITH CHECK (
    organization_id =
        current_setting('app.organization_id', true)
);
~~~

This example uses `organization_id VARCHAR`. When the setting is absent, comparison with `NULL` evaluates to false/null rather than `TRUE`, failing closed for roles subject to RLS.

### 14.1. Settings Must Be Bound to the Right Connection/Transaction

PostgreSQL example:

~~~sql
SELECT set_config(
    'app.organization_id',
    :organizationId,
    true
);
~~~

The third argument `true` makes it transaction-local. It must be set within the **exact transaction/connection** executing the tenant-bound SQL.

If set after a query has run or on a different connection, RLS may not behave as expected.

### 14.2. RLS Does Not Replace Authorization

The DB only knows the setting value passed to it; the application must verify the user is authorized to select the organization before setting it. The DB role used by the application must be configured appropriately without unintended RLS-bypass privileges.

### 14.3. Transaction-Local Reduces Pool State Leak Risk

Session-level `SET` persisting beyond a request can leak via connection pools. Transaction-local settings narrow the scope, though pooling modes, transaction managers, and connection lifecycles must still be checked.

### 14.4. `FORCE ROW LEVEL SECURITY` and Privileges

PostgreSQL table owners and privileged roles may not be bound by policies like normal roles. For strong isolation, check `FORCE ROW LEVEL SECURITY`, privileges, and role design against PostgreSQL documentation for your version. Do not simply write a policy and assume every DB user is restricted.

## 15. Spring Transaction Boundaries and Context Setup Ordering

A common mistake:

~~~java
@Service
public class ImportService {

    @Transactional
    public void importFor(String organizationId) {
        OrganizationContextHolder.set(
            new OrganizationContext(
                organizationId, "system", null
            )
        );
        // Too late if the Session is already bound to another tenant.
    }
}
~~~

With proxy-based Spring transactions, the transaction interceptor runs **before the method body starts**. A Hibernate Session/connection may already be created or bound to a tenant identifier at that moment.

### 15.1. Safe Pattern: Outer Coordinator and Inner Transaction Bean

~~~java
@Service
public class ImportCoordinator {

    private final ImportWriter writer;
    private final OrganizationSelectionService selector;

    public ImportCoordinator(
            ImportWriter writer,
            OrganizationSelectionService selector) {
        this.writer = writer;
        this.selector = selector;
    }

    public void importFor(
            String actorId,
            String requestedOrg,
            List<ImportRecord> records) {

        OrganizationContext verified = selector.select(
            actorId,
            requestedOrg,
            null
        );

        OrganizationContextHolder.runWith(
            verified,
            () -> writer.write(records)
        );
    }
}
~~~

~~~java
@Service
public class ImportWriter {

    private final EntityManager em;

    public ImportWriter(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void write(List<ImportRecord> records) {
        for (ImportRecord item : records) {
            em.persist(ImportedOrder.from(
                OrganizationContextHolder.require()
                    .organizationId(),
                item
            ));
        }
    }
}
~~~

`ImportWriter.write()` is called **through the Spring bean proxy** after the context has been established.

### 15.2. Do Not Call Transactional Methods via `this`

~~~java
public void run() {
    write(); // self-invocation; @Transactional may be bypassed.
}

@Transactional
public void write() {
    // ...
}
~~~

Split into separate beans as shown, or use `TransactionTemplate` for programmatic transactions. If the outer method already has a transaction, an inner self-call may execute inside the outer transaction **without applying its own propagation settings**.

### 15.3. Do Not Process Multiple Orgs in One `EntityManager`

A coordinator can iterate:

~~~java
for (String orgId : organizations) {
    OrganizationContextHolder.runWith(
        verifiedContextFor(orgId),
        () -> writer.writeBatchForCurrentOrg()
    );
}
~~~

Each `writer.writeBatchForCurrentOrg()` must cross a boundary that creates the appropriate transaction/session. Never wrap the entire loop in one outer `@Transactional` while swapping org contexts on each iteration.

## 16. Why Is `@RequestScope` Not Enough for Background Jobs?

Spring provides `@RequestScope` beans that can access current HTTP request information during a Servlet request.

However:

- `@Async` may run on a different thread after the HTTP response.
- Scheduled jobs have no HTTP request.
- Kafka/RabbitMQ consumers have no request scope.
- Command-line imports have no web context.
- Messages may be processed hours later.
- Retries may run on a different instance.

Therefore, do not define tenant resolution **solely** as:

~~~java
RequestContextHolder.currentRequestAttributes()
~~~

and assume all execution paths have an HTTP context.

### 16.1. Separate Resolvers by Entry Point

A design:

~~~text
HTTP request
    -> OrganizationSelectionService.select(user, requestedOrg)

Scheduled job
    -> OrganizationServiceAccountPolicy.select(job, configuredOrg)

Message consumer
    -> OrganizationMessageValidator.select(message, consumerIdentity)

Test/CLI
    -> Explicit test/system organization context
~~~

Different sources, yet all produce a verified context before entering a tenant-scoped transaction.

## 17. `@Async` and the `ThreadLocal` Non-Propagation Problem

Flawed expectation:

~~~java
@Service
public class ExportService {

    private final AsyncExportWorker worker;

    public void requestExport() {
        // Request thread has OrganizationContext org-A.
        worker.exportAsync();
    }
}
~~~

~~~java
@Service
public class AsyncExportWorker {

    @Async
    public void exportAsync() {
        OrganizationContext org =
            OrganizationContextHolder.require();
        // Usually fails: worker thread has no context.
    }
}
~~~

`@Async` shifts execution onto an executor thread. The request thread's `ThreadLocal` **does not automatically propagate there**.

### 17.1. Preferred Solution: Pass Explicit Context/Organization ID

~~~java
@Service
public class ExportService {

    private final AsyncExportWorker worker;

    public void requestExport() {
        OrganizationContext org =
            OrganizationContextHolder.require();

        worker.exportAsync(
            new ExportCommand(
                org.organizationId(),
                org.actorId(),
                org.correlationId()
            )
        );
    }
}
~~~

~~~java
public record ExportCommand(
    String organizationId,
    String requestedBy,
    String correlationId
) {}
~~~

However, **passing an ID does not automatically verify authorization** for the worker. If the task runs within the same trust boundary, it can use the verified context from the request; for long-lived jobs or when permissions can change over time, the worker must re-verify policy before executing.

### 17.2. Separate Async Entry Point and Transactional Worker

~~~java
@Service
public class AsyncExportWorker {

    private final OrganizationJobPolicy jobPolicy;
    private final ExportTransactionService transactionService;

    @Async("tenantExecutor")
    public void exportAsync(ExportCommand command) {
        OrganizationContext verified =
            jobPolicy.verifyForExecution(command);

        OrganizationContextHolder.runWith(
            verified,
            () -> transactionService.exportData(command)
        );
    }
}
~~~

~~~java
@Service
public class ExportTransactionService {

    @Transactional(readOnly = true)
    public void exportData(ExportCommand command) {
        // Hibernate Session is created within the verified context.
    }
}
~~~

This is a skeleton; `verifyForExecution()` must authenticate the actor/service identity and permissions on the org at execution time per business policy.

Key point: **set the context before calling the transactional method on another bean**, never after the transaction has started.

## 18. `TaskDecorator` for Propagating Context Through an Executor

When you want to automatically propagate organization context inside a controlled internal executor, Spring provides `TaskDecorator`.

~~~java
import org.springframework.core.task.TaskDecorator;

public final class OrganizationTaskDecorator
        implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable task) {

        // Capture on the thread submitting the task.
        OrganizationContext captured =
            OrganizationContextHolder.currentOrNull();

        return () -> {
            OrganizationContext previous =
                OrganizationContextHolder.currentOrNull();

            try {
                if (captured == null) {
                    OrganizationContextHolder.clear();
                } else {
                    OrganizationContextHolder.set(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    OrganizationContextHolder.clear();
                } else {
                    OrganizationContextHolder.set(previous);
                }
            }
        };
    }
}
~~~

Registering the executor:

~~~java
@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean("tenantExecutor")
    public ThreadPoolTaskExecutor tenantExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(
            new OrganizationTaskDecorator()
        );
        executor.initialize();
        return executor;
    }
}
~~~

### 18.1. Why Capture at Submit Time Instead of Execution Time?

When a task is submitted:

~~~text
Request thread: org-A
  -> executor.submit(task)
  -> request finishes, context is cleared
  -> worker executes 2 seconds later
~~~

If the worker tried to read the request thread's context at execution time, the context would already be gone. The decorator captures an **immutable snapshot** at submit time and installs it on the worker before running.

### 18.2. The Decorator Must Clean Up Even If the Task Fails

If the task throws an exception, `finally` must still restore/remove the context. Otherwise, the pool worker could carry `org-A` into the next task for `org-B`.

### 18.3. What Should Happen When `captured == null`?

The example decorator clears the context before running a task without a tenant. This prevents accidentally inheriting a stale tenant. However, a tenant-bound task should **fail closed** when entering the service/tenant resolver due to missing context, rather than applying a fallback.

### 18.4. `TaskDecorator` Does Not Cover All Async Paths

If code uses:

~~~java
CompletableFuture.runAsync(task);
~~~

without passing Spring's executor, it may run on the common pool and **bypass `TaskDecorator`**. The same applies to libraries that manage their own threads.

Use an explicit executor:

~~~java
CompletableFuture.runAsync(
    task,
    tenantExecutor
);
~~~

or an explicit context wrapper, and never assume every queue/scheduler applies the same decorator.

### 18.5. Caution When Propagating the Entire `SecurityContext`

Spring Security provides wrappers/delegating executors to propagate `SecurityContext`. However, **propagating `SecurityContext` does not automatically propagate `OrganizationContext`** if the app stores it separately.

Conversely, copying full authentication/session objects into long-lived jobs can increase token expiry/leakage risks. For durable tasks, storing stable actor/org IDs and re-verifying permissions is generally easier to control.

## 19. `TaskDecorator` Does Not Replace Authorization

The decorator captures data from the submitting thread. If the submitter set a spoofed org or had permissions revoked before the task runs, the decorator still forwards that data.

Distinguish two task categories:

- **Short-lived trusted in-process task:** capture verified context and use immediately within allowed boundaries and policies.
- **Durable/security-sensitive task:** store org ID and actor identity in the job record, and have the worker re-verify permissions before processing.

Context propagation is a **transport technique**, not an authorization grant.

## 20. `@Scheduled` Has No HTTP Organization

Example:

~~~java
@Scheduled(cron = "0 0 2 * * *")
public void nightlyAggregation() {
    // No HTTP user request header or principal.
}
~~~

You must decide whether the scheduler processes:

1. A specific organization configured server-side.
2. All active organizations.
3. A partition of organizations claimed by a worker.
4. A system-level report with separately authorized aggregated data.

### 20.1. Iterating Organizations with Separate Transactions

~~~java
@Component
public class AggregationScheduler {

    private final OrganizationCatalog catalog;
    private final OrganizationJobPolicy policy;
    private final AggregationWorker worker;

    @Scheduled(cron = "0 0 2 * * *")
    public void run() {
        for (String orgId : catalog.activeOrganizationIds()) {
            OrganizationContext verified =
                policy.contextForSystemJob(
                    "nightly-aggregation",
                    orgId
                );

            OrganizationContextHolder.runWith(
                verified,
                () -> worker.aggregateOneOrganization()
            );
        }
    }
}
~~~

~~~java
@Service
public class AggregationWorker {

    @Transactional
    public void aggregateOneOrganization() {
        // Read/write data for the current organization.
    }
}
~~~

This diagram works only if `worker` is an independent bean proxy and the scheduler has no outer transaction wrapping the entire loop.

### 20.2. Do Not Use a Root Tenant to Process Everything

A service account allowed to process all organizations **does not mean** queries should open a "root tenant" and disable filtering. Iterating per verified organization and recording per-org metrics is usually safer and easier to reconcile.

### 20.3. Schedulers Need Idempotency and Checkpoints

If the job fails after `org-A` and before `org-B`, the rerun needs to know where it left off. Use a job ID, per-org checkpoints, uniqueness, and retry policies; correct context propagation alone does not guarantee exactly-once processing.

## 21. Spring Batch: `JobParameters` and `StepExecutionContext`

With Spring Batch, the organization can be carried via:

- `JobParameters` (e.g., `organizationId`).
- `StepExecutionContext`.
- `ItemReader`/`ItemProcessor`/`ItemWriter` scope.
- Partition metadata for multi-org processing.

Conceptual example:

~~~text
Job: import-orders
JobParameters:
    organizationId = org-A
    sourceFileId = file-100
    importRunId = run-2026-11-15-01

Step:
    verify org-A
    -> install context
    -> open tenant-scoped transaction
    -> read/process/write
    -> cleanup
~~~

### 21.1. `JobParameters` Are Data, Not Permission

Someone could launch a job with `organizationId=org-B`. The job launcher/worker must verify the initiating actor/service account's permissions at the trust boundary.

### 21.2. Chunk Transactions and Tenant Context

In Spring Batch, a chunk transaction may start **before** `ItemReader` or `ItemWriter` runs, depending on the step pipeline. If the context is only set inside `ItemWriter.write()`, it may be too late for the tenant resolver.

Set the org **before chunk transaction/session acquisition**, such as through a designed and tested partition worker entrypoint or step-scoped orchestration, not only inside a writer callback.

### 21.3. Multi-Threaded/Partitioned Steps

Each partition/worker must have its own immutable org identity. Never rely on a `ThreadLocal` set on the scheduler thread and assume all partition workers see it.

### 21.4. Restart/Retry

Spring Batch restarts may run workers on different threads or processes. Context living only in RAM is insufficient; the org ID must live in **durable job/partition metadata** and be re-verified/re-installed on restart.

## 22. Message Queue/Kafka: Context Must Travel in the Envelope

An HTTP request producing an asynchronous command:

~~~json
{
  "messageId": "msg-9001",
  "organizationId": "org-A",
  "actorId": "user-17",
  "action": "GENERATE_INVOICE",
  "invoiceId": 123,
  "correlationId": "trace-7788"
}
~~~

A message may arrive hours later on another JVM; the HTTP `ThreadLocal` does not exist. Therefore, **pass the required identifiers in the message envelope**.

### 22.1. Do Not Treat `organizationId` in a Message as Unconditionally Trusted

The consumer must:

- Authenticate the producer/service identity or ensure the topic/queue only accepts messages from authorized sources.
- Validate the message schema/version.
- Verify the organization exists, is active, and the actor/job has the corresponding permission.
- Verify the `invoiceId` resource belongs to that org.
- Establish the context before opening the persistence transaction.
- Clean up the context after processing, even if the message fails.

### 22.2. Message Headers or Payload?

Either can hold the organization ID. What matters is a consistent contract and integrity protection. For headers:

~~~text
x-organization-id: org-A
x-correlation-id: trace-7788
x-message-version: 1
~~~

Do not trust headers from unauthenticated sources; the consumer must still validate them. Message headers can be forged if broker ACLs or producer authentication lack controls.

### 22.3. Consumer Entry Point Calling a Transaction Bean

~~~java
@Component
public class InvoiceMessageListener {

    private final OrganizationMessagePolicy policy;
    private final InvoiceTransactionWorker worker;

    public InvoiceMessageListener(
            OrganizationMessagePolicy policy,
            InvoiceTransactionWorker worker) {
        this.policy = policy;
        this.worker = worker;
    }

    @KafkaListener(topics = "invoice-commands")
    public void onMessage(InvoiceCommand command) {
        OrganizationContext verified =
            policy.verifyForProcessing(command);

        OrganizationContextHolder.runWith(
            verified,
            () -> worker.process(command)
        );
    }
}
~~~

~~~java
@Service
public class InvoiceTransactionWorker {

    @Transactional
    public void process(InvoiceCommand command) {
        // Hibernate tenant context is already ready.
        // Verify resource tenant ownership and idempotency.
    }
}
~~~

`InvoiceCommand` and `OrganizationMessagePolicy` are illustrative abstractions; the application must implement serialization, authentication, and retry/dead-letter policies.

### 22.4. `@Transactional` Directly on a Listener Can Have Wrong Ordering

If the Spring interceptor opens a transaction before the body of `onMessage()` calls `OrganizationContextHolder.set()`, Hibernate may resolve the tenant too early.

Separating the context-selection entry point from the transactional worker is safer and easier to test.

### 22.5. Retry and Redelivery

Brokers typically offer at-least-once processing; if a consumer commits to the DB and crashes before acking, the message can be redelivered. Use an idempotency key scoped by **organization + message ID/business key**:

~~~sql
CREATE TABLE processed_messages (
    organization_id VARCHAR(64) NOT NULL,
    message_id VARCHAR(150) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (organization_id, message_id)
);
~~~

The dedup record and business update should be written in the same transaction when using the same DB.

## 23. Context Across Downstream HTTP/gRPC

Service A calls Service B:

~~~text
A: verified user-17 / org-A
    ↓ HTTP/gRPC
B: receives request selecting org-A
    ↓ authenticate service/user context
B: authorize org-A
    ↓
B: set verified organization context
~~~

Do not treat `X-Organization-Id` forwarded by A as proof of authorization for B. Service B must authenticate the producer via mTLS/JWT/service token or an equivalent mechanism and enforce its own policy.

### 23.1. Trusted Delegation vs. Impersonation

A backend service may call on behalf of a user. Distinguish:

- `actorId`: the original requester.
- `serviceIdentity`: the service actually sending the request.
- `organizationId`: the data scope.
- `delegationScope`: which permissions are allowed to be forwarded.
- `correlationId`: trace.

Do not let service B infer all of a user's permissions solely from an `actorId` header string.

### 23.2. Correlation ID Is Not a Security Credential

`X-Correlation-Id` is useful for logging/tracing. Clients may send this value; bound its length/format and never treat it as proof of permission or use it directly as an SQL identifier.

### 23.3. Retries and Timeouts

A downstream call may time out after B has already committed. If A retries, B needs an organization-scoped idempotency key. Correct context alone does not solve commit-unknown/exactly-once semantics.

## 24. Reactor and WebFlux: `ThreadLocal` Does Not Follow Logical Requests

In reactive applications, processing can hop across threads between operators:

~~~text
HTTP request on thread-1
    -> publishOn thread-8
    -> flatMap on thread-12
    -> database client on thread-4
~~~

`ThreadLocal` is not a reliable context carrier for a **logical reactive flow** because one flow can switch threads, and one thread can run multiple flows.

### 24.1. Reactor Context

Conceptual example:

~~~java
public static final String ORG_CONTEXT_KEY =
    "verifiedOrganizationContext";

Mono<OrderView> viewOrder(Long orderId) {
    return Mono.deferContextual(contextView -> {
        OrganizationContext org =
            contextView.get(ORG_CONTEXT_KEY);

        return reactiveOrderService.findByOrganizationAndId(
            org.organizationId(),
            orderId
        );
    });
}
~~~

The entry point attaches the context after authorization:

~~~java
return viewOrder(orderId)
    .contextWrite(ctx ->
        ctx.put(ORG_CONTEXT_KEY, verifiedOrg)
    );
~~~

Reactor Context attaches to the subscriber chain, not a global `ThreadLocal`.

### 24.2. What If Calling Blocking Hibernate/JPA in WebFlux?

Traditional Hibernate ORM/JPA is blocking and uses thread-bound transactions/sessions depending on the implementation. Never run blocking database calls directly on the event loop. If you need to bridge to a blocking executor, perform an **explicit context handoff** and set the tenant context before starting the blocking worker's transaction.

Do not assume Reactor Context is automatically visible inside a `ThreadLocal`-based Hibernate `CurrentTenantIdentifierResolver`.

### 24.3. Reactive Transactions Differ from Imperative Transactions

Spring reactive transactions normally use Reactor context rather than JDBC/JPA `ThreadLocal` transactions. Do not copy `@Transactional` from an imperative service into a reactive chain expecting the transaction manager and resources to behave identically.

With Spring Data R2DBC/reactive stacks, use the reactive stack's transaction manager/context propagation rather than treating a Hibernate Session as a reactive resource.

### 24.4. Micrometer Context Propagation

Some Spring/Micrometer versions offer propagation mechanisms across thread boundaries that can bridge `ThreadLocal` and Reactor Context by configuration. This is **infrastructure requiring accessor registration and scope evaluation**; do not assume by default that it propagates organization context or enforces authorization.

## 25. Virtual Threads and `ScopedValue`

In modern Java, virtual threads help blocking workloads, but they do not eliminate the need for proper tenant context.

- `ThreadLocal` remains per-thread state, not context automatically propagated across all executors/tasks.
- Thread-per-task differs from pooled threads regarding reuse, yet tenant identity must still be explicitly established.
- `ScopedValue` in supporting Java versions can be a way to pass structured immutable context, though API/version/structured concurrency policies must be verified.

Regardless of the mechanism, **context must exist before Hibernate resolves the tenant** and is never automatically authorized merely because an ID was passed.

## 26. Current Organization and Cache

A common bug outside SQL: cache keys omitting the organization.

~~~java
@Cacheable("orders")
public OrderView getOrder(Long orderId) {
    // ...
}
~~~

If `org-A` and `org-B` both have `orderId=123`, a cache keyed only by `123` can return `org-A`'s `OrderView` to `org-B`.

### 26.1. Cache Keys Must Be Tenant-Scoped

~~~java
@Cacheable(
    cacheNames = "orders",
    key = "T(com.example.tenant.OrganizationContextHolder)" +
          ".require().organizationId() + ':' + #orderId"
)
public OrderView getOrder(Long orderId) {
    // ...
}
~~~

This SpEL snippet is illustrative; real projects should use typed cache keys or key generators instead of ad-hoc string concatenation, handling escaping/collisions and testing context availability.

A good logical key:

~~~text
(organizationId, resourceType, resourceId, filterVersion)
~~~

### 26.2. Hibernate Second-Level Cache

When using properly configured Hibernate multi-tenancy, the provider includes tenant-aware cache key mechanisms depending on the feature/version. Still, custom application caches, Redis keys, HTTP caches, and CDNs require explicit scoping.

Never conclude "because Hibernate tenant resolver exists, all caches are automatically safe."

### 26.3. Cache Invalidation Also Needs Org Scope

When updating Order 123 of `org-A`, do not accidentally evict or update `org-B`'s cache entry. Key strategies and invalidation events must carry the same tenant identity.

## 27. Organization and Optimistic Locking

`@Version` protects against concurrent modification of a row/entity:

~~~java
@Version
private long version;
~~~

It does not replace tenant isolation. Two tenants may have identical IDs and versions yet entirely different data.

With shared tables:

~~~sql
UPDATE purchase_orders
SET status = :status,
    version = version + 1
WHERE organization_id = :orgId
  AND id = :id
  AND version = :expectedVersion;
~~~

Without the `organization_id` predicate, `@Version` does not prevent updating the wrong organization.

### 27.1. Row Count = 0

Could mean:

- The row does not exist in the tenant.
- The user lacks access.
- The version is stale.
- A business filter condition did not match.

The API must not reveal another tenant's data in error messages. Return 404 or 409 per policy without exposing out-of-scope resource existence.

## 28. Organization and Native/Bulk SQL

Every native query on a shared table must account for the tenant:

~~~sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE organization_id = :organizationId
  AND status = 'EXPIRED';
~~~

Unsafe:

~~~sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE status = 'EXPIRED';
~~~

### 28.1. Bulk HQL/JPA Bypasses Certain Lifecycles/Filters

Bulk operations have different semantics from entity dirty checking. Some hooks, callbacks, Envers audits, and ORM-level filters may not apply as expected depending on the mechanism/version.

In multi-tenancy, bulk operations must have explicit tenant predicates and be tested against a real DB, or be backed by RLS/ORM tenancy enforcement with full understanding.

### 28.2. Raw JDBC Does Not Know About ORM `ThreadLocal`

A `JdbcTemplate` using a connection directly does not automatically consult Hibernate's `CurrentTenantIdentifierResolver` in all configurations. Route the `DataSource` properly or bind the corresponding tenant predicate/RLS setting.

### 28.3. Native SQL and Schema Names

If using schema-per-tenant, never concatenate raw headers into SQL identifiers. Bind parameters cannot replace identifiers in many SQL dialects; use a server-side allowlist/schema route or safe driver `setSchema()` with cleanup.

## 29. Idempotency Must Be Organization-Scoped

If both `org-A` and `org-B` send event `payment-100`, a dedup key of `payment-100` alone will make one org be falsely treated as a duplicate of the other.

Use:

~~~sql
CREATE TABLE idempotent_operations (
    organization_id VARCHAR(64) NOT NULL,
    operation_key VARCHAR(150) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    result_reference VARCHAR(150),
    PRIMARY KEY (organization_id, operation_key)
);
~~~

On retry, check the key, payload/version, and business outcome within the same tenant.

### 29.1. Do Not Treat a Duplicate Key with a Different Payload as Success

If `org-A` sends operation key X first with `amount=100` and second with `amount=200`, that may be a conflict, not the same command. Compare payload hashes/versions according to business policy.

### 29.2. Transactions and Message Acks

A consumer may commit to the DB and crash before the broker ack, causing redelivery. A per-org unique idempotency key detects already-processed messages, though transaction boundaries/outbox are needed if there are other side effects.

## 30. Tenant-Scoped Logging and Tracing

Context can supply:

~~~text
organizationId = org-A
actorId        = user-17
correlationId  = trace-7788
jobId          = import-2026-11
~~~

Illustrative structured log:

~~~json
{
  "event": "order_import_completed",
  "organizationId": "org-A",
  "actorId": "system:import-worker",
  "correlationId": "trace-7788",
  "jobId": "import-2026-11",
  "recordCount": 500,
  "durationMs": 180
}
~~~

### 30.1. MDC Also Usually Relies on `ThreadLocal`

If using SLF4J MDC, propagate and clean it up just like organization context. Do not assume MDC and Hibernate's tenant resolver are always synchronized simply because both contain `tenantId`.

### 30.2. Do Not Log Secrets or Raw Tokens

Tenant IDs are usually not secrets, but actor metadata, resource IDs, headers, and correlation data may carry privacy requirements. Avoid logging JWTs, raw authentication headers, or sensitive payloads.

### 30.3. High-Cardinality Metrics

With 100,000 organizations, attaching `organizationId` to every Prometheus metric label can cause cardinality explosion. Use per-org logs/traces alongside metrics aggregated by tier/region, or controlled tenant-specific monitoring.

## 31. Switching Organizations Within the Same HTTP Session

UIs often feature a "Switch organization" option. A new request selects `org-B` instead of `org-A`.

### 31.1. Never Change a Running Context

While request A is processing a transaction for `org-A`, a user switching orgs in another browser tab must not switch transaction A to `org-B` mid-flight.

Each request/task must retain an immutable verified organization identity for its processing scope.

### 31.2. Caches, Pagination Cursors, and Links Must Be Properly Scoped

If a user is browsing orders in `org-A` with a pagination cursor and switches to `org-B`, the old cursor must be rejected or reset. Cursors can be bound to the org ID/filter fingerprint and signed; never use an `org-A` cursor to seek `org-B` data.

### 31.3. Multi-Tab Browsers

If the active organization is stored in a server-side session and the user opens two tabs in two organizations, a global "current org in session" causes races. A safer option is passing the selected org per request via controlled URL/header/token and verifying it per request.

Do not use mutable session-global selection without understanding multi-tab concurrency and UX.

## 32. Cross-Organization Operations and Super-Admin

Some valid use cases span multiple organizations:

- Consolidated billing.
- Platform administration.
- Migrating an organization to another DB.
- Cross-org aggregate analytics.
- Consented cross-org data transfers.

This is not a reason for every request missing context to default to "super-admin."

### 32.1. Define a Dedicated Operational Path

Example:

~~~text
PlatformAdminService
  -> verify dedicated platform permission
  -> enumerate permitted organizations
  -> for each org:
         create verified org context
         open corresponding tenant transaction/session
         process item
~~~

### 32.2. One Transaction Is Not Automatically Atomic Across Multiple Databases

If `org-A` and `org-B` live in different DBs, two local JPA transactions do not become a distributed ACID transaction simply by annotating the coordinator with `@Transactional`.

When transferring data across organizations, use sagas, outbox, idempotent commands, or deliberate distributed transaction coordination. Document partial failure and recovery policies clearly.

### 32.3. Platform Admin Permissions Must Be Audited

When a privileged operator selects another org, auditing should record the real actor and reason/operation metadata. Never log all operations under `"system"` and lose track of who accessed the data.

## 33. Transaction Context, Flush, and Commit

When org context determines the tenant for Hibernate, still keep separate:

- **Context selection**: which org's data to use.
- **Persistence context**: which managed entities reside in which Session.
- **Transaction boundary**: which changes commit/roll back together.

Calling `em.flush()` only synchronizes SQL with the database within the transaction; it does not commit.

### 33.1. Do Not Change Context After Flush

Suppose:

~~~text
set org-A
begin transaction
persist Order A
flush
set org-B
persist Order B
commit
~~~

This is not a safe way to write to two tenants. The Session/connection may remain bound to `org-A`; changing `ThreadLocal` mid-way can corrupt data or fail. Split into separate transactions.

### 33.2. `OpenEntityManagerInView`

If OSIV is enabled, the `EntityManager` may be opened/bound in the HTTP request outside the business transaction. Ensure the tenant identity is properly established **before the `EntityManager`/`Session` is created or the tenant is resolved** in your integration.

Never rely on OSIV to sustain tenant context across async workers after the HTTP response.

### 33.3. Lazy Loading

An entity loaded under `org-A` should not be passed to a worker operating under `org-B` to traverse a lazy relationship. Beyond thread-safety and detached entity issues, this carries tenant confusion risk. Pass IDs/DTOs and open a fresh Session in the right verified org context.

## 34. Dangerous Bugs and Warning Signs

| Bug | Consequence | Prevention |
| --- | --- | --- |
| Trusting `orgId` header directly | User selects unauthorized tenant | Membership/action authorization |
| Fallback to default tenant | Missing context causes data leak | Fail closed |
| Singleton `currentOrg` | Concurrent requests overwrite each other | Per-task/request context |
| Uncleared `ThreadLocal` | Thread pool reuses old org | `finally` restore/remove |
| Using `InheritableThreadLocal` in pools | Inherits old/wrong org | Explicit handoff/decorator |
| `@Async` without context propagation | Worker lacks tenant | Explicit command/`TaskDecorator` |
| `@Scheduled` reading request scope | No HTTP request exists | System job policy + per-org context |
| Kafka listener sets context after tx | Session tenant resolved too early | Entry point before transactional bean |
| Self-invocation of `@Transactional` | Boundary does not activate | Separate bean proxy/`TransactionTemplate` |
| Switching org in the same Session | Tenant mismatch or wrong DB | Session/transaction per org |
| Shared-table query missing org predicate | Cross-tenant reads/writes | Enforced tenancy/RLS/tests |
| Raw JDBC assuming Hibernate resolver applies | SQL is not tenant-filtered | Separate routing/predicate/RLS |
| Cache key with row ID only | Cross-tenant cached data | Org-qualified key |
| Unique key without org | Collision across tenants | Composite unique constraints |
| FK without org | Cross-tenant association | Composite FK/DB integrity |
| Retry message key without org | Wrong dedup across tenants | Per-org idempotency |
| RLS setting left on pooled connection | Next request SQL uses old org | Transaction-local/reset |
| Unverified actor from message | Principal spoofing | Verify producer/delegation |
| Passing `EntityManager` to async | Not thread-safe / tenant confusion | ID/DTO + separate Session |
| Tests always wrapped in outer tx | Masks tenant initialization bugs | Test real entry points |
| Reusing org context after revocation | Worker operates without permission | Re-authorize durable jobs |
| Logging raw tokens | Credential exposure | Redaction + structured metadata |

## 35. Testing HTTP Multi-Organization

An integration test suite against a real DB should have **at least two organizations** and overlapping business IDs where the schema permits.

### 35.1. Authentication/Authorization Matrix

| Actor | Organization | Role | Action | Expected |
| --- | --- | --- | --- | --- |
| user-1 | org-A | ADMIN | VIEW | Allowed |
| user-1 | org-A | ADMIN | DELETE | Allowed per policy |
| user-1 | org-B | VIEWER | VIEW | Allowed |
| user-1 | org-B | VIEWER | DELETE | Denied |
| user-2 | org-A | No membership | VIEW | Denied |
| anonymous | org-A | — | VIEW | 401 per API |
| service-worker | org-A | Job permission | IMPORT | Allowed per job policy |

Tests must assert **no data from another org is returned**, not only HTTP status codes.

### 35.2. Do Not Trust Raw Headers

Send header `org-B` with a token belonging only to `org-A`. The server must reject before any tenant-bound query runs. Even if the raw header is well-formed, membership validation is mandatory.

### 35.3. Tenant-Safe Search and Sorting

Test repository search, count, pagination, bulk updates, and native SQL. One query returning the right Order by ID does not prove list/search queries filter by org.

### 35.4. Switching Org Between Two Requests

Send two consecutive requests through the same server thread/pool where possible. Results must remain independent; a request missing context must never reuse the previous request's org.

## 36. Testing That Thread Pools Do Not Leak Organizations

An essential test runs multiple sequential tasks on the same executor worker:

~~~java
@Test
void contextIsRestoredAfterTaskFailure() throws Exception {
    ExecutorService delegate =
        Executors.newSingleThreadExecutor();

    try {
        // Test fixture wrapTask is the actual decorator or carrier
        // used by the system.
        Future<?> first = delegate.submit(
            wrapWithOrg("org-A", () -> {
                assertThat(
                    OrganizationContextHolder
                        .require().organizationId()
                ).isEqualTo("org-A");

                throw new IllegalStateException("expected");
            })
        );

        assertThrows(ExecutionException.class, first::get);

        Future<String> second = delegate.submit(
            () -> {
                OrganizationContext current =
                    OrganizationContextHolder.currentOrNull();
                return current == null
                    ? "EMPTY"
                    : current.organizationId();
            }
        );

        assertThat(second.get()).isEqualTo("EMPTY");
    } finally {
        delegate.shutdownNow();
    }
}
~~~

`wrapWithOrg` is a test helper implemented using the real context carrier code. Using raw `ExecutorService` is not required in production; the goal is to force **thread reuse** and verify cleanup when a task throws an exception.

### 36.1. Testing the Real `TaskDecorator` with a Spring Executor

An integration test should submit tasks through the real `tenantExecutor` bean, not just a freshly created executor lacking the decorator. Verify `org-A` and `org-B` are captured at submit time, tasks receive the right org, and context never leaks into a task without an org.

### 36.2. Testing Nested Scopes

~~~java
runWith(orgA, () -> {
    runWith(orgB, () -> {
        assertCurrentOrg("org-B");
    });
    assertCurrentOrg("org-A");
});
~~~

After the outer scope finishes, current must return to its prior value or `null`.

### 36.3. Testing Failures Before `set`

If authorization throws before `set()`, any old context must not remain or be treated as valid. Request filters must clear/restore on every possible error path.

## 37. Testing Hibernate Resolver and Session Affinity

Tests should verify:

1. Verified `org-A` before opening transaction → Hibernate chooses `org-A`.
2. Verified `org-B` → chooses `org-B`.
3. Missing context → fails closed.
4. Opening an `org-A` Session then switching context to `org-B` → disallowed/never reads B via Session A.
5. Returning an `org-A` connection to the pool then running `org-B` → schema/session vars belong to B, no leak from A.
6. Native queries and bulk DML have tenant protection.
7. Rollback and exception paths also reset connections.
8. Membership checks do not depend on an uninitialized tenant resolver.

### 37.1. Schema-per-Tenant Test

Create identical table names with different data:

~~~text
tenant_a.purchase_orders: (id=1, status=PAID)
tenant_b.purchase_orders: (id=1, status=DRAFT)
~~~

Under `org-A` context return `PAID`, under `org-B` return `DRAFT`. If you only test with distinct IDs per tenant, routing bugs can stay hidden.

### 37.2. Database-per-Tenant Test

Use two databases or simulated connection routing schemas to verify datasource selection and pool release on both success and exception paths.

### 37.3. Shared-Table Test

Store `org-A` and `org-B` with the same `externalOrderId`. Query/count/pagination/update/delete must affect only the authorized scope. Use database constraints to prevent cross-tenant FKs.

## 38. Testing Message Consumers, Retries, and Permission Revocation

### 38.1. Message Missing `organizationId`

The consumer must reject/dead-letter per policy, never defaulting to a prior org.

### 38.2. Message Containing an `organizationId` Where the User Lacks Permission

The consumer must verify producer/actor authorization at processing time. Do not open a tenant session just to check permissions when memberships live in the global catalog.

### 38.3. Redelivery

Sending the same `messageId` twice in the same org → business outcome applies according to the idempotency contract. Sending the same `messageId` in two different orgs → must not erroneously deduplicate.

### 38.4. Worker Crash

After DB commit before broker ack, test redelivery to verify the target is not duplicated, audit/outbox remain consistent, and context does not leak.

### 38.5. Membership Revocation

A job scheduled while the actor had `org-A` access runs after access is revoked. Test the policy: whether re-validation occurs at runtime, or the job executes under an authorized, explicitly audited service authority.

## 39. Walkthrough: Building a Request-to-Job Flow

Suppose a user uploads a CSV to import Orders into the current organization.

### Step 1 — Request Resolves the Organization

~~~http
POST /organizations/org-A/order-imports
Authorization: Bearer <verified-token>
Content-Type: text/csv
~~~

Backend:

- Authenticates the actor.
- Checks membership + `IMPORT_ORDERS` permission.
- Verifies path `org-A` matches scope.
- Creates verified `OrganizationContext`.
- Saves job record with `organization_id=org-A`, `requested_by=user-17`, `job_id=...`.
- Returns job ID.

### Step 2 — Durable Job Command

~~~json
{
  "jobId": "import-9001",
  "organizationId": "org-A",
  "requestedBy": "user-17",
  "sourceFileId": "file-500",
  "correlationId": "trace-7788"
}
~~~

The message carries only required IDs/correlation metadata; never pass Hibernate entities/Sessions or raw security credentials.

### Step 3 — Worker Re-Verifies

- Authenticates message producer.
- Loads job record from global job catalog.
- Compares organization ID between the message and job record.
- Verifies the organization is still active.
- Verifies the service account has permission to process.
- Checks user permission if the contract requires re-authorization.
- Builds verified `OrganizationContext` for the job actor.

### Step 4 — One Tenant-Scoped Transaction per Chunk

~~~text
Verified context org-A
  -> ImportChunkWriter bean proxy
     -> @Transactional
        -> Hibernate Session org-A
        -> INSERT Orders org-A
        -> checkpoint/ledger in appropriate DB
     -> commit
  -> cleanup context
~~~

If chunks can run on different threads, each chunk worker must set context before its transaction; never rely on the job coordinator's `ThreadLocal`.

### Step 5 — Retry and Reconciliation

- Idempotency key: `(organizationId, jobId, sourceItemKey)`.
- Batch failure: roll back chunk/transaction.
- Retry in a fresh transaction with re-verified context.
- Commit-unknown: query target by org + business key on a consistent source rather than blind retry.
- Log every job/chunk outcome with org ID.
- Reject a chunk if context is missing or scope mismatches.

### Step 6 — User Views Status

~~~http
GET /organizations/org-A/order-imports/import-9001
~~~

The API checks that the actor has permission to view `org-A`'s job, not just knowledge of `jobId`. If a user requests `org-B`'s URL with `org-A`'s job, return an error per policy without disclosing job details.

## 40. Practice Exercises

### Exercise 1 — Untrusted Header

A user has access to `org-A` but sends `X-Organization-Id: org-B`. What should the backend do before calling the repository? Why can the header not be trusted?

### Exercise 2 — Multi-Membership

A user has `ADMIN` in `org-A` and `VIEWER` in `org-B`. If `org-B` is selected and `DELETE` is called, what should context selection and authorization return?

### Exercise 3 — Fail Closed

Write resolver pseudocode when no organization context is present. Why is falling back to `"default"` dangerous?

### Exercise 4 — `ThreadLocal` Leak

A thread pool has one worker. Request 1 for `org-A` finishes without clearing; Request 2 for `org-B` lacks an org header. Describe the consequence and the fix using `try/finally`.

### Exercise 5 — Self-Invocation

A `@Transactional` method lives in the same class and is called via `this` after changing org context. Why is a new transaction/session not guaranteed? Propose a two-bean structure.

### Exercise 6 — Session Affinity

Open an `EntityManager` with `org-A` context, then change `ThreadLocal` to `org-B`. Should you continue querying with the old `EntityManager`? Why?

### Exercise 7 — Hibernate Resolver

Write a `CurrentTenantIdentifierResolver<String>` reading organization ID from a verified context. What should happen when context is missing? Does `validateExistingCurrentSessions()` replace membership checks?

### Exercise 8 — Database Routing

With schema-per-tenant, why must a connection returned to the pool reset its schema/`search_path`? Why never concatenate a raw org header into an SQL schema identifier?

### Exercise 9 — Shared-Table FK

`OrderLine` has `orgId` and `orderId`. Write a composite FK preventing an `org-B` line from referencing an `org-A` Order.

### Exercise 10 — RLS

What does a PostgreSQL RLS policy using `current_setting('app.organization_id', true)` do? Why must it be set transaction-locally and never use a DB role that bypasses RLS arbitrarily?

### Exercise 11 — `@Async`

The request thread has `org-A`; an `@Async` worker reads `ThreadLocal` and gets `null`. Compare passing an explicit command versus using `TaskDecorator`.

### Exercise 12 — Decorator Cleanup

A task throws a `RuntimeException`. What must happen to the organization context on the worker thread? Why is `finally` mandatory?

### Exercise 13 — `CompletableFuture`

Why is `CompletableFuture.runAsync(task)` not guaranteed to use the Spring `tenantExecutor` configured with `TaskDecorator`? How do you fix the code?

### Exercise 14 — Scheduler

A nightly job processes all active organizations. Design where per-org context is created and where per-org transactions are opened, avoiding one outer transaction for all.

### Exercise 15 — Spring Batch

A chunk step sets the org only inside `ItemWriter.write()`. Why might this be too late? At which boundary must context be set?

### Exercise 16 — Kafka

A message contains an `orgId`, but the producer is unauthenticated. Why must the consumer not trust that tenant ID? List the verification steps before starting a transaction.

### Exercise 17 — Retry/Idempotency

Two organizations both send `messageId` `msg-1`. If the dedup key is only `messageId`, what bug occurs? Design an appropriate key.

### Exercise 18 — Reactor

Why is `ThreadLocal` not the right context carrier for a reactive pipeline switching threads? How must Reactor Context and the blocking JPA boundary be handled?

### Exercise 19 — Cache Leak

A Redis cache uses key `order:123`. `org-A` and `org-B` have different Order 123 records. What can happen? Design a new key.

### Exercise 20 — OSIV

An HTTP request selects an org after an `EntityManager` has already been bound to the thread. Why might tenant selection fail? How do you adjust filter/transaction ordering?

### Exercise 21 — Cross-Org Admin

A platform admin needs to edit data in both `org-A` and `org-B`. Why is changing a `ThreadLocal` mid-transaction wrong? If the two orgs live in two DBs, what happens to atomicity?

### Exercise 22 — Authorization Revocation

An import job is created while a user has permission, and runs 24 hours later after membership is revoked. Should you use user delegation or service job authority, and what revalidation policy applies?

### Exercise 23 — Logging

You need to record organization IDs in logs/traces while avoiding metric cardinality explosion and raw JWT leaks. Design a logging policy.

### Exercise 24 — Native `UPDATE`

Write an SQL statement updating Order status with a tenant predicate and optimistic version. If affected rows equals 0, what possibilities must be considered?

### Exercise 25 — Integration Testing

Design a test with two organizations sharing an Order ID, an async task, worker thread reuse, a Kafka redelivery, a missing-org case, raw SQL, and a cache. State the assertions proving isolation.

### Answer Hints

- **Exercise 1:** Authenticate the token and verify membership/permissions before using `org-B`; reject if unauthorized.
- **Exercise 2:** Selecting `org-B` may succeed, but `DELETE` must be rejected due to the `VIEWER` role.
- **Exercise 3:** Throw a missing-context/authorization error; never route to a default tenant automatically.
- **Exercise 4:** Request 2 may use `org-A`; clean up in `finally` and fail closed on missing context.
- **Exercise 5:** Self-calls bypass the transactional proxy; set context before invoking another writer bean.
- **Exercise 6:** No; Session/connection/first-level cache have tenant affinity.
- **Exercise 7:** `require()` fails closed; `validateExistingCurrentSessions` does not perform authorization.
- **Exercise 8:** Pools reuse connections; unreset schema state can leak across tenants; use a server-side route catalog.
- **Exercise 9:** FK `(organization_id, order_id)` referencing parent's unique `(organization_id, id)`.
- **Exercise 10:** RLS filters DB-side; context must live in the same transaction/connection and the DB role must not bypass RLS.
- **Exercise 11:** Explicit commands are durable and re-validatable; decorators are handy for short-lived in-process tasks.
- **Exercise 12:** Restore/remove context even on exceptions; never let pooled threads carry stale orgs.
- **Exercise 13:** The default common pool lacks the decorator; pass the configured executor.
- **Exercise 14:** The scheduler iterates the global catalog per org, creating context before calling the transactional worker bean.
- **Exercise 15:** The transaction/session may open before `ItemWriter`; context must exist prior to the step/chunk transaction.
- **Exercise 16:** Verify producer/message integrity/authorization, then install context before transactional processing.
- **Exercise 17:** Erroneously deduplicates `org-B` as a duplicate of `org-A`; key `(orgId, messageId)`.
- **Exercise 18:** Reactor Context binds to the logical subscriber; explicitly bridge to blocking executors and create Sessions in the right scope.
- **Exercise 19:** Cross-tenant cache leak; keys should include org ID + resource ID and necessary parameters.
- **Exercise 20:** The resolver may have already chosen a tenant before the body runs; set verified context earlier than resource acquisition.
- **Exercise 21:** One transaction/session per org; two DBs lack automatic distributed atomicity and require saga/outbox/coordination.
- **Exercise 22:** The contract decides whether to re-authorize the user or use an audited service authority; do not trust stale permissions indefinitely.
- **Exercise 23:** Org-scoped structured logs/traces, redact secrets; bound metric label cardinality.
- **Exercise 24:** `WHERE organization_id=:org AND id=:id AND version=:version`; 0 could mean not found, unauthorized, or stale.
- **Exercise 25:** Assert no cross-tenant reads/writes, missing org fails, thread cleanup works, message idempotency holds, and cache keys are distinct.

---

## Summary

**Resolving the current organization is a security and data-routing step**, not fetching a `tenantId` string and storing it in a global variable. For Hibernate/JPA to function safely in a multi-organization environment:

1. **Identify and verify** the organization from requests, jobs, or messages via authentication, membership, and action authorization. Raw headers, subdomains, unverified JWT claims, or message payloads are not access permits on their own.
2. **Establish context before transaction/Session creation**, keeping it immutable throughout a unit of work. Never switch tenants inside an active `EntityManager`.
3. **Propagate context appropriately per boundary:** HTTP Servlets can use `ThreadLocal` with cleanup; `@Async`/executors need explicit handoff or `TaskDecorator`; schedulers, Spring Batch, and Kafka need durable org identities verified at processing time; reactive flows need Reactor Context.
4. **Protect data at the persistence layer:** Hibernate tenant resolvers/connection routing, shared-table tenant predicates, composite constraints, and database RLS where appropriate. Native SQL, bulk DML, caches, and idempotency keys must also be tenant-scoped.
5. **Test cross-tenant and lifecycle paths**: two orgs with identical IDs, executor thread reuse, missing context, permission revocation, pool cleanup, async retries, and transaction ordering.

**The most important rule:** Without a verified organization context, **never execute a tenant-bound operation**. Even with a valid context, deny if permissions are lacking; and once the task finishes, clean up the context so data never leaks into the next task.
