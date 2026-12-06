# Request, Response, Header, and Content Structure

## Objectives and Scope

In the **HTTP Foundations** chapter of the **INTEGRATION_API_REST** module, this lesson explains how to read a request and a response: which part identifies the target, which part expresses the operation, which part is metadata, and which part is the exchanged content.

The module focuses on REST API design based on resources, URIs, HTTP methods, and HTTP status codes, along with clear data contracts. Understanding message structure is the foundation for studying pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.

After this lesson, you will be able to:

- Separate the request line or status line, header section, and body in an HTTP/1.1 example.
- Distinguish target URI, query parameters, headers, and fields inside JSON.
- Explain `Content-Type`, `Accept`, `Content-Length`, and status codes.
- Recognize cases without a response body, as well as differences between illustrative structure and how HTTP/2 or HTTP/3 transmit messages.
- Map an HTTP contract to a Java request and a Spring controller without confusing business data with protocol metadata.

## 1. HTTP Is a Request-and-Response Message Exchange

In a typical HTTP interaction, a client sends a **request** asking the server to process it, and then receives a **final response** representing the result. One or more `1xx` informational responses may arrive before the final response; therefore, not every response should be treated as the final outcome of the request.

A client can be a Java application, browser, mobile app, or another service. The server the client connects to may be an origin server, a reverse proxy, or a gateway; intermediary layers can forward requests and responses.

```text
Client  -- request -->  Gateway/proxy  -- request -->  Origin
Client  <-- response -- Gateway/proxy  <-- response -- Origin
```

HTTP message structure and semantics do not depend on whether the server uses Java. Likewise, an API that returns JSON does not automatically become RESTful just because it runs over HTTP.

HTTPS uses HTTP over a channel protected by TLS. The concepts of methods, URIs, headers, statuses, and content still apply; HTTPS does not turn JSON into a different kind of HTTP message.

## 2. Looking at a Full Request and Response

The textual examples in this lesson use **HTTP/1.1** syntax for readability. For examples that include `Content-Length`, the JSON body is the exact single-line string shown, with no trailing newline character at the end of the body.

### 2.1. Order Creation Request

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Length: 47

{"items":[{"productId":"prd-10","quantity":2}]}
```

The request is divided into parts:

| Part | Value in Example | Role |
| --- | --- | --- |
| Request line | `POST /orders HTTP/1.1` | Method, request target, and HTTP version |
| `Host` header | `api.example.test` | Target authority in an HTTP/1.1 request |
| `Content-Type` header | `application/json` | Describes the format of the request content |
| `Accept` header | `application/json` | States the media type the client expects to receive in the response |
| `Content-Length` header | `47` | Number of bytes in the request content in the example |
| Blank line | Between the last header and the JSON | Terminates the header section |
| Body | JSON containing `items` | Input data according to the order creation contract |

The field names `items`, `productId`, and `quantity` are defined by the API contract. HTTP does not know whether `quantity` must be positive or whether `productId` exists in inventory.

### 2.2. Response When the Resource Has Been Created

```http
HTTP/1.1 201 Created
Location: /orders/ord-123
Content-Type: application/json
Content-Length: 35

