# @PathParam, @QueryParam, @HeaderParam, and @BeanParam

> **Chapter:** Jakarta REST  
> **Module:** `INTEGRATION_API_REST` — learn REST API design around resources, URIs, HTTP methods, and status codes with clear data contracts; practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.

Consider a request:

```http
GET /api/orders/42?include=items&include=history HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Accept: application/json
X-Correlation-Id: req-7af2
```

The server needs to read **ID 42** from the path, the **include** values from the query, and **X-Correlation-Id** from the header; at the same time, it must never trust self-asserted headers to establish identity. In Jakarta REST (Jakarta RESTful Web Services, also known as JAX-RS), those three needs are declared with `@PathParam`, `@QueryParam`, and `@HeaderParam`. When an operation takes many filters, pagination parameters, and headers, `@BeanParam` groups inputs from different sources into one object to avoid overly long method signatures.

This lesson uses Jakarta REST 3.x and an orders API to explain input sources, conversion, HTTP semantics, and security; it concludes by comparing Spring MVC/Jersey, OpenAPI 3.1, and runtime testing.

## Learning Objectives

After this lesson, you will be able to:

1. Determine when to use `@PathParam`, `@QueryParam`, `@HeaderParam`, or `@BeanParam`, without confusing them with a JSON request body.
2. Declare clear URI templates, query filters/pagination, and business headers, including types, default values, and missing-value behavior.
3. Explain Jakarta REST parameter injection/conversion, repeated parameters, error codes for invalid URIs/queries, and encoding effects.
4. Use `@BeanParam` to group related inputs alongside Jakarta Bean Validation without conflating it with service/domain validation.
5. Ensure authentication, resource-level authorization, injection resistance, and correctness of conditional/idempotency headers.
6. Map the contract to Spring MVC equivalents and OpenAPI 3.1; practice real HTTP testing.
7. Avoid common pitfalls when migrating from `javax.ws.rs` to `jakarta.ws.rs` or mixing Jakarta REST with Spring MVC.

## 1. Three HTTP Sources and @BeanParam

```mermaid
flowchart LR
    A["GET /orders/42?include=items&include=history"] --> B["@PathParam: 42"]
    A --> C["@QueryParam: items,history"]
    D["X-Correlation-Id: req-7af2"] --> E["@HeaderParam"]
    B --> F["Resource method"]
    C --> F
    E --> F
    G["@BeanParam"] -. "Groups injection points" .-> F
    F --> H["Service + authorization"]
```

| Annotation | Source | Example |
| --- | --- | --- |
| `@PathParam("orderId")` | URI template of `@Path` | `/orders/42` |
| `@QueryParam("include")` | Query string | `?include=items&include=history` |
| `@HeaderParam("X-Correlation-Id")` | Request header | `X-Correlation-Id: req-7af2` |
| `@BeanParam` | Aggregation of injection points into a bean | `OrderSearchParams` |

These annotations belong to `jakarta.ws.rs`. `@BeanParam` **does not parse a JSON body**: POST typically receives JSON via a separate entity parameter with `@Consumes("application/json")`.

## 2. @PathParam: URI Templates and Resource Identity

```java
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;

@Path("/orders")
@Produces(MediaType.APPLICATION_JSON)
public class OrderResource {
    @GET
    @Path("/{orderId}")
    public Response get(@PathParam("orderId") long orderId) {
        // Service checks ownership/tenant permissions before returning the order.
        return Response.ok().build();
    }
}
```

`GET /orders/42` injects `42`. The name `orderId` **must match** `{orderId}` in the template. With `/customers/{customerId}/orders/{orderId}`, both IDs can be injected, but **client-supplied IDs do not prove** they belong to the same customer or that the caller has access. The service must still check principal/tenant.

You can use `@Path("/{orderId:[0-9]+}")` to restrict the route to digits; a non-matching `/orders/abc` typically returns **404**. Conversion failures after a match still depend on the runtime/mapper. Regex does not replace overflow checks or ID domain rules.

Path values may be percent-decoded; `@Encoded` affects decoding. Encoded slashes `%2F` and path normalization depend on the proxy/container. Prefer URL-safe IDs (numbers, UUIDs), and never double-decode or concatenate untrusted path params into filesystem paths.

