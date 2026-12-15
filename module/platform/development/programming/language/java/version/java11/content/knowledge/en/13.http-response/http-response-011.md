# Java 11+ — HTTP Response: Testing Encoding Errors, Empty Responses, and Malformed Data

## 1. Objectives and three error groups to distinguish

Java 11 promoted `java.net.http.HttpClient` and `HttpResponse` into the standard API. A response has at least three layers of information that must be tested independently:

1. **HTTP protocol:** `statusCode()` and headers tell what status the server returned; a `2xx`, `4xx`, or `5xx` code does not completely tell whether the body content is valid for business logic.
2. **Bytes and charsets:** the body arriving from the network is **bytes**. If you choose `BodyHandlers.ofString(...)`, Java must decode bytes into a `String` using a charset. Invalid bytes or a misdeclared charset can produce unwanted characters while the HTTP receipt still succeeds.
3. **Application data structure:** a string can be completely valid UTF-8 yet **violate the format/schema**, such as missing required fields, wrong types, missing delimiters, out-of-range values, or invalid JSON.

In addition, a response with an **empty body** can be completely valid (such as HTTP `204 No Content`) or a business error (such as an endpoint required to return a document). Therefore, do not treat all empty responses, all encoding-corrupted bodies, and all error statuses as the same exception type.

This lesson uses APIs that remain suitable for modern Java: `HttpClient`, `HttpRequest`, `HttpResponse.BodyHandlers`, `StandardCharsets`, `CharsetDecoder`, and testing with a locally running HTTP server. The main program is compatible with **Java 11**; it requires no third-party libraries, Internet access, or production service.

## 2. `BodyHandler` determines how the response body is received

A real request is typically sent like this:

```java
// Illustrative snippet inside a method declaring/initializing client and request.
// Must catch or declare IOException and InterruptedException.
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
String body = response.body();
```

`HttpResponse.BodyHandlers` offers ways to receive the body for different purposes:

| BodyHandler | Return type | When to use? |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `HttpResponse<String>` | Text responses; uses charset declared in `Content-Type` if supported, otherwise falls back to UTF-8. |
| `BodyHandlers.ofString(StandardCharsets.UTF_8)` | `HttpResponse<String>` | Application protocol **mandates** UTF-8 responses; does not rely on charset from headers. |
| `BodyHandlers.ofByteArray()` | `HttpResponse<byte[]>` | Need to inspect **exact bytes**, enforce strict decoding error checks, or save binary fixtures. |
| `BodyHandlers.discarding()` | `HttpResponse<Void>` | Intentionally discard the body; cannot validate content afterward. |
| `BodyHandlers.ofInputStream()` | `HttpResponse<InputStream>` | Stream the body when avoiding holding all of it in RAM; caller must read/close the stream. |

**Important point:** standard predefined body handlers **do not automatically reject a response just because the status is 4xx/5xx**. An `HttpResponse<String>` can contain HTTP `422` and a body describing the error; checking `statusCode()` is the application code's responsibility. This is crucial when writing tests: do not just write `assertDoesNotThrow(client.send(...))` and assume the request succeeded.

## 3. Testing encoding errors: declared charset vs. actual bytes

### 3.1. `ofString()` and `ofString(Charset)` differ

Per the Java 11 Javadoc:

- `BodyHandlers.ofString()` picks the charset from the response's `Content-Type`. If no suitable header exists or the charset is unsupported, it defaults to **UTF-8**.
- `BodyHandlers.ofString(StandardCharsets.UTF_8)` uses the charset **explicitly specified by the caller**, even if the server declares another charset.
- `BodyHandlers.ofByteArray()` **does not decode**; bytes remain intact for the application to inspect later.

For example, suppose the server actually emits `Café` in ISO-8859-1: the letter `é` is byte `E9`, whereas in UTF-8 it must be `C3 A9`. If the header is `Content-Type: text/plain; charset=ISO-8859-1`, `ofString()` can decode it properly, whereas forcing UTF-8 treats byte `E9` as invalid and can produce the replacement character `U+FFFD`.

