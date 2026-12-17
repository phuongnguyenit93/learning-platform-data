# Message Replay Outside TLS When Lacking Challenges and Transaction Binding

TLS protects data on a connection using encryption, integrity authentication, and mechanisms that detect repeated or out-of-order records within a session. However, an application message can be re-sent over a new TLS connection, forwarded through a queue, re-processed after a timeout, or verified on another system that no longer holds the original TLS session context. If an application checks only the signature or certificate without checking message freshness and context, previously valid evidence can be replayed to request the operation again.

**Proving key control does not prove a message is fresh, a transaction remains valid, or the subject intends to execute the operation a second time.** To prevent replay outside TLS boundaries, systems need single-use challenges, freshness data, binding of messages to specific transactions, and duplicate-execution guards at enforcement points.

This lesson covers the scope of TLS protection, application-layer replay patterns, how to design challenge-response, nonces, timestamps, and transaction binding, integration with digital signatures and certificates, as well as distributed systems, retries, and testing. The content falls under general security, independent of programming language and deployment platform.

## 1. What Is Message Replay?

Replay occurs when a party re-sends a previously created message or authentication proof intending for the system to accept and process it as a new request. An attacker does not necessarily need to decrypt or alter contents. If the old message still passes signature, token, or structural checks, a system lacking freshness checks may accept it again.

Examples:

- A digitally signed request to transfer value is re-sent after the first transaction succeeded.
- An authentication message is captured and re-sent over a different TLS connection.
- A callback or queued message is re-delivered multiple times because the sender received no response.
- A valid signature for transaction A is submitted to an endpoint handling transaction B because the message fails to bind audience or transaction ID.
- An already answered challenge is re-submitted because the system failed to mark the challenge as used.
- A gateway-authenticated request is forwarded again to a backend due to retries or proxy configuration.

Replay can be malicious or an unintended operational consequence. In both cases, the system must distinguish a fresh request from a re-submission of the same proof.

### Goals of Anti-Replay Measures

An anti-replay design must ensure:

1. The message is tied to the exact verified subject or key.
2. The message is tied to the exact service, endpoint, and purpose.
3. The message is tied to the exact approved transaction or operation.
4. Proof is fresh within a defined time window.
5. Single-use challenges or identifiers cannot be accepted a second time.
6. Proof verification and consumption occur consistently before sensitive operations execute.

Merely adding a timestamp or nonce to a payload is insufficient unless the system verifies and tracks its usage state.

## 2. What TLS Protects and What It Does Not

TLS provides a protected transport channel between two TLS endpoints. With modern TLS, records are cryptographically authenticated, using sequence management and session state to detect modification, duplication, or reordering of records within that connection.

This scope differs from an application receiving the same valid message again over a different connection.

| Scenario | Does TLS Normally Protect? | Does the Application Still Need Controls? |
|---|---|---|
| Modifying record data inside a connection | Yes, via integrity authentication | Still must validate business semantics |
| Replaying old TLS records into the same session | Record sequence and authentication detect it | Never build custom logic overriding TLS sequence handling |
| Re-sending the same request over a new TLS connection | Does not know the request was already processed | Yes, requires anti-replay and idempotency handling |
| Passing signed messages through a queue | TLS protects only each individual leg | Yes, requires end-to-end freshness and transaction binding |
| Proxy terminates TLS and opens a new connection | Each leg has separate transport protection | Yes, must preserve identity, context, and duplicate guards |
| Storing a request and re-sending minutes later | The old TLS channel is no longer the new request's context | Yes, requires checking expiration and transaction state |
| TLS 1.3 early data (0-RTT) | Cryptographically protected but carries distinct replay risks | Yes, restrict operations or use suitable anti-replay mechanisms |

TLS is not a business state store. It does not know whether a transaction has posted, an order has executed, or a callback has been processed. Applications must retain the state needed for those decisions.

### TLS 1.3 Early Data

TLS 1.3 can permit clients to send early data during resumption before the handshake finishes normally. Early data has different replay properties from post-handshake data; the same data can be replayed under certain conditions if the server or infrastructure lacks appropriate anti-replay protections.

