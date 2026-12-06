# Distinguishing Transport Reliability, Session Resumption, and Durable Storage

## Lesson Objectives

An RSocket connection can deliver frames reliably while the transport is active, can resume a session after a brief interruption if resumption is enabled, and can still lose a business command if the application has not persisted that command to durable storage. These three capabilities solve three different layers of problems.

After this lesson, you will be able to:

- Distinguish TCP-layer acknowledgement, the RSocket frame lifecycle, and business acknowledgement.
- Explain how RSocket session resumption helps continue an interrupted connection.
- Recognize the limits of the resume buffer and in-memory session state.
- Design durable storage using a database, inbox/outbox, or message broker.
- Handle unknown outcomes when the client loses connection after the server has executed the business operation.
- Use idempotency keys, command IDs, sequences, and business state to avoid duplicate side effects.
- Combine reconnect, resumption, retry, and durable delivery into a controllable workflow.

## Three Different Reliability Layers

When calling a realtime system "reliable", you must ask precisely which layer protects the data. RSocket runs on a transport such as TCP or WebSocket, manages sessions and streams, while business logic resides in the application and storage systems.

~~~mermaid
flowchart TB
    A[Business reliability]
    A --> B[Durable storage]
    B --> C[Database / Outbox / Broker / Inbox]
    A --> D[RSocket session resumption]
    D --> E[Resume token and frame buffer]
    A --> F[Transport reliability]
    F --> G[TCP or WebSocket]
~~~

| Layer | Question addressed | Typical mechanism | What is not guaranteed |
|---|---|---|---|
| Transport | Do bytes/frames cross an active connection? | TCP reliability, WebSocket framing, transport error checking | That the server has processed or committed the business operation |
| RSocket session | Can a session continue after a brief interruption? | RSocket resumption, resume token, and buffer | That data survives a restart or is stored durably |
| Business | Do commands and results survive process/server failures? | Database transaction, inbox/outbox, durable broker, idempotency | End-to-end exactly-once if systems do not coordinate transactions |

Do not use a single word "acknowledged" for all three layers. A TCP ACK, the completion of a stream, an `ACCEPTED` response, and a committed transaction are different events.

## Transport Reliability: TCP ACK Is Not Business Acknowledgement

TCP provides an ordered byte stream and retransmits lost segments while the connection is still recoverable. A TCP ACK indicates that the receiving TCP stack has received a range of bytes. It does not prove:

- That the server application has read those bytes.
- That RSocket has decoded and accepted the frame.
- That the Spring handler has been invoked.
- That the database has committed the change.
- That a background task has completed.

For example, a client sends an order creation command. TCP may acknowledge that all bytes of the frame have arrived at the server machine. Immediately afterward, the server process terminates before the handler writes the order to the database. The client saw the TCP ACK, yet the order does not exist.

Similarly, WebSocket runs over TCP with framing and preserves data ordering, but completion of a WebSocket send is not proof that the server has committed the business operation either.

### RSocket request completion also has its own scope

Interaction types have different semantics:

- **Request-response:** the responder emits at most one response. If the handler commits the transaction before returning the response, the response can be used as a business acknowledgement. If the handler returns the response before committing or only confirms that the work was queued, that meaning must be clearly documented.
- **Fire-and-forget:** the requester receives no business response. Completion of the sending publisher does not prove that the server processed the request successfully.
- **Request-stream:** the response `Flux` emits multiple payloads; completion indicates that the response stream ended normally, not by itself that every event was stored durably.
- **Request-channel:** the two directions can complete independently. Completing one direction is not a commit confirmation for every command sent.

If you need confirmation that the server received a command, define an application-layer acknowledgement. If you need confirmation that it committed, emit the status after the transaction commits successfully.

## Continuing an RSocket Session with Resumption

RSocket has a resumption extension that allows two peers to continue a session after a temporary transport interruption. Instead of creating a brand-new session, the peer reconnects and exchanges resume information to identify the old session and the frame position already exchanged.

Key components:

- **Resume token:** identifies the session that the peer wants to continue.
- **Resume position:** the position in the frame stream used to determine already-received data and what needs to be replayed.
- **Resume buffer:** holds the frames needed so they can be retransmitted after the connection interruption.
- **Session state:** the protocol state that must be retained for the peers to continue exchanging frames.

