# Edge Cases by Owner, Tenant, and Resource State

> **Chapter:** Testing Strategies  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on object-, tenant-, and lifecycle-level access control using `MockMvc`, `WebTestClient`, and identities configured in `SecurityContext`.

## 1. Why Can the Right Role Still Access the Wrong Data?

A rule like `hasAuthority("ORDER_READ")` answers only part of the question: is the principal allowed to read this type of resource? It does not answer **which order** that person may read.

For example, `an` and `binh` both hold authority `ORDER_READ`. Order `42` belongs to `an`, and order `43` belongs to `binh`. If `binh` changes the ID in the URL from `/api/orders/43` to `/api/orders/42` and still reads order `42`, the application has an object-level authorization vulnerability, commonly called **IDOR** or **BOLA**.

Similarly, two users with the same role belonging to two different tenants must not automatically view the same data. An admin may hold administrative privileges within tenant `acme` yet must not automatically cross into tenant `beta` if policy requires tenant isolation.

Beyond identity and permissions, resource state also governs actions. An order owner can cancel a `DRAFT` order yet cannot cancel a `SHIPPED` order; a staff member can refund a `SETTLED` payment yet cannot refund a second time once it is `REFUNDED`.

This lesson focuses on three dimensions that must be tested together:

- **Owner:** whom does the resource belong to?
- **Tenant / data scope:** which organization, customer, or workspace owns the resource?
- **Resource state:** is the action valid at the current point in the lifecycle?

A test using only `@WithMockUser(roles = "USER")` and asserting `200`/`403` is usually insufficient to prove these dimensions.

## 2. Writing Policy Around the Object, Not Just the URL

Before writing tests, express permissions in terms of attributes:

```text
Decision = Policy(
    principal,
    action,
    resource,
    tenant,
    resourceOwner,
    resourceState,
    requestContext
)
```

Example contract for an order management API:

| Action | Allow Condition | Deny Cases |
|---|---|---|
| Read order | Order owner or staff with read authority in matching tenant | Different owner, different tenant, unshared resource |
| Update shipping address | Order owner, right tenant, order in `DRAFT` or `CONFIRMED` per business rules | Wrong owner/tenant or order already shipped |
| Cancel order | Order owner or assigned support, order in cancellable state | Wrong owner, unassigned support, order already delivered |
| Refund | Staff with `PAYMENT_REFUND` in payment's tenant, payment `SETTLED` | Wrong tenant, missing authority, already refunded, or invalid state |
| Admin view data | Has `ROLE_ADMIN` within granted tenant scope | Admin of another tenant if no cross-tenant permission |

This is an illustrative contract. A product may define system-wide admins or per-tenant admins; it may return `403` or `404` for inaccessible resources. Tests must reflect the chosen policy.

### Separating Three Questions

1. **Authentication:** is the principal authenticated? E.g., `an` is logged in.
2. **Coarse-grained authorization:** does the principal hold permission for this kind of action? E.g., has `ORDER_CANCEL`.
3. **Object-level authorization and state policy:** does the principal have rights over order `42` specifically, in the right tenant and current state?

You can test these three questions at different layers, yet there must be at least one integration path proving they are wired properly to the real endpoint.

## 3. Building Fixtures That Catch Bugs

Good fixtures create objects differing by only one key attribute. For example:

| Resource | Owner | Tenant | State | Notes |
|---|---|---|---|---|
| Order `42` | `an` | `acme` | `DRAFT` | Primary test subject's order |
| Order `43` | `binh` | `acme` | `DRAFT` | Same tenant, different owner |
| Order `44` | `an` | `acme` | `SHIPPED` | Same owner, different state |
| Order `50` | `chi` | `beta` | `DRAFT` | Different tenant |
| Order `51` | null | `acme` | `DRAFT` | Data missing owner, if domain allows |
| Order `52` | `an` | `acme` | `CANCELLED` | Already cancelled |

Sample identities:

