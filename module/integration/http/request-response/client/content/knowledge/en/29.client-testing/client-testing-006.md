# Testing Error Statuses, Empty Bodies, and Undecodable Bodies

An HTTP client calls an orders API and gets **404 Not Found** with a JSON error description; another request gets **204 No Content**; a third gets **200 OK** with a truncated JSON string in the body. None of these three scenarios can be handled by naive rules such as "getting a response means success" or "if JSON fails to parse, return null." Mistaking **404** for absent data hides authentication/routing mistakes; treating **204** as broken JSON turns a valid deletion into a failure; swallowing decode failures on **200** can write empty data into the database and mark a sync completed.

**Testing an HTTP client at the response boundary** requires verifying simultaneously: actual status, headers and media type, presence or absence of a body, complete body reading, decoding, schema/semantic validation, and the application's next action. Every failure branch must produce an **observable outcome**, retain enough technical context, leak no sensitive information, and avoid infinite automatic retries.

This lesson belongs to the **Client Testing** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: designing reliable Java HTTP clients for service integration, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pools, observability, and simulating abnormal networks. The lesson focuses strictly on three boundary groups — **error statuses, empty bodies, and undecodable bodies** — using JDK `HttpClient`, Spring `RestClient`, `WebClient`, and HTTP test servers.

After this lesson, you can:

1. Design test oracles distinguishing **HTTP failure**, **valid no-content**, **unexpected empty content**, **decode failure**, and **transport failure**.
2. Verify statuses **400/401/403/404/409/422/429/500/502/503/504**, including `Retry-After` and error bodies.
3. Distinguish **200 with zero bytes**, **JSON null**, **empty JSON object**, **empty JSON array**, **204**, **205**, **304**, and **HEAD** responses.
4. Build fixtures for malformed JSON, unsupported `Content-Type`, wrong charsets, truncated bodies, corrupt gzip, and schema mismatches.
5. Write JUnit 5 + `MockWebServer` tests observing **actual requests**, statuses, bodies, cause chains, and attempt counts.
6. Verify error-handling differences among **JDK HttpClient**, **Spring RestClient**, and **Spring WebClient**.
7. Ensure response bodies and connection resources are released even when decoding or mapping throws exceptions.
8. Test cancellation, timeouts, retry safety, size caps, and prevention of credential/error payload leaks.

> **Assumptions:** Java 17+; examples use JUnit Jupiter 5, OkHttp MockWebServer 4.x, and Jackson databind 2.x. Spring examples use Spring Framework 6.x (`RestClient` from Spring 6.1), `WebClient`/Reactor Netty, and Reactor Test where applicable. Domain/API paths, records, and error codes are **illustrative assumptions**, not mandatory HTTP syntax. Tests run on loopback with fake credentials; production requires dedicated TLS/hostname verification and credential management. STEP 6 Content QA is not executed during lesson authoring.

## 1. Defining Exactly What Is Being Tested

### 1.1. An HTTP Exchange Has Multiple Outcome Layers

~~~mermaid
flowchart TD
    A["Build request"] --> B{"Sent and received HTTP response?"}
    B -->|No| C["Transport failure: DNS/TLS/connect/timeout/cancel"]
    B -->|Yes| D["Read actual HTTP status + headers"]
    D --> E{"Status accepted by contract?"}
    E -->|No| F["HTTP error mapping + bounded error body"]
    E -->|Yes| G{"Is response valid no-content?"}
    G -->|Yes| H["No-content success or cached handling"]
    G -->|No| I["Read full body with cap"]
    I --> J{"Does body have valid bytes?"}
    J -->|No| K["Unexpected empty/truncated body"]
    J -->|Yes| L["Content-Type, charset, JSON decode"]
    L --> M{"Schema/semantics match contract?"}
    M -->|No| N["Decode/contract failure"]
    M -->|Yes| O["Typed success result"]
~~~

This is test logic, not a claim that "every API must return JSON." For binary endpoints, file downloads, NDJSON, SSE, or HTTP HEAD, the "decoding" step and success conditions take different shapes.

### 1.2. Four Independent Observation Axes

| Axis | Examples | What tests must assert |
| --- | --- | --- |
| **Protocol status** | 200, 204, 404, 429, 503 | Actual status, never confused with a body code. |
| **Body presence/completeness** | zero bytes, JSON null, EOF, truncation | Exact conditions where data may be present or absent. |
| **Representation/decode** | `application/json`, malformed JSON, invalid schema | Content type, decoder outcome, exception cause. |
| **Operational behavior** | retry, cancellation, resource release | Attempts, delay/deadline, no token leak, cleanup. |

An HTTP 200 with syntactically valid JSON missing field **orderId** can be a **contract failure**, not success. An HTTP 503 carrying valid error JSON is still an **HTTP failure**, and must not be decoded into a success DTO.

### 1.3. Stable Outcome Classification

| Application outcome | When used | Must not be confused with |
| --- | --- | --- |
| **SUCCESS_WITH_BODY** | Expected success status and valid DTO. | Do not infer from 2xx alone. |
| **SUCCESS_NO_CONTENT** | Endpoint contract allows no representation. | Not equivalent to 200 losing its body. |
| **HTTP_ERROR** | Received an HTTP response with an error status per contract. | Not a DNS timeout. |
| **UNEXPECTED_EMPTY_BODY** | Status/operation requires a body yet none arrived. | Never silently return an empty DTO/null. |
| **DECODE_ERROR** | Body present yet parse/media/schema invalid. | Never convert into HTTP 404. |
| **TRANSPORT_ERROR** | Failed to complete HTTP exchange due to network/timeout/cancel. | Never fabricate an upstream HTTP 500. |

In code, you can use typed results, sealed hierarchies, or exceptions; what matters is **not losing the category, HTTP status, cause, and retry disposition**.

### 1.4. Expectations Must Be Set Per Endpoint

Assume the application contract is:

~~~text
GET    /v1/orders/{id}       -> 200 JSON Order; 404 JSON error
DELETE /v1/orders/{id}       -> 204 No Content on successful delete
POST   /v1/orders            -> 201 JSON Order; 409 JSON conflict
HEAD   /v1/orders/{id}       -> 200/404 with no response body
GET    /v1/orders/stream     -> 200 NDJSON (possibly multiple records)
~~~

Do not apply one blanket rule **"every 2xx must have JSON"** across all endpoints. For **GET /v1/orders/{id}**, 200 with zero bytes is an error; for **DELETE** contracted to return 204, zero bytes is normal. Tests must reflect each endpoint's specific contract, even for statuses in the same class.

## 2. Error Statuses: Check Before Decoding the Success Body

### 2.1. Do Not Let the JSON Decoder Decide the Status

A provider may return:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404
}
~~~

If the client always invokes the **Order.class decoder** before inspecting status, the error can turn into a Jackson mismatch, leaving the application unaware that the resource does not exist. Proper flow:

1. Receive actual HTTP status and headers.
2. Check whether the status belongs to the **success set permitted by that endpoint**.
3. For non-success, read a **bounded error body**, using a separate error decoder when provided by the contract.
4. Construct a clearly typed error preserving status, safe vendor code, and request ID if present.
5. Do not run the success DTO decoder on HTML/problem-JSON errors.

### 2.2. Status and Error Payload Are Two Distinct Facts

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/json

{"code":"WAREHOUSE_UNAVAILABLE","message":"Temporarily busy"}
~~~

**503** is an HTTP fact. **WAREHOUSE_UNAVAILABLE** is a provider-contract code that can aid mapping. If the body is absent or unparseable, the client must still preserve **503**. If the body claims **status=200** while actual HTTP is 503, that is a mismatch worth diagnosing.

### 2.3. Matrix of Statuses to Cover

| Status | Example expected result | What to avoid |
| --- | --- | --- |
| **400** | Request/validation problem per contract. | Infinite retries with the same unchanged payload. |
| **401** | Authentication failure; may do bounded token refresh on matching challenge. | Turning into 404 or refreshing on every 401. |
| **403** | Authorization failure; check permissions/scope. | Retrying with the same credential or exposing permission internals. |
| **404** | Resource not found when defined by contract. | Defaulting 404 across all APIs to an empty `List`. |
| **409** | State/version conflict; preserve provider code. | Marking the upstream as down. |
| **412** | `If-Match`/ETag precondition failed. | Retrying the exact conflicting update unchanged. |
| **422** | Semantically invalid request/business rejection. | Assuming every 422 is a caller bug. |
| **429** | Rate limited; honor `Retry-After` when present. | Stopping as "no more data", retry storms. |
| **500** | Provider internal error. | Hiding status behind a parser failure. |
| **502** | Bad gateway, often HTML or empty body. | Trying to parse HTML into a success DTO. |
| **503** | Unavailable; possibly `Retry-After`. | Retrying POST and causing duplicate side effects. |
| **504** | Gateway timeout; side effects unknown. | Concluding upstream did not execute the operation. |

**Do not automatically retry every 5xx or 429.** Tests must assert both status classification and **attempt counts** per method/idempotency/retry budget.

### 2.4. Error Bodies Can Be Empty

~~~http
HTTP/1.1 503 Service Unavailable
Content-Length: 0
Retry-After: 2
~~~

The client still has the status and `Retry-After`; an empty body merely omits vendor detail codes. Expectations:

- Application error is **UPSTREAM_UNAVAILABLE**, not a Jackson EOF that loses the status.
- Diagnostic metadata contains **httpStatus=503**.
- Never log a raw empty body as "unexpected success."
- If policy permits, retry based on status/header and idempotency without requiring a JSON error code.

### 2.5. HTTP Status Is Not a Business Error Envelope

Some providers return 200 with:

~~~json
{"success":false,"error":{"code":"LIMIT_EXCEEDED"}}
~~~

Map this 200 into a business failure **only if the endpoint contract defines an error envelope**. Do not assume any JSON containing an **error** field is an error: responses might carry warnings or partial-success metadata.

### 2.6. Redirects Differ from Error HTTP Statuses

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

An auto-following client may end up with **200 HTML login page**. Tests must check **final URI, Content-Type, authentication state**, and redirect policy; never treat 200 HTML as valid Order data. For sensitive integration HTTP clients, disable automatic redirects or validate every hop, never copying tokens/cookies to another origin.

## 3. Empty Bodies: Distinguish at Least Six States

### 3.1. Zero Bytes Is Not JSON `null`

Response bodies:

~~~text
Case A: zero bytes      -> no characters at all.
Case B: "null"          -> JSON value null (4 ASCII bytes).
Case C: "{}"            -> empty JSON object.
Case D: "[]"            -> empty JSON array.
Case E: "   "           -> whitespace only.
Case F: "\"\""          -> empty JSON string, a JSON literal.
~~~

These cases **are not equivalent**. A list-returning API may allow **[]**, while forbidding zero bytes. A GET resource endpoint may use **404** to signal resource absence; JSON `null` on 200 may violate the contract. A whitespace-only body might be valid in certain formats/semantics, yet when an endpoint demands a JSON value, Jackson may return nothing and the client must classify it explicitly.

### 3.2. 204 No Content

**204** reports request success with no response content. An API may use it for DELETE/PUT/PATCH needing no representation. Tests should verify:

- Actual status **204**.
- No JSON body is required.
- Do not deserialize **Order.class** from zero bytes.
- Do not treat no-content as a failed decode.
- Do not assume the resource has been deleted across all replicas unless the provider contract guarantees read-after-write consistency.

### 3.3. 205 Reset Content

**205** instructs user agents to reset the document view per HTTP semantics, and **the server must not generate content in the response**. You cannot blindly turn 205 into 200 JSON success. If the API does not use 205 per contract, report an unexpected status instead of silently accepting all 2xx.

### 3.4. 304 Not Modified

**304** occurs on conditional requests with cache validators such as `If-None-Match`/`If-Modified-Since`; it **contains no response body** per HTTP semantics. A compliant HTTP cache can serve the previously stored representation. A plain non-caching JSON client receiving an unexpected 304 must not treat it as an empty resource or a new success object.

~~~http
GET /v1/catalog/sku-7 HTTP/1.1
If-None-Match: "rev-2"

HTTP/1.1 304 Not Modified
ETag: "rev-2"
~~~

Tests must verify the **cache hit/revalidation** path or report an unexpected 304 per client contract. Never treat 304 like 200 and parse zero bytes into an empty map.

