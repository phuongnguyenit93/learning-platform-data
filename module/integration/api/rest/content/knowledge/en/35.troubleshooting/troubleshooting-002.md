# Troubleshooting HTTP 405: Method Mismatch and Inspecting `Allow`

In a REST API, the URI identifies the resource while the HTTP method expresses the operation the client wants to perform. A path may exist yet accept only certain methods: for instance, `GET /api/orders/42` reads an order, `PATCH /api/orders/42` performs a partial update, while `PUT /api/orders/42` is not designed or supported. When a client sends `PUT` to that path, the server can return **`405 Method Not Allowed`**.

This lesson belongs to the **Troubleshooting** chapter of the **INTEGRATION_API_REST** module. The goal is to find the real root cause of a 405 by comparing **resource, URI, HTTP method, API contract, and the `Allow` header**, then fixing the right layer: client, Java/Spring application, router, gateway, or security configuration.

## 1. When Is 405 the Correct Response?

Under HTTP semantics, **405** means the server recognizes the request method, but **the target resource does not support that method**. A server generating a 405 response **must send an `Allow` header** listing the methods currently supported by the target resource (RFC 9110, Sections 15.5.6 and 10.2.1).

For example, suppose the API specifies:

| Resource | Designed methods | Meaning |
| --- | --- | --- |
| `/api/orders` | `GET`, `POST` | List and create orders |
| `/api/orders/{id}` | `GET`, `HEAD`, `PATCH` | Read details, read headers, and partially update |

The client sends an out-of-contract request:

```http
PUT /api/orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"status":"PAID"}
```

A valid illustrative response is:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Method Not Allowed",
  "status": 405,
  "detail": "The PUT method is not supported for this resource."
}
```

The methods in `Allow` here are **examples from a hypothetical contract**. Actual values depend on the resource and the server's routing configuration. Method order has no semantic meaning; the server may also send an empty `Allow` header if the resource temporarily accepts no methods. The JSON error body is optional; **`Allow` is the mandatory header when returning 405**.

Key distinction: `Allow` describes the capabilities of the **target resource**, not authentication/authorization checks. A user might see `PATCH` in `Allow` and still receive `403 Forbidden` when executing `PATCH` due to insufficient permissions.

## 2. Distinguishing 405 from Commonly Confused Errors

| Code / symptom | Diagnostic interpretation | What to check |
| --- | --- | --- |
| **405 Method Not Allowed** | A matching resource exists at the path, but the current method is unsupported. | Read `Allow`, compare contract and actual routes. |
| **404 Not Found** | No matching resource/route found, or server intentionally hides its existence. | Check URL, prefix, path variables, slashes, proxy rewrite, and security policy. |
| **501 Not Implemented** | Server does not recognize or support the requested method capability. | Check unusual methods and whether server/gateway supports them. |
| **400 Bad Request** | Invalid request, such as malformed JSON syntax. | Check payload and request parsing. |
| **415 Unsupported Media Type** | Route may support the method, but rejects the sent `Content-Type`. | Check `consumes`, `Content-Type`, and codecs. |
| **406 Not Acceptable** | Server cannot produce a representation matching `Accept`. | Check `produces`, `Accept`, and response formats. |
| **401 / 403** | Request lacks authentication or permission to perform the action. | Check tokens, permissions, and security filters. |
| **Browser CORS error** | Browser blocks access to the response, possibly due to preflight or CORS headers. | Inspect Network tab, `OPTIONS` request, and `Access-Control-*` headers. |

For example, if a controller declares `@PostMapping(path = "/orders", consumes = "application/json")`, a `POST` with `Content-Type: text/plain` typically yields **415**, not 405. Changing `POST` to `PUT` just because of a 415 error will break the contract.

**Do not infer error codes from the URI alone.** The outcome also depends on the method, framework mappings, filters, and layers sitting in front of the application.

## 3. Reproduction and Root-Cause Workflow

### Step 1 — Capture the Actual Request

Record the method, full URL (scheme, host, path, query), `Content-Type`, `Accept`, redirect results, and `X-Request-ID`/trace ID if present. Client source code saying "call PATCH" is not enough: SDKs, proxies, or redirect handling can cause the request reaching the server to carry a different method.

```bash
curl -i -X PUT "https://api.example.com/api/orders/42" \
  -H "Content-Type: application/json" \
  -d '{"status":"PAID"}'
```

`-i` displays both status and response headers; `-v` helps inspect request/redirect/TLS details when needed. The example uses the placeholder host `api.example.com`; replace it with your test environment.

### Step 2 — Read `Allow`, Not Just the Body

For a 405 response, check `Allow` first:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
```

- If the client sent `PUT` while `Allow` only lists `GET, HEAD, PATCH`, check whether **the intent is a partial update with PATCH** or if the API genuinely needs to add PUT.
- If `Allow` is completely missing from a 405 response, this indicates a non-compliant HTTP response or a gateway/custom handler dropping the header. Identify which component generated the 405.
- If `Allow` mismatches OpenAPI/controllers, check differences across deployed versions, route prefixes, gateways, and error handlers.

