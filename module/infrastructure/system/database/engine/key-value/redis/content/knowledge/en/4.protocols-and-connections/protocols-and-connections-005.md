# Text Encoding, Binary Data, and Size Limits in Redis

## 1. Why is this topic important?

Redis is a key-value data system. Applications routinely store usernames, JSON, tokens, thumbnail images, compressed payloads, session data, or messages from Redis Streams. These data types have different representations: some are UTF-8 text, while others are **arbitrary byte sequences**. When transmitting over the network, Redis needs to know how many bytes long the data is so it does not mistake payload content for protocol boundary markers.

For example, a Java string containing `"cà phê"` has 6 Unicode characters yet requires **8 bytes** when UTF-8 encoded. If an application computes length using character count instead of byte count to construct a Redis message, the server can read the boundary incorrectly. Conversely, an image or compressed payload may contain `0x00`, `0xFF`, or byte sequences resembling protocol line breaks. Redis still stores and returns them accurately if the client uses proper encoding and protocol framing.

This lesson belongs to the **Protocols and Connections** section of the Redis module and serves as a foundation for practicing Strings, Hashes, Sets, Sorted Sets, Streams, key design, caching, TTLs, and Java clients.

After this lesson, you will be able to:

1. Distinguish **characters**, **Unicode code points**, **bytes**, **encoding**, and **serialization**.
2. Explain why RESP delimits data by **byte length** and how Redis supports binary data.
3. Use UTF-8 consistently for text data; understand the risks of Unicode normalization or converting bytes into Strings.
4. Use a Java Redis client to write and read `byte[]` without altering the data.
5. Check size limits, large-data overhead, network buffers, and latency before choosing a storage approach.

## 2. Distinguishing data representation layers

Three layers easily confused when saying "Redis stores a string":

| Layer | Example | Who decides the meaning? |
|---|---|---|
| Logical value in the application | Name `"cà phê"`, order, PNG image, counter | Application data types and business logic |
| Byte sequence | UTF-8 of `"cà phê"` is `63 C3 A0 20 70 68 C3 AA` | Text encoder or serializer |
| RESP protocol frame | Length header, payload, `CRLF` delimiters | Redis client and Redis server |

Redis does not infer that bytes `C3 A0` mean "the letter à" or that a leading `89` byte means "a PNG image." That is decided by the application when creating and decoding content. A Redis String can contain UTF-8, compressed data, byte-encoded JSON, protobuf, or arbitrary data.

~~~mermaid
flowchart LR
    A["Application value<br/>String / object / byte[]"] --> B["Encoding / serialization"]
    B --> C["Byte sequence"]
    C --> D["RESP framed by bytes"]
    D --> E[("Redis stores bytes")]
    E --> F["RESP returns bytes"]
    F --> G["Decode / deserialize"]
    G --> H["Application value"]
~~~

There are two principles:

- **Encoding** turns text into bytes, e.g., UTF-8. **Decoding** turns bytes back into text using the same encoding.
- **Serialization** turns structures such as objects, lists, or records into transmittable/storable data, e.g., UTF-8 JSON, MessagePack, or Protocol Buffers. The serialization layer may use a text encoding, but it is not synonymous with encoding.

If one side writes UTF-8 JSON and the reader assumes protobuf, both can connect to Redis successfully yet still fail to decode the data.

## 3. How does RESP handle text and binary data?

### 3.1. RESP is a protocol frame, not UTF-8 by default

Redis clients typically communicate with Redis via **REdis Serialization Protocol (RESP)**. RESP2 and RESP3 have different reply types; for bulk/blob string data, the core rule remains **sending the payload length in bytes**.

In RESP2, a bulk string takes the form:

~~~text
$<byte-count>\r\n
<payload-bytes>\r\n
~~~

The `$` sign, ASCII digits, and `\r\n` are control elements. The byte count in the header specifies the exact number of data bytes between the two delimiters. The payload **is not split on NUL characters, commas, spaces, or newlines**.

