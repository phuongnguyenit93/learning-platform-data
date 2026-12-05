# Verifying 401, 403, or Configuration-Appropriate Redirect Responses

## 1. The Problem: Why Do Responses Differ When Access Is Denied?

Suppose a Spring WebFlux application has three user groups: unauthenticated guests, regular users, and administrators. When calling a protected resource, we may observe different outcomes:

- **401 Unauthorized:** the request lacks proper authentication or has invalid credentials, in an API configuration using HTTP Basic/Bearer.
- **403 Forbidden:** the request is authenticated but lacks permission; or the request is blocked by another mechanism such as CSRF.
- **3xx Redirect:** a browser-oriented application sends unauthenticated users to the login page or the OAuth2 authorization initiation endpoint.

There is no rule that "unauthenticated always means 401" across all Spring Security applications. The authentication mechanism type, `ServerAuthenticationEntryPoint`, `ServerAccessDeniedHandler`, CSRF policy, and matchers selecting `SecurityWebFilterChain` determine the outcome. Therefore, the test suite must **assert the application's actual HTTP contract**, while identifying the exact cause behind the status code.

This is a lesson in the **Reactive Identity** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on how to verify authentication, authorization, and HTTP protection using `spring-security-test`; this lesson practices with **WebTestClient** and `SecurityWebFilterChain` on WebFlux. Servlet/MockMvc tests follow similar principles but use different infrastructure.

After this lesson, learners can:

1. Distinguish authentication errors from authorization errors through context and HTTP responses.
2. Build a `WebTestClient` flowing through the real Reactive filter chain, and write 200, 401, and 403 cases.
3. Verify status, `WWW-Authenticate`/`Location` headers, and response bodies when required by configuration.
4. Write CSRF cases to avoid falsely concluding that every 403 is caused by a missing role.
5. Distinguish Basic, form login, OAuth2/OIDC login, and Bearer resource servers.
6. Identify the limits of `mockUser()`, `mockJwt()`, and when real credentials/tokens must be tested.

## 2. Components Determining Responses in WebFlux Security

In WebFlux, security is enforced by `WebFilter`s and `SecurityWebFilterChain` rather than Servlet `Filter`s. A request passes through the chain selected by matcher and priority order.

```mermaid
flowchart TD
    A["HTTP request to WebFlux"] --> B["Select SecurityWebFilterChain"]
    B --> C["Authentication filters / SecurityContext"]
    C --> D{"Is the request allowed?"}
    D -- "Yes" --> E["Handler / Controller"]
    D -- "No, not properly authenticated" --> F["ServerAuthenticationEntryPoint"]
    D -- "No, authenticated but lacking permission" --> G["ServerAccessDeniedHandler"]
    F --> H["401 + WWW-Authenticate or 3xx + Location"]
    G --> I["403 per configuration"]
    B --> J["CSRF WebFilter when applicable"]
    J -- "Invalid token" --> K["403 or CSRF error handling per config"]
```

| Component | Role | Commonly Observed Impact |
| --- | --- | --- |
| `SecurityWebFilterChain` | Defines WebFilters and policies applied per request matcher | One path may use Basic, another form login or Bearer |
| `AuthenticationWebFilter` and related filters | Processes authentication information | Bad credentials can trigger the entry point |
| `ReactiveSecurityContextHolder` | Retrieves SecurityContext in Reactor Context | Presence/absence of `Authentication` affects authorization |
| `AuthorizationWebFilter` | Enforces `authorizeExchange` | Sufficient permission proceeds; insufficient permission is denied |
| `ServerAuthenticationEntryPoint` | Initiates authentication when needed | Returns 401/challenge or redirect, depending on config |
| `ServerAccessDeniedHandler` | Responds when access permission is denied | Usually returns 403 |
| `CsrfWebFilter` | Protects potentially state-changing operations | POST/PUT/PATCH/DELETE missing a token may return 403 |

**401 does not mean the account definitely exists or the password is definitely wrong.** It expresses that the request did not satisfy authentication requirements under the server's chosen mechanism. **403 also does not by itself prove a missing role**; inspect CSRF, matchers, method security, or custom policies before concluding.

### 2.1. Distinguishing Three Situations with Two Questions