Do not assume every server, load balancer, or node shares a global anti-replay store. For state-changing actions such as money transfers, privilege changes, account creation, or non-idempotent writes, the safe approach is typically disallowing processing via early data, or allowing only requests designed to tolerate replay with dedicated controls.

## 3. Why Digital Signatures and Certificates Do Not Prevent Replay on Their Own

Digital signatures let verifiers confirm data was signed by the corresponding private key and unaltered after signing. Certificates bind public keys to identities or attributes under CA policy.

If the exact same message is re-sent intact, its signature remains valid. The certificate may also remain unexpired and unrevoked. Therefore:

- A valid signature does not prove the message was just created.
- A valid certificate does not prove the subject is requesting a new action.
- Proof of key control does not prove the subject intends to repeat a transaction.
- A new TLS handshake does not make an old payload fresh.
- A timestamp inside a payload has no effect unless validated against a time window and policy.

For example, a subject signs the message "approve transaction T-104." The system verifies the signature and executes the transaction. If the same message is re-sent and the system fails to store processed transaction IDs, it may execute again.

Hence, signatures must cover all fields needed to uniquely identify the message, and systems must verify freshness and transaction state.

## 4. Challenge-Response and Single-Use Challenges

Challenge-response requires the prover to produce proof bound to a fresh value issued by the verifier. The challenge is typically a random, unpredictable nonce usable only within a specific scope and lifetime.

General flow:

~~~mermaid
sequenceDiagram
    participant V as Verifier
    participant P as Subject / client

    V->>P: Issue random challenge and transaction context
    P->>P: Generate proof binding challenge to transaction
    P->>V: Send proof and credential reference
    V->>V: Verify signature or proof
    V->>V: Check challenge, expiration, and transaction binding
    V->>V: Consume challenge atomically
    V->>V: Execute or reject transaction
~~~

Key steps:

1. The verifier generates a challenge using a secure random source.
2. The challenge is tied to a specific principal, purpose, endpoint, or transaction.
3. The prover creates a signature or proof covering the challenge and specified context.
4. The verifier validates signature, certificate, challenge, expiration, and all binding fields.
5. The verifier atomically marks the challenge as used.
6. Only after all checks succeed does the system execute the operation.

If the same proof is re-sent, the consumed challenge must cause subsequent submissions to be rejected or handled per defined idempotency policy.

### Challenge Requirements

Challenges should:

- Be generated with a suitable cryptographic random number generator.
- Have sufficient length and entropy to be practically unpredictable.
- Have a unique identifier within system scope.
- Be bound to the required principal or authentication session.
- Be bound to action, audience, and transaction context.
- Have a short lifetime suited to the workflow.
- Be consumed only once, unless protocol specifies otherwise.
- Never be accepted again after expiration or cancellation.

Challenges are not long-term secrets. Nevertheless, they must be protected from tampering, substitution, and out-of-context reuse.

## 5. Nonces, Timestamps, and Sequence Numbers

Three mechanisms are commonly used to control freshness, yet solve different problems.

| Mechanism | Function | Limitation |
|---|---|---|
| Nonce | Unique or random value distinguishing a single request | Requires storing used state or uniqueness checking |
| Timestamp | Bounds the age of a message | Does not stop repeated submissions within the valid window |
| Sequence number | Detects missing, duplicate, or out-of-order messages in a stateful stream | Requires synchronization and per-subject/stream state management |

### Nonce

A nonce (number used once) must be checked to guarantee it has not been consumed within the applicable scope. If a system verifies only that a nonce is well-formed without storing or checking uniqueness, the same nonce can be replayed.

Nonces can be server-issued upfront or client-generated. With challenge-response, server-issued nonces control purpose and lifetime. With self-contained requests, clients may generate nonces while servers still check uniqueness and bind them to principal, audience, and request.

### Timestamp

Timestamps filter out messages that are too old or too far in the future. Rules are needed for:
- Uniform time zones and representations.
- Maximum clock skew.
- Acceptance window.
- Time sources and clock drift monitoring.
- Behavior when timestamps are missing or malformed.

A timestamp alone cannot stop replay inside the acceptance window. An attacker can submit the exact same message multiple times within seconds if the system tracks neither nonces nor transaction state.

### Sequence Number

Sequence numbers suit protocols with numbered message streams. The recipient tracks the next expected number or highest accepted state. They must be bound to the exact principal and stream; if shared or resettable without controls, attackers can exploit desynchronization.

