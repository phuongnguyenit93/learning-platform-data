# Concurrent Refresh Requests and Refresh Token Reuse Detection

## 1. Why Must Refresh Tokens Be Tested Under Concurrency?

Refresh tokens are used to obtain new access tokens when the current access token expires or needs renewal. Because refresh tokens typically have longer lifetimes and enable continuing login sessions, they are high-value credentials. If stolen, an attacker can use them to maintain access after the old access token expires.

A common design is **refresh token rotation**: on each successful refresh, the Authorization Server invalidates the old refresh token and issues a new refresh token. If an old refresh token is presented again, the server can treat it as a sign of credential duplication and revoke the associated token family.

This design creates a concurrency problem:

- Two refresh requests may arrive nearly simultaneously carrying the same refresh token.
- Multiple browser tabs or API requests may simultaneously notice the access token expired.
- A client may time out after the server already rotated the token successfully yet before receiving the response.
- A retry request may be mistaken for replay behavior.
- Multiple instances or regions may process the same refresh token.
- Reuse detection may end up revoking even the newly issued refresh token belonging to the legitimate session.

Therefore, testing solely with sequential single refresh requests is insufficient. You must test race conditions, retries after lost responses, atomicity of state updates, and token family revocation scope.

**Objective:** ensure a refresh token is consumed strictly according to defined semantics; issuing the successor and marking the old token must be consistent; reuse is detected; legitimate concurrent requests do not produce unpredictable states.

## 2. How Refresh Token Rotation and Reuse Detection Work

Under rotation, each refresh token may be used once to obtain its successor. The server tracks relationships among tokens within the same session or **token family**.

Basic success flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh token R1
    AS->>AS: Verify R1 is active
    AS->>AS: Mark R1 consumed
    AS->>AS: Create R2 linked to same family
    AS-->>C: New access token + refresh token R2
    C->>AS: Refresh token R2 on next renewal
    AS->>AS: Verify R2 and rotate to R3
    AS-->>C: New access token + refresh token R3
~~~

State can be visualized as:

~~~text
Family F:
  R1: CONSUMED -> R2: CONSUMED -> R3: ACTIVE
~~~

When R1 has already been consumed yet reappears in a new request, the server detects reuse:

~~~mermaid
flowchart TD
    A["Receive refresh token R1"] --> B["Look up token and family"]
    B --> C{"Is R1 still active?"}
    C -->|"Yes"| D["Consume R1 and issue R2"]
    C -->|"No, consumed/revoked"| E["Flag reuse"]
    E --> F["Revoke active refresh tokens in family"]
    F --> G["Require re-authentication per policy"]
~~~

RFC 9700 recommends Authorization Servers use sender-constrained refresh tokens or rotation for public clients to detect replay. When rotation detects reuse of an old refresh token, the server cannot tell with certainty which request is the attacker and which is the legitimate client; both parties may hold copies of the same credential. Consequently, policies typically revoke active refresh tokens in the family and require user re-authentication.

### Reuse Detection Is More Than Signature Verification

A refresh token may be an opaque random string or a JWT. Even if it is a validly signed JWT, the signature verifies only origin and integrity; it does not prove the token has never been used. Rotation requires server-side state recording that the token was consumed.

## 3. Token Family State Model

A storage model can track tokens by family and generation:

| Field | Meaning |
| --- | --- |
| `family_id` | Session/token family identifier |
| `token_id` | Refresh token record identifier |
| `token_hash` | Hash/HMAC of refresh token for lookup |
| `parent_token_id` | Previous token in the rotation chain |
| `replaced_by_token_id` | Replacement token issued |
| `generation` | Sequence number within family |
| `status` | ACTIVE, CONSUMED, REVOKED, or EXPIRED |
| `issued_at` | Issuance timestamp |
| `consumed_at` | Consumption timestamp |
| `expires_at` | Expiration timestamp |
| `client_id` | Bound client |
| `subject_id` | Session subject |
| `sender_key_thumbprint` | Key binding if sender-constrained |

Example:

~~~text
family_id = F-42

token_id = R1
generation = 1
status = CONSUMED
replaced_by_token_id = R2

