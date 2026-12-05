# OIDC `nonce`, `issuer`, and Validating ID Tokens Under Real Configuration

In the **Real OAuth2 Flows** chapter of the **SPRING_SECURITY_TESTING** module, the goal does not stop at creating a mock `OidcUser` to test authorization. When an application uses **OpenID Connect (OIDC) Login**, it must ensure the ID token comes from the right identity provider, is intended for the right OAuth2 client, is still valid, and is bound to the **exact initiated login attempt**. Three parts are particularly critical: `nonce`, `iss` (*issuer*), and ID token validation using the application's own configuration.

Here, "real flow" means testing through Spring Security's OAuth2/OIDC Login components: creating the authorization request, saving `state`/`nonce`, receiving the callback, exchanging the authorization code, decoding and validating the ID token, constructing `OidcUser`, and storing authentication in `SecurityContext`. We still use a **simulated OIDC provider in tests** with dedicated test HTTP endpoints, signing keys, and test accounts, rather than production tokens or client secrets.

This applies to Spring Security on both **Servlet with MockMvc** and **Reactive with WebTestClient**. Utilities like `@WithMockUser`, `oidcLogin()`, `mockOidcLogin()`, and `mockJwt()` remain very helpful for permission tests, but they do not on their own verify the security checks of a real OIDC Login attempt.

## 1. What Is Verified in the OIDC Authorization Code Flow?

The typical flow can be visualized as follows:

```mermaid
sequenceDiagram
    participant B as Browser / HTTP test client
    participant A as Spring Security OAuth2 Client
    participant P as OIDC Provider (test stub)
    B->>A: GET /oauth2/authorization/oidc-fixture
    A->>A: Generate, store state and nonce per session
    A-->>B: 302 to /authorize?state=...&nonce=...
    B->>P: Authorization request
    P-->>B: Redirect to callback?code=...&state=...
    B->>A: GET /login/oauth2/code/oidc-fixture
    A->>A: Validate state and saved session
    A->>P: POST /token, authorization code
    P-->>A: access_token and id_token signed with test key
    A->>P: GET /jwks (when fetching public keys)
    P-->>A: JWKS matching the signing key
    A->>A: Validate ID token and nonce
    A->>A: Build OidcUser, store Authentication
    A-->>B: Redirect after successful login
```

This is a logical diagram: JWKS retrieval may happen before the callback, be cached, or use preconfigured settings; UserInfo is only called when configuration/conditions require it. A complete test does not necessarily need a real provider login page and browser; an HTTP stub can simulate the authorization code, token response, discovery, and JWKS while the application still runs its **real filters, client, and validators**.

| Component | Role | What Must the Test Prove? |
| --- | --- | --- |
| `state` | Binds the authorization response to the initiated request/session, protecting the callback from CSRF | Callbacks with wrong, missing, or session-mismatched `state` are rejected |
| `nonce` | Binds the ID token to the initiated OIDC authentication attempt, mitigating ID token replay/mix-up | An ID token carrying a mismatched `nonce` is rejected when the client emitted a nonce |
| `iss` | Exact identity of the OpenID Provider issuing the ID token | The issuer value in the token must match the configured provider |
| `aud` | Audience identifier of the ID token, typically including OAuth2 `client_id` | An ID token intended for another client is not accepted |
| `exp`, `iat` | Validity window and issuance timestamp | Expired tokens or tokens violating time policy are rejected |
| JWS signature, `kid`, JWKS | Ensures the ID token was signed with the corresponding trusted key | Invalid signatures, untrusted keys, or disallowed algorithms are rejected |
| `azp` and extra claims | Context-dependent OIDC/application conditions | Add validators when required by contract/provider; do not assume every library enforces the exact same policy |

**`state` and `nonce` do not replace each other.** `state` primarily confirms that the callback belongs to the prior authorization request; `nonce` is a binding value inside the ID token, checked when the client processes the ID token. A flow with a valid `state` must still be rejected if the ID token carries the wrong `nonce`.

## 2. `nonce`: Binding the ID Token to the Exact Login Attempt

