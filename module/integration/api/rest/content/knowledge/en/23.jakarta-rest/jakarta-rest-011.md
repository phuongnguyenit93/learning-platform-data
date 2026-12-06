# Comparing the Same HTTP Contract on Spring MVC and Jakarta REST

## 1. Goal: Two Frameworks, One Client-Facing Interface

A REST client only needs to know **URI, method, status, headers, media types, JSON, and security**—never whether the server is built with **Spring MVC** or **Jakarta REST (JAX-RS)**. Switching implementations while breaking promises made to clients breaks the HTTP contract.

In the **INTEGRATION_API_REST** module, the same order-creation and order-reading contract is implemented with:

- **Spring MVC:** controllers using `@RestController`, `@GetMapping`, `@PostMapping`, `@RequestBody`, and `ResponseEntity`; the framework handles binding, message conversion, and exception advice.
- **Jakarta REST:** resources using `@Path`, `@GET`, `@POST`, `@Consumes`, `@Produces`, and `jakarta.ws.rs.core.Response`; the runtime may be Jersey, RESTEasy, CXF, or another compatible implementation.

They differ in annotations, bootstrap, security/validation wiring, and error mapping—**not in the meaning of GET, POST, 201, or 404**.

> Goal: establish a single OpenAPI/HTTP source of truth, translate each requirement into both implementations, distinguish parts governed by the Jakarta REST standard from runtime-dependent pieces, and verify with one shared contract test suite covering permissions and retries.

## 2. Lock Down the HTTP Contract Before Picking a Framework

Suppose OmniOrder supports reading and creating tenant-scoped orders; the endpoints below are **conventions of the sample API**, not mandatory rules for every project.

| Scenario | HTTP Request | Contracted HTTP Response |
|---|---|---|
| Read authorized order | `GET /api/orders/{id}` | 200 JSON |
| Order nonexistent or intentionally hidden | `GET /api/orders/{id}` | 404 Problem Details |
| Fetch order page | `GET /api/orders?limit=20&cursor=...` | 200 JSON, `nextCursor` |
| Create an order | `POST /api/orders`, JSON and `Idempotency-Key` | 201 Created, `Location`, JSON |
| Invalid input | POST malformed or validation-failing JSON | 400 Problem Details |
| Unauthenticated or invalid token | Endpoint requiring bearer auth | 401; appropriate challenge |
| Insufficient scope/permissions | Protected endpoint | 403 or concealment 404 per policy |
| Key reused with different payload | Duplicate POST `Idempotency-Key` | 409 Problem Details |
| Temporarily unavailable | Database/downstream outage | 5xx; never disguised as 404 |

**GET must be safe**; POST with side effects needs idempotency; private GETs need ACLs. A 200 status does not prove permissions were checked.

### 2.1. Create-Order HTTP Flow Shared by Both Servers

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: intent-741

{
  "customerId": "cus-17",
  "items": [{"sku": "BOOK-01", "quantity": 2}]
}
~~~

When the request is valid and the order commits:

~~~http
HTTP/1.1 201 Created
Location: /api/orders/ord-741
Content-Type: application/json
Cache-Control: no-store

{"id":"ord-741","status":"PENDING_PAYMENT","totalAmount":350000}
~~~

Retrying with the **same tenant/operation/key/payload** after a lost response must return the saved outcome **without creating a second order**; reusing the key with a different payload returns 409.

### 2.2. GET and Structured Errors

~~~http
GET /api/orders/ord-missing HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "No accessible order was found",
  "code": "ORDER_NOT_FOUND"
}
~~~

**RFC 9457:** `type/title/status/detail/instance` are standard members; `code` is an extension. Never leak SQL, stack traces, other tenants' data, or JWTs in `detail`.

### 2.3. Invariants to Preserve Across Platforms

At minimum, preserve: **paths and methods; required headers/parameters; request/response JSON; HTTP status codes; Location/Content-Type/Cache-Control; Problem Details errors; authentication/authorization; paging order; idempotency and ETags if published**. Claiming "both endpoints return the same object" is insufficient to prove an identical HTTP contract.

