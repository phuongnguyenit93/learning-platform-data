# Interception Layer Order and Interactions Across Multiple Policies

A request in a Spring application can traverse multiple inspection layers: reverse proxy, servlet filters, Spring Security, MVC interceptors, validation, method security, transactions, retries, caching, and business rules. Each layer has its own scope and execution timing. When a request is rejected, it is vital to know which layer made the decision, which layers did not run, and which side effects have already occurred.

The ordering of these layers is not merely a configuration detail. It determines whether requests are authenticated before authorization, whether CORS preflight requests are blocked prematurely, whether validation runs before opening a transaction, whether caching bypasses permission checks, whether retries create a fresh transaction per attempt, and whether a rejected operation has already persisted data.

In declarative programming, annotations and DSLs describe policies to apply. Spring combines them into an execution pipeline. To keep that pipeline safe and predictable, you must understand the layers, chain selection rules, advisor ordering, early termination points, and how to test both outcomes and side effects.

## 1. Map of Request Processing Layers

An HTTP request entering a Spring MVC application normally passes through these conceptual layers:

~~~mermaid
flowchart TD
    A[Client] --> B[Reverse proxy / API gateway]
    B --> C[Servlet container filters]
    C --> D[Spring Security FilterChainProxy]
    D --> E[DispatcherServlet]
    E --> F[HandlerMapping]
    F --> G[HandlerInterceptor]
    G --> H[Argument binding and validation]
    H --> I[Controller]
    I --> J[Service proxy and AOP advisor chain]
    J --> K[Service method]
    K --> L[Repository and database]
    L --> M[Response conversion]
    M --> N[HTTP response]
~~~

This is a conceptual diagram, not an absolute list for every application. Some applications have no gateway, do not use MVC, or place certain responsibilities in another layer. Exact filter and AOP advisor ordering also depends on configuration and library versions.

| Layer | Scope | Can Stop the Request? |
|---|---|---|
| Reverse proxy/gateway | Before the application, by host, IP, route, or quota | Yes |
| Servlet Filter | All requests matching servlet mappings | Yes |
| Spring Security filter chain | Authentication, authorization, CSRF, security headers, and related policies | Yes |
| `HandlerInterceptor` | Requests already mapped by MVC to a handler | Yes, via `preHandle` result |
| Binding/validation | Converting requests into arguments and validating data | Yes, usually via exception |
| Method security/AOP | Method invocations through Spring proxies | Yes, usually via exception |
| Transaction | Scope of data operations | Can roll back on error |
| Repository/database | Queries, constraints, and data writes | Can reject or fail |

Not every request reaches a controller. A request can be terminated by a gateway, filter, or Spring Security before `DispatcherServlet` processes it. Likewise, a service method might never execute if validation or authorization rejects the request beforehand.

## 2. Servlet Filters and Spring Security

### Servlet Filters Run Before MVC

Servlet filters receive requests and responses at the servlet layer. They can inspect headers, log, attach request IDs, enforce body size limits, handle CORS, or block requests by policy.

A filter can:

- Perform work before calling the next filter.
- Call `chain.doFilter` to pass the request to the next layer.
- Perform work after downstream layers return.
- Terminate early by writing a response without calling `chain.doFilter`.

Example timing filter:

~~~java
public final class RequestTimingFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        long started = System.nanoTime();
        try {
            filterChain.doFilter(request, response);
        } finally {
            long elapsed = System.nanoTime() - started;
            // Record metric; do not log sensitive request contents.
        }
    }
}
~~~

A wrapper-style filter can observe both before and after the processing chain. If a filter rejects a request, downstream filters do not run; the `finally` block still executes to release resources or record metrics.

### Spring Security Uses `FilterChainProxy`

Spring Security integrates into the servlet filter chain via `DelegatingFilterProxy` and `FilterChainProxy`. `FilterChainProxy` picks a matching `SecurityFilterChain` for the request and runs the security filters configured inside that chain.

A `SecurityFilterChain` can hold policies such as:

- Security context and authentication.
- Security headers.
- CORS and CSRF.
- Logout.
- Authentication mechanisms such as form login, HTTP Basic, or bearer tokens.
- Exception translation.
- Request authorization.

Not every application enables all of these filters. The actual filter list depends on configuration.

### Filter Order

Filters in Spring Security have relative positions registered by the framework. When adding a custom filter, position it before or after a known filter using the appropriate API, for example:

~~~java
http.addFilterBefore(
    requestIdFilter,
    UsernamePasswordAuthenticationFilter.class
);
~~~

Do not register the same filter in both the servlet container and `SecurityFilterChain` unless you clearly understand its lifecycle, as it could execute twice. Nor should you pick a position arbitrarily from an online snippet; identify which data the filter needs and which decisions it must precede or follow.

For instance, a filter extracting bearer tokens must run in an appropriate position so authentication is established before authorization. A metrics-only filter does not need `SecurityContext` and can reside in the general servlet layer.

### `ExceptionTranslationFilter` and `AuthorizationFilter`

In the Spring Security chain, `ExceptionTranslationFilter` turns security exceptions thrown downstream into appropriate HTTP behavior, such as starting an authentication entry point for unauthenticated requests or invoking an access-denied handler when an authenticated user lacks permissions.

`AuthorizationFilter` enforces authorization decisions according to configuration. When authorization denies access, an exception propagates back to the security handling layer to produce the response.

Because exact filter ordering and components can evolve across versions, use public DSL configuration and inspect the live filter chain while debugging instead of manually reordering all internal filters.

## 3. Selecting a `SecurityFilterChain`: Ordering Multiple Chains

An application can have multiple `SecurityFilterChain`s, for example:

- Stateless API using bearer tokens.
- Admin area using form login and sessions.
- Actuator endpoints with a dedicated policy.
- Public endpoints.

Spring Security selects the first chain matching the request in priority order. Therefore, ordering among chain beans is critical. Once a chain matches, subsequent chains are not applied to that request.

Example configuration:

~~~java
@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .csrf(csrf -> csrf.disable())
        .sessionManagement(session ->
            session.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            )
        )
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .anyRequest().authenticated()
        );
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults());
    return http.build();
}
~~~

In this example, the API chain receives requests matching `/api/**`; other requests are handled by the web chain. If a general chain had higher priority and matched all requests, the API chain behind it would never be chosen.

### Distinguishing `securityMatcher` and `requestMatchers`

- `securityMatcher` decides which requests belong to a `SecurityFilterChain`.
- `requestMatchers` inside `authorizeHttpRequests` decides permissions for requests after that chain is selected.

Confusing these two scopes can open vulnerabilities or prevent policies from running as expected. An endpoint marked `permitAll` in chain A does not guarantee chain A will actually be selected for that endpoint.

### Always Have an Appropriate Fallback Chain

If no chain matches, a request may bypass Spring Security's security filters. For applications needing default protection, configure a final chain covering remaining requests and apply appropriate deny-by-default or authentication-required rules.

Tests must verify both which chain expected paths enter and that unexpected paths do not fall into an unprotected region.

## 4. Policy Order Inside a `SecurityFilterChain`

Not every policy is a simple authorization list. Some filters establish context, some authenticate identities, some validate tokens, some handle errors, and some decide permissions.

A common conceptual order:

1. Establish security context for the request.
2. Apply security headers and CORS as configured.
3. Validate CSRF if required by the authentication mechanism and configuration.
4. Handle logout or authentication mechanisms.
5. Store `Authentication` in `SecurityContext`.
6. Translate security exceptions from subsequent steps.
7. Evaluate request authorization.
8. Forward the request to `DispatcherServlet` if permitted.

Exact filter order is managed by Spring Security; the list above explains policy relationships, not instructions for manually sorting filters.

### CORS Must Be Handled Properly Before Authentication

Browsers send CORS preflight requests using `OPTIONS`. Preflights usually do not carry cookies/sessions from the real request. If authentication blocks `OPTIONS` before CORS policy runs, the browser cannot send the main request even when the endpoint allows it.

