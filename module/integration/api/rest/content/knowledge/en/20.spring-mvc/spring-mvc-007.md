# `consumes`, `produces`, and Content Negotiation Errors

> **Module:** `INTEGRATION_API_REST` — **Spring MVC** chapter. This lesson explains how resource/URI-based REST APIs and HTTP semantics use `Content-Type`, `Accept`, `consumes`, `produces`, and `HttpMessageConverter` to exchange JSON or other formats. Learners implement Java/Spring MVC controllers, distinguish **415/406/400** errors, document OpenAPI, secure endpoints, and test behavior at the HTTP boundary.

## 1. Opening Scenario: Valid URI, Still Getting an Error

Suppose a store exposes `POST /v1/orders`. A client sends:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: text/plain
Accept: application/json

{"productId":"p_17","quantity":2}
~~~

The body looks like JSON, yet the client **declares** it as `text/plain`. Because the controller only accepts `application/json`, Spring can return **`415 Unsupported Media Type`** before invoking the order creation method. Changing `Content-Type` to `application/json` allows the request past the input format check.

Conversely, when the client sends valid JSON but requests XML:

~~~http
GET /v1/orders/ord_916 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/xml
~~~

If the API only provides a JSON representation, the proper outcome is **`406 Not Acceptable`**: the server cannot provide a representation matching the media types accepted by the client.

**Two independent headers:** `Content-Type` describes the **body the client is sending**; `Accept` describes the **response the client wants to receive**. Mixing up the directions is a frequent cause of integration errors.

### Learning Objectives

- Read `Content-Type`, `Accept`, media ranges, wildcards, and quality weights `q` accurately.
- Understand how `consumes`/`produces` constrain handler selection and the role of **message converters** in Spring MVC.
- Distinguish `415` and `406` from `400`, `422`, `401/403`, and server errors.
- Write Java/Spring controllers handling JSON with `201 Location` responses and appropriate Problem Details.
- Verify content negotiation, security, and compatibility using MockMvc/OpenAPI.

## 2. HTTP Syntax: Sent Content Type vs. Accepted Content Type

| Header | Who Sends It? | Meaning | Example |
|---|---|---|---|
| `Content-Type` | Client on requests with body; server on responses with body | Media type of the **representation in transit** | `Content-Type: application/json` |
| `Accept` | Usually client | Media types the client accepts for the **response** | `Accept: application/json` |
| `Accept-Encoding` | Client | Accepted content codings, e.g., gzip; **not** JSON/XML | `Accept-Encoding: gzip` |
| `Content-Encoding` | Body sender | Content coding applied to the payload | `Content-Encoding: gzip` |
| `Accept-Language` | Client | Preferred language; does not choose JSON/XML | `Accept-Language: vi` |
| `Vary` | Server/caches | Request headers influencing representation selection | `Vary: Accept` |

A `GET` without a request body **does not need** `Content-Type`. Adding `Content-Type: application/json` to a GET does not ask the server to return JSON; the right header to request a response format is `Accept: application/json`.

### 2.1. Media Types and the `+json` Suffix

A media type consists of type/subtype, optionally followed by parameters:

~~~http
Content-Type: application/json
Content-Type: application/merge-patch+json
Content-Type: application/vnd.example.order+json
Content-Type: multipart/form-data; boundary=abc123
~~~

- `application/json`: standard JSON.
- `application/merge-patch+json`: JSON Merge Patch, with **update semantics** distinct from a plain JSON document.
- `application/vnd.example.order+json`: vendor media type using the `+json` structured syntax suffix.
- `multipart/form-data`: uses a boundary to separate form parts; not like a single JSON body.

Do not assume every `*+json` carries the **same business semantics**, even though many message converters can read/write them using Jackson.

### 2.2. Media Ranges, Wildcards, and `q` in Accept

~~~http
Accept: application/json
Accept: application/json, application/xml;q=0.5
Accept: application/*;q=0.8, text/plain;q=0.2
Accept: */*
~~~

`q` is the relative quality factor from 0 to 1 (defaulting to 1); `q=0` means **not acceptable** for that range. Wildcards match multiple media types; selection also depends on media range specificity and actual server capabilities.

