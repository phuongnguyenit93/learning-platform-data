# Distinguishing the Request Body from Content-Describing Headers (Java 11+)

## 1. Objective: Sent Data Differs from Metadata Describing the Data

In an **HTTP request**, the **body** and **headers** serve two different functions:

- **Request body:** contains the **actual data** the client sends, such as a JSON string, plain text, image bytes, or file contents. In Java 11+, `HttpRequest.BodyPublisher` is responsible for emitting the body's **bytes** when `HttpClient` sends the request.
- **Request headers:** contain **metadata** helping the receiver understand how to interpret the request. The `Content-Type` header describes the **media type** of the body (e.g., `application/json` or `image/png`); `Accept` describes the **response format the client wants**; other headers serve their own purposes.

The two concepts **are not interchangeable**:

- Writing only `Content-Type: application/json` **does not automatically create a JSON body**.
- Setting only `BodyPublishers.ofString(json)` **does not automatically add `Content-Type: application/json`**.
- `Content-Type` **does not force an arbitrary string to become valid JSON**, does not choose a serialization library, and does not re-encode data.
- Headers can be present **when there is no body**; a body can be present **when descriptive headers are missing**. Java can construct such requests, even if the server rejects or interprets them differently than expected.

These principles still apply in modern JDKs. The HTTP Client module `java.net.http` was standardized in **Java 11** (JEP 321); this lesson uses currently supported Java 11 APIs without relying on legacy techniques.

## 2. Visualizing HTTP Request Structure

Illustrative **conceptual HTTP/1.1** request example:

```http
POST /api/messages HTTP/1.1
Host: example.com
Content-Type: application/json
Accept: application/json

{"message":"Xin chào"}
```

Breakdown:

1. `POST /api/messages HTTP/1.1` is the **request line**: method, target, and protocol version.
2. `Host`, `Content-Type`, `Accept` are **headers**; these are name–value pairs, not part of the JSON.
3. A blank line separates headers and body in the HTTP/1.1 text representation.
4. `{"message":"Xin chào"}` is the **body** (encoded into bytes when sent); the server relies on `Content-Type` and the API contract to know which decoder/parser to apply.

This example is **not an exact dump of the bytes Java emits on the network**. `HttpClient` may use HTTP/2, which uses binary framing different from HTTP/1.1; the client also controls certain transport fields itself. What matters is the **semantics**: headers describe, while the body holds the content.

Do not confuse a **URI query** such as `/search?q=java` with the body. Queries live in the request URI; the body is the data emitted separately by `BodyPublisher`.

## 3. The Two Corresponding Components in Java 11

### 3.1. Creating the Body with `HttpRequest.BodyPublishers`

`HttpRequest.BodyPublishers` provides ways to construct a `BodyPublisher`:

```java
// Given an existing String json variable:
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofString(
                json, java.nio.charset.StandardCharsets.UTF_8);
```

The publisher converts data into byte buffers for `HttpClient` to send. When configuring the builder, attach the publisher using methods such as:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .POST(body)
        .build();
```

The snippets above are **illustrative code**, requiring declarations of `json` and `uri`, imports, and an enclosing class/method. The complete program in Section 6 runs standalone.

**Note:** `build()` only packages the request; the publisher normally emits bytes **when the request is actually sent**, not merely when `HttpRequest` is built.

### 3.2. Setting Headers with `HttpRequest.Builder`

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .setHeader("Content-Type", "application/json")
        .setHeader("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                json, java.nio.charset.StandardCharsets.UTF_8))
        .build();
```

The two `setHeader` calls work with **metadata**, while `POST(...)` supplies the **body publisher**. They are independent:

| Configuration point | Example | Effect |
| --- | --- | --- |
| Header describing body | `setHeader("Content-Type", "application/json")` | Tells the server the body is JSON formatted |
| Header requesting response format | `setHeader("Accept", "application/json")` | Tells the server the client prefers a JSON response |
| Actual body | `POST(BodyPublishers.ofString(json, UTF_8))` | Supplies JSON bytes to send |
| HTTP method | `POST(...)` | Selects HTTP POST behavior for the request |
| Sending request | `HttpClient.send(request, handler)` | Starts the network operation |

`Content-Type` and `Accept` may have the same value yet **do not mean the same thing**. An endpoint can accept a JSON body and return plain text, or accept binary data and return JSON. Do not set them out of habit without reading the API contract.

## 4. Four States Commonly Confused

