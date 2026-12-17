# Connection Loss, Retries, and the Limits of Inferring Peer Processing

In network communication, a program sends a request to another service and waits for a response. If the connection drops or times out, the sender may not receive an answer. However, failing to receive a response does not conclusively tell you the request failed: the peer may never have received the data, may have received it without processing, may have processed it without persisting results, or may have completed everything while the response was lost on the way back.

This is one of the hardest aspects of distributed systems: **losing communication does not mean the operation on the other side did not happen**. If you resend a request with side effects, the system may execute the operation twice. If you do not resend, an operation that never arrived can be lost. To handle this properly, a program must understand the level of confirmation it is receiving, determine whether the operation can be repeated safely, and design mechanisms to detect duplicate requests.

In the **RUNTIME_FUNDAMENTALS** module, this lesson explains program and software runtimes in general, independent of any specific programming language. These principles apply to client-server architectures, internal services, workers, message brokers, devices, and networked communication; exact APIs and protocols may vary.

## 1. Connection Loss Creates Uncertainty

### 1.1. A Request Passes Through Many Steps

A network operation typically traverses multiple layers:

~~~text
Client application
       │ creates request
       ▼
Client runtime / socket buffer
       │ transmits data
       ▼
Network / intermediary
       │ forwards
       ▼
Server transport
       │ delivers data to app
       ▼
Server application
       │ executes business logic
       ▼
Database / external resource
       │
       ▼
Server creates response
       │
       ▼
Response returns to client
~~~

A failure can happen at any step. The client only observes part of the progress, so it cannot always know how far the request got.

### 1.2. Example: Response Lost After Operation Succeeded

Suppose a client sends a request to create a record. The server receives the request, writes the record to the database, and builds a success response. However, the connection breaks before the client receives the response.

~~~text
Client                         Server
  │                              │
  ├──── create record ──────────►│
  │                              ├─ DB write succeeds
  │                              ├─ builds response
  │        X connection drops     │
  │◄──── response never arrives ─X
  │
  └─ client only sees timeout
~~~

The client cannot conclude the record was not created. If it resends the request as a new operation, the server could create a second record.

### 1.3. Possible States When a Client Times Out

After a timeout, at least these possibilities exist:

1. The request never left the client.
2. The request was partially sent and never reached the server.
3. The server received the request but has not started processing.
4. The server is currently processing and has not finished.
5. The server executed side effects but has not sent the response.
6. The server sent the response, yet the response was lost or the client could not read it.
7. The server finished, yet the client timed out before processing the response.

All of these states can lead to the exact same symptom on the client: no response in time.

### 1.4. Unknown Outcome

When the client cannot determine whether the operation was executed, the result should be treated as an **unknown outcome** rather than automatically treating it as failed or succeeded.

This is a critical business state. It indicates that lookup or reconciliation is needed before deciding to resend an operation with side effects.

## 2. What Can and Cannot Be Inferred from a Connection

### 2.1. Send Succeeding on the Client Does Not Prove the Server Received It

A successful send operation may simply mean the runtime or operating system accepted bytes into a local send buffer. Data may still remain untransmitted, be lost when the connection breaks, or never reach the server application.

Therefore, success of a client `send`/`write` call is not a business confirmation from the server.

### 2.2. TCP ACK Confirms at the Transport Layer

With TCP, an ACK confirms that the peer TCP stack received a range of bytes per protocol mechanics. It does not prove:

- The server application read those bytes.
- The request parsed validly.
- Business logic started or finished.
- The database committed.
- External side effects were executed.

TCP provides a reliable byte stream per connection, not the business semantics of requests.

### 2.3. Orderly Connection Close Also Does Not Confirm Business Processing

A connection closed via normal procedure indicates the transport-layer connection state ended according to protocol. It does not by itself indicate that all prior requests were processed and committed in the application sense.

Conversely, an abrupt reset or connection loss also does not prove the server did not execute the operation. The server may have finished before noticing the connection dropped.

### 2.4. Different Levels of Confirmation

| Confirmation Level | What It Can Prove | What It Does Not Automatically Prove |
|---|---|---|
| Client send/write succeeds | Local API accepted data per contract | Server received or processed it |
| TCP ACK | TCP peer received acknowledged bytes | Application read, understood, or committed |
| Server receives request | Request reached a server component | Business logic completed |
| Accepted-style application ACK | Server accepted request per contract | Background work completed |
| Completed-style application ACK | Application claims processing finished | Data is durable if contract does not specify |
| Commit confirmation | System confirms transaction committed per storage contract | External dependent systems also finished |

