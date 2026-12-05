# Organizing Tests by Security Policy and System Boundary

When a project already has hundreds of Spring Security tests, the problem is no longer "how do we write another `MockMvc` test that returns HTTP 200?", but rather: **can the test suite catch a change that lets an unauthenticated user or someone lacking permission access data?** And if a test is green, do we know precisely **which security layer has actually been verified**?

The **Test Suites and CI** chapter of the `SPRING_SECURITY_TESTING` module addresses that question along two parallel organizational axes:

1. **Security policy:** Who is allowed to access which resource, with what authentication evidence, under what conditions, and what should the failure behavior be?
2. **System boundary:** Which components does the test actually traverse — a single method, the security filter chain, an HTTP server, a database/session store, an OAuth2/OIDC provider, a resource server, or a browser?

If you only organize by framework name (all `MockMvc` tests in one place, all `WebTestClient` tests in another), you can easily miss important policies. Conversely, if you only organize by URL without explicitly recording which components are mocked, a test using `@WithMockUser` might be mistaken as proving password verification, a test using `with(jwt())` might be mistaken as verifying JWT signatures, or a test using `oidcLogin()` might be viewed as executing the authorization code flow.

This lesson presents how to design a **security-requirement-driven test suite**, layer checks from unit to live HTTP, assign JUnit tags/Gradle tasks for CI, control data and environments, and produce clear enough evidence to review sensitive changes.

> Guiding principle: Every test must answer three questions — **which policy**, **which boundary**, and **what evidence proves that the policy still holds**.

## 1. Start from policy, not from tools

Suppose an order management application has the following requirements:

- `GET /api/public` allows anonymous access.
- `GET /api/orders` requires an authenticated user with the `SCOPE_orders.read` authority.
- `POST /api/orders` requires `SCOPE_orders.write`; if the user is logged in via a browser session, the request needs a valid CSRF token.
- `GET /api/admin` is allowed only for `ROLE_ADMIN`.
- A Bearer JWT from a trusted issuer must be valid in signature/expiration and configured validators.
- After logout, the old session must not be usable to access protected resources.
- The OAuth2 Login callback must validate `state` before using the authorization code.

These are **contracts**, not test names. From each contract we derive allow cases, deny cases, and observation points.

| Policy ID | Resource and condition | Allow case | Minimum deny case | Boundary to prove |
| --- | --- | --- | --- | --- |
| `POL-PUBLIC-01` | `GET /api/public` is public | Anonymous → 200 | No auth needed to enter | URL matcher + filter chain |
| `POL-ORDER-R-02` | Reading orders requires `SCOPE_orders.read` | Has scope → 200 | Anonymous → 401/redirect; missing scope → 403 | Authorization |
| `POL-ORDER-W-03` | Writing orders via session requires scope and CSRF | Sufficient scope + CSRF → success | No scope → 403; missing CSRF → 403 | Authorization + CSRF |
| `POL-ADMIN-04` | Admin requires `ROLE_ADMIN` | Admin → 200 | Regular user → 403 | Role mapping |
| `POL-JWT-05` | JWT only from trusted issuer | Signed JWT/valid claims → 200 | Invalid signature, expired → 401 | JWT decoder + filter |
| `POL-SESSION-06` | Logout terminates session | Login then access → 200 | Old session after logout is no longer valid | Session persistence/invalidation |
| `POL-OAUTH-07` | Callback bound to authorization request | Valid `state` → continue processing | Wrong `state` → login failure | OAuth2 filters + repository |

**Note on 401/302:** With HTTP Basic or a Bearer API, unauthenticated requests typically return **401**. With form login, unauthenticated requests may **redirect 302** to the login page. The policy must state the condition according to the application's entry point rather than enforcing 401 for every request. For 403, you must distinguish **insufficient authority** from **missing CSRF** via the test preconditions.

### 1.1. Every policy needs both positive and negative cases

A `200 OK` test only proves that one specific request is allowed. It does not detect a URL accidentally opened via `permitAll()`. For a protected endpoint, at minimum you should have:

1. **Allow:** the right principal, valid authentication evidence, sufficient authorities.
2. **Deny unauthenticated:** a request with no authentication evidence.
3. **Deny insufficient authority:** valid authentication, but insufficient role/scope.
4. **Deny invalid credential:** when the policy involves Basic/Bearer/tokens, send wrong credentials or malformed tokens to verify the provider/decoder.
5. **Deny violated protocol protection:** when involving state-changing browser requests, wrong/missing CSRF; when involving OAuth2/OIDC, `state`/`nonce`/token validation according to contract.

Not every endpoint needs all five groups. However, **you cannot skip deny cases** on sensitive paths simply because one allow case passed.

### 1.2. One assertion should prove one specific thing

For example:

```java
mvc.perform(get("/api/orders")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

This test can prove that the order-reading rule allows a principal with the appropriate authority. It does **not** prove HTTP Basic passwords, token signatures, session cookies, or the IdP token endpoint. In CI reports, describe it as an **authorization policy test**, not "JWT authentication E2E".

## 2. The second axis: which boundary is being executed?

The policy axis tells you *what needs to be protected*. The boundary axis tells you *which components the test actually runs through*.

```mermaid
flowchart TD
    P["Security policy: who is allowed to do what?"]
    P --> U["Unit: converter / provider / validator / service"]
    P --> W["Web slice or application context: filter chain + controller"]
    P --> H["HTTP integration: real server port + network client"]
    P --> E["External protocol: IdP, JWKS, introspection, DB, session store"]
    P --> B["Browser E2E: redirect, cookie policy, frontend"]
    U --> G["CI result with scope of evidence"]
    W --> G
    H --> G
    E --> G
    B --> G
```

| Tier | Common tools | Can prove | Does not automatically prove |
| --- | --- | --- | --- |
| **Unit** | JUnit, Mockito, `StepVerifier` | `AuthenticationConverter`, `AuthenticationProvider`, authority mapping, validator logic | That the filter chain is configured properly |
| **In-memory web integration** | Servlet `MockMvc`; Reactive `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` | URL rules, CSRF, security filters, handlers, exceptions, and statuses | TCP/TLS, reverse proxy, browser cookie transport |
| **Live HTTP integration** | `@SpringBootTest(RANDOM_PORT)` + `WebTestClient.bindToServer()` | Real headers/cookies over HTTP, server filters, sessions across new requests | External providers, TLS/gateway if bypassed |
| **External protocol integration** | Local HTTP stub, Testcontainers, test IdP, DB/session store | Token exchange, JWKS/issuer, opaque introspection, persistence | Production IdP/infrastructure if replaced by stubs |
| **Browser E2E** | Browser automation + test environment | Redirects, `Secure/SameSite` cookies, frontend, cross-origin | All production config if environment differs |

**Test depth does not automatically equal quality:** A unit test checking that admin privileges are not granted from a fake JWT claim can be very fast and accurate; a browser test that only checks whether a page renders can still miss an unprotected API. Choose the smallest boundary sufficient to prove the policy, then add a few integration journeys at critical seams.

### 2.1. Mock authentication differs from real credential authentication

In Servlet:

- `@WithMockUser`, `with(user(...))`, `with(jwt())`, `with(oauth2Login())`, and `with(oidcLogin())` pre-populate the authentication/principal for the test request.
- `with(httpBasic(username, password))` **creates an HTTP Basic Authorization header**. If security filters are enabled and an appropriate `httpBasic()`/provider configuration exists, the credentials pass through the application's real authentication mechanism.
- `.header("Authorization", "Bearer " + signedToken)` sends a Bearer token through the mock request; if a Resource Server and a real `JwtDecoder` are configured, the request traverses the token verification path.

In WebFlux:

- `mutateWith(mockUser())`, `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()` create a simulated security context for the in-memory test server.
- `bindToServer()` does not inject a mock security context into the remote server. To test real authentication, you must send credentials via HTTP headers/cookies and the server must have the corresponding authentication mechanism.

Do not compare two tests under the same "authentication passed" label when one bypasses the provider and the other exercises the real provider or decoder.

## 3. Designing a two-dimensional test suite structure

A suitable organization for a project with many policies is to **group tests by security capability**, then label the execution tier via class names or JUnit tags.

An example conceptual structure, without requiring changes to existing source sets:

```text
src/test/java/com/example/security/
  policy/
    PublicEndpointPolicyWebTest.java
    OrderAuthorityPolicyWebTest.java
    AdminPolicyWebTest.java
    CsrfPolicyWebTest.java
  authentication/
    BasicCredentialsWebTest.java
    JwtDecoderWebTest.java
    OpaqueIntrospectionHttpTest.java
  session/
    LoginSessionHttpTest.java
    LogoutSessionHttpTest.java
  oauth2/
    OAuth2RedirectWebTest.java
    AuthorizationCodeExchangeHttpTest.java
    OidcTokenValidationHttpTest.java
  context/
    ReactiveSecurityContextUnitTest.java
    ServletAsyncContextWebTest.java
  endtoend/
    BrowserLoginExternalTest.java
```

The meaning behind the naming:

- `OrderAuthorityPolicyWebTest` indicates this is a **policy test** at the web boundary.
- `BasicCredentialsWebTest` indicates the target is **credentials**, not attaching a mock user.
- `OidcTokenValidationHttpTest` indicates it must run **HTTP/token validation**; if it only uses `oidcLogin()`, this name misstates the scope.
- `BrowserLoginExternalTest` warns of browser/test IdP dependencies.

It is not mandatory for all `MockMvc` tests to live in the same package. One security policy may have both unit tests and live HTTP tests; the goal is for reviewers to find the evidence for a policy without having to guess from framework names.

### 3.1. Using tier tags and policy tags

JUnit Jupiter supports `@Tag`. You should distinguish two tag types:

- **Execution tier**, choosing one primary tag per class: `unit`, `web`, `http`, or `external`.
- **Policy area**, where multiple tags may be added: `authn`, `authz`, `csrf`, `session`, `jwt`, `oauth2`, `oidc`, `reactive`.

For example:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("web")
@Tag("authz")
class OrdersAuthorizationWebTest {

    @Test
    void readerWithScopeCanReadOrders() {
        // MockMvc integration test in the following section.
    }
}
```

