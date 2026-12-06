# Distinguishing the Specification API from Jersey, RESTEasy, or Other Runtimes

## 1. Scenario: Same `@Path`, Different Runtime Environments

A Java team writes an order resource using `@Path`, `@GET`, `@POST`, `@Consumes`, and `@Produces`. The application runs on a server using Jersey; when moved to WildFly/RESTEasy or another integration framework, the resource code still looks valid, yet JSON responses, provider registration, dependency injection, or error responses behave differently.

The problem usually is not REST or HTTP: the team conflated the **API contract**, the **Jakarta REST programming specification**, and the **concrete execution runtime**. Importing the same `jakarta.ws.rs.*` package only shows the code uses a standard API; it does not install an HTTP server, JSON provider, dependency injection, security, or OpenAPI.

This lesson belongs to the **Jakarta REST** chapter of the `INTEGRATION_API_REST` module: resource, URI, HTTP method/status, and data contract design, alongside pagination, caching, idempotency, OpenAPI, authentication/authorization, errors, and Java API testing. After this lesson, learners can:

- Separate the responsibilities of the **Jakarta REST specification/API**, implementations such as **Jersey/RESTEasy**, and the **host/container**.
- Write resources and providers against the standard API without coupling business logic to implementation classes.
- Recognize capabilities that are **not included automatically**: JSON codecs, CDI, Bean Validation, security, Servlet, OpenAPI, and server runtime.
- Choose compatible dependencies and namespaces; verify with HTTP contract tests when switching runtimes.
- Compare Jakarta REST with Spring MVC accurately: **two distinct API models**, even though both serve REST over HTTP.

## 2. Three Layers to Separate

```mermaid
flowchart TB
    C["HTTP client: method, URI, headers, body"] --> H["Host: Servlet container / application server / embedded HTTP server"]
    H --> R["Jakarta REST implementation: Jersey, RESTEasy, CXF..."]
    R --> API["Application resources / providers written with jakarta.ws.rs.*"]
    API --> S["Domain service + database / broker"]
    J["Jakarta REST specification/API: interfaces, annotations, rules"] -. "defines contract" .-> R
    J -. "defines contract" .-> API
```

| Layer | Role | Examples |
| --- | --- | --- |
| **Jakarta REST specification** | Defines portable annotations, interfaces, request/response processing, and extension points | `@Path`, `@GET`, `Response`, `ExceptionMapper`, `ContainerRequestFilter`, Client API |
| **API artifact** | Provides Java types to **compile** the application against the specification | `jakarta.ws.rs-api`, package `jakarta.ws.rs.*` |
| **Implementation** | Performs routing, binding, filters, converters, client engine, etc. per spec | Jersey, RESTEasy, Apache CXF |
| **Host/runtime** | Listens for HTTP, manages deployment, threads, TLS, Servlet, or app integration | Jakarta EE server, Servlet container, standalone/embedded runtime |
| **Application** | Defines resources, domain rules, persistence, ACLs, and concrete API contract | `OrdersResource`, `OrderService`, JWT policy |

An implementation may integrate tightly with a host or framework, but **never mistake the host name for the specification name**. Jersey is a Jakarta REST implementation; RESTEasy is also a family of implementations with different integration modes. A Jakarta EE application server may ship with an implementation; a plain Servlet container may require installing and registering one.

### Common Mistakes

```text
Adding dependency jakarta.ws.rs-api
    ≠ server automatically listens on port 8080
    ≠ JSON automatically serializes every POJO/record
    ≠ CDI @Inject always works
    ≠ @RolesAllowed is always enforced
    ≠ endpoints automatically appear in OpenAPI
```

To know whether a feature works, ask: **which specification defines it, which library/provider supplies it, which host activates it, and has it been tested on the target runtime?**

## 3. JAX-RS, Jakarta REST, and the `javax`/`jakarta` Namespace

The historical name **JAX-RS** is often used to refer to the Java RESTful Web Services specification. In the newer Jakarta EE generation, the API uses the `jakarta.ws.rs` namespace and is called **Jakarta RESTful Web Services** or **Jakarta REST**.