## 3. @QueryParam: Filtering and Pagination

```java
@GET
@Path("/orders")
public Response list(
    @QueryParam("page") @DefaultValue("1") int page,
    @QueryParam("size") @DefaultValue("20") int size,
    @QueryParam("status") java.util.List<String> statuses) {
    // Validate page>=1, 1<=size<=100, status allowlist.
    return Response.ok().build();
}
```

```http
GET /orders?page=2&size=20&status=NEW&status=PAID HTTP/1.1
Accept: application/json
```

`List<String>` receives **repeated** query parameters. Do not assume `status=NEW,PAID` automatically splits into two values: the contract must document serialization and tests must verify it.

| Request | Meaning |
| --- | --- |
| `/orders` | Use `@DefaultValue` or require `page`? |
| `?page=` | Empty value; needs policy/testing. |
| `?page=abc` | Cannot be converted, usually 400. |
| `?page=0` | Convertible, but invalid by domain bounds. |

`@QueryParam` **has no `required=true`**. If required, use `Integer`/`@NotNull` with matching Bean Validation integration, or a boundary check. `@DefaultValue("1")` does not replace `@Min(1)`. `sort/status` must go through an allowlist and parameterized queries; cap page size and filter count to prevent expensive queries.

## 4. @HeaderParam: Metadata, Preconditions, and Permissions

```java
@POST
@Path("/orders")
@Consumes(MediaType.APPLICATION_JSON)
public Response create(@HeaderParam("Idempotency-Key") String key,
                       CreateOrderRequest body) {
    // Body is the entity parameter; service deduplicates by principal+key.
    return Response.status(Response.Status.CREATED).build();
}
```

HTTP header names are **case-insensitive**. `@HeaderParam` reads data; it **does not automatically require** the header to be present. Missing/blank `Idempotency-Key` must be validated per contract; real deduplication requires scoping by principal/tenant, comparing payload fingerprints, persisting receipts, and handling concurrent POSTs atomically.

**`Authorization` is not a self-authenticating string header.** Runtime security must verify the token, after which `@Context SecurityContext` supplies the principal:

```java
@GET
@Path("/{orderId}")
public Response secureGet(@PathParam("orderId") long id,
                          @Context SecurityContext security) {
    if (security.getUserPrincipal() == null) {
        throw new NotAuthorizedException("Bearer");
    }
    // service.getVisible(security.getUserPrincipal().getName(), id)
    return Response.ok().build();
}
```

A role check does not replace per-order ACLs. `@Context HttpHeaders` is suitable when multiple headers need to be read.

### If-Match and ETag

```http
PUT /orders/42 HTTP/1.1
If-Match: "order-42-v3"
Content-Type: application/json

{"note":"Deliver during business hours"}
```

`@HeaderParam("If-Match") String tag` **only receives the header**. Evaluate preconditions with `@Context Request`/`EntityTag`/`evaluatePreconditions` where appropriate, then update the version via DB CAS/transaction to avoid lost updates. Missing mandatory preconditions may return **428**; stale ETags return **412**. Never trust unverified `X-Forwarded-*`/`Host` headers from clients rather than a trusted gateway.

## 5. @BeanParam: Grouping Multiple Sources into a Bean

When a parameter list grows long:

```java
public Response list(
    @QueryParam("page") int page,
    @QueryParam("size") int size,
    @QueryParam("status") List<String> statuses,
    @HeaderParam("X-Correlation-Id") String correlationId,
    @HeaderParam("X-Client-Version") String version) { ... }
```

the resource method becomes hard to read and reuse. `@BeanParam` lets you group injection points into a single object:

```java
import jakarta.ws.rs.*;
import jakarta.validation.constraints.*;
import java.util.List;

public class OrderSearchParams {

    @QueryParam("page")
    @DefaultValue("1")
    @Min(1)
    public int page;

    @QueryParam("size")
    @DefaultValue("20")
    @Min(1) @Max(100)
    public int size;

    @QueryParam("status")
    public List<String> statuses;

    @HeaderParam("X-Correlation-Id")
    public String correlationId;
}
```