{"id":"ord-123","status":"PENDING"}
```

| Part | Value in Example | Role |
| --- | --- | --- |
| Status line | `HTTP/1.1 201 Created` | HTTP version, status code, and reason phrase |
| `Location` header | `/orders/ord-123` | Reference to the newly created resource in the example |
| `Content-Type` header | `application/json` | Describes the format of the response content |
| `Content-Length` header | `35` | Number of bytes in the response content |
| Body | JSON containing `id`, `status` | Representation of the newly created order |

`201` indicates that the resource has been created. `PENDING` is the business status of the order. These two values belong to two different layers of meaning: successfully creating an order does not mean payment or delivery steps have all completed.

`Location` can be a relative URI reference as shown in the example. The client resolves it against the relevant URI of the response; you should not assume every `Location` is an absolute URL or serves the same purpose across all status codes.

## 3. Request Line: Method, Request Target, and Version

### 3.1. Common HTTP/1.1 Syntax

```text
METHOD SP request-target SP HTTP-version CRLF
```

`SP` is a space character. `CRLF` is the `\r\n` line-ending pair in HTTP/1.1 syntax; code blocks only display line breaks for readability.

Example:

```http
GET /orders/ord-123?include=items HTTP/1.1
Host: api.example.test
```

- `GET`: method.
- `/orders/ord-123?include=items`: request target.
- `HTTP/1.1`: version used in this illustrative message.

You should not parse this manually with naive string splitting in business application code. The HTTP server and framework are responsible for reading protocol syntax; the application receives already-parsed components through the corresponding APIs.

### 3.2. Methods Are Not Java Method Names

| Method | General Semantics |
| --- | --- |
| `GET` | Requests a representation of the target resource |
| `HEAD` | Requests metadata as when reading with `GET`, but the response contains no content |
| `POST` | Requests the target resource to process the enclosed content according to its own semantics; commonly used for creating resources or submitting an action |
| `PUT` | Creates or replaces the state of the resource at the target URI according to the contract |
| `PATCH` | Applies a set of changes according to a specified patch format |
| `DELETE` | Requests removal of the association between the target URI and the current functionality of the resource |

This table only guides how to read a request. Details regarding safety, idempotency, and method selection must be considered together with the business contract.

A Java method named `getOrder` does not automatically make an endpoint use `GET`. Conversely, `@PostMapping` maps `POST` requests even if the Java method has a different name.

### 3.3. Client-Side URL and On-the-Wire Request Target

Suppose the client uses the URL:

```text
https://api.example.test:8443/orders/ord-123?include=items#debug
```

| Component | Value | Role |
| --- | --- | --- |
| Scheme | `https` | Access mechanism tied to HTTP over TLS |
| Host and port | `api.example.test:8443` | Target authority |
| Path | `/orders/ord-123` | Resource path |
| Query | `include=items` | Query portion of the URI |
| Fragment | `debug` | Fragment information; not sent in the HTTP request target |

When the client sends directly using the standard origin-form request target of HTTP/1.1:

```http
GET /orders/ord-123?include=items HTTP/1.1
Host: api.example.test:8443
```

The scheme does not appear in this request line, and the fragment is not sent. Some situations, such as sending through a forward proxy or using `CONNECT`, use different request-target forms; you should not treat path-and-query as the only form for every HTTP/1.1 request.

HTTP/1.1 requires valid `Host` information. A single server may serve multiple domain names on the same infrastructure, so knowing the connection address alone is not enough to distinguish every application target.

### 3.4. Path Parameters and Query Parameters

In API documentation, the template `/orders/{orderId}` expresses a variable placeholder. An actual request uses `/orders/ord-123`, not the literal `{orderId}` placeholder.

A common query:

```text
/orders?status=PENDING&page=1&size=20
```

Under this contract's conventions:

- `status` is a filter.
- `page` and `size` are pagination parameters.
- Values arrive via the URI as text; converting them to numbers and validating value ranges belong to the server.

HTTP does not mandate that every API have `page`, number pages starting from 0 or 1, or always use `&` and `=` under the same data model. The API contract and query-encoding library must agree on how parameters are interpreted.

Do not concatenate user data directly into a URI without proper encoding. Characters such as space, `&`, or `/` may require encoding depending on position and purpose; a URI builder library helps preserve component boundaries. The `+` character also does not mean "space" in every URI component or every encoding scheme.

## 4. Headers: Metadata with Its Own Rules

### 4.1. Structure of a Field in HTTP/1.1

```text
Field-Name: field-value
```

Example:

```http
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
```

Header names are case-insensitive: `Content-Type` and `content-type` are the same field name. However, you must not arbitrarily lowercase all header values because of that. Tokens, identifiers, and other values have their own comparison rules; an access token, for example, is not a string you are free to transform.

A colon separates the name and value; senders do not add whitespace before the colon. Frameworks are responsible for generating valid syntax. Headers are not a JSON object and do not follow JSON string escaping rules.

### 4.2. Request Headers, Response Headers, and Shared Headers

| Header | Typical Placement | Meaning |
| --- | --- | --- |
| `Host` | HTTP/1.1 Request | Target authority |
| `Accept` | Request | Media types the client can accept for the response |
| `Authorization` | Request | Authentication credentials according to a defined scheme |
| `If-None-Match` | Request | Validator comparison condition, commonly used for cache validation |
| `Location` | Response | URI reference with meaning defined by status and contract |
| `ETag` | Response | Representation validator |
| `WWW-Authenticate` | Response | Authentication challenge information |
| `Set-Cookie` | Response | Instructs the user agent to store a cookie with specified attributes |
| `Content-Type` | Both | Media type of the content being sent |
| `Content-Length` | Both, when permitted | Content length in bytes |
| `Cache-Control` | Both | Caching directives; exact meaning depends on request vs. response |

This table is a guide for reading messages, not an exhaustive list. Seeing the same header name in both requests and responses does not mean both sides always use it with the same role.

### 4.3. Content-Type and Accept Answer Different Questions

```http
Content-Type: application/json
Accept: application/json
```

In an order creation request:

- `Content-Type` answers: **What format is the body I am sending?**
- `Accept` answers: **What response formats can I receive?**

A client sending JSON while requesting a different response format is valid if the server supports that contract. Setting `Accept: application/json` does not automatically turn an XML or plain-text body into JSON.

If the request's media type is unsupported, the server can return `415 Unsupported Media Type`. If it cannot provide a representation matching negotiation requirements under the endpoint's policy, the server can return `406 Not Acceptable`. Distinguish these two errors from malformed JSON or invalid business data.

If `Accept` is absent, you cannot infer that the client only accepts JSON. The contract and the server's negotiation rules determine the returned representation.

### 4.4. A Header Can Have Multiple Values, but Cannot Be Joined Arbitrarily

Some headers use list syntax, such as:

```http
Accept: application/json, application/problem+json
```

Some fields may appear multiple times and are handled according to specific rules. In particular, never merge multiple `Set-Cookie` lines into a single comma-separated string as if it were an ordinary list.

Applications should use their library's header-reading APIs rather than assuming every name always maps to a single string. When deploying a gateway, you must also preserve forwarding rules and avoid losing metadata from other layers.

## 5. Body: Content Does Not Self-Describe the Entire Contract

### 5.1. Bodies Can Carry Many Data Types

A body can be JSON, XML, plain text, binary files, form data, or parts of a multipart payload. HTTP does not require bodies to be JSON.

Example media types:

| Content-Type | Typical Content |
| --- | --- |
| `application/json` | JSON data |
| `application/problem+json` | A JSON representation of problem details |
| `text/plain; charset=utf-8` | Plain text in the stated character encoding |
| `application/pdf` | PDF document |
| `application/octet-stream` | Generic binary data |
| `multipart/form-data; boundary=example-boundary` | Multiple data parts, commonly used for forms or uploads |

With multipart, `boundary` is essential for separating parts; you cannot simply set `Content-Type: multipart/form-data` and send an arbitrary body. The multipart library is usually responsible for generating both the boundary and the matching body.

### 5.2. JSON Syntax and Business Rules Are Two Layers

```json
{
  "items": [
    { "productId": "prd-10", "quantity": 2 }
  ]
}
```

Valid JSON only tells you that the structure can be parsed according to JSON syntax. The contract must also define:

- Whether `items` is required or optional, and whether it may be empty.
- What identifier rules `productId` follows.
- Whether `quantity` is an integer and what range is allowed.
- Whether undeclared fields are ignored or rejected.
- What `null`, missing fields, and empty strings mean.

`{"quantity":2}` and `{"quantity":"2"}` have different data types. You should not rely on a library's automatic type coercion as a substitute for a published contract.

### 5.3. Requests Do Not Have to Have a Body

A read request typically needs only a URI and headers:

```http
GET /orders/ord-123 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Do not add `{}` just to make the request "structurally complete." In HTTP/1.1, a request with neither `Content-Length` nor `Transfer-Encoding` is defined as having no message body under framing rules.

