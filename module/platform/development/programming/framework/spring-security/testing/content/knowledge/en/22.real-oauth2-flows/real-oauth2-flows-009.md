# Never Alter Production Configuration Just to Make Tests Convenient

An OAuth2 test can easily turn "green" if the application only has to pass a relaxed security layer: opening every endpoint with `permitAll()`, skipping `state` checks, disabling CSRF, replacing `SecurityFilterChain` with a fake bean, or letting a controller accept a test-fabricated principal directly. Yet such a result does not prove that **the real running application** can complete login and protect resources.

In the **Real OAuth2 Flows** chapter of the **SPRING_SECURITY_TESTING** module, the goal is to verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on the principle of **keeping production security policies intact and substituting only external dependencies within test scope**. We will use `MockMvc` to run the real `SecurityFilterChain`, simulate the Authorization Server on localhost, and understand clearly when `oauth2Login()`/`oidcLogin()` are only quick checks.

## 1. Why Shouldn't You Modify Production Code to Make Tests Easy to Run?

Suppose the production application has the following requirements:

- `GET /private` is restricted to authenticated users.
- OAuth2 Authorization Code starts at `GET /oauth2/authorization/corporate`.
- Authorization responses arrive at `/login/oauth2/code/corporate`.
- Exchanges the authorization code with the token endpoint; fetches user info per provider configuration.
- Maintains `state` to bind the callback to the initiated authorization request, while enforcing mechanisms such as PKCE, nonce (when using OIDC), token validation, and session rules per configuration.

If, because setting up an Authorization Server in tests feels inconvenient, you change it to:

```java
// ANTI-PATTERN: modifying main configuration so every test passes.
.authorizeHttpRequests(auth -> auth
    .anyRequest().permitAll())
```

then a `GET /private -> 200` test no longer measures the login requirement. Similarly, disabling security filters in MockMvc or bypassing callback validation causes the test to skip the very behavior under test.

| Action Done "For Test Convenience" | Problem Introduced | Alternative |
| --- | --- | --- |
| Change `/private` from `authenticated()` to `permitAll()` | Endpoint protection is no longer tested | Keep the filter chain intact; supply authenticated requests via helpers or the real flow |
| Add `if (testProfile) return success` in controller/login handler | Production runtime carries an authentication bypass branch | Use `@TestConfiguration`, test properties, and an external mock Authorization Server |
| Skip `state`/PKCE/nonce checks to make callbacks easier to wire | Fails to test response-swap defenses and critical safeguards | Extract `state` from the real redirect; let filters validate the callback |
| Disable all CSRF for requests just because test POSTs got 403 | Masks CSRF bugs on features that need protection | Use `.with(csrf())` on POST forms requiring CSRF; test CSRF tokens explicitly |
| Hardcode mock server URL or client secret into production `application.yml` | Test artifacts leak into operational configuration | Override URLs/credentials via `@DynamicPropertySource` or `application-test.yml` |
| Mock `SecurityFilterChain` or omit `springSecurity()` in MVC tests | Filters, redirects, and exception handling do not run properly | Integrate `MockMvc` with Spring Security, e.g., `@AutoConfigureMockMvc` |
| Use `oauth2Login()` for every test and call it "full flow" | Helper pre-creates Authentication; does not test authorization code exchange | Add tests running real initiation redirect, callback, token, and user info via a local mock server |

What you **may replace in tests** is the environment and external dependencies: Authorization Server host, test client credentials, HTTP mock server, clock/test data, and intentional mock adapters at integration seams. The application's authorization rules, login filters, and endpoint contracts should remain identical to production.

## 2. Three Testing Tiers for Three Distinct Goals

Not every test needs to start an Authorization Server; choose the right test tier for what you intend to prove.

