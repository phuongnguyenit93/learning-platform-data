# TTL, Refresh, Logout, and Revocation Policies

OAuth 2.0 and OpenID Connect (OIDC) integration design must define the lifecycle of each credential from the start: how long an access token lives, which clients receive refresh tokens, when refreshes occur, where logout terminates sessions, and how long it takes the system to stop accepting a revoked token. If these policies are decided independently by each application, a user may log out while APIs still accept tokens, refresh tokens may live too long, or an account-disable event may fail to propagate to related services.

TTL, refresh, logout, and revocation are related mechanisms serving different purposes. TTL bounds how long a credential is accepted; refresh issues a new access token under an existing grant; logout ends one or more user sessions; revocation requests that the authorization server (AS) invalidate a token/grant per protocol capabilities. No single mechanism automatically replaces all the others.

Within module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, this lesson helps design unified lifecycle policies across browsers, mobile apps, BFFs, backend services, authorization servers, and resource servers. The content applies generally to OAuth 2.0/OIDC, independent of Java, Spring, or Spring Security.

## 1. Distinguishing lifetime types and credentials

A system typically holds multiple coexisting credentials. Never apply a single TTL value across all of them, because each credential has different scope, replayability, and revocation mechanisms.

| Component | Purpose | Who holds/sends it? | Lifetimes to manage |
|---|---|---|---|
| Authorization code | Exchanged for tokens after authorization | Client receives via redirect, sends to token endpoint | Short, single-use |
| Access token | Access resource servers | Client sends to API | Based on API risk level and revocation capability |
| Refresh token | Request new access tokens | Client sends to token endpoint | Idle lifetime, absolute lifetime, rotation/reuse policy |
| ID token | OIDC authentication proof for the client | OIDC client/BFF | `exp` and verification time; not used as an API credential |
| RP session | Login session at the relying party application | Browser/mobile holds session handle; server holds state | Idle timeout and absolute timeout |
| OP session | Login session at the OpenID Provider | Managed by OP | Per SSO, re-authentication, and logout policies |
| DPoP proof | Proof of key possession for an HTTP request | Client generates fresh proof per request | Very short time window and replay protection |
| Client credential | Authenticate workload/client | Confidential client or workload | Separate rotation, expiry, and revocation |

An access token's `exp` is not the application session's lifetime. An expired session cookie does not necessarily revoke a refresh token. A revoked refresh token also does not always invalidate already-issued JWT access tokens immediately. The design must explicitly document each relationship.

## 2. Building risk-based TTL policies

TTL (time to live) should be based on resource value, sensitivity, compromise detection capability, user experience, and revocation capability. There is no universal number suitable for every system.

Factors to consider:

- **Sensitivity:** APIs reading public content differ from payment, admin, or health data APIs.
- **Client type:** browser public clients, mobile apps, BFFs, and workload servers have different credential-protection capabilities.
- **Token audience:** a token scoped to a single API has a smaller blast radius than one accepted by multiple APIs.
- **Sender constraint:** DPoP or mTLS can reduce risk if a token is copied in isolation.
- **Revocation capability:** opaque tokens with introspection can reflect new state faster than self-contained JWTs, depending on caching and availability.
- **Incident detection latency:** if the system must revoke access quickly, long access token lifetimes widen the risk window when online state checks are absent.
- **Interaction frequency:** background jobs or constrained devices may need different refresh policies than interactive web apps.
- **Clock skew and caching:** short TTLs paired with inconsistent clocks/caches can cause unpredictable failures.

### Sample policy matrix

The ranges below are starting examples for threat modeling, not mandatory OAuth/OIDC values. Organizations must tune them according to risk and AS/API capabilities.

