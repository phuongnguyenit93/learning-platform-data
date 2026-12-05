# Renewal, Expiration, and Token Acquisition Errors by Mechanism in Use

> **Chapter:** OAuth2 Clients  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Objective:** Verify how an OAuth2 client reuses access tokens, acquires new tokens or refreshes tokens, handles expired tokens, and reacts to errors from the authorization server or resource server. Examples use `spring-security-test` in Servlet (`MockMvc`, `SecurityContext`) and Reactive (`WebTestClient`) contexts, while distinguishing real OAuth2 client tests from tests using mock principals/tokens such as `@WithMockUser`, `oauth2Login()`, and `jwt()`.

An OAuth2 client is the component that **requests and uses tokens to call another API**. It may run behind a web application with logged-in users, or as a background task communicating between two services. In both cases, tokens have lifetimes; how a new token is obtained depends on the authorization grant and the data issued by the authorization server.

A test suite that merely injects a pre-built `OAuth2AuthorizedClient` or `@WithMockUser` into `SecurityContext` can prove a controller works with a valid identity. However, that test suite does not prove the OAuth2 client acquires tokens on its own, reuses unexpired tokens, refreshes on time, or handles token endpoint errors. To test these behaviors, **keep the real `OAuth2AuthorizedClientManager` and providers**, mocking only external endpoints or dependent services at the appropriate boundary.

## 1. Distinguishing Four Events Commonly Lumped Together as "Refresh Token"

| Event | What Happens | Calls the Token Endpoint? | Key Conditions |
| --- | --- | --- | --- |
| **Reuse an unexpired access token** | Retrieves stored `OAuth2AuthorizedClient` and uses existing access token | Typically no | Token remains valid under clock skew and provider policy |
| **Request a new access token via `client_credentials`** | Client authenticates with application credentials to get a new token | Yes, `grant_type=client_credentials` | Valid registration, client authentication, and token endpoint |
| **Refresh an access token** | Uses an issued refresh token to exchange for a new access token | Yes, `grant_type=refresh_token` | Refresh token exists, client/provider supports refresh, refresh token is still accepted |
| **Re-login or re-authorize** | User returns to the authorization server for an authorization-code flow | Multiple HTTP steps; not just token endpoint | Active session/consent/IdP policy and redirect flow |

**Not every grant has a refresh token.** `client_credentials` usually receives an access token without a refresh token; upon expiration, the client calls the token endpoint again using the application's own credentials. With `authorization_code`, the authorization server *may* issue a refresh token. Whether one is issued depends on scopes, consent, IdP policy, and client capabilities.

Under OAuth2, the phrase "token renewal" in team discussions can refer to two different operations: **refreshing with a refresh token** and **re-requesting a new access token with the original grant**. In code and tests, name the exact grant to avoid simulating the wrong mechanism.

### 1.1. Two common processing paths

```mermaid
flowchart TD
    A["Call API needing an OAuth2 access token"] --> B["OAuth2AuthorizedClientManager"]
    B --> C{"Is stored access token<br/>still valid?"}
    C -->|Yes| D["Use current token"]
    C -->|No| E{"Grant and client state"}
    E -->|client_credentials| F["POST /token<br/>grant_type=client_credentials"]
    E -->|Has valid refresh token| G["POST /token<br/>grant_type=refresh_token"]
    E -->|authorization_code unable to refresh| H["Requires re-authorization flow<br/>or app-level error handling"]
    F --> I{"Valid token response?"}
    G --> I
    I -->|Yes| J["Save updated authorized client"]
    I -->|No| K["OAuth2AuthorizationException<br/>and failure handling"]
    J --> L["Send request to resource server"]
    D --> L
```

This diagram illustrates business intent; provider selection order and return behavior also depend on the registered `OAuth2AuthorizedClientProvider` instances. Without a matching provider, the manager **will not invent another way** to acquire a token.

## 2. Spring Security Components Responsible

