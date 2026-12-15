# Handling Concurrent Requests During Refresh

## 1. Why Are Refresh Tokens Prone to Race Conditions?

Access tokens typically have short lifetimes. When an access token expires or is nearing expiration, the client sends a refresh token to the authorization server to obtain a new access token and, depending on policy, a new refresh token. In real applications, multiple requests can simultaneously detect an expired access token and call the refresh endpoint concurrently.

For example, a web page loads a profile, an order list, and notifications at once. All three API calls receive `401` because the access token has expired. If each request independently invokes the refresh endpoint using the same refresh token, the server may receive three nearly simultaneous requests.

With **refresh token rotation**, each valid use of a refresh token issues a successor token and invalidates the old one. When multiple requests submit the old token concurrently:

- The first request may rotate the token successfully.
- A slightly later second request sees that the old token was already used.
- The server may treat the second usage as a replay signal and revoke the entire token family.
- The client may be logged out even though all initial requests came from the same legitimate application.

This is a **token-lifecycle race condition**. The design must guarantee a single valid state transition while also handling retries, lost responses, multiple tabs, multiple devices, and multiple server instances.

This lesson belongs to the **Token Lifecycle** chapter of the **Security - JSON Web Token (JWT)** module. The concepts apply generally to OAuth 2.0/JWT and session management systems, independent of Java or any specific framework.

## 2. Refresh Token Rotation and Token Family State

### 2.1. Refresh Tokens Should Not Be Unlimited-Use Credentials

Refresh tokens live longer than access tokens and can mint new access tokens. If a refresh token is stolen and accepted repeatedly, an attacker can sustain a session indefinitely.

With **refresh token rotation**, each successful refresh will:

1. Validate the current refresh token.
2. Mark the current token as used/consumed.
3. Issue a new access token.
4. Issue a successor refresh token.
5. Link the new token to the same session or token family.

The old refresh token can no longer be used for subsequent refreshes. If the old token reappears, it may indicate the token was copied and used concurrently by two parties.

### 2.2. Token Family

A **token family** is the chain of refresh tokens belonging to a single login session or authorization grant. Each new token is a descendant of its predecessor:

~~~text
Family F-123
    RT-0 --refresh--> RT-1 --refresh--> RT-2 --refresh--> RT-3
      |                 |                 |
   consumed          consumed          consumed
~~~

A token family is typically tied to a subject, client/application, login session or device, creation time, maximum lifetime, and current status.

Separating families per session or device helps scope revocations properly. If a user is logged in on both a phone and a desktop, replay on the phone session need not log out the desktop unless policy mandates global revocation.

### 2.3. State Machine

States of a single refresh token:

| State | Meaning | Eligible for refresh? |
| --- | --- | --- |
| ACTIVE | Current token is valid and unused | Yes, if all other checks pass |
| CONSUMED | Already used to mint a successor token | No |
| REVOKED | Explicitly revoked or invalidated by an incident | No |
| EXPIRED | Past its expiration timestamp | No |

Family states:

| State | Meaning |
| --- | --- |
| ACTIVE | Session is active and eligible for refresh |
| REVOKED | Session is revoked; no refresh tokens in the family may be used |
| EXPIRED | Exceeded maximum session lifetime |

A token can still be unexpired per its `exp` claim yet already be `CONSUMED` or `REVOKED`. Hence, a valid JWT signature and future `exp` are never enough to prove a refresh token is still permitted.

## 3. Typical Race Conditions

### 3.1. Two Requests Submitting the Same Refresh Token

Suppose a client holds RT-0. Two requests A and B fire nearly simultaneously:

~~~text
Client                 Authorization Server
  |                             |
  |---- refresh(RT-0) ---------->|
  |                             |
  |---- refresh(RT-0) ---------->|
  |                             |
  |                       A checks RT-0
  |                       B checks RT-0
  |                       A issues RT-1
  |                       B also issues RT-2?
  |                             |
  |<--- access-1, RT-1 ----------|
  |<--- access-2, RT-2 ----------|
~~~

If the server reads token status and updates it afterward without atomicity, both A and B can observe RT-0 as active. Two successor tokens are minted from the same parent, breaking the single-use guarantee and leaving the server uncertain which branch is legitimate.

### 3.2. Race After the Server Has Rotated

Another implementation might serialize A ahead of B:

~~~text
RT-0 ACTIVE
    |
    +-- Request A: consume RT-0, create RT-1
    |
    +-- Request B: sees RT-0 already consumed
~~~

Under strict reuse detection, B can trigger revocation of the entire family. While this catches replay effectively, it produces false positives when A and B were both legitimate requests from the same client.

### 3.3. Lost Response After Server Commit

An even trickier race:

1. Client sends a refresh using RT-0.
2. Server marks RT-0 consumed, creates RT-1, and commits the transaction.
3. Server sends the response carrying RT-1.
4. The network drops or the client times out before receiving the response.
5. Client still knows only RT-0.
6. Client retries with RT-0.

From the server's viewpoint, the retry looks identical to replaying a spent token. From the client's viewpoint, it is simply retrying an operation whose successful outcome was lost in transit.

If the server revokes the family immediately, a valid session dies. If the server blindly accepts old tokens, attackers gain a replay window. Designs must distinguish **provable duplicate requests** from **untrusted replays**.

### 3.4. Multiple Tabs or Multiple Client Processes

Races occur when multiple browser tabs stay open, multiple UI components handle `401` simultaneously, a background job refreshes during user activity, desktop/mobile apps run multiple workers, a service worker and main page call APIs concurrently, or two devices share one refresh token.

Never assume a login session has only one active refresh request at a time unless the client explicitly coordinates them.

## 4. Why Separate Check-Then-Act Is Unsafe

### 4.1. Racy Check-Then-Act Pattern

The following logic is unsafe under concurrency:

~~~text
token = database.find(refreshTokenId)

if token.status == ACTIVE:
    successor = createNewRefreshToken()
    database.markConsumed(token.id)
    database.insert(successor)
    return successor
~~~

Two requests can both read `ACTIVE` before either writes. Reading and transitioning state must be protected by an atomic operation or transaction with appropriate isolation and locking.

### 4.2. Single-Instance Mutexes Are Not Enough

An in-memory mutex serializes requests within a single process. However, in multi-instance deployments:

~~~text
              Load Balancer
               /        \
              v          v
          Server A    Server B
           lock A      lock B
              \          /
               Shared Database
~~~

Lock A and Lock B share no state. Two requests routed to different instances can refresh the same token concurrently. Synchronization must span all instances, typically via the database or a distributed coordinator.

### 4.3. Distributed Locks Do Not Automatically Solve Everything

Distributed locks can help, but must handle lease expiration while a request is still running, GC pauses on the lock holder, lock re-granting while an older request continues, network partitions, and unsynchronized nodes.

When using distributed locks, pair bounded leases with fencing tokens or version checks so a stale lock holder cannot overwrite newer state. The database should still enforce conditional atomic updates and uniqueness constraints as the final line of defense.

## 5. Client-Side Synchronization: Single In-Flight Refresh

### 5.1. Single-Flight Refresh

Clients should coalesce concurrent refresh attempts into a single operation:

~~~text
API request A ----\
API request B -----+--> refresh coordinator --> one refresh request
API request C ----/                              |
                                                  v
                                         store new credentials
                                                  |
                         +------------------------+------------------+
                         v                        v                  v
                    retry A                  retry B             retry C
~~~

When multiple API requests receive `401` due to an expired access token:

1. The first request initiates a single refresh operation.
2. Subsequent requests await that same in-flight operation.
3. The client dispatches only one refresh call.
4. Once refresh succeeds, update stored credentials once.
5. Replay waiting requests using the new access token.
6. Only retry original requests if confirmed unexecuted or protected by their own idempotency keys.
7. Cap per-request retries to prevent infinite `401` loops.

This pattern is commonly called **single-flight**, **refresh deduplication**, or **request coalescing**.

### 5.2. Cross-Tab Synchronization

In browsers, tabs can coordinate via `BroadcastChannel`, the Web Locks API, `SharedWorker`, service workers, or server-side session coordination.

Never broadcast raw refresh tokens over `BroadcastChannel` or message buses solely for synchronization. If tokens live in `HttpOnly` cookies, JavaScript cannot read cookie values anyway; tabs can coordinate refresh state without exchanging token values.

Tabs should also synchronize access token state and refresh outcomes. A tab that finishes refreshing should notify other tabs that credentials updated so they stop using stale access tokens. Messages should carry only status or credential version, never raw refresh tokens.

`localStorage` is not a safe mutex: reads and writes race and lack reliable compare-and-swap transactions across all scenarios. Never store long-lived refresh tokens in `localStorage` merely to simplify tab synchronization.

### 5.3. Synchronization on Mobile/Desktop

Applications with multiple workers or background processes should maintain a per-session/per-account refresh coordinator. Operations needing renewal queue behind or await one active operation. When credentials update, waiting requests pick up the new version.

If an application supports multiple accounts, lock scoping must match the exact session/account; never let Account A's refresh block or overwrite Account B's credentials.

### 5.4. Client Coordination Is Only a Race-Reduction Layer

Clients can crash, be killed, drop connectivity, or be bypassed entirely by attackers. A custom client can also fire parallel refresh requests intentionally. Thus, client single-flight improves UX and lowers load, but **the server must still guarantee atomic rotation**.

