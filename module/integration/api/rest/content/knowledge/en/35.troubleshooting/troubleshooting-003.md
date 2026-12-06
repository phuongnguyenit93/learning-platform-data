# 400 Due to Binding, Invalid JSON, or Parameter Type Mismatch

## Learning Objectives

After this lesson, you will be able to:

- Diagnose `400 Bad Request` responses in REST APIs at the exact processing layer: HTTP request, mapping, JSON deserialization, parameter type conversion, binding, and Bean Validation.
- Distinguish **syntactically invalid JSON**, **valid JSON mismatched with Java types**, **missing required parameters**, **wrongly typed path/query parameters**, and **validation violations**.
- Recognize when an error should be `400` versus `404`, `405`, `406`, `413`, `415`, or `422` depending on the API contract.
- Use `curl`, DevTools, safe logs/traces, and Spring MVC exceptions to pinpoint root causes without leaking tokens, cookies, or personal data.
- Design **Problem Details** responses with stable error codes, safe messages, and `traceId`, rather than returning raw exception messages.
- Write `MockMvc` tests covering binding, deserialization, validation, and happy paths to prevent regressions when DTOs or OpenAPI contracts change.

## 1. Scenario: Same 400, Different Root Causes

Suppose an order placement REST API defines this contract:

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <test-access-token>
Content-Type: application/json
Accept: application/json

{"sku":"keyboard-01","quantity":2}
```

The API expects a non-empty `sku` and a positive integer `quantity`. All of the following invalid requests can return `400`, yet each requires a different fix:

| Invalid request | Issue category | Explanation |
| --- | --- | --- |
| `{"sku":"keyboard-01","quantity":2` | Malformed JSON syntax | Missing closing `}`; parser cannot build an object |
| `{"sku":"keyboard-01","quantity":"abc"}` | JSON type mismatch with Java | `quantity` is a string that cannot convert to `Integer` |
| `{"sku":"keyboard-01","quantity":0}` | Bean Validation | JSON parses successfully; `@Min(1)` is violated |
| `{"sku":"","quantity":2}` | Bean Validation | `@NotBlank` rejects empty string |
| `{"sku":"keyboard-01"}` | Missing business-required field | If DTO uses `Integer` + `@NotNull`, validation fails; behavior differs if DTO uses primitive `int` |
| `GET /api/orders/{id}?limit=abc` | Query parameter conversion failure | `limit` is declared as `Integer` or `int` |
| `GET /api/orders/not-a-uuid` | Path variable conversion failure | Controller declares `@PathVariable UUID id` |

**Do not treat every `400` as "bad JSON".** Identify **which request** failed, **which layer** rejected it, and **which contract rule** was violated. Fixing the wrong layer has consequences: removing `@Valid` to avoid 400 lets bad data enter business logic; converting every error to 500 hides client mistakes and distorts dashboards.

## 2. Request Lifecycle in a Spring REST API

Visualize a request flowing through the layers:

```mermaid
flowchart TD
    A["Client / curl / Browser"] --> B["Proxy / Gateway / WAF"]
    B --> C["Servlet container / Spring Security"]
    C --> D{"Match handler by URI + method"}
    D -- "No match" --> N["404 / 405 ... depending on case"]
    D -- "Match" --> E["Read headers, query, path, body"]
    E --> F{"Valid JSON & Content-Type?"}
    F -- "No" --> J["400 or 415"]
    F -- "Yes" --> G{"Binding / type conversion succeeds?"}
    G -- "No" --> K["400"]
    G -- "Yes" --> H{"Validation & business rules pass?"}
    H -- "No" --> L["400 / 422 / 409 per contract"]
    H -- "Yes" --> M["Service and build response"]
