# REQUEST_N and CANCEL in Interaction Flow Control

## Context: Streams Need Lifecycle Control Mechanisms

RSocket supports asynchronous communication between client and server over TCP or WebSocket. An interaction might exchange just one request-response, or maintain a long-lived stream of payloads such as telemetry, device status, market prices, or realtime control commands.

With data streams, the producer needs to know how many more payloads the receiver wants. If it keeps sending continuously while the receiver cannot keep up, data can pile up in memory and increase latency. The receiver also needs a way to terminate an interaction when the user leaves a screen, cancels an operation, or no longer needs data.

RSocket addresses these two core control needs at the protocol level:

- **REQUEST_N** indicates how many additional payloads the receiver wants from the peer on a stream.
- **CANCEL** indicates the requester wants to cancel the entire ongoing interaction on that stream.

These two frames play different roles. REQUEST_N adjusts data demand while the stream is active; CANCEL ends the interaction. Understanding them properly helps you build RSocket clients and servers capable of load throttling, stopping work on time, and managing resources as stream counts grow.

## 1. Frames and Streams in RSocket

Each RSocket interaction is identified by a **stream ID**. Frames belonging to the same interaction carry the same stream ID so both sides know which stream a payload or control signal refers to.

One RSocket connection can carry multiple streams simultaneously. Therefore, canceling one stream does not mean closing the entire TCP or WebSocket connection. Other streams on the same connection can keep running.

An RSocket frame typically has a header containing stream ID, frame type, and flags; the content after the header depends on the frame type. In the group of frames used to control streams:

| Frame | Frame type ID | Core content | Meaning |
|---|---:|---|---|
| REQUEST_N | **0x08** | Stream ID and quantity N | Requests the peer to send N more payloads |
| CANCEL | **0x09** | Stream ID | Cancels the interaction on the specified stream |
| PAYLOAD | **0x0A** | Data and/or metadata, with NEXT/COMPLETE flags | Carries data or a signal completing one direction |

REQUEST_N and CANCEL are control frames, not business payloads. They do not carry a Reading, DeviceCommand, or application DTO object. REQUEST_N carries a demand quantity; CANCEL only needs to identify the stream to cancel.

In PAYLOAD, the NEXT flag indicates the frame carries a data payload; the COMPLETE flag indicates the sender has finished emitting data in that direction. COMPLETE is a flag on PAYLOAD, not an independent frame. With request-channel, one side can send PAYLOAD with COMPLETE to close its sending direction while continuing to receive data from the peer.

### What Is the Structure of REQUEST_N?

Logically, REQUEST_N contains:

- Stream ID: the stream the receiver wants to throttle.
- Request N: the number of additional payloads the frame sender is ready to accept.

The Request N field is a 31-bit positive integer in the protocol format. N must be greater than 0. One REQUEST_N frame grants N additional sending credits; it does not replace total previously granted demand.

Each PAYLOAD with NEXT sent in the demand-granted direction consumes one credit unit. A PAYLOAD may contain data, metadata, or both; regardless of multiple content fields, it is still one payload frame and consumes one demand unit.

### What Is the Structure of CANCEL?

CANCEL only requires Stream ID. When the requester sends this frame, it notifies the peer that it no longer wants to maintain the interaction on that stream. The peer must stop emitting data for the interaction and cancel corresponding upstream work if possible.

CANCEL is not an empty payload, not an error value, and not a normal completion signal. It is an interaction-cancellation signal.

## 2. REQUEST_N Throttles the Number of Payloads Sent

In streaming communication, the receiver may not process data as fast as the producer generates it. REQUEST_N lets the receiver grant credits according to its consumption capacity.