| Component | Role |
| --- | --- |
| `ClientRegistration` | Grant configuration, client ID/secret, token URI, scopes, client authentication method |
| `ClientRegistrationRepository` / `ReactiveClientRegistrationRepository` | Looks up registration by `registrationId` |
| `OAuth2AuthorizedClient` | Token issued for a `ClientRegistration` and principal name; holds access token and optional refresh token |
| `OAuth2AuthorizedClientService` / `ReactiveOAuth2AuthorizedClientService` | Saves and loads authorized clients, especially suited for background tasks |
| `OAuth2AuthorizedClientRepository` / `ServerOAuth2AuthorizedClientRepository` | Saves or looks up authorized clients within a web request context |
| `OAuth2AuthorizedClientProvider` / `ReactiveOAuth2AuthorizedClientProvider` | Implements grant-specific logic: authorization code, refresh token, client credentials, etc. |
| `OAuth2AuthorizedClientManager` / `ReactiveOAuth2AuthorizedClientManager` | Coordinates lookup, re-authorization, persistence, and error handling |
| `OAuth2AccessTokenResponseClient` / `ReactiveOAuth2AccessTokenResponseClient` | Calls the token endpoint and parses HTTP responses into token responses |

Two key managers on the Servlet side:

- `DefaultOAuth2AuthorizedClientManager` binds to `OAuth2AuthorizedClientRepository` and `HttpServletRequest`/`HttpServletResponse` context, typically used in user-facing web flows.
- `AuthorizedClientServiceOAuth2AuthorizedClientManager` binds to `OAuth2AuthorizedClientService`, suitable for background processes or services running outside servlet requests.

In WebFlux, the two equivalents are `DefaultReactiveOAuth2AuthorizedClientManager` for server request contexts and `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` for requestless tasks.

### 2.1. "Who" is a token stored under?

`OAuth2AuthorizedClient` is tied to `registrationId` and `principalName`. Two requests sharing a client registration but differing in principal can hold two distinct authorized clients.

With `authorization_code`, the principal is usually the logged-in user. **Never share user A's refresh token with user B.** With `client_credentials`, a stable technical principal (such as `billing-batch-job`) keeps token caching consistent across job runs; changing the principal name on every request can cause unnecessary repeated token issuance.

Security note: `OAuth2AuthorizedClient` holds valuable credentials. Use only trusted stores, avoid logging access/refresh tokens, restrict read permissions on storage, and manage expiration/revocation per system policy.

### 2.2. Expiration checks are not simply comparing exact expiration seconds

Access tokens typically have `issuedAt` and `expiresAt`; token endpoints may advertise `expires_in` (seconds). Spring Security providers commonly apply **clock skew** to treat a nearly expired token as needing replacement, preventing a token from expiring mid-flight during a downstream call.

For example, if a token expires at 14:00, a provider with a 60-second skew can proactively replace the token before 14:00. When writing tests, do not assume `expiresAt > now` guarantees the provider will reuse the token. Check the specific provider and clock skew configuration.

A stable test should construct expired fixtures **several minutes in the past** and fresh tokens **many minutes in the future**. For second-level boundary cases, use a controllable clock if supported by the provider or test time policy explicitly; avoid relying on `Thread.sleep(...)`.

## 3. Configuring Client Credentials for a Servlet Background Task

Suppose a batch service calls the Billing API using the `billing-service` registration. Tests will simulate the token endpoint, while Spring Security handles client authentication, request formatting, and token response parsing.

Basic dependencies (Spring Boot 3.x / Spring Security 6.x):

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
```

Example manager bean running independently of servlet requests:

```java
@Configuration
class OAuth2ClientManagerConfig {

    @Bean
    OAuth2AuthorizedClientManager serviceClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .refreshToken()
                .build();

        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClients);
        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

The `clientCredentials()` provider requests tokens for that grant; the `refreshToken()` provider only acts on authorized clients that have a refresh token. Registering both does not cause client credentials to acquire a refresh token automatically.

A task using the manager:

```java
OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
    .withClientRegistrationId("billing-service")
    .principal("billing-batch-job")
    .build();

OAuth2AuthorizedClient client = manager.authorize(request);
if (client == null) {
    throw new IllegalStateException(
        "No provider handles registration billing-service");
}

String tokenValue = client.getAccessToken().getTokenValue();
// Send tokenValue as Authorization: Bearer to the Billing API.
// Do not log tokenValue or return the raw token through application APIs.
```

Avoid scattering manager calls and Bearer header attachment across individual controllers. Place them in an HTTP client or service layer to keep error policies, timeouts, and tests consistent.

## 4. Testing `client_credentials` Token Re-Acquisition with MockWebServer

The next example does not mock `OAuth2AuthorizedClientManager`: we only fake the HTTP token endpoint. `ClientCredentialsOAuth2AuthorizedClientProvider`, the token-response client, and the authorized-client service all run for real.