### 3.5. HEAD Has No-Content Semantics

**HEAD** requests the same metadata as GET, yet the response **carries no content**, even when the server returns a **Content-Length** describing the equivalent GET payload. HEAD tests must not expect `Content-Length>0` to be followed by matching body bytes. If an entity is needed, use GET and test GET's decoder.

### 3.6. 200 OK Without a Body

For **GET /v1/orders/{id}** promising Order JSON on 200, a zero-byte body is **UPSTREAM_EMPTY_BODY** or **PROTOCOL_ERROR**. Never silently return `Optional.empty()`, misleading the application into thinking the order does not exist, because that is valid only if the contract explicitly defines 200-empty as absence.

For **GET /v1/search** promising **[]** on zero results, zero bytes is likewise an error. For an endpoint documented to permit 200 with no content, that can be accepted, yet it requires its own dedicated test oracle.

### 3.7. `Content-Length` Is Not Always Sufficient Proof

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

0

~~~

A response can validly terminate with zero-length chunks and no `Content-Length`. HTTP/2 uses framing different from HTTP/1.1 chunked transfer. In tests, assert the **actual bytes received by the decoder**, status/headers, and complete EOF, rather than relying solely on the `Content-Length` header.

### 3.8. No Body Differs from an Incomplete Body

If the server declares `Content-Length: 1000` yet closes the connection after 10 bytes, that can be a **truncated entity/transport read error**, not a valid empty body. With an improperly terminated chunked response, the client may throw `IOException`, premature close, or a decoder error depending on transport and body handler. Tests must accept the **exact failure category defined by the client contract**, rather than forcing every truncation into a Jackson EOF.

## 4. Undecodable Bodies: Causes to Separate

### 4.1. Syntactically Invalid JSON

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord-17","totalCents":
~~~

The HTTP status can be 200 while the JSON is missing its ending, missing braces, or has misplaced commas. Jackson usually throws `JsonProcessingException` or a subtype; the application should map it to **UPSTREAM_DECODE_ERROR**, preserving `actualHttpStatus=200`, `Content-Type`, and safe cause class. Never turn it into a 400 caller error.

### 4.2. Syntactically Valid JSON Violating Schema

~~~json
{
  "id": null,
  "totalCents": "not-an-integer"
}
~~~

Jackson may fail mapping a DTO due to a type mismatch. Or Jackson may populate a record with **id=null** without throwing an exception (depending on configuration), yet business validation must reject it if `id` is mandatory. **Decode success** at the parser layer does not automatically mean contract success.

### 4.3. Wrong Top-Level Shape

The API expects a JSON object:

~~~json
{"id":"ord-17","totalCents":1500}
~~~

Yet the server returns:

~~~json
[{"id":"ord-17","totalCents":1500}]
~~~

This can be a schema mismatch even when the body is valid JSON. Tests must assert the top-level object/array per contract. Never silently pull the first array element to "fix" the upstream payload unless the adapter has an official migration rule.

### 4.4. Unsupported `Content-Type`

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<html>Session expired</html>
~~~

HTTP 200 does not turn HTML into JSON. If the endpoint requires **application/json**, verify the media type before or alongside the decoder contract; the failure should be **UNEXPECTED_CONTENT_TYPE** or **UPSTREAM_PROTOCOL_ERROR**, not a business `OrderNotFound`.