Content inside a `GET` request has no universally defined semantics and may be rejected or handled differently across components. For ordinary APIs, express read conditions through the URI or design a dedicated search operation with an appropriate contract, rather than assuming every client and proxy will understand a `GET` body.

Similarly, the presence of a body does not determine the HTTP method. A `POST` without a body or a `PUT` with a body must be evaluated by semantics and contract, not solely by message shape.

## 6. Content Delimitation and Byte Length

### 6.1. The Blank Line Separates Headers and Body

For textual HTTP/1.1 messages:

```text
start-line CRLF
header-field CRLF
header-field CRLF
CRLF
[message-body]
```

The blank line terminates the header section. You cannot keep sending an `Authorization: ...` line after the blank line and expect the server to treat it as part of the original headers; at that point, those bytes belong to the next section of the message under framing rules.

A single connection may carry multiple consecutive messages. The receiver needs to know where content ends so it does not mistake bytes of the next message for the body of the previous one.

### 6.2. Content-Length Counts Bytes

```http
Content-Length: 11
```

can describe the ASCII body:

```json
{"ok":true}
```

The number `11` does not include the request line, status line, headers, or separating blank line. Nor is it the number of fields or the number of characters as counted by a programming language.

In Java:

```java
String json = "{\"name\":\"Bàn phím\"}";
int utf16Units = json.length();
int utf8Bytes = json.getBytes(StandardCharsets.UTF_8).length;
```

