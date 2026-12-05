# Defining Testing Boundaries Between Client, Authorization Server, and Resource Server

## Learning Objectives

In a real-world OAuth2 system, logging in and calling APIs typically span multiple components. The OAuth2 client redirects the user or obtains tokens, the authorization server (AS) authenticates the client/user and issues tokens, and the resource server (RS) receives the access token and decides whether to allow access to a resource.

If everything is lumped into a single test named `oauth2LoginWorks`, it is very hard to know which component has actually been verified. A test using a mock principal may prove that the application displays the user's name correctly, but it does not prove that redirects, PKCE, code exchange, token signatures, or API authorization work.

After this lesson, you will be able to:

- Distinguish the responsibilities and trust boundaries of the OAuth2 client, authorization server, and resource server.
- Determine which tests belong to the client application, which belong to the AS, and which belong to the RS.
- Test the Authorization Code flow, PKCE, client authentication, token issuance, and bearer-token validation by the appropriate owner.
- Distinguish an access token used to call APIs from an ID token used to confirm OIDC login.
- Choose between mock principals, mock tokens, HTTP stubs, an IdP test realm, and E2E tests.
- Design contract tests between components without confusing client verification with testing an external identity provider.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, focusing on verifying authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive applications.

## 1. Three Components, Three Testing Responsibilities

OAuth2 is an authorization protocol. In the Authorization Code flow, the client receives an authorization code from the authorization server, exchanges the code for tokens, and then uses the access token to call the resource server. OIDC adds a user authentication layer on top of OAuth2, typically via an ID token.

| Component | Role | Primary Testing Question |
| --- | --- | --- |
| OAuth2 client | Application that needs permission to access resources on behalf of the user or itself. | Does the client build the authorization request properly, protect the callback, exchange the code, store/refresh tokens, and send the access token correctly? |
| Authorization server (AS) | Authenticates users/clients, enforces consent and policies, and issues or rejects tokens. | Does the AS validate the client, redirect URI, grant, scope, PKCE, consent, code reuse, and token policy properly? |
| Resource server (RS) | API that receives access tokens and protects resources. | Does the RS read the bearer token, verify the token, map scopes to authorities, and enforce authorization properly? |

The three roles may reside in three independent products or be deployed within the same system. Testing boundaries still need to be kept clear by responsibility. If the application uses an external IdP, the client/RS development team typically tests the integration contract with the IdP; they cannot replace the provider's internal tests.

### 1.1. Basic Authorization Code Flow

~~~mermaid
sequenceDiagram
    participant B as Browser / User
    participant C as OAuth2 Client
    participant A as Authorization Server
    participant R as Resource Server

    B->>C: Open page requiring login
    C->>B: Redirect to /authorize (state, PKCE, scope)
    B->>A: Authorization request
    A->>B: Login / consent if needed
    B->>C: Redirect callback (code, state)
    C->>C: Verify state
    C->>A: POST /token (code, verifier, client authentication)
    A->>C: Access token (+ ID token if OIDC)
    C->>C: Store authorized client / session
    C->>R: API request + Bearer access token
    R->>R: Validate token and authorize
    R->>C: API response
~~~

The diagram shows the main steps. In real implementations, the specific redirects, sessions, client authentication, token formats, and endpoints depend on the registration and AS policy.

### 1.2. Trust Boundaries

- The browser is an untrusted environment for holding a client secret. Public clients must use PKCE; never embed a client secret in an application running in the browser or on a user's device.
- The client must protect pending authorization transactions, especially `state`; with OIDC, it must also validate `nonce` in the ID token.
- The AS is the authority that decides which client a token is issued for, with which scopes and audience.
- The RS only trusts tokens according to its policy for issuer, signature or introspection, expiration, and API audience.
- An access token is a sensitive credential. Do not put tokens in URLs, logs, screenshots, assertion messages, or CI reports.

## 2. Mapping Tests by Owner

Before writing a test, explicitly write down which component owns the behavior and what evidence needs to be collected.