| Credential type | Sample starting policy | Decisions required |
|---|---|---|
| Authorization code | A few minutes or less | One-time use, client/redirect binding, PKCE |
| Access token for general APIs | Roughly 5–15 minutes | Audience, scope, introspection/denylist, and clock skew |
| Access token for sensitive APIs | A few minutes or less | Operation risk, sender constraint, re-authentication |
| Refresh token | Hours to days/weeks depending on client and policy | Rotation, reuse detection, idle/absolute expiry |
| Browser/BFF session | Dedicated idle timeout and absolute timeout | Cookie lifetime, server-side session expiry, step-up |
| Mobile app session | Per device and account policy | Secure storage, refresh binding, device revocation |
| DPoP proof | Very short window | `iat`, `jti`, nonce, and replay cache |

Do not copy these examples straight into production. For instance, a 5-minute access token is not automatically safe if the API skips audience checks; a 1-day refresh token can still be dangerous if stored where it is easily extracted without reuse detection.

## 3. Access token lifetime and acceptance scope

An access token is a credential accepted by a resource server. Its lifetime should align with its audience and granted permissions. A token for an orders API must not automatically work against a payments or admin API.

A JWT access token typically contains claims such as:

```json
{
  "iss": "https://id.example.org",
  "sub": "user-123",
  "aud": "https://api.example.org/orders",
  "scope": "orders.read",
  "iat": 1796374800,
  "exp": 1796375400,
  "jti": "access-token-id-83a1"
}
```

The example above illustrates structure only. Resource servers must verify signature, issuer, audience, expiration, token type, and scope policy before trusting claims. If the access token is opaque, the API can use introspection or an AS-published state mechanism.

### Why are access tokens usually shorter-lived than refresh tokens?

Access tokens are sent to resource servers and may appear across many requests. If leaked, an attacker can use the token while it remains valid. Refresh tokens should only be sent to the token endpoint and can mint multiple new access tokens, so they are typically protected more tightly and managed via families/rotation.

Short access tokens limit how long a leaked token can be used when APIs lack online state checks. In exchange, clients refresh more often, the AS/token endpoint handles higher load, and the system must manage refresh concurrency.

### Do not confuse `exp` with logout time

`exp` is the time limit for which a token is accepted under its profile. It does not know whether the user clicked logout in another application or an admin just disabled the account. If an API checks only signature and `exp`, a JWT can remain accepted until expiration. Fast revocation requires an additional state mechanism or lifetimes short enough to match the risk.

## 4. Refresh tokens: authority to request new access tokens

A refresh token is issued in the token response when permitted by the AS and client registration. The client sends the refresh token to the token endpoint to obtain a new access token without repeating the full authorization flow every time an access token expires.

A refresh token is not an access token and must never be sent to resource servers. It generally carries higher value because it can mint new credentials. Therefore:

- Issue refresh tokens only to clients and use cases that genuinely need them.
- Never request scopes/resources broader than needed.
- Store refresh tokens securely; for BFFs, store server-side.
- For public clients, enforce refresh token rotation or sender constraints per RFC 9700 and AS capabilities.
- Enforce both idle lifetime and absolute lifetime.
- Detect reuse of superseded tokens when rotation is enabled.
- Revoke the token family when compromise is detected per policy.
- Never write refresh tokens to logs, analytics, URLs, or crash reports.

## 5. Refresh token rotation

With rotation, on each successful refresh, the AS issues a successor refresh token and invalidates the predecessor token. The client must replace the old token with the new one consistently.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh request with RT-1
    AS->>AS: Verify RT-1 is active and matches client
    AS->>AS: Consume RT-1, create RT-2
    AS-->>C: New access token + RT-2
    C->>C: Persist RT-2 atomically
    Note over C,AS: RT-1 is no longer usable after rotation
    C->>AS: Next refresh with RT-2
    AS-->>C: New access token + RT-3
