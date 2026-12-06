# 415 Response When the Server Does Not Support the Incoming Content Type

## Lesson Objectives

After this lesson, you will be able to:

1. Explain **415 Unsupported Media Type** along the right HTTP data transfer direction: the server refuses to process the **request's content** because its format or content encoding is not supported for the target method and resource.
2. Distinguish **`Content-Type`** (request body media type), **`Content-Encoding`** (request body content coding), and **`Accept`** (response type the client wants to receive).
3. Read a `415` response, identify what the server rejected, and pick a suitable request format to retry.
4. Distinguish `415` from `406 Not Acceptable`, `400 Bad Request`, `422 Unprocessable Content`, `413 Content Too Large`, and other errors.
5. Inspect JSON, XML, form, multipart, compressed payloads, and endpoint support capabilities.
6. Practice detecting and fixing `415` using HTTP message pairs, `curl`, and Java `HttpClient` code.

This lesson sits in the **Content Negotiation** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. The module helps understand the HTTP request–response journey from URI and method to status, headers, body, connections, and communication errors. Here, the focus is one very concrete question: **what data did the client send, and does the server support processing that data?**

> **Identification rule:** `415` speaks about **request content received by the server**. It does not mean the server cannot return the response format requested by the client.

---

## 1. Opening Scenario: Sending XML to a JSON-Only API

Suppose a lesson-creation endpoint accepts `POST /lessons` requests with a **JSON** payload, yet the client sends XML:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson>
  <title>HTTP cơ bản</title>
</lesson>
```

The server might respond:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "Endpoint /lessons chỉ nhận request body application/json.",
  "supportedMediaTypes": ["application/json"]
}
```

The HTTP/1.1 messages in this document **omit framing details**, such as `Content-Length`, to focus on semantics. In real transmission, the HTTP library must frame the full message.

Reading in proper order:

- `POST /lessons` identifies the **method** and **target resource**. A server supporting XML at another endpoint does not mean this endpoint must accept XML.
- `Content-Type: application/xml` indicates the client is sending an XML representation in the request body.
- `Accept: application/json` says the client wants a JSON **response**; it does not change the XML request body.
- `415 Unsupported Media Type` indicates the server **refuses to serve the request** because the request content format is unsupported at this endpoint.
- `Content-Type: application/problem+json` describes the **response's error body**, completely separate from the request's `Content-Type: application/xml`.
- The `supportedMediaTypes` field in the JSON above is an **extension designed by the hypothetical API** to aid diagnostics; HTTP does not mandate `415` responses to include that field.

If the client fixes **both data and media type** to JSON matching the contract:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: application/json

{"title":"HTTP cơ bản"}
```

then the `415` error due to XML goes away. If all other conditions are valid, the server can return `201 Created`:

```http
HTTP/1.1 201 Created
Location: /lessons/43
Content-Type: application/json

{"id":43,"title":"HTTP cơ bản"}
```

**Never just change the `Content-Type` header to `application/json` while keeping the XML body.** Doing so makes the client misdeclare the true nature of the data; the server will normally fail at the body-parsing step.

## 2. Exact Semantics of `415 Unsupported Media Type`

In HTTP, `415` means the **origin server** refuses to service the request because **the request content is in a format not supported by the target method on the target resource**. The issue may be identified from:

- `Content-Type`: the declared media type is not supported by the endpoint.
- `Content-Encoding`: the content coding applied to the request body is not supported by the endpoint.
- **Direct content inspection**: the server sees the actual format is unsuitable, even if headers are missing or do not match the body bytes.

In other words, `415` is not exclusive to the `Content-Type` field. When reading logs, check **media type, content coding, and actual data bytes** before drawing conclusions.

### `415` Depends on Method and Target Resource

The same content type may be supported on one endpoint yet unsupported on another:

| Request | Illustrative Servability |
| --- | --- |
| `POST /lessons`, `Content-Type: application/json` | Endpoint contract accepts JSON |
| `POST /lessons`, `Content-Type: application/xml` | Possibly `415` if endpoint does not accept XML |
| `POST /uploads`, `Content-Type: image/png` | Can succeed if endpoint specializes in image uploads |
| `POST /uploads`, `Content-Type: application/json` | Possibly `415` if endpoint only accepts image formats |
| `PUT /documents/42`, `Content-Type: text/markdown` | Can be valid if endpoint supports updating Markdown documents |

You cannot compile a single list of media types "supported by every HTTP server." **The contract of each method and URI** defines valid content types.

## 3. `Content-Type`, `Content-Encoding`, and `Accept`: Three Distinct Roles

| Header | Typical Sender | Question It Answers | Relation to `415` |
| --- | --- | --- | --- |
| `Content-Type` | Client in request with body | "What type of data am I sending?" | Server may reject unsupported media type |
| `Content-Encoding` | Client if sending encoded/compressed body | "Which content coding did I apply to my data?" | Server may reject undecodable coding |
| `Accept` | Client in request | "Which media type do I want to **receive in the response**?" | Usually relates to `406`, not the cause of `415` |
| `Content-Type` | Server in response | "What media type does the actual response body have?" | Describes the `415` body if the server sends error content |
| `Accept-Encoding` | Server in a `415` response caused by content coding | "Which codings do I support for **request content**?" | A hint for the client to pick a different request encoding |

Example where client sends JSON yet prefers an HTML response:

```http
POST /reports/preview HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: text/html

