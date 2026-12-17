# Executing Authorization Code with PKCE

## Practice Objectives

In this practice, learners configure an OAuth 2.0/OIDC client and complete the Authorization Code Flow with Proof Key for Code Exchange (PKCE). You will create a login transaction, generate `code_verifier` and `code_challenge`, send an authorization request, handle the callback, exchange the authorization code at the token endpoint, and verify the result before creating an application session.

Upon completion, you can:

- Distinguish the Authorization Code Flow from sending access tokens directly through the browser.
- Generate a random PKCE verifier and compute the challenge using `S256`.
- Bind `state`, OIDC `nonce`, issuer, and redirect URI to a single transaction.
- Execute an authorization request with `response_type=code`.
- Handle success or error callbacks without leaking the authorization code.
- Exchange the code using the exact `redirect_uri` and `code_verifier` at the chosen issuer's token endpoint.
- Verify the ID token and distinguish an ID token from an access token.
- Test cases with invalid verifier, state, nonce, issuer, redirect URI, and code replay.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module focuses on distinguishing OAuth 2.0 for authorization from OpenID Connect for authentication, then covers authorization code, PKCE, scope, access token, ID token, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications. The practical content uses general procedures and protocols, independent of Java, Spring, or Spring Security.

## 1. Preparing the Practice Environment

You need a testing authorization server/OpenID Provider (OP), a registered client, and a callback endpoint you control. You may use a provider sandbox or an internal OP. Do not practice using production accounts or real user data.

Prepare the following information from your administrator or client registration configuration:

| Information | Illustrative Example | Usage |
|---|---|---|
| Issuer | `https://identity.example.test/tenant-lab` | Identifies the trusted OP and retrieves metadata. |
| Client ID | `practice-client` | Identifies the registered application. |
| Client type | Public native client or confidential web client | Determines how the client authenticates at the token endpoint. |
| Redirect URI | `https://app.example.test/oidc/callback` | Callback must be pre-registered and match exactly. |
| Authorization endpoint | Retrieved from Discovery metadata | Receives the authorization request. |
| Token endpoint | Retrieved from Discovery metadata | Exchanges the authorization code for tokens. |
| JWKS URI | Retrieved from Discovery metadata | Retrieves public keys to verify the ID token signature. |
| Scope | `openid profile email` | Requests OIDC authentication and required profile claims. |

All hostnames and values in this lesson are placeholders. Replace them with the metadata and client registration of your lab environment. Do not guess endpoints by appending `/authorize` or `/token` to the issuer if the provider publishes metadata.

### Choosing the Right Client Type

**Public clients** run in environments that cannot reliably keep secrets, such as native mobile apps, desktop apps, or browser-based SPAs. Do not embed a client secret into a public application; users can extract it from binaries, bundles, or runtime.

**Confidential clients** have a backend or controlled execution environment capable of protecting client credentials, such as a web application with a server-side callback handler. Client authentication at the token endpoint is performed using a registered method such as `client_secret_basic`, `private_key_jwt`, or mTLS, depending on the provider and policy.

PKCE is useful for both public and confidential clients. For public clients, PKCE is a critical control to bind the code to the client instance that initiated the transaction. Confidential clients must still authenticate per configuration and should use PKCE for additional protection of the authorization code.

## 2. Understanding the Flow Before Execution

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant B as Browser / External User-Agent
    participant AS as Authorization Server / OP
    participant API as Resource Server
    U->>C: Choose sign in
    C->>C: Create state, nonce, and PKCE verifier/challenge
    C->>B: Navigate authorization request
    B->>AS: response_type=code + PKCE challenge
    AS->>U: Authenticate and request consent if needed
    U->>AS: Complete login/consent
    AS-->>B: Redirect to callback with code and state
    B->>C: Callback
    C->>C: Verify state and transaction
    C->>AS: Token request + code_verifier
    AS->>AS: Verify code, client, redirect URI, and PKCE
    AS-->>C: Access token and ID token if OIDC
    C->>C: Verify ID token, create application session
    C->>API: Call API using access token
    API-->>C: Authorized result
