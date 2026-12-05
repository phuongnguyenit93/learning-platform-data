# Do Not Treat a Mock Client as Proof the Token Endpoint Was Called Properly

## 1. Scenario and Learning Objectives

Suppose a Spring Boot service needs to call another system's reporting API. The service is configured as an **OAuth2 Client** with registration `reports-client` and uses the `client_credentials` grant to fetch an access token from an authorization server before calling the downstream API.

When writing tests, we can mock `OAuth2AuthorizedClient` with Spring Security Test and see the controller return `200 OK`. That test is **useful for verifying how the application uses an already-authorized client**, yet it does not prove the application sent a valid request to the **token endpoint**, does not prove the authorization server received the right `grant_type` or client authentication, and does not prove a real access token was issued.

Within the `SPRING_SECURITY_TESTING` module, this lesson focuses on verifying real authentication, authorization, and HTTP protection using `spring-security-test` on both Servlet and Reactive stacks. Specific objectives:

1. Distinguish `ClientRegistration`, `OAuth2AuthorizedClient`, the token endpoint, and `OAuth2AuthorizedClientManager`.
2. Understand both the value and limits of `oauth2Client()`, `oauth2Login()`, and `mockOAuth2Client()`.
3. Stand up a test token endpoint and **record real HTTP requests** to verify method, URL, client authentication, `Content-Type`, `grant_type`, and `scope`.
4. Write success and failure cases for acquiring an access token, distinguishing them from cases using only a fake client.
5. Know when extra testing is needed for `authorization_code`, PKCE, refresh tokens, OIDC, and WebClient.

The central point is that **evidence must match the behavior under test**. A mock Java object pre-seeded in a test does not by itself tell you what requests hit the network.

## 2. Objects in OAuth2 Client

| Component | Responsibility | Testing Question |
| --- | --- | --- |
| `ClientRegistration` | Client configuration: `registrationId`, `clientId`, `clientSecret`, grant type, scopes, and token URI | Did the application select the right configuration? |
| `OAuth2AuthorizedClient` | Represents a client authorized for a principal; holds `OAuth2AccessToken` and optional `OAuth2RefreshToken` | Did the application read/use an existing access token properly? |
| `OAuth2AuthorizedClientManager` | Coordinates acquiring, reusing, or re-issuing an authorized client through matching providers | When a token is needed, did the application actually trigger the token-acquisition process? |
| `OAuth2AccessTokenResponseClient` | Executes a specific token grant, sends the request, and decodes the token endpoint response | Do the HTTP request/response to the token endpoint match the contract? |
| Authorization server / token endpoint | Receives `POST` token requests, authenticates the client, processes the grant, and issues or rejects tokens | Does the real request carry the right `grant_type`, credentials, scope, code/verifier? |
| Resource server | Verifies the bearer access token and allows/denies the API | Is the access token sent to the API properly with sufficient permissions? |

~~~mermaid
flowchart TD
    A["Application needs to call API"] --> B["OAuth2AuthorizedClientManager"]
    B --> C{"Valid authorized client exists?"}
    C -- "Yes, reuse" --> D["OAuth2AuthorizedClient"]
    C -- "No / needs re-issuance" --> E["Token response client"]
    E --> F["POST token endpoint over HTTP"]
    F --> G{"Server issues token?"}
    G -- "No" --> H["OAuth2 Error"]
    G -- "Yes" --> D
    D --> I["Send Bearer access token to downstream API"]
    J["spring-security-test oauth2Client()"] -. "Pre-creates mock authorized client" .-> D
~~~

What makes `oauth2Client()` special is that it injects a mock authorized client into the test request context; the request path to the token endpoint **is not proved by this helper alone**. Of course, application code might call the token endpoint for another reason within the same request; when it does, you need independent evidence such as a recorded HTTP request or testing the actual client implementation.

### 2.1. Do not confuse user authentication with an authorized client

