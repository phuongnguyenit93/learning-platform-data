# Mock Authorization Server

In integration testing of token security systems, a **mock authorization server** is an OAuth 2.0 or OpenID Connect (OIDC) server that simulates the behavior of a real authorization server. The application under test can send token issuance requests, authorization code exchanges, refresh tokens, introspection, or Token Exchange to this server just as it would when integrating with an actual identity provider.

A mock authorization server verifies how the application communicates with the authorization system: constructing valid requests, handling responses properly, validating tokens, reacting to errors, and protecting resources when token state changes. It is particularly useful for running fast, repeatable tests without depending on the Internet, real accounts, or shared tenants.

A mock server does not itself prove that a real authorization server fully complies with OAuth 2.0/OIDC. It only verifies the behaviors that the mock simulates. Therefore, the boundary must be clearly defined: integration tests with a mock verify the application and communication contract; contract tests verify the contract with the provider; tests against a real authorization server or equivalent environment verify protocol compatibility at a broader level.

## 1. Why a Mock Authorization Server Is Needed

An application typically depends on an authorization server at multiple points:

- When a user signs in via the Authorization Code Flow and PKCE.
- When a backend obtains an access token using the Client Credentials Grant.
- When a client exchanges a refresh token for a new access token.
- When a resource server validates an opaque token via introspection.
- When a client or gateway performs Token Exchange to call a downstream service.
- When an application reads OIDC discovery metadata, fetches JWKS, and verifies JWT signatures.
- When an application handles expired, revoked, wrong-audience, or insufficient-scope tokens.

If you only write unit tests by mocking an interface such as `TokenService`, tests may miss bugs at the HTTP layer: wrong URL, wrong HTTP method, missing form parameters, incorrect client authentication, broken JSON parsing, wrong status code handling, or JWKS caching not behaving as expected.

A mock authorization server provides a real HTTP integration point in the test environment. The application still executes its real HTTP client, decoder, filter, middleware, and authorization logic. Only the authorization server side is replaced with a simulated server having deterministic behavior.

Key benefits:

1. **Repeatable:** tests use predefined keys, clients, users, scopes, and responses; they do not depend on external data.
2. **Error scenario control:** you can deliberately return `invalid_grant`, `invalid_client`, `invalid_token`, HTTP 500, timeouts, or JWKS missing keys.
3. **Full communication inspection:** observe the actual requests the application sends to OAuth/OIDC endpoints.
4. **Fast and independent:** no need to register applications or create accounts in a real identity provider for each run.
5. **Environment protection:** avoid using real client secrets, refresh tokens, or real user data in routine tests.

## 2. Boundary Between the Mock and the System Under Test

A typical integration test architecture:

```mermaid
flowchart LR
    T[Test runner] --> A[Application under test]
    A -->|HTTP OAuth/OIDC| M[Mock authorization server]
    A --> R[Resource API / database test]
    M --> K[Test signing key and fixtures]
    T --> C[Scenario configuration]
```

The mock authorization server should sit at the exact HTTP boundary that the application uses. If the application configures `issuer-uri`, `jwks_uri`, or a token endpoint, the URLs in tests must point to the mock server. The application must still do the following on its own:

- Construct requests according to the configured grant type and client authentication.
- Parse token responses and handle OAuth error responses.
- Verify JWT signatures using public keys fetched from JWKS.
- Check `iss`, `aud`, `exp`, `nbf`, scopes, and required claims.
- Call the introspection or revocation endpoint if required by the application design.
- Reject invalid requests and allow operations only when the policy is satisfied.

You should not replace the application's decoder, JWT verifier, or authorization filter with a mock in the very integration test intended to verify those components. If a mock always returns `true` for token verification, the test no longer verifies token security.

### Distinguishing Testing Levels

