# Sequence Number — Using Sequence Numbers to Prevent Message Replay

## 1. What is a Sequence Number?

A **sequence number** is an incrementing or unique value attached to each message in a communication stream. The receiver uses it to identify fresh messages, out-of-order messages, and already-processed messages. In authentication security, sequence numbers are one way to defend against **replay attacks**, in which an attacker captures a valid message and resends it to repeat an operation or forge a fresh authentication attempt.

Example: An internal application signs requests with the client's private key. The first request carries sequence number 41, and the next request carries 42. The server verifies the signature and only accepts new sequence numbers against stored state. If an attacker copies request 41 and resends it later, the server recognizes that 41 has already been consumed and rejects it.

In the **Replay Protection** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, sequence numbers connect credentials, passwords, MFA, passkeys, certificates, tokens, and sessions. Learners need to understand how to bind sequence numbers to the right principal, credential, key, session, and direction; protect message integrity; handle concurrency, packet loss, and restarts; and thereby prevent replay in authentication and API flows.

**A sequence number is not a security mechanism by itself.** An attacker can modify the sequence number if it is not protected by a MAC, digital signature, or AEAD. The receiver must also track accepted state; if it only verifies the signature without remembering used sequence numbers, a validly signed message can still be replayed.

## 2. Replay Attacks and Their Impact in Authentication

A replay attack occurs when an attacker captures a valid message or authentication proof and resends it later. The attacker does not necessarily need to know the password or secret key; they only need to copy data that was already accepted.

Examples in authentication systems:

- Resending a signed password-change request.
- Replaying a used OTP or challenge-response code.
- Resending an API request to create a user, transfer funds, or grant privileges.
- Replaying a token exchange or credential registration message.
- Resending an inter-service message to trigger an action a second time.
- Replaying an old packet inside an authenticated protocol session.

The impact depends on the action: operations executed twice, unintended sessions created, privileges re-granted, account state altered, or the system treating stale proof as fresh.

Replay differs from credential guessing. Guessing tries to discover a secret; replay reuses valid observed data. Rate limiting and strong passwords help prevent guessing, but do not replace replay protection.

## 3. What Problem Does a Sequence Number Solve?

In an ordered stream, the sender attaches a sequence number to each message. The receiver checks that number against the stream's state:

- Valid new number: can be accepted and state updated.
- Already accepted number: replay detected and rejected, or stored result returned per idempotency policy.
- Number outside allowed window: rejected as too old or too far ahead.
- Invalid number or wrong stream: rejected.

Sequence numbers help the receiver distinguish fresh messages from old messages **if** the sequence number is integrity-protected and anti-replay state is reliably maintained.

It does not by itself prove who sent the message. Identity and key control still need to be verified using MAC, signature, certificate, token, or an appropriate cryptographic mechanism.

## 4. Required Properties of a Secure Sequence Number

A sound design requires the following properties:

1. **Scope uniqueness:** The same key/session/direction must never reuse a sequence number within the defined lifecycle.
2. **Integrity:** The sequence number is covered by the MAC/signature/AEAD along with the message content and context.
3. **Clear scoping:** Sequence numbers are bound to the right principal, credential, key, session, tenant, protocol, and transmission direction.
4. **Receiver-side tracking:** The server stores or derives accepted state to detect stale numbers.
5. **Atomic updates:** Two concurrent requests cannot both consume the same sequence number.
6. **Lifecycle management:** Resets, rekeys, restarts, and failovers do not cause numbers to be reused under the same key.
7. **Ordering policy:** Defines whether out-of-order packets are allowed or strict ordering is required.
8. **Error handling:** Packet loss, retries, and response timeouts must not cause the system to accept replays.

Sequence numbers generally do not need to be secret. What matters is that they cannot be altered undetected and cannot be reused within the key/session scope.

## 5. Trust Boundaries and Processing Flow

In a signature-authenticated API, the client builds the request and signs both the sequence number and the payload. The server verifies the signature, checks sequence state, and only then executes the action:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as API server
    participant K as Key / credential registry
    participant D as Replay state store
    C->>C: Increment sequence number
    C->>C: Sign method, path, body hash, and sequence
    C->>S: Request + sequence + proof
    S->>K: Verify key belongs to client
    K-->>S: Key and credential status
    S->>S: Verify MAC/signature/AEAD
    S->>D: Atomically check and consume sequence
    D-->>S: Valid new sequence
    S->>S: Check authorization and execute action
    S-->>C: Response
~~~

