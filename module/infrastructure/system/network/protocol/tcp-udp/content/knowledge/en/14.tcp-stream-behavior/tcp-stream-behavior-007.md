# PSH Does Not Create Message Boundaries

In module `NETWORK_PROTOCOL_TCP_UDP`, we learn that TCP carries a connection-oriented byte stream, whereas UDP sends independent datagrams. TCP provides byte ordering, ACKs, and retransmission on loss; flow control and congestion control help adapt transmission to both endpoints and network capacity. However, TCP only guarantees a continuous byte stream in each direction. It does not preserve boundaries between application `send()` or `write()` calls.

The **PSH (Push)** flag in the TCP header often leads beginners to assume that each segment with PSH corresponds to one application message. That understanding is incorrect. PSH relates to requesting early delivery of received data up to the application; it is not a message delimiter and does not indicate where an application write begins or ends. To exchange discrete messages over TCP, the application must define its own framing (message framing rules).

## 1. TCP provides a byte stream, not messages

When an application sends data over TCP, TCP treats the data as a continuous sequence of bytes. TCP numbers the bytes, divides data into segments suited to transmission limits, retransmits when needed, and delivers bytes to the receiving application in order. The boundaries of write calls on the sending side are not preserved on the receiving side.

For example, suppose an application sends two messages:

```text
Write 1: "HELLO"
Write 2: "WORLD"
```

TCP sees only a byte stream:

```text
HELLOWORLD
```

The receiving side may read the data in any of the following splits, depending on arrival timing and how the application calls `recv()`:

```text
Read 1: "HELLO"       Read 2: "WORLD"

or

Read 1: "HE"          Read 2: "LLOWOR"       Read 3: "LD"

or

Read 1: "HELLOWORLD"
```

All three outcomes are valid. The receiving application cannot infer message boundaries solely from the number of `recv()` calls or the number of TCP segments appearing on the network.

This stems from the byte-stream model:

- One `send()` can be split by TCP into multiple segments.
- Multiple `send()` calls can be coalesced by TCP into the same segment or transmission burst.
- One `recv()` can return part of a message, exactly one message, or data belonging to multiple messages.
- Segment sizes on the network also depend on MSS, MTU/PMTU, receive window, congestion window, and path conditions.

Therefore, TCP guarantees byte ordering and reliability, not application message boundaries.

## 2. What does the PSH flag mean?

PSH is a single bit in the TCP header. It signals the *push* function: the sender requests that data be pushed out, and the receiver is requested to pass received data up to the receiving application as soon as possible. In TCP descriptions, PSH is often set on the final segment of a pushed burst of data.

When reading this flag, keep its exact scope in mind:

- PSH is a signal related to delivering data through TCP to the receiving application.
- PSH does not carry a message sequence number, message length, or message terminator.
- PSH does not turn TCP into a message-oriented protocol.
- Applications should not wait for PSH before reading data; data can be delivered to the application before any segment carrying PSH is seen.
- How a TCP stack and operating system handle buffering, segmentation, and pushing can vary.

A segment can carry both PSH and ACK simultaneously:

```text
TCP flags: PSH, ACK
Sequence number: 1001
Acknowledgment number: 5001
TCP payload: 32 bytes
```

In this example, ACK means the segment also carries acknowledgment information for bytes in the reverse direction; PSH indicates a push signal for data in the current direction. The two flags serve different functions and can appear together.

### How PSH differs from other TCP flags

| Flag | Primary meaning | Marks application message boundaries? |
|---|---|---|
| SYN | Establishes a connection and synchronizes initial sequence numbers. | No |
| ACK | The Acknowledgment Number field carries a valid TCP data/sequence acknowledgment. | No |
| PSH | Signals the push function, requesting prompt delivery of data up to the application. | No |
| FIN | Indicates the sender has finished sending data in that direction and begins closing the stream. | No; FIN ends one TCP stream direction, not individual messages. |
| RST | Aborts or refuses a connection under TCP conditions. | No |
| URG | Indicates the Urgent Pointer field is valid. | No |

PSH is not ACK: seeing PSH does not prove the receiver acknowledged the data. Nor is PSH FIN: a connection can continue exchanging data after a segment carrying PSH.

## 3. Why is PSH not a message delimiter?

A message delimiter must let an application determine precisely where one message ends and the next begins. PSH provides no such information.

Suppose an application sends three messages of varying lengths. TCP can split and coalesce data into segments based on transmission conditions:

```text
Application messages:
  [LOGIN] [QUERY:users] [LOGOUT]

TCP byte stream:
  LOGINQUERY:usersLOGOUT

One possible segmentation:
  Segment 1: LOGINQU
  Segment 2: ERY:usersLO
  Segment 3: GOUT
```

Even if a capture shows PSH on Segment 1 or Segment 3, that flag does not reveal the original message boundaries. The TCP stack sets PSH based on its implementation and how data is pushed; the receiving application must never rely on PSH positions to separate `LOGIN`, `QUERY:users`, and `LOGOUT`.

Key reasons:

