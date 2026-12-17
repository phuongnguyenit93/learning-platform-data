# Preserving the Boundary Between Transport Acknowledgements and Business Acknowledgements

In the `NETWORK_PROTOCOL_TCP_UDP` module, we distinguish TCP's connection-oriented byte stream from UDP's independent datagrams, along with their trade-offs in ordering, reliability, and latency. When designing a network service, one boundary is critical: a **transport acknowledgement** indicates that data was accepted by the transport layer or operating system under a specific protocol contract; a **business acknowledgement** indicates that the application received, validated, or completed an action under the system's contract.

A TCP ACK does not mean the server finished processing a request. A successful UDP `sendto()` does not prove the datagram reached the receiving machine. Even when a server returns HTTP 200 or sends an application-layer ACK, the client still needs to know what that ACK confirms: bytes received, message received, request accepted, or result durably committed. Conflating these levels makes systems report success prematurely, lose data on failures, or execute operations multiple times during client retries.

## 1. Two Types of Acknowledgements Answer Two Different Questions

Transport acknowledgements and business acknowledgements operate at different layers:

| Acknowledgement type | Question answered | Examples |
|---|---|---|
| Transport acknowledgement | Did the remote transport layer receive the bytes or packets under protocol mechanics? | TCP ACK confirms bytes up to a sequence number; QUIC ACK confirms a packet number was received by the QUIC peer. |
| API/socket acknowledgement | Did the local OS accept the data for sending, or did the application read data from the socket? | `send()`/`sendall()` returns; `recv()` returns bytes to the process. |
| Message receipt acknowledgement | Did the target application receive and identify a complete message? | Application sends `ACK message_id=... received`. |
| Acceptance acknowledgement | Did the application perform initial validation and accept responsibility to process the request? | Response `ACCEPTED` or HTTP `202 Accepted`. |
| Business completion acknowledgement | Did the action finish under business rules? | Order created, transaction committed, or job finished. |
| Durability acknowledgement | Was the outcome persisted to durable storage per system guarantees? | Database transaction committed or message written to a durable queue. |

A single response can confirm multiple levels at once, but the contract must state so explicitly. For instance, an `ACCEPTED` response may only mean the server enqueued the job; it does not mean the job completed.

## 2. TCP ACK Confirms Bytes, Not Business Logic

TCP provides a reliable, ordered byte stream. Every byte in the stream has a sequence number. An ACK typically carries an acknowledgment number indicating the next byte expected by the receiver, thereby confirming a contiguous range of bytes received at the TCP layer.

Example:

```text
Client                                      Server
  |                                            |
  |--- TCP segment: Seq=1001, Len=100 -------->|
  |<-- ACK=1101 -------------------------------|
  |                                            |
  |--- application request bytes ------------>|
  |                                            |
  |        server application processes        |
  |        validate / database / commit         |
  |                                            |
  |<-- application response ------------------|
```

ACK `1101` means the receiving TCP stack received bytes through `1100` in the stream. It does not indicate whether:

- The server process called `recv()` and read those bytes.
- The server assembled a complete application message.
- The parser accepted the format and data.
- Permissions and business rules were checked.
- The database committed or a message was durably persisted.
- The action produced the outcome the user expected.

The TCP stack can ACK data before the application reads it. Bytes sit in the kernel receive buffer; the server process may be busy, hung, or not yet scheduled. Therefore, never use packet ACKs to mark business state as "processed."

### `send()` and `sendall()` Are Also Not Server ACKs

In socket APIs, `send()` generally reports how many bytes were accepted into the local socket's send path. `sendall()` attempts to send the entire buffer or raises an error. Neither waits for server business confirmation. A successful `sendall()` return does not prove the server received, read, processed, or committed the request.

Similarly, `recv()` returning bytes to a client process only proves the client read data from the socket. The meaning of the response remains defined by the application protocol.

## 3. UDP Has No Built-In Transport ACK

