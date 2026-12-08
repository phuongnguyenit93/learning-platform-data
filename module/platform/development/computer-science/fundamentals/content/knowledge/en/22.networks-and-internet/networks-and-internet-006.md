# TCP, UDP, and the Difference Between Byte Streams and Datagrams

A developer sends two strings, `"HELLO"` and `"WORLD"`, over a TCP connection. The receiver calls `recv()` twice and assumes the first call is guaranteed to return `"HELLO"` and the second `"WORLD"`. The program passes a few local tests, yet in production the first read might return only `"HE"` or all of `"HELLOWORLD"`. This is not a TCP bug: **TCP does not deliver delimited application messages; TCP provides an ordered stream of bytes**.

Conversely, when sending two **UDP datagrams**, each send creates a distinct message unit at the UDP layer. The receiver will not see them merged into one datagram, yet **one or both may never arrive**, may arrive out of order, or may be duplicated by network or application mechanisms. If the receive buffer is too small, a datagram can also be truncated per API behavior.

Understanding the distinction between a **byte stream** and a **datagram** is foundational for writing application protocols, reading and writing sockets properly, handling errors, optimizing latency, and designing scalable networked systems. This lesson belongs to the **Networks and the Internet** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, tying together binary data representation, buffer-handling algorithms, operating systems, concurrent programming, databases, and production services.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish the roles of **IP**, **TCP**, **UDP**, and application protocols.
2. Describe TCP as a **bidirectional, ordered byte stream** that does not preserve send boundaries.
3. Describe UDP as a **datagram service**, distinguishing message boundaries from delivery guarantees.
4. Explain how a single `send()` can correspond to **multiple `recv()` calls**, or multiple sends be read in one `recv()`.
5. Distinguish **TCP segment**, **UDP datagram**, **IP packet/datagram**, and socket API calls.
6. Explain TCP's **3-way handshake**, sequence/acknowledgment numbers, retransmission, flow control, and congestion control conceptually.
7. Analyze causes of **loss, duplication, reordering, truncation, and fragmentation**, and how applications must respond.
8. Design **message framing** over TCP using length prefixes, delimiters, or structured grammars.
9. Implement `recv_exact` and a length-prefixed reader with EOF, size-limit, and error checks.
10. Write Python TCP/UDP socket examples while stating assumptions around timeouts, encoding, and data boundaries.
11. Distinguish transport-level **reliable byte delivery** from application-level **exactly-once transaction processing**.
12. Choose between TCP and UDP based on actual workload requirements rather than slogans like "UDP is always faster."

## 1. Where Do TCP and UDP Sit in Network Architecture?

Applications typically exchange data across multiple functional layers:

~~~mermaid
flowchart TD
    A["Application: HTTP, DNS, games, custom protocols"] --> T["Transport: TCP or UDP / QUIC over UDP"]
    T --> I["Internet: IP, routing and IP addresses"]
    I --> L["Link: Ethernet, Wi-Fi, ..."]
    L --> P["Physical signals: cables, radio waves, ..."]
~~~

This model separates **responsibilities** rather than asserting every real protocol fits neatly into one five-layer diagram.

| Component | Core Question | Examples |
| --- | --- | --- |
| Application | What do these bytes mean? | HTTP requests, student records, game events |
| **TCP** | How to provide an ordered byte stream between two endpoints? | Streaming application data |
| **UDP** | How to send a datagram to a target endpoint? | Sending a short connectionless message under UDP semantics |
| **IP** | How to address and forward packets across networks? | IPv4/IPv6, routing across routers |
| Link | How to transmit frames across one link segment? | Ethernet frames, Wi-Fi frames |

### 1.1. TCP and UDP Do Not Understand JSON or Text

TCP and UDP carry raw **bytes**—they do not validate UTF-8, JSON, Protobuf, or business schemas. If an application wants to exchange integers, lists, or records, it must define a **byte representation** and a framing scheme.

Example:

~~~python
message = "Xin chào"
payload = message.encode("utf-8")
print(len(message))  # Character count via Python's len().
print(len(payload))  # UTF-8 byte count, which can exceed character count.
~~~

Length in **bytes** is what matters whenever a wire protocol specifies a byte-length field.

### 1.2. Acronyms to Keep Distinct

- **TCP:** *Transmission Control Protocol*.
- **UDP:** *User Datagram Protocol*.
- **IP:** *Internet Protocol*.
- **MTU:** *Maximum Transmission Unit*, packet size ceiling on a link/path depending on context.
- **MSS:** *Maximum Segment Size*, parameter limiting TCP payload inside one segment under path constraints.
- **RTT:** *Round-Trip Time*, elapsed time for a bidirectional exchange per measurement definition.

Never conflate **MTU**, **MSS**, and **the byte count passed to a single `send()`**.

## 2. Before Picking a Transport: What Is an Application "Message"?

Suppose a service accepts requests like:

~~~json
{"action":"enroll","course":"CS101","student":"SV001"}
~~~

That is **one logical application message** carrying a JSON payload. The application must decide:

- Where does it start and end?
- Which character encoding/schema defines it?
- What is the maximum allowed byte size?
- What happens if the connection drops halfway through?
- If the request is resent, will it create duplicate enrollments?

TCP and UDP offer **different contracts** for moving bytes, yet **neither answers** all of those application semantics automatically.

### 2.1. Three Distinct Boundary Levels

1. **Application record/message boundary:** e.g., one JSON request.
2. **Transport boundary:** TCP is an unframed stream; UDP preserves datagrams.
3. **Network/link boundary:** IP packets, Ethernet/Wi-Fi frames, and IP fragmentation if applicable.

These are not three names for the same thing. One application record may span **multiple TCP segments** or multiple IP packets; one TCP segment may carry bytes from **multiple application records**.

### 2.2. Limits of the "TCP Is a Phone Call, UDP Is a Postcard" Analogy

That analogy helps recall that TCP uses connections while UDP sends datagrams, yet it can mislead: TCP **does not guarantee** the remote application finished processing every request, UDP **does not automatically** broadcast everywhere, and performance depends on **far more** than handshake round-trips.

When writing software, rely on the **exact transport contracts** below.

## 3. TCP: An Ordered Stream of Bytes

Over an active TCP connection, each endpoint **writes bytes** into its socket and **reads a stream of bytes** sent by the peer. TCP manages sequencing and recovery to deliver a **reliable, ordered byte stream for the lifetime of the open connection** per protocol rules.

Suppose side A calls:

~~~text
sendall(b"ABC")
sendall(b"DEF")

Logical byte stream: A B C D E F
~~~

Side B **must never assume** each `recv` matches one `sendall`.

### 3.1. Valid Receive Patterns

Assuming all six bytes arrive and the receiver loops until reading all six, any of these splits are valid:

~~~text
Scenario 1:
recv -> b"ABC"
recv -> b"DEF"

Scenario 2:
recv -> b"A"
recv -> b"BCDEF"

Scenario 3:
recv -> b"ABCD"
recv -> b"EF"

Scenario 4:
recv -> b"ABCDEF"
~~~

All four deliver the **exact same byte stream `ABCDEF`**. Chunking varies with arrival timing, OS buffers, requested buffer sizes, and thread scheduling.

**Core guarantee:** bytes are handed to the app **in order**; TCP **does not preserve** write call boundaries from the sender.

### 3.2. "Reliable" Does Not Mean Unbreakable

TCP detects dropped segments, retransmits, preserves order, and reports errors, yet:

- Connections can reset, time out, or break due to network/host failures.
- The sender may have transmitted only **part** of a message before failure.
- When no reply arrives, the client may **not know for sure** whether the peer received or processed a request.

Think of TCP as a **byte-stream transport with reliability mechanisms**, not an end-to-end guarantee that every business command executes exactly once despite crashes.

## 4. UDP: Each Send Produces One Datagram

UDP provides a **datagram** service: a self-contained transmission unit with its own payload plus transport fields (source port, destination port, length, and checksum per protocol context).

Example:

~~~text
sendto(b"ABC", destination)  -> Datagram 1
sendto(b"DEF", destination)  -> Datagram 2
~~~

Successful receipt **does not merge** the two datagrams into `ABCDEF` as one UDP unit. The receiver might see:

~~~text
recvfrom(...) -> b"ABC", peer  (Datagram 1)
recvfrom(...) -> b"DEF", peer  (Datagram 2)
~~~

However, it might also receive only one, neither, them in reverse order, or even duplicates in certain environments. **UDP does not guarantee delivery, ordering, deduplication, or automatic retransmission.**

### 4.1. Datagram Boundaries vs. Delivery Guarantees

| Property | Provided by UDP? | Notes |
| --- | --- | --- |
| **Boundaries between datagrams** | Yes | Each received unit corresponds to one datagram |
| Guaranteed delivery | No | Packets can drop in transit or at hosts |
| Guaranteed arrival order | No | Packets can reorder |
| Duplicate suppression | No | App must deduplicate if needed |
| Automatic retransmission | No | Upper protocols/apps can implement it if desired |
| TCP-style congestion control | Not built into raw UDP | Upper protocols/apps must pace responsibly |
| Payload error check via checksum | UDP checksum exists | Does not provide security or guaranteed delivery |

**Never conclude** "UDP always loses packets" or "UDP has zero error checking." It runs reliably on healthy links, yet carries **no TCP-style delivery contract**.

### 4.2. UDP Supports Connected Sockets Too

Socket APIs let you call `connect()` on a UDP socket to bind a **default peer**, enabling `send()`/`recv()` and peer filtering on many OSes. That **does not turn UDP into TCP**, performs no TCP three-way handshake, and creates no byte stream. "Connectionless" describes **UDP's transport semantics**, not a prohibition against a socket `connect()` helper.

### 4.3. Empty Datagrams Can Be Valid

UDP can carry a **0-byte payload**. In standard socket APIs, `recvfrom()` returning `b""` can signify a **valid empty datagram**, unlike TCP `recv()` returning `b""` to signal **EOF** when the peer gracefully closes its write half. Never apply TCP's "`b""` means connection closed" rule to UDP.

## 5. Comparing TCP and UDP by Exact Contract

