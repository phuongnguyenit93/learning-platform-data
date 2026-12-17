# Character Encoding, Byte Order, and Data Serialization

Two programs can establish a TCP connection successfully yet still fail to understand each other's data if they do not agree on how content is represented. One side might send Unicode strings as UTF-8 while the other decodes with a different encoding; one side might write integers in little-endian while the other reads big-endian; or both sides might disagree on message structure.

To exchange data correctly over sockets, three things must be agreed upon: **character encoding** to convert text into bytes, **byte order** to specify the byte ordering of multi-byte values, and **serialization format** to define how data structures are represented. With TCP, **message framing** is also required so the receiver knows the boundaries of each message in the byte stream.

## 1. Distinguishing Encoding, Byte Order, Serialization, and Framing

These concepts are related but solve different problems:

| Concept | Question answered | Examples |
| --- | --- | --- |
| Character encoding | By what rule are characters converted to bytes? | UTF-8, UTF-16LE |
| Byte order (endianness) | In what order are the bytes of a multi-byte value arranged? | Big-endian, little-endian |
| Serialization | How is an object/record converted into a structured byte sequence? | JSON, Protocol Buffers, CBOR, custom binary format |
| Framing | How do we know where a message starts and ends? | Length prefix, delimiter, fixed-length record |

For example, the string `Xin chào` must be encoded into UTF-8 before sending. A 32-bit integer field in a header may be serialized in network byte order (big-endian). The entire header and payload then require framing, such as placing the payload length in the first four bytes.

TCP only transports bytes in order. TCP does not know which bytes represent characters, integers, JSON objects, or message boundaries.

## 2. Unicode Characters and Bytes Are Not the Same Thing

Applications usually operate on character strings, whereas sockets send and receive bytes. Unicode assigns code points to characters; character encoding defines how to represent those code points as one or more bytes.

UTF-8 is the dominant encoding on the Web and in many network protocols. One code point is encoded into 1 to 4 bytes. Therefore:

- Character count does not necessarily equal byte count.
- You cannot arbitrarily slice a UTF-8 byte sequence mid-character and decode parts independently.
- Two programming languages must agree on the encoding, typically UTF-8.
- Never rely on the operating system's default encoding or locale.

Python example:

```python
text = "Xin chào 🌍"
payload = text.encode("utf-8")

print(len(text))       # Number of code points in the Python string
print(len(payload))    # Number of bytes sent over the socket

decoded = payload.decode("utf-8")
assert decoded == text
```

`len(text)` counts the number of code points in the Python string, not UTF-8 bytes and not necessarily the number of user-perceived characters. A visible character can consist of multiple combining code points. When a protocol needs to limit payload size, measure byte length after encoding.

## 3. UTF-8 and Handling Multi-Byte Data

UTF-8 encodes code points using one to four bytes. ASCII fits in the one-byte range and preserves the same byte values; non-ASCII characters use multiple bytes.

Example:

```python
samples = ["A", "ế", "🌍"]

for value in samples:
    encoded = value.encode("utf-8")
    print(value, encoded.hex(), len(encoded))
```

If TCP splits data across the bytes of a UTF-8 code point, that does not corrupt the data. The receiver must accumulate bytes according to framing before decoding the message, or use an incremental decoder if the protocol truly processes a continuous text stream. Never call `decode("utf-8")` independently on arbitrary chunks because a chunk might end mid-UTF-8 sequence.

```python
import codecs

decoder = codecs.getincrementaldecoder("utf-8")()
part1 = b"caf\xc3"
part2 = b"\xa9"

text1 = decoder.decode(part1)
text2 = decoder.decode(part2, final=True)
assert text1 + text2 == "café"
```

In this example, the bytes of `é` are split across two chunks. The incremental decoder retains the incomplete byte sequence until the next chunk arrives.

## 4. Byte Order: Big-Endian and Little-Endian

A 32-bit integer occupies four bytes. For the hexadecimal value `0x12345678`:

```text
Big-endian:     12 34 56 78
Little-endian:  78 56 34 12
```

Big-endian places the most significant byte first. Little-endian places the least significant byte first. Either can be used in memory or files, but a network protocol must pick an explicit convention so both ends interpret values identically.

**Network byte order is big-endian.** Multi-byte numeric fields in many traditional network protocols, including TCP/UDP port and length fields, are represented in network byte order.

Never assume client and server machines share the same endianness. An x86 machine typically uses little-endian in memory, so when serializing fields in network byte order, the program must convert them before sending.

## 5. Byte Order Conversion in Python

The `struct` module lets you specify byte order and field sizes:

| Prefix | Meaning |
| --- | --- |
| `!` | Network byte order: big-endian, standard sizes, no native alignment padding |
| `>` | Big-endian, standard sizes |
| `<` | Little-endian, standard sizes |
| `=` | Native byte order, standard sizes, no native alignment |
| `@` | Native byte order, sizes, and alignment of the machine |

Example:

```python
import struct

value = 0x12345678

network_bytes = struct.pack("!I", value)
little_bytes = struct.pack("<I", value)

assert network_bytes.hex() == "12345678"
assert little_bytes.hex() == "78563412"
assert struct.unpack("!I", network_bytes)[0] == value
```

Commonly used formats:

| Format | Type | Size |
| --- | --- | ---: |
| `!H` | Unsigned 16-bit integer | 2 bytes |
| `!I` | Unsigned 32-bit integer | 4 bytes |
| `!Q` | Unsigned 64-bit integer | 8 bytes |
| `!h` | Signed 16-bit integer | 2 bytes |
| `!i` | Signed 32-bit integer | 4 bytes |
| `!q` | Signed 64-bit integer | 8 bytes |
| `!f` | IEEE 754 32-bit float | 4 bytes |
| `!d` | IEEE 754 64-bit float | 8 bytes |

With low-level socket APIs in C, `htons()`/`htonl()` convert 16-bit/32-bit values from host byte order to network byte order; `ntohs()`/`ntohl()` convert back. For 64-bit fields or complex structures, use appropriate helpers or serialize each field per the protocol specification. Do not serialize raw native structs if they contain padding or depend on compiler/architecture.

## 6. Serialization: Defining Data Structures on the Wire

Serialization converts an in-program value or object into a transmittable/storable representation. Both ends must agree on:

- Which fields appear and in what order.
- Data type and width of each field.
- Byte order of multi-byte numbers.
- String encoding.
- How missing values, null, booleans, and collections are represented.
- Versioning and schema compatibility rules.
- How invalid or oversized payloads are detected.

For example, a binary record can be defined as follows:

```text
Header:
  version       unsigned 8-bit
  message_type  unsigned 8-bit
  request_id    unsigned 32-bit, big-endian
  name_length   unsigned 16-bit, big-endian
  name          UTF-8 bytes, name_length bytes
  value         signed 32-bit, big-endian
```

This specification is clear enough for Python, Go, Java, or C programs to implement independently. Simply saying "send a struct with version, id, name, and value" leaves languages differing in padding, integer widths, encoding, and byte order.

## 7. Example: Serializing a Binary Record with `struct`

The following example creates a record containing version, message type, request ID, name length, UTF-8 name, and integer value:

```python
import struct

def encode_record(request_id: int, name: str, value: int) -> bytes:
    name_bytes = name.encode("utf-8")
    if len(name_bytes) > 0xFFFF:
        raise ValueError("name is too long")

    header = struct.pack(
        "!BBIH",
        1,              # version: uint8
        2,              # message type: uint8
        request_id,     # uint32, network byte order
        len(name_bytes) # uint16, byte length
    )
    return header + name_bytes + struct.pack("!i", value)

def decode_record(data: bytes):
    header_size = struct.calcsize("!BBIH")
    if len(data) < header_size:
        raise ValueError("truncated header")

    version, message_type, request_id, name_length = struct.unpack(
        "!BBIH", data[:header_size]
    )
    expected_size = header_size + name_length + 4
    if len(data) != expected_size:
        raise ValueError("invalid record length")

    name_start = header_size
    name_end = name_start + name_length
    name = data[name_start:name_end].decode("utf-8", errors="strict")
    (value,) = struct.unpack("!i", data[name_end:])

    if version != 1:
        raise ValueError("unsupported version")
    return message_type, request_id, name, value

wire_data = encode_record(42, "Máy chủ", -17)
decoded = decode_record(wire_data)
```

