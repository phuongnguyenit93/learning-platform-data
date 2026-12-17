# Byte Stream Communication vs. Message-Oriented Communication

## 1. Two Ways of Viewing Data During Communication

When two components exchange data, they can view the data as a **continuous byte stream** or as a sequence of **discrete messages**. These two views affect how data is sent, received, how data boundaries are determined, how errors are handled, and how concurrent work is coordinated.

With a byte stream, the sender puts bytes into an ordered stream. The receiver reads whatever number of bytes is currently available; one read does not necessarily correspond to one write on the sending side. If the application needs to distinguish individual requests or records, it must define framing to locate message boundaries within the stream.

With message-oriented communication, each send produces a message unit with its own boundary according to transport or API semantics. The receiver retrieves one message at a time; message boundaries are preserved at that layer. However, this does not automatically guarantee the message is delivered, processed exactly once, or persisted durably.

This lesson belongs to the **Networking** chapter of the **RUNTIME_FUNDAMENTALS** module, examining program and software runtimes in general, independent of programming language. The focus is on distinguishing stream vs. message semantics, understanding TCP byte streams, UDP datagrams, message queues, framing, partial reads/writes, and protocol design trade-offs.

| Term | Meaning |
|---|---|
| **Byte stream** | Ordered sequence of bytes carrying no record boundaries at the read/write level |
| **Message** | Discrete unit of data according to protocol or API semantics |
| **Datagram** | Independent packet data unit, typically sent/received as a single message |
| **Framing** | Rules for encoding message boundaries and sizes within a byte stream |
| **Partial read/write** | A read/write operation that processes only a portion of the requested bytes |
| **Transport** | Layer moving data between endpoints, such as TCP or UDP |
| **Application protocol** | Business rules for messages, fields, requests, responses, and errors |
| **Message broker** | Intermediary system receiving, storing, and distributing messages to consumers |
| **Backpressure** | Mechanism limiting the amount of data/work sent upstream when downstream cannot keep up |

**TCP is a byte stream, not a message transport.** If an application issues two `write` calls, the receiver may read them in one call, multiple calls, or piecemeal. To recover messages, the application protocol must define framing.

## 2. Byte Stream: Data Is a Continuous Sequence of Bytes

### 2.1. No Natural Record Boundaries

Suppose the sender calls:

~~~text
write("HELLO")
write("WORLD")
~~~

On the receiving side, `read` calls may return:

~~~text
read() → "HELLOWORLD"
~~~

or:

~~~text
read() → "HEL"
read() → "LOWO"
read() → "RLD"
~~~

or some other split. The bytes preserve order within the stream, but the sender's `write` call boundaries are not preserved as `read` boundaries at the receiver.

### 2.2. Why Doesn't the System Preserve Write Boundaries?

The transport may split data into segments, coalesce multiple writes, buffer in the runtime/kernel, adjust for congestion and flow control, or deliver data in sizes different from the sends. One application write is not a fixed network packet.

Therefore:

- Do not assume a single `read` returns a full request.
- Do not assume a single `read` returns only one request.
- Do not use the receive buffer size as a message boundary.
- Do not use the end of a `write` call as a delimiter for the peer.

### 2.3. A Stream Is Ordered but Unaware of Structure

A byte stream may carry text content, binary payloads, multiple sequential requests, or media data. The transport only provides a byte sequence according to its semantics; the application must know which bytes are headers, payloads, delimiters, or session termination.

## 3. Message-Oriented Communication: Data Has Discrete Boundaries

### 3.1. Each Receive Returns One Message Unit

In a message-oriented API, the receiver gets a discrete message instead of reading an arbitrary slice from a continuous byte sequence. For example:

~~~text
send_message("HELLO")
send_message("WORLD")

receive_message() → "HELLO"
receive_message() → "WORLD"
~~~

This is a conceptual model. The API may return additional metadata such as sender address, flags, message size, or truncation status.

### 3.2. Message Boundaries Do Not Mean Delivery Guarantees