## 3. Mapping Table: Spring MVC ↔ Jakarta REST

| Purpose | Spring MVC | Jakarta REST |
|---|---|---|
| Mark endpoint/resource | `@RestController` | `@Path` on resource class |
| Path/method | `@GetMapping`, `@PostMapping` | `@GET`, `@POST` + `@Path` |
| Input/output media types | `consumes`/`produces` | `@Consumes`/`@Produces` |
| Path variable | `@PathVariable` | `@PathParam` |
| Query parameter | `@RequestParam` | `@QueryParam`, `@DefaultValue` |
| Header | `@RequestHeader` | `@HeaderParam` |
| JSON body | `@RequestBody DTO` | DTO entity parameter, no `@RequestBody` |
| Trigger Bean Validation | `@Valid` / `@Validated` by context | `@Valid` with Jakarta Validation runtime integration |
| Status/headers/body | `ResponseEntity` / `ResponseStatusException` | `jakarta.ws.rs.core.Response` / `WebApplicationException` |
| Path/URI context | Servlet/web request | `@Context UriInfo`, `Request`, `HttpHeaders` |
| Exception handling | `@RestControllerAdvice`, `@ExceptionHandler` | `@Provider ExceptionMapper<T>` |
| Request filtering | Servlet `Filter`, `HandlerInterceptor` | `ContainerRequestFilter` / response filter |
| Common security | Spring Security `FilterChain` | Container/Jakarta Security, separate JWT integration |
| Runtime-near tests | `MockMvc` | `JerseyTest`/RESTEasy integration or HTTP client |

**Namespaces:** Jakarta REST uses **jakarta.ws.rs**, Servlet uses **jakarta.servlet**, and Validation uses **jakarta.validation**. Spring MVC also uses Jakarta Validation without thereby becoming JAX-RS.

### 3.1. Environment Initialization Differs

With Spring Boot MVC, `spring-boot-starter-web` configures `DispatcherServlet`, message converters, and the servlet container. Because Jakarta REST **is a specification**, the application needs an **implementation** integrated with a Jakarta EE container or servlet runtime. Bootstrap example for Jakarta REST:

~~~java
import jakarta.ws.rs.ApplicationPath;
import jakarta.ws.rs.core.Application;

@ApplicationPath("/api")
public class RestApplication extends Application {}
~~~

`@ApplicationPath("/api")` plus `@Path("/orders")` produces **/api/orders**, not `/api/api/orders`. Package scanning, JSON provider, validation, and security depend on the runtime.

Run **two separate applications** sharing OpenAPI and tests; avoid registering two controllers on overlapping routes.

## 4. Shared Core: DTOs, Business Logic, and Access Scope

Keep **DTOs and business rules** independent of the web framework.

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record OrderItemInput(
        @NotBlank String sku,
        @NotNull @Min(1) Integer quantity) {}

public record CreateOrderRequest(
        @NotBlank String customerId,
        @NotEmpty List<@Valid OrderItemInput> items) {}

public record OrderView(
        String id, String status, long totalAmount) {}

public record Caller(String subject, String tenant) {}

public interface OrdersUseCase {
    OrderView create(
        Caller caller, String key, CreateOrderRequest request);
    OrderView findVisible(Caller caller, String orderId);
}

class OrderMissing extends RuntimeException {}
class OrderKeyConflict extends RuntimeException {}
~~~

In real Java, **each public top-level type belongs in its own file**. Never use a JPA entity as a request body to prevent **mass assignment** of price, owner, tenant, or status.

**`OrdersUseCase` is the architectural seam**, backed by concrete implementation, transactions, persistence, and exceptions. Suggested contract:

- **findVisible** queries only within the verified tenant/owner scope; if missing, throw **OrderMissing** (domain exception) instead of returning another tenant's data.
- **create** validates customer/sku, pricing rules, state validity, and `Idempotency-Key` **in durable storage**, recording the order and idempotency outcome atomically where appropriate.
- **Caller** must be constructed from each framework's **verified principal/token**, never from JSON or arbitrary client headers.
- **DTO constraints** catch `quantity=0` and blank `customerId`; they do not verify that the customer belongs to the tenant, prices are valid, or the key is unused.

