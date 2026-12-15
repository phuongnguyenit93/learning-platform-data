# Token Theft, Replay, and Abuse of Unexpired Tokens

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** JWT Attacks  
> **Scope:** Analysis of theft, replay, and abuse of active tokens at the JWT, OAuth, and system-security layers; independent of Java, Spring, or any specific framework.

An access token can be completely validly signed and still be abused if an attacker steals it. With a **bearer token**, whoever holds the token can present it to a resource server and be treated as the legitimate holder, provided the token has not expired and all remaining verification checks pass.

This attack requires neither breaking JWT signatures, knowing the issuer's private key, nor altering the payload. An attacker merely obtains a copy of a valid token and replays it before it expires or is revoked. If the token carries broad scopes, wide audiences, long lifetimes, or can obtain fresh tokens, the damage can extend far beyond a single request.

Defense requires addressing the entire chain: **prevent token leakage → limit token value → bind tokens to senders where appropriate → detect replay → revoke quickly → investigate actions taken**. Checking only signatures and `exp` cannot detect that a token has been copied.

## 1. Bearer Tokens and the Nature of Replay

### 1.1. Why Can Anyone Holding the Token Use It?

A bearer token is a credential whose authority comes from possession. Clients send the token in requests, typically via the `Authorization` header:

~~~http
GET /accounts/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
~~~

The resource server validates the token per profile: signature or introspection status, issuer, audience, token type, expiration, scopes, and resource permissions. If all checks pass, the request may be accepted.

In the standard bearer model, the server lacks cryptographic proof of whether the current sender is the original device or process that received the token. A copied token can be transmitted from a different device.

### 1.2. What Is Token Replay?

**Token replay** is reusing an already issued and still-accepted token to make another request or repeat an earlier request.

Two common forms:

- **Credential replay:** an attacker steals an access token and uses it for new requests within the token's audience/scope.
- **Request replay:** an attacker captures an authenticated request and resends it, potentially aiming to repeat an action such as creating an order or transitioning state.

Both can occur together, yet they are not identical. A bearer access token is typically designed for reuse across many requests during its validity window; hence marking a token single-use does not fit every access token. For non-repeatable business actions, add request/transaction-level anti-replay.

### 1.3. A Valid JWT Does Not Equal a Valid Request

A JWT signature confirms the payload was signed by the corresponding key and has remained unaltered since signing, assuming the key is secure. It does not prove:

- The token still belongs to the sender making the request.
- The token has not been copied.
- The session or grant has not been revoked.
- The user still holds those permissions right now.
- The request has never been executed before.
- The current transaction reflects the user's genuine intent.

If a token is stolen, the attacker can send the intact token unmodified. The signature remains valid; resource servers need additional signals to prevent or detect unauthorized use.

## 2. Conditions Required to Abuse a Stolen Token

An attacker typically needs simultaneously:

1. A copy of the token or the ability to invoke it inside the victim's runtime.
2. A token that is unexpired and not revoked/blocked.
3. A resource server that accepts the token.
4. An audience matching that resource server.
5. Scopes/permissions sufficient for the target action.
6. Absence of a sender constraint the attacker cannot satisfy.
7. Absence of state, replay, or risk checks strong enough to reject the request.

~~~mermaid
flowchart TD
    A[Token exposed] --> B{Is token still valid?}
    B -->|No| X[Reject]
    B -->|Yes| C{Audience and token type match?}
    C -->|No| X
    C -->|Yes| D{Has sender constraint?}
    D -->|Yes| E{Can attacker prove key/certificate?}
    E -->|No| X
    E -->|Yes| F[Check permissions and state]
    D -->|No| F
    F --> G{Scope, resource, and state pass?}
    G -->|Yes| H[Request may be accepted]
    G -->|No| X
~~~

This diagram shows typical verification layers. Systems may add session checks, risk scores, device signals, transaction checks, or step-up authentication.

### 2.1. The Token Must Still Be Within Its Acceptance Window

Attackers exploit the window between token exposure and expiration or revocation. That window depends on:

- Access token lifetime.
- Verifier clock skew/leeway.
- Active-state cache TTL.
- Revocation event propagation delay.
- Operations detection and response time.
- Ability to refresh or exchange tokens.