A datagram can preserve message boundaries yet still be lost, delayed, or arrive out of order. A message broker can store messages and retry per configuration yet still deliver duplicates. Therefore, separate:

- **Message boundary:** where a message begins and ends.
- **Delivery guarantee:** whether a message is delivered or not.
- **Ordering guarantee:** in what order messages are observed.
- **Processing guarantee:** up to which point the consumer has processed.
- **Durability:** whether messages survive failures per the contract.

### 3.3. Messages Can Contain Large Payloads

A message can still exceed the receive buffer or transport limits. Message-oriented does not mean unlimited size; the API may reject, report required size, or truncate the remainder if the receiver buffer is too small.

## 4. Comparing Byte Stream and Message-Oriented Models

| Criterion | Byte stream | Message-oriented |
|---|---|---|
| Data boundaries | Application must define via framing | Preserved at the message API/transport layer |
| Reading data | May return any number of currently available bytes | Typically returns one message or message status |
| Size | Continuous stream; message defined by application | Each message has limits per transport/API |
| Ordering | May guarantee byte ordering, depending on transport | Depends on protocol; datagrams usually do not guarantee order |
| Delivery | Depends on transport | Depends on transport/broker; boundary does not guarantee delivery |
| Buffering | Stream buffer and framing state | Per-message/queue buffers |
| Best suited for | Long-lived connections, data streams, custom-framed protocols | Datagrams, commands/events, message queues |
| Application responsibility | Parse and reconstruct frames | Parse individual message contents and handle delivery semantics |

Neither model is better in every situation. The choice depends on how data is produced, size limits, reliability, ordering, and protocol control.

## 5. TCP: Connection-Oriented Byte Stream

### 5.1. What Does TCP Provide?

TCP provides a bidirectional byte stream between two endpoints once a connection is established. While the connection remains active and errors are handled per protocol, TCP provides:

- Bytes delivered in order within each stream direction.
- Retransmission to recover from lost segments.
- Transport-level transmission error detection.
- Flow control to avoid outpacing the peer's receive capacity.
- Congestion control to regulate load on the network.

TCP does not provide message boundaries for the application. Applications need framing to determine where a request/response or record ends.

### 5.2. A TCP Connection Is Two Byte Streams

Full-duplex TCP allows both sides to send and receive concurrently. Data in the A→B direction and B→A direction each have their own ordering; there is no single global ordering between the two directions.

~~~mermaid
flowchart LR
    A["Endpoint A"] -->|"Byte stream A → B"| B["Endpoint B"]
    B -->|"Byte stream B → A"| A
~~~

### 5.3. A TCP Segment Is Not an Application Message

TCP divides the byte stream into segments for transmission over the network. One application message may span multiple TCP segments; one segment may contain bytes belonging to multiple messages. Segment boundaries are not message boundaries.

Similarly, Ethernet frames, IP packets, TLS records, and HTTP requests belong to different layers. Do not treat one layer's boundary as another layer's boundary unless the protocol defines that relationship.

## 6. UDP: Datagrams Preserve Message Boundaries

### 6.1. Datagram Semantics

UDP provides a datagram model: each send creates an individual datagram; the receiving side retrieves one datagram per receive call according to the API. Datagrams have their own boundaries, unlike TCP streams.

UDP does not inherently provide:

- Delivery guarantees.
- Retransmission when datagrams are lost.
- Arrival ordering.
- Elimination of all duplicates at the application layer.
- Application flow control tailored to consumer demand.

Applications need to design timeouts, retries, sequence numbers, deduplication, or congestion responses themselves if the workload requires them.

### 6.2. Datagrams Can Be Lost or Arrive Out of Order

If a sender transmits D1 then D2, the receiver might receive D2 before D1, receive only one of the two, or receive neither. Message boundaries are preserved for received datagrams, but delivery and ordering are not guaranteed like TCP.

### 6.3. Receive Buffer Too Small