token_id = R2
generation = 2
status = CONSUMED
replaced_by_token_id = R3

token_id = R3
generation = 3
status = ACTIVE
~~~

Storing raw refresh tokens is unnecessary. For high-entropy random tokens, the server can store one-way hashes for lookup; keyed HMAC adds protection if the database leaks. If storing issued responses for idempotent retries, encrypt them and enforce short retention because the response contains the new refresh token.

### States to Distinguish

- **ACTIVE:** usable for refreshing if all other checks pass.
- **CONSUMED:** already used to issue the next token.
- **REVOKED:** invalidated by logout, reuse, or policy.
- **EXPIRED:** past expiration time.

Never transition a CONSUMED token back to ACTIVE simply because a client retries. Use a dedicated idempotency mechanism if resending the same operation must be supported.

## 4. Race Condition When Two Requests Use the Same Refresh Token

Suppose a client sends two concurrent requests with R1:

~~~mermaid
sequenceDiagram
    participant C1 as Request A
    participant C2 as Request B
    participant AS as Authorization Server
    C1->>AS: Refresh R1
    C2->>AS: Refresh R1
    AS->>AS: Request A reads R1 = ACTIVE
    AS->>AS: Request B reads R1 = ACTIVE
    AS->>AS: A marks R1 CONSUMED
    AS->>AS: B also tries marking R1 CONSUMED
    Note over AS: Without atomic updates, both A and B may mint new tokens
~~~

If the server executes "read status → check ACTIVE → update CONSUMED" without a transaction or compare-and-swap, both requests can read ACTIVE before either updates it. The result can be two child refresh tokens minted from R1.

This breaks the single-successor invariant and renders reuse detection unreliable.

### Guarantees Required

1. Only one request may transition a token from ACTIVE to CONSUMED.
2. Only the request winning the consume step may mint a successor.
3. Consuming the old token and creating the new token must execute in the same transaction or equivalent atomic mechanism.
4. Losing requests must receive a defined outcome: reuse, duplicate/idempotent retry, or conflict.
5. Multiple instances and regions must obey the same atomicity rules.

## 5. Consume-and-Issue Must Be Atomic

One implementation uses a transaction with row locking or conditional updates. Conceptual logic:

~~~sql
BEGIN;

UPDATE refresh_tokens
SET status = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND status = 'ACTIVE'
  AND expires_at > CURRENT_TIMESTAMP;

-- Proceed only if exactly one row was updated.
-- Create successor and link to parent token in the same transaction.

INSERT INTO refresh_tokens (
    token_id,
    family_id,
    parent_token_id,
    generation,
    token_hash,
    status,
    issued_at,
    expires_at
) VALUES (
    :new_token_id,
    :family_id,
    :old_token_id,
    :next_generation,
    :new_token_hash,
    'ACTIVE',
    CURRENT_TIMESTAMP,
    :new_expires_at
);

UPDATE refresh_tokens
SET replaced_by_token_id = :new_token_id
WHERE token_id = :old_token_id;

COMMIT;
~~~

This is illustrative SQL pseudocode. Real systems must check affected row counts and roll back if not exactly one row updated. Enforce unique constraints or equivalent guards ensuring each parent token has at most one successor.

If the conditional update affects 0 rows, the server must read the latest state in an appropriate transaction to distinguish consumed, revoked, expired, or non-existent tokens. Never silently mint a second successor.

### Why Must the Transaction Include the Successor?

If the server commits marking R1 CONSUMED yet minting R2 fails in a separate transaction, the client loses its old token without receiving a new one. Conversely, creating R2 first while failing to consume R1 leaves an illegitimate active child alongside an active parent.

Consuming R1, creating R2, linking parent/child, and updating the family must commit as one logical unit. If any mandatory step fails, roll back the entire operation.

## 6. Outcomes of Two Concurrent Requests Under Each Policy

Multiple policies exist for handling the second request. Systems must pick explicit semantics and test that exact semantics.