The `exp` claim neither deletes tokens from devices nor revokes stolen copies. It only instructs verifiers to reject tokens past expiration per policy.

### 2.2. Audience and Scope Bound the Blast Radius

A token with a narrow audience works only at the designated resource server. Minimal scopes restrict which actions an attacker can attempt.

A token carrying multiple audiences or broad admin permissions creates a larger abuse surface. Never mint a shared access token across unrelated APIs merely to simplify clients when resources have distinct trust boundaries.

### 2.3. Access Tokens and Refresh Tokens Have Different Value

Access tokens grant resource access for a bounded period. Refresh tokens can obtain fresh access tokens and therefore carry longer-lived value.

If a refresh token leaks, an attacker can sustain access across successive access tokens, depending on grant rules, rotation, and reuse detection. Shortening access token lifetimes alone is insufficient if refresh tokens can still be stolen and used.

## 3. Sources of Token Exposure

### 3.1. Browser Storage and XSS

If access tokens or refresh tokens are stored in `localStorage`/`sessionStorage`, same-origin JavaScript can read them. XSS or compromised third-party scripts can exfiltrate tokens.

XSS vectors include:

- Unsafely rendered user-submitted content.
- DOM injection or URL data fed into HTML.
- Compromised frontend dependencies or CDN scripts.
- Tag managers, analytics, widgets, or embedded scripts with page execution rights.
- Compromised deployment accounts or frontend release pipelines.

Even if a token is never exfiltrated, XSS can call APIs inside the active session with the user's authority. `HttpOnly` cookies prevent JavaScript from reading the cookie, yet do not prevent malicious scripts from issuing same-origin requests.

### 3.2. Logs, Tracing, and Observability Systems

Tokens can accidentally appear in:

- Verbatim `Authorization` headers logged on servers.
- Gateway, proxy, or API request/response logs.
- Distributed tracing span attributes.
- Error reports, crash dumps, or debug snapshots.
- Frontend analytics events or telemetry.
- Support tools capturing request payloads.

Observability systems are often shared across teams and retained long-term. A token written to logs can be replicated across systems and become hard to purge completely.

### 3.3. URLs, Browser History, and Referrers

Never place bearer tokens in query strings or URLs. URLs can end up in:

- Browser history and bookmarks.
- Web server/proxy access logs.
- `Referrer` headers during certain navigations.
- Screenshots, clipboards, or support systems.
- Analytics tools recording page views and events.

For OAuth callbacks, adhere to proper authorization flows and protect authorization codes, `state`, and `nonce`; never turn URLs into a transport for access tokens.

### 3.4. Endpoints and Browser Extensions

Malware, over-privileged browser extensions, remote-control software, or compromised OS accounts can read browser data, intercept requests, or hijack active sessions.

Sender-constrained tokens offer limited help if an attacker controls the client process itself and can invoke private-key signing operations.

### 3.5. Service-to-Service and Infrastructure

Tokens can leak when:

- A service logs tokens or pushes them onto unprotected queues.
- Credentials are embedded in images, repositories, CI/CD variables, or config files.
- Backups/snapshots contain tokens or session state.
- A proxy/gateway is compromised.
- Tokens are forwarded to downstream services that do not need that authority.
- An over-privileged service is exploited as a confused deputy.

Browsers are not the only leak surface. Any component able to observe or store `Authorization` headers belongs in the threat model.

### 3.6. Users and Operational Workflows

Tokens can be pasted into chats, tickets, emails, screenshots, or support tools. Staff may copy sample requests containing live tokens into docs or public issues.

Documentation, bug reports, and test fixtures must use mock tokens, never live bearer credentials.

## 4. Token Theft and Replay Chains

### 4.1. Scenario: Access Token Exposed from Frontend

Suppose an SPA stores an access token in browser storage:

1. The user logs in and receives an access token.
2. The app stores the token client-side for API calls.
3. An XSS flaw or compromised third-party script executes in the origin.
4. The script reads the token or calls APIs on behalf of the user.
5. If exfiltrated, the attacker replays the copy from another environment.
6. The resource server checks signature, issuer, audience, and `exp`; all pass.
7. Without sender constraints, revocation state, or risk controls, unauthorized requests succeed.

### 4.2. Scenario: Token Exposed in Logs