| Tier | Tools | What It Verifies | What It Does Not Yet Prove |
| --- | --- | --- | --- |
| Controller/authorization | `MockMvc` + `oauth2Login()`, `oidcLogin()`, `@WithMockUser` | Routes, roles/authorities, logic with an already-authenticated principal | OAuth2 redirect, `state` storage, token exchange, UserInfo, ID token verification |
| Servlet OAuth2 integration | `@SpringBootTest` + `@AutoConfigureMockMvc` + HTTP mock Authorization Server | Real filters, redirects, session, `state`, callback handling, token/UserInfo endpoint calls | Browser login behavior and full compatibility with a real provider |
| Production-like end-to-end | Browser + dedicated test Authorization Server/tenant | Cookies/SameSite, reverse proxy, HTTPS, redirect URI, PKCE/OIDC, and full user journey | Cannot guarantee external provider configs won't change after the test |

Example of a **valid** test with a mocked identity:

```java
mvc.perform(get("/private").with(oauth2Login()))
    .andExpect(status().isOk());
```

This test attaches a mocked `OAuth2AuthenticationToken` and `OAuth2User` to the request. It is useful for verifying that a logged-in user can access `/private`. It **sends no request to the Authorization Server** and does not prove that `/login/oauth2/code/{registrationId}` works.

The practice exercise below picks the second tier: keeping the production `SecurityFilterChain` intact, mocking **only the Identity Provider's HTTP endpoints**, and letting Spring Security process OAuth2 Authorization Code along its real path.

## 3. Illustrative Production Configuration: Kept Unchanged During Tests

Suppose a Spring Boot Servlet application already has `@SpringBootApplication`. Required dependencies:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
```

Example `application.yml` for Authorization Code OAuth2 Login:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          corporate:
            provider: corporate
            client-id: ${OAUTH_CLIENT_ID}
            client-secret: ${OAUTH_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: profile
        provider:
          corporate:
            authorization-uri: https://login.example.test/oauth2/authorize
            token-uri: https://login.example.test/oauth2/token
            user-info-uri: https://login.example.test/oauth2/userinfo
            user-name-attribute: sub
```

URLs under `.example.test` are illustrative only; in production, configure per the real provider and supply secrets via environment variables or a secret manager. The example uses plain OAuth2 UserInfo to focus on Authorization Code. With **OIDC**, you must add `openid`, ID tokens, `nonce`, and verify issuer/signature/audience per provider; an ID token cannot be replaced by a simple UserInfo JSON.

Application security configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers("/private").authenticated()
                .anyRequest().denyAll())
            .oauth2Login(Customizer.withDefaults())
            .build();
    }
}
```

Controller to protect:

```java
import java.security.Principal;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PrivateController {

    @GetMapping("/private")
    String privatePage(Principal principal) {
        return principal.getName();
    }

    @GetMapping("/health")
    String health() {
        return "ok";
    }
}
```

Here:

- `/health` is accessible anonymously.
- `/private` executes only after Spring Security has established a valid Authentication.
- `/oauth2/authorization/corporate` and callback `/login/oauth2/code/corporate` are handled by **Spring Security's OAuth2 filters** before requests reach any controller.
- `state` and session-based `OAuth2AuthorizationRequest` storage belong to OAuth2 Login; never add "skip state if test" code to the application.

When `oauth2Login()` is enabled, Spring Security defaults to `OAuth2AuthorizationRequestRedirectFilter` for authorization initiation and `OAuth2LoginAuthenticationFilter` for callbacks. If the application has customized the default endpoints, tests must follow the real endpoints rather than editing production code to match an example.

## 4. Override Only the Authorization Server Connectors in Tests

A trustworthy test must keep the exact same `SecurityFilterChain`, controllers, redirect handling, and session policy, moving only the Authorization Server to a local server.

Typical test layout:

```text
src/main/
  java/.../WebSecurityConfig.java       # Keep unchanged
  java/.../PrivateController.java       # Keep unchanged
  resources/application.yml             # Production configuration