```

This is a mental model, **not the strict execution order** of every filter and resolver. For example, Spring Security may return `401` or `403` before the request reaches the controller; a gateway may return `400` for an invalid request line or header. Spring MVC also checks media types during handler selection; many exceptions are translated into responses by `HandlerExceptionResolver` or `@ControllerAdvice`.

A concise diagnostic checklist:

1. **Who generated the response?** Gateway, WAF, Servlet container, or Spring application? Check response headers, trace/correlation ID, and logs at each layer.
2. **Did it match an endpoint?** Do URI, HTTP method, and `Content-Type` match the contract?
3. **Did the failure happen before calling the service?** If controller/service never ran, check argument resolvers, Jackson, conversion, and validation.
4. **Is there an application error code?** Use `code`/`type` in Problem Details to distinguish `INVALID_JSON_BODY`, `INVALID_PARAMETER_TYPE`, `MISSING_PARAMETER`, and `VALIDATION_FAILED`.
5. **Reproduce with a minimal request** using dummy data and compare against the happy path, instead of prematurely changing status codes for all errors.

## 3. Distinguishing 400 from Neighboring HTTP Codes

| Code | Common meaning | REST API example |
| --- | --- | --- |
| `400 Bad Request` | Request syntax, framing, or input parameters cannot be processed | Malformed JSON; query `limit=abc`; unparseable UUID |
| `401 Unauthorized` | Lacks valid authentication | Missing/expired Bearer token, wrong scheme |
| `403 Forbidden` | Authenticated or identified, but not permitted | Missing scope, unauthorized to read another tenant's order |
| `404 Not Found` | Resource/handler not found, or server chooses not to reveal existence | Wrong URI, order does not exist |
| `405 Method Not Allowed` | URI has a handler, but requested HTTP method is not supported | `PATCH` on a route declaring only `GET` |
| `406 Not Acceptable` | Cannot produce a representation matching `Accept` | Client only accepts a media type the API cannot produce |
| `409 Conflict` | Conflicts with current resource state | Reusing an `Idempotency-Key` with a different payload |
| `413 Content Too Large` | Request body exceeds configured limit | Upload exceeds size limit |
| `415 Unsupported Media Type` | Server does not support the body's `Content-Type` | Sending `text/plain` to an endpoint with `consumes=application/json` |
| `422 Unprocessable Content` | Syntax/media type understood, but content cannot be processed under business rules | Quantity exceeds purchase limit, if API specifies `422` |
| `500 Internal Server Error` | Unexpected server failure | Null dereference, DB/config error, unhandled exception |

**There is no mandatory rule that every Bean Validation error must return `422`.** Spring MVC typically returns `400` for `@Valid @RequestBody` and some method validation errors; another API might choose `422` for semantic business errors per contract. What matters is **consistency across behavior, OpenAPI, tests, and documentation**.

`400` must not replace `401/403` for auth failures; nor should validation errors become `500` simply because an exception was thrown. Note that actual status codes can vary by Spring version, handler style, and custom configuration.

## 4. Four Input Stages Prone to 400

### 4.1. Syntactically Invalid JSON: Jackson Cannot Deserialize

Example missing a comma and closing brace:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{"sku":"keyboard-01" "quantity":2
```

Jackson cannot read the JSON. In Spring MVC with `@RequestBody`, the failure is typically wrapped in `HttpMessageNotReadableException`, potentially caused by `JsonParseException`. The default response code is usually `400`.

Fixed example:

```json
{"sku":"keyboard-01","quantity":2}
```

How to diagnose: resend the **exact body bytes**, confirm `Content-Type: application/json`, check syntax with a JSON parser, and compare the failure offset. Do not inspect only the JavaScript object prior to serialization: bugs can come from manual string concatenation, double-encoded JSON, truncated bodies, or wrong character encoding.

### 4.2. Valid JSON That Mismatches the DTO Type

Suppose the DTO is:

```java
record CreateOrderRequest(String sku, Integer quantity) {}
```

Request:

```json
{"sku":"keyboard-01","quantity":"abc"}
```

This is **valid JSON**. However, `"abc"` cannot convert to an integer for `quantity`; the exception can be `MismatchedInputException`/`InvalidFormatException` wrapped inside `HttpMessageNotReadableException` depending on the deserialization path and Jackson version.

Some Jackson configurations coerce numeric strings like `"2"` into `2`; stricter configurations reject coercion. **Never rely on undocumented implicit coercion.** Clients should follow the OpenAPI `type: integer` contract by sending a JSON number:

```json
{"sku":"keyboard-01","quantity":2}
```

Similar cases: a `LocalDate` field receiving an invalid date format, an unrecognized enum value, an invalid UUID string in the body, swapped object/list shapes, numbers overflowing `Integer`, or malformed nested objects. The JSON parser can tokenize the text, yet **mapping to Java types** fails.

### 4.3. Wrongly Typed Query, Path, and Header Parameters

Controller example:

```java
@GetMapping("/api/orders/{id}")
OrderView getOrder(
        @PathVariable UUID id,
        @RequestParam Integer limit) {
    // ...
}
```

Requests:

```http
GET /api/orders/not-a-uuid?limit=10 HTTP/1.1
GET /api/orders/11111111-1111-1111-1111-111111111111?limit=abc HTTP/1.1
GET /api/orders/11111111-1111-1111-1111-111111111111 HTTP/1.1
```

