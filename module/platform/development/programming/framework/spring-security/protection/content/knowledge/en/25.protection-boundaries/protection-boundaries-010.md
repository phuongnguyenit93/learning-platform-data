# Object-Level Authorization in Services to Protect Business Data

In the **Protection Boundaries** chapter of `SPRING_SECURITY_HTTP_PROTECTION`, a core design principle is that **permission to access an endpoint does not mean permission to access every object that endpoint handles**. Spring Security authenticates callers, checks roles or scopes at the HTTP layer, and enforces CSRF, sessions, CORS, security headers, and the HTTP firewall. Yet a system can still leak data if a service accepts an `invoiceId`, `orderId`, `documentId`, or `tenantId` from a client and queries or updates that object without checking permissions on the specific object itself.

This lesson shows how to place the object-level authorization boundary inside the **service** for Spring Security Servlet and Reactive apps: identifying the actor, tenant, resource, action, and business conditions; stopping IDOR/BOLA; checking permissions before reading, returning data, or mutating state; and testing both HTTP flows and internal calls.

## 1. Why HTTP Authorization Alone Is Not Enough

Suppose an invoicing app exposes:

```http
GET /api/invoices/6d7b6c00-0000-4000-8000-000000000002
Authorization: Bearer <access-token>
```

User Alice holds `invoice:read`, yet that ID belongs to Bob's invoice or a different corporate customer (tenant). Checking only the scope is insufficient:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/invoices/**")
    .hasAuthority("invoice:read")
    .anyRequest().authenticated());
```

Because Alice also has `invoice:read`, the request clears that rule. If the service calls `repository.findById(invoiceId)` and returns a DTO right away, Alice can try other IDs to view invoices she does not own. This vulnerability is known as **IDOR (Insecure Direct Object Reference)** or **BOLA (Broken Object Level Authorization)**. Unpredictable UUIDs hinder sequential guessing yet **never replace authorization**: IDs can leak in emails, URLs, logs, history, Referer headers, or other APIs.

The decisive question the server must answer is: **"Is the current user allowed to perform this action on this specific object in the current context?"** Validating a token and checking a broad role cannot answer that.

```mermaid
flowchart TD
    A[HTTP request, job, or message] --> B[Business service]
    B --> C[Obtain Actor from authenticated context]
    C --> D[Look up object scoped by verified tenant]
    D --> E{Object exists and visible?}
    E -- No --> F[Return no data, e.g., 404]
    E -- Yes --> G{Policy allows Actor + Action + Resource?}
    G -- No --> H[Deny access, e.g., 403]
    G -- Yes --> I[Check business state conditions]
    I --> J[Read or mutate state]
    J --> K[Return permitted DTO]