UDP sends independent datagrams. When `sendto()` returns success, it generally only means the local OS accepted the datagram for transmission. UDP has no built-in handshake, sequence numbers, ACKs, retransmissions, or delivery guarantees like TCP.

If the application needs to know a datagram arrived, it must define an application-layer reply. For example:

```text
Client                                      Server
  |                                            |
  |--- DATA id=7, payload=... ---------------->|
  |                                            |
  |<-- ACK id=7, status=RECEIVED --------------|
  |                                            |
```

However, a UDP ACK is itself a datagram and can be lost. The client may time out and resend DATA; the server may receive the same message multiple times. Thus, application-layer ACKs must pair with stable message IDs, deduplication, and retry rules.

A UDP ACK only means what the application contract defines. `ACK status=RECEIVED` differs from `ACK status=COMMITTED`. If the server buffers the datagram in volatile memory and replies `COMMITTED`, then loses power before persisting, the reply overclaimed reality.

## 4. Clearly Define the State Confirmed by Each ACK

An application protocol should use explicit statuses rather than a generic ACK. For example, for an asynchronous operation:

| Status | Suggested meaning | What the client may infer |
|---|---|---|
| `RECEIVED` | Message was received by the application and parsed enough to identify. | Server knows the message reached the application layer; not necessarily accepted. |
| `REJECTED` | Message rejected due to format, auth, or business rules. | Do not retry as-is unless the error is transient. |
| `ACCEPTED` | Request passed initial checks and entered the processing pipeline. | Work will be processed per published policy; not yet finished. |
| `PROCESSING` | Task is currently executing. | Client may poll status later; do not submit a new duplicate task. |
| `COMMITTED` | Business change committed per system storage contract. | Result has reached the promised commit point. |
| `COMPLETED` | All work finished per contract, possibly including follow-up steps. | Client can present the final result. |
| `FAILED` | Task terminated in failure. | Client must read the error code and decide whether retry is valid. |

Not every system needs every state. Choose the minimal set that communicates precisely. If the server returns `ACCEPTED`, provide a request ID or operation ID so the client can query the outcome later.

### Bind ACKs to a Message ID or Operation ID

Do not correlate ACKs solely by source IP/port or arrival time. TCP can carry multiple messages on one connection; UDP can carry datagrams from many peers and arrive out of order.

An application envelope might look like:

```json
{
  "message_id": "01J9M8K4V2A7",
  "operation_id": "order-4821",
  "type": "CREATE_ORDER",
  "payload": {
    "item": "book",
    "quantity": 2
  }
}
```

Corresponding response:

```json
{
  "message_id": "01J9M8K4V2A7",
  "operation_id": "order-4821",
  "status": "COMMITTED",
  "result": {
    "order_id": "order-4821"
  }
}
```

`message_id` identifies a logical transmission attempt and detects duplicates. `operation_id` identifies the business action. When retrying the same action, the client must keep IDs stable; generating a fresh ID on each retry prevents the server from recognizing it as the same operation.

## 5. ACK Timing Affects Reliability

A key design decision is whether the server sends an ACK before or after completing the step that needs durability guarantees.

### Sending ACK Immediately on Receipt

```text
Receive message
    |
    v
Send ACK RECEIVED
    |
    v
Process business logic
    |
    v
Commit result
```

The benefit is that the client knows early the server received the message and can stop retrying transmission. However, if the server crashes after sending the ACK and before durably storing the message, the message may be lost. This model fits only when the ACK explicitly means "provisionally received" and the system accepts that risk, or when the message is durably stored prior to sending the ACK.

### Sending ACK After Commit

```text
Receive message
    |
    v
Validate and process
    |
    v
Durably commit result
    |
    v
Send ACK COMMITTED
```

The client receives completion confirmation only after the commit point. If the server commits successfully while the response is lost in transit, the client does not know the outcome and may retry. Consequently, the server still needs idempotency or deduplication so retries do not apply side effects a second time.

### Sending ACK After Writing to a Durable Queue

A background-processing system can persist a message to a durable queue and return `ACCEPTED`:

```text
Client sends request
       |
       v
API validates request
       |
       v
Write message to durable queue
       |
       v
Return ACCEPTED + operation_id
       |
       v
Worker picks up and processes message
       |
       v
Commit business result
       |
       v
Status COMPLETED / FAILED
```

The critical condition is that the queue must truly be durable as promised. Writing only to RAM before returning `ACCEPTED` risks losing jobs on server restart. Clients also need an API or event channel to query the final status.

## 6. Classic Failure Case: Server Commits, ACK Is Lost

Suppose a client requests creation of order `order-4821`. The server processes and commits the order, but the response is lost before reaching the client:

```text
Client                                      Server
  |                                            |
  |--- CREATE order-4821 --------------------->|
  |                                            | validate
  |                                            | commit order
  |<-- COMMITTED (response lost) --X           |
  |                                            |
  | timeout                                    |
  |--- retry CREATE order-4821 --------------->|
  |                                            |
```

From a timeout alone, the client cannot tell apart two cases:

1. The server never received or never committed the request.
2. The server committed, but the response was lost.

This is an ambiguous outcome. If the client sends a fresh order-creation request and the server lacks duplicate protection, two orders may be created.

The fix is resending the same `operation_id`/idempotency key. The server looks up the recorded outcome; if already committed, it returns the saved result instead of executing again.

## 7. Idempotency and Deduplication

An operation is **idempotent** if executing it multiple times with the same logical input yields an outcome equivalent to executing it once. For example, setting a device state to `OFF` can be idempotent; "subtract 100 from balance" is generally not idempotent if repeated.

### Idempotency Key

The client generates a unique key for a logical operation and reuses that key across all retries:

```http
POST /orders
Idempotency-Key: order-request-4821
Content-Type: application/json

{"item":"book","quantity":2}
```

The server stores the key along with processing status and result. When receiving the same key again:

- If still processing, return an in-progress status or a retryable response per contract.
- If already completed, return the stored result.
- If the key is reused with a different payload, reject to prevent misuse.
- If the key has not been seen, insert a record and process the operation inside an appropriate transaction.

Example logic:

```text
handle(request):
    key = request.idempotency_key

    begin transaction
      existing = lookup key

      if existing is COMPLETED:
          return existing.result

      if existing is PROCESSING:
          return PROCESSING(existing.operation_id)

      insert key, payload_hash, PROCESSING
      apply business change
      save result and mark COMPLETED
    commit transaction

    return saved result
```

This is pseudocode. In real implementations, checking the key, recording state, and applying changes must be protected by a transaction, unique constraint, or equivalent synchronization so two concurrent requests cannot both execute the operation. Store a payload hash to catch same-key/different-payload conflicts.

### Deduplication Window

A server cannot retain every message ID forever in an unbounded system. Define deduplication retention based on maximum retry window, business deadlines, and audit requirements. If records expire too early, a late retry may be treated as a new operation.

For long-lived or high-value commands, idempotency records may need to be retained for the business lifecycle rather than just a few minutes. Record eviction must follow a defined policy and be tested against late retries.

## 8. Delivery Semantics: At-Most-Once, At-Least-Once, and Effectively-Once

Systems usually describe message delivery with one of these semantics:

| Semantics | Characteristics | Trade-off |
|---|---|---|
| At-most-once | Never processes duplicates; messages may be lost if not retried. | Avoids duplicates, but cannot guarantee every request is processed. |
| At-least-once | Retries until confirmed or policy expires; messages may arrive multiple times. | Increases completion likelihood, but requires idempotency/deduplication. |
| Effectively-once | Transport may deliver or execute repeatedly, while business effects are controlled to occur once via keys/idempotency and transactions. | Requires careful state storage, transactions, and crash handling. |

Absolute "exactly once" over a distributed network is hard to assert without defining boundaries and failure assumptions. Clients can lose responses after server commits; servers can crash mid-step; queues can redeliver. Many systems achieve effectively-once behavior by allowing repeated delivery while making operations idempotent and recording outcomes atomically.