For example, with a controller specifying only `produces="application/json"`:

| Client `Accept` | Expected Behavior |
|---|---|
| Missing `Accept` or `*/*` | JSON can be returned |
| `application/json` | JSON is accepted |
| `application/json;q=0.8, application/xml;q=1` | JSON is still acceptable since `q>0` and the server does not support XML |
| `application/xml` | `406` if no XML representation exists |
| `application/json;q=0`, no other range covering JSON | JSON rejected, typically `406` |

**Accept is a format preference, not a command forcing the server to support it.** Likewise, a client cannot send `Content-Type: application/xml` to a JSON endpoint expecting the server to guess the body.

## 3. What Do `consumes` and `produces` Do in Spring MVC?

~~~java
@PostMapping(
    path = "/v1/orders",
    consumes = "application/json",
    produces = "application/json"
)
public OrderView create(@RequestBody CreateOrderRequest request) {
    // ...
}
~~~

- `consumes` constrains the **request representation** media type. The body must match an input type the handler accepts.
- `produces` constrains the **response representation** media type. Spring compares against `Accept` to decide whether the handler can serve the requested response type.
- `@RequestBody` asks Spring to pick a matching `HttpMessageConverter` to **read the body** into a Java object.
- When returning an object from `@RestController` or `@ResponseBody`, Spring picks a converter to **write the response** in the negotiated media type.

If path and method match while `Content-Type` fails `consumes`, the typical result is **415**; if `Accept` fails `produces`, the typical result is **406**. These errors happen **before or during handler selection/writing**, without needing business service logic to run.

### 3.1. Handler Selection and Conversion Flow

~~~mermaid
flowchart TD
    A["HTTP request: URI, method, headers, body"] --> B["Spring MVC handler mapping"]
    B --> C{"Request media type matches consumes?"}
    C -- "No" --> X["415 Unsupported Media Type"]
    C -- "Yes" --> D{"Accept matches produces?"}
    D -- "No" --> Y["406 Not Acceptable"]
    D -- "Yes" --> E["HttpMessageConverter reads @RequestBody"]
    E --> F{"Body parseable/valid?"}
    F -- "Invalid JSON" --> Z["400 Bad Request"]
    F -- "Valid" --> G["Controller -> service -> DTO"]
    G --> H["HttpMessageConverter writes response"]
    H --> I["2xx + matching Content-Type"]
~~~

This diagram is a **teaching model**: Spring MVC includes additional steps such as security filters, argument resolvers, validation, exception resolvers, and other mapping conditions. If a request fails multiple conditions simultaneously, the exact error order depends on handler matching and converter resolution; when testing, **hold other conditions constant** to isolate the cause.

### 3.2. Mapping and Converters Are Two Separate "Gates"

Spring may have a Jackson converter supporting both `application/json` and `application/*+json`, yet a handler:

~~~java
@PostMapping(consumes = "application/json")
~~~

does **not automatically** accept `application/vnd.example.order+json` simply because Jackson knows how to parse JSON. The handler's `consumes` condition is evaluated **before** the converter. To support a vendor type, declare it explicitly, for example:

~~~java
@PostMapping(
    path = "/v1/orders",
    consumes = {
        "application/json",
        "application/vnd.example.order+json"
    },
    produces = "application/json"
)
~~~

Similarly, declaring `produces="application/xml"` does not make Spring automatically generate XML without an XML converter and suitable data bindings. Without a matching writer converter, a server-side failure (e.g., failing to write the representation) can occur rather than magic format conversion—never assume changing an annotation alone enables a format.

## 4. Error Matrix: 415, 406, and Easily Confused Errors

| Situation | Example | Appropriate HTTP Status |
|---|---|---|
| Unsupported request body media type | POST sends `text/plain` to a handler with `consumes=application/json` | **415 Unsupported Media Type** |
| Client rejects available response types | GET `Accept: application/xml` when API is JSON-only | **406 Not Acceptable** |
| Valid media type but broken JSON syntax | `Content-Type: application/json`, body `{"id":` | **400 Bad Request** |
| Parseable JSON missing required fields / failing validation | `quantity=0`; depends on contract | **400** or **422 Unprocessable Content** |
| Unauthenticated or unauthorized request | Missing/expired token or missing scope | **401** or **403** |
| Right media type, but business state disallows change | Canceling an already-delivered order | **409 Conflict** |
| `If-Match` no longer matches | Client edits using stale ETag | **412 Precondition Failed** |
| Server cannot write representation due to converter/config bug | Declares XML without an XML converter | Server **5xx**, never mask indiscriminately as 406 |

