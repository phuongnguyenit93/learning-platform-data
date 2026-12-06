# ResponseEntity for Controlling Status, Headers, and Body

> **Module:** INTEGRATION_API_REST — learn REST API design by resource, URI, HTTP methods and status codes, with clear data contracts. Practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent stacks.  
> **Chapter:** Spring MVC.  
> **Focus:** Use `ResponseEntity<T>` to control **HTTP status**, **response headers**, and **response body** consistently without confusing protocol metadata with business outcomes.

## 1. A REST API Response Has Three Parts Designed Together

Suppose the backend receives an order creation request:

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: 6b4bfe1c-f122-4a2d-9971-0e4b24f67b73
Content-Type: application/json

{"sku":"KB-01","quantity":2}
```

Upon successful creation, the response might be:

```http
HTTP/1.1 201 Created
Location: /api/orders/ord-901
Content-Type: application/json
Cache-Control: no-store

{"id":"ord-901","sku":"KB-01","quantity":2,"status":"NEW"}
```

Each part carries its own contract:

- **Status `201 Created`:** the request created a new resource.
- **Header `Location`:** tells the client the URI of the created resource. `Content-Type` states the body is JSON; `Cache-Control` defines caching policy.
- **JSON Body:** a representation the client can immediately use, matching the published schema.

Returning `200 OK` for every operation prevents clients from distinguishing "created," "in progress," or "no content." Returning `{"success":true}` in JSON does not compensate for wrong HTTP statuses or headers.

In Spring MVC, `ResponseEntity<T>` lets controllers control all three components:

```java
return ResponseEntity
        .created(URI.create("/api/orders/ord-901"))
        .cacheControl(CacheControl.noStore())
        .body(new OrderView("ord-901", "KB-01", 2, "NEW"));
```

**This does not replace business logic inside the controller.** The service remains responsible for transactions, authorization, idempotency, data, and errors; `ResponseEntity` expresses the HTTP outcome of processed business logic.

## 2. Where Does ResponseEntity Fit in Spring MVC?

`ResponseEntity<T>` is a return value at the controller's **HTTP boundary**, extending `HttpEntity<T>` with a status code. After the controller runs, Spring MVC uses a matching `HttpMessageConverter` to write the body. It does not replace transactions, validation, or Spring Security.

```mermaid
flowchart LR
    C["Client"] --> D["Spring Security/MVC"]
    D --> S["Controller → Service"]
    S --> R["ResponseEntity<T><br/>status + headers + body"]
    R --> M["Message converter"]
    M --> C
```

| Return Type | Usage |
|---|---|
| Direct DTO in `@RestController` | `200` + body when no customization is needed |
| `@ResponseStatus` | Fixed status, minimal metadata |
| `ResponseEntity<OrderView>` | Explicit control over status/headers/body |
| `ResponseEntity<Void>` | Status and headers only, no body |
| `ResponseEntity<ProblemDetail>` | Structured errors per RFC 9457 |

### 2.1. Common Builders

```java
ResponseEntity.ok(order);                     // 200 + JSON
ResponseEntity.created(location).body(order); // 201 + Location
ResponseEntity.accepted().body(job);          // 202 + job
ResponseEntity.noContent().build();           // 204, no body
ResponseEntity.notFound().build();            // 404, no body
ResponseEntity.status(HttpStatus.CONFLICT)
              .body(problem);                 // 409 + error
```

`ok().body(null)` is still **200**, not `204`. `notFound().build()` does not automatically emit Problem Details. Use concrete generic types for successes; errors should flow through `@RestControllerAdvice` rather than having every controller return `ResponseEntity<Object>`.

## 3. Choosing Status Codes by Business Outcome

| Case | Status | Key Requirement |
|---|---|---|
| GET with representation | `200 OK` | Body matches schema |
| POST creating a resource | `201 Created` | `Location` + body per contract |
| POST accepted for background work | `202 Accepted` | Job URI/status for tracking |
| PATCH/DELETE completed, no body | `204 No Content` | Body **must be empty** |
| Valid GET revalidation | `304 Not Modified` | Empty body, cache metadata |
| Invalid request | `400` / `422` per policy | Problem Details |
| Unauthenticated / unauthorized | `401` / `403` | Protect data |
| Not found | `404` | Never fake 200 |
| Domain conflict | `409` | Distinguish from preconditions |
| Stale ETag / missing required precondition | `412` / `428` | Do not overwrite data |
| Rate limited / temporary overload | `429` / `503` | Can send `Retry-After` |

### 3.1. Creating a Resource: 201 and Location

```java
OrderView saved = orders.create(request);
return ResponseEntity.created(
        URI.create("/api/orders/" + saved.id()))
    .cacheControl(CacheControl.noStore())
    .body(saved);