- `id=not-a-uuid`: `ConversionService` cannot convert to `UUID`, typically throwing `MethodArgumentTypeMismatchException` → `400`.
- `limit=abc`: value cannot convert to `Integer` → `400`.
- Missing `limit`: `MissingServletRequestParameterException` → `400` because `@RequestParam` is required by default.
- `@RequestHeader("X-Requested-Version") Integer version` can also fail on invalid header type; a missing required header raises its own exception.

Do not confuse **wrong path variable type** with **unmatched route**: `/api/orders/not-a-uuid` can match template `/api/orders/{id}` and then fail conversion. In another setup with a numeric/UUID regex constraint on the route mapping itself, the path might fail to match and return `404`. Inspect both method signatures and routing configuration.

For dates:

```java
@GetMapping("/api/orders")
List<OrderView> list(
        @RequestParam
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate from) {
    // ...
}
```

`from=2026-11-18` matches ISO date format; `from=18/11/2026` typically fails to parse under this configuration and yields `400`. Document the exact format in OpenAPI/docs and query examples. Decimal separators (comma vs. dot) and URL encoding must also be specified; never let the frontend implicitly format parameters using the user's machine locale when the API expects a machine-readable format.

### 4.4. Bean Validation: Parsed Successfully, Invalid Values

DTO:

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

record CreateOrderRequest(
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}
```

Controller uses:

```java
@PostMapping("/api/orders")
ResponseEntity<OrderView> create(
        @Valid @RequestBody CreateOrderRequest request) {
    // ...
}
```

Request `{"sku":"","quantity":0}` deserializes into the DTO, but violates `@NotBlank` and `@Min(1)`. With standard Spring MVC Bean Validation, this can produce `MethodArgumentNotValidException` and a `400` response.

Sending `{"sku":"keyboard-01"}` leaves `quantity` as `null`, caught by `@NotNull`. Using `Integer` distinguishes an omitted field from `0`; using primitive `int` can leave an absent field defaulted to `0`, making error messages less clear. Understand your Jackson, constructor, and validation behavior; `@NotNull` on a primitive does not behave the same way as on a wrapper type.

For method parameter validation (`@Min` directly on `@RequestParam` or `@PathVariable`), the exception may be `HandlerMethodValidationException` in modern Spring Framework or a proxy-based validation mechanism in other setups. **Do not catch just one exception type and assume all validation errors are covered.**

### 4.5. Empty JSON, Wrong Field Names, and Jackson Configuration

Common cases:

- Required `@RequestBody` with an empty body: can trigger `HttpMessageNotReadableException` → `400`.
- Client sends `quantityValue` while DTO declares `quantity`: depending on Jackson settings, unknown properties may be ignored or fail; if ignored, `quantity` becomes `null` and is caught by `@NotNull`.
- Backend enables `FAIL_ON_UNKNOWN_PROPERTIES`: extra fields fail deserialization and return `400`. Never assume a fixed default across all apps, as Spring Boot and `ObjectMapper` can be customized.
- Client sends a JSON string containing JSON text, e.g. `"{\"sku\":\"x\"}"`, instead of a JSON object: valid JSON, but the root token does not match the DTO type.
- API requires `application/json` while client sends `multipart/form-data` or `text/plain`: check `415` first rather than attributing everything to `400`.

**Diagnostic rule:** inspect the exception class and root cause safely on the server, then classify into syntax error, mapping/coercion error, missing parameter, or validation failure. Never include raw exceptions or sensitive payloads in client responses.

## 5. Runbook: Systematically Reproducing 400

Do not start by editing code. First collect **secret-free evidence**:

| What to record | Why it helps | Security note |
| --- | --- | --- |
| UTC timestamp, environment, API version | Correlate deployments/config changes | Do not use user hostnames as search keys unnecessarily |
| HTTP method and route template | Confirm request reached the right endpoint | Avoid logging raw URLs containing tokens or PII in query strings |
| `Content-Type` and `Accept` | Distinguish `400` from `415/406` | Do not collect all headers |
| HTTP status and stable error code | Tell parse, binding, and validation apart | Never return raw exception messages |
| Server-issued trace ID / request ID | Correlate frontend, gateway, and Spring | Do not blindly trust client-supplied `X-Request-Id` |
| Invalid input category | E.g., "query limit is not an integer" | Do not log raw values if potentially sensitive |
| Failure layer | Gateway, security filter, MVC, or service | Apply access control and retention policies to logs |

### 5.1. Build a Minimal Successful Request

The commands below illustrate a **local/test API** without production credentials:

```bash
BASE="http://localhost:8080"

  # Valid JSON, matching types.
curl -i --silent --show-error \
  -X POST "$BASE/api/orders" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  --data-binary '{"sku":"keyboard-01","quantity":2}'
