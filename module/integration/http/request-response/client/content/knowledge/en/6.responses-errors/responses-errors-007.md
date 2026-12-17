# Reading Problem Details or vendor-specific error structures

> **Chapter:** Responses and Errors  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing.  
> **Practice:** JDK `HttpClient`, Spring `RestClient`, and `WebClient`.

## 1. Why is checking only the status code not enough?

When an HTTP client calls an external service and receives `400`, `409`, `422`, `429`, or `503`, the status code tells you the *outcome category* but is not enough to decide the next action. Two requests both receiving `422 Unprocessable Content` may have failed validation on completely different fields. Two `503 Service Unavailable` responses may originate from a gateway versus the target service, with or without retry hints.

Consider a billing service calling an invoice creation API:

```http
POST /v1/invoices HTTP/1.1
Host: billing.example.test
Content-Type: application/json
Accept: application/json, application/problem+json

{"customerId":"C-42","amount":-100}
```

The server might return either of two structures:

**Standard HTTP API Problem Details:**

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://billing.example.test/problems/invalid-invoice",
  "title": "Invalid invoice",
  "status": 422,
  "detail": "amount must be greater than 0",
  "instance": "/v1/requests/req-729",
  "invalid-params": [
    {"name": "amount", "reason": "must be positive"}
  ]
}
```

**Vendor-specific JSON structure:**

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "error": {
    "code": "INVALID_AMOUNT",
    "message": "amount must be positive",
    "requestId": "req-729",
    "details": [
      {"field": "amount", "rule": "POSITIVE"}
    ]
  }
}
```

Both represent the same data-processing error, yet **the JSON paths, error-type identifiers, and metadata** differ. An HTTP client should not duplicate error-parsing logic at every call site. A shared **error decoder** at the integration boundary should inspect status, headers, and body and normalize them into an error result usable by the business layer.

After this lesson, you will be able to:

- Read the standard fields of **Problem Details** per RFC 9457 accurately.
- Distinguish standard error structures from custom vendor-designed error JSON.
- Combine actual status, `Content-Type`, `Retry-After`, request IDs, and response bodies when classifying errors.
- Build an error decoder with safe fallbacks in JDK `HttpClient`, `RestClient`, and `WebClient`.
- Test truncated error bodies, non-JSON payloads, oversized bodies, missing fields, wrong media types, and network errors with no HTTP response.

## 2. Three layers of information in an error response

Separate an HTTP error into three layers so meaning is never lost:

| Layer | Source | Answers the question | Examples |
| --- | --- | --- | --- |
| **HTTP outcome** | Status line / `:status` | How was this HTTP request handled? | `422`, `429`, `503` |
| **Protocol metadata** | Headers | What format is the payload? How long to wait? Where is the trace? | `Content-Type`, `Retry-After`, `X-Request-ID` |
| **Error description** | Body if present | What specific error type, which fields, and what action is needed? | Problem Details `type`; vendor `error.code` |

The third layer **may not exist at all**. A reverse proxy may return `502` with an HTML page, a gateway may return `429` with no body, or the connection may drop before the client receives a status. A reliable error handler must cover all of those cases.

```mermaid
flowchart TD
    A["HTTP client calls upstream"] --> B{"Received HTTP response?"}
    B -- "No" --> T["Transport/timeout/TLS error<br/>no status and no body"]
    B -- "Yes" --> C["Extract status + headers"]
    C --> D{"Body present with matching media type?"}
    D -- "No" --> F["HTTP error with minimal metadata<br/>and safe fallback"]
    D -- "Yes" --> E{"Error format?"}
    E -- "application/problem+json" --> P["Decode Problem Details"]
    E -- "Vendor-specific JSON" --> V["Decode per vendor-published schema"]
    E -- "Other or invalid" --> F
    P --> N["Normalize RemoteError"]
    V --> N
    F --> N
    T --> U["Classify transport failure<br/>or outcome unknown"]
    N --> R["Business policy: fix input,<br/>reconcile, retry, or report error"]
```

**A completely received HTTP error differs from a network failure.** With status `503`, the client received a response from an HTTP component. With a read timeout or reset without a complete response, the client may not know whether the server executed the business action. That distinction governs retry safety.

## 3. What is Problem Details?

**RFC 9457 — Problem Details for HTTP APIs** specifies a standard way to convey machine-readable error details in HTTP APIs, superseding the earlier RFC 7807. The JSON format uses the media type:

```http
Content-Type: application/problem+json
```

A Problem Details object is a **JSON object** containing standardized fields with fixed names and optional application-defined **extension members**. It is commonly used for 4xx/5xx errors, though you should always rely on the actual status and endpoint semantics rather than claiming the media type itself dictates the status.

### 3.1. Five key standard fields

| Field | Data type | Meaning | Reading rules |
| --- | --- | --- | --- |
| `type` | String, URI reference | Identifies the **problem type**; often a URI pointing to human-readable error docs | Defaults to `about:blank` if absent. Use a stable absolute URI when an API defines custom error types |
| `title` | String | Short, human-readable summary of the **problem type** | Usually stable for a given `type` (except localization); do not branch logic on it |
| `status` | Number, HTTP status integer | Status reported by the origin generating the problem | **Advisory metadata**; the actual HTTP status of the response remains authoritative |
| `detail` | String | Human-readable explanation specific to **this occurrence** | Intended for humans; do not parse strings to extract codes or decide retries |
| `instance` | String, URI reference | Identifies a **specific occurrence** of the problem | May be a relative URI; do not assume it is always a fetchable URL or automatically send credentials to GET it |

