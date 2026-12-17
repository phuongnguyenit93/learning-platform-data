# Atomic Persistence of New Tokens and Preventing State Loss

When an Authorization Server enables refresh token rotation, a successful refresh can invalidate the old refresh token and return a new refresh token. The client must securely persist the new token before allowing subsequent requests to use it. If the client writes the access token and refresh token in separate operations, runs multiple concurrent refresh processes, or terminates mid-flight, the system can end up in a half-old, half-new state: the new access token paired with the old refresh token, a newer token overwritten, or a refresh token consumed by the Authorization Server without being durably persisted.

There is no distributed ACID transaction spanning both the remote token endpoint and the client's data store. Therefore, "atomic persistence" here means the client updates all related token state within a local transaction, uses synchronization so only one refresh flow may perform updates, and explicitly designs handling for when the Authorization Server's outcome cannot be determined. The client must never assume it can roll back a refresh already processed by the Authorization Server.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. Why Must New Tokens Be Persisted Atomically?

Suppose a client holds the token pair:

```text
Access token  = AT-1
Refresh token = RT-1
Version       = 7
```

The client sends `RT-1` to the token endpoint. The Authorization Server accepts the refresh, invalidates `RT-1` per rotation policy, and returns:

```text
Access token  = AT-2
Refresh token = RT-2
```

If the client saves `AT-2` first and then saves `RT-2`, the application could crash between the two operations. After restarting, the data store holds `AT-2` alongside `RT-1`. The next refresh sending `RT-1` may be rejected or trigger reuse detection, depending on the provider.

The reverse scenario is equally dangerous: the client saves `RT-2` while the access token and metadata remain `AT-1`. API requests may keep using the expired old access token while another process believes token state is complete. Therefore, the access token, refresh token, expiration timestamp, scope, and token version must be updated as a single consistent unit of state.

Common failures:

- Writing the access token and refresh token via two independent statements without a transaction.
- Writing the new refresh token while failing to write the access token or metadata.
- Returning the new access token to callers before the token pair is durably persisted.
- Two requests concurrently refreshing an old refresh token; responses arrive out of order and the stale response overwrites the newer response.
- An instance whose lock expired continues writing data after another instance has already refreshed successfully.
- Retrying an old refresh token after a timeout without knowing whether the Authorization Server rotated the token.

## 2. Design Principles

A resilient implementation should follow these principles:

1. **One token pair is one logical record:** access token, refresh token, and required metadata are stored together.
2. **One active refresh per grant/session:** concurrent requests must await the shared refresh result instead of all sending the old refresh token.
3. **Conditional updates:** overwrite only if the record version still matches the version the refresh flow originally read.
4. **Persist durably before publishing:** do not hand the new access token to other requests before the new token pair commits.
5. **Cannot roll back Authorization Server state:** local transactions can roll back, yet cannot restore an old refresh token once the server has invalidated it.
6. **Handle indeterminate outcomes:** a timeout or lost connection after sending a request does not prove the server failed to process the refresh.
7. **Bind to exact context:** the token pair must be tied to the right issuer, client, user/session, tenant, and resource.
8. **Protect data:** encrypt refresh tokens at rest, restrict read permissions, never write tokens to logs/traces, and delete tokens on logout/revocation.

## 3. Persisting a Token Pair in One Local Transaction

The data store should model a grant/session's token state as one logical record. Conceptual structure example:

```json
{
  "session_key": "sess-8d72",
  "issuer": "https://login.example.test",
  "client_id": "planner-web",
  "subject_key": "user-4821",
  "resource": "https://api.example.test",
  "access_token_ciphertext": "<encrypted AT>",
  "refresh_token_ciphertext": "<encrypted RT>",
  "access_token_expires_at": "2026-12-04T12:30:00Z",
  "scope": "profile tasks.read",
  "version": 7,
  "refresh_state": "READY"
}
```

