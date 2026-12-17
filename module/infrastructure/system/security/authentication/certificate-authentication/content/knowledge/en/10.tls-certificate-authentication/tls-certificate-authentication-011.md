# TLS 0-RTT Data and Application-Layer Anti-Replay Responsibility

TLS 1.3 supports **early data**, commonly called **0-RTT (zero round-trip time)**, allowing a client to send a portion of application data immediately inside the opening message of a connection resumed via a PSK (pre-shared key) from a previous session. This approach can reduce latency for the first request. However, 0-RTT data has an important characteristic: **it can be replayed**. A message that is encrypted and integrity-authenticated can still be resent multiple times, and the server may process it as multiple separate requests without appropriate measures.

Therefore, enabling 0-RTT is a decision about application semantics, not merely a TLS acceleration toggle. The TLS layer can apply anti-replay mechanisms, yet it cannot guarantee every distributed deployment eliminates all replay cases. The application must determine which operations are safe when repeated, which require unique request identifiers, and how to prevent an already-processed request from creating a second side effect.

This content falls within certificate authentication and general TLS security, independent of programming languages and deployment platforms.

## 1. What Is 0-RTT and When Is Data Sent?

In a brand-new TLS 1.3 connection, both sides perform a handshake to agree on keys and authenticate per configuration. With a resumed connection (resumption), the client can use a PSK established from a prior session, typically represented via a session ticket. If the server permits early data, the client can send application data encrypted with early-data keys right inside ClientHello, before the new handshake completes.

This differs from standard application data sent after the handshake completes:

- **1-RTT data:** sent after the parties finish the handshake and establish application keys for the current connection.
- **0-RTT data:** sent early during session resumption, based on a PSK from a previous session; the server may accept or reject this data portion.

0-RTT saves waiting one round-trip exchange before sending the first request. In return, early data does not have all the same security properties as 1-RTT data. In particular, 0-RTT data lacks forward secrecy like post-handshake application data in TLS 1.3 and carries replay risk.

```text
Client                                      Server
  |                                            |
  |--- ClientHello + PSK + early data ------->|
  |                                            | check PSK and 0-RTT policy
  |                                            | decide accept / reject
  |<-------------- ServerHello ---------------|
  |<--------- remainder of handshake ---------|
  |                                            |
  |<========== 1-RTT application data ========>|
```

The diagram illustrates only the high-level flow. Whether the server accepts early data depends on configuration, tickets, anti-replay policy, and application capability. The client must also handle cases where early data is rejected and resend the request after the handshake completes.

## 2. Why Can 0-RTT Data Be Replayed?

Encryption protects content from unauthorized reading; integrity authentication detects altered data. Yet these two properties do not by themselves prove a message was sent only once.

An attacker capable of observing or forwarding traffic can record a ClientHello message containing early data and then resend that message. If the server or another node accepts the same data again, the application operation may be executed repeatedly. The attacker does not necessarily have to decrypt or modify content to create this situation.

For example, a client sends a transaction creation request in early data. If the server processes the first request yet the message is replayed to the same server or another server, the system may create two transactions if there is no duplicate-request detection mechanism. As a result, a cryptographically valid request can cause business side effects multiple times.

Replay can occur at multiple scopes:

- **Same server:** the same early data is received again by the server within the window the ticket remains accepted.
- **Multiple servers in a cluster:** two different nodes receive the same request without sharing anti-replay state.
- **Multiple regions or data centers:** local anti-replay state fails to detect a copy sent to another region.
- **Client resending after error:** the client does not know whether the server already processed the early data, and resends the operation after the handshake completes.

TLS-layer replay must be distinguished from a client actively retrying due to a timeout. Both can cause the application to receive the same operation multiple times. Therefore, business correctness must be protected even when TLS has anti-replay mechanisms.

## 3. Limitations of TLS-Layer Anti-Replay

TLS 1.3 defines mechanisms and recommendations for servers to reduce the risk of accepting replayed early data. For example, a server can track ticket usage or ClientHello data, maintain anti-replay state within a time window, or reject early data when safety cannot be evaluated.

However, these mechanisms have deployment limitations:

- **State resides only on one node:** if server A recorded the ticket yet server B does not know it, a duplicate may be accepted at B.
- **State is not updated atomically:** two identical requests arriving concurrently at two nodes can both pass checks before one records the ticket as used.
- **Anti-replay memory expires too soon:** a copy arriving after the entry is evicted can be treated as fresh.
- **Tickets may be accepted across multiple regions:** if regions do not share state or lack ticket partitioning rules, the same early data may be accepted multiple times.
- **Availability of the state store:** if the system cannot reach the anti-replay store, continuing to accept 0-RTT can defeat expected guarantees.