```

The Authorization Code Flow splits into two legs. The browser receives the authorization code via redirect; the client exchanges the code directly with the token endpoint over a TLS connection. Access tokens and refresh tokens (if any) are returned in the token endpoint response and do not need to appear in the redirect URL.

PKCE creates a binding between the authorization request and the token request. The client generates a secret `code_verifier` for the transaction; sends the derived `code_challenge` in the authorization request; and after the callback sends the original verifier in the token request. The authorization server exchanges the code only if the verifier matches the stored challenge.

## 3. Generating the PKCE Verifier and Challenge

### 3.1. Creating `code_verifier`

`code_verifier` is a cryptographically random string, 43 to 128 characters long, using the unreserved character set per RFC 7636. You must use the platform's cryptographically secure random number generator—do not use timestamps, usernames, UUIDs of unclear entropy quality, or fixed values.

Illustrative example of a verifier:

```text
code_verifier = "m3pVx7Qn...random-value-generated-for-this-transaction..."
```

The example value is shortened for readability; a real verifier must meet the length and entropy requirements of the standard. Each authorization transaction needs a fresh verifier. Do not reuse verifiers across logins, tabs, users, or devices.

### 3.2. Computing `code_challenge` with S256

The recommended method is `S256`:

\[
\text{code\_challenge} = \operatorname{BASE64URL\_NOPAD}(\operatorname{SHA256}(\operatorname{ASCII}(\text{code\_verifier})))
\]

Procedure:

1. Convert the verifier into ASCII bytes.
2. Compute SHA-256 over those bytes.
3. Encode the result using URL-safe Base64.
4. Strip trailing `=` padding characters.

Do not send `code_verifier` in the authorization request. Send only the challenge. Do not use `plain` in new implementations when `S256` can be used; `plain` exposes the verifier directly in the authorization request.

Pseudocode:

```text
verifier = secureRandomUnreservedString(length = 64)
digest = SHA256(ASCII(verifier))
challenge = BASE64URL_WITHOUT_PADDING(digest)

storeInTransaction(verifier, challenge, state, nonce, issuer, redirectUri)
```

Store the verifier in a secure transaction store bound to the browser/session or transaction reference. Do not place the verifier into URLs, JavaScript-readable cookies, analytics, telemetry, or logs.

### 3.3. Self-Checking PKCE Before Calling the OP

Before starting the flow, verify:

- The verifier is generated by a cryptographically secure random generator.
- The verifier length is between 43 and 128 characters.
- The verifier contains only valid characters.
- The challenge is computed from that exact verifier using SHA-256 and unpadded Base64URL.
- `code_challenge_method` is `S256`.
- The verifier belongs to a single transaction and is deleted/marked consumed after completion or expiration.

If the client cannot persist the verifier between the authorization request and callback, fix transaction storage; do not pass the verifier through the URL as a workaround.

## 4. Creating the Login Transaction

Before redirecting the browser, the client creates a new transaction. At a minimum, the transaction must bind:

- A random, single-use `state` to link the callback with the initial request.
- A random `nonce` if performing OIDC authentication.
- The PKCE `code_verifier` and `code_challenge`.
- The expected issuer and token endpoint.
- The selected Client ID, redirect URI, and scope.
- Browser session or transaction binding.
- Creation timestamp, TTL, and pending/processing/consumed status.

Example internal data structure:

```json
{
  "transaction_id": "tx-lab-001",
  "state": "random-state-for-this-login",
  "nonce": "random-oidc-nonce-for-this-login",
  "code_verifier": "secure-random-verifier-held-server-side",
  "code_challenge": "base64url-sha256-challenge",
  "code_challenge_method": "S256",
  "issuer": "https://identity.example.test/tenant-lab",
  "client_id": "practice-client",
  "redirect_uri": "https://app.example.test/oidc/callback",
  "status": "pending"
}
```

This is an illustrative internal structure, not a standard OAuth object. If the application uses OAuth 2.0 solely for authorization and does not require OIDC authentication, do not arbitrarily add an OIDC `nonce` as if it were mandatory for all OAuth flows.

## 5. Building the Authorization Request

For the OIDC Authorization Code Flow, the authorization request typically includes these parameters:

| Parameter | Sample Value | Meaning |
|---|---|---|
| `response_type` | `code` | Requests an authorization code. |
| `client_id` | `practice-client` | Registered client. |
| `redirect_uri` | Registered callback URI | Where the OP returns the response. |
| `scope` | `openid profile email` | `openid` requests OIDC; other scopes request corresponding claims. |
| `state` | Transaction random value | Binds the callback to the request. |
| `code_challenge` | S256-computed challenge | PKCE challenge. |
| `code_challenge_method` | `S256` | Challenge derivation algorithm. |
| `nonce` | Transaction random value | Binds the ID token to the authentication request. |

Logical URL example (URL-encode values when constructing an actual request):

```http
GET /authorize?
  response_type=code&
  client_id=practice-client&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&
  scope=openid%20profile%20email&
  state=STATE_VALUE&
  code_challenge=CHALLENGE_VALUE&
  code_challenge_method=S256&
  nonce=NONCE_VALUE HTTP/1.1
