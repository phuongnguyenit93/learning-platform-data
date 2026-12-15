# Refresh Token Rotation, Reuse Limits, and Concurrency Bugs

Refresh tokens let clients request new tokens under an existing grant and session. When rotation or revoke-on-use is enabled, a successful refresh can change the credential the client must keep for the next call. This is a state transition, not an idempotent HTTP request that can be retried arbitrarily.

In systems with multiple tabs, parallel requests, or multiple replicas, failures often appear when two places use the same refresh token simultaneously, responses arrive out of order, or the server processed a request before the client lost connectivity. Raising reuse limits may make symptoms rarer, yet it does not replace proper state management.

This lesson explains rotation/reuse policies in Keycloak, common race conditions, and how to design a refresh pipeline with clear ownership, consistent updates, and safe recovery from indeterminate outcomes.

## 1. Three Things to Distinguish

| Concept | Meaning |
|---|---|
| Issuing a new refresh token | Response includes a new refresh credential |
| Revoking/disallowing reuse of the old token | Server stops accepting the old token per policy |
| Updating client state | Consumer replaces stored credentials with the right state for next time |

Do not assume all three happen automatically just because the response contains a `refresh_token` field.

A server might issue a new token while still accepting the old one per configuration. Conversely, when policy rejects old tokens, a client storing state improperly can lose refresh capability while still holding a non-expired access token.

Refresh tokens must be treated as opaque credentials. Clients should never decode internal structures to guess which token is newest or still accepted by the server.

## 2. Relevant Configurations in Keycloak

In the corresponding token/realm settings, Keycloak offers options such as Revoke Refresh Token and Refresh Token Max Reuse in supported versions. UI labels and locations may vary.

### Revoke Refresh Token

When enabled, refresh token usage and replacement issuance are governed by the corresponding revocation/reuse policy. Consumers must store the new token and understand how far the old token remains usable.

When disabled, removing the old token from client memory must not be treated as invalidating it on the server.

### Refresh Token Max Reuse

This setting limits the number of reuses tracked by Keycloak, not a number of minutes for a grace period.

Points to keep clear:

- A value of `0` does not disable refresh; it aims to allow no additional reuses beyond the first use under that mechanism.
- A higher value allows corresponding reuse under conditions enforced by the server.
- It is not a list of N arbitrary refresh tokens staying valid forever.
- Once usage advances to another token, earlier tokens may cease being accepted per tracking rules.
- Exact reuse behavior and consequences must be verified against your version, session type, and actual configuration.

Do not confuse Max Reuse with refresh token lifespan, secret rotation grace periods, or re-login counts.

### Do not assume revocation scope when reuse is detected

A reuse error may impact grant/client session state depending on deployment mechanics. Do not assume only that single request fails while all new tokens remain usable; nor assume every session for the user across the entire system is closed.

Verify the exact consequences: subsequent requests, new refresh tokens, client sessions, already issued access tokens, and other sessions.

## 3. Refresh Chain Model

Using notation:

```text
R0: initial refresh token
A0: access token currently in use

refresh with R0
    -> response contains A1 and R1

store R1 per contract
refresh next with R1
    -> response contains A2 and R2
```

This is an application explanatory model, not guaranteed field names or internal schema exposed by Keycloak.

```mermaid
flowchart LR
    S0[State 0: A0 and R0] -->|valid refresh| S1[State 1: A1 and R1]
    S1 -->|valid refresh| S2[State 2: A2 and R2]
    S0 -. reuse R0 .-> X[Allowed within limit or rejected per policy]
```

Clients should know which state they own and which version has been persisted. Never treat response arrival time as absolute proof of server-side progression order.

## 4. Race Condition One: Two Requests Use the Same Refresh Token

Suppose multiple API calls simultaneously notice A0 is about to expire:

```text
Request A reads R0
Request B reads R0
A sends refresh R0
B sends refresh R0
```

Under a no-reuse policy, one request can succeed while the other is rejected. This can be a client concurrency bug, not necessarily an expired user session.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant K as Keycloak
    A->>K: Refresh R0
    B->>K: Refresh R0
    K-->>A: Response A1, R1
    K-->>B: May be rejected per reuse policy