All of the following cases can be expressed in Java 11, yet their usage semantics differ:

| Case | `Content-Type` header | Body publisher | What actually happens |
| --- | --- | --- | --- |
| Explicitly declared JSON POST | `application/json` | `ofString(json, UTF_8)` | Byte data exists; header describes it as JSON |
| POST with body but **missing `Content-Type`** | Absent | `ofString(json, UTF_8)` | Body still exists; server must rely on contract or may reject |
| GET with `Content-Type` but **no body** | `application/json` | Absent | Header exists; **there is no body** just from setting the header |
| POST with `BodyPublishers.noBody()` | May be present or absent | Publisher **emits no bytes** | A `BodyPublisher` exists on the request, yet **body length = 0** |

**Distinguish three concepts:**

- **No body publisher:** `request.bodyPublisher().isPresent() == false`. A GET created with `GET()` typically falls here.
- **Has publisher, 0-byte body:** e.g., `POST(BodyPublishers.noBody())` or a publisher created from an empty string `""`. `bodyPublisher().isPresent()` can be `true` while `contentLength() == 0`.
- **Has non-empty body:** the publisher emits one or more bytes; `contentLength()` can be positive if known upfront, or **negative** when length is unknown. Do not rely solely on `isPresent()` to assert that data exists.

Do not assume Java will automatically generate JSON content from `Content-Type` or strip headers if the request has no body. The builder only does what its configuration methods specify.

## 5. Data Types, Charsets, and Actual Bytes Sent

### 5.1. Body Is Bytes, Not Java Character Count

`String` in Java uses UTF-16; `String.length()` counts **code units**, not the number of bytes that will be sent. Example:

```java
String json = "{\"message\":\"Xin chào\"}";
byte[] payload = json.getBytes(StandardCharsets.UTF_8);

int javaLength = json.length(); // 22 UTF-16 code units
int byteLength = payload.length; // 23 UTF-8 bytes
```

Because accented characters encode as multiple bytes in UTF-8, **byte length can differ from `String.length()`**. To know the actual byte length of a string body using UTF-8, check `getBytes(UTF_8).length` or `BodyPublisher.contentLength()` when the publisher knows the length beforehand.

### 5.2. `ofString` and Encoding

```java
HttpRequest.BodyPublishers.ofString(json);
HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8);
```

In Java 11, both calls create a publisher that encodes the `String` as **UTF-8**. The call with an explicit `Charset` makes the intent clear to readers.

**Encoding is not media type:** UTF-8 specifies how to turn characters into bytes; `application/json` specifies content structure (JSON). You must ensure data and header agree. `BodyPublishers.ofString` does not check whether the string is valid JSON.

For JSON exchanged between systems, use UTF-8 per current JSON standards. `Content-Type: application/json` is normally sufficient; the `application/json` media type defines no `charset` parameter in its standard registration, though some APIs accept `application/json; charset=utf-8`. **Follow the server's contract** when deciding whether to include that parameter.

### 5.3. `Content-Length` Describes **Bytes**, Not Strings

In HTTP, content length relates to the number of **bytes** of the transmitted message body, not Java character count or whitespace in JSON. With a `BodyPublisher`, call:

```java
long length = request.bodyPublisher()
        .orElseThrow()
        .contentLength();
```

`contentLength()` values per API:

- **`> 0`:** publisher knows the fixed number of bytes it will emit.
- **`== 0`:** publisher has no body bytes to send.
- **`< 0`:** publisher does not know total length upfront.

Do not confuse `BodyPublisher.contentLength()` with a header manually added to the builder. `Content-Length` is a header normally **managed automatically** by the HTTP client/transport—it may not appear in `request.headers()` on a freshly built request and may be rejected by the builder if set manually. Actual transmission also depends on HTTP/1.1 vs. HTTP/2 and will not always appear as an HTTP/1.1 `Content-Length` header line on the wire.

**Do not manually set `Content-Length` with `setHeader`** to "match" `String.length()`. Doing so risks both wrong byte counts and conflicts with client framing management.

## 6. Complete Java 11 Program: Proving Body and Headers Are Independent

Create the file **`RequestBodyAndHeadersDemo.java`**:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