The `authz` tag helps filter policy-related tests; the `web` tag helps CI decide when to run them. Do not use the `e2e` tag for a test that merely calls a controller with a mock principal. Tier tags should follow a stable convention and be checked during review so a class does not accidentally belong to both `web` and `http`.

### 3.2. Method names reflecting actor, action, and outcome

Good names:

```java
void anonymousCannotReadOrders();
void userWithOrdersReadScopeCanReadOrders();
void authenticatedUserWithoutReadScopeGetsForbidden();
void invalidBearerTokenIsRejectedByDecoder();
void sessionCookieAfterLogoutNoLongerAuthenticates();
void oidcCallbackWithWrongStateDoesNotExchangeCode();
```

Vague names:

```java
void securityWorks();
void testLogin();
void shouldReturn200();
void oauth2Test();
```

Good names state **a requirement that can be broken**. When CI fails, developers know which actor, which action, and which boundary is broken.

## 4. A sample policy implemented across multiple test tiers

This section uses a **Spring MVC application with HTTP Basic** as a standalone fixture. It verifies authorization, password verification, and CSRF. The JWT/OIDC examples later are independent fixtures; do not combine every authentication mechanism into the same chain and assume identical results.

### 4.1. Dependencies and configuration

Gradle Groovy DSL example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'

    // Required when using live HTTP WebTestClient with a Servlet app.
    testImplementation 'org.springframework.boot:spring-boot-starter-webflux'
}
```

Configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SampleApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasRole("EDITOR")
                .requestMatchers(HttpMethod.GET, "/api/admin")
                    .hasRole("ADMIN")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password(encoder.encode("correct"))
                .authorities(
                    "SCOPE_orders.read", "ROLE_EDITOR")
                .build(),
            User.withUsername("bob")
                .password(encoder.encode("bob-password"))
                .authorities("ROLE_VIEWER")
                .build(),
            User.withUsername("admin")
                .password(encoder.encode("admin-password"))
                .authorities("ROLE_ADMIN", "SCOPE_orders.read")
                .build()
        );
    }
}
```

In this example, Spring Security keeps **CSRF protection** enabled by default for `POST /api/orders`. This is an educational design to verify the ordering of CSRF and authorization, not a claim that every REST API using Bearer tokens needs the same configuration. For stateless APIs that only accept an Authorization header, the CSRF policy may differ; decide based on **how the browser/client automatically sends credentials**.

Controller:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SampleApiController {

    @GetMapping("/api/public")
    String publicInfo() {
        return "public";
    }

    @GetMapping("/api/orders")
    String orders() {
        return "order-list";
    }

    @PostMapping("/api/orders")
    String createOrder() {
        return "created";
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin-only";
    }
}
```

**Fixture limitations:** Hardcoded users and passwords are for tests only; production requires a proper user store/identity provider, secret protection, and account policy handling. This lesson tests how to **organize a suite**, not how to build a production authentication server.

## 5. Web tier: fast policy tests with MockMvc

The goal of this tier is to prove that `authorizeHttpRequests(...)` and CSRF rules are applied to HTTP requests, **without** forcing tests to verify passwords across every role/scope variant.

### 5.1. Testing with a simulated principal to isolate authorization

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Tag("web")
@Tag("authz")
class OrdersAuthorizationWebTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotReadOrders() throws Exception {
        mvc.perform(get("/api/orders")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void readerWithScopeCanReadOrders() throws Exception {
        mvc.perform(get("/api/orders")
                .with(user("alice").authorities(
                    new org.springframework.security.core.authority
                        .SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk())
            .andExpect(content().string("order-list"));
    }

    @Test
    void authenticatedUserWithoutReadScopeGetsForbidden()
            throws Exception {
        mvc.perform(get("/api/orders")
                .with(user("bob").roles("VIEWER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void publicEndpointDoesNotRequireLogin() throws Exception {
        mvc.perform(get("/api/public"))
            .andExpect(status().isOk())
            .andExpect(content().string("public"));
    }
}
```

**Why include both anonymous and insufficient-authority cases?** If someone accidentally changes a rule to `permitAll()`, the positive test stays green while the negative tests catch the regression.

**Why use `with(user(...))`?** We only want to verify the authority-based rule; this approach does not depend on the password encoder or authentication provider details. This is an **intentional decision**, not a shortcut allowed across every tier.

`@SpringBootTest + @AutoConfigureMockMvc` uses the security filter chain unless filters are disabled. With manual setup, you must integrate `springSecurity()`; plain `MockMvcBuilders.standaloneSetup(controller)` will not prove real URL rules.

### 5.2. Watch out for @WithMockUser and authority mapping

`@WithMockUser(roles = "ADMIN")` creates `ROLE_ADMIN` by default. It does not create `SCOPE_orders.read`. If the policy requires an exact authority, use:

```java
@Test
@WithMockUser(
    username = "alice",
    authorities = {"SCOPE_orders.read"}
)
void mockedScopeCanPassOrderReadRule() throws Exception {
    mvc.perform(get("/api/orders"))
        .andExpect(status().isOk());
}
```

