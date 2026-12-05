# Testing @PreAuthorize with Roles, Authorities, and Method Parameters

## 1. Objectives and Real-World Scenario

In the **Method Security** chapter of the **SPRING_SECURITY_TESTING** module, we verify authentication, authorization, and HTTP protection using the `spring-security-test` library on Servlet and Reactive applications. This lesson focuses on **writing and testing `@PreAuthorize` expressions** based on three kinds of information: roles, specific authorities, and method parameters.

Suppose a document management system has these requirements:

1. Only administrators can delete documents.
2. Users with the `document:read` authority can view document information.
3. A user with `document:read` can only view **documents they own**.

The third requirement is the most important: having read permission does not mean being allowed to read everyone else's documents. To prove access control works properly, you must test **the same account with the same authority while varying the document parameter**, observing both allowed and denied results.

After this lesson, you will know how to:

- Distinguish `hasRole`, `hasAuthority`, `hasAnyRole`, and `hasAnyAuthority`; understand the `ROLE_` and `SCOPE_` prefix conventions.
- Read parameter names in SpEL via `#documentId`, inspect the `authentication` variable, and invoke a policy bean.
- Write `@WithMockUser` tests proving role, authority, and object-level ownership rules.
- Verify HTTP status codes with MockMvc and mock JWT/OAuth2/OIDC; understand why 401, 403, or 200 is returned.
- Apply the same principles to WebFlux with `@EnableReactiveMethodSecurity` and `WebTestClient`.
- Spot false-positive tests caused by wrong usernames, missing parameter names, mocked services, or early blocks in HTTP filters.

> **Versions:** The main examples use Spring Security 6.x, Spring Boot 3.x, JUnit 5, and `spring-security-test`. With Spring Security 7.x, the `@EnableMethodSecurity` principle and `@PreAuthorize` expressions still apply, though Spring Boot test auto-configuration imports may differ when using Boot 4.x. For legacy Spring Security 5.x applications, check the available APIs before applying the example configurations.

## 2. What Does `@PreAuthorize` Actually Evaluate?

`@PreAuthorize` is an annotation declaring a condition **that must be true before the method body executes**. When a Spring-managed bean is invoked through the method-security interceptor mechanism, Spring Security evaluates the expression before allowing the method to run.

~~~mermaid
flowchart TD
    A["Controller / another bean / test"] --> B["Spring proxy of service"]
    B --> C["Method-security interceptor"]
    C --> D["Read Authentication and method parameters"]
    D --> E{"Does @PreAuthorize SpEL return true?"}
    E -- "True" --> F["Execute business method"]
    E -- "False" --> G["Deny access: AccessDeniedException"]
~~~

Example:

~~~java
@PreAuthorize("hasAuthority('document:read')")
public String summary() {
    return "DOCUMENT-SUMMARY";
}
~~~

This condition checks whether the current `Authentication`'s `GrantedAuthority` collection contains the exact string `document:read`. It **does not automatically check** which document is being accessed unless the expression also inspects parameters or object scope.

The condition is only evaluated if method security is enabled and the call passes through a bean to which Spring has applied the interceptor. Calling `new DocumentService()` or making an internal `this.securedMethod()` call within the same target can bypass the proxy in normal AOP mode. Therefore, the tests below always inject the bean from the Spring application context.

## 3. Distinguishing Roles and Authorities

In Spring Security, `Authentication` holds a collection of `GrantedAuthority` instances, such as `ROLE_ADMIN`, `document:read`, or `SCOPE_documents.read`. **A role is typically a convention on top of an authority**, not an independent permission type that `@PreAuthorize` looks up from a database on its own.

| Expression | Authority checked by default | Illustrative `@WithMockUser` |
|---|---|---|
| `hasRole('ADMIN')` | `ROLE_ADMIN` | `roles = "ADMIN"` |
| `hasAnyRole('ADMIN', 'AUDITOR')` | `ROLE_ADMIN` **or** `ROLE_AUDITOR` | `roles = "AUDITOR"` |
| `hasAuthority('document:read')` | `document:read`, exact match | `authorities = "document:read"` |
| `hasAnyAuthority('document:read', 'document:write')` | Either of the two exact authority strings | `authorities = "document:write"` |
| `hasAuthority('SCOPE_documents.read')` | `SCOPE_documents.read` | `authorities = "SCOPE_documents.read"` |

Example of two different policies:

