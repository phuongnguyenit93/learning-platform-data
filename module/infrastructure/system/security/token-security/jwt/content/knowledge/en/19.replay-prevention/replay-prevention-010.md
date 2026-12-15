# Trade-Offs Between Replay Prevention, State, and Availability

## 1. Why Does Replay Prevention Always Have a Cost?

A JSON Web Token (JWT) with a valid signature can be sent multiple times during its validity period. With bearer tokens, whichever party obtains the token can generally use it until it expires or is rejected by the system. A signature protects integrity and signing source; it does not automatically prove the token has never been used before.

This is the **replay attack** problem: an attacker captures a valid message, proof, or token and replays it to make the system repeat an action. Replay may aim to:

- Reuse a stolen access token to call an API.
- Re-send a signed or authenticated request.
- Re-redeem an already-used authorization code or refresh token.
- Repeat a business operation such as transferring money, creating an order, or confirming a transaction.

To detect whether a value was used previously, a system normally has to remember state indicating it has seen it. This creates a trade-off:

- **Less state:** lower storage and latency, yet harder to detect reuse of the same token/proof.
- **More state:** more accurate replay detection, yet requires data stores, cross-instance synchronization, and handling when the state store is unavailable.
- **Higher availability:** can continue processing when the state store fails, yet the risk of accepting replays increases if checks are skipped.

No single mechanism fits every type of replay. Identify which action requires protection, the consequences of repetition, how long replay can occur, and the level of availability the system must sustain.

## 2. Distinguishing Three Types of Replay

Concepts often grouped under replay prevention actually target different goals:

| Type | What the Attacker Replays | Defense Goal |
| --- | --- | --- |
| Bearer token replay | Stolen access token or refresh token | Prevent unauthorized parties lacking rightful token possession from using it |
| Proof/request replay | A signed proof, nonce, or authenticated request | Prevent the same proof/request from being accepted multiple times or outside its allowed time |
| Business operation replay | A previously submitted business request | Prevent duplicate business effects like charging money or creating an order twice |

A mechanism protecting only one layer may leave the other two exposed. For example:

- DPoP can bind an access token to proof-of-possession and detect replayed proofs, yet does not automatically ensure a payment action is posted only once.
- An idempotency key can prevent an order creation request from executing twice, yet does not prove the accompanying access token was not stolen.
- Short-lived JWTs shrink the window for using an exposed token, yet do not prevent the token from being reused multiple times within that window.

The design must state explicitly which type of replay is being prevented and at which layer.

## 3. Why Do Pure JWTs Not Automatically Detect Used Tokens?

Signed JWTs are typically verified using data inside the token and trusted keys. Two requests carrying the same token have identical content and identical signatures. If the token remains unexpired, has valid issuer/audience, and meets other conditions, the verifier has no information inside the token itself to know the second request is a replay.

Example:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.payments.example.org",
  "exp": 1893456900,
  "jti": "token-83af",
  "scope": "payments:submit"
}
~~~

The **jti** claim provides an identifier for the JWT. It does not automatically create one-time-use behavior. If the resource server does not store or check `jti` state, the same token can be sent repeatedly.

Time claims do not prevent replay on their own either:

- **exp** limits when a token ceases to be accepted.
- **nbf** limits when a token begins taking effect.
- **iat** indicates issuance time.
- **jti** identifies the token.

They are helpful for time bounds, auditing, and lookup, yet do not replace a duplicate-use detection mechanism. To make a JWT single-use, the system must enforce used state or an equivalent mechanism.

## 4. Replay Prevention Mechanisms and Their Costs

| Mechanism | State Required | Anti-Replay Capability | Cost/Limitations |
| --- | --- | --- | --- |
| Short-lived access token | Not necessarily | Reduces time window available for replay | Replay can still occur within lifetime |
| Denylist by `jti` | Yes, for revoked tokens | Rejects flagged tokens | Requires state lookup and synchronization |
| One-time token/nonce | Yes, used or pending state | Can accept strictly once | Requires atomic write operations |
| Replay cache for proofs | Yes, seen proof identifiers | Rejects duplicate proofs within window | Consumes memory, latency, and consistency |
| DPoP | May require server-side replay cache/nonce | Binds token to key and detects proof replay | Client must manage keys; server needs extra validation |
| mTLS certificate-bound token | Binding state/certificate config | Isolated stolen tokens are hard to use | Does not stop repeated requests from a valid key holder |
| Refresh token rotation | Yes, token/family state | Detects reuse of old refresh tokens | Requires storing state and handling concurrent requests |
| Idempotency key | Yes, operation result | Prevents duplicate business effects | Requires storing results and transaction handling |