None of the five fields is strictly required in every Problem Details object. When `type` is missing, its default meaning is `about:blank`; with `about:blank`, `title` typically mirrors the HTTP status reason phrase. If the server emits a field with the **wrong type**, the client should ignore it or mark the body invalid per policy rather than letting a `ClassCastException` crash the call flow.

### 3.2. `type` is the stable error-category identifier

Example:

```json
{
  "type": "https://api.example.test/problems/insufficient-balance",
  "title": "Insufficient balance",
  "status": 409,
  "detail": "Source wallet lacks funds to complete the transaction",
  "instance": "/requests/req-728"
}
```

In your application, a `type` value such as `https://api.example.test/problems/insufficient-balance` can map to `INSUFFICIENT_BALANCE` if the provider's contract commits to keeping that URI stable. Do not classify errors using localized prose in `title` or `detail`, since text may be translated, reworded, or include dynamic values.

`type` is **not required** to be a dereferenceable HTTP URL; it is a URI reference. However, using stable, documented absolute URIs when possible helps integrators. **Never automatically HTTP GET an unverified `type` or `instance`**: a URI returned by an upstream does not authorize the client to send tokens or make arbitrary network calls.

### 3.3. `status` in the body does not replace the HTTP status

Consider a conflicting response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/rate-limit",
 "title":"Too many requests","status":429}
```

The HTTP client must record the **actual HTTP status as 503**. The `status: 429` field in the body is self-reported by the payload producer and may be stale or altered by a proxy/gateway. Record a **mismatch for investigation**, rather than silently replacing `503` with `429` when deciding backoff and retries.

If Problem Details omits `status`, the response can still be valid. Do not treat a missing `status` as a parse error. If present as a string `"422"` instead of the number `422`, that violates standard typing; do not silently coerce it and treat it as RFC-compliant.

### 3.4. Extension members outside the five standard fields

RFC 9457 allows extending the object with additional fields suited to each problem type. Example:

```json
{
  "type": "https://api.example.test/problems/invalid-parameters",
  "title": "Invalid parameters",
  "status": 422,
  "detail": "One or more data fields are invalid",
  "instance": "/requests/req-729",
  "invalid-params": [
    {"name": "email", "reason": "invalid format"},
    {"name": "quantity", "reason": "must be positive"}
  ],
  "errorCode": "INV_422_01"
}
```

Here, `invalid-params` and `errorCode` **are extensions of this illustrative API**, not standard fields every Problem Details server must support. Another API might name them `violations`, `errors`, `fieldErrors`, or return no extra fields at all.

For broad interoperability, new extension names should follow the RFC's naming recommendations (starting with a letter, using alphanumeric characters or `_`, and at least three characters long). Existing APIs may use different names; when integrating, read **the actual current contract** instead of guessing field names.

**Never override the meaning of the five standard fields** with same-named extensions. A provider returning `status: "INVALID_INPUT"` is using a custom schema or malformed Problem Details, not an RFC-defined variant.

### 3.5. Which fields are suitable for machine logic?

| Need | What to use | What to avoid |
| --- | --- | --- |
| Classify HTTP error group | **Actual HTTP status** | Relying solely on `status` inside the body |
| Identify stable error type | Contract-committed `type` or extension code | Natural-language string matching on `title`/`detail` |
| Display error to users | Normalized error code and app-controlled safe messages | Displaying raw `detail` that may leak sensitive or unsuitable info |
| Look up provider logs | Documented `instance` or request ID | Assuming `instance` is always a public URL |
| Decide whether retry is allowed | Status, method, idempotency, deadline, `Retry-After`, and vendor rules | Retrying merely because `title` contains the word "temporary" |
| Find invalid input fields | Validation extensions per **specific schema** | Assuming every `application/problem+json` includes `invalid-params` |

## 4. Vendor-specific error structures

Many APIs do not use Problem Details, or offer custom formats for historical and ecosystem reasons. The formats below are all common in API design, yet **none is a universal standard**:

**Nested `error` object:**

```json
{
  "error": {
    "code": "CARD_DECLINED",
    "message": "Card was declined",
    "requestId": "pay-req-731"
  }
}
```

**Top-level code and message:**

```json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order 42 does not exist",
  "traceId": "8b79..."
}
```

**Validation error list:**

```json
{
  "errors": [
    {"field": "email", "code": "INVALID_FORMAT"},
    {"field": "quantity", "code": "OUT_OF_RANGE"}
  ]
}
```

**Message-only structure:**

```json
{"message": "Unable to process the request"}
```

There is no rule that "every JSON error must have `error.message`." For reliable integration, map **the exact partner API version**:

| Aspect to verify | Questions |
| --- | --- |
| Media type | `application/json`, `application/problem+json`, or `application/vnd.vendor.error+json`? |
| Error code location | `error.code`, `code`, `errors[].code`, or a custom header? |
| Code stability | Are codes like `CARD_DECLINED` guaranteed stable across versions? |
| Localization | Is `message` localized or varied across environments? |
| Validation | Multiple errors in an array, or only the first error? Do field paths use dot notation, JSON Pointer, or custom format? |
| Retry | Are there `retryable`, `Retry-After`, rate-limit docs, or vendor codes for transient failures? |
| Traceability | Is the request ID in response headers, body, or both? |
| Compatibility | Can new fields be added, fields removed, types changed, or wrappers altered? |
| Sensitivity | Could error bodies expose emails, tokens, SQL, stack traces, or other tenants' data? |

An API may return **multiple error schemas** across tiers: the target app returns Problem Details for validation errors, while the gateway returns custom JSON for `429` or HTML for `502`. Verify empirically rather than extrapolating solely from success-endpoint documentation.

### 4.1. Vendor error codes and HTTP statuses play distinct roles

Suppose the response is:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{"error":{"code":"ORDER_ALREADY_PAID","message":"Already paid"}}
```