Short ticket lifetimes shrink the usage window but do not automatically turn a ticket into single-use. Encrypting a ticket with a server secret key also does not by itself prevent replay; a valid ticket can still be re-sent until it expires or is rejected by policy.

Consequently, servers must choose a policy suited to the actual architecture. If consistent anti-replay state cannot be maintained across every node capable of receiving the same ticket, the safe choice is to reject early data within any unassured scope and continue the connection with 1-RTT data.

## 4. Application-Layer Responsibility

The application knows whether a request creates side effects, which data must be unique, and which business invariants must hold. TLS does not understand meanings such as "charge payment," "create order," "delete account," or "change permissions." Thus, the application must classify operations and decide whether processing in early data is permitted.

A useful classification:

| Operation category | Examples | Handling with 0-RTT |
| --- | --- | --- |
| Read with no business side effects | Reading public info, fetching non-sensitive configuration | May be suitable if genuinely free of side effects and does not leak unauthorized data |
| Read with side effects or fresh-state dependency | Queries consuming quota, marking as read, fetching one-time codes | Requires careful evaluation; generally should not be treated as pure reads |
| Safe repeatable writes | Setting a value via deterministic assignment, with version control | Allowed only if idempotency is guaranteed at the business layer |
| Non-idempotent writes | Creating orders, deducting funds, transfers, adding points, sending notifications | Do not process in early data without strong business deduplication |
| Sensitive or irreversible operations | Changing passwords, altering admin privileges, deleting data, issuing or revoking credentials | Require 1-RTT data and additional checks per policy |

One should not rely solely on the HTTP method name to conclude a request is safe. Under HTTP semantics, `GET` and `HEAD` are designed as safe methods, yet an application can be misimplemented to cause side effects when handling them. Conversely, a `POST` request can be designed idempotently if the application enforces deduplication properly. Actual behavior and business contracts must be evaluated.

## 5. Idempotency: The Same Request Does Not Create Repeated Effects

An idempotent operation is one where repeating it with the same input and same context does not change the final outcome multiple times compared to executing it once. This is a crucial property when clients retry or data can be replayed.

Examples:

- Setting a resource's status to `disabled` can be idempotent if every call sets the same status and does not trigger repeated side effects.
- Creating a new transaction is typically not idempotent because each call may create a separate transaction.
- Adding 100 points to an account is not idempotent because calling twice adds 200 points.
- Overwriting a record with the same version can be state-idempotent, yet emitted notifications, events, or background jobs must be deduplicated separately.

Idempotency must be defined at the business level. An API might return the same data yet still send two emails, spawn two background tasks, or record two payment events. In that case, looking only at response status is insufficient to conclude the operation is replay-safe.

## 6. Idempotency Keys and Handling Duplicate Requests

For side-effecting operations, the application can require the client to send an **idempotency key** or unique request ID. The server uses this key to recognize repeated submissions of the same operation. The mechanism must be designed so checking and recording the key occur atomically, even when multiple servers process concurrently.

A high-level workflow:

1. The client generates a request key with suitable randomness and uniqueness, then sends it with the operation payload.
2. The server authenticates the request and identifies the principal, action, resource, and request key.
3. The server constructs a deduplication key within an appropriate scope, e.g., principal + endpoint/action + idempotency key.
4. Within an atomic transaction, the server checks whether the key has already been processed and records processing status before creating irreversible effects.
5. If the key does not exist yet, the server executes the operation and saves the result.
6. If the same key and same payload are sent again, the server returns the saved result or in-progress status without executing the effect a second time.
7. If the same key is used with a different payload, the server rejects with a conflict.

For example, a payments service receives a transaction creation request with key `request-unique-...`. If the same request arrives at two nodes simultaneously, the data store must ensure only one node can claim processing rights for that key. A "read first, then write later" pattern is insufficient if two nodes can both read that the key does not exist. Unique constraints, transactions, or equivalent coordination mechanisms are required.

An idempotency key is not an authentication secret and does not replace authentication, authorization, or payload validation. The key must be bound to the principal and request payload so another actor cannot reuse someone else's key or change the payload under the same key.

## 7. Nonces, Timestamps, and Anti-Replay Windows

Some application protocols use nonces (one-time values) or timestamps to check request freshness.

- **Nonce:** the server or issuer generates an unpredictable, unique value; upon receiving a request, the server checks that the nonce has not been used and then marks it used.
- **Timestamp:** the request carries a creation time; the server accepts only within a bounded time window.
- **Nonce combined with timestamp:** bounds time and detects reuse of a value within that window.