When using OIDC Login, the client puts `nonce` into the authorization request and keeps the information needed to check it after the callback. The OIDC provider places the corresponding `nonce` value into the **ID token** claims. The goal is to prevent an ID token obtained from another authentication attempt from being accepted as the result of the current attempt.

In Spring Security, generating, storing, and matching `nonce` may involve internal processing or hashing depending on version/configuration. When writing tests, **extract the `nonce` value the application actually sends in the authorization URL**, then have the provider stub generate an ID token with the appropriate `nonce` claim per contract. Do not assume an arbitrary string in the session is compared verbatim against the same string in the token.

Illustrative authorization request:

```text
GET /authorize?
  response_type=code&
  client_id=fixture-client&
  scope=openid%20profile&
  redirect_uri=http%3A%2F%2Flocalhost%2Flogin%2Foauth2%2Fcode%2Foidc-fixture&
  state=state-generated-for-this-login&
  nonce=nonce-sent-for-this-login
```

A valid ID token in *that exact test run* contains:

```json
{
  "iss": "http://127.0.0.1:12345",
  "sub": "fixture-sub-007",
  "aud": ["fixture-client"],
  "exp": 1893456300,
  "iat": 1893456000,
  "nonce": "nonce-sent-for-this-login"
}
```

The address, epochs, and strings above illustrate structure only. In actual tests, `iss` must match the running stub's issuer **exactly**, timestamps should be generated from `Instant.now(clock)`, and `nonce` must come from the current test run's authorization request.

### Negative Cases for `nonce`

- **Matching nonce:** authorization request contains `nonce=N1`, returned ID token carries a valid nonce matching `N1` → login can succeed if all other checks pass.
- **Wrong nonce:** request uses `N1`, provider returns an ID token with `nonce=N2` → login must fail; no authenticated session is created.
- **Missing nonce:** client requested a nonce, yet the ID token lacks the matching claim → verify Spring Security rejects it per the OIDC contract and active configuration.
- **Reused ID token:** take an ID token with the nonce from login attempt A and put it in the token response for attempt B → attempt B must be rejected, even when signature, issuer, and audience are valid.

To isolate the cause, keep `iss`, `aud`, signing key, lifetimes, and subject constant across these cases; change only `nonce`. Changing both the nonce and signing with a wrong key causes signature errors to mask nonce validation.

## 3. `issuer`: Trust Configuration and `iss` Claim Must Match

In OIDC, `iss` identifies the **identity provider that issued the token**. It is not an arbitrary Internet host that the application can accept. The application has a `ClientRegistration` pointing to a registered issuer/provider; the ID token must belong to that issuer.

With discovery-based configuration, the client can fetch metadata at an endpoint like `/.well-known/openid-configuration` to discover the authorization endpoint, token endpoint, `jwks_uri`, and provider capabilities. The metadata also includes an `issuer` field; everything must match the trusted issuer in configuration. Some systems configure URIs/JWKS directly instead of discovery; the principle of validating the ID token's issuer remains the same.

Example declaration **solely for a test profile** in Spring Boot:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          oidc-fixture:
            provider: oidc-fixture
            client-id: fixture-client
            client-secret: fixture-secret-only
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: openid,profile
        provider:
          oidc-fixture:
            issuer-uri: "${OIDC_TEST_ISSUER}"
```

`OIDC_TEST_ISSUER` must be set to the URI of an **isolated OIDC stub**, never pointing to a deployment-environment IdP. For instance, if the stub runs at `http://127.0.0.1:12345`, the metadata publishes that same issuer value, and ID tokens signed by the stub use that same issuer. For providers requiring HTTPS, tests can use local TLS/test CAs accordingly.

Common pitfalls:

1. `iss = https://id.example.test/realm-a` differs from `https://id.example.test/realm-b` and may even differ by a trailing `/` according to the library's comparison rules. **Do not normalize by arbitrarily stripping path segments.**
2. A token from another trusted provider is not necessarily valid for the current registration: the issuer must match the registration used in this login flow.
3. Having `issuer-uri` for discovery does not mean the ID token has been validated. Tests must pass a stub-signed ID token into the callback and let Spring Security's decoder/validator run.
4. If a test injects a mocked `OidcUser` directly into `SecurityContext`, it **does not validate** the issuer even if the claims map contains an `iss` field.
5. When configuring `ClientRegistration` directly without discovery metadata, still ensure the JWK key source and issuer policy are fully configured, never accidentally disabling validators.

## 4. ID Token Checks Must Execute on a Signed Token

An **ID token** is typically a JWS/JWT issued by the OIDC Provider for the OAuth2 client. Spring Security must verify the signature and claims per registration/provider before turning the data into an `OidcUser`.

| Check | Valid Test Data | Rejected Test Data |
| --- | --- | --- |
| Signature | JWT signed with the stub's private key; JWKS holds the matching public key | Signed with an unknown key, payload tampered after signing, or `kid` does not point to a trusted key |
| Algorithm | JWS `alg` is in the configured accepted list | Disallowed algorithm, algorithm swap violating policy |
| Issuer `iss` | Equals the test OIDC Provider's issuer | Issuer differs from current registration |
| Audience `aud` | Contains the registration's `client_id` | Intended solely for another client |
| Timestamps `exp`/`iat` | Within configured policy and clock skew | Expired or violating time policy |
| Nonce | Matches the initiated login attempt | Missing, wrong, or taken from another login attempt |
| Subject `sub` | Test identity issued by the issuer | Missing required subject or violating provider contract |

`azp` (*authorized party*) should be considered in the OIDC context, such as an ID token with multiple audiences. **Do not assume `azp` is always checked by Spring Security for every business rule**; if the application has specific rules, configure a validator and test that rule explicitly.

Do not use an access token in place of an ID token. Access tokens are intended for resource servers and may be opaque tokens or JWTs with a different audience. A `JwtDecoder` for an **OAuth2 Resource Server** and the decoder used in **OAuth2/OIDC Login** live in different processing paths. `jwt()`/`mockJwt()` tests usually attach an already-authenticated `JwtAuthenticationToken`, whereas OIDC Login constructs an `OAuth2AuthenticationToken` with an `OidcUser` principal.

### Generating an ID Token Signed with a Test Key

With the Nimbus JOSE + JWT library, you can generate a test-only RSA key pair and export the public JWK for the JWKS endpoint:

```java
RSAKey rsaKey = new RSAKeyGenerator(2048)
    .keyID("oidc-fixture-key")
    .generate();

String jwksJson = new JWKSet(rsaKey.toPublicJWK()).toString();

Instant now = Instant.now();
JWTClaimsSet claims = new JWTClaimsSet.Builder()
    .issuer(testIssuer)
    .subject("fixture-sub-007")
    .audience("fixture-client")
    .issueTime(Date.from(now))
    .expirationTime(Date.from(now.plusSeconds(300)))
    .claim("nonce", nonceFromAuthorizationRequest)
    .build();

SignedJWT idToken = new SignedJWT(
    new JWSHeader.Builder(JWSAlgorithm.RS256)
        .type(JOSEObjectType.JWT)
        .keyID(rsaKey.getKeyID())
        .build(),
    claims);
idToken.sign(new RSASSASigner(rsaKey.toPrivateKey()));

String compactIdToken = idToken.serialize();
```

This is a **fixture snippet**, not a complete Java class. Key types come from `com.nimbusds.jose.*`, `com.nimbusds.jose.jwk.*`, `com.nimbusds.jose.jwk.gen.RSAKeyGenerator`, `com.nimbusds.jwt.*`, `java.time.*`, and `java.util.Date`. Signing methods may declare `JOSEException`; handle it in tests. Use the same key pair for signing and JWKS **within each test case**, avoiding leaking or storing deployment keys in the repository.

Set `nonceFromAuthorizationRequest` to the value the application sent via the authorization redirect during **that same login attempt**. Because the test generates a real JWT—unlike the fake `OidcIdToken` in `oidcLogin()`—the callback passes through the decoder/validator layers under test.

