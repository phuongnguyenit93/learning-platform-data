# Testing an External Service Client Layer Using an Authorized Client

In the **OAuth2 Clients** chapter of the **SPRING_SECURITY_TESTING** module, we verify authentication, authorization, and HTTP protection using `spring-security-test` on both Servlet and Reactive stacks. Tools such as `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC data help verify whether requests are permitted or denied. Another real-world scenario that is easy to overlook is **our application acting as an OAuth2 Client when calling an external API**.

For example: an invoice management application receives a request from an employee, then calls `GET https://partner.example.test/invoices/{id}`. The partner API requires an access token in the `Authorization: Bearer ...` header. The token must belong to the right client registration, the right allowed principal/context, carry appropriate scopes, and be valid. If tests only mock a user logged into our application, we have not yet proved that the token is properly attached to the **outgoing request**.

This lesson focuses on how to test an external service client layer that uses **`OAuth2AuthorizedClient`**: creating controlled authorized client fixtures, mocking `OAuth2AuthorizedClientManager`, capturing and verifying outbound HTTP, testing missing client/token branches, and handling errors. It also distinguishes these tests from `oauth2Login()`, `oauth2Client()` in MockMvc, and Reactive flows.

## 1. Two HTTP Directions and Two Different OAuth2 Roles

Suppose there are three systems:

```mermaid
sequenceDiagram
    participant U as User / caller
    participant A as Our application
    participant M as OAuth2AuthorizedClientManager
    participant P as Partner API
    U->>A: GET /api/invoices/inv-42
    A->>M: authorize(registrationId, principal)
    M-->>A: OAuth2AuthorizedClient (access token)
    A->>P: GET /invoices/inv-42 + Bearer token
    P-->>A: 200 / 401 / 403 / 5xx
    A-->>U: Response per application contract
```

There are two security directions to distinguish:

| Step | Application's Role | What Must Be Checked |
| --- | --- | --- |
| Caller invokes our endpoint | OAuth2 Resource Server or login-protected app | Is the inbound caller authenticated and authorized to call our API? |
| Application calls partner service | OAuth2 Client | Was the right client registration selected, an authorized client obtained, and the right **access token** sent to the partner? |
| Partner verifies Bearer token | Partner's Resource Server | Does the token have the right scope/audience and validity under the partner's rules? |

A `200` result on the inbound endpoint is not enough to prove the outgoing header is right. Conversely, a passing outbound HTTP test does not prove inbound requests are strictly authorized. The two directions must be tested separately or combined in a deliberate integration test.

## 2. What Is `OAuth2AuthorizedClient` and Which Part Should Be Mocked?

In Spring Security OAuth2 Client:

- **`ClientRegistration`** describes a registered client, such as `partner-api`, with client ID, grant type, token endpoint, scopes, and required settings.
- **`OAuth2AuthorizedClient`** associates a `ClientRegistration` with a principal name and an issued access token; for some grants, it also includes a refresh token.
- **`OAuth2AuthorizedClientManager`** processes an authorization request, retrieving a stored authorized client, issuing a new token, or refreshing depending on the configured providers/grants. Its `authorize(...)` method may return `null` when authorization cannot proceed under the manager/provider contract, or throw an exception when authorization fails.
- **`OAuth2AuthorizedClientRepository` / `OAuth2AuthorizedClientService`** store and load authorized clients according to the request/principal context. They are not JWT decoders.

```java
OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
        .withClientRegistrationId("partner-api")
        .principal(authentication)
        .build();

OAuth2AuthorizedClient client = authorizedClientManager.authorize(request);
```

The result of `authorize(...)` depends on the registration ID, principal, grant type, token storage, and manager configuration. With **authorization code**, the authorized client typically belongs to a logged-in user; with **client credentials**, the token represents the application and the manager is commonly used in a service or background task. You should not grab user A's token to call a request on behalf of user B, or mistakenly use a token from a different client registration.

At the API-calling layer, a stable test typically mocks the **manager** and keeps the real HTTP logic of the class under test intact. A separate suite of tests can verify the real manager/provider, token store, refresh, and token endpoint calls when those behaviors are in scope to verify.

## 3. Defining the Test Contract Before Writing Code

Suppose `PartnerInvoiceClient` is responsible for:

1. Requesting an authorized client with `clientRegistrationId = "partner-api"` and the supplied principal.
2. If the manager does not supply an authorized client, stopping before sending HTTP to the partner.
3. Extracting the **access token** from the authorized client and setting the exact header `Authorization: Bearer <token>`.
4. Calling the expected HTTP method, URL, and partner parameters; deserializing the JSON response into the application's data type.
5. Never printing tokens into logs or placing tokens into bodies, URLs, or exception messages.
6. Returning a controlled error when the partner responds with 401/403/5xx; do not assume an outbound error translates directly into the HTTP status returned to the inbound caller.

For a small client class, the most important tests are the **happy path**, **missing authorized client**, **partner rejects Bearer token**, and **correct registration/principal**. When the class uses an HTTP client that attaches tokens automatically, also test token propagation configuration and authorized client selection.

## 4. Servlet Example: Using the Manager to Call a Partner REST API

The following example uses Spring Framework 6.1+ `RestClient` (common in Spring Boot 3.2+ apps). If your project uses an older version, `WebClient` or `RestTemplate` can be used; the testing principles and header verification requirements remain unchanged.

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.web.client.RestClient;

record Invoice(String id, long amount) {}

final class PartnerInvoiceClient {
    private static final String REGISTRATION_ID = "partner-api";

    private final OAuth2AuthorizedClientManager manager;
    private final RestClient http;

    PartnerInvoiceClient(
            OAuth2AuthorizedClientManager manager,
            RestClient http) {
        this.manager = manager;
        this.http = http;
    }

    Invoice fetchInvoice(String invoiceId, Authentication principal) {
        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
                .withClientRegistrationId(REGISTRATION_ID)
                .principal(principal)
                .build();

        OAuth2AuthorizedClient authorizedClient = manager.authorize(request);
        if (authorizedClient == null) {
            throw new IllegalStateException(
                    "No authorized client for partner-api");
        }
        if (!REGISTRATION_ID.equals(
                authorizedClient.getClientRegistration().getRegistrationId())) {
            throw new IllegalStateException(
                    "Unexpected OAuth2 client registration");
        }

        String accessToken =
                authorizedClient.getAccessToken().getTokenValue();

        return http.get()
                .uri("/invoices/{id}", invoiceId)
                .headers(headers -> headers.setBearerAuth(accessToken))
                .retrieve()
                .body(Invoice.class);
    }
}
```

This class **explicitly** obtains the authorized client and attaches the Bearer token with `HttpHeaders.setBearerAuth(...)`. It is straightforward to verify the exact value sent. In real applications, an OAuth2 HTTP client interceptor/filter may acquire and attach tokens automatically; a later section examines how to test that mechanism.

This example assumes a `RestClient` bean has been configured with base URL `https://partner.example.test`, and `OAuth2AuthorizedClientManager` is configured to handle `partner-api`. Because this is a Servlet application calling an external API, you do not need to create mock JWTs with `jwt()` or use `@WithMockUser` to turn a partner token into a real access token.

## 5. Testing a Mock Manager and Real Outbound HTTP with `MockRestServiceServer`

The goal is **no network calls**, while still running the full logic of `PartnerInvoiceClient` and letting `RestClient` construct the HTTP request. `MockRestServiceServer` from `spring-test` intercepts the request and lets you assert method, URL, headers, and response body.

The JUnit 5 + Mockito example below is a self-contained test suite. `manager` is a test double; `RestClient` and the header-attaching code are real.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

class PartnerInvoiceClientTest {

    private OAuth2AuthorizedClientManager manager;
    private PartnerInvoiceClient client;
    private MockRestServiceServer server;

    private final Authentication caller =
            new TestingAuthenticationToken("service-worker", "test-only");

    @BeforeEach
    void setUp() {
        manager = mock(OAuth2AuthorizedClientManager.class);

        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://partner.example.test");
        server = MockRestServiceServer.bindTo(builder).build();
        client = new PartnerInvoiceClient(manager, builder.build());
    }

    private static OAuth2AuthorizedClient sampleAuthorizedClient() {
        return sampleAuthorizedClient("partner-api");
    }

