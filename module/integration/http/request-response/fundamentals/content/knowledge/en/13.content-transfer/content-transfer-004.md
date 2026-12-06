# Distinguishing a Transport Chunk from a Business Data Record

## 1. Core question: when the server sends one chunk, does the client receive one record?

Suppose an API emits order status updates. On the server side there are two records:

```text
{"id":1,"status":"created"}
{"id":2,"status":"paid"}
```

You see two JSON lines and assume the server will send **two HTTP chunks**, each containing one line. That assumption carries **no guarantee**. The HTTP layer can split content based on buffer size, flush timing, or connection conditions. One chunk may contain **half a record**, **multiple records**, or even **half a UTF-8 character**. Conversely, one record may span multiple chunks.

Two questions must be kept separate:

1. **Transport chunk:** a portion of bytes sent or received in one batch by a transport or framing layer. In HTTP/1.1 with `Transfer-Encoding: chunked`, each chunk declares its own byte length.
2. **Business record:** a unit of data meaningful to the application, defined by contract and separated according to a **content format** such as JSON Lines, CSV, SSE, length-prefixed protobuf, or a custom application protocol.

> **Most important rule:** there is no **1 chunk = 1 record** relationship unless an **application-layer contract** explicitly defines and guarantees it. The HTTP directive `Transfer-Encoding: chunked` does **not** create a business record format.

This lesson belongs to the **Content Transfer** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Its focus is learning to read the HTTP request–response journey across URLs, methods, statuses, headers, bodies, protocol versions, and connections; and consequently avoiding bugs during streaming, caching, redirects, content negotiation, or mid-data transport interruptions.

### Learning objectives

After completing this lesson, you can:

- Explain the differences among a **TCP read**, an **HTTP/1.1 chunk**, an **HTTP/2/3 DATA frame**, **body content**, and an **application record**.
- Prove at the byte level that one record can span multiple chunks and one chunk can contain multiple records.
- Read a `Transfer-Encoding: chunked` byte stream and reconstruct content **before** parsing records.
- Write a streaming NDJSON consumer without relying on buffer sizes or the number of `read()` calls.
- Distinguish JSON Lines newlines, quoted CSV fields, blank-line separators between SSE events, and multipart boundaries.
- Handle UTF-8 split across buffers, incomplete bodies, record size limits, and retry failures.

## 2. Layer map: do not place boundaries in the wrong layer

```mermaid
flowchart TD
    A["Resource / business domain: orders, events, records"] --> B["Representation: JSONL, CSV, SSE, multipart, protobuf..."]
    B --> C["HTTP content: byte sequence of the representation"]
    C --> D["HTTP/1.1 message framing: Content-Length / chunked / other rules"]
    D --> E["HTTP/1.1 over TCP (+ TLS if HTTPS)"]
    E --> F["Receiver strips framing to recover content bytes"]
    F --> G["Decode content coding and charset"]
    G --> H["Parser per application contract"]
    H --> I["Record validated and processed by business logic"]
```

These are **semantic** interaction layers, not a mandatory implementation blueprint requiring every step to be a separate component. A framework may perform multiple steps inside the library.

| Layer | Unit under consideration | Who decides the boundary? | Can it cut across a record? |
|---|---|---|---|
| TCP | Byte stream, segment, read buffer | TCP, OS, network, buffer size | **Yes** |
| TLS | Record protecting byte stream | TLS stack | **Yes** |
| HTTP/1.1 chunked | Chunk with hex chunk-size | HTTP sender / parser | **Yes** |
| HTTP/2 | DATA frame on each stream | HTTP/2 framing | **Yes** |
| HTTP/3 | DATA frame / QUIC stream | HTTP/3 and QUIC framing | **Yes** |
| Application content | JSONL line, CSV row, SSE event, length-prefixed record | **Data contract** | **This is the actual record boundary** |

Never deduce backward from "I called `out.write()` twice" to "there will be two TCP packets, two HTTP chunks, or two JSON records at the client." Lower layers can buffer, split, and coalesce data.

## 3. Recap of chunked syntax in HTTP/1.1

In HTTP/1.1, if the sender emits:

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson
Transfer-Encoding: chunked

7
{"id":1
8
}
{"id":
3
2}
0

