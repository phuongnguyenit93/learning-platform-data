# Building a Length-Prefixed TCP Protocol with Request/Response

TCP provides a **reliable, ordered byte stream** between two endpoints. TCP does not preserve application message boundaries: one send may be read in multiple parts, and multiple sends may be coalesced into a single read. Therefore, the application must define its own framing to know where each message begins and ends.

In this hands-on lab, we build a simple request/response protocol over TCP in Python. Each frame consists of a 4-byte length header in network byte order (big-endian), followed by a UTF-8 encoded JSON payload. The server reads a complete frame, validates the request, and sends back a response frame. A client can send multiple requests over the same connection.

The goal is to understand and implement the essential parts of a real-world protocol: framing, serialization, partial I/O, size limits, EOF handling, timeouts, and error checking.

## 1. Protocol Specification

The protocol has the following frame structure:

```text
+--------------------------+-------------------------------+
| Payload length (4 bytes) | Payload (N bytes)             |
+--------------------------+-------------------------------+
```

The first four bytes are an unsigned 32-bit big-endian integer. This value specifies the number of payload bytes that follow, excluding the header itself. The payload is a UTF-8 JSON object.

Version 1 rules:

| Component | Convention |
| --- | --- |
| Transport | TCP |
| Frame header | 4-byte unsigned integer, big-endian |
| Payload encoding | UTF-8 |
| Payload format | JSON object |
| Maximum payload | 1 MiB (1,048,576 bytes) |
| Request fields | version, request_id, op, data |
| Response fields | version, request_id, ok, and result or error |
| Supported operation | echo |
| Connection | One TCP connection can carry multiple request/response frames |
| Error handling | Malformed or oversized frames are rejected; payload errors can receive an error response if the frame boundary was read completely |

Example request:

```json
{
  "version": 1,
  "request_id": "req-001",
  "op": "echo",
  "data": {
    "message": "Hello TCP",
    "count": 3
  }
}
```

Example response:

```json
{
  "version": 1,
  "request_id": "req-001",
  "ok": true,
  "result": {
    "message": "Hello TCP",
    "count": 3
  }
}
```

Request ID allows the client to match each response to its corresponding request. In this example, the server processes requests sequentially on each connection, so responses are returned in request order. A protocol supporting multiple concurrent requests on the same connection must clearly define how responses are matched, such as using request IDs and allowing out-of-order completion.

## 2. Why Is Length-Prefix Framing Needed?

Suppose a client calls send three times:

```text
send("HELLO")
send("WORLD")
send("!")
```

TCP may deliver the data to the receiver as:

```text
recv() call 1: "HE"
recv() call 2: "LLOWORLD!"
```

Or:

```text
recv() call 1: "HELLOWORLD!"
```

Both are valid. TCP guarantees byte order, not that each send corresponds to one recv.

Length-prefixing solves this by telling the receiver the exact number of bytes to read. The receiver reads the 4-byte header, decodes length N, and then reads N payload bytes. Once a complete frame has been read, the next byte belongs to the following frame.

Other common framing choices include delimiters (such as newline), fixed-length records, and self-describing formats. Length-prefixing works well for binary payloads or JSON that may contain newlines, provided the receiver checks the length limit before allocating or reading the payload.

## 3. Creating a Shared Module for Framing and JSON

Create a file named `protocol.py` with the following content. This code handles partial reads, clean EOF boundaries, frame size limits, and UTF-8 JSON.