| Principal | Authorities | Tenant | Role in Matrix |
|---|---|---|---|
| `an` | `ORDER_READ`, `ORDER_EDIT`, `ORDER_CANCEL` | `acme` | Owner of orders 42, 44, 52 |
| `binh` | `ORDER_READ`, `ORDER_CANCEL` | `acme` | Same tenant, does not own order 42 |
| `chi` | `ORDER_READ`, `ORDER_CANCEL` | `beta` | Different tenant |
| `support-1` | `ORDER_SUPPORT` | `acme` | Support staff assigned per policy |
| `admin-acme` | `ROLE_ADMIN` | `acme` | Tenant-scoped admin |
| `admin-global` | `ROLE_PLATFORM_ADMIN` | System-wide | Cross-tenant admin if policy permits |
| Anonymous | None | — | No identity |

If there is only one user and one order, tests can stay green even when the system ignores owner checks. Pair `42`/`43` proves ownership; pair `42`/`50` proves tenant isolation; pair `42`/`44` proves state enforcement.

For null-owner data, determine whether the domain allows unassigned resources. If not, treat it as corrupted data to handle safely; never let a null check make a resource public.

## 4. Edge-Case Matrix by Owner, Tenant, and State

Assume `GET /api/orders/{id}` allows the order owner and same-tenant admins; `DELETE /api/orders/{id}` requires `ORDER_CANCEL` and the order must be in `DRAFT` status. The session branch enables CSRF for DELETE.

| ID | Principal | Resource | Condition | Expected Outcome |
|---|---|---|---|---|
| O01 | `an` | Order 42 | Right owner, right tenant | Readable `200` |
| O02 | `binh` | Order 42 | Same tenant, different owner | Denied `403`/`404` per contract |
| O03 | `chi` | Order 42 | Different tenant, different owner | Denied; no data leaked |
| O04 | `admin-acme` | Order 42 | Admin in same tenant | Allowed per policy |
| O05 | `admin-acme` | Order 50 | `acme` admin accessing `beta` | Denied if admin is tenant-scoped |
| O06 | `admin-global` | Order 50 | Explicit cross-tenant privilege | Allowed per policy |
| O07 | `an` | Order 44 | Right owner, yet `SHIPPED` state | Cannot cancel; state error per contract |
| O08 | `an` | Order 52 | Right owner, yet already `CANCELLED` | Cannot cancel twice |
| O09 | `binh` | Order 42 | Has `ORDER_CANCEL`, wrong owner; valid CSRF | Denied; no write/gateway/event |
| O10 | `an` | Order 42 | Sufficient permission, right owner, `DRAFT`; missing CSRF | CSRF rejects before business logic |
| O11 | `an` | Non-existent ID | Resource does not exist | `404` per contract |
| O12 | `an` | Order 51 | Null owner or anomalous data | Fail closed; no default access |
| O13 | `an` | Order 42 | Spoofed `ownerId`/`tenantId` sent in request | Server still uses persisted owner/tenant |
| O14 | `binh` | Order 42 | ID changed from own order to another user's | Denied; catches IDOR |
| O15 | `support-1` | Order 42 | Right tenant, yet unassigned | Denied if policy requires assignment |
| O16 | `support-1` | Order 42 | Right tenant and assigned | Allowed if both role and assignment hold |

`O07`/`O08` are denials due to **business lifecycle**, not necessarily authorization failures. You may use `409 Conflict` when the current state forbids the transition. `O02`/`O03` are resource-access denials; a product may use `404` to hide resource existence.

## 5. Testing IDOR: Changing the ID Must Not Bypass Permissions

One of the highest-value tests keeps the principal fixed and changes the resource ID:

```text
Request A:
  principal = binh
  GET /api/orders/43
  order 43 owner = binh
  -> ALLOW

Request B:
  principal = binh
  GET /api/orders/42
  order 42 owner = an
  -> DENY
```

If both requests return `200`, the route may be checking only `ORDER_READ` without checking ownership. If the suite has only Request B without Request A, the endpoint might be blocking everyone and the test would still stay green; the allow/deny pair confirms the policy actually distinguishes owners.

UUIDs or hard-to-guess IDs do not replace authorization. Attackers can obtain IDs via logs, shared URLs, responses, referrers, or other data. Permissions must be enforced server-side for every resource.

### Never Trust Client-Supplied ownerId or tenantId