    private static OAuth2AuthorizedClient sampleAuthorizedClient(
            String registrationId) {
        ClientRegistration registration = ClientRegistration
                .withRegistrationId(registrationId)
                .clientId("partner-client")
                .clientSecret("test-only-not-a-real-secret")
                .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
                .tokenUri("https://issuer.example.test/oauth/token")
                .build();

        OAuth2AccessToken token = new OAuth2AccessToken(
                OAuth2AccessToken.TokenType.BEARER,
                "token-from-manager",
                Instant.parse("2030-01-15T10:00:00Z"),
                Instant.parse("2030-01-15T11:00:00Z"),
                Set.of("invoices.read"));

        return new OAuth2AuthorizedClient(
                registration, "service-worker", token);
    }

    @Test
    void sendsAuthorizedClientBearerToken() {
        when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
                .thenReturn(sampleAuthorizedClient());

        server.expect(requestTo(
                        "https://partner.example.test/invoices/inv-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer token-from-manager"))
                .andRespond(withSuccess(
                        "{\"id\":\"inv-42\",\"amount\":900}",
                        MediaType.APPLICATION_JSON));

        Invoice result = client.fetchInvoice("inv-42", caller);

        assertEquals("inv-42", result.id());
        assertEquals(900L, result.amount());
        server.verify();

        ArgumentCaptor<OAuth2AuthorizeRequest> capture =
                ArgumentCaptor.forClass(OAuth2AuthorizeRequest.class);
        verify(manager).authorize(capture.capture());
        assertEquals(
                "partner-api", capture.getValue().getClientRegistrationId());
        assertEquals(
                "service-worker", capture.getValue().getPrincipal().getName());
    }

    @Test
    void noAuthorizedClient_stopsBeforeCallingHttp() {
        when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
                .thenReturn(null);

        assertThrows(
                IllegalStateException.class,
                () -> client.fetchInvoice("inv-42", caller));

        // No HTTP expectation declared: the class must not send any request.
        server.verify();
    }

    @Test
    void wrongClientRegistration_doesNotSendToken() {
        when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
                .thenReturn(sampleAuthorizedClient("other-api"));

        assertThrows(
                IllegalStateException.class,
                () -> client.fetchInvoice("inv-42", caller));
        server.verify();
    }

