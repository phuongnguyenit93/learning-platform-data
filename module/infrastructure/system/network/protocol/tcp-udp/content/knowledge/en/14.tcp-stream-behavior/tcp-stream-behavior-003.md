# Stream Coalescing and Stream Splitting at the Receiver

TCP provides the application with a reliable, ordered **continuous byte stream**. It preserves the order of bytes, but it does not preserve the boundaries between individual `send()` or `write()` calls made by the application. Consequently, the receiving side may read part of a single send, multiple sends combined in one read, or a completely different split than the sender's calls.

This behavior is commonly referred to as **stream coalescing** (combining data within the stream) and **stream splitting** (splitting data across reads). It is normal TCP behavior. Applications must determine message boundaries themselves using explicit framing rules, rather than relying on the number of `send()` calls, TCP segments, or `recv()` calls.

After this lesson, you will be able to:

- Explain why TCP preserves byte order but not application write boundaries.
- Distinguish between application writes, TCP segments, the receive buffer, and application reads.
- Recognize cases where one send is split across multiple reads or multiple sends are coalesced into one read.
- Write a loop to read the exact required number of bytes and detect when a connection ends mid-message.
- Choose an appropriate framing approach: fixed length, length field, delimiter, or EOF.
- Explain how buffering, Nagle's algorithm, delayed ACK, and network offloads affect packet observation.
- Use Wireshark to inspect the byte stream and diagnose application framing bugs.

## 1. TCP is a byte stream, not a message protocol

When an application writes data to a TCP socket, TCP receives a sequence of bytes. TCP may split that sequence into multiple segments for transmission. On the receiving side, TCP reorders bytes by sequence number, discards duplicates, and delivers the byte stream in order to the application.

TCP does not attach labels saying "this is the first `send()` call" or "the second message starts at this byte." Application write call boundaries are not transmitted over the network as part of TCP's service.

```text
Sending application                  Receiving application

send("HELLO")                        recv(...) -> "HE"
send("WORLD")                        recv(...) -> "LLOWOR"
                                     recv(...) -> "LD"

Bytes received in exact order: HELLOWORLD
Boundaries of the two send calls are not preserved.
```

The example above shows that the receiver can read part of the first send, followed by the remainder together with part of the second send. Another `recv()` call can retrieve the remaining bytes. TCP is still working properly because the final byte sequence always preserves the order `HELLOWORLD`.

### Both behaviors are valid

**One send split across multiple reads:**

```text
Sender:   send(12 bytes)
Receiver: recv(5 bytes) -> 5 bytes
          recv(5 bytes) -> 5 bytes
          recv(5 bytes) -> 2 bytes
```

**Multiple sends coalesced into one read:**

```text
Sender:   send("ABC")
          send("DEF")
          send("GHI")

Receiver: recv(1024) -> "ABCDEFGHI"
```

In the second case, the receiver cannot tell solely from the `recv()` result that the data came from three separate send calls. If it needs to be split into three messages, the application must use framing.

## 2. Why is data split or coalesced?

There are multiple layers of buffering and packetization decisions between an application's write call and the peer's read call.

```text
Sending application
    |
    | multiple send()/write() calls or one large call
    v
Socket send buffer
    |
    | TCP selects byte ranges and builds segments
    v
IP / link layer / network
    |
    | segments may arrive delayed, out of order, or retransmitted
    v
TCP receive processing
    |
    | orders bytes by sequence number
    v
Socket receive buffer
    |
    | application reads up to requested byte count
    v
Receiving application
```

Contributing factors include:

- **Send buffer:** the operating system may hold data from multiple writes before transmitting or segmenting it.
- **MSS and MTU:** segment size depends on TCP payload limits and packet sizes that can traverse the path.
- **Congestion control and receive window:** TCP regulates how much data may be in flight; data may be emitted in multiple bursts.
- **Nagle's algorithm:** can coalesce small writes while unacknowledged data is still in flight.
- **Delayed ACK:** the receiver may combine acknowledgments for multiple segments; this affects transmission pacing but does not create message boundaries.
- **Receive buffer:** received bytes can accumulate before the application calls `recv()`.
- **Application scheduling:** the application may wake up after many bytes have arrived, so one read retrieves a large batch of data.
- **TCP reassembly:** TCP can receive segments out of order and reorder bytes before delivering them to the application.
- **NIC offloads:** TSO, GSO, GRO, or LRO can alter how packets are split or coalesced at various points in the system.

Because these factors vary with load, operating system, network card, and read timing, an application must never rely on an accidental data split observed during a single run.

## 3. `recv(n)` means receive at most n bytes

On a TCP stream socket, `recv(n)` requests at most `n` bytes. If only part of the data is currently ready, the API can return fewer than `n` bytes without waiting for the buffer to fill. Therefore:

- `recv(1024)` may return 1024 bytes.
- It may also return 300 bytes even if the peer sent 1024 bytes in a single `sendall()` call.
- It may return 1024 bytes containing data from multiple writes on the sender side.
- On a blocking TCP socket, it typically waits for at least one byte, EOF, or an error, but does not guarantee waiting until `n` bytes arrive.
- On a non-blocking socket, it may report that no data is currently available (`EAGAIN`, `EWOULDBLOCK`, or the corresponding exception).

If the peer performs an orderly close of its send direction and all data preceding the FIN has been read, `recv(n)` with `n > 0` returns 0 bytes. If the peer closes while the application is reading a message whose framing requires more bytes, that message is incomplete—not a valid message simply because the socket returned EOF.

### `send()` can also write fewer bytes than requested

On the sending side, a single `send()` does not necessarily write the entire application buffer. The API can return an accepted byte count smaller than the input length. The application must continue sending the rest or use a convenience API such as Python's `sendall()` to loop until all data is sent or an error occurs.

`sendall()` ensures the library keeps invoking the send operation until all data is accepted by the socket or an error occurs. It still does not guarantee that the peer has received, read, or processed the data. That requires an application-layer acknowledgment protocol if the use case demands it.

## 4. Example: reading the exact required number of bytes

If the protocol specifies a fixed-size piece of data, the application must loop `recv()` until it has received that exact number of bytes. Never assume a single read will return all of them.

```python
def recv_exact(sock, size):
    """Read exactly size bytes from a blocking TCP socket."""
    if size < 0:
        raise ValueError("size must be non-negative")

    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            received = size - remaining
            raise EOFError(
                f"peer closed before frame completed: {received}/{size} bytes"
            )

        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
```

This function assumes a blocking socket with no timeout. For non-blocking sockets, you must maintain a buffer and read state across event loop iterations; `EAGAIN` is not EOF. If the socket has a timeout, you must decide whether a timeout aborts the message or allows reading to resume afterward.

Example of sending 12 bytes and reading them completely:

```python
payload = b"hello world!"
sock.sendall(payload)

received = recv_exact(sock, len(payload))
assert received == payload
```

On the receiving side, the function might call `recv()` multiple times yet return the exact 12 bytes to application logic. This handles a single message split across multiple reads.

## 5. Framing: how the application defines message boundaries

Because TCP does not preserve write boundaries, the application-layer protocol must define how to determine the start and end of each message. Common designs include fixed length, length field, delimiter, or EOF.

| Framing method | How completion is detected | Pros | Limitations |
|---|---|---|---|
| Fixed length | Each frame has a known size | Simple, easy to read completely | Inflexible if messages vary in length |
| Length field | Header declares payload byte count | Supports variable-length messages, allows back-to-back reads | Requires length validation and size limits |
| Delimiter | A byte sequence ends the message | Readable for text and line protocols | Must handle delimiters appearing in content and bound buffer size |
| EOF | Peer closes its send direction | Simple for one payload per connection direction | Unsuitable when multiple messages are needed on an open connection |

