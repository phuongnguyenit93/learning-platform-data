# Session Revocation Differs from Immediately Invalidating All Issued JWTs

An administrator may terminate a user's session in Keycloak, yet an already issued access token continues to be accepted by an API. This is not necessarily a bug: a session is state inside the identity system, whereas a signed JWT is proof that an API can verify locally without querying that system again.

**Session revocation blocks or alters capabilities tied to session state; invalidating tokens at every recipient requires those recipients to learn about and enforce the revocation decision.** The two are related, not automatically identical.

This lesson helps define logout/revocation scope, design acceptable latency budgets, and verify behavior across Keycloak, applications, gateways, and APIs.

## 1. Why Can a JWT Still Work After a Session Is Deleted?

Suppose access token A is issued at 10:00 with `exp` at 10:05. The API verifies using the realm's public key, issuer, audience, and expiration.

At 10:02, the user's Keycloak session is terminated. If the API only holds the token and public key, it does not automatically know that event occurred.

```text
Data the API already has:
  signed token A
  trusted public key
  issuer/audience/time settings

Data the API may not have:
  session was revoked at 10:02
```

The signature remains valid and `exp` remains 10:05. Revoking the session does not edit the signed payload inside A.

```mermaid
sequenceDiagram
    participant U as Token Holder
    participant K as Keycloak
    participant A as API Verifying JWT Locally
    K-->>U: Token A, exp = 10:05
    K->>K: Session terminated at 10:02
    U->>A: Call API with A at 10:03
    A->>A: Verify signature, issuer, audience, exp
    A-->>U: May still allow unless extra revocation checks exist
```

This is the trade-off of local verification: fast and low network dependency, yet requiring dedicated design if revocations must take effect before `exp`.

## 2. Which States Must Be Distinguished?

| Object | Managed where? | Impact when changed |
|---|---|---|
| SSO session | Keycloak | Ability to continue SSO and session-bound activities |
| Client session/grant | Keycloak per deployment model | Ability for that client to continue grant/refresh |
| Application session | Application or dedicated session store | Whether application cookies/sessions remain usable |
| Issued access token | Token holder and recipient | Whether the API keeps accepting that proof |
| Refresh token | Client and grant/server state | Whether new tokens can be requested |
| Offline access | Corresponding offline mechanism | Ability to maintain permissions under separate lifecycle |
| Upstream IdP session | Linked identity provider | Whether re-login can occur via external source |

Ending one layer does not prove all other layers ended. An app clearing local cookies may leave SSO open; an SSO logout may not stop APIs from accepting old JWTs immediately.

## 3. "Revocation" Must Specify What Is Being Revoked

The following requirements are distinct:

```text
prevent user from refreshing further
prevent one browser session from continuing to use an app
prevent one specific access token from calling APIs
prevent all tokens of one session from calling APIs
prevent all tokens of one user from calling APIs
prevent a client from requesting new tokens
prevent an identity from accessing a specific resource
```

Each requirement needs an appropriate identifier key and enforcement point. Revoking an entire user can be overly broad when only one device session needs closing; revoking one `jti` can be too narrow when credentials were leaked.

Before choosing an action, define:

- Target and scope.
- Effective time of the decision.
- Which APIs/clients must enforce it.
- Maximum acceptable latency.
- How old tokens/sessions are handled.
- What constitutes completion evidence.

Never substitute the phrase "log out immediately" for these conditions in technical requirements.

## 4. Keycloak Actions and Their Boundaries

### Terminating user sessions

Administrators can manage sessions via the Console or Admin REST API with granted permissions. For example, a user logout resource exists:

```http
POST /admin/realms/{realm}/users/{user-id}/logout
Authorization: Bearer <admin-access-token>
```

This is an example of a state-changing admin action, not a status-check request. Exact scope across session types, offline access, and notifications must be confirmed against your version and configuration.

Do not treat a success response as proof that every local-verifying JWT API has received and enforced a new decision.

### Revoking tokens via the protocol endpoint

When the deployment exposes and supports the revocation endpoint, clients can submit credentials to revoke using the appropriate method. Conceptual example for a refresh token:

```http
POST /realms/{realm}/protocol/openid-connect/revoke
Authorization: Basic <client-authentication-do-thu-vien-tao>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-da-form-encode>&token_type_hint=refresh_token
```

