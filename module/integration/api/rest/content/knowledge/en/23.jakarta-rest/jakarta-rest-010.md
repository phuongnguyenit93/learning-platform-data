# Deployment Configuration, Dependencies, and the jakarta Namespace

## 1. Objectives and Real-World Problem

In the **INTEGRATION_API_REST** module, designing resources, URIs, HTTP methods, status codes, data contracts, and security is only half the work. For a Java REST API to actually run, you need the **right namespace**, **right dependencies**, and **right deployment runtime**.

A resource using **@Path("/products")** and **@GET** can compile cleanly yet return **404** when called because:

- The app depends only on **jakarta.ws.rs-api**, with no implementation handling requests.
- The WAR runs on a **servlet-only container** that does not ship Jakarta REST.
- Source code imports **javax.ws.rs.Path** while the REST runtime recognizes only **jakarta.ws.rs.Path**.
- The public path omits the **context root** or **ApplicationPath**.
- The JSON provider, dependency injection, or security integration is not installed as expected.

This lesson belongs to the **Jakarta REST** chapter, illustrating **Jakarta REST 3.1 / Jakarta EE 10**, Java 17, and Maven; external library versions are compatibility examples rather than claims of being the latest releases.

After this lesson, you will be able to:

1. Distinguish the **Jakarta REST API** specification, runtime implementation, servlet/HTTP container, CDI, and JSON provider.
2. Migrate **javax.ws.rs** to **jakarta.ws.rs** within the matching generation, avoiding mixed classpaths.
3. Package and run a **WAR on a Jakarta EE server**, **standalone Jersey**, or **Spring Boot + Jersey**.
4. Configure base URIs, JSON serialization, authentication/authorization, errors, and OpenAPI.
5. Verify via HTTP checks, dependency graphs, integration tests, and troubleshooting.
6. Complete a practice assignment deploying a resource-oriented API.

## 2. Jakarta REST Is a Specification, Not a Server

Jakarta REST (formerly JAX-RS) defines annotations and APIs:

~~~java
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;

@Path("/health")
public class HealthResource {
    @GET
    @Produces(MediaType.TEXT_PLAIN)
    public String health() {
        return "ok";
    }
}
~~~

This code **does not open an HTTP port on its own**. An implementation like **Jersey** or **RESTEasy** must register routes, instantiate resources, and provide request/response processing.

| Component | Function |
| --- | --- |
| **jakarta.ws.rs-api** | Contains `@Path`, `@GET`, `Response`, `Application`, etc. for compilation |
| **REST implementation** | Routes HTTP, binds parameters, runs exception mappers and providers |
| **HTTP runtime** | Servlet container, Jakarta EE server, Grizzly, etc. accepting connections |
| **JSON provider** | Converts JSON ↔ DTOs via integrated JSON-B/Jackson |
| **DI** | CDI, HK2, or Spring injection managing services |
| **Security** | Container/JWT/OIDC filters, roles, tenant, and resource permissions |
| **Build artifact** | WAR or executable JAR with complete dependencies |

~~~mermaid
flowchart LR
    C[Client] --> P[Proxy/Gateway]
    P --> H[HTTP Runtime]
    H --> R[Jakarta REST Implementation]
    R --> A[Resource @Path]
    A --> S[Domain Service]
    S --> DB[(DB)]
    R --> M[JSON + Exception Providers]
~~~

**The API JAR is not the implementation JAR.** Having annotations compile does not mean the server knows how to invoke methods. Nor does the framework decide whether GET has side effects, whether POST returns 201/Location accurately, or whether a user has access to a resource.

## 3. Namespace javax → jakarta: A Major Migration Source of Bugs

| Generation | REST Package | Meaning |
| --- | --- | --- |
| Legacy Java EE / JAX-RS | **javax.ws.rs.\*** | Previous-generation code and runtime |
| Jakarta EE 8 | Most APIs still **javax.\*** | Brand renamed, packages not yet moved |
| Jakarta EE 9 / Jakarta REST 3.0 | **jakarta.ws.rs.\*** | Namespace transition milestone |
| Jakarta EE 10 / Jakarta REST 3.1 | **jakarta.ws.rs.\*** | Example context of this lesson |

