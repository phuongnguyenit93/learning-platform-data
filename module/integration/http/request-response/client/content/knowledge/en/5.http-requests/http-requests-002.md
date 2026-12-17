# Content-Type, Accept, and Content Negotiation

When an application calls an external service, sending the right HTTP method and URI is still not enough. Both sides also need to agree on **what format the body is represented in**, **what format the client wants to receive**, and **what to do if the actual format does not match**. This is the core role of the two HTTP headers `Content-Type` and `Accept` along with the **content negotiation** mechanism.

For example, an order service sends JSON to the Inventory API, but the partner only accepts XML; or a client expects JSON and receives an HTML error page from a gateway. Ignoring these two headers can cause the application to parse data incorrectly, mask integration bugs, or return unreliable information to business logic.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, aimed at building reliable HTTP clients on Java 21, Spring RestClient/WebClient, with policies for authentication, timeouts, retries, observability, and testing abnormal network conditions. The focus here is the **representation contract**: the format of request and response bodies.

## 1. Two Headers About Format, Going in Opposite Directions

| Header | Which Question Does It Answer? | Who Declares It? | Example |
|---|---|---|---|
| `Content-Type` | What format is **this message's body** currently in? | The message sender: client for a request body, server for a response body | `Content-Type: application/json` |
| `Accept` | Which representation types **can/prefer to receive** in the response? | The client in the request | `Accept: application/json, application/xml;q=0.5` |

A single request can contain **both**: `Content-Type` describes the data the client is sending, while `Accept` states what the client wants back.

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Authorization: Bearer <token>
Content-Type: application/json
Accept: application/json
Content-Length: 30

{"sku":"ABC-123","quantity":2}
```

The server may respond with:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/rs-901

{"reservationId":"rs-901","state":"HELD"}
```

In the request, `Content-Type: application/json` declares that the body is JSON. `Accept: application/json` requests preferring JSON in the response. In the response, `Content-Type` identifies the representation **actually sent back**. These two directions are independent: an API can accept JSON and return XML, or accept a binary file and return JSON containing the processing result, if the contract specifies so.

### Common Misconceptions

- **"Having `Accept: application/json` means the request body is JSON."** False: the request body is described by the request's `Content-Type`.
- **"Having `Content-Type: application/json` means the server must return JSON."** False: this request header only describes the request body; the response format depends on `Accept`, server capabilities, and the API contract.
- **"GET must have `Content-Type`."** Not necessarily: `GET` normally has no body; setting `Content-Type` on a bodyless request usually has no practical value.
- **"Receiving `200` means you can parse JSON."** False: the client still needs to inspect the actual representation, check the body, and decode/validate it.
- **"`Accept` is a command the server must obey."** Not strictly: the server may apply negotiation or ignore preferences depending on its design. The client must check the response `Content-Type`, not merely trust the `Accept` it sent.

## 2. Media Types: The Values of `Content-Type` and `Accept`

A media type typically takes the form:

```text
type/subtype; parameter=value

application/json
text/plain; charset=utf-8
multipart/form-data; boundary=----uploadBoundary42
application/problem+json
application/vnd.example.order+json
```

**Type/subtype** describes the format of the representation. **Parameters** provide additional information when defined by the media type. For instance, `charset=utf-8` is useful for many text formats; `boundary` is an essential parameter for separating parts in `multipart/form-data`.

| Media Type | Where Used | Integration Notes |
|---|---|---|
| `application/json` | REST APIs returning objects, lists, or accepting JSON | JSON exchanged between systems typically uses UTF-8; schema validation is still required |
| `application/problem+json` | Error descriptions per Problem Details | Has `+json` suffix but is **not equal** to the string `application/json` |
| `application/xml` | XML data, legacy partners | Requires an appropriate XML parser and security policies |
| `text/plain; charset=utf-8` | Plain text | Charset affects how bytes are converted to characters |
| `application/octet-stream` | Binary data without a more specific type | Do not automatically convert to a string or JSON |
| `image/png` | PNG images | Should be received and processed as bytes/streams |
| `application/x-www-form-urlencoded` | Forms with name–value pairs | Not JSON; has encoding rules for spaces and `+` |
| `multipart/form-data; boundary=...` | File uploads and multiple parts in one body | The boundary must match the actual part delimiters in the body |
| `application/merge-patch+json` | JSON Merge Patch (RFC 7396) | Update semantics differ from ordinary JSON |
| `application/json-patch+json` | JSON Patch (RFC 6902) | Body is an array of patch operations; do not substitute `application/json` |