`409` signals **conflict** at the HTTP layer. `ORDER_ALREADY_PAID` lets the caller take a specific business branch if the vendor commits to keeping the code stable. When switching providers, you can normalize it into a domain error like `AlreadyPaid` without forcing every service to know vendor-specific strings.

Never branch on `message` like `if (message.contains("paid"))`: prose may be localized, punctuated differently, or reworded without changing the contract.

### 4.2. Not every API uses HTTP codes properly

Sometimes a server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":{"code":"VALIDATION_FAILED"}}
```

Per HTTP, the request got `200`; per the **application contract**, the body represents an error. The adapter must recognize this if the endpoint specifies such an envelope. However, do not automatically treat any body containing an `error` field as a failure unless the API defines it that way, because that field could be valid business data.

New APIs should choose statuses that reflect request outcomes per HTTP semantics. For legacy APIs, clients must follow the actual contract and explicitly track **200-wrapped envelope errors** so operations accurately measure business success/failure rates.

## 5. Fault-tolerant error-response reading workflow

### Step 1 — Separate HTTP errors from no-response errors

A client may encounter:

- **With response:** `400`, `401`, `403`, `404`, `409`, `422`, `429`, `500`, `502`, `503`, `504` — status, headers, and sometimes body can be read.
- **Without valid response:** DNS failure, connect timeout, TLS handshake failure, connection reset, read/request timeout, cancellation, or incomplete response data.

For side-effecting POSTs, a timeout **does not prove** the server never processed the call. Use idempotency policies, reference IDs, or reconciliation per contract. Never convert every `IOException` into "server returned 500."

### Step 2 — Read status and useful headers first

Headers worth inspecting:

| Header | Purpose | What not to assume |
| --- | --- | --- |
| `Content-Type` | Indicates format of any present body | May be missing or wrong media type; never force JSON parsing |
| `Retry-After` | May advise wait time on `429`, `503`, or API-defined scenarios | Does not make retrying POST safe; does not guarantee next call succeeds |
| `WWW-Authenticate` | Challenge or auth guidance on `401` | Obtaining a new token won't necessarily fix scope/audience errors |
| `Proxy-Authenticate` | Proxy authentication details on `407` | Distinct from origin credentials |
| `X-Request-ID` / vendor ID | Enables log correlation with provider | Untrusted if influenced by external clients |
| `traceparent` and trace context | Links spans where infrastructure supports it | Never use trace IDs as auth tokens or high-cardinality metric labels |
| `Location` | May point to resource or tracking endpoint per contract | Never follow unverified URLs automatically, especially with credentials |

No header makes an error **retryable by default**. Retry decisions must combine actual status, method semantics, idempotency, and remaining deadline.

### Step 3 — Choose parser by Content-Type and contract

Examples:

```text
application/problem+json                 -> Problem Details parser
application/problem+json; charset=utf-8  -> Problem Details parser
application/json                         -> Vendor parser per endpoint
application/vnd.partner.error+json       -> Configured vendor parser
text/html                                -> Fallback HTTP error
no Content-Type                          -> Fallback, or controlled sniff if required by contract
```

Media type names are **case-insensitive** semantically; parameters like `; charset=...` are not part of the media type name itself. Do not compare raw `Content-Type` strings verbatim against `"application/problem+json"` and fail on parameters. Nor should you treat every `+json` subtype as Problem Details: `application/vnd.partner.error+json` is a separate JSON media type.

If the server returns `application/problem+json` with a malformed JSON payload, have a fallback. Conversely, if the server returns `application/json` with Problem-Details-like fields, parse it as Problem Details only if **the endpoint contract** specifies so; do not assume all JSON sharing field names carries RFC semantics.

### Step 4 — Bound data before parsing

Error bodies are **untrusted input**. A server or gateway might return a multi-megabyte HTML page, deeply nested JSON, or invalid bytes. You should:

1. Enforce a **byte limit** when reading error responses and configure transport/decoder memory caps.
2. Cap JSON nesting depth, field/extension counts, and string lengths per application needs.
3. Classify "truncated body" as an incomplete-data failure rather than fixing it into valid JSON.
4. Never log entire error bodies or upstream stack traces if they may contain PII, credentials, or infrastructure details.
5. Apply codecs/decoders matching media type and contract; default JSON normally uses UTF-8 unless specified otherwise.

Checking `body.length()` **only after buffering the entire body into RAM** does not replace transport-level read caps. That only limits how many characters are parsed, failing to protect against downloading giant bodies.

### Step 5 — Normalize into an application error type

An intermediate structure might look like:

```text
RemoteError
  httpStatus        : actual received HTTP status
  origin            : downstream / gateway name if identifiable
  format            : PROBLEM / VENDOR / UNSTRUCTURED
  stableCode        : normalized internal or vendor code
  problemType       : type URI, if present
  humanTitle        : title/message for diagnostics, may be omitted in UI
  occurrenceId      : validated instance/request ID
  retryAfter        : parsed header info, if valid
  statusMismatch    : did body.status differ from HTTP status?
  retryPolicy       : policy-layer decision, never inferred solely from body