```

This diagram illustrates a common design rather than mandating `403` vs. `404` for every system. In sensitive domains, both nonexistent objects **and** unauthorized objects may need `404` responses to avoid confirming whether an object exists.

## 2. Distinguishing Permission Layers and Trusted Data Sources

Inside a service, an authorization decision typically involves five elements:

| Element | Example | How to Determine Reliably |
| --- | --- | --- |
| **Actor** — who is acting? | Alice, service account, background job | Authenticated identity from Spring Security or an explicit internal job context |
| **Action** — what operation? | `invoice:read`, `invoice:cancel`, `invoice:export` | The business command the service executes |
| **Resource** — which object? | Invoice `INV-2026-002` | Actual record loaded from a trusted data source |
| **Tenant/scope** — which data partition? | Company A, Project P | Tenant verified from token/principal and membership; object's tenant read from DB |
| **Conditions** — in what state? | Invoice is still draft, not closed | Current state and server-side business rules |

Sample policy for reading and canceling invoices:

| Caller | Target Object | Read | Cancel |
| --- | --- | --- | --- |
| Invoice owner with `invoice:read` | Same tenant, owned by caller | Allowed | Only if also holding `invoice:cancel` and valid state |
| Assigned accountant with `invoice:read` and `invoice:finance` | Same tenant, assigned account | Allowed | Depends on separate cancel policy |
| Same-tenant user who is neither owner nor assigned | Colleague's invoice | Denied | Denied |
| User with admin role **in Tenant A** | Invoice in Tenant B | Denied | Denied |
| Unauthenticated user | Any private invoice | Denied | Denied |

This combines **RBAC** (general roles/authorities), **ABAC** (actor, resource, and state attributes), and **ownership/tenant** checks. An `ADMIN` role applies only within its granted scope; never treat a tenant admin role as system-wide unless explicitly specified by business rules.

**Trust boundary:** `invoiceId` in the path, `ownerUserId` in JSON, `X-Tenant-Id`, or `tenantId` in query strings are all client-controlled. Use them to identify *which* target the client wants, never as proof of permission. In multi-tenant apps with tenant switching, the server must verify the user is an active member of the chosen tenant before placing it in the actor context. With Spring Security OAuth2 Resource Server, trust JWT claims only after validating signature, issuer, audience, expiry, and claim semantics—sometimes also re-checking live membership in the database.

## 3. Placing Checks in Services and Narrowing Data Queries

A controller guarded by `hasAuthority('invoice:read')` may still share logic with multiple callers: REST APIs, GraphQL, message listeners, scheduled tasks, batch jobs, or other services. Placing policies in the service gives all callers a shared rule. Note, however, that Spring Security annotations work only when calls cross the corresponding **Spring AOP proxy**; we examine that caveat shortly.

With Spring Security Servlet, first enable method security:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

You can then apply `@PreAuthorize` for coarse functional permissions. The snippet below serves strictly as an **entry check**:

```java
@PreAuthorize("hasAuthority('invoice:read')")
public InvoiceView getInvoice(UUID invoiceId) {
    // INSIDE, you must still verify the invoice belongs to the right tenant/owner.
    // @PreAuthorize here has not verified permission on this specific invoiceId.
}
```

### Sample Service Checking Tenant + Record-Level Permission

Assume an `Actor` mapped from trusted identity holds `userId`, verified `tenantId`, and application permissions. `ActorResolver.current()` resolves the actor from server-side authentication context (never from the request body). `Invoice` has `id`, `tenantId`, `ownerUserId`, `accountId`, status, and `@Version`. The classes below are **illustrative architectural patterns**; adapt entities, DTOs, resolvers, exception mapping, and repositories to your own data model.

```java
public record Actor(UUID userId, UUID tenantId, Set<String> permissions) {
    public boolean has(String permission) {
        return permissions.contains(permission);
    }
}

public interface InvoiceRepository extends JpaRepository<Invoice, UUID> {
    Optional<Invoice> findByIdAndTenantId(UUID id, UUID tenantId);
}

@Service
public class InvoiceService {
    private final ActorResolver actors;
    private final InvoiceRepository invoices;
    private final InvoicePolicy policy;

    public InvoiceService(ActorResolver actors,
                          InvoiceRepository invoices,
                          InvoicePolicy policy) {
        this.actors = actors;
        this.invoices = invoices;
        this.policy = policy;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("hasAuthority('invoice:read')")
    public InvoiceView getInvoice(UUID invoiceId) {
        Actor actor = actors.current();
        Invoice invoice = invoices
            .findByIdAndTenantId(invoiceId, actor.tenantId())
            .orElseThrow(InvoiceNotVisibleException::new);

        policy.assertCanRead(actor, invoice);
        return InvoiceView.from(invoice);
    }

    @Transactional
    @PreAuthorize("hasAuthority('invoice:cancel')")
    public void cancelInvoice(UUID invoiceId) {
        Actor actor = actors.current();
        Invoice invoice = invoices
            .findByIdAndTenantId(invoiceId, actor.tenantId())
            .orElseThrow(InvoiceNotVisibleException::new);

        policy.assertCanCancel(actor, invoice);
        invoice.cancelIfDraft(); // Entity enforces state transitions safely.
        // JPA dirty checking persists on transaction commit.
    }
}
```

Both methods enforce **three layers**: method security blocks missing functional authorities; queries scope to the active tenant; and `policy` checks the actor–resource relationship. Domain state rules inside the entity (`cancelIfDraft`) complement—never replace—authorization policy. Returning `InvoiceView` DTOs explicitly selects exposed fields and prevents accidentally leaking internal columns by returning raw JPA entities.

Typical policy class:

```java
@Component
public class InvoicePolicy {
    private final AssignmentRepository assignments;

    public InvoicePolicy(AssignmentRepository assignments) {
        this.assignments = assignments;
    }