The `+json` suffix in `application/problem+json` or `application/vnd.example.order+json` indicates JSON syntax, but the application **must not assume** every decoder, library, or endpoint accepts all `+json` media types. Rely on the contract and actual converters.

**Do not confuse `Content-Type` with other headers:**

| Header | Function |
|---|---|
| `Content-Type: application/json` | Format of the representation |
| `Content-Encoding: gzip` | Content compression/encoding on the wire; after decompression, it remains the same media type |
| `Accept-Encoding: gzip, br` | Which content codings the client accepts for the response |
| `Content-Length` | Content length in bytes in cases where the header is used |
| `Transfer-Encoding: chunked` | HTTP/1.1 data framing mechanism; does not specify JSON or XML |
| `Accept-Language: vi` | Language preference for the representation; does not determine the media type |
| `Content-Language: vi` | Natural language of the content, not JSON/XML type |

A response can have both `Content-Type: application/json` and `Content-Encoding: gzip`. The client must handle transport content coding first and then interpret the body according to the media type; the two decoding steps **do not replace each other**.

### JSON and Charset

Under current standards, JSON exchanged between systems uses UTF-8. The `application/json` media type **does not define a `charset` parameter** to alter decoding per its specification; do not rely on arbitrary `charset=...` parameters to allow non-UTF-8 JSON. When reading bytes directly with the JDK, a UTF-8 JSON contract can be decoded using `StandardCharsets.UTF_8`. For `text/plain` or media types with a defined charset parameter, respect valid charsets per the contract.

## 3. How Does Content Negotiation Work?

When the client sends `Accept`, the server can select a representation from the formats it supports. This is **proactive negotiation**: the client advertises preferences, and the server selects what to return.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as API server
    C->>S: GET /v1/items/ABC-123<br/>Accept: application/json, application/xml;q=0.5
    Note over S: Supports JSON and XML<br/>Matches media ranges and quality values
    S-->>C: 200 OK<br/>Content-Type: application/json<br/>{...}
    Note over C: Checks status and Content-Type<br/>before decoding body
