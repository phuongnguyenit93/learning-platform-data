# @Path, @GET, @POST, @PUT, @PATCH, and @DELETE

In an orders API, `GET`, `POST`, `PUT`, `PATCH`, and `DELETE` operate on `/api/orders` or `/api/orders/{id}`. Jakarta REST maps URIs and HTTP methods to Java methods; the contract also governs payloads, status codes, authorization, concurrent updates, and retries.

This lesson belongs to the **Jakarta REST** chapter of the **INTEGRATION_API_REST** module, covering REST API design based on resources, URIs, HTTP methods and status codes, along with data contracts, idempotency, caching, OpenAPI, authentication, authorization, error handling, and testing. Examples use Java 17 and Jakarta REST on a compatible Jakarta EE/Jersey/RESTEasy runtime, with a brief comparison to Spring MVC. Specific library names and bootstrap code must be adjusted to match your Jakarta REST runtime and application version.

**Objectives:** after this lesson, learners can distinguish the responsibilities of each annotation, design accurate HTTP semantics, implement safe multi-tenant resources, and write tests that verify not just routing but also side effects and responses.

## 1. Where Does Jakarta REST Sit in a Java Application?

Jakarta RESTful Web Services (commonly **Jakarta REST**, formerly JAX-RS) is the standard API for HTTP resources. Developers use `jakarta.ws.rs.*` to describe resources, while a **runtime/implementation** such as Jersey, RESTEasy, or RESTEasy Reactive receives requests, resolves resource methods, deserializes entities, invokes handlers, and serializes responses.

| Component | Role |
|---|---|
| `@ApplicationPath`, `Application` | Declares base URI and configures the Jakarta REST application |
| `@Path` | Identifies a resource via a URI template |
| `@GET`, `@POST`, `@PUT`, `@PATCH`, `@DELETE` | Binds an **HTTP request method** to a Java method |
| `@Consumes` / `@Produces` | Body media types the resource can **accept** / **return** |
| `@PathParam`, `@QueryParam`, `@HeaderParam`, `@Context` | Binds request parts and injects runtime context |
| `Response` / `EntityTag` / `Request` / `UriInfo` | Builds status/headers/body, validators, preconditions, and URIs |
| `ExceptionMapper`, `ContainerRequestFilter` | Standardizes errors and applies security/policy checks before resources |

Bootstrap example in a Jakarta EE application:

```java
import jakarta.ws.rs.ApplicationPath;
import jakarta.ws.rs.core.Application;

@ApplicationPath("/api")
public class RestApplication extends Application {
    // Runtime can auto-discover resources/providers.
}
```

With this configuration and the app deployed at an appropriate context root, `@Path("/orders")` maps under `/api/orders`. **Context root, full URL, component scanning, and CDI integration depend on the runtime/server**; do not copy this snippet into a Spring Boot app expecting a Jakarta REST endpoint to run immediately. Spring MVC has its own mapping system.

## 2. @Path: Resource URIs, Paths, and Queries

`@Path` on a class defines the root resource; on a method it defines a sub-path or a *sub-resource locator*. Example:

```java
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import java.util.List;

@Path("/orders")
@Produces(MediaType.APPLICATION_JSON)
public class OrderReadResource {
    private OrderService orders; // Requires real CDI/constructor injection.

    @GET
    public List<OrderView> list(
            @QueryParam("status") String status,
            @DefaultValue("20") @QueryParam("size") int size) {
        return orders.searchAuthorized(status, size);
    }

    @GET
    @Path("/{orderId}")
    public OrderView get(@PathParam("orderId") String id) {
        return orders.readAuthorized(id);
    }
}
```

`GET /api/orders` invokes `list`; `GET /api/orders/ord-901` invokes `get`. Use path segments for **resource identification** and query parameters for filtering/pagination; the service must obtain tenant/actor from the verified security context rather than trusting an ID alone. The methods above only illustrate mapping and **do not** yet include full dependency wiring or auth (see Sections 4 and 8).

`@Path("/orders/{id}/items")` **without an HTTP method annotation** can act as a sub-resource locator returning a resource object for continued runtime mapping, not an implicit GET. Avoid action-style URLs like `/cancelOrder` when a business operation can be modeled as a resource such as `POST /orders/{id}/cancellations`. Regex constraints in URI templates are supported, but avoid ambiguous overlaps between static and dynamic paths.

