# Replay Detection (Detecting and Preventing Replay)

> **Chapter:** Replay Protection  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners will understand how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Detecting when a previously valid message, proof, or request has been captured and resent; designing freshness, uniqueness, context binding, and used-state tracking to reject replays while still handling legitimate retries, concurrent requests, and distributed system failures.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain replay attacks and distinguish them from brute force, credential stuffing, request retries, and duplicate delivery.
2. Describe the conditions under which a replayed message/proof can be accepted: cryptographic validity, lifetime, scope, and used state.
3. Design freshness using timestamps, nonces/challenges, sequence numbers, counters, or expirations.
4. Bind proof to the right issuer, subject, client, session, endpoint, HTTP method, audience, and transaction.
5. Explain why `jti`, timestamps, nonces, or signatures alone do not automatically prevent replay without proper state and context checks.
6. Build a replay cache or one-time state store with atomic operations, TTLs, and concurrency handling.
7. Distinguish replay prevention from idempotency to handle retries and duplicate deliveries safely.
8. Apply anti-replay principles to OIDC/OAuth, SAML, WebAuthn, OTP, DPoP, webhooks, and TLS 1.3.
9. Design responses, monitoring, and tests for replays, clock skew, multi-region setups, storage outages, and race conditions.

## 1. What is a Replay Attack?

A **replay attack** occurs when an attacker captures a valid message, request, assertion, verification code, or proof and resends it to make the system execute an action again or accept an authentication session not initiated by the user.

Replay typically does not require the attacker to know the original secret. They may only need a copy of a signed message, an unexpired OTP, an authorization response, a bearer token, or a session cookie.

Example:

1. A user sends an authenticated request to approve a transaction.
2. An attacker obtains a copy of the request or token from an exposed channel.
3. The attacker resends the exact request.
4. If the server checks only signature and lifetime without checking whether the request was already used, the action may execute a second time.

Digital signatures or MACs prove a message was created by a key holder and has not been altered in a detectable way. They **do not by themselves prove the message is fresh**, unused, or sent within the right transaction. An old message can still carry an entirely valid signature.

### What Can Replay Target?

- Passwords or OTPs captured during a login attempt.
- Authorization codes, assertions, or tokens.
- Session cookies or bearer tokens.
- Signed API requests or webhooks.
- Challenge-response proofs.
- Control messages in device/workload protocols.
- Payment, approval, privilege-transfer, or state-change commands.

### Goals of Replay Protection

The system must ensure that accepted proof:

- Is fresh per policy.
- Is usable only within the right context.
- Has never been used before for the same purpose.
- Is bound to the right subject, client, session, or transaction.
- Is handled safely when multiple identical requests arrive concurrently.

## 2. Distinguishing Replay from Retries and Duplicate Delivery

Not every identical request is an attack. Networks can drop responses after the server has processed them; clients resend requests due to timeouts. Message brokers can also deliver a single event multiple times.

| Scenario | Nature | Handling |
| --- | --- | --- |
| **Replay attack** | Attacker resends captured proof/request to reuse privileges or actions. | Check freshness, uniqueness, binding, and used state. |
| **Network retry** | Client resends because no response arrived or completion is uncertain. | Use idempotency keys and store results to return an appropriate response. |
| **Duplicate delivery** | Queueing system redelivers the same event. | Idempotent consumer, deduplicate by event ID and transaction. |
| **Brute force** | Trying many different secrets or values. | Rate limiting, throttling, appropriate lockouts/challenges. |
| **Credential stuffing** | Using credential pairs leaked from other services. | MFA/passkeys, rate limiting, breached-password screening, and risk signals. |

### Example of the Difference

A webhook with event ID `evt-123` is sent twice by a provider because the first attempt timed out. The consumer should execute business logic only once and can return a success response for the redelivery.

Conversely, an authorization code already successfully exchanged for tokens must never be exchanged a second time. Replaying the code must be rejected even if the client claims it did not receive the first response. The client must start a new flow if the first outcome cannot be determined.

