# ExceptionMapper and Unified Error Formatting

> **Module:** `INTEGRATION_API_REST` — **Jakarta REST** chapter. Lesson on designing REST API errors grounded in resources, URIs, HTTP methods, status codes, and clear data contracts. Focus: `ExceptionMapper` in Jakarta REST (JAX-RS), `@Provider`, **Problem Details (RFC 9457)** format, security, testing, and comparisons with Java/Spring MVC. These principles also apply when APIs include pagination, caching, idempotency, or asynchronous processing.

## 1. Scenario: Same Business Error, Multiple Response Formats

`GET /v1/orders/ord_missing` cannot find an order; `POST /v1/orders/ord_916/cancellations` tries to cancel a shipped order. If one endpoint returns `500` and another returns `200 {"success":false}`, consumers cannot tell whether to retry, fix input, or stop.

A consistent contract for a non-cancellable order error:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "code": "ORDER_NOT_CANCELLABLE",
  "detail": "The order has already shipped and cannot be cancelled."
}
~~~

**Exceptions are a Java mechanism for signaling errors; HTTP status codes and representations form the contract between client and server.** Jakarta REST provides `ExceptionMapper<E>` to establish a clean boundary between those two layers.

**After this lesson**, you can register the right mappers, produce stable Problem Details, classify status codes, preserve HTTP headers, write Java/Jakarta REST code alongside Spring comparisons, and test error handling and security.

## 2. Where Does `ExceptionMapper` Fit in Jakarta REST?

`ExceptionMapper<E extends Throwable>` is an SPI contract:

~~~java
package jakarta.ws.rs.ext;

public interface ExceptionMapper<E extends Throwable> {
    jakarta.ws.rs.core.Response toResponse(E exception);
}
~~~

When an exception is thrown while a Jakarta REST runtime processes a request, the runtime locates the matching mapper for that exception type and uses the returned `Response`. Providers are typically registered via `@Provider` and the implementation's discovery/configuration mechanism.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Security, routing, JAX-RS runtime"]
    B --> C["Resource -> service -> persistence"]
    C --> D{"Exception?"}
    D -- "No" --> H["2xx/3xx HTTP response"]
    D -- "Yes" --> E["Find matching ExceptionMapper"]
    E --> F{"Mapper found?"}
    F -- "Yes" --> G["Response status + headers + entity"]
    F -- "No" --> I["Default runtime/container handling"]
    G --> J["MessageBodyWriter/serialization"]
~~~

`@Provider` is not an endpoint; the mapper runs **after an exception occurs** and must be fast, avoiding heavy queries or throwing new errors.

### 2.1. Exception Type Selects the Mapper

The runtime chooses the mapper matching the exception, typically favoring the nearest type in the inheritance hierarchy. An overly broad mapper like `ExceptionMapper<Throwable>` can swallow framework errors. Never register two competing mappers for the same type or use `@Priority` as a substitute for proper classification.

### 2.2. Registering Providers

~~~java
import jakarta.ws.rs.ApplicationPath;
import jakarta.ws.rs.core.Application;
import java.util.Set;

@ApplicationPath("/api")
public class RestApplication extends Application {
    @Override
    public Set<Class<?>> getClasses() {
        return Set.of(
            OrderResource.class,
            OrderNotFoundMapper.class,
            OrderConflictMapper.class,
            UnexpectedExceptionMapper.class
        );
    }
}
~~~

Register all resources and providers; `@ApplicationPath("/api")` plus `@Path("/v1/orders")` produces `/api/v1/orders`. Discovery/CDI depends on the runtime; **do not assume `@Provider` is always auto-scanned**.

### 2.3. Errors That Do Not Necessarily Go Through a Mapper

Some errors happen in a **reverse proxy, servlet container, or auth filter before JAX-RS**, or once a response has already begun streaming. They may never reach `ExceptionMapper`. Before designing an error format, identify which layer owns each error:

| Where Error Occurs | Typical Handling Mechanism |
|---|---|
| JAX-RS resource/service | Registered `ExceptionMapper` |
| Body parsing / matching / Jakarta REST validation | Mapper or runtime default mechanism |
| Servlet/security filter running before JAX-RS | Separate filter/security entry point |
| API gateway rejecting oversized payloads | Gateway error contract |
| Streaming already sent headers/first bytes | Cannot reliably alter status or body |

Gateways or security filters may still emit a different error format.

## 3. `application/problem+json` Error Contract per RFC 9457

Problem Details defines standard members:

| Member | Role | Notes |
|---|---|---|
| `type` | URI identifying the problem type | Keep stable; ideally host documentation at the URI |
| `title` | Short human-readable summary | Never include secrets/PII |
| `status` | HTTP status for this occurrence | Must match the actual response status line |
| `detail` | Specific occurrence explanation | May be localized; do not use as a logic key |
| `instance` | URI identifying this specific occurrence | Never include tokens or internal URLs |
| `code` | **Application-defined extension** error code | For stable client branching |
| `errors` | Extension array of field errors, if needed | Bound size and reflected values |
| `traceId` | Extension correlation ID, if needed | Generated/verified server-side |

`type` should be a stable URI; clients do not need to fetch it on every error. `code/errors/traceId` are extensions that must be documented.

### 3.1. Controlled Field Errors

For 400 errors, you may include `"errors":[{"field":"productId","code":"NotBlank"},{"field":"quantity","code":"Min"}]`. Never return `rejectedValue` containing PII; `detail` may be translated while clients branch on `status/type/code`.

### 3.2. Status, Headers, and Body Must Agree

A mapper can call `Response.status(409).type("application/problem+json").entity(problem).build()`. However:

- `401` must include the right challenge, typically `WWW-Authenticate: Bearer ...` for OAuth 2.0 Bearer.
- `405` must preserve `Allow`; `429` or `503` may include `Retry-After`.
- `406` means response negotiation failed; do not force a JSON body when the client only accepts XML. Returning `406` **without a body** is valid.
- `204`, `304`, and `HEAD` prohibit response bodies; never force Problem Details into them.
- User-specific data should not be publicly cached; for errors containing private context, use `Cache-Control: no-store` or an analyzed cache policy.

If a response fails after streaming part of its body, you generally **cannot** change `200` to `500` and emit a new JSON error. Design streaming protocols, checksums, and disconnect logging instead of assuming a mapper can rewrite the HTTP status.

## 4. Mapping Table: Business Errors and Technical Errors

| True Cause | HTTP Status | Consumer Behavior |
|---|---|---|
| Malformed JSON, wrong query/path type | `400 Bad Request` | Fix request |
| Missing or constraint-violating DTO field | `400`, or `422` if chosen by contract | Display field errors |
| Missing/expired token | `401 Unauthorized` | Re-authenticate |
| Authenticated but lacks permission | `403 Forbidden` or `404` to hide existence | Do not probe other objects |
| Resource not found in permitted scope | `404 Not Found` | Check ID/URI |
| Action conflicts with state | `409 Conflict` | Re-GET current state |
| `If-Match` sent with stale ETag | `412 Precondition Failed` | Fetch latest representation |
| Endpoint requires `If-Match` but header missing | `428 Precondition Required` | Supply precondition |
| Unsupported payload media type | `415 Unsupported Media Type` | Change `Content-Type` |
| Client only accepts unproducible representation | `406 Not Acceptable` | Change `Accept` |
| Payload size limit exceeded | `413 Content Too Large` | Do not retry same payload indefinitely |
| Rate limit or quota exceeded | `429 Too Many Requests` | Bounded backoff |
| Unexpected DB/storage/network error | `500` or `503` depending on case | Follow retry/alert policy |

