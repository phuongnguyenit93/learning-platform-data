# Token Theft: Stealing Tokens and Limiting the Impact

## 1. Context and Protection Goals

In the OAuth 2.0/OpenID Connect (OIDC) **token security** model, the Authorization Server (AS) issues tokens, the client holds or forwards tokens, and the Resource Server (RS) validates tokens before granting access to resources. A validly issued token **does not mean the token always stays in the hands of the rightful subject**. If an attacker obtains a usable token, they can impersonate the granted permissions for as long as the token remains valid.

**Token theft** is when an unauthorized party acquires a token value or sufficient data to use the token. **Token replay** is the reuse of a token or proof in another request; token theft is one path that leads to replay, though not all replay originates from theft.

For example, an administrative application issues an access token carrying the `orders:read` scope. Due to misconfigured logging, the `Authorization` header is written to a centralized logging system. Someone with permission to read logs—but without permission to view orders—extracts the token string and calls the API before the token expires. The JWT signature is still valid; the problem is that **control over the secret has been lost**.

Lesson objectives:

- Identify the assets that need protection: access tokens, refresh tokens, ID Tokens, authorization codes, session cookies, and token-binding keys.
- Understand leakage paths in browsers, mobile apps, backends, infrastructure, and OAuth/OIDC flows.
- Distinguish protecting token confidentiality from validating `iss`, `aud`, `exp`, `scope`, and application permissions.
- Design defense-in-depth controls to **reduce the likelihood of theft**, **reduce the ability to reuse tokens**, and **limit post-incident damage**.
- Know how to detect, revoke, and handle exposed tokens without leaking additional data through monitoring systems.

## 2. What Happens When Each Type of Token Is Stolen?

| Asset | Role | Impact if Exposed | Notes |
| --- | --- | --- | --- |
| **Bearer access token** (JWT or opaque) | Calls APIs according to the granted audience and permissions | Anyone holding the token can present it to a matching RS until expiry/revocation | JWT is not inherently safer than opaque against theft; a signature does not prove the identity of the current token holder |
| **Refresh token** | Requests new access tokens from the AS | Can extend access beyond the lifetime of a single access token | Requires rotation/reuse detection or appropriate sender constraint, depending on AS policy |
| **ID Token** (OIDC) | Reports authentication results to the client/RP | Exposes identity data; can be abused if a system mistakenly accepts an ID Token | Do **not** use an ID Token in place of an access token to call APIs; validate `iss`, `aud`, signature, expiry, and `nonce` when applicable |
| **Authorization code** | Exchanged for tokens at the token endpoint | Risks interception and exchange if client/AS implementation is weak | Use Authorization Code Flow with **PKCE S256**, exact redirect URI matching, and short-lived, single-use codes |
| **Session cookie** | Represents an application login session | Can lead to session hijacking even when access tokens are kept on the backend | Use `HttpOnly`, `Secure`, `SameSite`, and CSRF protection; cookies remain sensitive assets |
| **DPoP/mTLS private key** | Proves the sender is authorized to use a sender-constrained token | If exposed **together with** the token, an attacker can bypass key binding | Key management and the signing environment are part of token protection |

There are two dimensions to evaluate independently:

1. **Format:** A JWT contains signed claims, whereas an opaque token is a reference that the AS/RS must resolve through an appropriate mechanism such as introspection. Both can be bearer tokens.
2. **Usage model:** A bearer token relies solely on possession of the token; a sender-constrained token additionally requires proof of key possession, such as DPoP or mTLS.

With JWTs, an RS can validate tokens locally, so immediate revocation requires additional design such as short token lifetimes, denylists, or state checks where appropriate. With opaque tokens, an RS usually has the opportunity to query the AS for token status, though **introspection caching** can delay revocation effectiveness. You should never assume any token type is always revoked instantaneously.

## 3. Token Theft Path Model

```mermaid
flowchart TD
    A[Authorization Server issues token] --> B[Client receives token]
    B --> C[Store or process token]
    C --> D[Send token to Resource Server]
    B -. Leak via callback or URL .-> X[Attacker obtains token]
    C -. XSS, malware, logs, backups .-> X
    D -. Proxy, telemetry, logs, misconfigured TLS .-> X
    X --> E{Bearer token or PoP?}
    E -->|Valid Bearer| F[Attempt API call or refresh token exchange]
    E -->|PoP| G[Must also possess key or signing capability]
    F --> H{RS and AS validate}
    G --> H
    H --> I[Allow or deny per defense layers]
```

