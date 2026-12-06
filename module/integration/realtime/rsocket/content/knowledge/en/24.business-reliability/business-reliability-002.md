# Scenarios Where It Is Uncertain Whether a Request Was Processed

In realtime communication, a client can send a command over RSocket and fail to receive the final outcome. The connection might drop right after the server writes the data, the request might time out while the server is still processing, or the client might cancel the subscription after the side effect has already occurred. On the client side, all of these situations share the same symptom: uncertainty over whether the request was executed.

This is a business reliability problem, not merely a transport error. For `INTEGRATION_REALTIME_RSOCKET`, you must distinguish frame and connection state from business command state. This article covers how to identify uncertain outcomes, design idempotency, record request tracking, reconcile state, and retry safely across Request-Response, Fire-and-Forget, Request-Stream, and Request-Channel.

## 1. Why Might the Client Not Know Whether a Request Was Processed?

Suppose a client sends a command to unlock a device. The server receives the command, records it in the database, and sends a response. If the connection breaks after the transaction commits but before the response reaches the client, the client only sees a timeout or connection error. The server executed the command, yet the client received no proof.

```text
Client                         Server                       Database
  |                              |                              |
  |---- REQUEST ---------------->|                              |
  |                              |---- write change ----------->|
  |                              |<--- COMMIT succeeded --------|
  |                              |                              |
  X  connection dropped          |                              |
  |                              |---- RESPONSE (never arrives) |
  |                              |                              |
  |  Client sees timeout         |  Server completed            |
```

Another scenario is that the connection drops before the server receives the request. The client also sees a timeout, but this time the command was never processed. Two different server-side situations can look identical on the client side.

Therefore, **a timeout does not equate to business failure**. It only tells the client that it did not receive a result within the allowed timeframe. Without conclusive proof, the client must treat the result as an *unknown outcome*, then reconcile or resend according to a safe rule.

## 2. Distinguishing Transport State and Business State

A request passes through several milestones:

1. Client creates the command and starts sending.
2. Transport sends frames to the peer.
3. Server receives and decodes the payload.
4. Handler authenticates, validates, and accepts the command.
5. Database commits or an external system executes the side effect.
6. Server creates the response/receipt.
7. Client receives and processes the response.

Success at one milestone does not prove that subsequent milestones succeeded. For instance, `Mono<Void>` from `RSocketRequester.send()` completing does not confirm that a Fire-and-Forget call was durably saved on the server. Likewise, a client sending a Request-Response and hitting a timeout does not prove the server failed to commit.

Client-side state and server-side processing state should be modeled separately:

| Perspective | Example state | Meaning |
|---|---|---|
| Client | `CREATED` | Command and stable identifier created. |
| Client | `SENT` | Sending the request has begun. |
| Client | `OUTCOME_UNKNOWN` | Timeout/disconnect left the final result unknown. |
| Client | `CONFIRMED` | Receipt received or completed state observed. |
| Server | `ACCEPTED` | Responsibility for processing the command recorded. |
| Server | `PROCESSING` | Worker or handler is currently processing. |
| Server | `SUCCEEDED` | Business side effect completed. |
| Server | `REJECTED` | Command rejected according to business rules. |
| Server | `RETRYABLE_FAILED` | Processing failed transiently and may be retried per policy. |

`OUTCOME_UNKNOWN` is usually a client-perceived state, not necessarily a state persisted on the server. The server might be `PROCESSING`, already `SUCCEEDED`, or might never have received the command. Do not automatically turn unknown into failed just because a timeout expired.

## 3. Four Interaction Models and Levels of Certainty

### 3.1. Request-Response

Request-Response allows the server to return a response payload. If the server only returns success after the business transaction has committed, the response is strong proof for the client. However, the response can still be lost after commit. A client timeout cannot by itself conclude that the command did not run.

### 3.2. Fire-and-Forget

Fire-and-Forget has no business response payload. `send()` completing on the client is not a receipt from the server and does not prove the server processed or persisted the data. This model fits best-effort signals such as metrics or telemetry where dropping some samples is acceptable. For critical commands, use a separate confirmation mechanism or choose Request-Response.

