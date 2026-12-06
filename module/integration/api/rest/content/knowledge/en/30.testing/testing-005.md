# Testing Methods, Status Codes, Headers, and Media Types in REST APIs

A REST endpoint can return JSON containing the right data and still violate the HTTP contract: `POST` returns `200 OK` instead of `201 Created` after creating a resource; `DELETE` returns `204 No Content` yet includes a body; `PATCH` accepts the wrong media type; the API returns `401` without `WWW-Authenticate`; or the frontend cannot read `Location` over CORS. These mismatches break clients, caching, retries, security, and integrations even when service unit tests stay green.

This lesson belongs to the **Testing** chapter of the `INTEGRATION_API_REST` module, where learners practice designing REST APIs around resources/URIs, HTTP methods/status codes, pagination, caching, idempotency, OpenAPI, authentication, and authorization using Java/Spring or equivalent stacks. The goal is to turn **externally observable HTTP contracts** into repeatable tests: requests use the right method, and responses carry the right status code, critical headers, and media types across both success and error paths.

The running example is `orders-api` with `GET /v1/orders/{id}`, `POST /v1/orders`, `PATCH /v1/orders/{id}`, and `DELETE /v1/orders/{id}`. The API uses JSON, Bearer access tokens, `ETag` for conditional updates, and `application/problem+json` for errors. Code snippets are design/test patterns; when integrating into a project, wire them to your repository, validators, and resource server matching your Spring version.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Design a test matrix based on **method + URI + request headers/body + response status/headers/body**, rather than comparing JSON alone.
2. Verify the semantics of `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`, and proper `405 Method Not Allowed`/`Allow` responses.
3. Distinguish `200`, `201`, `202`, `204`, `304`, `400`, `401`, `403`, `404`, `405`, `406`, `409`, `412`, `415`, `422`, `428`, `429`, and `5xx` according to **contract**.
4. Verify `Content-Type`, `Accept`, `Location`, `ETag`, `If-Match`, `Cache-Control`, `Vary`, `WWW-Authenticate`, `Retry-After`, and CORS when applicable.
5. Write `MockMvc` tests and real HTTP server integration tests; recognize the limits of mocking Security, HTTP codecs, filters, and gateways.

## 2. What Is HTTP Contract Testing?

In a REST API, the contract is broader than DTO structure. One interaction can be described as:

```text
Inputs:
  METHOD + URI + path/query
  Authorization + Accept + Content-Type + conditional headers
  Body (if supported by method), schema, and business preconditions

Outputs:
  HTTP status + response headers + media type
  Body matching status and schema
  Resource state changes, access control, caching, and side effects
```

A `POST /v1/orders` test should not stop at `jsonPath("$.id")`; verify that the server creates the new resource, returns `201 Created`, sets `Location` to the created resource, returns a contracted JSON body, and ensures retries with the same idempotency key do not create a second record if idempotency is promised.

| Testing Layer | Scope | Bugs Easily Caught | Limitations |
|---|---|---|---|
| Service unit test | Business rules in Java | State validation, ownership, calculations | Does not prove HTTP method/status/headers |
| MVC contract test (`MockMvc`) | Spring handler mapping, validation, serialization, exception advice, enabled filters | `405/406/415`, `Content-Type`, `Location`, error body, HTTP permissions | Opens no socket; tests no gateway/TLS |
| Real HTTP integration test | Web server + JSON codecs + Security + database/test container | Final HTTP responses, headers, content negotiation, transactions | May bypass production CDN/proxies |
| End-to-end/gateway test | Ingress, CORS, auth, caching, routing, CDN per environment | Headers stripped by gateway, wrong caching, edge auth | Slower and infra-dependent; test critical paths only |
| Consumer/provider contract | Expectations between producer and client or OpenAPI spec | Breaking API changes before release | Does not replace security/side-effect tests |

Every test should answer a meaningful question: “If a client sends **this exact request**, does it receive **this exact HTTP behavior**?” Avoid asserting internal details like Java method names or repository call counts unless behavior strictly requires it.

### How to Build a Contract Matrix

1. Start from resources, methods, and business rules: which URLs exist, who may call them, and whether side effects occur.
2. List the **happy path** for each method: status, required headers, media type, body, and post-call resource state.
3. List **negative paths**: missing authentication, missing permissions, invalid body, wrong method, unsupported `Accept`/`Content-Type`, missing resource, failed precondition, quota exceeded.
4. List tricky cases: `HEAD` without body, `204` without body, `304` with ETag, idempotent retries, gateway-level errors.
5. Choose a test layer close enough to HTTP to catch the defect. Some scenarios appear at multiple layers for different goals; avoid duplicating the entire matrix at every layer.

## 3. Testing HTTP Methods

The HTTP method is part of resource semantics, not merely a routing string. Verify that **supported methods behave properly**, unsupported methods are rejected, and middleware does not inadvertently alter requests.

| Method | Typical REST Scenario | What to Verify |
|---|---|---|
| `GET` | Fetch resource or collection | Causes no business state mutation; right status/body/media type; caching supported if contracted |
| `HEAD` | Fetch resource metadata | Matches GET semantics **without a response body**; appropriate HTTP headers |
| `POST` | Create order or submit command | `201` with `Location` when creating a resource; `202` when queuing a job; distinguish retries/idempotency |
| `PUT` | Create/replace representation at known URI | Clear replacement and idempotency contract; `200/204` or `201` if creating |
| `PATCH` | Partially update resource | Supported patch media type; preconditions like `If-Match`, permissions, and conflicts |
| `DELETE` | Delete resource | Usually `204` with no body; repeated calls may return `204` or `404` while staying idempotent in **effect** |
| `OPTIONS` | Method discovery or CORS preflight | Distinguish plain OPTIONS from preflight carrying `Origin`/`Access-Control-Request-Method` |

