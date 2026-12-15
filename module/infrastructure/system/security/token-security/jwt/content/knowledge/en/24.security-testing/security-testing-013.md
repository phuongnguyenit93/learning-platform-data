# Replay Resistance Testing When Contracts Require One-Time Use

## 1. Starting from the One-Time-Use Contract

Not every JWT is designed to be used only once. Standard access tokens are bearer credentials reusable across multiple requests during their validity period. Conversely, authorization codes, one-time tokens, nonces, proofs, or specific business operations may carry contracts restricting usage count.

Therefore, before writing replay-resistance tests, define precisely **which object is accepted only once, within what scope, over what duration, and how the outcome of first use is recorded**.

Different cases:

| Object | Typical Contract | Replay Behavior |
| --- | --- | --- |
| Access token | Reusable until expiration/revocation | Do not reject by default merely because token was seen before |
| One-time JWT/capability | Consumable once for a defined purpose/scope | Reject subsequent consume attempts |
| OAuth authorization code | Redeemable once | Token endpoint rejects already-used codes |
| OIDC nonce | Binds ID Token to authentication request | Client rejects responses mismatching transaction |
| DPoP proof | Proof with unique identifier and short acceptance window | Resource server applies replay detection per policy/profile |
| Refresh token rotation | Old token superseded after use | Reuse of old token may trigger token family revocation |
| Business operation | A business intent produces side effects once | Retries may return prior result without repeating side effects |

Never infer one-time-use merely from the presence of jti, nonce, or exp claims. Those fields supply identifiers, context, and timing; the application must enforce the contract with matching state and logic.

## 2. Defining Properties to Test

Strong replay-resistance tests verify observable properties, not merely whether a cache helper was called.

### 2.1. At-Most-Once Acceptance

For a credential with a consume-once contract, within its defined scope, at most one request is accepted as first consumption.

If N concurrent requests attempt to consume one credential, the expected outcome is:

- Exactly one request wins if the credential is valid and no other errors occur.
- Remaining requests receive replay/already-consumed outcomes.
- No two workers simultaneously receive "first-use" status for the same identifier.

### 2.2. At-Most-Once Side Effect

For business operations, what usually matters is that side effects occur once. For instance, a payment must be posted once even if a message or HTTP request is redelivered.

At-most-once acceptance and at-most-once side effect are distinct. A proof might be accepted once yet downstream execution fails. Conversely, an API might accept multiple valid retries while using idempotency to execute side effects once.

### 2.3. Identifier Scope

Tests must verify the replay key per contract. Depending on the protocol, keys may combine issuer, token profile, audience/resource, client or key thumbprint, plus jti/nonce/code ID.

Never use bare jti as a global key if the system serves multiple issuers or proof types. Also never add arbitrary namespaces that alter protocol semantics. Use the exact published profile and uniqueness scope.

### 2.4. Consumption Retention Window

A consumed credential must remain recorded at least as long as any verifier could still accept it. If a replay marker expires before the credential's validity window ends, an attacker can replay it after the marker is evicted.

## 3. Building Test Oracles from the Contract

A test oracle is the rule deciding whether an outcome is right or wrong. Write the oracle before implementing tests.

Example contract for a one-time capability:

~~~text
Given:
  capability C is valid for job J and action A
  C has not been consumed

When:
  two or more requests attempt to consume C concurrently

Then:
  exactly one request is accepted as the first consumption
  all other requests are rejected as already consumed
  the protected action is committed no more than once
~~~

For business operation retries:

~~~text
Given:
  operation O has idempotency key K and request fingerprint F

When:
  the same request is submitted again with K and F

Then:
  return the stored/in-progress result
  do not execute the business side effect again

When:
  K is reused with a different fingerprint F2

Then:
  reject the conflicting reuse
~~~

Do not apply one oracle to all scenarios. Replaying a one-time proof typically requires rejection; retrying an idempotent operation typically returns the prior outcome.

## 4. Preparing Safe and Reproducible Test Fixtures