## 9. TCP Framing and Application ACKs

TCP provides a byte stream, so applications need framing to delineate complete messages. You can use delimiters or length prefixes. Only once the parser has assembled a full message can the server send an application ACK for that message ID.

Example length-prefixed frame:

```text
+----------------+------------------------------+
| Length (4 byte)| Message payload              |
+----------------+------------------------------+
```

A single TCP connection can carry many consecutive messages. TCP ACKs are not tied to an application message ID, so they cannot tell which message was processed. The application needs responses carrying request IDs or correlation IDs.

Protocol example:

```text
Client -> Server: length=42, request_id=abc123, operation=...
Server -> Client: length=31, request_id=abc123, status=COMMITTED
```

If the connection closes after the server commits but before the response reaches the client, the client can reconnect and resend the same request ID. The server looks up the idempotency record and returns the stored result.

## 10. UDP ACKs, Timeouts, and Retries at the Application Layer

A UDP request/response protocol needs to specify at minimum:

- Message ID or sequence number to match responses to requests.
- Response timeout.
- Maximum retry count and overall deadline.
- Backoff and jitter so clients do not retry in lockstep.
- How the server identifies duplicate messages and resends saved ACKs/results.
- Rules for out-of-order datagrams or late responses.
- Caps on size, rate, and peer state count to avoid unbounded resource consumption.

Example flow:

```text
Client                                      Server
  |                                            |
  |--- REQUEST id=abc ------------------------>|
  |                                            | process and commit
  |<-- ACK id=abc status=COMMITTED -----X      | response lost
  |                                            |
  | timeout                                    |
  |--- REQUEST id=abc (retry) ---------------->|
  |                                            | found id=abc
  |<-- ACK id=abc status=COMMITTED ------------| return stored result
```

The client must reuse `id=abc` on retry. Generating a new ID makes the server treat it as a separate operation and run the business logic again.

### Backoff and Jitter

If no response arrives, the client can retry with exponential backoff, increasing wait times after each attempt and adding bounded random jitter. This prevents thousands of clients from retrying on the exact same cadence after a network glitch.

Do not retry indefinitely. Enforce an overall deadline, maximum attempt count, and error classification. Authentication failures or invalid payloads generally cannot be fixed by retrying; transient failures can be retried per policy. Late ACKs arriving after the deadline also need clear rules: the client may update state if the ID matches, without triggering side effects again.

## 11. HTTP Responses Also Need Clear Semantics

HTTP status codes are application-layer responses, yet each code signals a different outcome level:

| HTTP status | Common meaning | Do not infer |
|---|---|---|
| `200 OK` | Request processed successfully per endpoint semantics. | All external side effects completed unless the API explicitly defines that. |
| `201 Created` | One or more resources were created per endpoint contract. | Asynchronous post-processing tasks are also finished. |
| `202 Accepted` | Request accepted for processing; may still be incomplete. | Work is committed or completed. |
| `204 No Content` | Request succeeded with no response body. | Client knows full result details unless provided elsewhere. |
| `4xx` | Request or client condition issue per specific semantics. | All `4xx` errors are non-retryable; e.g., `429` can be retried after waiting. |
| `5xx` | Server or gateway failed to complete the request as expected. | Server definitely did not execute side effects; failure can happen after commit before response. |

In particular, HTTP 500 does not prove an operation did not happen. The server may have committed data and then failed while building the response or calling a secondary service. For non-idempotent operations, clients must not automatically resend as a brand-new request without an idempotency key or status check.

## 12. Queues, Workers, and Durable Acknowledgements

In asynchronous architectures, APIs often accept requests and enqueue messages for workers to process later. Distinguish broker ACKs from business ACKs:

1. Producer sends message to broker.
2. Broker acknowledges receipt or persistence per durability settings.
3. Worker receives message and executes processing.
4. Worker commits business changes.
5. Worker ACKs message to the broker so it is not redelivered normally.

