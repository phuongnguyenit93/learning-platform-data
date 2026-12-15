# Beyond protecting the controller: Method Security at the business layer

## 1. Why is placing permissions on the controller insufficient?

An order management API might protect `DELETE /api/orders/{id}` with a rule requiring `SCOPE_orders:write`. As the application grows, the same order-cancellation operation may be called from a GraphQL resolver, another administrative endpoint, an automated job, or a message consumer handler. If permission checks exist only in the original REST controller, new call paths can **accidentally bypass the policy**.

In Spring Security, **Method Security** applies policies directly on Spring-managed business methods, typically application services or critical services. Regardless of which controller invokes the method, the service's protective rules still have the opportunity to run when the call passes through Spring Security's interceptor/proxy.

This lesson belongs to the **Method security** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its scope covers the trust model and token lifecycle: distinguishing JWT/opaque tokens and access/refresh tokens; validating Bearer tokens in OAuth 2.0/OIDC; checking claims, issuer, audience, lifetime, and scope; mapping `GrantedAuthority`; handling revocation and stolen or replayed token risks.

The central focus is the principle **do not protect only the controller**: authenticate at the system boundary, enforce permissions right where business logic executes, and keep data access at least privilege.

Examples use **Java, Spring Security 6, Spring Boot 3, Servlet applications, and OAuth 2.0 Resource Server**. Domain code is simplified to highlight policy; add repositories, DTOs, and imports per your project.

### After this lesson, you will be able to

