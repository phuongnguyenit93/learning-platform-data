# Testing Content Types, Character Encodings, and Invalid Data

An HTTP message can reach the server successfully yet still fail to be processed: the client declares JSON while sending plain text, uses an incompatible character encoding, compresses data improperly, or sends syntactically valid JSON that violates business rules. Conversely, the server may process the request properly yet return a representation the client does not accept, or a body whose bytes do not match the declared `Content-Type`.

This lesson belongs to the **Communication Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module scope covers understanding the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; and practicing reading messages, analyzing caching, redirects, content negotiation, and transport errors so client–server communication is semantically accurate. Here, we focus on verifying **content types**, **character encodings**, and **invalid data handling paths** on both request and response sides.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish the roles of `Content-Type`, `Accept`, the `charset` parameter, `Content-Encoding`, and `Accept-Encoding`.
2. Verify request and response media types, including JSON, text, form, multipart, and error representations.
3. Validate actual UTF-8 bytes, detect BOMs, malformed byte sequences, and headers declaring the wrong character encoding.
4. Choose and test appropriate status codes for invalid payloads, especially `400`, `406`, `413`, `415`, and `422`.
5. Design negative tests that distinguish syntax errors, semantic errors, content negotiation errors, and framing errors.
6. Use `curl` and Java `HttpClient`/JUnit 5 to verify observed behavior, while knowing when to inspect actual bytes on the wire.

## 2. Map from Headers to Data

Suppose a client creates the following request:

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Accept-Encoding: gzip

{"name":"Hà","age":24}
~~~

Read the request in three layers:

- **Format of the data being sent:** `Content-Type: application/json` states that the request content is JSON. From that, the server selects an appropriate parser.
- **Response format the client desires:** `Accept: application/json` describes the representation the client can accept. It does not turn the request body into JSON.
- **Representation encoding/compression:** `Accept-Encoding: gzip` says the client is capable of receiving gzip content coding in the response. It **does not specify** whether text uses UTF-8, ISO-8859-1, or any other character encoding.

| Component | Where it appears | Purpose | Common confusion |
| --- | --- | --- | --- |
| `Content-Type` | Request or response | Declares the representation's media type, optionally with parameters like `charset` | Thinking it is a request to choose the response type |
| `Accept` | Request | Declares acceptable response media types, optionally with wildcards and `q` weights | Thinking it specifies the request body type |
| `charset` | Parameter of some media types | Interprets text bytes into characters per the applicable format | Thinking every media type defines this parameter |
| `Content-Encoding` | Request or response | Declares applied content coding, e.g. `gzip` | Confusing gzip compression with UTF-8 character encoding |
| `Accept-Encoding` | Request | Declares content codings the response may use | Thinking it specifies charset |
| `Accept-Charset` | Request | Optional character encoding negotiation for media types that support it | Assuming it must always be present when using JSON |
| `Content-Length` | Request or response (when permitted) | Number of message content **bytes** per HTTP semantics | Counting Unicode characters or JSON elements |
| `Vary` | Response | Tells caches which request fields affect representation selection | Caches mistakenly serving bodies from another variant |

**Reasoning order when testing:** read status and headers → determine whether a body is permitted → obtain the actual content bytes → process content coding if present → interpret bytes per media type/charset rules → parse syntax → validate schema and business rules.

A `204 No Content` response has no body to parse even if it has header metadata; `HEAD` likewise carries no response content. Do not automatically require `Content-Type` and a JSON body for every successful response.

## 3. Testing Content-Type: Does the Server Understand the Representation Properly?

### 3.1. Media Types and Parameters

Examples of common values:

~~~http
Content-Type: application/json
Content-Type: application/problem+json
Content-Type: text/plain; charset=UTF-8
Content-Type: application/x-www-form-urlencoded
Content-Type: multipart/form-data; boundary=abc123
Content-Type: application/octet-stream
~~~

`application/json` denotes JSON; `application/problem+json` is the error format per Problem Details; `text/plain` denotes plain text; `application/x-www-form-urlencoded` uses name–value encoding in the body; `multipart/form-data` contains parts separated by a boundary; `application/octet-stream` represents generic byte data.