## 6. Atomic Server-Side Handling

### 6.1. Transaction Objectives

A successful refresh must execute as a single state transition:

~~~text
PRECONDITION:
  token is ACTIVE
  family is ACTIVE
  token belongs to expected client/session
  token is not expired or revoked

ATOMIC TRANSITION:
  old token ACTIVE -> CONSUMED
  create exactly one successor token
  link old token -> successor
  update family current token/version
  store idempotency result if used

POSTCONDITION:
  exactly one successor is current
  old token cannot be used again as a new refresh
~~~

If any step fails, the transaction must roll back all related mutations. Never mark an old token consumed and fail inserting the new token without a clean recovery path.

### 6.2. Conditional Update / Compare-and-Swap

A common approach transitions status only if the token is still active:

~~~sql
UPDATE refresh_tokens
SET status = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP,
    successor_id = :successor_id
WHERE token_id = :token_id
  AND family_id = :family_id
  AND status = 'ACTIVE'
  AND expires_at > CURRENT_TIMESTAMP;
~~~

The server inspects the affected row count:

- Exactly one row: this request won consumption rights.
- Zero rows: token is inactive, missing, wrong family, or expired.
- More than one row: data invariant violation; abort and raise a critical error.

Creating the successor and updating the family must occur in the same transaction. Never return the new token to the client until the transaction commits successfully.

### 6.3. Transactions and Row Locking

Another approach locks the token/family records inside a transaction:

~~~text
BEGIN TRANSACTION

SELECT token, family
  FOR UPDATE

validate token and family state

mark old token CONSUMED
insert successor token
update family.current_token_id

COMMIT
~~~

Locks must target the authoritative resource representing the family or current token. Every code path writing refresh state must follow the same locking rule; if one path bypasses the lock, races return.

Transaction isolation levels and locking semantics depend on the database. Test real behavior when two transactions update the same token concurrently, including deadlocks, serialization failures, and transaction retries.

### 6.4. Database Data Constraints

Beyond application logic, enforce invariants via database constraints:

- Every token ID is unique.
- Each token has at most one successor.
- Each family has only one current/active token per the chosen data model.
- Parent-child links cannot form cycles.
- A successor token must belong to the same family and matching session/client.
- `CONSUMED` state cannot revert to `ACTIVE` under normal operations.

Implement these with unique indexes, foreign keys, check constraints, or table designs rather than relying solely on application `if` statements.

### 6.5. Ordering Token Generation and Commit

The server often needs the new refresh token value before computing its stored hash/identifier. A safe sequence:

1. Generate the random successor token or sign a successor JWT per policy.
2. Compute the hash/identifier to persist.
3. Inside the transaction, atomically consume the old token, insert the successor, and update the family.
4. Commit.
5. Send the new access token and refresh token to the client only after commit.

If commit fails, never send the successor. If commit succeeds but the response is lost, handle via idempotency/recovery policy rather than arbitrarily creating a second successor.

When signing via remote KMS/HSM, consider signing outside the transaction so network calls do not hold database locks. Unsent tokens can simply be discarded if the transaction loses the race. Ensure a signed token whose state failed to commit is never returned to a client.

Candidate successors and access tokens may be generated ahead of the transaction, persisting only the winning request's candidate while discarding losers. Never treat signature generation as proof rotation succeeded; success occurs only at state commit.

## 7. Handling Duplicate Requests and Idempotency

### 7.1. What Does Idempotency Achieve?

A refresh request can succeed on the server while the client misses the response. If the client resends the same operation, the server needs to tell whether this is a retry of that operation or an independent reuse of an old token.

An **idempotency key** is a client-generated identifier for one refresh operation. The server stores the result keyed to that operation within the session/client scope for a bounded period. When the same operation arrives again, the server can return the recorded outcome instead of rotating again.

~~~http
POST /oauth/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Idempotency-Key: 7f4c...unique-operation-id

grant_type=refresh_token&refresh_token=<RT-0>
~~~

Illustrative header; idempotency keys are not a mandatory OAuth token-endpoint standard and must be defined in a private client/server contract.

### 7.2. Idempotency Keys Are Not Authentication Proofs

Attackers can invent idempotency keys too. Therefore, never return fresh credentials based on the key alone. Bind the operation to the valid old refresh token, matching client/session, sender constraints if any, request fingerprint, and a short idempotency retention window.

If the same idempotency key is submitted with a different refresh token, different client, or mismatched parameters, reject and log an anomaly.