1. A gateway logs raw `Authorization` headers for debugging.
2. Logs flow into a centralized platform accessible to many teams.
3. A log-viewer account is compromised or logs are exported insecurely.
4. The attacker extracts an unexpired token.
5. The attacker replays the token from another client.
6. The API enforces only bearer semantics and cannot tell the token was copied.

### 4.3. Scenario: Refresh Token Stolen

1. A long-lived refresh token leaks from storage or a backup.
2. The attacker sends the refresh token to the authorization server.
3. If active and unconstrained by sender, the server mints a fresh access token.
4. The attacker continues access after the old access token expires.
5. If refresh token rotation lacks reuse detection or proper family revocation, the attacker retains persistent access.

~~~mermaid
sequenceDiagram
    participant U as User/Client
    participant AS as Authorization Server
    participant RS as Resource Server
    participant A as Attacker
    U->>AS: Authenticate and request tokens
    AS-->>U: Access token + refresh token
    U->>U: Token stored or leaked
    U-->>A: Token stolen (unintended)
    A->>RS: Replay unexpired access token
    RS-->>A: Request may be accepted if no blocking layer exists
    A->>AS: Present leaked refresh token
    AS-->>A: May mint new access token if refresh token remains active
~~~

This diagram illustrates one possible attack path. Real outcomes depend on token type, sender constraints, rotation, grant status, and authorization/resource server policies.

## 5. Token Abuse by Token Type

| Token type | Abuse potential when exposed | What to control |
|---|---|---|
| Access token | Call APIs within audience, scope, and lifetime | Lifetime, audience, scope, revocation, sender constraints |
| Refresh token | Obtain new access tokens or sustain sessions | Rotation, reuse detection, grant/session revocation, sender constraints |
| ID token | Replay auth assertions in wrong flows or expose identity data | OIDC validation, `nonce`, audience/client binding, session policy |
| Password reset token | Reset passwords while still valid | Single-use, account binding, short lifetime, server-side state |
| Email verification token | Verify addresses or activate accounts | Single-use, exact subject/email, short lifetime |
| Transaction/action token | Repeat or confirm actions | `nonce`, transaction binding, atomic consume, intent confirmation |
| Service token | Call internal APIs with service privileges | Narrow audience, workload identity, least-privilege scopes, sender constraints |

Not every JWT is an OAuth access token. Determine endpoint profiles and behavior before choosing revocation or anti-replay controls.

### 5.1. ID Tokens Are Not Access Tokens

OpenID Connect ID Tokens supply authentication context to clients. They are verified under OIDC rules, including issuer, audience/client ID, expiration, `nonce` when applicable, and flow-specific rules.

Never send ID Tokens to resource APIs as bearer access tokens. If an ID Token is stolen, impact depends on how clients manage sessions and whether systems confuse ID Tokens with access tokens.

### 5.2. One-Time Tokens Must Track Server-Side State

For password reset, email verification, or transaction tokens, verifying signature and `exp` alone does not enforce single use. The server must store consumed/revoked state and update it atomically so concurrent requests cannot both succeed.

## 6. JWTs and the Limits of `exp`, `jti`, and Signatures

### 6.1. `exp` Bounds Time, Not Replay Within Lifetime

`exp` lets verifiers reject tokens after expiration. Prior to that instant, bearer tokens can still be replayed repeatedly if permitted by contract.

Short-lived access tokens shrink the exploitation window, yet:

- They do not stop an attacker using the token immediately after theft.
- They do not revoke copied tokens.
- They do not block compromised refresh tokens.
- They do not guarantee identical clocks and leeway across all verifiers.

### 6.2. `jti` Does Not Automatically Prevent Replay

`jti` is the JWT ID. It helps identify tokens and supports denylists or auditing, yet having a `jti` does not make a token single-use.

To use `jti` against replay, a system must:

- Guarantee `jti` uniqueness within a defined namespace.
- Store used/revoked state server-side.
- Query or synchronize state across verifiers.
- Handle concurrency atomically when multiple requests arrive together.
- Retain records long enough across `exp`, leeway, and policy windows.

For standard access tokens, the same `jti` legitimately appears across many requests. Never mark a `jti` consumed after the first request unless the contract explicitly defines the token/request as single-use.

