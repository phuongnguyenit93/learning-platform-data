# ORM does not replace authorization: a safe query does not mean authorized access

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish **SQL/HQL injection prevention** from **authentication** (verifying identity) and **authorization** (checking access permissions).
2. Explain why an ORM like Hibernate/JPA can produce parameterized queries and still return or update records unauthorized for the caller.
3. Identify **IDOR/BOLA**, cross-tenant access flaws, mass assignment, and authorization defects across entity relationships, repositories, and bulk updates.
4. Design query methods with **principal-scoped data access** and service-layer permission checks, including when using JPQL/HQL, Criteria API, or Spring Data JPA.
5. Distinguish defense layers: input type validation, parameter binding, object-level permission checks, updatable field limits, database privileges, and testing.
6. Build tests proving user A cannot read or modify user B's resources, even when IDs and HQL parameters are valid.

## 1. ORMs handle data mapping; authorization decides who may do what

**ORM (Object-Relational Mapping)** maps entities in code to tables and rows in a database. For instance, Hibernate/JPA can translate:

```java
Order order = entityManager.find(Order.class, orderId);
```

into a query fetching the row with that primary key. Developers avoid writing every SQL statement manually, yet the ORM **does not inherently know** whether the logged-in user is permitted to read that order.

Three concerns must be separated clearly:

| Concern | Security question | Typical mechanism |
| --- | --- | --- |
| **SQL/HQL injection** | Can input alter query grammar? | Bind parameters, Criteria API, proper query builders; avoid raw HQL/SQL concatenation |
| **Authentication** | Which user or service is calling? | Verified sessions/tokens, identity providers |
| **Authorization** | Is this identity allowed to read, edit, delete, or act on this specific resource? | RBAC/ABAC, ownership checks, tenant membership, service/query policies |

For example, `findById(845)` uses a structured ORM API and has no inherent injection vulnerability from a parsed integer. However, if order 845 belongs to someone else and the endpoint still returns it, that is **Broken Object Level Authorization (BOLA)**, often called **IDOR** when accessed via object identifiers.

Thus, **preventing injection does not prevent unauthorized access**. Even HQL with spotless `setParameter()` calls can return all invoices of another organization if the query lacks authorization bounds.

## 2. Data boundaries in an ORM-backed application

```mermaid
flowchart TD
    A["HTTP / mobile / webhook: untrusted data"] --> B["Parser + schema/type validation"]
    B --> C["Authenticate principal from session/token"]
    C --> D["Determine tenant/role/policy"]
    D --> E["Service checks action and object scope"]
    E --> F["Repository: HQL/JPQL/Criteria with bound values"]
    F --> G["Database and access controls"]
    G --> H["DTO/response with permitted fields only"]
```

In this model, the security boundary does not sit on a single `repository.findById(...)` call. Determine:

- Who is the **Principal**? Where is it sourced and is it verified?
- What is the **Action**? Read, create, update, delete, approve invoice, export data, or traverse relationships?
- Which **Object** is targeted? Who owns it, which tenant does it belong to, what is its current state?
- How does the **Policy** decide? Owner only, tenant member, scoped administrator, or shared collaborator?
- Can **Queries** have syntax altered by input? Are data parts properly bound?
- Does the **Response** expose unauthorized fields or associations?

A request arriving over HTTPS, an API gateway, or an official mobile app **does not** prove authorization. Client-supplied headers like `X-User-Id`, `X-Role`, and `X-Tenant-Id` must never automatically become trusted identity or permission proof.

## 3. A JPQL/HQL query safe in syntax yet broken in authorization

Suppose `GET /api/orders/{id}` uses Spring Data JPA:

```java
@GetMapping("/api/orders/{id}")
public OrderDto getOrder(@PathVariable Long id) {
    Order order = orderRepository.findById(id)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    return OrderDto.from(order);
}
```

In this example, `findById` does not concatenate `id` into arbitrary SQL, so it is **not a typical SQL injection flaw**. Yet the code lacks authorization checks: if user A guesses or knows user B's order ID, the query can still return B's order.

A similar flaw occurs with bound JPQL:

```java
// CORRECT binding, MISSING authorization.
TypedQuery<Order> query = entityManager.createQuery(
    "SELECT o FROM Order o WHERE o.id = :orderId",
    Order.class
);
query.setParameter("orderId", orderId);
Order order = query.getSingleResult();
```

Placeholder `:orderId` only keeps the **value** separate from **JPQL/HQL syntax**. It does not add `owner_id`, tenant, or role constraints. A user can submit a completely valid `orderId` that they are not authorized to access.

**Principle:** a query can be immune to injection and still represent a critical authorization vulnerability.

## 4. Constraining queries to the authenticated principal

For a rule like "users may only view their own orders," one design constrains repository results **to the owner's scope**:

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    @Query("""
        SELECT o FROM Order o
        WHERE o.id = :orderId
          AND o.owner.id = :ownerId
        """)
    Optional<Order> findOwnedOrder(
        @Param("orderId") Long orderId,
        @Param("ownerId") Long ownerId
    );
}
```

The method uses **JPQL** syntax: `Order` and `o.owner.id` reference mapped entities/properties, not physical table/column names. `orderId` and `ownerId` values are passed as bound parameters.

The service reads the user ID from the **verified principal**, never from the request body:

```java
@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderDto getMyOrder(long orderId, long authenticatedUserId) {
        Order order = orders.findOwnedOrder(orderId, authenticatedUserId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND)
            );
        return OrderDto.from(order);
    }
}
```

The controller **extracts identity solely from the authentication system**:

```java
@GetMapping("/api/orders/{id}")
public OrderDto getMyOrder(
        @PathVariable long id,
        @AuthenticationPrincipal CurrentUser principal) {
    return orderService.getMyOrder(id, principal.id());
}
```

`Order`, `OrderDto`, `CurrentUser`, and the annotations/authentication config here are illustrative Spring components. Real systems must configure entity mappings, security settings, exception handling, and JWT/session verification properly. Never let a controller construct `CurrentUser` from an arbitrary header.

When no order is found within allowed scope, returning `404` helps avoid disclosing the existence of out-of-scope objects. Some APIs return `403`; the choice depends on contract and information-disclosure policy. What is mandatory is **never returning unauthorized data**.

### Why enforce authorization scope directly in the query?

If a system calls `findById(id)` and checks the owner afterward, intermediate code might inadvertently read or log sensitive attributes before the check. A query already scoped by owner reduces exposure and supports consistency.

However, **scoped queries do not cover every policy**. A user might have shared access, revoked privileges, a locked account, or read-only rights without edit rights. Therefore, the service must still check **action and business conditions**, not just `owner_id`.

## 5. Multi-tenant authorization: schemas and tenants do not automatically equal permissions

In multi-tenant SaaS, a principal may belong to several organizations; some roles only read data while others have write access. Example:

```json
{
  "tenantId": "tenant-b",
  "orderId": "ord-42"
}
```

You cannot conclude the caller has access simply because `tenantId` is a valid string or exists. The server must check:

1. Does the authenticated principal hold permissions inside the chosen tenant?
2. Do those permissions cover the **current action**?
3. Does order `ord-42` actually belong to the chosen tenant?
4. Are there extra constraints such as department, project group, owner, or order status?

In a **shared-table** model, the repository can add the predicate:

```java
@Query("""
    SELECT o FROM Order o
    WHERE o.id = :orderId
      AND o.tenant.id = :tenantId
    """)
Optional<Order> findByIdInTenant(
    @Param("orderId") Long orderId,
    @Param("tenantId") Long tenantId
);
```

`tenantId` passed to the query **must only be used after the service verifies the principal's permissions for that tenant**. With read-only permission, edit endpoints must still deny access. Likewise, never accept `tenantId` from a request as the default owner when creating objects.

In **schema-per-tenant** or **database-per-tenant** models, the ORM may route schemas/connections dynamically based on tenant context. Technically accurate routing **does not prove authorization**; the tenant context must come from an authenticated source and be validated, avoiding session/connection leaks across requests. Applications using Hibernate filters or multi-tenancy providers must ensure every path—HTTP, batch, background jobs, native SQL—applies the proper tenant context.

## 6. Authentication, RBAC, ABAC, and object-level permissions

**Authentication** proves who sent the request. **RBAC (Role-Based Access Control)** models permissions by role; **ABAC (Attribute-Based Access Control)** also evaluates attributes of the principal, resource, action, and environment.

Example invoice-read policy:

```text
Allow invoice.read if:
  principal is authenticated
  and principal holds active membership in invoice.tenant
  and role grants invoice.read
  and invoice is not restricted by state/additional policy.