An idempotency key merely identifies a previously recorded operation; it does not prove the caller is the legitimate client. With bearer refresh tokens, if an attacker steals both the token and the operation metadata, the server cannot tell a genuine retry from an attacker replay. Sender-constrained tokens or proof-of-possession improve differentiation, though policies must still cover unprovable origins.

### 7.3. Returning the Same Outcome on Retry

To return the identical successor refresh token after a lost response, the server must be able to recover the exact issued outcome. Storing only a one-way hash of the successor prevents reconstructing the raw token.

Options include:

1. Persist the encrypted response credential under a server-managed key with short retention and tightly restricted access.
2. Use a token design safely reconstructible from persisted operation state, if cryptographic design and key management prove secure.
3. Refuse to replay the old token; require re-authentication when the refresh outcome cannot be recovered.

Never store plaintext refresh tokens in idempotency tables or logs merely for retry convenience. If encrypting responses, protect encryption keys, cap retention, and purge data once the retry window closes.

### 7.4. Binding the Request Fingerprint

The server can compute a fingerprint combining client ID, family/session ID, old token ID, idempotency key, grant type, relevant parameters, and sender key thumbprint if present.

Never log raw refresh tokens or use raw tokens directly as idempotency keys. Build fingerprints securely without leaking credentials or risking cross-client scope collisions.

Client IDs are typically public identifiers, not authentication proofs. Never rely solely on client ID, IP address, or User-Agent to conclude two requests came from the same trusted client.

### 7.5. Retention Window for Idempotency Results

Retention must cover legitimate network retries without lasting indefinitely. For instance, systems may choose tens of seconds or a few minutes aligned with client timeouts and retry budgets. Exact numbers are implementation policy, not universal standards.

Once the window expires, the old operation cannot return the successor; the old token stays consumed and normal reuse detection applies.

### 7.6. Two Concurrent Requests Sharing an Idempotency Key

Two retry requests can arrive simultaneously before an operation record exists, so neither transaction sees it yet. Guard operation-result creation with a unique constraint as well, such as on `(client/family, operation_key_hash)`.

One approach:

1. Both requests authenticate and compute the same request fingerprint.
2. Each attempts to insert the operation record inside a transaction.
3. The unique constraint lets only one transaction create the record.
4. The winner performs rotation and stores the protected response.
5. The loser rolls back duplicate work and reads the committed operation record.
6. Match fingerprint, client/session binding, and sender proof; if aligned within the idempotency window, return the same result.

If the loser still finds no operation record because the winner rolled back, it may retry within bounds. Never allow two transactions to mint two successors for the same operation key.

## 8. Grace Periods: Benefits and Risks

### 8.1. What Is a Grace Period?

Some systems accept an old token briefly after rotation to reduce false positives from concurrent requests or lost responses. This is commonly called a **grace period** or overlap window.

Grace periods can smooth UX when multiple requests fire before the client saves the new token, responses arrive late/drop, or multiple tabs have not synchronized credentials.

### 8.2. Why Overly Broad Grace Periods Are Dangerous

If an old token remains arbitrarily usable for a period, an attacker holding a stolen copy can exploit it during that window. And if each use mints a brand-new successor, the server forks multiple token family branches.

Therefore, a grace period must never mean simply "keep accepting the old token for a while." Explicitly specify whether it returns the identical successor or mints a new one, how requests bind to client/session, whether idempotency keys or sender proofs are required, retry caps, and how reuse is logged.

### 8.3. Common Policies

| Policy | Behavior | Trade-off |
| --- | --- | --- |
| Strict single-use | First call succeeds; any later use of old token flags reuse | Simpler security, prone to concurrency/retry false positives |
| Idempotent retry | Recognized duplicate operation returns identical outcome | Better UX; requires securely persisting sensitive outcomes |
| Bounded grace | Permits limited retries within a narrow bound window | Absorbs network glitches, widens replay window slightly |
| Reauthentication | Outcome indeterminate; require fresh login | Safe and simple, adds user friction |

No default grace period suits all systems. If adopted, treat it as an explicit risk decision and test thoroughly against replay.

## 9. Reuse Detection and Revoking Token Families

### 9.1. Detecting Reused Refresh Tokens

Under strict rotation, the server records old tokens as consumed. If an old token reappears outside a recognized valid duplicate operation, it may indicate token cloning.

~~~text
RT-0 --valid refresh--> RT-1
  |
  +-- presented again by unknown operation
          |
          v
      reuse detected
          |
          v
      revoke family F
~~~

The server can revoke the family to block both the attacker and the legitimate client from using descendants of the exposed token. While disruptive to the session, it stops attackers from retaining access once detected.

### 9.2. Not Every Duplicate Proves Token Theft

Two requests from the same legitimate client look identical to an attacker replay. Differentiating signals include recorded operations, client/session and sender keys, retry windows, timing, and proof-of-possession where supported.