Suppose a client monitors a sensor. Initially the client is only ready to process two payloads. The server sends at most two payloads per the initial demand. Once processing completes and capacity becomes available, the client sends REQUEST_N with N equal to 3 to request three more payloads.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: REQUEST_STREAM(streamId=1, initialN=2)
    S-->>C: PAYLOAD Reading 1
    S-->>C: PAYLOAD Reading 2
    Note over C: Consumed all 2 credits
    C->>S: REQUEST_N(streamId=1, N=3)
    S-->>C: PAYLOAD Reading 3
    S-->>C: PAYLOAD Reading 4
    S-->>C: PAYLOAD Reading 5
    Note over C: Consumed all 3 new credits
    C->>S: CANCEL(streamId=1)
~~~

The flow above highlights three points:

1. The client grants initial demand directly in the opening REQUEST_STREAM frame via initialN.
2. Each payload sent by the server reduces the server's remaining credit for that stream.
3. When wanting more items, the client sends REQUEST_N to grant additional credit.

initialN is the initial demand carried in REQUEST_STREAM or REQUEST_CHANNEL. REQUEST_N is used to grant additional demand after the interaction has been opened.

### Credit Is Counted by Payload Frame

REQUEST_N counts PAYLOAD frames, not bytes, metadata fields, or seconds. For example, a PAYLOAD with 10 bytes of data and 2 KB of metadata still consumes one credit. Therefore, throttling by frame count does not replace payload size limits.

If each payload is very large, the receiver can still consume significant memory even with a small credit count. Applications must combine flow control with limits on payload size, buffers, and processing rate.

### REQUEST_N Is Additive Demand

Suppose the client has granted 10 credits and the server has sent 4 payloads. If the client sends REQUEST_N with N equal to 5, total available credit increases by 5. The server can now send up to 11 more payloads before needing additional demand.

Do not interpret REQUEST_N(5) as setting total stream demand to 5. It adds five payloads to the previously granted demand.

### What Happens When No Credit Remains?

On a flow-controlled stream, the sender must respect peer-granted demand. Once credits are exhausted, the sender must wait for another REQUEST_N before sending the next PAYLOAD in that direction.

This coordinates production and consumption rates. It helps prevent a fast producer from pushing unbounded data to a slow consumer. However, if the application already maintains an unbounded queue on the producer side, data can still build up before reaching the protocol layer.

## 3. REQUEST_N Across Interaction Models

REQUEST_N is most meaningful for interactions that can emit multiple payloads over time. Not every interaction model needs additional credit grants.

| Interaction model | How interaction opens | Role of REQUEST_N |
|---|---|---|
| Request-response | REQUEST_RESPONSE | Single response; no extra demand grants needed |
| Fire-and-forget | REQUEST_FNF | No response stream; REQUEST_N is not used for responses |
| Request-stream | REQUEST_STREAM with initialN | Requester grants demand for payloads returned by the server |
| Request-channel | REQUEST_CHANNEL with initialN and first payload | Both directions have independent demand; each side can grant extra credit for payloads from the peer |

### Request-stream: Requester Throttles the Response Stream

In request-stream, the requester sends an opening request stating how many initial response payloads it wants to receive. Thereafter, the requester can send REQUEST_N multiple times to grant additional demand.

~~~text
Requester                         Responder
    |                                  |
    | REQUEST_STREAM(initialN = 4)     |
    |--------------------------------->|
    |                                  |
    | PAYLOAD 1                        |
    |<---------------------------------|
    | PAYLOAD 2                        |
    |<---------------------------------|
    | PAYLOAD 3                        |
    |<---------------------------------|
    | PAYLOAD 4                        |
    |<---------------------------------|
    |                                  |
    | REQUEST_N(N = 4)                 |
    |--------------------------------->|
    |                                  |
    | PAYLOAD 5..8                     |
    |<---------------------------------|
~~~

The requester decides when it needs more responses. The responder must track the stream's current demand and only send payloads within that limit.

### Request-channel: Two Directions Have Separate Credits

Request-channel allows both sides to send multiple payloads. Because each side can be both producer and consumer, demand in the two directions must be controlled independently.