**Safe vs idempotent:** `GET`/`HEAD` are designed to be semantically *safe* (requiring no caller-intended side effects), while `PUT`/`DELETE` are *idempotent* in intended effect—repeated calls may yield different status codes. `POST`/`PATCH` are not idempotent by default; they can be made idempotent via explicit contracts. Writing access logs or metrics counters on GET does not by itself make GET an unsafe business method.

Example testing a disallowed method:

```http
PUT /v1/orders/ord_42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json

{"status":"PAID"}
```

If the resource only supports GET, HEAD, PATCH, and DELETE, the API can return:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, DELETE
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Method Not Allowed",
  "status": 405
}
```

`Allow` on 405 is an important HTTP requirement: it lists the methods currently supported by the target resource. Frameworks may automatically add `OPTIONS`/`HEAD` based on handler mappings, so tests should check **the expected method set for the deployment contract** rather than locking down header text order. `405` means the server **recognizes the method** but disallows it on the target resource; `501 Not Implemented` is for methods the server does not support at all, not a generic fallback for unmapped URLs.

A practical Spring MVC note: `@GetMapping` supports HEAD automatically via the framework; tests should verify the HEAD body is genuinely empty and headers match. `OPTIONS` may be handled by Spring MVC, Spring Security CORS, gateways, or proxies; test the real path, especially when preflight requests carry no Bearer token.

## 4. Testing Status Codes by Scenario

Never write tests asserting “any 2xx status” when the contract specifies `201` or `204`. Status codes directly drive client behavior, caching, polling, and retries.

### 4.1. Success and Conditional HTTP Outcomes

| Scenario | Expected Status | Additional Checks |
|---|---|---|
| `GET /v1/orders/{id}` found | `200 OK` | JSON body, `Content-Type`, `ETag`, or cache policy if defined |
| `POST /v1/orders` creates resource immediately | `201 Created` | `Location`, representation/ETag per contract, created resource is readable |
| `POST /v1/report-jobs` enqueues job | `202 Accepted` | `Location` pointing to job/status endpoint; job is not assumed complete yet |
| `DELETE /v1/orders/{id}` completes without body | `204 No Content` | No body; no JSON `null` or `{}` emitted |
| `PUT`/`PATCH` updates and returns representation | `200 OK` | New body/version/ETag |
| `PUT`/`PATCH` updates without returning representation | `204 No Content` | No body, version header per contract |
| Conditional `GET` with matching ETag | `304 Not Modified` | No body; required cache/validator headers |

`201` does not obligate every system to return a body representation, though in this lesson's contract the create-order endpoint returns a JSON body and `Location`. `204` terminates right after the headers: there is no message body. For `304`, send no body; preserve validators and permitted headers rather than treating 304 as a random empty-body 200.

### 4.2. Client Errors, Security, and Dependency Errors

| Condition | Typical Status | Distinctions to Watch |
|---|---|---|
| Malformed JSON or invalid syntax parameters | `400 Bad Request` | Could not parse/validate per contract |
| Missing, expired, or invalid token | `401 Unauthorized` | `WWW-Authenticate` appropriate for Bearer |
| Authenticated, lacking order scope/permission | `403 Forbidden` | Do not confuse with 401; may choose 404 to hide existence per policy |
| Resource does not exist | `404 Not Found` | Do not leak another user's data in errors |
| Method disallowed on resource | `405 Method Not Allowed` | Requires `Allow` |
| `Accept` requests unsupported representation | `406 Not Acceptable` | Reflects response media negotiation |
| Resource state conflicts with business rule | `409 Conflict` | Distinct from HTTP precondition version mismatch |
| `If-Match` does not match current ETag | `412 Precondition Failed` | Conditional update rejected |
| Request `Content-Type` unsupported by endpoint | `415 Unsupported Media Type` | Distinct from `406` |
| Syntactically/schema-valid JSON violating business rules | `422 Unprocessable Content` per contract | Spring Bean Validation defaults to 400 unless mapped |
| API mandates `If-Match` and client omits it | `428 Precondition Required` if enforced by policy | Distinct reason from 412 |
| Quota/rate limit exceeded | `429 Too Many Requests` | May include `Retry-After`/rate-limit headers |
| Dependency timeout when API acts as gateway | `504 Gateway Timeout` | Not 408, which relates to server waiting on client request |
| Service temporarily unavailable | `503 Service Unavailable` | Retry-After if a reasonable retry window is known |

`409` and `412` specifically must stay distinct: a paid order that business rules forbid modifying can return `409`; a `PATCH` with `If-Match: "v6"` when the current ETag is `"v7"` must return `412` and perform no mutation. If the contract omits `If-Match`, an equivalent concurrency mechanism and dedicated test are needed.

`401` has specific HTTP rules regarding `WWW-Authenticate`. For Bearer authentication, for example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

`403` is for valid credentials lacking sufficient permissions; error contracts may use `application/problem+json` without exposing internal details. When testing via `MockMvc` with synthetic JWTs, add real-JWT integration tests verifying signature, issuer, audience, expiry, and public keys. `spring-security-test`'s `jwt()` does not prove real JWT decoding works.

## 5. Testing Headers: Check Direction and Semantics

Some headers are **request headers** sent by clients, while others are **response headers** returned by servers. Tests checking only bodies miss this vital part of the contract.

| Header | Direction | When to Test | Common Pitfalls |
|---|---|---|---|
| `Authorization` | Request | Bearer token, 401/403 per security | Relying on `Origin` instead of authentication |
| `Accept` | Request | Content negotiation | Confusing with `Content-Type` |
| `Content-Type` | Bidirectional | Request body type, response representation type | Exact-matching strings with charset/params instead of media type |
| `Location` | Response | 201 Created, 202 jobs | Relative URIs are valid; never hardcode env domains |
| `ETag` | Response | Versioning/caching/conditional requests | Missing quotes; misusing weak ETags with `If-Match` |
| `If-Match` | Request | Conditional PATCH/PUT/DELETE | Failing to check precondition atomically on write |
| `If-None-Match` | Request | Conditional GET/HEAD | Returning 200 instead of 304 |
| `Cache-Control` | Response | Preventing sensitive data caching, freshness rules | Public caching on order data |
| `Vary` | Response | Response varies on `Accept`/`Origin`/other request headers | CDN serving wrong cached representation |
| `WWW-Authenticate` | Response | 401 authentication challenge | Returning 401 without a challenge |
| `Retry-After` | Response | 429/503 when retry timing is known | Retry storms or retrying non-idempotent mutations |
| `Access-Control-Allow-Origin` | Response | Cross-origin browser calls | CORS does not replace auth; must appear on shared actual responses |
| `Access-Control-Allow-Methods/Headers` | Preflight response | OPTIONS before custom headers/methods | Different from 405's `Allow` |
| `Access-Control-Expose-Headers` | Response | JavaScript needs to read `Location`/`ETag` | Confusing with Allow-Headers |

### 5.1. Location and Resource URIs

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json

{"id":"ord_42","status":"PENDING"}
```