When using Spring Security, configure integrated CORS so preflights are handled properly. Avoid solving this by permitting all `OPTIONS` requests globally if doing so unintentionally widens access.

### CSRF Depends on How Credentials Are Sent

CSRF is especially critical when browsers automatically send credentials like cookies/sessions. For APIs using bearer tokens explicitly attached by clients in the `Authorization` header without relying on automatic cookies, the risk model differs; CSRF can be configured specifically for stateless chains.

Do not disable CSRF simply because URLs start with `/api`. Verify whether browsers automatically send credentials and whether the chain handles browser requests.

### Authentication Must Precede Authorization

Authorization needs an identity or principal to decide. If a request is unauthenticated, systems typically invoke an authentication entry point; if authenticated yet lacking permissions, they return access denied.

The two outcomes usually differ:

- 401: authentication required or invalid credentials.
- 403: authenticated, yet not permitted to perform the action.

Some systems intentionally return 404 to avoid disclosing a resource's existence. That behavior should be an explicitly designed and tested policy, not an accidental side effect of filter order.

## 5. `HandlerInterceptor` Resides at the Spring MVC Layer

`HandlerInterceptor` is invoked after `DispatcherServlet` has located a matching handler. It is useful for concerns tied to MVC handlers, such as enriching models, recording handler metadata, or checking a UI-layer condition.

Main callbacks:

- `preHandle` runs before the handler; returning `false` stops handler execution.
- `postHandle` runs after the handler succeeds, before view rendering in synchronous MVC flow.
- `afterCompletion` runs after request completion and can receive any exception.

Example:

~~~java
public final class TenantHeaderInterceptor implements HandlerInterceptor {
    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {

        String tenant = request.getHeader("X-Tenant");
        if (tenant == null || tenant.isBlank()) {
            response.setStatus(HttpServletResponse.SC_BAD_REQUEST);
            return false;
        }
        return true;
    }
}
~~~

This example only checks header presence. Never trust a client-sent tenant value to authorize data access. Verify that the tenant belongs to the principal and enforce tenant scoping in services/repositories or a trustworthy policy layer.

### Interceptors Do Not Replace Spring Security

Interceptors run after `SecurityFilterChain` and only within the MVC pipeline. They do not protect requests that bypass `DispatcherServlet`, such as certain static resources, other servlets, or endpoints in other layers.

For authentication and authorization, prefer Spring Security. Interceptors suit MVC-specific concerns, not serving as the sole security boundary.

### Async Requests and Callbacks

In MVC async processing, a request can leave the initial servlet thread and complete later. Interceptors provide related callbacks like `AsyncHandlerInterceptor.afterConcurrentHandlingStarted`. Do not assume `postHandle` and `afterCompletion` occur at the exact same points as in a simple synchronous request.

If storing context in `ThreadLocal`, carefully propagate and clean up context across thread switches. Never let tenant, security, or tracing contexts leak into another request.

## 6. Binding and Validation Before Invoking the Controller

In Spring MVC, request bodies, path variables, query parameters, and form data are converted into handler arguments. Validation can then run when parameters are annotated appropriately, such as with `@Valid` or `@Validated`.

Example:

~~~java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {}

public record OrderLineRequest(
    @NotBlank String productId,
    @Positive int quantity
) {}

@PostMapping("/orders")
ResponseEntity<OrderView> create(
        @Valid @RequestBody CreateOrderRequest request) {
    return ResponseEntity.ok(orderService.create(request));
}
~~~

If binding or validation fails, the controller method may never be called. This prevents opening transactions or triggering side effects for malformed payloads.

### Multi-Layer Validation Has Distinct Purposes

- Request validation checks input data and format.
- Method validation checks method invocation contracts, depending on Spring and Bean Validation configuration.
- Domain validation checks business invariants.
- Database constraints protect integrity at the storage layer.

Do not cram every rule into controller annotations. A business rule must remain active when the service is invoked from a message listener, batch job, or another controller.

### Method Validation and Proxies