For example, the command `SET blob <5 binary bytes>` sent in a RESP2 frame is represented in annotated form as:

~~~text
*3\r\n
$3\r\nSET\r\n
$4\r\nblob\r\n
$5\r\n\x00\xFF\x0A\x0D\x42\r\n
~~~

In the frame above:

- `*3` means the command array has three elements: `SET`, `blob`, and the value.
- `$3` and `$4` declare the 3 ASCII bytes of the command name and 4 bytes of the key `blob`, respectively.
- `$5` indicates the value consists of **5 bytes**: `00 FF 0A 0D 42` in hexadecimal.
- `\x00` and `\xFF` are the document's **byte notation**, not literal backslash, `x`, and digit characters sent on the wire.
- `\r\n` denotes the two bytes `0D 0A` of the outer frame wrapper. If the byte pair `0D 0A` appears **inside** the payload, Redis still reads the exact 5 bytes specified by the length and does not treat them as the end of the payload.

The lines above are broken up for readability; an actual message is a continuous stream of bytes. Therefore, assembling RESP manually using lengths from `String.length()` is error-prone. A reliable Redis client library handles framing and byte-length calculation.

### 3.2. Zero length vs. nonexistent key

"Empty value" and "no value" differ:

| State | Example string-type reply in RESP2 | Meaning |
|---|---|---|
| Empty value, 0 bytes long | `$0\r\n\r\n` | Key may exist and contain an empty string |
| Value of exactly 1 byte `00` | `$1\r\n\x00\r\n` | A single NUL byte, **not an empty string** |
| Key does not exist on `GET` | `$-1\r\n` | Null bulk string in RESP2 |

In RESP3, null has its own representation (`_\r\n`), while blob strings still use byte length. Negotiating `HELLO 3` with Redis and a RESP3-capable client does not automatically convert data stored in a key into UTF-8 text. An application must distinguish `null`, an empty byte array, and a byte array holding `0x00`.

### 3.3. Fields that must follow specific syntax

Even though String data supports arbitrary bytes, that does not mean **every argument** of every command accepts arbitrary bytes. Command names use tokens recognized by Redis (such as `GET`, `SET`), and element counts, offsets, expiration times, and sorted set scores must obey their respective syntax. For example:

- `SET key <byte[]>`: value can be any bytes.
- `INCR key`: value must represent a Redis-accepted integer; you cannot increment a PNG.
- `ZADD leaderboard 12.5 member`: score is parsed as a number; `member` can be binary data.
- `SET key value EX 60`: the `60` argument is a number of seconds, not arbitrary text.

RESP only guarantees **intact byte transmission**. The meaning and validation rules of each argument are determined by the Redis command.

## 4. Unicode, UTF-8, and data length

### 4.1. Visible characters do not equal byte count

Unicode defines code points; UTF-8 is a way to encode code points into bytes. UTF-8 uses 1 to 4 bytes per valid Unicode code point.

| Content | Code points | UTF-8 bytes | What to remember |
|---|---:|---:|---|
| `A` | 1 | 1 | ASCII uses 1 byte |
| `à` (U+00E0) | 1 | 2 | Accented characters can use multiple bytes |
| `cà phê` (precomposed NFC form) | 6 | 8 | 6 code points yet 8 bytes |
| `🧭` (U+1F9ED) | 1 | 4 | In Java UTF-16, `String.length()` returns 2 |
| Standalone `0xFF` byte | Not a valid UTF-8 string | 1 raw data byte | Must not be assumed to be a character |

In Java, `String.length()` returns the count of **UTF-16 code units**, not UTF-8 bytes, and is not guaranteed to match visible characters either. A visible character may combine multiple code points, such as a base letter plus combining diacritic or a composite emoji.

Example:

~~~java
import java.nio.charset.StandardCharsets;

String name = "cà phê";
System.out.println(name.length());                           // 6 (UTF-16 code units)
System.out.println(name.codePointCount(0, name.length()));     // 6 (code points)
System.out.println(name.getBytes(StandardCharsets.UTF_8).length); // 8 bytes