Used in a resource:

```java
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;

@Path("/orders")
@Produces(MediaType.APPLICATION_JSON)
public class OrdersResource {

    @GET
    public Response list(@Valid @BeanParam OrderSearchParams params,
                         @Context SecurityContext security) {

        String caller = requireCaller(security);
        // Service must enforce ACL/filtering for the user.
        // statuses must also pass an allowlist check.
        return Response.ok().build();
    }

    private static String requireCaller(SecurityContext security) {
        if (security == null || security.getUserPrincipal() == null) {
            throw new NotAuthorizedException("Bearer");
        }
        return security.getUserPrincipal().getName();
    }
}
```

**Mechanism:** the Jakarta REST runtime instantiates or injects the bean, inspects annotated fields/setters, and injects values from the **current request**. `@BeanParam` can be used on method parameters and spec-permitted injection points; bean scope/lifecycle, instantiation, and constructor injection support depend on the runtime/CDI. Do not assume an immutable Java `record` can be injected like a regular mutable bean.

### What @BeanParam CANNOT Do

- **It does not read a JSON body** in place of an entity parameter. `@BeanParam OrderSearchParams` only aggregates declared injection points (query/header/path/...), not a JSON converter.
- **It does not validate bounds automatically** just because the bean has `@Min`. You need Bean Validation integration, an appropriate cascade trigger like `@Valid`, and testing on the real runtime.
- **It does not authenticate the client** just because it has `correlationId` or `clientVersion` fields. Use such headers only for their stated purpose.
- **It does not guarantee immutability/thread-safety** if stored in a singleton/resource field and reused across requests. Never keep request-specific beans in shared mutable state.

### When BeanParam Also Includes @PathParam

A bean can combine a path ID with query/header options:

```java
public class OrderReadParams {
    @PathParam("orderId")
    public long orderId;

    @QueryParam("include")
    public List<String> includes;

    @HeaderParam("If-None-Match")
    public String ifNoneMatch;
}

@GET
@Path("/{orderId}")
public Response getOrder(@BeanParam OrderReadParams p) {
    // p.orderId / p.includes / p.ifNoneMatch
    return Response.ok().build();
}
```

The bean must match the **resource method/path** where it is used. Do not reuse a bean containing `@PathParam("orderId")` on an endpoint without an `orderId` variable and expect the framework to guess what to do. Split `OrderSearchParams` and `OrderReadParams` when actual inputs differ.

## 6. Parameter Conversion and Conversion Errors

Jakarta REST supports many common types; `ParamConverterProvider` extends support to custom domain types. Never assume enums/`Instant` convert identically across all runtimes. You can accept `String sinceText` and parse it explicitly under your control.

| Input | Distinction to Keep in Mind |
| --- | --- |
| `/orders/abc` with numeric regex | Non-match typically 404; conversion depends on mapper/runtime. |
| `?page=abc` | Query conversion failure, usually 400. |
| `?page=-1` | Conversion succeeds, constraint violated. |
| `?status=UNKNOWN` | Enum conversion or allowlist error. |
| Missing required header | `String` may be null; validate explicitly. |
| `?include=items&include=history` | Collection must receive both elements. |

Jakarta REST/Jersey have their own exception mapping; **do not use Spring MVC exception classes** to standardize errors here. Register appropriate `ExceptionMapper<T>` providers for your runtime.

## 7. Bean Validation and the HTTP Error Contract

`@BeanParam` groups injection points; constraints like `@Min`/`@Max` **only execute** when Jakarta Bean Validation is integrated and triggered at the right boundary:

```java
public class PagingParams {
    @QueryParam("page") @DefaultValue("1") @Min(1)
    public int page;
    @QueryParam("size") @DefaultValue("20") @Min(1) @Max(100)
    public int size;
}

@GET
public Response list(@Valid @BeanParam PagingParams params) { /* ... */ }
```

Test `page=0`, `size=101`, and `page=abc`. Conversion can fail **before** validation; a security filter can return 401 earlier than both. Never assert a single exception/status unconditionally across all runtimes without verification.