Host: identity.example.test
```

The authorization endpoint must be obtained from Discovery metadata or verified configuration. In a real request, parameters are sent in the query string of the authorization endpoint; the example above wraps lines for readability.

The client may add `prompt`, `login_hint`, `max_age`, or provider-specific parameters when needed and supported. Do not use optional parameters to replace core security checks. Do not send a client secret in the authorization URL.

### Pre-Navigation Checks

- The issuer is a configured, trusted issuer.
- The authorization endpoint belongs to that issuer and comes from verified metadata.
- Client ID and redirect URI match the registration.
- `state` is fresh and does not collide with pending transactions.
- `code_challenge` is computed from the stored verifier.
- `code_challenge_method=S256`.
- For OIDC, a fresh `nonce` is bound to the transaction.
- Scopes are minimal and fit the purpose.

## 6. User Authentication and OP Callback Response

The browser navigates to the OP. The OP authenticates the user and may enforce MFA, consent, Conditional Access, or custom policies. Upon completion, the OP redirects back to the registered URI.

A successful callback generally looks like:

```http
GET /oidc/callback?code=AUTHORIZATION_CODE&state=STATE_VALUE&iss=https%3A%2F%2Fidentity.example.test%2Ftenant-lab HTTP/1.1
Host: app.example.test
```

The `iss` parameter in the authorization response may be provided per RFC 9207 to identify the authorization server. If the provider supports it and the client uses this mechanism, compare `iss` with the issuer bound in the transaction before sending the code to the token endpoint. In multi-issuer clients, authorization server mix-up defenses must be in place; do not pick the token endpoint arbitrarily from the callback.

The OP may also return an error:

```http
GET /oidc/callback?error=access_denied&state=STATE_VALUE HTTP/1.1
Host: app.example.test
```

The client must check `state` on both success callbacks and error callbacks. Do not skip state validation merely because the response contains `error`.

### Callback Handling

1. Parse the callback according to the response mode, rejecting missing required parameters or conflicting duplicates.
2. Look up the transaction by state and verify it is still pending and unexpired.
3. Verify browser/session binding per design.
4. Check the authorization response issuer if required by profile/policy.
5. Atomically mark the transaction as processing to prevent callback replay/races.
6. If there is an OAuth error, consume the transaction and display a safe error.
7. If successful, extract the code and proceed to token exchange.

Do not log the raw callback URL because it may contain the authorization code and state. Do not create an authenticated session at this step; wait until token exchange and ID token verification complete.

## 7. Exchanging the Authorization Code at the Token Endpoint

The client sends a token request over TLS to the exact token endpoint bound to the issuer in the transaction.

Example request:

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=practice-client&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&
code_verifier=ORIGINAL_CODE_VERIFIER
```

For a confidential client, the request must also authenticate the client using its registered method, such as HTTP Basic client authentication or `private_key_jwt`. Do not put the secret in the body if the provider does not require that method; do not arbitrarily change client authentication methods across environments.

The token request must ensure:

- `grant_type=authorization_code`.
- The code matches the callback and has not been used.
- `redirect_uri` matches the URI used in the authorization request per the authorization server's rules.
- `code_verifier` matches the initial `code_challenge`.
- Client authentication is valid if the client is confidential.
- The token endpoint belongs to the issuer bound to the transaction.

Authorization codes typically have a short lifetime and can only be exchanged once. Do not retry infinitely. If the request times out and the client does not know whether the server processed the code, handle the indeterminate state per the provider contract; starting a new authorization transaction may be required.