IP addresses and User-Agents are not reliable identity proofs: they change, are shared, or can be spoofed. Never rely solely on them to waive reuse detection.

### 9.3. Revoking the Family

When credible replay is detected:

1. Atomically mark the family revoked.
2. Block refreshes from any token in the family.
3. Log the security event and detection timestamp.
4. Invalidate associated sessions per policy.
5. Notify the user or prompt for re-login as appropriate.
6. Investigate the leak vector and inspect other sessions.

If token families are scoped per device, revoke only the affected family. If incident policy warrants broader containment, revoke all sessions of the subject.

### 9.4. Previously Issued Access Tokens May Remain Valid

Revoking a refresh token family does not automatically invalidate already issued stateless JWT access tokens. Access tokens stay valid until `exp` if resource servers verify only local signatures and claims.

Controls to bound impact:

- Keep access token TTLs short.
- Check session/family status or denylists at resource servers when fast revocation is required.
- Use introspection or shared revocation state.
- Bind tokens to sender keys where supported to limit stolen bearer replay.

Select online state-checking granularity based on revocation SLAs, latency budgets, fault tolerance, and operational cost.

## 10. JWT Refresh Tokens and Server-Side State

### 10.1. JWT Signatures Do Not Prevent Reuse

A refresh JWT can carry `jti`, `sub`, `iss`, `aud`, `exp`, and session/family metadata. The signature proves the issuer signed it and nobody altered it, not that it has never been spent.

For rotation and reuse detection to work, the server requires server-side state or equivalent synchronization:

- Persist `jti`/token identifiers and `active`/`consumed`/`revoked` status.
- Persist family/session IDs and the current active token.
- Record parent-successor links.
- Execute atomic state transitions.

Without persisted usage state, two concurrent requests can both verify a valid JWT and mint two successors. A purely stateless server cannot know a token was already spent earlier.

### 10.2. Opaque Refresh Tokens

One option is an opaque, random refresh token carrying no readable claims:

~~~text
client receives: random high-entropy token
server stores: hash(token), family_id, status, expiry, successor_id
~~~

The server hashes incoming tokens to look up state and rotate. Because opaque tokens carry no claims, all session data lives in the state store. Tokens must be random enough to be unguessable; hashes of high-entropy tokens can safely be stored instead of raw values.

### 10.3. Storing Token Identifiers vs. Full-Token Hashes

For refresh JWTs, you can store `jti` or a hash of the full token:

- Storing `jti` allows fast lookup, provided `jti` is random/unique and tokens cannot be forged.
- Storing a full-token hash verifies the exact credential presented while avoiding storing raw tokens.
- Combining `jti`, family ID, and hash can support both auditing and rotation.

Never store raw refresh tokens in databases without compelling justification and commensurate protections. If returning the identical successor on retry, keep encrypted responses in a dedicated short-retention idempotency store.

## 11. Distributed Systems and Multi-Region Deployments

### 11.1. Read Replicas Can Break Refresh Decisions

If Request A updates a token on the primary while Request B reads from a lagging read replica, B may still observe the token as active and attempt a second refresh.

Single-use decisions require sufficiently strong read consistency for current state. Never base token consumption solely on eventually consistent reads.

### 11.2. Multiple Regions

If the same token family can refresh across multiple regions, enforce a mechanism guaranteeing only one region wins:

- Write family state to a datastore with appropriate consistency.
- Partition/route each family to an owning home region.
- Use global transactions or compare-and-swap.
- Define clear rules for regional disconnects and failovers.

If two independent regions can both transition `ACTIVE -> CONSUMED` without synchronization, each region can mint conflicting successors.

### 11.3. Never Use Timestamps as Synchronization Keys

Timestamps, request arrival times, or machine clocks cannot decide race winners. Clocks drift and two requests can share identical timestamps.

Use monotonic versions/sequences, transactions, or compare-and-swap on authoritative state. Clocks exist for expiration checks and auditing, not concurrency exclusion.

### 11.4. Eventual Consistency for Auxiliary Data, Never Consumption Rights

Analytics, audit streams, and notifications can process asynchronously. However, deciding whether a token is active and consuming it must have a clearly consistent commit point.

Post-commit events can publish via a transactional outbox to update caches, metrics, and notifications. Never emit "rotation succeeded" events before the primary transaction commits.

## 12. Sender-Constrained Refresh Tokens

### 12.1. Binding Tokens to Clients

Sender-constrained tokens tie usage rights to a client's key or certificate, such as:

- Mutual TLS client certificates.
- Demonstrating Proof-of-Possession (DPoP).

On refresh, the server validates both the token and proof the client possesses the bound key. This reduces the risk of an attacker stealing just the refresh token string and using it from another host.