A vendor might return **application/problem+json** on error statuses or **application/vnd.vendor+json** per contract. Do not reject vendor-specific JSON media types when permitted by contract; equally, do not arbitrarily accept all **text/** types.

### 4.5. Charset and Invalid Bytes

For modern JSON exchange over HTTP, handle encoding per the JSON standard and provider contract; **UTF-8 is the standard encoding for interoperable JSON**, and Jackson's default byte parser handles supported JSON encodings. Test:

- Invalid UTF-8 byte sequences.
- BOM and encodings if the provider actually uses them.
- `Content-Type charset=...` mismatching reality.
- Abnormal Unicode surrogates or text cut mid-multibyte sequence.
- Never use **`new String(bytes)`** with the default platform charset and assume it is always valid JSON.

**Do not conclude "charset=iso-8859-1 means all JSON must decode as ISO-8859-1"**: the JSON media type has its own encoding rules; if a provider violates them, record a contract violation or a tested adapter exception.

### 4.6. Un-decompressable Compressed Entities

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Content-Type: application/json

[gzip bytes with bad checksum or truncated]
~~~

Errors may arise at the **decompression/transport layer before the JSON parser**. Distinguish:

- Cannot decompress gzip/deflate.
- Decompressed cleanly yet JSON is malformed.
- Zip bomb: tiny compressed body, massive decompressed body.
- Transport auto-decompresses while code tries to decompress a second time.

Test against the **real transport**: JDK `HttpClient`, Reactor Netty, and Apache/OkHttp have different compression behaviors depending on configuration, headers, and versions. Never mock a deserialize method alone and claim gzip over HTTP was verified.

### 4.7. Premature EOF and `Content-Length` Mismatch

If the body is truncated at the framing layer, the HTTP library may throw `IOException` before returning a body. If the server sends complete framing yet the JSON content itself is missing closing braces, HTTP reading succeeds while Jackson fails. The two cases require separate tests:

~~~text
Case A — network truncation:
  Declared length=200, transmitted=20, socket closed.
  Expected: transport/body read failure.

Case B — complete HTTP entity, malformed JSON:
  Declared length=20, transmitted=20, valid framing.
  Expected: JSON decode failure.
~~~

Avoid collapsing both into **EmptyBodyException** because root causes and retry diagnostics differ.

### 4.8. Oversized Payloads

A response of hundreds of MB can be syntactically valid JSON yet **violate the contract**. Tests should check:

- Max bytes when reading response or error bodies.
- Max decompressed bytes.
- Max JSON nesting depth, string length, and number length.
- Max records / array length on paginated endpoints.
- Max total time for body consumption.

Do not rely solely on the `Content-Length` header; streaming/chunked HTTP or compression can omit it or make it differ from decoded bytes.

### 4.9. Unknown JSON Fields and Backward Compatibility

A provider adds a new field:

~~~json
{
  "id":"ord-17",
  "totalCents":1500,
  "loyaltyTier":"gold"
}
~~~

Some APIs allow ignoring unknown fields to preserve compatibility; some require strict schema enforcement. **`ObjectMapper` configuration and contract tests must agree.** Do not mechanically treat every unknown field as a decode error; equally, do not disable validation of required fields just to silence version errors.

## 5. Test Oracle: Write the Contract Matrix Before Writing Code

### 5.1. An Example Contract

~~~text
GET /v1/orders/{id}
200 -> application/json, non-null Order object, id required, totalCents>=0
404 -> application/problem+json or empty body per API, mapped OrderNotFound
401/403 -> auth/authorization failure
429 -> rate limited, Retry-After optional
503 -> upstream unavailable, body may be empty/malformed
Else -> explicit unexpected status, no success

DELETE /v1/orders/{id}
204 -> no-content success
404 -> mapped OrderNotFound if contract requires
Else -> explicit status mapping
~~~

**The set of allowed statuses belongs to each operation.** The same 204 on DELETE can be valid; 204 on GET Order when the contract promises 200 JSON must be treated as abnormal. Do not rely solely on the 2xx status family.

### 5.2. Three-Axis Matrix

| Actual status | Body | Expectation for GET Order |
| --- | --- | --- |
| 200 | Schema-valid Order JSON | Success with Order. |
| 200 | Zero bytes | Unexpected empty body. |
| 200 | Whitespace-only | Unexpected empty/missing JSON value. |
| 200 | JSON **null** | Unexpected null representation. |
| 200 | JSON **{}** | Validation failure if id/total required. |
| 200 | JSON **[]** | Wrong top-level JSON type. |
| 200 | Malformed JSON | Decode error, retain status 200. |
| 200 | HTML login | Unsupported media/protocol error. |
| 204 | No body | Unexpected status if GET contract allows only 200/404. |
| 404 | Problem JSON | Mapped `OrderNotFound`, do not parse Order DTO. |
| 404 | Zero bytes | `OrderNotFound` based on status if contract allows. |
| 429 | JSON or zero bytes | `RateLimited` with retry hints/budget. |
| 503 | HTML/zero/malformed JSON | `UpstreamUnavailable`, retain 503 and parse diagnostics. |
| 304 | No body | Not an Order; cache revalidation if supported. |

### 5.3. Tests Have Two Responsibilities

1. **Behavioral correctness:** classification, status, DTO validation, error metadata.
2. **Resource correctness:** body consumed/released, no lingering socket/pool leases; bounded attempts; no token leaks on failure; no out-of-origin requests on abnormal redirects.

A test asserting only **throws(Exception.class)** fails to tell whether the code threw the right error or the test environment broke. Assert **error type and fields**, while inspecting recorded requests.

### 5.4. Distinguishing Parser-Layer Tests from Socket Tests

**Unit test**:

~~~java
assertThrows(JsonProcessingException.class, () ->
        mapper.readTree("{\"id\":"));
~~~

This test proves Jackson rejects syntactically invalid JSON, **not that the HTTP client preserves status 200, closes streams, or avoids retrying**. To verify integrated behavior, a fake server must emit a real response over a socket and the real client must read and decode it.

### 5.5. Never Use Long Sleeps to Wait for Requests

With MockWebServer, use **takeRequest(timeout, TimeUnit)**, scripted responses, and appropriate events/latches. With Reactor, use `StepVerifier` timeout or virtual time only for scheduler-controlled logic; virtual time does not accelerate real HTTP sockets, DNS, TCP, or server sleeps.

## 6. JDK HttpClient: Separating HTTP Status from Success Decoder

JDK `HttpClient` **does not throw automatically on 404/503** due to status alone; when calling **send**, the application receives an `HttpResponse` and must check its status. This differs from certain Spring **retrieve()** usages that apply default error status handlers.

### 6.1. Minimal Error Model for the Tests

~~~java
public class UpstreamHttpException extends RuntimeException {
    private final int status;

    public UpstreamHttpException(int status) {
        super("Unexpected upstream HTTP status " + status);
        this.status = status;
    }

    public int status() { return status; }
}

public class UpstreamResponseException extends RuntimeException {
    private final int status;
    private final String kind;

    public UpstreamResponseException(
            int status, String kind, Throwable cause) {
        super("Invalid upstream response: " + kind, cause);
        this.status = status;
        this.kind = kind;
    }

    public int status() { return status; }
    public String kind() { return kind; }
}
~~~

This is a **minimal classification example**, not a mandatory production hierarchy. Each `public` class should reside in its own `.java` file. Production code may use sealed interfaces, error codes, `RetryAfter`, correlation ID, operation ID, and safe messages per exception policy.

### 6.2. Success DTO Requires Validation

~~~java
public record OrderDto(String id, Long totalCents) {
    public void validate() {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing order id");
        }
        if (totalCents == null || totalCents < 0) {
            throw new IllegalArgumentException("Invalid totalCents");
        }
    }
}
~~~

Using **Long** instead of **long** distinguishes missing/null from numeric zero in this example. Jackson can map a missing field to null; validation catches it before domain processing.

### 6.3. Bounded Reader: Never Allocate Unbounded Bodies

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedRead {
    private BoundedRead() {}

    public static byte[] bytes(InputStream input, int maxBytes)
            throws IOException {
        if (maxBytes < 1) {
            throw new IllegalArgumentException("maxBytes must be > 0");
        }
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(Math.min(maxBytes, 8192));
        byte[] buffer = new byte[4096];
        int count;
        int total = 0;
        while ((count = input.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("HTTP body exceeds limit");
            }
            out.write(buffer, 0, count);
            total += count;
        }
        return out.toByteArray();
    }
}
~~~

This reader bounds **bytes loaded into memory**, yet you still need a timeout/watchdog for the **total duration spent reading the InputStream**. Do not assume **`HttpRequest.timeout`** strictly covers the entire body read when using **`BodyHandlers.ofInputStream()`**: `send` can complete as soon as it returns the stream, with body consumption happening afterward.

### 6.4. Classifier Exclusively for GET 200 JSON

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class OrderLookupClient {
    private static final int MAX_SUCCESS = 256 * 1024;
    private static final int MAX_ERROR = 16 * 1024;
    private final HttpClient http;
    private final ObjectMapper json;

    public OrderLookupClient(HttpClient http, ObjectMapper json) {
        this.http = http;
        this.json = json;
    }

    public OrderDto get(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        int status = response.statusCode();
        try (InputStream body = response.body()) {
            if (status != 200) {
                // Even if error body is empty, preserve actual HTTP status.
                // Can parse bounded error payload separately.
                try {
                    BoundedRead.bytes(body, MAX_ERROR);
                } catch (IOException diagnosticReadError) {
                    // Do not replace status with JSON error;
                    // diagnosticReadError may go to a safe logger.
                }
                throw new UpstreamHttpException(status);
            }

            String mediaType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!mediaType.toLowerCase(Locale.ROOT)
                    .matches("^application/json(?:\\s*;.*)?$")) {
                throw new UpstreamResponseException(
                        status, "UNEXPECTED_CONTENT_TYPE", null);
            }

            byte[] bytes;
            try {
                bytes = BoundedRead.bytes(body, MAX_SUCCESS);
            } catch (IOException ex) {
                throw new UpstreamResponseException(
                        status, "BODY_READ_FAILED", ex);
            }
            if (bytes.length == 0 || isWhitespace(bytes)) {
                throw new UpstreamResponseException(
                        status, "UNEXPECTED_EMPTY_BODY", null);
            }
            try {
                OrderDto order = json.readValue(bytes, OrderDto.class);
                if (order == null) {
                    throw new IllegalArgumentException(
                            "JSON null is not an Order");
                }
                order.validate();
                return order;
            } catch (Exception ex) {
                throw new UpstreamResponseException(
                        status, "JSON_OR_SCHEMA_INVALID", ex);
            }
        }
    }

    private static boolean isWhitespace(byte[] bytes) {
        for (byte value : bytes) {
            // Demo contract: treats only ASCII whitespace as empty.
            if (value != ' ' && value != '\t'
                    && value != '\n' && value != '\r') {
                return false;
            }
        }
        return true;
    }
}
~~~

**Note:** Checking ASCII whitespace here is a protective step per the illustrative contract, not a replacement for a full JSON parser. Using tab, newline, and carriage return character literals per Java syntax distinguishes zero bytes/whitespace-only from valid JSON values.

This code deliberately **does not auto-retry**, **does not treat 204 as success** for GET Order, and **does not rely on Jackson exceptions to detect HTTP 404**. For real APIs, add auth, URL allowlist, `RetryAfter`, and bounded error code mapping. A `Content-Type` regex is used for illustration; production code can parse media types with a proper library and accept vendor JSON media types per contract.

### 6.5. Reading Error Bodies Must Preserve Status Even When Decoding Fails

The snippet does not parse error JSON; it only performs a bounded read and throws **UpstreamHttpException(status)**. When vendor details are needed:

~~~text
Actual status = 422
Content-Type = application/problem+json
Body decode = malformed
Outcome = HTTP_ERROR(status=422) + diagnostic(DECODE_ERROR)
~~~

Do not replace **HTTP_ERROR(422)** with **DECODE_ERROR(status absent)**. A body parse failure is retained as diagnostic cause/metadata once the response status is known. Only if the connection drops before the status line is it a transport failure.

## 7. JUnit 5 + MockWebServer: Testing Error Statuses, Empty Bodies, and Broken JSON

**MockWebServer** opens a real loopback HTTP server, receives requests from JDK `HttpClient`, and returns scripted responses in the test. It is valuable for proving that the client observes **actual status/headers/body**, rather than testing only `ObjectMapper` or mocking `HttpResponse` with Java objects.

### 7.1. Preparing an Independent Test Fixture

Examples use **JUnit Jupiter 5**, **com.squareup.okhttp3:mockwebserver 4.x**, and **com.fasterxml.jackson.core:jackson-databind 2.x**. Illustrative source files should reside in the same test package or import the corresponding classes. Never hardcode ports.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpClient.Redirect;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderLookupClientTest {
    private MockWebServer server;
    private OrderLookupClient orders;

    @BeforeEach
    void start() throws Exception {
        server = new MockWebServer();
        server.start();
        HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(Redirect.NEVER)
                .build();
        orders = new OrderLookupClient(http, new ObjectMapper());
    }

    @AfterEach
    void stop() throws Exception {
        server.shutdown();
    }

    private URI orderUri() {
        return server.url("/v1/orders/ord-17").uri();
    }

    private void enqueue(int status, String contentType, String body) {
        server.enqueue(new MockResponse()
                .setResponseCode(status)
                .setHeader("Content-Type", contentType)
                .setBody(body));
    }

    @Test
    void valid200DecodesOrderAndSendsCorrectRequest()
            throws Exception {
        enqueue(200, "application/json",
                "{\"id\":\"ord-17\",\"totalCents\":1500}");
        OrderDto result = orders.get(orderUri());

        assertEquals("ord-17", result.id());
        assertEquals(1500L, result.totalCents());
        RecordedRequest recorded =
                server.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(recorded);
        assertEquals("GET", recorded.getMethod());
        assertEquals("/v1/orders/ord-17", recorded.getPath());
        assertEquals("application/json",
                recorded.getHeader("Accept"));
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void status404WithProblemBodyIsNotOrderDecodeError()
            throws Exception {
        enqueue(404, "application/problem+json",
                "{\"title\":\"Not found\",\"status\":404}");
        UpstreamHttpException error = assertThrows(
                UpstreamHttpException.class,
                () -> orders.get(orderUri()));

        assertEquals(404, error.status());
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void status503WithZeroLengthBodyRetainsActualStatus()
            throws Exception {
        enqueue(503, "application/json", "");
        UpstreamHttpException error = assertThrows(
                UpstreamHttpException.class,
                () -> orders.get(orderUri()));

        assertEquals(503, error.status());
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void response200WithNoBytesFailsExplicitly()
            throws Exception {
        enqueue(200, "application/json", "");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals(200, error.status());
        assertEquals("UNEXPECTED_EMPTY_BODY", error.kind());
    }

    @Test
    void jsonNullIsNotAValidOrder()
            throws Exception {
        enqueue(200, "application/json", "null");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals("JSON_OR_SCHEMA_INVALID", error.kind());
        assertNotNull(error.getCause());
    }

    @Test
    void malformedJsonProducesDecodeFailureWithStatus200()
            throws Exception {
        enqueue(200, "application/json",
                "{\"id\":\"ord-17\",\"totalCents\":");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals(200, error.status());
        assertEquals("JSON_OR_SCHEMA_INVALID", error.kind());
        assertNotNull(error.getCause());
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void htmlBodyIsRejectedBeforeJsonDecode()
            throws Exception {
        enqueue(200, "text/html", "<html>login</html>");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals(200, error.status());
        assertEquals("UNEXPECTED_CONTENT_TYPE", error.kind());
    }

    @Test
    void missingRequiredFieldIsSchemaFailure()
            throws Exception {
        enqueue(200, "application/json",
                "{\"totalCents\":1500}");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals("JSON_OR_SCHEMA_INVALID", error.kind());
    }
}
~~~

### 7.2. What Has Been Proven?

- **404** and **503** are classified by HTTP status, independent of whether the error body is parseable.
- **200 zero bytes** differs from **200 null**, and from malformed JSON.
- **200 HTML** is rejected before attempting to deserialize into `OrderDto`.
- A **valid 200** must be decoded, validated, and hold expected field values.
- **`RecordedRequest`** verifies path, method, `Accept` header, and request count; the code does not perform unintended retries.

### 7.3. Do Not Mistake Fake Tests for Complete Production Behavior

The example uses plaintext HTTP on loopback; **never disable TLS/hostname validation in production**. A production JDK client needs authentication and an outbound allowlist. **BoundedRead** and `request.timeout` are present in the sample, yet a hard end-to-end deadline for body streams still requires a watchdog/transport policy; the fixture above does not prove that.

### 7.4. Testing 204: Valid for DELETE, Wrong for GET Order

~~~java
@Test
void getOrder204IsUnexpectedStatusForThisEndpoint()
        throws Exception {
    server.enqueue(new MockResponse().setResponseCode(204));
    UpstreamHttpException error = assertThrows(
            UpstreamHttpException.class,
            () -> orders.get(orderUri()));
    assertEquals(204, error.status());
}
~~~

This is not a claim that **204 is always an error**. It is only an error **for a GET Order contract requiring 200 JSON on success**. The next test confirms DELETE accepts 204.

## 8. Testing No-Content by Method and Status

### 8.1. DELETE 204: Success Without JSON

Direct HTTP test example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class NoContentStatusTest {
    @Test
    void delete204IsNoContentSuccess() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(204));

            HttpRequest request = HttpRequest.newBuilder(
                            server.url("/v1/orders/ord-17").uri())
                    .DELETE()
                    .build();
            HttpResponse<byte[]> response =
                    HttpClient.newHttpClient().send(
                            request,
                            HttpResponse.BodyHandlers.ofByteArray());

            assertEquals(204, response.statusCode());
            assertEquals(0, response.body().length);
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**BodyHandlers.ofByteArray()** is used here because the test server emits zero controlled bytes. Do not use it by default for unbounded responses if the production contract permits large data.

**Library compatibility:** The example uses explicit **server.start()** and **server.shutdown()** lifecycles without depending on how different MockWebServer versions expose `Closeable`/`AutoCloseable`. For large test suites, move them into `@BeforeEach`/`@AfterEach` to ensure cleanup even if assertions fail.

### 8.2. HEAD: No Body Even When `Content-Length` Is Large

~~~text
HEAD /v1/orders/ord-17
HTTP 200 OK
Content-Type: application/json
Content-Length: 123
[no message content]
~~~

Client tests should assert status/headers, not 123 body bytes. If a fake server illegally emits content bytes in a HEAD response, the client may ignore them or behave differently per transport; that is a **server protocol violation**, not a basis for testing JSON body decoding.

### 8.3. 304 Must Not Be Treated as an Empty Order

~~~text
GET /v1/catalog/sku-7
If-None-Match: "rev-2"

304 Not Modified
ETag: "rev-2"
[no body]
~~~

Cache-enabled client test: if an appropriate cached representation exists, use it per cache semantics. No-cache client test: an unexpected 304 outside the contract must be explicitly classified, never constructing an empty `OrderDto` or silently returning `null` as success.

### 8.4. JSON Empty Array Can Be Success

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

For `GET /v1/orders?status=open` promising an array, this can be a **valid empty list**. For `GET /v1/orders/{id}` promising an object, **[]** is a schema error. Tests must use the right DTO/generic type (e.g., **List<OrderDto>** vs. **OrderDto**) and validate collection limits.

### 8.5. Whitespace-Only vs. Empty String

If the body is zero bytes or contains only ASCII whitespace, an endpoint expecting a JSON value should report an unexpected empty body. If the body is **""** (two quotes in JSON syntax), that is a **valid JSON string yet wrong schema** for an Order object. Do not lump both into "the same empty body" as that hinders diagnostics.

## 9. Spring `RestClient`: Testing Both Default Status Handlers and Explicit Exchange

**RestClient** is the blocking HTTP client introduced in Spring Framework 6.1. Using **retrieve()** typically applies status handlers for 4xx/5xx; using **exchange()** grants direct response access for explicit status/body checking. The two paths require separate tests so default behaviors are never conflated.

### 9.1. With `retrieve`, 4xx/5xx Errors Are Typically Mapped to Exceptions

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

OrderDto order = client.get()
        .uri("/v1/orders/{id}", "ord-17")
        .retrieve()
        .body(OrderDto.class);
~~~

Under `RestClient`'s default behavior, 4xx/5xx errors are typically thrown as **RestClientResponseException** or a corresponding subtype when the body is read. Code that checks only for a null result fails to test 404 properly. Meanwhile, on an empty 200 body or 204, **body(...) may return null** instead of throwing the contract violation expected by the application. Add post-decode validation or custom mapping.

### 9.2. `RestClient.exchange` Example Controlling Status/Body Explicitly

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestOrderLookup {
    private final RestClient restClient;
    private final ObjectMapper mapper;

    public RestOrderLookup(
            RestClient restClient, ObjectMapper mapper) {
        this.restClient = restClient;
        this.mapper = mapper;
    }

    public OrderDto get(String orderId) {
        return restClient.get()
                .uri("/v1/orders/{id}", orderId)
                .accept(MediaType.APPLICATION_JSON)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    try (InputStream stream = response.getBody()) {
                        if (status != 200) {
                            // Do not parse error body into Order.
                            // Production: bounded error decoder here.
                            throw new UpstreamHttpException(status);
                        }
                        MediaType type =
                                response.getHeaders().getContentType();
                        if (type == null
                                || !MediaType.APPLICATION_JSON
                                        .isCompatibleWith(type)) {
                            throw new UpstreamResponseException(
                                    status, "UNEXPECTED_CONTENT_TYPE", null);
                        }
                        byte[] bytes;
                        try {
                            bytes = BoundedRead.bytes(
                                    stream, 256 * 1024);
                        } catch (IOException ex) {
                            throw new UpstreamResponseException(
                                    status, "BODY_READ_FAILED", ex);
                        }
                        if (bytes.length == 0) {
                            throw new UpstreamResponseException(
                                    status, "UNEXPECTED_EMPTY_BODY", null);
                        }
                        try {
                            OrderDto order = mapper.readValue(
                                    bytes, OrderDto.class);
                            if (order == null) {
                                throw new IllegalArgumentException(
                                        "JSON null not allowed");
                            }
                            order.validate();
                            return order;
                        } catch (Exception ex) {
                            throw new UpstreamResponseException(
                                    status, "JSON_OR_SCHEMA_INVALID", ex);
                        }
                    }
                });
    }
}
~~~

**`RestClient.exchange`** gives direct control over status/headers/body, and **does not apply `retrieve()` status handlers via the same mechanism**; therefore, the example **must check status manually**. Production code must classify 404/429/503 into application codes, bound error bodies too, and ensure error-body consumption/release when unread. Here, Spring manages/closes the response per the exchange lifecycle, while the code closes the stream in try-with-resources.

### 9.3. JUnit Test for `RestClient` with `MockWebServer`

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class RestClientStatusTest {
    @Test
    void exchangeKeeps404EvenWhenBodyCannotDecode()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(404)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{not-json"));

            RestClient restClient = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            RestOrderLookup lookup = new RestOrderLookup(
                    restClient, new ObjectMapper());

            UpstreamHttpException error = assertThrows(
                    UpstreamHttpException.class,
                    () -> lookup.get("ord-17"));
            assertEquals(404, error.status());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }

    @Test
    void response200WithoutBodyFailsSchemaContract()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody(""));

            RestClient restClient = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            RestOrderLookup lookup = new RestOrderLookup(
                    restClient, new ObjectMapper());

            UpstreamResponseException error = assertThrows(
                    UpstreamResponseException.class,
                    () -> lookup.get("ord-17"));
            assertEquals(200, error.status());
            assertEquals("UNEXPECTED_EMPTY_BODY", error.kind());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Attention:** `RestClient` may auto-select a request factory from the classpath; if you need to test Apache HttpClient 5, JDK `ClientHttpRequestFactory`, or `SimpleClientHttpRequestFactory` specifically, configure **`requestFactory()`** explicitly and run the same fixtures against that transport. A test on the `RestClient` abstraction alone does not prove every client factory handles connection pooling and read timeouts identically.

### 9.4. Testing Default `retrieve` Error Behavior Separately

~~~java
import org.springframework.web.client.RestClientResponseException;

server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Content-Type", "text/html")
        .setBody("<html>unavailable</html>"));

RestClientResponseException error = assertThrows(
        RestClientResponseException.class,
        () -> restClient.get()
                .uri("/v1/orders/ord-17")
                .retrieve()
                .body(OrderDto.class));
assertEquals(503, error.getStatusCode().value());
~~~

This snippet belongs **inside a fixture with `server`/`restClient` already initialized**. Use it to prove default `retrieve` does not map HTML into an `Order`. If the application uses a custom status handler, tests must assert the **actual `IntegrationException` produced by the handler**, rather than expecting the default exception.

### 9.5. `RestClient.toBodilessEntity` for 204

~~~java
ResponseEntity<Void> response = restClient.delete()
        .uri("/v1/orders/ord-17")
        .retrieve()
        .toBodilessEntity();

if (response.getStatusCode().value() != 204) {
    throw new UpstreamHttpException(
            response.getStatusCode().value());
}
~~~

This path fits a **DELETE contract accepting only 204**. If upstream returns 200 JSON when the client expects strictly 204, the code must report an unexpected status per policy rather than silently treating all 2xx as identical success.

## 10. Spring `WebClient`: `Mono.empty`, `bodyToMono`, and Error Signals

**WebClient** returns a reactive publisher. When a response has no content, **`bodyToMono(OrderDto.class)`** can complete **without emitting an item**, which is completely different from a `Mono` containing null (Reactor forbids emitting null) or a `Mono` emitting **onError**. This is a common bug source if a use case treats empty publishers as "order not found" universally.

### 10.1. Distinguishing Three Publisher Outcomes

~~~text
onNext(OrderDto) -> onComplete : typed data success
onComplete without onNext      : publisher empty completion
onError(IntegrationException)  : explicit failure
~~~

An **empty 200 body** from GET Order whose contract requires JSON should emit **onError(UPSTREAM_EMPTY_BODY)**. A **valid 204** for DELETE can complete a **`Mono<Void>`** emitting no value. A **404** should emit a typed error or `NOT_FOUND` outcome per API contract, never swallowed by a blanket **`onErrorResume(ex -> Mono.empty())`**.

### 10.2. `WebClient` Codec Memory Limits

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import java.time.Duration;

HttpClient reactorHttp = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(3));

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(c -> c.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(
                new ReactorClientHttpConnector(reactorHttp))
        .exchangeStrategies(strategies)
        .build();
~~~

**`maxInMemorySize`** bounds buffering in the applicable codecs; it **does not replace** HTTP header limits, decompressed-byte limits in all configurations, max JSON nesting, or hard end-to-end deadlines. Tests must run with the actual connector/codec setup used in production.

### 10.3. A Reactive Classifier for GET Order

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveOrderLookup {
    private final WebClient webClient;
    private final ObjectMapper json;

    public ReactiveOrderLookup(WebClient webClient, ObjectMapper json) {
        this.webClient = webClient;
        this.json = json;
    }

    public Mono<OrderDto> get(String orderId) {
        return webClient.get()
                .uri("/v1/orders/{id}", orderId)
                .accept(MediaType.APPLICATION_JSON)
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();

                    if (status != 200) {
                        // When error body need not be parsed,
                        // release to avoid holding connection resources.
                        return response.releaseBody()
                                .then(Mono.<OrderDto>error(
                                        new UpstreamHttpException(status)));
                    }

                    MediaType type = response.headers()
                            .contentType().orElse(null);
                    if (type == null
                            || !MediaType.APPLICATION_JSON
                                    .isCompatibleWith(type)) {
                        return response.releaseBody()
                                .then(Mono.<OrderDto>error(
                                        new UpstreamResponseException(
                                            status,
                                            "UNEXPECTED_CONTENT_TYPE",
                                            null)));
                    }

                    return response.bodyToMono(byte[].class)
                            .switchIfEmpty(Mono.error(
                                    new UpstreamResponseException(
                                        status,
                                        "UNEXPECTED_EMPTY_BODY", null)))
                            .flatMap(bytes -> {
                                if (bytes.length == 0) {
                                    return Mono.error(
                                            new UpstreamResponseException(
                                                status,
                                                "UNEXPECTED_EMPTY_BODY",
                                                null));
                                }
                                try {
                                    OrderDto order = json.readValue(
                                            bytes, OrderDto.class);
                                    if (order == null) {
                                        throw new IllegalArgumentException(
                                                "JSON null is not Order");
                                    }
                                    order.validate();
                                    return Mono.just(order);
                                } catch (Exception ex) {
                                    return Mono.error(
                                            new UpstreamResponseException(
                                                status,
                                                "JSON_OR_SCHEMA_INVALID",
                                                ex));
                                 }
                            });
                })
                .timeout(Duration.ofSeconds(5));
    }
}
~~~

**Why use `exchangeToMono`?** Because it lets you inspect status, `Content-Type`, and body, then emit an explicit outcome. Call **`releaseBody`** on branches that do not decode the body, while **`bodyToMono(byte[])`** consumes the body on the other branch. `WebClient` manages `DataBuffer`s per connector, yet if you manually call **`bodyToFlux(DataBuffer.class)`**, you must follow `DataBuffer` ownership/release rules rather than retaining or dropping them carelessly.

**Limitations of the sample:** `byte[]` is buffered by the codec, so its size is bounded by the configured **`maxInMemorySize`** (when enforced by that codec). Against untrusted upstreams, you also need timeout/streaming policies, content-encoding limits, JSON nesting constraints, and auth. The snippet classifies all non-200 responses as a generic `UpstreamHttpException` for testing; production should map 401, 404, 429, and 503 into distinct taxonomy types.

### 10.4. `StepVerifier` Testing Real HTTP Responses

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class ReactiveOrderLookupTest {
    private MockWebServer server;
    private ReactiveOrderLookup lookup;

    @BeforeEach
    void start() throws Exception {
        server = new MockWebServer();
        server.start();
        WebClient client = WebClient.builder()
                .baseUrl(server.url("/").toString())
                .build();
        lookup = new ReactiveOrderLookup(
                client, new ObjectMapper());
    }

    @AfterEach
    void stop() throws Exception {
        server.shutdown();
    }

    @Test
    void http404ProducesTypedErrorNotMonoEmpty() {
        server.enqueue(new MockResponse()
                .setResponseCode(404)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"error\":\"not found\"}"));

        StepVerifier.create(lookup.get("ord-17"))
                .expectErrorSatisfies(ex -> {
                    assertInstanceOf(
                            UpstreamHttpException.class, ex);
                    assertEquals(404,
                            ((UpstreamHttpException) ex).status());
                })
                .verify(Duration.ofSeconds(5));
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void http200EmptyMustBeErrorNotSilentCompletion() {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody(""));

        StepVerifier.create(lookup.get("ord-17"))
                .expectErrorSatisfies(ex -> {
                    assertInstanceOf(
                            UpstreamResponseException.class, ex);
                    assertEquals("UNEXPECTED_EMPTY_BODY",
                            ((UpstreamResponseException) ex).kind());
                })
                .verify(Duration.ofSeconds(5));
    }

    @Test
    void malformedJsonMustNotBecomeOrder() {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"id\":"));

        StepVerifier.create(lookup.get("ord-17"))
                .expectErrorSatisfies(ex -> {
                    assertInstanceOf(
                            UpstreamResponseException.class, ex);
                    UpstreamResponseException error =
                            (UpstreamResponseException) ex;
                    assertEquals(200, error.status());
                    assertEquals("JSON_OR_SCHEMA_INVALID", error.kind());
                })
                .verify(Duration.ofSeconds(5));
    }
}
~~~

**`StepVerifier`** verifies `onNext`/`onError`/`onComplete` on the publisher; **`verify(Duration)`** prevents tests from hanging forever if a response stalls. Use `MockWebServer` with the nonblocking connector to confirm real HTTP behavior. These tests do not exercise the entire pool/timeout policy if the fixture lacks abnormal network scenarios.

### 10.5. Never Swallow All Errors with `onErrorResume`

~~~java
// Anti-pattern if 401/500/decoder errors are all treated as not found:
return lookup.get("ord-17")
        .onErrorResume(ex -> Mono.empty());
~~~

It erases failure information and lets a job record "order does not exist" even when the upstream is returning 503. Convert 404 to `Optional.empty` or `Mono.empty` only when **the business contract wants it**, and the predicate verifies the **exact error type/status**:

~~~java
return lookup.get("ord-17")
        .onErrorResume(UpstreamHttpException.class, error -> {
            if (error.status() == 404) {
                return Mono.empty(); // Only when business permits.
            }
            return Mono.error(error);
        });
~~~

### 10.6. DELETE 204 with `WebClient` Is a Valid `Mono<Void>`

~~~java
Mono<Void> delete = webClient.delete()
        .uri("/v1/orders/{id}", "ord-17")
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            if (status == 204) {
                return response.releaseBody(); // completes empty
            }
            return response.releaseBody()
                    .then(Mono.error(
                            new UpstreamHttpException(status)));
        });
~~~

Here, **`Mono<Void>` completing without emitting an item is success**, because the endpoint contract requires 204. For GET Order requiring 200 JSON, `Mono.empty` is turned into an exception. The same reactive signal carries different meanings depending on the **API contract**, so never attach global semantics to it.

### 10.7. Decoder Errors vs. Reactor Netty Transport Errors

Do not map every **`WebClientRequestException`** to a JSON decode error; its causes can be DNS, TLS, pool acquire, connect timeout, or connection reset. Conversely, **`DecodingException`**/Jackson exceptions and **`DataBufferLimitException`** represent response-body or codec contract failures. If exceptions are wrapped, test the cause chain via an application-defined classifier instead of depending on a single library subclass across connector versions.