## 8. Reading the Token Response

An OIDC token response may look like:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "openid profile email",
  "id_token": "SIGNED_ID_TOKEN",
  "refresh_token": "REFRESH_TOKEN_IF_ISSUED"
}
```

The actual response depends on the grant, scope, client registration, and policy. A refresh token is not always issued. If DPoP is used, `token_type` and how the token is sent may differ; the client must follow the configured profile.

Distinguish:

- **ID token:** OIDC assertion of the user authentication result, intended for the OIDC client.
- **Access token:** credential presented to a resource server to access APIs.
- **Refresh token:** credential used at the token endpoint to request new access tokens per grant/policy; must be tightly protected.

Do not use an ID token to call APIs. Do not assume an access token is always a JWT whose claims can be read; it may be an opaque token. Clients usually do not need to decode access tokens themselves; the resource server verifies them and enforces authorization policy.

## 9. Verifying the ID Token Before Creating a Session

If the response includes an ID token, the OIDC client must verify it according to OIDC Core and the active profile. At a minimum, check:

1. **Signature:** verify using a public key from the trusted issuer's JWKS URI; algorithm must be in the allowlist.
2. **Issuer (`iss`):** exact match with the transaction's issuer.
3. **Audience (`aud`):** contains the application's client ID.
4. **Authorized party (`azp`):** check when applicable, especially with multiple audiences per OIDC rules.
5. **Time:** `exp` has not expired; check `iat` and other time claims per profile/clock policy.
6. **Nonce:** the `nonce` claim matches the exact nonce stored in the transaction if the request sent a nonce.
7. **Other conditions:** check `auth_time`, `acr`, `amr`, `at_hash`, or required claims when demanded by the application/profile.

Only after the token is valid and the transaction is confirmed should the application create an authenticated session. The session ID should be rotated after authentication to mitigate session fixation.

Do not simply decode the JWT and trust its payload. Decoding does not verify the signature. Do not dynamically fetch keys from `jku`/`x5u` supplied by the token header; use the JWKS URI bound to the trusted issuer.

## 10. Using the Access Token to Call the Resource Server

After processing the token response, the client sends the access token to the target API as required by the token type. For a Bearer token:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_VALUE
```

The resource server validates the token according to its profile, including issuer, audience, signature or introspection, expiration, scope/permission, and business policy. The API must reject tokens with the wrong audience or insufficient permissions even if the signature is valid.

Do not send access tokens to arbitrary hosts, analytics URLs, or logs. The client must only send tokens to configured trusted resource servers. Use TLS and restrict where tokens are stored based on application type.

## 11. Storing and Closing the Transaction

When the flow succeeds:

- Atomically mark the transaction consumed.
- Delete `code_verifier` from storage once no longer needed.
- Do not retain the authorization code after a successful exchange.
- Only retain tokens as needed and permitted by policy; prefer storage suited to the client type.
- Do not write raw tokens, verifiers, codes, cookies, or private keys to logs.
- Create a new application session and bind it to the verified identity.

When the flow fails or the user cancels:

- Consume or cancel the transaction so the state/code cannot be reused.
- Delete the verifier and nonce according to transaction lifecycle.
- Do not create an authenticated session.
- Display a message that contains no codes, tokens, or sensitive information.

For native apps, use an OS-managed external user-agent/browser rather than embedding the OP's login form in a custom webview. Redirect URIs must be properly registered and protected; claimed HTTPS links / App Links / Universal Links can help bind callbacks to the app. PKCE does not replace domain association verification or state validation.

## 12. Step-by-Step Hands-On Exercises

### Exercise A — Generate PKCE Material

1. Generate a new verifier using a secure random generator.
2. Verify length and character set.
3. Compute the challenge using S256.
4. Store the verifier in the transaction store.
5. Generate a fresh state and OIDC nonce.
6. Verify that the verifier does not appear in the authorization URL or logs.

**Expected result:** a pending transaction exists with the verifier, challenge, state, nonce, and issuer/redirect URI properly bound.

### Exercise B — Send the Authorization Request

1. Read the issuer and endpoints from verified Discovery metadata.
2. Build a `response_type=code` request.
3. Add client ID, redirect URI, scope, and state.
4. Add `code_challenge` and `code_challenge_method=S256`.
5. If OIDC, add nonce.
6. Open the request in the browser/external user-agent.
7. Complete authentication using a lab account.

