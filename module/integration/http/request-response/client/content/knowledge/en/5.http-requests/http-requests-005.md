# JSON, Plain Text, Binary Data, and Character Encodings

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must turn application data into an **exact sequence of bytes** before sending a request. Choosing the right HTTP method, URI, headers, timeouts, and connection pool is still not enough if the client mis-encodes Vietnamese text, turns an object into malformed JSON, or reads a binary file as text.

This lesson belongs to the **HTTP Requests** chapter and focuses on four closely linked concepts: **JSON**, **plain text**, **binary data**, and **character encoding**. From there, we practice sending payloads with **JDK HttpClient, Spring RestClient, and Spring WebClient**, inspecting responses, and handling abnormal network scenarios.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish *content type* (`media type`), *character encoding* (`charset`), *content compression* (`Content-Encoding`), and *transfer framing*.
2. Choose the right `Content-Type`, `Accept`, and body for JSON, plain text, binary files, and multipart requests.
3. Explain the relationship between Java `String`, Unicode, UTF-8, character counts, byte counts, and `Content-Length`.
4. Generate JSON from objects using a serializer to avoid manual string concatenation, broken escaping, or data leaks.
5. Send plain text with an explicit charset; send binary files as bytes or streams without corrupting content.
6. Understand how Spring message converters/codecs affect the actual payload.
7. Test both **body bytes** and HTTP headers, and define sound policies for size limits, timeouts, streaming, and retries.

## 2. HTTP Carries Bytes While Applications Work with Data Types

Consider an order creation API:

~~~http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Accept: application/json

{"sku":"CA-PHE","note":"Cà phê sữa","quantity":2}
~~~

The body is displayed as readable text for humans, yet at the transport level it is a **byte sequence**. The application must decide:

- How an `OrderDraft` object is converted to JSON.
- Which character encoding turns Vietnamese characters into bytes.
- Whether the `Content-Type` header accurately describes the actual body.
- What format the server expects and what size limits apply.
- When the server returns an error, whether the response body is JSON, text, or unstructured bytes.

A simple data flow:

~~~mermaid
flowchart LR
  A["Object / String / File"] --> B["Serializer / Text encoder / Byte reader"]
  B --> C["Request body byte sequence"]
  D["Content-Type and Content-Encoding"] --> E["HTTP client / transport"]
  C --> E
  E --> F["External service"]
  F --> G["Response status + headers + bytes"]
  G --> H["Matching decoder and error handling"]
~~~

Crucial point: **`Content-Type` does not convert data by itself**. Attaching an `application/json` header to a body that has not been serialized into valid JSON still delivers invalid data to the server. The header describes the content; the serializer or byte encoder actually produces it.

### 2.1. Four Easily Confused Layers

| Concept | Question Answered | Examples | What It Does Not Mean |
| --- | --- | --- | --- |
| **Media type** | What kind of data is the body? | `application/json`, `text/plain`, `application/pdf` | Does not dictate the HTTP method; is not a character encoding |
| **Charset** | How is text converted from characters to bytes? | `UTF-8`, `ISO-8859-1`, `UTF-16` | Does not turn plain text into JSON or PDF |
| **Content-Encoding** | Is the representation body compressed/encoded? | `gzip`, `br` if supported by both sides | Not a character encoding; not the same as HTTPS/TLS |
| **HTTP framing/transport** | How is the data segmented and transmitted? | HTTP/1.1 chunked; HTTP/2 DATA frames | Does not alter the underlying JSON/text format |

The **`Content-Type`** header describes the body **being sent**; the **`Accept`** header tells the server which response formats the client wants to receive. For example:

~~~http
Content-Type: application/json
Accept: application/problem+json, application/json
~~~

The two headers serve different roles. A client sending JSON may still expect a PDF or text back; a typical JSON API usually sends `Accept: application/json`. If the server rejects the request body's type, it usually returns **415 Unsupported Media Type**; if it cannot provide a representation acceptable to the client, it may return **406 Not Acceptable**. Both differ from unparseable JSON (typically 400) or data validation failures (possibly 400/422 depending on the contract).

### 2.2. Choosing Media Types by Actual Content

