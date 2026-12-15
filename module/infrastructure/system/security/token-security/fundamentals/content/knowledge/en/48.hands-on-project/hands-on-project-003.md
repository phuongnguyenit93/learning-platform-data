# Implement Authorization Code with PKCE

In this project, you build an OAuth 2.0 Authorization Code login flow with Proof Key for Code Exchange (PKCE). A public client initiates a login request, redirects the user to the Authorization Server, receives an authorization code at the callback, and exchanges the code for an access token using the `code_verifier`. The Resource Server verifies the access token and allows API calls only when issuer, audience, lifetime, and scopes all match.

This is a hands-on project in the **Hands-on Project** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The overall goal of the module is to understand trust models and secure token lifecycles, distinguish JWTs, opaque tokens, access tokens, and refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; and understand issuance, claim validation, scopes, audience, storage, revocation, and preventing token theft or replay.

You will complete a runnable and testable flow, then prove that error cases such as mismatched state, invalid verifier, reused authorization code, wrong redirect URI, wrong-audience token, and missing scope are all rejected.

## 1. Expected Outcomes

Upon completion, the system has three components:

| Component | Responsibility |
|---|---|
| **Authorization Server (AS)** | Login/consent, issues authorization codes, binds code to PKCE challenge, exchanges code for tokens |
| **Public Client** | Generates `state`, `code_verifier`, `code_challenge`; redirects to AS; handles callback and exchanges code |
| **Resource Server (API)** | Verifies access token, checks audience/scope, and protects resources |

Output criteria:

- Public client does not contain `client_secret`.
- Authorization request uses `response_type=code` and `code_challenge_method=S256`.
- AS requires PKCE for the registered client.
- Client checks `state` at the callback; if using OpenID Connect, sends and verifies `nonce` via an OIDC client library.
- Token request sends `code_verifier`; AS recomputes the challenge and matches it against the challenge bound to the authorization code.
- Authorization code is single-use, bound to the registered client and redirect URI, and short-lived.
- Resource Server accepts only access tokens intended for its API with appropriate scopes.
- Never log tokens, verifiers, or authorization codes.

## 2. Architecture and Overall Flow

The lab environment uses the following example addresses; you may change ports, but must update client and AS configurations consistently:

| Component | Example Address |
|---|---|
| Authorization Server | `http://localhost:9000` |
| Public Client | `http://127.0.0.1:8080` |
| Redirect URI | `http://127.0.0.1:8080/callback` |
| Resource Server | `http://localhost:8081` |
| Protected API | `GET http://localhost:8081/api/orders` |

These are loopback addresses for local development. In real deployments, use HTTPS, a stable public issuer, and registered HTTPS redirect URIs. Do not use HTTP for arbitrary domains.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant C as Public Client
    participant A as Authorization Server
    participant R as Resource Server
    C->>C: Generate state, code_verifier, code_challenge
    C->>U: Redirect to /authorize with S256 challenge
    U->>A: Login and consent
    A->>A: Create code bound to client, redirect URI, and challenge
    A-->>C: Redirect callback?code=...&state=...
    C->>C: Check state and retrieve pending verifier
    C->>A: POST /token with code and code_verifier
    A->>A: Compute S256(verifier), match challenge, validate code
    A-->>C: Access token (and ID/refresh token if issued)
    C->>R: GET /api/orders with Bearer access token
    R->>R: Verify signature, iss, aud, exp, and scope
    R-->>C: Permitted data
```

PKCE does not replace login, client registration, redirect URI validation, TLS, or authorization. PKCE protects the authorization code from being stolen by another application and exchanged for a token when that application lacks the correct verifier.

## 3. Environment Setup

You need:

- Java and a build tool compatible with the Spring Boot/Spring Authorization Server version chosen for the project.
- An Authorization Server supporting OAuth 2.0 Authorization Code and PKCE.
- A public client running in a browser or native app; this lab uses an illustrative SPA.
- A Resource Server with JWT validation or introspection.
- Browser and HTTP testing tools such as DevTools/curl.

Can be implemented as three separate Spring applications:

```text
pkce-lab/
  authorization-server/
  public-client/
  orders-resource-server/