1. **Write calls and segments do not map one-to-one.** One write can become multiple segments; multiple writes can be coalesced.
2. **TCP is a continuous stream.** Sequence numbers count bytes, not application messages.
3. **PSH carries no length or message ID.** It does not tell you how many bytes belong to a message.
4. **The TCP stack controls transmission.** Segmentation, buffering, and send timing vary with load, windows, and path conditions.
5. **Standard socket APIs do not expose PSH boundaries to applications.** Applications read bytes from the stream and must interpret them according to their own protocol.

TCP specifications also require that a receiver must not wait for the PUSH flag before passing data up to the application. Therefore, if an application waits for PSH to assume a message is complete, it may wait indefinitely or misparse data.

## 4. Applications must define framing themselves

Framing is the rule that lets an application recognize the start and end of each message in a TCP byte stream. An application protocol must choose a clear rule and apply it consistently at both endpoints.

Three common approaches are fixed length, delimiters, and length prefixes.

### 4.1. Fixed-length messages

If every message has the exact same size, the receiver can read the specified number of bytes for each message.

For example, if a protocol defines every message as exactly 16 bytes:

```text
Byte stream: [16 bytes][16 bytes][16 bytes]...
```

Pros:

- Simple parsing logic.
- No length field or terminator required.
- Easy to inspect in captures.

Cons:

- Unsuitable when content varies widely in size.
- Must define padding and how to represent data shorter than 16 bytes.
- The receiver must still read all 16 bytes; a single `recv(16)` can still return fewer than 16 bytes.

### 4.2. Delimiter

Messages end with a designated character or byte sequence, such as newline (`\n`):

```text
PING\n
STATUS\n
QUIT\n
```

The receiver accumulates bytes until it finds the delimiter, then takes the bytes preceding the delimiter as one message. This fits line-based text protocols well.

Limitations to handle:

- If the delimiter can appear inside the content, the protocol must have an escaping or encoding mechanism to distinguish data from the terminator.
- A message can span multiple reads; the delimiter may appear at the end of one read or be split across two reads.
- Buffer size limits are needed to prevent a peer from sending unbounded data without a delimiter.

### 4.3. Length prefix

A message begins with a length field, followed by the exact declared number of payload bytes. For example, using a 4-byte unsigned integer in network byte order (big-endian):

```text
+----------------------+--------------------------+
| Length: 4 bytes      | Payload: Length bytes    |
+----------------------+--------------------------+
```

If the length is `5`, the receiver reads the first 4 bytes, decodes `5`, and then reads exactly 5 payload bytes. Only after that does it begin reading the prefix of the next message.

Pros:

- The payload can contain any byte, including newlines or `0x00`.
- Supports variable-length messages.
- Easy to determine how many bytes to read once the full header arrives.

Cons:

- Both sides must agree on field width, byte order, and whether the length includes the header or only the payload.
- The receiver must check length limits before allocating memory or reading the payload.
- The length header itself can be split across multiple `recv()` calls, so an exact-read helper is required.

## 5. Example length-prefix implementation over TCP

The following Python snippet illustrates a protocol using a 4-byte big-endian length prefix. This is an application-layer framing example; it does not depend on TCP segment counts or the PSH flag.

```python
import struct

MAX_MESSAGE_SIZE = 1_000_000

def recv_exact(sock, size):
    """Read exactly size bytes, even when data arrives across multiple recv() calls."""
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise ConnectionError("Peer closed connection mid-stream")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)

def send_message(sock, payload):
    if len(payload) > MAX_MESSAGE_SIZE:
        raise ValueError("Message exceeds limit")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)

def recv_message(sock):
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_MESSAGE_SIZE:
        raise ValueError("Peer declared an oversized message")

    return recv_exact(sock, length)
```

`recv_exact()` loops until the exact requested number of bytes is received. Calling `sock.recv(4)` only once to read the header could still return just 1, 2, or 3 bytes. Similarly, the payload can arrive across multiple reads.

`sendall()` attempts to send the entire provided buffer or raises an error. Even so, it does not guarantee the data will travel in one TCP segment, nor does it guarantee the receiver will get it in one `recv()`. Header and payload may be split or coalesced with data from subsequent sends in the TCP stream.

If a protocol uses a delimiter, the receiver must likewise accumulate data across multiple reads and handle multiple messages appearing in a single buffer. If using fixed lengths, the receiver must read the exact byte count for each message. All framing approaches must validate input sizes and handle mid-message connection closures.

## 6. How TCP differs from UDP on data boundaries

Both TCP and UDP use ports to deliver data to the appropriate socket, but the two protocols offer different data models:

| Feature | TCP | UDP |
|---|---|---|
| Data model | Continuous byte stream | Distinct datagrams |
| Send call boundaries | Not preserved | Each datagram send creates a separate datagram unit |
| Receiver-side boundaries | Application must implement framing | Each datagram receive yields one datagram (may truncate if buffer is too small, depending on API) |
| Ordering | TCP delivers bytes in order | No datagram ordering guarantee |
| Reliability | ACKs and retransmission managed by TCP | Application handles if needed |
| PSH flag | Present in TCP header | Not present in UDP header |