Do not turn on every mechanism for every endpoint. Choose according to the value being protected and the consequences of replay.

## 5. Short-Lived Access Tokens: Shrinking the Window, Not Guaranteeing One-Time Use

Reducing access token lifetimes is a straightforward way to limit how long a stolen token remains valuable. If a token lives only a few minutes, an attacker has less time to exploit it.

Advantages:

- No per-request replay cache required.
- No state write incurred on every usage.
- Scales easily when multiple resource servers verify independently.
- Bounds exposure time when a token leaks.

Limitations:

- The exact same token can still be used multiple times before expiring.
- Tokens can be replayed immediately after issuance.
- Stolen tokens remain valid within the active window.
- Overly aggressive TTL reduction increases refresh frequency, authorization server load, and refresh failure risk.

For instance, a 5-minute access token does not mean a payment request executes only once. It only means the token stops being accepted after that window. If business logic must prevent duplicate payments, add controls at the operation layer.

## 6. Replay Caches and Proof Identifiers

### 6.1. Operating Principle

A replay cache stores identifiers of accepted tokens/proofs during a time window. Upon receiving a new proof:

1. Verify structure, signature, and proof bindings.
2. Derive the unique identifier, such as `issuer` + `key thumbprint` + `jti`.
3. Perform an atomic insert-if-absent operation.
4. If the identifier is absent, store it until the end of the replay window and proceed.
5. If the identifier already exists, reject the proof as a suspected replay.

The check-then-write step must be atomic. If two concurrent requests both read that the identifier is absent before either writes to the cache, both can be accepted. A compare-and-set, unique constraint, or atomic add primitive ensures only one request wins.

### 6.2. Choosing Cache Identifier Keys

Do not use raw `jti` alone if multiple issuers or proof types could produce overlapping values. Cache keys should be built from profile-appropriate identifying elements, for example:

~~~text
replay-key = issuer || proof-key-thumbprint || jti
~~~

For DPoP, the server must follow RFC 9449 rules on proof JWTs, including proof identifier and public key thumbprint. For other protocols, choose namespaces and identifiers per the corresponding profile.

A hash of the replay key can be stored instead of raw identifying data if that reduces sensitive exposure in caches/logs. Hashing does not replace requirements for namespacing, uniqueness, and retention duration.

### 6.3. Replay Cache TTL

Entries must persist long enough to cover the window during which a proof can be accepted. This duration depends on:

- Proof validity duration.
- Allowed clock skew.
- How the server validates `iat`/nonce.
- Request transmission latency and legitimate retries.
- When the token/proof ceases to be accepted.

If entries are deleted too early, the same proof could be replayed after its cache entry expires while still passing time checks. If entries are kept too long, memory usage grows and state persists longer than necessary.

Once a proof is recorded as used, it must remain treated as consumed even if downstream business processing fails. A client wishing to retry must build a fresh proof with a new identifier. If the business operation must preserve identical intent across retries, use a dedicated idempotency key for that operation. Thus, the new proof proves a fresh request while the idempotency key keeps side effects from repeating.

## 7. DPoP and Nonces: Binding Requests to the Client's Key

Demonstrating Proof of Possession (DPoP) per RFC 9449 adds a proof JWT signed by the client with a private key. The resource server checks the proof and its link to the access token, request method, and URI.

Proofs typically contain details such as:

- **jti:** unique identifier of the proof.
- **htm:** HTTP method.
- **htu:** HTTP target URI per DPoP rules.
- **iat:** proof creation timestamp.
- **ath:** hash of the access token when the proof accompanies an access token.
- **nonce:** server-issued nonce, if required by the server.