When designing a protocol, clearly name and define what each ACK confirms.

## 3. Classifying Errors Before Deciding to Retry

### 3.1. Errors Where the Operation Can Be Determined Unsent

Some errors occur before a request is sent to the service, such as invalid input data or inability to establish a connection before sending the request. When you know for sure the operation never arrived, you can fix the error or retry depending on the cause.

However, a connect failure alone is insufficient to conclude a prior operation was not processed. Distinguish the current attempt from previous attempts and in-flight requests.

### 3.2. Transient Errors That May Be Retryable

Examples:

- Connection temporarily fails to establish.
- A service returns an overload status or asks to try again later.
- DNS or an intermediate component hits a transient error.
- Connection resets under unstable network conditions.
- Server temporarily lacks workers or connection slots.

A potentially transient error does not mean the operation is safe to resend. If the request might already have been processed, idempotency or a result lookup mechanism is still required.

### 3.3. Errors That Should Not Be Retried Automatically

Examples:

- Malformed request or validation failure.
- Insufficient permissions.
- Resource does not exist under current business state.
- Version conflict or invariant violation.
- Operation permanently rejected per policy.

Retrying the exact same request will not fix bad input or missing permissions. Some errors might become valid after state changes, which requires a new business decision rather than blind retries.

### 3.4. Errors with Unknown Outcomes

Timeouts, connection resets mid-send/receive, or lost responses usually produce an unknown outcome. Before retrying, ask:

- Could the request have reached the server?
- Could the server have created side effects?
- Is the operation idempotent?
- Is there an idempotency key or status lookup API?
- Could retrying create duplicate side effects?

## 4. What Is a Retry?

### 4.1. Retry Resends an Operation

**Retry** means re-executing an operation after a previous attempt failed or yielded no result within the expected deadline.

~~~text
Send request
    │
    ▼
Result received?
  /       \
Yes        No / transient error
│                 │
▼                 ▼
Done       Evaluate if retry is safe?
                    │
               ┌────┴────┐
               ▼         ▼
             Safe     Unclear / unsafe
               │         │
               ▼         ▼
         Wait backoff  Lookup / reconcile
               │
               ▼
            Resend
~~~

Retry is a policy at the application layer or client library. TCP has its own segment retransmission mechanism, yet TCP retransmission is not the same as an application resending an entire business request.

### 4.2. Retries Do Not Automatically Make Operations Safe

If a request creates an order, transfers money, sends an email, or issues a device control command, resending can duplicate side effects. Retries are only safe when:

- The operation is idempotent.
- The server detects and suppresses duplicate requests.
- The client can look up status before deciding.
- Or the business explicitly accepts multiple executions.

### 4.3. Retry Only on Appropriate Errors

A retry policy must classify errors:

| Error Category | Typically Appropriate Action |
|---|---|
| Validation/permanent client error | Do not retry automatically; fix request |
| Authentication/authorization | Refresh credentials or stop per policy; do not loop blindly |
| Rate limit/overload with guidance | Respect retry-after timing and retry limits |
| Temporary network failure | Can retry if operation is safe or deduplicated |
| Timeout/connection loss after sending | Treat as unknown outcome; query status or retry with same idempotency key |
| Conflict/version mismatch | Read latest state and make a new update decision |
| Server internal error | Retry only when contract defines it as transient and side effects are protected |

An HTTP status code or error code alone is insufficient to determine safety; you must know the endpoint's business semantics.

## 5. At-Most-Once, At-Least-Once, and Exactly-Once

### 5.1. At-Most-Once

**At-most-once** means the system does not re-execute the same logical operation after sending it once, or rejects duplicate deliveries. This avoids duplicate execution, yet can lose work if the request never arrived or was never processed.

For example, a client sends a command once, times out, and does not retry. The command may have executed or may never have reached the server; the client accepts uncertainty to avoid creating duplicate side effects.

### 5.2. At-Least-Once

**At-least-once** means the system continues resending or redelivering until receiving confirmation per policy. This increases the chance work is eventually processed, yet the same message may arrive multiple times.