## 11. Jackson and Schema Validation: Successful JSON Parsing Can Still Be Wrong

### 11.1. Three Validation Layers

| Layer | Example | Error outcome to return |
| --- | --- | --- |
| **JSON syntax** | Missing brace, invalid token. | `JSON_SYNTAX_ERROR`. |
| **Schema mapping** | `totalCents` is an object, endpoint expects `Long`. | `JSON_TYPE_MISMATCH`. |
| **Business/contract constraints** | null `id`, negative `totalCents`. | `UPSTREAM_SCHEMA_INVALID` / `CONTRACT_VIOLATION`. |

When the API returns HTTP 200, preserve status 200 in all of these cases so you know the provider returned **protocol success** yet an invalid representation.

### 11.2. Why Can a Default DTO Accept Missing Fields?

~~~java
public record OrderDto(String id, Long totalCents) {}
~~~

Under certain Jackson configurations, the payload:

~~~json
{"id":"ord-17"}
~~~

can map to `OrderDto(id="ord-17", totalCents=null)` **without throwing `JsonProcessingException`**; therefore tests must invoke validation:

~~~java
OrderDto order = mapper.readValue(bytes, OrderDto.class);
if (order == null) {
    throw new UpstreamResponseException(
            200, "UNEXPECTED_JSON_NULL", null);
}
order.validate();
~~~