This is an illustrative model, not an OAuth standard schema. `session_key` should be a random internal identifier; tokens are encrypted using KMS/secret stores or an equivalent protection mechanism. Avoid using email addresses or usernames as record keys. If a client has multiple resources/audiences or multiple grants, clearly separate each token set so tokens for one resource never overwrite another.

After receiving a new token response, the client should:

1. Verify the response succeeded and contains required fields per the token endpoint contract.
2. Check whether a new refresh token was returned.
3. Prepare the entire new record in secure memory.
4. Open a local transaction.
5. Verify the current record is still at the version read by the refresh flow and still belongs to the right session/grant.
6. Update the access token, refresh token, expiration, scope/token metadata, and version within the same transaction.
7. Commit the transaction.
8. Only after committing, release the new access token to waiting requests.

If the transaction fails, the client must not pretend the refresh succeeded. Transition into error/unknown-outcome handling per design rather than continuing with an out-of-sync token pair.

## 4. Not Every Response Contains a New Refresh Token

Per RFC 6749, the Authorization Server may issue a new refresh token in the refresh response. If it issues a new refresh token, the client must discard the old refresh token and replace it with the new one. However, not all providers rotate on every refresh; the response might omit a new `refresh_token`.

The client must follow the provider's contract:

- If the response contains a new refresh token: replace the old token with the new one in the same transaction as the access token and metadata.
- If the response lacks a new refresh token and the provider specifies the old token remains valid: keep the current refresh token.
- If the provider uses an extension or policy requiring refresh tokens to always rotate: treat a missing new token as a protocol/integration error per contract rather than guessing.
- Never set the refresh token to `null` simply because the response omitted the field, unless the provider explicitly specifies that behavior.
- Never keep the old token once the response issues a new token; the old token may already be invalidated.

Pseudocode for selecting the refresh token:

```text
if token_response contains refresh_token:
    next_refresh_token = token_response.refresh_token
else if provider_contract says old token remains valid:
    next_refresh_token = current_refresh_token
else:
    mark refresh result as protocol/policy error
```

Replacing the token must happen alongside updating the access token. Do not save the new refresh token alone and rely on a separate job to update the access token later.

## 5. Single-Flight: Only One Refresh Flow per Grant

Applications frequently receive multiple API requests nearly simultaneously. If the access token is about to expire, each request might detect the need to refresh and concurrently send the same refresh token. With rotation, only one request can succeed; the rest using the old token may receive `invalid_grant` or trigger reuse detection.

Single-flight coalesces concurrent refresh requests into a single operation:

1. The first request detects the access token needs refreshing and becomes the refresh owner.
2. The owner acquires a lock keyed by grant/session.
3. Other requests await a promise/future or re-check the token after the owner completes.
4. The owner refreshes once and atomically persists the new token pair.
5. The owner publishes the result; waiting requests use the new access token.
6. The lock is released and the pending state is cleared.

```mermaid
flowchart TD
    A[Multiple requests need API] --> B{Access token still valid enough?}
    B -- Yes --> C[Call API with current token]
    B -- No --> D{Refresh already running?}
    D -- Yes --> E[Wait for shared refresh result]
    D -- No --> F[Become refresh owner]
    F --> G[Acquire lock per grant/session]
    G --> H[Call token endpoint once]
    H --> I[Transaction saves new token pair + version]
    I --> J[Commit succeeds]
    J --> K[Deliver new token to waiting requests]
    E --> K
```

Locks should be scoped per grant/session; do not lock an entire user or the entire application unnecessarily. If a user has multiple independent clients or resources, each token set requires its own lock.

## 6. Multiple Instances: Distributed Locks and Optimistic Concurrency

In-memory single-flight only solves concurrent requests within one process. When an application runs multiple instances, each instance can simultaneously read `RT-1` and refresh. Synchronization is needed at a shared layer such as a database or distributed coordination service.

Two common mechanisms:

### Distributed Lock/Lease