```

If the endpoint enforces security, pass test credentials according to the implemented auth mechanism. Never put real tokens in examples, test fixtures, shared shell history, or support logs. These commands use Bash/POSIX quoting; on **Windows PowerShell**, invoke `curl.exe` to avoid the Windows PowerShell 5.1 alias and adjust quoting/JSON escaping for your shell.

A successful response might look like:

```http
HTTP/1.1 201 Created
Location: /api/orders/11111111-1111-1111-1111-111111111111
Content-Type: application/json

{"id":"11111111-1111-1111-1111-111111111111","status":"PENDING"}
```

If even the baseline request returns `400`, check the actual contract, auth, routing, filters, and running version before analyzing malformed JSON.

### 5.2. Change Only One Variable at a Time

```bash
  # (A) Invalid JSON syntax: missing closing }.
curl -i --silent --show-error \
  -X POST "$BASE/api/orders" \
  -H "Content-Type: application/json" \
  --data-binary '{"sku":"keyboard-01","quantity":2'

  # (B) Valid JSON, but quantity is a string that cannot parse to int.
curl -i --silent --show-error \
  -X POST "$BASE/api/orders" \
  -H "Content-Type: application/json" \
  --data-binary '{"sku":"keyboard-01","quantity":"abc"}'

  # (C) Parses and maps, but violates @Min(1).
curl -i --silent --show-error \
  -X POST "$BASE/api/orders" \
  -H "Content-Type: application/json" \
  --data-binary '{"sku":"keyboard-01","quantity":0}'

  # (D) Query parameter cannot convert to Integer.
curl -i --silent --show-error \
  "$BASE/api/orders/11111111-1111-1111-1111-111111111111?limit=abc"

  # (E) Missing required query parameter.
curl -i --silent --show-error \
  "$BASE/api/orders/11111111-1111-1111-1111-111111111111"
```

When comparing responses, check `status`, `Content-Type: application/problem+json`, and `code` in the body together. If all errors return a generic "Invalid request" message, server-side traces/logs categorized by exception type remain essential for diagnosis.

### 5.3. Do Not Overlook Content-Type/Accept and Request Bytes

A very common mistake:

```bash
  # MISSING JSON Content-Type: curl -d sends form-urlencoded by default.
curl -i -X POST "$BASE/api/orders" \
  -d '{"sku":"keyboard-01","quantity":2}'
```

For a controller declaring `consumes = application/json`, this request is usually rejected with `415 Unsupported Media Type`. Fix it:

```bash
curl -i -X POST "$BASE/api/orders" \
  -H "Content-Type: application/json" \
  --data-binary '{"sku":"keyboard-01","quantity":2}'
```

`Content-Type` describes the representation **sent by the client**; `Accept` describes the representation **the client wants back**. Changing `Accept` will not fix a malformed JSON body. Changing `Content-Type` to JSON will not turn invalid JSON syntax into valid JSON.

In browser DevTools → Network, check:

1. URL/method, request headers (avoid copying credentials externally), and the exact serialized payload sent.
2. Whether `Content-Type` is JSON and `Accept` matches the response.
3. Status, Problem Details body, and trace ID; check whether a separate `OPTIONS` preflight failed.
4. How JavaScript serializes the body: `JSON.stringify(data)` or passing a raw object/`FormData`? With `FormData`, never set the multipart boundary manually.
5. Query URL encoding: dates, spaces, percent signs, special characters, and how the client builds the path.

**Protect data while debugging:** `curl -v` and full wire logging can print `Authorization`, `Cookie`, bodies, and personal data. Use dummy data in test environments when verbose mode is needed, and redact before sharing. Never enable full request-body logging in production just to investigate a `400`.

## 6. Spring MVC Example with an Explicit Input Contract

Java 17+ / Spring Boot 3.x / Spring Framework 6.x example with Jakarta Validation:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.net.URI;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

record CreateOrderRequest(
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}

record CreatedOrder(UUID id, String status) {}

@RestController
@RequestMapping("/api/orders")
class OrdersDemoController {

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<CreatedOrder> create(
            @Valid @RequestBody CreateOrderRequest request) {

        UUID id = UUID.randomUUID();
        CreatedOrder result = new CreatedOrder(id, "PENDING");
        return ResponseEntity.created(
            URI.create("/api/orders/" + id)
        ).body(result);
    }

    @GetMapping("/{id}")
    ResponseEntity<Map<String, Object>> find(
            @PathVariable UUID id,
            @RequestParam Integer limit) {
        return ResponseEntity.ok(Map.of(
            "id", id.toString(),
            "limit", limit
        ));
    }
}
```

