# @PathVariable, @RequestParam, @RequestHeader, and @CookieValue

## 1. Four Data Sources in an HTTP Request

In Spring MVC, a single request can deliver multiple kinds of data to a controller. What matters is not just knowing annotation syntax, but **reading the right information from the right location**, validating types, and never mistaking client-supplied data for verified identity.

~~~http
GET /v1/orders/3b4c7a1e-659e-4cdb-a986-a0a54fae0b52?includeItems=true&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept-Language: vi-VN
X-Request-Id: req-972
Cookie: ui_lang=vi; theme=dark
~~~

| Annotation | Reads From | Example in Request | Typical Role |
|---|---|---|---|
| `@PathVariable` | Variable declared in the **URI path pattern** | `3b4c...0b52` from `/orders/{orderId}` | Resource/parent identifier |
| `@RequestParam` | Servlet **request parameters**: query string and, depending on content type, form fields | `includeItems=true`, `limit=20` | Filtering, pagination, response expansion |
| `@RequestHeader` | **HTTP request header** | `Accept-Language: vi-VN`, `X-Request-Id` | Content negotiation, HTTP preconditions, metadata |
| `@CookieValue` | **Cookie** sent in the `Cookie` header | `ui_lang=vi` | UI preferences, cookie tokens per policy |

These annotations belong to the **Spring MVC** chapter of the **INTEGRATION_API_REST** module, covering REST API design across resources, URIs, methods, statuses, data contracts, pagination, caching, idempotency, authentication/authorization, and Java/Spring testing.

After this lesson, you will know how to choose the right annotation, use `required`/`defaultValue`/`Optional`, handle conversion and validation, avoid IDOR or trusting forged inputs, write illustrative APIs, and test HTTP behavior with MockMvc.

**Do not confuse:** `@RequestBody` reads JSON/XML bodies, `@RequestPart` reads a multipart part, whereas `@RequestParam` can read form fields in the Servlet model. Do not use `@RequestParam` in place of a JSON body just because the data is also "parameters."

## 2. @PathVariable: Identifying Resources in the URI

### 2.1. Matching the Variable Name in the Mapping

~~~java
@RestController
@RequestMapping("/v1/orders")
class OrderQueryController {
    private final OrderReadService service;