1. Explain the weakness of configuring only URL protection or controller annotations.
2. Distinguish access token authentication, endpoint authority checks, Method Security, and per-object data permissions.
3. Use `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, and related mechanisms for their intended purposes.
4. Design scope, ownership, and tenant policies at the service layer without trusting client-declared data.
5. Recognize Spring AOP proxy limitations, self-invocation, final/private methods, async flows, and non-HTTP entry points.
6. Test proxy-protected services alongside non-controller call paths and through a real Resource Server.
7. Understand why Method Security does not replace signature/audience checks, token revocation, or database concurrency controls.

## 2. Four control layers that must work together

| Layer | Security question | Example |
|---|---|---|
| **Edge authentication** | Is the credential valid, unexpired, issued by a trusted issuer, and intended for this resource? | Resource Server verifies JWT or introspects opaque access token, checking `iss`, `aud`, `exp`, and other constraints. |
| **HTTP/route authorization** | Which authenticated caller or authority does this route require? | `requestMatchers(GET, "/api/orders/**").hasAuthority("SCOPE_orders:read")`. |
| **Method Security** | Which business method is permitted to run, regardless of who calls it? | `@PreAuthorize("hasAuthority('SCOPE_orders:read')")` on `OrderService.readOrder`. |
| **Object/tenant authorization** | May the actor operate on **this specific order**? | Order belongs to the right tenant and owner; approve/cancel policies match state. |

Each layer answers a different question. **A valid token** does not guarantee the right scope; **the right scope** does not guarantee the caller owns the resource; **a rule on a controller** does not guarantee all entry points enforce the same rule.

For example, a user holds an access token with `scope=orders:read`. Spring Security typically maps the verified scope to `SCOPE_orders:read`. That user may be permitted to invoke the "read order" capability, yet must still be denied if `order-42` belongs to another tenant.

### Diagram of call paths

~~~mermaid
flowchart TD
    HTTP[REST Controller] --> SERVICE[OrderApplicationService]
    GQL[GraphQL Resolver] --> SERVICE
    ADMIN[Admin Endpoint] --> SERVICE
    JOB[Job / Message Handler] --> SERVICE
    SERVICE --> GUARD[Method Security interceptor]
    GUARD --> POLICY[Authority + ownership/tenant policy]
    POLICY --> DOMAIN[Domain logic]
    DOMAIN --> DB[(Database)]
    TOKEN[JWT / opaque validation at HTTP boundary] -. supplies Authentication .-> HTTP
    TOKEN -. supplies Authentication .-> GQL
    TOKEN -. supplies Authentication .-> ADMIN
    SYSTEM[Dedicated system identity/policy] -. for suitable internal flows .-> JOB
~~~

In practice, the Method Security interceptor must run **before the method body executes** when using `@PreAuthorize`. The diagram shows the logical relationship between guards and services; call flows are protected only when invocations actually pass through Spring AOP.

A job without a logged-in user typically **has no HTTP request SecurityContext**. It requires a separate policy or an explicitly designed least-privilege system identity. Never blindly assign `ROLE_ADMIN` to every job just to make the service "work."

## 3. Which cases does controller security easily miss?

Consider an initial implementation:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @DeleteMapping("/{orderId}")
    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    void cancel(@PathVariable UUID orderId) {
        service.cancelOrder(orderId);
    }
}

@Service
class OrderService {
    void cancelOrder(UUID orderId) {
        // Operation modifying order state.
    }
}
~~~

The controller has a scope-checking annotation, while the service has no policy at all. If later someone adds:

~~~java
@RestController
@RequestMapping("/api/internal/orders")
class NewOrderController {
    private final OrderService service;

    NewOrderController(OrderService service) {
        this.service = service;
    }

    @DeleteMapping("/{orderId}")
    void cancelViaNewRoute(@PathVariable UUID orderId) {
        service.cancelOrder(orderId);
    }
}
~~~

Everything now depends on whether the new filter chain/route has strict enough rules. If the new route is accidentally configured `permitAll()` or merely `authenticated()`, order cancellation can execute without `orders:write`. If the service is called outside HTTP, the original controller's annotation plays no part either.

**The policy that truly belongs to the "cancel order" action should live on the application service**, where the operation occurs. URL security remains useful for rejecting requests early, but must not be the sole arbiter of business permissions.

## 4. Enabling Method Security in Spring Security 6

### 4.1. Configuring a Bearer-token authenticating API

~~~java
@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        return http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(request -> request
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

- `@EnableMethodSecurity` activates Method Security support; under the default configuration, annotations such as `@PreAuthorize` and `@PostAuthorize` are enabled. Methods must be invoked via Spring-managed proxies for advice to run.
- `oauth2ResourceServer().jwt(...)` configures accepting JWT access tokens; if using opaque tokens, configure introspection accordingly.
- `authenticated()` at the edge forces API endpoints to receive verified credentials. **Detailed business rules are enforced downstream at the service**, so endpoints lacking route-level scope policies still cannot skip authentication.
- `SessionCreationPolicy.STATELESS` indicates the API does not rely on HTTP sessions to authenticate subsequent requests. `SecurityContext` still exists during the processing of a single request.
- This example disables CSRF assuming it **accepts only client-supplied Bearer tokens in headers**, with no automatically attached cookies/sessions for authentication. If the application uses cookies or browser-auto-sent credentials, appropriate CSRF protection must be enabled/designed.

Real JWT configuration must check issuer, signature, algorithm, keys, and expiration; **enforce exact API audience** using an appropriate validator/policy, because not every `issuer-uri` configuration automatically checks business audience. If revoked tokens must be blocked early, the Resource Server needs an appropriate revocation mechanism beyond reading claims.

### 4.2. Moving permissions down to the service

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository repository;

    public OrderApplicationService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    @Transactional(readOnly = true)
    public OrderDto getOrder(UUID orderId) {
        Order order = repository.findById(orderId)
            .orElseThrow(() -> new EntityNotFoundException("Not found"));
        return OrderDto.from(order);
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    @Transactional
    public void cancelOrder(UUID orderId) {
        Order order = repository.findById(orderId)
            .orElseThrow(() -> new EntityNotFoundException("Not found"));
        order.cancel();
    }
}
~~~

This is a **first step**, ensuring other controllers calling the service also undergo scope checks. However, it is **not yet safe for multi-tenant environments**: `findById` and `order.cancel()` do not check whether the caller has rights on this order. The next section adds ownership/tenant checks and concurrency defenses.

A Spring-managed `public` method invoked through a Spring proxy is the most predictable place to put `@PreAuthorize`. Inspect the call architecture to verify annotations actually take effect.

## 5. Method Security must check the **right object**, not just authority

Good design typically uses two conditions:

1. **Functional:** actor must carry `SCOPE_orders:read` or `SCOPE_orders:write` from a verified access token.
2. **Object:** actor is allowed to view/modify the specific order based on owner, tenant, and business policies from server-controlled data.

### 5.1. Policy from verified principal

For example, this API accepts JWTs from a single trusted issuer. The `tenant_id` claim may be used only if the Authorization Server has a trusted process for determining tenant membership; users must not be able to edit it as arbitrary metadata.

~~~java
// OrderRepository, Order, and OrderDto are illustrative domain types.
// Java/Spring imports are omitted.

@Component("orderPolicy")
public class OrderPolicy {
    private final OrderRepository repository;

    public OrderPolicy(OrderRepository repository) {
        this.repository = repository;
    }

    public boolean canRead(Authentication authentication, UUID orderId) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)) {
            return false;
        }

        Jwt jwt = jwtAuth.getToken();  // Already verified by Resource Server.
        String subject = jwt.getSubject();
        String tenantId = jwt.getClaimAsString("tenant_id");

        if (subject == null || tenantId == null) {
            return false;
        }

        return repository.existsByIdAndTenantIdAndOwnerSubject(
            orderId, tenantId, subject);
    }
}
~~~

Access permissions are checked based on normalized user and tenant; never take `tenantId` or `subject` directly from client-supplied URL/query/body values. If supporting **multiple issuers**, `sub` is not guaranteed globally unique: use the `(iss, sub)` pair or a stable mapping to a verified internal account, and widen query keys accordingly.

`orderPolicy` is the bean name called from the SpEL expression. The code intentionally returns `false` if authentication is missing or not of the supported type; if the resource server uses **opaque tokens**, a dedicated resolver based on `BearerTokenAuthentication`/introspection-verified principal is needed instead of casting to JWT.

### 5.2. Attaching policy to a service method

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository repository;

    public OrderApplicationService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@orderPolicy.canRead(authentication, #orderId)")
    @Transactional(readOnly = true)
    public OrderDto getOrder(UUID orderId) {
        // Load only records belonging to the right actor, not relying solely
        // on the prior authorization check.
        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();

        if (!(auth instanceof JwtAuthenticationToken jwtAuth)) {
            throw new AccessDeniedException("Invalid actor");
        }

        String subject = jwtAuth.getToken().getSubject();
        String tenantId =
            jwtAuth.getToken().getClaimAsString("tenant_id");

        Order order = repository
            .findByIdAndTenantIdAndOwnerSubject(
                orderId, tenantId, subject)
            .orElseThrow(() ->
                new EntityNotFoundException("Order not found"));

        return OrderDto.from(order);
    }
}
~~~

This is an example of **reading an order by owner**. In a real project, extract a `CurrentActorResolver` to avoid duplicating principal extraction and ensure consistent actor normalization; the illustrative snippet keeps both steps so learners see the difference between *pre-check* and constrained data queries.

**Why check twice?** `@PreAuthorize` is a pre-method gate. Yet permission/resource state can change between the policy check and the actual read/write (TOCTOU – time of check to time of use). Querying by `tenantId`/`ownerSubject` at execution time narrows the risk of leaks from unconstrained queries, and critical write operations may need atomic conditional updates/locks/transactions.

For SpEL to resolve `#orderId`, compile with parameter name info (e.g., `-parameters`) or use Spring Security's parameter naming annotation such as `@P("orderId")`. If parameter names are not discovered, the policy may receive `null`, causing erroneous checks or unexpected denials.