```

Rotation turns reuse of a predecessor into a detectable signal. If an attacker copies RT-1 and the legitimate client has already exchanged it for RT-2, a subsequent reuse of RT-1 indicates potential token theft.

### Reuse detection and token families

The AS can link successor refresh tokens within the same family/grant. When a previously consumed token is reused, the AS can revoke the current token or the entire family to stop both the attacker and stolen chain from refreshing further. Exact behavior must follow AS policy; clients must handle forced re-authentication.

Reuse detection can trigger false positives if a client refreshes concurrently from multiple tabs/processes or retries a request after a timeout without knowing the first attempt succeeded. Clients must therefore coordinate refreshes, and the AS must define clear semantics for retries, any grace window, and family revocation.

Do not invent wide grace windows where every old token stays usable. If the AS supports a grace window, document its duration, conditions, security impact, and test cases.

## 6. Refresh concurrency and atomic token updates

A common failure occurs when multiple requests simultaneously notice an expired access token and concurrently use the same refresh token. With rotation, the first request consumes the token; the second sends the old token again and triggers reuse detection.

Clients should implement **single-flight refresh** or a token broker:

1. Before calling an API, check whether the access token has enough remaining validity.
2. If refresh is needed, create a single shared refresh operation for waiting requests.
3. Other requests wait on the same result instead of sending their own refresh token calls.
4. Upon a successful response, persist the access token and successor refresh token in a single atomic operation.
5. Only after persistence succeeds, allow waiting requests to proceed with the new token.
6. If refresh fails, classify the error; do not retry infinitely or continue using the predecessor.

In multi-process/multi-device apps, local single-flight may not suffice. A BFF may use distributed locks/coordination per session or token family. Mobile apps must coordinate between background tasks and foreground requests. Never share one refresh token across independent clients unless the AS explicitly supports those semantics.

### Timeout after sending a refresh request

If a client times out after sending a refresh request, the AS may have consumed the old token and issued a new one while the response was lost. Retrying the old token may be treated as reuse. Clients must behave per AS contract: initiating a new authorization flow or using a provider-supported idempotency/retry mechanism. Never assume the refresh endpoint is idempotent.

## 7. Idle lifetime and absolute lifetime

Refresh tokens and sessions should enforce two separate time limits:

- **Idle lifetime:** maximum time without valid activity/refresh before the credential expires.
- **Absolute lifetime:** total maximum time since the grant/session was created, regardless of frequent user activity.

With only an idle timeout, a session can persist indefinitely if a client refreshes regularly. An absolute lifetime forces re-authentication after a maximum span, limiting how long permissions persist without fresh user interaction.

Illustrative policy example:

```text
Refresh token idle lifetime: 7 days from last valid use
Refresh token absolute lifetime: 30 days from grant issuance
Access token lifetime: 10 minutes
RP session idle timeout: 30 minutes
RP session absolute timeout: 12 hours
```

These are examples only. Sensitive systems may require shorter windows and step-up authentication; non-interactive workloads may use different credential rotation rather than long-lived user sessions.

Idle timeouts must not be reset by meaningless requests or health checks. Define explicitly what counts as valid interaction or valid refresh. Absolute lifetime must never be extended simply because a refresh succeeded.

## 8. Refresh policies by client type

Different clients have different token storage locations and risk profiles.

| Client | Refresh policy considerations |
|---|---|
| Direct SPA | Limit refresh tokens in browsers; if issued, require rotation or sender constraints, reuse detection, and tight lifetimes |
| BFF/confidential web client | Store refresh tokens server-side, single-flight, rotation, and revocation tied to RP session |
| Mobile/native public client | OS secure storage, rotation/sender constraints if supported, device/session revocation |
| Backend workload | Prefer appropriate workload credentials/identities and client authentication; never use user refresh tokens as service credentials |
| CLI/device flow | Protect token cache per user/OS account, enforce expiry, and provide clear logout/revocation |

Do not issue refresh tokens to every client merely to improve UX. If a client cannot protect refresh tokens or safely execute rotation, consider backend sessions or requiring re-authorization.

## 9. Logout has multiple scopes

"Logout" can mean different things depending on the component:

1. **Local logout:** clearing login state in a single application.
2. **Relying Party (RP) logout:** ending the session at the application using OIDC.
3. **OpenID Provider (OP) logout:** ending the login session at the IdP/OP.
4. **Token revocation:** requesting the AS invalidate tokens/grants.
5. **Global/device logout:** ending all sessions or devices linked to an account.
6. **Account deprovisioning:** disabling an identity/account via an administrative event; this is not merely logout.

A "Sign out" button must clearly state where it ends the session. Deleting one RP's cookie does not automatically end the SSO session at the OP or other RPs. Conversely, OP logout may not clear every local session if RPs do not receive and process logout notifications.

## 10. RP logout and OP logout

### RP logout

RP logout ends the application session at the relying party. With a BFF, the application typically:

- Marks the server-side session invalid.
- Removes session/token references from the store or revokes the session record.
- Clears browser cookies with the matching name and `Path`/`Domain` attributes.
- Revokes refresh tokens or grants if policy requires.
- Clears sensitive data from client state/caches per design.
- Writes an audit event.

RP logout can complete even when the OP is unreachable. However, the OP session may remain active; the next login may silently SSO without prompting for credentials if policy permits.

### OP logout

OP logout terminates the session at the Identity Provider. OIDC RP-Initiated Logout (OpenID Connect RP-Initiated Logout 1.0) lets the RP redirect the user to the end-session endpoint per configured metadata/registration. The RP can send `id_token_hint`, `post_logout_redirect_uri`, and `state` per profile.

OP logout may affect other clients/applications sharing the SSO session, depending on implementation. The RP must validate the post-logout redirect URI and callback `state`; never redirect to a browser-supplied URL.

Do not assume OP logout automatically revokes all access tokens or refresh tokens. Coordinate logout with token revocation/grant management if security requirements demand it.

## 11. Front-channel and back-channel logout

OIDC defines logout notification mechanisms between OP and RP with different behaviors:

| Mechanism | How it works | Advantages | Limitations |
|---|---|---|---|
| Front-channel logout | OP navigates/embeds notifications via browser to RP logout endpoints | Can use the browser to notify multiple RPs | Depends on browser, cookies, and third-party context blocking policies |
| Back-channel logout | OP sends a Logout Token directly to the RP over a back-channel | Does not depend on open browser tabs for each RP | Requires server-to-server endpoint, token verification, and idempotent handling |
| RP-initiated logout | RP initiates navigation to the OP end-session endpoint | Lets users trigger logout from the app | Does not by itself guarantee all RPs receive logout status |

### Back-channel Logout Token

A Logout Token is a JWT issued by the OP to the RP under OIDC Back-Channel Logout. The RP must verify signature, issuer, audience, and required claims such as `iat`, `jti`, and `events`; the token may carry `sid` or `sub` to identify the logged-out session/user. The RP must prevent replay and handle duplicate events safely.

Never use a Logout Token as an access token or normal login ID token. It is a logout event notification with its own profile. Upon receiving a valid token, the RP locates the matching session and revokes the local session; never delete an entire account merely due to a session logout event.

## 12. Token revocation per RFC 7009

OAuth 2.0 Token Revocation (RFC 7009) defines an endpoint for clients to ask the AS to revoke a token. The client sends the token along with appropriate client authentication. The AS processes the token according to its capabilities and policy.

Example request:

```http
POST /oauth2/revoke HTTP/1.1
Host: id.example.org
Authorization: Basic CLIENT_AUTHENTICATION
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN_VALUE&
token_type_hint=refresh_token
```

Illustrative example. Endpoint, client authentication, and token type hint must match discovery/provider documentation. Public clients do not send client secrets; confidential clients use their registered method.

### A revocation response is not sole proof every API has stopped

RFC 7009 designs responses to avoid leaking whether a token was valid; clients should not over-infer from the response. More importantly, the AS accepting a revocation request does not guarantee every resource server stops accepting access tokens immediately.

- Opaque tokens can be introspected by APIs and return `active=false`, subject to caching.
- Self-contained JWTs may continue being accepted by APIs until `exp` unless online state checks exist.
- Revoking a refresh token blocks minting new tokens from that grant per AS semantics, yet already-issued access tokens must be handled separately.
- Some AS implementations revoke related tokens or the grant family; verify actual semantics.

The integration matrix must document which token types the revocation endpoint supports, revocation scope, propagation delay, and how resource servers learn the updated state.

## 13. Introspection and token status checking

OAuth 2.0 Token Introspection (RFC 7662) enables resource servers to query the AS about token status. The response may include `active`, `scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `sub`, `aud`, `iss`, and other claims depending on profile.