## 3. Five HTTP Methods and Their Business Effects

| Annotation | Meaning | Safe? | Idempotent per HTTP? | Common Success Codes |
|---|---|---|---|---|
| `@GET` | Reads a representation | Yes | Yes | 200, conditional 304 |
| `@POST` | Creates a collection member / processes request | No | Not by default | 201, 200, 202 |
| `@PUT` | Creates/replaces resource state at target URI | No | Yes | 200, 201, 204 |
| `@PATCH` | Applies a set of changes to a resource | No | Not by default | 200, 204 |
| `@DELETE` | Removes resource association per contract | No | Yes | 200, 202, 204 |

GET may write access logs, but must never cause business side effects not requested by the client. Idempotency describes **intended effect**, not a requirement that responses are identical or that external events/emails outside the DB are sent only once.

**GET** reads details and may return an ETag so clients can apply preconditions:

```http
GET /api/orders/ord-901 HTTP/1.1
Authorization: Bearer <access_token>
Accept: application/json

HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord-901","status":"PENDING","version":7}
```

**POST** creates a collection member and identifies the newly created resource:

```http
POST /api/orders HTTP/1.1
Authorization: Bearer <access_token>
Idempotency-Key: e428b48c-4a09-41e0-a234-98b5c2dc7c13
Content-Type: application/json

{"sku":"sku-42","quantity":2}

HTTP/1.1 201 Created
Location: /api/orders/ord-902
Content-Type: application/json

{"id":"ord-902","status":"PENDING"}
```

`Idempotency-Key` is an **opt-in contract mechanism**, not something Jakarta REST enforces automatically. When processed asynchronously, POST may return 202 with a tracking URI instead of claiming completion.

**PUT** replaces the representation at `/orders/{id}`; the API must define the **complete set of replaceable fields**. Idempotent PUT does not prevent two clients from overwriting each other, so critical endpoints require `If-Match`/ETag and atomic CAS. Return 412 when the precondition fails; 428 if mandatory and missing. Whether PUT creates a nonexistent resource depends on URI-allocation policy.

**PATCH** applies a partial modification:

```http
PATCH /api/orders/ord-902 HTTP/1.1
Authorization: Bearer <access_token>
If-Match: "order-v8"
Content-Type: application/json

{"shippingNote":"Deliver after 18:00"}
```

Here the JSON is a **dedicated command DTO** changing only `shippingNote`, not JSON Patch (RFC 6902) or JSON Merge Patch (RFC 7396). If you declare a specialized media type, implement its exact semantics. `@PATCH` is built into modern Jakarta REST versions such as 3.1; on older APIs/runtimes lacking it, an annotation with `@HttpMethod("PATCH")` may be defined depending on provider support, and dispatch must be tested.

**DELETE** typically returns 204 with no body once deletion completes per contract, or 202 if cleanup runs in the background. Retries may return 204, 404, or 410 by design while remaining idempotent in effect. If `If-Match` is used, deletion with a stale validator must be rejected when the precondition fails; do not blindly re-trigger external side effects.

## 4. Jakarta REST Resource: An End-to-End Java Example

Example uses Jakarta REST 3.1+ for `@PATCH`, CDI, and Bean Validation. `OrderService` interfaces and DTOs are **project-authored components**, not built into the framework. The goal is to trace annotations through to HTTP status codes and responses.