A timestamp alone does not guarantee anti-replay. A request with a fresh timestamp can still be sent multiple times within the acceptance window. A nonce is effective only if used state is stored and checked atomically across the entire scope of servers capable of receiving requests.

With early data, the client sends the request before receiving a fresh response from the server in the current connection. Thus, it cannot be assumed the client can always obtain a fresh challenge immediately prior to a 0-RTT request. If nonces are used, there must be a pre-issuance process binding nonces to the right principal and operation, along with a sufficiently consistent anti-replay store. For sensitive operations, requiring a fresh challenge post-handshake and sending data over 1-RTT is generally easier to control.

## 8. Tying 0-RTT to Certificate Authentication and Session Identity

In TLS with certificate authentication, certificates are used to verify peer identity during a configured handshake. However, a connection resumed via PSK may not re-exchange the full certificate as in a full handshake. Therefore, the server often needs to associate the session ticket or session state with the previously authenticated identity.

When permitting early data, evaluate:

- After which authentication session was the ticket issued and which principal was bound to that session?
- Are the principal's identity and permissions still valid, or was the user/device locked, revoked, or given changed roles?
- Does the ticket have an appropriate lifetime and can it be invalidated during an incident?
- Do servers in the cluster agree on which principal the ticket belongs to and which policy applies?
- Does policy require re-verifying the certificate or revocation status before sensitive operations?

A valid PSK should not be treated as proof that all old permissions remain valid. The identity authenticated in the prior session may have changed; access permissions must be evaluated against current policy. For sensitive operations, fresh authentication or 1-RTT data with updated permission checks may be required.

## 9. When Should Early Data Be Rejected?

The server can reject early data and continue the handshake so the client resends data after the connection completes. This is usually the right choice if:

- The application cannot prove the operation is safe when replayed.
- The server lacks a reliable anti-replay state store or that store is temporarily unavailable.
- The ticket or authentication context no longer meets policy.
- The request modifies state, creates transactions, or performs irreversible actions.
- The operation requires a fresh challenge, fresh state, or freshly verified permissions.
- The system is undergoing incident response or security policy changes.

For HTTP, the `425 Too Early` response is defined for the server to signal that the request might be replayed and should not be processed in early data yet. The client may retry the request after the handshake completes, per protocol behavior. The application still needs idempotency because retries can occur after timeouts or when a prior processing response was lost.

## 10. Distributed Deployment Design

A multi-node system must ensure anti-replay decisions are not merely correct on a single machine. Common options include:

### Shared Anti-Replay Store

Nodes check and record tickets or request IDs in a shared state store. The "unused" check and "mark used" write must be atomic. Store latency, availability, network partitions, and consistency guarantees must be evaluated.

### Partitioning Tickets by Cluster or Region

Tickets are scoped to a specific cluster or processing region to prevent the same ticket from being accepted independently in multiple places. This requires consistent routing and a plan for when that region becomes unavailable. Failover to another region must not inadvertently reopen the replay window.

### Conditional Early Data Acceptance

Only specific endpoints or operations are permitted to process early data. All other requests have early data rejected and wait for 1-RTT. This narrows risk scope and makes policy easier to test.

### Rejecting Early Data When State Is Uncertain

If the anti-replay store, ticket verification service, or principal mapping system is unavailable, the server should reject 0-RTT per policy. Anti-replay checks must not be silently skipped just to keep latency low.

## 11. Example: Order Creation Request

Suppose an online store receives an order creation request. The client sends the request in early data to reduce response time. If the server processes the order creation immediately upon receipt, a replayed copy could create a second order.

A safer design may include:

1. The order creation endpoint does not process in 0-RTT unless sufficiently strong idempotency mechanisms exist.
2. The client generates a unique idempotency key for the order creation intent and sends the key with the order data.
3. The server binds the key to the authenticated principal and a hash of the order payload.
4. The server uses an atomic transaction or unique constraint so only one request can create the order.
5. Resubmissions with the same key and same payload receive the saved result.
6. Same key with a different payload is rejected.
7. The deduplication record is retained at least for the duration a request can be replayed or retried, plus a buffer per policy.

If the system cannot maintain durable deduplication records across regions, the endpoint should reject early data and process after the handshake completes. Transaction correctness should never be traded off merely to save one network round trip.

