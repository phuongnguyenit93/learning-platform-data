# Avoiding duplicate side effects when recovering in-flight requests

When an RSocket connection is interrupted, the client may not know how far the server got in processing the last request. The server might not have received the request, might be processing it, might have committed changes while the response never reached the client, or might have sent the response before the connection dropped ahead of client receipt. If the client immediately opens a new request to re-execute the command, a side effect such as charging money, reserving inventory, or creating an order could happen twice.

RSocket provides connection resumption to continue an existing session and replay unacknowledged frames within the retained data window. This mechanism helps restore the protocol session and active streams. However, it does not automatically create an exactly-once guarantee for business logic or external systems such as databases, payment gateways, and message brokers. To prevent duplicate side effects, the application must combine resumption with idempotency keys, durable command-state persistence, deduplication, and explicit retry rules.

## 1. Why does connection loss produce ambiguous outcomes?

A request passes through multiple stages: the client sends a frame, the server receives and decodes it, the handler runs business logic, the database commits, the server builds a response, and the response travels back to the client. The connection can drop at any point in that chain.

Example of a client sending a `payment.authorize` command:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    participant DB as Database / Payment service
    C->>S: REQUEST_RESPONSE (authorize payment)
    S->>DB: Commit authorization
    DB-->>S: Authorization created
    S--xC: Response lost due to connection drop
    Note over C: Client does not know whether the command committed
    C->>S: Reconnect and send a new command
    Note over S,DB: Risk of creating a second authorization
```

After a timeout or connection drop, the client knows only that it has not received a response. It cannot infer that the server did not process the request. This is an *ambiguous outcome*, distinct from an explicitly returned validation error or a confirmed `NOT_FOUND`.

| Moment of connection loss | Possible state on the server | What the client knows |
|---|---|---|
| Before request reaches server | Not processed yet | No response received; unsure whether frame arrived |
| After server receives request, before commit | Processing or aborted | Unsure whether the task will proceed |
| After commit, before sending response | Side effect already occurred | Client still has no result |
| After sending response, before client receipt | Server already returned the result | Client still has no result |

For commands with side effects, never treat a timeout, socket closure, or cancellation as proof that the operation failed. You need a way to identify the business intent so you can query status or resend safely.

## 2. What does RSocket connection resumption do?

RSocket resumption lets two peers continue a logical session after a transport connection is interrupted, provided both sides support and configure the mechanism. The client opens a new transport connection and sends resume details, including a resume token and received data positions. The server checks whether the session is still retained and returns its corresponding position. Both sides can replay frames still in the resume buffer to continue exchanging data.

Key concepts:

- **Resume token:** identifies the logical session to continue. Tokens must be handled as sensitive data and bound to the right session/principal.
- **Position:** byte/frame position in the protocol stream received or retained by the peer. It determines which data needs replay.
- **Resume buffer:** storage holding sent but unacknowledged frames so they can be replayed on reconnect.
- **Session state:** state needed to restore existing streams, including protocol details and related counters.
- **Resume timeout / retention:** how long the server retains the session and recovery data. Once expired or once the buffer no longer holds sufficient data, the session cannot continue.

Conceptual flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SETUP (resume enabled, initial token)
    Note over C,S: Active RSocket session
    C->>S: REQUEST_* and PAYLOAD frames
    Note over C,S: Transport connection interrupted
    C->>S: RESUME (token, received position)
    S-->>C: RESUME_OK (server-side position)
    S-->>C: Replay missing frames in resume buffer
    C-->>S: Continue exchange on existing streams
```

Resumption continues an existing session, rather than creating a new business session. When resume succeeds, the application can continue live streams according to restored protocol state. When resume fails—for instance if the token expired or the buffer lost needed data—the client must establish a new connection/session and apply separate business recovery rules.

## 3. Distinguishing protocol-layer replay from business-layer retry

These two behaviors are often confused:

| Criterion | RSocket resumption / frame replay | Application retry |
|---|---|---|
| Goal | Continue a session and retransmit unacknowledged frames | Re-execute a business intent |
| Identifier | Session resume token, position, stream ID | Operation ID or idempotency key |
| Scope | RSocket session and frames in the resume buffer | Database, services, and business side effects |
| Preconditions | Session still retained, valid token, buffer holds enough data | Retry policy and business state permit it |
| Risk | Cannot continue if session/buffer expired | Can repeat side effects unless deduplicated |

When resumption succeeds, the protocol uses positions to recognize received data and data needing replay. This mechanism cannot by itself guarantee that a database transaction and a protocol position update always commit atomically together. Nor can it control an external system that does not participate in the RSocket protocol.