### 4.1. Test that an expired old access token triggers acquiring a new one

Common static imports include JUnit `assertEquals/assertNotNull`, Spring `AuthorizationGrantType.CLIENT_CREDENTIALS`, `ClientAuthenticationMethod.CLIENT_SECRET_BASIC`; key classes live in `org.springframework.security.oauth2.client.*` and `org.springframework.security.oauth2.core.*`.

```java
@Test
void expiredClientCredentialsTokenIsReacquired() throws Exception {
    MockWebServer tokenServer = new MockWebServer();
    tokenServer.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {
              "access_token": "access-v2",
              "token_type": "Bearer",
              "expires_in": 3600,
              "scope": "billing.read"
            }
            """));
    tokenServer.start();

    try {
        ClientRegistration registration =
            ClientRegistration.withRegistrationId("billing-service")
                .tokenUri(tokenServer.url("/token").toString())
                .clientId("test-client-id")
                .clientSecret("test-client-secret")
                .clientAuthenticationMethod(
                    ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                    AuthorizationGrantType.CLIENT_CREDENTIALS)
                .scope("billing.read")
                .build();

        var registrations =
            new InMemoryClientRegistrationRepository(registration);
        var service =
            new InMemoryOAuth2AuthorizedClientService(registrations);

        // Seed an old authorized client that expired 5 minutes ago.
        Instant now = Instant.now();
        OAuth2AccessToken expiredToken = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "access-v1-expired",
            now.minusSeconds(3600),
            now.minusSeconds(300));

        service.saveAuthorizedClient(
            new OAuth2AuthorizedClient(
                registration, "billing-batch-job", expiredToken),
            new UsernamePasswordAuthenticationToken(
                "billing-batch-job", "N/A", List.of()));

        var manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, service);
        manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build());

        OAuth2AuthorizeRequest authorizeRequest =
            OAuth2AuthorizeRequest
                .withClientRegistrationId("billing-service")
                .principal("billing-batch-job")
                .build();

        OAuth2AuthorizedClient result =
            manager.authorize(authorizeRequest);
        assertNotNull(result);
        assertEquals("access-v2",
            result.getAccessToken().getTokenValue());
        assertEquals("access-v2",
            service.loadAuthorizedClient(
                "billing-service", "billing-batch-job")
                .getAccessToken().getTokenValue());

        RecordedRequest tokenRequest =
            tokenServer.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(tokenRequest);
        assertEquals("/token", tokenRequest.getPath());
        assertTrue(tokenRequest.getBody().readUtf8()
            .contains("grant_type=client_credentials"));
        assertTrue(tokenRequest.getHeader("Authorization")
            .startsWith("Basic "));
    } finally {
        tokenServer.shutdown();
    }
}
```

**About the test code:** `OAuth2AuthorizedClientService.saveAuthorizedClient(...)` also takes an `Authentication`, storing under `authentication.getName()`. Use the fixed principal name `billing-batch-job` for both seeding and `authorize(...)`. The fixture uses `"N/A"` as the credential for the internal test authentication; that is not the password sent to the token endpoint. The token endpoint receives `test-client-id/test-client-secret` via HTTP Basic according to `ClientRegistration`.

To verify that an unexpired token is **reused** without generating a new request, seed an `OAuth2AccessToken` with `expiresAt = now.plusSeconds(3600)`, invoke the manager, and assert the token value remains unchanged; check `tokenServer.getRequestCount() == 0` when the mock server was never called. Keep that test separate from the expired-token case so cached state from a prior test does not interfere.

In production code, `OAuth2AuthorizedClientService` may use JDBC or another repository; tests should verify that storage mechanism as well if required by deployment. `MockWebServer` is used because it verifies the exact grant, HTTP method, headers, and response parsing.

### 4.2. Token endpoint returns an error when acquiring a new token

With client credentials, `invalid_client` can indicate a wrong client ID/secret or client authentication method; `invalid_scope` indicates requested scopes were rejected. These are not errors caused by a user not being logged into the application.

```java
tokenServer.enqueue(new MockResponse()
    .setResponseCode(401)
    .addHeader("Content-Type", "application/json")
    .setBody("""
        {
          "error": "invalid_client",
          "error_description": "Test client authentication failed"
        }
        """));

OAuth2AuthorizationException failure = assertThrows(
    OAuth2AuthorizationException.class,
    () -> manager.authorize(authorizeRequest));

assertEquals("invalid_client",
    failure.getError().getErrorCode());
```