| Criterion | TCP | UDP |
| --- | --- | --- |
| Data model | **Byte stream** | **Datagram / message-oriented** |
| Send boundaries | **Not preserved** across `recv` | **Preserved** per datagram if intact |
| Transport setup | Standard connection setup | No TCP-style handshake |
| Ordering guarantee | Ordered byte stream | No datagram ordering guarantee |
| Loss detection/recovery | ACKs, retransmissions, timers | No automatic retransmission |
| Flow control | Yes, receiver-window driven | None built into raw UDP |
| Congestion control | Built-in TCP congestion algorithms | App/upper protocol responsibility |
| Read unit | Arbitrary bytes up to buffer limit | One datagram (truncated if buffer too small) |
| Broadcast/multicast | No broadcast/multicast streams | Supports multicast/broadcast where OS/network permit |
| Typical uses | Streams, most stream-based protocols | Short lookups, media, games, QUIC, custom protocols |

**Do not conclude from this table that every UDP-based app is faster than TCP.** A custom UDP protocol that adds acknowledgments, retransmissions, encryption, and congestion control gains complexity; real speed depends on RTT, loss, payload size, path behavior, and implementation quality.

## 6. A TCP Segment Is Not an Application Message

On the wire, TCP slices the byte stream into **segments** sent inside IP packets. Segment boundaries are chosen by the network stack based on MSS, congestion state, pacing, and NIC offloads.

~~~mermaid
flowchart LR
    A["App: send ABC"] --> S["TCP byte stream ABCDEF"]
    B["App: send DEF"] --> S
    S --> T1["TCP segment: AB"]
    S --> T2["TCP segment: CDEF"]
    T1 --> I["IP/network"]
    T2 --> I
    I --> R["Receiver TCP: reassembles ABCDEF"]
    R --> D["App: recv reads available byte chunks"]
~~~

This illustrates **one possible segmentation**. Real stacks choose different boundaries, and NIC offloads (TSO/GRO) mean host packet captures may not match exact wire frames.

### 6.1. `send(1000 bytes)` Does Not Guarantee One 1000-Byte Segment

Segment size is constrained by MSS/MTU and stack state. One `send` can split into **multiple segments**, or several `send` calls can **coalesce** into one segment. Receiver TCP reassembles an ordered byte stream without exposing original segment cuts as application message boundaries.

### 6.2. `recv(4096)` Does Not Wait for All 4096 Bytes

On a standard blocking TCP socket, `recv(4096)` asks for **up to 4096 bytes** and returns as soon as any data is available (or EOF/error occurs). It does not mean "block until exactly 4096 bytes arrive."

When a protocol requires **exact byte counts**, you must loop and handle EOF, timeouts, and errors.

### 6.3. Segment Arrival Is Not an Application Event

A "socket readable" event only means **some** bytes are ready to read—not that a complete JSON object has arrived. Over TCP, parsers must **buffer** incoming bytes and emit messages only once full frame boundaries appear.

## 7. A UDP Datagram Is Not Guaranteed to Be a Single IP Packet

A UDP datagram normally rides inside an IP packet payload. If it exceeds the path's size limits:

- In **IPv4**, routers or senders may perform IP fragmentation per protocol rules and policies.
- In **IPv6**, transit routers never fragment packets; senders must fragment at the source when permitted.
- Losing any single fragment prevents the entire datagram from **reassembling**.
- Many networks, firewalls, and NAT boxes handle IP fragments poorly.

**Never assume** every UDP `sendto` produces exactly one IP packet on the wire. What the **UDP receiving socket** delivers is still either one fully reassembled datagram or **nothing at all**.

### 7.1. MTU Does Not Directly Prescribe Safe App Payload Size

MTU applies to **packets on a specific link/path**. Usable UDP payload must subtract IP headers, UDP headers, and any VPN/tunnel overhead. Real paths frequently have smaller MTUs than standard Ethernet.

Thus, no magic number guarantees "every UDP datagram under X bytes works everywhere on the Internet" without assumptions. Apps typically stick to **conservative payload sizes, Path MTU Discovery**, or application-level chunking.

### 7.2. Theoretical Max UDP Size vs. Practical Size

IPv4/UDP length fields and OS caps allow datagrams far larger than typical MTUs. Yet **maximum header limits** are poor targets for normal sends—near-max datagrams invite fragmentation and transit drops.

### 7.3. TCP Segmentation vs. IP Fragmentation vs. App Chunking

| Mechanism | Layer | Meaning |
| --- | --- | --- |
| **TCP segmentation** | Transport | Splits byte stream into sequenced TCP segments |
| **IP fragmentation** | IP | Splits an IP packet into IP fragments per IP rules |
| **Application chunking** | Application | Splits a large record/file into logical pieces with metadata |

An app splitting a file into 1 KB chunks **does not force** TCP to emit 1 KB wire segments, nor will UDP **reassemble file chunks** automatically for the app.

## 8. How Does TCP Preserve Byte Order?

Conceptually, TCP assigns **sequence numbers** to byte stream positions, sends **acknowledgments** confirming received progress, and runs **retransmissions** when data appears lost.

~~~text
Sender logical stream:  A B C D E F
Segment S1 carries A B C
Segment S2 carries D E F

S2 arrives early:
Receiver buffers S2 temporarily
App does NOT receive D E F before A B C

S1 arrives late:
TCP reorders stream into A B C D E F
App reads bytes in order.
~~~

### 8.1. Why Not "One ACK per `send`"?

TCP ACKs reference **byte positions in the stream**, not individual `send()` calls. ACKs can be cumulative or selective (SACK); segmentation and ACK cadence never correspond 1-to-1 with API calls.

### 8.2. Early Bytes Can Wait for Missing Earlier Bytes

If an earlier segment drops while later segments arrive intact, guaranteeing an **in-order** byte stream holds later bytes back from the application until the gap fills. This is TCP stream **head-of-line blocking**.

UDP apps are not automatically immune either: if an application protocol demands strict in-order playback of all items, it must stall on missing gaps too.

### 8.3. Retransmissions Do Not Duplicate Application Requests

When TCP retransmits missing bytes, the receiver uses sequence numbers to deduplicate and place bytes at their stream offsets—so TCP recovery **never turns into two copies of a message** for the application. Contrast this with an **HTTP client retrying a request** after a timeout: application-level retries can create duplicate transactions without idempotency.

## 9. TCP Streams Are Bidirectional, Though Not Forced to Be Active Both Ways Simultaneously

A TCP connection provides **two independent byte streams** between endpoints. Each side can send and receive independently.

~~~mermaid
flowchart LR
    A["Endpoint A"] -->|"Byte stream A → B"| B["Endpoint B"]
    B -->|"Byte stream B → A"| A
~~~

### 9.1. Half-Close

An application can call `shutdown(socket.SHUT_WR)` to **close its outbound write stream** once done sending, while continuing to **read the peer's response** on the inbound stream.

~~~text
Client: send request bytes
Client: shut down write half
Server: read until request EOF
Server: send response bytes
Client: still reads response cleanly
~~~

An "EOF marks end of request" protocol works nicely for one-request-per-connection flows, yet **fails** when reusing one long-lived connection across multiple pipelined requests.

### 9.2. FIN, RST, and Termination Modes

- **FIN** signals a peer has **gracefully finished** its write direction.
- **RST** signals an abrupt reset/abort under protocol error conditions.
- Timeouts, network drops, and crashed hosts may leave the other side **unnotified immediately**.

Never treat "my local socket closed cleanly" as proof the peer **completed business processing**.

### 9.3. What Does `recv()` Returning `b""` Mean on TCP?

On a standard TCP stream socket with a positive buffer argument, `b""` signals **inbound EOF**: the peer closed its sending stream cleanly. Distinguish this from a **short read** (`b"ABC"` when asking for 10 bytes) and from a **0-byte UDP datagram**.

## 10. `send`, `sendall`, `recv`: Understanding the Exact API Contract

For blocking Python stream sockets:

- `sock.send(data)` returns the **number of bytes accepted**, which may be fewer than `len(data)`. The caller must loop to send remaining bytes.
- `sock.sendall(data)` loops until sending **all** bytes or raising an error; on failure, there is no simple guarantee how many bytes the peer processed.
- `sock.recv(n)` returns **at most `n` bytes**, possibly fewer; on TCP, `b""` indicates EOF.
- Timeouts and socket exceptions must be handled per API contract.

### 10.1. Why `sendall` Does Not Create Message Boundaries

~~~python
sock.sendall(b"ONE")
sock.sendall(b"TWO")
~~~

`sendall` spares the caller from writing a manual write loop in blocking mode, yet still pushes the raw **six-byte sequence `ONETWO`** into the stream. It **adds no length prefix, delimiter, or header** for the receiver.

### 10.2. Even Fixed Reads Can Return Partial Frames

~~~python
chunk = sock.recv(1024)
~~~

If only half a frame has arrived, `chunk` holds only that prefix. The parser must **buffer** incomplete bytes and continue reading—never decode every `recv` chunk assuming it contains a whole JSON object.

### 10.3. Reading Less Than Expected Leaves Remaining Bytes in the Stream

If `recv(10)` returns 3 bytes, **the missing 7 bytes do not turn into a separate "new message."** They remain in the byte stream; your code keeps reading until the frame completes or hits EOF/error.

## 11. TCP Provides No Application Message Boundaries

Suppose a sender writes three JSON objects:

~~~text
{"n":1}
{"n":2}
{"n":3}
~~~

On the receiving TCP socket, reads might observe:

~~~text
recv #1 = b'{"n":1}{"n"'
recv #2 = b':2}{"n":3}'
~~~

**The second JSON is split across two `recv` calls, while the first JSON and part of the second arrive coalesced in the first read.** Calling `json.loads(recv(...))` directly crashes even though the byte stream is 100% valid.

### 11.1. Correct Parsing Workflow

A proper TCP receiver must:

1. Append incoming bytes into a buffer.
2. **Locate message boundaries** per protocol framing rules.
3. Parse only once a complete frame is assembled.
4. Retain trailing leftover bytes for subsequent frames.
5. Enforce frame size limits and timeouts.
6. Handle mid-frame EOF or malformed frames cleanly.

Framing is the **application protocol's responsibility** (or a higher-level library's), never TCP's default job.

### 11.2. Why Framing Bugs Hide Until Deployment

On `localhost` loopback tests, writes and reads often line up neatly so one `send` appears to match one `recv`. Once real RTTs, congestion, larger payloads, Nagle/delayed ACK, CPU load, or scheduler delays enter the picture, chunking shifts unpredictably.

**Passing loopback tests with matching read boundaries never proves your framing is correct.**

## 12. Framing Strategies Over TCP