Never invent custom sequence numbers to replace TLS record protection. Sequence numbers here refer to business or application-protocol state.

## 6. Transaction Binding

Transaction binding ensures proof was created for the exact transaction the system will execute. A signature or challenge covering only a generic nonce is insufficient if it fails to bind business contents.

For a financial operation, data requiring binding can include:

- Unique transaction ID.
- Source account or originator.
- Recipient or destination.
- Amount and currency.
- Operation type.
- Timestamp or expiration.
- Target audience or service.
- Nonce/challenge.
- Data version or payload digest.

For non-financial operations, binding may require resource ID, action, change payload, tenant, object version, or approved scope.

Example:

~~~text
transaction_id: TX-2048
principal: partner-a/approval-agent
action: approve
resource: invoice/INV-901
amount: 125000
currency: VND
audience: approval.example
challenge: 8f...c2
expires_at: 2026-12-12T05:10:00Z
~~~

This illustrates a logical structure. Real messages must use a clearly specified format and consistent data representation.

### Why Binding Matters

If a signature covers only "approve" without covering transaction ID or resource, a proof created for invoice A can be sent to the endpoint processing invoice B. If a signature covers amount without covering recipient, a message can be redirected to another recipient.

Verifiers must reconstruct or check the exact set of signed fields. Never trust critical fields supplied outside the signature or assembled independently by the backend after proof verification.

## 7. Binding to Audience, Endpoint, and Purpose

A message valid for one service must not be reusable at another service. Audience binding limits where a message can be accepted.

Messages or proofs may need to include:
- Audience/service ID.
- Operation or API action.
- Endpoint or resource scope per profile.
- Protocol/context identifier.
- Issuer and subject/principal.
- Transaction ID and challenge.

For instance, a proof created for an approval service must not be accepted at an account-profile update service merely because the same public key can verify the signature.

### Domain Separation

When using digital signatures, signed data should have clear context delimiters (domain separation). This prevents a signature generated for one protocol or purpose from being mistaken for another.

Use a context string or a versioned structure with defined message types. Crucially, both parties must agree on encoding and verification; never add or omit fields post-signing.

## 8. Exactly What Content Should Be Signed?

A signature protects only the data included in the signed input. If a system signs part of a payload while reading remaining fields from unprotected sources, attackers can alter context undetected by the signature.

A proof structure may include:

- Schema version.
- Message type.
- Principal or key identifier.
- Audience.
- Action.
- Resource/transaction ID.
- Digest of business payload.
- Challenge or nonce.
- Timestamp and expiry.
- Idempotency key if used by design.

### Canonicalization

If the payload is JSON, XML, or a format with multiple equivalent representations, both parties must agree on how to produce the signed bytes. If signer and verifier canonicalize differently, verification failures or mismatches between signed content and executed interpretation can occur.

Principles:

- Use specified schemas and serialization.
- Define field ordering, data types, and value representations clearly.
- Never omit critical fields when computing digests.
- Reject duplicate fields and invalid values explicitly.
- Never let one side sign bytes while the other executes a different interpretation.
- Use cryptographic digests compliant with approved profiles and signature algorithms.

Never sign an arbitrary display string and let the backend assemble the transaction from scattered sources.

## 9. Atomic Nonce Verification and Consumption

A common bug is checking that a nonce does not exist, executing the operation, and only afterward writing the nonce to storage. Two concurrent requests can both pass the check before either records state, causing both to be accepted.

The workflow requires an atomic operation equivalent to "insert only if absent" or compare-and-set with consistency guarantees.

~~~text
Receive proof
   |
   v
Verify signature and transaction binding
   |
   v
Check nonce unexpired
   |
   v
Attempt atomic nonce consumption
   |
   +-- Already exists / used --> Reject replay
   |
   +-- Consumed successfully
             |
             v
       Execute transaction
~~~

Avoid marking nonces used after executing the action. If two parallel requests arrive, both can slip through.

### Handling Errors Between Consume and Commit

If a nonce is consumed yet the transaction fails before commit, a legitimate retry may be rejected. This is a transactional design issue solved via `processing` states, idempotency records, or a transaction store coordinating request intake and business changes.