This is a **mock controller focused on input handling**; it has no repository, auth, owner/tenant authorization, or real order logic. Do not copy it straight into production. In a real project, `CreateOrderRequest` and the OpenAPI schema must jointly define required fields, types, bounds, and semantics; `OrdersDemoController` is a test endpoint with no payment side effects.

Key principles:

- `@Valid @RequestBody` triggers DTO validation when a Bean Validation provider is configured (e.g., `spring-boot-starter-validation`).
- `@NotBlank` ensures non-whitespace strings; `@NotNull` catches missing/null numeric fields; `@Min` enforces lower bounds.
- `@RequestParam Integer limit` is required by default; omitting it fails before entering the method body. For optional params, use `required = false`/`Optional` or a controlled `defaultValue`.
- `@PathVariable UUID id` converts before the method is invoked.
- `consumes = application/json` separates incompatible media types from JSON parse failures, typically returning `415`.

**Do not fix 400 errors by loosening all types to `String` or removing validators.** If multiple input formats must genuinely be supported, design an explicit parser/DTO and document the rules; that is a contract change requiring tests and API docs.

## 7. Standardizing 400 Responses with Problem Details

Modern Spring Framework provides `ProblemDetail` to represent HTTP API errors per RFC 9457. Response goals:

- Correct HTTP status; `status` in the body matches `400`.
- Stable `type` and `code` for machine clients; safe, clear `detail` without leaking raw input or stack traces.
- Optional `traceId` issued by the tracing backend, never copied blindly from an unverified client header.
- Never echo bodies, bearer tokens, cookies, account numbers, emails, or raw `exception.getMessage()`.

Example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-json-body",
  "title": "Invalid request",
  "status": 400,
  "detail": "JSON body is invalid or does not match the required structure.",
  "code": "INVALID_JSON_BODY",
  "traceId": "1b628167f4a54e50bc3e6f8d469313cc"
}
```

`type`, `title`, `status`, and `detail` belong to the Problem Details model; `code` and `traceId` are **API-defined extensions**, not mandatory RFC fields. If no valid trace ID is available, omit that field. A `type` URI should point to documentation explaining the error category, never a URL containing per-request personal data.

### 7.1. `@RestControllerAdvice` for Common Failures

```java
import java.net.URI;
import org.slf4j.MDC;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice
class ApiBadRequestAdvice {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> unreadable(
            HttpMessageNotReadableException ignored) {
        return badRequest(
            "INVALID_JSON_BODY",
            "JSON body is invalid or does not match the required structure.");
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    ResponseEntity<ProblemDetail> wrongParameterType(
            MethodArgumentTypeMismatchException ignored) {
        return badRequest(
            "INVALID_PARAMETER_TYPE",
            "Path or query parameter does not match a supported type.");
    }

    @ExceptionHandler(MissingServletRequestParameterException.class)
    ResponseEntity<ProblemDetail> missingParameter(
            MissingServletRequestParameterException ignored) {
        return badRequest(
            "MISSING_PARAMETER",
            "Missing required query parameter.");
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidBody(
            MethodArgumentNotValidException ignored) {
        return badRequest(
            "VALIDATION_FAILED",
            "Input data does not satisfy validation rules.");
    }

    private ResponseEntity<ProblemDetail> badRequest(
            String code, String detail) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST, detail);
        problem.setType(URI.create(
            "https://api.example.com/problems/" +
                code.toLowerCase(java.util.Locale.ROOT)
                    .replace('_', '-')));
        problem.setTitle("Invalid request");
        problem.setProperty("code", code);

        String traceId = MDC.get("traceId");
        if (traceId != null && !traceId.isBlank()) {
            problem.setProperty("traceId", traceId);
        }

        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }
}
```

This avoids exposing raw exception text to prevent information disclosure. `MDC.get("traceId")` depends on actual tracing integration and thread context; if tracing is absent, omit `traceId` rather than trusting a client-sent ID. Error codes and URLs are **illustrative conventions**—use your system's real public domain.

**Limitations of this sample:** it handles a selected subset of exceptions for teaching diagnostics and **does not cover every binding/method validation failure**. Spring Framework 6.1+ includes `HandlerMethodValidationException`; missing `@RequestHeader`, specialized parameter binding errors, form/model attribute conversion failures, `NoHandlerFoundException`, and media-type errors require separate policies. Never add `@ExceptionHandler(Exception.class)` to force **all errors** to 400, as that hides authorization errors and genuine server failures.

If your project already uses `ResponseEntityExceptionHandler` or another advice, check **exception handler precedence** to prevent conflicts. Override signatures, behavior, and Spring Boot's Problem Details properties vary by version; verify against your project version before copying code into production.

### 7.2. Should You Return Invalid Field Names?

For input forms, clients may want to know whether `sku` or `quantity` failed. You may return an **allowlisted list of field names**, for instance:

```json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Invalid request",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "code": "VALIDATION_FAILED",
  "invalidFields": ["sku", "quantity"]
}
```

However, never return `FieldError.getRejectedValue()` for passwords, OTPs, tokens, or PII. Never interpolate raw messages from custom validators/providers into responses if those messages could echo user input. In multilingual systems, clients should localize UI messages using `code`/field codes rather than parsing `detail`.

## 8. MockMvc Testing: Keep Error Codes Stable Across DTO Changes

Example using Spring Boot Test, Spring MVC Test, and JUnit Jupiter with the controller and advice above:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.startsWith;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@WebMvcTest(OrdersDemoController.class)
@Import(ApiBadRequestAdvice.class)
@AutoConfigureMockMvc(addFilters = false)
class RequestInputContractTest {
    @Autowired MockMvc mvc;

    @Test
    void malformedJsonReturns400() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"keyboard-01\",\"quantity\":2"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_JSON_BODY"))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON));
    }

    @Test
    void incompatibleJsonTypeReturns400() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"keyboard-01\",\"quantity\":\"abc\"}"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_JSON_BODY"));
    }

    @Test
    void invalidBeanValidationReturns400() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"\",\"quantity\":0}"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
    }

    @Test
    void missingDtoFieldIsValidationError() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"keyboard-01\"}"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
    }

    @Test
    void wrongQueryTypeReturns400() throws Exception {
        mvc.perform(get("/api/orders/" +
                "11111111-1111-1111-1111-111111111111")
                .param("limit", "abc"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                .value("INVALID_PARAMETER_TYPE"));
    }

    @Test
    void missingQueryParameterReturns400() throws Exception {
        mvc.perform(get("/api/orders/" +
                "11111111-1111-1111-1111-111111111111"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("MISSING_PARAMETER"));
    }

    @Test
    void wrongPathUuidReturns400() throws Exception {
        mvc.perform(get("/api/orders/not-a-uuid")
                .param("limit", "10"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                .value("INVALID_PARAMETER_TYPE"));
    }

    @Test
    void unsupportedMediaTypeIs415Not400() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.TEXT_PLAIN)
                .content("{\"sku\":\"keyboard-01\",\"quantity\":2}"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void validBodyStillCreatesResource() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"keyboard-01\",\"quantity\":2}"))
            .andExpect(status().isCreated())
            .andExpect(header().string("Location",
                startsWith("/api/orders/")))
            .andExpect(jsonPath("$.status").value("PENDING"));
    }
}
```