| Framing Strategy | Rule | Benefits | Caveats |
| --- | --- | --- | --- |
| **Fixed length** | Every record is exactly N bytes | Simple byte counting | Wastes padding or fails variable sizes |
| **Delimiter-based** | Terminated by marker (e.g., newline) | Convenient for line text protocols | Needs escaping/encoding rules & length caps |
| **Length-prefix** | Header specifies payload byte count | Handles arbitrary binary cleanly | Validate length, endianness, overflow & max size |
| **Self-describing parser** | Grammar defines complete frame | Flexible for structured syntax | Complex incremental parser; harden against abuse |
| **Connection close/EOF** | Read until EOF marks end | Trivial for one response per stream | Cannot multiplex multiple messages on one stream |

### 12.1. Fixed-Size Frames

If every record is exactly 16 bytes:

~~~text
Record 1: 16 bytes
Record 2: 16 bytes
Record 3: 16 bytes
~~~

The receiver still loops `recv` to collect **all 16 bytes per record**. "Fixed-size" **does not guarantee** `recv(16)` returns 16 bytes in one call.

### 12.2. Delimiter Framing: Newline

Example:

~~~text
LOGIN alice\n
PING\n
QUIT\n
~~~

If payloads may contain newlines, the protocol must specify **escaping, quoting, or base encoding**. With JSON Lines/NDJSON, each line holds one serialized JSON value on **a single line**, requiring agreed encoding, byte caps, newline rules, and error handling.

### 12.3. Length-Prefixed Framing

A simple binary framing protocol:

~~~text
+-------------------+---------------------------+
| 4-byte length     | length bytes payload      |
| unsigned, big-end | application-defined bytes |
+-------------------+---------------------------+
~~~

The header is always **4 bytes**, giving the **payload** length (excluding the 4-byte header). For payload `b"CAT"`, the frame is:

~~~text
Header length = 3 = 0x00000003
Payload = 43 41 54
Frame = 00 00 00 03 43 41 54
~~~

The receiver reads **exactly 4 header bytes**, then **exactly `length` payload bytes**. Any following bytes belong to the next frame.

## 13. Byte Order: Constants and Headers

Consider decimal length = 258:

\[
258 = \texttt{0x00000102}.
\]

In **big-endian**, the four header bytes are:

~~~text
00 00 01 02
~~~

In **little-endian**, those four bytes are:

~~~text
02 01 00 00
~~~

Both endpoints must **agree on byte order**, since TCP and UDP **never interpret** integers inside app payloads. Internet standards conventionally refer to big-endian as *network byte order*, yet custom protocols must still **document it explicitly**.

### 13.1. Byte Count Is Not Character Count

~~~python
text = "Việt Nam"
payload = text.encode("utf-8")

length = len(payload)  # Header length must count bytes.
header = length.to_bytes(4, byteorder="big")
assert int.from_bytes(header, "big") == len(payload)
~~~

Because Unicode characters can span multiple UTF-8 bytes, never pass `len(text)` as a UTF-8 wire byte length.

### 13.2. Guarding Against Untrusted Inputs

A malicious client can send a header claiming a 4 GiB payload and then stall. Receivers **must never** allocate huge buffers upfront or wait forever on unvalidated lengths.

Always enforce:

- An explicit `MAX_FRAME_SIZE`.
- Length validation **before allocation**.
- Appropriate timeouts and cancellation bounds.
- Immediate close or error reply on invalid lengths.
- Caps on concurrent connections and pending frames.

**Proper framing is essential for both correctness and robustness**, not merely decoding convenience.

## 14. Distinguishing Send Success from Peer Processing

Suppose a client submits an order over TCP:

~~~text
Client sends request
Server receives request, commits to DB
Server sends response
Response drops or client times out before receiving it
~~~

The client observes a **timeout**, even though the server **already committed**. If the client blindly retries without server deduplication, it can create **two orders**.

### 14.1. Three Distinct Levels of Completion

| Level | Status Example | What Cannot Be Inferred |
| --- | --- | --- |
| Local send buffer accepted bytes | `sendall` returns without error | Peer parsed or processed request |
| TCP transport delivered bytes | TCP ACK received for bytes | Peer application committed to DB |
| Business confirmation received | Server returns created order ID | If response drops, client still lacks outcome |

A **TCP ACK** is not a "business ACK." It confirms TCP reception at the peer stack, not durable persistence.

### 14.2. Idempotency Keys

To make retries safe:

~~~text
Request ID: 87b2...
Operation: create_order(product, quantity)

Server:
  if ID already has a durable result -> return stored result
  else -> process inside transaction/constraints
  persist ID + result atomically within same commit
~~~

Never try to solve duplicate side effects merely by "using TCP" or "retrying on timeout" without idempotency.

## 15. TCP Connection Setup and Lifecycle

TCP establishes connections via a **three-way handshake**:

~~~mermaid
sequenceDiagram
    participant C as Client TCP
    participant S as Server TCP
    C->>S: SYN
    S-->>C: SYN + ACK
    C->>S: ACK
    Note over C,S: TCP byte stream ready per connection state
~~~

This illustrates the baseline setup; extensions such as **TCP Fast Open**, handshake retries, or middleboxes alter trace details.

### 15.1. What Identifies a TCP Endpoint Connection

A network endpoint uses an **IP address and port**. Inside the OS stack, a TCP connection is identified by source IP/port, destination IP/port, and protocol (the *4-tuple* given TCP).

Example:

~~~text
Client endpoint: 192.0.2.10:53000
Server endpoint: 198.51.100.20:443
TCP connection: pair of matching endpoints
~~~

Both addresses above belong to documentation test ranges, not live servers.

### 15.2. Server Listening Socket vs. Accepted Socket

In standard TCP socket programming:

1. Server creates a `SOCK_STREAM` socket.
2. `bind` assigns its local IP/port.
3. `listen` enables queueing inbound connection requests.
4. `accept` returns a **new connected socket representing one client connection**.

The listening socket is **not** where the server calls `recv` for client payloads. All data exchange happens on the accepted connection socket.

### 15.3. TCP Connections Are Not Application Sessions

One user login session may span many short TCP connections; one long TCP connection may carry many HTTP requests. Never treat "TCP socket still open" as proof a user session remains authenticated.

## 16. TCP Reliability Mechanisms: ACKs, Retransmission, Flow, and Congestion Control

TCP handles much more than splitting bytes into segments:

| Mechanism | Purpose | Do Not Confuse With |
| --- | --- | --- |
| Sequence numbers | Track byte offsets within the stream | Application message IDs |
| ACKs | Report byte reception progress to TCP | Database commit confirmation |
| Retransmission | Resend missing segments | Retrying full business requests |
| Receive window / flow control | Avoid overflowing peer receive buffer | Database concurrency limits |
| Congestion control | Pace sending to match network capacity | Complete application backpressure |
| TCP checksum | Detect certain random wire corruptions | Tamper-proof cryptographic authentication |

### 16.1. Flow Control vs. Congestion Control

**Flow control** asks: "Can the peer's receive buffer absorb more bytes?"  
**Congestion control** asks: "Is the network path overloaded so sending must slow down?"

A slow server reading infrequently shrinks `rwnd` even on an uncongested gigabit LAN. Conversely, a receiver with a huge buffer still gets throttled by sender `cwnd` when network queues drop packets.

### 16.2. What Happens When the Peer Reads Too Slowly?

TCP socket buffers have finite capacity. When the remote app stops draining data, flow control fills local send buffers so `send`/`sendall` **blocks, sends partial counts, or times out** depending on socket mode.

Never assume socket buffers are infinite or that `sendall` never blocks.

### 16.3. Retransmissions Still Cost Time

Retransmission and congestion control recover reliability at the cost of **higher latency**. For fast-expiring interactive telemetry such as live coordinates, an outdated sample may become useless before TCP finishes retransmitting it.

That is a major reason real-time systems consider UDP or UDP-based transports with tailored policies per message type.

## 17. Implementing `recv_exact`: Reading Exactly N Bytes from TCP

Problem: after decoding a length header, the parser needs exact `count` bytes. Since each `recv` may return anywhere from **1 byte up to `remaining`**, or EOF/error, we loop:

~~~python
def recv_exact(sock, count: int, *, allow_eof: bool = False):
    """Read exactly `count` bytes from a blocking TCP socket.

    Returns None on clean EOF right at the start when allow_eof=True.
    EOF after partial bytes raises EOFError for an incomplete frame.
    Socket timeouts/errors propagate to the caller.
    """
    if type(count) is not int or count < 0:
        raise ValueError("count must be a non-negative integer")

    chunks = []
    remaining = count
    while remaining > 0:
        part = sock.recv(remaining)
        if not part:
            if allow_eof and remaining == count:
                return None
            raise EOFError("TCP closed before reading requested bytes")
        chunks.append(part)
        remaining -= len(part)
    return b"".join(chunks)
~~~

### 17.1. Guarantees and Assumptions

- Designed for **blocking TCP sockets** whose `recv` returns `bytes`.
- When `count=0`, returns `b""` immediately without calling `recv(0)`.
- Clean EOF returns `None` only at a **frame boundary** when `allow_eof=True`.
- If `recv` returns `b""` mid-read, raises `EOFError` rather than silently returning truncated data.
- Does not handle nonblocking `BlockingIOError`; nonblocking code should use an event loop and state buffers.
- If a timeout or exception fires mid-read, the caller must **discard parser state or track partial progress**; without state tracking, **closing the socket** is the safe default rather than resuming as if starting a fresh frame.

### 17.2. Why Not Just Call `sock.recv(N)`?

On a byte stream, `recv(N)` **does not wait** for all `N` bytes. Skipping the loop causes parsers to:

- Decode corrupted integers from partial headers.
- Truncate payloads or misread trailing frame bytes.
- Fail JSON parsing unpredictably under real network jitter.
- Accept half-written frames as complete commands.

`recv_exact` enforces a clear **internal contract**: success returns **exact bytes requested**, except explicit clean EOF at boundary start.

### 17.3. Never Loop Without Resource Limits

If a peer sends 2 header bytes and goes silent, a blocking socket without timeouts stalls indefinitely. Always enforce **deadlines/timeouts**, cancellation, and caps on half-open connections.

## 18. Building a Bounded Length-Prefixed TCP Protocol

Rules for a **learning-only custom protocol**:

- Header: **4-byte unsigned big-endian integer**.
- Length counts payload bytes, **excluding the 4-byte header**.
- Valid payload range: **0 to 1 MiB** (\(2^{20}\) bytes).
- One connection can carry **multiple consecutive frames**.
- EOF right before a header signals **clean end of stream**.
- EOF inside a header or payload raises **incomplete frame error**.
- Payload contains arbitrary bytes; encoding/schema are defined separately.

~~~python
HEADER_SIZE = 4
MAX_FRAME_SIZE = 1024 * 1024


