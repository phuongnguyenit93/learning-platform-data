# Do Not Assume Every Servlet Annotation Applies Identically in Reactive

> **Chapter:** Reactive Methods  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Goal:** Verify authentication, authorization, and HTTP protection in Spring Security via `spring-security-test`, clearly distinguishing Servlet and WebFlux method security. Learners use `@WithMockUser`, `SecurityContext`, `StepVerifier`, `WebTestClient`, and JWT/OAuth2/OIDC helpers appropriately, understanding why the same annotation can require different infrastructure, execution timing, and assertions on `Mono`/`Flux`.

## 1. Same Annotation Name Does Not Mean Same Execution Mechanism

When migrating from Spring MVC to Spring WebFlux, many teams keep `@PreAuthorize("hasRole('ADMIN')")` on a service and assume security has been ported successfully. The authorization expression may keep its meaning, yet **how identity is supplied, when checks run, return types, and how tests work** no longer match the synchronous Servlet model.

In Servlet, a request typically traverses `SecurityFilterChain`, and handler code reads authentication from `SecurityContextHolder`. In Reactive, a request traverses `SecurityWebFilterChain`, while methods returning `Mono`/`Flux` must read identity from the **Reactor Context** via `ReactiveSecurityContextHolder`. Constructing a publisher and subscribing to a publisher are two separate phases; authorization errors can appear as `onError` signals upon subscription.

Example of a Reactive service:

```java
@PreAuthorize("hasAuthority('SCOPE_invoices:read')")
public Mono<Invoice> readInvoice(String id) {
    return repository.findById(id);
}
```

A test that merely calls `Mono<Invoice> result = service.readInvoice("inv-7");` without subscribing **is not enough** to prove whether the publisher emits permitted data or denies access. You must use `StepVerifier`, `WebTestClient`, or an appropriate subscriber to observe execution signals.

### 1.1. Two Different Security Flows

```mermaid
flowchart TD
    A["Servlet / Spring MVC"] --> B["SecurityFilterChain"]
    B --> C["SecurityContextHolder<br/>typically thread-bound"]
    C --> D["@EnableMethodSecurity<br/>Method security"]
    D --> E["Return value or exception"]
    F["Reactive / Spring WebFlux"] --> G["SecurityWebFilterChain"]
    G --> H["Reactor Context<br/>ReactiveSecurityContextHolder"]
    H --> I["@EnableReactiveMethodSecurity<br/>Reactive method security"]
    I --> J["Mono/Flux<br/>onNext / onError / onComplete"]
```

Good tests clearly indicate which mechanism they exercise: **HTTP filters protecting requests**, **method security protecting bean methods**, or **authentication mechanisms building principals from credentials/tokens**. All three layers can combine, yet none substitutes for another.

## 2. Annotation Comparison and Key Differences

| Annotation / API | In Servlet | In Reactive | What Needs Verification |
| --- | --- | --- | --- |
| `@EnableMethodSecurity` | Enables method security on imperative infrastructure | Not a drop-in configuration substitute for Reactive method security | Use `@EnableReactiveMethodSecurity` for Reactive services |
| `@EnableReactiveMethodSecurity` | Not the primary config annotation for MVC services | Enables method security interceptors for Reactive | Bean is a Spring bean and return types are supported by the version |
| `@PreAuthorize` | Typically evaluated on method invocation, throwing on denial | Reads identity from Reactor Context; denials can flow through the publisher as `onError` | Subscribe to the publisher and assert the exact exception |
| `@PostAuthorize` | Checks after obtaining a return value | Can inspect the value emitted by the publisher per framework support | Never use to guard side effects that already ran |
| `@Secured` / `@RolesAllowed` | Can be enabled via configuration flags | Availability and enablement flags must be verified for the running reactive version | Never assume every annotation style is enabled by default |
| `@PreFilter` / `@PostFilter` | Supports specific collection parameter/return shapes | Do not assume automatic item-by-item filtering on `Flux` like a Java Collection | Check version support and write multi-element tests |
| `@AuthenticationPrincipal` | Injects principal into MVC controllers | Can inject principal into WebFlux handlers; resolution and types must match | Supply the right JWT/OIDC/custom principal in tests |
| `@WithMockUser` | Prepares authentication via Spring Security Test | Works with Spring TestContext and matching Reactor Context integration | Requires subscription/reactive test integration |
| `@WithUserDetails` | Relies on `UserDetailsService` to build test principal | Does not automatically infer calling `ReactiveUserDetailsService` | Use an appropriate fixture or custom `@WithSecurityContext` |
| `@WithAnonymousUser` | Creates anonymous test scenario | Creates anonymous scenario with proper Spring Security Test integration | Distinguish HTTP 401/redirect from service-level denial |