- `OAuth2AuthenticationToken` is the authentication of a user logged in via OAuth2/OIDC, holding principal, authorities, and registration ID.
- `OAuth2AuthorizedClient` holds client authorization data, including the access token; a single principal may own multiple authorized clients.
- `JwtAuthenticationToken` usually appears when a **resource server** receives a Bearer JWT; it does not represent an OAuth2 Client calling a token endpoint to obtain a token.
- `OAuth2AuthorizedClientManager.authorize(...)` may return an existing authorized client **without calling the token endpoint** if the token is still valid under issuance and storage policies.

Therefore, having an `OAuth2AuthorizedClient` or a request returning `200` is not enough to claim the token grant protocol ran during that test.

## 3. What Must the Token Endpoint Receive?

With OAuth2 `client_credentials` and `client_secret_basic` client authentication, a typical request looks like:

~~~http
POST /oauth2/token HTTP/1.1
Host: authorization-server.example.test
Authorization: Basic <base64-encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports.read
~~~

On success, the authorization server may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "access_token": "example-token-from-authorization-server",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "reports.read"
}
~~~

Depending on the grant and server policy, `scope` in the request may be omitted or normalized; the response may also return fewer or more scopes than requested. Do not assume a refresh token is always present in the `client_credentials` grant.

When client authentication fails, the token endpoint may return an OAuth2 error:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "error": "invalid_client"
}
~~~

For a test to prove the HTTP token request is correct, observe **the actual request to the token URI**. Assertions should cover target destination, HTTP method, configured client authentication format, request body with the right `grant_type`, and the client parsing the response or handling errors properly. If a downstream API call is also expected, additionally observe the Bearer header sent to that API.

**Note on credentials:** When using `client_secret_basic`, `client_id` and `client_secret` are encoded according to OAuth2 client authentication rules and placed in the HTTP Basic header. Never put real secrets into test fixtures, logs, snapshots, or assertion failure messages. The strings illustrated below are synthetic data.

## 4. What Does a Test Using `oauth2Client()` Actually Prove?

Spring Security Test provides the `oauth2Client("registration-id")` request post-processor for Servlet/MockMvc. It constructs a test `OAuth2AuthorizedClient` so application code can access it through OAuth2 Client mechanisms. You can pre-configure the access token:

~~~java
import java.time.Instant;
import java.util.Set;

import org.springframework.security.oauth2.core.OAuth2AccessToken;

OAuth2AccessToken sampleToken = new OAuth2AccessToken(
        OAuth2AccessToken.TokenType.BEARER,
        "fake-access-token-for-tests",
        Instant.now().minusSeconds(10),
        Instant.now().plusSeconds(600),
        Set.of("reports.read"));
~~~

A test-only endpoint can read the pre-existing authorized client:

~~~java
import java.util.Map;

import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.annotation.RegisteredOAuth2AuthorizedClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class TestClientInfoController {

    @GetMapping("/test-only/client-info")
    Map<String, String> clientInfo(
            @RegisteredOAuth2AuthorizedClient("reports-client")
            OAuth2AuthorizedClient authorizedClient) {

        return Map.of(
                "registrationId",
                authorizedClient.getClientRegistration().getRegistrationId(),
                "tokenType",
                authorizedClient.getAccessToken().getTokenType().getValue());
    }
}
~~~

MockMvc test example with the security filter chain and OAuth2 Client argument resolver configured in the test context:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Client;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@Test
void mockAuthorizedClientCanBeReadByController() throws Exception {
    mockMvc.perform(get("/test-only/client-info")
                .with(oauth2Client("reports-client")
                        .accessToken(sampleToken)))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.registrationId")
                   .value("reports-client"))
           .andExpect(jsonPath("$.tokenType").value("Bearer"));
}
~~~

The test above can verify:

- Spring MVC resolves an authorized client matching registration `reports-client`.
- The controller reads the expected registration ID and token type.
- HTTP protection rules are enforced if the test setup actually enables Spring Security filters.

It **does not verify** `grant_type=client_credentials`, HTTP Basic with the right client secret, the right token URI, that an authorization server issued a token, or that error responses are handled. That is because `sampleToken` was **pre-created** by the test rather than retrieved from a token endpoint.