A payload like:

```json
{
  "ownerId": "an",
  "tenantId": "acme",
  "address": "New address"
}
```

is not proof that the sender is `an` or belongs to tenant `acme`. Identity comes from the authenticated principal; the resource's owner/tenant comes from server-side storage. If an API supports transferring ownership or tenant, that must be a separate business operation with its own permissions and verification workflow.

Tests should attempt sending spoofed owner/tenant values and verify the server does not use those fields to grant permissions.

## 6. Testing Tenant Isolation and Admin Scope

Tenant isolation often spans multiple layers:

- Which tenant does the principal belong to?
- Which tenant does the resource belong to?
- Do repository queries filter by tenant?
- Is an admin restricted to one tenant or platform-wide?
- Can an account belong to multiple tenants, and where is the active tenant resolved from?

A common bug is checking roles while skipping tenant:

```java
// Insufficient if data must be scoped by tenant:
@PreAuthorize("hasAuthority('ORDER_READ')")
public Order read(Long id) {
    return repository.findById(id).orElseThrow();
}
```

Policy may need to verify both authority and tenant/owner. For example, a method-security expression can call a policy bean, or the service can load the resource and check:

```java
@PreAuthorize("hasAuthority('ORDER_READ')")
public Order read(Long id, Actor actor) {
    Order order = repository.findById(id).orElseThrow();

    if (!actor.tenantId().equals(order.getTenantId())) {
        throw new AccessDeniedException("Tenant mismatch");
    }

    if (!actor.hasAuthority("ROLE_ADMIN")
            && !actor.userId().equals(order.getOwnerId())) {
        throw new AccessDeniedException("Not the owner");
    }

    return order;
}
```

This example assumes `Actor` is built server-side from the security context, never accepted straight from a request body. In production, you can use `@AuthenticationPrincipal` in a controller to extract the principal and pass it down, or a `CurrentActor` resolver reading the context.

**Admin does not automatically mean system-wide privilege.** If an `acme` tenant admin may administer only `acme`, test `O05` is mandatory. If the product has cross-tenant platform admins, assign a distinct authority like `ROLE_PLATFORM_ADMIN` and test `O06` separately. Do not overload a single ambiguous `ROLE_ADMIN` string for both scopes.

### Tenant Filtering in Repositories

One way to reduce risk is scoping queries directly at data access, e.g., finding an order by both ID and tenant:

```java
Optional<Order> findByIdAndTenantId(Long id, String tenantId);
```

Yet tenant-filtered queries do not replace owner/role policies. Tests must prove:

- Another tenant cannot fetch the record.
- A different owner in the same tenant is still blocked if policy requires ownership.
- Admins have broader access only within their granted scope.
- Update/delete queries enforce the same tenant boundary, not only read queries.

## 7. Testing State Transitions, Not Just Comparing One Status

Lifecycle-bound resources are often modeled as a state machine. For example, an order:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED
    DRAFT --> CANCELLED
    CONFIRMED --> SHIPPED
    CONFIRMED --> CANCELLED
    SHIPPED --> DELIVERED
    DELIVERED --> [*]