```

then the Markdown display **is not a reliable byte-for-byte representation**: line breaks can blur which line break is a chunk separator and which is a content newline byte. To analyze accurately, use escaped byte notation:

```text
7\r\n{"id":1\r\n8\r\n}\n{"id":\r\n3\r\n2}\n\r\n0\r\n\r\n
```

Here:

- `7`, `8`, `3` are **hexadecimal chunk sizes**, corresponding to 7, 8, and 3 bytes.
- `\r\n` surrounding chunk-size and chunk-data is **HTTP framing syntax**.
- `\n` appearing **inside chunk-data** after `}` is the real newline of **JSON Lines**.
- `0\r\n\r\n` is the zero-sized last chunk and empty trailer section: the HTTP body is finished.

**Do not equate the two kinds of newlines:**

- Chunk framing CRLF: HTTP-layer metadata, stripped during dechunking.
- NDJSON LF: **content byte**, preserved after dechunking and used by the JSONL parser to split records.

Logically, an ordinary chunk is:

```text
<chunk-size-hex>[;extension] CRLF
<exact N bytes chunk-data> CRLF
```

Following the chunks are the 0 last chunk, trailer fields if any, and an empty line. Chunk-size **counts octets**, not Unicode characters or records.

## 4. Decoding an exact sample: two records across three chunks

Let's pick two minimal JSON Lines, all ASCII:

```text
{"id":1}\n
{"id":2}\n
```

Each record consists of 8 JSON bytes and **one LF byte** ending the line, totaling **9 bytes/record**. Reassembled body content is **18 bytes**:

```text
{"id":1}\n{"id":2}\n
```

Suppose the HTTP/1.1 sender splits the 18 content bytes into three chunks:

| Chunk | chunk-data string (`\n` denotes LF byte) | Data bytes | Hex chunk-size | What is visible at the application layer |
|---|---|---:|---|---|
| 1 | `{"id":1` | 7 | `7` | **Incomplete** record 1 |
| 2 | `}\n{"id":` | 8 | `8` | Completes record 1, starts record 2 |
| 3 | `2}\n` | 3 | `3` | Completes record 2 |

**Full chunked byte stream** (escaped notation, not dechunked body text):

```text
7\r\n{"id":1\r\n8\r\n}\n{"id":\r\n3\r\n2}\n\r\n0\r\n\r\n
```

Byte-by-byte breakdown:

| HTTP/1.1 part | Byte count |
|---|---:|
| `7\r\n` + 7 data bytes + `\r\n` | 3 + 7 + 2 = 12 |
| `8\r\n` + 8 data bytes + `\r\n` | 3 + 8 + 2 = 13 |
| `3\r\n` + 3 data bytes + `\r\n` | 3 + 3 + 2 = 8 |
| Terminating `0\r\n\r\n` | 5 |
| **Total transfer-coded body bytes** | **38** |
| **Content bytes after dechunking** | **18** |
| **Business record count** | **2** |

**Empirical conclusion:** 3 chunks hold 2 records and produce 38 wire bytes in the transfer-coded body, yet the NDJSON parser only needs the **18 content bytes** to extract two records. Headers/status line are **not** included in 38; other HTTP/TCP/TLS overhead is not counted here either.

## 5. One chunk containing multiple records; one record spanning multiple chunks

There is no fixed mapping between chunk count and record count.

### Case A: two records in one chunk

The sender can transmit a single chunk with **18 content bytes**:

```text
12\r\n{"id":1}\n{"id":2}\n\r\n0\r\n\r\n
```

`12` (hex) equals **18** (decimal). The dechunking client receives two lines. **One chunk, two records.**

### Case B: one record spanning two chunks

Content is just:

```text
{"id":1}\n
```

The sender splits it into:

```text
4\r\n{"id\r\n5\r\n":1}\n\r\n0\r\n\r\n
```

Chunk 1 holds `{"id` (4 bytes); chunk 2 holds `":1}\n` (5 bytes). The total 9 content bytes form **one** record. You must not try to parse chunk 1 as standalone JSON.

### Case C: no complete record in any initial chunk

A long record may be split across hundreds of chunks or socket reads. The record parser must **accumulate enough bytes per delimiter/schema** before parsing, while enforcing bounds to avoid holding unbounded data.

| Data received in one read | Correct behavior |
|---|---|
| Half a JSON object | Retain incomplete portion; **do not parse yet** |
| One object + newline + start of another object | Emit completed record; retain remainder |
| Multiple complete JSON lines | Can emit multiple records in **one read** |
| Just the newline of the just-completed record | Emit the record as soon as the delimiter is confirmed |
| EOF while partial data remains | Handle per contract: accept final record without LF **if complete and permitted**, or report error |

## 6. Why is a socket `read()` also not one chunk?

HTTP/1.1 runs over TCP, a **byte stream that does not preserve write boundaries**. Example:

```mermaid
sequenceDiagram
    participant P as HTTP sender
    participant T as TCP + TLS + network
    participant R as Socket / HTTP reader
    P->>T: Chunk 1 (7 data bytes)
    P->>T: Chunk 2 (8 data bytes)
    P->>T: Chunk 3 (3 data bytes)
    T-->>R: Read A: part of chunk 1
    T-->>R: Read B: remainder of chunk 1 + chunk 2
    T-->>R: Read C: chunk 3 + last chunk