Update related imports:

~~~java
// Legacy: Java EE / JAX-RS
import javax.ws.rs.GET;
import javax.ws.rs.Path;
import javax.ws.rs.core.Response;

// Modern: Jakarta REST 3.x
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.core.Response;
~~~

Other enterprise APIs shifted along the same generation:

~~~java
import jakarta.servlet.Filter;
import jakarta.persistence.Entity;
import jakarta.validation.Valid;
import jakarta.inject.Inject;
import jakarta.annotation.security.RolesAllowed;
~~~

**Do not replace every `javax.*` with `jakarta.*`.** **javax.crypto** and **javax.net.ssl** belong to the JDK and remain unchanged. Check each API's specification before rewriting packages.

### 3.1. Why Adding Both API JARs Does Not Fix Anything

**javax.ws.rs.Path** and **jakarta.ws.rs.Path** are **two distinct annotation types**. A Jakarta REST 3.x runtime will not register resources bearing legacy `javax` annotations by default. Mixing libraries causes **NoClassDefFoundError, NoSuchMethodError, LinkageError**, or 404 routes because annotations go unscanned.

Never add **javax.ws.rs-api** and **jakarta.ws.rs-api** side by side hoping Java bridges them. Inspect the dependency tree, migrate sources, and pick one compatible implementation stack; if legacy code must keep running, use a legacy runtime or a tested migration/adapter boundary.

## 4. Choose the Deployment Model Before Choosing Dependencies

| Runtime Mode | Artifact | Where the REST Runtime Comes From |
| --- | --- | --- |
| **Jakarta EE 10 server** | WAR | Server provides REST implementation, CDI, and platform APIs |
| **Servlet-only container** | WAR | App must package compatible Jersey/RESTEasy |
| **Java SE + Jersey/Grizzly** | Java app/JAR | App packages Jersey, HTTP container, and JSON provider |
| **Spring Boot + Spring MVC** | JAR/WAR | Spring MVC; **not Jakarta REST automatically** |
| **Spring Boot + Jersey** | JAR/WAR | `spring-boot-starter-jersey` and Jersey runtime |

On a **Jakarta EE application server**, REST API dependencies are usually Maven **`provided`** because the server supplies them. In **standalone/servlet-only** deployments, the app must include the runtime implementation. With Spring Boot, use **@RestController/@GetMapping** if choosing Spring MVC, or **@Path/@GET** if genuinely integrating Jersey.

**Never start by copying a `pom.xml` from a different runtime.** Differences in dependency scope, JSON providers, servlet versions, and CDI can make code compile cleanly yet fail on deployment.

## 5. Maven WAR on a Jakarta EE 10 Server

Example Java 17 project packaged as **WAR**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>catalog-api</artifactId>
  <version>1.0.0</version>
  <packaging>war</packaging>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>jakarta.platform</groupId>
      <artifactId>jakarta.jakartaee-web-api</artifactId>
      <version>10.0.0</version>
      <scope>provided</scope>
    </dependency>
  </dependencies>
</project>
~~~

**provided**: APIs are visible at compile time while the WAR omits the API JAR; a compatible server must supply the runtime. This does not guarantee your target server runs the exact Jakarta EE version.

If you need only the Jakarta REST API at compile time rather than the entire Web Profile:

~~~xml
<dependency>
  <groupId>jakarta.ws.rs</groupId>
  <artifactId>jakarta.ws.rs-api</artifactId>
  <version>3.1.0</version>
  <scope>provided</scope>
</dependency>
~~~

**These two snippets are illustrative alternatives**, not both required at once. If resources also use CDI/JPA/Validation, include the matching APIs or an appropriate umbrella dependency.

**Deployment sequence:**

1. Pick a server genuinely compatible with **Jakarta EE 10 / Jakarta REST 3.1** and a supported JDK.
2. Build the WAR and verify packaged JARs do not mix `javax` REST with `jakarta` REST.
3. Deploy the WAR, confirm context root, and configure datasources, secrets, and security.
4. Verify REST resources register, the JSON provider works, and the health route responds.
5. Run smoke tests through the **same proxy/gateway** used in production.