**Never map exceptions mechanically by Java class name.** `PersistenceException` could be a business unique constraint or a schema bug. `OptimisticLockException` may be a 409 conflict, while `412` is only for failed HTTP preconditions. Classify at the service or adapter layer and throw **meaningful domain exceptions**, instead of letting `ExceptionMapper<Throwable>` grep SQL messages to guess a status code.

### 4.1. Separating Request Validation from Server Errors

A request with `quantity=0` is an input error, whereas business checks like "out of stock" may be 409/422 per contract. Conversely, `NullPointerException`, commit failures, or lost DB connections are never 400. If a mapper turns all runtime exceptions into 400, clients are blamed unfairly and operations lose 5xx signals.

## 5. Java/Jakarta REST: Resources Express the Happy Path Only

Example uses **Jakarta REST 3.x**, Java 17, and Jakarta Bean Validation. The resource receives JSON, creates orders, and handles cancellation requests. Dependencies such as CDI, JSON-B/Jackson/JSON-P providers, persistence, and JWT security must be configured in the actual runtime.

### 5.1. Separating Input DTOs from Entities

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
    @NotBlank String productId,
    @NotNull @Min(1) Integer quantity
) {}

public record OrderView(
    String id, String status, String currency, String totalAmount
) {}
~~~

Never bind persistence entities from requests: `ownerId`, `tenantId`, `isPaid`, and prices must be server-controlled. The JSON provider must serialize records properly.

### 5.2. Resource and Domain Exceptions

~~~java
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;
import java.net.URI;

@Path("/v1/orders")
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class OrderResource {
    @Inject OrderService orders;
    @Context SecurityContext security;
    @Context UriInfo uriInfo;

    @GET
    @Path("{id}")
    public OrderView get(@PathParam("id") String id) {
        return orders.readVisible(principal(), id);
    }

    @POST
    public Response create(@Valid CreateOrderRequest request) {
        OrderView created = orders.createAuthorized(principal(), request);
        URI location = uriInfo.getAbsolutePathBuilder()
            .path(created.id()).build();
        return Response.created(location).entity(created).build();
    }

    @POST
    @Path("{id}/cancellations")
    public Response cancel(@PathParam("id") String id) {
        orders.cancelAuthorized(principal(), id);
        return Response.noContent().build();
    }

    private String principal() {
        if (security.getUserPrincipal() == null) {
            throw new NotAuthorizedException("Bearer");
        }
        return security.getUserPrincipal().getName();
    }
}

interface OrderService {
    OrderView readVisible(String subject, String id);
    OrderView createAuthorized(String subject, CreateOrderRequest body);
    void cancelAuthorized(String subject, String id);
}
~~~

`GET` returns 200; creating an order returns **201 Location**; synchronous cancel returns 204, or 202 + operation monitor when asynchronous. `@Consumes` governs request bodies; bodyless GET uses `Accept` to request responses.

Authenticate at the security layer before the resource; `SecurityContext` and `@RolesAllowed` **do not replace** tenant/owner/ACL checks in the service.

Suppose the service throws these exceptions:

~~~java
public final class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException() {
        super("Order unavailable");
    }
}

public final class OrderConflictException extends RuntimeException {
    public OrderConflictException() {
        super("Order state conflict");
    }
}
~~~

In a real project, place each public class in its own Java file. Services express only domain reasons; they **never** hardcode `Response.status(409)` or depend directly on HTTP. That allows the same service to be called from batch jobs, message consumers, or REST resources.

## 6. Build Problem Details Once, Reuse Across Mappers

JSON-P `JsonObject` can build error bodies without coupling to JPA entities. The example below **assumes the runtime has a JSON-P `MessageBodyWriter` registered** for `JsonObject` and `application/problem+json`; otherwise, install a matching JSON provider or switch to a tested DTO/serializer.

~~~java
import jakarta.json.Json;
import jakarta.json.JsonObject;
import jakarta.ws.rs.core.Response;

public final class Problems {
    private static final String BASE =
        "https://api.example.test/problems/";

    private Problems() {}