### 5.1. Fixed length

If every record is always 16 bytes long, the receiver calls `recv_exact(sock, 16)` for each record. Even if TCP splits a record across multiple reads or coalesces multiple records in the buffer, the function always returns 16 bytes each time.

### 5.2. Header containing payload length

A protocol can put the payload length in the first 4 bytes in network byte order (big-endian). The receiver reads the full header, decodes the length, validates limits, and then reads the full payload.

```python
import struct

MAX_FRAME_SIZE = 1_048_576  # 1 MiB, example application limit


def recv_frame(sock):
    header = recv_exact(sock, 4)
    (payload_size,) = struct.unpack("!I", header)

    if payload_size > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds the configured limit")

    return recv_exact(sock, payload_size)


def send_frame(sock, payload):
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds the configured limit")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)
```

`!I` represents a 32-bit unsigned integer in network byte order. The receiver must validate the size before allocating memory or reading the payload. Without a limit, a peer could send an enormous length value, causing the application to consume excessive memory or wait forever for data.

If the header was read completely but the peer closes before the payload finishes, `recv_exact()` raises EOF. The application should treat that as a truncated frame and handle it according to protocol error policy.

### 5.3. Delimiter

For text protocols, a newline character or `\r\n` sequence can terminate a line. The receiver must save incomplete data between reads, search for the delimiter, and retain any bytes after the delimiter for the next message.

Simple example using `bytearray`:

```python
MAX_LINE = 8192


def read_line(sock, buffer):
    delimiter = b"\r\n"

    while True:
        end = buffer.find(delimiter)
        if end >= 0:
            line = bytes(buffer[:end])
            del buffer[:end + len(delimiter)]
            return line

        if len(buffer) > MAX_LINE:
            raise ValueError("line exceeds the configured limit")

        chunk = sock.recv(4096)
        if chunk == b"":
            if buffer:
                raise EOFError("peer closed in the middle of a line")
            return None

        buffer.extend(chunk)
```

Calls to `read_line()` may pull additional data into the buffer. If a single `recv()` contains three lines, the first call returns the first line and keeps the next two lines in the buffer for subsequent calls. If the delimiter can appear inside the content, the protocol needs escaping or encoding rules to distinguish data bytes from the terminating delimiter.

### 5.4. EOF as a terminator

A protocol can define all bytes arriving before FIN as a single payload. This works when each connection direction carries only one item and the sender can half-close after finishing transmission.

EOF is unsuitable if both sides need to keep sending multiple messages on the same TCP direction. If the receiver waits for EOF to know a message has ended while the sender keeps its send direction open waiting for a response, both sides can wait on each other indefinitely.

## 6. Coalescing multiple messages in a single read

Suppose an application sends three length-prefixed frames back to back. TCP may carry all three frames in one or more segments. The receiver might call `recv(4096)` and receive:

```text
+-----------+---------+-----------+---------+-----------+---------+
| Length=3  | "CAT"   | Length=3  | "DOG"   | Length=4  | "BIRD"  |
+-----------+---------+-----------+---------+-----------+---------+
       Frame 1              Frame 2               Frame 3
```

If a single read retrieves all 3 frames, the parser must loop over the buffer:

1. Check whether the buffer contains at least 4 header bytes.
2. Read the first frame's length.
3. Check whether the buffer contains header plus payload.
4. If so, extract the frame and remove the processed bytes from the buffer.
5. Repeat to process the next frame.
6. If there is not enough data for the next frame yet, keep the remaining bytes and read more later.

Never discard leftover bytes simply because one read completed one frame. Those bytes may contain part or all of the next frame.

## 7. Splitting one message across multiple reads

Conversely, a 10,000-byte frame can arrive in multiple parts. The receiver might successively read 1,460 bytes, 2,920 bytes, 4,096 bytes, and the remainder, depending on packetization and application read timing.

The parser must preserve state between reads. With length-prefix framing, states might include:

- Waiting for the full length header.
- Payload length known, waiting for enough payload bytes.
- Complete frame available, ready to pass to application logic.
- EOF or error encountered while a frame is incomplete.

A non-blocking event loop typically uses a state machine rather than calling a blocking `recv_exact()` function. Each time data arrives, the program appends new bytes to the buffer, processes all complete frames, and retains any incomplete tail.

### State machine illustration

```text
          Receive new bytes
               |
               v
     Buffer has enough header bytes?
          /           \
         No           Yes
         |              |
         v              v
    Wait for more  Read frame length
                        |
                        v
               Buffer has enough payload?
                   /        \
                  No        Yes
                  |           |
                  v           v
             Wait for more Extract frame
                              |
                              v
                    Another complete frame?
                         /        \
                       Yes         No
                        |           |
                        +-- loop    v
                                 Wait for new bytes
```

If EOF occurs while the state machine is waiting for more bytes for a frame, that message is truncated. If the buffer is empty and EOF arrives on a frame boundary, the connection ended cleanly according to the chosen framing.

## 8. Receive buffer, backpressure, and flow control

The TCP receive buffer is a kernel memory region that holds received bytes until the application reads them. If the application reads slowly or stops reading, data accumulates in the buffer. As the buffer fills up, TCP advertises a smaller receive window; if no space remains, it can advertise a zero window.

This is **flow control**. It regulates how much data the sender is allowed to transmit so the receiver's buffer does not overflow. It does not change framing and does not turn TCP into a message protocol.

Symptoms you may observe:

- The receiving application calls `recv()` infrequently, so a single read fetches a large amount of accumulated bytes.
- A full receive buffer causes the advertised window to shrink or drop to 0.
- The sender pauses sending new data until the receiver drains some of the buffer and advertises a window update.
- The receiving application takes too long to process one frame before returning to read from the socket, propagating backpressure back to the sender.

A parser should read data promptly, limit frame sizes, and avoid holding the entire stream in memory unnecessarily. If a frame is large, it can be read and processed incrementally once its length is known, rather than waiting to assemble the entire frame into one giant object.

## 9. TCP segments, PSH, and packet captures are not application framing

### Segment boundaries are not message boundaries

A TCP segment is a transport-layer transmission unit. A segment may contain part of a message, multiple messages, or data that does not align with write call boundaries. TCP reassembly ensures the application receives bytes in order, but it does not restore `send()` boundaries.

### The PSH flag is not a delimiter

The TCP header has a **PSH (Push)** flag. This flag signals pushing received data up to the application under push semantics. It does not encode message length, does not mark the boundary of a `send()` call, and cannot replace framing. Applications must not rely on PSH to separate messages.

### Offloads can make captures look different from the wire

Network cards and operating systems can use offload mechanisms:

- **TSO (TCP Segmentation Offload):** the host hands a large block of data to the NIC, and the NIC splits it into appropriately sized segments during transmission.
- **GSO (Generic Segmentation Offload):** the kernel defers splitting data into small segments until a later point in the transmit path.
- **GRO (Generic Receive Offload):** the kernel may merge received packets into larger blocks for more efficient processing.
- **LRO (Large Receive Offload):** a receive packet coalescing mechanism in certain devices/drivers.

Because captures can be taken before or after the offload point, Wireshark/tcpdump on an endpoint sometimes displays unusually large packets or segment boundaries that differ from what actually travels on the wire. This does not change the byte stream delivered to the application.

If you need to inspect exact packets on the wire, capture at an independent network point such as a switch mirror/TAP or check offload settings in a lab. When investigating application framing, prioritize comparing the reassembled byte stream with application data rather than inferring message boundaries from packet sizes.

## 10. Nagle, delayed ACK, and packetization

Nagle's algorithm on the sender side can hold small writes while unacknowledged data is still outstanding, then coalesce them into a larger segment. Delayed ACK on the receiver side can briefly delay acknowledgments to acknowledge multiple segments together or piggyback an ACK.

