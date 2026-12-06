# Frame Structure: Length, Stream ID, Type, and Control Flags

RSocket exchanges data using **frames**. Each frame has a common header so the receiver can determine the length, associated stream, message type, and control flags. The body varies by frame type, carrying payload or protocol control information.

Understanding frame structure helps you read data on TCP or WebSocket, analyze logs and packet captures, detect protocol errors, and understand how request-response, fire-and-forget, stream, and channel are multiplexed into independent streams. It is also the foundation for working with metadata, fragmentation, flow control, keepalive, and connection resumption in RSocket.

After this lesson, you will be able to:

- Describe the header structure and the role of each field.
- Distinguish the length prefix on TCP from WebSocket message boundaries.
- Explain how Stream IDs are allocated and identify connection-level versus stream-level frames.
- Read the Frame Type and common control flags.
- Trace an example frame on the wire and recognize some common formatting errors.

## 1. A Frame Is RSocket's Unit of Messaging

RSocket is a binary protocol. Instead of sending delimited text commands, the two connection endpoints exchange frames with a defined byte structure. A frame has two parts:

1. **Header**: common information to identify the frame and how to interpret its body.
2. **Body**: data fields specific to the frame type, which may contain application payload, metadata, or control information.

The header allows the receiver to know which stream the frame belongs to and what action the frame is performing before decoding the body. For example, REQUEST_STREAM initiates a stream; REQUEST_N requests additional elements; PAYLOAD carries data or a completion signal; CANCEL requests stream cancellation.

An RSocket connection can carry multiple streams simultaneously. Frames from multiple streams can be interleaved over the same physical connection. The Stream ID in the header helps the receiver route each frame to the right interaction.

~~~mermaid
flowchart TD
    A[TCP or WebSocket connection] --> B[Receive frame]
    B --> C[Read header]
    C --> D[Length]
    C --> E[Stream ID]
    C --> F[Frame Type and Flags]
    D --> G[Verify frame boundaries]
    E --> H[Select stream or connection level]
    F --> I[Select body decoding method]
    G --> J[Decode body by frame type]
    H --> J
    I --> J
    J --> K[Update protocol state]
~~~

You should not assume a single frame always corresponds to one complete business object. A single request may produce multiple frames over a stream's lifecycle; a large payload may be split into multiple frames; and some frames only control flow without carrying business data.

## 2. Common Header and Field Ordering

RSocket's core header is 6 bytes:

| Field | Size | Role |
|---|---:|---|
| Stream ID | 32 bits (4 bytes) | Identifies the stream the frame belongs to |
| Frame Type and Flags | 16 bits (2 bytes) | Identifies the frame type and control flags |

With TCP, this 6-byte header is preceded by a **24-bit (3-byte) length prefix**. Thus, the leading portion transmitted over TCP totals 9 bytes before the body. The length prefix is not included in the length value it describes.

~~~text
TCP transport
+----------------------+----------------------+----------------------+-------------------+
| Frame Length         | Stream ID            | Frame Type + Flags   | Frame Body        |
| 24 bits / 3 bytes    | 32 bits / 4 bytes    | 16 bits / 2 bytes    | variable          |
+----------------------+----------------------+----------------------+-------------------+
       3 bytes                4 bytes                2 bytes
       <----------------------- Frame Length ---------------------->
                                Excludes the 3-byte prefix
~~~

With WebSocket, each WebSocket binary message carries one RSocket frame. WebSocket's message boundaries already define the start and end of a frame, so TCP's 24-bit length prefix is unnecessary:

~~~text
One WebSocket binary message
+----------------------+----------------------+-------------------+
| Stream ID            | Frame Type + Flags   | Frame Body        |
| 32 bits / 4 bytes    | 16 bits / 2 bytes    | variable          |
+----------------------+----------------------+----------------------+-------------------+
       4 bytes                2 bytes
~~~

Numeric fields are encoded in network byte order (big-endian): the most significant byte is transmitted first. When reading a packet capture, identify the transport first to know whether the first three bytes are an RSocket length prefix. Never automatically interpret the first three bytes of a WebSocket message as frame length.

### TCP and WebSocket Provide Frame Boundaries Differently

TCP is a byte stream that does not preserve application write boundaries. A single socket read might receive part of a frame, exactly one frame, or multiple consecutive frames. The receiver must use the length prefix to wait for enough bytes and split each frame.