Introspection helps APIs detect revoked or inactive tokens, at the cost of a runtime dependency on the AS. Decisions needed:

- How long to cache responses.
- What the API does if the introspection endpoint times out or is unavailable.
- Whether token audience/resource is checked.
- How the introspection client is authenticated and authorized.
- Whether expired, revoked, and nonexistent tokens are distinguished (without leaking details to callers).
- How to protect the endpoint against token-probing abuse.

Longer caches increase revocation delay; no caching increases latency and AS load. For sensitive APIs, short caches or live state checks may be preferable. For lower-risk APIs, short JWT lifetimes can offer a balanced trade-off. Decisions must state the target revocation window explicitly.

## 14. JWT revocation and limits of self-contained tokens

Signed JWT access tokens let APIs verify locally without calling the AS on every request. This helps latency and availability, but self-contained tokens cannot natively know if their grant was revoked after issuance.

Ways to narrow the remaining validity window:

- Use short access token lifetimes.
- Use a denylist keyed by `jti` or token fingerprint for emergency revocations.
- Check session/account version or authorization epoch when needed.
- Use introspection for tokens/APIs requiring fresh state.
- Publish deprovisioning/logout events to resource servers to update state caches.
- Bind tokens to senders via DPoP/mTLS to reduce the impact of standalone token theft.