You do not need to discard familiar annotations when moving to Reactive. Expressions like `hasRole` and `hasAuthority` remain useful, but **the right configuration, the right context flow, and the right publisher types** determine actual outcomes.

### 2.1. An Important Exception: Methods Not Returning a Publisher

Reactive method security is designed to work with reactive streams, especially methods returning `Mono<T>` or `Flux<T>`. Never assume a method returning `String`, `void`, `CompletableFuture<T>`, or an arbitrary coroutine type receives identical security behavior to Servlet merely because it carries `@PreAuthorize`.

When real code uses other return types, verify Spring Security's contract for **your exact version**, and write tests for that specific method. For Java Reactor code, the least ambiguous approach is modeling protected operations as `Mono` or `Flux` and keeping all asynchronous processing inside the pipeline.

## 3. Reactor Context Is Not Servlet's ThreadLocal

In Spring MVC, code often reads:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
```

In a WebFlux service, relying on ThreadLocal at an arbitrary point can lead to missing identity, especially when pipelines switch schedulers or invoke self-managed async segments. The appropriate way to read it is:

```java
Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
}
```

Reactor Context is data attached to a **subscription**, propagated across compatible Reactor operators. Switching schedulers with `publishOn` or `subscribeOn` within the same pipeline does not inherently drop context; the real risk usually comes from breaking out of the pipeline to spawn independent tasks without explicitly propagating context.

Avoid the following inside protected services:

```java
public Mono<Void> recordAudit(String event) {
    auditClient.send(event).subscribe(); // Detaches the task from the calling pipeline.
    return Mono.empty();
}
```

Manual `subscribe()` creates a separate subscription. It makes error handling, task completion, and Reactor Context propagation hard to control. Replace with:

```java
public Mono<Void> recordAudit(String event) {
    return auditClient.send(event);
}
```

Then the controller or service calling `recordAudit(...)` must compose the publisher with `then(...)`, `flatMap(...)`, or an equivalent operator. Security behavior is then evaluated within the same framework-managed subscription flow.

### 3.1. Separating Identity Data from Business Logic

A suitable helper for WebFlux:

```java
public Mono<String> currentUserId() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
}
```

If a controller accepts `Principal` or `Authentication` as a framework-resolved argument, that is also valid. However, do not arbitrarily conflate `Authentication.getName()` with local user IDs, `Jwt.getSubject()`, or `OidcUser.getSubject()`: principal shapes depend on the real login mechanism.

`@WithMockUser(username = "lan")` creates a test identity named `lan`. It does not prove a real JWT, HTTP Basic, or OIDC login produces the same name/authorities. Identity mapping tests must be supplemented at the corresponding authentication layer.

## 4. Building a WebFlux Example with Method Protection

Suppose an invoice management application has two permissions:

- `SCOPE_invoices:read`: allowed to look up invoices, but only view invoices whose `owner` matches the current user.
- `ROLE_ACCOUNTANT`: allowed to perform the operation marking an invoice as reconciled.

We want to test both **pre-invocation permissions** and **post-read data checks**, while confirming no side effects occur on blocked paths.

### 4.1. Dependencies

Gradle example for Spring Boot 3.x / Spring Security 6.x, with versions managed consistently by Spring Boot:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("io.projectreactor:reactor-test")
}
```

In real applications, persistence might use R2DBC, Reactive MongoDB, or an HTTP client using `WebClient`. Here we define an interface to mock at the data layer while keeping the real service and security interceptors.

### 4.2. Data and Service

```java
public record Invoice(
        String id,
        String owner,
        String description) {}

public interface InvoiceGateway {
    Mono<Invoice> findById(String id);
    Mono<Void> reconcile(String id);
}
```