```

No need to share a production database. Use test users, test clients, test signing keys, and mock order data. Library versions must be mutually compatible; check the documentation for your exact version before configuring endpoints or builder APIs.

### 3.1. Register the Client

Create a public client with these attributes:

| Attribute | Lab Value |
|---|---|
| `client_id` | `spa-client` |
| Client type | Public |
| Client authentication | No secret used |
| Grant | `authorization_code` |
| Redirect URI | `http://127.0.0.1:8080/callback` |
| Scopes | `openid`, `orders.read` |
| PKCE | Required |
| PKCE method | `S256` |

Do not register wildcards such as `http://127.0.0.1:8080/*`, `https://*.example.com/callback`, or arbitrary user-supplied redirect URIs. The AS must match redirect URIs using the exact registered rule.

### 3.2. Spring Authorization Server Configuration Example

The Java snippet below illustrates registering a public client in Spring Authorization Server. Specific API names may vary by library version:

```java
RegisteredClient spaClient = RegisteredClient
    .withId(UUID.randomUUID().toString())
    .clientId("spa-client")
    .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
    .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
    .redirectUri("http://127.0.0.1:8080/callback")
    .scope(OidcScopes.OPENID)
    .scope("orders.read")
    .clientSettings(ClientSettings.builder()
        .requireProofKey(true)
        .requireAuthorizationConsent(true)
        .build())
    .build();
```

Save the client to `RegisteredClientRepository`. Enable authorization endpoint, token endpoint, and OIDC if the lab uses `openid`. The AS must store `code_challenge` and `code_challenge_method` alongside the authorization code; merely adding parameters on the client without verifying them at the AS means PKCE is not yet implemented.

For a public client, `ClientAuthenticationMethod.NONE` means the client does not prove identity with a secret at the token endpoint. PKCE is proof of possession of the verifier created before redirecting. If the client is confidential (e.g., a server-side BFF), the client must still authenticate using its registered method; PKCE can be used additionally as an extra layer of protection.

## 4. Understanding PKCE Precisely

PKCE uses two values:

- **`code_verifier`:** a secret random string generated by the client and retained for the current authorization attempt.
- **`code_challenge`:** a value derived from the verifier, sent in the authorization request.

With the `S256` method:

\[
\text{code\_challenge} =
\operatorname{BASE64URL}(\operatorname{SHA256}(\operatorname{ASCII}(\text{code\_verifier})))
\]

`BASE64URL` uses URL-safe Base64 without `=` padding. The verifier must be 43 to 128 characters long from the character set permitted by RFC 7636. Generating 32 cryptographically random bytes and unpadded Base64URL-encoding them produces a 43-character verifier.

Illustrative example:

```text
code_verifier  = generated-random-secret-held-by-client
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
method         = S256
```

Do not pick predictable verifiers such as `123456`, email addresses, timestamps, or fixed strings. Do not send the verifier in the authorization URL. Do not use `plain` in this lab; choose `S256`.

### 4.1. Generating Verifier and Challenge in the Browser

JavaScript example using the Web Crypto API:

```javascript
function base64Url(bytes) {
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

function randomUrlSafeValue(byteLength = 32) {
  const bytes = crypto.getRandomValues(new Uint8Array(byteLength));
  return base64Url(bytes);
}

async function createPkcePair() {
  const verifier = randomUrlSafeValue(32);
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(verifier)
  );
  const challenge = base64Url(new Uint8Array(digest));

  return { verifier, challenge };
}
```

Web Crypto requires a secure context in the browser; loopback origins are treated by browsers as safe development environments under secure context rules. Production must use HTTPS.

## 5. Step A — Initiate the Authorization Request

When the user clicks **Sign in**, the client:

1. Generates a random, non-reused `state`.
2. Generates `code_verifier` and `code_challenge` with S256.
3. If using OIDC (`scope` includes `openid`), also generates `nonce`.
4. Stores state, verifier, nonce, and creation timestamp in a temporary transaction bound to the browser tab/session.
5. Redirects the browser to the AS authorization endpoint.