Tests must construct tokens/proofs with exact control over:

- Issuer and audience.
- Token type/profile.
- jti or nonce.
- iat, nbf, and exp.
- Signing keys and permitted algorithms.
- Subject, client, or key thumbprint.
- Bound resource/action.
- Initial state in the replay store.

Use dedicated test keys, never production private keys, HMAC secrets, or tokens. Fixtures must build both valid tokens and modified tokens to separate parsing, signature verification, and replay logic.

Clocks in tests should be controlled via clock abstractions or test clocks. Avoid depending on real sleeps that make tests slow and flaky. For distributed systems, simulate nodes with differing clock skew.

Never write raw tokens into test reports, CI logs, or shared artifacts. When correlation is needed, log fingerprints that cannot be reused as credentials.

## 5. Testing First Use, Second Use, and Time Boundaries

This is the most fundamental test suite for one-time credentials.

| Scenario | Expected Outcome |
| --- | --- |
| Consume valid credential for the first time | Accept and mark as consumed |
| Consume same credential immediately afterward | Reject as replay |
| Consume after credential expires | Reject as expired |
| Credential before nbf | Reject as not yet valid |
| Credential revoked before first use | Reject |
| Credential with wrong issuer/audience/purpose | Reject without accidentally marking a valid credential consumed |
| Credential with colliding jti in different namespace per contract | Handle independently if contract defines distinct namespaces |
| Credential consumed for one action then reused for another | Reject or permit per exact binding scope defined |

Inspect replay store state after each case too. An invalidly signed or wrong-audience token must not consume a valid credential sharing the identifier if mandatory verification checks failed.

## 6. Testing Atomicity Under Concurrent Requests

Serious bugs arise when implementations perform two separate operations:

1. Read whether the identifier exists.
2. If absent, write the identifier to cache.

Two requests can both read "not present," then both write and get accepted. Sequential tests miss this race condition.

### 6.1. Concurrent Consume Test

Mint one valid credential, then use a barrier so N workers submit consume nearly simultaneously. Do not use random sleeps to trigger races; barriers align requests to start at the exact same instant.

Measure outcomes:

- Requests marked first-consume.
- Requests marked replay.
- Committed side effects.
- Created replay records.

Under a consume-once contract, the invariant is:

~~~text
accepted_first_consumption_count == 1
replay_rejected_count == N - 1
committed_side_effect_count <= 1
~~~

Run repeatedly across varying N values, keeping timeouts and resource caps so tests do not turn into uncontrolled load floods.

### 6.2. Testing Real Atomic Primitives

If the system relies on unique constraints, compare-and-set, atomic adds, or transactions, tests should exercise that real mechanism. Mocking a cache function that always returns "insert succeeded" does not prove state-store atomicity.

### 6.3. Race Between Consume and Revoke

Test two concurrent flows:

- Request A consumes the credential.
- Request B revokes the credential.

The contract must define a linearization point: if consume wins before revoke, the action may proceed; if revoke wins before consume, the request must be rejected. Never leave the outcome dependent on random instance routing.

## 7. Testing Multiple Instances and Regions

Replay prevention works only across verifiers sharing state. Per-instance local caches allow the same proof to be accepted across multiple instances.

Scenarios to include:

| Scenario | Expected Outcome |
| --- | --- |
| Use credential first at instance A | Accept and persist used state |
| Replay same credential at instance B | B observes used state and rejects |
| Two instances consume concurrently | Only one instance wins |
| Instance restarts after consume | Used state persists if contract requires survival across restarts |
| Failover to replica | Does not reset consumed credential back to unused |
| Two regions receive same proof concurrently | No double acceptance if contract requires global one-time-use |
| Region partitioned from state store | Enforces fail-closed or published fallback policy |

If the design guarantees one-time-use only within a single region, document that boundary explicitly and test that requests cannot accidentally cross regions and weaken semantics.

## 8. Testing TTL, Expiry, and Clock Skew

