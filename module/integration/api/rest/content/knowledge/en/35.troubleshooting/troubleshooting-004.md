# 406 and 415 Due to Accept, Content-Type, or Converters

> **Chapter:** Troubleshooting  
> **Module:** **INTEGRATION_API_REST** — learn to design REST APIs around resources, URIs, HTTP methods, and status codes; build explicit data contracts; practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.
>
> **Core scenario:** Against the exact same endpoint, requests from `curl`, Postman, and a frontend can receive HTTP `200`, `406 Not Acceptable`, or `415 Unsupported Media Type` solely due to differences in **content negotiation headers**, **request body types**, or **message converter configuration**. Fixing it properly means verifying **what the client wants to receive**, **what the client is sending**, and **which formats the server can actually read/write** — never randomly changing status codes or opening up all media types.

## 1. Learning Outcomes and Running Failure Case

After this lesson, learners will be able to:

1. Accurately distinguish `Accept`, `Content-Type`, `Content-Encoding`, `produces`, `consumes`, and the role of HTTP message converters.
2. Explain common causes of `406` and `415`, and distinguish them from `400`, `422`, `405`, `413`, `401`, `403`, and browser CORS errors.
3. Reproduce errors with `curl`/DevTools, observing response status, headers, body, and trace IDs step by step without changing multiple variables at once.
4. Inspect Spring MVC configuration: `@RequestBody`, `@RequestMapping(consumes/produces)`, Jackson, `HttpMessageConverter`, error handling, and custom registered converters.
5. Write MockMvc tests for success, 406, 415, and malformed JSON cases, alongside OpenAPI/consumer contract tests.
6. Apply fixes without weakening authentication, authorization, validation, body size limits, or browser security policies.

### 1.1. One API, Three Requests

Suppose an API only **accepts JSON and returns JSON**:

```http
POST /v1/media-demo/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Authorization: Bearer <test-token>

{"sku":"SKU-1008","quantity":2}
```

Response:

```http
HTTP/1.1 201 Created
Location: /v1/media-demo/orders/ord-demo-1
Content-Type: application/json

{"id":"ord-demo-1","status":"NEW"}
```

If the client sends a **JSON body labeled as plain text**:

```http
POST /v1/media-demo/orders HTTP/1.1
Content-Type: text/plain
Accept: application/json

{"sku":"SKU-1008","quantity":2}
```

The server can return:

```http
HTTP/1.1 415 Unsupported Media Type
Accept: application/json
```

If the client requests **only XML for the response**, while the API only provides JSON:

```http
GET /v1/media-demo/orders/ord-1001 HTTP/1.1
Accept: application/xml
```

The server can return:

```http
HTTP/1.1 406 Not Acceptable
Vary: Accept
```

**Key takeaway:** request `Content-Type` states **what format is being sent up**, whereas `Accept` states **what response format the client accepts**. Both headers sit in the *same request* but govern **opposite directions**. On a successful response, the response's `Content-Type` tells the client **what format the server actually returned**.

## 2. Map of Headers and Status Codes

| Header or attribute | Direction | Meaning | When incompatible |
|---|---|---|---|
| `Content-Type: application/json` | Request → server | Request body is JSON. | Can return `415` if server does not support the media type for this operation; broken JSON after accepting media type is typically `400`. |
| `Accept: application/json` | Request → server | Client wants a JSON response. | Can return `406` when no suitable representation exists. |
| `Content-Type: application/json` | Server → client | Actual representation in the response is JSON. | Client must parse per content type/schema rather than assuming from 200 status. |
| `Content-Encoding: gzip` | Request or response | Bytes are encoded/compressed with a specific coding. | Unsupported request content coding can also yield `415` under HTTP semantics. |
| `Accept-Encoding: gzip` | Request → server | Client wants/allows the specified content coding. | Not synonymous with `Accept` for media types; behavior depends on server and contract. |
| `Accept-Language: vi` | Request → server | Preferred language of representation. | Does not cause 406 by default in every Spring REST API. |
| `produces="application/json"` | Spring MVC mapping | Operation commits to a JSON response representation. | XML-only `Accept` can be rejected with `406` before entering the controller. |
| `consumes="application/json"` | Spring MVC mapping | Operation accepts JSON request content type. | `text/plain` `Content-Type` can be rejected with `415` before reading JSON. |

Under HTTP, `406 Not Acceptable` indicates the server cannot find a representation matching the client's content negotiation criteria and is unwilling to serve an unsuitable default representation. `415 Unsupported Media Type` indicates the server refuses to accept the request content format for the target resource/method; the cause may be media type or content coding.

**Do not flip their meanings:** 406 does **not** mean the request body is missing fields; 415 does **not** mean the API cannot produce a JSON response.

### 2.1. What Makes Up a Media Type?

A media type has the form:

```text
type/subtype; parameter=value
```

Examples:

- `application/json` — JSON.
- `application/problem+json` — Problem Details represented in JSON.
- `application/xml`, `text/plain` — XML and plain text.
- `application/x-www-form-urlencoded` — URL-encoded form data.
- `multipart/form-data; boundary=----WebKitFormBoundary...` — multipart, requiring a matching boundary to parse.
- `application/vnd.example.order+json` — vendor media type with `+json` structured syntax suffix.
- `application/json; charset=UTF-8` — JSON with an encoding parameter.

Serializing a Java object to JSON **does not mean** every media type containing `json` automatically matches a mapping. Spring checks media types at **two levels**: the mapping's `consumes/produces` conditions and the converter's `canRead/canWrite` capability for the Java class + media type.

### 2.2. `Accept` with Quality Weights `q`

Clients can list multiple preferences:

```http
Accept: application/xml;q=0.9, application/json;q=0.5
```

The client **prefers XML**, yet **still accepts JSON** at lower quality. A JSON-only API can respond with `200 application/json`; it is **not** a 406 just because XML appears first.

Variants:

| `Accept` | Practical meaning when provider only returns JSON |
|---|---|
| No `Accept` header | In content negotiation terms, no media type restriction; JSON can be selected. |
| `Accept: */*` | Accepts any media type; JSON can be selected. |
| `Accept: application/json` | JSON matches. |
| `Accept: application/xml, application/json;q=0.4` | JSON still matches if XML is unavailable. |
| `Accept: application/xml` | JSON is not in the acceptable list; typically 406. |
| `Accept: application/json;q=0` | JSON explicitly unacceptable (q=0) unless another rule permits it; check specificity and precedence per RFC. |
| `Accept: application/problem+json` | Not automatically equivalent to `application/json` for success responses. |

In practice, `fetch` may send `Accept: */*` if unspecified; browser navigation sends `Accept` covering HTML, images, and wildcards; HTTP libraries and generated SDKs have different defaults. **Always inspect the actual request headers** instead of guessing from JavaScript call sites.

### 2.3. Content Negotiation Is Not Data Conversion

A valid `Content-Type: application/json` does not guarantee the body can be parsed. After accepting the media type, further steps follow:

