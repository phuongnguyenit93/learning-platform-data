# Boundaries and Isolated Data When Testing an Authorization Server

When a system implements OAuth2, tests can obtain an access token, log in successfully, or call protected APIs without ever actually testing the **authorization server**. For example, `oauth2Login()` mocks an already logged-in user; `jwt()` mocks a JWT identity on a Resource Server; and `oauth2Client()` supplies an authorized client to the application. These tools are very helpful, yet they do not prove that the authorization server authenticated the client, processed grants, issued tokens, persisted authorizations, or enforced consent policies.

In the **Real OAuth2 Flows** chapter of the **SPRING_SECURITY_TESTING** module, we explore **the boundaries of each testing tier** and how to prepare **isolated data** when testing an authorization server (AS). The content combines Spring Security Test, MockMvc, WebTestClient, and allow/deny cases, paying special attention to running tests in parallel, avoiding shared tokens/sessions/consents, and avoiding reliance on a production IdP environment.

The goal is to clearly answer three questions:

1. Is the test verifying **client or resource server logic**, or is it actually exercising **protocol behavior on the authorization server**?
2. Which data must be freshly created, isolated, or cleared after each test so results never depend on execution order?
3. What does a `200`, `302`, or presence of an `access_token` prove, and what conditions still require a different test?

## 1. Identifying the Exact System Under Test

An OAuth2 architecture typically has three roles:

| Role | Typical Responsibility | Examples of What to Test |
| --- | --- | --- |
| **Authorization Server (AS)** | Registers clients, authenticates clients/users, processes authorization grants, issues and optionally revokes tokens, serves metadata/JWKS/introspection | `/oauth2/authorize`, `/oauth2/token`, `/oauth2/revoke`, `/oauth2/introspect` |
| **OAuth2 Client** | Initiates authorization requests, preserves `state`, sends code + PKCE verifier, stores authorized clients, refreshes access tokens | `/oauth2/authorization/{registrationId}`, callbacks, `OAuth2AuthorizedClientService` |
| **Resource Server (RS)** | Receives Bearer tokens, validates JWTs or performs introspection, checks scopes/authorities before invoking controllers | HTTP `401` on invalid token, `403` when token is valid yet lacks permissions |

~~~mermaid
sequenceDiagram
    participant Browser as Browser/User
    participant Client as OAuth2 Client
    participant AS as Authorization Server
    participant RS as Resource Server
    Browser->>Client: Request page requiring OAuth2 connection
    Client-->>Browser: 302 to /authorize with state + PKCE challenge
    Browser->>AS: Log in and grant consent
    AS-->>Browser: 302 to redirect_uri with code + state
    Browser->>Client: Callback carrying authorization code
    Client->>AS: POST /token with code + code_verifier
    AS-->>Client: Access token (and possibly refresh token)
    Client->>RS: Authorization: Bearer access_token
    RS-->>Client: 200 or 401/403 depending on token and permissions
~~~

In an OAuth2 Client test, you can **stub the AS** with WireMock. In that case, the test confirms **the client handles the simulated AS properly**, not that a real AS implements the protocol correctly. When testing the AS itself built by the application with Spring Authorization Server, you must send requests into the endpoints/filters of **the AS under test**. WireMock may still simulate external components such as an upstream identity provider, but it must never replace the AS component you are trying to verify.

## 2. Testing Tiers and Evidence Limits