For the same caller and request, both implementations must emit the **same status, headers, and JSON**.

## 5. Implementation A — Spring MVC

Spring Boot MVC can use `@RestController` and `ResponseEntity` to keep status and headers explicit. Skeleton example wired to `OrdersUseCase` from the previous section:

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

interface SpringCallerResolver {
    // Only build Caller from verified Authentication.
    Caller resolve(Authentication auth);
}

@RestController
@RequestMapping("/api/orders")
class OrdersMvcController {
    private final OrdersUseCase orders;
    private final SpringCallerResolver callers;

    OrdersMvcController(
            OrdersUseCase orders, SpringCallerResolver callers) {
        this.orders = orders;
        this.callers = callers;
    }

    @PostMapping(consumes = "application/json",
                 produces = "application/json")
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest input,
            @RequestHeader("Idempotency-Key") String key,
            Authentication auth) {

        Caller caller = callers.resolve(auth);
        OrderView order = orders.create(caller, key, input);

        return ResponseEntity
            .created(URI.create("/api/orders/" + order.id()))
            .cacheControl(CacheControl.noStore())
            .body(order);
    }

    @GetMapping(path = "/{id}", produces = "application/json")
    ResponseEntity<OrderView> get(
            @PathVariable String id, Authentication auth) {

        OrderView order = orders.findVisible(
            callers.resolve(auth), id);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(order);
    }
}
~~~

The controller declares URI/method, binds JSON, runs `@Valid`, reads the header, and builds **201 + Location** or **200**. It does not yet include persistence, Spring Security, an idempotency ledger, 404/409 mapping, pagination, or ETags; **an `Authentication` parameter does not protect the endpoint by itself**.

### 5.1. Spring-Specific Binding and Validation

With `quantity=0`, `@Valid` typically raises **`MethodArgumentNotValidException` → 400**; unparseable JSON raises **`HttpMessageNotReadableException` → 400**; wrong `Content-Type` → **415**. Normalize error bodies to match the contract.

To customize domain error codes:

~~~java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class OrdersMvcAdvice {
    @ExceptionHandler(OrderMissing.class)
    ResponseEntity<ProblemDetail> missing(OrderMissing ex) {
        ProblemDetail p = ProblemDetail.forStatus(
            HttpStatus.NOT_FOUND);
        p.setType(URI.create(
            "https://api.example.test/problems/order-not-found"));
        p.setTitle("Order not found");
        p.setDetail("No accessible order was found");
        p.setProperty("code", "ORDER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
~~~

`OrderMissing` is a **domain exception**; map `OrderKeyConflict` → 409 and validation failures → 400 separately. Advice does not automatically cover every codec, security filter, or DB failure.

## 6. Implementation B — Jakarta REST

Jakarta REST resources use `@Path` and HTTP method annotations; **`Response`** builds status, headers, and entity. Inside the same Jakarta REST application configured with `@ApplicationPath("/api")`:

~~~java
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;
import java.net.URI;

interface JakartaCallerResolver {
    // Caller from container-verified SecurityContext.
    Caller resolve(SecurityContext security);
}

@Path("/orders")
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class OrdersJakartaResource {
    private final OrdersUseCase orders;
    private final JakartaCallerResolver callers;

    @Context
    SecurityContext security;

    public OrdersJakartaResource(
            OrdersUseCase orders, JakartaCallerResolver callers) {
        this.orders = orders;
        this.callers = callers;
    }

    @POST
    public Response create(
            @Valid CreateOrderRequest input,
            @HeaderParam("Idempotency-Key") String key) {

        Caller caller = callers.resolve(security);
        OrderView order = orders.create(caller, key, input);
        return Response.created(
                URI.create("/api/orders/" + order.id()))
            .header("Cache-Control", "no-store")
            .entity(order)
            .build();
    }

    @GET
    @Path("/{id}")
    public Response get(@PathParam("id") String id) {
        OrderView order = orders.findVisible(
            callers.resolve(security), id);
        return Response.ok(order)
            .header("Cache-Control", "no-store")
            .build();
    }
}
~~~

**Illustrative code:** requires a Jakarta REST runtime, JSON/Validation providers, DI, and security. Constructor injection depends on CDI/container support; if unavailable, register an appropriate resource/factory.

Compared with Spring MVC:

- `@POST`/`@GET` and `@Path` define operations; the **entity parameter** receives the body without `@RequestBody`.
- `@HeaderParam` can receive `null`; explicitly check presence/format and map 400.
- `@Valid` requires Validation integration; **test** to confirm it runs.
- `@Produces` governs resource responses; **`ExceptionMapper` sets `application/problem+json` separately**.
- `Response` and `ResponseEntity` serve the same HTTP response role with different Java APIs.

### 6.1. ExceptionMapper Returning Exact Problem Details

~~~java
import jakarta.ws.rs.core.*;
import jakarta.ws.rs.ext.*;
import java.util.Map;

@Provider
public class OrderMissingMapper
        implements ExceptionMapper<OrderMissing> {

    @Override
    public Response toResponse(OrderMissing error) {
        return Response.status(Response.Status.NOT_FOUND)
            .type("application/problem+json")
            .header("Cache-Control", "no-store")
            .entity(Map.of(
                "type",
                "https://api.example.test/problems/order-not-found",
                "title", "Order not found",
                "status", 404,
                "detail", "No accessible order was found",
                "code", "ORDER_NOT_FOUND"))
            .build();
    }
}
~~~

The mapper emits the same JSON as the Spring advice, assuming a JSON provider serializes `Map`. Verify registration, priority, **Content-Type, and body** on your runtime.

Never map `Throwable` broadly to 400: outages and bugs remain **5xx**, logged internally with a correlation ID while keeping stack traces out of responses. Validation and auth typically pass through separate providers/filters.

### 6.2. Jakarta REST Is Not One Specific Server

Jersey, RESTEasy, CXF, and Jakarta EE servers have different **JSON, error defaults, and DI integrations**. Verify the Jakarta REST/JDK/JSON/Validation/Security matrix along with support lifecycles.

Portable annotations do not guarantee identical JSON: configure **nulls, `BigDecimal`, date/times, and enums**, and schema-test both servers.

## 7. Security: Same HTTP Permissions, Two Integration Paths

### 7.1. Spring Security with Spring MVC

When a REST API accepts bearer JWTs, Spring Security Resource Server typically installs a filter chain validating tokens and assigning authorities. Core configuration excerpt:

~~~java
// Fragment inside a @Configuration class with @Bean.
SecurityFilterChain ordersSecurity(HttpSecurity http)
        throws Exception {
    http
        // Suitable only for stateless APIs using bearer headers,
        // not relying on cookies/sessions for authentication.
        .csrf(csrf -> csrf.disable())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth -> oauth.jwt(jwt -> {}));
    return http.build();
}
~~~

This fragment requires `HttpSecurity`, `SecurityFilterChain`, and `HttpMethod` imports. **`JwtDecoder` must verify signature/issuer/expiry/audience** and map scopes; never disable CSRF in web apps using cookies/sessions.

### 7.2. Jakarta REST with Container Security

In Jakarta REST, **`SecurityContext`** exposes the principal and roles from the runtime's security integration. Resources can use:

~~~java
import jakarta.annotation.security.RolesAllowed;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.SecurityContext;

// Fragment in resource class (when container enforces role annotations).
@GET
@Path("/{id}")
@RolesAllowed("orders.read")
public Response getAuthorized(
        @PathParam("id") String id,
        @Context SecurityContext context) {

    Caller caller = callers.resolve(context);
    return Response.ok(orders.findVisible(caller, id)).build();
}
~~~

This fragment **replaces the GET in Section 6**—do not register two GETs on the same route. `@RolesAllowed` does not install a JWT verifier: you need container authentication integration, token/role mapping, and enforcement.

You can also use a `@Provider` **`ContainerRequestFilter`** or container security. If populating `SecurityContext` yourself, verify the token fully first (never trust raw Base64 payloads). **Standard `SecurityContext` does not expose JWT tenant claims directly**; wire a trusted custom principal/identity integration. Keep 401/403 true to the contract.

### 7.3. Both Still Need Per-Resource Authorization

Holding an **`orders.read`** token does not automatically authorize reading every order. To prevent IDOR/BOLA (Broken Object Level Authorization), both use cases must pass the **verified `Caller`**:

~~~sql
SELECT id, status, total_amount
FROM orders
WHERE id = :id
  AND tenant_id = :verified_tenant
  AND owner_subject = :verified_subject;
~~~

Illustrative query; teams/delegation may require richer ACLs. **Never read `verified_tenant` from client headers or query params.** Return 403/404 per concealment policy, with auditing.

**Shared requirements:** invalid/missing token → 401 with appropriate `WWW-Authenticate`; missing scope → 403; different tenant → never disclose order; filter auth errors → never leak stack traces or PII.

Domain advice/ExceptionMappers do not reliably intercept pre-resource filter errors. To emit Problem Details on 401/403, configure dedicated security handlers and verify challenge headers.

## 8. Validation, Binding, and Defaults: Never Assume Parity

### 8.1. Same DTO, Different Wiring Paths

Jakarta Validation annotations are shared, yet **when and how binding triggers them** differs:

**Differences to test:** Spring `@Valid @RequestBody` typically returns 400 on invalid DTOs; Jakarta `@Valid` on entity parameters requires Validation integration. Spring `@RequestHeader` (required by default) rejects a missing key; Jakarta `@HeaderParam` may pass `null`. Malformed JSON should map to 400, wrong `Content-Type` → 415, `OrderKeyConflict` → 409, and DB outages → 5xx on **both**.

**Never let differing framework defaults become differing contracts.** Standardize on 400 + `problem+json`/code for invalid input; use 422 only when deliberately designed, documented, and tested.

### 8.2. Nulls, Primitives, Dates, and Money

To distinguish a **missing `quantity`** from **`0`**, use `Integer` + `@NotNull/@Min` instead of primitive `int`. Money needs explicit units/precision; timestamps need RFC 3339/offsets; Jackson and JSON-B do not automatically format nulls, enums, or numbers identically.

**Golden JSON fixtures and schema tests** catch discrepancies early.

## 9. Advanced HTTP Features Must Be Aligned Explicitly

### 9.1. Pagination and Cache Policy

If `GET /api/orders?limit=20&cursor=c-2` is published, both frameworks must share:

- Identical **default/max limit, cursor semantics, stable sort, and filters**.
- Identical **`items + nextCursor` schema**; empty lists return **200 with `items=[]`**.
- Identical tenant ACLs on every page and contracted `Cache-Control`.

Spring uses `@RequestParam`, Jakarta REST uses `@QueryParam` + `@DefaultValue`. Return a **stable collection DTO**, never framework-specific types like `Page<?>`.

### 9.2. ETag and Conditional GET

When an API supports caching/revalidation, each framework offers its own tools:

- **Spring MVC:** `WebRequest.checkNotModified(etag)` or framework conditional response support.
- **Jakarta REST:** `jakarta.ws.rs.core.Request.evaluatePreconditions(EntityTag)`, returning a `ResponseBuilder` for 304 or 412 when applicable.

Jakarta REST example (fragment in an authenticated, authorized GET):

~~~java
@Context jakarta.ws.rs.core.Request httpRequest;

public Response getVersioned(String id) {
    Caller caller = callers.resolve(security);
    VersionedOrder found = orders.readVersioned(caller, id);
    EntityTag etag = new EntityTag(found.etagValue());

    Response.ResponseBuilder pre =
        httpRequest.evaluatePreconditions(etag);
    if (pre != null) {
        return pre.tag(etag).build(); // e.g., If-None-Match matched -> 304
    }
    return Response.ok(found.view()).tag(etag).build();
}
~~~

Here `VersionedOrder` and `readVersioned` are **illustrative APIs to implement**, not part of the minimal `OrdersUseCase`. To avoid route collisions, this replaces the regular GET when ETags are enabled. **Check permissions before comparing ETags**; if the caller lost access, never return 304 just because the validator matched. ETags must reflect the selected user/tenant representation and never disclose another user's resource state.

**304 has no body; mismatched `If-Match` → 412.** Validators must be derived from the same selected representation, never from arbitrary Java object hashes.

### 9.3. Idempotency Remains a Business-Layer Concern

Retrying POST after commit must not create a new order: both frameworks merely read headers, while the guarantee lives in a **durable ledger with unique claim, fingerprint, tenant/operation scope, and outcome**—never an in-memory `Map` inside a controller.

With payment providers, DB transactions do not guarantee external exactly-once execution: use provider keys/inquiry/reconciliation, and document key TTLs and conflicts.

## 10. One OpenAPI Specification as the Reference Contract

Decouple the HTTP spec from either framework's annotations so clients remain server-agnostic. Condensed **OpenAPI 3.1** for both operations:

~~~yaml
openapi: 3.1.0
info:
  title: OmniOrder REST API
  version: 1.0.0
security:
  - bearerAuth: []
paths:
  /api/orders:
    post:
      operationId: createOrder
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string, minLength: 1, maxLength: 128}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created or saved outcome replayed
          headers:
            Location:
              schema: {type: string, format: uri-reference}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/OrderView'}
        '400': {description: Invalid request}
        '401': {description: Authentication required}
        '403': {description: Forbidden}
        '409': {description: Idempotency or business conflict}
  /api/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Order visible to caller
          content:
            application/json:
              schema: {$ref: '#/components/schemas/OrderView'}
        '401': {description: Authentication required}
        '403': {description: Forbidden}
        '404':
          description: Order absent or hidden
          content:
            application/problem+json:
              schema: {type: object}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer, bearerFormat: JWT}
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId: {type: string, minLength: 1}
        items:
          type: array
          minItems: 1
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku: {type: string, minLength: 1}
              quantity: {type: integer, minimum: 1}
    OrderView:
      type: object
      required: [id, status, totalAmount]
      properties:
        id: {type: string}
        status: {type: string}
        totalAmount: {type: integer, format: int64}