| Behavior | Primary Owner | Appropriate Test |
| --- | --- | --- |
| Build authorization request, redirect URI, scope | Client | Unit/configuration + client integration |
| Generate and store state, PKCE verifier | Client | Unit + callback integration |
| Validate state at callback | Client | HTTP integration / browser flow |
| User authentication and consent | AS | AS integration with test user/realm |
| Client authentication at token endpoint | AS | AS protocol test |
| Validate redirect URI, grant type, PKCE | AS | AS negative/positive protocol test |
| Issue authorization code and token | AS | AS protocol/contract test |
| Exchange code and handle token response | Client and AS on opposite sides of the contract | Client integration with AS stub or test AS |
| Store authorized client and refresh token | Client | Client integration |
| Bearer token validation and authorization | RS | Resource server integration |
| Opaque token introspection | RS calling AS | RS integration with introspection stub/test AS |
| Scope-to-authority mapping and endpoint protection | RS | Converter unit + HTTP allow/deny |
| Cookies, session, login/logout, browser redirects | Client and AS together | E2E |

A test may touch multiple components, but it must specify which contract is being tested. For example, a client integration test calling a mocked token endpoint verifies that the client sends the right request and handles the response properly; it does not prove that the real AS issued a token under the right policy.

## 3. OAuth2 Client: Testing the Application That Initiates Authorization

An OAuth2 client can be a web application using OIDC login, a backend calling APIs on behalf of a user, or a machine-to-machine service using client credentials. These tests belong to the client side.

### 3.1. Testing Client Registration Configuration

With Spring Security, a client registration describes the client ID, client secret (if it is a confidential client), authorization URI, token URI, redirect URI, scopes, and client authentication method.

Illustrative configuration example:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          portal:
            provider: company-idp
            client-id: portal-test
            client-secret: test-only-secret
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - orders.read
        provider:
          company-idp:
            issuer-uri: https://idp.test.example
~~~

Configuration tests should verify:

- The registration ID and client ID match the environment.
- The authorization grant type and client authentication method match the client type.
- The redirect URI matches the exact URI registered at the AS.
- Scopes are minimal and necessary, without requesting excessive permissions.
- Provider metadata/issuer points to the appropriate test environment.
- The client secret is loaded from the test environment's secret store only when needed; never commit real secrets to the repository.

A test that binds properties or inspects registration beans catches misconfiguration early. It does not yet prove that the AS accepts that registration.

### 3.2. Testing the Authorization Request

When the client starts the Authorization Code flow, the request must include parameters matching the registration and policy:

- `response_type=code`.
- Correct `client_id`.
- Correct, registered `redirect_uri`.
- Correct `scope`.
- Unpredictable `state`, bound to the pending transaction and validated on callback.
- `code_challenge` and `code_challenge_method` when using PKCE.
- `nonce` in OIDC requests if required by configuration.

Client tests should verify the redirect location and parameters. Do not only assert the redirect status; parse the URI and check the exact values. Do not log raw state, nonce, or verifier values in test logs unnecessarily.

### 3.3. Testing the Callback and State

The client's callback must reject transactions with a mismatched state. Cases to include:

| Callback Scenario | Expectation |
| --- | --- |
| State matches the initiated transaction | Continue processing the code. |
| State missing | Reject the callback. |
| Wrong or expired state | Reject the callback. |
| Reused state | Do not accept as a new transaction. |
| Callback has an error from AS | Handle the error per contract, do not create an authenticated session. |
| Callback code missing or invalid | Do not establish a successful principal. |

Do not use `oauth2Login()` to claim that callback/state handling has been tested. That configurer constructs an already-succeeded OAuth2 authentication for tests. To test the real callback, run the authorization redirect and callback through the filter chain/client flow.

### 3.4. Testing Token Exchange and PKCE

After the callback, the client sends the authorization code to the token endpoint. With PKCE, the client sends the `code_verifier` corresponding to the challenge included in the authorization request. The AS verifies the verifier before issuing a token.