| Testing Tier | Common Tools | What It Proves | What It Does Not Yet Prove |
| --- | --- | --- | --- |
| Mocked controller/authorization | `@WithMockUser`, `oauth2Login()`, `oauth2Client()`, `jwt()`, `opaqueToken()` | Access rules, principal mapping, endpoint behavior once an identity exists | AS issuing codes/tokens, validating secrets/PKCE, storing authorizations, verifying real signatures |
| AS running inside a Servlet test application | `@SpringBootTest` + `@AutoConfigureMockMvc`, requests to `/oauth2/*` | The AS's Spring Security filter chain, grants, client authentication, and HTTP responses inside the context | TLS, reverse proxies, cookies/redirects in a real browser, deployment configs outside the JVM |
| AS running on an HTTP port in a test environment | `@SpringBootTest(RANDOM_PORT)`, HTTP client, WebTestClient connected to server | Real HTTP transport, headers/cookies, redirects, endpoints, and integrated persistence | Production operational differences, real IdP, certificates, network policies, and external systems if stubbed |
| Multi-component integration in a dedicated environment | Real browser/client, AS, RS, test database, simulated or sandbox IdP | Cross-app OAuth2/OIDC flows, sessions, JWKS, token exchange, and cross-service authorization | Cannot infer every production policy when using different data/keys/configs |

"Real OAuth2 flow" conditions must be stated **specifically by scope**. A MockMvc test calling the real Spring Authorization Server token endpoint can thoroughly verify token issuance at the application layer; it is not a TLS or browser SSO test. Conversely, a test using `mockOAuth2Login()`/`oauth2Login()` can cover application controllers while bypassing AS workflows.

In WebFlux, `WebTestClient` can bind directly to the application context (opening no TCP socket) or use `bindToServer()` against a live HTTP port. The two modes serve different testing tiers. Never claim network behavior was tested merely because the `WebTestClient` class was used.

## 3. Data That Must Be Isolated Between Tests

An AS typically holds far more state than a simple controller test suite:

| Data Category | Common Storage Source | Risk When Shared Across Tests | How to Isolate |
| --- | --- | --- | --- |
| **Registered clients** | `RegisteredClientRepository` | A test mutating redirect URI/scope/secret of a shared client alters other tests' outcomes | Use per-test clients or fresh repositories per context |
| **Users and credentials** | User store, security provider | Roles/account lock state modified; another test logs into the wrong identity | Create test users and seed explicit roles/status; roll back or reset |
| **Authorizations and tokens** | `OAuth2AuthorizationService` | Single-use code consumed, refresh token rotated, token revoked in another test | Issue fresh tokens per case; independent store or safe cleanup |
| **Consent** | `OAuth2AuthorizationConsentService` | Stale consent skips the consent prompt on subsequent authorize requests | Seed/clear consent per principal + client |
| **Sessions and cookies** | HTTP session/WebSession, Redis | Second browser inherits login or `state` from an earlier test | Fresh client/cookie jar/session per test |
| **PKCE verifier, `state`, `nonce`** | OAuth2 client memory / session | Reusing state/verifier stops tests from verifying real anti-forgery checks | Generate randomly per authorization request, keep in the right session |
| **Signing keys and JWKS** | JWK set, key vault, AS config | Tokens from another environment/test accepted, or `kid`/cache interference | Dedicated test key pairs; control lifecycle and JWKS cache |
| **Issuer, audience, redirect URI** | AS settings and client registration | Tokens from another environment trusted, callbacks mismatch | Configure test-dedicated issuer/redirect URIs |
| **Time, token lifetimes** | `Clock`, token settings, validators | Flaky tests near token expiry, clock skew across services | Controllable clock, wide-enough lifetimes, intentional leeway checks |
| **Database/schema and cache** | JDBC/Redis | Data written by test A persists when B starts or runs in parallel | Independent database/schema/container/namespace, cleaned per run |

**Isolated data does not simply mean giving tokens different names.** If two tests use separate client IDs yet share the same `oauth2_authorization` table, same principal, and same session, behaviors can still interfere. Each test must identify **all state read and written by the flow**.

Example separating two identities:

~~~text
test A:
  clientId        = reporting-app-A
  principalName   = alice-test-A
  redirectUri     = http://127.0.0.1:9081/callback
  scope           = report.read
  sessionCookie   = session-A
  state           = random-state-A
  codeVerifier    = random-verifier-A

test B:
  clientId        = reporting-app-B
  principalName   = bob-test-B
  redirectUri     = http://127.0.0.1:9082/callback
  scope           = billing.read
  sessionCookie   = session-B
  state           = random-state-B
  codeVerifier    = random-verifier-B