~~~

This OAS is **minimal**: before release, add Problem Details schemas, key constraints, paging, ETags, security scopes, and actual responses. OAS does not enforce safe GETs or tenant permissions on its own.

## 11. Testing the Same Contract Against Both Servers

### 11.1. Shared Black-Box Matrix

| Client HTTP Test | Spring MVC | Jakarta REST |
|---|---|---|
| POST valid JSON + key + token | 201, `Location`, schema-valid JSON | **Must match** |
| POST JSON missing items / `quantity=0` | 400 Problem Details | **Must match** |
| POST missing `Idempotency-Key` | 400 per contract | **Must match**, even if `@HeaderParam` passes `null` |
| Retry POST same key/payload after lost response | Same order ID, single business effect | **Must match** |
| POST same key with different payload | 409, same error code | **Must match** |
| GET existing ID in same tenant | 200, schema-valid body | **Must match** |
| GET missing ID / other tenant | 404 per policy, no data leak | **Must match** |
| Missing/invalid token, missing scope | 401/403 with appropriate challenge | **Must match** |
| GET empty collection | 200, `items=[]` | **Must match** |
| GET with matching validator if supported | 304 no body, permissions still checked | **Must match** |
| DB timeout or dependency outage | 5xx with safe detail | **Must match** |

Assert **`Location`, media types, JSON schemas, error codes, ACLs, and side effects**—not just status codes.

