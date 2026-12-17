# Designing a Minimal TCP Client and Server

A TCP program needs to create a socket, establish a connection, exchange data, and close the connection properly. On the server side, the application creates a socket, binds it to an address/port, listens, and accepts incoming connections. On the client side, the application connects to the server, then sends and receives bytes. TCP provides an ordered, reliable byte stream within the scope of a connection, but it does not preserve the boundaries of individual `send()` or `recv()` calls.

This lesson builds a small TCP echo server and client in Python. Both ends use a 4-byte length-prefixed framing protocol to know where each message ends. The example also handles cases where `recv()` returns fewer bytes than requested, enforces message size limits, sets timeouts, and handles peer connection closure.

## 1. Lifecycle of a TCP Server and Client

A minimal IPv4 TCP server typically goes through these steps:

1. Create a socket of type `SOCK_STREAM` with the `AF_INET` address family.
2. Configure necessary options, such as `SO_REUSEADDR` to make restarting the server convenient.
3. Call `bind()` to associate the socket with a local IP address and port.
4. Call `listen()` to transition the socket into the listening state.
5. Call `accept()` to accept a connection; this operation returns a dedicated connected socket for that client.
6. Use the connected socket to `recv()` and `sendall()` data.
7. Close the connected socket after the exchange is complete; the listening socket continues accepting other connections.

A TCP client is usually simpler:

1. Create a socket and call `connect()` to the server's address.
2. Send data using `sendall()`.
3. Read the response using `recv()` according to the defined framing protocol.
4. Close the socket when finished.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP server
    C->>S: connect() / TCP handshake
    S-->>C: accept() returns connected socket
    C->>S: request bytes
    S->>C: response bytes
    C->>S: close() / FIN
    S-->>C: close connection per TCP
~~~

The TCP handshake is performed by the operating system during `connect()` and `accept()`. The application does not manually craft SYN, SYN-ACK, or ACK using standard socket calls.

## 2. Distinguishing Listening Sockets and Connected Sockets

The server has two types of sockets with different roles:

| Socket | Created by | Role |
|---|---|---|
| Listening socket | `socket()`, `bind()`, `listen()` | Waits for new incoming TCP connections |
| Connected socket | Return value from `accept()` | Exchanges bytes with a specific client |

A listening socket can accept multiple connections over time. Each time `accept()` succeeds, the server receives a new socket and a peer address. The listening socket is not used to read client payloads.

On the client, the socket is created by `socket()` and connected via `connect()`. The operating system typically selects an *ephemeral port* automatically if the application does not bind a source port beforehand.

## 3. Bind Address, Port, and Backlog

The bind address determines which network interface receives connections:

| Bind address | Meaning |
|---|---|
| `127.0.0.1` | Only accepts connections from the local machine via loopback |
| `0.0.0.0` | Listens on all IPv4 interfaces |
| Specific IP address | Listens only on the interface with that address |

When learning and testing on a single machine, binding to `127.0.0.1` is a safe and easy-to-control choice. If other machines on the LAN need to connect, you can bind to the LAN address or `0.0.0.0`, while configuring appropriate firewall rules and authentication. You should not expose the server on all interfaces unintentionally.

The `listen(backlog)` parameter hints at the queue size of pending connections waiting to be accepted by the application. It is not the maximum number of concurrent clients, nor does it automatically spawn workers to handle clients. The operating system has its own limits and interpretation of the backlog.

`SO_REUSEADDR` is often useful when restarting the server during development. Exact behavior depends on the operating system; it does not mean two processes can always bind to the same address/port under every configuration.

## 4. TCP Is a Byte Stream: Why Is Framing Needed?

A single `sendall(b"HELLO")` call does not mean the receiving side will have exactly one `recv()` call returning `b"HELLO"`. TCP only guarantees byte order, not the boundaries of application send calls.

For example, the client sends twice:

~~~python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
~~~

The server may read:

- One `recv()` returning `b"HELLOWORLD"`.
- Two reads returning `b"HELLO"` and `b"WORLD"`, respectively.
- Multiple reads in smaller chunks, such as `b"HE"`, `b"LLOW"`, and `b"ORLD"`.

All of these are valid as long as the final byte sequence is preserved intact and in order. Therefore, the application protocol must define how to determine message boundaries (*message framing*).

Common framing approaches:

| Approach | Description | When appropriate |
|---|---|---|
| Delimiter | Ends with a newline or delimiter character | Line-oriented data where the delimiter can be escaped or does not appear in the payload |
| Length prefix | Header contains the payload length | Binary payloads or variable-size messages |
| Fixed length | Each message has a fixed size | Fixed-structure records |
| Self-describing format | Format with its own length/boundaries | Protocols with clear parsers and framing rules |

This lab uses a 4-byte length prefix in network byte order. The header represents the number of payload bytes as a 32-bit unsigned integer; the payload follows the header.

~~~text
+--------------------------------+-----------------------------+
| Length: 4 bytes (network order) | Payload: Length bytes       |
+--------------------------------+-----------------------------+
~~~

For example, the payload `HELLO` has a length of 5, so the frame contains a header representing the number 5 followed by 5 bytes of content. A single connection can carry multiple consecutive frames.

## 5. Reading the Exact Number of Bytes Needed

`recv(n)` can return between 1 and `n` bytes when data is available; it does not mean "read exactly n bytes." If the application needs a full header or payload, it must loop until enough data is received or EOF is detected.

The `recv_exact()` function below handles two cases:

- The peer closes the connection before sending any byte of the next part: returns `None` to indicate a clean EOF at a frame boundary.
- The peer closes the connection after sending only part of the header/payload: raises `ConnectionError` because the frame was truncated.

If 0 bytes are requested, the function returns `b""`.

## 6. Python TCP Echo Server and Client Program

The example below uses a single file `tcp_echo.py` with two modes: `server` and `client`. The server handles one client at a time sequentially to keep the example short and easy to follow. It limits each frame to 1 MiB and sets timeouts so a peer cannot hold a socket indefinitely.

~~~python
import socket
import struct
import sys

HOST = "127.0.0.1"
PORT = 9000
MAX_FRAME = 1024 * 1024  # 1 MiB


def recv_exact(sock, size):
    """Read exactly size bytes, or return None on clean EOF before any byte."""
    data = bytearray()

    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            if not data:
                return None
            raise ConnectionError("peer closed in the middle of a frame")
        data.extend(chunk)

    return bytes(data)


def send_frame(sock, payload):
    """Send one length-prefixed application message."""
    if len(payload) > MAX_FRAME:
        raise ValueError("message exceeds MAX_FRAME")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def recv_frame(sock):
    """Return one payload, or None when peer closes between frames."""
    header = recv_exact(sock, 4)
    if header is None:
        return None

    (length,) = struct.unpack("!I", header)
    if length > MAX_FRAME:
        raise ValueError("peer announced an oversized frame")

    payload = recv_exact(sock, length)
    if payload is None:
        raise ConnectionError("peer closed before sending the full payload")

    return payload


def run_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen(16)

        print(f"Listening on {HOST}:{PORT}")

        while True:
            conn, peer = listener.accept()
            print(f"Connected: {peer}")

            with conn:
                conn.settimeout(30)

                try:
                    while True:
                        request = recv_frame(conn)
                        if request is None:
                            print(f"Client closed: {peer}")
                            break

                        # Echo exactly the payload received.
                        send_frame(conn, request)

                except (OSError, ValueError) as exc:
                    print(f"Connection ended for {peer}: {exc}")