Method validation in Spring may run through proxies or MVC mechanisms depending on version and setup. With AOP-based method validation, internal calls within the same object (self-invocation) may bypass the proxy so advice never runs.

Verify clearly at which boundary validation is enforced. Test by invoking through real Spring beans, not by calling `new` and expecting interceptors to run automatically.

## 7. Method Security and AOP Advisors

### Method Security Guards Service Boundaries

Method security enforces permissions on method invocations, which is valuable when the same service is called from REST controllers, message listeners, scheduled jobs, or internal code.

Example:

~~~java
@Service
public class InvoiceService {
    @PreAuthorize("hasAuthority('invoice:read')")
    public InvoiceView getInvoice(String invoiceId) {
        // Read invoice within the principal's tenant scope.
        return loadInvoice(invoiceId);
    }

    @PreAuthorize("hasAuthority('invoice:approve')")
    public void approve(String invoiceId) {
        // Perform approval.
    }
}
~~~

Method security must be enabled in application configuration, e.g., `@EnableMethodSecurity`. Annotations do not take effect merely by appearing on a method.

Method security is normally applied through Spring AOP proxies. Calling from one method to another on the same instance (self-invocation) bypasses the proxy and can skip `@PreAuthorize`. Place protected boundaries on suitable beans/services and test by invoking through real Spring beans.

### `PreAuthorize` and `PostAuthorize`

- `@PreAuthorize` evaluates permissions before the method body executes.
- `@PostAuthorize` evaluates after the method returns and can inspect the returned object.
- `@PreFilter` and `@PostFilter` can filter parameters or return collections using expressions.

For data mutations, use `@PreAuthorize` to block before side effects occur. Do not use `@PostAuthorize` as the primary guard for writes: if a transaction commits before post-authorization denies access, data may already be altered even though the client receives 403.

### AOP Advisors Form a Chain Wrapping Method Calls

Spring AOP can apply multiple advisors to a single bean:

- Method security.
- Transaction management.
- Retry.
- Caching.
- Metrics or tracing.
- Auditing.

Visualize them as nested wrappers. An outer advisor runs its pre-logic before calling the inner advisor, then runs its post-logic after the inner advisor returns.

Conceptual example:

~~~text
Security advice
  -> Transaction advice
      -> Retry advice
          -> Service method
~~~

This is merely a hypothetical setup. Actual order depends on advisor ordering and framework configuration; never infer it from annotation order in source code.

### `@Order` and Advisor Ordering

Spring lets you control ordering of some advisors via `Ordered`, `@Order`, or corresponding configuration properties. However, not every annotation has an independent order freely rearrangeable everywhere. Identify which advisors are registered, their default orders, and which configuration applies in your version.

When order between two concerns matters, configure it explicitly, document the reason, and write integration tests to verify it. Avoid relying on accidental bean registration order.

## 8. Transactions, Retries, and Side Effects

### Validation and Authorization Should Block Before Writing

A safe write operation typically follows this order:

1. Authenticate the principal.
2. Check permissions for the action type.
3. Verify tenant and permissions on the specific resource.
4. Validate input format.
5. Check required business invariants.
6. Begin the transaction for updates.
7. Write data and commit.
8. Publish events post-commit or via outbox.

Some domain checks belong inside the transaction to prevent race conditions. For example, checking stock and decrementing stock must be protected by a transaction and appropriate locking/constraints; checking only before the transaction opens a race window.

### Retry Outside Transaction or Transaction Outside Retry?

Ordering produces different behaviors:

~~~text
Retry
  -> Transaction
      -> One attempt
~~~

In this layout, each retry enters a fresh transaction. This is usually desired when an attempt fails and rolls back.

~~~text
Transaction
  -> Retry
      -> Attempt 1
      -> Attempt 2
~~~

In this layout, attempts share the same transaction. If one attempt marks the transaction rollback-only, subsequent attempts cannot salvage that transaction.

That is why advisor order matters when combining `@Retryable` and `@Transactional`. Never assume two annotations automatically arrange themselves safely across all setups.