The receiver needs idempotency or deduplication to handle multiple deliveries while creating only one logical side effect.

### 5.3. Exactly-Once Delivery vs. Exactly-Once Effect

In environments with network failures, the sender may not know whether a message was processed. Therefore, guaranteeing a message is transmitted over the network strictly once is a different goal from guaranteeing **the business effect happens only once**.

A system can deliver a message multiple times yet produce an exactly-once effect within a transactional scope through deduplication and atomic commits. That guarantee has bounds: it depends on where dedup state is stored, where side effects occur, and transaction boundaries.

### 5.4. Comparison Table

| Model | Goal | Risk |
|---|---|---|
| At-most-once | No duplicate execution | Can lose operations |
| At-least-once | Keep delivering until acknowledged | Can deliver duplicates |
| Exactly-once effect within a transaction | Single logical effect within protected boundary | Requires dedup state and side effects coordinated atomically |

Do not claim “exactly once” without specifying at which layer, over which data scope, and under which failure conditions.

## 6. Idempotency

### 6.1. What Is an Idempotent Operation?

An **idempotent** operation has the property that executing it once or repeating the same operation with the same intent leads to the same final state.

Conceptual examples:

- Setting a device state to OFF can be idempotent if the command simply sets the target state.
- Writing a configuration value to 10 can be idempotent.
- Creating a new record with a pre-assigned ID and appropriate upsert rules can be idempotent.

Conversely:

- Incrementing a counter by 1.
- Creating a new record with a server-generated ID each time.
- Debiting money from a balance.
- Sending a new notification.

These operations are not inherently idempotent because each execution can create additional side effects.

### 6.2. Idempotency Depends on Operation Definition

An operation setting state to OFF might be idempotent with respect to device state, yet if each call sends a confirmation email or charges a service fee, the overall behavior is not necessarily idempotent.

Define the scope: primary state, secondary records, notifications, audit events, and other side effects.

### 6.3. Idempotency Is Not Just Comparing Payloads

Two requests with identical payloads are not necessarily the same logical operation. A user may intentionally place two identical orders. Conversely, retries of the same operation may carry differing metadata such as timestamps or trace IDs.

Therefore, a stable operation identifier is required rather than inferring duplication solely from request body content.

## 7. Idempotency Keys and Detecting Duplicate Requests

### 7.1. Idempotency Key

An **idempotency key** is a unique identifier generated by the caller for one logical operation. When retrying, the client resends the same key so the server recognizes this as another attempt of the same request.

~~~text
Logical operation: create order
Idempotency key: K-12345

Attempt 1 ── key K-12345 ──► Server
    timeout

Attempt 2 ── key K-12345 ──► Server

Server recognizes same key and returns stored result
instead of creating another order.
~~~

The key must be generated once per logical operation, persisted long enough, and reused across all retries. Generating a new key per retry destroys duplicate request detection.

### 7.2. Key Scope

Servers usually need to combine the key with a scope such as:

- Account or tenant.
- Endpoint/operation type.
- Service or namespace.
- Dedup record retention window.

Do not use an unscoped global key if different customers or operation types could accidentally collide.

### 7.3. Binding Payload to the Key

The server should store a fingerprint or hash of the business payload associated with the key. If the same key is reused with a different payload, the server must reject or report a conflict rather than mistakenly returning the prior request's result.

Metadata such as trace IDs or send timestamps may change between retries; the fingerprint should cover the data defining the same logical operation.

### 7.4. Storing Results to Return

An idempotency record may store:

| Field | Meaning |
|---|---|
| Scope | Tenant/endpoint/operation scope |
| Key | Logical operation identifier |
| Request fingerprint | Verifies key is not reused with a different payload |
| Status | In progress, completed, or failed per policy |
| Result/reference | Result or ID of created resource |
| Created/updated time | Used for retention and investigation |

When receiving a request with a key:

1. If the key does not exist, register the operation and execute per protocol.
2. If the key is in progress, wait, return a pending status, or guide lookup.
3. If the key is completed, return the stored result.
4. If the key has a different fingerprint, reject as a conflict.

### 7.5. Concurrent Duplicate Requests

Two retry attempts can arrive almost simultaneously. If the server simply checks for the key and then inserts without a unique constraint or atomic synchronization, both requests could observe “does not exist” and both execute side effects.