```

This structure is a design model, **not a standard JDK or Spring class**. It shields callers from coupling directly to `JsonNode`, `RestClientResponseException`, `WebClientResponseException`, or partner-specific JSON shapes.

### Step 6 — Decide action by policy

| Common status | Reasonable starting action | What is body data used for? |
| --- | --- | --- |
| `400` / `422` | Inspect request/validation; typically do not retry verbatim | Error type/code and invalid fields |
| `401` | Check credentials, challenge; maybe refresh token per contract | More specific reason code if provided by vendor |
| `403` | Check permissions, scope, tenant; no blind retries | Policy code or access restriction details |
| `404` | Handle not found; verify resource/operation contract | Separate missing resource from misrouted endpoint |
| `409` / `412` | Handle business conflict, ETag/precondition | Stable conflict code |
| `429` | Throttle load; honor `Retry-After`, backoff, and deadline | Distinguish quota, rate limit, or temporary vendor block |
| `500` / `502` / `503` / `504` | Monitor upstream incident; conditional retry when safe | Diagnostic context; never show stack traces |
| `200` with custom error envelope | Apply vendor contract, classify business failure | Read `success`/`error.code` when defined by contract |
| Timeout or reset after POST | Mark **outcome unknown**, do not assert failure | No reliable HTTP body to read |

**There is no rule saying "if `retryable: true` appears, always retry."** Such a vendor field is merely one signal; if the operation has side effects, the server partially executed, or the deadline is nearly spent, retrying may still be wrong.

## 6. Java example: shared error decoder

JDK `HttpClient` exposes status, headers, and body, **without a built-in JSON parser**. The example below uses **Jackson Databind 2.x** (external dependency) and Java 11+ syntax. It extracts only key fields, preserves the actual HTTP status, falls back gracefully on unreadable bodies, and keeps unvetted `detail/message` values out of exception messages.

> **Assumption:** Before invoking the decoder, the HTTP layer already bounded incoming body size. The character cap in the example is a secondary guard; production apps must enforce **byte** and JSON-depth limits at read time.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Locale;

public final class ApiErrorDecoder {
    private static final int MAX_TEXT_CHARS = 8192;
    private final ObjectMapper mapper = new ObjectMapper();

    public static final class RemoteError {
        public final int httpStatus;
        public final String format;
        public final String stableCode;
        public final String problemType;
        public final String diagnosticText;
        public final String occurrence;
        public final boolean statusMismatch;

        public RemoteError(int httpStatus, String format,
                String stableCode, String problemType, String diagnosticText,
                String occurrence, boolean statusMismatch) {
            this.httpStatus = httpStatus;
            this.format = format;
            this.stableCode = stableCode;
            this.problemType = problemType;
            this.diagnosticText = diagnosticText;
            this.occurrence = occurrence;
            this.statusMismatch = statusMismatch;
        }

        // Include only character- and length-bounded code in log messages.
        public String safeMessage() {
            return "Upstream HTTP " + httpStatus + " (" + stableCode + ")";
        }
    }

    public RemoteError decode(int httpStatus, String contentType,
                              String body) {
        RemoteError fallback = new RemoteError(
                httpStatus, "UNSTRUCTURED", "HTTP_" + httpStatus,
                null, null, null, false);

        if (!isJson(contentType) || body == null || body.isBlank()
                || body.length() > MAX_TEXT_CHARS) {
            return fallback;
        }

        try {
            JsonNode root = mapper.readTree(body);
            if (root == null || !root.isObject()) {
                return fallback;
            }

            if (baseMediaType(contentType).equals("application/problem+json")) {
                String type = stringField(root, "type");
                if (type == null) {
                    type = "about:blank";
                }
                String title = stringField(root, "title");
                String instance = stringField(root, "instance");
                JsonNode declaredStatus = root.get("status");
                boolean mismatch = declaredStatus != null
                        && declaredStatus.isIntegralNumber()
                        && declaredStatus.intValue() != httpStatus;

                // Branch on type or extension code only when upstream
                // contract guarantees they are stable.
                return new RemoteError(httpStatus, "PROBLEM",
                        safeCode(stringField(root, "errorCode"),
                                 "PROBLEM"),
                        type, title, instance, mismatch);
            }

            JsonNode payload = root.path("error");
            if (!payload.isObject()) {
                payload = root;
            }
            String code = stringField(payload, "code");
            String message = stringField(payload, "message");
            String requestId = stringField(payload, "requestId");

            return new RemoteError(httpStatus, "VENDOR",
                    safeCode(code, "VENDOR_UNKNOWN"),
                    null, message, requestId, false);
        } catch (JsonProcessingException ex) {
            // Invalid or overly complex JSON: preserve actual status.
            return fallback;
        }
    }

    private static String baseMediaType(String value) {
        if (value == null) {
            return "";
        }
        return value.split(";", 2)[0].trim().toLowerCase(Locale.ROOT);
    }

    private static boolean isJson(String contentType) {
        String type = baseMediaType(contentType);
        return type.equals("application/json") || type.endsWith("+json");
    }

    private static String stringField(JsonNode node, String field) {
        JsonNode child = node.get(field);
        return child != null && child.isTextual() ? child.textValue() : null;
    }

    private static String safeCode(String code, String fallback) {
        return code != null && code.matches("[A-Za-z0-9_.:-]{1,80}")
                ? code : fallback;
    }
}
```

**What this example accomplishes:**

- Distinguishes `application/problem+json` from vendor JSON, even when `Content-Type` carries parameters like `charset=utf-8`.
- Sets `httpStatus` from the **actual response**, recording `statusMismatch` only if Problem Details declares a different integral status.
- Defaults `type` to `about:blank` when absent.
- Supports vendor schemas using `error.code` or top-level `code`.
- Keeps raw bodies and unvetted `detail`/`message` out of default log messages.
- Falls back to `UNSTRUCTURED` on mismatched media types, non-object JSON, or invalid JSON.

