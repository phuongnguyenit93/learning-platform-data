# Testing Partial Reads and Multiple Messages in a Single Read

TCP is an ordered byte stream, so an application cannot assume every `send()` on the sender corresponds to one `recv()` on the receiver. A receiver might read part of a header, part of a payload, multiple messages coalesced into a single read, or a single message split across multiple reads. A correct TCP parser must handle every possible split without losing, duplicating, or misaligning messages.

For reliable testing, separate two layers:

- **Parser unit tests:** deterministically feed the same byte stream into the parser in controlled chunks. This is where you verify partial headers, partial payloads, and multiple frames in one chunk.
- **Socket integration tests:** use real sockets over loopback to test the end-to-end data path. Tests verify the final parsed messages without assuming the OS will produce the exact read counts or packet boundaries expected by the test.

This lesson uses length-prefixed framing with a 4-byte big-endian header. The same testing methodology applies to delimiter framing or fixed-size framing by swapping in the corresponding parser and edge cases.

## 1. Why Must You Test Multiple Byte Splits?

Suppose a sender transmits two messages:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
```

The receiver might receive:

```text
recv #1: HELLOWORLD
```

or:

```text
recv #1: HEL
recv #2: LOW
recv #3: ORLD
```

or:

```text
recv #1: HELLOW
recv #2: ORLD
```

All of these outcomes are valid under TCP. TCP preserves byte order, not write boundaries from the sender. Segment sizes also depend on MSS, congestion/flow control, buffering, NIC offloading, and the network path.

A common parser bug looks like this:

```python
data = sock.recv(4096)
process_one_message(data)  # Wrong if data holds a partial message or multiple messages
```

`recv(4096)` only returns up to 4096 currently available bytes; it makes no promise to return 4096 bytes and knows nothing about application message boundaries.

## 2. Defining the Framing Used in Testing

We use a 4-byte unsigned integer header in network byte order (big-endian), followed by the exact number of payload bytes specified by the header:

```text
+----------------------+--------------------------+
| Length: 4 bytes      | Payload: Length bytes    |
| unsigned, big-endian | arbitrary bytes          |
+----------------------+--------------------------+
```

For example, the message `HELLO` with a 5-byte payload:

```text
00 00 00 05 48 45 4C 4C 4F
|---- length ----| |--HELLO--|
```

The test specification must clearly define:

- Length counts payload bytes, excluding the 4-byte header.
- Payload may contain arbitrary bytes, including `0x00`.
- Whether empty messages are valid. In this example, length 0 is accepted.
- Maximum frame size is 1 MiB.
- EOF cleanly on a frame boundary is a normal connection close; EOF mid-header or mid-payload is a truncated frame.

During testing, use the same `encode_frame()` helper to construct valid inputs. For malformed inputs, craft headers/payloads directly so you do not accidentally pass through an encoder that validates and rejects the very test case you want to exercise.

## 3. Sample Parser Supporting Incremental Reads

An incremental parser retains bytes that are not yet enough to form a full frame. Each `feed(data)` call appends the new chunk, emits all complete frames, and keeps any remainder for the next call.

```python
import struct

HEADER_SIZE = 4
MAX_FRAME_SIZE = 1024 * 1024


class ProtocolError(Exception):
    pass


def encode_frame(payload: bytes) -> bytes:
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame too large")
    return struct.pack("!I", len(payload)) + payload


class FrameParser:
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, data: bytes) -> list[bytes]:
        self.buffer.extend(data)
        messages = []

        while len(self.buffer) >= HEADER_SIZE:
            (payload_size,) = struct.unpack("!I", self.buffer[:HEADER_SIZE])

            if payload_size > MAX_FRAME_SIZE:
                raise ProtocolError("frame exceeds maximum size")

            frame_size = HEADER_SIZE + payload_size
            if len(self.buffer) < frame_size:
                break

            payload = bytes(self.buffer[HEADER_SIZE:frame_size])
            del self.buffer[:frame_size]
            messages.append(payload)

        # After extracting all complete frames, the remainder can only be
        # an incomplete header or a frame waiting for more payload bytes.
        if len(self.buffer) > HEADER_SIZE + MAX_FRAME_SIZE:
            raise ProtocolError("parser buffer exceeds limit")

        return messages

    def finish(self):
        if self.buffer:
            raise ProtocolError("EOF in the middle of a frame")


def recv_messages(sock):
    parser = FrameParser()

    while True:
        chunk = sock.recv(64 * 1024)
        if chunk == b"":
            parser.finish()
            return

        for message in parser.feed(chunk):
            handle_message(message)