```

If Max Reuse is raised so both succeed under some conditions, the application may receive two responses with different refresh tokens. Another problem then arises: which response gets saved and which token will the server accept later.

Therefore, the goal should be coordinating so one refresh state has one active refresh operation by design, rather than relying on multiple reuses to paper over races.

## 5. Race Condition Two: Out-of-Order Responses

Example:

```text
A sends R0 -> server creates result RA
B also sends R0 -> server processes per policy and creates result RB if allowed
response B arrives first, client stores RB
response A arrives later, client overwrites with RA
```

The last record saved on the client is not guaranteed to match the latest state progressed on the server.

Never pick the "newest" token by:

- Lexicographical order of token strings.
- A timestamp claim parsed from the refresh token.
- Longer expiration.
- Whichever response arrived later.

None of these replace the rotation contract and can fail when timestamps collide or the server maintains independent state.

### How does compare-and-swap help?

A versioned credential record enables conditional updates:

```text
write result only if current version still matches the version the request read
```

This stops a stale response from overwriting already updated state in the application store.

However, compare-and-swap **does not automatically undo consequences at Keycloak** if two refresh requests were actually sent. The server may have advanced state on both requests. Combine preventing duplicate in-flight refreshes with atomic updates and recovery handling.

## 6. Race Condition Three: Timeouts and Crashes

A timeout can happen at several points:

| Point | What the client knows |
|---|---|
| Before request is sent and confirmed unsent | Server has not processed that request |
| After sending, before receiving response | Server may or may not have processed it |
| After receiving response, before durable save | New credential may have been issued without client persisting it |
| After durable save, before notifying waiters | New state is in store; waiters need to re-read |

An indeterminate case cannot be treated as "unprocessed" merely because the client saw a network error.

If the server replaced R0 with R1 while the response was lost, retrying R0 may fail. If policy allows limited reuse, one controlled retry may behave differently, yet it must be designed and verified against policy—never assumed as a universal recovery guarantee.

OAuth refresh does not provide a standard client-supplied `Idempotency-Key` forcing the server to replay the exact same response. Never assume a custom header makes the token endpoint an exactly-once transaction.

When a valid credential cannot be recovered, terminate refresh state and guide toward an appropriate re-authentication flow instead of using expired tokens or skipping verification.

## 7. Designing a Refresh Coordinator

The coordinator is the component responsible for owning and updating a credential state. It may reside inside an SPA's auth library or a backend, depending on architecture.

A conceptual algorithm:

```text
1. Read current credential record.
2. If access token remains sufficiently valid for the request, return appropriate token.
3. Acquire refresh ownership for that record.
4. Re-read state after acquiring ownership.
5. If another caller just finished refreshing, use the new state.
6. Send one refresh request using the right issuer/client/method.
7. Validate response and relevant protocol conditions.
8. Atomically store access token, refresh token, and metadata with new version.
9. Signal completion using state reference.
10. Release ownership and let waiters read the result.
```

Re-reading after acquiring ownership prevents a newly woken waiter from using a stale snapshot.

### What is the unit of coordination?

Do not lock solely by username or Client ID. One person can have multiple sessions/devices; one client serves many users.

Locks must tie to the credential record/grant/session managed by the application with clear understanding of corresponding server scope. Never use a raw refresh token as a lock key written to logs.

Two separate browser login tabs should not be assumed completely independent merely because they have separate JavaScript heaps. Inspect actual SSO/client session and token relationships in your deployment model.

## 8. Single-Flight Within a Process

For multiple requests in the same process, keep one active refresh task and let other requests await the same result.

Pseudocode:

```text
ensureAccessToken():
    state = readCurrentState()
    if state.accessToken is still valid:
        return state.accessToken

    if refreshTask exists:
        await refreshTask
        return readValidatedCurrentAccessToken()

    refreshTask = refreshAndCommitState()
    try:
        await refreshTask
        return readValidatedCurrentAccessToken()
    finally:
        clear refreshTask if still the same task