| Scenario | Appropriate HTTP Status |
| --- | --- |
| Wrong query/header type or out of range | **400** per common contract |
| Unmatched path | **404** |
| Malformed JSON body | **400**, from entity reader, not BeanParam |
| Wrong `Content-Type` / unsatisfiable `Accept` | **415 / 406** |
| Missing permissions | **401/403**, or 404 to hide resource |
| Stale `If-Match` or missing required precondition | **412 / 428** |
| Business state conflict | **409** |

Problem Details (RFC 9457) for an invalid query may return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/invalid-query",
 "title":"Invalid query parameter","status":400,
 "code":"INVALID_QUERY_PARAMETER",
 "errors":[{"in":"query","name":"size","code":"OUT_OF_RANGE"}]}
```

`code`/`errors` are extension fields and must never expose raw input, tokens, or PII. An `ExceptionMapper` should only handle known errors:

```java
import jakarta.ws.rs.core.*;
import jakarta.ws.rs.ext.*;
import java.util.Map;

final class InvalidPageException extends RuntimeException {}

@Provider
public class InvalidPageMapper
        implements ExceptionMapper<InvalidPageException> {
    @Override
    public Response toResponse(InvalidPageException ex) {
        return Response.status(400)
            .type("application/problem+json")
            .header("Cache-Control", "no-store")
            .entity(Map.of(
                "type","https://api.example.test/problems/invalid-query",
                "title","Invalid query parameter",
                "status",400,"code","INVALID_QUERY_PARAMETER"))
            .build();
    }
}
```

A JSON provider is needed to serialize `Map`. This mapper does not automatically handle all Jersey/RESTEasy conversion exceptions; test and register runtime-specific mappers as needed. Never attach `ExceptionMapper<Throwable>` to turn all failures into 400.

## 8. HTTP Semantics: Put Each Input in the Right Place

| Purpose | Location |
| --- | --- |
| Resource identification | **Path:** `/orders/{orderId}` |
| Filter, sort, pagination | **Query:** `?status=PAID&page=2` |
| Retry token, precondition | **Header:** `Idempotency-Key`, `If-Match` |
| Resource creation/update payload | **Entity body:** POST/PUT/PATCH JSON |
| Multiple injection points | **Bean:** `@BeanParam` |

Queries are part of the URI/cache key; never pass bearer tokens or idempotency keys in the query because URLs leak into logs and browser history. User-specific data needs an appropriate cache policy; content negotiation may require `Vary: Accept`. OpenAPI documents `Authorization` via security schemes, `Content-Type` via `requestBody` media types, and `Accept` via response media types.

## 9. OpenAPI 3.1: @BeanParam Is Only Internal Code Organization

OpenAPI has no "bean" parameter kind. When documenting `@BeanParam OrderSearchParams`, **expand** the bean's fields into individual parameters with their proper `in` location.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.example.test
security:
  - bearerAuth: []

paths:
  /orders:
    get:
      operationId: listOrders
      summary: List orders visible to caller
      parameters:
        - name: page
          in: query
          required: false
          schema: { type: integer, minimum: 1, default: 1 }
        - name: size
          in: query
          required: false
          schema: { type: integer, minimum: 1, maximum: 100, default: 20 }
        - name: status
          in: query
          required: false
          style: form
          explode: true
          schema:
            type: array
            items: { type: string, enum: [NEW, PAID, CANCELLED] }
        - name: X-Correlation-Id
          in: header
          required: false
          schema: { type: string, maxLength: 128 }
      responses:
        '200':
          description: Visible order page
          content:
            application/json:
              schema: { $ref: '#/components/schemas/OrderPage' }
        '400':
          description: Invalid filter, page or size
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '401': { description: Authentication required }
        '403': { description: Forbidden }

  /orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: integer, format: int64, minimum: 1 }
        - name: include
          in: query
          style: form
          explode: true
          schema:
            type: array
            items: { type: string, enum: [items, history] }
      responses:
        '200':
          description: Visible order
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '401': { description: Authentication required }
        '404': { description: Not found or not disclosed }

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id: { type: integer, format: int64 }
        status: { type: string }
    OrderPage:
      type: object
      required: [items]
      properties:
        items:
          type: array
          items: { $ref: '#/components/schemas/Order' }
    ApiProblem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        code: { type: string }
```