1. Does the request have a valid `Authentication` for the mechanism in use?
2. Given that Authentication, does the security policy allow this HTTP method and path?

If question 1 is "no" and the endpoint requires authentication, the entry point decides how login is requested. If question 1 is "yes" yet question 2 is "no", the access-denied handler usually returns 403. Another WebFilter such as CSRF may reject the request before the test ever reaches the authorization rule.

## 3. Expectation Table by Authentication Mechanism

| Configuration in Use | When Credentials Missing | When Credentials Invalid | Authenticated but Lacking Authority |
| --- | --- | --- | --- |
| HTTP Basic API | 401, usually with `WWW-Authenticate: Basic ...` | 401 | 403 |
| OAuth2 Resource Server with Bearer | 401, usually with Bearer challenge | 401; may include matching Bearer error code | 403, possibly with `insufficient_scope` |
| Form Login for browser | Usually 302 to login page | Usually redirects to login with error info | 403 |
| OAuth2/OIDC Login | May redirect to login page or authorization endpoint per config | Failure handler workflow defines outcome | 403 |
| Custom entry point/denied handler | Per application-defined contract | Per configured handling | Per configured handler |

**Important note:** the table shows common responses, not a rigid framework status set. For example, API requests in an app using form login may be customized to return 401 instead of redirecting; an app with multiple chains may choose different mechanisms for the same caller.

In tests, do not merely write:

```java
client.get().uri("/api/private")
    .exchange()
    .expectStatus().is4xxClientError();
```

The assertion above is too broad: both 401 and 403 pass, allowing entry point or authorization misconfigurations to go undetected. Once the contract is known, use `isUnauthorized()`, `isForbidden()`, or verify the redirect `Location`.

## 4. Preparing a Sample WebFlux Application with HTTP Basic

The primary example uses Spring Security on WebFlux and `WebTestClient` in a test environment. Typical dependencies for Spring Boot 3.x:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

With Spring Boot 4.x, the WebFlux test starter may be split into `spring-boot-starter-webflux-test`. Use the artifacts matching your running version; do not mix Boot 3 and Boot 4 imports. The test template later creates the client via Spring Test so it depends minimally on Boot-specific test annotations.

### 4.1. Controller with Public and Protected Resources

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

@RestController
class DocumentController {

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping("/api/documents")
    Mono<String> list() {
        return Mono.just("documents");
    }

    @GetMapping("/api/documents/admin")
    Mono<String> admin() {
        return Mono.just("admin-data");
    }

    @PostMapping(
        path = "/api/documents",
        consumes = MediaType.TEXT_PLAIN_VALUE)
    Mono<String> create(@RequestBody String content) {
        return Mono.just("saved:" + content);
    }
}
```

### 4.2. SecurityWebFilterChain Defining Concrete Policies

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ApiSecurityConfig {

    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/public/ping")
                    .permitAll()
                .pathMatchers(HttpMethod.GET, "/api/documents/admin")
                    .hasRole("ADMIN")
                .pathMatchers(HttpMethod.POST, "/api/documents")
                    .hasRole("EDITOR")
                .pathMatchers(HttpMethod.GET, "/api/documents")
                    .authenticated()
                .anyExchange()
                    .denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(form -> form.disable())
            .csrf(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService users() {
        UserDetails reader = User.withUsername("alice")
            .password("{noop}secret")
            .roles("READER")
            .build();
        UserDetails editor = User.withUsername("bob")
            .password("{noop}secret")
            .roles("EDITOR")
            .build();
        UserDetails admin = User.withUsername("root")
            .password("{noop}secret")
            .roles("ADMIN")
            .build();
        return new MapReactiveUserDetailsService(reader, editor, admin);
    }
}
```

Here:

- `GET /public/ping` allows anonymous access.
- `GET /api/documents` requires any authenticated user.
- `GET /api/documents/admin` requires `ROLE_ADMIN`.
- `POST /api/documents` requires `ROLE_EDITOR` **and** complies with CSRF.
- HTTP Basic is enabled and form login is disabled, so anonymous access to protected resources typically receives **401**, instead of redirecting to a login page.
- `anyExchange().denyAll()` closes remaining paths. Do not use the status of a non-existent path as a substitute for conclusions about real controller routes.