### 11.2. Two Complementary Test Layers

**Framework-specific:** Spring uses **`MockMvc`**; Jakarta uses `JerseyTest`/RESTEasy integration to verify providers, CDI, security, and mappers. Unit tests invoking methods directly **do not prove HTTP behavior**.

**Framework-neutral:** one JUnit/Java `HttpClient` suite run against **both servers' base URLs**:

~~~java
// Test fixture initializes baseUri, valid token, and isolated test data
// for EACH server; the same helper runs against both.
void verifyCreateOrder(URI baseUri, String testToken)
        throws Exception {
    String json = """
        {"customerId":"cus-17",
         "items":[{"sku":"BOOK-01","quantity":2}]}
        """;
    HttpRequest req = HttpRequest.newBuilder(
            baseUri.resolve("/api/orders"))
        .header("Authorization", "Bearer " + testToken)
        .header("Idempotency-Key", "test-intent-741")
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(json))
        .build();
    HttpResponse<String> response =
        HttpClient.newHttpClient().send(
            req, HttpResponse.BodyHandlers.ofString());

    assertEquals(201, response.statusCode());
    String location = response.headers()
        .firstValue("Location").orElseThrow();
    assertTrue(URI.create(location).getPath()
        .startsWith("/api/orders/"));
    // Continue asserting JSON schema, record count, and replay response.
}
~~~