Protect claiming the key with a unique constraint, transaction, atomic insert-if-absent, or equivalent synchronization mechanism. Then only one worker has the right to execute the logical operation.

### 7.6. Retention of Dedup Records

If an idempotency record is deleted too early, a late retry could be treated as a new operation. Retention duration should match:

- Maximum client retry window.
- Maximum duration messages can stay in queues.
- Possibility of replay after outages.
- Business reconciliation windows.
- Storage and privacy requirements.

Infinite retention is not free; balance storage, collision/duplicate risk, and key expiration rules.

## 8. Retry Policy: Backoff, Jitter, and Retry Budgets

### 8.1. Why Not Retry Continuously?

If a service is overloaded, many clients retrying immediately add extra load, making recovery even harder. This is a retry storm.

~~~text
Service overloaded
      │
      ▼
Requests time out
      │
      ▼
Many clients retry immediately
      │
      ▼
Load increases further
      │
      ▼
More timeouts
      │
      └────► overload loop
~~~

### 8.2. Exponential Backoff

Exponential backoff increases wait intervals with the attempt number:

\[
delay_n = \min(cap,\ base \times 2^n)
\]

Where:

- `base` is the initial wait time.
- `n` is the retry attempt index.
- `cap` is the maximum wait interval.

Illustrative example with 200 ms base and 5-second cap:

| Retry Attempt | Wait Before Applying Jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |
| 6 onward | At most 5,000 ms |

### 8.3. Jitter

If all clients follow the exact same backoff schedule, they can retry simultaneously. **Jitter** adds randomness to spread out retry timestamps.

One common approach is full jitter:

\[
actualDelay = random(0,\ cappedBackoff)
\]

Jitter helps reduce synchronized retry waves across clients.

### 8.4. Retry Budget

A **retry budget** limits total retry volume over an interval or as a ratio of original requests. It prevents retries from consuming all system capacity during prolonged failures.

A budget can limit:

- Retry count per operation.
- Total retry time within the deadline.
- Retry ratio relative to total requests.
- Concurrent retrying requests.
- Total retries in a client or service instance.

### 8.5. Avoid Independent Retries Across Multiple Layers

If the HTTP client retries 3 times, the service wrapper retries 3 times, and the gateway retries 3 times, one logical request can trigger far more attempts than expected. Decide which layer owns the retry policy, total deadline, and how layers coordinate.

Do not automatically retry at every layer without accounting for total call amplification and side effects.

### 8.6. Respect Guidance from the Server

Some protocols or APIs return when to retry, such as `Retry-After` or equivalent metadata. Clients should obey those delays while still enforcing their own deadlines and retry budgets.

Do not retry earlier just to be faster when the server is explicitly asking for load reduction.

## 9. Circuit Breakers and Service Protection

### 9.1. Circuit Breaker

A **circuit breaker** temporarily stops sending requests to a dependency experiencing continuous failures, avoiding adding load and giving the dependency time to recover.

Conceptual states:

~~~text
             failures exceed threshold
       CLOSED ─────────────────────────► OPEN
          ▲                                │
          │                                │ wait timer expires
          │                                ▼
          └──────── success ────────── HALF-OPEN
                        │
                fails again -> OPEN
~~~

- **Closed:** requests pass normally; errors are tracked.
- **Open:** fast-rejects or fails fast requests to the dependency.
- **Half-open:** lets a few probe requests through to check whether the dependency recovered.

### 9.2. Circuit Breakers Do Not Replace Retries

Retries handle single potentially transient failures. Circuit breakers handle sustained dependency failures. The two mechanisms can work together:

- Retry a few times per request with backoff.
- If overall error rate exceeds threshold, the circuit breaker opens.
- As the dependency recovers, half-open allows limited probing.

### 9.3. Fallbacks Must Preserve Correct Semantics

When a circuit opens, the system may use caches, defaults, or return a controlled error. A fallback is only valid if business rules accept stale data or substitute outcomes. Never turn real failures into fake successes.

## 10. Reconnecting Does Not Automatically Recover In-Flight Requests

### 10.1. A New Connection Is a New Transport Session

When a socket or application connection drops, creating a new connection only restores the ability to exchange data. It does not automatically restore:

- Requests that were in flight on the old connection.
- Server transaction state.
- Client-side callbacks or futures.
- Business processing order.
- Data sent without receiving acknowledgment.

The application must know which operations can be resent, which need status lookup, and which must be marked as unknown outcome.

### 10.2. Reconnect State Machine

~~~text
CONNECTED
    │ connection lost
    ▼
DISCONNECTED
    │ backoff / reconnect
    ▼
CONNECTING
   /       \
success   failure
  │           │
  ▼           └──► DISCONNECTED
CONNECTED
  │
  ├─ re-authenticate if needed
  ├─ restore subscription/cursor
  ├─ query requests with unclear status
  └─ resume receiving/sending work
~~~

This is a conceptual state machine. A protocol may need handshakes, credential refreshes, resubscriptions, sequence number sync, or state verification before proceeding.

### 10.3. Restoring Subscriptions and Streams

For subscriptions or event streams, the client may need to resend the last processed cursor or sequence number. The server may replay events from that point; therefore, the client must deduplicate events received before the disconnect.

If the cursor is only persisted after side effects finish, coordinate saving the cursor and side effects to prevent loss or duplicate processing on crash.

### 10.4. Do Not Blindly Replay

Some requests are one-shot commands, some are repeatable queries, and some are stateful stream commands. Reconnecting should not automatically replay every buffered payload without knowing the protocol contract.

## 11. Request and Response Ordering

### 11.1. Send Order Is Not Always Completion Order

Even when bytes are sent sequentially over one connection, the server can process requests concurrently and finish them out of order. When using multiple connections or multiple workers, the difference is even more pronounced.

~~~text
Client sends:   A ──► B ──► C
Server handles: A ──┐
                   ├── B finishes first
                   └── C finishes later

Responses may arrive in a different order
if the protocol allows parallel processing.
~~~

### 11.2. Correlation ID

When multiple requests are in flight concurrently, responses must be matched to the right request. A **correlation ID** or request ID identifies which operation a response belongs to.

Correlation IDs typically serve tracing and request-response matching; they are not themselves idempotency keys. A retried operation may have a new attempt ID while reusing the same idempotency key.

### 11.3. Sequence Numbers and Versions

If business ordering matters, you can use:

- Per-client or per-partition sequence numbers.
- Resource versions.
- Compare-and-set or conditional updates.
- Per-entity sequential queues.
- Reorder buffers on the receiving side.

These mechanisms detect stale, duplicate, or out-of-order requests. Relying solely on timestamps is not always sufficient because clocks across machines can skew.

### 11.4. Retries Can Invert Ordering

Request A is sent first yet times out; request B is sent later and completes first; A is retried and reaches the server afterward. If both A and B update the same resource, the final state can differ from original intent.

When ordering matters, attach versions/sequences or serialize by business key. Do not rely on retry timing to preserve execution order.

## 12. Partial Requests/Responses and Framing

### 12.1. A Request May Be Sent Only Partially

With stream protocols, a client may send part of the headers or body before losing the connection. The server may not have processed it, may have received a partial payload and closed the request, or may have received everything without the client knowing.

Clients must distinguish bytes accepted by local APIs from bytes acknowledged by the server at the application layer.

### 12.2. A Response May Be Received Only Partially

If a client receives part of a response and the connection drops, never assume that partial data is a complete result. Framing, length, checksums, or protocol termination status are needed to know whether the response is complete.

### 12.3. Recovering After Partial Responses

Depending on the protocol:

- Continue reading on the same connection if the connection remains valid.
- Resume downloading from a confirmed offset or cursor.
- Resend an idempotent request.
- Query status using an operation ID.
- Discard the incomplete response and start a fresh read.

Do not blindly concatenate a new partial response onto an old one without sequence/framing proving they belong to the same message.

## 13. Transactions and Irreversible Side Effects

### 13.1. A Commit Can Succeed Even If the Client Never Receives the ACK

Suppose the server commits a transaction before sending the response. If the response is lost, the client does not know the commit occurred. Retrying can create a second transaction if the server does not detect duplicates.

### 13.2. Querying Status by Operation ID

One solution is for the server to issue or accept a stable operation ID. The client can query:

- Not yet received.
- In progress.
- Completed.
- Failed.
- Not found within retention window.

A “not found” status is only meaningful if the server guarantees request registration and status persistence work properly. If records expired, “not found” does not prove the operation never happened.