### 6.3. A Valid Signature Does Not Prove the Sender Owns the Token

If an attacker obtains an intact token, its signature remains valid. Signatures protect integrity and origin; they do not bind the token to a client's device or private key.

To bind the sender, consider sender-constrained tokens such as DPoP or mTLS certificate-bound access tokens. These require matching proof/certificate presentation upon use.

### 6.4. JWTs Are Not Encrypted by Default

JWS JWTs normally merely Base64url-encode the header and payload and sign/MAC them. Anyone holding the token can read the payload; signatures do not conceal claims.

Never put passwords, secrets, private keys, or unnecessary sensitive data inside payloads. JWE protects confidentiality of contents, yet does not prevent replay of a stolen/decrypted bearer token if the protocol still permits bearer semantics.

## 7. Reducing Token Theft Risk

### 7.1. Protect Tokens in Transit

- Use HTTPS/TLS on all paths carrying tokens.
- Never pass bearer tokens in URLs.
- Never forward tokens to domains or services outside their audience.
- Never log raw `Authorization` headers.
- Protect connections between gateways and backends.
- Control redirects so tokens are never sent to unintended hosts.
- Keep tokens out of query strings, analytics events, exceptions, and telemetry.

TLS protects tokens against passive eavesdropping in transit, yet does not protect against compromised endpoints, logs, or devices.

### 7.2. Browser Storage

For browser applications:

- Avoid keeping long-lived refresh tokens in `localStorage`/`sessionStorage` when safer architectures exist.
- Short-lived access tokens may be kept in memory to reduce persistence, though XSS can still use them at runtime.
- Consider Backend-for-Frontend (BFF): the backend holds OAuth tokens while the browser holds only a session cookie.
- If using cookies, set `Secure`, `HttpOnly`, `SameSite`, and CSRF defenses.
- Prevent XSS via output encoding, safe DOM APIs, CSP, and dependency/third-party script controls.
- Clear state/tokens on logout or account switch, and revoke server-side sessions when needed.

`HttpOnly` prevents JavaScript from reading cookies yet does not stop XSS from issuing same-origin requests inside the session.

### 7.3. Protect Tokens in Backends and Services

- Never store tokens in source code, images, repositories, or public configs.
- Use secret managers/KMS appropriately for credentials and keys.
- Restrict access to logs, traces, backups, and token stores under least privilege.
- Redact `Authorization` headers and cookies at gateways, proxies, application logs, and tracing.
- Cap retention periods for token copies.
- Use workload identity or per-service token issuance instead of sharing a single over-privileged token.
- Never forward tokens across multiple hops to services that do not need that authority.

### 7.4. Limit Token Value

- Keep audiences as narrow as possible.
- Grant least-privilege scopes/permissions for the exact operations needed.
- Keep access token lifetimes short relative to risk.
- Omit unnecessary sensitive data.
- Isolate tokens per resource or trust domain where appropriate.
- Constrain refresh token privileges and client grants.
- Require step-up authentication or transaction confirmation for sensitive actions.

## 8. Reducing Replay Risk

### 8.1. Sender-Constrained Tokens

Sender-constrained tokens bind access tokens to a client's public key or certificate:

- **DPoP (RFC 9449):** the client signs a per-request proof bound to key, method, URI, and access token; the resource server checks `jti`, `iat`, `nonce` if applicable, and key binding.
- **mTLS (RFC 8705):** the access token is bound to a client certificate thumbprint. The resource server validates the certificate on the TLS connection and matches it against `cnf`.

An attacker holding only the token without the private key/certificate struggles to use the token from another client. If the attacker compromises the client itself or steals the key as well, this layer can be bypassed.

### 8.2. DPoP Proof Replay Differs from Access Token Replay

DPoP uses one proof JWT per request. The resource server must check:

- Proof signature and public JWK.
- Thumbprint matches `cnf.jkt` in the verified access token.
- `htm` and `htu` match the request.
- `ath` matches the access token sent alongside the request at the resource server.
- `iat` falls within the allowed window.
- Proof `jti` has not already been accepted.
- `nonce` if required by the server.

A DPoP proof replay cache is not an access token denylist. An access token may be used across many requests, each with a fresh proof. Conversely, an already-used proof must not be accepted again within the replay window.