{"title":"Tổng kết tuần"}
```

This is a completely valid request: **JSON is the input**, while **HTML is the desired output**. `Accept: text/html` does not turn the request body into HTML.

Conversely, if an endpoint only accepts JSON and the client sends:

```http
Content-Type: text/html
Accept: application/json
```

then `Accept: application/json` **cannot fix** `Content-Type: text/html`. The solution is to use the proper serializer/input media type supported by the server.

## 4. Reading `Content-Type` Before Parsing the Payload

Common syntax:

```text
Content-Type: type/subtype; parameter=value
```

`type/subtype` identifies the **media type**. Some media types add **parameters**, such as `charset` or `boundary`:

| Request `Content-Type` | Declared Format | What the Server Must Check |
| --- | --- | --- |
| `application/json` | JSON | Is JSON supported and is the payload parseable? |
| `application/xml` | XML | Does the endpoint accept XML? |
| `text/plain; charset=utf-8` | UTF-8 plain text | Does it handle plain text? |
| `application/x-www-form-urlencoded` | Name–value pair form | Does the endpoint support form encoding? |
| `multipart/form-data; boundary=abc123` | Multipart form | Is there a multipart parser and valid boundary? |
| `image/png` | PNG image | Does the endpoint accept PNG images? |
| `application/octet-stream` | Binary bytes without finer declaration | Does the contract permit raw binary? |
| `application/vnd.example.lesson+json` | Custom media type with `+json` structured suffix | Does the server support **this specific media type**? |

### `+json` Does Not Mean Every API Accepts It

`application/vnd.example.lesson+json` has JSON structure yet is a different media type from `application/json`. A JSON parser can read its byte structure; nevertheless, **whether the endpoint accepts that media type** is an API contract decision. Do not automatically infer that seeing `+json` forces the server to accept it.

### Media Parameters Can Also Matter

`Content-Type: text/plain; charset=utf-8` uses the `charset` parameter to describe character encoding. `multipart/form-data` needs **`boundary`** to delimit parts in the body. If `boundary` is missing or the boundary value does not match the body, the server may return a request parsing error, typically `400`; some implementations may report `415` depending on how they inspect content.

With `application/json`, do not impose a blanket rule that `charset=utf-8` is always **mandatory**; the JSON media type does not define a `charset` parameter the way some `text/*` types do. Clients should produce standards-compliant UTF-8 JSON, and servers should use an appropriate parser.

### Does Missing `Content-Type` Automatically Lead to `415`?

No. If a request has content without a `Content-Type`, the recipient may process it per endpoint rules, treat data as generic binary bytes, or inspect the actual format. The server **can** reject it if it cannot determine a supported format, yet HTTP **does not force** every request lacking `Content-Type` to return `415`.

For instance, a JSON-only endpoint may require an explicit `Content-Type: application/json`; another endpoint processing raw bytes may accept bodies without that header. Check the **API contract** instead of guessing from status names.

## 5. `Content-Encoding` Can Be the Cause of `415`

Content compression differs from media type. Suppose a server accepts plain JSON yet **does not support Brotli decompression in requests**:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Content-Encoding: br
Accept: application/json

[body is actual Brotli-compressed JSON bytes]
```

Here:

- `Content-Type: application/json`: data **after decoding content coding** must be JSON.
- `Content-Encoding: br`: request content was encoded/compressed with Brotli.
- If the server does not support `br` for this endpoint, it can return `415` **even though the JSON media type is supported**.

Illustrative response:

```http
HTTP/1.1 415 Unsupported Media Type
Accept-Encoding: gzip, identity
Content-Type: application/problem+json

{
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "Request content coding br không được hỗ trợ."
}
```

When `415` arises from an **unsupported content coding**, HTTP recommends (**SHOULD**) that the server send `Accept-Encoding` in the **`415` response** to indicate which codings the server accepts for request content of this method/resource. In the example, the server accepts gzip or uncompressed (`identity`) requests.

Common pitfall: **`Accept-Encoding` in a `415` response is a hint about request content the server accepts**. It does not mean the server compressed the error body. To know whether the error body is compressed, check the **response**'s `Content-Encoding`, if present.

### `Content-Encoding` Is Not `Transfer-Encoding`

| Concept | Purpose | Example |
| --- | --- | --- |
| `Content-Encoding` | Encodes/compresses **representation data** | `gzip`, `br` |
| `Transfer-Encoding` in HTTP/1.1 | How messages are framed/transmitted at the transport mechanism level | `chunked` |
| `Content-Type` | Media type of content after stripping content coding | `application/json` |

An HTTP/1.1 request can use `Transfer-Encoding: chunked` while the payload remains uncompressed JSON. Never modify `Content-Encoding` to fix HTTP/1.1 framing issues. HTTP/2 and HTTP/3 use different framing, yet the meanings of `Content-Type`, `Content-Encoding`, and `415` regarding request formats remain similar.

### Cannot "Fake Compression" by Editing Headers

If a client sends a raw JSON body yet declares:

```http
Content-Type: application/json
Content-Encoding: gzip
```

the server may try to gunzip it and fail because the body does not contain valid gzip. You must **compress actual bytes** before sending `Content-Encoding: gzip`; conversely, when sending uncompressed JSON, normally omit `Content-Encoding`.

## 6. `415` and `406` Differ in Data Direction

Both statuses are in the `4xx` range yet address two different problems:

| Question | `415 Unsupported Media Type` | `406 Not Acceptable` |
| --- | --- | --- |
| Where is the issue? | **Request content** sent up by the client | **Response representation** the server is asked to provide |
| Typically related headers | Request `Content-Type`, `Content-Encoding` | Request `Accept`, `Accept-Language`, `Accept-Encoding` |
| Example | Client sends XML, endpoint only accepts JSON | Client wants XML back, server only has JSON and serves no default |
| What needs fixing? | Choose **input format/encoding** supported by server and convert body properly | Choose **output representation** supported by server or handle fallback |
| Is status mandatory in every situation? | Server returns `415` when deciding to reject unsupported content format | Server can return `406` if no suitable representation exists and it refuses to serve a default |

### Comparing Two Similar-Looking Requests

**Request A — cause of `415`:**

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

Endpoint only accepts JSON request bodies, so it rejects XML.

**Request B — possible `406`:**

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Endpoint only provides JSON responses; under a strict negotiation policy, the server may return `406` because no XML exists.

**Memory tip:** `Content-Type` in a request describes what the client **puts in**, whereas `Accept` in a request describes what the client **wants to get out**. Both error types must be diagnosed along their corresponding directions.

## 7. Distinguishing `415` from Other Data and Method Errors

Not every request-body-related error is `415`:

| Status | When Appropriate | Example |
| --- | --- | --- |
| **`415 Unsupported Media Type`** | Server does not support media type/coding **of request content** | Sending XML to a JSON-only endpoint |
| **`400 Bad Request`** | Request has invalid syntax/content as validated by server | `Content-Type: application/json` yet JSON is missing a brace |
| **`422 Unprocessable Content`** | Server understands media type and content syntax, yet cannot process contained instructions | Valid JSON containing unexecutable business rules |
| **`413 Content Too Large`** | Request content exceeds limits the server is willing or able to process | Upload exceeds size limit |
| **`405 Method Not Allowed`** | Method not permitted for target resource | `PUT` to a `GET`-only endpoint |
| **`404 Not Found`** | Resource not found | Calling a non-existent URI |
| **`401 Unauthorized` / `403 Forbidden`** | Authentication/authorization issue | Missing credentials or insufficient permissions |
| **`406 Not Acceptable`** | No suitable response representation and server serves no default | Client demands XML response but only JSON exists |

### Example: Right Media Type, Invalid JSON Syntax

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json

{"title":
```

The server **does support** `application/json`, yet the JSON data syntax is broken. This case usually fits `400 Bad Request` better than `415`. Do not use `415` as a catch-all error for every parsing problem.

### Example: Valid JSON, Unprocessable Content

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json

{"publishAt":"not-a-date"}
```

The JSON is syntactically valid; if the contract requires `publishAt` to be a valid timestamp and the server understood the syntax yet cannot process the instruction, the API can choose `422` or `400` depending on validation policy. This is **not automatically** `415` because the JSON media type is supported.

### If a Request Has Multiple Simultaneous Errors

A request may simultaneously send an unsupported media type, lack authentication, or use a disallowed method. **There is no universal rule forcing every server to return the same status for every error combination**: the result depends on pipeline and application contract. Debugging must rely on the **actual response** and appropriate logs.

## 8. Which Steps Should a Server Take to Validate Request Content?

An illustrative workflow for an endpoint receiving data:

```mermaid
flowchart TD
    A[Receive request] --> B{Method and URI valid?}
    B -- No --> C[Return corresponding error]
    B -- Yes --> D{Content coding supported?}
    D -- No --> E[415 due to Content-Encoding]
    D -- Yes --> F{Media type supported?}
    F -- No --> G[415 due to Content-Type]
    F -- Yes --> H[Decode coding and parse body]
    H --> I{Body has valid syntax?}
    I -- No --> J[400 or parse error per contract]
    I -- Yes --> K{Data satisfies business constraints?}
    K -- No --> L[400 or 422 per contract]
    K -- Yes --> M[Process request and return response]
```

The diagram is a **learning workflow**, not a mandatory ordering for all HTTP servers. In practice, authentication middleware, size limits, streaming, content sniffing, and security rules may run at different points.

### Status Selection Pseudocode

```text
handler(request):
    route = resolve(request.method, request.uri)
    if route does not exist:
        return routeError()

    if request has content:
        if request.contentCoding not in route.supportedRequestCodings:
            return 415 with supported codings if appropriate

        if not route.acceptsMediaType(request.ContentType, request.body):
            return 415 with useful error details

        decoded = decodeRequestContent(request)
        if decoding or syntax parsing fails:
            return syntaxErrorAccordingToContract()

        data = parseUsingSelectedMediaType(decoded)
        if not businessValidationPasses(data):
            return validationErrorAccordingToContract()

        result = execute(route, data)
    else:
        result = execute(route, noContent)

    return buildResponse(result, request.Accept)
```

The functions above are **conceptual**, not standard APIs. In real implementations, decoding errors from malformed data may be classified differently depending on parser and contract; do not apply `415` to every error occurring during decompression.

### Defining a Clear Contract

Example contract for `POST /lessons`:

| Condition | Illustrative Specification |
| --- | --- |
| Method | `POST` |
| URI | `/lessons` |
| Request media type | `application/json` |
| Request content coding | Uncompressed or `gzip` |
| Required property | `title` is a non-empty string |
| Success response | `201 Created` with JSON |
| Unsupported request media type | `415` |
| Malformed request JSON | `400` |
| Invalid business property | `422` per contract |
| Client-desired response format | Negotiated via `Accept`, with specific policy if unsatisfiable |

This contract is a **learning example**, not a universal rule for every REST API.

## 9. What Should a Helpful `415` Response Provide?

A clear error response should help the client answer:

1. Did the server reject because of **media type**, **content coding**, or direct inspection of actual content?
2. Which request formats does the server accept for **this method and URI**?
3. Does the client need to **convert the body**, **switch serializer**, **decompress/recompress**, or **change endpoint**?

Example `415` due to media type:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "Chỉ hỗ trợ application/json cho POST /lessons.",
  "supportedMediaTypes": ["application/json"]
}
```

`application/problem+json` provides a **Problem Details** format for HTTP errors. The `supportedMediaTypes` field is an **application-defined extension**; there is currently no mandatory universal response header field used to list all supported input media types in every `415` response.

If the error is due to **content coding**, the server **should send** a response `Accept-Encoding` with accepted request codings as explained. However, that header **does not replace** `Content-Type` describing the error body.

`Cache-Control: no-store` in the examples is just a policy choice to avoid storing an error response; it is **not a mandatory requirement** for every `415`.

### Do Not Offer Dangerous Quick-Fixes

The client should not automatically change `Content-Type: application/xml` to `application/json` and resend the XML. That makes **metadata dishonest**. You must actually convert the data object to valid JSON, ensure schema conformance, and only then send the request with the corresponding media type.

Likewise, do not repeat the exact same `415` request multiple times: if server and contract have not changed, plain retries usually will not resolve format errors.

## 10. How a Java Client Handles `415`

Example sending valid JSON using Java `HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class CreateLesson {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        String body = "{\"title\":\"Hành trình HTTP\"}";
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/lessons"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        int status = response.statusCode();
        String responseType = response.headers()
            .firstValue("Content-Type")
            .orElse("(không có)");

        System.out.println("HTTP status: " + status);
        System.out.println("Response Content-Type: " + responseType);

        if (status == 415) {
            System.out.println("Định dạng request content không được hỗ trợ.");
            System.out.println("Thông tin lỗi: " + response.body());
            System.out.println("Accepted request codings (nếu server công bố): "
                + response.headers().firstValue("Accept-Encoding"));
        } else if (status >= 200 && status < 300) {
            System.out.println("Thành công: " + response.body());
        } else {
            System.out.println("Lỗi HTTP khác: " + response.body());
        }
    }
}
```

Illustrative code assumes a test API at `localhost:8080`. It focuses on **headers and status**, not parsing JSON into objects yet; real applications need to inspect response media type and use a JSON library to interpret the body when appropriate. `Accept-Encoding` in a `415` response is conditional metadata, so it may be absent.

### When Switching from JSON to Form or Multipart

The Java client simply uses the appropriate publisher/body **and** declares the right `Content-Type`. For URL-encoded forms, content must be encoded according to form rules; for multipart, boundaries and parts must be constructed in sync. Do not just change the header string while keeping JSON bytes.

When using an HTTP framework or request-sending library, check whether it **auto-assigns `Content-Type`** based on the body builder. Code calling `header("Content-Type",...)` might collide with auto-configuration; the goal is for the **final request** sent out to be consistent.

## 11. Practice with `curl`

The following examples use an API **you deploy yourself** at `http://localhost:8080`, with a hypothetical contract where `POST /lessons` only accepts JSON. The commands illustrate request/response; they do not confirm a server is running.

### 11.1. Sending Unsupported XML

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/xml' \
  -H 'Accept: application/json' \
  --data '<lesson><title>HTTP</title></lesson>' \
  http://localhost:8080/lessons
```

**Expected observation:** if the server rejects XML, the response is `415` or an error per contract; `Accept: application/json` does not turn the XML request into JSON.

### 11.2. Sending JSON with the Right Media Type

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"title":"HTTP"}' \
  http://localhost:8080/lessons
```

If the JSON is valid and other conditions hold, the server can return `201 Created`.

### 11.3. Declaring JSON While Sending Non-JSON Content

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  --data 'title=HTTP' \
  http://localhost:8080/lessons
```

The endpoint can report a syntax error, usually `400`. **Do not conclude `415`** just because the server failed to parse the body: the JSON media type is supported, yet the data bytes do not match JSON format.

### 11.4. Trying a Form Media Type the Endpoint Does Not Accept

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data 'title=HTTP' \
  http://localhost:8080/lessons
```

If the endpoint only accepts JSON and does not accept URL-encoded forms, `415` is a reasonable outcome.

**Note:** `curl --data` usually defaults to `application/x-www-form-urlencoded` in form-sending style unless another header is set. Therefore, when using `--data` to send JSON, **explicitly declare `Content-Type: application/json`**.

### 11.5. Testing a Compressed Request Body

When wanting to test `Content-Encoding: gzip`, you must **create an actual gzip body**, not just add the header. Example workflow:

```text
1. Create valid UTF-8 JSON.
2. Compress JSON bytes with gzip.
3. Send those exact gzip bytes.
4. Declare:
   Content-Type: application/json
   Content-Encoding: gzip
5. Check whether the server supports gzip coding for request bodies.
```

If the server does not support gzip in requests, `415` can appear; the server **should** advertise accepted content codings via `Accept-Encoding` in the `415` response. If the server supports gzip yet the compressed bytes are corrupted, decoding error handling depends on the implementation.

### Test Matrix for Client and Server

| Case | Endpoint Condition | Result to Verify |
| --- | --- | --- |
| T1 | JSON only; send XML with `application/xml` | `415` due to unsupported request media type |
| T2 | Accepts JSON; send valid JSON and right `Content-Type` | Success if business data is valid |
| T3 | Accepts JSON; send text `title=HTTP` yet declare JSON | Syntax/body error, usually `400` |
| T4 | JSON only; send URL-encoded form | Possibly `415` |
| T5 | JSON only; omit `Content-Type` | Result per contract, do not assume `415` for all servers |
| T6 | Uncompressed JSON only; send JSON request with `Content-Encoding: br` | Possibly `415` due to unsupported content coding |
| T7 | Accepts JSON and gzip; send valid gzip | Server decodes then processes JSON |
| T8 | Accepts JSON; send JSON with field violating business constraint | `400` or `422` per contract |
| T9 | Returns JSON response only; client sends `Accept: application/xml` | Response negotiation, possibly `406`, do not infer `415` |
| T10 | Unsupported URI/method | `404` or `405` respectively, do not assume `415` |

## 12. Diagnosing `415` in Real Systems

When you see `415`, do not rush to change just one header line. Inspect systematically:

1. **Method + URI**: is the endpoint right? What data does that method's contract accept?
2. **`Content-Type` on the actual request**: are media type and parameters right? Did a library auto-set form, multipart, or text?
3. **`Content-Encoding`**: is the body actually compressed/encoded per the header? Does the server support that coding?
4. **Actual body bytes**: is it truly JSON, XML, form, image... and matching the declared structure?
5. **`Accept`**: only used to negotiate the **response**. Do not use it to fix the request format.
6. **`415` response**: read `Content-Type` of the error message; read the field describing supported media types if provided by the API, and response `Accept-Encoding` if the error is due to request content coding.
7. **Gateway, proxy, and framework**: does any layer rewrite headers/body, auto-decompress, or enforce media type rules before the request reaches the handler?
8. **Purposeful retry**: use a genuinely suitable serializer or encoding; do not retry the same malformed request endlessly.

### A Common Scenario with Multipart

A client uploads a file using a form-data library, yet manually sets:

```http
Content-Type: multipart/form-data
```

missing `boundary`, while the body was built with multipart delimiters. The server may fail to split the parts. The usually correct fix is to **let the multipart library construct both the body and the `Content-Type` containing the matching boundary**. Depending on parser and contract, the error can be `400` or `415`; do not attach one fixed code to all implementations.

### A Common Scenario with JSON

A JavaScript or Java client passes an object into an HTTP library, yet the library sends it as form, text, or a non-JSON string. The request may end up with an unexpected `Content-Type`. Compare the **request sent over the network** and serializer configuration before concluding the server rejects valid JSON.

### Minimal Instrumentation

For debugging, log carefully: request method, normalized path, `Content-Type`, `Content-Encoding`, payload length, response status, and parser error info. Avoid putting secrets or full sensitive bodies into logs solely to diagnose `415`.

## 13. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "`415` means the server cannot produce a JSON response." | `415` speaks about **request content**, usually involving `Content-Type` or `Content-Encoding` |
| "With `Accept: application/json`, uploaded XML becomes JSON." | `Accept` only states **response** preference |
| "Changing `Content-Type` to JSON turns an XML body into JSON." | You must convert the **actual data** appropriately |
| "Any malformed JSON is `415`." | Supported JSON with syntax errors is usually `400` |
| "`415` is only caused by `Content-Type`." | Unsupported content coding or direct data inspection can also cause `415` |
| "Missing `Content-Type` mandates HTTP to return `415`." | Depends on endpoint contract and how the server identifies content |
| "If a server supports `application/json`, it definitely supports every `+json`." | Acceptance of custom media types is decided by contract |
| "`Content-Encoding: gzip` only needs the header, no need to compress the body." | Header and actual bytes must stay consistent |
| "`Accept-Encoding` in a `415` response means the error body is compressed." | It can describe **codings the server accepts for request content** |
| "`415` and `406` are the same error." | `415` belongs to the **request input** direction, `406` belongs to the **response output** direction |
| "Changing method or URI fixes `415` automatically." | Only change if the contract shows a different right endpoint; understand what input type is supported |
| "Retrying `415` multiple times will succeed." | Format errors usually require fixing payload, serializer, or encoding |

## 14. Self-Check Questions and Exercises

**Question 1.** `POST /lessons` only accepts JSON. Client sends XML with `Content-Type: application/xml` and `Accept: application/json`. Which header directly causes the request format conflict? Why does `Accept` not fix it?

**Question 2.** Server supports JSON requests but does not decode Brotli requests. Client sends `Content-Type: application/json` and `Content-Encoding: br` with a valid Brotli body. Which status can be returned? Which extra header should the server declare if the error is due to coding?

**Question 3.** Client sends body `{"title":` with `Content-Type: application/json`. Why is this situation different from sending XML to a JSON-only endpoint?

**Question 4.** `Accept: application/xml`, yet the server only returns JSON responses. Does this relate to `406` or `415`? How does it depend on server policy?

**Question 5.** Why must the client convert the XML payload into actual JSON before changing `Content-Type`?

**Question 6.** For `multipart/form-data`, what is the `boundary` component used for? Why do many libraries need to generate this header themselves?

**Question 7.** A `415` response has `Content-Type: application/problem+json`. Does that prove the server accepted JSON requests? Which direction should you read this field from?

**Question 8.** Does every request without `Content-Type` receive `415`? Why?

**Question 9.** Is valid JSON whose content violates business rules guaranteed to be `415`? What other statuses might be appropriate?

**Question 10.** When seeing `415` in an application with an API gateway, which parts need checking before editing the backend handler?

### Answer Hints

1. `Content-Type: application/xml` describes uploaded XML not supported by the endpoint. `Accept` only describes the desired response.
2. Possibly `415` due to unsupported `Content-Encoding: br`; the server **should** return response `Accept-Encoding` listing accepted codings if appropriate.
3. Request has a supported JSON media type yet **invalid body syntax**, usually `400`.
4. Usually relates to `406` since it negotiates the **response**; server may choose fallback per contract.
5. Changing headers does not convert bytes; the server will parse the body per the declared type and may fail.
6. Boundary separates multipart parts; header and body must share the same value.
7. No. That header describes the **response's error body**, not a request media type accepted by the server.
8. No; the endpoint may infer content differently or reject per its own policy.
9. No; `400` or `422` may fit depending on semantics and API contract.
10. Check actual request, media type, content coding, body serialization, middleware/gateway, endpoint docs, and error response.

## Key Takeaways

- **`415 Unsupported Media Type`** indicates the server rejects **request content** because its format is not supported by the target resource's method; the cause can be **`Content-Type`**, **`Content-Encoding`**, or direct data inspection.
- **Request `Content-Type` = what type of data was sent**; **request `Accept` = what type of data is desired back**. Do not equate the two directions.
- **`415` differs from `406`**: one is request input, the other is response output. `415` also differs from malformed JSON (`400`), unprocessable data (`422`), and oversized body (`413`).
- **Headers must match actual body bytes**; renaming a media type does not convert XML to JSON, and declaring gzip does not auto-compress.
- If `415` is caused by unsupported coding, the server **should** provide `Accept-Encoding` in the response to indicate accepted codings for request content.
- When debugging, read the entire path **URI + method → request headers → body → server parser/policy → status + response headers + error body**. That is how to fix errors in accordance with HTTP request–response semantics.