```java
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;

@Path("/orders")
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class OrderResource {
    @Inject
    OrderService orders;

    @POST
    public Response create(
            @Valid CreateOrderRequest body,
            @HeaderParam("Idempotency-Key") String key,
            @Context UriInfo uriInfo,
            @Context SecurityContext security) {
        String actor = requireActor(security);
        OrderView created = orders.createAuthorized(actor, key, body);
        java.net.URI location = uriInfo.getAbsolutePathBuilder()
            .path(created.id()).build();
        return Response.created(location).entity(created).build();
    }

    @GET
    @Path("/{id}")
    public Response get(
            @PathParam("id") String id,
            @Context SecurityContext security,
            @Context Request request) {
        OrderView visible = orders.readAuthorized(
            requireActor(security), id);
        EntityTag etag = new EntityTag("order-v" + visible.version());
        Response.ResponseBuilder cached = request.evaluatePreconditions(etag);
        if (cached != null) return cached.tag(etag).build();
        return Response.ok(visible).tag(etag)
            .header("Cache-Control", "private, no-store").build();
    }

    @PUT
    @Path("/{id}")
    public Response replace(
            @PathParam("id") String id,
            @HeaderParam("If-Match") String ifMatch,
            @Valid ReplaceOrderRequest body,
            @Context SecurityContext security) {
        requireIfMatch(ifMatch);
        OrderView updated = orders.replaceIfMatch(
            requireActor(security), id, ifMatch, body);
        return Response.ok(updated)
            .tag(new EntityTag("order-v" + updated.version())).build();
    }

    @PATCH
    @Path("/{id}")
    public Response patch(
            @PathParam("id") String id,
            @HeaderParam("If-Match") String ifMatch,
            @Valid EditOrderNoteRequest body,
            @Context SecurityContext security) {
        requireIfMatch(ifMatch);
        OrderView updated = orders.updateNoteIfMatch(
            requireActor(security), id, ifMatch, body);
        return Response.noContent()
            .tag(new EntityTag("order-v" + updated.version())).build();
    }

    @DELETE
    @Path("/{id}")
    public Response delete(
            @PathParam("id") String id,
            @HeaderParam("If-Match") String ifMatch,
            @Context SecurityContext security) {
        requireIfMatch(ifMatch);
        orders.deleteIfMatch(requireActor(security), id, ifMatch);
        return Response.noContent().build();
    }

    private static String requireActor(SecurityContext context) {
        if (context == null || context.getUserPrincipal() == null) {
            throw new NotAuthorizedException("Bearer");
        }
        return context.getUserPrincipal().getName();
    }

    private static void requireIfMatch(String tag) {
        if (tag == null || tag.isBlank()) {
            throw new WebApplicationException(
                "If-Match header is required", 428);
        }
    }
}
```

**Before production, ensure:**

- The service checks **tenant and per-order permissions** from the verified identity; `requireActor` only checks for a principal and does not verify JWTs.
- `If-Match` is checked with strong ETags and **atomic CAS**; mismatched conditions return 412 rather than doing an unconditional SELECT-then-UPDATE.
- ETags reflect the representation matching role/format; weak tags do not strong-match. Parsers for tag lists/`*` must follow HTTP rules.
- POST binds the same `Idempotency-Key` to the same intent and rejects reused keys with different payloads; DELETE retries do not duplicate external side effects.
- CDI, JSON provider, Jakarta Validation, and security are configured, and runtime support for `@PATCH` is verified.

### 4.1. DTOs with Jakarta Bean Validation

```java
import jakarta.validation.constraints.*;

public record CreateOrderRequest(
    @NotBlank String sku,
    @NotNull @Positive Integer quantity
) {}

public record ReplaceOrderRequest(
    @NotBlank String sku,
    @NotNull @Positive Integer quantity,
    String shippingNote
) {}

public record EditOrderNoteRequest(
    @NotBlank String shippingNote
) {}

public record OrderView(
    String id, String sku, int quantity,
    String shippingNote, String status, long version
) {}
```

Each `public record` must be placed in **its own `.java` file** or organized according to Java rules rather than pasting four public top-level types into one file. `@Valid` marks entity parameters for validation; when Jakarta Bean Validation integration is enabled, constraint violations typically return 400 in a properly configured app. Always test the runtime's actual error mapping rather than assuming constraint failures automatically produce HTTP 400 in every environment.

## 5. @Consumes, @Produces, and Request Binding

`@Consumes(MediaType.APPLICATION_JSON)` specifies acceptable request entity formats; `@Produces(MediaType.APPLICATION_JSON)` specifies producible response representations. Both can be set on the class and overridden per method.

