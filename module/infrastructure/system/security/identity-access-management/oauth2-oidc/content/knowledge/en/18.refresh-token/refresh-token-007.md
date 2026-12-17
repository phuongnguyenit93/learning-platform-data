# Concurrent Refresh Requests and Race Handling

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, then covers authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson addresses scenarios where multiple requests simultaneously attempt to refresh an access token using the same refresh token. This happens when multiple browser tabs, threads, workers, backend instances, or API requests concurrently detect that an access token is about to expire. If the authorization server enforces refresh-token rotation, each successful refresh can issue a new refresh token and invalidate the old one. Two requests using the old token concurrently can create a race, causing one request to succeed while the other is rejected or treated as token replay.

The goal is not merely avoiding technical errors. The client must ensure the new token is durably persisted, prevent stale requests from overwriting newer tokens, avoid replaying rotated refresh tokens, and provide a recovery path when the outcome of a token request is uncertain.

After this lesson, learners can:

- Describe refresh-token rotation and why old tokens must no longer be used after rotation.
- Identify races across requests, tabs, processes, instances, and regions.
- Design single-flight or serialization mechanisms scoped per session/token family.
- Atomically store new access tokens and refresh tokens with version control.
- Handle timeouts or lost responses after the authorization server may have rotated a token.
- Distinguish transient errors, `invalid_grant` errors, and refresh-token reuse signals.
- Design safe retries, re-authentication, logging, and concurrency tests.

The scope is general protocol and security architecture applicable to web apps, BFFs, SPAs, mobile/native apps, and services. It does not depend on Java, Spring Security, or any specific framework.

## 2. Refresh Tokens and Refresh-Token Rotation

A refresh token is a credential issued by an authorization server to a client to request a new access token when the current access token expires or is no longer suitable. Refresh tokens typically have a longer lifecycle than access tokens and must be protected as high-value credentials.

A typical refresh request:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    grant_type=refresh_token
    &refresh_token=CURRENT_REFRESH_TOKEN
    &client_id=registered-client

For confidential clients, the request must also authenticate the client using its registered method. Public clients must comply with authorization server requirements and refresh token protections applicable to public clients.

### 2.1. How Does Rotation Work?

With refresh-token rotation, the authorization server issues a new refresh token after the current refresh token is successfully used. The old token is invalidated or no longer accepted per server policy.

Simple chain:

    RT-1 --successful refresh--> AT-2 + RT-2
    RT-1 --no longer valid-----> rejected
    RT-2 --successful refresh--> AT-3 + RT-3

The server may track a group of related tokens as a token family. If an old rotated refresh token reappears, the server may treat it as a sign of token theft and revoke the token family or associated session. Exact handling depends on implementation and policy, but clients must treat refresh-token reuse as a serious security event.

Not every authorization server implements rotation identically. Some servers use sender-constrained refresh tokens, short grace periods, or custom policies. Clients must follow the authorization server's metadata and contract; never assume old tokens remain accepted or that a tolerance window always exists.

### 2.2. Why Does Rotation Make Races Dangerous?

Suppose two requests A and B both read RT-1 from storage:

1. A sends RT-1 to the token endpoint.
2. B also sends RT-1 almost simultaneously.
3. The authorization server processes A first, issues AT-2 + RT-2, and invalidates RT-1.
4. B reaches the server next with the stale RT-1.
5. B is rejected; if the server has reuse detection, reusing RT-1 can cause the token family to be revoked.

The outcome can be that the user is signed out, the newly received token is invalidated, or consecutive API requests fail. On some systems, a race not only causes an availability outage, it also triggers anti-theft countermeasures.

## 3. Where Races Can Occur

| Concurrency Source | Example | Risk |
|---|---|---|
| Multiple requests in one tab | Multiple API calls receive 401 simultaneously due to expired access token | Each request triggers its own refresh using the same RT |
| Multiple browser tabs | Tab A and Tab B both have the app open | Both tabs hold copies of the old token |
| Multiple threads in one process | Multiple background tasks check expiry concurrently | Multiple threads pass the refresh-needed check together |
| Multiple BFF/backend instances | Load balancer routes requests to instance A and instance B | An in-memory lock on one instance does not protect the other |
| Multiple workers or jobs | Scheduler runs duplicate or retried jobs | Two workers use the same session/service credential simultaneously |
| Multiple regions | Two regions read replicas with stale token state | Replication lag causes both to refresh simultaneously |
| Mobile app resumption | App resumes while an older request is still in flight | New refresh and in-flight request use the same token |

