# Multi-Application Logout and Desynchronization Risks

In a Single Sign-On (SSO) system, a user can log in once at an OpenID Provider (OP) and then access multiple applications, known as Relying Parties (RPs). Each RP typically creates its own local session to serve requests. When the user logs out, terminating the session at one RP does not automatically delete sessions at the remaining RPs. If logout state is not propagated and handled consistently, a user may log out of the portal yet still open the reporting app, or an old session may continue accessing APIs after the user believes they have signed out everywhere.

OIDC provides mechanisms for the OP to notify RPs of logout, notably **Front-Channel Logout** and **Back-Channel Logout**. Both mechanisms differ in transport path, reliability, and limitations. Systems must combine them with local session management, token revocation, duplicate event handling, and recovery when an application is temporarily unavailable.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this lesson focuses on multi-application logout and desynchronization risks across web, mobile, and service architectures. Concepts apply at the general protocol and architecture level; they do not depend on Java, Spring, or Spring Security.

## 1. Why Is Logging Out of One Application Not Enough?

Suppose a company has three RPs sharing one OP:

- `portal`: employee portal.
- `expenses`: expense management app.
- `reports`: reporting app.

The user logs in via the OP. The OP maintains an SSO session; each RP receives the authentication result and creates its own session. The state can be pictured as follows:

| Component | Session State |
| --- | --- |
| OP | SSO session `sid-81` is active. |
| Portal | Local session `portal-session-A` is active. |
| Expenses | Local session `expenses-session-B` is active. |
| Reports | Local session `reports-session-C` is active. |

When the user logs out at `portal`, `portal` may delete `portal-session-A` and redirect to the OP to end the SSO session. If the OP does not notify them, or if `expenses` and `reports` fail to process the logout notification, those two local sessions may persist.

Consequences depend on architecture:

- The user can still open other apps using old cookies/sessions.
- Another tab or device still displays cached data.
- APIs continue accepting unexpired access tokens.
- Background jobs keep running using stored credentials.
- The user believes they have logged out everywhere, yet an app remains accessible.

Therefore, multi-application logout is a problem of coordinating multiple independent lifecycles: the OP session, each RP's local session, access tokens, refresh tokens, caches, and background tasks.

## 2. Distinguishing Logout Scopes

| Mechanism | Scope | Meaning |
| --- | --- | --- |
| Local logout | One RP | RP invalidates the session and cookies it manages itself. |
| RP-Initiated Logout | RP requests the OP to end the SSO session | RP redirects the user-agent to `end_session_endpoint` per OIDC RP-Initiated Logout. |
| Front-Channel Logout | OP notifies RPs via the browser | OP navigates to or loads the RPs' logout URIs inside the user-agent. |
| Back-Channel Logout | OP sends notifications directly to RPs | OP sends a Logout Token to the registered back-channel logout URI. |
| Token revocation | Tokens or grants per AS support | AS invalidates tokens; resource servers need a mechanism to recognize state. |

Mechanisms can be combined. For example, a user selects logout at `portal`; `portal` destroys its local session and initiates RP-Initiated Logout; the OP terminates the SSO session and sends Back-Channel Logout to registered RPs. `portal` still needs to handle local logout itself because it should not rely on the OP sending a notification back to it.

A logout notification is not synonymous with token revocation. If an API accepts JWT access tokens via local signature verification, tokens may remain accepted until `exp` even after RP sessions are deleted. Separate policies are needed for token lifetimes, introspection, denylists, or other invalidation mechanisms if early access termination is required.

## 3. How Does Front-Channel Logout Work?

Front-Channel Logout uses the user-agent for the OP to notify RPs of logout. An RP registers `frontchannel_logout_uri` in client configuration. When the OP ends a session, the OP can load this URI in an iframe or redirect per the front-channel mechanism supported by the OP.

High-level flow:

```mermaid
sequenceDiagram
    actor U as User
    participant OP as OpenID Provider
    participant B as Browser
    participant RP1 as Portal RP
    participant RP2 as Expenses RP
    U->>OP: Initiate SSO logout
    OP->>OP: End OP session
    OP-->>B: Logout page containing front-channel logout requests
    B->>RP1: Load frontchannel_logout_uri
    B->>RP2: Load frontchannel_logout_uri
    RP1->>RP1: Identify and destroy matching local session
    RP2->>RP2: Identify and destroy matching local session
    RP1-->>B: Complete front-channel response
    RP2-->>B: Complete front-channel response
```

Front-channel has the advantage of using the exact browser participating in SSO and can work with RPs lacking a public server-to-server endpoint. However, notification delivery depends on the browser and cookie policies.