If using Bean Validation, combine **`@NotNull`**, **`@NotBlank`**, **`@PositiveOrZero`**, and a `Validator` at the adapter boundary; never let the domain receive a DTO missing required fields.

### 11.3. Controlled Strict Parsing Configuration

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper strictJson = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
~~~

**`FAIL_ON_TRAILING_TOKENS`** detects bodies containing a valid JSON value followed by unexpected extra tokens:

~~~text
{"id":"ord-17","totalCents":1500} {"id":"extra"}
~~~

For a JSON document endpoint allowing **one top-level value**, trailing tokens are a contract violation. **`FAIL_ON_NULL_FOR_PRIMITIVES`** prevents Jackson from turning JSON `null` into primitive defaults like `0`/`false`; yet it **does not replace validation** on reference types such as `Long`/`String` or missing required fields.

**Do not enable `FAIL_ON_UNKNOWN_PROPERTIES` mechanically for every upstream** if provider contracts allow additive fields. Strictness should reflect the versioned API contract and schema evolution tests.

### 11.4. Limiting JSON Nesting and String Length

If the project uses a Jackson version supporting **`StreamReadConstraints`** (Jackson 2.15+), you can bound depth and string length at the JSON parser:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

StreamReadConstraints limits = StreamReadConstraints.builder()
        .maxNestingDepth(64)
        .maxStringLength(16_384)
        .build();

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(limits)
        .build();
ObjectMapper boundedJson = new ObjectMapper(factory);
~~~

This example **depends on the Jackson version**, and limits must match real data. Parser constraints do not replace **HTTP response max bytes**, decompression limits, max array items, or body-read deadlines.

### 11.5. Testing Strictness and Compatibility Independently

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

class JsonContractTest {
    @Test
    void rejectsTwoConcatenatedJsonValues() {
        byte[] payload = (
                "{\"id\":\"ord-17\",\"totalCents\":1500}"
                + "{\"id\":\"ord-18\",\"totalCents\":2000}")
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        assertThrows(com.fasterxml.jackson.core.JsonProcessingException.class,
                () -> strictJson.readValue(payload, OrderDto.class));
    }

    @Test
    void distinguishesNullAndEmptyObject() throws Exception {
        OrderDto nullResult = strictJson.readValue(
                "null", OrderDto.class);
        assertNull(nullResult);

        OrderDto emptyRecord = strictJson.readValue(
                "{}", OrderDto.class);
        assertNotNull(emptyRecord);
        assertThrows(IllegalArgumentException.class,
                emptyRecord::validate);
    }
}
~~~

These are test fragments placed **in a class/fixture where `strictJson` is initialized** as in section 11.3. Results may differ if custom deserializers or null handling are enabled; test the actual behavior of the production-configured `ObjectMapper`, not only default Jackson in unit tests.

### 11.6. Malformed Error Bodies Must Not Mask HTTP Failures

An HTTP 422 returning invalid JSON:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"invalid-address","status":
~~~

At the adapter, record:

~~~text
primary failure:
  kind=HTTP_ERROR
  httpStatus=422
  applicationCode=UPSTREAM_REQUEST_REJECTED

secondary diagnostic:
  errorBodyDecode=FAILED
  causeType=JsonParseException
~~~

Do not replace the entire outcome with **`JSON_SYNTAX_ERROR` with `httpStatus=null`**, because the upstream status was received successfully.

## 12. Injecting Abnormal Network Faults Without Confusing Them with Corrupt JSON

### 12.1. Three Places a Response Can Fail

~~~mermaid
flowchart LR
    A["Server writes status+headers"] --> B["Server writes encoded body"]
    B --> C["Transport delivers full entity"]
    C --> D["HTTP decoder/codec decompresses"]
    D --> E["JSON parser + DTO validation"]
~~~

**Errors at A/B/C** can be `IOException`, connection reset, or truncated entity. **Errors at D** can be gzip checksum/decompression failures. **Errors at E** are JSON syntax/schema errors. The same body as seen by the application can become different exception types depending on transport/handler, yet classification must preserve the appropriate failure layer.

### 12.2. `MockWebServer`: Response Body Sent Slowly

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"id\":\"ord-17\",\"totalCents\":1500}")
        .setBodyDelay(700, TimeUnit.MILLISECONDS));
~~~

This is a **fixture for timing tests**, not a complete test. A client with a body-read deadline **shorter** than the body delay must report timeout/cancellation per policy. **`HttpRequest.timeout`** in the JDK **`ofInputStream()`** example is not sufficient to prove a hard deadline on reading after `send`; you need a watchdog/orchestrator timeout directly wrapping body consumption or supported transport read timeouts.

### 12.3. `MockWebServer`: Disconnecting the Socket Mid-Body

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"id\":\"ord-17\",\"totalCents\":1500}")
        .setSocketPolicy(
                SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));
~~~

The socket policy simulates losing the connection before the server finishes sending the body. **Do not assert Jackson `JsonParseException` as the only possible outcome**: JDK or Reactor Netty may emit a body-read/HTTP-framing error before the JSON parser runs. Assert that:

- The call **does not return a valid `OrderDto`**.
- The failure is classified as **BODY_READ_FAILED/TRANSPORT_ERROR** or decoder failure per the defined abstraction.
- The actual error cause is preserved; the body is not faked as validly empty.
- Resources are released/cancelled; no infinite loops.

**Stability note:** `SocketPolicy` and mid-body disconnect behavior depend on payload size, buffers, protocol, and MockWebServer version. If the fixture always finishes sending the body before disconnecting, use a larger body/throttling or a fault proxy to create deterministic truncation. Do not hardcode assertions on specific exception text or exact reset timing.

### 12.4. Complete HTTP Entity Containing Broken JSON

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"id\":\"ord-17\","));
~~~

This fixture lets the server finish framing normally while the JSON body lacks data. Expect **JSON_OR_SCHEMA_INVALID**, not a network timeout. Place **HTTP framing truncation** and **malformed JSON with complete HTTP framing** tests side by side to prevent the classifier from conflating them.

### 12.5. Server Returns an Error Status, Then Body Becomes Unreadable

A 503 arrives with complete response headers, then the body resets. The client already knows actual status 503; reading further raises `IOException`. There are two facts:

~~~text
httpStatus = 503
errorBodyRead = FAILED
networkCause = connection_reset
~~~

Mapping design can treat the primary outcome as **UPSTREAM_UNAVAILABLE(503)** and keep the body-read error in diagnostics; specialized stream processing might prioritize **BODY_READ_FAILED** while still retaining the status. Never turn it into **HTTP 200** or drop the status due to a parser exception.

### 12.6. Connection Reset Before the Status Line

If the server closes the socket before sending a valid status line, the client **has no actual HTTP status**. This is a transport failure, not 503 or 400. Although tests can use MockWebServer **`DISCONNECT_AT_START`**, keep in mind some HTTP libraries may auto-retry connection attempts; when verifying **exact attempt counts**, configure transport retry behavior transparently and test per version.

### 12.7. Do Not Rely on Sleeps or Exact Millisecond Counts

Better than a test like:

~~~text
sleep(1000)
assert elapsed==1000ms
~~~

is using **bounded latches/events/timeouts**, asserting non-success, right failure category, and released resources. Real network tests experience scheduling jitter; never infer performance SLAs from a loopback test. With Reactor **`StepVerifier.withVirtualTime`**, only scheduler-controlled delays are virtualized, not OS sockets, DNS, or MockWebServer body delays.

## 13. Error Bodies, `Content-Type`, Headers, and Redaction

### 13.1. Error Payloads Are Untrusted Too

An HTTP 500 can return multi-MB HTML stack traces or JSON whose `message` field contains CR/LF, PII, or tokens. Never write:

~~~java
throw new IllegalStateException(responseBody);
~~~

and never log raw error bodies by default. Use **max error bytes**, a media type allowlist, selective error parsing with causes, and safe error codes.

### 13.2. HTTP Status and Body Code Differ

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"status":422,"code":"INVALID_ADDRESS"}
~~~

Tests should assert `actualHttpStatus=503`, `bodyDeclaredStatus=422`, **CONTRACT_MISMATCH** or an appropriate fallback. Never convert 503 into a client validation 422 just because of a body field, nor assume success when the body is empty.

### 13.3. `Retry-After` with an Empty Body

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Length: 0
~~~

An empty body does not erase `Retry-After`. Tests classify **RATE_LIMITED(429)**, parse the retry hint per HTTP delta-seconds/HTTP-date, and check **remaining deadline**, max attempts, and per-upstream quota. For side-effecting POSTs, `Retry-After` **does not grant replay permission by itself**.

### 13.4. Authentication and Redirects

- 401 with **`WWW-Authenticate`** must be handled per auth contract; do not infinitely refresh on arbitrary HTTP 401s.
- 403 must distinguish insufficient scope from expired credentials.
- 302 to a login page may end with **200 text/html** when a client auto-follows; tests must check redirect policy and final URI, not just final status 200.
- Never copy **`Authorization`/`Cookie`** from the original request to an unfamiliar origin on 3xx.

### 13.5. Do Not Leak Data via Exceptions and Test Reports

A decoder failure may embed raw JSON in its exception message/cause chain. When a logger prints the stack trace, customer data can leak. Tests should use **synthetic secrets**, verify redaction at API/logging boundaries, and log only:

~~~text
upstream=orders
operation=getOrder
failureKind=JSON_OR_SCHEMA_INVALID
httpStatus=200
contentType=application/json
providerRequestId=synthetic-req-17
traceId=synthetic-trace
~~~

Never log full bodies, bearer tokens, `Set-Cookie`, signed URLs, or customer identifiers unless policy explicitly permits it. Metric labels should remain low-cardinality; never use full JSON error messages as labels.

### 13.6. Distinguishing Public Errors from Diagnostic Context

A public caller might receive:

~~~json
{
  "code": "DEPENDENCY_RESPONSE_INVALID",
  "message": "Unable to complete the request at this time.",
  "traceId": "trace-example"
}
~~~

Internal diagnostics retain actual status, content type, decoder cause class, and upstream operation; never return raw vendor bodies or stack traces on public APIs. Mapping to HTTP 502/503 at the public API boundary is a distinct contract decision—not returning 200 publicly simply because the upstream returned malformed 200.

## 14. Test Matrix: Error Statuses, Empty Bodies, and Undecodable Bodies