    OrderQueryController(OrderReadService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    OrderView get(@PathVariable("orderId") UUID id) {
        return service.findVisibleOrder(id);
    }
}
~~~

A request `GET /v1/orders/3b4c7a1e-659e-4cdb-a986-a0a54fae0b52` causes Spring MVC to:

1. Select the handler by HTTP method and URI pattern `/v1/orders/{orderId}`.
2. Extract the segment string for `{orderId}`.
3. Convert the string to `UUID` via the conversion mechanism.
4. Invoke the method; the service determines whether the resource exists and is visible.

**Declaring the name explicitly** with `@PathVariable("orderId")` makes refactoring Java parameter names safer and avoids relying on compiler parameter-name metadata. Omitting the name in `@PathVariable UUID orderId` works if the project compiles with `-parameters`, but Java names, mapping names, and build settings must align.

### 2.2. Multiple Path Variables, Right Business Scope

For example, route `/v1/tenants/{tenantId}/orders/{orderId}` has two parameters: `@PathVariable("tenantId") UUID tenantId` and `@PathVariable("orderId") UUID orderId`.

`tenantId` is **client-supplied path data**, not proof the user belongs to that tenant. The service must verify the tenant against the authenticated principal, ACLs, and resource ownership. Simply querying `findById(orderId)` and returning the result can introduce **IDOR/BOLA**: someone knowing another tenant's ID could access their data.

If a collection endpoint varies by scope, keep paths consistent with the resource model. Both `/v1/orders/{id}` and `/v1/tenants/{tenantId}/orders/{id}` are viable, but stick to one clear URL convention without multiplying redundant URIs.

### 2.3. 400 or 404 on Invalid Paths?

| Request | Typical Behavior | Appropriate HTTP Status |
|---|---|---|
| `GET /v1/orders/abc`, handler expects `UUID` | Path matches, `UUID` conversion fails | **400 Bad Request** |
| `GET /v1/unknown/123`, no route | No matching mapping | **404 Not Found** |
| `GET /v1/orders/{uuid}`, valid UUID but record missing | Handler runs, service finds nothing | **404 Not Found** |
| Valid UUID belonging to another tenant | Service detects out-of-scope resource | **Neutral 404** or 403 depending on disclosure policy |

If a mapping has a regex or extra condition, a path value may **fail to match the handler** upfront and result in 404 instead of 400. Do not assume every URL error produces the same status.

### 2.4. Never Turn a File Path Variable into Direct Filesystem Access

With `@PathVariable String filename`, never concatenate `baseDir + "/" + filename` directly to open a file. Filenames in URIs can carry encodings and special characters; encoded slashes behave differently across containers/proxies. A safer design accepts an **opaque file ID**, checks metadata and authorization, and opens a server-managed object key. Avoid designs where clients control filesystem paths.

## 3. @RequestParam: Query, Filter, Page, and Form Fields

### 3.1. Required, Optional, and Default

~~~java
@GetMapping("/v1/orders")
PageView<OrderView> list(
    @RequestParam(name = "status", required = false) String status,
    @RequestParam(name = "limit", defaultValue = "25") int limit,
    @RequestParam(name = "cursor", required = false) String cursor
) {
    return service.list(status, limit, cursor);
}
~~~

~~~http
GET /v1/orders?status=SUBMITTED&limit=50&cursor=opaque-next-token HTTP/1.1
~~~

In Spring MVC, `@RequestParam` defaults to **`required=true`**. Omitting a required parameter typically yields 400. Setting `required=false` allows omission (`String` usually receives `null`); use `Optional<String>` to express optionality explicitly. `defaultValue="25"` makes the parameter optional and generally also applies when the value is empty; do not rely on it to distinguish "omitted" from "empty string" if business logic needs them separated.

**Important:** having a default does not bypass validation. A query `limit=100000` can overload the database if you do not enforce a 1–100 cap. Likewise, `cursor` should be an opaque token signed/verified against tenant, filter, sort, and expiration—never interpolated directly into SQL clauses.

### 3.2. Type Conversion and Error Cases

`@RequestParam("from") @DateTimeFormat(iso=DateTimeFormat.ISO.DATE) LocalDate from` parses dates from `?from=2026-11-18`; `@RequestParam(defaultValue="false") boolean includeArchived` parses booleans. Invalid syntax like `from=not-a-date` usually causes **400**. For timestamps with time zones, publish a clear format/offset rather than ambiguous `LocalDateTime`.

### 3.3. Repeated Parameters and Multiple Values

~~~http
GET /v1/orders?status=SUBMITTED&status=APPROVED HTTP/1.1
~~~

~~~java
@GetMapping("/v1/orders/search")
List<OrderView> search(
    @RequestParam("status") List<String> statuses
) {
    return service.searchAllowedStatuses(statuses);
}
~~~

Spring supports collection binding from request parameters; for repeated parameters like the example, `statuses` holds multiple elements. When you need **all values per key** instead of a single value per key, use `MultiValueMap<String,String>` where appropriate. Do not treat value ordering or merging as a universal client default; document the `status=...&status=...` convention clearly in OpenAPI.

`@RequestParam Map<String,String>` is convenient for dynamic queries, yet easily bypasses validation and lets clients pass arbitrary filter/sort names. For REST APIs with stable contracts, prefer **named, typed, allowlisted parameters**.

### 3.4. Query Parameters and Form Data Differ from JSON Bodies

Spring MVC on Servlet uses `@RequestParam` for query strings **and form-encoded request parameters**, such as `application/x-www-form-urlencoded`; it can also bind form fields in multipart requests. However:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"productCode":"SKU-12","quantity":2}
~~~