The snippet above is a test fragment **placed within the same fixture** with `tokenServer`, `manager`, and `authorizeRequest` shown earlier. Depending on library version or HTTP response converter, exceptions may be wrapped or mapped to different error codes; check the actual error code received and service-layer policy. What is mandatory in tests is: **never use the expired old token to keep calling downstream** and never report a false success.

Do not retry indefinitely on `invalid_client` or `invalid_scope`: those are usually configuration or permission errors. For timeouts, `server_error`, `temporarily_unavailable`, or HTTP `429`, bounded retries with backoff may apply per policy; also distinguish token-acquisition errors from target-API errors.

## 5. Authorization Code Refresh Tokens: Path and Test Cases

For web apps using `oauth2Login()` or authorization code, `OAuth2AuthorizedClient` may carry a refresh token. The `refreshToken()` provider sends:

```http
POST /token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client credentials>

grant_type=refresh_token&refresh_token=refresh-v1
```

This is a schematic example; client authentication and other parameters depend on the registration and authorization server. Refresh tokens are not always issued, must never be sent in Bearer headers to resource servers, and must never be logged.

### 5.1. Configuration for a client with refresh tokens

In a Servlet web app with requests/sessions:

```java
@Bean
OAuth2AuthorizedClientManager userAuthorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientRepository authorizedClients) {

    DefaultOAuth2AuthorizedClientManager manager =
        new DefaultOAuth2AuthorizedClientManager(
            registrations, authorizedClients);
    manager.setAuthorizedClientProvider(
        OAuth2AuthorizedClientProviderBuilder.builder()
            .authorizationCode()
            .refreshToken()
            .build());
    return manager;
}
```

`DefaultOAuth2AuthorizedClientManager` is meant for web requests; when testing directly outside a request, use a service-based manager and seed the authorized client as shown below. What matters is that **the provider chain includes `refreshToken()`**, not only `authorizationCode()`.

### 5.2. Seeding an expired token and real refresh token in the fixture

Scenario: user `alice` has completed OAuth2 login and the authorized client holds refresh token `refresh-v1`. You do not need to drive a browser or redirects to test refresh logic; seed the exact state in `OAuth2AuthorizedClientService`, then invoke the real manager against a stubbed token endpoint.

```java
@Test
void expiredUserAccessTokenIsRefreshed() throws Exception {
    MockWebServer tokenServer = new MockWebServer();
    tokenServer.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {
              "access_token": "access-v2",
              "token_type": "Bearer",
              "expires_in": 3600,
              "refresh_token": "refresh-v2",
              "scope": "profile"
            }
            """));
    tokenServer.start();

    try {
        ClientRegistration registration =
            ClientRegistration.withRegistrationId("user-portal")
                .clientId("portal-client")
                .clientSecret("portal-test-secret")
                .clientAuthenticationMethod(
                    ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                    AuthorizationGrantType.AUTHORIZATION_CODE)
                .authorizationUri("https://idp.example.test/authorize")
                .tokenUri(tokenServer.url("/token").toString())
                .redirectUri(
                    "{baseUrl}/login/oauth2/code/{registrationId}")
                .scope("profile")
                .build();

        var registrations =
            new InMemoryClientRegistrationRepository(registration);
        var service =
            new InMemoryOAuth2AuthorizedClientService(registrations);

        Instant now = Instant.now();
        OAuth2AccessToken expired = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "access-v1-expired",
            now.minusSeconds(3600),
            now.minusSeconds(300));
        OAuth2RefreshToken refresh = new OAuth2RefreshToken(
            "refresh-v1", now.minusSeconds(3600));

        service.saveAuthorizedClient(
            new OAuth2AuthorizedClient(
                registration, "alice", expired, refresh),
            new UsernamePasswordAuthenticationToken(
                "alice", "N/A", List.of()));

        var manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, service);
        manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                .refreshToken()
                .build());

        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
            .withClientRegistrationId("user-portal")
            .principal("alice")
            .build();

        OAuth2AuthorizedClient renewed = manager.authorize(request);
        assertNotNull(renewed);
        assertEquals("access-v2",
            renewed.getAccessToken().getTokenValue());
        assertEquals("refresh-v2",
            renewed.getRefreshToken().getTokenValue());

        RecordedRequest sent =
            tokenServer.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(sent);
        String body = sent.getBody().readUtf8();
        assertTrue(body.contains("grant_type=refresh_token"));
        assertTrue(body.contains("refresh_token=refresh-v1"));
    } finally {
        tokenServer.shutdown();
    }
}
```