### 8.3. mTLS Certificate-Bound Tokens

The authorization server embeds the certificate thumbprint in `cnf.x5t#S256`. The resource server compares it against the client certificate authenticated on the TLS connection.

If TLS terminates at a gateway, backends may trust certificate metadata only when verified by the gateway and forwarded over a protected internal channel. Never trust client-supplied certificate headers.

### 8.4. Nonces and Challenges for Sensitive Actions

For single-use actions or sensitive transactions, servers can issue challenges/nonces bound to:

- Transaction ID.
- User/session.
- Specific resource and action.
- Short expiration.
- Unused state.

Clients or users must fulfill the challenge per the designed flow. Servers must consume challenges atomically so concurrent requests cannot both succeed.

Random client nonces in requests carry no security value unless the server tracks and verifies corresponding state.

### 8.5. Idempotency Keys for Business Requests

Idempotency keys let servers recognize retries of the same business operation, such as creating a payment or order. The server stores results keyed by idempotency key and appropriate principal/resource.

Idempotency keys are not credentials and never replace authentication, authorization, or sender constraints. An attacker holding a valid token can supply a fresh idempotency key and still execute requests unless blocked by other controls.

### 8.6. IP, User-Agent, and Fingerprints Are Secondary Signals Only

IP or User-Agent shifts can help spot anomalies, yet should not act alone as decisive proof:

- Users roam across cellular, Wi-Fi, VPNs, and proxies.
- Many users share IP addresses.
- User-Agents are trivial to spoof.
- Fingerprints drift and raise privacy considerations.

Combine these signals inside risk engines, rate limiters, or step-up triggers; never equate them with proof of possession.

## 9. Revocation and Limiting the Abuse Window

### 9.1. Client-Side Token Deletion Is Not Enough

Logout can wipe tokens from a browser, yet an attacker may already hold a copy. Server-side state or a mechanism rendering old tokens unacceptable is required.

Options:

- Denylists keyed by issuer + `jti`.
- Session or grant revocation.
- Refresh token / token family revocation.
- Introspection per RFC 7662.
- Credential/session versioning.
- Blocking key identities during key-compromise incidents.

### 9.2. Short-Lived Access Tokens

Short lifetimes limit how long an exposed token works. However, balance against:

- Replay risk.
- Authorization server load from frequent refreshes.
- Caching and availability requirements.
- Revocation latency.
- Behavior when clients go offline or have unstable networks.

Do not pick a one-size-fits-all lifetime for every token type. Refresh tokens, access tokens, ID tokens, and one-time tokens serve different purposes.

### 9.3. Refresh Token Rotation and Reuse Detection

With refresh token rotation:

1. The client presents the current refresh token.
2. The authorization server issues a new refresh token and invalidates the old one.
3. If the old token is presented again, the server detects potential replay.
4. Per policy, the server revokes the token family/grant and requires re-authentication.

Rotation must account for race conditions and retries. Legitimate clients may retry timed-out requests; systems should distinguish legitimate retries from suspicious reuse by design. For public clients, RFC 9700 recommends sender-constrained refresh tokens or rotation with reuse detection under applicable conditions.

### 9.4. Hybrid Verification

Resource servers can verify JWTs offline and then query centralized status by `jti`, session, grant, or subject. Active caches must stay bounded by the revocation budget; emergency revocation events must override stale active caches.

Not every endpoint needs identical lookup depth. High-risk endpoints may require live online checks; lower-risk endpoints may accept short caches or short lifetimes when permitted by contract.

## 10. Detecting Stolen Tokens and Abuse

### 10.1. Anomaly Indicators

- Same token/session used concurrently from incompatible locations or devices.
- One token used across multiple ASNs/countries within short spans.
- Sudden request spikes or resource enumeration patterns.
- Unusual changes in User-Agent, TLS/client traits, or device signals.
- Requests outside the subject/client's normal behavior.
- Scopes exercised against sensitive endpoints never previously accessed.
- Old refresh tokens reused after rotation.
- Session activity continuing after logout or revocation.
- Valid audience/scope paired with inappropriate access patterns.

A single signal rarely proves token theft. Correlate risk signals, session state, audit logs, and user context.

### 10.2. What to Monitor

Collect the minimum necessary telemetry:

- Issuer/contract ID and token profile type.
- Verified subject/client/session ID.
- Audience, scope, and resource/action.
- Server-recorded issuance time and request timestamp.
- Key ID or safe token identifier, without raw tokens.
- IP/ASN and device metadata as needed, respecting privacy.
- Verification, revocation/introspection, and sender-constraint outcomes.
- Rejection reason codes and request correlation IDs.

Never write full JWTs, refresh tokens, session cookies, or private keys into logs. Use safely designed fingerprints/token IDs for correlation.

### 10.3. Distinguishing Legitimate Repeated Requests from Malicious Replay

An access token may legitimately be reused across many client requests. Never alert solely because the same `jti` appears multiple times.

Distinguish among:

- Distinct requests reusing the same access token as designed.
- Replayed DPoP proof `jti` values.
- Repeated consumption attempts on a one-time transaction token.
- Legitimate retries with the same idempotency key.
- A bearer token appearing simultaneously across incompatible devices/locations.

Each case carries distinct semantics and anti-replay defenses.

## 11. Responding to Token Theft

### 11.1. Confirm and Scope

1. Record an incident ID and detection timestamp.
2. Identify token type, issuer, audience, subject/client, and affected sessions/grants.
3. Preserve logs from issuers, gateways, resource servers, introspection/status services, and observability tools.
4. Identify the leak source: browser, logs, endpoint, device, backups, or intermediate services.
5. Determine remaining lifetimes, refresh capabilities, and reachable resources.

Never paste raw tokens into chats or tickets as proof of an incident. Use token identifiers, request IDs, or redacted test artifacts.

### 11.2. Stop Further Abuse

- Revoke affected sessions/grants or refresh token families.
- Add `jti` to denylists if specific tokens must be blocked.
- If a signing key was compromised, block the key identity across all verifiers; do not merely revoke observed `jti` values.
- If a client PoP key/certificate leaked, revoke the binding/related tokens and issue a new binding.
- Flush caches and propagate revocation events across all regions/verifiers.
- Require re-login or re-authentication where needed.

### 11.3. Assess Actions Taken

Search for accepted requests within the exposure window:

- Data read, downloaded, or exported.
- Resources created, modified, or deleted.
- Permissions, roles, tenant memberships, or credentials altered.
- New tokens issued or exchanged.
- Transactions executed or approved.
- Downstream services that trusted the token or affected service decisions.

Clearly distinguish potential exposure from confirmed unauthorized actions. If sensitive data was accessed, follow the organization's data-incident process.

### 11.4. Recovery

- Fix the leak vector before issuing fresh credentials.
- Issue fresh tokens/sessions after re-verifying the principal and grant.
- Rotate compromised client keys/certificates.
- Verify all verifiers enforce the revocation state.
- Monitor for old tokens, refresh reuse, and anomalous activity.
- Purge token copies from logs/storage under retention and investigation policies without destroying preserved evidence.

## 12. Theft and Replay Test Matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| R01 | Valid access token used by the right client | Accept if claims and permissions pass |
| R02 | Access token copied and replayed as bearer from another client | May succeed without sender constraints; test confirms current risk posture |
| R03 | Expired token | Reject |
| R04 | Token revoked by `jti` | Reject once revocation state propagates |
| R05 | Valid signature yet wrong audience | Reject |
| R06 | Right audience yet missing scope | Reject authorization |
| R07 | Old refresh token reused after rotation | Detect reuse and handle token family per policy |
| R08 | Session logged out while old access token remains before `exp` | Rejected if contract mandates session checks |
| R09 | One-time token submitted twice concurrently | At most one request consumes successfully |
| R10 | Same access token used across multiple normal requests | Not flagged as replay solely for identical `jti` |
| R11 | Replayed old DPoP proof | Reject via `jti`/replay window |
| R12 | DPoP token stolen without private key | Cannot generate valid proof binding |
| R13 | Attacker obtains both token and PoP key | Evaluate client/key compromise; PoP alone no longer protects |
| R14 | Token appearing in logs | Redaction prevents raw credentials from being written |
| R15 | Token placed in query string | Check blocked or disallowed per policy |
| R16 | Isolated XSS simulation | Confirms storage/runtime/cookie exposure and mitigation effectiveness |
| R17 | Status service fails and active cache TTL expires | Fail policy enforced; stale cache not used |
| R18 | IP/User-Agent shifts while token and proof validate | Handled per risk policy, not auto-treated as lone proof |
| R19 | Forged token minted from leaked signing key | Blocked via key identity revocation; not solely `jti` |
| R20 | Stolen token executed sensitive action | Audit trail links request, principal, resource, and action |