If the worker ACKs the broker before committing, crashing after the ACK can lose work. If the worker commits first and crashes before ACKing, the broker may redeliver the message and the worker needs idempotency to avoid applying side effects twice.

A common pattern is committing the business result and processing state in a transaction, then ACKing the broker. When business state and message status live in separate stores, use a transactional outbox/inbox or an appropriate coordination pattern; do not assume two independent writes behave atomically.

### Outbox Pattern

When a transaction updates a database and needs to publish a message, the application can write the business change and an outbox record in the same transaction. A separate publisher reads the outbox, sends the message to the broker, and marks it sent. If the publisher crashes after sending but before marking, the message may be published again, so consumers still need deduplication.

The outbox prevents a database commit from happening without the message ever being published due to a crash in between. It does not magically create system-wide exactly-once delivery; it establishes a durable foundation for controlled retries and duplicate handling.

## 13. Security and Authenticity of Application ACKs

An application-layer ACK is itself network data. Over an unprotected channel, attackers may forge responses, tamper with statuses, or replay old ACKs in weak designs.

Controls to consider:

- Protect the channel with TLS over TCP, DTLS over UDP, QUIC, or a suitable tunnel.
- Authenticate peers cryptographically; do not rely solely on source IP/port.
- Bind ACKs to explicit message IDs, operation IDs, and scoped statuses.
- Prevent replays via nonces/sequences or session state provided by the security protocol.
- Never treat an ACK from an unauthenticated endpoint as proof of business completion.
- Enforce authorization before executing side effects, even when transport and TLS succeed.

TLS authenticates the channel as configured; it does not replace user authentication or business authorization checks. A valid TLS connection can still carry unauthorized requests.

## 14. Logs, Metrics, and Traces to Prove What Happened

To investigate "client reported timeout while server says succeeded," both sides need shared IDs and correlatable timestamps.

Useful log fields:

- Stable `request_id` or `message_id` across retries.
- `operation_id` representing the business action.
- `connection_id` or peer metadata to correlate with sockets/flows.
- Timestamps for bytes/message receipt, validation, enqueue, processing start, commit, and ACK send.
- Sent ACK status: `RECEIVED`, `ACCEPTED`, `COMMITTED`, `COMPLETED`, or error.
- Retry count, duplicate count, and deduplication outcome.
- Structured error codes; avoid logging secret payloads or tokens.

Metrics to track:

| Metric | Meaning |
|---|---|
| Transport retransmission / packet loss | Transport or network signal; not business re-execution count. |
| Application retry count | Number of times the client resent requests at the application layer. |
| Duplicate message count | Number of previously seen message IDs received. |
| ACK latency | Time from request send to ACK by status stage. |
| Commit latency | Time from application receipt to commit point. |
| Accepted-to-completed latency | Time from job acceptance to completion. |
| Unknown outcome count | Operations where client timed out without knowing whether server committed. |

Do not use TCP ACK counts as a stand-in for application ACK counts. These metrics measure different events and can diverge independently.

## 15. Process for Designing an ACK Contract

When designing an API or message protocol, answer these questions before implementing:

1. **What does the ACK confirm?** Bytes received, message received, job accepted, committed, or completed?
2. **Which IDs bind the ACK?** Is there a retry-stable request/message ID and a business operation ID?
3. **What is the commit point?** RAM write, durable queue, database transaction, or external system?
4. **What if the ACK is lost?** Does the client retry with the same key, poll status, or report an indeterminate outcome?
5. **What if a duplicate message arrives?** Does the server deduplicate and return the stored outcome?
6. **What if two identical IDs arrive concurrently?** Do unique constraints/transactions prevent parallel duplicate execution?
7. **What are the timeout and retry rules?** Are there deadlines, attempt caps, backoff, and jitter?
8. **What if an ACK arrives late?** Can the client reconcile state from a verified outcome without repeating side effects?
9. **Who is permitted to send an ACK?** Is the channel authenticated and protected against tampering/replays?
10. **Is it observable?** Do logs and metrics share IDs across client, server, queue, and worker?

