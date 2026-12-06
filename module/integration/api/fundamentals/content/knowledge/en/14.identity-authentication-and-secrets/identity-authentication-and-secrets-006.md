# Bearer Tokens and the Risk of Token Possession by Others

When a system calls an API, it usually needs to prove it is authenticated and permitted to make the request. A common approach is sending an **access token using the Bearer scheme** in an HTTP request. This mechanism is easy to integrate because the client only needs to attach a valid token to each request. Yet that very simplicity introduces a critical risk: **anyone who obtains a valid bearer token can use it just like the legitimate owner, within the token's permissions**, unless additional protection mechanisms are in place.

This lesson belongs to the **Identity, Authentication, and Secrets** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. When designing APIs as communication contracts between systems, you must understand what identity and permissions a token represents, where tokens travel and are stored, what the server must verify, and how to limit damage if a token falls into unauthorized hands.

## 1. What is a bearer token?

*Bearer* literally means "the party holding it." A **bearer token** is an authentication credential whose **right of use is based on presenting the token**. For OAuth 2.0, bearer access tokens are specified in **RFC 6750**. The resource server receives the token and decides whether to accept the request after validating the token, checking its usage scope, and authorizing per contract.

Example order API call:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

**Authorization** is the HTTP request header, **Bearer** is the authentication scheme name, and **access-token** is the secret value issued to the client. In this example, the bracketed string is an illustrative placeholder, not a real token.

General flow:

~~~mermaid
sequenceDiagram
    participant C as Integration Client
    participant AS as Authorization Server
    participant RS as Resource Server / API
    C->>AS: Authenticate client or user per supported flow
    AS-->>C: Issue access token with usage scope
    C->>RS: GET /orders + Authorization: Bearer token
    RS->>RS: Validate token, check permissions and resource
    RS-->>C: Return data or 401/403 error
~~~

In OAuth 2.0 systems, the authorization server typically issues tokens while the API acts as the resource server validating them. In simpler setups, one service may handle multiple roles. This diagram illustrates the trust flow; it does not mandate whether the client uses *authorization code*, *client credentials*, or another token-issuance flow.

### 1.1. Tokens do not have to be formatted as JWTs

**Bearer** describes **how entitlement is proven by possessing the token**, not its internal byte layout:

| Access token form | Characteristics | How can the API verify it? |
| --- | --- | --- |
| **Opaque token** | String carrying no public meaning to the client | Look up state or use a supported introspection mechanism |
| **JWT access token** | Token containing header, payload, and signature parts | Verify signature alongside claims and active policies |
| **Custom format** | Defined by the issuing system | Using an internally published verification mechanism for the resource server |

A signed JWT **is not encrypted by default**. A standard JWT payload can be decoded and read without a secret key. Never place passwords, API keys, or sensitive personal data inside a JWT just because the token is signed.

Conversely, an opaque token whose contents cannot be read is still **not safe from theft**: someone holding the token does not need to understand its structure to place it in an **Authorization** header.

### 1.2. How do bearer tokens differ from passwords, API keys, and refresh tokens?

| Credential | Typical purpose | What must be protected |
| --- | --- | --- |
| **Password** | Authenticate an account with an identity system | Prevent exposure; avoid direct reuse across many APIs |
| **API key** | Identify a client or grant API access per service design | If presenting it alone suffices for use, it carries bearer-like risk |
| **Access token** | Allow resource access with granted permissions/scopes and lifetime | Prevent exposure while still valid |
| **Refresh token** | Request new access tokens per authorization server policy | Often outlives access tokens; needs special protection, rotation/limits per system capability |
| **ID token** (OpenID Connect) | Provide assertions about a user authentication event to the client | Never substitute for an access token to call an API just because it is also a JWT |

**Bearer is a security property, not the name of a specific string format.** An API key accepted solely upon presentation also carries replay risk if someone obtains it; a JWT becomes a bearer credential only when the system accepts it under bearer semantics.

## 2. Why is someone else possessing a token a major risk?

Suppose accounting system A is allowed to read orders from the sales API. A receives an access token permitting **GET /v1/orders** for 10 minutes. The token accidentally lands in application logs, and those logs are shared beyond their intended audience.

If the token remains valid and is not bound to the sender, anyone reading the logs can present the token to the API. Normally, the API only knows **the token is valid**—it cannot tell from a pure bearer token alone that **the request truly came from program A**. That is the risk of **token theft and token replay**.