WebSocket provides message boundaries at the transport layer. With RSocket over WebSocket, a binary message contains one RSocket frame; no TCP length prefix is added to the start of the message. WebSocket can fragment messages at its own layer, but that differs from fragmentation controlled by the RSocket protocol using the F flag.

These two types of fragmentation belong to different layers:

- **WebSocket fragmentation** splits one WebSocket message into WebSocket frames according to WebSocket rules.
- **RSocket fragmentation** splits a protocol payload into multiple RSocket frames; the F flag and RSocket's fragment reassembly rules govern payload reconstruction.

## 3. Frame Length: Frame Size on TCP

The TCP length prefix is a 24-bit unsigned integer encoded in big-endian order. It specifies the number of bytes following the prefix, including the 6-byte RSocket header and the body, but excluding the 3-byte prefix itself.

Because the field is 24 bits, the maximum representable value is:

\[
2^{24} - 1 = 16\,777\,215 \text{ bytes}
\]

This is the representation limit of the length field. Applications should still enforce a maximum frame limit suited to system configuration and resources.

For example, if the prefix contains the value 8:

~~~text
00 00 08
~~~

then the receiver must read exactly 8 more bytes to get a complete frame. These eight bytes consist of 6 bytes of core header and 2 bytes of body. The total number of bytes on TCP is 3 + 8 = 11 bytes.

Cases to handle when reading TCP:

- Fewer than 3 prefix bytes received: continue waiting for data.
- Prefix read, but fewer than the declared number of bytes received: retain received bytes and wait for the remainder.
- Complete frame received: pass the frame to the decoder, then continue reading the next frame if data remains in the buffer.
- Length less than the 6-byte core header: invalid frame.
- Length exceeds the application's allowed limit: reject the frame according to protocol and resource policies.

Never assume a single TCP read returns exactly one frame. One buffer may contain the end of the previous frame and all or part of the next frame. The decoder must maintain buffer state across multiple reads.

### Why Is Length Not Inside a WebSocket Message?

WebSocket already frames messages and provides the message length at the transport layer. If a TCP length prefix were added to a WebSocket message, the receiver would misinterpret the offset of the Stream ID and subsequent fields. Therefore, decoding rules must be tied to the transport:

| Transport | How RSocket frame boundaries are determined |
|---|---|
| TCP | Read the 24-bit prefix, then read the declared number of bytes |
| WebSocket | Use binary message boundaries; start the RSocket header right at byte 0 of the message |

## 4. Stream ID: Routing Frames to the Right Interaction

Stream ID occupies 32 bits in the header, but only the lower 31 bits are used as the ID value. The highest bit is reserved and must be 0. Thus, Stream ID is a non-negative integer in the 31-bit range.

Stream ID has two main roles:

- Value **0** is reserved for connection-level frames that do not belong to a specific application stream.
- **Non-zero** values identify a specific stream.

Both sides use an odd/even rule to avoid allocating duplicate IDs for streams initiated by each side:

| Initiating side | Stream ID rule | Examples |
|---|---|---|
| Client | Positive odd integers | 1, 3, 5, 7, ... |
| Server | Positive even integers | 2, 4, 6, 8, ... |
| Connection level | 0 | 0 |

Each side increments its ID by 2 when creating a new stream. Previously used IDs must not be reused within the same connection. This rule helps both sides identify who initiated the stream and avoids confusion when multiple requests run concurrently.

### Example of Multiple Streams on One Connection

Suppose the client opens two interactions:

- Stream 1 for a request-response to fetch product information.
- Stream 3 for a request-stream to watch prices.

The server can send responses for both streams interleaved. Frames with Stream ID 1 are routed to stream 1's state; frames with Stream ID 3 are routed to stream 3's state. Both travel over the same TCP or WebSocket connection.

~~~text
Client                                  Server
  |                                       |
  |--- REQUEST_RESPONSE, stream=1 -------->|
  |--- REQUEST_STREAM, stream=3 ---------->|
  |<-- PAYLOAD, stream=3 ------------------|
  |<-- PAYLOAD, stream=1 ------------------|
  |<-- PAYLOAD, stream=3 ------------------|
  |<-- PAYLOAD + COMPLETE, stream=3 -------|
  |                                       |
~~~

Frames belonging to the same stream are grouped by Stream ID, not by appearing adjacent to one another in a packet capture. Independent streams can progress concurrently.

### Stream ID 0 Is Not an Empty Stream