**What must be added for real contracts:**

- Mapping committed `type` and vendor `code` values into domain codes; the snippet uses generic `PROBLEM` when `errorCode` is absent.
- Dedicated parsers for `errors[]`, `violations[]`, and validation extensions with bounded item counts.
- **Byte/JSON-depth limits before parsing**, character encoding checks, schema validation, and truncation tracking.
- Handling wrong-typed `status` fields in bodies by retaining minimal info without crashing.
- Sanitizing and classifying `problemType`, `diagnosticText`, and `occurrence` before logging, displaying, or emitting telemetry.
- Separate policies for `Retry-After` and per-endpoint rules; the decoder does not trigger retries itself.

### 6.1. An application exception independent of HTTP libraries

```java
public final class RemoteApiException extends RuntimeException {
    private final ApiErrorDecoder.RemoteError error;

    public RemoteApiException(ApiErrorDecoder.RemoteError error,
                              Throwable cause) {
        super(error.safeMessage(), cause);
        this.error = error;
    }

    public ApiErrorDecoder.RemoteError error() {
        return error;
    }
}
```

Here the exception retains normalized metadata for internal handling, while its default message exposes only the **HTTP status and bounded stable code**. To generate user-facing messages, derive safe text from **known error codes**, never returning upstream `detail` verbatim.

## 7. Reading errors with JDK HttpClient

With `java.net.http.HttpClient.send`, 4xx/5xx HTTP codes still return an `HttpResponse` object. `send()` throws exceptions mainly on transport failures, timeouts, or interruption; the application must **inspect `statusCode()` itself**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogClient {
    private final ApiErrorDecoder decoder = new ApiErrorDecoder();
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String getProduct(long id)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://catalog.example.test/v1/products/" + id))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() >= 200
                && response.statusCode() < 300) {
            // Production contracts must validate Content-Type/schema separately.
            return response.body();
        }

        String type = response.headers()
                .firstValue("Content-Type")
                .orElse("");
        ApiErrorDecoder.RemoteError error = decoder.decode(
                response.statusCode(), type, response.body());
        throw new RemoteApiException(error, null);
    }
}
```

This is a clear error-reading example, **not a complete production client**. Production requires transport-level body limits, response DTO validation, handling empty `204` responses, auth, TLS/proxies, and redirect handling. With `BodyHandlers.ofString()`, the entire body is read into memory before the decoder checks length—**do not use this pattern verbatim on endpoints that could return huge or untrusted payloads** without bounding data ingestion.

If a POST hits an `IOException` after the request may have reached the server, never convert it into `RemoteApiException(500)`: there is no HTTP status proving that outcome. Handle the **unknown** outcome via idempotency keys, status queries, or reconciliation.

## 8. Spring RestClient: watch default exceptions for 4xx/5xx

`RestClient.retrieve()` in Spring raises exceptions by default on 4xx/5xx responses. Left unhandled, business layers may see only `RestClientResponseException` without extracting the contracted problem body. You can pull status, headers, and body from the exception and pass them to the shared decoder.

```java
import org.springframework.http.MediaType;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class SpringCatalogClient {
    private final ApiErrorDecoder decoder = new ApiErrorDecoder();
    private final RestClient rest = RestClient.create(
            "https://catalog.example.test");

    public String getProduct(long id) {
        try {
            return rest.get()
                    .uri("/v1/products/{id}", id)
                    .accept(MediaType.APPLICATION_JSON,
                            MediaType.parseMediaType("application/problem+json"))
                    .retrieve()
                    .body(String.class);
        } catch (RestClientResponseException ex) {
            HttpHeaders headers = ex.getResponseHeaders();
            String type = headers != null
                    && headers.getContentType() != null
                    ? headers.getContentType().toString() : "";

            ApiErrorDecoder.RemoteError error = decoder.decode(
                    ex.getStatusCode().value(),
                    type, ex.getResponseBodyAsString());
            throw new RemoteApiException(error, ex);
        }
    }
}
```

**Notes when applying:**

- This example catches **HTTP response errors**, not all Spring errors. DNS, connect, TLS, and timeout failures surface via request/transport exceptions and need separate branches.
- `retrieve()` supports custom status handlers via `onStatus(...)`, letting you normalize errors close to the call site provided body streams are properly read/released with size limits.
- `exchange(...)` provides lower-level access to the response and alters how default status handlers run. Re-test classification whenever switching APIs.
- Spring includes a `ProblemDetail` class, yet that **does not mean `RestClient` automatically translates every error body into your desired domain error**. You still must define contracts, mapping, and exception handling.
- HTTP transport, timeouts, TLS, proxies, pooling, and error-body buffering depend on `RestClient`'s request factory; verify the actual stack.

## 9. Spring WebClient: reading errors in reactive streams

`WebClient.retrieve()` emits `WebClientResponseException` for 4xx/5xx responses by default. You can extract the error body from the exception and map it to an application error using `onErrorMap`:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

public final class ReactiveCatalogClient {
    private final ApiErrorDecoder decoder = new ApiErrorDecoder();
    private final WebClient web = WebClient.create(
            "https://catalog.example.test");

    public Mono<String> getProduct(long id) {
        return web.get()
                .uri("/v1/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON,
                        MediaType.parseMediaType("application/problem+json"))
                .retrieve()
                .bodyToMono(String.class)
                .onErrorMap(WebClientResponseException.class, ex -> {
                    HttpHeaders headers = ex.getHeaders();
                    String type = headers.getContentType() != null
                            ? headers.getContentType().toString() : "";
                    ApiErrorDecoder.RemoteError error = decoder.decode(
                            ex.getStatusCode().value(),
                            type, ex.getResponseBodyAsString());
                    return new RemoteApiException(error, ex);
                });
    }
}
```