**Important mappings:**

- `@PathParam("orderId")` ↔ `in: path, required: true`. Every path template variable must have a matching parameter.
- `@QueryParam("status") List<String>` ↔ `in: query, style: form, explode: true` when the server accepts repeated params; test serialization.
- `@HeaderParam("X-Correlation-Id")` ↔ `in: header`; do not document Bearer tokens as business header parameters.
- `@DefaultValue("1")` ↔ `schema.default: 1`; the runtime still must enforce it properly.
- `@BeanParam` never appears in the wire protocol and must not hide required inputs in documentation.

Nothing in YAML enforces behavior on a running Jakarta REST app; it is a **contract to test against**, not an automatic authorizer or validator.

## 10. Spring MVC Comparison and Jersey Integration

| Task | Jakarta REST | Spring MVC |
| --- | --- | --- |
| Routes/methods | `@Path`, `@GET`, `@POST` | `@RequestMapping`, `@GetMapping`, `@PostMapping` |
| Path/query/header | `@PathParam` / `@QueryParam` / `@HeaderParam` | `@PathVariable` / `@RequestParam` / `@RequestHeader` |
| Group inputs | `@BeanParam` | `@ModelAttribute` / appropriate DTO binding |
| Defaults | `@DefaultValue("1")` | `@RequestParam(defaultValue="1")` |
| JSON body | Entity parameter + `@Consumes` | `@RequestBody` + `consumes` |
| Errors | `ExceptionMapper<T>` | `@RestControllerAdvice` |
| Security | `@Context SecurityContext` | Spring Security principal/context |

An equivalent Spring MVC controller:

```java
@RestController
@RequestMapping("/orders")
class SpringOrdersController {
    @GetMapping("/{orderId}")
    ResponseEntity<?> get(
            @PathVariable long orderId,
            @RequestParam(required=false) List<String> include,
            @RequestHeader(value="X-Correlation-Id",required=false)
                String correlationId,
            java.security.Principal user) {
        // service.getVisible(user, orderId)
        return ResponseEntity.ok().build();
    }
}
```

**Do not mix dispatchers:** `@GetMapping` does not create a Jakarta REST resource, and `@Path` is not automatically recognized by Spring MVC. With Spring Boot, install the Jersey runtime via a supported dependency (for example `spring-boot-starter-jersey`) and register resources:

```java
import org.glassfish.jersey.server.ResourceConfig;
import org.springframework.context.annotation.Configuration;

@Configuration
class JerseyConfig extends ResourceConfig {
    JerseyConfig() {
        register(OrdersResource.class);
        register(InvalidPageMapper.class);
    }
}
```

Configure the JSON provider, service injection, validation, auth filters, and servlet path. Avoid registering duplicate URIs across Jersey and Spring MVC; mapping/conversion errors across the two frameworks do not share exception classes.

## 11. Security: Every Input Can Be Spoofed

| Risk | Protection |
| --- | --- |
| IDOR/cross-tenant via `@PathParam` | Query/service ACL scoped by principal/tenant. |
| SQL injection via `sort/filter` | Field allowlists, parameter binding. |
| Forged `X-User-Id`/`X-Tenant-Id` header | Derive identity from auth context/trusted proxy. |
| `Idempotency-Key` replay | Scope to principal/payload, TTL, unique constraint/transaction. |
| Cache leaking private `GET` | `Cache-Control: private/no-store` as appropriate. |
| Encoded path traversal | URL-safe IDs; canonicalize, never double-decode. |
| Huge queries or unbounded repeats | Cap page size, repeated params, timeouts/rate limits. |
| Logs leaking secrets | Redact authorization, idempotency key, PII. |

`@BeanParam` groups untrusted data and **grants no extra permissions**. `401` needs an appropriate challenge; `403/404` reflects the non-disclosure policy. Never turn access-control failures into `400 INVALID_QUERY`.

## 12. Real HTTP Testing with Jakarta REST