```

An annotation like `@PreAuthorize("hasAuthority('invoice:read')")` can check **functional permission**, yet does not verify whether a specific invoice belongs to an authorized tenant. For object-level authorization, the service must inspect the object or invoke a resource-aware policy engine.

A sound baseline is **deny by default**: if principal, tenant, or permission details are incomplete, deny access. When new features are added, never default to unrestricted visibility.

An important reminder: **administrative roles also need scoping**. "Admin of tenant A" does not mean "admin of all tenants." The backend must never rely on a bare `admin` label without verifying its source and scope.

## 7. ORMs remain vulnerable to HQL/JPQL injection if query strings are concatenated

An ORM does not make every API safe regardless of how it is invoked. HQL/JPQL remains a query language with its own syntax:

```java
// UNSAFE: input becomes HQL syntax.
String hql =
    "FROM Order o WHERE o.status = '" + requestStatus + "'";
List<Order> result = session.createQuery(hql, Order.class)
    .getResultList();
```

The fix: keep HQL structure fixed and bind values:

```java
String hql = "FROM Order o WHERE o.status = :status";
List<Order> result = session.createQuery(hql, Order.class)
    .setParameter("status", validatedStatus)
    .getResultList();
```

And if the feature requires restricting to the principal's orders:

```java
String hql =
    "FROM Order o WHERE o.status = :status " +
    "AND o.owner.id = :ownerId";
List<Order> result = session.createQuery(hql, Order.class)
    .setParameter("status", validatedStatus)
    .setParameter("ownerId", authenticatedUserId)
    .getResultList();
```

Two distinct issues are addressed on separate lines: `setParameter` reduces **HQL injection** risk; `o.owner.id = :ownerId` restricts **data visibility**, provided `ownerId` comes from a trusted principal.

### Risks in raw SQL and escape hatches

Hibernate/JPA provides native queries, `createNativeQuery`, and many libraries expose `raw()`, `literal()`, expression fragments, or dynamic sorting. If code feeds input directly into those syntax channels, the ORM cannot automatically rescue the query.

```java
// UNSAFE: string concatenation in native SQL.
String sql =
    "SELECT id FROM orders WHERE owner_id = " + requestOwnerId;
entityManager.createNativeQuery(sql).getResultList();
```

For dynamic SQL queries, bind values through driver/ORM APIs; allowlist identifiers, operators, and `ORDER BY` expressions. Beyond injection defense, owner/tenant constraints in native SQL must still enforce authorization accurately.

## 8. Dynamic ORDER BY: valid syntax choices do not grant access rights

An order-listing API may allow `sort=newest|oldest|amount`. Value placeholders normally cannot replace column names or sort directions as syntax. Thus, the server must define a fixed set of choices:

```java
String orderBy = switch (sortKey) {
    case "newest" -> "o.createdAt DESC";
    case "oldest" -> "o.createdAt ASC";
    case "amount" -> "o.totalCents DESC";
    default -> throw new IllegalArgumentException("Unsupported sort");
};

String hql =
    "SELECT o FROM Order o WHERE o.owner.id = :ownerId " +
    "ORDER BY " + orderBy;
List<Order> orders = entityManager.createQuery(hql, Order.class)
    .setParameter("ownerId", authenticatedUserId)
    .getResultList();