This ordering matters: do not execute the action before verifying integrity and anti-replay. At the same time, sequence consumption and action commit must be coordinated to avoid a valid request consuming a sequence number without a clear outcome.

The client must not self-declare the sequence state already accepted by the server. Replay state must be managed by the server or an authoritative verifier.

## 6. Sequence Number Scoping: Key, Session, Sender, and Direction

Do not use a single global counter for all users or all connections. A sequence number must belong to a clearly defined scope, for example:

| Scope | Meaning |
| --- | --- |
| **Per key** | Each credential/key has its own counter. |
| **Per session** | Counter is bound to an authenticated session. |
| **Per sender** | Each client/service has its own number space. |
| **Per direction** | Client-to-server and server-to-client have independent counters. |
| **Per channel/stream** | Each communication stream has its own ordering state. |
| **Per tenant** | Separates state by tenant when keys or sessions are partitioned that way. |

A key used bidirectionally needs independent sequence spaces or explicit coordination rules. If a client and server both increment one counter without coordination, they can accidentally collide on numbers. If multiple workers share one client key, a centralized allocator or non-overlapping number partitions are required.

A new key typically starts a new sequence space. State must be bound to the key identifier or key epoch so sequence number 1 of a new key is not mistaken for a replay of an old key, while old numbers under an old key are rejected once that key is revoked.

## 7. Protecting Sequence Numbers with MAC, Signature, or AEAD

A sequence number must not be left outside the authenticated portion of data. If an attacker can change number 41 to 42 when the signature only covers the body, the server can be tricked.

### MAC

Client and server share a secret key. The MAC must cover the sequence number and all critical context:

~~~text
authenticated_data =
    protocol_version
    || key_id
    || session_id
    || direction
    || sequence_number
    || method
    || canonical_path
    || body_hash

tag = HMAC(key, authenticated_data)
~~~

The server recomputes the MAC and compares using an appropriate constant-time comparison. Do not compute a MAC over the body alone if the method, path, audience, or sequence number can be modified independently.

### Digital Signature

With public-key authentication, the client signs canonical data including the sequence number. The server verifies the signature using the public key bound to the trusted credential/client. A valid signature alone is still insufficient: the server must check that the sequence number has not yet been accepted and that the credential remains active.

### AEAD

An authenticated encryption protocol may place the sequence number in the nonce, associated data, or both according to its specification. Do not invent custom nonce constructions. In particular, never reuse the same nonce under the same AEAD key if the algorithm requires unique nonces; reuse can leak plaintext or break integrity.

A sequence number can be used to derive nonces per protocol construction, but it must strictly follow the specification and key lifecycle.

## 8. Monotonic Counters and Strict Ordering

In a simple model, the receiver stores the last accepted sequence number. A new request is valid only if its number is greater than the stored value and within the policy's step limit:

~~~text
if received_sequence <= last_accepted_sequence:
    reject_as_replay()
else:
    verify_and_accept()
    last_accepted_sequence = received_sequence
~~~

This model works when the protocol requires strict ordering and there are no concurrent requests or packet loss to handle. It is easy to understand, but has a limitation: if request 12 arrives before request 11, the server accepts 12 and then rejects 11 even though 11 may be a valid request never received before.

For APIs or networks with concurrent requests, strict monotonic ordering can cause errors for legitimate users. In such cases, requests must be serialized, sequences allocated per stream, or a sliding window used.

## 9. Sliding Replay Window for Out-of-Order Messages

A **sliding window** allows accepting out-of-order messages within a bounded range while remembering which numbers have already been accepted.

State typically includes:

- H: highest accepted sequence number.
- W: window size.
- Bitmap: marks which numbers within the window have been received.

Example with window W = 8 and H = 100:

~~~text
Sequence:  93 94 95 96 97 98 99 100
Accepted:   1  0  1  1  0  1  0   1
~~~

In this example, 93, 95, 96, 98, and 100 have already been accepted; 94, 97, and 99 have not yet been received. Request 99 can be accepted if its proof is valid. Request 95 must be rejected because the bitmap indicates that number has already been consumed.

General rules:

- If sequence is greater than H, advance the window forward, clear bits that fall outside the window, and mark the new number.
- If sequence lies in `[H - W + 1, H]`, check the corresponding bit; a set bit indicates replay.
- If sequence is below the window, reject as too old.
- If sequence exceeds the maximum allowed forward jump, reject or require resynchronization per protocol.

A sliding window fits protocols that permit reordering. It must be updated atomically so two copies of the same sequence cannot both be accepted.