`oauth2Login()`/`oidcLogin()` likewise create a mock post-login authentication and do not execute the OAuth2 authorization-code flow. Do not treat `oauth2Login()` creating an `OAuth2AuthenticationToken` as proof that the callback successfully exchanged an authorization code for a token.

### 4.1. Situation where a test stays green even with a misconfigured token endpoint

Suppose `ClientRegistration.tokenUri` mistakenly points to `https://invalid.example.test/oauth/token`. A test that simply injects a mock `OAuth2AuthorizedClient` and access token into the controller can still return `200 OK`, because the request handler never contacts the token endpoint to acquire a token. Breaking the token URI in configuration **will not necessarily fail that test**.

This is a clear sign that the test is checking **using an existing token**, not **acquiring a token**. To catch a wrong token URI, you need a test that runs the real grant and observes the HTTP request hitting a test token server.

## 5. Setting Up an Observable Test Token Endpoint

We use OkHttp's `MockWebServer` as a local HTTP server in tests. This server does not issue real production tokens, yet it can **receive and record real requests from the OAuth2 Client**. Then the test inspects method, path, headers, body, and response-handling behavior.

Illustrative dependencies for Spring Boot Servlet and `spring-security-test`:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver:4.12.0'
}
~~~

If using a different library version, pick versions compatible with your Java and existing dependencies. The `RestClient...TokenResponseClient` examples below target Spring Security APIs supporting Spring `RestClient` (Spring Security 6.4+); on older versions, use the token response client appropriate for that version.

Define `ClientRegistration` for the `client_credentials` grant, pointing to the exact token URI provided by the local server:

~~~java
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;