`productCode` resides in the JSON body, so use `@RequestBody @Valid CreateOrderRequest`. Do not declare `@RequestParam("productCode")` expecting it to read JSON fields. For multipart files, use `@RequestPart MultipartFile` (or matching multipart binding) and enforce size/type checks separately.

## 4. @RequestHeader: Protocol Metadata, Not Trusted Identity

### 4.1. Reading Named Headers

~~~java
@GetMapping("/v1/catalog")
CatalogView catalog(
    @RequestHeader(name = "Accept-Language", required = false)
        String acceptLanguage,
    @RequestHeader(name = "X-Request-Id", required = false)
        String clientRequestId
) {
    return service.catalog(acceptLanguage, clientRequestId);
}
~~~

HTTP header names are **case-insensitive**: `accept-language` and `Accept-Language` refer to the same field. However, header values must still be parsed/validated according to **each header's semantics**; `Accept-Language`, for example, may contain a weighted language list rather than a simple `vi` tag. When wanting Spring's resolved locale, inject MVC's `Locale` argument rather than manually parsing the header.

If a required header is missing, `@RequestHeader("X-Client-Version") String version` typically produces 400. Use `required=false` or `Optional<String>` when truly optional. With a default:

~~~java
@RequestHeader(name = "X-Channel", defaultValue = "web") String channel
~~~

`web` is only a contract default for missing/empty headers; never use `X-Channel` to grant elevated roles such as `ADMIN`.

### 4.2. HTTP Conditional Headers

An update API may require `If-Match` to prevent concurrent overwrites:

~~~http
PATCH /v1/orders/3b4c7a1e-659e-4cdb-a986-a0a54fae0b52 HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "order-v7"
Content-Type: application/json

{"note":"Deliver Friday afternoon"}
~~~

~~~java
@PatchMapping("/v1/orders/{orderId}")
ResponseEntity<OrderView> changeNote(
    @PathVariable("orderId") UUID orderId,
    @RequestHeader(name = "If-Match", required = false)
        String ifMatch,
    @Valid @RequestBody ChangeNoteRequest body
) {
    if (ifMatch == null) {
        throw new PreconditionRequiredException(); // 428 per policy
    }
    // Service verifies permissions, parses/compares strong ETag, updates atomically.
    OrderUpdate updated = service.changeNote(orderId, ifMatch, body.note());
    return ResponseEntity.ok()
        .eTag(updated.etag()) // value must follow Spring ETag conventions
        .body(updated.value());
}
~~~

This example only shows **reading the header**; `If-Match` must follow **strong validator** comparison per RFC 9110, including tag lists/wildcards if supported. Do not compare raw strings naively, and do not do an unconditional `SELECT` followed by `UPDATE`: use locking/CAS or `@Version` inside a transaction. Missing a required precondition may return **428**; sending a mismatched one typically returns **412 Precondition Failed**. Unauthorized requests must still be blocked per policy before revealing resource state.

### 4.3. Authorization Must Be Handled by Spring Security

Although you can write `@RequestHeader("Authorization") String authorization`, **never decode bearer tokens manually in a controller** and trust unverified JWT payloads. Spring Security must verify signature, issuer, audience, expiry, and authorities first; controllers/services receive identity from `Authentication`, `@AuthenticationPrincipal`, or the verified security context.

Similarly, headers like `X-User-Id`, `X-Tenant-Id`, `X-Forwarded-For`, `X-Forwarded-Host`, or `X-Role` can all be spoofed by clients when not behind a trusted proxy. Only trust gateway-set headers if ingress **strips client-supplied values** and trust boundaries are well defined.

### 4.4. Repeated Headers and Maps

To read multiple values of the same header, use `@RequestHeader("X-Feature") List<String> features`, or `HttpHeaders` to retain full multi-value structure. `@RequestHeader Map<String,String>` usually captures only one value per name; `MultiValueMap<String,String>`/`HttpHeaders` fit better when all values are needed. Never make security decisions from an arbitrary header just because it is easy to read.

## 5. @CookieValue: Reading Cookies, Not Verifying Sessions