The matrix below defaults to **GET Order requiring a 200 JSON object**, unless a row specifies another endpoint/method. Each row is an **independent scenario**, not a mandate that every client uses identical exception names; tests should verify your designed **application failure taxonomy and metadata**.

| # | Request/response or fixture | Primary expectation |
| --- | --- | --- |
| 1 | GET Order, 200 + valid Order JSON | Return Order DTO, no retry. |
| 2 | GET Order, 200 + zero bytes | Unexpected empty body, status=200. |
| 3 | GET Order, 200 + whitespace-only | No fake success/null; failure per contract. |
| 4 | GET Order, 200 + literal JSON null | Reject null Order, do not treat as 404. |
| 5 | GET Order, 200 + **{}** | Schema validation catches missing `id`/`totalCents`. |
| 6 | GET Order, 200 + **[]** | Wrong top-level JSON type. |
| 7 | GET Order, 200 + JSON string **""** | Wrong JSON type, distinct from zero bytes. |
| 8 | GET Order, 200 + malformed syntax | Decode failure with cause, status=200. |
| 9 | GET Order, 200 + JSON missing brace with complete framing | Parser error, not network truncation. |
| 10 | GET Order, 200 + `totalCents` as object | Type/schema failure. |
| 11 | GET Order, 200 + `id=null` | Application-level required-field validation. |
| 12 | GET Order, 200 + negative `totalCents` | Contract/business validation failure. |
| 13 | GET Order, 200 + unknown additive field | Per schema's strict/forward-compatible policy. |
| 14 | GET Order, 200 + two concatenated JSON values | Strict reader rejects trailing tokens. |
| 15 | GET Order, 200 + `text/html` login | Unexpected `Content-Type`, no Order DTO. |
| 16 | GET Order, 200 + missing `Content-Type` | Reject or fall back only with explicit contract exception. |
| 17 | GET Order, 200 + vendor JSON media type | Accept only when permitted by contract. |
| 18 | GET Order, 200 + invalid UTF-8 | Decoder/encoding failure per parser config. |
| 19 | GET Order, 200 + corrupt gzip | Decompression/body-read failure, no success. |
| 20 | GET Order, 200 + decompressed body exceeding limit | Bounded failure, no OOM or partial DTO return. |
| 21 | GET Order, 200 + response bytes exceeding max | Bounded failure, release connection. |
| 22 | GET Order, 200 + JSON nesting exceeding limit | Parser security limit enforced. |
| 23 | GET Order, 200 + body slower than body-read budget | Timeout/cancel, no fake success. |
| 24 | GET Order, 200 + socket reset mid-body | Body/transport failure, do not parse partial into success. |
| 25 | GET Order, 200 + `Content-Length` larger than actual bytes | Truncated entity detected. |
| 26 | GET Order, 200 + chunked body ending with zero chunks | Actual body zero; unexpected empty per contract. |
| 27 | GET Order, 204 + no content | Unexpected status per GET Order contract. |
| 28 | DELETE Order, 204 + no content | Valid no-content success. |
| 29 | DELETE Order, 200 JSON while contract accepts only 204 | Unexpected status, do not silently accept. |
| 30 | Endpoint contracted to return 205 no content | Do not attempt JSON decode. |
| 31 | HEAD, 200 + `Content-Length > 0`, no body | Valid per HEAD semantics. |
| 32 | Conditional GET, 304 + ETag, no body | Cache revalidation or unexpected status without cache contract. |
| 33 | GET List, 200 + **[]** | Valid empty collection. |
| 34 | GET List, 200 + zero bytes | Unexpected empty when contract expects JSON array. |
| 35 | GET Order, 404 + Problem JSON | HTTP `NOT_FOUND`, not Order parser error. |
| 36 | GET Order, 404 + zero bytes | Still `NOT_FOUND` if contract defines. |
| 37 | GET Order, 401 + `WWW-Authenticate` | Authentication error, bounded refresh policy. |
| 38 | GET Order, 403 + zero bytes | Authorization error, do not treat as empty Order. |
| 39 | PUT/PATCH, 409 or 412 | State/precondition conflict, do not blindly retry. |
| 40 | POST, 422 + validation error JSON | Mapped error per contract, no success DTO. |
| 41 | POST, 422 + malformed error JSON | Preserve actual `status=422` and parse diagnostic. |
| 42 | GET Order, 429 + empty body + `Retry-After` | `RATE_LIMITED`; retry budget/header preserved. |
| 43 | GET Order, 500 + valid JSON error | Actual 500 preserved, do not parse Order. |
| 44 | GET Order, 502 + HTML gateway page | HTTP gateway error, do not expose HTML in public error. |
| 45 | GET Order, 503 + zero bytes | `UPSTREAM_UNAVAILABLE`, not `EmptyBody` success. |
| 46 | GET Order, 503 + malformed JSON body | Preserve 503 + decode diagnostic; do not turn into 200. |
| 47 | POST, 504 after request sent | Side-effect status uncertain; needs reconciliation. |
| 48 | 302 `Location` to different host | Redirect policy validates every hop; no `Authorization` leak. |
| 49 | Socket closed before status line | Transport failure, do not fabricate status 500. |
| 50 | Caller cancels mid-body | Emit no success, cancel/release resources, no retries after cancel. |
| 51 | `WebClient` 200 empty publisher | Emit typed error for GET Order, not silent `Mono.empty`. |
| 52 | `WebClient` DELETE 204 -> `Mono<Void>` complete | Empty completion is valid success per contract. |
| 53 | `RestClient` `retrieve` 404 | Default/custom handler receives status, no success DTO. |
| 54 | `RestClient` `exchange` 404 | Adapter checks status manually, independent of default retrieve handler. |
| 55 | JDK `HttpClient` 503 + malformed error body | Status not lost when error decoder fails. |
| 56 | 429 retry with `maxAttempts=2` | Stay within attempts/deadline, do not blow quota. |
| 57 | Provider request ID containing CR/LF in header | Sanitize, prevent log injection. |
| 58 | Error JSON containing token/PII | Never emit raw body in logs/public errors. |
| 59 | HTTP/2 stream reset while reading body | Preserve failure classification and cleanup. |
| 60 | Valid 200 JSON response with order ID outside tenant scope | Authorization/semantic validation, do not trust body just because it decoded. |

### 14.1. Split the Matrix into Focused Test Suites

- **Status suite:** 400/401/403/404/409/422/429/5xx, header mapping, and status/body mismatches.
- **No-content suite:** 200 empty, 204, 205, 304, HEAD, JSON null, and empty collections.
- **Decode suite:** malformed JSON, wrong types/schemas, charsets, gzip, and body limits.
- **Network suite:** delayed headers/bodies, connection resets, incomplete framing, cancellation.
- **Security suite:** token redaction, redirect origins, oversized error bodies, cross-tenant responses.
- **Resource/retry suite:** connection reuse/release, max attempts, deadlines, and backpressure.

You do not need 60 tests in one class; split them so each test has **one clear oracle**, a deterministic fixture, and diagnostic failure messages.

### 14.2. Assert More Than Just the Exception Class

For a 200 malformed JSON:

~~~text
assert outcome.category == DECODE_ERROR
assert outcome.actualHttpStatus == 200
assert outcome.safeCode == UPSTREAM_RESPONSE_INVALID
assert outcome.cause != null
assert no domain order was returned
assert recorded request count == expected
~~~

If the implementation uses a different exception while preserving the right application taxonomy per contract, tests should avoid tight coupling to HTTP library subclass names. Only unit tests directly targeting the Jackson parser should assert exact Jackson exception types for the pinned version.

### 14.3. Never Merge 200 Empty and 404 Empty into One Test

Both cases share **zero bytes**, yet their expected outcomes differ. If a helper **`readJsonOrEmpty()`** turns both into `Optional.empty()`, tests will miss status erasure. Structure test data so you vary HTTP status on the same body and vary body on the same 200 status, checking both axes independently.

## 15. Designing Stable HTTP Tests in CI

Network fault and decoder tests easily turn flaky if they rely on sleeps, fixed ports, or uncontrolled auto-retries. Good tests are reproducible, fast, and explain precisely why they failed.

### 15.1. Use Dynamic Ports and Independent Fixtures

~~~java
MockWebServer server = new MockWebServer();
server.start(); // Selects an OS-allocated loopback port.
try {
    java.net.URI url = server.url("/v1/orders/ord-17").uri();
    // Send request via real HTTP client.
} finally {
    server.shutdown();
}
~~~

Never hardcode **`localhost:8080`**: CI agents may run suites in parallel or the port may already be occupied. Tests must use only URLs returned by `MockWebServer`.

### 15.2. Never Share a Response Queue Across Tests

~~~text
Test A enqueues 404.
Test B enqueues 200.
Test B runs first due to parallel scheduler.
=> Receives 404 by mistake, flaky failure.
~~~

Create a new server per test (`@BeforeEach`/`@AfterEach`), or isolate a dispatcher by request path with explicit synchronization. With JUnit parallel execution, avoid static `MockWebServer` instances and shared mutable state unless isolation policy is solid.

### 15.3. Never Rely on Exact Millisecond Thresholds

Unstable:

~~~java
long start = System.currentTimeMillis();
clientCall();
assertEquals(1000, System.currentTimeMillis() - start);
~~~

JVM scheduling, GC, network buffers, and CI load can shift timings by many milliseconds. For timeout tests:

- Use **monotonic time** when actually measuring elapsed time.
- Pick a **deadline well separated from delays** to avoid false positives.
- Use **latches/events** to confirm the server received the request before cancelling.
- Use **`StepVerifier.verify(Duration)`** or JUnit timeout guards.
- Use **`Clock.fixed`/TestScheduler/virtual time** for retry/backoff logic independent of real sockets.

Reactor/JUnit virtual time **does not virtualize OS sockets, TCP, DNS, or MockWebServer**. Never expect `StepVerifier.withVirtualTime` to accelerate socket timeouts.

### 15.4. Retry Policy Tests Differ from HTTP Integration Tests

Retry logic can be unit-tested with a fake scheduler/counter:

~~~text
Attempt 1: HTTP 503
Retry-After: 2 seconds
Attempt 2: HTTP 200 JSON
Expected: 2 attempts, one bounded delay, success
~~~

In an HTTP integration test, `MockWebServer` enqueues 503 then 200 and asserts request count. Yet do not force tests to sleep 2 seconds for every case: inject clock/scheduler when unit-testing policy. End-to-end real-time tests need only a few representative scenarios.

### 15.5. Do Not Measure Cleanup by Guessing TCP Socket Counts

JDK `HttpClient`, OkHttp, and Reactor Netty implement connection pooling differently; HTTP/2 uses multiplexing. To test cleanup:

- Repeated failures **do not exhaust the pool**.
- Requests after errors still complete within bounded time.
- Cancellation leaves no stalled publishers/streams.
- Bounded in-flight requests and bounded buffers.
- No `DataBuffer` leaks when managed directly by the application.

Do not assert "new TCP connection per request" when the client is allowed to reuse connections or multiplex HTTP/2.

### 15.6. Framing Errors Depend on Protocol

`MockWebServer` examples typically run HTTP/1.1. If production uses HTTP/2, add stream reset, headers, flow control, and multiplexing tests on an appropriate HTTP/2 fixture; do not assume HTTP/1.1 chunked framing behaves identically to HTTP/2 DATA frames.

### 15.7. Watch Out for Automatic Redirects and Hidden Retries

An HTTP client may follow redirects or retry connections automatically depending on defaults/version. When a test asserts **exactly one attempt**:

1. Set redirect policy explicitly (**NEVER** when needed).
2. Know your transport's built-in connection retry behavior.
3. Distinguish logical operations from socket-level attempts.
4. Bound max attempts for 401 token refreshes and 429/503 retries.

### 15.8. Cleanup in `finally`, Even When Assertions Fail

~~~java
server.start();
try {
    // enqueue, call, assert
} finally {
    server.shutdown();
}
~~~

If creating separate `ConnectionProvider`/client resources, close them in teardown. Response body streams and `DataBuffer`s must be released per API; shutting down the server does not automatically close all application-side resources.

### 15.9. Fixtures Must Fail at the Exact Right Layer

To test **200 malformed JSON**: send an HTTP entity with **valid framing**, JSON `Content-Type`, and intentionally broken syntax, then assert a decoder error.

