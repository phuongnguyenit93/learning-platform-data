# Form URL-Encoded and multipart/form-data

## 1. Role of the Two Form Formats in HTTP Clients

In the **HTTP Requests** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, picking the right request body format is an essential part of designing a reliable HTTP client. Form submissions may use `application/x-www-form-urlencoded` or `multipart/form-data`, yet their data encoding, byte layout, file handling, and retry replayability differ.

Suppose a service-integration application needs to log in to an external system, submit search criteria, and upload documents to a case portal. A form containing only text fields can fit URL-encoded; a form containing both a description and a PDF usually requires multipart. Choosing the wrong media type can prevent the server from finding fields, corrupt Vietnamese characters, or damage file bytes.

This lesson focuses on building and sending requests, covering URIs, headers, bodies, authentication, timeouts, retries, testing, and error observability using JDK `HttpClient`, Spring `RestClient`, and `WebClient`. Properly encoded data only ensures valid request structure; HTTP and business outcomes must still be evaluated separately.

## 2. When to Choose Which Format?

| Criterion | `application/x-www-form-urlencoded` | `multipart/form-data` |
| --- | --- | --- |
| Structure | String `name=value&name2=value2` | Multiple parts, each with headers, body, and boundary |
| Best suited for | Small text fields, certain form/OAuth APIs | File uploads, mixing text with binary data |
| Encoding | Percent-encodes names and values; spaces become `+` | Each part's content stays raw bytes; metadata in part headers |
| Repeated field names | `tag=a&tag=b` | Multiple parts sharing `name="tag"` |
| Binary files | Unsuitable for direct upload | Suitable for sending files and mixed parts |
| Size | Usually small | Can be large and require streaming |
| Common pitfalls | Wrong charset encoding, unencoded `+` or `&` | Mismatched boundary, wrong CRLF, unsafe filenames |
| Library responsibility | Encode each pair and compute HTTP framing | Generate boundary, build parts, stream files, compute framing |

**Never pick a media type by guesswork:** the API contract decides which body format an endpoint accepts. An API defined to accept JSON must receive `application/json` even if the data is key-value pairs. Neither form media type dictates the HTTP method: `POST` is common, yet the method must match the contract.

## 3. application/x-www-form-urlencoded: Name–Value Pairs

URL-encoded forms represent data as `name=value` pairs joined by `&`. Encode each **name** and **value** before joining; never encode the entire string after joining.

Example:

~~~text
name=Mai+Anh&topic=java%2Bhttp&tag=client&tag=http
~~~

Decoded result under form rules:

| Field Name | Value |
| --- | --- |
| `name` | `Mai Anh` |
| `topic` | `java+http` |
| `tag` | `client` |
| `tag` | `http` |

The plus sign has two distinct meanings: **`+` in the body represents a space**, whereas a literal plus in data is encoded as `%2B`. Sending `A+B` unencoded causes the server to read `A B`.

### 3.1. Character Encoding and Unicode

Form encoding rules leave safe ASCII characters literal; remaining characters are converted to bytes in the chosen charset and percent-encoded as `%HH`. For Vietnamese text, both sides should agree on UTF-8 per the API contract.

| Original Data | UTF-8 Form Encoding |
| --- | --- |
| `A B` | `A+B` |
| `A+B` | `A%2BB` |
| `x&y=z` | `x%26y%3Dz` |
| `Họ tên` | `H%E1%BB%8D+t%C3%AAn` |
| `a/b` | `a%2Fb` when using Java `URLEncoder` |
| Name `key`, empty value | `key=` |

`&` and `=` carry syntactic meaning in forms. If a user enters `role=guest&admin=true` as a value, the entire value must be encoded. Directly concatenating `"role=" + userInput` can trick the parser into seeing a new field.

**Do not use Java `URLEncoder` to encode an entire URI/path.** It is designed for HTML form encoding; encoding a whole URI corrupts delimiters like `/`, `?`, `&`, and `=`. For URIs, use an appropriate URI builder API; for forms, encode only individual field names and values.