Replay prevention protects the freshness and uniqueness of proof. Idempotency protects business logic from duplicate side effects when a valid operation is resent. The two mechanisms often need to be deployed together.

## 3. Conditions for a Replay to Be Accepted

A server is vulnerable to replay if it checks only certain properties while ignoring usage state.

For example, the server checks:

- Request signature is valid.
- Timestamp is within 5 minutes.
- Token has not expired.

An attacker can still send the same request multiple times within those 5 minutes. Each time, the signature remains valid and the timestamp stays inside the allowed window.

A sound mechanism typically combines three properties:

1. **Freshness:** Proof is sufficiently recent, has a lifetime, or an active challenge.
2. **Uniqueness:** Each proof/event has an identifier or counter to detect reuse.
3. **Context binding:** Proof is tied to the right subject, issuer, client, endpoint, method, session, or transaction.

~~~mermaid
flowchart TD
    R["Receive message / proof"] --> C["Verify signature or MAC"]
    C --> V{"Valid proof?"}
    V -->|"No"| X["Reject"]
    V -->|"Yes"| F["Check freshness"]
    F --> T{"Within lifetime?"}
    T -->|"No"| X
    T -->|"Yes"| B["Check context binding"]
    B --> K{"Right issuer, subject,\nclient, and transaction?"}
    K -->|"No"| X
    K -->|"Yes"| U["Atomically claim nonce / jti / counter"]
    U --> D{"Already used?"}
    D -->|"Yes"| P["Reject replay or return idempotent result"]
    D -->|"No"| A["Execute action"]
    A --> S["Record outcome and audit"]
~~~

Exact ordering depends on the protocol. For example, claim the nonce only after the signature is verified so an attacker cannot send random values to exhaust the replay store. However, the claim step and side-effect execution step must be coordinated so two concurrent requests cannot both be accepted.

## 4. Timestamps and Freshness Windows

A timestamp indicates when a message was created or signed. The server compares it with the current clock to reject messages that are too old or unacceptably far in the future.

Example policy:

~~~text
accepted_time_window = 5 minutes
allowed_clock_skew = 60 seconds

accept only if:
  issued_at <= now + allowed_clock_skew
  issued_at >= now - accepted_time_window
~~~

These numbers are illustrative. Actual windows must be based on latency, clock drift, sensitivity, and protocol specifications.

### What Do Timestamps Help With?

- Bound the time window in which an attacker can replay a message.
- Detect stale requests or abnormally far-future timestamps.
- Aid investigation and event correlation.
- Allow replay cache TTLs to be computed from the acceptance window.

### What Can Timestamps Not Do?

A timestamp alone does not prevent replay within the valid window. If a request is signed at 10:00 and the server accepts until 10:05, an attacker can resend the same request multiple times during that interval if the server lacks uniqueness checks.

Timestamps also depend on clocks. If a server has large clock skew, valid messages may be rejected or old messages accepted longer than intended.

### Recommendations

- Synchronize time using reliable time-synchronization infrastructure.
- Use UTC and specify seconds/milliseconds explicitly.
- Keep allowed clock skew small and bounded.
- Verify timestamps do not exceed future bounds.
- Combine timestamps with nonces, `jti`, sequence numbers, or idempotency records.
- Never use client-declared timestamps as the sole proof of time.

## 5. Nonces and Challenge-Response

A **nonce (number used once)** is a single-use value. The server generates an unpredictable nonce, binds it to a transaction, and sends it to the client. The client must include the nonce in its response proof; the server checks that the nonce belongs to the pending transaction and has not been used.

### Basic Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: Request to start authentication
    S->>S: Generate random nonce, store pending state
    S-->>C: Challenge nonce + transaction reference
    C->>C: Create proof bound to nonce
    C->>S: Proof + nonce
    S->>S: Verify proof and context
    S->>S: Atomically transition nonce pending -> consumed
    S-->>C: Accept or reject
~~~

### What Properties Does a Nonce Need?

- Generated by a cryptographically secure random number generator.
- Sufficient entropy and practically unpredictable.
- Short TTL appropriate to the flow.
- Bound to the right client, subject/session if known, purpose, and transaction.
- Usable only once.
- Consumed via an atomic operation.
- Never reused across unrelated tenants or protocol contexts.