```

Concatenating `orderBy` only inserts one of three **server-owned constant HQL fragments**, unlike concatenating raw `sortKey` from the request. The example uses Java switch-expression syntax in supported Java versions.

Even when using Spring Data `Sort` or `Pageable`, restrict allowed sort properties. Structured APIs prevent many injection forms, yet never assume clients are authorized to reference **every property or association** on an entity. Also bound page size and page count to prevent expensive queries.

## 9. Mass assignment: ORM writes fields users are forbidden to edit

A profile-update endpoint might receive JSON and map it straight into an entity:

```java
// DANGEROUS DESIGN: accepting entity from request and saving unchecked.
@PutMapping("/api/users/{id}")
public User update(@PathVariable Long id, @RequestBody User input) {
    input.setId(id);
    return userRepository.save(input);
}
```

If the entity has fields like `role`, `isAdmin`, `tenant`, `accountBalance`, or `owner`, a client can try supplying them in JSON. Even though those fields match Java types, **the user may not be authorized to modify them**.

Defend using an **allowlist of editable fields**:

```java
public record UpdateProfileRequest(
    String displayName,
    String phone
) {}

@Transactional
public ProfileDto updateMyProfile(
        long authenticatedUserId,
        UpdateProfileRequest input) {
    User user = userRepository.findById(authenticatedUserId)
        .orElseThrow(() ->
            new ResponseStatusException(HttpStatus.NOT_FOUND)
        );

    String displayName = validateDisplayName(input.displayName());
    String phone = validatePhone(input.phone());

    user.setDisplayName(displayName);
    user.setPhone(phone);
    // Do not accept role, tenant, balance, or isAdmin from the body.
    return ProfileDto.from(user);
}
```

`validateDisplayName`, `validatePhone`, and `ProfileDto` are illustrative components to define per business rules. In Spring/JPA, managed entities inside a transaction are usually synchronized via **dirty checking**, avoiding passing raw request objects to `save`. What matters is assigning only permitted fields and always identifying the target entity from the principal or via authorization checks.

Input DTOs must never confer privileges by themselves. An admin endpoint can use a distinct DTO, yet must check **properly scoped** roles before accepting sensitive field updates.

## 10. Entity relationships, lazy loading, and out-of-scope data exposure

ORMs make navigating associations effortless:

```java
Order order = orderRepository.findById(orderId).orElseThrow();
Customer customer = order.getCustomer();
List<Payment> payments = order.getPayments();
```

These calls can query extra tables or initialize lazy associations. If code checks authorization on `Order` yet **fails to evaluate permissions on associations**, responses may leak customer phone numbers, payment histories, staff details, or another tenant's data.

Situations requiring vigilance:

- Returning entities directly through a JSON serializer, causing unintended associations to be serialized.
- `JOIN FETCH`, entity graphs, or projections loading more fields than the user may see.
- Misconfigured tenant/owner associations pointing to objects from another organization.
- A mapper accessing lazy relations **before** the service completes authorization checks.
- Attachment-download APIs using relation IDs without checking document permissions.

Solution: return **explicit response DTOs**, select only fields required for the feature, enforce object and relation permissions, and test actual serialized output. **Lazy loading is a data-fetching strategy, not an authorization control.** Toggling lazy loading on or off does not fix a flawed access policy.

### Pitfalls in count, search, and export

Not only detail views need authorization. A `countAll()`, autocomplete, global search, or CSV export API can reveal record counts, customer names, or total revenue of another tenant. `count` queries and reports must enforce the exact same authorization scope.

If a detail query has `WHERE tenant_id = :tenantId` while pagination's `count` query omits it, the response leaks metadata. When pagination relies on repository-generated count queries, verify they preserve the right authorization predicates.

## 11. Bulk UPDATE/DELETE and write paths that bypass permission checks

ORMs support bulk operations for efficiency:

```java
// DANGEROUS: updates by ID without constraining an authorized actor.
@Modifying
@Query("UPDATE Order o SET o.status = :status WHERE o.id = :id")
int changeStatus(@Param("id") Long id, @Param("status") Status status);
```

If an endpoint only accepts `id` and invokes this method, a user can update someone else's order. Binding parameters prevents HQL injection, yet does not fix the permission flaw.

Defensive design:

```java
@Modifying
@Query("""
    UPDATE Order o SET o.status = :newStatus
    WHERE o.id = :orderId
      AND o.owner.id = :ownerId
      AND o.status = :expectedStatus
    """)