Service:

```java
@Service
public class InvoiceService {
    private final InvoiceGateway gateway;

    public InvoiceService(InvoiceGateway gateway) {
        this.gateway = gateway;
    }

    @PreAuthorize("hasAuthority('SCOPE_invoices:read')")
    @PostAuthorize("returnObject.owner() == authentication.name")
    public Mono<Invoice> readOwnedInvoice(String id) {
        return gateway.findById(id);
    }

    @PreAuthorize("hasRole('ACCOUNTANT')")
    public Mono<Void> reconcile(String id) {
        return gateway.reconcile(id);
    }
}
```

`@PreAuthorize` verifies the user holds the read authority before letting the service run. `@PostAuthorize` illustrates comparing the returned invoice's `owner` against the current username. Expression syntax and emitted-value inspection must be verified on your running Spring Security version, especially if changing `Mono<Invoice>` to `Flux<Invoice>` or `Mono<List<Invoice>>`.

**Do not use `@PostAuthorize` to protect write operations that already produced side effects.** When invoice-reading logic returns data to the method security layer, the repository may already have executed a query before denial. For data writes or sending messages, check permissions **before** side effects, such as with `@PreAuthorize` or controlled authorization checks inside the pipeline.

### 4.3. Both Security Layers Must Be Enabled Separately

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/health").permitAll()
                .pathMatchers("/api/invoices/**").authenticated()
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

`@EnableWebFluxSecurity` configures WebFlux Security infrastructure. `@EnableReactiveMethodSecurity` enables interception/authorization on Spring-managed reactive methods. If only a WebFilter enforces `authenticated()`, a logged-in user lacking `SCOPE_invoices:read` can pass the HTTP layer; **the service annotation** is what enforces the scope.

In this example, `httpBasic` lets anonymous `GET` tests receive `401` per the appropriate entry point. Default CSRF still applies to state-changing HTTP methods; we will supply CSRF tokens for POST tests that need to pass the filter.

Simple controller:

```java
@RestController
@RequestMapping("/api/invoices")
class InvoiceController {
    private final InvoiceService service;

    InvoiceController(InvoiceService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    Mono<Invoice> read(@PathVariable String id) {
        return service.readOwnedInvoice(id);
    }

    @PostMapping("/{id}/reconcile")
    Mono<ResponseEntity<Void>> reconcile(@PathVariable String id) {
        return service.reconcile(id)
            .thenReturn(ResponseEntity.noContent().build());
    }
}
```

When using `@EnableReactiveMethodSecurity`, invoke protected methods **through a Spring bean**, such as the controller injecting `InvoiceService`. An internal `this.reconcile(...)` call from another method in the same class can bypass the method interceptor under standard proxy mechanics; never assume self-invocation still enforces `@PreAuthorize`.

## 5. Directly Testing Reactive Method Security with StepVerifier

`StepVerifier` observes publisher signals: emitted values, error signals, and completion. This is the proper way to test `@PreAuthorize` and `@PostAuthorize` on `Mono`, rather than merely calling a method without subscribing.

### 5.1. Test Class Setup

```java
@SpringBootTest
class InvoiceMethodSecurityIT {
    @Autowired InvoiceService service;

    @MockitoBean InvoiceGateway gateway;
}
```

The example assumes Spring Boot scans `InvoiceService` and `ReactiveSecurityConfig`. `@MockitoBean` is available in Spring Framework 6.2+; older projects can use `@MockBean` accordingly. When using `@WithMockUser` on publishers, Spring Security Test and Spring TestContext with Reactor Context support (typically via `ReactorContextTestExecutionListener`) must be active.

### 5.2. Has Scope and Matching Owner → Allowed

```java
@Test
@WithMockUser(
    username = "lan",
    authorities = "SCOPE_invoices:read")
void ownerWithScopeCanReadInvoice() {
    Invoice invoice =
        new Invoice("inv-7", "lan", "Quarterly invoice");
    when(gateway.findById("inv-7"))
        .thenReturn(Mono.just(invoice));

    StepVerifier.create(service.readOwnedInvoice("inv-7"))
        .expectNext(invoice)
        .verifyComplete();

    verify(gateway).findById("inv-7");
}
```

