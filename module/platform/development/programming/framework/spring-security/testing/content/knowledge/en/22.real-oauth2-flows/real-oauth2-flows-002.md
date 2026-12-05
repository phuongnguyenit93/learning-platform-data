# Using Protocol Endpoints in a Test-Controlled Infrastructure

## Learning Objectives

An OAuth2/OIDC test can use `oauth2Login()` or `jwt()` to build a principal and test post-login logic. However, when you need to verify redirects, token exchange, JWKS, UserInfo, or introspection, the test must send HTTP requests to the actual protocol endpoints the application is configured to use.

A test-controlled testing infrastructure accomplishes this without depending on an external identity provider for every run. The test suite starts local endpoints, controls responses, inspects the requests sent by the application, and cleans up state after each scenario.

After this lesson, you will be able to:

- Design a protocol fixture with discovery, authorization, token, JWKS, UserInfo, introspection, and revocation endpoints when required by the flow.
- Use an HTTP stub server to verify that the client sends valid OAuth2/OIDC requests and handles responses properly.
- Use local JWKS or introspection endpoints to verify that the resource server validates access tokens over real HTTP.
- Distinguish mocked endpoints controlled by the test from a real authorization server running in a test container or test realm.
- Test success branches, rejections, timeouts, malformed responses, and key rotation.
- Isolate ports, keys, clients, users, sessions, and data between tests to prevent order-dependent results.

This lesson belongs to the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. Why Are Protocol Endpoints Needed in Tests?

Suppose a Spring Security application logs in using OIDC. When a user visits a protected page, the application redirects to the authorization endpoint, receives a callback with an authorization code, sends the code to the token endpoint, validates the ID token, and creates a session.

If a test only uses `oidcLogin()`, the principal is already pre-built. The test can verify that the profile page displays the right name, but it does not verify:

- Whether the authorization request has the right `client_id`, `redirect_uri`, `scope`, and `state`.
- Whether the PKCE challenge is sent and the verifier is used during code exchange.
- Whether the client calls the right token endpoint and authenticates the client properly.
- Whether the ID token is validated against issuer, audience, signature, and nonce.
- Whether the resource server fetches public keys from the JWKS endpoint or calls the introspection endpoint.

A protocol endpoint in the test infrastructure creates a real HTTP boundary: the application sends requests via its HTTP client, while the test server receives the requests and returns responses according to defined scenarios. This lets us verify serialization, headers, form parameters, redirects, and error handling across the protocol boundary.

### 1.1. Three Controllable Infrastructure Tiers

| Infrastructure | What Runs for Real? | What Does the Test Control? | When to Use |
| --- | --- | --- | --- |
| HTTP stub server | The application's HTTP client and protocol handling. | Discovery, token, JWKS, UserInfo, introspection responses. | Need deterministic tests for requests/responses and error branches. |
| Local test authorization server | The authorization server and its real protocol endpoints. | Container/process, client registration, users, keys, clock, and seed data. | Need to test AS policies and token issuance as well. |
| IdP sandbox/test realm | Real provider in a test environment. | Test clients, test accounts, and some data. | Need to confirm current configuration is compatible with an external provider. |

An HTTP stub is not a complete authorization server. It simulates the endpoint contract that the client or resource server calls. If you need to verify that the AS enforces policies such as redirect URI, PKCE, consent, code reuse, or refresh-token rotation, run a real test AS or test realm.

### 1.2. Test Infrastructure Diagram

~~~mermaid
flowchart LR
    T["JUnit test suite"] -->|start / configure| P["Protocol fixture"]
    C["Spring OAuth2 Client"] -->|HTTP authorize / token / userinfo| P
    R["Spring Resource Server"] -->|HTTP JWKS / introspection| P
    P -->|controlled responses| C
    P -->|controlled responses| R
    T -->|verify requests and state| P
    T -->|assert result| A["Application response / database"]
~~~