## 12. Common Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Assuming encrypted data cannot be replayed | Cryptographically valid requests can be resent and processed multiple times | Apply TLS anti-replay and application idempotency |
| Allowing every endpoint to accept 0-RTT | Write or sensitive operations may be repeated | Classify endpoints and reject early data for unsafe operations |
| Relying solely on timestamps | Same request can be replayed within the time window | Use stateful nonces or idempotency keys; check atomically |
| Local-only anti-replay store | Duplicate sent to another node may be accepted | Share state, partition tickets cleanly, or disable 0-RTT where unassured |
| Checking then writing ID in two separate operations | Two concurrent requests both pass check | Use transactions, unique constraints, or atomic operations |
| Evicting idempotency records too early | Late retries or replays can trigger effects again | Set retention based on real replay and retry windows |
| Treating PSK tickets as permanent identity and permissions | Old sessions may keep using revoked permissions | Bind tickets to principal, lifetime, and invalidation policy; evaluate current permissions |
| Failing to handle rejected early data | Client may lose requests or retry improperly | Define post-handshake retry behavior clearly and test duplicates |
| Retrying or rolling back without a stable request ID | One operation may execute multiple times | Maintain the same idempotency key for the same business intent |

## 13. Recommended Test Cases

| Case | Outcome to confirm |
| --- | --- |
| Early data contains only genuinely safe read operations | Processed per 0-RTT policy and access permissions |
| Same ClientHello/early data resent to same node | Duplicate is detected or causes no repeated business effects |
| Same early data sent to two different nodes | Shared anti-replay state or partitioning policy prevents double acceptance |
| Two duplicates arrive concurrently | Only one request claims the right to execute the effect |
| Anti-replay store unavailable | Early data rejected per policy; checks not skipped |
| Expired or out-of-scope ticket | Early data not accepted based on that ticket |
| Client retries after early data rejected | Request processed post-handshake without duplicate effect |
| Server processed but response lost, client retries | Idempotency key returns old result or in-progress status, does not run twice |
| Same idempotency key with different payload | Rejected as conflict |
| Principal locked or permissions revoked after ticket issued | Current policy blocks disallowed operations |
| Ticket used in another region | Check ticket scope and cross-region anti-replay |
| Payment or data deletion sent in 0-RTT | Early data rejected or protected by verified business deduplication |

Tests need to run both sequential and concurrent scenarios, on single nodes and multiple nodes. Do not check response codes alone; confirm final business state, number of transactions created, side-effect count, and idempotency records.

## 14. Operational Monitoring

To detect misconfigurations and anomalous behavior, monitor:

- Count of early data accepted and rejected by endpoint or service group.
- Count of detected tickets or ClientHellos showing replay signs.
- Rate of duplicate requests blocked by idempotency keys.
- Count of anti-replay store unavailability or slow updates.
- 0-RTT requests rejected due to requiring 1-RTT or fresh authentication.
- Count of duplicate business operations detected post-processing.
- Ticket age, regional scope, and deduplication record retention time.

Logs must assist investigation yet should not record PSKs, secret keys, raw tickets, or sensitive authentication data. Obfuscated event IDs, endpoints, accept/reject decisions, and policy reasons may be logged.

## 15. Checklist Before Enabling 0-RTT

- [ ] Identified which endpoints and operations are permitted to process early data.
- [ ] Excluded or rejected early data for non-idempotent and sensitive operations without adequate business protection.
- [ ] Evaluated anti-replay mechanisms across all servers and regions capable of receiving the same ticket.
- [ ] Ticket state or request IDs are checked and recorded atomically.
- [ ] Defined behavior when the anti-replay store is unavailable.
- [ ] Tickets are bounded by time, scope, and session identity per policy.
- [ ] Application has idempotency keys or equivalent mechanisms for operations requiring deduplication.
- [ ] Idempotency records are retained long enough and bound to principal and request payload.
- [ ] Tested same-node, cross-node, cross-region replay, and concurrent requests.
- [ ] Tested client retries when early data is rejected or responses are lost.
- [ ] Evaluated how tickets remain tied to certificate identity and current permissions.
- [ ] Have monitoring, alerting, and a fast way to disable 0-RTT if risks are detected.

## Takeaways

- TLS 1.3 0-RTT sends early data before the handshake completes to reduce latency, yet this data can be replayed.
- Encryption and integrity authentication do not by themselves prevent a valid message from being resent.
- TLS anti-replay must be deployed consistently across all nodes; a time-limited ticket does not mean a single-use ticket.
- The application must classify operations, allowing early data only when semantics and deduplication mechanisms meet requirements.
- Idempotency keys, nonces, and atomic state storage help prevent repeated business effects; timestamps alone are insufficient.
- PSK resumption must be tied to current identity and permissions; an old authenticated session does not grant permanent access.
- When anti-replay cannot be guaranteed or operations are too sensitive, rejecting early data and processing post-handshake is the right choice.
