# Refresh Token Rotation and Concurrent Request Handling

In OAuth 2.0/OpenID Connect (OIDC) applications, multiple requests can simultaneously notice that an access token is about to expire and trigger a refresh. If those requests share one refresh token, they may send the same credential to the token endpoint nearly simultaneously. With refresh token rotation, the authorization server can issue a new refresh token and invalidate the old one. A request arriving later may use the already-consumed old token, causing an `invalid_grant` error, triggering reuse detection, or revoking the entire token family depending on provider policy.

This practice builds and verifies a safe refresh workflow: only one refresh operation executes per grant/session at a time; new tokens are persisted atomically before other requests use them; stale responses cannot overwrite newer state; and timeouts do not cause the client to blindly resend a refresh token that may already have been consumed.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. Learners practice the access token/refresh token lifecycle, rotation, concurrency synchronization, error handling, and revocation in web or service applications. The knowledge applies across platforms and does not depend on Java, Spring, or Spring Security.

## Practice Objectives

After this practice, learners can:

1. Describe the states of an access token, refresh token, and grant.
2. Reproduce a race condition when two requests refresh the same token concurrently.
3. Implement single-flight or per-grant/session locking to serialize refreshes.
4. Persist the new refresh token and version atomically.
5. Prevent stale responses from overwriting newer tokens or resurrecting a logged-out session.
6. Handle timeouts after the token endpoint may have already consumed the refresh token.
7. Distinguish expired-token errors from insufficient-scope and revoked-grant errors.
8. Test rotation, reuse detection, retries, logout, and multi-instance backends.

## Context and Requirements

An order management application uses the Authorization Code Flow to log users in. The backend holds the refresh token in a protected store and uses the access token to call the Orders API. The practice environment's authorization server supports refresh token rotation: each successful refresh issues a new refresh token and invalidates the previous refresh token. The provider may detect reuse of an old token and respond according to its own policy.

Assume the initial state of a grant:

~~~text
grant_id: grant-demo-42
subject: user-demo-17
client_id: orders-portal-test
audience: orders-api-test
access_token: AT-1
access_token_expires_at: 12:00:00 UTC
refresh_token: RT-1
token_version: 7
status: ACTIVE
~~~

The values `AT-1` and `RT-1` are simulated labels only, not real tokens. In real systems, never place tokens in logs or reports.

When the access token expires, two requests `R-A` and `R-B` arrive nearly simultaneously. Both read the expired access token and both attempt to use `RT-1`. Without synchronization, one request may receive `AT-2`/`RT-2`, while the other proceeds to send `RT-1`.

### Lab Scope

- One test client and one test grant.
- A sandbox token endpoint or mock authorization server with deterministic rotation behavior.
- One test Orders API validating access tokens.
- One token store capable of atomic updates.
- Two or more request workers able to run concurrently.
- A mechanism to control request/response ordering to reproduce the race.

Do not use production accounts, client secrets, refresh tokens, or data. Do not test reuse detection against a real user grant.

## Target Architecture

~~~mermaid
sequenceDiagram
    participant A as Request R-A
    participant B as Request R-B
    participant M as Refresh coordinator
    participant S as Token store
    participant AS as Authorization server
    A->>S: Read token/version
    B->>S: Read token/version
    A->>M: Need refresh for grant G
    B->>M: Need refresh for grant G
    M->>M: Only one refresh running for G
    M->>S: Re-read current state
    M->>AS: Send RT-1
    AS-->>M: AT-2, RT-2
    M->>S: CAS version 7 -> 8, store AT-2/RT-2
    S-->>M: Commit succeeded
    M-->>A: Return token state version 8
    M-->>B: Return same token state version 8
~~~

A critical point is that the coordinator must be shared across all requests that could share the refresh token. If the backend has multiple instances, an in-memory lock inside one instance is insufficient; other instances can still refresh the same grant concurrently.

## Part 1 — Define the Token State Machine

Before implementing, define the states of the token store. A simple model:

| State | Meaning | Behavior for Requests Needing a Token |
|---|---|---|
| `ACTIVE` | Current token state is usable; access token may be valid or near expiration | Use access token if sufficient time remains; otherwise start refresh |
| `REFRESHING` | A request is currently refreshing the grant | Wait for result or use old access token if still valid per policy |
| `REAUTH_REQUIRED` | Grant revoked, refresh token no longer valid, or state cannot be safely recovered | Do not retry old refresh token; require re-authentication/re-authorization |
| `REVOKED` | Session/grant was explicitly revoked | Reject requests needing credentials from this grant |