`{noop}` and the credentials here are for lesson purposes only, unsuitable for storing production passwords. Never disable CSRF or weaken configuration just to make tests pass.

## 5. Setting Up WebTestClient to Run Through Real SecurityWebFilterChain

To verify policies, the client must be bound to an application context containing WebFlux and security filters:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
class TestWebFluxConfig {
}
```

With JUnit Jupiter and `@SpringJUnitConfig`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@SpringJUnitConfig(classes = {
    TestWebFluxConfig.class,
    ApiSecurityConfig.class,
    DocumentController.class
})
class ReactiveIdentityHttpTest {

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
    void anonymousMayAccessPublicEndpoint() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void anonymousGets401OnProtectedBasicEndpoint() {
        client.get().uri("/api/documents")
            .exchange()
            .expectStatus().isUnauthorized()
            .expectHeader()
            .valueMatches(HttpHeaders.WWW_AUTHENTICATE, "(?i)^Basic.*");
    }

    @Test
    void wrongBasicPasswordGets401() {
        client.get().uri("/api/documents")
            .headers(headers -> headers.setBasicAuth("alice", "wrong"))
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void correctBasicPasswordAllowsReader() {
        client.get().uri("/api/documents")
            .headers(headers -> headers.setBasicAuth("alice", "secret"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("documents");
    }

    @Test
    void authenticatedReaderGets403OnAdminEndpoint() {
        client.mutateWith(mockUser("alice").roles("READER"))
            .get().uri("/api/documents/admin")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminIsAllowed() {
        client.mutateWith(mockUser("root").roles("ADMIN"))
            .get().uri("/api/documents/admin")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("admin-data");
    }

    @Test
    void editorWithoutCsrfGets403() {
        client.mutateWith(mockUser("bob").roles("EDITOR"))
            .post().uri("/api/documents")
            .contentType(MediaType.TEXT_PLAIN)
            .bodyValue("draft")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void readerWithCsrfStillLacksEditorRole() {
        client.mutateWith(mockUser("alice").roles("READER"))
            .mutateWith(csrf())
            .post().uri("/api/documents")
            .contentType(MediaType.TEXT_PLAIN)
            .bodyValue("draft")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void editorWithCsrfMayWrite() {
        client.mutateWith(mockUser("bob").roles("EDITOR"))
            .mutateWith(csrf())
            .post().uri("/api/documents")
            .contentType(MediaType.TEXT_PLAIN)
            .bodyValue("draft")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("saved:draft");
    }
}
```

The most important part of the setup is:

```java
WebTestClient.bindToApplicationContext(context)
    .apply(springSecurity())
    .configureClient()
    .build();
```

`bindToApplicationContext` loads WebFlux components from the context; `springSecurity()` ensures the test applies the corresponding Spring Security integration. Using only `WebTestClient.bindToController(new DocumentController()).build()` can bypass HTTP security. A test receiving 200 without a filter chain **does not prove** that the endpoint allows anonymous access in production.

### 5.1. Reading Results Properly

| Test | Main Objective | Evidence |
| --- | --- | --- |
| Anonymous calls protected API | Authentication entry point works | 401 and Basic challenge |
| Basic wrong password | Credentials rejected | 401 |
| Basic correct password | Real authentication through Reactive authentication pipeline | 200 |
| Reader calls admin | Authorization blocks missing authority | 403 |
| Admin calls admin | Authorization permits matching role | 200 and body |
| Editor POST missing CSRF | CSRF protection works | 403 |
| Reader POST with CSRF | Separates CSRF from permission | Still 403 due to missing role |
| Editor POST with CSRF | Simultaneously passes CSRF and permission | 200 |

`mockUser()` creates a mocked Authentication for the request; it tests **the authorization path**, without running password verification. Only the two Basic tests using `setBasicAuth(...)` exercise the authentication mechanism against the credentials configured in the example.

## 6. How to Thoroughly Verify 401: Status, Challenge, and Non-Disclosure

If the application is an API using HTTP Basic, a 401 test should inspect:

```java
client.get().uri("/api/documents")
    .exchange()
    .expectStatus().isUnauthorized()
    .expectHeader()
    .valueMatches(HttpHeaders.WWW_AUTHENTICATE, "(?i)^Basic.*");
```