Media type names, parameter names, and header names are case-insensitive under their respective syntax rules. Therefore, a test should not perform rigid raw string comparisons on `Content-Type` if parameter ordering, whitespace, or casing may validly differ. The **boundary value**, however, must match the actual multipart delimiter exactly.

When an API accepts only JSON, you can define cases:

- Send valid UTF-8 JSON with `Content-Type: application/json` → processed successfully.
- Send the same JSON bytes but declare `text/plain` or `application/xml` → **415 Unsupported Media Type**, if the contract requires JSON.
- Send a non-empty body **missing** `Content-Type` → behavior depends on the contract; for an API requiring JSON declaration, test that the request is rejected with the agreed error status (typically 415).
- Send `Content-Type: application/json` with bytes that are not valid JSON → syntax parsing error (typically **400 Bad Request**); do not default to 415 when the media type itself is supported.

**Do not sniff the media type from the first few bytes** to silently accept a misdeclared request. Some systems have format detection mechanisms, but tests must stick to the API contract and prevent content sniffing from masking integration bugs.

### 3.2. JSON, Form, and Multipart Have Different Contracts

| Content type | Illustrative body | What to test |
| --- | --- | --- |
| `application/json` | `{"name":"Hà"}` | JSON parser, UTF-8 Unicode, field structure, data types |
| `application/x-www-form-urlencoded` | `name=H%C3%A0&age=24` | Percent-decoding, `+` for space per form rules, repeated key names |
| `multipart/form-data; boundary=abc123` | Parts with `Content-Disposition: form-data; name="..."` | Boundary matching body, field and file parts, size limits, filename |
| `text/plain; charset=UTF-8` | `Xin chào` | Valid bytes per declared charset, newlines, and text rules |
| `application/octet-stream` | Binary byte sequence | Byte/checksum matching, no arbitrary String conversion |

Minimal multipart example:

~~~http
POST /upload HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=demo

--demo
Content-Disposition: form-data; name="title"

Báo cáo
--demo
Content-Disposition: form-data; name="file"; filename="a.txt"
Content-Type: text/plain; charset=UTF-8

Nội dung
--demo--
~~~

In multipart, `boundary` is an essential parameter to separate parts. A missing boundary or mismatched delimiter makes the representation unparseable; the error code is typically 400 if the server accepted the multipart media type but the body/parameter syntax is invalid. Each part can have its own `Content-Type`; do not apply a text field's charset to the bytes of a binary file.

## 4. Testing Character Encodings: Do Not Confuse Characters with Bytes

### 4.1. UTF-8 Is a Byte Sequence, Not a Decorative Label

The string `Hà` has two basic display characters, yet its UTF-8 representation consists of three bytes: `H` = `0x48`, `à` = `0xC3 0xA0`. Hence character length and byte length can differ.

In Java:

~~~java
String text = "Hà";
byte[] utf8 = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);

System.out.println(text.length()); // 2 UTF-16 units in this example
System.out.println(utf8.length);   // 3 UTF-8 bytes
~~~

`Content-Length` is interpreted in **bytes**, not the number of characters in a String. With content coding such as gzip, the wire length also depends on the encoded representation, not the decompressed JSON length. In regular tests, let the HTTP library compute framing; avoid setting `Content-Length` manually from `String.length()`.

### 4.2. JSON and UTF-8

Per RFC 8259, JSON exchanged between systems outside a closed ecosystem **must use UTF-8**. The `application/json` media type registration does not define a `charset` parameter; therefore, do not rely on `charset=ISO-8859-1` to allow a Latin-1 JSON body. Some servers still send or accept `application/json; charset=utf-8` for compatibility, but that value does not alter JSON encoding rules and should be evaluated per the API contract.

Cases you should include:

1. Valid UTF-8 JSON containing Vietnamese diacritics, emoji, or non-ASCII characters → parsed accurately and information preserved in response.
2. JSON containing malformed UTF-8 bytes (for example, `0xC3 0x28` inside a string) → rejected per contract, typically 400; do not silently replace malformed bytes with ``.
3. JSON with a leading UTF-8 BOM → test an explicit policy: JSON producers **must not add a BOM**; parsers **may** ignore a BOM to improve interoperability per RFC 8259, so do not assume every parser must return an error.
4. JSON with Unicode escapes that do not form a valid Unicode scalar value (for example, an unpaired surrogate `"\uD800"`) → define consistent handling; interoperability across parsers may vary.
5. Unicode-valid JSON that violates the schema → test at the validation layer, do not mistake it for an encoding error.