With annotation-based configuration, `web.xml` is often unnecessary, though context path, DI, datasources, and security may still require server-specific configuration.

## 6. ApplicationPath, Resource Paths, and the Final URL

~~~java
import jakarta.ws.rs.ApplicationPath;
import jakarta.ws.rs.core.Application;

@ApplicationPath("/api")
public class RestApplication extends Application {
}
~~~

Resource:

~~~java
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;

@Path("/health")
public class HealthResource {
    @GET
    @Produces(MediaType.TEXT_PLAIN)
    public String get() {
        return "ok";
    }
}
~~~

If **catalog-api.war** deploys with context root **/catalog-api**, the HTTP path is typically:

~~~http
GET /catalog-api/api/health HTTP/1.1
Host: localhost:8080
Accept: text/plain
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

ok
~~~

**Full path = deployment context root + `@ApplicationPath` + class/method `@Path`.** Proxies may rewrite prefixes, so client-visible URLs can differ from paths reaching the servlet container. When debugging 404s, verify all three layers before editing `@Path`.

### 6.1. Realistic HTTP Resource

~~~java
@Path("/products")
@Produces(MediaType.APPLICATION_JSON)
public class ProductResource {

    @GET
    @Path("/{id}")
    public ProductDto get(@PathParam("id") UUID id) {
        return products.requireReadable(id);
    }

    @POST
    @Consumes(MediaType.APPLICATION_JSON)
    public Response create(
            ProductCreateRequest input, @Context UriInfo uri) {
        ProductDto created = products.createAuthorized(input);
        URI location = uri.getAbsolutePathBuilder()
            .path(created.id().toString()).build();
        return Response.created(location).entity(created).build();
    }
}
~~~

**This code is a skeleton**: add imports, DTOs, an injected service, and permission checks in the service. The REST framework does not verify whether the caller is authorized for the **id** in the URI.

- GET returns **200** and schema-compliant JSON.
- POST creating a resource returns **201 Created** with **Location**.
- When using **UriInfo** for absolute `Location`s, configure trusted forwarded headers at the proxy to avoid emitting internal hosts or trusting forged `Host` headers.

## 7. JSON Serialization and Providers

**@Produces(application/json)** declares the media type; it does not supply a serializer. Jakarta REST uses **MessageBodyReader/Writer** to map request/response entities; the server may integrate **JSON-B** or a **Jackson provider** depending on environment.

~~~java
public record ProductDto(
    UUID id, String sku, String name, long priceMinor) {}

public record ProductCreateRequest(
    String sku, String name, long priceMinor) {}
~~~

Verify:

- Does the active provider serialize/deserialize DTO **records**, enums, date-times, and nested objects properly?
- Is a provider registered for **application/json** on both requests and responses?
- Are JSON-B and Jackson mixed accidentally, shifting field names, nulls, or enums off contract?
- Client sends unsupported **Content-Type** → **415**; unsatisfiable **Accept** → **406**.
- Never bind JPA entities directly: input DTOs accept only allowed fields, while the service checks authorization and manages server-owned prices.

Merely having a **Jackson library** in Maven does not automatically register a Jakarta REST `MessageBodyWriter`. You need the matching provider integration, configured and tested on the real runtime.

## 8. Standalone Jersey and the Grizzly HTTP Container

When running on Java SE instead of a Jakarta EE server, you can use Jersey 3.1.x + Grizzly. Example with three dependencies aligned to one version (not claimed to be the latest):

~~~xml
<dependencies>
  <dependency>
    <groupId>org.glassfish.jersey.containers</groupId>
    <artifactId>jersey-container-grizzly2-http</artifactId>
    <version>3.1.5</version>
  </dependency>
  <dependency>
    <groupId>org.glassfish.jersey.inject</groupId>
    <artifactId>jersey-hk2</artifactId>
    <version>3.1.5</version>
  </dependency>
  <dependency>
    <groupId>org.glassfish.jersey.media</groupId>
    <artifactId>jersey-media-json-jackson</artifactId>
    <version>3.1.5</version>
  </dependency>
