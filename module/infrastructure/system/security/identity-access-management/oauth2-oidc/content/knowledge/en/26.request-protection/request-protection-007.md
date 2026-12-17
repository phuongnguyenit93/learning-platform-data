# Request URI, Expiration, and Replay Protection

An authorization request in OAuth 2.0 and OpenID Connect (OIDC) carries parameters determining which client is requesting access, how the user will be authenticated, which API receives the token, and what permissions are requested. If a request is modified, replayed, or retrieved from an untrusted source, an attacker can alter the login transaction, steal an authorization code, or make the Authorization Server (AS) process a request different from the original intent. Therefore, requests must be bound by origin, integrity, expiration, and usage count.

`request_uri` is a way to reference a Request Object or a previously submitted authorization request, depending on the OIDC/OAuth mechanism in use. It is not `redirect_uri`, not an API URL, and not an access token. Two common mechanisms are OIDC Request Objects referenced via `request_uri`, and Pushed Authorization Requests (PAR), where the client sends the request to the AS beforehand and receives a short-lived reference URI. Both must be protected against forged URIs, unintended fetching, expiration, and replay.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, this lesson connects request integrity with authorization codes, PKCE, state, nonce, JWT Request Objects, PAR, token lifetimes, and replay detection. These principles apply to web, mobile, and service applications generally; they do not depend on Java, Spring, or Spring Security.

## 1. Distinguishing URIs in OAuth/OIDC

An authorization flow may contain several URIs serving different roles. Confusing them easily leads to open redirects, SSRF, or accepting requests from the wrong target.

| URI/Parameter | Role | Used By |
|---|---|---|
| `authorization_endpoint` | Endpoint receiving authorization requests | Browser/client redirects to the AS/OP |
| `token_endpoint` | Endpoint exchanging authorization codes or grants for tokens | Client sends request over back-channel |
| `redirect_uri` | Address where the AS returns the authorization response to the client | AS delivers code/error to the registered client |
| `request_uri` (OIDC Request Object) | URI where the OP can fetch the Request Object containing authn/authz parameters | OP fetches per OIDC rules and trust policy |
| `request_uri` (PAR) | Handle returned by the AS after storing a pushed authorization request | Browser sends this handle to the authorization endpoint |
| `resource` | Identifier of the resource server for which the client wants a token | AS uses it to enforce policy/audience |
| `jwks_uri` | Endpoint publishing the JWK Set | Client/resource server retrieves public keys for a trusted issuer |

`redirect_uri` is where results are returned. `request_uri` is a reference to the request content. Never substitute one for the other. `request_uri` also does not prove the user has logged in or granted consent; the AS still must validate the client, request, session, consent, and policy.

## 2. Request Objects and `request_uri` in OIDC

OIDC allows a client to send a **Request Object** containing authorization request parameters as a JWT. A Request Object can be sent directly via the `request` parameter, or referenced via `request_uri` for the OP to fetch from the provided URI.

Request Objects are useful when you need to:

- Protect request parameter integrity with a signature.
- Group sensitive parameters into a structured object.
- Reduce the length of the authorization request URL.
- Enforce a signed request profile per client/OP policy.
- Support authentication requests with specific assurance levels, `max_age`, `claims`, `nonce`, or scopes.

Illustrative Request Object payload example:

```json
{
  "iss": "mobile-client",
  "aud": "https://id.example.org",
  "client_id": "mobile-client",
  "response_type": "code",
  "redirect_uri": "com.example.app:/oauth2redirect",
  "scope": "openid profile orders.read",
  "state": "RANDOM_STATE",
  "nonce": "RANDOM_NONCE",
  "iat": 1796374800,
  "exp": 1796375100,
  "jti": "request-object-id-unique-91c2"
}
```

This is an illustrative payload, not a signed JWT. A Request Object must be packaged/signed according to a profile accepted by the OP. Claims, audience, and signing rules must match OIDC configuration and the contract between client and OP. Do not assume every claim in the example is mandatory for every deployment.

### Using `request_uri`

Instead of sending the entire Request Object, the client can send a reference URI:

```http
GET /authorize?
  client_id=mobile-client&
  request_uri=https%3A%2F%2Fclient.example.org%2Foidc%2Frequests%2Fopaque-handle HTTP/1.1
Host: id.example.org
```