| Input | Typical Behavior |
|---|---|
| POST `Content-Type: text/plain` when consuming JSON only | **415 Unsupported Media Type** |
| GET `Accept: application/xml` when producing JSON only | **406 Not Acceptable** |
| Matching URI but unsupported HTTP method | **405 Method Not Allowed**, with appropriate `Allow` |
| Malformed JSON syntax or wrong types | Usually **400** in the message body provider |
| DTO violates Bean Validation | **400** per contract/validation config |

`@PathParam` binds URI variables; `@QueryParam` binds query params; `@HeaderParam` binds headers; `@Context` injects runtime context. Entity parameters (like `CreateOrderRequest`) need no Spring-style `@RequestBody`: the JSON provider reads the body according to `@Consumes`.

Enforce body size/collection limits at the gateway/container/provider: `@Valid` usually runs **after parsing**, so it does not replace DoS protection. Never construct JSON via raw string concatenation or log full bodies containing tokens/PII.

## 6. ETag, If-Match, and Atomic Updates

Two clients read ETag `"order-v7"`. Minh PUTs successfully to v8; Lan PATCHes with `If-Match: "order-v7"` and must receive **412**, without overwriting.

```mermaid
sequenceDiagram
  participant A as Client A
  participant S as Jakarta REST API
  participant B as Client B
  A->>S: GET /orders/901
  S-->>A: 200 ETag v7
  B->>S: PUT If-Match v7
  S-->>B: 200 ETag v8
  A->>S: PATCH If-Match v7
  S-->>A: 412, DB unchanged
```

Jakarta REST supports `Request.evaluatePreconditions(EntityTag)` for conditional GET; when `If-None-Match` matches, it can return **304** with no body:

```java
EntityTag tag = new EntityTag("order-v" + visible.version());
Response.ResponseBuilder rb = request.evaluatePreconditions(tag);
if (rb != null) return rb.tag(tag).build();
return Response.ok(visible).tag(tag).build();
```

Always **check authorization and select the representation for the actor/tenant first** before evaluating ETags. A `"order-vN"` token is valid only if the version reflects the representation; `If-Match` uses **strong comparison**, never treating `W/"..."` as equal to a strong tag.

For mutations, the condition check and update must be **atomic**:

```sql
UPDATE orders SET shipping_note = :note, version = version + 1
WHERE id = :id AND tenant_id = :verified_tenant_id
  AND version = :expected_version AND status = 'PENDING'
RETURNING id, version;
```

If 0 rows match: distinguish unauthorized/not found (403/404), stale `If-Match` (412), or business state conflict (409) instead of blindly returning 412 for every failure. If the API requires a precondition and the header is missing, return **428**. `@PUT`/`@PATCH` alone do not prevent lost updates.

## 7. HTTP Status Codes Reflecting Actual Outcomes

| Status | When to Use |
|---|---|
| **200/201/202/204** | Read/update succeeded; created + Location; accepted for background work; succeeded with no body |
| **304** | Conditional GET representation unchanged |
| **400** | Invalid JSON/parameters or input validation per contract |
| **401/403/404** | Unauthenticated + challenge; insufficient permissions; nonexistent or concealed |
| **405/406/415** | Wrong method; unfulfillable Accept; unsupported Content-Type |
| **409** | Conflict with current business state |
| **412/428** | Mismatched `If-Match`; missing required precondition |

Never return 200 with `"success": false` for an actual error; never send a body with 204. `401` with Bearer requires an appropriate `WWW-Authenticate` header. An API may choose `422` for syntactically valid inputs that cannot be processed; keep code, OpenAPI, and SDKs consistent.

## 8. Security: @Path Does Not Grant Permissions

A `GET /orders/{id}` route can match cleanly while still leaking another tenant's orders. Defense in depth includes: **(1)** verifying tokens/credentials at the runtime/gateway; **(2)** coarse-grained action/scope authorization; **(3)** service lookup/update scoped by verified actor + tenant/membership; **(4)** checking domain state and DB transactions; **(5)** controlling caching, logging, and error responses.

`SecurityContext` exposes the principal/roles from runtime integration; it **does not validate JWTs itself**. `@RolesAllowed` (`jakarta.annotation.security`) works only when the environment enforces security annotations and maps roles properly. Never assume a JWT scope `orders:write` automatically becomes that role. Unpredictable URI IDs never replace ownership checks.

### 8.1. ContainerRequestFilter