A successful attack typically requires three conditions: **the token is exposed**, **the token is still usable**, and **the RS/AS accepts the request from the sender**. Therefore, defenses must be placed across multiple stages, not only at issuance.

### 3.1. Common Leakage Sources

| Surface | Risk Examples | Defense Direction |
| --- | --- | --- |
| Browser-side JavaScript | XSS, third-party scripts reading `localStorage`/`sessionStorage` or JS variables | Prevent XSS, minimize third-party scripts; consider a BFF keeping tokens server-side |
| Device storage | Backups, malicious apps, rooted/jailbroken environments, config files containing tokens | OS secret storage, restrict backups, device policies |
| URLs and redirects | Tokens in query strings, history, logs, analytics, `Referer` headers | Never put tokens in URLs; use Authorization Code + PKCE and exact registered callbacks |
| Logs/telemetry | Logging `Authorization`, cookies, token responses, stack traces, or request dumps | Redact before logging; do not send tokens to APM/analytics |
| Backend and build systems | Secrets in source code, printed env vars, CI artifacts, core dumps, temp files | Secret manager, least-privilege access, secret scanning, disable sensitive logging |
| Network/gateway | Misconfigured TLS, proxies injecting headers, traces storing tokens, uncontrolled TLS termination points | Properly configured TLS, trust gateways along clear boundaries, scrub headers |
| OAuth/OIDC flow | Overly broad redirect URIs, open redirects, missing PKCE, or login response mix-up | Exact redirect URI matching, PKCE S256, `state`, OIDC `nonce`, and issuer binding |
| Phishing/social engineering | Fake pages asking users to submit tokens, login codes, or excessive consent | Never display tokens to end users; manage consent and application identity |

Note: An attacker who controls the client machine or process can call APIs using the legitimate session itself, even if the token cannot be extracted from secret storage. Therefore, "cannot read the token" does not equal "cannot abuse the permissions."

## 4. Token Theft in Web Applications

### 4.1. XSS and Token Storage Locations

A Single-Page Application (SPA) can keep tokens in memory, `localStorage`, or `sessionStorage`. These locations have different lifecycle characteristics, but JavaScript running in the same origin via XSS can access many types of data or directly perform requests on the user's behalf. Keeping tokens **in memory only** reduces some persistent storage risks, but **does not by itself prevent XSS**.

Do not conclude that:

- "Putting tokens in `localStorage` is safe because only the same origin can access it." XSS runs in the same origin and can read it.
- "Using an `HttpOnly` cookie solves everything." Cookies can be sent automatically in forged requests if CSRF protection is missing; malicious scripts can still make the application perform actions within the session.
- "Using DPoP in the browser makes XSS harmless." XSS can instruct the client to use the signing key or invoke APIs while the script is active, even if the private key is non-extractable.

**Recommended practice** for web applications with a backend: consider the **Backend For Frontend (BFF)** pattern. The backend keeps OAuth access/refresh tokens in server-side storage; the browser only receives an application session cookie with appropriate security attributes. The BFF calls the RS on the browser's behalf according to application authorization.

```mermaid
sequenceDiagram
    participant U as Browser
    participant B as Backend For Frontend
    participant A as Authorization Server
    participant R as Resource Server
    U->>B: Open application
    B->>A: Authorization Code Flow + PKCE
    A-->>B: Access token and refresh token
    B->>B: Store tokens on server, create session
    B-->>U: Set-Cookie session HttpOnly; Secure; SameSite
    U->>B: Application request with session cookie
    B->>B: Validate session and CSRF, check permissions
    B->>R: Authorization header with access token
    R-->>B: Result per aud/scope/permissions
    B-->>U: Return required data
```

Example **session cookie** configuration—not placing a raw OAuth token into a cookie—in Spring Web:

```java
import java.time.Duration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import jakarta.servlet.http.HttpServletResponse;

// sessionId is a server-generated random session identifier,
// bound to a server-side session record; it is NOT an OAuth token.
ResponseCookie sessionCookie = ResponseCookie.from("__Host-session", sessionId)
    .httpOnly(true)
    .secure(true)
    .sameSite("Lax")
    .path("/")
    .maxAge(Duration.ofMinutes(30))
    .build();

response.addHeader(HttpHeaders.SET_COOKIE, sessionCookie.toString());
```

The `__Host-` prefix requires `Secure`, `Path=/`, and **no `Domain`**. `SameSite=Lax` may suit some OIDC callbacks using GET redirects; flows with cross-site POST callbacks or different domain architectures may require different cookie policies. You must analyze the actual flow, avoid setting `SameSite=None` arbitrarily, and always add CSRF tokens/Origin checks for state-changing operations where appropriate.