```

The diagram only illustrates one possibility. Boundaries can be split or coalesced in many other ways, even when the sending application calls `write()` and `flush()`.

### Comparing three kinds of "batches"

| Term | Technical meaning | What it does not promise |
|---|---|---|
| **TCP packet/segment** | Network transport unit | Does not promise containing exact one chunk |
| **HTTP/1.1 chunk** | Content portion framed by size + CRLF | Does not promise exact one JSON/CSV/SSE record |
| **Buffer from `InputStream.read()`** | Currently available bytes returned by API in a read | Does not promise starting/ending at a chunk or record |

Ordinary HTTP libraries also **dechunk automatically**. Body-processing code in Java `HttpClient` or browser `fetch()` normally **never sees chunk-size lines**, receiving only content bytes through a stream. Thus seeing application code "receive buffers A, B, C" does not reveal how many HTTP chunks the server actually produced.

## 7. Unicode: a chunk can split mid-way through a UTF-8 character

Suppose text content is `Sổ`. When UTF-8 encoded, it consists of:

```text
S   = 53
ổ   = E1 BB 95
Total = 4 bytes: 53 E1 BB 95
```

The sender is allowed to split content bytes:

| Chunk | Hex data | Meaning |
|---|---|---|
| 1 | `53 E1` | `S` and the **first byte** of `ổ` |
| 2 | `BB 95` | The remaining two bytes of `ổ` |

After dechunking, the UTF-8 decoder must reassemble `53 E1 BB 95` before rendering the string `Sổ`. Creating an independent String from each chunk would turn the incomplete `E1` byte into replacement characters or throw an exception.

**Right:** use a **stateful UTF-8 decoder** across buffers, or accumulate complete record bytes before decoding. **Wrong:** treat every received `byte[]` slice as a complete UTF-8 string.

In Java, `InputStreamReader(..., StandardCharsets.UTF_8)` maintains a stateful decoder across reads. In browsers, `TextDecoder.decode(value, {stream: true})` or `TextDecoderStream` is suitable when reading byte chunks.

Also distinguish **Unicode code point**, **UTF-16 code unit**, and **UTF-8 byte**: `String.length()` in Java or `string.length` in JavaScript must not be used to determine HTTP chunk sizes or content byte counts.

## 8. Record contract: JSON Lines/NDJSON differs from a JSON array

The following two representations have different purposes and boundaries.

### JSON array: a single JSON document

```json
[
  {"id": 1},
  {"id": 2}
]
```

The entire body is **one JSON document**. Newlines and whitespace are permitted in JSON syntax and **do not** identify independent records. An application may use a streaming JSON parser to read array elements if the parser supports it, yet it must not split by LF to extract objects.

### JSON Lines/NDJSON: one JSON value per line

```text
{"id":1}
{"id":2}
```

In an NDJSON contract, each newline-terminated line is a separate JSON text. A common media type is `application/x-ndjson`; the API should clearly publish the format and schema rather than assuming every `application/json` is NDJSON.

| Criterion | JSON array | NDJSON/JSON Lines |
|---|---|---|
| Content unit | One JSON document containing an array | Each line is one JSON value |
| Record separator | Element structure inside JSON array | LF or CRLF per published convention |
| Can be processed incrementally? | Yes, using a syntax-aware streaming JSON parser | Easier with line parser and schema |
| Can each HTTP chunk be parsed independently? | No | **Also no** |
| Can represent objects containing escaped newlines? | Yes | Yes, newlines **inside JSON strings must be escaped** |

Inside a JSON string, the notation `"line1\nline2"` in JSON text actually consists of **two escape characters** `\` and `n`, not a literal LF byte used to separate records. Conversely, a literal newline **outside** JSON text can serve as an NDJSON delimiter.

### Does the last record require a newline?

JSON Lines variants have different conventions. JSON Lines recommends terminating the last line with LF, though it often allows a final JSON value without a trailing newline if it is complete. **The API contract must choose explicitly**: accept a final record without a delimiter, or only accept records terminated by LF. If the connection drops abnormally before HTTP framing finishes, a record that looks valid **is not enough to prove the entire response succeeded**.

## 9. CSV: a newline does not necessarily end a record

CSV is generally line-oriented data, yet **a field enclosed in double quotes may contain CRLF or LF** depending on the CSV dialect. Example:

```csv
id,description,amount
1,"Giao tại kho
cửa hàng số 2",120000
2,"Giao tận nhà",90000
```

This snippet represents a **header + two data records**, even though more than three physical lines are visible. Splitting with `split("\n")` and treating every line as a CSV record will corrupt the data.

Separation layers:

1. HTTP parser dechunks to produce content bytes.
2. Charset decoder converts bytes to text per encoding.
3. **Dialect-accurate CSV parser** handles `"`, commas, escapes, CRLF, and quoted fields.
4. Application validates columns `id`, `description`, `amount` against the schema.

**Do not build a CSV parser using only `readLine()`** when the contract allows newlines inside quoted fields. Use a proper CSV parser library; HTTP chunk boundaries cannot fix this mistake.

## 10. SSE: events separated by blank lines, not by chunks

Server-Sent Events (SSE) has response content type `text/event-stream`:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

[actual chunked-encoded SSE bytes]
```

The line in square brackets is only a comment, **not valid chunked data on the wire**. After dechunking, the client might receive:

```text
id: 101
event: progress
data: {"jobId":"J-42","progress":35}

id: 102
event: completed
data: {"jobId":"J-42","resultUrl":"/reports/R-42"}

```

In SSE, a **blank line** terminates an event; consecutive `data:` lines can be concatenated into the payload of the **same event** per SSE rules. One HTTP chunk might contain half a `data:` line, two events, or more. The entire sequence of SSE events can still reside inside **one long-lived HTTP response**.

### Easy misconceptions with SSE

- **One SSE event ≠ one HTTP chunk.**
- **One event ID ≠ one chunk ID.** Event IDs assist application-layer reconnect/resume if the server retains replayable data.
- `\n\n` separating events is **SSE content**, not the `0\r\n\r\n` last chunk.
- Lines beginning with `:` may be comments/heartbeats; they are not business records.
- Browser `EventSource` parses event streams per the SSE format, which is more convenient than manually splitting `fetch()` chunks.

If you need event replay after reconnects, the backend must persist events or sufficient state to recover. Chunked **does not automatically guarantee** delivery, replay, or exactly-once semantics.

## 11. Multipart: boundaries separate content parts, not message end

For form file uploads, you may encounter:

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Content-Type: multipart/form-data; boundary=BOUNDARY123
Transfer-Encoding: chunked

[chunked-encoded multipart body]
```

The multipart body **after dechunking** contains delimiters such as:

```text
--BOUNDARY123\r\n
Content-Disposition: form-data; name="title"\r\n
\r\n
Bao cao\r\n
--BOUNDARY123\r\n
Content-Disposition: form-data; name="file"; filename="a.csv"\r\n
Content-Type: text/csv\r\n
\r\n
id,amount\r\n
1,120000\r\n
--BOUNDARY123--\r\n
```

This is an **escaped-notation illustration** showing CRLF bytes and multipart parts. A boundary may span multiple HTTP chunks or socket buffers. A multipart parser must accumulate bytes properly and apply boundary/per-part header rules rather than assuming "one read per part."

