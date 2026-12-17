# One Write Does Not Correspond to One Read

TCP provides a **continuous byte stream** between two endpoints. It guarantees that bytes are delivered to the receiving application in the correct order within the connection, but it does not preserve the boundaries of individual application calls to `write()`, `send()`, or `sendall()`. Therefore, one write on the sender side can be read across multiple reads on the receiver side; conversely, multiple writes can be coalesced and appear in a single read.

This is a core characteristic of TCP, not a network bug. The application must define its own way of recognizing the end of each message (message framing). Assuming that each `send()` will produce exactly one `recv()` can cause a program to read incomplete data, merge two messages by mistake, or hang waiting for the remainder.

## 1. TCP is a byte stream, not a message transport

When an application writes data to a TCP socket, the operating system places the bytes into the socket send buffer. TCP numbers each byte with a sequence number, splits the data into segments suitable for transmission conditions, sends them over IP, and handles ACK/retransmission. On the receiving side, TCP orders the bytes sequentially, discards duplicates, and places the byte stream into the receive buffer.

The application reads from the buffer using `read()` or `recv()`. The read call returns the currently available bytes according to the API's capabilities and the buffer size; it does not know how many times the sending application called `write()`.

```mermaid
flowchart LR
    A[Sending application] -->|write A| B[Socket send buffer]
    A -->|write B| B
    B --> C[TCP: byte sequence, segmentation]
    C --> D[IP and network]
    D --> E[Receiving TCP: ordering, duplicate removal]
    E --> F[Socket receive buffer]
    F -->|read 1| G[Receiving application]
    F -->|read 2| G
```

Write calls are only boundaries in the sending process's API. Once data enters TCP, the protocol treats it as a continuous byte stream. The receiving side can observe the same sequence of bytes but cannot infer the exact positions of the original `write()` calls.

## 2. Why can one write become multiple reads?

Suppose an application sends a 10,000-byte message using a single `sendall()` call. The receiving application calls `recv(1024)`. Each `recv()` call can retrieve at most 1024 bytes, so the receiver needs multiple reads to obtain the entire message.

```text
Sender:
  sendall(10,000 bytes)

Receiver:
  recv(1024) -> 1024 bytes
  recv(1024) -> 1024 bytes
  recv(1024) -> 1024 bytes
  ...
  recv(1024) -> remaining bytes
```

Even if the receive buffer is larger than 10,000 bytes, a single `recv()` is still not a promise that all 10,000 bytes will be returned. It can return fewer bytes because not all data has arrived yet, the socket was woken up when part of the data became ready, or the API has specific rules for blocking/non-blocking modes.

In a blocking TCP socket, `recv(n)` typically waits until at least one byte is available, the peer closes the connection, or an error occurs; by default it does not wait for all `n` bytes. In non-blocking mode, if no data is available yet, the call can return a temporary error such as `EWOULDBLOCK`/`EAGAIN` (depending on the API and operating system). The application must continue reading when the socket becomes ready.

## 3. Why can multiple writes become one read?

Suppose a sender calls `send()` three times with three short pieces of data. TCP can place consecutive bytes into the same stream, and a receiver calling `recv()` with a sufficiently large buffer can receive all of them in a single read.

```text
Sender:                         Receiver:
send(b"HELLO")                  recv(1024)
send(b"WORLD")       ------>    -> b"HELLOWORLD!"
send(b"!")
```

The receiver might also receive `b"HELLO"` on the first read and `b"WORLD!"` on the next read. Both outcomes are valid. Read boundaries depend on data arrival timing, buffering, how the scheduler wakes the process, and buffer size—not on a one-to-one mapping with the number of send calls.

| Sender writes | Valid read outcomes at receiver |
| --- | --- |
| `A` | `A` or multiple smaller chunks reassembled in order |
| `A`, then `B` | `AB`; or `A` then `B`; or `A` then `B` split across multiple reads |
| `A`, `B`, `C` | `ABC`; `A` then `BC`; `AB` then `C`; or other splits as long as byte order is preserved |

TCP does not lose byte order, but it does not guarantee message boundaries. The receiver must use the application protocol's framing rules to know where one message ends.

## 4. TCP segments also do not correspond one-to-one with writes/reads

There are three layers of boundaries to distinguish:

| Boundary | Who decides? | Preserved by TCP at the receiver? |
| --- | --- | --- |
| `write()`/`send()` call | Application and socket API | No |
| TCP segment / IP packet | TCP, IP, and path conditions | No; the receiver reassembles into a byte stream |
| `read()`/`recv()` call | Receiving application and buffer/API state | Does not correspond to writes or segments |

A large write can be split into multiple TCP segments due to MSS, MTU/PMTU, the send window, or transmission conditions. Multiple small writes can be coalesced before sending or transmitted in consecutive segments. On the receiving side, TCP orders bytes by sequence number and then delivers the data stream to the application.