~~~mermaid
flowchart LR
    A[Client A issued access token] -->|Sends valid bearer token| API[Resource Server]
    A -->|Accidentally logs token| L[Logging System]
    L -->|Viewed or leaked| X[Unauthorized Party]
    X -->|Replays same bearer token| API
    API -->|Checks token validity and permissions| R{Permitted by token?}
    R -->|Yes| D[Can access within token scope]
~~~

**Key points to remember:**

- Someone replaying a token **does not need to know the password** of the user or client that obtained it.
- A **validly signed** token lets the server detect tampering, yet **does not prove the current sender is the party originally issued the token**.
- A read-only token can still cause **data breaches**; a write/delete token can cause **unauthorized modifications**.
- Expiring, revoking, or scoping tokens narrows the window for abuse; these controls **do not instantaneously neutralize an exposed token** while it remains accepted.
- If the API also uses **sender-constrained tokens** (e.g., bound to a proof-of-possession key), possessing the token string alone may not suffice. That is a **distinct mechanism from pure bearer tokens** requiring support from both issuer and resource server.

### 2.1. Risk grows with permissions, duration, and scope

To assess the impact of a leaked token, evaluate at least four dimensions:

| Dimension | Lower-risk token | Higher-risk token |
| --- | --- | --- |
| **Lifetime** | Expires quickly | Usable for a long period |
| **Permissions** | Read-only for strictly needed resources | Write, delete, or administrative rights |
| **Resource scope** | Single API, single organization/tenant, small dataset | Multiple APIs, multiple tenants, or system-wide data |
| **Revocability** | Timely invalidation and verification exist | Long-lived self-contained token with no usable revocation path |

A 5-minute token is not completely risk-free: within 5 minutes, a script can fire thousands of requests. Conversely, narrow permission scopes limit blast radius if an incident occurs. Sound design combines **multiple bounds** with abuse detection rather than trusting a single control.

## 3. Where bearer tokens commonly leak

Tokens are **secrets** within their usage context. Transport, memory, logs, storage systems, and operational workflows all fall within the protection boundary:

| Potential leak point | Scenario | Appropriate mitigation |
| --- | --- | --- |
| **Unencrypted HTTP** | Token intercepted on the wire | Enforce **HTTPS/TLS** and proper server verification |
| **URL / query string** | Token captured in browser history, server logs, referrers, analytics | Send via **Authorization** header; never put in URLs |
| **Application / gateway logs** | Middleware logs all request headers | Mask or strip **Authorization**, auth cookies, and other secrets |
| **Exceptions or debug traces** | Printing variable values on error, sending raw telemetry | Redact secrets and control what reaches observability tools |
| **Source code, config, CI/CD** | Committing tokens or printing them in build logs | Use proper secret stores, access controls, rotate on suspected leak |
| **Browser** | XSS or malicious extensions reading tokens in JavaScript | Prevent XSS, limit JS access to credentials, consider BFF |
| **Local machine / device storage** | Tokens in unprotected files, localStorage, or backups | Use platform secure storage; restrict access permissions |
| **Support channels / tickets / chat** | Operators paste cURL requests containing tokens | Use redacted examples and controlled sharing workflows |
| **Intermediary services** | Reverse proxies or monitoring agents inspect headers | Minimize parties seeing secrets; enforce access and logging policies |

### 3.1. Avoid putting tokens in URIs

Design to avoid:

~~~http
GET /v1/orders?access_token=SECRET_VALUE HTTP/1.1
~~~

Tokens in query parameters are readily logged across systems, even over HTTPS. While RFC 6750 describes methods for transmitting bearer tokens, it recommends **Authorization: Bearer** and warns against the query-string approach whenever possible. In modern API contracts, **refusing tokens via query parameters** is safer and easier to control.

Never place tokens in **fragments**, local URLs, or filenames expecting other layers won't capture them. If a URL-token mechanism serves a special purpose (such as a narrowly scoped, short-lived signed download link), it is a **dedicated authorization design** requiring its own threat model and protections.

### 3.2. Tokens in cookies and in JavaScript

For browser-based web apps, no single storage option fits every architecture:

- **Storing access tokens in JavaScript memory**: avoids persistent storage, yet malicious JS running in the same context (XSS) can still steal them. Tokens also vanish on page reload, requiring appropriate session recovery.
- **localStorage / sessionStorage**: convenient, yet any same-origin JavaScript can read them; XSS can extract the tokens. Never treat these as secure secret vaults merely because they live in the browser.
- **HttpOnly; Secure; SameSite cookies**: reduce JavaScript's ability to read cookie values; **do not eliminate CSRF by themselves**, and XSS can still perform actions under the active session. CSRF, origin, CORS, and authorization controls remain necessary.
- **Backend-for-Frontend (BFF)**: the backend holds the access token while the browser holds only a protected session cookie. This keeps API tokens out of JavaScript environments, though CSRF, session hijacking, and backend risks still require defense.

**Bearer tokens in Authorization headers** are explicitly attached by the client, whereas **cookies** are automatically sent by browsers according to cookie rules. Do not conflate cookie storage with Authorization bearer semantics, or assume **SameSite** solves all cases.

## 4. How must the resource server verify tokens?

Seeing a string in the **Authorization** header proves nothing. The API must verify the token using the method matching its issued type **before relying on any claims or IDs inside to make access decisions**.

### 4.1. API-side verification workflow

Example checklist for an API receiving bearer tokens:

1. **Enforce HTTPS/TLS** on required paths; never accept secrets over weak or unverified connections per policy.
2. **Parse credentials strictly** per contract, e.g., a single valid **Authorization: Bearer ...** header; reject ambiguous or malformed headers per policy.
3. **Verify token validity**: JWT signature and allowed parameters, or checking opaque tokens with an authoritative source; never merely decode payloads.
4. **Verify issuer and audience** when present per contract; tokens issued for API A do not work for API B.
5. **Check validity times and status** such as **exp**, **nbf**, and revoked/inactive state if supported. Clock skew tolerance must be explicit and small.
6. **Check token scopes/permissions** matching the operation, e.g., **orders:read** for reading orders.
7. **Check object-level authorization** on the specific resource, including tenant, owner, branch, and state; broad scopes never replace per-record checks.
8. **Only after passing all checks above**, execute business logic and return the contracted response.

Authorization checks must not live solely at the gateway if the backend remains directly reachable or holds unverified object relationships. Architectural components must align on trust boundaries and verification duties.

### 4.2. Example claims in a JWT access token

This is an **illustrative JSON payload**, not a signed JWT and unusable for API access:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "svc_accounting",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "iat": 1795766400,
  "nbf": 1795766400,
  "exp": 1795767000,
  "tenant_id": "tenant_42"
}
~~~

In this example, **iss** is the issuer, **sub** is the subject, **aud** is the intended audience, **scope** limits operations, and **exp** is the expiration Unix timestamp. **tenant_id** is a custom claim, trustworthy only after token verification when the issuer is authoritative for that scope.

APIs must not assume identical mandatory claims across every OAuth deployment. What must be verified depends on **token profile, authorization server, API contract, and verification library**. For JWTs, use a verification library configured with an **algorithm allowlist**, trusted key source, exact issuer/audience, and relevant constraints; never blindly accept whatever algorithm a token proposes.

Never use an **OIDC ID token** as an access token merely because its claims look sufficient: ID tokens have different audiences and semantics, targeting login clients rather than resource servers.

### 4.3. Scope alone is still insufficient for authorization

An access token carrying **scope: orders:read** may permit calling **GET /orders**, yet does not automatically grant access to **every order of every tenant**.

~~~text
Valid token + scope orders:read
                  |
                  v
Check if order_id exists in permitted scope
                  |
          +-------+--------+
          |                |
     Authorized       Unauthorized
          |                |
    Return data      Deny per policy
~~~

To prevent unauthorized object access (often tied to **BOLA/IDOR**), the server must verify the relationship among subject, tenant, resource, and action **on every request**. Hard-to-guess IDs are not an authorization barrier.

## 5. HTTP error examples for missing, invalid, or under-scoped tokens

Clients must distinguish three scenarios because recovery actions differ:

### 5.1. No credentials sent

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
~~~

Response might be:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Request requires a valid access token."
}
~~~

**401 Unauthorized** indicates the request lacks valid authentication under the active scheme; **WWW-Authenticate** advertises the authentication challenge. Never include raw tokens or secrets in responses.

### 5.2. Expired or rejected token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Invalid access token",
  "status": 401,
  "code": "ACCESS_TOKEN_INVALID"
}
~~~

When a token expires, the client can run a flow to obtain a fresh access token **if permitted by the contract and auth context**; cap retry attempts to prevent endless token-fetch loops. If a token was revoked due to an incident, clients must not silently bypass revocation policies.