The `WWW-Authenticate` header is part of the HTTP authentication protocol. With Basic, the server typically issues a challenge containing `Basic` and possibly `realm`. Avoid asserting a specific realm when the application has not committed to a concrete value. With Bearer, the header typically starts with `Bearer` and may carry parameters like `error`, `error_description`, or `scope` per the error-handling mechanism.

When the service publishes an API error schema, add JSON assertions. For example, if the application **explicitly defines** a response like:

```json
{
  "code": "UNAUTHENTICATED",
  "message": "Authentication required"
}
```

then the test can add:

```java
.expectBody()
.jsonPath("$.code").isEqualTo("UNAUTHENTICATED");
```

This is an example of **the application's error contract**, not a default JSON format that Spring Security automatically produces. For entry points returning responses without a body, asserting JSON will fail. Observe the status/headers of the existing mechanism before building body assertions.

### 6.1. Do Not Equate 401 with 404 or 500

Security tests must call **an existing endpoint** that is protected. Calling `/api/not-exist` and receiving 404 says nothing reliable about API authorization. Encountering 500 indicates an application/test-setup bug, not a valid access denial. Broad assertions like `is4xxClientError()` or `is5xxServerError()` undermine the purpose of security tests.

## 7. How to Verify 403 for the Right Reason

Authorization errors can stem from roles, authorities, or business rules. For example:

```java
client.mutateWith(mockUser("alice").roles("READER"))
    .get().uri("/api/documents/admin")
    .exchange()
    .expectStatus().isForbidden();
```

`roles("READER")` creates authority `ROLE_READER`; in policy, `hasRole("ADMIN")` checks `ROLE_ADMIN`. Do not confuse `hasAuthority("ADMIN")` with `hasRole("ADMIN")` because they match different strings. If the system has a custom role prefix, follow the actual config.

To prove 403 originates from a **missing role**, use GET (not blocked by CSRF), an authenticated user, and a control test with a user having the sufficient role. For POST, pass a valid CSRF token in both the authorized and unauthorized cases. If both receive 403 when CSRF is missing, the test cannot accurately conclude whether permissions were checked.

### 7.1. 403 Cause Matrix for POST

| Authentication | Required Role | CSRF | Common Result |
| --- | --- | --- | --- |
| Writer | Sufficient | Missing | 403 due to CSRF |
| Reader | Insufficient | Present | 403 due to authorization |
| Writer | Sufficient | Present | Allowed if request is valid |
| Anonymous | None | Missing | May be 403 before entry point due to CSRF |
| Anonymous | None | Present | Entry point handles missing authentication, usually 401 in Basic API |

WebFilter ordering and custom policies affect which condition triggers first. To test **401 on anonymous POST**, create a request with valid CSRF to eliminate the CSRF factor, rather than expecting every anonymous POST to return 401.

### 7.2. Difference Between HTTP Authorization and Method Security

With `@EnableReactiveMethodSecurity` and `@PreAuthorize`, a service or controller method can be denied even after `authorizeExchange` lets the request through. A test asserting only "missing permission returns 403" must know whether the rule resides in HTTP security, method security, or both.

A method security test must invoke the Spring-proxied bean in the context:

```java
@Service
class AuditService {
    @PreAuthorize("hasRole('AUDITOR')")
    Mono<String> viewAudit() {
        return Mono.just("audit");
    }
}
```

When `@EnableReactiveMethodSecurity` is enabled and the controller invokes the service above, test users both with and without `ROLE_AUDITOR`. Calling `new AuditService().viewAudit()` directly bypasses the AOP proxy and does not verify method security.

## 8. Form Login: When the Correct Outcome Is a Redirect

Suppose the application serves browser users, using form login without HTTP Basic. When an anonymous user accesses a protected resource, Spring Security normally redirects to the login page rather than returning an API-style 401.

**Separate illustrative configuration**, not stacked directly onto the Basic security chain in section 4:

```java
@Bean
SecurityWebFilterChain browserSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/login", "/public/**").permitAll()
            .anyExchange().authenticated())
        .httpBasic(basic -> basic.disable())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

With default form login configuration and an existing `GET /private` route:

```java
client.get().uri("/private")
    .exchange()
    .expectStatus().is3xxRedirection()
    .expectHeader()
    .valueMatches(HttpHeaders.LOCATION, ".*/login(?:\\?.*)?");