Stream ID 0 represents connection scope. Frames such as SETUP, KEEPALIVE, LEASE, METADATA_PUSH, and RESUME frames use connection scope according to each frame type's rules. Conversely, REQUEST_RESPONSE, REQUEST_STREAM, REQUEST_CHANNEL, REQUEST_FNF, REQUEST_N, CANCEL, and ordinary PAYLOAD frames are tied to a specific stream.

ERROR can indicate a stream-level or connection-level error depending on the Stream ID and context. When reading logs, examine Stream ID alongside Frame Type; looking at the name ERROR alone is not enough to determine the error's scope.

Do not arbitrarily change the Stream ID while an interaction is in progress. Response frames, subsequent payloads, completion signals, and cancellation must reference the exact stream that was initiated.

## 5. Frame Type: Message Type to Interpret

Frame Type occupies the upper 6 bits of the 16-bit field shared with Flags. It tells the receiver which structure to use when decoding the body and what action the frame performs.

Some common frame types:

| Hex code | Frame Type | Typical scope | Role |
|---:|---|---|---|
| 0x01 | SETUP | Connection | Initiates an RSocket session and negotiates parameters |
| 0x02 | LEASE | Connection | Grants permission or quota to initiate requests under the lease mechanism |
| 0x03 | KEEPALIVE | Connection | Maintains the connection and helps detect connection loss |
| 0x04 | REQUEST_RESPONSE | Stream | Initiates a request with at most one response |
| 0x05 | REQUEST_FNF | Stream | Initiates fire-and-forget |
| 0x06 | REQUEST_STREAM | Stream | Initiates a request with a stream of responses |
| 0x07 | REQUEST_CHANNEL | Stream | Initiates an interaction with bidirectional data streams |
| 0x08 | REQUEST_N | Stream | Requests additional items from the publisher |
| 0x09 | CANCEL | Stream | Cancels an active stream |
| 0x0A | PAYLOAD | Stream | Carries payload or termination control signals |
| 0x0B | ERROR | Stream or connection | Reports an error at the corresponding scope |
| 0x0C | METADATA_PUSH | Connection | Sends metadata at the connection level |
| 0x0D | RESUME | Connection | Requests resuming a saved session |
| 0x0E | RESUME_OK | Connection | Confirms a session resumption request |
| 0x3F | EXT | Per extension | Carries extension data agreed upon by both sides |

The codes in the table are the 6-bit Frame Type values, not the entire 16-bit Frame Type and Flags field. When decoding, separate the two fields.

### Initiating Frames and Continuation Frames

REQUEST_RESPONSE, REQUEST_FNF, REQUEST_STREAM, and REQUEST_CHANNEL are typically stream-initiating frames from one side. Afterward, frames such as PAYLOAD, REQUEST_N, CANCEL, or ERROR control or terminate the stream according to the interaction model.

| Model | Initiating frame | Common continuation frames |
|---|---|---|
| Request-response | REQUEST_RESPONSE | PAYLOAD or ERROR |
| Fire-and-forget | REQUEST_FNF | No response payload; the sender does not wait for business acknowledgment from the server |
| Request-stream | REQUEST_STREAM | PAYLOAD, REQUEST_N, CANCEL, ERROR |
| Request-channel | REQUEST_CHANNEL | PAYLOAD, REQUEST_N, CANCEL, ERROR |

The table describes typical frame types. Actual sequences also depend on stream state, direction, data demand, and termination signals. For example, request-stream requires permission to emit more elements via the demand mechanism; REQUEST_N carries the number of items the receiver is ready to consume.

### Body Depends on Frame Type

The common header is not enough to decode the entire frame. Each frame type defines its own body. A few examples:

- SETUP contains the protocol version, keepalive parameters, MIME types for metadata and data, and an initial payload if present.
- REQUEST_STREAM and REQUEST_CHANNEL contain the initial number of elements requested, along with the initial payload.
- REQUEST_N contains the number of additional elements requested by the receiver.
- ERROR contains an error code and error description data.
- KEEPALIVE contains keepalive tracking information and optional data.
- PAYLOAD contains metadata if flagged, followed by data.

Therefore, never treat all bytes after the 6-byte header as business data. The decoder must rely on Frame Type, Flags, and length fields inside the body if defined by the frame type.

## 6. Flags: Control Flags in the Header

Flags occupy the lower 10 bits of the 16-bit field shared with Frame Type. Flags add meaning to a frame without needing a new Frame Type for every variant.