Each approach carries trade-offs. Denylists require storage and consistency; account versions require claims/lookups and caching; introspection adds AS dependency; short lifetimes increase refresh traffic. None is free.

Never revoke an issuer-wide signing key to handle a routine user logout. Key rotation/revocation is for key compromise or cryptographic changes and has far broader impact.

## 15. Logout and revocation by client type

### Direct browser SPA

- Clear access tokens from memory and reset application state.
- If a refresh token is held, call the revocation endpoint per policy and clear local tokens.
- Redirect to OP logout if SSO must end.
- Clear sensitive data caches and service worker state per design.
- Do not assume deleting tokens from the browser revokes copies exfiltrated earlier.

Direct SPAs can struggle to ensure refresh tokens are cleared across every tab/device. Clear AS rotation/reuse detection and session management are needed; when centralized control is required, consider a BFF.

### BFF/confidential web client

- Revoke the server-side RP session before or concurrently with deleting cookies.
- Remove token references and revoke refresh tokens/grants per policy.
- Coordinate logout with the OP when required.
- Handle back-channel logout to end sessions when OP logout happens elsewhere.
- Ensure all BFF instances share session state or have consistent invalidation mechanisms.

### Mobile/native app

- Delete tokens from secure storage and local session state.
- Revoke refresh tokens if network is available and the AS supports it.
- Provide remote device management/revocation from another channel if a device is lost.
- Do not depend on a lost app logging itself out.
- Handle OP logout/browser sessions per OS and provider APIs.

### Backend workload

- Manage client credential/key lifecycles rather than relying on user logout alone.
- When a workload is decommissioned, revoke client credentials, rotate keys, and stop issuing tokens.
- Revoke tokens by grant/client if supported by the AS.
- Update resource server policies and audit remaining requests.

## 16. Logout is not deprovisioning

Logout ends a session or SSO session. Deprovisioning revokes identity/account usage rights controlled by an organization or provider. The two events have different scopes.