### 5.3. Canceling an order: write rules must be checked at mutation time

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:write') and " +
    "@orderPolicy.canCancel(authentication, #orderId)")
@Transactional
public void cancelOrder(UUID orderId) {
    CurrentActor actor = currentActorResolver.requireCurrent();

    int changed = repository.cancelIfOwnedAndCancellable(
        orderId, actor.tenantId(), actor.subject());

    if (changed != 1) {
        throw new AccessDeniedException(
            "Order is missing, inaccessible, or cannot be cancelled");
    }
}
~~~

`canCancel`, `CurrentActor`, `currentActorResolver`, and `cancelIfOwnedAndCancellable` are **illustrative domain APIs** to be implemented in the project. The repository method must perform a conditional update on `orderId`, tenant, owner, and cancellable status—for example, `UPDATE ... WHERE id=? AND tenant_id=? AND owner_subject=? AND status='PENDING'`—and inspect the updated row count.

Here:

- `@PreAuthorize` rejects the call before entering the method body if missing the scope or denied by policy.
- The conditional update prevents mutating the wrong resource if state changed after the pre-check.
- If stricter business rules apply (e.g., checking inventory or totals), use appropriate transactions/locking and concurrency handling.
- May return 403 or 404 per policy against disclosing resource existence; avoid logging sensitive data on denial.