Cases R02 and R13 are threat-model tests; "may succeed" is not a desired security outcome for every architecture. If a system must prevent cross-device replay, implement sender constraints or matching state/risk controls.

## 13. Common Misconceptions

| Misconception | Reality |
|---|---|
| Signed JWTs cannot be forged or abused | Intact tokens can be stolen and replayed without altering signatures |
| `exp` stops token replay | `exp` bounds validity duration only |
| Having `jti` makes a token single-use | `jti` is only an identifier; single-use needs server-side state and one-time semantics |
| Clearing `localStorage` on logout is enough | Attacker-held copies remain usable |
| HTTPS stops all token theft | HTTPS protects transit, not compromised endpoints, logs, or devices |
| `HttpOnly` eliminates XSS | `HttpOnly` blocks JS cookie reads, yet XSS can still act inside the session |
| DPoP stops all replay | Requires checking proof, `jti`, `iat`, `nonce`, and key binding; attackers holding the key can still abuse it |
| IP binding suffices against token theft | IPs change and are shared; use only as a secondary signal |
| Revoking refresh tokens immediately invalidates old access tokens | Offline access tokens remain acceptable until `exp` without central status/key blocks |
| Every request reusing an access token is replay | Access tokens are normally built for repeated legitimate requests |

## 14. Token Theft and Replay Prevention Checklist

**Reduce leakage**

- [ ] Never log `Authorization` headers, session cookies, or raw JWTs.
- [ ] Keep tokens out of URLs, analytics, and telemetry.
- [ ] Harden browser storage and mitigate XSS/third-party scripts.
- [ ] Secure token stores, backups, CI/CD, gateways, and intermediate services.
- [ ] Forward tokens only to resources within their intended audience.

**Limit token value**

- [ ] Set short access token lifetimes suited to risk.
- [ ] Restrict audiences and scopes to least privilege.
- [ ] Enable refresh token rotation/reuse detection or sender constraints where appropriate.
- [ ] Separate ID tokens, access tokens, and business tokens by profile.
- [ ] Protect sensitive actions with step-up/challenge and transaction binding.

**Prevent replay**

- [ ] Consider DPoP or mTLS for high-risk clients/tokens.
- [ ] If using DPoP, verify `cnf.jkt`, `htm`, `htu`, `ath`, `iat`, `jti`, and `nonce` per profile.
- [ ] If using mTLS, verify certificates and `cnf.x5t#S256`.
- [ ] Track server-side state for one-time tokens.
- [ ] Keep idempotency keys strictly for business retries, never replacing auth.
- [ ] Never rely on `jti` alone as an anti-replay mechanism.

**Detect and respond**

- [ ] Collect telemetry spotting anomalous token use without logging raw tokens.
- [ ] Support denylists/session/grant revocation or introspection per risk level.
- [ ] Keep active-cache TTLs within the revocation budget.
- [ ] Maintain playbooks for compromised access/refresh tokens or PoP keys.
- [ ] Ensure audits can trace requests and actions taken within exposure windows.

**Key takeaway:** Token theft and replay exploit the semantics of active credentials. A JWT signature does not stop others from reusing a copied bearer token. Protect every path tokens traverse, bound audiences/scopes/lifetimes, adopt sender constraints where appropriate, manage revocation state, and design replay defenses tailored to each request class. When tokens leak, revoke server-side and investigate actions taken; client-side deletion is never enough.

## References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token semantics and protecting tokens in use.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Access tokens, refresh tokens, and grants.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Refresh token rotation, reuse detection, and sender-constrained tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Centralized token state verification.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Token revocation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP and request proofs.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS and certificate-bound tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, `exp`, and `jti`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification practices.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): Protecting session credentials, session lifecycle, and logout handling.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): Protecting sensitive data in logs.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): Browser storage risks.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): Preventing XSS.