To detect invalid bytes in Java instead of silently converting them into replacement characters, use a strict reporting decoder:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes) throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
~~~

### 4.3. When Should Charset Be Declared?

- For `text/plain; charset=UTF-8`, the parameter indicates how to decode bytes. If a media type defines charset, tests should verify the server decodes according to the published value.
- When `text/plain` **has no charset**, do not implicitly assume an ISO-8859-1 default applies across all systems. Rely on the API contract or authoritative context.
- For XML, encoding can be determined from the BOM, XML declaration, and `charset` parameter depending on the case; test both when they agree and when they conflict per XML/media-type rules.
- `application/x-www-form-urlencoded` uses percent-encoding on bytes of the chosen character encoding; the same letter `à` in UTF-8 becomes `%C3%A0`. Tests should cover plus signs, percent signs, special characters, and duplicate keys.
- For file uploads, do not run a UTF-8 decoder over all binary bytes just because the filename or text field uses Unicode.

## 5. Content Negotiation: Content-Type and Accept Are Two Different Directions

A client can **send JSON** while **wanting to receive only XML**, as follows:

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/xml

{"name":"Hà","age":24}
~~~

If the server accepts JSON but has no XML representation for the endpoint, the system may return **406 Not Acceptable** under a strict negotiation policy. HTTP also permits an origin server to ignore `Accept` and send another representation in certain situations; therefore, tests must rely on the specific contract rather than treating 406 as mandatory in every implementation.

`Accept` examples:

~~~http
Accept: application/json
Accept: application/json, application/problem+json
Accept: application/json;q=0.9, text/plain;q=0.5
Accept: application/*;q=0.8, */*;q=0.1
Accept: application/json;q=0
~~~

`q` from 0 to 1 indicates preference weight. `q=0` means the corresponding media range **is not acceptable**. When a media type matches multiple media ranges, specificity and precedence rules must be handled consistently; do not arbitrarily pick a wildcard to override an explicit rule rejecting JSON.

On the response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"name":"Hà"}
~~~

If the server selects the representation based on `Accept`, `Vary: Accept` helps caches distinguish variants. Likewise, if the server actually selects language or content coding based on `Accept-Language` or `Accept-Encoding`, test the corresponding `Vary`. Do not add `Vary` for headers that do not affect representation selection.

**`Content-Encoding: gzip` is not a charset.** A response can simultaneously have:

~~~http
Content-Type: text/plain; charset=UTF-8
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

The client decompresses gzip before interpreting the text bytes as UTF-8. For compressed requests, `Content-Encoding` describes how the client encoded the representation sent to the server; if the server does not support that content coding, `415 Unsupported Media Type` is also an appropriate status. A request declaring gzip whose body is not gzip is a malformed content coding case; test it separately from unsupported media types.

## 6. Distinguishing Invalid Data Types and Status Codes

There is no single status code for all bad payloads. You must identify **which layer the error occurs at**:

| Error | Example | Typically appropriate status | Notes |
| --- | --- | --- | --- |
| Unsupported request media type | API only accepts JSON, request declares `text/plain` | **415 Unsupported Media Type** | Distinguish from `Accept` |
| Unsupported request content coding | `Content-Encoding: br`, server does not decode Brotli | **415 Unsupported Media Type** | 415 also covers content coding |
| No representation satisfying `Accept` | Client only accepts XML, API only has JSON | **406 Not Acceptable** | When contract chooses rejection over ignoring `Accept` |
| Syntactically invalid body | `{"name":` or JSON with trailing comma error | **400 Bad Request** | Media type accepted, payload syntax invalid |
| Malformed UTF-8 bytes | JSON body contains `0xC3 0x28` | Commonly **400 Bad Request** | Reject before or during parse; contract must be clear |
| Syntactically valid body, semantically unprocessable | `{"name":"An","age":-1}` in API requiring non-negative age | **422 Unprocessable Content** or **400** | Pick a consistent validation policy |
| Request content exceeds server limit | Oversized JSON, file upload over limit | **413 Content Too Large** | Do not confuse with schema errors |
| Request headers too large | Too many / overly long headers | **431 Request Header Fields Too Large** | Distinct from body size errors |
| Resource state conflict | Creating an identifier that already exists | **409 Conflict** may fit | State/business conflict, not JSON syntax error |
| Truncated body | Connection drops while content bytes are still missing | May have no HTTP response | Test transport and server logs, do not force everything to 400 |

