# TCP: Reliable Byte Stream and Independence from Message Boundaries

TCP is commonly described as a reliable data transfer protocol. That means the application receives an **ordered byte stream**, not a sequence of messages whose boundaries are preserved as sent by the application. If a program calls send() three times with three separate chunks of data, the receiving side might read them in one recv(), multiple recv() calls, or other combinations. TCP guarantees byte ordering within the stream; the application must determine where one message ends and the next begins.

This lesson belongs to the **TCP and UDP** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. Understanding the byte-stream property connects socket programming with the operating system, kernel buffers, network interface cards, and distributed systems. It is essential knowledge when building HTTP, RPC protocols, client-server services, file transfers, and handling network errors.

After this lesson, you can:

- Explain that TCP provides a bidirectional, reliable, and ordered byte stream.
- Describe the roles of sequence numbers, ACKs, retransmission, and checksums.
- Distinguish a TCP segment from an application-layer message.
- Explain why boundaries between write calls are not preserved on the read side.
- Design framing using fixed length, delimiters, or length prefixes.
- Handle partial reads, partial writes, EOF, timeouts, and disconnects.
- Distinguish TCP reliability from business-level acknowledgments at the application layer.

## 1. What Does TCP Provide to Applications?

**Transmission Control Protocol (TCP)** is a transport-layer protocol that provides a logical connection between two endpoints. TCP is commonly used when an application needs an ordered data stream and a retransmission mechanism when data is lost or corrupted in transit.

A TCP connection has these key characteristics:

- **Connection-oriented:** the two endpoints establish connection state before exchanging normal data.
- **Reliable:** TCP detects loss and transmission errors, using ACKs and retransmission to recover the byte stream while the connection remains active.
- **In-order:** data is delivered to the application in the order of bytes sent.
- **Byte-stream:** TCP does not preserve application message boundaries.
- **Full-duplex:** both send and receive directions can operate concurrently, each with its own byte stream.
- **Flow control and congestion control:** TCP regulates the amount of in-flight data to match the peer's receiving capacity and network conditions.

Applications interact with a socket like a stream reader/writer. TCP does not require the application to care which segment each byte was placed in, how many routers a segment crossed, or how many times it had to be retransmitted.

### 1.1. TCP and the Application Layer

Consider an application sending requests to a server:

```text
Client application
    |
    | write bytes
    v
Operating system TCP socket
    |
    | split into TCP segments as needed
    v
IP -> Ethernet/Wi-Fi -> network
    |
    v
Server TCP socket
    |
    | deliver bytes in order
    v
Server application
```

Boundaries between client write calls do not necessarily reappear on the server side. The server sees a continuous byte stream; the application protocol must specify how to identify headers, bodies, records, or messages.

### 1.2. TCP Is Not a Message Protocol

Some application-layer protocols define their own messages or records. TCP merely transports their bytes. If an application wants to send a message with an 8-byte header and a 200-byte payload, it must define how the receiver knows the first 8 bytes are the header and the next 200 bytes are the payload.

Do not conflate:

| Concept | Layer | Meaning |
| --- | --- | --- |
| Application message | Application | Logical unit defined by the application protocol |
| TCP byte stream | Transport | Ordered sequence of bytes between two endpoints |
| TCP segment | Transport | Unit packaged by TCP for transmission over IP |
| IP packet | Network | IP datagram carrying a TCP segment |
| Ethernet frame | Link | Frame carrying a packet on a LAN link |

One application message can span multiple TCP segments; one TCP segment can also contain bytes belonging to multiple application messages if writing patterns and buffering allow.

## 2. TCP Is an Ordered Byte Stream

Imagine a client sends the byte sequence:

```text
HELLO-WORLD
```

TCP numbers byte positions in the stream. If the first byte has sequence number 1000, subsequent bytes take numbers 1001, 1002, ... In TCP, a sequence number represents a **byte position**, not the sequence number of an application message.