### Retries Do Not Make Side Effects Safe

A request timeout can occur after the server has already committed. Retrying can create a duplicate order if the operation is not idempotent.

For commands that may be sent repeatedly, use idempotency keys or unique business keys, store processing outcomes, and guard updates with transactions/constraints. Never blindly retry non-transient errors such as validation, authorization, or data conflicts.

### Audit and Outbox

If audit events must stay consistent with data changes, write audit records in the same transaction or use a transactional outbox. Publishing messages directly before commit can let consumers see events for changes that later roll back; publishing after commit risks losing events if the process crashes between the two steps.

An outbox stores events in the same transaction as business data; a publisher dispatches pending events. Consumers must be idempotent because messages may be delivered more than once.

## 9. Caching and Security Must Coordinate

Caching reduces cost, yet can alter invocation paths. If cache advice wraps outside method security, a cache hit can return data without running the inner security advice.

Risk chain example:

~~~text
Cache advice
  -> Method security
      -> Service method
~~~

On a cache hit, execution can stop at the cache and never reach method security. Never rely on method security inside caching to protect returned data.

### Designing Safely

- Ensure authorization executes before returning cached data.
- Include tenant/user or required permission scope in cache keys whenever results vary by principal.
- Do not use shared caches for sensitive data unless key and policy isolation are proven.
- Invalidate caches after mutations for the exact entity and tenant.
- Test two principals with different permissions against the same cache key.

Options include placing permission checks in the caller layer before caching, or caching only principal-independent data and filtering after retrieval. The right choice depends on data model and cost.

## 10. Rate Limiting, Tenants, and Inspection Order

Rate limiting can sit at several layers:

| Limit Type | Required Information | Appropriate Placement |
|---|---|---|
| By IP/network source | IP verified via trusted proxies | Gateway or early filter |
| By client/API key | Client identity | After credential authentication |
| By user | Principal | After authentication |
| By tenant | Verified tenant belonging to principal | After tenant resolution and basic authorization |
| By resource/business op | Entity ID and access permissions | Service/domain boundary |

Do not trust client-supplied `X-Forwarded-For` or tenant headers unless the gateway configures trusted proxy lists and normalizes headers. Otherwise, clients can spoof IPs or tenants to bypass quotas.

Rate limiting too early may lack user/tenant identity; too late allows expensive work before throttling. Choose the placement based on needed data and the cost being protected.

## 11. Policy Interaction Matrix

| Policy A | Policy B | Required Order/Relationship | Error if Misordered |
|---|---|---|---|
| CORS | Authentication | Preflights must be handled before requiring credentials for real requests | Browsers fail to send main requests |
| Authentication | Authorization | Principal established before evaluating permissions | 401/403 not distinguished accurately |
| Tenant resolution | Data access | Tenant verified and bound to principal before querying | Cross-tenant data access |
| Request validation | Transaction | Reject bad input before opening a transaction; domain invariants still protected inside transaction | Wasted resources or race conditions |
| `PreAuthorize` | Transaction | Check permissions before method body and any advice with side effects | Other advice may perform side effects before permission check if misordered |
| `PostAuthorize` | Data writes | Do not use post-checks as primary guard for mutations | May commit before returning 403 |
| Retry | Transaction | Explicitly choose one transaction per attempt vs. one transaction around retries | Retrying inside a rollback-only transaction |
| Security | Cache | Authorization remains enforced even on cache hits | Data leakage across users/tenants |
| Rate limit | Authentication | Position according to quota type and required identity | False blocks or easy quota bypass |
| Audit | Transaction | Audit stays consistent with commit, usually via same transaction/outbox | Wrong audit or lost events |

Policies can execute across multiple layers. The table states required relationships rather than forcing one identical ordering onto every application.

### Filters in Spring Integration Message Flows

Spring Integration also has `MessageFilter` in the `IntegrationFlow` DSL. This filters messages inside an integration flow, distinct from servlet filters and Spring Security filters. `MessageFilter` evaluates payloads or messages using a selector; accepted messages continue, while rejected messages can be discarded or trigger exceptions depending on configuration.