This test does not execute an authorization-code redirect itself, yet it proves the refresh provider is invoked, the refresh token is sent accurately, and the authorized client receives the new access and refresh tokens. When the IdP implements **refresh-token rotation**, verify that the new token is persisted and the old token is not reused on the next refresh.

**When the token response omits `refresh_token`:** do not assume that is an error. Some authorization servers issue only a new access token and keep the old refresh token valid; how the refresh token is preserved depends on the Spring Security provider and IdP contract. Inspect the exact token persisted after refresh. If the IdP requires rotation yet the client retains the old token, fix the authorized-client persistence flow.

### 5.3. What if there is no refresh token?

With `authorization_code` where the IdP did not issue a refresh token, the `refreshToken()` provider cannot refresh. In an interactive web app, the user must go through the authorization flow again when policy requires a fresh token; that may involve a redirect/re-auth, not a self-initiated refresh request from the client.

With `client_credentials`, simply configure the `clientCredentials()` provider to request a new token when the access token expires. Do not fabricate a fake `OAuth2RefreshToken` for a grant that does not receive refresh tokens.

## 6. Errors to Distinguish: Token Endpoint, Refresh Token, Downstream API

| Error Source | Common Symptoms | Behavior to Test |
| --- | --- | --- |
| Token endpoint: `invalid_client` | Client ID, secret, or authentication method rejected | Record config error; do not use old token, do not retry infinitely |
| Token endpoint: `invalid_scope` / `unauthorized_client` | Scope/grant not permitted | Reject operation and report the true cause per policy |
| Token endpoint: `invalid_grant` on refresh | Refresh token expired, revoked, or invalid | Do not keep retrying refresh with old token; handle deleting/invalidating authorized client and require re-authorization if needed |
| Token endpoint: `server_error`, `temporarily_unavailable` | IdP temporarily failing | Conditional bounded retry/backoff; emit appropriate logs/metrics |
| Token endpoint: timeout, connection drop, HTTP 5xx/429, malformed JSON | Cannot obtain valid token response | Fail cleanly; avoid calling downstream with an expired token |
| Resource server: `401 invalid_token` | Token revoked or rejected by target API | Handle failure notification/eviction via failure handler; consider bounded retry |
| Resource server: `403 insufficient_scope` | Token may be valid but lacks permissions | Do not treat refresh as a way to escalate privileges; requires proper scope/consent/policy |
| Resource server: timeout/5xx | Target API failed after token was already acquired | Handle as a separate downstream error, not an OAuth2 token endpoint failure |

### 6.1. `invalid_grant` is not `invalid_client`

With refresh, `invalid_grant` usually means **the refresh token can no longer be used**. Typical recovery in a web app is removing the stale authorized client and sending the user through an appropriate authorization flow. With client credentials, `invalid_client` relates to application configuration, where fixing the secret/cert or grant permissions is the remedy.

Spring Security includes `OAuth2AuthorizationFailureHandler` implementations that support removing an authorized client when needed. Default behavior can differ by manager, WebClient integration, and version. Do not simply assume `invalid_grant` makes the token vanish from every store. **Inspect state before and after the failure** and verify which failure handler is actually configured.

Service-level test example:

```java
// Pseudocode describing assertions; use the refresh fixture from section 5.
tokenEndpointReplies("invalid_grant", 400);

assertThrows(OAuth2AuthorizationException.class,
    () -> manager.authorize(request));

// If policy requires removing the authorized client, check
// loadAuthorizedClient("user-portal", "alice") is null,
// or verify the failure handler was invoked to remove it.
```

`tokenEndpointReplies(...)` is an **illustrative helper**, not a Spring Security API. Real tests must build the MockWebServer HTTP response and configure the failure handler according to application rules.

### 6.2. Should a `401` from the target API always trigger an immediate refresh?

Not always. The resource server may reject a token because it was revoked early, has an invalid issuer/audience, or was sent to the wrong target. The exchange filter can be configured to report failure to the authorized-client manager and remove the stored client; on the next call, the manager requests a new token using the appropriate grant.

