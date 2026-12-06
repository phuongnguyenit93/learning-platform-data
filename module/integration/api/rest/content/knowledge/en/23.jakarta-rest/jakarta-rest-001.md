# Jakarta RESTful Web Services and the Name JAX-RS

## 1. One Technology, Two Common Names

When reading a Java project that builds a REST API, you may come across **JAX-RS**, **Jakarta REST**, and the full name **Jakarta RESTful Web Services**. They are directly related to one another, but they are **not three separate frameworks**:

- **JAX-RS** is the historical name **Java API for RESTful Web Services** in Java EE; it is still commonly found in tool names and documentation.
- **Jakarta RESTful Web Services** is the current Jakarta EE specification name; shortened to **Jakarta REST**.
- **Jersey, RESTEasy, Apache CXF** are runtimes/implementations, **not** the specification.

For example, the same idea for handling a `GET /api/orders/o-42` request:

~~~java
// Legacy Java EE / JAX-RS
import javax.ws.rs.GET;
import javax.ws.rs.Path;

// Modern Jakarta REST
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
~~~

This is a **binary/source breaking change**, not merely a rename. Jakarta EE 9+ uses `jakarta.ws.rs.*`; legacy JAX-RS 2.x code typically uses `javax.ws.rs.*`. The two namespaces are not automatically compatible.

This lesson belongs to the **Jakarta REST** chapter of the **INTEGRATION_API_REST** module: resource/URI design, HTTP methods/status codes, data contracts, caching, idempotency, OpenAPI, security, and Java/Spring testing.

**Objectives:** identify names and versions, write a resource, distinguish between the specification, runtime, and Spring MVC, and test security over real HTTP.

## 2. Timeline: JAX-RS → Jakarta REST

| Era / Version | Ecosystem | API Namespace | Key Takeaway |
|---|---|---|---|
| **JAX-RS 1.x/2.x** | Java EE, JCP | `javax.ws.rs.*` | The name JAX-RS comes from **Java API for RESTful Web Services** |
| **Jakarta REST 2.1** | Jakarta EE 8 | `javax.ws.rs.*` | Specification name moved to Jakarta EE, **namespace unchanged** |
| **Jakarta REST 3.0** | Jakarta EE 9 | `jakarta.ws.rs.*` | **Namespace changed**; major milestone when upgrading projects |
| **Jakarta REST 3.1** | Jakarta EE 10 | `jakarta.ws.rs.*` | Added Java SE bootstrap, multipart support, and integration improvements |
| **Jakarta REST 4.0** | Jakarta EE 11 | `jakarta.ws.rs.*` | Integration adjustments, removed JAXB/Managed Beans requirements; Java SE 17+ |