If a datagram is larger than the buffer supplied by the receiver, some APIs may discard the excess data and report a truncation flag or the required size. The truncated remainder usually cannot be retrieved in a subsequent receive call like the remainder of a stream. The receiver needs to choose an appropriate buffer and datagram limit.

### 6.4. Size Limits and Fragmentation

Oversized datagrams can undergo IP fragmentation or fail to traverse paths with low MTU. Fragmentation increases the risk of losing the entire datagram if a single fragment is lost. Many applications choose payloads smaller than the expected path MTU or use application-layer chunking/reassembly with clear limits.

## 7. Message Queues and Brokers

A message queue is an abstraction at the application or middleware layer. Producers send a message to a queue/broker; the broker may store, route, and distribute messages to consumers.

~~~mermaid
flowchart LR
    P1["Producer A"] --> Q["Message broker / queue"]
    P2["Producer B"] --> Q
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
~~~

A message broker can provide features that TCP/UDP do not natively offer:

- Storing messages in queues.
- Acknowledgements from consumers.
- Retries or redelivery.
- Dead-letter queues.
- Routing by topic/key.
- Consumer groups and load distribution.
- Persistence/replication per configuration.

These features depend on the broker and its configuration. An in-memory queue may lose messages when the process stops; a durable broker may still have varying replication/commit levels.

### 7.1. Message Boundary Does Not Mean Exactly-Once

A broker may deliver messages at least once, causing a consumer to receive a message again if an ACK is lost or the consumer crashes after processing but before ACKing. Consumers often need idempotency keys or deduplication.

Exactly-once typically only has meaning within a specific scope, such as atomic consume-process-commit within the same transaction or a supported pipeline. Do not infer exactly-once just because an API receives one message at a time.

### 7.2. Queue Semantics Differ from Datagram Semantics

UDP datagrams are typically transmitted directly between endpoints without a storage broker. A message queue can retain messages while consumers are offline and coordinate retries/acks. Both have message boundaries, but their delivery models differ.

## 8. Framing: Creating Message Boundaries on a Byte Stream

When using TCP or stream IPC, an application needs framing to know where one message ends.

### 8.1. Fixed-Length Framing

Every message has the same size. The receiver reads the exact specified number of bytes for each record:

~~~text
Message size = 16 bytes

Stream:
| 16-byte message A | 16-byte message B | 16-byte message C |
~~~

The advantage is simple parsing. The limitation is waste if payloads vary in size or if flexible versioning is needed.

### 8.2. Delimiter-Based Framing

Messages end with a delimiter, such as newline:

~~~text
{"type":"ping"}\n
{"type":"status"}\n
{"type":"close"}\n
~~~

The receiver reads up to the delimiter and parses one record. If the payload can contain the delimiter, the protocol must define escaping, quoting, or encoding so a delimiter inside content is not mistaken for a boundary.

### 8.3. Length-Prefix Framing

A header specifies how long the payload is:

~~~text
+-------------------+----------------------+
| Length: 4 bytes   | Payload: N bytes     |
+-------------------+----------------------+
~~~

For example, the header stores the payload byte count in network byte order. The receiver reads the full header, parses N, checks limits, and then reads all N bytes before passing the frame to the business parser.

### 8.4. Self-Describing or TLV Framing

Some protocols use type-length-value (TLV), field tags, or self-describing structures. The receiver reads type and length to know how to parse the remainder. This approach supports extensibility, but the parser is more complex and still needs length limits.

### 8.5. Comparing Framing Types

| Type | Advantages | Limitations |
|---|---|---|
| **Fixed length** | Simple parsing, low overhead | Fixed size, hard to extend |
| **Delimiter** | Easy to read/debug, suited for text lines | Needs escaping and handling delimiters in payloads |
| **Length prefix** | Supports variable payloads, exact parsing | Must read full header and payload; must bound length |
| **TLV/self-describing** | Supports types/versions/extensible fields | More complex parser and validation |

## 9. Reading a Complete Frame: Partial Reads Are Normal

A single `read` on a stream can return fewer bytes than needed. A frame-reading function must accumulate until enough data arrives or EOF/error occurs:

~~~text
read_exact(channel, target_length):
    buffer = allocate(target_length)
    offset = 0

    while offset < target_length:
        n = read(channel, buffer[offset:])
        if n == EOF:
            report_incomplete_frame()
        if n == WOULD_BLOCK:
            wait_until_readable(channel)
            continue
        if n > 0:
            offset += n

    return buffer
~~~

This is pseudocode. Real APIs may use async operations, cancellation tokens, timeouts, or return different byte counts/exceptions. If EOF occurs before completing the header or payload, that is an incomplete frame; the application needs to treat it as an abnormal connection termination or handle it per protocol.

### 9.1. Read the Header, Then Read the Payload

With length-prefix framing:

1. Read the complete fixed header.
2. Parse the payload length.
3. Verify the length does not exceed protocol and resource limits.
4. Read the complete payload.
5. Only then pass the frame to the business layer.

Never allocate memory based on an unvalidated length. A peer could send an enormous length to exhaust memory.

### 9.2. A Single Read Can Contain Multiple Frames

If the receive buffer contains bytes for three frames, the parser must extract all three frames, retain any incomplete trailing frame bytes, and continue parsing when new data arrives. Never assume each read corresponds to one frame.

## 10. Writing a Complete Frame: Partial Writes and Serialization

A single write may send only part of the bytes. The sender must loop until the whole frame is accepted or an error occurs:

~~~text
write_all(channel, frame):
    offset = 0
    while offset < frame.length:
        n = write(channel, frame[offset:])
        if n == WOULD_BLOCK:
            wait_until_writable(channel)
            continue
        if n <= 0:
            fail_or_close_connection()
        offset += n
~~~

This is pseudocode for streams. You must handle interrupts, cancellation, timeouts, channel close, and API-specific errors.

### 10.1. Multiple Writers on the Same Stream

If multiple threads write to the same TCP stream concurrently, bytes from different frames can interleave if writing a frame involves multiple operations or the API does not guarantee serializing the entire record. For example:

~~~text
Thread A: header A ---- payload A
Thread B: header B ---- payload B

Possible stream:
header A | header B | payload A | payload B
~~~

The receiver may fail to parse because framing is corrupted. One solution is to use a single dedicated writer task/thread that pulls frames from a queue and writes them sequentially. Alternatively, use a lock around the entire frame, being careful not to hold locks while waiting on slow I/O if the design can avoid it.

### 10.2. Serialize per Frame, Not Only per Write

If a frame is composed of separate header and payload parts, ensure both parts are written in order without another writer interleaving between them. Atomicity of a single system call does not protect a sequence of multiple system calls.

## 11. EOF, Message End, and Connection Close

In a byte stream, EOF typically indicates the sender ended its byte stream in that direction or the connection closed. It is not an arbitrary message delimiter unless the protocol defines stream closure as ending a single session.

Concepts to distinguish:

- **Message end:** boundary of a frame/message.
- **End-of-stream (EOF):** no further bytes will be sent in that stream direction.
- **Half-close:** one side stops sending but can still receive.
- **Connection close:** terminating the connection per transport/API.
- **Application shutdown message:** business-level message requesting session termination.

With TCP, half-close lets one side signal end of outbound data while still receiving responses. For protocols carrying multiple requests over one connection, EOF typically ends the entire stream rather than each individual request.

In message-oriented APIs, an empty message can be a valid message; do not use payload length 0 as an end-of-stream marker unless the protocol explicitly specifies it.

## 12. Ordering, Reliability, and Deduplication

### 12.1. TCP Ordering

TCP delivers bytes in order within a connection. If a segment is lost, TCP may have to wait for retransmission before the application can read subsequent bytes in the stream. This is a form of head-of-line blocking at the TCP layer.

### 12.2. UDP Ordering and Reliability

UDP does not guarantee datagrams arrive in send order or are delivered at all. If an application needs ordering, it can add sequence numbers and a reorder buffer; if it needs reliability, it needs ACKs/retries/timeouts and a deduplication policy.

