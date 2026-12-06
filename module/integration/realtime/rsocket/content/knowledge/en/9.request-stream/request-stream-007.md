# Distinguishing a New Subscription from Resuming an Existing Stream

## Context: Reconnecting Does Not Mean Resuming the Exact Old Stream

RSocket supports request-stream so a client can send one request and receive multiple payloads over time. For example, a dashboard tracking device temperatures, an app receiving price updates, or a monitoring service receiving status events. A stream may run for seconds, hours, or longer depending on business needs.

In practice, a client may lose connectivity, an app may switch networks, a user may leave a screen and return, or a subscription may be canceled due to a timeout. Once connectivity returns, the client must decide whether to open a new stream, continue a recovered RSocket session, or re-subscribe from the last processed data position.

These three actions have different semantics:

- **New subscription:** creates a new request-stream interaction. The server processes the opening request and creates a new stream with a new stream ID.
- **Resuming an RSocket session:** recovers an interrupted RSocket connection/session if both peers support it and still retain the required state. Active interactions can continue on the recovered session.
- **Application-level continuation:** opens a new request-stream while sending a processed cursor or sequence so the server replays data from the appropriate position.

A request-stream does not automatically gain replay capability just because the client reconnects or re-subscribes to a Flux. To continue seamlessly with the right data, the system needs protocol-level resume or an application-level cursor/replay mechanism.

## 1. A Request-Stream Is an Interaction with Its Own Identity

When a client initiates a request-stream, it sends a REQUEST_STREAM frame containing the request payload and initial demand (initialN). The initiator assigns a stream ID to identify that interaction. The server handles the request and emits PAYLOAD frames according to the client's demand.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: REQUEST_STREAM (streamId=1, initialN=4)
    S-->>C: PAYLOAD event 101
    S-->>C: PAYLOAD event 102
    S-->>C: PAYLOAD event 103
    S-->>C: PAYLOAD event 104
    C->>S: REQUEST_N (streamId=1, N=4)
    S-->>C: PAYLOAD event 105
    S-->>C: PAYLOAD event 106
~~~

The stream ID identifies an interaction within an RSocket session. It is not the device ID, business subscription ID, or the last position read by the client.

A request-stream has its own lifecycle:

- Starts when the requester opens the interaction.
- Receives payloads according to granted demand.
- Can continue via REQUEST_N frames.
- Ends normally, ends with an error, or is canceled.
- Cannot be continued after termination as though the interaction were still active.

When a client resends the same route and the same request payload, that is still opening a new interaction. RSocket does not infer that the new request continues a previous stream merely because the request data is identical.

## 2. A New Subscription Creates a New Stream

Suppose a client subscribes to the route sensor.readings to receive telemetry for sensor-01. The initial request may contain the sensor ID and a filter:

~~~java
record SensorQuery(
    String sensorId,
    double minimumTemperature
) {}

Flux<Reading> readings = requester
    .route("sensor.readings")
    .data(new SensorQuery("sensor-01", 20.0))
    .retrieveFlux(Reading.class);
~~~

When the publisher is subscribed to, RSocketRequester initiates a request-stream interaction. The server receives the request, creates a publisher for the route, and begins emitting data according to demand.

If the client re-subscribes to the publisher in a way that triggers a new interaction, the server receives a new request-stream. The new stream has its own stream ID and its own lifecycle, demand, and cancellation.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_STREAM (streamId=1, sensor-01)
    S-->>C: PAYLOAD Reading A
    S-->>C: PAYLOAD Reading B
    Note over C: Connection closes; old stream is no longer maintained
    C->>S: REQUEST_STREAM (streamId=3, sensor-01)
    S-->>C: PAYLOAD Reading A
    S-->>C: PAYLOAD Reading B
    S-->>C: PAYLOAD Reading C
~~~

This example illustrates re-subscribing from the start. If the data source replays history or the query lacks a cursor, the client may re-receive records it has already read. If the source emits only new data, the client may miss events that occurred during the disconnection.

### Same Request Does Not Mean Same Subscription

Two requests with the same sensor ID and filter can still represent two different subscriptions. One request may come from the first user's dashboard; the other from the second user's dashboard. Each interaction can have its own access permissions, demand, and lifecycle.