`Location` may be a relative URI reference; clients resolve it against the request URL. Tests should verify the URI points to the created resource and can be fetched via `GET`, without demanding an absolute URI if the contract allows relative ones. Never conclude 201 works merely because a service repository returned an entity.

### 5.2. ETag and Conditional Updates

```http
GET /v1/orders/ord_42 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
```

```http
HTTP/1.1 200 OK
ETag: "7"
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord_42","status":"PENDING","version":7}
```

The client then sends `PATCH`:

```http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "7"
Content-Type: application/json
Authorization: Bearer <token>

{"deliveryNote":"Leave at reception"}
```

If the order has moved to version 8, the server returns `412 Precondition Failed` and **persists no changes**. `If-Match` uses **strong comparison** per HTTP; avoid raw string equality if full entity-tag list/`*` syntax must be supported. Version checks must execute within the same atomic operation (conditional update/transaction) to avoid TOCTOU. `ETag` may be an opaque validator rather than exposing DB version numbers; `"7"` is purely illustrative.

For cache checks, `GET` with a matching `If-None-Match` can return `304 Not Modified` with no body and appropriate cache headers. Sensitive order data can use `Cache-Control: no-store` even when the server provides ETags for concurrency control; ETag does not automatically mandate public caching.

### 5.3. Comparing Headers in Tests

Header names are case-insensitive; header values carry specific semantics. Avoid:

- Asserting exact item ordering in `Allow` when frameworks may add HEAD/OPTIONS legitimately.
- Checking `Content-Type` via exact string equality with `application/json` if responses validly carry `charset=UTF-8`; use media-type compatibility checks.
- Asserting exact numeric `Content-Length` values when HTTP servers may use chunked transfer or compression.
- Assuming `Retry-After` is always an integer: HTTP allows delta-seconds or HTTP-date.
- Comparing `Vary` as a single literal string when multiple components contribute different request headers.

Conversely, **certain headers must be checked quite strictly**: `Location` must point to the right resource, `WWW-Authenticate` must carry the right scheme, `ETag` must be a consistent validator, and `Cache-Control` must never contradict sensitive-data rules.

## 6. Media Types: Accept vs Content-Type

Request `Content-Type` states the format of the body sent by the client; `Accept` states what format the client wants back. Response `Content-Type` states the actual format returned by the server.

| Request | Endpoint Contract | Expected Outcome |
|---|---|---|
| POST with `Content-Type: application/json` and valid JSON | Endpoint `consumes=application/json` | Body parsed; status per business logic |
| POST with `Content-Type: text/plain` | Endpoint accepts JSON only | `415 Unsupported Media Type` |
| GET with `Accept: application/json` | Endpoint `produces=application/json` | `200` and response `Content-Type: application/json` |
| GET with `Accept: application/xml` | Endpoint returns JSON only, no matching representation | `406 Not Acceptable` |
| POST with JSON Content-Type but malformed body | Server accepts media type but cannot parse JSON | `400 Bad Request`, not 415 |
| Error returning Problem Details | Error contract uses RFC 9457 | `Content-Type: application/problem+json` and matching `type/title/status` |

`application/json` and `application/problem+json` are **two distinct media types**. An endpoint can return plain JSON on success and Problem Details on errors; tests should not force error responses to carry `application/json` just because the request body was JSON. `application/*+json` follows specific content-negotiation rules; support depends on the endpoint/framework.

**Media types with parameters:** `application/json;charset=UTF-8` still has JSON media type. Never hardcode raw header strings when the intent is checking JSON compatibility; in `MockMvc`, use `content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)`. If the contract mandates a specific profile/charset/version, assert those parameters explicitly.

For example, APIs supporting `application/merge-patch+json` or `application/json-patch+json` must declare `consumes` on PATCH and test the syntax/semantics of that patch format. Merely using `@PatchMapping` does not make a server understand JSON Merge Patch or JSON Patch automatically.