`415` refers to **the request content type**; `406` refers to **the response content type**. `400` refers to an unreadable/unparseable request even when the media type is valid. Validation may follow `400` or `422` by convention; the API must define and test it consistently.

### 4.1. How to Isolate Errors

Starting from a valid JSON `POST` with `Accept: application/json`, change **only `Content-Type`** to `text/plain` → 415. Keep JSON `Content-Type` and change **only `Accept`** to `application/xml` → 406 when the API only returns JSON. Keep both headers valid and make the JSON malformed → 400. Vary one variable at a time to identify which layer rejected the request.

### 4.2. Missing Headers, Bad Syntax, and Empty Bodies

- POST with a body but no `Content-Type`: if `consumes` requires JSON, the request usually fails to match and may get `415`; do not assume the server sniffs JSON.
- `Content-Type: application/json` with an empty body when `@RequestBody` is required: typically `400` because no readable body is present.
- `Content-Type: application/json; charset=UTF-8`: includes a charset parameter yet remains JSON; standard UTF-8 parsers handle it normally. Do not use an unsupported charset list to obscure media type differences.
- Bodies compressed with a bad/unsupported `Content-Encoding` must be handled at the decoding layer; **do not** conflate compression with `Accept` or `consumes`.

Never send `406` merely because the **request payload has invalid types**. And never send `415` because the client wants a **response format** the server cannot produce.

## 5. Implementing a Java/Spring MVC Controller

Examples use Spring Boot 3.x/Spring MVC 6.x, Java 17+, Bean Validation, and Spring Security. The resource is an order; input DTOs carry only client-permitted fields, and responses use independent DTOs. Classes are shown as slices, not a complete runnable application with database/config.

### 5.1. DTOs: Separating Request, Response, and Domain

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
    @NotBlank String productId,
    @NotNull @Min(1) Integer quantity
) {}

public record OrderView(
    String id,
    String status,
    String currency,
    String totalAmount
) {}
~~~

DTOs do not let clients supply `ownerId`, `tenantId`, `status=PAID`, or `totalAmount`. The service computes prices and enforces backend permissions. `@Valid` checks declared annotations, yet **does not make input trustworthy**: you still must verify product existence, quotas, tenant, and business rules.

### 5.2. Controller for JSON GET and POST

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public ResponseEntity<OrderView> read(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt caller) {
        OrderView order = orders.readVisible(caller.getSubject(), id);
        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .body(order);
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    public ResponseEntity<OrderView> create(
            @AuthenticationPrincipal Jwt caller,
            @Valid @RequestBody CreateOrderRequest request) {
        OrderView created = orders.createAuthorized(
            caller.getSubject(), request);

        // Server-issued ID guaranteed to be a safe path segment.
        URI location = URI.create("/v1/orders/" + created.id());
        return ResponseEntity.created(location)
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .body(created);
    }
}

interface OrderService {
    OrderView readVisible(String subject, String id);
    OrderView createAuthorized(
        String subject, CreateOrderRequest request);
}
~~~

**Key behaviors to remember:**

- `GET` declares `produces` and **no `consumes`** because it takes no request body.
- `POST` declares both: JSON input, JSON output.
- On creation, `201 Created` and `Location` point to the new resource. A relative URI as shown is valid; a system can return an absolute URI built from a trusted configured public base URL if the contract requires it.
- With `@RestController`, Java objects serialize into the response; never hand-concatenate JSON strings.
- `@PreAuthorize` requires active **method security** configuration and a Resource Server-verified JWT; the service must check object/tenant permissions. `consumes`/`produces` are **not** authentication/authorization mechanisms.
- Never return JPA entities directly: doing so risks leaking internal fields, lazy-loading/N+1 bugs, or breaking schemas when DB columns change.