    public static Response of(
            int status, String typeSlug, String title,
            String code, String safeDetail) {
        JsonObject body = Json.createObjectBuilder()
            .add("type", BASE + typeSlug)
            .add("title", title)
            .add("status", status)
            .add("code", code)
            .add("detail", safeDetail)
            .build();
        return Response.status(status)
            .type("application/problem+json")
            .header("Cache-Control", "no-store")
            .entity(body)
            .build();
    }
}
~~~

Here `status` in the body matches the response line. `title` and `safeDetail` are **explicitly authored**, never copied verbatim from `exception.getMessage()`. If adding `traceId`, use a server-generated or gateway-verified value; avoid embedding URLs with tokens or another tenant's data in `instance`.

### 6.1. Dedicated Domain Mappers

~~~java
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.ext.ExceptionMapper;
import jakarta.ws.rs.ext.Provider;

@Provider
public final class OrderNotFoundMapper
        implements ExceptionMapper<OrderNotFoundException> {
    @Override
    public Response toResponse(OrderNotFoundException exception) {
        return Problems.of(404, "order-not-found",
            "Order not found", "ORDER_NOT_FOUND",
            "No accessible order was found.");
    }
}

@Provider
public final class OrderConflictMapper
        implements ExceptionMapper<OrderConflictException> {
    @Override
    public Response toResponse(OrderConflictException exception) {
        return Problems.of(409, "order-state-conflict",
            "Order state conflict", "ORDER_STATE_CONFLICT",
            "Current state does not allow this operation.");
    }
}
~~~

These are **two separate public classes**, shown in one code block for readability. Fixed-status mappers are easy to unit-test. Never use a generic `BusinessException` carrying untrusted client-derived messages as `detail`, as those messages may be unsafe or unstable.

### 6.2. Fallback Mapper: Preserve `WebApplicationException`

An `ExceptionMapper<Exception>` for unmapped errors can return 500, while preserving runtime-generated HTTP exceptions:

~~~java
import jakarta.ws.rs.WebApplicationException;
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.ext.ExceptionMapper;
import jakarta.ws.rs.ext.Provider;
import java.util.logging.Level;
import java.util.logging.Logger;

@Provider
public final class UnexpectedExceptionMapper
        implements ExceptionMapper<Exception> {
    private static final Logger LOG =
        Logger.getLogger(UnexpectedExceptionMapper.class.getName());

    @Override
    public Response toResponse(Exception exception) {
        if (exception instanceof WebApplicationException http) {
            // Do not accidentally turn 400/401/403/404/405/406/415 into 500,
            // and do not strip existing response headers.
            return http.getResponse();
        }
        LOG.log(Level.SEVERE,
            "Unhandled REST exception", exception);
        return Problems.of(500, "internal-error",
            "Internal server error", "INTERNAL_ERROR",
            "Unable to complete the request at this time.");
    }
}
~~~

**Important tradeoff:** `return http.getResponse()` **preserves status and headers** like `Allow` and `WWW-Authenticate`, though the framework's default error body may **not** be Problem Details. To standardize `BadRequestException`, `NotAllowedException`, `NotSupportedException`, and `NotAcceptableException` as well, write dedicated mappers or a tested HTTP adapter that preserves status/headers and handles `406`/`HEAD` explicitly. Never call `Response.status(http.getResponse().getStatus())` and inadvertently drop all headers.

This fallback is not a universal "firewall" either: failures before JAX-RS, after response commit, or while serializing the mapper's own body take different paths. Never assume every JVM-level `Error` can be safely handled; severe errors like out-of-memory require load shedding, monitoring, and proper restart policies.

### 6.3. 500 Errors Must Be Safe

Never return stack traces, SQL, storage keys, or tokens. Keep `type/code` stable and log internally with a safe `traceId` without exposing infrastructure details to clients.

## 7. Runtime Errors: Validation, JSON Parsing, and Media Types

Not every exception is thrown intentionally by resource code.