If the client cannot resume and opens a new session, resending `payment.authorize` is a new business request, even with an identical payload. Without idempotency, the server may execute the side effect a second time.

Avoid claiming "exactly once" across the entire chain of client → RSocket → handler → database → external service unless your application has transactions and deduplication spanning every boundary. Practical design usually relies on at-least-once delivery combined with idempotent processing to achieve an effectively once business outcome.

## 4. Binding an idempotency key to the business intent

An idempotency key is a unique identifier representing a single business intent—for example, "reserve 2 units of SKU-42 for order ORD-1008." The client generates the key before the first send and keeps the exact same key across every retry of that intent.

Example request:

```java
public record ReserveInventoryCommand(
    String orderId,
    String sku,
    int quantity,
    String warehouseId
) {}

public record IdempotencyMetadata(String key) {}
```

The client generates the key once and reuses it whenever retrying:

```java
String key = commandIdGenerator.newKey();

Mono<ReservationResult> attempt = requester
    .route("inventory.reserve")
    .metadata(new IdempotencyMetadata(key), IDEMPOTENCY_MIME)
    .data(command)
    .retrieveMono(ReservationResult.class);
```

If the request times out, the retry must use the same `key` and the same command content. Never generate a new key simply because a new connection was established. A new key signifies a new intent and can trigger an extra side effect.

The key should be clearly scoped, typically combining the tenant or principal, operation name, and client-generated key. The server should not use a global key without authenticating the sender, because another client might accidentally or intentionally probe the first client's result.

If the same key arrives with a different payload, the server must reject it instead of returning the old result or running a new command. A normalized payload hash can be stored to verify consistency.

## 5. Persisting command state durably on the server

Idempotency is effective only if the server stores state long enough and can look it up after a process or connection change. An operations table might contain these columns:

| Field | Purpose |
|---|---|
| `scope` | Tenant/principal and operation type |
| `idempotency_key` | Unique key for the business intent |
| `request_hash` | Detects key reuse with a different payload |
| `operation_id` | Durable reference ID for client queries |
| `status` | `IN_PROGRESS`, `SUCCEEDED`, `REJECTED`, `FAILED_RETRYABLE`, or other needed states |
| `response_body` | Generated result to return on duplicate submissions |
| `created_at`, `updated_at` | Creation and update timestamps |

Apply a unique constraint on the scope-and-key pair, such as `(scope, idempotency_key)`. Checking the key, claiming execution ownership, and writing the result must be protected by a database transaction or atomic operation.

Processing flow:

```mermaid
flowchart TD
    A[Receive command + idempotency key] --> B[Authenticate principal and validate]
    B --> C[Find or create operation atomically]
    C --> D{Key already exists?}
    D -- No --> E[Record IN_PROGRESS and execute business logic]
    D -- Yes --> F{Request hash matches?}
    F -- No --> G[Reject: key conflict]
    F -- Yes --> H{Operation completed?}
    H -- Yes --> I[Return stored result]
    H -- No --> J[Return in-progress status or operation ID]
    E --> K{Business outcome}
    K -- Success --> L[Commit side effect and result]
    K -- Rejected --> M[Save REJECTED result]
    K -- Retryable error --> N[Save retryable state per policy]
    L --> O[Return response]
    M --> O
    N --> P[Client queries or retries with same key]
```

When receiving the same key again:

- If the operation is already `SUCCEEDED` or `REJECTED`, return the stored result.
- If the operation is `IN_PROGRESS`, do not execute the side effect again. Return `ACCEPTED` with `operationId`, wait briefly within bounds, or let the client poll status.
- If the request hash differs, return a conflict error per contract.
- If the prior attempt failed before any side effect occurred and its state was marked retryable, allow processing to proceed under synchronization rules.

Do not delete idempotency records immediately after returning a response. The client might reconnect or retry after some delay. Key retention must exceed the retry/recovery window committed by the system; for financial or order workflows, operation history may need longer retention for auditing.

## 6. Committing result and side effects in the same boundary

For side effects living in the same database, the safest approach is persisting idempotency state, updating business data, and storing the response within the same transaction. When the transaction commits, both the side effect and the deduplication result exist together. If the transaction rolls back, neither is considered complete.

Service-layer pseudocode example:

```java
Mono<ReservationResult> reserveOnce(
        String scope,
        String key,
        String requestHash,
        ReserveInventoryCommand command) {

    return transactionalOperator.transactional(
        operationRepository.claim(scope, key, requestHash)
            .flatMap(claim -> inventoryRepository.reserve(command)
                .flatMap(reservation -> {
                    ReservationResult result =
                        ReservationResult.reserved(reservation.id());
                    return operationRepository.markSucceeded(
                            claim.operationId(), result)
                        .thenReturn(result);
                })
            )
    );
}
```

This is an illustrative skeleton; `claim` must handle unique conflicts and existing state atomically. You cannot simply call `findByKey()` followed by `insert()` in two separate operations without a unique constraint or proper lock: two concurrent requests could both observe the key missing and both execute the command.

If the side effect resides in an external system outside the database transaction—such as calling a payment gateway or sending a device command—a local transaction cannot commit atomically with that system. An additional coordination mechanism is needed:

- Write the operation and an outbox event within the same local transaction.
- A worker dispatches the command to the external system using a stable idempotency key.
- The target system deduplicates by key if supported.
- Record the outcome or status needing reconciliation.
- If the response from the target system is lost, query by reference/key before resending.

An outbox typically delivers events at least once. The outbox consumer must still be idempotent. If the external system lacks idempotency or status lookup, design reconciliation/manual review for ambiguous outcomes; never claim exactly-once based solely on a local transaction.

## 7. Using an operation ID for long-running work

For work that can outlast a reasonable request timeout, decouple command acceptance from command completion. The initial request-response can return an `operationId` and status `ACCEPTED`. The client uses the operation ID to query status after reconnecting, or opens a request-stream to track progress.

```java
public record OperationAccepted(
    String operationId,
    String status
) {}

public record OperationStatus(
    String operationId,
    String status,
    String resultReference,
    String errorCode
) {}
```

Routes can be designed as follows:

| Route | Interaction model | Purpose |
|---|---|---|
| `reports.generate` | Request-response | Accept command and return operation ID |
| `operations.get` | Request-response | Query current status |
| `operations.watch` | Request-stream | Watch status updates |
| `operations.cancel` | Request-response | Request cancellation if operation is still cancelable |

The operation ID is a lookup identifier, whereas the idempotency key identifies command submission intent. Store the mapping between the two values. When the client does not know whether the initial request was accepted, it resends the same idempotency key or queries by key to retrieve the existing operation ID.

## 8. Client-side recovery workflow

Upon detecting a connection interruption, the client should follow a controlled sequence:

1. Mark pending requests as `OUTCOME_UNKNOWN`; do not assume they failed.
2. If the RSocket session supports resumption, attempt to resume the current session within the configured retention window.
3. If resume succeeds, let the session restore streams and frames via protocol state; do not simultaneously open a new business request for the same operation.
4. If resume is not possible, establish a new session.
5. For every command with side effects, look up the operation by idempotency key or operation ID.
6. If no operation exists and policy permits resending, send the same command with the same idempotency key.
7. If status remains unknown, keep the operation in a pending-reconciliation state; do not generate a new key to force re-execution.

```mermaid
flowchart TD
    A[Connection lost] --> B[Mark pending requests OUTCOME_UNKNOWN]
    B --> C{Can resume session?}
    C -- Yes --> D[Execute RESUME]
    D --> E{Resume succeeded?}
    E -- Yes --> F[Continue old streams/session]
    E -- No --> G[Create new session]
    C -- No --> G
    G --> H[Look up operation by key / operation ID]
    H --> I{Result exists?}
    I -- Yes --> J[Use stored result]
    I -- In progress --> K[Monitor status]
    I -- Not found --> L[Retry with same key if safe]
```

For read queries, retrying is usually simpler if data changes between reads are acceptable. For commands with side effects, idempotency and durable state are required before retrying.

## 9. Retry policy must not create a new intent

The retry policy should classify errors and preserve the idempotency key:

| Situation | Action |
|---|---|
| Validation or authorization rejected | Do not retry automatically; fix request or credentials per policy |
| Connection lost, outcome unknown | Attempt resume; if unavailable, look up operation first |
| Transient failure before side effect occurred | Can retry with the same key and backoff |
| Operation already completed | Return stored result, do not re-run |
| Operation in progress | Monitor or return `ACCEPTED`; do not spawn a duplicate worker |
| Same key with different payload | Reject conflict |
| External system outcome indeterminate | Query/reconcile before sending a new command |

Bounded retry example for a command already carrying an idempotency key:

```java
Mono<ReservationResult> result = sendReserve(command, key)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(250))
        .maxBackoff(Duration.ofSeconds(2))
        .filter(this::isRetryableTransportOrTransientFailure));
```