A token store record should contain at least:

~~~text
grant_id
subject_reference
client_id
audience/resource
encrypted_access_token
access_token_expires_at
encrypted_refresh_token
token_version
status
updated_at
~~~

`subject_reference` is an internal identifier or controlled pseudonymized value. Tokens must be encrypted at rest, and access to the token store must be restricted to workloads that need it. Do not log full records.

### Exercises

- Draw the state machine for `ACTIVE`, `REFRESHING`, `REAUTH_REQUIRED`, and `REVOKED`.
- Identify which state transitions require an atomic transaction.
- Define what waiting requests receive when refresh succeeds, is revoked, or times out.
- Specify how to prevent a stale refresh response from overwriting a newer token state.

**Passing criterion:** every state has deterministic behavior; there is no automatic branch returning to `ACTIVE` using an old refresh token when the outcome of the prior refresh is unknown.

## Part 2 — Reproduce the Race Condition Without Synchronization

Create a test harness able to hold token endpoint responses to control ordering. No specific framework is required; a mock server, fake token endpoint, or controlled sandbox may be used.

### Scenario A: Two Requests Use the Same Refresh Token

1. Initialize grant G with an expired access token and refresh token `RT-1`.
2. Let `R-A` and `R-B` both read token state version 7.
3. Use a barrier so both reach the refresh step before either receives a response.
4. Have both send `RT-1` to the token endpoint.
5. Configure the token endpoint to succeed for the first request with `AT-2`/`RT-2` and reject reuse of `RT-1`.
6. Record the outcome of both requests and the grant state.

### Observations to Record

| Observation | Expected Result Without Synchronization |
|---|---|
| Number of times token endpoint receives `RT-1` | Can be 2 |
| One refresh request | May succeed |
| The other refresh request | May receive `invalid_grant` or result per provider policy |
| Token store | Risk of late response overwriting newer state |
| Grant/token family | May be revoked if provider detects reuse |

Exact behavior depends on the authorization server. Do not assume every provider revokes the token family upon detecting reuse; record the actual behavior observed in your sandbox and configuration.

### Exercises

- Run the scenario multiple times with varying response delays.
- Reverse response ordering.
- Add a case where `R-A` receives a successful response but crashes before saving `RT-2`.
- Record token endpoint call count, token store version, and grant status.

**Passing criterion:** reproduce at least one execution schedule where two requests send the same `RT-1` or an old response corrupts the token store. Save the event ordering using simulated request IDs, without logging real tokens.

## Part 3 — Implement Per-Grant Single-Flight

Single-flight ensures multiple requests needing the same refresh outcome wait on one in-flight operation rather than independently calling the token endpoint.

Locks must be keyed by grant/session/token family—never lock the entire application. Different grants must be able to refresh independently.

Pseudocode:

~~~text
get_valid_access_token(grant_id):
    state = token_store.read(grant_id)

    if state.status != ACTIVE:
        reject_or_require_reauthentication()

    if access_token_has_sufficient_lifetime(state):
        return state.access_token

    return single_flight.run(key=grant_id, task=refresh_once)

refresh_once(grant_id):
    state = token_store.read(grant_id)  # re-read after acquiring lock

    if state.status != ACTIVE:
        reject_or_require_reauthentication()

    if access_token_has_sufficient_lifetime(state):
        return state.access_token

    response = token_endpoint.refresh(state.refresh_token)
    persist_rotated_tokens_atomically(state.version, response)
    return token_store.read(grant_id).access_token
~~~

This pseudocode describes behavior, not a specific library API. `single_flight` must ensure all callers sharing the key receive the same result or the same error from the running refresh task.

### Why Re-Read the Token After Acquiring the Lock?

A request might have read stale state before waiting on the lock. While waiting, another request could have refreshed successfully and updated the tokens. If the waiting request does not re-read, it would still send the old refresh token.

Therefore, after acquiring the lock:

1. Re-read the token store.
2. Check status and version.
3. If the access token has already been refreshed with sufficient lifetime, return the new token without calling the token endpoint.
4. Only refresh if the current state still requires refreshing.

### Exercises

- Add single-flight keyed by `grant_id`.
- Have 20 concurrent requests ask for an access token.
- Verify only one refresh request is sent to the token endpoint.
- Verify the remaining requests receive the same new token state or consistent error.
- Run two different grants concurrently and verify they do not block each other.