Client tests with an HTTP stub should verify:

- The client calls the right token endpoint.
- It sends the right grant type and authorization code.
- It sends the right redirect URI when required by the flow.
- It sends the code verifier stored for that transaction.
- It performs client authentication per the registration if it is a confidential client.
- It handles success responses, OAuth2 errors, and invalid responses.
- It does not log the access token, refresh token, or client secret.

A stub verifies the request sent by the client. A test against a real test AS verifies both sides of the contract.

### 3.5. Testing Authorized Client and Refresh Token

The client may store the access token along with the refresh token in `OAuth2AuthorizedClient` or an equivalent repository. Tests need to cover:

- The authorized client is bound to the right principal and registration.
- The access token is used for the right resource server.
- An expired token triggers a refresh according to policy.
- A successful refresh updates the stored token.
- A rejected refresh or expired refresh token leads to the appropriate login/authorization state.
- Tokens are not accidentally shared across users, tenants, or client registrations.
- Logout or revocation deletes/invalidates data according to the application's contract.

If refresh token rotation is supported by the AS, verify that the client replaces the old token with the new one and does not continue using the revoked token.

### 3.6. Testing the Client Calling APIs

When the client calls a resource server, tests must verify that the access token is sent in the `Authorization: Bearer ...` header to the right destination. Verify that tokens are not sent to untrusted hosts or endpoints outside the expected resource server.

An HTTP mock server can be used to capture requests and verify:

- HTTP method and URL.
- The Bearer header is added properly.
- The refresh token is not sent to the resource server.
- When the API returns `401`, the client handles the expired token or requires re-authentication according to policy.
- When the API returns `403`, the client does not treat it as an expired token error and enter an infinite refresh loop.

## 4. Authorization Server: Testing Where Tokens Are Issued

The authorization server owns the authorization, token, consent, metadata, JWKS, and potentially introspection/revocation endpoints. If the team develops the AS itself, it must test the logic and protocol of the AS directly. If the AS is an external service, the client/RS team tests the interaction contract with the AS via stubs or a test realm; do not claim to have tested the provider's internal logic.

### 4.1. Client Registration and Client Authentication

The AS must verify that the client is registered and uses the proper authentication method. Cases to test:

- Client ID exists and is active.
- Client secret or private key is valid for confidential clients.
- Public clients are not required to send a secret they cannot protect.
- Client authentication method is supported and matches the registration.
- Disabled clients or invalid credentials are rejected.
- A client cannot use another application's registration.

Do not put real secrets into test fixtures. Use clients/secrets dedicated exclusively to the test environment.

### 4.2. Authorization Endpoint and Consent

For the Authorization Code flow, the AS must validate:

- Valid client ID and redirect URI.
- Supported response type.
- Scopes allowed to be granted to the client and user.
- Authenticated user.
- Consent required/recorded per policy.
- State preserved when redirecting back to the client.
- Valid PKCE challenge/method per policy.
- Short-lived authorization code, bound to the corresponding client, redirect URI, and transaction.

Important negative tests:

| Input | Outcome to Verify |
| --- | --- |
| Unregistered or mismatched redirect URI | The AS does not redirect the code to that URI. |
| Unsupported response type | Return an appropriate OAuth2 error. |
| Scope exceeding client/user permissions | Reject or issue only valid scopes per published policy. |
| Malformed or missing PKCE challenge when required | Reject the authorization request. |
| User denies consent | Do not issue an authorization code with the denied permissions. |
| Disabled client | Do not issue an authorization code. |

Do not just test that the login page renders. Verify that the AS does not issue a code or token when security conditions are not met.

### 4.3. Token Endpoint and One-Time Authorization Codes

The AS must validate the authorization code at the token endpoint. Tests need to prove:

- A valid, unexpired code belonging to the right client can be exchanged for a token.
- An already-used code cannot be exchanged a second time.
- An expired code is rejected.
- A code bound to a different redirect URI/client cannot be exchanged.
- A wrong PKCE verifier is rejected.
- Wrong client authentication is rejected for confidential clients.
- Unsupported grant types are rejected.
- Scopes or audience are issued per policy, not arbitrarily expanded.