**Requirements to run:** Java 17+, Spring Boot 3.x, `spring-boot-starter-web`, `spring-boot-starter-validation`, `spring-boot-starter-test`, plus appropriate configuration if Spring Security is present. In this test, `addFilters = false` **limits the test scope solely to MVC binding/validation**; never copy this setting into production or assume these tests verify authentication, authorization, or CSRF. Maintain separate security/integration tests with the full filter chain enabled and valid test credentials.

If the application uses `ResponseEntityExceptionHandler` instead of the illustrative advice, align expected `code` values with the real contract. Re-run tests when upgrading Spring/Jackson because exception names, coercion, and argument validation handling can change. The goal is not "everything returns 400", but **accurately separating failure categories** and keeping the response contract stable for clients.

### Testing Beyond the Happy Path

In addition to the matrix above, add cases tailored to your API:

| Test case | Expected behavior |
| --- | --- |
| Empty body when `@RequestBody` is required | `400` per contract, service not called |
| `quantity=null` | Caught by `@NotNull` |
| `quantity=-1` | Caught by `@Min(1)` |
| `quantity=2147483648` | Exceeds `Integer` range; controlled mapping error |
| `sku` contains only whitespace | Caught by `@NotBlank` |
| Body is a JSON array instead of an object | Deserialization error when DTO expects object |
| Nested JSON with wrong type | Safe message, payload not echoed |
| Query date in wrong format | `400` in conversion category |
| Missing required header | Status/error code per contract |
| Unknown fields in JSON | Follows documented Jackson policy |
| Body exceeds proxy/server limit | `413` or receiving layer's limit status, not confused with validation |
| Valid JSON and parameters | Happy path still succeeds after adding advice |

Use **dummy test data** and a canary marker to ensure `Authorization`/`Cookie`/sensitive fields never leak into error responses or telemetry. Never use `detail` to echo exact invalid values sent by the client.

## 9. Distinguishing Gateway 400s from Application 400s

A `400` can be returned **before the request ever touches Spring MVC**:

- Proxy/server rejects an invalid request line or header.
- URL contains disallowed characters, oversized headers, or non-compliant encoding.
- WAF blocks patterns deemed dangerous.
- Reverse proxy or load balancer rejects request framing per configuration.
- Spring Security HTTP firewall rejects malformed requests before the controller; exact status depends on handler/filter setup.

In these cases, `@RestControllerAdvice` **will not necessarily catch the error**, because it occurs outside the controller pipeline.

### Layered Inspection Model

```mermaid
flowchart TD
    A["Client sees 400"] --> B{"Application trace/logs present?"}
    B -- "No" --> P["Check gateway, WAF, container, routing, request framing"]
    B -- "Yes" --> C{"Which exception type?"}
    C -- "HttpMessageNotReadable" --> J["Check JSON bytes, media type, DTO mapping"]
    C -- "MethodArgumentTypeMismatch" --> T["Check path/query/header type & encoding"]
    C -- "MissingServletRequestParameter" --> M["Check required/defaultValue parameters"]
    C -- "MethodArgumentNotValid" --> V["Check Bean Validation, nested @Valid"]
    C -- "Other" --> O["Check method validation, advice, security, and custom contract"]
```

**Absence of application logs alone does not prove the gateway caused the error**: log sampling, missing trace propagation, gaps in error-path logging, or pre-interceptor filters may explain it. Correlate structured access logs across gateway and servlet using trace ID and timestamp. Do not expose raw full requests for troubleshooting.

A `400` with `Content-Type: text/html` from a proxy when the API normally emits `application/problem+json` is a **clue** that another layer responded; it is not absolute proof since proxies can also be configured to return JSON. Confirm via logs/metrics along the actual path.

### A 400 That Only Happens in the Browser

If `curl` works while the frontend fails:

- Compare the JSON payload the frontend **actually sends**, not just the in-memory state object.
- Check `JSON.stringify`, `Content-Type` header, and whether `fetch` sends `FormData` or an empty body.
- Compare path/query encoding and locale-dependent number/date formatting.
- Check whether `undefined` in JS omits a field from JSON; `null` is a JSON value, unlike an omitted key.
- Inspect `OPTIONS`/CORS preflight separately. A CORS failure can prevent JavaScript from reading a response, yet **CORS does not mean** the backend rejected JSON with `400`.

If the problem started after upgrading an SDK or frontend, inspect DTO/client serialization and the backend OpenAPI version. An older client may send fields or formats the new server no longer accepts; that is a **compatibility issue** to evaluate rather than merely "bad input".

## 10. Safe Observability for 400 Errors

An operationally sufficient event:

```json
{
  "event": "http.request.rejected",
  "method": "POST",
  "route": "/api/orders",
  "status": 400,
  "code": "INVALID_JSON_BODY",
  "trace_id": "1b628167f4a54e50bc3e6f8d469313cc"
}
```

**Never log** raw `Authorization`, cookies, request bodies, queries with PII, emails, card numbers, or full `exception.getMessage()`. With Jackson exceptions, debug messages may contain raw source snippets, field names, or byte offsets; restrict those to access-controlled diagnostic channels if truly needed, rather than standard logs.

Recommended metrics:

| Metric | Approved labels | Purpose |
| --- | --- | --- |
| Total requests by status | Method, route template, status class | Detect `400` spikes per endpoint |
| 400 errors by cause | `code` enum such as `INVALID_JSON_BODY`/`VALIDATION_FAILED` | Tell DTO changes apart from client input mistakes |
| Rejected request latency | Route, status, error enum | Spot requests consuming high resources before rejection |
| Error rate by API version | Normalized version | Identify older client versions causing errors |

Avoid putting `userId`, raw paths, tokens, or parameter values in metric labels, as doing so leaks data and explodes cardinality. When `400` rates spike after a deploy, compare **release timestamps + OpenAPI/DTO diffs + exception categories**, and prioritize fixing contract drift or SDK serialization bugs if present.

### Fix Verification Criteria

An issue is truly resolved only when:

1. Valid requests succeed, without disabling validation globally.
2. Invalid requests continue to be rejected with the **right status/error code** and zero side effects.
3. Logs/traces are sufficient to categorize failures without leaking raw inputs or credentials.
4. OpenAPI, SDKs, `curl` examples, and backend share the exact same contract.
5. Regression tests run in CI to prevent recurrence across Spring/Jackson upgrades.

## 11. Typical Diagnostic Cases

### Case A — `quantity` Looks Numeric Yet Still Returns 400

Client sends:

```json
{"sku":"keyboard-01","quantity":"2"}
```