### 7.1. Bean Validation

`@Valid CreateOrderRequest` triggers Jakarta Bean Validation when a validation provider is integrated. Input parameter errors typically return **400** with invalid field names, e.g. `quantity: Min`. However:

- Some runtimes emit default validation bodies differing from your mapper; test against your active implementation/version.
- `jakarta.validation.ConstraintViolationException` is not always an **input error**: if validation fails on a **resource return value**, that is a 500 server error. Never map every `ConstraintViolationException` to 400.
- Return only public-safe field names and constraint codes; cap error counts and avoid `invalidValue` containing PII.

To unify complex form/DTO errors, validate inputs at the boundary and throw a `RequestValidationException` holding sanitized errors, then register `ExceptionMapper<RequestValidationException>` returning 400. Also configure the runtime's default validation handling so two different error body shapes never emerge.

### 7.2. JSON Parsing, Parameters, and Negotiated Representations

| Case | Possible Exception | HTTP Policy |
|---|---|---|
| Malformed or unreadable JSON | Reader/JSON provider may raise `BadRequestException` or a wrapped exception | `400` |
| `@PathParam`/`@QueryParam` wrong type | Runtime conversion exception; status depends on type and context | `400` or `404` per runtime rules |
| Unsupported `Content-Type` on resource | `NotSupportedException` | `415` |
| `Accept` rejects producible responses | `NotAcceptableException` | `406` |
| Method unsupported on URI | `NotAllowedException` | `405` and `Allow` |

Avoid catching exact `JsonProcessingException` across runtimes: JSON-B, JSON-P, and Jackson wrap errors differently. **Test the observed HTTP response** rather than relying on one library's implementation details.

### 7.3. HTTP Standards Outrank Cosmetic Consistency

`Content-Type: text/plain` sent to `@Consumes(application/json)` → **415**, even if the bytes look like JSON. `Accept: application/xml` against a JSON-only server → **406**; omitting a body is fine rather than forcing `application/problem+json`. If the server advertises a format yet its serializer crashes, that is a server error, not 406.

## 8. Security: Mappers Do Not Replace Authentication and Authorization

Most security violations must be blocked **before reading or returning sensitive data**:

- **401 Unauthorized:** missing/expired token or unauthenticated caller; include valid `WWW-Authenticate` for the scheme in use.
- **403 Forbidden:** authenticated caller lacks permission for the action.
- **Intentional 404 Not Found:** for objects outside the tenant, APIs may hide existence while internal logs record the real reason.
- **429 Too Many Requests:** quota/rate exceeded; include `Retry-After` when a retry window is known.

`@RolesAllowed("ORDER_READER")` (when Jakarta Security/role checks are active in the runtime) provides coarse operation-level checks, which are **not enough** to decide if the caller can read order `ord_916`. Services must filter by owner/tenant/ACL from the verified identity to prevent **BOLA/IDOR**.

Never trust client-supplied `tenantId` in bodies or arbitrary headers to grant access. When a service finds no row in the caller's scope, it can throw the same `OrderNotFoundException` for both missing IDs and unauthorized IDs. The mapper returns one generic message without distinguishing the two causes to the caller.

### 8.1. Errors Occurring Before JAX-RS

JWT validation may run in a gateway, container, or `ContainerRequestFilter`; filters can call `abortWith(response)` before entering the resource. Truly verify signature/issuer/audience/expiration/scopes rather than treating any `Bearer` string as an identity. Keep `WWW-Authenticate`, enforce object-level permissions in the service, and never leak tokens. Error codes can align across layers, though JAX-RS mappers do not automatically catch gateway/filter errors.

## 9. Comparing Jakarta REST and Spring MVC