```python
import json
import socket
import struct

MAX_FRAME_SIZE = 1024 * 1024  # 1 MiB
HEADER_SIZE = 4


class ProtocolError(Exception):
    """Frame or message does not conform to the protocol."""


def recv_exact(sock: socket.socket, size: int, *, allow_clean_eof: bool = False):
    """Read exactly size bytes; allow clean EOF only before the first byte if requested."""
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)

        if not chunk:
            if allow_clean_eof and not chunks:
                return None
            raise ProtocolError("connection closed in the middle of a frame")

        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)


def recv_frame(sock: socket.socket):
    """Return payload bytes; return None if peer closes cleanly between frames."""
    header = recv_exact(sock, HEADER_SIZE, allow_clean_eof=True)
    if header is None:
        return None

    (length,) = struct.unpack("!I", header)

    if length == 0:
        raise ProtocolError("empty frame is not allowed")
    if length > MAX_FRAME_SIZE:
        raise ProtocolError("frame exceeds maximum size")

    return recv_exact(sock, length)


def send_frame(sock: socket.socket, payload: bytes):
    """Send a complete frame; sendall handles multiple writes at the socket layer."""
    length = len(payload)

    if length == 0:
        raise ProtocolError("empty frame is not allowed")
    if length > MAX_FRAME_SIZE:
        raise ProtocolError("frame exceeds maximum size")

    header = struct.pack("!I", length)
    sock.sendall(header + payload)


def encode_json(message: dict) -> bytes:
    if not isinstance(message, dict):
        raise ProtocolError("top-level JSON value must be an object")

    try:
        payload = json.dumps(
            message,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProtocolError("message cannot be serialized as JSON") from exc

    if not payload or len(payload) > MAX_FRAME_SIZE:
        raise ProtocolError("serialized message exceeds frame size limit")

    return payload


def send_json_frame(sock: socket.socket, message: dict):
    send_frame(sock, encode_json(message))


def decode_json(payload: bytes) -> dict:
    try:
        message = json.loads(payload.decode("utf-8", errors="strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("payload is not valid UTF-8 JSON") from exc

    if not isinstance(message, dict):
        raise ProtocolError("top-level JSON value must be an object")

    return message


def recv_json_frame(sock: socket.socket):
    payload = recv_frame(sock)
    if payload is None:
        return None
    return decode_json(payload)
```

The key point in `recv_exact` is distinguishing two cases:

- EOF before the first byte of the header: the peer closed the connection cleanly between frames; this is a clean termination.
- EOF after reading part of the header or payload: the frame was truncated; this is a protocol error.

If the function always returned `None` whenever `recv()` returned empty data, the receiver could mistake a mid-frame truncation for a normal connection close and silently drop data.

The header uses Python `struct` format `!I`: `!` specifies network byte order (big-endian), and `I` specifies unsigned 32-bit integer. The length value is validated before reading the payload, avoiding accepting oversized frames.

`sendall()` attempts to send the entire buffer or raises an error. On blocking sockets, it may wait. On non-blocking sockets, `sendall` does not replace an output queue/event loop; a non-blocking application must manage partial write offsets itself.

## 4. Building the Request/Response TCP Server

The server below listens on loopback `127.0.0.1`, port `9000`. Each client is handled in a thread to keep the example easy to run. The handler keeps the connection open and reads multiple frames until the client closes or an error occurs.

Create `server.py`:

```python
import json
import socket
import socketserver

from protocol import (
    ProtocolError,
    decode_json,
    recv_frame,
    send_json_frame,
)


def make_error(request_id, code):
    return {
        "version": 1,
        "request_id": request_id,
        "ok": False,
        "error": code,
    }


def dispatch(request):
    if not isinstance(request, dict):
        return make_error(None, "invalid_request")

    request_id = request.get("request_id")
    if not isinstance(request_id, str) or not request_id or len(request_id) > 64:
        return make_error(None, "invalid_request_id")

    if request.get("version") != 1:
        return make_error(request_id, "unsupported_version")

    if request.get("op") != "echo":
        return make_error(request_id, "unknown_operation")

    return {
        "version": 1,
        "request_id": request_id,
        "ok": True,
        "result": request.get("data"),
    }


class RequestHandler(socketserver.BaseRequestHandler):
    def handle(self):
        conn = self.request
        conn.settimeout(30)

        while True:
            try:
                payload = recv_frame(conn)
            except (ProtocolError, OSError) as exc:
                print(f"{self.client_address}: frame/read error: {exc}")
                return

            if payload is None:
                print(f"{self.client_address}: peer closed cleanly")
                return

            try:
                request = decode_json(payload)
                response = dispatch(request)
            except ProtocolError:
                # Header and payload boundary were read completely,
                # so the server can return an error for this frame and read the next frame.
                response = make_error(None, "invalid_json_or_payload")

            try:
                send_json_frame(conn, response)
            except (ProtocolError, OSError) as exc:
                print(f"{self.client_address}: response error: {exc}")
                return


class ThreadedTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 64


if __name__ == "__main__":
    address = ("127.0.0.1", 9000)
    with ThreadedTCPServer(address, RequestHandler) as server:
        print(f"Listening on {address[0]}:{address[1]}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopping server")
```

