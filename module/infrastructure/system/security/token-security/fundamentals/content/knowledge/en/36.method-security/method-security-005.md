# Domain object authorization in Spring Security Method Security

## 1. What is domain object authorization?

**Domain object authorization** is checking **whether a subject is allowed to perform a specific action on a specific data object**. For example: whether a user is allowed to read order 42, approve invoice 77, download a document in project A, or edit a record belonging to another tenant.

In an OAuth 2.0/OIDC system, an **access token** may prove the client was granted the **orders.read** scope, and Spring Security may map that scope to **SCOPE_orders.read**. However, this scope only answers part of the question: **which category of operation the caller may invoke**. It does not by itself answer **which orders they are permitted to read**.

For example:

~~~http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <VALID_ACCESS_TOKEN>
~~~

Suppose the token is valid and carries **SCOPE_orders.read**, yet order 42 belongs to another user or organization. The API must still **deny access**, even though the token is authenticated and the scope is valid.

Lesson objectives:

- Distinguish **authentication, scope/role authorization, and domain object authorization**.
- Understand **Broken Object Level Authorization (BOLA)**, often associated with **Insecure Direct Object Reference (IDOR)**.
- Design policies based on **principal, action, resource, tenant, and business relationships**.
- Enforce policies in **Spring Security Method Security**, including **@PreAuthorize**, **@PostAuthorize**, **@PreFilter**, **@PostFilter**, and **hasPermission**.
- Use **query scoping** and **transactions** to avoid over-fetching data, leaking listings, or state race conditions.
- Connect authorization to **JWT/opaque access tokens, issuer, audience, scope, revocation, and stolen-token defenses**.
- Build tests covering **HTTP, service methods, repositories, multi-tenancy, and concurrency**.

> Core principle: **Permission to call an endpoint is not synonymous with permission to operate on every object the endpoint can identify.**

## 2. Security check layers that must work together

An API typically has at least four layers:

| Layer | Question | Example |
|---|---|---|
| **Authentication** | Which user or client is calling? Is the credential valid? | Properly signed JWT, trusted issuer, unexpired |
| **Token-level authorization** | Which API and permissions was the token issued for? | aud=orders-api, scope=orders.read |
| **Function-level authorization** | Is the subject allowed to invoke this action? | Has SCOPE_orders.approve or approver role |
| **Object-level authorization** | Is the specific object within the scope permitted to the subject? | Order 42 belongs to tenant A and caller is allowed to approve order 42 |

In addition, there are **business invariants**: a shipped order cannot be canceled; an overdue invoice approval must go through a special workflow. These conditions may live inside the same domain policy, but must be clearly distinguished from identity authentication.

~~~mermaid
flowchart TD
    A[HTTP request + access token] --> B{Token valid by signature or introspection?}
    B -- No --> X[401 Unauthorized]
    B -- Yes --> C{Valid issuer, audience, token type, lifetime?}
    C -- No --> X
    C -- Yes --> D[Map claims to Authentication/authorities]
    D --> E{Allowed to invoke this action?}
    E -- No --> Y[403 Forbidden]
    E -- Yes --> F[Look up object within right tenant/scope]
    F --> G{Has relationship/permission on object?}
    G -- No --> Z[Deny or return 404 per policy]
    G -- Yes --> H{Business state permits?}
    H -- No --> I[Return appropriate business error]
    H -- Yes --> J[Perform operation and record audit]
~~~

**Spring Security Method Security** is well suited to enforcing rules near the service/domain layer, avoiding placing logic solely in controllers. However, annotations do not automatically protect every SQL query or internal call path: the code must ensure **all data-access paths** obey the policy.

## 3. BOLA/IDOR: why scope checks alone can still fail

A common flawed pattern:

~~~java
@RestController
class OrderController {
    private final OrderRepository orderRepository;

    @GetMapping("/api/orders/{id}")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    Order get(@PathVariable UUID id) {
        return orderRepository.findById(id).orElseThrow();
    }
}
~~~

This snippet is an **intentionally under-protected example** and must not be used in production. It only checks whether the caller has **orders.read** scope, then loads any order by ID. If User A replaces their order ID with an ID belonging to User B, the API can return B's data.

~~~text
User A:
  tenant = tenant-a
  subject = user-a
  scope = orders.read

Order 100:
  tenant = tenant-a
  owner  = user-a       -> Readable

Order 101:
  tenant = tenant-a
  owner  = user-b       -> Not necessarily readable

Order 200:
  tenant = tenant-b
  owner  = user-c       -> Unreadable without explicit authorization
~~~

**BOLA** occurs when an API fails to enforce permissions at the individual object level. **IDOR** describes situations where an API lets callers directly reference an object (by ID, path, document key, etc.) without enforcing proper access controls. The two terms are closely related, though their classification scopes are not identical.

Important truths to understand:

- **Unguessable UUIDs are not authorization.** IDs can leak via URLs, logs, documents, browser history, or shared links.
- **A valid JWT does not prove object ownership.**
- **Having ROLE_ADMIN in another application does not make you an admin in the current API.**
- **Hiding buttons in the UI does not protect the API**; callers can send HTTP requests directly.
- **Checking permissions only on GET** is incomplete; PATCH, DELETE, export, download, bulk update, and job flows must also be controlled.

## 4. Policy model: who, doing what, on which object, under what conditions?

A domain authorization decision can be expressed as:

~~~text
decision = permit(
    subject,
    action,
    resource,
    environment,
    trustedPolicies
)
~~~

### 4.1. Subject: the authenticated caller

A subject can be:

- A user signed in via OAuth/OIDC with **iss**, **sub**, tenant, and authorities.
- A service account using the **client_credentials** grant; typically has no "order-owning user" in the usual sense.
- An automated system performing a delegated task, carrying a service identity and an explicit delegation context.
- An admin executing a controlled administrative action monitored by audit logs.

Never take the subject from a caller-supplied parameter:

~~~http
GET /api/orders/42?userId=owner-of-order-42
Authorization: Bearer <TOKEN_OF_SOMEONE_ELSE>
~~~

The **userId** value in the query may be a filter parameter or business field, but **must never automatically replace the authenticated identity**. The principal must be derived from SecurityContext and verified claims/metadata, or from a trusted delegation mechanism.

### 4.2. Action: permitted operations

A policy should use explicit action names:

~~~text
order:read
order:create
order:update
order:cancel
order:approve
order:export
order:delete
~~~

**Scope** can restrict which actions a client is permitted to call; **role/permission** can describe user responsibilities; **object policy** decides actions on a specific object.

For example, a caller with **SCOPE_orders.approve** and **ROLE_FINANCE_APPROVER** must still be denied if the invoice belongs to another tenant, unless a verified delegation exists.

### 4.3. Resource: the object and trusted attributes

A resource may carry:

~~~text
Order {
  id = 42
  tenantId = tenant-a
  ownerId = user-b
  projectId = project-7
  status = PENDING_APPROVAL
  amount = 500000
}
~~~

Attributes used for authorization must come from an **authoritative data source**. Never trust an object copy sent by the client if the client can alter **tenantId, ownerId, projectId**.

### 4.4. Environment: contextual conditions

These can include:

- Validity window of a delegation or sharing grant.
- Account status, lockout, or offboarding state.
- Current authentication assurance level, step-up/MFA requirement for sensitive actions.
- Production/staging environment scope.
- Business state of the order/document.

IP address, User-Agent, or network location can inform risk scoring but should not be treated as sole proof of object ownership.

### 4.5. RBAC, ABAC, and ReBAC

| Model | Primary basis | When suitable |
|---|---|---|
| **RBAC** | Subject's role | Functions with relatively fixed permissions |
| **ABAC** | Attributes of subject, object, action, and environment | Multi-tenancy, amount/status/department conditions |
| **ReBAC** | Relationships between subject and object or group/organization | Document sharing, project membership, org-inherited permissions |
| **ACL** | List of subjects/groups with permissions on an object | Per-object sharing or exception permissions |

A system can combine models. For instance, a policy "can edit document if token has scope documents.write, user is owner **or** holds EDITOR membership in the workspace, and document is unlocked" combines roles, relationships, and attributes.

## 5. Trusted identity sources from JWT and opaque tokens

### 5.1. JWT access tokens

A resource server may receive a JWT such as:

~~~json
{
  "iss": "https://identity.example.test/tenant-a",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read orders.approve",
  "client_id": "portal-app",
  "tenant_id": "tenant-a",
  "iat": 1795400000,
  "exp": 1795400300
}
~~~

Only after **JwtDecoder** verifies the signature, **issuer**, **audience**, exp/nbf, token type, and other policies should the application interpret claims as identity/permissions.

In Spring Security, scopes are typically mapped to **GrantedAuthority** instances prefixed with **SCOPE_**, such as **SCOPE_orders.read**.

**Important:** **sub** is scoped to **issuer**; if accepting tokens from multiple ASes, two identical sub values do not necessarily denote the same person. External account mapping keys should consider the **(iss, sub)** pair or a securely linked internal ID.

The **tenant_id** claim is trustworthy only if a **trusted AS issues it under controlled policy**. Do not treat every custom claim as having the same level of assurance; a user-editable profile claim must never grant administrative privileges.

### 5.2. Opaque access tokens

With opaque access tokens, the API typically calls a trusted **introspection endpoint**. The response may include **active**, subject, scope, and other metadata. However, **active=true does not automatically mean** permission to operate on a specific order.

The RS must still:

1. Ensure it queries the **right AS** and uses appropriate introspection channel/authentication.
2. Verify the token is intended for the current API/resource via proper audience/resource binding.
3. Resolve subject/client and authorities per policy.
4. Enforce domain object authorization against the database/business relationships.

If introspection caches active results, revoked permissions may not take effect at the API until the cache TTL expires. Account for this when managing sensitive permissions.

### 5.3. ID tokens and refresh tokens are not for calling APIs

**OIDC ID tokens** are meant for OIDC clients to verify a login event; **refresh tokens** are meant for the token endpoint to obtain new tokens. Resource servers must require an **access token** with the right issuer/audience/type. Never accept an ID token containing email and roles to grant order access just because its JWT signature is valid.

**Sender-constrained access tokens** such as DPoP/mTLS still require key/certificate possession checks beyond the JWT signature; domain authorization runs **after** those token authentication checks. They do not replace tenant, object, and relationship controls.

## 6. How does Spring Method Security work?

Spring Security enforces method-level policies, typically via **AOP interception/proxies**. It can be enabled with:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

In modern Spring Security configuration, **@EnableMethodSecurity** supports **@PreAuthorize**, **@PostAuthorize**, **@PreFilter**, and **@PostFilter** according to enabled pre/post settings. Check the documentation for your running version if your organization uses custom configuration.

**@PreAuthorize** evaluates an expression before the method executes. For example:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public OrderDto getOrder(UUID orderId) {
    // ...
}
~~~

This protects the **action type**, but does not yet verify the owner/tenant of **orderId**. You must add a domain guard in the service or query scoping.

### 6.1. Proxies, internal calls, and bypass paths

Method Security relies on proxies in common configurations. Therefore:

- Calling a protected public method **through a Spring proxy** gives the interceptor an opportunity to run.
- **Self-invocation**: a method in the same object directly calling an annotated method can **bypass the proxy**, causing the annotation not to be applied.
- An object manually instantiated with **new** outside the Spring container will not be intercepted.
- Private/final methods and proxy modes can prevent annotations from applying as expected; check proxy compatibility, visibility, and version.
- Alternative access paths such as batch jobs, message consumers, or scheduled tasks may invoke repositories/domains **without going through protected service methods**.

The solution is to place policies at clear domain/service boundaries, structure beans to call via proxies when relying on Method Security, and **test the real paths**. Never treat annotations as a substitute for overall data-access design.

### 6.2. Resolving parameters in SpEL

An expression using **#orderId** depends on Spring being able to resolve the parameter name from compiler/metadata or a suitable annotation:

~~~java
@PreAuthorize("@orderAccess.canRead(authentication, #orderId)")
public OrderDto getOrder(UUID orderId) {
    // ...
}
~~~

If runtime lacks parameter name metadata, the expression may fail to resolve **#orderId**. With Java, compile with appropriate parameter metadata or use the parameter annotation supported by Method Security, and **test the exact expression**. Never fix parameter binding errors by replacing owner/tenant checks with an always-true condition.

## 7. Approach 1: policy bean invoked from @PreAuthorize

Spring Security allows invoking a Spring bean inside expressions. Example applying a policy to an order-reading method:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @orderAccess.canRead(authentication, #orderId)"
    )
    public OrderDto getOrder(UUID orderId) {
        return OrderDto.from(
            repository.findById(orderId).orElseThrow()
        );
    }
}
~~~

Policy bean:

~~~java
@Component("orderAccess")
public class OrderAccess {
    private final OrderRepository repository;
    private final ActorResolver actors;

    public OrderAccess(
            OrderRepository repository,
            ActorResolver actors) {
        this.repository = repository;
        this.actors = actors;
    }

    public boolean canRead(
            Authentication authentication,
            UUID orderId) {
        Actor actor = actors.fromTrustedAuthentication(authentication);
        return repository.existsReadableById(
            orderId,
            actor.tenantId(),
            actor.subjectId()
        );
    }
}
~~~

**ActorResolver**, **Actor**, **OrderRepository**, and **OrderDto** above are **illustrative domain abstractions**, not default Spring classes. They must be implemented according to your actual database and identity contract. **existsReadableById** must account for owner, delegation, and membership relationships per policy.