Never assume every resource must support `POST`, `PUT`, or `DELETE`. Enable a method only when business logic and the API contract explicitly specify it.

### Step 3 — Compare URI and Route Table

Compare by **`(HTTP method, path)` pair**. A `POST /api/orders` mapping does not imply the server allows `POST /api/orders/42`. Similarly, `/api/orders/42/` may differ from `/api/orders/42` depending on configuration.

Read the OpenAPI contract and controller annotations; check prefixes like `/v1`, `/api`, context paths, trailing slashes, and route rewrites. Verify whether the deployed application matches the contract version the client is using.

### Step 4 — Identify Which Layer Returned 405

In the flow `client → CDN/WAF → API gateway/reverse proxy → Spring Security/filters → Spring MVC controller`, any layer capable of blocking methods can be the response source.

Useful signals include proxy response headers (if any), trace IDs, gateway access logs, application access logs, whether the controller was invoked, and Spring MVC exception logs. When authorized for internal access, test the same request via the gateway and directly against the service in a test environment; differences in response pinpoint the layer. Avoid exposing internal endpoints publicly just to reproduce errors.

### Step 5 — Fix the Contract or the Caller

If the client used the wrong method, fix the HTTP client/SDK per OpenAPI and verify the actual outgoing request. If the API truly needs a new method, add the mapping along with business behavior, authentication/authorization, tests, OpenAPI description, and corresponding gateway config. If the gateway blocks a valid method, adjust the policy on that specific route with appropriate permissions. **Never enable all HTTP methods across the entire API** just to make 405 disappear.

A 405 caused by an unsupported method **cannot be solved by retrying the same request**. Repeated retries only add load; either the request or the configuration must change.

## 4. Reproducing with Spring Boot / Spring MVC

Suppose a Java 17+ API with Spring Boot 3 / Spring Framework 6 declares:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    OrderView getOrder(@PathVariable long id) {
        return new OrderView(id, "NEW");
    }

    @PatchMapping("/{id}")
    OrderView patchOrder(@PathVariable long id,
                         @RequestBody ChangeStatus body) {
        return new OrderView(id, body.status());
    }

    record OrderView(long id, String status) {}
    record ChangeStatus(String status) {}
}
```

The snippet intentionally uses dummy data to focus on method routing; a real application also needs services, validation, persistence, and authorization. Here:

- `GET /api/orders/42` matches `getOrder`.
- `PATCH /api/orders/42` matches `patchOrder`.
- `PUT /api/orders/42` has no matching mapping, so Spring MVC normally returns **405** via its default exception handling mechanism.
- Spring MVC supports `HEAD` for `GET` routes; verify actual behavior of your framework version and filters when evaluating `Allow`.

Run these three commands in your running app environment:

```bash
curl -i "http://localhost:8080/api/orders/42"

curl -i -X PATCH "http://localhost:8080/api/orders/42" \
  -H "Content-Type: application/json" \
  -d '{"status":"PAID"}'

curl -i -X PUT "http://localhost:8080/api/orders/42" \
  -H "Content-Type: application/json" \
  -d '{"status":"PAID"}'
```

If the app uses Spring Security, unauthenticated requests may be rejected with 401/403 before handler selection. Therefore, verify routes at two levels: isolated Spring MVC tests and full security/gateway tests in a production-like environment.

### Automated Tests Protecting 405 and `Allow` Behavior

Example using JUnit 5, Spring Test MockMvc, and the controller above:

```java
import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class OrderControllerMethodTest {
    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new OrderController())
        .build();

    @Test
    void putToExistingRouteReturns405WithAllow() throws Exception {
        mvc.perform(put("/api/orders/42")
                    .contentType("application/json")
                    .content("{\"status\":\"PAID\"}"))
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().exists(HttpHeaders.ALLOW))
            .andExpect(result -> {
                String headerValue =
                    result.getResponse().getHeader(HttpHeaders.ALLOW);
                var allowed = Arrays.asList(headerValue.split("\\s*,\\s*"));
                assertTrue(allowed.contains("GET"));
                assertTrue(allowed.contains("PATCH"));
            });
    }
}
```

The test intentionally checks **presence of the primary methods** rather than exact string equality on `Allow`: the framework may include `HEAD` or `OPTIONS`, and token order is not fixed. Additional tests should cover non-existent paths (404), wrong `Content-Type` (415), access control (401/403), and calls through the gateway.

If you write a custom `@ControllerAdvice` or `HandlerExceptionResolver` to render exceptions as JSON/Problem Details, **preserve the `Allow` header** from `HttpRequestMethodNotSupportedException` when returning 405. Producing a nice body while dropping `Allow` deprives clients of diagnostic info and violates HTTP semantics.

## 5. 405, `OPTIONS`, `HEAD`, and CORS

Two frequently confused headers are:

| Header | Role | Where it typically appears |
| --- | --- | --- |
| `Allow` | HTTP methods currently supported by the target resource; mandatory on 405. | 405 responses, and optionally `OPTIONS` responses. |
| `Access-Control-Allow-Methods` | Methods permitted in CORS exchanges for a specific origin under CORS policy. | CORS preflight `OPTIONS` responses. |

When a browser makes a cross-origin request with a method or headers requiring preflight, it may send:

```http
OPTIONS /api/orders/42 HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,authorization
```

If CORS is configured properly and the request is allowed, the response may contain:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: content-type, authorization
```

