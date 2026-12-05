# OAuth2 Client Using Local Test Endpoints with a Controlled Contract

> **Chapter:** End-to-End Integration  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Goal:** Set up an OAuth2 client calling a token endpoint and resource API in a local test environment; accurately verify requests, responses, authorities, and errors against the contract instead of mocking away the OAuth2 client's result. Combine `spring-security-test` with `MockMvc`/`WebTestClient`, `SecurityContext`, JWT/OAuth2/OIDC mocks at appropriate layers, and both permitted and rejected cases.

## 1. Why Use Local Endpoints Instead of Mocking the Entire OAuth2 Client?

A payment management system exposes `GET /api/payments/{id}`. Upon receiving a request, the application authenticates the caller, then uses an **OAuth2 client** to obtain an access token and call an external Payments API. A test that merely mocks:

```java
when(authorizedClientManager.authorize(any()))
    .thenReturn(preparedAuthorizedClient);
```

...can verify that the service attaches a Bearer token to the outbound request. However, it **does not verify** that the manager picks the right `ClientRegistration`, sends the expected `grant_type`, uses `client_secret_basic` properly, parses the token response, caches unexpired tokens, or handles errors when the authorization server rejects the request.

To verify those steps without depending on external networks or IdP accounts, we stand up **local HTTP endpoints with predetermined contracts**:

- A token endpoint, e.g., `http://127.0.0.1:<port>/oauth/token`.
- A resource endpoint, e.g., `http://127.0.0.1:<port>/payments/pay-7`.
- Token responses, scopes, HTTP status codes, timing, timeouts, and errors are all controlled by the test.
- Spring Security's OAuth2 client manager, token response parser, HTTP client, and business code under test still run for real.

The key principle is **mocking at the HTTP boundary**, rather than mocking the security component we want to test.

### 1.1. Data flow and boundaries to verify

```mermaid
flowchart TD
    A["MockMvc / WebTestClient<br/>inbound request"] --> B["SecurityFilterChain / SecurityWebFilterChain"]
    B --> C["Real controller and service"]
    C --> D["Real OAuth2AuthorizedClientManager"]
    D --> E{"Token valid<br/>and matching registration/principal?"}
    E -->|Yes| G["Reuse access token"]
    E -->|No| F["HTTP POST to local<br/>token endpoint"]
    F --> H{"Valid token response?"}
    H -->|No| I["Token issuance error<br/>do not call resource API"]
    H -->|Yes| J["Store OAuth2AuthorizedClient"]
    J --> G
    G --> K["HTTP GET to local resource endpoint<br/>with Bearer token"]
    K --> L{"200 / 401 / 403 / 5xx"}
    L --> M["App handles result/error"]
```

In this diagram, **the two authentication steps are separate concerns**. The inbound request may use user sessions, Basic auth, or JWTs; the outbound request is the OAuth2 client requesting a token to call another system. `@WithMockUser`, `oauth2Login()`, and `mockJwt()` can simulate the **inbound** identity, but they do not perform the **outbound** token exchange automatically.

## 2. Define the Contract Before Building the Stub

In this example, the application uses `client_credentials` with registration ID `payments-client`, client ID `integration-client`, and scope `payments.read`. This token represents **the application**, not Alice or Bob.

### 2.1. Token endpoint contract

| Component | Test contract | Assertion |
| --- | --- | --- |
| Address | `POST /oauth/token` on loopback, random port | Exact path and method |
| Request Content-Type | `application/x-www-form-urlencoded` | Request headers and body |
| Grant | `grant_type=client_credentials` | Must not send `refresh_token` |
| Client authentication | `Authorization: Basic ...` per `client_secret_basic` | Basic header contains the right **test** credentials |
| Scope | `payments.read` if client sends scope parameter | Matches the scope required by registration |
| Success | HTTP 200, JSON `access_token`, `token_type=Bearer`, `expires_in` | Token parsed, expiry applied |
| Failure | HTTP 400/401, JSON `error` such as `invalid_client` or `invalid_scope` | Raises clear error, does not call Payments API |
| Stability | Controlled timing, local endpoint | No dependency on network/production IdP |