1. Are the raw bytes valid for the charset/content coding?
2. Is the JSON syntactically valid?
3. Can Jackson deserialize it into the DTO?
4. Do validation and contract rules pass?
5. Do business rules and authorization permit the operation?

Each layer can produce its own error:

```text
Unsupported media type         -> 415
Matching media type, bad JSON  -> 400 (typically)
DTO parsed, @Valid fails       -> 400 (typically in Spring MVC)
Payload parsed, business fails -> 400/409/422 per contract
Unauthenticated / unauthorized -> 401/403
No acceptable representation   -> 406
Runtime serializer/config error-> possibly 5xx, not 406 by default
```

`422 Unprocessable Content` may fit when syntax and media type are valid, yet the instructions in the payload cannot be processed semantically. Do not arbitrarily change all Bean Validation errors from `400` to `422` without defining a contract.

## 3. Handler Selection and Converters in Spring MVC

### 3.1. Two Processing Directions in the Request Lifecycle

```mermaid
flowchart TD
    A["HTTP request"] --> B["Security / CORS / gateway checks"]
    B --> C["Handler mapping: path + method + consumes/produces"]
    C --> D{"Request Content-Type matches?"}
    D -->|No| E["415 Unsupported Media Type"]
    D -->|Yes| F{"Request body converter canRead?"}
    F -->|No| E
    F -->|Yes| G["Deserialize @RequestBody"]
    G --> H{"Valid JSON / DTO?"}
    H -->|No| I["400 Bad Request (typically)"]
    H -->|Yes| J["Controller + service"]
    J --> K{"Accept matches and converter canWrite?"}
    K -->|No| L["406 Not Acceptable (negotiation failure)"]
    K -->|Yes| M["Serialize response + Content-Type"]
    M --> N["HTTP response"]
```

This is a conceptual model, **not the exact invocation order in every Spring Framework version**. Spring may evaluate `consumes`/`produces` during handler selection before entering the method. When multiple mappings share a path with different `consumes/produces`, handler selection chooses the best matching mapping.

With error handlers, filters/gateways, and failing converters, the final status can differ from the diagram. Diagnose using `resolvedException` logs and actual responses, not stack traces alone.

### 3.2. What Is a Converter?

`HttpMessageConverter<T>` in Spring MVC reads and writes HTTP message bodies for specific Java types and media types. Examples:

| Component | Typically handles | Notes |
|---|---|---|
| `MappingJackson2HttpMessageConverter` | Java object ↔ JSON | Requires Jackson; defaults typically cover `application/json` and `application/*+json` at the converter level. |
| `StringHttpMessageConverter` | `String` and text media types | Returning `String` from a controller takes a different converter than a JSON DTO. |
| `ByteArrayHttpMessageConverter` | `byte[]` and various binary media types | Do not assume returning bytes produces JSON. |
| `ResourceHttpMessageConverter` | File/resource responses | Binary/download contracts differ from JSON. |
| `FormHttpMessageConverter` and multipart components | URL-encoded forms and multipart forms via appropriate paths | `@RequestPart`/`MultipartResolver` have distinct rules; do not conflate multipart with JSON DTOs. |
| Corresponding XML converter | XML if configured and dependencies are present | Not every Boot project can read/write XML by default. |

With `spring-boot-starter-web` and Jackson on the classpath, Spring Boot automatically registers suitable JSON converters. However, a project's `WebMvcConfigurer`, `@EnableWebMvc`, custom converters, or custom `ObjectMapper` can alter that list or behavior.

**Two separate conditions must both hold:**

- `@PostMapping(consumes = "application/json")` only permits the media type at the **mapping** level.
- A converter must still report `canRead(CreateOrderRequest.class, application/json)`.

Likewise, `@GetMapping(produces = "application/json")` does not guarantee a DTO can serialize to JSON if Jackson/custom converters were removed or encounter an unserializable type. If message writing fails mid-stream, the result can be `500` or a connection failure—**there is no rule that every serialization error becomes 406**.

### 3.3. `@RequestBody`, `@RequestPart`, and `@ModelAttribute` Differ

- `@RequestBody` on a DTO with `Content-Type: application/json` normally goes through the JSON converter.
- `@RequestParam`/`@ModelAttribute` bind query/form fields; they do not inherently require a JSON converter.
- `@RequestPart` for a JSON part inside a multipart request uses **that part's** content type, while multipart parsing requires a valid boundary and configuration.
- `@RequestBody String` can read `text/plain`, which does not mean a JSON DTO controller accepts `text/plain`.
- Methods without a request body, such as `GET /orders/{id}`, typically do not need a `Content-Type` header; do not assume an unusual header on GET triggers 415.

### 3.4. When `@EnableWebMvc` or Custom Converters Cause Regressions

Anti-pattern example:

```java
@Configuration
@EnableWebMvc
class FullMvcControl {
    // From here, the project takes over broad MVC configuration;
    // do not add this just to "fix a 406".
}
```

In Spring Boot, `@EnableWebMvc` takes over MVC configuration broadly and can disable many convenient auto-configurations. Depending on version/config, converters, formatters, resource handling, and error behavior may change.

Common configuration pitfalls:

- Overwriting the converter list instead of extending it, dropping the Jackson JSON converter.
- Registering a custom converter ahead of Jackson with overly broad `canWrite`, producing the wrong `Content-Type`.
- Changing a controller return type from a DTO to `String` while still expecting DTO JSON serialization.
- Having an XML library present in one environment but missing in another.
- Declaring `consumes/produces` on both class and method levels, narrowing the effective media types unexpectedly.
- A `ResponseBodyAdvice` mutating the body into a type incompatible with the already-selected converter.

The right fix is to **verify dependencies, registered converters, and actual request mappings**, then adjust configuration narrowly. Never delete all `consumes` and `produces` just to "let every request in".

## 4. Building a Sample API with Java 17+ / Spring Boot 3

The example below uses Java records, Spring MVC, and Bean Validation. Its purpose is testing content negotiation, **not a production backend**: data is stored in memory with no auth or durable transactions. Production requires Spring Security, object-level authorization, persistence, idempotency, limits, and logging.

### 4.1. Minimal Dependencies

```kotlin
// build.gradle.kts - illustrative; versions managed by Spring Boot BOM
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

`spring-boot-starter-web` brings in Spring MVC and Jackson JSON under standard configuration; `starter-validation` enables `@Valid`/Jakarta Validation on DTOs in Boot.

### 4.2. Controller with Explicit `consumes` and `produces`

Keep controller and records in the same package; this is an illustrative Java file:

```java
package example.orders.media;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record CreateOrderRequest(
    @NotBlank String sku,
    @Min(1) @Max(100) int quantity
) {}

record OrderResponse(String id, String status) {}

@RestController
@RequestMapping("/v1/media-demo")
class MediaNegotiationDemoController {
    private final AtomicLong sequence = new AtomicLong();
    private final ConcurrentMap<String, OrderResponse> orders =
        new ConcurrentHashMap<>();