**Never use `hasAuthority("SCOPE_orders:write")` as a substitute for ownership or tenant checks.**

## 6. Method Security annotations and their limitations

| Annotation/mechanism | When applied | When to use | Key limitations |
|---|---|---|---|
| `@PreAuthorize` | Before the method is called. | Check scopes, roles, parameters, invoke policy beans/ABAC. | Must pass through interceptor; conditions may become stale as data changes. |
| `@PostAuthorize` | After the method returns a result. | Check permissions based on `returnObject` for controlled reads. | Method body has already run; does not stop side effects or data queries. |
| `@PreFilter` | Filters a parameter collection/array per expression. | Restrict input elements prior to processing. | Does not replace validation and permission checks inside transactions. |
| `@PostFilter` | Filters returned collection/stream. | Certain cases returning small policy-filtered lists. | Data has already been loaded; expensive, easy to break pagination, late filtering. |
| `@Secured` | Checks authorities before method in a relatively simple way. | Legacy or static role/authority checks. | Requires enabling explicitly; less expressive than `@PreAuthorize`. |
| JSR-250 `@RolesAllowed` | Checks roles per Spring role rules. | Integrating systems using standard JSR-250 annotations. | Requires enabling JSR-250 method security; role semantics differ from scopes. |

`@PostAuthorize` example:

~~~java
@PostAuthorize("returnObject != null and " +
               "returnObject.ownerSubject == authentication.name")
public OrderView fetchOrderView(UUID orderId) {
    return repository.findView(orderId);
}
~~~

This pattern only illustrates `returnObject` syntax; **it is not the preferred choice** for sensitive data because the record has already been fetched before checking and side effects may have occurred. It also assumes `authentication.name` matches the owner subject, which requires special normalization in multi-issuer/multi-tenant systems. Constrain queries and permissions **before loading** whenever possible.

For very large lists, never fetch all records and rely on `@PostFilter` to discard unauthorized ones: that causes heavy load, breaks pagination, and exposes data to code running before the filter. Filtering with tenant/ownership conditions in the database query is far better.

In Spring Security 6, `@EnableMethodSecurity(securedEnabled = true, jsr250Enabled = true)` can enable additional annotation sets when needed. If using only `@PreAuthorize` and `@PostAuthorize`, default `@EnableMethodSecurity` is usually sufficient.

## 7. Critical limitation: Spring AOP proxies do not intercept every call

This is a common source of security bugs when annotations are added to services without checking real call paths.

### 7.1. Self-invocation bypasses advice in proxy mode

~~~java
@Service
public class BillingService {

    public void processBatch(List<UUID> ids) {
        for (UUID id : ids) {
            this.refundInvoice(id); // Internal call on same instance.
        }
    }

    @PreAuthorize("hasAuthority('SCOPE_billing:refund')")
    public void refundInvoice(UUID invoiceId) {
        // Refund logic.
    }
}
~~~

In default Spring AOP proxy mode, `processBatch` calling `this.refundInvoice(...)` **does not go through the proxy**, and therefore does not trigger the `@PreAuthorize` interceptor on `refundInvoice`. Without permission checks elsewhere, code could issue unauthorized refunds.

**Fix:** place `refundInvoice` in a separate Spring bean and invoke it via an injected bean, or design a public use-case method at the outer boundary carrying the overarching policy. Avoid self-proxy workarounds as a default when a clean separate service works.

~~~java
@Service
class RefundService {

    @PreAuthorize("hasAuthority('SCOPE_billing:refund')")
    public void refund(UUID invoiceId) {
        // Refund domain logic.
    }
}

@Service
class BatchRefundService {
    private final RefundService refunds;

    BatchRefundService(RefundService refunds) {
        this.refunds = refunds;
    }

    public void processBatch(List<UUID> ids) {
        for (UUID id : ids) {
            refunds.refund(id); // Goes through RefundService proxy.
        }
    }
}
~~~

This example still requires a policy governing **who may call `processBatch`** and per-invoice permission constraints; moving the method solves only proxy interception, not ownership.