The fixture needs to listen on a dynamic port, provide its URL to the application context, and maintain a request journal so tests can verify which endpoints the application called and with what data.

## 2. Selecting Endpoints to Stand Up by Flow

Not every test needs to stand up every endpoint. Create only the parts of the protocol used by the component under test.

| Endpoint | Role | Common Tests |
| --- | --- | --- |
| `/.well-known/openid-configuration` | Publishes OIDC metadata: issuer, authorization endpoint, token endpoint, JWKS URI, and other endpoints. | Discovery and provider configuration. |
| `/oauth2/authorize` | Receives authorization requests and redirects users/consent. | Client redirect, state, scope, PKCE challenge. |
| `/oauth2/token` | Exchanges an authorization code or refresh token for tokens. | Grant type, client authentication, code verifier, token response. |
| `/oauth2/jwks` | Publishes public keys to verify JWTs. | JWT signature, `kid`, key rotation. |
| `/userinfo` | Returns user claims for a valid access token. | Client sends the right access token and processes claims. |
| `/oauth2/introspect` | Returns the state of an opaque token. | `active=true/false`, scope, and client authentication. |
| `/oauth2/revoke` | Revokes tokens depending on AS capabilities. | Client sends the right token and handles revocation results. |
| `/connect/logout` or provider logout endpoint | Ends the login session at the provider. | Coordinated logout, post-logout redirect. |

The path names in the table are common examples, not mandatory constants. Obtain URLs from metadata or client registration configuration. For plain OAuth2 without OIDC, an OIDC discovery endpoint may not exist; the client can be configured with authorization/token URIs directly.

## 3. Starting an HTTP Protocol Fixture on a Dynamic Port

WireMock, MockWebServer, or an equivalent HTTP stub server can serve as the fixture. The following example uses WireMock to illustrate starting the server, retrieving the base URL, and resetting state between tests.

~~~java
import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

class ProtocolFixture implements AutoCloseable {

    private final WireMockServer server =
        new WireMockServer(wireMockConfig().dynamicPort());

    void start() {
        server.start();
    }

    String baseUrl() {
        return server.baseUrl();
    }

    WireMockServer server() {
        return server;
    }

    void reset() {
        server.resetAll();
    }

    @Override
    public void close() {
        if (server.isRunning()) {
            server.stop();
        }
    }
}
~~~

In a test suite, the fixture must be started before Spring creates beans that depend on its URL. With Spring Test, you can use a JUnit extension or static lifecycle to start the fixture before `@DynamicPropertySource` supplies the URL.

Example of providing a dynamic issuer:

~~~java
static final ProtocolFixture protocol = new ProtocolFixture();

static {
    protocol.start();
}

@DynamicPropertySource
static void oauthProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.security.oauth2.client.provider.test.issuer-uri",
        protocol::baseUrl
    );
}
~~~

This is an illustrative skeleton. In a real project, ensure the fixture has already stubbed discovery metadata before Spring initializes `ClientRegistration` or `JwtDecoder` for the first time. You can wrap start, stub, and stop in a JUnit extension to avoid relying on `static` initializer ordering.

Do not hardcode ports like `8080` or `9090`. Dynamic ports avoid collisions during parallel runs and when developers have other services running on their machines.

## 4. Stubbing Discovery Metadata and Authorization Endpoints

With OIDC discovery, the client fetches metadata from the issuer. The response must be consistent: the `issuer` field must match the configured issuer, and the endpoints must point back to the same fixture.

Example metadata stub:

~~~java
String issuer = protocol.baseUrl();