### 3.2. Form Body and HTTP Request

Example OAuth endpoint accepting an ASCII form body:

~~~http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json
Content-Length: 29

grant_type=client_credentials
~~~

`Content-Length: 29` is the byte count of the illustrative ASCII body. In real programs, let the HTTP client manage framing. For Unicode values, distinguish **character count** from **UTF-8 byte count**.

If the API requires UTF-8, `Content-Type: application/x-www-form-urlencoded; charset=UTF-8` may be used when the server accepts the charset parameter; some protocols define their own charset rules. Never rely purely on undocumented defaults.

The same encoding style can appear in web URL query strings, yet not every query parser interprets plus signs the same way as forms. Do not assume path, query, and form-body encoding rules are identical.

### 3.3. Multiple Values, Empty Fields, and Ordering

~~~text
tag=java&tag=http
~~~

These two pairs represent two distinct values for the same `tag` name. That differs from `tag=java%2Chttp`, which is a single value `java,http`. Some APIs use `tag[]=java` or `tag[0]=java`, which are framework conventions rather than universal rules of the media type.

`flag=` (field present, empty value) can also differ from omitting `flag`. The API contract must define how to interpret them. To preserve repeated names and order, structures like `List<Map.Entry<String, String>>` or `MultiValueMap` are usually more suitable than a plain `Map<String, String>`.

## 4. URL-Encoded Form Example with JDK HttpClient

Java's `URLEncoder` encodes each field. The Java 17+ example below intentionally repeats `tag` and uses UTF-8:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class FormPostExample {
    static String formBody(List<Map.Entry<String, String>> fields) {
        return fields.stream()
                .map(entry ->
                        URLEncoder.encode(entry.getKey(), StandardCharsets.UTF_8)
                        + "="
                        + URLEncoder.encode(entry.getValue(), StandardCharsets.UTF_8))
                .collect(Collectors.joining("&"));
    }

    public static void main(String[] args) throws Exception {
        var fields = List.of(
                Map.entry("name", "Họ tên"),
                Map.entry("topic", "java+http"),
                Map.entry("tag", "java"),
                Map.entry("tag", "http"));

        String body = formBody(fields);
        // name=H%E1%BB%8D+t%C3%AAn&topic=java%2Bhttp&tag=java&tag=http

        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://api.example.com/forms"))
                .timeout(Duration.ofSeconds(8))
                .header("Content-Type",
                        "application/x-www-form-urlencoded; charset=UTF-8")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Response: " + response.body());
    }
}
~~~

`Map.entry` in the example disallows null. If a data model permits absent values, decide whether to **omit the field**, **send an empty string**, or fail validation. Never blindly convert every null into the string `"null"`.

In production, reuse a single `HttpClient` across requests, manage authentication per contract, handle `IOException`/timeouts, and classify statuses along with business outcomes. Never log bodies containing passwords, tokens, or personal information.

## 5. multipart/form-data: Multiple Parts in One Body

Multipart splits the body into **parts**. Each part has its own headers and content; a special string called a **boundary** marks where parts start and end.

~~~mermaid
flowchart TD
    A["HTTP Content-Type and boundary"] --> B["Part 1 opening delimiter"]
    B --> C["Part 1 headers"]
    C --> D["Part 1 text content"]
    D --> E["Part 2 opening delimiter"]
    E --> F["Part 2 headers"]
    F --> G["File bytes"]
    G --> H["Multipart closing delimiter"]
~~~

Example sending a Vietnamese description and a CSV file. In the actual wire format, multipart framing lines use **CRLF (`\r\n`)**:

~~~http
POST /documents HTTP/1.1
Host: api.example.com
Content-Type: multipart/form-data; boundary=courseBoundary27
Accept: application/json