This is an example of **CORS policy**, not a guarantee that every route handles all listed methods. Conversely, having a valid `PATCH` route does **not guarantee** browsers can call it if preflight is blocked by CORS or a security filter.

When the browser reports a CORS error:

1. Open **Network** in DevTools to see whether an `OPTIONS` preflight occurred, which method the browser intends to send, and the status of each request.
2. Check `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and credential policies.
3. Call the API with `curl` to observe real HTTP status/headers, because `curl` does not enforce browser CORS policies.
4. If `OPTIONS` gets 405/401/403 before reaching the controller, inspect CORS configuration, security filters, and gateway; if the actual `PATCH` gets 405, check method mappings.

Use `curl -I` to send **HEAD** when you only need to inspect headers without downloading the body. Declaring `GET` in Spring MVC normally enables the corresponding `HEAD`; do not manually create a `HEAD` route returning a body like GET. `OPTIONS` can be handled automatically by the framework, though it still needs proper configuration with the gateway and CORS.

## 6. Subtle Scenarios in Production

**Prefix or method differences across environments.** The client calls `PATCH /api/v2/orders/42` per new OpenAPI docs, but the deployed service only supports GET or runs an older version. Compare actual routes on the failing environment against the published contract.

**Gateway/WAF blocks PUT, PATCH, or DELETE.** The controller already has `@PatchMapping`, yet the gateway only allows `GET, POST`. A 405 can appear with zero request logs in the controller. Compare access logs and request IDs across each layer before editing the controller.

**Redirects alter how the request is sent.** A 301/302 redirect may cause some clients to convert `POST` into `GET`; 307/308 redirects are designed to preserve the method. Inspect the post-redirect request in logs rather than only the initial request.

**Custom handlers alter headers or status codes.** A `@ControllerAdvice`, filter, or proxy might turn 405 into another status code or strip `Allow`. Inspect both raw responses and error mapping logic, not just SDK error messages.

**Confusing authorization errors with method errors.** When a method exists but the caller lacks permission, handle it via authentication/authorization policy (401/403, or intentional 404 when hiding resources); never use 405 to indicate that a specific user lacks permission.

**Method override and proxy rewrites.** Some legacy systems use `X-HTTP-Method-Override` or middleware that translates methods. Check both the wire method and the post-middleware method; do not enable method override unless required by contract and security policy.

**Caching error responses.** Under HTTP, 405 can be heuristically cached unless directives prevent it. Right after changing supported methods, inspect `Cache-Control` policies and intermediate caches if stale 405s persist.

## 7. Quick Investigation Checklist

- [ ] Recorded the **actual method**, full URI, and response status/headers.
- [ ] Read `Allow` upon receiving 405 instead of guessing from the body.
- [ ] Compared `(method, path)` routes against OpenAPI and the running controller.
- [ ] Distinguished 405 from 404, 415, 501, 401/403, and CORS preflight failures.
- [ ] Identified whether the error originated at the gateway, filter/security layer, or Spring MVC.
- [ ] Fixed the right layer and updated tests and API documentation if the contract changed.
- [ ] Re-verified valid routes, unsupported methods, and the `Allow` header.

### Self-Check Exercise

Given an API supporting only `GET /api/items/{id}` and `DELETE /api/items/{id}`, where `/api/items/7` exists and there are no security barriers:

| Request | Reasonable result | Explanation |
| --- | --- | --- |
| `GET /api/items/7` | 200 (assuming retrieval succeeds) | Valid path and method. |
| `POST /api/items/7` | **405**, with `Allow` | Resource/route exists, but does not accept POST. |
| `GET /api/itmes/7` | **404** | Misspelled path; no matching route. |
| `DELETE /api/items/7` | 2xx/204 if deletion succeeds | Supported method; business outcome determines exact status. |

In real systems, outcomes can change if Spring Security, proxies, or resource-hiding policies intervene. When verifying a 405, prioritize evidence from the **actual request**, **`Allow`**, **deployed mappings**, and **logs from the layer returning the response**.

## References

- [RFC 9110 — HTTP Semantics, Section 15.5.6 (405 Method Not Allowed)](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.6).
- [RFC 9110 — HTTP Semantics, Section 10.2.1 (Allow)](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.1).
- [Spring Framework — Request Mapping](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html).
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