```mermaid
flowchart TD
    R[Receive HTTP request] --> M{Valid Method + URI?}
    M -->|No| A[404 or 405 + Allow]
    M -->|Yes| C{Request Content-Type supported?}
    C -->|No| E[415]
    C -->|Yes| N{Accept has supported representation?}
    N -->|No| F[406]
    N -->|Yes| V[Deserialize + validate + authorize]
    V -->|Bad request| B[400 or 422]
    V -->|Unauthorized| S[401 or 403]
    V -->|Valid| O[Execute and return status per contract]
```

This diagram illustrates the outcome categories to test, **not a strict evaluation order** enforced identically by all frameworks. In real applications, authentication filters may return 401 before MVC checks 415/406; never write a test assuming a request with both an invalid token and a bad media type must return 415. To test each condition, keep all other inputs valid.

## 7. Java/Spring MVC Example: Exposing the Contract for Testing

Build a small controller with GET, POST, PATCH, and DELETE so HTTP success and error states can be tested. Examples use Java 17, Spring Boot 3, Spring MVC, and Jakarta Validation. Business logic sits behind `OrderService`; concurrency checks must be executed **atomically on write** by the service/repository, while the controller forwards requests and builds responses.

### 7.1. Resource and Request DTOs

```java
package com.example.orders.api;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

record CreateOrderRequest(
        @NotBlank String sku,
        @Min(1) int quantity) {}

record UpdateOrderRequest(@NotBlank String deliveryNote) {}

record OrderView(String id, String status, long version) {}

interface OrderService {
    OrderView find(String id);
    OrderView create(CreateOrderRequest request);
    // Service must verify If-Match via strong comparison at write time.
    OrderView updateNote(String id, UpdateOrderRequest change,
                         String ifMatch);
    void delete(String id);
}

final class OrderNotFoundException extends RuntimeException {}
final class VersionMismatchException extends RuntimeException {}
final class MissingPreconditionException extends RuntimeException {}
```

A simple JSON representation is chosen for the example. `version` illustrates ETag; production systems may use opaque validators without exposing DB version numbers. To test GET/POST/PATCH HTTP behavior, `OrderService` is mocked at the MVC layer, while integration tests must verify real persistence and concurrent updates.

### 7.2. Controller Returning Contracted Statuses and Headers

```java
package com.example.orders.api;

import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    private static String etag(OrderView view) {
        return "\"" + view.version() + "\""; // illustrative strong ETag
    }

    @GetMapping(value = "/{id}",
                produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> get(@PathVariable String id) {
        OrderView view = orders.find(id);
        return ResponseEntity.ok()
                .eTag(etag(view))
                .cacheControl(CacheControl.noStore())
                .body(view);
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE,
                 produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest input) {
        OrderView created = orders.create(input);
        URI resource = URI.create("/v1/orders/" + created.id());
        return ResponseEntity.created(resource)
                .eTag(etag(created))
                .cacheControl(CacheControl.noStore())
                .body(created);
    }

    @PatchMapping(value = "/{id}",
                  consumes = MediaType.APPLICATION_JSON_VALUE,
                  produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> updateNote(
            @PathVariable String id,
            @RequestHeader(name = HttpHeaders.IF_MATCH, required = false)
            String ifMatch,
            @Valid @RequestBody UpdateOrderRequest change) {
        if (ifMatch == null || ifMatch.isBlank()) {
            throw new MissingPreconditionException();
        }
        OrderView changed = orders.updateNote(id, change, ifMatch);
        return ResponseEntity.ok()
                .eTag(etag(changed))
                .cacheControl(CacheControl.noStore())
                .body(changed);
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        orders.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

The behaviors are explicit and testable: `GET` returns `200` JSON with ETag; `POST` returns `201` and `Location`; `PATCH` requires `If-Match` and returns `200` JSON with a new ETag; `DELETE` returns `204` with no body. In this example, PATCH uses a JSON body with `deliveryNote` per custom contract—**not** `JSON Patch`/`JSON Merge Patch`. If production supports those standards, use their dedicated media types and handlers.

The controller declares `Cache-Control: no-store` on order responses because order data is sensitive; do not assume having an ETag implies CDN caching. `Location` is a relative URI reference valid under the example contract; behind a reverse proxy, tests must confirm the public URI seen by clients after the gateway.

### 7.3. Mapping Domain Errors to Problem Details

```java
package com.example.orders.api;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrors {
    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound() {
        return error(HttpStatus.NOT_FOUND, "Order not found");
    }

    @ExceptionHandler(VersionMismatchException.class)
    ResponseEntity<ProblemDetail> preconditionFailed() {
        return error(HttpStatus.PRECONDITION_FAILED,
                     "Order version changed");
    }

    @ExceptionHandler(MissingPreconditionException.class)
    ResponseEntity<ProblemDetail> preconditionRequired() {
        return error(HttpStatus.PRECONDITION_REQUIRED,
                     "If-Match is required");
    }

    private static ResponseEntity<ProblemDetail> error(
            HttpStatus status, String detail) {
        ProblemDetail body =
                ProblemDetail.forStatusAndDetail(status, detail);
        body.setTitle(status.getReasonPhrase());
        return ResponseEntity.status(status)
                .contentType(MediaType.parseMediaType(
                        "application/problem+json"))
                .cacheControl(CacheControl.noStore())
                .body(body);
    }
}
```

Errors raised by MVC before reaching the controller—such as bad JSON, validation failures, 405, 406, and 415—may pass through Spring's exception resolver with a different body structure unless configured uniformly. Spring Boot supports Problem Details depending on configuration/version, or you can extend `ResponseEntityExceptionHandler`. **Tests must verify the actual error responses** rather than assuming all exceptions automatically yield `application/problem+json` just because three handlers were written above.

A complete application also needs a `SecurityFilterChain` validating Bearer JWTs (issuer/audience/expiry and scopes); the service must enforce per-tenant order ownership. If Spring Security is not yet enabled, 401/403 tests are meaningless. The examples below intentionally separate MVC HTTP contract tests from real security tests to isolate failures accurately.

## 8. Testing HTTP Characteristics Individually with Spring MockMvc

Test examples use **Spring Boot 3.4+ / Spring Framework 6.2+** with `@MockitoBean`. Projects on older Spring Boot 3 releases can use `@MockBean` per that version's API. When using `@WebMvcTest`, the `OrderService` bean is mocked; disable Security filters **only in the test group dedicated to MVC contracts**, paired with a **separate Security test group using real filters**.

### 8.1. MVC Test Setup

```java
package com.example.orders.api;