Races can happen even when every individual component's code is correct. Whenever token state is shared, synchronization must occur at that exact sharing boundary.

## 4. Principle: One Active Refresh per Token State

The key rule is **never allow multiple concurrent requests to use the same refresh token**. For each session/token family, the client needs a single refresh flow at any point in time.

Single-flight pattern:

1. The first request detecting that the access token is about to expire becomes the refresh leader.
2. Other requests do not send the refresh token; they await the leader's result or wait for the token state to update.
3. The leader sends exactly one token request.
4. Upon receiving a successful response, the leader persists the new access token and refresh token.
5. After the new state is durably persisted, the leader notifies waiting requests.
6. Waiting requests re-read the latest token state and proceed.

Single-flight must be scoped appropriately by session, client, audience, and token family. Never use one global lock for all users, as that creates a bottleneck and blocks unrelated sessions.

### 4.1. In-Process Example

A single process can hold a shared promise/future or refresh task per token record. When multiple requests call the access-token retrieval function:

- If the token still has sufficient lifetime remaining, return the current token.
- If the token is expiring soon and no refresh is running, create one refresh task.
- If a refresh is already running, other requests await the same task.
- When the task finishes, all requests read the same new result.
- If the task fails, all requests receive the same error status; do not spawn a wave of retries using the old token.

This provides intra-process synchronization. It is insufficient when multiple instances or multiple tabs share one token state.

## 5. Coordinating Across Multiple Browser Tabs

Multiple tabs can hold copies of sign-in state. If each tab refreshes independently, rotation can cause the second tab to use a stale refresh token.

Design approaches:

- Use a BFF to refresh tokens server-side; the browser only holds an application session cookie.
- Use cross-tab coordination such as the Web Locks API or BroadcastChannel so only one tab performs the refresh.
- After refreshing, notify other tabs that token state changed; other tabs must read the new state from appropriate storage.
- Maintain a version/generation on token state so stale tabs cannot overwrite newer state.
- If reliable synchronization is not possible, prompt the tab to re-run authentication rather than repeatedly retrying the old refresh token.

Never send raw refresh tokens over broadcast messages, URLs, or logs. If multiple tabs need tokens, consider having a BFF keep tokens server-side. Sharing tokens in the browser increases XSS attack surface and demands complex synchronization.

A tab may freeze or lose connectivity after a leader succeeds. When the tab resumes, it must check the latest version instead of using a previously cached refresh token.

## 6. Coordinating Across Multiple Backend Instances

In-memory locks only protect threads within the same process. When a load balancer routes a request to another instance, that instance has no knowledge of the lock. Distributed systems require a shared coordination mechanism.

### 6.1. Distributed Lock

A distributed lock can be scoped per session/token record:

1. Instance A acquires the lock for the token record.
2. A re-reads the latest token state from storage after acquiring the lock.
3. If the token still needs refreshing, A calls the token endpoint.
4. A writes the new token response to the store.
5. A releases the lock.
6. Instance B acquires the lock next, re-reads the store, sees the token is already updated, and skips refreshing again.

Locks need owner identity, an expiration/lease, a renewal mechanism, and safe release. An instance must never release a lock owned by another instance.

### 6.2. Lease Expiration and Stale Writers

A token endpoint request can take longer than expected. If the lease expires while A is still calling the server, B may acquire the lock and send the same refresh token. A might later receive a delayed response and overwrite the newer token state.

To mitigate this risk:

- Choose a lease duration aligned with token endpoint timeouts.
- Renew the lease while the request is still actively processing.
- Use fencing tokens or monotonically increasing versions to detect stale writers.
- Use compare-and-swap (CAS) when committing token state.
- If CAS fails, do not overwrite newer data; re-read current state and handle according to the persisted outcome.

Fencing tokens protect the data store from stale writers, but do not by themselves prevent the authorization server from receiving two concurrent refresh requests. Therefore, serialize before calling the token endpoint rather than relying solely on write-time checks.

### 6.3. Locks Do Not Replace Atomic Persistence

Even with a single refresh leader, a server can crash after receiving the token response but before saving the new token. Thus, updating token state must be durable and versioned.

Save the access token, new refresh token, expiry, scope/resource, and version as one atomic update unit. Never write the new access token first while leaving the old refresh token behind if the server already rotated; an inconsistent token pair can prevent the session from ever refreshing again.

## 7. Atomic Persistence of New Tokens