**Two distinct termination levels:**

- `--BOUNDARY123--` ends the multipart sections **at the media-type layer**.
- Last HTTP chunk `0\r\n\r\n` ends the body **per HTTP/1.1 transfer coding**.

This also applies to `multipart/byteranges` in `206 Partial Content` responses. Multipart boundaries do not replace `Content-Length`, chunked, or stream boundaries for the HTTP version.

## 12. Binary formats: a record's length prefix still differs from chunk-size

Not every streaming system uses newlines. An application might define a record as:

```text
[record_length: 4 bytes big-endian][record_payload: record_length bytes]
[record_length: 4 bytes big-endian][record_payload: record_length bytes]
...
```

This is an **illustrative application format**, not how HTTP/1.1 marks chunks. It can be carried inside an arbitrarily long HTTP body, over HTTP/1.1 chunked or HTTP/2–3 DATA frames.

For instance, three bytes of the record prefix may land in buffer A, while the fourth prefix byte and part of the payload land in buffer B. The application parser must hold state until it reads all **4 prefix bytes**, and only then determine how many payload bytes to read. It must never confuse the prefix with HTTP chunk-size.

### Distinguishing three length numbers

| Number | Unit | What does it determine? |
|---|---|---|
| `Content-Length: N` | Content bytes of the HTTP message per rules | Content length of the **entire HTTP message** |
| Chunk-size `A` | 10 bytes of one HTTP/1.1 chunk | Length of **one chunk-data** |
| Record length prefix `0000000A` | 10 payload bytes of **one application-defined record** | Length of **one application record** |

The three numbers might coincide in a lucky example, yet they have **no mandatory protocol relationship**.

## 13. HTTP/2 and HTTP/3: a "DATA frame" is also not a record

HTTP/2 and HTTP/3 use the same HTTP semantics (method, status, headers, content), yet **do not use `Transfer-Encoding: chunked`** for framing.

| Criterion | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Content carrier | Chunked or other framing | DATA frames on a stream | DATA frames inside a QUIC request stream |
| End marker | Last chunk / CL / some close-delimited responses | `END_STREAM` and frame rules | Valid QUIC stream termination |
| Has hex chunk-size? | Yes when using chunked | **No** | **No** |
| One frame/chunk equals one business record? | **No** | **No** | **No** |
| What dictates record format? | NDJSON, CSV, SSE, protobuf... | Still the same application format | Still the same application format |

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS: GET /v1/orders/stream, END_STREAM
    S-->>C: HEADERS: 200, content-type: application/x-ndjson
    S-->>C: DATA frame A: part of record 1
    S-->>C: DATA frame B: end of record 1 and start of record 2
    S-->>C: DATA frame C: end of record 2, END_STREAM
    Note over C: Reassemble content then parse 2 NDJSON records
```

In HTTP/3, QUIC has independent streams; TCP packets or QUIC packets still **do not determine record boundaries**. A gateway may receive HTTP/2 and forward HTTP/1.1 using chunked: the upstream chunk boundaries may differ completely from how the origin server framed its DATA frames.

**Consequence:** business logic must not depend on underlying framing boundaries if it needs to work reliably across HTTP/1.1, HTTP/2, HTTP/3, reverse proxies, and CDNs.

## 14. Proper parser architecture: decouple transport adapter from record decoder

A resilient stream consumer design can separate three responsibilities:

```mermaid
flowchart LR
    A["HTTP client / library"] -->|"content bytes after dechunk, stream-end"| B["Media-type record framer"]
    B -->|"complete record bytes or text"| C["Schema parser/validator"]
    C --> D["Business handler"]
    A --> E["HTTP status, headers, network errors"]
    E --> F["Retry/resume/monitoring"]