import static org.hamcrest.Matchers.containsString;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@AutoConfigureMockMvc(addFilters = false)
class OrderHttpContractTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderService orders;

    @Test
    void getReturns200JsonEtagAndCachePolicy() throws Exception {
        when(orders.find("ord_42"))
                .thenReturn(new OrderView("ord_42", "PENDING", 7));

        mvc.perform(get("/v1/orders/ord_42")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(header().string(HttpHeaders.ETAG, "\"7\""))
            .andExpect(header().string(HttpHeaders.CACHE_CONTROL,
                    containsString("no-store")))
            .andExpect(jsonPath("$.id").value("ord_42"))
            .andExpect(jsonPath("$.version").value(7));
    }

    @Test
    void postReturns201LocationAndJson() throws Exception {
        when(orders.create(any(CreateOrderRequest.class)))
                .thenReturn(new OrderView("ord_43", "PENDING", 1));

        mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"SKU-42\",\"quantity\":2}"))
            .andExpect(status().isCreated())
            .andExpect(header().string(HttpHeaders.LOCATION,
                    "/v1/orders/ord_43"))
            .andExpect(header().string(HttpHeaders.ETAG, "\"1\""))
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value("ord_43"));
    }

    @Test
    void deleteReturns204WithNoBody() throws Exception {
        mvc.perform(delete("/v1/orders/ord_42"))
            .andExpect(status().isNoContent())
            .andExpect(content().string(""));
    }
}
```

This test requires `spring-boot-starter-test` and `spring-boot-starter-validation` dependencies, plus the service/controller/advice above. In production codebases, avoid wildcard imports per project convention; they are condensed here to focus on assertions. When response `Content-Type` includes parameters like `charset=UTF-8`, `contentTypeCompatibleWith` checks the media type properly.

Note: `@AutoConfigureMockMvc(addFilters = false)` is only suitable for testing handler mappings, validation, and media negotiation **not aimed at security**. Never cite results from this group to claim JWT/CSRF/CORS or audit filters work.

### 8.2. Testing 405, Allow, 406, and 415

Add these tests to the same `OrderHttpContractTest` class:

```java
@Test
void unsupportedMethodReturns405WithAllow() throws Exception {
    mvc.perform(put("/v1/orders/ord_42")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"status\":\"PAID\"}"))
        .andExpect(status().isMethodNotAllowed())
        .andExpect(header().string(HttpHeaders.ALLOW,
                containsString("GET")));
    // In a complete contract test, parse Allow into a set of methods
    // and compare against the real policy without relying on ordering.
}

@Test
void postTextPlainReturns415() throws Exception {
    mvc.perform(post("/v1/orders")
            .contentType(MediaType.TEXT_PLAIN)
            .content("SKU-42"))
        .andExpect(status().isUnsupportedMediaType());
}

@Test
void unsupportedAcceptReturns406() throws Exception {
    mvc.perform(get("/v1/orders/ord_42")
            .accept(MediaType.APPLICATION_XML))
        .andExpect(status().isNotAcceptable());
}

@Test
void invalidJsonShapeReturns400() throws Exception {
    mvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"\",\"quantity\":0}"))
        .andExpect(status().isBadRequest());
    verifyNoInteractions(orders);
}
```

For `406`, MVC can determine no handler produces a matching representation before calling `orders.find`; the test does not need to stub data when targeting content negotiation alone. Run against the project's real MVC setup: middleware/proxies may alter statuses when Security or caching is enabled. The `415` test isolates wrong request Content-Type without mixing in auth errors; `400` uses syntactically valid JSON that violates validation (`@NotBlank`, `@Min`). To test malformed JSON separately, send a body with missing braces or wrong types.

### 8.3. Testing Conditional PATCH, 412, and 428

```java
@Test
void patchReturns200AndNewEtag() throws Exception {
    when(orders.updateNote(eq("ord_42"),
            any(UpdateOrderRequest.class), eq("\"7\"")))
        .thenReturn(new OrderView("ord_42", "PENDING", 8));

    mvc.perform(patch("/v1/orders/ord_42")
            .header(HttpHeaders.IF_MATCH, "\"7\"")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"deliveryNote\":\"Gate 2\"}"))
        .andExpect(status().isOk())
        .andExpect(header().string(HttpHeaders.ETAG, "\"8\""))
        .andExpect(jsonPath("$.version").value(8));
}

@Test
void missingIfMatchReturns428Problem() throws Exception {
    mvc.perform(patch("/v1/orders/ord_42")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"deliveryNote\":\"Gate 2\"}"))
        .andExpect(status().isPreconditionRequired())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json")))
        .andExpect(jsonPath("$.status").value(428));
    verifyNoInteractions(orders);
}

