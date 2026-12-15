# Device Logout and Its Implications for Issued JWTs

Logging out on a device typically involves two distinct actions: the application stops using the credentials it holds, and the server-side system invalidates the corresponding session or token-issuing authority. With offline-verified JWT access tokens, deleting a token from the device **does not automatically invalidate already issued tokens**. Unless resource servers check revocation state, a copied token can continue to be accepted until it expires.

This lesson belongs to the **Token Lifecycle** chapter of the **Security – JSON Web Token (JWT)** module. It explains local logout, single-device logout, all-device logout, refresh/access token revocation, and state synchronization across applications. It applies to browsers, native apps, backends, and APIs on any platform, independent of programming language or framework.

## 1. What Does Logout Actually Mean?

In an OAuth/OIDC system, a single login can create several kinds of state:

- A login session at the Identity Provider (IdP) or Authorization Server.
- A session in the client application or relying party (RP).
- Access tokens used to call resource servers.
- Refresh tokens used to obtain new access tokens.
- Per-device or per-login session records.
- Cookies, keys, or credentials stored on the device.

A **Logout** button in the UI might only clear client-side state, or it might trigger a server-side revocation workflow. These two behaviors are not the same.

| Action | Scope | What Happens |
| --- | --- | --- |
| Local logout | Application on the current device | Deletes local tokens/session and switches UI to logged-out state |
| Device logout | One login session on one device | Terminates that device's session and blocks further use of its refresh token/credentials |
| Logout from application | Session at one application/RP | The application ends its own session; IdP or other app sessions may persist |
| Identity Provider logout | SSO session at the IdP | Ends the IdP login session per policy; RPs may need logout notifications |
| Global logout | All sessions/devices of an account | Invalidates all sessions or grants belonging to the account across the designated scope |
| Token revocation | One token or group of related tokens | Authorization Server records that the token may no longer be used under its revocation mechanism |

A system must state clearly what its logout button does. If the UI claims "log out of all devices" while the backend only clears tokens in the current browser, the UX message and actual security behavior mismatch.

## 2. Why Deleting a JWT on the Device Does Not Revoke Issued JWTs

Signed JWTs typically carry claims such as issuer, subject, audience, and expiration. A resource server can verify the signature with a public key and check claims without querying the Authorization Server on every request.

While this lowers latency and network dependency, the resource server has no automatic awareness that a client deleted a token or that a user clicked logout.

### 2.1. Example of an Access Token Remaining Valid

Suppose:

- 09:00: Authorization Server issues an access JWT with `exp` at 10:00.
- 09:15: The user clicks Logout on Phone A.
- The app clears the access token from memory and deletes the refresh token from secure storage.
- 09:20: An attacker uses a previously stolen copy of the access JWT to call the API.

If the API only verifies signature, issuer, audience, and `exp`, the token can still be accepted at 09:20. The API does not know Phone A deleted the token.

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant D as Device A
    participant API as Resource Server
    participant X as Party Holding Token Copy
    AS->>D: Issue access JWT, exp = 10:00
    D->>X: Token copied before logout
    D->>D: User clicks Logout, clears local tokens
    X->>API: Sends copied JWT at 09:20
    API->>API: Verifies signature and exp
    API-->>X: May still accept
    Note over D,API: Clearing client token does not affect copies elsewhere
~~~

This is a fundamental limitation of self-contained access tokens verified offline. A signature proves the token has not been altered since signing; it does not prove the token has not been revoked in another state store.

### 2.2. Access Tokens and Refresh Tokens Play Different Roles

| Credential | Role | On Logout |
| --- | --- | --- |
| Access token | Access resource servers | Delete local copy; server-side mechanisms required to block copies before `exp` |
| Refresh token | Request new access tokens | Revoke at Authorization Server to prevent minting new tokens from that credential |
| Application session cookie | Maintain session with app/BFF | Destroy server-side session and clear cookie in browser |
| IdP session cookie | Maintain SSO session at IdP | Terminate via IdP logout mechanism |
| Device/session record | Track one login on a device | Mark revoked/ended and block refreshes or requests per policy |