### 3.3. Request-Stream

Request-Stream typically opens a stream of responses from an initial request. If the stream breaks after some elements, the client needs to know up to which sequence/cursor it received. On resubscribe, the server may emit from the beginning or from a cursor depending on the application contract. Do not assume that reconnecting automatically resumes at the exact next element.

### 3.4. Request-Channel

Request-Channel carries data in both directions. The client may have sent several commands before receiving corresponding updates. When the channel breaks, sequence numbers or command IDs are needed to know which commands were received/processed, which need reconciliation, and which can be resent.

| Model | What the client knows when interaction finishes normally | What can still be uncertain on disconnect |
|---|---|---|
| Request-Response | One response payload was received. | Server may have committed, yet the response was lost. |
| Fire-and-Forget | Client-side sending publisher completed per API. | No business response confirms server processing. |
| Request-Stream | Elements prior to stream termination were received. | Trailing elements may be missing or the next cursor unknown. |
| Request-Channel | Some payloads were exchanged in both directions. | Uncertain whether the last command was received/processed or updates were lost. |

## 4. At-Most-Once, At-Least-Once, and Safe Duplicate Handling

When designing retries, you need to understand three common goals:

| Delivery mode | Behavior | Risk |
|---|---|---|
| At-most-once | Do not resend when the outcome is unclear. | Commands can be lost if the request never reached the server. |
| At-least-once | Resend until confirmation arrives or retry policy is exhausted. | Server may receive the same command multiple times. |
| Effectively-once via idempotency | Allow resends while the server guarantees the same command produces only one business effect. | Requires durable storage of identifier and result, plus race and retention handling. |

Do not claim end-to-end exactly-once simply because RSocket, Resume, or a broker is used. The transport can help replay frames per protocol state, but it cannot on its own guarantee that side effects in a database or external system happen strictly once.

In practice, a useful approach is **at-least-once delivery combined with idempotent processing**. The client can resend the same command ID; the server recognizes the duplicate and returns the stored status/result instead of performing the side effect again.

## 5. Generate the Idempotency Key Before the First Send

Every command with business impact should have a stable identifier, such as `commandId` or `idempotencyKey`. The client generates the ID once before the first send and reuses that exact ID across all retries.

```java
public record DeviceCommand(
    String commandId,
    String deviceId,
    String action,
    Map<String, String> parameters
) {}

String commandId = UUID.randomUUID().toString();

DeviceCommand command = new DeviceCommand(
    commandId,
    deviceId,
    "UNLOCK",
    Map.of()
);
```

On timeout, the client resends the command with the same `commandId`. Do not generate a new UUID for each retry, because the server will treat each new ID as a different command and may execute the side effect multiple times.

The idempotency key should be scoped by principal/tenant and operation type, for example `(tenantId, operation, commandId)`. Do not use a single global key without permission checks, as another user could guess or accidentally collide with the ID.

The server should also compute a hash of the business payload. If the same key is sent again with a different payload, reject with a conflict error rather than returning the old result for a command with different content.

## 6. Store Command Tracking and Side Effects in the Same Transaction

To prevent duplicate processing, the server needs a unique constraint in the database. Example table storing idempotency records:

```sql
CREATE TABLE command_dedup (
    tenant_id        VARCHAR(100) NOT NULL,
    operation        VARCHAR(120) NOT NULL,
    command_id       VARCHAR(80) NOT NULL,
    payload_hash     VARCHAR(128) NOT NULL,
    status           VARCHAR(32) NOT NULL,
    result_json      TEXT,
    created_at       TIMESTAMP NOT NULL,
    updated_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation, command_id)
);
```

When receiving a command, the server follows this flow:

1. Authenticate the principal and determine the tenant from the authenticated identity.
2. Validate payload, operation, and command ID.
3. Compute `payload_hash` from a canonical business representation.
4. Attempt to insert the idempotency record with the unique key.
5. If the record already exists, compare the hash. Same hash returns the stored status/result; different hash returns conflict.
6. If it is a new command and the side effect lies only within the same database, update the business data and record the result in the same transaction.
7. Commit first, then return the success confirmation response.

With PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING` can support the insert-if-absent operation. The repository must handle the insert result atomically and read the existing record when the insert does not succeed. The unique constraint is the critical guard when two requests with the same command ID arrive concurrently.

### 6.1. Reactive service example

The snippet below illustrates the processing flow. `insertIfAbsent` must be implemented using a statement backed by a database unique constraint; do not replace it with an unprotected `find` then `insert`.

```java
public Mono<CommandReceipt> accept(
        String tenantId,
        DeviceCommand command) {

    String hash = commandHasher.hash(command);

    return transactionalOperator.transactional(
        dedupRepository.insertIfAbsent(
            tenantId,
            "device.command",
            command.commandId(),
            hash,
            "ACCEPTED"
        ).flatMap(inserted -> {
            if (!inserted) {
                return dedupRepository.find(
                    tenantId,
                    "device.command",
                    command.commandId()
                ).flatMap(existing -> {
                    if (!existing.payloadHash().equals(hash)) {
                        return Mono.error(new IdempotencyConflictException());
                    }
                    return Mono.just(existing.toReceipt());
                });
            }

            return deviceRepository.apply(command)
                .flatMap(result -> dedupRepository.markSucceeded(
                    tenantId,
                    command.commandId(),
                    result
                ).thenReturn(CommandReceipt.succeeded(
                    command.commandId(), result
                )));
        })
    );
}
```

The example assumes the `deviceRepository.apply` side effect and the idempotency record reside in the same database/transaction. If the operation succeeds and commits, yet the response is lost, a subsequent retry reads the `SUCCEEDED` record and returns the stored receipt. If the transaction rolls back, both the business change and the new dedup record roll back.

If two requests with the same command ID arrive simultaneously, the unique constraint determines one winner that creates the record. The other request must read the committed record and verify the hash. Concurrent transactions or unique constraint errors must be handled appropriately for the database/driver in use.

## 7. Side Effects Outside the Database: Use Transactional Outbox

A standard database transaction cannot wrap itself and an HTTP call to a device, payment provider, or external service into a single ACID transaction. If the server calls the external service and crashes before recording the result, or records the result first and crashes before calling the external service, the state can become inconsistent.

Transactional Outbox bridges the gap between accepting the command and dispatching the work to be processed:

```text
RSocket command
      |
      v
Database transaction
  ├─ insert idempotency record (ACCEPTED)
  └─ insert outbox event
      |
      v
     COMMIT
      |
      v
Outbox worker reads event
      |
      v
Call external system with same commandId
      |
      v
Record SUCCEEDED / RETRYABLE_FAILED state
```

The command is considered **accepted** once both the record and outbox commit together. The worker processes outside the RSocket request transaction. If the worker resends an event due to a crash or timeout, downstream must also support the idempotency key or have a corresponding reconciliation mechanism.

Outbox is typically processed at-least-once. Design the worker to re-read events, mark statuses, and perform bounded retries. Do not mark an event sent before receiving an appropriate result; and do not assume an HTTP timeout means the external service did not execute.

For multi-step workflows that cannot be rolled back—such as placing an order, charging payment, and requesting shipping—use a saga or compensating actions. Idempotency prevents repeating the same step; compensation handles the situation where a later step fails after an earlier step succeeded.

## 8. Return a Receipt and Allow Status Lookup

For critical commands, separate **request acceptance** from **business completion**. The server can return a receipt right after persisting the command/outbox successfully:

```java
public record CommandReceipt(
    String commandId,
    String status,
    Instant acceptedAt,
    String resultCode
) {}
```

Common statuses:

| Status | Meaning |
|---|---|
| `ACCEPTED` | Server saved the request and took responsibility for processing. |
| `PROCESSING` | Worker is executing. |
| `SUCCEEDED` | Business side effect completed. |
| `REJECTED` | Request rejected due to validation or business rules. |
| `RETRYABLE_FAILED` | Temporary failure; system will retry or awaits further processing. |
| `FAILED_FINAL` | Ended in failure and will not auto-retry anymore. |

The client can query status by `commandId` using a separate Request-Response:

```java
Mono<CommandReceipt> lookup = requester
    .route("commands.{commandId}.status.get", commandId)
    .retrieveMono(CommandReceipt.class);