To test **truncated bodies**: close the connection before the declared/expected entity completes, and assert a body-read/transport error. Never force every truncation into a Jackson exception. Just a few bytes difference in a fixture can change the **correct error category**; know which layer your fault targets.

## 16. Testing Retries, Idempotency, and Not Swallowing Errors

### 16.1. Do Retries Change Error Classification?

Suppose a GET API returns 503 first, then 200:

~~~text
Attempt 1:
  HTTP 503, zero-byte body, Retry-After: 1
Attempt 2:
  HTTP 200, valid Order JSON
Final:
  SUCCESS_WITH_BODY, attempts=2
~~~

Tests should assert attempt 1 is **`HTTP_ERROR(503)`**, not `EmptyBodyException`; the retry scheduler honors the hint and stops retrying when max budget expires. If the endpoint has no retry policy enabled, attempt count must be 1; never assume default retries.

### 16.2. Never Automatically Retry Malformed JSON as Transient

A 200 malformed JSON may be a deterministic provider bug or content corruption. Automatically retrying the same request endlessly will not fix bad data. Default retry disposition is usually **NEVER** or a strictly bounded policy after identifying the root cause; do not treat every Jackson exception as a network failure.

### 16.3. POST Timeout and `UNKNOWN` State

~~~text
Client POST /payments
Server commits payment
Response lost before client sees 201
Client hits timeout
~~~

You cannot conclude the payment failed solely from a timeout. Tests must verify the retry policy **does not send a second POST with a new idempotency key**. If the provider supports idempotency keys, replay with the same key per contract; otherwise, use reconciliation/status queries.

### 16.4. 429 with Empty Body Still Needs `Retry-After`

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(429)
        .setHeader("Retry-After", "2")
        .setBody(""));
~~~

Policy tests must assert not only `RATE_LIMITED`, but also that **`Retry-After=2` seconds is parsed** and bounded against overall deadline, max attempts, and quota. If `Retry-After` is an HTTP-date, use **`Clock.fixed`** for parser tests; never sleep wall-clock time just to verify delay math.

### 16.5. 401/403 Must Never Become Empty

Some APIs intentionally return 404 instead of 403 to prevent enumeration. The client must follow the contract. **Empty 401/403 responses** remain authentication/authorization failures; a blanket `Optional.empty` fallback can cause the application to record falsely that the resource does not exist.

### 16.6. Timeouts, Cancellation, and Retry Budgets

When the caller cancels:

~~~text
Caller canceled -> Stop new attempts -> Cancel in-flight HTTP/decoder
              -> Release body/pool lease -> Return cancelled outcome
~~~

Never turn cancellation into a generic 503 and retry. In reactive chains, cancellation is a lifecycle signal rather than an ordinary `onError`; tests must verify **subscription cancellation/cleanup** with zero new side effects after cancel.

### 16.7. Circuit Breakers Count Only Suitable Technical Failures

A business 422/409 does not necessarily mean the provider is down; a 503 or severely broken response schema might count toward the breaker per policy. **Do not record all `UpstreamHttpException` or `UpstreamResponseException` instances identically** when deciding whether to trip the circuit. Test accepted vs. ignored categories per operation and provider.

## 17. Observability and Diagnostic Workflows for Response Failures

### 17.1. Recommended Metrics

| Metric/attribute | Question answered | Never use as a label |
| --- | --- | --- |
| **client.http.status** | What is the actual response status? | Full URL/query containing secrets. |
| **client.failure.category** | HTTP, decode, empty, transport, or cancel? | Raw exception message. |
| **client.decode.failure_kind** | Invalid syntax/type/schema/charset/body limit? | Raw JSON payload. |
| **client.body.bytes_read** | How many actual bytes arrived? | Response body. |
| **client.body.empty_count** | Which endpoint has rising 200 no-body counts? | Order ID/user ID. |
| **client.http.error_body_missing** | How many HTTP errors have no body? | High-cardinality vendor request IDs. |
| **client.http.retry_attempts** | Is there a retry storm? | Idempotency key. |
| **client.http.retry_after** | How long did the server ask to wait? | Unsanitized raw header. |
| **client.http.response_time** | Latency of headers and body consumption. | PII. |
| **client.http.pool_in_use/wait** | Do error bodies leak the pool? | Raw socket identifiers. |
| **client.http.cancelled** | Is cancellation honored? | Access token. |

Metric names are a **design model**, not built-in metrics exported automatically by every HTTP library. Keep labels low-cardinality: upstream group, operation/route template, method, status family, failure category. Distinguish **HTTP 503** from **JSON decode failure inside 200** so SLOs and alerts remain actionable.

### 17.2. Safe Structured Logs

~~~text
event=outbound_response_invalid
upstream=orders-api
operation=getOrder
actual_http_status=200
content_type=application/json
decode_stage=JSON_PARSE
failure_code=UPSTREAM_RESPONSE_INVALID
trace_id=synthetic-trace-17
request_attempt=1
body_bytes=36
~~~

Never log raw bodies or tokens; when troubleshooting a vendor issue, use sanitized correlation/request IDs, trace IDs, and controlled debug procedures. A decoder exception can embed a snippet of JSON; never print raw cause messages straight into public logs.

### 17.3. Investigating a 503 with an Empty Body

Investigation order:

1. Record actual status **503** and response headers.
2. Check whether `Retry-After` is present.
3. Determine side effects/idempotency of the request before retrying.
4. Inspect upstream/gateway health, circuit breakers, and error rates.
5. Verify whether an empty body is allowed by the contract on error statuses.
6. Never require error JSON just to preserve the status.

### 17.4. Investigating a 200 with a Decode Error

Investigation order:

1. Confirm **actual status=200**, method/path/operation, and final URI after redirects.
2. Check `Content-Type` and `Content-Encoding`.
3. Check byte count and body read completion/truncation.
4. Separate JSON syntax, top-level type, missing required fields, and business constraints.
5. Compare provider schema/version against the latest fixture.
6. Check whether a proxy returned an HTML login or error page with status 200.
7. Confirm the client has not cached a response from the wrong authorization/tenant.
8. Record failure category, cause class, and support correlation ID; never log raw bodies.

### 17.5. When the Client Returns `null` Too Often

Inspect code for:

~~~java
try {
    return parseResponse();
} catch (Exception ignored) {
    return null;
}
~~~

or in Reactor:

~~~java
return webClient.get()
        .retrieve()
        .bodyToMono(OrderDto.class)
        .onErrorResume(any -> Mono.empty());
~~~

Both patterns hide status/auth/decode failures. Switch to typed failures/outcomes and allow absence only on **contract-defined 404 or 204** respectively.

### 17.6. Error Statuses Do Not Automatically Equal Provider Outages

If an endpoint returns 422 for bad input 5,000 times, **network availability** SLO has not necessarily degraded, though it may be an application bug. If 500 requests all return 200 with malformed JSON, HTTP status success rate is 100% yet **functional success rate is near 0**. Track both **HTTP status error ratio** and **contract-valid response ratio** per operation.

## 18. Real-World Integration Scenarios to Test

### 18.1. Order Sync Receives 200 with an Empty Body

A batch sync calls `GET /v1/orders?page=20`. The contract specifies 200 always returns an object containing **`items`** and **`nextCursor`**, even when `items` is empty. A provider bug suddenly returns 200 with zero bytes:

~~~text
Naive client:
  responseBody == null -> new Page(items=[])
  -> mark page 20 completed
  -> stop scan
  -> data lost from page 20 onward.

Robust client:
  200 zero bytes -> UPSTREAM_RESPONSE_INVALID
  -> checkpoint stays at committed page 19
  -> job status PARTIAL/FAILED
  -> alert + bounded retry per policy.
~~~

Tests must assert **page 20 checkpoint is not committed** without a schema-valid response. An empty body must never turn into a valid empty page.

### 18.2. Valid Order Deletion Returns 204

An API returns 204 after DELETE. The client calls `bodyToMono(OrderDto.class)` and uses `switchIfEmpty` to throw "upstream empty body." That is a bug **from applying GET's no-body policy to DELETE**.

Proper test:

~~~text
DELETE /v1/orders/ord-17
HTTP 204
No body
Expected: deletion accepted; no JSON decoder required.
~~~

However, if the server returns 404, the application must handle it per contract (idempotent delete might treat absence as acceptable, or report not found). Never treat every no-body response as success.