A conceptual token record:

    token_record:
      session_id
      client_id
      audience
      scope
      access_token_encrypted
      refresh_token_encrypted
      access_expires_at
      token_version
      refresh_state
      updated_at

On a successful refresh, update all related fields in the same transaction or CAS operation:

    UPDATE token_record
       SET access_token = NEW_ACCESS_TOKEN,
           refresh_token = NEW_REFRESH_TOKEN,
           access_expires_at = NEW_EXPIRY,
           token_version = token_version + 1,
           refresh_state = 'READY'
     WHERE session_id = SESSION
       AND token_version = EXPECTED_VERSION

If the update matches no version, another writer changed the token state. The current writer must not overwrite it; it must re-read the record and evaluate the result.

Refresh tokens and access tokens must be encrypted at rest when required by the threat model; encryption keys must be managed separately. Never log tokens, put them in metric labels, or store them in URLs. Restrict token store read access strictly to components that require it.

## 8. Refresh State Machine

Managing refreshes with explicit states avoids having multiple requests infer state merely from whether a token is valid or expired.

| State | Meaning | Action |
|---|---|---|
| READY | Token record is consistent and usable | Return access token if still valid |
| REFRESH_NEEDED | Access token is expiring soon or no longer suitable | One request claims refresh leadership |
| REFRESHING | A refresh transaction is currently in flight | Other requests wait or read the result afterward |
| COMMITTING | Received new response, persisting atomically | Do not release new token state to callers until commit succeeds |
| UNCERTAIN | Unknown whether the authorization server processed the refresh | Do not blindly replay the old refresh token |
| REAUTH_REQUIRED | Refresh token expired, revoked, or unrecoverable safely | Clear token state and require re-login |
| REVOKED | Session/token family has been revoked | Deny usage and terminate associated session |

State transitions must be conditional and versioned so stale requests cannot move a record from REVOKED back to READY.

## 9. Races Caused by Simultaneous Access Token Expiration

Suppose an access token expires at 10:00. Many requests arrive at 10:00:00 and all receive token-expired errors. If each request refreshes on its own, the system creates a burst of requests against the token endpoint.

Better design:

- Use `access_expires_at` and clock skew allowance to refresh ahead of expiration.
- Choose a reasonable refresh threshold, avoiding refreshing too early or too close to expiry.
- Use single-flight to coalesce requests waiting on a single refresh.
- After refreshing, only retry the initial request when appropriate.
- Never retry infinitely if the resource server continues returning 401/invalid_token.

Refreshing ahead by a buffer reduces failures from clock skew and network transit time. Base the buffer on actual latency and token policy rather than one static constant across all systems.

Do not refresh on every request just because an access token has little lifetime left. Cache token state and define clear thresholds to avoid unnecessary load on the authorization server.

## 10. Races Between Refresh and API Requests

An API request may still be using the old access token when a refresh starts. This is not necessarily an error: the old access token may remain valid until `exp` or until revoked.

Scenarios:

- API request sent before refresh and completes after refresh: acceptable if the token was still valid.
- API request gets 401 due to expired token: can await the in-flight refresh and retry once with the new access token.
- API request gets 403 due to missing scope or insufficient permissions: do not refresh merely trying to bypass an authorization error.
- API request times out: do not automatically conclude the access token expired; handle timeout per the API's retry policy.

Only refresh when errors indicate an invalid/expired token or when the token is nearing expiration by time. Do not treat refreshing as a catch-all remedy for every 401, 403, or network error.

When retrying API requests, account for idempotency. For operations like creating payments, transferring funds, or placing orders, retrying could execute the action twice. Use idempotency keys and design retries per the API contract; refresh tokens do not solve duplicate business operations.

## 11. Timeouts or Lost Responses After Refresh

This is the hardest scenario. The client sends RT-1, the authorization server may have processed it and rotated to RT-2, yet the response is lost due to timeout, dropped connection, or process crash.

The client cannot be sure whether:

- The server never received the request.
- The server received it but did not process it yet.
- The server rotated the token and the response was lost.
- The server returned the response but the client failed to save it.

If the client immediately resends RT-1, the server may treat it as reuse of an old refresh token and revoke the token family. No blind retry can guarantee safety when the client does not know the server-side outcome.

### 11.1. Handling the UNCERTAIN State

When the outcome is unknown:

1. Mark the token record UNCERTAIN and block other requests from using the old refresh token.
2. Do not overwrite token state with stale cached data.
3. Check whether a new response was already persisted by another worker.
4. If the authorization server provides a documented status/recovery mechanism, use that exact mechanism.
5. If no safe way exists to determine the outcome, require user re-authentication when the session cannot proceed.
6. Log an audit event containing no tokens.