The OP fetches the Request Object from the URI according to OIDC rules and configured policy. The URI must be protected by HTTPS and originate appropriately per client registration. Never let a request URI point to an arbitrary endpoint supplied by a user or untrusted request.

### What to Check When the OP Fetches a Request Object

- Does the URI use HTTPS and comply with registration/client policy?
- Is the host/domain within allowed sources for that client?
- Does the Request Object have a valid signature with the exact client's key, if signing is required by the profile?
- Do `iss`, `aud`, `client_id`, and identifying parameters match the client/request context?
- Are `exp`, `iat`, `nbf` (if present) valid per time and clock-skew policy?
- Has `jti` been used previously within the replay-protection window, if required by the profile?
- Do parameters inside the Request Object conflict with outer parameters; apply OIDC precedence/rejection rules rather than arbitrarily mixing them?
- Are response size, redirects, and fetch attempts bounded?

## 3. PAR: Pushed Authorization Requests

**Pushed Authorization Requests (PAR, RFC 9126)** allows a client to send the authorization request directly to the AS's PAR endpoint over the back-channel. The AS validates and stores the request, then returns `request_uri` along with `expires_in`. The client only puts this handle into the browser authorization request.

PAR reduces sending sensitive parameters in URLs/front-channel, prevents overly long URLs, and allows the AS to validate the request before the browser is directed to the login page.

```mermaid
sequenceDiagram
    participant C as OAuth/OIDC Client
    participant AS as Authorization Server
    participant B as Browser
    C->>AS: POST PAR: client auth + authorization parameters
    AS->>AS: Validate client, redirect, scope, resource and policy
    AS->>AS: Store pushed request with expiry and client binding
    AS-->>C: request_uri + expires_in
    C->>B: Open /authorize?client_id=...&request_uri=...
    B->>AS: Authorization request with opaque handle
    AS->>AS: Resolve stored request and verify expiry/binding
    AS->>B: Login / consent if needed
    AS-->>C: Redirect response to registered redirect_uri
```

Abbreviated PAR request example:

```http
POST /par HTTP/1.1
Host: id.example.org
Authorization: Basic CLIENT_AUTHENTICATION
Content-Type: application/x-www-form-urlencoded

response_type=code&
client_id=web-portal&
redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&
scope=openid%20profile%20orders.read&
state=RANDOM_STATE&
nonce=RANDOM_NONCE&
code_challenge=PKCE_CHALLENGE&
code_challenge_method=S256
```

Example response:

```json
{
  "request_uri": "urn:ietf:params:oauth:request_uri:opaque-random-handle",
  "expires_in": 90
}
```

`expires_in` here is an example. The client must use the lifetime returned by the AS, not hard-code an assumption that every server grants 90 seconds. `request_uri` is an opaque handle: the client does not parse it, fabricate it, or modify its contents.

### Binding PAR `request_uri`

The AS must bind the handle to the client that initiated the request, make the handle unpredictable, and reject expired handles. The AS must also control reuse of the handle per the semantics and policy of the PAR implementation. The client should use the handle strictly for the intended transaction, never share it across tabs, users, or other clients, and stop using it after `expires_in` elapses.

PAR does not replace PKCE, state, nonce, redirect URI validation, or token verification. PAR protects pushing and referencing the authorization request; the remaining controls protect other boundaries of the flow.

## 4. Expiration of Request Objects and Request Handles

A request needs an expiration to limit the window in which an exposed or replayed request can still be accepted. Expiration can be expressed via `exp` on a Request Object JWT or `expires_in` in a PAR response. The AS can also apply internal limits on request storage duration.

| Data | Time Representation | Purpose |
|---|---|---|
| Request Object | `iat`, `exp`, possibly `nbf` | Limits when the Request Object is accepted |
| PAR handle | `expires_in` in PAR response | Limits how long `request_uri` remains usable |
| Authorization code | Short lifetime set by AS | Limits the window to exchange the code for tokens |
| Access token JWT | `iat`, `nbf`, `exp` per profile | Limits how long APIs accept the token |
| Refresh token | Expiry/idle/absolute lifetime per policy | Limits how long new access tokens can be requested |
| DPoP proof | `iat`, `jti`, and nonce if applicable | Limits proof lifetime and detects replay |

