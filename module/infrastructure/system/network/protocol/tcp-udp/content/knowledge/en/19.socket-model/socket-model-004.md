# send, recv, sendto, and recvfrom

The Socket API provides calls for applications to send and receive data over TCP or UDP. Four common functions are `send()`, `recv()`, `sendto()`, and `recvfrom()`. They have similar names, but how they are used depends on the socket type: TCP is a byte stream so one send or receive does not correspond to one message; UDP is datagram-based so each send creates one datagram and each receive fetches at most one datagram.

Understanding these calls properly helps avoid common bugs such as assuming `send()` transmitted all data, treating a single `recv()` as a complete message, confusing an empty UDP datagram with TCP EOF, or losing the tail of a datagram due to an undersized receive buffer.

After this lesson, you will be able to:

- Distinguish `send()`/`recv()` from `sendto()`/`recvfrom()`.
- Explain the differences between a TCP stream and a UDP datagram when invoking the Socket API.
- Handle partial sends and partial receives on TCP.
- Recognize TCP EOF and distinguish it from a UDP datagram with an empty payload.
- Send/receive UDP along with peer addresses using `sendto()` and `recvfrom()`.
- Detect truncation risk when the UDP receive buffer is smaller than the datagram.
- Safely handle blocking and non-blocking sockets.
- Write basic Python examples and diagnose errors with OS tools.

## 1. The Four Calls and How to Choose

| Function | Data direction | Peer address | Common usage |
|---|---|---|---|
| `send()` | Send | Socket already has a peer or called `connect()` | Connected TCP; connected UDP socket |
| `recv()` | Receive | Socket already has a peer or called `connect()` | Connected TCP; connected UDP socket |
| `sendto()` | Send | Destination address passed in the call | Unconnected UDP |
| `recvfrom()` | Receive | Returns source address along with data | Unconnected UDP server/client |

In the POSIX Socket API, `send()` and `recv()` are typically used with connected sockets. For TCP, the connection is established via `connect()` on the client or `accept()` on the server. For UDP, an application can call `sendto()`/`recvfrom()` without establishing a connection; it can also call `connect()` on a UDP socket to bind a default peer and then use `send()`/`recv()`.

Calling `connect()` on UDP does not perform a TCP three-way handshake. It simply configures a default peer for the socket, letting the OS filter datagrams by peer and enabling I/O calls without passing the address every time.

## 2. send(): Sending Bytes Over a Socket with a Peer

`send()` takes a byte buffer and returns the number of bytes accepted by the call for sending. The return value is an integer and may be smaller than the requested buffer length.

For TCP, this is crucial: TCP is a byte stream. If an application calls `send(data)` with 10,000 bytes, the function might return only 4,096. The application must continue sending the remaining portion. Even if `send()` returns all 10,000 bytes, that only indicates the data was accepted at the socket/kernel layer per API semantics; it does not prove the peer received or processed the data.

With a connected UDP socket, `send()` transmits a single datagram to the default peer. Datagram boundaries are preserved; if sending fails, the API usually reports an error rather than sending part of the datagram like part of a stream. Datagram size remains subject to UDP/IP and path limits.

### 2.1. TCP send Can Send Partially

Python example sending the entire byte stream using a loop:

```python
def send_all(sock, data: bytes) -> None:
    view = memoryview(data)
    while view:
        sent = sock.send(view)
        if sent == 0:
            raise ConnectionError("socket closed while sending")
        view = view[sent:]
```

`memoryview` slices the remaining portion without allocating a new copy of the entire buffer on each iteration. With a blocking socket, `send()` may wait until writing is possible; with a non-blocking socket, it may send partially or raise `BlockingIOError` when it cannot currently write more.

Python provides `sendall()` to loop sending until all data is accepted or an error occurs:

```python
sock.sendall(b"request payload")
```

If `sendall()` raises an exception, the application does not receive the exact byte count sent before the error occurred. For requests with business side effects, do not assume retrying the entire request is safe; the peer may have received and processed part or all of the data.

### 2.2. UDP sendto Sends One Datagram

With unconnected UDP, `sendto()` takes both the data and the destination address:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
destination = ("198.51.100.20", 9000)