Meaning:

1. **hasAuthority** requires the functional read scope.
2. **orderAccess.canRead** determines whether the subject has permission to read **this specific orderId**.
3. The method executes only if both conditions are true.

### 7.1. Weakness of checking upfront and reading again

The pattern above can **query twice**:

~~~text
T1: existsReadableById(orderId, tenant, actor) -> true
T2: sharing permission or owner changes
T3: findById(orderId) -> returns object under new state
~~~

This is a **time-of-check/time-of-use (TOCTOU)** risk: the permission check and the operation may observe two different snapshots. For sensitive data or state updates, prefer **query scoping inside the same transaction**, atomic conditional updates, or suitable locking/consistency mechanisms.

Additionally, the inner method calls **findById without a tenant filter**, so if another code path accidentally omits the annotation, data can leak. A safer approach is **fetching the object already scoped to permitted access in the repository**, as shown next.

## 8. Approach 2: query scoping and domain policy inside a transaction

For domain object authorization, a stronger approach is **never fetching objects outside the permitted scope** in the query itself.

### 8.1. Fetching a readable order

Java/Spring pseudocode:

~~~java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final ActorResolver actors;

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    @Transactional(readOnly = true)
    public OrderDto read(
            UUID orderId,
            Authentication authentication) {

        Actor actor = actors.fromTrustedAuthentication(authentication);

        Order order = orders.findReadableById(
                orderId,
                actor.tenantId(),
                actor.subjectId()
            )
            .orElseThrow(() -> new NotFoundException("Order not found"));

        return OrderDto.from(order);
    }
}
~~~

In this example, **query scoping** lives inside **findReadableById**. The repository must ensure data is returned only when the subject has permission, not merely by nominally matching the tenant.

Illustrative SQL for the policy "owner or project member with order-read permission":

~~~sql
SELECT o.*
FROM orders o
WHERE o.id = :order_id
  AND o.tenant_id = :trusted_tenant_id
  AND (
      o.owner_id = :trusted_subject_id
      OR EXISTS (
          SELECT 1
          FROM project_memberships pm
          WHERE pm.project_id = o.project_id
            AND pm.tenant_id = o.tenant_id
            AND pm.user_id = :trusted_subject_id
            AND pm.can_read_orders = TRUE
            AND pm.revoked_at IS NULL
      )
  );
~~~

This SQL **models the policy** and must be adapted to your schema/DB engine, group memberships, expiry, account status, and product authorization rules. The two parameters **trusted_tenant_id** and **trusted_subject_id** must come from the verified principal or internal mapping—**never** from caller-supplied query parameters.

Benefits:

- Unauthorized objects **are never returned from the repository**.
- Reduces leaks caused by DTO mapping/serialization/caching running before checks.
- Easily extends to paginated lists using the same query conditions.
- Can use transactions/locking to bind checks to data operations.

### 8.2. Why return 404 instead of 403 sometimes?

For objects outside the caller's scope, an API may choose **404 Not Found** to avoid disclosing whether the object exists in another tenant. This is a **protocol/business design decision**, not a "trick" replacing authorization.

- **401:** missing or invalid token on a protected endpoint.
- **403:** authenticated principal denied due to lack of permission.
- **404:** may be used to avoid revealing the existence of objects the caller may not view, applied consistently.

Whether returning 403 or 404, **never fetch/return sensitive bodies** before deciding. Avoid unnecessarily distinguishing non-existent objects from unauthorized objects via response times or error details; maintain full server-side auditing.

### 8.3. Why repository filters do not replace the entire policy

Repository filters work well for conditions expressible in SQL (tenant, owner, membership, status). However, some policies require:

- Delegation expiry or roles granted via another service.
- Separation-of-duties rules (the creator cannot approve their own request).
- Requiring recent MFA or step-up authentication.
- Complex business constraints evaluated after loading an aggregate.

Those conditions require additional checks in the domain/service **within an appropriate transaction boundary**, not merely `WHERE tenant_id`.

## 9. Protecting data-modifying operations (write authorization)

Patterns that check only at the controller or only filter GETs often miss **UPDATE/DELETE/APPROVE** paths.

An order approval operation may require:

- Access token with **SCOPE_orders.approve**.
- Principal holds an approver role/permission granted by a trusted AS/identity system.
- Order belongs to a permitted tenant.
- Caller has an approver relationship to the project or department.
- Caller is not the order creator (separation of duties).
- Order is currently in **PENDING** state.
- Order amount does not exceed the caller's approval limit.

~~~mermaid
flowchart TD
    A[Approve order ID] --> B{Sufficient scope and functional permission?}
    B -- No --> X[403]
    B -- Yes --> C[Load order in right tenant with lock/transaction]
    C --> D{Permitted on object?}
    D -- No --> X
    D -- Yes --> E{Valid state and limit?}
    E -- No --> Y[Appropriate business error]
    E -- Yes --> F[Transition state and save in same transaction]
~~~

Pseudocode:

~~~java
@Service
public class OrderApprovalService {
    private final OrderRepository orders;
    private final ActorResolver actors;
    private final OrderPolicy policy;

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.approve') " +
        "and hasAuthority('PERM_orders.approve')"
    )
    @Transactional
    public void approve(
            UUID orderId,
            Authentication authentication) {

        Actor actor = actors.fromTrustedAuthentication(authentication);

        Order order = orders.findForUpdateByIdAndTenantId(
                orderId, actor.tenantId()
            )
            .orElseThrow(() -> new NotFoundException("Order not found"));

        if (!policy.canApprove(actor, order)) {
            throw new AccessDeniedException("Not permitted");
        }

        order.approve(actor.subjectId());
        orders.save(order);
    }
}
~~~

This is **illustrative pseudocode**, omitting imports, constructors, and domain classes. **findForUpdateByIdAndTenantId** implies a read operation with database-appropriate locking/consistency, not a built-in Spring Data method. If the policy also inspects memberships from another table, ensure related state has appropriate consistency rather than locking only the order row.

### 9.1. Preventing TOCTOU when permissions change

Even a transaction does not automatically guarantee all membership relationships remain unchanged if entitlement data lives in another table/service or transaction isolation is insufficient. You may need:

- Locks or versions on the object and related permission records.
- Optimistic locking on critical state records.
- Conditional updates scoped by tenant, owner, status, and version.
- Evaluating authorization decisions in a policy/authorization service with clear consistency guarantees.
- Handling external authorization service failures: **never allow by default** when permissions cannot be verified.

### 9.2. Do not trust ownerId/tenantId when creating or editing objects

A request like:

~~~json
{
  "title": "New order",
  "tenantId": "tenant-b",
  "ownerId": "some-other-user"
}
~~~