Revoking a refresh token does not automatically make all previously issued access JWTs vanish or immediately fail at every API. If APIs verify offline, an extra mechanism is needed to propagate updated state.

## 3. Local Logout on a Single Device

Local logout is a client-side action. It must clear credentials and sensitive state managed by the application on that device.

### 3.1. Actions the Client Must Take

1. Stop sending new requests with the current access token.
2. Clear the access token from application memory.
3. Delete the refresh token from secure storage or its storage location.
4. Clear session metadata and cached sensitive account data.
5. Cancel background tasks that might continue using old credentials.
6. Transition the UI to logged-out state and require re-authentication before accessing protected data.
7. Synchronize logout state across tabs/windows of the same app if needed.

Local token deletion should occur even if the server logout endpoint is unreachable. However, the application should indicate clearly if server-side revocation could not be confirmed.

### 3.2. Limitations of Local Logout

Local logout controls only the credential copy held by that application on that device. It cannot:

- Delete token copies already exfiltrated to another device.
- Purge tokens already written to logs, crash reports, or backups.
- Cause an access JWT to expire earlier than `exp` if APIs do not check state.
- Terminate the IdP session or sessions in other applications.
- Revoke the refresh token at the Authorization Server if the revocation call does not succeed.

Hence, local logout is necessary to protect the current device, yet insufficient when dealing with lost tokens, stolen tokens, or account compromise.

### 3.3. Browsers, SPAs, and BFFs

For SPAs storing access tokens in memory or browser storage:

- Clear tokens from memory and all app-managed storage.
- Clear cached sensitive data.
- Send a logout/revocation request to the backend if supported by the architecture.
- Synchronize logout across tabs, such as via same-origin messaging mechanisms.
- Never equate clearing `localStorage` with server-side token revocation.

In a Backend-for-Frontend (BFF) model, the browser usually holds a session cookie while access/refresh tokens stay on the backend. Logout should destroy the BFF session, clear the browser cookie, and instruct the backend to revoke or invalidate upstream credentials per policy.

A cookie might be cleared in the browser while the server session remains alive if the backend fails to destroy it. Conversely, if the backend destroys the session while the browser retains an old cookie, subsequent requests must be rejected because the session identifier is no longer valid.

### 3.4. Native/Mobile Apps

Native apps should clear access tokens from memory and delete refresh tokens from OS-provided secure storage. Consider:

- Whether token data persists in backups or app snapshots.
- Whether background jobs, widgets, or extensions still hold credentials.
- Whether multiple accounts or sessions coexist in the app.
- Whether logging out of one account accidentally wipes another account's credentials.
- Whether the app sends a revocation request before deleting the refresh token.

If a revocation call is needed, the client may temporarily hold the credential in memory while sending the request, then delete it regardless of whether the request fails. Never keep refresh tokens around longer just waiting for network recovery.

## 4. Single-Device Logout Requires Server-Side State

For logout to invalidate copies of a refresh token or stateful requests, the system must be able to identify the specific login session.

### 4.1. One Account, Multiple Device Sessions

An account can have multiple concurrent sessions:

| Session | Device | Status |
| --- | --- | --- |
| S-101 | Personal laptop | Active |
| S-102 | Phone A | Active |
| S-103 | Tablet B | Active |

When the user logs out on Phone A, the system should only terminate S-102 if the intent is current-device logout. S-101 and S-103 remain active.

To support this, the Authorization Server or session service must maintain server-side records linking credentials to each session/grant. Example:

~~~json
{
  "session_id": "S-102",
  "subject": "user-42",
  "client_id": "mobile-app",
  "device_label": "Phone A",
  "created_at": "2026-11-16T08:00:00Z",
  "last_seen_at": "2026-11-16T09:15:00Z",
  "status": "active"
}
~~~

This is illustrative session metadata, not a mandatory JWT claim. Device labels help users recognize sessions, not cryptographic proof that a request came from that device.

### 4.2. Binding Refresh Tokens to Sessions or Token Families

If a single refresh token is shared across devices, the server cannot revoke one device without impacting others. A better design assigns a separate session or refresh-token family to each login/device:

- Each session has a server-side identifier.
- Refresh tokens are bound to the appropriate session/grant and client.
- Refresh token rotation is managed within that family's scope.
- Logging out a session marks that session/family as revoked.
- Refresh tokens belonging to a revoked session cannot mint new access tokens.
- Global account logout can revoke all sessions/families.

Never rely solely on a client-supplied device ID, which a client can alter or spoof. Use a server-issued random session identifier bound to the credential and verify session ownership before allowing logout.

### 4.3. Logging Out the Active Device

Typical flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as App on Device A
    participant AS as Authorization Server
    participant DB as Session/Token Store
    U->>C: Select Logout current device
    C->>AS: Send session logout/revocation request
    AS->>DB: Verify session owner and mark session revoked
    AS->>DB: Revoke corresponding refresh-token family
    DB-->>AS: Update succeeded
    AS-->>C: Confirm server-side logout
    C->>C: Clear local access/refresh tokens and cache
    C-->>U: Display logged-out state
~~~

In practice, the client should also wipe local credentials even if the server returns an error. If server revocation cannot be confirmed, the UI can state "logged out of this device; server revocation unconfirmed" rather than claiming all copies are dead.

## 5. Revoking Refresh Tokens and Access JWTs on Logout

### 5.1. Revocation Endpoint

OAuth 2.0 Token Revocation (RFC 7009) defines an endpoint for clients to request token revocation from the Authorization Server. The client submits the token over HTTPS using client authentication matching its client type and server configuration.

Illustrative request:

~~~http
POST /oauth/revoke HTTP/1.1
Host: identity.example.org
Content-Type: application/x-www-form-urlencoded

token=<refresh-token>&token_type_hint=refresh_token
~~~

Key points:

- Clients should revoke the refresh token on logout to prevent it from minting new access tokens.
- If the system supports access token revocation, the client or backend may send a separate request per policy.
- The Authorization Server manages revocation state; resource servers need a way to learn that state to block access JWTs before `exp`.
- Per RFC 7009, a successful response does not reveal whether the token was valid or already invalid; clients must not infer prior active state from it.
- Never pass tokens in URLs to the revocation endpoint; use POST over TLS.

RFC 7009 recommends that the Authorization Server also revoke related tokens in the same grant when appropriate, though how resource servers enforce revocation still depends on architecture.

### 5.2. Why Can an Access JWT Keep Working After Revocation?

Suppose the Authorization Server marks an access JWT as revoked. An API that verifies signatures offline without querying revocation state cannot know that record changed.

Options for APIs to detect revocation:

1. **Introspection:** the API queries the Authorization Server or state service to check if the token is still active.
2. **Denylist:** the API checks whether the token ID or fingerprint has been revoked.
3. **Session/version check:** the API compares the session ID, token version, or subject state against current data.
4. **Revocation event:** the system publishes revocation events to resource servers/caches so they update state.
5. **Short-lived access tokens:** shrink the window during which old tokens remain usable while awaiting expiration.

Without one of these stateful mechanisms, offline-verified JWTs generally remain accepted until `exp`.

### 5.3. Short Access Token TTL

A short TTL caps how long a token stays usable after logout, though it does not revoke it instantaneously.

Example:

| Access token TTL | Logout at 09:15 | Limit with offline-only verification |
| --- | --- | --- |
| 60 minutes, issued 09:00 | Token valid until 10:00 | Could remain accepted for up to ~45 minutes |
| 10 minutes, issued 09:10 | Token valid until 09:20 | Could remain accepted for up to ~5 minutes |
| 2 minutes, issued 09:14 | Token valid until 09:16 | Shorter remaining window, still not instant revocation |

Actual timing also depends on clock skew, caching, issuance timing, and validation policy. Choose TTLs based on SLA and sensitivity, keeping in mind short TTLs increase refresh load.

## 6. Single-Device Logout vs. All-Device Logout

Both operations need clear semantics and corresponding server-side scopes.

### 6.1. Current-Device Logout

Goal is ending the active session:

- Identify the current session/grant from the verified credential.
- Revoke that session's refresh token family.
- Mark the session revoked/ended.
- Clear client-side cookies or tokens.
- APIs requiring fast revocation must check session/token state.
- Leave other sessions of the same account intact.