sent = sock.sendto(b"sensor=24.5", destination)
print("bytes accepted:", sent)
```

One `sendto()` call corresponds to one UDP datagram. An application must not send remaining bytes as a subsequent datagram thinking `sendto()` behaves like TCP `send()`. When a datagram cannot be sent, the API typically raises an error such as `OSError`; exceeding size limits can cause a "message too long" error or OS equivalent.

Empty datagrams are also valid. Calling `sendto(b"", destination)` creates a datagram with a 0-byte payload; the receiver can receive that datagram.

## 3. recv(): Receiving Data from a Socket

`recv(bufsize)` reads up to `bufsize` bytes from the socket and returns bytes. Returning fewer bytes than requested is not an error.

For TCP, `recv()` returns whatever bytes are currently available, up to `bufsize`. A single call may receive:

- Part of an application message.
- Exactly one message if data happens to arrive conveniently.
- Multiple messages concatenated together in the byte stream.

TCP does not preserve boundaries between application `send()` calls. Therefore, the application needs its own framing such as a length prefix, delimiter, or fixed-size frames.

For TCP, `recv()` returns `b""` when the peer has performed an orderly close of its sending direction and no bytes remain to read (EOF). If only part of a message was received before EOF, the application must treat it as an incomplete message according to protocol framing.

### 3.1. Reading a Complete TCP Frame

If the protocol specifies fixed-length frames, the application can loop until enough bytes arrive:

```python
def recv_exact(sock, size: int) -> bytes:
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

This function only illustrates known-length framing. Real applications need an overall deadline, frame size limits, exception handling, and a socket-closing policy when a frame is incomplete.

### 3.2. recv on a Connected UDP Socket

A UDP socket can be `connect()`ed to a default peer and then use `send()` and `recv()`:

```python
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.connect(("198.51.100.20", 9000))

sock.send(b"ping")
reply = sock.recv(2048)
```

In this case, each `recv()` receives at most one datagram from the matching peer. If the datagram has an empty payload, the result is also `b""`. This is a key difference from TCP: `b""` on a TCP stream denotes EOF, whereas `b""` on UDP can be a valid 0-byte datagram.

## 4. recvfrom(): Receiving Data and Source Address

`recvfrom(bufsize)` is typically used with unconnected UDP sockets. The function returns a pair `(data, address)`:

- `data`: payload of the received datagram, up to `bufsize` bytes.
- `address`: peer address that sent the datagram, usually containing IP and port for IPv4.

Minimal UDP server example:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

while True:
    data, peer = sock.recvfrom(4096)
    print("from", peer, "payload length", len(data))
    sock.sendto(b"ack", peer)
```

The server uses the address returned by `recvfrom()` to reply to the right peer. UDP does not establish a separate connection per client; the same socket can receive datagrams from multiple source addresses.

If the server receives an empty payload, `data == b""` while `peer` still holds the source address. This is an empty datagram, not EOF. Do not use `if not data: break` in a UDP receive loop unless the application protocol explicitly defines an empty datagram as a termination signal.

## 5. An Undersized recvfrom Buffer Can Truncate Datagrams

With UDP, one receive retrieves at most one datagram. If the datagram payload is longer than the buffer supplied by the application, the excess portion may be truncated and will not be returned by a subsequent `recvfrom()` call as a second datagram.

For example, the sender transmits a 1,400-byte payload, but the receiver calls:

```python
data, peer = sock.recvfrom(512)
```

The application receives at most 512 bytes. The remainder of the datagram cannot be retrieved by calling `recvfrom()` again. The fix is to choose a buffer large enough for the maximum protocol datagram, or use an API that can explicitly report truncation such as `recvmsg()` with the `MSG_TRUNC` flag on supported platforms.

Example checking truncation with `recvmsg()` on Python/POSIX:

```python
data, ancillary, flags, peer = sock.recvmsg(4096)
if flags & socket.MSG_TRUNC:
    raise ValueError("UDP datagram was truncated")