```

The key check is **the `Location` header pointing to the configured login target**. Use `is3xxRedirection()` if the contract only requires a redirect, or `isFound()` if the application commits specifically to HTTP 302. Do not treat `/login` as immutable: an app may use `/sign-in`, request-dependent redirects, or a custom authentication entry point.

If configuring a custom login page, provide the corresponding route and verify the login page itself is not protected in a way that causes a redirect loop. Spring Security can provide a default login page when form login is enabled appropriately; using a custom `loginPage(...)` normally requires the application to serve that page.

### 8.1. Redirect After Failed Login Is a Different Case

Anonymous access to a protected resource and logging in with the wrong password **are not the same flow**. The first uses the authentication entry point; the second goes through the authentication failure handler. Both may redirect, but to different destinations, such as `/login` and `/login?error`.

With form login and CSRF enabled, the login POST must carry a valid CSRF token. Use `csrf()` in `WebTestClient` when testing submission, then assert the redirect/location per application policy. A test using only `mockUser()` skips form credential processing and does not prove login success/failure handlers.

## 9. OAuth2/OIDC Login: Redirects Do Not Necessarily Point Straight to the IdP

In OAuth2/OIDC Login, an application may direct users to:

- An identity provider selection page rendered by the application.
- Spring Security's authorization initiation endpoint, typically `/oauth2/authorization/{registrationId}`.
- The IdP's actual authorization endpoint, with OAuth2 Authorization Code parameters (e.g., `client_id`, `redirect_uri`, `state`, `scope`, and PKCE if configured).

**The exact destination depends on configuration**, number of `ClientRegistration`s, login page, and handlers. Never assume every anonymous request must redirect straight to `https://idp.example...`.

A redirect test should:

1. Send GET to a protected application endpoint without Authentication.
2. Assert the redirect status per policy.
3. Assert `Location` holds a valid destination defined by the application.
4. If OAuth2 authorization actually begins, verify non-empty `state` and required redirect parameters per contract.
5. Avoid asserting the entire URL verbatim when it contains random `state`; parse the URI and compare stable components.

```java
client.get().uri("/private")
    .exchange()
    .expectStatus().is3xxRedirection()
    .expectHeader()
    .valueMatches(HttpHeaders.LOCATION, ".+");
```

The test above is only a preliminary assertion; a complete test needs to verify the `Location` target. A valid redirect to a login page does not prove authorization code exchange for tokens, ID Token verification, or UserInfo retrieval. Those steps require integration tests with a mock/controlled authorization server.

## 10. Bearer Resource Server: 401 and 403 with WWW-Authenticate

APIs protected with bearer JWT/opaque tokens have different response characteristics than form login. An endpoint requiring scope `reports.read` might use the policy:

```java
@Bean
SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/**"))
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/api/reports/**")
                .hasAuthority("SCOPE_reports.read")
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(
            Customizer.withDefaults()))
        .csrf(csrf -> csrf.disable())
        .build();
}
```

This is a **separate configuration pattern for APIs using header bearer tokens**, not applied by default to cookie/session-based endpoints. When creating this `SecurityWebFilterChain`, the context needs a `ReactiveJwtDecoder` or properly configured decoder to validate real JWTs. Never disable CSRF across all applications just because a resource uses OAuth2; policy must follow how credentials are transmitted and the application's attack surface.

Once a reactive resource server context with an appropriate decoder exists, you can test authorization using mock JWT:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get().uri("/api/reports/annual")
    .exchange()
    .expectStatus().isOk();

client.mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_profile")))
    .get().uri("/api/reports/annual")
    .exchange()
    .expectStatus().isForbidden();
```

These snippets require the `/api/reports/annual` endpoint to exist and a separate resource-server chain. `mockJwt()` sets up a mocked JWT Authentication to test **HTTP authorization**, without invoking the JWT decoder to verify signature, issuer, audience, or JWK Set.

For a request missing a bearer token:

```java
client.get().uri("/api/reports/annual")
    .exchange()
    .expectStatus().isUnauthorized()
    .expectHeader()
    .valueMatches(HttpHeaders.WWW_AUTHENTICATE, "(?i)^Bearer.*");