Minimal success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "access-v1-test",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "payments.read"
}
```

In tests, `access-v1-test` is just a marker string. It does not need to be a signed JWT if the resource endpoint stub only checks for the exact Bearer header. If the goal is a **Resource Server verifying JWTs**, generate a JWT signed with a test key and keep a real `JwtDecoder`/`ReactiveJwtDecoder` in a separate test.

### 2.2. Resource endpoint contract

| Request/response part | Example contract |
| --- | --- |
| Request | `GET /payments/pay-7` |
| Authorization header | `Authorization: Bearer access-v1-test` |
| Success response | HTTP 200, JSON `{"id":"pay-7","status":"SETTLED"}` |
| Invalid/revoked token | HTTP 401, `WWW-Authenticate: Bearer error="invalid_token"` |
| Insufficient permissions | HTTP 403, `WWW-Authenticate: Bearer error="insufficient_scope"` |
| Missing resource | HTTP 404; must not be conflated with token errors |
| Temporary service error | HTTP 500/503 or timeout, categorized separately |

Inspect **both the response content and the HTTP request received by the stub**. A mock API returning 200 regardless of the Bearer header prevents tests from catching a service that forgot to attach the access token.

## 3. Spring Security Components Kept Real

In Servlet applications, a typical model is:

| Component | How it is handled in tests |
| --- | --- |
| `ClientRegistration` | Built for real, pointing token URI to mock server |
| `ClientRegistrationRepository` | `InMemoryClientRegistrationRepository` |
| `OAuth2AuthorizedClientService` | `InMemoryOAuth2AuthorizedClientService` or matching test storage |
| `OAuth2AuthorizedClientProvider` | Real `clientCredentials()` provider |
| `OAuth2AuthorizedClientManager` | Real `AuthorizedClientServiceOAuth2AuthorizedClientManager` |
| Outbound `RestClient`/`WebClient` | Real HTTP client pointing to resource stub |
| Token endpoint and resource API | MockWebServer/WireMock HTTP stubs |

Using the service-based manager is convenient for `client_credentials` running in the background or services without a servlet request. If the application resolves authorized clients tied to a logged-in user session, test the manager and repository matching the application's **HTTP context type**, rather than substituting arbitrarily.

### 3.1. Illustrative dependencies

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
```

The examples use Java 17+ and Spring Boot 3.2+/Spring Framework 6.1+ for `RestClient`. The MockWebServer version here is illustrative and not prescribed for every repository; pick a version compatible with your application's dependency set.

**Never run tests with production client credentials.** Client IDs, secrets, and tokens in these examples are test-only strings; mock server ports are randomly allocated by the OS.

## 4. Write a Real Outbound Service, Do Not Embed Tokens in Controllers

First, the JSON model returned by the Payments API:

```java
public record PaymentView(String id, String status) {}
```

An adapter invoking the OAuth2 client manager before calling `RestClient`:

```java
public final class PaymentsGateway {
    private final OAuth2AuthorizedClientManager manager;
    private final RestClient restClient;

    public PaymentsGateway(
            OAuth2AuthorizedClientManager manager,
            RestClient restClient) {
        this.manager = manager;
        this.restClient = restClient;
    }

    public PaymentView findById(String paymentId) {
        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
            .withClientRegistrationId("payments-client")
            .principal("payments-job")
            .build();

        OAuth2AuthorizedClient client = manager.authorize(request);
        if (client == null) {
            throw new IllegalStateException(
                "No OAuth2 provider authorized payments-client");
        }

        return restClient.get()
            .uri("/payments/{id}", paymentId)
            .headers(headers -> headers.setBearerAuth(
                client.getAccessToken().getTokenValue()))
            .retrieve()
            .body(PaymentView.class);
    }
}
```

This adapter uses a stable technical principal name `payments-job` so the authorized-client store can reuse tokens for the `client_credentials` grant. Do not use the caller's principal name here if the token is genuinely an **application-level token**; conversely, when using `authorization_code` per user, never collapse all accounts onto a single shared principal name.

`.uri("/payments/{id}", paymentId)` uses a URI template to encode the ID parameter. Never concatenate untrusted input directly into path strings. The token is used strictly in the Bearer header sent to the configured resource endpoint—never return raw access tokens to controllers or print them in logs.

Note: `RestClient`'s `retrieve()` throws exceptions for 4xx/5xx by default. **It does not automatically evict authorized clients, refresh tokens, or retry** after downstream errors; failure handlers and retries must be configured explicitly if needed.

## 5. Set Up Two MockWebServers with Clear Contracts

Place the token endpoint and Payments API on two independent HTTP stubs. Separating the servers makes it easy to distinguish **token-fetch count** from **resource-call count**, and proves the downstream API is never called when the token endpoint fails.

### 5.1. Fixture creating registration, manager, and service

The following skeleton fits inside a JUnit 5 class. Import classes from `okhttp3.mockwebserver`, `org.springframework.security.oauth2.client`, `org.springframework.security.oauth2.core`, `org.springframework.web.client.RestClient`, and JUnit; static assertions come from JUnit Jupiter.

```java
class PaymentsClientHttpContractIT {

    MockWebServer tokenServer;
    MockWebServer paymentsServer;

    ClientRegistration registration;
    InMemoryOAuth2AuthorizedClientService authorizedClients;
    PaymentsGateway gateway;

    @BeforeEach
    void startServersAndClient() throws IOException {
        tokenServer = new MockWebServer();
        paymentsServer = new MockWebServer();
        tokenServer.start();
        paymentsServer.start();

        registration = ClientRegistration
            .withRegistrationId("payments-client")
            .clientId("integration-client")
            .clientSecret("integration-secret")
            .clientAuthenticationMethod(
                ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
            .authorizationGrantType(
                AuthorizationGrantType.CLIENT_CREDENTIALS)
            .tokenUri(tokenServer.url("/oauth/token").toString())
            .scope("payments.read")
            .build();

        ClientRegistrationRepository registrations =
            new InMemoryClientRegistrationRepository(registration);
        authorizedClients =
            new InMemoryOAuth2AuthorizedClientService(registrations);

        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClients);

        manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build());

        RestClient http = RestClient.builder()
            .baseUrl(paymentsServer.url("/").toString())
            .build();
        gateway = new PaymentsGateway(manager, http);
    }

    @AfterEach
    void stopServers() throws IOException {
        tokenServer.shutdown();
        paymentsServer.shutdown();
    }
}
```