### Limitations of Front-Channel Logout

- Browsers may block third-party cookies or restrict cross-site iframes.
- Users may close the tab or lose connectivity before all RPs receive the notification.
- Extensions, privacy settings, or browser policies may prevent loading the logout URI.
- RPs may fail to locate the local session if cookies are not sent in the iframe context.
- A slow RP can prolong the logout experience if the OP waits for front-channel requests.
- Loading a URI in the browser is not proof that the RP successfully deleted the session.

Thus, front-channel logout is useful as a notification channel, but should not be the sole mechanism when the system needs guaranteed server-side session revocation.

## 4. How Does Back-Channel Logout Work?

Back-Channel Logout uses server-to-server communication. The OP sends a Logout Token to the RP's registered `backchannel_logout_uri`. The RP verifies the token, then locates and invalidates the corresponding session.

High-level flow:

```mermaid
sequenceDiagram
    participant OP as OpenID Provider
    participant RP1 as Portal RP
    participant RP2 as Expenses RP
    participant RP3 as Reports RP
    OP->>OP: End SSO session
    par Send logout event
        OP->>RP1: POST Logout Token
        RP1->>RP1: Verify token and destroy session
    and
        OP->>RP2: POST Logout Token
        RP2->>RP2: Verify token and destroy session
    and
        OP->>RP3: POST Logout Token
        RP3->>RP3: Verify token and destroy session
    end
    RP1-->>OP: HTTP response
    RP2-->>OP: HTTP response
    RP3-->>OP: HTTP response
```

Back-channel does not depend on the user's browser remaining open or third-party cookies being sent. It suits RPs with backends requiring server-side logout processing. Nonetheless, it remains a network message: endpoints can timeout, RPs can go down, requests can be retried, and state may update with latency.

Back-channel does not automatically make all applications log out instantaneously in unison. Both OP and RP need retries, timeouts, idempotency, monitoring, and recovery workflows.

## 5. Logout Token and Mandatory Checks

In OIDC Back-Channel Logout, the OP sends a Logout Token as a JWT in an HTTP POST to the registered endpoint. The RP must verify the Logout Token per the Back-Channel Logout specification, not treat it as an arbitrary JWT.

A Logout Token contains important claims:

| Claim | Meaning and Validation |
| --- | --- |
| `iss` | Issuer must match the configured trusted OP exactly. |
| `aud` | Must contain the `client_id` of the RP receiving the notification. |
| `iat` | Issued-at time; used to verify the token is not too old per policy. |
| `jti` | Unique identifier of the Logout Token; supports replay detection and prevention. |
| `events` | Must contain event type `http://schemas.openid.net/event/backchannel-logout`. |
| `sid` | Associated OP session identifier if present. |
| `sub` | Associated user subject if present. |

The Logout Token must contain at least one of `sub` or `sid`. Per specification, the Logout Token must not contain the `nonce` claim. The RP must verify the signature using the OP's trusted keys and check issuer, audience, event claim, and timestamp/identifier requirements before executing logout.

Checks should include:

1. Accept POST only at the registered back-channel logout URI.
2. Decode the JWT using a vetted library and an appropriate algorithm allowlist.
3. Verify signature using the trusted issuer's JWKS; handle missing `kid` via a secure JWKS refresh workflow.
4. Check `iss` matches the configured issuer exactly.
5. Check `aud` contains the RP's client ID.
6. Check `iat` is reasonable per clock skew and the system's Logout Token age limit.
7. Check `jti` has not been previously processed within the appropriate issuer/client scope.
8. Check `events` contains the exact back-channel logout event URI.
9. Reject Logout Tokens containing `nonce`.
10. Require `sid` or `sub`, then determine the scope of sessions to destroy per RP mapping.

Never accept a request just because the payload has `sub` or `sid`. Attackers can forge JSON if the RP fails to verify the signature and issuer.

## 6. Using `sid` and `sub` to Locate the Right Sessions

The RP must link local sessions to the OP identity and session when the user logs in. When processing a logout event, the RP uses `sid` and/or `sub` to locate the right sessions.

- `sid` identifies a login session at the OP. If the RP stores `sid` alongside the local session, a `sid`-based logout event can pinpoint that exact session.
- `sub` identifies the subject at the issuer. If an event contains only `sub`, the logout scope may be broader and must follow OP/spec semantics and the RP's session policy.
- The `(iss, sub)` pair must be used to avoid confusing identical `sub` values across different issuers.
- Do not use email or username as a unique key to locate sessions; those attributes can change or collide.