```

Reasonable client-side steps:

1. Identify **which representations can be handled** and the API contract.
2. Send an `Accept` header describing those formats; if needed, use quality values `q` to indicate preference.
3. Receive the response and inspect the status, actual `Content-Type`, and necessary headers.
4. Select a decoder for a supported media type; validate the schema and data semantics.
5. If incompatible, report an integration error with diagnostic details; do not force HTML/XML into JSON or silently return default values.

### Quality Preference `q`

Example:

```http
GET /v1/items/ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/json, application/xml;q=0.6, */*;q=0.1
```

Explanation:

- `application/json` omits `q`, defaulting to a quality of `1`.
- `application/xml;q=0.6` is an acceptable format with lower preference.
- `*/*;q=0.1` allows other media types with low preference.
- `q=0` means that media range is **not acceptable** under the client's negotiation criteria.
- Quality ranges from `0` to `1`; media range specificity and parameters can affect priority selection. Do not naively sort solely by order of appearance in the header.

If the client only parses JSON, sending `Accept: application/json` can be better than adding `*/*`. An overly broad choice tells the server the client can receive other types even though it has no parser for them. If the client knows how to handle multiple types, it can use `application/json, application/xml;q=0.5`.

Common media ranges:

```text
Accept: application/json
Accept: application/json, application/xml;q=0.5
Accept: application/*
Accept: */*
```

When a request **contains no `Accept` header**, under HTTP semantics the client is treated as accepting any media type during negotiation. This **does not mean the client can actually parse every type**; the SDK still needs to constrain what it can handle.

Do not assume `application/json` matches `application/problem+json` under standard media type matching. They are two distinct media types; to advertise support for both, list them explicitly:

```http
Accept: application/json, application/problem+json
```

In practice, many APIs still return problem details on error per their own contract; therefore, the client must handle error responses based on **the actual status and media type**, even when `Accept` did not list every possible error type.

### Must the Server Return `406`?

Not necessarily. When the server has no representation matching `Accept`, it may return **`406 Not Acceptable`**, but HTTP standards also allow other responses, such as disregarding preferences and returning a content format the server deems appropriate. Consequently, **the client must verify the response's `Content-Type`**, even after sending a very specific `Accept`.

## 4. Distinguishing `406 Not Acceptable` and `415 Unsupported Media Type`

These two status codes are easily confused because both relate to content types. Look clearly at the **direction of the body**:

| Case | Header Causing the Issue | Relevant Data Direction | Typical Error |
|---|---|---|---|
| Client **wants XML**, but server only has JSON | `Accept: application/xml` | **Response** server → client | `406 Not Acceptable` |
| Client **sends XML**, but endpoint only accepts JSON | `Content-Type: application/xml` | **Request** client → server | `415 Unsupported Media Type` |
| Client sends invalid JSON | Valid `Content-Type: application/json` but malformed syntax | Request | `400 Bad Request` may be appropriate |
| Client sends valid JSON that violates business rules | Correct content type; content not accepted | Request | `400`, `409`, or `422 Unprocessable Content` depending on contract |
| Client wants JSON, server returns HTML with `200` | Out-of-contract response `Content-Type: text/html` | Response | Client detects a **contract/format error**; does not turn it into `406` |
| Server returns `204 No Content` | No response body | Response | Do not parse JSON, even if request had `Accept: application/json` |

### `415` Example

Client sends:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Content-Type: application/xml
Accept: application/json

<reservation><sku>ABC-123</sku></reservation>
```

If the endpoint only accepts JSON, the server may respond:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"type":"about:blank","title":"Unsupported Media Type","status":415}
```

When encountering `415`, **do not retry as-is** expecting the error to resolve itself. Check the request type, body serialization, and target API specification. `415` can also relate to an unsupported content coding; when troubleshooting, also check `Content-Encoding` if used.

### `406` Example

Client sends:

```http
GET /v1/items/ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/xml
```

If the API only has JSON and chooses to reject the representation request:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Acceptable","status":406}
```

The JSON error body above is only an **example of what an API contract might choose**; do not assume every server returns JSON on `406`/`415`, or always includes an error body.

**Fundamental difference:** `415` refers to the format **the server receives**; `406` refers to the format **the client asks to receive**. Receiving an unsupported format with status `200` is a **contract violation the client must detect**, not the client "receiving a `406` code."

## 5. `Content-Type` Must Match the Actual Body

A header is a **declaration about the body**, not proof that the body is valid.

A request declaring `Content-Type: application/json` while sending:

```text
sku=ABC-123&quantity=2
```

is a form-encoded body, not JSON. The server may return `400` because JSON parsing fails, even though the header looks right. Conversely, a JSON body with `text/plain` can lead to `415` or misprocessing under the wrong format.

### Sending JSON

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Content-Type: application/json
Accept: application/json, application/problem+json

{"sku":"ABC-123","quantity":2}
```

In code, **serializing objects to JSON** and setting `Content-Type` must stay consistent. JDK `HttpClient` has no built-in JSON object mapper; Spring `RestClient`/`WebClient` can use message converters/codecs on the classpath to serialize objects.

### Sending Form Data

```http
POST /v1/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=read%3Astock
```

This is form data; do not treat it as JSON merely because the desired response is JSON. In form encoding, spaces usually become `+`; reserved characters in values must be encoded per convention.

### Multipart Upload

```http
POST /v1/documents HTTP/1.1
Host: documents.example.com
Content-Type: multipart/form-data; boundary=----BoundaryX

------BoundaryX
Content-Disposition: form-data; name="file"; filename="report.txt"
Content-Type: text/plain