~~~java
@PreAuthorize("hasRole('ADMIN')")
public String deleteDocument(String id) {
    return "DELETED-" + id;
}

@PreAuthorize("hasAuthority('document:read')")
public String readSummary() {
    return "DOCUMENT-SUMMARY";
}
~~~

Common points of confusion:

- `@WithMockUser(roles = "ADMIN")` grants `ROLE_ADMIN` by default. Do not write `roles = "ROLE_ADMIN"` trying to add the prefix manually.
- `hasAuthority('ADMIN')` **is not equivalent** to `hasRole('ADMIN')` when the user's authority is `ROLE_ADMIN`.
- `hasAuthority('document:read')` does not automatically accept `ROLE_ADMIN`. If administrators must also be able to read, grant the appropriate authority or write an explicitly designed policy.
- If you want to mock both `ROLE_ADMIN` and `document:read` simultaneously, use `@WithMockUser(authorities = {"ROLE_ADMIN", "document:read"})`; the `roles` and `authorities` attributes of `@WithMockUser` cannot both have non-empty values at the same time.
- A JWT resource server typically converts `scope`/`scp` claims into authorities prefixed with `SCOPE_`, such as `SCOPE_documents.read`, via the default converter. With a custom converter, the actual authorities may differ. Tests must reflect the conversion in use.

**Advanced configuration note:** The default `ROLE_` prefix can be customized, so the table above describes the common default configuration; check `GrantedAuthorityDefaults` or any role prefix configuration if your project customizes it.

## 4. Using Method Parameters in SpEL

`@PreAuthorize` can read parameters by name, such as `#documentId`, and can access `authentication`, `principal`, or invoke another Spring bean inside the expression.

~~~java
@PreAuthorize("hasAuthority('document:read') and #documentId != null")
public String read(String documentId) {
    return "DOCUMENT-" + documentId;
}
~~~

The expression above only checks that the caller has read permission and `documentId` is non-null. It **does not yet prove the user is allowed to view that document**. In particular, it is unsafe to blindly trust an `ownerId`, `tenantId`, or username passed by the client:

~~~java
// NOT sufficient to verify ownership if ownerName is chosen by the client.
@PreAuthorize("#ownerName == authentication.name")
public String readClaimedDocument(String documentId, String ownerName) {
    return "DOCUMENT-" + documentId;
}
~~~

A client can pass an `ownerName` matching their own account while passing a `documentId` belonging to someone else. To enforce ownership, the policy must look up the owner from a **trusted server-side data source** using `documentId`.

### Where Does Spring Find Parameter Names?

To evaluate `#documentId`, Spring Security must know the argument's name. Common approaches:

- Use Spring Security's `@P("documentId")` to declare the parameter name explicitly.
- Compile Java with the `-parameters` flag so parameter names are present in bytecode metadata.
- Use a parameter-name resolution mechanism supported by Spring Security in the project, such as compatible `@Param` annotations.

~~~java
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize("hasAuthority('document:read') and #documentId != null")
public String read(@P("documentId") String documentId) {
    return "DOCUMENT-" + documentId;
}
~~~

In method expressions you can also reference arguments positionally via `#p0` or `#a0` when appropriate. However, meaningful names and `@P` usually make code much easier to read, especially when a method accepts multiple parameters. If `#documentId` unexpectedly evaluates to `null` or an expression fails to evaluate properly after a build, check `-parameters` and parameter-name annotations before changing test data.

Several combined expressions:

~~~java
// Both conditions required.
@PreAuthorize("hasRole('ADMIN') and hasAuthority('document:delete')")

// Only one of the two permissions required.
@PreAuthorize("hasRole('ADMIN') or hasAuthority('document:read')")

// Rely on the answer returned by a policy bean.
@PreAuthorize("@documentAccess.canRead(authentication, #documentId)")
~~~

`and`/`or` conditions must accurately reflect business rules. Do not use `or` in a way that accidentally lets a broad role bypass ownership checks unless that is genuinely intended. When logic is complex or requires database access, move it into a policy bean that can be tested independently.

## 5. Building a Self-Contained Servlet Example: Role + Authority + Document Ownership

### 5.1. Dependencies and Enabling Method Security

A Spring Boot Servlet project needs the web starter, security starter, JUnit test starter, and `spring-security-test`. Maven example using the Spring Boot BOM:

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

