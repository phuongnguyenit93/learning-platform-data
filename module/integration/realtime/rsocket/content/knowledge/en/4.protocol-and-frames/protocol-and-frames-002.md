# Stream ID Zero and Bidirectional Stream Identification Rules

RSocket allows multiple reactive interactions to run concurrently over the same TCP or WebSocket connection. To route each frame to the right interaction, the protocol attaches a **stream ID** to the frame header. Stream ID `0` is reserved for connection-level frames; request-response, fire-and-forget, request-stream, and request-channel interactions use non-zero IDs.

The key point to remember is that both endpoints can initiate interactions after an RSocket connection is established. The endpoint that sends `SETUP` acts as the connection client and assigns odd stream IDs for streams it opens. The endpoint that receives `SETUP` acts as the server and assigns even stream IDs for streams it opens. Once a stream is opened, both sides use that same ID for frames belonging to the stream, even when frames travel in the opposite direction.

## 1. Where Does Stream ID Live and What Is It Used For?

Every RSocket frame has a header containing the stream ID along with the frame type and control flags. The stream ID lets the receiver identify which interaction a frame belongs to on the active connection. For example, `REQUEST_STREAM` opens a new stream; subsequent `PAYLOAD`, `REQUEST_N`, `CANCEL`, or `ERROR` frames related to that interaction continue carrying the same stream ID.

Stream ID has the following characteristics:

- It is a 31-bit positive integer for interaction-level streams, in the range `1` to `2^31 - 1`.
- `0` is a special value reserved for connection-level frames, not representing a request or data stream.
- It is allocated by the endpoint that initiates the stream. Each endpoint manages its own ID sequence.
- It is scoped to a single RSocket connection; it is not a user ID, route ID, business session ID, or system-wide correlation ID.

Thanks to stream IDs, a single connection can interleave frames from many interactions. The receiver does not need to open a separate TCP/WebSocket connection for each request to tell which frame belongs to which stream.

## 2. Stream ID 0: Connection-Level Frames

Stream ID `0` indicates that a frame affects the entire RSocket connection or carries connection-level control information. It does not open a request stream, nor is it the default ID for the first request.

Common connection-level frames:

| Frame | Purpose | Stream ID |
|---|---|---:|
| `SETUP` | Initiates an RSocket session, negotiates version, MIME types, and initial setup info. | `0` |
| `LEASE` | Notifies or updates permission to initiate requests under the lease mechanism. | `0` |
| `KEEPALIVE` | Keeps the connection alive and exchanges position info when using the corresponding mechanism. | `0` |
| `METADATA_PUSH` | Pushes metadata at connection scope, not tied to a specific request stream. | `0` |
| `RESUME` | Requests resuming an RSocket session with resumption enabled. | `0` |
| `RESUME_OK` | Confirms session resumption. | `0` |
| `ERROR` | Reports an error that prevents the entire RSocket connection from continuing normally. | `0` |

`ERROR` requires special attention: this frame can carry ID `0` to report a connection-level error, or a non-zero ID to report an error on a specific stream. Therefore, you cannot look only at the `ERROR` frame type to determine the blast radius; you must also read the stream ID.

Example of connection-level frames:

```text
Client                                  Server
  |                                       |
  |----------- SETUP (streamId=0) ------->|
  |                                       |
  |<--------- KEEPALIVE (streamId=0) -----|
  |----------- KEEPALIVE (streamId=0) --->|
  |                                       |
  |----------- METADATA_PUSH (id=0) ----->|
```

A `SETUP` frame does not receive stream ID `1`, because it sets up the connection rather than opening a business interaction. Similarly, `KEEPALIVE` uses ID `0` even though it may be sent repeatedly throughout the connection's lifetime.

## 3. Odd and Even ID Allocation Rules

In a standard RSocket connection, the endpoint sending `SETUP` is the client and the endpoint receiving `SETUP` is the server. Both sides have separate ID spaces so they can open streams independently without colliding:

| Stream-initiating endpoint | ID sequence | Examples |
|---|---|---|
| Client (side sending `SETUP`) | Odd numbers, starting at `1`, incrementing by `2` | `1`, `3`, `5`, `7`, ... |
| Server (side receiving `SETUP`) | Even numbers, starting at `2`, incrementing by `2` | `2`, `4`, `6`, `8`, ... |

For example, if the client opens its first three streams, it can assign IDs `1`, `3`, `5`. Meanwhile, the server independently opens two streams and assigns IDs `2`, `4`. Using two sequences with opposite parity keeps IDs from conflicting on the same connection.

Important rules:

1. The client must assign odd IDs for client-initiated streams; the server must assign even IDs for server-initiated streams.
2. Each side allocates IDs in strictly increasing order from its own sequence. Do not go back to old IDs when a stream completes or is canceled.
3. A stream's ID must not be reused within the same connection, even if that stream ended early due to an error or cancellation.
4. Stream ID `0` must not be used to open a request interaction.
5. The two sides do not share a single counter. The client manages the odd sequence; the server manages the even sequence.

Because stream IDs are finite and cannot be reused within one connection, an endpoint must not wrap around to `1` or `2` once it exhausts its ID sequence. When no valid IDs remain to open new streams, the connection can no longer create additional streams using that ID allocator.

## 4. Parity Identifies Who Initiated the Stream, Not Who Sends the Frame

This is the most commonly misunderstood rule. An odd ID does not mean every frame with an odd ID is sent by the client. Likewise, an even ID does not mean every frame with an even ID is sent by the server. **Parity identifies which endpoint originally opened the stream.** Once a stream is open, both sides can send frames on that same stream ID.

Example of a client opening a request-stream with ID `1`:

```text
Client                                  Server
  |                                       |
  |---- REQUEST_STREAM (streamId=1) ----->|
  |                                       |
  |<--------- PAYLOAD (streamId=1) -------|
  |<--------- PAYLOAD (streamId=1) -------|
  |                                       |
  |<--------- ERROR (streamId=1) ----------|  (if the stream errors)
```

The server sends `PAYLOAD` frames carrying ID `1`, because this is still the client-initiated stream. The server does not allocate a new ID for each returned element. If the client cancels the stream, the `CANCEL` frame sent by the client also carries ID `1`.

Similarly, when the server opens a request-response with ID `2`, the client sends the response back on that same ID `2`:

```text
Client                                  Server
  |                                       |
  |<--- REQUEST_RESPONSE (streamId=2) ----|
  |                                       |
  |------- PAYLOAD (streamId=2) --------->|
```

Therefore, when reading packet captures or frame logs, separate two questions: **who initiated the stream?** and **which endpoint is currently sending this frame?** Stream ID answers the first question; transport transmission direction answers the second.

## 5. A Stream Keeps Its ID Throughout the Interaction

An RSocket interaction typically begins with one of `REQUEST_RESPONSE`, `REQUEST_FNF`, `REQUEST_STREAM`, or `REQUEST_CHANNEL`. The opening frame is sent with a new ID allocated by the initiator. Subsequent frames related to that interaction retain the same ID.

| Interaction type | Opening frame | Common subsequent frames | ID rule |
|---|---|---|---|
| Request-response | `REQUEST_RESPONSE` | `PAYLOAD` or `ERROR` | Uses the same ID from request to response. |
| Fire-and-forget | `REQUEST_FNF` | Usually no response payload; may have `ERROR` per protocol rules. | ID allocated by request sender. |
| Request-stream | `REQUEST_STREAM` | `REQUEST_N`, `PAYLOAD`, `CANCEL`, `ERROR` | All frames belonging to the stream keep the same ID. |
| Request-channel | `REQUEST_CHANNEL` | `REQUEST_N`, `PAYLOAD`, `CANCEL`, `ERROR` | Both data directions belong to the same stream ID. |