example
------BoundaryX--
```

`boundary` is a `Content-Type` parameter and must match the exact delimiter separating the parts in the body. When the library provides a multipart API, **let the library generate the boundary and corresponding header**; manually setting `Content-Type: multipart/form-data` without a boundary, or generating a boundary that differs from the body, usually prevents the server from parsing it.

### PATCH Cases

`PATCH` clearly illustrates that JSON syntax alone is **not enough to choose the right media type**:

```http
PATCH /v1/items/ABC-123 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/json

{"description":"Updated"}
```

Changing it to `application/json-patch+json` changes the **semantics** of the body: JSON Patch typically takes an array of operations such as `[{"op":"replace","path":"/description","value":"Updated"}]`. The API may return `415` if the wrong media type is used even though the body is still valid JSON.

## 6. Java 21 JDK `HttpClient`: Sending and Validating Media Types Explicitly

JDK `java.net.http.HttpClient` lets you set headers and send bytes or strings. It **does not automatically convert Java DTOs to JSON** and **does not treat `4xx`/`5xx` as exceptions**; you must handle HTTP statuses and representations according to the contract.

The following example creates a reservation using a **hardcoded JSON body for illustration**. In a real application, always use a JSON serializer to properly escape dynamic data—never concatenate user names/SKUs directly into JSON strings.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public final class ReservationJdkClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public String reserveSample()
            throws IOException, InterruptedException {

        // Fixed body; dynamic data must be serialized with a JSON library.
        String json = "{\"sku\":\"ABC-123\",\"quantity\":2}";

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://inventory.example.com/v1/reservations"))
                .timeout(Duration.ofSeconds(3))
                .header("Content-Type", "application/json")
                .header("Accept",
                        "application/json, application/problem+json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<byte[]> response =
                http.send(request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        if (status == 204) {
            // The specific contract must define what 204 means.
            return "";
        }
        if (status < 200 || status >= 300) {
            // Do not assume an error body is necessarily JSON.
            throw new IOException("Reservation API returned HTTP " + status);
        }

        String mediaType = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);

        if (!"application/json".equals(mediaType)) {
            throw new IOException(
                    "Invalid Content-Type in response: " + mediaType);
        }

        if (response.body().length == 0) {
            throw new IOException("Missing response body per contract");
        }

        return new String(response.body(), StandardCharsets.UTF_8);
    }
}
```

In this example, the code selects `BodyHandlers.ofByteArray()` so it can inspect the bytes and decode only when the media type matches. Calling `.split(";", 2)` only illustrates simple `type/subtype` extraction for a given contract; a full media type parser must handle parameter syntax and quoted strings properly.

After obtaining the JSON string, the application still must **parse JSON and validate the schema**. For example, `{"reservationId":null}` may be valid JSON yet violate the business contract. In production, also enforce body size limits before feeding data to the parser, and handle timeouts and retries according to operation safety. For `POST` with side effects, a timeout **does not prove** the server failed to create the reservation; retry policies should rely on idempotency keys or reconciliation.

### Standard GET Call

```java
HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/items/ABC-123"))
        .header("Accept", "application/json")
        .GET()
        .build();
```

`GET` here has no request body, so there is no need to declare `Content-Type`. If the API has specific header requirements, follow the contract, but do not confuse sending `Content-Type` with requesting JSON in the response.

## 7. Spring Framework 6.1 `RestClient`: Distinguishing `contentType` and `accept`

With Spring Framework 6.1 (for example, in a Spring Boot 3.3 application with `spring-boot-starter-web`), `RestClient` provides a fluent API and leverages configured HTTP message converters. With a matching JSON converter, Java objects can be serialized to JSON and JSON responses can be converted to Java records.

```java
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class ReservationRestGateway {
    private final RestClient api;

    public ReservationRestGateway(RestClient.Builder builder) {
        this.api = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public ReservationResponse reserve(ReservationRequest data) {
        ReservationResponse response = api.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(
                        MediaType.APPLICATION_JSON,
                        MediaType.valueOf("application/problem+json"))
                .body(data)
                .retrieve()
                .body(ReservationResponse.class);

        if (response == null) {
            throw new IllegalStateException(
                    "Reservation API returned unexpected empty body");
        }
        return response;
    }

    public record ReservationRequest(String sku, int quantity) {}
    public record ReservationResponse(String reservationId, String state) {}
}
```