Initialization example:

```javascript
async function startLogin() {
  const issuer = "http://localhost:9000";
  const redirectUri = "http://127.0.0.1:8080/callback";
  const { verifier, challenge } = await createPkcePair();
  const state = randomUrlSafeValue(32);
  const nonce = randomUrlSafeValue(32);

  sessionStorage.setItem("oauth.pending", JSON.stringify({
    state,
    verifier,
    nonce,
    createdAt: Date.now()
  }));

  const authorizationUrl = new URL("/oauth2/authorize", issuer);
  authorizationUrl.search = new URLSearchParams({
    response_type: "code",
    client_id: "spa-client",
    redirect_uri: redirectUri,
    scope: "openid orders.read",
    state,
    nonce,
    code_challenge: challenge,
    code_challenge_method: "S256"
  }).toString();

  window.location.assign(authorizationUrl.toString());
}
```

The `/oauth2/authorize` path is a common endpoint in Spring Authorization Server. In a real application, retrieve endpoints from the issuer's metadata/discovery rather than assuming every AS uses the same path.

### Why Are Both State and PKCE Needed?

- `state` binds the callback to the login attempt the client initiated, helping detect forged callbacks or responses not belonging to a pending transaction.
- `code_verifier` proves the client exchanging the code is the client that created the initial authorization request.
- `nonce` in OIDC binds the ID token to the authentication request, helping prevent ID token replay.

Do not use a static value across requests. Every login attempt must generate fresh values.

## 6. Step B — Authorization Server Authenticates and Issues Code

Upon receiving an authorization request, the AS must:

1. Validate the registered `client_id`.
2. Match `redirect_uri` exactly against the registered URI.
3. Confirm `response_type=code` and that the grant is permitted.
4. Confirm the client requires PKCE per policy; check that `code_challenge` has valid syntax and `S256` is supported.
5. Authenticate the user and process consent per policy.
6. Generate a random, short-lived, single-use authorization code.
7. Store the code along with client, redirect URI, scope, subject, PKCE challenge/method, and other required data.
8. Redirect to the registered callback carrying `code` and `state` in the response.

An authorization code is only a temporary credential for exchanging tokens. It is not an access token and must not be used to call APIs.

### Conditions the AS Must Reject

- Client does not exist or is not allowed to use the grant.
- Redirect URI does not match.
- PKCE challenge is missing when required by client/policy.
- `code_challenge_method` is unsupported or not `S256` per lab policy.
- Request contains conflicting or invalid parameters.
- User fails authentication or denies consent.

Never redirect errors to an unregistered URL. Error responses must preserve the `state` association when safe to respond.

## 7. Step C — Handle Callback and Validate State

The callback receives query parameters:

```text
http://127.0.0.1:8080/callback?code=...&state=...
```

The client must:

1. Read the returned `state` and the pending transaction in the current session/tab.
2. Reject if there is no pending transaction, or if state is missing or mismatched.
3. Verify the transaction has not expired and has not already been processed.
4. If the response contains an OAuth error, handle the error after validating state.
5. Retrieve the `code_verifier` matching the created transaction.
6. Mark/delete the pending transaction so the callback cannot be processed again.
7. Exchange the code at the token endpoint.

State check example:

```javascript
function consumePendingTransaction(returnedState) {
  const raw = sessionStorage.getItem("oauth.pending");

  if (!raw) {
    throw new Error("Missing pending authorization transaction");
  }

  const pending = JSON.parse(raw);
  const ageMs = Date.now() - pending.createdAt;

  if (!returnedState || returnedState !== pending.state) {
    throw new Error("OAuth state mismatch");
  }

  if (ageMs < 0 || ageMs > 5 * 60 * 1000) {
    throw new Error("Authorization transaction expired");
  }

  // Consume only after the callback is bound to the pending transaction.
  sessionStorage.removeItem("oauth.pending");
  return pending;
}
```

`sessionStorage` in the example holds the verifier short-term for the current tab only. XSS can still read data in browser storage; enforce strict CSP, avoid unnecessary third-party scripts, and delete data after processing. For production applications requiring high protection, consider a BFF to keep verifiers/tokens in a server-side session and use appropriate `HttpOnly`, `Secure`, `SameSite` cookies.