### 12.3. Message Broker Ordering

A broker may guarantee ordering within a single queue, partition, or key, but does not necessarily guarantee global ordering across multiple partitions/consumers. Check the specific broker semantics and how consumers process concurrently.

### 12.4. Delivery Semantics

| Semantics | Meaning |
|---|---|
| **At-most-once** | Message is not redelivered; may be lost |
| **At-least-once** | Message is retried to increase likelihood of processing; may be delivered multiple times |
| **Effectively-once** | Uses idempotency/deduplication so business effect occurs only once within a defined scope |
| **Exactly-once** | Guaranteed within a defined protocol/transaction scope; not a default property of message boundaries |

## 13. Flow Control, Congestion Control, and Backpressure

Both stream and message systems must prevent producers from overwhelming consumers, though mechanisms differ.

- **TCP flow control:** receiver advertises a receive window so the sender does not exceed the peer's receive buffer capacity.
- **TCP congestion control:** sender adjusts transmission rate according to network congestion signals.
- **Application backpressure:** application limits the number of queued or in-flight requests/messages.
- **Broker prefetch/credit:** consumer receives at most a bounded number of messages before ACKing or replenishing credit.

~~~mermaid
flowchart TD
    P["Producer / sender"] --> Q["Application queue"]
    Q --> T["Transport"]
    T --> R["Receiver / consumer"]
    R -. "flow control / demand" .-> T
    R -. "application backpressure" .-> Q
    Q -. "admission / rate limit" .-> P
~~~

TCP flow control does not protect business queues on the receiving side. The kernel can accept bytes into the socket buffer while application workers cannot keep up. Therefore, bounded queues and limits on in-flight work are needed at the application layer.

## 14. Multiplexing Multiple Messages on One Connection

A byte stream connection can carry multiple request types or multiple logical channels. The protocol needs a way to distinguish them:

- Length prefix to determine frame size.
- Stream/request ID to match responses to requests.
- Type field to distinguish message kinds.
- Sequence number to verify order or detect missing frames.
- Version/flags for protocol extensibility.

~~~text
Frame:
+----------+----------+----------+----------------+
| Length   | Type     | StreamID | Payload        |
+----------+----------+----------+----------------+
~~~

Multiplexing allows reusing a single connection, reducing connection setup overhead. However, if multiple logical streams share one TCP connection, losing one TCP segment can delay bytes of all subsequent logical streams due to TCP ordering. A protocol can solve several issues at the application layer, but it cannot eliminate TCP transport head-of-line blocking.

## 15. Serialization, Encoding, and Versioning

Messages must be represented as bytes for transmission. **Serialization** converts data structures into wire format; **deserialization** parses bytes into structures at the receiving side.

Decisions to specify:

- Text encoding (e.g., UTF-8).
- Byte order for multi-byte integers.
- Signed/unsigned representation and field widths.
- Length and maximum payload.
- Version/schema evolution.
- Optional fields and default values.
- Compression and how pre-/post-compression lengths are determined.
- Checksums or authentication tags if needed.

Do not send the raw in-memory layout of internal structs/objects directly unless the protocol explicitly specifies ABI, alignment, endianness, and versioning. The wire format should be defined independently of how the runtime stores objects in RAM.

### 15.1. Deserializing Untrusted Data

The receiver must treat payloads as untrusted data:

- Check length before allocating.
- Limit nesting depth and field count.
- Validate types/tags and versions.
- Reject integer overflows when computing offsets/lengths.
- Limit decompression cost.
- Avoid deserialization that can instantiate arbitrary classes or execute arbitrary behavior from input.

## 16. Message Size, Batching, and Performance

### 16.1. Messages Too Small

Many tiny messages can create high overhead:

- Header/protocol overhead per message.
- Frequent system calls or scheduling.
- Many ACKs or broker metadata entries.
- Allocation and serialization costs.

Batching multiple items into a single message can increase throughput, but increases latency waiting for the batch to fill, memory footprint, and retry blast radius on failure.

### 16.2. Messages Too Large