`String.length()` counts UTF-16 code units; that is not the number of bytes when sent as UTF-8. The accented characters in the example make the two results differ. `StandardCharsets` is in `java.nio.charset`.

If the content is compressed using a content coding, `Content-Length` when sent must describe the length of that encoded content, not the length of the uncompressed JSON. Protocol framing is not included in this value.

In normal applications, let the HTTP client or server calculate and emit the length header matching the actual bytes sent, rather than counting strings manually and setting the header by hand.

### 6.3. Transfer-Encoding and Content-Encoding Are Different

| Header | Example | What Does It Describe? |
| --- | --- | --- |
| `Content-Type` | `application/json` | How to interpret the content type after relevant decoding steps |
| `Content-Encoding` | `gzip` | Content coding applied to the representation content |
| `Transfer-Encoding` in HTTP/1.1 | `chunked` | How the message is encoded for transfer over that connection hop |

An HTTP/1.1 response can stream its body in chunks when the total length is not announced upfront:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

B
{"ok":true}
0

```

In this display format, line boundaries in chunked syntax use CRLF. `B` is 11 in hexadecimal, indicating a chunk containing 11 bytes of data; a size-`0` chunk terminates the chunk sequence, followed by the syntactic terminator. The example has no trailers.

The application receives the JSON after the HTTP stack removes framing; `B` and `0` are not JSON fields. An intermediary layer can change the framing on the next hop while preserving the meaning of the content.

Senders must not send both `Content-Length` and `Transfer-Encoding` in the same HTTP/1.1 message. The HTTP stack must produce consistent framing; do not blindly copy these headers when building a proxy yourself.

Some HTTP/1.1 responses can also be delimited by closing the connection under applicable rules. Therefore, the absence of `Content-Length` is not enough to conclude that a response has no body. You must consider message type, status, and framing.

### 6.4. Metadata Present Without Content

The following cases carry no response body:

- Response to `HEAD`.
- `1xx` informational responses.
- `204 No Content`.
- `304 Not Modified`.

Example:

```http
HTTP/1.1 204 No Content
```

Do not append `{}` JSON after `204`. Nor should you send `Content-Length` in a `204` or `1xx` response.

Some headers in a `HEAD` response describe the content a corresponding `GET` request would receive, even though `HEAD` transmits no content. A `Content-Length` on `HEAD` or `304`, when sent under specification rules, does not mean those responses actually contain a body of that length.

`304` serves conditional requests and typically leads to reusing a cached representation. It is not a `200` response whose JSON was truncated, nor is it a generic signal that any arbitrary business operation had "no changes."

## 7. Status Line and the Meaning of HTTP Results

### 7.1. Reading the Status Line

```http
HTTP/1.1 404 Not Found
```

- `HTTP/1.1`: protocol version in this representation.
- `404`: status code with HTTP-defined meaning.
- `Not Found`: reason phrase for human readability.

Clients rely on the status code and API contract, not on parsing English strings to decide success or failure. Reason phrases do not appear in this way in HTTP/2 or HTTP/3.

### 7.2. Status Code Classes

| Class | General Meaning | Examples |
| --- | --- | --- |
| `1xx` | Informational status during the exchange | `100 Continue` |
| `2xx` | Request was accepted and processed according to the specific status meaning | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| `3xx` | Redirection and related mechanisms | `301 Moved Permanently`, `304 Not Modified` |
| `4xx` | Request cannot be fulfilled due to an issue with the request or client-side condition per the code's semantics | `400 Bad Request`, `401 Unauthorized`, `404 Not Found` |
| `5xx` | Server or serving component encountered an issue while processing | `500 Internal Server Error`, `502 Bad Gateway`, `503 Service Unavailable` |

Not every `3xx` means a browser should navigate to another page; `304` is a clear example. `202` only confirms that processing has been accepted; it does not guarantee the final job will succeed.

### 7.3. Error Body and Status Must Be Consistent

An error response can use problem details:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Content-Length: 120

{"type":"about:blank","title":"Bad Request","status":400,"detail":"quantity must be positive","code":"INVALID_QUANTITY"}
```

