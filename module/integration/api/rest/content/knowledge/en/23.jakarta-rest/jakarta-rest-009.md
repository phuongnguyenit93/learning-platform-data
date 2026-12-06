# ContainerRequestFilter, ContainerResponseFilter, and Interceptors

> **Module:** INTEGRATION_API_REST — learn REST API design around resources, URIs, HTTP methods/status codes, and clear data contracts; practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.  
> **Chapter:** Jakarta REST.  
> **Focus:** Distinguish **`ContainerRequestFilter`**, **`ContainerResponseFilter`**, and **`ReaderInterceptor`/`WriterInterceptor`**; understand execution timing, scope, ordering, aborting requests, security boundaries, and HTTP contract testing.

## 1. Problem: Cross-Cutting Concerns Without Duplicating Resource Code

Suppose an API exposes endpoints such as:

```http
GET /api/orders/ord-501 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
X-Request-Id: req-123
```

We want every request tagged with a trace ID, certain resources to require the `orders.read` permission, uploaded/JSON bodies bounded in size, and responses to always include `X-Request-Id`. Writing this logic inside every resource method creates duplication, inconsistency, and testing pain.

Jakarta REST offers **pipeline extension providers**:

- **`ContainerRequestFilter`:** reads/modifies request metadata and inspects/aborts before the resource method runs.
- **`ContainerResponseFilter`:** reads/modifies response metadata (status, headers, entity metadata) before writing to HTTP.
- **`ReaderInterceptor`:** wraps **reading the entity from the byte stream** via `MessageBodyReader`.
- **`WriterInterceptor`:** wraps **writing the entity to the byte stream** via `MessageBodyWriter`.

These APIs belong to the `jakarta.ws.rs.*` (Jakarta REST) namespace. They are **not identical** to Servlet `Filter`, Spring MVC `HandlerInterceptor`, or Spring WebFlux `WebFilter`.

**Learning objectives:** choose the right extension point; design `@PreMatching`, `@NameBinding`, and `@Priority`; use `abortWith` safely; avoid reading the body inside metadata filters; and test ordering, status codes, headers, entities, and authorization.

## 2. Pipeline and Interception Points

```mermaid
flowchart TD
    C["Client"] --> F["Gateway/Servlet/Security outside JAX-RS"]
    F --> P["Pre-matching request filter"]
    P --> M["Resource matching"]
    M --> Q["Post-matching request filter"]
    Q --> RI["ReaderInterceptor → MessageBodyReader"]
    RI --> A["Resource / service"]
    A --> RF["Response filter"]
    RF --> WI["WriterInterceptor → MessageBodyWriter"]
    WI --> C
    P -->|abortWith| RF
    Q -->|abortWith| RF
```

This diagram is a **conceptual flow**: requests/responses without an entity may skip reader/writer interceptors.

| Extension Point | Role |
|---|---|
| `@PreMatching ContainerRequestFilter` | Before resource matching: global request ID/metadata |
| Post-match `ContainerRequestFilter` | After resource matching: roles, quotas, per-endpoint header policies |
| `ReaderInterceptor` | Wraps bytes while `MessageBodyReader` deserializes |
| `ContainerResponseFilter` | Adjusts status/headers/entity metadata before writing the response |
| `WriterInterceptor` | Wraps bytes while `MessageBodyWriter` serializes |

`ContainerRequestContext` exposes method, URI, headers, security context, properties, and `abortWith`. `ContainerResponseContext` exposes status, headers, and entity. **Never consume the full body in a metadata filter** just to inspect JSON fields.

## 3. ContainerRequestFilter: Pre-Matching, Post-Matching, and Aborting

`ContainerRequestFilter.filter(ContainerRequestContext)` executes in the request pipeline. `@Provider` enables runtime discovery when packages/registration are properly configured.

### 3.1. Pre-Matching: No Resource Method Yet

```java
import jakarta.annotation.Priority;
import jakarta.ws.rs.Priorities;
import jakarta.ws.rs.container.*;
import jakarta.ws.rs.ext.Provider;
import java.util.UUID;

@Provider
@PreMatching
@Priority(Priorities.AUTHENTICATION - 100)
public class RequestIdFilter implements ContainerRequestFilter {
    public static final String ID = "api.requestId";

    @Override
    public void filter(ContainerRequestContext request) {
        request.setProperty(ID, UUID.randomUUID().toString());
    }
}
```

Before matching, do not rely on `ResourceInfo` or resource method annotations. Rewriting URIs or methods based on unverified `Host`, `Forwarded`, or tenant headers can break routing and security.