Name length is computed from `len(name_bytes)`, not `len(name)`, because the length field describes the byte count on the wire. The decode function validates header and total size before decoding to avoid under-reading or accepting records with unexpected trailing bytes.

## 8. Serialization Does Not Replace TCP Message Framing

Even when a payload is serialized into a valid record, TCP still provides only a byte stream. One `sendall()` can arrive across multiple `recv()` calls; multiple records can appear in a single read.

A common framing approach places a length prefix before each record:

```text
+----------------------+------------------------------+
| Payload length (4 B) | Serialized payload (N bytes) |
+----------------------+------------------------------+
```

The sender encodes the payload, prepends a 4-byte big-endian length, and sends both. The receiver reads the full 4-byte header, decodes the length, checks limits, and then reads the full N payload bytes.

```python
import struct

MAX_FRAME_SIZE = 1_000_000

def recv_exact(sock, size):
    chunks = []
    remaining = size
    while remaining:
        chunk = sock.recv(remaining)
        if not chunk:
            raise EOFError("connection closed mid-frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)

def send_frame(sock, payload):
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame too large")
    sock.sendall(struct.pack("!I", len(payload)) + payload)

def recv_frame(sock):
    (length,) = struct.unpack("!I", recv_exact(sock, 4))
    if length > MAX_FRAME_SIZE:
        raise ValueError("peer announced oversized frame")
    return recv_exact(sock, length)
```

Length prefix is framing; it is not the serialization of the payload itself. The payload can be JSON, Protobuf, CBOR, or a custom binary record. Separating these two layers allows changing the content format without making message boundary detection ambiguous.

## 9. Using JSON and Other Serialization Formats

JSON is a human-readable text format supported across many languages. When sending JSON over a socket, serialize it to a string, encode it as UTF-8, and frame the message. JSON by itself does not provide message boundaries over a TCP stream.

```python
import json

message = {
    "type": "status",
    "request_id": 42,
    "device": "cảm biến nhiệt độ",
    "active": True,
}

payload = json.dumps(
    message,
    ensure_ascii=False,
    separators=(",", ":")
).encode("utf-8")
```

Other options:

| Format | Characteristics | Considerations |
| --- | --- | --- |
| JSON | Text-based, easy to debug, widely compatible | Payloads are usually larger than binary; must agree on numeric types, null, and schema |
| Protocol Buffers | Binary, explicit schema, supports field numbers and evolution | Requires schema/compiler or corresponding generated code |
| CBOR | Binary, supports rich data types and compact representation | Must agree on profile, limits, and canonicalization if needed |
| MessagePack | Binary, JSON-like data model | Must control extension types and application schema |
| Custom binary | Can be very compact and efficient | Must fully specify byte order, version, lengths, and compatibility |

Serialization is not encryption. If data requires confidentiality and authentication, use TLS or an appropriate protection mechanism; do not "encrypt" by reversing bytes or changing encodings.

## 10. Common Compatibility Bugs