def run_client(message):
    payload = message.encode("utf-8")

    with socket.create_connection((HOST, PORT), timeout=5) as sock:
        sock.settimeout(5)
        send_frame(sock, payload)

        response = recv_frame(sock)
        if response is None:
            raise ConnectionError("server closed without a response")

        print("Server replied:", response.decode("utf-8"))


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("server", "client"):
        print('Usage: python tcp_echo.py server')
        print('   or: python tcp_echo.py client "message"')
        raise SystemExit(2)

    if sys.argv[1] == "server":
        run_server()
    else:
        message = " ".join(sys.argv[2:]) or "Xin chao TCP"
        run_client(message)


if __name__ == "__main__":
    main()
~~~

Key points in the example:

- `AF_INET` selects IPv4; `SOCK_STREAM` selects TCP.
- `bind()` binds the server to an address and port.
- `listen(16)` sets the suggested backlog.
- `accept()` returns a socket for one client.
- `struct.pack("!I", length)` encodes a 32-bit length in network byte order (big-endian).
- `sendall()` loops sending until the entire buffer is handed to the socket layer or an error occurs.
- `recv_exact()` accumulates chunks until the required number of bytes is received.
- `MAX_FRAME` prevents a peer from requesting an excessively large payload.
- `settimeout()` limits the wait time for socket operations.
- `with` blocks ensure sockets are closed when exiting scope.

## 7. Testing the Server and Client

Save the code as `tcp_echo.py`. Open two terminals in the same directory.

First terminal:

~~~bash
python tcp_echo.py server
~~~

Expected output:

~~~text
Listening on 127.0.0.1:9000
~~~

Second terminal:

~~~bash
python tcp_echo.py client "Xin chao TCP"
~~~

Expected output:

~~~text
Server replied: Xin chao TCP
~~~

The server terminal will log the peer address and when the client closes the connection. You can run the client multiple times; the server continues accepting new connections.

The example binds only to loopback, so the client must run on the same machine. To test from another machine on the LAN, change `HOST` to the appropriate LAN address or `0.0.0.0` for the listener, and connect the client to the server's LAN IP. Only open ports in the firewall when necessary and only on networks you control.

## 8. Handling EOF, Close, and Half-Close

When a peer closes its send side normally, `recv()` returns `b""`. With a length-prefixed protocol, EOF is clean only if it occurs at the boundary between two frames. If only part of a header or payload was received before EOF, the frame is truncated and the application must handle the error.

`close()` closes the socket on the application side; TCP performs the corresponding closing procedure based on connection state. One side can call `shutdown(socket.SHUT_WR)` to signal it will send no more data while continuing to receive responses. This is half-close.

Half-close is useful in protocols where the client finishes sending a request and signals EOF so the server knows the request is complete, then waits for the server to return a response. Use it only when the application protocol clearly defines the meaning of EOF; for bidirectional multi-frame protocols, a dedicated termination message can be used.

FIN is an orderly closure of one direction of the stream. RST indicates an abnormal termination or connection refusal. The application needs to distinguish EOF, timeout, and reset to decide whether to retry, log, or report an error to the user.

## 9. Timeouts and Error Handling

Network operations should not be left waiting indefinitely. A minimal client typically sets timeouts for connecting and for subsequent reads/writes.

| Situation | Common symptom | How to handle |
|---|---|---|
| Server not running or unreachable | `ConnectionRefusedError`, timeout, or routing error | Check address, port, listener, firewall, and route |
| Peer silent for too long | `socket.timeout` | Log, cancel operation, or retry within deadline |
| Peer closes mid-frame | `ConnectionError` in example | Discard incomplete frame; do not parse partial payload |
| Frame exceeds limit | `ValueError` in example | Close connection or return protocol error; do not allocate buffer of arbitrary length |
| Peer resets connection | `ConnectionResetError` | Treat as broken connection; determine whether the request may have been processed |
| Send succeeded but no response | Read timeout | Business state may be unknown; use request ID/status query for operations with side effects |

Retrying a connection does not mean every request can be resent safely. If a request creates side effects, the client needs a request ID or idempotency key to avoid duplicate execution when a response is lost after the server has already processed it.