### 3.2. Post-Matching and Aborting Requests

Standard filters run after resource matching and can inspect `ResourceInfo` for method metadata. To reject a request:

```java
request.abortWith(Response.status(403)
    .type("application/problem+json")
    .entity(Map.of(
        "type", "https://api.example.com/problems/forbidden",
        "title", "Insufficient permissions", "status", 403))
    .build());
return;
```

`abortWith` prevents the resource from running; response filters may still process the aborted response, while reader interceptors that have not yet run are skipped. `Map` requires a compatible JSON provider. Never return 200 on missing permissions; a role filter does not replace object-level authorization.

## 4. ContainerResponseFilter: Headers and Status

Response filters receive both request and response contexts:

```java
import jakarta.ws.rs.container.*;
import jakarta.ws.rs.ext.Provider;

@Provider
public class RequestIdResponseFilter
        implements ContainerResponseFilter {
    @Override
    public void filter(ContainerRequestContext request,
                       ContainerResponseContext response) {
        Object id = request.getProperty(RequestIdFilter.ID);
        if (id != null) {
            response.getHeaders().putSingle(
                "X-Request-Id", id.toString());
        }
    }
}
```

`setProperty/getProperty` keeps state **per request**. Never store a request ID in a mutable provider field that may be shared across concurrent requests.

Response filters are well suited for setting `Cache-Control`, `Vary`, `X-Request-Id`, or policy metadata. For private data, for example:

```java
response.getHeaders().putSingle("Cache-Control", "no-store");
```

Do not blindly apply `no-store` to public resources if unintended; never overwrite `private` with `public`, guess `Content-Length` before serialization/compression, alter `Content-Type` to mismatch the writer, attach bodies to 204/304, or force error statuses to 200.

If a request is blocked **before Jakarta REST** by a gateway/Servlet/Spring Security layer, the Jakarta REST response filter is not guaranteed to run. Correlation headers must also be ensured by that blocking layer if required by contract.

## 5. ReaderInterceptor: Wrapping Entity Input Streams

`ReaderInterceptor` runs when `MessageBodyReader` deserializes the body. `ReaderInterceptorContext` lets you inspect/replace the `InputStream`, inspect headers/media types, and call **`proceed()`** to pass control to the reader.

Example enforcing a real byte limit even when `Content-Length` is absent:

```java
import java.io.*;
import jakarta.annotation.Priority;
import jakarta.ws.rs.*;
import jakarta.ws.rs.ext.*;

@Provider
@Priority(Priorities.ENTITY_CODER)
public class LimitedBodyReader implements ReaderInterceptor {
    private static final long MAX = 1_048_576L;

    @Override
    public Object aroundReadFrom(ReaderInterceptorContext ctx)
            throws IOException, WebApplicationException {
        InputStream original = ctx.getInputStream();
        ctx.setInputStream(new FilterInputStream(original) {
            private long total;

            private void account(int n) {
                if (n > 0 && (total += n) > MAX)
                    throw new WebApplicationException(413);
            }
            @Override
            public int read() throws IOException {
                int v = super.read();
                if (v != -1) account(1);
                return v;
            }
            @Override
            public int read(byte[] b, int off, int len)
                    throws IOException {
                int n = super.read(b, off, len);
                account(n);
                return n;
            }
        });
        return ctx.proceed();
    }
}
```

This limit applies only during **entity reading**; proxies, Servlets, and multipart parsers still need early limits against excessive buffering. Compressed bodies require bounding both compressed and decompressed bytes. `ReaderInterceptor` does not replace Bean Validation; never drain the stream and starve the JSON provider. A 1 MiB cap does not fit large file-upload endpoints.

`WebApplicationException(413)` is the intended status, though a provider may wrap read errors. **Run real HTTP tests** to ensure it does not turn into 500 or leak internals.

## 6. WriterInterceptor: Wrapping Entity Output Streams

`WriterInterceptor` wraps `MessageBodyWriter` and must call `proceed()` for serialization to continue. Unlike response filters (metadata), it operates on **bytes**.

Example counting bytes written by the serializer without logging the body:

```java
import java.io.*;
import java.util.concurrent.atomic.AtomicLong;
import jakarta.ws.rs.ext.*;

@Provider
public class CountingWriterInterceptor
        implements WriterInterceptor {
    @Override
    public void aroundWriteTo(WriterInterceptorContext ctx)
            throws IOException {
        OutputStream original = ctx.getOutputStream();
        AtomicLong count = new AtomicLong();

        ctx.setOutputStream(new FilterOutputStream(original) {
            @Override
            public void write(int b) throws IOException {
                out.write(b);
                count.incrementAndGet();
            }
            @Override
            public void write(byte[] data, int off, int len)
                    throws IOException {
                out.write(data, off, len);
                count.addAndGet(len);
            }
        });
        try {
            ctx.proceed();
        } finally {
            ctx.setOutputStream(original);
            // metrics.record(count.get()); do not log PII.
        }
    }
}
```

Never close container-managed streams arbitrarily. Metrics count bytes emitted by the writer, which may differ from wire bytes after TLS/chunking or async streaming.

If implementing gzip, negotiate `Accept-Encoding`, set `Content-Encoding: gzip` and `Vary: Accept-Encoding`, handle `Content-Length`/ranges/bodyless responses, and avoid double-compressing. **Never wrap `GZIPOutputStream` while ignoring HTTP headers.** Once output is committed, `WriterInterceptor` cannot reliably switch the status to a JSON Problem Details response.

## 7. `@NameBinding`: Scoping Providers to Resources

Global providers can accidentally block public endpoints. `@NameBinding` applies filters/interceptors only to resource classes or methods carrying the annotation:

```java
import jakarta.ws.rs.NameBinding;
import java.lang.annotation.*;

@NameBinding
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface RequireOrderRead {}
```

```java
import jakarta.annotation.Priority;
import jakarta.ws.rs.*;
import jakarta.ws.rs.container.*;
import jakarta.ws.rs.core.*;
import jakarta.ws.rs.ext.Provider;
import java.util.Map;

@Provider
@RequireOrderRead
@Priority(Priorities.AUTHORIZATION)
public class OrderRoleFilter implements ContainerRequestFilter {
    @Override
    public void filter(ContainerRequestContext request) {
        SecurityContext sc = request.getSecurityContext();
        if (sc == null || sc.getUserPrincipal() == null) {
            request.abortWith(Response.status(401)
                .header("WWW-Authenticate", "Bearer")
                .type("application/problem+json")
                .entity(Map.of("type", "about:blank",
                        "title", "Unauthenticated", "status", 401))
                .build());
        } else if (!sc.isUserInRole("orders.read")) {
            request.abortWith(Response.status(403)
                .type("application/problem+json")
                .entity(Map.of("type", "about:blank",
                        "title", "Insufficient permissions", "status", 403))
                .build());
        }
    }
}
```

```java
import jakarta.inject.Inject;

@Path("/orders")
@Produces("application/json")
public class OrderResource {
    private final OrderService service;

    @Inject
    public OrderResource(OrderService service) {
        this.service = service;
    }

    @GET @Path("/{id}") @RequireOrderRead
    public OrderView get(@PathParam("id") String id) {
        return service.findVisible(id); // Tenant/owner check.
    }
}
```

`OrderService`, DTOs, and CDI integration are defined by the project. The filter checks only **role**; the service must still confirm the order belongs to an authorized tenant to prevent IDOR. `SecurityContext` must come from a trusted authentication source (verifying JWT signature, issuer, audience, expiry, scope mapping), not a spoofable header. Error `Map`s need a configured JSON provider.

You can also use `DynamicFeature.configure(ResourceInfo, FeatureContext)` to register providers dynamically from resource metadata. Resource-level `@NameBinding` does not apply to pre-matching filters running before method selection.

## 8. Execution Order: `@Priority` and Provider Chains

When multiple providers apply to a request, ordering can determine correctness.

Constants in `jakarta.ws.rs.Priorities` express common precedence levels:

| Priority | Purpose |
|---|---|
| `AUTHENTICATION` | Authentication |
| `AUTHORIZATION` | Permission checks |
| `HEADER_DECORATOR` | Adding metadata |
| `ENTITY_CODER` | Reading/writing content encoding |
| `USER` | Default application logic |

**Lower numeric values have higher priority.** Request filters within the pre-matching or post-matching group run in **ascending priority**; response filters run in **descending priority**. Reader/WriterInterceptor chains follow runtime/spec registration and priority rules; **never infer serialization order from class names alone**—write tests verifying the order.

Conceptual ordering:

```text
PRE MATCH : request ID → routing
MATCH     : select resource/method
POST MATCH: authentication/authorization → quota/headers
ENTITY IN : reader interceptors → JSON reader
RESOURCE  : application service
RESPONSE  : response filters
ENTITY OUT: writer interceptors → JSON writer
```