Never automatically delete a nonce upon error without knowing whether the failure occurred before or after side effects executed. States may be needed for:
- received
- processing
- committed
- failed-before-effect
- outcome-unknown

States must have clear semantics and recovery procedures.

## 10. Distinguishing Anti-Replay from Idempotency

Anti-replay and idempotency are related but distinct.

- **Anti-replay:** prevents an already accepted proof or message from being reused as a new request.
- **Idempotency:** ensures multiple submissions of the same logical request do not produce unintended duplicate side effects; the system can return the stored result.

For example, a client submits a transaction creation command and times out before receiving the response. The client does not know whether the server committed. If the server rejects every retry because the nonce was used without returning the prior outcome, the client cannot determine transaction status. An idempotency key lets the client re-send the same logical operation and receive the recorded outcome instead of repeating side effects.

| Property | Anti-Replay | Idempotency |
|---|---|---|
| Goal | Do not re-accept already used proofs | Do not create duplicate side effects for the same logical operation |
| Common data | Nonce, challenge, timestamp, sequence | Idempotency key, transaction ID |
| Behavior on re-submission | Reject or flag replay | Return stored status/result per policy |
| Scope | Freshness and uniqueness of evidence | Uniqueness of business operation |
| State requirement | Track consumed proofs | Store operation state and outcome |

A system may require both. Never use idempotency keys as authentication proof; never rely on single-use nonces in place of transaction outcome management.

### Rules for Retries

When the same transaction ID and idempotency key are re-sent:
- Re-verify identity and permissions per policy.
- Confirm payload matches the original request.
- If the transaction already committed, return the stored result without repeating side effects.
- If the request is processing, return in-progress status or retry guidance.
- If the same key carries a different payload, reject as a conflict.
- Never allow altering recipient, amount, or resource during a retry.

## 11. Replay Across Proxies, Gateways, and Multiple Hops

TLS often terminates at a gateway or reverse proxy, which then opens a new connection to a backend. Backends therefore cannot rely implicitly on the original client TLS state.

Cases to consider:

- Gateways retrying requests after timeouts.
- Load balancers routing retries to another node.
- Message brokers redelivering unacknowledged messages.
- Webhook senders re-sending callbacks.
- Authenticated requests queued and processed later.
- Backends receiving the same assertion via two network paths.

If each hop checks only its own TLS leg, the system can still process the same business message multiple times. An end-to-end transaction ID, nonce, or idempotency key is required, protected and checked where side effects occur.

### Do Not Mint New Transaction IDs on Retry

Gateways must not generate a new transaction ID every time they retry a received logical request. Doing so leads backends to treat each retry as an independent transaction. Business IDs must remain constant across hops and retries for the same operation.

### Enforce Checks Where Side Effects Occur

If the gateway consumes nonces while the backend writes data or moves funds, clarify which component is the source of truth for transaction state. Anti-replay at the gateway is insufficient if backends can be called directly or receive duplicate messages along another path.

The component executing side effects must be able to detect already-processed transactions or receive a verified decision from an authoritative component over a protected channel.

## 12. Synchronizing Anti-Replay in Distributed Systems

Multiple nodes may process requests for the same principal or transaction. If each node maintains its own nonce cache, the same proof can be sent to node A and then node B and accepted by both.

Example:

~~~text
Request proof P
    |
    +----> Node A: nonce unseen -> accept
    |
    +----> Node B: nonce unseen -> accept
~~~

To prevent this, nodes need a shared state source or partitioning mechanism ensuring requests in the same scope are processed consistently.

Options:
- Shared nonce store supporting atomic insert-if-absent operations.
- Partitioning by principal or transaction so all requests for a key reach one authoritative owner.
- Transaction store enforcing unique constraints on challenge/transaction IDs.
- Consensus or distributed locks where modeled and evaluated.
- Acceptance windows with explicitly synchronized replay caches.

Evaluate:
- Synchronization latency.
- Consistency under node partitions.
- Behavior when state stores are unavailable.
- Failover and recovery capabilities.
- Nonce retention lifetimes and expired-entry cleanup.
- Prevention of overwrites or rollbacks of consumed state.

For sensitive operations, individual nodes must never independently accept nonces when unable to reach shared state if doing so enables accepting the same proof multiple times.

