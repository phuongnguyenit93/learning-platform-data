# Testing the Authorization Code Flow

## 1. Context and Purpose

The OAuth 2.0 Authorization Code Flow enables an application to obtain an access token via a short-lived authorization code. The browser is redirected to the authorization server for the user to log in and grant consent; the application then receives the code at its redirect URI and exchanges it for tokens at the token endpoint. With OpenID Connect (OIDC), this flow can also return an ID token so the client can verify the authentication result.

A login flow that works in development does not prove it is secure. Bugs can appear at multiple boundaries: the application builds wrong redirect parameters, fails to bind the callback to the browser session, omits `state`, skips PKCE, exchanges codes multiple times, accepts ID tokens with wrong issuer/audience/nonce, or leaks codes and tokens into logs.

In **Security Token Security Fundamentals**, this testing guide connects the token lifecycle with real OAuth 2.0/OIDC behavior: authorization requests, code issuance, code exchange, token validation, and API calls. Learners need to understand that the Authorization Code Flow is a multi-step protocol; tests that merely call a controller with a mocked principal do not verify the full protocol.

After this lesson, you will be able to:

- Describe the roles of the browser, OAuth client, authorization server, and resource server in the Authorization Code Flow.
- Verify `response_type`, `client_id`, `redirect_uri`, `scope`, `state`, `nonce`, and PKCE parameters.
- Verify callbacks, token exchange, single-use semantics, and expiration of authorization codes.
- Test OIDC ID tokens, access tokens, issuer, audience, nonce, signatures, and scopes.
- Design negative tests for CSRF, code injection, code replay, wrong redirect URIs, wrong PKCE, and invalid tokens.
- Choose the appropriate level among unit, integration, contract, and browser end-to-end tests.

## 2. Components and Trust Boundaries

A typical system has four roles:

| Component | Responsibility | Data to Protect |
| --- | --- | --- |
| **User-Agent / browser** | Navigates the user to the authorization server and back to the client callback. | Session cookies, login data, authorization code during redirects. |
| **OAuth client** | Builds authorization requests, stores transaction state, receives callbacks, and exchanges codes for tokens. | `state`, `nonce`, PKCE verifier, client credentials, access/refresh tokens. |
| **Authorization server (AS)** | Authenticates the user, handles consent, issues codes and tokens. | Login sessions, grants, codes, signing keys, and client data. |
| **Resource server (RS)** | Receives access tokens and enforces API access permissions. | API data, audience, scope, tenant, and policy. |

Overall flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant C as OAuth Client
    participant A as Authorization Server
    participant R as Resource Server
    U->>B: Start login
    B->>C: GET /login or /oauth2/authorization/oidc
    C->>C: Generate state, nonce, code_verifier
    C->>B: Redirect to authorization endpoint
    B->>A: Authorization request + PKCE challenge
    A->>U: Login / consent
    U->>A: Authenticate and approve
    A->>B: Redirect callback with code + state
    B->>C: GET redirect_uri?code=...&state=...
    C->>C: Check state and transaction session
    C->>A: POST token endpoint + code_verifier
    A->>C: ID token / access token (and refresh token if applicable)
    C->>C: Verify tokens and nonce
    C->>R: API request with access token
    R->>R: Verify access token and permissions
    R-->>C: API response