## 10. Sequential Servers and Handling Multiple Clients

The example above processes one client at a time. While the server is waiting for client A to send data, client B may have completed the handshake but has to wait for the server to call `accept()` and read next. This is an easy-to-understand implementation for a lesson, not a model for serving high load.

Common scaling approaches:

| Model | How it works | Trade-offs |
|---|---|---|
| One thread per client | Spawn a thread to handle each accepted socket | Simple to understand, but thread count and memory grow with clients |
| Thread pool | Dispatch connections/tasks to a bounded number of workers | Better resource control; requires queue design |
| `selectors` / event loop | Monitor multiple non-blocking sockets | Efficient for many connections; state machine logic is more complex |
| Async I/O | Use `asyncio` or similar framework | Easy to compose multiple I/O operations; must adhere to async model |
| Process pool | Offload CPU-bound work to processes | Has IPC overhead; not the default solution for I/O-bound work |

For a real server, you also need connection limits, frame size limits, client authentication, TLS, rate limiting, logging, graceful shutdown, and resource monitoring. Never spawn unbounded threads for uncontrolled connections.

## 11. Designing an Application Protocol over TCP

A TCP socket only provides a byte stream. The application protocol needs to define message structure and error behavior. A 4-byte length-prefixed frame can be extended as follows:

~~~text
+-------------------+----------------+-----------------------+
| Length (4 bytes)  | Message Type   | Payload               |
+-------------------+----------------+-----------------------+
~~~

If length includes the message type, the rule must be documented explicitly. Protocol versions can add version, flags, request ID, or error code fields. Parsers should not guess structure from ambiguous content.

Decisions that must be written into the specification:

- Byte order of numeric fields.
- Maximum length for headers and payloads.
- How message type and version are represented.
- Which messages are requests, responses, events, or errors.
- How responses are matched to requests when there are concurrent requests.
- Request timeouts and connection lifetimes.
- How connections are closed normally.
- How malformed frames, missing bytes, or unsupported versions are handled.
- How authentication, encryption, and authorization work.

If multiple requests coexist on one connection, a request ID helps match responses to requests. However, the server/client must specify whether responses may arrive out of order and who is responsible for correlating them. TCP only guarantees byte order; it does not inherently understand the concept of requests.

## 12. Security and Operations

A TCP server with an open port can receive data from any peer able to reach it over the network. Minimum principles:

- Bind to loopback when serving only processes on the same machine.
- If exposed to LAN/Internet, authenticate peers and authorize operations.
- Use TLS when data requires confidentiality on the wire.
- Limit frame sizes and connection counts.
- Set timeouts and deadlines for communication steps.
- Do not trust lengths or message types sent by peers; validate before processing.
- Log errors and connection states, but avoid logging secrets or sensitive payloads.
- Implement graceful shutdown to stop accepting new connections and close in-flight connections according to policy.

`SO_REUSEADDR` is not a security option. `listen(backlog)` is also not a complete application resource limit. Limits must be enforced at the appropriate server and OS layers.

## 13. Observing the TCP Client/Server with Tools

### Linux

~~~bash
# View listening TCP sockets
ss -ltn

# View TCP connections and states
ss -tan

# View the process holding port 9000 (with sufficient privileges)
sudo ss -ltnp 'sport = :9000'

# Capture TCP packets on port 9000
sudo tcpdump -ni lo -s 0 -w tcp-echo.pcap 'tcp port 9000'
~~~

Because the example binds to `127.0.0.1`, on Linux you can capture on the loopback interface `lo`. If running on a LAN interface, substitute that interface name.

### Windows

~~~powershell
# View listening TCP ports
Get-NetTCPConnection -State Listen -LocalPort 9000

# View the process listening on port 9000
Get-NetTCPConnection -State Listen -LocalPort 9000 |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Look up the PID
Get-Process -Id <PID>
~~~

Replace `<PID>` with the returned `OwningProcess` value.