Do not use identical payloads or old stream IDs to infer that the server should attach a new request to an old subscription. If you need to identify a monitoring session at the business layer, define an explicit subscription ID or cursor.

### Cold Flux vs. Hot Flux on Re-Subscription

Reactor has two common types of publishers:

- **Cold publisher:** creates or executes its own data source whenever each subscriber subscribes. Re-subscribing typically restarts the source from the beginning.
- **Hot publisher:** emits data independently of any specific subscriber. A late-joining subscriber may only receive items emitted from the time it joins.

An RSocket stream is created at the network boundary when its publisher is subscribed to. If the client recreates a request via RSocketRequester, each new subscription opens a new interaction regardless of whether the application's upstream publisher is cold or hot.

Reactor's `share()`, `replay()`, or `cache()` can change how subscribers share data within a single process. They do not automatically provide a durable RSocket session across reconnects, nor do they recover lost frames after a process or connection fails.

## 3. RSocket Session Resume Is a Connection/Session-Level Mechanism

RSocket defines an extension called **Resume** to recover a session when a transport connection is temporarily interrupted. Both client and server must support it, enable it, and retain sufficient session state for the allowed window.

With Resume, the goal is to continue an existing RSocket session. This differs from the client calling a route again to create a new request-stream.

At a high level, the process works as follows:

1. Both peers establish a resume-enabled RSocket session and exchange session identification information.
2. While the session is active, each side stores the state needed to track sent and received protocol data.
3. If TCP or WebSocket disconnects temporarily, the session can be held in memory or a state store per configuration.
4. The client reconnects and sends the resume token along with its received protocol positions.
5. The server confirms the session can continue and both sides re-exchange any necessary frames.
6. Active interactions continue according to the recovered session state.

~~~mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    C->>S: SETUP (resume enabled)
    S-->>C: Session established
    C->>S: REQUEST_STREAM (streamId=1)
    S-->>C: PAYLOAD event 101
    S-->>C: PAYLOAD event 102
    Note over C,S: Transport connection interrupted
    C->>S: Reconnect + RESUME (token, positions)
    S-->>C: RESUME_OK
    S-->>C: Replay unacknowledged frames
    S-->>C: PAYLOAD event 103
    Note over C,S: Old stream continues on recovered session
~~~

Exact resume handshake details depend on the protocol and implementation. The core point is that peers recover the existing session rather than receiving a new REQUEST_STREAM for the same route.

### Resume Token and Protocol Positions

The resume token helps peers identify the session to recover. Positions during resume identify which frames were exchanged or need retransmission in the protocol state.

These are protocol-data positions in the resume mechanism, not business sequence numbers like event 1042 or a partition offset in an event log. Do not use a resume token or frame position as a cursor to query business history.

### Resume Has Time and State Limits

Resume succeeds only while the session remains recoverable. For example, if the server has evicted the session state, the resume buffer has run out of frames needed for replay, the token is invalid, or the session retention period has expired, peers cannot continue the old session.

A successful new connection does not prove the old session was resumed. The client must distinguish a successful resume outcome from having to create a new session and re-subscribe to needed streams.

Resume is also not an indefinite history storage mechanism. It is meant to recover transient transport interruptions within configured session and state-retention policies.

### Resume Is Not Business Replay

Resume can replay unacknowledged protocol frames to restore the exchange stream. It does not replace an application's event store, database, or message log.

If the server emitted an event before disconnection and the application needs to re-query that event after session resume is no longer available, the system still needs replayable business data. Likewise, if the client received a frame without committing business processing, the application needs deduplication when events are replayed or re-subscribed.

## 4. Re-Subscribing from an Application-Level Cursor

If RSocket Resume cannot be used or the session has expired, the application can open a new request-stream and ask the server to emit data starting from the last processed position.

This approach is often called **application-level resume**, cursor-based replay, or sequence continuation. It is an application convention, not automatic RSocket behavior.

For example, each sensor event has a per-device monotonically increasing sequence:

~~~json
{
  "sensorId": "sensor-01",
  "sequence": 1042,
  "temperatureC": 28.4,
  "occurredAt": "2026-11-22T10:15:30Z"
}
~~~