## 10. Pseudocode: Sliding Window Check

The pseudocode below illustrates handling after the message's MAC/signature has been verified:

~~~text
acceptSequence(state, seq):
    lock(state.scope)

    if seq > state.highest:
        delta = seq - state.highest

        if delta > state.maxForwardJump:
            unlock(state.scope)
            return reject("sequence jump too large")

        state.bitmap = shiftWindowLeftBy(delta, state.bitmap)
        state.bitmap = setNewestBit(state.bitmap)
        state.highest = seq
        persistAtomically(state)
        unlock(state.scope)
        return accept

    distance = state.highest - seq

    if distance >= state.windowSize:
        unlock(state.scope)
        return reject("too old")

    if bitIsSet(state.bitmap, distance):
        unlock(state.scope)
        return reject("replay")

    state.bitmap = setBit(state.bitmap, distance)
    persistAtomically(state)
    unlock(state.scope)
    return accept
~~~

This is a conceptual model. Bit direction conventions, initial sequence handling, integer bounds, locks/transactions, and persistence must be agreed upon. Do not copy pseudocode into a production library without testing overflow, race conditions, crash recovery, and concurrent duplicates.

## 11. Replay State Updates Must Be Atomic

Suppose an attacker sends the same request with sequence 77 twice almost simultaneously. If two workers both read the state "77 unused" before either writes back, both may execute the action.

Unsafe sequence:

1. Worker A reads the bitmap, sees the sequence is unused.
2. Worker B reads the same bitmap, also sees the sequence is unused.
3. A accepts and executes the action.
4. B accepts based on stale data and executes the action a second time.

Remedies:

- Database transactions with row locks or compare-and-swap.
- Atomic scripts/operations in the replay-state store.
- Unique constraint on `(key/session scope, sequence number)` if storing individual sequences.
- Idempotent state transitions and transaction IDs for actions.
- Serializing requests per key/session if throughput permits.

Signature verification can be performed before acquiring the lock to reduce lock hold time, but checking and consuming the sequence must be atomic. Only after successful consumption may the request proceed to execute the corresponding action.

## 12. Persistence, Restart, and Failover

If a server keeps sequence state only in RAM, a restart can lose records of received numbers. An attacker can replay an old request after a node restarts and the server will treat it as fresh.

The design must decide:

- Where is replay state durably persisted?
- When a process restarts, is state recovered before accepting traffic?
- When failing over to another node, does the new node have the same state?
- If the state store is unavailable, are sensitive requests rejected or handled via a defined safe mechanism?
- Can backups/restores roll back sequence state?
- Can replication lag allow two nodes to both accept the same sequence?

For authentication or sensitive actions, never fail open by skipping replay checks when the state store errors. Temporarily reject requests, require establishing a new session/key, or use a designed fallback mechanism.

### Never Blindly Restore Replay State from Stale Snapshots

If a backup is restored to a point before sequence 500 was accepted, request 500 could be replayed. Monotonic security epochs, durable logs, replicated state, or forced rekeying/session rotation after disaster recovery are needed so old sequence spaces are never reused.

## 13. Counter Reset, Rekey, and Epoch

Sequence numbers are finite and can be exhausted. Some protocols use 32-bit or 64-bit counters; they must never wrap around to 0 under the same key if doing so would make old numbers valid again.

When a reset is required:

1. Terminate or suspend the current stream/key.
2. Establish a new key through an authenticated rekeying process.
3. Associate the new key with a new key ID or epoch.
4. Initialize fresh replay state for that key/epoch.
5. Reject messages under the old key after the transition point per policy.
6. Audit the time and reason for the rekey.

An epoch helps separate key/session lifecycles. However, the epoch itself must also be cryptographically authenticated and monotonically managed; if a client can supply arbitrary epochs, an attacker can force the server to reset the replay window.

Never accept a sequence number resetting to a lower value just because the client restarted. The client must perform authenticated resynchronization/rekeying or use a durable counter.

## 14. Sequence Numbers in Signed API Requests

An API request may carry:

| Component | Purpose |
| --- | --- |
| `key_id` | Selects the registered credential; not a secret. |
| `sequence_number` | Detects old or duplicate requests. |
| `timestamp` | Bounds freshness by time. |
| `method`/`path` | Binds the request to an operation and endpoint. |
| `body_hash` | Binds the payload content. |
| `audience`/`host` | Prevents redirecting the request to another service. |
| `session`/`epoch` | Binds to the right session or key lifecycle. |
| `MAC`/`signature` | Protects the entire canonical data. |