| Purpose | Jakarta REST (JAX-RS) | Spring MVC |
|---|---|---|
| Define endpoint | `@Path`, `@GET`, `@POST` | `@RequestMapping`, `@GetMapping`, `@PostMapping` |
| Convert exception to response | `ExceptionMapper<T>` + `@Provider` | `@ExceptionHandler` + `@RestControllerAdvice` |
| HTTP result | `jakarta.ws.rs.core.Response` | `ResponseEntity<?>` |
| Standard error body | Build Problem Details / JSON provider | `org.springframework.http.ProblemDetail` (Spring 6+) |
| Pre-controller errors | Container/security filter | Spring Security filter chain |
| Framework errors | JAX-RS runtime/providers | `ResponseEntityExceptionHandler` and MVC resolvers |

**Equivalent Spring MVC** example for the 409 domain mapper:

~~~java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class SpringOrderErrorAdvice {
    @ExceptionHandler(OrderConflictException.class)
    ResponseEntity<ProblemDetail> orderConflict(
            OrderConflictException error) {
        ProblemDetail p =
            ProblemDetail.forStatus(HttpStatus.CONFLICT);
        p.setType(URI.create(
            "https://api.example.test/problems/order-state-conflict"));
        p.setTitle("Order state conflict");
        p.setDetail("Current state does not allow this operation.");
        p.setProperty("code", "ORDER_STATE_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
~~~

This is a **comparison**, not two handlers meant to run side by side. With Jakarta REST/Jersey in Spring Boot, MVC `@RestControllerAdvice` **does not automatically handle** JAX-RS exceptions; use `ExceptionMapper`. With `@RestController`, use MVC advice. Both require separate security testing.

## 10. OpenAPI 3.1: Turning Error Formats into a Contract

~~~yaml
openapi: 3.1.0
info: {title: Orders API, version: 1.0.0}
paths:
  /v1/orders/{id}:
    get:
      security: [{bearerAuth: []}]
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '200': {description: Order within permitted scope}
        '401': {description: Unauthenticated}
        '404': {$ref: '#/components/responses/Problem'}
  /v1/orders/{id}/cancellations:
    post:
      security: [{bearerAuth: []}]
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '204': {description: Order cancelled per synchronous contract}
        '403': {description: Forbidden}
        '409': {$ref: '#/components/responses/Problem'}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  responses:
    Problem:
      description: RFC 9457 error
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/Problem'}
  schemas:
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        instance: {type: string, format: uri-reference}
        code: {type: string}
~~~

In a complete system, document `400/405/406/415/422/429/500/503` where applicable plus headers such as `Allow`, `WWW-Authenticate`, and `Retry-After`. The spec states the **expected contract**; it does not register mappers or security filters for you. Verify OpenAPI against live HTTP responses, especially for gateway-originated errors.

## 11. Testing: Observe Errors Over HTTP Instead of Only Calling Mappers

Unit-testing `OrderConflictMapper.toResponse(...)` is helpful, yet it does not prove `@Provider` is registered, the JSON provider serializes `JsonObject`, or the live endpoint returns 409. Write **integration tests starting the Jakarta REST runtime**.

Example using Jersey Test Framework (add the test dependency matching your Jersey/Jakarta REST version):

~~~java
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.core.Application;
import jakarta.ws.rs.core.Response;
import org.glassfish.jersey.server.ResourceConfig;
import org.glassfish.jersey.test.JerseyTest;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderProblemHttpTest extends JerseyTest {
    @Override
    protected Application configure() {
        return new ResourceConfig()
            .register(DemoResource.class)
            .register(OrderNotFoundMapper.class)
            .register(OrderConflictMapper.class)
            .register(UnexpectedExceptionMapper.class);
        // Also register the JSON-P entity writer/provider for the runtime.
    }

    @Path("/demo")
    public static class DemoResource {
        @GET
        @Path("/missing")
        public String missing() {
            throw new OrderNotFoundException();
        }
    }

    @Test
    void shouldMapMissingResourceToProblem() {
        try (Response response = target("demo/missing")
                .request("application/json")
                .get()) {
            assertEquals(404, response.getStatus());
            assertEquals("application/problem+json",
                response.getMediaType().toString());
            String json = response.readEntity(String.class);
            assertTrue(json.contains("ORDER_NOT_FOUND"));
            assertFalse(json.contains("java.lang."));
        }
    }
}
~~~

This is an **illustrative test slice**: configure a real runtime and JSON-P provider alongside the exception/mapper classes from earlier. For stronger assertions, parse the JSON and assert `type`, `status`, and `code`; standalone tests should also verify cache headers. On other implementations, use an appropriate HTTP integration test without requiring `JerseyTest`.

### 11.1. Recommended Test Matrix

| Request or Induced Fault | Status / Condition to Verify |
|---|---|
| Valid ID, no matching order | `404`, stable Problem type/code |
| ID belonging to another tenant | `404` or `403` per policy, no owner leaked |
| Cancel an already shipped order | `409`, DB unchanged |
| DTO violates `@Valid` | `400` or `422` per contract, safe field errors |
| Malformed JSON | `400`, no parser stack trace leaked |
| Unsupported `Content-Type` | `415`, order-creation logic not run |
| `Accept` XML only, JSON-only server | `406`, JSON body not forced |
| Unsupported HTTP method | `405`, preserves `Allow` |
| Missing token or insufficient scope | `401`/`403` via security, preserves required headers |
| Stale `If-Match` | `412`, state not overwritten |
| Unexpected DB/storage fault | `5xx`, hides SQL/JDBC URLs |
| Quota 429 error | `429`; `Retry-After` if policy defines one |

Run tests both with valid credentials and without tokens so **401 does not mask 415/406**. Verify DB state in integration tests rather than asserting JSON alone. For errors occurring mid-stream after commit, assert disconnect/observability behavior instead of expecting a mapper to change the status to 500.

## 12. Exercise: Standardizing Errors for an Orders API

**Context:** an application using Jakarta REST/Jersey accepts JSON on `POST /v1/orders`, reads `GET /v1/orders/{id}`, and cancels via `POST /v1/orders/{id}/cancellations`. Some resources use `try/catch` returning `200 {"error":"..."}`, while others return raw database exception messages.

**Tasks:**

1. Define at least four domain exceptions: not found, non-cancellable, quota exceeded, and stale version. Pick status codes and explain why.
2. Write a `Problems` factory emitting `application/problem+json` with stable `type`/`title`/`status`/`code`, never raw stack traces.
3. Register specialized `@Provider ExceptionMapper<T>` implementations for 404/409; add a fallback that **does not convert** `WebApplicationException` to 500.
4. Design handling for 400 from `@Valid` and malformed JSON, explaining why return-value validation failures must be treated as server errors.
5. Configure auth/tenant ACLs; verify cross-tenant callers cannot discover order owners and 401 carries an appropriate challenge.
6. Add OpenAPI specs for 400/401/404/409/412/415/429, marking `code` as an extension.
7. Write at least eight HTTP integration tests covering `Allow` on 405, incompatible `Accept`, masked SQL errors, stale `If-Match`, and rolled-back transactions on failure.

**Hints:** business errors are decided in the service; mappers only translate them to HTTP. When handling 405/401/429, never drop headers; once streaming starts, do not try to emit Problem Details as a fresh response. If the app uses Spring MVC instead of Jakarta REST, move the mechanism to `@RestControllerAdvice` while keeping the **exact same HTTP contract**.

## 13. Key Takeaways

`ExceptionMapper` and `@Provider` centralize exception-to-HTTP translation in Jakarta REST. RFC 9457 gives clients stable `status/type/code` fields, yet **HTTP semantics must never be sacrificed merely for uniform JSON**.

Use dedicated mappers for domain errors, route validation/framework errors through tested policies, preserve essential headers, enforce 401/403 at security boundaries, and hide internals on 5xx. A truly unified error contract must be proven **via HTTP integration tests, access-control checks, and post-failure data state**, not merely by having an `ExceptionMapper` class.
