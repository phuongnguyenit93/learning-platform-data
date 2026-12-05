# Testing @PostAuthorize Against the Returned Object

## 1. The Problem: Access Permissions Depending on Returned Data

In the **Method Security** chapter of the **SPRING_SECURITY_TESTING** module, we verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. Tests need to prove both allowed and denied cases, from a mocked `SecurityContext` to `MockMvc` or `WebTestClient` responses.

There is a class of policies where looking only at the URL path, roles, or method parameters is not enough to decide access: **the returned result itself contains the information that determines who may view it**. For example, a method looking up a document by ID may return an object with an `ownerUsername` property; only the owner with the `document:read` authority may receive the result.

In Spring Security, `@PostAuthorize` lets you evaluate a condition **after the method body has run**, using a SpEL expression referencing the special `returnObject` variable. If the expression evaluates to `false`, the call is denied and the result is not returned to a normal caller.

After this lesson, learners will be able to:

- Accurately distinguish when `@PreAuthorize` vs. `@PostAuthorize` are evaluated.
- Write `@PostAuthorize` expressions using `returnObject`, `authentication`, `hasRole`, and `hasAuthority`, and handle `null` intentionally.
- Create a service returning objects with owner metadata and test it with `@WithMockUser` in a Spring test context.
- Prove that the method **executed before post-authorization** and explain the risks regarding side effects, logs, data loading, and transactions.
- Test Servlet behavior via `MockMvc`, and extend to `Mono` and `WebTestClient` on WebFlux.
- Recognize the limits of mock `SecurityContext`, mock JWT/OAuth2/OIDC, and test mistakes that cause access permissions to be mis-evaluated.

> Examples focus on Spring Security 6.x, Spring Boot 3.x, and JUnit 5. Spring Security 7.x still uses the modern method security configuration approach; some test auto-configuration imports change when using Spring Boot 4.x. When applying this to a real application, verify APIs and dependencies against the resolved Spring Security version.

## 2. Lifecycle of `@PostAuthorize`

Method security works through infrastructure registered by Spring when `@EnableMethodSecurity` (Servlet) or `@EnableReactiveMethodSecurity` (Reactive) is enabled. Calls to Spring-managed beans must pass through the corresponding proxy/interceptor; instantiating objects with `new` or self-invocation generally does not trigger the check.

~~~mermaid
sequenceDiagram
    participant C as Caller / Test
    participant P as Spring method proxy
    participant S as DocumentService
    participant A as Post-authorization
    C->>P: findDocument("doc-1")
    P->>S: Call business method
    S-->>P: DocumentView(ownerUsername="alice")
    P->>A: Evaluate SpEL with returnObject
    alt Authorized and matching owner
        A-->>P: Allow
        P-->>C: Return DocumentView
    else Missing permission or wrong owner
        A-->>P: Deny
        P-->>C: AccessDeniedException
    end
~~~

Comparing the stages:

| Aspect | `@PreAuthorize` | `@PostAuthorize` |
|---|---|---|
| Timing | Before invoking the method body | After an execution result is produced |
| Commonly used data | `Authentication`, roles, authorities, parameters such as `#documentId` | `Authentication`, roles, authorities, **`returnObject`** |
| Upon denial | The method body is not executed by this decision | The method body **has already executed** before denial |
| Best suited for | Early blocking by permissions, parameters, business policies | Checking data known only from the result |
| Key limitation | May require looking up data before deciding | Does not automatically undo side effects or data already logged/emitted as events |

Sample expression:

~~~java
@PostAuthorize(
    "returnObject != null and " +
    "hasAuthority('document:read') and " +
    "returnObject.ownerUsername == authentication.name"
)
public DocumentView findDocument(String documentId) {
    return repository.findById(documentId);
}
~~~

In this snippet:

1. `returnObject` is the value returned by the method for post-checking. In the example above, it is a `DocumentView`.
2. `returnObject != null` ensures we do not dereference properties on `null`. Missing documents are denied under this expression; mapping to 403 or 404 must be designed explicitly per your API.
3. `hasAuthority('document:read')` requires an exact `GrantedAuthority` matching `document:read`.
4. `returnObject.ownerUsername` reads the JavaBean property corresponding to `getOwnerUsername()`.
5. `authentication.name` is the current principal's name; `@WithMockUser(username = "alice")` sets the principal name `alice` for tests.