These two mechanisms affect segment timing and sizes, but they do not alter TCP stream semantics. Enabling `TCP_NODELAY` disables Nagle on the local socket to reduce latency for small data; it does not guarantee that one `send()` corresponds to one segment or one `recv()` at the peer.

Applications should design framing independently of packetization. If a protocol requires fast responses for small messages, measure actual latency, batch data sensibly, and only change Nagle settings with supporting evidence.

## 11. Diagnosing framing bugs in applications

When an application reports missing bytes, concatenated messages, or a parser failing to read frames, inspect in sequence:

1. **Identify the framing:** does the protocol use fixed length, length-prefix, delimiter, or EOF? Verify both endpoints use the same format.
2. **Check byte order and header:** if there is a length field, verify field width, big-endian/little-endian order, and byte units.
3. **Check for partial reads:** look for code assuming `recv(n)` returns all `n` bytes in one call.
4. **Check for coalescing:** look for code assuming each `recv()` contains only one message.
5. **Retain leftover bytes:** verify the parser does not drop bytes following the first frame in the same buffer.
6. **Validate sizes:** enforce frame limits and check for negative, invalid, or oversized lengths before allocating memory.
7. **Handle mid-frame EOF:** distinguish a clean close at a frame boundary from the peer closing mid-frame.
8. **Compare data at both ends:** compare bytes sent by the application, TCP-reassembled bytes, and bytes seen by the parser.
9. **Check offloads/capture point:** if packets appear oversized or segment boundaries look unusual, verify the capture location and TSO/GRO status.

### Useful Wireshark filters

| Display filter | Purpose |
|---|---|
| `tcp.stream == 0` | Restrict to one TCP stream; replace `0` with the target stream index |
| `tcp.len > 0` | Show segments with a TCP payload |
| `tcp.len == 0` | Show segments without a TCP payload |
| `tcp.flags.push == 1` | Find segments with the PSH flag; do not use it as a message boundary |
| `tcp.analysis.retransmission` | Find retransmissions flagged by Wireshark |
| `tcp.analysis.out_of_order` | Find segments flagged as arriving out of order |

Select a packet and use **Follow TCP Stream** to inspect the reassembled byte stream in order. Use raw/hex display mode to inspect application headers, length fields, and delimiters. Follow TCP Stream helps inspect continuous content, while the packet list remains necessary to analyze retransmissions, segment loss, and offloads.

## 12. Practical example: two frames coalesced in a single read

Suppose a protocol sends each message in the format `[4-byte length][payload]`. The client sends two messages:

```text
Frame 1: 00 00 00 03  43 41 54   -> "CAT"
Frame 2: 00 00 00 03  44 4F 47   -> "DOG"
```

The server calls `recv(1024)` and receives 14 bytes containing both frames. If the code treats all 14 bytes as a single payload, it passes both headers and both messages into business logic as malformed data. A proper parser must:

1. Read the first 4 bytes, decoding length 3.
2. Extract the 3-byte payload `CAT` and emit one frame.
3. Keep the remaining 7 bytes in the buffer.
4. Read the next 4 bytes, decoding length 3.
5. Extract the payload `DOG` and emit the second frame.

Conversely, if TCP splits the 14 bytes across multiple `recv()` calls, the parser must keep the incomplete header or payload in the buffer until more bytes arrive. The same parser must handle both situations without knowing how packetization occurred.

## 13. Common misconceptions

