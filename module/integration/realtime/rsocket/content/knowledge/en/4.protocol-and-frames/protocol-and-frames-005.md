# PAYLOAD and the NEXT, COMPLETE, and FOLLOWS Flags

RSocket uses frames to exchange data over a communication session. Among them, **PAYLOAD** is the frame that carries a stream payload: a payload can contain data, metadata, or both. Three flags—**NEXT**, **COMPLETE**, and **FOLLOWS**—determine how the receiver interprets this frame: whether there is a new item, whether the stream direction has ended, and whether the current payload has further fragments.

Understanding these three flags helps you read protocol traces, handle stream lifecycles properly, and avoid confusing the end of a payload, the end of a stream direction, and the completion of a fragmented payload transfer. This content is scoped to the RSocket protocol for asynchronous, bidirectional, reactive communication over transports like TCP or WebSocket.

## 1. Where Does the PAYLOAD Frame Fit in the Protocol?

Every RSocket frame shares a common header containing **Stream ID**, **Frame Type**, and **Flags**. Stream ID identifies the interaction the frame belongs to; Frame Type indicates the operation; Flags add control information specific to that frame type.

PAYLOAD has Frame Type **0x0A**. Following the header is the payload content, consisting of optional metadata and data. A PAYLOAD frame belongs to a specific stream, so its Stream ID must identify an active interaction.

Distinguish two concepts:

- **Payload** is the content object an application sends or receives, typically consisting of data and metadata.
- **PAYLOAD frame** is the protocol frame unit used to transfer a payload or signal stream state.

Interaction-initiating frames such as REQUEST_RESPONSE, REQUEST_STREAM, REQUEST_CHANNEL, or REQUEST_FNF carry the initial request. After the interaction is established, PAYLOAD frames are typically used to send subsequent stream elements or responses. For example, the requester initiates REQUEST_STREAM; the responder then sends PAYLOAD frames containing each result.

### General Structure

~~~text
+-------------------------------+
| Stream ID                     |
+-------------------------------+
| Frame Type = PAYLOAD (0x0A)   |
| Flags: M | F | C | N          |
+-------------------------------+
| Metadata (if present)         |
+-------------------------------+
| Data                          |
+-------------------------------+
~~~

Flag bits are defined within the header's 10-bit Flags field. Bits not defined for the frame type in question must be sent as 0 and must not be interpreted as PAYLOAD flags.

## 2. Data and Metadata in PAYLOAD

PAYLOAD can contain two kinds of content:

- **Data:** business data, such as JSON, strings, byte arrays, or codec-encoded data.
- **Metadata:** accompanying descriptive or control information, such as route, MIME type, tracing info, or authentication data per application convention.

The **M (Metadata)** flag has bit mask **0x100**. When M is set, the frame includes a metadata section encoded with a length field per protocol format. Data follows the metadata section. When M is not set, the frame has no metadata section; the remaining content is data.

Metadata does not replace data and does not carry authentication meaning on its own. Both peers must agree on encoding, MIME type, and how metadata is interpreted. The receiving side must still validate received data before using it.

An important point: a payload can have empty data and still be a valid item. Therefore, you cannot determine whether a new event arrived simply by checking data length. The NEXT flag indicates there is a payload to deliver to the application layer.

## 3. Meaning of the Three Core Flags

The three flags NEXT, COMPLETE, and FOLLOWS have distinct responsibilities. NEXT and COMPLETE describe Reactive Streams payload/stream semantics; FOLLOWS describes frame-level fragmentation.

| Flag | Bit mask | Meaning |
|---|---:|---|
| NEXT (N) | 0x20 | New payload present; receiver emits an event equivalent to onNext(payload) |
| COMPLETE (C) | 0x40 | This stream direction is complete; receiver emits an event equivalent to onComplete() |
| FOLLOWS (F) | 0x80 | Another fragment of the same payload follows |

How to remember them:

- **NEXT:** there is a new item to deliver to the application.
- **COMPLETE:** the sender has finished emitting data on its stream direction.
- **FOLLOWS:** the current payload has not finished transmitting at the frame layer; more fragments follow.

FOLLOWS does not mean the stream will have more business elements. It only indicates that the current payload has remaining parts. Conversely, COMPLETE pertains to the stream direction's lifecycle, not the completion state of an individual fragment.

## 4. Combinations of NEXT and COMPLETE

In a PAYLOAD frame, NEXT and COMPLETE yield three meaningful combinations. Having both cleared is invalid for PAYLOAD.

| NEXT | COMPLETE | Application-layer meaning |
|---:|---:|---|
| 1 | 0 | Deliver a new payload; stream remains open |
| 1 | 1 | Deliver the final payload, then complete the stream |
| 0 | 1 | Complete the stream without delivering a new payload |
| 0 | 0 | Invalid for a PAYLOAD frame |

### NEXT Set, COMPLETE Clear

This is the typical case while a stream still has data:

~~~text
PAYLOAD
  NEXT = 1
  COMPLETE = 0
  FOLLOWS = 0
  Data = "event-001"
~~~

The receiver delivers the payload to the subscriber as a new element. The stream remains open and can continue receiving other PAYLOAD frames.

For instance, a price-monitoring service sends multiple updates. Each update is an element; consecutive NEXT frames without COMPLETE indicate the stream is still active.

### Both NEXT and COMPLETE Set

This combination means the frame carries the final payload and simultaneously ends the stream direction:

~~~text
PAYLOAD
  NEXT = 1
  COMPLETE = 1
  FOLLOWS = 0
  Data = "final-result"
~~~

The receiver processes the final item first, then receives the completion signal. This ordering matters: the application must handle the final payload before terminating the pipeline.

### Only COMPLETE Set

This combination is used to signal completion with no new item:

~~~text
PAYLOAD
  NEXT = 0
  COMPLETE = 1
  FOLLOWS = 0
  Data = empty
~~~

For example, the producer finishes emitting all data without an extra final element to send. The consumer receives the completion signal and ends the subscription normally.

### Why NEXT Must Not Be Inferred from Data Length

A payload can contain empty data yet still be a valid event. For example, an application uses an empty event to represent a signal or a metadata-only message. If the receiver only checks whether data length is greater than 0, it would drop that valid payload.

NEXT is the explicit signal telling the receiver to forward the payload to the application layer. It decouples the semantics of "there is a new item" from how many bytes of data the payload holds.

## 5. FOLLOWS and Payload Fragmentation

A payload may be larger than the frame size allowed by the transport or application configuration. RSocket supports **fragmentation** to split a payload into multiple smaller frames. FOLLOWS indicates whether the current fragment has a subsequent fragment.

For example, a large payload split into three PAYLOAD frames:

~~~text
Fragment 1: PAYLOAD (FOLLOWS = 1) -- more fragments follow
Fragment 2: PAYLOAD (FOLLOWS = 1) -- more fragments still follow
Fragment 3: PAYLOAD (FOLLOWS = 0) -- final fragment
~~~

The receiver collects fragments in exact order and reassembles them into one logical payload before forwarding that payload to the application layer. Three fragments are not three independent NEXT events. They form a single payload.

### Metadata and Data Transmission Rules

When a PAYLOAD is fragmented, all metadata must be transmitted before data. If metadata exceeds the space available in one frame, initial fragments carry consecutive portions of metadata; only after all metadata has been transmitted does the data portion begin. The M flag indicates whether that fragment contains metadata.

This allows the receiver to reconstruct the payload layout accurately. Never assume every fragment contains both metadata and data.

### FOLLOWS Is Not NEXT

The two flags solve two different problems:

- NEXT says the logical payload is delivered to the application as an element.
- FOLLOWS says transmission of this logical payload has another fragment coming.

A sequence of fragments must not be counted as multiple stream elements. Fragmentation also does not increase the demand credit consumed by the payload: one fragmented payload still corresponds to one element under request(n).