Mechanisms such as Nagle's algorithm, delayed ACK, TCP segmentation offload (TSO/GSO), and receive coalescing can affect when or how packets appear in a capture. They do not change TCP's guarantee that the application receives an ordered byte stream without message boundaries.

## 5. Illustrating the bug when assuming one send equals one recv

The following code is error-prone:

```python
# Unsafe approach
message = client.recv(1024)
process_message(message)
```

If the actual message is 2,000 bytes long, `recv(1024)` can only return the first 1024 bytes. The application processes an incomplete chunk of data as if it were a complete message. If the sender sends two short messages back to back, a single `recv()` can also return both messages concatenated together; the application might then mistakenly process them as one message.

Another bug example is looping `recv()` until a fixed buffer is filled, when the protocol does not specify that messages have that length. The receiver can hang forever because the sender has finished sending a shorter message while keeping the connection open.

The solution is to define framing at the application layer before reading. The receiver needs to know how many bytes it is waiting for, what terminator to look for, or what condition determines that a message is complete.

## 6. Message framing approaches

There are several common patterns. Choose one that fits your data format, extensibility, and compatibility requirements.

### 6.1. Fixed length

Every message has the same size—for example, a binary record that is always 64 bytes long. The receiver reads exactly 64 bytes per message.

**Pros:** simple, easy to parse, and no delimiter needed.

**Cons:** wasteful if the content is short; difficult to evolve when the record structure changes.

### 6.2. Delimiter

A message ends with a special character or byte sequence, such as newline `\n` in text protocols. The receiver accumulates bytes until it sees the delimiter.

**Pros:** human-readable and convenient for line-based text protocols.

**Cons:** must specify escaping if the content can contain the delimiter; large messages require an accumulation buffer and size limits.

### 6.3. Length prefix

Each message begins with a fixed-length header containing the byte count of the following payload. For example, the first 4 bytes are an unsigned 32-bit integer in network byte order, followed by that exact number of payload bytes.

**Pros:** supports arbitrary binary payloads, and the receiver knows exactly how many bytes to read.

**Cons:** both sides must agree on header size, byte order, and payload limits; the receiver must validate the length before allocating a buffer.

### 6.4. Closing the connection to signal completion

An application can use EOF (the peer closing its send direction) to mark the end of data. This suits a single one-shot data stream, such as sending a file and then closing the send direction. It is not suitable when multiple independent messages are needed on the same long-lived connection.

| Framing method | Best suited for | What needs to be controlled |
| --- | --- | --- |
| Fixed length | Fixed-structure records | Versioning and record size |
| Delimiter | Line-based text | Escaping, encoding, and maximum size |
| Length prefix | Binary payloads or variable-length messages | Byte order, header length, payload limits |
| EOF | A one-shot data stream | Distinguishing half-close from full close |

## 7. Reading the exact number of bytes with the socket API

When you already know you need to receive exactly `n` bytes, the application should loop `recv()` until enough bytes arrive. Python example:

```python
def recv_exact(sock, size):
    """Read exactly size bytes; raise an error if the peer closes early."""
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            raise EOFError("Peer closed before the expected bytes arrived")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
```

This function assumes the socket is in blocking mode and has an appropriate timeout configured if the application needs to bound wait time. With non-blocking sockets or an event loop, you must handle the not-ready state and resume when the socket becomes readable.

To send all bytes, Python provides `sendall()`:

```python
sock.sendall(payload)
```

`sendall()` loops sending until the entire payload is accepted by the socket API or an exception occurs. It does not prove that the peer has received or processed the data; that confirmation requires TCP ACKs or application-layer responses depending on what you need to verify.

## 8. Length-prefix framing example

The following example uses a 4-byte header representing the payload length as an unsigned integer in network byte order (`!I`). The receiver reads the full header, decodes the length, validates the limit, and then reads the full payload.

```python
import struct

MAX_MESSAGE_SIZE = 1_000_000

def send_message(sock, payload):
    if len(payload) > MAX_MESSAGE_SIZE:
        raise ValueError("Message is too large")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)

def recv_exact(sock, size):
    chunks = []
    remaining = size

    while remaining:
        chunk = sock.recv(remaining)
        if not chunk:
            raise EOFError("Connection closed in the middle of a message")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)

def recv_message(sock):
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_MESSAGE_SIZE:
        raise ValueError("Peer announced an oversized message")

    return recv_exact(sock, length)
```

A single `send_message()` call can be handled by the receiver across multiple `recv()` calls inside `recv_exact()`. Conversely, if the sender calls `send_message()` multiple times in a row, the receiver can read the headers and payloads of multiple messages in a single socket-level `recv()`; the framing functions still separate them according to the length prefix.

In production systems, you must agree on how to handle zero-length messages, total memory limits, timeouts, mid-stream errors, and protocol versions. Never allocate a buffer based on an unvalidated length sent by the peer, as that can lead to excessive memory consumption.

## 9. Delimiter framing example

For line-based text protocols, a newline can mark the end of a message. The receiver must accumulate data because a single `recv()` might return only half a line or multiple lines at once.