### 6.2. Remote Device Logout From a Session Management Page

Users can view a list of active sessions and click "Log out this device" for a lost or unused device.

The backend must:

1. Authenticate the current user.
2. Verify the target session belongs to the same subject/tenant and the user is authorized to manage it.
3. Revoke the corresponding refresh token family/grant.
4. Mark the target session revoked.
5. Emit events to resource servers or session stores if fast enforcement is required.
6. Write an audit event without logging raw tokens.

Never allow a user to terminate someone else's session simply by guessing a session ID.

### 6.3. All-Device Logout

Global logout typically revokes all sessions or grants of an account within a defined scope:

- Enumerate active sessions belonging to the subject.
- Revoke all associated refresh tokens/token families.
- Destroy sessions in BFFs and in-scope applications.
- Increment the token/session version or broadcast events so APIs observe the new state.
- Notify integrated RPs if SSO logout is supported.
- Optionally preserve the current session if the product offers "log out other devices," clearly labeled in the UI.

Merely deleting all tokens on the current device is not an all-device logout.

### 6.4. Comparison Table

| Criterion | Current-device logout | Other-device logout | All-device logout |
| --- | --- | --- | --- |
| Scope | Current session | Selected target session | All in-scope sessions |
| Refresh token | Revoke current family | Revoke target session's family | Revoke all related families/grants |
| Issued access JWTs | May require revocation state/introspection | Same, for target session | May require centralized state or global events |
| App cookies/sessions | Destroy current session | Destroy target device's server-side session if present | Destroy all in-scope sessions |
| Other sessions | Preserved | Preserved | Terminated |
| Audit | Log logout event | Log subject, target session, and actor | Log scope and revocation result |

## 7. Logout in OAuth and OpenID Connect Systems

OAuth 2.0 focuses on authorization and access tokens; OAuth itself does not define a universal logout operation that automatically terminates every session across all applications. OpenID Connect adds logout mechanisms to coordinate between the OP (OpenID Provider) and RPs (Relying Parties).

### 7.1. RP-Initiated Logout

OpenID Connect RP-Initiated Logout enables an RP to request that the OP end the user's session. OP metadata publishes the logout endpoint; the RP redirects the browser there per the specification.

Parameters may include:

- **`id_token_hint`:** previously issued ID Token so the OP identifies the session/subject.
- **`post_logout_redirect_uri`:** pre-registered URI to redirect to after logout.
- **`state`:** value correlating the request and response across the flow.

Key points:

- `id_token_hint` is not an access token.
- The redirect URI must be validated against pre-registered values; never accept arbitrary URLs.
- The RP should still clear its own local session rather than merely waiting for OP redirection.
- Logging out at the OP does not guarantee offline resource servers reject access JWTs.

### 7.2. Front-Channel Logout

OIDC Front-Channel Logout lets the OP notify RPs of logout via the browser/front-channel. This helps apps clear local sessions when a user logs out of the OP.

However, front-channel delivery depends on the browser, cookie policies, iframes, and cross-site tracking restrictions. An RP may miss the notification if the browser blocks third-party cookies or embedded content.

Never treat front-channel notifications as the sole guarantee for revoking access JWTs. Pair with session timeouts, token expirations, or server-side state checks.

### 7.3. Back-Channel Logout

OIDC Back-Channel Logout allows the OP to send a Logout Token directly to an RP's endpoint over a server-to-server channel. The RP validates the Logout Token per the spec and terminates matching sessions.

A Logout Token is a JWT with its own dedicated profile, not an access token for calling business APIs. The RP must validate issuer, audience, signature, timestamps, token type, and mandatory event claims, while preventing replay using the event identifier.

Back-channel logout has the advantage of not relying on an open browser. Still, the RP must expose and validate the endpoint and update session state. Ending an RP's local session still does not automatically block access JWTs at resource servers that do not check state.

### 7.4. Distinguishing Logout Layers