def send_frame(sock, payload: bytes) -> None:
    if not isinstance(payload, bytes):
        raise TypeError("payload must be bytes")
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("Frame exceeds 1 MiB limit")

    header = len(payload).to_bytes(HEADER_SIZE, byteorder="big")
    sock.sendall(header + payload)


def receive_frame(sock):
    header = recv_exact(sock, HEADER_SIZE, allow_eof=True)
    if header is None:
        return None

    length = int.from_bytes(header, byteorder="big")
    if length > MAX_FRAME_SIZE:
        raise ValueError(f"Frame too large: {length} bytes")
    return recv_exact(sock, length)
~~~

`receive_frame` distinguishes every outcome cleanly:

| Case | Outcome |
| --- | --- |
| Full header, `length=0` | `b""` (**valid empty frame**) |
| Full header, all `N` payload bytes | Returns exact `N` bytes |
| EOF right before header | `None` (**end of stream**) |
| EOF mid-header or mid-payload | Raises `EOFError` |
| `length` > 1 MiB | Raises `ValueError` |
| Socket timeout / reset | Propagates socket exception |

### 18.1. Why Return `None` Instead of `b""` on EOF?

Because the protocol permits **empty payloads** (`length=0`), returning `b""` for EOF would collide with valid 0-byte frames. Returning `None` keeps EOF unambiguous.

### 18.2. Validate Length Before Allocating Payload Memory

Never allocate a 4 GiB buffer just because an untrusted header asks for 4 GiB. `length > MAX_FRAME_SIZE` runs **before reading or allocating payload bytes**.

Production servers must also bound **aggregate memory across all active connections**: 10,000 valid connections each holding a 1 MiB frame still require careful concurrency budgets.

### 18.3. `sendall` Returning Does Not Confirm Peer Processing

Even when `send_frame` returns cleanly, the sender cannot assume the peer parsed or processed the frame. Application confirmations require explicit **response messages with request IDs**, timeouts, and retry rules.

## 19. Framed TCP Server/Client Example

This loopback (`127.0.0.1`) demo handles one test connection and one request/response frame using Python's standard library only.

### 19.1. TCP Server

This snippet **reuses** `recv_exact`, `receive_frame`, and `send_frame` from Sections 17–18; place those definitions above the server code when running locally.

~~~python
import socket

HOST = "127.0.0.1"
TCP_PORT = 50506


def serve_once() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, TCP_PORT))
        server.listen(1)
        print("TCP server listening...")

        conn, peer = server.accept()
        with conn:
            conn.settimeout(10.0)
            payload = receive_frame(conn)
            if payload is None:
                print("Peer closed write half before sending a frame")
                return

            print("Peer:", peer, "payload:", payload)
            # Echo prefix adds 4 bytes; keep total reply within frame limit.
            if len(payload) <= MAX_FRAME_SIZE - len(b"ACK:"):
                reply = b"ACK:" + payload
            else:
                reply = b"ERR:ECHO_TOO_LARGE"
            send_frame(conn, reply)
~~~

This snippet is not started automatically during reading. To test locally, run the server in one terminal and the client in another with local firewall access allowed.

### 19.2. TCP Client

~~~python
import socket

HOST = "127.0.0.1"
TCP_PORT = 50506


def tcp_roundtrip(payload: bytes) -> bytes:
    with socket.create_connection((HOST, TCP_PORT), timeout=10.0) as sock:
        sock.settimeout(10.0)
        send_frame(sock, payload)
        reply = receive_frame(sock)
        if reply is None:
            raise EOFError("Server closed before replying with a frame")
        return reply


if __name__ == "__main__":
    result = tcp_roundtrip(b"HELLO")
    assert result == b"ACK:HELLO"
    print(result)
~~~

### 19.3. Meaningful Test Cases

On localhost:

- Payload `b"HELLO"` -> returns `b"ACK:HELLO"`.
- Payload `b""` -> returns `b"ACK:"`, **not confused with EOF**.
- Payload containing `b"\x00"` -> binary-safe, never stops at null bytes like C strings.
- Frame header declaring > 1 MiB -> rejected by receiver.
- Sending 2 header bytes then closing -> `EOFError`.
- Sending full header with missing payload bytes then closing -> `EOFError`.
- Sending two back-to-back frames over one connection -> two `receive_frame` calls separate them cleanly regardless of `recv` splits.

Note `serve_once` handles **only one frame**, so testing multi-frame connections requires a **read loop** on the server. Never mistake a single-request toy demo for a production server with concurrency, auth, backpressure, and graceful shutdown.

### 19.4. What If the Client Never Reads the Reply?

If a peer stops reading, kernel buffers fill and `send_frame` blocks or raises a timeout. Production servers require deadlines, connection caps, cancellation, and nonblocking partial-write queues.

## 20. Why Not `recv(4096)` Straight Into `json.loads`?

This pattern is **broken on TCP**:

~~~python
# WRONG: One recv does not correspond to one JSON message.
# data = conn.recv(4096)
# request = json.loads(data.decode("utf-8"))
~~~

If the stream contains `{"x":1}{"x":2}`, `json.loads` fails with **extra data**. If only `{"x":` arrived, it fails with truncated JSON. Both failures happen even while **TCP delivers every byte cleanly in order**.

Correct pattern using length-prefix framing:

~~~python
import json


def send_json(sock, value) -> None:
    encoded = json.dumps(
        value, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    send_frame(sock, encoded)


def receive_json(sock):
    frame = receive_frame(sock)
    if frame is None:
        return None
    # This helper assumes top-level JSON null is not used as a valid message:
    # None currently signals EOF; if JSON null is valid, return a tagged tuple.
    return json.loads(frame.decode("utf-8"))
~~~

**Interface note for `receive_json`:** this works when the application protocol **disallows top-level JSON `null`**, or the caller distinguishes EOF separately. To support all JSON values (including `null`), return a tagged tuple `(has_frame, value)` such as `(False, None)` on EOF and `(True, None)` for JSON `null`.

### 20.1. Separating Transport, Framing, and Validation

Processing pipeline:

~~~text
TCP socket bytes
    -> receive_frame: find payload boundary
    -> UTF-8 decode: bytes -> string
    -> JSON parser: string -> JSON value
    -> Schema validation: structure -> valid command
    -> Authorization and business logic
~~~

Each stage catches distinct errors. Never assume "valid JSON" implies "user authorized to place an order."

### 20.2. Why Splitting on `}` to End JSON Is Wrong

JSON objects contain nested `{ ... }` blocks and escaped `}` characters inside strings. Stopping at the first `}` breaks JSON syntax. Use **explicit framing** or a genuine streaming JSON parser.

## 21. UDP Sockets: Sending/Receiving Datagrams in Python

Unlike TCP, UDP uses `SOCK_DGRAM` with **`sendto`/`recvfrom`**:

~~~python
import socket

HOST = "127.0.0.1"
UDP_PORT = 50507


def udp_echo_once() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, UDP_PORT))
        sock.settimeout(10.0)

        data, peer = sock.recvfrom(2048)
        print("Datagram from:", peer, "payload:", data)
        sock.sendto(data, peer)
~~~

Client:

~~~python
import socket

HOST = "127.0.0.1"
UDP_PORT = 50507


def udp_roundtrip(payload: bytes) -> bytes:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(3.0)
        sock.sendto(payload, (HOST, UDP_PORT))
        response, peer = sock.recvfrom(2048)
        if peer != (HOST, UDP_PORT):
            raise RuntimeError("Response from unexpected endpoint")
        return response


if __name__ == "__main__":
    result = udp_roundtrip(b"HELLO")
    assert result == b"HELLO"
~~~

**Demo limits:** no peer authentication, no delivery guarantees, no correlation distinguishing stale vs. current responses, no retries, and `recvfrom(2048)` **truncates larger datagrams** per API rules. Loopback success proves nothing about real Internet paths.

### 21.1. Does a UDP Server Call `accept`?

Not like TCP. A single UDP socket receives datagrams from many peers directly, with `recvfrom` returning **(payload, peer address)** per packet rather than spawning one socket per peer.

### 21.2. Empty Datagrams in Practice

Sending `b""` delivers a **zero-length datagram** to the receiver. Never write `if not data: break` in UDP assuming TCP EOF semantics. If empty heartbeats are allowed, handle them explicitly in your protocol.

## 22. Truncation: Datagram Arrives, Buffer Too Small

In standard socket APIs, `recvfrom(n)` reads **one datagram** up to `n` bytes. If the incoming datagram exceeds `n` bytes, trailing bytes are **discarded**—they do not wait in the queue for the next `recvfrom`.

~~~text
Sender transmits 1 datagram: ABCDEFGHIJ (10 bytes)
Receiver calls recvfrom(4):
    reads ABCD
    remaining 6 bytes are not preserved for the next recvfrom
~~~

Contrast the two contracts:

- **TCP:** reading 4 bytes of a 10-byte send leaves 6 bytes waiting in the stream.
- **UDP:** reading with a tiny 4-byte buffer **discards the remainder of that datagram**; the next `recvfrom` reads the *next* arriving datagram.

### 22.1. Custom UDP Wire Format with Length Validation

Because UDP preserves datagram boundaries, you **do not need length prefixes to separate consecutive datagrams**. Still, adding a **version + length header** detects truncation, corruption, and schema mismatches.

Demo specification:

- Byte 0: `version = 1`.
- Bytes 1–2: **unsigned big-endian** payload length.
- Maximum app payload: **1000 bytes** in this demo (an application choice, **not a universal Internet MTU guarantee**).

~~~python
UDP_APP_MAX = 1000
UDP_HEADER = 3


def make_udp_packet(payload: bytes) -> bytes:
    if not isinstance(payload, bytes):
        raise TypeError("payload must be bytes")
    if len(payload) > UDP_APP_MAX:
        raise ValueError("Application payload too large")
    return b"\x01" + len(payload).to_bytes(2, "big") + payload


def parse_udp_packet(packet: bytes) -> bytes:
    if len(packet) < UDP_HEADER:
        raise ValueError("Missing header")
    if len(packet) > UDP_HEADER + UDP_APP_MAX:
        raise ValueError("Datagram exceeds limit")
    if packet[0] != 1:
        raise ValueError("Invalid version")
    expected = int.from_bytes(packet[1:3], "big")
    actual = len(packet) - UDP_HEADER
    if expected != actual or expected > UDP_APP_MAX:
        raise ValueError("Length mismatch / truncated datagram")
    return packet[3:]


packet = make_udp_packet(b"HELLO")
assert parse_udp_packet(packet) == b"HELLO"
assert parse_udp_packet(make_udp_packet(b"")) == b""
~~~