must not cause the server to create a record in tenant B just because the JSON contains that string. If the subject is only allowed to create in tenant A, the server must determine owner/tenant from the **trusted principal + policy**, or explicitly verify valid delegation when a client acts on behalf of someone else.

For PATCH/PUT, prevent callers from modifying **ownerId, tenantId, approvalStatus, accessControlList** outside defined authorization workflows. Mass assignment of authorization fields can bypass domain object authorization.

## 10. @PostAuthorize: checking the object after a method returns

**@PostAuthorize** allows inspecting a method's return object via the **returnObject** variable in Spring Expression Language. Example for a **read-only** method:

~~~java
@PostAuthorize(
    "returnObject == null " +
    "or @documentPolicy.canRead(authentication, returnObject)"
)
public DocumentDto readDocument(UUID documentId) {
    return documentRepository.findById(documentId)
        .map(DocumentDto::from)
        .orElse(null);
}
~~~

**@documentPolicy** is a custom bean and must accurately evaluate issuer/subject/tenant, owner, membership, sharing expiry, and domain policies. The snippet is not a complete solution; returning null only illustrates the returnObject expression, whereas production should have explicit not-found and denied handling.

Logical flow:

~~~text
Caller
  -> Method runs, returns object
  -> Method Security inspects returnObject
  -> If unauthorized: throws AccessDeniedException
  -> If authorized: returns object to caller
~~~

### 10.1. Limitations of @PostAuthorize

- **The method has already run before the policy is checked.** It may have queried the DB, called other services, or produced logs containing data.
- Never use **@PostAuthorize as the sole safeguard for write operations** such as transferring funds, approving, sending emails, or deleting files: side effects may have already occurred before denial.
- If the object was cached, published as an event, sent to another system, or logged before the expression ran, a data leak risk already exists.
- If the method returns very large data, the entire object may already have been loaded/internally serialized, wasting resources and enlarging the leak surface.
- If the policy depends on DB state, that state may change between load and check.

**Preference:** check authorization upfront or **perform scoped queries directly in the repository**. Use @PostAuthorize primarily as an additional defensive layer for **read-only methods** with small outputs when the model and performance permit.

### 10.2. When to check using the object instead of the ID?

A policy may require multiple attributes of the object, such as **classification**, **owner**, **project**, **status**, **document ACL**. Passing the real loaded object into the policy allows richer checks than comparing an ID alone.

Still, logic must remain inside trusted boundaries: the object must be loaded from an authoritative database, never supplied directly by the client; stateful changes must execute under appropriate transactions/locks.

## 11. @PreFilter, @PostFilter, and collection issues

Spring Security Method Security offers **@PreFilter** and **@PostFilter** to filter elements of a collection according to a policy.

Example reading a small set of documents:

~~~java
@PostFilter("@documentPolicy.canRead(authentication, filterObject)")
public List<DocumentDto> recentDocuments() {
    // Illustrates only a small set loaded from a trusted source.
    return repository.findRecentDocuments();
}
~~~

**filterObject** is the expression variable representing each element being filtered. Exact syntax and supported collection types depend on the API/version; test against your method's actual return type.

For an input collection:

~~~java
@PreFilter(
    value = "@documentPolicy.canUpdate(authentication, filterObject)",
    filterTarget = "documents"
)
public void updateMany(List<Document> documents) {
    // Appropriate only if policy intentionally skips unauthorized objects.
}
~~~

### 11.1. Why not use @PostFilter for every list?

Suppose an API fetches 10,000 invoices across the entire system and PostFilter keeps 12 invoices belonging to the caller:

- Unauthorized data was still **loaded into memory**.
- Queries can consume significant CPU/RAM even though the caller sees very few items.
- **Broken pagination:** filtering after pagination can yield fewer items per page, incorrect total counts, or ordering influenced by another tenant's data.
- Statistics, exports, or aggregations may be computed from unfiltered data.
- Risk of unintended intermediate data logging/caching/serialization.

Therefore, for large lists, **filtering inside the query** is the primary choice. @PostFilter is suitable only for small sets or a carefully evaluated secondary defensive layer.

### 11.2. When can @PreFilter be dangerous?

If a method is expected to **reject the entire batch** when one element lacks permission, yet @PreFilter strips that element and processes the remainder, the caller may receive partial success violating the business contract. For example, batch payments may require **all-or-nothing** semantics.

Define the policy explicitly:

- **All-or-nothing:** check every element and reject the whole batch if any element is unauthorized.
- **Partial processing:** process only valid elements, while the API clearly reports which succeeded/failed without leaking unauthorized item details.

Do not use collection filtering as a way to "silently ignore errors" when financial systems require atomicity.

## 12. hasPermission and PermissionEvaluator

Spring Security supports the **hasPermission** expression when an appropriate **PermissionEvaluator** is configured. It expresses policies in terms of **object + permission**:

~~~java
@PreAuthorize("hasPermission(#orderId, 'Order', 'read')")
public OrderDto readOrder(UUID orderId) {
    // ...
}
~~~

Two common invocation forms exist:

1. Passing an existing **object**: hasPermission(object, 'read').
2. Passing an **object ID and type**: hasPermission(id, 'Order', 'read').

**The default PermissionEvaluator does not automatically understand your system's ownership or ACLs.** You must implement the policy, repository, and principal handling yourself.

### 12.1. Example PermissionEvaluator implementation

~~~java
import java.io.Serializable;
import org.springframework.security.access.PermissionEvaluator;
import org.springframework.security.core.Authentication;

public final class OrderPermissionEvaluator
        implements PermissionEvaluator {

    private final OrderRepository orders;
    private final ActorResolver actors;

    public OrderPermissionEvaluator(
            OrderRepository orders,
            ActorResolver actors) {
        this.orders = orders;
        this.actors = actors;
    }

    @Override
    public boolean hasPermission(
            Authentication auth,
            Object target,
            Object permission) {

        if (auth == null || !(target instanceof Order order)) {
            return false;
        }

        Actor actor = actors.fromTrustedAuthentication(auth);

        if ("read".equals(permission)) {
            return canRead(actor, order);
        }
        if ("approve".equals(permission)) {
            return canApprove(actor, order);
        }
        return false;
    }

    @Override
    public boolean hasPermission(
            Authentication auth,
            Serializable targetId,
            String targetType,
            Object permission) {

        if (auth == null || !"Order".equals(targetType)
                || !(targetId instanceof UUID)) {
            return false;
        }

        Actor actor = actors.fromTrustedAuthentication(auth);
        UUID orderId = (UUID) targetId;

        if ("read".equals(permission)) {
            return orders.existsReadableById(
                orderId, actor.tenantId(), actor.subjectId()
            );
        }
        return false;
    }

    private boolean canRead(Actor actor, Order order) {
        // Domain policy: tenant, owner, membership, delegation...
        return actor.tenantId().equals(order.tenantId())
            && actor.subjectId().equals(order.ownerId());
    }

    private boolean canApprove(Actor actor, Order order) {
        // Simplified example only; production policies differ.
        return canRead(actor, order) && order.isPending();
    }
}
~~~