When opening a channel, the requester sends a REQUEST_CHANNEL frame containing the opening payload and initialN, expressing initial demand for responses from the responder. If the responder needs more commands from the requester, the responder sends REQUEST_N in the reverse direction. Later, the requester can also send REQUEST_N to ask for more responses from the responder.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_CHANNEL(initialN=2, Command 0)
    S-->>C: PAYLOAD Event 1
    S-->>C: PAYLOAD Event 2
    S->>C: REQUEST_N(N=3)
    C->>S: PAYLOAD Command 1
    C->>S: PAYLOAD Command 2
    C->>S: PAYLOAD Command 3
    C->>S: REQUEST_N(N=2)
    S-->>C: PAYLOAD Event 3
    S-->>C: PAYLOAD Event 4
    C->>S: CANCEL
~~~

You can think of the two directions as two distinct data flows:

- Client → Server: server grants demand with REQUEST_N to receive more commands.
- Server → Client: client grants demand with initialN or REQUEST_N to receive more events.

The opening payload is carried directly inside REQUEST_CHANNEL. Subsequent payloads in each direction must obey the demand granted by the peer for that direction.

### Why Request-Response and Fire-and-Forget Do Not Need REQUEST_N

Request-response has one request and one business response. Fire-and-forget sends a request without opening a response stream. Neither model has a sequence of response PAYLOADs requiring credit-based throttling like request-stream or request-channel.

If a business use case needs multiple results over time, choose request-stream or request-channel instead of trying to repeat request-response.

## 4. CANCEL Terminates an Interaction

A stream may never complete on its own, such as telemetry from an active device. When the client leaves a dashboard page or the user clicks stop monitoring, continuing to emit data wastes resources.

The requester can send CANCEL to cancel the interaction on the corresponding stream.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: REQUEST_STREAM(sensor.readings)
    S-->>C: PAYLOAD Reading 1
    S-->>C: PAYLOAD Reading 2
    S-->>C: PAYLOAD Reading 3
    Note over C: User leaves dashboard
    C->>S: CANCEL(streamId)
    Note over S: Cancel subscription and stop data source if possible
~~~

CANCEL has important characteristics:

- Cancels the interaction identified by the stream ID in the frame.
- Does not close the RSocket connection carrying that stream.
- Does not cancel other streams on the same connection.
- Does not undo already-processed payloads or side effects that have occurred.
- Must be propagated to the upstream publisher or resource so work actually stops.

Cancellation is asynchronous. A payload may already have been sent or be in flight when CANCEL is processed. Therefore, applications should not treat CANCEL as a transactional rollback or a guarantee that no side effect has started.

### CANCEL Differs from COMPLETE and ERROR

These three signals have distinct semantics:

| Signal | Meaning | Situation |
|---|---|---|
| CANCEL | Requester does not want to continue the interaction | User stops watching |
| COMPLETE | One side finishes sending payloads normally | Server finished sending all data |
| ERROR | Interaction terminates due to an error | Unable to read data or process command |

In request-channel, COMPLETE can finish one side's payload-sending direction while the other side continues sending data. That is how one direction of a channel closes. CANCEL cancels the entire stream interaction.

Do not use CANCEL to represent "no more data". If the stream finished sending, complete normally. If an error occurred, emit an appropriate error so the peer can distinguish the cause.

### CANCEL Is Not a Way to Stop Fire-and-Forget

Fire-and-forget does not maintain a response stream for the requester to control via CANCEL. Once the payload has been sent, the requester cannot use CANCEL to revoke business work already started on the server.

If you need the ability to track or stop a long-running job, design a response-bearing interaction—such as request-response returning an operation ID paired with a separate control route—or use request-stream/request-channel as appropriate.

## 5. Lifecycle of a Stream with REQUEST_N and CANCEL

A request-stream typically goes through the following stages:

1. **Open stream:** requester sends REQUEST_STREAM with request payload and initialN.
2. **Emit data:** responder sends PAYLOADs according to available credits.
3. **Grant more demand:** requester sends REQUEST_N when able to receive more.
4. **Continue or finish:** responder keeps emitting, completes normally, or sends an error.
5. **Cancel:** requester sends CANCEL if the interaction is no longer needed.

~~~mermaid
stateDiagram-v2
    [*] --> Open: REQUEST_STREAM
    Open --> Sending: receive initial demand
    Sending --> Waiting: credits exhausted
    Waiting --> Sending: REQUEST_N
    Sending --> Completed: COMPLETE
    Sending --> Failed: ERROR
    Open --> Failed: ERROR
    Waiting --> Failed: ERROR
    Open --> Cancelled: CANCEL
    Sending --> Cancelled: CANCEL
    Waiting --> Cancelled: CANCEL
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

The diagram describes the general lifecycle. In practice, an interaction may end immediately after opening due to an error, or complete before additional REQUEST_N frames are needed.

### Sender's Demand State

To understand flow control, think of the sender as maintaining a credit count for its outbound direction:

- Upon receiving initialN, the sender has initial demand to send.
- Each sent PAYLOAD consumes one credit.
- Upon receiving REQUEST_N(N), the sender adds N credits.
- When credit reaches 0, the sender must wait for more demand.
- When the stream is canceled or ends, the sender stops emitting payloads for that stream.

Credit is per-stream and per-direction state. Never use a single global counter across all streams on a connection.

### Interplay Between Flow Control and Cancellation

REQUEST_N and CANCEL complement each other. REQUEST_N keeps a stream running at the consumer's pace; CANCEL terminates the stream when the consumer has no further interest.

If a client is slow, it can temporarily withhold extra credit. If the client no longer cares about the data, it cancels the stream. Simply withholding credit only pauses the sender; it does not automatically release all stream-associated resources. When deciding to stop permanently, cancel the subscription or send CANCEL so the lifecycle terminates.

## 6. Mapping REQUEST_N and CANCEL to Reactor

In Spring RSocket applications, developers normally work with Mono, Flux, and Subscription rather than manually constructing REQUEST_N or CANCEL frames. The RSocket runtime translates Reactive Streams demand and cancel signals into the corresponding protocol frames.

### Consumers Request Data via Subscription

In Reactive Streams, a subscriber calls request(n) to express how many items it wants to receive. As data is consumed and more is needed, the subscriber can request additional items. Over RSocket, this demand translates into initialN on stream open or REQUEST_N during the interaction.

You do not need to send REQUEST_N manually in ordinary Spring controllers. Let the runtime manage demand through publishers/subscribers and select operators suited to the consumption rate.

### Canceling with Disposable

Example of a client subscribing to receive data:

~~~java
Flux<Reading> readings = requester
    .route("sensor.readings")
    .data(new SensorQuery("sensor-01"))
    .retrieveFlux(Reading.class);

Disposable subscription = readings.subscribe(
    reading -> updateDashboard(reading),
    error -> showConnectionError(error)
);

// When the user leaves the dashboard:
subscription.dispose();
~~~

When the subscription is disposed, Reactor sends an upstream cancel signal. For an RSocket request-stream, the runtime uses this signal to cancel the stream, typically via a CANCEL frame. The server-side publisher receives the cancellation and must stop the underlying data source.

### Automatic Cancellation with take

If the client only needs a finite number of responses, the take operator automatically cancels upstream once enough items are received:

~~~java
Flux<Reading> firstTenReadings = requester
    .route("sensor.readings")
    .data(new SensorQuery("sensor-01"))
    .retrieveFlux(Reading.class)
    .take(10);
~~~

Once 10 items have arrived, take completes the downstream flow and cancels the upstream subscription. On an RSocket stream, the cancel signal is translated by the runtime into CANCEL. This is useful for querying a subset of items from a long stream.