| Event | Typical action |
|---|---|
| User logs out of one application | Revoke local RP session; optionally log out of OP/revoke grant |
| User logs out of OP | OP terminates SSO session and sends logout notifications if supported |
| Admin disables account | Block new logins, revoke sessions/grants, and update authorization state |
| User consent revoked | Revoke related permissions/grants and stop calling APIs under that consent |
| Device lost | Revoke associated session/device grant and refresh tokens |
| Client secret/key compromised | Rotate/revoke client credentials and handle issued tokens per risk |
| Provider account deleted | Disable external identity mapping, handle sessions/tokens and local data per policy |

Never delete business data or transfer ownership merely upon receiving a logout event. Conversely, never log out only one browser when an admin has deprovisioned an account and all sessions must be blocked.

## 17. Distributing revocation events across multi-service systems

Systems with multiple RPs, BFFs, and resource servers must propagate revocation state to relevant components. Techniques include back-channel logout, internal event buses, introspection, denylists, or session/account version checks.

Internal events should carry clear identifiers and scope:

```json
{
  "event_type": "identity.session.revoked",
  "issuer": "https://id.example.org",
  "subject": "user-123",
  "session_id": "sid-opaque-456",
  "grant_id": "grant-789",
  "reason": "admin_deprovisioning",
  "occurred_at": "2026-12-04T10:15:00Z",
  "event_id": "evt-unique-3a91"
}
```

The example above is an illustrative internal event, not a standard OIDC schema. Protect the event channel with service authentication, signatures, or appropriate integrity mechanisms; identify the source issuer, tenant, and intended consumers.

### Idempotency and ordering

- Consumers must process duplicate `event_id` deliveries without repeated side effects.
- Older events must not reopen sessions revoked by newer events.
- Use version/sequence numbers or authoritative timestamps per source contract.
- Include dead-letter/retry policies and reconciliation to detect missed events.
- Never place raw tokens on an event bus.
- Record receipt and processing timestamps to measure propagation delay.

### Propagation targets

Set measurable goals such as "BFF sessions are revoked within seconds" or "sensitive APIs check live status on every request". Goals must be verifiable through telemetry. If the architecture relies solely on self-contained 30-minute JWTs without any extra mechanism, it cannot claim instant system-wide logout.

## 18. Clock skew, caching, and distributed consistency

TTLs are meaningful only when components interpret time consistently. The AS, BFF, and APIs may run across regions or nodes with drifting clocks. Introspection/denylist caches can also slow state propagation.

Practices:

- Synchronize server clocks from a trusted time source.
- Use a small, consistent clock skew allowance for `exp`, `nbf`, and `iat`.
- Never extend token lifetimes to mask clock drift bugs.
- Document cache TTLs for introspection, JWKS, denylists, and session stores.
- Ensure revocation invalidation events have retries and observability.
- Use monotonic clocks for in-process timeouts.
- When caches are unavailable, choose fail-closed or fallback modes according to sensitivity; never silently bypass authorization.

A public read API may accept short status caching. A funds-transfer or admin API may require near-real-time status. Document the rationale and risk acceptance.

## 19. TTL and refresh policies by resource

Not every scope in a system needs the same lifetime. If the AS supports per-resource/client/scope policies, shorter tokens can be issued for sensitive actions or high-risk resources.

| Scenario | Suggested policy |
|---|---|
| Basic read API | Short-to-moderate access token, read-only scope, dedicated audience |
| Sensitive data mutation API | Shorter access token, narrow scope, optional step-up/re-authentication |
| Admin API | Short token, least privilege, strong auditing, and rapid status checks |
| Batch workload | Dedicated client credential/workload identity, narrow token audience, key rotation |
| Mobile app | Refresh rotation/sender constraint, secure storage, device revocation |
| BFF | Server-side tokens, single-flight refresh, RP session idle/absolute timeouts |

Never use a refresh token to prolong reduced permissions or revoked consent. The AS must evaluate current grant policy during refresh; if permissions are no longer valid, reject or issue tokens with adjusted permissions per published semantics.

## 20. Policy examples and state machine