```

Details of `MSG_TRUNC` and how APIs report actual length may vary between operating systems. Do not assume every platform has identical semantics if the application requires portability.

## 6. sendto(): Sending a Datagram to a Specific Address

`sendto(data, address)` sends data to the destination address passed in the call. This is a common pattern for a UDP client or server sending to multiple peers:

```python
sock.sendto(b"hello", ("203.0.113.10", 9000))
sock.sendto(b"status", ("203.0.113.11", 9000))
```

Each call sends an independent datagram. Two `sendto()` calls are not merged into one datagram at the UDP layer, even though IP may fragment a single datagram if its size exceeds path limits. The receiver receives two separate datagrams if both arrive successfully.

UDP does not guarantee datagrams arrive, arrive in order, or arrive only once. The return value of `sendto()` usually indicates the payload byte count accepted by the OS for that send; it is not an ACK from the peer and does not prove the destination application read the data.

### 6.1. sendto and Source Address

An application can bind the socket to a local address/port before sending to choose a suitable source port or interface. If unbound, the operating system usually selects a source address and ephemeral port automatically when sending.

The address passed to `sendto()` must match the socket's address family. For instance, an `AF_INET` socket uses an IPv4 address; an `AF_INET6` socket uses an IPv6 address in the API's format. Passing a mismatched structure or family can cause an error.

## 7. Comparing TCP and UDP Behavior

| Property | TCP `send()` / `recv()` | UDP `sendto()` / `recvfrom()` |
|---|---|---|
| Data model | Byte stream | Datagram/message |
| Send boundaries | Not preserved | Preserved per datagram |
| Byte count returned | `send()` can send partially; `recv()` can receive partially | `sendto()` sends one datagram; `recvfrom()` receives at most one datagram |
| Ordering | TCP delivers bytes in order | Datagram ordering not guaranteed |
| Data loss | TCP retransmits unacknowledged bytes | UDP does not auto-retransmit |
| Peer address | Attached to established connection | `sendto()` passes destination; `recvfrom()` returns source |
| Empty receive result | `b""` signals EOF | `b""` can be a valid empty datagram |
| Undersized buffer | `recv()` reads available bytes; remainder stays in stream | Excess datagram bytes may be truncated and lost |

Both socket types can use `send()`/`recv()` if the UDP socket has called `connect()`. The important difference remains the transport semantics: TCP stream versus UDP datagram.

## 8. TCP Client and Server Example

A TCP client uses `connect()` to establish a connection and then sends/receives a byte stream:

```python
import socket

with socket.create_connection(("198.51.100.20", 9000), timeout=3) as sock:
    sock.sendall(b"PING\n")
    response = sock.recv(1024)
    if response == b"":
        raise ConnectionError("server closed the connection")
    print(response)
```

A TCP server uses `listen()` and `accept()`. Each client gets a separate connected socket:

```python
import socket

listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("0.0.0.0", 9000))
listener.listen()

while True:
    conn, peer = listener.accept()
    with conn:
        data = conn.recv(1024)
        if data:
            conn.sendall(b"received: " + data)
```

This server example reads only once, making it suitable for illustrating the API rather than a complete framing server. In production applications, loop reads per the protocol, bound message sizes, handle concurrent clients, and enforce deadlines.

## 9. UDP Client and Server Example

A UDP client can send datagrams using `sendto()` without calling `connect()`:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(2.0)
    sock.sendto(b"PING", ("198.51.100.20", 9000))
    reply, peer = sock.recvfrom(2048)
    print("reply from", peer, reply)
```

A UDP server receives a datagram and learns the source address:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind(("0.0.0.0", 9000))
    while True:
        data, peer = sock.recvfrom(2048)
        if data == b"":
            # Valid empty datagram; handle per application protocol.
            print("empty datagram from", peer)
            continue
        print("received", len(data), "bytes from", peer)
        sock.sendto(b"ACK", peer)
```

In this example, the string `ACK` is merely an application payload sent by the server; it is not a transport-layer UDP ACK. If the application needs reliable acknowledgment, it must define sequence numbers, timeouts, retries, and duplicate handling.

## 10. Blocking and Non-Blocking Sockets

A blocking socket usually makes the call wait until data is available, sending/receiving can proceed, or an error/timeout occurs. A non-blocking socket returns control immediately if the operation cannot yet complete; Python usually raises `BlockingIOError` when waiting is required.

With TCP:

- Non-blocking `send()` may accept part of the data.
- If the send buffer is full, the application waits for a writable event and continues with the rest.
- `recv()` may return currently available data or indicate waiting is needed if no bytes are present.
- When the peer closes orderly and the stream is drained, `recv()` returns `b""`.

With UDP:

- `sendto()` may indicate waiting is needed if the socket/kernel temporarily cannot send.
- `recvfrom()` returns one datagram if present; if no datagram is waiting on a non-blocking socket, it indicates waiting is needed.
- An empty datagram is still a valid datagram and can be returned immediately.

In event-driven applications, `selectors`, `select`, `poll`, or `epoll` help wait for socket readiness. "Writable" does not mean the peer received data; it only indicates the socket can locally accept more data in its current state.

## 11. Timeouts and Common Errors

Common error scenarios to distinguish:

| Scenario | TCP | UDP |
|---|---|---|
| Peer closes orderly | `recv()` returns `b""` once all bytes are read | No peer EOF concept for datagram sockets |
| No data currently on non-blocking socket | `BlockingIOError` | `BlockingIOError` |
| Blocking socket timeout | `socket.timeout` in Python | `socket.timeout` in Python |
| Invalid address/port | Connect/send error depending on state | `sendto()` may report address or route error |
| Receive buffer too small | Remainder of stream can be read in subsequent calls | Datagram may be truncated; excess does not become the next datagram |
| Sending oversized data | Stream is split into segments by TCP/IP | UDP datagram may exceed limits and be rejected or fragmented at IP |

Do not catch a broad exception and conclude "the network is down." Inspect the socket type, errno/exception, connection state, and point of failure.

## 12. Diagnosing with Wireshark and tcpdump

Wireshark helps observe TCP streams and UDP datagrams. Useful display filters:

```text
tcp.stream == 0
tcp.len > 0
tcp.analysis.retransmission
udp.port == 9000
udp.length > 8
```

When analyzing TCP:

- Compare the payload length of each segment against the byte count the application requested to send.
- Inspect sequence/ACK numbers to see which bytes have been acknowledged.
- Look for retransmissions, zero windows, or resets.
- Do not infer that one packet corresponds to one `send()` or `recv()`.

When analyzing UDP:

- Each UDP packet corresponds to one datagram at the UDP layer.
- Inspect UDP Length and payload length.
- Check source address/port to identify the peer returned by `recvfrom()`.
- Look for datagrams larger than the expected application buffer or IP fragmentation.
- If the payload includes sequence numbers, compare sequences between sender and receiver to find gaps, duplicates, or reordering.

On Linux, traffic can be captured with:

```bash
# TCP to example service
sudo tcpdump -nn -i any 'tcp port 9000' -s 0 -w socket-tcp.pcap