~~~mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    C->>S: SETUP (resumable session)
    S-->>C: Session ready
    C->>S: REQUEST / PAYLOAD
    Note over C,S: Transport interrupted
    C->>S: RESUME (token + position)
    S-->>C: RESUME_OK
    Note over C,S: Resume session, replay missing frames
    C->>S: Subsequent REQUEST / PAYLOAD
~~~

Resumption only works when both peers and the transport implementation support it and are configured appropriately. Important limitations include:

- The old session must still be retained by the peer.
- The resume token must identify the exact session.
- The buffer must still hold enough data to retransmit.
- The interruption duration must not exceed the session retention time.
- Both peers must have compatible protocol state to continue.

If the peer has already evicted the session state, the process restarted and lost the resume buffer, or the buffer no longer holds enough data, resume may fail. The application then needs to establish a new session and recover business state via its own mechanism.

### Resumption is not durable storage

The resume buffer is typically state serving session continuity, not a business datastore. An in-RAM buffer must not be treated as a durable queue.

| Scenario | Can resumption help? | Is durable storage needed? |
|---|---|---|
| Brief Wi-Fi flicker, process still alive | Yes, if session and buffer are still valid | Not necessarily for transient data |
| TCP connection reset while both peers still hold session state | Possibly | Depends on business requirements |
| Server process restarts and loses in-RAM session state | Usually cannot resume the old session | Yes, if commands/results must survive |
| Client restarts and loses unsent data in RAM | Cannot recover that data via server resume alone | Yes, on the client or a durable producer |
| A request committed but the response was lost | Resume may recover the frame if still in buffer; does not replace business status check | Idempotency/status is needed when outcome is unclear |

Resumption reduces disruptions and the need to reopen interactions. It does not replace transactions, outbox, inbox, a broker, or replay mechanisms from an event store.

## Three Types of Business Acknowledgement to Define Clearly

Applications should name states according to what actually happened:

| State | Exact meaning | When can it be returned? |
|---|---|---|
| RECEIVED | Server received the payload into memory or handler | After basic decoding/validation |
| ACCEPTED | Server recorded the command into a durable queue or transaction | After a successful durable write/commit |
| COMPLETED | Business work executed and the result committed | After the business transaction finishes |

Do not use `ACCEPTED` if the server only placed the command into an in-RAM queue. If the process crashes, the command can be lost. Define clearly which database, broker, or durable storage "accepted" means it was saved to.

An `ACCEPTED` response from request-response only carries durable value if the handler emits the response after the storage operation has committed. For example:

~~~java
record SubmitCommand(
    String commandId,
    String accountId,
    long amount
) {}

record CommandReceipt(
    String commandId,
    String status
) {}

@MessageMapping("payments.submit")
Mono<CommandReceipt> submit(SubmitCommand command) {
    return paymentCommandService.persist(command)
        .map(saved -> new CommandReceipt(
            saved.commandId(),
            "ACCEPTED"
        ));
}
~~~

In this example, `persist()` must complete after commit. If it only writes to an in-memory queue, the response cannot be interpreted as a durable acceptance confirmation.

## Durable Storage: Database, Outbox, and Broker

When a command must survive restarts, write it to durable storage before acknowledging receipt.

There are several options:

- **Database transaction:** suitable when the business change and command state reside in the same database.
- **Transactional outbox:** writes the business change and the event to be emitted in the same transaction; a background publisher sends the outbox out to RSocket or a broker.
- **Inbox/deduplication table:** records processed commands/events to eliminate duplicate deliveries.
- **Durable message broker:** persists messages on durable storage, supporting consumer acknowledgement and redelivery as configured.
- **Event store:** stores a sequenced stream of events for replay or state reconstruction.

RSocket is a realtime communication protocol; it does not provide a durable broker or business transaction log by itself.

### Transactional Outbox pattern

Suppose a service updates an order status and needs to emit an `OrderPaid` event to another service. If it writes to the database and then sends over RSocket separately, a failure window opens:

1. Database commits successfully.
2. Process crashes before sending over RSocket.
3. Order status has changed, but the receiving service never sees the event.