If you want to inspect **status and body** directly before deciding which responses are errors, use `exchangeToMono(...)` and consume/release the body on every branch. Remember that `Mono` executes only upon subscription. `WebClientRequestException` from connection/transport failures **differs** from `WebClientResponseException` from HTTP statuses; classify and test them separately.

With `WebClient`, configuring **`maxInMemorySize`**, codecs/connectors, and body caps is vital. Oversized error responses may behave differently from small JSON errors; never assume a full body is always available for parsing. Apply retry operators only to eligible errors after evaluating **idempotency, deadlines, and backoff**. Avoid calling `block()` on non-blocking paths.

### 9.1. One error, three ways to read the data

| Approach | Upon receiving HTTP `422` | How error body is read | Key caveats |
| --- | --- | --- | --- |
| JDK `HttpClient` | `send` normally returns `HttpResponse` | `response.body()` per `BodyHandler` | Check `statusCode()` and bound body size manually |
| Spring `RestClient.retrieve()` | Typically throws `RestClientResponseException` | `getResponseBodyAsString()`, headers, status | Do not catch and return `null`; still map errors and transport failures |
| Spring `WebClient.retrieve()` | Typically emits `WebClientResponseException` signal | Body inside exception or `exchangeToMono` | Manage propagation, cancellation, codec memory, and retry policy |

All three approaches must handle **actual HTTP status**, **media type**, **missing/malformed bodies**, **retry policies**, and **no-response failures**. Client API differences do not alter the partner's HTTP contract.

## 10. Retry-After, idempotency, and unknown-outcome errors

A Problem Details body may describe a rate-limit error:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 10

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Try again after some time"
}
```

`Retry-After` can be a **non-negative number of seconds** or an **HTTP-date**. When present and valid, clients can use it to schedule retries in combination with deadlines, attempt caps, and API policies. Never call `Thread.sleep(10000)` arbitrarily on an event loop or block synchronous threads excessively.

| Scenario | Signals from status/body/header | Handling approach |
| --- | --- | --- |
| `429` on GET | `Retry-After` and rate-limit code if present | Throttle, apply bounded backoff/jitter |
| `503` with Problem Details | Overload `type`, actual status 503 | Consider retry if operation is safe and deadline remains |
| `401` with `TOKEN_EXPIRED` body | Status, `WWW-Authenticate`, vendor code | Controlled token refresh if permitted |
| `403` with `INSUFFICIENT_SCOPE` | Insufficient permissions | Fix permissions/config; retrying verbatim is usually futile |
| `409` with `ORDER_ALREADY_PAID` | Vendor business code | Handle as domain conflict; no blind retries |
| Transaction-creating POST times out | **No reliable response** | Handle outcome unknown, idempotency, or reconciliation |
| POST receives `202` | Request accepted | Track operation per contract; do not retry POST just because it isn't done yet |

**Idempotency keys are not universal standard headers understood automatically by every API.** They work only when the server documents how keys are recognized, stored, and replayed for identical keys. Nor should you treat a correlation ID from Problem Details `instance` as a substitute for an idempotency key.

## 11. Security when reading error responses

Errors from upstream are **untrusted input** even over a successful HTTPS connection. A failing gateway, reverse proxy, or service might return messages containing internal paths, stack traces, database queries, user data, or system internals. Clients must not expose error fields verbatim.

### 11.1. Preventing leaks via detail, instance, and logs

Risks:

- `detail` may contain emails, payment info, or data created by other users.
- `instance` may contain query strings or URLs with tokens if the upstream is poorly designed.
- Vendor `message` may include stack traces, SQL, internal hostnames, or internal IDs.
- `requestId` is not guaranteed safe; if externally influenced, validate character set and length before logging.
- Headers like `Authorization`, `Cookie`, and `Proxy-Authorization` **must never be logged verbatim** during diagnostics.

Safety rule: **map errors from an allowlisted set of known codes** into user-facing messages. For unknown errors, display a neutral message alongside a validated support ID. Store investigation details in logging systems with redaction and access controls, keeping only genuinely needed fields.

### 11.2. Do not trust URLs from response bodies for follow-up calls

Problem Details `type` and `instance` are URI references. They are **not invitations** for the HTTP client to fetch them automatically.

Example response:

```json
{
  "type": "https://unknown.example.test/problem",
  "instance": "http://127.0.0.1:8080/internal/status"
}
```

Automatically issuing GET to `instance` creates **SSRF** risks or leaks credentials. If you ever need to follow a vendor-returned status/documentation URI, check **scheme, host, port, and allowlist**, and never forward tokens to another domain. In most cases, simply retain the string for classification/reconciliation.

### 11.3. JSON bodies cannot replace authorization

Never use `error.code`, `type`, or `instance` to decide what data a caller is allowed to access. Identity and permissions must be verified through auth mechanisms, validated token scopes/claims, and service policies. The HTTP client merely **receives error descriptions** and must never elevate untrusted responses into authorization sources.

## 12. Observability and diagnostics in multi-hop architectures

Example request path:

```mermaid
sequenceDiagram
    participant C as Caller / HTTP client
    participant G as Gateway
    participant U as Upstream API
    C->>G: GET /v1/orders/42 + trace context
    G->>U: Forward
    alt Business error at upstream
        U-->>G: 422 application/problem+json
        G-->>C: 422 + problem body
    else Gateway gets no response from upstream
        G-->>C: 502/504 + custom JSON or HTML
    end
