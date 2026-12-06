# @RequestBody and HttpMessageConverter

> **Chapter:** Spring MVC  
> **Module:** `INTEGRATION_API_REST` — learn REST API design across resources, URIs, HTTP methods/status codes, and data contracts; practice authentication, authorization, error handling, OpenAPI, and testing with Java/Spring.

A client sends `POST /api/orders` with `Content-Type: application/json` and body `{"productId":15,"quantity":2}`. The Java controller declares `@RequestBody CreateOrderRequest`, yet **who reads bytes from the HTTP request, decodes JSON, constructs the DTO, applies validation, and decides whether to return `400` or `415` on errors?**

In **Spring MVC**, `@RequestBody` is not a JSON parser. It instructs MVC to take the request body and use an **`HttpMessageConverter` matching the Java type and media type** to turn it into a controller argument. Separating these responsibilities helps design accurate APIs, test errors at the right layer, and prevent silent deserialization quirks from becoming security flaws.

This lesson uses Spring Boot 3 / Spring Framework 6 with JSON, Jackson, and Jakarta Bean Validation. Certain default behaviors vary by version and configuration; always verify against a real application rather than treating every example as universal across all converters.

## Learning Objectives

After this lesson, you can:

1. Describe the path from HTTP body bytes through `DispatcherServlet`, argument resolver, and converter to DTO and response.
2. Choose between `@RequestBody`, `@RequestParam`, `@ModelAttribute`, or `@RequestPart` based on data location and media type.
3. Distinguish `Content-Type`, `Accept`, `consumes`, `produces`, and status codes `400`, `415`, `406`.
4. Apply Jackson DTOs, `@Valid`, Bean Validation, and Problem Details without confusing parse errors with business errors.
5. Design secure input DTOs: no mass assignment, never trusting tenant IDs from bodies, enforcing size limits, and controlling polymorphic deserialization.
6. Write MockMvc/integration tests for valid JSON, empty bodies, wrong types, validation, media types, permissions, and responses.
7. Recognize when converter customization is warranted and why global converter changes should not be made casually.

## 1. Spring MVC Pipeline: From Bytes to DTO

```mermaid
flowchart TD
    A["HTTP request<br/>Content-Type + body"] --> B["Filters / Spring Security"]
    B --> C["DispatcherServlet → HandlerMapping"]
    C --> D["RequestMappingHandlerAdapter"]
    D --> E["@RequestBody argument resolver"]
    E --> F{"Converter supports<br/>Java type + media type?"}
    F -- "No" --> G["415 / appropriate read error"]
    F -- "Yes" --> H["HttpMessageConverter reads body<br/>Jackson for JSON"]
    H --> I["@Valid / @Validated"]
    I --> J["Controller → Service / authz"]
    J --> K["ResponseEntity / @ResponseBody<br/>converter writes response"]
```

`@RequestBody` is not a JSON parser: Spring MVC typically uses `RequestResponseBodyMethodProcessor` (an argument resolver) to select an `HttpMessageConverter` that reads the body into the Java parameter. For JSON, the converter may invoke a Jackson deserializer; only afterward does `@Valid` inspect the DTO. If conversion or validation fails, the controller method usually **is not invoked**.

The return path runs in reverse: `@ResponseBody` or `ResponseEntity` is written into response bytes by a converter matching the media type. `@RestController` carries `@ResponseBody` semantics. Routing (`consumes`/`produces`), security filters, exception handlers, and converter registration all shape the actual path.

**Separation of concerns:** HTTP routing picks the handler; converters decode/serialize; Bean Validation checks structural constraints; services enforce permissions and business rules. Valid JSON does not prove a user is permitted to modify a resource.