| Mechanism | Initiator/Recipient | Goal | Automatically revokes offline access JWTs? |
| --- | --- | --- | --- |
| Local logout | Client | Clear local credentials and state | No |
| OAuth token revocation | Client/backend → Authorization Server | Revoke tokens at Authorization Server | No, unless APIs check state |
| RP-Initiated Logout | RP → OP | End SSO session at OP | No |
| Front-Channel Logout | OP → RP via browser | Notify RP to end session | No |
| Back-Channel Logout | OP → RP server-to-server | Notify RP to end session | No, unless resource servers sync state |

## 8. Designing a Secure Logout Endpoint

A logout endpoint must clearly specify which credentials are revoked, which sessions are terminated, and what data the client must clear.

### 8.1. Single-Session Logout Flow

~~~http
POST /sessions/current/logout HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "revoke_refresh_token": true
}
~~~

This illustrates an internal API; endpoint path and body are not mandatory OAuth standards. The backend should derive the current session from the verified credential or a protected session handle rather than trusting an arbitrary session ID in the body.

### 8.2. Security Requirements

- Allow only the session owner or a principal authorized to manage the session to invoke logout.
- Reject attempts to log out a session ID not belonging to the current subject.
- Use POST or another appropriate state-changing HTTP method; never use GET for logout.
- If using browser-submitted cookies, protect the endpoint against CSRF via CSRF tokens, Origin/Fetch Metadata checks, or equivalent defenses.
- Never place refresh tokens or access tokens in URLs.
- Validate and restrict redirect URIs if logout redirects.
- Make repeated requests idempotent: logging out an already revoked session can safely return success.
- Log audit events without raw tokens.
- Enforce bounded timeouts and controlled retries; never retain tokens indefinitely just because the server has not responded.

### 8.3. Network Failures on Logout Requests

A client may not know whether the server processed logout if the connection drops after state update but before the response arrives.

Design recommendations:

1. Client deletes local credentials immediately so they are never reused.
2. Backend handles logout idempotently so the client can retry safely if it still holds a session handle.
3. Server persists revoked state durably before returning confirmation.
4. Client must not interpret a timeout as proof that the server failed to process the request.
5. UI distinguishes local logout completion from confirmed server-side revocation if needed.

## 9. Synchronizing Logout State Across APIs and Applications

In multi-service architectures, one login session may produce tokens accepted by multiple resource servers. Logout takes effect promptly only if the necessary components observe the revocation state.

### 9.1. Introspection

Resource servers call OAuth Token Introspection to ask whether a token is still active. Once the Authorization Server marks a token or grant revoked, introspection returns `active: false`.

The advantage is a single authoritative state source. The trade-off is added network dependency, latency, and load. Caching `active` responses extends how long a token remains accepted post-logout; cache TTL must align with the revocation SLA.

### 9.2. Denylist or Session Registry

APIs can check `jti`, `sid`, session ID, or token version against a state store. Define:

- Whether identifier keys are namespaced by issuer/tenant.
- How long entries are retained.
- Whether APIs read a shared state store or separate caches.
- How long event synchronization takes.
- Whether APIs fail-open or fail-closed per risk level when the state store is unreachable.

The `sid` claim may be used in OIDC/session profiles to link tokens to sessions, but not every JWT access token includes `sid`. Never assume `sid` exists or carries uniform semantics across issuers.

### 9.3. Revocation Events

Systems can publish events when a session or token family is revoked:

~~~json
{
  "event": "session.revoked",
  "issuer": "https://identity.example.org",
  "subject": "user-42",
  "session_id": "S-102",
  "reason": "user_logout",
  "occurred_at": "2026-11-16T09:15:00Z"
}
~~~

This is an illustrative internal event, not a required standard format. Events must be source-authenticated, tamper-protected, idempotently handled, and backed by retry/reconciliation when consumers disconnect.

### 9.4. Token/Session Versions

Some systems persist a state version per subject or session. Issued tokens embed that version; resource servers compare against the current version. Global logout or security changes increment the version to invalidate older tokens.

This requires state lookups or caches at resource servers. If APIs only verify JWTs offline without fetching the new version, incrementing a database counter will not stop old tokens.

## 10. Refresh Token Rotation and Logout

Refresh token rotation issues a new refresh token upon each successful use of the old one. If a superseded refresh token is replayed, the Authorization Server detects potential token cloning and revokes the token family per policy.