### 7.2. Method visibility, final, and Spring bean lifecycle

- `private` methods cannot be advised by standard Spring AOP proxies; internal calls to private methods also bypass proxies.
- With subclass-based proxies, `final` methods and `final` classes cannot be overridden to insert advice; Kotlin classes/methods are final by default, requiring the Spring all-open plugin or compatible bean structuring.
- Methods on objects instantiated with `new` outside Spring management receive no advice.
- With JDK dynamic proxies, calls through interfaces/proxies depend on bean type and exposed methods; never rely on an annotation merely "sitting in the file" while ignoring runtime mechanics.
- Calls inside constructors or bean initialization phases may happen before proxies/interceptors are ready.
- Spring AOP has distinct proxy modes and constraints; if a project uses AspectJ weaving, interception characteristics differ. Confirm the active mode.

**Write integration tests calling through real beans obtained from the Spring context** to prove annotations take effect. Calling `new OrderService(...)` directly in unit tests does not test Method Security.

### 7.3. When a public service invokes multiple internal steps

An annotation on a public method acts as a **gate** for the logic it invokes. It is unnecessary to annotate every private helper. However, every public use case that could be called independently from another entry point needs a sufficiently strict policy. Designing boundaries around business actions is easier to verify than scattering annotations on arbitrary helpers.

## 8. Without an HTTP request, where does Authentication come from?

Protecting services raises a practical question: job schedulers, Kafka listeners, batch jobs, event consumers, or background threads may invoke the service. These flows do not automatically possess a logged-in user or an HTTP request's access token.

| Call source | Challenge | Approach |
|---|---|---|
| REST/GraphQL via Resource Server | Carries Bearer token after verification. | Use `SecurityContext` set by Spring Security; service enforces policy. |
| Kafka/RabbitMQ consumer | Messages may originate from other actors; no default HTTP `SecurityContext`. | Authenticate message source/workload identity, validate payload, apply system-actor or verified user-delegation policy. |
| Scheduler/batch | No interactive user. | Design dedicated system use case with narrow permissions, auditing, and appropriate ownership rules. |
| `@Async`, executor, `CompletableFuture` | Thread handoffs can lose context. | If needed, use Spring Security-supported SecurityContext propagation; manage lifecycle and re-verify permissions when appropriate. |
| Internal RPC | May be called by another service. | Authenticate service identity/access token with right audience and authorize in the service. |
| Tests or import scripts | May invoke beans directly. | Never leave covert unguarded bypasses; define capabilities and policies matching real needs. |

**Do not treat a message containing `userId` or an `X-User-Role` header as a trusted identity simply because it came from an internal system.** If work must run on behalf of a user, use a verified delegation mechanism, record the original actor, and constrain permissions accordingly; passing a bare user ID string is insufficient.

Propagating `SecurityContext` to a thread pool can preserve context at launch for short tasks, yet risks **stale permissions**: the user may be disabled or the token may expire before the task runs. Long-running jobs or financial actions require an independent authorization model and execution-time checks.

Spring WebFlux uses `ReactiveSecurityContextHolder` and Reactor Context; never assume Servlet's `ThreadLocal`-based `SecurityContextHolder` works in reactive pipelines.

## 9. Do not use Method Security to "legitimize" invalid tokens

A JWT access token might be parsed to extract `scope=orders:read` while **still unverified**. Never use unverified claims to construct an `Authentication` or populate `SecurityContextHolder` before running a service.

Separate these steps cleanly:

1. **Resource Server authenticates the token:** JWTs must pass signature verification with trusted algorithms/keys, `iss`, lifetime, `aud`, and appropriate token purpose; opaque tokens must be introspected at a trusted Authorization Server with required attributes checked.
2. **Authority mapping:** e.g., `scope=orders:read` maps to `SCOPE_orders:read` via configured converter. A `roles` claim does not automatically become `ROLE_ADMIN` and should be used only if the issuer is authoritative for granting that role to this API.
3. **Method Security checks functional policy:** `@PreAuthorize("hasAuthority('SCOPE_orders:read')")`.
4. **Domain policy checks the object:** tenant/ownership, business state, and concurrency constraints.
5. **Token lifecycle management:** if a signed JWT is still unexpired after revocation, the Resource Server needs a denylist/version/introspection mechanism or acceptable TTL. Method Security does not detect revocation merely from authorities.