For example, if an application sends two separate UDP datagrams, the receiver can receive two reads preserving the datagram boundaries. However, UDP does not automatically guarantee that datagrams arrive, arrive in order, or are not duplicated. If an application needs ordering, acknowledgments, or reassembly, it must implement those mechanisms at the application layer or use an appropriate protocol.

Do not confuse UDP's datagram boundaries with message boundaries provided by TCP. UDP preserves datagram units; TCP provides only a byte stream.

## 7. Observing PSH and byte streams in Wireshark

When analyzing a TCP connection, you can use Wireshark to inspect the PSH flag:

```text
tcp.flags.push == 1
```

To view TCP segments carrying a payload:

```text
tcp.len > 0
```

To filter down to a specific connection, combine source/destination IP addresses and ports, or select a packet and use **Follow → TCP Stream** to view the reassembled byte stream.

When reading a capture:

1. Check the Sequence Number and TCP payload length to see which byte range a segment carries.
2. Note whether PSH appears, but do not use it to split application messages.
3. Use Follow TCP Stream to inspect bytes in order after reassembly.
4. Cross-check the contents against the application protocol's framing, such as length prefixes, newlines, or fixed structures.
5. If the application reports missing or merged messages, inspect the receiver's buffering and parser logic.

For example, a capture might show two segments:

```text
Segment 1: Seq=1001, Len=7, Flags=PSH, ACK
Segment 2: Seq=1008, Len=8, Flags=ACK
```

This indicates that the first segment carries 7 bytes starting at sequence 1001 and has PSH set; the second segment carries the next 8 bytes. It does **not** prove those first 7 bytes are a complete application message. Only the application protocol's framing defines which byte ends a message.

Some captures taken on the sender or receiver machine can be affected by offload features such as TSO/GSO/GRO/LRO. In those cases, segment sizes or how segments appear in the capture can differ from packets actually traversing the wire. When investigating segmentation issues, consider the capture point and offload state before drawing conclusions.

## 8. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming one `send()` equals one `recv()` | Receiver may get partial or merged messages. | Build a framing-aware parser and stream buffer. |
| Using PSH as a message terminator | Parser depends on TCP stack behavior and can mis-split data. | Use delimiters, fixed length, or length prefixes. |
| Assuming one TCP segment is one message | A message can span multiple segments or multiple messages can fit in one segment. | Read the byte stream according to sequence order and application framing. |
| Calling `recv(n)` once and assuming n bytes arrived | The call may return fewer bytes than requested. | Loop reading until enough bytes arrive, EOF, or an error occurs. |
| Not capping lengths declared in headers | Peer can force the application to allocate huge buffers. | Validate maximum size before reading the payload. |
| Using a delimiter without escaping rules | Payload data containing the delimiter causes premature message termination. | Define escaping or choose length-prefix framing. |
| Ignoring mid-stream closures | Application may process an incomplete message. | Distinguish EOF mid-header, mid-payload, and after a complete message. |

## 9. Process for diagnosing merged or mis-split messages

Suppose an application sends two consecutive TCP requests, yet the server reads them into a single buffer, or one request gets split across multiple reads. Check in order:

1. **Identify the application protocol:** do messages use fixed length, delimiter, or length prefix? Do both sides interpret it identically?
2. **Inspect the sending code:** does the application send the right header, payload, and byte order? Are length limits enforced?
3. **Inspect the receiving code:** does the parser accumulate bytes across multiple `recv()` calls? Does it handle multiple messages sitting in a single buffer?
4. **Inspect the TCP stream:** use Follow TCP Stream to verify the actual byte sequence. Do not treat segment counts or PSH as message boundaries.
5. **Check connection lifecycle:** how are EOF, FIN, timeouts, and transmission errors handled? Can a partial message remain when the peer closes?
6. **Check buffering and captures:** verify whether the application flushes buffers as needed; check capture location and offloads if segment sizes in Wireshark look unusual.

Example: the client sends `HELLO` then `WORLD`, and the server reads `HELLOWORLD`. This is normal TCP behavior. If the protocol requires two separate messages, the client must send framing, such as `00000005HELLO00000005WORLD` with a 4-byte length prefix for each 5-byte payload. The server reads the header, extracts the length, and reads the exact payload according to the rules.

## 10. Key takeaways

- TCP is an ordered byte stream; boundaries between `send()` calls are not preserved at the receiver.
- One write can become multiple segments; multiple writes can be coalesced; one read can return a partial message or multiple messages.
- PSH is a push signal asking for data to be delivered to the application as soon as possible; it is not a message delimiter.
- PSH does not replace ACK, does not close a connection like FIN, and does not provide message length.
- Applications running over TCP must define their own framing: fixed length, delimiter, or length prefix.
- The receiver must buffer data, read exact byte counts, handle multiple messages in one buffer, and enforce size limits.
- UDP preserves datagram boundaries, but does not automatically guarantee delivery, ordering, or deduplication.
- In Wireshark, use `tcp.flags.push == 1` to observe PSH and Follow TCP Stream to inspect the reassembled byte stream.

When designing or troubleshooting TCP applications, treat PSH as a TCP stack hint and rely on application-layer framing rules to delimit messages. That ensures your program works properly regardless of how data is split or coalesced into different reads and segments.