In this example:

- HTTP code `400` lets clients and infrastructure recognize the outcome category.
- `Content-Type` indicates how to interpret the body.
- Problem details fields describe the issue.
- `code` is an extension field defined by the example contract, not a mandatory field in every HTTP response.

If the contract specifies that a request was rejected while the server still returns `200` with just an `error` field, components that only inspect the status code may misinterpret the result. Conversely, a body field named `status` does not replace the HTTP-layer status code.

Never assume every error response body is JSON matching the origin's schema. A proxy may return an error it generated itself; clients need to check status, headers, and parseability appropriately.

### 7.4. Receiving an Error Response Differs from Receiving No Response

Receiving `503 Service Unavailable` means the client received an HTTP response. Timeouts, connection errors, or TLS failures can prevent the client from receiving a final response.

Receiving no response does not prove the server failed to execute the operation. After a `POST` to create an order, the server may have created the order before the connection dropped prior to delivering the result. This is one reason retry and idempotency contracts must be designed explicitly and cannot be inferred from JSON structure alone.

## 8. HTTP/2 and HTTP/3 Preserve Semantics but Change Packaging

You should not assume every request on the network is a text string starting with `GET ... HTTP/1.1`.

HTTP/2 and HTTP/3 exchange information through framing and per-version header encoding mechanisms. The example below is a readable representation of a set of pseudo-headers and headers, not a literal byte dump from the wire:

```text
:method: POST
:scheme: https
:authority: api.example.test
:path: /orders
content-type: application/json
accept: application/json
```

The response has corresponding pseudo-headers:

```text
:status: 201
content-type: application/json
location: /orders/ord-123
```

Key differences to remember:

- There is no textual HTTP/1.1-style request line or status line on the wire.
- Field names in HTTP/2 and HTTP/3 are lowercase according to protocol rules.
- `Transfer-Encoding: chunked` is not used to delimit content as in HTTP/1.1; content travels inside the respective version's framing mechanism.
- HTTP/2 supports multiple streams over one connection; HTTP/3 uses QUIC. Do not infer that every request requires opening and closing a separate connection.