At the time of writing, the official specification page also lists work on **Jakarta REST 5.0 for Jakarta EE 12**; before choosing a version for production, check the release status and verify that the implementation supports the **exact desired version**, rather than guessing from the latest number. Sources: [Jakarta REST Catalog](https://jakarta.ee/specifications/restful-ws/), [Jakarta REST 3.0](https://jakarta.ee/specifications/restful-ws/3.0/), [3.1](https://jakarta.ee/specifications/restful-ws/3.1/), and [4.0](https://jakarta.ee/specifications/restful-ws/4.0/).

### 2.1. Three Misconceptions to Avoid

1. **"JAX-RS is Jersey" — false.** Jersey is one implementation; you can also use RESTEasy or CXF depending on the server and organization.
2. **"Migrating to Jakarta only requires changing the Maven artifact name" — false.** Java packages, server runtime, providers/extensions, and integration libraries must all use compatible generations.
3. **"JAX-RS and JAX-WS are the same" — false.** JAX-WS (now under Jakarta XML Web Services) is typically associated with SOAP/XML; JAX-RS/Jakarta REST focuses on Web resources and HTTP.

Documentation still uses "JAX-RS resource" even with `jakarta.ws.rs.Path`; explicitly state the **Jakarta REST version, Jakarta EE version, and implementation** when coordinating.

## 3. How Does the API Specification Differ from a Runtime?

Jakarta REST defines annotations, request mapping, content negotiation, providers, errors, and the client API; it **does not create a server from the API JAR alone**.

~~~mermaid
flowchart TD
    C["HTTP client"] --> S["HTTP server/container"]
    S --> R["Jakarta REST implementation: Jersey / RESTEasy / CXF"]
    R --> A["Resource classes (@Path, @GET, @POST...)"]
    R --> P["Providers: JSON, ExceptionMapper, filters"]
    A --> B["Service + transaction + repository"]
    B --> DB[("Database / downstream")]
~~~

| Component | Responsibilities | Not Handled Automatically |
|---|---|---|
| **Jakarta REST API/spec** | `@Path`, `@GET`, `Response`, `Client`, request/response rules | Running server, database, auth provider |
| **Runtime implementation** | Match URIs, deserialize/serialize via providers, dispatch resources, map exceptions | Domain-specific business rules |
| **HTTP container/server** | Connections, networking, TLS/Servlet integration per deployment | Per-order domain authorization |
| **Application** | Resource model, status codes, validation, tenant/ACL, idempotency, transactions | Should not rewrite every part of the HTTP stack |

A Jakarta EE server provides the runtime according to its profile/configuration. With Spring Boot, use the Jersey starter; **`jakarta.ws.rs-api` alone does not make Spring MVC understand `@Path`**.

### 3.1. Maven API: Compile-Time Is Not a Server

With a Jakarta EE 10 application server providing the API/runtime, for example:

~~~xml
<dependency>
    <groupId>jakarta.ws.rs</groupId>
    <artifactId>jakarta.ws.rs-api</artifactId>
    <version>3.1.0</version>
    <scope>provided</scope>
</dependency>
~~~

`provided` applies when the container supplies REST 3.1. A standalone application also needs a runtime/server/JSON provider; avoid mixing API and runtime generations.

## 4. How Jakarta REST Maps HTTP to a Java Resource

A URI `/api/orders/o-42` is defined by the **application base path** (for example `/api`) and the **resource path** (for example `/orders/{id}`). The following resource snippet uses `jakarta.ws.rs.*` imports:

~~~java
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import jakarta.inject.Inject;

@Path("/orders")
@Produces(MediaType.APPLICATION_JSON)
public class OrderResource {
    private final OrderService orders;

    @Inject
    public OrderResource(OrderService orders) {
        this.orders = orders;
    }

    @GET
    @Path("/{id}")
    public Response get(@PathParam("id") String id) {
        return orders.findVisible(id)
            .map(view -> Response.ok(view).build())
            .orElseGet(() -> Response.status(404).build());
    }

    @GET
    public Response list(
            @QueryParam("status") String status,
            @DefaultValue("20") @QueryParam("limit") int limit) {
        if (limit < 1 || limit > 100) {
            throw new BadRequestException("limit must be from 1 to 100");
        }
        return Response.ok(orders.listVisible(status, limit)).build();
    }
}
~~~

`OrderService` is a hypothetical class; `@Inject` requires appropriate CDI/DI integration. The code only illustrates **mapping** and is not yet secure enough: you must check the principal/tenant and never treat an ID in the path as proof of ownership.

### 4.1. Core Annotations

| Jakarta REST | HTTP Meaning | Approximate Spring MVC Equivalent |
|---|---|---|
| `@Path("/orders")` | Resource/URI routing | `@RequestMapping("/orders")` |
| `@GET`, `@POST`, `@PUT`, `@PATCH`, `@DELETE` | HTTP method | `@GetMapping`, `@PostMapping`, `@PutMapping`, `@PatchMapping`, `@DeleteMapping` |
| `@PathParam("id")` | URI path variable | `@PathVariable("id")` |
| `@QueryParam("limit")` | Query parameter | `@RequestParam("limit")` |
| `@HeaderParam("If-Match")` | HTTP request header | `@RequestHeader("If-Match")` |
| `@CookieParam("theme")` | Cookie value | `@CookieValue("theme")` |
| `@DefaultValue("20")` | Default value | `defaultValue = "20"` |
| `@Consumes` / `@Produces` | Request / response media type | `consumes` / `produces` in mapping |
| `Response` | Status, headers, entity | `ResponseEntity<?>` |

This is a **purpose comparison table**, not a one-to-one mapping: dispatch, exceptions, injection, and validation differ.

### 4.2. HTTP Method and Representation

~~~http
GET /api/orders/o-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"o-42","status":"CREATED","quantity":2}
~~~

`@Produces(APPLICATION_JSON)` declares the representation; the JSON provider must be able to encode the DTO. `@Consumes` selects the reader; an incompatible request media type can lead to **415**, and an incompatible `Accept` can lead to **406**.