### Observing Cancellation on the Server

~~~java
@MessageMapping("sensor.readings")
Flux<Reading> readings(SensorQuery query) {
    return sensorService.readings(query.sensorId())
        .doOnCancel(() -> logger.info(
            "Client cancelled sensor stream: {}",
            query.sensorId()
        ))
        .doFinally(signal -> metrics.streamEnded(
            query.sensorId(),
            signal
        ));
}
~~~

doOnCancel lets you observe cancellation signals; doFinally runs when the publisher terminates by complete, error, or cancel. If the data source holds sockets, cursors, message broker subscriptions, or other resources, the service must release them when cancellation propagates.

Not every data source stops instantaneously. A blocking call may not react to cancellation; when integrating blocking sources, design timeouts, interrupt mechanisms, or an appropriate explicit stop API.

## 7. Applying This in Request-Channel

Request-channel has two data directions, so both demand and cancellation need attention. Example of a client sending commands and receiving events:

~~~java
Flux<DeviceCommand> commands = commandSource();

Flux<DeviceEvent> events = requester
    .route("device.control")
    .data(commands)
    .retrieveFlux(DeviceEvent.class);
~~~

In this example:

- The client emits commands through the commands publisher.
- The server can grant demand to receive more commands from the client.
- The client receives events via events, and client demand throttles how many responses the server sends.
- When the events subscription is canceled, the entire channel interaction is canceled; the client stops sending commands for that stream.

On the server side, commands can be processed sequentially to preserve order:

~~~java
@MessageMapping("device.control")
Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
    return commands
        .concatMap(deviceService::handle);
}
~~~

If commands were processed concurrently with flatMap, events could be emitted in the completion order of inner operations. Choose the operator based on business ordering requirements.

With channels, do not confuse one side finishing its data emission with the whole interaction ending. If the client sends all commands and completes its input publisher, the server can still emit remaining events. Only when the client cancels the event-receiving subscription is the entire channel interaction canceled.

## 8. Common Design Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Treating REQUEST_N as total payloads allowed | Sender miscalculates remaining credits | Treat each REQUEST_N as additive demand |
| Sending payloads after credits run out | Violates stream flow control | Wait for the peer to grant more demand |
| Sharing credit across all streams | One stream wrongly affects other streams | Track demand per stream and per direction |
| Thinking REQUEST_N bounds bytes | Large payloads can still cause memory pressure | Bound payload sizes separately |
| Not canceling streams when clients leave screens | Server keeps generating data and holding resources | Propagate cancellation or dispose subscriptions |
| Treating CANCEL as rollback | Already-executed side effects may still exist | Design idempotent commands and compensating mechanisms if business logic requires |
| Treating COMPLETE and CANCEL as identical | Loses distinction between normal completion and cancellation | Use COMPLETE to end a sending direction normally, CANCEL to abort the interaction |
| Using CANCEL for fire-and-forget | Cannot revoke already-dispatched work | Use a model with appropriate lifecycle and control capabilities |
| Assuming request-channel has one-way demand | One direction can send too fast | Manage demand independently in both directions |
| Canceling only on the client without freeing server sources | Upstream resources may stay active | Observe doOnCancel/doFinally and close resources properly |

## Conclusion

REQUEST_N and CANCEL are two vital control frames in RSocket. REQUEST_N grants additional demand to receive payloads per stream; each sent payload consumes one credit. CANCEL lets the requester end an interaction when data is no longer needed, instructing the peer to stop related work.

In request-stream, the requester regulates responses using initialN and REQUEST_N. In request-channel, each direction has separate demand because both client and server can emit payloads. When using Reactor and Spring, request(n) and cancel signals are typically mapped by the runtime into protocol frames. Properly designing publisher lifecycles, backpressure, and cancellation helps realtime applications use resources responsibly and respond cleanly when client demand changes.