This case proves both `@PreAuthorize` (scope) and `@PostAuthorize` (owner) allow the publisher to emit the invoice.

### 5.3. User Missing Scope → Denied Before Gateway

```java
@Test
@WithMockUser(username = "minh", roles = "VIEWER")
void readerWithoutRequiredScopeIsDenied() {
    StepVerifier.create(service.readOwnedInvoice("inv-7"))
        .expectError(AccessDeniedException.class)
        .verify();

    verifyNoInteractions(gateway);
}
```

`@WithMockUser(roles = "VIEWER")` generates authority `ROLE_VIEWER`, **not** `SCOPE_invoices:read`. This is an essential test proving the method interceptor blocks calls lacking permission. If the test receives `Invoice` instead of an error, verify that `@EnableReactiveMethodSecurity` is genuinely enabled and the service is injected through a Spring proxy.

### 5.4. Has Scope but Wrong Owner → Denied After Reading

```java
@Test
@WithMockUser(
    username = "minh",
    authorities = "SCOPE_invoices:read")
void scopeDoesNotOverrideOwnerRule() {
    when(gateway.findById("inv-7"))
        .thenReturn(Mono.just(
            new Invoice("inv-7", "lan", "Private invoice")));

    StepVerifier.create(service.readOwnedInvoice("inv-7"))
        .expectError(AccessDeniedException.class)
        .verify();

    verify(gateway).findById("inv-7");
}
```

Having the gateway invoked here aligns with checking **after** receiving data. If policy forbids even querying another person's record, move ownership into a principal-scoped query or use a check before I/O runs; never expect `@PostAuthorize` to stop a query that has already started.

### 5.5. Only the Right Role Can Perform Side Effects

```java
@Test
@WithMockUser(username = "lan", roles = "ACCOUNTANT")
void accountantCanReconcile() {
    when(gateway.reconcile("inv-7")).thenReturn(Mono.empty());

    StepVerifier.create(service.reconcile("inv-7"))
        .verifyComplete();

    verify(gateway).reconcile("inv-7");
}

@Test
@WithMockUser(username = "lan", roles = "VIEWER")
void viewerCannotReconcile() {
    StepVerifier.create(service.reconcile("inv-7"))
        .expectError(AccessDeniedException.class)
        .verify();

    verifyNoInteractions(gateway);
}
```

A suite containing both allowed and denied cases detects configurations that accidentally block all requests or skip interceptors altogether. When side effects are involved, assert that dependencies **were not called** on the denied branch, rather than checking only the exception type.

### 5.6. If @WithMockUser Fails to Propagate into Reactor Context

Before changing business logic, check whether the test uses Spring Extension/TestContext and Spring Security Test listeners. A quick diagnostic test:

```java
@Test
@WithMockUser(username = "lan")
void testIdentityIsVisibleDuringSubscription() {
    Mono<String> name =
        ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);

    StepVerifier.create(name)
        .expectNext("lan")
        .verifyComplete();
}
```

If customizing listeners with `@TestExecutionListeners`, do not accidentally replace the entire default list and drop SecurityContext/Reactor Context setup. Never create a publisher on one thread, detach subscription onto an independent async system, and expect the test context to tag along.

## 6. WebTestClient: Testing HTTP Security and Reactive Method Security Together

Direct service tests show the method interceptor works. However, they do not prove HTTP requests traverse `SecurityWebFilterChain` and translate `AccessDeniedException` into the proper HTTP status. Use `WebTestClient` to test from the HTTP boundary.

### 6.1. Binding to an Application Context with Spring Security

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class InvoiceHttpSecurityIT {
    @Autowired ApplicationContext applicationContext;

    @MockitoBean InvoiceGateway gateway;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(applicationContext)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient()
            .build();
    }
}
```

The following test methods live inside the class above. `springSecurity()` wires security web filters into WebTestClient when binding the context. When testing with `bindToController(controller)` without a chain, the controller may run normally even if production blocks the request.

### 6.2. Testing Anonymous, Right Scope, Missing Scope, and Wrong Owner

```java
@Test
void anonymousCannotRead() {
    client.get()
        .uri("/api/invoices/inv-7")
        .exchange()
        .expectStatus().isUnauthorized();

    verifyNoInteractions(gateway);
}

