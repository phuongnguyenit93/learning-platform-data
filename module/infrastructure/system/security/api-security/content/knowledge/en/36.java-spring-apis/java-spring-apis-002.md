# Method Security and AuthorizationManager

Spring Security protects APIs at two layers. HTTP request authorization decides which routes a request is allowed to reach; method security decides whether a principal is permitted to invoke a specific business method. The method layer is especially important when multiple controllers, message listeners, scheduled jobs, or other services invoke the same business operation.

For example, `GET /api/orders/{id}` and a message listener might both call `OrderService.getOrder(id)`. If roles are only checked in the controller, the message listener or a newly added controller could invoke the service without passing through that check. Placing policy at the service method protects the shared business execution point.

**Method security does not replace authentication or HTTP security.** It uses the current `Authentication` to check permissions before or after method invocation. A sound design combines request-level policy, method-level policy, object/tenant authorization, validation, and business rules.

## 1. Two Layers of Authorization in Spring Security

HTTP authorization and method security answer different questions:

| Layer | Question | Example |
|---|---|---|
| HTTP request authorization | Can the principal call this HTTP route/method? | Only users with `order:read` authority may call `GET /api/orders/**` |
| Method security | Can the principal execute this operation with specific arguments/context? | User may only read orders belonging to their tenant |
| Domain/business policy | Is the operation valid given current state and business rules? | Only unshipped orders can be canceled |

An HTTP configuration can block most invalid requests:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/actuator/health").permitAll()
            .requestMatchers("/api/admin/**").hasAuthority("admin:access")
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

This is only an example of request-level policy. It does not know whether the user is allowed to read `order-42`, update accounts in a specific tenant, or refund a particular payment. Those decisions belong near service/domain logic.

### 1.1. Why Not Protect Only Controllers?

Controllers are not the only callers of services:

- REST controllers.
- GraphQL resolvers.
- Message listeners/consumers.
- Scheduled jobs.
- Batch processes.
- Other services within the same application.
- Tests or integration adapters.

If authorization lives only in the controller, a new call path can accidentally bypass policy. Method security places checks at the bean method shared by those call paths.

Method security still relies on method calls going through a Spring proxy. It does not automatically protect direct calls on objects instantiated with `new`, self-invocation calls, or code executing outside the Spring context.

## 2. Enabling Method Security

With Spring Boot 3 and Spring Security 6, enable method security using `@EnableMethodSecurity`:

```java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

By default:

- Pre/post annotations are enabled (`prePostEnabled = true`).
- `@Secured` is not enabled by default.
- JSR-250 annotations such as `@RolesAllowed` are not enabled by default.

If the application needs those annotations:

```java
@Configuration
@EnableMethodSecurity(
    securedEnabled = true,
    jsr250Enabled = true
)
public class MethodSecurityConfiguration {
}
```

There is no need to re-enable `prePostEnabled` since it is already the default. In older applications using `@EnableGlobalMethodSecurity`, plan to migrate to `@EnableMethodSecurity` when upgrading Spring Security; do not mix the two configurations arbitrarily.

### 2.1. Dependencies

With Spring Boot, include the appropriate starter for your application:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
```

If the API verifies JWT/OAuth2 access tokens, add the resource server starter matching your Spring Boot version:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Do not manually pin individual Spring Security versions when Spring Boot dependency management already manages a compatible set of versions.

## 3. Core Method Security Annotations

Spring Security provides pre/post annotations to check permissions before or after method invocation.

| Annotation | Timing | Purpose |
|---|---|---|
| `@PreAuthorize` | Before method runs | Decides whether the caller may invoke the method |
| `@PostAuthorize` | After method returns | Evaluates a condition based on the return value |
| `@PreFilter` | Before method runs | Filters elements in an input collection/array/map |
| `@PostFilter` | After method returns | Filters elements in a returned collection/array/map |
| `@Secured` | Before method | Checks authorities against a simple role/authority list |
| `@RolesAllowed` | Before method | JSR-250 role-based access control |

In business APIs, `@PreAuthorize` is typically the primary choice because it can combine authorities with method parameters and object-level policies.

## 4. @PreAuthorize: Checking Before Execution

`@PreAuthorize` evaluates an expression before the method is invoked. If the policy denies access, the method body does not execute.

```java
@Service
public class ReportService {

    @PreAuthorize("hasAuthority('report:read')")
    public Report getReport(UUID reportId) {
        return reportRepository.findById(reportId)
            .orElseThrow(() -> new ReportNotFoundException(reportId));
    }

    @PreAuthorize("hasAuthority('report:export')")
    public byte[] exportReport(UUID reportId) {
        return reportExporter.export(reportId);
    }
}
```