```

A client may receive **the same HTTP error status with different schemas** depending on which hop generated it. For diagnostics, record:

| Attribute | Example | Usage |
| --- | --- | --- |
| Downstream name | `billing-api` | Aggregate metrics per provider |
| Method + route template | `POST /v1/invoices` | Avoid paths with personal IDs or high cardinality |
| Actual HTTP status | `422`, `429`, `503` | HTTP error metrics |
| Normalized error code | `INVALID_AMOUNT`, `RATE_LIMITED` | Track **stable** business error categories |
| Response format | `PROBLEM`, `VENDOR`, `UNSTRUCTURED` | Detect gateway schema shifts |
| Problem type | Allowlisted/normalized URI | Use as metric label only if value set is bounded |
| Correlation/trace ID | Validated `traceId`, `requestId` | Locate logs/spans; never attach per-ID metric labels |
| Retry count and latency | `attempt=2`, `p95 latency` | Detect retry amplification and congestion |
| Status mismatch | HTTP `503` yet body `status=429` | Alert on contract violations or proxy mutations |
| Decode fallback reason | missing body, invalid JSON, content-type mismatch | Monitor vendor response quality |

**Never assume a status code pinpoints the exact failing hop.** `503` may come from an overloaded upstream or a gateway with no healthy backends; `502` often involves a gateway/proxy yet still requires checking traces and access logs. `Problem Details` gives helpful descriptions, not a replacement for distributed tracing.

## 13. Testing: proving the decoder and client handle imperfect errors

A solid test suite combines unit tests for the parser, integration tests with a local HTTP server, and fault injection for no-response network errors. The goal is verifying **normalized output** and **caller actions**, not line counts.

### 13.1. Essential test matrix

| Scenario | Input response | Expectation |
| --- | --- | --- |
| Valid Problem Details | `422`, `application/problem+json`, all five fields | Read `type`, `title`, actual status, `instance`, and extensions per contract |
| Minimal Problem Details | `404`, `{}` body with proper media type | Preserve status 404; `type` defaults to `about:blank` |
| Missing `status` in body | `400` + problem JSON without status | No parse error; preserve HTTP 400 |
| Conflicting status | HTTP `503` + body `status:429` | Flag mismatch, **do not** change status to 429 |
| Wrong field type | `status:"422"` or `detail:{"x":1}` | Ignore or report schema error per policy; no crash |
| Validation extension | `invalid-params` with multiple items | Parse via dedicated schema parser if committed; bound item count |
| Vendor wrapper | `{"error":{"code":"...","message":"..."}}` | Extract code and message from proper paths |
| Vendor top level | `{"code":"...","message":"..."}` | Parse cleanly without requiring wrapper |
| Vendor array | `{"errors":[...]}` | Follow vendor schema; do not arbitrarily treat first error as everything |
| Missing Content-Type | HTTP `500` + arbitrary body | Apply policy fallback |
| Proxy HTML | HTTP `502` + `text/html` | Do not attempt JSON parse or log entire HTML |
| Malformed JSON | HTTP `429` + truncated body | No crash; preserve status and headers |
| Oversized error body | HTTP `500` + multi-MB body | Transport bounds bytes/buffer; never reads unboundedly |
| Empty 204 response | `204 No Content` | Do not invoke error decoder or JSON parser needlessly |
| 200 envelope error | `{"success":false,"error":...}` | Classify as error only when **contract** specifies |
| Valid `Retry-After` | `429` with `Retry-After: 10` | Bounded backoff; no infinite retries |
| Malformed `Retry-After` | `429` with `Retry-After: soon` | No crash; fall back to policy |
| 401 with challenge | `401` + `WWW-Authenticate` | Do not confuse with proxy 407; bounded refresh |
| Timeout after POST | Server accepts and executes, response lost | Outcome unknown; do not fabricate 500 or blindly retry |
| TLS/proxy error | No complete HTTP response | Classify as transport failure; do not fabricate problem body |
| Headers/bodies with secrets | Credential/PII test payload | Never appears verbatim in logs, traces, or error messages |

### 13.2. Unit tests for the decoder

JUnit Jupiter example (requires Jackson as in `ApiErrorDecoder` above):

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ApiErrorDecoderTest {
    private final ApiErrorDecoder decoder = new ApiErrorDecoder();

    @Test
    void readsProblemAndPreservesActualHttpStatus() {
        String body = "{"
                + "\"type\":\"https://api.example.test/problems/rate-limit\","
                + "\"title\":\"Rate limited\","
                + "\"status\":429,"
                + "\"instance\":\"/requests/req-123\""
                + "}";

        ApiErrorDecoder.RemoteError error = decoder.decode(
                503, "application/problem+json; charset=utf-8", body);

        assertEquals(503, error.httpStatus);
        assertEquals("PROBLEM", error.format);
        assertEquals(
                "https://api.example.test/problems/rate-limit",
                error.problemType);
        assertTrue(error.statusMismatch);
    }

    @Test
    void missingTypeDefaultsToAboutBlank() {
        var error = decoder.decode(
                404, "application/problem+json", "{}");

        assertEquals(404, error.httpStatus);
        assertEquals("about:blank", error.problemType);
    }

    @Test
    void parsesVendorCodeWithoutUsingMessageForLogic() {
        var error = decoder.decode(422, "application/json",
                "{\"error\":{\"code\":\"INVALID_AMOUNT\","
                + "\"message\":\"amount must be positive\"}}");

        assertEquals("VENDOR", error.format);
        assertEquals("INVALID_AMOUNT", error.stableCode);
        assertEquals("Upstream HTTP 422 (INVALID_AMOUNT)",
                error.safeMessage());
    }

    @Test
    void fallsBackForHtmlAndMalformedJson() {
        var html = decoder.decode(
                502, "text/html", "<html>gateway error</html>");
        var broken = decoder.decode(
                500, "application/problem+json", "{broken");

        assertEquals("UNSTRUCTURED", html.format);
        assertEquals(502, html.httpStatus);
        assertEquals("UNSTRUCTURED", broken.format);
        assertEquals(500, broken.httpStatus);
    }
}
```