The cookie ID must be unpredictable, the session ID must be rotated after login or privilege changes, and the backend must support expiration, session deletion, and server-side token protection. `HttpOnly` only prevents JavaScript from reading the cookie directly; it does not prevent all forms of session hijacking.

### 4.2. XSS: Root-Cause Controls

- Context-aware output encoding for HTML/attribute/URL/JavaScript; use template engines/frameworks with proper default escaping.
- Avoid DOM injection such as passing user data into `innerHTML` without trusted sanitization.
- Configure an appropriate Content Security Policy (CSP), restricting inline scripts and script sources; CSP is an additional layer, not a replacement for input/output validation.
- Manage third-party dependencies and scripts; limit the frontend surface that touches tokens.
- Enforce authorization on the backend; hiding a button in the UI is not an access control mechanism.

## 5. Token Theft in Mobile, Desktop, and Backend Systems

### 5.1. Mobile/Native Clients

Native applications should use **Authorization Code Flow + PKCE**, the system browser or recommended login mechanism, and secure secret storage such as iOS Keychain or Android Keystore (depending on app and API design). Do not embed a shared client secret into publicly distributed applications: that data can be extracted. Avoid writing tokens to logs, the clipboard, debug screenshots, and unencrypted backups.

PKCE reduces the risk of an authorization code being stolen and exchanged elsewhere; PKCE does **not** protect the access token itself after the client has received it.

### 5.2. Backend and Internal Services

On the server, tokens can leak through request/response logging, crash dumps, misconfigured permissions, secret stores, CI/CD, or indirectly exploited metadata endpoints. Essential controls include:

1. Issue tokens only with an `aud` matching the target API, minimal scopes, and a sufficient—not excessive—lifetime.
2. Send tokens only to trusted configured endpoints; avoid forwarding the raw `Authorization` header to external services or across uncontrolled redirects.
3. Separate dev/staging/prod environments, service accounts, and keys; protect secrets using a secret manager or approved key management mechanism.
4. Strip sensitive headers, secret-bearing query parameters, and token responses from logs, traces, analytics, and alerts.
5. Restrict read permissions for logs, artifacts, and dashboards; manage retention periods.
6. For service-to-service communication, consider **mTLS-bound tokens** or DPoP if the AS, client, and RS can all implement and enforce sender-constraint verification.

### 5.3. HTTPS and Reverse Proxy Boundaries

TLS protects tokens in transit over the network, but tokens continue to exist at TLS termination points such as load balancers/API gateways. You must define **who is trusted**, where headers are logged, how identity information is passed to the backend, and whether clients can spoof internal headers directly.

Never put tokens in URLs, even when using HTTPS: URLs are easily stored in history, logs, analytics, or shared. For URL fragments, browsers typically do not send fragments in HTTP requests, but page-level scripts can still read them and fragments can appear in client-side surfaces; therefore, do not treat fragments as secure token storage. For new applications, avoid the OAuth Implicit Flow whenever Authorization Code + PKCE is feasible.

## 6. Why Does OAuth/OIDC Need Multiple Distinct Defense Layers?

| Mechanism | What It Protects | What It Does Not Fully Solve |
| --- | --- | --- |
| **PKCE S256** | Binds authorization code exchange to the party that created the code verifier | Does not prevent access token or refresh token theft after issuance |
| **`state`** | Binds the authorization response to the right client transaction/session; mitigates login CSRF | Does not stop a copied bearer access token from being used |
| **OIDC `nonce`** | Binds the ID Token to the initiated authentication request | Not a replay-protection mechanism for access tokens at APIs |
| **JWT signature / opaque introspection** | Verifies token validity and state as designed | Does not prove the holder of a bearer token is the subject it was issued to |
| **`aud` and `scope`** | Restricts the APIs and permissions a token can be used for | Does not stop a thief from using the exact API/permissions still allowed |
| **Short-lived access tokens** | Narrows the time window during which an attacker can use a token | Does not prevent abuse within that window |
| **Refresh token rotation** | Detects reuse of a superseded refresh token and handles the token family per policy | Does not absolutely prevent an attacker from using the token before the legitimate client does |
| **DPoP/mTLS sender constraint** | Requires proof of possession of the key/certificate bound to the token | Does not stop an attacker who compromises the device itself or steals the key as well |
| **Revocation/introspection/denylist** | Supports invalidating tokens/sessions when an incident is detected | Depends on check paths, cache TTLs, and RS policies |