    MediaNegotiationDemoController() {
        orders.put("ord-1001", new OrderResponse("ord-1001", "PAID"));
    }

    @GetMapping(path = "/orders/{id}",
                produces = MediaType.APPLICATION_JSON_VALUE)
    OrderResponse get(@PathVariable String id) {
        OrderResponse found = orders.get(id);
        if (found == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        return found;
    }

    @PostMapping(path = "/orders",
                 consumes = MediaType.APPLICATION_JSON_VALUE,
                 produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest body) {

        String id = "ord-demo-" + sequence.incrementAndGet();
        OrderResponse created = new OrderResponse(id, "NEW");
        orders.put(id, created);

        return ResponseEntity
            .created(URI.create("/v1/media-demo/orders/" + id))
            .body(created);
    }
}
```

**Accurate explanation:**

- `GET` specifies `produces` because it reads no body and only negotiates the response representation.
- `POST` specifies `consumes/produces` because it both reads a request body and returns a JSON response.
- `@RequestBody` invokes a converter to read the body; `@Valid` checks constraints after deserialization.
- `ResponseEntity.created(...)` returns `201`, `Location`, and a JSON body when accepted by the client.
- `GET` can query records created in the demo, though data is lost on restart and there is no production concurrency/persistence model.
- If `Accept` demands XML only, GET/POST is rejected by `produces` or response writing, rather than "trying to emit XML regardless of contract".
- If `Content-Type` does not match JSON on POST, the request is rejected before the controller runs; no order side effect occurs.
- In a real API, `POST` must validate Bearer tokens, creation permissions, idempotency, and quotas **before saving**; never remove security while troubleshooting media types.

### 4.3. Control HTTP Requests

**Valid GET:**

```bash
curl -i 'http://localhost:8080/v1/media-demo/orders/ord-1001' \
  -H 'Accept: application/json'
```

**GET accepting multiple formats (JSON still allowed):**

```bash
curl -i 'http://localhost:8080/v1/media-demo/orders/ord-1001' \
  -H 'Accept: application/xml;q=0.9, application/json;q=0.5'
```

**GET causing 406 when only XML is accepted:**

```bash
curl -i 'http://localhost:8080/v1/media-demo/orders/ord-1001' \
  -H 'Accept: application/xml'
```

**POST with valid media type, returning 201:**

```bash
curl -i -X POST 'http://localhost:8080/v1/media-demo/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"sku":"SKU-1008","quantity":2}'
```

**POST causing 415 due to wrong Content-Type:**

```bash
curl -i -X POST 'http://localhost:8080/v1/media-demo/orders' \
  -H 'Content-Type: text/plain' \
  -H 'Accept: application/json' \
  --data '{"sku":"SKU-1008","quantity":2}'
```

**POST with broken JSON body, valid media type — typically 400:**

```bash
curl -i -X POST 'http://localhost:8080/v1/media-demo/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"sku": "SKU-1008", "quantity": }'
```

**POST with valid Content-Type but XML-only Accept — 406:**

```bash
curl -i -X POST 'http://localhost:8080/v1/media-demo/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/xml' \
  --data '{"sku":"SKU-1008","quantity":2}'
```

In the last POST example, Spring can check `produces` during handler mapping, so no order is created. **However, never rely on a "bad Accept" to prevent side effects** in general: if serialization fails *after* a business action commits, the client can still receive an error even though state changed. Real POST endpoints require idempotency.

**On Windows PowerShell 5.1:** `curl` may be an alias for `Invoke-WebRequest` with different syntax than Bash `curl`; use `curl.exe` or standard PowerShell commands when reproducing. Do not obscure redirect, TLS, or proxy differences during comparison.

## 5. Diagnostic Matrix for 406, 415, and Commonly Confused Errors

| Symptom | Possible explanation | Evidence to look for | Where to fix? |
|---|---|---|---|
| `GET` with `Accept: application/xml` returns 406; JSON GET returns 200 | API only `produces: application/json`. | Request `Accept`, mapping `produces`, response `Vary` if present. | Client accepts JSON, or provider supports XML **intentionally**. |
| `POST` JSON body with `Content-Type: text/plain` returns 415 | Mapping/converter only accepts JSON. | Request `Content-Type`, `consumes`, converter `canRead`. | Client sends right media type; do not silently parse JSON from text/plain. |
| `POST` sends valid JSON but omits Content-Type | `consumes` may fail to match; converter doesn't know how to read. | Raw request, whether header is present. | Set `Content-Type: application/json`. |
| Valid JSON Content-Type with broken syntax returns 400 | Parser accepts media type, but body fails. | `HttpMessageNotReadableException`, secret-scrubbed logs. | Fix JSON syntax or DTO mapping. |
| Valid JSON fails Bean Validation with 400 | `@Valid` constraints fail. | Validation field errors, Problem Details code. | Fix input data or contract; do not change media type. |
| Valid Accept and Content-Type yet still 406 | Missing/incompatible write converter, mapping variant, error path. | Registered converters, return type, `produces`, handler/error logs. | Check `canWrite`/types/mapping/handlers; don't guess from status alone. |
| Client requests XML, XML converter on classpath, still 406 | `produces` restricts to JSON despite XML converter. | Compare mapping conditions with converter list. | Pick right contract; add XML to `produces` if truly promised. |
| Custom `+json` request returns 415 | `consumes=application/json` does not match vendor media type. | Exact Content-Type and mapper. | Declare supported media types explicitly; verify schema/version. |
| Multipart upload returns 415 | Server expects JSON while client sends multipart, or vice versa. | `consumes`, `boundary`, `@RequestPart`/`@RequestBody`. | Use proper multipart contract and parser; don't blindly alter Content-Type. |
| File upload returns 413 | Body too large, not 415. | Proxy/Servlet limits, upload size. | Reduce file or use proper upload protocol; keep size caps. |
| `OPTIONS` fails, browser reports CORS | Browser blocks sending/reading real request. | DevTools preflight status/CORS headers. | CORS/security/gateway, not "fixing" via Accept. |
| Wrong method on `GET` returns 405 | Method unsupported for resource. | Method, `Allow` header, route. | Call right method/route; don't alter Content-Type. |
| Client sees 406 behind gateway, direct backend returns 200 | Proxy/WAF or header transformation differs. | Raw headers/status per hop, request ID. | Gateway/WAF routing/policy, not just controller. |
| Content-Type `application/json` yet response is HTML login | Redirect/session/auth or error rendering mismatch. | Redirect chain, `Location`, response body/media type. | Fix auth handling; do not treat HTML as JSON. |

### 5.1. Why Not Use a Quick Blanket "Trick"?

Dangerous workarounds:

- **Adding `produces = "*/*"`** to make 406 vanish: makes the API promise formats it cannot serialize and yields unpredictable responses.
- **Removing `consumes` so DTOs accept any body**: converters still have limits, malformed contracts slip into other branches, and attack surface widens.
- **Manually reading the request `InputStream` and parsing everything as JSON**: bypasses content types, size bounds, parser constraints, and standard observability.
- **Catching all exceptions and returning HTTP 200**: hides failures from clients, breaking monitoring, retries, and REST semantics.
- **Forcing a JSON body on every 406**, even when the client only accepts XML: can trigger a secondary negotiation failure and mask the original cause.
- **Setting wildcard CORS** on browser errors: fails to address 406/415 and risks credential-exposure flaws.
- **Disabling Spring Security/CSRF** just to reach the controller: weakens security while the media-type bug remains.

## 6. Step-by-Step Investigation Process — No Guessing

### Step 1 — Capture the Actual Request and Response

Collect from DevTools Network, proxy access logs, and request IDs:

- Method, scheme, host, port, **post-rewrite** path, and status at each hop.
- Exact `Accept` sent (including `q` and wildcards).
- Request `Content-Type` and **actual body bytes** (never copy secrets/PII into tickets).
- `Content-Encoding` and `Transfer-Encoding` if present.
- Response `Content-Type`, `Vary`, `Allow`, `Location`, `WWW-Authenticate`, and error type.
- Matched controller/handler, `consumes`/`produces`, converter used, or exception class.
- Presence of TLS/redirects, gateway, CORS preflight, WAF, compression, or custom serializers.

Never put real Bearer tokens, cookies, or idempotency keys in bug reports. Capture redacted schemas/samples, controlled hashes/fingerprints, and request IDs for log correlation.

### Step 2 — Change Exactly One Header at a Time

With the same URI/credentials, test:

1. `Accept: application/json`, `Content-Type: application/json` → observe 2xx.
2. Keep body, change **only** `Accept: application/xml` → observe 406.
3. Restore `Accept: application/json`, change **only** `Content-Type: text/plain` → observe 415.
4. Restore both headers, break JSON syntax in body → observe 400.

**Avoid changing both headers simultaneously.** A request with both wrong `Accept` and wrong `Content-Type` may fail at different checks depending on mapping/exception resolution. Do not deduce general rules from a doubly-invalid test.

### Step 3 — Reproduce with `curl` Along the Same Network Path

Run `curl -i` without auto-following redirects first, to see the initial status/`Location`. Use `-v` to inspect actual outgoing headers if needed, scrubbing secrets before saving logs.

If `curl` runs **on the server** while the frontend runs **on a client browser**, results can differ due to hostname/DNS/TLS/proxies and auth/cookies. Testing only curl GET when the frontend fails on POST makes "it works in curl" meaningless.

### Step 4 — Identify Which Layer Returned 406/415

Common sources:

| Layer | Signal | What to inspect |
|---|---|---|
| Ingress/WAF/API Gateway | Request never reaches app, or status changes when calling service directly. | Gateway logs, routing rules, request ID, header rewrites/validation. |
| Spring handler mapping | Handler not selected due to `consumes/produces`. | Mapping info and exception media type. |
| Argument resolver / read converter | Mapping matches, but `@RequestBody` cannot be read. | Converter list, DTO type, Content-Type, body/encoding. |
| Jackson deserialization | JSON syntax or mapping error. | `HttpMessageNotReadableException` and secret-scrubbed cause. |
| Spring write converter | No converter `canWrite` matches Java type + Accept. | Return type, converters, produces, chosen media type. |
| Exception handler | Business error, yet advice tries to serialize unacceptable ProblemDetail media type. | Error resolver, error representation, request Accept. |
| Browser policy | Request never leaves browser or JS cannot read response. | Console CORS/CSP/mixed content, OPTIONS. |
| Client parsing | Server returns 200/JSON but JS calls `response.text()` or parses wrongly. | Response body/Content-Type and parsing code. |

### Step 5 — Observe Converters with Bounded Logging

In dev/test, you can enable relevant Spring MVC loggers at `DEBUG`:

```yaml
logging:
  level:
    org.springframework.web.servlet.mvc.method.annotation: DEBUG
    org.springframework.web.servlet.mvc.condition: DEBUG
    org.springframework.http.converter: DEBUG
```

Logger names and detail depend on the Spring Framework version, and no single logger guarantees printing the entire converter selection path. Never turn on global `TRACE` or log request bodies, bearer tokens, or session cookies in production just to "see clearly". Prefer structured fields: request ID, route template, method, status, request media type, bounded-length Accept, exception class, and error code.

If Actuator `mappings` is available in a secured environment, you can inspect registered mappings; **never** expose `/actuator/mappings` publicly just to debug 415.

### Step 6 — Fix Only with Evidence

- Client sends wrong `Content-Type`: fix client SDK, frontend `fetch`/Axios, or OpenAPI generated client.
- Server `consumes` narrower than contract: open only the published media types and test serialization/parsing; avoid wildcards.
- Wrong `Accept`: fix client `Accept`, or deliberately add a new representation with converter and contract tests.
- Missing converter: add exact dependency/config, verify JSON mapper, Java type support, and integration tests.
- Error mapping breaks negotiation: fix advice so it does not attempt to serialize an unacceptable body.
- Gateway rewrites/drops headers: fix the gateway and test from outside in, rather than arbitrarily editing controllers.
- HTTP is right yet browser fails: inspect CORS/CSRF/cookies/CSP separately.

## 7. Spring: Diagnosing 406 Responses and 415 Requests by Exception

Common Spring MVC exceptions include:

- `HttpMediaTypeNotAcceptableException` — no representation satisfies content negotiation, typically yielding `406`.
- `HttpMediaTypeNotSupportedException` — request media type unsupported, typically yielding `415`.
- `HttpMessageNotReadableException` — request body entered reading but failed parsing/mapping, typically yielding `400`.
- `MethodArgumentNotValidException` — DTO read successfully, Bean Validation failed, typically `400` in default Spring MVC.

Never assume **every** 406/415 comes from these exceptions: gateways or libraries outside MVC can return the same status codes.

### 7.1. Returning Media-Type Errors Without Causing a Converter Loop

For a JSON-only API, a simple way to avoid a secondary failure on the 406 path is **returning a bodyless 406** (or if actively advertising supported formats, ensuring that body is also negotiable).

```java
package example.orders.media;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotAcceptableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class MediaNegotiationAdvice {

    @ExceptionHandler(HttpMediaTypeNotAcceptableException.class)
    ResponseEntity<Void> notAcceptable(
            HttpMediaTypeNotAcceptableException ex) {

        // Do not try to serialize application/problem+json if the client
        // explicitly insisted on accepting only application/xml.
        return ResponseEntity.status(HttpStatus.NOT_ACCEPTABLE)
            .header(HttpHeaders.VARY, HttpHeaders.ACCEPT)
            .build();
    }

    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    ResponseEntity<Void> unsupported(
            HttpMediaTypeNotSupportedException ex) {

        // An Accept header in a 415 response can advertise supported
        // request media types for this resource (RFC 9110).
        // Here the demo controller only accepts JSON.
        return ResponseEntity.status(HttpStatus.UNSUPPORTED_MEDIA_TYPE)
            .header(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
            .build();
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<Void> badJson(HttpMessageNotReadableException ex) {
        return ResponseEntity.badRequest().build();
    }
}
```

**Scope of this example:** The 415 handler sets `Accept: application/json` because **all body-reading operations in the demo** accept JSON. In multi-endpoint APIs supporting varied media types, **do not hardcode this header globally**: determine supported media types per route/resource or use Spring's appropriate defaults. `415` can also stem from content coding, where `Accept-Encoding` (rather than `Accept`) applies. Never claim `Accept` is always returned on every `415`.

If the project standardizes errors on **RFC 9457 Problem Details**:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Accept: application/json

{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Unsupported request format",
  "status": 415
}
```

Emit an `application/problem+json` body only when **the error representation is acceptable** to the client/contract or backed by a tested error-handling policy. `Accept: application/json` does **not automatically imply** the client accepts every `application/*+json` type. That is why the simple advice above uses bodyless 406/415 instead of triggering a second negotiation conflict.

### 7.2. Preserving Semantics in Security and Error Layers

Never write:

```java
@ExceptionHandler(Exception.class)
ResponseEntity<String> everything(Exception ex) {
    return ResponseEntity.ok("something went wrong");
}
```

This turns `415`, `406`, `400`, `401`/`403`, or 5xx into HTTP `200`, breaking contracts and misdirecting retries. When extending `ResponseEntityExceptionHandler`, override its built-in handlers using **signatures matching your Spring Framework version**, avoiding duplicate `@ExceptionHandler` methods for the same exception inside one advice that cause ambiguity.

Similarly, auth filters can return 401/403 **before** controllers or exception advice run; CORS preflight can be handled prior to media negotiation. Keep error handling at the right layer and never assume `@RestControllerAdvice` sees every gateway or security failure.

## 8. Consumer-Side: curl, Fetch, Axios, and Generated Clients

### 8.1. Sending JSON Properly with Fetch

```javascript
async function createOrder(accessToken) {
  const response = await fetch("/v1/media-demo/orders", {
    method: "POST",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Content-Type": "application/json",
      "Accept": "application/json"
    },
    body: JSON.stringify({ sku: "SKU-1008", quantity: 2 })
  });

  if (!response.ok) {
    // When CORS permits, 406/415 are readable HTTP responses.
    throw new Error("API returned HTTP " + response.status);
  }
  return await response.json();
}
```

Never manually set `Content-Type: multipart/form-data` when passing `FormData`: the browser must generate the matching `boundary`. Using `FormData` against a JSON-only endpoint is a **contract mismatch**; changing `Accept` will not fix 415.

### 8.2. Two Headers Often Mis-Copied

**Wrong:**

```javascript
await fetch("/v1/media-demo/orders", {
  method: "POST",
  headers: {
    "Accept": "application/json",
    "Content-Type": "text/plain"
  },
  body: JSON.stringify({ sku: "SKU-1008", quantity: 2 })
});
```

Even though `JSON.stringify` produces valid JSON text, `Content-Type: text/plain` tells the server the body is **not** JSON. When mapped with `consumes=application/json`, rejecting with 415 follows the contract.

**Also wrong against a JSON-only API:**

```javascript
await fetch("/v1/media-demo/orders/ord-1001", {
  headers: { "Accept": "application/xml" }
});
```

Without an XML representation, the server can return 406. Switch to `Accept: application/json` when the client parses JSON.

### 8.3. Axios, Postman, and Generated Clients

- Axios may auto-set `Accept` and `Content-Type` depending on payload/version; custom interceptors or wrappers may also override them.
- Postman may populate headers from "raw JSON" dropdowns; always check **actual sent Headers**.
- OpenAPI-generated SDKs normally derive `Accept` from response content and `Content-Type` from `requestBody` content. If the OpenAPI spec is stale or out of sync with endpoint changes, the SDK sends wrong headers even though calling code looks "right" for the old SDK.
- Browsers enforce SOP/CORS; succeeding in Postman does not prove the frontend can read the response. Conversely, an HTTP `415` from the server is a **real error** after the browser successfully sent the request over the wire.
- A frontend calling a same-origin proxy route may have `Content-Type` injected, headers normalized, or requests redirected by the proxy; check **both browser and server sides**.

### 8.4. JSON Requests Don't Trigger Preflight by Themselves — Content-Type Changes the Browser Flow

A cross-origin `POST` with `Content-Type: application/json` typically triggers a CORS preflight, whereas a `POST` with a CORS-safelisted content type and no custom headers can go straight through. Thus, when a browser fails before sending POST:

1. Check DevTools for an `OPTIONS` request.
2. If preflight fails, fix CORS/gateway/security so `OPTIONS` is handled properly.
3. If preflight succeeds and POST returns 415, fix `Content-Type`/contract or converters on **POST**.
4. If POST returns 415 without CORS headers, JS may report a "CORS error" and hide the status; server logs and the Network tab separate these two **coexisting issues**.

Never enable `Access-Control-Allow-Origin: *` for cookie-credentialed requests, and never disable CSRF just to let a request reach the controller.

## 9. Vendor Media Types, Versioning, XML, Multipart, and PATCH

### 9.1. Vendor JSON and Structured Suffixes

Suppose the client sends:

```http
Content-Type: application/vnd.example.order-v2+json
Accept: application/vnd.example.order-v2+json
```

Jackson's converter can understand some `application/*+json` types, yet a controller declaring `consumes=application/json` or `produces=application/json` may still **not match** the vendor media type. Two clear policies exist:

- **Unsupported vendor type:** return `415` on request or `406` on response, and document official media types in OpenAPI.
- **Supported:** publish the media type, schema version, and corresponding `consumes/produces` mappings, and test v2 serialization and compatibility.

Never switch to `*/*` to "open up versioning" without tests. The `+json` suffix only indicates representation syntax, **not semantic or domain version compatibility**.

### 9.2. APIs Supporting Both JSON and XML

True XML support requires:

1. Adding an appropriate XML converter/library, such as Jackson XML on the classpath under dependency management.
2. Java models serializable/deserializable in both formats; annotations and element wrapping may differ.
3. `@GetMapping(produces = {"application/json","application/xml"})` when the contract promises both.
4. Testing specific `Accept`, wildcards, quality factors, response `Content-Type`, and `Vary: Accept` when one URL selects among multiple representations.
5. Matching security, cache keys/`Vary`, error representations, and OpenAPI response content.

Annotation example:

```java
@GetMapping(
    path = "/orders/{id}",
    produces = {
        MediaType.APPLICATION_JSON_VALUE,
        MediaType.APPLICATION_XML_VALUE
    }
)
OrderResponse get(@PathVariable String id) {
    return orders.findVisibleById(id);
}
```

This is an **illustrative snippet**, not a complete XML implementation. Without a compatible XML converter installed, adding `produces=application/xml` alone will not make the service emit XML. Even having a converter reporting `canWrite` does not prove the XML schema matches the contract.

### 9.3. Multipart: Request Content-Type vs. Per-Part Content-Type

Upload request:

```http
POST /v1/uploads HTTP/1.1
Content-Type: multipart/form-data; boundary=----demoBoundary
Accept: application/json

------demoBoundary
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"description":"Product image"}
------demoBoundary
Content-Disposition: form-data; name="file"; filename="photo.png"
Content-Type: image/png

<binary-data>
------demoBoundary--
```

Here:

- The overall request uses `multipart/form-data; boundary=...`.
- The `metadata` part has `Content-Type: application/json`, handled by the converter matching `@RequestPart`.
- The `file` part has an image media type, requiring magic-byte checks, size limits, scanning, and quarantine.
- A missing boundary causes parser/binding errors, which should not always be labeled 415.
- If the controller endpoint only specifies `consumes=application/json` while the client sends multipart, 415 is right.

**Warning:** Never parse multipart manually with regex or buffer whole bodies in RAM "to support multipart"; use proper parsers and upload limits at the right layer, as converters and multipart carry memory/disk exhaustion risks.

### 9.4. PATCH Uses Media Types with Distinct Semantics

An API may support:

- `application/json-patch+json` per JSON Patch (RFC 6902).
- `application/merge-patch+json` per JSON Merge Patch (RFC 7396).

Both share JSON syntax yet **have different semantics**, and neither is automatically equivalent to `application/json` for `PATCH`. Publish `consumes` and the patch-application logic explicitly, validate field-level permissions, and enforce idempotency/ETag/`If-Match` when needed.

HTTP `Accept-Patch` can appear in responses (e.g., `OPTIONS`) to advertise supported patch media types; it differs from request `Accept` and from `Accept` in a 415 response hinting request media types.

## 10. OpenAPI Contract: Explicitly Document Request and Response Media Types

A concise OpenAPI 3.1 spec for the demo API:

```yaml
openapi: 3.1.0
info:
  title: Media Negotiation Demo API
  version: 1.0.0
paths:
  /v1/media-demo/orders:
    post:
      operationId: createOrder
      summary: Create sample order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [sku, quantity]
              properties:
                sku:
                  type: string
                  minLength: 1
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 100
      responses:
        "201":
          description: Created
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400":
          description: Invalid JSON or input
        "406":
          description: No acceptable response representation
        "415":
          description: Unsupported request media type
  /v1/media-demo/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "404":
          description: Not found
        "406":
          description: No acceptable response representation
components:
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [NEW, PAID]
```

OpenAPI `requestBody.content.application/json` specifies **the media type the client must send**; `responses.201.content.application/json` specifies **the representation the client can receive**. When a generated client sends the wrong Accept/Content-Type, inspect **the source OpenAPI spec and SDK version** first. Changing `consumes/produces` on a service without updating OpenAPI creates contract drift.

**Contract tests** should verify wire-level requests/responses against a real provider, not just validate YAML. Green consumer mock tests do not prove real converters work in production.

### 10.1. Caching and `Vary: Accept` When Supporting Multiple Representations

If the same URL can return JSON or XML based on `Accept`, shared caches must separate variants. A suitable response may include:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
ETag: "order-1001-json-v3"
```

ETags and cache keys must never mix representations or tenant/authorization contexts. If JSON and XML differ in bytes, ETags for each representation must follow validator semantics; never blindly reuse one strong ETag across two different byte payloads.

When an API always returns JSON regardless of matching `Accept`, `Vary: Accept` may be unnecessary on fixed success responses, though a 406 path may still set it if responses genuinely vary with `Accept`. Verify actual caching policy instead of adding `Vary` everywhere mechanically.

## 11. MockMvc: Testing Media Types as a Contract

The test suite below focuses on the **Spring MVC content negotiation layer**, not real JWTs, CSRF, or cluster networking. With Spring Boot 3 + `spring-boot-starter-test`, filters are disabled in this test scope to isolate media types.

```java
package example.orders.media;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(MediaNegotiationDemoController.class)
@Import(MediaNegotiationAdvice.class)
@AutoConfigureMockMvc(addFilters = false) // Isolate media type tests only.
class MediaNegotiationContractTest {
    @Autowired MockMvc mvc;

    @Test
    void getJsonAccepted() throws Exception {
        mvc.perform(get("/v1/media-demo/orders/ord-1001")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value("ord-1001"))
            .andExpect(jsonPath("$.status").value("PAID"));
    }

    @Test
    void getXmlOnlyIsNotAcceptable() throws Exception {
        mvc.perform(get("/v1/media-demo/orders/ord-1001")
                .accept(MediaType.APPLICATION_XML))
            .andExpect(status().isNotAcceptable());
    }

    @Test
    void getWildcardAcceptCanReceiveJson() throws Exception {
        mvc.perform(get("/v1/media-demo/orders/ord-1001")
                .accept(MediaType.ALL))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON));
    }

    @Test
    void postJsonCreatesResource() throws Exception {
        mvc.perform(post("/v1/media-demo/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-1008","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().exists("Location"))
            .andExpect(jsonPath("$.status").value("NEW"));
    }

    @Test
    void postTextPlainBodyIsUnsupported() throws Exception {
        mvc.perform(post("/v1/media-demo/orders")
                .contentType(MediaType.TEXT_PLAIN)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-1008","quantity":2}
                    """))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void postJsonWithOnlyXmlAcceptIsNotAcceptable() throws Exception {
        mvc.perform(post("/v1/media-demo/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_XML)
                .content("""
                    {"sku":"SKU-1008","quantity":2}
                    """))
            .andExpect(status().isNotAcceptable());
    }

    @Test
    void postInvalidJsonIsBadRequestNotUnsupportedMedia() throws Exception {
        mvc.perform(post("/v1/media-demo/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-1008","quantity":}
                    """))
            .andExpect(status().isBadRequest());
    }

    @Test
    void postValidJsonWithInvalidQuantityIsBadRequest()
            throws Exception {
        mvc.perform(post("/v1/media-demo/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-1008","quantity":0}
                    """))
            .andExpect(status().isBadRequest());
    }
}
```

**What this test proves:** Within the Spring MVC configuration spun up for the sample controller, path/method/`consumes`/`produces` and converters behave per contract. With `@RestControllerAdvice`, tests can also assert `Accept` on 415 or `Vary` on 406; avoid asserting default error text that varies by version.

**What this test does not prove:** Real security filters, real JWTs, gateway rewrites, CORS preflight, HTTP/2, TLS, browser behavior, and cluster deployment. Supplement with `@SpringBootTest(webEnvironment = RANDOM_PORT)` using a real HTTP client, security integration tests with a proper JWT decoder/JWKS, and E2E browser tests for cross-origin frontends.

### 11.1. Additional DTO/Converter Checks

| Check | Why it matters |
|---|---|
| `Content-Type: application/json;charset=UTF-8` | Does a parameterized media type still match? |
| Body without Content-Type | Do mappings/converters reject per contract? |
| `Accept: application/xml;q=0.9, application/json;q=0.5` | Does the server still select acceptable JSON? |
| `Accept: application/json;q=0` | Proves q-values are respected per semantics. |
| `Accept: application/problem+json` on a successful GET | Do not treat Problem JSON as a success JSON response. |
| Custom converter registered before Jackson | Does it alter serialization or Content-Type? |
| Wrong JSON data types or out-of-range quantity | Returns 400 or proper validation error, not 415. |
| Returning a DTO with an unserializable Java type | Catches runtime serialization failures and logs root cause. |
| `Content-Type: application/vnd.example.order+json` | Does the endpoint support vendor media types? |
| Multipart with missing boundary or wrong part type | Separates parser errors, 400, 415, and 413. |
| `PATCH application/merge-patch+json` | Are patch media type/schema/semantics implemented properly? |
| Controller returning `ResponseEntity<String>` | Converter may emit `text/plain` instead of JSON; test real responses. |
| No XML converter yet `produces` adds XML | Test must catch 406 or failure rather than faking XML. |
| Class-level `@RequestMapping` with `consumes/produces` | Are all real handlers inadvertently narrowed? |
| `401` from pre-handler filter | Do not confuse auth failures with negotiation; do not open controllers. |

When testing the same endpoint across multiple dependency profiles, test local/staging/prod container images with the real configured converter list. Using a custom JSON mapper in integration tests while Boot defaults run in production can let tests pass 2xx while production returns 5xx or the wrong media type.

## 12. Browser, Gateway, and Operational Diagnostics

### 12.1. Browser Sees CORS, Server Sees 415

A frontend at `https://shop.example.test` calls `https://api.example.test` with `Content-Type: application/json`:

1. Browser may send an `OPTIONS` preflight because the content type is not safelisted and/or `Authorization` is present.
2. If `OPTIONS` returns 401/403/404 or lacks `Access-Control-Allow-Headers`, the real POST may never run; that is **not** a JSON parser 415.
3. If preflight succeeds, POST reaches the server with `Content-Type`. The server may return 415 due to mapping/converter mismatch.
4. If the 415 response lacks CORS headers, the browser blocks JS from reading status/body and reports a CORS error even though the server actually returned 415.

Correlate Console, Network (`OPTIONS` then `POST`), server access logs, and API response headers. On `fetch`, HTTP 415 **does not reject the Promise on status alone** if CORS permits reading; clients must check `response.ok` and `response.status`.

### 12.2. Gateways Can Transform Headers

Real-world behaviors:

- Gateway strips or overwrites `Accept` or `Content-Type`.
- Proxy auto-decompresses requests or adds/modifies `Content-Encoding`.
- WAF returns its own 406/415 due to policy or file upload rules.
- Slash/path rewrite routes the request to a controller with different `consumes/produces`.
- CDN serves a cached response for the wrong variant when `Vary`/cache key ignores media types.
- A downstream error handler returns an HTML login page while the client expects JSON.

**Do not** assume Spring generated the status simply because the service uses Spring Boot. Determine whether the gateway or app responded using correlation IDs, logs, and **authorized** direct access paths. Never bypass production WAF/TLS without approval.

### 12.3. Useful Observability Without Logging Bodies

Illustrative event schema:

```json
{
  "event.name": "http.server.request.rejected",
  "service.name": "orders-api",
  "request.id": "req-2a01",
  "http.request.method": "POST",
  "http.route": "/v1/media-demo/orders",
  "http.response.status_code": 415,
  "http.request.content_type": "text/plain",
  "http.request.accept": "application/json",
  "error.code": "UNSUPPORTED_REQUEST_MEDIA_TYPE"
}
```

For `406`, record a distinct code:

```json
{
  "event.name": "http.server.request.rejected",
  "service.name": "orders-api",
  "request.id": "req-2a02",
  "http.request.method": "GET",
  "http.route": "/v1/media-demo/orders/{id}",
  "http.response.status_code": 406,
  "http.request.accept": "application/xml",
  "error.code": "NO_ACCEPTABLE_REPRESENTATION"
}
```

Never log raw URIs/queries containing tokens or sensitive IDs; bound the length of `Accept`/`Content-Type`, and never log Authorization/Cookie/bodies. Metrics should group by **route template**, status code, and bounded error code; never use arbitrary header values or request IDs as high-cardinality metric labels.

If failures spike after a deploy, inspect changes in OpenAPI/SDK, client interceptors, filters/gateways, Jackson/converter dependencies, controller mappings, and error handlers chronologically. Treat media-type changes with the same compatibility testing as JSON field changes.

## 13. Runbook for 406/415 Incidents

### 13.1. When Alerted on a Sudden 406 Spike

1. Filter `status=406` metrics/logs by route and `service.version`.
2. Pick a failing client's request ID; retrieve redacted `Accept` and endpoint.
3. Check `produces` mappings, return types, and converter `canWrite`, comparing against published OpenAPI.
4. Reproduce via `curl` holding URI/auth fixed and varying only `Accept`.
5. Check the error path: when `Accept` is XML-only, does advice try to serialize JSON Problem Details?
6. If direct backend is 200 but gateway is 406, inspect header rewrites/WAF and deployment configs.
7. Fix client or server per contract, adding tests for media types and q-values.
8. Monitor status distribution, p95/p99, serializer errors, and 406 rates after rollout.

### 13.2. When Alerted on a Sudden 415 Spike

1. Filter `status=415` by route/method/client version.
2. Check `Content-Type`, content coding, body size, and `consumes`; avoid reading raw PII.
3. If body is JSON sent as `text/plain`, fix SDK/Fetch/Axios request headers.
4. If Content-Type is right yet rejected, check converter list, DTO types, route mappings, and wrappers/interceptors.
5. If failures occur on multipart/PATCH, verify their specific media types and protocols instead of converting everything to JSON.
6. Reproduce with `curl` using exact headers and test payload along the same ingress path.
7. Enable only published/tested media types, keeping input validation, upload limits, and auth intact.
8. Add regression tests for 201/400/406/415, checking error response bodies if present.

### 13.3. If Failures Only Appear After a Deploy

Quick lookup matrix:

| What changed | Risk | What to verify |
|---|---|---|
| Frontend/SDK version | Different default `Accept`/`Content-Type`. | Raw network headers, SDK config. |
| Spring Boot/Jackson dependencies | Converter order/availability changed. | Build dependency versions and runtime converters. |
| Added `@EnableWebMvc` | Alters MVC auto-configuration. | MVC configuration and real integration tests. |
| API controller mapping | `consumes/produces` narrowed. | Handler mappings and contract diff. |
| Gateway/WAF | Headers rewritten, route changed. | Request/response across both hops. |
| Security policy | 401/403 before mapping. | Security logs/`WWW-Authenticate`, don't assume 406/415. |
| Error advice | Error response content negotiation fails. | Advice resolvers and compatible Accept. |
| Multipart upload upgrade | Different boundary/part parser config. | Safe request capture, multipart tests. |

**Rollback** is an option when a change breaks many clients; never "hotfix" by returning 200 for all errors.

## 14. Practice Exercises

### Exercise 1 — Classify 406 vs. 415

Given four requests to a JSON-only API:

1. `GET /orders/1` with `Accept: application/xml`.
2. `POST /orders`, valid JSON body, `Content-Type: text/plain`, `Accept: application/json`.
3. `POST /orders`, `Content-Type: application/json`, body missing a brace / invalid JSON.
4. `POST /orders`, `Content-Type: application/json`, valid JSON body, `Accept: application/xml`.

Predict the proper status, failure point in Spring MVC, and verifying evidence. Explain why request (2) must not be changed to 400 when the contract does not support `text/plain`.

### Exercise 2 — Controlled `curl` Practice

Run the demo API from Section 4. Perform successful GET/POST calls, then intentionally change only `Accept`, `Content-Type`, and JSON syntax one at a time. Record a table with method, both headers, status, response content type, exception class (if logged), whether the controller ran, and the fix decision.

**Criteria:** Never change multiple variables at once; never use real tokens; never lump 406/415/400 together as "bad JSON".

### Exercise 3 — Missing Piece After Adding XML

A team adds the Jackson XML dependency while `@GetMapping(produces = "application/json")` stays unchanged. A new frontend sends `Accept: application/xml` and gets 406. Show why "adding the XML converter" is insufficient; design mappings, response schemas, OpenAPI, and tests for JSON/XML, q-values, and `Vary`.

### Exercise 4 — Vendor Media Types

A new client sends `application/vnd.shop.order-v2+json` while the provider only publishes `application/json`. Choose a support/rejection policy, identify `consumes`/`produces` mappings to update if opening v2, and test cross-version compatibility. Explain why `+json` does not guarantee v2 schema compatibility with v1.

### Exercise 5 — Jackson Converter Missing

After a Spring MVC config change, `POST application/json` starts returning 415 and GET `Accept: application/json` fails. Outline a plan to inspect dependencies, registered converters, controller signatures, `@EnableWebMvc`, and exception handlers. Propose a minimal tested fix without deleting all mapping constraints.

### Exercise 6 — Browser Reports Only a CORS Error

A cross-origin frontend sends a JSON POST; DevTools shows `OPTIONS 204` and `POST 415`, yet JavaScript only sees `TypeError: Failed to fetch`. Prove there are **two separate issues**: the POST request has the wrong media type, and the 415 response fails CORS policy. Fix both layers without wildcard CORS with credentials or disabling CSRF.

### Exercise 7 — Error Representation and HTTP Contract

A client sends `Accept: application/xml` to a JSON-only API. The team wants to return `406` with `application/problem+json`. Explain the risk of having no acceptable representation, choose either bodyless 406 or an intentional error-representation mechanism, and add OpenAPI and tests. Do not use a catch-all converting errors to 200.

### Self-Check Questions

1. Does `Accept` describe the request body or the response representation?
2. How does `Content-Type` differ between a request and a response?
3. Why can a valid JSON body with `Content-Type: text/plain` still return 415?
4. Must a request omitting `Accept` necessarily return 406?
5. Does `Accept: application/xml;q=0.9, application/json;q=0.5` force the provider to return XML?
6. Why does `Accept: application/problem+json` not automatically mean "accepts success JSON"?
7. Can a controller with a Jackson XML converter return XML if `produces` specifies only JSON?
8. When JSON syntax is broken but `Content-Type` is JSON, why is 400 returned rather than 415?
9. Which statuses do `HttpMediaTypeNotSupportedException` and `HttpMediaTypeNotAcceptableException` typically map to?
10. Can `@RequestBody String` and `@RequestBody OrderDto` use different converters?
11. Why can serialization failure after DB commit be dangerous for POST retries?
12. Does `@RestControllerAdvice` see a 415 returned by a gateway/WAF?
13. How can `@EnableWebMvc` affect Spring Boot auto-configuration?
14. Why must you not manually set `Content-Type: multipart/form-data` when sending `FormData` in a browser?
15. When a browser reports CORS while server logs show 415, which layers must be investigated?

**Pass criteria:** Learners use request/response headers to correctly separate 406, 415, and 400; pinpoint where handler mapping/converters reject; fix the **right data direction**; supply Spring and `curl` reproduction tests; and preserve authentication, authorization, CORS/CSRF, and resource limits.

## 15. Incident Closure Checklist

- [ ] Verified actual method/path/status at client, gateway, and application.
- [ ] Captured request ID, scrubbed `Accept`/`Content-Type` request headers, and response `Content-Type`.
- [ ] Checked redirects, CORS preflight, and auth failures before blaming converters.
- [ ] Identified `consumes/produces` mappings and actual Java request-body/return types.
- [ ] Verified converter `canRead/canWrite`, JSON/XML dependencies, and custom MVC config.
- [ ] Separated wrong media type (415) from invalid JSON syntax (400) and wrong response representation (406).
- [ ] Checked `Accept` wildcards/q-values instead of treating preferred XML as XML-only.
- [ ] Verified error body/representation does not cause a secondary 406.
- [ ] Fixed OpenAPI/SDK/client or provider per contract without opening arbitrary wildcards.
- [ ] Added MockMvc tests for 200/201, 406, 415, 400, plus separate security integration tests.
- [ ] Added browser/gateway tests when issues only appear in deployed environments.
- [ ] Kept bearer tokens, cookies, PII, and raw request/response bodies out of diagnostic logs.
- [ ] Assessed impact on cache/`Vary: Accept` and legacy clients when adding media types.
- [ ] Prepared rollback and route/status/client-version metrics in case of recurrence.

## 16. Conclusion and References

HTTP `406` and `415` are not two ways of spelling "bad JSON":

- **406 — response side:** client does not accept any representation the server supports (or no converter can write it).
- **415 — request side:** server does not support the request's media type or content coding.
- **400 — data:** media type may be right, yet JSON syntax/deserialization/validation failed.

In a Java/Spring REST API, evaluate `Accept`, `Content-Type`, `@RequestMapping(consumes/produces)`, the converter registry, Java types, and exception handling together. Diagnose with real requests, change one variable at a time, compare against OpenAPI, and maintain tests across framework, gateway, and browser layers.

References:

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — `Accept`, `Content-Type`, 406, 415, and content negotiation.
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838) — media type model.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — error representations.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) — `application/json-patch+json`.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) — `application/merge-patch+json`.
- [Spring Framework — HTTP Message Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html) — reading/writing message bodies.
- [Spring Framework — Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html) — `consumes`, `produces`, negotiation.
- [Spring Framework — HTTP Entity and Response Body](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-responsebody.html) — controller serialization.
- [Spring Framework — Exception Handling and Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html) — framework exception handling and Problem Details.
- [Spring Boot — Web/Servlet Applications](https://docs.spring.io/spring-boot/reference/web/servlet.html) — MVC auto-configuration and customization.
- [MDN — Accept](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Accept) — Accept media type preferences.
- [MDN — Content-Type](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Type) — describing request/response representations.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — `requestBody.content` and `responses.content` for contract verification.