### Why Must a Nonce Be Bound to Context?

If a nonce is checked merely for "existence," an attacker might try using a valid challenge in a different flow. Bind challenges to a specific purpose, such as login, email change, transaction signing, or adding an authenticator.

Never use the same nonce for both login and transaction approval. Never accept an arbitrary browser-supplied nonce as proof that the server issued it.

## 6. jti, Message IDs, and Replay Caches

A JWT may carry a `jti` (JWT ID) claim to identify the token. Signed requests, webhooks, or messages can also carry their own event IDs.

However, **`jti` is only an identifier**. It does not by itself prevent replay. The server must store or check processed identifiers within an appropriate scope.

### Replay Cache

A replay cache stores markers of identifiers accepted within a time window.

Keys should be namespaced by source and purpose, for example:

~~~text
replay:<issuer>:<client_id>:<purpose>:<jti>
~~~

Do not use bare `jti` as a system-wide key because different issuers/clients may generate colliding values.

### TTL

The TTL must persist at least as long as the message can still be accepted, plus clock skew and necessary processing margins.

If the TTL is too short, an attacker can replay after the entry is deleted while the message remains inside the acceptance window. If the TTL is too long, the replay store grows and may retain data longer than necessary.

### Write to the Cache Only After Verification

Do not let arbitrary unverified requests write millions of `jti` values into the replay cache. A typical flow is:

1. Validate format and size limits.
2. Verify signature/MAC and issuing source.
3. Check issuer, audience, timing, and purpose.
4. Perform an atomic operation to claim the identifier.
5. If claiming succeeds, proceed with processing.
6. If the identifier already exists, reject the replay or return an idempotent result per contract.

## 7. Atomicity and Concurrency

A common mistake is separating two steps:

1. Check that `jti` does not exist.
2. Insert `jti` into the cache.

Two identical requests can arrive concurrently. Both read that it does not exist and both proceed.

### Race Condition

~~~mermaid
sequenceDiagram
    autonumber
    participant R1 as Request A
    participant R2 as Request B
    participant DB as Replay store
    R1->>DB: Check jti-123
    DB-->>R1: Not found
    R2->>DB: Check jti-123
    DB-->>R2: Not found
    R1->>DB: Insert jti-123
    DB-->>R1: Inserted
    R2->>DB: Insert jti-123
    DB-->>R2: Conflict
    Note over R1,R2: Only the request winning the atomic operation proceeds
~~~

The right approach is to use atomic primitives such as:

- Redis `SET` with `NX` and `EX` in a single command.
- Database unique constraint on the replay key.
- Compare-and-set or an appropriate serializable transaction.
- Atomic updates on counter/nonce state.

Never split checking and inserting into two unlocked or non-transactional requests.

### When a Legitimate Request Is Retried

If the first request claimed `jti` yet the server failed before returning a response, a retried request will be seen as already used. That is safe for replay protection, though it can leave the client unsure of the outcome.

For operations needing retries, persist both processing state and results under an idempotency key. Repeated requests with the same key and same payload can receive the stored result; requests with the same key but a different payload must be rejected.

## 8. Sequence Numbers and Counters

Some protocols use monotonically increasing sequence numbers or counters instead of random nonces.

For example, the client sends sequence 41; the server stores the highest accepted value (40) and advances it to 41. If an attacker replays sequence 41, the server rejects it because it does not advance.

### Advantages

- Detects stale messages by ordering.
- Avoids storing every identifier when only strict ordering is accepted.
- Fits connections or devices with synchronized state.

### Limitations

- Desynchronization when messages are lost or arrive out of order.
- Multiple client nodes sharing one counter can cause conflicts.
- Device resets or backup restores can roll counters backward.
- Counter state must be protected against rollback.
- Concurrent requests require atomic compare-and-update.

Some protocols allow a sliding window to accept out-of-order messages within limits. In that case, the server must store a bitmap/window of used state rather than merely comparing against the highest number.