This snippet is safe only when the server enforces deduplication by `key` and the client does not change the key across subscriptions/retries. Do not retry every `Throwable`; business errors, permission errors, and key conflicts cannot be resolved by resending. Also bound total retry time so it does not exceed the business deadline.

## 10. Limitations and operations of RSocket resumption

Resumption works only under conditions where the session remains recoverable:

- Both client and server must support and enable resumption.
- The resume token must be valid and the corresponding session still retained.
- The resume buffer must still contain frames needing replay.
- The outage duration must not exceed configured retention/timeout limits.
- In a server cluster, the node receiving the resume request must have access to the corresponding session state and buffer; sticky routing or implementation-compatible state sharing is required.

When the buffer fills, the session expires, a process restart wipes state, or the token becomes invalid, resume can fail. The application must fall back to a new session and recover business work via operation ID/idempotency key. Do not configure an unbounded buffer to avoid resume failures; buffers consume memory proportional to sent volume and unacknowledged duration.

A resume token can permit continuing an authenticated session. Protect tokens like credentials: transmit over protected transports, do not log them, limit lifetimes, and bind them to the right principal/session. When a user's permissions are revoked, server policy must govern whether the old session is allowed to continue.

Keepalive and resumption play distinct roles. Keepalive detects when a peer or link becomes unresponsive; resumption continues a session after a transport interruption. Increasing keepalive frequency does not replace a resume buffer, and enabling resumption does not mean a client will never need to open a new session.

## 11. Testing duplicate side-effect prevention

Do not test only successful reconnects. Simulate different disconnect points:

1. Disconnect before the server receives the request.
2. Disconnect after the server receives the request but before the transaction starts.
3. Disconnect mid-transaction.
4. Disconnect right after commit but before the response reaches the client.
5. Disconnect after the response is sent but before the client acknowledges receipt.
6. Successful resume while streams are active.
7. Failed resume due to expired token or buffer missing needed frames.
8. Client resends the same idempotency key sequentially and concurrently.
9. Client sends the same key with a different payload.
10. Server process restarts or resume request hits a different cluster node.
11. External system executes the side effect, yet its response is lost.

For each case, verify the actual count of side effects, operation state, returned response, and post-reconnect lookup capability. For example, an inventory reservation command may be invoked multiple times with the same key yet create only one reservation; every subsequent call returns the same `reservationId`.

At the application layer, use `StepVerifier` to verify reactive state and errors. At the integration layer, use a real RSocket client/server with transport to test resumption, then inspect the database or mocked external service to verify side-effect counts. A unit test verifying only that `retryWhen` runs twice cannot prove business logic did not execute twice.

## 12. Metrics and traces to monitor

To investigate recovery failures, monitor:

- Counts of transport disconnects, resume attempts, resume successes, and resume failures.
- Resume failure reasons: invalid token, expired session, insufficient buffer, or transport error.
- Replayed frame count and current resume buffer usage if exposed by the library.
- Operations in `IN_PROGRESS`, `OUTCOME_UNKNOWN`, or timed-out states.
- Idempotency hits, key conflicts, and deduplicated requests.
- Retry rate by route, operation completion time, and reconciliation counts.
- Side effects created per operation ID to detect duplicates.

Logs should link `traceId`, `operationId`, masked or hashed idempotency key, route, and session correlation ID. Never log resume tokens, access tokens, or payloads containing sensitive data. When the client retries, keep business correlation stable so attempts appear as a single intent.

## 13. Design rules

1. Try resuming the current RSocket session before creating a new business request, if resumption is enabled and still available.
2. Treat timeouts or disconnects while a command is in flight as unknown outcomes.
3. Generate an idempotency key before the first send and keep the exact same key and payload for every retry of that intent.
4. Persist operation state and outcomes durably; use unique constraints or atomic operations to handle concurrent requests.
5. Commit side effects and idempotency outcomes in the same transaction when both live in the same database.
6. For external services, use outbox, downstream idempotency keys, and reconciliation; never assume a local transaction spans external systems.
7. Use an operation ID for long-running work so clients can query or watch progress after reconnecting.
8. When resume fails, query status before retrying; never generate a new key to re-run an old command.
9. Protect resume tokens, bound buffers and retention, and account for session state in clustered deployments.
10. Test disconnects right after commit and verify side effects occur only once in business terms.

RSocket resumption continues sessions and recovers frames within retained session/buffer limits. Idempotency and operation state protect side effects when the application must resend commands on a new session. Combining both layers lets clients recover connections while maintaining a single consistent business intent, even if a response is lost after the server commits.