```

The server-side handler must only return the status of commands belonging to the current principal/tenant. Do not allow users to query command statuses simply by guessing someone else's ID.

If the client times out on the initial send, it can query the status before retrying. If no record is found yet, the outcome may still be uncertain for a short window while the original request is in flight to the server. The client can retry with the same command ID; the server's unique constraint prevents creating duplicate commands.

## 9. Safe Retries and Backoff

Retries should only be performed when the error type and command nature permit. A baseline policy:

- Retry transient errors such as connection reset, timeout, or service unavailable when the operation is idempotent.
- Do not retry validation, authentication, authorization, or business rejection errors.
- Keep the exact same `commandId` and business payload across all attempts.
- Use exponential backoff, jitter, and a cap on total attempts/duration.
- When the outcome is unknown, prefer querying status or resending with the same idempotency key.
- Track attempt count and last attempt time; avoid uncoordinated concurrent retries across multiple layers.

Reactor example for a safely repeatable read query:

```java
Mono<DeviceStatus> status = requester
    .route("devices.{deviceId}.status.get", deviceId)
    .data(new StatusQuery())
    .retrieveMono(DeviceStatus.class)
    .timeout(Duration.ofSeconds(3))
    .retryWhen(Retry.backoff(3, Duration.ofMillis(250))
        .maxBackoff(Duration.ofSeconds(4))
        .jitter(0.5)
        .filter(this::isTransientFailure));
```

This is an example for a status read query. For commands with side effects, add retries only after the server has proper idempotency/dedup and the client preserves the command ID. Do not apply unbounded retries to Fire-and-Forget or commands without duplicate detection.

## 10. Sequence Numbers and Cursors for Streams/Channels

For long-lived Request-Stream or Request-Channel interactions, a single command ID for the whole session is insufficient. Each element needs a sequence number or event ID to detect gaps, duplicates, and resume points.

Example device control channel:

```java
public record DeviceCommand(
    String sessionId,
    long sequence,
    String commandId,
    String action
) {}