```

Not every transition is valid. An order cancellation policy might require:

- Order owner or assigned support.
- Right tenant.
- Required authority.
- Current status in `DRAFT` or `CONFIRMED`.
- Valid CSRF on the session/cookie branch.
- Transition happens at most once.

Build a state-transition matrix:

| Current State | Action | Principal / Context | Expected |
|---|---|---|---|
| `DRAFT` | Cancel | Owner, right tenant, sufficient permission | Allowed |
| `CONFIRMED` | Cancel | Owner, right tenant, sufficient permission | Allowed per policy |
| `SHIPPED` | Cancel | Owner, right tenant, sufficient permission | State denial |
| `CANCELLED` | Cancel | Owner, right tenant, sufficient permission | Duplicate-transition denial |
| `DRAFT` | Cancel | Non-owner, sufficient general authority | Owner denial |
| `DRAFT` | Cancel | Owner, wrong tenant context | Tenant denial |
| `DRAFT` | Cancel | Owner, missing CSRF | Request-protection denial |

Distinguish denial reasons:

- **403/404:** principal lacks rights on the object.
- **409:** principal has rights, yet current state disallows the action.
- **401:** no valid authentication yet.
- **403 due to CSRF:** invalid request token; owner/state policy not yet proved.

Actual status codes must match the API contract. Crucially, tests must not collapse every denial type into one generic assertion, or it becomes hard to tell which policy blocked the request.

## 8. Building Principals with Matching Tenant/Claims in MockMvc

`@WithMockUser` is convenient for username and authorities, yet its default principal holds no custom tenant. If policy reads `tenantId` from the principal, construct an authentication with the right principal type.

Example model:

```java
public record AppPrincipal(
        String userId,
        String tenantId) implements Principal {

    @Override
    public String getName() {
        return userId;
    }
}
```

Create a request post-processor:

```java
private static RequestPostProcessor actor(
        String userId,
        String tenantId,
        String... authorities) {

    var granted = Arrays.stream(authorities)
        .map(SimpleGrantedAuthority::new)
        .toList();

    var principal = new AppPrincipal(userId, tenantId);
    var authentication =
        UsernamePasswordAuthenticationToken.authenticated(
            principal, null, granted);

    return authentication(authentication);
}
```

Test both owner and tenant dimensions:

```java
@Test
void ownerInSameTenantCanReadOrder() throws Exception {
    mvc.perform(get("/api/orders/42")
            .with(actor("an", "acme", "ORDER_READ")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(42));
}

@Test
void sameTenantButDifferentOwnerCannotReadOrder() throws Exception {
    mvc.perform(get("/api/orders/42")
            .with(actor("binh", "acme", "ORDER_READ")))
        .andExpect(status().isForbidden());
}

@Test
void differentTenantCannotReadOrder() throws Exception {
    mvc.perform(get("/api/orders/42")
            .with(actor("chi", "beta", "ORDER_READ")))
        .andExpect(status().isForbidden());
}
```

This example assumes the app uses `AppPrincipal` in authentication and controller/service read that principal. Imports are omitted. If using `@WithUserDetails` with a custom `UserDetails` or a custom `@WithSecurityContext` annotation, fixtures can be reused in a way suited to the test context.

Do not force the principal to default `User` when production code actually expects `AppPrincipal`; a class-cast error would fail the test due to fixture mismatch rather than policy.

## 9. Testing Endpoints via MockMvc with Real Data at the Repository Layer

A web slice can mock the service to test URL matchers, yet it does not verify owner/tenant policy if that policy lives in the service. For service-level policy, use an integration test keeping the real service and repository, or at least keeping the policy real.

Example endpoint receiving `Authentication` from Spring MVC and passing it to the service:

```java
@RestController
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/api/orders/{id}")
    OrderDto read(
            @PathVariable Long id,
            Authentication authentication) {
        return orders.read(id, authentication);
    }
}
```

Service enforcing the policy:

```java
@Service
class OrderService {

    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderDto read(Long id, Authentication authentication) {
        AppPrincipal actor = (AppPrincipal) authentication.getPrincipal();
        Order order = repository.findById(id).orElseThrow();

        if (!actor.tenantId().equals(order.getTenantId())) {
            throw new AccessDeniedException("Tenant mismatch");
        }

        if (!actor.userId().equals(order.getOwnerId())
                && !authentication.getAuthorities().stream()
                    .anyMatch(a -> a.getAuthority().equals("ROLE_ADMIN"))) {
            throw new AccessDeniedException("Not owner");
        }

        return OrderDto.from(order);
    }
}
```

This is an illustrative example; production code should consider returning `404` to hide resources and handling exceptions via an appropriate handler. Integration tests can seed orders `42`/`43`/`50` in the test DB, send corresponding principals, and assert both responses and persisted data.

With `@SpringBootTest` + `@AutoConfigureMockMvc`:

- Do not mock `OrderService` when the target is policy inside the service.
- Do not disable filters when request security must be checked.
- Use repository test fixtures to seed owner/tenant/state.
- After denied requests, re-read the DB to ensure nothing changed.
- Check the response body does not leak order information.

## 10. Reactive WebFlux: Same Policy, Different Context and Client

In WebFlux, `SecurityWebFilterChain` protects routes; principal and context travel in the Reactor context. When policy needs a tenant, a custom principal can supply the tenant ID:

```java
public record ReactiveActor(
        String userId,
        String tenantId) implements Principal {

    @Override
    public String getName() {
        return userId;
    }
}
```

Build authentication for `WebTestClient` using a matching mock principal:

```java
var auth = UsernamePasswordAuthenticationToken.authenticated(
    new ReactiveActor("binh", "acme"),
    null,
    List.of(new SimpleGrantedAuthority("ORDER_READ")));