### 13.3. You Cannot Infer from a Single Timeout

A timeout is not proof of a transaction rollback. Only the system owning the transaction or a reliable reconciliation protocol can confirm the final outcome.

If the business operation cannot be repeated safely and no lookup API exists, keep it in an unknown outcome state and route to reconciliation rather than automatically resending.

### 13.4. Side Effects Outside the Transaction

A database transaction can commit a record while sending an email, calling another service, or actuating a device sits outside that transaction. A DB commit does not prove all side effects completed.

Model each side effect and its state explicitly, rather than lumping everything under a single “success” flag when they have different commit boundaries.

## 14. Outbox and Inbox for Coordinating Transactions with Messages

### 14.1. Transactional Outbox

If a transaction updates a database and also needs to emit a message, committing the DB and sending a message over the network are two separate operations. Crashing between the two steps can leave data committed without sending the message, or the message sent without recording that it was sent.

**Transactional outbox** solves this by writing business changes and an outbox record within the same DB transaction:

~~~text
Database transaction:
  update business state
  insert outbox message
  COMMIT
        │
        ▼
Outbox dispatcher reads unsent messages
        │
        ▼
Sends to broker/service
        │
        ▼
Marks sent per protocol
~~~

The dispatcher can still send duplicates if it crashes after sending but before marking sent. Therefore, receivers still need deduplication or idempotent handling.

### 14.2. Inbox/Deduplication at the Consumer

A consumer can write the message ID into an inbox/dedup table in the same transaction as the business side effect:

~~~text
Consumer receives message M
        │
        ▼
Transaction:
  check if M already processed?
     ├─ yes: do not repeat side effect
     └─ no:
          apply side effect
          record M in inbox
  COMMIT
~~~

If the side effect and inbox record sit inside one transaction, the consumer can prevent duplicate processing within that boundary. If side effects reside in external systems, separate idempotency keys or coordination protocols are required.

### 14.3. Outbox/Inbox Do Not Create Global Exactly-Once

These patterns help achieve reliable delivery and an exactly-once effect within a controlled data boundary. They do not automatically turn all external systems into a single transaction.

Specify clearly:

- Which tables or resources the transaction spans?
- How long message IDs are retained?
- Can consumers process in parallel?
- Are external side effects idempotent?
- How are replays and retention managed?

## 15. Heartbeats, Health Checks, and Detecting Dead Connections

### 15.1. A Silent Connection Is Not Necessarily Dead

A connection carrying no data for a while may be normal. The network may pause briefly, the peer may be running long processing, or the application may have nothing to send.

### 15.2. Heartbeat

A **heartbeat** is a periodic message used to verify the peer or maintain connection state. If no heartbeat response arrives within limits, the client can mark the connection unhealthy and begin reconnecting.

Heartbeats only prove the peer or intermediary responded to heartbeats per contract. They do not prove a specific business request was processed.

### 15.3. Health Checks and Application Readiness

Health checks can verify whether a process is alive, whether a service accepts requests, or whether dependencies work. These levels differ:

- Liveness: the process is running.
- Readiness: the service is ready to accept work.
- Dependency health: dependent components are responding.
- Operation status: whether a specific operation completed.

Do not use general health checks as a substitute for querying the status of a specific request.

## 16. Timeouts, Deadlines, and Cancellation

### 16.1. Per-Attempt Timeout

A per-attempt timeout limits how long the client waits on a specific request attempt. Upon timeout, the result may be an unknown outcome if the request was already sent.

### 16.2. Overall Deadline

A logical operation can have an overall deadline spanning:

- Connection establishment time.
- Request transmission time.
- Server processing time.
- Retries and backoff.
- Receiving and processing the response.

Do not set only per-attempt timeouts without an overall deadline; retries could run unboundedly or exceed allowed business time.

### 16.3. Client-Side Cancellation Does Not Automatically Cancel Server-Side Work

The client may stop waiting or close the socket, yet the server may continue processing. Cancelling business work requires a dedicated cancellation protocol, typically using an operation ID and a server-confirmed cancellation state.

Even if the server receives cancellation, the operation may already have committed before the cancel request arrived. Therefore, define effective cancellation points and return statuses when cancellation arrives too late.

## 17. Observing and Diagnosing Retries

