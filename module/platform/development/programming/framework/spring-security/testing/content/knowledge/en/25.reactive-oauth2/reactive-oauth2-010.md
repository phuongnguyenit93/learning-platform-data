# SecurityMockServerConfigurers.csrf for Protected WebFlux Requests

> **Chapter:** Reactive OAuth2  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Goal:** Verify that state-changing WebFlux requests are protected by CSRF when the application uses OAuth2/OIDC login or another authentication mechanism. Learners use `spring-security-test`, `WebTestClient`, and `SecurityMockServerConfigurers.csrf()` to separate missing-CSRF errors from authentication/authorization errors, while understanding the scope of tests using mock principals and what must be verified over real HTTP.

## 1. Why Does a Successful OAuth2 Login Still Get POST Rejected?

In a WebFlux application, a user who has completed OAuth2/OIDC login is typically recognized via a web session and cookie. Browsers automatically send session cookies to a site on matching requests, including scenarios tricked by another website into issuing requests. If an application accepts a state-changing action based solely on the login cookie, an attacker could exploit the victim's logged-in state to perform **Cross-Site Request Forgery (CSRF)**.

Therefore, when Spring Security WebFlux enables CSRF, requests such as `POST`, `PUT`, `PATCH`, and `DELETE` must satisfy CSRF checks **in addition to** login and authorization checks. In tests, an OAuth2 principal simulated as logged in with `mockOAuth2Login()` satisfies authentication, yet a POST request still receives `403 Forbidden` if a CSRF token is missing.

The solution for **the happy-path test** is using the right test helper:

```java
client.mutateWith(SecurityMockServerConfigurers.mockOAuth2Login())
    .mutateWith(SecurityMockServerConfigurers.csrf())
    .post()
    .uri("/api/documents/doc-7")
    .exchange()
    .expectStatus().isNoContent();
```

This snippet assumes the endpoint exists, the principal holds sufficient permissions, and business dependencies are set up to return `204 No Content`. `csrf()` only adds a valid CSRF token **for a test request configured via Spring Security Test**; it does not prove that a real browser received and submitted the token properly.

### 1.1. Three Independent Conditions to Verify

| Question | Spring Security Mechanism | Evidence in Tests |
| --- | --- | --- |
| **Who is sending the request?** | Authentication, `SecurityContext`, OAuth2/OIDC login | `mockOAuth2Login()`, `mockOidcLogin()`, or real HTTP login |
| **What are they allowed to do?** | Authorization in `SecurityWebFilterChain`, plus optional reactive method security | Sufficient role/scope → allowed; missing role/scope → `403` |
| **Did the state-changing request come from a CSRF-valid source?** | `CsrfWebFilter` with `ServerCsrfTokenRepository` | Missing/invalid token → `403`; valid token → proceeds to authorization/business logic |

A single `403` result alone does not tell whether the request was blocked by CSRF or authorization. Control the test variables so you know which barrier actually triggered.

### 1.2. Illustrative Processing Flow

```mermaid
flowchart TD
    A["WebTestClient POST /api/documents/doc-7"] --> B["WebFilterChain with Spring Security"]
    B --> C{"CSRF token valid<br/>per configuration?"}
    C -->|No| D["403 Forbidden<br/>controller not called"]
    C -->|Yes| E{"Authentication present<br/>and valid?"}
    E -->|No| F["Entry point<br/>401 or 302 depending on mechanism"]
    E -->|Yes| G{"Has ROLE_EDITOR?"}
    G -->|No| H["403 Forbidden"]
    G -->|Yes| I["Controller calls DocumentGateway"]
    I --> J["204 No Content"]
```

The diagram is a mental model for the sample endpoint. Exact WebFilter execution order, exception handlers, and concrete request outcomes depend on configuration; for example, a POST missing CSRF may get `403` before identity is checked. Thus, when testing POST authorization, **supply a valid CSRF token first**, then intentionally vary the role.

## 2. How Do CSRF in WebFlux and OAuth2/OIDC Relate?

Spring Security WebFlux enables CSRF protection by default for HTTP methods not considered safe. Normally, `GET`, `HEAD`, `OPTIONS`, and `TRACE` are not required by the default CSRF matcher to carry a token; `POST`, `PUT`, `PATCH`, and `DELETE` are. This is the default rule and can be customized via `ServerHttpSecurity.csrf(...)`.