# UDP to example service
sudo tcpdump -nn -i any 'udp port 9000' -s 0 -w socket-udp.pcap
```

A capture shows packets appearing at the capture point; it does not prove the application called `recv()` or processed the payload. Cross-reference packet captures with application logs, byte counts returned by APIs, and socket states.

## 13. Checklist for Choosing the Right API

Before writing socket code, answer these questions:

1. **What is the transport?** If a reliable, ordered byte stream is needed, use TCP; if independent datagrams with custom loss/order handling are needed, consider UDP.
2. **Is the socket connected?** TCP usually uses `send()`/`recv()` after connect/accept; unconnected UDP usually uses `sendto()`/`recvfrom()`.
3. **Does data have message boundaries?** TCP requires framing; UDP preserves datagram boundaries.
4. **Can partial sends/receives occur?** TCP must handle partial I/O; UDP must handle whole datagrams and truncation.
5. **Where is the peer address needed?** UDP servers usually get the peer from `recvfrom()` and reply via `sendto()`.
6. **What does empty data mean?** `b""` on TCP is EOF; `b""` on UDP can be an empty datagram.
7. **Is the socket blocking or non-blocking?** Build an I/O loop and handle `BlockingIOError` properly.
8. **Are deadlines and limits enforced?** Set timeouts, bound frame/datagram sizes, and handle retries safely.

## 14. Common Misconceptions

- **"send() always sends the entire buffer."** TCP `send()` can return fewer bytes than requested; the remainder must still be sent.
- **"recv(1024) always returns exactly 1024 bytes."** TCP `recv()` returns up to 1024 bytes, possibly fewer.
- **"One send corresponds to one recv."** TCP does not preserve message boundaries; applications must implement framing.
- **"send() returning success means the peer processed it."** It is not an acknowledgment from the peer application.
- **"sendto() is like TCP send just with an added address."** With UDP, each `sendto()` creates a distinct datagram.
- **"recvfrom() can fetch the rest of a datagram on the next call."** A truncated datagram does not continue like a byte stream.
- **"recv() returning b"" always means the peer closed."** True for a TCP stream; UDP can send empty-payload datagrams.
- **"UDP connect() performs a handshake."** UDP connect only attaches a default peer at the socket and creates no TCP-like connection.
- **"A UDP server needs to accept() each client."** UDP usually receives multiple peers on one socket and gets addresses via `recvfrom()`.
- **"Writable means the peer received the data."** It only reflects local write capability at the time of check.

## 15. Key Takeaways

`send()` and `recv()` are typically used with sockets that already have a peer; `sendto()` and `recvfrom()` are typically used for unconnected UDP, where the destination address is passed when sending and the source address is returned when receiving. TCP is a byte stream, so send/recv can process partially and applications must define their own framing. UDP preserves datagram boundaries; one sendto sends one datagram, one recvfrom receives at most one datagram, and an undersized buffer can lose excess payload.

In particular, `recv()` returning `b""` on TCP indicates EOF, whereas `recvfrom()` returning `b""` on UDP can be a valid empty datagram. Return values from send/sendto do not prove the peer received or processed the data. Choose APIs according to the transport, handle blocking/non-blocking properly, enforce size limits, and correlate packet captures with application logs when diagnosing issues.