```

For an expired token or invalid signature, to prove **the decoder genuinely rejects**, send a raw `Authorization: Bearer ...` header through a resource server with a matching decoder/test key or JWKS stub. Do not build `mockJwt().jwt(jwt -> ...)` and assume the test proved signature and expiration validation.

### 10.1. When Does Missing Scope Produce 403?

If the JWT is authenticated and mapped authorities do not contain the required scope, `hasAuthority("SCOPE_reports.read")` denies access. Create two cases for the same endpoint: one mock JWT with this authority and one lacking it. To test whether **the `scope` claim actually converts into `SCOPE_*`**, test the converter and mapper separately; `mockJwt().authorities(...)` supplies the post-mapping result directly.

In the Bearer token protocol, when permissions are insufficient, `WWW-Authenticate` may include `error="insufficient_scope"`. Exact values depend on the error handler and context; assert this only when the application publishes and actually emits it.

## 11. Multiple SecurityWebFilterChains: Same Anonymous Request, Different Statuses

An application can serve APIs and browser UIs on the same hostname. For example:

- `/api/**` uses HTTP Basic or Bearer, so anonymous requests receive HTTP 401.
- `/portal/**` uses form login, so anonymous requests are redirected.

Chains are selected **by matcher and order**, not by merging authentication mechanisms across all chains:

```java
@Bean
@Order(1)
SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/**"))
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated())
        .httpBasic(Customizer.withDefaults())
        .formLogin(form -> form.disable())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain portalChain(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/portal/**"))
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated())
        .httpBasic(basic -> basic.disable())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

The example above illustrates chain selection principles; in a real project, ensure login paths, public resources, and login callbacks also match chains with appropriate mechanisms. If the default login page is at `/login` while the portal chain only matches `/portal/**`, add a chain or matcher to handle `/login`; do not copy the snippet into production config while omitting login support endpoints.

With a complete configuration, tests should include:

```java
client.get().uri("/api/notes")
    .exchange()
    .expectStatus().isUnauthorized();

client.get().uri("/portal/home")
    .exchange()
    .expectStatus().is3xxRedirection()
    .expectHeader()
    .valueMatches(HttpHeaders.LOCATION, ".*/login(?:\\?.*)?");