| Policy | First Request | Second Request | Trade-Off |
| --- | --- | --- | --- |
| Strict rotation/reuse detection | Consumes R1, issues R2 | R1 is consumed so reuse triggers family revocation | Strong protection; legitimate concurrent requests may revoke the session |
| Idempotent retry | Consumes R1, issues R2, stores operation result | Matching operation ID recognized as retry and returns stored result | Requires secure response storage and retry binding |
| Client-side serialization | Client sends one refresh at a time | Other requests await first refresh outcome | Reduces races; server must still enforce atomicity |
| Bounded reuse grace | Issues R2 | May accept R1 within a brief policy window | Reduces race logouts yet weakens replay detection signal |

### Strict Rotation

This is the clearest semantics to test: only one request wins. When a second request presents R1 after R1 is consumed, the server treats it as reuse. On detecting reuse, the family may be revoked, including newly issued R2. Request A may have received a successful response, yet its new token stops working.

This behavior can log out legitimate users when apps fire parallel refreshes. Therefore, avoid parallel refreshes on the client and test race handling on the server.

### Bounded Grace Windows

Some systems permit a short grace window for network retries or concurrency. This is a trade-off, not a default anti-replay guarantee. If the server accepts R1 multiple times within a grace window without request binding, attackers can exploit that exact window.

If using a grace window, bound duration tightly, bind to client/operation, return only the already-minted result upon proper retry proof, and monitor reuse counts. Never silently mint multiple independent successors from the same old token.

## 7. Clients Must Coordinate Refreshes to Avoid Parallel Sends

Servers must always enforce atomicity because clients cannot be trusted to serialize properly. Still, clients can eliminate most accidental races.

### Single-Flight Refresh

When multiple API calls detect an expired access token simultaneously, the client should initiate a single refresh operation. Other calls await that shared outcome rather than hitting the token endpoint independently with the same refresh token.

~~~text
if refreshInProgress:
    await existingRefreshOperation
else:
    start one refresh operation
    publish its result to waiting requests
~~~

Once refresh succeeds, the client atomically updates both current access and refresh tokens before releasing waiting requests.

### Multiple Tabs or Windows

Single-flight within one tab is insufficient if multiple tabs share a session and refresh token. Use platform-appropriate cross-tab coordination, such as shared locks, shared workers, or refresh-state broadcasts. Tabs must learn when the active token has rotated and stop sending superseded tokens.

If each device maintains its own refresh token family, avoid inadvertently sharing the same refresh token across devices. Separating families per session/device limits revocation blast radius and simplifies investigations.

### The Client Must Never Be the Sole Defense

Clients can have bugs, be modified, or be controlled by attackers. The server must still enforce atomic consumption, reuse detection, binding, and family revocation per policy. Client coordination merely minimizes accidental concurrency errors.

## 8. Timeouts After the Server Already Rotated the Token

A tricky case occurs when the server commits R1 → R2 yet the response is lost on the way back to the client:

1. Client sends R1.
2. Server consumes R1 and creates R2.
3. Transaction commits successfully.
4. Response carrying R2 is dropped or client times out.
5. Client knows only R1 and retries.

If retried with R1 as a fresh request, the server sees an already-consumed token and may revoke the family. A legitimate client gets logged out even though the first refresh succeeded.

This is an **ambiguous outcome**: the client does not know whether the server committed.

### Handling via Idempotency Keys

The client can generate a random operation ID for one logical refresh and keep that ID when retrying the same operation. The server stores results under a composite key such as:

~~~text
idempotencyKey = hash(
    familyId
    + clientBinding
    + operationId
    + oldRefreshTokenId
)
~~~

When the first request succeeds, the server persists the operation state and protected response. If the exact same operation ID, old token, and client binding retry within the allowed window, the server can return the stored result instead of rotating again.

Critical conditions:

- The same operation ID must never be reused with another token or different payload.
- The operation record must be written atomically within the rotation transaction.
- Stored responses containing new refresh tokens must be encrypted at rest and purged after a short TTL.
- Operation IDs must be unpredictable and bound to client/session.
- An idempotency key alone does not authenticate the sender; sender constraints or client authentication remain necessary per threat model.
- A request using R1 with a new operation ID is not an idempotent retry; it must go through reuse policy.