### 17.1. Distinguish Operation ID and Attempt ID

One logical operation can have multiple attempts:

- **Operation ID:** stable identifier for the business intent.
- **Idempotency key:** identifier used by the server to deduplicate the logical operation.
- **Attempt ID:** unique identifier per individual send attempt.
- **Correlation/trace ID:** links logs and spans across components.

These IDs may overlap in roles in simple designs, yet do not assume they are identical by default.

### 17.2. Metrics to Monitor

| Metric | Meaning |
|---|---|
| Request timeout rate | Fraction of requests timing out |
| Connection failure/reset rate | Errors establishing or maintaining connections |
| Retry attempts per operation | Average and high-percentile attempt counts |
| Retry success rate | Fraction of retries eventually succeeding |
| Duplicate suppression count | Number of duplicate requests detected |
| Unknown outcome count | Number of operations needing lookup/reconciliation |
| Idempotency conflict count | Keys reused with mismatched payloads |
| Circuit breaker state/time | Duration dependencies spend open/half-open |
| Pending operation age | Age of still-waiting operations |
| Late response count | Responses arriving after timeout/cancel |

### 17.3. Logs Need Sufficient Context

Logs should record operation ID, attempt ID, endpoint/service, wait duration, error type, retry decision, backoff, and idempotency status. Avoid logging secrets or full sensitive payloads.

If you only log “request failed”, it is hard to distinguish an unsent request, a post-send timeout, or a server commit with a lost response.

## 18. Comprehensive Example: Creating an Order over the Network

Suppose a client sends an order creation request. This has side effects and cannot be resent as a fresh request on every timeout.

### 18.1. Request Design

The client creates an operation ID/idempotency key for the order-creation intent. Every retry of that intent reuses the same key and corresponding business payload.

~~~text
CreateOrder:
  idempotency_key = K-789
  customer = C-42
  items = [...]
~~~

### 18.2. Server-Side Handling

The server runs a transaction:

1. Claim the idempotency key using a unique constraint.
2. Check the request fingerprint.
3. If already completed, return the old result.
4. If the key is new, create the order and store the result in the same transaction if possible.
5. Commit.
6. Return the response containing the order ID and status.

### 18.3. What If the Response Is Lost?

The client does not create a new key. It can resend the same request with key `K-789` or call a status lookup endpoint. The server recognizes the key is already completed and returns the same order ID instead of creating a second order.

### 18.4. What If the Server Is Still Processing When a Retry Arrives?

The server must handle the in-progress state. It can wait for the result, return an in-progress status with the operation ID, or instruct the client to poll. Never let two workers concurrently process a new key simply because both checked before inserting.

### 18.5. What If Sending a Notification After Creating the Order?

Creating the order and sending a notification are two different side effects. You can write an outbox event in the order-creation transaction, then have a dispatcher send the notification. Consumers must deduplicate if the broker redelivers messages.

This example shows that safe retries are an outcome of both client and server protocol design, not merely a resend loop.

## 19. Decision Workflow for Retrying

When a request loses connection or times out, follow this sequence:

1. **Identify the logical operation.** Is this a query, state update, creation, or irreversible side effect?
2. **Determine send progress.** Was the request unsent, partially sent, fully sent, or indeterminable?
3. **Classify the outcome.** Clear success, clear failure, or unknown outcome?
4. **Check idempotency.** Will resending the same operation create additional side effects?
5. **Check deduplication/lookup capability.** Is there an idempotency key, operation ID, or status API?
6. **Classify the error.** Transient error, permanent error, rate limit, or conflict?
7. **Check deadline and retry budget.** Is there time and budget left?
8. **Apply backoff and jitter.** Avoid synchronized retries and retry storms.
9. **Preserve operation identity.** Reuse the same idempotency key across attempts.
10. **Record the final outcome.** Succeeded, failed, cancelled, or unknown outcome needing reconciliation.

If the operation is non-idempotent, the outcome is unclear, and no lookup mechanism exists, do not automatically resend as if the previous attempt definitely did not occur.

