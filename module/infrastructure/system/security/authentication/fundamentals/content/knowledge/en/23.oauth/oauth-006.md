# Authorization Code — The Authorization Code Grant Flow

## 1. What Is an Authorization Code?

The **Authorization Code Grant** is an OAuth 2.0 flow in which an application redirects the user to the Authorization Server to sign in and grant access permissions, receives an **authorization code** via redirect, and exchanges the code for tokens at the token endpoint. The code is a short-lived, single-use credential; it is not an access token and must never be used directly to call APIs.

Example: a user wants a third-party photo management app to read albums from a storage service. The app redirects the browser to the storage service's Authorization Server. The user signs in and agrees to grant album read permission. The Authorization Server redirects the browser back to the registered callback with an authorization code. The app's backend sends the code to the token endpoint, authenticates the client per its application type, and receives an access token. The app uses the access token to call the album API within the granted scope.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, Authorization Code connects IdP authentication results with tokens, sessions, federation, and authorization. OAuth delegates resource access permissions; OAuth itself does not define a user login protocol. When identity authentication information is needed, systems typically use OpenID Connect (OIDC) built on OAuth 2.0.

### Learning Objectives

After this lesson, learners can:

- Explain the role of the authorization code and OAuth components.
- Describe the complete Authorization Code flow from authorization request to token exchange.
- Distinguish public clients and confidential clients.
- Explain PKCE, state, redirect URIs, and how they mitigate different attack types.
- Validate access tokens for audience, scope, issuer, and lifetime at the resource server.
- Distinguish OAuth authorization from OIDC authentication.
- Identify code interception, injection, replay, redirect abuse, mix-up, and token leakage.
- Design flows for web apps, SPAs, and native apps with appropriate token lifecycles.

## 2. Roles in Authorization Code Flow

| Component | Role |
|---|---|
| Resource Owner | Entity with authority to grant resource access; usually a user |
| Client | Application wanting to access resources on behalf of the resource owner |
| Authorization Server (AS) | Authenticates users, collects consent/policy, and issues authorization codes/tokens |
| Resource Server (RS) | API protecting resources and validating access tokens |
| User Agent | Browser or system browser redirecting between client and AS |
| Redirect URI / callback | Registered endpoint where AS returns the authorization result to the client |
| Token Endpoint | Endpoint the client calls to exchange the authorization code for tokens |

Example: a calendar app wants to read a user's schedule. The user is the Resource Owner, the calendar app is the Client, the calendar provider operates the Authorization Server and Resource Server, and the browser is the User Agent. A callback address such as `https://calendar-app.example/callback` must be registered; the token endpoint is where the client exchanges the code for tokens.

The client does not need to know the user's password at the calendar service. The user signs in directly at the Authorization Server; the client only receives the authorization result per protocol.

## 3. Overall Authorization Code Flow

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Choose to connect account
    C->>C: Generate state and PKCE verifier/challenge
    C->>U: Redirect to authorization endpoint
    U->>AS: Authorization request
    AS->>U: Sign in and consent if needed
    U->>AS: Complete authentication / agreement
    AS-->>U: Redirect callback with code and state
    U->>C: Send callback
    C->>C: Verify state and transaction
    C->>AS: POST token request + code_verifier
    AS->>AS: Validate code, client, redirect URI, and PKCE
    AS-->>C: Access token and possibly refresh token
    C->>RS: API request + access token
    RS->>RS: Verify token and authorization
    RS-->>C: Permitted resources
    C-->>U: Display result