```

- **HTTP client/library**: resolves Content-Length/chunked/END_STREAM, verifies message completeness, provides status/headers and content bytes.
- **Record framer**: depending on content, buffers partial records, finds newline delimiters, parses CSV quoted fields, or reads length prefixes.
- **Schema parser**: verifies each record matches JSON/schema/types, independent of how the network fragmented it.
- **Business handler**: updates data with appropriate transaction and deduplication policies.

This principle avoids both extremes: **parsing each buffer independently** and **buffering an entire huge body into RAM before processing**.

### What must a stateful decoder track?

For UTF-8 NDJSON, at minimum it needs:

1. Remaining bytes/chars not yet closed by a newline.
2. UTF-8 decoder state when decoding across separate buffers.
3. Total byte/record counts and resource limits.
4. Whether the HTTP stream ended validly or was aborted.
5. Offset, record ID, or checkpoint if business logic requires safe recovery.

## 15. Java: reading NDJSON line by line without depending on HTTP chunks

The Java 11+ snippet below uses `HttpClient`, receiving content as an `InputStream` whose framing has already been handled by the HTTP stack. `BufferedReader`/`InputStreamReader` preserves state when UTF-8 bytes and lines span across reads.

```java
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class NdjsonStreamClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/orders/stream"))
            .timeout(Duration.ofSeconds(30))
            .header("Accept", "application/x-ndjson")
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

        if (response.statusCode() != 200) {
            try (InputStream ignored = response.body()) {
                throw new IllegalStateException(
                    "HTTP status: " + response.statusCode());
            }
        }

        try (InputStream stream = response.body();
             BufferedReader reader = new BufferedReader(
                 new InputStreamReader(stream, StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isEmpty()) {
                    throw new IllegalArgumentException("NDJSON: empty line");
                }
                // In production: JSON parse + schema validation per line.
                System.out.println("NDJSON record: " + line);
            }
        }
    }
}
```

**Significance of the example:**

- `BodyHandlers.ofInputStream()` does not force the client to wait for the entire body before starting to read.
- `BufferedReader.readLine()` returns content lines, **not HTTP chunks**; one line may take multiple reads beneath the HTTP stack.
- `InputStreamReader` handles UTF-8 bytes of one character falling across two different buffers.
- This example assumes an **NDJSON format published by the API**; the code only prints lines and **does not yet parse actual JSON**.

**Sample limitations:** `readLine()` can accumulate an arbitrarily long line, unsuitable for untrusted data without bounds; real applications need a **bounded record reader**. If the API requires every record to end with LF, `readLine()` alone cannot distinguish a final record missing LF from a valid completion — appropriate policies and a byte-level reader are needed. For long-lived streams, request timeouts may need redesigning instead of a fixed 30-second timeout.

The domain `api.shop.example` is a documentation domain, not a live service. Do not run examples against production without understanding the contract, permissions, and the meaning of each event/record.

## 16. Java: when you need byte-level control and per-record limits

If you need to check exact LF delimiters and cap **bytes per record**, you can build a record framer on top of `InputStream`. The following standard Java example operates on a **dechunked content stream**:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class BoundedNdjsonReader {
    private static final int MAX_RECORD_BYTES = 64 * 1024;

    public static void readRecords(InputStream input) throws IOException {
        ByteArrayOutputStream record = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        int count;
        while ((count = input.read(buffer)) != -1) {
            for (int i = 0; i < count; i++) {
                int b = buffer[i] & 0xff;
                if (b == 10) { // LF: ends one record per contract
                    emitRecord(record.toByteArray());
                    record.reset();
                } else {
                    if (record.size() >= MAX_RECORD_BYTES) {
                        throw new IOException("NDJSON record exceeds limit");
                    }
                    record.write(b);
                }
            }
        }
        if (record.size() > 0) {
            // This example contract requires every record to end with LF.
            throw new IOException("Final record missing LF");
        }
    }

    private static void emitRecord(byte[] raw) throws IOException {
        int len = raw.length;
        if (len > 0 && raw[len - 1] == 13) len--; // strip CR in CRLF
        if (len == 0) throw new IOException("NDJSON contains empty line");
        try {
            String json = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(raw, 0, len))
                .toString();
            // Production: parse JSON and validate schema here.
            System.out.println("record: " + json);
        } catch (CharacterCodingException e) {
            throw new IOException("Invalid UTF-8 in record", e);
        }
    }
}
```

This is a **record decoder component**, not an HTTP parser or complete application. The caller passes `response.body()` after verifying status/media type. The code:

- Does not assume each `input.read(buffer)` returns one record.
- Ends a record only upon reading an LF byte **in the content**, not HTTP chunk framing CRLF.
- Allows a record to span across buffers, and allows **multiple records in one buffer**.
- Caps bytes before LF, then decodes UTF-8 **after having the full record**; bytes of one UTF-8 character are never decoded separately across two buffers.
- Enforces a policy that **the final record must have LF**. Another API might allow a final record without LF, yet must still validate JSON and complete the HTTP response before accepting.

**Reliability note:** if the application persists data after each record and the body later drops abnormally, some records may **already have been processed** before the HTTP client reports an error. Proper checkpoint/transaction/idempotency mechanisms are required; never treat a stream error as "zero records processed."

## 17. Browser: `fetch()` and `ReadableStream` yield arbitrary byte slices

In the browser, `fetch()` can resolve to a `Response` object once headers arrive. `response.body.getReader()` delivers `Uint8Array` slices; **each `value` is neither an HTTP chunk nor an NDJSON record**.

The following pattern handles UTF-8 and retains incomplete lines:

```javascript
async function consumeNdjson(url) {
  const response = await fetch(url, {
    headers: { Accept: "application/x-ndjson" }
  });
  if (!response.ok) throw new Error("HTTP " + response.status);
  if (!response.body) throw new Error("Response has no stream body");

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const MAX_PENDING_CHARS = 64 * 1024; // illustrative limit
  let pending = "";

  function handleLine(line) {
    const clean = line.endsWith("\r") ? line.slice(0, -1) : line;
    if (clean.length === 0) throw new Error("NDJSON: empty line");
    const record = JSON.parse(clean);
    console.log("record", record);
  }

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      pending += decoder.decode(value, { stream: true });

      let pos;
      while ((pos = pending.indexOf("\n")) !== -1) {
        handleLine(pending.slice(0, pos));
        pending = pending.slice(pos + 1);
      }
      if (pending.length > MAX_PENDING_CHARS) {
        throw new Error("NDJSON record too long");
      }
    }
    pending += decoder.decode(); // flush decoder at valid EOF
    if (pending.length !== 0) {
      // Example contract requires trailing LF on every record.
      throw new Error("Final NDJSON record missing LF");
    }
  } finally {
    reader.releaseLock();
  }
}
```

Key takeaways:

1. `TextDecoder(..., {stream: true})` preserves Unicode state across `Uint8Array` slices split mid-character.
2. `pending` retains text missing a delimiter; one slice from the reader can yield multiple records.
3. `JSON.parse` runs only when a complete line arrives per the **NDJSON contract**.
4. If the stream is cut off abnormally, `reader.read()` can reject. Incomplete bytes must not be treated as a complete record.

**Limits to add for production use:** the example caps UTF-16 code units of `pending`, **not raw bytes**; add total/per-record byte budgets where appropriate. If `value` is huge, appending to `pending` could hold many lines before splitting; production needs limits on buffer size, schema, total records, backpressure, and UI workload. `fetch` may also decode HTTP content coding automatically, so bytes seen by JS do not necessarily equal compressed bytes on the wire.