src/test/
  java/.../OAuth2AuthorizationCodeFlowTests.java
       @SpringBootTest
       @AutoConfigureMockMvc
       @DynamicPropertySource          # Override host and credentials strictly for tests
       MockWebServer                    # Token + UserInfo responses
```

In tests, `MockWebServer` listens on a random localhost port, e.g., `http://127.0.0.1:49231`. `@DynamicPropertySource` supplies that port to the properties:

```text
spring.security.oauth2.client.provider.corporate.authorization-uri
spring.security.oauth2.client.provider.corporate.token-uri
spring.security.oauth2.client.provider.corporate.user-info-uri
```

We also supply **test-only** client ID and client secret in test sources; never read production secrets or edit the main `application.yml`. Crucially, `registrationId` remains `corporate`, `redirect-uri` remains `{baseUrl}/login/oauth2/code/{registrationId}`, and `authorization-grant-type` remains `authorization_code`.

For providers configured via `issuer-uri` or OIDC discovery, overriding properties may trigger automatic metadata/JWKS fetching. In that case, serve metadata and JWKS from the mock server or use an appropriate test tenant; never strip out ID token verification just to make tests run fast.

## 5. MockMvc Running Real Redirect, Callback, Token Exchange, and UserInfo

The test uses `MockWebServer` to simulate **both outbound HTTP requests**: exchanging the authorization code for an access token and reading UserInfo. `MockMvc` runs the real filter chain and MVC inside the application; without a browser, the test plays the browser's part—receiving the redirect and invoking the callback with the right session/`state`.

Java 17+, Spring Boot 3.x, Spring Security 6.x example:

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.util.UriComponentsBuilder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
    "spring.security.oauth2.client.registration.corporate.client-id=test-client",
    "spring.security.oauth2.client.registration.corporate.client-secret=test-secret"
})
@AutoConfigureMockMvc
class OAuth2AuthorizationCodeFlowTests {

    // Single server shared across the class; cases here run sequentially.
    private static final MockWebServer idp = startMockIdp();

    @Autowired
    MockMvc mvc;

    private static MockWebServer startMockIdp() {
        try {
            MockWebServer server = new MockWebServer();
            server.start();
            return server;
        } catch (IOException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    @DynamicPropertySource
    static void localAuthorizationServer(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.client.provider.corporate.authorization-uri",
            () -> idp.url("/authorize").toString());
        registry.add(
            "spring.security.oauth2.client.provider.corporate.token-uri",
            () -> idp.url("/token").toString());
        registry.add(
            "spring.security.oauth2.client.provider.corporate.user-info-uri",
            () -> idp.url("/userinfo").toString());
    }

    @AfterAll
    static void closeMockIdp() throws IOException {
        idp.shutdown();
    }

    @Test
    void authorizationCodeFlowCreatesAnAuthenticatedSession()
            throws Exception {

        // 1. Unauthenticated: endpoint is protected.
        mvc.perform(get("/private"))
            .andExpect(status().is3xxRedirection());

        // 2. Start flow: application generates authorization request and state.
        MvcResult start = mvc.perform(
                get("/oauth2/authorization/corporate"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        String location = start.getResponse().getRedirectedUrl();
        assertThat(location).startsWith(
            idp.url("/authorize").toString());

        String state = UriComponentsBuilder
            .fromUriString(location)
            .build()
            .getQueryParams()
            .getFirst("state");

        assertThat(state).isNotBlank();

        MockHttpSession session =
            (MockHttpSession) start.getRequest().getSession(false);
        assertThat(session).isNotNull();

        // 3. Local Authorization Server returns a token for the test code.
        idp.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {
                  "access_token": "local-access-token",
                  "token_type": "Bearer",
                  "expires_in": 600,
                  "scope": "profile"
                }
                """));

        // 4. Spring OAuth2 Client calls UserInfo with the received access token.
        idp.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {
                  "sub": "alice",
                  "name": "Alice Example"
                }
                """));

        // 5. Simulate the browser redirecting back to the registered callback.
        MvcResult callback = mvc.perform(
                get("/login/oauth2/code/corporate")
                    .session(session)
                    .param("code", "sample-authorization-code")
                    .param("state", state))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        // Re-acquire session after login: session ID may have changed
        // due to Spring Security's session fixation protection strategy.
        MockHttpSession authenticatedSession =
            (MockHttpSession) callback.getRequest().getSession(false);
        assertThat(authenticatedSession).isNotNull();

        // 6. Subsequent request is handled with the principal from UserInfo.
        mvc.perform(get("/private").session(authenticatedSession))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));