## 5. POST Example: DTO, Location, and Semantic Status Codes

Suppose a client creates a new order with `POST /api/orders`. Success should return **201 Created** and `Location` pointing to the created resource. The record should be created **once in business terms**, especially when the client retries due to a lost response.

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: "4d1807d9-02da-4a64-bdde-2e54c569a55d"

{"productId":"sku-18","quantity":2}

HTTP/1.1 201 Created
Location: /api/orders/o-100
Content-Type: application/json

{"id":"o-100","productId":"sku-18","quantity":2,"status":"CREATED"}
~~~

A Jakarta REST resource method can be written as:

~~~java
@POST
@Consumes(MediaType.APPLICATION_JSON)
public Response create(CreateOrderRequest body,
                       @HeaderParam("Idempotency-Key") String key,
                       @Context UriInfo uriInfo) {
    // Service checks permissions, validates, locks idempotency, creates record in transaction.
    OrderView created = orders.createAuthorized(body, key);

    URI location = uriInfo.getAbsolutePathBuilder()
        .path(created.id())
        .build();
    return Response.created(location)
        .entity(created)
        .build();
}
~~~

`CreateOrderRequest`/`OrderView` are DTOs. The entity parameter `body` does not need `@RequestBody`: `MessageBodyReader` reads the body. `UriInfo` builds the Location; `@Context` has a deprecation roadmap in favor of CDI, so check when upgrading.

`@HeaderParam` only reads a string; idempotency requires **scope/key, fingerprint, unique constraint, transaction, and durable outcome** so retries do not create duplicates.

### 5.1. JSON Validation and Serialization

Depending on the profile, Jakarta EE may provide JSON-B; standalone Jersey may require a Jackson/JSON-B provider. `jakarta.ws.rs-api` **does not serialize DTOs by itself**. Define required/null/default rules via DTOs, validation, and contracts.

### 5.2. Core Responses in a REST API

| Scenario | Common Status | Jakarta REST |
|---|---|---|
| Successful GET of a resource | **200 OK** | `Response.ok(entity).build()` |
| New resource created | **201 Created** | `Response.created(location).entity(entity).build()` |
| Asynchronous job accepted | **202 Accepted** | `Response.accepted(receipt).build()` |
| Successful update/delete with no body | **204 No Content** | `Response.noContent().build()` |
| Resource not found in access scope | **404 Not Found** | `throw new NotFoundException()` or `Response.status(404)` |
| Business state conflict | **409 Conflict** | `Response.status(409)` / `ExceptionMapper` |
| Mismatched `If-Match` HTTP precondition | **412 Precondition Failed** | Condition check + transaction at write point |
| Body has unsupported media type | **415 Unsupported Media Type** | `@Consumes` and provider |

Status codes **are not determined solely by framework annotations**. HTTP 201/202/204/409 have distinct meanings; the API must specify when Location, body, retry contract, and error payload are present. The Jakarta REST specification provides tools for returning HTTP responses, but it does not design the resource lifecycle for the application.

## 6. Error Handling, Filters, and Input Validation

### 6.1. What Is ExceptionMapper?

Jakarta REST provides `ExceptionMapper<E>` to convert an exception into an HTTP response. This mechanism is similar in role to `@RestControllerAdvice` in Spring MVC, but belongs to the **Jakarta REST runtime**:

~~~java
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.ext.ExceptionMapper;
import jakarta.ws.rs.ext.Provider;

@Provider
public class OrderConflictMapper
        implements ExceptionMapper<OrderAlreadySubmittedException> {

    @Override
    public Response toResponse(OrderAlreadySubmittedException exception) {
        var problem = Map.of(
            "type", "https://api.example.com/problems/order-conflict",
            "title", "Conflict",
            "status", 409,
            "code", "ORDER_ALREADY_SUBMITTED"
        );
        return Response.status(Response.Status.CONFLICT)
            .type("application/problem+json")
            .entity(problem)
            .build();
    }
}
~~~

`OrderAlreadySubmittedException` is an application-defined domain class. The mapper must be discovered/registered by the runtime; in Jersey `ResourceConfig` you can call `register(OrderConflictMapper.class)`. `Map.of` is only an example representation and requires a JSON provider; production should use an error DTO with an explicit schema. If the exception contains sensitive DB/tenant data, **do not return `exception.getMessage()` verbatim**.