**Note:** **OrderRepository**, **Actor**, **ActorResolver**, and **Order** are hypothetical application models. You must import **UUID**, implement constructors/domain classes, and configure the expression handler. **canApprove** is simplified for illustration; in many domains the order creator **cannot self-approve**, so production requires additional rules.

### 12.2. Wiring PermissionEvaluator into Method Security

One way to configure Spring Security to support **MethodSecurityExpressionHandler**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.PermissionEvaluator;
import org.springframework.security.access.expression.method.DefaultMethodSecurityExpressionHandler;
import org.springframework.security.access.expression.method.MethodSecurityExpressionHandler;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {

    @Bean
    static MethodSecurityExpressionHandler methodSecurityExpressionHandler(
            PermissionEvaluator evaluator) {

        DefaultMethodSecurityExpressionHandler handler =
            new DefaultMethodSecurityExpressionHandler();

        handler.setPermissionEvaluator(evaluator);
        return handler;
    }
}
~~~

This snippet shows how to register the expression handler and assumes the application provides a **PermissionEvaluator** bean. Depending on Spring Security version, handler lifecycle and extension points may vary; consult documentation for your version. For straightforward policies, **@policyBean.method(authentication, id)** is often easier to read, debug, and test.

### 12.3. Limitations of PermissionEvaluator

- A single hasPermission call may execute **a DB query**. Over large lists, this easily causes **N+1 queries**.
- The policy may be invoked outside the intended transaction.
- Returning true/false does not automatically perform **query scoping** for lists.
- If accepting an **Object** from client input, verify the object comes from a trusted source before using its attributes.
- Using hasPermission with an ID still requires handling **concurrency and TOCTOU** when the method later reads/writes the object.
- **Exceptions or policy service unavailability** must never default to allow.

## 13. List queries, pagination, search, and exports

**BOLA does not happen only on /{id}.** Listings and searches can also expose data outside the user's scope.

### 13.1. Query scoping for lists

SQL example:

~~~sql
SELECT o.*
FROM orders o
WHERE o.tenant_id = :trusted_tenant_id
  AND (
      o.owner_id = :trusted_subject_id
      OR EXISTS (
          SELECT 1
          FROM project_memberships pm
          WHERE pm.tenant_id = o.tenant_id
            AND pm.project_id = o.project_id
            AND pm.user_id = :trusted_subject_id
            AND pm.can_read_orders = TRUE
            AND pm.revoked_at IS NULL
      )
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :page_size OFFSET :offset;
~~~

The same **authorization predicates** must apply to:

- Page-content queries.
- **COUNT(*)** queries computing total elements/pages.
- **Sort/filter/search** queries.
- **Aggregate** queries such as order counts, total amounts, and reports.
- CSV/PDF exports, background jobs, email reports, and search indexes.
- Queries joining to secondary resources; do not guard only the primary table.

If the page query filters by tenant but the count query does not, the response can still **leak the number of objects in another tenant**. Filtering in Java after pagination can yield partial pages, omit valid records, and corrupt metadata.

### 13.2. Search indexes and caches

When searching via Elasticsearch/OpenSearch or caching results:

- Index queries must carry tenant/ACL predicates or service-side filters ensuring unauthorized objects are never emitted.
- Check permissions at **query response time**, not just at indexing time, because ACLs can change.
- Caching a list or object requires keys containing the appropriate **principal/tenant/policy context**; never cache tenant A's results and serve them to B.
- Time-limited shared data needs invalidation mechanisms upon revocation.
- Never send raw queries containing credentials or sensitive claims to search telemetry.

### 13.3. Bulk operations

For APIs like:

~~~http
POST /api/orders/bulk-cancel
Content-Type: application/json
Authorization: Bearer <ACCESS_TOKEN>

{"ids": ["id-1", "id-2", "id-3"]}
~~~

The server must not merely require **SCOPE_orders.cancel**, but must verify **permissions on each individual order ID**, state, limits, and batch constraints. Never let "one of the three orders is valid" allow canceling all three. All-or-nothing vs. partial semantics must be specified and tested.

## 14. Multi-tenancy, organizations, and sharing relationships

### 14.1. Tenant isolation is necessary but insufficient

If a subject belongs to **tenant A**, `WHERE tenant_id=A` prevents accessing tenant B. However, two people in the same tenant A may still have different permissions by owner/project/department.

~~~text
Tenant A:
  user-1: MEMBER project-X
  user-2: ADMIN project-Y
  Order-X: belongs to project-X
  Order-Y: belongs to project-Y
~~~

A policy "same tenant can view everything" may be overly permissive. Depending on the product, only project members or explicit delegates may view items.

### 14.2. Sharing relationships must be modeled explicitly

ReBAC example:

~~~text
User u-42
   |
   +-- member of project P with role EDITOR
          |
          +-- project P owns Document D
                    |
                    +-- allowed: read, update
                    +-- denied: delete unless OWNER
~~~

Relationship data can live in **project_memberships**, **document_permissions**, or a graph authorization service. Verify:

- Is the membership still active?
- Is the permission direct to the object or inherited from a parent?
- Does the delegation expire or apply to only a single action?
- Can one principal belong to multiple tenants simultaneously?
- When switching tenants in the UI, is the token/session permitted to switch context or must it re-authenticate?
- Are external cross-organization shares marked and audited?

### 14.3. Multiple issuers and account linking

Suppose:

~~~text
Issuer A: sub = 123
Issuer B: sub = 123
~~~

These two subjects **are not inherently the same person**. In the database, using only **sub=123** as an ownership key allows a token from issuer B to be mis-mapped to issuer A's data.

Bind external identities to the **(issuer, subject)** pair or an internal account ID created through **trusted account linking**. Never merge accounts purely on matching email without proper verification, consent, and trust rules.

### 14.4. Service accounts and delegated access

With the **client_credentials** grant, the access token typically represents a **client** rather than a human user. A policy like `order.ownerId == token.sub` may be meaningless.

For service accounts:

- Identify the client identity and the tenants/resources the client is authorized to serve.
- Use service-appropriate scopes/audiences paired with trusted delegation lists or tenant allowlists.
- Never allow a service to self-assert **on_behalf_of=user-admin** in the request body and assume user privileges without a secured delegation protocol.
- When calling downstream services, ensure an access token whose audience is API A is never reused as a valid credential at API B.

This is the **confused deputy** risk: a privileged service is tricked by a less-privileged caller into accessing objects the caller is not permitted to reach.

## 15. Non-HTTP flows still require domain authorization

Method security helps protect public service methods, yet policies must cover all object-processing paths:

- REST controllers, GraphQL resolvers, gRPC handlers.
- Background jobs, scheduled tasks, and message consumers.
- Export/import pipelines and reporting.
- Administrative consoles, support tools, and batch migrations.
- Internal APIs receiving requests from other services.
- WebSockets or long-lived connections if present.

Not every flow has a user **SecurityContext** like an HTTP request. In async processing, ThreadLocal SecurityContext may **not propagate automatically to another thread**. If a job works under a delegated identity:

1. Explicitly establish the **actor/service principal** and permission scope when scheduling.
2. Pass **minimal authorization context** over a trusted channel or re-verify at execution time.
3. Re-validate permissions that could have been revoked before sensitive operations.
4. Audit both the original actor and the executing service.
5. Never forge a SecurityContext such as ROLE_ADMIN to bypass policies.

Spring provides mechanisms to propagate SecurityContext for managed tasks, yet using them does not replace evaluating permissions at execution time and does not turn a worker job into an all-powerful actor.

## 16. How do stolen tokens, replay, and revocation affect object policies?

A valid **bearer access token** can be reused by another party if stolen. Domain object authorization **limits which objects can be accessed**, but does not by itself prove the request came from the legitimate token owner.

For example, if user-42's token with **orders.read** scope leaks:

- With object policies, an attacker can only read orders user-42 is allowed to read.
- Without object policies, an attacker can read many more orders not belonging to user-42.
- Yet even with a complete object policy, the attacker can still **read user-42's legitimate orders** using the stolen token.

Therefore, additional layers are still required:

| Defensive layer | Problem addressed |
|---|---|
| TLS/HTTPS | Reduces risk of token interception in transit |
| Short access token lifetime | Limits the window during which a leaked token remains usable |
| Minimal audience and scope | Restricts reachable APIs and functions |
| Domain object authorization | Limits objects by principal/tenant/relationships |
| Revocation/denylist/introspection | Can block tokens early depending on implementation |
| DPoP or mTLS binding | Reduces usability of leaked tokens without the key/certificate |
| Refresh token rotation/sender-constraining | Limits reuse of credentials used to obtain new tokens |
| Audit and anomaly detection | Supports detection, investigation, and revocation |

**DPoP/mTLS does not replace domain policy**: proving key possession does not grant a client permission to read unauthorized objects. Conversely, domain policy does not replace verifying DPoP proofs (htm, htu, iat, jti, ath, binding) or mTLS certificates when the system issues sender-constrained tokens.

### 16.1. Roles/ACLs changing while a JWT is still valid

A JWT may carry roles confirmed at issuance time. If permissions are revoked afterward while the JWT remains unexpired, an offline-verifying resource server may continue trusting the old roles.

For sensitive object permissions:

- Consider storing and checking **current memberships/ACLs in the database** at request time.
- Limit access token lifetimes.
- When rapid reaction is needed, use revocation/denylists or consult a policy service.
- Do not cache authorization outcomes for too long after permission changes.
- For high-impact actions, require step-up/re-authentication and decide permissions against current state.

Define consistency targets for your product: some public content may tolerate cache TTLs, whereas payment approvals should not rely on stale permissions minutes after revocation.

### 16.2. When the policy service is unavailable

If a request requires checking permissions at an ACL service and that service times out, the application **must never allow by default** to "preserve availability." It should fail closed or return a service error with appropriate retries and alerts. Never turn an inability to verify permissions into **200 OK**.

## 17. Error handling, data hiding, and auditing rules

For an API accepting access tokens, separate authentication errors from authorization errors:

| Scenario | Typical response | Notes |
|---|---|---|
| Missing access token on a protected endpoint | **401 Unauthorized** | May include WWW-Authenticate: Bearer |
| Token with invalid signature/issuer/audience or expired | **401**, often invalid_token | Do not pass invalid tokens into object policies |
| Valid token lacking functional scope | **403 Forbidden** | May be insufficient_scope |
| Has scope but lacks permission on the object | **403** or **404** per policy | Do not disclose unauthorized data/relationships |
| Object does not exist | **404 Not Found** | May use the same response as unauthorized objects |
| Actor has permission, but object state forbids the action | Appropriate business error, e.g., **409 Conflict** | Do not treat every state error as 403 by default |
| ACL service unavailable | Appropriate operational error, fail closed | Never "allow through" on timeout |

Do not return messages like this to unauthorized callers:

~~~json
{
  "error": "access_denied",
  "detail": "Order 42 exists but belongs to VIP tenant B",
  "ownerEmail": "victim@example.test"
}
~~~

That response leaks information even with HTTP status 403. Instead, return a generic policy-compliant message while keeping internal **event codes** in protected logs for investigation.

### 17.1. Auditing decisions without leaking tokens

A useful audit event might contain:

~~~json
{
  "event": "domain_authorization_denied",
  "requestId": "req-456",
  "action": "order:approve",
  "resourceType": "Order",
  "resourceId": "42",
  "issuerId": "issuer-internal-a",
  "actorId": "internal-account-18",
  "tenantId": "tenant-a",
  "reasonCode": "NOT_PROJECT_APPROVER"
}
~~~

This is an **illustrative log structure**, not a mandatory standard. Fields must comply with your system's data protection policy. If raw object IDs or actor IDs are sensitive, use internal identifiers/pseudonyms and restrict log access.

**Never log raw JWTs, opaque access tokens, refresh tokens, Authorization headers, private keys, PKCE verifiers, or full unfiltered claims.** If logging a value from an unverified token, bound its length/characters to prevent log injection.

Events to distinguish:

- **authentication_failed**: invalid credential.
- **function_scope_denied**: missing scope or authority.
- **domain_object_denied**: authenticated, may have scope, but denied by policy.
- **cross_tenant_access_attempt**: object belongs to an out-of-scope tenant.
- **delegation_expired** or **acl_revoked**: permission relationship is no longer active.
- **policy_store_unavailable**: unable to verify permissions.
- **domain_action_completed**: permitted operation completed.

Do not treat every 404 as an attack. A user may follow an old link or reference a deleted object. Anomaly detection must consider frequency, request patterns, and context.

## 18. Testing domain object authorization

**Most important point:** tests must verify not only that users can access **their own objects**, but also include **negative cases targeting out-of-scope objects** while access tokens and scopes remain completely valid. Those cases are what catch BOLA.

### 18.1. End-to-end matrix

| Subject/token | Object/action | Expectation |
|---|---|---|
| User A, valid token, orders.read | Read order owned by A | Allow |
| User A, valid token, orders.read | Read order owned by B in same tenant | Deny if policy has no delegation |
| User A, valid token, orders.read | Read order in another tenant | Deny |
| User A, valid token, missing orders.read | Read own order | 403 due to missing function scope |
| JWT with invalid signature | Read any order | 401 before domain policy |
| JWT with valid signature, wrong audience | Read order | 401 |
| JWT with wrong issuer | Read order | 401 |
| OIDC ID token used as access token | Read order | Rejected by token type/audience |
| Expired token | Read order | 401 |
| User A with project READ membership | Read shared project order | Allow |
| User A with expired membership | Read previously shared order | Deny |
| User A with read-only permission | Update/delete order | Deny |
| Approver != creator, sufficient scope | Approve PENDING order in right tenant and limit | Allow |
| Order creator | Self-approve when policy forbids self-approval | Deny |
| Approver exceeding limit | Approve large order | Deny |
| Order already APPROVED | Re-approve | Deny per business state |
| Client credentials token | Access object outside delegated tenant | Deny |
| Token from issuer B, same sub as issuer A | Read A's order | Deny; do not mix identities |
| User A | GET paginated list | Contains only permitted objects; total count also filtered |
| User A | Export CSV/report | Contains no data from other tenants/users |
| User A | Bulk update containing one unauthorized ID | Handled per designed all-or-nothing/partial policy |
| Sharing permission revoked | Use object immediately after revocation | Meets designed consistency/revocation target |
| ACL service times out | Read protected object | Never grants access |
| Two concurrent requests updating permission/object | Consistent decision, no TOCTOU bypass |
| Annotated service called from same-bean method | Real call path does not bypass policy |
| Job or event consumer calls repository | Still enforces appropriate actor/delegation checks |

### 18.2. Unit testing pure business policies

A domain policy can be written independently of Spring Security, accepting only trusted objects:

~~~java
class OrderPolicy {
    boolean canRead(Actor actor, Order order) {
        boolean sameTenant =
            actor.tenantId().equals(order.tenantId());

        boolean owner =
            actor.subjectId().equals(order.ownerId());

        boolean member =
            actor.canReadProject(order.projectId());

        return sameTenant && (owner || member);
    }
}
~~~

This is a simplified example: **canReadProject** must not rely on a client-sent role list if that data is untrusted; relationships must come from a verified source or DB/policy service.

Conceptual JUnit tests:

~~~java
@Test
void ownerCanReadWithinTenant() {
    assertTrue(policy.canRead(actorA, orderOwnedByA));
}

@Test
void cannotReadOtherTenantDespiteMatchingOwnerId() {
    assertFalse(policy.canRead(actorA, orderInOtherTenant));
}

@Test
void cannotReadPeerOrderWithoutMembership() {
    assertFalse(policy.canRead(actorA, peerOrder));
}

@Test
void membershipExpiredIsNotReadPermission() {
    assertFalse(policy.canRead(actorWithExpiredMembership, projectOrder));
}
~~~

Build complete fixtures and real tests for domain classes. The advantage is that pure business policies are easy to test across many states with minimal HTTP framework coupling.

### 18.3. Testing that Method Security is actually active

If a test directly instantiates an object with **new**, it may **not pass through the Spring proxy**, so @PreAuthorize will not run. To test AOP:

1. Boot a Spring test context with **@EnableMethodSecurity**.
2. Obtain the service bean from the context rather than instantiating manually when testing interception.
3. Supply Authentication/authorities via an appropriate test mechanism.
4. Invoke the protected method through the bean/proxy, checking both allow and **AccessDeniedException** when permissions are lacking.
5. Exercise **self-invocation**, controller, async consumer, or job paths if they exist in the product.

A controller test using MockMvc and the **jwt()** test post-processor can verify that the **SCOPE_orders.read** rule works with a mock Authentication, but **does not prove the real JwtDecoder verified signature, issuer, audience, and token type**. Write separate integration tests sending **JWTs signed with test keys** through the real resource server filter chain.

### 18.4. SQL/query scoping integration tests

Cases to run against a production-like schema/DB engine:

- **findReadableById** does not return another tenant's order, even if the ID exists.
- With two owners in the same tenant, only permitted orders are returned.
- Granting/revoking membership in the DB changes results per policy.
- **COUNT(*)**, aggregate, sort, and pagination queries apply the same scoping.
- When sharing is removed, caches/search indexes do not return revoked objects beyond policy TTL.
- Optimistic/pessimistic locking or conditional updates prevent state changes when permissions change concurrently.

Include **concurrency tests** or isolation checks for high-value operations, not only sequential tests.

## 19. Case study: multi-tenant invoice approval API

A SaaS company processes invoices for two tenants:

~~~text
Tenant A:
  Employee Alice
  Approver Bình
  Invoice INV-A-101:
    createdBy = Alice
    amount = 8.000.000 VND
    status = PENDING

Tenant B:
  Approver Chi
  Invoice INV-B-202:
    amount = 4.000.000 VND
    status = PENDING
~~~

Policy:

1. Caller must have a valid access token, trusted issuer, audience **invoices-api**.
2. Token must carry **SCOPE_invoices.approve**.
3. Principal must hold **invoices.approve** permission or trusted approver membership.
4. Invoice must belong to the principal's tenant or have an approved cross-tenant delegation.
5. The approver **must not be the invoice creator**.
6. Amount must not exceed **approvalLimit**.
7. Invoice must be in **PENDING** status.
8. Decision and update must be consistent and audited.

### 19.1. Decision for each request

| Request | Outcome |
|---|---|
| Bình approves INV-A-101, valid scope, limit above 8 million | May be permitted if all other conditions hold |
| Alice approves her own INV-A-101 | Denied due to separation of duties |
| Chi approves INV-A-101 | Denied due to different tenant |
| Bình has read scope only, lacks approve scope | 403 at function level |
| Bình approves an already APPROVED invoice | Denied per business state |
| Untrusted-issuer JWT asserts approver role | 401 before domain policy |
| Client_credentials without tenant A delegation | Denied even if client has functional scope |

### 19.2. Service design

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_invoices.approve') " +
    "and hasAuthority('PERM_invoices.approve')"
)
@Transactional
public void approveInvoice(
        UUID invoiceId,
        Authentication authentication) {

    Actor actor = actors.fromTrustedAuthentication(authentication);

    Invoice invoice = invoices.findForUpdateByIdAndTenantId(
            invoiceId, actor.tenantId())
        .orElseThrow(() -> new NotFoundException("Invoice not found"));

    invoicePolicy.requireCanApprove(actor, invoice);

    invoice.markApproved(actor.subjectId());
    invoices.save(invoice);
    audit.recordInvoiceApproved(actor, invoice);
}
~~~