For each login or API flow, the RS and AS must validate required information such as:

- **`iss`:** the token comes from a trusted issuer.
- **`aud`:** the token is intended for the exact API/client using it, according to token type and protocol profile.
- **`exp`/`nbf`/`iat`:** validity timestamps according to each token type's rules.
- **`scope`/permissions and user/context:** only allow authorized actions.
- **Signature or introspection:** the token is vouched for by the AS and still valid per the verification method.
- **PoP confirmation** (`cnf.jkt`, `cnf["x5t#S256"]`, etc.) if the token is sender-constrained.

Do not use an ID Token at a Resource Server as an access token. Claims in an ID Token represent user authentication to the OIDC client and do not grant API access permissions.

## 7. Detecting Token Theft: What to Observe and What Not to Log

Token theft does not always produce obvious signs: a copied token used from the same network infrastructure can look like a normal request. Systems must combine multiple signals:

- Presentation of an already-rotated refresh token: **reuse detection** is a critical signal and may require revoking the token family per AS policy.
- A DPoP proof whose `jti` is reused within the allowed window, proving proof replay or a buggy client.
- A token appearing from an unusual location, device, fingerprint, or traffic pattern; evaluate on a risk basis and avoid treating a single factor like IP address as absolute proof.
- The same token appearing in multiple places/contexts inconsistent with design; `aud` verification failures, PoP key mismatches, or unusual bursts of token exchanges.
- Alerts from log scanning, DLP systems, or secret detection in source code/artifacts.

**Never log raw tokens for detection purposes.** A minimal audit record can include timestamp, correlation ID, issuer, client ID, permission group, API, error type, handling status, and minimized session/account IDs. When correlating a token across events is strictly required, consider an **HMAC fingerprint with a dedicated protected key** or a non-sensitive identifier from the issuing system; never write raw token strings or private keys to logs.

Example of **unsafe** logging:

```text
WARN request denied authorization="Bearer eyJhbGciOi..." 
ERROR token endpoint refresh_token="secret-refresh-value"
```

Example of **better** logging:

```text
WARN auth_failure request_id=ca52f actor=service-A
     reason=invalid_audience issuer=auth-prod resource=orders-api
WARN suspected_token_reuse request_id=ca530 client_id=web-app
     action=refresh_family_revoked
```

Even fingerprints, IP addresses, user-agents, and user identifiers require appropriate access controls and retention policies.

## 8. Incident Response When Token Exposure Is Suspected

```mermaid
flowchart TD
    A[Suspected token exposure detected] --> B[Classify token, client, issuer, scope]
    B --> C[Stop the leak source and preserve evidence safely]
    C --> D{Can it be invalidated immediately?}
    D -->|Refresh token or session| E[Revoke grant/session and require re-authentication]
    D -->|Revocable access token| F[Revocation, introspection, or denylist if supported]
    D -->|Offline-verified JWT only| G[Limit exposure window via exp and RS policy]
    E --> H[Audit for unauthorized access]
    F --> H
    G --> H
    H --> I[Fix root cause, rotate exposed secrets, and monitor]
```

Reference response sequence:

1. **Identify the exact asset:** access token/refresh token/ID Token/session cookie/private key, issuer, client, audience, scopes, issuance time, and expiration. Never paste raw token values into tickets or chats for analysis.
2. **Contain the leak:** which log, proxy, repo, or device, and who has read access; preserve evidence while restricting access and avoiding creating extra copies of secrets.
3. **Prevent further use:** invalidate related sessions and refresh tokens/grants; use AS revocation mechanisms when supported; for access tokens, verify whether the RS checks a denylist/introspection or must wait for expiry. A successful revocation call does not guarantee that JWTs verified offline by an RS will be rejected immediately.
4. **If a sender-constraint private key/certificate is exposed:** rotate the key/certificate and reissue bound tokens. Assess where the old certificate/key is still accepted.
5. **Investigate access scope:** based on audit events, API calls, actual permissions exercised, and affected data; review sensitive business actions.
6. **Remediate the root cause:** remove excessive logging, patch XSS, revoke secrets, fix callbacks/redirects, lock down read permissions, update storage policies; audit other tokens exposed under the same conditions.
7. **Controlled recovery:** require re-authentication where appropriate, notify per organizational security and legal policies, and monitor for recurrence signals.

**Do not default to rotating the AS JWT signing key as the first step to revoke a single exposed access token.** Changing the signing key can affect all valid tokens using that key; the choice must depend on the incident type, the RS's ability to reject tokens, and the system's key rotation plan.

