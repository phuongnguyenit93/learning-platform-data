# Message Size Limits and Input Data Validation

TCP provides a continuous byte stream. It has no knowledge of application message boundaries and does not automatically limit the size of a request according to business rules. Therefore, a TCP program must define framing itself, set explicit size limits, and validate data before allocating memory or processing.

A common bug is reading a length from the network and immediately allocating a buffer of that size. A buggy or malicious client can send a massive length, send a header without sending the body, or send malformed data to exhaust the server's RAM, CPU, and workers. The safe approach is to validate the header and limits first, read the full frame within a deadline, and only then decode and validate content at the application layer.

After this lesson, you can:

- Explain why TCP needs framing and why a single `recv()` does not correspond to one message.
- Set maximum/minimum limits for frames before reading the body.
- Handle partial reads, partial writes, EOF, and truncated frames.
- Validate length fields, integer overflows, and byte-based lengths.
- Validate encoding, structure, data types, and business constraints.
- Use deadlines, connection limits, and backpressure to prevent unbounded resource holding.
- Write a bounded length-prefixed TCP parser with clear error handling.
- Diagnose malformed frames or oversized requests using logs, Wireshark, and tcpdump.

## 1. TCP Has No Message Boundaries

An application may call `send()` multiple times, but TCP only transmits an ordered sequence of bytes. TCP may combine bytes from multiple writes into the same segment, split one write across multiple segments, or deliver bytes to the application across multiple `recv()` calls.

For example, the sender executes:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
```

The receiver might read `HELLOWORLD` in one `recv(1024)` call, or read `HEL`, `LOWO`, and then `RLD`. Both outcomes are valid. Thus, the application must define how to know where a message begins and ends.

Common framing approaches:

- **Fixed-size:** every message has a predetermined fixed size.
- **Delimiter-based:** messages end with a delimiter, such as a newline; payloads must have escaping rules if they can contain the delimiter.
- **Length-prefixed:** a header states how many bytes follow in the body.
- **Self-describing format:** a format with its own structure, though it still needs length limits and clear termination rules.

Length-prefixed framing is popular because the receiver knows how many bytes to read after receiving the header. However, a length field coming from the network is untrusted input; it must be validated before use.

## 2. Format of a Length-Prefixed Frame

A simple protocol can use a 4-byte header containing the payload length in network byte order (big-endian):

```text
TCP byte stream
+------------------------+-------------------------------+
| Length (32 bit, big-endian) | Payload (Length bytes)     |
+------------------------+-------------------------------+
| Length (32 bit)        | Next payload ...              |
+------------------------+-------------------------------+
```

For example, the payload is the UTF-8 string `PING`, which is 4 bytes long. The sender transmits:

```text
00 00 00 04 50 49 4E 47
| length 4 |  P  I  N  G
```

The length header is only part of framing. The protocol also needs to specify:

- Whether length is measured in bytes or characters.
- Whether length includes the header or only the payload.
- Whether empty payloads are allowed.
- Minimum and maximum sizes.
- Version, message type, or flags if needed.
- Behavior when length is invalid or a frame is truncated.

In this lesson's example, length represents the number of payload bytes after the header, excluding the 4-byte header itself. Empty payloads are rejected so the protocol has strict rules; another protocol might allow length 0 if it has a specific meaning.

## 3. Enforcing Limits Before Allocating or Reading the Payload

Suppose the server supports a maximum payload of 1 MiB. Upon receiving the header, the server must check:

\[
1 \leq length \leq 1{,}048{,}576
\]

If length is 0 or exceeds the limit, the server rejects the frame and typically closes the connection because the byte stream may no longer be synchronized with the protocol.

Do not:

1. Read length from the socket.
2. Immediately allocate `bytearray(length)`.
3. Check whether length is valid afterward.

The right order is:

1. Read the full fixed-size header.
2. Decode length in the right byte order.
3. Verify length lies within configured limits.
4. Only then read or allocate the body.
5. Validate payload structure and contents after receiving the full frame.

```mermaid
flowchart TD
    A[Read complete header] --> B[Decode length]
    B --> C{MIN <= length <= MAX?}
    C -->|No| D[Reject frame and close connection]
    C -->|Yes| E[Read complete payload within deadline]
    E --> F{Received completely?}
    F -->|No| G[EOF or timeout: abort frame]
    F -->|Yes| H[Validate encoding and schema]
    H --> I{Valid?}
    I -->|No| J[Reject request]
    I -->|Yes| K[Pass to application logic]