Here:

- `.contentType(MediaType.APPLICATION_JSON)` declares the **request body** format.
- `.accept(...)` declares the desired **response** types.
- `.body(data)` passes the object into the message converter pipeline; the matching converter determines serialization.
- `.retrieve().body(ReservationResponse.class)` requests deserializing the response according to the converter/representation.
- By default, `retrieve()` throws errors for many `4xx`/`5xx` responses. To map errors per contract, use `onStatus(...)` or `exchange(...)` and read the status/body in a controlled way.

Not every `+json` type is accepted by the application if the converter or contract does not support it. For instance, `application/problem+json` should be handled as a distinct error representation rather than deserialized into `ReservationResponse`. On a success response whose media type is unsupported by converters, reading the body may fail; **that is a signal to preserve for diagnosing a contract mismatch**, not to convert into an empty result.

### No Need to Declare `Content-Type` for a Bodyless GET

```java
public String getItem(RestClient api) {
    return api.get()
            .uri("/v1/items/ABC-123")
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(String.class);
}
```

If you need to strictly validate the content type before parsing, `RestClient.exchange(...)` allows inspecting the response/status with custom logic. Using `body(String.class)` merely reads a string and is not enough to verify that the response matches a JSON schema; the adapter layer still needs validation when required by the contract.

## 8. Spring Framework 6.1 `WebClient`: Same Headers, Reactive Model

`WebClient` belongs to Spring WebFlux, uses codecs, and returns `Mono`/`Flux`. In Spring Boot 3.3, with the appropriate dependencies, inject the pre-configured `WebClient.Builder` to stay consistent with application customizers and observability.

```java
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReservationWebGateway {
    private final WebClient api;

    public ReservationWebGateway(WebClient.Builder builder) {
        this.api = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public Mono<ReservationResponse> reserve(ReservationRequest data) {
        return api.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(
                        MediaType.APPLICATION_JSON,
                        MediaType.valueOf("application/problem+json"))
                .bodyValue(data)
                .retrieve()
                .bodyToMono(ReservationResponse.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Missing response body")));
    }

    public record ReservationRequest(String sku, int quantity) {}
    public record ReservationResponse(String reservationId, String state) {}
}
```

The difference from `RestClient` is that `Mono<ReservationResponse>` describes an asynchronous pipeline, typically executed upon subscription. Do not call `.block()` arbitrarily on the event loop; if the business logic uses a reactive model, keep `Mono` across the calling layer.

When the server returns a `4xx`/`5xx` response, `retrieve()` emits an error signal by default (usually via `WebClientResponseException`). Use `onStatus(...)` to handle error media types separately, or `exchangeToMono(...)` when full control over status, headers, and body is needed. This matters when an API returns a business-meaningful `409` or uses `application/problem+json` for errors while using `application/json` for success responses.

Policies such as timeouts, retries, connections, and TLS **are not determined by `Content-Type`/`Accept`**. The adapter design must classify network errors, HTTP statuses, codec failures, and schema violations separately. A JSON parse failure caused by an HTML response must not be retried like a transient `503`.

## 9. `application/problem+json` Error Responses

Problem Details provides a standardized representation for expressing HTTP errors. A body may look like this:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-quantity",
  "title": "Invalid quantity",
  "status": 422,
  "detail": "quantity must be greater than zero",
  "instance": "/v1/reservations/requests/req-99"
}
```

The client should check the HTTP `status` first, then select a parser based on the error media type and actual schema. The `status` field inside the JSON is descriptive information and **does not replace** the HTTP status line. An API may also send errors in a different format or with an empty body; the client must have a fallback path instead of blindly parsing every error as `ProblemDetail`.

A policy can be structured as follows:

```text
Receive HTTP response
      |
      +--> 2xx with body? --> Verify Content-Type per success contract
      |                         |
      |                         +--> Valid JSON --> parse + validate
      |                         +--> Wrong type --> integration error
      |
      +--> 204 / HEAD / bodyless status --> Do not parse content
      |
      +--> 4xx / 5xx --> Classify by status
                                |
                                +--> application/problem+json
                                |        --> parse error safely
                                +--> other type / no body
                                         --> preserve status, request ID, and safe details
