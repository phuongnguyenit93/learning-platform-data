# Analyzing Authorization Controls at Endpoints, Methods, and Data Objects

In Java/Spring applications, authorization is not merely checking whether a user is logged in. A request traverses the **Spring Security filter chain**, enters a **controller**, invokes a **service method**, and ultimately queries or modifies a **data record**. Each layer answers a distinct question:

- **Endpoint:** Who is permitted to call this URL and HTTP method?
- **Method:** Who is permitted to execute this specific business operation?
- **Data object:** Is the caller permitted to read, modify, or delete **this exact record, tenant, and data field**?

An endpoint requiring login can still expose another user's orders. A service annotated with `@PreAuthorize("hasRole('USER')")` can still fetch records by client-supplied ID without checking ownership. Conversely, a repository filtering by owner does not replace restricting administrative functions.

This lesson belongs to the **SAST Java and Spring** chapter of the **DEVSECOPS_SAST_DAST** module. It focuses on reading code, tracing authorization cues with Semgrep/CodeQL, verifying false positives, and building regression tests. DAST via OWASP ZAP or API testing supplies behavioral evidence from the running application.

## Learning Objectives

After this lesson, you will be able to:

1. Trace request paths from filter chains to controllers, services, repositories, and returned data.
2. Distinguish authentication, endpoint authorization, method security, and object-level authorization.
3. Read `SecurityFilterChain`, `authorizeHttpRequests`, `@EnableMethodSecurity`, `@PreAuthorize`, and `@PostAuthorize` configurations and understand their limits.
4. Detect BOLA/IDOR patterns, missing tenant checks, unauthorized object writes/deletes, and proxy bypass paths.
5. Cross-check SAST findings against real authorization enforcement rather than concluding from a single annotation.
6. Write positive/negative tests using user A, user B, admin, cross-tenant accounts, and multiple HTTP methods.
7. Connect analysis to CI/CD and CWE-mapped vulnerability triage workflows.

## 1. Three Authorization Layers and Trust Boundaries

### 1.1. Flow of an Order Read Request

Example: Alice sends `GET /api/orders/42` to a Spring Boot application. `42` is an order ID, not proof that Alice owns that order.

```mermaid
flowchart TD
    U["Client: GET /api/orders/42"] --> F["Spring Security filter chain"]
    F --> R{"Endpoint/method allowed?"}
    R -- "No" --> X["401 / 403 per auth mechanism"]
    R -- "Yes" --> C["OrderController.get(42)"]
    C --> M["OrderService.readOwned(42)"]
    M --> P{"Method security and caller context"}
    P -- "Failed" --> X
    P -- "Passed" --> D["Repository: id + owner/tenant"]
    D --> DB[("Database")]
    DB --> O{"Record found within permitted scope?"}
    O -- "No" --> N["404 or policy-defined denial"]
    O -- "Yes" --> DTO["Authorized Response DTO"]
    DTO --> U
```

The diagram illustrates a design combining all three layers. Spring does not automatically construct these checks merely by adding the Spring Security dependency; the application must configure them properly.

| Layer | What Is Checked | Control Example | If Only This Layer Exists |
| --- | --- | --- | --- |
| **Endpoint authorization** | URL, HTTP method, resource group, principal type | `GET /api/orders/**` requires `ORDER_READ` authority | Authorized callers can still request another user's ID |
| **Method authorization** | Business method, parameters, principal, return value | `@PreAuthorize` before invoking `readOwned` | A valid role can still access out-of-scope objects if owner/tenant checks are missing |
| **Object/data authorization** | Individual row, object, tenant, fields, ownership relation | `findByIdAndOwnerUsername(id, auth.name)` | Without endpoint/method policies, other features or admin routes may stay exposed |

**Defense in depth** is helpful, though conflicting policies should not be duplicated across layers. A policy can live cleanly in the service or repository; the essential rule is that every access path to the resource enforces it.

### 1.2. Authentication Is Not Authorization

- **Authentication:** Which principal is calling? For example, a valid session/JWT representing Alice.
- **Authorization:** Is Alice allowed to perform `read` on order `42`?
- **Ownership/tenant membership:** Whom does order `42` belong to; does Alice belong to the allowed tenant and hold policy permission?

`isAuthenticated()` and `hasRole('USER')` cannot answer whether a user has rights to a **specific object**.

## 2. Build a Permission Matrix Before Reading Code

Without a business permission matrix, scanners struggle to tell what an endpoint is "missing." Hypothetical matrix for an order system:

| Resource / Action | Anonymous | Buyer Alice (tenant A) | Buyer Bob (tenant B) | Support (tenant A) | Global Admin |
| --- | --- | --- | --- | --- | --- |
| `GET /api/catalog` | Allow | Allow | Allow | Allow | Allow |
| `GET /api/orders/{id}` (Alice's order) | Deny | Allow | Deny | Only if granted support access | Per admin policy |
| `GET /api/orders/{id}` (Bob's order) | Deny | Deny | Allow | Deny | Per admin policy |
| `PATCH /api/orders/{id}` | Deny | Only permitted statuses/fields | Same for Bob's orders | Per support use case | Per policy |
| `DELETE /api/orders/{id}` | Deny | Usually disallowed or status-bound | Same | Per policy | Per policy |
| `GET /api/admin/orders` | Deny | Deny | Deny | Depends on granted scope | Per policy |

These roles and permissions are illustrative. In real systems, define **operations, tenants, data categories, and business states** rather than guessing backward from class/controller names.

### 2.1. The Surface Extends Beyond GET

One resource may expose:

- `GET /api/orders/{id}` — read.
- `PATCH /api/orders/{id}` — update selected fields.
- `POST /api/orders/{id}/cancel` — cancel via workflow.
- `DELETE /api/orders/{id}` — delete.
- `GET /api/orders/export` — bulk export.
- Message handlers / scheduled jobs — non-HTTP data access.

A rule checking only `@GetMapping` will not cover the system. Scanners must cover `@RequestMapping`, composed annotations, router functions if present, gateway mappings, service calls, and non-HTTP entry points.

## 3. Analyzing Endpoint Authorization with Spring Security

In modern Spring Security, `SecurityFilterChain` configs commonly use the `authorizeHttpRequests` DSL to enforce request rules.

### 3.1. Example Scoping Methods and URLs Explicitly

Illustrative Java/Spring Security 6 syntax, assuming authentication is configured elsewhere:

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/catalog/**")
                .permitAll()
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("ORDER_READ")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                .hasAuthority("ORDER_WRITE")
            .requestMatchers("/api/admin/**")
                .hasRole("ADMIN")
            .anyRequest()
                .denyAll()
        );

        // Configure authentication/session/JWT matching your application elsewhere.
        // Do not disable CSRF for cookie-session applications.
        return http.build();
    }
}
```

This snippet intentionally focuses on authorization; it is **not a production-ready SecurityConfig**. Configure authentication providers, sessions or resource servers, error handling, CSRF, and any additional filter chains for your real architecture.

Key details when auditing:

1. **Rule order:** specific matchers must precede broader matchers because conditions evaluate sequentially. A broad `/api/**` rule placed before `/api/admin/**` can prevent the admin rule from matching.
2. **HTTP method:** read and write permissions differ. Protecting only `GET` says nothing about `PATCH`, `POST`, or other methods.
3. **Fallback:** `anyRequest().denyAll()` explicitly denies undeclared requests. `anyRequest().authenticated()` only requires login without restricting sensitive operations.
4. **Role/authority:** `hasRole("ADMIN")` normally checks for a `ROLE_ADMIN` authority prefix; `hasAuthority("ORDER_READ")` matches the exact authority string. Map JWT claims/scopes accurately to policy.
5. **Paths:** matching must be checked against the path Spring Security actually sees, factoring in servlet/context paths, gateway rewrites, and configured matcher types.
6. **Multiple `SecurityFilterChain` beans:** chains select via `securityMatcher` and priority order; verify which chain receives real requests rather than inspecting one bean and assuming all routes match it.

### 3.2. `permitAll` Differs from Bypassing Spring Security

- `permitAll` lets requests pass the authorization check **without requiring authentication**, while active security filters in that chain can still run as configured.
- Ignoring an entire filter chain for a path (e.g., ignore rules) behaves differently and must not be applied loosely to APIs needing security filter protections.
- Public static assets are never a reason to make `/api/**` public.

**Common pitfall:** `/api/orders/**` requires `authenticated()`, leading developers to assume the endpoint is "fully protected." That checks **identity** only, not ownership of each `orderId`.

### 3.3. 401, 403, and 404 Are Not Complete Proof

| HTTP Status | Typical Meaning | What Remains Unproven |
| --- | --- | --- |
| `401 Unauthorized` | Missing/invalid credentials on APIs using these semantics | Whether service logic was attempted |
| `403 Forbidden` | Caller lacks permission under active check; sometimes CSRF-related | Whether every record is properly authorized |
| `404 Not Found` | Route/object missing or intentionally hidden to avoid enumeration | Whether record exists in DB |
| `200 OK` | Request returned a successful response | Whether caller is authorized to view **every returned field/record** |

Actual responses depend on security entry points, form login, exception handlers, and API contracts. Testing must examine response bodies, identities, and object permissions—not HTTP status codes alone.

## 4. Java Methods as Business Boundaries

Endpoint policies block web requests, yet services can also be invoked by jobs, event listeners, other controllers, or RPCs. Method-layer guards tie policy directly to business functions.

### 4.1. Enabling Method Security and Using Annotations

In Spring Security models using `@PreAuthorize`/`@PostAuthorize`, enable `@EnableMethodSecurity` or equivalent so interceptors enforce annotations.

```java
@Service
class ReportService {

    @PreAuthorize("hasAuthority('REPORT_EXPORT')")
    public byte[] exportForCaller(long reportId) {
        // Authorization for the specific report must also be checked here.
        throw new UnsupportedOperationException("Illustrative example");
    }
}
```

Meaning:

- `@PreAuthorize` evaluates its expression before invoking the method **only if the method-security interceptor runs**.
- `hasAuthority('REPORT_EXPORT')` only confirms the caller holds that authority. It **does not check whether `reportId` belongs to the caller's scope**.
- Method security depends on bean management and call paths. Never assume annotations apply to arbitrary helpers or private methods.
- When systems use custom authorization services or policy engines, SAST must read that logic; absence of annotations does not automatically mean missing authorization.

### 4.2. Common Annotations

| Mechanism | Purpose | Caveats |
| --- | --- | --- |
| `@PreAuthorize` | Pre-invocation check; can inspect principal/arguments | Method security must be enabled and calls must pass through interceptor |
| `@PostAuthorize` | Post-invocation check; can inspect `returnObject` | Data may already have been read/modified before denial; unsuitable for filtering large query sets |
| `@PreFilter` / `@PostFilter` | Filters collection arguments or return values by expression | Type limits, processing overhead; never use as primary pagination/tenant isolation |
| `@Secured` | Annotation-based authority check when enabled | Different configuration and expression capabilities than `@PreAuthorize` |
| `@RolesAllowed` | JSR-250 standard annotation when enabled | Verify annotation support and role semantics |
| Programmatic authorization | Calls `AuthorizationManager`, permission service, or custom policy | SAST must trace code, not merely look for annotations |

**Attention:** Finding an annotation in source does not prove the check is **active**. Under Spring AOP proxies, internal self-calls and proxy/interceptor settings can prevent checks from executing—a central concern during triage.

## 5. Proxy Bypass and Self-Invocation Risks

In proxy-based Spring AOP configurations, method security executes when calls **pass through the proxy**. An internal `this.protectedMethod()` call inside the same object generally bypasses the proxy and can **skip the interceptor**.

### 5.1. Unsafe Example When Only the Inner Method Is Protected

```java
@Service
class DocumentService {

    public byte[] exportDocument(long id) {
        // Internal call via `this` may bypass the security proxy.
        return this.loadProtectedDocument(id);
    }

    @PreAuthorize("hasAuthority('DOCUMENT_EXPORT')")
    public byte[] loadProtectedDocument(long id) {
        return loadDocumentBytes(id); // Illustrative internal method.
    }

    private byte[] loadDocumentBytes(long id) {
        throw new UnsupportedOperationException("Illustrative example");
    }
}
```

If an endpoint allows any logged-in user to call `exportDocument` without an equivalent guard, code reviewers spotting `@PreAuthorize` on `loadProtectedDocument` may falsely conclude the flow is protected.

### 5.2. Fixing at the Business Entry Point

Place guards on **external business entry points** or split beans so calls traverse the interceptor; also check object-level authorization:

```java
@Service
class DocumentService {

    @PreAuthorize("hasAuthority('DOCUMENT_EXPORT')")
    public byte[] exportDocument(long id) {
        // Must also check owner/tenant of id before reading content.
        return loadOwnedDocument(id);
    }

    private byte[] loadOwnedDocument(long id) {
        throw new UnsupportedOperationException("Illustrative example");
    }
}
```

Even so, if another public entry point reads data without authorization checks, a vulnerability remains. During analysis, inspect **all entry points**, not only the annotated method.

**Signals to inspect:** `this.method()`, calls from constructors, private/final methods, beans instantiated with `new` rather than managed by Spring, interface/proxy modes, class/override annotation placement, and method security settings. Exact behavior depends on Spring version and interceptor mode; never assert a bypass solely from a keyword without checking configuration.

## 6. Object-Level Authorization: BOLA/IDOR in Spring REST

**Broken Object Level Authorization (BOLA)** occurs when callers exceed permissions on an object whose key/ID they control. In the IDOR pattern, a user changes `orderId` in the URL to read/modify another user's order.

### 6.1. Authenticated Code Missing Ownership

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderRepository orders;

    OrderController(OrderRepository orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    Order get(@PathVariable Long id) {
        // Looks up strictly by ID, no owner/tenant check.
        return orders.findById(id).orElseThrow();
    }
}
```

Suppose the filter chain only checks `authenticated()`. Logged-in Alice can call `GET /api/orders/42` even when order 42 belongs to Bob. **There is no SQL injection** because JPA `findById` is used, yet **BOLA/IDOR** occurs unless another authorization policy intervenes.

A SAST ruleset may flag `findById(id)` in a controller for review, yet **cannot confirm a vulnerability from the method name alone**: a custom filter, service authorization, entity guard, or Row-Level Security might apply. Reviewers must trace the full call path and active controls.

### 6.2. Remediating with Queries Scoped to Verified Identity

For the "buyers read only their own orders" use case, an illustrative design:

```java
interface OrderRepository extends JpaRepository<Order, Long> {
    Optional<Order> findByIdAndOwnerUsername(
        Long id, String ownerUsername
    );
}
```

```java
@Service
class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('ORDER_READ')")
    public OrderDto readOwned(Long id) {
        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();

        // auth is populated by server-side authentication.
        String caller = auth.getName();

        Order order = orders.findByIdAndOwnerUsername(id, caller)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"
            ));

        return new OrderDto(order.getId(), order.getStatus());
    }
}
```

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderDto get(@PathVariable Long id) {
        return service.readOwned(id);
    }
}
```

These snippets assume an `Order` entity with matching fields/getters, `OrderDto`, JPA repository, required Java/Spring imports, and security config. They **illustrate the protection flow**, not a standalone runnable app.

Notable points:

1. Client-supplied `id` is merely a **requested identifier**, never access permission.
2. `caller` comes from server-verified `Authentication`, never from `?username=...` or self-declared body fields.
3. `findByIdAndOwnerUsername` restricts **data retrieval** right inside the owner-scoped query.
4. `@PreAuthorize` enforces the `ORDER_READ` authority when protected by method security.
5. The DTO returns only fields cleared for disclosure rather than serializing the entire entity.
6. In real products, prefer **stable user IDs** or normalized identity claims instead of mutable usernames; ensure identity mapping is verified and tenant-scoped.

**Never rely on a client-supplied username passed into a service.** If an outer layer accepts an arbitrary `ownerUsername` without verifying it against the current principal, repository conditions provide no safety.

### 6.3. When to Return 404 Instead of 403?

When reading a private object, returning `404` for both non-existent **and** unauthorized objects helps avoid disclosing ID existence. However, status choice depends on your API contract and security policy.

More important than the exact status code:

- Never return response bodies containing unauthorized object data.
- Never leak sensitive details via messages, error payloads, logs, or headers.
- Never execute write operations before rejecting access.
- Test consistently across roles and tenants.

## 7. Tenant Isolation: Owner Does Not Replace Tenant

SaaS applications typically have at least two concepts:

- **Owner:** the user who created/owns a record.
- **Tenant:** the organization or data boundary the caller belongs to.

In one scenario, a support agent may read orders inside their own tenant but never another tenant; an owner might hold multiple memberships; system admins follow separate policies.

### 7.1. Multi-Tenant Data Filtering

Simplified repository example:

```java
interface OrderRepository extends JpaRepository<Order, Long> {
    Optional<Order> findByIdAndTenantIdAndOwnerId(
        Long id, Long tenantId, Long ownerId
    );

    Page<Order> findAllByTenantIdAndOwnerId(
        Long tenantId, Long ownerId, Pageable pageable
    );
}
```

If an account is allowed to read all orders within its tenant, model that dedicated use case and policy instead of forcing every user into owner-only access. When reading only personal orders, querying by **both tenant and owner** is explicit and clear.

**Trusted tenant source:** never take `tenantId` directly from a client header/query and trust it as authority. If an API accepts a chosen tenant in the path or header, the server must verify the **principal holds membership and matching permissions** before using that tenant to scope data.

### 7.2. Places Where Tenant Checks Are Frequently Forgotten

| Processing Path | Risk When Unscoped | Mitigation |
| --- | --- | --- |
| `GET /orders/{id}` | Viewing another tenant's order | Query by ID + tenant/owner/policy |
| `GET /orders?page=...` | List mixes cross-tenant data | Apply query filters prior to pagination |
| `GET /orders/export` | Bulk data exposure | Dedicated export policy and tenant-scoped query |
| `PATCH /orders/{id}` | Altering another tenant's order state | Check permissions pre-write; conditional update |
| `DELETE /orders/{id}` | Deleting another tenant's data | Check permissions, delete policy, and DB conditions |
| File download by `attachmentId` | Downloading files attached to other orders | Trace attachment → order → tenant/owner |
| Background message handlers | Processing out-of-tenant objects or wrong actor | Carry trusted security/tenant context in payload and verify in consumer |

### 7.3. Row-Level Security (RLS) Is Complementary, Never a Guess

Some databases enforce row-level security policies, yet RLS is meaningful only when:

- Policies are genuinely enabled and enforced for the active DB user/connection.
- Identity/tenant context is bound accurately to the DB session and cleared when pooled connections return.
- Bypass/superuser roles and batch jobs are tightly governed.
- The application still enforces necessary business policies.

SAST seeing `findById` may emit a false positive when DB RLS applies properly, yet reviewers must record **evidence of runtime configuration and privileges** before dismissing findings.

## 8. Not Just Reads: Updates, Deletes, and Bulk Modifications

An API may guard GET properly yet omit checks on PATCH/DELETE.

### 8.1. Unscoped Update by ID Example

```java
@Modifying
@Query("update Order o set o.status = :status where o.id = :id")
int updateStatus(@Param("id") Long id,
                 @Param("status") OrderStatus status);
```

The query is parameterized yet **updates by ID without checking owner/tenant**. If callers can supply an unauthorized ID, this is an authorization flaw, not SQL injection.

A more constrained conditional query:

```java
@Modifying
@Query("""
    update Order o
       set o.status = :status
     where o.id = :id
       and o.tenantId = :tenantId
       and o.ownerId = :ownerId
    """)
int updateOwnedStatus(@Param("id") Long id,
                      @Param("tenantId") Long tenantId,
                      @Param("ownerId") Long ownerId,
                      @Param("status") OrderStatus status);
```

This pattern fits owner-only conditional updates. **Never trust client-supplied tenantId/ownerId values**; derive and verify them from the principal and membership. State transitions also require business constraints (valid source→target states, transactions, optimistic locking, and state-dependent permissions). JPA bulk updates affect the persistence context; real applications must handle cache synchronization consistently.

### 8.2. Mass Assignment and Field-Level Modification Rights

Suppose a client sends:

```json
{
  "deliveryAddress": "New Address",
  "status": "PAID",
  "ownerId": 999,
  "tenantId": 77
}
```

If a controller binds the body straight into an `Order` entity and calls `save`, users can alter restricted fields. Always use a **request DTO exposing only editable fields**, with the service validating permissions, states, and constraints.

Conceptual example:

```java
record UpdateAddressRequest(String deliveryAddress) {}

@PatchMapping("/{id}/address")
OrderDto updateAddress(@PathVariable Long id,
                       @Valid @RequestBody UpdateAddressRequest body) {
    return orderService.updateOwnAddress(id, body.deliveryAddress());
}
```

`@Valid` enables validation when constraints and Bean Validation are configured; it does not replace object-level authorization. Define which fields callers may modify, and avoid returning raw DB entities containing PII or internal metadata outside public DTOs.

## 9. Lists, Pagination, and Result Filtering

A common weakness: the service fetches every order and filters by owner in Java or a later layer, while reports, logs, or caches already touch unauthorized data.

```java
// Unsuitable for multi-tenant data or large lists.
List<Order> all = orders.findAll();
return all.stream()
    .filter(order -> order.getOwnerUsername().equals(currentUsername))
    .toList();
```

At scale, this creates load and leaks information through intermediate processing. Prefer **filtering in the query**:

```java
Page<Order> page = orders.findAllByOwnerUsername(
    currentUsername, pageable
);
```

When scoped by tenant, add that filter too. Likewise, `@PostFilter` or `@PostAuthorize` do not automatically solve performance and data-safety concerns across all workflows: methods may already fetch data or trigger side effects before post-checks run.

During SAST reviews, also check **count queries**, CSV/PDF exports, search endpoints, background exports, cache keys, and analytics queries. A dashboard hiding unauthorized rows while displaying total record counts can still leak data.

## 10. Spring Security Anti-Patterns Often Misjudged

### 10.1. Checking a Role Without Object Authorization

```java
@PreAuthorize("hasRole('USER')")
public Order getOrder(Long id) {
    return orders.findById(id).orElseThrow();
}
```

Any USER account passes the role check. Without further checks, user A can inspect B's objects. Enforce ownership/tenant or policy checks per object rather than merely adding a role.

### 10.2. Annotated Method Bypassing Interceptor

```java
public OrderDto read(Long id) {
    return this.readSecured(id);
}

@PreAuthorize("hasAuthority('ORDER_READ')")
public OrderDto readSecured(Long id) {
    // ...
}
```

In proxy-based Spring method security, internal self-calls bypass interception. Review actual call sites and guard the entry point.

### 10.3. Authority Prefix Mismatch

```java
@PreAuthorize("hasRole('ADMIN')")
public void approve() { /* ... */ }
```

If a principal holds authority `ADMIN` while `hasRole` expects `ROLE_ADMIN`, legitimate users get denied. Conversely, switching `hasRole` to `hasAuthority` without checking mappings can alter behavior unexpectedly. With JWTs, default scopes in some resource server configs map to `SCOPE_x` authorities; **never assume every application uses identical mapping**.

### 10.4. Security Filter Chain Does Not Cover the Route

Multiple chains may use `securityMatcher` to pick scope. If one chain covers `/api/internal/**` and a new public-facing route is `/api/reports/**`, verify which chain handles reports. Without matching filter chains or expected matchers, conclusions drawn from a single DSL snippet will mislead.

### 10.5. Mistakenly Trusting Request Parameters as Identity

```java
@GetMapping("/{id}")
OrderDto get(@PathVariable Long id,
             @RequestParam String username) {
    return service.getForOwner(id, username);
}
```

If the service queries by the query parameter `username` **without checking it against the authenticated principal**, attackers can supply another username. "Having an owner filter" is meaningless when the owner value is untrusted.

### 10.6. Canceling or Exporting via Another Entry Point

A controller guarding `GET /orders/{id}` may omit guards on `POST /orders/{id}/cancel`, batch imports, scheduled jobs, or GraphQL resolvers. SAST must inventory all entry points and policies rather than auditing one controller in isolation.

### 10.7. `@Async` and SecurityContext

When execution hops to another thread, do not assume `SecurityContextHolder` still holds the HTTP request's principal. Security context propagation depends on executor wrappers and concurrency support. Never fall back from an empty context to "admin" or "system"; design explicit identities, service privileges, and tenant contexts for background tasks.

## 11. How SAST Audits Spring Authorization Controls

A thorough analyzer inspects **paths across layers**, not merely `@PreAuthorize` in a single file.

### 11.1. Enumerating Entry Points

Find all request receivers:

- `@RestController`, `@Controller`, `@RequestMapping`, and variants `@GetMapping`, `@PostMapping`, `@PatchMapping`, `@DeleteMapping`.
- Router functions, GraphQL resolvers, WebSocket handlers, message listeners, or jobs in scope.
- Spring Security configs: filter chains, matchers, method-security setup, and custom authorization managers.
- Service/public API methods callable by controllers or other components.

### 11.2. Tracing Data and Permissions

```mermaid
flowchart LR
    A["Client-controlled orderId"] --> B["Controller"]
    B --> C["Service"]
    C --> D{"Authority/permission check?"}
    D --> E{"Owner/tenant object check?"}
    E --> F["Repository findById / updateById"]
    F --> G["Response DTO or side effect"]
    H["Authenticated principal"] -. "Trusted identity source" .-> D
    H -. "Owner/tenant scope" .-> E
```

Finding review workflow:

1. **Entry point:** who can call this route, which HTTP method, and which filter chain governs it?
2. **Principal:** obtained from verified `SecurityContext`/authentication or from a request parameter?
3. **Method check:** does operation authorization exist, is it enabled, and does execution traverse its interceptor?
4. **Object check:** are ID, tenant, owner, and business state checked at an executed point before reading/writing?
5. **Sink:** `findById`, `findAll`, bulk update/delete, attachment read, export, entity serialization, or outbound call?
6. **Bypass paths:** internal calls, alternate services, direct repository access, async/background paths, or misaligned security matchers.
7. **Evidence:** does the finding have a valid source-to-sink/permission path or only a heuristic match?

### 11.3. Relevant CWEs

| CWE | Meaning in Spring Review | Example |
| --- | --- | --- |
| **CWE-862 – Missing Authorization** | Required authorization control is absent | Sensitive API only checks authenticated |
| **CWE-863 – Incorrect Authorization** | Check exists but logic/policy is wrong | Wrong role condition or missing tenant check |
| **CWE-639 – Authorization Bypass Through User-Controlled Key** | Changing key/ID bypasses object authorization | Alice swaps orderId to Bob's order |
| **CWE-284 – Improper Access Control** | Broad access control category | Used when more specific mechanism evidence is lacking |
| **CWE-200 – Exposure of Sensitive Information** | Sensitive data disclosed beyond authorization | Returning full entity containing private fields |
| **CWE-915 – Improperly Controlled Modification of Dynamically-Determined Object Attributes** | Modifying disallowed object properties | Binding body straight into entity, altering owner/status |

Pick the CWE matching the actual mechanism rather than relying solely on generic "broken access control" titles. Scanner alerts require verification before classifying as confirmed vulnerabilities.

## 12. Sample Semgrep Rule to Support Reviews

Semgrep can locate **ID-based data-access sites needing audit**, without claiming every `findById` call is dangerous.

Illustrative heuristic rule:

```yaml
rules:
  - id: training.spring.review-id-only-lookup
    languages: [java]
    severity: WARNING
    message: >-
      Review ID lookup: verify owner/tenant authorization
      before returning or modifying the object.
    metadata:
      category: security
      cwe:
        - "CWE-862"
        - "CWE-639"
      confidence: LOW
    pattern: $REPO.findById($ID)
```

Scanning in a test repository with Semgrep installed:

```bash
semgrep scan --config security/spring-authz-rules.yml \
  --json --output semgrep-authz.json .
```

The rule file and path are examples; create them per your project's rule management workflow before running. **Never call this rule an accurate BOLA detector.** It can:

- Report false positives when owner/tenant checks occur in services, repositories, policy engines, or DB RLS.
- Miss `findByOrderNumber`, `@Query`, bulk updates, native queries, or other ORMs.
- Fail to distinguish public catalog data from private records.
- Fail to prove unauthorized callers can reach the route.
- Fail to verify whether `@PreAuthorize` executes through a proxy.

More reliable assessment requires framework-aware rules, type/dataflow/call-graph analysis, and **application authorization semantics**. Heuristic/linter rules aid manual review and must be triaged before gating.

### 12.1. How Does Semgrep Differ from CodeQL?

- **Semgrep:** excels at structural rules, patterns, and mode-dependent taint; great for spotting controller/repository patterns, though results depend on rules and framework modeling.
- **CodeQL:** extracts programs into a database supporting relational, type, and dataflow queries. For Java, extraction/build must capture correct sources, dependencies, modules, and toolchains for the active build mode.
- **Both:** surface signals and risky paths, yet **cannot automatically know full business authorization policies** without appropriate models/tests.

Never treat "scanner reported no missing authorization" as proof the application enforces sufficient permissions.

## 13. Reading CodeQL Results in Java Projects

Illustrative CLI example given CodeQL CLI, JDK/build tool, and appropriate query pack:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest --output=codeql-java.sarif
```

This illustrates build-integrated database creation; verify exact Java/Kotlin build modes and CLI flags against your CodeQL version, shell environment, and build profiles. `./mvnw` applies only when the repository includes Maven Wrapper; on Windows use `mvnw.cmd`. Database and SARIF creation alone do not prove every controller/service was extracted.

When triaging an authorization or object-access finding, record:

| Field | Question |
| --- | --- |
| Source location | Which controller/method receives the ID or role input? |
| Dataflow / call path | Which services carry the ID to the repository? |
| Method annotations | Where is `@PreAuthorize` placed, and is it active on invocation? |
| Security config | Which request matchers and filter chain apply? |
| Principal & tenant | What determines the identity/tenant passed to queries? |
| Sink / side effect | What is read, serialized, updated, deleted, or exported? |
| Result / policy | Is the caller allowed to act on that specific object? |
| Confidence | Does the rule understand custom permission services or RLS? |

A rule tracing a data path does not automatically prove an authorization check is absent; combine code review with testing against the live surface.

## 14. Testing Authorization with Spring MockMvc and Spring Security Test

SAST prioritizes where to investigate; integration tests prove critical runtime behavior.

### 14.1. Do Not Test Only "Valid User Succeeds"

A single test checking "Alice successfully views Alice's order" is insufficient. You need **negative tests** for cross-access, lower privileges, and alternate HTTP methods.

Minimum matrix:

| Test | Principal | Data / Route | Expectation |
| --- | --- | --- | --- |
| T1 | Anonymous | `GET /orders/A1` | Blocked per auth configuration |
| T2 | Alice, `ORDER_READ` | Order A1 | 200, exact DTO |
| T3 | Alice, `ORDER_READ` | Order B1 | 403 or 404 per policy; zero B data leaked |
| T4 | Bob, `ORDER_READ` | Order A1 | Denied |
| T5 | Alice, lacking `ORDER_READ` | Order A1 | 403 per API contract |
| T6 | Alice, `ORDER_READ` | `PATCH /orders/A1` | Blocked without `ORDER_WRITE` |
| T7 | Buyer Alice | `/api/admin/**` | Blocked |
| T8 | Tenant A Support | Tenant B order | Denied |
| T9 | Test Admin | Admin-permitted action | Succeeds within scope, respects boundaries |
| T10 | Alice | Export/bulk/list | Only data within Alice's permissions |

### 14.2. Test Example Using Session/Test Principal

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationIT {

    @Autowired
    private MockMvc mvc;

    @Autowired
    private OrderFixture fixtures; // Project test utility.

    @Test
    @WithMockUser(username = "alice", authorities = {"ORDER_READ"})
    void aliceCannotReadBobsOrder() throws Exception {
        long bobOrderId = fixtures.createOrderFor("bob");

        mvc.perform(get("/api/orders/{id}", bobOrderId))
            .andExpect(status().isNotFound());
    }

    @Test
    @WithMockUser(username = "alice", authorities = {"ORDER_READ"})
    void aliceCanReadOwnOrder() throws Exception {
        long aliceOrderId = fixtures.createOrderFor("alice");

        mvc.perform(get("/api/orders/{id}", aliceOrderId))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "alice", authorities = {"ORDER_READ"})
    void buyerCannotCallAdminEndpoint() throws Exception {
        mvc.perform(get("/api/admin/orders"))
            .andExpect(status().isForbidden());
    }
}
```

The example assumes imports, `OrderFixture`, test database, and admin endpoints exist per description. `@WithMockUser` establishes a mock test security context; it **does not** prove real JWT/SSO verification works. Authentication integration tests must exercise the project's actual token/HTTP security mechanism. `@AutoConfigureMockMvc` with active filters tests web/security chains end-to-end; also verify `@EnableMethodSecurity` is enabled and services are Spring beans.

If your API returns `403` rather than `404` for unauthorized objects, adjust expectations while still verifying **no unauthorized data is returned**.

### 14.3. Verifying Annotations Truly Take Effect

A unit test instantiating `new OrderService(...)` directly **bypasses the Spring method-security proxy** and can skip `@PreAuthorize`. Use application-context integration tests to verify annotations fire, paired with isolated unit tests for permission-checker logic and repository queries.

Test cases should catch:
- Missing `@EnableMethodSecurity`.
- Internal `this.securedMethod()` calls bypassing interceptors.
- Principal missing or mismatched authority mapping.
- Controller guarding GET while PATCH still allows edits.
- Client-supplied tenant accepted without membership check.
- List/export queries missing owner filters present on detail queries.

### 14.4. Testing JWTs, CSRF, and Role Mapping

- For **JWT resource servers**, write tests proving tokens are validated and real claims map to expected authorities/tenants. `@WithMockUser` only tests logic against a mock principal.
- For **session/cookie auth**, state-changing requests may enforce CSRF; positive tests must pass CSRF tokens per config. A `403` from a missing CSRF token does not prove object authorization works.
- For **method security**, verify annotations fire inside a real context. Test both with `ORDER_READ` authority and without it.
- For **admin tests**, use strictly authorized test accounts/data; never use production accounts "to test quickly."

## 15. Cross-Checking SAST Against DAST on the Same Endpoint

SAST sees code paths; DAST observes behavior once Spring Security, gateways, sessions, and databases are wired together.

```mermaid
sequenceDiagram
    autonumber
    participant A as Buyer Alice
    participant W as API / Security Chain
    participant S as OrderService
    participant D as Database
    A->>W: GET /api/orders/42 (Alice session)
    W->>W: Check endpoint auth/authority
    W->>S: readOwned(42)
    S->>S: @PreAuthorize + fetch caller
    S->>D: findByIdAndOwner(42, Alice)
    D-->>S: No row within Alice's scope
    S-->>W: 404 or policy denial
    W-->>A: Zero Bob data returned
```

To verify BOLA with a DAST scanner like ZAP, you need:
1. An approved staging target running the exact revision.
2. Test accounts Alice and Bob, or two tenants with distinct data.
3. Properly maintained sessions; the scanner must not silently drop back to anonymous.
4. In-scope route lists, methods, and sample IDs.
5. Scenarios comparing real permissions and response bodies, not passive scans alone.
6. Request/side-effect caps; never scan real accounts or production without authorization.

**ZAP baseline/passive scans** cannot prove object authorization works. Many BOLA flaws require multi-user business tests with realistic data via API integration tests or custom automated scripts.

## 16. How to Verify and Handle False Positives

Suppose Semgrep flags:

```text
Rule: training.spring.review-id-only-lookup
File: OrderService.java
Code: repository.findById(orderId)
Expected CWE: CWE-639 / CWE-862
Severity: WARNING
```

Neither blindly accept nor dismiss the alert. Check:

1. **Is this object private or public?** A public catalog product has a different policy than private orders.
2. **Who calls this method?** Does the controller filter by role? Do background jobs also invoke it?
3. **Where does the permission check live?** Service, repository specification, permission evaluator, custom method interceptor, or RLS?
4. **Does the check run before returning/modifying data?** Are there bypasses, self-invocations, or exception paths?
5. **Where do identity and tenant originate?** Authenticated principal or user-supplied header/body?
6. **Does the sink cause side effects or serialize sensitive data?**
7. **Do multi-account tests reproduce an issue?** Are environment and test data accurate?

If you prove permission policies apply with no bypass, record a **documented false positive** citing policy, code location, tests, and review schedule/conditions. Never disable all `findById` rules across the repo because one site is safe.

If an alert is **valid yet low-risk**, classify severity by actual impact and privileges; never mark it false positive merely because the endpoint is non-public. An internal user reading another tenant's data can still be a severe vulnerability.

## 17. Fixing at the Right Boundary: Remediation Patterns

| Flaw | Do Not Merely Do This | Proper Remediation |
| --- | --- | --- |
| Endpoint only checks `authenticated()` | Change handler status to 403 | Define role/authority and object policy; configure matchers + service |
| Method checks `hasRole('USER')` yet reads any ID | Require a "higher" role | Enforce ownership/tenant constraints or object-level permission checks |
| `this.securedMethod()` bypasses proxy | Annotate a private helper | Move check to proxy-intercepted entry point or split beans |
| `findAll()` list query | Filter in the UI | Apply permission filters in the query before pagination/export |
| Unverified tenant ID from header | Check only that tenant ID is positive | Verify membership and scope against authenticated principal |
| Update/delete by ID only | Protect only GET | Enforce authorization across all methods and use conditional updates |
| Bind request directly into entity | Hide fields in frontend | Use field-restricted update DTOs and business authorization |
| `@PostAuthorize` on side-effect operations | Check only after writing | Check permissions before executing the operation |
| Admin route misses expected chain | Add a random annotation | Fix matcher/chain ordering and add integration tests |
| Unclear principal in background tasks | Fall back to admin | Design trusted least-privilege service identity/tenant context |

**Fixing at a shared chokepoint** beats patching individual controllers, provided you verify every caller genuinely traverses that control point.

## 18. CI/CD for Java/Spring Authorization Controls

```mermaid
flowchart LR
    A["PR / commit"] --> B["SAST: Spring rules + Java dataflow"]
    B --> C["Review route/method/object policy"]
    C --> D["Unit/integration tests: A, B, admin, tenant"]
    D --> E["Build and deploy staging"]
    E --> F["Authenticated DAST/API scenarios"]
    F --> G["Triage + fix + regression tests"]
    G --> H["Risk-based release gate"]
```

A solid workflow should:

- Run SAST on the **exact commit, source root, Java/Kotlin modules**, and selected rules/query packs.
- Confirm scanners parsed/extracted Java code, dependencies, and Spring annotations; on failures, report **analysis incomplete** rather than `0 findings`.
- Store findings with rule ID, CWE, source/sink, and locations, omitting sessions/tokens from reports.
- Run regression tests using isolated multi-user/tenant data for both permitted and denied scenarios.
- Verify method-security annotations inside a Spring context when relying on proxies.
- Deploy isolated staging to verify live APIs using short-lived test accounts/credentials, proper roles, and scoped routes/methods.
- Block high-risk new findings per policy; track legacy issues and evidenced false positives cleanly.
- Record commit SHA, build/artifact digest, and test scope to tie scanned code to deployed artifacts.

Reference SAST commands:

```bash
semgrep scan --config auto --json \
  --output semgrep-spring.json services/orders

codeql database create ./codeql-java-db \
  --language=java-kotlin --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest --output codeql-java.sarif
```

Commands are illustrative and do not imply every project has `services/orders`, `mvnw`, or needs the same CodeQL build mode. Adapt to real modules, CLI versions, and build configs. Avoid running full active DAST scans against unauthorized environments.

## 19. Case-Study Exercises

### Scenario A — Endpoint Requires Login, Yet Alice Reads Bob's Order

```java
@GetMapping("/{id}")
@PreAuthorize("isAuthenticated()")
OrderDto get(@PathVariable Long id) {
    return mapper.toDto(orders.findById(id).orElseThrow());
}
```

**Analysis:** Authentication does not check object-level authorization. Without another policy, Alice can enumerate IDs. Scope by principal/tenant before fetching/returning data, then test Alice→Alice, Alice→Bob, and Bob→Alice.

### Scenario B — Annotated Method Invoked Internally

```java
public OrderDto start(Long id) {
    return this.securedRead(id);
}

@PreAuthorize("hasAuthority('ORDER_READ')")
public OrderDto securedRead(Long id) {
    // ...
}
```

**Analysis:** In standard proxy mode, self-invocation bypasses the method interceptor. Move the guard to the entry point or route through a managed bean, verifying with integration tests.

### Scenario C — Parameterized Query Updates the Wrong Tenant

```java
@Query("update Order o set o.status = :state where o.id = :id")
@Modifying
int updateAnyOrder(Long id, OrderStatus state);
```

**Analysis:** The parameterized query avoids SQL injection here, yet if callers can update IDs outside their tenant, an authorization flaw occurs. Enforce tenant/owner policy pre-write, conditional updates, and negative tests.

### Scenario D — Mistake Switching `hasRole` to `hasAuthority`

A developer replaces `hasRole("ADMIN")` with `hasAuthority("ADMIN")` to resolve a 403 for one user; the app populates `ROLE_ADMIN` in the security context.

**Analysis:** These two expressions are not necessarily equivalent. Inspect actual authority mappings, role prefix policies, and integration tests. Never relax conditions for one request without verifying authorization intent.

### Scenario E — List Is Protected, Yet Export Is Not

`GET /orders` filters by tenant and returns the right list. `GET /orders/export` calls `findAll()` to export a system-wide CSV.

**Analysis:** Audit every entry point and repository sink, not just the UI list. Export must enforce matching policies and query filters; test that tenant A receives zero tenant B data.

### Scenario F — Support Role Lacks Tenant Membership Check

`GET /support/tenants/{tenantId}/orders` only checks `SUPPORT`. A user holding SUPPORT in tenant A can swap `tenantId` in the path to B.

**Analysis:** A role grants functional capability, **not** blanket rights across all tenants. Verify support agents hold membership/delegation for the path's tenant and scope data queries accordingly.

### Scenario G — SAST Flags `findById`, Yet DB Uses RLS

Service calls `findById(id)`; ops states the database enforces tenant RLS.

**Analysis:** Do not dismiss blindly. Inspect DB policies, DB users, tenant context binding, connection pooling, and bypass roles. Write cross-tenant tests against the actual DB environment where authorized. If protection holds, record an evidenced false positive.

### Scenario H — `@WithMockUser` Test Passes, Production JWT Fails

MockMvc tests fake `ORDER_READ` authority, whereas live JWTs carry `scope=orders.read` and the app lacks mapping to that authority.

**Analysis:** Mock users test method policy logic, not token mapping. Add resource-server/authorization conversion tests with test tokens, verifying principal/tenant extraction and 401/403 behavior per contract.

## 20. SAST Review Checklist for Spring Authorization

### Endpoint / Filter Chain

- [ ] Enumerated all URLs, HTTP methods, and module entry points, including export/bulk/admin.
- [ ] Cross-checked `SecurityFilterChain`, `securityMatcher`, matcher order, and `anyRequest`.
- [ ] Verified `permitAll`, `authenticated`, `hasRole`, `hasAuthority`, and actual security policies.
- [ ] Checked role/authority mapping for session/JWT/OAuth2 rather than inferring from role names.
- [ ] Distinguished 401/403 caused by auth, CSRF, vs. object permissions.

### Method / Service

- [ ] Confirmed `@EnableMethodSecurity` is active when relying on `@PreAuthorize`.
- [ ] Verified interceptors apply annotations on real calls.
- [ ] Checked `this.method()`, private/final methods, `new`-instantiated beans, and alternate call paths.
- [ ] Guarded methods performing reads, writes, deletes, exports, and batches.
- [ ] Avoided relying solely on `hasRole('USER')` for object access decisions.
- [ ] Tested permission services/custom policies for both allowed and denied cases.

### Object / Data

- [ ] Request-supplied IDs/tenants/owners are never treated as verified identity.
- [ ] Queries scope by owner/tenant or enforce real permission checks before reading/writing.
- [ ] Lists/counts/exports/attachments also scope data by authorization.
- [ ] Updates/deletes and bulk operations enforce permissions, transactions, and business states.
- [ ] DTOs prevent clients from modifying owner, tenant, role, status, or out-of-scope fields.
- [ ] Added cross-user, cross-tenant, admin, and special business-state tests.

### Tooling and Verification

- [ ] Semgrep/CodeQL findings are treated as **signals requiring verification**, not automatic confirmed flaws.
- [ ] Scanned the exact commit/modules without ignoring parser/extractor errors.
- [ ] Mapped CWEs accurately to missing/incorrect authorization or BOLA/IDOR per evidence.
- [ ] Integration tests traverse the Spring security chain and method interceptors where applicable.
- [ ] When testing dynamically, used authorized staging and multiple test accounts/data.
- [ ] Stored triage evidence, remediation changes, and regression tests on the new revision.

### Key Takeaways

- **Endpoint authorization** decides who enters a route; **method security** decides who invokes a function; **object-level authorization** decides who acts on a **specific record**.
- `authenticated()` and `hasRole('USER')` **do not stop** users from altering object IDs to view others' data.
- In Spring, evaluate **filter chain config and real annotation enforcement**, especially self-invocation via `this` and proxies.
- Data authorization should use **verified identity/tenant** and filter at the query or guaranteed-enforced policy layer.
- **SAST** spots indicators and risky paths; **multi-role tests and DAST/API testing** verify behavior on authorized deployments.
- Close findings only after **fixing the root mechanism, running regression tests, and aligning code with the running build**.