If it sends over RSocket first and commits to the database afterward, the opposite failure can happen: the consumer processes the event while the source transaction rolls back.

Transactional Outbox closes this failure window by writing the business state and the outbox record within the same transaction:

~~~mermaid
sequenceDiagram
    participant A as Order Service
    participant DB as Database
    participant P as Outbox Publisher
    participant R as RSocket Consumer
    A->>DB: BEGIN
    A->>DB: UPDATE orders
    A->>DB: INSERT outbox event
    A->>DB: COMMIT
    P->>DB: Read unsent events
    P->>R: Send event via RSocket
    R-->>P: ACK saved/accepted
    P->>DB: Mark event as sent
~~~

An outbox table typically has these fields:

| Field | Purpose |
|---|---|
| event_id | Unique ID of the event |
| aggregate_id | Order or aggregate ID |
| sequence | Order of the event within the aggregate |
| event_type | Event type |
| payload | Serialized event content |
| created_at | Creation timestamp |
| published_at | Timestamp when the publisher confirmed delivery |
| status / attempts | Status and attempt count |

The publisher reads unsent records, retries on error, and marks them sent after receiving an appropriate acknowledgement. If the process crashes after the consumer processes the event but before the publisher marks it published, the event may be resent. Therefore, the consumer must be idempotent.

If the publisher needs to know that the consumer has durably saved the event, use a request-response with a receipt or an equivalent acknowledgement contract. Fire-and-forget does not provide a business response for the publisher to confirm durable acceptance. If a request-response times out after the consumer has committed its inbox, the publisher resends the same `event_id`; the consumer detects the duplicate and returns the existing receipt.

Example flow for sending and receiving a receipt:

~~~java
Mono<Void> publish(Event event) {
    return requester
        .route("events.accept")
        .data(event)
        .retrieveMono(ConsumerReceipt.class)
        .flatMap(receipt -> {
            if (!receipt.accepted()) {
                return Mono.error(
                    new EventNotAcceptedException(event.eventId())
                );
            }
            return outboxRepository.markPublished(event.eventId());
        });
}
~~~

This snippet is a sketch; `markPublished` only runs after receiving a receipt that signifies the consumer has committed. The publisher also needs to keep the outbox record if the response errors or times out so the next scan can resend with the same event ID.

### Inbox pattern and idempotent consumer

The consumer saves the processed event ID together with the business change in one transaction:

~~~java
@Transactional
public ProcessingResult handle(OrderPaid event) {
    // Atomic INSERT protected by a UNIQUE constraint on event_id.
    if (!inboxRepository.insertIfAbsent(event.eventId())) {
        return ProcessingResult.DUPLICATE;
    }

    orderProjection.apply(event);

    return ProcessingResult.APPLIED;
}
~~~

`insertIfAbsent` represents an atomic insert operation protected by a unique constraint on `event_id` (for example, `INSERT ... ON CONFLICT DO NOTHING`). Do not use an unprotected pair of `SELECT exists` followed by `INSERT`: two concurrent consumers can both observe that the event does not exist yet. Writing the inbox and updating the projection must be in the same transaction. If updating the projection fails, the transaction rolls back the inbox record too so the event can be retried.

If the consumer needs to send an `ACCEPTED` response, only return it after the transaction saving the inbox and updating the required state has committed. The outbox publisher only marks the event as accepted by the consumer after that acknowledgement.

## At-Most-Once, At-Least-Once, and Exactly-Once

Delivery guarantee terms need to be tied to a specific scope:

| Guarantee | Meaning | Trade-off |
|---|---|---|
| At-most-once | No resend after a single attempt | Messages may be lost if an error occurs |
| At-least-once | Retry until acknowledged per policy | Duplicates may be received |
| Effectively-once | Duplicates may arrive, but deduplication ensures side effects apply only once per key | Requires idempotency and state persistence |
| End-to-end exactly-once | All components coordinate so a business action occurs strictly once | Very difficult across independent systems; usually requires specialized transactions or protocols |

Do not claim that RSocket or TCP provides exactly-once for business operations. A lost response leaves the client unsure whether the server committed. A retry can cause duplicate side effects if the server does not recognize the previous command.

In many systems, the practical goal is at-least-once delivery combined with an idempotent consumer to achieve an effectively-once effect.