## 13. Time Windows, Clock Skew, and State Retention

Timestamps are often paired with nonces to bound stored state. Verifiers accept timestamps only within an appropriate window and then check that the nonce has not been used.

For example, a system may accept proofs generated within a short interval around the current time. Exact values depend on network latency, clock synchronization, risk level, and business workflow; no single window fits every system.

### Clock Skew

If client and server clocks diverge, valid requests may be rejected or stale requests accepted longer than intended. Ensure:
- Time synchronization from trusted sources.
- Clock drift monitoring.
- Explicit skew bounds.
- Rejecting timestamps too far in the future.
- Never widening windows merely to mask clock bugs.
- Pairing with nonces or challenges to stop duplicates within the window.

### Nonce Retention Duration

Nonces must be retained at least long enough to cover the entire window during which a proof can be accepted, plus a safety margin for latency and synchronization. Deleting a nonce before the window closes allows stale proofs to be accepted again.

Retention must be calculated from acceptance policy and proof expiration, not merely from server receipt time.

## 14. Challenges Must Bind to the Exact Principal and Transaction Session

If a challenge is merely a generic random value unbound to user or transaction, it can be transplanted across sessions or subjects.

A challenge record can store:
- Challenge ID and nonce.
- Principal or credential required to prove possession.
- Target audience or service.
- Action and resource.
- Transaction ID or digest of transaction contents.
- Creation and expiration timestamps.
- Status: issued, consumed, expired, or cancelled.
- Attempt count and processing status if required by policy.

Upon receiving proof, the server must match the full context. If principal, transaction, or audience differs, or the challenge is expired, the proof must be rejected.

### Preventing Post-Challenge Transaction Substitution

A dangerous flaw occurs when a server issues a challenge after a user views transaction A, yet upon receiving proof reads transaction B from the current request without comparing against bound content. The user signed or confirmed A while the system executes B.

Challenges must be bound to a digest or summary of the displayed and approved transaction. Any modification to critical fields must create a new transaction context and require fresh confirmation.

## 15. Digital Signatures and Anti-Replay Messages

For digitally signed messages, signature input should include enough fields to verify both origin and context. Example logical structure:

~~~text
message_type
protocol_version
issuer_or_trust_domain
principal_id
credential_or_key_id
audience
action
resource_id
transaction_id
payload_digest
challenge_nonce
issued_at
expires_at
~~~

Verifier steps:
1. Verify certificate and trust path.
2. Verify credential purpose and identity.
3. Verify signature over the exact canonical representation.
4. Confirm principal and credential remain active.
5. Match audience, action, resource, and transaction.
6. Verify `issued_at`, `expires_at`, and challenge.
7. Atomically consume the nonce or transaction proof.
8. Enforce authorization and business logic.
9. Store outcome for idempotent retries.

If the signature covers only the payload without audience or transaction ID, proof can be reused in another context. If the signature covers all fields yet the backend executes values from another source, binding is still broken.

## 16. Replay in Webhooks, Message Queues, and Callbacks

Webhook and message queue systems routinely require retry support. Message redelivery is a normal operational property, so duplicates cannot simply be rejected without handling rules.

### Webhooks

A webhook should include:
- Unique Event ID.
- Verified issuer or sender identity.
- Timestamp or expiry.
- Signature covering event ID and payload.
- Target audience/endpoint.
- Tracking of processed event IDs.
- Idempotent handlers so retries do not repeat side effects.

### Message Queues

Queues may redeliver messages if a consumer finishes processing before acknowledging or if an ack is lost. Consumers should:
- Verify origin and signature when messages require end-to-end proof.
- Use stable message IDs or transaction IDs.
- Persist processing state durably.
- Use transactions or inbox/outbox patterns when coordinating message persistence and side effects.
- Never rely on queue "exactly once" claims as the sole guarantee for external side effects.

### Callbacks

Callbacks can be re-sent or arrive out of order. Receiving systems must confirm the event remains valid, matches the right subject and transaction state, and has not already been processed. An old callback must never revert an already completed transaction to an earlier state.

## 17. Transaction State and State Transition Ordering

Anti-replay must work alongside business state machines. A unique transaction ID is insufficient if the system permits backward transitions or out-of-order messages.