### FOLLOWS and COMPLETE

FOLLOWS and COMPLETE should not be thought of as opposite states. FOLLOWS controls reassembly; COMPLETE controls stream lifecycle. However, according to the protocol's PAYLOAD rules, if a PAYLOAD has both FOLLOWS and COMPLETE set, FOLLOWS is ignored. Therefore, do not design fragment sequences assuming a frame can simultaneously signal both more fragments and normal completion.

## 6. Reading PAYLOAD Across RSocket Interaction Models

PAYLOAD appears in interaction models with response streams or continuing data. It must be read in the context of the Stream ID and initiating request frame.

### Request-response

The requester sends REQUEST_RESPONSE. The responder returns a PAYLOAD containing the result. In request-response, the interaction has at most one response; even if the response PAYLOAD does not have COMPLETE set, the receiver must treat that response as complete per protocol-specific rules.

Example logical flow:

~~~text
Requester -> Responder: REQUEST_RESPONSE
Responder -> Requester: PAYLOAD (NEXT = 1, COMPLETE = 1)
~~~

### Request-stream

The requester sends REQUEST_STREAM with initial request N. The responder sends PAYLOAD frames within the granted demand. When data runs out, the responder can send the final payload with both NEXT and COMPLETE set, or send COMPLETE without NEXT if no further item remains to deliver.

~~~text
Requester -> Responder: REQUEST_STREAM (Initial Request N = 2)
Responder -> Requester: PAYLOAD (NEXT = 1, COMPLETE = 0)
Responder -> Requester: PAYLOAD (NEXT = 1, COMPLETE = 0)
Responder -> Requester: PAYLOAD (NEXT = 0, COMPLETE = 1)
~~~

### Request-channel

Request-channel lets both sides exchange data streams. Either side can send PAYLOAD on the same stream ID to transmit items in its direction. COMPLETE from one side indicates that side has finished sending data; the other side can still continue sending until its direction completes or the stream is canceled/errors.

This matters when implementing Java client/server apps: finishing the client's outbound request stream does not necessarily mean the server's outbound response stream has ended.

### Fire-and-forget

Fire-and-forget is initiated with REQUEST_FNF and has no response stream for the requester to subscribe to. Therefore, do not expect response PAYLOAD sequences to confirm processing. If the application requires business acknowledgment, choose an interaction model with a response or design a separate acknowledgment mechanism.

## 7. Example Reading a Frame Sequence

Suppose a client subscribes to a status update stream. The following frames are recorded for the same Stream ID 17:

| Order | Frame | FOLLOWS | Interpretation |
|---:|---|---:|---|
| 1 | PAYLOAD (NEXT) | 0 | First update arrived |
| 2 | PAYLOAD (NEXT) | 0 | Second update arrived |
| 3 | PAYLOAD fragment 1 | 1 | First fragment of a large payload |
| 4 | PAYLOAD fragment 2 | 1 | Next fragment of the large payload |
| 5 | PAYLOAD fragment 3 | 0 | Final fragment; reassembled with fragments 1 and 2 into one logical payload |
| 6 | PAYLOAD (COMPLETE) | 0 | Stream completed, no new element |

The fragment lines show the FOLLOWS flag to clarify reassembly boundaries; do not interpret each fragment as an independent NEXT event. Once reassembly finishes, the application receives a single logical payload. NEXT and COMPLETE are interpreted with respect to the complete payload/stream semantics, not to count fragments.

## 8. Example with Java and Spring Boot

At the application layer, developers usually do not construct NEXT, COMPLETE, or FOLLOWS bits manually. Spring Boot and the RSocket library translate reactive signals into the corresponding protocol frames.

An endpoint returning a stream:

~~~java
@Controller
public class StatusController {

    @MessageMapping("status.stream")
    public Flux<StatusUpdate> stream() {
        return statusService.updates();
    }
}
~~~