In this example:

- `report:read` and `report:export` are exact authorities.
- A user with read permission does not necessarily have export permission.
- The policy lives on the service, so any caller passing through the bean's Spring proxy is checked.

### 4.1. hasAuthority vs. hasRole

These two methods differ in their prefix handling:

```java
@Service
public class OrderQueryService {

    @PreAuthorize("hasAuthority('order:read')")
    public Order getOrder(UUID id) { ... }

    @PreAuthorize("hasRole('ADMIN')")
    public void rebuildIndex() { ... }

    @PreAuthorize("hasAnyRole('ADMIN', 'SUPPORT')")
    public void reopenCase(UUID caseId) { ... }

    @PreAuthorize("hasAnyAuthority('order:read', 'order:manage')")
    public List<Order> findOrders() { ... }
}
```

- `hasAuthority('order:read')` matches the exact authority `order:read`.
- `hasRole('ADMIN')` looks for authority `ROLE_ADMIN` by default.
- `hasAnyRole` also applies the `ROLE_` prefix by default.
- `hasAnyAuthority` matches the provided authority names directly without adding `ROLE_`.

Standardize conventions across the authorization server, JWT converter, and method policies. Avoid mixing `ROLE_ADMIN`, `admin`, and `admin:access` without clear mappings.

### 4.2. Roles and Permissions Are Not the Same

Roles typically group permissions by responsibility, whereas authorities/permissions describe specific actions:

| Role | Illustrative Authorities |
|---|---|
| `ROLE_ORDER_READER` | `order:read` |
| `ROLE_ORDER_OPERATOR` | `order:read`, `order:update` |
| `ROLE_ORDER_ADMIN` | `order:read`, `order:update`, `order:cancel` |
| `ROLE_FINANCE` | `payment:read`, `payment:refund` |

Method security can check roles, but action-oriented policies are usually easier to review when using explicit permissions. Role-to-permission mapping should be managed in the identity/policy layer rather than scattering mapping logic across annotations.

## 5. SpEL: Accessing Principal, Parameters, and Beans

Pre/post annotations use Spring Expression Language (SpEL). Commonly used variables include:

| Variable/Function | Meaning |
|---|---|
| `authentication` | Current `Authentication` |
| `principal` | Principal of `Authentication` |
| `returnObject` | Value returned by the method, used in post authorization/filtering |
| `filterObject` | Element currently being filtered |
| `#parameterName` | Method parameter by name |
| `@beanName` | Spring bean invoked from the expression |

Examples:

```java
@PreAuthorize("isAuthenticated() and !isAnonymous()")
public Profile getCurrentProfile() { ... }

@PreAuthorize("hasAuthority('invoice:read') and #invoiceId != null")
public Invoice getInvoice(UUID invoiceId) { ... }
```

### 5.1. Parameter Name Discovery

Expressions like `#invoiceId` only work when Spring can discover parameter names. Configuring the Java compiler with `-parameters` is a common approach:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

For Gradle:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
```

If explicit naming is needed or the build strips parameter metadata, use a parameter annotation such as `@P`:

```java
import org.springframework.security.core.parameters.P;

@PreAuthorize("hasAuthority('invoice:read') and #id != null")
public Invoice getInvoice(@P("id") UUID invoiceId) {
    ...
}
```

Verify how parameter name discovery works in your Spring Security version. Do not let critical policies depend on parameter names that are unverified in the build.

### 5.2. Never Construct SpEL from User Input

Authorization expressions must be static, reviewed code. Never build SpEL by concatenating query parameters, headers, or request bodies. Doing so can lead to expression injection or uncontrollable authorization logic.

## 6. Object- and Tenant-Based Authorization

Checking generic roles is insufficient to protect individual objects. A user with `invoice:read` may still only be allowed to read invoices belonging to their own tenant or shared with them.

A direct approach:

```java
@Service
public class InvoiceService {

    private final InvoiceRepository invoices;

    @PreAuthorize("@invoicePolicy.canRead(authentication, #invoiceId)")
    public Invoice getInvoice(UUID invoiceId) {
        return invoices.findById(invoiceId)
            .orElseThrow(() -> new InvoiceNotFoundException(invoiceId));
    }
}
```

Policy bean:

```java
@Component("invoicePolicy")
public class InvoicePolicy {

    private final InvoiceRepository invoices;