On Servlet, `ServletOAuth2AuthorizedClientExchangeFilterFunction` integrates failure handlers; on Reactive, it is `ServerOAuth2AuthorizedClientExchangeFilterFunction`. Depending on how the filter function is constructed (via repository or via manager), default failure handlers can differ; confirm your active configuration.

Avoid infinite retry loops like "API returns 401 → refresh → retry → 401 → refresh…". Bound retry counts, protect requests with side effects, and distinguish `invalid_token` from `insufficient_scope`. A `403` due to missing permissions does not mean refreshing the token will conjure additional scopes.

## 7. MockMvc: Keeping Inbound HTTP Security and Testing the Outbound OAuth2 Client

An application that both handles HTTP login and calls external services with access tokens actually has **two security paths**:

```mermaid
flowchart LR
    A["Test with MockMvc"] --> B["Spring Security filter chain<br/>Inbound HTTP"]
    B --> C["Controller / service"]
    C --> D["OAuth2AuthorizedClientManager<br/>Outbound token"]
    D --> E["Mock authorization server<br/>POST /token"]
    C --> F["Mock downstream API<br/>Authorization: Bearer"]
```

Helpers from `spring-security-test` have different goals:

| Test Helper / Technique | What It Verifies | What It Does Not Verify By Itself |
| --- | --- | --- |
| `@WithMockUser` | Inbound request authorization with a pre-built principal | OAuth2 login, token endpoint, refresh token |
| `oauth2Login()` / `oidcLogin()` | Request principal and authorities after mock login | Real authorization-code flow, token exchange, refresh |
| `oauth2Client()` | Code behavior when a pre-built `OAuth2AuthorizedClient` is supplied to the test | Automatic token acquisition/refresh over HTTP |
| Real Bearer JWT + `MockMvc` | Resource Server verification of inbound tokens if real decoder/filter is kept | OAuth2 client acquiring tokens to call other APIs |
| Real manager + token endpoint HTTP stub | New token issuance, refresh, error parsing, authorized-client persistence | Login callback itself against a live IdP |
| Real manager + token endpoint stub + downstream stub | Token attached to outbound request, external error handling | Production IdP connectivity |

Example testing a controller after a user has logged in with OAuth2:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class BillingEndpointIT {
    @Autowired MockMvc mvc;

    @Test
    void authenticatedUserCanInvokeBillingAction() throws Exception {
        mvc.perform(get("/api/billing")
                .with(oauth2Login()
                    .authorities(new SimpleGrantedAuthority("ROLE_USER"))))
            .andExpect(status().isOk());
    }
}
```

This test assumes `GET /api/billing` exists and requires `ROLE_USER`. It tests the security filter, controller, and response body if further assertions are added. **It does not prove a token was acquired or refreshed**. To verify that, the controller request must actually invoke the service holding a real manager while the token endpoint and downstream API are stubbed; inspect request counts, grant type, and the `Authorization` header on the target API.

If the inbound HTTP endpoint forbids anonymous users, add a `401` or `302` (redirect to OAuth2 login) test matching the entry point configuration; if the user lacks a role, assert `403`. Never confuse **inbound application status codes** with `401/403` returned by a downstream API to the application's OAuth2 client.

### 7.1. Why can `oauth2Client()` give a false green on refresh tests?

MockMvc's `oauth2Client("user-portal")` creates/pre-installs an `OAuth2AuthorizedClient` on the request. It is a good choice when the goal is testing handling of an existing token, but if the test never goes through the manager and token endpoint, changing fixture expiration may not trigger refresh at all. Passing when a token is already supplied **is insufficient evidence** for token renewal mechanics.

When testing refresh, include at least one direct assertion on `grant_type=refresh_token` at the token stub, persistence of the new token, and the downstream request using the new token. For client credentials, assert `grant_type=client_credentials` accordingly.

## 8. Reactive: Non-Blocking Token Management with WebTestClient

WebFlux uses `ReactiveOAuth2AuthorizedClientManager` and providers returning `Mono<OAuth2AuthorizedClient>`. For a worker without an HTTP server request:

```java
@Bean
ReactiveOAuth2AuthorizedClientManager reactiveServiceManager(
        ReactiveClientRegistrationRepository registrations,
        ReactiveOAuth2AuthorizedClientService authorizedClients) {

    AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager manager =
        new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
            registrations, authorizedClients);

    manager.setAuthorizedClientProvider(
        ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
            .clientCredentials()
            .refreshToken()
            .build());
    return manager;
}
```

Execution example:

```java
OAuth2AuthorizeRequest request =
    OAuth2AuthorizeRequest.withClientRegistrationId("billing-service")
        .principal("billing-batch-job")
        .build();