Never use one blanket lifetime across all credential types. Request Objects, PAR handles, authorization codes, access tokens, and refresh tokens serve different purposes, so lifetimes must be chosen individually per protocol and risk.

## 5. `iat`, `nbf`, `exp`, and Clock Skew

For JWTs, time claims typically have the following meanings:

- `iat` (Issued At): timestamp when the token/request was issued.
- `nbf` (Not Before): timestamp before which the token/request is not yet accepted.
- `exp` (Expiration Time): timestamp at which the token/request is no longer accepted.

The verifier must enforce the time rules of the profile in use. For example, reject a JWT once `exp` has passed; reject before `nbf`; verify `iat` is not too far in the future or too old if policy imposes an age limit. `iat` by itself does not expire a token unless there is a corresponding lifetime policy or `exp`.

### Clock Skew

Machines can drift by a few seconds. Systems typically allow a small, bounded clock skew when checking `exp`/`nbf`. However, widening skew too much extends the window in which tokens/requests remain accepted.

Practices:

- Synchronize server clocks using a trusted time source.
- Use a small, consistent, and documented clock skew tolerance.
- Never accept a token with an overly distant `exp` simply due to clock skew.
- Use monotonic clocks for deadlines/timeouts in client processes so system clock changes do not break timers.
- Monitor clock drift and alert when thresholds are exceeded.

## 6. Replay Protection Using `jti`

`jti` (JWT ID) is the unique identifier of a JWT. For Request Objects or JWT assertions, the issuer can generate a fresh `jti` for each request. The verifier can store a record of accepted `jti` values for as long as the token remains valid to detect resubmission of the same JWT.

A replay cache typically uses a composite key of issuer, client, and `jti`, for example:

```text
replay-key = issuer || client_id || token_purpose || jti
```

Upon receiving a request:

1. Verify signature and claims before trusting `iss`, `client_id`, or `jti`.
2. Check expiration and audience.
3. Attempt to write the replay key using an atomic "create only if not exists" operation.
4. Set the key's TTL through the end of the token's validity window, plus appropriate clock-skew policy.
5. If the key already exists, reject the request as a replay per profile/policy.

The replay cache must operate consistently across all AS/OP instances. If each instance maintains an independent local cache, the same JWT can be sent to another instance and bypass replay detection. Use a shared store or partitioning/routing mechanism ensuring consistency.

Do not store raw full JWTs or tokens as replay keys. Use verified issuer, purpose, and identifier; protect the cache from unauthorized reads/writes and bound entry count to prevent DoS via random `jti` flooding.

### `jti` Does Not Prevent Replay by Itself

Merely having a `jti` claim in a JWT does not prevent token replay. The verifier must actually check uniqueness and store used state. Without a replay cache or equivalent nonce mechanism, an attacker can replay the same JWT throughout its validity window.

## 7. Replay Protection in the Authorization Code Flow

An authorization code is a short-lived, single-use credential bound to a client/redirect URI by the AS. The client exchanges the code at the token endpoint; the AS must reject already-used, expired, wrong-client, or mismatched-redirect-URI codes per grant rules.

Coordinated controls:

- Authorization codes have high entropy and short lifetimes.
- Codes can be exchanged only once; the AS must handle code consumption atomically.
- Clients use PKCE to bind the code to `code_verifier`.
- Clients check `state` to link callbacks to the initiated transaction.
- With OIDC, clients verify `nonce` inside the ID token.
- The AS verifies redirect URI against the registered value bound to the authorization request.
- Clients never log codes, verifiers, state, or tokens.

PKCE stops an interceptor from exchanging a stolen code without the verifier. One-time codes stop reusing an exchanged code. State prevents attaching callbacks to the wrong transaction. Nonce prevents ID tokens from being replayed or attached to the wrong request. No single control replaces all the others.

## 8. Request Object Replay and `jti`

If a Request Object is a signed JWT, a copy of the JWT can be replayed while it remains valid. For profiles requiring replay protection, the client should generate a unique `jti` and the OP needs to track used identifiers within the validity window.

Example scenario:

1. The client generates Request Object `RO-1` with `jti=J1`, `iat`, and `exp`.
2. The OP verifies the signature and accepts the request; records `J1` as used.
3. An attacker replays the same Request Object before `exp`.
4. The OP detects `J1` already exists in the replay cache and rejects it per policy.

If the OP does not support replay detection for Request Objects, you must rely on short lifetimes, request binding, and other controls required by the profile/deployment. Never claim `jti` automatically makes requests one-time use.

## 9. PAR Handles and Replay

PAR stores the authorization request at the AS and returns an opaque `request_uri`. The risk if a handle leaks or is replayed depends on how the AS binds the handle to the client, sets expiration, and manages state.

The AS needs to:

- Generate high-entropy, unpredictable handles containing no inferable sensitive data.
- Bind the handle to the authenticated/registered `client_id`.
- Attach an explicit expiration and reject after `expires_in`.
- Limit lookup attempts and protect handles against enumeration.
- Control reuse of the same handle per deployment policy, preventing a handle from being used in another transaction.
- Prevent clients from altering pushed parameters by adding conflicting front-channel parameters.
- Audit handle creation, usage, expiration, and rejection events without logging full sensitive values.

The client needs to:

- Keep the handle bound strictly to the right transaction and client.
- Use it promptly within the timeframe allowed by the AS.
- Never share handles via analytics, URL logs, or untrusted channels.
- When expired or when a transaction is aborted, create a new PAR request instead of reusing the old handle.

A PAR handle is a reference to a request stored at the AS; it is not a secret replacing client authentication, state, PKCE, or consent. If the AS enforces one-time use, the client must treat a used handle as consumed and request a new handle for the next attempt.

## 10. Protecting `request_uri` Sources Against SSRF

When an OP has to fetch a Request Object from `request_uri`, that is an outbound network operation that can be influenced by authorization request data. If the OP accesses arbitrary URLs, an attacker can abuse the OP as an SSRF proxy to probe internal networks or access metadata endpoints.

Measures:

- Only accept `request_uri` values per OIDC rules and client registration; prefer registered URIs or allowlisted sources.
- Require HTTPS and verify TLS certificates.
- Disallow URLs pointing to loopback, link-local, private management networks, or cloud metadata endpoints unless configured very specifically for internal use.
- Block redirects to other hosts or enforce the allowlist after every redirect; ideally do not follow arbitrary redirects.
- Mitigate DNS rebinding by inspecting resolved IP addresses and controlling the actual connection target.
- Limit connection timeouts, response sizes, redirect counts, and fetch attempts.
- Never send AS cookies, Authorization headers, or internal credentials to referenced hosts.
- Do not let proxy/environment variables expand outbound routes beyond policy.
- Cache/rate-limit fetches per client and request; protect against request storms.

Never take `jku`, `x5u`, or `request_uri` from an unverified token/request as an arbitrary key source or data source. Each URI has its own semantics and allowlist; never share an unrestricted URL fetcher across them.

## 11. URIs and Sensitive Data in the Front-Channel

Authorization requests sent through a browser can appear in address bars, browser history, reverse proxy logs, analytics, referrers, or screenshots. Never put passwords, client secrets, access tokens, refresh tokens, or unnecessary personal data in query strings.

PAR reduces the number of authorization parameters appearing in the front-channel because the browser carries only `client_id` and `request_uri` per profile. However, `request_uri` is also a handle needing protection and can show up in URLs/logs; use opaque values, short lifetimes, and log redaction.

Practices:

- Use PAR when appropriate and supported by the AS for complex/sensitive requests.
- Never put credentials or tokens into client-created `request_uri` queries.
- Avoid logging full authorization URLs or PAR handles unnecessarily.
- Use HTTPS for all endpoints and redirects.
- Set an appropriate Referrer Policy for callback/application pages.
- Strip authorization codes from the URL after processing the callback.
- Never use URL shorteners or analytics redirects for protocol URIs.

## 12. Replay Protection for DPoP Proofs and JWT Assertions

Beyond Request Objects, OAuth can use JWT assertions for client authentication or DPoP proofs to demonstrate possession of a private key. These JWTs also require lifetimes and replay protection.

### JWT Client Assertions