Exact paths and methods must be checked against live metadata/configuration. `token_type_hint` is only a hint of token type, not authorization to perform revocation.

Under revocation protocol semantics, a successful response must not be read as proof that every token copy at every resource server was deleted. Know how the server handles that token type and grant/session scope, then verify at recipients.

### Disabling users/clients or removing roles

These changes can affect subsequent logins, new issuances, or refreshes. They do not retroactively rewrite `iss`, roles, or `exp` inside old JWTs.

An API inspecting only signed tokens may not see a disabled user or newly removed role. Current status sources must be integrated if the API requires that decision immediately per objectives.

### Rotating client secrets

Secrets authenticate clients to Keycloak. They are not the realm private key that signed JWTs. Changing a secret does not invalidate signatures on old access tokens.

## 5. Local Verification vs. Introspection

### Local JWT verification

APIs verify signatures and claims without calling Keycloak on every request.

Strengths:

- Low latency.
- Lower load and network dependency.
- Continues verifying with cached trusted keys within design bounds.

Limitations:

- Does not automatically learn post-issuance state changes.
- Revocation prior to `exp` requires extra mechanisms.
- Claims inside the token may be stale snapshots.

### Introspection

APIs or authorized components can query the introspection endpoint about token status where supported.

```text
request arrives at API
    -> verify token/status per design
    -> query Keycloak or use valid cached result
    -> reject if inactive
    -> if active, still check audience/permissions/resource
```

Do not assume `active=true` means every action is permitted. It does not replace roles, tenants, or business policies.

Nor promise that introspection guarantees instant revocation for every token/grant. Verify token types, session types, revocation events, and actual caching. Service account flows or tokens without browser-like session state may behave differently.

### Introspection caching

Caching active results reduces load yet creates a window where stale decisions remain valid. Cache TTL must align with token lifetimes and revocation latency goals.

Never cache active results longer than policy limits while still describing the design as "immediate online checking."

## 6. Denylists, Session Status, and Cutoffs

Another option is maintaining revocation state at a gateway/API or trusted status store.

| Model | Typical key | Suitable when |
|---|---|---|
| Per-token revocation | Issuer and verified token identifier, like `jti` per contract | Need to block a specific token |
| Session status | Issuer and suitable session reference | Want to block tokens bound to a session |
| User cutoff/status | Issuer and subject, plus timestamp/rule | Want to block a user's access within defined scope |
| Client cutoff/status | Issuer and client per verified context | Want to control an impacted client |

These models are supplemental architectural designs, not capabilities every API automatically possesses simply by using Keycloak.

### Key requirements

- Revocation decisions come from an authoritative source.
- Tokens are still verified before trusting claims used for lookups/authorization.
- Keys include issuer to prevent cross-realm identity collisions.
- State is propagated and cached with explicit latency bounds.
- Entries are retained long enough so old tokens cannot revive once records are purged.
- Systems handle duplicate, delayed, or out-of-order events.

If using a cutoff compared against `iat`, define comparison semantics and behavior when multiple tokens are issued within the same time resolution. Never rely on an ambiguous timestamp as a complete revocation mechanism.

### Event distribution is not automatic enforcement

A "session revoked" event can propagate decisions. Consumers still must receive it, authenticate its source, update state, and enforce it across all protected paths.

Lost events or failing consumers can leave one replica holding stale state. Monitor lag, replay/reconciliation capability, and status across all recipients.

## 7. Not-Before Policy Differs from the `nbf` Claim

Keycloak and some integrations offer administrative not-before/revocation policies at corresponding scopes. Effectiveness depends on whether recipients receive and enforce current policy.

Separate:

```text
nbf inside JWT:
  token must not be used before a signed timestamp

system's current cutoff/not-before policy:
  reject tokens failing to meet the new revocation timestamp/policy
```

Already issued JWTs do not automatically receive an updated revocation cutoff. A standard JWT library checking only `nbf` and `exp` inside the token does not know about a new policy in Keycloak.

Similarly, reloading JWKS does not provide a list of revoked sessions or tokens. Key sources and status sources are two different data feeds.

If using push/notification policies from an integration, confirm exactly which consumers support and enforce them. Never assume every standalone JWT-library API behaves like a dedicated adapter.

## 8. Front-Channel and Back-Channel Logout