Replay markers must persist at least until no verifier can still accept the credential. Cache retention must be derived from real acceptance rules rather than blindly copying exp.

For example, if verifiers allow clock skew S and accept proofs up to time T per policy, the marker must not vanish before every verifier passes the latest instant that proof could be accepted.

Temporal tests:

- Consume immediately before exp.
- Consume right at the exp boundary per system comparison rules.
- Consume immediately after exp.
- Set node A's clock ahead of node B.
- Set node A's clock behind node B.
- Replay right after cache TTL expires.
- Replay after the credential expires across all verifiers.
- Restart node while marker TTL remains active.

Verify caches do not evict markers prematurely. Meanwhile, markers must be cleaned up once replay is no longer possible to avoid unbounded memory growth.

## 9. Testing Retries and Mid-Flight Failures

A request may pass verification and consumption, yet the worker crashes before returning a response. The client does not know the outcome and retries.

Distinguish clearly:

- Consumed one-time proof: old proof must be rejected; client mints a fresh proof if the protocol permits retrying.
- Business operation with idempotency key: retry with same key and payload may receive the stored outcome without re-running side effects.

Fault-injection tests should simulate:

1. Crash before writing the replay marker.
2. Crash after writing the marker yet before executing business logic.
3. Crash after side effect yet before saving the result.
4. Crash after commit yet before message ACK.
5. Timeout calling a downstream service with unknown commit status.
6. Response lost in transit back to client.

Each failure point needs deterministic recovery state. Never delete markers to "let retries rerun" if doing so allows replaying old credentials. For business logic, use transactions, outbox/inbox tables, operation IDs, or idempotency records to reconcile side effects.

## 10. Testing Authorization Codes and PKCE

OAuth 2.0 authorization codes are token-exchange credentials redeemable once. The token endpoint must reject codes that are already used, expired, or mismatching client/redirect URI/PKCE verifier.

Tests should cover:

- First redemption of valid code succeeds.
- Redeeming the same code again is rejected.
- Two concurrent token requests with the same code: only one succeeds.
- Client A's code redeemed by client B: reject.
- Redirect URI differing from initial transaction: reject.
- Wrong PKCE verifier: reject.
- Expired code: reject.
- Code consumed yet response lost: retry still does not mint tokens a second time.

Never treat valid JWT signatures on issued access tokens as proof that the authorization code flow is safe. Replay protection lives at the token endpoint and authorization code state.

## 11. Testing DPoP Proofs and Nonces

A DPoP proof is a client-signed JWT proving key possession and binding the request to HTTP method, URI, and access token. When applying replay detection, verify both proof validity and seen state.

Important tests:

- Valid proof matching current method and URI is accepted.
- Identical proof JWT replayed within the acceptance window is rejected per replay policy.
- Distinct jti values with the same key are treated as distinct proofs.
- Duplicate jti within the proof scope is detected.
- htm or htu mismatching request: reject.
- ath mismatching access token: reject when required.
- Proof key thumbprint mismatching access token cnf.jkt: reject.
- iat outside allowed window: reject.
- Wrong, expired, or one-time-used nonce: reject.
- Newly issued nonce works on the subsequent request per protocol.
- Replay cache disconnected: apply defined fail-open/closed policy, never silently skip checks.

Do not conclude every DPoP proof must be rejected merely because the same access token is used across multiple requests. Each valid request may require a fresh proof. Distinguish legitimate access-token reuse from proof replay.

### 11.1. OIDC Nonce Bound to Authentication Transactions

OIDC nonces inside ID Tokens differ from DPoP server nonces. The client generates a nonce for an authentication request, stores it bound to the pending transaction, and matches it exactly against the nonce claim in the verified ID Token. Once the callback is processed, the transaction must be marked completed so old responses cannot complete the same login again.

Tests should cover:

- ID Token containing the pending transaction's exact nonce: continue processing if other checks pass.
- Nonce missing when sent in request: reject.
- Nonce mismatched or belonging to another transaction: reject.
- Old callback replayed after transaction completes: do not create a second login session.
- Two concurrent callbacks completing the same transaction: only one transitions transaction state to completed.
- Nonce from one issuer/client cannot complete a transaction for another issuer/client.

Never share the same state store or semantics between OIDC nonces and DPoP nonces merely because both are named nonce. Their scopes, issuers, verifiers, and lifecycles differ.

## 12. Testing Refresh Token Rotation and Reuse Detection

When refresh token rotation is enabled, each successful refresh replaces the old token with a new one per policy. Reuse of an old token can indicate credential duplication.

Tests should verify:

- Active refresh token works once under rotation contract.
- Old token is rejected after rotation.
- Reuse of old token triggers token family handling per policy.
- Tokens in other families remain unaffected.
- Expired or revoked refresh tokens are rejected.
- Two concurrent refresh requests cannot fork two active token branches against contract.
- Response lost after rotation does not reactivate the old token automatically.
- Grace period, if any, is strictly bounded in duration and conditions.

Tests must account for client retries and multiple tabs/devices. If the system permits a grace period to avoid false positives, tests must prove those limits prevent turning old tokens into arbitrarily reusable credentials.

## 13. Testing Idempotency for Business Side Effects

Idempotency does not mean repeated requests are always rejected. It generally means a single business intent produces side effects at most once.

| Scenario | Expected Outcome |
| --- | --- |
| First call with key K and payload P | Create operation and store result |
| Retry with key K, payload P | Return prior result or in-progress status |
| Key K reused with payload P2 differing from P | Reject conflict |
| Two concurrent requests with K/P | One logical operation and at most one side effect |
| Worker crashes after side effect | Retry looks up operation result without repeating side effect |
| Idempotency record retention expires | Behavior per contract; avoid accidentally treating old requests as new if risk persists |
| Same key across two different principals/tenants | Namespacing prevents collisions and cross-tenant result leaks |

Verify request fingerprints, principal/tenant, endpoint, and operation scope. Prevent one user from guessing an idempotency key and reading another user's outcome.

## 14. Testing When the Replay Store Is Unavailable

If the contract mandates strict one-time-use, the system cannot know whether a credential was already used when the state store is unreachable.

Test both policies:

- **Fail-closed:** reject or pause operations when state cannot be verified.
- **Fail-open:** continue processing despite inability to check replay state.

For payments, password resets, privilege grants, or redeeming one-time credentials, fail-open allows duplicate actions or bypassing protections. If a system selects fail-open for a low-risk operation, document its bounds and consequences explicitly.

Tests should simulate:

- Replay store connection timeouts.
- Exhausted connection pools.
- Write failures where commit outcome is unknown.
- Store failover with unsynchronized replication.
- Cache node data loss after restart.
- Partial regions failing to receive revoke/consume updates.

Never turn infrastructure errors into "credential unused." Unknown states must be handled distinctly from unused states.

## 15. Testing Malformed Inputs and Input Abuse

Replay prevention does not replace token validation. Prior to consuming state, tokens/proofs must pass profile-required validations.

Negative tests:

- Malformed or oversized JWTs.
- Invalid signatures.
- Disallowed algorithms.
- Wrong issuer or audience.
- Wrong token type/profile.
- Missing required jti/nonce.
- Overly long jti or unusual characters.
- Wrongly typed or out-of-bounds temporal claims.
- Duplicate JSON member names causing differing parser interpretations.
- Unknown kid flooding JWKS refreshes.
- Flooding random jti values to exhaust replay caches.
- Sending the same identifier with different payloads to squat namespaces.

Tokens failing validation must never establish principals or cause side effects. Enforce rate, size, and refresh limits to prevent DoS on replay stores and key endpoints.

## 16. Testing Observability Without Leaking Tokens

When replays are rejected, operations and investigations need diagnostics without logging raw credentials.

Emit controlled metrics/logs with fields such as:

- Outcome: accepted-first-use, replay-detected, expired, invalid-proof, store-unavailable.
- Normalized issuer/profile/audience.
- Fingerprint of replay identifier rather than raw token.
- Handling instance/region.
- Replay-store lookup/atomic consume latency.
- Conflict counts during concurrency tests.
- Committed side effects vs. deduplicated requests.
- State replication or propagation lag.

Never log raw JWTs, Authorization headers, refresh tokens, secret nonces, or sensitive payloads. Observability tests must also verify redaction in exceptions, traces, dead-letter queues, and dashboards.

## 17. Comprehensive Test Matrix

| Category | Minimum Tests | Invariant to Hold |
| --- | --- | --- |
| Contract | Identify exact one-time objects | Do not misapply one-time rules to reusable access tokens |
| First use/replay | First use and replay | Exactly one successful consumption |
| Concurrency | N concurrent requests | At most one first-consume |
| Distributed | Multiple instances/regions | Consumed state shared across contract scope |
| Time | exp, nbf, TTL, skew | Markers persist through entire acceptance window |
| Failure | Crash/timeout/lost response | Never reopen consumed credentials |
| OAuth code | Re-redeem code | Code cannot exchange for tokens twice |
| DPoP | Duplicate proof, wrong binding, nonce | Proof bound to request and non-replayable |
| Refresh rotation | Reuse old token | Reuse detected per family policy |
| Idempotency | Retry same key/payload | Side effects at most once |
| Availability | Replay store outage/partition | Fail-open/closed matches policy |
| Input abuse | Malformed token, jti flood | Never bypass validation or exhaust resources |
| Observability | Logs/metrics/traces | Replay observable without leaking credentials |

## 18. Self-Check Scenario

An API issues capability JWTs authorizing a single transaction. Each capability has issuer, audience, exp, and jti. Two workers in two regions receive the same message nearly simultaneously. Both pass signature verification. The replay store uses eventual-consistency replication.

**Question 1:** Is a valid signature sufficient for both workers to execute the transaction?

**Answer:** No. The signature verifies only that the token was signed with the matching key. The capability contract requires consume-once semantics, demanding shared state and atomic writes.

**Question 2:** Why can eventual consistency break this test?

**Answer:** Both regions may read the unused state before replication propagates. Both may accept the capability. If the contract requires global one-time-use, use strongly consistent/coordinated primitives or revise the published guarantee boundary.

**Question 3:** If the first worker consumed the capability yet crashed before recording the business outcome, should the second worker be allowed to reuse the capability?

**Answer:** Not automatically. The old capability is already consumed. The system needs operation/checkpoint state for safe recovery, or a reservation/lease mechanism with explicit semantics. Never delete replay markers solely to retry.

**Question 4:** If a client resends the same payment request with the old idempotency key, must it always be rejected as replay?

**Answer:** Not necessarily. Under an idempotency contract, the server can return the stored result for the same key and payload, provided side effects never run twice. That is a safe retry of the same operation, distinct from re-accepting a one-time capability.

## 19. Takeaways

Replay-resistance testing must start from the contract. Access tokens are typically reusable; one-time tokens, authorization codes, nonces, proofs, and business operations carry distinct semantics. jti does not make a token one-time-use by itself; state must be recorded and consumed atomically.

Tests must cover first-use/repeat-use, concurrency, multi-instance/multi-region setups, TTL/clock skew, mid-flight crashes, retries, replay-store outages, protocol-specific cases (authorization codes/DPoP/refresh rotation), and business-layer idempotency.

For one-time credentials, at-most-once guarantees depend on state consistency scope and commit points. For business retries, ensure at-most-once side effects and return outcomes per idempotency contracts. Never silently trade away these guarantees when infrastructure fails.

**A good replay test proves invariants under contention and distributed faults, not merely that a sequential second request is rejected.**

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization codes and token endpoint rules.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes to code verifiers.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): jti and temporal claims.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token status lookup.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound sender-constrained access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof JWT, nonce, and access token binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection and reuse detection.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method semantics and idempotency.