@Test
void staleIfMatchReturns412AndProblemBody() throws Exception {
    when(orders.updateNote(eq("ord_42"),
            any(UpdateOrderRequest.class), eq("\"6\"")))
        .thenThrow(new VersionMismatchException());

    mvc.perform(patch("/v1/orders/ord_42")
            .header(HttpHeaders.IF_MATCH, "\"6\"")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"deliveryNote\":\"Gate 2\"}"))
        .andExpect(status().isPreconditionFailed())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json")))
        .andExpect(jsonPath("$.status").value(412));
}
```

Note: `status().isPreconditionRequired()` exists in corresponding Spring Test versions; if your project version differs, use `status().is(428)`. More importantly, these MockMvc tests **do not prove** atomic ETag checking and DB writes. Add an integration test with two concurrent updates on the same version: one succeeds, the other returns 412, and data is not overwritten.

### 8.4. Verifying Empty Bodies for HEAD/204/304

Use distinct assertions per status:

```java
// For controllers supporting GET, Spring MVC can handle HEAD automatically.
mockMvc.perform(head("/v1/orders/ord_42"))
    .andExpect(status().isOk())
    .andExpect(content().string(""));

mockMvc.perform(delete("/v1/orders/ord_42"))
    .andExpect(status().isNoContent())
    .andExpect(content().string(""));
```

When using `@WebMvcTest` with a mocked service, stub data for `HEAD` according to how the framework invokes the GET handler. For 304 tests, configure the app to process `If-None-Match` and genuinely return `304`, then assert empty body, ETag, and cache headers. The example controller in Section 7 **does not implement conditional GET/304 yet**, so do not expect it to return 304 automatically without verifying Spring's conditional-response handling and the actual implementation.

## 9. Testing Authentication, Authorization, and Security Headers

A response with the right status/body under `addFilters=false` can still fail in production with Spring Security active. Maintain a separate test suite **passing through the real filter chain**. Example configuration for a Bearer JWT API:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/v1/orders")
                .hasAuthority("SCOPE_orders:write")
            .requestMatchers(HttpMethod.PATCH, "/v1/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .requestMatchers(HttpMethod.DELETE, "/v1/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
    return http.build();
}
```

This snippet lives inside a `@Configuration` class with standard Spring Security imports. The application must provide a `JwtDecoder` verifying signatures and issuer/audience; tests use `jwt()` to isolate scope checks. All tenant/owner checks on individual orders must still reside in the service.

### 9.1. Enabling Filters to Test Real 401 and 403 Behavior

```java
// Example inside a @SpringBootTest + @AutoConfigureMockMvc class
// with the SecurityFilterChain above, a test JwtDecoder bean, and mocked OrderService.

@Test
void missingTokenReturns401WithBearerChallenge() throws Exception {
    mockMvc.perform(get("/v1/orders/ord_42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Bearer")));
}

@Test
void tokenWithoutRequiredScopeReturns403() throws Exception {
    mockMvc.perform(get("/v1/orders/ord_42")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_profile"))))
        .andExpect(status().isForbidden());
}

@Test
void tokenWithReadScopeCanReadOrder() throws Exception {
    when(orders.find("ord_42"))
        .thenReturn(new OrderView("ord_42", "PENDING", 7));

    mockMvc.perform(get("/v1/orders/ord_42")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value("ord_42"));
}
```

These snippets assume `@Autowired MockMvc` (`mockMvc`) and `@MockitoBean OrderService` (`orders`) are injected, and a `JwtDecoder` is supplied by test configuration. Required static imports include `jwt()` from `SecurityMockMvcRequestPostProcessors`, `SimpleGrantedAuthority`, `startsWith`, Mockito, and MockMvc matchers. With `@SpringBootTest`, never disable filters or loosen security rules just to make tests easier.

**Two limitations:** (1) `jwt()` injects a simulated Authentication without decoding a real token; add integration tests with an RSA/EC keypair, mock JWKS, and real tokens to verify signature/issuer/audience/expiry. (2) A mocked service returning an order does not prove tenant/object authorization; add service or integration tests with data across two tenants to ensure callers cannot read/modify others' orders.

### 9.2. CORS Preflight Is Also a Method/Header Contract

If an SPA at `https://app.example.com` calls the API with `POST` and `Authorization`, the browser's preflight looks like:

```http
OPTIONS /v1/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

A valid CORS preflight response might be:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH, DELETE
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Test the exact **origin + requested method + requested headers**, while ensuring OPTIONS preflight requires no token and does not call business services. `Access-Control-Allow-Methods` belongs to CORS, **distinct from 405's `Allow`**; `Access-Control-Allow-Headers` specifies request headers browsers may send. Actual responses still need the right `Access-Control-Allow-Origin` for JavaScript to read results. `curl` can inspect headers, yet **does not enforce CORS**; verify read access in a real browser when needed.

## 10. Real HTTP Testing, OpenAPI, and Compatibility Contracts

`MockMvc` tests Spring MVC well without opening sockets, so it cannot catch status/header alterations made by Tomcat/Jetty/Undertow, ingress controllers, reverse proxies, HTTP/2, or CDNs. Critical endpoints should have **integration tests** running a real server via `@SpringBootTest(webEnvironment = RANDOM_PORT)` combined with `RestClient`/`WebTestClient`/REST Assured or an equivalent suite.

Prioritize testing over real HTTP:

- `Location` appears properly behind reverse proxies without exposing internal hosts/ports; `201` responses can be fetched back with `GET`.
- `HEAD` and `204/304` emit no body; response codes/headers are not altered by proxies.
- CORS, `Vary`, `Cache-Control`, `ETag`, conditional requests, and `401/403/429/5xx` error responses remain accurate through the gateway.
- `Content-Encoding`, chunked transfer, compression, JSON charset, and multi-value cookies/headers behave properly; avoid asserting fixed `Content-Length` values when transport layers can change them.
- No data writes or event emissions occur when methods are rejected, validation fails, permissions are missing, or preconditions fail.

### 10.1. Manual Inspection with curl for Diagnostics

The commands below use test tokens only—never log real credentials into console history or issues:

```bash
# 200 + JSON + ETag
curl -i 'https://api.example.com/v1/orders/ord_42' \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <test-token>'