**OIDC ID tokens** are primarily for clients to verify login details; **refresh tokens** belong to the flow requesting new access tokens at the Authorization Server. Neither may be used as a Resource Server Bearer access token without an explicit, appropriate validation contract. Stolen and replayed access tokens can still carry valid authorities: protect tokens, shorten TTLs, and apply sender-constrained tokens/revocation where appropriate.

### 401 and 403 errors

| Case | Typical outcome |
|---|---|
| Missing Bearer token on an endpoint requiring authentication | 401, potentially with `WWW-Authenticate: Bearer`. |
| Token with bad signature, issuer, audience, or expired | 401 at authentication step. |
| Valid token lacking order-read scope | 403 from HTTP or method security. |
| Token has scope, but order belongs to another tenant | 403 or 404 per business policy. |
| Service call without Authentication (internal job) | Denied per method policy; HTTP status mapping applies only inside HTTP requests. |

Spring Security's `ExceptionTranslationFilter` and handlers translate many authentication/authorization errors within the HTTP filter chain; exceptions from non-HTTP service calls must be handled appropriately by the job/consumer rather than assuming an HTTP 403 code.

## 10. Transactions, TOCTOU, and data-level permission checks

Method Security intercepts before/after methods, yet permission check time and data commit time do not necessarily coincide.

For example, at `T1` the policy verifies the order belongs to user A. At `T2`, another process transfers ownership to user B. At `T3`, the method still updates the order based on `T1`'s check. Without predicates in the write query, A can modify data they no longer own.

~~~text
T1: @PreAuthorize -> order-42.owner = A -> allow
T2: Another transaction changes order-42 owner to B
T3: UPDATE orders SET status='CANCELLED' WHERE id='order-42'
    (Missing owner/tenant/status conditions)
T4: Update succeeds even though A no longer has permission
~~~

Technical options include:

- **Conditional update:** include `tenant_id`, `owner_id`, and business state in `WHERE`; inspect affected row count.
- **Transactional locking/versioning:** use optimistic locking, row locks, or appropriate isolation if business logic requires stronger decision consistency.
- **Query-embedded policies:** load/read data with tenant/owner predicates rather than over-fetching and filtering late.
- **Distinguish actor permissions from object attributes:** a service with `@PreAuthorize` must still verify business states that can change before commit.

Both Method Security and transaction advice use AOP; advice ordering affects whether permission checks happen inside or outside the transaction. Never assume `@PreAuthorize` always runs under the same transaction isolation as the write; verify `@Order`/advice configuration and actual database constraints when strict consistency is required.

## 11. Designing maintainable and auditable policies

### 11.1. Prefer policy beans over overly long SpEL

You can write:

~~~java
@PreAuthorize("@orderPolicy.canCancel(authentication, #orderId)")
public void cancelOrder(UUID orderId) {
    // ...
}
~~~

Logic inside `OrderPolicy` can check scope, tenant, ownership, and order status. If taking this approach, ensure the bean **never omits scope checks**. For sensitive actions, combine them, e.g.:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:write') and " +
    "@orderPolicy.canCancel(authentication, #orderId)")
~~~

Moving complex logic into an explicit policy/service makes each condition testable and avoids duplicating long expressions across many methods.

### 11.2. Define permission scope at each layer

- **Scope:** access token permission to invoke a capability (e.g., `orders:write`).
- **Role:** role granted within the application (e.g., `ROLE_SUPPORT`), originating from a trusted role source.
- **ABAC:** decisions combining actor, object, tenant, state, and relevant attributes.
- **System capability:** permission to run a specific background task, granted separately and audited.
- **Ownership:** record-level condition, never implicitly inferred from scopes.

Never merge roles from another application, another issuer, or another tenant into local roles just because claim names match. For multi-issuer systems, establish stable user identifiers and appropriate namespaces.

### 11.3. Avoiding annotation coverage gaps

There is no guarantee that every method in an application carries a security annotation. Some use cases are public while others require permissions; maintain a catalog of service boundaries and a "deny-by-default" baseline, and test sensitive actions. At the HTTP layer, `anyRequest().denyAll()` catches undeclared new routes, while at the service layer reviews and tests are essential because an unannotated public method can be called from elsewhere.