### 22.2. Reading One Extra Byte to Catch Oversized Datagrams

~~~python
packet, peer = sock.recvfrom(UDP_HEADER + UDP_APP_MAX + 1)
data = parse_udp_packet(packet)
~~~

Allocating `MAX + header + 1` ensures oversized packets read at least one byte beyond the cap so validation rejects them cleanly. Where supported, `recvmsg` with **`MSG_TRUNC`** flags truncation at the OS level directly.

**Limits:** version/length headers **neither authenticate senders nor guarantee delivery**. Production protocols still require authentication, replay protection, and OS oversize handling.

### 22.3. Why You Cannot Reassemble Truncated Remainder on the Next Read

UDP never turns discarded trailing bytes into a subsequent datagram. Large payloads over UDP require explicit **application chunking (transfer ID, chunk index, total size, timeouts, memory caps)** or a transport like QUIC that already provides stream reassembly.

## 23. Lost, Reordered, Duplicated: How UDP Apps Cope

Suppose a game client emits player positions:

~~~text
Datagram #100: x = 10
Datagram #101: x = 11
Datagram #102: x = 12
~~~

The receiver sees:

~~~text
#100 arrives
#102 arrives
#101 arrives late
~~~

If the app only wants the **latest** state, applying #101 after #102 snaps the character **backward**. A **sequence number or agreed timestamp rule** lets the receiver discard stale updates.

### 23.1. Sequence Gaps Do Not Prove Permanent Loss

Receiving `#100` then `#102` shows `#101` missing at that moment—yet `#101` might arrive milliseconds later or never arrive at all. Latest-state updates can safely skip `#101`; payment commands cannot be skipped casually without reliability and idempotency.

### 23.2. Timestamps and Clock Skew

Timestamps generated on separate hosts suffer **clock skew** and NTP jumps. Ordering messages **within a single sender stream** is usually simpler using sender sequence numbers, provided you handle **wraparound**, restarts, and session IDs.

### 23.3. How Retries Create Duplicates

Even when the network delivers every packet once, a client timing out on a slow ACK may **retransmit the command**. The server receives both the original and the retry. **Deduplication and idempotency** prevent double side effects.

## 24. Adding Reliability on Top of UDP Is More Than "Just Retry"

A reliable message protocol over UDP typically needs:

1. **Message IDs / sequence numbers** to identify units.
2. **ACK/NACK or timeouts** to detect missing messages.
3. **Retransmissions** for unacknowledged items.
4. **Duplicate suppression** to avoid double execution.
5. **Reassembly buffers and ordering** if strict order is required.
6. **Flow control** to avoid overwhelming slow receivers.
7. **Congestion control** to avoid collapsing network queues.
8. **Session management**, authentication, and encryption as needed.
9. **Retry caps, deadlines, and backoff** to prevent infinite storms.

### 24.1. Conceptual Stop-and-Wait ARQ Example

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: DATA(seq=10, payload=X)
    Note over R: Receive and record seq=10
    R--xS: ACK(seq=10) dropped
    Note over S: Timeout, sender retries
    S->>R: DATA(seq=10, payload=X) again
    Note over R: Duplicate received, do not apply X twice
    R-->>S: ACK(seq=10)
~~~

**Illustrative only.** Production protocols specify session lifetimes, timeout curves, retry limits, sequence wraparound, restart recovery, and duplicate-cache eviction.

### 24.2. Protocol ACK Is Not Business Commit

A custom protocol ACK might mean "datagram parsed by network thread" or "transaction committed to DB." Those mean vastly different things—name and document ACK semantics clearly.

### 24.3. When Should You Skip Retransmitting?

For **rapidly expiring state** (like live player coordinates), sending a newer snapshot beats resending stale state. For **purchase commands**, data cannot be dropped—use retries with idempotency or a reliable transactional protocol.

## 25. Latency and Throughput: Is TCP or UDP Faster?

There is no universal winner. Evaluate structure and workload requirements:

- **Handshake/setup:** TCP incurs setup round-trips; raw UDP sends immediately without a TCP handshake.
- **Reliability overhead:** TCP retransmits gaps, raising tail latency under loss; UDP apps can drop stale frames.
- **Layered UDP protocols:** QUIC adds its own handshake, encryption, congestion control, and reliability.
- **Network paths:** middleboxes, NATs, and firewalls treat TCP and UDP differently.
- **Packet sizing:** oversized UDP datagrams risk fragmentation; TCP handles segmentation automatically.
- **CPU/memory:** TLS, encryption, serialization, buffer copies, and scheduling all carry costs.
- **Load behavior:** unthrottled UDP under congestion destroys throughput and spikes loss across flows.

### 25.1. Request Time Decomposition

Conceptual breakdown:

\[
T_{\mathrm{response}}\approx
T_{\mathrm{setup}}+
T_{\mathrm{queue}}+
T_{\mathrm{network}}+
T_{\mathrm{processing}}+
T_{\mathrm{retry}}.
\]

Phases can **overlap** during pipelining, streaming, or multiplexing, so addition here is a qualitative mental model rather than a rigid formula.

### 25.2. One Short Packet Is Not Automatically Fastest End to End

A fast UDP `sendto` still stalls if the server needs more data or the reply drops and triggers timeouts. A reused HTTP/2 or persistent TCP connection avoids fresh handshakes and benefits from mature framing/congestion stacks. Benchmark **end-to-end request time**, not one `sendto` call.

### 25.3. Nagle, Delayed ACK, and `TCP_NODELAY`

Over TCP, **Nagle's algorithm** and **delayed ACKs** can interact to add latency to sequences of small writes. `TCP_NODELAY` disables Nagle's algorithm in supporting stacks.

However, **enabling `TCP_NODELAY` does not speed up every app**: batching small writes properly at the application layer avoids flooding the wire with tiny high-overhead segments. Profile your workload before toggling socket flags.

## 26. Head-of-Line Blocking Across Layers

**Head-of-line (HOL) blocking** occurs when later work/data stalls waiting on an earlier stalled item.

### 26.1. TCP Stream Ordering

When early stream bytes drop, later segments that arrived safely sit buffered in the kernel rather than surfacing to the application until the missing bytes arrive.

### 26.2. Application Processing Queues

A web server handling jobs sequentially on one worker blocks later requests behind a slow query **regardless of transport**. Swapping TCP for UDP never fixes a serialized backend queue.

### 26.3. Multiplexed Logical Streams on One Connection

When one protocol multiplexes multiple logical streams onto **one TCP connection**, a single dropped TCP packet stalls delivery across all multiplexed streams until TCP recovers.

QUIC provides **independent ordered streams**, eliminating cross-stream transport HOL blocking—while still sharing congestion control, flow control, network paths, and any app-level dependencies.

### 26.4. "Zero HOL Blocking" Everywhere Is a Myth

Whenever business rules dictate "step A must commit before step B runs," waiting for A is inherent. Distinguish **transport-induced HOL** from **domain-required ordering**.

## 27. TLS, DTLS, and Encryption Do Not Change Stream vs. Datagram Semantics

Over untrusted networks, plain TCP and UDP provide **neither authentication nor confidentiality**. Security protocols layer atop or alongside them:

| Scenario | Typical Mechanism | Key Note |
| --- | --- | --- |
| App data over TCP | **TLS** (e.g., HTTPS over HTTP/1.1 or HTTP/2) | Protects the byte stream per session; app still needs framing |
| Datagram protocols | **DTLS** | Adapts TLS security for datagram transports |
| HTTP/3 | **QUIC over UDP** with integrated TLS 1.3 | Provides independent reliable streams and encryption |
| Raw UDP | No payload confidentiality/auth | Add encryption/auth explicitly for sensitive data |

### 27.1. A TLS Record Is Not an Application Message

Internally, TLS splits data into encrypted **records**, yet reading from a **TLS stream API** still yields arbitrary byte chunks misaligned with peer writes. **Never rely on TLS record boundaries as application framing.**

### 27.2. Encryption Does Not Prevent Duplicate Submissions

TLS encrypts channels and verifies peer identities, yet if a client **retries** a request after a timeout, the server still needs **idempotency** to avoid double execution.

### 27.3. UDP Checksum Is Not Authentication

TCP/UDP checksums catch accidental bit flips—they **never stop active attackers** from forging or modifying packets. Never substitute UDP checksums for AEAD/MAC cryptography.

## 28. QUIC: Using UDP as the Substrate for Reliable Multiplexed Streams

**QUIC** decisively disproves "UDP is only for unreliable fire-and-forget traffic." Built atop **UDP datagrams**, QUIC implements:

- Integrated encrypted handshake and authentication.
- Multiple independent **logical streams**, each reliably ordered independently per QUIC rules.
- Retransmissions, flow control, and congestion control.
- Connection IDs and path migration mechanics.

~~~mermaid
flowchart TD
    H["HTTP/3"] --> QS["QUIC streams and control"]
    QS --> U["UDP datagrams"]
    U --> I["IP network"]
~~~

### 28.1. QUIC Is Not "TCP Wrapped in UDP"

QUIC differs fundamentally from TCP in header layout, loss recovery, stream multiplexing, and handshake design—it is its **own transport protocol** running over UDP, not TCP headers stuffed inside UDP.

### 28.2. Does QUIC Lose Data?

Underlying UDP datagrams carrying QUIC packets can still drop on the wire, and QUIC **detects losses and retransmits** reliable stream frames cleanly. Never claim "HTTP/3 is unreliable because it uses UDP."

### 28.3. HTTP/3 Does Not Bypass App Validation

HTTP/3 still uses HTTP methods, headers, statuses, authentication, and business logic. Switching HTTP/2-over-TCP to HTTP/3-over-QUIC **does not make order creation idempotent** or bypass input validation and authorization.

## 29. DNS, Media, Games, and File Transfers: Real-World Choices

| Use Case | Common Transport | Rationale / Caveats |
| --- | --- | --- |
| Traditional DNS | Usually UDP; also supports TCP | Must handle payload limits, truncation flags, and TCP fallback |
| Web HTTP/1.1, HTTP/2 | Typically TCP + TLS for HTTPS | HTTP defines application framing and request/response semantics |
| HTTP/3 | QUIC over UDP | QUIC supplies reliable streams and built-in encryption |
| File downloads | TCP or equivalent reliable stream | Demands byte completeness plus app-level hash checks if needed |
| Interactive voice/video | Often RTP/media on UDP or media transport | Stale frames may be less valuable than fresh frames |
| Game state updates | UDP / QUIC / custom datagram protocols | Needs sequence numbers, snapshots, stale-drop rules |
| Checkout/payment APIs | Secured RPC/HTTP over suitable transports | Correctness rests on DB transactions and idempotency |
| Constrained IoT | Depends on network, reliability, power budget | Never pick UDP solely because demo scripts look shorter |