Illustrative logical structure:

~~~text
canonical_request =
    protocol_version
    || key_id
    || session_id
    || sequence_number
    || timestamp
    || HTTP_method
    || canonical_path_and_query
    || audience
    || SHA256(body)

proof = Sign(private_key, canonical_request)
~~~

The server verifies the credential, signature, timestamp, audience, session, and sequence state before processing. Canonicalization must be specified precisely so client and server produce the exact same string; if path, query, or body are normalized differently, verification failures or vulnerabilities where one request is signed and another is executed may arise.

Sequence numbers prevent replay within the defined scope. Timestamps limit age; nonces can provide uniqueness per request. These mechanisms complement one another and should not be arbitrarily substituted for each other.

## 15. Sequence Numbers and Idempotency Keys Serve Different Purposes

Sequence numbers prevent re-accepting a message within the same ordering space. An **idempotency key** ensures a business operation can be retried without creating unintended duplicate effects.

Example: A client sends a transaction creation request with sequence 51. The server consumes the sequence and commits the transaction, but the response is lost on the network. The client retries:

- If it resends exact sequence 51, replay defense may reject it.
- If the client increments to 52, the server may treat it as a new transaction creation operation and create a duplicate record.
- If the request carries an idempotency key bound to the business operation, the server can return the committed result instead of creating a second transaction.

Therefore:

- Sequence numbers establish message freshness within a security stream.
- Idempotency keys identify a single business operation across retries.
- Idempotency results must be stored scoped to principal/client and action.
- Do not use an idempotency key in place of a MAC/signature or replay state.
- Do not use a sequence number as a generic idempotency key across multiple endpoints.

## 16. Timestamps, Nonces, and Sequence Numbers

| Mechanism | How It Prevents Replay | Strengths | Limitations |
| --- | --- | --- | --- |
| **Timestamp** | Accepts messages only within a time window. | Easy freshness check, no continuous counter needed. | Same message can still be replayed multiple times in the window without state. |
| **Nonce** | Requires a unique random value and records used nonces. | No ordering needed; fits individual challenges/requests. | Must store consumed nonces during validity window and prevent duplicates. |
| **Sequence number** | Checks fresh sequence number against sender/session state. | Detects replay and helps detect reordering/gaps. | Requires counter management, durable state, and concurrency synchronization. |
| **Challenge-response** | Server generates fresh challenge; client proves credential possession. | Binds proof to a specific authentication event. | Challenge must have entropy, expiry, purpose, and one-time consumption. |

Timestamp + nonce or timestamp + sequence number can be combined. Timestamps bound age; sequences/nonces detect duplicates within the window. Challenge-response fits interactive login; sequence numbers are often useful for continuous message streams or signed-request APIs.

## 17. Sequence Numbers Do Not Replace TLS or Token Validation

TLS provides channel protections such as encryption, integrity, and protocol-level anti-replay mechanisms. However, applications still need to understand the threat model of business requests:

- TLS does not stop a legitimate client from resending the same business operation over a new connection.
- A valid token can be reused multiple times within its lifetime if it is a bearer token and the resource server permits it.
- Application-layer sequence numbers do not replace checking token signatures, issuer, audience, expiry, and scope.
- If TLS terminates at a proxy, the proxy-to-backend channel and forwarded metadata must be protected.
- Application-layer replay state must be bound to credential/session, not solely to the TCP connection.

Do not infer that a request cannot be replayed simply because it travels over HTTPS. HTTPS protects transit; preventing action duplication requires appropriate semantics and state at the application or protocol layer.

## 18. Examples in Protocols and Authentication Systems

### IPsec ESP

ESP carries a sequence number in its header to support replay detection. The receiver can use an anti-replay window and verify integrity/authentication before accepting a packet. The sequence number is bound to the Security Association; when rekeying creates a new SA, sequence state and keys must be managed per SA lifecycle.

### Inter-Service Request Signing Protocols

A service uses a client certificate or private key to sign method, path, body hash, and sequence number. An API gateway verifies the certificate/key, signature, and sequence state before forwarding the request to the business service. If multiple gateway instances share a client key, replay state must be consistent across instances.

### Interactive Login

In login challenge-response, the server generates a one-time random challenge bound to the login session. This is not necessarily an incrementing sequence number, but shares the same goal of ensuring proof is valid only for the specific transaction and cannot be reused.