Mono<OAuth2AuthorizedClient> clientMono =
    reactiveManager.authorize(request);

return clientMono.switchIfEmpty(Mono.error(
    new IllegalStateException("No matching authorized client")))
    .flatMap(client -> webClient.get()
        .uri("https://billing.example.test/api/invoices")
        .headers(h -> h.setBearerAuth(
            client.getAccessToken().getTokenValue()))
        .retrieve()
        .bodyToMono(String.class));
```

This is a code fragment inside a method returning `Mono<String>`, with `reactiveManager` and `webClient` injected. In WebFlux, never call `block()` on an event-loop thread to wait for refresh, avoiding blocking execution threads.

### 8.1. Testing the Reactive provider

You can use `WebTestClient` for inbound HTTP and `StepVerifier` for the manager, depending on the scope under verification:

```java
StepVerifier.create(reactiveManager.authorize(request))
    .assertNext(client -> {
        assertEquals("access-v2",
            client.getAccessToken().getTokenValue());
    })
    .verifyComplete();
```

The fixture needs a `ReactiveOAuth2AuthorizedClientService` holding an expired access token, a `ReactiveClientRegistrationRepository`, and a stubbed token endpoint issuing a new token. Do not mock `ReactiveOAuth2AuthorizedClientManager` if the goal is testing refresh. In normal flows, `Mono.empty()` can indicate the provider cannot authorize under the current configuration; handle it explicitly as shown above.

For WebFlux APIs using OIDC/OAuth2 login, `WebTestClient.bindToApplicationContext(applicationContext).apply(SecurityMockServerConfigurers.springSecurity())` keeps WebFilters active in tests. `mockOAuth2Login()` and `mockOAuth2Client()` (where supported in your version) configure OAuth2 test state, yet do not replace a token endpoint stub and real provider.

When using `WebClient` with `ServerOAuth2AuthorizedClientExchangeFilterFunction`, verify how the client registration is selected and how the failure handler processes `401/403` errors from downstream. Do not assume that merely calling `retrieve()` automatically refreshes a token once and retries the request; retry policies must be designed and tested explicitly.

## 9. End-to-End Integration Scenario: Acquire Token Then Call Resource Server

A thorough integration suite should walk through at least these steps:

1. Stub token endpoint returns valid `access-v1`. Call the service the first time: assert `POST /token` uses the right grant and downstream receives `Bearer access-v1`.
2. Call again with the same `registrationId/principalName` while the token is valid: assert the manager reuses the stored token with no new token request.
3. Seed or expire the token using controlled time. The next call receives `access-v2` from the token endpoint: assert downstream receives the new token and does not use `access-v1`.
4. With authorization code, prepare an old refresh token; the token endpoint replies with `refresh-v2`. Assert authorized-client storage keeps the new token.
5. Token endpoint returns `invalid_grant`: assert downstream is not called with the expired access token; authorized client state is handled according to the failure handler.
6. Downstream returns `401 invalid_token` and then `403 insufficient_scope` in two separate tests: assert error handling, eviction/retry, or reporting matches each case.

Across all steps, separate the mock endpoints into two servers or two distinct routes. Use loopback URLs on random ports, never calling production OAuth2 services. Each test should have an isolated authorized-client store, clock, and fixture so tests do not depend on execution order.

### 9.1. Coverage matrix table

| Grant / State | Test Setup | Expected Outcome |
| --- | --- | --- |
| `client_credentials`, no token yet | Stub token endpoint returns 200 | Requests new token, saves token, downstream receives Bearer |
| `client_credentials`, valid token | Seed unexpired token | Reuses old token, does not call token endpoint |
| `client_credentials`, expired token | Seed expired token | Requests new token via `client_credentials` |
| `authorization_code`, expired token with refresh token | Seed refresh token, stub 200 | Calls `refresh_token`, saves new access token |
| `authorization_code`, expired token without refresh token | Do not seed refresh token | Does not auto-refresh; handles reauthorization per application |
| Refresh token revoked | Stub `invalid_grant` | Clear failure; policy removes authorized client / requires re-login |
| Wrong secret or grant permission | Stub `invalid_client`/`unauthorized_client` | No infinite retries; reports configuration error |
| Token endpoint temporary failure | Timeout/5xx/429 | Error classified; bounded retry if configured |
| Downstream rejects token | `401 invalid_token` | Controlled failure handler/reacquire, never keeps reusing stale token |
| Downstream insufficient scope | `403 insufficient_scope` | Do not expect refresh to escalate permissions |
| Concurrent requests with same expired token | Multiple threads with same principal/registration | Measure possibility of multiple token requests; consider single-flight/locking if needed |

### 9.2. Testing concurrent token acquisition

When multiple requests observe an expired token simultaneously, some systems send multiple requests to the token endpoint before the new token is saved. Spring Security's manager should not be assumed to act as a "single-flight" mechanism across every store and scenario. Under high load, measure actual token request counts and consider caching/synchronization at the appropriate layer.

Concurrency tests should use a barrier so multiple tasks start together, a token endpoint stub counting requests, and assertions matching the desired contract. Avoid arbitrarily locking threads with `synchronized` in Reactive code; asynchronous coordination and distributed storage require dedicated designs.

## 10. Common Mistakes When Writing OAuth2 Client Tests

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Access token is not refreshed despite expiration | Missing `refreshToken()` provider; no refresh token present; manager not invoked | Inspect grant, provider chain, authorized client, and request path |
| `client_credentials` tries to send `refresh_token` | Test/implementation assumes every grant has a refresh token | Replace with requesting a new token via `client_credentials` |
| Token endpoint called repeatedly on every request | Principal name changes, storage fails to save, very short token lifetime, skew too large | Check principal name, token expiry, and save events |
| Token is still valid yet test calls token endpoint again | Token is near expiry within the clock skew window | Use fixtures well away from the expiry boundary or set an explicit clock |
| Refresh succeeds but next call uses the old refresh token | Storage not updated or refresh rotation not persisted | Assert the new token in the authorized-client service/repository |
| `@WithMockUser` test passes, production fails to get tokens | Test only built a principal without running the OAuth2 client manager | Add real manager + HTTP token stub tests |
| Downstream returns `401` yet token keeps being reused | Authorization failure handler not wired, eviction policy mismatch | Inspect WebClient exchange filter and store |
| Downstream `403` handled as expired token | Confusing `insufficient_scope` with `invalid_token` | Separate authentication, authorization, and scope permissions |
| Reactive code hangs | Using a blocking HTTP client or `block()` on an event-loop | Use reactive manager/WebClient, test async timeouts |
| Order-dependent tests | Shared authorized-client store and token stub state | Isolate fixtures or reset store properly |
| Secrets/tokens exposed in CI logs | Logging full requests/tokens | Restrict logs, mask headers, never log real refresh tokens |

## 11. Hands-on Exercise

Build a service calling the `Billing API` using an OAuth2 client registered as `billing-service` with `client_credentials`. Set up an HTTP stub token endpoint and a stub Billing API. Write tests for missing token, valid token, expired token, wrong secret, and timeout. Then add a `user-portal` registration using `authorization_code`; seed an authorized client with a refresh token and write cases for successful refresh, revoked refresh token, and responses with/without a new refresh token.

Next, place the service behind a Servlet endpoint protected by Spring Security. Use `MockMvc` + `oauth2Login()` to test inbound HTTP authorization; in the same test or a separate service test, verify the real token manager handles outbound calls. Build an equivalent version on WebFlux with `WebTestClient` and a reactive manager.

**A solution meets requirements when it proves:**

1. Unexpired access tokens are reused according to the manager's actual expiry/skew policy.
2. Expired `client_credentials` acquires a new token with the right grant; `authorization_code` refreshes only when an appropriate refresh token exists.
3. New token responses are persisted under `registrationId + principalName`; refresh-token rotation does not leave the client reusing a superseded token.
4. Token endpoint errors and downstream errors are distinguished; no infinite retries occur and expired tokens are never sent as if valid.
5. Tests clearly distinguish what is mocked (principal, authorized client, token endpoint, or downstream) from what is genuinely verified (filter chain, manager/provider, token storage, HTTP requests).

**Takeaway:** In `SPRING_SECURITY_TESTING`, `@WithMockUser`, `oauth2Login()`, and `oauth2Client()` are the right tools for testing application behavior given an existing authentication state. To prove **renewal, expiration, and token acquisition errors**, run the actual OAuth2 authorized-client manager/provider for the active grant and observe interactions with a mock token endpoint alongside persisted token state.