```

This pseudocode is not a production library. It does not handle multiple processes, crashes, session changes, or business API idempotency requirements.

Details to watch:

- Waiters re-read tokens after refresh rather than keeping stale A0.
- Canceling one waiting request should not accidentally cancel the shared task for all other requests unless intended.
- When a user logs out or switches accounts, stale refresh results must never write into the new session.
- Refresh errors must be shared cleanly rather than causing every waiter to fire its own retry.

## 9. Multiple Tabs and Multiple Replicas

### Multiple browser tabs

Tabs may have separate memory yet share a session or credentials. You need coordination suited to the environment and library in use.

You can designate one coordinator and notify other tabs of state changes. Avoid broadcasting raw refresh tokens more widely just to solve concurrency; signaling "state changed" and reading via a protected mechanism is typically an easier boundary to govern.

A flag in `localStorage` does not magically become an atomic, crash-safe lock preventing two tabs from acquiring ownership simultaneously. Understand the actual guarantees of the chosen mechanism.

### Multiple backend replicas

If tokens live in a shared store, in-memory single-flight within one instance is insufficient. You need cross-instance coordination, versioned writes, or a suitable state-ownership architecture.

An internal credential record might include:

```text
record_id
issuer
client_id
application_session_reference
generation
access_token and expiration
refresh_token
refresh/ownership state per design
```

This is an application storage model, not a mandatory Keycloak schema.

This store is a credential store; enforce access control and data protection accordingly. Never turn it into a public cache readable by every service.

### Leases and fencing are not magic

A distributed lock lease can expire while the request to Keycloak is still in flight. If another replica acquires the lock and fires a new request, the race persists.

Fencing/versioning prevents an old owner from overwriting the database, yet Keycloak does not understand the application's internal fencing tokens to undo an HTTP request that already arrived.

Design around call timeouts, ownership renewal, indeterminate states, and recovery behavior. Never claim end-to-end exactly-once semantics just because a distributed lock is used.

## 10. Persisting Refresh Results Consistently

A response may include a new access token, a new refresh token, and expiration metadata. Consumers must update state atomically.

Saving the new access token while leaving the old refresh token behind due to a failed second write lets the app work temporarily and fail on the next refresh.

Consider:

- Transactional persistence of the token pair and metadata.
- Version/generation of the credential record.
- Session/logout version so stale responses cannot resurrect terminated sessions.
- Validating the response against expected context and schema.
- Behavior when the response omits a new refresh token per server contract.

Do not delete the current credential merely because a new field is absent if the contract dictates retaining the existing one. Conversely, do not retain the old token when the server returned a replacement and policy requires using the new one.

If a refresh response includes an ID token, handle it per OIDC rules for refresh responses and your library's behavior. Do not mechanically apply every assumption from the initial login callback.

## 11. When Should Refresh Start?

Do not wait for every request to hit expiration errors and refresh en masse. Refresh proactively before the token lacks enough remaining time for expected requests, using a safety margin matched to latency and clock skew.

Across multiple replicas, use jitter or appropriate coordination to avoid requesting tokens simultaneously.

However, refreshing too early and too often increases load and state transitions. Calibrate using token lifetimes, user behavior, and API requirements.

### Do not refresh for every API error

Missing permissions or wrong audience errors are not cured by repeatedly refreshing the same grant.

APIs normally distinguish authentication from authorization errors via their response contracts. Clients must inspect specific error codes instead of treating every 401/403 as a refresh trigger.

When automatically retrying an API call after obtaining a new access token, consider action idempotency. Never blindly replay a create-order or state-mutating request just because a token refreshed without knowing how far the prior request progressed.

## 12. Trade-offs of Raising Max Reuse

Reuse limits can absorb some errors from duplicate requests or network conditions within server allowances. However, the same reuse allowance can also be exploited by anyone who captured a refresh token.

The server cannot tell from the token alone whether a reuse came from two legitimate tabs or a stolen credential.

Before raising it, determine:

```text
are errors genuinely caused by reuse?
how many refresh requests are running in parallel?
do consumers have single-flight and atomic updates yet?
which usage sequences does the actual policy permit?
how does the exposure window of a leaked credential change?
```

Never pick a large number just to make error charts drop. Likewise, do not assume `0` guarantees safety by itself if clients leak tokens or handle crashes improperly.

For offline tokens or refresh options in other flows, verify the separate policies that apply. Do not generalize from a single standard user refresh test to all contexts.

## 13. Distinguishing Reuse Errors from Other Errors

`invalid_grant` does not have a single cause. It may involve expiration, invalidated sessions, grant state, or other conditions alongside reuse.

| Symptom | Investigation direction |
|---|---|
| Errors appear when multiple API calls expire together | Inspect concurrent refresh and waiters |
| Errors after successful response yet stored state stayed old | Inspect atomic persistence and versioning |
| Only one replica fails | Credential/token cache and cross-instance coordination |
| Errors after rotating client secret | Client authentication; do not assume reuse |
| Errors after period of inactivity | Idle/max and session state |
| Errors after network timeout | Indeterminate outcome of prior request |
| Repeated errors after logout or account switch | Stale response writing into new session or uncleaned state |
| Errors from anomalous network/device | May require investigating credential compromise alongside other context |

Never raise permissions, disable rotation, or stretch sessions before identifying the error class. Those changes can hide symptoms and widen risk.

Different IP addresses can be a useful signal yet do not prove an attack alone; proxies, NAT, and user networks change. Investigations require multiple pieces of evidence.

## 14. Observability Without Leaking Refresh Tokens

You can log:

```text
internal credential record/session reference
generation before and after
refresh start/end timestamps
handling replica/owner
outcome, error category, and correlation reference
waiter count and active refresh count per design
rotation/reuse configuration version
```

Never log raw refresh tokens, access tokens, ID tokens, client secrets, or client assertions. Never dump token requests/responses into tracing when debug logging is enabled.

Keycloak events/logs can add context, yet verify what data is actually emitted per configuration. Never assume identical event schemas or revocation scopes across all versions.

Useful metrics include refresh success rate, grant errors by context, duplicate refreshes, indeterminate timeouts, and state-write failures. Those metrics separate concurrency bugs from lifetime/credential problems.

## 15. Verifying via Intentional Fault Injection

A test running serial refreshes once misses most failures in this domain. Use scenarios representing the real failure model.

| Scenario | What to observe |
|---|---|
| R0 used for the first time | Succeeds under valid grant |
| Reuse R0 with Max Reuse 0 | Rejection matches deployment policy |
| Reuse within another configured limit | Understand counts and conditions; do not mistake for grace duration |
| Use new token then retry old one | State-advancement rules and stale tokens |
| Two simultaneous refreshes | Coordinator prevents duplication or system handles outcome cleanly |
| Out-of-order responses | No stale writes or wrong conclusions about server state |
| Timeout after server may have processed | No infinite retries; clear recovery path |
| Crash after response before commit | Never assume new credential was saved |
| Crash after commit before notify | Waiters read current state |
| Lock lease expires while request runs | Understand fencing limits and lingering network effects |
| Logout during refresh | Response does not resurrect terminated session |
| Multiple tabs/replicas | Same credential chain coordinated within right scope |
| API permission-denied error | No refresh loop created |
| New refresh succeeds | Old access tokens still evaluated by their own lifecycle |

Never use production tokens to create race conditions breaking real user state. Use appropriate test accounts and environments, recording active policies so outcomes remain explainable.

## 16. Practical Scenario

A backend runs three replicas storing tokens in a shared database. When the access token nears expiration, each replica refreshes independently and saves its result. Rotation is enabled, and `invalid_grant` occasionally appears; operations plans to increase Max Reuse.

Investigation reveals all three replicas frequently read the same generation and send the same R0. A slow response can also overwrite a token already updated by another replica. This is a coordination and state-persistence bug, not merely too low a reuse limit.

The design needs refresh ownership tied to the exact credential record, re-reading after acquiring ownership, versioned token-pair updates, and lease/timeout handling matching the failure model. Max Reuse is chosen only after understanding those requirements and risks—never as a substitute.

The required proof is showing that a burst of parallel requests produces no unintended extra refreshes, stale responses never overwrite newer sessions, and indeterminate server-processing states have a safe recovery path.

Refresh token rotation works when server and client jointly manage a proper state machine. Reuse policies are one piece of that process; concurrency control, durable persistence, and fault recovery determine whether the system operates reliably while preserving security boundaries.