### 6.2. Binding/Conversion/Validation Are Not Identical to Spring MVC

For example, `@PathParam("id") UUID id`, `@QueryParam("limit") int limit`, and the JSON body are processed by the runtime/reader according to Jakarta REST rules. Error status codes caused by parameter conversion can **differ from Spring MVC** and vary across parameter types/injection points; some path/query errors may become **404** per the specification rather than the 400 commonly seen in Spring MVC.

Therefore, run **real HTTP tests** against the active implementation; if the API contract publishes `400 INVALID_PARAMETER` for invalid bounds, standardize it with an appropriate `ExceptionMapper`/validator, but avoid mapping all `NotFoundException` instances to 400 because that would turn 404 for nonexistent resources into the wrong status.

**Validation has multiple layers:** parse JSON → convert DTO → Bean Validation such as `@NotNull`/`@Min` when the runtime integrates Jakarta Validation → domain service checks database-state-dependent conditions. Do not collapse "missing quantity", "non-numeric quantity", and "order already paid" into one exception. With an incompatible content type, the server may return **415** before reaching body validation.

### 6.3. ContainerRequestFilter and ContainerResponseFilter

Jakarta REST supports **providers/filters** at the request/response boundary, for example recording a correlation ID, policy metadata, normalizing headers, or auditing:

~~~java
@Provider
public class RequestIdFilter
        implements ContainerRequestFilter, ContainerResponseFilter {

    private static final String ATTR = "request-id";

    @Override
    public void filter(ContainerRequestContext req) {
        String incoming = req.getHeaderString("X-Request-Id");
        String requestId = isSafeRequestId(incoming)
            ? incoming : UUID.randomUUID().toString();
        req.setProperty(ATTR, requestId);
    }

    @Override
    public void filter(ContainerRequestContext req,
                       ContainerResponseContext res) {
        res.getHeaders().putSingle(
            "X-Request-Id", req.getProperty(ATTR));
    }
}
~~~

`isSafeRequestId` is an application-defined validator: restrict length/characters, and do not put input containing CRLF or secrets into logs/headers. The code needs `jakarta.ws.rs.container.*`, `@Provider`, and `UUID` imports. **Do not treat a client-supplied request ID as an authenticated identity.** Providers/filters only handle cross-cutting request concerns; domain authorization belongs in the service/gateway/tenant-scoped repository.

### 6.4. Interaction with OpenAPI and Problem Details

Jakarta REST **does not automatically produce an OpenAPI specification** just from `@Path`. Appropriate integrations can be used (such as Jakarta/MicroProfile OpenAPI or runtime libraries), but you must **inspect the generated schema** and add auth/status/error descriptions. An `application/problem+json` body per **RFC 9457** is a framework-independent HTTP contract: it works with both Jakarta REST and Spring.

## 7. Authentication, Authorization, and Multi-Tenant Resources

### 7.1. @RolesAllowed Is Not the Entire Security System

In an environment with Jakarta Security and configured role mapping, a Jakarta REST resource can use `jakarta.annotation.security.RolesAllowed`:

~~~java
@Path("/admin/reports")
@RolesAllowed("report-admin")
public class ReportAdminResource {
    @GET
    @Produces(MediaType.APPLICATION_JSON)
    public List<ReportView> listReports() {
        return reports.listForAuthorizedAdministrator();
    }
}
~~~

`@RolesAllowed` requires a **container/security integration that enforces the annotation**, an authenticated caller, and properly mapped roles. It **does not by itself define** JWT signature verification, issuer/audience checks, session security, CSRF, or how roles are loaded. With Jersey embedded in Spring Boot, **Spring Security and the servlet filter chain** are typically used alongside additional configuration; never assume every Jakarta Security annotation takes effect automatically without testing.

### 7.2. SecurityContext and Resource Scope

In many Jakarta REST 3.x/4.x applications you can use `@Context SecurityContext` to determine whether the caller is authenticated, or use CDI/security principal depending on the environment:

~~~java
@GET
@Path("/{id}")
public Response getOrder(
        @PathParam("id") String id,
        @Context SecurityContext security) {
    Principal principal = security.getUserPrincipal();
    if (principal == null) {
        throw new NotAuthorizedException("Bearer");
    }
    return service.findVisibleTo(principal.getName(), id)
        .map(v -> Response.ok(v).build())
        .orElseGet(() -> Response.status(404).build());
}
~~~