### 18.3. Payment API Fails with 422 and Broken Error JSON

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{"code":"CARD_DECLINED",
~~~

The client has status 422 yet cannot read the full vendor code. Per contract, it may map to **`PAYMENT_REJECTED_UNKNOWN_REASON`** or **`UPSTREAM_ERROR_PAYLOAD_INVALID`** with `status=422`, depending on policy. Never "guess" `CARD_DECLINED` from an unparsed string fragment and record a definite payment decline.

Tests must assert **HTTP status is preserved**, no `PaymentSuccess` is emitted, and the error-body parser failure is traced.

### 18.4. Gateway 502 HTML Masked by HTTP 200 After Redirect

An uncontrolled proxy/SSO flow might do:

~~~text
GET /v1/orders/ord-17
302 Location: /signin
GET /signin
200 Content-Type: text/html
~~~

If the HTTP client follows redirects automatically, the final status is 200 while the body is a login page. Tests must verify **redirect policy**, final URI, `Content-Type`, and token/session requirements. For backend integrations, never assert only final status 200 to claim the order exists.

### 18.5. 429 Without a JSON Body

A quota-limited API:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0
~~~

The client must not throw a Jackson EOF and ignore `Retry-After`. Tests must observe **`RATE_LIMITED(429)`**, remaining deadline, and quota budget. If only 5 seconds remain in the overall deadline, never sleep 30 seconds just to force an immediate retry.

### 18.6. File Download Returns HTTP 200 with Wrong Checksum

For binary download endpoints, the success decoder is not Jackson. 200 with non-empty bytes can still fail if checksum, content-type, or truncated length mismatches. Test **body completeness/checksum** per contract instead of turning every payload into a `String` or JSON. The same logic applies to PDF/ZIP/signed object downloads.

### 18.7. `WebClient` 204 Mistaken for an Error Because `switchIfEmpty` Is Placed at the Wrong Layer

~~~text
Mono<Void> deleteResponse = ...
deleteResponse.switchIfEmpty(error("body missing"))
~~~

**A successful `Mono<Void>` never emits `onNext`**, so `switchIfEmpty` at this layer triggers a false failure. Test the specific reactive contract and use **`thenReturn(success marker)`** or **`verifyComplete()`** to represent empty completion success.

### 18.8. 200 Response with Valid JSON Yet Wrong Tenant

~~~json
{"id":"ord-17","tenantId":"tenant-B","totalCents":1500}
~~~

If the request belongs to `tenant-A`, the JSON decodes cleanly yet the data **must not be used**. Test schema/semantic/authorization context validation at the boundary, never treating decoder success as enough. This is critical when HTTP response caches or connection/user contexts are mis-scoped.

## 19. Anti-Patterns and Fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **Asserting only HTTP 200 means success.** | 200 HTML/login/malformed JSON slips through. | Status + `Content-Type` + body + schema validation. |
| **Asserting only `throws Exception`.** | Any config bug makes the test "pass." | Assert typed category/status/cause/attempts. |
| **Parsing success DTO before checking status.** | 404 problem JSON becomes a Jackson error. | Check status first, dedicated error decoder. |
| **Requiring error body to recognize 503.** | Zero-byte 503 loses status. | Preserve actual HTTP status, body optional. |
| **Empty body means resource not found.** | 200-empty silently converted to 404. | Contract-defined absence, never inferred from bytes. |
| **Always treating 204 as decode failure.** | Valid DELETE reports error. | Per-operation allowed statuses. |
| **Every 2xx is valid.** | Unexpected 204 on GET Order accepted. | Validate exact statuses per endpoint. |
| **JSON `null` = zero bytes.** | Misclassifies schema vs. missing content. | Test JSON `null`, whitespace, and zero bytes separately. |
| **`{}` is a valid Order because parser did not throw.** | Null required fields enter domain. | DTO validation. |
| **`[]` and empty body are the same.** | Valid empty list treated as failure. | JSON type + endpoint semantics. |
| **Global `bodyToMono` empty = not found.** | Conflates 200-empty, 204, 404. | Branch on status first, purposeful `switchIfEmpty`. |
| **`onErrorResume(any -> Mono.empty())`.** | Swallows 401/503/decoder errors. | Catch exact category/status. |
| **`RestClient.exchange` handles 4xx like `retrieve`.** | 404 falls into success decoder. | Check status manually inside `exchange`. |
| **JDK `send` throws on 404.** | Fails to inspect response status. | Check `HttpResponse.statusCode()`. |
| **Unbounded `ofString()` response reads.** | OOM on large bodies. | Bounded stream/codec policy. |
| **Trusting only `Content-Length` to cap body.** | Chunked/compressed responses exceed limit. | Bound bytes read and decompressed bytes. |
| **Retrying every `IOException`/Jackson exception.** | Load spikes, retry storms, duplicate side effects. | Classification + idempotency + budgets. |
| **Setting single-request timeout equal to job deadline.** | Multiple requests exceed SLA combined. | End-to-end watchdog/deadline. |
| **`HttpRequest.timeout` covers all `InputStream` reads.** | Body stream can hang after `send`. | Dedicated body-read timeout/cancellation. |
| **Mock server tests parser without sending over socket.** | Misses status/header/cleanup bugs. | HTTP integration tests with recorded requests. |
| **`MockWebServer` pinned to port 8080.** | CI races/conflicts. | `server.start()` dynamic port. |
| **Sleeping to wait for test completion.** | Flaky on slow CI. | Latches, time-bounded waits, `StepVerifier`. |
| **Truncated framing = malformed JSON.** | Wrong cause/retry policy. | Test transport vs. parser separately. |
| **Not closing `InputStream` on decode failure.** | Pool leak/starvation. | try-with-resources/`releaseBody`. |
| **Logging raw error JSON and stack traces.** | Leaks credentials/PII. | Redaction, safe error taxonomy. |
| **Assuming every 4xx is a user error.** | Masks client credential/config bugs. | Context-aware mapping. |
| **Treating 304 as empty JSON object.** | Broken cache semantics. | Cache revalidation or explicit unexpected status. |
| **HEAD with `Content-Length>0` demanding body.** | False errors. | HEAD has no content per semantics. |
| **Not testing cancellation.** | Retries/streams continue after caller cancels. | Verify cancellation and cleanup. |
| **Passing tests with wrong failure labels.** | Wrong production alerts and retries. | Assert category/status/retry disposition. |

### 19.1. When a Test Fails, What Should You Ask?

1. Do actual status/headers on the socket match the fixture?
2. Do request method/URI/`Accept`/`Authorization` match the contract?
3. Did the HTTP client auto-follow redirects or auto-retry connections?
4. Was the body actually missing bytes or did the decoder fail after reading all bytes?
5. Do `Content-Type`/charset/encoding match the provider schema?
6. Did DTO validation run?
7. Did the outcome preserve status and cause, or was it swallowed by a catch-all?
8. Were response streams, connections, and publishers cleaned up?
9. Did the test depend on wall-clock/sleep or a shared `MockWebServer` queue?
10. Did logs/test reports expose sensitive data on assertion failure?

## 20. Implementation Checklist, Exercises, and References

### 20.1. Production HTTP Client Checklist

1. **Specify the contract per operation:** allowed statuses, success content type, required body, and schema.
2. **Check actual HTTP status before parsing the success DTO**.
3. **Map HTTP 4xx/5xx independently of error-body parse success**, never losing status on an empty error body.
4. **Distinguish transport failures (no response) from HTTP errors (status received)**.
5. **Separate 200 zero bytes, whitespace-only, JSON `null`, `{}`, `[]`, and empty JSON string** in the test oracle.
6. **Accept 204/205/304/HEAD no-content strictly per HTTP semantics and endpoint contract**.
7. **Never treat GET Order 200 empty as `NotFound`** when the contract promises Order JSON.
8. **Allow GET List 200 `[]`** when the contract defines an empty list.
9. **Check `Content-Type`/charset/`Content-Encoding` per provider contract**, rejecting HTML logins masquerading as 200 JSON.
10. **Read both success and error bodies with caps**, never relying solely on `Content-Length`.
11. **Enforce decompressed-byte and parser nesting/string limits** suited to real data.
12. **Preserve causes for JSON syntax/type/schema validation**, without exposing raw bodies or secrets.
13. **Close `InputStream`/response resources even when status/decoder throws exceptions**.
14. **Set connect, pool-acquire, response/read, and overall deadlines** per SLA; watch `ofInputStream` reads after `send`.
15. **Never infinitely retry malformed schemas or unknown HTTP statuses**.
16. **Retry 429/503 per `Retry-After`/idempotency/budget**, never retry POST blindly.
17. **Never replace HTTP status 503 with a status-less decoder failure** when the error body is malformed.
18. **`RestClient.retrieve` has error handlers; `exchange` needs explicit status checks**; test the right code path.
19. **`WebClient` distinguishes `Mono.empty` from `Mono.error`**, avoiding blanket `onErrorResume`.
20. **Test valid `WebClient` 204 via `Mono<Void>` completion**, and GET 200 empty via typed error.
21. **Test JDK `HttpClient.send` receiving 404/503 as `HttpResponse`**, not assuming statuses throw automatically.
22. **Test malformed JSON with complete HTTP framing**, and network truncation with a separate fixture.
23. **Test `Content-Length` mismatch, socket resets, slow headers/bodies, and cancellation** with proper network fault fixtures.
24. **Test HTML problem/error responses**, never deserializing them into success DTOs.
25. **Use JUnit 5 + `MockWebServer`/WireMock over sockets** and assert recorded method/path/headers/attempt count.
26. **Use dynamic ports, per-test queues, finite timeouts, and `finally` cleanup** for CI stability.
27. **Test codec/body limits under load**, not just 10-byte responses.
28. **Test redirect policies**, leaking no `Authorization`/`Cookie` to other origins.
29. **Redact access tokens, session cookies, PII, raw error payloads, and query secrets** in logs/traces/test output.
30. **Track functional response success**, not only HTTP status success percentages.

### 20.2. Lab Exercise A: Independent Status and Body

Use `MockWebServer` to return in turn:

~~~text
1. HTTP 404, Content-Type application/problem+json, valid JSON.
2. HTTP 404, zero-byte body.
3. HTTP 503, Content-Type text/html, HTML page.
4. HTTP 503, Content-Type application/json, malformed JSON.
5. HTTP 200, Content-Type application/json, valid JSON.
~~~

Write tests asserting the **status code** in all four error responses, without parsing `OrderDto` or silently retrying. For case 5, assert `OrderDto` is decoded and validated. Do not use a single generic exception lacking status metadata.

### 20.3. Lab Exercise B: Distinguishing No-Content

Execute three requests:

~~~text
GET /v1/orders/ord-17 -> 200 zero-byte body: error.
DELETE /v1/orders/ord-17 -> 204 no body: success.
GET /v1/orders/search -> 200 []: valid empty list.
~~~

Design three **distinct test oracles**. Never create a global rule "empty means success" or "empty means failure."

### 20.4. Lab Exercise C: Decoder and Schema

Create fixtures:

~~~text
200 application/json: {"id":"ord-17","totalCents":1500}
200 application/json: {"id":"ord-17","totalCents":
200 application/json: {"id":null,"totalCents":1500}
200 application/json: {"id":"ord-17","totalCents":"abc"}
200 text/html: <html>login</html>
200 application/json: null
~~~

Test distinguishing **success**, **JSON syntax failure**, **required-field validation**, **type mismatch**, **wrong media type**, and **JSON null**. Do not assert only "exception was thrown"; verify failure kind and actual status.

### 20.5. Lab Exercise D: Socket Truncation

Use `MockWebServer` **`DISCONNECT_DURING_RESPONSE_BODY`** or a fault proxy to drop the connection mid-body. Compare with a fixture returning syntactically invalid JSON over complete HTTP framing. Test that both **do not return a valid Order**, while keeping body-read/transport failures distinct from parser failures per your application's abstraction.

### 20.6. Lab Exercise E: Reactive Behavior

With `WebClient`, use `StepVerifier`:

~~~text
GET 200 valid JSON     -> expectNext(OrderDto), verifyComplete
GET 200 no body        -> expectError(UNEXPECTED_EMPTY_BODY)
GET 404 error JSON     -> expectError(HTTP_ERROR with status 404)
DELETE 204 no content  -> verifyComplete on Mono<Void>
GET 200 malformed JSON -> expectError(DECODE_ERROR with status 200)
~~~

Demonstrate how **`onErrorResume(any -> Mono.empty())`** corrupts the test by turning 503 into an empty completion. Then fix it with status-specific error mapping.

### 20.7. Self-Check Questions

1. Why should HTTP 404 and 200 zero bytes not both return `Optional.empty` by default?
2. Is an HTTP 503 with an empty body still an HTTP error?
3. Why must you check status before decoding the success DTO?
4. How does 200 with a `null` body (JSON literal) differ from 200 zero bytes?
5. When is **[]** a valid success representation?
6. Why can **{}** parse cleanly yet still violate the schema?
7. Does HEAD 200 with `Content-Length: 123` need to send 123 body bytes?
8. How do 204 and 205 differ from 200 JSON?
9. How is a bodyless 304 handled properly in a caching client?
10. When GET Order returns 204 violating the contract, what should the test expect?
11. Should HTTP 200 returning a `text/html` login page be considered success?
12. How does malformed JSON with complete HTTP framing differ from a socket reset mid-body?
13. If HTTP 422 has malformed error JSON, what metadata must be preserved?
14. When does Jackson decode without throwing an exception yet leave the DTO invalid?
15. What kind of payload does `FAIL_ON_TRAILING_TOKENS` catch?
16. Why is `Content-Length` insufficient to cap memory?
17. Do corrupt compressed entities and broken JSON syntax share the same root cause?
18. Does JDK `HttpClient.send` automatically throw on status 404?
19. How do `RestClient.retrieve` and `RestClient.exchange` differ on 404?
20. Why can `WebClient` `bodyToMono` complete empty on 200 with no body?
21. In what scenario can an empty completion on `Mono<Void>` represent success?
22. When must `response.releaseBody()` be called in `WebClient`?
23. Where can a bodyless 429 provide `Retry-After`?
24. Why must a Payment POST never retry after a timeout without idempotency/reconciliation?
25. What must be asserted beyond the exception class?
26. Which test checks resource cleanup after a decode error?
27. Why should `MockWebServer` use dynamic ports and per-test queues?
28. Does virtual time accelerate HTTP socket body delays?
29. When a provider returns 200 JSON for the wrong tenant, at which layer does the bug sit?
30. Why can a 100% HTTP success ratio still mean the application is failing almost completely?

**Conclusion:** A reliable HTTP client **never conflates status, body, and decoder**. HTTP status is a protocol fact; a body may be validly empty, unexpectedly empty, malformed JSON, schema-invalid, or incompletely transmitted across the network. Tests must assert the **allowed status/body contract per method/endpoint**, check `Content-Type` and actual bytes, distinguish **200 empty** from **valid 204**, preserve **404/503** even when error bodies fail to decode, and prove **JDK HttpClient, RestClient, and WebClient** emit the right outcomes. Use socket-based test servers, bounded body readers/codecs, finite deadlines/retries, cleanup, and redaction so results remain sound even when networks and providers misbehave.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status classes, 204/205/304, HEAD, methods, `Retry-After`, and representations.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — message framing, `Content-Length`, and transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — stream/data frames, resets, and multiplexing.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — 304 revalidation, caching, and validators.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — `application/problem+json` and error representations.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259) — JSON syntax and encoding.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — 429 Too Many Requests.
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — safe error handling and preventing secret leaks.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — log sanitization, redaction, and telemetry.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — `send`/`sendAsync`, timeouts, and redirect policy.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html) — `statusCode`, headers, body, and URI.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofString`, `ofByteArray`, and `ofInputStream`.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient` `retrieve`/`exchange`, status handling, and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — `retrieve`, `exchangeToMono`, response processing, and codecs.
- [Spring WebFlux — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html) — response buffering and reactive handling.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pools, TLS, response timeout, and HTTP/2.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/) — `Mono`/`Flux`, error handling, cancellation, and `StepVerifier` concepts.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — JSON mapping, deserialization features, and validation boundaries.
- [Jackson Core](https://github.com/FasterXML/jackson-core) — streaming parser and `StreamReadConstraints`.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — HTTP socket testing with recorded requests and scripted responses.