Example order-processing flow:

~~~java
@Bean
IntegrationFlow orderFlow(
        OrderPolicy policy,
        OrderNormalizer normalizer,
        OrderValidator validator) {

    return IntegrationFlow.from("orders.input")
        .filter(
            OrderMessage.class,
            policy::isAllowed,
            spec -> spec.throwExceptionOnRejection(true)
        )
        .transform(OrderMessage.class, normalizer::normalize)
        .filter(
            OrderMessage.class,
            validator::isValid,
            spec -> spec.throwExceptionOnRejection(true)
        )
        .route(OrderMessage.class, OrderMessage::type, mapping -> {
            mapping.channelMapping("PAYMENT", "orders.payment");
            mapping.channelMapping("REFUND", "orders.refund");
        })
        .get();
}
~~~

This is an illustrative Java DSL example; selectors, payload types, and endpoints must match the application's real model. Ordering here matters: `policy` checks messages before transformation, `normalizer` normalizes payloads, `validator` checks structure/business rules, and then the router picks the branch. If `policy` needs normalized fields, reorder intentionally and verify normalization does not drop data needed for decisions.

A rejected filter does not equate to HTTP 403. In message flows, rejected messages can be dropped, sent to a discard channel, or raise `MessageRejectedException`. Choose behavior explicitly so messages do not vanish silently when business processes need rejection tracking.

`ChannelInterceptor` has a different scope: it observes send/receive operations on a `MessageChannel`, such as `preSend`, `postSend`, `afterSendCompletion`, `preReceive`, and `postReceive`. It does not replace filters/handlers in `IntegrationFlow` and does not inspect all business message rules itself. Endpoint advice chains wrap handler invocations and can apply retries or transactions to a specific endpoint. Distinguish these three scopes when deciding where policies execute.

When messages traverse multiple channels or arrive from a broker, never implicitly trust tenant, user, or authority fields in message headers. Use only metadata generated or verified at a trustworthy ingress; if messages arrive from external sources, verify signatures/credentials and attach verified identities before applying policies.

`IntegrationFlow` tests should verify that valid messages reach the right endpoint/branch, filtered-out messages never invoke downstream handlers, and discard or exception mode matches the contract. If using error channels, verify exceptions route to the error-handling flow; if using `ChannelInterceptor`, verify send/receive callbacks and context cleanup on failure.

## 12. Early Termination Points and Error Codes

A request can stop at several layers. Know which layer owns generating the response:

| Stopping Point | Example | Typical Result |
|---|---|---|
| Gateway | Quota exceeded, blocked IP | 429, 403, or custom response |
| Authentication filter | Missing/expired token | 401 |
| Authorization filter | Missing authority | 403 |
| CSRF filter | Invalid CSRF token | 403 |
| MVC binding/validation | Malformed JSON or invalid field | 400 or validation response per config |
| Method security | `@PreAuthorize` denial | 403 or access-denied response |
| Domain service | Business state disallows action | 409, 422, or contract error code |
| Database | Constraint violation | Mapped to appropriate error, often 409/400 depending on case |

Do not turn every exception into 500 or return a single uncoded message. Responses should be consistent without leaking sensitive information, such as details revealing that a confidential resource exists.

### Exceptions in Security Filters Differ from Exceptions in MVC

Spring Security filters run before `DispatcherServlet`. `@ControllerAdvice` generally handles exceptions inside the MVC flow; it does not automatically catch every exception thrown before `DispatcherServlet` receives the request.

Therefore:

- Authentication failures use `AuthenticationEntryPoint` or an equivalent mechanism.
- Access denials in the security layer use `AccessDeniedHandler`.
- Exceptions in controllers/services can be handled by `@ExceptionHandler` or `@ControllerAdvice`.
- Exceptions in custom servlet filters need an explicit response-handling strategy.

If you want one uniform JSON error format, configure each handler point so they share the same error schema.

## 13. Example Configuration Combining Multiple Layers