Do not specify a separate `spring-security-test` version if the BOM already manages Spring Security modules. Enable method security in a configuration class loaded by Spring:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

`@EnableMethodSecurity` enables `@PreAuthorize` support by default in modern Spring Security. This differs from `@EnableGlobalMethodSecurity(prePostEnabled = true)` used in older Spring Security projects. There is no need to enable `securedEnabled` or `jsr250Enabled` just to use `@PreAuthorize`.

### 5.2. Policy Bean Looking Up Ownership Server-Side

To keep the exercise database-independent, we use a `Map` holding simulated **server-side** data. This is fixed mock data for the lesson; a real application must replace the `Map` with a repository that performs appropriate tenant/permission checks.

~~~java
// DocumentAccess.java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("documentAccess")
public class DocumentAccess {

    private final Map<String, String> ownerById =
        Map.of("doc-1", "alice", "doc-2", "bob");

    public boolean canRead(Authentication authentication, String documentId) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }
        String owner = ownerById.get(documentId);
        return owner != null && owner.equals(authentication.getName());
    }
}
~~~

If `documentId` does not exist, `owner` is `null` and the policy denies access; avoid returning `true` by default for unknown values. The `Map` merely illustrates the logic and is not a production authorization model. With a real repository, consider tenant boundaries, document state, and missing-record handling.

### 5.3. Service Containing Three Policies

~~~java
// DocumentService.java
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class DocumentService {

    @PreAuthorize("hasRole('ADMIN')")
    public String delete(String documentId) {
        return "DELETED-" + documentId;
    }

    @PreAuthorize("hasAuthority('document:read')")
    public String summary() {
        return "DOCUMENT-SUMMARY";
    }

    @PreAuthorize(
        "hasAuthority('document:read') and " +
        "@documentAccess.canRead(authentication, #documentId)"
    )
    public String readOwn(@P("documentId") String documentId) {
        return "DOCUMENT-" + documentId;
    }
}
~~~

For `readOwn`, there are **two gates**: the caller must hold the `document:read` authority, and `documentId` must belong to the current `Authentication` user. `@P` lets the expression resolve the parameter name without relying on compiler flags.

In a real application, `@PreAuthorize` should be placed on public methods of **a Spring bean called through a proxy**. This logic only illustrates access control; a real implementation should include repositories, actual read/delete logic, tests proving no execution occurs upon denial, and proper error handling.

## 6. Testing the Service Directly with `@WithMockUser`