public class RequestBodyAndHeadersDemo {
    public static void main(String[] args) {
        URI uri = URI.create("https://example.com/api/messages");
        String json = "{\"message\":\"Xin chào\"}";
        byte[] payload = json.getBytes(StandardCharsets.UTF_8);

        HttpRequest post = HttpRequest.newBuilder(uri)
                .setHeader("Content-Type", "application/json; charset=utf-8")
                .setHeader("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
                .build();

        System.out.println("POST method: " + post.method());
        System.out.println("content type: " +
                post.headers().firstValue("content-type").orElse("missing"));
        System.out.println("accept: " +
                post.headers().firstValue("Accept").orElse("missing"));
        System.out.println("body publisher present: " + post.bodyPublisher().isPresent());
        System.out.println("body byte length: " +
                post.bodyPublisher().orElseThrow().contentLength());
        System.out.println("UTF-8 bytes: " + payload.length);
        System.out.println("String UTF-16 length: " + json.length());

        HttpRequest withoutContentType = HttpRequest.newBuilder(uri)
                .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
                .build();
        System.out.println("body without content type: " +
                withoutContentType.bodyPublisher().isPresent());
        System.out.println("header without content type: " +
                withoutContentType.headers().firstValue("Content-Type").isPresent());

        HttpRequest headerOnly = HttpRequest.newBuilder(uri)
                .setHeader("Content-Type", "application/json")
                .GET()
                .build();
        System.out.println("GET content type header: " +
                headerOnly.headers().firstValue("Content-Type").isPresent());
        System.out.println("GET body publisher present: " +
                headerOnly.bodyPublisher().isPresent());

        HttpRequest noBody = HttpRequest.newBuilder(uri)
                .POST(HttpRequest.BodyPublishers.noBody())
                .build();
        System.out.println("POST noBody publisher present: " + noBody.bodyPublisher().isPresent());
        System.out.println("POST noBody bytes: " +
                noBody.bodyPublisher().orElseThrow().contentLength());

        HttpRequest binary = HttpRequest.newBuilder(uri)
                .setHeader("Content-Type", "application/octet-stream")
                .POST(HttpRequest.BodyPublishers.ofByteArray(new byte[] {1, 2, 3}))
                .build();
        System.out.println("binary body bytes: " +
                binary.bodyPublisher().orElseThrow().contentLength());

        HttpRequest mislabeled = HttpRequest.newBuilder(uri)
                .setHeader("Content-Type", "text/plain")
                .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
                .build();
        System.out.println("mislabeled type: " +
                mislabeled.headers().firstValue("Content-Type").orElse("missing"));
        System.out.println("mislabeled length: " +
                mislabeled.bodyPublisher().orElseThrow().contentLength());

        System.out.println("request headers contain content-length: " +
                post.headers().firstValue("Content-Length").isPresent());
    }
}
```

Use JDK 11 or later. With a newer JDK, `--release 11` verifies the code uses only language features and APIs available in Java 11:

```bash
javac --release 11 -encoding UTF-8 RequestBodyAndHeadersDemo.java
java RequestBodyAndHeadersDemo
```

**Verified exact output:**

```text
POST method: POST
content type: application/json; charset=utf-8
accept: application/json
body publisher present: true
body byte length: 23
UTF-8 bytes: 23
String UTF-16 length: 22
body without content type: true
header without content type: false
GET content type header: true
GET body publisher present: false
POST noBody publisher present: true
POST noBody bytes: 0
binary body bytes: 3
mislabeled type: text/plain
mislabeled length: 23
request headers contain content-length: false
```

### 6.1. How to Read the Results

1. `POST` is built with **`Content-Type` and `Accept` headers** along with a body publisher. `headers().firstValue(...)` reads header values; `bodyPublisher()` accesses the body. The two are independent.
2. The JSON string in the example has **22 UTF-16 code units**, yet encodes to **23 UTF-8 bytes**. The publisher's `contentLength()` is `23`, matching `payload.length`.
3. `withoutContentType` **has a body publisher** yet `Content-Type` is absent. The builder **does not infer** a media type from `ofString`.
4. `headerOnly` is a GET with `Content-Type` yet **no body publisher**. This proves a descriptive header does not generate body bytes. It is not a recommendation to set `Content-Type` on bodyless GETs.
5. `POST(BodyPublishers.noBody())` has a publisher attached to the request yet **0 bytes**. Hence "having a publisher" does not equate to "having content".
6. `ofByteArray(new byte[] {1,2,3})` creates a 3-byte body. `application/octet-stream` describes binary content, while the header itself does not transform those three bytes.
7. `mislabeled` has a JSON body created from a string, yet its header declares `text/plain`. Java **does not detect or correct this mismatch**. The server may treat it as plain text, return an error, or apply custom logic.
8. `post.headers()` contains no application-supplied `Content-Length`; that **does not mean** the request cannot send a body or that the client will fail to manage length/framing at execution time.

The program only builds and inspects `HttpRequest` **in memory**, making no Internet access and not depending on responses from `example.com`. This is a proper way to unit-test that descriptions and data are configured correctly.

## 7. Distinguishing Content-Related Headers

| Header | What does it describe? | What should it NOT be mistaken for? |
| --- | --- | --- |
| `Content-Type` | Media type of the **body being sent**, optionally with media-type parameters | Does not auto-generate JSON, multipart, or alter bytes |
| `Accept` | Media type of the **desired response** | Not the format of the outbound body |
| `Content-Encoding` | Content coding already applied to the representation/body, e.g. `gzip` | Not a charset; setting the header alone does not compress data |
| `Content-Length` | Length in **bytes** of the body per HTTP rules | Not `String.length()`; let the HTTP client handle framing |
| `Authorization` | Authentication credentials for the request | Not a data type description; keep secure, avoid logging |
| `Content-Disposition` (when used) | Presentation/filename hint, or metadata inside each multipart part | Does not auto-generate file contents or multipart sections |

**`Content-Type` and `Content-Encoding` are two different dimensions.** For instance, JSON compressed with gzip before sending can carry:

```http
Content-Type: application/json
Content-Encoding: gzip
```

In this case, however, **the body bytes must actually be gzip-compressed data**, not an uncompressed JSON string. Merely adding `Content-Encoding: gzip` in the builder while still using `ofString(json)` sends plain JSON bytes while the header lies. For uncompressed data, do not add a gzip header.

**`Accept-Encoding`**, if used, indicates which response content codings the client can accept; do not confuse it with `Content-Encoding` on the outbound body. Whether responses are automatically decompressed and which algorithms are supported must be checked against `HttpClient` behavior and the application contract.

## 8. Choosing `Content-Type` Matching the Body

Below are common scenarios, all still applicable today:

| Emitted body | Typical `Content-Type` | How to create in Java 11 |
| --- | --- | --- |
| UTF-8 encoded JSON | `application/json` | `BodyPublishers.ofString(json, UTF_8)` |
| UTF-8 plain text | `text/plain; charset=utf-8` | `BodyPublishers.ofString(text, UTF_8)` |
| Binary bytes with no specific media type | `application/octet-stream` | `BodyPublishers.ofByteArray(bytes)` |
| PNG image contents | `image/png` | `BodyPublishers.ofByteArray(pngBytes)` or `ofFile(path)` |
| URL-encoded form | `application/x-www-form-urlencoded` | Publisher emitting string with **each field form-encoded** |
| Multipart | `multipart/form-data; boundary=...` | Publisher emitting valid **multipart structure with boundary matching header** |

`ofFile(path)` reads bytes from a file; it does not infer that a `.png` file is `image/png` or `.json` is `application/json`. When using a custom publisher or file stream, you must know the **actual data** and set the proper header.

**For URL-encoded forms:** the body is not JSON. It typically looks like `name=Lan&city=Ha+Noi` after form-encoding values; spaces can become `+` under form encoding rules. Do not set `Content-Type: application/x-www-form-urlencoded`, send a JSON string, and assume it is valid.

**For multipart:** `boundary` is the delimiter string separating parts in the **body bytes**, and must match the `boundary` parameter of `Content-Type` exactly. `BodyPublishers.ofString` does not create multipart, and `BodyPublishers.ofFile` does not add boundaries. Use a reliable library or multipart builder when sending multiple parts.

## 9. Distinguishing `BodyPublisher` and `BodyHandler`

These two interfaces operate on **opposite data directions**:

- **`HttpRequest.BodyPublisher`:** prepares the bytes of the **outbound request**. Passed into `POST(...)`, `PUT(...)`, or `method(...)`.
- **`HttpResponse.BodyHandler<T>`:** decides how to process the bytes of the **inbound response** into a `String`, `byte[]`, stream, file, or other type. Passed to `HttpClient.send(...)` or `sendAsync(...)`.

Short example:

```java
// Illustrative code: existing HttpClient client and URI uri.
HttpRequest req = HttpRequest.newBuilder(uri)
        .setHeader("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                "{\"id\":7}", StandardCharsets.UTF_8))
        .build();

HttpResponse<String> response = client.send(
        req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

This snippet is **not standalone**: it requires imports for `HttpRequest`, `HttpResponse`, `StandardCharsets`; providing `client` and `uri`; handling `IOException` and `InterruptedException`; and a real network endpoint. No fixed status code or response is assumed.

**Common mistake:** setting `Accept: application/json` does not replace parsing the JSON response. `BodyHandlers.ofString(UTF_8)` only decodes bytes into a `String`; to obtain structured objects from JSON, use an appropriate JSON parser/serializer.

## 10. Sending Bodies from Streams or Files and Current Considerations

### 10.1. `BodyPublishers` Options

| Publisher | Data source | Is length usually known upfront? |
| --- | --- | --- |
| `noBody()` | Emits no bytes | Yes: 0 |
| `ofString(s, charset)` | Bytes encoded from String | Yes: byte count |
| `ofByteArray(bytes)` | Byte array | Yes: byte count |
| `ofFile(path)` | File contents | Depends on publisher's file access and info |
| `ofInputStream(supplier)` | InputStream created by supplier at send time | Usually unknown beforehand; check `contentLength()` |
| `fromPublisher(publisher)` | Publisher of `ByteBuffer`s | Not known by default unless supplied |

All APIs above have existed since Java 11. If the body is a large file or streaming source, you should not necessarily load it all into a `byte[]` or `String` upfront; pick a publisher supporting incremental emission to control memory. Still, you need size-limit policies, timeouts, and appropriate I/O error handling.

### 10.2. Considerations When a Request Must Be Re-Sent

For a body created via `ofInputStream(supplier)`, the supplier may be called **each time the client subscribes**. Retries, redirects, or re-authentication may require replaying the body; therefore the supplier must be able to create a valid fresh stream when required by contract, rather than blindly returning an already-exhausted `InputStream`.

An `HttpRequest` after `build()` has an immutable configuration, yet this does not guarantee **external source contents** such as files or streams remain immutable. Consider consistency and safety when retrying critical data.

Do not set a `Content-Length` header by guesswork to "fix" an unknown stream length. Let the HTTP client pick valid framing and specify exact size only when supported by the publisher API and required by contract.

## 11. Common Mistakes and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Server reports empty body despite `Content-Type: application/json` | Only set header, forgot to attach body publisher | Attach `POST(BodyPublishers.ofString(json, UTF_8))` or suitable publisher |
| Server fails to parse JSON | Body is not valid JSON or `Content-Type` is wrong/missing | Serialize real JSON, encode UTF-8, declare right media type |
| Server returns HTTP `415 Unsupported Media Type` | Media type is not accepted by endpoint | Check contract and `Content-Type` |
| Server returns HTTP `400 Bad Request` | Malformed data, broken JSON, or validation failure | Inspect server error, validate/serialize body per schema |
| Server returns HTTP `406 Not Acceptable` | Server cannot return a media type satisfying `Accept` | Check response formats supported by the endpoint |
| Vietnamese characters are garbled | Charset used to encode body mismatches server's decode charset | Enforce consistent UTF-8 rules; inspect actual bytes |
| `Content-Length` does not match `String.length()` | Unicode characters can use multiple UTF-8 bytes | Count encoded bytes; let client manage `Content-Length` |
| `Content-Type` present yet `bodyPublisher().isPresent() == false` | Header and body are independent | Check request method and publisher |
| `bodyPublisher().isPresent() == true` yet no content | Publisher like `noBody()` emits 0 bytes | Check `contentLength()` and actual data source |
| Thinking `Accept` controls outbound format | `Accept` only describes desired response | Set `Content-Type` for body and `Accept` for response as appropriate |
| Setting `Content-Encoding: gzip` yet sending uncompressed JSON text | Header misstates content coding | Actually gzip-compress bytes or remove header |
| Multipart fails to split parts | `boundary` does not match body bytes | Construct valid multipart structure and boundary |
| Application tries to set `Content-Length` manually | HTTP client may restrict self-managed headers | Do not add manually; inspect publisher length and use supported APIs |
| HTTP request builds successfully yet gets no response | `build()` performs no network I/O | Call `HttpClient.send`/`sendAsync` and handle response |
| Logs expose tokens or sensitive data | Logging raw headers/body | Redact `Authorization`, cookies, personal info before logging |

HTTP codes 400, 406, and 415 are merely **examples of responses a server may choose**, not outcomes guaranteed by Java's `HttpClient`. Actual responses depend on the specific server and contract.

## 12. Security and Best Practices

1. **Design data first, metadata second:** know precisely whether you are sending JSON, a form, a file, or a byte stream; serialize and encode first, then choose the corresponding `Content-Type`. Never use headers to patch malformed bodies.
2. **Keep directions straight:** `Content-Type` for outbound request content, `Accept` for desired response; `Content-Encoding` only when the body actually underwent that content coding.
3. **Do not build JSON by concatenating user input** when inputs can be complex; use a proper JSON serializer to escape and validate, avoiding syntax corruption.
4. **Choose UTF-8 consistently** for JSON and text when supported by the endpoint; do not rely on the platform default charset.
5. **Do not hard-code or log secrets.** Limit what is printed from headers, queries, and bodies; avoid logging credentials, tokens, cookies, or personal data.
6. **Bound body sizes and validate file/stream sources** to prevent unbounded memory growth, unchecked I/O, and unintended data exfiltration.
7. **Inspect `request.headers()` and `request.bodyPublisher()` in unit tests** to verify configuration; remember this does not verify wire-level HTTP communication end-to-end.
8. **Handle actual responses** via status codes, headers, body handlers, and timeouts. Having the right headers does not guarantee the server accepts the content.
9. **Use HTTPS** for sensitive data; also validate target URIs and redirect policies to avoid leaking bodies or tokens to untrusted hosts.
10. **Use current Java 11+ APIs:** `HttpRequest.Builder`, `BodyPublisher`, and `HttpClient` continue to be maintained in modern JDKs.

## 13. Self-Check Exercises

**Question 1:** If the builder only calls `setHeader("Content-Type","application/json")` and then `GET().build()`, does a body appear automatically?  
**Answer:** No. Headers do not create body bytes; this GET request has no body publisher.

**Question 2:** If you call `POST(BodyPublishers.ofString(json))` without setting `Content-Type`, is a body sent?  
**Answer:** There is a publisher for the body; however, no JSON media type is attached automatically. The server may process it differently than expected.

**Question 3:** How do `Content-Type` and `Accept` differ?  
**Answer:** `Content-Type` describes the outbound request body; `Accept` describes the desired response type from the server.

**Question 4:** A JSON String is 22 Java code units long yet 23 bytes in UTF-8. Which number should `Content-Length` be based on?  
**Answer:** Body bytes per HTTP rules, not `String.length()`; let the client manage headers/framing.

**Question 5:** Does `POST(BodyPublishers.noBody())` have `bodyPublisher().isPresent()` equal to `true`?  
**Answer:** Yes, because a publisher was attached; however, `contentLength()` equals `0`, with no body bytes.

**Question 6:** Can you send uncompressed JSON data while setting `Content-Encoding: gzip` so the server compresses it?  
**Answer:** No. The header states that the body **has already been encoded/compressed with gzip**, so you must actually compress it before sending.

**Question 7:** Is `HttpResponse.BodyHandlers.ofString(...)` used for the request body or the response body?  
**Answer:** For the **inbound response body**; the request body is emitted via `HttpRequest.BodyPublisher`.

**Question 8:** If the body is a PNG image, is setting `Content-Type: image/png` enough?  
**Answer:** No. You must supply the **actual PNG image bytes** via a publisher; the header only describes the content type.

## 14. Takeaways

- **Body = actual data bytes**, emitted via `HttpRequest.BodyPublisher`.
- **Headers = metadata** describing the request; `Content-Type` describes the outbound body, `Accept` describes the desired response.
- **Headers can exist without a body**, or **a body can exist without `Content-Type`**. `build()` does not reconcile mismatches.
- `BodyPublishers.ofString` encodes as UTF-8 by default; it does not produce valid JSON or set a JSON media type automatically.
- **Body length is in bytes**, not `String.length()`; `BodyPublisher.contentLength()` can be positive, 0, or negative when unknown.
- For JSON, files, binary data, forms, or multipart, **actual bytes** and `Content-Type` must both satisfy the API contract. `Content-Encoding` only declares a content coding already applied.
- `HttpClient.send` / `sendAsync` are what actually transmit data; distinguish `BodyPublisher` for requests from `BodyHandler` for responses.

**Official documentation:** [JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321); [Java 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html); [Java 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html); [Java 11 — BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html); [Java 11 — BodyPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html); [Java 25 — BodyPublisher](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html); [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259).