Quick distinction:

- **415** answers: *Does the server support the format or content coding used by the request?*
- **406** answers: *Can the server provide a representation that the client accepts?*
- **400** usually indicates a syntactically malformed request or one that cannot be parsed into a valid structure.
- **422** fits when the media type is understood and syntax is valid, but the instructions/validation cannot be processed; some APIs specify 400 for all validation errors, and tests must follow that rule.

Avoid returning **500 Internal Server Error** simply because the parser threw an exception on client-supplied data. A bad payload is normally a request-side error; an unhandled exception is a server bug to fix.

## 7. Response Sequence Example: Same Endpoint, Errors at Different Steps

Suppose the `POST /people` fixture has the contract:

- Accepts `Content-Type: application/json` with UTF-8 JSON.
- Requires `name` as a non-empty string and `age` as an integer from 0 to 120.
- Success: `201 Created`, JSON representation of the created person.
- Syntax or UTF-8 error: 400; wrong media type: 415; validation error: 422.
- Outputs JSON representation only when the client accepts it in the response; an `Accept` excluding JSON receives 406.
- Errors are described with `application/problem+json` when specified by the contract and carrying a body.

**Valid case:**

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"name":"Hà","age":24}

HTTP/1.1 201 Created
Location: /people/101
Content-Type: application/json

{"id":101,"name":"Hà","age":24}
~~~

**Unsupported request media type:**

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Accept: application/json

{"name":"Hà","age":24}

HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"type":"about:blank","title":"Unsupported Media Type","status":415}
~~~

**Invalid JSON syntax:**

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"name":"Hà","age":

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Bad Request","status":400}
~~~

**Valid JSON violating business rules:**

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"name":"An","age":-1}

HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"about:blank","title":"Unprocessable Content","status":422}
~~~

The messages above are **illustrative**, not a literal byte dump of a single connection. Certain HTTP/1.1 framing headers were omitted for readability. In real testing, record each request–response separately rather than sending an HTTP response as if it were a continuation of the request body.

**Problem Details:** `application/problem+json` per RFC 9457 is a dedicated media type for machine-readable errors, typically having `type`, `title`, `status`, `detail`, and `instance`. Do not force every API to use this format; when chosen, tests should validate schema, status, and data types, while not requiring fixed English error messages if the contract permits localization.

## 8. Input and Output Test Case Matrix

Keep the `POST /people` fixture stable, creating separate data for each successful request to avoid identifier collisions. A foundational matrix:

| ID | Input / condition | Expected result per fixture | Target bug |
| --- | --- | --- | --- |
| CT01 | Valid UTF-8 JSON, `Content-Type: application/json`, `Accept: application/json` | 201, schema-valid JSON | Broken parser or serializer |
| CT02 | JSON with Vietnamese diacritics and emoji | 201, characters preserved after round trip | Mojibake, wrong charset decoding |
| CT03 | Valid JSON bytes declared as `text/plain` | 415 | Server sniffing body and ignoring Content-Type |
| CT04 | Non-empty JSON missing Content-Type | Documented error (fixture: 415) | Server guessing format |
| CT05 | `Content-Type: application/xml` sent to JSON endpoint | 415 | Mixing media type errors with syntax errors |
| CT06 | `Accept: application/xml`, API returns only JSON | 406 per fixture | Ignoring negotiation contract |
| CT07 | `Accept: application/json;q=0`, no other type allowed | 406 per fixture | Ignoring q=0 |
| CT08 | `Accept: */*` or no Accept sent | 201, JSON representation | Overly strict Accept parser |
| CT09 | JSON missing closing brace | 400 | Parser error causing server to return 500 |
| CT10 | JSON with malformed UTF-8 bytes | 400 | Silently replacing malformed bytes with replacement char |
| CT11 | JSON with UTF-8 BOM | Per published parser policy | Wrong assumption about BOM |
| CT12 | Syntactically valid JSON with `age: -1` | 422 per fixture | Confusing validation with parsing |
| CT13 | JSON missing required field `name` | 422 per fixture | Skipping validation |
| CT14 | JSON with wrong type `age: "24"` | 422 or 400 per contract | Unwanted type coercion |
| CT15 | Empty body with JSON Content-Type | 400 per fixture | Treating empty body as valid JSON |
| CT16 | Request JSON exceeds size limit | 413 | OOM or server returning 500 |
| CT17 | Sending form/multipart to JSON-only endpoint | 415 | Wrongly accepting media type |
| CT18 | Multipart endpoint: missing boundary or bad delimiter | Syntax error (usually 400) | Parser ignoring part boundaries |
| CT19 | `Content-Encoding: gzip` but bytes are not gzip | Contract-defined error (usually 400) | Mixing compression errors with JSON errors |
| CT20 | Unsupported content coding | 415 | Trying to parse compressed bytes as JSON |
| CT21 | JSON response has `Content-Type` mismatching actual body | Test fails even if JSON parser can still read it | Wrong response metadata |
| CT22 | Success response uses variant per Accept | Right Content-Type, `Vary: Accept` when applicable | Cache serving wrong representation |
| CT23 | Error response has Problem Details body | Appropriate Content-Type, matching status/schema | Client unable to understand error |
| CT24 | HEAD request or 204 response with no content | Do not parse JSON body; apply proper HTTP semantics | Forcing every response to have Content-Type/body |

Negative cases should change **one characteristic at a time**. For example, to test 415, keep the body valid JSON and only change `Content-Type` to `text/plain`; if you change both the media type and break the JSON, it is hard to tell which step rejected the request.

When testing headers, inspect the media type after parsing parameters rather than matching the exact raw string. Verify JSON by data structure and field types, not key order, if the API does not guarantee order.

## 9. Practicing with curl

Assume the fixture server runs at `http://localhost:8080` and the endpoint follows the Section 7 contract. The commands use POSIX shell syntax, with `printf` explicitly producing bytes.

~~~bash
BASE=http://localhost:8080

# 1. Valid request: UTF-8 JSON and JSON response.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"Hà","age":24}'

# 2. Body is still JSON, but media type is misdeclared.
curl -i "$BASE/people" \
  -H 'Content-Type: text/plain' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"Hà","age":24}'

# 3. Syntactically invalid JSON.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  --data-binary '{"name":"Hà","age":'

# 4. Valid JSON, but age violates the fixture rule.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  --data-binary '{"name":"An","age":-1}'

# 5. Client excludes JSON response type.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/xml' \
  --data-binary '{"name":"An","age":24}'

# 6. Send malformed UTF-8 inside a JSON string: bytes C3 28.
printf '{"name":"\303\050","age":24}' | \
  curl -i "$BASE/people" \
    -H 'Content-Type: application/json' \
    --data-binary @-

# 7. Content coding declared as gzip, but body is uncompressed.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  -H 'Content-Encoding: gzip' \
  --data-binary '{"name":"An","age":24}'
~~~

What to observe: status, **response** `Content-Type`, error body, headers varying with `Accept`, and rejection order when payloads are invalid. `--data-binary` preserves request bytes more faithfully than input options that may alter newlines; for invalid bytes, also inspect traces/captures in a test environment.

**Do not send error-inducing payloads into production data.** If using successful requests to test response encoding, create isolated resources or use a dedicated echo endpoint. Sample bodies contain only synthetic data.

For gzip-compressed responses, `curl --compressed` typically helps retrieve the decompressed representation. However, if you need to inspect the **original compressed bytes** and `Content-Encoding`, use protocol-layer capture/fixture tools; decompressed client output does not prove the bytes on the wire were right.

## 10. Integration Tests with Java HttpClient and JUnit 5