static ClientRegistration reportsRegistration(String tokenUri) {
    return ClientRegistration.withRegistrationId("reports-client")
            .clientId("local-demo-client")
            .clientSecret("local-demo-secret")
            .clientAuthenticationMethod(
                    ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
            .authorizationGrantType(
                    AuthorizationGrantType.CLIENT_CREDENTIALS)
            .tokenUri(tokenUri)
            .scope("reports.read")
            .build();
}
~~~

`registrationId` is the client's local name inside the application. It differs from `clientId`, which is the client identity registered at the authorization server. `tokenUri` determines the HTTP endpoint the token response client must actually call.

## 6. Integration Test: Token Endpoint Receives the Expected Request

The following test directly verifies the component executing the `client_credentials` grant. It does not use `oauth2Client()` or pre-build an `OAuth2AuthorizedClient`.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.client.endpoint
        .OAuth2ClientCredentialsGrantRequest;
import org.springframework.security.oauth2.client.endpoint
        .RestClientClientCredentialsTokenResponseClient;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.endpoint.OAuth2AccessTokenResponse;

import static org.junit.jupiter.api.Assertions.*;

class ClientCredentialsTokenEndpointTests {

    // Place reportsRegistration(String tokenUri) from section 5 here.

    @Test
    void clientCredentialsGrantSendsExpectedHttpRequest() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                        {
                          "access_token": "issued-by-local-server",
                          "token_type": "Bearer",
                          "expires_in": 3600,
                          "scope": "reports.read"
                        }
                        """));
            server.start();

            ClientRegistration registration = reportsRegistration(
                    server.url("/oauth2/token").toString());

            var grant = new OAuth2ClientCredentialsGrantRequest(registration);
            var tokenClient =
                    new RestClientClientCredentialsTokenResponseClient();

            OAuth2AccessTokenResponse response =
                    tokenClient.getTokenResponse(grant);

            assertEquals("issued-by-local-server",
                    response.getAccessToken().getTokenValue());
            assertEquals("Bearer",
                    response.getAccessToken().getTokenType().getValue());

            RecordedRequest request =
                    server.takeRequest(3, TimeUnit.SECONDS);
            assertNotNull(request, "Token endpoint did not receive a request");
            assertEquals("POST", request.getMethod());
            assertEquals("/oauth2/token", request.getPath());

            String contentType = request.getHeader("Content-Type");
            assertNotNull(contentType);
            assertTrue(contentType.startsWith(
                    "application/x-www-form-urlencoded"));

            String expectedBasic = "Basic " + Base64.getEncoder()
                    .encodeToString(
                        "local-demo-client:local-demo-secret"
                            .getBytes(StandardCharsets.UTF_8));
            assertEquals(expectedBasic,
                    request.getHeader("Authorization"));

            String body = request.getBody().readUtf8();
            assertTrue(body.contains("grant_type=client_credentials"),
                    "Missing or wrong grant_type");
            assertTrue(body.contains("scope=reports.read"),
                    "Missing configured scope");
            assertEquals(1, server.getRequestCount());
        }
    }
}
~~~

Assertions directly verify:

1. **A real HTTP request reached the token endpoint**: `RecordedRequest` is non-null within the bounded wait time.
2. **Correct method and path**: `POST /oauth2/token`.
3. **Correct parameter encoding**: `Content-Type: application/x-www-form-urlencoded` and body contains `grant_type=client_credentials`.
4. **Correct client authentication**: HTTP Basic header contains the test fixture's client ID and secret.
5. **Token response parsed**: the client decodes JSON and extracts the access token per contract.
6. **No unexpected duplicate calls** in this case: request count equals `1`.

For client IDs or secrets containing special characters, the OAuth2 HTTP Basic value must follow the client-credentials encoding rules. Examples use simple ASCII strings so the test can check the Base64 of `client-id:client-secret` directly; to verify advanced encoding, add dedicated tests with special characters.

`server.takeRequest(3, TimeUnit.SECONDS)` has a timeout so the test does not hang indefinitely if no HTTP request occurs. The `3 seconds` limit is an observation bound in the test, not evidence of a production authorization server SLA.

### 6.1. What this test proves and does not prove

This is an **integration test at the HTTP boundary between the client and a simulated token endpoint**. It proves the application's OAuth2 token response client can construct and send the right request to the configured endpoint and parse a standard response.

It **does not prove** that the production Identity Provider accepts real client IDs/secrets, that the public internet endpoint is always reachable, that TLS/certificates are valid in deployment, or that tokens are signed properly by the production server. Those concerns require additional contract tests or integration tests against an organization-controlled Identity Provider environment.

## 7. Failure Case: Token Endpoint Rejects the Client

Success tests must be paired with failure cases. If the token endpoint returns an OAuth2 error, the application must detect it rather than fabricating an access token from a rejected request.

~~~java
import org.springframework.security.oauth2.core.OAuth2AuthorizationException;

@Test
void invalidClientResponseFailsTokenAcquisition() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
                .setResponseCode(401)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                    {
                      "error": "invalid_client",
                      "error_description": "Client authentication failed"
                    }
                    """));
        server.start();

        ClientRegistration registration =
                reportsRegistration(server.url("/oauth2/token").toString());
        var tokenClient =
                new RestClientClientCredentialsTokenResponseClient();

        assertThrows(OAuth2AuthorizationException.class,
                () -> tokenClient.getTokenResponse(
                        new OAuth2ClientCredentialsGrantRequest(
                                registration)));

        RecordedRequest request =
                server.takeRequest(3, TimeUnit.SECONDS);
        assertNotNull(request);
        assertEquals("POST", request.getMethod());
        assertEquals("/oauth2/token", request.getPath());
    }
}
~~~

An authorization server may return `400` or `401` depending on the error type and client authentication mechanism. Check **OAuth2 error codes** such as `invalid_client`, `invalid_grant`, or `invalid_scope` when they are part of the expected contract, instead of assuming every failed token request returns `401`.

Additional cases to consider:

| Scenario | Simulated Response | Test Expectation |
| --- | --- | --- |
| Wrong client secret | OAuth2 error `invalid_client` | No access token produced; application reports appropriate error |
| Disallowed scope | OAuth2 error `invalid_scope` | Token must not be treated as having granted permissions |
| Token endpoint returns malformed JSON | Unparseable response | Must not be treated as a valid token |
| Server returns `5xx` | Infrastructure error | Application handles/monitors error per policy |
| Timeout | Server does not reply on time | Client times out per configuration; test does not hang |
| Response has unusual token type | Unexpected `token_type` | Not blindly used as a Bearer token |
| Success response with narrowed scopes | Token has different scopes than requested | Application checks required permissions before use |