- **"One `send()` produces exactly one segment."** False. TCP may split, coalesce, or transmit data differently depending on conditions.
- **"One `recv()` returns exactly one message."** False. It can return a partial message or multiple coalesced messages.
- **"`recv(1024)` always waits for 1024 bytes."** False. It accepts up to the requested number of bytes; a loop is needed if the protocol requires reading completely.
- **"A TCP segment boundary is an application message boundary."** False. TCP only preserves bytes and order.
- **"The PSH flag marks the end of a message."** False. PSH is not a framing mechanism.
- **"`sendall()` proves the peer received the data."** False. It only loops sending until all data is accepted by the local socket or an error occurs.
- **"Coalesced data means TCP lost the boundaries."** Not quite. TCP never provided write boundaries in the first place; the application must define framing from the start.
- **"A host packet capture always shows the exact segments on the wire."** Not necessarily. TSO/GSO/GRO/LRO can make observed packet boundaries differ from the wire.
- **"EOF mid-payload is a complete message."** No. If framing requires more bytes when the peer closes, the frame is truncated.

## 14. Practice exercises

1. **Split one send across multiple reads:** send a large payload using `sendall()`, and have the receiver intentionally call `recv(7)` in a loop. Record the number of reads and concatenate the chunks to verify the final bytes match the original payload.
2. **Coalesce multiple sends:** have the sender call `sendall()` multiple times with short strings. Have the receiver read into a large buffer and print the data on each read. Observe whether any read contains bytes from multiple sends; results depend on timing and must not be assumed beforehand.
3. **Implement length-prefix framing:** use the 4-byte length example to send multiple frames over one connection. Test various small and large read sizes; the parser must always return the exact frames.
4. **Test mid-frame EOF:** have the sender transmit a header declaring 100 bytes, send only 40 payload bytes, and half-close. The receiver must detect an incomplete frame.
5. **Test delimiters and leftover bytes:** send two lines in a single write. The receiver reads one line and keeps the rest in the buffer for the next call.
6. **Observe packetization:** use Wireshark Follow TCP Stream and the packet list to compare the reassembled byte stream against segment boundaries. If offloads are enabled, compare an endpoint capture with a mirror/TAP capture in a lab.

Run experiments only on machines and networks you control. When recording results, note the chosen framing, original payload, received byte sequence, number of reads, and how the parser handled leftover bytes.

## 15. Mastery check

Before moving on to the next TCP stream topic, answer these yourself:

- [ ] Which property of the byte stream does TCP preserve, and which boundaries does it not preserve?
- [ ] Why can a single `recv(n)` call return fewer than `n` bytes?
- [ ] How do multiple sends become coalesced into a single read?
- [ ] Why is application-layer framing necessary?
- [ ] What are the pros and cons of the four common framing approaches?
- [ ] How do you read a length header and payload accurately using a loop?
- [ ] Why must a parser retain leftover bytes when one read contains multiple frames?
- [ ] How should mid-frame EOF be handled?
- [ ] How does a full receive buffer affect flow control?
- [ ] Why cannot PSH and TCP segment boundaries replace message framing?
- [ ] How can TSO/GSO/GRO/LRO cause a packet capture to look different from the wire?
- [ ] How do you use Follow TCP Stream to cross-check the byte stream against a parser?

You have mastered this topic when you can build a TCP parser that handles both partial reads and multiple frames in one read, and explain why packetization does not determine application message boundaries.

## Key terms to remember

| Term | Meaning |
|---|---|
| TCP byte stream | The continuous, ordered stream of bytes TCP delivers to an application |
| Coalescing | Multiple writes or chunks being read together in a single receive call |
| Splitting | Data from a single write being returned across multiple read calls |
| Framing | Application-layer rules defining message boundaries |
| Partial read | A read returning fewer bytes than the application needs for a frame |
| Length-prefix | Framing method that places a length field before the payload |
| Delimiter | A byte sequence marking the end of a message |
| Receive buffer | Kernel buffer holding received bytes before the application reads them |
| PSH | TCP flag related to pushing data up to the application, not a delimiter |
| TSO / GSO | Offload mechanisms that defer or offload TCP segmentation to the NIC/kernel |
| GRO / LRO | Receive packet coalescing mechanisms to reduce processing overhead |
| Follow TCP Stream | Wireshark feature that reassembles and displays a connection's byte stream |