`ContainerRequestFilter` handles tracing and configured security/policy checks. Example request-ID guard—**not a JWT filter**:

```java
import jakarta.annotation.Priority;
import jakarta.ws.rs.Priorities;
import jakarta.ws.rs.container.*;
import jakarta.ws.rs.ext.Provider;
import java.io.IOException;

@Provider
@Priority(Priorities.AUTHENTICATION)
public class RequestIdGuard implements ContainerRequestFilter {
    @Override
    public void filter(ContainerRequestContext context) throws IOException {
        String id = context.getHeaderString("X-Request-ID");
        if (id != null && id.length() > 128) {
            context.abortWith(jakarta.ws.rs.core.Response.status(400).build());
        }
    }
}
```

`@PreMatching` runs a filter before resource matching if needed, though target handler info is not yet available there. Never hand-roll a Bearer token handler that skips signature, issuer, audience, expiry, and scope checks; use a verified security integration.

**Tenant isolation:** when actor A requests tenant B's order URI, respond with 403/404 per policy—**never** return B's body, ETag, or business state. Enforce tenant predicates in CAS/DELETE queries. Use `Cache-Control: no-store` or permission-aware caching for sensitive data, and never log raw tokens, cookies, or PII. CORS governs browsers only and does not replace server authorization.

## 9. ExceptionMapper and Problem Details

Jakarta REST uses `ExceptionMapper<T>` to map exceptions to `Response`; Spring's `@RestControllerAdvice` does not apply in a pure Jakarta REST runtime.

```java
import jakarta.ws.rs.core.*;
import jakarta.ws.rs.ext.ExceptionMapper;
import jakarta.ws.rs.ext.Provider;
import java.util.Map;

@Provider
public class OrderConflictMapper
        implements ExceptionMapper<OrderStateConflictException> {
    @Override
    public Response toResponse(OrderStateConflictException error) {
        Map<String, Object> problem = Map.of(
            "type", "https://api.example.com/problems/order-state-conflict",
            "title", "Order state conflict",
            "status", 409,
            "code", "ORDER_STATE_CONFLICT");
        return Response.status(Response.Status.CONFLICT)
            .type("application/problem+json")
            .header("Cache-Control", "no-store")
            .entity(problem)
            .build();
    }
}
```

`OrderStateConflictException` is an application-defined domain exception. The `Map` is serialized by the JSON provider, so verify a matching provider is registered. `type/title/status` are standard RFC 9457 fields, while `code` is an API-defined extension.

**Handling order:** exceptions from resource code, converters, Bean Validation, or filters may be mapped by different mappers or built-in runtime handlers. Do not catch all exceptions blindly and return 400/409: programming bugs, DB outages, and serialization failures require sanitized 5xx responses, logged with a correlation ID without exposing stack traces. For auth failures occurring before the Jakarta REST runtime (gateway/servlet/security), `ExceptionMapper` may not run; align the error contract across layers.

## 10. Comparison with Spring MVC

| Purpose | Jakarta REST | Spring MVC |
|---|---|---|
| Resource class | `@Path("/orders")` | `@RestController @RequestMapping("/orders")` |
| HTTP methods | `@GET/@POST/@PUT/@PATCH/@DELETE` | `@GetMapping/@PostMapping/@PutMapping/@PatchMapping/@DeleteMapping` |
| URI/query/header | `@PathParam/@QueryParam/@HeaderParam` | `@PathVariable/@RequestParam/@RequestHeader` |
| JSON body | Entity parameter + JSON provider | `@RequestBody` + HttpMessageConverter |
| Content negotiation | `@Consumes/@Produces` | `consumes/produces` |
| Response/error | `Response` / `ExceptionMapper` | `ResponseEntity` / `@RestControllerAdvice` |
| Auth | `SecurityContext` + runtime integration | Spring Security principal + service policy |

Spring example for GET and POST:

```java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
class SpringOrderController {
    private final SpringOrderService service;
    SpringOrderController(SpringOrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderView get(@PathVariable String id) {
        return service.readAuthorized(id);
    }

    @PostMapping
    ResponseEntity<OrderView> create(@RequestBody CreateOrderRequest body) {
        OrderView o = service.createAuthorized(body);
        return ResponseEntity.created(
            URI.create("/api/orders/" + o.id())).body(o);
    }
}
```