**Passing criterion:** for a given grant, a concurrent burst triggers at most one refresh operation; other grants can still refresh independently.

## Part 4 — Persist New Tokens Atomically and Prevent Stale Responses

Once the token endpoint returns new tokens, the client must persist the access token, new refresh token (if issued by the response), expiration, and version in one consistent operation. Do not update the access token first and leave the old refresh token exposed in a window where another request could use it.

With refresh token rotation, if the authorization server issues a new refresh token, the client must replace the old token per protocol/provider rules. Never continue using the old refresh token after receiving its replacement.

### Updates with Compare-and-Swap

Suppose the token store holds `token_version = 7`. When the refresh response arrives, execute a conditional update:

~~~sql
UPDATE token_grants
SET access_token = :new_access_token,
    refresh_token = :new_refresh_token,
    access_token_expires_at = :new_expiry,
    token_version = 8,
    status = 'ACTIVE'
WHERE grant_id = :grant_id
  AND token_version = 7
  AND status = 'ACTIVE';
~~~

This is illustrative SQL. In real systems, tokens must be properly encrypted and the transaction must ensure related fields update together. If the updated row count is 0, state has changed or the grant is no longer active; do not overwrite with the stale response.

### Fencing/Versioning for Distributed Locks

If using a distributed lock with a lease, a worker can pause longer than the lease duration. Another worker acquires a new lock and completes the refresh; the stalled worker wakes up and writes its stale response. Relying on a lock alone is insufficient.

Use a token version or fencing number:

- Each operation starts with a version/fencing value.
- Allow commit only if the version is still the expected version.
- Responses from a stalled worker are rejected once the version has incremented.
- Never allow `REVOKED` or `REAUTH_REQUIRED` state to be flipped back to `ACTIVE` by an old response.

### Exercises

- Intentionally delay the response of the first refresh request.
- Let another request finish refreshing and bump the version.
- Deliver the old response last.
- Verify compare-and-swap/fencing rejects the stale response.
- Test logout/revocation while a refresh is in progress.

**Passing criterion:** `token_version` increments strictly in valid order; stale responses cannot overwrite newer tokens or resurrect a revoked grant.

## Part 5 — Handling Timeouts and Uncertain Outcomes

A difficult case occurs when the client sends refresh token `RT-1` but times out before receiving a response. Two possibilities exist:

1. The request never reached the authorization server; `RT-1` may remain unconsumed.
2. The authorization server processed `RT-1`, issued `RT-2`, and invalidated `RT-1`, yet the response was lost in transit.

The client cannot distinguish these two cases from a timeout alone. Blindly resending `RT-1` can be flagged as reuse.

### Handling Rules

- Do not infinitely retry an old refresh token after a timeout.
- Transition the grant into an indeterminate-outcome branch or equivalent design state.
- Check whether the provider has a documented grace period, idempotency, or recovery mechanism.
- Only use a retry/recovery mechanism if explicitly supported by the provider and tested.
- If the token state cannot be safely determined, require re-authentication/re-authorization instead of guessing.
- Log request ID, timestamp, endpoint alias, and timeout result; never log the refresh token.

Some providers have custom tolerance windows or reuse detection mechanics. Never assume an old token is universally allowed to be reused within a generic window across all authorization servers.

### Exercises

1. Have the token endpoint receive `RT-1` and internally rotate to `RT-2`.
2. Drop the response before the client receives it.
3. Let the client time out.
4. Inspect client behavior on the next request needing refresh.
5. Compare against the sandbox provider's rotation/reuse policy.
6. Verify the client does not continuously resend `RT-1`.

**Passing criterion:** uncertain states are handled deliberately; no retry storms and no infinite reuse of old refresh tokens.

## Part 6 — Distinguishing Errors and Deciding Whether to Refresh

Not every API error warrants refreshing a token:

| Scenario | Appropriate Response |
|---|---|
| Access token nearing `exp` | Controlled refresh if grant is still active |
| API returns `401` with `invalid_token` due to expired token | May refresh once and retry request per policy |
| API returns `403 insufficient_scope` | Do not refresh attempting to gain permissions; request proper permissions or deny feature |
| Token has wrong audience | Do not refresh blindly; fix resource/audience request per configuration |
| Invalid issuer/signature | Reject token and investigate trust configuration |
| Refresh token revoked/`invalid_grant` | Transition to `REAUTH_REQUIRED` or `REVOKED` per outcome |
| Invalid client authentication | Fix credentials/client registration; do not infinitely retry the same request |
| API returns `429` or `5xx` | Apply API retry/backoff per idempotency; do not default to refresh |