Each test gets **two fresh servers**, a fresh store, and a fresh authorized-client manager; stale tokens from an earlier test cannot leak into the next. If sharing servers across tests for speed, reset the dispatcher/queue, request counts, authorized-client store, and state in a controlled manner.

The HTTP layer goes through real `MockWebServer` instances, though there is no inbound `MockMvc` or `WebTestClient` yet. Hence this is an **integration test for the outbound OAuth2 client**, not end-to-end across the entire web application. Section 10 adds the inbound HTTP boundary.

### 5.2. Testing initial token fetch and reusing an unexpired token

Add the following method to `PaymentsClientHttpContractIT`:

```java
@Test
void tokenIsIssuedOnceAndReusedForSecondCall() throws Exception {
    tokenServer.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {
              "access_token": "access-v1-test",
              "token_type": "Bearer",
              "expires_in": 3600,
              "scope": "payments.read"
            }
            """));

    for (int i = 0; i < 2; i++) {
        paymentsServer.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"id":"pay-7","status":"SETTLED"}
                """));
    }

    PaymentView first = gateway.findById("pay-7");
    PaymentView second = gateway.findById("pay-7");

    assertEquals("pay-7", first.id());
    assertEquals("SETTLED", first.status());
    assertEquals(first, second);

    assertEquals(1, tokenServer.getRequestCount());
    assertEquals(2, paymentsServer.getRequestCount());

    RecordedRequest tokenRequest =
        tokenServer.takeRequest(2, TimeUnit.SECONDS);
    assertNotNull(tokenRequest);
    assertEquals("POST", tokenRequest.getMethod());
    assertEquals("/oauth/token", tokenRequest.getPath());
    assertTrue(tokenRequest.getHeader("Content-Type")
        .startsWith("application/x-www-form-urlencoded"));
    assertTrue(tokenRequest.getBody().readUtf8()
        .contains("grant_type=client_credentials"));
    assertTrue(tokenRequest.getHeader("Authorization")
        .startsWith("Basic "));

    RecordedRequest outbound1 =
        paymentsServer.takeRequest(2, TimeUnit.SECONDS);
    RecordedRequest outbound2 =
        paymentsServer.takeRequest(2, TimeUnit.SECONDS);

    assertNotNull(outbound1);
    assertNotNull(outbound2);
    assertEquals("GET", outbound1.getMethod());
    assertEquals("/payments/pay-7", outbound1.getPath());
    assertEquals("Bearer access-v1-test",
        outbound1.getHeader("Authorization"));
    assertEquals("Bearer access-v1-test",
        outbound2.getHeader("Authorization"));
}
```

Four types of evidence are captured here:

1. **Token request contract:** exact method, path, grant, and client authentication.
2. **Token response contract:** Spring Security parses it into the access token used by the gateway.
3. **Token reuse:** two requests to the Payments API, yet only one request to the token endpoint.
4. **Outbound headers:** exact Bearer token on both calls, rather than just asserting stubbed JSON output.

For client credentials using HTTP Basic, you can verify exact **test** credentials by decoding the Basic header and comparing against `integration-client:integration-secret`. Never print decoded Authorization values into CI logs. If the registration uses `client_secret_post` or `private_key_jwt`, the request contract **must match the configured authentication method**, rather than forcing every client to send Basic.

### 5.3. Testing re-issuance when the access token expires

To test expiration without waiting an hour via `Thread.sleep(...)`, seed an authorized client holding an expired access token into the store under the same `registrationId` and `principalName` used by the gateway:

```java
@Test
void expiredClientCredentialsTokenTriggersNewGrant()
        throws Exception {
    Instant now = Instant.now();
    OAuth2AccessToken old = new OAuth2AccessToken(
        OAuth2AccessToken.TokenType.BEARER,
        "access-expired",
        now.minusSeconds(3600),
        now.minusSeconds(300));

    Authentication technicalPrincipal =
        new UsernamePasswordAuthenticationToken(
            "payments-job", "N/A", List.of());

    authorizedClients.saveAuthorizedClient(
        new OAuth2AuthorizedClient(
            registration, "payments-job", old),
        technicalPrincipal);

    tokenServer.enqueue(new MockResponse()
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {
              "access_token": "access-v2-test",
              "token_type": "Bearer",
              "expires_in": 3600
            }
            """));
    paymentsServer.enqueue(new MockResponse()
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {"id":"pay-7","status":"SETTLED"}
            """));

    gateway.findById("pay-7");

    RecordedRequest grant =
        tokenServer.takeRequest(2, TimeUnit.SECONDS);
    RecordedRequest downstream =
        paymentsServer.takeRequest(2, TimeUnit.SECONDS);
    assertNotNull(grant);
    assertNotNull(downstream);
    assertTrue(grant.getBody().readUtf8()
        .contains("grant_type=client_credentials"));
    assertEquals("Bearer access-v2-test",
        downstream.getHeader("Authorization"));

    OAuth2AuthorizedClient saved =
        authorizedClients.loadAuthorizedClient(
            "payments-client", "payments-job");
    assertEquals("access-v2-test",
        saved.getAccessToken().getTokenValue());
}
```