## 9. OTP: Preventing Code Reuse During Validity

TOTP generates codes from a secret and a time step. A code can remain valid for a short period, typically governed by step configuration and clock drift. If an attacker obtains a code, they can use it before it expires.

Checking only that the code matches within the time window does not stop the same code from being reused multiple times within a single time step.

### Preventing TOTP Replay

- Once a code is verified, store the corresponding accepted time step for that credential/account.
- Reject the same time step if it has already been used.
- Update state via an atomic operation so two concurrent requests cannot both succeed.
- Bound the drift window and attempt counts.
- Protect TOTP secrets and enrollment/recovery flows.

Some systems cannot uniquely identify an entered code if the exact same value happens to appear across multiple time steps within the drift window. The design must store the matched step and prevent reuse per policy.

### HOTP

HOTP is counter-based. The server must manage synchronized counters, accept only fresh counters within a bounded look-ahead window, and atomically update the counter after verification. Never allow an already-used counter to be accepted again.

### OTP Is Not Phishing-Resistant

An OTP that is one-time from the protocol's perspective can still be relayed in real time before the server marks it used. Preventing code replay after use does not mean AiTM protection. Passkeys/WebAuthn with origin binding provide a different and stronger defense against phishing.

## 10. OIDC and OAuth: state, nonce, Codes, and Tokens

OIDC/OAuth flows have multiple values that bind responses to transactions.

### state

The RP generates a random `state` when starting an authorization request, saves it with the browser transaction, and checks the returned value at the callback. `state` prevents login CSRF and response injection by proving the callback belongs to a transaction initiated by the RP.

`state` needs entropy, TTL, browser/session binding, and one-time consumption.

### nonce

In OIDC, the RP can send `nonce` in the authentication request. The OP places `nonce` inside the ID token; the RP checks that the value matches the stored transaction. This binds the ID token to the request and helps prevent token replay across authentication transactions.

### PKCE

PKCE binds an authorization code to a client-held code verifier. It reduces the risk that a code intercepted on the redirect channel can be exchanged by another party. PKCE does not replace `state`, `nonce`, redirect URI validation, or token validation.

### Authorization Code

Authorization codes must be short-lived, bound to client and redirect URI per flow, and exchangeable only once. The authorization server must atomically mark codes as redeemed. Resubmitting an already-exchanged code must be rejected.

### ID Tokens and Access Tokens

- Verify signature, issuer, audience, lifetime, and claims per token type.
- Check `nonce` inside the ID token when required by the flow.
- Do not treat `jti` as replay protection without tracking state.
- Stolen bearer access tokens can be replayed during their lifetime; use appropriate TTLs, narrow audience/scope, and sender-constrained tokens when needed.
- Refresh token rotation must detect family-level reuse and handle compromise per policy.

## 11. SAML: Assertion ID, InResponseTo, and Lifetimes

A SAML assertion or response can be replayed if the Service Provider only verifies the signature without tracking already-received assertions.

Commonly required checks:

- Valid signature against trusted issuer/metadata.
- Correct issuer, audience, destination, and recipient.
- Valid `Conditions` and `NotBefore`/`NotOnOrAfter`.
- `InResponseTo` matches a pending `AuthnRequest` if required by the flow.
- Assertion ID or response ID has not already been used.
- Valid `SubjectConfirmationData`.
- Assertion stored in the replay cache for the acceptance window.

Do not use assertion ID as an unnamespaced global key. Bind it to issuer and SP/entity ID.

An accepted assertion must be marked consumed so an identical response cannot create a second session. The cache must retain entries long enough past `NotOnOrAfter` and clock skew.

## 12. WebAuthn/Passkeys and Challenge Replay

WebAuthn uses an RP-generated challenge to bind an assertion to a specific authentication event.

The server must:

1. Generate a random challenge and store it pending per transaction.
2. Bind the challenge to the right user/session and RP context.
3. Receive the assertion from the browser.
4. Verify challenge, origin, RP ID hash, credential ID, and signature.
5. Check user presence/user verification per policy.
6. Atomically mark the challenge used.
7. Create a new session if all conditions pass.