This snippet illustrates **resource-level ownership**; in production, derive the tenant and roles from a trusted principal, check read permission for each order, and filter data in the service/repository. `NotAuthorizedException("Bearer")` describes an appropriate challenge for the chosen auth scheme; do not use it blindly if the application uses sessions or another credential type. Do not use `@PathParam("tenantId")` as proof that the caller owns the tenant.

### 7.3. Why Is 404 Sometimes Better Than 403?

If an order does not belong to the authenticated tenant, `403` may disclose that the resource exists. Many APIs choose a **neutral 404** when a resource is outside the permitted viewing scope; if the user knows the resource exists but lacks permission for a specific operation, `403` may be appropriate. Choose a policy and **write cross-tenant tests**, without returning different status details based on the secret existence of an ID.

## 8. Using Jakarta REST in Spring Boot: Jersey Instead of @RestController

Spring Boot uses **Spring MVC** with `spring-boot-starter-web` or **Spring WebFlux** with `spring-boot-starter-webflux` by default in its stack. `@RestController` controllers and `@GetMapping` mappings are **Spring** APIs, not JAX-RS annotations. To write `@Path`/`@GET` inside a Boot application, choose an implementation and integrate it explicitly.

Spring Boot's official documentation includes guidance on using **Jersey** via its starter; the examples below focus on **Spring Boot 3.x with the Servlet stack**. Do not pull in a Jersey version from a different Jakarta branch and force it into Boot's BOM without verification.

### 8.1. Maven and Application Path

~~~xml
<!-- pom.xml: project already uses Spring Boot 3.x parent/BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jersey</artifactId>
</dependency>
~~~

~~~yaml
# application.yml
spring:
  jersey:
    application-path: /api
~~~

Spring Boot creates the compatible Jersey server runtime and integration via the starter. To write JSON, verify that a **message body provider** is available for your chosen dependency tree/stack (add the JSON-B/Jackson Jersey module if required by the runtime). Depending on setup, Jersey can run as a Servlet or Filter; avoid overlapping servlet mappings with Spring MVC endpoints at the same URI.

### 8.2. ResourceConfig Registers Endpoints/Mappers/Filters

~~~java
import org.glassfish.jersey.server.ResourceConfig;
import org.springframework.stereotype.Component;

@Component
public class JerseyConfiguration extends ResourceConfig {
    public JerseyConfiguration() {
        register(OrderResource.class);
        register(OrderConflictMapper.class);
        register(RequestIdFilter.class);
    }
}
~~~

When using Spring injection for resources, you can annotate `OrderResource` with `@Component` and use constructor injection for `OrderService`; ensure the resource is managed consistently by Spring/Jersey according to configuration. On standalone Jakarta EE runtimes, use CDI `@Inject`/appropriate configuration instead of relying on Spring `@Component`. **Service constructor injection does not appear automatically just because a resource has `@Path`.**

If a resource is not registered, an HTTP 404 may come from **Jersey not knowing the resource**, not from the order not existing. Therefore tests must prove routing and startup succeed in addition to service logic.

### 8.3. Comparing Two Implementations of the Same Endpoint

~~~java
// Jakarta REST / Jersey
@Path("/orders")
public class OrderResource {
    @GET @Path("/{id}")
    public Response get(@PathParam("id") String id) {
        return Response.ok(service.find(id)).build();
    }
}

// Spring MVC
@RestController
@RequestMapping("/api/orders")
public class SpringOrderController {
    @GetMapping("/{id}")
    public ResponseEntity<OrderView> get(@PathVariable String id) {
        return ResponseEntity.ok(service.find(id));
    }
}
~~~

The two examples express **equivalent intent**, not an instruction to register both controllers at once. Jersey's `@Path("/orders")` lives under `/api` due to the configured application path; `@RequestMapping("/api/orders")` belongs to Spring MVC. If both claim `GET /api/orders/{id}` in one deployment, servlet/filter/handler selection may behave unexpectedly. Run only one primary route or separate prefixes.

**When to use which?** For **Jakarta EE/Jersey/RESTEasy** projects already deployed and well operated by the team, continuing with Jakarta REST makes sense. For **pure Spring Boot** projects with no need to retain JAX-RS annotations, Spring MVC/WebFlux typically avoids adding a second runtime. Choose based on integration, testability, operations, and ecosystem—**not based on bias over which is "more REST"**.