```

`feed()` can return zero, one, or multiple messages. `finish()` is called when the socket reports EOF; it verifies no trailing incomplete bytes remain. If an incomplete header or payload remains, the parser raises a protocol error rather than delivering truncated data to the application.

The buffer bound check above assumes the caller reads from the socket in bounded chunks like `recv(64 * 1024)`. Calling `feed()` with an arbitrarily huge buffer must still be bounded at the API/caller level to prevent excessive memory allocation. In a real server, you also need deadlines, limits on queued messages, and backpressure.

## 4. Unit Test: Header Split Across Multiple Reads

To test partial reads deterministically, do not rely on socket timing. Call `feed()` repeatedly with slices of the same frame:

```python
def test_header_and_payload_arrive_in_parts():
    wire = encode_frame(b"hello")
    parser = FrameParser()

    assert parser.feed(wire[:1]) == []       # 1 byte of header
    assert parser.feed(wire[1:3]) == []      # 2 more header bytes
    assert parser.feed(wire[3:6]) == []      # last header byte + 2 payload bytes
    assert parser.feed(wire[6:]) == [b"hello"]

    parser.finish()
```

This test verifies the parser does not emit a message while only a partial header or partial payload has arrived. Only once all 4 header bytes and all 5 payload bytes are present does the parser return `b"hello"`.

Add a case where each byte arrives individually:

```python
def test_one_byte_per_feed():
    wire = encode_frame(b"fragmented")
    parser = FrameParser()
    messages = []

    for byte in wire:
        messages.extend(parser.feed(bytes([byte])))

    assert messages == [b"fragmented"]
    parser.finish()
```

This strongly exercises every possible split boundary between header and payload. It does not imply TCP always sends one byte at a time; the goal is to guarantee the parser does not depend on chunk sizes.

## 5. Unit Test: Multiple Messages in a Single Read

A single chunk may contain multiple complete frames. The parser must emit every message in order:

```python
def test_multiple_frames_in_one_chunk():
    wire = (
        encode_frame(b"first")
        + encode_frame(b"second")
        + encode_frame(b"third")
    )
    parser = FrameParser()

    messages = parser.feed(wire)

    assert messages == [b"first", b"second", b"third"]
    assert parser.buffer == bytearray()
    parser.finish()
```

This test verifies that the parser continues looping after extracting the first frame instead of returning immediately and leaving the second and third frames in the buffer.

## 6. Unit Test Combining Fragmentation and Coalescing

In practice, one chunk can end mid-frame while the next chunk holds the rest of that frame plus one or more additional frames.

```python
def test_mixed_fragmentation_and_coalescing():
    wire = (
        encode_frame(b"alpha")
        + encode_frame(b"beta")
        + encode_frame(b"gamma")
    )
    chunks = [
        wire[:2],
        wire[2:7],
        wire[7:19],
        wire[19:],
    ]

    parser = FrameParser()
    messages = []
    for chunk in chunks:
        messages.extend(parser.feed(chunk))

    assert messages == [b"alpha", b"beta", b"gamma"]
    parser.finish()
```

Do not pick chunk boundaries aligned with frame boundaries. Deliberately split headers at byte 1, byte 2, or byte 3, and split payloads at various offsets.

## 7. Testing Multiple Partitions of the Same Byte Stream

A stronger technique is generating random chunks with a fixed seed so tests remain reproducible. The exact same byte stream must yield the exact same list of messages regardless of how it is partitioned into chunks.

```python
import random


def split_randomly(data: bytes, seed: int):
    rng = random.Random(seed)
    chunks = []
    offset = 0

    while offset < len(data):
        width = rng.randint(1, 11)
        chunks.append(data[offset:offset + width])
        offset += width

    return chunks


def test_random_chunk_boundaries():
    expected = [b"A", b"second message", b"\x00\x01\x02", b""]
    wire = b"".join(encode_frame(item) for item in expected)

    for seed in range(50):
        parser = FrameParser()
        actual = []

        for chunk in split_randomly(wire, seed):
            actual.extend(parser.feed(chunk))

        parser.finish()
        assert actual == expected
```

A fixed seed makes failures reproducible whenever a specific partition breaks the parser. You can raise the seed count or use property-based testing to generate more byte streams and partitions; each test should still bound data size and case count to stay fast and deterministic.

## 8. Testing Empty Messages and Binary Payloads

If the protocol allows length zero, the parser must distinguish an empty frame from no frame yet. These two cases differ:

- `feed(b"")` supplies zero new bytes and produces no message.
- A zero-length header is a complete frame with payload `b""`.

```python
def test_empty_frame_is_a_message():
    parser = FrameParser()

    assert parser.feed(encode_frame(b"")) == [b""]
    parser.finish()


def test_binary_payload_is_preserved():
    payload = b"\x00A\x00\r\n\xff"
    parser = FrameParser()

    assert parser.feed(encode_frame(payload)) == [payload]
    parser.finish()