These tests verify the **decoder algorithm**. They do not yet prove that real requests/responses traverse the transport, respect body-size caps, or trigger Spring error handlers properly.

### 13.3. Integration tests with a local HTTP server

Testing strategy:

```text
Mock HTTP server: GET /v1/orders/42
  -> 422
     Content-Type: application/problem+json
     body: {"type":".../invalid-order","status":422,...}

JDK client:
  -> receives HttpResponse with status 422
  -> ApiErrorDecoder.decode(...)
  -> RemoteApiException with httpStatus=422

RestClient:
  -> catches RestClientResponseException from retrieve()
  -> extracts status/headers/body
  -> same RemoteApiException/httpStatus=422

WebClient:
  -> receives WebClientResponseException in error signal
  -> maps asynchronously into same RemoteApiException/httpStatus=422
```

Have the server return variants in sequence:

1. Valid `application/problem+json`.
2. `application/problem+json; charset=utf-8`.
3. `application/json` with vendor schema.
4. `text/html` from a gateway.
5. `503` without a body.
6. Slow error body, reset mid-stream, and oversized body.

Verify **preserved status**, bytes downloaded, error type returned to caller, and redaction. With WebClient, also verify cancellation and confirm subscriptions do not trigger unintended duplicate requests.

## 14. Comprehensive practice exercise

An `InvoiceSync` service integrates with three providers:

- **Vendor A** returns `422 application/problem+json` with `type` `https://a.example.test/problems/invalid-invoice` and extension `invalid-params`.
- **Vendor B** returns `429 application/json` with `{"error":{"code":"TOO_MANY_REQUESTS","message":"Try later"}}` and `Retry-After: 5`.
- **Vendor C** occasionally returns `502 text/html` from a gateway, and a separate POST request resets the connection after the upstream already received the body.

**Tasks:**

1. Design a unified `RemoteError`: which fields come from status/headers, and which from the body? Which fields **must never be used as decision keys**?
2. Explain how to identify A's error type if `title` is translated into Vietnamese or English.
3. For B, describe retry conditions, attempt limits, backoff, deadline, and when `Retry-After` helps.
4. For C, explain why the `502` HTML response must not be turned into Problem Details, and why a reset after POST can be **outcome unknown**.
5. Write at least four tests: complete Problem Details, vendor schema, gateway HTML, and timeout after side effect.

**Guided solution:** A uses its published `type` as the error-type key, reading `invalid-params` strictly per A's schema. B preserves HTTP status 429, extracts the vendor code and `Retry-After`, and applies conditional retry based on method and deadline. C falls back to `UNSTRUCTURED` for the 502 HTML, while the POST reset requires idempotency/reconciliation. Never branch on `detail` or `message` because they are human-readable text.

## 15. Checklist before shipping HTTP error handling to production

- [ ] Distinguish **HTTP responses with status** from **transport failures without responses**.
- [ ] Treat the **actual HTTP status** as authoritative; flag differing `status` values inside Problem Details if present.
- [ ] Select parsers by `Content-Type`, stripping media-type parameters when matching type names.
- [ ] Understand the five standard fields (`type`, `title`, `status`, `detail`, `instance`); default `type` to `about:blank` when missing.
- [ ] Read extensions and vendor JSON strictly per verified **contract**; never assume every API shares `error.code`.
- [ ] Provide fallbacks for empty bodies, HTML, malformed JSON, truncated responses, and wrong-typed fields.
- [ ] Bound body bytes, JSON memory/depth, and metadata lengths before parsing or logging.
- [ ] Never log tokens/PII/upstream stack traces; never display raw `detail` or vendor `message` directly to users.
- [ ] Never dereference unverified `type`/`instance` or `Location` without allowlists and credential scoping.
- [ ] Combine `Retry-After` with method, idempotency, backoff, and deadline; never retry all 4xx/5xx blindly.
- [ ] For side-effecting POSTs hitting timeout/reset, model **outcome unknown** with idempotency/lookup/reconciliation.
- [ ] Normalize errors into application types, separating HTTP, transport, and business failures.
- [ ] Test against a real HTTP server for JDK, Spring RestClient, and WebClient, including network and gateway faults.
- [ ] Observability records status, format, stable code, downstream, latency, retry count, and validated correlation ID without unbounded metric labels.

**Key takeaway:** Problem Details standardizes *how problems are described*, whereas custom error JSON is dictated by each provider's contract. Regardless of how rich the body is, clients must preserve the **actual HTTP status**, inspect media types, bound ingested data, handle fallbacks, and never confuse an error response with a no-response network failure. A well-built error decoder empowers the business layer to **fix the request, report a conflict, wait, retry safely, or reconcile**, instead of relying on arbitrary upstream error messages.