```

Specifically, `204 No Content`, `304 Not Modified`, and responses to `HEAD` requests carry no response content for the client to parse in the usual way. A `HEAD` response may carry `Content-Type` as metadata describing the representation that would be returned by a corresponding `GET`; the header's presence **does not mean a body is present**.

## 10. Content Negotiation Also Affects Caches and Proxies

When one URL can return multiple formats depending on `Accept`, intermediate caches must know which representation corresponds to which request. The server can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"sku":"ABC-123","available":8}
```

`Vary: Accept` tells caches to consider the request's `Accept` value when selecting a stored response. If the server returns JSON to one client and XML to another, but the cache fails to distinguish variants, the system can serve the wrong content type even when the origin server behaves correctly.

There can also be `Vary: Accept-Language` or `Vary: Accept-Encoding` when representations additionally depend on language or compression. These are **different** negotiation dimensions. In integrated systems with CDNs, gateways, or proxies, inspect the actual headers along the path, not only the origin server code.

Additionally, middleware may return a proxy's HTML error page even when the client sent `Accept: application/json`. For example, if a proxy fails and returns `502 Bad Gateway` with `Content-Type: text/html`, the client should record this as an HTTP/gateway error, **not try to parse HTML as JSON**, and preserve the original status.

## 11. Operational and Security Notes for HTTP Clients

**Distinguish three classes of errors:**

1. **Transport errors**: DNS, TLS, timeout, connection reset; there may be no HTTP response or `Content-Type` at all.
2. **HTTP errors**: responses with statuses `400`, `406`, `415`, `429`, `503`…; interpret per the contract.
3. **Representation errors**: response status may be `200`, but the body has the wrong media type, charset, JSON syntax, or schema.

Each error class requires different handling. Do not retry `415` endlessly when the sent media type is wrong; do not turn gateway-returned HTML into a default JSON object; do not assume `application/json` guarantees non-malicious JSON.

**Data and parser limits:**

- Bound body size, nesting depth, and parser resources according to application capacity, especially when receiving responses from less-trusted partners.
- For XML, configure parsers to disable dangerous features such as external entity resolution according to the library used.
- Do not rely on arbitrary content "sniffing" to accept out-of-contract media types; it easily hides configuration mistakes and creates inconsistent behavior.
- Never log raw `Authorization` tokens, cookies, PII, or bodies containing sensitive information just to diagnose parse errors.

**Observability:**

- Record the method, endpoint template, downstream service, status, **expected media type and actual media type**, parse/deserialization error type, latency, and retry count.
- Track `406`/`415` rates separately from `5xx`. A spike in `415` after a deployment often indicates a regression in the client serializer or headers.
- Propagate correlation/trace IDs across services, but avoid using dynamic URIs or raw bodies as metric labels.
- Do not auto-retry `POST` when the server-side outcome is unknown: proper content negotiation does not solve idempotency. For operations with side effects, apply deduplication keys or reconciliation per the contract.

## 12. Designing a Content Negotiation Test Matrix

An HTTP mock server like WireMock or MockWebServer can actively return different statuses, headers, and bodies. With Spring RestClient/WebClient, Spring's test support can also be used for the adapter layer; however, to verify the headers actually sent by the transport, integration tests via an HTTP mock server are needed.