</dependencies>
~~~

Real projects should use the **Jersey BOM** and a supported version vetted for vulnerabilities and compatibility, avoiding mismatched versions across Jersey modules.

Bootstrap:

~~~java
import java.net.URI;
import org.glassfish.grizzly.http.server.HttpServer;
import org.glassfish.jersey.grizzly2.httpserver.GrizzlyHttpServerFactory;
import org.glassfish.jersey.jackson.JacksonFeature;
import org.glassfish.jersey.server.ResourceConfig;

public class Main {
    public static void main(String[] args) {
        ResourceConfig config = new ResourceConfig()
            .register(HealthResource.class)
            .register(JacksonFeature.class);

        HttpServer server =
            GrizzlyHttpServerFactory.createHttpServer(
                URI.create("http://localhost:8080/api/"), config);

        Runtime.getRuntime().addShutdownHook(
            new Thread(server::shutdownNow));
    }
}
~~~

In **standalone Grizzly**, the base URI comes from **createHttpServer**, with no WAR context root. The example URL is **http://localhost:8080/api/health**.

**HK2 is not automatically Jakarta CDI.** If resources used CDI `@Inject` on a Jakarta EE server, moving to standalone Jersey requires configuring an injection bridge or wiring dependencies using Jersey's supported mechanism. Packaged artifacts must include all runtime dependencies, not just application classes.

## 9. Spring Boot 3 and Jersey: Two Distinct Routing Models

Spring Boot 3 uses **jakarta.servlet**, **jakarta.validation**, and **jakarta.persistence**, yet standard **Spring MVC** controllers use their own annotations:

~~~java
@RestController
@RequestMapping("/api/products")
public class SpringProductController {
    @GetMapping("/{id}")
    public ResponseEntity<ProductDto> get(@PathVariable UUID id) {
        return ResponseEntity.ok(service.requireReadable(id));
    }
}
~~~

**@RestController/@GetMapping are not equivalent to @Path/@GET.** A project with only **spring-boot-starter-web** does not auto-register Jakarta REST resources.

### 9.1. Using Real Jakarta REST in Spring Boot

Integrate **Jersey**:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-jersey</artifactId>
</dependency>
~~~

Use the Spring Boot BOM/dependency management for your version; if using JSON-Jackson, confirm the matching integration module is on the classpath. Configure Jersey resources:

~~~java
@Configuration
public class JerseyConfiguration extends ResourceConfig {
    public JerseyConfiguration() {
        register(HealthResource.class);
    }
}
~~~

Configure the application path:

~~~yaml
spring:
  jersey:
    application-path: /api
server:
  servlet:
    context-path: /catalog
~~~

The expected path in this servlet deployment is **/catalog/api/health**, though you must verify servlet/filter registration and proxies in practice. Do not set **@ApplicationPath** in one place and `application-path` in another assuming they combine as hoped.

**Spring bean injection differs from CDI/HK2 injection.** Jersey resources must be managed/registered properly for your integration version; test constructor/service injection explicitly. If an application already runs cleanly on Spring MVC, there is no reason to switch to Jakarta REST merely because `javax.servlet` shifted to `jakarta.servlet`.

## 10. Dependency Injection and Lifecycle

In a Jakarta EE runtime supporting CDI:

~~~java
import jakarta.enterprise.context.RequestScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;

@Path("/inventory")
@RequestScoped
public class InventoryResource {
    @Inject
    InventoryService service;

    @GET
    public String summary() {
        return service.summary();
    }
}
~~~

Standalone Jersey with **HK2** does not include full Jakarta CDI by default; Spring Boot + Jersey requires the appropriate bridge/container integration. An **@Inject** annotation does not guarantee the service is instantiated or transactional proxies are applied.

Verify:

- **@RequestScoped** isolates per-request state where supported, while singleton services must be thread-safe.
- Never store **users, access tokens, or request-specific data** in mutable fields on a singleton resource.
- Never call **`new Service()`** manually and expect CDI transactional/security interceptors to run.
- Datasources, transaction managers, secret configs, and connection pools must be provisioned by the runtime.
- Injection, route registration, and JSON provider errors should fail fast at startup or in smoke tests, not wait for production traffic.