    public boolean canRead(Authentication authentication, UUID invoiceId) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }

        Object principal = authentication.getPrincipal();
        if (!(principal instanceof AppPrincipal appPrincipal)) {
            return false;
        }

        return invoices.existsReadableBy(
            invoiceId,
            appPrincipal.userId(),
            appPrincipal.tenantId()
        );
    }
}
```

This is an illustrative example. In real applications, safely handle principal types, anonymous authentication, tenant membership, and non-existent objects. Repository queries should constrain tenant/owner directly in the query to avoid loading out-of-scope objects before checking permissions.

### 6.1. Avoid Unnecessary Check-Then-Query Patterns

A policy bean may query the repository to check access, and then the method queries the object again. This is simple, but it can issue two queries and introduce a race condition between checking and using the data.

For critical operations, consider:

- Using queries filtered by owner/tenant to fetch objects strictly within scope.
- Using service/domain authorization to check state and relationships.
- Keeping permission checks and sensitive operations within an appropriate transaction.
- Never relying solely on a client-supplied object ID.

Query-scoped example:

```java
public interface InvoiceRepository extends JpaRepository<Invoice, UUID> {
    Optional<Invoice> findByIdAndTenantId(UUID id, UUID tenantId);
}
```

Service:

```java
@PreAuthorize("hasAuthority('invoice:read')")
public Invoice getInvoice(UUID invoiceId) {
    AppPrincipal principal = currentPrincipal.require();
    return invoices.findByIdAndTenantId(invoiceId, principal.tenantId())
        .orElseThrow(InvoiceNotFoundException::new);
}
```

This query-scoped approach still needs to account for owner/share permissions if the domain supports multiple access relationships.

### 6.2. Function-Level Authorization

Operations with different risk profiles require distinct permissions:

```java
@Service
public class InvoiceCommandService {

    @PreAuthorize("hasAuthority('invoice:approve')")
    public void approve(UUID invoiceId) { ... }

    @PreAuthorize("hasAuthority('invoice:cancel')")
    public void cancel(UUID invoiceId) { ... }