Logout can notify clients through multiple paths. Understand them as mechanisms to terminate application sessions, not ways to mutate existing JWTs.

### Front-channel

Part of the process uses the browser to navigate or interact with clients. Behavior can depend on cookies, frame policies, and the browser completing the sequence.

Never treat the browser landing on a logged-out page as proof all clients finished cleanup.

### Back-channel

Keycloak can send logout notifications to client endpoints per supported configuration and protocols. Clients must verify logout tokens under dedicated rules and locate the right local session to invalidate.

Verify signature, issuer, audience, timestamps, event/session details, and replay protection per profile. Never treat a logout token like a login ID token.

An endpoint returning success is insufficient if state was deleted on only one replica while other replicas or shared session stores still permit access.

### Remaining boundary

Back-channel logout can terminate application sessions. Yet an access token handed to an independent API may still be verified locally by that API unless it checks corresponding revocation state.

```text
notification to client
    -> client deletes its session

independent JWT API
    -> needs separate mechanism if tokens must be rejected before exp
```

Both outcomes must be verified separately.

## 9. Never Use Signing Key Rotation to Revoke One Session

Removing an old public key from the key source can stop some consumers from verifying tokens signed with that key after caches refresh. Yet this has broad, non-instantaneous side effects.

Problems include:

- Impacts many unrelated users/clients.
- Consumers still caching the old key keep accepting tokens.
- Consumers updating early may reject valid tokens outside the incident scope.
- Key lifecycle gets entangled with session lifecycle.

Key compromise may demand rotation and dedicated incident response. Blocking a single user session should not default to realm-wide key replacement.

Likewise, deleting and recreating a client with the same name is not a command that invalidates every JWT issued under that name.

## 10. Designing a Revocation Latency Budget

"Immediately" in distributed systems must translate into a measurable target—for example, from when revocation is recorded to when every in-scope endpoint rejects new requests.

Budget components can include:

```text
decision write and propagation time
source/status latency at recipient
remaining positive cache lifetime
sync cycle or event processing lag
in-flight request duration
time tolerances by design
```

Hypothetical example: status source reflects revocation within at most 2 seconds, and APIs cache active status up to 15 seconds. A design budget may have to account for around 17 seconds plus processing overhead, assuming those bounds are proven.

This is not a formula or default Keycloak guarantee. If a consumer caches differently, a path skips status checks, or an event drops, results will differ.

With pure JWT verification, remaining token lifetime plus leeway dominates the acceptance window. Short-lived tokens bound that window yet do not make it zero.

### In-flight requests

A request accepted just before the revocation mark may complete after it. Define whether requirements cover new requests, final transaction commits, or spawned background jobs.

Revoking credentials does not undo already executed actions or retrieve already copied data.

## 11. Selecting Architecture per API Type

Not every endpoint needs the same strategy, provided boundaries stay clear with no bypass paths.

| Strategy | Strengths | What must be managed |
|---|---|---|
| Local JWT, appropriate TTL | Fast, minimal online dependency | Stale permission window until token expires or other controls take effect |
| Per-request introspection | Can use current status per mechanism | Latency, availability, caller permissions, and caching |
| JWT plus revocation status | Decouples signature verification from revocation state | Distribution, consistency, caching, and record lifecycle |
| Centralized gateway enforcement | Centralizes certain controls | Backends must not be directly reachable bypassing the gateway |
| Extra checks for sensitive actions | Focuses cost on high-impact operations | Per-endpoint policy and current resource state |

If a gateway forwards identity via headers, backends must trust only the protected gateway source and block external callers from forging those headers to bypass verification.

For sensitive actions, beyond tokens you may need current user/authorization status or transaction conditions. That is a business decision, not just a session lookup.

## 12. When the Status Source Is Unavailable

Revocation status sources and public key sources experience different failure modes. Do not equate using a cached trusted key within policy with bypassing all revocation checks.

Design must specify:

- How stale cached status data may be used.
- Which endpoints must fail closed when freshness cannot be guaranteed.
- Whether known revoked states stay rejected even if the source temporarily fails.
- How recovery and reconciliation run when consumers reconnect.
- How to detect a lagging replica.

If requirements demand tight revocation bounds, failing open indefinitely when status cannot be queried breaks that requirement. Define failure modes or bounded caching aligned with chosen targets.