## 18. Java server: two `write()` calls do not promise two HTTP chunks

The JDK includes a sample HTTP server `com.sun.net.httpserver.HttpServer`. This code emits **two JSON lines** from one response stream; the application deliberately writes in two calls:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class NdjsonDemoServer {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8089), 0);
        server.createContext("/records", exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }
                exchange.getResponseHeaders().set(
                    "Content-Type", "application/x-ndjson; charset=utf-8");
                exchange.getResponseHeaders().set("Cache-Control", "no-store");
                // JDK HttpServer API: length=0 selects unknown-length stream,
                // HTTP/1.1 uses chunked, NOT Content-Length: 0.
                exchange.sendResponseHeaders(200, 0);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write("{\"id\":1}\n".getBytes(StandardCharsets.UTF_8));
                    out.flush();
                    out.write("{\"id\":2}\n".getBytes(StandardCharsets.UTF_8));
                }
            } finally {
                exchange.close();
            }
        });
        server.start();
        System.out.println("http://127.0.0.1:8089/records");
    }
}
```

### How to run in a separate learning environment

Save the code as `NdjsonDemoServer.java` and run on a machine with a supporting JDK:

```bash
javac --add-modules jdk.httpserver NdjsonDemoServer.java
java --add-modules jdk.httpserver NdjsonDemoServer
```

In the code, `sendResponseHeaders(200, 0)` is a **JDK HttpServer parameter convention** for streaming unknown length, not the `Content-Length: 0` header.

Even though the code calls `out.write(...)` twice and `flush()` once, no HTTP contract promises the receiver will see exactly two chunks or two `InputStream.read()` calls. A proper client must split by NDJSON LF bytes **after the HTTP library dechunks**.

The sample server binds only to loopback and is not a production server: it lacks shutdown handlers, cancellation, tracing, concurrency limits, or sensitive-data protection.

## 19. Practice with curl: viewing content vs. framing

While the sample server in the previous section is running:

```bash
curl --http1.1 -i http://127.0.0.1:8089/records
curl --http1.1 --raw -i -N http://127.0.0.1:8089/records
curl --http1.1 -v http://127.0.0.1:8089/records
```

In PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. To invoke the real binary, use `curl.exe`:

```powershell
curl.exe --http1.1 -i http://127.0.0.1:8089/records
curl.exe --http1.1 --raw -i -N http://127.0.0.1:8089/records
```

| Option | Observation role |
|---|---|
| `--http1.1` | Requests HTTP/1.1 |
| `-i` | Prints status/headers along with body |
| `--raw` | Disables curl's automatic decoding of transfer/content coding so you can see chunk-size metadata if chunked is used |
| `-N` | Reduces curl output buffering |
| `-v` | Views request/response metadata and connection info |

Without `--raw`, output is usually **two dechunked NDJSON lines**. With `--raw`, you may see chunk-sizes and the last chunk; however, **chunk count and sizes are not guaranteed** by the two `out.write()` calls in the Java server. Use a hex/byte viewer in a test environment to clearly separate HTTP framing CRLF from NDJSON LF.

**Do not run malformed-framing examples or dangerous test payloads against systems you do not own or lack permission to test.** With HTTPS and real tokens, `curl -v` can expose sensitive data; always redact credentials before sharing logs.

## 20. Buffering, backpressure, and the feeling of "not real-time"

An API may write an event immediately yet the browser displays it only seconds later. That **does not prove** the server merged records incorrectly; it may be due to buffering at several layers:

```mermaid
flowchart LR
    A["Business producer"] --> B["Serializer / app buffer"]
    B --> C["HTTP chunking / stream"]
    C --> D["TCP, TLS, network"]
    D --> E["Reverse proxy / gateway buffer"]
    E --> F["Browser HTTP stack"]
    F --> G["Text decoder / record framer"]
    G --> H["UI render"]