Cookies are sent by browsers via the `Cookie` header:

~~~http
GET /v1/preferences HTTP/1.1
Cookie: ui_lang=vi; theme=dark
~~~

~~~java
@GetMapping("/v1/preferences")
PreferenceView preferences(
    @CookieValue(name = "ui_lang", defaultValue = "vi")
        String language,
    @CookieValue(name = "theme", required = false)
        String theme
) {
    return service.publicPreferences(language, theme);
}
~~~

`@CookieValue` defaults to `required=true` and accepts `String` or converter-supported types; use `required=false`, `Optional<T>`, or `defaultValue` where fitting. Missing a required cookie typically results in 400. A cookie value that fails conversion to the target Java type can also be rejected by binding.

**Cookies are client-sent data.** `ui_lang=admin` or `session_id=123` does not prove the caller is an admin or owns session 123. UI preferences may need an allowlist like `vi`/`en`; session cookies or JWTs must be validated by Spring Security/session management rather than read with `@CookieValue` and trusted as identity.

### 5.1. Request Cookie vs. Set-Cookie Response

`@CookieValue` only **reads incoming cookies**; it does not emit new ones. The server issues or updates cookies with `Set-Cookie`:

Example response: `Set-Cookie: ui_lang=vi; Path=/; Max-Age=2592000; Secure; SameSite=Lax`.

Auth/session cookies typically require `HttpOnly`, `Secure`, `SameSite`, and appropriately scoped `Path`/`Domain` plus login-aligned lifetimes. `HttpOnly` prevents JavaScript from reading the cookie directly, yet **does not protect against CSRF**: browsers still attach cookies automatically per rules. Cookie-authenticated apps must enforce CSRF protections for state-changing methods.

`SameSite` reduces some cross-site cookie sending risks without replacing full Origin/CSRF token checks. Avoid putting session IDs in query parameters or logs. If a cookie holds client-mutable structure, protect integrity with a signature/MAC or store only an opaque ID for server-side lookup.

### 5.2. When Not to Read Cookies Directly

For the current principal, use Spring Security instead of `@CookieValue("JSESSIONID")`. For locale, prefer `LocaleResolver`/`LocaleContextResolver` when the app has a unified language strategy. `@CookieValue` fits specific cookie data an endpoint genuinely needs, not replacing framework mechanisms.

## 6. Defaults, Nulls, and Binding Errors: Quick Comparison

| Scenario | Annotation | Typical Behavior |
|---|---|---|
| Missing variable in route pattern | `@PathVariable` | Route fails to match or mapping error; usually 404 |
| Path matches route but invalid UUID | `@PathVariable UUID` | Conversion error, usually **400** |
| Missing required query/header/cookie | `@RequestParam`/`@RequestHeader`/`@CookieValue` | **400 Bad Request** |
| Query/header/cookie with `required=false` | Same as above | `null` or matching optional type |
| `defaultValue` configured | RequestParam/Header/CookieValue | Uses default when missing/empty per Spring |
| `Optional<T>` | Applicable sources | Absence represented as `Optional.empty()` |
| Query/header fails conversion to number/date/enum | Binding + conversion | Usually **400** |
| `@Min`/`@Pattern` constraint fails | Validation enabled | Result depends on handler; API should map to **400** |
| Principal lacks permission on resource | Service/security | **403** or **404** to conceal existence |

**Version details:** exact method validation mechanisms and exceptions vary across Spring Framework/Boot minors. Starting in Spring Framework 6.1+, MVC includes built-in method validation for constraints on method parameters; include `spring-boot-starter-validation`/Bean Validation dependencies and test actual response statuses/`ProblemDetail`. Do not assume annotations guarantee the desired status without testing.

## 7. End-to-End Example: Order Lookup API in Spring Boot

Suppose a REST service exposes two operations: looking up one order and listing orders. The four annotations serve **four distinct roles**, while access control is enforced by the service using the principal.

### 7.1. Illustrative Controller (Java 17+, Spring Boot 3)