@Test
void readerWithCorrectScopeAndOwnerCanRead() {
    when(gateway.findById("inv-7"))
        .thenReturn(Mono.just(
            new Invoice("inv-7", "lan", "Quarterly invoice")));

    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("lan")
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_invoices:read")))
        .get()
        .uri("/api/invoices/inv-7")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.owner").isEqualTo("lan");
}

@Test
void readerWithoutScopeIsForbidden() {
    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("minh")
                .roles("VIEWER"))
        .get()
        .uri("/api/invoices/inv-7")
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(gateway);
}

@Test
void correctScopeButOtherOwnerIsForbidden() {
    when(gateway.findById("inv-7"))
        .thenReturn(Mono.just(
            new Invoice("inv-7", "lan", "Private invoice")));

    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("minh")
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_invoices:read")))
        .get()
        .uri("/api/invoices/inv-7")
        .exchange()
        .expectStatus().isForbidden();
}
```

With HTTP Basic and form login disabled in this example, anonymous access to an `authenticated()` path typically returns `401`. If the real app uses form login/OAuth2 Login or a custom entry point, it may redirect instead of `401`; assert according to your actual production security chain.

### 6.3. POST with CSRF and Role Are Two Separate Barriers

CSRF is checked at a WebFilter, whereas `@PreAuthorize("hasRole('ACCOUNTANT')")` is checked at a method interceptor. To prove a missing role is what rejects the call, you must supply a valid CSRF token first.

```java
@Test
void accountantWithoutCsrfIsForbidden() {
    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("lan")
                .roles("ACCOUNTANT"))
        .post()
        .uri("/api/invoices/inv-7/reconcile")
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(gateway);
}

@Test
void viewerWithCsrfIsForbiddenByMethodSecurity() {
    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("lan")
                .roles("VIEWER"))
        .mutateWith(SecurityMockServerConfigurers.csrf())
        .post()
        .uri("/api/invoices/inv-7/reconcile")
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(gateway);
}

@Test
void accountantWithCsrfCanReconcile() {
    when(gateway.reconcile("inv-7")).thenReturn(Mono.empty());

    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("lan")
                .roles("ACCOUNTANT"))
        .mutateWith(SecurityMockServerConfigurers.csrf())
        .post()
        .uri("/api/invoices/inv-7/reconcile")
        .exchange()
        .expectStatus().isNoContent();

    verify(gateway).reconcile("inv-7");
}
```

This test group separates HTTP protection errors from method security errors while confirming tasks do not run when blocked. `csrf()` is a test helper giving the request a valid CSRF token; it does not replace browser tests reading tokens from cookies/forms and resending across multiple real requests.

## 7. Avoiding Confusion Between MockMvc, WebTestClient, and Test Listeners

| Testing Approach | Infrastructure Type | Appropriate For | Limitations |
| --- | --- | --- | --- |
| `MockMvc` and `SecurityMockMvcRequestPostProcessors.user()` | Servlet MVC | `SecurityFilterChain`, MVC controllers, imperative method security | Does not test WebFlux `SecurityWebFilterChain` |
| `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` | WebFlux in-process | WebFilter chains, reactive handlers, method security in HTTP requests | Does not open real TCP HTTP connections |
| `WebTestClient.bindToServer()` | HTTP client over network | Requests to a live server, headers/cookies/tokens | JUnit `@WithMockUser` does not cross the network automatically |
| `StepVerifier` + Spring TestContext | Reactive service publishers | `@PreAuthorize`/`@PostAuthorize` and Reactor Context inside services | Does not verify HTTP statuses or WebFilters |
| `@WithMockUser` | Simulated test authentication | Roles/authorities and method logic once user exists | Does not test user stores, passwords, JWT decoders, or OAuth2 callbacks |
| `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()` | Principal-type-specific test identity | Principals/authorities from JWT, OAuth2/OIDC in controllers | Does not verify real tokens or login protocols |

A common migration mistake is leaving `@AutoConfigureMockMvc` in a WebFlux app's tests and assuming the filter chain is still tested. For WebFlux, use WebTestClient infrastructure and matching test config; never pick tools just because an annotation resembles Spring MVC.

### 7.1. @WithMockUser Is Not the Same as mockUser()

`@WithMockUser` is handled by Spring Security Test through Spring TestContext; in reactive tests, context integration with Reactor subscriptions is required. `SecurityMockServerConfigurers.mockUser()` directly configures a WebTestClient integrated with Spring Security. You can choose:

```java
@Test
@WithMockUser(username = "lan", roles = "ACCOUNTANT")
void viaAnnotation() {
    // StepVerifier or WebTestClient bound with the right context...
}