## Failure Window: Request Sent but Response Lost

This is the most important scenario when designing retries.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    participant DB as Database
    C->>S: Submit commandId=cmd-42
    S->>DB: Commit payment
    DB-->>S: Commit OK
    Note over S,C: Connection lost before response
    C->>C: Unknown whether command committed
    C->>S: Retry commandId=cmd-42
    S->>DB: Check commandId
    DB-->>S: Already processed previously
    S-->>C: Return stored receipt
~~~

The client observes a timeout or connection error, yet cannot deduce that the server did not execute the command. This state is called **unknown outcome**.

How to handle it:

1. Every business command has a stable command ID/idempotency key.
2. The client keeps that same ID across all retries.
3. The server stores the ID and processing result inside a transaction.
4. If the same ID arrives again, the server returns the stored receipt/result instead of executing the side effect again.
5. If the client still does not know the outcome, provide a status query route by command ID.

Example idempotent handler:

~~~java
@MessageMapping("payments.submit")
Mono<PaymentReceipt> submit(PaymentCommand command) {
    return paymentService.submitIdempotently(
        command.commandId(),
        command
    );
}
~~~

`submitIdempotently()` must check and record the command ID atomically. Checking first with a `SELECT` and then running `INSERT` without a protecting unique constraint or transaction still leaves a race condition when two duplicate requests arrive concurrently.

## Choosing an RSocket Interaction Type Based on Required Confirmation

| Need | Suitable interaction | What to add |
|---|---|---|
| Send best-effort telemetry | Fire-and-forget | Accept loss or add a durable buffer if needed |
| Send command and receive committed receipt | Request-response | Handler returns only after durable commit |
| Send command then track progress | Request-response for job ID, then request-stream | Persist job state and replay/cursor |
| Exchange commands and events bidirectionally | Request-channel | Command ID, sequence, durable inbox/outbox if needed |
| Broadcast events to multiple consumers | RSocket or broker depending on architecture | Durable subscription/retention if replay is needed |

Fire-and-forget can be suitable for signals that may be dropped. For payment commands, order creation, or access permission changes, clear acknowledgement semantics and durable state persistence are required.

A common pattern for long-running tasks:

1. Client sends request-response `jobs.submit`.
2. Server writes the job and command ID to the database and commits.
3. Server returns `ACCEPTED` along with the job ID.
4. Client opens request-stream `jobs.watch` to receive progress updates.
5. If disconnected, the client reconnects/resumes if possible; if the session is gone, it queries or resubscribes by job ID and cursor.

## Replay and Sequence for Business Streams

When a stream can be interrupted longer than the session retention duration, the application needs the ability to resume from a business position.

An event can take the form:

~~~java
record DomainEvent(
    String aggregateId,
    long sequence,
    String eventId,
    String eventType,
    String payload
) {}
~~~

The client stores the last processed sequence. When reopening the stream, it sends a cursor to request events after that sequence:

~~~java
record EventSubscription(
    String aggregateId,
    long afterSequence
) {}

Flux<DomainEvent> events = requester
    .route("orders.events")
    .data(new EventSubscription("order-42", lastSequence))
    .retrieveFlux(DomainEvent.class);
~~~

The server reads events from an event store or durable log and emits from the next sequence. If the client receives an already-processed event again due to a lost acknowledgement, the event ID or sequence enables deduplication.

Define clearly:

- Does the sequence increment per aggregate, per partition, or system-wide?
- Is it guaranteed to have no gaps?
- How long is event retention?
- If the cursor is too old, does the server return an error, a snapshot, or restart?
- At what point does the client commit the processed sequence?

Do not update the cursor before the event's side effect has committed. If you save the cursor first and the process crashes before updating the business state, the event will be skipped on replay.

## How Do Reconnect, Resume, and Durable Replay Work Together?

The three strategies can be ordered by interruption duration:

| Situation | Preferred mechanism |
|---|---|
| Connection is still active | Continue exchanging on the current session |
| Brief transport loss, session state still retained | Try RSocket resumption |
| Resume fails or session expired | Reconnect and create a new session |
| Need to recover commands/events across a process restart | Read durable outbox, inbox, or event store |
| Command outcome is unknown | Query by command ID or perform idempotent retry |
| Client missed events longer than session retention | Replay from business cursor if events are still retained |