```

The flow has two primary channels:

1. **Front channel:** the browser is redirected to the Authorization Server and back to the callback. The authorization code appears in the browser response.
2. **Back channel:** the client calls the token endpoint directly over TLS to exchange the code for tokens. Access tokens do not need to pass through browser URLs in a typical web server flow.

Separating the code from the access token reduces token exposure through browser history, URLs, referrers, and intermediary component logs. However, the code itself remains a sensitive credential; callbacks must be protected and codes exchanged properly.

## 4. Detailed Steps

### Step 1 — Client Registration

Before using OAuth, the client is registered with the Authorization Server. Configuration typically includes:

- `client_id` issued by the Authorization Server.
- Client type: public or confidential.
- Exact permitted redirect URIs.
- Permitted grant types and response types.
- How the client authenticates at the token endpoint if it is a confidential client.
- Scopes and resources/audiences permitted to be requested.
- Refresh token, consent, logout policies, and additional constraints.

Client ID is a public identifier, not a secret. Client secret is a confidential client credential and must be protected as a secret.

### Step 2 — Build Authorization Request

When the user selects "Connect account," the client creates a login transaction and redirects the browser to the authorization endpoint. An Authorization Code request typically includes these parameters:

| Parameter | Purpose |
|---|---|
| `response_type=code` | Requests an authorization code |
| `client_id` | Identifies the registered client |
| `redirect_uri` | Registered callback address |
| `scope` | Requested access permissions |
| `state` | Binds the callback to the transaction/browser session and prevents CSRF |
| `code_challenge` | PKCE value derived from the code verifier |
| `code_challenge_method=S256` | Specifies SHA-256 for PKCE |
| `resource` (if supported) | Specifies the target resource/audience for the requested token |

`state` must be unpredictable, bound to the pending browser session or transaction, and validated at the callback. Never reuse a fixed value across logins.

### Step 3 — User Authenticates and Grants Permissions

The Authorization Server verifies the user using its own mechanism: password, MFA, passkey, certificate, federation, or existing session. OAuth does not prescribe which factor must be used.

After authentication, the Authorization Server applies consent and policy:

- Which client is requesting permissions?
- Which scopes are requested?
- Is the user authorized to grant those scopes?
- Is step-up/MFA or reauthentication required?
- Are there tenant, device, risk, or resource policies?

The user may partially approve or deny. The client must handle both successful outcomes and errors/denials.

### Step 4 — Authorization Server Returns Code

If the request is approved, the Authorization Server redirects the browser to the registered redirect URI, typically with `code` and `state`.

The authorization code must be:

- Randomly generated, containing no personal information or inferable token data.
- Short-lived.
- Single-use.
- Bound to the requesting client.
- Bound to the corresponding redirect URI per protocol.
- Bound to the PKCE challenge if the request used PKCE.

The code is sensitive data. Never write codes into application logs, analytics, crash reports, or transmit them over unprotected channels.

### Step 5 — Client Validates Callback

When the callback arrives, the client must:

1. Locate the login transaction matching the browser session.
2. Compare the returned `state` against the stored value; reject if missing or mismatched.
3. Check for OAuth errors such as `access_denied` after verifying the transaction.
4. Verify the response came from the expected Authorization Server; with multiple issuers, prevent mix-up.
5. Check that the transaction has not expired or been used and the redirect/callback matches the flow.
6. Only then use the code to call the token endpoint.

Never take a `state` value sent by the client and compare it against itself; the expected state must come from the transaction stored before redirecting.

### Step 6 — Exchange Code for Tokens

The client sends an HTTP POST over TLS to the token endpoint. The request typically contains:

- `grant_type=authorization_code`
- `code`
- `redirect_uri` identical to the URI used in the authorization request
- `client_id` when required by the profile
- `code_verifier` if PKCE was used
- Client authentication if confidential, using the registered method

The Authorization Server checks that the code is unexpired/unused, the client matches, the redirect URI matches, the PKCE verifier is valid, and client authentication is valid if needed. On success, the AS returns an access token and possibly a refresh token.

### Step 7 — Call Resource Server

The client sends the access token to the API via the `Authorization: Bearer ...` header if the token type is Bearer. The Resource Server must validate the token according to its token type and policy, including issuer, audience/resource, expiry, scope/permissions, and revocation status when required.

Never merely check that a token "exists" or decode a JWT and trust its payload. A valid token with the wrong audience or scope must not be accepted for the current API.

## 5. PKCE — Protecting the Authorization Code

**Proof Key for Code Exchange (PKCE)** adds a per-transaction ephemeral secret for each authorization transaction, helping prevent an attacker from exchanging an intercepted authorization code for tokens if they lack the code verifier.

PKCE is especially important for public clients like SPAs and native apps, because those apps cannot reliably hold a long-lived client secret. Today, PKCE should be used with Authorization Code for both public and confidential clients.

### Generating PKCE

1. Client generates a random `code_verifier`, 43–128 characters long using standard-permitted characters.
2. Computes `code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))`, stripping `=` padding.
3. Sends `code_challenge` and `code_challenge_method=S256` in the authorization request.
4. When exchanging the code, sends `code_verifier` at the token endpoint.
5. The Authorization Server recomputes the challenge and compares it against the challenge bound to the code.

```text
code_verifier  = random high-entropy string
code_challenge = BASE64URL-ENCODE(SHA256(code_verifier))