| Bug | Symptom | Fix |
| --- | --- | --- |
| Two ends use different encodings | Vietnamese characters garbled or decode exceptions | Standardize on UTF-8 and decode strictly per protocol |
| Computing length by character count | Receiver under-reads payloads with multi-byte characters | Compute length after encoding into bytes |
| Mismatched big-endian/little-endian | Numbers decode to huge or wrong values | Standardize on network byte order and use `struct`/conversion helpers |
| Serializing native structs | Breaks across compilers, CPUs, or languages | Serialize field-by-field with defined widths and alignment |
| Decoding individual TCP chunks independently | UTF-8 sequence split across two reads | Frame first then decode, or use an incremental decoder |
| Assuming one `recv()` returns one record | Record truncated or multiple records stuck together | Use length prefix/delimiter and a read-exact loop |
| Unframed JSON | Parser does not know where a message ends | Use length prefix or NDJSON with a defined delimiter |
| Not validating length from peer | Oversized buffer allocation or out-of-bounds read | Set max frame size and validate before allocating |
| Changing schema without versioning | Old clients misinterpret fields | Define versioning and compatibility rules |

## 11. Schema Evolution and Compatibility

Network protocols often outlive a single application release. Clients and servers may be updated at different times, so schemas need evolution rules.

Useful principles:

- Include a version or schema identification mechanism when the structure is not self-describing.
- Do not change the meaning of an existing field while keeping the same identifier.
- In formats like Protocol Buffers, do not reuse removed field numbers for a different meaning.
- Define required fields, optional fields, and default values.
- Allow receivers to ignore unknown fields if the format and security policy permit.
- Test new clients against old servers and old clients against new servers.

Versioning must be designed from the start. Simply adding a field to a custom binary protocol without specifying how older parsers handle extensions can break compatibility.

## 12. Validating Input Data Before Deserializing

Data received from a socket is untrusted, even when the connection is encrypted. TLS authenticates and protects the channel per configuration, but it does not guarantee payloads match the schema or are safe for the parser.

Before deserializing or allocating memory:

1. Validate frame length and maximum size limits.
2. Validate version, message type, and required fields.
3. Validate integer ranges, enum values, and collection element counts.
4. Decode text using the specified encoding; reject invalid byte sequences if the protocol requires valid UTF-8.
5. Enforce depth, size, and parse-time limits for nested formats.
6. Verify authorization to perform the operation after parsing; successful parsing does not mean the request is permitted.

Do not use Python `pickle` to deserialize data from untrusted peers. Pickle can execute arbitrary behavior during unpickling; for network protocols, choose a data format with safe schema/semantics and validate contents.

## 13. Observing Bytes and Serialization When Troubleshooting

When payloads appear corrupted, inspect from lower layers upward:

1. **Packet/stream:** identify the correct TCP stream, sequence numbers, and received bytes.
2. **Framing:** verify the length prefix or delimiter is parsed properly.
3. **Byte order:** compare the hex bytes of numeric fields against expected values.
4. **Encoding:** verify the UTF-8 payload is valid and decoded properly.
5. **Serialization:** check version, field order, types, and schema.
6. **Application semantics:** verify parsed values make business sense.

For example, if a header declares a payload length of `0x00000020`, the four big-endian bytes must be `00 00 00 20`. If one side writes little-endian, the bytes become `20 00 00 00`, causing the receiver to interpret an enormous length and hang waiting for more data.

In Wireshark, use Follow TCP Stream to view the reassembled byte stream, switching the display to hex dump to inspect headers/payloads. If TLS is used, contents are encrypted; use application logging or authorized TLS key logging when troubleshooting.

On Linux:

```bash
# Capture TCP on the application port
sudo tcpdump -nn -i any 'tcp port 9000' -w serialization.pcap

# View sockets and connection states
ss -tnp
```

## 14. Key Takeaways

- Sockets transmit bytes; character encoding converts text into bytes and must be agreed upon by both ends.
- UTF-8 uses 1 to 4 bytes per Unicode code point; compute payload length after encoding.
- Network byte order is big-endian; do not rely on native CPU endianness.
- Serialization must define types, widths, byte order, encoding, schema, and versioning.
- TCP is a byte stream, so serialization does not create message boundaries by itself; length prefixes, delimiters, or other framing are required.
- JSON is a serialization format, not a solution for TCP framing.
- Validate frame length and data before allocating or deserializing; never deserialize `pickle` from untrusted peers.
- When troubleshooting, inspect byte stream, framing, byte order, encoding, schema, and application logic in order.