If challenges are reused or not bound to the right transaction, old assertions can be retried.

### Signature Counter

Authenticators may provide a signature counter to detect certain cases of credential cloning. However, multi-device synced passkeys may not provide reliably monotonic counters; some authenticators always return 0. Therefore, counters are not the sole replay-protection mechanism, and RPs must follow WebAuthn guidance when interpreting this value.

## 13. DPoP and Sender-Constrained Tokens

Bearer tokens can be used by any party holding the token within its audience/scope and lifetime. Sender-constrained tokens bind the token to a key or client proof, making stolen tokens harder to use independently.

**DPoP (Demonstrating Proof of Possession)** uses a client-signed proof JWT for HTTP requests. The proof can carry:

- `jti`: proof identifier.
- `htm`: HTTP method.
- `htu`: HTTP target URI.
- `iat`: proof creation time.
- `ath`: access token hash when applicable.
- Server-provided `nonce` if required by the server per profile.

Resource servers/authorization servers verify the proof, token binding, and request context. A replay cache for `jti` within an appropriate scope prevents the same proof from being reused.

DPoP does not make tokens invulnerable. Attackers may try to steal the private key as well or exploit a compromised device. Keys must be protected, and token `cnf`/binding, audience, URI, method, and timing verified.

mTLS-bound access tokens are another sender-constrained option, binding tokens to client certificates per authorization/resource server mechanisms.

## 14. Webhooks and Signed API Requests

Webhooks travel over networks and may be redelivered upon timeouts. HMAC or signatures protect integrity, yet do not by themselves stop old events from being resent.

### Fields That Should Be Present

- Unique event ID.
- Sender-signed timestamp.
- Payload/body signed or hashed under agreed canonicalization.
- Signature version/key ID for key management.
- Context regarding tenant, event type, and endpoint.

### Consumer Processing

1. Verify sending source and signature.
2. Check that the timestamp falls within the acceptance window.
3. Construct a deduplication key namespaced by sender/tenant/event.
4. Use atomic insert/unique constraint to claim the event.
5. If the event is new, process business logic and store the result.
6. If the event is a duplicate, return a response per the idempotency contract without repeating side effects.
7. Record audit logs and monitor anomalous events.

A timestamp alone does not prevent replay within the window. Event IDs must be retained long enough per retry policy and possible redelivery duration.

For signed API requests, bind the signature to method, canonical URI, body digest, timestamp, nonce, and key identity. Signing only the body without method/path lets the same body be transplanted to another endpoint or operation.

## 15. TLS 1.3 and Replay in 0-RTT

TLS 1.3 supports 0-RTT early data in certain cases to lower latency on reconnection. Early data has properties allowing it to be replayed in some deployment models and distributed networks.

Servers should therefore not by default process state-changing or non-idempotent requests in early data without adequate anti-replay guarantees.

### Measures

- Disable 0-RTT for endpoints with sensitive side effects.
- Permit early data only for operations that are safe and idempotent by design.
- Apply anti-replay mechanisms of the TLS stack and deployment topology.
- Never assume single-node anti-replay automatically protects across multiple nodes/regions.
- Test retry/replay behavior across load balancers and clusters.

TLS protects the transport channel; application replay policies must still be designed for business actions.

## 16. Replay Stores in Java and Distributed Systems

A replay store must provide an atomic "claim if not exists" operation.

### Conceptual Interface

~~~java
import java.time.Duration;

public interface ReplayStore {
    boolean claim(String namespace, String identifier, Duration ttl);
}
~~~

Outcomes:

- `true`: identifier recorded for the first time within the namespace and TTL; caller may proceed if all other checks pass.
- `false`: identifier was already claimed; the request must be handled as a replay/duplicate per policy.

A Redis implementation can use a single atomic command equivalent to `SET key value NX EX ttl`. Never execute separate `GET` then `SET`.

### Processing Pseudocode