```

These two tests require **two corresponding existing routes**. Having different statuses is expected when two chains have different policies. If the API chain has a wrong `securityMatcher` or `@Order` is reversed so a catch-all chain runs first, tests should catch that change.

### 11.1. How to Detect Overly Broad Matchers

If you write `pathMatchers("/api/**").permitAll()` before `pathMatchers("/api/admin/**").hasRole("ADMIN")` within the same chain, the broad rule can render the admin rule ineffective. Likewise, placing an unmatched catch-all chain before the API chain can redirect API requests to login. Check:

| Route | Anonymous | User Lacking Permission | User with Sufficient Permission |
| --- | --- | --- | --- |
| Public API | 200 | 200 | 200 |
| Protected Basic/Bearer API | 401 | 403 if rule requires specific permission | 200 |
| Portal page requiring login | 3xx + Location | 403 if lacking permission | 200 |
| Callback/login endpoint | Per flow contract | Per contract | Per contract |

Ensure these routes are genuinely declared; never use paths without handlers to guess authorization behavior.

## 12. Role of SecurityContext and Mock Authentication in Tests

In WebFlux, `SecurityContext` follows Reactor Context. `spring-security-test` supports multiple mutators:

| Test API | Simulated Principal | What It Tests | What It Does Not Test |
| --- | --- | --- | --- |
| `mockUser("alice").roles("USER")` | Username/role | Authorization decisions from authorities | Password checking and real login |
| `@WithMockUser` | Authentication created by test listener | Method/HTTP authorization in suitable tests | Credential verification |
| `mockJwt()` | Mocked JWT Authentication | Pre-supplied authority/scope rules | JWT decoder/JWKS/signature |
| `mockOAuth2Login()` | Logged-in OAuth2 principal | Permissions from OAuth2 principal | Authorization code/token exchange |
| `mockOidcLogin()` | OIDC principal with mocked ID Token | Downstream claims and supplied permissions | ID Token/nonce/issuer validation |
| `mockOpaqueToken()` | Mocked opaque token principal | Post-introspection authorization | Real HTTP introspection |
| `csrf()` | CSRF token for mock request | WebFilter CSRF policy | Real browser cookie/cross-site policies |

Do not use `mockUser()` to predict the "wrong password returns 401" branch, because this helper always installs an authenticated fixture. Do not use `mockJwt()` to test token expiration; to test decoding, send a real bearer token through the decoder/test infrastructure.

### 12.1. When Should `@WithMockUser` Be Used?

The annotation helps multiple tests share the same identity:

```java
@Test
@WithMockUser(username = "alice", roles = "READER")
void readerCanReadDocuments() {
    client.get().uri("/api/documents")
        .exchange()
        .expectStatus().isOk();
}
```

In a Spring Test setup, ensure Spring Security Test listeners and `WebTestClient` are integrated properly. When checking effectiveness for **one specific request**, `client.mutateWith(mockUser(...))` is clearer, making it easy to compare anonymous with various permissions in the same test class.

## 13. Verifying the Exact Redirect Target, Not Just Status

With form/OAuth2 login, `is3xxRedirection()` only indicates the server requested a redirect, **not that the redirect is valid**. A misconfiguration can send users to an unintended URL or loop back to the protected endpoint itself.

Tests should inspect:

1. `Location` is present and points to the expected login/authorization endpoint.
2. Scheme, host, and path stay within the application's allowlist.
3. Redirect parameters have valid values and proper encoding.
4. If saving the original request to return after login, post-login redirects prevent open redirects.
5. No access tokens, client secrets, session IDs, or sensitive info appear in URLs outside protocol requirements.

For example, if a custom entry point guarantees redirecting to `/sign-in`:

```java
client.get().uri("/private")
    .exchange()
    .expectStatus().is3xxRedirection()
    .expectHeader()
    .valueMatches(HttpHeaders.LOCATION, ".*/sign-in(?:\\?.*)?");