Client subscribing and receiving elements:

~~~java
Flux<StatusUpdate> updates = requester
    .route("status.stream")
    .retrieveFlux(StatusUpdate.class);
~~~

When the server emits an element, the RSocket layer sends a PAYLOAD with NEXT. When the publisher completes, the protocol conveys COMPLETE; if the final item and completion are sent together, both NEXT and COMPLETE are set. If a payload exceeds the fragment limit, the protocol layer splits it into frames with FOLLOWS and reassembles them on the receiving side.

In reactive code, signals generally map as follows:

| Reactor / Reactive Streams | High-level protocol meaning |
|---|---|
| onNext(value) | PAYLOAD with NEXT |
| onComplete() | PAYLOAD with COMPLETE |
| onNext(value) then onComplete() | Final PAYLOAD with NEXT and COMPLETE, or corresponding frames depending on transmission |
| A large payload | May be split into fragments with FOLLOWS |

This is a conceptual mapping for reading behavior. Concrete frame creation is handled by the library and RSocket session; applications do not need to toggle flag bits manually when using standard Spring APIs.

## 9. Common Mistakes When Reading Frames

- **Treating COMPLETE as closing the connection:** COMPLETE only signals the end of an interaction's stream direction. The RSocket session can continue serving other streams.
- **Treating FOLLOWS as another item coming:** FOLLOWS only indicates more fragments of the current payload, not another business event.
- **Counting each fragment as one element:** a fragmented payload is still one logical payload and consumes only one demand credit.
- **Inferring NEXT from data length:** an empty-data payload can still be valid; rely on NEXT.
- **Ignoring metadata:** a payload can carry metadata, data, or both; M indicates metadata is present in the frame.
- **Thinking COMPLETE must always accompany NEXT:** COMPLETE can be sent alone to terminate a stream without a final payload.
- **Confusing completion directions in request-channel:** each side can finish its sending direction independently.
- **Processing fragments as complete data:** the receiver must reassemble in order before passing the payload up to the application.

When analyzing bugs, inspect Stream ID, Frame Type, flags, metadata, data, and frame ordering together. Looking at a single bit in isolation can lead to wrong conclusions about stream state.

## 10. Testing and Observability

Tests should cover both stream semantics and large-payload cases:

1. Send a PAYLOAD with NEXT but not COMPLETE; verify the consumer receives one element and the stream remains open.
2. Send a PAYLOAD with NEXT and COMPLETE; verify the consumer receives the final element and then completes.
3. Send a PAYLOAD with only COMPLETE; verify no extra element is emitted and the stream completes.
4. Test an empty-data payload with NEXT set; verify the consumer still receives the payload.
5. Send a payload exceeding the frame limit; verify fragments are reassembled into a single payload.
6. Test a payload with large metadata; verify all metadata is transmitted before data.
7. For request-channel, complete one sending direction and verify the other direction keeps working if not yet complete.

At the application level, Reactor Test can verify onNext, onComplete, and cancellation signals. At the integration level, observe actual frames or test across an RSocket client/server to confirm proper mapping over the transport.

Useful metrics include PAYLOAD frame count, logical payload count after reassembly, fragments per payload, metadata/data sizes, reassembly error count, payload delivery latency, and completed/canceled stream counts. If frame counts spike due to fragmentation, review payload sizes, frame limits, and transport configuration.

## 11. Conclusion

PAYLOAD is the frame carrying the content of an RSocket stream. NEXT signals a new payload to forward to the application layer; COMPLETE signals stream direction completion; FOLLOWS signals remaining fragments of the current payload. Metadata may accompany data and is indicated by the M flag.

When reading or designing realtime flows, distinguish three semantic layers: data items, stream-direction lifecycle, and frame fragmentation. This distinction ensures proper handling of request-stream, request-channel, request-response replies, empty payloads, and large data in Java/Spring Boot applications.

Reference: [RSocket Protocol](https://rsocket.io/about/protocol/).