The server only supports the `echo` operation. It validates `version`, `request_id`, and `op` before constructing a response. For an invalid JSON payload with a valid frame boundary, the server sends an error response and continues reading the next frame. If the length header is invalid or the frame is truncated, the server closes the connection because it can no longer trust where the next frame begins.

The server binds to `127.0.0.1` to serve only the local machine in the lab. If changed to a LAN or public address, you must add client authentication, TLS, connection/rate limits, controlled logging, and input validation policies. Thread-per-connection here is for learning purposes; production servers need worker/connection limits and resource management.

## 5. Building the Client to Send Requests and Read Responses

The client opens one TCP connection, sends two consecutive requests, and reads two responses. Reusing one connection demonstrates that a single connection can carry multiple frames.

Create `client.py`:

```python
import socket

from protocol import recv_json_frame, send_json_frame


def main():
    address = ("127.0.0.1", 9000)
    requests = [
        {
            "version": 1,
            "request_id": "req-001",
            "op": "echo",
            "data": {"message": "Hello TCP", "count": 3},
        },
        {
            "version": 1,
            "request_id": "req-002",
            "op": "echo",
            "data": ["TCP", "UDP", "socket"],
        },
    ]

    with socket.create_connection(address, timeout=5) as sock:
        sock.settimeout(5)

        for request in requests:
            send_json_frame(sock, request)

            response = recv_json_frame(sock)
            if response is None:
                raise ConnectionError("server closed before sending a response")

            if response.get("request_id") != request["request_id"]:
                raise RuntimeError("response request_id does not match")

            print(response)


if __name__ == "__main__":
    main()
```

The client checks `request_id` to prevent mismatching responses. In this sequential example, the client sends one request and waits for its corresponding response. If extended to multiple concurrent requests on the same connection, you would need a pending-request map keyed by `request_id`, per-request timeouts, and rules for handling out-of-order responses.

## 6. Running the Lab

Place `protocol.py`, `server.py`, and `client.py` in the same directory.

First terminal:

```bash
python server.py
```

Second terminal:

```bash
python client.py
```

The client output will show two responses with request IDs `req-001` and `req-002`. The server logs that the client closed the connection cleanly after finishing.

If port `9000` is already in use, choose another port and update it consistently in both `server.py` and `client.py`. On Windows, `python` may need to be replaced with `py` depending on your installation.

## 7. Testing Framing When TCP Splits Data

TCP cannot be instructed to preserve boundaries between header and payload. To test this, create a client that sends the header in two parts and the payload in multiple parts:

```python
import json
import socket
import struct
from protocol import recv_json_frame

message = {
    "version": 1,
    "request_id": "fragmented-001",
    "op": "echo",
    "data": "header and payload split across multiple sends",
}
payload = json.dumps(message, ensure_ascii=False).encode("utf-8")
header = struct.pack("!I", len(payload))

with socket.create_connection(("127.0.0.1", 9000), timeout=5) as sock:
    sock.sendall(header[:2])
    sock.sendall(header[2:] + payload[:5])
    sock.sendall(payload[5:])
    response = recv_json_frame(sock)
    print(response)
```

The client intentionally splits the header and payload across multiple sends. `recv_json_frame()` uses `recv_frame()` and `recv_exact()` to read the complete response regardless of how many bytes each `recv()` returns. The server still reads a single valid frame because it accumulates the full header and payload bytes regardless of how the sends were split.

## 8. Testing Multiple Consecutive Frames on One Connection

A TCP stream can contain multiple consecutive frames. The receiver must read the exact number of bytes for each frame and leave subsequent bytes for the next read.

```text
+----------+-------------+----------+-------------+
| Length 1 | Payload 1   | Length 2 | Payload 2   |
+----------+-------------+----------+-------------+
```