~~~java
public Result verifyRequest(SignedRequest request) {
    verifySignature(request);
    verifyIssuerAudienceAndPurpose(request);
    verifyTimestamp(request.issuedAt());

    boolean firstUse = replayStore.claim(
            request.issuer() + ":" + request.clientId() + ":" + request.purpose(),
            request.jti(),
            Duration.ofMinutes(6)
    );

    if (!firstUse) {
        return Result.replayRejected();
    }

    return processBusinessAction(request);
}
~~~

This is an illustrative example, not a complete library. Production code must handle exceptions, clock skew, payload validation, authorization, idempotency, transactions, and policy when the replay store is unavailable. The six-minute TTL is only an example value.

### Database Storage

A table with a unique constraint on namespace + identifier can be used:

~~~sql
CREATE TABLE consumed_proof (
    namespace VARCHAR(300) NOT NULL,
    proof_id VARCHAR(300) NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (namespace, proof_id)
);
~~~

A successful insert means the proof is claimed. A unique conflict means the identifier already exists. An expiration cleanup job and appropriate transaction/consistency guarantees are required.

### Multi-Region

If two regions use independent replay stores with replication lag, the same proof can be accepted in both regions before state synchronizes.

Options:

- Use a strongly consistent store or namespace-partitioned ownership.
- Route the same subject/client/transaction to a single authoritative region.
- Use a global atomic uniqueness store for sensitive actions.
- Design the business operation to be idempotent at the final database.
- Evaluate trade-offs among availability, latency, and anti-replay guarantees.

Never claim global replay protection if uniqueness is guaranteed only per node or per region.

## 17. Fail-Open, Fail-Closed, and Availability

If the replay store is unavailable, the server must decide whether to proceed.

| Operation Type | Generally Appropriate Handling | Rationale |
| --- | --- | --- |
| Login or sensitive authentication | Fail closed or switch to an approved backup flow. | Cannot prove the proof is unused. |
| Transaction approval/privilege creation | Fail closed. | Replay can cause severe side effects. |
| Webhook with business-DB idempotency | Can use an alternative dedup store if atomicity is guaranteed. | Must avoid duplicate side effects. |
| Public read content | May not need a replay store if requests create no state. | Replay impact is low or nonexistent. |
| Auxiliary telemetry | Can continue while marking degraded state. | Not authentication proof. |

No single fail-open/closed rule applies to every request. Classify endpoints by side effects and impact, and document behavior when storage, clocks, or dependencies fail.

## 18. Common Risks and Implementation Pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Signature check only | Old messages remain valid and are replayed. | Freshness, uniqueness, and context binding. |
| Timestamp check only | Same message sent multiple times within window. | Nonce/`jti`/counter and replay store. |
| `jti` present but not stored | Cannot tell whether identifier was used. | Atomic claim in an appropriate namespace. |
| Nonce reused across transactions | Proof from one flow usable in another. | Bind nonce to client, subject, purpose, and transaction. |
| Separate check then insert | Two concurrent requests both pass. | Atomic `SET NX`, unique constraint, or CAS. |
| TTL too short | Replay after entry expires while message remains valid. | TTL covering entire acceptance window and skew. |
| Per-node replay cache | Request sent to another node is accepted again. | Shared/partitioned store with appropriate consistency. |
| Storing replay entry before verification | Attacker can fill store with fake IDs. | Verify signature/context before claiming. |
| Missing audience/purpose checks | Proof valid for one service used at another. | Context binding and audience validation. |
| TOTP re-accepted in same time step | Stolen code used multiple times. | Store accepted step and update atomically. |
| Using signature counter as sole mechanism | False positives/negatives with synced authenticators. | Follow guidance; combine challenge and state. |
| Not handling retries | Valid timed-out requests leave client unsure of outcome. | Idempotency keys and stored responses. |
| Using idempotency instead of nonce | Authentication proof reused in different context. | Separate the two mechanisms' goals and bind scope properly. |
| Unprotected clocks | Stale or future messages accepted. | Time sync and bounded skew policy. |
| Ignoring 0-RTT replay | Early data with side effects processed multiple times. | Disable or restrict early data and add anti-replay. |
| Fail-open on store failure | Cannot check whether proof was used. | Risk-based policy; fail closed for sensitive operations. |