Never skip signature, issuer, or audience checks just to keep a service up. Infrastructure outages do not turn tokens from untrusted sources into valid proof.

## 13. Races Between Refresh, Logout, and Application Sessions

A refresh may be in flight when a user logs out:

```text
client starts refresh
user logs out, app deletes session
refresh response returns
old code writes new tokens and restores logged-in state
```

Maintain a session/logout version so stale responses cannot resurrect terminated sessions. Refresh coordination and token persistence must bind to the exact application session.

Servers and APIs also face timing boundaries. Tokens issued right near a revocation mark must be evaluated against real policy and session state, not just response arrival order at the client.

If using status keyed by revoked session, ensure new tokens from the same context cannot bypass checks because consumers evaluate isolated `jti` values contrary to plan.

## 14. Procedure for Handling a Revocation Request

1. Define scope: token, session, user, client, or resource permission.
2. Identify every recipient and access path that must be affected.
3. Apply the change at Keycloak or the appropriate authoritative source.
4. End or update application sessions per design.
5. Propagate revocation status to enforcement points.
6. Handle refresh/offline access and affected credentials separately.
7. Test representative endpoints with old proofs to measure results.
8. Verify all replicas and gateway paths in scope.
9. Record rejection timestamps and any variance from target.

Never stop after seeing the session disappear from the Console. Final proof must come from the points enforcing resource access.

For compromised credentials, evaluate minted tokens, exercised permissions, and persistent changes like new API keys or grants. Revoking a session does not undo new credentials created during the incident.

## 15. Monitoring and Evidence

Record:

```text
admin actor performing revocation
issuer and target scope
appropriate session/user/client references
timestamp decision was recorded
timestamp consumers received/cache state
verification request outcomes at APIs
completion time across scope
```

Never log raw access/refresh tokens, cookies, or client credentials. Use verified identifiers and internal references per policy when correlating.

Key metrics include status distribution lag, consumer lag, introspection errors, cache hit rates, failed notifications, and requests still accepted past target deadlines.

Success at the Admin API and success at a logout endpoint are operational action logs; they do not yet prove every resource server has stopped accepting access.

## 16. Practical Scenario

An enterprise runs Keycloak, a portal, and three APIs. The portal supports back-channel logout, while APIs verify JWTs locally with 10-minute access tokens.

When an employee offboards, an admin terminates the session. The portal clears cookies cleanly, yet a previously fetched access token still calls APIs for its remaining lifetime. This reveals a gap between the requirement "block APIs within 30 seconds" and the current architecture.

Options to evaluate include shortening lifetimes appropriately, adding status checks/introspection with caching inside the budget, or session/user revocation enforced by the APIs. Do not simply add back-channel logout to the portal and assume APIs are protected.

After changes, measure with old tokens across all three APIs and all gateway routes, including when one replica loses connectivity to the status source. Results must demonstrate rejection timing and conditions, not merely session state in Keycloak.

## 17. Revocation Verification Matrix

| Case | What to confirm |
|---|---|
| Delete session while API checks JWT only | Understand window where old tokens remain accepted |
| Refresh after related state revoked | Behavior matches grant/session type |
| Revoke token via protocol endpoint | Know server scope handled and verify at recipients |
| User disabled or role removed | Do not assume old JWT payloads auto-update |
| Rotate client secret | Blocks old-secret auth per policy; evaluate old tokens separately |
| Introspection returns inactive | API rejects |
| Introspection returns active yet lacks role/tenant | API still rejects unauthorized actions |
| Positive cache unexpired | Latency stays within design budget |
| Events delayed/duplicated/out-of-order | State does not unexpectedly reopen access |
| Back-channel logout | Local sessions ended across all required replicas |
| Front-channel incomplete | Do not conclude all clients logged out |
| Refresh response arrives after logout | Does not resurrect application session |
| Not-before policy changed | Consumers actually receive and enforce it, not just old `nbf` |
| JWKS rotation | Not treated as a targeted single-session revocation tool |
| Status source failure | Freshness/cache/failure behavior meets requirements |
| Multiple tenants/issuers | No cross-scope mis-revocation or mis-trust |
| API has direct access path | Cannot bypass controls placed at gateway |

Session revocation is a state decision; JWTs only know what was signed into them unless recipients integrate status sources. To invalidate access before token expiration, design and measure the entire enforcement path down to every resource server in scope.