The fragment needs `java.net.URI`, `java.net.http.*`, JUnit assertions, and fixture imports. **Never use production tokens** or assume both servers share data/IDs. Check the path of `Location` to accept either relative or absolute URIs, then verify the response schema and replay behavior.

### 11.3. What Can Differ Without Breaking the Contract?

Class names, internal framework exceptions, dependency injection wiring, cache/repository implementations, and JSON property ordering **as long as clients parse JSON by schema rather than requiring byte-identical output**. Never assume differences in **status codes, content types, nullability, error codes, ACLs, `Retry-After`, or ETags** are harmless.

## 12. Exercises and Checklist

**Exercise 1.** Spring `@PostMapping` returns 201 + Location; Jakarta `@POST` returns 200 JSON. Do they share the same contract? **Answer:** No; use `Response.created(...).entity(...).build()` and test `Location`/status.

**Exercise 2.** Spring `@RequestHeader` rejects a missing key with 400; Jakarta `@HeaderParam` receives `null` and creates the order. **Answer:** Add explicit validation at the Jakarta boundary/service returning the same 400 Problem Details without running side effects.

**Exercise 3.** Both servers verify JWTs, yet Jakarta lets callers read another tenant's order if they know the ID. **Answer:** Scopes/login are insufficient; queries/services must constrain by verified tenant and owner. Add a negative integration test.

**Exercise 4.** Jakarta GET returns 304 when `If-None-Match` matches, even though the token lost access permission. **Answer:** Wrong; check permissions before `evaluatePreconditions`—304 must never confirm a resource exists to an unauthorized caller.

**Exercise 5.** An SDK generated from OpenAPI works with Spring but fails to deserialize Jakarta JSON after switching providers. **Answer:** Lock down the serialization schema (dates/numbers/nulls/enums) and run shared contract tests rather than treating it as an "unavoidable framework difference".

Handover checklist:

- [ ] One OpenAPI/HTTP contract serves as the source of truth rather than letting annotations dictate the interface?
- [ ] URIs, methods, status codes, `Location`, media types, and response schemas match?
- [ ] Spring `@Valid`/`@RequestBody` and Jakarta `@Valid`/entity are verified with invalid requests?
- [ ] Spring advice and Jakarta `ExceptionMapper` return the **exact same Problem Details**?
- [ ] Authentication and **resource-level** authorization are tested on both?
- [ ] Pagination, cache/ETag, and idempotency share identical semantics where published?
- [ ] Both apps pass the exact same black-box test suite alongside runtime-specific tests?

**Conclusion:** Spring MVC and Jakarta REST are **two implementation choices**, while the HTTP contract is the **promise to clients**. When DTOs, business rules, and access control are cleanly designed, both can emit the exact same 201/404/409 responses, JSON, and Problem Details. The value of comparing them lies not in matching annotation names, but in **tests proving public behavior stays unchanged when switching frameworks**.