```

Limits must be chosen based on actual requirements. Bigger messages are not inherently better; they increase socket hold time, memory usage, latency, and the impact of a slow client.

## 4. Partial Reads, EOF, and Truncated Frames

A single `recv(n)` returns at most `n` bytes. It can return fewer if only part of the data is currently available. Hence, the receiver must loop until it has the full header or payload.

Three cases to distinguish:

- **EOF before the first byte of the header:** the peer closed the connection between two frames; this can be normal connection termination.
- **EOF mid-header:** the frame is truncated; the protocol cannot safely continue parsing.
- **EOF mid-payload:** the frame is incomplete; do not pass partially received data to processing logic as a valid message.

Timeouts can also occur mid-header or mid-payload. If the protocol does not support resuming frames after a timeout, abort the request and close the connection. Do not hold partial frames indefinitely.

## 5. Python Example: Reading a Bounded Frame

The example below uses a 4-byte header, payloads from 1 byte to 1 MiB, and distinguishes clean EOF between frames from EOF mid-frame:

```python
import socket
import struct

HEADER = struct.Struct("!I")
MIN_FRAME_SIZE = 1
MAX_FRAME_SIZE = 1 * 1024 * 1024


def recv_exact(sock: socket.socket, size: int, *, allow_clean_eof=False):
    chunks = []
    received = 0

    while received < size:
        chunk = sock.recv(size - received)
        if chunk == b"":
            if allow_clean_eof and received == 0:
                return None
            raise EOFError("connection closed in the middle of a frame")

        chunks.append(chunk)
        received += len(chunk)

    return b"".join(chunks)


def recv_frame(sock: socket.socket):
    raw_header = recv_exact(sock, HEADER.size, allow_clean_eof=True)
    if raw_header is None:
        return None  # Clean EOF at boundary between two frames

    (length,) = HEADER.unpack(raw_header)
    if not MIN_FRAME_SIZE <= length <= MAX_FRAME_SIZE:
        raise ValueError(f"invalid frame length: {length}")

    payload = recv_exact(sock, length)
    return payload
```

`recv_frame()` returns `None` only when the peer closes the connection before the start of the next header. If the peer closes mid-header or mid-payload, the function raises `EOFError`. Server applications should catch the error, record appropriate metrics, and close the socket to avoid continuing to parse a desynchronized stream.

The sample function does not enforce a deadline yet. In production, apply an overall deadline for reading both header and payload; resetting a fresh timeout per `recv()` allows a peer to trickle bytes slowly to hold the connection longer than intended.

## 6. Python Example: Sending a Frame

The sender must check limits before packing the length and sending the header along with the payload:

```python
def send_frame(sock: socket.socket, payload: bytes) -> None:
    length = len(payload)
    if not MIN_FRAME_SIZE <= length <= MAX_FRAME_SIZE:
        raise ValueError("payload length outside protocol limits")

    sock.sendall(HEADER.pack(length) + payload)
```

`len(payload)` on Python `bytes` is the byte count, matching the protocol's length field. If the original data is a `str`, it must be encoded first before computing length:

```python
text = "Xin chào"
payload = text.encode("utf-8")
send_frame(sock, payload)
```

Do not use `len(text)` as the byte length because the number of Unicode characters can differ from the UTF-8 byte count. The receiver must decode only after receiving the full payload.

## 7. Checking for Integer Overflow and Size Arithmetic

Length fields are often 16-bit or 32-bit unsigned integers. In some languages, size calculations can overflow before the program checks limits.

Dangerous example in a language using fixed-width integers:

```text
total = header_size + attacker_controlled_length
allocate(total)
```

If the addition overflows, `total` can wrap around to a small or negative number; the program might allocate an undersized buffer and then write data out of bounds.

Safe principles:

- Parse length into a sufficiently wide, unsigned integer type where appropriate.
- Check `length <= MAX_FRAME_SIZE` before adding header size or allocating.
- When computing `header_size + length`, use checked arithmetic or verify `length <= MAX_TOTAL - header_size` beforehand.
- Do not narrow a large integer down to a smaller type before verifying its range.
- Verify offsets and `offset + fragment_length` do not exceed total size.
- In Python, integers do not wrap like fixed-width types, yet they can still trigger massive allocations; limits remain mandatory.

With a 32-bit header, the maximum representable value is nearly 4 GiB. A protocol should not accept that entire range simply because the length field can encode it. Application limits are normally much smaller.

## 8. Limiting Payload Depth and Complexity

Checking frame length only caps total bytes. A payload can contain nested structures or compressed data whose processing cost far exceeds the wire size.

For example:

- Deeply nested JSON can cause excessive CPU/stack consumption or parser failures.
- A list with millions of tiny elements can create many objects and consume more RAM than the raw JSON size.
- Small compressed payloads can decompress into massive amounts of data.
- High-complexity regexes or parsers can consume abnormal CPU on crafted inputs.
- A message containing thousands of fields or duplicate keys can lead to differing interpretations across components.

Therefore, enforce format-specific limits:

- Maximum number of elements in an array/list.
- Maximum number of fields in an object/map.
- Maximum length of keys, strings, and binary fields.
- Maximum nesting depth.
- Maximum decompressed size and decompression ratio.
- Maximum parse or processing time.
- Maximum concurrent requests being parsed per connection and server-wide.

If using compression, bound both compressed size and decompressed size. Do not decompress the entire payload into RAM before checking output size, or apply streaming decompression with a quota.

## 9. Validating Encoding and Data Structure

After receiving a full frame, the server must validate encoding and format before passing data to business logic.

For UTF-8, decode strictly to catch invalid byte sequences:

```python
try:
    text = payload.decode("utf-8", errors="strict")