```java
// Code using Jakarta namespace:
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.core.Response;

// Legacy JAX-RS code may still import:
// javax.ws.rs.GET
// javax.ws.rs.Path
```

`javax.ws.rs.*` and `jakarta.ws.rs.*` are **two distinct Java types**: the compiler and runtime do not treat them as equivalent. Changing the API JAR without aligning the implementation version, providers, and integration libraries causes linkage errors, `ClassNotFound`, unrecognized annotations, or failed deployments.

| When Checking Dependencies | Questions to Answer |
| --- | --- |
| API version | Which Jakarta REST version does the module use? Package `jakarta` or `javax`? |
| Jersey/RESTEasy/CXF | Does the implementation version actually match the API namespace and host? |
| JSON provider | Is Jackson/JSON-B integration registered and on the same namespace? |
| CDI/Validation | Does the runtime support the needed Jakarta Inject/CDI/Validation version? |
| Servlet/server | Does the host supply the required Jakarta APIs, or must the app package them? |
| Duplicate libs | Are API/implementation JARs accidentally packaged over ones already provided by the server? |

For example, a module **provided by a Jakarta EE host** may declare the API for compile time only:

```xml
<dependency>
  <groupId>jakarta.ws.rs</groupId>
  <artifactId>jakarta.ws.rs-api</artifactId>
  <version>3.1.0</version>
  <scope>provided</scope>
</dependency>
```

The version is only an **illustrative example**; choose one that matches the deployment platform. `provided` tells the build tool not to bundle this JAR like a normal dependency—it **does not mean** every server already includes Jakarta REST. In a standalone app or plain Servlet container, you must include an implementation/runtime and matching dependency set. Never try to "fix a missing runtime" merely by changing the API JAR scope.

## 4. What the Jakarta REST Specification Actually Provides

Key standard capabilities:

| Group | Typical API/Annotations | Meaning |
| --- | --- | --- |
| Resource routing | `@Path`, `@GET`, `@POST`, `@PUT`, `@DELETE`, `@PATCH` when supported by the API | Maps URIs and HTTP methods to Java resource methods |
| Negotiation | `@Consumes`, `@Produces`, `MediaType` | Selects request/response representations; relates to 415/406 |
| HTTP parameters | `@PathParam`, `@QueryParam`, `@HeaderParam`, `@CookieParam` | Reads data from URI, headers, cookies |
| Context | `@Context`, `UriInfo`, `Request`, `SecurityContext` | Request info and related resources |
| Response | `Response`, `Response.Status`, `EntityTag`, `CacheControl` | Builds status/headers/body per contract |
| Extension | `@Provider`, `ExceptionMapper`, `MessageBodyReader/Writer` | Customizes data conversion and error mapping |
| Pipeline hooks | `ContainerRequestFilter`, `ContainerResponseFilter`, interceptors | HTTP processing before/after resource or body I/O |
| Client | `ClientBuilder`, `Client`, `WebTarget`, `Invocation` | Makes HTTP calls from Java via Jakarta REST Client API |
| Async/streaming | `AsyncResponse`, `CompletionStage`, and version-appropriate SSE APIs | Async programming model; not end-to-end non-blocking by default |

**Not included by a Jakarta REST API dependency alone:** persistence/JPA rules, JWT verifiers, Bean Validation providers, transactions, custom JSON serializers, OpenAPI generators, TLS listeners, thread pools, metrics, message brokers. Some are separate Jakarta EE specifications; others belong to the implementation or application.

### HTTP Remains the Foundational Contract

```http
GET /api/orders/ord-42 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v8"
Cache-Control: private, no-store

{"id":"ord-42","state":"CONFIRMED"}
```

Status `200`, the `ETag` header, and JSON belong to the **wire contract**. Jakarta REST provides the programming model to build the response; Jersey/RESTEasy/the host handle networking and provider selection. Clients should never need to know whether an `OrdersResource` class or which framework sits behind it.

## 5. Java Resources Using the Jakarta REST API

An order-management example using a Jakarta REST resource, Jakarta Inject/CDI when supported by the runtime, and a separate domain service. In Servlet-style apps, `@ApplicationPath` sets the base path:

```java
import jakarta.ws.rs.ApplicationPath;
import jakarta.ws.rs.core.Application;

@ApplicationPath("/api")
public class OrdersApplication extends Application {}
```

Resource:

```java
import jakarta.inject.Inject;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;

@Path("/orders")
@Produces(MediaType.APPLICATION_JSON)
public class OrdersResource {
    @Inject OrderService service; // requires appropriate CDI/injection integration

    @GET
    @Path("/{id}")
    public Response get(
            @PathParam("id") String id,
            @Context SecurityContext security) {
        OrderView order = service.getAuthorized(id, security);
        return Response.ok(order)
            .tag(new EntityTag(order.getVersionTag()))
            .header("Cache-Control", "private, no-store")
            .build();
    }

    @POST
    @Consumes(MediaType.APPLICATION_JSON)
    public Response create(
            CreateOrderRequest request,
            @Context UriInfo uriInfo,
            @Context SecurityContext security) {
        OrderView created = service.createAuthorized(request, security);
        URI uri = uriInfo.getAbsolutePathBuilder()
            .path(created.getId()).build();
        return Response.created(uri)
            .entity(created)
            .build();
    }
}
```

The `OrderView`/`CreateOrderRequest` DTOs, `OrderService`, and persistence are lesson abstractions; implement them as Java Beans with constructors/getters compatible with your JSON provider. `getVersionTag()` in the example returns an ETag token computed from the **identified representation**, not an unvalidated free-form string. `OrderService` is responsible for owner/tenant authorization, business validation, and atomicity; `SecurityContext` only supplies the caller context from the configured security mechanism.

**HTTP Flow:**

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{"productId":"p-7","quantity":2}

HTTP/1.1 201 Created
Location: https://api.example.test/api/orders/ord-42
Content-Type: application/json