| Testing Level | Mocked Component | What Is Verified |
|---|---|---|
| Unit test | Small interface or dependency | Unit logic with controlled inputs/outputs. |
| Integration test with mock AS | Authorization server at the HTTP boundary | The application constructs requests, receives responses, and enforces token policies properly. |
| Contract test | Request/response contract agreed with the provider | Both the application and provider adhere to the committed schema, endpoints, errors, and configuration. |
| Integration test with real AS | A real OAuth/OIDC implementation in a test environment | Compatibility with actual protocol behavior and configuration of that implementation. |
| End-to-end test | Entire flow across multiple systems | Complete user and business flows in a production-like environment. |

A good mock can uncover application integration bugs, but cannot replace all tests against a real implementation. The mock should only simulate the endpoints and behaviors the application actually uses; unsimulated parts must be clearly documented.

## 3. OAuth 2.0 and OIDC Endpoints Commonly Simulated

Not every application uses all endpoints. Read the application's configuration and integration flows to choose the minimal required set of endpoints.

| Endpoint | Common Method | Purpose in Tests |
|---|---|---|
| Discovery metadata | `GET` | Publishes issuer, authorization endpoint, token endpoint, JWKS URI, and OIDC/OAuth capabilities. |
| JWKS URI | `GET` | Provides public signing keys for the application to verify JWTs. |
| Authorization endpoint | `GET` and redirect | Simulates login, consent, and returning an authorization code. |
| Token endpoint | `POST` | Exchanges an authorization code, client credentials, or refresh token for tokens. |
| UserInfo endpoint | `GET` | Returns user claims for an access token when OIDC UserInfo is used. |
| Introspection endpoint | `POST` | Checks opaque token status or token status per contract. |
| Revocation endpoint | `POST` | Simulates token revocation requests. |
| Token Exchange | `POST` at token endpoint | Simulates exchanging subject/actor tokens for a new token per RFC 8693 if supported by the system. |

A mock server may support only `client_credentials`, JWT tokens, and JWKS if the backend application only uses machine-to-machine authentication. If the application uses OIDC login, you need to add the authorization endpoint, callback flow, state, nonce, PKCE, and ID token. Do not claim the mock supports full OIDC when it only has a single endpoint returning JWTs.

### Discovery Metadata

With OIDC Discovery, applications typically retrieve metadata from the well-known path corresponding to the issuer. Example abbreviated response:

```json
{
  "issuer": "http://127.0.0.1:9090",
  "authorization_endpoint": "http://127.0.0.1:9090/authorize",
  "token_endpoint": "http://127.0.0.1:9090/token",
  "jwks_uri": "http://127.0.0.1:9090/jwks",
  "userinfo_endpoint": "http://127.0.0.1:9090/userinfo",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "grant_types_supported": ["authorization_code", "client_credentials", "refresh_token"]
}
```

The values above are only examples for a local mock. `issuer` must match the issuer configured in the application and the `iss` claim in tokens exactly. Endpoints in the metadata must point to the running mock server. If the metadata advertises a JWKS URI on a different host or port, the application may try to call outside or fail during tests.

Discovery metadata should accurately reflect the capabilities the mock actually supports. If the mock does not handle an advertised `response_type`, `grant_types`, or signing algorithm, do not list them as supported features.

## 4. JWKS and Test Signing Keys

For JWTs, the mock authorization server needs to sign tokens with a test-only private key and expose the corresponding public key via JWKS. The application fetches the JWKS, selects the key by `kid`, and verifies the signature.