With `private_key_jwt` per RFC 7523, the client signs an assertion and sends it to the token endpoint. The AS must verify issuer/subject/audience, short lifetime, signature, and `jti` per replay protection policy. Already-used assertions must not be accepted again within the validity window if the profile requires one-time use.

### DPoP Proofs

DPoP proofs per RFC 9449 typically include `htm`, `htu`, `iat`, `jti`, and optionally `nonce`. The resource server/token endpoint verifies that the proof matches HTTP method and URI, creation time, key thumbprint, and nonce per policy. Replay detection must record `jti` within a short window and reject already-used proofs.

DPoP does not replace access token validation. The resource server still must verify the access token, audience, scope, and `cnf` binding claim per profile. A proof replayed at another endpoint or with another method must fail when `htu`/`htm` are verified properly.

## 13. Short Lifetimes Without Breaking User Experience

Lifetimes must balance security, fault tolerance, and usability. A Request Object/PAR handle only needs to exist long enough for the browser to start authorization. Authorization codes must be short because they are token-exchange credentials. Access tokens are typically shorter than refresh tokens. Refresh tokens need absolute lifetime, idle timeout, and rotation/sender-constraint policies depending on client type.

| Data Type | Lifetime Principle | When Expired |
|---|---|---|
| Request Object | Short enough for one authorization transaction | OP rejects; client creates a new request |
| PAR `request_uri` | Use `expires_in` returned by AS; never extend it | Client creates a new PAR request |
| Authorization code | Short and single-use | Client initiates a new authorization flow if needed |
| Access token | Bounded by resource and API risk | Request new token via valid grant |
| Refresh token | Absolute/idle expiry and rotation or sender constraint per policy | New authorization or re-authorization flow |
| DPoP proof | Very short window and replay-protected | Generate a new proof for the new request |

Never use long lifetimes just to avoid handling expiration errors. If a user flow takes more time, the client can initiate a new authorization request after checking transaction state; never extend an expired credential or reuse an old code.

## 14. Clock Synchronization and Deadline Checks

AS/OP/resource server nodes must synchronize clocks. Clock drift can cause tokens to be rejected prematurely or accepted longer than intended.

Recommendations:

- Synchronize servers using NTP or the platform's trusted time service.
- Monitor drift across nodes and alert when thresholds are exceeded.
- Use a small, consistent clock skew tolerance in verifiers.
- Never allow `exp` far in the future merely because one system has a bad clock.
- Use monotonic clocks for internal timeouts and polling/request deadlines.
- Calculate PAR deadlines on the client from response receipt time plus `expires_in`; do not rely on browser wall-clock time to extend them.
- Handle network timeouts independently from protocol lifetimes; a request timeout does not automatically extend credential validity.

## 15. Replay Caches in Distributed Environments

An AS/OP may run multiple instances behind a load balancer. If a replay cache resides only in each instance's memory, an attacker can send the same JWT/request to a different instance to bypass `jti` checks.

A distributed replay cache needs:

- Keys namespaced by issuer/client/purpose/`jti`.
- Atomic writes, such as create-if-absent or compare-and-set.
- TTL matching the request/proof validity window plus clock skew.
- Strong enough consistency so two instances cannot concurrently accept the same identifier.
- Entry count and rate limits to mitigate DoS.
- No storage of raw tokens or unnecessary personal data.
- A strategy when the cache is unavailable: fail closed for flows requiring mandatory replay protection, or use an evaluated fallback; never silently skip checks.

Conceptual logic example:

```text
function acceptOnce(issuer, client, purpose, jti, ttl):
    key = issuer + ":" + client + ":" + purpose + ":" + jti
    inserted = replayStore.putIfAbsent(key, "seen", ttl)
    if inserted:
        return ACCEPT
    return REPLAY
```

This is pseudocode. Implementations must ensure `putIfAbsent` is atomic on the shared store. Do not implement a "read to check existence then write" pattern with two separate operations, because two concurrent requests could both see the key as absent.

## 16. Error Handling and Retries

When `request_uri` expires, a Request Object expires, or replay is detected, the client must not blindly retry the same old request indefinitely. It must check state and start a new transaction if the user still wants to proceed.