Note: the client credentials provider may apply **clock skew**, treating nearly-expired tokens as needing renewal. That is why the unexpired test in section 5.2 uses `expires_in=3600` to stay well clear of boundaries, while the expired test seeds a token expired by several minutes. For second-level timing precision, use a `Clock` or provider configuration rather than tests sensitive to CI execution speed.

`client_credentials` normally **has no refresh token**; when the access token expires, the client calls the token endpoint again with `grant_type=client_credentials`. Do not turn this into `grant_type=refresh_token` simply because both are loosely called "renewal."

## 6. Token Endpoint Failures: Resource API Must Not Be Called

Crucial negative contract: if the authorization server rejects the request or returns an invalid response, never dispatch downstream requests with a stale token or an empty string.

### 6.1. Invalid client credentials

```java
@Test
void invalidClientStopsBeforeResourceCall() {
    tokenServer.enqueue(new MockResponse()
        .setResponseCode(401)
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {
              "error": "invalid_client",
              "error_description": "Invalid test credentials"
            }
            """));

    OAuth2AuthorizationException failure =
        assertThrows(OAuth2AuthorizationException.class,
            () -> gateway.findById("pay-7"));

    assertEquals("invalid_client",
        failure.getError().getErrorCode());
    assertEquals(1, tokenServer.getRequestCount());
    assertEquals(0, paymentsServer.getRequestCount());
}
```

This test does not mock the manager, verifying that Spring Security genuinely extracts the OAuth2 error from the HTTP token response. If your version or adapter wraps exceptions into a domain exception, assert **the exception promised by the service layer** while still verifying the root error code in the cause.

Additional failure cases to test:

| Token endpoint returns | What to verify |
| --- | --- |
| `invalid_client` | Configuration/secret error, no infinite retries |
| `unauthorized_client` | Client is not permitted to use this grant |
| `invalid_scope` | Token request fails for invalid scope |
| HTTP 503 or `temporarily_unavailable` | Transient error classification, bounded retry if policy allows |
| Timeout | Actual timeout triggers, caller does not hang indefinitely |
| Malformed JSON or missing `access_token` | Response is not treated as a valid token |
| Unsupported `token_type` | Token is not mistakenly attached to a Bearer header |
| Too-short `expires_in` | Clock skew policy may re-request immediately; guard against loops |

Control response delays via `MockWebServer`/dispatcher when testing timeouts, without picking huge durations that slow down CI. Configure explicit timeouts for the token endpoint's HTTP client matching production/test configs; the resource API timeout is **separate** from the token-issuance timeout.

### 6.2. Scope rejection on the resource API

A resource server returning `403 insufficient_scope` indicates the token is valid but lacks permission. This **does not mean** the client merely needs to refresh the token to gain more scopes; check registration settings, consent/policy, and actual entitlements.

Example downstream 403 test:

```java
@Test
void resourceForbiddenIsNotATokenEndpointFailure() {
    tokenServer.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {
              "access_token": "access-v1-test",
              "token_type": "Bearer",
              "expires_in": 3600
            }
            """));
    paymentsServer.enqueue(new MockResponse()
        .setResponseCode(403)
        .addHeader("WWW-Authenticate",
            "Bearer error=\"insufficient_scope\""));

    assertThrows(HttpClientErrorException.Forbidden.class,
        () -> gateway.findById("pay-7"));

    assertEquals(1, tokenServer.getRequestCount());
    assertEquals(1, paymentsServer.getRequestCount());
}
```

This tests the default behavior of an adapter using `RestClient.retrieve()`: downstream 403 throws an exception. Do not assume refresh/retry will happen automatically; the example adapter has not configured any such mechanism.

### 6.3. Resource 401 invalid_token

```java
paymentsServer.enqueue(new MockResponse()
    .setResponseCode(401)
    .addHeader("WWW-Authenticate",
        "Bearer error=\"invalid_token\""));
```

With a successful token response enqueued beforehand, a matching test should assert `HttpClientErrorException.Unauthorized`, verify a single downstream call, and ensure no infinite loop occurs. If the system requires evicting the authorized client when the resource returns 401, **configure a failure handler or adapter that detects the error and removes the token**; MockWebServer returning 401 does not automatically tell `AuthorizedClientServiceOAuth2AuthorizedClientManager` that the resource server rejected the token.