Overall workflow:

~~~mermaid
flowchart TD
    A[Transport interrupted] --> B{Resume session still valid?}
    B -->|Yes| C[Try RSocket RESUME]
    C -->|Succeeded| D[Continue session]
    C -->|Failed| E[Create new session]
    B -->|No| E
    E --> F[Recover commands/jobs/events from storage]
    F --> G[Deduplicate by ID/sequence]
    G --> H[Continue business workflow]
~~~

Resumption optimizes continuity at the session layer. Durable replay is the recovery mechanism at the business layer. Both can be used together: try resume first to minimize disruption, then fall back to durable replay if the old session is gone.

## Planning Durable Storage

Not every payload needs to be stored durably. Classify by the consequence if data is lost:

| Data type | What if lost? | Recommended policy |
|---|---|---|
| Mouse movement, high-frequency telemetry | Losing some samples is acceptable | Best-effort, coalesce, or bounded drop |
| Ephemeral UI state | Can be reconstructed from a snapshot | Reconnect and fetch a fresh snapshot |
| Order creation / payment commands | Has side effects and business obligations | Durable command record, idempotency, receipt |
| Order status events | Consumers need replay and cannot miss updates | Outbox/event log, sequence, and retention |
| Long-running jobs | Must remain trackable after client leaves | Persist job state, job ID, and event history |

Set appropriate retention. Storing all telemetry indefinitely increases storage cost and makes replay harder to manage. Conversely, purging outbox records or events too early can prevent offline consumers from catching up.

## Testing Reliability Across Failure Points

To validate the design, test stopping connections or processes at each window:

1. Client disconnects before the request is sent.
2. Request is received by TCP, but the server has not invoked the handler yet.
3. Handler has started, but has not committed yet.
4. Database committed, but the response has not reached the client.
5. Consumer committed inbox, but the returning acknowledgement was lost.
6. Publisher received acknowledgement, but crashed before marking the outbox event sent.
7. Session resume buffer is full or session expired.
8. Server restarts and loses in-memory resume state.
9. Client replays from an old cursor, causing events to be resent.
10. Two copies with the same command ID arrive concurrently.

Each test must assert against the database or durable store, not just logs or the response `Flux`. Verify how many times the side effect occurred, the command status, event IDs, sequences, and replay capability.

## Observability and Operations

Metrics to track:

- Number of dropped connections and successful/failed resumes.
- Number of expired sessions or insufficient resume buffers.
- Number of commands in `RECEIVED`, `ACCEPTED`, `PROCESSING`, `COMPLETED`, or `FAILED` states.
- Depth and age of the outbox queue.
- Publish retry counts and unacknowledged event counts.
- Number of duplicates eliminated by inbox/idempotency.
- Consumer lag and sequence gaps.
- Rate of commands with unknown outcomes after timeout.
- Time from durable acceptance to completion.

Logs should include connection/session ID, stream ID, command ID, event ID, aggregate ID, and sequence when appropriate. Do not use stream ID as a long-term business ID: stream ID only has meaning within an RSocket session and can change when a new interaction is created.

## Design Checklist

Before declaring an RSocket flow to have business reliability, answer:

1. Does "sent" mean TCP received bytes, peer received frame, handler received request, or database committed?
2. Does the client receive acknowledgement at `RECEIVED`, `ACCEPTED`, or `COMPLETED`?
3. If transport breaks after commit but before response, which ID does the client use to look up the result?
4. Is RSocket resumption enabled on both sides with sufficient buffer/session retention?
5. What happens when a process restart wipes session state?
6. Which commands/events must be stored durably?
7. Is there a Transactional Outbox or durable broker for emitted events?
8. Does the consumer have an inbox or unique idempotency key to prevent duplicate processing?
9. Do streams have sequences/cursors and a replay policy?
10. Have the failure windows been tested against actual database state?

Transport reliability gets bytes to the peer over an active connection. RSocket resumption continues a session when an interruption remains within the retained state limits. Durable storage protects commands and results across process or host failures. Only by combining meaningful acknowledgements, outbox/inbox, idempotency, and sequenced replay can an RSocket application meet business reliability requirements instead of relying solely on a stable network connection.