### 12.2. Sender Constraints Do Not Replace Rotation

Sender constraints do not eliminate all races:

- The same legitimate client can still fire two concurrent requests.
- A compromised device can leak both the token and the proof key.
- Lost-response retries still need idempotency or recovery policies.
- The server still needs family state and atomic transitions to prevent forked successors.

Thus, sender constraints mitigate external replay while rotation and synchronization remain essential.

### 12.3. Binding Idempotency to Proof Keys

With idempotent retries, require duplicate operations to match the same sender key thumbprint. A request carrying the same idempotency key under a different proof key must not receive the successor credential.

Never treat IP addresses or User-Agents as sender constraints; neither proves cryptographic key possession.

## 13. Handling Timeouts, Retries, and Unknown Outcomes

### 13.1. Distinguishing Pre-Commit vs. Post-Commit Failures

Clients often cannot tell whether the server committed before a request timed out:

| Actual State | Client Observation | Handling |
| --- | --- | --- |
| Server never processed | Timeout or dropped connection | Safe to retry the same operation per policy |
| Server committed, response lost | Timeout or dropped connection | Retry must match idempotency or use recovery flow |
| Server processed, transaction rolled back | Timeout or error | Retry may be allowed since old token stays active |

Never assume every timeout means "the server did nothing." That common misconception causes accidental refresh token reuse.

### 13.2. Retrying the Same Operation

When a client retries:

- Reuse the exact same idempotency key for that operation.
- Never mint a fresh operation ID for each network retry.
- Preserve the same client/session binding and proof key.
- Enforce bounded retry counts and timeouts.
- Stop retrying immediately if the server reports the token was revoked.

If the server lacks idempotency/recovery support, clients may need to prompt re-login on indeterminate refresh results—preferable to hammering with an old token.

### 13.3. Avoid Retrying Every Error

Distinguish errors carefully:

- Timeout/network failure: retryable under idempotency policy.
- `invalid_grant` from expired/revoked/consumed token: never retry blindly.
- Client authentication failure: never loop with the same bad credentials.
- Server unavailable: bounded backoff, keep session state indeterminate.
- Policy denial / reuse detected: halt refreshing and handle session per server guidance.

Never let an HTTP interceptor auto-refresh the refresh endpoint itself or spin in retry loops when newly issued access tokens are still rejected.

## 14. Example Secure Refresh Flow Design

### 14.1. Minimal State Schema

Illustrative data model:

| Record | Key Fields | Purpose |
| --- | --- | --- |
| Token family | `family_id`, `subject_id`, `client_id`, `status`, `current_token_id`, `version`, `expires_at` | Session state |
| Refresh token | `token_id`, `family_id`, `token_hash`, `status`, `issued_at`, `expires_at`, `consumed_at`, `successor_id` | Individual refresh token state |
| Idempotency operation | `client_id`, `family_id`, `operation_key_hash`, `request_fingerprint`, `result_ciphertext`, `expires_at` | Duplicate response recovery |

Conceptual model; other schemas are fine if they preserve the same invariants and atomicity.

### 14.2. Server-Side Pseudocode

~~~text
function refresh(request):
    policy = loadTrustedRefreshPolicy()
    require policy is valid

    presented = validateRefreshCredential(request.refreshToken)
    require presented is valid

    clientBinding = validateClientOrSenderProof(request)
    require clientBinding is valid

    operation = normalizeAndFingerprint(
        request.idempotencyKey,
        presented.tokenId,
        clientBinding,
        request.grantParameters
    )

    BEGIN TRANSACTION

    previousResult = findOperationForUpdate(operation.key)
    if previousResult exists:
        require previousResult.fingerprint == operation.fingerprint
        require previousResult.clientBinding == clientBinding
        require previousResult.notExpired
        response = decryptStoredResult(previousResult)
        COMMIT
        return response

    family = loadFamilyForUpdate(presented.familyId)
    token = loadTokenForUpdate(presented.tokenId)

    require family.status == ACTIVE
    if token.status == CONSUMED:
        revoke family atomically
        record reuse event
        COMMIT
        return DENY(invalid_grant)

    require token.status == ACTIVE
    require token.familyId == family.id
    require token is current token for family
    require token is not expired
    require clientBinding matches family

    successor = createNewRefreshCredential()
    accessToken = createNewAccessToken()

    atomically mark token CONSUMED
    insert successor record
    update family current token and version
    store encrypted idempotent response

    COMMIT

    return accessToken and successor
~~~

Abbreviated pseudocode illustrating transactions; production code must handle rollbacks, uniqueness conflicts, serialization failures, lock timeouts, and response encryption errors. If an operation key exists with a different fingerprint or client binding, never return the old credential.