    public void assertCanRead(Actor actor, Invoice invoice) {
        requireSameTenant(actor, invoice);

        boolean owner = invoice.getOwnerUserId().equals(actor.userId());
        boolean assignedFinance = actor.has("invoice:finance")
            && assignments.existsByTenantIdAndAccountIdAndManagerUserId(
                actor.tenantId(), invoice.getAccountId(), actor.userId());

        if (!actor.has("invoice:read") || !(owner || assignedFinance)) {
            throw new AccessDeniedException("Not authorized to read invoice");
        }
    }

    public void assertCanCancel(Actor actor, Invoice invoice) {
        requireSameTenant(actor, invoice);

        boolean owner = invoice.getOwnerUserId().equals(actor.userId());
        // Illustrative policy: only the owner with cancel permission may cancel.
        if (!actor.has("invoice:cancel") || !owner) {
            throw new AccessDeniedException("Not authorized to cancel invoice");
        }
    }

    private void requireSameTenant(Actor actor, Invoice invoice) {
        if (!invoice.getTenantId().equals(actor.tenantId())) {
            throw new AccessDeniedException("Outside data scope");
        }
    }
}
```

`AssignmentRepository` checks assignments **server-side** scoped by tenant; never accept client claims of "I am assigned." Here, an accountant's read access is tied strictly to the invoice's `accountId`. Cancellation is stricter than reading; depending on business rules, you might also add `invoice:finance`, dual-control approval, amount thresholds, or approval workflows.

`InvoiceNotVisibleException` maps to `404` at the HTTP adapter when adopting the convention "no record visible in the current tenant." `AccessDeniedException` typically yields `403` for authenticated users via Spring Security web integration. If policy requires **hiding the existence of unauthorized invoices even within the same tenant**, return a uniform response for both missing and forbidden records consistently across detail, list, and report endpoints.

### Why Filter by Tenant Right in the Repository?

If a service uses `findById(invoiceId)` and compares tenants later, another developer might forget the policy check in a new endpoint. `findByIdAndTenantId` narrows scope upfront, reducing the risk of loading cross-tenant data into memory or shared caches. Still, tenant filtering **alone is insufficient** for within-tenant ownership or assignment checks; `policy` remains mandatory. Sensitive systems may also add database row-level security as an independent layer, ensuring connection tenant context is cleanly set and cleared.

## 4. Choosing Between `@PreAuthorize`, `@PostAuthorize`, and In-Service Policies

Spring Security offers before/after method checks via method security. Pick the approach matching when the system knows the real target object:

| Approach | Best Fit | Caveats to Recognize |
| --- | --- | --- |
| `@PreAuthorize("hasAuthority('invoice:read')")` | Fast rejection of users lacking functional permission | Cannot check object ownership from broad authorities alone |
| `@PreAuthorize("@invoiceAuthz.canRead(authentication, #id)")` | Checking permission on an ID via a policy bean before entering the method | May trigger an extra DB read; ensure tenant, state, and transactional consistency with business queries |
| Policy check after loading entity, **before returning or mutating** | Needs real owner, tenant, account, and state | Every important code path must call the policy; easy to miss in new methods if not centralized |
| `@PostAuthorize("@invoiceAuthz.canRead(authentication, returnObject)")` | Certain **read-only** methods where the return object holds authorization fields | Method already executed before rejection; never use as the sole guard for writes or side effects |
| `@PostFilter` | Filtering small collections in niche cases | Loads unauthorized rows before filtering; breaks query cost, pagination, counts, and caching |

For simple cases, you can write `@PreAuthorize("@invoiceAccess.canRead(authentication, #invoiceId)")` where `invoiceAccess` is a Spring bean checking access for that ID. Yet if that bean checks a record and the service later reloads a modified version, a **time-of-check/time-of-use (TOCTOU)** window opens. Use a shared transaction, locking, optimistic versioning, or conditional updates when strict consistency is required. Above all, `@PostAuthorize` runs **after the method executes**—if the method transferred funds, sent emails, or canceled an invoice, throwing access denied afterward cannot automatically undo external side effects.

Watch out for Spring AOP: calling `this.cancelInvoice(id)` from another method **inside the same class** bypasses the proxy and skips `@PreAuthorize` on `cancelInvoice`; likewise, annotations on private methods are not intercepted. Put guarded methods on Spring beans invoked through proxies, and keep explicit policy checks directly on paths leading to sensitive actions. When using AspectJ weaving, Kotlin, or custom proxy configs, verify interception behavior explicitly.

## 5. Protecting Every Operation on Business Data

Object-level authorization must apply consistently across **reads, writes, listings, searches, exports, and bulk operations**.

**Detail reads:** look up by trusted tenant; verify owner/assignment/group; map to a DTO. Never rely solely on secret IDs or a generic `read` scope.

**Updates:** check permissions on the existing entity **before** applying edits. Never let mappers copy `tenantId`, `ownerUserId`, `approvalStatus`, or `createdBy` from requests without explicit rules. Changing ownership or transferring tenants requires an explicit **transfer** permission verifying both source and destination scopes.

**Deletes / cancellations / approvals:** check states like `DRAFT`, `APPROVED`, and `PAID`, monetary limits, dual control, or separation of duties. Enforce permissions and domain invariants before writing; handle concurrent writes with transactions, `@Version`, or conditional updates.

**Lists and reports:** push authorization predicates into the DB query, e.g., `WHERE tenant_id = :tenantId AND (owner_id = :userId OR ...)`. Fetching a full table and filtering in memory leaks counts, breaks pagination, and wastes resources. `count`, `search`, `aggregation`, `autocomplete`, dashboards, CSV/PDF exports, and suggestion APIs must all enforce the same scope.

**Nested resources:** for `/projects/{projectId}/tasks/{taskId}`, verify the task actually belongs to that project and the caller has access to the task/project. Never check the two IDs independently and assume their relationship matches.

**Bulk operations:** for a list of `invoiceIds`, check **every record** or execute conditional updates/deletes carrying the authorization predicate. Define explicitly whether the whole batch fails atomically or returns per-item results; never let one valid ID mask unauthorized IDs.

**Background jobs and events:** jobs lacking an HTTP request still require an explicit actor/service principal and tenant scope; automated job privileges need their own policy. Never grant every job global admin privileges merely because no user is logged in. When consuming queue messages, authenticate message origins and enforce policies for the current execution context.

### Conditional Updates Under Concurrent Contention

For invoice cancellation, `@Version` on the entity detects two transactions modifying the same version. Alternatively, use a conditional update:

```sql
UPDATE invoice
SET status = 'CANCELLED', version = version + 1
WHERE id = :invoiceId
  AND tenant_id = :trustedTenantId
  AND owner_user_id = :trustedUserId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
```

Updated rows must equal `1`; `0` means missing record, changed state/version, or unmet conditions—never disclose which reason if that leaks record existence. This is a **simplified SQL example**: depending on your DB and rules, access may also join assignments, approvals, or states. If concurrent permission revocation and updates require strict linearizability, coordinate transactions/locks explicitly; `@Version` on the invoice alone does not synchronize with concurrent changes to membership/assignment tables.

## 6. Testing Object-Level Authorization

Tests should verify **specific target objects and business outcomes**, not merely the presence of annotations. Seed at least two tenants, two accounts in the same tenant, one assigned accountant, and one unassigned user. Use fixed IDs or clear fixtures to prove exactly which records are accessed.

| Test Case | Input and Preconditions | Expected Outcome |
| --- | --- | --- |
| Owner reads invoice | Alice reads Alice's invoice in Tenant A with `invoice:read` | Returns expected DTO |
| Same role, wrong owner | Bob in Tenant A (unassigned) has `invoice:read`, reads Alice's invoice | Rejected; zero fields returned |
| Cross-tenant read | Alice in Tenant A requests Tenant B invoice by real ID | Record invisible; e.g., `404` |
| Assigned accountant | Accountant has `invoice:read` + `invoice:finance` and assignment for account | Reads invoices belonging to assigned account |
| Unassigned accountant | Holds `invoice:finance` without assignment to that account | Rejected |
| Missing functional authority | Invoice owner lacks `invoice:read` | Blocked by method security / policy |
| Unauthorized write | Bob attempts to cancel Alice's invoice | Rejected; status, version, and audit unchanged |
| Invalid state transition | Alice owns invoice, yet status is `PAID` | Cancellation rejected with business error |
| Client-chosen tenant | Alice in Tenant A sends `tenant B` header/param | Server ignores unverified input for membership |
| Mixed IDs in batch | 9 valid invoices + 1 Tenant B invoice | Unauthorized ID untouched; batch follows documented contract |
| Internal call paths | Job, GraphQL, or internal service calls same action | Policy enforced for the corresponding actor context |
| Recently revoked access | Accountant assignment revoked before new request | New request blocked after permission store updates |

Example **service integration test** (assuming fixtures and `ActorResolver` map principal `alice` to Tenant A):

```java
@SpringBootTest
class InvoiceAuthorizationIT {
    @Autowired InvoiceService invoiceService;
    @Autowired InvoiceRepository invoices;