A test detecting code reuse is especially important: after a successful exchange, resend the same code and verify that the AS does not issue a second token.

### 4.4. Refresh, Revoke, and Introspection

Depending on whether the AS supports these grants/endpoints, test:

- A valid refresh token only issues access tokens with allowed scopes.
- Expired, revoked, or rotation-replaced refresh tokens are rejected.
- The token revocation endpoint authenticates the client and handles the token properly.
- Introspection only reveals token status to authorized resource servers/clients.
- Inactive tokens are not accepted by the RS.
- Metadata and JWKS publish the right issuer, key ID, and public key.

Not every AS supports the same features. The test suite must follow the protocol/profile and contract chosen by the system.

### 4.5. When the AS Is an External Service

When an application integrates with a vendor-managed IdP:

- Use a dedicated sandbox/test realm and client registration.
- Check discovery metadata, authorization endpoint, token endpoint, and JWKS.
- Use stubs for timeouts, malformed responses, key rotation, and negative cases that are hard to reproduce.
- Run a few contract smoke tests against the sandbox to confirm connectivity and configuration.
- Do not call the production environment in routine automated tests.
- Do not claim that client tests have verified the internal behavior of the AS.

## 5. Resource Server: Testing Where Access Tokens Are Consumed

The resource server is not responsible for logging users in or redirecting to the authorization endpoint. Its job is to receive the access token, verify the token per policy, and decide whether the request is allowed to access the resource.

### 5.1. JWT Access Tokens

With JWTs, the RS must verify the conditions matching its configuration:

- Signature with a trusted key and accepted algorithm.
- Correct issuer (`iss`).
- Valid expiration (`exp`) and not-before (`nbf`).
- Audience (`aud`) contains this API/resource server if required by policy.
- Scope/role claims are mapped to authorities properly.
- The token is not misused for the wrong purpose or wrong type.

A mock `jwt()` test in MockMvc can verify authorization with a pre-built JWT. It does not invoke the decoder, verify the signature, check JWKS, or prove that issuer/audience validators are active.

To test real validation, send a signed bearer token in the header and let the RS's `JwtDecoder` process it. Use a dedicated test key to generate valid tokens as well as tokens with invalid signatures/claims.

### 5.2. Opaque Access Tokens

With opaque tokens, the RS calls `OpaqueTokenIntrospector` against the introspection endpoint. Distinguish between:

- `opaqueToken()`: builds an authenticated principal to test downstream authorization.
- Introspection stub: runs the RS's real HTTP introspector and verifies the request/response.
- AS test realm: tests integration with the real provider in a test environment.

Introspection must check active/inactive token status, scope, subject, audience/expiry if returned by the provider, and client authentication. If the endpoint errors or times out, the RS must handle it according to the chosen fail-safe policy.

### 5.3. Post-Authentication Authorization

After the token is verified, the RS must still enforce scopes/roles and resource policies:

- `orders.read` only reads orders within the permitted range.
- `orders.approve` only approves pending orders.
- Tenant/ownership must be checked against real data.
- Valid users lacking authorities typically receive `403 Forbidden`.
- Missing, invalidly signed, expired, or untrusted tokens typically receive `401 Unauthorized`.

Verify the response body, headers, returned data, and side effects. Rejected requests must not alter business state or call downstream services without authorization.

## 6. Using Spring Security Test at the Right Boundaries

The helpers in `spring-security-test` are very useful, but each helper produces a different kind of evidence.