Never log raw client secrets or access tokens in exception assertions, failure screenshots, or test reports.

## 8. When `OAuth2AuthorizedClientManager` Needs Verification

The token response client test in section 6 focuses on the **HTTP protocol of a single grant**. To prove the application actually triggers the grant when no authorized client exists yet, test `OAuth2AuthorizedClientManager` itself or the application component using it.

Example for a background task using the `client_credentials` grant:

~~~java
import org.springframework.security.oauth2.client
        .OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client
        .OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client
        .InMemoryOAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client
        .AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client
        .OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client
        .OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client
        .OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.registration
        .ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration
        .InMemoryClientRegistrationRepository;

// registration.tokenUri points to MockWebServer in the test.
ClientRegistrationRepository registrations =
        new InMemoryClientRegistrationRepository(registration);
OAuth2AuthorizedClientService store =
        new InMemoryOAuth2AuthorizedClientService(registrations);

var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
        registrations, store);

OAuth2AuthorizedClientProvider provider =
        OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();
manager.setAuthorizedClientProvider(provider);

OAuth2AuthorizeRequest authorizeRequest =
        OAuth2AuthorizeRequest.withClientRegistrationId("reports-client")
                .principal("scheduled-report-job")
                .build();

OAuth2AuthorizedClient authorizedClient =
        manager.authorize(authorizeRequest);

assertNotNull(authorizedClient);
assertEquals("reports-client",
        authorizedClient.getClientRegistration().getRegistrationId());
~~~

If the fixture starts with an **empty store**, enqueue a token response on `MockWebServer` before calling `manager.authorize(...)`, then inspect `RecordedRequest` as in section 6. Only then does the test have proof the manager requested a token.

Conversely, if the store already holds an unexpired authorized client, the manager may **reuse the token without calling the token endpoint**. That is valid behavior and warrants its own test. Do not assert "every API request must call the token endpoint once"; that contradicts standard caching/refresh design.

With client credentials, there is usually no refresh token; when the access token expires, the authorized client manager may need to request a new access token. When testing this, control expiration timestamps and the provider's clock skew margin to avoid flaky tests.

### 8.1. Proving the token was sent to the downstream API

A token endpoint test proves **a token was acquired**. It does not by itself prove the reporting API client code added the right Bearer header.

To test the complete path, add a local HTTP server (or another endpoint on the same `MockWebServer`) representing the resource server:

1. Enqueue the access-token response for `/oauth2/token`.
2. Enqueue the API response for `/api/reports`.
3. Have **the actual application component in use** call the API via `OAuth2AuthorizedClientManager` or an OAuth2 filter/interceptor.
4. Read the first request and verify `POST /oauth2/token`, body `grant_type=client_credentials`, and client authentication header.
5. Read the next request and verify `GET /api/reports` carries `Authorization: Bearer issued-by-local-server`.

If a test merely fetches an access token and **manually attaches** a Bearer header with code separate from the application's HTTP client, it only tests the test's own header-writing snippet; it does not ensure the application's OAuth2 interceptor or filter behaves properly. Use the application's actual request-sending component to prove end-to-end behavior.

In Servlet apps, common components include `OAuth2AuthorizedClientManager` paired with `ServletOAuth2AuthorizedClientExchangeFilterFunction` for `WebClient` or an OAuth2 interceptor for `RestClient` (depending on Spring Security version). Pick the path matching production code rather than testing with a different client and extrapolating conclusions.

## 9. OAuth2 Authorization Code: Other Evidence to Verify

The `authorization_code` grant differs from `client_credentials`. Before the token request, there is usually an authorization redirect, persisted state, and a callback receiving an authorization code. For public clients or configurations requiring PKCE, the token request must also include the matching `code_verifier`.