### Wireshark

Useful display filters:

~~~text
tcp.port == 9000
tcp.flags.syn == 1
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.len > 0
tcp.analysis.retransmission
~~~

Observe:

- SYN, SYN-ACK, and ACK to identify the handshake.
- Ephemeral source port and destination port 9000.
- Sequence/ACK numbers to track the byte stream.
- TCP payload and the application-layer length prefix frame.
- FIN/RST to determine how the connection terminated.
- Retransmissions, duplicate ACKs, and RTT when network issues occur.

Packet captures may show segments that differ from the boundaries of application `sendall()` calls. To understand messages, decode the length prefix at the application layer or inspect client/server logs.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming one `recv(1024)` reads a full message | Message gets truncated or coalesced with the next message | Use framing and a loop to read all required bytes |
| Not bounding the length prefix | Peer can request a huge buffer | Validate length before reading payload |
| Using `send()` and assuming everything was sent | Only part of the buffer may be sent | Use `sendall()` or a send loop |
| Not setting timeouts | Client/server may wait indefinitely | Set timeouts/deadlines as required |
| Using the listening socket to read client data | Confusing socket roles | Use the socket returned by `accept()` |
| Assuming TCP ACK means the server completed business logic | Client may conclude success prematurely | Use an application response confirming processing/commit status |
| Retrying every request on timeout | Can cause duplicate side effects | Use request IDs and idempotency |
| Binding `0.0.0.0` without controls | Server may be exposed on unintended interfaces | Choose bind address, firewall, and authentication intentionally |
| Handling all clients sequentially in a high-load server | One slow client blocks all other clients | Use a bounded worker pool or asynchronous I/O |

## 15. Checklist Before Deploying a TCP Service

- [ ] Bind address and port match the deployment environment.
- [ ] Listening socket and connected sockets are managed separately.
- [ ] Protocol has explicit framing and fixed byte order.
- [ ] Message size limits and input validation are in place.
- [ ] Reads all required bytes; handles EOF and truncated frames.
- [ ] Timeouts/deadlines are configured for connect, read, and write.
- [ ] Connection limit and concurrency policies are enforced.
- [ ] Safe retries with request ID/idempotency when side effects exist.
- [ ] TLS/authentication is configured if data or operations need protection.
- [ ] Logging, metrics, and troubleshooting runbooks exist.
- [ ] Graceful shutdown and socket cleanup are implemented.
- [ ] Tested against normal peer closure, reset, timeout, and malformed frames.

## 16. Self-Check

1. **The server calls `listen()` then `accept()`.** `accept()` returns a dedicated connected socket to exchange data with a single peer.
2. **The client calls `sendall()` twice.** The server might receive them in two reads, one combined read, or multiple small chunks; TCP does not preserve send boundaries.
3. **`recv(100)` returns 35 bytes.** This is valid behavior; if all 100 bytes are needed, the application must continue reading.
4. **The peer closes the socket in the middle of the 4-byte header.** The parser must report an incomplete frame rather than trying to decode a truncated length.
5. **The length prefix declares a 100 MiB payload, but the protocol allows only 1 MiB.** The server must reject the frame before allocating or reading an oversized payload.
6. **`sendall()` succeeds.** This does not prove the peer application has processed or committed the request; an application-layer response is required.
7. **The client times out after sending a transaction creation command.** The outcome may be indeterminate; query status using the request ID or retry with the same idempotency key.
8. **A client stops sending further data.** Timeouts and connection limits help the server reclaim resources according to policy.

A minimal TCP client/server must properly manage socket lifecycles and define framing over the byte stream. `bind()`, `listen()`, and `accept()` form the server side; `connect()`, `sendall()`, and `recv()` form the client side. Applications must handle partial reads, EOF, timeouts, message limits, and connection errors. TCP guarantees an ordered byte stream within a connection, while message boundaries, business acknowledgments, security, and retry policies remain part of application design.