### 5.3. Supporting Multiple Formats Requires Explicit Publication

You can declare `produces={"application/json","application/vnd.example.order+json"}` when both genuinely share schema/semantics and converter support. If formats differ, provide appropriate handlers/DTOs/converters rather than merely appending media type strings. When multiple handlers share path+method, test `Accept: */*` and missing `Accept` to avoid ambiguous mappings; JSON-only APIs usually stick to one `produces`.

### 5.4. Use Media Types with Accurate Semantics

For `PATCH` via JSON Merge Patch, declare `consumes="application/merge-patch+json"` and properly implement RFC 7396, `If-Match`, field allowlists, and authorization. A converter capable of parsing JSON **does not** implement merge semantics on its own: in Merge Patch, `null` usually means deleting a property.

## 6. Role of `HttpMessageConverter` and Content Negotiation Config

`@RequestBody` and `@ResponseBody` go through message converters. Typically, an app with Jackson on the classpath registers a JSON converter; `StringHttpMessageConverter` handles plain text; XML converters require dedicated dependencies/config if the API supports XML.

| Component | What It Solves | What It **Does Not** Solve |
|---|---|---|
| `consumes` | Does the handler accept this input media type? | Does not parse JSON or validate schemas |
| `produces` | Can the handler serve the requested response media type? | Does not add XML/CSV serializers on its own |
| `HttpMessageConverter` | Converts bytes ↔ Java objects by media type/Java type | Does not replace security, validation, or business semantics |
| `@Valid` | Checks declared Bean Validation constraints | Does not verify permissions or business rules |
| `@RestControllerAdvice` | Handles exceptions/Problem Details | Does not ensure clients accept the error format when `Accept` conflicts |

### 6.1. Annotations Alone Do Not Enable XML

Declaring `produces={"application/json","application/xml"}` without an XML converter causes response writing to **fail**; annotations do not supply XML serialization.

### 6.2. Do Not Guess Formats from URL Extensions Automatically

Prefer `Accept` and explicitly published media types. If supporting `?format=xml` or `.xml` suffixes, explicitly configure precedence relative to `Accept`, verify converters, and check 406 behavior. Never rely on user-supplied extensions to serve potentially dangerous content types.

### 6.3. Response `Content-Type` and Caching

The server must set `Content-Type` to match the actual representation. When the same URI serves JSON vs. CSV/XML based on `Accept`, emit `Vary: Accept` where appropriate so caches separate representations. If representations also vary by language, consider `Vary: Accept-Language`; if they vary by user permissions, partition caches or use `Cache-Control: private` or `no-store` per policy—**never rely solely on `Vary` to protect private data**.

When emitting strong `ETag` validators, ensure they reflect the selected representation rather than reusing a strong ETag across byte-different JSON and CSV responses. Never share public cache keys for personalized order data.

## 7. Returning Proper Errors When Client and Server Cannot Agree

### 7.1. Structuring Errors with Problem Details

When the client accepts JSON and the server can emit Problem Details, a 415 response can look like:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Unsupported Media Type",
  "status": 415,
  "code": "REQUEST_MEDIA_TYPE_NOT_SUPPORTED",
  "detail": "This endpoint accepts application/json."
}
~~~

For 406, be careful: if a client sends `Accept: application/xml` and the server **cannot generate XML**, forcing an `application/problem+json` error body may still conflict with the client's format preference. A `406` response **with no body** or an error representation the client accepts is simple and valid.

~~~http
HTTP/1.1 406 Not Acceptable
Cache-Control: no-store
Content-Length: 0
~~~

Do not force a JSON exception handler to serialize JSON at all costs. In HTTP, an error body is still a representation and should respect compatibility rules where feasible; in some contexts servers choose to explain errors rather than strictly honoring `Accept`, yet policy must be explicit and avoid converter error loops.