| Scenario | What Does CSRF Usually Mean? | What to Verify |
| --- | --- | --- |
| OAuth2/OIDC login using session cookies and forms | Browser holds ambient credentials, so state-changing requests need CSRF protection | CSRF token repository, header/parameter, cookie/session, and HTTP status |
| API using cookies/sessions after OAuth2 login | Carries similar CSRF risk to web apps | Do not disable CSRF just to make tests pass |
| Resource Server accepting only Bearer tokens in `Authorization` header, no cookie auth | Lacks browser automatic credential submission in many designs | May have a different CSRF policy; analyze the actual architecture |
| API accepting both session cookies and Bearer JWTs | Cookies can still create a CSRF surface | Test each `SecurityWebFilterChain` and authentication mechanism separately |
| OAuth2 authorization-code callback from IdP | Checks `state`, and OIDC may check `nonce` | Do not equate `state`/`nonce` with Spring's POST CSRF token |

**CSRF tokens, OAuth2 `state`, and OIDC `nonce` are different values.** `state` binds the authorization response to the initial login request; `nonce` binds the OIDC ID Token in its flow; `CsrfWebFilter`'s CSRF token guards state-changing HTTP requests to the application. Calling `csrf()` in `WebTestClient` does not test generating/checking OAuth2 `state`, PKCE, callbacks, or ID Token signature verification.

Because the OAuth2 callback is usually `GET /login/oauth2/code/{registrationId}`, it is not checked by default like a business POST; Spring Security provides dedicated OAuth2/OIDC consistency checks. Never use `csrf()` test results to conclude a login callback is secure.

## 3. Configuring WebFlux to Test Real CSRF

### 3.1. Dependencies