This code only compares **annotations** and omits principal/tenant security, DTO validation, and `Idempotency-Key`. Production code must add Spring Security + service checks. Never assume Spring MVC understands Jakarta REST resources just because both use Java annotations.

## 11. Describing the Five HTTP Methods in OpenAPI

Java annotations alone do not fully describe request/response schemas, security, errors, and retries. Condensed OpenAPI 3.1 for the same resource:

```yaml
openapi: 3.1.0
info: { title: Orders API, version: 1.0.0 }
paths:
  /api/orders:
    post:
      security: [{ bearerAuth: [] }]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/CreateOrder" }
      responses:
        "201":
          description: Created
          headers:
            Location: { schema: { type: string } }
        "409": { description: Conflict }
  /api/orders/{id}:
    parameters:
      - name: id
        in: path
        required: true
        schema: { type: string }
    get:
      responses:
        "200": { description: Order JSON, with ETag }
        "304": { description: Not modified }
    put:
      parameters:
        - $ref: "#/components/parameters/IfMatch"
      responses:
        "200": { description: Replaced }
        "412": { description: Stale validator }
    patch:
      parameters:
        - $ref: "#/components/parameters/IfMatch"
      responses:
        "204": { description: Note updated }
        "409": { description: State conflict }
        "412": { description: Stale validator }
    delete:
      parameters:
        - $ref: "#/components/parameters/IfMatch"
      responses:
        "204": { description: Deleted }
        "412": { description: Stale validator }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  parameters:
    IfMatch:
      name: If-Match
      in: header
      required: true
      schema: { type: string }
  schemas:
    CreateOrder:
      type: object
      required: [sku, quantity]
      properties:
        sku: { type: string }
        quantity: { type: integer, minimum: 1 }
```

This is an **illustrative skeleton**, not a production-ready OpenAPI document: add 401/403/404/415/428, `WWW-Authenticate`, `application/problem+json`, response bodies/schemas, PUT/PATCH `requestBody`, `If-Match` rules, `Idempotency-Key`, and per-method security. If PATCH only accepts a `shippingNote` DTO over `application/json`, document those exact semantics rather than advertising JSON Merge Patch if unsupported. Contract tests must verify the spec matches real responses.

## 12. Testing Through a Real HTTP Runtime

Calling Java methods directly in unit tests does not prove `@Path`, `@PATCH`, the JSON provider, or media type negotiation work. Use the Jersey/RESTEasy test framework or HTTP integration tests combining JUnit, REST Assured/Java `HttpClient`, and a real database.

| Group | Scenario | Must Assert |
|---|---|---|
| Mapping | GET list/detail, POST, PUT, PATCH, DELETE | Correct method/URI, status, headers, and **DB effect** |
| Negotiation | POST `text/plain`; GET `Accept` XML only; wrong method | 415/406/405 (`Allow`), no DB write |
| Validation | Malformed JSON, negative quantity | 400 per contract, no order created |
| ETag | GET `If-None-Match`; PUT/PATCH stale `If-Match` | 304 without body; 412 without DB change |
| Preconditions | Missing `If-Match` when required | 428, no write |
| Concurrency | Two PATCHes on same version | CAS allows only one, no lost update |
| Idempotency | Repeated and concurrent POST with same key/body | One order; reused key with different body blocked |
| Security | Missing token, missing scope, tenant A reading B's order | 401/403/404, no body/ETag/tenant leak |
| Errors | Domain state conflict, storage failure | 409 Problem Details; 5xx hides SQL/stack |
| Retry | Repeated DELETE, redelivered provider/event | Does not re-trigger external side effects |

### 12.1. JUnit Example with Java HttpClient

Assume the test harness starts the app on localhost and provides valid tokens/fixtures. HTTP-layer test independent of the Jakarta REST implementation:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.*;
import org.junit.jupiter.api.Test;

class OrderHttpContractTest {
    HttpClient client = HttpClient.newHttpClient();
    String base = "http://localhost:8080/api";
    String token = "TEST_TOKEN_FROM_FIXTURE";