String compass = "🧭";
System.out.println(compass.length());                         // 2 (UTF-16 code units)
System.out.println(compass.codePointCount(0, compass.length())); // 1
System.out.println(compass.getBytes(StandardCharsets.UTF_8).length); // 4 bytes
~~~

At the Redis layer, `STRLEN` returns the **byte count** of a String value, not the letter count or visible character count. Do not use `STRLEN` output to count characters entered in a UI.

### 4.2. UTF-8 is an application convention, not something Redis enforces

A manageable practice is using **UTF-8 for all text fields**: usernames, JSON content, messages, and String/Hash/Stream fields carrying text semantics. All producers and consumers must share the same encoding convention.

Illustrative example on a UTF-8 configured terminal:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 SET lab:enc:text "cà phê"
redis-cli -h 127.0.0.1 -p 6379 GET lab:enc:text
redis-cli -h 127.0.0.1 -p 6379 STRLEN lab:enc:text
~~~

If the shell and `redis-cli` actually send the string `cà phê` in precomposed UTF-8 form as in the table, `STRLEN` will return `8`. Observed output may differ if the locale, terminal, or input method uses a different encoding or normalization form.

Redis stores **the exact bytes received**. If a client sends a string encoded in another charset, Redis does not automatically detect and convert it to UTF-8. If a client decodes using the wrong encoding, the application may display garbled characters (mojibake), such as forms resembling `cÃ  phÃª`.

### 4.3. Unicode normalization affects key equality

Two visually identical strings can be two different byte sequences:

- Precomposed `é`: U+00E9 → UTF-8 `C3 A9`.
- `e` + combining acute accent: U+0065 U+0301 → UTF-8 `65 CC 81`.

Redis compares key names at the byte level, **does not normalize Unicode, does not fold case, and does not treat these two spellings as the same key**. If a producer uses NFC while a consumer constructs NFD keys, `GET` can return null even though users see the same name.

When keys are derived from user-entered text:

1. Define a normalization rule for the **same business domain**, such as NFC.
2. Apply the rule consistently before UTF-8 encoding across all clients.
3. Separately specify rules for case sensitivity, leading/trailing whitespace, and Vietnamese diacritics. Unicode normalization **does not automatically resolve** these business rules.
4. Once data already exists, changing normalization rules requires a key migration, deduplication, and compatibility plan.

Java example normalizing to NFC:

~~~java
import java.text.Normalizer;
import java.nio.charset.StandardCharsets;

String userInput = "e\u0301"; // U+0065 and U+0301
String canonical = Normalizer.normalize(userInput, Normalizer.Form.NFC);
byte[] keyBytes = ("profile:" + canonical).getBytes(StandardCharsets.UTF_8);
~~~

In distributed systems, canonicalization rules must be agreed upon across all services, including non-Java services. When using Redis Cluster, key bytes also affect hash slot calculation, so encoding differences can route data to different slots.

## 5. Where does Redis support binary data?

### 5.1. Binary-safe keys and String values

**Binary-safe** means Redis recognizes byte-sequence boundaries by length, storing and returning even special bytes such as `00`, `0A`, `0D`, and `FF`. It does not rely on a `\0` string terminator like classic C APIs to decide where a Redis String ends.

Redis keys are also binary-safe. However, placing NUL or hard-to-display bytes inside keys causes inconvenience when inspecting via `redis-cli`, logs, Redis Insight, or admin tools. For business keys, readable names are usually preferable, for example:

~~~text
user:42:profile
session:v2:<opaque-token>
cache:product:sku-123
stream:orders
~~~

Prefixes, delimiters, and key formats should stay stable. Avoid embedding unsanitized user input directly into key names; use normalized IDs or validated identifiers instead.

### 5.2. Other data structures