protocol.server().stubFor(get(urlEqualTo("/.well-known/openid-configuration"))
    .willReturn(okJson("""
        {
          "issuer": "%s",
          "authorization_endpoint": "%s/oauth2/authorize",
          "token_endpoint": "%s/oauth2/token",
          "jwks_uri": "%s/oauth2/jwks",
          "userinfo_endpoint": "%s/userinfo",
          "response_types_supported": ["code"],
          "subject_types_supported": ["public"],
          "id_token_signing_alg_values_supported": ["RS256"],
          "grant_types_supported": ["authorization_code", "refresh_token"],
          "token_endpoint_auth_methods_supported": ["client_secret_basic"]
        }
        """.formatted(issuer, issuer, issuer, issuer, issuer))));
~~~

Metadata fields should reflect the actual capabilities of the fixture and client. Do not advertise grant types, algorithms, or authentication methods that the test server does not support.

When the client initiates login, the test can call the application's authorization-initiation endpoint and read the redirect URL:

~~~java
MvcResult result = mvc.perform(get("/oauth2/authorization/test"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

URI authorizationUri =
    URI.create(result.getResponse().getRedirectedUrl());
~~~

Then parse the query parameters and verify `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, and PKCE parameters when configured.

Do not just check whether the URL string contains `state=`. Parse the URI to compare each parameter, verify that state is non-empty, and confirm it is not reused across two transactions. For OIDC, verify `nonce` when the client sends it.

The authorization endpoint stub may simply record the request and let the test simulate the user-approval step. This approach suits client testing. If you need to test AS login, consent, and policies, use a real test AS instead of a stub returning a fixed redirect.

## 5. Testing Callback and Token Endpoint over Real HTTP

The Authorization Code flow has an important boundary: the client receives the callback, checks the pending transaction, and sends the code to the token endpoint.

With Spring MVC, the authorization request is typically stored in the session. The test can retain the session from the login-initiation request and send the callback within that same session.

~~~java
MvcResult start = mvc.perform(get("/oauth2/authorization/test"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session =
    (MockHttpSession) start.getRequest().getSession(false);

// state is parsed from the redirect URL received in the step above.
String state = queryParameter(
    start.getResponse().getRedirectedUrl(), "state");

mvc.perform(get("/login/oauth2/code/test")
        .session(session)
        .param("code", "test-code-123")
        .param("state", state))
    .andExpect(status().is3xxRedirection());
~~~

This snippet is a callback testing skeleton; the `queryParameter(...)` helper should properly parse URL-encoded queries. With WebFlux, use `WebTestClient` and preserve cookies/sessions between the login-initiation request and the callback according to the application configuration.

The token endpoint stub must inspect the request, not just return a success JSON:

~~~java
protocol.server().stubFor(post(urlEqualTo("/oauth2/token"))
    .withRequestBody(containing("grant_type=authorization_code"))
    .withRequestBody(containing("code=test-code-123"))
    .willReturn(okJson("""
        {
          "access_token": "test-access-token",
          "token_type": "Bearer",
          "expires_in": 300,
          "scope": "orders.read"
        }
        """)));
~~~

The example above is for an OAuth2 client that does not require an ID token. If the registration requests the OIDC `openid` scope, the token response must include a valid ID token according to the client's validation configuration. You cannot use an arbitrary JWT string: sign the ID token with a test private key, publish the matching public key in JWKS, and generate appropriate claims such as issuer, subject, audience, expiry, and nonce.

After the callback completes, verify that the token endpoint actually received:

- `grant_type=authorization_code`.
- The authorization code from the callback.
- The redirect URI matching the transaction.
- PKCE `code_verifier` if the client sent a challenge.
- Client authentication matching the registered method.
- No refresh token or client secret sent to unrelated endpoints.

WireMock can verify method, path, headers, and body. Example of verifying that the token exchange occurred:

~~~java
protocol.server().verify(postRequestedFor(urlEqualTo("/oauth2/token"))
    .withRequestBody(containing("grant_type=authorization_code"))
    .withRequestBody(containing("code=test-code-123")));
~~~

A stubbed success response only tests that the client handles that response. It does not test whether the AS actually validates redirect URIs, code reuse, PKCE, or consent. Those policies belong in AS tests or contract tests against a real test AS.

## 6. Testing JWT and JWKS Through the Resource Server

For JWT access tokens, the resource server must fetch or use keys from a trusted source to verify signatures. An integration test can run a local JWKS endpoint, configure the RS's `jwk-set-uri` to point to the fixture, and send a bearer token signed with the corresponding private key.

Example test configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          jwk-set-uri: http://localhost:<dynamic-port>/oauth2/jwks
~~~

Do not use the literal placeholder above in runnable YAML; tests must substitute the URL with the dynamic base URL and port provided by the fixture.

The JWKS response takes the JSON Web Key Set format. Example of a test RSA public key:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "test-key-1",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

The modulus values must be generated from a real test public key. Do not invent an illustrative modulus and expect the decoder to verify tokens.

Scenarios to include:

| Scenario | JWKS/token | Expectation |
| --- | --- | --- |
| Valid signature | JWKS has the public key matching the private key that signed the token | RS authenticates the token. |
| Unknown key ID | Header `kid` is not in JWKS | Token is rejected. |
| Invalid signature | Token signed with a different key | Token is rejected. |
| Wrong issuer | Valid signature but wrong `iss` | Validator rejects it. |
| Wrong audience | Valid signature but `aud` does not contain the API | Validator rejects it if policy requires audience. |
| Key rotation | JWKS is updated with a new key | Decoder refresh/cache handles it per configuration. |
| JWKS timeout/5xx | Key endpoint errors or fails to respond | Authentication fails safely per policy. |

Send the token via the HTTP header:

~~~java
mvc.perform(get("/api/orders")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + signedAccessToken))
    .andExpect(status().isOk());
~~~

This test runs the application's bearer-token filter and decoder. Unlike `jwt()`, it exercises the token verification path. `jwt()` remains useful for fast authorization tests, but it does not replace JWKS integration tests.

## 7. Testing Opaque-Token Introspection via Local Endpoints

For opaque tokens, the resource server calls the introspection endpoint to ask whether the token is still active. The stub needs to both simulate the response and verify the request sent by the RS.

Active response:

~~~json
{
  "active": true,
  "sub": "user-42",
  "username": "linh",
  "scope": "orders.read",
  "client_id": "portal-test",
  "token_type": "Bearer"
}
~~~

Inactive response:

~~~json
{
  "active": false
}
~~~

Test configuration pointing the introspection URI to the fixture:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://localhost:<dynamic-port>/oauth2/introspect
          client-id: orders-api-test
          client-secret: test-only-secret
~~~

Just like JWKS, the URL should be supplied via dynamic properties in the test context rather than hardcoding placeholders.

Stubbing active and inactive tokens:

~~~java
protocol.server().stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=active-test-token"))
    .willReturn(okJson("""
        {
          "active": true,
          "sub": "user-42",
          "scope": "orders.read",
          "client_id": "portal-test"
        }
        """)));

protocol.server().stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=revoked-test-token"))
    .willReturn(okJson("""
        { "active": false }
        """)));
~~~

Send requests to the API with a bearer token and verify:

- An active token with the required scope is accepted.
- An active token lacking the scope receives an authorization denial.
- An inactive token does not create a valid authentication.
- The RS sends the token to the right introspection endpoint.
- Client authentication is sent per configuration.
- The token is not written to logs or error responses.

You can verify the HTTP Basic header or form body depending on the configured client authentication method. Do not hardcode the assumption that every introspection client uses the same method.

`opaqueToken()` only constructs a mock principal for downstream authorization tests. Tests that pass a bearer token through a real `OpaqueTokenIntrospector` are what test HTTP introspection.

## 8. UserInfo, Revocation, and Logout Endpoints

Not every application uses these endpoints, but when the flow uses them, the fixture should simulate them explicitly.

### 8.1. UserInfo

The UserInfo endpoint receives an access token and returns claims according to granted permissions. Client tests should verify:

- Sending the access token in the bearer header.
- Not sending the ID token in place of the access token.
- Handling response claims according to the application's mapping.
- Rejecting or handling errors when UserInfo returns `401`, `403`, or invalid JSON.
- Not logging the bearer token.

The UserInfo response typically includes a subject (`sub`) to link with the authenticated identity. If the application uses OIDC, ensure the subject is processed per contract and claims from two users are never merged by mistake.

### 8.2. Revocation

When the client supports token revocation, the endpoint stub can record the revoke request and return a response matching the contract. Verify that the client sends the right token, token hint if applicable, client authentication, and handles the result.

A successful response from the revocation endpoint does not by itself prove that the resource server immediately rejects that token if the RS verifies JWTs offline. With self-contained JWTs, revocation effectiveness may depend on TTL, a denylist, or another policy. Tests need to verify the system's actual revocation architecture.

### 8.3. Logout

Local session logout and IdP logout are two distinct behaviors. If the application uses OIDC RP-Initiated Logout, the fixture can simulate the logout endpoint/discovery metadata and post-logout redirect. Tests should verify:

- The local session/cookie is invalidated.
- Redirecting to the right logout endpoint if required by the flow.
- Valid `post_logout_redirect_uri`.
- `id_token_hint` is only sent when required by policy and is not exposed in logs.
- Returning to the application is no longer authenticated with the old session.

## 9. Creating Repeatable Error Scenarios

A major advantage of a fixture is that tests can reproduce exact rare or hard-to-trigger responses from an external IdP.

| Scenario | How the Fixture Responds | What to Assert |
| --- | --- | --- |
| Token endpoint timeout | Delay exceeding timeout or no response returned | Client handles timeout, does not create a logged-in session. |
| Token endpoint 5xx | Return HTTP 500 | Error is handled, tokens/secrets are not logged. |
| Token response missing `access_token` | JSON missing required field | Client rejects invalid response. |
| Token response wrong `token_type` | Return unsupported token type | Client does not use the wrong token. |
| JWKS missing `kid` | Return key set without the needed key | JWT is not authenticated. |
| Introspection inactive | `active=false` | RS returns 401 per entry point. |
| Introspection timeout | Stub delay or connection failure | RS fails closed per policy. |
| UserInfo 401 | Token not accepted | Client does not treat stale claims as fresh data. |
| Wrong callback state | Send state not matching session | Client rejects callback, does not create authentication. |
| Code exchanged twice | Token endpoint returns `invalid_grant` | Client does not create an authorized client from a used code. |

When testing timeouts, set test timeouts short enough to remain fast yet stable, and verify there are no infinite retries. Do not use arbitrary long sleeps; use delays controlled by the stub and explicit timeouts.

## 10. Isolating Protocol Fixture Lifecycle and Data

A shared fixture can make tests order-dependent if not reset properly. Apply these principles:

- Each test suite or test context gets its own dynamic port.
- Reset stub mappings and the request journal between tests as needed.
- Use distinct codes, tokens, subjects, client IDs, and key IDs per scenario.
- Do not share authorization codes or states between tests.
- Keep test private keys in the fixture; only publish public keys via JWKS.
- Use a controlled clock or fixed time when testing `exp`, `nbf`, and code expiry.
- Do not run two tests concurrently if they mutate the same mapping or scenario state on the same server without isolation.
- Stop the server after the suite and release the port.
- Never call a production IdP or put production secrets into fixtures.

If using Testcontainers to run a real authorization server, apply a similar lifecycle: container health checks, seeded clients/users, dynamic issuer URL, stable keys within the test run, and data cleanup after completion.

## 11. Stub Endpoint or Real Authorization Server?

Choose the infrastructure type based on the question you need to answer:

| Question | HTTP Stub | Real Test AS |
| --- | --- | --- |
| Does the client send the right token request? | Suitable; verifies method, headers, and body. | Can also verify further. |
| Does the client handle token response errors/timeouts? | Very suitable, easy to control. | Harder to trigger certain rare situations. |
| Does the AS reject invalid redirect URIs? | Only if you write stub logic yourself; does not prove real AS policy. | Suitable. |
| Does the AS verify PKCE and code reuse? | A simple stub does not prove this. | Suitable. |
| Does the RS call JWKS/introspection properly? | Suitable; verifies HTTP request and response handling. | Also suitable, closer to the provider. |
| Are tokens issued by the AS accepted by the RS? | Can sign with a test key and simulate JWKS. | Tests integration of both real components more faithfully. |
| Are login/consent/browser flows right? | Can simulate redirects, but does not replace AS policy. | More suitable for integration/E2E. |

Stubs are great for contract and fault-injection testing. A real test AS is great for protocol and policy testing. A provider sandbox is great for compatibility smoke tests. The three complement each other; never label a stub response as "tested the authorization server."

## 12. Checklist Before Accepting a Protocol Integration Test

- Endpoint URLs come from a dynamic fixture or metadata, without hardcoded ports.
- The issuer in discovery exactly matches the configured issuer.
- The client actually sends HTTP requests to the endpoint under test.
- The test verifies method, path, headers, and key body fields.
- The callback preserves the right session and validates state.
- The PKCE verifier is checked when required by the flow.
- The OIDC ID token has a valid test signature and matching nonce if using OIDC.
- The RS receives the bearer token over HTTP and uses a real decoder/introspector.
- Tests cover both success responses and controlled errors.
- Request journals/mappings are reset so tests remain independent.
- No real credentials/tokens/secrets exist in source or logs.
- Reports explicitly state which endpoints are stubs and which belong to a real server.

## 13. Comprehensive Practice Exercise

Build an OAuth2 client portal and a resource server API using a protocol fixture started by the test suite:

1. Start an HTTP stub server on a dynamic port before the Spring context is created.
2. Stub OIDC discovery metadata with consistent issuer, authorization endpoint, token endpoint, and JWKS URI.
3. Call the portal's login-initiation endpoint; parse the redirect and verify client ID, redirect URI, scope, state, PKCE challenge, and nonce if present.
4. Preserve the session, simulate the callback with a valid code and state; verify the client calls the token endpoint with the corresponding authorization code and verifier.
5. Try a wrong state and verify the callback is rejected and the token endpoint is not called.
6. Configure the resource server to use the JWKS stub; send a JWT signed with the test key and verify the valid token is accepted.
7. Try a token signed with a different key or with a wrong issuer/audience and verify it is rejected.
8. If the application supports opaque tokens, stub active/inactive introspection and verify the RS calls the real endpoint.
9. Stub UserInfo/revocation/logout when the application flow uses those endpoints.
10. Reset the fixture between tests; run in parallel to verify no state, code, or mapping leaks.
11. Run a separate smoke test against a real test AS if needed to prove provider and policy compatibility.

**Completion criteria:** the tests prove that the application sent requests to the right protocol endpoints, sent the right parameters, handled success/error responses properly, and did not confuse an HTTP stub with a real authorization server.

## 14. Key Takeaways

A protocol fixture turns OAuth2/OIDC steps into observable, controllable HTTP interactions. The client can be tested across authorization redirects, callbacks, token exchange, UserInfo, and logout. The resource server can be tested via JWKS or introspection endpoints. Stubs help control responses and faults; a real test authorization server helps verify actual policies and token issuance.

`oauth2Login()`, `oidcLogin()`, `jwt()`, and `opaqueToken()` remain valuable for testing logic after the principal has been constructed. When you need protocol evidence, send requests through the application's real HTTP client to endpoints in the test infrastructure and verify both requests and responses.

A trustworthy protocol integration test states **which endpoints were called, which components ran for real, which responses were controlled by the test, and which OAuth2/OIDC step was proven**.