### 5.3. Valid token lacking permissions

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "ORDERS_WRITE_SCOPE_REQUIRED"
}
~~~

**403 Forbidden** means the resource server understood the request yet refuses the action. This example applies to an endpoint **requiring orders:write**; a client holding only read permissions should not resend the same token hoping it succeeds. The server must avoid exposing sensitive permission or resource details; depending on policy, **404 Not Found** can conceal a resource's existence.

Per RFC 6750, **invalid_token** and **insufficient_scope** in **WWW-Authenticate** carry defined meanings. The JSON **code** field is a **custom contract extension**, not a mandatory RFC field.

## 6. Limiting damage when a bearer token leaks

No single configuration guarantees a token can never be stolen. Reliable API design layers controls with distinct effects.

| Control | Purpose | Limitation to understand |
| --- | --- | --- |
| **HTTPS/TLS** | Prevents sniffing and tampering in transit | Does not protect tokens already logged or leaked in applications |
| **Short access token lifetime** | Shrinks the window an exposed token can be used | Does not stop misuse before expiration |
| **Least-privilege scope** | Limits which operations can be performed | Still requires per-resource and per-tenant authorization |
| **Restricted audience** | Stops valid tokens issued for other APIs from working here | Effective only if the resource server verifies audience |
| **Secure secret storage** | Reduces leaks from clients, CI/CD, and configs | Does not replace XSS defenses or application access controls |
| **Log redaction** | Prevents token leaks via observability and support | Must be enforced across every logging layer, not just app code |
| **Revocation / rotation** | Cuts remaining usable lifetime after incidents | Propagation speed depends on verification model and caches |
| **Anomaly detection & rate limits** | Detects/throttles abusive access patterns | Not definitive proof identifying the legitimate token holder |
| **Sender-constrained tokens** | Requires extra proof of right to use the token | Effective only when both issuer and resource server implement and enforce it |

### 6.1. Narrow scope, exact audience, and short duration

Example accounting app reading orders only:

~~~json
{
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "sub": "svc_accounting",
  "tenant_id": "tenant_42"
}
~~~

This token must not be accepted for **POST /orders/{id}/cancel** or calling the **payments API**, as both lie outside its scope/audience. Strict server-side checks are prerequisite. Never grant **orders:admin** just because least-privilege provisioning adds integration steps.

### 6.2. Token revocation and practical limits

Opaque tokens can usually be invalidated by updating state at the issuer/lookup service, though resource servers may cache verification results, meaning revocation is not always instantaneous.

Self-contained JWTs can typically be verified offline by signature and expiry. Without a revocation-checking mechanism, **JWTs can remain accepted until expiration** even after user logout or permission changes. Options include short lifetimes, denylists, session versioning, token status checks, or other architectural controls.

**Rotating JWT signing keys** affects many valid tokens, so it is rarely a clean way to revoke a single token. During incident response, operations teams must know how tokens are verified and the **maximum propagation delay for a revocation to reach every resource server**.

### 6.3. Sender-constrained access tokens

With **pure bearer tokens**, the token string alone lets any holder present it. Higher-assurance architectures bind tokens to the sender, such as:

- **Mutual TLS (mTLS) sender-constrained tokens**: token is bound to the client's certificate per profile; the resource server verifies this binding per request.
- **DPoP (Demonstrating Proof of Possession)**: client sends a proof signed by its private key per request; the server checks the proof, token binding, and anti-replay constraints per profile.

These mechanisms reduce **standalone stolen-token replay**, at the cost of extra key management, client configuration, and server validation. They do not eliminate risk if an attacker takes full control of the client runtime holding the keys: malware inside the compromised environment may still invoke signing or keys within that boundary.

Never invent a custom header like **X-Device-Id** and call it proof-of-possession. A copyable device identifier proves nothing about holding a cryptographic key.

## 7. System-to-system integration: protecting tokens across their lifecycle

When a scheduled service uses OAuth client credentials to call another API, typical steps include:

1. Service is configured with **client identity** and valid authentication to the authorization server.
2. Service requests an access token for the exact **audience/resource** and least-privilege scopes per system profile.
3. Service holds the token in memory or process-appropriate storage without logging it.
4. Service calls the target API over HTTPS, sending the token in the **Authorization** header.
5. When the token expires, the service fetches a new token per policy; on **403**, it never escalates scopes or falls back to an admin account token.
6. Upon completion or incident, the service and operations team revoke/rotate per issuer capabilities and contract.