# 406 if endpoint does not support XML responses
curl -i 'https://api.example.com/v1/orders/ord_42' \
  -H 'Accept: application/xml' \
  -H 'Authorization: Bearer <test-token>'

# 415 if POST endpoint only accepts application/json
curl -i -X POST 'https://api.example.com/v1/orders' \
  -H 'Authorization: Bearer <test-token>' \
  -H 'Content-Type: text/plain' \
  --data 'not-json'

# 405 + Allow when PUT is unsupported on the resource
curl -i -X PUT 'https://api.example.com/v1/orders/ord_42' \
  -H 'Authorization: Bearer <test-token>' \
  -H 'Content-Type: application/json' \
  --data '{"status":"PAID"}'
```

Avoid `curl --fail` when diagnosing 4xx/5xx error responses because it can suppress output or complicate inspection depending on flags. `curl -i` only prints responses and does not enforce CORS policies; use automated assertions or browser tests for end-to-end verification. If the gateway returns 401 before method/media-type checks run, supply a valid token with proper scopes to **isolate** 405/406/415 cases.

### 10.2. Keeping Tests Aligned with OpenAPI

An illustrative OpenAPI 3.1 contract snippet specifying POST status/headers:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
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
      responses:
        "201":
          description: Order created
          headers:
            Location:
              description: URI of the new order
              schema:
                type: string
            ETag:
              description: Current representation validator
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, status, version]
                properties:
                  id: { type: string }
                  status: { type: string }
                  version: { type: integer }
        "400":
          description: Malformed or invalid request
          content:
            application/problem+json:
              schema:
                type: object
        "401":
          description: Missing or invalid bearer token
        "403":
          description: Insufficient permission
        "415":
          description: Unsupported request media type
```

This is a condensed snippet for learning response contracts; production specs need reusable `components.schemas`, `securitySchemes` for Bearer JWT, full Problem Details schemas, examples, and remaining endpoint responses. Avoid copying OpenAPI structures by hand into tests and letting them drift: run spec validation, generate contract/provider tests or sample checks from OpenAPI, while keeping manual tests for security business rules and concurrency.

**Backward compatibility:** adding an optional property to JSON is usually far more compatible than changing `201` to `200`, dropping `Location`, narrowing media types, or changing `ETag` in ways that break existing clients. A framework refactor might accidentally drop `Allow` on 405, strip `401` challenges, or turn error JSON from Problem Details into HTML. Contract tests must catch client-impacting changes right in CI.

### 10.3. Minimum CI Matrix

| Category | Positive Cases | Negative / Boundary Cases |
|---|---|---|
| Method + resource | GET, POST, PATCH, DELETE on valid URIs | PUT returns 405/Allow, unknown route 404, HEAD/OPTIONS per policy |
| Success status | 200 GET, 201 POST, 204 DELETE | Empty body on 204; 202 if async |
| Request format | Valid JSON, supported `Accept` | Malformed JSON 400, bad Content-Type 415, unsupported Accept 406 |
| Validation/business | Valid creation/update rules | 400/422 per contract; 409 on state conflict |
| Conditional | ETag, matching If-Match version | 412 stale, 428 missing header if required, 304 conditional GET if supported |
| Headers | Location/ETag/Cache-Control/WWW-Authenticate/Retry-After | Missing/wrong headers, caching sensitive data, 401 missing challenge |
| Security | Valid JWT/scope/tenant | 401 bad token, 403 missing permission, 404/403 foreign-tenant object |
| Resilience | 429 with retry policy, 503/504 on dependency failure | No blind mutation retries; Problem JSON leaks no internals |
| Browser/gateway | Allowed Origin, valid CORS preflight | Unknown Origin, 401/403 losing ACAO, CDN duplicating ACAO |

You do not need to cram every combination into one test class. MVC tests check mappings/serialization, service tests check business rules, integration tests check DB/security, and smoke/E2E tests check select HTTP paths through the gateway. The matrix acts as a **coverage map**, preventing contract gaps that JSON assertions alone would miss.

## 11. Practice Exercises

### Exercise 1 — Build a Matrix for CRUD

Design `/v1/products` with `GET /v1/products/{id}`, `POST /v1/products`, `PUT /v1/products/{id}`, and `DELETE /v1/products/{id}`. Create a table with at least 12 scenarios noting method, URI, `Accept`/`Content-Type`, status, headers, and side effects to verify.

*Hint:* include 200 GET JSON, 201 POST Location, PUT replacing the resource (200/204 or 201 as applicable), 204 DELETE without body, 405 Allow, 406/415, 400 validation, 401/403, 404, and 412 if using ETag. Distinguish the idempotency meaning of PUT/DELETE from the status codes returned on repeated calls.

### Exercise 2 — Diagnose an Out-of-Contract HTTP Response

An order-creation endpoint returns:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Cache-Control: public, max-age=3600