    @Test
    void partnerReturns401_mustNotBeTreatedAsSuccess() {
        when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
                .thenReturn(sampleAuthorizedClient());

        server.expect(requestTo(
                        "https://partner.example.test/invoices/inv-42"))
                .andExpect(header(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer token-from-manager"))
                .andRespond(withStatus(HttpStatus.UNAUTHORIZED)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"error\":\"invalid_token\"}"));

        RestClientResponseException error = assertThrows(
                RestClientResponseException.class,
                () -> client.fetchInvoice("inv-42", caller));

        assertEquals(401, error.getStatusCode().value());
        server.verify();
    }
}
```

All test data is constructed entirely inside the test suite. `clientSecret` and token strings are synthetic data, never reused in production. Fixed timestamps keep tests independent of wall-clock time. `MockRestServiceServer` produces simulated HTTP responses without starting a real partner service or calling the issuer's token endpoint.

The first test provides two **independent** pieces of proof: the manager was called with the right `registrationId`/principal, and the outgoing request went to the right URL with the Bearer token the manager issued. The `wrongClientRegistration_doesNotSendToken` test also proves that a client from another registration is rejected before any request is sent. Asserting only the returned `Invoice` could miss bugs where the token is omitted or another registration's token is sent.

## 6. Testing Error Branches and Test Scope of Responsibility

When `manager.authorize(...)` returns `null`, the example class must stop before calling the partner. Tests must prove **no outbound request** occurs; asserting only the exception without observing HTTP can miss side effects.

When the manager throws `OAuth2AuthorizationException`, that is a failure during token acquisition/authorization, distinct from the partner returning `401` after the request is sent. You can set a separate expectation:

```java
when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
        .thenThrow(new OAuth2AuthorizationException(
                new OAuth2Error(
                        "invalid_client",
                        "Client authorization failed",
                        null)));

assertThrows(
        OAuth2AuthorizationException.class,
        () -> client.fetchInvoice("inv-42", caller));
```

The required imports for this snippet are `org.springframework.security.oauth2.core.OAuth2AuthorizationException` and `org.springframework.security.oauth2.core.OAuth2Error`. In real systems, the service may translate this exception into an appropriate domain error; tests should match the designed contract. Never include raw access tokens, client secrets, or sensitive details in error messages.

**Distinguishing errors:**

| Case | Point of Failure | What to Verify |
| --- | --- | --- |
| Missing authorized client | Before HTTP request | No request sent to partner, expected message/exception |
| Client authorization failed | While manager issues/refreshes token | No HTTP sent without a valid token |
| Partner returns `401` | Outbound request was sent | Token was attached properly; partner auth error is not swallowed |
| Partner returns `403` | Partner resource server denies permission | Do not switch to a higher-privilege token or retry blindly |
| Partner returns `500`/timeout | Partner system error | Timeout/retry/circuit breaker rules if configured |
| Service returns invalid or empty JSON | Response deserialization | Decoding/error-mapping behavior per service contract |

**Do not claim refresh tokens work based on a mocked-manager test.** In this suite, `manager.authorize(...)` is stubbed to return a pre-built client; it never checks token expiration or performs refresh. To prove automatic token renewal, test a real `OAuth2AuthorizedClientManager` with `OAuth2AuthorizedClientProvider`, a test repository/service, and a mock token endpoint, or write a separate test observing two authorize calls before and after expiration.

## 7. Using `WebClient` and an Auto-Attaching OAuth2 Filter

In Servlet applications using `WebClient`, Spring Security provides `ServletOAuth2AuthorizedClientExchangeFilterFunction` to select an authorized client and attach the access token to requests. Conceptual configuration example:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.web.reactive.function.client
        .ServletOAuth2AuthorizedClientExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;

ServletOAuth2AuthorizedClientExchangeFilterFunction oauth =
        new ServletOAuth2AuthorizedClientExchangeFilterFunction(manager);

WebClient partnerClient = WebClient.builder()
        .apply(oauth.oauth2Configuration())
        .build();

// A specific call specifies the registration used for this partner.
partnerClient.get()
        .uri("https://partner.example.test/invoices/inv-42")
        .attributes(
                ServletOAuth2AuthorizedClientExchangeFilterFunction
                        .clientRegistrationId("partner-api"))
        .retrieve()
        .bodyToMono(String.class);
```

When testing code that uses an auto-attaching filter, **do not replace the entire `WebClient` with a mock returning a canned DTO**, because that skips the filter and cannot catch wrong Bearer headers. Attach a test `ExchangeFunction` or mock HTTP server to `WebClient`, mock the manager to return an authorized client, and assert the outbound request has:

- An accurate, non-duplicated `Authorization: Bearer <access-token>` header.
- Registration ID `partner-api` selected for requests to the right partner.
- The principal/authorized client matching the active context.
- No token attached to requests targeting unpermitted hosts or client registrations.

Avoid enabling default-client auto-attachment for **every** request without evaluating the scope of that `WebClient`. If an HTTP client is shared across multiple hosts, automatic token propagation can leak partner A's token to partner B. Select the registration ID or authorized client explicitly per call and write tests isolating destinations.

For background jobs lacking an HTTP servlet request, choose the right manager type. `DefaultOAuth2AuthorizedClientManager` is typically used with `OAuth2AuthorizedClientRepository` inside a servlet request context; `AuthorizedClientServiceOAuth2AuthorizedClientManager` fits out-of-request tasks and `OAuth2AuthorizedClientService`. Tests must reproduce the actual context of the code path under execution.

## 8. `oauth2Login()`, `oauth2Client()`, and `@WithMockUser` in MockMvc

Spring Security Test includes post-processors supporting OAuth2 Client:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Client;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/proxy/invoices/inv-42")
        .with(oauth2Login())
        .with(oauth2Client("partner-api")))
    .andExpect(status().isOk());
```

In an MVC context configured with OAuth2 Client, `oauth2Login()` mocks an OAuth2-authenticated principal; `oauth2Client("partner-api")` supplies a mock authorized client to the repository/request context. This is useful if a controller takes `@RegisteredOAuth2AuthorizedClient` or reads the authorized client from the request. These post-processors do not execute the authorization code flow, call a token endpoint, or prove the outbound request sent the right Bearer header.

You can attach a specific access token to the mock authorized client:

```java
OAuth2AccessToken accessToken = new OAuth2AccessToken(
        OAuth2AccessToken.TokenType.BEARER,
        "mock-partner-token",
        Instant.parse("2030-01-15T10:00:00Z"),
        Instant.parse("2030-01-15T11:00:00Z"),
        Set.of("invoices.read"));