client.mutateWith(mockAuthentication(auth))
    .get().uri("/api/orders/42")
    .exchange()
    .expectStatus().isForbidden();
```

This example assumes the endpoint uses a policy reading the actor from the Reactive security context. `mockAuthentication` is the corresponding Reactive helper in `SecurityMockServerConfigurers`; for simple principals needing only username and authorities, `mockUser()` may suffice, whereas custom tenants need an appropriate principal.

If using `@EnableReactiveMethodSecurity`, tests must call a Spring-managed Reactive bean and subscribe to the publisher via `WebTestClient` or Reactor test tools. Never inspect Reactive context using ThreadLocal-based `SecurityContextHolder`.

### Side Effects in Reactive

A publisher executes only when subscribed. When owner/tenant policy denies, tests must prove the data-writing or gateway-calling publisher is never subscribed. For example, use Mockito verification or a test publisher to observe subscriptions.

If the service returns `Mono.error(new AccessDeniedException(...))` before the `repository.save`/gateway branch, tests should assert both error/status and zero interaction with the mutation branch. Never invoke an external API eagerly while building the publisher before checking policy.

## 11. Missing Resources, Null Owners, Deleted Records, and Nested Resources

Boundary cases are often skipped because “normal” fixtures always have valid owners and tenants.

### Non-Existent Resource

`GET /api/orders/999` may return `404`. Do not return `403` for a non-existent ID unless the API specifies that contract. If the system uses `404` for both “does not exist” and “not permitted”, tests must verify both leak no data and responses do not allow ID enumeration.

### Null Owner or Null Tenant

If legacy or badly imported data has a null owner, policy must fail closed. Never write logic like:

```java
if (order.getOwnerId() == null
        || actor.userId().equals(order.getOwnerId())) {
    return true;
}
```

That condition turns ownerless resources into public resources accessible to every user. If the domain legitimately has unassigned resources, explicitly define who may access them (such as tenant admins) and test it separately.

### Deleted or Soft-Deleted Resources

With soft deletion, repositories might still return deleted rows. Tests must clarify:

- Can regular users view deleted resources?
- Can admins restore them?
- Does the API return `404` or a specific status?
- Can update/delete endpoints accidentally operate on already-deleted records?

### Nested Resources and Parent-Child Mismatches

A URL like `/api/accounts/10/orders/42` contains two IDs. You must verify order `42` truly belongs to account `10` and that account belongs to an authorized tenant/principal. Never check permissions only on the parent or only on the child's owner while ignoring the link between them.

Create a mismatched fixture (order 42 belongs to account 11, yet request hits account 10) and assert denial. This is a strong test for catching BOLA on nested routes.

### Shared or Delegated Resources

If an owner shares a document with another user, policy may allow collaborators with `DOCUMENT_READ`. Tests must distinguish owner, shared collaborator, unshared user, and admin. Never conclude every user in the same tenant may view every document.

## 12. Concurrency and TOCTOU: Valid at Read Time Can Be Invalid at Write Time

A subtle bug arises when data changes between the permission check and the mutation:

1. Service reads order `42` and sees owner is `an`.
2. Another transaction moves the order to another tenant or changes its owner.
3. The first request proceeds to write based on stale data.

This is a **TOCTOU** (*time of check to time of use*) risk. Depending on the domain, mitigate it by:

- Performing check and write inside a transaction with appropriate isolation.
- Using optimistic locking with `@Version` to detect concurrent modifications.
- Using pessimistic locking when strict ordering is required and impact has been evaluated.
- Including tenant/owner/state in an atomic conditional update/delete.
- Designing idempotent commands so repeated requests do not mutate multiple times.

Example conditional repository update:

```sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND owner_id = :ownerId
  AND status = 'DRAFT'