{"id":"ord-42","state":"CREATED"}
```

`Response.created(uri)` produces 201 and Location; it **does not** guarantee the service committed the transaction or that the resource is truly durable, so persistence must succeed before returning 201. For POSTs with retry risk of duplicate writes, add `Idempotency-Key` per the application contract, a unique constraint, and a service transaction; Jakarta REST **does not provide idempotency automatically**.

`UriInfo.getAbsolutePathBuilder()` is convenient for building request-relative URIs, but behind a reverse proxy you must configure trusted forwarded headers/hosts. Never use an unverified `Host` header to issue signed links or redirect to an attacker-controlled origin.

## 6. Standardized Parts vs. Provider-Dependent Parts

The most surprising difference when switching from Jersey to RESTEasy is often **JSON serialization**. Jakarta REST defines `MessageBodyReader<T>` and `MessageBodyWriter<T>` along with a provider-selection algorithm; an implementation and host may integrate Jackson, JSON-B, or another provider. Two providers can differ on:

- Field naming/timestamp/time zone formats, enum handling, nulls, and unknown properties.
- Which POJO constructors/getters are supported, Java records, polymorphism, collections, and generics.
- Behavior on validation/parse errors; status codes and error bodies can drift from the contract if unspecified.
- Which serializer is chosen when `@Produces`/`@Consumes` matches multiple media types.

A resource declaring:

```java
@GET
@Path("/{id}")
@Produces(MediaType.APPLICATION_JSON)
public OrderView get(@PathParam("id") String id) {
    return service.find(id);
}
```

**is no guarantee that any runtime with only the Jakarta REST API JAR knows how to convert every `OrderView` to JSON**. You must supply the right provider, register/configure it, and test it. Jakarta REST governs the **body provider selection mechanism**, not a single universal POJO-to-JSON mapping algorithm across all implementations.

### Custom Provider Sketch

A standard extension can be declared as:

```java
@Provider
@Produces("application/problem+json")
public final class ProblemWriter
        implements MessageBodyWriter<ApiProblem> {
    // isWriteable(...) recognizes ApiProblem.
    // writeTo(...) serializes bytes with the right media type.
    // Implement body/headers/stream and provider priority per spec.
}
```

This is an **interface sketch**, not a compilable class because all required methods are not implemented. It illustrates a standard extension point; auto-discovery vs. explicit registration, provider priority, and runtime configuration must be tested. For regular JSON, prefer reusing the application's chosen provider rather than running two serializers with conflicting policies.

## 7. Jersey, RESTEasy, and Other Runtimes

| Technology | Nature | What to Verify |
| --- | --- | --- |
| **Jersey** | Jakarta REST implementation; Servlet/standalone depending on config | Namespace, JSON module, resource discovery, HK2/CDI |
| **RESTEasy** | Family of Jakarta REST implementations integrated into multiple hosts/stacks | Classic vs. reactive integrations, providers, DI, async |
| **Apache CXF** | Web service framework with a Jakarta REST module | Transports, providers, and compatible versions |
| **Jakarta EE server** | Host integrating REST/DI/JSON/Validation per profile | Actual implementation, classloading, provided dependencies |
| **Servlet container** | Servlet host, not a Jakarta REST implementation itself | Must add runtime and register application/servlet |
| **Spring MVC/WebFlux** | Spring web framework with its own programming API | `@GetMapping`/Reactor are not `@Path`/Jakarta REST runtime |

**Do not equate host name with implementation.** A Quarkus app does not necessarily use the same RESTEasy stack as a WildFly app. Nor does Jersey use the same JSON provider or DI on every host by default. For portability, prefer resources using `jakarta.ws.rs.*` and isolate bootstrap, registration, transport, and **vendor extensions** such as Jersey `ResourceConfig` or RESTEasy configuration. Vendor APIs can be useful, but require review when changing runtimes.

## 8. Bootstrap and CDI Depend on the Runtime Environment

`@ApplicationPath("/api")` and `@Path("/orders")` map to `/api/orders` when the host is properly configured, **but `new OrdersApplication()` does not open an HTTP port on its own**.

- **Jakarta EE server:** may already supply the implementation, discovery, and Jakarta CDI/JSON/Validation per profile.
- **Servlet container + Jersey/RESTEasy:** requires an integration module, servlet/bootstrap config, and matching providers.
- **Standalone:** the concrete runtime manages the listener, TLS, thread pools, shutdown, and wiring.
- **Switching implementations:** audit route roots, context paths, provider registration, and injection mechanisms.

`@Inject` belongs to the Jakarta Inject/CDI ecosystem; it works only with proper integration. Resource scope and lifecycle can change across deployments, so never store `UriInfo`, `SecurityContext`, or user data in shared mutable instance fields. Without CDI, wire dependencies using the host's supported mechanism instead of falling back to static mutable state.

## 9. The HTTP Contract Is the Portability Criterion

| Scenario | Behavior to Preserve After Switching Runtimes |
| --- | --- |
| Valid GET order | 200 JSON, right fields, Content-Type, ETag |
| POST create order | 201 + Location pointing to committed resource |
| GET not found | Safe 404/Problem Details |
| Unsupported method | 405 + appropriate Allow |
| No representation matching Accept | 406 Not Acceptable |
| Request with wrong Content-Type | 415 Unsupported Media Type |
| Malformed JSON or validation failure | 400/422 per error policy |
| Unauthorized/forbidden caller | 401/403/404 per tenant policy |
| Conditional GET matching ETag | 304 if endpoint implements preconditions |

Routing, content negotiation, and response APIs follow standard rules, yet different serializers can alter nulls, enums, timestamps, and ETags; different provider selection or exception mapping can alter 400/406/415. **Unit tests checking that a Java method returns the same DTO do not prove equivalent HTTP responses.** Lock down the contract on status, headers, JSON body, and side effects, then run tests against both implementations.

## 10. ExceptionMapper and Filters Are Standard APIs

Jakarta REST defines `ExceptionMapper<E>`, `ContainerRequestFilter`, and `ContainerResponseFilter`; **error and security policies belong to the application**. Example mapper:

```java
@Provider
public class OrderNotFoundMapper
        implements ExceptionMapper<OrderNotFoundException> {
    @Override
    public Response toResponse(OrderNotFoundException ex) {
        ApiProblem body = new ApiProblem(
            "https://api.example.test/problems/order-not-found",
            "Order not found", 404, "order.not_found");
        return Response.status(Response.Status.NOT_FOUND)
            .type("application/problem+json")
            .header("Cache-Control", "no-store")
            .entity(body).build();
    }
}
```

`ApiProblem` is an RFC 9457 DTO with a `code` extension; it needs a JSON provider supporting `application/problem+json`. `@Provider` marks the extension, while discovery/registration must be verified. Do not use `ExceptionMapper<Throwable>` to turn every DB error into 400, and never leak stack traces, SQL, or tokens into responses.

A request filter for correlation IDs:

```java
@Provider
public class CorrelationFilter implements ContainerRequestFilter {
    @Override
    public void filter(ContainerRequestContext ctx) {
        String id = validateOrGenerateId(
            ctx.getHeaderString("X-Request-ID"));
        ctx.setProperty("requestId", id);
    }
}
```

Helpers and imports belong to the project. A separate response filter is needed to return the ID header. Restrict ID characters/length to prevent log injection; a request filter **does not by itself turn an Authorization header into a valid principal**. Providers, filter ordering, and body readers/writers may behave differently under Jersey vs. RESTEasy configs; test media types, headers, and security at the HTTP boundary.

## 11. Validation and Security Belong to Other Integration Specifications

A resource may have:

```java
@POST
@Consumes(MediaType.APPLICATION_JSON)
public Response create(@Valid CreateOrderRequest request) {
    // ...
}
```

`@Valid` belongs to **Jakarta Validation**, not the Jakarta REST API. Annotations on DTOs and automatic validation during resource invocation depend on whether the host integrates Jakarta Validation and a suitable provider. Adding only `jakarta.validation-api` without an implementation/integration may not behave as expected. Test required fields, nulls, negative numbers, and error messages on the real runtime.

Distinguish three kinds of checks:

1. **Transport/representation:** can JSON be parsed, is Content-Type right, are fields present, does it match the schema?
2. **Security:** is the caller authenticated and allowed to view/modify `orderId` in this tenant?
3. **Domain:** is the order already paid/cancelled, can its state transition under business rules?

`SecurityContext` does not perform object-level checks on its own: `security.isUserInRole("ORDER_EDITOR")` only checks a role per integration and **does not replace** `owner/tenant authorization` for a specific resource. Never trust a client-supplied `tenantId` in the body; extract it from verified principal/claims and compare against persisted metadata.

If using `@RolesAllowed` from Jakarta Annotations, verify that the runtime/security integration **enforces** it rather than just letting the compiler accept the import. With RESTEasy and Jersey, auth/token hooks, request context, CDI interceptors, and server permissions may be wired differently. Test denial paths on a real deployment.

**CORS is not authorization.** When switching runtimes, CORS filters may change position or handle `OPTIONS` preflight differently; verify browser origins, `Vary: Origin`, credentials, and allowed methods. APIs using bearer tokens must also prevent token leakage through logs or redirects.

## 12. Async and the Jakarta REST Client API

Jakarta REST provides async mechanisms like `CompletionStage<Response>` and `@Suspended AsyncResponse` depending on version. They **do not turn JDBC, JSON serialization, or socket output into non-blocking operations**.

```java
@GET
@Path("/{id}/status")
public CompletionStage<Response> status(
        @PathParam("id") String id,
        @Context SecurityContext context) {
    String tenant = requireTenant(context);
    return orderService.fetchStatusAsync(tenant, id)
        .thenApply(value -> Response.ok(value).build());
}
```

The example is a resource method using project services/helpers. Timeouts, error mapping, and cancellation are still needed; callbacks on another thread do not carry `ThreadLocal` security contexts by default. `CompletableFuture.supplyAsync(blockingJdbcCall)` merely shifts blocking work onto a pool. Jersey, RESTEasy, and reactive integrations use different async I/O and thread pools: to understand slow-client resilience, **measure buffers, threads, and stream lifecycles**.

Jakarta REST also provides a **Client API**, independent of which server runtime is used:

```java
Client client = ClientBuilder.newClient();
try {
    WebTarget target = client.target("https://api.example.test")
        .path("api/orders/{id}").resolveTemplate("id", "ord-42");
    try (Response response = target.request(
            MediaType.APPLICATION_JSON_TYPE).get()) {
        if (response.getStatus() == 200) {
            processJson(response.readEntity(String.class));
        } else {
            handleHttpStatus(response.getStatus());
        }
    }
} finally {
    client.close();
}
```

The HTTP engine, connection pool, TLS, timeouts, and redirect behavior depend on the implementation/config. Do not instantiate a new `Client` per request under high load; do not forward tokens to foreign origins on redirect; `readEntity(String.class)` is not JSON-schema validation.

## 13. OpenAPI Is a Separate Contract, Not Included by Using @Path

Jakarta REST defines how resource methods map to HTTP. **OpenAPI is how the HTTP contract is described** for clients and tooling, not part of the Jakarta REST API JAR. One runtime may use MicroProfile OpenAPI, a vendor extension, or annotation-based spec generation; another runtime may require separate plugins/dependencies.

OpenAPI 3.0.3 excerpt for the illustrative API:

```yaml
openapi: 3.0.3
info: { title: Orders API, version: 1.0.0 }
paths:
  /api/orders/{id}:
    get:
      summary: Get an authorized order
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Valid order data
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '401': { description: Unauthenticated }
        '403': { description: Insufficient permissions }
        '404': { description: Not found or cannot be disclosed }