A session link record might contain:

```text
rp_session_id: portal-session-A
issuer:        https://identity.example.com
subject:       user-184
sid:           sid-81
client_id:     portal-client
created_at:    2026-12-04T09:30:00Z
status:        active
```

This is session metadata, not a token. There is no need to store the raw Logout Token in the session record. If an audit trail is required, keep only minimal identifiers and metadata per audit policy.

### Avoiding Accidental Deletion of New Sessions

A user may log out and log right back in very quickly. If a delayed old Logout Token arrives and the RP blindly deletes all sessions by `sub`, it can accidentally terminate the newly created session. When `sid` is present, prefer targeting that exact session. If only `sub` is present, the RP must apply the logout semantics agreed with the OP and check timestamps/session relationships to avoid over-deletion.

Never reuse `sid` for a new session. When creating a new session, generate a new local session ID and record a separate mapping. Old logout events must not be able to resurrect or mistakenly delete another session's state.

## 7. Desynchronization Risks Across Applications

Distributed logout may not happen simultaneously. Common causes include:

| Cause | Symptom | Risk |
| --- | --- | --- |
| RP offline or endpoint failing | An application misses the event. | Local session remains active. |
| Network timeout | OP does not know whether RP processed it. | Event may be retried; RP must be idempotent. |
| Front-channel blocked | Browser fails to load iframe/logout URI. | Some RPs do not receive notifications. |
| Delayed event | RP receives logout after the user logged back in. | May delete the wrong new session if correlation is weak. |
| Stale cache or session replica | One node logged out, another node still holds old state. | Requests continue being accepted on unsynchronized nodes. |
| Access token still valid | RP session deleted, yet APIs still accept the token. | API access persists after logout. |
| Running background job | Worker obtained credentials before logout. | Tasks keep executing after the user logs out. |

Therefore, UI messages stating "logged out of all applications" should appear only when the system has evidence matching that commitment. If logout propagation relies on eventual consistency, define and communicate synchronization bounds rather than promising instant effect.

## 8. Handling Duplicate Events: Idempotency and Replay Protection

The OP may resend a Logout Token if it does not receive a timely response or is unsure whether the RP processed it successfully. The RP must process the same event multiple times without errors.

Idempotent design:

- Verify the Logout Token before modifying sessions.
- Store processed `jti` values per issuer/client in a store with an appropriate TTL.
- If `jti` was already processed, return a success response per endpoint semantics without repeating risky side effects.
- Destroying a session is idempotent: destroying an already-nonexistent session still counts as reaching the desired state.
- Update event state and session state within a transaction or equivalent consistency mechanism.
- Bound replay record retention to the event acceptance window and OP policy.

Never use an unverified `jti` as a trusted key before signature verification. Claims may be parsed in preparation, but record an event as valid only after all checks pass.

## 9. Retries, Timeouts, and Recovery When an RP Is Unavailable

The back-channel endpoint should respond quickly and not block on lengthy cleanup tasks. One design pattern is to verify the token, persist the logout event in a durable queue, update the session state to invalidate, and return an HTTP response once intake is safely recorded.

Operational principles:

1. Set explicit timeouts for connections and processing.
2. Limit request size and request rates per OP/client.
3. Verify tokens before enqueuing events.
4. Use durable queues or transactions to avoid losing events between intake and processing.
5. Retry with backoff and jitter on the sender side per OP contract; avoid infinite retries.
6. Support duplicate events and out-of-order handling.
7. Track received event counts, failed verifications, queue depth, processing time, and lingering sessions.
8. Provide internal replay/reconciliation mechanisms after incidents if the OP or platform offers status lookup capabilities.

Never return success before the event is durably recorded if the system relies on the response for OP retry decisions. Conversely, do not hold the HTTP request open to clear caches, send emails, or invoke multiple auxiliary services. Decouple access invalidation from non-essential post-processing.

## 10. Synchronizing Sessions Across Multiple Nodes of a Single RP

Even a single RP may run across multiple nodes or regions. If each node holds sessions in local memory, a logout event processed on node A may not stop node B from accepting old cookies/sessions.

Approaches:

- Use a shared session store or distributed session registry.
- Use session versions/revocation markers so nodes check fresh state.
- Broadcast invalidation events to caches/session replicas and enforce bounded TTLs for stale entries.
- On logout, invalidate the session ID server-side before deleting the browser cookie.
- Design failover so new nodes do not restore a session marked revoked from an old snapshot.
- Test multi-region setups, replica lag, partitions, and restarts.