| Helper / Mechanism | Component Typically Tested | What It Does Not Prove on Its Own |
| --- | --- | --- |
| `@WithMockUser` | Method security or application logic with a mocked user. | Password login, token issuance, OAuth2/OIDC protocol. |
| MockMvc `user()` | URL authorization with a mocked principal. | Real user store or authentication provider. |
| MockMvc `jwt()` | Authorization after a JWT principal has already been built. | JWT signature, decoder, issuer/JWKS. |
| WebTestClient `mockJwt()` | Reactive authorization with a mocked JWT. | Reactive decoder verifying the bearer token. |
| MockMvc `opaqueToken()` | Authorization with a mocked opaque principal. | Real HTTP introspection. |
| `oauth2Login()` / `oidcLogin()` | Application logic after an OAuth2/OIDC principal has logged in. | Redirects, callback, state, nonce, code exchange, or ID token signature. |
| `oauth2Client()` / corresponding client configurer | Sets up an authorized client for downstream test processing. | That the real token endpoint issued a token or that the refresh protocol ran properly. |
| Bearer header + real decoder/introspector | Access token validation at the RS. | That an external AS issues tokens under the right policy if only local keys/stubs are used. |

### 6.1. Testing Post-OIDC-Login Logic with a Mock

Example controller reading claims from an OIDC principal:

~~~java
@GetMapping("/profile")
String profile(@AuthenticationPrincipal OidcUser user) {
    return user.getFullName();
}
~~~

You can use `oidcLogin()` to test controller/service processing of claims and authorities:

~~~java
mvc.perform(get("/profile")
        .with(oidcLogin().idToken(token -> token
            .claim("sub", "user-42")
            .claim("name", "Mai Nguyen"))))
    .andExpect(status().isOk())
    .andExpect(content().string("Mai Nguyen"));
~~~

This test verifies the logic after the OIDC principal already exists. It does not verify the ID token signature or execute the Authorization Code flow.

### 6.2. Testing a Resource Server with a Mock JWT and a Real Bearer Token

Fast authorization test:

~~~java
mvc.perform(get("/api/orders")
        .with(jwt().jwt(token -> token
            .subject("user-42")
            .claim("scope", "orders.read"))))
    .andExpect(status().isOk());
~~~

Real decoder test:

~~~java
mvc.perform(get("/api/orders")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + signedToken))
    .andExpect(status().isOk());
~~~

The two tests answer two different questions. The first isolates authorization; the second passes through the bearer-token filter and the decoder configured in the application.

## 7. Contract Testing Across Boundaries

A good contract test defines the requests and responses exchanged by two components, rather than assuming the entire implementation of the other side.

### 7.1. Client ↔ Authorization Server

The contract needs to cover:

- Authorization URI and query parameters.
- Redirect URI and callback.
- Token endpoint, grant type, and client authentication.
- PKCE verifier/challenge.
- Token response, token type, expiry, and scope.
- OAuth2 error responses such as `invalid_request`, `invalid_client`, `invalid_grant`, `invalid_scope`, or `unauthorized_client`.
- Refresh/revoke if used by the application.

Client tests with a stub prove that the client complies with the simulated contract. A smoke test against the AS sandbox proves that the current configuration and connectivity are compatible at a basic level.

### 7.2. Resource Server ↔ Authorization Server

For JWTs:

- The RS fetches JWKS from the configured endpoint.
- The corresponding key ID and public key can verify the token.
- Issuer and audience match policy.
- The RS handles key rotation and JWKS fetch failures per configuration.

For opaque tokens:

- The RS calls the right introspection endpoint.
- Sends client authentication per configuration.
- Sends the token in the request per specification.
- Handles `active=true` and `active=false`.
- Handles timeouts, HTTP errors, and invalid responses per policy.

### 7.3. Client ↔ Resource Server

The contract needs to verify:

- The client sends an access token with the right audience/resource.
- Does not send an ID token instead of an access token.
- The RS returns 401 when the access token is invalid.
- The RS returns 403 when the token is valid but lacks permissions.
- The client handles 401 and 403 differently.
- Error responses do not cause the client to loop refreshes infinitely or leak tokens.

## 8. OIDC: ID Token and Access Token Have Different Purposes

OIDC extends OAuth2 so the client can verify that the user has logged in. The two tokens that commonly appear in the flow serve different purposes:

| Token | Recipient / Consumer | Purpose |
| --- | --- | --- |
| ID token | OAuth2/OIDC client | Authentication assertions about the login event and subject, with audience aimed at the client. |
| Access token | Resource server | Grants API access permission per audience/scope/resource policy. |
| Refresh token | OAuth2 client sent to the token endpoint | Requests a new access token per policy; not sent to APIs. |

The client must validate ID token claims per OIDC, including issuer, audience, expiration, and nonce when used in the request. The RS must verify the access token per the API's policy.

Do not use an ID token as a bearer token for an API just because it is also a JWT. The audience of an ID token is typically the client, whereas the API needs an access token intended for the resource server. Tests must catch cases where the client mistakenly sends an ID token or the RS accepts a token with the wrong audience.

## 9. Choosing a Strategy by Flow Type

| Flow | Client Needs to Test | AS Needs to Test | RS Needs to Test |
| --- | --- | --- | --- |
| Authorization Code + PKCE | Redirect, state, verifier, callback, code exchange, session. | Redirect URI, challenge, one-time code, token issuance. | Access token validation and scope authorization. |
| Authorization Code confidential client | Client authentication and callback/code exchange. | Client credentials, redirect URI, grant, and scope. | Same as above. |
| Client Credentials | Client obtains token using client identity, cache/refresh if policy includes it. | Client authentication, allowed grant/scope/audience. | Client-only token and corresponding API permissions. |
| Refresh Token | Client refreshes, updates token, handles invalid_grant. | Rotation, expiry, revoke, and client binding. | New access token is validated per policy. |
| OIDC login | State, nonce, ID token, session/logout. | Authentication, consent, ID token claims/signature. | RS still checks the access token; does not substitute the ID token. |
| Opaque access token | Client uses token properly. | Introspection/revocation state. | Calls introspection and enforces scopes/authorities. |

Not every flow involves all three components in the same product. For instance, client credentials has no interactive user or browser redirect; tests do not need to assume a login UI.

## 10. Safe Test Environments and Data

OAuth2/OIDC tests often use credentials and tokens capable of accessing resources. Manage fixtures like secrets:

- Use client registrations, accounts, key pairs, and tokens dedicated solely to testing.
- Do not use real user accounts or production secrets.
- Do not commit client secrets, private keys, refresh tokens, or access tokens.
- Do not log Authorization headers, codes, verifiers, states, nonces, or full token responses.
- Isolate redirect URIs and callback hosts in tests.
- Clean up sessions, cookies, authorized clients, and test users after tests.
- Limit scopes to the minimum required.
- When using a sandbox, ensure all data and resources are test data.

For tokens generated in tests, set controlled lifetimes or use an appropriate clock/fixture to avoid flaky tests caused by tokens expiring mid-run.

## 11. Test-Level Selection Matrix

| Question | Appropriate Level | Evidence |
| --- | --- | --- |
| Are client properties right? | Unit/configuration | Registration, scopes, redirect URI, provider metadata. |
| Does the client build the authorization request right? | Client integration | Redirect URI and query parameters. |
| Does the callback validate state? | Client HTTP/protocol integration | Matching state is processed; wrong state is rejected. |
| Does the AS reject invalid redirect URIs? | AS protocol test | No authorization code issued to unregistered URIs. |
| Does the AS reject wrong PKCE verifiers? | AS token endpoint test | `invalid_grant` or equivalent error; no token issued. |
| Does the RS verify JWT signatures? | RS integration | Bearer token signed by an untrusted key gets 401. |
| Does the RS call introspection? | RS integration with stub/test AS | HTTP request and active/inactive handling. |
| Does the API check scope/tenant? | HTTP authorization test | Allow/deny pairs and side-effect assertions. |
| Do login/logout/sessions work in the browser? | E2E | Redirects, cookies, session, logout, and post-login access. |

## 12. Common Mistakes When Confusing Boundaries

### 12.1. Using oauth2Login() to Conclude the Code Flow Succeeded