- Lock by `session_key` or grant ID.
- Leases have a timeout so a dead process does not hold the lock forever.
- The owner must renew the lease if the operation runs long per policy.
- Other requests wait or re-read the record after the lock releases.
- Once the lease expires, the old process must not blindly continue writing.

### Optimistic Concurrency / Compare-and-Swap

Each record has a `version`. The refresh flow reads version 7. When saving, the client updates only if version is still 7:

```sql
UPDATE oauth_token_store
SET access_token_ciphertext = :new_access,
    refresh_token_ciphertext = :new_refresh,
    access_token_expires_at = :new_expiry,
    version = version + 1,
    refresh_state = 'READY'
WHERE session_key = :session_key
  AND version = :expected_version;
```

If 0 rows are updated, the record already changed or the session no longer exists. This flow must not overwrite with stale data; it must re-read state and determine whether another refresh completed or a conflict occurred.

In systems requiring stricter protection, use fencing tokens/monotonic generations tied to the lock lease. Each owner receives an increasing generation; the store accepts writes only from the latest generation. This stops a stale process from writing after its lease expired and another process claimed refresh leadership.

## 7. Crash Window: Authorization Server Rotated, Client Did Not Save

This is the hardest edge case. The client sends `RT-1`, the Authorization Server succeeds, invalidates `RT-1`, and mints `RT-2`, yet the response is lost in transit or the process crashes before saving `RT-2`.

Post-failure state:

- The Authorization Server may accept only `RT-2`.
- The client's data store still only holds `RT-1`.
- The client does not know whether the server processed the request.

A database transaction cannot roll back an operation already executed on the Authorization Server. Blindly resending `RT-1` may return `invalid_grant` or trigger reuse detection and revoke the entire token family.

### Minimizing the Failure Window

- Persist refresh-started intent and version before sending the request, so post-crash recovery sees an in-flight operation.
- Keep a single refresh owner and stop other requests from using the old token during refresh.
- After receiving the response, write the token pair in a fast, durable local transaction.
- Only publish the new access token after commit.
- Use idempotency/retry mechanisms only when the Authorization Server explicitly documents support for refresh operations; core OAuth provides no universal idempotency mechanism for refresh requests.
- If the provider offers a rotation grace period or token response recovery mechanism, follow provider documentation precisely.
- If recovery is impossible and the old refresh token is invalid, transition the session to require re-authentication instead of infinite retries.

### Suggested State Machine

```text
READY(version=7, RT-1)
    |
    | persist refresh intent
    v
REFRESH_IN_PROGRESS(version=7, operation_id=op-123)
    |
    | request sent to Authorization Server
    +---- response success + local commit ----> READY(version=8, RT-2)
    |
    +---- definitive OAuth error ------------> REAUTH_REQUIRED or READY by policy
    |
    +---- timeout/crash/unknown outcome ------> OUTCOME_UNKNOWN
```

`OUTCOME_UNKNOWN` does not mean the refresh failed. It indicates a state requiring handling per whatever recovery capability the provider supports. The client must never revert itself to `READY(RT-1)` and keep sending the old token as if nothing happened.

## 8. Local Transactions Cannot Form Distributed Transactions with the Token Endpoint

A database transaction controls only data inside that database. It cannot undo the Authorization Server having consumed a refresh token. Therefore, practical workflows coordinate a state machine with local transactions rather than an ACID transaction spanning two systems.

An implementation pattern might include:

1. Read the current token record and version.
2. Acquire a distributed lock/lease or claim ownership via compare-and-swap.
3. Write `REFRESH_IN_PROGRESS`, operation ID, and version/lease generation to the data store.
4. Call the token endpoint with the current refresh token.
5. On response, prepare the new token record.
6. Within a database transaction, verify owner/generation/version are still valid.
7. Write the access token, retained/replaced refresh token, expiration, scope, and new version in one commit.
8. Transition state back to `READY`.
9. Only after commit, return the access token to callers and release the lock.