If creating the operation record races with another refresh transaction, a unique constraint must pick one winner. The losing request reads the winning operation result after commit. If a token is already consumed without a matching valid operation, trigger reuse detection per policy rather than assuming a safe retry.

### 14.3. Client-Side Pseudocode

~~~text
function getValidAccessToken():
    if accessToken is still valid with safety margin:
        return accessToken

    if refreshOperation is already running:
        return await refreshOperation

    refreshOperation = startOneRefreshOperation()
    try:
        result = await refreshWithStableOperationId()
        atomicallyStoreNewCredentials(result)
        return result.accessToken
    catch error:
        if result is unknown because of network timeout:
            recoverOrRetrySameOperation()
        else:
            handleRefreshFailure(error)
    finally:
        clearRefreshOperation()
~~~

The client needs only one active refresh operation per session. When outcomes are unknown, retry with the exact same operation ID if supported by the server rather than spawning independent refresh operations.

When retrying business requests after refresh, evaluate business-level idempotency separately. A `POST` creating an order or transferring funds may already have executed even if the response dropped. Use separate idempotency keys for business actions or retry only when non-execution is proven; never reuse the refresh idempotency key to deduplicate business APIs.

### 14.4. Sequence Diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant AS as Authorization Server
    participant DB as State Store
    C->>A: Request 1 with expired access token
    A-->>C: 401
    C->>A: Request 2 with expired access token
    A-->>C: 401
    Note over C: Single-flight coalesces two refresh attempts
    C->>AS: Refresh RT-0 + operation key
    AS->>DB: Transaction consumes RT-0, creates RT-1
    DB-->>AS: Commit succeeded
    AS-->>C: New access token + RT-1
    C->>A: Retry Request 1 and 2 with new access token
    A-->>C: API responses
~~~

## 15. Common Mistakes and Fixes

| Mistake | Cause | Consequence | Fix |
| --- | --- | --- | --- |
| Every API request refreshes independently | Missing single-flight | Multiple requests send old RT concurrently | Coalesce refresh operations on client |
| Check active then update separately | Non-atomic transition | Two successors from one parent token | CAS/transaction/lock and DB constraints |
| In-process mutex only | Multiple server instances | Cross-instance race | Synchronize on authoritative datastore |
| Reading from lagging replicas | Eventual consistency | Consumed token still read as active | Strong consistency for refresh state |
| Response lost after commit | Client retries old token | False-positive reuse detection | Idempotency/recovery or reauthentication |
| Unbounded grace period | Trying to hide concurrency bugs | Long replay window for attackers | Bounded policy, client binding, and auditing |
| Unbound idempotency key | Treating key like a credential | Could serve results to wrong caller | Bind to token, family, client, and proof |
| Logging raw successors | Debugging convenience | Refresh credential leakage | Never log tokens; protect encrypted results |
| Revoking entire user on single device race | Families not scoped per session | Unnecessary global logout | Separate token families per session/device |
| Revoking only refresh tokens | Forgetting unexpired access tokens | Old access JWTs work until `exp` | Short TTL or revocation checks |
| Infinite retries | Failing to classify errors | Load spike and repeated `invalid_grant` | Bounded retries, backoff, stop on policy deny |
| Concurrent refreshes across regions | Lacking shared commit point | Forked token family branches | Strong consistency or partition ownership |

## 16. Design and Operations Checklist

### 16.1. Client Side

- [ ] One refresh coordinator exists per session/account.
- [ ] Concurrent requests hitting expired access tokens coalesce into one refresh operation.
- [ ] Multiple tabs/workers coordinate appropriately.
- [ ] Original requests retry within strict bounds after successful refresh.
- [ ] Network retries reuse the same operation ID if server supports idempotency.
- [ ] Raw refresh tokens are never sent over message buses or logged.
- [ ] Indeterminate unrecoverable refreshes trigger clean re-login handling.

### 16.2. Server Side

- [ ] Refresh tokens carry explicit state and token family/session associations.
- [ ] Rotation executes as an atomic state transition.
- [ ] At most one request can consume the current token.
- [ ] Successor creation and family update commit in the same transaction.
- [ ] Database constraints protect token lineage and active-token invariants.
- [ ] Reuse detection distinguishes recognized duplicate operations from independent reuse.
- [ ] Idempotency keys bind to token/client/session and request fingerprint.
- [ ] If returning identical successors on retry, stored results are encrypted with short retention.
- [ ] Any grace period is tightly bounded, justified, and tested against replay.
- [ ] Revoking a family blocks every refresh token belonging to it.
- [ ] Handling for previously issued access tokens is explicitly defined.

### 16.3. Distributed Infrastructure