```

Binary payload tests catch parsers that accidentally treat data as null-terminated strings, decode text too early, or scan for delimiters when the protocol defines none.

## 9. Testing EOF Mid-Header or Mid-Payload

Closing a connection on a frame boundary differs from closing while a message is incomplete. Test both:

```python
def test_eof_between_frames_is_clean():
    parser = FrameParser()
    assert parser.feed(encode_frame(b"complete")) == [b"complete"]
    parser.finish()  # No trailing incomplete bytes


def test_eof_in_header_is_protocol_error():
    parser = FrameParser()
    assert parser.feed(b"\x00\x00") == []

    try:
        parser.finish()
    except ProtocolError:
        pass
    else:
        raise AssertionError("expected truncated header error")


def test_eof_in_payload_is_protocol_error():
    parser = FrameParser()
    wire = encode_frame(b"payload")
    assert parser.feed(wire[:-2]) == []

    try:
        parser.finish()
    except ProtocolError:
        pass
    else:
        raise AssertionError("expected truncated payload error")
```

If the protocol supports half-close, a peer can call `shutdown(SHUT_WR)` to signal no further bytes will be sent while still reading responses. The parser must still verify that all received frames are complete before the application treats EOF as a clean end of input.

## 10. Testing Invalid Lengths and Size Limits

Do not test only valid data. Headers sent by peers are untrusted input:

```python
def test_oversized_frame_is_rejected():
    parser = FrameParser()
    invalid_header = struct.pack("!I", MAX_FRAME_SIZE + 1)

    try:
        parser.feed(invalid_header)
    except ProtocolError:
        pass
    else:
        raise AssertionError("expected oversized frame error")
```

Cases to include:

- Length greater than `MAX_FRAME_SIZE`.
- Header of only 1, 2, or 3 bytes followed by EOF.
- Valid length where the remaining payload never arrives.
- Multiple valid frames back-to-back.
- A frame right at the maximum size limit.
- Empty frame if permitted by the protocol.
- Garbage bytes at a frame boundary.

The parser must reject oversized lengths immediately after reading the header, before allocating a buffer of that length. For protocols without resynchronization rules, framing errors should normally close the connection; scanning garbage bytes for a next header can introduce parser ambiguity.

## 11. Testing Real Sockets on Loopback

Unit tests on `feed()` control exact chunk boundaries, whereas integration tests verify the parser is wired properly to the socket read loop. Use loopback to avoid relying on the Internet, DNS, or external firewalls.

An integration test should:

1. Open a TCP listener on `127.0.0.1` using an ephemeral port.
2. Run the server handler in a separate thread.
3. Have the client connect and send multiple frames via `sendall()`.
4. Have the client call `shutdown(SHUT_WR)` to close its sending side.
5. Have the server read with `recv()` in a loop and feed the parser.
6. At EOF, have the server call `parser.finish()`.
7. Compare the received message list against the sent list.

Illustrative example:

```python
import socket
import threading


def test_loopback_tcp_receives_all_frames():
    expected = [b"one", b"two", b"three"]
    received = []
    errors = []

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(3)
    address = listener.getsockname()

    def server():
        try:
            conn, _ = listener.accept()
            with conn:
                parser = FrameParser()
                while True:
                    chunk = conn.recv(4096)
                    if chunk == b"":
                        parser.finish()
                        break
                    received.extend(parser.feed(chunk))
        except Exception as exc:
            errors.append(exc)

    worker = threading.Thread(target=server)
    worker.start()

    try:
        with socket.create_connection(address, timeout=3) as client:
            wire = b"".join(encode_frame(item) for item in expected)
            client.sendall(wire)
            client.shutdown(socket.SHUT_WR)

        worker.join(timeout=3)
        assert not worker.is_alive(), "server did not finish"
        assert errors == []
        assert received == expected
    finally:
        listener.close()
        worker.join(timeout=1)