## 20. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating timeout as definite failure | Resends and creates duplicate side effects | Use unknown outcome and status lookup |
| Treating send success as server processed | Reports success prematurely | Separate local send, transport ACK, and application ACK |
| Generating a new key per retry | Server fails to recognize duplicate requests | Reuse the same idempotency key for the same operation |
| Non-atomic check-then-insert on key | Two concurrent requests both execute | Unique constraints/transactions/atomic claim |
| Deleting dedup records too early | Late retry creates side effects again | Retain according to retry/replay horizon |
| Retrying every error | Amplifies load and repeats permanent failures | Classify errors and retry conditionally |
| Retrying without backoff/jitter | Retry storms and synchronized load | Exponential backoff, jitter, budgets |
| Multiple layers retrying independently | Call counts multiply | Single layer owns retry policy and total deadline |
| Reconnecting and replaying all requests | Duplicates operations or scrambles order | Recover via operation IDs and contracts |
| Using heartbeats as business proof | Confuses alive peer with committed request | Query operation status |
| Missing correlation IDs | Hard to match responses and logs | Use operation/attempt/correlation IDs |
| Ignoring partial responses | Processes incomplete data | Framing, lengths, and checksums |
| Assuming client cancel stops server | Side effects may still commit | Cancellation protocols and status queries |
| Claiming system-wide exactly-once | Guarantees exceed real transactions | State exact scope of exactly-once effect |

## 21. Self-Check Questions

**Question 1.** Why does a timeout not prove the server failed to process a request?

**Answer:** The server may have received and completed side effects while the response was lost or arrived after the client's wait deadline.

**Question 2.** What does a TCP ACK confirm?

**Answer:** It confirms bytes at the TCP layer were received by the peer per protocol; it does not prove the application read, processed, or committed business logic.

**Question 3.** How do retries differ from TCP retransmission?

**Answer:** TCP retransmission resends segments to maintain the connection's byte stream; application retry resends a logical request, which can create new side effects.

**Question 4.** How do at-most-once and at-least-once differ?

**Answer:** At-most-once avoids duplicate delivery/execution yet can lose operations; at-least-once keeps delivering yet can produce duplicates.

**Question 5.** What does an exactly-once effect typically require?

**Answer:** A stable operation identifier, deduplication state, and atomic coordination between recording the request and applying side effects within a defined boundary.

**Question 6.** Should a new idempotency key be generated for each retry?

**Answer:** No. Attempts of the same logical operation must reuse the same key so the server detects duplicate requests.

**Question 7.** Why does the server need a unique constraint or atomic claim for idempotency keys?

**Answer:** So two concurrent duplicate requests cannot both observe the key as absent and both execute side effects.

**Question 8.** What do exponential backoff and jitter help with?

**Answer:** Backoff increases wait intervals across repeated errors; jitter spreads out retry timing to prevent many clients from resending simultaneously.

**Question 9.** Does reconnecting automatically recover in-flight requests?

**Answer:** No. A new connection only restores the transport channel; the application must look up, retry, or restore request state per protocol.

**Question 10.** Does a successful heartbeat prove a business operation committed?

**Answer:** No. Heartbeats only confirm the peer responds to heartbeats per contract, not the status of a specific request.

**Question 11.** Why can an outbox dispatcher still send duplicate messages?

**Answer:** The dispatcher can send successfully and crash before marking the message as sent. Upon restarting, it resends; consumers need deduplication or idempotent handling.

**Question 12.** When should you keep an unknown outcome state instead of automatically retrying?

**Answer:** When the request may have created side effects, the operation is non-idempotent, and no reliable deduplication or lookup mechanism exists.

## 22. Summary of Key Thinking

A connection loss only tells you that both ends can no longer communicate as expected. It does not reliably tell you how far a request progressed or whether side effects occurred. Local send success, TCP ACK, application ACK, and commit confirmation are distinct confirmation levels; each proves only what its contract defines.

Retries can increase completion likelihood yet also generate duplicate requests. To retry safely, classify errors, recognize unknown outcomes, maintain stable operation identity, use idempotency keys and deduplication, apply backoff/jitter/retry budgets, and avoid retry storms. Reconnecting does not automatically recover in-flight requests, and heartbeats do not replace querying business state.

For side effects requiring high reliability, coordinate transactions, outbox/inbox, operation statuses, and reconciliation mechanisms within defined guarantee boundaries. When you cannot know whether the peer processed an operation, representing uncertainty accurately is safer than guessing. This is the foundation for handling connection loss, retries, and inference limits in program and software runtimes in general.