int updateOwnedOrderStatus(
    @Param("orderId") Long orderId,
    @Param("ownerId") Long ownerId,
    @Param("expectedStatus") Status expectedStatus,
    @Param("newStatus") Status newStatus
);
```

The service must **verify permission to change status**, state-transition rules, and identity. Affected row count must also be checked:

```java
@Transactional
public void cancelMyOrder(long orderId, long authenticatedUserId) {
    int changed = orders.updateOwnedOrderStatus(
        orderId,
        authenticatedUserId,
        Status.PENDING,
        Status.CANCELLED
    );
    if (changed != 1) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
}
```

This is a simple business example; real policies might check cancellation permissions by role, cutoff times, or linked records. Bulk JPQL updates also differ from entity lifecycles (e.g., the persistence context does not auto-sync as with a managed entity). Production systems must manage transactions, `flush`/`clear` appropriately, and test race conditions.

Bulk deletes, native updates, scheduled jobs, and `deleteAllInBatch` calls must be audited under the same principles. **Default repository methods do not enforce object-level authorization.**

## 12. Hibernate filters, soft deletes, and multitenancy: supporting tools, not guarantees

Some systems use Hibernate filters, `@Where`/entity restrictions, soft deletes, or tenant resolvers to inject predicates automatically. They can reduce duplicated conditions, yet should never be treated as the sole authorization layer without verifying exact coverage.

For instance, a Hibernate filter may be enabled in a session for the current tenant; if a new session lacks the filter, a reporting job uses native SQL bypassing filters, or a background job lacks tenant context, the same entity can be accessed wider than intended.

Check:

1. Where are filters activated and are they always enabled prior to queries?
2. Which access paths obey the filter: JPQL, lookup-by-key, associations, native SQL, bulk updates, caches, or background jobs?
3. Does tenant context come from a verified principal or a client-supplied request variable?
4. Can sessions/connection pools retain the previous request's tenant or role?
5. Which code paths intentionally run cross-tenant? Who is authorized to invoke them and are they audited?

For soft deletes, hiding deleted rows **does not mean those rows no longer need permission checks**. Restores, historical reads, reports, or native queries must still obey access policies.

**No Hibernate feature automatically understands all business policies.** Test the actual behavior of your deployed library version rather than relying on annotation names or default assumptions.

## 13. Authorization in implicit APIs and secondary paths

Flaws frequently appear outside primary detail-read endpoints:

| Path | Typical flaw | Required control |
| --- | --- | --- |
| `findById` | Accessing objects by guessable ID | Scope by principal/tenant or post-load policy |
| `findAll`, search | Returning entire tenant or system | Authorization predicates in query, field caps |
| `count`, pagination | Leaking out-of-scope record counts | Count query shares identical scope |
| `save`, merge, data binding | Editing unauthorized role/owner/tenant | Input DTOs, field allowlists, permission checks |
| Bulk `UPDATE`/`DELETE` | Mutating another owner's data | Authorization predicates, affected-row checks |
| Entity relationships | Exposing sensitive associations | DTOs, object/relation authorization |
| Exports/reports | Bypassing standard list scopes | Unified policy with data-view APIs |
| Background jobs | Missing user context, broad service account | Explicit job permissions, auditing, tenant bounds |
| Native queries | Bypassing ORM filters or faulty binding | SQL parameterization and explicit permission predicates |
| Caching | Cache keys missing principal/tenant | Scope cache keys by permissions, verify invalidation |
| File/attachment downloads | Mapping ID to storage key without owner check | Verify document access, bounded storage APIs |

These paths often emerge as features grow: a generic repository gets reused across admin pages, ops tools, and user APIs. Therefore **enforce authorization at the service boundary**, avoiding reliance on assumptions like "this repository is only called by a controller that already checked."

## 14. Architecture for consistent authorization

An easily auditable design separates responsibilities cleanly:

```mermaid
flowchart LR
    C["Controller: parse request"] --> A["Authentication context"]
    A --> S["Service: action + object policy"]
    S --> R["Repository: scoped JPQL/HQL/Criteria"]
    R --> DB["Database / optional RLS"]
    S --> DTO["DTO: permitted fields only"]
