# Authorization Based on Return Data or Parameters When Supported

In a Spring WebFlux application, merely checking whether a user has the `USER` role is not enough to protect data. For instance, both Alice and Bob may be validly logged in, yet Alice may only read her own profile; a support account with the `DOC_ADMIN` permission can read both profiles. The allow/deny decision must evaluate **method parameters** (the requested profile owner) or **the data the method actually returns** (the record's owner fetched from the data store).

The **Reactive Methods** chapter of the **`SPRING_SECURITY_TESTING`** module teaches how to verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks. This lesson uses **`@EnableReactiveMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, `WebTestClient`, and `StepVerifier`** to test conditions tied to parameters or result objects. When `@PreFilter` or `@PostFilter` is needed, we only use them in configurations and data types supported by the running Spring Security version.

After this lesson, learners will be able to:

- Identify the difference between URL-based HTTP authorization and **authorization directly on a Spring service method**.
- Write `@PreAuthorize` SpEL expressions based on `#owner`, `authentication.name`, and authorities.
- Write `@PostAuthorize` based on `returnObject.owner` to avoid accidentally returning someone else's data.
- Create WebFlux tests using `WebTestClient`, `mockUser()`, and `mockJwt()`, checking `200/401/403` outcomes.
- Test service beans directly via `StepVerifier` and `ReactiveSecurityContextHolder.withAuthentication(...)`.
- Recognize the role and limits of `@PreFilter`/`@PostFilter`, Spring AOP proxies, Reactor Context, and authorization after data retrieval.

## 1. Three Moments to Make Authorization Decisions

When a `GET /api/documents/a-1` request arrives at the application, checks in the HTTP filter may only know that the user is logged in. Data-specific checks belong in the service:

```mermaid
flowchart TD
    A["WebTestClient: request"] --> B["SecurityWebFilterChain"]
    B --> C{"Authenticated?"}
    C -->|No| D["HTTP 401 or configured entry point"]
    C -->|Yes| E["Controller invokes Spring service proxy"]
    E --> F{"@PreAuthorize on parameters"}
    F -->|Denied| G["AccessDeniedException → HTTP 403"]
    F -->|Allowed| H["Service creates Mono/Flux"]
    H --> I["Emits result object"]
    I --> J{"@PostAuthorize on returnObject"}
    J -->|Denied| G
    J -->|Allowed| K["Handler returns content to client"]
```

| Mechanism | When Is the Decision Made? | Available Data | Effect |
| --- | --- | --- | --- |
| `authorizeExchange(...)` | At the WebFlux security filter layer | Path, method, Authentication, request context | Blocks routes when unauthenticated or lacking general permissions |
| `@PreAuthorize` | Before the AOP-protected service method call | Authentication, method arguments, bean policies | Prevents the method from running if parameter-based permissions fail |
| `@PostAuthorize` | After the method produces a result, before delivering it to the caller | Authentication, `returnObject` | Prevents returning a result the caller is not permitted to view |
| `@PreFilter` | Filters method input data, when supported | `filterObject` in supported collections/arguments | Only forwards elements satisfying the condition |
| `@PostFilter` | Filters output elements, when supported | `filterObject` of the collection/publisher | Drops elements not satisfying the condition |

`@PreAuthorize` fits when parameters suffice to decide permission: e.g., Bob must not call `findForOwner("alice")`. `@PostAuthorize` fits when permission can only be determined **after reading the record**: e.g., `findById("a-1")` must query the database first to learn the owner is Alice.

**Do not treat `@PostAuthorize` as a rollback mechanism.** The method may already have performed operations or called external systems before the post-call condition detects a failure. For **write** methods, verify permissions **before mutating state** or enforce checks within the appropriate transaction/query. For streaming data, also watch out for elements already emitted before an error occurs.

## 2. Enabling Reactive Method Security and Preserving Reactor Context

Examples use Java 17+, Spring Boot 3.x, and Spring Security 6.x, with the basic dependencies:

```text
implementation:
  spring-boot-starter-webflux
  spring-boot-starter-security

testImplementation:
  spring-boot-starter-test
  spring-security-test
  reactor-test  (if not already included via test dependencies)
```

This is a **WebFlux application**, not Servlet. Use `SecurityWebFilterChain` and `WebTestClient`; do not use Servlet's `MockMvc` or `@EnableMethodSecurity` as substitutes for `@EnableReactiveMethodSecurity`.

### Spring Security Reactive Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity(useAuthorizationManager = true)
class ReactiveDocumentSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchange -> exchange
                        .pathMatchers("/api/documents/**").authenticated()
                        .anyExchange().permitAll())
                .httpBasic(Customizer.withDefaults())
                .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
                .build();
    }
}
```

`@EnableReactiveMethodSecurity(useAuthorizationManager = true)` enables Reactive interceptors backed by `AuthorizationManager`. This API was introduced in Spring Security 5.8 and is present in the 6.x line. For other versions, check the matching API/annotation attributes before adding code to a project.

Here `authorizeExchange(...)` requires login for all `/api/documents/**` endpoints. It **does not automatically check per-document ownership**; those rules live in the service.

`httpBasic()` is enabled while form login is disabled so the unauthenticated branch produces an HTTP 401 response that is easy to verify in API tests. An OAuth2 Login or Bearer Resource Server application may use a different entry point; in that case 401/302 outcomes must match the actual configuration.

### Reactor Context Instead of ThreadLocal

Reactive method security reads `Authentication` from the **Reactor Context** via `ReactiveSecurityContextHolder`. Because a Publisher can execute across multiple threads/schedulers, reading Servlet's ThreadLocal `SecurityContextHolder.getContext()` can return empty or wrong results.

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> currentName() {
    return ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication())
            .map(Authentication::getName);
}
```

Do not call `block()` inside a `@PreAuthorize` expression to read Authentication or query a database: that can block the event loop and cause threading failures. For simple checks, SpEL expressions return `boolean`; if a rule must query asynchronously, consider reactive-aware policy beans supported by your framework version, or check within the pipeline/service with a clear rejection signal.

### Method Security Uses Spring AOP Proxies

The annotations above only take effect when methods are invoked **through a Spring bean proxy**:

- Right way: the controller injects `DocumentService` from the application context and calls `service.read("a-1")`.
- Common mistake: a test calls `new DocumentService()`, so there is no method interceptor.
- Another common mistake: another method in the same class calls `this.read(id)`. Internal calls (self-invocation) usually bypass the proxy and do not trigger annotations.
- Placing annotations on `private` methods or call paths not intercepted by Spring AOP does not prove protection. Use public service methods, invoke via the Spring bean, and test denied cases too.

These rules matter in tests: if every request returns 200, confirm you are actually calling the proxy rather than a manually instantiated object.

## 3. Example: Parameter-Based and Result-Ownership Authorization

Suppose a document has `id`, `owner`, and `content`. There are two scenarios to protect:

1. `GET /api/documents/owner/alice`: the owner name is already in the parameter; only Alice or someone with `DOC_ADMIN` may invoke the service.
2. `GET /api/documents/a-1`: the client only knows the ID. The service reads the record and then uses `@PostAuthorize` to check the owner of **the actual object** before returning it.

### Result DTO

```java
public class DocumentView {
    private final String id;
    private final String owner;
    private final String content;

    public DocumentView(String id, String owner, String content) {
        this.id = id;
        this.owner = owner;
        this.content = content;
    }

    public String getId() {
        return id;
    }

    public String getOwner() {
        return owner;
    }

    public String getContent() {
        return content;
    }
}
```

The `getOwner()` getter lets Spring Expression Language read `returnObject.owner` from a `DocumentView` instance. The class holds no credentials or tokens; the `owner` field is a business attribute compared against the current principal.

### Service with `@PreAuthorize` and `@PostAuthorize`

```java
import java.util.Map;
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class DocumentService {

    // Fixed data so the example does not depend on a database.
    private final Map<String, DocumentView> documents = Map.of(
            "a-1", new DocumentView("a-1", "alice", "Alice's report"),
            "b-1", new DocumentView("b-1", "bob", "Bob's report")
    );

    @PreAuthorize(
            "#owner == authentication.name or hasAuthority('DOC_ADMIN')")
    public Mono<DocumentView> findForOwner(@P("owner") String owner) {
        // Only runs after parameter-based authorization passes.
        return Mono.just(new DocumentView(
                "owner-" + owner, owner, "Private summary"));
    }

    @PostAuthorize(
            "returnObject.owner == authentication.name or hasAuthority('DOC_ADMIN')")
    public Mono<DocumentView> read(String id) {
        // Only here is the owner of the ID determined.
        return Mono.justOrEmpty(documents.get(id));
    }
}
```

`@P("owner")` helps Spring Security resolve the parameter name in SpEL even when builds do not retain Java parameter-name metadata. Without `@P`, the project may need the `-parameters` compiler flag or a compatible discovery mechanism. Never write a test depending on `#owner` and overlook how parameter names are resolved at runtime.

The expression `#owner == authentication.name` compares the requested profile owner with the current `Authentication` name. The `hasAuthority('DOC_ADMIN')` clause allows a separate administrative authority to override ownership restrictions. `DOC_ADMIN` is an **exact authority**, not the default `ROLE_ADMIN` role.

In `read(String id)`, the method does not know the owner until the data is looked up. With `Mono<DocumentView>`, after-method authorization evaluates the emitted `DocumentView` against `authentication.name`. Unauthorized results are denied before delivery to the caller. When the publisher is empty, there is no object to check; applications need dedicated handling for "not found", such as `404 Not Found`, rather than conflating it with `403`.

The example's permission condition is purely instructional: real data models must consider tenants, document state, granted roles, delegation, and other rules. Comparing an `owner` string alone is insufficient for multi-tenant authorization if account IDs are not bound to tenants.

### Controller Invoking the Spring Bean

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/documents")
class DocumentController {

    private final DocumentService service;

    DocumentController(DocumentService service) {
        this.service = service;
    }

    @GetMapping("/owner/{owner}")
    Mono<DocumentView> findByOwner(@PathVariable String owner) {
        return service.findForOwner(owner);
    }

    @GetMapping("/{id}")
    Mono<DocumentView> findById(@PathVariable String id) {
        return service.read(id);
    }
}
```

The controller does not duplicate `@PreAuthorize`/`@PostAuthorize` logic. It simply calls the service via the injected bean. When the service signals `AccessDeniedException` for an authenticated request, WebFlux security exception handling typically returns HTTP `403 Forbidden`. Requests lacking appropriate Authentication are blocked by the HTTP chain before reaching the service.

To run the sample in a Spring Boot WebFlux project, place a `@SpringBootApplication` class in a package enclosing `ReactiveDocumentSecurityConfig`, `DocumentService`, and `DocumentController`. When Java files are split by class, do not place multiple independent `public class` declarations in the same file.

## 4. Testing Over HTTP with WebTestClient

This test suite verifies both the HTTP security chain and method interceptors. `WebTestClient` binds to the application context, applies `springSecurity()`, and uses `mockUser()` to supply test Authentication for each request.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveDocumentSecurityHttpTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void prepareClient() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void correctOwnerArgument_isAllowed() {
        client.mutateWith(mockUser("alice").roles("USER"))
                .get()
                .uri("/api/documents/owner/alice")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.owner").isEqualTo("alice")
                .jsonPath("$.id").isEqualTo("owner-alice");
    }

    @Test
    void anotherOwnersArgument_isForbiddenBeforeMethod() {
        client.mutateWith(mockUser("bob").roles("USER"))
                .get()
                .uri("/api/documents/owner/alice")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void ownReturnedDocument_isAllowed() {
        client.mutateWith(mockUser("alice").roles("USER"))
                .get()
                .uri("/api/documents/a-1")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.id").isEqualTo("a-1")
                .jsonPath("$.owner").isEqualTo("alice");
    }

    @Test
    void anotherOwnersReturnedDocument_isForbidden() {
        // Only the ID is in the URL; owner is known after service.read().
        client.mutateWith(mockUser("bob").roles("USER"))
                .get()
                .uri("/api/documents/a-1")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void documentAdmin_isAllowedAcrossOwners() {
        client.mutateWith(mockUser("auditor").authorities(
                        new SimpleGrantedAuthority("DOC_ADMIN")))
                .get()
                .uri("/api/documents/a-1")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.owner").isEqualTo("alice");
    }

    @Test
    void anonymousRequest_isRejectedByHttpChain() {
        client.get()
                .uri("/api/documents/a-1")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
```

The tests cover two separate decision points:

| Test | Simulated Authentication | Decision Condition | Expected HTTP |
| --- | --- | --- | --- |
| `correctOwnerArgument_isAllowed` | Alice + `ROLE_USER` | `#owner == authentication.name` | `200` |
| `anotherOwnersArgument_isForbiddenBeforeMethod` | Bob + `ROLE_USER` | `#owner` is Alice, lacks `DOC_ADMIN` | `403` |
| `ownReturnedDocument_isAllowed` | Alice | `returnObject.owner` is Alice | `200` |
| `anotherOwnersReturnedDocument_isForbidden` | Bob | Record `a-1` belongs to Alice | `403` |
| `documentAdmin_isAllowedAcrossOwners` | Auditor + `DOC_ADMIN` | Admin permission branch allows | `200` |
| `anonymousRequest_isRejectedByHttpChain` | No authentication | `/api/documents/**` requires login | `401` |

**Keep test conditions accurate:** `mockUser()` only creates Authentication to put into the security context. It does not check passwords, OAuth2 login, bearer tokens, or JWT signatures. The tests above verify method security logic **once identity is already established**. For applications using real JWTs, add separate resource server tests confirming JWT claims map to the right authorities before method rules execute.

If the application uses `formLogin()`, OAuth2 callbacks, or another entry point, unauthenticated status codes may be redirects instead of 401. Never alter assertions arbitrarily to "make them green": read the endpoint's security configuration and define the matching HTTP contract.

## 5. Directly Testing the Reactive Service with StepVerifier

HTTP tests verify wiring among the controller, filter chain, and Spring service. When you want to test service policies independently of HTTP, inject the **proxied Spring bean** and attach Authentication to the subscription's Reactor Context:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveDocumentServiceTest {

    @Autowired
    DocumentService service;

    private static Authentication user(String name) {
        return new UsernamePasswordAuthenticationToken(
                name, null,
                List.of(new SimpleGrantedAuthority("ROLE_USER")));
    }

    @Test
    void preAuthorize_acceptsMatchingOwner() {
        StepVerifier.create(
                service.findForOwner("alice")
                        .contextWrite(ReactiveSecurityContextHolder
                                .withAuthentication(user("alice"))))
                .expectNextMatches(doc ->
                        doc.getOwner().equals("alice"))
                .verifyComplete();
    }

    @Test
    void preAuthorize_rejectsAnotherOwner() {
        StepVerifier.create(
                service.findForOwner("alice")
                        .contextWrite(ReactiveSecurityContextHolder
                                .withAuthentication(user("bob"))))
                .expectError(AccessDeniedException.class)
                .verify();
    }

    @Test
    void postAuthorize_rejectsDataBelongingToAnotherOwner() {
        StepVerifier.create(
                service.read("a-1")
                        .contextWrite(ReactiveSecurityContextHolder
                                .withAuthentication(user("bob"))))
                .expectError(AccessDeniedException.class)
                .verify();
    }

    @Test
    void postAuthorize_allowsItsOwner() {
        StepVerifier.create(
                service.read("b-1")
                        .contextWrite(ReactiveSecurityContextHolder
                                .withAuthentication(user("bob"))))
                .expectNextMatches(doc ->
                        doc.getId().equals("b-1")
                        && doc.getOwner().equals("bob"))
                .verifyComplete();
    }
}
```

`StepVerifier` **subscribes** to the Publisher, giving the Reactive interceptor a chance to run inside the configured Reactor Context. Merely calling `service.read("a-1")` and discarding it may leave a lazy Reactive pipeline unexecuted on the branch you want to test.

`withAuthentication(...)` creates a Context specifically for that subscription, allowing each test to use a distinct principal. There is no need to mutate global `SecurityContextHolder`, forge fake HTTP requests, or call `.block()`. A `UsernamePasswordAuthenticationToken` created with the authorities constructor is treated as authenticated for testing purposes.

One thing to keep in mind: if `@Autowired DocumentService` is replaced by `new DocumentService()`, method security annotations will not execute because there is no longer a Spring proxy. Tests expecting `AccessDeniedException` will fail; when encountering that, check wiring before editing SpEL.

## 6. `@PreAuthorize`: Checking Parameters Before Calling the Service

Sometimes permissions depend on two or more parameters:

```java
@PreAuthorize(
    "#tenant == authentication.details.tenant "
    + "and (#owner == authentication.name "
    + "or hasAuthority('DOC_ADMIN'))")
public Mono<DocumentView> find(
        @P("tenant") String tenant,
        @P("owner") String owner,
        String id) {
    // ...
}
```

The snippet above is only a **conditional extended example**: `authentication.details.tenant` must actually exist on the Authentication type used by the application. Default `mockUser()` has no such tenant object. In multi-tenant apps, derive `tenant` from verified identities/tokens and policies checking trusted data sources; never let clients pass an arbitrary tenant parameter and assume ownership automatically.

To keep rules readable, you can move checks into a Spring bean:

```java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("documentPolicy")
class DocumentPolicy {
    public boolean mayReadOwner(
            String owner, Authentication authentication) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }
        return owner.equals(authentication.getName())
                || authentication.getAuthorities().stream()
                    .anyMatch(a -> "DOC_ADMIN".equals(a.getAuthority()));
    }
}
```

The service invokes the expression:

```java
@PreAuthorize("@documentPolicy.mayReadOwner(#owner, authentication)")
public Mono<DocumentView> findForOwner(@P("owner") String owner) {
    // ...
}
```

The benefit is that the policy can be unit-tested and reused. In the example, `mayReadOwner(...)` inspects in-memory data and returns a boolean immediately without database queries or network calls.

In AuthorizationManager-based Reactive Method Security, support for expression forms and reactive-returning policies has evolved across versions. If you want to return `Mono<Boolean>` from SpEL or decide asynchronously using a custom `ReactiveAuthorizationManager`, verify against your running API/version and write dedicated tests for allow, deny, error, and empty publishers. **Never call `Mono.block()` inside an expression to "force" a boolean return.**

### Rules Should Not Rely Solely on Display Names

`authentication.name` is a simple way to illustrate owner-based access, whereas real applications often use subject IDs, tenant IDs, account IDs, or group relationships. Two users in different tenants might share the same username. When data has multiple ownership dimensions, policies should compare verified, stable IDs rather than a display name supplied in the request.

## 7. `@PostAuthorize`: Checking the Retrieved Object Itself

With `read("a-1")`, the ID parameter does not reveal the owner. The service must fetch the data first before deciding:

```java
@PostAuthorize(
    "returnObject.owner == authentication.name "
    + "or hasAuthority('DOC_ADMIN')")
public Mono<DocumentView> read(String id) {
    return repository.findById(id);
}
```

When `Mono<DocumentView>` is used and Reactive after-method authorization is enabled, `returnObject` represents the inspected document value, allowing `getOwner()` to be compared against Authentication. When denied, the Publisher terminates with an authorization error and does not deliver the blocked document to the subscriber.

Unlike `@PreAuthorize`, **data retrieval work may have already executed** before `@PostAuthorize` makes its decision. Therefore:

- For **read-only single-object methods**, after-method checks can serve as a useful safeguard, especially when the ID does not directly convey ownership.
- For **write methods, sending emails, triggering payments, or emitting events**, never place authorization solely on `@PostAuthorize`; side effects may already have happened prior to denial.
- For **large data stores**, avoid fetching everything and filtering permissions afterward; enforce tenant/owner constraints right in the query to minimize redundant reads and prevent data leaks in logs/caches.
- For **empty Publishers or business errors**, test not-found/invalid contracts separately. Never implicitly equate `Mono.empty()` with "authenticated and permitted".

The condition `returnObject.owner` assumes the object exposes a getter/property readable by SpEL. For `Map`-shaped data, expressions may need `returnObject['owner']`; for other DTOs, use their actual getters. Never apply one expression across every return type without testing.

### Distinguishing `@PostAuthorize` and `@PostFilter`

`@PostAuthorize` decides **whether to allow or deny a single result**. `@PostFilter` (when supported for a given return type/version) **filters individual elements**, returning only permitted items. When multiple records belonging to the same tenant need to be returned, filtering is often more appropriate than rejecting the whole response, though service-layer filtering does not replace database queries enforcing data boundaries.

## 8. `@PreFilter` and `@PostFilter`: Use When Data Types and Versions Support Them

Spring Security includes Reactive interceptors `PreFilterAuthorizationReactiveMethodInterceptor` and `PostFilterAuthorizationReactiveMethodInterceptor` within the AuthorizationManager infrastructure. They enable expressions referencing `filterObject`. However, how these interceptors handle Publisher types, collection arguments, element structures, and filtering behavior depends on the version and mode. Therefore **never assume a Servlet Collection/Stream example applies verbatim to Reactive `Flux`** without verification.

### Conceptual Example for `@PostFilter` on Flux

```java
import org.springframework.security.access.prepost.PostFilter;
import reactor.core.publisher.Flux;

@PostFilter(
    "filterObject.owner == authentication.name "
    + "or hasAuthority('DOC_ADMIN')")
public Flux<DocumentView> findVisibleDocuments() {
    return Flux.just(
            new DocumentView("a-1", "alice", "Alice"),
            new DocumentView("b-1", "bob", "Bob"));
}
```

In configurations where the interceptor supports filtering individual `Flux` items, Alice receives Alice's record, Bob receives Bob's record, and `DOC_ADMIN` receives both. You can verify this with `StepVerifier.expectNextMatches(...)` and confirm completion with the expected item count.

However, this is an **example dependent on version support**. Before choosing it as a production safety mechanism, run tests proving:

1. The interceptor is active on a **Spring proxied bean**, not an object created with `new`.
2. `filterObject` resolves to **each `DocumentView`** rather than the Publisher instance itself.
3. Users receive only permitted items, with no secret elements emitted prior to filtering.
4. A large or infinite publisher is not buffered entirely into memory.

If the framework does not support the exact shape desired, a safer approach is enforcing permissions in the repository/query or applying an application-defined Reactive filter using the verified context, then testing with `StepVerifier`. `Flux.filter(...)` by itself is just data filtering; unless bound to verified identity and applied consistently, it is not automatically an authorization solution.

### Conceptual Example for `@PreFilter` with Input Collections

```java
import java.util.List;
import org.springframework.security.access.prepost.PreFilter;

@PreFilter(
    filterTarget = "documents",
    value = "filterObject.owner == authentication.name")
public Mono<Integer> processDocuments(
        @P("documents") List<DocumentView> documents) {
    // Only illustrates the method receiving the filtered list.
    return Mono.just(documents.size());
}
```

`@PreFilter` can strip elements not belonging to the caller before the method processes them, provided the collection/argument is supported by the matching interceptor. For **write/state-mutating** operations, silently dropping unauthorized items can be misleading ("sent 10 items, only 3 processed"). In many business APIs, it is better to **reject the entire request** with an explicit error when the list contains any unauthorized item.

Furthermore, input data might be an immutable list, custom collection, or Publisher; tests must confirm the framework can filter without breaking the method contract or mutating collections unexpectedly. When multiple collection parameters exist, `filterTarget` or parameter naming must be exact.

### Filtering Permissions at the Database Is Usually More Efficient

Instead of reading all documents and post-filtering, resolve the principal and push owner/tenant criteria into the query:

```java
public Flux<DocumentView> findOwnedDocuments() {
    return ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication().getName())
            .flatMapMany(owner ->
                    repository.findByOwner(owner));
}
```

This illustrates separation of concerns; `repository.findByOwner(...)` must be a real Reactive query method in the application. For `DOC_ADMIN` or delegated access, the policy needs to select the right query rather than only comparing names. Always verify tenant permissions before supplying data, and test with multiple principals to prevent cross-subscription data leaks.

## 9. Passing Mock JWT/OAuth2/OIDC Principals into Method Rules

For Resource Servers using JWT, `mockJwt()` from `spring-security-test` lets you pre-build a `JwtAuthenticationToken` in WebTestClient. When a service requires a specific scope:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_documents.read') "
    + "and #owner == authentication.name")
public Mono<DocumentView> readForOwner(
        @P("owner") String owner) {
    return Mono.just(new DocumentView(
            "doc-1", owner, "private"));
}
```

Test:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt()
        .jwt(jwt -> jwt.claim("sub", "alice"))
        .authorities(new SimpleGrantedAuthority(
                "SCOPE_documents.read")))
    .get()
    .uri("/api/documents/owner/alice")
    .exchange()
    .expectStatus().isOk();
```

This snippet illustrates **how to attach a JWT principal and authority**, but to execute it the `/api/documents/owner/alice` controller must actually call the newly annotated `readForOwner` method. If the controller still calls `findForOwner` from Section 3, the test evaluates that method's policy instead of `readForOwner`.

`mockJwt().authorities(...)` **attaches authorities directly onto Authentication**; the test does not prove a real converter derived `SCOPE_documents.read` from the `scope` claim, nor does it verify JWT signatures. To test real HTTP bearer handling, send an `Authorization: Bearer ...` header and use a mock `ReactiveJwtDecoder` to verify decoding/conversion; to verify cryptographic validation, use a real decoder and tokens signed with a test key.

Similarly, `mockOidcLogin()` creates an authenticated `OidcUser` on the request, without running the full OAuth2/OIDC redirect, state, authorization code, or ID token verification flow. It is suited for testing **post-login** permissions when policies rely on OIDC principal claims/authorities.

For applications using multiple mechanisms, verify the Authentication type, issuer/tenant claims, and scope mappings in dedicated tests. Do not infer `ROLE_ADMIN` from `SCOPE_admin` unless the application explicitly defines a converter doing so.

## 10. Common Testing Mistakes

**1. Using `@EnableMethodSecurity` instead of `@EnableReactiveMethodSecurity`.** WebFlux has its own mechanism built on Reactor Context and Reactive interceptors. Enable the right annotation and run tests proving the denied branch actually works.

**2. Calling the service with `new` or self-invocation.** Spring AOP does not intercept calls bypassing the proxy; `@PreAuthorize`/`@PostAuthorize` can be skipped. Inject Spring beans and place protected methods on beans called from other beans.

**3. Forgetting `-parameters` or `@P`.** SpEL `#owner` may fail to resolve parameter names; add `@P("owner")` or configure the compiler appropriately, then test both allowed and denied paths.

**4. Tests only assert `200 OK`.** If method security is inactive, every request may return 200. Include a case where Bob requests Alice's document and gets `403`, alongside Alice's allowed `200` case.

**5. Confusing HTTP decisions with method decisions.** If the HTTP filter already returns 403 before the controller, the test has not proven `@PostAuthorize`. This lesson's example only requires `authenticated()` at HTTP so owner permissions are decided inside the service.

**6. Using `@PostAuthorize` on data-mutating commands.** Before denial occurs, side effects may already have run. For state changes, check permissions prior to the operation or inside the transaction/query.

**7. Using `@PostFilter` to filter an entire large table in memory.** That can waste resources, break pagination, and fail to stop data from appearing in intermediate logs/caches. Filter by owner/tenant at the repository whenever possible.

**8. Assuming filtering annotations support every `Flux`/`Mono` shape.** Verify version, method argument/return type shapes, `filterObject`, and readback tests. If unsupported, use explicit policies/queries.

**9. Calling `block()` inside Reactive data access rules.** Expressions should be fast and non-blocking. If asynchronous policy lookups are required, use Reactive mechanisms supported by your deployed version.

**10. Forgetting Reactor Context in service tests.** Calling StepVerifier without `contextWrite(withAuthentication(...))` can leave policies unable to find Authentication. WebTestClient with `springSecurity()` populates context at the HTTP layer.

**11. Confusing `hasRole` with `hasAuthority`.** `hasRole("ADMIN")` looks for `ROLE_ADMIN`, while `hasAuthority("DOC_ADMIN")` looks for that exact string; JWT scopes may map to `SCOPE_...`.

**12. Checking username-based permissions while ignoring tenant.** Usernames are not always globally unique identifiers; data policies should use verified account/tenant IDs from Authentication.

**13. Neglecting subscription/errors after creating a Publisher.** Tests that only call a method without subscribing may never execute the path under observation. Use `StepVerifier` or `WebTestClient` and assert both success and error cases.

**14. Conflating "not found" with "forbidden".** `Mono.empty()`, authorization errors, and repository errors are three distinct outcomes; an API may choose 404 to avoid disclosing resource existence, but must define that policy clearly and test it consistently.

## 11. Checklist and Practice Exercises

Before considering a **data-driven authorization** test suite complete, confirm:

1. `@EnableReactiveMethodSecurity` is enabled on the WebFlux configuration and the service is a proxied Spring bean.
2. `@PreAuthorize` denies when the owner parameter differs from the principal and allows matching owners/admin permissions.
3. `@PostAuthorize` denies records actually owned by another user, even when the URL only contains an ID.
4. HTTP tests use `WebTestClient` with `apply(springSecurity())`, covering 200, 403, and 401 per the security entry point.
5. Service tests use `StepVerifier` on the Spring bean, attaching Authentication to the Reactor Context via `contextWrite(...)`.
6. If `@PreFilter`/`@PostFilter` is used, tests prove item-by-item filtering on the exact data types and running Spring Security version.
7. `ROLE_`/`SCOPE_`/custom authorities are checked with exact strings; never assume different Authentication types share identical mappings.
8. Side-effecting methods check permissions **before mutating state**; large data queries are scoped by owner/tenant as early as possible.

### Exercise 1 — Parameter-Based Authorization

Add an endpoint `GET /api/documents/owner/{owner}` with `@PreAuthorize("#owner == authentication.name")`. Run with Alice requesting Alice (200) and Bob requesting Alice (403). Then add `DOC_ADMIN` and test the admin scenario.

### Exercise 2 — Result-Based Authorization

Create a `readById(id)` service method returning `Mono<DocumentView>` from a repository. Use `@PostAuthorize("returnObject.owner == authentication.name")`. Add cases for a user viewing their own document, someone else's document, and a non-existent ID. Define how the application distinguishes 403 from 404.

### Exercise 3 — Spring AOP Limitations

Write an internal method calling `this.read("a-1")` inside the same class and compare it with a controller injecting the bean and calling `service.read("a-1")`. Explain which case intercepts the annotation and fix it by moving protected logic to a separate bean.

### Exercise 4 — Filtering Multi-Element Data

If your version supports `@PostFilter` for `Flux<DocumentView>`, write tests showing Alice sees only `owner=alice` records and admin sees all. If the exact semantics are unsupported, implement a repository `findByOwner` or a Reactive service filter policy, then test with StepVerifier.

### Exercise 5 — Authorities Derived from JWT

Create a `mockJwt()` test with `sub=alice` and `SCOPE_documents.read` to test the matching method policy; then use a mock `ReactiveJwtDecoder` with a bearer header to verify claim-to-authority conversion in the real pipeline. State clearly what evidence each test provides.

### References

- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/6.5/reactive/authorization/method.html)
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/index.html)
- [Spring Security — Reactive WebTestClient Support](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Method Security Concepts and Filtering](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) (Servlet examples for reference; verify Reactive support before applying)
- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/authentication/index.html)

**Parameter-based** authorization fits `@PreAuthorize` when callers already supply the information to check; **retrieved-object** authorization fits `@PostAuthorize` when only the service knows the true owner. Combining WebTestClient and StepVerifier on Spring proxies verifies both HTTP responses and method security decisions in the Reactor Context. When working with lists, streams, or side-effecting data, apply filtering/checks only after verifying exact framework support and business contracts, while enforcing owner/tenant boundaries at the data layer whenever possible.