mockMvc.perform(get("/api/proxy/invoices/inv-42")
        .with(oauth2Login())
        .with(oauth2Client("partner-api").accessToken(accessToken)))
    .andExpect(status().isOk());
```

This snippet illustrates a request fixture; to verify outbound logic, you must still observe `RestClient`/`WebClient` or a mock HTTP server. The example only succeeds when the MVC endpoint, security config, authorized-client repository, and required test dependencies are present. If production code **explicitly calls `OAuth2AuthorizedClientManager`** as in section 4, test the manager with a mock/spy or manager integration test; do not assume `oauth2Client()` replaced every authorization mechanism.

`@WithMockUser` only supplies a mock principal/`Authentication` to SecurityContext. It **does not create an `OAuth2AuthorizedClient`** or an access token for an external API. Likewise, `jwt()` and `opaqueToken()` simulate a Resource Server receiving a Bearer token, solving a different problem from an OAuth2 Client obtaining a token to call a partner.

## 9. Reactive: Testing Non-Blocking Outbound Calls

With WebFlux, use `ReactiveOAuth2AuthorizedClientManager` and `WebClient`. `authorize(...)` returns `Mono<OAuth2AuthorizedClient>`; never call `block()` on the event loop. Service class design example:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record PartnerInvoice(String id, long amount) {}

final class ReactivePartnerInvoiceClient {
    private final ReactiveOAuth2AuthorizedClientManager manager;
    private final WebClient http;

    ReactivePartnerInvoiceClient(
            ReactiveOAuth2AuthorizedClientManager manager,
            WebClient http) {
        this.manager = manager;
        this.http = http;
    }

    Mono<PartnerInvoice> fetch(String id, Authentication principal) {
        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
                .withClientRegistrationId("partner-api")
                .principal(principal)
                .build();

        return manager.authorize(request)
                .switchIfEmpty(Mono.error(new IllegalStateException(
                        "No authorized client for partner-api")))
                .flatMap(client -> http.get()
                        .uri("/invoices/{id}", id)
                        .headers(headers -> headers.setBearerAuth(
                                client.getAccessToken().getTokenValue()))
                        .retrieve()
                        .bodyToMono(PartnerInvoice.class));
    }
}
```

Unit tests can stub the manager to return `Mono.just(authorizedClient)` or `Mono.empty()`, supply an `ExchangeFunction`/mock HTTP server to `WebClient`, and use `StepVerifier` to verify emitted values or errors. To test inbound requests of a WebFlux application, use `WebTestClient` with `SecurityWebFilterChain`, while still verifying outbound requests separately.

Spring Security also provides `ServerOAuth2AuthorizedClientExchangeFilterFunction` for WebFlux to automatically acquire authorized clients and attach tokens to `WebClient`. Tests for this filter must use **`ReactiveOAuth2AuthorizedClientManager`** and the proper Reactor/Security context, avoiding treating the Servlet `OAuth2AuthorizedClientManager` bean as interchangeable.

## 10. Practical Test Matrix

Suppose the service calls `partner-api` with an `invoices.read` token and expects output for `/invoices/inv-42`:

| Scenario | Where to Mock? | Key Assertions |
| --- | --- | --- |
| Authorized client has right registration and valid token | Manager returns mock client; mock partner HTTP returns 200 | Right principal/registration; Bearer header, URL, method, and response |
| Manager returns `null` | Manager | No HTTP sent; expected error |
| Manager throws authorization exception | Manager | No HTTP sent; no token/secret exposed |
| Token from wrong registration returned | Manager/service check | Detects wrong registration or blocks mismatched token |
| Partner returns `401` | HTTP mock server | Outbound 401 handled per contract |
| Partner returns `403` | HTTP mock server | Not treated as success, no automatic privilege escalation |
| Partner returns `5xx` or timeout | HTTP mock server | Timeout/retry if configured, no out-of-policy repeat sends |
| Expired token or refresh needed | Real manager/provider with mock token endpoint | Client re-issued/refreshed per policy |
| Users A and B have separate authorized clients | Repository/service + manager | Tokens never mixed across principals |
| Client registrations A and B coexist | Manager/HTTP client | Token sent only to matching host and client registration |
| Servlet uses `oauth2Client()` in MockMvc | Inbound MVC request fixture | Controller reads expected authorized client from request |
| WebFlux uses Reactive manager | Reactive manager + WebClient mock | Non-blocking, right header sent, Mono errors properly |