`oauth2Login()` constructs a logged-in principal for tests. It does not redirect to the AS, exchange an authorization code, or verify state/nonce. Use it for post-login logic; add protocol tests when you need to verify the flow.

### 12.2. Using jwt() to Conclude JWT Signatures Are Valid

Mock JWTs bypass the decoder. Send a signed bearer token through the filter chain to test the decoder, validators, and JWKS.

### 12.3. Testing the Client with a Mock Authorized Client and Concluding the AS Issued a Token

A mock authorized client helps verify token-usage logic on the client side. It does not call the token endpoint. Use a stub or a real test AS to test code exchange and refresh.

### 12.4. Testing the RS with Mocked Tokens and Concluding AS Policies Are Right

Testing the RS with a test key proves that the RS trusts and verifies tokens per its configuration. It does not prove that the real AS only grants the right scopes or handles consent properly. You need AS protocol tests or contract tests against a test realm.

### 12.5. Using an ID Token to Call an API

An ID token confirms login details for the client. An API requires an access token intended for the corresponding audience/resource. Tests should include a case rejecting an ID token if its audience/issuer/policy does not match the RS.

### 12.6. Collapsing Every Error into 401

A valid token lacking a scope is typically an authorization error and may return 403. A missing or invalid token is typically 401. The client needs to handle the two cases differently per the API contract.

### 12.7. Running Only Sandbox Tests

A sandbox verifies compatibility with the current provider, but may not reproduce timeouts, key rotation, malformed responses, or rare errors. Use stubs to test error branches in a controlled way, and add sandbox smoke tests for real configuration.

## 13. Comprehensive Practice Exercise

Suppose a Spring Security portal uses OIDC to log in, calls the orders API using an access token, and the orders API is a resource server.

1. **Client unit/config:** verify registration, issuer, redirect URI, scopes, and client authentication method.
2. **Client protocol:** verify the authorization request has appropriate state, PKCE challenge, and OIDC nonce.
3. **Client callback:** test valid, missing, and wrong state plus callback errors; do not use `oauth2Login()` for these protocol cases.
4. **Client token exchange:** use an HTTP stub to verify code, verifier, redirect URI, client authentication, and token response handling.
5. **AS contract:** use a test realm/stub to verify redirect URI, PKCE, consent, code reuse, client authentication, and refresh policy.
6. **RS JWT:** send a signed access token via the bearer header; verify signature, issuer, audience, expiry, and scope.
7. **RS opaque:** if supported, verify active/inactive introspection, client authentication, and timeouts.
8. **API authorization:** use `jwt()`/`mockJwt()` to quickly verify scope, tenant, and ownership; assert responses and side effects.
9. **OIDC:** verify the client checks the ID token/nonce; verify the RS does not mistakenly accept an ID token as an access token.
10. **E2E:** use a browser and an IdP test realm to verify login, redirects, session, API calls, logout, and post-logout access.
11. **Report:** for each test, document the behavior owner, whether components are real or mocked, the contract tested, and what remains out of scope.

**Completion criteria:** you can point out which tests prove the client sends the right requests, which prove the AS issues tokens properly, which prove the RS validates tokens and protects APIs properly, along with the parts only verified when running the integrated flow.

## 14. Key Takeaways

The OAuth2 client, authorization server, and resource server are three boundaries with distinct responsibilities. The client orchestrates authorization requests, callbacks, code exchange, and token usage. The AS authenticates clients/users, enforces consent/policies, and issues tokens. The RS validates the access token and then enforces scopes, roles, tenants, and resource permissions.

`@WithMockUser`, `oauth2Login()`, `oidcLogin()`, `jwt()`, and similar helpers help test logic once the principal is already built. They do not replace protocol tests. To verify state, PKCE, token exchange, client authentication, JWT signatures, introspection, or real sessions, run the responsible component through an appropriate stub, test realm, or integration environment.

A good test report must clearly state **which component is under test, whether the other side of the boundary is mocked or a real system, and how far along the OAuth2/OIDC flow the evidence covers**.