## 2. When to Use @RequestBody Instead of Other Annotations?

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"productId":15,"quantity":2}
```

```java
@PostMapping(path="/api/orders", consumes="application/json")
ResponseEntity<?> create(@Valid @RequestBody CreateOrderRequest input) {
    return ResponseEntity.ok().build();
}
```

`@RequestBody(required=true)` is the default: an omitted body usually results in `400 Bad Request`. `required=false` only permits an absent body; it **does not** make malformed JSON valid.

| Annotation | Source | Use Case |
| --- | --- | --- |
| `@PathVariable` | URI path `/orders/{id}`. | Resource ID. |
| `@RequestParam` | Query/form request parameters. | `page`, `size`, filters. |
| `@ModelAttribute` | Request/form parameters bound to an object. | Traditional HTML forms. |
| **`@RequestBody`** | Body via `HttpMessageConverter`. | JSON DTOs for POST/PUT/PATCH. |
| `@RequestPart` | One part of a multipart body. | File alongside JSON metadata. |
| `@ResponseBody` | **Writes response body**. | Returning DTO/JSON, not reading requests. |

HTTP has **one body stream**; do not declare two `@RequestBody` parameters expecting two independent JSON objects. For GET, do not depend on a request body to send filters: HTTP defines no universal semantics for GET content, and many clients/proxies handle it inconsistently.

## 3. How Does HttpMessageConverter Select a Converter?

`HttpMessageConverter` reads from `HttpInputMessage` and writes to `HttpOutputMessage`; `canRead`/`canWrite` capabilities depend on the **target Java type**, **media type**, and registered converters. Converter ordering can also matter when multiple converters support the same types.

| Common Converter | Input/Output |
| --- | --- |
| `MappingJackson2HttpMessageConverter` | JSON ↔ objects via Jackson; commonly supports `application/json`, `application/*+json`. |
| `StringHttpMessageConverter` | `String` ↔ raw text; does not auto-parse JSON objects. |
| `ByteArrayHttpMessageConverter` | `byte[]` ↔ bytes; no JSON validation. |
| `FormHttpMessageConverter` / `AllEncompassingFormHttpMessageConverter` | Form data and multipart writing support. |
| XML converters if dependencies/config present | XML ↔ objects; requires parser safety controls. |

The actual converter list depends on dependencies and Spring MVC configuration. Never conclude "Spring always uses Jackson" or that every converter is always registered.

```http
POST /api/orders HTTP/1.1
Content-Type: text/plain

{"productId":15,"quantity":2}
```

A body that looks like JSON is **not automatically read as JSON** into `CreateOrderRequest`. An endpoint declaring `consumes=application/json` must reject mismatched media types (`415`). Use concrete DTOs rather than `Map<String,Object>` to retain schema, validation, and type safety. `@RequestBody String` typically receives raw text via the String converter; `JsonNode` is more suitable when controlled dynamic JSON handling is required.

## 4. Content-Type, Accept, consumes, and produces

Distinguish the two directions of HTTP content negotiation:

- **Request `Content-Type`:** declares **what kind of data the client is sending**.
- **Request `Accept`:** declares **which representations the client can receive**.
- **`consumes`:** Spring MVC mapping restricting which media types the endpoint **accepts**.
- **`produces`:** Spring MVC mapping restricting which media types the endpoint **can return**.

```java
@PostMapping(
    path = "/api/orders",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
ResponseEntity<OrderView> create(
        @Valid @RequestBody CreateOrderRequest body) {
    return ResponseEntity.ok(new OrderView(42, "NEW"));
}
```

| Request | What Happens | Typical Status |
| --- | --- | --- |
| `Content-Type: application/json`, rightly typed and valid JSON. | Converter reads DTO, controller runs. | `200/201` per contract. |
| `Content-Type: text/plain` with JSON-looking body. | `consumes` mismatch or converter cannot read target type. | **415**. |
| `Content-Type: application/json` with unclosed JSON. | Media type supported, Jackson parsing fails. | **400**. |
| Syntactically valid JSON where `quantity` is an object instead of integer. | Deserialization/type binding error. | **400** in most configs. |
| Parseable JSON with `quantity=0`, violating `@Min(1)`. | Bean Validation fails. | Common default **400**; customizable to **422** per contract. |
| `Accept: text/plain` when endpoint only `produces=application/json`. | No matching response representation. | **406 Not Acceptable**. |
| Missing body when `@RequestBody(required=true)`. | Required content missing for binding. | Usually **400**. |
| Unauthenticated or forbidden caller. | Security may act **before** converters. | **401/403**, may not reach 400/415. |

`406` concerns **the ability to produce a response matching `Accept`**, while `415` concerns **the request payload media type**. Do not confuse them just because both say "media type." Sending `Accept: application/json` **does not substitute for** `Content-Type: application/json`.

An endpoint accepting JSON and returning `204 No Content` does not emit a JSON body; design `produces` around actual responses and avoid declaring inappropriate media types. Error handlers may emit `application/problem+json` even when success responses use `application/json`, provided negotiation and the application's error contract align.

## 5. Java/Spring: Separating DTOs from Entities and Validation

Suppose an order is created via `POST /api/orders`. The controller should accept an API-specific **request DTO**, never directly deserializing a JPA entity carrying sensitive fields like `tenantId`, `ownerId`, or `status`.

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import java.net.URI;
import java.security.Principal;

record CreateOrderRequest(
    @NotNull @Positive Long productId,
    @NotNull @Min(1) @Max(100) Integer quantity,
    @Size(max = 500) String note
) {}

record OrderView(long id, String status, long totalMinor) {}

interface OrderService {
    // Service verifies principal, tenant, and business invariants.
    OrderView createAuthorized(String principalName, CreateOrderRequest input);
}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<OrderView> create(
            Principal principal,
            @Valid @RequestBody CreateOrderRequest input) {
        OrderView created =
            service.createAuthorized(principal.getName(), input);

        return ResponseEntity
            .created(URI.create("/api/orders/" + created.id()))
            .body(created);
    }
}
```

This is an **intentional skeleton**: it omits service implementation, security filters, exception handlers, and persistence. With Spring Security, `Principal` must be a verified identity; never trust a `userId` or `tenantId` sent by the client in the body for authorization decisions.

### Structural Checks vs. Domain Semantics

`@Valid` triggers Bean Validation on the DTO when a provider is configured (usually via `spring-boot-starter-validation`). It can enforce `@NotNull`, `@Min`, `@Max`, and `@Size`. However:

- `@NotNull` only rejects null; `@NotBlank` fits required non-blank strings better.
- `@Min(1)` is insufficient for a missing `Integer` because many constraints allow null; combine with `@NotNull`.
- `@Valid` does not check whether a product is out of stock or the caller is allowed to place orders; that belongs to **service/domain validation**.
- The record/DTO receives values after Jackson conversion; if JSON has wrong types, Bean Validation may **not run** because conversion failed earlier.
- If the OpenAPI schema specifies `additionalProperties: false`, runtime must be configured or validated accordingly: many Jackson/Spring Boot defaults **silently ignore unknown properties**.

A structurally valid JSON request:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"productId":15,"quantity":2,"note":"Deliver during business hours"}
```

Response upon successful creation:

```http
HTTP/1.1 201 Created
Location: /api/orders/42
Content-Type: application/json

{"id":42,"status":"NEW","totalMinor":259000}
```

`Location` must point to the actual created resource, not a guessed ID prior to commit. Returning `201` is a controller/business decision after persistence; **converters do not automatically emit `201`** simply because Java returns a DTO.

## 6. Jackson: Field Names, Nulls, Coercion, and Type Safety

| Input JSON | What to Verify |
| --- | --- |
| `{"quantity":"2"}` | Should string → integer be accepted? Jackson coercion depends on config. |
| `{"quantity":2.5}` | Must not silently truncate decimals if the contract requires an integer. |
| `{"quantity":null}` or omitted field | `@Min` does not replace `@NotNull`; distinguish null vs. absent per domain. |
| `{"quantity":2,"role":"ADMIN"}` | Are unknown fields rejected or ignored? No mass assignment. |
| `{"quantity":2,"quantity":9}` | Duplicate keys: parser/config need explicit rules; do not rely on key order. |
| `{"createdAt":"2026-11-18T09:00:00Z"}` | Consistent `Instant`/timezone mapping and serialization. |

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonAlias;
import jakarta.validation.constraints.NotBlank;

record RenameUserRequest(
    @JsonProperty("displayName")
    @JsonAlias("name")
    @NotBlank String displayName
) {}
```

`@JsonAlias` helps **read legacy names**; it does not emit both names when serializing responses. If a client sends both the alias and the new name, define an explicit policy instead of relying on JSON key order. `@JsonIgnore`, `@JsonView`, naming strategies, or time modules can also make JSON differ from Java properties.

OpenAPI `additionalProperties: false` does not make Jackson reject unknown fields on its own: matching configuration or runtime validation is required. Avoid enabling unsafe polymorphic default typing on untrusted input. Any global mapper change requires regression tests for existing DTOs.

## 7. When Is Bean Validation Invoked?

Pipeline for a simple DTO:

```text
JSON syntax/tokenization
  → Jackson binding to CreateOrderRequest
  → Bean Validation (@Valid)
  → Controller method
  → Service authorization + business checks
  → Response mapping
```

If JSON fails to parse, no argument object exists yet, so expecting `@Min` to catch that error makes no sense. Categorize failures cleanly:

| Error Class | Example | Common Spring MVC Exception | Common Default Status |
| --- | --- | --- | --- |
| Missing body or unreadable JSON. | `{"quantity":` | `HttpMessageNotReadableException` | **400** |
| JSON type cannot bind. | Object instead of integer. | `HttpMessageNotReadableException` | **400** |
| DTO binds but violates constraints. | `quantity=0`. | `MethodArgumentNotValidException` for common `@Valid @RequestBody`. | **400** |
| Unsupported request media type. | `text/plain` when JSON only. | `HttpMediaTypeNotSupportedException` / unmatched mapping. | **415** |
| Client cannot accept response. | `Accept: text/plain` when JSON only. | `HttpMediaTypeNotAcceptableException` / negotiation. | **406** |
| Business state disallows creation. | Out of stock, locked order. | Domain/service exception. | **409/422** per contract |
| Unauthorized for resource. | Caller accesses another tenant. | Security/authorization exception. | **401/403/404** per policy |

Spring MVC supports method validation with varying mechanisms and exceptions across versions, particularly when placing constraints directly on controller parameters. This lesson focuses on `@Valid @RequestBody`; do not assume one exception class covers every validation mode.

**`400` vs. `422`:** Spring MVC commonly defaults to `400` for body read/bind errors and Bean Validation. If an API publishes `422 Unprocessable Content` for business or field-level validation, map the exception **deliberately** and keep OpenAPI, tests, and SDKs aligned. Do not map **malformed JSON** to `422` just to give all body errors the same code.

## 8. Consistent Errors with Problem Details

Spring Framework 6 provides `ProblemDetail` to represent error responses (RFC 9457). The exception handling layer can return stable application `code` values without leaking stack traces or sensitive values.

Example `@RestControllerAdvice`:

```java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class ApiBodyErrors {
    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String code, String detail) {
        ProblemDetail pd = ProblemDetail.forStatusAndDetail(status, detail);
        pd.setType(URI.create("https://api.example.test/problems/" + code));
        pd.setTitle(status.getReasonPhrase());
        pd.setProperty("code", code);

        return ResponseEntity.status(status)
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(pd);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> invalidBody() {
        return problem(HttpStatus.BAD_REQUEST,
            "INVALID_JSON_BODY", "Request body cannot be read.");
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidFields() {
        return problem(HttpStatus.BAD_REQUEST,
            "VALIDATION_FAILED", "Request fields are invalid.");
    }

    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    ResponseEntity<ProblemDetail> unsupportedMediaType() {
        return problem(HttpStatus.UNSUPPORTED_MEDIA_TYPE,
            "UNSUPPORTED_MEDIA_TYPE", "Use a supported Content-Type.");
    }
}
```

This is a skeleton: apps extending `ResponseEntityExceptionHandler` or defining other handlers must avoid duplicate handling or overriding MVC exceptions; security/filter exceptions may sit outside advice scope. Production APIs may add `errors[]` containing `field` and `code` so clients can highlight form fields, while avoiding echoing raw `rejectedValue` when it contains passwords, tokens, or PII.

**Never** return Jackson's raw `Exception.getMessage()` directly to clients: it can expose internal property names, Java class structure, or fragments of request data. Internal logs need correlation IDs, redaction, and appropriate sampling.

## 9. Multipart and Forms: Don't Force Every Body into JSON

Not every request with a body uses `application/json`.

### Multipart: JSON Metadata + File

```http
POST /api/imports HTTP/1.1
Content-Type: multipart/form-data; boundary=abc

--abc
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"source":"partner","dryRun":true}
--abc
Content-Disposition: form-data; name="file"; filename="orders.csv"
Content-Type: text/csv

id,quantity
15,2
--abc--
```

Matching controller:

```java
record ImportMetadata(
    @jakarta.validation.constraints.NotBlank String source,
    boolean dryRun
) {}

@PostMapping(path="/api/imports",
             consumes=MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<Void> upload(
    @Valid @RequestPart("metadata") ImportMetadata metadata,
    @RequestPart("file") MultipartFile file) {
    // Check authz, size limits, format, scan, and store temporarily safely.
    return ResponseEntity.accepted().build();
}
```

`@RequestPart` lets the `metadata` part be processed by a converter matching the **part's `Content-Type`**. Ensure `MultipartFile`, `@Valid`, and Spring annotations are imported in the project. If a client sends the `metadata` part without `Content-Type: application/json`, the app may fail to select a matching converter—always test with real HTTP multipart payloads.

For traditional `application/x-www-form-urlencoded` forms, `@RequestParam` or `@ModelAttribute` usually fits; do not apply JSON converters to form bodies expecting Jackson to parse them. For large uploads, enforce multipart limits at server/gateway and stream to storage rather than buffering the entire file in RAM.

## 10. Request Body Streams and Performance

A Servlet request body is a **stream**, typically consumed when MVC resolves `@RequestBody` before the controller runs. Never read it completely in a filter and expect converters to re-read it without a proper wrapper/replay mechanism. `ContentCachingRequestWrapper` caches bytes once read, but does not automatically turn every input stream into an arbitrarily re-readable one.

For large or deeply nested JSON, enforce body limits at gateway/server, parser depth/string/number limits, timeouts, and rate limits; `@RequestBody byte[]` or a DTO holding millions of elements can exhaust heap. Large uploads should use multipart/streaming/batching rather than loading everything into RAM. Gateways may return `413 Content Too Large` before MVC: test the external HTTP path as well, not just MockMvc.

## 11. Security at the Deserialization Boundary

Mandatory principles:

| Risk | Example | Defense |
| --- | --- | --- |
| **Mass assignment** | Client sends `{"ownerId":99,"role":"ADMIN"}` when only `note` is editable. | DTO allowlists; never bind requests directly onto JPA entities. |
| **Cross-tenant access** | Body contains a `tenantId` different from logged-in tenant. | Derive tenant/owner from security context and enforce in service/query. |
| **Polymorphic deserialization** | JSON dictates which class to instantiate via arbitrary type names. | Avoid unsafe default typing; use strict subtype allowlists if truly needed. |
| **Body-based DoS** | Huge/deeply nested JSON, giant strings, multi-million element arrays. | Gateway/server limits, depth/length caps, timeouts, and rate limits. |
| **Sensitive logging** | Filter logs raw JSON containing tokens/PII. | Redact, never log raw bodies by default, restrict log access. |
| **XML parsers** | Enabling XML converters for untrusted input. | Lock down parser config and block XXE/external entities if XML is supported. |
| **Out-of-contract coercion** | `"2"` bound as integer when OpenAPI requires integer. | Test and configure Jackson to match contract; avoid silent shifts. |

**`@Valid` does not replace authentication/authorization.** A DTO passing every constraint can still try to create an order on another account if the service trusts client-provided IDs. Nor is `Content-Type` a safety guarantee: a client can claim JSON while sending malicious or malformed bytes.

## 12. When Should Converters Be Customized?

Default converters are usually sufficient for JSON. Customize only when the API needs specialized media types/formats (such as Protobuf or CBOR), custom Jackson serializers, or an evaluated parsing policy.

- `WebMvcConfigurer.extendMessageConverters` adjusts the existing list with lower risk of dropping default converters.
- `configureMessageConverters` requires great care: misconfiguration can leave MVC without JSON/form converters.
- Prefer DTOs, Jackson annotations, or **type-specific** serializers/deserializers before altering the global `ObjectMapper`.
- Custom converters should tightly scope supported Java types/media types, have `canRead`/`canWrite` tests, and avoid overly broad registration.
- Many JSON converter configs already match `application/*+json`; **do not** let that silently admit arbitrary request media types. Declare exact contracts in `consumes`.

After changing converters, re-test `application/json`, `text/plain`, multipart, `application/vnd.example.order+json`, and `Accept` responses on existing endpoints; converter ordering can trigger unexpected regressions.

## 13. MockMvc and Integration Tests: Verifying the Real Contract

A proper test suite pushes requests through MVC argument binding and converters rather than calling the Java controller method directly with a pre-built DTO.

| Test | Request | Expectation |
| --- | --- | --- |
| T01 | Valid JSON, `Content-Type: application/json`. | Service gets exact DTO, `201` with `Location`. |
| T02 | Empty body when `required=true`. | `400`, service never called. |
| T03 | Syntactically invalid JSON. | `400`, `code=INVALID_JSON_BODY`. |
| T04 | Wrong-typed JSON, `quantity={}`. | `400`, no order persisted. |
| T05 | Valid JSON types, `quantity=0`. | `400` or `422` per contract, `code=VALIDATION_FAILED` if chosen. |
| T06 | Missing `productId`/`quantity`. | Bean Validation catches `@NotNull`; nothing written. |
| T07 | `Content-Type: text/plain`. | `415` when endpoint only `consumes=application/json`. |
| T08 | `Accept: text/plain`. | `406` when endpoint only produces `application/json`. |
| T09 | JSON containing `ownerId` or extra fields. | No mass assignment; rejected or ignored **per published policy**. |
| T10 | Unauthenticated client. | `401`, service never called; per Spring Security config. |
| T11 | Tenant B token creating/modifying for tenant A. | `403/404` per policy; DB unchanged. |
| T12 | Very large or deeply nested JSON body. | Capped at 413/4xx or blocked at gateway per contract; no OOM. |
| T13 | Multipart with JSON metadata and CSV. | `@RequestPart` binds DTO/file cleanly, enforces permissions/size. |
| T14 | Customized converter. | New media type works without breaking existing JSON/forms. |

### MockMvc: Three Representative Examples

```java
// JUnit 5 + Spring MockMvc + Mockito + Spring Security Test skeleton.
// Assumes controller/service test doubles are configured.
@Test
void validJsonCreatesOrder() throws Exception {
    when(service.createAuthorized(eq("alice"), any()))
        .thenReturn(new OrderView(42L, "NEW", 259000L));

    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .with(csrf())  // if Spring Security test setup requires CSRF
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .content("{\"productId\":15,\"quantity\":2}"))
        .andExpect(status().isCreated())
        .andExpect(header().string("Location", "/api/orders/42"))
        .andExpect(jsonPath("$.id").value(42));
}

@Test
void badJsonIsRejectedBeforeService() throws Exception {
    mvc.perform(post("/api/orders")
            .with(user("alice")).with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"quantity\":"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("INVALID_JSON_BODY"));

    verifyNoInteractions(service);
}

@Test
void unsupportedRequestMediaTypeReturns415() throws Exception {
    mvc.perform(post("/api/orders")
            .with(user("alice")).with(csrf())
            .contentType(MediaType.TEXT_PLAIN)
            .content("productId=15&quantity=2"))
        .andExpect(status().isUnsupportedMediaType());
}
```

Required imports such as `MockMvcRequestBuilders.post`, `MockMvcResultMatchers`, `SecurityMockMvcRequestPostProcessors.user/csrf`, and `Mockito.*` must exist in the project. This is a test skeleton; if security filters are active, auth and CSRF setup must reflect production. `verifyNoInteractions(service)` holds only when isolating the controller and rejecting errors before the service.

### Testing Beyond MockMvc

- **Real DB integration tests** prove valid JSON inserts exactly one order while validation/binding errors write nothing; verify owner/tenant enforcement at query level.
- **Gateway tests** verify body limits, `Content-Type`, `Accept`, `413/415/406` responses, and header forwarding.
- **OpenAPI contract tests** verify `requestBody.required`, `application/json`, field schemas/types/ranges, and error responses match runtime.
- **Regression tests** after modifying `ObjectMapper`/converters catch unintended changes to types, date formats, or enums on other DTOs.

A unit test calling `controller.create(principal, new CreateOrderRequest(...))` **never executes converters** and thus fails to prove Jackson binds the body or Spring returns `400/415`.

## 14. Practice Exercise: Creating an Invoice with JSON

Design `POST /api/invoices` accepting:

```http
POST /api/invoices HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <token>

{"customerId":105,"items":[{"productId":15,"quantity":2}],"note":"Send via email"}
```

Requirements: `customerId` must be positive and **authorized**; `items` non-empty, each item having a positive `productId` and `quantity` between 1 and 50; `note` max 200 characters. Accept JSON only, return `201` with `Location` and DTO response on success; invalid JSON ⇒ `400`, wrong media type ⇒ `415`, incompatible `Accept` ⇒ `406` per contract.

**Tasks:** write records with Bean Validation and nested `@Valid`; controller `@PostMapping(consumes="application/json",produces="application/json")`; Problem Details for conversion/validation; at least six MockMvc tests: success, missing body, malformed JSON, quantity 0, `415`, cross-tenant `403/404`. Explain why uploading a PDF requires `@RequestPart`/multipart rather than embedding `MultipartFile` in a JSON DTO.

Suggested DTOs:

```java
record InvoiceItemRequest(
    @NotNull @Positive Long productId,
    @NotNull @Min(1) @Max(50) Integer quantity
) {}

record CreateInvoiceRequest(
    @NotNull @Positive Long customerId,
    @NotEmpty java.util.List<@Valid InvoiceItemRequest> items,
    @Size(max=200) String note
) {}
```

`@Valid` on the list element validates each item; the service must still check permissions, pricing, product availability, and invoice state. A body that parses and validates cleanly **never** grants permission to write on behalf of another customer.

## 15. Pre-Release Checklist

- [ ] `Content-Type`/`Accept`, `consumes`/`produces` match the contract.
- [ ] `@RequestBody` uses explicit DTOs, never binding sensitive entities.
- [ ] Missing bodies, malformed JSON, wrong Java types, Bean Validation, and domain errors are clearly separated.
- [ ] `@NotNull/@NotBlank/@Valid`, min/max, and null behavior match OpenAPI.
- [ ] Problem Details implemented and `400/415/406` tested.
- [ ] Unknown properties, coercion, duplicate keys, and media types are controlled.
- [ ] Security/service checks owner/tenant; request bodies do not dictate permissions.
- [ ] Body size/depth limits, multipart handling, logging redaction, and deserialization safety are enforced.
- [ ] Converter customizations have regression tests; MockMvc/integration tests exercise real converters.

**Conclusion:** `@RequestBody` tells Spring MVC to **read the HTTP body**; `HttpMessageConverter` converts bytes into an object matching the **Java type and media type**. Jackson reads JSON, Bean Validation checks DTO constraints, and the service decides permissions and business rules. Separating these roles cleanly ensures accurate `400/415/406` handling, keeps OpenAPI aligned, and protects APIs against untrusted payloads.