        // 7. Confirm the real application called the token endpoint.
        RecordedRequest tokenRequest =
            idp.takeRequest(1, TimeUnit.SECONDS);
        assertThat(tokenRequest).isNotNull();
        assertThat(tokenRequest.getMethod()).isEqualTo("POST");
        assertThat(tokenRequest.getPath()).isEqualTo("/token");
        assertThat(tokenRequest.getBody().readUtf8())
            .contains("grant_type=authorization_code")
            .contains("code=sample-authorization-code");

        // 8. UserInfo request must carry the right test Bearer token.
        RecordedRequest userInfoRequest =
            idp.takeRequest(1, TimeUnit.SECONDS);
        assertThat(userInfoRequest).isNotNull();
        assertThat(userInfoRequest.getPath()).isEqualTo("/userinfo");
        assertThat(userInfoRequest.getHeader("Authorization"))
            .isEqualTo("Bearer local-access-token");
    }

    @Test
    void callbackWithWrongStateIsRejected() throws Exception {
        MvcResult start = mvc.perform(
                get("/oauth2/authorization/corporate"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        String location = start.getResponse().getRedirectedUrl();
        String originalState = UriComponentsBuilder
            .fromUriString(location)
            .build()
            .getQueryParams()
            .getFirst("state");

        assertThat(originalState).isNotBlank();
        MockHttpSession session =
            (MockHttpSession) start.getRequest().getSession(false);

        mvc.perform(get("/login/oauth2/code/corporate")
                .session(session)
                .param("code", "sample-authorization-code")
                .param("state", originalState + "-altered"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login?error"));
    }
}
```

**Note when using the example verbatim:** the tests share a mock server with a response queue; they must run sequentially. If the test runner executes in parallel, design an isolated server/response dispatcher per test or prevent parallel execution on this class so responses are never swapped. Each HTTP request to the mock server must correspond to a concrete response.

### Key Observations

| Stage | Test Evidence Collected | Conclusion Allowed |
| --- | --- | --- |
| Initial `GET /private` | Redirects to login per configuration | Endpoint is protected when unauthenticated |
| `GET /oauth2/authorization/corporate` | HTTP 302 to `/authorize`, with `state` | Filter creates the authorization request |
| Callback bringing the same session and `state` | HTTP 302 after callback handling | Filter accepts callback matching the authorization request |
| `POST /token` request from server | Has `grant_type=authorization_code` and `code` | Application performs token exchange over HTTP |
| `GET /userinfo` request from server | Carries `Authorization: Bearer local-access-token` | Application uses the obtained access token to fetch UserInfo |
| `GET /private` after callback | HTTP 200 and principal `alice` | Post-login session holds an accepted authentication |
| Callback with wrong `state` | Redirects to `/login?error` | Forged/mismatched callback does not complete login under this configuration |

The test did not need to change a single method of `WebSecurityConfig`. If someone removes `oauth2Login()`, allows public access to `/private`, or alters the controller to return a fixed principal, the corresponding assertions will fail.

### Why Don't We Need to Hit a Real HTTP GET /authorize?

When initiating the flow, Spring Security builds the redirect URL to the Authorization Server. In a browser, the user logs in/consents on the `/authorize` page and gets redirected back to the callback. In `MockMvc`, the test receives the `Location` and **simulates the browser returning** with a test code and the real `state`. Therefore, the test genuinely exercises **the application's authorization request creation and callback/token/UserInfo handling**, though it has not yet tested the Authorization Server's login/consent screen or code-issuance rules. To test those parts, use browser E2E against a test Identity Provider.

### When the Authorization Server Returns a Token Exchange Error

If the Authorization Server rejects the code (e.g., `invalid_grant`), it must never be treated as a successful login. You can add a test:

```java
@Test
void invalidAuthorizationCodeDoesNotLogUserIn() throws Exception {
    MvcResult start = mvc.perform(
            get("/oauth2/authorization/corporate"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    String location = start.getResponse().getRedirectedUrl();
    String state = UriComponentsBuilder.fromUriString(location)
        .build().getQueryParams().getFirst("state");
    MockHttpSession session =
        (MockHttpSession) start.getRequest().getSession(false);

    idp.enqueue(new MockResponse()
        .setResponseCode(400)
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {"error": "invalid_grant"}
            """));

    mvc.perform(get("/login/oauth2/code/corporate")
            .session(session)
            .param("code", "rejected-code")
            .param("state", state))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/login?error"));
}
```

Place this test in the **same `OAuth2AuthorizationCodeFlowTests` class** to reuse `mvc` and `idp`. It measures how the application handles rejection from the token endpoint, though it does not prove that the real Authorization Server enforces the same single-use code, code lifetime, redirect URI, or PKCE rules.

## 6. Security Properties That Must Never Be Relaxed

### State, Session, and Callback

`state` binds the response to the initiated OAuth2 request; `OAuth2AuthorizationRequest` is typically saved in HttpSession under the default Servlet configuration. Tests must extract `state` from the **real redirect** and use the **same session** for the callback. If a test hardcodes `state=abc` or refreshes the session mid-flow, the test can fail precisely because the security mechanism is working properly.

Never add an option to skip `state` validation in production to fix a failing test. Fix how the test captures and uses `state`.

### PKCE

PKCE (Proof Key for Code Exchange) binds the authorization code to the secret `code_verifier` of the client that initiated the flow. Whether PKCE is used and how `code_challenge` is transmitted depend on client registration and provider configuration. If production enables PKCE, tests must keep it enabled and may verify that the redirect contains `code_challenge`/`S256` method while the token request carries `code_verifier`. Never disable PKCE just because a mock Authorization Server does not understand it yet; configure the mock server to accept or validate the appropriate parameters.

### OIDC: nonce, ID Token, Issuer, Audience, and Signature

The example above uses OAuth2 Login with UserInfo; OIDC adds `scope=openid` and an ID token. With OIDC, Spring Security must verify the ID token using provider keys and claims such as issuer/audience, timestamps, and nonce per relevant mechanisms. In real OIDC tests, the mock provider must issue validly signed ID tokens and matching JWKS, or use a test OIDC provider. Using `oidcLogin()` helps write fast authorization tests, but it **is not proof** that ID token signatures and nonces are verified during the callback flow.

### CSRF Is Not the Same Thing as State

CSRF tokens in Spring Security protect state-changing requests such as form POSTs. OAuth2 `state` binds the authorization response to the authorization request. The two mechanisms solve related yet distinct problems. If a POST test needs CSRF, use:

```java
mvc.perform(post("/profile")
        .with(csrf())
        .param("displayName", "Alice"))
    .andExpect(status().is3xxRedirection());
```

This is solely a syntax example, assuming the application has a POST `/profile` endpoint with a redirect response by design. Never add `.csrf(csrf -> csrf.disable())` to the main `SecurityFilterChain` just to make a test POST pass. Standard OAuth2 callbacks in the example are GET requests protected by the state mechanism; do not blindly apply POST form rules to every callback.

### Redirect URI and Reverse Proxy Environments

The `redirect_uri` value must match provider registration and the application's public address. In MockMvc, `{baseUrl}` is typically constructed from the test request; in environments with a reverse proxy, HTTPS, or path prefixes, valid forwarded-headers configuration may be needed. Never change the production redirect URI to localhost to "win" a test; provide a dedicated test registration or configure a test address matching the test Identity Provider.

## 7. What to Override, What to Keep Intact?

| Component | How to Handle in Tests | Reason |
| --- | --- | --- |
| `SecurityFilterChain` | Use the application's actual bean | Verifies the real policy and filter chain being deployed |
| `authorizeHttpRequests`, method security | Keep unchanged | Avoids false 200 results when an endpoint must be blocked |
| `oauth2Login()` and callback processing | Keep unchanged | Tests the real flow and `state` protection |
| `ClientRegistration.registrationId` | Keep same as production when possible | Tests the exact endpoint/registration |
| Authorization/token/UserInfo URLs | Override to localhost via test properties | Allows real HTTP calls without external provider dependency |
| Client ID, client secret | Use dedicated test values | Never use production secrets |
| UserInfo/token responses | Controlled mocks | Isolates success and failure cases |
| `OAuth2AuthorizationRequestRepository` | Keep production implementation in integration tests | Preserves `state` storage and verification policy |
| Clock and lifetime data | Isolate when needed | Keeps expiration/clock-skew tests deterministic |
| Browser, cookies, SameSite, proxy | Test with dedicated E2E tests | MockMvc does not fully simulate network/browser behavior |

If a test demands replacing `SecurityFilterChain`, ask yourself whether you want to **unit test a controller** or **integration test OAuth2 Login**. For controller unit tests, mocking Authentication is reasonable; just name and scope conclusions accurately. For login integration tests, altering the security logic itself must be reconsidered.

## 8. Common Errors and How to Investigate

| Symptom | What to Check First | Resolution |
| --- | --- | --- |
| `GET /private` returns 200 even when not logged in | Endpoint has `permitAll()` or test attached a principal | Send an anonymous request through the real filter chain and assert denial |
| `/oauth2/authorization/corporate` does not return 302 | Wrong registration ID, missing `oauth2Login()`, no filter | Check registration `corporate`, path, and `SecurityFilterChain` |
| Callback returns `/login?error` even though token response is 200 | Wrong `state`/session, invalid token/UserInfo JSON, provider mismatch | Check `Location`, same session, test logs with sensitive data masked, and mock server requests |
| No request reaches the token endpoint | Callback blocked before token exchange, wrong `state` | Check `state`, callback path, and session |
| Token endpoint called, yet UserInfo never called | Grant/scopes/provider/user-info config differs from expectation | Check `user-info-uri`, `user-name-attribute`, OAuth2/OIDC mode |
| `@WithMockUser` succeeds, yet real flow fails | Helper bypasses redirect/token exchange | Add integration test running through token/UserInfo HTTP |
| Test passes only when disabling CSRF globally | Test is measuring relaxed configuration | Restore CSRF, add CSRF token to appropriate POST requests |
| Individual test passes, full suite fails | `MockWebServer` response queue mixed up or shared session | Isolate fixtures, reset data properly, avoid parallel runs with a shared queue |
| Production redirect URL has wrong HTTPS scheme | Forwarded headers/proxy mismatch | Add tests with realistic proxy/HTTPS config; never hardcode production workarounds |
| Every test calls out to the real Identity Provider | URIs/metadata not overridden in tests | Use a local mock server or dedicated test IdP; never rely on external networks for routine integration tests |

Never log access tokens, authorization codes, client secrets, or ID tokens during debugging. When observing traffic, inspect the **presence and structure** of parameters in requests captured by the mock server and mask sensitive values from test reports.

## 9. Extending to JWT, Resource Server, and Reactive

### Resource Server Receiving Bearer JWTs

If the application acts as both an OAuth2 Client for login and a Resource Server accepting Bearer JWTs, test the two paths separately. `jwt()` in `spring-security-test` attaches a mocked authentication, useful for scope/role rules; it does not prove that `JwtDecoder` verifies signature, issuer, or audience. To verify real bearer tokens, send `Authorization: Bearer <signed-token>` through MockMvc and use the appropriate decoder/validator in tests.

### Opaque Tokens

Similarly, `opaqueToken()` simulates an already-introspected principal; it makes no real request to the introspection endpoint. Testing `active=false` must go through `OpaqueTokenIntrospector` and an HTTP response from a mock Authorization Server.

### Spring WebFlux

In Reactive, `WebTestClient` pairs with `SecurityWebFilterChain` and reactive repositories/managers. `mockOAuth2Login()` or `mockOidcLogin()` fit tests with a pre-existing principal, but they do not run real Authorization Code flows. A WebFlux integration test must keep `SecurityWebFilterChain`, configure `ReactiveClientRegistrationRepository`, preserve session/cookies, and simulate the Authorization Server accordingly.

Fast authorization test example:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOAuth2Login;

// WebTestClient already configured with Spring Security:
webTestClient
    .mutateWith(mockOAuth2Login())
    .get()
    .uri("/private")
    .exchange()
    .expectStatus().isOk();
```

When measuring the full Reactive flow, explicitly test redirect/callback, `WebSession`, and HTTP token/JWKS/UserInfo. Use the right stack; never mix Servlet `MockMvc` with a Reactive `SecurityWebFilterChain`.

## 10. Practice Exercises

1. Run the passing test in section 5, then remove `.session(session)` when calling the callback. Observe the failure and explain the role of `OAuth2AuthorizationRequestRepository`.
2. Keep the session, but alter one character in `state`. Verify the callback fails to log in; identify the corresponding HTTP evidence.
3. Change the token endpoint response from 200 to `400 {"error":"invalid_grant"}`. Verify the application creates no authenticated session and does not call UserInfo.
4. Add a test using the `oauth2Login()` helper for `GET /private`, stating precisely what that test verifies and what it skips.
5. Send an authenticated request lacking an authority to a new endpoint requiring `hasAuthority("ROLE_ADMIN")`. Verify 403 without modifying production rules.
6. If production configuration includes PKCE, assert the redirect has `code_challenge` and token exchange sends `code_verifier`. Never disable PKCE in tests.
7. Switch the example to an OIDC test provider: return an ID token signed with a test key, serve JWKS, and verify issuer/nonce. Compare against mocked `oidcLogin()`.
8. Add a browser E2E test against a test Identity Provider with `SameSite` cookies, HTTPS, and redirect URIs. List behaviors covered by MockMvc vs. behaviors only observable in E2E.

## 11. Key Takeaways

- **Keep production security configuration intact in integration tests.** Replace only external dependencies and test-scoped configuration values when needed.
- **Mock principals are valuable, provided you name their scope accurately.** `oauth2Login()`, `oidcLogin()`, and `@WithMockUser` test authenticated requests; they do not prove token exchange or real callbacks.
- **To test Authorization Code, traverse real redirects and callbacks.** Extract `state` from the redirect, reuse the same session, let Spring Security call the token/UserInfo endpoints, and verify outcomes.
- **Never strip safeguards to make tests pass.** State, PKCE, OIDC nonce, token validation, appropriate CSRF, and authorization rules are the exact behaviors to test.
- **Understand the limits of a mock HTTP server.** It verifies HTTP integration and application filters; measuring real browsers and providers requires dedicated E2E tests.
- **Trustworthy evidence comes from controlled comparisons.** Test that unauthenticated users are blocked, valid flows are accepted, and wrong-`state` callbacks are rejected.

For **SPRING_SECURITY_TESTING**, a test is meaningful when it answers the question: **"Is the configuration protecting users in production actually executed in this test?"** Keeping policies intact and controlling the test environment is how you produce a reliable answer.