Unit tests invoking `resource.getOrder(42)` **bypass injection**, routing, conversion, and security filters. To prove annotations work, call through the Jakarta REST runtime. Use Jersey Test Framework (`JerseyTest`), REST Assured, or integration tests running the real application with the chosen runtime.

### Minimum Test Suite

| ID | Request | Outcome to Verify |
| --- | --- | --- |
| T01 | `GET /orders/42` | `@PathParam` receives 42, service checks permissions. |
| T02 | `GET /orders/abc` with numeric route | Route mismatch or conversion error per contract, never 500. |
| T03 | `GET /orders?page=2&size=20` | Defaults do not interfere; page/size accurate. |
| T04 | `GET /orders` | `@DefaultValue` supplies page=1, size=20. |
| T05 | `GET /orders?status=NEW&status=PAID` | List holds both values in published order/semantics. |
| T06 | `GET /orders?page=banana` | 4xx with query error code, service does not run. |
| T07 | `GET /orders?page=0&size=101` | Validation/contract rejects; DB not queried with invalid size. |
| T08 | `POST` without `Idempotency-Key` | 400 per policy if header required, no order created. |
| T09 | `POST` same key+payload twice | Single logical order; concurrency/idempotency enforced. |
| T10 | `GET /orders/42` with `X-Correlation-Id` | Bean/header receives value; never used as user identity. |
| T11 | Tenant B user reads A's order | 403/404 per policy, no data leaked. |
| T12 | Missing/invalid token | 401 and challenge, never misclassified as query error. |
| T13 | `GET ?include=items&include=history` via BeanParam | Both includes injected, allowlist filtered. |
| T14 | Stale `If-Match` header on PUT | 412, newer data not overwritten. |
| T15 | `Content-Type: text/plain` on JSON-only POST | 415; body not deserialized as JSON entity. |
| T16 | OpenAPI examples/contract | Matches `in: path/query/header`, defaults, and actual media types. |

### Test Example on Jakarta REST Client

This is a **test sketch** using the Jakarta REST client; `target` is a `WebTarget` configured to point to the test app, and `service` is a test double capturing inputs:

```java
import jakarta.ws.rs.client.WebTarget;
import jakarta.ws.rs.core.Response;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void repeatedQueryParamIsReceivedAsCollection() {
    try (Response res = target.path("orders")
            .queryParam("status", "NEW", "PAID")
            .queryParam("page", 2)
            .request("application/json")
            .get()) {

        assertThat(res.getStatus()).isEqualTo(200);
    }
    // Verify test service received list [NEW, PAID];
    // status 200 alone does not prove BeanParam worked.
}
```

When the test client passes Java variables into a URI builder, verify the actual URI in test logs or request captures; the code above illustrates the technique. `JerseyTest` can construct a `ResourceConfig` with resources, JSON providers, mappers, and fake services; include an appropriate authentication test filter rather than disabling all security and claiming coverage is complete.

### Testing @BeanParam Explicitly

A good test does not merely assert 200, it inspects the object passed to the service:

```text
Given: GET /orders?page=3&size=10&status=NEW&status=PAID
       X-Correlation-Id: req-7af2
When:  Jakarta REST injects @BeanParam OrderSearchParams
Then:  page == 3, size == 10,
       statuses == ["NEW","PAID"],
       correlationId == "req-7af2"
       service queries only orders belonging to the authenticated principal
```

Separate unit tests for allowlist/validation logic from integration tests for binding so you know whether failures come from framework injection or business rules. When upgrading Jersey/RESTEasy/Boot, run regression tests for converters, defaults, encoded paths, header casing, and invalid-parameter statuses.

## 13. Practice Assignment: Pickup Scheduling API

A logistics system publishes:

- `GET /api/pickups/{pickupId}`: reads a pickup schedule, accepting `expand=address` or `expand=events`.
- `GET /api/pickups`: filters by `status` (repeated multiple values), `page` default 1, `size` default 20 and max 50.
- `POST /api/pickups`: accepts JSON `CreatePickupRequest` and `Idempotency-Key` header, returns `201 Created` and `Location`.
- `PUT /api/pickups/{pickupId}`: conditional update with `If-Match`; header is required, must not overwrite if stale.
- Only users belonging to the matching tenant may view/edit a pickup.