If a refresh succeeds after a `401`, retry the API request only once or up to a defined cap. For mutating/payment requests, an idempotency key and indeterminate-outcome handling rules are needed to avoid executing actions twice.

### Exercises

- Create tests for `401 invalid_token`, `403 insufficient_scope`, `401` audience mismatch, and `5xx`.
- Verify only appropriate errors trigger refresh.
- Verify `403` does not cause a refresh loop.
- For write requests, test idempotency when retrying after refresh.

**Passing criterion:** refresh attempts are bounded; authorization errors are not mistaken for token expiration errors.

## Part 7 — Scaling from Single Instance to Multiple Instances

In-memory single-flight only protects requests reaching the same process. When a backend runs multiple instances, `R-A` may hit instance 1 and `R-B` may hit instance 2; both hold separate local locks and still refresh concurrently.

Options:

- **BFF/session affinity:** keep tokens at one backend/session owner when architecture permits; failover must still be handled.
- **Distributed lock:** lock by grant/session in a shared synchronization store.
- **Database row lock or transaction:** serialize operations on the token record.
- **Compare-and-swap/version:** commit only if the token version still matches.
- **Dedicated token broker:** a single component responsible for refreshing and dispensing token state to services.

Distributed locks require timeouts, leases, fencing/versioning, and node-crash handling. Never hold locks indefinitely if the token endpoint hangs. Never treat a local cache as the source of truth for the current refresh token.

### Exercises

- Run two independent workers/processes simultaneously requesting tokens for one grant.
- Verify a shared lock or DB transaction prevents two concurrent refreshes.
- Kill the lock-holding worker to test lease recovery.
- Bring the old worker back after lease expiry and verify fencing prevents a stale commit.
- Run multiple grants concurrently to ensure locking does not cause global bottlenecks.

**Passing criterion:** concurrency is controlled across the entire backend cluster, not only within a single instance.

## Part 8 — Testing Logout, Revoke, and Account Switch During Refresh

A refresh response may arrive after the user logs out, switches accounts, or the grant is revoked. If that response is persisted without checking current state, the new token could resurrect the old session.

Every token store needs status and version. Upon logout/revoke:

1. Atomically mark the grant/session `REVOKED` or equivalent state.
2. Increment the version or fencing value to invalidate in-flight operations.
3. Delete or invalidate token state per policy.
4. Send a revocation request to the authorization server if needed and supported by the provider.
5. Resource servers must check status or bound validity with an appropriate TTL.
6. Late-arriving refresh responses must be rejected at commit time because the grant is no longer active/version has changed.

Upon account switch, the old principal's token cache and grant must not be used for the new principal. Never reuse a refresh token merely because it shares the same browser session or client ID.

### Exercises

- Start a refresh and hold the response.
- Execute logout/revoke before the response returns.
- Deliver the refresh response last.
- Verify the token store stays revoked and does not save the new tokens.
- Repeat with an account switch from P1 to P2.

**Passing criterion:** logout/revoke/account switch always wins over stale responses; no path resurrects a session from a late callback or refresh response.

## Acceptance Test Suite

| ID | Scenario | Expected Result |
|---|---|---|
| RT-01 | Single refresh request when access token expires | Receives new token, version increments once |
| RT-02 | 20 requests concurrently need to refresh one grant | Only one refresh request is sent |
| RT-03 | Two grants refresh concurrently | Both grants process independently |
| RT-04 | Request waits on single-flight after token is already refreshed | Re-reads state and uses the new token |
| RT-05 | Stale response arrives after newer response | CAS/fencing rejects stale response |
| RT-06 | Token endpoint times out before outcome is clear | Does not infinitely retry old refresh token |
| RT-07 | Provider reports refresh token invalid/reused | Grant transitions state per policy; stops refreshing |
| RT-08 | API returns `403 insufficient_scope` | No refresh loop |
| RT-09 | Logout while refresh is running | Late response does not restore session |
| RT-10 | Account switch while refresh is running | Old principal's token is not written to new session |
| RT-11 | Two backend instances refresh simultaneously | Only one operation is allowed to commit token state |
| RT-12 | Lock-holding worker crashes | Lock releases upon lease expiry; state stays consistent |
| RT-13 | Old worker resumes after lease expiry | Fencing/version blocks stale commit |
| RT-14 | Token response omits new refresh token | Handle per spec/provider; do not set empty value |
| RT-15 | Credential leaked in test logs | Redaction test catches it and pipeline fails |