The client has processed and durably stored up to sequence 1042. When reopening the stream, the client sends a query with afterSequence = 1042. The server creates a new request-stream and emits events with sequence greater than 1042.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant L as Event Log
    C->>S: REQUEST_STREAM (afterSequence=1042)
    S->>L: Read events with sequence > 1042
    L-->>S: 1043, 1044, 1045
    S-->>C: PAYLOAD 1043
    S-->>C: PAYLOAD 1044
    S-->>C: PAYLOAD 1045
    Note over C,S: New interaction, resuming data via business cursor
~~~

Example DTOs and Spring route:

~~~java
public record ReadingQuery(
    String sensorId,
    long afterSequence
) {}

public record ReadingEvent(
    String eventId,
    String sensorId,
    long sequence,
    double temperatureC,
    Instant occurredAt
) {}

@Controller
class SensorStreamController {

    private final ReadingEventService eventService;

    SensorStreamController(ReadingEventService eventService) {
        this.eventService = eventService;
    }

    @MessageMapping("sensor.readings")
    Flux<ReadingEvent> readings(ReadingQuery query) {
        return eventService.readAfter(
            query.sensorId(),
            query.afterSequence()
        );
    }
}
~~~

Every route call still creates a new request-stream interaction. The difference is that the request carries a cursor so the server determines which data slice to emit next.

### What Should a Cursor Represent?

A good cursor has clear semantics for the data source:

- A monotonically increasing sequence scoped to a sensor or partition.
- An orderable event ID that can be queried sequentially.
- A partition offset in an event log.
- An opaque server-issued token containing read position and version info.

A plain timestamp is usually unsafe as a cursor. Multiple events can share the same timestamp; clocks between producers can drift; timestamp precision may be insufficient to disambiguate order. When using timestamps, pair them with a stable tie-breaker such as an event ID or sequence.

If data is partitioned by device or tenant, the cursor must clearly specify its scope. Sequence 1042 of sensor-01 is not necessarily related to sequence 1042 of sensor-02.

### Inclusive vs. Exclusive Conventions

The cursor contract must state clearly from which position the server emits:

- afterSequence = 1042 means emit events with sequence greater than 1042.
- fromSequence = 1042 means emit starting with event 1042 onward.

Both conventions work, but producer and consumer must agree. If the client stores the last committed sequence as 1042, querying with `sequence > 1042` is common.

### Save the Cursor After Durable Processing

The client should advance the cursor only after the event has been processed per business requirements and needed results are committed. If the client saves the cursor first and crashes before processing the event, the next subscription will skip that event.

A safe sequence:

1. Receive event with sequence 1043.
2. Check whether the event has already been processed.
3. Perform the business update.
4. Commit the result and the processed sequence in the same transaction if they share the same database.
5. After commit, request or acknowledge the next batch of data per consumer policy.

If processing and storing the cursor cannot share a transaction, use the event ID for deduplication and maintain a reconciliation process.

## 5. Replay Can Produce Duplicate Data

When a client loses connectivity, the server may have sent event 1043 before the client persisted its processing state. The client re-subscribes from cursor 1042 and receives event 1043 a second time.

This is acceptable behavior if the consumer uses at-least-once processing with deduplication. Never assume a cursor or reconnect automatically provides exactly-once processing.

One implementation approach stores processed event IDs or sequences:

~~~java
@Transactional
public void handle(ReadingEvent event) {
    if (processedEventRepository.existsByEventId(event.eventId())) {
        return;
    }

    readingRepository.updateLatestReading(
        event.sensorId(),
        event.temperatureC()
    );

    processedEventRepository.save(event.eventId());
    cursorRepository.advance(
        event.sensorId(),
        event.sequence()
    );
}
~~~

This example assumes saving data, marking the event, and advancing the cursor occur within one database transaction. If the event is redelivered, the consumer recognizes the processed event ID and does not repeat side effects.

If an event triggers side effects in an external system, use idempotency at the target system or outbox/inbox patterns with reconciliation. A local transaction does not guarantee exactly-once across the network.

### Do Not Advance the Cursor Past Uncommitted Events