## 11. Authentication, Authorization, and Tenant Scope

Jakarta REST exposes **SecurityContext**, but does not validate JWTs itself. The container/filter/security integration must verify tokens and populate the principal.

~~~java
import jakarta.ws.rs.GET;
import jakarta.ws.rs.NotAuthorizedException;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.PathParam;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.Context;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.SecurityContext;

@Path("/orders")
@Produces(MediaType.APPLICATION_JSON)
public class OrdersResource {
    @Context
    SecurityContext security;

    @GET
    @Path("/{id}")
    public OrderView read(@PathParam("id") UUID id) {
        if (security.getUserPrincipal() == null) {
            throw new NotAuthorizedException("Bearer");
        }
        return orders.requireReadable(
            security.getUserPrincipal(), id);
    }
}
~~~

**orders** must be injected, and **requireReadable** must check access against ID, tenant, roles/scopes, and resource state. If the security integration has not populated `SecurityContext`, resource code cannot validate bearer tokens on its own.

| Control | Reason |
| --- | --- |
| TLS, JWT/OIDC validation | Verify signature, issuer, audience, expiry, key rotation |
| 401 + `WWW-Authenticate` | Invalid credentials, appropriate challenge |
| 403/404 | Caller lacks permissions or resource is hidden |
| Tenant-bound queries | Prevent BOLA/IDOR when URI IDs are manipulated |
| Dedicated request DTOs | Prevent clients from injecting `tenantId`, `role`, `price`, or flags |
| Rate limits / quotas | Stop abuse at gateway and service layers |
| Properly scoped CORS | Protects browser integrations; **never replaces auth** |
| Audit/logging | Never log tokens, passwords, or raw PII |

**@RolesAllowed** belongs to **jakarta.annotation.security**; enforcement depends on container/interceptor/security configuration and must be tested. On Spring Boot + Jersey, ensure the security filter chain covers `/api` paths and legacy routes cannot bypass Spring Security. Never assume an **/admin** prefix grants protection automatically.

## 12. ExceptionMapper, HTTP Errors, and Problem Details

In Jakarta REST, **@Provider ExceptionMapper** converts domain exceptions into HTTP responses:

~~~java
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.ext.ExceptionMapper;
import jakarta.ws.rs.ext.Provider;
import java.util.Map;

@Provider
public class OrderNotVisibleMapper
        implements ExceptionMapper<OrderNotVisibleException> {

    @Override
    public Response toResponse(OrderNotVisibleException ex) {
        var problem = Map.of(
            "type", "about:blank",
            "title", "Not Found",
            "status", 404,
            "code", "ORDER_NOT_FOUND");
        return Response.status(Response.Status.NOT_FOUND)
            .type("application/problem+json")
            .entity(problem)
            .build();
    }
}
~~~

**OrderNotVisibleException** must be defined separately; the JSON provider must serialize `Map`, and the mapper must be registered/scanned. This illustrates an **RFC 9457 Problem Details** response with a `code` extension; production requires a consistent, safe policy for `title`/`detail`/`traceId`.

| Scenario | HTTP Status |
| --- | --- |
| Successful GET | **200** + JSON |
| POST creating resource | **201 Created** + Location |
| Successful delete without body | **204** |
| Malformed JSON | **400** |
| Missing/invalid token | **401** + challenge |
| Insufficient permissions | **403**, or 404 per privacy policy |
| Resource not found | **404** |
| Business conflict | **409** |
| Unsupported `Content-Type` | **415** |
| Rate limit exceeded | **429** |
| Infrastructure failure | **5xx** |

**Security filters or gateways may respond before Jakarta REST resources or mappers execute.** Uniform errors require configuring gateway, authentication layer, and application together. Never expose SQL details or stack traces in Problem Details, and never return HTTP 200 with `success=false` to mask failures.

## 13. OpenAPI 3.1 and Deployment Paths

Put the context path + Jakarta REST base path in **servers**, and keep only resource paths in **paths** so prefixes are not duplicated:

~~~yaml
openapi: 3.1.0
info:
  title: Catalog Jakarta REST API
  version: 1.0.0
servers:
  - url: https://api.example.test/catalog-api/api
paths:
  /health:
    get:
      operationId: health
      responses:
        '200':
          description: Alive
          content:
            text/plain:
              schema:
                type: string
                example: ok
  /products/{id}:
    get:
      operationId: getProduct
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Product visible to caller
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
        '401': { description: Unauthenticated }
        '403': { description: Insufficient permissions }
        '404': { description: Not found }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Product:
      type: object
      required: [id, sku, name, priceMinor]
      properties:
        id: { type: string, format: uuid }
        sku: { type: string }
        name: { type: string }
        priceMinor: { type: integer, format: int64, minimum: 0 }
~~~

A real API also documents `requestBody` and responses for POST, errors, and key headers. **OpenAPI does not register Jersey resources or configure JSON providers.** Update `servers` per staging/proxy environment without repeating **/catalog-api/api** in `paths`.

## 14. Smoke Tests and JerseyTest

For the WAR deployed as in Section 6:

~~~bash
curl -i \
  -H "Accept: text/plain" \
  http://localhost:8080/catalog-api/api/health

curl -i \
  -H "Accept: application/json" \
  http://localhost:8080/catalog-api/api/health
~~~

The first request expects **200 text/plain** + `ok`. The second should return **406 Not Acceptable** when the endpoint only produces `text/plain`. On 404, check context root, `ApplicationPath`, and registration; on 405, check HTTP method matching; on 415, check **Content-Type** and `MessageBodyReader`. Never guess from source code alone while ignoring deployment logs.

Example **JerseyTest** for a resource needing no CDI:

~~~java
import jakarta.ws.rs.core.Application;
import org.glassfish.jersey.server.ResourceConfig;
import org.glassfish.jersey.test.JerseyTest;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class HealthResourceTest extends JerseyTest {
    @Override
    protected Application configure() {
        return new ResourceConfig(HealthResource.class);
    }

    @Test
    void healthReturnsOk() {
        var response = target("health")
            .request("text/plain").get();
        assertEquals(200, response.getStatus());
        assertEquals("ok", response.readEntity(String.class));
        response.close();
    }
}
~~~

The test project needs a compatible **Jersey test framework + test container provider** (and matching JUnit integration). Passing `JerseyTest` **does not prove** the WAR works on an application server: run smoke tests against real deployments.

### 14.1. Test Matrix

| ID | Scenario | Goal |
| --- | --- | --- |
| T01 | Compile `jakarta.ws.rs` sources | Imports/runtime compatible |
| T02 | Mix `javax` annotations with Jakarta runtime | Caught by CI/contract tests |
| T03 | API JAR only, missing runtime | Fails bootstrap/smoke tests |
| T04 | Deploy WAR to Jakarta EE 10 server | Routes register cleanly |
| T05 | GET exact context root/`ApplicationPath` | 200 and `text/plain` |
| T06 | Wrong prefix | 404 diagnosed accurately |
| T07 | Client `Accept` mismatch | 406 per contract |
| T08 | POST wrong `Content-Type` | 415 when request media type unsupported |
| T09 | JSON provider and DTOs | Enums/nulls/date-times match contract |
| T10 | 201 Created + Location | Public URL valid, internal host hidden |
| T11 | Domain exception mapper | 404 `problem+json`, no PII leaked |
| T12 | Missing/expired bearer token | 401/challenge |
| T13 | Cross-tenant access | 403/404, resource hidden |
| T14 | POST adding `tenantId`/`role` | No mass assignment |
| T15 | Jersey on Spring Boot | No routing conflicts or DI failures |
| T16 | Restart/readiness | No injection/provider errors |

To inspect dependencies, run **Maven `dependency:tree`**, inspect the **actual WAR/JAR**, check server logs, and run smoke tests. A green Maven build proves only compilation/packaging, **not that the runtime selected the right implementation/provider**.

## 15. Troubleshooting by Symptom