When testing expired tokens, use a fixed `Instant`/`Clock` or a controlled test provider; never set a multi-second lifetime and call `Thread.sleep(...)`. Keep refresh tests separate from HTTP mapping tests so you can tell whether a failure comes from the manager or the HTTP client.

## 11. Common Mistakes

**Confusing OAuth2 Client with Resource Server.** `jwt()` or `opaqueToken()` injects a mock principal into an inbound request; they do not generate access tokens for outbound APIs. Use an OAuth2 Client manager or OAuth2 authorized-client request fixture suited to the goal.

**Mocking the HTTP-calling method itself.** If a test mocks `PartnerInvoiceClient.fetchInvoice(...)` to return an `Invoice`, the token, header, and URL are never tested. Mock HTTP at the outermost boundary while running the real code under test.

**Asserting only the returned JSON payload.** A mock HTTP server can return a valid body even if the request omitted `Authorization`, unless the test sets a header expectation. Always assert `Authorization`, HTTP method, and URI.

**Using the wrong client registration.** Tokens for `partner-api` and `analytics-api` may both be Bearer tokens yet differ in audience or scope. Do not check merely "Bearer is present"; verify the registration ID and that the token belongs to the intended authorized client.

**Using the wrong principal.** With authorization code, clients are stored per logged-in user; using the wrong principal can return another user's token or fail to find a client. With client credentials, choose a stable principal representing the task/service per application policy.

**Equating an expired token with a 401 API error.** The manager may refresh automatically during `authorize`; if the partner still returns `401`, causes may include a revoked token, wrong scope/audience, wrong host, or partner configuration. Do not assume retrying will fix it.

**Auto-attaching tokens to every WebClient request.** An HTTP client shared across multiple hosts can leak tokens. Choose the authorized client explicitly per partner and verify requests to other hosts do not receive that token.

**Using OAuth2 test fixtures to claim real authorization flows work.** `oauth2Login()` and `oauth2Client()` set up test request state; they do not verify redirects, token endpoints, refresh, or consent. Those flows need dedicated tests with an appropriate provider/mock endpoint.

**Putting client secrets/access tokens in logs or exceptions.** Partner tokens are credentials; tests only compare known dummy values in a mock environment, while production must keep tokens out of logs, responses, tracing, and URLs.

**Skipping the missing-client branch.** `authorize(...)` may fail to return a client; never proceed to make HTTP calls with an empty header or fallback default token.

## 12. Checklist Before Completion

- Clearly identified that the application is making **outbound** calls as an OAuth2 Client, with inbound endpoints having separate security checks.
- Know the application's `clientRegistrationId`, grant type, principal, and where authorized clients are stored/loaded.
- Service tests verify the authorize request contains the expected registration ID and principal.
- Outbound tests verify the **Authorization Bearer header**, URL, method, and response actually produced by the HTTP client layer.
- Include cases for missing authorized client, manager failure, partner 401/403, and system errors per contract.
- Tokens, secrets, and issuer URLs used in tests are synthetic data; no real OAuth2 server is called.
- Refresh/expiry tests, if required, are executed at the manager/provider layer with a controlled clock and mock token endpoint.
- If using `oauth2Login()`/`oauth2Client()` in MockMvc, treat them as request fixtures and still test outbound HTTP.
- If using a Servlet `WebClient` filter, verify the right registration is selected and tokens do not leak to other hosts.
- If using Reactive, test with `ReactiveOAuth2AuthorizedClientManager`, `WebClient`, and non-blocking publishers.

**Expected outcome:** when a suitable authorized client exists, the external service client layer sends the exact issued access token to the right partner; when authorization fails or the partner rejects the token, the system responds per contract without leaking credentials. Combining a mocked manager with a mock HTTP server keeps tests fast and deterministic while still verifying the critical security behavior of outgoing requests.