### TCP Sequence Numbers

TCP has sequence numbers to number bytes, handle ordering, and manage retransmissions. However, TCP sequence numbers are not an application cryptographic authentication mechanism and do not replace MACs/signatures, TLS, or business-layer replay defense. TCP sequence numbers must not be used to decide whether a login request or transaction is permitted to execute again.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sequence number omitted from MAC/signature | Attacker modifies number to pass check. | Sign/MAC full context and sequence. |
| Verifying signature without storing replay state | Valid signature replayed multiple times. | Track and consume sequence/nonce. |
| Sharing one counter across multiple clients | Collisions, false rejections, or missed replays. | Scope per key/session/sender/direction. |
| Resetting counter on restart under same key | Old requests may be re-accepted. | Durable counter, epoch, or rekey. |
| Non-atomic replay state update | Two copies both accepted. | Atomic consume/transaction/CAS. |
| Strict ordering with parallel requests | Valid out-of-order requests rejected. | Serialize or use sliding window. |
| Sliding window too wide | Old replays accepted longer than needed. | Size window per latency/reorder and threat model. |
| Unbounded forward jump | Attacker pushes H far ahead, locking out valid requests. | Max forward jump and authenticated resynchronization. |
| Allowing wraparound | Old numbers become valid again. | Rekey before counter exhaustion. |
| Relying on timestamp alone | Repeated replays inside time window. | Combine with nonce/sequence state. |
| Using sequence as idempotency key | Retries create duplicates or false rejections. | Manage idempotency separately. |
| Stale state cached across nodes | Stale node accepts replay. | Replication/invalidation and consistency policy. |

## 20. Pseudocode: Verifying a Signed Request with a Sequence Number

The pseudocode below shows the conceptual processing order:

~~~text
handleSignedRequest(request):
    credential = lookupCredential(request.keyId)
    require credential exists and credential.status == "active"
    require request.audience == thisService
    require request.sessionId belongsTo credential.principal
    require request.timestamp withinAllowedWindow

    canonical = canonicalize(
        version,
        keyId,
        sessionId,
        direction,
        sequenceNumber,
        timestamp,
        method,
        pathAndQuery,
        audience,
        hash(request.body)
    )

    require verifyProof(credential.publicKey, canonical, request.proof)

    replayResult = atomicallyCheckAndConsume(
        scope = credential.keyId + sessionId + direction,
        sequence = request.sequenceNumber
    )
    require replayResult == "new"

    require currentAccountAndTenantPolicyAllows(credential.principal)
    require authorizationAllows(credential.principal, request.action)

    return executeWithIdempotencyPolicy(request)
~~~

In a real system, the ordering between sequence consumption and the business transaction must be defined. If consumed first and the business commit fails, retrying the same sequence will be treated as a replay. An idempotency record, transaction/outbox, or queryable status can be used so the client learns the outcome. Never remove replay protection just to make retries easier.

## 21. Real-World Scenario: MFA Change Request Replayed

An account management application allows clients to sign requests to change the MFA method. The request contains principal, action, new method, and signature. Initially, the server verifies the signature and performs the change, but does not check a request ID or sequence.

An attacker captures the signed request via a compromised device or unprotected logs. Later they resend the request:

- If the request remains valid, the server may re-execute the operation.
- If the endpoint has side effects such as sending notifications, creating credentials, or resetting recovery state, those effects may repeat.
- If the request can be used in a different context because the signature omits audience/session/path, it may be transplanted to another endpoint.

### Defensive Design

1. The client attaches a sequence number scoped to the key/session.
2. The signature covers sequence, method, canonical path, audience, body hash, and session context.
3. The server verifies the credential is active and the signature is valid.
4. The server atomically consumes the sequence in replay state.
5. The server checks step-up/authorization and performs the change.
6. An idempotency key is bound to the MFA-change operation so retries return the committed result without making duplicate changes.
7. Audit metadata is recorded and notifications are sent to a verified channel.

If an attacker replays the old request, the sequence is already consumed and rejected. If the client retries due to a timeout, the idempotency record resolves the outcome of the same business operation.

## 22. Testing Sequence Numbers and Replay Protection