### 29.1. DNS Is Not "Always UDP"

DNS uses TCP for large responses, zone transfers, and fallbacks alongside modern DoT/DoH transports. Whenever UDP response truncation occurs, clients retry over TCP or another configured transport.

### 29.2. Media Apps Still Care About Loss

Voice and video pipelines combine **jitter buffers**, FEC, packet loss concealment, and bounded retransmissions. Prioritizing fresh packets **never means ignoring loss, corruption, or ordering completely**.

### 29.3. Large Files Do Not Fit in One UDP Datagram

A 2 GiB file cannot be shoved into one UDP datagram. Sending large files requires **chunking, sequencing/reassembly, ACKs, and integrity verification**—which TCP or QUIC reliable streams already handle cleanly so applications don't reinvent transport engineering.

## 30. Nonblocking Sockets, Event Loops, and Backpressure

Our earlier Python examples used **blocking sockets** for clarity. Scalable servers handling many concurrent connections rely on nonblocking I/O, event loops, or worker pools.

### 30.1. On Nonblocking Sockets, `recv` May Have Zero Bytes Ready Right Now

In nonblocking mode, a read/write with nothing ready raises **`BlockingIOError`** (`EAGAIN`/`EWOULDBLOCK`) rather than blocking.

Contrast that carefully against:

- `b""` on a positive-size TCP `recv` indicating EOF.
- `socket.timeout` on blocking timeouts.
- `ConnectionResetError` and hard socket failures.

**Never treat `EAGAIN` as EOF**, and never spin in a busy `while True: recv()` loop without readiness polling.

### 30.2. Event-Driven Stateful Parsing

An asynchronous TCP parser typically maintains state per connection:

~~~text
CONNECTED
  |
  v
NEED_HEADER: accumulated 0..4 bytes
  |
  | Header complete, length validated
  v
NEED_PAYLOAD: accumulated 0..length bytes
  |
  | Payload complete
  v
FRAME_READY -> dispatch handler -> reset to NEED_HEADER
~~~

Each readable wakeup **appends newly read bytes** to the connection buffer; once a full frame completes, the parser dispatches it and preserves leftover bytes for the next frame.

### 30.3. Backpressure

Suppose clients send 100,000 requests/sec while the server only processes 20,000:

- Unbounded queues exhaust RAM quickly.
- Unbounded workers create thread contention and database collapse.
- Bounded queues, concurrency quotas, flow control, and explicit overload rejections keep latency stable.

TCP flow control helps at the byte layer, yet apps still need **application-level backpressure**: capping queued frames, active jobs, DB pool waiters, and buffered bytes.

### 30.4. Never Call Blocking `sendall` Inside an Event Loop

A blocking write on a slow peer freezes the entire event loop for every other client. Nonblocking servers maintain **bounded outbound write buffers**, handle **partial writes**, and subscribe to writable events when drained.

Proven async frameworks handle most of this complexity far more safely than hand-rolling raw `select` loops from scratch.

## 31. Timeouts and Distinguishing Failure Modes

| Observation | What Actually Happened | Correct Inference |
| --- | --- | --- |
| `recv` returns fewer bytes than asked | Partial chunk arrived | Keep reading per framing rules; not EOF |
| `recv` returns `b""` on TCP | Write stream closed by peer | No more bytes arriving; flag error if mid-frame |
| Timeout | Deadline elapsed before completion | Peer may still have processed the request |
| Connection reset | Peer or middlebox reset stream | Remote transaction state may be unknown |
| `send` returns smaller count | Partial buffer acceptance | Loop to send remaining bytes |
| `sendall` raises exception | Write failed mid-call | Cannot assume zero bytes reached peer |
| UDP `recvfrom` returns `b""` | Empty datagram arrived | Not TCP EOF |
| UDP timeout | No matching datagram arrived in time | Request or reply may have dropped or lagged |

### 31.1. Per-Read Timeout vs. Total Frame Deadline

A per-`recv` timeout still allows a **slow-drip peer** sending 1 byte just before each timeout expires to tie up a server socket indefinitely. Enforce a **total frame deadline**, payload caps, and minimum progress rates where needed.

### 31.2. Errors Mid-Frame

If a TCP reader already consumed 10 of 100 payload bytes before timing out without saving parser state, **never interpret the remaining 90 bytes as the next frame's header**. Unless safely resumable, **close the connection/session** and let higher layers retry via request ID.

### 31.3. TCP Keepalive Is Not Instant Failure Detection

OS **TCP keepalive** defaults are typically measured in minutes or hours and vary by platform. Protocols needing fast liveness detection use explicit application heartbeats and deadlines.

Never treat "open TCP socket without error" as proof the peer is healthy right now.

## 32. Defensive Design: Network Input Is Untrusted Input

A hostile or buggy peer can send:

- Huge bogus frame lengths.
- Invalid UTF-8 or malformed JSON/schemas.
- Floods of tiny frames.
- Half a header followed by silence.
- Truncated or mismatched-version UDP packets.
- Duplicate request IDs.
- Spoofed UDP source addresses where networks permit.

### 32.1. Defense Layers

| Layer | Recommended Checks |
| --- | --- |
| Transport | Timeouts, resets, connection caps, socket error handling |
| Framing | Bounds checks, version checks, boundaries, buffer caps |
| Serialization | UTF-8 validity, JSON/schema validation, integer bounds, byte order |
| Authentication | Peer identity, credentials, TLS client certs / tokens |
| Authorization | Is peer permitted to invoke this action? |
| Business logic | Invariants, idempotency, ACID transactions |
| Resource control | Rate limits, max in-flight work, memory budgets, backpressure |
| Observability | Request IDs, metrics, traces, logs scrubbed of secrets |

### 32.2. UDP Spoofing and Amplification Attacks

Because raw UDP allows spoofed source IPs on misconfigured networks, a public UDP server accepting tiny requests and returning huge responses can be abused for **reflection/amplification DDoS attacks** against third-party victims.

Mitigations include **strictly capping unauthenticated response size**, rate limiting, return-reachability validation (cookies/tokens), avoiding payload expansion, and network anti-spoofing filtering.

**Never build a public UDP endpoint that blindly blasts kilobytes back to unverified `recvfrom` peers.**

### 32.3. TLS Does Not Replace Input Validation

Authenticated TLS/QUIC peers can still send oversized frames or invalid commands (compromised clients, bugs). Always run **schema validation, authorization, and resource caps** after decrypting frames.

### 32.4. Serving Local Files Safely

If a peer sends a filename over TCP or UDP for download, enforce strict path normalization and access checks against **path traversal**. Choice of byte stream vs. datagram does not protect against arbitrary file read bugs.

## 33. NAT, Firewalls, and Connectivity

**NAT** translates IP/port pairs across boundaries; **firewalls** filter flows per policy.

### 33.1. Why UDP Must Account for Short Idle Timeouts

NAT gateways and stateful firewalls frequently expire idle UDP state **much faster than TCP**. After brief inactivity, incoming datagrams to an old mapped port may be dropped silently.

Long-lived UDP apps across the Internet must manage **NAT mapping lifetimes, paced keepalives, peer address rebinding, and reconnection flows**.

### 33.2. TCP Through NAT

TCP connection flags give middleboxes explicit lifecycle cues, yet connections still break on NAT reboots, address shifts, Wi-Fi roams, or aggressive timeouts. TCP **never guarantees eternal sockets**.

### 33.3. Multicast/Broadcast Never Means "Reaches the Whole Internet"

UDP multicast/broadcast delivery depends strictly on:

- Valid group/broadcast addresses.
- Socket options and group membership.
- Router multicast support and TTL/Hop Limit.
- Firewalls and network policies.

Across the public Internet, **never assume UDP multicast or broadcast propagates globally**.

## 34. Observing and Troubleshooting TCP/UDP in Production

When a networked app slows down or drops data, isolate symptoms across layers:

- **Application layer:** parsing time, DB queries, worker queue waits.
- **Socket/transport:** queued socket bytes, retransmissions, RTT, resets, buffer pressure.
- **IP/network path:** packet loss, MTU, latency, routing, NAT expirations.
- **Host runtime:** CPU saturation, scheduler stalls, RAM pressure, GC pauses, FD limits.

### 34.1. Checklist for TCP Framing Bugs

Ask:

1. Does the receiver **loop per frame**, or parse a single raw `recv`?
2. Does the length header count **bytes** rather than characters?
3. Does the parser survive arbitrary splits and coalesced frames?
4. Are `MAX_FRAME_SIZE` and total memory capped?
5. Is clean EOF at header start separated from mid-frame EOF?
6. Are total frame read deadlines enforced?
7. Are trailing bytes after one frame preserved for the next?

### 34.2. Checklist for UDP Datagram Issues

Ask:

1. Can payloads exceed the `recvfrom` buffer size?
2. Are IP fragmentation or Path MTU drops occurring?
3. Are datagrams dropping, reordering, or duplicating?
4. Are sequence numbers and stale-packet policies enforced?
5. Is the sender overwhelming receiver/network buffers?
6. Are NAT or firewall idle timeouts dropping return packets?
7. Are authentication and anti-replay protections active?

### 34.3. Packet Captures Do Not Directly Display Application Records

Packet captures inspect wire/host segments and datagrams, subject to limits:

- **TLS/QUIC encryption** hides app payloads without authorized session keys.
- **NIC offloads** (TSO/LRO/GRO) alter segment sizes seen on host captures vs. the physical wire.
- TCP segment cuts rarely match `send()` calls or app frames.
- Single-sided captures cannot prove packets arrived at the far host.

**Never conclude "TCP sent two messages" because a capture shows two TCP segments.** Inspect application framing instead.

### 34.4. Core Transport Metrics

| Metric | Purpose |
| --- | --- |
| RTT | Measured round-trip latency |
| Packet loss / retransmissions | Signals transit drops or recovery load |
| Goodput | Useful application payload bytes/sec |
| Throughput | Layer-specific bytes/sec |
| P95/P99 request latency | Tracks tail delays |
| Socket read/write wait | Separates transport blocking from CPU work |
| Connection count / in-flight bytes | Tracks concurrency and memory usage |
| Frame parse failures | Catches bad lengths, encodings, or versions |
| UDP sequence gaps | Signals missing or delayed datagrams |