--courseBoundary27
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Báo cáo doanh thu
--courseBoundary27
Content-Disposition: form-data; name="file"; filename="report.csv"
Content-Type: text/csv

date,total
2026-12-01,250
--courseBoundary27--
~~~

This is a readable representation, not a literal byte dump. When sending for real, the HTTP client must ensure overall framing and all delimiters have proper line endings. The file portion can contain arbitrary binary bytes and cannot be treated as text.

### 5.1. Understanding the Boundary Properly

Outer header:

~~~http
Content-Type: multipart/form-data; boundary=courseBoundary27
~~~

Inside the body, the part-opening delimiter is `--courseBoundary27`. The closing delimiter is `--courseBoundary27--`. The leading two hyphens are part of the delimiter **inside the body**, not part of the `boundary` parameter in the header.

The boundary value must match between header and body and must not appear as a delimiter inside any part's bytes. Libraries typically generate a sufficiently long random string to minimize collision risk. Writing `Content-Type: multipart/form-data` without a boundary, or declaring a boundary that differs from the body, usually prevents the server from parsing it.

**With Spring and high-level multipart builders, never hand-craft boundaries.** The builder is responsible for generating the boundary and serializing the body with the exact same value. With JDK `HttpClient`, if building multipart manually, that responsibility falls on the developer.

### 5.2. Per-Part Headers: `name`, `filename`, and `Content-Type`

Text field:

~~~http
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8
~~~

File field:

~~~http
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf
~~~

- `name` is the form field name, which can be repeated across separate parts.
- `filename` is client-supplied filename metadata; the server must never trust it as a storage path.
- Per-part `Content-Type` describes that part's content and is **distinct** from the outer request's `Content-Type`.
- Not every part requires `Content-Type`. For Vietnamese text, setting `text/plain; charset=UTF-8` reduces ambiguity.
- When uploading multiple files under the same field name, the standard approach is multiple parts with the same `name` and different `filename` values; avoid relying on `[]` suffixes unless specified by the contract.

### 5.3. Files Are Bytes, Not URL-Encoded Strings

Never pass file bytes through `URLEncoder` and send them as form text. Doing so alters bytes, bloats payload size, and breaks parsing at upload endpoints. With multipart, the file payload stays as raw bytes; the server's parser separates parts using the boundary.

Part headers must be constructed safely. Never insert untrusted filenames or field names containing `"`, CR, or LF into `Content-Disposition`. Per RFC 7578, percent-encoding can be used for filenames when special-character compatibility is required; the `filename*` parameter from other `Content-Disposition` contexts **must not be used** in `multipart/form-data` per that RFC. Compatibility with Unicode filenames should be tested against the receiving API.

The server must independently validate filenames, sizes, content, and access rights; client-side filename sanitization does not protect the server from other clients.

## 6. Building multipart/form-data with JDK HttpClient

JDK `HttpClient` lacks a high-level multipart builder like Spring's. You can compose `BodyPublisher` instances matching the multipart layout. With Java 17+, `HttpRequest.BodyPublishers.concat(...)` lets you combine byte-encoded headers/CRLFs with a file streamed from disk.

The following example sends a description field and a CSV file. The file is read with `BodyPublishers.ofFile(...)`, avoiding loading the whole file into a single `byte[]`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.UUID;

public class MultipartUploadExample {
    private static HttpRequest.BodyPublisher utf8(String value) {
        return HttpRequest.BodyPublishers.ofByteArray(
                value.getBytes(StandardCharsets.UTF_8));
    }

    // Use a simple ASCII filename in this illustrative header.
    private static String safeFilename(Path file) {
        String filename = file.getFileName().toString();
        String safe = filename.replaceAll("[^A-Za-z0-9._-]", "_");
        return safe.isBlank() ? "upload.bin" : safe;
    }