```

If updated row count is 0, never assume the operation succeeded; the resource may not exist, no longer belong to that owner/tenant, or have already changed state. The API must map the result per contract without leaking unnecessary information.

Not every unit test can reproduce race conditions. For high-risk areas, write integration/concurrency tests against a real suitable DB with two competing transactions verifying only one transition succeeds.

## 13. Designing a Minimal Yet Bug-Catching Test Suite

For each sensitive action, consider these groups:

| Group | Minimal Example |
|---|---|
| Authentication | Anonymous blocked |
| Coarse permission | Has / lacks authority |
| Owner | Resource owner allowed; non-owner denied |
| Tenant | Same tenant proceeds; different tenant denied |
| Admin scope | Tenant-scoped admin; platform admin if applicable |
| Resource state | Allowed state; disallowed state; already-completed state |
| Resource integrity | Non-existent ID; null owner; nested parent-child mismatch |
| Client tampering | Spoofed `ownerId`/`tenantId` does not alter decision |
| Side effects | Denied request makes no DB write, gateway call, or event |
| Concurrency | No write based on stale owner/state when risk requires |

You do not need to multiply all combinations into hundreds of tests. Keep pairs differing by one attribute plus high-impact boundaries. Every important policy must have an allowed control case; if every test is denied, the system might simply be blocking everything rather than enforcing the right permissions.

A test must turn red when:

- The owner check is removed.
- The tenant check is removed.
- A tenant admin role turns into system-wide privilege.
- Cancelling a shipped order is allowed.
- Client-supplied `ownerId`/`tenantId` is trusted.
- Parent-child relationship checks are omitted.
- Concurrent state modifications go unchecked (when in scope).

## 14. Practice Exercise: Multi-Tenant Documents

A document management application exposes:

- `GET /api/tenants/{tenantId}/documents/{documentId}`: document owner or shared collaborator with `DOCUMENT_READ` may view within the matching tenant.
- `PATCH /api/tenants/{tenantId}/documents/{documentId}`: document owner with `DOCUMENT_EDIT` may edit when the document is in `DRAFT` status; web sessions require CSRF.
- `POST /api/tenants/{tenantId}/documents/{documentId}/archive`: only tenant admin or owner may archive; document must not already be `ARCHIVED`.
- Platform admins hold a separate cross-tenant permission.

Create minimal fixtures:

- Document `D1` owned by `an`, tenant `acme`, `DRAFT`.
- Document `D2` owned by `binh`, tenant `acme`, `DRAFT`.
- Document `D3` owned by `chi`, tenant `beta`, `DRAFT`.
- Document `D4` owned by `an`, tenant `acme`, `ARCHIVED`.
- A collaborator shared on `D1` with read permission but no edit permission.

Write at least 12 tests covering:

1. Owner reads their own document.
2. Same-tenant, different-owner, unshared user is denied.
3. Shared collaborator can read yet cannot edit.
4. Different-tenant user is denied despite holding `DOCUMENT_READ`.
5. `acme` admin cannot automatically read `beta` documents if policy restricts to tenant.
6. Platform admin accesses cross-tenant per separate privilege.
7. Owner edits `DRAFT` document with valid CSRF.
8. Owner missing CSRF is blocked and document stays unchanged.
9. Owner editing an `ARCHIVED` document is denied per state policy.
10. Client sending spoofed `tenantId`/`ownerId` does not bypass permissions.
11. Nested route with mismatched tenant ID for the document is denied.
12. Two concurrent archive requests do not produce two archive events or two invalid mutations.

For each test, state the denial layer (filter chain, method security, or resource policy), HTTP status per contract, whether body leaks data, and DB/event state after the request.

**Completion criteria:** The test suite distinguishes resource-type permissions from object-level permissions, tests owner and tenant independently, verifies valid state transitions, and catches ID spoofing or race conditions. Only then do edge-case tests protect real data rather than merely proving a role can call a URL.