~~~

The values in the example are illustrative labels, not real passwords or bearer tokens. For security tests, you can **deliberately** have client A submit B's code or use B's redirect URI to prove the AS blocks cross-boundary access. What matters is that the mismatch is constructed *intentionally*, not caused by leftover data from an earlier test.

## 4. Choosing a Reset Strategy Matching Where Data Lives

Several approaches exist, each with trade-offs:

1. **Create fresh in-memory repositories/services per context or test fixture.** Fits fast grant/HTTP tests; remember Spring Test normally caches `ApplicationContext` across tests, so `@BeforeEach` **does not automatically recreate singleton beans**.
2. **Use `@DirtiesContext` when a test mutates singleton state.** For example, `@DirtiesContext(classMode = AFTER_EACH_TEST_METHOD)` tells Spring to rebuild the context after each test; simple but slower.
3. **Use a dedicated test database and controlled cleanup.** Can use Testcontainers, per-run schemas, or appropriate transactions. For HTTP requests running on another server thread, `@Transactional` on the test method **does not guarantee** rolling back commits made inside that request.
4. **Namespace/prefix identifiers per run.** Good for parallel execution, provided you know how to clean up tokens, authorizations, consents, sessions, and caches thoroughly.
5. **Spin up a fresh AS container/process per test group.** Higher cost in exchange for crisp data and config boundaries. When reusing a container across tests, you still need a database and cache reset strategy.

Never truncate shared tables, flush Redis sessions, or reset JWKS on an environment shared with other processes. Within an isolated test suite, cleanup must operate strictly on databases/schemas/namespaces owned by that test run.

When running tests in parallel, a mutable static fixture holding `currentToken`, `currentUser`, or `currentSession` is a frequent source of bugs. `UUID.randomUUID()` only reduces identifier collisions; it does not isolate singleton stores, cookie jars, or mocked clocks mutated across concurrent tests.

## 5. Spring Authorization Server Fixture for an Independent Test Environment

Spring Authorization Server defines three key persistence interfaces:

- `RegisteredClientRepository` manages registered client applications.
- `OAuth2AuthorizationService` manages authorizations, codes/tokens, and related state.
- `OAuth2AuthorizationConsentService` stores user consent decisions.

The example below defines **dedicated test stores**. It is part of the configuration of the Spring Authorization Server application under test; the application still needs the AS `SecurityFilterChain`, `AuthorizationServerSettings`, an appropriate token encoder/JWK, and user authentication if testing authorization code flows.

~~~java
import java.time.Duration;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.InMemoryOAuth2AuthorizationConsentService;
import org.springframework.security.oauth2.server.authorization.InMemoryOAuth2AuthorizationService;
import org.springframework.security.oauth2.server.authorization.OAuth2AuthorizationConsentService;
import org.springframework.security.oauth2.server.authorization.OAuth2AuthorizationService;
import org.springframework.security.oauth2.server.authorization.client.InMemoryRegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.settings.TokenSettings;

@TestConfiguration(proxyBeanMethods = false)
class IsolatedAuthorizationServerStores {