### 8.1. Practical Example Analysis

Suppose a system uses 10-minute JWT access tokens and rotating refresh tokens. An access token is logged for 30 seconds:

- If it is a **bearer access token**, anyone reading the log can call the API until the token expires, unless the RS enforces an additional blocking check. A short-lived access token narrows the abuse window but does not eliminate the risk.
- If the token is **DPoP-bound** and the private key is not exposed, merely copying the JWT is insufficient to call the RS if the RS validates PoP properly. Any endpoint that skips PoP checks still leaves a vulnerability.
- If the **refresh token is also exposed**, the impact can last longer. Refresh token rotation can detect reuse of an old token, but cannot guarantee preventing all unauthorized uses before detection occurs.
- If the access token only has `aud=orders-api` and `scope=orders:read`, the attacker can still read data within that scope, but cannot automatically call `billing-api` or delete orders if the RS validates audience and permissions properly.

The lesson from this example is that you must evaluate **exposure probability**, **replayability**, and **blast radius** simultaneously.

## 9. Design, Operations, and Testing Checklist

| Area | What to Verify | Representative Test |
| --- | --- | --- |
| Issuance | Use Authorization Code + PKCE; exact redirect URIs; minimal scopes/audience | Intercepted callback code cannot be exchanged without the verifier |
| Browser | Tokens never appear in URLs, logs, or analytics; consider BFF and secure session cookies | Scripts cannot read `HttpOnly` cookies; CSRF requests are blocked |
| Mobile | Tokens in appropriate secure storage; no static shared secret in binaries | Debug/logs/backups do not accidentally contain refresh tokens |
| Backend | Tokens sent only to target APIs; logs and traces strip sensitive headers | Request/response logs contain no `Authorization`/`Set-Cookie`/token response |
| Resource Server | Validates signature or introspection, `iss`, `aud`, `exp`, and permissions | Token with valid signature but wrong audience/scope is rejected |
| Replay protection | Enable DPoP/mTLS where required and supported | Token copied to another key is rejected; DPoP proof replay is blocked |
| Refresh token | Rotation/reuse detection or appropriate sender constraint | Reusing an already-rotated refresh token triggers alerts/response per policy |
| Revocation | Mechanism to terminate sessions/grants; awareness of offline JWT limits | Invalidated token is rejected by RS within the expected timeframe |
| Monitoring | Logs sufficient signals without storing secrets | Log searches find no raw access/refresh tokens |
| Incident runbook | Defined owner, impact assessment, containment method, and response SLA | Tabletop/drill for a token appearing in the logging system |

### Self-Check Questions

1. Why can a JWT access token with a valid signature still be used by an attacker?
2. Why is protecting the access token insufficient if the refresh token is also exposed?
3. What is the difference between an `HttpOnly` cookie and `localStorage` regarding JavaScript readability? Why are CSRF controls needed when using cookies?
4. When an RS verifies JWTs offline, why might calling revocation at the AS not immediately block all API requests?
5. How does DPoP or mTLS help if only the token is copied? Where is the security boundary when the private key is also stolen?
6. Which log fields must be scrubbed so that monitoring tools do not become a token distribution channel?

## 10. Summary

- **Token theft** is losing control over a usable token or secret; **token replay** is reusing a token or proof in another request.
- Both JWTs and opaque tokens are vulnerable to theft; any **bearer** value must be treated as a secret.
- **Access tokens** need appropriate audience, scope, and lifetime; **refresh tokens** need secure storage, rotation/reuse detection, or sender constraints; **ID Tokens** must not be used to authorize APIs.
- Upstream protections: Authorization Code + PKCE, exact callbacks, XSS prevention, BFF where appropriate, key/secret management, TLS, and keeping tokens out of URLs/logs.
- Post-exposure protections: RS token validation, DPoP/mTLS sender constraints, short lifetimes, anomaly detection, and architecture-appropriate revocation capabilities.
- JWT signing protects **integrity and issuer authenticity**, while protecting tokens from stolen reuse additionally requires controls over storage, transport, PoP keys, and session lifecycle.

**Reference standards:** OAuth 2.0 (RFC 6749); OAuth 2.0 Security Best Current Practice (RFC 9700); PKCE (RFC 7636); OAuth 2.0 Token Revocation (RFC 7009); OAuth 2.0 Token Introspection (RFC 7662); JWT Profile for OAuth 2.0 Access Tokens (RFC 9068); DPoP (RFC 9449); OAuth 2.0 mTLS (RFC 8705); OpenID Connect Core 1.0.