## 19. Real-World Example: Learning Platform

Learning Platform lets learners log in via OIDC/passkeys and submit approval requests to change their recovery email.

### Login

1. RP generates random `state` and `nonce`, storing them in a server-side transaction.
2. Browser redirects to OP with the authorization request and PKCE challenge.
3. OP authenticates the learner and returns an authorization code.
4. RP checks `state` and exchanges the code once using the PKCE verifier.
5. RP verifies ID token, issuer, audience, signature, expiry, and `nonce`.
6. RP atomically consumes transaction/`state`/`nonce`; if already used, rejects.
7. RP creates a new session and persists authentication context.

### Approving Email Change

1. Server generates a challenge bound to subject, session, action, and target email.
2. User re-authenticates using a passkey.
3. Server verifies challenge, origin, RP ID, signature, and user verification.
4. Server atomically claims the challenge.
5. Server checks policy, transaction, and authorization.
6. Server records idempotent outcome and applies the change exactly once.
7. System sends notification via a previously registered channel.

If an attacker captures the assertion or approval request, the challenge is already consumed so the old proof is rejected. If the browser retries due to a response timeout, the client sends the transaction's idempotency key; the server returns the stored result without repeating the change.

## 20. Testing Replay Protection

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Valid timestamp, fresh message | Send signed request with current timestamp and fresh `jti`. | Accepted if other checks pass. |
| Stale timestamp | Send request outside freshness window. | Rejected. |
| Future timestamp | Set time beyond clock skew. | Rejected or handled per explicit policy. |
| Same `jti` sent twice | Resend identical signed request. | Claimed only once; second attempt rejected/deduplicated. |
| Two concurrent requests with same `jti` | Send in parallel across multiple workers. | Only one request claims successfully. |
| Same `jti` across different issuers | Use identical identifier in two namespaces. | No collision or cross-issuer trust. |
| Nonce for wrong transaction | Use flow A's challenge for flow B. | Rejected. |
| Already-consumed nonce | Resend previously accepted proof. | Rejected as replay. |
| Replay store timeout | Make dependency unavailable. | Matches fail policy; never silently skips checks. |
| TTL boundary | Resend right around and after expiration. | TTL covers acceptance window; no unintended replay window opens. |
| Multi-node replay | Send same proof to two nodes. | Shared/partitioned store prevents double acceptance. |
| Multi-region replay | Send same proof concurrently to two regions. | Consistency guarantee verified. |
| TOTP reuse | Reuse code within same time step. | Reuse rejected per policy. |
| HOTP counter rollback | Submit already-accepted counter. | Rejected. |
| OIDC `state` replay | Resend used callback. | Transaction no longer pending; callback rejected. |
| OIDC `nonce` mismatch | Use ID token with different `nonce`. | Token rejected. |
| Authorization code reuse | Exchange same code twice. | Only first valid; second rejected. |
| SAML assertion replay | Resend accepted assertion ID. | Rejected by replay cache. |
| WebAuthn challenge replay | Use already-consumed assertion/challenge. | Rejected. |
| DPoP proof replay | Resend same `jti`/proof within lifetime. | Replay detection rejects. |
| Webhook duplicate | Send same event ID multiple times. | Side effects execute once; response follows idempotency contract. |
| Same idempotency key, different body | Send same key with altered payload. | Rejected as conflict. |
| TLS 1.3 early data | Attempt side-effect request in 0-RTT test. | Endpoint restricted or protected with appropriate anti-replay guarantee. |
| Clock drift | Simulate skewed node clocks. | Consistent skew policy; no stale messages accepted past limit. |

## 21. Design Checklist