Import `org.springframework.security.test.context.support.WithMockUser`. A test using `roles={"orders.read"}` creates `ROLE_orders.read`, which is **different** from `SCOPE_orders.read`. With a JWT Resource Server, scope mapping typically uses `SCOPE_...`; whereas OAuth2 Login may use a different authority mapping depending on configuration. The test must mirror the application's exact contract.

## 6. Web tier: verifying the real HTTP Basic provider and CSRF

One branch of the suite must prove that **credentials reach the filter and get verified**, rather than every test attaching a mock user.

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Tag("web")
@Tag("authn")
@Tag("csrf")
class CredentialsAndCsrfWebTest {

    @Autowired
    MockMvc mvc;

    @Test
    void correctBasicCredentialsAuthenticate() throws Exception {
        mvc.perform(get("/api/orders")
                .with(httpBasic("alice", "correct")))
            .andExpect(status().isOk())
            .andExpect(content().string("order-list"));
    }

    @Test
    void incorrectBasicCredentialsAreRejected() throws Exception {
        mvc.perform(get("/api/orders")
                .with(httpBasic("alice", "wrong"))
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void createOrderRequiresCsrfWhenPolicyEnablesIt()
            throws Exception {
        mvc.perform(post("/api/orders")
                .with(httpBasic("alice", "correct")))
            .andExpect(status().isForbidden());
    }

    @Test
    void createOrderWithCsrfAndEditorRoleSucceeds()
            throws Exception {
        mvc.perform(post("/api/orders")
                .with(httpBasic("alice", "correct"))
                .with(csrf()))
            .andExpect(status().isOk())
            .andExpect(content().string("created"));
    }

    @Test
    void validCsrfDoesNotGiveViewerEditorPermission()
            throws Exception {
        mvc.perform(post("/api/orders")
                .with(httpBasic("bob", "bob-password"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

These five cases distinguish:

- **Password/provider:** valid vs. invalid Basic credentials.
- **CSRF:** with vs. without a token for POST.
- **Authorization:** Bob has valid credentials and CSRF, but lacks `ROLE_EDITOR`.

`with(httpBasic(...))` sets the HTTP header on the MockMvc request; it does **not** pre-create an authenticated principal. Therefore, if real filters and authentication providers are configured, the test exercises the HTTP Basic authentication path. However, because MockMvc does not open a socket, it still does not test reverse proxies, TLS, or headers over the network.

`with(csrf())` generates a valid CSRF token for the MockMvc request. It verifies the CSRF filter and that the app accepts the token; it does **not** prove that a browser received the token from HTML/an endpoint and sent the right cookie/header. To test that browser/session chain, use live HTTP or browser integration.

### 6.1. Which tests should mock the provider or encoder?

You should not mock `AuthenticationManager` in every web test. If you mock it to always return success regardless of password, `incorrectBasicCredentialsAreRejected` loses its value. Conversely, if the goal is solely a handler processing domain logic for a logged-in user, there is no need to invoke BCrypt/the database hundreds of times.

A concise rule:

- **Policy/handler tests:** may simulate principal/authorities.
- **Authentication mechanism tests:** keep the real converter/filter/provider/decoder according to the boundary being verified.
- **Token issuer or external IdP tests:** stub/mock the exact component outside the boundary and document what has not yet been proved.

## 7. JWT and opaque tokens: splitting suites by trust point

A JWT Resource Server application needs a dedicated test group proving that real Bearer tokens actually enter the decoder. The same endpoint can have two kinds of tests:

| Test | Input | What it proves |
| --- | --- | --- |
| Authorization rules | `with(jwt().authorities(...))` or Reactive `mockJwt()` | Scope/role rules and handler |
| Bearer parsing | `Authorization: Bearer <value>` | HTTP filter extracts token properly |
| JWT validation | Bearer JWT signed with test key, real `JwtDecoder` | Signature, expiration, issuer, and configured validators |
| Token invalid | JWT with tampered signature, expired, wrong issuer | Resource Server rejects with 401 |
| Token valid but missing scope | Valid JWT lacking authority | 403 |
| Opaque introspection | Bearer opaque string + HTTP stub + real introspector | POST introspection, active/inactive, and scope mapping |

**Do not equate `with(jwt())` with "the JWT decoder verified the signature".** This helper is designed to build simulated authentication for testing downstream behavior. Likewise, `opaqueToken()` or `mockOpaqueToken()` does not send an HTTP introspection request.

### 7.1. Test structure that prevents mocks from hiding bugs

One way to group tests in the `authentication` package:

```text
JwtAuthorizationPolicyWebTest
  - readerTokenCanRead()
  - missingScopeCannotRead()

JwtBearerValidationWebTest
  - signedTrustedTokenIsAccepted()
  - tamperedSignatureIsRejected()
  - expiredTokenIsRejected()
  - wrongIssuerIsRejected()

OpaqueTokenIntrospectionHttpTest
  - activeTokenGetsExpectedAuthorities()
  - inactiveTokenIsRejected()
  - introspectionEndpointReceivesToken()
```

The second and third groups need specialized fixtures: signed test JWT/JWK, or a local HTTP stub for introspection. If the test environment replaces the decoder/introspector with a Mockito mock, update the evidence description accurately.

For expiration/issued-at, use an appropriate test clock or tokens generated with timestamps compatible with the validator; watch out for **clock skew**. For issuer/audience, only assert validators that are actually configured; do not assume every decoder checks all claims required by the application.

## 8. OAuth2/OIDC: organizing tests by protocol stage

An OAuth2/OIDC Client login has multiple independent trust points:

1. **Login initiation:** `GET /oauth2/authorization/{registrationId}` generates a redirect, `state`, and, if using PKCE, `code_challenge`/`S256`.
2. **Callback:** the application receives `code` and `state`; uses the appropriate session/repository to match against the initial request.
3. **Code exchange:** the OAuth2 Client sends an HTTP POST to the token endpoint.
4. **OIDC validation:** if an ID token is present, verify signature, issuer, audience, expiration, and nonce as configured.
5. **Session/authorized client:** the application stores the user session or `OAuth2AuthorizedClient`; subsequent requests use that exact data.
6. **Resource Server:** when an access token is used to call another API, the target API verifies the token according to its contract.

Name tests after the **exact stage**:

| Stage | Example test name | Evidence |
| --- | --- | --- |
| Redirect | `authorizationRedirectContainsStateAndPkceChallenge` | 302 Location has state/challenge |
| Callback binding | `wrongStateCannotCompleteLogin` | Callback rejects, does not exchange code |
| Token exchange | `validCodeTriggersTokenEndpointPost` | Stub records POST /token |
| OIDC ID token | `invalidIdTokenSignatureFailsLogin` | Real decoder/JWK rejects |
| Session | `loggedInSessionCanReadProfile` | New request with valid cookie |
| Downstream authorization | `oidcUserWithoutRequiredAuthorityIsForbidden` | 403 with simulated principal |

**Important:** `oauth2Login()`/`oidcLogin()` from spring-security-test create a logged-in principal. They are a good choice for **post-login authorization rules**, but do not run redirects, token exchanges, or real compact ID token verification. A solid suite needs both a few real protocol tests against a local IdP stub or test Authorization Server, and many fast principal/authority tests.

Do not make the PR suite depend by default on an Internet IdP with production credentials. If a test needs an external system, categorize it as `external` and specify how test credentials/infrastructure are provisioned safely.

## 9. Session, logout, and CSRF require multi-request tests

Policy tests usually handle one request at a time. However, session/CSRF have a contract **across requests**, so at least one integration journey is required:

```text
GET /api/me (not logged in)
    -> login redirect or 401
GET /csrf
    -> CSRF token + session cookie (if configured to issue cookies)
POST /login + username/password + CSRF + session cookie
    -> authenticated session / post-login cookie
GET /api/me + post-login session cookie
    -> 200, Alice
POST /logout + CSRF + same session cookie
    -> logout
GET /api/me + old cookie
    -> no longer authenticated
```

If using `MockMvc`, you can capture the `MockHttpSession` from the login result and pass it to subsequent requests. If using `WebTestClient.bindToServer()`, you must read the response `Set-Cookie` header and **explicitly send `Cookie`** in subsequent requests. Default session cookies are typically `JSESSIONID` in Servlet and `SESSION` in WebFlux, though the actual name depends on configuration.

### 9.1. Server session tests do not replace browser cookie tests

MockMvc `.session(session)` and `with(csrf())` can prove session persistence/the CSRF filter inside the Servlet pipeline. They do not prove that a browser enforces `SameSite`, `Secure`, `HttpOnly`, or domain/path rules.

A live HTTP test using `cookie(name, value)` verifies that the server accepted the cookie over HTTP, yet `WebTestClient` can still send cookies that a browser would block by policy. If the acceptance criterion is preventing cross-site cookie leakage or ensuring the browser flow, use browser automation with the proper origin/scheme.

### 9.2. Do not use @WithMockUser for post-login requests

If a test logs in and then calls:

```java
mvc.perform(get("/api/me")
        .with(user("alice")))
    .andExpect(status().isOk());
```

the result **does not prove that the session from the previous request was saved and reloaded**. To prove session behavior, the next request must carry only the issued session/cookie, without attaching a fake principal again.

## 10. Splitting the suite with JUnit tags and Gradle tasks

Once boundaries are defined, turn them into independently runnable groups:

| Tier tag | When to run | Characteristics |
| --- | --- | --- |
| `unit` | Every commit/PR | No Spring context/network needed |
| `web` | Every commit/PR | MockMvc or WebFlux mock-server; slice or full context |
| `http` | Every PR or post-build, depending on cost | `RANDOM_PORT`, local HTTP stub, DB/session test container if needed |
| `external` | Scheduled, pre-release, or under appropriate conditions | Browser/test IdP or multi-service environment |

This table is a **scheduling recommendation**, not a formal mandate for every organization. If an HTTP test protects a critical policy and runs fast, put it in the PR gate. Conversely, a very slow browser E2E test does not need to replace every small authorization test.

### 10.1. Gradle Groovy DSL configuration for JUnit Jupiter

Earlier test examples used `@Tag("web")`; you can add `@Tag("http")` for live server tests. With standard Gradle:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        includeTags 'unit', 'web'
    }

    testLogging {
        events 'failed', 'skipped'
        exceptionFormat 'full'
    }
}

tasks.register('httpIntegrationTest', Test) {
    group = 'verification'
    description = 'Run local live-HTTP security integration tests'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'http'
    }

    shouldRunAfter tasks.named('test')

    testLogging {
        events 'failed', 'skipped'
        exceptionFormat 'full'
    }
}
```

This model **keeps the shared `src/test/java` source set** and filters execution using tags. Because `test` only selects `unit`/`web`, a class **without a tier tag** can be silently skipped. You need a review rule or an additional check step to ensure every test belongs to the proper tier. Do not enable tag filtering before categorizing existing tests.

Some projects choose to create a separate `integrationTest` source set instead of using tags. That approach is also valid and helps separate dependencies/lifecycles, provided compile/runtime classpaths and resources are configured properly. Do not mix the two models without defining which tests belong to which task.

### 10.2. Local and CI execution commands

```bash
# Fast PR suite: unit + web integration
./gradlew test

# Live HTTP integration (server, cookies, HTTP tokens, local stubs)
./gradlew httpIntegrationTest

# Both groups
./gradlew test httpIntegrationTest

# Run a single test method/class for local investigation
./gradlew test --tests '*OrdersAuthorizationWebTest'
```

On Windows, use `gradlew.bat` instead of `./gradlew` when running via cmd/PowerShell. These commands are **illustrative guidelines**, not a claim that they were executed or that the example code was QA-tested in the learner's environment.

### 10.3. Tagging rules

Establish these rules:

- Each class has **exactly one execution tier tag** to avoid double selection or accidental omission.
- Multiple policy tags can be added.
- `http` tests do not call a production IdP; they only call the embedded server and local stubs/containers.
- `external` tests must document environment, secrets, cleanup, rate limits, and test data.
- If a `web` test needs external networking, reclassify it or replace the dependency with a stub having a clear contract.
- If a `unit` test starts a Spring context via `@SpringBootTest`, it is no longer a unit test under this definition.

The key point is that **a tier tag reflects the actual execution boundary**, not an aspiration for speed.

## 11. CI pipeline: checking policies on a controlled cadence

A CI pipeline can execute as follows:

```mermaid
flowchart LR
    C["Pull Request"]
    C --> S["Compile + Unit/Web Security Tests"]
    S --> H["Live HTTP Integration Tests"]
    H --> R["JUnit Reports + Scrubbed Logs"]
    R --> G{"All policy gates pass?"}
    G -->|Yes| P["Allow review/merge per workflow"]
    G -->|No| F["Block + investigate regression"]
    N["Nightly / pre-release"] --> E["External OAuth2/OIDC + Browser E2E"]
    E --> R
```

Not every test has to run in one giant job. Separate jobs make it easier to see which layer failed and to choose appropriate concurrency levels.

### 11.1. Illustrative GitHub Actions example

Assuming the repository already has the Gradle Wrapper and the Gradle tasks from the previous section:

```yaml
name: Security Tests

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  security-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 25

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Unit and web security policies
        run: ./gradlew --no-daemon test

      - name: Live HTTP security integration
        run: ./gradlew --no-daemon httpIntegrationTest

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: security-test-reports
          path: |
            **/build/test-results/**
            **/build/reports/tests/**
          if-no-files-found: warn
```

This is a **reference configuration template** and must be adapted to the repository's JDK version, Gradle version, action versions, and security policy. In real systems, pin third-party actions to reviewed commit SHAs and grant minimal permissions to the workflow. Do not put production credentials in YAML or print raw tokens/session cookies in test reports.

If either Gradle command fails, the job must fail. `if: always()` on the upload step only preserves reports for investigation; it does **not** turn failed test results into passes. When using multiple modules/Gradle subprojects, ensure the report glob paths cover the outputs of the modules under test.

### 11.2. Running external suites separately

Tests calling an external IdP or browser may need OAuth client credentials, callback URLs, TLS, test accounts, and cleanup. Set up a scheduled or pre-release job with a dedicated environment/secrets:

- Use only a **test tenant/client** with least privilege.
- Do not grant PRs from untrusted sources access to sensitive secrets.
- Do not let login/refresh/revocation tests affect production accounts.
- Do not ignore failures simply because a test is "flaky"; if a suite is quarantined, record the temporarily lost coverage and a remediation deadline.
- Configure bounded retries for infrastructure issues, never masking real authentication or authorization failures.

An external test that does not run on PRs **does not count as PR verification of that external integration**. CI reports must clearly state which suites ran and which did not.

## 12. Controlling sources of flakiness in security tests

Security integration tests easily become flaky because they depend on time, session state, ports, keys, networking, or test ordering.

### 12.1. Data and session independence

Each test should create the fixtures it needs:

- Explicit Alice/Bob users and authorities.
- Session cookie obtained from the test's own login response.
- CSRF token from the matching session/repository.
- Test JWT/keys generated and verified consistently within the test context.
- Dedicated authorization request/state/nonce per OAuth2/OIDC flow.
- Isolated DB/schema/test tenant; transaction rollbacks must be compatible with live HTTP/server threads.

Do not let a "login Alice" test run first so another test can rely on a leftover session. JUnit does not guarantee execution order in the way tests with implicit state dependencies expect.

### 12.2. Time, JWT exp, and clock skew

JWT `exp` and `nbf` depend on time; OIDC ID tokens and OAuth2 access tokens do as well. A test that uses a long `Thread.sleep(...)` waiting for a token to expire is both slow and flaky.

Prefer:

- Token fixtures whose timestamps are built from a controllable `Clock`/time source.
- Validators reading the same test clock, or tokens placed far enough outside the skew boundary.
- Specific assertions: expired token → 401, valid-but-low-scope → 403.
- Not assuming every decoder checks `aud` if the application has not configured an audience validator.

### 12.3. Random ports and local HTTP stubs

Live HTTP tests should use `RANDOM_PORT` or dynamic ports from MockWebServer/WireMock. Do not hardcode `localhost:8080` and have CI jobs compete for the same port.

When using a local stub for `/token`, `/jwks`, or `/introspect`:

- Pass the dynamic base URI into the application context before constructing the client registration/decoder/introspector.
- Reset recorded requests and queued responses between tests if sharing a server.
- Document whether the test is **verifying the outbound HTTP request** or **trusting a stubbed response**; a stub returning 200 does not prove that a real external provider verified credentials.
- Shut down servers/containers when finished; prevent leftover resources from affecting other suites.

### 12.4. Parallelism, global security state, and SecurityContext

In Servlet, `SecurityContextHolder` typically uses `ThreadLocal`, and test security listeners clear state per lifecycle. However, if a test calls `SecurityContextHolder.setStrategyName(...)`, uses static variables, custom pools/threads, or mutates a shared SecurityContext, leaks across tests can occur.

In Reactive, `Reactor Context` follows the subscriber/subscription; do not use ThreadLocal to pass identity implicitly across operators. When testing scheduler switches or `@Async`/executors, add negative Alice/Bob/no-context cases instead of only asserting that a single request is allowed.

A suite enabled for parallel execution must verify the independence of data, sessions, and mocks. Do not enable maximum concurrency immediately if fixtures use shared mutable state or static HTTP stub queues.

## 13. "False green tests": common omissions

### 13.1. Disabling security filters

```java
@AutoConfigureMockMvc(addFilters = false)
```

If the goal is URL protection, this configuration disables evidence from the security filter chain. The controller can return 200 even if `SecurityFilterChain` is broken. Use filter-disabled tests only when intentionally testing a controller in isolation; name it a controller test, not a security integration test.

### 13.2. Mocking the entire AuthenticationManager

If `AuthenticationManager.authenticate(...)` is mocked to always return Alice, a wrong-password test no longer verifies password checking. That can be suitable for a converter/filter delegation unit test, but is insufficient for authentication HTTP integration.

### 13.3. Attaching @WithMockUser and concluding session persistence works

A simulated principal is injected directly per test method. It does not prove POST login, session fixation, `Set-Cookie`, or subsequent requests using the cookie. Session tests require two or more causally linked requests.

### 13.4. Treating JWT/OIDC helpers as cryptographic tests

`with(jwt())`, `mockJwt()`, and `oidcLogin()` bypass the real decoder/validation in their standard helper usage. If the policy states "issuer and signature must be valid", you must send a signed token to the decoder/resource server or execute a real OIDC callback with test JWKs.

### 13.5. Asserting only 302 or 403

Both successful and failed form logins can redirect. Both a POST missing CSRF and a user lacking a role can return 403. Establish **preconditions** and assert the redirect target, authentication state, cookie/session, or outbound request where needed.

### 13.6. Running an overly narrow subset without detecting skipped tests

If Gradle uses `includeTags 'unit','web'`, an untagged class may not run. Have a convention or CI check to detect test classes missing a tier tag; when changing grouping rules, compare discovered/executed/skipped test counts against a baseline and investigate any large shifts.

### 13.7. Using coverage percentage instead of security policy coverage

High line coverage does not prove that 401/403 or token validation were tested. A `permitAll()` endpoint can still achieve 100% controller line coverage. Maintaining a policy ID → positive/negative tests → boundary matrix is more useful evidence than a bare coverage percentage.

## 14. Evaluating suite quality by evidence rather than test count

A simple dashboard might record:

| Policy ID | Unit | Web | HTTP | External | Negative cases | Status |
| --- | --- | --- | --- | --- | --- | --- |
| POL-ORDER-R-02 | Not required | Allow/deny | Basic header | Not needed | Anonymous + missing scope | Pass when all required tests are green |
| POL-ORDER-W-03 | Optional mapper test | CSRF + role | Browser session if applicable | Not needed | Missing CSRF + missing role | Pass when all branches covered |
| POL-JWT-05 | Validator logic | Bearer decoder | Live HTTP optional | Test JWK if needed | Bad signature + expired + wrong issuer | Pass when real decoder runs |
| POL-SESSION-06 | Low value | Login/logout session | Cookie round-trip | Browser if policy requires | Old cookie after logout | Pass when test crosses real boundary |
| POL-OAUTH-07 | State repository logic | Redirect/state | Token endpoint stub | Test IdP per contract | Wrong state + invalid code | Pass when filter/callback run |

This dashboard is a **responsibility map**, not a table demanding tests at every tier for every policy. If every policy requires a browser E2E test, the suite becomes slow and brittle. If every policy has only unit tests, configuration mistakes in the security filter chain can slip through.

### 14.1. Test reports should state the scope of evidence

A quality CI report should answer:

- Which suites ran: `unit`, `web`, `http`, `external`?
- Which tests failed and which policy IDs are impacted?
- Which mocks were used to construct authentication?
- Did token/cookie requests go over real HTTP or only in memory?
- Were external tests executed or skipped due to missing environment?
- Are any flaky/quarantined tests reducing policy coverage?

Do not report "Spring Security E2E passed" if the job only ran `@WithMockUser` tests.

### 14.2. Securing CI diagnostic data

JUnit XML, application logs, Gradle output, and HTTP stub recordings may contain:

- Passwords or Basic headers.
- Bearer access/refresh tokens.
- Session IDs, `Set-Cookie`/`Cookie`.
- OAuth client secrets, authorization codes, PKCE verifiers.
- Fixture private signing keys.

Filter or redact this data when storing artifacts, limit report retention, and restrict access. For token tests, prefer asserting metadata/claims and effects rather than printing raw tokens into failure messages.

## 15. Review checklist when security policies change

When a pull request modifies `SecurityFilterChain`, `SecurityWebFilterChain`, `AuthenticationProvider`, JWT validators, or OAuth2 Client config, reviewers can use this checklist:

- [ ] Identify the modified policy ID/actor/resource.
- [ ] There is an **allow** test for a valid principal.
- [ ] There is a **deny anonymous** test on protected endpoints.
- [ ] There is a **deny insufficient authority** test when role/scope rules exist.
- [ ] If the authentication mechanism changed, there is a test sending real credentials/tokens through the provider/decoder.
- [ ] If state-changing browser requests exist, CSRF is preserved or an alternative configuration rationale is reviewed.
- [ ] If session/login/logout changed, there is a multi-request test using real cookies or mock sessions at the appropriate boundary.
- [ ] If an OAuth2/OIDC flow changed, there are redirect/state/code exchange/ID token tests matching the changed part.
- [ ] Tests carry valid tier tags and run in the appropriate CI gate.
- [ ] No fixtures use production secrets, uncontrolled external networks, or hide bugs with `permitAll()`.
- [ ] CI reports accurately reflect the suites that ran and any external parts that did not run.

This checklist is a review mechanism, not a substitute for security threat modeling. Sensitive policies may additionally require IDOR/ownership checks (user A cannot read user B's private resources), audit logging, rate limiting, tenant isolation, and other boundaries per product design.

## 16. Capstone exercise: building a CI-ready security test suite

Suppose an application has two endpoints:

- `GET /api/orders`: requires `SCOPE_orders.read`.
- `POST /api/orders`: requires `ROLE_EDITOR` and CSRF if using a browser session.

Follow these steps:

1. **Write a policy matrix:** specify anonymous, Alice (read/write), Bob (insufficient permissions), HTTP method, expected status, and the component that must be tested.
2. **Web authorization suite:** use `MockMvc.with(user())` or `@WithMockUser` to test allow, anonymous deny, and scope/role deny. Add `@Tag("web")`.
3. **Credential/CSRF suite:** send `with(httpBasic("alice","correct"))`, testing valid/invalid passwords; for POST, separate missing CSRF from missing role. Do not mock `AuthenticationManager` in this suite.
4. **Live HTTP suite:** start the server on a random port, use `WebTestClient.bindToServer()` to send real Basic headers or cookies/sessions according to the chosen mechanism. Add `@Tag("http")`.
5. **JWT/OAuth2 extension:** if the app has a Resource Server, add real signed JWT tests via Bearer headers, including invalid signature/expiry. If it has OAuth2/OIDC Login, add corresponding redirect/state/callback and token endpoint stub tests.
6. **Gradle tasks:** configure `test` for `unit`/`web` and `httpIntegrationTest` for `http`; confirm no class is accidentally skipped for lacking a tag.
7. **CI workflow:** run both tasks in the PR gate, retain reports on failure, split external suites into a separate job, and provide no production credentials.
8. **Mutation check:** temporarily change `hasAuthority("SCOPE_orders.read")` to `permitAll()` on a test branch and verify that the **negative test turns red**. Revert afterwards; this is a simple check that the suite actually catches security regressions.

**Completion criteria:** The learner can trace from a security rule to specific positive/negative tests, state the execution boundary of each test, and organize CI so that critical authentication/authorization failures fail the pull request. A test passing via a simulated principal must be described as an **authorization test**; a test meant to prove passwords, session cookies, JWT signatures, OIDC callbacks, or introspection must execute through the corresponding mechanism. **Suite quality lies in its ability to prove and detect policy violations, not merely in test count or line coverage percentage.**