```java
HttpResponse<String> fromHeader = client.send(
        request, HttpResponse.BodyHandlers.ofString());

HttpResponse<String> forcedUtf8 = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

These two lines are only **syntax illustrations**; `client`/`request` must be defined, and each call makes a separate HTTP request. If business rules specify "all responses are UTF-8", **forcing UTF-8 and checking validity** is usually better than trusting that headers can never be wrong.

**Never blindly trust a charset header:** the header states the *declared* format, not proof that the actual bytes match. Also do not guess encodings from display language, filenames, or output that "looks right".

### 3.2. Truncated/corrupted UTF-8 bytes can be replaced with `U+FFFD`

For example, the two bytes `C3 28` **are not valid UTF-8**: after `C3`, a continuation byte is required, which `28` is not. When using `ofString()` in the JDK, decoding may **replace invalid bytes with `U+FFFD`** to complete the `String`; it does not necessarily throw `MalformedInputException` to the caller.

Therefore, the following checks mean different things:

- `response.statusCode() == 200`: the server sent status 200.
- `response.body().contains("\uFFFD")`: the string **contains the replacement character** — a clue worth checking; however, `U+FFFD` could also have been validly sent as a genuine Unicode character.
- **Strictly decoding the raw bytes:** confirming whether bytes conform to the charset using a `CharsetDecoder` configured with `CodingErrorAction.REPORT`.

If you must **reliably** detect invalid UTF-8 bytes, do not just look for `U+FFFD` after decoding. Receive `byte[]` and use a strict decoder:

```java
// Illustrative snippet inside a method with throws IOException/InterruptedException.
HttpResponse<byte[]> raw = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

String text;
try {
    text = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(raw.body()))
            .toString();
} catch (CharacterCodingException ex) {
    // Decoding error: response is not valid UTF-8 per contract.
    throw new IllegalArgumentException("Invalid UTF-8 response", ex);
}
```

Required imports include `java.nio.ByteBuffer`, `java.nio.charset.StandardCharsets`, `CodingErrorAction`, and `CharacterCodingException`. The snippet above is not a complete program, but the program in section 7 implements the exact same rule.

**Do not confuse network errors with charset errors:** when a connection drops or HTTP fails while receiving the body, `HttpClient.send` can throw `IOException`. A `CharacterCodingException` thrown when you actively decode bytes strictly is a **content** error; they require different messages and handling.

### 3.3. Unsupported charset header

`BodyHandlers.ofString()` is documented in Java 11 to use UTF-8 when the charset from `Content-Type` is **absent or unsupported**. That provides a consistent default, yet **does not mean the response satisfied the contract**.

If an API requires `application/json; charset=UTF-8` and the server returns `charset=not-a-real-charset`, tests should catch the contract/header violation rather than merely inspecting the UTF-8-decoded string. Besides charset, check **media type** too when the protocol requires JSON or another format.

## 4. Empty responses: distinguishing status, byte count, and business rules

A response with an empty body is not necessarily abnormal:

| Scenario | Common meaning | What to test? |
| --- | --- | --- |
| HTTP `204 No Content` | Successful response **without a body** per HTTP semantics. | `statusCode() == 204`, empty body; client does not attempt to parse data. |
| HTTP `200 OK` with 0-byte body | Connection succeeded, yet content is empty. | Accept or error per **endpoint contract**; do not equate with `204`. |
| HTTP `200` where `""` is valid | Endpoint may permit an empty string. | Check business conditions; do not automatically force empty data into an error. |
| HTTP `200` with mandatory JSON | 0 bytes is normally **not** a valid JSON document. | Parse/validate reports missing data; do not treat `""` as an object or `null`. |
| HTTP `404` or `422` with error body | Body carries error description, may be empty or non-empty. | Check status and **error payload** schema; do not parse as success payload. |

With `BodyHandlers.ofString()`, a normal empty body is `""`, so you can check `response.body().isEmpty()`. With `BodyHandlers.ofByteArray()`, check `response.body().length == 0`. With `BodyHandlers.discarding()`, the body is `Void` (normally `null`), which is not proof the server sent 0 bytes because **the caller actively discarded the body**.

Do not use `trim().isEmpty()` or `strip().isEmpty()` if the protocol distinguishes **0 bytes** from whitespace/newline strings. A body `"   "` has three characters even though `strip()` yields an empty string.

For `HEAD` and certain bodyless statuses like `204`, apply the specific HTTP rules. **`Content-Length: 0` and an actually 0-byte body do not always mean the exact same thing** across all methods and statuses. Thus testing responses must combine status, headers, received bytes, and contract.

## 5. Malformed data: successful decoding does not mean valid

Suppose an endpoint returns a very simple text format:

```text
count=42
```

The application requires **exact** `count=` followed by a non-negative integer within `int` bounds, with no trailing characters. The following responses are invalid per the illustrative contract:

```text
count=abc
```

```text
count=-1
```

```text
count=999999999999999999999999
```

These are **structure or value errors**, not charset errors: all of these strings can be completely valid UTF-8. A parser for *this exact illustrative format* can use `Pattern` and `Integer.parseInt`:

```java
private static final Pattern COUNT = Pattern.compile("count=([0-9]+)");