Some common flags:

| Flag | Common name | Meaning in applicable context |
|---|---|---|
| M | Metadata | Frame contains a metadata section in the payload or corresponding structure |
| F | Follows | Additional payload fragments follow |
| C | Complete | Stream is marked complete |
| N | Next | Frame carries a next payload |
| R | Respond or Resume | Meaning depends on frame type; e.g., KEEPALIVE requests a response |
| I | Ignore | Allows ignoring an extension frame if the receiver does not understand it |
| L | Lease | In SETUP, indicates support for the lease mechanism |

Not every flag has meaning for every Frame Type. A bit can be interpreted differently depending on the frame type; therefore, Flags must never be read in isolation from Frame Type. Bits not defined for the corresponding frame type must follow protocol rules and must not be assigned arbitrary meaning.

### Metadata (M)

When M is set, the frame has a metadata section according to that frame type's structure. For typical payloads, metadata precedes data and has a 24-bit metadata length field so the receiver can locate the boundary.

~~~text
PAYLOAD body when M is set
+----------------------+----------------------+-------------------+
| Metadata Length      | Metadata             | Data              |
| 24 bits / 3 bytes    | declared byte count  | remaining bytes   |
+----------------------+----------------------+-------------------+
~~~

Metadata can contain routing, MIME type, or application processing information per mutual convention. M indicates that metadata is present; it does not state what the metadata contains. The receiver needs to know the agreed metadata encoding or MIME type to decode it accurately.

### Follows (F) and Fragmentation

F indicates that the payload is fragmented and more fragments follow. The receiver must reassemble the parts according to RSocket's fragmentation rules before processing the complete payload.

~~~text
Fragment frame 1: F = 1    ---> more fragments follow
Fragment frame 2: F = 1    ---> more fragments follow
Final fragment frame: F = 0 ---> no more fragments
~~~

Fragmentation enables transmitting large payloads within frame size limits. The receiver must maintain fragment reassembly state per stream, validate total size, and handle cases where a fragment sequence is interrupted or the connection drops mid-way.

F is an RSocket-layer flag. Do not confuse it with TCP splitting bytes into segments or WebSocket splitting a message into multiple WebSocket frames.

### Next (N) and Complete (C)

In PAYLOAD, N and C represent two distinct signals:

- N indicates that the frame carries a next payload.
- C indicates that the stream is complete.

The two flags can be combined. When a PAYLOAD carries both N and C, the receiver processes the final payload and then records that the stream has completed. When C is set without N, the frame represents a completion signal with no further payload.

This corresponds to how Reactor represents signal sequences: a publisher can emit an item and then complete, or complete without emitting an item. Protocol flags allow RSocket to convey these states over the wire.

### Respond (R), Ignore (I), and Lease (L)

Some flags are used only in specific frame types:

- In KEEPALIVE, the Respond flag requests that the peer send a keepalive response.
- In SETUP, flags can advertise whether resume or lease capabilities are enabled for the session.
- In EXT, the Ignore flag indicates that an extension frame may be ignored if the peer does not support that extension.

Specific names and meanings must be read according to Frame Type. For instance, symbol R in KEEPALIVE means respond; R in the context of SETUP relates to resume capability. The same bit position does not imply the same behavior across all frames.

## 7. Reading a Concrete Header

Consider the following illustrative TCP frame:

~~~text
00 00 08 | 00 00 00 01 | 10 00 | 68 69
^^^^^^^^   ^^^^^^^^^^^   ^^^^^   ^^^^^
Length     Stream ID     Type    Body
                       + Flags
~~~

Decode step by step:

1. The first three bytes are 00 00 08, meaning the frame has 8 bytes following the prefix.
2. The next four bytes are 00 00 00 01, meaning Stream ID equals 1.
3. The next two bytes are 10 00, meaning the Frame Type and Flags field has value 0x1000.
4. The upper six bits of 0x1000 give Frame Type 0x04, which is REQUEST_RESPONSE.
5. The lower ten bits are 0, meaning no flags are set.
6. The two body bytes 68 69 are illustrative UTF-8 data for the string "hi".

The frame has 6 core header bytes and 2 body bytes, totaling 8 bytes after the prefix. On TCP, total bytes transmitted is 11.

This is a minimal header and body decoding example to illustrate offset calculation. Real payloads may require metadata, frame-specific body fields, or data structures according to the application contract.