```

**Boundary validation** checks `id` types, enums, lengths, lists, and canonicalization. **Authentication** attaches a trusted identity. **Services** enforce actions and policies. **Repositories** execute queries strictly within allowed scope and keep inputs parameterized. **Response mapping** prevents unintended ORM associations from leaking.

Depending on the application, parts of policy enforcement can live in domain services, query predicates, Spring Method Security, policy engines, or DB RLS. Most importantly, define **a single source of truth for authorization**, keep it consistent across all endpoints, and avoid duplicate yet conflicting checks.

### How does database RLS help?

In PostgreSQL, **Row-Level Security (RLS)** can constrain accessible rows per database policy. It is a useful *defense in depth* layer, particularly in shared-table multi-tenant models. Still, manage database roles, roles capable of bypassing RLS, how tenant context enters sessions/transactions, and connection-pool lifecycles. RLS cannot verify HTTP tokens automatically unless the application designs a trusted mechanism to propagate identity to the DB.

An application can combine ORM parameterization + service authorization + RLS to limit blast radius if one layer fails; never treat any single layer as a full substitute for the other two.

## 15. Misconceptions to avoid

| Misconception | Why it is wrong | Correct view |
| --- | --- | --- |
| "ORM stops SQL injection, so we're secure" | HQL/SQL injection and BOLA are separate issues | Bind values **and** check object permissions |
| "IDs are random UUIDs, so no permission check needed" | IDs leak via logs, shares, URLs, or other data | Enforce permissions on every request |
| "`findById` uses parameters, so it can't leak data" | Query still fetches by unscoped ID | Add owner/tenant conditions or policy |
| "Having `@PreAuthorize` on a role is enough" | Functional role does not prove per-object rights | Check object/tenant and action |
| "Frontend-sent TenantId is trustworthy" | Clients can tamper with requests | Verify membership, then constrain queries |
| "Entity has Java types, so body is valid" | Clients can assign sensitive fields via binding | Input DTOs and field allowlists |
| "Lazy loading protects associations" | Lazy only controls fetch timing | Object/relation authorization and DTOs |
| "Hibernate filters are always active" | May be disabled or skipped on some paths | Test and manage lifecycle/context |
| "Bulk update uses bind parameters, so it's allowed" | Predicate may lack owner/tenant | Check permissions and affected rows |
| "DB returned data, so we can serialize the entity" | Entity may hold unauthorized fields/relations | Output DTOs and inspect actual payloads |
| "Admin means access to all tenants" | Roles can be scope-restricted | Verify both role and scope |

## 16. Testing to prove ORMs do not bypass authorization

Seed fixture data for **at least two principals and two tenants** in an authorized test environment. A test suite should cover happy paths, object-level scopes, write actions, secondary paths, and parameter binding.

| Test case | Operation | Expected outcome |
| --- | --- | --- |
| Reading own order | A fetches order A by ID | Succeeds with authorized data |
| Reading another's order | A fetches valid order B by ID | Never returns order B; 403/404 per policy |
| Guessable/leaked UUID/ID | A uses B's ID leaked via a link | Still denied |
| Cross-tenant read | Member of tenant A submits tenant B | Neither queries nor returns B's data |
| Read-only role | Read-only user tries updating/cancelling | Denied even if ID belongs to tenant |
| Sensitive fields in JSON | Adds `role`, `ownerId`, `tenantId` | Disallowed properties remain unchanged |
| Bulk update | A submits B's ID | Affected rows = 0 or denied |
| Associations/serializer | Views order A linked to sensitive relations | Response exposes no out-of-scope fields |
| Search/export/count | A calls aggregate APIs | Results reflect only A's permitted scope |
| HQL with special chars | `status` contains quotes, SQL chars | HQL syntax unaltered; validation/binding holds |
| Dynamic sorting | Submits unknown property/expression | Rejected outside allowlist |
| Native SQL | Endpoint runs raw SQL | Still binds and enforces permission predicates |
| Hibernate filter/session | Alternates requests A/B on pool | Does not retain prior request's tenant context |
| Background job | Tenant export via queue | Tenant context verified; no cross-tenant export |
| Cache | Same ID accessed by two principals | Never serves unauthorized cached response |

### Spring Boot service test example

```java
@Test
void ownerCannotReadAnotherUsersOrder() {
    long orderBelongingToBob = 2002L;
    long aliceUserId = 1001L;

    assertThrows(
        ResponseStatusException.class,
        () -> orderService.getMyOrder(orderBelongingToBob, aliceUserId)
    );
}
```

This test merely illustrates the assertion; fixtures must **actually** create Bob's order and principal Alice in the test database (or mock repository behavior accurately), otherwise the test can false-pass simply because the order does not exist. Prefer integration tests with a populated database to prove permission predicates hold, paired with controller tests verifying the authenticated principal comes from the security context rather than the request body.

A solid test asserts **no data returned**, **no state modified**, and **no information leaked via responses**. For bound ORM queries, parameter binding can be observed in test environments without logging real tokens or PII.

## 17. Practice scenario: report exports and invoice approvals

An application defines three roles per tenant: `viewer`, `editor`, and `manager`. A client sends:

```http
POST /api/invoices/845/approve HTTP/1.1
Authorization: Bearer <token-of-viewer-in-tenant-a>
Content-Type: application/json
X-Tenant-Id: tenant-b