    public static void main(String[] args) throws Exception {
        Path path = Path.of("report.csv");
        if (!Files.isRegularFile(path)) {
            throw new IllegalArgumentException("Upload file does not exist");
        }

        String boundary = "JavaBoundary"
                + UUID.randomUUID().toString().replace("-", "");

        String textPartHeader = "--" + boundary + "\r\n"
                + "Content-Disposition: form-data; name=\"description\"\r\n"
                + "Content-Type: text/plain; charset=UTF-8\r\n"
                + "\r\n";

        String filePartHeader = "\r\n--" + boundary + "\r\n"
                + "Content-Disposition: form-data; name=\"file\""
                + "; filename=\"" + safeFilename(path) + "\"\r\n"
                + "Content-Type: text/csv\r\n"
                + "\r\n";

        String closing = "\r\n--" + boundary + "--\r\n";

        HttpRequest.BodyPublisher body = HttpRequest.BodyPublishers.concat(
                utf8(textPartHeader),
                utf8("Báo cáo tháng 12"),
                utf8(filePartHeader),
                HttpRequest.BodyPublishers.ofFile(path),
                utf8(closing));

        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://api.example.com/documents"))
                .timeout(Duration.ofSeconds(30))
                .header("Content-Type",
                        "multipart/form-data; boundary=" + boundary)
                .header("Accept", "application/json")
                .POST(body)
                .build();

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
    }
}
~~~

Explanation of important details:

1. **A single boundary** is generated and used in both the request `Content-Type` and all delimiters.
2. **All `\r\n` sequences are written explicitly**. Do not use `System.lineSeparator()` because the OS newline may not be CRLF.
3. **Form fields are encoded as UTF-8 bytes**, while the file comes from a file publisher; the file itself is never converted to a string.
4. **The filename is restricted to ASCII** for this example. In production, if Unicode filenames must be preserved, use an encoding/escaping strategy compatible with the server. Never build HTTP part headers from unvalidated raw filenames.
5. **Do not manually set `Content-Length`**. The library handles HTTP framing from the body publisher. If total length is unknown upfront, it applies transfer framing appropriate to the HTTP version.
6. **The file must remain stable during transmission**. If overwritten mid-flight or between retry attempts, the request may send different content than originally intended.

This is a minimal multipart builder for two fixed-name parts and does not cover every edge case such as internationalized filenames, dynamic part lists, per-part custom content types, one-shot streams, or resource cleanup. For broader use, prefer a proven multipart library or an appropriate Spring abstraction.

### 6.1. Why Must the `Content-Type` Header Match the Body?

If the client puts `JavaBoundary123` in the body but sends the header:

~~~http
Content-Type: multipart/form-data; boundary=OtherBoundary
~~~

the server will look for `--OtherBoundary` and fail to recognize the actual parts. Typical symptoms are `400 Bad Request`, "missing multipart file," "invalid boundary," or rejection at the parser layer.

Another mistake is manually setting `Content-Type: multipart/form-data` **without a boundary** when a library has already generated a body with its own boundary. With automated builders, let the library manage both serialization and the header completely.

## 7. Using Spring RestClient for Forms and Multipart

Spring Framework 6.1+ provides `RestClient` and message converters for sending forms. A `MultiValueMap` can hold multiple values for the same field name, preventing data loss when the server expects repeated fields.

### 7.1. URL-Encoded Form

~~~java
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("name", "Họ tên");
form.add("tag", "java");
form.add("tag", "http");

String response = restClient.post()
        .uri("/forms")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(form)
        .retrieve()
        .body(String.class);
~~~

The appropriate Spring converter encodes names/values and constructs the body. When a contract requires a specific charset, identify the active codec/converter and configure its charset consistently; never assume every server decodes Unicode identically.

### 7.2. Multipart Text and Files

~~~java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("description", "Báo cáo tháng 12");
parts.add("file", new FileSystemResource(Path.of("report.csv")));

String response = restClient.post()
        .uri("/documents")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .body(String.class);
~~~