| Scenario | Simulated Request / Response | Expected Client Behavior |
|---|---|---|
| GET receives valid JSON | `Accept: application/json`; response `200 application/json` | Parse and validate JSON |
| POST sends valid JSON | `Content-Type: application/json`; JSON body | Server receives the right format and data |
| Sends JSON but declares `text/plain` | Response `415` | Detect request contract error; do not retry pointlessly |
| Accepts only XML, server has only JSON | Response `406` | Report clear negotiation error |
| Server ignores `Accept` | `Accept: application/json`; response `200 text/html` | Detect mismatch; do not parse as JSON |
| Standard problem JSON | Response `422 application/problem+json` | Read status and problem body per error schema |
| No body | `204` or `HEAD` response | Do not attempt to parse JSON |
| Malformed JSON body | `200 application/json`, body `{bad-json` | Report decode error; do not treat as success |
| Valid JSON syntax but missing field | `200 application/json`, missing `reservationId` | Detect schema/business violation |
| Abnormally large response body | `200 application/json`, payload exceeds limit | Bound resources and fail in a controlled manner |
| Proxy returns HTML error | `502 text/html` | Preserve error/gateway status; do not try to parse JSON |
| Multiple representations and caching | `Vary: Accept`, sends JSON/XML per `Accept` | Cache and client receive the right representation |
| Form or multipart | `application/x-www-form-urlencoded` or multipart with boundary | Body, headers, and boundary are consistent |
| Text charset | `text/plain; charset=utf-8` | Bytes are decoded using the supported charset |
| Request times out before response | No status/headers received | Classify as network error; do not assume negotiation failed |

### Example of Two Different Contracts on the Same Endpoint

Suppose an API allows two representations:

- `Accept: application/json` → returns `200` with `Content-Type: application/json`.
- `Accept: application/xml` → returns `200` with `Content-Type: application/xml`.

A test that only asserts the response body contains the same business data is **insufficient**. Verify the corresponding `Content-Type` header, valid JSON/XML syntax, and `Vary: Accept` when responses are cached by representation. Then add a test with `Accept: image/png`: if unsupported, depending on policy the server may return `406` or another response; the client must still handle not receiving the desired media type.

### Hands-On Exercise with the Reservation API

The Inventory API declares:

```text
POST /v1/reservations
Request media type:  application/json
Successful response: 201 application/json
Error response:      application/problem+json (when the API returns an error body)
GET /v1/items/{sku}
Supported response:  application/json
```

Build a client satisfying four requirements:

1. **Send proper requests:** build the JSON body from a DTO, set `Content-Type: application/json` and `Accept: application/json, application/problem+json`; do not set `Content-Type` on bodyless GETs.
2. **Read success safely:** check the status and response `Content-Type`, parse JSON, verify `reservationId` and `state` match the contract; distinguish `201` with a body from bodyless `204` if supported by the server.
3. **Read errors semantically:** on `406`, `415`, `422`, and `503`, preserve the status, request ID, and decodable error info; do not apply the same retry policy to all of them.
4. **Test abnormal network paths:** mock `201 text/html`, `422 application/problem+json`, empty body, `502 text/html` from a proxy, timeouts, and oversized JSON bodies; record call counts and ensure the reservation operation is not duplicated outside policy.

## 13. Self-Check Questions

1. In a `POST` request with a JSON body expecting an XML response, what are `Content-Type` and `Accept` respectively?
2. Why does a bodyless `GET` typically need `Accept` rather than `Content-Type`?
3. Does `Content-Type: application/json` guarantee that the JSON body matches the schema? What else must be checked?
4. What is the difference in data direction and cause between `406 Not Acceptable` and `415 Unsupported Media Type`?
5. If a client sends `Accept: application/json` but receives `200 text/html`, what must the client do?
6. Why should you not enable `Accept: */*` when an HTTP adapter only knows how to deserialize JSON?
7. When is the `Vary: Accept` header important for caching?
8. Does `Content-Encoding: gzip` replace `Content-Type: application/json`?
9. Why do `application/json-patch+json`, `application/merge-patch+json`, and `application/json` have different semantics?
10. After a `POST` timeout, can you automatically retry merely because the media types were declared correctly?

**Key takeaway:** `Content-Type` describes the **actual representation of the message being sent**, whereas `Accept` describes the representations **the client wishes to receive in the response**. Content negotiation helps two systems pick an interoperable format, but it **does not waive the responsibility to verify the actual response, status, syntax, and schema**. Whether using Java 21 `HttpClient`, Spring `RestClient`, or `WebClient`, a reliable HTTP client must detect media type mismatches, classify `406`/`415` and network failures semantically, preserve diagnostic context, and test abnormal response scenarios.