The sample request in Section 1 passes `orderId`, `includeItems`, `X-Request-Id`, and `ui_lang`. The server returns `200` with `OrderView` after authentication and authorization; the cookie only affects display, and the request ID header aids tracing without altering ACLs.

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.validation.annotation.Validated;
import java.util.UUID;

@RestController
@RequestMapping("/v1/orders")
@Validated
class OrderRestController {
    private final OrderService orders;
    private final ActorFactory actors;

    OrderRestController(OrderService orders, ActorFactory actors) {
        this.orders = orders;
        this.actors = actors;
    }

    @GetMapping("/{orderId}")
    ResponseEntity<OrderView> getOne(
        @PathVariable("orderId") UUID orderId,
        @RequestParam(name = "includeItems", defaultValue = "false")
            boolean includeItems,
        @RequestHeader(name = "X-Request-Id", required = false)
            String requestId,
        @CookieValue(name = "ui_lang", defaultValue = "vi")
            String uiLanguage,
        @AuthenticationPrincipal Jwt jwt
    ) {
        Actor actor = actors.fromVerifiedJwt(jwt);
        OrderView result = orders.findVisible(
            actor,
            orderId,
            includeItems,
            validateUiLanguage(uiLanguage),
            normalizeRequestId(requestId)
        );
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(result);
    }

    @GetMapping
    ResponseEntity<OrderPage> list(
        @RequestParam(name = "status", required = false)
            String status,
        @RequestParam(name = "limit", defaultValue = "25")
            @Min(1) @Max(100) int limit,
        @RequestParam(name = "cursor", required = false)
            String cursor,
        @AuthenticationPrincipal Jwt jwt
    ) {
        Actor actor = actors.fromVerifiedJwt(jwt);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(orders.findPage(actor, status, limit, cursor));
    }
}
~~~

`OrderService`, `ActorFactory`, `validateUiLanguage`, and `normalizeRequestId` are illustrative components you must implement in your project; they are **not built-in Spring methods**. DTOs `OrderView`/`OrderPage` must also be defined. Because this code focuses on HTTP binding, it omits SQL/JPA and security config.

**Keep responsibility boundaries clear:** the controller receives and converts input; validation rejects invalid syntax/types/bounds; the service uses a trusted principal to scope tenant/owner and apply policy; the repository queries only permitted resources. For `status`, use an enum/allowlist instead of passing raw strings into SQL; for `cursor`, verify signature/scope if encoded.

**On `@Validated`:** class-level annotation can trigger AOP-based validation; Spring MVC 6.1+ also supports integrated method validation. Pick the mechanism matching your version, avoid overlapping validation paths, and test actual 400 responses.

### 7.2. OpenAPI Documentation for the Four Sources

A GET operation will list four `parameters` distinguished by `in`:

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
        - name: includeItems
          in: query
          required: false
          schema:
            type: boolean
            default: false
        - name: X-Request-Id
          in: header
          required: false
          schema:
            type: string
        - name: ui_lang
          in: cookie
          required: false
          schema:
            type: string
            default: vi
      responses:
        "200":
          description: Visible order
        "400":
          description: Invalid input
        "401":
          description: Missing or invalid authentication
        "404":
          description: Order not found or not disclosed
~~~

This is an **OpenAPI snippet**, not a complete spec file. `springdoc` can infer parts from controllers, but verify parameter names, `required`, defaults, and errors in the generated spec. Do not model `Authorization` as a standalone header parameter instead of an `http bearer` **security scheme**; auth should be declared via `securitySchemes` and `security`.

## 8. Validation and Structured HTTP Errors

Binding failures and business rejections are **two separate error categories**:

~~~text
HTTP request
   |
   +-- No path/method match --> 404/405 from routing
   |
   +-- Handler matched
          |
          +-- Missing required / conversion error --> 400
          +-- Bean Validation failure --> validation error (mapped to 400)
          +-- Invalid identity --> 401
          +-- Unauthorized --> 403 or neutral 404
          +-- Resource missing --> 404
          +-- Business conflict --> 409
          +-- Success --> 200/201/204 depending on operation