@Test
void viaMutator() {
    client.mutateWith(
        SecurityMockServerConfigurers.mockUser("lan")
            .roles("ACCOUNTANT"))
        .get().uri("/api/invoices/inv-7")
        .exchange();
}
```

The second snippet only illustrates attaching the principal; testing the endpoint properly requires authorities/fixtures and assertions like the cases in Section 6. Never assume `@WithMockUser` sends a principal to an external server process over TCP.

### 7.2. @WithUserDetails Requires Special Care

`@WithUserDetails` in Spring Security Test typically queries an imperative `UserDetailsService` bean to build the principal. WebFlux usually uses `ReactiveUserDetailsService`, which has a different contract. Therefore, do not put `@WithUserDetails("lan")` on a Reactive test and conclude it verifies reading users from a reactive store.

If only testing permissions, use `@WithMockUser` or `mockUser()` with explicit authorities. If you need a custom principal:

- Construct the matching `Authentication` and use `mockAuthentication(...)` with WebTestClient.
- Or create a custom `@WithSecurityContext` annotation integrated with Spring Security Test/Reactor Context.
- If the goal is testing **real authentication** from `ReactiveUserDetailsService`, keep the real service/authentication manager and send HTTP Basic or form credentials via WebTestClient.

Never use a mock principal to claim the system checked password encoders or user data stores.

## 8. Do @PreAuthorize and @PostAuthorize Offer the Same Level of Safety?

The two annotations differ in timing and consequences:

| Question | `@PreAuthorize` | `@PostAuthorize` |
| --- | --- | --- |
| Evaluated before or after business results? | Before allowing the protected operation | After obtaining the result to inspect |
| Prevents queries/side effects upfront? | Suitable for blocking when unauthorized | Does not guarantee stopping I/O that already started |
| Used for role/scope checks? | Suitable | Possible, though usually no need to wait for results |
| Used to check returned data's owner? | Requires knowing owner upfront | Suitable for return values supported by the framework |
| With multi-item `Flux`? | Can block the entire stream before processing | Must verify per-item/stream semantics for your version |

Place policies that can decide **before** touching data in `@PreAuthorize` or principal-scoped queries. `@PostAuthorize` fits decisions requiring the read result without mutating data.

For example, instead of:

```java
@PostAuthorize("returnObject.owner() == authentication.name")
public Mono<Void> deleteInvoice(String id) {
    return repository.deleteById(id);
}
```

...check permissions before deleting:

```java
@PreAuthorize("hasRole('ACCOUNTANT')")
public Mono<Void> deleteInvoice(String id) {
    return repository.deleteById(id);
}
```

If policy also requires ownership, enforce the owner condition before executing the delete, typically via a scoped query or a pre-write pipeline check. For write operations, `@PostAuthorize` on `Mono<Void>` does not even emit an object to inspect ownership against in the sample expression.

### 8.1. @PreFilter and @PostFilter on Reactive Data

In Servlet, filtering annotations can target iterable collections. In Reactive, data can be a `Flux<Invoice>` emitting items over time, potentially unbounded or subject to backpressure. **Never deduce** that `@PostFilter("filterObject.owner == authentication.name")` always filters every emission of every `Flux` identically to a `List<Invoice>`.

If the business requirement is "return only invoices owned by the current user", the clearest approach is scoping the query directly:

```java
public Flux<Invoice> findOwnedInvoices(String ownerId) {
    return invoiceRepository.findAllByOwner(ownerId);
}
```

If filtering must occur in the pipeline, you can use `filter(...)` or `filterWhen(...)` with a controlled policy, while ensuring sensitive data never leaks prior to filtering and testing authorities, owners, and context with multi-element streams. Ideally, test with both a user-owned invoice and another person's invoice, asserting only valid items reach the subscriber.

`@Secured` and `@RolesAllowed` also require checking version support and enablement flags in Reactive; never assume Servlet's `@EnableMethodSecurity(securedEnabled = true, jsr250Enabled = true)` translates identically to `@EnableReactiveMethodSecurity`.

## 9. Principals from JWT/OAuth2/OIDC Are Not the Same as @WithMockUser

When WebFlux actually acts as a Resource Server or OAuth2/OIDC client, runtime principals differ from `org.springframework.security.core.userdetails.User`:

| Mechanism | Typical Principal | Quick Test Approach | Extra Tests to Prove Authentication |
| --- | --- | --- | --- |
| HTTP Basic with user store | `UserDetails` | `mockUser()` or `@WithMockUser` for authorization | Send Basic header, keep real `ReactiveUserDetailsService` and password encoder |
| OAuth2 Login | `OAuth2User` | `mockOAuth2Login()` | Authorization-code callback + token/UserInfo stub |
| OIDC Login | `OidcUser` | `mockOidcLogin()` | Real ID Token validation, state/nonce, and mapping |
| Bearer JWT Resource Server | `Jwt` via `JwtAuthenticationToken` | `mockJwt()` | Real signed JWT, `ReactiveJwtDecoder`, and real/stubbed JWKS |

In the service:

```java
@PreAuthorize("hasAuthority('SCOPE_invoices:read')")
public Mono<Invoice> readOwnedInvoice(String id) {
    return gateway.findById(id);
}
```

`@WithMockUser(authorities = "SCOPE_invoices:read")` helps confirm this permission is enforced. However, the test does not execute `JwtGrantedAuthoritiesConverter` or scope-mapping logic from real tokens. If the application maps JWT scopes into `SCOPE_invoices:read`, test the converter separately with real claims or a request carrying a real token.

If a method security expression accesses principal-specific fields, such as `principal.claims['tenant_id']` on a JWT or a custom OIDC principal, `@WithMockUser` tests can fail due to mismatched principal types. Supply the matching principal via `mockJwt()`, `mockOidcLogin()`, or custom authentication; test both allowed and denied cases with valid and invalid claim values.

## 10. Slice Tests Can Drop Method Interceptors

`@WebFluxTest(InvoiceController.class)` loads only a slice of the application context. If the service is mocked via `@MockitoBean InvoiceService`, calls to the service return mock outputs and **skip `@PreAuthorize` on the real implementation**. Tests can turn green without proving the method is protected.

To test method security inside an HTTP request:

1. Load the real `InvoiceService` as a Spring bean and enable `@EnableReactiveMethodSecurity`.
2. Mock `InvoiceGateway` or external dependencies, never the annotated service itself.
3. Use WebTestClient bound to a context with the real `SecurityWebFilterChain`.
4. Write both allowed-scope/role cases and denied missing-scope/role cases.
5. Assert no side effects when blocked; for post-authorization, understand the read query may already have run.

Full `@SpringBootTest` mirrors runtime infrastructure more closely at a higher test cost. When using slices, explicitly import the reactive method security configuration and target service bean. Seeing HTTP `403` alone is not enough: an HTTP matcher or CSRF check might have blocked the request before the method ran.

### 10.1. Self-Invocation and Calls Outside Spring Beans

Method security typically relies on interceptors wrapping calls to Spring-managed beans. When one method in the same class invokes a protected method via `this.someSecuredMethod()`, the call can bypass the interceptor; creating the service with `new InvoiceService(...)` also skips annotation enforcement.

To verify protection, write tests calling the **Spring-injected bean**. If internal calls need protection, move the method to another bean or implement an explicit authorization check before the operation. Never try to "fix" failures by piling on more `@WithMockUser` annotations in tests.

## 11. Common Mistakes When Moving from Servlet to Reactive

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `@PreAuthorize` does not block despite annotation on service | Missing `@EnableReactiveMethodSecurity`, raw instance call, or self-invocation | Check configuration, Spring bean, and call path |
| Test only calls method, sees no exception | Publisher was never subscribed to | Use `StepVerifier` or HTTP tests awaiting response |
| `@WithMockUser` on JUnit test yet service sees no user | Missing Spring TestContext/Reactor Context integration | Check listeners, subscriptions, and test framework |
| Reactive code reads wrong or empty user | Reading ThreadLocal `SecurityContextHolder` instead of Reactor Context | Use `ReactiveSecurityContextHolder` or handler arguments |
| Why `403` even with scope? | `hasRole` expects `ROLE_...`, whereas scopes are usually `SCOPE_...` | Assert exact authorities and expressions |
| POST test missing role gets `403` yet annotation never ran | CSRF blocked the request before the method | Supply valid CSRF when testing roles |
| Test returns `200` despite missing method permission | Slice mocked the service itself, or missing reactive method security | Use real service and mock downstream repositories/clients |
| `@PostAuthorize` fails after query ran | Post-authorization inspects results after data retrieval | Do not use it to block side effects; move critical checks to pre-checks |
| `Flux` filtered unexpectedly | Reasoning from `@PostFilter` on `List` | Check version support/semantics; test individual emissions |
| `@WithUserDetails` test fails to run | Only `ReactiveUserDetailsService` exists while annotation expects imperative `UserDetailsService` | Build mock/custom security context or test real login |
| `MockMvc` test passes yet WebFlux is unprotected | Used Servlet infrastructure on a Reactive app | Use WebTestClient + `springSecurity()` and the right chain |
| JWT/OIDC test passes yet real tokens with invalid signatures slip through | Test used `mockJwt()` or `@WithMockUser` | Add tests with real signed tokens + decoder/callback |
| Scheduler switch loses identity in external task | Spawned subscription/executor outside pipeline | Propagate context explicitly or compose into the same publisher |

When debugging failures, you can enable DEBUG logging for `org.springframework.security` in test environments to inspect WebFilters, method authorization, and principal types. Avoid logging raw JWTs, session cookies, passwords, or sensitive data in CI logs.

## 12. Practice Exercise and Completion Criteria

Build a WebFlux application using `InvoiceService` from Section 4, protected by `@EnableReactiveMethodSecurity` and HTTP Basic/JWT per design. Complete the test suite step by step:

1. Write `StepVerifier` for a user with `SCOPE_invoices:read` and matching owner: receives invoice and completes.
2. For a user missing the scope: receives `AccessDeniedException` and verifies `InvoiceGateway` was not invoked.
3. For a user with the scope but wrong owner: test `@PostAuthorize` errors and explain why the query could still have executed.
4. For `reconcile`, verify `ROLE_ACCOUNTANT` is allowed while `ROLE_VIEWER` is denied before side effects.
5. Repeat key scenarios via `WebTestClient` and `SecurityWebFilterChain`: verify `200`, `401` or entry-point redirect, `403` from method security, and POST with/without CSRF.
6. Use `@WithMockUser` on `StepVerifier` and `mockUser()` on WebTestClient; explain where authentication data comes from.
7. Create a slice test intentionally mocking `InvoiceService` to observe annotations going untested; fix it by keeping the real service bean and mocking the gateway.
8. Add one `mockJwt()` case and one real Bearer JWT case to distinguish authorization testing from token verification via decoder.
9. Verify `@PreFilter`/`@PostFilter` or additional annotations before applying them to `Flux` using a multi-element test and your project's version documentation.

A solution passes when:

- It uses `@EnableReactiveMethodSecurity` properly and Spring-managed beans for publisher-returning methods.
- It understands `SecurityContext` inside Reactor subscriptions, without implicitly relying on Servlet ThreadLocal.
- It observes both errors and successes via `StepVerifier` or WebTestClient, never stopping at `Mono` creation.
- It separates HTTP filters, CSRF, method authorization, and real authentication; denied cases cause no unintended side effects.
- It recognizes the limits of `@WithMockUser`, `@WithUserDetails`, `@PreFilter`/`@PostFilter`, and JWT/OAuth2/OIDC principals when working with WebFlux.

**Key takeaway:** Keeping the `@PreAuthorize` name does not mean keeping all Servlet behavior. In WebFlux, you need **version-appropriate Reactive method security**, **per-subscription Reactor Context**, **real beans/interceptors**, and **tests that subscribe to publishers**. Only then do you have proof that Reactive methods are protected as policy demands.