`FileSystemResource` references a file on the client's filesystem; code should verify existence, size, and read permissions. Spring automatically generates the boundary and required headers. If the API specifies a custom media type per part, wrap the part in `HttpEntity<?>` with matching headers or choose an appropriate builder.

In `RestClient.retrieve()`, HTTP 4xx/5xx responses raise exceptions by default; these are **HTTP errors with a response**, distinct from DNS/TCP/TLS failures where no complete response was received. Read and map error bodies according to the contract.

## 8. Using Spring WebClient for Multipart

For reactive applications, `WebClient` pairs with `MultipartBodyBuilder` to declare parts while codecs generate the body:

~~~java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

MultipartBodyBuilder multipart = new MultipartBodyBuilder();
multipart.part("description", "Báo cáo tháng 12")
        .contentType(MediaType.TEXT_PLAIN);
multipart.part("file", new FileSystemResource(Path.of("report.csv")))
        .contentType(MediaType.parseMediaType("text/csv"));

Mono<String> response = webClient.post()
        .uri("/documents")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(BodyInserters.fromMultipartData(multipart.build()))
        .retrieve()
        .bodyToMono(String.class);
~~~

`Mono<String>` describes an asynchronous task; sending normally occurs when the reactive pipeline is subscribed. Never call `block()` arbitrarily on non-blocking threads. For large files, pick resources/codecs supporting streaming and bound memory usage. If the body source is a single-read stream, it **cannot be replayed** on retries.

### 8.1. Comparing HTTP Response Handling

| Library | On HTTP 4xx/5xx | On Transport Errors |
| --- | --- | --- |
| JDK `HttpClient.send` | Returns `HttpResponse` containing status | Usually throws `IOException` or a subclass; timeouts have a dedicated exception |
| Spring `RestClient.retrieve()` | Throws an exception by default based on status | Throws on incomplete connection, TLS, or I/O |
| Spring `WebClient.retrieve()` | Emits an error signal in the reactive pipeline by default | Emits I/O or timeout error signals in the pipeline |

A `202 Accepted` response after upload may merely mean "accepted for processing." The client must poll an operation ID or listen for callbacks per API to know when business processing finishes. Completion cannot be inferred merely from valid multipart serialization.

## 9. Body Size, Streaming, and HTTP Framing

A few hundred bytes of URL-encoded form data is easy to build as a string. Multipart payloads can carry multi-gigabyte files; calling `Files.readAllBytes(...)` on large files easily spikes heap usage or exhausts memory. Factors to consider:

- **BodyPublisher and replayability:** file publishers can re-read from disk, provided the file remains unchanged. One-shot `InputStream`s or single-use publishers are not naturally replayable.
- **Content-Length and Transfer-Encoding:** on HTTP/1.1, clients can use `Content-Length` when size is known upfront, or chunked transfer when appropriate. On HTTP/2, DATA frames handle framing; HTTP/1.1 chunked transfer coding is not used.
- **Server resources:** servers/gateways may limit total request size, part count, individual part size, temporary disk space, and upload duration.
- **Timeouts:** request duration spans connecting, sending the body, waiting for processing, and reading the response. Large file uploads need a different budget from small forms.
- **Backpressure:** in reactive clients, producing and consuming data must match network speed to avoid unbounded buffering.

Some APIs support multi-request chunked uploads, resumable uploads, or pre-signed URLs for large files. Those are **application-layer protocols** governed by the service's docs; never split `multipart/form-data` across multiple requests unless explicitly supported by the server.

## 10. Timeouts, Retries, and Indeterminate Outcomes

In service-integration applications, form/multipart requests can create persistent state. If the connection drops after the server receives the full body but before the client receives the response, **the client cannot tell for certain whether the server saved it**.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as API server
    C->>S: POST multipart (file + metadata)
    Note over S: Server saves file successfully
    S--xC: Response lost over network
    Note over C: Timeout; server-side outcome unknown
    C->>S: GET status by request ID
    S-->>C: File already exists
    Note over C: Do not POST again to create a duplicate