## Lab Completion Criteria

The lab passes when all of the following are proven by tests:

- One grant never has two concurrent refresh operations.
- Waiting requests use the latest token state.
- New tokens and versions are persisted atomically.
- Stale responses cannot overwrite newer tokens or resurrect revoked grants.
- Timeouts with unknown outcomes do not cause infinite retries of old tokens.
- `401` token expiry is handled differently from `403 insufficient_scope`.
- Logout, revoke, and account switch take precedence over late-arriving stale responses.
- Synchronization works across multiple backend instances.
- Logs and test reports contain no tokens, cookies, authorization codes, or client secrets.
- All experiments use test clients, users, grants, and data.

## Evidence to Submit

Create a credential-free practice report containing:

1. Token lifecycle and state machine diagram.
2. Event timeline of the race condition before synchronization.
3. Event timeline after implementing single-flight/locking.
4. Token endpoint call count for a burst of 20 requests.
5. CAS/fencing test results with a stale response.
6. Timeout results after the token endpoint processed the refresh.
7. Results of logout/revoke while a refresh is running.
8. Matrix RT-01 through RT-15 with PASS/FAIL and simulated request IDs.
9. Description of how the token store is protected and how logs are redacted.
10. Provider-dependent limitations verified in the sandbox.

Do not submit access tokens, refresh tokens, ID tokens, client assertions, cookies, private keys, or screenshots containing these values. If token illustration is needed, use dummy labels like `RT-1` and `RT-2`.

## Common Mistakes

- Using one global mutex causing all grants to block each other.
- Using an in-memory single-instance lock while the backend runs multiple instances.
- Not re-reading token state after acquiring the lock.
- Saving the new access token and refresh token in two separate operations.
- Letting a late-arriving response overwrite a newer token version.
- Omitting fencing/CAS when a distributed lock lease can expire.
- Retrying an old refresh token after a timeout without knowing if the server consumed it.
- Refreshing when the API returns `403 insufficient_scope`.
- Re-sending mutating API requests without idempotency protection.
- Allowing a refresh response arriving after logout to resurrect the grant.
- Assuming every authorization server has identical reuse detection/grace period behavior.
- Writing refresh tokens or token responses to logs for debugging.

## Implementation Checklist

- [ ] Token store includes grant ID, status, expiry, and token version.
- [ ] Refresh coordinator locks by grant/session/token family.
- [ ] After acquiring the lock, re-reads token state.
- [ ] Access tokens are refreshed ahead of expiry per a configured buffer.
- [ ] Token responses are persisted atomically; new refresh token replaces old token when issued.
- [ ] CAS or fencing prevents stale responses.
- [ ] Distributed locks have leases, timeouts, and node-crash handling.
- [ ] Timeouts have a dedicated handling state; no infinite retry of old tokens.
- [ ] `401 invalid_token` and `403 insufficient_scope` are handled distinctly.
- [ ] API request retries are bounded and appropriately idempotent.
- [ ] Logout/revoke/account switch atomically bump version or invalidate grant.
- [ ] Late refresh responses cannot restore sessions.
- [ ] Provider rotation/reuse behavior is verified in sandbox.
- [ ] Token store is encrypted and access-controlled.
- [ ] Logs, traces, metrics, and test reports contain no credentials.

## Self-Check

1. Why does refresh token rotation create a race when multiple requests share one grant?
2. How does single-flight differ from merely checking whether the access token is expired before calling the API?
3. Why must token state be re-read after acquiring the lock?
4. How do compare-and-swap or fencing prevent stale responses from overwriting?
5. Why does a timeout after sending a refresh token create an uncertain state?
6. When should the user be required to re-authenticate instead of retrying an old refresh token?
7. Why should `403 insufficient_scope` not trigger a refresh?
8. Why is an in-memory mutex insufficient for multi-instance backends?
9. How must logout/revoke during an active refresh be prioritized?
10. What must be demonstrated to prove the system handles concurrency safely?

Learners complete this lesson when they can reproduce the race condition, implement refresh coordination and atomic token rotation, handle timeouts/reuse per provider policy, and prove via tests that concurrent requests, logout, and revocation do not corrupt or resurrect token state.