| Redis structure | Where data bytes live | Distinctions to keep in mind |
|---|---|---|
| String | Key value | Can be text, encoded JSON, small image, protobuf, compressed data, etc. |
| Hash | Field names and field values | Fields/values are binary-safe; field count and total size still consume memory |
| List | List elements | Each element can be a binary payload |
| Set | Members | Member comparison is byte-based; two text representations with different bytes are two distinct members |
| Sorted Set | Members | Members are binary-safe; scores are interpreted by Redis as numbers |
| Streams | Fields and values in each entry | Fields/values are bytes; entry IDs have their own syntax and semantics |

Applications using multi-field structures must keep per-field formats consistent. For instance, `user:42` in a Hash might store `name` as UTF-8, `avatar` as binary, and `age` as text-encoded digits; do not apply a single `decodeUtf8` helper to all three.

### 5.3. Redis does not inherently know content types

Redis returns bytes without storing generic metadata indicating whether a value is UTF-8, Base64, gzip, or protobuf. Depending on the system, you can choose:

- Key-naming conventions, e.g., `user:<id>:profile:v2` holding UTF-8 JSON.
- Storing metadata in a Hash field or associated key, such as `format` and `schema_version`.
- Placing **magic bytes / a version header** inside binary payloads so decoders can identify format and version.

Example of an application payload with a conceptual header:

~~~text
[magic 2 bytes][version 1 byte][codec 1 byte][payload bytes...]
~~~

This is an **application-defined format**, not a Redis or RESP header. Redis only cares about all those bytes as the value. If using format versions, readers must check the version before decoding.

## 6. Working properly with byte[] in Java

### 6.1. Two API groups to distinguish

In Java, Redis clients like Jedis or Lettuce typically expose APIs operating on `String` (with a codec) and APIs operating on `byte[]` or buffers (binary). Choose the API based on data nature:

- If data is text: **encode as UTF-8 deliberately** and standardize codecs across clients.
- If data is binary: keep it as `byte[]`/buffers end-to-end; **do not pass it through `new String(bytes)`**.
- If data is an object: choose a structured, versioned, schema-backed serializer; do not rely on `toString()` to persist objects.

The example below uses **Jedis**'s binary API, assuming a test Redis runs at `127.0.0.1:6379` with no authentication required. Adjust connection settings to fit your environment.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import redis.clients.jedis.Jedis;

public class RedisBinaryRoundTrip {
    public static void main(String[] args) {
        byte[] key = "lab:binary:payload".getBytes(StandardCharsets.UTF_8);
        byte[] original = new byte[] {
            0x00, (byte) 0xFF, 0x0A, 0x0D, 0x42
        };

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, original);       // Write the exact 5-byte payload.
            byte[] restored = jedis.get(key);

            if (!Arrays.equals(original, restored)) {
                throw new IllegalStateException("Binary round trip failed");
            }

            System.out.println("Equal bytes: " + Arrays.equals(original, restored));
            System.out.println("Length: " + restored.length); // 5
            jedis.del(key);                  // Clean up practice key.
        }
    }
}
~~~

The example includes `0xFF`, which is not a valid standalone UTF-8 byte. `Arrays.equals` returning true demonstrates that the write/read path **in this example** preserves the byte sequence. If you forcibly turn `original` into a `String` via a UTF-8 decoder in character-replacement mode and then encode it back, `0xFF` can become the byte sequence for replacement character `U+FFFD`. At that point the data has been corrupted.

### 6.2. Intentional text encoding

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import redis.clients.jedis.Jedis;

public class RedisTextRoundTrip {
    public static void main(String[] args) {
        String text = Normalizer.normalize("cà phê", Normalizer.Form.NFC);
        byte[] key = "lab:utf8:message".getBytes(StandardCharsets.US_ASCII);
        byte[] payload = text.getBytes(StandardCharsets.UTF_8);

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, payload);
            byte[] restored = jedis.get(key);
            String decoded = new String(restored, StandardCharsets.UTF_8);

            System.out.println(decoded);         // cà phê
            System.out.println(payload.length);  // 8 bytes in NFC form
            jedis.del(key);
        }
    }
}
~~~