### Formula to Split Frame Type and Flags

Let the two bytes containing Frame Type and Flags be a 16-bit unsigned integer:

\[
word = (byte_1 \ll 8) \;|\; byte_2
\]

Then:

\[
frameType = (word \gg 10) \;\&\; 0x3F
\]

\[
flags = word \;\&\; 0x03FF
\]

The upper six bits are Frame Type; the lower ten bits are Flags. Bitwise AND with 0x3F and 0x03FF masks out bits not belonging to the extracted field.

## 8. Example Reading a Header in Java

The following snippet illustrates reading a header from a TCP buffer that already contains at least 9 bytes. The code only extracts header fields; validating the body by Frame Type must be performed in the next step.

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class RSocketHeaderReader {

    private static final int CORE_HEADER_LENGTH = 6;
    private static final int TCP_LENGTH_PREFIX = 3;
    private static final int MAX_FRAME_LENGTH = 1024 * 1024;

    public static Header readTcpHeader(ByteBuffer source) {
        ByteBuffer buffer = source.slice()
            .order(ByteOrder.BIG_ENDIAN);

        if (buffer.remaining() < TCP_LENGTH_PREFIX) {
            throw new IllegalArgumentException(
                "Not enough bytes to read frame length"
            );
        }

        int frameLength =
            ((buffer.get() & 0xFF) << 16)
            | ((buffer.get() & 0xFF) << 8)
            | (buffer.get() & 0xFF);

        if (frameLength < CORE_HEADER_LENGTH) {
            throw new IllegalArgumentException(
                "Frame length is smaller than minimum header"
            );
        }

        if (frameLength > MAX_FRAME_LENGTH) {
            throw new IllegalArgumentException(
                "Frame exceeds configured limit"
            );
        }

        if (buffer.remaining() < frameLength) {
            throw new IllegalArgumentException(
                "Buffer does not yet contain the full frame"
            );
        }

        int streamId = buffer.getInt();

        if (streamId < 0) {
            throw new IllegalArgumentException(
                "Reserved high bit of Stream ID must be 0"
            );
        }

        int typeAndFlags = buffer.getShort() & 0xFFFF;
        int frameType = (typeAndFlags >>> 10) & 0x3F;
        int flags = typeAndFlags & 0x03FF;

        return new Header(
            frameLength,
            streamId,
            frameType,
            flags
        );
    }

    public record Header(
        int frameLength,
        int streamId,
        int frameType,
        int flags
    ) {}
}
~~~

In a production parser, you must distinguish "buffer does not have enough data yet" from an invalid frame error. With TCP, insufficient data is normal: the decoder should retain received bytes and wait for the next read rather than closing the connection immediately. The example above throws an exception to clarify the validation steps; it is not a complete streaming decoder.

Additionally, MAX_FRAME_LENGTH in the example is a self-selected application limit lower than the 24-bit representation limit. Do not copy this number without considering payload sizes, memory, and system operational policies.

## 9. Validation and Safe Frame Handling

A decoder must verify both header and body. Basic checks include:

| Check | What to verify |
|---|---|
| Frame boundary | Have the prefix and all declared frame bytes been received? |
| Frame Length | Is it at least the 6-byte core header and within the configured limit? |
| Stream ID | Is the reserved high bit 0? Is value 0 appropriate for the Frame Type? |
| Frame Type | Is the frame type supported and in the correct stream/connection scope? |
| Flags | Are the flags valid for this Frame Type? |
| Body | Do fields have sufficient bytes and follow the order defined by the frame? |
| Metadata | Is metadata length within the body and not exceeding the frame boundary? |
| Fragmentation | Is the fragment sequence in order and within size limits? |

Some common mistakes when parsing frames manually:

- Reading a TCP length prefix when the transport is actually WebSocket.
- Including the 3-byte prefix in Frame Length, shifting the boundary of the next frame.
- Reading Stream ID as a signed integer and failing to check the reserved high bit.
- Using all 16 bits as Frame Type instead of splitting 6 bits for type and 10 bits for flags.
- Interpreting a flag without considering Frame Type.
- Assuming every body starts with data, when metadata or control fields may come first.
- Treating each socket read as one complete frame.
- Reassembling fragments belonging to different streams or failing to limit total reassembled size.

Frame Length and metadata length come from wire data. When handling untrusted connections, verify values before allocating memory or copying data. Limiting frame size, metadata size, reassembled payload size, and fragment count helps prevent excessive resource consumption.