    @PreAuthorize("hasAuthority('invoice:export')")
    public byte[] export(UUID invoiceId) { ... }
}
```

Do not use a blanket `USER` or `ADMIN` role for every action when business requirements call for separation of privileges. Even when a method enforces a permission, still verify the object and business state before performing side effects.

### 6.3. Field/Property-Level Authorization

Permission to read an object does not imply permission to read every field. Method security can invoke a policy bean to choose a representation or return a dedicated DTO:

```java
@PreAuthorize("hasAuthority('customer:read')")
public CustomerView getCustomer(UUID customerId) {
    ...
}
```

In the service/mapper, include only permitted fields in the response. Never serialize full entities and hope the frontend hides sensitive fields.

## 7. @PostAuthorize: Checking the Return Value

`@PostAuthorize` runs after the method returns. It is useful when policy needs to inspect properties of the returned object:

```java
@PostAuthorize("returnObject.ownerId == authentication.principal.userId")
public Document getDocument(UUID documentId) {
    return documents.findById(documentId)
        .orElseThrow(DocumentNotFoundException::new);
}
```

The expression above is only an example; property and principal names must match your real model.

### 7.1. Limitations of Post Authorization

The method body has already executed before `@PostAuthorize` is evaluated. If the method causes side effects and is then denied, the side effects may already have occurred.

Do not use `@PostAuthorize` as the primary guard for:

- Money transfers.
- Refunds.
- Data deletion.
- Permission changes.
- Sending emails or webhooks.
- Business state updates.

For state-changing operations, check permissions beforehand using `@PreAuthorize` or domain policies inside a transaction prior to any side effect. `@PostAuthorize` is better suited to read queries where only the fetched result reveals the owner/relationship.

### 7.2. Do Not Leak Objects via Exceptions

If post authorization denies access, the response must not reveal contents of the fetched object. Standardize 403/404 handling according to your disclosure policy and avoid logging sensitive payloads inside exceptions.

## 8. @PreFilter and @PostFilter

Filter annotations can filter input or output collections using SpEL expressions.

### 8.1. @PostFilter

```java
@PostFilter("filterObject.ownerId == authentication.principal.userId")
public List<Document> findDocuments() {
    return documents.findAll();
}
```

Spring removes elements that fail the condition before the caller receives the collection.

### 8.2. @PreFilter

```java
@PreFilter("filterObject.ownerId == authentication.principal.userId")
public void updateDocuments(List<DocumentUpdate> updates) {
    ...
}
```

If a method has multiple collection parameters, use the `filterTarget` attribute to specify which parameter to filter:

```java
@PreFilter(
    value = "filterObject.ownerId == authentication.principal.userId",
    filterTarget = "updates"
)
public void updateDocuments(
        List<DocumentUpdate> updates,
        UpdateOptions options
) {
    ...
}
```

### 8.3. Be Careful with In-Memory Filtering

`@PostFilter` may load an entire collection before filtering it, consuming memory and time. It does not replace database query scoping. For large lists, pagination, or sensitive data, prefer database queries filtered by owner/tenant/relationship.

`@PreFilter` also does not guarantee every element is valid with respect to business state. If items are silently dropped, the caller may mistakenly believe the whole batch was processed. For critical batch commands, it is usually better to validate each item and either reject the whole batch or return per-item results under a clear contract.

## 9. @Secured and @RolesAllowed

Beyond pre/post annotations, Spring supports two simpler annotation styles.

```java
@Secured({"ROLE_ADMIN", "ROLE_SUPPORT"})
public void reopenCase(UUID caseId) { ... }
```

With JSR-250:

```java
@RolesAllowed({"ADMIN", "SUPPORT"})
public void reopenCase(UUID caseId) { ... }
```

To enable them:

```java
@EnableMethodSecurity(
    securedEnabled = true,
    jsr250Enabled = true
)
```

Differences:

- `@Secured` uses authority/role names per application convention, usually with `ROLE_`.
- `@RolesAllowed` follows JSR-250 and typically declares roles without a prefix; Spring maps them per the role prefix configuration.
- These two annotations suit simple role checks and are less expressive than SpEL when object/tenant policies are required.

Do not use simple role annotations to replace complex domain authorization.

## 10. What Is AuthorizationManager?

`AuthorizationManager` is Spring Security's abstraction for making authorization decisions. Instead of coupling logic to a single annotation, the manager receives an authentication and a protected target object and returns an allow/deny decision.

Spring Security uses authorization managers in several places:

- HTTP request authorization.
- Method authorization before method invocation.
- Method authorization after method return.
- Custom integrations needing unified policy evaluation.

In the HTTP DSL, for example:

```java
http.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/api/admin/**").hasAuthority("admin:access")
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll()
);
```

These DSL matchers are built on Spring Security's authorization manager system. In method security, `@PreAuthorize` and its corresponding interceptors likewise use the manager model to decide before/after invocation.

### 10.1. What Context Does AuthorizationManager Receive?

Depending on the manager type, the target object under evaluation can be:

- `RequestAuthorizationContext` for HTTP requests.
- `MethodInvocation` for Java method calls.
- Custom context for specific resources or operations.

This lets the manager inspect the method/arguments or request metadata to enforce policy. However, do not turn a manager into a dumping ground for full business logic or uncontrolled database queries.

### 10.2. Distinguishing AuthorizationManager from PermissionEvaluator

`PermissionEvaluator` is typically invoked via `hasPermission(...)` expressions to check permissions on an object or target ID. `AuthorizationManager` is a broader abstraction used directly by interceptors and request authorization. Both can coexist, but establish one clear enforcement point so the same policy is not duplicated across places with diverging outcomes.

## 11. Policy Beans in SpEL vs. Custom AuthorizationManager

The two approaches can complement each other:

| Approach | Best Suited For | Example |
|---|---|---|
| `@PreAuthorize` with authority | Simple, readable rules | `hasAuthority('order:cancel')` |
| `@PreAuthorize` calling a bean | Domain policy needing repositories or relationships | `@orderPolicy.canCancel(authentication, #id)` |
| Custom `AuthorizationManager` | Reusable manager component across interceptors/HTTP/method policies | Policy manager receiving invocation/context |
| Domain service method | Decisions tightly coupled to business state/transactions | `order.cancelBy(principal)` |

Do not choose a custom manager merely because it sounds like a general abstraction. If a `@PreAuthorize` expression calling a policy bean is already clear, it can be simpler and easier to review.

### 11.1. Reusable Policy Beans

```java
@Component("orderPolicy")
public class OrderPolicy {

    private final OrderRepository orders;

    public boolean canRead(Authentication authentication, UUID orderId) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }

        Object principal = authentication.getPrincipal();
        if (!(principal instanceof AppPrincipal appPrincipal)) {
            return false;
        }

        return orders.existsVisibleTo(
            orderId,
            appPrincipal.userId(),
            appPrincipal.tenantId()
        );
    }
}
```

Usage:

```java
@PreAuthorize("hasAuthority('order:read') and @orderPolicy.canRead(authentication, #orderId)")
public OrderView getOrder(UUID orderId) {
    ...
}
```

Policy methods should return clear booleans/decisions and handle principal types and data errors carefully. Avoid letting repository exceptions accidentally evaluate as allow. Default to deny whenever permissions cannot be determined.

### 11.2. Custom AuthorizationManager for MethodInvocation

In Spring Security versions using the legacy `check`/`AuthorizationDecision` API (used in 6.x releases before shifting to `authorize`), a method-invocation manager looks like this:

```java
public final class OrderMethodAuthorizationManager
        implements AuthorizationManager<MethodInvocation> {

    private final OrderPolicy orderPolicy;

    public OrderMethodAuthorizationManager(OrderPolicy orderPolicy) {
        this.orderPolicy = orderPolicy;
    }

    @Override
    public AuthorizationDecision check(
            Supplier<Authentication> authentication,
            MethodInvocation invocation
    ) {
        Authentication current = authentication.get();
        Object[] args = invocation.getArguments();

        if (args.length == 0 || !(args[0] instanceof UUID orderId)) {
            return new AuthorizationDecision(false);
        }

        boolean granted = orderPolicy.canRead(current, orderId);
        return new AuthorizationDecision(granted);
    }
}
```

This example uses the legacy `check` method signature; newer Spring Security versions may use `authorize` and `AuthorizationResult` instead. Always verify the exact API for the version managed by Spring Boot before copying code into a project.

In production, never assume the first parameter is always a UUID. Bind the manager to specific pointcuts/methods or use dedicated metadata/annotations to identify arguments and actions. If a manager applies broadly to multiple methods, handle overloads, bridge methods, and method signatures.

### 11.3. Attaching a Manager to a Method Interceptor

Spring provides `AuthorizationManagerBeforeMethodInterceptor` and `AuthorizationManagerAfterMethodInterceptor` to apply managers to method invocations. Pointcuts can restrict which methods are protected.

Conceptual Spring Security 6.x example:

```java
@Bean
static Advisor orderAuthorizationAdvisor(
        OrderMethodAuthorizationManager manager
) {
    AspectJExpressionPointcut pointcut = new AspectJExpressionPointcut();
    pointcut.setExpression(
        "execution(* com.example.orders.OrderQueryService.getOrder(..))"
    );

    return new AuthorizationManagerBeforeMethodInterceptor(
        pointcut,
        manager
    );
}
```

Verify exact pointcut and constructor signatures against your Spring Security version. Avoid protecting the same method simultaneously with conflicting managers without understanding advisor ordering.

### 11.4. Do Not Turn AuthorizationManager into Full Business Logic

A manager should stay focused on authorization decisions. Operations like updating order state, calculating fees, reserving inventory, or recording business audits belong in domain/application services. If a manager performs side effects, permission checks become hard to repeat, hard to test, and surprising when interceptors run.

## 12. PermissionEvaluator and hasPermission

If the application already uses Spring's `hasPermission` expression, you can implement `PermissionEvaluator` to check permissions on objects or target IDs.

Example expression:

```java
@PreAuthorize("hasPermission(#documentId, 'Document', 'READ')")
public Document getDocument(UUID documentId) {
    ...
}
```

`PermissionEvaluator` has two common forms:

- Checking an already-loaded object.
- Checking a target ID and target type before loading the object.

This is a useful abstraction when an application follows a uniform permission evaluator model. Verify how the evaluator handles target types, non-existent IDs, tenants, and repository failures. Never treat the mere existence of a target ID as proof that the caller has permission.

If policies depend heavily on business state or multi-tier relationships, a domain policy service can be easier to follow than an overly long `hasPermission` expression.

## 13. Proxies, Self-Invocation, and Execution Boundaries

Spring method security relies on method interception/AOP proxies. Annotations take effect only when calls pass through the configured proxy.

### 13.1. Self-Invocation Can Bypass Security

Example:

```java
@Service
public class AccountService {

    public void importAccounts(List<AccountInput> inputs) {
        for (AccountInput input : inputs) {
            this.createAccount(input); // internal call, bypasses proxy
        }
    }

    @PreAuthorize("hasAuthority('account:create')")
    public void createAccount(AccountInput input) {
        ...
    }
}
```

When `importAccounts` calls `this.createAccount`, the call does not pass through the Spring proxy; method security on `createAccount` may not be enforced.

Ways to address this:

- Extract the protected method into another Spring bean and invoke that bean.
- Place authorization at the public entry point every caller passes through, while checking each item per policy.
- Structure services/domains cleanly so they do not depend on self-invocation.

Do not work around this by routinely pulling proxies or calling `AopContext` when cleaner bean boundaries can be designed.

### 13.2. Objects Must Be Managed by Spring

An object instantiated with `new AccountService()` has no method-security proxy. Unit tests instantiating objects directly will not verify real method security either.

Test through the Spring application context and invoke the proxied bean. With JDK dynamic proxies, only methods exposed via interfaces go through that proxy. CGLIB proxies have limitations with `final` methods/`final` classes; private methods are not suitable targets for proxy-based method security.

Prefer protecting public service methods across stable bean boundaries.

### 13.3. Method Overloads and Annotation Inheritance

When using interfaces, implementations, class inheritance, or method overloading, test the actual methods targeted by proxies/interceptors. Do not assume annotations on a method or interface are detected identically across all proxy modes.

Never place critical policies on private helpers expecting external callers to be blocked. Place policies at the method boundary every flow genuinely traverses.

## 14. Combining HTTP Security and Method Security

A strong setup typically includes both:

```java
@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {
    // HTTP SecurityFilterChain configured separately.
}
```

HTTP layer:

- Verifies JWT/session/API credentials.
- Blocks public or internal routes per policy.
- Applies CORS/CSRF, rate limiting, and security headers at the appropriate layer.
- Enforces coarse request-level authorization.

Method layer:

- Checks business permissions.
- Verifies object/tenant relationships.
- Protects methods invoked by controllers, listeners, or jobs.
- Enforces conditions before side effects.

Do not use method security to replace network segmentation or authentication. Do not use HTTP route rules as the sole layer for object authorization.

### 14.1. Default Deny at Both Layers

At the HTTP layer, end with `denyAll()` for undeclared routes. At the method layer, sensitive methods must declare explicit policies or be callable only from a controlled application service. Avoid leaving a public service able to execute sensitive actions without annotations/policies on the assumption that "the controller already checked."

Use architecture tests or code review rules to detect sensitive methods missing policies.

## 15. Async Methods and SecurityContext

Spring Security typically stores `SecurityContext` in `SecurityContextHolder` using a `ThreadLocal`. When execution switches to another thread, the context does not automatically propagate safely across every executor.

Risk example:

```java
@Async
public void generateReport(UUID reportId) {
    // Do not assume Authentication from the calling thread is available here.
}
```

If an async method needs the caller's principal, design explicit identity/context propagation:

- Use an executor wrapped with `DelegatingSecurityContextExecutor` or an equivalent wrapper.
- For long-running tasks, consider passing a verified actor ID and authorization context in the job payload.
- When the worker runs, verify job issuer, tenant, action, and current permissions against policy.
- Do not serialize the entire `SecurityContext` or access token into a queue unnecessarily.

A job executing minutes later may need to re-verify permissions because the user's access may have been revoked or resource state may have changed. Never assume permissions valid at enqueue time remain valid at execution time.

### 15.1. Scheduled Jobs and System Principals

Scheduled jobs have no interactive user. Use a service identity/system principal with least-privilege authorities rather than creating a fake admin user for convenience. Record the actor as a service/job and constrain actions and resources.

## 16. Reactive Method Security

WebFlux/Reactor applications hold the security context in Reactor Context rather than assuming standard `ThreadLocal`. Enable reactive method security with:

```java
@Configuration
@EnableReactiveMethodSecurity
public class ReactiveMethodSecurityConfiguration {
}
```

Example:

```java
@Service
public class ReactiveDocumentService {

    @PreAuthorize("hasAuthority('document:read')")
    public Mono<Document> getDocument(UUID id) {
        return repository.findById(id);
    }
}
```

In reactive flows, never block to read `Authentication` from `SecurityContextHolder`. Use reactive security context integration such as `ReactiveSecurityContextHolder` or framework-supported mechanisms. Ensure authorization expressions wrap the right publisher and avoid manual subscriptions that lose context.

Never mix blocking repositories or `ThreadLocal` security contexts into a reactive pipeline without engineered context propagation.

## 17. Exceptions and Responses on Denial

Method security typically throws `AccessDeniedException` or a related exception when a policy denies access. In HTTP requests passing through the Spring Security filter chain, exception translation turns this into a `403` as configured.

Distinctions:

- 401: unauthenticated or invalid credentials per the authentication entry point.
- 403: authenticated but unauthorized per policy.
- 404: may be used to hide object existence per disclosure policy; must remain consistent and avoid side channels.

If a method is called from tests, scheduled jobs, or listeners outside the HTTP filter chain, the exception may propagate directly to the caller. Handle it according to each entry point's contract.

Do not return internal policy details, role mappings, other tenant IDs, or sensitive reasons in error bodies. Log an internal reason code alongside the request/correlation ID.

## 18. Testing Method Security

Do not test only that a valid user can call a method. Test denials, cross-tenant objects, self-invocation, and non-controller call paths.

### 18.1. Spring Security Test

Add the test dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Example using `@WithMockUser`:

```java
@SpringBootTest
class ReportServiceSecurityTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(authorities = "report:read")
    void readerCanReadReport() {
        assertThatCode(() -> reportService.getReport(UUID.randomUUID()))
            .doesNotThrowAnyException();
    }

    @Test
    @WithMockUser(authorities = "report:write")
    void writerWithoutReadPermissionIsDenied() {
        assertThatThrownBy(() -> reportService.getReport(UUID.randomUUID()))
            .isInstanceOf(AccessDeniedException.class);
    }
}
```

This example assumes repository/test data is configured accordingly. `@WithMockUser` creates a mock `Authentication` for tests; it does not verify your JWT converter or custom application principal.

### 18.2. Custom Principals

If policies require a tenant ID or user ID from a custom principal, use `@WithUserDetails`, `@WithSecurityContext`, or build a test `Authentication` of the exact type. Never cast a mock principal blindly to `AppPrincipal` and ignore errors in tests.

### 18.3. Testing Through Proxies

Inject the service bean from the Spring context to exercise the method interceptor. Calling `new Service()` invokes a plain Java method without testing method security.

### 18.4. Test Matrix

| Principal | Permission | Object | Result |
|---|---|---|---|
| Anonymous | None | Any | Rejected by authentication/authorization |
| User A | `order:read` | Tenant A order | Allowed if relationship is valid |
| User A | `order:read` | Tenant B order | Denied or hidden per policy |
| User A | `order:cancel` | Unshipped order belonging to A | Allowed if business rules permit |
| User A | `order:cancel` | Shipped order | Rejected by business rules |
| User A | Only `order:read` | Calls cancel | Denied before side effects |
| Support | `case:read` | Out-of-scope case | Denied per assignment/relationship |
| Service principal | `report:generate` | Permitted report | Allowed per service policy |
| Async caller | Permissions revoked | Job executes later | Re-checked per execution policy |

### 18.5. Testing Proxy Pitfalls

- Invoke methods through the Spring bean proxy and verify denials.
- Invoke public wrapper methods that perform self-invocation and verify policies are not bypassed.
- Test interface/JDK proxies if used by the application.
- Test overloaded and inherited methods.
- Verify async executors propagate context as designed.
- Verify reactive context across publishers.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking roles only in controllers | Listeners/jobs/other services can bypass | Protect service methods |
| Using `hasRole` with unprefixed permissions | Policy fails to match as expected | Use `hasAuthority` or explicit role mapping |
| Forgetting `@EnableMethodSecurity` | Annotations are ignored | Enable configuration and test via context |
| Self-invocation | Bypasses proxy/interceptor | Extract bean or adjust entry point |
| Instantiating objects with `new` | No method-security proxy | Use Spring-managed beans |
| Using `@PostAuthorize` for side effects | Side effects run before denial | Check beforehand via pre/domain policy |
| Using `@PostFilter` on large datasets | Loads everything before filtering | Query scoped by tenant/owner in DB |
| Trusting client-supplied ID parameters | BOLA/IDOR | Verify object relationships and tenant |
| Overly long SpEL expressions | Hard to review, test, and duplicates policy | Call a policy bean or custom manager |
| Custom manager fails open on error | Authorization bypass | Deny whenever permissions cannot be verified |
| Not propagating security context to async | Worker runs with missing or wrong principal | Context-aware executor or explicit actor context |
| Using ThreadLocal in WebFlux | Context loss or concurrency bugs | Reactive security context |
| Calling `new Service()` in tests | Fails to test interceptors | Inject bean from Spring context |
| Testing only admin users | Misses tenant/object/permission mismatches | Test full allow and deny matrix |

## 20. Policy Design Process for a Service Method

When adding a new business method:

1. Identify which actors may invoke the method: user, service principal, job, or system.
2. Identify the specific action: read, update, approve, cancel, export, refund.
3. Identify the resource/object and tenant relationships.
4. Determine the required permissions/authorities.
5. Choose the enforcement point: `@PreAuthorize`, policy bean, `AuthorizationManager`, or domain service.
6. Ensure every call path goes through a Spring-managed proxy or protected domain entry point.
7. Place authorization before side effects; use proper transactions and query scoping.
8. Write tests for allowed, denied, wrong tenant, missing permission, and proxy behavior.
9. Record audit decisions without logging sensitive data.
10. Review policies whenever method signatures, callers, or resource relationships change.

Policy design examples:

| Method | Permission | Object Condition | Business Condition |
|---|---|---|---|
| `getOrder(id)` | `order:read` | Tenant/owner/share access | Order exists and is not hidden |
| `updateOrder(id, input)` | `order:update` | Tenant/owner access | Order is still in an editable state |
| `cancelOrder(id)` | `order:cancel` | Caller manages the order | Not shipped/completed |
| `refundPayment(id)` | `payment:refund` | Finance role and payment scope | Payment captured, not yet refunded |
| `exportOrders(filter)` | `order:export` | Filter restricted to tenant | Limit record count and exported fields |

## 21. Monitoring and Auditing

Method security makes decisions at the business layer, so logs/audits must provide sufficient context for investigation:

- Verified principal/user/service identity.
- Method/action or policy ID.
- Resource type and minimized identifier per privacy policy.
- Tenant context.
- Allow/deny decision and reason code.
- Request ID/trace ID or job/message ID.
- Timestamp and policy/deployment version.

Do not log access tokens, session cookies, secrets, or entire objects solely to debug authorization. For sensitive object IDs, use internal references or pseudonymized identifiers per retention policy.

Monitor:

- 401/403 rates by route, method, and principal class.
- Spikes in authorization denials after deploys or policy changes.
- Sensitive methods invoked by unexpected caller types.
- Cross-tenant access attempts.
- SpEL/parameter discovery failures.
- Async tasks missing actor context or running with invalid principals.
- Custom `AuthorizationManager` exceptions/timeouts.

Do not automatically assume every denial is an attack; it may be a buggy client or recently revoked permissions. Correlate frequency, resource patterns, and caller identity to classify incidents.

## 22. Pre-Release Checklist

- [ ] `@EnableMethodSecurity` is enabled in the proper configuration.
- [ ] HTTP authorization and method authorization have clear responsibilities.
- [ ] Sensitive methods are protected at the service/domain boundary.
- [ ] `hasAuthority`/permissions follow consistent conventions; role prefixes are well understood.
- [ ] Parameter names work in builds or `@P` is used explicitly.
- [ ] SpEL is never constructed from user input.
- [ ] Object/tenant/relationship checks are enforced, not just generic role checks.
- [ ] Queries scope objects by tenant/owner where appropriate.
- [ ] `@PostAuthorize` is not used as the primary guard before side effects.
- [ ] `@PreFilter`/`@PostFilter` do not replace query scoping for large collections.
- [ ] Custom `AuthorizationManager` defaults to deny on missing context or policy errors.
- [ ] Self-invocation, proxy mode, final/private methods, and Spring-managed beans are accounted for.
- [ ] Async/reactive security contexts are propagated via the right mechanisms.
- [ ] Allow/deny tests run through the Spring context proxy with real application principals.
- [ ] Tests cover wrong tenant, missing authority, business state, and side effects.
- [ ] Exception responses do not leak objects or internal policies.
- [ ] Audits/monitoring capture decisions and correlation IDs without logging credentials.

## 23. Principles to Remember

Method security places authorization close to service methods to protect business operations across diverse call paths. `@EnableMethodSecurity` activates interceptors; `@PreAuthorize` checks before execution, `@PostAuthorize` inspects return values after execution, and filter annotations filter collections. Use `hasAuthority` for specific permissions and understand `hasRole` prefixing.

`AuthorizationManager` is the abstraction that produces allow/deny decisions for requests or method invocations. For simple policies, annotations are readable; for object/tenant policies, delegate to policy beans; for complex reusable/interceptor needs, custom managers may fit. Regardless of approach, default to deny whenever permissions cannot be confirmed.

Method security is proxy-based, so self-invocation or manually constructed objects can bypass interceptors. Async and reactive code use separate security context mechanisms; never assume `ThreadLocal` propagates across threads or publishers. Tests must invoke beans from the Spring context and include denial cases.

A practical verification is calling the same service method from both a REST controller and a message listener using an authorized principal and a cross-tenant principal. Both call paths must produce the exact same policy outcome. If only the REST route is blocked while the listener executes, authorization is placed at the wrong boundary.

## References

- Spring Security Reference — Method Security.
- Spring Security Reference — Authorization Architecture and AuthorizationManager.
- Spring Security API — `@EnableMethodSecurity`, `AuthorizationManager`, `AuthorizationManagerBeforeMethodInterceptor`.
- Spring Security Reference — Testing Method Security.
- Spring Security Reference — Reactive Method Security and SecurityContext.
- OWASP Authorization Cheat Sheet — deny by default, least privilege, and per-request/resource authorization.
- OWASP API Security Top 10 — Broken Object Level Authorization and Broken Function Level Authorization.