This test is crucial because it isolates the `@PreAuthorize` outcome from whether an HTTP filter blocks the request before reaching the service. `@SpringBootTest` loads the Spring context; the test injects `DocumentService` instead of instantiating it with `new`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class DocumentMethodSecurityTest {

    @Autowired
    DocumentService documents;

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminRoleCanDelete() {
        assertEquals("DELETED-doc-1", documents.delete("doc-1"));
    }

    @Test
    @WithMockUser(roles = "USER")
    void userRoleCannotDelete() {
        assertThrows(AccessDeniedException.class,
            () -> documents.delete("doc-1"));
    }

    @Test
    @WithMockUser(authorities = "document:read")
    void matchingAuthorityCanReadSummary() {
        assertEquals("DOCUMENT-SUMMARY", documents.summary());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminRoleAloneDoesNotGrantCustomReadAuthority() {
        assertThrows(AccessDeniedException.class,
            () -> documents.summary());
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void ownerWithReadAuthorityCanRead() {
        assertEquals("DOCUMENT-doc-1", documents.readOwn("doc-1"));
    }

    @Test
    @WithMockUser(username = "bob", authorities = "document:read")
    void anotherUserWithSameAuthorityCannotReadAliceDocument() {
        assertThrows(AccessDeniedException.class,
            () -> documents.readOwn("doc-1"));
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void ownerCannotReadOtherOwnersDocument() {
        assertThrows(AccessDeniedException.class,
            () -> documents.readOwn("doc-2"));
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:write")
    void ownerWithoutReadAuthorityCannotRead() {
        assertThrows(AccessDeniedException.class,
            () -> documents.readOwn("doc-1"));
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void unknownDocumentIsNotAuthorized() {
        assertThrows(AccessDeniedException.class,
            () -> documents.readOwn("missing-doc"));
    }

    @Test
    @WithAnonymousUser
    void anonymousCallerCannotReadSummary() {
        assertThrows(AccessDeniedException.class,
            () -> documents.summary());
    }
}
~~~

These tests exercise **independent axes of authorization**. For instance, the same Alice with `document:read` succeeds on `readOwn("doc-1")` but is denied on `readOwn("doc-2")`. This catches expression bugs that only check the authority and ignore `documentId`.

Watch out for `@WithMockUser` defaults: if `username` is omitted, the default username is usually `"user"`. In our ownership example where owners are `alice`/`bob`, a test missing `username` will be denied even with the right authority, leading to wrong conclusions about the policy.

**With `@PreAuthorize`**, a denied call normally throws `AccessDeniedException` (or an appropriate subclass) before business logic executes. At the Java method layer there is no HTTP 401/403 status. If a test does not load the real Spring bean or bypasses the interceptor, an unauthorized test can dangerously pass. When you need to verify side effects, use a fake repository or spy on a downstream dependency to prove no write occurred after denial.

### Decision Case Comparison Table

| Principal | GrantedAuthority | Method call | Outcome |
|---|---|---|---|
| `admin` | `ROLE_ADMIN` | `delete("doc-1")` | Allowed |
| `alice` | `ROLE_USER` | `delete("doc-1")` | Denied |
| `alice` | `document:read` | `summary()` | Allowed |
| `admin` | `ROLE_ADMIN` | `summary()` | Denied due to missing `document:read` |
| `alice` | `document:read` | `readOwn("doc-1")` | Allowed |
| `alice` | `document:read` | `readOwn("doc-2")` | Denied due to wrong owner |
| `bob` | `document:read` | `readOwn("doc-1")` | Denied due to wrong owner |
| `alice` | `document:write` | `readOwn("doc-1")` | Denied due to missing `document:read` |

Tests that only verify allowed outcomes are insufficient: if `@EnableMethodSecurity` is forgotten, many "happy path" tests still stay green. Always keep at least one negative test at the method layer, ideally including both wrong-authority and right-authority/wrong-document cases.

## 7. MockMvc: Verifying `@PreAuthorize` Over HTTP Servlet

To route from HTTP to the service, create a controller injecting `DocumentService`:

~~~java
// DocumentController.java
import org.springframework.web.bind.annotation.DeleteMapping;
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

    @GetMapping("/summary")
    public String summary() {
        return documents.summary();
    }

    @GetMapping("/{id}")
    public String read(@PathVariable String id) {
        return documents.readOwn(id);
    }

    @DeleteMapping("/{id}")
    public String delete(@PathVariable String id) {
        return documents.delete(id);
    }
}
~~~

The HTTP configuration below **intentionally lets requests enter the controller so method security can be observed**. HTTP Basic provides a clear entry point for unauthenticated callers. In a real system, define HTTP policies to fit your needs and do not use global `permitAll()` as a safe default.

~~~java
// DemoHttpSecurityConfig.java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DemoHttpSecurityConfig {

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

HTTP tests with Spring Boot 3.x:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentHttpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void aliceCanReadHerDocument() throws Exception {
        mvc.perform(get("/documents/doc-1")
                .with(user("alice").authorities(
                    new SimpleGrantedAuthority("document:read"))))
            .andExpect(status().isOk())
            .andExpect(content().string("DOCUMENT-doc-1"));
    }

    @Test
    void aliceCannotReadBobsDocument() throws Exception {
        mvc.perform(get("/documents/doc-2")
                .with(user("alice").authorities(
                    new SimpleGrantedAuthority("document:read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void aliceWithoutReadAuthorityGets403() throws Exception {
        mvc.perform(get("/documents/doc-1")
                .with(user("alice").authorities(
                    new SimpleGrantedAuthority("document:write"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void unauthenticatedCallerGets401WithBasic() throws Exception {
        mvc.perform(get("/documents/summary"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void adminCanDeleteWhenCsrfIsPresent() throws Exception {
        mvc.perform(delete("/documents/doc-1")
                .with(csrf())
                .with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("DELETED-doc-1"));
    }

    @Test
    void ordinaryUserCannotDeleteEvenWithCsrf() throws Exception {
        mvc.perform(delete("/documents/doc-1")
                .with(csrf())
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }
}
~~~

**Why 401, 403, and 200?** With the exact HTTP Basic filter chain in this example, an unauthenticated caller is blocked at the method and the HTTP entry point translates it to 401; an authenticated caller lacking permission receives 403; a qualified caller receives 200. HTTP results can differ if the application uses form login (e.g., redirect), Bearer authentication, custom exception handling, or URL rules blocking requests before reaching the method.

For `DELETE`, omitting `csrf()` causes Servlet's CSRF filter to return 403 before `@PreAuthorize` is ever evaluated; such a test does not prove delete authorization is configured properly. Similarly, if `@WebMvcTest` replaces the service with a mock, the controller's 200/403 responses do not test the real policy. Use `@SpringBootTest` with the real service bean for this scenario. When building `MockMvc` manually from `WebApplicationContext`, integrate `.apply(springSecurity())` to include the security filter chain in tests.

## 8. Mock JWT and OAuth2/OIDC: Authorities Must Match the Policy

In a Servlet resource server, `spring-security-test` provides the `jwt()` request post-processor to simulate `Authentication` based on a `Jwt`. When the real application uses a converter that turns scopes into `SCOPE_documents.read`, the policy should check the exact authority produced by the converter:

~~~java
@PreAuthorize("hasAuthority('SCOPE_documents.read')")
public String readByScope() {
    return "SCOPE-READ";
}
~~~

In MockMvc, you can use:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

// Inside a MockMvc test on an endpoint calling readByScope():
mvc.perform(get("/documents/scope")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_documents.read"))))
    .andExpect(status().isOk());
~~~

The final snippet assumes a `/documents/scope` endpoint that actually invokes `readByScope()`; add that endpoint to the controller if you want to run it. It uses a **separate scope-based policy**, not replacing the `document:read` policy on `readOwn`. If a test needs to hit `readOwn` as-is, you can pass `jwt().authorities(new SimpleGrantedAuthority("document:read"))`, though in that case you are mocking that custom authority directly and not exercising a real scope converter.

For OAuth2 Login or OIDC Login, Spring Security Test provides `oauth2Login()` and `oidcLogin()` on MockMvc, and `mockOAuth2Login()` and `mockOidcLogin()` on WebFlux. These helpers establish mock logged-in states to test authorization, but **do not verify** JWT signatures, issuer, audience, redirect/code exchange flows, or a real identity provider. To prove claims and scopes convert into the expected authorities, write separate tests for your converter/decoder or integration tests matching your active authentication setup.

## 9. WebFlux: `@PreAuthorize` on Publishers and `WebTestClient`

WebFlux uses `@EnableReactiveMethodSecurity`, with the security context propagated through Reactor Context. Protected methods usually return a `Publisher` such as `Mono` or `Flux`, and tests must subscribe to observe the decision.

Example of a **separate WebFlux application** (using `spring-boot-starter-webflux` instead of `spring-boot-starter-web`):

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;

@Configuration
@EnableReactiveMethodSecurity
public class ReactiveSecurityConfig {
}
~~~

Minimal Reactive service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveDocumentService {

    @PreAuthorize("hasAuthority('document:read')")
    public Mono<String> summary() {
        return Mono.just("DOCUMENT-SUMMARY");
    }
}
~~~

Reactive controller injecting the real bean:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveDocumentController {

    private final ReactiveDocumentService documents;

    public ReactiveDocumentController(ReactiveDocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/reactive/documents/summary")
    public Mono<String> summary() {
        return documents.summary();
    }
}
~~~

To isolate method authorization, WebFlux HTTP security can be configured (for exercise purposes) to let requests reach the controller:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class DemoReactiveHttpConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(ex -> ex.anyExchange().permitAll())
            .build();
    }
}
~~~

`WebTestClient` test with `spring-security-test`:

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
class ReactiveDocumentHttpSecurityTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void init() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void readerIsAllowed() {
        client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("document:read")))
            .get().uri("/reactive/documents/summary")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("DOCUMENT-SUMMARY");
    }

    @Test
    void writerWithoutReadPermissionIsDenied() {
        client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("document:write")))
            .get().uri("/reactive/documents/summary")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

This test relies on a WebFlux application context actually loading `ReactiveSecurityConfig`, `DemoReactiveHttpConfig`, the service, and the controller above. If a project includes both Servlet and WebFlux dependencies, verify which web application type Spring Boot starts. Direct unit/integration tests for a `Mono`-returning method can use `StepVerifier` to subscribe and assert errors or values within the Reactor Context populated by test security. Simply creating a `Mono` without subscribing is not enough to conclude `@PreAuthorize` worked.

For **method parameters in Reactive**, you still need properly named `#documentId` or `@P`; if the policy performs asynchronous data lookups, design a Reactive-compatible authorization policy rather than calling blocking repositories directly on Reactor processing threads. Tests must cover right authority/wrong authority as well as same authority with different `documentId` values, just like Servlet.

## 10. Debugging Expressions and Misleading Tests

| Symptom | Possible cause | How to verify |
|---|---|---|
| `@PreAuthorize` is present, yet the method always runs | `@EnableMethodSecurity` not enabled, bean not Spring-managed, or self-invocation bypasses proxy | Inject bean from context, invoke via real path, and include negative tests. |
| `@WithMockUser(roles = "ADMIN")` is denied by `hasAuthority('ADMIN')` | Granted authority is `ROLE_ADMIN` | Use `hasRole('ADMIN')` or check the exact `ROLE_ADMIN` authority. |
| User with `document:read` still cannot read `doc-1` | Default test username is `"user"`, while the owner is `alice` | Set `username = "alice"` and verify the data policy. |
| Ownership check does not vary when `documentId` changes | Expression ignores the parameter or trusts a client-supplied `ownerName` | Test the same user/authority against both `doc-1` and `doc-2`. |
| `#documentId` is null or expression fails | Parameter names not retained in bytecode, typo in name, or missing `@P` | Add `@P("documentId")` or enable `-parameters`. |
| HTTP test returns 403 even when the method allows access | URL rule or CSRF filter blocks before entering the service | Inspect the filter chain, send `csrf()` when appropriate, and test the service directly. |
| HTTP test returns 302 instead of 401 | HTTP entry point configures form login | Check configuration; 401 depends on HTTP Basic/Bearer and handler setup. |
| Tests still pass with 200 even after removing `@EnableMethodSecurity` | Happy-path tests do not prove the interceptor ran | Add wrong-authority and wrong-ownership tests at the service layer. |
| `jwt()` grants `SCOPE_documents.read` while policy demands `document:read` | Authority conventions mismatch | Align converter/policy or mock the authority matching the test objective. |
| `@WebMvcTest` stays green even though the service lacks security | Real service replaced by a mock in the slice test | Use a Spring context that loads the service bean with method security. |
| WebFlux test shows no authorization error | `Mono` was not subscribed to, or Reactive `SecurityContext` was not propagated properly | Use `WebTestClient` with `springSecurity()`/`mockUser()`, or `StepVerifier` with the right reactive context. |

**Do not rely solely on HTTP 403 to conclude method security is working.** URL filters, CSRF, handlers, or validation can produce errors before the method interceptor ever runs. Your evidence should include both direct tests on the real bean and HTTP request tests through the real controller.

## 11. Practice Exercises

1. Set up `@EnableMethodSecurity`, `DocumentService`, and `DocumentAccess`. Write tests confirming `ROLE_ADMIN` can delete while `ROLE_USER` is denied. Try replacing `hasRole('ADMIN')` with `hasAuthority('ADMIN')` and explain why the result differs.
2. On `summary()`, test `@WithMockUser(authorities = "document:read")` and `@WithMockUser(roles = "ADMIN")`; explain the difference between a role and an authority.
3. On `readOwn(documentId)`, test with Alice and the `document:read` authority. Prove `doc-1` succeeds while `doc-2` is denied. Then switch Alice to Bob while keeping `documentId` unchanged and verify the outcome.
4. Remove `@P("documentId")` and compile with and without `-parameters` in an experimental branch to observe how the expression resolves parameter names; restore the configuration once you understand the behavior.
5. Write MockMvc tests for 200/403/401 under the HTTP Basic configuration. For `DELETE`, send a valid `csrf()` token to isolate the `@PreAuthorize` decision.
6. On WebFlux, use `@EnableReactiveMethodSecurity`, `ReactiveDocumentService`, and `WebTestClient` to compare `document:read` against `document:write`. Extend the policy with `documentId` and also test the same authority against two documents with different owners.
7. On an endpoint using JWT/OIDC, mock authorities with `spring-security-test` helpers, then test your project's actual converter or token validation separately.

**Completion criteria:** Tests must prove that roles, authorities, and parameters are evaluated accurately on the **real Spring bean**; both qualified calls and calls lacking permission or object ownership must be verified. When HTTP is involved, responses must reflect the application's actual filter chain without masking whether `@PreAuthorize` truly executed.