    @Bean
    RegisteredClientRepository testRegisteredClients() {
        RegisteredClient allowed = RegisteredClient
            .withId("allowed-client-test-id")
            .clientId("allowed-client")
            .clientSecret("{noop}allowed-test-secret")
            .clientAuthenticationMethod(
                ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
            .authorizationGrantType(
                AuthorizationGrantType.CLIENT_CREDENTIALS)
            .scope("orders.read")
            .tokenSettings(TokenSettings.builder()
                .accessTokenTimeToLive(Duration.ofMinutes(10))
                .build())
            .build();

        RegisteredClient other = RegisteredClient
            .withId("other-client-test-id")
            .clientId("other-client")
            .clientSecret("{noop}other-test-secret")
            .clientAuthenticationMethod(
                ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
            .authorizationGrantType(
                AuthorizationGrantType.CLIENT_CREDENTIALS)
            .scope("metrics.read")
            .build();

        return new InMemoryRegisteredClientRepository(allowed, other);
    }

    @Bean
    OAuth2AuthorizationService testAuthorizationService() {
        return new InMemoryOAuth2AuthorizationService();
    }

    @Bean
    OAuth2AuthorizationConsentService testConsentService() {
        return new InMemoryOAuth2AuthorizationConsentService();
    }
}
~~~

Attach this test configuration to a **dedicated Spring Test context** already containing the AS filter chain, avoiding duplicate beans of the same types from production config. `{noop}` is solely for dummy secrets in the example; real systems should store hashed, properly protected client secrets. The `client_credentials` clients here need no user login session or consent, letting you test client authentication and token issuance before moving to more complex flows.

To safely reuse a context across multiple test methods, clear the state of `InMemoryOAuth2AuthorizationService` and the consent store, or use a fresh context per test. Putting two `RegisteredClient` instances into a singleton test bean **does not mean** all AS state resets automatically after each request.

## 6. MockMvc Testing the Real AS Token Endpoint

After configuring the Spring Authorization Server test context with the fixture from section 5, you can test the `client_credentials` grant via HTTP POST to the **real AS endpoint**. The following example assumes the default token endpoint path `/oauth2/token` and that the test app loads `IsolatedAuthorizationServerStores`.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class AuthorizationServerClientCredentialsTest {

    @Autowired
    MockMvc mvc;

    @Test
    void registeredClientGetsAccessTokenForAllowedScope()
            throws Exception {
        mvc.perform(post("/oauth2/token")
                .with(httpBasic("allowed-client", "allowed-test-secret"))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("grant_type", "client_credentials")
                .param("scope", "orders.read"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.access_token").isString())
            .andExpect(jsonPath("$.token_type").value("Bearer"));
    }

    @Test
    void wrongClientSecretIsRejected() throws Exception {
        mvc.perform(post("/oauth2/token")
                .with(httpBasic("allowed-client", "wrong-secret"))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("grant_type", "client_credentials"))
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.error").value("invalid_client"));
    }

    @Test
    void clientCannotRequestScopeItWasNotGranted() throws Exception {
        mvc.perform(post("/oauth2/token")
                .with(httpBasic("allowed-client", "allowed-test-secret"))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("grant_type", "client_credentials")
                .param("scope", "metrics.read"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.error").value("invalid_scope"));
    }

    @Test
    void anotherClientHasDifferentScopes() throws Exception {
        mvc.perform(post("/oauth2/token")
                .with(httpBasic("other-client", "other-test-secret"))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("grant_type", "client_credentials")
                .param("scope", "metrics.read"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.access_token").isString());
    }
}
~~~

This is a **test template to plug into a properly configured Spring Authorization Server application**. `@SpringBootTest` locates the application class automatically, while the `@TestConfiguration` from section 5 must be imported or included in the test context. If the application already uses a JDBC store, configure a test profile so the AS actually selects the test store before running. The OAuth2 HTTP outcomes in the example assume default endpoint/token handlers; custom exception handlers may change bodies or statuses.

What is verified:

- The AS processes `POST /oauth2/token` through Spring Authorization Server's filter chain.
- A client with a valid secret and registered scope receives a token.
- A wrong secret is rejected **before** issuing a token.
- A client cannot request an unregistered scope.
- Two clients enforce distinct scope policies.

What is **not yet** verified: TLS, HTTP sockets outside the JVM, JWT signature verification by a Resource Server, key rotation, browser cookies, or authorization code + PKCE. `MockMvc` does not send requests to an external AS process, yet it runs the real AS security filters and grant/token logic inside the application under test.

### Increasing Confidence via AS State Readback

For tests needing proof that a token was persisted, inject the test context's `OAuth2AuthorizationService` and read back the matching authorization via `findByToken(tokenValue, tokenType)`. Extract `access_token` from the response and pass the exact `OAuth2TokenType.ACCESS_TOKEN`:

~~~java
MvcResult result = mvc.perform(post("/oauth2/token")
        .with(httpBasic("allowed-client", "allowed-test-secret"))
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .param("grant_type", "client_credentials")
        .param("scope", "orders.read"))
    .andExpect(status().isOk())
    .andReturn();

String json = result.getResponse().getContentAsString();
String accessToken = objectMapper.readTree(json)
    .path("access_token").asText();

OAuth2Authorization authorization =
    authorizationService.findByToken(
        accessToken, OAuth2TokenType.ACCESS_TOKEN);

assertThat(authorization).isNotNull();
assertThat(authorization.getRegisteredClientId())
    .isEqualTo("allowed-client-test-id");
~~~

This extension assumes the test injects `ObjectMapper` and `OAuth2AuthorizationService`, and includes the corresponding `MvcResult`, `OAuth2Authorization`, `OAuth2TokenType`, and AssertJ imports. For JWT issuance tests, you can add a Resource Server check verifying the access token's signature/issuer/audience; persistence readback and cryptographic verification are two distinct kinds of evidence.

Never print real access token values into logs or CI failure snapshots. Even short-lived tokens in test responses should be treated as authentication credentials within the test environment.

## 7. Authorization Code + PKCE: State Easily Interferes Across Tests

The Authorization Code flow is more complex than `client_credentials` because it involves **browser sessions, user login, consent, single-use authorization codes, redirect URIs, state, and PKCE**.

Suppose a public client has:

~~~text
client_id                 = browser-client-test
redirect_uri              = http://127.0.0.1:9080/callback
response_type             = code
code_challenge_method     = S256
scope                     = openid profile
state                     = generated-per-request
nonce                     = generated-per-request (OIDC)
~~~

To truly run through the AS, steps must execute in the exact order:

1. **Register the test client** with `authorization_code`, exact redirect URI, and PKCE required; public clients typically use `ClientAuthenticationMethod.NONE`, `requireProofKey(true)`, and do not rely on a client secret.
2. **Generate a fresh `code_verifier` for each authorization request**, then compute `code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))`. Keep the verifier isolated inside the test client/session.
3. Send `GET /oauth2/authorize` with `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`, and the PKCE challenge. Do not just fabricate a fake code string.
4. **Authenticate the user with the AS** or establish a controlled principal in the test. If using `@WithMockUser`/`user()` at this step, you bypass the password authentication layer while still testing the AS's grant processing; document that limitation explicitly.
5. If the server requires consent, complete consent via a dedicated test fixture and verify the decision is saved. When testing the consent screen itself, do not pre-seed consent.
6. Receive the `302` back to the callback, verify the redirect URI and `state`, and then **extract the authorization code from Location** rather than hardcoding a code.
7. Send `POST /oauth2/token` with the code, redirect URI, and **exact `code_verifier`**; verify the token response.
8. **Reuse the consumed code** or alter the verifier/redirect URI; the AS must reject per OAuth2 rules. Then try client A's code with client B to verify client boundaries.

Java helper to generate PKCE:

~~~java
record Pkce(String verifier, String challenge) {}

static Pkce newPkce() throws Exception {
    byte[] randomBytes = new byte[32];
    new SecureRandom().nextBytes(randomBytes);

    String verifier = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(randomBytes);

    byte[] hash = MessageDigest.getInstance("SHA-256")
        .digest(verifier.getBytes(StandardCharsets.US_ASCII));

    String challenge = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(hash);

    return new Pkce(verifier, challenge);
}
~~~

A fresh verifier per case and S256 verification make tests far more meaningful than using one fixed verifier across all exercises. Required imports include `java.security.SecureRandom`, `java.security.MessageDigest`, `java.nio.charset.StandardCharsets`, and `java.util.Base64`. Never hardcode authorization codes or access tokens in flow tests; they are issued by the AS under test.

### Important Negative Cases

| Situation | Expectation to Verify |
| --- | --- |
| Wrong `code_verifier` used | Token exchange is rejected |
| Reusing the same authorization code | Single-use code cannot be exchanged a second time |
| Code issued to client A used by client B | Token endpoint rejects |
| Redirect URI on code exchange differs from initial URI | Token endpoint rejects per policy/protocol |
| Callback `state` differs from initial request | **OAuth2 Client** must reject callback before token exchange |
| User A consented, user B has not | Never treat A's consent as B's consent |
| Requested scope exceeds client policy | AS rejects or restricts per configured contract |

**`state` is typically verified by the OAuth2 Client**, not something you can prove solely by inspecting the AS's token endpoint. `nonce` in OIDC is verified by the client inside the ID token per the corresponding protocol. When testing the AS, verify that the AS attaches/preserves values properly; when testing the client, verify that the client rejects mismatched callbacks or ID tokens. Never merge both roles into one vague assertion.

## 8. Creating Test Users and Consents Independent of Prior Runs

In Spring Authorization Server, consent granted to a client is typically keyed by **registeredClientId + principalName**. Thus:

~~~text
consent(alice, browser-client-test) != consent(bob, browser-client-test)
consent(alice, browser-client-A)    != consent(alice, browser-client-B)
~~~

A test exercising the consent screen must start with **no consent** for that exact principal/client pair. Once consent is saved, another test may be redirected straight to code issuance without seeing consent again. If two tests share a singleton in-memory service or database, outcomes depend on which test ran first.

Similarly, creating user `alice` only in test A while reusing the exact username and session in test B can cause B to skip login. Use fresh sessions/cookies, a resettable test user store, or per-run users when scenarios demand it.

When simulating failures:

- Locked/disabled users must be rejected at **AS authentication** when the real flow uses the user store; using `@WithMockUser` does not test that policy.
- Wrong client secrets belong to **client authentication** at the token endpoint; do not confuse with user passwords.
- A user declining a requested scope is an **authorization/consent** issue, not the same as a JWT signature error at a Resource Server.

If the application uses OIDC, details like `nonce`, `auth_time`, ID token claims, provider metadata, and `jwks_uri` may also need independent tests. Creating fresh users, sessions, and consents does not replace checking ID token signatures or per-client audiences.

## 9. Distinguishing Valid Tokens, Revoked Tokens, and Rotated Signing Keys

An AS may issue **self-contained JWTs** or **opaque access tokens**. Verification methods differ:

| Token Type | AS-Side Tests | Resource Server-Side Tests |
| --- | --- | --- |
| JWT | AS issues token with matching signature and claims; JWK/`kid` valid | Decoder verifies signature, issuer, audience, timestamps, and authorities |
| Opaque | AS persists token/authorization and returns accurate introspection status | RS sends Bearer through introspector, handles `active=true/false`, scopes, and errors |
| Refresh token | AS executes refresh grant per policy, optionally rotating and invalidating old tokens | Resource Server normally does not accept refresh tokens as Bearer tokens to access APIs |

**Revoking a JWT** does not automatically make every Resource Server that only checks signatures and `exp` reject that token immediately. Token revocation at the AS must be paired with an appropriate RS mechanism (such as introspection, a denylist, or short lifetimes) if business rules require immediate effect. Tests must state the exact design in use.

When testing JWKS or key rotation:

1. Generate key pairs **strictly for the test environment**; never use production private keys.
2. Confirm the AS signs with the expected private key and JWKS publishes the matching public key.
3. Use the Resource Server's real decoder in tests to confirm tokens are verified.
4. Try an untrusted key or unknown `kid`; verify rejection per policy.
5. Simulate key rotation and account for JWKS caching; do not assume the RS picks up a new key instantly while its cache has not expired.

Never put private keys or refresh tokens into test logs or CI artifacts. When testing issuer/`jwks_uri` configuration on an ephemeral random port, keep the issuer consistent with the AS under test; never copy production URLs to produce a false pass.

## 10. Running Tests Over Real HTTP and WebTestClient

Because Spring Authorization Server normally runs on the Servlet stack, `MockMvc` suffices to test its filter chain and grant logic inside the JVM. When you need to test HTTP sockets, redirects, cookies, or how a client calls an AS on a dedicated port, start the AS with `@SpringBootTest(webEnvironment = RANDOM_PORT)` and use a controlled HTTP client.

`WebTestClient` has two usages that are frequently confused:

~~~java
// Bind to a WebFlux application inside the test context:
WebTestClient boundToApplication = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .build();

// Actually send an HTTP request to the AS running on a port:
WebTestClient httpClient = WebTestClient
    .bindToServer()
    .baseUrl("http://127.0.0.1:" + port)
    .build();

httpClient.post()
    .uri("/oauth2/token")
    .headers(h -> h.setBasicAuth(
        "allowed-client", "allowed-test-secret"))
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(
        "grant_type", "client_credentials")
        .with("scope", "orders.read"))
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.access_token").isNotEmpty();
~~~

`bindToApplicationContext` only fits a **WebFlux application context** and requires the corresponding `springSecurity()` setup; it does not turn a Servlet AS into WebFlux. `bindToServer` is an HTTP client that can target a real running **Servlet AS** when `port` is the test server port. You need the Spring WebFlux dependency on the test classpath for `WebTestClient`/`BodyInserters` even when the server-side AS uses Servlet.

If you prefer not to pull WebFlux dependencies into tests for a Servlet AS, use `TestRestTemplate`, `RestClient`, Java `HttpClient`, or another suitable HTTP client to submit form token requests. Outcomes to check remain status, response schema, client authentication, token lifecycle, and AS-side persistence.

For browser-based OIDC authorize/login, consider a real browser test in an isolated environment to test cookies, redirects, and consent screens. `MockMvc` remains great for testing granular protocol conditions; the two approaches complement each other.

## 11. Controlling Time and Data Reproducibility

Authorization codes, access tokens, refresh tokens, and sessions all expire. Tests become flaky when:

- Using `Instant.now()` right next to an expiration boundary.
- Slow CI runs cause codes/tokens to expire before assertions execute.
- AS and RS use two unsynchronized clocks.
- Time-sensitive tests mutate the global/system clock or a shared fake clock.
- Refreshing a token in an earlier test invalidates the old refresh token used in a later test.

Prefer injecting a `Clock` or controllable test clock mechanism where application components support it. For JWT decoders and validators with their own clocks, configure consistent time semantics or use wide-enough validity windows. Avoid relying on long `Thread.sleep(...)` calls hoping tests pass; sleeps slow down CI and remain unreliable under high load.

A good fixture specifies `issuedAt`, `expiresAt`, and `clockSkew` explicitly. When testing expiration policies, pick timestamps clearly on either side of the boundary rather than right on the edge. For single-use authorization codes, test **code reuse** without waiting for code expiration so the two mechanisms stay distinct.

## 12. Checklist for Testing Boundaries and Isolated Data

| Group | Core Test Cases | Data to Isolate |
| --- | --- | --- |
| Client authentication | Valid/invalid client secret, nonexistent client, disallowed grant | Client ID, secret, grant policy |
| Scope | Allowed scopes, unregistered scopes, multiple scopes | RegisteredClient, principal, consent |
| Authorization code | Code-for-token exchange, code reuse, code belonging to another client | Authorization store, code, client, redirect URI |
| PKCE | Valid/wrong verifier, missing challenge when client requires PKCE | Verifier, challenge, authorization request |
| Login/Consent | Authorized/unauthorized user, separate consents for user A/B | User store, session, consent service |
| Token lifecycle | Issuance, refresh, rotation, revocation, introspection | Authorization store, tokens, clock |
| OIDC | `nonce`, ID token, claims, issuer/audience, JWKS | Client registration, users, signing keys, issuer |
| Resource Server | Valid/invalid JWT or opaque token, missing scope | Decoder/introspector, keys, RS policy |
| Session/Redirect | `state`, cookies, callback URI, CSRF | Browser session, client state |
| Parallel execution | Tests A and B do not interfere with each other | Database/schema, cache, keys, namespace |

Situations commonly missed:

**Test A issues a code, test B reuses it.** B's outcome depends on execution order and may even return `invalid_grant` because A already consumed the code. Have each test generate its own code through the authorization flow.

**Consent tests reuse a fixed user/client.** If consent from a prior test persists, a subsequent test may skip the consent screen and fail waiting for a redirect to consent. Reset consent or create dedicated client/principal pairs.

**Using `jwt()` only and claiming the AS signed properly.** `jwt()` mocks authentication at the RS; it does not pass an AS-signed token through a decoder. To prove signatures, obtain an AS-issued JWT and feed it to the decoder.

**Persisting client secrets in a CI-shared repository.** A test creating a new registration without cleanup lets later runs find that same client, or unexpectedly grants another test new scopes. Use isolated environments/namespaces and verifiable cleanup.

**Using `@Transactional` on HTTP tests and assuming rollback cleared server data.** HTTP requests running in separate transactions may commit independently. Verify where data is actually written; use explicit resets/schemas/containers when needed.

**Calling a suite "end-to-end" when every step is mocked.** Mock tests are valuable for client/RS behavior, yet are not proof that the AS actually accepts grants, authenticates clients, or manages single-use codes.

**Generating environment-specific issuers and redirect URIs and ignoring mismatches.** Redirect URIs must be registered/matched per protocol; issuer/audience must stay consistent across AS and client/RS. Never relax validation just to make tests pass.

## 13. Practice Exercises

1. Create two separate `RegisteredClient` entries for `client_credentials` with scopes `orders.read` and `metrics.read`. Use MockMvc to call `/oauth2/token`, proving each client can only request its registered scope.
2. Use the test context's `InMemoryOAuth2AuthorizationService` to read back the issued token; compare `registeredClientId` with the authenticated client. Try client B's token against policies granted to A and confirm the boundary.
3. Run the same tests with `@DirtiesContext(AFTER_EACH_TEST_METHOD)`, then try a separate database/schema strategy. Record which data persists after each method and why.
4. Create a public client requiring PKCE. Run the authorization code flow with freshly generated `code_verifier`/`code_challenge`; verify successful code exchange, wrong-verifier rejection, and double-use code rejection.
5. Seed consent for Alice but not for Bob on the same client. Ensure Bob's authorize flow still prompts for consent per test policy.
6. Set appropriate test token lifetimes and verify the RS accepts a JWT signed by the AS with a test key. Change the issuer or public key on the RS to observe `401`.
7. Send HTTP requests to the AS on an ephemeral port using `WebTestClient.bindToServer()` or another HTTP client; compare with MockMvc for testing transport, cookies, and redirects.
8. Run two test suites in parallel against test environments with distinct namespaces. Add assertions ensuring users, clients, tokens, and consents from run A never appear in run B's results.
9. Simulate token endpoint or introspection endpoint errors if the system includes external components. Label whether each case tests the **AS**, **client**, or **resource server** to avoid misattributing evidence scope.

### Completion Criteria

A trustworthy test suite must document **the system entry point**, **which components ran for real**, **which components were mocked**, and **which data is reset**. When testing an authorization server, also verify the persisted state: registered client, authorization code, consent, access/refresh tokens, signing keys, session, and issuer. Only when these boundaries are controlled do `200`, `302`, `401`, or `403` results accurately reflect the behavior under test.

### References

- [Spring Authorization Server — Reference](https://docs.spring.io/spring-authorization-server/reference/)
- [Spring Security — Testing OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Reactive WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html)
- [OAuth 2.0 Authorization Framework — RFC 6749](https://www.rfc-editor.org/rfc/rfc6749)
- [Proof Key for Code Exchange (PKCE) — RFC 7636](https://www.rfc-editor.org/rfc/rfc7636)