If the process dies mid-way, a recovery worker may find an expired `REFRESH_IN_PROGRESS`. The worker should not automatically resend the old refresh token. It must check whether the provider supports idempotent recovery, grace periods, token family status, or recovery APIs. Otherwise, move to `OUTCOME_UNKNOWN` and require new authorization when safe recovery is impossible.

## 9. Preventing Stale Responses from Overwriting Newer Responses

Even with locks, responses can arrive late or an old process can continue running after its lease expires. Versioning/CAS and fencing prevent stale writers.

Example:

- Instance A reads version 12 and starts refreshing.
- A's lease expires due to slow network.
- Instance B receives a new generation, refreshes per provider-permitted mechanism, and saves version 13.
- A receives its stale delayed response and attempts to save the result.

If A used an unconditional `UPDATE`, it would overwrite B's newer token. Because A must update `WHERE version = 12` or its old generation, the operation fails since the record is at version 13. A must discard the stale response and must not return the old token to callers.

Never rely solely on timestamps to decide which response is newer if clocks across instances can drift. Monotonic versions or fencing tokens are far safer.

## 10. Error Handling and Retry Decisions

| Scenario | Resend Old Refresh Token Immediately? | Appropriate Behavior |
|---|---|---|
| Clear `invalid_grant` received | No | Stop using old token; mark for re-authentication or handle per provider policy. |
| `invalid_client` received | No | Fix client authentication/configuration; do not repeat old token. |
| Network error proven before request sent | Possible, if transport proves request never left and provider policy allows | Bounded retry, preserving single-flight. |
| Timeout after request may have reached AS | Do not retry blindly | Mark outcome unknown; use provider recovery/grace/idempotency if available. |
| Success response received but DB commit failed | Do not resend old token right away | Attempt to complete persistence from response in secure memory; if response lost, treat as outcome unknown. |
| CAS/version update failed | Do not overwrite | Re-read record; if another refresh committed, use new state; otherwise investigate conflict. |
| Access token expired while refresh is running | Do not start a second refresh | Wait for refresh owner or return temporary error per UX/API policy. |

Retries must distinguish transport errors from OAuth errors. Never apply exponential backoff to repeat an `invalid_grant`; that typically reflects invalid credential/grant state rather than a transient error.

## 11. Durable Storage and Token Data Protection

Atomic writes are insufficient if the data store holds plaintext tokens or has overly broad access permissions.

- Encrypt refresh tokens at rest using KMS/envelope encryption or an appropriate secret store.
- Restrict read/write permissions by service identity; never let every backend service access the token store.
- Separate encryption keys from encrypted data; maintain a key rotation process.
- Never write tokens to application logs, SQL query logs, traces, crash dumps, or audit events.
- Do not place tokens in shared caches lacking access control, encryption, and appropriate TTLs.
- Delete tokens upon logout/revocation/session expiry per policy; review replicas and backups per retention rules.
- Bind token records to issuer, client, subject, tenant, resource, and grant to prevent cross-account overwrites.
- Protect transaction stores against rolling back/restoring old snapshots that could resurrect stale refresh tokens client-side.

If restoring a database from an old backup, refresh tokens in that backup may already have been rotated or revoked by the Authorization Server. Never assume backed-up tokens remain usable; verify grant/provider status or require users to re-authorize.

## 12. Differences by Client Type

| Client | Where Tokens Are Stored | Refresh Synchronization | Notes |
|---|---|---|---|
| Web backend/BFF | Encrypted server-side session/token store | Distributed lock/CAS if running multiple instances | Browser only holds session cookie; never send refresh tokens to frontend or downstream APIs. |
| SPA | Minimize long-term storage; consider BFF | Single-flight within tab; coordinate across tabs if provider supports | XSS can read runtime tokens; rotation and storage do not eliminate XSS risk. |
| Mobile native | OS secure storage | One refresh owner per account/client session | Handle app kill, network loss, background suspension, and token rotation. |
| CLI | OS credential store or secret manager | Lock per profile/account | Prevent multiple terminal processes from refreshing the same token; use inter-process locking. |
| Machine-to-machine | Secret manager/HSM/workload identity | Cache access tokens and single-flight new token acquisition | Client Credentials does not use refresh tokens per RFC 6749; typically re-authenticates workload. |