```

The authorization server and resource server may be separate services or part of the same platform. Regardless of deployment, tests must distinguish **user authentication at the client** from **resource access authorization at the resource server**.

## 3. Parameters That Must Be Verified

### 3.1. Authorization Request

The client redirects the browser to the authorization endpoint with a request containing these key parameters:

| Parameter | Purpose | What to Verify in Tests |
| --- | --- | --- |
| `response_type=code` | Requests an authorization code. | Client uses the flow's proper response type. |
| `client_id` | Identifies the registered OAuth client. | Value matches the active registration. |
| `redirect_uri` | Destination where the AS is permitted to return results. | Matches the registered URI and client callback exactly. |
| `scope` | Permissions requested by the client. | Includes `openid` when performing OIDC; API scopes requested only as needed. |
| `state` | Correlates request and callback, defending against forged callbacks/CSRF. | Unguessable value bound to the session/transaction and validated on callback. |
| `nonce` | Binds the ID token to the OIDC login request. | Random value sent and checked against the ID token's `nonce` claim. |
| `code_challenge` | PKCE challenge derived from the verifier. | Uses `S256` method; challenge is computed accurately from the secret verifier. |
| `code_challenge_method=S256` | Selects SHA-256 for PKCE. | Does not downgrade to `plain` when the client supports S256. |

`state`, `nonce`, and PKCE address related problems without substituting for one another. `state` lets the client identify which transaction a callback belongs to; `nonce` protects the link between the authorization request and ID token in OIDC; PKCE binds the code to the client holding `code_verifier`. Tests should verify each mechanism individually.

### 3.2. PKCE: Challenge and Verifier

The client generates a random `code_verifier` using a cryptographic random generator. Per RFC 7636, the verifier is 43–128 characters from the unreserved character set. For S256, the formula is:

\[
\text{code\_challenge} = \text{BASE64URL\_NOPAD}(\text{SHA256}(\text{ASCII}(\text{code\_verifier})))
\]

The verifier stays on the client until code exchange; only the challenge is sent in the authorization request. During the token request, the client sends the verifier. The authorization server recomputes the challenge and issues tokens only if the two values match.

Illustrative Java example computing the challenge:

```java
static String s256Challenge(String verifier) throws Exception {
    byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(verifier.getBytes(StandardCharsets.US_ASCII));
    return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
}
```

Tests should verify that the challenge is derived from the exact verifier, uses unpadded Base64URL, and never sends the verifier in the authorization URL. Never log the verifier or send it to telemetry. For confidential web client applications, client authentication at the token endpoint must still be tested; PKCE is an additional defense layer and does not make client secrets redundant in every model.

### 3.3. Token Request

After a valid callback, the client sends a token request over a back-channel HTTPS connection. The request typically contains:

```http
POST /token HTTP/1.1
Host: authorization.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication-if-required>

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&code_verifier=<original-verifier>
```

Items to verify:

- `grant_type` must be `authorization_code`.
- `code` is the code received from the callback being processed.
- `redirect_uri` matches the URI used in the authorization request as required by the server.
- `code_verifier` is the original verifier matching `code_challenge`.
- Confidential clients authenticate using their registered method, e.g., `client_secret_basic` or `private_key_jwt`; secrets are not sent in the URL.
- The client handles error responses such as `invalid_grant` or `invalid_client` safely without exposing tokens/codes on error pages.

## 4. Setting Up the Integration Test Environment

A valuable integration test must run the real client through the core protocol components. You can use a dedicated test authorization server, a contract-compliant mock server, or an ephemeral AS started for tests. Each option carries a different confidence level.

| Model | When Appropriate | Limitations |
| --- | --- | --- |
| **Mock token/authorization endpoints** | Testing that the client builds requests properly and handles callbacks and errors per contract. | Does not prove real AS behavior. The mock must strictly validate requests instead of always returning success tokens. |
| **Ephemeral authorization server** | Testing the protocol from browser redirect to code exchange, PKCE, and token validation. | Requires managing configuration, key fixtures, user data, and startup time. |
| **Provider sandbox** | Testing compatibility with a real provider. | Can depend on network, rate limits, sandbox data, and external config changes. |
| **Browser end-to-end** | Testing cookies, redirects, login/consent pages, and browser behavior. | Slower and harder to diagnose than HTTP-level tests; keep to critical scenarios. |

Recommended test setup:

1. Start the OAuth client with dedicated test configuration, a fixed callback URL, and test-only client registration.
2. Start the test AS or mock server on loopback; create dedicated users and clients for each suite.
3. For OIDC, serve discovery metadata and JWKS containing the public key matching the test private key used to sign ID tokens.
4. Use a test HTTP client/browser with a cookie jar to preserve the session between initiation and callback.
5. Capture requests to the authorization and token endpoints to assert parameters, headers, and bodies; scrub secrets from logs.
6. Clean up users, sessions, codes, grants, and key fixtures after tests; never call a production authorization server.

If using a mock server, the mock token endpoint must verify the code, redirect URI, client authentication, and PKCE verifier before returning tokens. A mock that blindly returns HTTP 200 with a static token skips most of the flow's critical security conditions.

## 5. Testing the Happy Path End to End

The happy path must prove that the client completes the entire chain and establishes a login session only after both the callback and tokens are valid.

### Step 1 — Initiate Login

Invoke the client's login initiation endpoint, e.g., `/oauth2/authorization/oidc` in a Spring Security OAuth2 Client configuration. Verify the response redirects to the authorization endpoint of the right issuer.

Assert the following:

- `response_type=code` and `client_id` are correct.
- `redirect_uri` matches the registered callback.
- `scope` includes `openid` when testing OIDC.
- `state` is present, unguessable, and stored in the corresponding session/transaction.
- `nonce` is present in the OIDC request and stored for later comparison.
- `code_challenge` matches the generated verifier; `code_challenge_method=S256`.
- No `code_verifier`, client secret, or access token appears in the redirect URL.

Do not assert hardcoded random values. Check format, length, uniqueness across requests, and the mathematical relationship between the challenge and the verifier held by the test harness.

### Step 2 — Handle Login and Consent at the AS

On the test server, authenticate the test user and approve the requested scopes. The AS redirects back to the callback with the authorization code and matching `state`. With the query response mode, code and state appear in the redirect URI's query string.

Assert:

- The AS redirects only to a registered URI.
- The callback includes a non-empty code and the exact `state` from the pending request.
- The code is short-lived and bound to the client, redirect URI, user/grant, and PKCE challenge per AS configuration.
- The code is not sent in a fragment or redirected to an unregistered callback.

### Step 3 — Client Validates Callback

The client must locate the pending login transaction in the right session/browser context, compare `state`, and consume the transaction state in a replay-resistant way. Callbacks without a matching transaction must be rejected.

Do not inspect only the HTTP response. Verify that the client has not created an authenticated session, issued a login cookie, or invoked business services if `state` is invalid.

### Step 4 — Exchange Code for Tokens

The client sends a back-channel POST to the right token endpoint. Tests capture the request and verify:

- The submitted code matches the code just received in the callback.
- `code_verifier` matches the challenge from the authorization request.
- `redirect_uri` is consistent.
- Confidential clients send their configured client authentication method.
- Requests use HTTPS in deployed environments; loopback tests may use HTTP within test environment constraints.
- Token requests are never sent via browser redirects or query strings.

The test AS verifies the code and verifier and returns the token response. The client must not treat any arbitrary HTTP 200 as success if the body lacks required fields or contains invalid tokens.

### Step 5 — Verify the OIDC ID Token

If scope includes `openid`, the client validates the ID token per OIDC Core and the trusted issuer configuration. Typical required checks include:

- Valid signature using an allowed algorithm and key belonging to the configured issuer/trusted JWKS.
- `iss` matches the expected issuer.
- `aud` contains `client_id`; if multiple audiences exist, check `azp` per applicable OIDC rules.
- `exp` has not expired and `iat` complies with time policies; check `auth_time` when the request used `max_age`.
- `nonce` in the ID token matches the authorization request's nonce.
- Additional checks for the active profile/flow, such as `at_hash` where required.

Never use an ID token as a bearer token to call APIs. ID tokens inform the client of user authentication; the resource server must receive an access token with the appropriate audience and permissions.

### Step 6 — Call the Resource Server

The client calls the API using the access token. The resource server validates the token according to the issued token type, issuer, audience, expiration, scope/role, and tenant/resource policy. Happy-path tests confirm valid requests are allowed while invalid access tokens cause no side effects.

## 6. Java Test Structure Example

The snippet below illustrates how to structure a test harness with a browser session, real client, and simulated authorization server. Helper names represent hypothetical test fixture APIs; map them to MockWebServer, WireMock, a test AS, or the browser library chosen by your project.

```java
@Test
void completesAuthorizationCodeFlowWithPkceAndOidcNonce() {
    TestBrowser browser = testBrowser.withCookieJar();

    HttpResponse start = browser.get(clientBaseUrl + "/oauth2/authorization/oidc");
    assertEquals(302, start.statusCode());

    URI authorizationUri = URI.create(start.header("Location"));
    AuthorizationRequest request = AuthorizationRequest.parse(authorizationUri);

    assertEquals("code", request.responseType());
    assertEquals("web-client", request.clientId());
    assertEquals(callbackUri, request.redirectUri());
    assertTrue(request.scopes().contains("openid"));
    assertEquals("S256", request.codeChallengeMethod());
    assertEquals(s256Challenge(testTransactions.verifierFor(browser)),
            request.codeChallenge());

    AuthorizationResult result = testAuthorizationServer
            .loginAs("alice")
            .approve(request)
            .redirectResult();

    HttpResponse callback = browser.follow(result.redirectUri());
    assertTrue(callback.isSuccessfulLoginRedirect());

    TokenRequest tokenRequest = testAuthorizationServer.lastTokenRequest();
    assertEquals(result.code(), tokenRequest.code());
    assertEquals(testTransactions.verifierFor(browser), tokenRequest.codeVerifier());
    assertEquals(callbackUri, tokenRequest.redirectUri());

    assertTrue(clientSession(browser).isAuthenticatedAs("alice"));
    assertTrue(resourceApi.callAs(browser).isAuthorized());
}
```

The test harness must be able to observe the generated verifier without reading production data. You can supply a test-only `OAuth2AuthorizationRequestResolver` or repository replacement to record fixtures in test memory; never add debug endpoints or log verifiers in the production application.

In Spring Security, `oauth2Login()` in MockMvc test support usually pre-populates an `OAuth2AuthenticationToken` or authenticated principal. It is useful for testing controllers, role mapping, and post-login authorization rules. It **does not execute** browser redirects, state correlation, PKCE exchange, or ID token validation like a real Authorization Code Flow. Add HTTP/browser tests that traverse the real filter chain and client registration.

## 7. Negative Tests and Attack Scenarios

Negative tests must prove requests are rejected right at the protocol boundary without establishing login sessions or business side effects.

| ID | Scenario | How to Reproduce | Expected Outcome |
| --- | --- | --- | --- |
| ACF-01 | `state` mismatch | Alter `state` in callback. | Callback rejected; no login. |
| ACF-02 | Missing `state` | Omit `state` when client requested state. | Rejected per policy; no session created. |
| ACF-03 | Callback from another browser/session | Use session A's code/state in session B. | Cross-session transaction rejected. |
| ACF-04 | Callback replay | Resend the same callback after the transaction was consumed. | Rejected; no second session created. |
| ACF-05 | Reused code | Resend the same authorization code to the token endpoint. | AS returns `invalid_grant`; no second token issued. |
| ACF-06 | Expired code | Wait or configure code expiration on the test server. | Token exchange rejected. |
| ACF-07 | Code from another client | Use code issued to client A in client B. | Rejected. |
| ACF-08 | Wrong redirect URI | Change redirect URI in token request. | Rejected with `invalid_grant` or equivalent protocol error. |
| ACF-09 | Wrong PKCE verifier | Send verifier not matching the challenge. | AS rejects token exchange. |
| ACF-10 | Missing PKCE | Omit verifier for a challenge-bound code. | AS rejects. |
| ACF-11 | PKCE downgrade | Use `plain` or omit challenge violating client/AS policy. | Rejected per configuration requiring S256. |
| ACF-12 | Wrong client authentication | Use invalid secret or assertion. | Token endpoint errors; no token issued. |
| ACF-13 | Wrong nonce | ID token carries nonce differing from authorization request. | Client rejects login. |
| ACF-14 | Wrong ID token issuer/audience | Different issuer or audience lacking client ID. | Client rejects ID token. |
| ACF-15 | Invalid ID token signature | Sign with key outside trusted JWKS or tamper signature. | Client rejects. |
| ACF-16 | Expired ID token | Set `exp` in the past. | Client rejects. |
| ACF-17 | Authorization denied | AS returns `error=access_denied` with state. | Client handles error safely; no login session created. |
| ACF-18 | Error response wrong state | AS returns error with mismatched state. | Client rejects callback. |
| ACF-19 | Unregistered redirect URI | Request arbitrary host/path. | AS refuses to redirect to arbitrary URI. |
| ACF-20 | Malformed token response | Body lacks access token or has wrong format. | Client creates no authenticated session. |
| ACF-21 | API token wrong audience/scope | Use access token meant for another API or missing scope. | Resource server rejects. |
| ACF-22 | ID token used to call API | Send ID token in Authorization header. | Resource server rejects if not a valid access token for the API. |

### 7.1. CSRF, Login CSRF, and Mix-Up

A callback is valid only when it matches a login transaction initiated by the client itself. `state` tests must verify both the value and its binding to the browser session. Comparing `state` solely against a global value or accepting arbitrary states defeats anti-forgery protection.

PKCE with S256 is a key defense against authorization code injection and can help mitigate CSRF when implemented properly. Clients still need explicit state and session correlation management, especially when `state` stores return URLs or application data. Never place an arbitrary URL in `state` and redirect without allowlist validation.

For clients supporting multiple authorization servers/issuers, test authorization server mix-up. The client must know which issuer a transaction belongs to, send the code to that exact issuer's token endpoint, and verify the issuer of the response/token. Do not let a callback from issuer B trick the client into sending the code to issuer A's token endpoint.

### 7.2. Open Redirects and Code/Token Leakage

Test that:

- `redirect_uri` is matched against registered URIs; wildcard hosts or arbitrary user-supplied URIs are rejected.
- Application parameters like `returnUrl`/`continue` redirect only to allowed destinations.
- Authorization codes are not written to access logs, analytics, error trackers, or unintended referrers.
- The token endpoint is called only via back-channel; access tokens and refresh tokens never appear in URLs.
- Callback pages do not load unnecessary third-party assets before processing and stripping codes from URLs.
- Logs record only correlation IDs, issuer, client ID, and safe error codes; never raw codes, tokens, verifiers, nonces, or client secrets.

## 8. Testing Cookies, Sessions, and Browsers

The Authorization Code Flow typically traverses multiple redirects. Browser tests must therefore confirm that cookies and sessions remain protected across redirects.

| Control | What to Verify |
| --- | --- |
| `Secure` cookie | Session cookies are sent only over HTTPS in deployed environments. |
| `HttpOnly` cookie | Client-side JavaScript cannot read sensitive session cookies. |
| `SameSite` | Configured appropriately for cross-site callbacks; test real browsers with the active response mode. |
| Session fixation | Session ID is rotated or suitably protected after successful authentication. |
| Session correlation | Callbacks complete only within the browser/session that initiated the transaction. |
| Application CSRF | State-changing operations after login still enforce CSRF protection; OAuth state does not replace all app CSRF tokens. |
| Logout | Clears client session/cookies per policy; distinguishes local logout from end-session at the OP when using OIDC. |

Do not infer that `SameSite` works correctly from cookie unit tests alone. Use browser automation to test cookie behavior across cross-site redirects, especially across multiple domains or behind a reverse proxy.

## 9. Testing Token Responses and Lifecycle Management

Token responses must be verified for both structure and semantics:

- `access_token` must be present, non-empty, and carry an appropriate `token_type`, usually `Bearer` for bearer-token APIs.
- `expires_in` is parsed with the right type and is never treated as infinite when missing or invalid.
- `scope` in the response may differ from the requested scope per granted permissions; the client must not assume all requested scopes were granted.
- `refresh_token` is processed only when issued by the authorization server, stored according to the client model, and never sent to resource servers.
- ID tokens are processed only during OIDC flows and must undergo full validation.
- Token responses are not publicly cached or exposed to browsers if the architecture keeps tokens server-side.

If the application supports refresh tokens, also test rotation, reuse detection, and revocation per AS policy. Refresh tokens do not appear in every initial authorization code exchange response; tests must reflect actual grant configuration and permissions.

Resource servers must validate access tokens independently. For JWT access tokens, verify signature, issuer, audience, expiration, token type, and scope. For opaque tokens, call introspection on a trusted authorization server and verify `active` and relevant metadata. Never accept an ID token in place of an access token merely because both appear in the same token response.

## 10. Layered Testing Strategy

A real browser is not needed for every case. Splitting tests by responsibility keeps the suite fast while covering the right boundaries:

| Layer | Scope | Examples |
| --- | --- | --- |
| Unit | State/nonce/verifier generators, PKCE S256, callback parsing, parameter checks. | Random verifier, valid challenge, state mismatch rejected. |
| Client integration | OAuth client + HTTP mock AS + session store. | Redirect requests, token requests, `invalid_grant` errors, malformed token responses. |
| Authorization server integration | Test AS + client registration + users/grants. | One-time code, expiry, client binding, redirect URI, and PKCE. |
| OIDC integration | Discovery/JWKS + ID tokens signed with fixture keys. | Issuer, audience, nonce, signature, `exp`, `azp`. |
| Resource server integration | API receiving real access tokens from test AS. | Audience, scope, token type, tenant policy, and 401/403. |
| Browser end-to-end | Real browser or automation. | Cookies, redirects, login/consent, callbacks, session fixation, and logout. |
| Contract/provider test | Matching requests/responses with protocol or provider. | Token endpoint parameters, error responses, discovery metadata, and JWKS. |

In Spring Security, you can use MockMvc and OAuth2 test helpers to test authorization rules after authentication is constructed. To test the Authorization Code Flow itself, send requests to the login entry point, follow redirects to the test AS, return to the callback, and let the client execute real token exchange. If mocking `OAuth2AuthorizedClientService` or `JwtDecoder`, explicitly document what the test omits.

## 11. Failure Diagnostics and Safe Observability

A failed flow can indicate either misconfiguration or a security control working as intended. Categorizing failures by step prevents wrong fixes:

| Symptom | Where to Check |
| --- | --- |
| Does not redirect to AS | Login entry point, client registration, issuer metadata, and redirect resolver. |
| AS reports `invalid_request` | Missing/invalid `response_type`, `client_id`, `redirect_uri`, scope, or PKCE parameter. |
| Callback reports state mismatch | Session cookie, cookie domain/SameSite, session store, multiple tabs, or callback replay. |
| Token endpoint reports `invalid_grant` | Expired/used code, mismatched redirect URI, client binding, or wrong PKCE verifier. |
| Token endpoint reports `invalid_client` | Client authentication method, credentials, clock, or registration. |
| ID token rejected | Discovery issuer, JWKS/kid, signature, audience, nonce, timestamps, or OIDC profile. |
| Login succeeds but API returns 401 | Access token wrong issuer/audience/type, expired, or resource server does not trust key. |
| API returns 403 | Insufficient scope, role, tenant membership, or resource policy. |

Logs should carry a correlation ID across steps and record reason codes such as `STATE_MISMATCH`, `PKCE_VERIFICATION_FAILED`, `CODE_REPLAY`, `ID_TOKEN_INVALID`, or `TOKEN_AUDIENCE_INVALID`. Never log raw authorization codes, access tokens, refresh tokens, ID tokens, `code_verifier`, nonces, or client secrets. When investigating, use `kid`, configured issuer, timestamps, and safe transaction IDs.

## 12. Completion Checklist

- [ ] Authorization request uses `response_type=code` with the right client ID, redirect URI, and scope.
- [ ] Client generates `state`, OIDC `nonce`, and PKCE verifier from a cryptographic random source.
- [ ] PKCE uses S256; verifier never appears in front-channel URLs or logs.
- [ ] Callbacks are accepted only within the matching session/transaction, and `state` is validated.
- [ ] Code is exchanged at the token endpoint via back-channel POST with the right redirect URI and client authentication.
- [ ] AS rejects expired codes, used codes, wrong-client codes, wrong redirect URIs, and wrong verifiers.
- [ ] OIDC ID tokens have signature, issuer, audience, expiration, and nonce verified.
- [ ] Access tokens are verified by the resource server for audience, scope, expiration, and tenant/resource policy.
- [ ] Tests cover error responses, callback replay, login CSRF, issuer mix-up, and open redirects.
- [ ] Browser tests verify cookies, session fixation, callbacks, and that URLs do not leak codes/tokens.
- [ ] Positive and negative tests exist; mocks do not mask the protocol parts tests claim to verify.
- [ ] No production accounts, secrets, codes, or tokens appear in tests or logs.

**Key Takeaway:** The Authorization Code Flow completes securely only when the client proves the callback belongs to the right transaction, the code is exchanged by the right client with the matching PKCE verifier, the ID token (when using OIDC) is validated, and the access token is checked by the resource server for both audience and API permissions.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code Grant, authorization endpoint, token endpoint, and error responses.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge`, and the S256 method.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security recommendations, including PKCE, redirect URIs, and authorization flow attack defenses.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC Authorization Code Flow, ID tokens, nonce, and validation.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): OpenID Provider discovery metadata and endpoints.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery metadata for OAuth 2.0 authorization servers.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending access tokens to resource servers and bearer token errors.
- [Spring Security — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): configuring and integrating OAuth2 Client in Spring Security.