```

This assertion is accurate when `/sign-in` is the configured target; if the app uses `/login` or an IdP authorization endpoint, check the matching destination. When parsing Location/URI is needed, read the header from `ExchangeResult` and use `java.net.URI` to compare path/query instead of exact-matching strings containing random values.

Do not auto-follow redirects when the test's goal is checking the entry point. If the client follows the redirect, the final status may be 200 on the login page, masking the HTTP 302 from the original endpoint.

## 14. Testing Mistakes That Easily Lead to Wrong Conclusions

**1. Anonymous returns 200 because there is no security filter.** Usually caused by plain `bindToController(...)` or omitting `.apply(springSecurity())` when binding to the application context. Verify the context has `SecurityWebFilterChain` and test anonymous on a definitively protected endpoint.

**2. Forcing a 401 assertion on an app using form login.** When unauthenticated, form login normally redirects. Align expected status and `Location` with the real entry point, or configure a dedicated API entry point if the product requires 401.

**3. Expecting 401 for every anonymous POST.** When CSRF is enabled, a POST lacking a token may get 403 before authorization. Add valid CSRF if intentionally testing the authentication branch.

**4. Concluding 403 means missing role when CSRF was not satisfied.** Use GET or ensure POST carries valid CSRF; add control tests with sufficient/insufficient roles.

**5. Checking only status and forgetting headers.** Basic/Bearer 401 usually needs `WWW-Authenticate`; redirects need `Location`. Assert headers per the authentication mechanism's contract.

**6. Creating a mock user and claiming login succeeded.** `mockUser()` skips passwords; `mockOAuth2Login()` skips the IdP; `mockJwt()` skips the decoder. Test the authentication mechanism separately with real credentials/tokens when that is the goal.

**7. Using `hasRole("ADMIN")` when fixture only has `ADMIN`.** With the default role prefix, policy requires `ROLE_ADMIN`. Use `roles("ADMIN")` or grant the exact authority per contract.

**8. Testing on non-existent URIs.** A 404 route proves neither that the request was permitted nor denied per policy; create real endpoints and test against them.

**9. Enabling multiple chains without checking ordering.** A catch-all chain can apply the wrong entry point to APIs. Test both `/api/**` and `/portal/**`, expecting different statuses/challenges/redirects.

**10. Comparing full OAuth2 URLs containing `state`.** State/PKCE can vary per request; parse the URL and compare stable parts and validity constraints.

**11. Overly broad assertions like `is4xxClientError()`.** It permits both 401 and 403 and fails to protect the endpoint contract. Use exact status codes when policy is defined.

**12. Disabling protection just to pass tests.** If hitting 403 from CSRF, supply a token for valid tests or adjust policy per threat model; never disable security or grant `permitAll()` carelessly.

**13. Mixing Servlet and Reactive.** `MockMvc` uses the Servlet filter chain, while `WebTestClient` with WebFlux uses reactive WebFilters. Do not automatically assume `@WithMockUser` or `csrf()` across the two stacks use the same static import API.

## 15. Practice Exercise Matrix

| Exercise | Setup | Expectation to Prove |
| --- | --- | --- |
| Public endpoint | `GET /public/ping` anonymous | 200 and body |
| Unauthenticated Basic API | `GET /api/documents` no credentials | 401 and `WWW-Authenticate: Basic` |
| Basic wrong password | `setBasicAuth("alice", "wrong")` | 401 |
| Basic right password | `setBasicAuth("alice", "secret")` | 200 |
| Reader lacking permission | `mockUser("alice").roles("READER")` calls admin | 403 |
| Admin with sufficient permission | `mockUser("root").roles("ADMIN")` calls admin | 200 |
| Missing CSRF | Editor POST without CSRF | 403 |
| Missing role, valid CSRF | Reader POST with `csrf()` | 403 |
| Sufficient role and CSRF | Editor POST with `csrf()` | 200 |
| Form Login | Anonymous GET protected endpoint on form chain | 3xx and `Location` to login |
| Bearer API | GET protected endpoint without bearer | 401 + Bearer challenge |
| Bearer missing scope | `mockJwt()` without `SCOPE_reports.read` | 403 |
| Multiple chains | Anonymous GET API and portal | Correct status/entry point per path |
| Method security | Call reactive bean with `@PreAuthorize` | Sufficient permission allowed, missing permission denied |

**Exercise 1 — Trace the path from status.** Using the Basic config in section 4, run the tests in section 5. Explain why `mockUser` reader accessing admin receives 403 while anonymous reading documents receives 401.

**Exercise 2 — Separate CSRF and authorization.** Keep path, user, and POST body constant; vary only the CSRF token, then vary the role. Observe both 403 errors and identify which mechanism each test proves.

**Exercise 3 — Compare Basic and Form.** Create two independent test contexts: one with only HTTP Basic enabled, the other with form login enabled. On the same protected route, assert 401/challenge on Basic and 3xx/Location on Form.

**Exercise 4 — Resource Server.** Create a dedicated Bearer chain with a test decoder. Use `mockJwt()` to test sufficient/missing scope; then send an invalid raw bearer token to verify the decoder/entry point genuinely rejects and returns 401.

**Exercise 5 — Multiple chains.** Create API and portal chains with clear matchers/ordering. Ensure tests catch cases where the portal chain mistakenly intercepts `/api/**` or the login callback is not handled by the right chain.

**Exercise 6 — Headers and redirects.** Add assertions for `WWW-Authenticate` and `Location` in each test type. When random query parameters appear, parse the URI and assert only stable constraints.

A passing submission must provide **evidence from WebTestClient that the active policy produces the exact 401, 403, or redirect** and clearly explain what triggered the response: missing authentication, missing authority, missing CSRF, or a browser-oriented authentication entry point.

## 16. References

- [Spring Security — Reactive Web Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `ServerHttpSecurity` and `SecurityWebFilterChain` configuration.
- [Spring Security — Authorize ServerHttpRequest](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `authorizeExchange` policies.
- [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `bindToApplicationContext` and `springSecurity()`.
- [Spring Security — Testing Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` and `@WithMockUser`.
- [Spring Security — Testing CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): testing CSRF with WebTestClient.
- [Spring Security — Testing OAuth2](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`.
- [Spring Security — Reactive OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): Bearer entry point and decoder.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): building clients against controllers, contexts, or HTTP servers.