Authorization request:
  code_challenge=<code_challenge>
  code_challenge_method=S256

Token request:
  code_verifier=<original code_verifier>
```

Do not use `plain` if `S256` can be used. Never derive verifiers from username, timestamp, session ID, or fixed strings.

### What Does PKCE Prevent?

Suppose an attacker obtains the authorization code from a callback URL, browser history, logs, or a misconfigured native app. The attacker still cannot exchange the code without the verifier retained by the client in the original transaction. PKCE binds the code to the client instance that initiated the request.

PKCE does not replace:

- `state` for CSRF protection and binding the callback to the browser transaction.
- Client authentication for confidential clients.
- Validation of issuer, redirect URI, audience, or scope.
- Callback endpoint protection and XSS/malware defense on the client itself.

If an attacker steals both the code and the verifier or controls the client's browser/session, PKCE alone is no longer sufficient.

## 6. State, Nonce, and Issuer Binding

These values serve distinct goals and must not be used interchangeably.

| Mechanism | Where Used | Primary Protection |
|---|---|---|
| `state` | OAuth authorization request and callback | Binds response to transaction/browser session, mitigates CSRF and login CSRF |
| PKCE | Authorization request and token exchange | Proves client holds the verifier matching the challenge, mitigates code interception |
| `nonce` | OpenID Connect authentication request and ID token | Binds ID token to the request, mitigates token substitution/replay |
| `iss` response parameter or issuer-specific callback | Federation/multi-issuer flows when supported | Identifies which issuer the authorization response came from, mitigates mix-up |

In pure OAuth, `nonce` is not a general mandatory parameter of the Authorization Code Flow; it belongs to OIDC when used per profile. If an application uses OIDC, it must generate and validate nonce per protocol.

### Why Is Issuer Binding Necessary?

A client supporting multiple Authorization Servers can be tricked into feeding an authorization response from issuer A into a transaction for issuer B. If the client sends the code to the wrong token endpoint or verifies tokens with the wrong key, an OAuth mix-up can occur.

Measures:

- Bind the selected issuer into the server-side transaction before redirecting.
- Verify the issuer in the authorization response via supported mechanisms (such as the `iss` response parameter per RFC 9207) or use a dedicated redirect URI per issuer.
- Exchange codes only at the token endpoint of the issuer bound to that transaction.
- Never read issuer/JWKS/token endpoints from untrusted query parameters.

## 7. Public Clients and Confidential Clients

| Characteristic | Confidential Client | Public Client |
|---|---|---|
| Can protect long-term credentials? | Yes, if server environment is properly managed | Cannot guarantee secrecy of a client secret |
| Examples | Web app with backend, server-side service | SPA running in browser, mobile/desktop app |
| Client authentication | Typically authenticates at token endpoint via registered method | Does not rely on static client secrets |
| PKCE | Recommended | Required in modern deployments |
| Token storage | Backend/secure server-side storage when appropriate | Memory/secure storage per platform and threat model |

### Web Application with Backend

This is typically the right model for sensitive web applications:

- The browser receives only the application's session cookie.
- The backend holds the client secret and PKCE verifier.
- The backend performs code exchange and manages tokens.
- Access/refresh tokens never need to enter browser JavaScript.
- The backend verifies the session and authorization on every request.

### SPA

An SPA is a public client: any secret embedded in JavaScript can be read by users or attackers. SPAs use Authorization Code + PKCE, exact redirect URIs, and controlled token storage. Prefer keeping access tokens in memory where feasible; avoid `localStorage` for long-lived tokens since XSS can read it. If using a backend-for-frontend (BFF), the browser can hold only a session cookie while tokens stay on the backend.

### Native App

Native apps should open the system browser or external user-agent for users to authenticate with the IdP. Use Authorization Code + PKCE. Never embed a client secret in the binary and never use an embedded webview as the IdP login surface because the app could observe user credentials/sessions.

Redirects back to the app can use claimed HTTPS links/universal links or loopback redirects per platform guidance. Custom URI schemes can be registered by other apps; PKCE helps reduce code interception risk, but a safe redirect mechanism should still be chosen.

## 8. Secure Redirect URIs and Callbacks

The redirect URI determines where the Authorization Server sends the authorization response. This is a critical security boundary because the code travels through the browser.

Principles:

- Register exact redirect URIs and match according to Authorization Server rules.
- Avoid broad wildcards, user-controlled domains, or open redirects.
- Never forward the code to a URL taken from a query parameter.
- Use HTTPS for production web callbacks.
- Never use a URI fragment to receive an authorization code.
- Maintain transaction/state and issuer binding when handling callbacks.
- For native apps, use redirect patterns supported by the platform and OAuth best practices.

### Open Redirect

If a client's valid callback supports forwarding onward to an arbitrary URL, an attacker can exploit it to send the browser to their domain along with the code or callback data. Callbacks should terminate the flow, strip the code from the URL after processing, and redirect only to allowlisted internal paths.

### Code Leakage via URLs

Authorization codes typically appear in the callback query string. Because URLs can be recorded in access logs, browser history, monitoring, and `Referer`, callbacks should:

- Avoid loading third-party scripts/images/analytics before processing the code.
- Use `Referrer-Policy: no-referrer` or an appropriately strict policy.
- Redact sensitive query parameters at reverse proxies, APMs, and logs.
- Process the code immediately, then transition to a clean URL via an internal redirect.
- Never include codes in error messages or telemetry.

## 9. How Must Authorization Codes Be Protected?

An authorization code is a temporary credential, yet it can still be stolen and used if bindings are too weak.

| Attribute | Requirement |
|---|---|
| Randomness | Unpredictable and not derivable from user data |
| Lifetime | Short; only long enough for the browser to return and the client to exchange it |
| Usage | Single-use; successful exchange must consume the code atomically |
| Client binding | Only the requesting client may exchange the code |
| Redirect binding | Token request must match the redirect URI per protocol rules |
| PKCE binding | Verifier must match the challenge stored with the authorization request |
| Transport protection | Token endpoint over TLS; code must not appear in public logs |
| Replay protection | Reject already-used, expired, or non-matching transaction codes |

If two concurrent requests try to exchange the same code, only one may succeed. The Authorization Server must ensure marking a code as used is atomic to prevent race conditions.

## 10. Token Response and Using Access Tokens

A conceptual token response might look like:

```json
{
  "access_token": "opaque-or-signed-token",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "optional-refresh-token",
  "scope": "calendar.read"
}
```

Fields depend on the Authorization Server and grant/policy; not every response contains a refresh token. Token endpoints should return `Cache-Control: no-store` and `Pragma: no-cache` headers per token response protection requirements.

### Access Token

An access token represents permissions granted to the client. It can be an opaque token or a self-contained token like a JWT. The Resource Server must know how to validate the token type it receives:

- For JWTs: check signature with trusted keys, allowlisted algorithms, issuer, audience, expiry, scope/claims, and other policies.
- For opaque tokens: use introspection or a state lookup mechanism supported by the Authorization Server.
- Verify the token is intended for the exact API/resource.
- Check permissions on specific actions/resources; scope does not replace fine-grained authorization.

Never place access tokens in query strings. Send them over TLS in the Authorization header per the defined token type.

### Refresh Token

A refresh token is a high-value credential because it can obtain new access tokens. If issued:

- Store in a protected location appropriate to the client type.
- For public clients, use refresh token rotation or sender-constrained refresh tokens per policy.
- Detect reuse of old refresh tokens and handle the token family.
- Bound lifetime, scope, client, and revocation capability.
- Revoke on logout, user offboarding, or compromise detection per policy.

### Token Audience and Resource

An access token intended for `calendar-api` is not automatically accepted by `payroll-api`. The Resource Server must check audience/resource. Never use one broad-permission access token across all services when tokens can be issued per resource with minimal scope.

## 11. OAuth Does Not Equal Login: Role of OIDC

OAuth 2.0 is an **authorization** framework. Authorization Code Flow lets a client obtain an access token to call a resource server. It does not define a universal standard for the client to know who the user is.

OpenID Connect adds an authentication layer on top of OAuth:

- Client requests the `openid` scope.
- Authorization Server/OP issues an ID token.
- RP verifies signature, `iss`, `aud`, `exp`, `nonce`, and OIDC conditions.
- The `sub` claim identifies the user within the issuer's namespace.
- RP may create a local session after verifying the ID token.

Distinction:

| Component | Used For |
|---|---|
| Authorization code | Exchanged for tokens; not direct identity proof |
| Access token | Calling Resource Server within granted scope/audience |
| ID token | User authentication info intended for the OIDC client |
| Refresh token | Requesting new access tokens per policy |

Never send an ID token to an API as an access token. Never arbitrarily extract name/email from an access token to treat it as verified identity; use claims strictly per the corresponding protocol and token profile.

## 12. Attack Types and Countermeasures

| Attack/Flaw | How It Occurs | Countermeasure |
|---|---|---|
| Authorization code interception | Attacker obtains code from callback, logs, browser history, or custom URI scheme | PKCE S256, safe redirects, redaction, and clean callback handling |
| Code injection | Attacker's code injected into victim's transaction | PKCE, state, request correlation, issuer binding |
| CSRF / login CSRF | Attacker causes browser to submit callback not bound to victim's login transaction | Random state, bound to browser session, and verified once |
| OAuth mix-up | Response from another issuer processed under wrong transaction/token endpoint | Issuer binding, `iss` response parameter, or separate redirect URIs |
| Redirect URI manipulation | Code routed to attacker-controlled endpoint | Exact redirect URI, no broad wildcards, no open redirects |
| Authorization code replay | Already-exchanged code is reused | One-time code, short TTL, atomic consumption |
| PKCE downgrade | Client accepts missing PKCE or weak method | Require PKCE S256 per policy, reject requests missing challenge |
| Client secret exposure | Secret embedded in SPA/mobile binary or logs | No secrets for public clients; secrets only in backend/secret manager |
| Token leakage | Token logged, stored in localStorage, URL, or crash reports | Redaction, suitable storage, TTL, rotation, and least privilege |
| Audience confusion | API accepts token issued for another resource | Verify audience/resource and scope |
| Open redirect | Callback forwards onward to untrusted domain | Internal destination allowlist, no arbitrary redirects |
| Refresh token replay | Refresh token stolen and reused | Rotation, reuse detection, revoke token family/sender constraint |

### OAuth Phishing and Consent Abuse

An attacker can build a fake app to get users to grant overly broad scopes, or trick users into signing in on a spoofed page. Display verified app/developer names and requested permissions clearly, minimize scopes, restrict client registration, monitor anomalous consent, and provide ways to revoke granted permissions.

PKCE protects the authorization code during token exchange; it does not prove an app requesting scopes has benign intent. Users and organizations still need consent controls and client identity governance.

## 13. Java Example for Generating State and PKCE S256

The following example uses `SecureRandom` to generate random values and `MessageDigest` to generate the PKCE challenge. In a web app with a backend, store `state` and `codeVerifier` in a server-side transaction bound to the browser session and issuer/client/redirect URI:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

final class OAuthPkce {
    private static final SecureRandom RANDOM = new SecureRandom();

    static String randomUrlSafeValue(int bytes) {
        byte[] value = new byte[bytes];
        RANDOM.nextBytes(value);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(value);
    }

    static String newState() {
        return randomUrlSafeValue(32);
    }

    static String newCodeVerifier() {
        // 32 bytes produces a 43-character unpadded Base64URL string.
        return randomUrlSafeValue(32);
    }

    static String s256Challenge(String verifier)
            throws java.security.NoSuchAlgorithmException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);
    }
}
```