### 7.2. Illustrative Spring `@RestControllerAdvice`

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotAcceptableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class MediaTypeErrorAdvice {
    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    ResponseEntity<Void> unsupportedRequestMediaType() {
        // Empty body avoids forcing an unaccepted response media type.
        return ResponseEntity.status(HttpStatus.UNSUPPORTED_MEDIA_TYPE)
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @ExceptionHandler(HttpMediaTypeNotAcceptableException.class)
    ResponseEntity<Void> unacceptableResponseType() {
        return ResponseEntity.status(HttpStatus.NOT_ACCEPTABLE)
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> unreadableJson() {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setType(URI.create(
            "https://api.example.test/problems/malformed-body"));
        problem.setTitle("Invalid request body");
        problem.setProperty("code", "MALFORMED_REQUEST_BODY");
        // Do not return exception.getMessage(): may leak payload details.
        return ResponseEntity.badRequest()
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }
}
~~~

This snippet opts for **bodyless** `415` and `406` to avoid forcing a response type. For `400`/`ProblemDetail`, test fallback behavior when `Accept` is incompatible. Spring supports Problem Details via `ResponseEntityExceptionHandler`/Boot config; avoid overlapping handlers.

`HttpMessageNotWritableException` is a **server response-writing error**, not a 406 when the client already accepted the media type. For `400` from malformed bodies, never echo raw bodies or stack traces.

## 8. Security: Media Types Are Not a Trust Boundary

`Content-Type: application/json` **does not guarantee** a valid or trustworthy body. Validate DTOs, limit size/depth, and never bind directly onto JPA entities or accept `isAdmin`/`tenantId` from callers.

Scenarios to check:

- **Authentication/authorization:** verify tokens, scopes, owner/tenant, and resource permissions; 401/403 are not negotiation errors. Protect endpoints in security filters and services rather than using `produces` to hide responses.
- **Cross-origin:** `application/json` in certain browser requests triggers CORS preflight; CORS is not authentication. With cookies/sessions, configure proper CSRF protections; never rely on `Content-Type` as a substitute for CSRF protection.
- **Content-type confusion:** never "sniff" JSON out of an arbitrary `text/plain` payload; for file downloads, emit `Content-Type` and `X-Content-Type-Options: nosniff` where appropriate. Never render unsanitized data as HTML just because a client asks for `text/html`.
- **Resource limits:** cap `Content-Length`/actual byte sizes, decompression ratios, and request rates; a validly typed yet huge JSON payload can still exhaust memory.
- **Logs and Problem Details:** log error codes, endpoint templates, and correlation IDs; never log tokens or PII-laden bodies to explain 415/400 failures.

Never return the same private-data response to every caller just because they all send `Accept: application/json`. Content negotiation **selects the representation**, while security **selects what data may be disclosed**.

## 9. OpenAPI 3.1 Describing Input/Output Media Types

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create order, consume and produce JSON
      security: [{bearerAuth: []}]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              schema: {type: string, format: uri-reference}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400': {description: Invalid JSON or input}
        '401': {description: Unauthenticated}
        '403': {description: Forbidden to create}
        '406': {description: Cannot produce response matching Accept}
        '415': {description: Unsupported request media type}
  /v1/orders/{id}:
    get:
      summary: Read order in JSON format
      security: [{bearerAuth: []}]
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Order representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '404': {description: Not found or not disclosed}
        '406': {description: Requested response media type not supported}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  schemas:
    CreateOrder:
      type: object
      required: [productId, quantity]
      additionalProperties: false
      properties:
        productId: {type: string, minLength: 1}
        quantity: {type: integer, minimum: 1}
    Order:
      type: object
      required: [id, status, currency, totalAmount]
      properties:
        id: {type: string}
        status: {type: string}
        currency: {type: string}
        totalAmount: {type: string}
~~~

In OpenAPI 3.x, `requestBody.content` declares supported **request media types**; `responses.*.content` declares **response media types**. This mirrors `consumes`/`produces`. `Accept` and `Content-Type` belong to HTTP negotiation; do not add them as ordinary parameters just to describe JSON.

Documentation does not install converters or ensure Spring returns the intended status: test the real controller, especially `406/415`. Never advertise `application/xml` in OpenAPI when runtime only has a JSON converter; error responses can return `application/problem+json` **when accepted by the client**, or omit a body per policy.

## 10. Testing with Spring MockMvc

The assertions below assume a `@WebMvcTest` or integration test with Spring Security active, `spring-security-test`, a mocked `OrderService`, and fixtures; this is **not a standalone test class**.

~~~java
// Static imports from MockMvcRequestBuilders, MockMvcResultMatchers,
// SecurityMockMvcRequestPostProcessors.jwt, Mockito, MediaType...

mockMvc.perform(get("/v1/orders/ord_916")
        .with(jwt().authorities(new SimpleGrantedAuthority(
            "SCOPE_orders.read")))
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON));

mockMvc.perform(get("/v1/orders/ord_916")
        .with(jwt().authorities(new SimpleGrantedAuthority(
            "SCOPE_orders.read")))
        .accept(MediaType.APPLICATION_XML))
    .andExpect(status().isNotAcceptable()); // 406

mockMvc.perform(post("/v1/orders")
        .with(jwt().authorities(new SimpleGrantedAuthority(
            "SCOPE_orders.write")))
        .contentType(MediaType.TEXT_PLAIN)
        .accept(MediaType.APPLICATION_JSON)
        .content("{\"productId\":\"p_17\",\"quantity\":2}"))
    .andExpect(status().isUnsupportedMediaType()); // 415

mockMvc.perform(post("/v1/orders")
        .with(jwt().authorities(new SimpleGrantedAuthority(
            "SCOPE_orders.write")))
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .content("{\"productId\":"))
    .andExpect(status().isBadRequest()); // 400
~~~

Additional tests to include: valid POST → `201` + Location + JSON; GET without `Accept` → JSON; GET `Accept: application/json;q=0` → `406` if no other media range matches; POST vendor `+json` → `415` when `consumes` only allows standard JSON; POST `Content-Type: application/json` with `Accept: application/xml` → `406` when producing JSON only.

**Important:** when testing `406/415`, assert that **the order-creation service is never called**, preventing side effects before realizing content negotiation cannot succeed. Test with valid authentication so 401/403 is not confused with 406/415. Malformed body tests must pass valid `Content-Type` and `Accept`, or the request may be stopped before parsing.

## 11. Practice Exercise

**Context:** A system exposes `POST /v1/products` accepting JSON and `GET /v1/products/{id}` returning JSON. One partner wants to send YAML, a browser sends `Accept: text/html`, and another client sends JSON with wrongly typed fields. The API team plans to add vendor JSON `application/vnd.example.product+json`.

**Tasks:**

1. Design a Spring controller with `consumes=application/json` and `produces=application/json`; POST creation returns `201 Location`.
2. Write four HTTP requests: valid JSON, `Content-Type: text/plain`, `Accept: application/xml`, and malformed JSON; predict **201/415/406/400** under valid authentication.
3. Explain why having a Jackson JSON converter does not mean `consumes=application/json` accepts all `*+json`, and why `produces=application/xml` alone is not enough to serialize XML.
4. Deliberately add vendor JSON: update mappings, converter/tests, and OpenAPI to match the contract; check responses when `Accept: */*`.
5. Write at least eight MockMvc cases, including empty body, `q=0`, missing `Accept`, 401/403, and verifying the service **does not execute on 406/415**.
6. Propose a Problem Details policy, `Vary: Accept` when serving multiple representations, and input/tenant protections.

**Hint:** Changing `Accept` to XML does not give the server an XML converter. Never use 415 for malformed JSON, nor 406 for an unsupported request `Content-Type`. Outputs must match what is truly serialized and appear only after authorization/validation succeed.

## 12. Key Takeaways

- `Content-Type` describes the body **being sent**; `Accept` describes the response **desired**.
- `consumes` evaluates input media types; `produces` evaluates response capabilities. Converters handle bytes ↔ objects.
- **415** is for unsupported request media types; **406** is for responses unable to satisfy `Accept`; **400** is for unreadable bodies despite valid media types.
- Annotations do not replace serializers, authorization, validation, cache policies, or OpenAPI contracts.
- Test `406/415` with requests valid in all other respects; verify no side effects occurred.

Mastering these boundaries enables Spring MVC REST APIs to **negotiate content consistently**, diagnose errors accurately, and evolve formats without accidentally breaking contracts or widening access.