### Tasks

1. Write a Jakarta REST resource using `@Path`, `@GET`, `@POST`, `@PUT`, `@PathParam`, `@QueryParam`, `@HeaderParam`, and `@BeanParam` for the collection.
2. Design `PickupSearchParams` with `@DefaultValue` and Jakarta Bean Validation for `page/size`; test null/empty/invalid inputs.
3. Separate the POST JSON entity parameter from `@BeanParam` fields; do not use BeanParam to "read" the request body.
4. Write OpenAPI 3.1 declaring accurate `parameters.in`, `required`, query array `form/explode`, media types, and responses.
5. Handle missing `Idempotency-Key`, stale `If-Match`, and missing/invalid tokens with distinct status codes; do not rely on annotations alone for idempotency or optimistic locking.
6. Write at least eight integration tests: path ID, default page, repeated status, out-of-range size, missing key, stale ETag, cross-tenant access, POST wrong media type.
7. Write a mapping table to Spring MVC equivalents in case the team considers switching frameworks, noting at least three differences in lifecycle, validation, or error mapping.

### Verification Hints

```http
GET /api/pickups?page=2&size=10&status=READY&status=ASSIGNED HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
```

```http
PUT /api/pickups/91 HTTP/1.1
Authorization: Bearer <token>
If-Match: "pickup-91-v4"
Content-Type: application/json

{"note":"Pick up before 17:00"}
```

Solutions must clarify: `pickupId` is a path parameter; `page/size/status` are query params; `If-Match` and `Idempotency-Key` are headers; POST/PUT JSON is the body/entity. `@BeanParam` groups inputs without changing their source. Security takes the principal from context, checks tenant in the service, and uses DB version/CAS to enforce preconditions and prevent lost updates.

## 14. Common Mistakes and Checklist

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `@PathParam("id")` when template is `{orderId}` | Fails to inject expected ID | Match template name. |
| Reading `?page` with `@PathParam` | Reads wrong source, usually empty | `@QueryParam("page")`. |
| Assuming `@QueryParam List` splits on commas | Client and server misparse filters | Publish/test exploded repeated values. |
| Trusting `@HeaderParam("Authorization")` as authentication | Token spoofing or permission bypass | Security filter/context, ACLs. |
| Thinking `@BeanParam` parses JSON | Request body not read properly | Entity parameter + `@Consumes`. |
| Using `@DefaultValue` and assuming validation | `page=-1` slips through | `@Min`/boundary validation and tests. |
| Sharing a `@BeanParam` on an endpoint without the path variable | Ambiguous injection/wrong defaults | Split beans per resource operation. |
| Storing a request bean in a singleton mutable field | State leaks across requests | Method-scoped input, no shared mutable state. |
| Not testing encoded paths/headers | Different 404/400 across proxies/runtimes | Run HTTP tests through the gateway. |
| Ad-hoc mixing of `@GetMapping` with Jakarta `@Path` | Handlers unregistered or route collisions | Pick runtime, register explicitly, test. |
| Mapping all exceptions to 400 | Masks 401/403/409/5xx | Typed exception mappers, proper semantics. |

**Checklist:**

- [ ] URI template and `@PathParam` names match; path IDs are checked for permissions.
- [ ] Query filters/defaults/ranges and collection serialization are accurately published.
- [ ] Business headers are validated; bearer auth and ACLs run independently.
- [ ] `@BeanParam` groups inputs per endpoint without replacing the body.
- [ ] Conversion/validation errors return safe HTTP status/Problem Details.
- [ ] OpenAPI accurately describes every `in`, default, and security scheme.
- [ ] Tested through the real Jakarta REST runtime, including negative/security cases.

**Conclusion:** `@PathParam` selects **variables from the resource URI**, `@QueryParam` reads **URI filters/parameters**, `@HeaderParam` reads **HTTP metadata**, and `@BeanParam` **groups injection points** into a maintainable structure. These annotations only bind from the right source; a trustworthy REST API also needs validation, principal-based authorization, concurrency control, and contract testing on the actual Jakarta REST runtime.