| Symptom | Possible Cause / Where to Check |
| --- | --- |
| **404 on every resource** | REST implementation did not bootstrap, wrong base path, `javax` annotations |
| **404 on one resource** | Class not scanned/registered, wrong `@Path` |
| **405** | URI matched, no handler for HTTP method |
| **415** | `@Consumes` vs. `Content-Type` mismatch, JSON reader inactive |
| **406** | `Accept` unsupported by `@Produces` |
| **500 serializing JSON** | `MessageBodyWriter`/DTO/serializer exception |
| **NoClassDefFoundError/LinkageError** | Mismatched `javax`/`jakarta` or module versions |
| **@Inject does not work** | CDI/HK2/Spring resource lifecycle differs from expectation |
| **401 despite valid token** | Misconfigured JWT validator, filter mapping, issuer, or audience |
| **CORS errors** | Preflight/origins/headers misconfigured; never disable auth to "fix" |
| **Location points to internal host** | Misconfigured forwarded headers / trusted proxy |
| **Works locally, WAR fails** | Different scopes, runtime, context root, or providers |

**Investigation workflow:** trace the HTTP request with a request ID → gateway → servlet/Grizzly → resource registry → JSON/DI/security → service/DB. Never "fix" a 404 by disabling security or turning every error into 200.

## 16. Practice Assignment: Deploying the Catalog API

**Context:** products have **id, sku, name, priceMinor**, while **tenantId** is stored internally only. Users may read the catalog; only admins may add products.

### Tasks (100 points)

1. **Namespace/dependencies – 25:** choose either Jakarta EE WAR or standalone Jersey, list Maven API/runtime dependencies, and explain why each is `provided` or packaged.
2. **HTTP/routing – 25:** `@ApplicationPath`, `GET /products/{id}`, `POST /products`, handling 200/201/Location/400/401/403/404 and URLs behind a proxy.
3. **Security/JSON – 25:** JSON provider, DTO allowlist, admin permissions, tenant check, and ignoring client-asserted roles.
4. **Tests – 25:** at least eight tests covering path prefixes, `Content-Type`/`Accept`, JSON mapping, authn, cross-tenant access, mass assignment, `Location`, and missing REST runtime.

**Solution Hints:** for WAR use **jakarta.jakartaee-web-api 10.0.0 provided** on a compatible server; for standalone use version-aligned Jersey/Grizzly/JSON provider and bootstrap `ResourceConfig`. Account for context root/base path in real URIs. POST accepts only `sku`/`name` and permitted fields; derive tenant from the principal and enforce permissions in the service. Verify 201/`Location` uses the public host and forbidden fields in the DB remain untouched by bad input.

## 17. Checklist and References

- [ ] Deployment model chosen: Jakarta EE WAR, standalone Jersey, Spring MVC, or Spring Boot + Jersey.
- [ ] **jakarta.ws.rs** namespace aligned with the implementation, without mixing `javax` REST.
- [ ] JDK packages like `javax.crypto` left untouched.
- [ ] API dependency not confused with runtime or JSON providers.
- [ ] **`provided`** scope used only when the server actually supplies the matching dependency.
- [ ] Context root, `ApplicationPath`, and reverse proxy paths tested.
- [ ] DI lifecycle, security context, and tenant authorization work end-to-end.
- [ ] HTTP methods, `Content-Type`, `Accept`, status codes, and `Location` match the contract.
- [ ] No tokens/PII logged and no stack traces returned in errors.
- [ ] OpenAPI, dependency graph checks, and post-deploy smoke tests in place.

**Remember:** the right namespace lets source link to the API; the right dependencies equip the runtime; proper deployment configuration exposes resources on real URLs. A Jakarta REST API is trustworthy only after testing **HTTP, JSON binding, DI, security, and live endpoints**.

### References

- **Jakarta RESTful Web Services 3.1 Specification** and Jakarta EE 10 Platform/Web Profile.
- **Eclipse Jersey User Guide:** `ResourceConfig`, Grizzly, HK2, JSON providers, `JerseyTest`.
- **Spring Boot Reference:** Jersey integration, servlet mapping, and security filters.
- **RFC 9110 – HTTP Semantics; RFC 9457 – Problem Details; OpenAPI Specification 3.1**.