Sticky sessions only route a browser to the same node; they do not guarantee logout across all devices, nodes, or APIs. If the system uses caching, enforce consistency policies and bound how long a node can rely on stale state.

## 11. Logout Propagation and Access Tokens

Logout events typically target RP login sessions. Issued access tokens may have independent lifecycles. If an API accepts JWTs and checks only signature, `iss`, `aud`, `exp`, and scope, the token may remain valid after the RP deletes the session.

Control options:

| Approach | Effect | Trade-off |
| --- | --- | --- |
| Short access token TTL | Reduces how long tokens remain usable after logout. | Clients must acquire new tokens more frequently. |
| Opaque token + introspection | API queries AS for token status. | Increases network calls and AS dependency; caching can add latency. |
| JWT + denylist/session version | API performs additional revocation state checks. | Requires state synchronization and managing revocation data. |
| Refresh token revocation | Prevents issuing new access tokens from revoked refresh tokens. | Does not necessarily invalidate already-issued access tokens. |
| Sender-constrained tokens | Reduces the chance stolen tokens are used from elsewhere. | Does not replace logout/session invalidation. |

Choose controls based on risk level and revocation-time objectives. For instance, administrative systems or sensitive data may require introspection or session versions for early invalidation; lower-risk APIs may accept short token TTLs with an assessed validity window.

## 12. Multi-Device and Multi-Session Logout for the Same User

A subject can have multiple sessions: personal laptop, phone, shared computer, and multiple browsers. Logging out one `sid` does not necessarily mean logging out all sessions of the subject. Conversely, logging out by `sub` can have broader scope than a single session.

Applications should distinguish actions:

- **Log out current device:** end local session and related SSO session if policy requires.
- **Log out a specific session:** use the corresponding session identifier to target the exact session.
- **Log out all devices:** request the OP or session management system to revoke all sessions per supported capabilities; RPs must process related notifications.
- **Revoke app permissions:** manage grants/tokens, not just deleting session cookies.

Device management UIs should accurately show activity timestamps, devices/sessions, and action scopes. Never promise "log out all devices" if only clearing the current local session.

## 13. Decoupling Logout from Background Tasks and Data Caches

After logout, a background task may still run because it was enqueued earlier or holds an access token. The system must define which operations must halt:

- Tasks accessing APIs on behalf of the user may need cancellation or re-checking session/token state prior to execution.
- Already-completed or approved tasks may need to proceed per business logic; logout does not necessarily roll back committed transactions.
- Client-side sensitive data caches must be cleared or locked when the local session ends.
- Signed download/export URLs may remain valid until expiry; use short TTLs or separate revocation mechanisms.
- Service-level workers not bound to a user must be governed by workload identity and separate policies, not user sessions.

Do not treat logout as an operation that erases all downloaded data or kills every running task. Distinguish new access rights, already-initiated tasks, and persisted data per retention policy.

## 14. Protecting the Back-Channel Logout Endpoint

The back-channel endpoint is an API receiving Logout Tokens from the OP. It must be secured like a public security endpoint with token verification:

- Accept requests only from configured issuers/OPs and verify the Logout Token signature.
- Use HTTPS, verify TLS, and restrict methods/content types per specification.
- Validate body size, rate-limit, and protect against DoS.
- Never trust `X-Forwarded-*` headers or source identifiers if proxies are not configured as trusted.
- Never log tokens, cookies, `Authorization` headers, or full bodies.
- Reject tokens with wrong issuer, audience, event, `iat`, `jti`, missing `sub`/`sid`, or containing `nonce`.
- Handle replay and duplicate events idempotently.
- Return appropriate error responses so the OP can retry per protocol; never leak internal details.

IP allowlists can serve as an additional layer if the OP publishes stable address ranges, though they never replace the Logout Token signature. A request from an allowed IP must still present a valid token.

## 15. Designing UX and Status Messaging

In multi-RP systems, logout may finish in stages. The UI should distinguish:

- Logged out of the current application.
- Requested the OP to end the SSO session.
- Related applications have received and processed the logout event (if the system can verify this).
- Some applications are offline or unconfirmed.
- API tokens may remain valid for a period per policy.

Never display "Logged out of all applications" solely because the OP redirected back to the RP. If the system does not track confirmations from other RPs, state only that the SSO logout request was sent or that the current app's session has ended.

For end users, messages should be concise and provide clear actions, such as asking them to close open windows or contact an administrator if another app still shows an old session. Never expose internal issuer details, session IDs, or Logout Tokens.

## 16. Example: Logging Out Across All Enterprise Applications