On logout:

- Revoke the current refresh token or the session's token family.
- Reject refresh attempts once the session is revoked.
- Delete the latest refresh token from the device.
- If rotation executes concurrently with logout, handle the race condition so a freshly minted token cannot resurrect a terminated session.
- If anomalous reuse is detected, evaluate revoking the entire family and forcing re-authentication.

Deleting the refresh token only on the client is not enough. If a copy elsewhere remains active at the Authorization Server, the holder can keep minting access tokens.

## 11. Special Risk: Lost or Stolen Devices

When a device is lost, the user may be unable to open the app to log out. Support session management from another device:

1. The user re-authenticates using a sufficiently strong method.
2. Opens the list of logged-in sessions/devices.
3. Selects the session corresponding to the lost device.
4. The backend revokes the refresh token family and marks the session revoked.
5. Revocation state propagates to APIs that enforce state checks.
6. Consider changing the password or taking extra account-protection steps if compromise is suspected.
7. Where supported by the platform, issue a remote wipe or enterprise data purge, without relying on remote wipe as the sole guarantee.

Device name, model, IP, approximate location, and last-active time help users identify sessions, but are not absolute proof. Never use IP address or device label as the sole basis for authorizing revocation.

## 12. Real-World Scenarios

### Scenario A — User Clicks Logout, Yet Copied JWT Keeps Working

The app deletes the token from local storage. A previously copied token is sent to the API. The API verifies offline and accepts it because `exp` has not passed.

**Lesson:** local logout clears only local copies. Blocking stolen copies requires revocation state/introspection/denylist or an SLA-aligned short TTL.

### Scenario B — Logging Out Phone A Also Logs Out Phone B

Two devices shared the same refresh token family. Logging out on A revokes that family, breaking refresh on B.

**Lesson:** if independent per-device logout is required, issue a distinct session/grant or token family per login.

### Scenario C — Refresh Token Revoked, Yet Access JWT Still Calls APIs

The Authorization Server revokes the refresh token, but the API only checks access JWT signatures. Previously issued tokens remain unexpired.

**Lesson:** refresh-token revocation stops new token issuance; APIs must check state to block old access tokens before `exp`.

### Scenario D — User Logs Out of IdP, Yet App Remains Open

The user terminates their SSO session at the IdP. One RP misses the front-channel or back-channel notification, leaving its local session intact.

**Lesson:** SSO logout requires OP/RP coordination and session state; never assume logging out at one party automatically terminates all others.

### Scenario E — Logout Request Times Out

The server revokes the session, but the response is lost. The client assumes failure and retries. If the endpoint is not idempotent, errors or inconsistent state may occur.

**Lesson:** logout must be idempotent; clients wipe local credentials immediately and servers persist revoked state durably.

### Scenario F — Lost Device

The user no longer has Device A to tap logout. From Laptop B, they open session management and revoke Device A's session. The refresh token is blocked, but because APIs lack state checks, old access JWTs stay usable for a period.

**Lesson:** centralized session management must pair with access-token revocation mechanisms matching the SLA, not merely refresh token revocation.

## 13. Logout Design Checklist

### Semantics and Scope

- [ ] Distinguish local logout, device logout, RP logout, IdP logout, and global logout.
- [ ] UI clearly indicates whether logging out current device, another device, or all devices.
- [ ] Each session/device has a server-side identifier when individual revocation is required.
- [ ] Never rely solely on client-supplied device IDs.
- [ ] Clarify whether logout ends the SSO session or only the application session.

### Credentials and State

- [ ] Clear access tokens and refresh tokens from the device.
- [ ] Revoke refresh tokens/token families on the Authorization Server.
- [ ] Destroy BFF/application sessions and clear server/client cookies where applicable.
- [ ] Define how long access JWTs remain valid post-logout.
- [ ] Use introspection, denylist, session/version checks, or events if fast revocation is needed.
- [ ] Ensure caches and propagation delays satisfy the revocation SLA.
- [ ] Handle refresh token rotation and logout concurrency races.

### SSO and Applications