**Expected result:** the OP redirects to the registered callback and returns the code with the matching state.

### Exercise C — Handle the Callback

1. Parse the callback.
2. Look up the transaction by state.
3. Verify state, TTL, browser binding, and response issuer when applicable.
4. Confirm the transaction has not been consumed.
5. Do not create a session at this step.
6. Hold the code in secure processing memory to send the token request; do not log the code.

**Expected result:** a valid callback transitions the transaction to processing; an invalid callback is rejected before token exchange.

### Exercise D — Exchange the Code

1. Send the token request to the right token endpoint.
2. Use the code from the callback.
3. Send the exact redirect URI.
4. Send the original `code_verifier`.
5. Authenticate the confidential client if applicable.
6. Inspect the token response and handle errors per OAuth error codes.

**Expected result:** the token endpoint accepts the valid code/verifier and returns a token response matching the registration.

### Exercise E — Verify the ID Token and Create a Session

1. Fetch JWKS from the trusted issuer.
2. Verify the signature and algorithm.
3. Check `iss`, `aud`, `azp` when applicable, `exp`, `iat`, and nonce.
4. Check additional claims required by the application.
5. Rotate the session ID and create an authenticated session.
6. Consume the transaction and delete the verifier.

**Expected result:** only a valid ID token creates a session; invalid tokens do not create a session.

## 13. Negative Testing and Failure Scenarios

A practice exercise is only complete when you prove the system rejects invalid requests.

| ID | Test | Expected Result |
|---|---|---|
| PKCE-01 | Use the right verifier matching the initial challenge | Token endpoint accepts if other conditions are valid. |
| PKCE-02 | Use a verifier wrong by one character | Token endpoint rejects; no tokens issued. |
| PKCE-03 | Omit `code_verifier` in the token request | Rejected when the transaction requires PKCE. |
| PKCE-04 | Use a verifier from another transaction | Rejected. |
| PKCE-05 | Use `code_challenge_method=plain` under a client policy requiring S256 | Client refuses to send or OP rejects per policy. |
| ST-01 | Callback missing state | Rejected; do not call token endpoint. |
| ST-02 | Callback has mismatched state | Rejected; do not create session. |
| ST-03 | Callback state already used | Replay rejected. |
| ST-04 | Callback state belongs to another browser session | Rejected per transaction binding. |
| ISS-01 | Authorization response issuer differs from transaction | Rejected before token exchange when issuer identification applies. |
| ISS-02 | ID token has wrong `iss` | OIDC client rejects. |
| NONCE-01 | ID token nonce matches request | Passes if all other checks pass. |
| NONCE-02 | ID token nonce wrong or missing when request sent nonce | ID token rejected. |
| AUD-01 | ID token audience does not contain client ID | Rejected. |
| SIG-01 | ID token invalid signature or key not from trusted issuer | Rejected. |
| CODE-01 | Reuse an already-exchanged authorization code | Token endpoint rejects. |
| REDIRECT-01 | Token request uses a different redirect URI than authorization request | Token endpoint rejects per code/client binding. |
| CLIENT-01 | Confidential client uses wrong client authentication | Token endpoint rejects. |
| SESSION-01 | Invalid callback attempts to create a session | Test must fail; no authenticated session created. |

Do not use production tokens or real accounts to construct test cases. Use dedicated test clients/tenants and simulated data.

## 14. Common Error Troubleshooting

| Error | Possible Cause | Resolution |
|---|---|---|
| `invalid_request` | Missing/malformed parameter or invalid encoding. | Compare request against metadata and client registration. |
| `unauthorized_client` | Client is not permitted to use the grant/flow. | Check client type and enabled grants. |
| `invalid_client` | Invalid client authentication. | Check credentials and client authentication method. |
| `invalid_grant` | Code expired, already used, wrong redirect, or wrong PKCE verifier. | Create a new transaction; do not infinitely retry an old code. |
| `invalid_scope` | Invalid or unauthorized scope. | Request registered scopes permitted by consent/policy. |
| `access_denied` | User denied or policy blocked. | Consume transaction, display safe message. |
| `use_dpop_nonce` | Server requires a DPoP proof with a nonce. | Generate a new proof with the server-provided nonce; applies only when using DPoP. |
| ID token validation failure | Invalid signature, issuer, audience, time, or nonce. | Do not create a session; inspect issuer/JWKS/transaction. |