In systems handling untrusted data, `new String(bytes, UTF_8)` may replace invalid byte sequences with `` depending on decoding behavior. When invalid UTF-8 payloads must be rejected, use `CharsetDecoder` with `CodingErrorAction.REPORT` instead of silent replacement; also bound size before decoding to avoid excessive memory allocation.

### 6.3. A Redis connection does not dictate application codecs

RESP preserves bytes, yet **client codecs can change how an application views the data**. For instance, client A writes a key with a JSON serializer while client B reads the same key with a Java object serializer or UTF-8 codec: TCP and Redis both did their job, and the bug lies in the two sides' data agreement.

When using Spring Data Redis, inspect the serializers assigned to keys, values, hash keys, and hash values; these serializers can differ. When using Lettuce, check the active `RedisCodec`. When using Jedis, pick the right `String` or `byte[]` overload. Never assume all Java libraries, versions, or configurations default to the same charset/serializer.

## 7. Size limits: which bytes are capped?

### 7.1. Limits for Redis Strings and keys

For standard Redis, documentation and default configuration commonly state a **512 MiB (536,870,912 bytes)** limit for a String value and a matching limit for key size. Redis does not allow a single payload to grow unboundedly merely because the host has RAM remaining. Actual limits also depend on the running version and configuration.

At the RESP layer, Redis has the `proto-max-bulk-len` parameter to cap the maximum size of **a single bulk request argument**; the common default is `512mb`. Depending on version, other limits at the data-type or buffer layer may also apply. Do not assume that raising a single protocol setting automatically makes a Redis String support arbitrarily larger sizes.

When permitted, inspect the actual configuration:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET proto-max-bulk-len
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory
redis-cli -h 127.0.0.1 -p 6379 INFO memory
~~~

Not every account has `CONFIG GET` permission. Published configuration limits are operational boundaries, **not design targets for value sizes**. Cache or queue systems should generally cap payloads far below the technical ceiling, based on latency, throughput, and recovery capability.

### 7.2. Distinguishing value limits from resource limits

| Limit type | Impact | Verification / mitigation |
|---|---|---|
| Size of one String or key | A value/key cannot be infinitely long | Check version docs, measure bytes before writing |
| `proto-max-bulk-len` | Caps size of one bulk argument over the protocol | Inspect setting; do not raise the ceiling arbitrarily |
| Connected client query buffer | Oversized or bursty requests consume RAM and hit buffer limits | Monitor client/query buffers, bound request sizes |
| Connection output buffer | Returning huge replies or slow-reading clients builds up memory and triggers disconnection | Bound results per request, monitor output buffers |
| `maxmemory` and eviction policy | Server-wide memory pressure; writes may be rejected or keys evicted depending on policy | Watch `INFO memory`, policy, and eviction rate |
| Network/CPU capacity | Large values increase serialization, copying, transmission, and encryption/decryption cost | Monitor p95/p99, throughput, bandwidth, and CPU |
| RDB/AOF/replication | Large objects can increase persistence work and replication traffic | Check snapshot time, AOF, and replication lag |

**`512 MiB` is not Redis's total capacity**, nor does it mean commands should routinely send payloads anywhere near 512 MiB. Structures such as Hashes, Lists, Sets, Sorted Sets, and Streams can hold many elements; total cost depends on element count, element sizes, and how Redis represents them in memory.

### 7.3. Measuring byte size before writing

For a Redis String:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 STRLEN lab:enc:text
redis-cli -h 127.0.0.1 -p 6379 MEMORY USAGE lab:enc:text
~~~

- `STRLEN`: **logical length of a String value in bytes**. An empty value has length 0.
- `MEMORY USAGE`: estimated memory consumed by the key and associated data as allocated and represented by Redis; includes overhead so it does not equal `STRLEN`.
- `HSTRLEN hash field`: **byte** size of a Hash field's value, when measuring a single field.
- `GET`: if a value is huge, fetching the entire value just to "check" it creates load and affects other connections.