Do not record callback URLs containing `code` in analytics, access logs, or error tracking. The callback page should be minimal, load no third-party images/scripts, set `Referrer-Policy: no-referrer`, and clear the query string from the address bar after extracting the required data.

## 8. Step D — Exchange Authorization Code for Tokens

The client sends a token request over HTTPS:

```http
POST /oauth2/token HTTP/1.1
Host: localhost:9000
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&client_id=spa-client
&code=<authorization-code>
&redirect_uri=http%3A%2F%2F127.0.0.1%3A8080%2Fcallback
&code_verifier=<original-code-verifier>
```

In the public client example, no `client_secret` is sent. If using a confidential client, it must authenticate via its registered method and still send `code_verifier` if PKCE was used.

The AS must perform:

1. Look up the authorization code and confirm it is unexpired, unused, and unrevoked.
2. Verify the code was issued to the matching client.
3. Match `redirect_uri` in the token request against the URI used in the authorization request when required.
4. Compute the challenge from the received verifier using the stored method.
5. Compare the newly computed challenge against the challenge bound to the code.
6. If all are valid, atomically mark the code as used and issue tokens.
7. If any check fails, reject the code exchange; do not issue an access token.

With S256:

\[
\operatorname{BASE64URL}(\operatorname{SHA256}(\operatorname{ASCII}(verifier)))
= stored\_code\_challenge
\]

Do not accept a verifier merely because the request came from the same browser or same IP. Proof is the cryptographic match against the challenge bound to the code.

### 8.1. Token Response

Example response:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read",
  "id_token": "<id-token>"
}
```

The actual response depends on scopes and the AS; a refresh token may not be issued to an SPA. `id_token` appears only when using OIDC and when issued per policy. The client must verify the ID token using an OIDC library (issuer, audience, signature, lifetime, nonce, and related checks); do not merely decode the payload and trust its contents.

The access token is used to call APIs. Do not use the ID token as a Bearer token for `orders-api`.

## 9. Step E — Call the Resource Server

The Resource Server must verify:

- JWT signature using keys from the trusted issuer, or opaque token status via introspection.
- `iss` matches the configured issuer.
- `aud` contains the API's own audience, e.g., `orders-api`.
- `exp` is still valid and `nbf` has been reached if present.
- Token is an access token per the profile accepted by the API.
- Scope contains `orders.read`.
- Resource permissions and tenant context meet requirements if the API enforces resource/tenant authorization.

Example API call:

```http
GET /api/orders HTTP/1.1
Host: localhost:8081
Authorization: Bearer <access-token>
```

Example Resource Server configuration with Spring Security:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(resourceServer ->
            resourceServer.jwt(Customizer.withDefaults())
        )
        .build();
}
```

Declare the issuer in application config so the framework fetches metadata/JWKS from the AS:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: http://localhost:9000
```

In a real environment, use the configured HTTPS issuer and add an audience validator. Conceptual validator example:

```java
OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
    jwt.getAudience().contains("orders-api")
        ? OAuth2TokenValidatorResult.success()
        : OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Required audience missing", null)
        );