public record DeviceUpdate(
    String sessionId,
    long acknowledgedSequence,
    String commandId,
    String status
) {}
```

The server stores the last processed sequence per session or aggregate. Upon receiving a command:

1. If `commandId` was already processed, return the old status/result.
2. If sequence is less than or equal to the confirmed watermark, ignore the duplicate per idempotency rules.
3. If sequence is greater than the expected next sequence, detect a gap and ask the client to sync or resend the missing part.
4. If sequence matches, process and store the watermark together with the side effect in a transaction.

Do not rely solely on frame ordering to infer business ordering after a reconnect. RSocket Resume can restore frame delivery for a logical session if state remains valid; it does not replace sequences, dedup, or business checkpoints.

## 11. Resume Does Not Resolve Uncertain Business Outcomes

RSocket Resume stores and replays unacknowledged frames according to protocol position. It helps continue a logical connection when the transport is interrupted and the session/buffer still exist. However, the following situations still require idempotency:

- The server processed the command, yet the client did not receive the response.
- The server committed the side effect, yet the connection broke before the response frame was confirmed.
- The client creates a new connection/session after Resume fails and resends the command.
- The application explicitly retries a request on an active session.

Resume handles frame continuity; idempotency handles correctness of business side effects. The two mechanisms complement each other and do not replace one another.

## 12. Handling Fire-and-Forget When Reliability Is Still Required

Fire-and-Forget is suitable for best-effort events. If the system still wants a one-way interaction without losing commands, an alternate confirmation path is needed:

- Write the command to a durable outbox/queue before sending.
- Attach a unique `commandId` and keep that ID across retries.
- Server stores the idempotency record and processing state.
- Client queries status by ID or receives receipts over a separate Request-Stream/Channel.
- Maintain a dedup record retention policy longer than the retry, replay, and reconciliation windows.

If the client needs to know immediately that the server accepted the request, Request-Response generally expresses a clearer contract: the response is an `ACCEPTED` receipt, not necessarily the final outcome. If only sending telemetry where samples can be dropped, Fire-and-Forget remains a simple choice.

## 13. Common Scenarios and How to Respond

| Situation | What the client knows | Safe action |
|---|---|---|
| Timeout before response | Unknown whether server received it | Keep command ID; query status or resend with same ID. |
| Connection reset after server commit | Side effect may have completed | Do not create a new command ID; retrieve stored receipt/status. |
| Fire-and-Forget `send()` completes | Client publisher finished sending | Do not treat as business ack; use separate status/receipt if needed. |
| Client cancels subscription | Client is no longer waiting for result | Do not infer server rolled back; reconcile command if side effect matters. |
| Response arrives, client crashes before saving | Server may have completed, client lost receipt | Restart and query using durable command ID. |
| Worker calls external service then times out | External service may have executed | Retry with same idempotency key or query downstream state. |
| Resume fails due to expired session | Cannot continue old transport session | Create new session and recover via command ID/cursor/checkpoint. |
| Same key with different payload | Key usage conflict | Reject conflict and log anomalous event. |

## 14. Testing Uncertain Outcomes

Tests must simulate disconnects at multiple points, not just verify the happy path:

1. Disconnect before the server receives the request; confirm retry with same command ID creates only one record.
2. Have the server commit the side effect then intentionally drop the response; client times out and retries with same ID; confirm the side effect happens only once.
3. Send two concurrent requests with the same command ID; confirm the unique constraint allows only one fresh execution.
4. Send the same command ID with a different payload hash; confirm the server returns conflict.
5. Crash the worker after calling downstream but before updating status; confirm retry uses the idempotency key and avoids duplicate side effects if downstream supports it.
6. Verify outbox commits alongside the idempotency record; transaction rollback leaves no orphan events.
7. Time out Fire-and-Forget; confirm client does not conclude whether the server processed or did not process solely from `send()`.
8. For Request-Stream/Channel, break mid-sequence; confirm client detects gap/duplicate and resumes from the right checkpoint.
9. Restart client after sending command but before saving receipt; confirm command ID is recovered from local durable storage.
10. Expire dedup record retention; confirm policy rejects stale IDs or controls duplicate execution risk.

In integration tests, you can use a proxy or test transport to actively sever the connection after the server commits but before the response reaches the client. This is the single most important test case to prove the system handles ambiguous outcomes.

## 15. Observability and Operations

Track metrics and logs without secrets:

- Count of commands in `ACCEPTED`, `PROCESSING`, `SUCCEEDED`, `RETRYABLE_FAILED`, and `FAILED_FINAL`.
- Timeout/disconnect counts by interaction model and route.
- Retry counts, duplicate commands, idempotency conflicts, and commands requiring reconciliation.
- Latency from `ACCEPTED` to `SUCCEEDED`.
- Outbox backlog, age of oldest event, and worker retry counts.
- Stream/channel reconnects, sequence gaps, and duplicate events.
- Rate of commands in client-side unknown outcome state after timeout.

Logs should use controlled `commandId`/correlation ID, route template, and error code. Do not log tokens, sensitive payloads, or entire requests just to locate a command. Set idempotency record retention long enough to cover retry, reconnect, and reconciliation windows; purging too early can cause a late retry to execute the side effect a second time.

## 16. Conclusion

When a client times out or loses its connection, the business outcome can be uncertain even when the server succeeded. Never convert a timeout into a failure conclusion and never retry a command with a new ID. Generate a stable command ID, store the dedup record with the side effect in a transaction, use Transactional Outbox for work outside the database, provide receipts/status lookups, and use sequences/cursors for streams/channels. Bounded retries are only safe when the operation is idempotent or the server has duplicate detection. RSocket Resume helps recover frames/sessions; business reliability still requires idempotency, durable state, and reconciliation.