Without idempotent retries, a post-commit timeout forces re-authentication. That is a simpler design, provided it is clearly reflected in UX and operations.

## 9. Detecting Reuse and Revoking Token Families

When the server receives a refresh token that is CONSUMED, REVOKED, or superseded, it may indicate replay. Under strict rotation, the server should:

1. Identify which family the token belongs to.
2. Record the reuse event with timestamp and safe context.
3. Revoke currently ACTIVE refresh tokens in the family.
4. Prevent any subsequent token in the family from refreshing.
5. Return an appropriate error, typically `invalid_grant` at the OAuth token endpoint.
6. Emit an audit event without logging raw refresh tokens.
7. Require the client to repeat authorization or login per policy.

~~~text
if presentedToken.status == CONSUMED:
    mark family as REVOKED
    revoke all ACTIVE refresh tokens in family
    emit RefreshTokenReuseDetected
    return invalid_grant
~~~

Family revocation must also be atomic or check a family-level state on every refresh request. Revoking only the presented token while missing a racing successor lets attackers keep using the successor.

### Revocation Scope Must Be Explicit

Reuse detection typically revokes the related refresh token family without automatically invalidating every previously issued access token. Self-contained access tokens may remain accepted by Resource Servers until `exp`, unless the architecture implements introspection, denylists, session checks, or additional access-token revocation.

Never claim "revoking the family" immediately invalidates all access tokens if the architecture does not enforce such checks.

## 10. Separating Token Families by Session or Device

A user may sign in on multiple devices. If all refresh tokens share one family, reuse on one device revokes sessions on every device.

Usually, maintain a separate family per login session or client instance:

~~~text
User U
  ├── Device A -> Family FA -> R1 -> R2 -> R3
  ├── Device B -> Family FB -> R1 -> R2
  └── Device C -> Family FC -> R1
~~~

When Family FA is revoked due to reuse, Families FB and FC can keep working unless policy mandates account-wide revocation. Upon broad account compromise, the system can expose a separate revoke-all-sessions action.

Verify exact scoping:

- Logging out one device revokes only its corresponding family.
- Reuse in one family does not inadvertently revoke unrelated families.
- Disabling an account or handling a security incident can revoke all families per policy.
- Refresh tokens cannot be transferred to another client or device binding.

## 11. Sender-Constrained Refresh Tokens

Rotation detects reuse via usage state, yet if an attacker steals a refresh token prior to its first use, the attacker may use it first. The server issues a successor to the attacker and detects reuse only when the real client later presents the old token.

One mitigation is binding refresh tokens to the client or client key:

- **mTLS:** token bound to client certificate; refresh requests must prove possession of the matching private key.
- **DPoP:** client sends proofs signed with the bound private key per profile.
- **Client authentication:** for confidential clients, authenticate clients per OAuth configuration.

Sender constraints reduce usability of stolen standalone tokens. They do not replace rotation or token-state validation. If an attacker compromises both the token and private key, or controls the legitimate endpoint, risk remains.

## 12. Do JWT Refresh Tokens Solve Concurrency Automatically?

No. A JWT refresh token can carry `jti`, `iat`, `exp`, `sub`, and other claims, yet a signature does not provide one-time-use semantics. Two requests sending the same JWT both pass signature verification unless the server looks up state.

When using JWTs as refresh tokens, the server still needs server-side state to:

- Map the token to its family.
- Know whether it is ACTIVE, CONSUMED, or REVOKED.
- Perform atomic consumption.
- Link old tokens to successors.
- Detect reuse and revoke families.
- Enforce client/sender bindings.
- Support logout and revocation.

Opaque random refresh tokens are often simpler for rotation because clients do not parse claims and servers can look them up by hash. If choosing JWTs, never treat them as stateless refresh credentials when rotation and reuse detection demand state.

## 13. Concurrency Testing: Test Matrix

Tests must control request timing so two threads genuinely race, rather than firing two requests sequentially and hoping for overlap.