Illustrative TypeScript snippet showing how to pass a token from a managed provider:

~~~typescript
type AccessTokenProvider = {
  getToken(): Promise<string>;
};

async function getOrder(
  orderId: string,
  tokenProvider: AccessTokenProvider
): Promise<unknown> {
  const token = await tokenProvider.getToken();

  const response = await fetch(
    "https://api.example.test/v1/orders/" + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/json"
      }
    }
  );

  // Never log tokens, Authorization headers, or raw full requests.
  if (response.status === 401) {
    throw new Error("Re-authentication required per integration policy");
  }
  if (response.status === 403) {
    throw new Error("Not authorized to read this order");
  }
  if (!response.ok) {
    throw new Error("API error, HTTP " + response.status);
  }
  return response.json();
}
~~~

This snippet focuses on **attaching the token and distinguishing 401/403**; it omits timeouts, schema validation, retries, token acquisition, user ID verification, and observability. **AccessTokenProvider** must be backed by an authoritative token-issuance/storage mechanism with appropriate caching and refresh; never hardcode secrets in source code or print tokens while debugging.

### 7.1. Do not share one token across every system

Suppose service A calls both an orders API and a payments API. Using a single token with broad audiences and global admin permissions dramatically enlarges blast radius if A is compromised. Prefer **dedicated tokens per purpose, audience, permission set, environment, and caller** when identity infrastructure supports it.

In multi-tenant systems, clarify whether an issued token identity represents the **whole organization** or a **single tenant**, and ensure resource servers enforce tenant/resource bounds. A valid token for tenant A must never read tenant B's data simply by swapping a URI ID.

### 7.2. "Valid token" is not enough for reliability

A request carrying a validly authenticated bearer token can still be rejected because:

- The token lacks the required scope.
- The API is not in the token's audience.
- The caller lacks permission on that specific resource.
- The resource was deleted, locked, or changed state.
- The request exceeded a quota, rate limit, or update precondition.

These conditions must be documented via proper **HTTP status codes and error contracts**. Do not return `401` for every failure, or clients cannot tell when to refresh tokens versus fix permissions or payloads.

## 8. When a bearer token is suspected of leaking

A token may leak when **Authorization** appears in logs, secrets are committed to repositories, or monitoring captures unmasked requests. Remediation must rely on system revocation capabilities—never just delete a log line and consider the incident closed.

### 8.1. Response steps

1. **Stop ongoing exposure**: halt token logging, disable/fix debug/log configs, restrict access to locations holding the secret.
2. **Revoke or invalidate leaked tokens** via issuer-supported mechanisms; where immediate revocation isn't possible, shorten effective exposure through compensating controls.
3. **Rotate source credentials if needed**: if a client secret or refresh token also leaked, handle them explicitly instead of replacing only the access token.
4. **Assess impact**: check lifetime, audience, scope, tenant, accessed APIs, and anomalous activity while valid.
5. **Restore integration safely**: reissue tokens/credentials cleanly, ensure services pick up new secrets without breakage, and verify authorization.
6. **Fix root causes**: automated redaction, CI secret scanning, log restrictions, secret-store permissions, and regression tests.

**Removing a token from a current commit does not erase it from Git history, forks, CI logs, or synced copies.** Once a secret becomes public, treat it as compromised and rotate/revoke accordingly.

### 8.2. What should be logged for investigation?

Instead of raw tokens, log **request IDs**, verified client or subject identifiers, operations, tenant (when allowed), authentication outcomes, HTTP status, and timestamps. If correlating a token across logs is needed, use only a **non-sensitive identifier** supplied by the issuer or a carefully designed one-way fingerprint; never assume hashing a token is safe in all environments, especially for low-entropy secrets.

An audit event might look like:

~~~json
{
  "request_id": "req_784",
  "client_id": "svc_accounting",
  "operation": "GET /v1/orders/{id}",
  "tenant_id": "tenant_42",
  "auth_result": "accepted",
  "http_status": 200,
  "logged_at": "2026-11-27T08:00:00Z"
}
~~~

This example **contains no tokens**. Log data must still obey access controls, retention limits, and personal-data protections.

## 9. Misconceptions and corrections