{"id":"ord_91","status":"PENDING"}
```

Meanwhile, OpenAPI specifies `201`, `application/json`, `Location`, and per-tenant data. Identify at least four defects and write `MockMvc` tests or equivalent assertions to catch them. Explain why `Cache-Control: public` is dangerous for personal order information.

*Hint:* status, media type, missing Location, and public caching are all wrong; ETag may also be missing if required by contract. Verify the resource was created and only its owner has GET access.

### Exercise 3 — Write Tests for PATCH with ETag

`PATCH /v1/orders/{id}` requires a strong `If-Match`. Write tests: valid update returns 200 with a new ETag; missing If-Match returns 428; stale ETag returns 412; missing permissions return 403; wrong body media type returns 415. Add an integration test firing two concurrent requests with the same ETag to verify only one mutation succeeds.

*Hint:* inspect side effects and DB version, not just status; preconditions must be checked atomically. When multiple failure conditions exist, isolate each condition per test for clear outcomes.

### Exercise 4 — Verify Media Types and Problem Details

An API only accepts `application/json` and returns JSON. Design tests for `Accept: application/xml`, `Content-Type: text/plain`, malformed JSON, syntactically valid JSON violating business rules, and a `404` error returning Problem Details. Distinguish 400/406/415/422 according to contract.

*Hint:* 406 validates **response** representation via Accept; 415 validates **request** body via Content-Type; 400 handles parsing/validation; 422 is used only when the API explicitly maps business semantic failures. Errors require `application/problem+json` if specified by contract.

### Exercise 5 — Catch Gateway/CORS Misconfigurations

Spring returns 401 with `WWW-Authenticate` and a valid ACAO for `https://app.example.com`. The gateway strips ACAO on errors, while the CDN appends `Access-Control-Allow-Origin: *` to GET responses. Design backend tests and post-gateway tests; explain why `MockMvc` stays green while browsers still report CORS errors.

*Hint:* test both actual responses and OPTIONS preflights, unknown origins, and credentials. CORS only governs whether browsers let scripts read responses; 401/403 remain the API's authentication/authorization responsibility. Never use wildcards to work around gateway bugs.

### Exercise 6 — CI Contract Test Suite

Build a suite following the Section 10 matrix combining fast MVC tests, real HTTP tests with `RANDOM_PORT`, real JWT tests, and OpenAPI contract validation. Define pass criteria, when each group runs in CI, and failure reporting so maintainers immediately know whether a fault lies in method, status, header, or media type.

*Passing criteria:* tests are deterministic, independent of production data or real tokens; fixtures seed isolated data; errors 401/403/405/406/415/412 are verified; 204 has an empty body; versions/ETags are consistent; no abusive sleeps. When OpenAPI changes, the suite catches client-impacting breaking changes.

## 12. Pre-Release API Checklist

| Question | Checked? |
|---|---|
| Does each URI support the right methods; does 405 include `Allow`? Do GET/HEAD/OPTIONS behave properly? | □ |
| Does `201` include `Location` and can the new resource be read back? Does `202` represent an async job? | □ |
| Are `204`/`304` responses genuinely free of response bodies? | □ |
| Are `Accept` and `Content-Type` distinguished, with 406/415 tested? | □ |
| Are JSON requests validated; do errors match 400/409/412/422/428 per contract? | □ |
| Is response `Content-Type` `application/json` or `application/problem+json`, without brittle charset checks? | □ |
| Do `ETag`/`If-Match` use appropriate strong comparison, with concurrent updates tested atomically? | □ |
| Are `Cache-Control`/`Vary` safe for personal data and CDNs? | □ |
| Does `401` include a Bearer challenge and `403` check scopes/tenants/resources; are real tokens/JWKS tested separately? | □ |
| Are CORS headers accurate on preflight and actual responses, without duplicate ACAO at gateways? | □ |
| Are `429`/`503`/`504` returned with proper semantics and retries/idempotency tested? | □ |
| Do tests traverse MVC, real HTTP servers, and gateways on critical business paths? | □ |
| Does OpenAPI align with tests across methods, statuses, headers, and request/response media types? | □ |

## 13. Standards and Further Reading

- **RFC 9110 — HTTP Semantics:** methods, statuses, `Allow`, `Location`, `Content-Type`, `Accept`, `ETag`, `If-Match`/`If-None-Match` preconditions, and bodyless responses.
- **RFC 9111 — HTTP Caching:** `Cache-Control`, `Vary`, validators, and conditional requests.
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json`, `type`, `title`, `status`, `detail`, `instance`.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, `WWW-Authenticate`, `invalid_token`, and `insufficient_scope`.
- **OpenAPI Specification 3.1:** documenting `paths`, requestBody, responses, headers, media types, and security schemes.
- **Spring Framework Reference — Testing / MockMvc / HTTP Message Conversion:** testing routes, validation, JSON, and response headers in MVC.
- **Spring Security Reference — Testing:** `spring-security-test`, `jwt()`, filter chains, and authorization in tests.
- **Spring Boot Reference — Testing Spring Applications:** `@WebMvcTest`, `@SpringBootTest`, and HTTP integration tests.

**General principle:** REST API testing must verify **method, URI, status, headers, media type, body, and side effects** against the published contract. Tests inspecting JSON alone miss 405s lacking `Allow`, POSTs lacking `Location`, `401`s lacking challenges, `204`s carrying bodies, and `415/406` mismatches. Layering unit, MVC, and real HTTP tests—combined with security and OpenAPI checks—keeps Java/Spring APIs faithful to HTTP semantics and compatible as systems evolve.