~~~

Sensible handling:

1. Distinguish DNS, connect, TLS, timeout, read/write, and HTTP status errors; do not lump everything into "upload failed."
2. If the server returned `409` or `413`, handle per contract; retrying the exact same request repeatedly will not fix the cause.
3. If the connection drops after sending the request, prefer an **idempotency key**, operation ID, or status lookup API if supported by the server.
4. Retry only when both the operation and the body are safe to replay. Keep the same idempotency key for the same logical operation; never mint a new key per attempt if the contract expects key reuse.
5. Enforce attempt caps, exponential backoff/jitter, and an overall deadline. When the server returns `429` or `503` with `Retry-After`, factor that header into the retry policy.
6. Never recreate the HTTP client on every attempt; use connection pooling and intentional timeout configuration.

**Note:** The HTTP `POST` method is not idempotent by default. Presence of an `Idempotency-Key` header only takes effect if the server actually implements it and defines the key scope.

## 11. Common Pitfalls and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Server reports missing field | Wrong `name`, missing part, value split by `&` | Inspect field names and serialized body |
| `+` values turned into spaces | Literal plus signs not encoded as `%2B` | Inspect form body encoding |
| Corrupted Vietnamese diacritics | Inconsistent charsets | Verify UTF-8 on both encoder and decoder |
| Server reports missing boundary | `Content-Type` header lacks boundary | Let the framework generate or attach the right header |
| Server parses 0 files | Wrong `name="file"`, boundary, CRLF, or part headers | Compare against contract and actual wire bytes |
| Wrong file size on server | Truncated body, stream closed early, bytes re-encoded | Compare hashes/byte counts of files on both sides |
| `400 Bad Request` | Malformed form/multipart structure | Check parser error codes and raw body bytes |
| `413 Content Too Large` | Exceeds request/part size limit | Check gateway/server limits; change upload strategy if needed |
| `415 Unsupported Media Type` | Outer or per-part media type not accepted | Cross-check headers against contract |
| `401/403` | Authentication or authorization failure | Check tokens, scopes, mTLS/proxy auth |
| `422` | Data received but failed business validation | Read error body and fix data |
| Timeout after upload | Server taking long to process or lost response | Query status before retrying |

When debugging multipart, inspect the **actual bytes**, because logs often hide differences between `\n` and `\r\n`. Never turn on full-request logging in environments carrying sensitive files, passwords, or tokens.

## 12. Security for Forms and Multipart

### 12.1. For URL-Encoded Forms

- Use HTTPS when transmitting sensitive data.
- Never place passwords, tokens, or personal data into URLs/queries as a substitute for a form body.
- Encode each name and value individually to prevent injecting unintended fields.
- Enforce field count/size limits and validation per contract.
- Never log request bodies for login or token endpoints.

### 12.2. For Multipart Files

- Verify file existence, size, and data type before sending; the server must still validate independently.
- Never trust client-supplied extensions or media types. A `Content-Type: application/pdf` header does not prove the file is actually a PDF.
- Never use `filename` as a storage path. The server must guard against path traversal, collisions, excessive lengths, control characters, and enforce its own naming policy.
- Never pass raw user input into part headers; prevent CR/LF injection in `Content-Disposition`.
- Limit part count, total body size, upload duration, and temporary storage space on the server.
- When required, inspect content and scan files per system security policy before processing.
- Never expose access tokens, private keys, file contents, or filenames containing PII in logs/metrics.
- Remember that multipart is only a packaging format; it **does not encrypt or authenticate** data. HTTPS/TLS and auth mechanisms must still be configured separately.

## 13. Observability and Testing Form Uploads

In telemetry, separate structural request metadata from sensitive payloads. You can record method, normalized route, media type, part count, total bytes, send duration, HTTP status, retry attempt, and business outcome. Never use filenames or user input values as high-cardinality metric labels.