```text
Byte:       H E L L O - W O R L D
Sequence: 1000 ...                 1010
```

The receiver may receive a segment containing bytes at later positions before a segment containing bytes at earlier positions. TCP holds early-arriving bytes in a buffer and only delivers the stream to the application in order. When the missing bytes arrive or are successfully retransmitted, the stream can advance.

### 2.1. Example of Data Split into Segments

Suppose an application writes 1,000 bytes. TCP can package the data into segments sized appropriately for MSS and path conditions. An illustrative example:

```text
Application writes:
  [byte 0 ................................ byte 999]

TCP may transmit:
  Segment A: bytes 0   - 399
  Segment B: bytes 400 - 799
  Segment C: bytes 800 - 999
```

This is only an example of splitting data, not a rule that TCP always uses exactly three segments or those exact sizes. Actual sizes depend on MSS, MTU, congestion window, receive window, offload mechanisms, transmission scheduling, and many other factors.

### 2.2. Splitting/Coalescing Data Independent of Send Calls

An application might send:

```text
send("HELLO")
send("WORLD")
```

The receiving side might observe:

```text
recv() -> "HELLOWORLD"
```

Or:

```text
recv() -> "HEL"
recv() -> "LOWO"
recv() -> "RLD"
```

Or another combination. All of these outcomes are valid TCP behavior because the protocol guarantees byte order, not that each write corresponds to one read.

Even if each write happens to produce a separate segment during a test run, the application must not rely on that. The TCP stack may coalesce or split data; the network may delay segments or trigger retransmissions; the socket API returns data according to what is currently available in the receive buffer.

### 2.3. A TCP Segment Is Not a Message

A TCP segment has a header containing source port, destination port, sequence number, acknowledgment number, flags, window, and checksum, among other fields. A segment's payload is simply a slice of bytes from the stream.

A segment may:

- Contain part of an application message.
- Contain a complete small message.
- Contain the end of one message and the start of the next message.
- Contain no application payload, such as a pure ACK or connection-control segment.

Therefore, you cannot use segment counts, the PSH flag, or a single socket read to determine application-protocol message boundaries.

## 3. Sequence Numbers, ACKs, and Retransmission

TCP achieves reliability by numbering bytes, acknowledging received data, and retransmitting when missing data is detected or a timeout expires. This mechanism operates at the two TCP endpoints; intermediate routers do not need to understand TCP sequence numbers to forward IP packets.

### 3.1. Sequence Numbers Count Bytes

A TCP sequence number is 32 bits long and advances by the number of data bytes sent. SYN and FIN each consume one sequence number even though they carry no application data bytes. You should not think of a sequence number as a simple segment counter.

Example of a segment with:

```text
Sequence number = 1000
Payload length  = 500 bytes
```

Unless special conditions occur, the next byte after this payload has sequence number 1500. TCP uses modulo 2^32 arithmetic and window rules to handle sequence number wrap-around.

### 3.2. ACK Is the Next Expected Byte Number

Normal ACKs are **cumulative**: the ACK number equals the next sequence number expected by the receiver. If a receiver sends ACK 1500, it means it has contiguously received every byte before 1500 and is waiting for byte 1500 next.

```text
Sender                         Receiver
  |                               |
  |--- Seq=1000, 500 bytes ------>|
  |                               |
  |<----------- ACK=1500 ---------|
  |                               |
```

If a segment containing bytes from 1500 onward arrives before a missing gap of bytes, the receiver can hold the out-of-order data and continue sending cumulative ACKs for the missing position. The sender uses ACKs, timers, and other loss signals to decide when to retransmit.

### 3.3. Segment Loss and Retransmission

Suppose the sender transmits bytes 1000–1499 and 1500–1999. If the first segment is lost while the second arrives, the receiver cannot yet deliver the later portion to the application as a continuous stream because bytes 1000–1499 are missing.