Gradle example for Spring Boot 3.x / Spring Security 6.x applications:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("io.projectreactor:reactor-test")
}
```

If using `@MockitoBean` in the examples below, you need Spring Framework 6.2+ (typically paired with Spring Boot 3.4+); on older projects, use `@MockBean` accordingly. Use dependency versions managed by Spring Boot to avoid test API mismatches across modules.

### 3.2. SecurityWebFilterChain Using OAuth2 Login and Keeping CSRF

```java
@Configuration
class ReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/documents/**")
                    .hasRole("READER")
                .pathMatchers(HttpMethod.POST, "/api/documents/**")
                    .hasRole("EDITOR")
                .anyExchange().authenticated())
            .oauth2Login(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

In this configuration, CSRF is enabled; declaring `csrf(Customizer.withDefaults())` states the intent explicitly. An application using `oauth2Login()` must have a valid `ReactiveClientRegistrationRepository` configured. For real requests, unauthenticated users may be redirected to the login page or authorization endpoint; do not assume `401` like a Bearer-only Resource Server.

Minimal registration example for test setup; the IdP endpoints use dummy domains and are not called in tests using `mockOAuth2Login()`:

```java
@TestConfiguration(proxyBeanMethods = false)
class OAuth2TestClients {

    @Bean
    ReactiveClientRegistrationRepository reactiveClientRegistrations() {
        ClientRegistration registration =
            ClientRegistration.withRegistrationId("test-idp")
                .clientId("test-client")
                .clientSecret("test-secret")
                .clientAuthenticationMethod(
                    ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                    AuthorizationGrantType.AUTHORIZATION_CODE)
                .authorizationUri("https://idp.example.test/authorize")
                .tokenUri("https://idp.example.test/token")
                .userInfoUri("https://idp.example.test/userinfo")
                .userNameAttributeName("id")
                .redirectUri(
                    "{baseUrl}/login/oauth2/code/{registrationId}")
                .scope("profile")
                .build();

        return new InMemoryReactiveClientRegistrationRepository(registration);
    }
}
```

This is an OAuth2 registration for tests, not real OIDC discovery. If the application already configures a `ReactiveClientRegistrationRepository`, do not create a competing bean; swap endpoints/registrations via appropriate test configuration. Client ID/secret values in this example are dummy data only.

### 3.3. Controller and Business Dependency

Example document-update API in WebFlux. We want to prove the request is blocked **before** saving:

```java
public record UpdateDocumentRequest(String content) {}

public interface DocumentGateway {
    Mono<Void> update(String documentId, String content);
}

@RestController
@RequestMapping("/api/documents")
class DocumentController {
    private final DocumentGateway gateway;

    DocumentController(DocumentGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/{id}")
    Mono<Map<String, String>> get(@PathVariable String id) {
        return Mono.just(Map.of(
            "id", id,
            "content", "visible"));
    }

    @PostMapping("/{id}")
    Mono<ResponseEntity<Void>> update(
            @PathVariable String id,
            @RequestBody Mono<UpdateDocumentRequest> body) {
        return body
            .flatMap(command -> gateway.update(id, command.content()))
            .thenReturn(ResponseEntity.noContent().build());
    }
}
```

A real application requires an implementation of `DocumentGateway`. In integration tests, mock just this bean while keeping the real controller, WebFlux handler mapping, `SecurityWebFilterChain`, and `CsrfWebFilter`. Disabling filters or calling `update(...)` directly proves nothing about CSRF.

## 4. Configuring WebTestClient with Spring Security Test

For a client bound to the application context, apply the Spring Security test configurer:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@Import(OAuth2TestClients.class) // Only when needing a dedicated test registration.
class ReactiveOAuth2CsrfIT {

    @Autowired ApplicationContext applicationContext;

    @MockitoBean DocumentGateway gateway;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient()
            .build();
    }
}
```

This example assumes `ReactiveSecurityConfiguration` and `DocumentController` are loaded in the `@SpringBootTest` application. The test methods below live inside this same `ReactiveOAuth2CsrfIT` class. If the app already defines a real registration, `@Import(OAuth2TestClients.class)` is unnecessary; the demo uses it to keep tests independent of external OAuth2 providers.

`springSecurity()` connects Spring Security WebFilters and test mutators to `WebTestClient`; `csrf()` is the mutator that attaches an appropriate token to the request. The two APIs have distinct responsibilities:

```java
WebTestClient securedClient = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();

WebTestClient csrfEnabledClient =
    securedClient.mutateWith(SecurityMockServerConfigurers.csrf());
```

Do not add `csrf()` to GET requests just to make tests pass. Likewise, do not call `mutateWith(csrf())` on a shared client across all tests if you still want tests checking **missing CSRF**; configure each request/client according to its intent.

### 4.1. Static Imports for Shorter Examples

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOAuth2Login;
import static org.mockito.Mockito.*;
```

Remaining classes include `ApplicationContext`, `WebTestClient`, `MediaType`, `SimpleGrantedAuthority`, `Mono`, Spring Boot Test annotations, and JUnit Jupiter. Exact import names may differ by Spring Security version; keep test dependencies consistent with the application.

## 5. Four-Case POST Matrix: Separating CSRF and Roles

Suppose a user has just logged in via OAuth2, and `POST /api/documents/doc-7` requires `ROLE_EDITOR` plus a CSRF token. In tests, `mockOAuth2Login()` establishes logged-in authentication and can assign authorities.

| Mock OAuth2 Identity | CSRF Token | Outcome | `DocumentGateway.update(...)` |
| --- | --- | --- | --- |
| Has `ROLE_EDITOR` | Missing | `403` | Not called |
| Has `ROLE_VIEWER`, lacks `ROLE_EDITOR` | Valid | `403` | Not called |
| Has `ROLE_EDITOR` | Valid | `204` | Called exactly once |
| Not logged in | Valid | Rejected or redirected per entry point | Not called |

To keep tests crisp, the methods below use a fixed body and mock the business dependency. Add `@MockitoBean DocumentGateway gateway` to the test class as in section 4.

### 5.1. Logged In with Required Role, Missing CSRF: 403

```java
@Test
void editorWithoutCsrfIsForbidden() {
    client.mutateWith(mockOAuth2Login()
            .authorities(new SimpleGrantedAuthority("ROLE_EDITOR")))
        .post()
        .uri("/api/documents/doc-7")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new UpdateDocumentRequest("updated"))
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(gateway);
}
```

This test keeps authentication and authorization valid while intentionally omitting CSRF. `verifyNoInteractions(gateway)` catches cases where the controller accidentally executes side effects despite returning `403`. Never mock the CSRF filter; let the real filter from the application context run.

### 5.2. Valid CSRF, Insufficient Role: 403

```java
@Test
void viewerWithCsrfIsForbiddenByAuthorization() {
    client.mutateWith(mockOAuth2Login()
            .authorities(new SimpleGrantedAuthority("ROLE_VIEWER")))
        .mutateWith(csrf())
        .post()
        .uri("/api/documents/doc-7")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new UpdateDocumentRequest("updated"))
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(gateway);
}
```

Here the CSRF token is valid, so the block can be attributed to lacking `ROLE_EDITOR`, provided all other test conditions hold. If you remove `mutateWith(csrf())`, the test still returns `403`, yet fails to prove authorization works.

### 5.3. Required Role and Valid CSRF: 204

```java
@Test
void editorWithCsrfCanUpdateDocument() {
    when(gateway.update("doc-7", "updated"))
        .thenReturn(Mono.empty());

    client.mutateWith(mockOAuth2Login()
            .authorities(new SimpleGrantedAuthority("ROLE_EDITOR")))
        .mutateWith(csrf())
        .post()
        .uri("/api/documents/doc-7")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new UpdateDocumentRequest("updated"))
        .exchange()
        .expectStatus().isNoContent();

    verify(gateway).update("doc-7", "updated");
}
```

This is the **mandatory happy path** in the matrix. With only negative tests, an application that blocks every request would still pass. The happy path proves principal, CSRF, role matcher, and handler cooperate to run business logic.

### 5.4. Not Logged In, Valid CSRF

```java
@Test
void anonymousCannotUpdateEvenWithCsrf() {
    client.mutateWith(csrf())
        .post()
        .uri("/api/documents/doc-7")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new UpdateDocumentRequest("updated"))
        .exchange()
        .expectStatus().is3xxRedirection();

    verifyNoInteractions(gateway);
}
```

With an OAuth2 Login configuration meant for web apps, the entry point may redirect (typically `302`) to the login page or authorization endpoint. If the real configuration has multiple client registrations, a custom API entry point, or a custom exception handler, outcomes may vary. Assert per the actual contract; what matters is that an unauthenticated user **cannot update the document**. To test Bearer Resource Server authentication failure, use a separate chain and expect `401` per the Bearer mechanism.

## 6. Verifying GET and Other HTTP Methods

`GET` is designed for read-only operations with no side effects and is excluded from the methods requiring a CSRF token by default. Thus, read-permission tests do not need `csrf()`:

```java
@Test
void readerCanGetDocumentWithoutCsrfToken() {
    client.mutateWith(mockOAuth2Login()
            .authorities(new SimpleGrantedAuthority("ROLE_READER")))
        .get()
        .uri("/api/documents/doc-7")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.id").isEqualTo("doc-7");
}

@Test
void viewerCannotReadDocumentDespiteSafeHttpMethod() {
    client.mutateWith(mockOAuth2Login()
            .authorities(new SimpleGrantedAuthority("ROLE_VIEWER")))
        .get()
        .uri("/api/documents/doc-7")
        .exchange()
        .expectStatus().isForbidden();
}
```

Key insight: **not requiring CSRF does not mean bypassing authentication and authorization**. A GET may be exempt from CSRF by method yet still require `ROLE_READER`. Conversely, even for GET, an application should never use it to mutate state; violating HTTP semantics undermines CSRF protection assumptions.

For `PUT`, `PATCH`, and `DELETE`, add corresponding tests when the app allows those methods. They usually require CSRF under the default matcher; tests must supply a token for the allowed branch and omit it for the protection branch. Exceptions like HTTP OPTIONS preflight should be verified against actual CORS and security configuration.

## 7. Combining @WithMockUser, mockOidcLogin, and mockJwt

`csrf()` does not require the principal to be OAuth2. It simulates a separate slice of HTTP protection and combines cleanly with other `spring-security-test` identity helpers.

| Tool | Identity Placed in Test | When Appropriate | Limitation |
| --- | --- | --- | --- |
| `@WithMockUser(roles = "EDITOR")` | Standard Spring Security user `Authentication` | Only verifying roles and CSRF | Does not run OAuth2/OIDC login, does not create an OAuth2 principal |
| `mockUser("lan").roles("EDITOR")` | WebTestClient mock user | Need to switch users per request | Does not verify credentials |
| `mockOAuth2Login()` | Mock OAuth2 login principal | Endpoints reading OAuth2 attributes or login authorities | Does not run authorization-code callback/token exchange |
| `mockOidcLogin()` | Mock OIDC principal, ID Token/UserInfo | Endpoints needing `OidcUser` and OIDC claims | Does not verify real ID Token signature or nonce |
| `mockJwt()` | JWT-style principal/authorities for resource server | Testing permissions by JWT claims or `SCOPE_...` | Does not parse Bearer header or verify a real signed JWT |
| `csrf()` | Valid CSRF token for test request | POST/PUT/PATCH/DELETE with CSRF enabled | Does not prove the browser properly fetches/sends CSRF tokens |

### 7.1. Using @WithMockUser When Only HTTP Policy Matters

```java
@Test
@WithMockUser(username = "lan", roles = "EDITOR")
void mockUserCanUpdateWhenCsrfIsPresent() {
    when(gateway.update("doc-7", "updated"))
        .thenReturn(Mono.empty());

    client.mutateWith(csrf())
        .post()
        .uri("/api/documents/doc-7")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new UpdateDocumentRequest("updated"))
        .exchange()
        .expectStatus().isNoContent();

    verify(gateway).update("doc-7", "updated");
}
```

This test assumes Spring TestContext has the Spring Security Test listener and Reactor Context support. Its advantage is brevity; its limitation is that the default principal is not `OAuth2User`/`OidcUser`. If a controller requires `@AuthenticationPrincipal OidcUser` or casts to a custom principal, choose `mockOidcLogin()` instead of `@WithMockUser`.

### 7.2. When the Controller Requires OidcUser

An OIDC test can use:

```java
client.mutateWith(
        SecurityMockServerConfigurers.mockOidcLogin()
            .authorities(new SimpleGrantedAuthority("ROLE_EDITOR")))
    .mutateWith(csrf())
    .post()
    .uri("/api/documents/doc-7")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(new UpdateDocumentRequest("updated"))
    .exchange()
    .expectStatus().isNoContent();
```

This example assumes the gateway is mocked to return `Mono.empty()`. `mockOidcLogin()` prepares an OIDC identity for authorization testing; it does not follow redirects, validate `state` or `nonce` in callbacks, or call the UserInfo endpoint.

### 7.3. What If the Endpoint Accepts a Bearer JWT?

In a Reactive Resource Server, you can use:

```java
client.mutateWith(
        SecurityMockServerConfigurers.mockJwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_docs:write")))
    .mutateWith(csrf())
    .post()
    .uri("/api/documents/doc-7")
    .exchange();
```

This snippet only illustrates combining the two mutators; to assert statuses, configure a resource server matcher for `SCOPE_docs:write` along with a fitting body/handler. A **Bearer-token-only API** typically makes a different CSRF choice than a cookie-based OAuth2 login app; if CSRF is disabled on the API chain, `csrf()` is no longer required. However, if the same endpoint also accepts session cookies, do not assume the presence of Bearer tokens removes CSRF across all cases.

To verify real JWTs, send an `Authorization: Bearer` header with a real signed token using a matching `ReactiveJwtDecoder`; `mockJwt()` only tests authorization once a mock identity exists.

## 8. What Does the csrf() Test Helper Actually Verify?

`SecurityMockServerConfigurers.csrf()` is designed to give a `WebTestClient` request a valid CSRF token inside the Spring Security Test environment. It lets tests pass through `CsrfWebFilter` when the filter requires a token, allowing WebFlux controller/authorization tests without manually managing cookies and token repositories in every test.

It proves:

1. With CSRF configured, requests carrying a valid token pass this check.
2. When no token is supplied, state-changing requests are blocked if the CSRF matcher applies.
3. Other checks (roles, authentication, and business logic) can still be verified once valid CSRF is supplied.

It **does not** prove:

- That tokens are generated and exposed properly to the browser, e.g., CSRF cookies or tokens rendered in pages.
- That the browser preserves the session, reads the token, sets the header/parameter, and resends it across multiple HTTP requests.
- That invalid, tampered, cross-session, or replayed tokens in special contexts are handled per a custom contract.
- That OAuth2 `state`, PKCE, OIDC `nonce`, and authorization-code callbacks work properly.
- That real JWTs are signed/decoded or an external IdP authenticated the user.

If those behaviors are product requirements, add corresponding HTTP/session-level integration tests. With custom CSRF tokens, test `ServerCsrfTokenRepository` directly and verify how the UI sends the token.

### 8.1. Testing an Invalid CSRF Token

A basic negative test just omits the token. To verify an **invalid** token, establish a real server-side session and token via the app's `ServerCsrfTokenRepository`, then send a header/parameter with a modified value in that same session:

```text
1. Send GET so the app generates/exposes a CSRF token per test contract.
2. Preserve the required cookie/session in WebTestClient.
3. Send POST with the CSRF token altered by one character.
4. Expect 403 and verify the service is not invoked.
5. Resend with the valid token as a passing control case.
```

Details of step 1 depend on where the app exposes `Mono<CsrfToken>` and which repository it uses (e.g., WebSession vs. cookie-based). **Do not invent a fake string and claim it tests a wrong token** if the test never created the corresponding server-side CSRF state. Some versions/setups use token masking or cookie/header exchange, so verify against the implemented contract.

## 9. Do Not Let CSRF Mask Authorization Tests

Suppose an endpoint requires `ROLE_EDITOR`. A developer writes:

```java
client.mutateWith(mockOAuth2Login()
        .authorities(new SimpleGrantedAuthority("ROLE_VIEWER")))
    .post()
    .uri("/api/documents/doc-7")
    .exchange()
    .expectStatus().isForbidden();
```

This test can pass **purely because CSRF is missing**, proving nothing about authorization blocking `ROLE_VIEWER`. To test roles, supply valid CSRF first; to test CSRF, keep a valid role and omit CSRF. Pair negative tests with an allowed case.

Similarly, if a test uses only `@WithMockUser` while production protects the endpoint with a custom OAuth2 authorities converter, it has not verified the converter. To test real mapping, run the mapper or a controlled login flow separately; `csrf()` does not validate that mapping.

You can add side-effect assertions with Mockito:

```java
// Denied path
verifyNoInteractions(gateway);

// Allowed path
verify(gateway).update("doc-7", "updated");
```

This is vital evidence when an endpoint writes data, processes payments, or calls external services; returning the right HTTP status after side effects already executed would still be a security bug.

## 10. Logout, Session, and OAuth2 Callback Scenarios

### 10.1. POST Logout

In an app with session login and default CSRF, the logout endpoint usually requires a POST with a valid CSRF token. Tests can check:

```java
client.mutateWith(mockOAuth2Login())
    .post()
    .uri("/logout")
    .exchange()
    .expectStatus().isForbidden();
```

This snippet assumes the app enables logout at `/logout`, the CSRF filter applies to POST, and there is no custom logout matcher. Adding `mutateWith(csrf())` lets the request proceed to logout handling and redirect per configuration. To prove the session is actually invalidated, test a sequence of requests with session/cookies and post-logout state; mock login verifies only part of the behavior.

### 10.2. OAuth2 Callback

A test aiming to verify `/login/oauth2/code/{registrationId}` must execute a real OAuth2 login transaction against a mock IdP and verify `state`, token endpoint, client registration, and session. Adding `csrf()` to a callback request does not test CSRF protection of the authorization code flow. In OIDC, also inspect `nonce`, ID Token validation, and authority/claim mapping policies.

### 10.3. Multi-Chain and Path-Based CSRF

An application may dedicate one `SecurityWebFilterChain` to a session-based UI and another chain to a stateless Bearer API. In that setup, tests must follow **the chain selected by path/matcher**. You cannot see POST `/api/**` skipping CSRF and assume `/admin/**` behaves the same way.

Write at least one valid POST and one missing-CSRF POST on the session-protected area; also test the Bearer API with real headers/tokens if that zone has a different policy. When CSRF is conditionally ignored, test both required and exempt zones to catch overly broad matchers.

## 11. Common Errors When Running WebTestClient

| Symptom | Possible Cause | Analysis |
| --- | --- | --- |
| Has required role yet POST always returns `403` | Missing CSRF token | Add `mutateWith(csrf())` for the allowed branch |
| Wrong-role test returns `403` yet an authorization bug exists | POST blocked early by CSRF | Send a valid CSRF token, then verify missing role |
| Still returns `403` even with `csrf()` | Insufficient role, wrong matchers, invalid body, or custom CSRF repository/matcher | Check actual permissions, filter chain, token repository, endpoint; do not disable filters |
| Anonymous POST returns `403` instead of `302` or `401` | CSRF blocks before entry point | Supply valid CSRF to test the authentication mechanism |
| POST test returns `200/204` even without CSRF | Test used `bindToController` or chain not loaded; CSRF disabled; matcher exempts it | Check `springSecurity()`, `SecurityWebFilterChain`, and `csrf` policy |
| `mockOAuth2Login()` does not produce expected custom principal | Helper builds default principal | Supply custom OAuth2 user or run mapper integration tests |
| Tests pass yet live website fails to send CSRF token | `csrf()` injected valid token in test | Add browser/session tests using real CSRF tokens |
| GET returns `403` despite needing no CSRF | Missing role or custom rule | Test authorization independently from CSRF |
| `@WithMockUser` works in tests yet fails against live server | Reactor/TestContext does not transmit identity over network | Use HTTP login/cookies/Bearer tokens with `bindToServer()` |
| OAuth2 callback test passes via `mockOAuth2Login()` | Authorization-code flow never ran | Add IdP stub and state/token exchange integration tests |
| Tests interfere with one another | Shared mutated `WebTestClient`, session, or mock state | Build clean client/test state and reset Mockito per lifecycle |

To observe denial decisions during tests, enable DEBUG logging for `org.springframework.security`; never log raw access tokens, session cookies, or secrets. Never add `permitAll()` or `csrf().disable()` in test configuration just to "fix" a test that ought to send a CSRF token.

## 12. Hands-On Exercise

Create a Spring WebFlux app with OAuth2 Login, a `ROLE_READER` account, a `ROLE_EDITOR` account, and two endpoints `GET/POST /api/documents/{id}`. Keep default CSRF enabled, use `WebTestClient.bindToApplicationContext(...).apply(springSecurity())`, and mock `DocumentGateway`.

Write the following cases:

1. `GET` as `ROLE_READER`, **without** CSRF → `200`.
2. `POST` as `ROLE_EDITOR`, **without** CSRF → `403`, gateway not invoked.
3. `POST` as `ROLE_VIEWER`, **with** `csrf()` → `403`, gateway not invoked.
4. `POST` as `ROLE_EDITOR`, **with** `csrf()` → `204` and gateway invoked exactly once.
5. `POST` anonymous, **with** CSRF → denied or redirected per configured entry point, gateway not invoked.
6. Replace one test with `@WithMockUser` and one with `mockOidcLogin()`; explain the difference in principals and verification scope.
7. Add a test with a tampered token in the same session and confirm `403`. If the app uses a custom CSRF repository, verify how it exposes/looks up tokens.
8. Create a separate test for the OAuth2 authorization-code callback using an IdP HTTP stub, without using `csrf()` as a stand-in for verifying `state`.

**Completion Criteria:** Learners demonstrate both `403` paths (missing CSRF and missing permission) by controlling each condition accurately, include a passing path, confirm no side effects execute when blocked, understand when CSRF applies to session-based OAuth2/OIDC, and distinguish CSRF tokens from OAuth2 `state`/OIDC `nonce`.

**Key Takeaway:** `SecurityMockServerConfigurers.csrf()` is a tool for testing **CSRF protection on WebFlux requests**, especially helpful alongside `mockOAuth2Login()` or `mockOidcLogin()` when testing endpoints with sessions and permissions. It does not log users in, grant permissions in place of roles, verify login callbacks, or validate real JWT/OIDC tokens. Keep the application's `SecurityWebFilterChain` intact and write separate **missing-token**, **missing-permission**, and **both-present** cases so every result carries real meaning.