```

### Factors to measure

- **Time a record exists at the producer** differs from **flush time**.
- **Time to first content byte** differs from **time to first complete record**.
- Proxies/CDNs may buffer certain response types; infrastructure may apply compression or caching.
- Browsers or HTTP clients may deliver buffers that do not match the original writes/chunks.
- A large record may have no delimiter until the entire record is generated.
- The UI may render slowly due to JSON parsing, data processing, or CPU work.

**Backpressure:** when the consumer is slow, the producer must slow down or bound what is buffered. Otherwise, the server may grow RAM without limit, build up queue backlogs, or drop connections. Chunked itself **provides no business backpressure contract**; you must rely on stream APIs, flow control, and application design.

## 21. Network errors: processed records do not mean the HTTP response completed

Consider a chunked NDJSON response:

```text
7\r\n{"id":1\r\n
8\r\n}\n{"id":\r\n
```

If the socket drops here, the record parser may already have seen **complete record 1** because it received `{"id":1}\n`. However, the HTTP chunked message **has not seen the last chunk `0\r\n\r\n`**, so **the response is incomplete with respect to framing**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /records
    S-->>C: 200 OK + chunked
    S-->>C: Content enough for record 1 + part of record 2
    Note over C: May already have processed record 1
    S--xC: Connection drops before last chunk
    Note over C: HTTP stream errored; do not conclude whole batch succeeded
```

### Three different scopes of success

| Level | When is it considered done? |
|---|---|
| **HTTP response headers** | Client received status/headers; may still be waiting for body |
| **Business record** | Parser identified complete record and valid schema; handler may have committed side effects |
| **HTTP message/stream** | Body completed per Content-Length/chunked/END_STREAM with no transport errors |

Therefore:

1. Receiving `200 OK` does not mean the body is complete.
2. Having processed record 1 does not mean the stream containing all expected records completed.
3. Retrying the entire stream may replay record 1. The consumer needs **record IDs, deduplication, cursors/checkpoints, or transactional processing** when business rules forbid duplicate processing.
4. A final record without LF and a truncated stream are two scenarios that need separate verification.

For state-writing `POST` requests, a client timeout or truncated response does not prove the server did not execute the business operation. Idempotency keys/status lookup policies must actually be supported by the API.

## 22. Security and resource limits when reassembling records

A parser must not buffer unbounded bytes simply because a record delimiter has not appeared yet. An untrusted actor could send an endlessly long string without LF, an extreme number of tiny chunks, or a compressed body that expands massively.

| Risk | Mitigation |
|---|---|
| Record without delimiter grows endlessly | Cap **bytes/record** and total wait time |
| Many excessively small chunks | Rate limits, total bytes, CPU/overhead limits at HTTP stack |
| Compressed body decompresses abnormally large | Cap both compressed bytes and decoded bytes |
| Malformed JSON or unexpected schema | Validate each record; do not trust LF alone as valid |
| Multiline CSV with unclosed quote | Use a bounded, stateful CSV parser; detect invalid EOF |
| Invalid UTF-8 | Strict decoder error policy; do not silently substitute characters in critical data |
| Stream fails after some records committed | Deduplication/checkpoints, replay handling, and reconciliation |
| Proxy and origin disagree on framing | Reject conflicting `Content-Length`/`Transfer-Encoding`; use standard up-to-date HTTP parsers |
| Records contain credentials/personal data | Redact logs, enforce resource authorization, protect HTTPS and stored data |

### How does request smuggling relate?

HTTP request smuggling can occur when hops interpret **HTTP-layer message boundaries** differently, such as a request carrying conflicting `Content-Length` and `Transfer-Encoding` headers. That is an **HTTP framing issue**, which cannot be solved by changing the JSONL delimiter. If leftover data is interpreted as the next request, security risk arises even if the record parser works properly.

Thus, maintain two layers of defense:

- **HTTP layer**: valid framing, chunk-sizes, CL/TE, timeouts, and limits.
- **Content layer**: UTF-8 decoding, CSV/NDJSON/SSE parsing, schema validation, and record limits.

## 23. Caching, redirects, and content negotiation do not change record boundaries

Other HTTP mechanisms affect how the client receives content, yet **never turn a chunk into a record**.

| Mechanism | Effect on received data | What remains true |
|---|---|---|
| `Accept: application/x-ndjson` | Selects NDJSON representation if server supports it | Record delimiting follows NDJSON contract, not HTTP chunks |
| `Content-Encoding: gzip` | On-the-wire body is compressed bytes | Parse NDJSON/CSV/SSE only after dechunking and decompressing |
| `Cache-Control: no-store` | Instructs not to store the response | Does not dictate chunk sizes |
| `ETag` and `If-None-Match` | Lets caches validate selected representation | `304` has no new content; no new NDJSON records to parse |
| `Location` with `307`/`308` | Client may issue a new request at another URI | Each response has its own framing/record stream |
| `206 Partial Content` | Returns only a byte range of the representation | Range may cut mid-record; cannot arbitrarily parse as an independent record stream |
| `202 Accepted` | Accepts a job that has not finished processing | Job-status JSON differs from records in a subsequent stream |

**Warning about `206 Partial Content`:** if you fetch a byte range from the middle of an NDJSON file, the range may start **mid-line**. The client needs proper offset/record alignment and validators (like ETag) when stitching ranges; never assume the first byte is the start of a record.

With a `304 Not Modified` response, the cache reuses the existing representation per HTTP semantics. Do not wait for `0\r\n\r\n` or a new JSON body merely because an earlier response streamed using chunked.

## 24. Common mistakes

| Statement | True/False | Explanation |
|---|---|---|
| "One HTTP chunk always holds one record." | **False** | There is no guaranteed mapping. |
| "One record must always fit inside one chunk." | **False** | It can span multiple chunks or multiple socket reads. |
| "One `InputStream.read()` returns one chunk." | **False** | HTTP stack dechunks and reads into buffers based on timing. |
| "JSON containing `}` means the record is done." | **False** | Nested JSON arrays/objects or strings can contain `}`; schema/parser is needed. |
| "NDJSON LF and chunk CRLF are the same." | **False** | LF is **content**; chunk CRLF is **framing**. |
| "In CSV, every physical line is a record." | **Not always true** | Quoted fields can contain newlines. |
| "An SSE event ends when the HTTP chunk ends." | **False** | Events follow `text/event-stream` syntax. |
| "An HTTP/2 DATA frame holds exact one record." | **False** | Frame boundaries are not app boundaries. |
| "Chunked automatically encodes/compresses with gzip." | **False** | Chunked is transfer coding/framing; gzip is separate content/transfer coding. |
| "Every `write()` and `flush()` guarantees one chunk." | **False** | Stacks and proxies can coalesce or split. |
| "200 OK means all records were received." | **False** | Body can be incomplete or interrupted. |
| "An already-processed record can never be replayed." | **False** | Replay/retry after failure can produce duplicates. |
| "A record framer can replace the HTTP parser." | **False** | Each layer has its own boundary rules. |

## 25. Practice exercises and suggested answers

### Exercise 1 — two records, three chunks

Given:

```text
7\r\n{"id":1\r\n8\r\n}\n{"id":\r\n3\r\n2}\n\r\n0\r\n\r\n
```

How many data chunks and how many NDJSON records are there?

**Answer:** Three data chunks of sizes 7, 8, and 3 bytes; content after dechunking consists of two JSON lines, 9 bytes each. Total content 18 bytes, transfer-coded body 38 bytes.

### Exercise 2 — one chunk, two records

Chunk-size is `12` (hex) and chunk-data contains `{"id":1}\n{"id":2}\n`. Are there 12 records?

**Answer:** No. `12` (hex) = 18 bytes, not record count; there are **two** records.

### Exercise 3 — one record split across two chunks

Chunk 1 contains `{"id`, chunk 2 contains `":1}\n`. Should JSON be parsed when chunk 1 arrives?

**Answer:** No. Parse only once a complete line exists after dechunking.

### Exercise 4 — UTF-8 bytes split mid-character

UTF-8 bytes of `Sổ` are `53 E1 BB 95`. If buffer A is `53 E1` and buffer B is `BB 95`, should two independent UTF-8 strings be created?

**Answer:** No. Use a streaming decoder or combine bytes before decoding.

### Exercise 5 — CSV quoted field

A `description` cell contains a newline inside double quotes. Is parsing every LF as a record correct?

**Answer:** No. Use a CSV parser that understands quoting and dialect.

### Exercise 6 — SSE

An HTTP chunk contains the end of event 1 and the start of event 2. What determines the number of events?

**Answer:** SSE syntax after dechunking, consisting of field lines and blank lines separating events; not chunk count.

### Exercise 7 — HTTP/2

A server returns NDJSON using 4 DATA frames and `END_STREAM`. Are there necessarily four records?

**Answer:** No. There could be 0, 1, 4, or many records depending on content and schema.

### Exercise 8 — lost last chunk

A client has already processed record 1 from a chunked stream, but the connection drops before the last chunk. Is the stream complete?

**Answer:** No. One record may have been processed, yet the HTTP message has not finished; recovery/deduplication is needed if retrying.

### Exercise 9 — JSON array

The body is `[{"id":1},{"id":2}]` and is split into 20 chunks. Can each chunk be parsed as a JSON record?

**Answer:** No. That is a single JSON document; use a suitable JSON parser, optionally streaming if supported.

### Exercise 10 — length prefix

An application defines each record as starting with a 4-byte length. A record's prefix is split across two socket reads. How must the record framer handle it?

**Answer:** Maintain state and accumulate all 4 prefix bytes before reading the payload of the declared length, with overflow limits.

### Exercise 11 — byte range

A client fetches `Range: bytes=100-199` of an NDJSON file. Can it assume the first byte is the opening `{` of a record?

**Answer:** No. Range starts at a byte offset and can cut mid-record; delimiter alignment, validators, and range-joining rules are needed.

### Exercise 12 — final record without trailing newline

An HTTP stream ends validly, yet the final record has no LF. Is that automatically an error?

**Answer:** Depends on contract. JSON Lines generally accepts a valid final JSON value without LF, while an API may mandate LF. Format must be validated properly and distinguished from a truncated stream.

### Exercise 13 — 304 response

A cache sends `If-None-Match` and the server returns `304 Not Modified`. Is that an empty chunk with an empty JSON record?

**Answer:** No. `304` has no response content; the cache uses the prior representation per rules.

### Exercise 14 — resource limits

A client sends a 1 GB NDJSON record without LF, yet all HTTP chunks are small. Is it safe because each chunk is small?

**Answer:** No. The record framer must cap total bytes before a delimiter, rather than only checking chunk sizes.

## 26. Checklist for building a correct stream consumer

1. **Identify media type:** Is this NDJSON, JSON array, CSV, SSE, multipart, or a length-prefixed binary format?
2. **Distinguish HTTP version:** HTTP/1.1 chunked, HTTP/2/3 DATA frames, or another framing mechanism?
3. **Strip HTTP framing in library layer:** Is business code receiving exact content bytes without chunk-size lines?
4. **Byte boundaries:** Is there any assumption that one `read()`, one `Uint8Array`, one `DATA` frame, or one chunk = one record?
5. **Unicode:** Does the decoder preserve state when UTF-8 splits across buffers?
6. **Record delimiters:** Does the parser use exact rules for NDJSON LF, CSV quoting, SSE blank lines, or length prefixes?
7. **Buffering:** Does it retain incomplete record slices, emit multiple records from one buffer, and handle the final record per contract?
8. **Resource limits:** Are there limits on bytes/record, total bytes, rate, wait time, and decompression factor?
9. **HTTP completeness:** Does it distinguish receiving headers, parsing some records, and the body actually ending validly?
10. **Partial success:** Can committed records be replayed after reconnect? Are IDs/deduplication/checkpoints present?
11. **Cache/redirect/range:** Did data come from cache, a mid-record byte range, or another URI? Are validators checked?
12. **Security:** Do HTTP hops handle CL/TE consistently, reject ambiguous framing, and avoid leaking tokens/logs?
13. **Observation:** Have you inspected content with and without `curl --raw` without inferring record count from chunk count?
14. **Business logic:** Are HTTP status and individual record/job states understood at their respective layers?

**Key takeaway:** **transport chunks** belong to the layer governing how bytes travel across HTTP and connections; **business data records** belong to the application's content format and contract. HTTP/1.1 chunk-sizes, HTTP/2/3 DATA frames, TCP packets, and read buffers **have no one-to-one relationship with NDJSON records, CSV rows, SSE events, or binary records**. Let the HTTP library finish framing, hold incomplete slices in a record framer, decode UTF-8 statefully, parse/validate per format, and handle stream failures with limits and deduplication. That is the foundation for processing streaming HTTP content **correctly, safely, and independently of how the network fragments data**.