| Scenario | Expected Result |
| --- | --- |
| New sequence, valid MAC/signature | Accepted and replay state updated. |
| Already-accepted sequence | Rejected as replay or stored idempotent result returned per policy. |
| Stale sequence outside window | Rejected. |
| Out-of-order sequence within window | Accepted if unused and proof valid. |
| Modified sequence with unchanged body | MAC/signature fails. |
| Modified body/path/audience | Proof fails due to canonical request mismatch. |
| Two concurrent requests with same sequence | Only one request consumes successfully. |
| Client restart | Does not reuse sequences under same key; resyncs/rekeys per protocol. |
| Server restart | Replay state restored or old keys/sessions safely invalidated. |
| Failover to another node | New node has sufficiently fresh state; does not accept duplicates. |
| Sequence near max limit | Rekey performed before wraparound. |
| Sequence jumps too far | Rejected or authenticated resync required. |
| Credential suspended/revoked | Rejected despite new sequence and valid signature. |
| Valid timestamp but duplicate sequence | Rejected as replay. |
| Idempotency retry after response timeout | Returns result of committed operation, no second side effect. |
| Replay state store failure | Does not skip replay checks for sensitive actions. |
| Two directions sharing a key | Sequence spaces separated or coordinated without overlap. |
| Key rotation/new epoch | New state initialized; old key handled per policy. |

### Performance and Operational Testing

- Measure latency of atomic replay-state updates.
- Test contention when one key/session has high concurrent request volume.
- Check storage capacity for replay windows and retention duration.
- Check propagation delay when updating state across multiple nodes.
- Measure false rejections caused by request reordering or clock skew.
- Test recovery after crashes, backup restores, and disaster recovery.
- Verify logs contain no secrets, private keys, tokens, or sensitive content.

## 23. Sequence Number Design Checklist

- [ ] Identify replay threats and messages/actions requiring protection.
- [ ] Scope sequences by key, principal, session, sender, direction, and epoch.
- [ ] Choose sufficient counter width and plan rekeying before wraparound.
- [ ] Cover sequence number along with method/path/body hash/audience/session in MAC/signature/AEAD.
- [ ] Verify credential and active status before accepting.
- [ ] Persist authoritative replay state and update atomically.
- [ ] Choose strict ordering or sliding window based on reordering/concurrency requirements.
- [ ] Set a forward-jump limit and handle authenticated resynchronization.
- [ ] Do not reset counters under the same key after restarts/restores.
- [ ] Use epoch/key IDs to manage rekeying and sequence-space lifecycles.
- [ ] Handle retries via separate idempotency; do not confuse idempotency with replay defense.
- [ ] Define behavior when the replay-state store/cache/replication fails.
- [ ] Check both fresh requests and sessions/tokens derived from the credential.
- [ ] Test duplicates, out-of-order delivery, races, restarts, failovers, and wraparound.
- [ ] Audit outcomes and correlation IDs without logging secrets or raw tokens.

## 24. Self-Check Questions

**Question 1.** Why must the sequence number be included in the signed or MAC-protected data?

**Hint:** Without integrity protection, an attacker can alter the sequence number to make an old message look fresh.

**Question 2.** Why is verifying the signature alone insufficient to prevent replay?

**Hint:** An old message still has a valid signature. The server must track accepted sequences/nonces.

**Question 3.** What limitation does a strict monotonic counter have when requests arrive out of order?

**Hint:** When a higher number arrives first, a valid lower number may be rejected; a sliding window or request serialization may be more appropriate.

**Question 4.** Why must replay state be persisted durably across restarts?

**Hint:** If state is lost, old requests can be accepted again. Durable state, epochs, or rekeying before serving traffic is required.

**Question 5.** How do sequence numbers and idempotency keys differ?

**Hint:** Sequences prevent message replay in a security stream; idempotency keys prevent a business operation from executing multiple times on retry.

**Question 6.** Why must two concurrent requests with the same sequence result in only one being accepted?

**Hint:** If check and update are non-atomic, both workers can read stale state and both execute the action.

**Question 7.** When a counter approaches wraparound, can it be reset to 0 under the same key?

**Hint:** No, if old numbers could become valid again. A new key/epoch is required and the old key must be rejected per policy.

## 25. Key Takeaways

**Sequence numbers prevent replay by binding each message to a position in a stream and having the receiver remember accepted numbers.** The mechanism is secure only when the sequence is protected by MAC/signature/AEAD, properly scoped by key/session/sender/direction, and replay state is updated atomically and durably across restarts and failovers. Strict ordering fits sequential streams; sliding windows handle out-of-order messages. Counters require epochs/rekeying before wraparound; timestamps and nonces can supplement but not arbitrarily replace them. Sequence numbers also differ from idempotency keys: one prevents message replay, while the other keeps business operation retries from creating duplicate effects.