URIs, methods, statuses, media types, and data contracts remain the elements a REST API designer must understand. HTTP clients and servers translate them into the appropriate transport representation.

A tool may display a line like `HTTP/2 200` for readability. That is the tool's diagnostic UI, not evidence that HTTP/2 has a textual status line like HTTP/1.1.

## 9. Reading the Same Contract in Java and Spring

### 9.1. Sending a Request with Java HttpClient

This example uses `java.net.http.HttpClient`, available since JDK 11. The `.test` domain is illustrative; in practice, use an appropriate server URI.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class CreateOrderClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        HttpClient client = HttpClient.newHttpClient();

        String json = "{\"items\":[{\"productId\":\"prd-10\",\"quantity\":2}]}";

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/orders"))
                .header("Content-Type", "application/json")
                .header("Accept",
                        "application/json, application/problem+json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println(response.statusCode());
        System.out.println(response.headers()
                .firstValue("Content-Type")
                .orElse(""));
        System.out.println(response.body());
    }
}
```

Mapping Java code to HTTP message components:

| Java Code | Contract Component |
| --- | --- |
| `uri(...)` | Request target |
| `.POST(...)` | Method and body publisher |
| `.header("Content-Type", ...)` | Outgoing body format |
| `.header("Accept", ...)` | Response formats accepted by the client |
| `response.statusCode()` | Received HTTP status code |
| `response.headers()` | Response metadata |
| `response.body()` | Content read as a string by the body handler |

The HTTP client is responsible for packaging the request according to the negotiated protocol version; the code above does not force HTTP/1.1 transmission. Do not manually add `Host` or `Content-Length` just to make the code look like textual examples.

`client.send(...)` does not automatically turn every `4xx` or `5xx` status into an I/O exception. The application must inspect the status and handle the response contract. Conversely, connection failures or timeouts can raise exceptions without a final response to read.

This example reads the body as a string and does not yet deserialize JSON into a DTO or implement authentication or retries. For APIs requiring authentication, the client must send credentials according to the published mechanism.

### 9.2. Receiving a Request and Building a Response in Spring MVC

Assume the application already has a controller, an `orders` service, `CreateOrderRequest` and `OrderView` DTOs, and an appropriate JSON converter. Illustrative method:

```java
@PostMapping(
    value = "/orders",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
public ResponseEntity<OrderView> createOrder(
        @RequestBody CreateOrderRequest input) {
    OrderView created = orders.create(input);

    return ResponseEntity
            .created(URI.create("/orders/" + created.getId()))
            .body(created);
}
```

Imports and implementations for the service and DTOs are omitted. `URI` belongs to `java.net`; the remaining HTTP types and annotations belong to Spring.

| Spring Component | Role |
| --- | --- |
| `@PostMapping` | Maps HTTP method and request target per configuration |
| `consumes` | Constrains the request content media types accepted by the method |
| `produces` | Participates in selecting the response media type via negotiation |
| `@RequestBody` | Converts the request body into an object using a matching converter |
| `ResponseEntity.created(...)` | Builds a response with status `201` and a `Location` header |
| `.body(created)` | Supplies data for the converter to write as the response content |

Other annotations read different parts of the request:

- `@PathVariable` extracts a matched variable from the path.
- `@RequestParam` reads a request parameter via Spring's binding mechanism, typically for query or form parameters depending on context.
- `@RequestHeader` reads a request header.

Do not treat those three sources as arbitrarily interchangeable. An `orderId` inside JSON does not automatically populate `@PathVariable`, and a `contentType` field in a DTO does not automatically set the response `Content-Type`.

Deserializing JSON into a DTO does not prove the order is valid. Quantity validation, product checks, authentication, authorization, and error mapping still need proper implementation. This example focuses solely on the request–response boundary.

## 10. From Message Structure to a REST API Contract

An API contract needs to describe far more than JSON schemas:

| Question | Message Part or Convention to Publish |
| --- | --- |
| Which resource is called? | URI, path variables, and query parameters |
| What action is requested? | HTTP method |
| What data is sent? | Request body, media type, schema, and validation |
| What identity or preconditions are needed? | Headers or authentication scheme, and contract conditions |
| How is success expressed? | Status, relevant headers, and response schema |
| How is failure expressed? | Status, error media type, error schema, and business codes |
| Can the result be reused? | Cache metadata and validators |
| Can the operation be resent? | Method semantics and idempotency mechanism, if any |

Important connections:

- **Pagination:** queries control the dataset slice; body fields or link headers may describe the next page per the contract.
- **Caching:** `Cache-Control`, `ETag`, and conditional requests govern reuse; a JSON field named `cached` does not replace them.
- **Idempotency:** if an API defines a deduplication key in a header, the server must enforce that meaning. Having a header name alone does not create deduplication.
- **OpenAPI:** must describe parameters, request bodies, responses, headers, and relevant security schemes; listing JSON models alone is insufficient.
- **Testing:** must verify that status, headers, and body work together properly, not just assert on a single JSON field.

HTTP is often described as stateless, but that does not mean every request must open a new connection or that servers cannot store resources. The request structure must carry sufficient context per the contract, while connections can be reused and business data remains stored on the server.

## 11. Misconceptions to Avoid

| Misconception | More Accurate Understanding |
| --- | --- |
| URL and body are two ways to write the same thing | URIs identify targets and queries; bodies carry content per request semantics. Each has contract-defined roles. |
| Having `Accept: application/json` makes the outgoing body JSON | `Accept` specifies desired response formats; `Content-Type` describes the content being sent. |
| Header names are case-insensitive, so values are too | Values follow their own rules; do not arbitrarily transform tokens or identifiers. |
| `Content-Length` equals `String.length()` | The header counts actual content bytes sent, not UTF-16 code units. |
| Every response has a body and bodies are always JSON | Some responses have no content, and many media types exist besides JSON. |
| `204` should still send `{}` for consistency | `204` carries no body; client schemas must reflect that. |
| `200` and `PENDING` contradict each other | HTTP status and business state are two layers of meaning; read both per the contract. |
| `304` is a `200` response missing its body | It is a response to a conditional request, carries no body, and is typically paired with a stored representation. |
| Chunk sizes are part of the JSON | Chunking is HTTP/1.1 framing; the HTTP stack strips framing before the application parses content. |
| Sending JSON over HTTP makes an API RESTful | You must also consider resource modeling, semantics, and architectural constraints. |
| Receiving no response means the request did not execute | The server may have performed side effects before the connection dropped; a clear retry contract is needed. |

You should also distinguish these three cases when designing schemas:

```text
No content
JSON null
Empty JSON object {}
```

These are not three equivalent ways of writing the same thing. JSON readers may handle `null` and `{}` differently, while a response with no content has no JSON value to parse at all.

## 12. How to Read an HTTP Interaction Systematically

When inspecting logs, documentation, or test-tool output, follow this order:

1. **Target and method:** where is the request sent, what operation is requested, and where do parameters live?
2. **Version and display format:** are you looking at HTTP/1.1 text or an HTTP/2 or HTTP/3 diagnostic view?
3. **Request headers:** what are the input format, accepted response formats, authentication, and relevant preconditions?
4. **Request body:** is there content; does it match the published media type and schema?
5. **Response status:** in what sense did the request complete; is it a final outcome or an informational response?
6. **Response headers:** are there `Location`, validators, cache policies, or other details the client must act on?
7. **Response body:** is content allowed; do media type and schema align with the status?
8. **No result received:** was it an HTTP error response or a transport failure leaving execution outcome unknown?

For example, if `POST /orders` returns `201`, `Location: /orders/ord-123`, and JSON containing `status: PENDING`, the appropriate conclusion is that the order resource has been created and is currently pending. To know whether payment or fulfillment has completed, you must consult the business contract rather than inferring it from the presence of JSON or HTTPS.