This is **business pseudocode** to adapt to your application's database and framework. Permission decisions can be verified inside the transaction; if **audit** cannot be lost, design an appropriate outbox/event transaction so rolled-back actions are not misrecorded.

**Why is this better than frontend checks?** Any client calling the service goes through function-level and object-level checks. **Why is it not absolute on its own?** You must still ensure methods are called via proxies, all other write paths enforce policies, transactions are consistent, and actor data comes from proper authentication.

## 20. Pre-production design checklist

1. **Credential:** The resource server accepts only appropriate **access tokens**, never confusing ID tokens or refresh tokens.
2. **Token validation:** Signature/introspection, iss, aud, exp/nbf, token type, and sender binding (if applicable) are all verified.
3. **Actor:** Subject, issuer, tenant, and client/delegation are built from trusted sources, never from caller query/body parameters.
4. **Action:** Scopes/roles/permissions are clearly separated and follow **least privilege**.
5. **Object:** Owner, tenant, project, ACL, and state are read from authoritative databases/policy stores.
6. **Default deny:** Missing claims, missing memberships, missing objects, or policy service failures never grant access.
7. **Method interception:** @EnableMethodSecurity is active; not bypassed via self-invocation or non-proxied call paths.
8. **Query scope:** GET one, list, count, search, export, aggregate, and batch all filter with the same policy.
9. **Writes:** Check permissions/state close to the write inside a consistent transaction; use locking/versioning where needed.
10. **Cache:** Cache keys and invalidation bind actor, issuer, tenant, object, permissions, policy version, and TTL per model.
11. **Multi-tenant:** Prevent tenant A tokens from using tenant B objects unless explicitly delegated.
12. **Errors:** 401/403/404 used consistently without leaking existence or sensitive metadata of unauthorized objects.
13. **Audit:** Record key permit/deny events without logging raw tokens/secrets.
14. **Tests:** Cover cross-user, cross-tenant, wrong issuer/aud, token type, missing scope, revocation, concurrent updates, and pagination.
15. **Operations:** Ability to respond when permissions are revoked, tokens leak, or the ACL service is disrupted.