- [ ] Identified which messages/proofs/tokens could be captured and replayed.
- [ ] Every flow has explicit freshness rules and acceptance windows.
- [ ] Appropriate nonces/challenges or identifiers/counters are in place.
- [ ] Proofs are bound to issuer, subject, client, audience, method, URI, purpose, and transaction as needed.
- [ ] Signatures/MACs are verified before replay identifiers are claimed.
- [ ] Nonces/`jti`/event IDs are persisted via atomic operations.
- [ ] Replay store has namespacing, TTL, size limits, and cleanup.
- [ ] TTL covers both acceptance window and clock skew.
- [ ] Concurrency and multi-node/multi-region behavior are evaluated.
- [ ] TOTP/HOTP enforce anti-reuse and atomic counter/time-step updates.
- [ ] OIDC `state`, `nonce`, PKCE, and authorization codes are validated in their proper roles.
- [ ] SAML assertion/response IDs and `InResponseTo` are tracked.
- [ ] WebAuthn challenges are single-use; signature counters are not treated as the sole mechanism.
- [ ] DPoP proofs are bound to tokens and HTTP requests; `jti` has replay detection.
- [ ] Webhooks/API requests include event IDs, timestamps, and payload binding.
- [ ] TLS 1.3 0-RTT is not used for side effects lacking anti-replay guarantees.
- [ ] Idempotency is separated from replay prevention.
- [ ] Impact-based fail-open/fail-closed policies exist for store/dependency failures.
- [ ] Audit logs exclude secrets, raw tokens, or sensitive authentication data.
- [ ] Concurrent replay, retries, clock skew, TTL boundaries, and storage outages are tested.

## 22. Self-Check

**Question 1.** What is a replay attack?

**Answer:** It occurs when an attacker captures a valid message, proof, token, or request and resends it to reuse privileges or repeat actions.

**Question 2.** Does a valid signature prove a message has never been used before?

**Answer:** No. Signatures prove integrity and key-based origin; freshness, uniqueness, and context binding are required to prevent replay.

**Question 3.** Does a timestamp prevent replay on its own?

**Answer:** No. Timestamps only bound the time window. The same message can still be sent multiple times within that window without nonces/`jti`/counters or used state.

**Question 4.** Why isn't `jti` replay protection by itself?

**Answer:** `jti` is only an identifier. The server must atomically store/claim the identifier and check for duplicates within the proper namespace and TTL.

**Question 5.** Why is separate check-then-insert on a replay key unsafe?

**Answer:** Two concurrent requests can both read that the key does not exist and both proceed. Atomic primitives such as `SET NX` or unique constraints are required.

**Question 6.** How does replay prevention differ from idempotency?

**Answer:** Replay prevention rejects already-used proofs/messages; idempotency allows valid retries without duplicating side effects, typically returning the stored result.

**Question 7.** Can a valid TOTP within the time window be reused?

**Answer:** Yes. If the server checks only that the code is valid without storing the accepted time step, the same code can be reused within the same step. Atomic tracking is required.

**Question 8.** Which mechanisms does WebAuthn use to prevent replay?

**Answer:** The RP generates a random challenge bound to the transaction and checks challenge, origin, RP ID, signature, and user presence/verification; the challenge is consumed once.

**Question 9.** Why is a shared or consistent replay store needed in a multi-node system?

**Answer:** If each node has its own cache, the same proof can be accepted at another node. System-wide uniqueness guarantees or clearly authoritative partitions are required.

**Question 10.** When the replay store is unavailable, should systems always fail open to preserve availability?

**Answer:** No. For logins, transactions, or sensitive actions, failing to prove a proof is unused usually requires failing closed or using an approved backup mechanism. Decisions depend on impact and policy.

## Key Takeaways

**Replay detection** identifies and rejects the reuse of an already-accepted message or proof. A valid signature or recent timestamp is not enough: freshness, uniqueness, and context binding must be combined. Nonces/challenges, `jti`, sequence numbers, counters, and expirations solve different parts of the problem.

Used state must be claimed atomically in a properly namespaced replay store with the right TTL; concurrency, retries, clock skew, and multi-region topology all affect real-world guarantees. Separate replay prevention from idempotency, and apply mechanisms properly to OIDC/OAuth, SAML, WebAuthn, OTP, DPoP, webhooks, and TLS 0-RTT. **A proof should be accepted only once within the exact context in which it was issued; legitimate retries must be handled via controlled idempotency rather than reopening old proofs.**