    @Test
    @WithMockUser(username = "alice", authorities = "invoice:read")
    void cannotReadInvoiceFromAnotherTenant() {
        UUID otherTenantInvoiceId = Fixtures.TENANT_B_INVOICE_ID;

        assertThatThrownBy(() -> invoiceService.getInvoice(otherTenantInvoiceId))
            .isInstanceOf(InvoiceNotVisibleException.class);
    }

    @Test
    @WithMockUser(username = "bob", authorities = "invoice:cancel")
    void cannotCancelInvoiceOwnedByAlice() {
        UUID aliceInvoiceId = Fixtures.ALICE_DRAFT_INVOICE_ID;
        String initialStatus = invoices.findById(aliceInvoiceId)
            .orElseThrow().getStatus().name();

        assertThatThrownBy(() -> invoiceService.cancelInvoice(aliceInvoiceId))
            .isInstanceOf(AccessDeniedException.class);

        assertThat(invoices.findById(aliceInvoiceId).orElseThrow()
            .getStatus().name()).isEqualTo(initialStatus);
    }
}
```

This uses `@WithMockUser` from `spring-security-test` and AssertJ, assuming `ActorResolver` accepts that test identity. For JWT, OIDC, or custom actor principals, build the **realistic security context** (`jwt()` request post-processor or custom principal factories depending on test type); never assume `@WithMockUser` populates custom tenant claims. Fixture constants and exceptions shown are illustrative names to implement in your app.

At the HTTP adapter, use `MockMvc` with full security configuration to verify error mapping—e.g., `404` for cross-tenant IDs, `403` for same-tenant unauthorized access, and unchanged DB state. For mutations, also verify audit/event/outbox tables: a `403` HTTP response is **not enough** if side effects already occurred. Test detail, list, search, export, and bulk endpoints to catch any path bypassing policy.

### Controlled Attack-Request Verification

An easy reproducible exercise in a test environment:

1. Log in as Alice, create Invoice A, and note its ID; log in as Bob, create Invoice B, and note its ID.
2. Using Bob's token/cookie, call `GET /api/invoices/{idA}`. Confirm Invoice A's details never appear in the response body, headers, or client-visible logs.
3. Using Bob's credentials, send `PATCH`/`DELETE`/`cancel` on ID A; verify Invoice A's record, version, history, and audit trail remain unchanged.
4. Create Tenant C and repeat against Tenant C's IDs. Swap `X-Tenant-Id`/`tenantId` in requests if tenant switching exists, verifying the server checks membership.
5. Exercise lists, search, exports, counts, and nested resources to confirm out-of-scope data never leaks through secondary channels.

Use only test accounts and test data inside isolated environments. When sharing reports or HAR captures, strip tokens, session cookies, and sensitive invoice data.

## 7. Applying This to Spring Security Reactive (WebFlux)

The actor–action–resource rule stays identical in WebFlux, while context retrieval and repository reads must fit asynchronous pipelines. In WebFlux, security context travels in the **Reactor Context**; never rely on `ThreadLocal`-backed `SecurityContextHolder` inside reactive streams.

Enable Reactive method security:

```java
@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfiguration {
}
```

Example service using `ReactiveInvoiceRepository` and `ReactiveActorResolver`, where `current()` returns `Mono<Actor>` from the authenticated context and `policy.canRead()` returns `Mono<Boolean>` without blocking:

```java
@Service
public class ReactiveInvoiceService {
    private final ReactiveActorResolver actors;
    private final ReactiveInvoiceRepository invoices;
    private final ReactiveInvoicePolicy policy;