Remember a sequence gap **does not prove permanent loss** right away—it could simply be out-of-order. Define explicit **observation windows and deadlines** before reporting UDP loss.

## 35. Bandwidth, RTT, and In-Flight Data

On a path of bandwidth \(R\) bit/s and \(RTT\) seconds, the **Bandwidth–Delay Product (BDP)** is:

\[
\text{BDP} = R \times RTT.
\]

Ideal example:

\[
R=100\,\text{Mbit/s},\qquad RTT=0.1\,\text{s}.
\]

\[
\text{BDP}=10\,\text{Mbit}\approx1.25\,\text{MB}.
\]

Meaning: keeping a 100 Mbps pipe full across a 100 ms RTT requires roughly 1.25 MB of data **in flight** and adequately sized windows/buffers.

### 35.1. Why BDP Is Not a Single-Message Size

BDP measures total **concurrent data in flight** filling the pipe—it **never requires** sending a single 1.25 MB UDP datagram or calling `send()` once with 1.25 MB.

Many segments/packets fly concurrently, paced by TCP congestion windows, receive windows, and app write loops.

### 35.2. Throughput vs. Goodput

- **Throughput** may include headers and retransmissions depending on measurement layer.
- **Goodput** tracks **fresh application payload** reaching the consumer.

Heavy TCP retransmissions inflate wire throughput while dragging goodput down. Never compare unlabeled "Mbps" figures across protocols without matching definitions.

## 36. Case Study A — Sending Multiple JSON Commands Over One TCP Connection

An assignment platform sends:

~~~text
{"type":"submit","id":"A1"}
{"type":"submit","id":"A2"}
{"type":"status","id":"A1"}
~~~

If the backend writes:

~~~python
# WRONG: assumes each recv matches one JSON request.
# while True:
#     packet = conn.recv(4096)
#     if not packet:
#         break
#     handle_json(packet)
~~~

It passes only by luck during local loopback tests.

### 36.1. Proper Design

1. Encode each JSON command to UTF-8 bytes.
2. Wrap each payload in a 4-byte length-prefixed **frame**.
3. Server loops `receive_frame` until clean EOF or error.
4. Decode and validate each payload separately.
5. Attach **request IDs** if responses can pipeline or multiplex.
6. Bound frame sizes and concurrent in-flight requests.
7. Handle `submit` retries idempotently in the database.

### 36.2. Testing Against Arbitrary Chunk Splits

Feed the exact same stream bytes to the TCP parser under varied chunks:

~~~text
Split A: [4-byte header] [payload]
Split B: [1 byte header] [3 bytes header + payload]
Split C: [header + 2 payload bytes] [remaining payload]
Split D: [frame1 + frame2 + partial frame3] [rest of frame3]
~~~

A correct stream parser must emit the **exact same sequence of decoded messages** across every chunking pattern.

This is a vital test property: **framing invariance under arbitrary chunking**.

## 37. Case Study B — Game Player Positions Over UDP

A server broadcasts character positions 20 times/sec. Each datagram carries:

~~~text
session_id
entity_id
sequence_number
timestamp or logic tick
x, y, velocity
authentication/integrity tag as needed
~~~

### 37.1. Essential Rules

- **Sequence numbers** track order per session.
- **Session IDs** separate reconnects and restarts.
- **Staleness policy:** discard outdated positions rather than retransmitting them.
- **Rate limits and size caps** prevent flooding.
- **Authentication** stops spoofed movement updates.
- **Input validation** rejects impossible coordinates/velocities.

### 37.2. When Datagram `#105` Arrives Before `#104`

For latest-position snapshots, apply `#105` and drop late `#104`. If `#104` were an "item purchase" command, dropping it would break game state—distinct message classes demand **distinct delivery semantics**.

### 37.3. Why Not Broadcast One Giant Datagram for Every Player?

Huge payloads risk fragmentation, full-packet loss, parsing spikes, and delay. Apps use **interest management**, entity grouping, and **delta snapshots** carefully balancing consistency against packet budget.

## 38. Case Study C — Ticket Reservation API Requiring Zero Duplicates

An app calls `POST /reservations` over HTTPS/TCP or HTTP/3/QUIC with a unique ID:

~~~json
{
  "request_id": "req-2026-001",
  "event_id": "event-A",
  "seat_id": "A12"
}
~~~

### 38.1. Transport Alone Cannot Prevent Duplicates

The client may time out *after* the server committed the reservation. When the client retries, unguarded servers create duplicate bookings.

### 38.2. Database-Layer Guarantees

- Enforce a unique constraint on **`request_id`** within scope.
- Enforce transactions/constraints ensuring **one seat cannot be sold twice**.
- Record the business change and request outcome **atomically in one transaction**.
- On retry with the same ID, return the **stored prior outcome** cleanly.
- Preserve IDs across gateways and internal queues.

Switching between TCP and UDP **never creates ACID transactions or fixes database races**.

## 39. Case Study D — Transferring a Large File

A client uploads a 2 GiB file. Regardless of transport, the design must handle:

1. **Exact byte progress** and partial-transfer detection.
2. **Streaming chunks** rather than buffering 2 GiB in RAM.
3. **Post-transfer integrity checks** (cryptographic hash/checksum per requirements).
4. **Resumability** after network drops.
5. **Authentication and path/permission checks**.
6. **Size limits, path sanitization, and storage quotas**.

### 39.1. Over TCP

Stream file chunks inside a framed protocol specifying **expected file length** or record structure alongside metadata headers.

If the socket drops halfway, never assume the partial file on disk is complete—**verify byte count, hash, and explicit commit status**.

### 39.2. Over UDP

You must build chunk IDs, sequence tracking, ACK/retry loops, reordering, deduplication, congestion control, and MTU bounds—or use an existing UDP transport like **QUIC reliable streams** rather than reinventing transport reliability poorly.

### 39.3. Optimizing File Throughput

Measure **goodput**, RTT, retransmissions, windows, disk I/O, CPU, and memory. Slow disk writes or TLS encryption frequently bottleneck transfers ahead of wire speed.

## 40. Common Misconceptions

| Misconception | Why It Is False | Correct Understanding |
| --- | --- | --- |
| "One TCP `send` equals one `recv`" | TCP drops send boundaries | Add explicit framing and read loops |
| "`recv(4096)` always waits for 4096 bytes" | Argument is a maximum byte cap | Handle short reads via loops |
| "`sendall` builds a TCP message" | It merely loops sending raw bytes | Framing headers/delimiters live in app protocol |
| "TCP always sends one segment per write" | Stacks split, coalesce, and retransmit | Separate wire segments from app messages |
| "TCP reliability means connections never drop" | Resets, timeouts, and network cuts happen | Handle socket errors and retry policies |
| "TCP ACK means server committed DB" | ACK confirms transport receipt only | Require application-level commit responses |
| "TCP retransmission duplicates commands" | Sequence offsets deduplicate stream bytes | Separate transport retries from app retries |
| "TCP guarantees exactly-once orders" | Client timeouts + DB lack idempotency | Use idempotency keys and DB transactions |
| "TCP `b""` is an empty message" | `b""` signals stream EOF on TCP | Distinguish stream vs. datagram contracts |
| "UDP `b""` means EOF" | UDP allows 0-byte datagrams | Never break UDP loops on empty payloads |
| "UDP has zero error checking" | UDP includes a checksum | Checksum detects errors, not attacks or loss |
| "UDP is always faster than TCP" | Speed depends on protocol, RTT, workload | Measure full end-to-end request time |
| "UDP datagram boundaries guarantee delivery" | Boundaries preserve unit shape, not arrival | Handle drops, timeouts, and reordering |
| "UDP delivers in send order" | Datagrams can arrive out of order | Track sequence numbers and handle late arrivals |
| "UDP never duplicates packets" | Networks and app retries duplicate packets | Deduplicate where semantics require |
| "Short `recvfrom(n)` leaves rest for next call" | Excess bytes of that datagram drop | Size buffers properly and check `MSG_TRUNC` |
| "One UDP datagram is always one IP packet" | Large datagrams fragment across IP | Stay comfortably below Path MTU |
| "Length prefixing alone makes parsing secure" | Attackers can send fake huge lengths | Validate caps, auth, timeouts, and schemas |
| "JSON creates message boundaries on TCP" | JSON splits or coalesces across reads | Frame payloads or use streaming parsers |
| "UTF-8 string length equals byte length" | Multi-byte characters take 1–4 bytes | Compute header lengths from encoded `bytes` |
| "TLS records act as app messages" | TLS stream APIs behave like byte streams | Keep explicit framing above TLS |
| "HTTP/3 uses UDP so it's unreliable" | QUIC adds reliable streams above UDP | Look at actual transport capabilities |
| "QUIC is just TCP stuffed inside UDP" | QUIC is a distinct transport design | Learn QUIC streams and recovery rules |
| "UDP broadcasts reach the whole Internet" | Routers and policies scope broadcasts | Respect local/network routing boundaries |
| "Socket writable means all bytes send at once" | Nonblocking writes may take partial slices | Buffer remaining bytes with backpressure |
| "Timeout proves request never ran" | Reply may drop after DB commit | Use idempotency keys and status queries |
| "Raising timeouts fixes framing bugs" | Misaligned reads stay broken regardless | Fix frame parsing logic properly |
| "Capture shows 2 TCP segments = 2 messages" | Segments never mirror app framing | Parse application protocol payloads |
| "100% link throughput means app succeeded" | Wire bytes differ from business commits | Measure goodput and transaction outcomes |

## 41. Practice Exercises

### Exercise 1 — Stream Chunks Splitting Across Sends

Side A calls `sendall(b"AB")` then `sendall(b"CDE")`. List three valid sequences of `recv()` results at B assuming all five bytes arrive. Can TCP be configured to remember automatically that `"AB"` was the first message?

*Hint:* `[b"A", b"BCDE"]`, `[b"ABCD", b"E"]`, and `[b"ABCDE"]` are all valid. Message boundaries must be defined in the application protocol.

### Exercise 2 — Out-of-Order Datagrams

A client sends UDP datagram #1 `b"A"` then #2 `b"B"`. The server receives #2 before #1. Does this violate UDP? Would receiving `"B"` before `"A"` violate TCP if they were consecutive pieces of one ordered TCP stream?

### Exercise 3 — Data Units

Distinguish **application message**, **TCP segment**, **UDP datagram**, **IP packet**, and **Ethernet frame**. Must one application message map 1-to-1 to lower-layer units?

### Exercise 4 — Bytes vs. Characters