```

In production test suites, ensure the listener is closed even if `accept()` has not completed; use timeouts or context managers so cleanup never hangs. If tests run in parallel, each test should bind a dynamic port as shown rather than a hardcoded port.

Crucially, loopback tests must never assert that one `sendall()` corresponds to one `recv()`. The kernel is free to split or coalesce bytes. The test verifies only that the final sequence of messages is parsed accurately.

## 12. Why Not Use sleep to Force TCP Packet Splits?

Some tests send half a header, call `sleep(0.1)`, send the remaining half, and expect the server to experience exactly two `recv()` calls. That expectation is unreliable:

- The kernel may buffer both writes and deliver them to the receiver together.
- The scheduler may run the receiver only after both sends have completed.
- Nagle's algorithm, delayed ACK, and socket buffering alter timing.
- NIC offloading and packetization are not controlled by the number of `send()` calls in code.
- Loaded CI machines have different timing than developer machines.

If your goal is to test the parser on partial data, test `feed()` directly with controlled chunks. If your goal is to test socket integration, assert only the resulting bytes/messages, not `recv()` counts or segment boundaries.

`TCP_NODELAY` can affect coalescing in some cases, but it does not make TCP message-oriented and does not guarantee each `send()` produces a separate packet.

## 13. Recommended Test Matrix

| Case | Input | Expected Outcome |
|---|---|---|
| Complete header in one chunk | 4 header bytes | Parser transitions to waiting for payload |
| Split header | 1 + 2 + 1 bytes | No message emitted before full header arrives |
| Split payload | Header followed by payload in multiple chunks | Emits only when full payload arrives |
| One byte per feed | Entire frame fed byte by byte | One message with exact contents |
| Multiple frames in one chunk | 2–N concatenated frames | Emits all messages in order |
| Coalescing + fragmentation | Chunk boundaries cross frame boundaries | Output matches original byte stream |
| Empty frame | Length = 0 | Emits `b""` if allowed by protocol |
| Binary payload | Contains null bytes and non-ASCII bytes | Payload preserved verbatim |
| EOF on boundary | No buffered bytes remaining | Clean end of input |
| EOF mid-header | 1–3 header bytes | Protocol error |
| EOF mid-payload | Valid header, missing payload | Protocol error |
| Oversized length | Header exceeds max | Rejected before allocation |
| Multiple writers | Frames sent concurrently | Frames never interleave bytes; writers must serialize |
| Slow sender | Header/payload arrive slowly | Deadline/timeout enforced |
| Full queue | Parser outpaces workers | Backpressure or rejection per policy |

## 14. Testing Ordering and Writer Concurrency

TCP preserves byte order as bytes enter the stream, but multiple threads writing to the same socket can interleave writes depending on APIs and calls. If a frame is written in two separate calls—header then payload—another thread can inject a different frame in between unless writes are serialized.

Risk example:

```text
Thread A: [header A] -------- [payload A]
Thread B:          [header B] -------- [payload B]
Possible stream: [header A][header B][payload B][payload A]
```

To test and prevent this:

- Use a single writer thread owning the socket and consuming frames from a queue; or
- Hold a lock around the entire write of a frame; or
- Assemble a combined header+payload buffer and write through a serialized writer mechanism.

Tests should verify the receiver parses every individual frame correctly, not just total bytes sent. If the protocol supports concurrent request processing and out-of-order responses, use request IDs to verify response matching.

## 15. Testing Backpressure and Slow Senders

A parser can be correct on complete inputs yet still exhaust memory when clients send slowly or workers process slowly. Also test:

- Sender sends a header then stops; server must expire the deadline and release state.
- Sender sends a valid length followed by only part of the payload.
- Sender sends frames faster than workers can process them.
- Worker queue fills up; reader must stop reading, bound buffers, or reject connections.
- Slow downstream receiver; do not allow messages to accumulate in unbounded queues.

Monitor memory, buffer length, active connections, queue depth, and timeout counters. Do not just check pass/fail; confirm resources are released after timeouts or disconnects.

## 16. Testing with Wireshark Without Confusing Packet Boundaries

Packet captures are useful for observing:

- TCP handshakes and connection teardown.
- Sequence/ACK numbers and retransmissions.
- TCP segment sizes and timing.
- Window updates and zero windows.
- FIN/RST and idle gaps.

However, packet boundaries are not message boundaries. One application frame can span multiple TCP segments; one segment can also hold bytes from multiple frames. Furthermore, TLS encrypts payloads, so captures may not even show application message boundaries.

When correlating, record request IDs or message IDs at the application layer and log when the parser emits each frame. Use captures to understand transport behavior, and use parser/application logs to verify message boundaries.

## 17. Checklist for Testing a TCP Parser

Before concluding a parser handles framing properly:

1. Did you test headers split at every byte position?
2. Did you test payloads split across multiple chunks?
3. Did you test multiple frames inside one chunk?
4. Did you test mixed chunking and coalescing?
5. Did you test randomly partitioned byte streams yielding identical outputs?
6. Did you test empty payloads and binary payloads?
7. Did you test EOF at a boundary, mid-header, and mid-payload?
8. Did you test invalid/oversized lengths before buffer allocation?
9. Do you have a loopback socket integration test verifying end-to-end flow?
10. Do tests avoid assuming one send equals one recv or one packet?
11. Did you test multiple writers and guarantee frames never interleave bytes?
12. Did you test timeouts, slow senders, full queues, and cleanup?
13. Did you verify message ordering and zero lost/duplicated frames?

A solid test suite does not try to force TCP into a specific packetization pattern. It tests the parser against every plausible partitioning of the byte stream, then uses socket integration tests to confirm real traffic yields the exact expected messages. Once a parser passes fragmentation, coalescing, EOF, malformed inputs, and backpressure tests, the application stands on firm ground treating TCP as a byte stream instead of mistaking it for a message queue.