### Hands-On Test Matrix

| Test Case | Expectation |
| --- | --- |
| URL-encoded with spaces | Spaces encoded as `+` and decoded accurately by server |
| URL-encoded with `+`, `&`, `=` | Data characters are percent-encoded without creating bogus fields |
| URL-encoded with Vietnamese text | Unicode round-trips cleanly using UTF-8 |
| Multiple values for one field | Both values reach the server without overwriting |
| Empty or missing field | Handled per contract without converting null to `"null"` |
| Multipart text + file | Correct parts, correct names, file bytes unaltered |
| Multiple files under one field | Server receives all files |
| Binary file containing CR/LF and `&` | File preserves exact bytes without being parsed as form text |
| Missing/mismatched boundary | Server returns parse error and client classifies HTTP response properly |
| Wrong CRLF in multipart | Test detects framing non-compliance |
| Filename with special characters | No injection; server receives name under compatible convention |
| Oversized file | Classified as `413`/limit error and resources are released |
| Server closes socket mid-upload | Client records I/O failure; never asserts transaction definitely failed |
| Server saves upload then response is lost | Retry/reconciliation avoids creating duplicate resources |
| `202 Accepted` after upload | Client reports in-progress and tracks final state |

Use WireMock or MockWebServer to inspect request headers/bodies and simulate statuses, delays, and disconnects. To test a real multipart parser, run an HTTP test server backed by the target framework's multipart parser. Byte-level accuracy matters: a valid multipart body needs consistent boundaries and CRLFs, not something that merely "looks like multipart" in console output.

A useful byte-level assertion verifies the body begins with `--<boundary>\r\n`, part headers end with `\r\n\r\n`, and the closing delimiter takes the form `\r\n--<boundary>--\r\n` when following a part.

## 14. Case-Study Exercise

A case-portal integration application has two endpoints:

- `POST /cases/search` accepts `caseId` and multiple `status` values via `application/x-www-form-urlencoded`.
- `POST /cases/{id}/attachments` accepts `description` and a PDF file via `multipart/form-data`; returns `202 Accepted` with an `operationId`.

Practice requirements:

1. Build a form containing `caseId=HỒ SƠ 01` and two values `status=OPEN`, `status=PENDING`. Verify UTF-8 encoding and the number of values received by the server.
2. Use a multipart builder to send a Vietnamese description and a PDF. Verify the boundary in `Content-Type` matches the body, part names are right, and the file byte hash is unchanged.
3. Simulate `413`, `415`, timeouts while sending, and connection drops after the server has received the whole file.
4. For `202`, use `operationId` to track processing status; on timeout, apply idempotency/reconciliation to prevent duplicate files.
5. Record metrics for status, latency, bytes, and attempts without leaking document content or personal data.

**Passing criteria:** client encodes and serializes accurately, distinguishes network/HTTP/business errors, applies a safe retry policy, and never reports business completion while processing is still in flight.

## 15. Takeaways

- `application/x-www-form-urlencoded` consists of name–value pairs encoded under form rules: spaces become `+`, literal plus signs become `%2B`; encode names and values individually.
- `multipart/form-data` contains multiple parts with `Content-Disposition`, optional per-part `Content-Type`, and a boundary. Boundary, headers, and body must match; framing uses CRLF.
- Multipart fits byte-preserving file uploads; URL-encoded fits text form data. Repeated field names, charsets, and filenames must match the contract.
- Prefer Spring's multipart builder or a proven library for complex structures; with JDK `HttpClient`, `BodyPublisher`s can be concatenated if you fully handle the wire format.
- Timing out while sending a form/file does not prove the server did not persist data; idempotency, reconciliation, retry limits, and tracking final status are vital parts of a reliable HTTP client.

Mastering these two formats enables service-integration applications to transmit form data and files accurately while keeping network errors, HTTP responses, authentication, and business outcomes under control.