```python
def iter_lines(sock, max_buffer=65536):
    buffer = bytearray()

    while True:
        chunk = sock.recv(4096)
        if not chunk:
            if buffer:
                raise EOFError("Peer closed with an incomplete final line")
            return

        buffer.extend(chunk)
        while True:
            newline = buffer.find(b"\n")
            if newline < 0:
                break
            if newline > max_buffer:
                raise ValueError("Line exceeds maximum allowed size")

            line = bytes(buffer[:newline])
            del buffer[:newline + 1]
            yield line

        if len(buffer) > max_buffer:
            raise ValueError("Line exceeds maximum allowed size")
```

This example illustrates splitting multiple lines from a byte stream. A real-world protocol must specify encoding, `\r\n` handling, escaping, a final line without a newline, and length limits. For arbitrary binary data, a length prefix is usually easier to control than a simple delimiter.

## 10. Partial writes must also be handled

The sending direction can also fail to write all data in a single call. With APIs such as `send()` on a non-blocking socket or low-level system calls, the return value can be smaller than the requested number of bytes. The application must continue sending the remaining portion when the socket is ready.

Pseudocode for a send loop:

```text
offset = 0
while offset < payload_length:
    n = send(socket, payload[offset:])
    if n > 0:
        offset += n
    else if socket_would_block:
        wait_until_writable(socket)
    else:
        handle_error()
```

With Python blocking sockets, `sendall()` is usually the simplest choice to send the entire buffer or receive an exception. With non-blocking I/O, an event loop, or async libraries, you must track the offset and resume writing when the socket becomes writable. Whether sending partially or all at once, TCP still only transfers a byte stream; it does not create message boundaries.

## 11. Observing writes/reads and segments in packet captures

A packet capture shows TCP segments, sequence numbers, ACKs, and payload lengths. It does not directly tell you how many times the application called `write()` or `recv()`.

Wireshark can help follow a stream:

```text
# Select a TCP stream
tcp.stream eq 0

# Show only segments with payload
tcp.len > 0
```

In Wireshark, choose **Follow → TCP Stream** to view the byte stream reassembled in order. This window is useful for inspecting application content, but it does not recover the boundaries of the original write/read calls.

On Linux, you can capture traffic and inspect sockets:

```bash
# Capture TCP traffic on a test port
sudo tcpdump -nn -i any 'tcp port 9000' -w stream.pcap

# View TCP sockets and owning processes
ss -tnp
```

To know exactly when the application called write/read, you need application-level logging, syscall tracing, or appropriate profiling tools. You cannot deduce the number of `send()` calls just by counting TCP segments in a capture.

## 12. Common design mistakes

| False assumption | Consequence | Fix |
| --- | --- | --- |
| One `send()` always equals one `recv()` | Incomplete reads or merged messages | Use explicit framing and an accumulating parser |
| `recv(n)` always returns `n` bytes | Processing incomplete data | Loop reading until enough bytes arrive or EOF/error occurs |
| One TCP segment equals one message | Parser depends on unstable segmentation | Do not use packet boundaries as message boundaries |
| `send()` succeeding means the peer has processed it | Reporting success prematurely | Use application-layer ACKs/responses for required confirmations |
| A peer's length prefix is always valid | Potential excessive memory allocation | Validate length and enforce size limits |
| The delimiter never appears in the payload | Parser splits messages incorrectly | Define escaping or choose length-prefix framing |

## 13. Process for designing and testing a TCP parser

1. Choose appropriate framing: fixed length, delimiter, length prefix, or EOF.
2. Write a parser that operates on a byte stream and can handle a partial header, a partial payload, or multiple messages in a single buffer.
3. Test cases where a message is split at every possible byte boundary, especially between header and payload.
4. Test multiple consecutive messages arriving in a single read.
5. Test the peer closing the connection mid-header/payload and decide whether the application should raise an error or accept EOF.
6. Enforce limits on message size, buffer size, timeouts, and the number of pending messages.
7. Test partial writes, non-blocking sockets, and slow-arriving data.
8. Use packet captures to verify byte order and retransmissions; use application logs to inspect write/read boundaries.

## 14. Key takeaways

- TCP provides an ordered byte stream and does not preserve the boundaries of individual `write()` or `send()` calls.
- One write can be read across multiple reads; multiple writes can be returned in a single read.
- TCP segments, IP packets, and read/write calls are distinct boundaries.
- `recv(n)` usually returns at most `n` currently available bytes and does not guarantee all `n`; the application needs a read loop when an exact length is required.
- The application must define message framing using fixed length, delimiters, length prefixes, or EOF.
- `sendall()` helps send the entire buffer through the socket API on Python blocking sockets, but it does not prove the peer has processed the data.
- A parser must tolerate partial headers, partial payloads, multiple coalesced messages, and slow-arriving data.
- Packet captures show segments and the byte stream, not directly how many times the application called write/read.