For large data, measure size at the **producer** before writing and emit expected byte sizes to metrics; do not repeatedly run `GET` and count on the client just to inspect sizes.

### 7.4. How do Base64, JSON, and compression affect size?

| Representation | Advantages | Costs and limits |
|---|---|---|
| Raw bytes | No size expansion from text encoding | Text tools struggle to render; requires binary-safe APIs |
| UTF-8 | Compact for text and JSON, supports multiple languages | Byte length differs from character count; requires matching codecs |
| Base64 | Turns any bytes into ASCII characters, handy for text-only pipelines | Expands data by roughly 33% before outer wrappers; requires decoding on read |
| UTF-8 JSON | Easy to inspect and interoperable across languages | Field names, escaping, and structure add overhead; JSON cannot embed raw binary directly |
| Compression like gzip/zstd | Can shrink suitable payloads | Costs CPU; output bytes are binary; already-compressed data/images may not shrink meaningfully |

Base64 encodes `n` bytes into `4 × ceil(n/3)` ASCII characters (excluding line breaks if added by a formatter). For example, 3 bytes become 4 characters; 12 MiB becomes about 16 MiB before wrapping inside JSON or another protocol. Base64 **is not security encryption**.

Compressing or decompressing large payloads requires bounding **decompressed** size and validating formats to prevent excessive memory allocation. For sensitive payloads, TLS protects data in transit; security of data stored in Redis must be designed around access policies, encryption keys, and infrastructure, not Base64.

## 8. Performance consequences of large values and replies

Redis executes many commands along an optimized sequential execution path. One large key or value does not necessarily slow down every operation, yet commands that process or return **large volumes of data** can significantly raise latency for other connections. For example:

- `GET`ting a payload of tens of MiB forces the client to receive, allocate, and decode many bytes; reply transmission cost can be high.
- `HGETALL` on a Hash with very many fields, `SMEMBERS` on a large Set, or `LRANGE key 0 -1` on a long List produces huge replies.
- `MGET` across hundreds of keys holding large values easily inflates total response size.
- Overly large pipelines cut round trips yet can pile up requests/replies and create buffer pressure.
- Redis Streams can be read in batches; design `XREAD`/`XREADGROUP` with suitable `COUNT` limits to bound data per read.

Thus, **binary-safe does not mean performance-free**. Bound key/value sizes to match business needs, cap element counts in queries, paginate/batch, set TTLs, and consider placing large files in object storage while storing only metadata or reference paths in Redis.

A 50 MiB value may require extra copies on the client during serialization, extra bytes in network buffers, and bytes in replication/persistence components. Actual memory and I/O costs exceed the measured payload size alone.

## 9. Error handling and diagnosing corrupted data

| Symptom | Common cause | How to inspect |
|---|---|---|
| Accented letters display as `cÃ  phÃª` or `` | Producer/consumer use different codecs, or UTF-8 bytes were decoded wrongly | Log chosen encoding; compare hex bytes before write and after read |
| `GET` returns null though key "looks identical" | Key names differ in bytes, Unicode normalization differs, wrong key prefix, database, or instance | Compare key bytes on both sides; verify host/port/database |
| Binary containing `0x00` gets truncated | An application layer or FFI treats data as NUL-terminated C strings | Check length and `byte[]` at API boundaries |
| Binary bytes change after reading | Passed through `String` and an inappropriate decoder | Use binary API and `Arrays.equals` against original payload |
| `STRLEN` differs from visible character count | UTF-8 uses multi-byte sequences or combining characters | Count UTF-8 bytes, code points, and UTF-16 units separately |
| `ERR Protocol error` when writing a custom client | Wrong bulk argument length or `CRLF` offset | Inspect RESP frames **by byte**, especially for Unicode data |
| Client errors on oversized values | Exceeded protocol/server limits, timeout, memory, or output buffer | Check byte length, configuration, and server/client logs |
| Redis write fails under memory shortage | Hit `maxmemory` policy / OOM state | Check `INFO memory`, eviction policy, and consumption |