{"approverId":9001,"approved":true}
```

The controller uses `invoiceRepository.findById(845)`, sets `approved` from the request, and calls `save(entity)`. The system also allows exports via `findAll()`. The ORM uses parameterized SQL with no raw SQL concatenation.

**Question:** Why is there still a vulnerability despite having no SQL injection? Design fixes covering queries, services, and responses.

**Suggested answer:**

1. The endpoint never checks whether `viewer` has **approval permission**. That is an action-level authorization flaw, independent of SQL injection.
2. Client-sent `X-Tenant-Id` does not prove permission for tenant B. The service must verify the principal's tenant membership and role inside that tenant.
3. `findById(845)` does not ensure the invoice belongs to an authorized tenant; the query must scope by verified tenant, or the service must enforce object policy before acting.
4. `approverId` must never come from the request body as the approver's identity. If only the current user may approve, derive it from the principal; if delegation is allowed, enforce a dedicated policy.
5. Never let clients write arbitrary `approved` states outside business workflows. The service chooses state transitions based on authorized actions, checking pre- and post-update states.
6. `findAll()` for exports can leak all data. Exports must scope by tenant, role, and permitted fields, bound sizes, and record proper audit logs.
7. For `save` or bulk updates, check affected rows/transactions and reject raw entities from request bodies. Build DTOs holding only business fields actually allowed to be submitted.
8. Add tests with viewer and manager principals across tenants A and B; verify query scoping, denial on wrong roles, and absence of other-tenant data in exported files.

Sketch of a scoped query:

```java
@Query("""
    SELECT i FROM Invoice i
    WHERE i.id = :invoiceId
      AND i.tenant.id = :tenantId
    """)
Optional<Invoice> findInTenant(
    @Param("invoiceId") Long invoiceId,
    @Param("tenantId") Long tenantId
);
```

This repository method is only one guard layer. Before calling it, **the service must verify the current user holds `invoice.approve` in the chosen tenant**, then verify additional business rules; `tenantId` must never come straight from an unverified header. After verification, state can update inside a transaction and return a DTO containing only data the caller may view.

## Key takeaways

**ORMs/Hibernate/JPA do not replace authorization.** Using repositories, parameterized HQL/JPQL, or typed entities reduces database boilerplate and SQL/HQL injection when APIs are used right, yet does not answer "is this person permitted to view or modify this object?" Authenticate principals, check **properly scoped** roles and tenants, enforce object- and action-level policies, restrict updatable fields and returned data, and guard bulk operations, relationships, exports, and background jobs. Combine these with query parameterization, schema validation, least-privilege DB roles, output encoding, and cross-principal/cross-tenant testing to preserve trust boundaries from API to database.