Write these answers into the protocol/API contract so client and server share the same semantics. Avoid saying "success" without specifying at which layer.

## 16. Testing Failure Cases at the ACK Boundary

A reliable test suite actively injects failures at critical points:

| Simulated failure point | What to verify |
|---|---|
| Request lost before reaching server | Client times out/retries; server produces no side effects without receiving the request. |
| TCP segment retransmitted while full bytes arrive | Application processes only one framed message; does not confuse retransmission with a new request. |
| Server receives message and crashes before ACK | Client retries with same ID; server processes or recovers per durability contract. |
| Server commits then crashes before sending ACK | Retry with same idempotency key returns committed result without a second side effect. |
| ACK lost over UDP | Client retries; server identifies duplicate message and resends ACK/result. |
| ACK arrives after client timed out | Client correlates ID and updates state without creating a new operation. |
| Two retries with same ID arrive concurrently | Only one transaction executes the side effect; the other receives matching status/result. |
| Queue redelivers message after worker crash | Consumer deduplicates or executes idempotently. |
| Same idempotency key with different payload | Server rejects conflict instead of returning a wrong cached result. |

Run tests in a test environment with synthetic data, controlled fault injection, and request-ID logging. Do not test only the happy path; failures between commit and ACK are where semantic bugs surface most often.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| TCP ACK means the server processed the request. | TCP ACK confirms bytes at the TCP layer; the application may not have read or processed them yet. |
| `sendall()` succeeding means the peer received the data. | It means the local send API accepted the data; it is not an ACK from the peer. |
| UDP `sendto()` succeeding means the datagram reached the server. | It does not confirm delivery; UDP has no built-in ACK. |
| One generic application ACK covers every situation. | ACKs must distinguish received, accepted, committed, and completed. |
| HTTP 202 means the job is done. | 202 usually signals accepted for processing; it may still be running. |
| HTTP 500 proves the server did not commit. | The server may have committed and then failed while creating or sending the response. |
| Retries only happen in TCP. | Applications, curl, queues, and workers can also retry at the message or business level. |
| Successful retries never create duplicates. | Without idempotency and deduplication, retries can execute side effects twice. |
| A lost ACK means the operation failed. | The outcome may have committed; the client is in an indeterminate state. |
| Exactly-once only requires sending ACK after commit. | ACKs can still be lost after commit; idempotency, deduplication, and transactions are required for safe retries. |
| Queue ACK and business ACK are the same. | The broker can confirm receipt before a worker finishes business processing. |

## 18. Key Takeaways

- TCP ACKs confirm bytes at the transport layer; they do not confirm application processing or business commit.
- `send()`/`sendall()` only reflect local send-path acceptance; UDP `sendto()` likewise does not confirm datagrams reached the destination.
- UDP services needing receipt or completion confirmation must define application ACKs; those ACKs can also be lost.
- Each ACK should have clear semantics such as `RECEIVED`, `ACCEPTED`, `COMMITTED`, or `COMPLETED`.
- Attach stable request/message IDs and operation IDs for response correlation, retries, and deduplication.
- ACKing before durable persistence risks losing work on server crash; ACKing after commit can still be lost on the return path.
- Idempotency keys and transactions prevent retries from repeating side effects; same-key/different-payload mismatches must be rejected.
- At-most-once can lose messages; at-least-once can deliver duplicates; effectively-once requires duplicate handling and controlled commits.
- HTTP 202 generally means accepted, not completed; HTTP 5xx does not prove side effects did not happen.
- Queue ACKs, transport ACKs, and business ACKs are distinct signals.
- Logs, metrics, and traces must share IDs to correlate receipt, processing, commit, and ACK timestamps.
- Test failures around the commit/ACK window to catch ambiguous outcomes and duplicate execution.

Designing the acknowledgement boundary properly lets clients know what actually happened and how to act safely when responses go missing. Use TCP ACKs for byte tracking, application ACKs for message/business state, and idempotency plus deduplication for safe retries. A "received" message should only be treated as "completed" when the system's contract and commit point confirm it.