| Easy-to-make mistake | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "JWTs are signed so others cannot use them." | Signatures protect integrity, not sender binding on bearer tokens | Stolen tokens can still be replayed while valid |
| "Opaque tokens can't be read so they're safe." | APIs just need valid tokens; callers don't need to parse them | Opaque tokens must still be kept secret |
| "Bearer tokens are only dangerous with admin rights." | Read-only tokens still leak sensitive data | Scope and constrain every token |
| "HTTPS is enough." | Tokens leak via logs, JavaScript, configs, or CI | Protect storage, handling, and operations too |
| "Adding `exp` prevents all replay." | Tokens remain usable before expiry unless blocked | Combine short lifetimes, abuse detection, and revocation |
| "Having `orders:read` grants access to every order." | Scopes do not replace ownership/tenant checks | Authorize per object on every request |
| "Changing password automatically revokes all access tokens." | Depends on issuer and resource server validation | Document revocation, sessions, and caches |
| "HttpOnly cookies solve all web risks." | Cookies still apply in CSRF; XSS can still drive the app | Coordinate CSRF, XSS, session, and access controls |
| "On 403, fetch a new token and retry continuously." | 403 usually reflects insufficient permissions or forbidden policy | Stop, surface permission error, follow contract |

## 10. Contract and security tests for bearer tokens

A test suite should verify both valid paths and rejections:

| Scenario | Expectation |
| --- | --- |
| Missing Authorization | **401** with contracted challenge |
| Malformed, expired, or untrusted token | Rejected; protected data not returned |
| Tampered JWT payload | Invalid signature; rejected |
| Valid token with another API's **audience** | Rejected |
| Valid token missing **orders:write** | Write operation blocked; appropriate **403** |
| Read-scoped token accessing another tenant's order | Rejected per policy; no cross-tenant data leak |
| Revoked token | Access stops within published revocation propagation window |
| Logs and telemetry on failed requests | Contain no Authorization header or raw credentials |
| Token passed in query string | Rejected when contract allows headers only |
| Two services using tokens with distinct audiences | Target service rejects tokens meant for the other service |
| Client receives 401/403 | No infinite retries, no automatic scope/privilege escalation |

If using mTLS sender-constrained tokens or DPoP, add tests for **certificate/key binding**, valid proofs, invalid proofs, altered requests, and replay protection per profile. Testing only access token signature verification is never enough to confirm sender-constraining works.

### 10.1. Checklist before publishing a Bearer-authenticated API

Before onboarding integrations, the contract should specify:

1. Authorization server or token issuer, plus supported flows for users and service-to-service.
2. Token delivery via **Authorization** header and HTTPS/TLS requirements.
3. Audience, scopes, token lifetimes, and per-resource permission checks.
4. Refresh and revocation behavior, including maximum propagation delay if committed.
5. HTTP status codes and **WWW-Authenticate** details for missing, invalid, or under-scoped tokens.
6. Token protection requirements across logs, telemetry, repositories, browsers, and runtimes.
7. Incident response, rotation, and responsibilities across issuer, caller, and resource server.

## 11. Applied scenario

An API exposes two endpoints:

~~~http
GET /v1/orders/ord_901
POST /v1/orders/ord_901/cancel
~~~

Service A only needs to read orders. However, for setup convenience, the team issues A a token with **orders:read orders:write**, a 24-hour lifetime, and no audience restriction. Meanwhile, debug middleware logs full **Authorization** headers to a logging system readable by multiple teams.

Analyze:

1. If the token is copied, what can the holder do, and what determines the blast radius?
2. Why are HTTPS and JWT signatures insufficient protection here?
3. How would you change **scope**, **audience**, **token lifetime**, log settings, and per-order authorization?
4. When receiving **401 invalid_token** versus **403 insufficient_scope**, how should service A behave differently?
5. If the token already appeared in logs, what incident steps are needed beyond deleting log lines?
6. If the organization wants to prevent copying the token string alone to replay it, which sender-constrained mechanisms merit evaluation and what do both sides need to implement?

**Solution direction:** Service A should receive only **orders:read**, scoped strictly to the orders API audience and an appropriately short lifetime. The resource server must validate token, scope, and per-order permissions; middleware must strip credentials from logs. Exposed tokens must be revoked via supported mechanisms, checked for anomalous usage, purged from log copies, and root-caused. For stronger assurance, evaluate mTLS-bound access tokens or DPoP alongside key management and resource-server verification.

**Key takeaway:** With bearer tokens, **possessing a valid token is sufficient to attempt using its granted permissions**, unless the server requires extra sender proof. Secure APIs must therefore treat tokens as secrets, verify issuer/audience/lifetime/permissions, narrow scope and duration, mitigate replay, and prepare revocation plans for token exposure.