An example token request for the authorization-code flow can contain:

~~~http
POST /oauth2/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials-if-applicable>

grant_type=authorization_code&code=<authorization-code>&redirect_uri=<callback-uri>&code_verifier=<pkce-verifier-if-applicable>
~~~

Evidence to verify for this flow:

| Step | Evidence Needed |
| --- | --- |
| Start login | Redirects to the right authorization endpoint with expected `client_id`, scopes, `redirect_uri`, and `state` |
| Callback | `state` value matches the stored authorization request and `code` is received safely |
| Token exchange | **Real HTTP POST** to the token URI; `grant_type=authorization_code`, `code`, `redirect_uri`, and client authentication are right |
| PKCE | `code_verifier` matches the authorization step's code challenge |
| Response | Token response is parsed and stored as an appropriate authorized client |
| OIDC | ID token signature, issuer, audience, expiration, and nonce are verified per configuration |
| API access | Access token is sent to the right resource server when needed |

Spring Security Test's `oauth2Login()` or `oidcLogin()` creates a **mock logged-in user** for testing controllers and authorization. They do not prove redirects, callbacks, code exchange, PKCE, ID token verification, or token endpoint calls happened. To prove the flow, run integration tests exercising the real filters/authorization clients against a test IdP capable of recording requests or a controlled authentication environment.

**Note:** authorization codes and PKCE verifiers are short-lived sensitive credentials. Never log them verbatim in real-environment reports or logs just to aid assertions.

## 10. Reactive `WebTestClient` Shares Similar Limits

For WebFlux, Spring Security Test provides mutators such as `mockOAuth2Client("reports-client")` to set up a mock OAuth2 Client context for `WebTestClient` tests. Example:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Client;

webTestClient
        .mutateWith(mockOAuth2Client("reports-client"))
        .get()
        .uri("/test-only/client-info")
        .exchange()
        .expectStatus().isOk();
~~~

This snippet is only valid when the WebFlux test context has the matching route and OAuth2 Client/security support. If the endpoint requires user authentication, supply test authentication appropriate for that context as well. Just like Servlet `oauth2Client()`, this mutator is not proof that `ReactiveOAuth2AuthorizedClientManager` sent a POST to the token endpoint.

In Reactive stacks, token-exchange components typically use `ReactiveOAuth2AuthorizedClientManager` and a `WebClient`-based token response client. To verify the protocol:

- Configure the test `ClientRegistration` or client service to point to a local HTTP token endpoint.
- Use the same manager/provider and HTTP client the application actually uses.
- Trigger the action that invokes the grant when no valid authorized client exists yet.
- Read the HTTP request from the test server; inspect method, path, body, authentication, response, and error cases.
- Also verify the Bearer header on downstream requests if calling APIs is in scope.

| Aspect | Servlet | Reactive |
| --- | --- | --- |
| Mock test helper | `oauth2Client()` | `mockOAuth2Client()` |
| Typical manager | `OAuth2AuthorizedClientManager` | `ReactiveOAuth2AuthorizedClientManager` |
| HTTP security test | `MockMvc` | `WebTestClient` |
| How to prove token endpoint was called | Record real request from token response client/manager | Record real request from reactive token response client/manager |
| What fake client does not prove | Token POST, client credentials, grant, response | Same |

## 11. Common Mistakes