Never assume a timeout means the request failed. Never loop RT-1 indefinitely.

### 11.2. Persist Response Before Signaling Success

Upon receiving a token response:

- Validate the response against the token endpoint contract.
- Write the access token, new refresh token, and expiry to the token store atomically.
- Only after commit succeeds, mark READY and return the result to waiting requests.
- If commit fails, remain in UNCERTAIN; do not distribute the new access token to callers if token state cannot be managed consistently.

This reduces the risk of a process handing out a new access token to requests while losing the new refresh token during a crash or storage write failure.

## 12. Handling `invalid_grant` and Refresh-Token Reuse

The token endpoint may return `invalid_grant` when a refresh token is expired, revoked, invalid, already used, or does not belong to the current client/grant. Exact meaning must be interpreted per server policy and operational logs.

Upon receiving `invalid_grant`:

- Stop resending the same refresh token.
- Mark the token record as requiring re-authentication or revoked based on investigation.
- Delete the old token from cache/storage per secure procedures.
- Terminate or require re-authentication of the application session appropriately.
- Notify the user in a manner that does not disclose internal details.
- Record the event to detect reuse or credential compromise.

If the authorization server has reuse detection and has revoked the token family, the client must discard all old refresh tokens belonging to that family. Never restore from backups or stale replicas; doing so can replay invalidated credentials.

Not every `invalid_grant` proves an attacker is involved. Tokens can naturally expire, users can revoke consent, or administrators can revoke sessions. However, clients should fail closed and emit telemetry to distinguish causes if the server provides safe metadata.

## 13. Retry Policy

Retrying token requests requires greater caution than retrying ordinary read requests because refresh tokens may be single-use credentials.

| Outcome | Recommended Handling |
|---|---|
| Success with complete response | Atomically commit new token set, then wake waiting requests |
| invalid_grant | Do not retry same refresh token; transition to REAUTH_REQUIRED or investigate reuse |
| invalid_client | Stop refreshing; inspect client authentication/registration, do not fast-loop |
| invalid_scope or invalid_request | Stop and fix config/request; unchanged retries will not help |
| 429 or server error with explicit response | Respect `Retry-After` and authorization server policy; only retry when known request did not consume token or server provides safe semantics |
| Network timeout, connection reset, lost response | Mark UNCERTAIN; do not automatically resend old refresh token without a guaranteed recovery mechanism |
| Failure persisting token response | Keep UNCERTAIN, do not overwrite old state; recover via safe mechanism or require re-authentication |

Exponential backoff and jitter prevent many clients from retrying simultaneously, but do not solve single-use token hazards. Apply backoff only after confirming retries are safe under the server contract.

Never retry infinitely. Bound retry counts, total duration, and queued waiting requests; once thresholds are exceeded, move the session to re-authentication required.

## 14. Browsers, SPAs, and BFFs

### 14.1. BFF

A BFF is typically well suited for managing refresh tokens because tokens stay server-side. A BFF can:

- Store tokens per session in a protected store.
- Use distributed locks or transactions to serialize refreshes across instances.
- Update token sets using CAS/versioning.
- Keep the browser holding only HttpOnly, Secure, and appropriate SameSite session cookies.
- Never send refresh tokens down to JavaScript.

Session cookies still require CSRF defenses. The BFF must verify the exact session before accessing token records and prevent one user from using another session's tokens.

### 14.2. SPAs Holding Tokens in the Browser

If an SPA holds refresh tokens directly, multiple tabs can share one token state. Cross-tab coordination and version synchronization are required. However, sharing refresh tokens via localStorage or broadcast channels increases attack surface and does not eliminate XSS risks.

If single-flight refreshing and synchronized token state cannot be guaranteed, consider a BFF. For public clients, the authorization server may enforce refresh-token rotation or sender-constrained refresh tokens per current policy. Clients must adhere to that policy.

Do not treat Web Locks API, BroadcastChannel, or local storage locks as absolute security boundaries. Tabs can crash, browsers can suspend processes, and different devices cannot share locks.

## 15. Mobile/Native and Desktop Applications

Native apps can be paused, terminated, or resumed from the background while a refresh request is in flight. When the app resumes:

- Read the latest token state from secure storage.
- Check the version and refresh transaction status.
- Never use a refresh token cached in memory prior to app suspension.
- If the state is UNCERTAIN, do not retry the old token unless the server provides an explicit recovery protocol.
- Handle re-login if the token family was revoked or cannot be recovered.