The server verifies the proof signature using the public key embedded/referenced in the header per profile, checks method/URI, time, token binding, and nonce conditions. To detect the same proof being replayed, the server can record `jti` in a replay cache for an appropriate window.

With DPoP-bound access tokens, the resource server also compares the thumbprint of the key in the proof against the token's confirmation info (typically `cnf.jkt` per RFC 9449). Verifying the proof signature without verifying this binding fails to prove the proof came from the key bound to the access token.

### 7.1. DPoP Is Not an Automatic Anti-Replay Switch

Checking only the DPoP proof signature is insufficient. If the server skips checking time, method, URI, access-token hash, and nonce when required, proofs can be used out of context. Without detecting used proof `jti` values, valid proofs can be re-sent within the acceptance window.

Server nonces strengthen replay protection by requiring proofs to attach to a fresh server-issued value. Nonces must be managed per protocol, carry expirations, and be checked against the right client/session or request context. Nonces are not long-term secrets and do not replace the remaining checks.

### 7.2. Where Do DPoP and Replay Caches Place State?

DPoP binds tokens to the client's key, so stealing only the access token is normally insufficient to use it. However, if an attacker obtains both the private key or a valid proof, they can still attempt to replay the proof within the allowed window.

A replay cache detects previously seen proofs, while a nonce lets the server demand fresh proofs. Both may require state and distribution across instances. Weigh latency, consistency, and failure behavior when the nonce/replay store errors.

## 8. mTLS Certificate-Bound Access Tokens

With certificate-bound access tokens per RFC 8705, the authorization server links the token to a client certificate. The resource server verifies that the client on the TLS connection holds the certificate matching the binding info inside the token.

This reduces the usability of an isolated stolen token from another device or client lacking the certificate's private key.

However, mTLS binding does not automatically ensure an authenticated request executes only once. A legitimate client holding the certificate and token can still submit the same operation multiple times. If one-time-use or duplicate-payment prevention is needed, nonces, replay state, or idempotency at the appropriate layer are still required.

## 9. Refresh Token Rotation and Reuse Detection

Refresh tokens typically live longer than access tokens and carry high value because they can mint new access tokens. OAuth 2.0 Security Best Current Practice (RFC 9700) describes refresh token protections for public clients, including sender-constrained refresh tokens or refresh token rotation with reuse detection.

With rotation:

1. Client submits the current refresh token.
2. Authorization server verifies the token and session/family state.
3. Server invalidates the old refresh token and issues a new refresh token.
4. If the invalidated old refresh token reappears, it may indicate the token was copied and used concurrently.
5. Server can revoke the entire token family or related session per policy.

### 9.1. Trade-Offs of Rotation

Rotation detects replay of an already-used refresh token, yet requires server-side state to track which token is active and relationships across the family.

One operational issue is concurrent requests: a client may fire two refresh requests nearly simultaneously due to retries, multiple tabs, or multiple processes. One succeeds and invalidates the old token; the other arrives with the old token and may look like reuse. Clients must synchronize refreshes to avoid unintended duplicate submissions.

Reuse policies must balance security and UX:

- Revoking the entire family provides strong containment when token copying is detected.
- A grace period can reduce false positives from concurrent requests, but extends how long old tokens remain accepted.
- Allowing old tokens to be reused indefinitely defeats replay detection.

Do not add a grace period arbitrarily if the profile or security policy forbids it. If used, strictly bound its duration, count, conditions, and observability.

## 10. Business-Layer Anti-Replay: Idempotency

Preventing token replay and preventing duplicate business execution are two separate problems. A valid access token can be used across many different requests; that is normal. Yet a payment creation request resent due to a timeout can produce duplicate effects if the API lacks idempotency handling.

An API can accept a client-generated idempotency key for an operation:

~~~http
POST /payments
Authorization: Bearer <access-token>
Idempotency-Key: 6c7f2f7b-7b72-4a10-9c9f-1f6f1b1f2a20
Content-Type: application/json
~~~

The server stores the key alongside principal/client, endpoint, request content hash, and processing outcome:

- First time: atomically create an in-progress record, execute the operation, and save the result.
- Same key, same content: return the previous result or in-progress status.
- Same key, different content: reject because the key was improperly reused.
- New key: process as a new operation.

### 10.1. An Idempotency Key Is Not Authentication Proof

Idempotency keys are typically client-generated and can be guessed, copied, or replayed. They only help identify a single logical operation within a defined scope. The server must still authenticate tokens, check permissions, and bind keys to principal/client, endpoint, and request data.

Do not use an unnamespaced global idempotency key. Two different users might accidentally or intentionally use the same key string; scope must include identity and operation type.

### 10.2. Idempotency and Transactions

To keep two concurrent requests from both executing side effects, registering the idempotency key and transitioning business state must be atomically synchronized or guarded by proper locks/unique constraints. If side effects happen in external systems, design retries, outbox/inbox patterns, or reconciliation so external uncertainty does not trigger duplicate effects.

Idempotency does not mean every HTTP request is transmitted only once. It means multiple transmissions of the same logical request produce controlled outcomes per API contract.

Idempotency keys protect only within the scope and duration the server retains state. Deleting records too soon can cause a late retry to look like a new operation. Choose retention periods based on retry/reconciliation windows and specify expiration handling. For external system side effects, an idempotency key alone does not guarantee cross-system exactly-once execution; transactions/outbox/inbox, receiver deduplication, or reconciliation workflows are needed.

## 11. Distributed State: Consistency or Availability?

Replay prevention often requires multiple instances to know whether a proof/token has already been used. If each instance keeps a separate in-memory replay cache:

- The first request hits instance A and is recorded.
- A replayed request hits instance B, which does not see A's entry.
- Both instances may accept the same proof.

Using a shared state store shares results across nodes, yet introduces a network dependency and an availability concern.

### 11.1. Strong Consistency vs. Eventual Consistency

| State Storage Approach | Advantages | Risks |
| --- | --- | --- |
| Per-instance local memory | Low latency, no network dependency | Misses replays routed to other instances |
| Shared store with atomic/strong consistency | Instances jointly detect first use | Latency, cost, and dependency on state store |
| Eventual consistency replication | Can improve availability and regional scaling | Two regions may both accept a replay before syncing |
| Sharding by identifier | Distributes load and pins key to one shard | Requires stable routing and shard-failure handling |

For high-risk operations, eventual consistency can leave a window where the same proof is accepted in two regions. If global one-time-use guarantees are required, use atomic write-authority mechanisms or consistent coordination.

### 11.2. Partitions and Network Failures

When a resource server cannot reach the replay store, it must decide:

- Reject requests until replay checking recovers.
- Allow requests through without replay checks.
- Fail over to a backup region/service with identical consistency guarantees.

No option is free. Rejecting reduces availability; skipping checks weakens replay prevention. The choice must reflect business consequences and security requirements, not merely reducing error rates.

## 12. Fail-Closed or Fail-Open?

**Fail-closed** means that when replay state cannot be verified, the system rejects or pauses the operation. **Fail-open** means the system proceeds even though the replay check could not run.

| Operation Type | Typical Direction | Rationale |
| --- | --- | --- |
| Payments, transfers, admin privilege grants | Fail-closed or fall back to controlled workflow | Replay can cause direct damage |
| Redeeming one-time codes, credential resets | Fail-closed | Reuse can take over accounts or bypass verification |
| Low-sensitivity read APIs with short-lived bearer tokens | May accept bounded risk per threat model | Replay creates no side effects and token window is short |
| Telemetry or events deduplicable downstream | Can proceed with compensating deduplication | Recoverable/reconcilable later |
| Refresh token rotation | Fail-closed when family state cannot be determined | Accepting stale tokens risks missing reuse |

These are risk-based guidelines, not absolute rules. For instance, a sensitive data-reading API may still require fail-closed if token replay causes severe data leaks.

### 12.1. Distinguishing Infrastructure Failures from Confirmed Replay

Do not turn every cache error into a conclusion that a token was replayed. The system must distinguish:

- **Replay detected:** identifier already exists; reject per policy.
- **Replay store unavailable:** cannot verify; apply defined fail-open/closed behavior.
- **Invalid proof:** wrong signature, nonce, time, or binding.
- **Duplicate business request:** idempotency key already exists and is handled per contract.

Separate logs and metrics help operations distinguish real security events from infrastructure dependency failures.

## 13. Estimating State Costs

The number of live entries in a replay cache depends on traffic and the anti-replay window. Simple estimate:

~~~text
Concurrent entries ≈ proofs/requests per second × retention duration (seconds)
~~~

For example, if a system receives 1,000 proofs per second and retains each identifier for 120 seconds, the cache may need to hold roughly 120,000 active entries, before accounting for metadata, replication, indexes, and data store overhead.

Actual cost also depends on:

- Key/value size and index structure.
- Number of replicas.
- Rate of retries and expired proofs.
- Partitioning and load distribution.
- Retention time after token/proof expiration.

Ways to reduce costs:

- Retain entries strictly for the required window plus controlled clock skew.
- Enable replay caches only on endpoints/proofs requiring them.
- Use compact identifiers or namespaced hashes.
- Shard by stable identifiers.
- Use automatic TTLs and monitor memory pressure.
- Cap proof sizes and generation rates to defend against cache exhaustion.

Bloom filters can help quickly pre-filter certain cases, yet carry false positives and are unsuitable as the final authority for high-value operations without exact verification. Never treat probabilistic structures as absolute one-time-use guarantees.

## 14. Clock Skew, Time, and Replay Windows

Proofs with timestamps are typically accepted within a time window. If node clocks drift apart, one node might view a proof as valid while another considers it expired.

Requirements:

- Synchronize clocks across issuers, clients, and verifiers using trusted time sources.
- Define maximum clock skew and check timestamps using uniform rules.
- Retain replay entries long enough that no node will still accept a proof after its entry disappears.
- Never widen acceptance windows solely to hide chronic clock drift.
- Monitor clock drift and alert when thresholds are exceeded.

If a client generates timestamps far in the future or past, the server must reject per profile. Never treat client-supplied timestamps as a replacement for nonces or used-state tracking.

## 15. Choosing Mechanisms by Threat Model and Business Value

A simple selection matrix:

| Need | Suitable Mechanism | State Required |
| --- | --- | --- |
| Limit damage when bearer access token leaks | Short-lived access tokens, narrow scopes, secure storage | Usually no per-request replay state |
| Token valid for strictly one action | One-time token + atomic consumed marker | Yes |
| Proof-of-possession replayed | DPoP proof validation + replay cache/nonce per profile | Usually yes |
| Token used from another device/client | DPoP or mTLS certificate-bound tokens | Key/cert binding; proof replay cache if needed |
| Refresh token copied and reused | Rotation + reuse detection or sender constraints | Yes |
| Payment/order creation re-submitted | Idempotency key + transaction/deduplication | Yes |
| Logout or revoking a session | Session/refresh-token revocation or introspection | Yes |

When deciding, answer:

1. Which assets are impacted if a request is replayed?
2. Can an attacker capture tokens, private keys, proofs, or only recorded requests?
3. How long can replay remain viable?
4. Is one-time assurance needed per instance, per region, or globally?
5. If the replay store is unavailable, what are the damages of fail-open vs. fail-closed?
6. Can business logic compensate/reconcile if side effects repeat?
7. Do latency and state costs fit traffic volume?

## 16. Testing Replay Prevention and Availability

Do not test only sequential duplicate requests within a single process. Test concurrency, multiple instances, multiple regions, and infrastructure failures.