| Scenario | AS/OP Behavior | Client Behavior |
|---|---|---|
| PAR handle expired | Reject handle | Send a new PAR request with fresh state/nonce/PKCE |
| Request Object expired | Reject Request Object | Create a new Request Object, re-sign, and issue a new URI if using `request_uri` |
| `jti` already seen | Reject replay per policy | Do not resend the same assertion/request; generate a new identifier for a new transaction |
| Authorization code already used | Reject token request | Do not retry the old code; start a new authorization if needed |
| PKCE verifier mismatch | Reject code exchange | Abort transaction; do not guess random verifiers |
| Clock skew exceeded | Reject token/request per policy | Fix clock and initiate a new request once resolved |
| Request URI fetch failed | OP rejects or returns appropriate error | Check configuration/availability; do not switch to an arbitrary URL |
| Replay cache unavailable | Do not skip mandatory checks | Client performs controlled retry after service recovers |

Retries are only appropriate for transient errors and must use timeouts/backoff. Never retry authentication failures, replays, bad signatures, wrong audiences, or expirations with the same credential.

## 17. Logging and Auditing Without Leaking Requests

Logs must support investigating replayed requests or abused handles without turning into a credential store.

Safe to log:

- Client ID identified from configuration.
- Issuer and handling endpoint.
- Correlation ID and internal transaction ID.
- Receipt timestamp, expiry check outcome, and standardized error codes.
- Protected fingerprint/identifier of the Request Object or PAR handle if needed.
- Duplicate `jti`, expired request URI, audience mismatch, or fetch policy violation events.
- IP/network metadata per the system's privacy and retention policies.

Do not log:

- Client secrets, private keys, or intact client assertions.
- Authorization codes, access tokens, refresh tokens, or ID tokens.
- PKCE verifiers, session cookies, or user credentials.
- Full `request_uri` values that could still be replayed as valid handles.
- Full authorization URLs containing sensitive parameters.

Logs must be access-controlled, tamper-resistant, and retention-limited. If you need to correlate a handle, log a one-way hash/fingerprint instead of the raw value.

## 18. End-to-End Example: PAR, Request Objects, and Replay Protection

A web client needs to authenticate a user and request `orders.read` for the orders API.

1. The client generates state `S1`, nonce `N1`, PKCE verifier `V1`, and challenge `C1`.
2. The client builds an authorization request with the registered redirect URI, `scope=openid orders.read`, orders API resource, and PKCE challenge.
3. The client sends the request to the PAR endpoint over TLS and authenticates per client registration.
4. The AS validates client, redirect URI, scope, resource, and policy; stores the request bound to the client with a deadline.
5. The AS returns `request_uri=R1` and `expires_in`.
6. The client opens the browser to the authorization endpoint with `client_id` and `request_uri=R1`.
7. The AS looks up R1, verifies client binding and expiry, and proceeds to login/consent.
8. The AS returns the authorization code to the redirect URI.
9. The client verifies state S1 and exchanges the code using verifier V1.
10. The AS verifies the code is unused, PKCE verifier, and redirect/client binding; issues tokens.
11. The client verifies the ID token with nonce N1 and only then establishes a session.
12. If R1 is resubmitted after expiry or after being marked consumed per policy, the AS rejects it and requires the client to create a new PAR request.

```mermaid
flowchart TD
    A[Client generates state, nonce, PKCE] --> B[POST authorization request to PAR]
    B --> C[AS authenticates client and validates request]
    C --> D[AS stores request, bound to client and expiry]
    D --> E[AS returns request_uri + expires_in]
    E --> F[Browser opens authorization endpoint with request_uri]
    F --> G{Handle unexpired and matches client?}
    G -- No --> H[Reject, client creates new PAR request]
    G -- Yes --> I[Login and consent]
    I --> J[Callback with code + state]
    J --> K[Client checks state and exchanges code + verifier]
    K --> L[AS checks one-time code and PKCE]
    L --> M[Token response]
    M --> N[Client verifies ID token nonce and creates session]
```

This example illustrates multiple coexisting layers of defense: PAR protects the authorization request in the back-channel, the request URI carries client binding and expiry, state protects the callback, PKCE protects the code, nonce protects the ID token, and one-time codes prevent repeated code exchange.