For example, a transaction has states:
- created
- pending_approval
- approved
- executed
- cancelled

A validly signed "approve" message arriving after the transaction is already `cancelled` must be rejected per the state machine. Likewise, an "execute" message must not be accepted before state permits it.

### State Checks Prior to Side Effects

Before executing:
- Confirm transaction ID exists and belongs to the right principal.
- Confirm current state permits the action.
- Check version or expected state.
- Record proof consumption.
- Execute state transition and side effects within a transaction or controlled recovery workflow.

If two concurrent requests attempt to transition state simultaneously, locking or compare-and-set is needed so only one succeeds.

## 18. When to Reject vs. When to Return Stored Outcomes

Upon receiving a previously used proof, two distinct cases exist:

- **Disallowed replay:** the same proof is re-sent to re-execute a sensitive operation. Reject and log the event.
- **Legitimate retry of the same transaction:** the client re-sends after failing to receive a response. The system may return the stored result without repeating side effects.

Avoid disclosing excessive details to unauthorized callers. Returning stored results also requires re-verifying identity and permission to view the outcome per current policy.

A policy might specify:
- Same idempotency key, same payload digest, same principal, and committed transaction: return stored result.
- Same key with different payload: reject with conflict.
- Nonce consumed without a valid transaction record: reject and investigate.
- Transaction still processing: return pending status or retry guidance.
- Transaction cancelled or expired: reject.
- Principal or credential disabled: reject even if an old transaction record exists, unless a separate read workflow is permitted.

## 19. Protecting Anti-Replay Data and Logs

Replay caches and transaction registries may hold identifiers, timestamps, states, and message digests. Protect them as security data.

Principles:
- Never store private keys or authentication secrets in replay caches.
- Restrict read/write permissions on nonces and transaction records.
- Use unique constraints or atomic operations.
- Protect against unauthorized modification, deletion, or rollback.
- Log replayed proofs and transaction conflicts.
- Avoid logging full sensitive payloads if digests or reference IDs suffice.
- Maintain retention periods and data cleanup procedures.
- Preserve investigative capability for critical events.

Useful log fields can include:
- Principal ID and credential/key reference.
- Transaction ID or event ID.
- Challenge ID or nonce reference (without logging other secrets).
- Audience and action.
- Receipt timestamp and freshness check result.
- Nonce consumption outcome.
- Idempotency lookup outcome.
- Policy version and final decision.
- Processing node or service.

Never log details usable to forge proofs. Even if nonces are non-secret post-consumption, consider whether logs expose transaction structure or state.

## 20. Anti-Replay Testing Matrix

Testing must cover replay on the same connection, over new connections, across different nodes, through proxies, and during retries.

| Scenario | Setup | Expected Outcome |
|---|---|---|
| Fresh challenge, valid proof | Unused nonce, matching transaction context | Accept once |
| Re-submit same proof | Consumed nonce | Reject replay or return idempotent result per policy without repeating side effects |
| Expired proof | `expires_at` or challenge expiry elapsed | Reject |
| Stale timestamp | Outside freshness window | Reject |
| Implausible future timestamp | Clock or payload invalid | Reject |
| Predictable or colliding nonce | Nonce not unique | Design must catch; never issue weak challenges |
| Altered transaction ID | Proof signed for transaction A, request targets B | Reject due to transaction binding mismatch |
| Altered recipient or amount | Business field differs from signed payload | Reject |
| Altered audience | Proof meant for service A sent to service B | Reject |
| Altered action | `approve` proof used for `execute` | Reject |
| Altered principal | Proof of subject A sent in context of B | Reject |
| Wrong credential or issuer | Signature may verify, yet credential untrusted | Reject |
| Two concurrent requests | Same nonce hits two nodes | Only one consumption succeeds |
| Desynchronized nodes | Replay sent to another node | System must not accept a second time |
| Retry after timeout | Transaction committed while client missed response | Return stored outcome per idempotency without re-executing |
| Same idempotency key, different payload | Client alters payload on retry | Reject conflict |
| Queue redelivery | Message redelivered | Consumer does not repeat side effects |
| Webhook re-sent | Event ID already processed | Do not re-execute operation |
| Gateway retry | Same request forwarded multiple times | Backend enforces transaction/idempotency guard |
| TLS 1.3 early data | Request replayable under resumption conditions | Accept only replay-tolerant actions or reject early data |
| Clock skew | Client clock skewed within limit | Handled per defined window |
| Clock skew exceeds limit | Timestamp too far off | Reject |
| Nonce store unavailable | Cannot verify prior usage | Fail-safe per risk; never default to accept |
| Cancelled transaction | Old proof still carries valid signature | Reject per state machine |