Retry policies should be bounded and distinguish side-effecting methods from idempotent ones, avoiding blind retries of payment POSTs when prior processing status is unknown.

## 7. Using a Dispatcher When the Contract Must Reject Bad Requests Immediately

The `enqueue(...)` queue fits deterministic request sequences, yet it can return the same success response even if the client sends the wrong method/path. For stricter contract tests, use a `Dispatcher`:

```java
tokenServer.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest req) {
        if (!"POST".equals(req.getMethod()) ||
            !"/oauth/token".equals(req.getPath())) {
            return new MockResponse().setResponseCode(404);
        }

        String contentType = req.getHeader("Content-Type");
        if (contentType == null ||
            !contentType.startsWith(
                "application/x-www-form-urlencoded")) {
            return new MockResponse().setResponseCode(415);
        }

        String form = req.getBody().readUtf8();
        if (!form.contains("grant_type=client_credentials")) {
            return new MockResponse()
                .setResponseCode(400)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"error\":\"unsupported_grant_type\"}");
        }

        String basic = req.getHeader("Authorization");
        if (basic == null || !basic.startsWith("Basic ")) {
            return new MockResponse()
                .setResponseCode(401)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"error\":\"invalid_client\"}");
        }

        return new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {
                  "access_token": "access-v1-test",
                  "token_type": "Bearer",
                  "expires_in": 3600
                }
                """);
    }
});
```

**This is a simplified dispatcher**: it only checks for the presence of the Basic header without decoding client ID/secret; checking `grant_type=client_credentials` via substring is illustrative rather than a full form-urlencoded parser. For a true contract test, parse the form body, compare decoded credentials against test values, verify encoded scopes, and return standard errors for every invalid input. Never use this simplified dispatcher as a production authorization server.

When multiple responses depend on state, build a dispatcher with counters and state flags to simulate token v1 → revoked → token v2. Give each test its own dispatcher/state to prevent cross-test interference in parallel runs.

## 8. Distinguishing client_credentials Testing from authorization_code/OIDC

`client_credentials` illustrates outbound token retrieval cleanly because it does not require simulating browsers, sessions, or callbacks. However, if the application is an OAuth2/OIDC client **logging in end users**, the contract must expand.

| Mechanism | Endpoints/contracts to test | Key differences |
| --- | --- | --- |
| `client_credentials` | Token endpoint, grant, client authentication, resource API | Application-owned token, typically no refresh token |
| `authorization_code` | Authorization endpoint, redirect, `state`, callback `code`, token endpoint | Depends on user session and authorization response |
| Authorization code + PKCE | `code_challenge`/`code_verifier` and token request | Verifies flow binding code to the right client |
| OIDC login | Authorization code + ID Token/JWKS/UserInfo per config, `nonce`, issuer/audience | Principal is `OidcUser`, not merely an access token |
| Refresh token | `grant_type=refresh_token`, rotation/revocation, saving new token | Only when server issued an eligible refresh token |

### 8.1. A complete OIDC/authorization-code scenario

To integrate real callbacks with a local mock IdP:

1. Configure `ClientRegistration` pointing authorization, token, JWKS, and UserInfo endpoints to the mock server using a consistent issuer.
2. Call `/oauth2/authorization/{registrationId}`, preserving session and authorization request; verify the redirect includes `state` and PKCE parameters if configured.
3. Send the callback `/login/oauth2/code/{registrationId}?code=...&state=...` with the **matching state** in the same session.
4. Stub the token endpoint to return an access token and, for OIDC, an ID Token signed with a test-only private key.
5. Use the local JWKS/public key so the client verifies the signature and claims per contract, including issuer/audience/timestamps/nonce where applicable.
6. Let `OidcUserService` or a custom account mapper run for real; confirm the resulting principal and internal authorities.
7. Call protected APIs post-login within **the same session** and verify permitted/rejected outcomes.

Do not replace all seven steps with `oidcLogin()` or `mockOidcLogin()` and then claim authorization code/ID Token verification was tested. Those helpers are great for testing **controllers and authorization once a principal exists**, but they intentionally bypass the protocol.

Likewise, never use `@WithMockUser` to prove user refresh tokens: test-injected authentication does not supply an `OAuth2AuthorizedClient` issued by an authorization server.

## 9. Keep Local Data Aligned with the Security Contract

A controlled test endpoint must be **structurally realistic**, even without real tokens or secrets.

### 9.1. Tokens, scopes, and principals must align

The client credentials contract in this lesson uses:

- `registrationId = payments-client`, `principalName = payments-job`.
- `scope = payments.read`.
- `access_token = access-v1-test` unexpired; outbound header `Bearer access-v1-test`.
- Payments API only accepts that token for read routes.

Do not write a `GET /payments/pay-7` stub that returns 200 even without a header and use it to claim OAuth2 client integration succeeded. Include missing/invalid token → `401`, missing scope → `403` (when the API stub enforces scopes), and valid token → `200`.

When users, tenants, and ownership exist, seed contrasting data such as Alice/tenant-a, Bob/tenant-a, and Alice/tenant-b. Do not let a mock resource return all data while ignoring scopes/tenants if the goal is verifying isolation.