Even if the sender sends two frames via two `sendall` calls, TCP may still coalesce them into the same segment or split them across multiple segments. `recv_frame()` reads one exact frame and stops once the full payload is obtained; data for the next frame remains in the socket receive buffer or is retained by the TCP stack for the next read.

In `client.py`, the `requests` loop sending and receiving multiple times on the same socket is a simple test of this behavior.

## 9. Handling EOF and Truncated Frames

The following cases must be distinguished:

| Scenario | Expected Result |
| --- | --- |
| Peer closes before sending any header byte | `recv_frame()` returns `None`; connection ends cleanly |
| Peer sends 1–3 header bytes and closes | `ProtocolError` due to incomplete header |
| Peer sends full header but closes mid-payload | `ProtocolError` due to truncated frame |
| Peer sends length equal to 0 | `ProtocolError` per lab convention |
| Peer sends length greater than 1 MiB | `ProtocolError`; server closes connection |
| Payload has full length but invalid JSON | Server returns error response because frame boundary is known |
| Valid JSON payload but unsupported version | Server returns `unsupported_version` |

Do not attempt to continue reading the next frame after an invalid length header. The receiver cannot know accurately how many bytes belonged to the malformed frame or where the next frame starts; closing the connection is the safe handling strategy for this simple protocol.

## 10. Testing Oversized and Truncated Frames

You can test the server from a separate client. The following example sends a header declaring an oversized payload without sending the body:

```python
import socket
import struct

with socket.create_connection(("127.0.0.1", 9000), timeout=5) as sock:
    oversized_length = 2 * 1024 * 1024
    sock.sendall(struct.pack("!I", oversized_length))
    # The server must reject the frame per the limit and close the connection.
    print(sock.recv(1))
```

To test a truncated frame, send a header declaring 100 bytes, send only a few payload bytes, and close:

```python
import socket
import struct

with socket.create_connection(("127.0.0.1", 9000), timeout=5) as sock:
    sock.sendall(struct.pack("!I", 100) + b"short")
    sock.shutdown(socket.SHUT_WR)
    print(sock.recv(1))
```

In both tests, the server closes the connection. This is intentional: an out-of-bounds length or insufficient payload leaves the stream out of sync with the expected framing.

## 11. Timeouts and Resource Limits

Timeouts prevent the server from holding a thread and socket indefinitely when a peer connects without sending a complete frame. The example server sets a 30-second socket timeout. When the timeout expires, the socket API raises a timeout exception and the handler exits.

A production server needs multiple limits:

- Maximum frame size to avoid allocating or processing oversized payloads.
- Read timeouts for header and payload; consider an overall frame deadline to prevent slowloris attacks sending one byte very slowly.
- Maximum concurrent connections and worker count.
- Request rate limits, queue depth limits, and processing time limits.
- JSON nesting depth/size limits and element count limits.
- Connection-closing policy on framing errors, timeouts, or protocol violations.

A per-`recv()` timeout does not necessarily bound the total time to read a frame. If a peer sends one byte right before each timeout, total time can stretch indefinitely. Systems need an absolute deadline based on a monotonic clock if they need to bound the total completion time of a frame.

## 12. Encryption, Authentication, and Secure Deployment

This lab example uses UTF-8 JSON over TCP loopback with no encryption and no authentication. TCP guarantees reliable, ordered byte delivery, but it does not encrypt content or verify the peer application's identity.

When deploying outside a local environment:

- Use TLS to protect data confidentiality and integrity in transit.
- Authenticate client/server using an appropriate model, such as certificates or application-layer tokens.
- Do not log sensitive payloads, credentials, or tokens.
- Keep frame limits and timeouts even when using TLS.
- Validate request schema, operation, and permissions before performing side effects.
- Do not deserialize data using mechanisms capable of executing code from untrusted input.
- Design retries/idempotency for requests with side effects; a TCP ACK does not mean the application processed or committed the request.

## 13. Observing the Protocol with Wireshark and tcpdump

Capture traffic on loopback or the appropriate interface. Linux example:

```bash
sudo tcpdump -nn -i lo 'tcp port 9000' -w tcp-framing.pcap
```