If an app uses multiple processes or extensions sharing credentials, use a token broker or multi-process synchronization mechanism. In-memory locks in one process do not protect another process.

Secure storage protects tokens at rest on the device, but does not solve races by itself and does not block malware running with app permissions from using tokens. Manage component lifecycles and access permissions carefully.

## 16. Multi-Region and Replication

In multi-region architectures, replication lag can cause two regions to read the same old refresh token. If each region uses its own distributed lock, two refresh requests can still execute in parallel.

Mitigations:

- Designate a single authority/leader for a token record or use a data store with appropriate consistency.
- Lock by token family/session globally, not just within one region.
- Use monotonically increasing versions and CAS to block stale writes.
- Avoid reading token state from eventually consistent replicas immediately before refreshing.
- If failover loses new token state, never blindly restore an old refresh token.
- Transition the session to UNCERTAIN/REAUTH_REQUIRED when the latest state cannot be proven.

Availability must not be traded for replaying rotated credentials. With refresh-token rotation, failover designs must account for token state consistency and potential lost responses.

## 17. Refresh Coordination Pseudocode

The following pseudocode illustrates general logic, independent of any framework:

    function getUsableAccessToken(sessionId):
        record = tokenStore.read(sessionId)

        if record.state == "REVOKED":
            return REAUTH_REQUIRED

        if record.state == "UNCERTAIN":
            return recoverOrRequireReauth(record)

        if record.accessTokenIsUsableWithSafetyWindow():
            return record.accessToken

        with distributedSingleFlightLock(sessionId):
            latest = tokenStore.read(sessionId)

            if latest.state == "REVOKED":
                return REAUTH_REQUIRED

            if latest.state == "UNCERTAIN":
                return recoverOrRequireReauth(latest)

            if latest.accessTokenIsUsableWithSafetyWindow():
                return latest.accessToken

            markRefreshing(latest.version)

            try:
                response = authorizationServer.refresh(
                    latest.refreshToken
                )
            catch outcomeUnknown:
                tokenStore.compareAndSetState(
                    sessionId,
                    latest.version,
                    "UNCERTAIN"
                )
                return RECOVERY_REQUIRED

            if response.isInvalidGrant():
                markReauthRequiredIfVersionMatches(
                    sessionId,
                    latest.version
                )
                return REAUTH_REQUIRED

            if response.isSuccess():
                committed = tokenStore.atomicCompareAndSet(
                    sessionId,
                    expectedVersion = latest.version,
                    newAccessToken = response.accessToken,
                    newRefreshToken = response.refreshToken,
                    newExpiry = response.expiresAt,
                    newState = "READY"
                )

                if not committed:
                    return tokenStore.readLatestAccessToken(sessionId)

                return response.accessToken

            return classifyAndHandle(response)

This pseudocode must be augmented with timeouts, lease renewal, fencing/versioning, handling responses lacking a refresh token per server policy, and concrete error classification. Essential invariants are re-reading state after acquiring the lock, running only one refresh for that token state, committing atomically, and never overwriting a newer version.

## 18. Observability and Auditing

Refresh flows need enough telemetry to analyze races without leaking credentials.

Log:

- Pseudonymized session/token record reference.
- Client/workload and audience.
- Before/after token version, never the token value.
- Refresh start/end timestamps.
- Executing instance/region.
- Outcome: success, invalid_grant, timeout, uncertain, CAS conflict, or reauth required.
- Number of waiting requests and refreshes coalesced by single-flight.
- Rate of reuse detection or refresh-token family revocations if reported by the server.

Never log:

- Raw refresh tokens or access tokens.
- Client secrets, private keys, or client assertions.
- Authorization codes or PKCE verifiers.
- Raw session cookies or raw session identifiers.

Logs should include a correlation ID linking requests within the same refresh transaction. Correlation IDs must never act as credentials or contain tokens.

## 19. Testing Races and Failure Modes

Testing must verify not only a single successful refresh, but also concurrent requests and mid-flow failures.