| Scenario | Setup | Outcome to Verify |
| --- | --- | --- |
| Normal sequential refresh | Use R1 once, then R2 | R1 consumed, R2 active, next refresh issues R3 |
| Sequential reuse | Use R1 successfully, then resend R1 | Reuse detected and family revocation enforced |
| Two concurrent requests, same R1 | Synchronize with barrier so both start together | Exactly one rotation commits; second follows strict/idempotent policy |
| Two instances handling R1 | Route requests to two different nodes | Cannot mint two active successors |
| Two regions handling R1 | Send requests across two regions | Global/partition strategy ensures single outcome |
| Client retry with same operation ID | Drop first response, retry with same ID | Returns stored result, no second rotation |
| Retry with new operation ID | R1 already consumed, resend with new ID | Classified as reuse per policy |
| Same idempotency key, different payload | Alter client binding or request data | Reject conflict, never return old result |
| Failure before transaction commit | Inject error while creating successor | Roll back; R1 retains valid state |
| Failure after commit before response | Drop response post-commit | Retry handled properly per idempotency policy |
| Reuse after family revocation | Use revoked successor | Reject, mint no new tokens |
| Reuse in isolated family | Use old token of device A, check device B | Family B keeps working if policy isolates sessions |
| Wrong client binding | Use refresh token from another client/device | Reject and log security event |
| Wrong sender proof | Use token with different DPoP key/certificate | Reject proof/token binding |
| Expired or logged-out token | Refresh token no longer active | Reject, create no successor |
| Replay store/database unavailable | Fault dependency during refresh | Refuse refresh when atomic state check/write fails |

### Verify Invariants After Each Test

After tests finish, check database invariants:

- Each parent token has at most one successor.
- A family has at most one ACTIVE refresh token under linear rotation.
- CONSUMED tokens never revert to ACTIVE.
- REVOKED tokens can never issue successors.
- Once a family is REVOKED, no ACTIVE token in it can refresh.
- An operation ID maps to only one request fingerprint and one outcome.
- Timed-out requests never create two successor tokens.
- Reuse in one family never affects isolated sibling families.
- Audits contain no raw refresh tokens or response credentials.

## 14. Deterministic Race Condition Testing

A strong concurrency test creates a deterministic execution schedule:

1. Create a family and refresh token R1.
2. Prepare two independent client requests carrying R1.
3. Place a barrier immediately before the consume step so both requests arrive at the contention point together.
4. Release both requests.
5. Collect HTTP responses and database state.
6. Verify only one transaction created a successor.
7. Verify the second request followed configured policy.
8. If reuse revoked the family, confirm the minted successor can no longer refresh.
9. Repeat across multiple runs, multiple instances, and concurrent load.

Never assert merely "one request returned 200 and one returned 400." Inspect storage and family state because bugs can make responses look clean while creating two successors in the database.

### Testing Lost-Response Errors

To simulate post-commit timeouts, the test harness must block or drop the response after the transaction commits. Then have the client retry as it would in production:

- Same operation ID if idempotency is supported.
- New operation ID if the client did not retain the ID.
- No idempotency key if the protocol does not support it.

Outcomes must match published semantics. Clients must never accidentally mint multiple successors, nor must servers silently accept unlimited replays.

## 15. Observability and Auditing for Refresh Reuse

When reuse is detected, capture diagnostic context without logging raw refresh tokens.

Useful audit fields:

- Event type: `REFRESH_TOKEN_ROTATED`, `REFRESH_TOKEN_REUSE_DETECTED`, `TOKEN_FAMILY_REVOKED`.
- Internal family ID and token record ID.
- Subject/client alias per data policy.
- Pseudonymized device/session identifier where appropriate.
- Handling region/instance.
- Generation and before/after statuses.
- Request timestamp and token consumption timestamp.
- Idempotency/retry classification outcome.
- Correlation/request ID.

Never log raw refresh tokens, access tokens, Authorization headers, or responses containing credentials. If token correlation is needed, use an HMAC fingerprint with a dedicated logging key and protect fingerprints as linkable data.

Monitor metrics:

- Successful refresh count.
- Concurrent refresh requests and conflict counts.
- Reuse detections by client/region.
- Families revoked due to reuse.
- Post-timeout refresh retry rate.
- Post-commit response timeout rate.
- Database/lock/transaction error counts.
- Count of families with more than one ACTIVE token — critical invariant violation alert.