Server expects `Integer`. Under Jackson config A, `"2"` might coerce to a number; under strict config B, the request fails. Do not debug this by claiming "numeric strings are always valid". Fix the client to send:

```json
{"sku":"keyboard-01","quantity":2}
```

And use OpenAPI `type: integer` alongside contract tests to lock down the chosen behavior.

### Case B — JSON Is Valid, Yet the Service Is Never Called

Payload:

```json
{"sku":"keyboard-01","quantity":0}
```

Jackson deserializes successfully; `@Min(1)` rejects before entering the controller method body. A breakpoint in the service not firing is **expected**. Check `MethodArgumentNotValidException` and the `VALIDATION_FAILED` response instead of rushing to debug the repository or transactions.

### Case C — Client Changes Date Formatting and Only Production Fails

Local frontend sends `from=2026-11-18`; on another browser/locale it sends `from=18%2F11%2F2026`. The server uses `@DateTimeFormat(iso = ISO.DATE) LocalDate`, accepting only ISO dates. Fix the client serializer to emit `YYYY-MM-DD`, document the contract, and test across locales. Never build queries using locale-dependent `Date.toString()`.

### Case D — 400 Changes After Upgrading Spring Boot

An older endpoint validates query parameter `limit` with annotations, while the exception handler only catches `MethodArgumentNotValidException`. After a framework upgrade, method parameter validation errors take another handler path and the JSON response structure changes. Check `HandlerMethodValidationException` or the version's proxy validation exception, and update centralized advice and tests. **Never handle this by forcing every exception to return 400**, which masks server and security errors.

### Case E — Gateway Returns HTML 400 and Controller Logs Are Empty

A request with malformed URL encoding or headers is rejected by the proxy/WAF. `ApiBadRequestAdvice` never runs. Compare responses through the proxy vs. an authorized internal test path, correlate layered access logs/traces, and inspect gateway rules and header limits. Changing the app controller alone will not fix failures occurring before MVC.

## 12. Practice Exercises

**Exercise 1 — Classify Root Causes.** Given a controller taking `@RequestParam Integer page` and `@Valid @RequestBody CreateOrderRequest`, predict the failure layer, typical exception, HTTP status, and fix for each request: JSON missing `}`, `quantity:"abc"`, `quantity:0`, `page=abc`, missing `page`, and `Content-Type: text/plain`.

**Exercise 2 — Design Error Contracts.** Write three `application/problem+json` responses for `INVALID_JSON_BODY`, `INVALID_PARAMETER_TYPE`, and `VALIDATION_FAILED`. Include status, title, detail, code, and traceId if available; never echo tokens, Cookies, bodies, or rejected values. Explain why machine clients should inspect `code` rather than parsing `detail`.

**Exercise 3 — Spring MVC / MockMvc.** Using `OrdersDemoController` and `ApiBadRequestAdvice`, write tests for 4 invalid requests and 1 valid request. Add `@NotNull`, `@Min`, and nested `@Valid` and prove validation runs. Disable `spring-boot-starter-validation` in an isolated test setup and explain why behavior changes.

**Exercise 4 — URLs and Date Queries.** Endpoint `GET /api/orders?from=...` accepts ISO `LocalDate`. Test `from=2026-11-18`, `from=18/11/2026`, and URL-encoded queries. Explain the difference between URL encoding and date formatting; write unit/integration tests independent of frontend locale.

**Exercise 5 — Post-Deploy Investigation.** After a release, `http.response.status=400` spikes on `POST /api/orders`. Outline an investigation sequence: gateway/controller ownership, error codes, exception classes, DTO/OpenAPI diffs, canary payloads in tests, patching, and CI regressions—without enabling raw body/header logging in production.

**Exercise 6 — Differentiate Status Codes.** Write scenarios and status codes for: invalid JSON syntax, wrong media type, oversized body, missing resource, missing scope, idempotency conflict, and business validation failure. Explain why returning `400` for all of them provides insufficient information to integrators.

### Self-Assessment Questions

Can you answer clearly: **Who returned the 400? Did it fail at parsing, binding/conversion, or validation? How does it differ from 415 and 422?** If a Java DTO changes, why must OpenAPI and client serializers be checked? When an exception occurs, can you give the client structured errors without leaking sensitive request data? And do you have tests proving both invalid and valid cases behave properly?

## References

- [RFC 9110 — HTTP Semantics (400, 415, 422)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [Spring Framework — MVC Annotated Controllers](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller.html)
- [Spring Framework — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Jakarta Bean Validation Specification](https://jakarta.ee/specifications/bean-validation/)
- [Jackson — Databind](https://github.com/FasterXML/jackson-databind)
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