To test negative cases, vary only one factor per test: `issuer("https://other-issuer.test.invalid")`, an audience other than `fixture-client`, wrong `nonce`, expiration time in the past, or signing with a private key different from the public key published in JWKS. **No real user or IdP tokens are needed.**

## 5. Standing Up a Contract-Compliant OIDC Provider Stub

The provider stub can use WireMock, MockWebServer, or a local test HTTP server. Minimum endpoints to simulate when the client uses discovery:

| Endpoint | Fixture Response | Purpose |
| --- | --- | --- |
| `GET /.well-known/openid-configuration` | Discovery JSON with `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, algorithms, and response types | Supplies metadata for `ClientRegistration`/OIDC client |
| `GET /jwks` | JWK Set containing the RSA public key from the test key pair | Lets the decoder verify ID token signatures |
| `POST /token` | Token response with `access_token`, `token_type`, `expires_in`, `id_token` | Lets the client exchange the authorization code for a signed ID token |
| `GET /userinfo` (if used) | Mock user profile JSON with consistent `sub` | Tests UserInfo retrieval logic when required by client config |
| `GET /authorize` (depending on scope) | Redirects back to callback with `code` and original `state` | Simulates authorization server UI/flow when traversing redirects outside the app |

Example discovery response—replace every URI with the **actual address of the running stub**:

```json
{
  "issuer": "http://127.0.0.1:12345",
  "authorization_endpoint": "http://127.0.0.1:12345/authorize",
  "token_endpoint": "http://127.0.0.1:12345/token",
  "jwks_uri": "http://127.0.0.1:12345/jwks",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

Example `/token` response:

```json
{
  "access_token": "fixture-access-token-no-real-permissions",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "openid profile",
  "id_token": "<compact-JWS-created-by-test>"
}
```

In real test code, place the `compactIdToken` created in section 4 into the `id_token` field; the string in `<...>` is only a placeholder and is **not a valid JWS**. The stub must return `Content-Type: application/json`. If the test includes `UserInfo`, return a subject matching the ID token's `sub`; depending on the implementation, the client may verify that the two subjects match.

To verify the Authorization Code flow more thoroughly, the HTTP stub should validate that the `/token` request uses `grant_type=authorization_code`, the right `code`, `redirect_uri`, client authentication matching the registration, and `code_verifier` if PKCE is enabled. **PKCE and `state` are also critical safeguards**, even though this lesson focuses on `nonce`, `issuer`, and the ID token.

### Stub Lifecycle and Dynamic Configuration

Do not hardcode port `12345` in parallel tests. Bind the stub to an ephemeral free port, then pass that issuer URI into `ClientRegistration` via Spring Boot's test mechanism (such as dynamic properties) or test bean configuration. When using `issuer-uri`, discovery **may happen when the ApplicationContext is created**, so the stub must be started and serving metadata before the context/client registration is initialized. This prevents tests from accidentally calling a deployment-environment provider URL.

When using `@SpringBootTest`, `@DynamicPropertySource`, or an initializer, check the order of stub startup and property registration carefully. With a cached test context, do not change the issuer/port after Spring has built `ClientRegistrationRepository` unless you actually create a new context.

## 6. Servlet/MockMvc: Stepping Through Real Authorization Redirect and Callback

For a Servlet application using `SecurityFilterChain` with `oauth2Login()`, the default initiation entry point for a registration is typically:

```text
GET /oauth2/authorization/{registrationId}
```

The default callback is typically at:

```text
GET /login/oauth2/code/{registrationId}?code=...&state=...
```

In the example, `registrationId` is `oidc-fixture`. An integration test can proceed through these steps:

1. Use `MockMvc` to call `/oauth2/authorization/oidc-fixture`, verify `302`, and read the `Location` header to extract `state`, `nonce`, `client_id`, `redirect_uri`, and `scope` that **the real application generated**.
2. Keep the `MockHttpSession` created in step 1. Losing the session will cause `state` stored in `OAuth2AuthorizationRequestRepository` not to match even when the query value is right.
3. Have the provider stub prepare a `/token` response containing an ID token signed with the test key, with `iss`, `aud`, lifetimes, and nonce matching the authorization request from step 1.
4. Call the `/login/oauth2/code/oidc-fixture` callback with the same session, a test `code`, and the initial `state`. Spring Security must exchange the code via its real HTTP client to the stub, fetch/read the public key, and validate the ID token.
5. For valid logins, keep the post-callback session and call an endpoint requiring OIDC login, verifying principal/claims and permissions. For failed logins, verify **there is no authenticated session** and protected endpoints remain blocked.

The illustrative test skeleton below shows **how to preserve `state` and session**. `prepareTokenResponse(...)` and `assertOidcLoginOutcome(...)` are helpers the test suite must implement to configure the HTTP stub and assert application behavior; they are not Spring Security APIs:

```java
MvcResult authorization = mockMvc.perform(
        get("/oauth2/authorization/oidc-fixture"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session = (MockHttpSession)
    authorization.getRequest().getSession(false);

URI redirect = URI.create(authorization.getResponse().getRedirectedUrl());
MultiValueMap<String, String> params = UriComponentsBuilder
    .fromUri(redirect).build().getQueryParams();

String state = params.getFirst("state");
String nonce = params.getFirst("nonce");

assertNotNull(session);
assertNotNull(state);
assertNotNull(nonce);

prepareTokenResponse(nonce); // Stub returns id_token signed with test key.

MvcResult callback = mockMvc.perform(
        get("/login/oauth2/code/oidc-fixture")
            .session(session)
            .param("code", "fixture-authorization-code")
            .param("state", state))
    .andReturn();

assertOidcLoginOutcome(callback, session);
```

`MockMvc` is not a full browser: it does not automatically follow redirects to the IdP. The test above **deliberately simulates the provider issuing an authorization code**, then feeds the callback back to the application; request creation, `state` verification, code exchange, ID token validation, and authentication storage still run through Spring Security. If the scope includes full `/authorize` behavior or the provider's login UI, add appropriate stubs/browser tests.

After a successful callback, you can call `GET /api/me` with the same session and inspect `OidcUser.getSubject()` in the endpoint; avoid reading `SecurityContextHolder` after `mvc.perform(...)` finishes and concluding there is no authentication, because the filter chain may have cleared the thread-local context. A successful callback usually returns a redirect, **not a direct HTTP 200 from the callback endpoint**.

### Testing OIDC Failures in MockMvc

Use the same valid fixture as a baseline, then change exactly one element in the stub's ID token per test case:

| Test Case | Single Change | What to Assert |
| --- | --- | --- |
| Happy path | `nonce`, `iss`, `aud`, signature, timestamps all valid | Callback login succeeds; post-login request has `OidcUser` with right subject |
| Nonce mismatch | `nonce` claim differs from value in authorization request | Callback fails; no new authenticated session |
| Nonce missing | Omit `nonce` when request emitted a nonce | Callback fails per configured authentication rules |
| Issuer mismatch | Replace `iss` with another URI | ID token is rejected |
| Wrong audience | `aud` does not contain `fixture-client` | ID token is rejected |
| Expired ID token | `exp` in the past beyond allowed clock skew | ID token is rejected |
| Invalid signature | Signed with a key not in trusted JWKS | ID token is rejected |
| Unknown `kid` | JWT header points to an untrusted key | Cannot decode/verify ID token |
| State mismatch | Callback uses `state` different from stored value | Callback rejected before accepting authorization response |
| Session mismatch | Callback lacks session containing authorization request | Callback rejected; state is not automatically paired with a new session |

For OAuth2 Login failures, Spring Security typically delegates to an **authentication failure handler** and redirects to an error page such as `/login?error`. Exact HTTP status/redirect structure may differ if the application customizes the handler. **Do not assume every login error returns 401 directly from the callback** like a Bearer resource server. The most reliable assertions are *no successful authentication created*, the session is not elevated, and protected endpoints cannot be accessed.

## 7. Reactive/WebTestClient: Same Principles Using WebFlux Security

In WebFlux, Spring Security uses `SecurityWebFilterChain`, the reactive OAuth2 client, and web-session-aware storage for authorization requests/security context. Tests must preserve session cookies across requests; losing cookies can cause the callback to be rejected before checking nonce or signature.

To test the **real OIDC flow**, use `@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)` with a `WebTestClient` bound to the running server or an integration setup that actually invokes reactive security filters and the HTTP client against the provider stub:

```java
WebTestClient.ResponseSpec begin = webTestClient.get()
    .uri("/oauth2/authorization/oidc-fixture")
    .exchange();

begin.expectStatus().is3xxRedirection();
begin.expectHeader().exists("Location");
```

Continue by extracting the `Location` header, session cookies, and `state`/`nonce` from the authorization request; configure the stub's token endpoint/JWKS, then send the callback with the exact cookie and `state`. After the callback, send a request to an endpoint requiring `OidcUser` using the authenticated cookie. For negative cases, assert the session has no access. On WebFlux, do not use `ThreadLocal SecurityContextHolder` to inspect the security context running in a reactive pipeline; verify via endpoints or `ReactiveSecurityContextHolder` inside the real execution flow.

`mockOidcLogin()` is useful when testing authorization and claims **after** OIDC login; it does not trigger `/token` requests, check JWKS, `iss`, `aud`, or callback `nonce`. `mockJwt()` likewise only mocks a resource server JWT principal. Therefore a test like the following **does not prove** ID token validation:

```java
webTestClient.mutateWith(mockOidcLogin()
        .idToken(token -> token
            .claim("iss", "https://wrong-issuer.test.invalid")
            .claim("nonce", "wrong-nonce")))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk(); // May return 200 because a mocked principal is attached.
```

To test real issuer/nonce validation, remove `.mutateWith(mockOidcLogin())` from the callback request and let the real client execute validation. If a test both attaches a mocked principal and sends another OIDC bearer/header, the result may reflect the mock taking precedence rather than the decoder you meant to test.

## 8. Distinguishing Authentication, Authorization, and OIDC Configuration Errors

Three error categories are easily confused:

**OIDC authentication failure:** callback carries an ID token with an invalid signature, wrong issuer/audience/nonce, expired timestamp, or mismatched `state`. No successful login is created. Outcomes typically flow through `failureHandler`/redirect or the OAuth2 Login error entry point.

**Authorization failure:** the user completed a valid OIDC login, but lacks `ROLE_ADMIN`, required scopes/authorities, or belongs to the wrong tenant. Requests to protected resources typically receive 403 (or another code per application contract), even though OIDC login succeeded.

**Dependency/configuration errors:** discovery endpoint unreachable, token endpoint returns 500, wrong JWKS URI, provider stub returns invalid JSON, wrong client secret, or wrong redirect URI. These errors do not prove `nonce` or signatures are validated properly. Keep a passing baseline test and vary only one negative condition at a time; inspect logs with sensitive data masked.

The test matrix should include all of these cases:

- Start a valid login attempt, use matching `state` and `nonce`: succeeds; endpoint reading `OidcUser` receives the right `sub`.
- Callback with wrong `state`: rejected, no token exchange accepted.
- Matching `state` but wrong ID token `nonce`: authentication fails.
- Matching `nonce` but `iss` differs from configured issuer: authentication fails.
- Matching `iss` but wrong audience or signature: authentication fails.
- Valid token but principal lacks authority: login succeeds, access to role-protected resource is denied.
- Use `oidcLogin()` or `mockOidcLogin()` solely for claim/role checks: test does not claim to have verified callback, `nonce`, `iss`, or signature.

If the project uses a custom `OidcUserService`, `GrantedAuthoritiesMapper`, or `OidcIdTokenDecoderFactory`, test the custom logic too. Never accidentally replace default validators just to make fixtures easier, especially when configuring custom `issuer`, audience, or signing algorithms. With multiple issuers/registrations, each test must select the right registration and verify that tokens from another issuer are never accepted cross-registration.

## 9. Keeping Tests Independent, Repeatable, and Safe

A real OAuth2/OIDC test must still have zero dependency on deployment-environment credentials:

1. Use localhost or isolated sandbox issuer/JWKS/token endpoints; never put real client secrets, access tokens, ID tokens, or session cookies in source code or logs.
2. Generate test signing keys (RSA/EC per policy) and test tokens per run or per isolated fixture. Private keys serve tests only; JWKS exposes only the corresponding public keys.
3. Use explicit reference times. Expired ID token tests should set `exp` far enough in the past relative to clock skew to avoid flakiness near boundaries; if you need to test exact clock skew, use a test validator with `Clock.fixed` at the appropriate layer.
4. Ensure the stub is ready before Spring reads metadata or initializes decoders. Do not accidentally pick up another environment's `issuer-uri` via profile/config overrides.
5. With MockMvc, preserve the same session between authorization request and callback. With WebTestClient, preserve session cookies. Never "fix" `state` errors by skipping session preservation.
6. Verify `/token` and `/jwks` requests go to the stub, not out to the Internet. If the CI environment has external network access, consider egress restrictions to catch unwanted dependencies.
7. Never log raw `code`, `state`, `nonce`, access tokens, ID tokens, client secrets, or `Authorization` headers in test reports. When diagnosing, log error type, test endpoint, and masked values.

## 10. Practice Exercise: Catching Skipped ID Token Validation

Given an application with `registrationId=oidc-fixture`, API `GET /api/me` only returns data when the user is logged in via OIDC, and API `GET /api/admin/audit` requires `ROLE_ADMIN`.

**Step 1 — baseline:** Stand up an OIDC Provider stub publishing metadata, token endpoint, and JWKS. Run an authorization redirect then callback via `MockMvc`; sign the ID token with the test key using the right `iss` and `aud`, and `nonce` extracted from the authorization request. Verify the post-login session can read `OidcUser.getSubject()`.

**Step 2 — three independent mutations:** Keeping the baseline intact, separately (a) change `nonce`, (b) change `iss`, and (c) sign the ID token with a key absent from JWKS. Each test must prove the callback fails **and** `/api/me` cannot be accessed as an authenticated user.

**Step 3 — boundary between authentication and authorization:** With a completely valid ID token whose principal lacks `ROLE_ADMIN`, confirm OIDC login succeeds and then accessing `/api/admin/audit` is denied. This is post-authentication authorization testing.

**Step 4 — Reactive:** Repeat the baseline, nonce mismatch, and issuer mismatch cases using `WebTestClient` with WebFlux security and the provider stub; preserve the web session cookie across redirect/callback.

**Step 5 — explain limitations:** Write a separate test using `oidcLogin()`/`mockOidcLogin()` to verify claim/role values in the controller, then explain why that test can succeed even with a bogus wrong `iss`/`nonce`.

### Completion Criteria

| Criterion | Required Evidence |
| --- | --- |
| Valid OIDC login | Initiation request, callback, token exchange, and ID token validation complete via Spring Security |
| Prevent login-attempt mix-up | Wrong `state` and `nonce` are rejected at their respective verification points |
| Trust right issuer/client | Wrong `iss` and `aud` are rejected even when the token is validly signed |
| Signature verification | Tokens signed with the test private key matching JWKS are accepted; wrongly signed tokens are rejected |
| Separate authorization | Valid OIDC Login lacking roles still cannot access admin endpoints |
| Tests runnable on CI | No secrets or deployment OIDC endpoints required, no sensitive data leaked |

## Key Takeaways

`nonce` binds an **ID token to an OIDC login attempt**, `state` binds the **callback to the authorization request**, and `iss` together with `aud` and signature establish the **right issuer, right client, and trusted key**. To verify these safeguards in **SPRING_SECURITY_TESTING**, you must run Spring Security's real OAuth2/OIDC Login with a provider stub and test-key-signed ID tokens; `@WithMockUser`, `oidcLogin()`, and `mockOidcLogin()` only create mocked security states suitable for permission and post-login logic tests. Whenever a validation check fails, the system must never establish an authenticated session.