- [ ] Implement RP-Initiated Logout when OP session termination is required.
- [ ] Validate post-logout redirect URIs against pre-registered allowlists.
- [ ] Handle front-channel/back-channel notifications per OIDC profile if supported.
- [ ] Never treat logout notifications as proof that offline access JWTs are invalidated.
- [ ] Synchronize logout across tabs/windows or apps as required.

### Operations and Testing

- [ ] Logout endpoints require authentication and authorization over the target session.
- [ ] Enforce CSRF protection when using browser-submitted cookies.
- [ ] Handle logout requests idempotently.
- [ ] Audit logout/revocation events without logging raw tokens.
- [ ] Maintain procedures to revoke sessions on lost devices or account compromise.
- [ ] Test stale access tokens, stale refresh tokens, other device sessions, and cache states.

## 14. Logout Test Cases

| Scenario | Expected Result |
| --- | --- |
| Local logout while server is reachable | Local credentials cleared; server revokes session/refresh token per contract |
| Local logout while offline | Client stops using and deletes local credentials; does not claim server confirmation |
| Using refresh token after logout | Authorization Server rejects |
| Using old access JWT after logout | Rejected per state mechanism/SLA; for offline-only APIs, remaining `exp` window is documented |
| Single-device logout | Target session revoked; other devices remain active |
| All-device logout | All in-scope sessions/token families revoked |
| Retrying logout request | Idempotent result; does not resurrect session |
| Logging out another user's session ID | Rejected |
| Refresh rotation concurrent with logout | No new active refresh token remains after session termination |
| Logout at OP | RP session terminated per implemented SLO mechanism |
| Back-channel Logout Token with invalid issuer/audience/signature | RP rejects event |
| Replayed back-channel logout event | Handled safely without uncontrolled side effects |
| Delayed revocation cache | Delay stays within SLA and is monitored |
| Tokens in audit logs | No raw access/refresh tokens present |

## 15. Self-Check

| Question | Answer |
| --- | --- |
| Does deleting a JWT from local storage revoke copies elsewhere? | **No.** It only removes the copy stored on the current client. |
| Does logout automatically invalidate offline-verified access JWTs immediately? | **No.** APIs must check revocation state or wait for expiration. |
| Does revoking a refresh token automatically reject all issued access JWTs immediately? | **Not by default.** Offline resource servers may keep accepting old access tokens. |
| What is needed to log out a single device independently? | A server-identifiable and individually revocable session/grant or refresh-token family. |
| Does logging out of an IdP automatically end sessions at every RP? | **No.** Coordinated logout mechanisms like front-channel or back-channel plus RP session cleanup are required. |
| Should device labels or IP addresses be used as sole proof to revoke a session? | **No.** They are identification aids, not cryptographic proof. |
| Should a logout endpoint handle repeated requests safely? | **Yes.** Idempotency handles timeouts and retries cleanly. |
| If an API checks only signatures and `exp`, what determines the post-logout token window? | Remaining time until `exp`, plus clock skew and verification policy. |
| Is global logout merely deleting tokens on the current device? | **No.** It must revoke all sessions/grants within the advertised scope. |

## 16. Key Takeaways

- Logout spans multiple scopes: local, single-device, single-app/RP, IdP/SSO, and all-device.
- Deleting tokens on a device only removes local copies; stolen copies can still be used.
- Revoking a refresh token stops minting new access tokens from that credential, but does not automatically make APIs reject previously issued access JWTs.
- Offline-verified JWT access tokens generally remain accepted until `exp` unless resource servers check state.
- Independent per-device logout requires distinct sessions/grants or refresh-token families and server-side state.
- Fast access-JWT revocation requires introspection, denylists, session/version checks, revocation events, or equivalent mechanisms, accounting for caches and latency.
- OIDC logout coordinates OP/RP sessions; it does not replace access-token revocation at resource servers.
- Logout endpoints must verify the session owner, defend against CSRF when needed, act idempotently, and never log raw tokens.
- Test local deletion, refresh revocation, old access JWTs, device logout, global logout, and SSO logout separately.

### Standards and References

- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html)
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)
- [RFC 8417 – Security Event Token (SET)](https://www.rfc-editor.org/rfc/rfc8417)
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