The code illustrates JDK 17+ and JUnit Jupiter 5, assuming the `POST /people` fixture returns the statuses from Section 7. All requests use `BodyPublishers.ofByteArray` to control transmitted bytes. When checking JSON responses, parse the structure with the project's JSON library if available; the example below focuses on status, media type, and encoding.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ContentTypeValidationTest {
    private final HttpClient client = HttpClient.newHttpClient();
    private final URI endpoint = URI.create("http://localhost:8080/people");

    private HttpResponse<byte[]> post(byte[] body, String contentType, String accept)
            throws Exception {
        var builder = HttpRequest.newBuilder(endpoint)
                .POST(HttpRequest.BodyPublishers.ofByteArray(body));
        if (contentType != null) {
            builder.header("Content-Type", contentType);
        }
        if (accept != null) {
            builder.header("Accept", accept);
        }
        return client.send(builder.build(), HttpResponse.BodyHandlers.ofByteArray());
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static String mediaType(HttpResponse<?> response) {
        return response.headers().firstValue("Content-Type")
                .orElseThrow()
                .split(";", 2)[0].trim().toLowerCase(Locale.ROOT);
    }

    private static String strictUtf8(byte[] bytes) throws Exception {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes)).toString();
    }

    @Test
    void validVietnameseJsonHasCorrectResponseType() throws Exception {
        var response = post(utf8("{\"name\":\"Hà\",\"age\":24}"),
                "application/json", "application/json");
        assertEquals(201, response.statusCode());
        assertEquals("application/json", mediaType(response));
        assertTrue(strictUtf8(response.body()).contains("Hà"));
    }

    @Test
    void unsupportedRequestMediaTypeReturns415() throws Exception {
        var response = post(utf8("{\"name\":\"An\",\"age\":24}"),
                "text/plain", "application/json");
        assertEquals(415, response.statusCode());
    }

    @Test
    void malformedJsonReturns400() throws Exception {
        var response = post(utf8("{\"name\":\"An\",\"age\":"),
                "application/json", null);
        assertEquals(400, response.statusCode());
    }

    @Test
    void malformedUtf8Returns400() throws Exception {
        // 0xC3 must have a valid continuation byte; '(' (0x28) is invalid.
        byte[] invalid = {
                '{', '"', 'n', 'a', 'm', 'e', '"', ':', '"',
                (byte) 0xC3, (byte) 0x28,
                '"', ',', '"', 'a', 'g', 'e', '"', ':', '2', '4', '}'
        };
        var response = post(invalid, "application/json", null);
        assertEquals(400, response.statusCode());
    }

    @Test
    void validJsonWithInvalidAgeReturns422() throws Exception {
        var response = post(utf8("{\"name\":\"An\",\"age\":-1}"),
                "application/json", null);
        assertEquals(422, response.statusCode());
    }

    @Test
    void unacceptableResponseTypeReturns406() throws Exception {
        var response = post(utf8("{\"name\":\"An\",\"age\":24}"),
                "application/json", "application/xml");
        assertEquals(406, response.statusCode());
    }
}
~~~

Points to adapt when bringing into a real project:

- Avoid relying on auto-incremented `id` values or shared data; provision isolated test data and clean up after tests per project practice.
- If the system returns 400 for validation errors under its contract, change the 422 expectation accordingly and document it clearly in the matrix rather than treating the implementation as violating RFCs.
- If the server is allowed not to enforce strict `Accept`, do not demand 406 unless the API contract requires it.
- If a client/proxy automatically decompresses responses, `HttpResponse.body()` does not necessarily reflect raw wire bytes. Protocol-level tests are needed when the goal is verifying content coding/framing.
- Do not verify JSON responses solely with `String.contains` in real systems; the example uses it to illustrate Unicode checking, whereas business assertions should parse JSON and compare specific fields.

## 11. Edge Cases Commonly Overlooked

### 11.1. JSON Parsers and Difficult Data

Valid JSON does not mean valid application data. Define policies for:

- Duplicate keys, e.g. `{"role":"user","role":"admin"}`: RFC 8259 recommends unique member names; parsers may pick the first, pick the last, or throw an error. Do not let outcomes vary depending on the library.
- Very large numbers or floating-point values exceeding data bounds: parsers may lose precision. Test with integers larger than what the backend supports.
- `null` values, root-level arrays, empty strings, missing fields, extra fields, booleans instead of numbers.
- Unusual Unicode escapes, unpaired surrogates, unescaped control characters; distinguish errors in the byte decoder, JSON parser, and schema layer.
- Deeply nested JSON, huge strings, or massive arrays: the server must enforce reasonable limits; oversized payloads may return 413, while nesting limits may result in parse/validation errors per contract.