    @Test
    void postCreatesResource() throws Exception {
        HttpRequest req = HttpRequest.newBuilder(URI.create(base + "/orders"))
            .header("Authorization", "Bearer " + token)
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", "order-test-intent-901")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"sku-42\",\"quantity\":2}"))
            .build();

        HttpResponse<String> response =
            client.send(req, HttpResponse.BodyHandlers.ofString());

        assertEquals(201, response.statusCode());
        assertTrue(response.headers().firstValue("Location").isPresent());
        assertTrue(response.body().contains("\"id\""));
        // Also verify DB: right tenant, exactly one order.
    }
}
```

The token in code is a **placeholder**, not a real bearer token. Test that security and JSON providers are properly configured; test concurrency against real transactions/databases rather than mocked repositories alone. Assert `Location`, `ETag`, `WWW-Authenticate`, cache headers, response schemas, and business side effects.

## 13. Anti-Patterns to Avoid

- Using `@POST` for reads/deletes too; using GET to trigger state mutations.
- Thinking `@Path` alone decides the HTTP method; confusing full `@PUT` with `@PATCH`.
- Advertising JSON Merge Patch media type when code accepts an arbitrary command DTO.
- Returning 200 for everything, confusing 201/202/204, or sending a body with 204.
- Sending `If-Match` while the service does SELECT-then-UPDATE without version CAS.
- Assuming idempotent PUT/DELETE means external emails/payments cannot repeat.
- Using `@RolesAllowed` without verifying runtime enforcement or tenant ownership.
- Returning 400/409 for all exceptions and leaking SQL/stack traces.
- Assuming Spring MVC understands Jakarta REST annotations without integration.
- Only unit-testing Java methods and concluding routing, security, and media types work.

## 14. Exercise: Multi-Tenant Product API

Design `/api/products` and `/api/products/{id}` for a SaaS platform. `POST` creates a product with SKU/price, returns 201 + Location, and prevents retry duplicates; `GET` reads list/detail with ETag; `PUT` replaces full data, `PATCH` updates price only, `DELETE` soft-deletes. PUT/PATCH/DELETE require `If-Match`; two clients may edit concurrently, and tenant B must never access tenant A's data.

**Requirements:** (1) implement a `@Path` class with all five HTTP annotations; (2) declare `@Consumes/@Produces`, body/path/query params, and status codes; (3) enforce tenant authorization + DB CAS; (4) add an `ExceptionMapper` for domain conflicts; (5) write an OpenAPI 3.1 description noting `@PATCH` versioning; (6) write at least 12 tests covering 201/204/304/409/412/428, validation, wrong media type, retry, concurrency, and tenant isolation.

**Hints:** POST 201, GET 200/304, PATCH/DELETE 204, stale ETag 412, missing `If-Match` 428, business conflict 409, unauthorized actor 403/404. Annotations do not automatically enforce permissions, transactions, or retries.

## 15. Checklist and References

- [ ] `@Path` at class/method level, path/query params, and sub-resources are clearly designed.
- [ ] `@GET/@POST/@PUT/@PATCH/@DELETE` follow HTTP safe/idempotent semantics.
- [ ] Verified Jakarta REST runtime/version, `@PATCH`, CDI, JSON, and Bean Validation providers.
- [ ] `@Consumes/@Produces`, bindings, and status codes 201/202/204/304/405/406/415 match the contract.
- [ ] ETag/`If-Match`, 412/428/409, CAS, and POST idempotency are handled in the service/DB.
- [ ] Authentication, resource/tenant authorization, caching, logging, and Problem Details are secure.
- [ ] OpenAPI and HTTP integration tests verify method routing, responses, and side effects.

**References:** [Jakarta RESTful Web Services](https://jakarta.ee/specifications/restful-ws/), Jakarta Validation, [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html), [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0). Consult your provider's documentation (Jersey, RESTEasy/Jakarta EE) to confirm `@PATCH`, JSON, and security support.

**Key Takeaway:** **`@Path` identifies the URI; `@GET/@POST/@PUT/@PATCH/@DELETE` identify the HTTP operation.** A trustworthy API also needs media types, status/headers, tenant security, conditional requests, transactions, and testing over a real HTTP runtime; annotations alone do not supply those guarantees.