Note on `redis-cli`: display modes may add quotes/escapes for readability or emit raw bytes; `redis-cli --raw` may output control bytes and invalid sequences per terminal encoding. Do not use a terminal to verify arbitrary binary data. To inspect accurately, use a client API returning `byte[]` and compare byte-for-byte, or use a hex dump tool in a controlled practice environment.

Do not print entire secrets, tokens, session IDs, or personal data payloads to logs just to debug encoding. Logging size, format, version, and checksums where appropriate is much safer.

## 10. Step-by-step hands-on exercises

### Exercise 1 — Observing character count vs. byte count

1. On a UTF-8 capable terminal, use `redis-cli` to write `cà phê` to a dedicated key.
2. Use `GET` to view content and `STRLEN` to check byte size.
3. In Java, compare `String.length()`, `codePointCount(...)`, and `getBytes(UTF_8).length` on the same string.
4. Explain why `STRLEN` does not return 6 in the NFC example.

~~~bash
redis-cli SET lab:enc:practice "cà phê"
redis-cli GET lab:enc:practice
redis-cli STRLEN lab:enc:practice
redis-cli DEL lab:enc:practice
~~~

**Expected:** if the environment sends precomposed NFC UTF-8, `STRLEN` outputs 8. Otherwise, first check how the terminal inputs/encodes the string before concluding Redis corrupted the text.

### Exercise 2 — Testing round-trip with non-UTF-8 bytes

Use the `RedisBinaryRoundTrip` program from Section 6 to write a value with bytes `00 FF 0A 0D 42`, read it back as `byte[]`, and compare with `Arrays.equals`. Then try appending `0x00` at the end of the payload and verify both length and contents remain intact. Do not cast the byte array to `String` in the write/read path.

**Expected:** retrieved binary data must match original bytes, including NUL or newline bytes.

### Exercise 3 — Two visually identical key names

Create two `é` strings, one in NFC and one in NFD, and write them via the byte API under the same prefix. Use `Arrays.equals(keyNfc, keyNfd)` to see that their bytes differ; read each key back using the exact byte sequence written. Next, normalize both to NFC and verify they yield identical byte sequences.

**Question:** what happens if one Java service normalizes while another service does not, especially for cache keys or Redis Cluster?

### Exercise 4 — Choosing a payload storage strategy

Suppose an API wants to cache a 10 KiB JSON response, a 200 KiB thumbnail, and a 30 MiB video. Determine:

- Which data should be UTF-8 encoded and which should stay binary.
- Which cases need schema versioning, TTLs, and size limits.
- Which case should consider object storage instead of storing the raw file in Redis.
- How request/response limits, Base64 overhead, p99 latency, and cache-miss behavior should be evaluated.

## 11. Self-check questions

1. Why can Redis store `0x00` or `0xFF` bytes inside a String without mistaking them for an end-of-value marker?
2. For `"🧭"`, why does Java's `String.length()` return 2 while UTF-8 requires 4 bytes? What happens if 2 is used as the RESP bulk length?
3. Does Redis automatically convert string bytes from NFD to NFC on write or read? Why does this affect key names and hash slots?
4. When using `byte[]` to hold an image, why can converting through `new String(bytes, UTF_8)` and re-encoding corrupt the image?
5. How do `STRLEN` and `MEMORY USAGE` measure two different quantities?
6. Does Base64 increase the value size limit or secure the data? What is Base64's impact on size?
7. Why does the fact that a Redis String can hold very large payloads not mean applications should place large videos directly in Redis?
8. Describe how to troubleshoot a mojibake issue when the Redis server is healthy and `PING` still returns `PONG`.

**Takeaway:** RESP transmits data by **byte length**, Redis stores **byte sequences**, and encoding/serialization is a **contract between applications**. To use Redis reliably, apply UTF-8 consistently for text, keep binary intact, normalize keys by convention, measure bytes instead of characters, and enforce size limits suited to actual resources.