Suppose a client receives events 1043 and 1044. If 1044 finishes processing before 1043 due to parallel execution, the client cannot simply save cursor 1044 and skip 1043. The cursor must represent a contiguous safely processed position, or the consumer must track completed sequences and advance the high-water mark only when no gaps remain.

For streams requiring ordering, sequential processing is simpler. If processing in parallel for higher throughput, design ordered offset commits or per-partition commits.

## 6. Combining Snapshots with Streams to Catch Up to Current State

Not every application needs to replay full history. A dashboard may only need the latest state and then receive ongoing updates. In that case, a common pattern fetches a consistent snapshot and cursor, then opens a stream from that cursor.

For example:

1. The server returns the device snapshot and high-watermark sequence H from a single consistent view.
2. The client renders the snapshot.
3. The client opens a request-stream with afterSequence = H.
4. The server emits events newer than H.
5. The client updates state in order.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant DB as State + Event Log
    C->>S: Request snapshot
    S->>DB: Read state and high-watermark H
    DB-->>S: Snapshot, H=1042
    S-->>C: Snapshot + cursor 1042
    C->>S: REQUEST_STREAM(afterSequence=1042)
    S->>DB: Read events > 1042 and tail new events
    DB-->>S: Event 1043...
    S-->>C: PAYLOAD 1043...
~~~

Crucially, the snapshot and high-watermark must be consistent. If the server reads the snapshot first and fetches H at a different point in time, events occurring between the two reads can be missed. Use a transaction snapshot, log offset, or equivalent mechanism to establish an exact boundary.

### When the Cursor Is Too Old

An event log may retain data only for a limited window. If a client returns after its cursor falls outside retention, the server cannot emit all missing data.

The server should return a clear business error or status such as CURSOR_EXPIRED/RESYNC_REQUIRED per the contract. The client then fetches a fresh snapshot and re-subscribes from the new high-watermark. Never silently skip missing ranges if business rules require complete event coverage.

## 7. Choosing a Recovery Strategy by Situation

No single mechanism fits every kind of interruption.

| Situation | Appropriate Action | Condition |
|---|---|---|
| Client opens dashboard for the first time | Subscribe to a new request-stream | No cursor yet or history not needed |
| Client canceled stream because data was no longer needed | End stream; subscribe anew when needed again | Old stream was canceled |
| Temporary transport loss, RSocket session still valid | Try session Resume | Resume is supported and session state is still valid |
| Session resume fails or expires | Open a new request-stream from application cursor | Server supports cursor replay/query |
| Client needs current state, not full history | Fetch snapshot then stream from high-watermark | Snapshot and cursor are consistent |
| Event log has purged the old cursor | Require resync via snapshot or another recovery flow | Clear retention policy exists |
| Client only needs new data from subscription time | Open a new live stream | Business rules allow skipping prior history |

### Deciding by Data Type

- **Telemetry needing only the latest value:** snapshot plus live stream or new subscription with a latest policy may suffice.
- **Order events requiring completeness:** durable cursor and replay from an event log are usually needed.
- **Market prices:** fetch an order book snapshot and receive new updates from a consistent sequence.
- **Device control commands:** use command IDs/idempotency and query command status before retrying uncertain commands.
- **User notifications:** store read notification IDs or offsets to prevent missed items and handle duplicates.

## 8. Security and Cursor Ownership

Cursors can reveal read positions or allow re-querying data. The server should never trust client-supplied cursors without validation.

Key principles:

- Authenticate and authorize the caller on every new subscription.
- Bind cursors to the tenant, user, device, or permitted data scope.
- Verify the cursor belongs to the right route and stream type.
- Use opaque or signed cursors if clients must not alter sequence values.
- Set cursor expiration and define clear behavior when expired.
- Do not embed secrets or sensitive data directly in cursors if they may appear in logs or telemetry.
- Rate-limit replay so one client cannot request excessively large historical reads.

Protocol-level resume tokens must also be protected under session policies. Do not treat those tokens as business identity or a substitute for application authentication/authorization.

## 9. Testing New Subscriptions, Resume, and Application Replay