`REQUEST_N` and `CANCEL` are control frames for a specific stream and therefore require a non-zero ID. `PAYLOAD` also carries the ID of the stream on which it transmits data. Once the stream finishes, that ID is still considered used for that connection and cannot be reassigned to a new interaction.

With request-channel, both sides can send data on the same stream. That does not create two separate streams: both client-to-server data and server-to-client data belong to one channel interaction, identified by a single ID.

## 6. Both Sides Can Open Streams Independently on One Connection

RSocket is a bidirectional protocol. Client/server roles determine how IDs are allocated, but do not restrict requests to client-only initiation. Once the connection is established, the server can open new requests toward the client if the application and peer support that interaction.

The following example shows both sides opening streams concurrently:

```text
Client (sends SETUP)                    Server (receives SETUP)
        |                                      |
        |---- REQUEST_STREAM (id=1) ---------->|
        |                                      |
        |<--- REQUEST_RESPONSE (id=2) ---------|  Server opens stream
        |                                      |
        |<--------- PAYLOAD (id=1) ------------|  Response for stream 1
        |                                      |
        |---- PAYLOAD (id=2) ----------------->|  Response for stream 2
        |                                      |
        |---- REQUEST_CHANNEL (id=3) --------->|
        |                                      |
        |<--- REQUEST_STREAM (id=4) ------------|  Server opens another stream
```

In this example:

- `id=1` is opened by the client, so it is odd. The server returns data for this stream on ID `1`.
- `id=2` is opened by the server, so it is even. The client returns results to the server on ID `2`.
- `id=3` continues in the client's sequence; `id=4` belongs to the server's sequence.
- Frames can be interleaved on the same connection. Each frame is still routed to its corresponding stream by ID.

This allows applications to build bidirectional communication without opening a new connection whenever the server proactively sends a request to the client.

## 7. Example with Spring RSocket

In Spring, applications normally work with `Mono`, `Flux`, and `RSocketRequester`; you do not manually increment or assign stream IDs in business code. The RSocket runtime manages ID allocation, frame assembly, and response frame handling.

Example of a client creating a request-response:

```java
Mono<Quote> quote = requester
    .route("quotes.latest")
    .data("ACME")
    .retrieveMono(Quote.class);

return quote;
```

When the publisher is subscribed to, the RSocket runtime opens a new stream and assigns an odd ID because the client is the initiating side. The exact value, such as `1` or `3`, depends on streams the client previously opened on the same connection. The response from the server belongs to that same ID.

Example of a client creating a request-stream:

```java
Flux<Quote> quotes = requester
    .route("quotes.stream")
    .data(new QuoteRequest("ACME"))
    .retrieveFlux(Quote.class);

return quotes.take(20);
```

`take(20)` limits the number of elements the application cares about. When upstream is canceled, the runtime sends a `CANCEL` control frame on that request-stream's stream ID. `CANCEL` does not open a new stream and does not use ID `0`.

On the server side, a handler receives the request and returns a publisher:

```java
@MessageMapping("quotes.stream")
public Flux<Quote> stream(QuoteRequest request) {
    return quoteService.stream(request.symbol());
}
```

The framework binds the response publisher to the incoming request's stream ID. Thus, the server returns `PAYLOAD` frames on the ID allocated by the client, rather than taking a new even ID for the response. Only if the server wants to initiate an independent interaction toward the client does it allocate from its own even ID sequence.

## 8. Distinguishing Connection-Level and Stream-Level Errors

Stream ID identifies the scope of an `ERROR` frame:

| Error kind | Stream ID | Scope of impact |
|---|---:|---|
| Connection error | `0` | The RSocket connection failed; many or all streams on the connection may be affected. |
| Stream error | Non-zero ID | The interaction with that ID terminates with an error; other independent streams can continue. |