A Vietnamese string with diacritics is UTF-8 encoded. Should a byte-length header store `len(text)` or `len(text.encode("utf-8"))`? Why?

### Exercise 5 — Encoding a Header

A protocol uses a 4-byte unsigned big-endian header with length = 258. Write the four hex bytes and total frame size when the payload is 258 bytes.

*Answer:* Header `00 00 01 02`; total frame size \(4+258=262\) bytes.

### Exercise 6 — Coalesced Frames

Frame 1 has payload `b"CAT"`, frame 2 has `b"OK"`. Write the contiguous hex bytes for both length-prefixed frames back-to-back. If the first `recv` returns 5 bytes, what must the parser do next?

*Answer:* Frame 1: `00 00 00 03 43 41 54`; frame 2: `00 00 00 02 4F 4B`. The parser must keep reading the rest of frame 1's payload before moving to frame 2—never judge messages by one `recv` return size.

### Exercise 7 — Clean EOF vs. Mid-Frame EOF

Using `receive_frame`, distinguish: (a) EOF right before header; (b) 2 of 4 header bytes read then EOF; (c) header `length=3`, 1 of 3 payload bytes read then EOF. Which returns `None` and which raises `EOFError`?

### Exercise 8 — Empty Frames

What does TCP header `00 00 00 00` mean in this lesson's protocol? Why can't an API return `b""` for both EOF and an empty frame?

### Exercise 9 — Oversized Length Header

A client sends header length = 100 MiB while the server caps frames at 1 MiB. At which stage should the server catch this, and what risk arises if it checks only after reading the entire payload?

### Exercise 10 — Short `send` on TCP

A sender calls `send(data)` with 10,000 bytes and gets back 2,048. What must the caller do? Why is `sendall` convenient in blocking code yet still no proof the peer parsed the message?

### Exercise 11 — Multi-Client TCP Server

A server holds one listening socket and two accepted sockets for two clients. Which socket reads each client's payload? How does `accept` differ from UDP `recvfrom`?

### Exercise 12 — Half-Close

A client sends a request, calls `shutdown(SHUT_WR)`, and then reads the response. Is that valid in TCP? Which protocol style allows using EOF to mark end of request?

### Exercise 13 — TCP Gap and App Reads

An early TCP segment drops while a later segment arrives. Why does receiver TCP withhold the later bytes from the app? How does that connect to HOL blocking?

### Exercise 14 — TCP ACK vs. DB Commit

A client sends an order, the server commits to DB, and the reply drops before reaching the client. Can the client know for sure the order failed? Propose an idempotency key and status-lookup flow.

### Exercise 15 — Truncated UDP Datagram

A 1500-byte UDP datagram arrives, and `recvfrom(512)` returns 512 bytes. Can you call `recvfrom(988)` next to read the rest of **the same datagram**? What is the fix?

### Exercise 16 — Zero-Length UDP Payload

A UDP server's `recvfrom(2048)` returns `(b"", client_addr)`. Does that mean the client closed a TCP connection? State its real meaning in UDP.

### Exercise 17 — MTU vs. MSS

Distinguish TCP MSS and IP MTU. Why do huge UDP `sendto` calls risk failure under IP fragmentation, especially if a single fragment drops?

### Exercise 18 — UDP Sequence Numbers

A game server receives `#100, #103, #101, #102`. If only latest player coordinates matter, should `#101` overwrite `#103`? How would handling differ if the packets were bank transfer commands?

### Exercise 19 — Stop-and-Wait

A sender sends `DATA seq=10`, the receiver processes it and sends `ACK`, and the ACK drops. The sender retries `seq=10`. What must the receiver do to avoid executing the transaction twice?

### Exercise 20 — Flow Control vs. Congestion Control

Explain the difference between a slow-reading receiver and a congested network path. How does TCP respond to each? Does raw UDP provide equivalents automatically?

### Exercise 21 — Nonblocking Sockets

A nonblocking socket raises `BlockingIOError` (`EAGAIN`). Is that EOF? Which event must an event loop wait for before retrying? If nonblocking `send` sends only part of a buffer, how should remaining bytes be managed?

### Exercise 22 — TLS and Message Framing

Why does running TLS over TCP still not make one app `recv` match one JSON object? Are TLS records equivalent to application messages?

### Exercise 23 — QUIC and HTTP/3

Which transport sits underneath QUIC? Does QUIC offer reliable streams? Why shouldn't you call QUIC "plain TCP inside UDP"?

### Exercise 24 — BDP Calculation

A 100 Mbit/s path has 100 ms RTT. Compute approximate BDP in decimal megabits and megabytes. Must you send one UDP datagram equal to BDP?

### Exercise 25 — NAT Idle Timeouts

A UDP app sends periodic heartbeats through NAT. If the NAT mapping expires, what symptoms occur? Does calling UDP `connect()` force the NAT box to keep its mapping forever?

### Exercise 26 — Defending Against UDP Amplification

A server accepts a 20-byte UDP packet and immediately replies with 5,000 bytes to an unauthenticated source IP. Why is this a reflection/amplification vulnerability? Propose limits and validation checks.

### Exercise 27 — Packet Captures

A packet capture on one host counts 5 TCP segments for one request. Can you conclude the app sent 5 separate messages? What must you inspect instead to verify message framing?

### Exercise 28 — Designing Large File Uploads

A client uploads large files that may lose connectivity midway. Over TCP or QUIC streams, design metadata headers, chunking, hashes, resume tokens, size caps, and commit markers so truncated uploads are never treated as complete.

### Exercise 29 — Designing Game Traffic

Choose TCP or UDP/QUIC for: (a) position updates 20 times/sec; (b) buying in-game items; (c) in-game text chat. For each, justify ordering, latency, idempotency, reliability, and security requirements.

### Exercise 30 — Fuzzing Framing Splits

Write a test harness feeding one byte stream into a TCP parser across arbitrary chunks: 1 byte at a time, exact whole frames, coalesced multi-frames, and mid-payload EOF. Which parser invariants must stay identical across valid splits?

### Exercise 31 — Bad UTF-8 and JSON

A frame arrives with exact header byte count, yet its payload is invalid UTF-8. Is this a transport, framing, encoding, or business failure? Should it be passed to the JSON parser?

### Exercise 32 — Production Latency Diagnosis

An API exhibits climbing P99 latency alongside elevated TCP retransmissions. Can you immediately conclude TCP is the sole root cause? Design measurements isolating network RTT/loss, socket waits, app queues, DB latency, CPU, and quotas.

## 42. TCP/UDP and Parser Design Checklist

1. **Is app data a stream or discrete records?** Are message boundaries clearly defined?
2. **Is transport TCP, UDP, or QUIC/other?** Never guess from app name alone.
3. **Does TCP have framing?** Never assume one `recv` equals one `send`.
4. **If length-prefixed:** how many header bytes, signed/unsigned, byte order, what does length measure?
5. **Are max frame size, max in-flight bytes, and total connections capped?**
6. **Handled short reads?** Does a loop or state machine read complete bytes?
7. **Handled partial `send`?** Does code transmit remaining unsent slices?
8. **Are boundary-start EOF and mid-frame EOF distinguished?**
9. **Are 0-length frames valid?** Kept unambiguous from EOF and JSON `null`?
10. **Do timeouts enforce total frame deadlines?** Guard against slow-drip peers.
11. **Are UTF-8, JSON, and schemas validated separately?** Never confuse characters with bytes.
12. **Handled coalesced frames?** Preserved trailing bytes for the next frame?
13. **Are UDP datagram boundaries respected?** Never merge separate datagrams improperly.
14. **Are UDP receive buffers large enough?** Detected truncation/oversize payloads?
15. **Evaluated Path MTU and fragmentation?** Avoided needlessly large datagrams.
16. **Handled empty UDP datagrams?** Never mistaken for TCP EOF.
17. **Handled loss, reordering, and duplicates?** Tailored per message semantics.
18. **Included sequence numbers, session IDs, and late-packet rules?**
19. **For custom retries/timeouts/dedup:** are ACK meanings documented cleanly?
20. **Enforced pacing/congestion control for UDP flows?**
21. **Still enforced framing and validation above TLS/QUIC?**
22. **Included authentication, authorization, and replay protection?**
23. **Added idempotency keys for side-effecting commands?**
24. **Instrumented goodput, P99, RTT, retransmissions, and queues?**
25. **Capped resources?** Socket buffers, RAM, CPU, DB pools, queues.
26. **Enforced backpressure when consumers lag?** Never queue infinitely.
27. **Verified behavior across NATs, firewalls, and real paths?**
28. **Tested arbitrary TCP chunk splitting and coalescing?** Never rely on lucky loopback runs.
29. **Tested UDP loss, reordering, truncation, and oversize inputs?**
30. **Documented OS, runtime, IPv4/IPv6, security, and workload assumptions?**

## Key Takeaways

- **TCP is a byte stream**, not a message protocol. Bytes arrive in order, while each `recv` can return fewer or more bytes than individual `send` calls.
- **UDP is datagram-oriented**, preserving single receive boundaries, yet raw UDP **never guarantees arrival, ordering, uniqueness, or automatic retries**.
- **TCP segments, IP packets, and application messages are distinct.** One `send` is not one segment, and one segment is not one JSON record.
- **Over TCP, applications must implement framing** via length prefixes, delimiters, fixed sizes, or grammars, handling short reads, coalesced frames, truncated reads, EOF, and size caps.
- **Over UDP, each read maps to one datagram**, yet small buffers silently truncate datagrams rather than leaving tails for subsequent reads.
- **`b""` carries opposite meanings**: positive-count TCP `recv` returning `b""` marks EOF; UDP `recvfrom` returning `b""` can be a valid empty datagram.
- **TCP retransmissions recover transport bytes**, never proving DB commits; client retries still cause duplicate transactions without idempotency.
- **QUIC runs over UDP** while implementing its own transport semantics and reliable multiplexed streams; HTTP/3 is not "unreliable web requests."
- **Security, flow control, congestion control, backpressure, deadlines, and idempotency** belong at distinct layers that must work together.
- Pick TCP vs. UDP from **real requirements**: latency tolerance, reliability, ordering, framing, staleness rules, target networks, operations, and engineering cost.

**Self-Check Question:** One client sends two back-to-back JSON strings of 50 and 100 bytes over TCP; another sends two UDP datagrams carrying those same JSON payloads. List every false assumption to avoid when receiving, how to identify **message boundaries**, how to detect **EOF vs. truncation**, how to handle **timeouts/retries**, and why socket-level success **does not guarantee** the database transaction completed exactly once.