except UnicodeDecodeError as exc:
    raise ValueError("payload is not valid UTF-8") from exc
```

Do not silently use `errors="ignore"` on control data or identifiers. Dropping bad bytes can cause two components to interpret the same payload differently.

If the payload is JSON:

```python
import json

try:
    value = json.loads(text)
except (json.JSONDecodeError, RecursionError) as exc:
    raise ValueError("invalid JSON payload") from exc

if not isinstance(value, dict):
    raise ValueError("top-level JSON value must be an object")
```

This is only the syntactic step. The server must also validate schema, types, and value ranges. For sensitive data, define how duplicate keys are handled so the parser and downstream services do not interpret them differently; consider rejecting objects with duplicate keys rather than implicitly accepting a "last key wins" rule.

## 10. Schema and Semantic Validation

Schema validation checks whether data matches the structure expected by the protocol. Semantic validation checks whether values are valid in the business context.

Example JSON request:

```json
{
  "type": "set_temperature",
  "request_id": "b83a7c12-1a34-4c8d-a291-0b2e8f0d3c51",
  "temperature_c": 22.5
}
```

Checks might include:

- `type` must be a string in the supported command set.
- `request_id` must have a valid format and stay within length limits.
- `temperature_c` must be a finite number, not NaN or infinity.
- The temperature value must fall within the range supported by the device.
- Missing required fields are rejected.
- Explicitly decide whether unknown fields are rejected or extensions are allowed.
- Never trust client-supplied values to grant access permissions.

Simple validation example:

```python
import math
import uuid


def validate_request(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("request must be a JSON object")

    allowed = {"type", "request_id", "temperature_c"}
    required = allowed
    if set(value) != required:
        raise ValueError("missing or unexpected fields")

    if value["type"] != "set_temperature":
        raise ValueError("unsupported request type")

    if not isinstance(value["request_id"], str):
        raise ValueError("request_id must be a string")
    uuid.UUID(value["request_id"])

    temperature = value["temperature_c"]
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)):
        raise ValueError("temperature_c must be numeric")
    if isinstance(temperature, float) and not math.isfinite(temperature):
        raise ValueError("temperature_c must be finite")
    if not -20 <= temperature <= 80:
        raise ValueError("temperature_c outside supported range")

    return value
```

This example uses an illustrative temperature range; real applications must substitute actual device limits. Python treats `bool` as a subclass of `int`, so check `isinstance(value, bool)` separately to avoid accepting `True` as the number 1.

## 11. Checking Lengths by Bytes, Characters, and Repeated Fields

A Unicode string can have a different character count than its byte count when encoded as UTF-8. Frame length must be defined consistently, typically as wire byte count.

Example:

```python
text = "café"
print(len(text))                 # number of code points in Python string
print(len(text.encode("utf-8"))) # number of bytes transmitted
```

If the sender writes character length while the receiver reads byte count, framing will drift out of alignment. The rule should be to encode first, measure byte length on the encoded payload, and then pack the length.

For repeated fields or nested lists, limit the element count. Limiting only total frame size may not suffice if many tiny elements create excessive objects or parsing cost. Also validate required fields, duplicate fields, and enum values so the parser does not accept data that business logic does not understand.

## 12. Deadlines and Slowloris Protection

A client can send a valid header and then trickle the payload very slowly—for instance, one byte every few seconds. If the server only sets a timeout per `recv()` call, the client can hold the socket and worker for a very long time by sending a single byte before each timeout expires.

Use an absolute deadline for the entire frame:

\[
remaining = deadline - monotonic\_now()
\]

Before each read, compute the remaining time and do not allow operations to exceed the deadline. Additionally, enforce minimum transfer rates or total frame completion windows if the protocol and workload require it.

Example helper reading a frame with an overall deadline:

```python
import socket
import time