## 13. Testing Failure Windows

Tests must simulate not only successful refreshes, but also crashes, timeouts, concurrency, and out-of-order responses.

| Test Case | Expected Result |
|---|---|
| Single request needs refresh | New token pair persisted in one transaction and version incremented. |
| 20 concurrent requests in one process | Only one refresh request sent; remaining requests use shared result. |
| Multiple instances detect access token expiry together | Only one refresh owner; other instances wait or re-read state. |
| Process crashes before sending token request | Lease expires; state recovers without sending duplicate requests. |
| Process crashes after AS rotates but before local commit | Marked outcome unknown; old token not blindly replayed. |
| Database commit fails after successful response | New token not released to callers prior to persistence completion; recovers per provider policy. |
| Stale response arrives after newer version committed | CAS/fencing blocks stale response from overwriting newer token. |
| Token response omits new refresh token | Old token retained only when provider contract permits; not erroneously wiped. |
| Token response includes new refresh token | Old token replaced alongside access token in one commit. |
| Refresh token reuse detected | Handle family revocation/re-authentication per provider policy. |
| Old database snapshot restored | Do not assume old refresh tokens remain valid; verify or require re-authorization. |
| Logout occurs during in-flight refresh | Do not write new tokens to a revoked/deleted session; cancel or discard result per session state. |

## 14. Implementation Checklist

- [ ] Token pair stored as one logical record, updated in one local transaction.
- [ ] Refresh tokens encrypted at rest and accessible only to necessary services.
- [ ] Each grant/session has at most one refresh owner at any time.
- [ ] Multiple instances synchronized via distributed locks/leases and/or CAS.
- [ ] Versioning/fencing prevents stale writers from overwriting newer results.
- [ ] New access tokens are never released to callers before durable token-pair commit.
- [ ] Client properly handles providers that omit a new refresh token.
- [ ] `REFRESH_IN_PROGRESS` state and `OUTCOME_UNKNOWN` handling exist for timeouts/crashes.
- [ ] Never blindly retry old refresh tokens once the request may have reached the Authorization Server.
- [ ] Provider-specific recovery policy defined: grace period, idempotency, or re-authentication.
- [ ] Logout/revocation cannot be overwritten by a late refresh response.
- [ ] Logs, traces, crash reports, and backups do not expose tokens.
- [ ] Tested for concurrency, process crashes, network timeouts, commit failures, and snapshot restores.

## 15. Summary Takeaways

When refresh token rotation is enabled, the Authorization Server may invalidate the old refresh token as soon as it issues a new one. Clients must update access tokens, refresh tokens, and related metadata in a single local transaction, publishing new tokens only after commit. Single-flight prevents multiple requests from refreshing concurrently; distributed locks, versioning/CAS, and fencing prevent multiple instances or stale writers from overwriting newer results. There is no shared ACID transaction between a client database and a token endpoint. If the Authorization Server rotated the token but the response was lost before client persistence, the outcome is unknown; never blindly resend the old token, as doing so can trigger reuse detection. Use recovery/grace/idempotency only when explicitly supported by the provider; otherwise, require re-authorization when safe recovery is impossible. Protect token stores, handle mid-refresh logouts/revocations, and thoroughly test crash, timeout, and concurrency windows.

## Reference Standards

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Section 1.5 Refresh Token and Section 6 Refreshing an Access Token.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, refresh token rotation, reuse detection, and sender-constrained tokens.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 6819 — *OAuth 2.0 Threat Model and Security Considerations*.