Never use unbounded-cardinality subject, family ID, or token ID values as metric labels. Use aggregations or bounded dimensions.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading state then updating separately | Two requests can both consume the token | Atomic conditional update/transaction |
| Consuming old token and minting successor in two transactions | Lost tokens or orphaned active tokens | Commit entire rotation chain in one transaction |
| Missing unique successor constraint | One parent token spawns multiple children | Database constraints and invariants |
| Testing only sequential refreshes | Misses races across tabs, instances, or regions | Barrier concurrency and multi-node tests |
| Retrying old token post-timeout as fresh request | Mistaken for reuse and revokes family | Idempotency operation IDs or re-authentication |
| Accepting old tokens in unbounded grace window | Gives attackers extra replay window | Bound window and bind client/operation |
| Revoking only old token, not the family | Attacker's successor remains valid | Revoke entire family per policy |
| Revoking family without cross-region sync | Other regions keep accepting successor | Consistent family state and explicit propagation |
| Assuming JWT signatures stop reuse | Same JWT verifies repeatedly | Persist server-side rotation state |
| Sharing one family across all devices | One device logs out all devices | Isolate families per session/device |
| No multi-tab coordination | Legitimate refreshes trigger reuse detection | Single-flight and cross-tab coordination |
| Logging raw refresh tokens for debugging | Credentials exposed in logs | Log safe IDs/fingerprints only |
| Assuming family revocation invalidates access tokens immediately | Self-contained access tokens remain valid until exp | Use introspection/denylist/session checks for fast revocation |

## 17. Implementation and Testing Checklist

**Rotation and State**

- Each refresh token has an explicit identifier and status.
- Each rotation produces at most one successor.
- Consuming the old token and issuing the new token commit atomically.
- Token families are scoped appropriately per session/device.
- CONSUMED/REVOKED tokens can never mint new successors.
- Reuse detection revokes the entire family per policy.
- Raw refresh tokens are not stored if hashes/HMACs suffice for lookup.

**Concurrency and Retries**

- Clients use single-flight to avoid parallel refreshes within a session.
- Cross-tab/window coordination exists where tabs share a session.
- Servers enforce protection via transactions/conditional updates.
- Second-request semantics are explicit: reuse, idempotent retry, or grace policy.
- If idempotency is supported, operation IDs bind to old token, client binding, and request fingerprint.
- Cached retry responses are encrypted with strict retention and access controls.
- Pre-commit and post-commit timeouts are tested.
- Multi-instance and multi-region concurrent consumption are tested.

**Reuse, Revocation, and Client Binding**

- Reuse is detected and audited without logging raw tokens.
- Family revocation is enforced consistently across regions.
- Refresh token revocation is distinguished from access token revocation.
- Sender-constrained refresh tokens are used where required by the threat model.
- Client/device binding and DPoP/mTLS proofs are verified when used.
- Clear re-authentication workflow exists after family revocation.

**Testing and Operations**

- Test matrix covers sequential reuse, simultaneous refresh, retries, lost responses, rollbacks, and region races.
- Database invariants are asserted, not just HTTP status codes.
- Refresh success, reuse rate, family revocations, and transaction conflicts are monitored.
- Alerts fire whenever a family holds multiple ACTIVE tokens.
- Refresh tokens, access tokens, and credential responses are never logged.
- Client behavior on `invalid_grant` is documented and avoids refresh loops.

**Remember:** rotation is trustworthy only when the server atomically consumes the old refresh token and mints at most one successor. Two concurrent requests with the same token can race; post-commit timeouts can make retrying clients look like replays. Coordinate single-flight on clients, enforce transactions on servers, and define explicit idempotent-retry or strict-reuse policies. Upon reuse detection, revoke the token family per policy while remembering self-contained access tokens may remain valid until expiration unless separate revocation checks exist.

### Reference Standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** refresh token grant, token endpoint, and `invalid_grant` error.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting refresh tokens for public clients, rotation, and replay detection.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens and proof-of-possession.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate binding.
- **RFC 7519 — JSON Web Token (JWT):** JWT claims; signatures do not confer one-time-use state.