## 9. Jakarta REST Client API: Calling Other REST Services

Since JAX-RS 2.0, the API family includes a **Client API**. It is **separate from server-side `@Path`**, though it uses the same Jakarta REST model. Example GET from a partner service:

~~~java
import jakarta.ws.rs.client.Client;
import jakarta.ws.rs.client.ClientBuilder;
import jakarta.ws.rs.core.Response;

try (Client client = ClientBuilder.newClient()) {
    try (Response response = client
            .target("https://partner.example.com/api/products/p-18")
            .request("application/json")
            .header("Authorization", "Bearer " + token)
            .get()) {
        if (response.getStatus() != 200) {
            throw new PartnerApiException(response.getStatus());
        }
        String json = response.readEntity(String.class);
        // Parse into DTO using a verified JSON provider/mapper.
    }
}
~~~

`token` and `PartnerApiException` are hypothetical values/classes. With a compatible runtime, `Client`, `WebTarget`, and `Invocation.Builder` help construct requests; for production APIs, configure **connect/read timeouts**, connection pooling, TLS, bounded retries, and idempotency policies. Never pass real tokens into logs or URLs. Calling `ClientBuilder.newClient()` per request is wasteful: in production, maintain a managed-lifecycle client and close it on application shutdown.

**Do not confuse client with server:** `ClientBuilder` calls an HTTP service; it does not publish the application's `@Path` resources. If a library lacks a matching client provider/runtime, adding `jakarta.ws.rs-api` alone may not be enough to build a working client.

## 10. Testing Jakarta REST Against the HTTP Contract

Do not rely on `MockMvc` by default to claim a Jersey endpoint is tested: `MockMvc` tests the **Spring MVC** pipeline, whereas Jersey `@Path` goes through a **different Servlet/Filter and runtime**. You can use `JerseyTest` for standalone resource tests, or run a real server with Java `HttpClient`, REST Assured, or an appropriate HTTP test client. What matters is **testing the request path actually used in production**.

### 10.1. Spring Boot + Jersey Integration Test over Real HTTP

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class JerseyHttpContractIT {
    @LocalServerPort int port;

    @Test
    void getVisibleOrderReturnsJson() throws Exception {
        // Fixture must create order o-42 for a principal with read access.
        String url = "http://localhost:" + port + "/api/orders/o-42";
        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertTrue(response.headers()
            .firstValue("Content-Type").orElse("")
            .contains("application/json"));
        assertTrue(response.body().contains("\"id\":\"o-42\""));
    }
}
~~~

This is an **integration skeleton**: it needs JUnit 5 imports, `@LocalServerPort`, entity/JSON provider, fixtures, and valid test-environment auth. If the API requires a bearer token, add a **test token issued by a test issuer** or configure a sandbox auth backend; never disable authorization just to make tests pass. For structured JSON bodies, parse with Jackson/JSON-B and assert fields instead of only `contains`; the snippet above illustrates calling the right URI/network path.

### 10.2. Recommended Test Matrix

| Case | Request / Scenario | Expectation |
|---|---|---|
| J01 | GET existing order, valid caller | **200**, JSON, matching ID |
| J02 | GET missing order or outside tenant | **404**, no state leakage |
| J03 | POST JSON to create order | **201**, valid `Location` |
| J04 | POST missing field, malformed JSON | Contract error, no order created |
| J05 | POST Content-Type differing from `@Consumes` | **415** if no matching reader/route |
| J06 | GET `Accept` incompatible with `@Produces` | **406** when no matching representation |
| J07 | GET collection with invalid query | Standardized API error, not 500 |
| J08 | Domain conflict | **409** Problem Details from `ExceptionMapper` |
| J09 | Missing token or insufficient permissions | **401/403** via real runtime/security |
| J10 | POST retry with same idempotency key | Does not create two side effects |
| J11 | PATCH stale `If-Match` | **412**, DB unchanged |
| J12 | Malicious `X-Request-Id` header | No CRLF reflection, no secrets logged |

Testing resource-layer code and execution layers **differs from testing the domain service**. For transactions and concurrency, run two concurrent requests against a production-like database; assert records, version, and side effects. For security, test both routes the **caller does not know** and routes the **caller knows but may not modify**.

## 11. Exercises: Identification, API Selection, and Upgrades