Usage:

```java
String state = OAuthPkce.newState();
String verifier = OAuthPkce.newCodeVerifier();
String challenge = OAuthPkce.s256Challenge(verifier);

// Store state, verifier, issuer, clientId, redirectUri, and expiration
// in a server-side login transaction bound to the browser session.
// Authorization request sends challenge and code_challenge_method=S256.
// Callback must validate state before exchanging the code.
// Token request sends the verifier matching that transaction.
```

This only covers value generation, not a complete OAuth client. In implementation:

- Create transactions with a TTL and one-time state; delete/consume after a valid callback.
- Use a URL builder to encode parameters; never concatenate query strings arbitrarily.
- Keep `code_verifier` secret; never send it via browser redirects or logs.
- Read issuer/token endpoints from trusted configuration, never from the callback.
- Use a maintained OAuth/OIDC library to perform token exchange and validation.
- For confidential clients, perform client authentication at the token endpoint; PKCE does not replace it.

## 14. Protocol-Level Request/Response Examples

Illustrative authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=photo-app&
  redirect_uri=https%3A%2F%2Fapp.example%2Foauth%2Fcallback&
  scope=photos.read&
  state=RANDOM_STATE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256
Host: id.example
```

Illustrative callback:

```http
GET /oauth/callback?code=ONE_TIME_CODE&state=RANDOM_STATE
Host: app.example
```

Illustrative token request:

```http
POST /token HTTP/1.1
Host: id.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication-if-required>