| Data to Send | Common `Content-Type` | Body Content | Notes |
| --- | --- | --- | --- |
| JSON object/collection | `application/json` | Serialized JSON, typically UTF-8 | JSON strings must escape `"`, `\`, and control characters |
| Plain text string | `text/plain; charset=UTF-8` | UTF-8 encoded text | Specify charset explicitly to avoid mis-decoding |
| HTML/XML | `text/html; charset=UTF-8`, `application/xml` | Syntactically valid document | Formats may have their own charset rules |
| PDF | `application/pdf` | Raw PDF file bytes | Do not round-trip through `String` |
| PNG/JPEG image | `image/png`, `image/jpeg` | Raw image bytes | Verify file type per contract |
| Binary without a dedicated media type | `application/octet-stream` | Arbitrary byte sequence | Include metadata/checksum if required by API |
| URL-encoded form | `application/x-www-form-urlencoded` | Form fields under form encoding rules | Not identical to raw URI path/query encoding |
| Form with files | `multipart/form-data; boundary=...` | Multiple parts, each with headers/body | Let the multipart encoder generate boundary and framing |

Media types have the form `type/subtype`, sometimes with suffixes like `application/problem+json` or `application/vnd.partner.order+json`. The `+json` suffix indicates JSON syntax, yet content and structure must still follow the respective API contract. Do not default to replacing `application/vnd.partner.order+json` with `application/json` when an API requires a dedicated media type.

## 3. Unicode, Characters, and Bytes: Why Vietnamese Quickly Exposes Bugs

In Java, `String` stores character data as UTF-16 code units. When transmitted over HTTP, text content must be turned into **bytes** under a charset. In modern service integration, **UTF-8** is the sensible default unless the contract specifies otherwise; in particular, JSON exchanged outside closed ecosystems must be UTF-8 encoded per current JSON standards.

A string's character count differs from its byte count. Example:

~~~java
String text = "cà phê";
System.out.println(text.length());                      // 6 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 6 code points
System.out.println(text.getBytes(StandardCharsets.UTF_8).length); // 8 bytes
~~~

Here `à` and `ê` each occupy 2 bytes in UTF-8. With emoji, the difference is even sharper:

~~~java
String value = "A😊";
System.out.println(value.length()); // 3 UTF-16 code units
System.out.println(value.codePointCount(0, value.length())); // 2 Unicode code points
System.out.println(value.getBytes(StandardCharsets.UTF_8).length); // 5 bytes
~~~

Therefore:

- Never compute `Content-Length` from `String.length()`.
- Never slice UTF-8 data at arbitrary byte counts and decode chunks independently; you can split mid-way through a multi-byte character.
- Never call `new String(bytes)` or `string.getBytes()` without an explicit charset when the contract specifies an encoding.
- If a business length limit states "100 characters," clarify whether that means **code points**, grapheme clusters, UTF-16 code units, or bytes. These definitions are not equivalent.

### 3.1. Checking UTF-8 Content at the Byte Boundary

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String original = "Tiếng Việt – Cà phê 😊";
byte[] bytes = original.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);

if (!original.equals(decoded)) {
    throw new IllegalStateException("Text did not round-trip");
}
System.out.println("Byte count: " + bytes.length);
~~~

This illustrates a valid Unicode string. A Java `String` can still contain lone surrogates—**invalid** UTF-16 data. Some encoding calls replace invalid characters with replacement characters under default policies; if data loss must be prevented, use a `CharsetEncoder` configured to report errors:

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

String input = "Nội dung UTF-8";

var encoder = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

ByteBuffer encoded = encoder.encode(CharBuffer.wrap(input));
byte[] payload = new byte[encoded.remaining()];
encoded.get(payload);
~~~

`encode(...)` can throw `CharacterCodingException` if the input cannot be encoded under the chosen policy. Place this inside a method with appropriate exception handling/declarations.

### 3.2. Reading Responses Must Use the Right Charset

If the server returns text with:

~~~http
Content-Type: text/plain; charset=UTF-8
~~~

decode the response bytes using UTF-8. If the server actually sends Windows-1258/ISO-8859-1 while claiming UTF-8, characters can become corrupted. The client should verify the contract and report errors clearly rather than "guessing" charsets heuristically and silently altering sensitive payloads.

With JDK HttpClient:

~~~java
HttpResponse<byte[]> raw = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

// Decode only after verifying media type/charset per contract.
String text = new String(raw.body(), StandardCharsets.UTF_8);
~~~

The JDK's `BodyHandlers.ofString()` uses the charset from the response `Content-Type` when valid, and falls back to UTF-8 in unspecified/unsupported cases. `BodyHandlers.ofString(StandardCharsets.UTF_8)` enforces a specific charset. When receiving binary data, never call `ofString()` just for convenient logging.

### 3.3. BOM and Unicode Normalization

A **Byte Order Mark (BOM)** may appear in some text files, especially UTF-16. UTF-8 does not need a BOM; for JSON exchanged over the network, **do not emit a BOM**. JSON receivers may strip BOMs, yet senders should not rely on that.

Additionally, visually identical Unicode characters can be represented by different code-point sequences, such as precomposed vs decomposed diacritics. If an API uses content for digital signatures, hashing, identifier matching, or character limits, **normalization rules (NFC/NFD)** must be specified in the contract. Never normalize strings prior to signing if doing so alters the bytes and invalidates the signature.

## 4. JSON: Representing Structured Data

JSON is a text format with clear syntax and data types: object, array, string, number, boolean, and null. JSON is **not** how Java's `toString()` renders an object.

Example to send:

~~~json
{
  "sku": "CA-PHE",
  "quantity": 2,
  "note": "Khách yêu cầu \"ít đá\"",
  "gift": false
}
~~~

Double quotes inside a string value must be properly escaped. **Never build JSON via string concatenation from user data**, as it easily breaks syntax or alters data types:

~~~java
// Broken when note contains quotes, backslashes, or control characters:
String json = "{\"note\":\"" + noteFromUser + "\"}";
~~~

Instead, use a serializer like Jackson (managed as a project dependency) or a configured JSON codec:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

record CreateOrder(String sku, int quantity, String note, boolean gift) {}

ObjectMapper mapper = new ObjectMapper();
CreateOrder order = new CreateOrder(
        "CA-PHE", 2, "Khách yêu cầu \"ít đá\"", false);

// The serializer escapes characters and preserves JSON types.
byte[] jsonBytes = mapper.writeValueAsBytes(order);
~~~

For small payloads, `writeValueAsBytes` conveniently produces a byte array to send. For very large JSON or streaming, use Jackson's streaming API while managing output streams and backpressure; avoid building a giant JSON string only to copy it into another byte array.

**Default JSON over the network:** use UTF-8 and `Content-Type: application/json`. A `charset` parameter **is not defined for the `application/json` media type in its standard registration**; many libraries tolerate `application/json; charset=UTF-8`, yet you should not rely on that parameter to encode JSON in a different charset. Always produce valid UTF-8 bytes directly from the serializer.

Things to check during serialization:

| Situation | Risk | Mitigation |
| --- | --- | --- |
| `null` fields | Server distinguishes null from omitted fields | Configure include/exclude null per contract |
| Decimals and currency | Precision loss via floating point | Use `BigDecimal` or numeric/string formats per contract |
| Dates and times | Timezone confusion, inconsistent formats | Use ISO-8601 with explicit timezone/offset |
| Enums | Renaming source code symbols breaks APIs | Serialize using stable wire values |
| Unicode and escaping | Valid JSON syntax but wrong bytes/Unicode | Use a serializer; test Vietnamese, emoji, control chars |
| Unexpected extra fields | Leaks internal data outside the contract | Use dedicated API DTOs; avoid serializing internal entities |
| Oversized bodies | Increases RAM, latency, and overload risk | Bound field count, nesting depth, size, and choose streaming when appropriate |

### 4.1. JDK HttpClient: Sending Pre-Serialized JSON Bytes

Java 17+ example with Jackson on the classpath:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;

record CreateOrder(String sku, int quantity, String note) {}

public class JsonPostExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        byte[] json = mapper.writeValueAsBytes(
                new CreateOrder("CA-PHE", 2, "Cà phê sữa"));

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://api.partner.example/v1/orders"))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(8))
                .POST(HttpRequest.BodyPublishers.ofByteArray(json))
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        if (status < 200 || status >= 300) {
            // Select a decoder matching the error response's Content-Type if needed.
            throw new IllegalStateException("HTTP " + status);
        }

        System.out.println("Status: " + status);
    }
}
~~~

The URL is illustrative. `BodyPublishers.ofByteArray(json)` sends the exact generated JSON byte array. The HTTP client handles body framing; **never set `Content-Length` to the character string length**, and do not manually force `Transfer-Encoding: chunked`.

If you already have a JSON string **confirmed to be valid JSON**, the JDK also supports `BodyPublishers.ofString(json, StandardCharsets.UTF_8)`. However, serializing from a DTO is safer than manual string concatenation.

Error HTTP statuses such as 400/415/500 are still **normal HTTP responses** to `send()`; the JDK does not throw exceptions by default solely on status codes. Connection, TLS, timeout, and error-status responses must be classified separately.

## 5. Plain Text: Proper `text/plain` and Charset

For APIs accepting notes or unstructured text content:

~~~http
POST /v1/notes HTTP/1.1
Host: api.partner.example
Content-Type: text/plain; charset=UTF-8
Accept: application/json

Cà phê sữa, không đường
~~~

Here quotes and newlines are **plain text content** and must not be turned into a quoted JSON string if the server expects plain text.

### 5.1. Sending Explicit UTF-8 with JDK HttpClient

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String note = "Cà phê sữa\nKhông đường";

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/notes"))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                note, StandardCharsets.UTF_8))
        .build();
~~~

The snippet uses `BodyPublishers.ofString(text, charset)` so the body bytes and declared charset match. Do not attach `Content-Type: application/json` just because the Java variable is a `String`: a Java `String` can hold plain text, JSON, XML, or other formats; the format is governed by **the contract and serialization**, not the Java type.

**Should you rely on the default charset of `text/plain`?** No. Defaults across HTTP/MIME specifications and legacy libraries/systems can differ. When both sides control an API, choosing UTF-8 and declaring it explicitly in `Content-Type` is straightforward to verify.

### 5.2. `text/plain`, `application/json`, and Form URL-Encoded Are Distinct

| Displayed Body | Representation Type | Correct Interpretation |
| --- | --- | --- |
| `Cà phê` | Plain text | One character string after decoding |
| `"Cà phê"` | JSON string | JSON value with quotes in wire syntax |
| `{"note":"Cà phê"}` | JSON object | Object with a `note` field |
| `note=C%C3%A0+ph%C3%AA` | Form URL-encoded | `note` field decoded by a form decoder |

These four representations may convey similar meaning, yet they **are not interchangeable** when a server expects a specific media type.

### 5.3. Multi-Line Data and Control Characters

When sending multi-line text, agree on keeping `\n` vs using `\r\n` if required by an application-layer protocol. For signed/hashed content, **changing line endings changes the bytes**. When logging payloads, prevent user-controlled newlines from forging log entries; use structured logging or escape content.

## 6. Binary Data: Send Exact Bytes Without Passing Through Text

Binary data such as images, PDFs, ZIPs, audio, protobuf, or compressed payloads **are not character strings**. Calling `new String(fileBytes, UTF_8)` and then `getBytes(UTF_8)` can drop or alter bytes that are not valid UTF-8.

A broken example:

~~~java
byte[] originalFile = Files.readAllBytes(path);

// Never do this for arbitrary binary data: some bytes are not valid UTF-8.
String damaged = new String(originalFile, StandardCharsets.UTF_8);
byte[] changed = damaged.getBytes(StandardCharsets.UTF_8);
~~~

Instead, send bytes directly or use a file publisher.

### 6.1. Sending a PDF File with JDK HttpClient

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.file.Path;

Path pdf = Path.of("reports", "report.pdf");

HttpRequest upload = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/reports"))
        .header("Content-Type", "application/pdf")
        .POST(HttpRequest.BodyPublishers.ofFile(pdf))
        .build();
~~~

`BodyPublishers.ofFile` streams data from disk to the HTTP client, which is better than loading an entire large file into a byte array just to upload it. The path here is illustrative; before running, ensure the file exists and has read permissions.

If the API requires `application/octet-stream` instead of `application/pdf`, follow the contract. Never guess content types solely from user-supplied filenames; for untrusted uploads, enforce file type, size, content, and storage policies on the server.

### 6.2. Multipart for Metadata and Files

Sometimes an API accepts a single request containing both metadata and a file:

~~~http
POST /v1/imports HTTP/1.1
Host: api.partner.example
Content-Type: multipart/form-data; boundary=BOUNDARY123

--BOUNDARY123
Content-Disposition: form-data; name="description"

Báo cáo tháng
--BOUNDARY123
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

<binary bytes>
--BOUNDARY123--
~~~

This illustrates the multipart structure; on the wire, lines use CRLF and the file portion is raw binary bytes rather than literal text `<binary bytes>`. The `boundary` must match identically between header and body, and each part can carry its own `Content-Type`.

**Let a multipart library generate the boundary and encoding**—do not attach a `multipart/form-data` header lacking `boundary` or concatenate parts as Java strings. JDK HttpClient lacks a high-level multipart API like Spring's; if multipart is needed with the JDK, use a suitable multipart library or a carefully built and tested publisher.

Spring RestClient example with appropriate message converters:

~~~java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("description", "Báo cáo tháng");
parts.add("file", new FileSystemResource(
        Path.of("reports", "report.pdf")));

restClient.post()
        .uri("/v1/imports")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .toBodilessEntity();
~~~

In this example, the appropriate Spring converter builds the multipart body and boundary, while the underlying HTTP backend handles transport. If the partner requires a specific `Content-Type` per part (like `application/pdf`), wrap the part in an `HttpEntity<Resource>` with corresponding `HttpHeaders`. For filenames with accents or special characters, test the actual wire request and receiver compatibility.

### 6.3. Raw Binary or Base64 Inside JSON?

These are two different protocols:

- **Binary body:** `Content-Type: application/pdf`, where the body is the raw bytes; typically saves bandwidth and avoids Base64 overhead.
- **JSON containing Base64:** `Content-Type: application/json`, where the body is a JSON object containing a Base64 string of the file; the server must decode it. Base64 increases representation size by roughly one-third before JSON overhead.

Choose according to the API contract. Never "wrap in Base64" when the server expects raw bytes, and never send raw binary when the server only accepts a JSON object with a `contentBase64` field.

## 7. Size, Streaming, and HTTP Framing

### 7.1. `Content-Length` Is Measured in Bytes

HTTP body length is measured in **bytes**, not `String.length()`. For `"cà phê"`, there are 6 UTF-16 code units but 8 UTF-8 bytes; setting `Content-Length: 6` manually can truncate the request, get it rejected, or corrupt framing.

HTTP libraries normally decide whether to send `Content-Length` or use appropriate framing. For streams whose size is unknown upfront, HTTP/1.1 can use chunked transfer encoding, while HTTP/2 uses its own frames. **`Transfer-Encoding: chunked` is an HTTP/1.1 mechanism and must not be sent as a normal header in HTTP/2**.

Distinguish clearly:

- **Body bytes**: the final bytes transmitted (with content encoding applied if any).
- **Content-Length**: the body representation length in bytes under specific framing when the header is present.
- **Transfer-Encoding**: an HTTP/1.1 transport framing method, not a data compression algorithm.
- **Content-Encoding**: a representation transformation (e.g., gzip) that the receiver must decompress before processing the underlying media type.

### 7.2. Compressing JSON and Text

For example, if a partner **accepts gzipped request bodies** per contract:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Content-Encoding: gzip

<gzip-compressed bytes of UTF-8 JSON>
~~~

The compressed body is no longer directly readable UTF-8 text on the wire. The server must decompress per `Content-Encoding` and then parse the JSON. The `Accept-Encoding: gzip` header refers to the **response** the client can receive, and does not ask the client to compress requests.

Never arbitrarily add `Content-Encoding: gzip` without actually compressing the bytes; never assume every server supports gzipped requests. When signing payloads or computing checksums, verify whether the signature applies before or after compression according to the contract.

### 7.3. Streaming and Retries Are Directly Linked

Streaming avoids holding the entire file/body in RAM, yet increases resource-management demands:

- Close input streams, output streams, or resources per the API's lifecycle.
- If a request times out after sending part of the body, the server may already have received and partially processed the data.
- A single-read `InputStream` cannot be replayed automatically; retries require a way to **recreate** the byte source or an agreed resumable-upload protocol.
- For POSTs with side effects, retries are not just about whether the body can be re-read: they require an **idempotency key**, deduplication contract, or status check before retrying.
- Enforce byte limits, timeouts, and concurrency bounds on large uploads to protect memory, disk, connection pools, and downstreams.

Never place a large file upload inside an unbounded retry loop when the connection drops mid-transfer. Retry policies must consider failure type, operation semantics, body replayability, and total time budget.

## 8. Spring RestClient and WebClient: Codecs Produce Bytes

In Spring, **high-level APIs** express the payload; **message converters/codecs** convert payloads into bytes; and the **request factory/connector and HTTP transport** handle connections.

### 8.1. RestClient Sending a DTO as JSON

Spring Framework 6.1+ example with Jackson and a matching JSON converter on the classpath:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CreateOrderRequest(String sku, int quantity, String note) {}
record CreateOrderResponse(String id, String status) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

CreateOrderResponse created = restClient.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .body(new CreateOrderRequest("CA-PHE", 2, "Cà phê sữa"))
        .retrieve()
        .body(CreateOrderResponse.class);
~~~

`.body(dto)` is not Java `toString()`: the JSON converter is selected based on data type, media type, and configuration. If no matching converter exists, the request may fail to serialize. Check policies for null fields, naming, Java time types, unknown fields, and numeric types per contract.

### 8.2. WebClient Sending a DTO Reactively

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

Mono<CreateOrderResponse> created = webClient.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .bodyValue(new CreateOrderRequest("CA-PHE", 2, "Cà phê sữa"))
        .retrieve()
        .bodyToMono(CreateOrderResponse.class);
~~~

`bodyValue(...)` sets up a pipeline to encode the object when the request executes; `Mono` usually starts work only when subscribed. In reactive apps, never call `block()` on an event-loop thread to wait for results. Verify codec buffer limits, streaming support, and timeouts for large payloads.

### 8.3. Be Especially Careful When Sending a `String` with `application/json`

In Spring, when the body object is a `String`, a **String converter/codec** may be selected depending on configuration and media type. Do not assume `bodyValue("abc")` with `Content-Type: application/json` always yields the valid JSON string `"abc"`, or always sends raw `abc` as you might expect. Verify this behavior against your actual version and converter setup.

If the endpoint expects a JSON object, send a **DTO**. If it expects a JSON scalar string, **serialize the scalar with a JSON serializer** into valid bytes and configure the body publisher/codecs explicitly. If the endpoint expects plain text, use `text/plain`. Test the bytes on the wire instead of guessing from API method names.

## 9. Decoding Responses by Content-Type

Although this lesson focuses on **requests**, a reliable client must read responses according to the format the server actually returns. A server may return JSON on success while returning error bodies in `application/problem+json`, `text/plain`, or with no body.

| Response | Reasonable Reading Strategy | What to Note |
| --- | --- | --- |
| `application/json` | JSON deserializer or keep bytes for diagnostics | Response may still miss fields or violate schema |
| `application/problem+json` | Parse error model per contract | HTTP status remains the primary error classifier |
| `text/plain; charset=UTF-8` | UTF-8 text decoder | Do not use a JSON parser |
| `application/pdf` or `application/octet-stream` | Byte array or stream to file | Never convert through `String` |
| 204 No Content | Do not require a JSON body | Empty body is not JSON `null` |
| 415 Unsupported Media Type | Inspect request `Content-Type` and bytes | Retrying the same request will not fix a wrong media type |

For large responses, `BodyHandlers.ofByteArray()` and `bodyToMono(byte[].class)` can hold the entire payload in RAM. Choose appropriate streaming, enforce size caps, and close resources on completion or cancellation. For sensitive binary responses, never log raw bytes, full Base64 strings, or decoded payloads just for debugging.

## 10. Common Integration Bugs

### 10.1. Wrong Charset

**Symptom:** The server sees `CÃ  phÃª` instead of `Cà phê` or displays replacement characters ``.

**Likely causes:** UTF-8 bytes were decoded as another charset, or data was already corrupted before reaching the HTTP client. Changing headers after bytes were mis-encoded will not recover the data.

**How to verify:** check the contract's charset, inspect raw body bytes on a test server, compare hex values against expected UTF-8, and decode with the declared charset. Avoid dumping sensitive user data into production logs.

### 10.2. Malformed JSON Despite Correct Content-Type

**Symptom:** HTTP 400, parser reports unexpected token.

**Likely causes:** manual JSON string concatenation, extra nested quotes, sending a POJO's `toString()`, or serializer configuration diverging from the contract.

**How to verify:** parse the exact sent body bytes with a JSON parser on a test server; compare JSON structure (objects, field names, numbers/booleans/null) rather than eyeballing a pretty string.

### 10.3. Binary Bytes Altered

**Symptom:** PDF/image fails to open; receiver checksum differs from original file checksum.

**Likely causes:** file was processed as text, decoded and re-encoded, newlines converted, BOM added, or compression/decompression mismatched the contract.

**How to verify:** compare SHA-256 hashes of the **corresponding bytes** on both sides (before/after any agreed transformation). If `Content-Encoding` is used, confirm whether the checksum covers compressed or original bytes.

### 10.4. Multipart Missing Boundary or Part Headers

**Symptom:** HTTP 400/415 or server cannot find the file part.

**Likely causes:** manually setting `Content-Type: multipart/form-data` without a boundary, hand-assembling mismatched boundaries, or using the wrong `name="file"`.

**How to verify:** inspect the raw multipart request on a test server: outer headers, boundary, per-part `Content-Disposition` and `Content-Type`, and file bytes.

### 10.5. Timeouts During Large Uploads

**Symptom:** Upload times out mid-transfer; client retries create duplicate records.

**Likely causes:** body takes longer than expected timeout; server finished processing but response was lost; stream source cannot be replayed.

**How to verify:** measure connect wait time, body send time, response wait time, total deadline, and idempotency traces. Do not rely on one generic timeout without semantic breakdown to draw conclusions.

## 11. Security and Operations When Handling Bodies

- **Size limits:** enforce max payload bytes matching the contract on both application and server. For streams, limits must apply **while reading**, rather than trusting `Content-Length` which may be missing or wrong.
- **JSON content limits:** bound field count, nesting depth, and body size when parsing untrusted input; DTOs should clearly distinguish required, optional, and null fields.
- **Authentication and authorization:** syntactically valid JSON or metadata does not mean the caller is authorized to execute the action; the server must authenticate and authorize independently.
- **Filenames:** never use a user-supplied filename directly to build a file-write path; guard against path traversal and validate actual file type and size.
- **Sensitive data:** strip tokens, PII, documents, and sensitive bodies from logs, traces, and exception messages. Metrics should record media types, bucketed sizes, statuses, and durations, avoiding raw payloads as labels.
- **Retries and idempotency:** separate 4xx format errors from transient 429/503; ensure stream replayability and operation deduplication.
- **Connection observability:** bytes sent/received, upload duration, pool wait count, timeouts, and statuses aid diagnostics; do not assume a payload is valid just because the transport sent all bytes.

## 12. Byte-Level Testing Instead of Just Checking String Logs

A valuable test proves **the request is actually sent correctly on the wire**. Use an HTTP test server such as WireMock/MockWebServer or a controlled server to capture raw body bytes and headers. Mocking serializers or mocking `RestClient` in unit tests **is not enough** to conclude the real request body is right.

| Case | Test Input | Expected Outcome |
| --- | --- | --- |
| JSON with special characters | `"Cà phê \"ít đá\" 😊"` | Body is valid UTF-8 JSON; parsed field holds exact value |
| Numbers and booleans | `quantity=2, gift=false` | JSON number and boolean, not strings `"2"`/`"false"` |
| Null/omitted fields | `note=null` vs omitted `note` | JSON matches serializer/contract rules |
| Vietnamese plain text | `"cà phê"` | `Content-Type: text/plain; charset=UTF-8`, 8-byte body |
| Binary | Sample PNG/PDF with non-UTF-8 bytes | Received bytes match original file **byte-for-byte** |
| Multipart | Metadata and PDF | Valid boundary; server receives exact parts and file bytes |
| Unsupported media type | Send `text/plain` to JSON-only endpoint | Server returns 415 or matching contract error |
| Malformed JSON | Mocked invalid syntax body | Server rejects; client classifies 400 without blind retry |
| Non-JSON error response | 500 with `text/plain` | Client does not try to JSON-parse the error body |
| Large body | File exceeding limit | Blocked cleanly without OOM or infinite retry |
| Network drop mid-upload | Server closes connection mid-body | Observes timeout/I/O error without silently creating duplicates |

### 12.1. JUnit Example Checking UTF-8 Bytes

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class EncodingTest {
    @Test
    void vietnameseTextHasExpectedUtf8Bytes() {
        byte[] bytes = "cà phê".getBytes(StandardCharsets.UTF_8);

        assertEquals(8, bytes.length);
        assertEquals("cà phê",
                new String(bytes, StandardCharsets.UTF_8));
    }

    @Test
    void emojiIsNotOneUtf16CodeUnit() {
        String s = "A😊";
        assertEquals(3, s.length());
        assertEquals(2, s.codePointCount(0, s.length()));
        assertEquals(5, s.getBytes(StandardCharsets.UTF_8).length);
    }
}
~~~

These are encoding unit tests. Next, add an integration test that captures raw HTTP requests—for example, on a JSON POST: verify `Content-Type`, parse the body with a JSON parser, assert the `note` field preserves Vietnamese text, and compare bytes on payloads requiring exact preservation.

### 12.2. A Useful Byte-Level Check for Exercises

For `report.pdf`, compute SHA-256 before sending and on the test server from the received **raw request body**. Both digests must match if the contract sends PDF bytes directly. If compressed (`Content-Encoding: gzip`) or wrapped in multipart, decode/extract the exact part before hashing to compare with the original file.

Never hash a text representation like `Arrays.toString(bytes)` or a Base64 string and compare it to the file hash; those are different data.

## 13. Comprehensive Practice Exercise

Build an HTTP client integrating with three simulated endpoints:

1. `POST /orders` accepting `application/json`, with `sku`, `quantity`, and Vietnamese notes. Use Jackson to create bytes and send via JDK HttpClient; then implement the same contract with Spring RestClient and WebClient.
2. `POST /notes` accepting `text/plain; charset=UTF-8`. Send strings with Vietnamese diacritics, emoji, and newlines; the server must decode them accurately.
3. `POST /reports` accepting `application/pdf` or `multipart/form-data` across two API variants. Send a sample PDF and verify its hash and metadata on the test server.
4. Simulate `400` from invalid JSON, `415` from wrong media type, `503` from server errors, and mid-upload disconnects. Observe how each client separates status responses from I/O failures.
5. Add file size limits, timeouts, and retry policies: JSON order creation requests must be protected against duplicates if retried; large uploads should use resumable/idempotent mechanisms if supported by the contract.

**Self-Check Questions**

**1.** Does `Content-Type: application/json` guarantee the server receives valid JSON?  
**Answer:** No. The header only describes the representation. The client must still serialize with valid syntax and encoding.

**2.** Why should you not use `String.length()` as `Content-Length`?  
**Answer:** `String.length()` counts UTF-16 code units; HTTP bodies are measured in bytes and UTF-8 can use multiple bytes per character.

**3.** When sending a PDF, can you read the file as a `String` and send it via `BodyPublishers.ofString()`?  
**Answer:** No. Arbitrary binary bytes can be altered or corrupted by text decoding and re-encoding.

**4.** Does `Accept-Encoding: gzip` mean the request body is already gzip-compressed?  
**Answer:** No. It states which response encodings the client can accept. A compressed request body requires actual compressed bytes and `Content-Encoding: gzip` per contract.

**5.** Why is a `200` test response not enough to confirm the payload was right?  
**Answer:** A mock server may ignore the body or only check the status; you must record headers, raw bytes, and how the server parses/reads the payload.

> **Key takeaway:** HTTP transmits **bytes**. `Content-Type` states which format the bytes represent; `charset` states how text is encoded; serializers and body publishers produce the bytes; and transport delivers them over the network. To build a reliable HTTP client, test the exact bytes transmitted, enforce resource limits, and handle errors per layer.