SpEL supports `and`, `or`, comparisons, and property access. The expression must evaluate to an appropriate boolean decision. An expression missing a null guard or referencing a wrong property name can fail at call time; test valid results, invalid results, and missing results.

### When Should Post-Authorization Not Be Used?

A method that deletes data, transfers funds, sends an email, or emits an event before returning an object is **not protected against those side effects** if it relies solely on `@PostAuthorize`. The caller may receive an access-denied error, yet the action has already occurred. A transaction might roll back under certain advice orders and configurations, but there is no general guarantee that all database changes, logs, emails, or external service calls will be reverted. Do not rely on incidental rollback behavior as a security policy.

For operations with side effects, prefer `@PreAuthorize` or a business permission check **before** the action. For read operations, `@PostAuthorize` can be appropriate when you must inspect the owner on the fetched object itself; however, the query still runs and can consume resources.

## 3. Setting Up the Project and Enabling Method Security

In a Spring Boot Servlet application, use `spring-security-test` alongside the appropriate starters. Maven example when the Spring Boot BOM manages versions:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Equivalent in Gradle Kotlin DSL:

~~~kotlin
implementation("org.springframework.boot:spring-boot-starter-web")
implementation("org.springframework.boot:spring-boot-starter-security")
testImplementation("org.springframework.boot:spring-boot-starter-test")
testImplementation("org.springframework.security:spring-security-test")
~~~

The Spring Boot BOM typically manages the `spring-security-test` version; do not mix a different version with the resolved Spring Security modules.

Enable method security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

`@EnableMethodSecurity` enables `@PreAuthorize` and `@PostAuthorize` by default in modern Spring Security. Legacy projects may use `@EnableGlobalMethodSecurity(prePostEnabled = true)`; that is the previous generation's declaration style. `@Secured` and Jakarta `@RolesAllowed` require their own enablement flags, which are **not needed** to use `@PostAuthorize`.

Ensure the service is a Spring bean, the configuration class is in `ApplicationContext`, and calls from controllers or other beans go through Spring-injected references. Testing with `new DocumentService(...)` will not go through the proxy. Calling `this.findDocument(...)` from another method in the same target can also bypass the proxy in standard AOP mode.

## 4. Sample Data: Documents with Owners

We will test a small document system. Data lives server-side: `doc-1` belongs to `alice`, `doc-2` belongs to `bob`. Users need the `document:read` authority **and** must be the owner of the returned document.

### 4.1. Returned Object

~~~java
// DocumentView.java
public class DocumentView {

    private final String id;
    private final String ownerUsername;
    private final String title;

    public DocumentView(String id, String ownerUsername, String title) {
        this.id = id;
        this.ownerUsername = ownerUsername;
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getOwnerUsername() {
        return ownerUsername;
    }

    public String getTitle() {
        return title;
    }
}
~~~

We provide the JavaBean getter `getOwnerUsername()` so `returnObject.ownerUsername` resolves cleanly. If a method returns `ResponseEntity<DocumentView>`, `List<DocumentView>`, `Optional<DocumentView>`, or another wrapper type, `returnObject` has **the type of that actual return value**; do not assume `ownerUsername` sits directly on the wrapper. Design the expression for the actual return type and test `null`/empty branches.

### 4.2. Simulated Repository

~~~java
// DocumentRepository.java
import java.util.Map;
import org.springframework.stereotype.Repository;

@Repository
public class DocumentRepository {

    private final Map<String, DocumentView> documents = Map.of(
        "doc-1", new DocumentView("doc-1", "alice", "Plan A"),
        "doc-2", new DocumentView("doc-2", "bob", "Plan B")
    );

    public DocumentView findById(String id) {
        return documents.get(id);
    }
}
~~~

This repository is a self-contained example; real applications use a database or server-side API. In particular, **do not trust an `ownerUsername` sent by the client in the request** to determine ownership. The returned object must come from a trusted data source for the queried ID.

### 4.3. Service Protected with `@PostAuthorize`

~~~java
// DocumentService.java
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.stereotype.Service;

@Service
public class DocumentService {