## 19. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Confusing `request_uri` with `redirect_uri` | Misconfigured callback/fetch, potentially causing unsafe redirects or fetches | Clearly separate roles and policies for each URI |
| Letting OP fetch arbitrary URLs | SSRF, internal network probing, or metadata endpoint access | Allowlist, HTTPS, DNS/IP checks, redirect controls, and egress policy |
| PAR handle not bound to client | Another client can use an exposed handle | Bind handle to the authenticated client ID |
| Low handle unpredictability | Enumeration or using another client's request | High entropy, rate limiting, and not leaking existence |
| Not validating `expires_in`/`exp` | Old requests continue to be accepted | Short lifetimes, expiry validation, and cleanup |
| Assuming `jti` automatically stops replay | Same JWT can still be replayed multiple times | Atomic, distributed replay cache |
| Local-only replay cache | Replay across another instance can succeed | Shared store or consistency mechanism |
| Allowing overly wide clock skew | Extends replay window | Clock synchronization and small skew |
| Retrying old authorization codes | Reusing consumed codes | One-time codes; start a new flow when needed |
| Dropping PKCE when using PAR | PAR does not protect against code interception | Use PKCE independently of PAR |
| Logging full request URIs/authorization URLs | Leaks handles or transaction data | Redaction and fingerprinting |
| Mixing outer parameters with Request Object contrary to profile | Alters request semantics or violates policy | Apply OIDC/JAR precedence rules strictly, reject conflicts |
| Using static request URIs with sensitive content | Unauthorized parties can access content | Protect endpoints, avoid sensitive data in URIs, use short-lived handles |
| Not bounding fetch responses | DoS via large/slow responses | Timeouts, response-size caps, and rate limits |

## 20. Implementation Checklist

- Are `request_uri`, `redirect_uri`, `authorization_endpoint`, and `token_endpoint` clearly distinguished?
- If using Request Objects, are signature, issuer/client, audience, and expiration verified per profile?
- If using `request_uri`, is the URI source bound to client registration and HTTPS?
- Does the OP block SSRF, off-allowlist redirects, DNS rebinding, and internal network access?
- If using PAR, does the AS bind handles to client IDs, generate unpredictable handles, and return `expires_in`?
- Does the client use the exact handle and stop using it after expiry?
- Does the AS control replay/duplicate use of request handles per policy?
- Are `iat`, `nbf`, `exp` checked with small clock skew and synchronized clocks?
- Do Request Objects/assertions have unique `jti` values when required by profile?
- Does the replay cache have atomic writes, shared consistency, and appropriate TTLs?
- Do authorization codes have short lifetimes, client/redirect binding, and one-time use?
- Are PKCE `S256`, state, and OIDC nonce used independently for their intended purposes?
- Do DPoP proofs/client assertions have expiry and replay detection per profile?
- Do retries distinguish transient errors from replay, expiry, and auth failures?
- Do logs omit codes, tokens, verifiers, secrets, and sensitive handles?
- Have expired handles, client mismatch, request replay, duplicate `jti`, clock skew, SSRF, and replay cache outages been tested?

## 21. Standards References

- **OpenID Connect Core 1.0:** Request Object, `request_uri`, authentication request, and related OIDC rules.
- **JWT-Secured Authorization Request (JAR) – RFC 9101:** authorization requests encapsulated and protected using JWTs.
- **Pushed Authorization Requests (PAR) – RFC 9126:** pushing authorization requests to the AS over the back-channel and receiving `request_uri` with lifetime.
- **OAuth 2.0 – RFC 6749:** authorization requests, authorization codes, and token endpoints.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** binding codes to the request-initiating client.
- **JSON Web Token (JWT) – RFC 7519:** time claims `iat`, `nbf`, `exp`, and `jti`.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for protecting authorization flows, tokens, and preventing replay.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** proofs bound to method/URI, timestamp, nonce, and replay protection.
- **JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants – RFC 7523:** JWT assertions and client authentication.

Request URIs and expirations create boundaries on how authorization requests are referenced and used. Request Objects must be verified by origin and profile; PAR handles must be unpredictable, bound to the client, and expire promptly; `jti` stops replay only when the verifier stores and checks used state. Combining these with one-time codes, PKCE, state, nonce, clock synchronization, and a distributed replay cache protects OAuth/OIDC transactions across browsers and services.