Large messages can:

- Require large buffers on sender and receiver.
- Increase serialization/deserialization time.
- Increase risk of allocation spikes or memory pressure.
- Cause one worker to hold resources for a long time.
- Be hard to retry or retransmit partially.

You can split them into chunks with sequence/offset and checksums, or stream large payloads. Define resume/reassembly and limit the number of in-flight chunks.

### 16.3. Batching and Flushing

Batching combines multiple messages into one frame or send. However, if the protocol needs low latency, waiting for a full batch can increase response time. You can flush on size thresholds, time thresholds, or when high-priority messages arrive.

## 17. Choosing Stream or Message by Workload

| Workload | Typically Suitable Choice | Reasons and Notes |
|---|---|---|
| Large file transfer | Byte stream | Continuous processing, resumable by offset if protocol supports |
| Multiple requests/responses on one connection | TCP stream + framing | Stable connection, need to distinguish each request/response |
| Small real-time telemetry | UDP datagram or message protocol | Clear boundaries, can tolerate some sample loss; mind MTU |
| Event processing via broker | Message queue | Has queues, ACKs, retries, and routing per contract |
| Continuous audio/video | Stream or datagram depending on latency/jitter needs | Must handle timing, buffering, and packet loss |
| IPC between processes on same host | Stream, datagram, or sequenced-packet socket | Choose by boundaries, ordering, and OS API |
| Command requiring processing confirmation | Message protocol with application ACK | ACK must define processing/commit milestone |
| Large payloads, many multiplexed requests | Framed stream with IDs | Needs parser, flow control, and head-of-line handling |

## 18. Example: Request/Response over a TCP Stream

Suppose a client sends multiple requests on one connection. The protocol uses a 4-byte length header and a request ID:

~~~text
Frame:
    length: 4 bytes
    request_id: 8 bytes
    type: 1 byte
    payload: length - header_size bytes
~~~

The client can send two frames back-to-back. The server reads the byte stream, parses the full header, validates the length, reads the payload, and puts the request into a worker queue. The response includes the request ID so the client correlates the result with the original request.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant W as Worker
    C->>S: Frame(request 101)
    C->>S: Frame(request 102)
    S->>S: Parse stream framing
    S->>W: Dispatch request 101
    S->>W: Dispatch request 102
    W-->>S: Response 102
    W-->>S: Response 101
    S-->>C: Response(request_id 102)
    S-->>C: Response(request_id 101)
~~~

If the protocol allows parallel processing, responses may return out of request order. Request IDs allow matching responses. If semantics require ordering, the server must serialize or the client must reorder by sequence.

## 19. Example: Message Queue with Acknowledgement

A consumer receives a message from a broker:

1. Broker delivers message with ID.
2. Consumer validates and processes it.
3. Consumer commits results or records idempotency state.
4. Consumer sends ACK.
5. Broker removes message from redelivery state per semantics.

If the consumer crashes after step 3 but before step 4, the broker may redeliver the message. Thus processing needs to be idempotent or deduplicated. If ACKing before commit, the message could be lost from the queue even though business work was not completed.

## 20. Security and Parser Robustness

Framing is the first trust boundary of a protocol. Parser bugs can desynchronize the entire stream or cause excessive resource consumption.

Principles:

- Set a maximum frame/message size.
- Validate length and offset arithmetic to prevent integer overflow.
- Do not allocate based on unvalidated lengths.
- Set timeouts for receiving incomplete headers/payloads.
- Limit the number of frames or requests awaiting parsing.
- Validate delimiters/escaping accurately.
- Verify checksums, MACs, or signatures when required by the protocol.
- Use TLS or an appropriate secure channel when confidentiality/integrity is needed.
- Do not treat TLS record boundaries as application message boundaries.

A peer could send a valid header declaring a huge payload and then drip-feed one byte very slowly. If the server holds buffers and workers indefinitely, this can cause slow-read/slowloris-style resource exhaustion. Deadlines, quotas, and in-flight limits are required.