In Wireshark, display filter:

```text
tcp.port == 9000
```

Select a packet and use Follow TCP Stream to view the reassembled byte stream. Because the JSON payload follows a 4-byte binary header, the beginning of the stream shows the length bytes before the JSON content.

Key points to observe:

- TCP three-way handshake before the application sends frames.
- Length header bytes appearing before the payload.
- Multiple frames appearing consecutively in the same TCP stream.
- TCP segment boundaries do not necessarily match frame boundaries.
- FIN when the client closes the connection cleanly.
- RST or retransmissions if the connection fails or is reset.

Host-based captures may show packets affected by TSO/GSO/GRO or checksum offload. When analyzing segmentation or checksums, you need to know whether the capture was taken before or after offload, and compare with a capture from another point on the network if needed.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming one `recv()` returns the full header | Truncated header; parser reads wrong length | Use `recv_exact()` |
| Assuming one `recv()` returns the full payload | Truncated JSON or decode error | Read exact number of bytes per length |
| No length limit | Peer can request an oversized frame | Check length before reading payload |
| Using native byte order | Client/server on different architectures may misinterpret length | Use network byte order, e.g., struct format `!I` |
| Calculating length by character count | Multi-byte UTF-8 causes receiver to read too few/many bytes | Compute `len(payload)` after encoding |
| Confusing mid-header EOF with mid-payload EOF | Truncated frame treated as clean close | Allow clean EOF only before the first byte of a frame |
| Not handling malformed JSON/UTF-8 | Handler crashes or stream loses sync | Validate payload and decide whether to return error or close |
| Not checking `request_id` | Mismatched responses when adding concurrency | Use request IDs and a pending map |
| No timeout | Socket/thread held indefinitely | Timeouts/deadlines and cleanup |
| No TLS/auth when exposed to network | Data can be read/modified or requests spoofed | TLS, authentication, and authorization |

## 15. Extension Exercises

1. Replace the `echo` operation with an `add` operation that takes two numbers and returns their sum; validate data types and ranges before computing.
2. Add a new message type or version; define how the server responds to unsupported versions.
3. Send three requests back-to-back before reading responses; update the client to match responses by request ID.
4. Add an overall per-frame timeout using a monotonic clock instead of only setting a per-`recv()` timeout.
5. Write a test sending the header in multiple parts and the payload in multiple parts to verify `recv_exact()`.
6. Write a test sending two consecutive frames in a single `sendall()` call.
7. Send a UTF-8 payload containing Vietnamese characters and emoji; verify the length equals the encoded byte count.
8. Add TLS using the `ssl` library and verify certificate validation.
9. Measure concurrent connection limits and observe queues/FDs when clients open many connections.
10. Log request IDs, processing time, and protocol errors without logging sensitive payloads.

## 16. Lab Completion Criteria

- The server listens on the configured TCP address and port.
- The client establishes a connection and sends length-prefixed requests.
- The server reads complete headers and payloads even when TCP splits the data.
- The server returns responses with matching request IDs.
- A single connection supports multiple consecutive frames.
- Empty, oversized, or truncated frames are handled according to the defined rules.
- EOF between two frames is recognized as a clean close.
- Timeouts and I/O errors lead to socket cleanup.
- The learner can explain why TCP segment boundaries are not message boundaries.
- The learner uses Wireshark Follow TCP Stream to observe length headers and payloads.

## 17. Key Takeaways

- TCP is a byte stream; applications must define their own message framing.
- A 4-byte big-endian length prefix specifies the exact number of payload bytes that follow.
- Read headers and payloads in a loop because `recv()` may return fewer bytes than requested.
- Distinguish clean EOF between frames from EOF in the middle of a header or payload.
- Compute length in bytes after UTF-8 encoding, not in character count.
- Enforce frame size limits before reading the payload and apply timeouts/deadlines.
- Request IDs match responses to requests; TCP ACK is not an application acknowledgment.
- One connection can carry multiple frames; framing is independent of TCP packet boundaries.
- TLS, authentication, authorization, and validation are still required when deploying outside a lab environment.
- Use packet captures and Follow TCP Stream to verify actual framing on the wire.