A simple state model for a refresh token family:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: issue RT-1
    ACTIVE --> ROTATED: use RT-1 successfully, issue RT-2
    ROTATED --> ACTIVE: RT-2 is current successor
    ROTATED --> COMPROMISED: reuse of RT-1 detected
    ACTIVE --> EXPIRED: idle/absolute lifetime elapsed
    ACTIVE --> REVOKED: logout/admin/consent revoke
    COMPROMISED --> REVOKED: revoke family
    EXPIRED --> [*]
    REVOKED --> [*]
```

This is a conceptual model. An AS may manage token families differently, yet must define explicit semantics for successors, predecessors, reuse, expiry, and revocation.

### YAML policy example

```yaml
clients:
  browser-bff:
    access_token_ttl: 600s
    refresh_token:
      enabled: true
      rotation: required
      reuse_detection: required
      idle_lifetime: 7d
      absolute_lifetime: 30d
    rp_session:
      idle_timeout: 30m
      absolute_timeout: 12h

  mobile-public:
    access_token_ttl: 600s
    refresh_token:
      enabled: true
      rotation: required
      sender_constraint: preferred
      idle_lifetime: 7d
      absolute_lifetime: 30d

resources:
  payments-api:
    access_token_ttl: 300s
    introspection_cache: 15s
    require_audience: https://api.example.org/payments