```

`Location` points to the new resource's URI. Use trusted IDs/hosts only, avoiding building URIs from arbitrary client-supplied `Host` headers. `ResponseEntity` does not create transactions or handle `Idempotency-Key` on its own.

### 3.2. Background Processing: 202 Is Not Complete Yet

```http
HTTP/1.1 202 Accepted
Location: /api/report-jobs/job-17
Content-Type: application/json

{"jobId":"job-17","status":"QUEUED"}
```

The API needs a status tracking endpoint. `202` does not guarantee the report already exists. For completed updates needing no response body:

```java
return ResponseEntity.noContent().build(); // 204
```

Never write JSON into a `204` or `304` response. For repeated DELETEs, returning 204 or 404 depends on contract; method idempotency does not require identical status codes across repeated calls.

## 4. Headers: Standard-Compliant and Properly Scoped

```java
return ResponseEntity.ok()
        .header("X-Correlation-Id", correlationId)
        .cacheControl(CacheControl.noStore())
        .body(view);
```

| Header | Purpose | Pitfalls to Avoid |
|---|---|---|
| `Location` | URI of created resource/job | Wrong API version or host header injection |
| `Content-Type` | Payload media type | Body mismatching published JSON |
| `Cache-Control` | Caching/revalidation policy | `public` on tenant-specific data |
| `ETag`, `Last-Modified` | Validators | Failing to change when representation changes |
| `Vary` | Variants by request headers | CDN mixing languages or versions |
| `Content-Disposition` | File downloads | Unsanitized filenames |
| `Retry-After` | Retry hint | Misleading completion guarantees |
| `WWW-Authenticate` | 401 challenge | Omitting when required by auth scheme |

### 4.1. Specialized Builders and HttpHeaders

```java
HttpHeaders headers = new HttpHeaders();
headers.set("X-Correlation-Id", correlationId);
return ResponseEntity.ok()
    .headers(headers)
    .varyBy(HttpHeaders.ACCEPT_LANGUAGE)
    .cacheControl(CacheControl.maxAge(Duration.ofSeconds(60))
            .cachePublic())
    .body(publicArticle);
```

`HttpHeaders.set` replaces the value; `header(name, ...)` can append values. Avoid emitting duplicate single-value headers across filters and controllers. `Vary` helps caches separate variants, yet **never replaces `private`/`no-store`** for personal responses.

### 4.2. Validators Must Accurately Reflect Data

```java
return ResponseEntity.ok()
    .eTag("\"product-42-v7\"")
    .lastModified(updatedAt.toEpochMilli())
    .cacheControl(CacheControl.noCache().cachePrivate())
    .body(product);