| Scenario | Expected Outcome |
| --- | --- |
| Sending the same one-time token a second time | Rejected |
| Two concurrent requests using the same `jti` | Only one request is marked first use |
| Same proof arriving at two different instances | Second instance detects replay |
| Same proof arriving at two regions with replication lag | System exhibits chosen consistency bounds; high-risk operations never silently accept twice |
| Replay store unavailable | Fail-open/closed behavior matches policy |
| Expired proof with live cache entry | Rejected by time check; entry cleaned up via TTL |
| Cache entry expires before proof acceptance window closes | Tests must catch misconfiguration because proof becomes replayable |
| DPoP proof with wrong method/URI/`ath` | Rejected |
| DPoP proof `jti` already used | Rejected within replay window |
| Nonce mismatch or expired | Rejected per profile |
| Stale refresh token reused after rotation | Reuse detected and family handled per policy |
| Two concurrent refresh requests from same client | Handled per concurrency policy; never accidentally mints branching chains |
| Duplicate idempotency key with different payload | Rejected as conflict |
| Same idempotency key and payload retried | Returns prior result, no duplicate side effects |
| Clock drift across nodes | Rejects out-of-window timestamps and raises alert |
| Cache saturated or flooded with random `jti` values | Quotas/rate limits hold; does not crash all verification |

Measure at least:

- Detected replay rate.
- Replay store error rate and downtime.
- p95/p99 latency during replay checks.
- Active entry count, growth rate, and memory usage.
- Cross-region replication lag.
- False positive rate from concurrent retries/refreshes.
- Count of deduplicated or reconciled business operations.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| Signed JWTs cannot be replayed | Signatures protect content, not against re-sending tokens |
| Having `jti` means single-use token | `jti` is just an identifier; state storage/checking is required |
| Short `exp` prevents replay | Only narrows the replay window |
| DPoP automatically solves all replay | Full proof, binding, nonce, and replay policies must be enforced |
| mTLS stops every request from being re-sent | mTLS binds tokens to certs; does not stop duplicate actions from valid clients |
| Idempotency keys replace access tokens | Idempotency neither authenticates nor authorizes |
| Local caches suffice for multi-instance systems | Other instances cannot see locally recorded state |
| Eventual consistency equals global one-time use | Replication lag can allow two uses |
| Fail-open always boosts availability safely | Can accept replays and trigger irreversible side effects |
| Fail-closed is always the best choice | Can disrupt operations; requires assessing risk and fallbacks |

## 18. Self-Check Scenario

A payment API accepts a JWT access token with a 10-minute lifetime. The token contains `jti`, yet the API verifies only signature, issuer, audience, and `exp`. A user submits a payment request; due to a timeout, the client resends the same request to another instance. The API creates two transactions.

**Question 1:** Why did `jti` fail to prevent the second transaction?

**Answer:** The API neither stored nor checked used `jti` state. The same JWT can pass verification multiple times within its validity window.

**Question 2:** Should the access token be marked used after the first request to block all further requests?

**Answer:** Not necessarily. Access tokens are usually designed to invoke multiple APIs/requests within their granted lifetime. Marking the entire token single-use would reject subsequent legitimate requests. Prevent replay at the proof layer or the business operation layer.

**Question 3:** Which mechanism prevents a payment from being created twice when the client retries?

**Answer:** Use an idempotency key bound to the principal, endpoint, and request content; store state/results atomically. Retries with the same key and payload return the earlier result rather than creating a new transaction.

**Question 4:** If the idempotency store is unavailable, should the API proceed to create the payment?

**Answer:** For financial operations, failing closed or routing to a fallback workflow capable of guaranteeing uniqueness is usually preferable. Proceeding unchecked risks duplicate transactions; final behavior must be codified in operational policy.

## 19. Takeaways

Signed JWTs do not automatically prevent replay. Short lifetimes only shrink the usage window; `jti` merely provides an identifier; nonces and replay caches require state; DPoP/mTLS bind tokens to client keys; refresh token rotation detects reuse; idempotency protects business side effects.

When single-use guarantees are needed, define the consistency scope: single process, multi-instance, or system-wide. State checks and writes must be atomic; caches and replication must cover the replay window. When state stores fail, fail-open vs. fail-closed choices must follow the consequences of the action.

**Replay prevention is an architectural trade-off among protection level, state maintenance, latency, and availability. Apply state at the exact layer needing protection rather than forcing every JWT to be single-use.**

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claims, NumericDate, and JWT ID (`jti`).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token properties and risks when exposed.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding access tokens to client certificates.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession, proof JWTs, nonces, and replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): sender-constrained tokens and refresh token rotation/reuse detection.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP method semantics and idempotency.