If an unknown extension Frame Type is received, whether it can be ignored depends on extension rules and the Ignore flag. You must not arbitrarily ignore a core control frame that the system needs to maintain stream or connection state.

## 10. Relating Headers to the RSocket Interaction Lifecycle

When a client calls request-response, the initial request creates a stream with a new ID. The server sends PAYLOAD or ERROR on that same Stream ID. The header tells both sides which request a response frame belongs to.

With request-stream, the client sends REQUEST_STREAM along with the initial number of elements it wants to receive. When more data is needed, the client sends REQUEST_N. The server sends PAYLOAD for each item and uses the Complete signal when the stream finishes. If the client no longer needs data, it can send CANCEL.

With request-channel, both data directions are tied to a single stream ID. PAYLOAD frames can flow from client to server and from server to client; demand and completion are managed according to channel rules.

Fire-and-forget uses REQUEST_FNF to send a message that does not require a response payload. The header still carries a Stream ID so the protocol can identify the interaction. Because the sender does not wait for a business response, if the application needs confirmation that the server processed it successfully, it should use a response-bearing interaction model or design a dedicated acknowledgment mechanism.

Connection-level frames like KEEPALIVE do not represent an individual business request. They use Stream ID 0 and help both sides monitor connection state. SETUP also belongs to the connection establishment phase, carrying required parameters before normal requests are exchanged.

The relationship can be visualized as follows:

~~~mermaid
flowchart TD
    A[SETUP - Stream ID 0] --> B[Connection ready]
    B --> C[REQUEST_RESPONSE - Stream 1]
    B --> D[REQUEST_STREAM - Stream 3]
    C --> E[PAYLOAD or ERROR - Stream 1]
    D --> F[PAYLOAD - Stream 3]
    F --> G[REQUEST_N - Stream 3]
    G --> H[Subsequent PAYLOAD]
    H --> I[COMPLETE or CANCEL]
    B --> J[KEEPALIVE - Stream ID 0]
~~~

The header is the basic routing and control layer. To understand the full behavior, combine Stream ID and Frame Type with stream state, demand, metadata, and the corresponding body rules.

## 11. Procedure for Reading Frames in Packet Captures

When investigating an RSocket session, follow this sequence:

1. Determine whether the transport is TCP or WebSocket.
2. If TCP, read the 3-byte Frame Length and extract frames according to the declared byte count.
3. Read the 4-byte Stream ID; verify the value and stream initiator using the odd/even rule.
4. Read the 2-byte Frame Type and Flags; separate the 6-bit type and 10-bit flags.
5. Look up the body layout by Frame Type, then check flags that affect how the body is read.
6. Group frames with the same Stream ID to reconstruct the interaction sequence.
7. Track terminal signals, demand, cancellation, errors, and keepalive to understand the final state.

For example, if you see REQUEST_STREAM with Stream ID 5, followed by multiple PAYLOADs with the same ID interspersed with REQUEST_N also on that ID, that is a demand-regulated stream interaction. If a PAYLOAD on the same ID carries the Complete flag, the stream ended normally. If ERROR appears, inspect the scope and error code in the body to identify the cause.

If you see KEEPALIVE with Stream ID 0, analyze it at the connection level. Do not associate it with the nearest stream merely because it appeared right after a frame of that stream in the packet capture.

## 12. Key Takeaways

- RSocket's core header consists of a 32-bit Stream ID and a 16-bit Frame Type + Flags field.
- TCP has a 24-bit length prefix before the header; the length value excludes the three prefix bytes.
- WebSocket uses binary message boundaries and does not add a TCP length prefix.
- Stream ID uses 31 bits; 0 is for connection scope, clients initiate streams with odd IDs, and servers initiate streams with even IDs.
- Frame Type occupies the upper 6 bits; Flags occupy the lower 10 bits of the 16-bit field.
- The body varies by Frame Type; decode it according to each type's specific structure.
- Flag meanings depend on Frame Type; never interpret a bit independently of the frame type.
- When reading TCP, handle partial reads and multiple frames in the same buffer.
- Always validate lengths, Stream ID, Flags, and length fields inside the body before processing or allocating memory.

Once you understand frame structure, you can trace how RSocket establishes connections, initiates streams, transfers payloads, throttles data, terminates interactions, and maintains sessions. This is the basis for deeper study of payloads, metadata, session setup, flow control, fragmentation, and resumption.
