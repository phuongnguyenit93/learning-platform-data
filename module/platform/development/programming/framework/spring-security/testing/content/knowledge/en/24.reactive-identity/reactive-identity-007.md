# Reactive Authorization by Path, HTTP Method, and Resource Owner

An authenticated request is not necessarily allowed to access all data. In a document management API, Alice can read her own document but must be denied when reading Bob's document. Updating may also require an editor role. To test this policy properly, combine **path**, **HTTP method**, **authorities**, and **owner information retrieved from a trusted data source**.

This lesson belongs to the **Reactive Identity** chapter of the **SPRING_SECURITY_TESTING** module. Learners will verify real HTTP protection using `spring-security-test` and `WebTestClient` on Spring WebFlux, while distinguishing mocked identity testing via `mockUser()`, `@WithMockUser`, and `mockJwt()` from testing real HTTP Basic or Bearer authentication. The lesson also distinguishes HTTP method rules in `SecurityWebFilterChain` from Java method security with `@PreAuthorize`.

## 1. Define the Authorization Policy Before Writing Tests

Suppose the API has two server-managed documents:

| Document | Owner | Path |
| --- | --- | --- |
| `doc-1` | `alice` | `/api/documents/doc-1` |
| `doc-2` | `bob` | `/api/documents/doc-2` |

Policy:

1. `GET /api/documents/{id}`: authenticated principal **and** owner.
2. `PUT /api/documents/{id}`: authenticated principal, has `ROLE_EDITOR` **and** owner.
3. `GET /api/health`: public.
4. Other requests: denied by default.

Initial expectation matrix:

| Request | Identity / Permission | Expectation |
| --- | --- | --- |
| GET doc-1 | Alice, USER | `200` |
| GET doc-1 | Bob, USER | `403` |
| GET doc-1 | Unauthenticated | Usually `401` |
| PUT doc-1 | Alice, USER + EDITOR | `200` |
| PUT doc-1 | Alice, USER | `403` |
| PUT doc-1 | Bob, EDITOR | `403` |
| DELETE doc-1 | Alice, EDITOR | Denied because there is no rule for DELETE |
| GET health | Anonymous | `200` |

`401 Unauthorized` usually indicates an unauthenticated request; `403 Forbidden` usually occurs when the principal is authenticated but lacks permission. The final result also depends on the application's `ServerAuthenticationEntryPoint` and `ServerAccessDeniedHandler`. The example below enables HTTP Basic and disables form login so API responses are easy to compare.

Role conditions and ownership solve two different problems. `ROLE_EDITOR` permits a group of operations, whereas the document having `ownerId = alice` specifies **which record** the operation is allowed on. Never use an `ownerId` field sent by the client in the request body as the source of ownership verification.

## 2. Authentication in Reactor Context

Spring Security Reactive places `SecurityContext` into **Reactor Context**. A reactive chain can switch threads and continue on another scheduler, so you cannot rely on a homemade `ThreadLocal` to obtain identity. You can read the current authentication with:

~~~java
Mono<String> currentUserName() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .filter(Authentication::isAuthenticated)
        .map(Authentication::getName);
}
~~~

`ReactiveSecurityContextHolder.getContext()` returns `Mono<SecurityContext>`. In a flow without a security context, the publisher may complete empty. A real service must handle the missing-principal case; it should not default to a privileged user.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["SecurityWebFilterChain"]
    B --> C{"Path + HTTP method matcher"}
    C -->|Document GET/PUT| D["Authentication from Reactive Context"]
    C -->|Health| E["permitAll"]
    C -->|No matching rule| X["denyAll"]
    D --> F{"Authenticated and sufficient authority?"}
    F -->|No| Y["401 or 403"]
    F -->|Yes| G["Reactive ownership lookup by documentId"]
    G --> H{"Principal matches owner?"}
    H -->|No| Z["403: not owner"]
    H -->|Yes| I["Controller and service handle request"]
~~~

The diagram depicts the example logic; in a real system, security filters may also apply CSRF, CORS, exception translation, and other authentication mechanisms before invoking the controller. Inspect filters that can affect results separately.