grant_type=authorization_code&
code=ONE_TIME_CODE&
redirect_uri=https%3A%2F%2Fapp.example%2Foauth%2Fcallback&
code_verifier=ORIGINAL_CODE_VERIFIER
```

These requests are condensed examples; production requires proper URL encoding, TLS, appropriate client authentication, state/transaction validation, and protective headers. Never put brackets or placeholders into production requests.

## 15. Testing Authorization Code Flow

| Test Case | Expected Result |
|---|---|
| Valid code, correct state, correct PKCE verifier | Token exchange succeeds |
| Missing or wrong state | Callback rejected; code not exchanged |
| Already-used code | Token endpoint rejects |
| Expired code | Token endpoint rejects |
| Code belonging to another client | Token endpoint rejects |
| Redirect URI differs from used URI | Token endpoint rejects per binding |
| Wrong PKCE verifier | Token endpoint rejects |
| Authorization request missing PKCE when policy requires | Authorization Server rejects |
| Wrong issuer/mix-up | Client rejects callback before exchanging code |
| Callback with error and valid state | Error handled for exact transaction, no login session created |
| Redirect URI opens redirect to external domain | Test must fail |
| Code appears in logs/analytics | Must not be logged; must redact |
| Access token with wrong audience | Resource Server rejects |
| Insufficient scope | Resource Server rejects action |
| Old refresh token replayed after rotation | Reuse detected and token family handled per policy |
| Client secret placed in SPA/mobile binary | Architecture test fails |

### Observability and Auditing

You may log correlation ID, client ID, issuer, normalized redirect URI, granted scopes, validation outcome, and rejection reason. Never log authorization codes, code verifiers, client secrets, access tokens, refresh tokens, cookies, or full callback URLs containing codes.

Monitor rates of state mismatch, PKCE failure, code replay, redirect mismatch, token exchange error, issuer/key rotation, and refresh token reuse. Log data should suffice for investigation without becoming a credential store.

## 16. Implementation Checklist

- [ ] Use Authorization Code Flow; do not use implicit flow for new applications.
- [ ] Use PKCE with S256 for both public and confidential clients.
- [ ] Random `state`, bound to transaction/browser session and verified once.
- [ ] With OIDC, generate and verify `nonce` per flow.
- [ ] Client's public/confidential classification accurately declared.
- [ ] Never embed client secrets in SPA, mobile, or desktop binaries.
- [ ] Exact redirect URIs registered; no broad wildcards/open redirects.
- [ ] Bind issuer and token endpoint to trusted transaction; prevent mix-up.
- [ ] Authorization code short-lived, single-use, bound to client/redirect/PKCE.
- [ ] Token exchange over HTTPS POST; proper client authentication for client type.
- [ ] Access token has minimal audience/resource and scope.
- [ ] Resource Server validates token per its type and enforces separate authorization.
- [ ] Refresh tokens protected, with rotation/reuse detection and proper revocation.
- [ ] Callback does not load third-party resources before processing code; URL/logs sanitized.
- [ ] Never log codes, verifiers, secrets, tokens, or cookies.
- [ ] Tests cover state, PKCE, replay, issuer, audience, redirect, and logout.

## 17. Summary

Authorization Code Flow allows a client to receive an authorization code via a browser redirect and exchange it for tokens over a back channel. The code is short-lived, single-use, and bound to the client, redirect URI, and PKCE. **PKCE S256, state, exact redirect URIs, and issuer binding** protect different parts of the flow; no single mechanism replaces all other checks.

OAuth 2.0 focuses on authorizing resource access. If an application needs user identity authentication, use OIDC and validate the ID token per protocol; APIs still require access tokens with the right audience/scope. A secure implementation also requires end-to-end management of sessions, tokens, refreshes, consent, logout, revocation, and client lifecycles.