```

Strong ETags must obey representation/byte-level semantics, not just arbitrary version labels; use weak ETags when only semantic equivalence holds. `Last-Modified` in HTTP dates has one-second resolution. Setting an ETag **does not automatically make Spring return 304**: conditional requests must be evaluated per HTTP rules.

## 5. Body and Content Negotiation

`ResponseEntity<T>` selects the body; **Spring's `HttpMessageConverter`** converts `T` into bytes per converter config and media type:

- DTOs such as `OrderView` are typically serialized to JSON by Jackson.
- `String` defaults to plain text; do not manually concatenate JSON strings and force `Content-Type`.
- `byte[]` works for small payloads, yet wastes RAM for large files.
- `Resource`/`StreamingResponseBody` suit controlled downloads/streaming.
- `ProblemDetail` produces structured errors when converters support it.

```java
@PostMapping(
    path = "/api/orders",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
ResponseEntity<OrderView> create(
        @Valid @RequestBody CreateOrder request) {
    // ...
}
```

`consumes` constrains accepted request `Content-Type`; `produces` constrains producible response types; client `Accept` participates in content negotiation. Unsupported request body types typically yield **415**; unsatisfiable `Accept` per policy typically yields **406**.

**Return DTOs, never JPA entities**: avoid leaking internal fields, lazy relationships, or circular references. Omitted fields, nulls, and enums must align with OpenAPI. `204`, `304`, and `HEAD` responses carry no body even when Java generics allow a type parameter; never write payloads for them.

## 6. A Spring MVC Controller Managing the HTTP Contract

The example focuses on **status, headers, and body**. Domain interfaces/services are illustrative dependencies requiring real database, transactions, authorization, and idempotency implementations.

### 6.1. DTOs and Service Contract

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

record CreateOrder(
        @NotBlank String sku,
        @Positive int quantity
) {}

record ChangeOrderStatus(
        @NotBlank String status
) {}

record OrderView(
        String id,
        String sku,
        int quantity,
        String status
) {}

record CreatedOrder(String id, OrderView view) {}
record UpdatedOrder(String strongEtag) {}

interface OrderService {
    OrderView findVisible(
            org.springframework.security.core.Authentication actor,
            String id);

    CreatedOrder create(
            org.springframework.security.core.Authentication actor,
            String idempotencyKey,
            CreateOrder body);

    UpdatedOrder changeStatus(
            org.springframework.security.core.Authentication actor,
            String id,
            String ifMatch,
            ChangeOrderStatus body);

    void delete(
            org.springframework.security.core.Authentication actor,
            String id);
}
```

The service must enforce tenant/authorization, existence, business state, versioning, and transactions. `strongEtag` must be a valid validator, e.g., `"order-901-v7"`, reflecting the actual representation rather than a random number.

### 6.2. Controller with Four Representative Scenarios

```java
import jakarta.validation.Valid;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import java.net.URI;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable String id,
            Authentication actor) {
        OrderView view = orders.findVisible(actor, id);
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view);
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrder body,
            Authentication actor) {
        CreatedOrder result = orders.create(actor, key, body);
        // Server-generated ID, must be URL-safe.
        URI location = URI.create("/api/orders/" + result.id());

        return ResponseEntity.status(HttpStatus.CREATED)
                .location(location)
                .cacheControl(CacheControl.noStore())
                .body(result.view());
    }

    @PatchMapping(path="/{id}",
                  consumes="application/json")
    ResponseEntity<Void> changeStatus(
            @PathVariable String id,
            @RequestHeader(value="If-Match", required=false)
                    String ifMatch,
            @Valid @RequestBody ChangeOrderStatus body,
            Authentication actor) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new PreconditionRequiredException();
        }
        UpdatedOrder updated =
                orders.changeStatus(actor, id, ifMatch, body);

        return ResponseEntity.noContent()
                .eTag(updated.strongEtag())
                .cacheControl(CacheControl.noStore())
                .build();
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(
            @PathVariable String id,
            Authentication actor) {
        orders.delete(actor, id);
        return ResponseEntity.noContent().build();
    }
}
```

**Assumptions and limits of the example:**

1. The service owns authorization and idempotency; returning `201` in the controller does not by itself prevent duplicate orders.
2. `PATCH` here uses an **API-defined JSON command format**, not claiming standard JSON Patch or JSON Merge Patch. `ChangeOrderStatus` needs valid-status checks in the service.
3. `If-Match` passes only when the **current strong validator matches**, paired with atomic version checks/optimistic locking on write. If stale, the service throws an exception mapped to `412`; never return 204 and ignore conflicts.
4. `UpdatedOrder.strongEtag()` must describe the new representation accurately. For successful PUTs, HTTP imposes further rules on emitting validators when the server transforms the representation; the example uses PATCH to avoid conflating the two.
5. `no-store` is an illustrative policy for user order data. If private caching is desired, design explicitly around auth, ETags, cache keys, and sensitivity.
6. No validation/error handler logic lives in this controller beyond `@Valid`; centralized error handling is covered next.

### 6.3. Expected HTTP Contract

| Endpoint | Success | Primary Failures |
|---|---|---|
| `GET /api/orders/{id}` | `200` + JSON | `401/403/404` |
| `POST /api/orders` | `201` + `Location` + JSON | `400/401/403/409` |
| `PATCH /api/orders/{id}` | `204`, no body, new ETag | `400/401/403/404/412/428` |
| `DELETE /api/orders/{id}` | `204`, no body | `401/403/404/409` per policy |

The chosen status code **must reflect the actual outcome**. For instance, `DELETE` must verify business constraints (a paid order cannot be deleted) before returning 204; if deletion is disallowed, return an appropriate error code instead of faking success.

## 7. Problem Details and Centralized Error Handling

Errors need **accurate statuses** with a consistent representation; never return `200` with `{"error":"not found"}`. Stale precondition example:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.com/problems/stale-version",
 "title":"Version changed","status":412,
 "detail":"Reload before updating."}