    // Constructor omitted to focus on authorization flow.

    @PreAuthorize("hasAuthority('invoice:read')")
    public Mono<InvoiceView> getInvoice(UUID invoiceId) {
        return actors.current().flatMap(actor ->
            invoices.findByIdAndTenantId(invoiceId, actor.tenantId())
                .switchIfEmpty(Mono.error(new InvoiceNotVisibleException()))
                .flatMap(invoice -> policy.canRead(actor, invoice)
                    .flatMap(allowed -> allowed
                        ? Mono.just(InvoiceView.from(invoice))
                        : Mono.error(new AccessDeniedException(
                            "Not authorized to read invoice")))));
    }
}
```

`@PreAuthorize` checks functional authority on the method; the repository filters by tenant; and the reactive policy checks ownership/assignment before emitting the DTO. In a real app, add constructors and implement `ReactiveActorResolver`, `ReactiveInvoicePolicy`, repositories, and error mapping. Never call `block()` on the event loop, and never offload `SecurityContext` outside Reactor pipelines without explicit context propagation. For Reactive writes, handle reactive transactions, optimistic locking, and async side effects just as carefully as in Servlet.

Test with `WebTestClient` across distinct identities, verifying 403/404 statuses, returned payloads, and repository state. When testing methods guarded by method security, ensure the bean is Spring-managed, the auth context is attached to the subscription, and the `Mono`/`Flux` is actually subscribed.

## 8. Real-World Bugs and How to Diagnose Them

| Symptom | Common Root Cause | Remediation |
| --- | --- | --- |
| `hasRole('USER')` passes, yet reads other users' data | Role-only check; missing object-level policy | Enforce tenant/owner/assignment checks in the service |
| HTTP controller returns `403`, yet internal callers mutate data | Guarded only request matchers/controllers; internal callers bypass | Place policies in the service; test both direct and HTTP calls |
| `@PreAuthorize` skipped on internal method calls | Self-invocation bypasses Spring AOP proxy | Route calls through Spring bean proxies; keep direct policy calls |
| Detail view is safe, yet search/export leaks data | Secondary query path omits authorization predicate | Share scoping predicates across detail, list, count, export, and bulk |
| Changing `tenantId` in request exposes other tenants | Tenant taken from unverified input | Derive tenant from trusted context and check server-side membership |
| Revoked assignee can still read data | Stale permission/DTO cache or long-lived claims | Review revocation, freshness, invalidation, and tenant/actor cache keys |
| Denied update still emits audit/events | Permission checked after side effects ran | Enforce policy before mutations; use transactions/outbox and test side effects |
| `@PostFilter` returns empty pages despite valid rows existing | Filtering runs after DB pagination | Move authorization predicates into the DB query before pagination |
| Inconsistent `403` vs. `404` responses | Adapters/services map errors differently | Define a clear information-disclosure contract and apply uniformly |

Two areas requiring special care:

- **Caching:** if DTOs or query results are cached solely by `invoiceId`, another user can receive cached data without re-running policy checks. Scope cache keys by tenant, identity/permission group, and assignment state, and invalidate properly when permissions change.
- **Logging and auditing:** log actor ID, tenant, action, resource ID, allow/deny outcome, and correlation ID per security policy while omitting sensitive business fields, access tokens, and cookies. Auditing denials helps detect ID-probing attacks, provided log volume and log access are controlled.

## 9. Design Checklist and Completion Criteria

Before concluding a service protects business data, verify:

1. Identity and tenant come from **verified authentication/authorization context**; any client-selected tenant passes membership checks.
2. Every operation has an explicit policy covering **actor + action + resource + tenant + state**, denying by default when required facts are missing.
3. Database queries scope by tenant—and ownership/assignment when possible—while policies still verify fields known only after loading the object.
4. Authorization runs **before disclosing data, mutating state, or emitting side effects**, covering non-HTTP callers as well.
5. Detail, nested resources, lists, searches, counts, exports, updates, and bulk actions follow the same rules; DTOs expose only permitted fields.
6. Concurrent contention, caching, permission revocation, and `403`/`404` mapping behave consistently per published policy.
7. Tests cover **same-tenant different-owner, cross-tenant, valid/invalid assignments, missing authorities, revoked permissions, invalid states, and zero side effects on denial** across Servlet/MockMvc or WebFlux/WebTestClient.

Service-layer authorization bridges Spring Security's HTTP defenses with real data-ownership rules. A request that passes authentication, CSRF, CORS, and filter chains may read or modify an object only when **server-side business policy** allows that action in the right tenant and state.