An employee is logged into `portal`, `expenses`, and `reports` via the same OP. Organization policy mandates that when the user selects "Log out of all applications", all related server-side sessions must be invalidated.

1. `portal` verifies the logout request is intentional and protected against CSRF.
2. `portal` invalidates its own local session, deletes cookies, and builds an RP-Initiated Logout request.
3. The OP terminates the SSO session and generates separate Logout Tokens for each RP registered for back-channel logout.
4. The OP sends Logout Tokens to `portal`, `expenses`, and `reports`.
5. Each RP verifies the signature, issuer, audience, `iat`, `jti`, event claim, and `sid`/`sub`.
6. Each RP records `jti` for anti-replay, locates matching sessions, and invalidates them in its shared session store.
7. If an RP is temporarily offline, the OP or integration system retries per policy. The RP handles duplicate events without new side effects.
8. APIs use introspection/session versions or short access token TTLs to restrict tokens remaining active after logout.
9. Monitoring tracks unconfirmed RPs, propagation times, and processing errors.
10. `portal` displays only the completion level backed by available evidence.

If the OP only supports front-channel logout, the system can use that mechanism while assessing browser/iframe/cookie limitations and avoiding absolute guarantees. For strict requirements, server-to-server mechanisms or supplemental session management are necessary.

## 17. Testing Distributed Logout

Tests must simulate not only happy paths, but also network failures and race conditions:

| Scenario | Expected Outcome |
| --- | --- |
| User logs out at one RP | That RP's local session is invalidated immediately. |
| OP sends valid Back-Channel Logout | RP invalidates the exact sessions per `sid`/`sub` and policy. |
| Logout Token has wrong signature/issuer/audience | Rejected; no session changes. |
| Logout Token missing event or containing `nonce` | Rejected per specification. |
| Logout Token missing both `sid` and `sub` | Rejected. |
| Same `jti` sent multiple times | Handled idempotently; no errors or out-of-scope session deletion. |
| Event arrives late after user logged back in | Does not wrongly delete the new session if the event targets an old `sid`. |
| RP offline when OP sends event | Retries/monitoring occur; RP processes upon recovery. |
| Browser blocks iframes or third-party cookies | Front-channel is not assumed successful; fallback per policy applies. |
| One session store node is stale | Nodes do not keep accepting revoked sessions past the allowed window. |
| JWT access token still unexpired | APIs enforce configured TTL/introspection/denylist/session-version rules. |
| Multiple devices for the same subject | Logging out one `sid` does not accidentally delete other sessions unless policy requires. |

Test race conditions between logout and new login, duplicate delivery, out-of-order events, database/queue outages, cache partitions, region failover, and backup restores. Measure the time from when the OP terminates the session until each RP and API actually rejects access.

## 18. Multi-Application Logout Implementation Checklist

- [ ] Clearly define scopes for local logout, SSO logout, logout propagation, and token revocation.
- [ ] Register exact front-channel/back-channel logout URIs for each RP.
- [ ] Choose front-channel, back-channel, or a combination based on reliability requirements and environment.
- [ ] For Back-Channel Logout, verify Logout Tokens completely per specification.
- [ ] Verify `iss`, `aud`, signature, `iat`, `jti`, `events`, `sub`/`sid`; reject `nonce`.
- [ ] Store `(issuer, sub, sid)` mapping with local sessions.
- [ ] Prefer invalidating exact `sid`; handle `sub`-based logout per agreed semantics and policy.
- [ ] Ensure duplicate events are handled idempotently and with replay protection.
- [ ] Configure timeouts, retries, durable queues, monitoring, and reconciliation for offline RPs.
- [ ] Synchronize invalidation across all nodes, regions, caches, and session replicas.
- [ ] Define propagation time targets and how status is communicated to users.
- [ ] Maintain separate policies for access tokens, refresh tokens, data caches, and background jobs.
- [ ] Do not rely on front-channel/iframes as the sole channel when server-side guarantees are required.
- [ ] Never log Logout Tokens, API tokens, or session secrets.
- [ ] Test duplicates, replays, delayed events, new logins, offline RPs, and still-valid tokens.

Multi-application logout is a distributed workflow, not a single cookie-deletion command. Front-channel helps the OP notify via browsers but is subject to browser and cookie policies; back-channel sends Logout Tokens directly to RPs yet requires verification, retries, and duplicate handling. When each RP accurately links `(iss, sub, sid)`, invalidates sessions across all nodes, and coordinates separately with token lifecycles, systems significantly reduce the risk of stale sessions remaining active after a user logs out.