- [ ] All server instances share the same atomic state-transition mechanism.
- [ ] Refresh flows never rely on lagging read replicas.
- [ ] Multi-region deployments have a clear synchronization point or region ownership.
- [ ] Distributed locks use bounded leases and fencing if employed.
- [ ] Transaction retry logic handles deadlocks and serialization failures safely.
- [ ] Rotation notifications emit only after commit, such as via transactional outbox.
- [ ] Metrics track duplicates, reuse, rotation conflicts, and family revocations.

## 17. Testing Race Conditions

### 17.1. Basic Concurrency Tests

Starting with one active refresh token:

1. Dispatch N concurrent requests carrying the same token.
2. Verify only one consumption transition succeeds.
3. Verify the family has only one current successor.
4. Verify no two child tokens are active.
5. Verify losing requests receive outcomes matching duplicate/reuse policy.

Verify invariants directly in the datastore, not solely from HTTP responses.

### 17.2. Lost-Response Tests

- Server commits successfully, then sever the connection before the response reaches the client.
- Client retries with the same operation key.
- Verify the server returns the stored outcome or executes the designed recovery policy.
- Verify no second successor is minted.
- Retry with a different operation key to confirm reuse detection fires.

### 17.3. Multi-Instance and Multi-Region Tests

- Route Request A to Instance 1 and Request B to Instance 2.
- Artificially slow transactions to widen the race window.
- Read from a lagging replica in test environments to prove refresh flows never consume stale state.
- Simulate expired lock leases while older requests keep running.
- Simulate regional failover mid-commit.
- Confirm constraints still enforce a single successor.

### 17.4. Security Tests

- Attacker replays a consumed token with mismatched client binding.
- Valid idempotency key paired with a different refresh token.
- Same refresh token paired with a different sender proof.
- Revoked token or expired family submitted.
- Old token submitted after the grace window closes.
- Verify logs contain zero raw refresh tokens or response credentials.
- Verify family revocation cannot be overwritten by an in-flight request.

### 17.5. Pass Criteria

- Never two successors considered current simultaneously.
- No code path bypasses `consumed`/`revoked` state checks.
- Legitimate retries do not fork unintended token branches.
- Independent replays are detected per policy.
- Failed requests never leave half-updated state.
- Dropped connections never leave clients holding uncommitted tokens or servers minting unpersisted tokens.

## 18. Common Misconceptions

**"Just having the client avoid concurrent refreshes is enough."** False. Clients crash, run multiple tabs, or get replaced; the server must enforce atomicity.

**"A single-server mutex is sufficient."** False when running multiple instances or multiple regions.

**"Two requests with the same token must be an attacker."** Not necessarily. They can be concurrent legitimate requests or a retry after a dropped response; clear duplicate/reuse policies are needed.

**"Longer grace periods are always friendlier."** False. Longer old-token acceptance windows widen attacker replay opportunities.

**"An idempotency key alone proves a request is valid."** False. It must be bound to the refresh token, family, client, and sender proof if used.

**"Signed JWTs need no state database."** False when single-use rotation and reuse detection are required. Signatures do not track prior consumption.

**"Revoking a refresh token immediately kills access tokens."** False for purely stateless offline-verified access JWTs.

**"Whichever timestamp arrives first wins."** False. Clocks across instances drift; use transactions, versions, or compare-and-swap.

**"If a response times out, the server definitely didn't process it."** False. The server may have committed while only the response was lost in transit.

## 19. Self-Check Questions

1. Why does refresh token rotation introduce races when multiple requests use the same token?
2. What is a token family and why should families be isolated per session/device?
3. Why does check-then-act fail to guarantee single-use?
4. Which invariants do compare-and-swap or transactions protect?
5. Why does an in-process mutex fail to prevent races across server instances?
6. Describe a scenario where the server commits RT-1 yet the client times out; how should retrying RT-0 be handled?
7. What do idempotency keys solve and why are they not authentication proofs?
8. How do grace periods cut false positives and what security risks do they introduce?
9. How does reuse detection revoke a token family?
10. Why do refresh JWTs still require server-side state for single-use rotation?
11. How can an eventually consistent read replica break refresh decisions?
12. How do sender-constrained tokens reduce replay without eliminating concurrency?
13. Does revoking a refresh token family immediately invalidate already issued access JWTs?
14. Which tests prove two successors can never be minted from the same parent token?

## 20. Standards and References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749), refresh token grant and `invalid_grant` errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009), revoking access tokens and refresh tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700), refresh token protection, rotation, and reuse detection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449), sender-constrained tokens via proof-of-possession.
- [RFC 6819 — OAuth 2.0 Threat Model and Security Considerations](https://www.rfc-editor.org/rfc/rfc6819), threat models and token risks.