```

Spring's `ProblemDetail` supports RFC 9457. Let `@RestControllerAdvice` translate domain exceptions into `ResponseEntity<ProblemDetail>`:

```java
@RestControllerAdvice
class ApiErrorHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound(OrderNotFoundException ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "Order does not exist or is not visible.");
        p.setTitle("Order not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.valueOf("application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(p);
    }

    @ExceptionHandler(StaleOrderVersionException.class)
    ResponseEntity<ProblemDetail> stale(StaleOrderVersionException ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.PRECONDITION_FAILED,
            "Resource changed; update was not applied.");
        return ResponseEntity.status(HttpStatus.PRECONDITION_FAILED)
            .contentType(MediaType.valueOf("application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
```

`PreconditionRequiredException` can map to `428` similarly. Add handlers for `MethodArgumentNotValidException`/`ResponseEntityExceptionHandler` so validation shares the same error format; never expose SQL, stack traces, or other tenants' data.

**Note:** 401/403 responses from Spring Security are typically decided in the **filter chain before MVC**, via `AuthenticationEntryPoint` and `AccessDeniedHandler`. `@RestControllerAdvice` does not automatically catch all auth errors; configure the corresponding security handlers for uniform Problem Details.

## 8. Conditional GET: ETag, 304, and ResponseEntity

The client cached a representation with `ETag: "article-42-v7"`:

```http
GET /api/articles/42 HTTP/1.1
If-None-Match: "article-42-v7"
```

If unchanged, the server returns `304 Not Modified` **with no body** and cache metadata; the client reuses its cached body. Spring can evaluate conditional requests via `WebRequest.checkNotModified`:

```java
@GetMapping("/api/articles/{id}")
ResponseEntity<ArticleView> getArticle(
        @PathVariable long id,
        WebRequest request,
        HttpServletResponse servletResponse) {

    ArticleSnapshot a = articles.findPublished(id);
    String etag = "\"article-" + a.id() + "-v" + a.version() + "\"";
    long modified = a.updatedAt().toEpochMilli();

    // Set early so 304 responses still carry cache metadata.
    servletResponse.setHeader(HttpHeaders.CACHE_CONTROL,
        "public, max-age=60, must-revalidate");

    if (request.checkNotModified(etag, modified)) {
        return null; // Framework sets 304/validators, no body.
    }
    return ResponseEntity.ok().eTag(etag)
        .lastModified(modified)
        .cacheControl(CacheControl.maxAge(Duration.ofSeconds(60))
            .cachePublic().mustRevalidate())
        .body(a.view());
}
```

`ArticleSnapshot` and the service are illustrative; add imports per project. **Verify existence, permissions, and variant before checking ETag**; never compare `If-None-Match` with naive string equality. For GET/HEAD, `If-None-Match` takes precedence over `If-Modified-Since`. Only use `ResponseEntity.status(304).eTag(...).build()` when preconditions have actually been evaluated properly.

## 9. Downloads: Resource, Content-Disposition, and Range

PDF downloads must emit accurate bytes and metadata:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 1048576
Cache-Control: no-store

<PDF bytes>
```

```java
@GetMapping("/api/reports/{id}/download")
ResponseEntity<Resource> download(
        @PathVariable String id, Authentication actor)
        throws IOException {
    ReportFile file = reports.findDownloadable(actor, id);
    Resource resource = new InputStreamResource(
            file.openVerifiedStream());
    ContentDisposition disposition = ContentDisposition
            .attachment()
            .filename("report.pdf", StandardCharsets.UTF_8)
            .build();
    return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_PDF)
            .contentLength(file.size())
            .header(HttpHeaders.CONTENT_DISPOSITION,
                    disposition.toString())
            .cacheControl(CacheControl.noStore())
            .body(resource);
}
```

Manage stream lifecycles, verify permissions, supply accurate size, and sanitize filenames. For large files, consider `StreamingResponseBody` or signed URLs; never use `ResponseEntity<byte[]>` to buffer whole files in RAM. **206 Partial Content** requires proper `Range`/`If-Range`, `Content-Range`, and actual byte-range slicing—not merely changing the status to 206.

## 10. Security: ResponseEntity Does Not Replace Access Policies

- **AuthN/AuthZ:** Spring Security verifies the caller; the service checks tenant/resource permissions before constructing DTOs or ETags.
- **Data minimization:** never serialize JPA entities, secrets, internal fields, or cross-tenant data.
- **Private caching:** `no-store` or `private` per policy; `Vary` does not authorize sharing personal data.
- **Safe headers:** never reflect untrusted `Host`, filenames, or paths into `Location`/`Content-Disposition`; never log tokens, cookies, or signed URLs.
- **Safe errors:** `ProblemDetail` leaks no stack traces/SQL; 401/403 stay consistent even when filters run before controllers.
- **Web security:** manage CORS/CSRF and security headers centrally; `Access-Control-Allow-Origin: *` is unsafe for credentialed responses.

For example, `ResponseEntity.ok(orderJpaEntity)` could leak an unauthorized `internalNote`. Fix **DTOs and authorization**, not merely the status code.

## 11. OpenAPI Describing Status, Headers, and Body

Abbreviated example for `POST /api/orders` and `PATCH /api/orders/{id}`:

```yaml
openapi: 3.1.2
info: {title: Orders API, version: 1.0.0}
paths:
  /api/orders:
    post:
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [sku, quantity]
              properties:
                sku: {type: string}
                quantity: {type: integer, minimum: 1}
      responses:
        "201":
          description: Order created
          headers:
            Location:
              schema: {type: string}
          content:
            application/json:
              schema: {$ref: "#/components/schemas/OrderView"}
        "400": {description: Invalid request}
        "409": {description: Conflict}
  /api/orders/{id}:
    patch:
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
        - name: If-Match
          in: header
          required: true
          schema: {type: string}
      responses:
        "204":
          description: Updated, no body
          headers:
            ETag:
              schema: {type: string}
        "412": {description: ETag mismatch}
        "428": {description: Precondition missing}
components:
  schemas:
    OrderView:
      type: object
      required: [id, sku, quantity, status]
      properties:
        id: {type: string}
        sku: {type: string}
        quantity: {type: integer}
        status: {type: string}
```

The snippet omits the PATCH request body to focus on responses; complete docs must include request bodies, security schemes, and `application/problem+json`. **`204` declares no `content`.** Spring-based OpenAPI generators may omit 201/`Location`, `204`, `ETag`, and domain errors: inspect the generated artifact and run contract tests.

## 12. Testing All Three Parts of a Response with MockMvc

`ResponseEntity` tests must assert **status + headers + body together**, not merely `status().isOk()`. The examples below assume suitable data, services, and security fixtures; **not executed** inside a project:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderResponseContractTest {
    @Autowired MockMvc mvc;

    @Test
    void createHas201LocationAndJson() throws Exception {
        mvc.perform(post("/api/orders")
                .header("Idempotency-Key",
                    "6b4bfe1c-f122-4a2d-9971-0e4b24f67b73")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"KB-01\",\"quantity\":2}"))
            .andExpect(status().isCreated())
            .andExpect(header().exists(HttpHeaders.LOCATION))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").isString());
    }

    @Test
    void patchHas204EtagAndNoBody() throws Exception {
        mvc.perform(patch("/api/orders/ord-901")
                .header(HttpHeaders.IF_MATCH, "\"order-901-v7\"")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"CONFIRMED\"}"))
            .andExpect(status().isNoContent())
            .andExpect(header().exists(HttpHeaders.ETAG))
            .andExpect(content().string(""));
    }

    @Test
    void missingOrderHas404Problem() throws Exception {
        mvc.perform(get("/api/orders/not-found"))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.valueOf("application/problem+json")))
            .andExpect(jsonPath("$.status").value(404));
    }
}
```

Include JUnit/MockMvc imports, Spring Security principals or test JWTs, fixtures, and exception handlers. Never disable auth just to make status assertions convenient.

| Test | What to Assert |
|---|---|
| RESP-01 GET | 200, JSON matches schema, no internal fields leaked |
| RESP-02 POST | 201 + Location, body has ID, idempotency prevents duplicates |
| RESP-03 async | 202 + job URL and status |
| RESP-04 PATCH/DELETE | 204, empty body |
| RESP-05 stale/missing `If-Match` | 412/428, DB unchanged, Problem Details |
| RESP-06 conditional GET | Empty 304 on match; 200 + new ETag on change |
| RESP-07 negotiation | 406/415 per policy |
| RESP-08 security | 401/403/404 and tenant isolation |
| RESP-09 download | Accurate MIME, disposition, size, bytes/Range |
| RESP-10 cache/proxy | Private data never leaked; gateway does not corrupt Location/ETag |

MockMvc does not exercise reverse proxies/CDNs fully; when caching, downloads, or gateway 401s matter, add **integration tests over the real HTTP path**.

## 13. Common Anti-Patterns

| Anti-Pattern | Right Approach |
|---|---|
| `ok(null)` for missing resources | `404`, Problem Details as needed |
| `204`/`304` sending JSON | No body; pick another status if a body is needed |
| POST creating a resource returning default 200 | `201 + Location` when actually created |
| `202` assuming the job already finished | Return job/status URL per contract |
| JPA entity as response | DTO verified for permissions and schema |
| Hand-building JSON in `String` | Use converters/Jackson |
| Static ETag / ignoring preconditions | Representation-based validator + HTTP-compliant checks |
| Mapping all exceptions to 500/403 | Map 400/404/409/412/428 and auth cleanly |
| `public` cache for tenant data | `private`/`no-store`, test CDN |
| `206` merely by changing status code | Implement `Range`, `Content-Range`, and exact byte slices |

Keep `ResponseEntity` in the HTTP adapter; let services/repositories return **domain outcomes** so business logic stays independent of Spring MVC.

## 14. Practice Exercises

### Exercise A — Choosing Status, Headers, and Body

Write `ResponseEntity` expressions for: GET order (200), POST create order (201 + Location), background report (202 + job link), successful PATCH without body (204), stale `If-Match` (412 + Problem Details), GET with unchanged ETag (304 no body). Contrast `ok(null)` and `noContent()`.

### Exercise B — Controller Review

```java
@PostMapping("/api/orders")
ResponseEntity<?> create(@RequestBody OrderEntity entity) {
    return ResponseEntity.ok(repository.save(entity));
}
```

Identify flaws regarding DTOs, validation, tenant authorization, idempotency, 201/Location, and transactions. Rewrite following `controller → service → ResponseEntity`.

### Exercise C — Conditional GET and Security

Design `GET /api/articles/{id}` with ETag/`Last-Modified`, bodyless 304, and two MockMvc tests for 200/304. Add `PATCH /api/orders/{id}` using `If-Match`, returning 428 when missing and 412 when stale; prove DB stays unchanged and other tenants cannot access it.

### Exercise D — Download

An API serves a 200 MB PDF: choose among `Resource`, `StreamingResponseBody`, or signed URL. Specify `Content-Type`, `Content-Disposition`, size, cache policy, permissions, and streaming tests. Why avoid `byte[]`? When must `Range` be implemented to return 206?

## 15. Pre-Production Checklist

- [ ] Every endpoint has matching **status, headers, body**, and OpenAPI docs.
- [ ] `201` includes `Location`; `202` includes tracking; `204/304` have **no body**.
- [ ] DTOs leak no entities/PII; validation and content negotiation are tested.
- [ ] `Location`/`ETag`/`Cache-Control`/`Vary`/`Content-Disposition` headers match HTTP semantics.
- [ ] Conditional GET evaluates validators accurately; PATCH enforces 412/428 and atomic version checks.
- [ ] Spring Security and error advice deliver consistent 401/403/Problem Details.
- [ ] Tenant responses are not shared-cached; CDN/gateway verified where applicable.
- [ ] Downloads never load whole files into RAM; advertise `Range` only if genuinely supported.
- [ ] MockMvc asserts **status + headers + body** alongside side effects, security, and errors.
- [ ] `ResponseEntity` stays in the HTTP layer, out of domain/repository layers.

## 16. Key Takeaways

**`ResponseEntity<T>` is the HTTP-boundary tool** for expressing an API outcome accurately: **status tells what happened, headers carry metadata/protocol controls, and body holds the representation when permitted**. It supports `201 + Location`, `202 + job link`, `bodyless 204`, `ETag/Cache-Control`, downloads, and Problem Details; yet it **does not automatically guarantee** transactions, authorization, idempotency, or validator correctness.

In a well-designed REST API, `ResponseEntity` is simply the adapter translating a **verified business outcome** into an explicit HTTP contract. Verify all three parts with tests and maintain a unified error/security policy—that is the real payoff of controlling responses in Spring MVC.