### 9.2. Timing, refresh, and concurrency

Useful test cases:

- Valid unexpired access tokens are reused; expired tokens are re-fetched.
- Near-expiry tokens traverse the provider's real clock skew rules.
- For authorization_code, refresh tokens use the right grant and token rotation is persisted properly; never assume client_credentials has a refresh token.
- Concurrent calls do not mix up tokens across different registrations/principals.
- A slow or 429-returning token endpoint does not trigger unbounded retries; state and metrics follow policy.
- When a resource API revokes a token early and returns 401, the application detects it and re-issues/evicts the authorized client cleanly.

In multi-instance environments, an in-memory service only tests functional behavior; it does not prove locking or cache consistency across instances. If production uses a JDBC/Redis authorized-client store, add integration tests for real persistence and eviction.

## 10. Combining with MockMvc: Protecting Inbound HTTP and Outbound Tokens

A system might only allow users with `ROLE_PAYMENTS_VIEWER` to invoke an internal endpoint, while the outbound token is still acquired for the application via `client_credentials`. Both barriers must be tested.

### 10.1. Illustrative Controller and SecurityFilterChain

```java
@RestController
class PaymentsController {
    private final PaymentsGateway gateway;

    PaymentsController(PaymentsGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/api/payments/{id}")
    PaymentView find(@PathVariable String id) {
        return gateway.findById(id);
    }
}

@Configuration
class ApiSecurity {
    @Bean
    SecurityFilterChain security(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/payments/**")
                    .hasRole("PAYMENTS_VIEWER")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

In this example, the internal endpoint can be authenticated via HTTP Basic or a test identity. The outbound client uses the technical principal `payments-job`. Never assume `@WithMockUser(username = "alice")` automatically swaps the outbound token to Alice's token.

### 10.2. Testing inbound scenarios

When the test class uses `@SpringBootTest`, `@AutoConfigureMockMvc(addFilters = true)`, a real `PaymentsGateway` bean, and both mock HTTP servers:

```java
@Test
@WithMockUser(roles = "PAYMENTS_VIEWER")
void viewerCanReadViaRealOutboundClient() throws Exception {
    // Token server has enqueued 200 + test access token.
    // Payments server has enqueued 200 + PaymentView JSON.

    mvc.perform(get("/api/payments/pay-7"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value("pay-7"));

    // Inspect RecordedRequest for both the token endpoint and
    // Payments API as in section 5, not just asserting HTTP 200.
}

@Test
@WithMockUser(roles = "GUEST")
void guestIsStoppedBeforeOutboundHttp() throws Exception {
    mvc.perform(get("/api/payments/pay-7"))
        .andExpect(status().isForbidden());

    assertEquals(0, tokenServer.getRequestCount());
    assertEquals(0, paymentsServer.getRequestCount());
}
```

This is an **application integration test skeleton**, not a standalone runnable class: `mvc`, both servers, and the beans must be wired in the test fixture. The central lesson is that on the insufficient-role branch, Spring Security filters block the request **before** calling the manager/token endpoint/resource API. On the permitted branch, assert both the HTTP response and the outbound contract.

Anonymous tests with HTTP Basic configuration can assert `401`; if the app uses `oauth2Login()`, the entry point may redirect with `302`. Assert according to the real policy rather than assuming every application returns 401.

### 10.3. Using @DynamicPropertySource when the app builds ClientRegistration from config

If you want to use Spring Boot's OAuth2 client beans instead of constructing registrations manually in tests, configure:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          payments-client:
            client-id: integration-client
            client-secret: integration-secret
            authorization-grant-type: client_credentials
            scope: payments.read
            provider: payments-provider
        provider:
          payments-provider:
            token-uri: http://localhost:0/placeholder
```

The placeholder URI is never actually called. In the test, start MockWebServer before the Spring ApplicationContext reads properties, then override the token URI via `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void registerOAuth2Endpoint(DynamicPropertyRegistry props) {
    props.add(
        "spring.security.oauth2.client.provider.payments-provider.token-uri",
        () -> tokenServer.url("/oauth/token").toString());
}
```

This is a configuration snippet: `tokenServer` is a **static** field on the test class that must start **before** the property supplier is evaluated and shut down after the entire test class finishes. Do not use `@BeforeEach` for a server referenced in `@DynamicPropertySource` if the ApplicationContext initializes beforehand; manage lifecycle order explicitly, such as via static initialization or a test extension.

If the application needs multiple registrations, preserve exact registration IDs and provider IDs. Do not accidentally overwrite every client's token URI in tests and produce misleading results.

## 11. Reactive Variant: WebClient and ReactiveOAuth2AuthorizedClientManager

In WebFlux, replace the Servlet service-based manager with `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` and Reactive repositories/providers. The token endpoint and Payments API contracts **remain unchanged**: only the non-blocking execution mechanism differs.

### 11.1. Configuring the manager

```java
ReactiveClientRegistrationRepository registrations =
    new InMemoryReactiveClientRegistrationRepository(registration);

ReactiveOAuth2AuthorizedClientService savedClients =
    new InMemoryReactiveOAuth2AuthorizedClientService(registrations);

AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager manager =
    new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
        registrations, savedClients);

manager.setAuthorizedClientProvider(
    ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
        .clientCredentials()
        .build());
```

This snippet uses the same `registration` pointing to the local `tokenServer` as in section 5; the Reactive types reside in `org.springframework.security.oauth2.client`. In WebFlux without servlet requests, the service-based reactive manager works for background jobs; for OAuth2 clients tied to a WebSession/logged-in user, use the `ServerWebExchange`-based manager/repository.

### 11.2. Reactive Gateway without block()

```java
public final class ReactivePaymentsGateway {
    private final ReactiveOAuth2AuthorizedClientManager manager;
    private final WebClient http;

    public ReactivePaymentsGateway(
            ReactiveOAuth2AuthorizedClientManager manager,
            WebClient http) {
        this.manager = manager;
        this.http = http;
    }

    public Mono<PaymentView> findById(String id) {
        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
            .withClientRegistrationId("payments-client")
            .principal("payments-job")
            .build();

        return manager.authorize(request)
            .switchIfEmpty(Mono.error(
                new IllegalStateException(
                    "OAuth2 client could not be authorized")))
            .flatMap(client -> http.get()
                .uri("/payments/{id}", id)
                .headers(h -> h.setBearerAuth(
                    client.getAccessToken().getTokenValue()))
                .retrieve()
                .bodyToMono(PaymentView.class));
    }
}
```

`WebClient` is built with `WebClient.builder().baseUrl(paymentsServer.url("/").toString()).build()`. Never call `block()` on the WebFlux event loop; both the HTTP client and manager operate via publishers. Errors from the token endpoint and resource server flow through `onError` signals, so test them using `StepVerifier`:

```java
StepVerifier.create(reactiveGateway.findById("pay-7"))
    .assertNext(view -> {
        assertEquals("pay-7", view.id());
        assertEquals("SETTLED", view.status());
    })
    .verifyComplete();

assertEquals(1, tokenServer.getRequestCount());
assertEquals(1, paymentsServer.getRequestCount());
```

This assertion snippet sits inside a fixture wired with the reactive manager, `WebClient`, and enqueued responses. On error paths, use `expectErrorMatches(...)` or `expectErrorSatisfies(...)` to verify exception types and causes. Do not use `@WithMockUser` in place of the manager's token acquisition when the goal is verifying the token endpoint.

### 11.3. WebTestClient protecting inbound HTTP

If a Reactive controller uses the gateway above, configure:

```java
WebTestClient webTestClient =
    WebTestClient.bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();
```

Then supply a test principal for the inbound request:

```java
webTestClient.mutateWith(
        SecurityMockServerConfigurers.mockUser("alice")
            .roles("PAYMENTS_VIEWER"))
    .get()
    .uri("/api/payments/pay-7")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.id").isEqualTo("pay-7");
```

Like MockMvc, the test must retain a real `SecurityWebFilterChain`, real gateway bean, local token endpoint, and local Payments API. `mockUser()` verifies **inbound authorization**, not real passwords or IdPs. For a resource server, `mockJwt()` can mock principals and scopes; to prove JWT signatures, test genuinely signed tokens with `ReactiveJwtDecoder`.

With `WebTestClient.bindToServer()` calling a server over TCP, test identity mutators do not modify the server's SecurityContext. To test over a real network, send credentials/cookies/Bearer tokens per protocol and maintain proper session/token lifecycles.

## 12. Integration Contract Test Matrix

| Case | Token endpoint state | Resource endpoint state | What to verify |
| --- | --- | --- | --- |
| No token yet | Issues `access-v1` | Receives Bearer `access-v1`, returns 200 | Exactly 1 POST `/token` and 1 resource GET |
| Unexpired token | Not called a second time | Two valid GETs | Token reused from authorized-client store |
| Expired token | Issues `access-v2` | Receives only Bearer `access-v2` | Manager acquires a new token with right grant |
| `invalid_client` | 401/error JSON | Not called | Never proceeds with stale/empty token |
| `invalid_scope` | 400/error JSON | Not called | Clear grant/permission error, no blind retries |
| Token response missing fields | 200 but violates contract | Not called | Parser/client rejects invalid token |
| Resource returns `401 invalid_token` | Token already issued | 401 | Resource error detected; eviction/retry per policy |
| Resource returns `403 insufficient_scope` | Token already issued | 403 | Refresh is not treated as privilege escalation |
| Resource returns 503 | Token already issued | 503 | Dedicated timeout/backoff policy |
| Two `authorization_code` users | Distinct tokens per principal | Owner-scoped responses | Never uses another user's authorized client |
| Inbound missing role | Not called | Not called | HTTP 403, zero side effects |
| Inbound anonymous | Not called | Not called | HTTP 401/redirect per entry point |
| Inbound authorized role | Valid token | 200 | HTTP 200 and valid outbound contract |
| WebFlux Reactive | Local token endpoint | Local resource endpoint | `Mono` completes/errors properly without blocking event loop |

### 12.1. Proof against "false-green tests"

A contract test is only trustworthy when:

- **The token endpoint genuinely receives requests**, instead of hardcoding tokens inside business logic.
- The resource endpoint checks the Bearer header, rather than succeeding for every request.
- Call counts to both token and resource endpoints are asserted; unintended retries or token refreshes are caught.
- `registrationId`, principal name, and store are seeded properly, preventing wrong-token selection.
- Inbound authentication and authorization still traverse the filter chain when testing the app's HTTP boundary.
- Negative cases confirm the resource API **is never called** when the token endpoint or inbound authorization fails.
- Timeouts, caches, and clocks are intentionally controlled without relying on production IdPs or test ordering.

## 13. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Test passes but production fails on token endpoint | Mocked `OAuth2AuthorizedClientManager` directly | Keep real manager/provider and use a local HTTP token stub |
| Token endpoint stub hit at wrong path | Wrong registration token URI or path prefix | Assert `RecordedRequest` path/method; check registration |
| Missing `Authorization: Basic ...` | Client authentication method isn't Basic | Assert the actual configured method instead of unconditionally requiring Basic |
| Token endpoint called on every GET | Store isn't saving tokens, principal name changes, or expiry is too short | Use a stable technical principal and check storage/clock skew |
| HTTP 403 from Payments API mistaken for expired token | Confused insufficient scope with `invalid_token` | Separate 401/403; never expect refresh to add permissions |
| Stub returns 200 but parser fails | Missing JSON fields, missing `token_type`, or wrong Content-Type | Strictly follow the OAuth2 token response contract |
| Flaky CI failures | Fixed ports, shared MockWebServer queue, shared cache/token store | Use random ports and isolated fixtures |
| `@WithMockUser` has role but outbound fails to fetch token | Assumed mock principal drives outbound manager | Check outbound manager bean and real grant setup |
| Test doesn't actually prove CSRF | Only sent GETs or disabled filters in tests | For session-based POSTs, explicitly test allowed and rejected CSRF cases |
| WebFlux test runs without subscribing | Constructed `Mono` without subscribing | Use `StepVerifier` or `WebTestClient` |
| `@DynamicPropertySource` references unstarted server | Wrong startup order between ApplicationContext and mock server | Start server before property supplier evaluation |
| Uses Alice's token for Bob | Authorized client keyed to wrong principal/registration | Test two users/two registrations and assert exact tokens |
| Fails to prove JWT signature | Used marker string `access-v1-test`/`mockJwt()` | Mint JWS signed with test key and keep real decoder/validator |

## 14. Hands-on Practice

Build a `PaymentsGateway` service as shown in this lesson, using a real `OAuth2AuthorizedClientManager` and two local `MockWebServer` instances. From a Servlet or Reactive API, call a target endpoint requiring `payments.read`.

1. **Define the contract:** Specify `POST /oauth/token`, `grant_type=client_credentials`, client authentication, token response, and `GET /payments/{id}` with Bearer auth.
2. **Happy path:** Fetch the token once, call the Payments API twice, and confirm the token is reused.
3. **Expired path:** Seed an expired access token; verify the client requests a new one using `client_credentials`, without sending `refresh_token`.
4. **Failure path:** Stub `invalid_client`, `invalid_scope`, malformed JSON token responses, and timeouts; assert no resource request is sent without a valid token.
5. **Downstream security:** Stub 401 `invalid_token` and 403 `insufficient_scope`; distinguish error handling from retry policies.
6. **Inbound protection:** Integrate `MockMvc` or `WebTestClient` with the real filter chain. Test authorized roles succeeding, missing roles getting rejected, and anonymous callers getting rejected/redirected.
7. **Inspect contract details:** Use `RecordedRequest` to verify grant, method, path, Basic/Bearer headers, and call counts; do not rely solely on status assertions.
8. **OIDC variant:** Stand up a local IdP stub returning authorization responses/tokens/JWKS/UserInfo per contract; verify sessions, `state`, ID Tokens, and mappings instead of relying solely on `oidcLogin()`.
9. **Data isolation:** Give each test its own token store and mock server state; add a two-registration or two-principal case to catch wrong-token usage.

**Passing criteria:** Tests genuinely traverse the OAuth2 client manager/provider, token response parser, and HTTP client; local test endpoints enforce a defined contract with assertions on actual requests; token-endpoint, resource-endpoint, and inbound-HTTP errors are properly classified; no external network APIs or production credentials are involved.

**Key takeaway:** **Local test endpoints** are not merely places returning canned JSON. They form the **contract boundary** proving the OAuth2 client sent the right grant, parsed/stored/reused the right token, and reacted properly to errors, while inbound HTTP authentication and authorization are still verified by Spring Security. When that boundary is controlled and verified with real HTTP requests, the integration test delivers far more confidence than mocking the entire client and checking a single `200 OK` response.