## 3. Configuring SecurityWebFilterChain by Path and HTTP Method

With Spring Boot WebFlux, typical dependencies are:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("io.projectreactor:reactor-test")
}
~~~

The example uses HTTP Basic and in-memory users to focus on authorization mechanics. `{noop}` is only for demos/tests; do not use it to store production passwords.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ReactiveDocumentSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http, DocumentOwnership ownership) {

        var readOwn = new DocumentOwnerAuthorizationManager(ownership, null);
        var updateOwn = new DocumentOwnerAuthorizationManager(
            ownership, "ROLE_EDITOR");

        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/documents/{id}")
                    .access(readOwn)
                .pathMatchers(HttpMethod.PUT, "/api/documents/{id}")
                    .access(updateOwn)
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .build();
    }

    @Bean
    MapReactiveUserDetailsService userDetailsService() {
        UserDetails alice = User.withUsername("alice")
            .password("{noop}secret")
            .roles("USER", "EDITOR")
            .build();
        UserDetails bob = User.withUsername("bob")
            .password("{noop}secret")
            .roles("USER")
            .build();
        return new MapReactiveUserDetailsService(alice, bob);
    }
}
~~~

`pathMatchers(HttpMethod.GET, ...)` and `pathMatchers(HttpMethod.PUT, ...)` can route the same URL to **two different authorization decisions**. Do not place a broad matcher `/api/documents/**` with `authenticated()` before these two rules; the first matching rule can terminate selection, causing the owner check to be skipped. The `anyExchange().denyAll()` rule blocks unhandled paths/methods.

In this example, CSRF remains enabled by default. When testing PUT/DELETE, send a valid CSRF token so a `403` caused by CSRF does not mask the owner authorization result. If a production API is designed statelessly to accept only Bearer tokens and deliberately disables CSRF, reflect that exact configuration in tests.

## 4. Reactive Data-Based Ownership Lookup

Define the document store contract:

~~~java
import reactor.core.publisher.Mono;

interface DocumentOwnership {
    Mono<Boolean> isOwner(String documentId, String principalName);
}
~~~

To keep the example database-independent, we use a fixed owner table:

~~~java
import java.util.Map;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
class InMemoryDocumentOwnership implements DocumentOwnership {
    private final Map<String, String> owners = Map.of(
        "doc-1", "alice",
        "doc-2", "bob");

    @Override
    public Mono<Boolean> isOwner(
            String documentId, String principalName) {
        return Mono.just(principalName.equals(owners.get(documentId)));
    }
}
~~~

In a real system, the query must read the owner from a trusted database, such as Reactive MongoDB or R2DBC. Never use an arbitrary `X-Owner` HTTP header or request payload as proof of ownership. Using `Mono<Boolean>` allows composing the query into the non-blocking authorization path.

A `ReactiveAuthorizationManager<AuthorizationContext>` receives the reactive authentication and the `id` path variable from the matcher:

~~~java
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.authorization.AuthorizationResult;
import org.springframework.security.authorization.ReactiveAuthorizationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.server.authorization.AuthorizationContext;
import reactor.core.publisher.Mono;

final class DocumentOwnerAuthorizationManager
        implements ReactiveAuthorizationManager<AuthorizationContext> {

    private final DocumentOwnership ownership;
    private final String requiredAuthority;

    DocumentOwnerAuthorizationManager(
            DocumentOwnership ownership, String requiredAuthority) {
        this.ownership = ownership;
        this.requiredAuthority = requiredAuthority;
    }

    @Override
    public Mono<AuthorizationResult> authorize(
            Mono<Authentication> authentication,
            AuthorizationContext context) {

        Object rawId = context.getVariables().get("id");
        if (!(rawId instanceof String id) || id.isBlank()) {
            return Mono.just(new AuthorizationDecision(false));
        }

        return authentication
            .filter(auth -> auth.isAuthenticated()
                && !(auth instanceof AnonymousAuthenticationToken))
            .filter(this::hasAuthority)
            .flatMap(auth -> ownership.isOwner(id, auth.getName()))
            .map(allowed -> (AuthorizationResult)
                new AuthorizationDecision(allowed))
            .defaultIfEmpty(new AuthorizationDecision(false));
    }

    private boolean hasAuthority(Authentication auth) {
        if (requiredAuthority == null) {
            return true;
        }
        return auth.getAuthorities().stream()
            .anyMatch(a -> requiredAuthority.equals(a.getAuthority()));
    }
}
~~~