One structural option is a public facade service carrying protected methods, with domain helpers called solely through the facade. Never rely solely on naming conventions or "internal only" comments as security boundaries.

## 12. Testing multi-entry-point protection

Tests must cover **actual execution paths through Spring proxies**, not merely check that annotations appear in source code.

### 12.1. Testing HTTP and authorities

With Spring Security Test, simulate a verified JWT at the authorization layer:

~~~java
mockMvc.perform(get("/api/orders/42")
        .with(jwt()
            .jwt(token -> token
                .subject("user-123")
                .claim("tenant_id", "tenant-7"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders:read"))))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/orders/42")
        .with(jwt()
            .jwt(token -> token
                .subject("user-123")
                .claim("tenant_id", "tenant-7"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders:write"))))
    .andExpect(status().isForbidden());
~~~

This example tests **authorization**; database fixtures must ensure order 42 belongs to that owner/tenant for the success case. Spring Security Test's `jwt()` **does not verify signatures or audience**. Separate integration tests running through the real `JwtDecoder` or opaque token introspection tests are required to prove invalid tokens are rejected.

Similarly, a test using `@WithMockUser(authorities = "SCOPE_orders:read")` does not prove a real JWT was validated, and if the application's `OrderPolicy` expects `JwtAuthenticationToken`, a mock user lacks the required principal type. Match test fixtures to the policy under test.

### 12.2. Testing services directly via Spring beans

To catch "controller-only protection" flaws:

1. Create a Spring test context with `@EnableMethodSecurity` active and inject `OrderApplicationService` via dependency injection.
2. Call the service with an `Authentication` lacking `SCOPE_orders:read`; expect `AccessDeniedException` before the repository runs.
3. Call the service with the right scope but wrong owner/tenant; must also be denied.
4. Call the service as a valid authenticated actor for a permitted order; verify correct data is returned.
5. Invoke the service from a **second controller** or another adapter; the policy must still apply.
6. Exercise a self-invocation path like the earlier example to determine whether the interceptor actually runs.
7. Clean up `SecurityContextHolder` cleanly between tests; when setting authentication manually, use `finally { SecurityContextHolder.clearContext(); }`.

If a test instantiates the service with `new`, annotation proxies do not run; that can be a helpful business unit test, yet **it is not a Method Security test**.

### 12.3. Testing non-HTTP call paths

For jobs/message listeners, tests must demonstrate that without an appropriate `Authentication`, protected methods are denied per policy; with an authenticated, narrowly scoped system identity, only delegated actions execute. Never make tests pass by unconditionally creating an `admin` user in the listener.

### 12.4. Expected outcome matrix

| Scenario | Outcome |
|---|---|
| REST route requires auth, no token | 401. |
| Token with wrong audience/issuer/signature | 401, before usable authorities are built. |
| Valid token lacking order-read scope | 403 at route or service. |
| Valid token with scope, wrong tenant/owner | Denied in Method Security/domain policy. |
| Another GraphQL resolver or controller calls same service | Still checked by service policy. |
| `this.refundInvoice` self-invocation in same bean | Test must detect proxy-bypass risk and redesign. |
| Service invoked from batch without actor | Denied or uses explicitly defined system use case, no implicit privileges. |
| Ownership changes between pre-check and update | Conditional write query/transaction blocks unauthorized update. |
| Token revoked as required | Resource Server revocation mechanism rejects token. |
| HTTP test using mock `jwt()` | Verifies policy only; never treated as signature test. |

## 13. Scenario exercises

### Scenario A: one method invoked via two controllers

Controller A protects `/api/orders/{id}/cancel` with `SCOPE_orders:write` and calls `orderService.cancel(id)`. A new Controller B adds `/api/support/orders/{id}/cancel` with `authenticated()` but no scope rule. Both share an unannotated service.

**Questions:**

1. Which path can trigger order cancellation with lower permissions than required?
2. Where should the `SCOPE_orders:write` requirement be placed to constrain cancellation?
3. If the user has the scope yet the order belongs to another tenant, what check is still missing?
4. If a batch handler runs without an HTTP user, how do you represent the system actor safely?

**Solution guide:** Path B can bypass the scope check if the service does not enforce it. Place `@PreAuthorize`/policies on the public application service; enforce owner/tenant checks and atomic state updates. Jobs need explicit policies and system identities—never `permitAll` for convenience.

### Scenario B: annotation present, yet unauthorized refunds occur

A developer places `@PreAuthorize("hasAuthority('SCOPE_billing:refund')")` on `refundInvoice`, but `processBatch` calls `this.refundInvoice(id)` in the same bean.

**Questions:** Why did the annotation not block as expected? How must the call design be fixed? What test catches it?

**Solution guide:** Self-invocation bypasses the Spring proxy in default Spring AOP proxy mode. Route the call through a separate protected Spring bean or an appropriate public use-case boundary; test through the Spring context to verify interception and per-invoice permissions.

### Scenario C: pre-check passes, yet update is still wrong

The policy checks order ownership at T1 and approves. Before the service writes at T3, the order is transferred to another owner at T2. The service updates solely by `WHERE id = ?`.

**Questions:** Did `@PreAuthorize` "break"? At which layer should this be fixed?

**Solution guide:** This is a TOCTOU issue; a single pre-check does not make permissions immutable over time. Include owner/tenant/status conditions in the write query, use locking or suitable transaction isolation, and inspect updated row counts.

### Scenario D: valid JWT intended for another API

A client sends a JWT with `scope=orders:read`, valid signature, yet `aud=["catalog-api"]`. The controller checks scope and the service also has `@PreAuthorize("hasAuthority('SCOPE_orders:read')")`.

**Questions:** Is this secure enough? Which check must reject the token before it reaches the service?

**Solution guide:** No. The Resource Server must reject the token at `aud` validation because it was not issued for `orders-api`; both controller and Method Security rely solely on already-trusted authentication results.

## 14. Implementation checklist

- [ ] Resource Server validates access tokens for correct issuer, audience, signature/introspection, expiration, and token purpose.
- [ ] Scopes in access tokens are mapped to authorities per contract, e.g., `SCOPE_orders:read`; role claims are accepted only from trusted authority sources.
- [ ] HTTP routes have minimum authentication rules and sensible default-deny policies.
- [ ] Public application services performing sensitive actions have Method Security or equivalent permission policies.
- [ ] `@EnableMethodSecurity` is enabled; tests verify interceptors operate on real beans/proxies.
- [ ] Policies check ownership/tenant using verified actors and server data, never trusting client parameters.
- [ ] For write operations, queries/transactions handle the risk of data changing between pre-check and commit.
- [ ] No self-invocation/private/final/non-Spring object paths unintentionally bypass annotations.
- [ ] Jobs, message consumers, async flows, and RPCs use appropriate system identities/delegations; contexts do not leak across requests/tasks.
- [ ] Collection-returning logic filters in the database; avoid relying solely on `@PostFilter` to protect large datasets.
- [ ] Tests cover non-controller call paths, scopes and ownership, decoder/audience checks, and revocation where required.
- [ ] Access/refresh/ID tokens maintain separate lifecycles; Method Security is not mistaken for token replay prevention or revocation.

### Self-assessment questions

1. Why does a controller carrying `@PreAuthorize` not guarantee the same business operation is protected if another entry point is added?
2. What functions do `@EnableMethodSecurity` and `@PreAuthorize` perform during a request carrying an access token?
3. Why is `hasAuthority("SCOPE_orders:read")` insufficient for an endpoint reading a single order?
4. What happens to `@PreAuthorize` when `this.protectedMethod()` is called inside the same bean?
5. Why must `tenant_id` never be taken from a query parameter to grant access?
6. Can `@PostAuthorize` prevent all side effects of the method that just ran?
7. How do you verify real Method Security when using Spring AOP?
8. When a job lacks an HTTP `SecurityContext`, what must be done to run a use case safely?
9. If a JWT has the right scope but the wrong audience, at which layer must it be rejected?
10. When ownership changes between a pre-check and a write transaction, what mechanism protects against it?

**Key takeaway:** Controllers and HTTP filters are important boundaries, yet **business actions must be protected wherever they can be invoked across multiple entry points**. Method Security puts policies on services; queries and domain policies protect specific objects; Resource Servers validate access tokens upfront. All three must work together so the system never grants unintended access—even when adding new routes, running jobs, handling concurrency, or receiving invalid tokens.