Tests should confirm each action has the right semantics and neither drops nor duplicates data outside policy.

| Scenario | Expected Outcome |
|---|---|
| First subscription to route | Creates a new interaction and receives data per initialN |
| Re-subscribing after stream completed | Creates a new interaction |
| Re-subscribing after client canceled | Creates a new interaction; old stream is not revived |
| Reopening same route without cursor | Follows source policy: live-only or replay from beginning |
| Reopening with afterSequence = H | Emits only data after H per exclusive convention |
| Sending the same cursor multiple times | Duplicates may arrive; consumer deduplicates by event ID/sequence |
| RSocket Resume succeeds | Session and active interactions continue from saved state |
| Resume token expired or session state lost | Resume fails; app falls back to new subscription via cursor if supported |
| Cursor outside retention window | Server requests resync rather than silently dropping data |
| Snapshot and high-watermark | No gap between snapshot and subsequent stream |

### Testing a Cursor-Reading Service

Example using StepVerifier to verify the exclusive afterSequence convention:

~~~java
@Test
void resumesAfterLastCommittedSequence() {
    Flux<ReadingEvent> result =
        eventService.readAfter("sensor-01", 1042);

    StepVerifier.create(result)
        .expectNextMatches(event -> event.sequence() == 1043)
        .expectNextMatches(event -> event.sequence() == 1044)
        .verifyComplete();
}
~~~

This is a unit test for cursor-reading logic. Complement it with integration tests against a real event store to verify ordering, retention, expired cursors, and events emitted concurrently while the client subscribes.

### RSocket Integration Testing

For RSocket, also test:

- Each new route invocation gets a new interaction and stream ID.
- CANCEL ends the old stream and releases the source subscription.
- When Resume is enabled, simulate transport disconnection and recovery while session state is valid.
- When Resume fails, the client does not assume the old stream remains active.
- Application replay opens a new stream and sends the right cursor.
- Replayed events cause no duplicate side effects in the consumer.
- Access permissions are still checked when clients resume or re-subscribe.

Not every RSocket client/server or Spring configuration enables Resume by default. Check implementation support and configuration, then test on the exact transport and library version deployed.

## 10. Common Mistakes

| Practice | Consequence | Solution |
|---|---|---|
| Calling the same route again assuming it is the old stream | Server creates a new interaction | Use Resume or a business cursor |
| Using old stream ID as a cursor | Protocol ID does not represent data position | Use sequence/event ID/offset |
| Assuming reconnect always resumes | Session may have expired or Resume may be unsupported | Check resume outcome and have a fallback |
| Using resume token as an event cursor | Confuses protocol state with business position | Manage the two token types separately |
| Using only timestamp to continue | Can duplicate or miss concurrent events | Use sequence or timestamp with a tie-breaker |
| Saving cursor before processing event | Crash can lose the event | Commit processing before advancing cursor |
| Parallel processing while saving highest sequence | Can skip unfinished earlier events | Commit contiguous high-water mark or process sequentially |
| Replay without deduplication | Side effects may repeat | Use event IDs and idempotent handling |
| Not checking retention | Client requests cursor whose data is gone | Return status requiring resync |
| Inconsistent snapshot and cursor | Can create data gaps | Fetch snapshot and high-watermark at the same boundary |
| Sharing a Flux and treating it as a durable subscription | Data loss when process or session drops | Use an event store and durable cursor |
| Trusting client-supplied cursors | Could query data outside permitted scope | Validate, sign, or bind cursor to caller |

## Conclusion

A new subscription, resuming an RSocket session, and continuing from a business cursor are three distinct operations. A new subscription creates a new request-stream interaction with a new stream ID and lifecycle. Resume restores an RSocket session that still holds state, if both peers support it and the session has not expired. Application replay opens a new stream while asking the server to emit data from a saved cursor.

For data needing only current state, a snapshot plus a new stream may suffice. For events requiring completeness, use durable sequences or cursors, an event log with retention, deduplication, and resync rules. Always persist cursors after durable processing, secure cursors to the caller's identity, and test both successful and failed resume cases.

RSocket provides streaming primitives and a session-level resume extension. Accurately recovering business progress and processed data still must be designed at the application layer.