~~~

Not every framework checks strictly in **this exact line-by-line order**: security filters can reject **before the MVC handler**; final status also depends on exception handlers, content negotiation, and policy. The diagram simply groups responsibilities to avoid returning 500 for bad input.

### 8.1. Mapping Meaningful Errors for Clients

For instance, `GET /v1/orders?limit=abc` results in 400:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-parameter",
  "title": "Bad Request",
  "status": 400,
  "detail": "Parameter 'limit' must be an integer between 1 and 100.",
  "code": "INVALID_PARAMETER"
}
~~~

In Spring Boot 3, `ProblemDetail` formats errors per **RFC 9457**. Add handlers for `MissingServletRequestParameterException`, `MethodArgumentTypeMismatchException`, validation failures, and domain errors as appropriate. Never leak stack traces, SQL, or other tenants' data; internal logs can record full exception details alongside a validated request ID.

In `@RestControllerAdvice`, map `MethodArgumentTypeMismatchException` to `ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, ...)` with `code=INVALID_PARAMETER`; handle missing parameters, Bean Validation, permissions, and business errors separately. **Never catch `Exception.class` and return 400 for everything**, as that hides operational outages.

## 9. Security Checklist for Request-Bound Data

| Source | What Must Be Checked |
|---|---|
| `@PathVariable` | Use IDs only for lookups within **authenticated scope**, never as authorization; never concatenate filenames into system paths |
| `@RequestParam` | Allowlist filters/sorts, cap `limit`, validate cursors, never concatenate into SQL |
| `@RequestHeader` | Never trust `X-User-Id`/`X-Role` or forwarded headers outside trusted proxies; bound free-form headers |
| `@CookieValue` | Never treat self-declared cookies as principal; cookie auth goes through Spring Security/sessions with CSRF/SameSite protections |

On every endpoint, **authentication** verifies who is calling, **authorization** determines which resources they may read/modify, and these annotations merely **bind data supplied by the HTTP request**. Tenant/owner decisions must live in the service or policy and be enforced at the query layer. When using session cookies, never skip CSRF checks on POST/PUT/PATCH/DELETE just because GET works.

## 10. MockMvc Testing: Reading the Right Source and Rejecting Bad Input

### 10.1. Test Matrix

| Case | Input | Expectation |
|---|---|---|
| B01 | Valid path UUID, order in tenant | 200 and matching order |
| B02 | Malformed path UUID | 400 when route matches |
| B03 | Valid path ID, resource missing | 404 |
| B04 | `includeItems` omitted | Uses default `false` |
| B05 | `?includeItems=true` | Service receives `true` |
| B06 | `?limit=abc` | 400 from conversion |
| B07 | `?limit=1000` | 400 when 1–100 validation is enabled/mapped |
| B08 | Optional `X-Request-Id` omitted | Request still succeeds |
| B09 | `Cookie: ui_lang=vi` present | Reads cookie; permissions unchanged |
| B10 | `ui_lang` omitted | Uses default `vi` |
| B11 | Tenant B token accesses tenant A order | Neutral 404 per policy |
| B12 | User sends forged `X-Role: ADMIN` | No extra privileges granted |
| B13 | PATCH missing `If-Match` where precondition required | 428 per contract |