When handling errors, do not assume every `ERROR` closes the connection. If `ERROR` carries a stream's ID, the application should handle the error within that interaction's scope. If the ID is `0`, treat it as a connection-scoped signal and handle the connection lifecycle accordingly.

Example:

```text
ERROR (streamId=0)  -> connection-level error
ERROR (streamId=5)  -> error on client-initiated stream with ID 5
ERROR (streamId=4)  -> error on server-initiated stream with ID 4
```

## 9. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| Treating `streamId=0` as the first stream. | `0` is reserved for connection-level frames. | The first interaction stream typically has ID `1` from the client or `2` from the server. |
| Thinking all frames with odd IDs are sent by the client. | The server can send `PAYLOAD`, `ERROR`, or control frames on an odd stream opened by the client. | Parity identifies the stream initiator, not the sender of the current frame. |
| Thinking the server can only respond and cannot open requests. | RSocket supports bidirectional interaction initiation. | The server uses even IDs when initiating its own streams. |
| Allocating a new ID for a request-response reply. | The response is part of the already-opened stream. | The response reuses the request's stream ID. |
| Reusing an ID after a stream completes. | IDs must be unique within a connection and must not be reused. | Continue allocating new IDs along the endpoint's increasing sequence. |
| Using ID `0` for `REQUEST_N`, `CANCEL`, or `PAYLOAD`. | These frames belong to a specific stream. | Use the non-zero ID of the corresponding stream. |
| Treating Stream ID as a global request ID. | The ID is meaningful only within one RSocket connection. | If correlation across connections or business tracing is needed, use an application-level correlation ID. |

## 10. How to Read Logs and Diagnose Stream ID Issues

When reading frame logs or packet captures, follow this sequence:

1. Identify the connection and which endpoint sent `SETUP`. This establishes which side uses odd IDs and which uses even IDs.
2. Read the stream ID before interpreting the frame. ID `0` indicates connection scope; non-zero IDs indicate a frame belonging to a specific stream.
3. When encountering an opening `REQUEST_*` frame, identify the endpoint sending it. The ID must belong to the initiator's sequence.
4. Group subsequent frames with the same ID, even when transmission direction reverses. Do not create a new stream merely because a frame comes from the other endpoint.
5. When encountering `ERROR`, check the ID to determine whether the error is connection-scoped or stream-scoped.
6. Verify that IDs increase along the proper sequence and are never reused on the same connection.

Illustrative log example:

```text
C -> S  SETUP              stream=0
C -> S  REQUEST_STREAM     stream=1
S -> C  REQUEST_RESPONSE   stream=2
S -> C  PAYLOAD            stream=1
C -> S  PAYLOAD            stream=2
C -> S  REQUEST_CHANNEL    stream=3
S -> C  REQUEST_STREAM     stream=4
S -> C  KEEPALIVE          stream=0
```

This log follows valid ID allocation principles: the client opens streams `1` and `3`; the server opens streams `2` and `4`; `SETUP` and `KEEPALIVE` are connection-level and use ID `0`. The direction of `PAYLOAD` on IDs `1` and `2` shows that responses travel in the opposite direction of the opening frame while keeping the same ID.

If you observe `REQUEST_*` using ID `0`, an ID with wrong parity for the initiator, or an ID reallocated within the same connection, inspect the protocol implementation or RSocket library. If you see `PAYLOAD` flowing opposite to the initial request, that can be completely normal; check the stream ID before concluding there is a routing bug.

## Conclusion

Stream ID `0` is dedicated to connection-wide control and information. Interaction streams use non-zero IDs; the client opens streams with odd numbers, and the server opens streams with even numbers. IDs are assigned by the initiator, strictly increase, and are never reused within the same connection. Once a stream is opened, both sides share that ID for all frames of the interaction regardless of direction. Understanding these three rules helps you read RSocket frames accurately, build bidirectional communication, and diagnose multiplexing issues over TCP or WebSocket.