In practice, **authentication at the Servlet/gateway layer** may run before all of Jakarta REST; there is no guarantee that `@Priority(AUTHENTICATION)` on a filter runs ahead of external auth outside the JAX-RS container.

**Avoid depending on order between two providers with equal priority.** When order affects outcomes, assign explicit priorities and test on Jersey/RESTEasy/CXF or your active implementation. Never perform business side effects in a filter just because it "runs earlier"; transactions and idempotency belong in the service.

## 9. HTTP Contract on Success and Interception

For `GET /orders/ord-501` with `@RequireOrderRead`, outcomes must be clearly distinguished:

| Scenario | HTTP | What to Verify |
|---|---|---|
| No valid credentials | 401 + `WWW-Authenticate: Bearer` | Resource does not run; no data leaked |
| Principal present, missing role | 403 Forbidden | Resource does not run, no order leaked |
| Right role, different tenant's order | 403 or 404 per policy | Service blocks object-level access |
| Authorized and order exists | 200 + JSON | Schema-valid body with `X-Request-Id` |

A safe error response:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: 0edbd87c-76b0-4245-b388-b26eef0557b2

{"type":"https://api.example.com/problems/forbidden",
 "title":"Insufficient permissions","status":403}
```

`X-Request-Id` aids correlation and **is not an access token**. If a Servlet/gateway security filter blocks **before** Jakarta REST, that layer must supply the challenge and request ID; do not expect a JAX-RS response filter to be invoked.

## 10. Security and Stability: Keeping Filters from Becoming a Risk

### 10.1. Controls at the Right Layers

- **Authentication:** prefer runtime/container/gateway credential verification; authorization filters trust only an already-verified `SecurityContext`.
- **Object-level authorization:** enforce tenant/resource checks in the service, not just method roles.
- **Request size:** reverse proxies/multipart parsers must block oversized requests early; `ReaderInterceptor` adds a byte cap when reading entities.
- **Logging:** never log `Authorization`, cookies, raw JSON, uploaded files, or PII. Log route template, request ID, and status.
- **Timeouts/backpressure:** stream interceptors must not buffer entire bodies or perform unbounded blocking I/O.
- **Concurrency:** providers may be singletons shared across requests; never store per-request state in mutable instance fields.
- **CORS/CSRF:** for browsers, handle `OPTIONS` preflight before auth policies reject it; if using cookies, evaluate CSRF separately.
- **Error responses:** never return stack traces, SQL, or exception messages; follow `application/problem+json` and never let a filter turn errors into 200.
- **Entity encoding:** never double-compress already compressed data or corrupt `ETag`/`Content-Length`/`Range`; verify `Vary` and caching.
- **Resource cleanup:** container-managed streams must be flushed/closed properly, avoiding leaks and double-closes.

### 10.2. A Subtle Risk: Pre-Matching URI Rewriting

If a pre-matching filter rewrites `/tenant-a/orders` to `/tenant-b/orders` using an untrusted header, service permission checks may receive the wrong tenant scope. Derive tenant scope from the verified principal or a trusted routing policy—never let clients pass a self-declared `X-Tenant-Id` to bypass authorization.

### 10.3. Filters Cannot "Rescue" a Committed Response

If a `WriterInterceptor` hits an error after already writing partial JSON/bytes, the HTTP status may already be on the wire. At that point you cannot reliably return clean Problem Details by calling `response.setStatus(500)`. Validations that determine request validity must run **before** output begins; stream interceptors are primarily for I/O transformations and telemetry.

## 11. Comparison with Spring MVC and Spring WebFlux

Jakarta REST is a standard API for REST resources; Spring MVC uses a different annotation/controller model. The word "interceptor" does **not mean the same thing** on both sides.

| Jakarta REST | Closest Spring MVC Equivalent | Difference |
|---|---|---|
| Pre-match request filter | Servlet `Filter` / `OncePerRequestFilter` | Servlet filters can run before `DispatcherServlet` |
| Post-match request filter | `HandlerInterceptor.preHandle` or security layer | Distinct Spring mapping and lifecycle |
| `ContainerResponseFilter` | `HandlerInterceptor.postHandle`, `ResponseBodyAdvice`, or Servlet response filter | No single 1:1 API for every status/header/body case |
| `ReaderInterceptor` | `RequestBodyAdvice`, `HttpMessageConverter` wrapper | Spring separates advice from converters |
| `WriterInterceptor` | `ResponseBodyAdvice`/converter, Servlet output wrapper | `ResponseBodyAdvice` inspects objects pre-serialization, not byte streams |
| `ExceptionMapper` / `abortWith` | `@RestControllerAdvice`/`ResponseEntity`/Spring Security handlers | Distinct error paths and filter chains |
| JAX-RS `@NameBinding` | Custom annotation + MVC interceptor/security matcher | Different registration and scoping |

A Spring MVC `OncePerRequestFilter` setting a response header:

```java
@Component
class RequestIdServletFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        response.setHeader("X-Request-Id", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            // Record sanitized telemetry if needed.
        }
    }
}
```

This snippet is a **Spring MVC/Servlet sample**, not an implementation of `ContainerRequestFilter`. It requires Servlet, Spring Web, and `UUID` imports.

**Spring WebFlux** uses `WebFilter`/Reactor with non-blocking backpressure and a different lifecycle; never drop a blocking `InputStream` Jakarta REST interceptor into a reactive pipeline assuming it is non-blocking. If an app runs both frameworks, define which runtime owns which endpoints before registering providers/filters.

## 12. OpenAPI: Documenting Filter-Driven Behavior

OpenAPI describes the **observable HTTP contract**, not Java provider execution order. Therefore headers added or requests blocked by filters must appear in response/security schemas:

```yaml
openapi: 3.1.2
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders/{id}:
    get:
      summary: Read an order within permitted scope
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Order
          headers:
            X-Request-Id:
              schema: {type: string}
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id: {type: string}
                  status: {type: string}
        "401":
          description: Unauthenticated
          headers:
            WWW-Authenticate:
              schema: {type: string}
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "403":
          description: Insufficient permissions
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "404": {description: Not found or hidden}
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
```

`bearerFormat: JWT` only documents the scheme; it does not enforce token verification. If a `ReaderInterceptor` size limit can emit 413, document 413 and its error media type on endpoints subject to that limit; do not promise every endpoint accepts 1 MiB bodies if policies vary.

## 13. Testing Filters and Interceptors at the Right Layer

Unit tests on provider classes help, yet **do not prove discovery, priority, or abort paths**. Run integration tests on a real Jakarta REST runtime (Jersey/RESTEasy/CXF or equivalent) with authentication/tenant fixtures.

| Test | Status and Assertions |
|---|---|
| Missing token / missing role | 401 + challenge / 403, resource never invoked |
| Right role, different tenant | 403/404, no order body leaked |
| `@NameBinding` filter | Intercepts annotated methods only, leaves health endpoint untouched |
| `abortWith` | Response filter may run; reader interceptor/resource do not run |
| Concurrent requests | Distinct `X-Request-Id`, no cross-request state bleed |
| Small / chunked oversized JSON | Deserializes cleanly / returns 413 before reaching service |
| Malformed JSON | 400, not misclassified as 413/500 |
| `WriterInterceptor` | JSON unchanged; byte counts / stream faults handled |
| 204/304 | No body; writer interceptor may not be called |
| OPTIONS/CORS | Preflight succeeds per policy without false auth blocks |
| Gzip if enabled | Proper `Content-Encoding`/`Vary` headers, no double compression |

### 13.1. JUnit HTTP Test Example Through the Runtime

```java
import java.net.URI;
import jakarta.ws.rs.client.*;
import jakarta.ws.rs.core.Response;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FilterHttpTest {
    // Fixture starts server and provisions data/tenant/token.
    URI baseUri = URI.create("http://localhost:8080/api");

    @Test
    void noCredentialIs401() {
        try (Client client = ClientBuilder.newClient();
             Response response = client.target(baseUri)
                     .path("orders/ord-501")
                     .request("application/json").get()) {
            assertEquals(401, response.getStatus());
            assertNotNull(response.getHeaderString(
                    "WWW-Authenticate"));
        }
    }

    @Test
    void permittedRequestHasCorrelationId() {
        String token = TestTokens.orderReader(); // Hypothetical fixture.
        try (Client client = ClientBuilder.newClient();
             Response response = client.target(baseUri)
                     .path("orders/ord-501")
                     .request("application/json")
                     .header("Authorization", "Bearer " + token)
                     .get()) {
            assertEquals(200, response.getStatus());
            assertNotNull(response.getHeaderString("X-Request-Id"));
        }
    }
}
```

This is an **illustrative, unexecuted test**; it requires a Jakarta REST Client implementation, test server startup, `TestTokens`, and provider registration. If a security filter outside JAX-RS aborts early, the correlation header may come from that outer layer.

### 13.2. Verifying Ordering and Concurrency

Use a **test-only provider** that records stage names in a per-request recorder (never logging bodies). For requests with an entity, assert the flow: `pre-match → post-match → reader → resource → response filter → writer`. For `abortWith`, assert reader and resource do not run. Set `@Priority` explicitly and test on your actual runtime; never rely on asynchronous logs to deduce order. Run two concurrent requests to prove no request state lives in mutable singleton fields.

## 14. Common Anti-Patterns

| Anti-Pattern | Fix |
|---|---|
| Request filter drains body and drops stream | Use `ReaderInterceptor` and `proceed`, bound bytes |
| Response filter "compresses" entity by changing header only | Use `WriterInterceptor` + proper negotiation/encoding |
| Interceptor forgets `proceed` | Continue chain properly or short-circuit intentionally |
| Pre-match relies on `@Path` annotations | Wait for post-match or use `DynamicFeature` |
| Global provider blocks unintended endpoints | Use `@NameBinding` / selective registration |
| Request ID stored in singleton field | Use request properties |
| Role filter replaces tenant authorization | Service enforces object/tenant checks |
| Trusting unverified Bearer token | Auth provider verifies signature/issuer/audience |
| Response filter turns all errors into 200 | Preserve status, headers, and Problem Details |
| Mock unit tests instead of HTTP tests | Verify discovery, priority, abort, streaming via runtime |

## 15. Practice Exercises

### Exercise A — Pick the Right Extension Point

For each requirement, choose **pre-matching request filter, post-matching request filter, response filter, reader interceptor, or writer interceptor** and explain why:

1. Generate `X-Request-Id` for the API.
2. Check role when a method is annotated with `@RequireOrderRead`.
3. Reject JSON requests larger than 1 MiB even when `Content-Length` is missing.
4. Add `Cache-Control: no-store` on responses holding private data.
5. Compress JSON responses when the client accepts gzip, excluding 204.
6. Check whether the user has access to an order ID belonging to another tenant.
7. Return 409 when an update transaction violates order state rules.

*Hint:* Items 6–7 belong primarily in the application service/domain rather than filters.

### Exercise B — Code Review on Streams and Aborts

A filter reads all of `request.getEntityStream()` to log the payload, then lets the request proceed. Explain what breaks in `MessageBodyReader`, propose an approach that avoids logging PII and bounds bytes, and write tests for small JSON, large JSON, chunked requests, parse failures, and verifying the resource method is skipped after `abortWith`.

### Exercise C — Designing Properly Scoped Authorization

Create a `@NameBinding` for order-read endpoints. The filter checks the `orders.read` role via `SecurityContext`; the service enforces real tenant/owner ownership. Design HTTP 401/403/404, `WWW-Authenticate`, Problem Details, and tests for missing token, wrong role, and wrong tenant, proving no order body leaks on failure.

### Exercise D — Comparing with Spring MVC

Implement `X-Request-Id` using Jakarta REST `ContainerRequestFilter`/`ContainerResponseFilter` and using Spring MVC's `OncePerRequestFilter`. Test a successful request, a validation failure, and a request blocked by a security filter. Create a table showing which layer guarantees the header and when responsibility must move up to the gateway.

## 16. Checklist and Takeaways

- [ ] Choose the right **request/response metadata filter** or **entity interceptor** for the job.
- [ ] `@PreMatching` does not depend on resources; `@NameBinding` and `@Priority` are registered and tested.
- [ ] `abortWith` preserves HTTP status/headers, halts the resource, and leaks no data.
- [ ] `Reader`/`WriterInterceptor` call `proceed`, never lose the stream, and never buffer huge bodies.
- [ ] Size limits enforced at proxy/Servlet and stream layers; compressed payloads bounded safely.
- [ ] Providers store no per-request state in mutable fields and never log PII/tokens.
- [ ] 401 includes challenge; 403/404 respect tenant policy; caching and encoding metadata are accurate.
- [ ] HTTP integration tests cover permissions, aborts, streams, concurrency, CORS, and gateway paths.
- [ ] Clearly separate Jakarta REST from Servlet filters, Spring MVC, and Spring WebFlux.

**`ContainerRequestFilter` processes request metadata and aborts early; `ContainerResponseFilter` controls response metadata; `ReaderInterceptor` and `WriterInterceptor` wrap entity bytes during read/write.** Providers reuse cross-cutting logic, yet never replace authentication, object-level authorization, transactions, or idempotency in the service. Testing on **real HTTP and the target runtime** matters far more than calling provider methods directly.