**Exercise A — Name Identification.** A service currently has `import javax.ws.rs.Path;` and runs on a Java EE server; docs instruct installing Jersey. A newcomer calls all of it "Jersey API". Distinguish the technologies and outline the choice to upgrade to Jakarta EE 10.

**Answer:** `javax.ws.rs` is the legacy JAX-RS namespace; **Jersey** is the implementation. When upgrading to Jakarta EE 10, choose Jakarta REST **3.1** with `jakarta.ws.rs.*` and a compatible implementation; update modules/providers, dependencies, server, and tests. Do not replace `javax.` with `jakarta.` in one class while keeping the old runtime.

**Exercise B — HTTP Mapping.** Write a resource handling `GET /api/products/p-17?includeStock=true` and `POST /api/products` with JSON. Choose annotations and status codes.

**Answer:** the resource has `@Path("/products")` under base path `/api`; item GET uses `@GET @Path("/{id}")`, `@PathParam("id")`, and `@QueryParam("includeStock")`; POST uses `@POST @Consumes(APPLICATION_JSON)`, a DTO body, returning **201 + Location** if creating a resource. `@Produces(APPLICATION_JSON)` describes the returned JSON representation. Authorization, stock visibility limits, and validation must be enforced.

**Exercise C — Framework Migration.** A Spring Boot project only has `spring-boot-starter-web`; a developer adds `jakarta.ws.rs-api` and writes `@Path("/orders")`, yet the URL still returns 404. Why?

**Answer:** having **API interfaces/annotations** alone is insufficient; Spring MVC does not automatically detect JAX-RS resources. Either use **Spring MVC `@RestController`** or add the appropriate **Jersey runtime/starter + `ResourceConfig`**, register the resource, and configure the URL.

**Exercise D — Security.** A resource takes `@PathParam("tenantId") String tenantId` and `@RolesAllowed("user")`. Does this already prevent a user in tenant A from reading tenant B's orders?

**Answer:** **no**. The `user` role only describes broad permission and must be enforced by the security runtime. The service must obtain the actual tenant from the trusted principal and query **within the authenticated scope**, combined with owner/ACL checks; test with two tenants and verify the 404/403 policy.

## 12. Checklist and Official References

- [ ] Understand that **Jakarta REST is the current specification name** and JAX-RS is the historical name still in use.
- [ ] Distinguish the **API spec** from **implementations (Jersey/RESTEasy/CXF)** and the **server/container**.
- [ ] Choose the right namespace (`javax.ws.rs` vs `jakarta.ws.rs`) for the deployment version.
- [ ] Have a compatible runtime and JSON provider; do not add only the API JAR.
- [ ] Resources have proper URIs/methods, `@Consumes`/`@Produces`, and response status/Location.
- [ ] Use `ExceptionMapper`, filters, and validation for their proper roles; do not leak internals.
- [ ] Enforce authorization in the runtime **and** service/resource scope; include cross-tenant tests.
- [ ] Choose explicitly between **Spring MVC and Jersey** in Spring Boot; do not register duplicate routes.
- [ ] Test over real HTTP, including 201/404/409/415/406, auth, idempotency, and concurrency.
- [ ] OpenAPI contract documents requests/responses/errors/security; do not assume JAX-RS generates it automatically.

**Official sources:** [Jakarta REST Catalog](https://jakarta.ee/specifications/restful-ws/), [Jakarta REST 3.0 specification](https://jakarta.ee/specifications/restful-ws/3.0/jakarta-restful-ws-spec-3.0.html), [Jakarta REST 3.1](https://jakarta.ee/specifications/restful-ws/3.1/), [Jakarta REST 4.0 API](https://jakarta.ee/specifications/restful-ws/4.0/apidocs/), [Spring Boot 3.5 — JAX-RS and Jersey](https://docs.spring.io/spring-boot/3.5/reference/web/servlet.html), [RFC 9110 HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 Problem Details](https://www.rfc-editor.org/rfc/rfc9457).

**Conclusion:** **JAX-RS** and **Jakarta RESTful Web Services** are the historical and modern names of the same **Java REST API specification** family. The namespace shift from `javax.ws.rs` to `jakarta.ws.rs` is a critical upgrade boundary; Jersey, RESTEasy, and CXF are implementations executing the specification. Choose the right runtime, model HTTP clearly, enforce per-resource authorization, and test **on the real HTTP path** to build reliable REST APIs.