```

Combine the audience validator with the framework's issuer and timestamp validators. Do not write your own JWT parser or verify signatures via string comparison.

## 10. Token Storage and Callback Protection

For the SPA in the lab:

- Keep access tokens in memory as much as possible.
- Keep `state`, verifier, and nonce only in tab-temporary storage to complete the redirect; delete immediately after use or upon expiration.
- Do not store access tokens or refresh tokens in `localStorage`.
- Do not put tokens into URLs, query strings, fragments, logs, or analytics.
- Do not render unescaped callback contents.
- Restrict CORS on the token endpoint and Resource Server to the required origins only; CORS does not replace authentication.

In production, a BFF is often the better choice when you want tokens kept out of JavaScript: the browser holds an `HttpOnly; Secure; SameSite` session cookie, and the BFF holds access/refresh tokens server-side and calls APIs on the browser's behalf. A BFF still needs CSRF protection for cookie-authenticated requests.

Token endpoints returning sensitive responses need appropriate cache headers such as `Cache-Control: no-store` and `Pragma: no-cache`. TLS must be used for all connections outside the lab loopback.

## 11. Mandatory Control Configuration

| Control | Enforced By | What Must Be Proven |
|---|---|---|
| PKCE `S256` | Client + AS | Challenge is generated properly and verifier is matched |
| PKCE required | AS client policy | Requests missing challenge are rejected |
| Random `state` | Client | Wrong callback state is rejected |
| OIDC `nonce` | Client + OIDC validation | Wrong ID token nonce is rejected |
| Exact redirect URI | AS | Unknown/wildcard URIs are not accepted |
| Code single-use | AS | Exchanged code cannot be exchanged a second time |
| Code expiry | AS | Expired code cannot be exchanged |
| Client binding | AS | Client A's code cannot be exchanged by Client B |
| Verifier length/entropy | Client + AS | Verifier is valid and unpredictable |
| Issuer/audience | Resource Server | Wrong issuer/audience tokens are rejected |
| Scope | Resource Server | Token missing `orders.read` cannot read the API |
| TLS | End-to-end flow | Tokens/codes are not transmitted over insecure networks |
| Secret handling | Client/AS/logging | Public client has no secret; credentials are not logged |

If the system supports multiple Authorization Servers, additional issuer mix-up protections are needed: bind the issuer to the transaction, verify the authorization response issuer (`iss`) as supported by the AS, or use distinct redirect URIs per issuer. Do not select the token endpoint based on untrusted data from the callback.

## 12. Security Test Matrix

Execute at least the following cases. Use test users, clients, and signing keys; never use production tokens.

| ID | Test Case | Expected Result |
|---|---|---|
| P01 | Normal login with S256 | Receives code, exchanges token successfully |
| P02 | Authorization request missing `code_challenge` | AS rejects per PKCE required policy |
| P03 | Using `code_challenge_method=plain` | AS rejects per lab policy allowing S256 only |
| P04 | Verifier shorter than 43 characters | Client/AS rejects |
| P05 | Verifier longer than 128 characters or containing disallowed characters | Client/AS rejects |
| P06 | Token request sends wrong verifier | AS returns error, does not issue token |
| P07 | Exchange already-used authorization code | AS rejects |
| P08 | Exchange code after code expiration | AS rejects |
| P09 | Exchange code using another client | AS rejects |
| P10 | Token request uses different redirect URI | AS rejects |
| P11 | Callback has wrong `state` | Client stops, does not send token request |
| P12 | Callback has no pending transaction | Client rejects |
| P13 | Old callback replayed | Client rejects because transaction was consumed/expired |
| P14 | OIDC ID token has wrong nonce | OIDC client rejects |
| P15 | Unregistered redirect URI | AS rejects, does not redirect to that URI |
| P16 | Client attempts to send fake `client_secret` as a public client | AS does not use fake secret to authenticate client |
| P17 | Access token with wrong issuer | Resource Server returns 401 |
| P18 | Access token with wrong audience | Resource Server returns 401 |
| P19 | Expired access token | Resource Server returns 401 |
| P20 | Valid token missing `orders.read` | API returns 403 |
| P21 | Use ID token to call `/api/orders` | Resource Server rejects |
| P22 | Use authorization code as Bearer token | Resource Server rejects |
| P23 | Use token belonging to another API | Resource Server rejects due to audience |
| P24 | Token or verifier appears in logs | Test must fail; redaction must mask data |
| P25 | AS/JWKS unavailable during verification | Must not fail open |
| P26 | Two callbacks simultaneously process the same transaction | Only one is processed |

Specifically, P06 must use a legitimately issued authorization code while sending the wrong verifier. If you only use a fake code, the test may fail at the code-lookup step and fail to prove the PKCE verifier check works.

## 13. Acceptance Criteria

Mark the project complete when:

- [ ] All three components—AS, public client, and Resource Server—run in the lab environment.
- [ ] Client generates high-entropy verifiers, S256 challenges, and fresh state and nonce for each login.
- [ ] AS requires PKCE and stores the challenge alongside the authorization code.
- [ ] Redirect URIs are matched exactly; no wildcards/open redirects.
- [ ] Callback validates state before exchanging the code.
- [ ] Token request sends the correct verifier; a wrong verifier cannot obtain tokens.
- [ ] Authorization code is short-lived and single-use.
- [ ] Access token has the right audience and scopes; Resource Server verifies issuer, audience, expiry, and scopes.
- [ ] ID token is processed only per OIDC client validation, not used to call APIs.
- [ ] No client secret in the public client and no tokens/verifiers/codes in logs.
- [ ] Cases P01–P26 have recorded results, including negative tests.
- [ ] Flow diagram, client configuration, and instructions to re-run the lab are documented.

## 14. Common Issues and Root Cause Investigation

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `invalid_request` at authorization endpoint | Missing parameter, wrong redirect URI, or wrong PKCE method | Compare query against client registration |
| `invalid_grant` on code exchange | Expired/used code, mismatched redirect URI, or wrong verifier | Inspect code transaction at AS without logging raw code/verifier |
| `invalid_client` | Client authentication mismatches client type | Public client must send no secret; confidential client uses registered method |
| Callback rejected | State mismatch or missing pending transaction | Check tab/session and state expiration |
| No ID token received | Scope `openid` not requested or OIDC not enabled | Check scopes and OIDC provider configuration |
| API returns 401 | Wrong issuer, signature, audience, expiry, or token type | Check validators and discovery/JWKS |
| API returns 403 | Valid token but missing scope/permission | Check scope mapping and policy |
| Browser reports CORS | Token/API endpoint does not allow lab origin | Allow exact origin only; do not use wildcard with credentials |
| PKCE always fails | Wrong Base64URL padding/encoding or challenge computed on wrong bytes | Use ASCII verifier, SHA-256, unpadded Base64URL |
| Code leaked via logs | Callback query or HTTP access log writes raw URL | Redact `code` query param, trim callback logging, and clear URL |

Do not fix `invalid_grant` by disabling PKCE or bypassing redirect URI checks. Identify the exact mismatch in the transaction and fix the client or AS.

## 15. Extensions After Completion

Once the basic flow works, extend one step at a time:

1. **Confidential BFF:** authenticate the client at the token endpoint while also using PKCE.
2. **Refresh token rotation:** issue a new refresh token, detect reuse, and revoke the token family per policy.
3. **Opaque access token:** replace JWTs with opaque tokens and add an introspection adapter.
4. **Revocation:** implement logout/revoke and measure propagation delay to the Resource Server.
5. **Sender-constrained token:** experiment with mTLS or DPoP to reduce replayability of stolen Bearer tokens.
6. **Multi-tenant:** add tenant binding and test that a tenant A token cannot access tenant B data.
7. **Observability:** measure validation accepted/rejected/errors, introspection latency, and reason codes; never put tokens/subjects in metric labels.

Each extension must have its own tests. Do not deploy too many changes simultaneously and then verify with only a single successful login.

## 16. Project Handover Report

Create a short report containing:

- Architecture diagram and sequence flow.
- Registered client configuration, redirect URI, grants, scopes, and PKCE policy.
- How verifier/challenge/state/nonce are generated.
- Redacted examples of authorization and token requests.
- Resource Server configuration: issuer, audience, and scopes.
- Results table for P01–P26, including reasons for failing cases.
- How tokens/codes/verifiers are stored and redacted.
- Remaining lab limitations and hardening steps before production.

Do not attach access tokens, refresh tokens, ID tokens, authorization codes, verifiers, client secrets, or private keys to the report.

### Core Principles

**Authorization Code** delivers a temporary credential via redirect; **PKCE** binds code exchange to the client that created the verifier; **state** protects the callback transaction; **nonce** binds the ID token in OIDC; **audience and scope** restrict permitted APIs and actions. Only when these layers are independently enforced and tested does the login flow resist code theft, replay, and token misuse.

### Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/)
- [Spring Security OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html)