components:
  schemas:
    Order:
      type: object
      required: [id, state]
      properties:
        id: { type: string }
        state: { type: string, enum: [CREATED, CONFIRMED, CANCELLED] }
```

A real application needs security schemes, POST responses, cache/ETag, Problem Details, pagination/idempotency, and concrete constraints. **Do not assume** an OpenAPI generator scanning `@GET` will know business 409 states, owner permissions, ETags, or serializer nullability. Review the spec as an independent contract.

## 14. Testing Portability: Comparing the HTTP Contract on Two Runtimes

To prove "Jakarta REST code runs on both Jersey and RESTEasy", running unit tests against the resource class is **not enough**. Start both deployments (or both supported implementation configs) and run the **same suite of HTTP contract tests** against both base URLs. This uncovers real codec, routing, security, filter, and exception-mapper issues.

### Implementation-Independent JUnit + Java HttpClient

```java
@Test
void getOrderHasPortableHttpContract() throws Exception {
    URI url = URI.create(baseUri + "/api/orders/ord-42");
    HttpRequest request = HttpRequest.newBuilder(url)
        .header("Accept", "application/json")
        .header("Authorization", "Bearer " + testToken)
        .GET().build();

    HttpResponse<String> response = HttpClient.newHttpClient()
        .send(request, HttpResponse.BodyHandlers.ofString());

    assertEquals(200, response.statusCode());
    assertTrue(response.headers()
        .firstValue("Content-Type").orElse("")
        .startsWith("application/json"));
    assertEquals("ord-42", parseJson(response.body()).get("id"));
    assertEquals("CONFIRMED", parseJson(response.body()).get("state"));
}
```

`baseUri`/`testToken`, the order fixture, and `parseJson` belong to the test harness; never hardcode real credentials. Run **this same test** against Jersey and then RESTEasy and compare parsed JSON fields rather than whitespace or property order. When the API returns an ETag, test caching/conditional GET and consistency with the chosen representation serializer.

### Minimum Matrix

| Scenario | Expectation Across Every Runtime |
| --- | --- |
| Valid GET JSON | 200, right fields/formats, Content-Type |
| Valid POST | 201, Location pointing to committed resource |
| GET nonexistent | 404 with stable error code, no stack-trace leak |
| Wrong Content-Type / Accept | 415 / 406 per contract |
| Malformed JSON, missing required field | 400/422 per published error policy |
| Caller missing token or wrong tenant | 401/403/404 per same security policy |
| GET matching ETag | 304 if endpoint supports conditional GET |
| POST retry with same idempotency key | Single resource, no duplicate side effects |
| Concurrent requests | Service transaction/ACL does not diverge across deployments |
| Filters/providers | Accurate correlation ID, headers, and error media type |

Implementation-specific JAX-RS/Jakarta REST unit tests can use the implementation's test utilities, but they **do not replace** external HTTP tests. For packaged servers, include smoke tests on real deployments with security and database fixtures; in-memory resource tests can skip filters, Servlet wiring, or CDI used in production.

## 15. Controlled Migration Process: Jersey ↔ RESTEasy

1. **Inventory:** identify `javax`/`jakarta` namespaces, API version, runtime/host, resources/providers/filters, JSON engine, Bean Validation, security integration, and vendor-specific extensions.
2. **Lock down HTTP contract:** capture fixtures for status, headers, JSON, ETag, query/pagination, errors, auth, idempotency; run a baseline on the old runtime.
3. **Isolate vendor code:** move bootstrap/config and custom Jersey/RESTEasy classes behind adapters; domain services depend only on application abstractions.
4. **Swap implementation within the same version family:** update dependencies, classloading/`provided` scope, resource discovery, CDI/JSON providers, and servlet routes; never mix `javax` and `jakarta`.
5. **Run contract tests and negative security tests:** pay special attention to 401/403/404, request validation, Problem Details, and enum/date/null/unknown-field cases.
6. **Verify operations:** thread pools, streaming/file downloads, connections/timeouts, CPU/heap, metrics, proxy/TLS/CORS, and `Location` generation.
7. **Roll out gradually:** canary deploy, compare errors/latency, and maintain rollback to the old runtime without breaking DB schemas or the API contract.

Never treat "compiles cleanly" as the sole cutover criterion. Default serialization changes can break older SDKs even when responses remain 200. If the new runtime lacks a mandatory capability, keep a compatibility adapter or reconsider the technology choice; never silently alter the HTTP contract just to make tests pass.

## 16. Practice Assignment and Self-Assessment

**Prompt:** An orders API using `@Path("/orders")` on `jakarta.ws.rs.*` currently runs on Jersey/Jackson; migrate to RESTEasy/another host so mobile clients observe no difference. Each order belongs to a tenant, supporting GET/POST plus ETag/Idempotency-Key.

**Deliverables:**

1. **Diagram:** Jakarta REST API, Jersey/RESTEasy implementation, host, CDI, JSON provider, and domain service; classify each annotation/dependency.
2. **Resource:** implement order GET and POST create in Jakarta REST; POST returns 201 + Location only after persistence; add an operation with `If-Match` where needed for concurrency control.
3. **Providers/security:** `ExceptionMapper` returning Problem Details, owner/tenant authorization, validation, and JSON configuration free of arbitrary vendor lock-in.
4. **Dependency plan:** `javax`/`jakarta` namespaces, API JAR, host-provided libraries, JSON/Validation/DI modules, resource discovery, and vendor adapters.
5. **Contract tests:** run the same fixtures on both runtimes: 200/201/404/406/415, JSON null/date/enum, unauthorized, cross-tenant, ETag, invalid request, and POST retry.
6. **Rollout:** canary plan, latency/error monitoring, and rollback if the wire contract diverges.

**Rubric:** three-layer spec/implementation/host separation 25; HTTP resources 20; DI/providers/validation 20; security/idempotency 20; contract tests/rollout 15.

**Self-Check:**

- Does adding `jakarta.ws.rs-api` open a port or provide JSON/CDI automatically?
- How do Jersey/RESTEasy differ from a Servlet container?
- Why does `@Produces(application/json)` not guarantee a specific JSON serializer?
- Are `javax.ws.rs` and `jakarta.ws.rs` binary-compatible?
- Where does enforcement for `@Valid`, `@Inject`, and `@RolesAllowed` come from?
- Why does holding role `ORDER_EDITOR` not prove permission to modify another tenant's order?
- Does `CompletionStage` make JDBC non-blocking?
- What must be verified beyond compilation and resource unit tests when switching runtimes?

**Key Takeaways:** Jakarta REST is the **specification API**; Jersey/RESTEasy/CXF are **implementations**; the server/container is the **execution environment**. Coding to `jakarta.ws.rs.*` reduces vendor lock-in, but JSON providers, CDI/Validation, security, bootstrap, and extensions still require configuration and verification. The **HTTP contract on the wire**, tested across both runtimes, is the decisive measure of compatibility.