Suppose an invoice-creation API has these requirements:

- Only authenticated users may access.
- User must hold authority `invoice:create`.
- Tenant in the request must belong to the principal.
- Payload must be valid.
- Invoice creation runs inside a transaction.
- Retries apply only to transient errors and must be idempotent.
- Audit events are published only after data commits.

One layering layout:

~~~java
@RestController
@RequestMapping("/api/invoices")
class InvoiceController {
    private final InvoiceService invoiceService;

    InvoiceController(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @PostMapping
    ResponseEntity<InvoiceView> create(
            @Valid @RequestBody CreateInvoiceRequest request,
            Authentication authentication) {

        InvoiceView created = invoiceService.create(
            authentication.getName(),
            request
        );
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }
}

@Service
class InvoiceService {
    @PreAuthorize("hasAuthority('invoice:create')")
    @Transactional
    public InvoiceView create(
            String actorId,
            CreateInvoiceRequest request) {
        // Verify tenant belongs to actor and check business invariants.
        // Save invoice and outbox event in the same transaction.
        return createInvoiceAndOutbox(actorId, request);
    }
}
~~~

This snippet illustrates boundaries. In real applications, `actorId` must not be trusted from the request body; obtain the principal from `SecurityContext` or pass an authenticated context. Tenant checks must use trustworthy data, and the service must be called through a Spring proxy so method security and transaction advice apply.

If retries are added, determine advisor order and idempotency keys. Do not mechanically add `@Retryable` onto data-writing methods without knowing which transaction is created for each attempt.

## 14. Testing Ordering and Layer Interactions

### Testing Only the Outcome Is Not Enough

A request returning 403 does not prove the system blocked it at the right boundary. A service might have written data before being rejected by post-authorization. Verify:

- Response status and error body.
- Whether the service was invoked.
- Whether the repository performed writes.
- Whether the transaction committed or rolled back.
- Whether the cache was read or written.
- Whether audit/outbox events appeared.
- Which filters/interceptors executed.

### Testing `SecurityFilterChain`

Use `MockMvc` with Spring Security test support to verify:

- API requests select the right chain.
- Requests missing tokens receive 401.
- Authenticated users lacking authority receive 403.
- Authorized users proceed.
- Preflight `OPTIONS` receive matching CORS responses.
- Requests outside matchers remain protected by the fallback chain.

Test observable behavior rather than coupling tightly to internal filter lists that may change across versions.

### Testing MVC Interceptors and Validation

Create tests verifying:

- When `preHandle` returns `false`, the controller is not called.
- Invalid request bodies return schema-compliant validation errors.
- Valid requests reach the controller.
- Async requests do not leak contexts or `ThreadLocal` values.

### Testing AOP Advisor Order

You can create advice or collaborators that record events into a list:

~~~text
security-before
transaction-begin
retry-attempt-1
service-call
transaction-rollback
retry-attempt-2
service-call
transaction-commit
security-after
~~~

This is an expected trace for one specific design, not Spring's universal default order. Tests should compare the trace against the order the application explicitly configured.

### Testing Zero Side Effects on Rejection

For instance, a user lacking `approve` permission:

- Response is 403.
- Service method body never runs when `@PreAuthorize` sits at the proxy boundary.
- Database remains unchanged.
- No outbox event is written.
- No cache entry stores unauthorized results.

This is a stronger test than merely asserting a status code.

### Testing Cache and Tenant Isolation

Run two principals from two different tenants calling the same endpoint and same logical entity ID. Verify:

- Cache keys isolate the required scope.
- Tenant A's response is never returned to Tenant B.
- Authorization still executes on cache hits.
- Invalidation after mutation does not mistakenly evict another tenant's cache.

### Testing Retries and Transactions

Simulate the first attempt hitting a transient error and the second succeeding. Verify:

- A new transaction opens for each attempt if required.
- Failed attempts leave no partial data behind.
- Idempotency keys prevent duplicate writes.
- Outbox events represent only committed results.
- Non-retryable errors are not retried.

## 15. Observing Ordering in Runtime Environments

When requests are unexpectedly blocked, capture enough observability to identify the deciding layer:

- Request ID or trace ID across gateway, servlet, and service.
- Selected security chain and matching route matcher.
- Authentication outcome and authorization decision without exposing credentials.
- Mapped handler/controller.
- Whether the service method ran or was blocked by method security.
- Transaction start, commit, or rollback.
- Cache hit/miss and tenant scope.
- Retry attempts, exception classes, and final outcome.

Never log access tokens, cookies, passwords, sensitive payloads, or authorization expressions containing secret data. Logging decisions, policy codes, and sanitized identifiers suffices for most investigations.

Spring Security debug logging can reveal the filter chain during development. Avoid leaving overly verbose logging on long-term in production if it exposes data or creates excessive log volume.

## 16. Process for Determining the Right Order

When adding a new policy, answer in sequence:

1. Which data does the policy need: IP, token, principal, tenant, request body, entity, or method result?
2. Which is the earliest layer that already holds reliable data for it?
3. Does the policy need to stop requests before entering MVC?
4. Does the policy need to run before transactions, caching, or retries?
5. On rejection, should the response come from the gateway, security handler, MVC, or a filter?
6. Which side effects must definitely not have occurred when the policy rejects?
7. Could another policy bypass it via short-circuiting or cache hits?
8. Which tests prove the intended order and outcome?

Then document that order as an application contract, configure it explicitly where possible, and test with trace or side-effect assertions. Never leave critical ordering dependent on config file order or accidental component registration order.

## 17. Common Misconceptions

**"All Spring annotations run in the order they appear on the method."** False. Annotations are usually handled by separate advisors or subsystems; ordering depends on configuration and explicit order values.

**"When multiple `SecurityFilterChain` beans exist, all of them run."** False. `FilterChainProxy` selects the first chain matching the request.

**"`requestMatchers` and `securityMatcher` are the same."** False. One selects the chain; the other applies authorization inside the chosen chain.

**"`HandlerInterceptor` is enough to protect an endpoint."** False. It belongs to MVC and runs after the filter chain; not every request enters MVC.

**"`@PostAuthorize` ensures mutations are not committed when the user lacks permission."** False. Post-checks happen after the method body; transactions may already commit depending on advisor order. Use pre-authorization for permissions checked before side effects.

**"`@Transactional` and `@Retryable` coordinate safely on their own."** False. Advisor order determines whether a transaction wraps retries or each attempt gets its own transaction.

**"Cache hits always still run method security."** False if cache advice wraps outside security advice. Design ordering and cache keys to prevent data leaks.

**"`@ControllerAdvice` handles every request exception."** False. Exceptions in security/servlet filters before `DispatcherServlet` need handlers at their respective layers.

**"Returning 403 proves the request was safely blocked."** False. Verify no writes, events, cache entries, or side effects happened before rejection.

## 18. Self-Check Questions

1. Which layers does a request traverse before reaching a controller in a Spring MVC application?
2. By what rule does `FilterChainProxy` select a `SecurityFilterChain`?
3. What is the difference between `securityMatcher` and `requestMatchers`?
4. Why can CORS preflight requests fail if authentication blocks `OPTIONS` too early?
5. What limitation prevents `HandlerInterceptor` from replacing Spring Security?
6. Why is `@PreAuthorize` better suited than `@PostAuthorize` for protecting write operations?
7. How does advisor order alter the way `@Retryable` and `@Transactional` interact?
8. What vulnerability can arise if cache advice wraps outside method security?
9. Why does `@ControllerAdvice` not automatically handle every error inside the security filter chain?
10. When testing a rejected request, which side effects besides the status code should be verified?

Interception layers in Spring form a pipeline of policies with different scopes and timings. Choose the right layer for the data a policy needs, distinguish `SecurityFilterChain` selection from authorization within a chain, and explicitly configure ordering across method security, transactions, retries, and caching. Tests must prove requests stop at the intended boundary without leaving unintended side effects behind.