```text
Sender                         Receiver
  |                               |
  |--- Seq 1000-1499 ----X        |  (lost)
  |                               |
  |--- Seq 1500-1999 ------------>|
  |                               |
  |<----------- ACK 1000 ---------|
  |                               |
  |--- retransmit 1000-1499 ----->|
  |                               |
  |<----------- ACK 2000 ---------|
```

Once the missing portion arrives, the receiver can acknowledge contiguously up to byte 2000. Subsequent data may already be in the buffer, so the entire stream does not necessarily need to be retransmitted.

### 3.4. Loss Detection Mechanisms

TCP can infer data loss from:

- **Retransmission timeout (RTO):** no matching ACK is received within the calculated waiting interval.
- **Duplicate ACK:** multiple repeated ACKs for the same missing byte may indicate a lost segment.
- **Selective Acknowledgment (SACK):** when negotiated and used, the receiver can report blocks of bytes received out of order, helping the sender know which portions need retransmission.
- Other loss detection and recovery algorithms implemented by the TCP stack.

TCP uses adaptive algorithms to compute timeouts and control retransmission. You should not assume a single fixed timeout value applies to every connection.

### 3.5. Checksums and Limits of Reliability

The TCP checksum helps detect errors in the TCP header and payload during end-to-end transmission. If a checksum is invalid, the segment is discarded and TCP can recover via retransmission if needed. A checksum is not a digital signature, does not authenticate the sender's identity, and does not protect against intentional modification by an attacker.

TCP also cannot guarantee that the application at the other end has processed the data in a business sense. TCP can confirm that bytes reached the peer's TCP stack; that does not mean the data was written to a database, processed successfully, or committed in a transaction.

## 4. Receive Window and Flow Control

The receiver has a finite buffer. If the sender transmits faster than the receiving application reads data, the receive buffer can fill up. TCP uses **flow control** to limit how much unacknowledged data the sender can keep in flight.

### 4.1. Receive Window (rwnd)

The receiver advertises a **receive window (rwnd)** to indicate how many more bytes it can accept beyond the current ACK position. The sender must respect this window to avoid overflowing the peer's receive buffer.

```text
Receiver buffer
+---------------------------------------+
| bytes received, awaiting app read     |
+---------------------------------------+
| remaining free capacity               | -> advertised receive window
+---------------------------------------+
```

If the server application does not read from the socket for a long time, the buffer can fill and the receive window shrinks, potentially down to 0. The sender must slow down or stop sending new data until the receiver advertises an open window again.

### 4.2. Flow Control Differs from Congestion Control

Both mechanisms limit in-flight data, but they protect different targets:

| Mechanism | What Does It Protect? | Key Information |
| --- | --- | --- |
| Flow control | Receiver and receive buffer | Receive window (rwnd) |
| Congestion control | Network along the path | Congestion window (cwnd) and congestion signals |

The sender is typically constrained by an effective send window based on the smaller of rwnd and cwnd (along with other protocol rules). The receive window reflects the peer's capacity to receive; the congestion window reflects how much data the sender is allowed to inject into the network according to the congestion control algorithm.

Congestion control includes algorithms such as slow start, congestion avoidance, and packet loss recovery mechanisms. Details depend on the TCP variant and operating system. The core point here is that TCP does not just retransmit upon data loss; it also adjusts its rate to avoid overloading the network.

### 4.3. Backpressure from the Application

If the receiving application processes data slowly, data accumulates in the socket receive buffer. As the buffer nears capacity, TCP reduces the receive window to apply **backpressure** on the sender. This is a useful mechanism in streaming services, though applications still need to bound queue sizes and handle slow clients to avoid unbounded memory consumption.

On the sending side, if the socket send buffer is full, a write operation may block or return a try-again status depending on the API and nonblocking mode. That does not mean the peer has received or processed data; it only reflects the local stack's capacity to accept more data.

## 5. Message Boundaries Belong to the Application Layer

Because TCP is a byte stream, the application protocol must define **framing**: how to distinguish one message from the next. There are three common approaches.