    private final DocumentRepository repository;

    public DocumentService(DocumentRepository repository) {
        this.repository = repository;
    }

    @PostAuthorize(
        "returnObject != null and " +
        "hasAuthority('document:read') and " +
        "returnObject.ownerUsername == authentication.name"
    )
    public DocumentView findDocument(String documentId) {
        return repository.findById(documentId);
    }
}
~~~

The condition is a **conjunction**: the caller must hold the `document:read` authority and their username must match `ownerUsername` on the returned object. There is no default branch permitting `ROLE_ADMIN`. If administrators are genuinely allowed to view every document, design and test that policy explicitly, for example:

~~~java
@PostAuthorize(
    "hasRole('ADMIN') or " +
    "(returnObject != null and " +
    "hasAuthority('document:read') and " +
    "returnObject.ownerUsername == authentication.name)"
)
~~~

This alternative expression allows an admin through even when `returnObject` is `null`, because the `hasRole('ADMIN')` branch already evaluates to `true`. Therefore, if business logic needs specific handling for missing records, clarify the null policy separately from the role check. Do not add an admin branch just to make tests pass easily.

**Key takeaway:** Expressions do not run merely because an annotation appears in source code; the bean must be covered by the method-security proxy/interceptor and invoked along the proper path. Denied tests are more effective at catching missing configuration than passing happy-path tests alone.

## 5. Testing Directly with `@WithMockUser`

In Spring Security Test, `@WithMockUser` creates a test `Authentication` inside `SecurityContext`. We can test each combination of username, authority, and returned object without making HTTP calls or contacting an identity provider.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class DocumentPostAuthorizeTest {

    @Autowired
    DocumentService documents;

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void ownerWithReadAuthorityCanSeeHerDocument() {
        DocumentView view = documents.findDocument("doc-1");

        assertEquals("doc-1", view.getId());
        assertEquals("alice", view.getOwnerUsername());
    }

    @Test
    @WithMockUser(username = "bob", authorities = "document:read")
    void anotherOwnerWithSameAuthorityIsDenied() {
        assertThrows(AccessDeniedException.class,
            () -> documents.findDocument("doc-1"));
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void ownerCannotReadDocumentBelongingToBob() {
        assertThrows(AccessDeniedException.class,
            () -> documents.findDocument("doc-2"));
    }

    @Test
    @WithMockUser(username = "bob", authorities = "document:read")
    void bobCanReadHisOwnDocument() {
        DocumentView view = documents.findDocument("doc-2");

        assertEquals("bob", view.getOwnerUsername());
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:write")
    void ownerWithoutReadAuthorityIsDenied() {
        assertThrows(AccessDeniedException.class,
            () -> documents.findDocument("doc-1"));
    }

    @Test
    @WithMockUser(username = "alice", roles = "ADMIN")
    void adminRoleAloneDoesNotGrantDocumentReadAuthority() {
        assertThrows(AccessDeniedException.class,
            () -> documents.findDocument("doc-1"));
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void nullReturnObjectIsDeniedByOurExpression() {
        assertThrows(AccessDeniedException.class,
            () -> documents.findDocument("missing"));
    }
}
~~~

In the final test, the repository returns `null` and the example policy expression chooses to deny `null`. That is a business decision **of this example**, not a rule that every API using `@PostAuthorize` must turn missing records into 403. An API might want to report 404 via an exception before returning; when a method throws an exception, there is no successful `returnObject` to post-check in the illustrated way. Agree on the API semantics and test them.

Detailed decision matrix:

| Username | Authorities | Object returned by repository | Outcome |
|---|---|---|---|
| `alice` | `document:read` | `doc-1`, owner `alice` | Allowed |
| `alice` | `document:read` | `doc-2`, owner `bob` | Denied due to wrong owner |
| `bob` | `document:read` | `doc-1`, owner `alice` | Denied due to wrong owner |
| `bob` | `document:read` | `doc-2`, owner `bob` | Allowed |
| `alice` | `document:write` | `doc-1`, owner `alice` | Denied due to missing `document:read` |
| `alice` | `ROLE_ADMIN` | `doc-1`, owner `alice` | Denied because the policy does not grant access to this role alone |
| `alice` | `document:read` | `null` | Denied by the null-checking expression |

`@WithMockUser(roles = "ADMIN")` creates `ROLE_ADMIN` by default; `hasAuthority('document:read')` performs an exact string check, so it does not treat `ROLE_ADMIN` as `document:read`. Similarly, OAuth2 scopes are typically converted into `SCOPE_...` authorities and do not automatically match custom authorities unless conversion is configured.

**Why are both allowed and denied tests needed?** If `@EnableMethodSecurity` is removed, `findDocument` still returns `DocumentView` and happy-path tests remain green. The tests expecting `AccessDeniedException` will fail, indicating the interceptor is inactive.

## 6. Proving Post-Authorization Runs After the Method Body

When a call is denied by `@PostAuthorize`, avoid the mistaken conclusion that the method never executed. You can observe the data read by verifying call counts on a dependency.

Example adding a repository interface used in an illustrative test:

~~~java
// ReadGateway.java
public interface ReadGateway {
    DocumentView findById(String id);
}
~~~

~~~java
// ObservedDocumentService.java
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ObservedDocumentService {

    private final ReadGateway gateway;

    public ObservedDocumentService(ReadGateway gateway) {
        this.gateway = gateway;
    }

    @PostAuthorize(
        "returnObject != null and " +
        "returnObject.ownerUsername == authentication.name"
    )
    public DocumentView findDocument(String id) {
        return gateway.findById(id);
    }
}
~~~

In **a separate test context** loading only `ObservedDocumentService` and a mock `ReadGateway`, you can verify this behavior with Mockito:

~~~java
// gateway is configured to return DocumentView("doc-1", "alice", "Plan A")
// service is the real Spring-proxied bean, not a Mockito mock.

@Test
@WithMockUser(username = "bob")
void methodIsExecutedEvenWhenPostAuthorizationDenies() {
    assertThrows(AccessDeniedException.class,
        () -> service.findDocument("doc-1"));

    verify(gateway).findById("doc-1");
}
~~~

This is an **illustrative test snippet**, not a complete standalone test class. When turning it into a runnable test, create a Spring test context with `@EnableMethodSecurity`, the real `ObservedDocumentService`, and a Mockito mock `@Bean ReadGateway`; stub `when(gateway.findById("doc-1")).thenReturn(new DocumentView(...))` before calling, then `verify`. Spring Boot 3.4+/4.x includes `@MockitoBean` in Spring Test; older Boot 3.x releases can use `@MockBean`. The annotation choice depends on your project version.

The key observation is that **the repository was called before `AccessDeniedException` was thrown**. If the gateway writes to a database or emits an event rather than only reading, the side effect has already taken place. `@PostAuthorize` must not be used as the sole barrier for such operations.

### Combining Post-Authorization with Early Blocking

If there is a cheap, clear upfront condition, you can add `@PreAuthorize` to avoid querying data when the caller lacks the authority:

~~~java
@PreAuthorize("hasAuthority('document:read')")
@PostAuthorize(
    "returnObject != null and " +
    "returnObject.ownerUsername == authentication.name"
)
public DocumentView findDocument(String documentId) {
    return repository.findById(documentId);
}
~~~

In this case:

- Callers lacking `document:read` are blocked **before** the query runs.
- Callers who have `document:read` but are not the owner still execute the query, and are then denied by post-authorization.
- If the ownership policy can be evaluated upfront server-side using a policy bean and `documentId`, `@PreAuthorize` with that policy may be a better fit, especially for write operations.

A fully pre-checked version can be written as:

~~~java
@PreAuthorize(
    "hasAuthority('document:read') and " +
    "@documentPolicy.canRead(authentication, #documentId)"
)
public DocumentView findDocument(String documentId) {
    return repository.findById(documentId);
}
~~~

When using `#documentId` in SpEL, Java must preserve parameter-name metadata (typically compiled with `-parameters`) or use Spring Security's `@P("documentId")`. `documentPolicy` is a bean reading trusted server-side data; do not rely on a client-supplied owner name.

## 7. HTTP Servlet Testing with `MockMvc`

Method tests show how the proxy/interceptor makes decisions. HTTP tests verify that the controller injects the real service and Spring Security translates errors into the appropriate status codes.

Controller calling `DocumentService`:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/documents")
public class DocumentController {

    private final DocumentService documents;

    public DocumentController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/{id}")
    public DocumentView find(@PathVariable String id) {
        return documents.findDocument(id);
    }
}
~~~

To isolate the effect of method security, this illustrative configuration permits all `GET` requests to reach the controller and enables HTTP Basic as the entry point:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DemoHttpSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

Global `permitAll()` here is **only for exercises isolating method security**. Real applications must enforce appropriate HTTP rules, authentication, CSRF, and policies per requirements. For `GET`, CSRF is not normally a factor; for `POST`/`PUT`/`DELETE`, CSRF conditions must be tested separately.

`MockMvc` test in Spring Boot 3.x:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentPostAuthorizeHttpTest {

    @Autowired
    MockMvc mvc;

    @Test
    void ownerWithReadAuthorityReceivesDocument() throws Exception {
        mvc.perform(get("/documents/doc-1")
                .with(user("alice").authorities(
                    new SimpleGrantedAuthority("document:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("doc-1"))
            .andExpect(jsonPath("$.ownerUsername").value("alice"));
    }

    @Test
    void sameAuthorityButDifferentOwnerGets403() throws Exception {
        mvc.perform(get("/documents/doc-1")
                .with(user("bob").authorities(
                    new SimpleGrantedAuthority("document:read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void ownerWithoutReadAuthorityGets403() throws Exception {
        mvc.perform(get("/documents/doc-1")
                .with(user("alice").authorities(
                    new SimpleGrantedAuthority("document:write"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void unauthenticatedCallerGets401WithHttpBasic() throws Exception {
        mvc.perform(get("/documents/doc-1"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void absentDocumentGets403UnderThisExamplePolicy() throws Exception {
        mvc.perform(get("/documents/missing")
                .with(user("alice").authorities(
                    new SimpleGrantedAuthority("document:read"))))
            .andExpect(status().isForbidden());
    }
}
~~~

With the configuration above, a caller with a valid `Authentication` who fails `@PostAuthorize` receives **403 Forbidden**; an unauthenticated caller receives **401 Unauthorized** via the example's HTTP Basic entry point. A qualified caller receives **200 OK** with JSON serialized by Jackson from `DocumentView`.

These outcomes depend on the HTTP configuration: form login may redirect, a resource server uses a Bearer entry point, or a custom exception handler may return a different response. A 403 in a test can also be caused by a URL policy or CSRF filter blocking early without proving `@PostAuthorize` ran. Therefore, pair HTTP tests with direct **real-bean** tests and cross-owner cases as in section 5.

If you build `MockMvc` manually with `MockMvcBuilders.webAppContextSetup(context)`, apply `.apply(springSecurity())` so the filter chain is active in tests. If using `@WebMvcTest` and replacing `DocumentService` with a mock, controller tests bypass the real bean's method-security interceptor. For this lesson's goal, use `@SpringBootTest` loading the real service and mock only storage dependencies if needed.

## 8. WebFlux: Post-Checking Objects Emitted from `Mono`

On Spring WebFlux, configure Reactive method security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;

@Configuration
@EnableReactiveMethodSecurity
public class ReactiveMethodSecurityConfig {
}
~~~

The WebFlux application uses `spring-boot-starter-webflux`, `spring-boot-starter-security`, and `spring-security-test`, and must run with the reactive web application type. Reactive `SecurityContext` lives in **Reactor Context**, so do not assume Servlet's `SecurityContextHolder` `ThreadLocal` propagates automatically across async threads.

For methods returning `Mono<DocumentView>`, Spring Security Reactive supports checking the emitted value during post-authorization. Example:

~~~java
// ReactiveDocumentService.java
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveDocumentService {

    @PostAuthorize(
        "returnObject != null and " +
        "hasAuthority('document:read') and " +
        "returnObject.ownerUsername == authentication.name"
    )
    public Mono<DocumentView> findDocument(String id) {
        if ("doc-1".equals(id)) {
            return Mono.just(
                new DocumentView("doc-1", "alice", "Plan A"));
        }
        if ("doc-2".equals(id)) {
            return Mono.just(
                new DocumentView("doc-2", "bob", "Plan B"));
        }
        return Mono.empty();
    }
}
~~~

The pattern above intentionally tests the two publishers **that emit a single object**; behavior for `Mono.empty()`, multi-element `Flux`, or other wrappers must be verified separately against your actual Spring Security version. Do not assume the Servlet example's `null` rule automatically equals an empty signal in Reactive.

WebFlux controller injecting the bean:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/reactive/documents")
public class ReactiveDocumentController {

    private final ReactiveDocumentService documents;

    public ReactiveDocumentController(ReactiveDocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/{id}")
    public Mono<DocumentView> find(@PathVariable String id) {
        return documents.findDocument(id);
    }
}
~~~

To isolate the service-level decision in tests, you can use a `SecurityWebFilterChain` that permits requests through to the controller. Only use this configuration in a practice context:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class DemoReactiveHttpConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .anyExchange().permitAll())
            .build();
    }
}
~~~

Test with `WebTestClient` integrated with Spring Security:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class ReactiveDocumentPostAuthorizeHttpTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void ownerCanReadEmittedDocument() {
        client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("document:read")))
            .get().uri("/reactive/documents/doc-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.ownerUsername").isEqualTo("alice");
    }

    @Test
    void anotherOwnerWithSameAuthorityIsDenied() {
        client.mutateWith(mockUser("bob").authorities(
                new SimpleGrantedAuthority("document:read")))
            .get().uri("/reactive/documents/doc-1")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void ownerWithWrongAuthorityIsDenied() {
        client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("document:write")))
            .get().uri("/reactive/documents/doc-1")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

These tests assume the WebFlux application properly loads `ReactiveMethodSecurityConfig`, `DemoReactiveHttpConfig`, the controller, and the service above, and that requests are allowed past the HTTP layer so the method interceptor evaluates authorization. If your application enforces authentication at the HTTP layer or uses a custom exception handler, adjust expectations to match your actual configuration.

`WebTestClient` dispatches the request and subscribes to the publisher, which is why the post-check can be observed. For direct tests on a `Mono`-returning service, use `StepVerifier` or an equivalent subscriber; simply calling `findDocument()` to obtain a `Mono` without subscribing does not prove security enforcement. With `Flux` or complex Reactive flows, examine per-signal policy semantics and `@PostAuthorize` support in your actual version rather than assuming identical behavior to synchronous objects.

## 9. Mock JWT, OAuth2, and OIDC in Post-Authorization Tests

In real applications, `Authentication` may come from a session, HTTP Basic, JWT bearer, OAuth2 Login, or OIDC Login. `@PostAuthorize` inspects the `Authentication` and granted authorities established by Spring Security; it does not re-verify the JWT itself.

Servlet `MockMvc` example using `jwt()` with the `document:read` authority and a specified principal name:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

// In a MockMvc test with the GET /documents/{id} endpoint shown above:
mvc.perform(get("/documents/doc-1")
        .with(jwt()
            .jwt(token -> token.subject("alice"))
            .authorities(
                new SimpleGrantedAuthority("document:read"))))
    .andExpect(status().isOk());
~~~

In the snippet above, `jwt().jwt(token -> token.subject("alice"))` sets the subject `alice` on the mock `JwtAuthenticationToken`; verify this against how your real application constructs `authentication.getName()` (the name claim may be customized). The `jwt()` helper lets you test authorization with test-supplied authorities; it **does not check signatures, issuer, audience, or communicate with an identity provider**.

A default JWT resource server typically maps scopes to `SCOPE_documents.read`, whereas the example service requires `document:read`. If the goal is to test how scopes behave, update the policy or configure the converter to match the application—such as `hasAuthority('SCOPE_documents.read')`—and test both valid and invalid scopes. Do not treat those authorities as automatically identical.

`MockMvc` also offers `oauth2Login()` and `oidcLogin()`; `WebTestClient` offers `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()` in the Reactive test suite. With OIDC, username and authorities must be configured to match the real `Authentication` type; if the policy relies on `authentication.name`, tests must know what `getName()` returns after the mapper runs. To verify real login/OIDC flows or genuine JWT validation, write dedicated integration tests.

## 10. Typical Mistakes

| Symptom | Common cause | How to check/fix |
|---|---|---|
| `@PostAuthorize` is present, yet Bob still receives Alice's document. | Method security not enabled, or controller calls an unproxied object. | Inject the real Spring bean service and add a cross-owner denied test. |
| Valid user is denied despite having `document:read`. | `@WithMockUser` omits `username`, defaulting to `user` instead of `alice`. | Specify `username = "alice"` in the test; verify `authentication.name`. |
| SpEL error accessing `returnObject.ownerUsername`. | Return type lacks the `ownerUsername` property, or getter/visibility is incompatible. | Inspect `DocumentView` and the actual return type. |
| Denied due to `returnObject` being `null`. | Illustrative expression treats `null` as unauthorized. | Clarify 403 vs. 404 semantics and test the missing-record branch. |
| Service still writes data even though the caller receives 403. | `@PostAuthorize` runs after the method body. | Block early with `@PreAuthorize`/business policy; avoid post-only checks on writes. |
| `ROLE_ADMIN` fails `hasAuthority('document:read')`. | Roles and custom authorities are distinct. | Grant the exact authority or define an explicit admin policy. |
| HTTP test returns 403 while the method test allows access. | HTTP filter, URL rule, or CSRF blocks before reaching the method. | Test the real bean, filter chain, and request path independently. |
| `@WebMvcTest` only mocks the service, so tests always return 200. | Mocks do not represent the real method-security proxy. | Use a Spring context with the real service for `@PostAuthorize` tests. |
| `jwt()` produces `SCOPE_documents.read` while service requires `document:read`. | Scope converter and expression are misaligned. | Align authority or converter and write tests for both cases. |
| Reactive test observes no denial. | `Mono` not subscribed, `Authentication` missing from Reactor Context, or method security config not loaded. | Use `WebTestClient` with `springSecurity()`/`mockUser()`, and verify app type and configuration. |
| Internal call from the same service skips post-authorization. | Self-invocation bypasses the Spring AOP proxy. | Place protected methods on a separate bean and invoke via dependency injection. |
| Testing only permitted users. | If the interceptor is disabled, tests can still pass. | Add negative tests for wrong authority and wrong owner. |

A practical sanity check is to temporarily disable `@EnableMethodSecurity` on an experimental branch: if tests for unauthorized callers **stop failing as expected**, your test suite genuinely catches when policies are not enforced. Restore the configuration afterward.

## 11. Practice and Completion Criteria

1. Create `DocumentView`, `DocumentRepository`, and `DocumentService` as shown, and enable `@EnableMethodSecurity`. Write tests where Alice reads `doc-1` successfully while Bob is denied on `doc-1` despite having the same `document:read` authority.
2. Using the same principal Alice and the same `document:read` authority, change `documentId` from `doc-1` to `doc-2`. Explain why changing **only the returned data** produces a different authorization outcome.
3. Remove `returnObject != null` on an experimental branch and query a non-existent ID to observe the expression or semantics issue. Restore it and decide whether your API requires 403 or 404.
4. Add an invocation-tracking dependency to the service and prove the repository was called before `@PostAuthorize` threw `AccessDeniedException`. Explain why post-authorization alone should not protect delete or money-transfer operations.
5. Add `@PreAuthorize("hasAuthority('document:read')")` to block missing authorities upfront while keeping `@PostAuthorize` for ownership. Compare how many times the repository is called when missing the authority versus when querying the wrong owner.
6. Use `MockMvc` for 200 (matching owner), 403 (wrong owner/missing authority), and 401 (unauthenticated) under the illustrated HTTP Basic configuration. Ensure the controller invokes the real service bean.
7. In a separate WebFlux application, enable `@EnableReactiveMethodSecurity` and use `WebTestClient` with `mockUser` to test objects emitted by `Mono`: the same authority with different usernames must yield different outcomes.
8. Try mock JWT/OAuth2/OIDC matching your system. Check what `authentication.name` and authorities the policy actually sees, and keep real token verification tests separate from policy tests.

**Completion criteria:** The test suite proves `@PostAuthorize` is evaluated **against the returned object** of a protected Spring bean, allowing authorized owners and denying callers who lack permissions or ownership. Learners must also be able to demonstrate that the method body executes before post-authorization and choose `@PreAuthorize` or an early-blocking policy whenever side effects must be prevented.