| Scenario | Expected Outcome |
|---|---|
| 20 requests simultaneously detect token expiry in one process | Only one refresh request is sent; other requests use the new result |
| Two tabs refresh the same session concurrently | One leader executes; the other reads the new version or waits |
| Two backend instances receive requests simultaneously | Distributed coordination allows only one refresh |
| Leader crashes before sending token request | Lock releases/lease expires; another worker reads state and proceeds safely |
| Leader crashes after authorization server rotates token but before saving response | Token record becomes UNCERTAIN; old RT is not blindly replayed |
| Successful response but CAS version mismatch | Newer token state is not overwritten; state is re-read |
| Two requests send the same refresh token and server detects reuse | Session/token family is handled per policy; client transitions to re-authentication |
| Access token returns 403 due to missing scope | Do not repeatedly refresh; return authorization error |
| Resource API timeout | Do not refresh by default; apply API retry policy |
| Refresh token revoked by admin | Client stops refreshing and requires re-authentication |
| Region failover reads stale replica | Stale refresh token is not sent; authority/version is checked |

Use a fake authorization server or test environment with rotation and reuse detection to induce controlled races. Never test using production tokens or by logging real tokens.

## 20. Implementation Checklist

- [ ] One refresh leader per session/token family at all times.
- [ ] Single-flight covers the full token-state sharing boundary.
- [ ] Multi-instance deployments use shared coordination, not solely in-memory locks.
- [ ] After acquiring the lock, always re-read the latest token record.
- [ ] New access tokens and refresh tokens are persisted atomically.
- [ ] Token records have a version/generation; stale writers cannot overwrite newer state.
- [ ] Locks have leases/renewal and proper owner/fencing handling.
- [ ] Timeouts or lost responses are marked UNCERTAIN when server-side outcomes are unknown.
- [ ] Old refresh tokens are never blindly replayed after timeouts.
- [ ] `invalid_grant` does not trigger infinite retries.
- [ ] Reuse detection is treated as a security event and can require re-authentication.
- [ ] API requests awaiting refresh are retried with bounds and idempotency awareness.
- [ ] 401, 403, and network errors are classified; do not refresh on every error.
- [ ] Browser tabs/mobile processes synchronize token versions or use a BFF.
- [ ] Multi-region setups do not read stale token state from eventually consistent replicas before refreshing.
- [ ] Token stores are protected; logs contain no tokens or session credentials.
- [ ] Telemetry tracks refresh success, races, CAS conflicts, timeouts, and `invalid_grant`.
- [ ] Tests cover concurrency, crashes, lost responses, reuse, and failover.

## 21. Practice Exercises

1. Two requests both read RT-1. Request A succeeds and receives RT-2; request B sends RT-1 next. Describe the possible outcomes when the authorization server enables reuse detection.
2. A backend has three instances and each uses an in-memory mutex. Explain why this mutex does not prevent system-wide races.
3. Design a versioned token record and describe the CAS operation when saving a new access token/refresh token.
4. The authorization server rotated RT-1 to RT-2, but the response was lost. Why could resending RT-1 cause the token family to be revoked? Which state should the client transition into?
5. An API request returns 403 due to missing scope. Explain why refreshing the token will not resolve this error.
6. Two browser tabs refresh concurrently. Propose a coordination approach and note the limitations of BroadcastChannel or Web Locks.
7. A region failover reads a replica containing a stale RT. Design a way to prevent the stale refresh token from being sent.
8. Write a test matrix covering leader crashes before the request, after the request, and after receiving the response but before committing.

## 22. Key Terminology

| Term | Meaning |
|---|---|
| Refresh token | Credential used to request a new access token |
| Refresh-token rotation | Issuing a new refresh token and invalidating/rejecting the old token per policy |
| Token family | Group of refresh tokens related across rotations |
| Reuse detection | Detecting when an old refresh token is used again |
| Race condition | Outcome depending on the execution order of concurrent operations |
| Single-flight | Coalescing multiple concurrent requests into one in-flight operation |
| Distributed lock | Lock coordinating across multiple processes/instances |
| Lease | Right to hold a lock for a bounded period |
| Fencing token | Monotonically increasing value rejecting operations from stale lock holders |
| Compare-and-swap (CAS) | Updating only when the current version/state matches the expected condition |
| Stale writer | Component writing data based on outdated state |
| UNCERTAIN | State where the client does not know whether the authorization server processed the refresh |
| invalid_grant | Token endpoint error indicating the grant/refresh token is invalid per policy |
| Re-authentication | Requiring the user to authenticate again to restore a session |
| Idempotency key | Key enabling an API to recognize and avoid repeating a business operation |

When an authorization server rotates refresh tokens, the client must treat token state as a shared resource requiring coordination. One refresh per token family, atomic token-set updates, versioning/CAS against stale writers, and an UNCERTAIN state on lost responses are critical safeguards. When the new token cannot be safely determined, requiring re-authentication is preferable to replaying an old refresh token and risking reuse detection.