### 5.1. Fixed Length

Every record has the same number of bytes. For instance, a sensor record always consists of a 4-byte device ID, an 8-byte timestamp, and a 4-byte value.

```text
Record 1: [16 bytes]
Record 2: [16 bytes]
Record 3: [16 bytes]
```

The receiver simply reads 16 bytes for each record. This approach is simple, but wasteful if content varies in length and requires exact agreement on how each field is encoded.

### 5.2. Delimiter

A message ends with a special byte sequence, such as a newline:

```text
STATUS OK\n
COUNT 25\n
QUIT\n
```

The receiver accumulates bytes until it encounters the delimiter, extracts one message, and keeps the remainder for the next processing step.

You must define how to handle delimiters appearing inside the content. For example, if the payload is arbitrary text that may contain newlines, the protocol needs escaping, quoting, or another mechanism to avoid mistaking content delimiters for message-ending delimiters.

Text-line protocols such as many command/response protocols use delimiters. Some protocols specify CRLF (\r\n) instead of a single LF; both sides must follow the exact rule.

### 5.3. Length Prefix

A message begins with a length field specifying how many payload bytes follow:

```text
+----------------+---------------------------+
| Length: 4 bytes| Payload: Length bytes     |
+----------------+---------------------------+
```

Example with a 4-byte big-endian header:

```text
00 00 00 05 | H E L L O
     5      | 5-byte payload
```

The receiver reads the full 4-byte header, decodes the length, checks bounds, and then reads that exact number of payload bytes. Length-prefix framing suits variable-size messages and binary payloads that may contain any byte value.

Never allocate memory using an unchecked length. A corrupted header or one sent by a malicious client can declare an enormous size to exhaust memory. The protocol must define a maximum frame size and reject frames that exceed the limit.

### 5.4. Comparing Framing Strategies

| Framing Approach | Advantages | Limitations | Best Suited When |
| --- | --- | --- | --- |
| Fixed length | Easy to parse, minimal metadata | Inflexible for variable payloads | Fixed-structure records |
| Delimiter | Easy to read and debug with text | Requires escaping or clear delimiter rules | Line-based text protocols |
| Length prefix | Supports binary payloads and variable lengths | Must read header first and check limits | RPC, binary protocols, variable-sized messages |

There is no single best framing strategy. Choose based on data type, interoperability, parser complexity, size limits, and streaming needs.

## 6. Socket Reads and Writes: Partial I/O Is Normal

Socket APIs typically operate on buffers and byte counts, not messages. Consequently, a read call can return fewer bytes than requested by the application; a write call may also accept only part of a buffer.

### 6.1. Partial Read

For a TCP stream socket:

- recv(n) can return anywhere from 1 to n bytes depending on available data and socket state.
- recv(n) does not mean "read exactly one message" or "read all n bytes."
- On a blocking socket, the call may wait for data and still return fewer than n bytes.
- Returning 0 bytes when a positive amount was requested usually indicates that the peer performed an orderly close of its sending direction and all bytes prior to the FIN have been read.

The application needs a loop to accumulate enough header/payload bytes according to the chosen framing.

### 6.2. Partial Write

With the socket send() API, the return value can be less than the number of bytes requested to write. The application must continue from the unsent byte offset:

```python
def send_all(sock, data):
    view = memoryview(data)
    while view:
        sent = sock.send(view)
        if sent == 0:
            raise ConnectionError("socket closed during send")
        view = view[sent:]
```

This is a Python example for a blocking socket; production code must also handle timeouts, nonblocking I/O, cancellation, and appropriate exceptions. Some libraries provide sendall() to perform a similar loop. If sendall() raises an error, do not assume the peer received zero bytes: part of the data may have been sent before the error occurred.

### 6.3. Reading the Exact Number of Bytes Needed

With framing consisting of a header and payload, the application can implement a helper to read the exact byte count:

```python
def recv_exact(sock, size):
    chunks = []
    remaining = size
    while remaining:
        chunk = sock.recv(remaining)
        if chunk == b"":
            raise EOFError("peer closed before frame was complete")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)
```

This function illustrates blocking sockets and assumes size has already been validated as non-negative and within protocol limits. With nonblocking sockets, you must handle BlockingIOError/readiness notifications instead of looping directly as shown above.

### 6.4. Example: Reading a Length-Prefixed Message

Suppose the header is a 4-byte unsigned integer in network byte order (big-endian), with a maximum payload of 1 MiB:

```python
import struct

MAX_FRAME = 1024 * 1024

def recv_frame(sock):
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_FRAME:
        raise ValueError("frame too large")

    payload = recv_exact(sock, length)
    return payload
```

The ! in struct specifies network byte order (big-endian) and standard packing. This example assumes the protocol uses only a 4-byte length field followed immediately by the payload. A real protocol needs to define version, message type, authentication, timeouts, and behavior when the header is invalid.

### 6.5. The Parser Must Retain Leftover Data

Suppose a single recv() returns:

```text
[length=3][ABC][length=4][WXYZ]
```

This contains two complete frames in one read. The parser must process the first frame and then continue processing the second frame. Conversely, a header or payload might arrive partially; the parser must retain incomplete data in a buffer for the next read.

A streaming parser typically has states:

1. Waiting for a complete header.
2. Length known and waiting for the complete payload.
3. One complete frame ready to pass to application logic.
4. Remaining data left to parse further.

Never assume every recv() starts cleanly at the beginning of a frame or ends cleanly at the end of a frame.

## 7. Closing Connections, EOF, and Half-Close

TCP is full-duplex: the two byte directions have independent termination states. When one side has no more data to send, it can close its sending direction with a FIN while continuing to receive data from the peer.

### 7.1. FIN and EOF

When an endpoint sends FIN, it announces that no more bytes will follow in its sending direction. The peer acknowledges the FIN, and once the application has read all previously received data, a read operation can return 0 bytes (EOF).

EOF is a signal of **the end of the byte stream in that direction**, not an ordinary message delimiter. If an application protocol uses EOF to terminate a message, it must specify that a connection carries only one message or clearly define how streams are reused.

### 7.2. Half-Close

A client can send its entire request, shut down its sending direction, and then continue reading the response:

```text
Client                         Server
  |--- request bytes ----------->|
  |--- FIN --------------------->|
  |                              | reads full request, sees EOF
  |<--- response bytes ----------|
  |<--- FIN ---------------------|
  | reads response until EOF     |
```

Half-close is useful when a client wants to signal "I am done sending my request" while still waiting for the server to return results. Specific APIs typically provide an operation like shutdown(SHUT_WR) to close the sending direction without immediately closing the receiving direction.

### 7.3. FIN vs. RST

- **FIN** indicates an orderly end to one stream direction. Data sent before FIN is processed in order.
- **RST** resets the connection, usually indicating an error or abnormal termination; the application may receive an error rather than a normal end of stream.

Applications must distinguish a valid protocol EOF from a reset connection or timeout error. If the peer sends FIN before a frame is complete, that is usually a truncated message and should be treated as a protocol error.

## 8. TCP Reliability Does Not Mean Business Success

TCP confirms that bytes reached the peer's TCP stack, but it does not know what the server application did with those bytes.

For example, a client sends a money transfer request:

1. TCP delivers all request bytes to the server and receives an ACK.
2. The server reads the request.
3. The server executes the transaction, but the process crashes before sending the response.
4. The client does not know whether the transaction committed or not.

If the client simply resends the request, the transaction could be executed twice unless the application has duplicate protection. This is an application-layer problem that cannot be solved by TCP retransmission alone.

### 8.1. Application-Level Acknowledgment

For critical operations, the application protocol can return a response confirming processing status, for example:

```text
request_id = 8f31
operation  = transfer

response:
request_id = 8f31
status     = committed
```

The client needs to know what the response confirms: whether the server received the request, validated it, queued it, or durably committed the data. These states are distinct and must be clearly defined.

### 8.2. Idempotency and Retries

If a client retries after a timeout, the server may have already processed the earlier request. For operations with side effects, the protocol should support an **idempotency key** or unique request ID so the server recognizes duplicate requests and returns the existing result instead of executing the operation again.

A typical design includes:

- The client generates a unique request ID for one logical operation.
- The server stores the request ID alongside its status/result for an appropriate retention window.
- If the same ID arrives again, the server does not execute the side effect a second time.
- The client retries according to a policy with limits, backoff, and timeouts.

Idempotency must be implemented alongside appropriate storage transactions; simply adding an ID to the payload without atomic checking on the server is insufficient to prevent duplicate processing.

## 9. Factors Affecting How Data Appears

Applications should not rely on packet timing or how TCP splits segments to infer message boundaries. Several mechanisms can affect latency and how data is coalesced:

### 9.1. Nagle and Delayed ACK

**Nagle's algorithm** can coalesce small chunks of data while unacknowledged data is still outstanding, in order to reduce the number of small segments. The receiver may also delay ACKs under certain conditions to piggyback acknowledgments with reverse-direction data or reduce ACK traffic. Certain request/response patterns combined with these behaviors can introduce unwanted latency.

Some low-latency interactive applications may consider TCP_NODELAY, but you should measure and understand the workload. Disabling Nagle does not create message boundaries and does not replace framing; it only affects how small writes are transmitted.

### 9.2. PSH Is Not a Message Terminator

The **PSH (Push)** flag in TCP relates to delivering data to the receiving application promptly according to protocol semantics. Applications should not use PSH as a delimiter or assume a segment with PSH corresponds to exactly one message. Standard socket APIs do not expose message boundaries based on this flag.

### 9.3. MSS, MTU, and Segment Size

**MSS (Maximum Segment Size)** is the maximum amount of TCP payload data an endpoint announces it is willing to receive in one segment; this value is advertised via the MSS option in SYN. MSS is typically related to the path MTU minus IP/TCP headers, though options, tunnels, and actual path conditions can complicate the calculation.

MSS affects how TCP divides the byte stream into segments. It does not limit application message size: one message can be much larger than MSS and transmitted across many segments. Conversely, one segment can hold bytes from multiple application messages.

### 9.4. Offloads and Packet Capture

NICs and operating systems can use TCP segmentation offload (TSO), generic segmentation offload (GSO), receive coalescing (GRO/LRO), or similar mechanisms. Consequently, a packet capture on a host may display a data block larger than the actual segment sent on the wire, or show an incomplete checksum at capture time. Accurate analysis requires knowing where the capture was taken and which offloads are enabled.

## 10. Small TCP Protocol Design Example

Suppose we build a service that sends device control commands. Each message uses length-prefix framing:

```text
Header:
  version      1 byte
  message_type 1 byte
  payload_len  4 bytes, unsigned big-endian

Payload:
  payload_len bytes

Maximum payload: 64 KiB
```

Protocol rules:

- The receiver must read all 6 header bytes before parsing.
- version must be a supported version.
- message_type must be in the list of valid message types.
- payload_len must not exceed 65,536 bytes.
- The receiver reads the exact declared payload length; if EOF occurs before completion, the frame is truncated.
- One TCP connection can carry multiple consecutive frames; the parser must handle both multiple frames in one read and frames arriving across partial reads.
- Responses must contain a request ID or correlation ID if the client needs to match requests and responses.
- Operations with side effects require an idempotency key or clear retry rules.

Parser flow:

```mermaid
flowchart TD
    A["Receive more bytes from socket"] --> B{"Have 6 header bytes?"}
    B -- "No" --> A
    B -- "Yes" --> C["Decode version, type, length"]
    C --> D{"Valid header and length within limit?"}
    D -- "No" --> E["Reject / close connection per policy"]
    D -- "Yes" --> F{"Have payload_len bytes?"}
    F -- "No" --> A
    F -- "Yes" --> G["Assemble complete message"]
    G --> H["Pass to application logic"]
    H --> I{"Data remaining in buffer?"}
    I -- "Yes" --> B
    I -- "No" --> A
```

The parser must handle payload length 0, multiple messages in the same buffer, invalid headers, mid-frame timeouts, and the peer closing the connection while a frame is incomplete. It is also necessary to cap total buffered memory per connection so slow or malicious clients cannot hold unbounded memory.

## 11. Common Mistakes in TCP Programming

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Assuming one send corresponds to one recv | Parser receives merged or split messages | Define framing at the application layer |
| Assuming recv(n) always returns all n bytes | Incomplete header/payload reads | Accumulate data in a loop until sufficient |
| Ignoring send return value | Unsent data gets lost | Continue from returned offset or use a send-all API |
| Not bounding length in header | Memory exhaustion or DoS | Validate maximum frame size before allocating |
| Using a delimiter without escaping | Incorrect message splitting when payload contains delimiter | Define escaping or use length-prefix |
| Treating TCP ACK as committed business work | Retries may cause duplicate side effects | Application responses, request IDs, and idempotency |
| Treating EOF as an empty message | Confusing connection close with payload | Handle EOF based on parser state and framing |
| Omitting timeouts or buffer limits | Slow connections hold resources long | Timeouts, backpressure, connection and queue limits |
| Using PSH or segment boundaries as delimiters | Parser relies on unguaranteed TCP behavior | Use explicit framing |

## 12. Self-Check Questions

**Question 1.** A client calls send() three times, and the server calls recv() once. Will the server necessarily receive three separate blocks?

**Answer:** No. TCP provides a byte stream; a single recv() may receive bytes from one, multiple, or partial send() calls.

**Question 2.** What does ACK number 5000 mean in a standard cumulative ACK?

**Answer:** The receiver has contiguously received every byte prior to sequence number 5000 and is expecting byte 5000 next.

**Question 3.** If the segment containing bytes 1000–1499 is lost while segment 1500–1999 arrives, can the receiving application immediately read the later segment as a continuous stream?

**Answer:** No. TCP buffers out-of-order data and waits for the missing bytes so it can deliver an ordered stream.

**Question 4.** Why must a length-prefixed protocol enforce a maximum length limit?

**Answer:** An untrusted header can declare an enormous payload length, causing the server to allocate excessive memory or hold resources waiting for data that never arrives.

**Question 5.** What does recv() returning b"" on a blocking TCP socket when requesting a positive byte count usually mean?

**Answer:** The peer has orderly closed its sending direction and all data prior to the FIN has been read. If the parser was waiting for an incomplete frame, that frame is truncated.

**Question 6.** Does a TCP ACK for a transfer request prove the transaction was committed?

**Answer:** No. An ACK confirms that data reached the peer's TCP stack; the application needs a business-level response and idempotency mechanisms to handle timeouts/retries safely.

**Question 7.** Name three common framing approaches for TCP.

**Answer:** Fixed length, delimiter, and length prefix. Choose based on payload structure and protocol rules.

## Key Takeaways

TCP provides a **bidirectional, reliable, and ordered byte stream**. Sequence numbers count bytes; ACKs confirm the next expected byte position; retransmission recovers lost data; flow control and congestion control regulate in-flight data. These mechanisms spare the application from handling individual segments, but TCP **does not preserve message boundaries**.

Applications must define their own framing, handle partial reads/writes, bound buffer sizes, recognize EOF, and distinguish stream termination from connection errors. For important business operations, application-layer acknowledgments and retry/idempotency designs are essential. When building network services, treat TCP as an ordered byte stream and let the application protocol decide how to divide that stream into messages.