### Concurrency Testing

Generate multiple concurrent requests carrying the same proof and same transaction ID. Results must prove only a single request can trigger side effects. If requests arrive across multiple regions or nodes, uniqueness must still hold across the entire transaction scope.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming TLS automatically stops all application replay | Old requests over new connections can still execute | Design application-layer freshness and transaction state |
| Verifying only signatures | Old signatures remain valid when re-sent | Sign challenge, nonce, timestamp, and transaction context |
| Relying on timestamps alone | Replay remains possible within the valid window | Combine with single-use nonces or transaction uniqueness |
| Using nonces without storing state | Same nonce can be accepted repeatedly | Consume atomically and retain long enough |
| Consuming nonces after side effects | Two concurrent requests can both execute | Consume or lock state before side effects under consistent transactions |
| Omitting audience binding | Proofs can be used at another service | Sign audience and protocol context |
| Omitting transaction binding | Proof for transaction A applies to B | Sign transaction ID and content digest |
| Not canonicalizing signed data | Signer and executor interpret differently | Specify canonicalization and schemas |
| Node-local nonce caches | Replays succeed on other nodes | Use shared state or consistent partitioning |
| Confusing anti-replay with idempotency | Legitimate retries mishandled or side effects duplicated | Design both mechanisms with distinct goals |
| Allowing early data for sensitive operations | Requests replayable under 0-RTT model | Disable early data for non-replay-safe actions |
| Enforcing anti-replay only at gateway | Backends or queues receive duplicates via other paths | Check at the point executing side effects |
| Purging nonces too early | Stale proofs accepted again | Retain across the full freshness window |
| Ignoring state machines | Stale messages transition transactions improperly | Check state and version before commit |

## 22. Design and Operations Checklist

Before accepting messages that may be re-sent outside TLS, confirm:

1. TLS boundaries and points where messages may be stored, forwarded, or retried are identified.
2. TLS record protection is distinguished from application-layer anti-replay.
3. Certificates and signatures are verified for proper trust, purpose, and identity.
4. Proofs bind to the appropriate principal or credential.
5. Challenges/nonces have clear entropy, lifetime, and usage scope.
6. Nonces are consumed once via atomic operations.
7. Timestamps have freshness windows and clock skew bounds.
8. Signatures cover required audience, action, resource, and transaction context.
9. Payloads enforce unified schemas and canonicalization.
10. Transaction IDs and business state are checked prior to side effects.
11. Anti-replay is enforced where side effects occur.
12. Idempotency keys are managed separately to handle retries safely.
13. Multiple nodes share anti-replay state with appropriate consistency.
14. Fail-safe behavior exists when nonce stores or policy stores are unavailable.
15. TLS 1.3 early data is disallowed for non-replay-safe operations.
16. Gateways, proxies, queues, and webhooks preserve transaction identity across hops.
17. Logs distinguish proof replay, legitimate retries, transaction conflicts, and freshness errors.
18. Concurrency, multi-node, multi-region, and clock-skew tests are in place.
19. Retention windows for nonces, event IDs, and transaction records are properly configured.
20. Investigation procedures exist when duplicate proofs or transactions are detected.

## Conclusion

TLS protects the transport channel and per-session record state, yet does not automatically prevent a valid application message from being re-sent across new connections, proxies, queues, or retry workflows. Digital signatures and certificates prove origin or key possession; they do not inherently prove a message is fresh or a transaction has not already executed.

An effective anti-replay design combines single-use challenges/nonces, timestamps and freshness, audience and transaction-context binding, transaction state checks, and atomic nonce consumption. Idempotency handles legitimate retries without duplicating side effects, while anti-replay prevents stale evidence from being accepted as a new request. When controls are enforced consistently across gateways, backends, and side-effect persistence layers, systems can protect transactions even after messages leave their original TLS session.