| Testing Mistake | Why the Conclusion Is Invalid | How to Fix |
| --- | --- | --- |
| `with(oauth2Client(...))` then concluding the token endpoint received a request | Helper pre-creates an authorized client | Run a real grant and inspect `RecordedRequest` |
| `with(oauth2Login())` then concluding an authorization code was exchanged for a token | Login post-processor skips external HTTP protocol | Test the real OAuth2 callback and token exchange |
| Only asserting the access token is non-empty | Token may have been hardcoded by the test | Use a response from a test HTTP token endpoint |
| Mocking `OAuth2AccessTokenResponseClient` to return a token | No HTTP POST to verify | Use the real implementation with a mock HTTP server |
| Token response succeeds yet request is never inspected | Client might use the wrong grant or wrong path | Assert method, URI, headers, and body |
| Checking only `200` from the token server | Client auth/scopes may not have been checked | Assert client authentication and grant params |
| Manually attaching Bearer header in test and concluding interceptor works | Test bypassed the real interceptor | Use the production HTTP client/service in integration tests |
| Always expecting a token POST on every request | Authorized clients may be cached | Separate missing-token, valid-token, and expired-token cases |
| Ignoring `invalid_client`, `invalid_scope` errors | Test covers only the happy path | Simulate OAuth2 errors and timeouts |
| Using a local HTTP token endpoint to claim production IdP trusts credentials | Test does not talk to the real IdP environment | Add controlled contract/integration tests |
| Logging client secrets or access tokens for comparison | Risks leaking secrets in reports | Use synthetic fixtures only and avoid logging sensitive values |

## 12. Suggested Test Matrix

| Test | Setup | Key Assertion |
| --- | --- | --- |
| Read mock authorized client | `oauth2Client("reports-client")` | Controller reads expected registration/token type |
| Acquire new token | Empty store, real manager, mock HTTP token server | Sends `POST`, `grant_type=client_credentials`, right client auth and token response |
| Wrong credentials | Token server returns `invalid_client` | Grant fails, no fake token used |
| Wrong scope | Token server returns `invalid_scope` or narrowed scopes | Application enforces permission constraints properly |
| Reuse token | Store already holds an unexpired token | Reuses existing authorized client per policy without needing to call token endpoint |
| Expired token | Store holds an expired token, matching manager/provider | Re-acquires token / handles expiry per policy |
| Downstream API | Both token endpoint and API server record requests | Bearer header carries the token issued by the test token server |
| Authorization-code callback | Authorization request + callback and test IdP | `state`, `code`, `redirect_uri`, client auth, and PKCE handled properly |
| OIDC | Test OIDC Provider with ID token | Signature, `iss`, `aud`, `nonce`, and token expiration validated |

### Applied exercises

**Exercise 1.** Write a test using `oauth2Client("reports-client")` and dummy token `abc`; explain why `200 OK` does not prove `/oauth2/token` received a POST.

**Exercise 2.** Using `MockWebServer`, change `tokenUri` from `/oauth2/token` to `/wrong-token`. Observe how the test in section 6 fails on the path assertion. This directly demonstrates what a fake-client test fails to catch.

**Exercise 3.** Keep the `client_credentials` grant, but switch the client authentication method from `client_secret_basic` to `client_secret_post`. Adjust assertions to check credentials in the form body per contract rather than demanding `Authorization: Basic`.

**Exercise 4.** Use a manager and store to build two cases: first-time token acquisition and subsequent reuse of an unexpired token. Assert token endpoint request counts per caching behavior, without mistaking downstream HTTP API request counts for token-acquisition counts.

**Exercise 5.** Suppose a learner uses `mockOAuth2Client()` in Reactive `WebTestClient` and sees `200` from the controller. Identify which components must be added to prove `ReactiveOAuth2AuthorizedClientManager` actually received an access token response over HTTP.

## 13. References

- [Spring Security — Testing OAuth 2.0 Client with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `oauth2Client()` and OAuth2/OIDC helpers.
- [Spring Security — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): client registration, authorized client, and manager.
- [Spring Security — OAuth2AuthorizedClientManager API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/OAuth2AuthorizedClientManager.html): contract for authorizing clients.
- [Spring Security — RestClientClientCredentialsTokenResponseClient API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/endpoint/RestClientClientCredentialsTokenResponseClient.html): token response client for `client_credentials`.
- [Spring Security — Reactive OAuth2 Client](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/index.html): OAuth2 Client mechanisms on WebFlux.
- [RFC 6749 — OAuth 2.0 Authorization Framework, Section 4.4](https://www.rfc-editor.org/rfc/rfc6749#section-4.4): client credentials grant and token request.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE mechanism in the authorization-code flow.