`AuthorizationContext.getVariables()` retrieves the `id` variable from the path matcher declaring `{id}`; this map holds `Object` values so verify the type before using it. If the matcher does not produce this variable, the manager denies by default. If `ownership.isOwner(...)` returns `Mono.empty()`, `defaultIfEmpty(false)` also denies. If the database emits an error, never convert that error to `true`: exceptions must be handled according to the application's safety policy. The example uses the Spring Security **6.4+** `authorize(...)` API, including the 7.x line; in some older 6.x releases, `ReactiveAuthorizationManager` only provided `check(...)` returning `Mono<AuthorizationDecision>`.

Note that `AnonymousAuthenticationToken` can technically report `isAuthenticated() == true`; therefore, do not rely solely on a call to `isAuthenticated()` to identify a real user. The example also checks the anonymous token type.

A pure `hasRole("EDITOR")` check would allow Bob to edit Alice's document if Bob is also an editor. A pure owner check without checking the role would allow Alice to edit data even if she only had read access. The manager above combines both conditions for `PUT` and applies only ownership for `GET`.

### Tenant-Based Permission Boundaries

When an application supports multi-tenancy, comparing the `username` string may be insufficient. Two different tenants might both have a user named Alice; consider **tenant ID**, **immutable principal ID**, and server-managed **document ID** together. Client-supplied `tenantId` or `ownerId` values should only be treated as lookup inputs after authentication, never as self-asserted access grants.

## 5. Controller and Authorization on Java Methods

The example controller keeps handling logic simple; HTTP access is already restricted in `SecurityWebFilterChain`. For write operations, the controller delegates to a separate Spring service:

~~~java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api")
class DocumentController {
    private final DocumentWriteService writeService;

    DocumentController(DocumentWriteService writeService) {
        this.writeService = writeService;
    }

    @GetMapping("/health")
    Mono<Map<String, String>> health() {
        return Mono.just(Map.of("status", "ok"));
    }

    @GetMapping("/documents/{id}")
    Mono<Map<String, String>> read(@PathVariable String id) {
        return Mono.just(Map.of("id", id, "action", "read"));
    }

    @PutMapping("/documents/{id}")
    Mono<Map<String, String>> update(@PathVariable String id) {
        return writeService.update(id)
            .map(result -> Map.of("id", id, "result", result));
    }
}
~~~

Method security is enabled by `@EnableReactiveMethodSecurity` in the section 3 configuration:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class DocumentWriteService {
    @PreAuthorize("hasRole('EDITOR')")
    public Mono<String> update(String documentId) {
        return Mono.just("updated:" + documentId);
    }
}
~~~

| Component | Condition Checked |
| --- | --- |
| HTTP GET + path matcher | Authentication and document ownership |
| HTTP PUT + path matcher | Authentication, `ROLE_EDITOR`, and ownership |
| `@PreAuthorize` on Java method | `ROLE_EDITOR` when invoking the service through the Spring proxy |

**HTTP methods** like GET/PUT are request attributes, whereas **Java method security** applies to bean invocations. A call from another service can bypass HTTP matchers, so never assume `@PreAuthorize("hasRole('EDITOR')")` suffices to protect ownership. If a service has multiple entry points, enforce owner checks directly in the service or in the database update statement.

Only methods invoked through a bean/proxy with the security interceptor attached have annotations enforced. For example, `new DocumentWriteService()` or an internal self-invocation on the same object can bypass the proxy check. `Mono`/`Flux` must also preserve the proper Reactor Context at subscription time so method security can read the authentication.

An owner check in the service can be written reactively:

~~~java
Mono<String> checkOwned(
        String documentId, Authentication authentication,
        DocumentOwnership ownership) {
    return ownership.isOwner(documentId, authentication.getName())
        .flatMap(allowed -> allowed
            ? Mono.just("allowed:" + documentId)
            : Mono.error(new AccessDeniedException("Not document owner")));
}
~~~

This snippet illustrates the authorization decision without performing a real write. When writing to the database, consider conditional updates including the owner or appropriate transactions to prevent ownership from changing between the check and the write.

## 6. WebTestClient: Allowed and Denied Cases

With `WebTestClient` having Spring Security test support, `mockUser()` sets a mocked authentication on the test request. The following example uses the WebFlux application with the beans from sections 3–5:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = "spring.main.web-application-type=reactive"
)
@AutoConfigureWebTestClient
class DocumentAuthorizationWebTestClientTest {

    @Autowired
    WebTestClient client;

    @Test
    void healthAllowsAnonymous() {
        client.get().uri("/api/health")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.status").isEqualTo("ok");
    }

    @Test
    void aliceCanReadHerDocument() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .get().uri("/api/documents/doc-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.id").isEqualTo("doc-1");
    }

    @Test
    void bobCannotReadAlicesDocument() {
        client.mutateWith(mockUser("bob").roles("USER"))
            .get().uri("/api/documents/doc-1")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void anonymousCannotReadProtectedDocument() {
        client.get().uri("/api/documents/doc-1")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void ownerWithEditorRoleCanUpdate() {
        client.mutateWith(mockUser("alice").roles("USER", "EDITOR"))
            .mutateWith(csrf())
            .put().uri("/api/documents/doc-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.result").isEqualTo("updated:doc-1");
    }

    @Test
    void ownerWithoutEditorRoleCannotUpdate() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .mutateWith(csrf())
            .put().uri("/api/documents/doc-1")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void editorCannotUpdateSomeoneElsesDocument() {
        client.mutateWith(mockUser("bob").roles("USER", "EDITOR"))
            .mutateWith(csrf())
            .put().uri("/api/documents/doc-1")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void deletionDoesNotInheritPutPermission() {
        client.mutateWith(mockUser("alice").roles("USER", "EDITOR"))
            .mutateWith(csrf())
            .delete().uri("/api/documents/doc-1")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

`mockUser("alice")` and `mockUser("bob")` help verify authorization **without validating real passwords**. Alice reading `doc-1` is the positive control; Bob reading `doc-1` is the negative control for ownership. The PUT cases separate owner from `ROLE_EDITOR`.

`csrf()` is present because the sample configuration does not disable CSRF. Without a CSRF token, a PUT request may receive `403` before ownership is checked. A test omitting CSRF could fail for the wrong reason or pass while owner logic is broken. A stateless JWT Bearer-only API might choose a different CSRF configuration; in that case, tests must match the real `SecurityWebFilterChain`.

| User | HTTP Method | Document | Permissions | Expected Result |
| --- | --- | --- | --- | --- |
| Alice | GET | doc-1 | USER | `200` |
| Alice | GET | doc-2 | USER | `403` |
| Bob | GET | doc-2 | USER | `200` |
| Anonymous | GET | doc-1 | — | `401` |
| Alice | PUT | doc-1 | USER + EDITOR | `200` |
| Alice | PUT | doc-1 | USER | `403` |
| Bob | PUT | doc-1 | USER + EDITOR | `403` |
| Bob | PUT | doc-2 | USER + EDITOR | `200` |
| Alice | DELETE | doc-1 | USER + EDITOR | `403` if security blocks before routing |

A route with no controller handler might return `405 Method Not Allowed` if the request reaches the routing layer; `denyAll` in the security chain can return `403` beforehand. Therefore, expectations must reflect the filter ordering and mappings of the application under test.

## 7. Using Basic Header to Verify Real Authentication

Tests with `mockUser()` bypass username/password verification. To observe the authentication filter and authorization operating together, send a real Basic header to WebFlux:

~~~java
@Test
void validBasicAuthenticationThenOwnerCheckSucceeds() {
    client.get()
        .uri("/api/documents/doc-1")
        .headers(h -> h.setBasicAuth("alice", "secret"))
        .exchange()
        .expectStatus().isOk();
}

@Test
void aCorrectPasswordDoesNotGrantAnotherUsersDocument() {
    client.get()
        .uri("/api/documents/doc-1")
        .headers(h -> h.setBasicAuth("bob", "secret"))
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void incorrectPasswordIsRejectedBeforeOwnerCheck() {
    client.get()
        .uri("/api/documents/doc-1")
        .headers(h -> h.setBasicAuth("alice", "wrong-password"))
        .exchange()
        .expectStatus().isUnauthorized();
}
~~~

These three methods belong in the `WebTestClient` test class from section 6. `setBasicAuth` creates the `Authorization: Basic ...` header; `MapReactiveUserDetailsService` in the section 3 configuration provides the users for Spring Security to verify passwords. The tests demonstrate:

- Correct password + right owner can return `200`.
- Correct password + wrong owner is denied permission, usually `403`.
- Wrong password is rejected **before** the owner check even has a valid principal.

Thus `401` from authentication differs from `403` from authorization. If the application uses JWT Bearer or opaque tokens, replace HTTP Basic with the corresponding Bearer Resource Server and test the decoder/introspector with real tokens when the goal is verifying authentication.

## 8. What Role Do Mocked JWT/OAuth2/OIDC Play?

`spring-security-test` provides `mockJwt()` for WebFlux Resource Servers, suitable for testing authorization with a specific subject and authorities:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;

// Example snippet for a test context with JWT Resource Server enabled.
WebTestClient aliceJwtClient = client.mutateWith(
    mockJwt()
        .jwt(jwt -> jwt.subject("alice"))
        .authorities(new SimpleGrantedAuthority("ROLE_EDITOR")));

aliceJwtClient.mutateWith(csrf())
    .put().uri("/api/documents/doc-1")
    .exchange()
    .expectStatus().isOk();
~~~

This JWT example requires an application **configured with Resource Server JWT** and the corresponding owner rules. Do not drop it directly onto an application configured only with HTTP Basic from section 3 and conclude that JWT was decoded. `mockJwt()` puts a mocked `JwtAuthenticationToken` into the test; it **does not send a signed JWT string via the Bearer header** and does not verify signatures with `ReactiveJwtDecoder`.

By Resource Server convention, `scope=documents.write` typically becomes authority `SCOPE_documents.write`, rather than **automatically turning into `ROLE_EDITOR`**. If business rules use roles, configure an appropriate converter or adjust rules to match the actual authorities. Mock tests must follow the same mapping rules that the application runs in production.

Similarly, `mockOAuth2Login()` or `mockOidcLogin()` provide authentication for tests when the user is already logged in via OAuth2/OIDC. They do not test authorization code, PKCE, ID token signatures, redirects, or a real IdP. For testing the real authentication flow, use HTTP requests through the corresponding security flow, independent of owner/role tests.

## 9. Testing Method Security with @WithMockUser and StepVerifier

When testing `@PreAuthorize` on `DocumentWriteService`, use the real Spring bean and a Reactive subscription:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;
import reactor.test.StepVerifier;

@SpringBootTest(properties = "spring.main.web-application-type=reactive")
class DocumentMethodSecurityTest {

    @Autowired
    DocumentWriteService writeService;

    @Test
    @WithMockUser(username = "alice", roles = "EDITOR")
    void editorCanInvokeSecuredMethod() {
        StepVerifier.create(writeService.update("doc-1"))
            .expectNext("updated:doc-1")
            .verifyComplete();
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void userCannotInvokeEditorMethod() {
        StepVerifier.create(writeService.update("doc-1"))
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
~~~

This test verifies **Java method security**, not URLs. `@WithMockUser` creates a security context for the test; Spring Security Test's Reactor Context support allows `@EnableReactiveMethodSecurity` to read the identity when the publisher is subscribed. If the pipeline moves to a subscription outside the context or detaches from the reactive chain, Reactor Context propagation must be checked.

An EDITOR user in the test above can still call `update("doc-2")` because the sample service only checks the role. This underscores the need to enforce ownership **directly in the service or data layer** if the method is used by multiple entry points.

## 10. Mistakes That Easily Give False Authorization Test Results

**Overly broad matchers or placing them before specific rules.** `/api/documents/**` requiring only `authenticated` can bypass the owner check if placed before `GET /api/documents/{id}`. Adding a test where Bob reads `doc-1` catches this.

**Trusting client-sent owner.** An `owner` field in the body or an `X-User` header can be forged. Read the owner from a server-controlled data store and compare against a trusted principal.

**Checking only the role.** Bob having EDITOR does not mean he can edit Alice's document. Tests must include a case with the right role yet wrong owner.

**Checking only the owner.** Alice owns `doc-1` yet may still lack EDITOR to edit it. Tests must include a case with the right owner yet wrong role.

**Using blocking I/O inside ReactiveAuthorizationManager.** `.block()` or synchronous JDBC running on the event loop can stall the pipeline. Use a Reactive-capable data store or offload blocking work per design.

**Not testing CSRF on state-changing requests.** PUT/DELETE can return `403` due to a missing CSRF token before the owner manager runs. Include positive controls with valid CSRF in configurations with CSRF enabled.

**Using `@WithMockUser` or `mockJwt()` to prove valid JWT/passwords.** These are identity-mocking tools; to test real authentication, send Basic/Bearer headers and exercise the provider/decoder/introspector.

**Checking only `auth.isAuthenticated()`.** Anonymous tokens can still carry this flag; exclude anonymous explicitly or use standard authenticated managers.

**Reading owner and then writing without considering concurrent changes.** If ownership changes between the check and the update, an old request could modify the wrong data. For critical data, use owner-conditional updates or appropriate transactions.

**Ignoring tenant.** Identical usernames across two tenants do not prove the same principal. Require stable identifiers and tenant conditions.

**Ignoring `Mono.empty()`/`Mono.error(...)` from owner lookup.** When the owner cannot be verified, never allow the request to proceed. HTTP status codes for repository errors must be tested against the error policy.

**Having only denied tests.** A broken security chain returning `403` for everything would still pass many negative cases. Include positive controls: owner can read and owner with EDITOR can update.

**Having no policy on resource existence.** Some APIs return `403` for another user's record; others intentionally return `404` to reduce existence disclosure. Pick a consistent policy and test that exact policy.

## 11. Practice Exercises

1. Add `doc-3` owned by Alice. Write tests where Alice reads `doc-3` successfully and Bob is denied; try a non-existent ID and define whether policy returns `403` or `404`.
2. Give Bob `ROLE_EDITOR` as well. Verify Bob still cannot update `doc-1` yet can update `doc-2`.
3. Try moving matcher `/api/documents/**` before the ownership rule. Re-run the test where Bob reads `doc-1`, identify why access leaked, and fix the ordering.
4. Use `@WithMockUser` and `StepVerifier` to test method security on `DocumentWriteService.update` with USER and EDITOR.
5. Replace the owner map with a Reactive repository; simulate `Mono.empty()` and a connection error, ensuring access is not granted when ownership is unproven.
6. Send correct/incorrect HTTP Basic passwords via `WebTestClient`, distinguishing `401` from authentication versus `403` from owner mismatch.
7. Switch to a JWT Resource Server, test permissions with `mockJwt()`; then send real signed JWTs through `ReactiveJwtDecoder` to verify that bad signature, bad issuer, or expired token returns `401`.
8. Add tenant ID and immutable user ID to ownership, create two principals with the same display username in different tenants, and verify no cross-tenant access.
9. Add an owner-conditional database update statement; simulate transferring ownership before updating and prove the stale request cannot modify the record.

### Expected Outcomes

Learners should clearly distinguish **authentication stored in Reactor Context**, **rules by path and HTTP method**, **method security on Spring beans**, and **authorization by per-resource ownership data**. Combining `200`, `401`, and `403` tests with explicit causes catches authentication bugs, authorization bugs, and object-boundary bypasses.

### References

- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html)
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Spring Security — WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — ReactiveAuthorizationManager API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authorization/ReactiveAuthorizationManager.html)