```

This is an illustrative configuration, not a universal schema or TTL recommendation. Field names, units, per-client/resource policy capabilities, and refresh semantics depend on the AS. Values must be approved after threat modeling and load/revocation testing.

## 21. Handling refresh and logout errors

Clients must distinguish transient failures from errors indicating credentials are no longer valid.

| Scenario | Client behavior | Server/AS behavior |
|---|---|---|
| Access token expired | Attempt refresh if grant remains valid | Issue new token per policy |
| Refresh token `invalid_grant` | Stop using old token, prompt re-authorization when needed | Reject expired/revoked/reused token |
| Timeout during refresh | Do not retry same token infinitely; handle per provider semantics | May have already consumed predecessor; response may have been lost |
| Reuse detected | Clear local credentials and require re-login | Revoke family per policy and audit |
| Revocation endpoint unavailable | Mark logout pending, stop using refresh token if local logout confirmed | Retry with backoff; server-side session must still be invalidated |
| OP logout timeout | Complete local logout, communicate scope limits if needed | OP session may still persist |
| Duplicate back-channel logout | Handle idempotently | Resend event per delivery semantics |
| Unknown session ID | Do not reopen session | Return appropriate result and record minimal audit |

When a user actively logs out, the application should end the local session even if the AS revocation endpoint is temporarily unavailable. Pending revocation tasks can be persisted server-side with credential protection for retry; never keep a session active simply waiting for revocation to succeed.

## 22. Credential lifecycle observability and auditing

Telemetry should answer: how long tokens live in practice, how many refreshes fail, where reuse detection triggers, how long logout takes to reach APIs, and how long revoked tokens remain accepted.

Metrics to track:

- Access tokens issued by client/resource and lifetime.
- Refresh success, `invalid_grant`, timeout, and retry rates.
- Refresh token rotation and reuse detection counts.
- Revoked tokens/sessions by reason.
- Elapsed time from revoke event until BFF/APIs stop accepting.
- Introspection cache hit/miss rates and AS errors.
- Back-channel logout deliveries, validation failures, and duplicate events.
- Session idle/absolute expirations and step-up counts.
- Rejected tokens due to issuer/audience/scope/expiry mismatch.

Never write access tokens, refresh tokens, ID tokens, session cookies, DPoP proofs, or client secrets into logs. Use `jti`, opaque session IDs, or policy-protected fingerprints. Restrict log access and retention.

## 23. Testing TTL, refresh, logout, and revocation

Testing must cover happy paths, negative paths, concurrency, outages, and propagation.

| Scenario | Expected result |
|---|---|
| Active access token with right audience/scope | API accepts if object policy allows |
| Access token past `exp` | API rejects |
| Future `nbf` beyond clock skew | API rejects |
| Active refresh token | AS issues new access token and successor if rotation is enabled |
| Predecessor refresh token reused | AS detects reuse and processes family per policy |
| Two concurrent refresh requests | Client coordinates; avoids unintended reuse |
| Refresh response timeout after AS rotated | Client does not blindly retry; handles per defined semantics |
| Refresh token past idle/absolute lifetime | AS rejects |
| RP logout | Local session invalidated and cookie cleared |
| OP logout | RP receives and processes notification per profile if registered |
| Back-channel logout token with wrong issuer/audience/signature | RP rejects |
| Duplicate back-channel logout `jti` | Produces no duplicate side effects |
| Revoked opaque token | Introspection returns inactive or equivalent state |
| Revoked JWT checked only via local signature | API may accept until `exp`; behavior must match design |
| Delayed/lost revoke event | Retries/reconciliation detect and update state |
| AS/introspection unavailable | API enforces defined fail policy; never silently skips verification |
| User deprovisioned | Related sessions/grants handled per policy, not just one browser |

Measure propagation delay using event timestamps and the moment APIs actually start rejecting. Never declare "instant logout" simply because the browser returned to a login screen.

## 24. Design checklist

- Is there a separate inventory for authorization codes, access tokens, refresh tokens, ID tokens, RP sessions, and OP sessions?
- Are TTLs chosen based on client, audience, scope, and resource sensitivity?
- Are access token lifetimes short enough and audiences narrow?
- Are refresh tokens issued only to clients that need them?
- Do public clients enforce rotation or sender constraints per policy?
- Do refresh tokens enforce separate idle lifetimes and absolute lifetimes?
- Does the client implement single-flight refresh and atomic successor storage?
- Does the AS enforce reuse detection and clear token family revocation semantics?
- Are refresh timeouts handled without blindly retrying the predecessor?
- Does RP logout invalidate server-side sessions before/simultaneously with deleting cookies?
- Are OP logout, front-channel, and back-channel logout clearly distinguished?
- Are Logout Tokens verified for issuer, audience, signature, event, and replay protection?
- Does the revocation endpoint support the right token types/clients?
- Do resource servers account for actual revocation delay and self-contained JWT limitations?
- Are introspection cache TTLs and outage policies documented explicitly?
- Are dedicated procedures defined for deprovisioning, consent revocation, device loss, and client credential compromise?
- Do revocation events enforce idempotency, ordering, retries, and reconciliation?
- Are clock skew, cache invalidation, and propagation delay measured?
- Do logs/audits avoid storing raw tokens and secrets?
- Have refresh concurrency, reuse, multi-device logout, AS outages, and revocation propagation been tested?

## 25. Standard references

- **OAuth 2.0 – RFC 6749:** access tokens, refresh tokens, and token endpoint.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** protecting refresh tokens, public clients, and token lifecycles.
- **OAuth 2.0 Token Revocation – RFC 7009:** endpoint for requesting token revocation.
- **OAuth 2.0 Token Introspection – RFC 7662:** checking token status at resource servers.
- **OpenID Connect Core 1.0:** authentication sessions and ID tokens.
- **OpenID Connect RP-Initiated Logout 1.0:** RP-initiated logout at the OP.
- **OpenID Connect Front-Channel Logout 1.0:** browser-mediated logout notifications.
- **OpenID Connect Back-Channel Logout 1.0:** direct OP-to-RP logout notifications.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** sender-constrained tokens and key-bound proofs.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** binding tokens to client certificates.

TTL, refresh, logout, and revocation policies must be designed as a cohesive lifecycle while keeping each credential's scope distinct. Short access tokens and narrow audiences limit exposure upon compromise; refresh rotation with reuse detection protects token minting; RP/OP logout terminates sessions within each respective boundary; revocation and introspection keep systems aware of state changes. When using self-contained JWTs, state revocation limits openly and measure actual propagation rather than promising that logout invalidates every token instantly.