Do not log raw responses containing codes or tokens for diagnostics. Log error codes, correlation IDs, issuer/client references, and safe transaction references.

## 15. Implementation Mistakes to Avoid

| Mistake | Risk | Correct Practice |
|---|---|---|
| Using a static verifier | Attackers can reuse the challenge/verifier. | Generate a fresh verifier for each transaction. |
| Using `plain` instead of S256 | Verifier may leak in the authorization request. | Use S256. |
| Sending the verifier in the URL | Verifier can leak via browser history, proxies, or referrer. | Only send the verifier at the token endpoint. |
| Not checking state | CSRF or callback injection. | Random state bound to transaction, TTL, and one-time use. |
| Sharing one state across tabs | Crossed callbacks or overwritten transactions. | One state/transaction per authorization request. |
| Not verifying nonce | ID token replay/injection may be accepted. | Match nonce against transaction after verifying token. |
| Choosing token endpoint from callback arbitrarily | Authorization server mix-up or SSRF. | Use the endpoint bound to the issuer in the transaction. |
| Trusting ID token merely because JWT decodes | Payload could be altered or token forged. | Verify signature, issuer, audience, time, and nonce. |
| Using ID token to call APIs | Confuses authentication with authorization. | Send an access token with the right audience to the resource server. |
| Embedding client secret in mobile/SPA | Secret can be extracted. | Public clients do not use client secrets; use PKCE. |
| Logging callback URLs or token responses | Leaks codes, tokens, state, or PII. | Redact sensitive data and log only safe metadata. |
| Creating session before verifying ID token | Invalid callbacks could create sessions. | Create a session only after all validation succeeds. |

## 16. Practice Completion Criteria

Mark complete once you demonstrate all of the following in a lab environment:

- [ ] Client registration and redirect URI are confirmed.
- [ ] Issuer, authorization endpoint, token endpoint, and JWKS URI are taken from trusted sources.
- [ ] Each login generates a fresh `code_verifier`, `state`, and OIDC `nonce` when needed.
- [ ] `code_challenge` is computed with S256 and unpadded Base64URL.
- [ ] Authorization request uses `response_type=code` and `code_challenge_method=S256`.
- [ ] Callback state is checked before token exchange.
- [ ] Response issuer is checked per active multi-issuer profile/policy.
- [ ] Token request sends the matching code, redirect URI, and verifier.
- [ ] Confidential client authentication is performed per registration if applicable.
- [ ] ID token is verified for signature, issuer, audience, time, and nonce.
- [ ] Access token is used for a resource server with the right audience.
- [ ] Callbacks with wrong state/issuer, wrong verifier, and code replay are all rejected.
- [ ] Invalid callbacks do not create authenticated sessions.
- [ ] Codes, verifiers, tokens, cookies, and secrets do not appear in logs.
- [ ] Transactions are consumed and verifiers are deleted per lifecycle.

## Self-Check

1. Why does the Authorization Code Flow pass the code through the browser but exchange tokens directly at the token endpoint?
2. How are `code_verifier` and `code_challenge` related?
3. Why should `S256` be used instead of `plain`?
4. How do public clients and confidential clients differ when calling the token endpoint?
5. How does `state` protect the callback and why does each tab need its own transaction?
6. Where is the OIDC `nonce` checked? How does it differ from `state`?
7. Why must the token endpoint receive the exact `redirect_uri` used in the authorization request?
8. Why must an ID token not be used in place of an access token to call an API?
9. Which checks must pass before the application creates an authenticated session?
10. When a token request times out with an unknown result, why should the authorization code not be retried infinitely?

Authorization Code with PKCE establishes a clear path from authorization request to token exchange: the client creates a secret verifier, sends the challenge, receives the code via a verified callback, and exchanges the code using the original verifier at the right token endpoint. The result is used only after verifying each token for its intended purpose: the ID token for client authentication, the access token for the resource server. The lab is complete when both the success flow and cases with invalid state, nonce, issuer, verifier, or code are handled safely.