static int parseCount(String text) {
    Matcher match = COUNT.matcher(text);
    if (!match.matches()) {
        throw new IllegalArgumentException("Invalid count format");
    }
    try {
        return Integer.parseInt(match.group(1));
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException("Count out of range", ex);
    }
}
```

This snippet requires `java.util.regex.Pattern` and `Matcher` and must live inside a class. `matches()` enforces that the **entire string** conforms; the `parseInt` branch rejects numbers exceeding `int` range. It is solely a parser for the single-field `count=...` protocol, **not a JSON parser**.

For real JSON data, do not replace parsing with regex/`contains`/`startsWith("{")`. Use a modern JSON library managed by the project (such as Jackson or JSON-B) to parse, then validate **schema and business rules**:

- Syntactically broken JSON: missing braces, trailing commas, invalid escapes.
- Syntactically valid yet wrong schema: `{"count":"42"}` when the contract requires a **number**, not a string; required fields missing.
- Formally valid schema yet invalid values: out-of-range numbers, unsupported statuses, nonsensical data.
- Error statuses returning JSON with an **error** schema differing from the **success** schema.

Illustrative fixture examples (not outputs of the program running below):

```json
{"count":42}
{"count":"not-a-number"}
{"count":
```

These are three separate samples: the first can be valid, the second has the wrong type per a numeric `count` contract, and the third has broken JSON syntax. Tests should assert the **exact error kind** and useful error details, rather than only asserting that the parser "throws some exception".

## 6. Layering response validation in a controlled way

An easily testable validation pipeline should keep this order:

1. **Check transport:** did `client.send(...)` return a response or throw `IOException`/`InterruptedException`? If the request failed before getting a response, do not fabricate HTTP `500`.
2. **Check status:** if the code is outside the endpoint's accepted success group, handle it as an error response. Never parse an error body with the success schema.
3. **Check Content-Type and charset contract:** if UTF-8 text is required, know what charset must be used; do not assume every binary body can use `ofString()`.
4. **Read bytes or decode strictly:** when invalid bytes must be rejected, use `ofByteArray()` followed by a `CharsetDecoder` with `REPORT`; if policy allows replacement, use strings with proper checks.
5. **Check empty body:** apply rules per `204`, `200`, or specific endpoint; decide whether `""` is valid.
6. **Parse with the proper format parser:** JSON/XML/CSV/Protobuf each need their own parser; the illustration in section 5 applies only to the `count=...` protocol.
7. **Validate schema and values:** require mandatory fields, types, ranges, and relationships.
8. **Map to a typed result:** the application can return `Success<T>` / `DomainError` or throw a structured domain exception; avoid treating ambiguous error strings as success data.

Layering helps unit and integration tests pinpoint **where something went wrong**: HTTP status, encoding, empty body, syntax, schema, or business data.

## 7. Complete Java 11 program: simulating responses via a local HTTP server

The following program uses `com.sun.net.httpserver.HttpServer` in JDK module `jdk.httpserver` to spin up a **loopback server** on an OS-assigned port. It accesses neither the Internet nor external APIs. The client sends real HTTP requests to test endpoints covering:

- ISO-8859-1 header matching bytes;
- Wrongly forcing UTF-8 charset;
- Invalid UTF-8 bytes, default decoding vs. strict decoding;
- Empty `204` and empty `200` responses;
- Valid `count=42` and malformed `count=abc` payloads;
- HTTP `422` with an error body.

Save as **`HttpResponseEdgeCasesDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class HttpResponseEdgeCasesDemo {
    private static final Pattern COUNT = Pattern.compile("count=([0-9]+)");

    static void respond(HttpExchange exchange, int status, String contentType, byte[] bytes)
            throws IOException {
        exchange.getResponseHeaders().set("Content-Type", contentType);
        if (bytes.length == 0 || status == 204) {
            exchange.sendResponseHeaders(status, -1);
            exchange.close();
            return;
        }
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    static HttpRequest get(URI base, String path) {
        return HttpRequest.newBuilder(base.resolve(path)).GET().build();
    }

    static int parseCount(String text) {
        Matcher match = COUNT.matcher(text);
        if (!match.matches()) {
            throw new IllegalArgumentException("Invalid count format");
        }
        try {
            return Integer.parseInt(match.group(1));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Count out of range", ex);
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        server.createContext("/latin1", exchange -> respond(exchange, 200,
                "text/plain; charset=ISO-8859-1",
                "Caf\u00E9".getBytes(StandardCharsets.ISO_8859_1)));
        server.createContext("/bad-utf8", exchange -> respond(exchange, 200,
                "text/plain; charset=UTF-8",
                new byte[]{(byte) 0xC3, (byte) 0x28}));
        server.createContext("/no-content", exchange -> respond(exchange, 204,
                "text/plain; charset=UTF-8", new byte[0]));
        server.createContext("/ok-empty", exchange -> respond(exchange, 200,
                "text/plain; charset=UTF-8", new byte[0]));
        server.createContext("/valid", exchange -> respond(exchange, 200,
                "text/plain; charset=UTF-8",
                "count=42".getBytes(StandardCharsets.UTF_8)));
        server.createContext("/bad-structure", exchange -> respond(exchange, 200,
                "text/plain; charset=UTF-8",
                "count=abc".getBytes(StandardCharsets.UTF_8)));
        server.createContext("/http-error", exchange -> respond(exchange, 422,
                "text/plain; charset=UTF-8",
                "invalid payload".getBytes(StandardCharsets.UTF_8)));

        server.start();
        try {
            URI base = URI.create("http://127.0.0.1:" + server.getAddress().getPort());
            HttpClient client = HttpClient.newHttpClient();

            HttpResponse<String> latin1 = client.send(get(base, "/latin1"),
                    HttpResponse.BodyHandlers.ofString());
            System.out.println("declared-charset-correct=" +
                    latin1.body().equals("Caf\u00E9"));

            HttpResponse<String> forcedUtf8 = client.send(get(base, "/latin1"),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println("wrong-charset-replacement=" +
                    forcedUtf8.body().contains("\uFFFD"));

            HttpResponse<String> defaultDecoded = client.send(get(base, "/bad-utf8"),
                    HttpResponse.BodyHandlers.ofString());
            System.out.println("malformed-default-replacement=" +
                    defaultDecoded.body().contains("\uFFFD"));

            HttpResponse<byte[]> raw = client.send(get(base, "/bad-utf8"),
                    HttpResponse.BodyHandlers.ofByteArray());
            try {
                StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT)
                        .onUnmappableCharacter(CodingErrorAction.REPORT)
                        .decode(ByteBuffer.wrap(raw.body()));
                System.out.println("strict-utf8=unexpected-success");
            } catch (CharacterCodingException ex) {
                System.out.println("strict-utf8=CharacterCodingException");
            }

            HttpResponse<String> noContent = client.send(get(base, "/no-content"),
                    HttpResponse.BodyHandlers.ofString());
            System.out.println("204-empty=" +
                    (noContent.statusCode() == 204 && noContent.body().isEmpty()));

            HttpResponse<String> okEmpty = client.send(get(base, "/ok-empty"),
                    HttpResponse.BodyHandlers.ofString());
            System.out.println("200-empty=" +
                    (okEmpty.statusCode() == 200 && okEmpty.body().isEmpty()));

            HttpResponse<String> good = client.send(get(base, "/valid"),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println("parsed-count=" + parseCount(good.body()));

            HttpResponse<String> bad = client.send(get(base, "/bad-structure"),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            try {
                parseCount(bad.body());
                System.out.println("bad-structure=unexpected-success");
            } catch (IllegalArgumentException ex) {
                System.out.println("bad-structure=IllegalArgumentException");
            }

            HttpResponse<String> failure = client.send(get(base, "/http-error"),
                    HttpResponse.BodyHandlers.ofString());
            System.out.println("http-error-status=" + failure.statusCode());
            System.out.println("http-error-body-nonempty=" + !failure.body().isEmpty());
        } finally {
            server.stop(0);
        }
    }
}
```

The program uses **module `jdk.httpserver`** to build the fixture; a JDK containing this module is required. Compile and run:

```bash
javac --release 11 --add-modules jdk.httpserver HttpResponseEdgeCasesDemo.java
java --add-modules jdk.httpserver HttpResponseEdgeCasesDemo
```

**Verified stdout:**

```text
declared-charset-correct=true
wrong-charset-replacement=true
malformed-default-replacement=true
strict-utf8=CharacterCodingException
204-empty=true
200-empty=true
parsed-count=42
bad-structure=IllegalArgumentException
http-error-status=422
http-error-body-nonempty=true
```

Explanation:

- The first two lines compare decoding via `Content-Type` against deliberately forcing the wrong charset, showing that HTTP receipt succeeding does not prove the string was decoded properly.
- `malformed-default-replacement=true` reflects invalid UTF-8 bytes `C3 28` decoded into a `String`.
- `strict-utf8=CharacterCodingException` confirms **the raw bytes are invalid**, without relying on checking whether the string contains `U+FFFD`.
- `204-empty=true` and `200-empty=true` both yield empty bodies yet carry **different statuses**; business rules must decide whether an empty 200 response is valid.
- `parsed-count=42` and `bad-structure=IllegalArgumentException` verify both valid formatting and structural failure after decoding.
- `http-error-status=422` and `http-error-body-nonempty=true` prove `BodyHandlers.ofString()` still receives the error body; reading `body()` alone is not enough to know the request succeeded.
- The server listens only on loopback and `server.stop(0)` in `finally` shuts down the server after testing. The port is assigned dynamically, avoiding hard-coded ports that may already be in use.

If executed in a sandboxed environment that blocks loopback sockets, the program may encounter server-open/connect errors **due to environment restrictions**, not Java syntax; in that case, separate byte/parser unit tests or use a project-supported mock HTTP client. The program does not connect to the Internet.

## 8. Designing tests: what to assert and what NOT to assert?

You can organize the test suite by layer:

| Test | Fixture | Recommended assertion |
| --- | --- | --- |
| **Correct charset** | ISO-8859-1 bytes and matching header | Resulting string equals expected value, not just checking status 200. |
| **Wrong declared charset** | Header mismatches actual bytes | Detect mismatch per format contract; do not rely on no exception being thrown. |
| **Malformed UTF-8** | Bytes `C3 28` | Strict decoder throws `CharacterCodingException`; preserve raw bytes for analysis. |
| **Empty UTF-8** | 0-byte body | Empty string or 0-length `byte[]` per handler; decide permitted statuses. |
| **`204 No Content`** | Server returns 204 without body | Status 204 and empty body; do not unconditionally invoke success parser. |
| **Empty `200` with mandatory payload** | Server returns 200 and 0 bytes | Report missing-payload error per business logic; do not return a dummy object. |
| **Malformed structure** | Correctly decoded string, `count=abc` | Validator/parser reports wrong format/type; do not misclassify as charset error. |
| **Value out of bounds** | String `count=999999999999999` | Numeric parser reports out-of-range value; do not truncate silently. |
| **HTTP error with body** | `422` and error message | Client still exposes status and body; handle per error contract. |
| **Binary payload read as String** | Random bytes / an image file | Use `ofByteArray`; never treat a string with replacement characters as accurate data. |

In real tests, **assert exact values or exceptions**, rather than just printing lines. With JUnit 5, for instance, use `assertEquals`, `assertThrows`, and `assertArrayEquals`. The examples in section 7 use `System.out.println` so learners can run them on plain Java 11 without configuring dependencies. When integrating into CI, convert checks into assertions so tests **genuinely fail** when conditions are unmet.

When testing JSON data, include cases for missing fields, mistyped fields, malformed JSON syntax, JSON `null` (distinct from an empty body), empty object `{}`, array instead of object, wrong encoding, and responses with an error schema. Never use a single `isEmpty()` check across all those cases.

## 9. Notes on `sendAsync` and HTTP errors

When calling `HttpClient.sendAsync(...)`, you get a `CompletableFuture<HttpResponse<T>>`. Network or body-subscriber errors can cause the future to **complete exceptionally**, whereas HTTP statuses `422` or `500` are still normal responses at the HTTP level:

```java
// Illustrative snippet, requires client and request.
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.thenApply(response -> {
    if (response.statusCode() / 100 != 2) {
        throw new IllegalStateException(
                "HTTP status " + response.statusCode());
    }
    return response.body();
});
```

Requires `import java.util.concurrent.CompletableFuture`. The snippet above illustrates **turning a failed HTTP status into an application error**, whereas `sendAsync` itself **does not** do that. In real async pipelines, retain the resulting future reference, handle completion exceptions, timeouts/cancellations, and avoid swallowing exceptions.

Do not retry infinitely just because an exception occurred: retries depend on whether the request is idempotent, whether the server may already have received the body, status code, backoff policy, and retry budget. **Schema parsing** errors are rarely fixed by immediate retries; fix the data contract or coordinate with the provider.

## 10. Error taxonomy in production applications

An easily observable classification scheme might include:

- `TRANSPORT_ERROR` — DNS, connection reset, timeout, or body-receipt error; typically tied to `IOException`/future failure.
- `HTTP_STATUS_ERROR` — response received, yet status is outside the accepted policy.
- `UNSUPPORTED_MEDIA_TYPE` or `CHARSET_CONTRACT_ERROR` — header/format violates the contract.
- `INVALID_ENCODING` — bytes cannot be decoded under the required charset with a strict decoder.
- `EMPTY_BODY_ERROR` — body is empty, yet the endpoint must provide a payload.
- `SYNTAX_ERROR` — decoded text is readable, yet format (e.g., JSON) fails to parse.
- `SCHEMA_ERROR` — parsed successfully, yet missing fields, wrong types, or invalid relationships.
- `DOMAIN_VALIDATION_ERROR` — structurally valid, yet values violate business rules.

These labels are solely **application-design suggestions**, not official Java HttpClient exception names. Each category should produce clear diagnostic messages and observability metrics, while **never logging raw bodies containing tokens, passwords, or personal data**. You may log status, sanitized endpoint, media type, byte count, error category, trace ID, and controlled samples per security policy.

For very large bodies, `BodyHandlers.ofByteArray()` and `ofString()` can hold the entire payload in RAM. For untrusted or overly large payloads, use `BodyHandlers.ofInputStream()` or another streaming approach and enforce byte and time limits. Remember to close `InputStream` when using this handler; `Content-Length` may be absent or inaccurate, so never rely on that header as the sole guarantee of safe size.

## 11. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Status 200 means the body decoded properly and matches the schema." | No: status, encoding, and schema must be verified independently. |
| "`ofString()` always uses UTF-8 even when the server declares a charset." | No: the default overload uses the charset in `Content-Type` if supported, falling back to UTF-8 only otherwise. |
| "`ofString(StandardCharsets.UTF_8)` obeys `Content-Type`." | No: this overload uses the explicitly specified charset. |
| "Corrupted UTF-8 bytes always throw an exception from `client.send(... ofString())`." | Not guaranteed: the string may contain `U+FFFD` from replacement. |
| "A string containing `U+FFFD` definitely means corrupted bytes." | Not guaranteed: that character can appear legitimately; a `REPORT` decoder verifies the bytes. |
| "Empty body and network error are both `null`." | No: an empty body can be `""`/empty array; network errors are reported via exceptions/futures. |
| "`204` and an empty `200` are completely equivalent." | No: the statuses carry different HTTP semantics; the contract dictates handling. |
| "`BodyHandlers.discarding()` returning `null` means the server sent zero bytes." | No: the client itself discarded the body, leaving no content to inspect. |
| "A body being valid UTF-8 string means it is valid JSON." | No: JSON syntax must be parsed. |
| "Syntactically valid JSON means all fields have right types and values." | No: schema + domain validation are still needed. |
| "You can use the `count` regex as a JSON parser." | No: the regex in section 5 is for a single-field example protocol, not general JSON. |
| "`HttpClient.send` automatically throws an exception for all HTTP 4xx/5xx." | No: it normally returns an `HttpResponse` with status and body. |
| "The `Content-Length` header guarantees exact body size." | No: untrusted sources can omit or misstate the header; enforce actual byte limits. |
| "Integration tests must call production APIs." | No: a local fixture server with deterministic payloads is usually sufficient and far safer. |

## 12. Practical checklist

1. **Verify status first:** define whether the endpoint accepts `200`, `201`, `204`, or other codes; error bodies have their own schema.
2. **Pick the right body handler:** use `ofString` for text, `ofByteArray` when exact bytes matter, streaming for large payloads.
3. **Verify charset contract:** `Content-Type` headers can be wrong; if UTF-8 is mandatory, decode strictly when invalid bytes must be rejected.
4. **Distinguish empty bodies:** `204` is valid per HTTP; an empty `200` may be valid or an error depending on the API. Do not treat `""` and JSON `null` as equivalent.
5. **Parse with an appropriate parser:** JSON needs a JSON library, not `contains` or regexes to "validate" JSON.
6. **Validate schema and business rules:** check required fields, types, ranges, valid values, and error schemas.
7. **Test both positive and negative cases:** matching/mismatched charset bytes, malformed UTF-8, empty 200/204, invalid syntax/schema, and HTTP 4xx with bodies.
8. **Prevent leaking sensitive data in logs:** log error categories and controlled metadata instead of raw payloads.
9. **Bound resources:** for large responses use streaming, max byte limits, and timeouts; do not trust `Content-Length` as a quota.
10. **Separate production code from test fixtures:** use a local HTTP server or suitable mocks for deterministic tests without Internet dependency.

### Official, current documentation

- [Oracle Java SE 11 — `HttpResponse.BodyHandlers`: `ofString`, `ofByteArray`, `discarding`, and charset](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Oracle Java SE 25 — `HttpResponse.BodyHandlers`: contracts continue to be maintained](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Oracle Java SE 11 — `HttpResponse.BodyHandler` and `ResponseInfo`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html)
- [Oracle Java SE 11 — `CharsetDecoder` and `CodingErrorAction.REPORT`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/CharsetDecoder.html)
- [Oracle Java SE 11 — `HttpClient`: `send` and `sendAsync`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Oracle Java SE 11 — `HttpServer` for local HTTP fixtures](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)