## 21. Measuring and Diagnosing Streams/Messages

| Metric | Meaning |
|---|---|
| **Bytes sent/received** | Byte volume over the transport |
| **Messages/frames sent/received** | Number of logical units sent/parsed |
| **Frame size distribution** | Distribution of message sizes |
| **Partial read/write count** | How often operations do not process all data in one call |
| **Parse errors/truncated frames** | Framing errors or incomplete data |
| **Queue depth / in-flight messages** | Volume of messages waiting or being processed |
| **Queueing and processing latency** | Separate queue wait time and processing time |
| **Retransmission/loss** | Transport/network metrics if available |
| **ACK latency** | Time to reach acknowledgment milestone |
| **Reconnect and retry rate** | Frequency of disruptions and resends |
| **Dropped/rejected messages** | Messages discarded or refused |

### 21.1. Some Symptoms

- Server receives many bytes but produces no frames: wrong framing, missing bytes, or incomplete peer sends.
- Parse errors spike after reconnect: parser failed to reset partial frame state or protocol version mismatch.
- Queue grows while received bytes are steady: slow consumer or bottlenecked message processing.
- UDP loss increases with large messages: check MTU, fragmentation, and receive buffers.
- TCP latency rises despite high network throughput: check retransmissions, congestion, and head-of-line blocking.
- Messages get redelivered: check ACK timing, consumer crashes, and idempotency.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “One TCP write corresponds to one TCP read.” | TCP is a byte stream; read can return a portion or multiple writes combined. |
| “A TCP packet is an application message.” | TCP segments and application frames belong to different layers. |
| “TCP preserves message boundaries.” | TCP preserves byte order; the application must frame messages itself. |
| “UDP datagrams are always delivered.” | UDP does not guarantee delivery, ordering, or retransmission. |
| “Message boundary means exactly-once.” | Boundaries only delimit units; delivery/processing guarantees are separate issues. |
| “If one read gets the full header, the payload is also present.” | The payload may arrive across multiple subsequent reads. |
| “One write always sends the whole frame.” | Stream writes can be partial; a write-all loop is needed. |
| “Length prefixes can be trusted directly.” | Length and limits must be validated before allocating/reading payload. |
| “Delimiters do not need escaping.” | Payloads may contain the delimiter; the protocol must define encoding/escaping. |
| “A message queue is always durable.” | Durability depends on the broker, storage, and configuration. |
| “ACK means the message is committed.” | ACK only confirms the milestone defined by the protocol. |
| “Multiple threads can write to the same stream and keep frames intact.” | Entire frames must be serialized or written via a dedicated writer. |
| “A TLS record is an application message.” | TLS secures records at the security layer; application framing remains separate. |
| “TCP flow control limits business queues.” | TCP protects receive buffers; the application needs its own backpressure and queue bounds. |

## 23. How to Think About Byte Streams and Messages

~~~text
          APPLICATION DATA
                 |
          CHOOSE SEMANTICS
             /       \
        BYTE STREAM   MESSAGE
            |           |
       DEFINE FRAME   MESSAGE BOUNDARY
            |           |
       READ/WRITE     SEND/RECEIVE
       PARTIAL SAFE   SIZE/TRUNCATION SAFE
            \           /
          DELIVERY / ORDERING
                 |
        ACK / RETRY / IDEMPOTENCY
                 |
       BACKPRESSURE / RESOURCE LIMITS
~~~

A byte stream provides an ordered sequence of bytes, so the application must define framing. Message-oriented communication preserves message boundaries at its layer, yet does not automatically guarantee delivery, ordering, durability, or exactly-once processing. TCP is a stream; UDP is a datagram; a message broker is a message abstraction with additional semantics per configuration.

When designing communication, define **the logical data unit, how boundaries are encoded, size limits, partial read/write behavior, required ordering and reliability, ACK/retry behavior, as well as backpressure and buffer lifetimes**. Properly distinguishing streams from messages helps build protocols that parse safely, withstand load, and operate reliably across runtimes, independent of any specific programming language.