### 11.2. Error Responses Also Have Content Types

When a request fails, the client needs to know whether the error body is JSON, Problem Details, HTML, or absent. Do not assume every 4xx/5xx status carries JSON; proxies, gateways, or authentication middleware may generate responses differing from the application's contract.

For responses carrying JSON, test:

1. `Content-Type` is an appropriate JSON media type, e.g. `application/json` or `application/problem+json` per contract.
2. Body bytes are genuinely valid UTF-8 and parseable by a JSON parser.
3. The `status` field inside Problem Details (if present) is consistent with the HTTP status.
4. Error messages do not embed raw payloads containing secrets, control characters, or dangerous data in the output without escaping.
5. HTML or text responses must have the corresponding media type; for browsers, `X-Content-Type-Options: nosniff` can be used to restrict media type sniffing.

### 11.3. Connections, Framing, and Incomplete Data

A body truncated midway due to a timeout or disconnect is not the same as a complete yet syntactically invalid JSON body. If fewer bytes arrive than required by HTTP/1.1 framing, the server/client may report a connection error instead of producing a complete HTTP response. Transport-layer tests must record timeouts, resets, and connection reuse behavior.

When transmitting Unicode or compressed data, do not manually tamper with `Content-Length` to create a test unless you are intentionally testing framing errors. With HTTP/2/3, framing uses frames/streams rather than raw HTTP/1.1; media type, charset, and invalid data semantics must still hold.

## 12. Test Implementation Checklist

- [ ] A contract exists for supported request media types and negotiable response media types.
- [ ] Test cases verify both outgoing `Content-Type` and incoming `Content-Type`, including error responses.
- [ ] UTF-8 JSON cases with Vietnamese diacritics/non-ASCII characters exist and verify **actual bytes** when needed.
- [ ] Cases exist for malformed UTF-8 bytes, invalid JSON syntax, and syntactically valid JSON that fails schema/business rules.
- [ ] Cases exist for 415 on unsupported media types or content codings, and 406 when the contract requires strict negotiation.
- [ ] Cases exist for 413 on oversized content, without turning ordinary invalid data into 500.
- [ ] Form/multipart tests verify percent-encoding, boundaries, and per-part content types if the endpoint uses them.
- [ ] The `Accept` header is tested with wildcards, `q` weights, and `q=0`; caches consider `Vary` when multiple variants exist.
- [ ] The test library does not silently replace invalid UTF-8 bytes with replacement characters causing false-positive assertions.
- [ ] Do not parse HEAD/204/304 bodies as JSON; verify bodies according to method/status semantics.
- [ ] For framing or compression errors, protocol-layer tests exist beyond ordinary HTTP client assertions.
- [ ] Test data is isolated, without leaking sensitive information through responses or error logs.

## 13. Self-Check Questions

1. A client sends `Content-Type: application/json` and `Accept: application/xml`. Which header describes the request body? **`Content-Type`**. Which header describes the desired response body? **`Accept`**.
2. Why should `String.length()` not be used to manually populate `Content-Length`? **Because HTTP counts bytes**, and UTF-8 uses varying byte counts per character; content coding can also change byte counts.
3. Must syntactically valid JSON with `age: -1` return 415? **No** if the media type is supported; this is a validation issue, which may use 422 or 400 per the contract.
4. If the server only has JSON but the client sends `Accept: application/xml`, is 406 mandatory for every server? **No**; HTTP allows ignoring Accept in some cases, whereas strict negotiation is an API contract choice.
5. Does sending JSON with `Content-Encoding: gzip` mean the JSON uses the gzip charset? **No**. Gzip is a content coding (compression), not a character encoding.
6. Does `application/json; charset=ISO-8859-1` make Latin-1 JSON a standard Internet interchange format? **No**. The JSON media type does not define that charset parameter; JSON exchanged outside closed ecosystems must use UTF-8.
7. Why should invalid UTF-8 bytes be tested rather than using Java strings alone? **Because Java Strings are validly encoded when sent**, whereas the bug to reproduce involves a malformed byte sequence.

**Standards references:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (Content-Type, Accept, status codes, and content coding); [RFC 8259 – The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html) (JSON and Unicode); [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html); [RFC 7578 – multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html).