### 10.2. Integrated MockMvc

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderRequestBindingTest {
    @Autowired MockMvc mvc;
    UUID orderId = UUID.fromString(
        "3b4c7a1e-659e-4cdb-a986-a0a54fae0b52");

    @Test
    void bindsPathQueryHeaderAndCookie() throws Exception {
        mvc.perform(get("/v1/orders/{orderId}", orderId)
                .param("includeItems", "true")
                .header("X-Request-Id", "req-972")
                .cookie(new Cookie("ui_lang", "vi"))
                .with(jwt().jwt(j -> j
                    .subject("owner-7")
                    .claim("tenant_id", "tenant-a"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(orderId.toString()));
    }

    @Test
    void malformedUuidIsBadRequest() throws Exception {
        mvc.perform(get("/v1/orders/{orderId}", "not-a-uuid")
                .with(jwt()))
            .andExpect(status().isBadRequest());
    }

    @Test
    void badLimitIsBadRequest() throws Exception {
        mvc.perform(get("/v1/orders")
                .param("limit", "not-a-number")
                .with(jwt()))
            .andExpect(status().isBadRequest());
    }
}
~~~

This test is an **illustrative skeleton**: add imports for JUnit, Spring Security Test, `jakarta.servlet.http.Cookie`, fixtures, repositories/services, and policy-appropriate JWT authorities. `jwt()` creates a test principal and **does not verify real token signature/issuer/audience**; add separate security integration tests. For case B11, seed a tenant A order fixture, send principal B, and assert 404 plus unchanged database state.

Do not assert status alone: use spy/fake services to confirm `includeItems=true`, `ui_lang=vi`, and the request ID are handled properly; test missing, repeated, malicious inputs, and `defaultValue`. For APIs with real session cookies, test CSRF on mutating methods; MockMvc `.with(csrf())` only simulates a valid token and does not prove production security on its own.

## 11. Practice Exercise and Answer

**Exercise:** design `GET /v1/tenants/{tenantId}/orders/{orderId}?includeItems=true&limit=20`, accepting optional `X-Request-Id` and cookie `ui_lang` defaulting to `vi`. Requirements: choose the four annotations, explain the status codes when `limit=abc`, when the cookie is absent, and when the path tenant differs from the principal's tenant. Should `Authorization` be read via `@RequestHeader` and parsed manually?

**Suggested solution:** use `@PathVariable` for `tenantId`/`orderId`; `@RequestParam` for `includeItems`/`limit`; `@RequestHeader(required=false)` for request ID; `@CookieValue(defaultValue="vi")` for UI language. `limit=abc` usually returns **400** due to conversion; missing cookie falls back to `vi`; a mismatched tenant must return **403/404 per policy**, never granting access merely because the UUID is valid. Tokens must be verified by Spring Security; controllers consume the trusted principal rather than manually parsing unverified bearer strings.

**Open question:** what does `limit` mean when reading **a single order**? If it limits the order's line items, name it clearly like `itemsLimit` and document subcollection pagination; otherwise, **remove `limit` from the detail endpoint** and keep it on `GET /v1/orders`. Picking the right data sources also requires a **consistent API contract**.

## 12. Checklist and References

- [ ] URI template and `@PathVariable` names align; IDs are converted and checked against tenant/owner scope.
- [ ] `@RequestParam` has clear types, defaults, bounds, allowlists, and multi-value conventions.
- [ ] `@RequestHeader` reads only appropriate metadata; auth uses a framework-verified principal.
- [ ] `@CookieValue` is used for needed cookies; session/cookie auth enforces CSRF and access control.
- [ ] Path/query/header/cookie are kept distinct from JSON `@RequestBody` and multipart `@RequestPart`.
- [ ] Missing inputs, conversion, and validation map to 400; 401/403/404 reflect policy.
- [ ] OpenAPI declares `in: path/query/header/cookie` accurately without turning bearer auth into an ad-hoc header param.
- [ ] MockMvc covers happy paths, missing/default values, malformed inputs, cross-tenant checks, and runtime security tests.

**Further reading:** [Spring Framework — Method Arguments](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/arguments.html), [@PathVariable](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/uri-templates.html), [@RequestParam](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html), [@RequestHeader](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestheader.html), [@CookieValue](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/cookievalue.html), and [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457).

**Conclusion:** `@PathVariable` identifies resources, `@RequestParam` controls queries, `@RequestHeader` extracts HTTP metadata, and `@CookieValue` reads cookies. All four bind **client-supplied data** and never replace authentication, authorization, validation, or testing; a sound REST API defines the source, type, default, and error behavior for every parameter.