Abbreviated example of an RSA public key JWK:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "test-key-2026-01",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
```

The `n` and `e` values must be a valid public key corresponding to the private key the mock uses to sign tokens. Do not include private keys in JWKS or HTTP responses.

### Test Key Management Rules

- Use dedicated fixture keys for testing; do not use production private keys or developers' personal keys.
- You can generate keys once in test resources or dynamically when the suite starts. Choose the approach that fits the required speed and stability.
- If using static fixtures, store them in test resources with appropriate permissions and clearly mark them as non-production test-only keys.
- Use stable `kid` values to test key selection; multiple keys can be created to simulate rotation.
- The public key on JWKS must match the private key signing the JWT exactly.
- Do not let a production verifier accept `alg: none` or blindly trust the algorithm declared by the token itself.
- Do not share JWKS caches across tests if doing so causes keys from an earlier scenario to affect a later scenario.

### Simulating Key Rotation

A common scenario is the authorization server rotating its signing key. The mock can serve two public keys in JWKS, then switch the active signing key from `kid-old` to `kid-new`.

Tests should verify:

1. The application verifies tokens signed by the current key.
2. When encountering a `kid` not yet in cache, the application can refresh JWKS according to policy.
3. Tokens signed with the new key are accepted after JWKS is updated.
4. Tokens with invalid signatures or nonexistent `kid` after a valid refresh are rejected.
5. The application does not fetch JWKS infinitely or retry unboundedly when the endpoint errors.

If tests use a JWKS cache, control the cache TTL and refresh timing so results do not depend on test ordering.

## 5. Generating Purpose-Appropriate Token Fixtures

A mock authorization server typically needs to issue at least two distinct token types in OIDC/OAuth:

- **Access token:** sent to the resource server to access APIs. `aud` must accurately represent the resource server; scopes and permissions must be appropriate.
- **ID token:** used by the OIDC client to confirm user authentication results. `aud` is typically the client ID; the token includes OIDC claims such as `sub`, `iss`, `exp`, `iat`, and `nonce` when the request includes a nonce.

Do not use an ID token in place of an access token when calling an API. Both tokens may share the JWT format, but they have different purposes and audiences.

Illustrative access token payload example:

```json
{
  "iss": "http://127.0.0.1:9090",
  "sub": "user-1001",
  "aud": "inventory-api",
  "iat": 1795431000,
  "exp": 1795431300,
  "jti": "access-test-001",
  "scope": "inventory.read inventory.write",
  "client_id": "inventory-client"
}
```

Illustrative ID token example:

```json
{
  "iss": "http://127.0.0.1:9090",
  "sub": "user-1001",
  "aud": "web-client",
  "iat": 1795431000,
  "exp": 1795434600,
  "nonce": "nonce-from-auth-request",
  "email": "user@example.test"
}
```

The timestamps are illustrative only. When running tests, use a controllable clock or consistent time fixtures instead of relying on hardcoded past dates/times.

A useful token fixture should allow configuring:

| Attribute | Valid Values and Variants to Test |
|---|---|
| `iss` | Correct issuer; different issuer; missing issuer. |
| `aud` | Correct resource/client; different audience; missing or mismatched audience. |
| `sub` | Valid subject; nonexistent subject or wrong type per policy. |
| `exp` | Valid (unexpired); expired; right on expiration boundary. |
| `nbf` | Already active; in the future. |
| `iat` | Valid; too far in the past or future per policy. |
| `scope` | Sufficient permissions; missing permissions; unrecognized scope. |
| `kid` | Published key; old key; nonexistent key. |
| `jti` | Unique ID; denylisted ID if the application checks it. |
| `nonce` | Matches authorization request; wrong or missing when required. |

Do not create just a single valid token used across all tests. A good fixture set needs both valid tokens and tokens with specific defects, each varying only one factor to pinpoint the failure reason.

## 6. Simulating the Token Endpoint

The token endpoint is the most critical integration point for many OAuth clients. The mock must validate requests by grant type rather than returning the same token for every POST.

### Client Credentials Grant

Client credentials are used for applications or workloads authenticating with client credentials. The mock should verify:

- `grant_type=client_credentials`.
- Client authentication using the configured method, e.g., HTTP Basic or `client_secret_post` if allowed.
- Client ID and credentials exist, are correct, and are active.
- Requested scopes fall within the permissions granted to the client.
- Token response contains an appropriate access token, `token_type`, and `expires_in`.

Token response example:

```json
{
  "access_token": "<signed-test-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
```

The mock should include scenarios for `invalid_client`, `invalid_scope`, disabled client, and temporary token endpoint errors. Do not issue a token with broader scopes than granted simply because the client requested them.

### Authorization Code and PKCE

For web or native applications using the Authorization Code Flow, the mock needs to simulate two main steps:

1. Receive the request at the authorization endpoint, validating `client_id`, `redirect_uri`, `response_type`, `state`, scope, and PKCE parameters.
2. Return a redirect to the callback with the authorization code and `state`; then receive a POST to the token endpoint to exchange the code.

Authorization codes should be short-lived, single-use, and bound to the client, redirect URI, and PKCE code challenge. The mock must reject already-used codes, expired codes, mismatched redirect URIs, and wrong `code_verifier` values.

With PKCE `S256`, the mock verifies that the code challenge derived from the verifier matches the exact rules of RFC 7636. Do not merely check parameter presence; verify the relationship between verifier and challenge.

`state` helps the client correlate the callback with the initial request and prevents CSRF in the redirect flow. With OIDC, the `nonce` sent in the authentication request must be checked against the `nonce` claim in the ID token when required by the application. The mock can replay a wrong state or nonce to verify that the application rejects the callback.

### Refresh Token

The mock should maintain refresh token state server-side, even when the token is represented as an opaque string. It can simulate:

- Refresh token valid and belonging to the right client/grant.
- Refresh token expired or revoked.
- Refresh token reused after rotation.
- Client authentication mismatch.
- Tenant, user, or grant disabled.

If the application uses refresh token rotation, the mock needs to issue a new refresh token on each exchange and mark the old token as used. Upon detecting reuse, the mock's reaction must match the policy of the system under test, such as revoking the token family.

### Token Exchange

If the application uses RFC 8693, the mock needs to accept `subject_token`, `subject_token_type`, `requested_token_type`, `audience` or `resource`, `scope`, and `actor_token` if present. The mock validates the subject/actor against test policy, then returns a new token for the permitted audience and scope.

Scenarios to simulate:

- Valid subject token, permitted audience and scope.
- Subject token expired or wrong issuer.
- Actor token invalid or not permitted to act on behalf.
- Client not permitted to exchange for the requested audience.
- Requested scope broader than delegable permissions.
- Source tenant or grant disabled.
- Token Exchange unsupported and returning the appropriate error.

Do not assume every authorization server supports Token Exchange. Only advertise this capability in the mock when the application or provider contract requires it.

## 7. Simulating Introspection and Revocation

### Introspection

With opaque tokens, a resource server cannot self-read claims like a JWT. It calls the introspection endpoint per RFC 7662 to learn whether the token is active. The mock should maintain a registry mapping test tokens to their status and metadata.

Active response example:

```json
{
  "active": true,
  "scope": "inventory.read",
  "client_id": "inventory-client",
  "username": "service-inventory",
  "token_type": "Bearer",
  "exp": 1795431300,
  "sub": "service-1001",
  "aud": "inventory-api",
  "iss": "http://127.0.0.1:9090"
}
```

Inactive response example:

```json
{
  "active": false
}
```

Tests need to verify that the resource server rejects when `active=false`, when the introspection endpoint is unresponsive, and when the response is invalid per contract. Authentication of the resource server when calling introspection must also be checked; this endpoint must not be publicly open for anyone to query token status.

### Revocation

The mock revocation endpoint should mark the token or token family as revoked. After revocation, subsequent introspection calls must reflect the inactive state. If the system uses offline JWTs, tests must verify the additional mechanism implemented by the application to reflect revocation; merely calling the revocation endpoint does not automatically inform every offline verifier that a token has been revoked.

Per RFC 7009, a successful revocation endpoint response is designed not to leak whether a token exists. The mock should simulate response behavior according to the standard or specific contract rather than returning differing errors that expose token status.

## 8. Handling OAuth Error Responses

The application must distinguish protocol errors, authentication errors, authorization errors, and infrastructure errors. The mock should have dedicated scenarios for each type.

OAuth error response example:

```json
{
  "error": "invalid_grant",
  "error_description": "The authorization code is expired or already used"
}
```

Common errors:

| Error | Possible Cause | Application Behavior to Verify |
|---|---|---|
| `invalid_request` | Missing or malformed required parameter. | Record configuration/request error; do not retry infinitely. |
| `invalid_client` | Wrong client authentication or invalid client. | Do not continue token issuance flow; do not log secrets. |
| `invalid_grant` | Invalid, expired, or already-used code/refresh token. | Require re-authentication or handle grant per policy. |
| `unauthorized_client` | Client not permitted to use the grant type. | Reject and report client configuration issue. |
| `unsupported_grant_type` | Authorization server does not support the requested grant. | Do not futilely retry the same request. |
| `invalid_scope` | Invalid or over-privileged scope. | Do not use a token with broader permissions; report authorization error. |
| `temporarily_unavailable` | Server temporarily unable to process. | Bounded retry with backoff and jitter if appropriate. |
| HTTP 401/403 | Client authentication or endpoint permission failed per implementation. | Handle per status code and contract; avoid misinterpreting as user token expiration. |
| HTTP 429 | Rate limit. | Respect `Retry-After` if present and bound retries. |
| HTTP 5xx | Server or gateway error. | Bounded retry for safe operations; do not create a token issuance loop. |

OAuth error codes are usually returned in JSON with an HTTP status appropriate to the endpoint and error type. The mock should reproduce the exact response shape the application expects, including `Content-Type`, status code, and related headers.

## 9. Fault Injection: Testing Network and Dependency Failures

A useful mock authorization server does more than return success and error JSON. It also lets you inject faults at the HTTP/network layer to test application resilience.

Scenarios to support:

- Connection refused or endpoint unavailable.
- Response timeout before headers are received.
- Response slower than the client timeout.
- HTTP 500, 502, 503, and 504.
- HTTP 429 with `Retry-After`.
- Malformed JSON or missing required fields.
- Wrong `Content-Type`.
- JWKS returning empty keys, duplicate `kid`, malformed keys, or missing the requested key.
- Discovery metadata pointing to wrong endpoints or mismatched issuer.
- Connection closed mid-stream or truncated response body.

Tests must verify configured timeouts, bounded retries, circuit breakers if present, appropriate metrics/logs, and that the application does not permit protected requests when it cannot verify tokens. At the token endpoint, POST retries require caution because an authorization code or refresh token may be single-use. Never assume all POST requests are safe to retry.

### Timeout Scenario Example

```mermaid
sequenceDiagram
    participant App as Application
    participant Mock as Mock Authorization Server
    App->>Mock: POST /token
    Note over Mock: Delay longer than client timeout
    App--xMock: Client timeout
    App->>App: Stop or bounded retry according to grant semantics
    App-->>App: Do not issue request with unverified credentials
```

With an authorization code, a timeout after the server has consumed the code but before the client receives the response can create an indeterminate state. Tests should simulate this case so the application triggers re-login or recovery per policy, rather than infinitely retrying the same authorization code.

## 10. Scenario Design and Mock State Control

A maintainable mock server should have explicit scenarios rather than scattered conditionals inside handlers.

Example configuration model:

```yaml
scenario: client-credentials-success
client:
  id: inventory-client
  authentication: client_secret_basic
  secret: test-secret
grant:
  type: client_credentials
  allowed_scopes:
    - inventory.read
token:
  format: jwt
  issuer: http://127.0.0.1:9090
  audience: inventory-api
  expires_in: 300
  signing_key_id: test-key-2026-01
response:
  status: 200
```

An error scenario may vary just one factor:

```yaml
scenario: client-credentials-invalid-scope
client:
  id: inventory-client
  authentication: client_secret_basic
  secret: test-secret
grant:
  type: client_credentials
  allowed_scopes:
    - inventory.read
request:
  scope: inventory.admin
response:
  status: 400
  error: invalid_scope
```

This is an illustrative structure, not a standard schema. What matters is that scenarios are readable, have descriptive names indicating behavior, and allow tests to select a scenario without modifying application code.

### Safe Scenario Control

- Scenarios can be configured via test setup, a stub registry, or a management endpoint exposed only inside the test process.
- Do not expose mock control endpoints to external networks or production environments.
- Reset state between tests: used authorization codes, refresh token rotation, revoked tokens, client state, and event logs.
- Avoid sharing mutable state across tests running in parallel.
- If you need to inspect received requests, provide a request journal or verification API in the mock test harness.
- Do not use real sensitive data as fixtures.

## 11. Application Integration Test Examples

The examples below are framework-independent pseudocode. The goal is to keep the application's real HTTP client and token verifier in the test.

```text
beforeEach:
    mockAuthorizationServer.startOnRandomPort()
    mockAuthorizationServer.reset()
    mockAuthorizationServer.loadScenario("client-credentials-success")
    application.configureIssuer(mockAuthorizationServer.issuer())
    application.start()

test "backend obtains token and calls inventory API":
    response = application.get("/internal/inventory/summary")

    assert response.status == 200
    assert mockAuthorizationServer.receivedTokenRequest(
        grant_type = "client_credentials",
        client_id = "inventory-client",
        scope = "inventory.read"
    )
    assert resourceApi.receivedBearerToken()

afterEach:
    application.stop()
    mockAuthorizationServer.stop()
```

The test above should be extended to verify that the application not only sends the request but also handles the token response properly. For example, the mock signs the access token with a fixture private key, the public key is served at JWKS; the test resource API verifies the token using the real verifier or the application's own middleware.

### Expired Token Test

```text
test "expired access token is rejected":
    token = mockAuthorizationServer.issueAccessToken(
        audience = "inventory-api",
        scope = "inventory.read",
        expires_at = fixedClock.now() - 1 second
    )

    response = application.callInventoryApi(token)

    assert response.status == 401
    assert response.error == "invalid_token"
```

### Wrong Audience Test

```text
test "token for another API is rejected":
    token = mockAuthorizationServer.issueAccessToken(
        audience = "billing-api",
        scope = "inventory.read"
    )

    response = application.callInventoryApi(token)

    assert response.status == 401
```

### Missing Scope Test

```text
test "valid token without required scope is forbidden":
    token = mockAuthorizationServer.issueAccessToken(
        audience = "inventory-api",
        scope = "inventory.read"
    )

    response = application.deleteInventoryItem(token)

    assert response.status == 403
```

The last two tests must distinguish authentication errors from authorization errors: wrong audience means the token is not intended for that API; missing scope may be a valid token that lacks permission for the action. Specific status codes must follow the API policy and application contract.

## 12. Verifying Requests Sent by the Application to the Mock

The mock authorization server should record requests so tests can verify the client actually sends the right data.

For the token endpoint, you can verify:

- HTTP method is `POST`.
- `Content-Type` is appropriate, typically `application/x-www-form-urlencoded` for OAuth token requests.
- `grant_type` is correct.
- Client authentication is in the right location and uses the configured method.
- Scope, audience/resource, and extension parameters match the contract.
- Authorization code, redirect URI, and PKCE verifier are correct when using the Authorization Code Flow.
- Client secrets are not sent in URLs or logs.
- Access tokens are not sent in query strings.

For JWKS/discovery, verify that the application uses the right issuer and advertised URLs. For introspection, verify that the resource server authenticates itself and sends the right token to inspect. For revocation, verify that the right token and client context are sent to the endpoint.

Do not merely assert that the endpoint was called once. An application might call the right endpoint but send a wrong body. Verify critical parameters and check invocation counts in scenarios that need to guarantee caching or retry behavior.

## 13. Test Isolation, Lifecycle, and Parallel Execution

Integration tests often run in CI across multiple test classes or concurrent workers. If the mock server shares a port, client registry, token state, or key cache, tests can become order-dependent and produce hard-to-reproduce failures.

Isolation principles:

1. Start the mock server on a dynamic port or an endpoint dedicated to the test.
2. Configure the issuer and endpoints after knowing the mock server's address, before the application starts.
3. Give each test or test class independent state to the extent needed.
4. Reset used authorization codes, refresh token rotation, revocation registry, and request journal between scenarios.
5. Use a controllable clock to test `exp`, `nbf`, code expiry, and refresh expiry.
6. Stop the server and application in `finally` or a lifecycle hook to avoid thread/port leaks.
7. Do not let tests depend on execution order or long fixed wait times.
8. If running in parallel, isolate state by test ID or create separate servers.

Another approach is running the mock server in a container. In that case, wait for a health check to be ready before starting the application and retrieve the dynamic mapped port from the container runtime instead of hardcoding a developer machine port.

## 14. Choosing WireMock, MockWebServer, a Custom Server, or a Real Authorization Server

No single mock tool fits every problem. Choose based on protocol complexity and the behavior that needs to be verified.

| Solution | Best Suited When | Points to Watch |
|---|---|---|
| WireMock | You need HTTP stubbing, request matching, response mapping, delays, and fault injection. | You must build token/JWT/JWKS logic and grant state yourself if needed. |
| MockWebServer | Testing HTTP clients, inspecting requests, and returning responses sequentially. | Complex scenarios or stateful OAuth may require additional helpers. |
| Custom lightweight server | You need to simulate a state machine, code reuse, refresh rotation, token registry, or key rotation. | You are responsible for simulation accuracy and must not over-extend it into a production AS out of scope. |
| Real authorization server in container/test environment | You need to test configuration, protocol behavior, discovery, login, and features of a specific implementation. | Slower to run; requires configuring clients/realms/tenants and managing test data. |

A balanced strategy is to use a mock for most integration tests because it is fast and controllable, and use a small set of contract or integration tests against a real authorization server to verify key provider-specific differences. If the application relies heavily on proprietary extensions, contract tests with the provider are even more important.

## 15. Common Pitfalls When Building a Mock Authorization Server

| Pitfall | Why It Is Dangerous | How to Fix |
|---|---|---|
| Mock always returns a valid JWT for every request | Fails to catch wrong grant, client authentication, or scope. | Validate the request and client/grant state before issuing a token. |
| Using an ID token to call an API | Masks confusion between token audience and purpose. | Generate access tokens and ID tokens separately, checking audiences separately. |
| `iss` in token differs from discovery issuer | The application may reject tokens or the mock skips issuer checks. | Use one consistent issuer across configuration, metadata, and JWTs. |
| JWKS public key does not match signing private key | Flaky test failures or bypassed verifier. | Manage test key pairs properly and perform real signature verification. |
| Mock skips PKCE verifier validation | Fails to catch Authorization Code Flow implementation bugs. | Verify `S256` challenge/verifier and code binding. |
| Authorization codes are reusable | Fails to simulate the one-time nature of codes. | Mark codes as consumed and reject subsequent uses. |
| Stateless refresh tokens | Cannot test rotation, revocation, or reuse detection. | Maintain a token registry and token families. |
| Not simulating HTTP errors | The application may hang or retry infinitely when the AS fails. | Add timeouts, delays, 429, 5xx, and malformed responses. |
| Mock verifies tokens on the application's behalf | Integration tests no longer test the application's verifier. | The mock only issues tokens; the application must verify them itself. |
| Sharing state across parallel tests | One test's tokens or scenarios interfere with another test. | Isolate servers/state per test or namespace. |
| Using production credentials in fixtures | Secrets may leak into logs or CI artifacts. | Use synthetic clients/keys; never reuse real secrets. |
| Testing only the happy path | Misses bugs with invalid, expired, revoked, or under-privileged tokens. | Build a targeted negative test matrix. |
| Exposing the mock to external networks | Control endpoints or test tokens can be abused. | Bind to loopback or an isolated test network; shut down after tests. |

## 16. Suggested Test Matrix

| Group | Scenario | Expected Result |
|---|---|---|
| Discovery | Metadata has correct issuer and endpoints | Application loads metadata and configures the right endpoints. |
| Discovery | Issuer mismatch | Application rejects metadata/tokens per policy. |
| JWKS | Current key, right `kid` | Valid JWT is verified. |
| JWKS | Unknown `kid` or bad signature | Token is rejected; bounded JWKS refresh if applicable. |
| JWT | Wrong `iss` or `aud` | Request is rejected. |
| JWT | Past `exp` or future `nbf` | Request is rejected. |
| JWT | Missing required scope | Authentication may succeed, but the action is forbidden. |
| Client Credentials | Valid client and permitted scope | Receives access token with the right audience/scope. |
| Client Credentials | Wrong secret or disabled client | No token issued; error handled safely. |
| Authorization Code | Valid code, redirect URI, and PKCE | Token endpoint returns valid tokens. |
| Authorization Code | Reused/expired code or wrong verifier | Token endpoint rejects. |
| OIDC | Matching state/nonce | Callback is processed; ID token is verified. |
| OIDC | Wrong state or nonce | Callback/ID token is rejected. |
| Refresh | Valid refresh token | Issues new access token per policy. |
| Refresh | Revoked or reused token | Rejects and handles token family per policy. |
| Introspection | `active=true` | Resource server proceeds to check audience/scope and policy. |
| Introspection | `active=false` | Resource server rejects the token. |
| Revocation | Revoke token then introspect | Status reflects inactive per mock model. |
| Token Exchange | Valid subject/actor | Issues new token with permitted audience and scope. |
| Token Exchange | Expired subject or over-privileged scope | Rejects exchange. |
| Resilience | AS timeout or 5xx | Application fails safely; bounded retry if appropriate. |
| Resilience | JWKS endpoint unavailable | Does not accept unverified tokens. |
| Isolation | Two tests running in parallel | No unintended sharing of state, keys, or tokens. |

It is not necessary to implement the entire matrix for every application. Select scenarios based on the actual flows, risks, and endpoints the application uses; core security tests such as issuer, audience, signature, expiration, scope, and revoked token handling must be prioritized.

## 17. Pre-CI Checklist

**Mock server**

- Has a consistent issuer and discovery metadata matching the running endpoints.
- Has JWKS public keys matching the fixture private keys used to sign JWTs.
- Simulates only the grants and endpoints the application needs; advertised capabilities match reality.
- Validates client, grant, scope, code, PKCE, and token state per scenario.
- Includes success, protocol error, and HTTP/network fault scenarios.
- Has a request journal to verify methods, headers, and bodies.
- Has reliable state reset and shutdown lifecycle.

**Application under test**

- Uses the real HTTP client, JWT verifier, discovery/JWKS client, and authorization middleware.
- Verifies issuer, audience, signature, expiration, scope, and required claims.
- Distinguishes access tokens from ID tokens.
- Handles OAuth errors, timeouts, rate limits, and invalid responses.
- Does not log tokens or client secrets.
- Does not permit requests when tokens cannot be verified.

**CI environment**

- Does not use production credentials or data.
- Binds the mock to loopback or an isolated test network.
- Uses dynamic ports and readiness checks.
- Isolates state during parallel execution.
- Collects logs safely and stops all processes/containers after tests.
- Includes a set of contract tests or tests against a real authorization server for critical capabilities.

## 18. Conclusion

A mock authorization server is a test component at the OAuth 2.0/OIDC boundary, allowing applications to execute real HTTP flows with controllable responses and errors. A useful mock must simulate the exact endpoints the application uses, maintain consistency across discovery, issuer, JWKS, and JWTs, manage authorization code/refresh token/revocation state where needed, and support fault scenarios.

The value of integration testing comes from the application still performing its own verification of signatures, issuer, audience, expiration, scope, and token status. The mock merely acts as the simulated authorization server on the peer side. Combining mocks with contract tests and targeted tests against a real implementation uncovers both application bugs and provider integration discrepancies.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization endpoint, token endpoint, grants, and error responses.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token usage and resource error handling.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JSON Web Key and JWKS formats.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): PKCE mechanism for the Authorization Code Flow.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint and `active` attribute.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery metadata for OAuth authorization servers.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging subject/actor tokens for a new token.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): authentication requests, ID tokens, nonce, and UserInfo.