Do not treat the checklist as a "configure once and forget" setup; policies must be reviewed whenever schemas, roles, tenant structures, features, or token issuers change.

## 21. Common misconceptions

**"Having @PreAuthorize(hasAuthority) eliminates BOLA."** False. Function-level scopes/roles do not check per-object permissions.

**"Long, unguessable UUIDs are enough to protect data."** False. UUIDs reduce guessability; they do not replace authorization.

**"The backend only needs to check tenant_id."** Not always. Within the same tenant, owner/project/ACL rules may still restrict access.

**"@PostAuthorize after a method is sufficient even for write operations."** False. Side effects may already have occurred before the return check runs.

**"@PostFilter on every list is safe and fast."** False. Post-load filtering can leak intermediate data, break pagination, and trigger N+1 queries.

**"One method calling an @PreAuthorize method in the same bean is always guarded."** Not guaranteed in proxy-based AOP; self-invocation can bypass the interceptor.

**"A JWT signed by a trusted issuer means all role claims are trustworthy for every API."** False. You must check audience, claim provenance, issuer-specific mapping, and tenant context.

**"A logged-in user should be allowed to access any object whose ID they know."** False. Authentication does not equal ownership.

**"Transactions always eliminate all TOCTOU issues."** Not automatically if policies depend on external records/sources and isolation levels are inadequate.

**"Without a valid access token we can still return 403 to reveal less."** Do not conflate authentication errors with domain authorization. Validate the token before evaluating object rules.

**"With object policies in place, a stolen bearer token is harmless."** False. The token holder can still perform whatever actions the legitimate principal is allowed while the token remains active.

## 22. Self-check questions

1. How does domain object authorization differ from function-level authorization? Explain using **SCOPE_orders.read** and someone else's order.
2. Where does BOLA/IDOR commonly occur? Why don't UUIDs replace permission checks?
3. When should **@PreAuthorize**, **@PostAuthorize**, and **@PostFilter** be used? State each mechanism's limitations.
4. Why can a policy bean checking existsReadableById followed by the service calling findById suffer from TOCTOU?
5. Which queries beyond GET /{id} need query scoping?
6. In Spring proxy-based method security, what risk does self-invocation pose?
7. Why must **issuer, audience, and token type** be verified before turning claims into an Actor or GrantedAuthority?
8. When two issuers share the same sub, how do you avoid colliding identities?
9. What overloads does **PermissionEvaluator** have, and why does it not replace scoped queries?
10. When a caller submits a batch containing both valid and unauthorized objects, how must the API decide its all-or-nothing policy?
11. When membership is revoked while a JWT is still unexpired, how can a policy enforce updated permissions promptly?
12. How does a service account using client_credentials differ from an ordinary user when checking ownership?
13. In invoice approval, why must self-approving one's own invoice still be denied despite having the scope?
14. Why can a Method Security test instantiating a service with **new** fail to actually test @PreAuthorize?
15. How can you prove list and count endpoints do not disclose another tenant's data?
16. What problem do sender-constrained access tokens address, and why don't they automatically grant object permissions?
17. When a policy service times out, what must a safe response guarantee?
18. Propose an integration test with two concurrent requests mutating ACL and object state to catch a race condition.

**Key takeaway:** **Domain object authorization** verifies **whether a principal is allowed to perform an action on a specific resource given tenant, owner, membership, ACL, and business state**. In Spring Security, use **Method Security** as an explicit enforcement layer, combined with **query scoping, domain policies, transactions, data locking/versioning, and negative-case tests**. Never forget token boundaries: **issuer, audience, JWT/opaque access tokens, scopes, revocation, and stolen/replayed token defenses**.

## References

- **Spring Security Reference — Method Security:** @EnableMethodSecurity, @PreAuthorize, @PostAuthorize, @PreFilter, @PostFilter, hasPermission, and interception.
- **Spring Security API — PermissionEvaluator and MethodSecurityExpressionHandler:** extension points for building permission checks.
- **Spring Security Reference — OAuth 2.0 Resource Server (JWT/Opaque):** Authentication, GrantedAuthority, issuer, and token introspection.
- **OWASP API Security Top 10 (2023) — API1: Broken Object Level Authorization:** unauthorized access patterns on API objects.
- **OWASP API Security Top 10 (2023) — API5: Broken Function Level Authorization:** distinction between functional invocation rights and per-object rights.
- **OWASP Authorization Cheat Sheet:** least privilege, deny-by-default, checking permissions on every request, and authorization testing.
- **CWE-639 — Authorization Bypass Through User-Controlled Key:** classification of caller-controlled object reference flaws.
- **NIST SP 800-162 — Guide to Attribute Based Access Control (ABAC):** subject, object, action, environment, and policy model.
- **RFC 7519 — JSON Web Token (JWT):** iss, sub, aud, and JWT claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying opaque token status.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** restricting issuer, audience, and API token types.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting access/refresh tokens and preventing replay.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** limiting reuse of leaked access tokens.