def recv_exact_until(sock, size, deadline):
    chunks = []
    received = 0
    previous_timeout = sock.gettimeout()

    try:
        while received < size:
            remaining_time = deadline - time.monotonic()
            if remaining_time <= 0:
                raise TimeoutError("frame deadline exceeded")

            sock.settimeout(remaining_time)
            chunk = sock.recv(size - received)
            if chunk == b"":
                raise EOFError("connection closed before frame completed")

            chunks.append(chunk)
            received += len(chunk)

        return b"".join(chunks)
    finally:
        sock.settimeout(previous_timeout)
```

Call the helper for header and payload using the same deadline, without creating a fresh deadline after reading the header:

```python
deadline = time.monotonic() + 5.0
raw_header = recv_exact_until(sock, HEADER.size, deadline)
(length,) = HEADER.unpack(raw_header)
if not MIN_FRAME_SIZE <= length <= MAX_FRAME_SIZE:
    raise ValueError("invalid frame length")
payload = recv_exact_until(sock, length, deadline)
```

The snippet above assumes the frame must finish within 5 seconds from when header reading begins. In multi-threaded servers, avoid mutating timeouts on the same socket from multiple threads concurrently; a single socket-owning component should coordinate I/O and deadlines.

## 13. Backpressure and Server Resource Limits

Frame limits are necessary but not sufficient. A client can send many valid frames continuously to saturate CPU or fill internal queues. The server needs resource budgets at multiple levels:

- **Per-frame:** maximum size, field count, and nesting depth.
- **Per-connection:** total buffered bytes being read, in-flight requests, idle timeout, and frame deadline.
- **Per-client:** rate limits, connection count, and concurrency.
- **Global:** total connections, total buffer memory, worker count, and queue depth.
- **Downstream:** database/API call timeouts and pending task caps.

Backpressure prevents upstream from continuing to send faster than processing capacity. You can pause reading from sockets, cap in-flight requests, or reject early when queues are full. Note that if you stop reading from TCP for an extended period, the kernel receive buffer fills up and the TCP receive window can shrink, slowing down the sender. That is TCP's flow-control reaction; it does not replace application-level limits.

Never use an unbounded queue to decouple a receive loop from workers. An unbounded queue simply moves the problem from socket buffers into process RAM. Use bounded queues and define explicit behavior when full: wait with a deadline, reject requests, throttle, or close connections.

## 14. Do Not Trust Data Just Because TCP Delivered All Bytes

TCP guarantees byte streams are delivered in order and retransmits unacknowledged data over an active connection. That does not mean the payload is valid or trustworthy.

The server must still treat every byte from a peer as untrusted input, even when:

- The TCP handshake succeeded.
- The TCP checksum is valid.
- The entire frame was received.
- The client is on an internal network.
- The connection uses TLS.

TLS protects the transport channel and authenticates the peer per certificate configuration, but it does not replace schema validation or business authorization. An authenticated client can still send oversized requests, malformed inputs, or request operations it is not permitted to perform.

Distinguish three layers:

1. **Transport integrity/reliability:** TCP delivers bytes in order and checks transmission errors via checksums.
2. **Message validity:** whether framing, encoding, schema, types, and data limits are valid.
3. **Authorization/business rules:** whether the peer has permission to perform the action and values make business sense.

## 15. Consistent Parser Error Handling

When a frame is invalid, the server needs to react consistently. If length is invalid, the header is truncated, or framing loses synchronization, closing the connection is usually required. If a frame is complete but its contents violate the schema, the protocol may return an application error and continue or close the connection depending on policy.

Do not scan random bytes in the stream to "resynchronize" after a bad length unless the protocol has magic markers, checksums/MACs, and a formally designed resynchronization algorithm. Arbitrary scanning can cause malicious payload bytes to be misinterpreted as a new header.

Logs should record:

- Error type and stage: header, length, payload, decode, or schema.
- Declared size and enforced limit.
- Safely generated connection/request ID.
- Frame arrival time and timeout timestamp.
- Bytes received, without logging sensitive payloads by default.

Avoid logging full client inputs; payloads may contain secrets, personal data, or log-injection control characters. Use sampling and rate limiting to prevent log storms during an attack.

## 16. Inspecting with Wireshark and tcpdump

Wireshark can display TCP streams, sequence numbers, payload lengths, and retransmissions. Useful display filters:

```text
tcp.stream == 0
tcp.len > 0
tcp.analysis.retransmission
tcp.analysis.zero_window
tcp.flags.reset == 1
```

To investigate an oversized or truncated message:

1. Select the right TCP stream and follow the client-to-server direction.
2. Inspect total payload bytes arrived and when the connection reset or closed.
3. Compare timestamps when app logs report frame timeout against gaps in the stream.
4. Check whether the sender transmitted an abnormally large length right in the header.
5. Check whether the server advertised a small/zero receive window due to not reading fast enough.
6. Correlate packet captures with parser logs: `declared_length`, `received_bytes`, `max_frame_size`, and `deadline`.

On Linux, you can save a capture:

```bash
sudo tcpdump -nn -i any 'tcp port 9000' -s 0 -w tcp-frame-validation.pcap
```

Packet captures do not automatically understand an application's custom message framing unless a dissector exists or you decode manually. A TCP segment may split a 4-byte header across multiple packets; use TCP stream reassembly to view contiguous bytes.

## 17. Pre-Processing Input Validation Checklist

| Validation layer | Question to answer | Action when invalid |
|---|---|---|
| TCP stream | Did EOF or reset occur mid-frame? | Abort frame, close or handle connection error |
| Framing | Does the header have enough bytes and right byte order? | Reject frame and close connection |
| Size | Is length within min/max and quotas? | Reject before allocating/reading payload |
| Time | Did the frame complete within the deadline? | Abort request and free state |
| Encoding | Is UTF-8 or protocol encoding valid? | Reject payload |
| Syntax | Can JSON/protobuf/custom format be parsed? | Return format error per protocol |
| Schema | Are fields present, typed correctly, and within structure limits? | Reject request |
| Semantics | Are values within valid ranges? | Return business error |
| Authorization | Does the peer have permission for the action? | Reject and audit appropriately |
| Resource | Do connection, queue, CPU, and memory still have quota? | Backpressure, rate limit, or close connection |

## 18. Common Misconceptions

- **"TCP automatically knows how long a message is."** TCP only provides a byte stream; the application must define framing.
- **"Reading a 32-bit length and allocating is enough."** Length is untrusted input; min/max and quotas must be checked first.
- **"A 1 MiB frame limit means the server only uses 1 MiB."** Many concurrent connections, buffers, objects, and queues can push total memory much higher.
- **"A `recv()` returning fewer bytes is an error."** Partial reads are normal TCP behavior.
- **"On EOF mid-payload, the already-received part can be processed as a complete request."** A truncated frame is not a valid message.
- **"`len(string)` is the byte length sent over TCP."** Encode first and measure length on the byte sequence.
- **"Successful JSON parsing means the request is valid."** Schema, value ranges, authorization, and complexity limits are still needed.
- **"Per-`recv` timeouts prevent Slowloris."** A peer can trickle one byte before each timeout; an overall deadline is required.
- **"TLS eliminates the need to validate input."** TLS protects the channel, not content validity or authorization.
- **"Unbounded queues prevent losing requests."** Unbounded queues can exhaust process memory; backpressure and quotas are required.

## 19. Key Takeaways

TCP is a byte stream, so applications must define framing themselves. With length-prefixed frames, read the complete header, decode length, check limits before reading the payload or allocating memory, and only then parse the contents. Partial reads are normal; EOF or timeout mid-frame leaves a message incomplete and must be aborted per policy.

Bounding total bytes alone is insufficient: control nesting depth, field counts, element counts, decompressed size, parse time, connection counts, and queue sizes. Use absolute deadlines to defend against trickle clients, and backpressure plus quotas to keep resources bounded. Neither TCP nor TLS makes input trustworthy; the server must still validate encoding, schema, semantics, and authorization before executing operations.
