# `springdoc-openapi` and Choosing a Version Compatible with Spring Boot

## 1. Goal: OpenAPI Docs Must Run on a Compatible Application Version

REST contracts for frontend teams, partners, and QA must describe **URIs, methods, parameters, schemas, statuses, and authentication**. Hand-writing OpenAPI easily drifts from code; auto-generating specs can miss **business conditions**.

**springdoc-openapi** inspects Spring MVC/WebFlux, controllers, DTOs, Bean Validation, and annotations to generate **OpenAPI 3** documents (JSON/YAML), along with Swagger UI if the UI starter is selected. It is a community library—**not part of Spring Boot core**—and **does not replace security or contract testing**.

**springdoc 2.x is not OpenAPI 2**: `2.x` is the *library* version, while the generated spec is still **OpenAPI 3.x**. **Boot 3.x and 4.x use different springdoc branches**; picking the wrong one can cause startup crashes, HTTP 500s, or UIs unable to load the spec.

This lesson belongs to the **OpenAPI Contracts** chapter of the **INTEGRATION_API_REST** module. After this lesson, you will:

1. Select the **springdoc major/minor** matching your Spring Boot version and web stack using the official matrix.
2. Install the right Maven/Gradle starter and verify `/v3/api-docs` and Swagger UI.
3. Write OpenAPI annotations and document details that **cannot be inferred automatically from code**.
4. Secure documentation endpoints, troubleshoot compatibility failures, test contracts, and manage upgrades.

Main examples use **Spring Boot 3.5.x + springdoc 2.10.0 + Spring MVC**; differences for Boot 4 are noted separately. **Version details were checked against springdoc docs on 18/11/2026** and may evolve: when installing for real, always re-verify the [official v2 compatibility matrix](https://springdoc.org/v2/) and [current FAQ](https://springdoc.org/faq.html).

## 2. Picking a Version: Never Guess from Major Numbers

### 2.1. Published Compatibility Matrix

| Spring Boot | `springdoc-openapi` Branch | Officially Listed Version Range | Notes |
|---|---|---|---|
| **4.1.x** | **3.x** | **3.1.x – 3.2.x** | 3.x documentation branch |
| **4.0.x** | **3.x** | **3.0.x** | Check patches/tests for exact Boot 4.0 |
| **3.5.x** | **2.x** | **2.8.x – 2.10.x** | Lesson example uses 2.10.0 |
| **3.4.x** | **2.x** | **2.7.x – 2.8.x** | Do not blindly bump major to 3.x |
| **3.3.x** | **2.x** | **2.6.x** | Check patch/compatibility before upgrading |
| **3.2.x** | **2.x** | **2.3.x – 2.5.x** | Parameter name discovery differences |
| **3.1.x** | **2.x** | **2.2.x** | Do not default to the newest starter |
| **3.0.x** | **2.x** | **2.0.x – 2.1.x** | Early Boot 3 line |
| **2.x** | **1.x** | Legacy branch, avoid for new projects | Plan simultaneous Boot and springdoc upgrades |

As documented at the time of writing, the stable releases highlighted are **2.10.0** for 2.x and **3.2.0** for 3.x. This is **not** advice to "always replace the dependency with 3.2.0": first identify your **Boot major/minor**, then choose springdoc within its tested compatibility range and run tests in your own environment.

**Note on the matrix:** these are the ranges the springdoc project publishes as built/tested, **not a theorem that every version outside the range is guaranteed to fail**. For patches or backports, rely on release notes, dependency trees, and integration tests instead of guessing.

### 2.2. Three Easily Confused Numbers

~~~text
Spring Boot 3.5.x  ->  springdoc-openapi 2.10.0  ->  OpenAPI 3.x
Spring Boot 4.1.x  ->  springdoc-openapi 3.2.0   ->  OpenAPI 3.x
       ^                    ^                         ^
 runtime/framework     doc generation library      contract format
~~~

The `/v3/api-docs` path **does not mean** springdoc must be version 3.x either. `v3` in this URL is simply the OpenAPI 3 documentation endpoint convention.

### 2.3. Dependency Selection Workflow

1. Identify the **Boot version managed by BOM/plugin**, web stack (**MVC/WebFlux**), and need (**API-only/UI**).
2. Look up [springdoc v2](https://springdoc.org/v2/) for Boot 3 or [springdoc 3.x](https://springdoc.org/) for Boot 4; pick a matching patch and **pin the version**.
3. Inspect the dependency graph, boot the app, `GET /v3/api-docs`, and run contract/security tests.

**Java:** Spring Boot 3 and 4 each require a matching Java baseline; many typical setups use Java 17+. Always follow the **exact Java requirement of the Boot release you run**, never treating "Java 17+" as proof that any dependency combination works.

## 3. Choosing the Starter by Stack and Need

| Application | Only Generate `/v3/api-docs` | Also Need Swagger UI |
|---|---|---|
| **Spring MVC** | `springdoc-openapi-starter-webmvc-api` | `springdoc-openapi-starter-webmvc-ui` |
| **Spring WebFlux** | `springdoc-openapi-starter-webflux-api` | `springdoc-openapi-starter-webflux-ui` |

These artifacts belong to group **`org.springdoc`**. The UI starter transitively brings in the API support; **do not add both `-api` and `-ui` simultaneously without a specific reason**. Use the **same springdoc version** across additional modules, avoiding mixed 2.x/3.x artifacts.

### 3.1. Maven for Spring Boot 3.5.x + Spring MVC

~~~xml
<!-- pom.xml excerpt: Boot parent/BOM and starter-web already configured -->
<dependency>
    <groupId>org.springdoc</groupId>
    <artifactId>springdoc-openapi-starter-webmvc-ui</artifactId>
    <version>2.10.0</version>
</dependency>
~~~

If you only want the OpenAPI spec without serving UI, switch the artifact to `springdoc-openapi-starter-webmvc-api`. This example targets **Boot 3.5.x**: do **not** copy 2.10.0 into a Boot 4 application.

### 3.2. Matching Gradle Setup

~~~groovy
// build.gradle for a Boot 3.5.x / MVC project
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springdoc:springdoc-openapi-starter-webmvc-ui:2.10.0'
}
~~~

If the project actually uses WebFlux, replace `webmvc-ui` with `webflux-ui` and verify you do not accidentally pull in both Web MVC and WebFlux, changing the web application type. Add Spring Security, Validation, and test dependencies according to app needs.

### 3.3. If the Project Has Upgraded to Spring Boot 4

Example for **Boot 4.1.x** per current matrix:

~~~xml
<dependency>
    <groupId>org.springdoc</groupId>
    <artifactId>springdoc-openapi-starter-webmvc-ui</artifactId>
    <version>3.2.0</version>
</dependency>
~~~

Similarly, Boot 4.0.x should reference the published 3.0.x range and be tested before locking a patch. **Springdoc's major version must track Boot's major version per the matrix**—never bump it to "latest" independently. When upgrading Boot 3 → 4, upgrade Spring/Security/Jackson/Jakarta dependencies per Boot's guide rather than editing only the springdoc line.

### 3.4. Avoiding Legacy Libraries and Duplicate Dependencies

Avoid mixing legacy `springdoc-openapi-ui`/`webmvc-core` artifacts or **Springfox** with modern starters: handlers/converters can collide. When migrating v1 → v2, switch from standalone modules to starters; `GroupedOpenApi` import moves to `org.springdoc.core.models.GroupedOpenApi`. See the [migration guide](https://springdoc.org/v2/migrating-from-springdoc-v1.html).

## 4. Booting and Verifying OpenAPI Endpoints

Once a compatible starter is installed and the app boots cleanly, defaults are:

~~~text
GET /v3/api-docs       -> OpenAPI JSON document
GET /v3/api-docs.yaml  -> OpenAPI YAML document
GET /swagger-ui.html   -> Swagger UI entry page (when using -ui)
~~~

Swagger UI may redirect into `/swagger-ui/`; the **JSON endpoint is the specification source**, not the UI HTML. Actual paths also depend on `server.servlet.context-path`, servlet paths, reverse proxies, and springdoc configuration.

Manual local check:

~~~bash
curl -i http://localhost:8080/v3/api-docs
curl -i http://localhost:8080/v3/api-docs.yaml
curl -i http://localhost:8080/swagger-ui.html
~~~

A valid JSON response includes sections like:

~~~json
{
  "openapi": "3.1.0",
  "info": {
    "title": "Order Service API",
    "version": "1.0.0"
  },
  "paths": {
    "/v1/orders": {
      "post": {"responses": {"201": {"description": "Created"}}}
    }
  }
}
~~~

This is a **structural illustration**, not a complete springdoc output. The `openapi` version varies with library version and `springdoc.api-docs.version`; avoid hard-coding a strict `3.1.0` string assertion across all setups.

### 4.1. Necessary vs. Unnecessary Configuration

In many apps, adding the right starter suffices for endpoints to work. Customize only when needed:

~~~yaml
# application.yml; path values reflect common defaults
springdoc:
  api-docs:
    path: /v3/api-docs
    version: openapi_3_1
  swagger-ui:
    path: /swagger-ui.html
~~~

`springdoc.api-docs.version` only selects the **specification version**; it does not fix a mismatched springdoc/Boot branch or `NoSuchMethodError`.

If the UI says **"Failed to load API definition"**, call `/v3/api-docs` directly: a 200 HTML page does not prove the JSON schema generated cleanly.

### 4.2. Configuring Packages, Paths, and Groups

With multiple REST modules, expose only authorized controllers:

~~~yaml
springdoc:
  packages-to-scan: com.example.orders.api
  paths-to-match: /v1/**
~~~

Never treat doc filtering as a security boundary: an `/internal/**` endpoint hidden from the spec **is still callable** if Spring Security allows it. For multiple contracts or partners, use `GroupedOpenApi`:

~~~java
@Configuration
class OpenApiGrouping {
    @Bean
    GroupedOpenApi publicOrdersApi() {
        return GroupedOpenApi.builder()
            .group("public-orders")
            .pathsToMatch("/v1/orders/**")
            .build();
    }
}
~~~

Spring Boot 3 / springdoc 2.x uses `org.springdoc.core.models.GroupedOpenApi`. Group JSON is exposed at `/v3/api-docs/public-orders` when configured properly. Avoid spawning dozens of ad-hoc groups: each group needs an owner and dedicated contract tests.

## 5. Java/Spring Example: DTOs, Endpoints, and Contract Annotations

`@PostMapping` provides method/path, yet springdoc **cannot automatically deduce** 409 reasons, idempotency TTLs, tenant permissions, or error schemas. Those details need explicit docs and tests.

### 5.1. OpenAPI Metadata and Bearer Security Scheme

~~~java
import io.swagger.v3.oas.annotations.OpenAPIDefinition;
import io.swagger.v3.oas.annotations.info.Info;
import io.swagger.v3.oas.annotations.security.SecurityScheme;
import io.swagger.v3.oas.annotations.enums.SecuritySchemeType;
import org.springframework.context.annotation.Configuration;

@Configuration
@OpenAPIDefinition(
    info = @Info(
        title = "Order Service API",
        version = "1.0.0",
        description = "Order management REST API"
    )
)
@SecurityScheme(
    name = "bearerAuth",
    type = SecuritySchemeType.HTTP,
    scheme = "bearer",
    bearerFormat = "JWT"
)
class OpenApiConfig {}
~~~

Security schemes **describe how clients authenticate** and render the `Authorize` button in Swagger UI. **They do not verify JWTs automatically**; Spring Security still needs OAuth2 Resource Server or equivalent auth configuration.

### 5.2. DTOs with Bean Validation and `@Schema`

~~~java
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

@Schema(description = "Create order request")
public record CreateOrderRequest(
    @NotBlank
    @Schema(description = "Product code", example = "SKU-120")
    String productCode,

    @Min(1)
    @Schema(description = "Quantity, at least 1", example = "2")
    int quantity
) {}

public record OrderResponse(
    String id,
    String status,
    long totalAmount
) {}
~~~

`@NotBlank` and `@Min` are **runtime constraints** when controllers use `@Valid` and validation is configured; `@Schema` explains contracts and examples. A Java record with primitive `int quantity` **cannot be null**; to distinguish "missing field" from "0", use `Integer` with `@NotNull`. Generated docs must match actual serialization; never assume every annotation produces identical `required` metadata across versions.

### 5.3. Controller Documenting Method, Statuses, Headers, and Security

~~~java
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.enums.ParameterIn;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import jakarta.validation.Valid;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @Operation(
        summary = "Create an order",
        description = "Same Idempotency-Key and payload create at most one intent.",
        security = @SecurityRequirement(name = "bearerAuth")
    )
    @ApiResponses({
        @ApiResponse(responseCode = "201", description = "Order created",
            content = @Content(schema =
                @Schema(implementation = OrderResponse.class))),
        @ApiResponse(responseCode = "400",
            description = "Invalid payload or header"),
        @ApiResponse(responseCode = "401",
            description = "Unauthenticated"),
        @ApiResponse(responseCode = "403",
            description = "Insufficient permission to create order"),
        @ApiResponse(responseCode = "409",
            description = "State conflict or request in progress")
    })
    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest input,
        @Parameter(
            description = "Deduplication key for a single intent",
            required = true,
            in = ParameterIn.HEADER
        )
        @RequestHeader("Idempotency-Key") String idempotencyKey
    ) {
        // Service must extract authenticated principal/tenant.
        OrderResponse result = service.create(input, idempotencyKey);
        return ResponseEntity
            .created(URI.create("/v1/orders/" + result.id()))
            .body(result);
    }
}
~~~

This illustrates how to **document an API** without supplying `OrderService`, `URI` import, Spring Security, or error handlers. In a real project, the service must pull actor/tenant from the verified security context, maintain an idempotency ledger, and handle errors and authorization properly—never let controllers or Swagger UI substitute for those checks.

The contract should also spell out `201` with `Location`, retries with the same key/payload, reusing a key with a different payload (possibly `422` if chosen by the product), and `application/problem+json` responses. Springdoc **cannot infer all these rules** from method signatures; add annotations or appropriate customizers.

### 5.4. Status Codes and Non-Success Responses

Verify **actual** statuses like 201/202/204/409 instead of defaulting to 200. `@ApiResponse` only writes documentation: if a service throws an unmapped exception, runtime still returns 500. Errors should carry a `ProblemDetail`/`application/problem+json` schema per contract, not just a "Bad Request" label.

## 6. What Springdoc Can Generate vs. What Requires Manual Review

| Contract Element | Springdoc Commonly Infers From | What API Authors Must Still Clarify |
|---|---|---|
| URI and method | `@RequestMapping`, `@GetMapping`, `@PostMapping` | Resource modeling, lifecycle, business semantics |
| Query/path/header parameters | Controller signature, `@RequestParam`, `@PathVariable` | Real defaults, sort/filter allowlists, bounds, error specs |
| JSON schema | DTOs/records, Jackson, Bean Validation, `@Schema` | Nullability, polymorphism, money types, date formats, hidden data |
| Response status | Return type, `@ApiResponse`, `@ResponseStatus` | Exact conditions for 201/202/204/409/412/429, error bodies |
| Auth mechanism | `@SecurityScheme`, `@SecurityRequirement` | Runtime authn/authz, tenant/owner/role policies |
| Pagination | `Pageable`/converters, custom parameters | Stable sort, opaque cursors, replay/filter consistency |
| Idempotency | Annotated headers | Scope, fingerprint, TTL, retries, replay outcomes |
| Async jobs and uploads | Declared mappings/bodies/content types | Polling, state machines, scanning/approval, file limits |

In the generated spec, verify `paths./v1/orders.post` has `parameters` (`Idempotency-Key`), `requestBody` (`CreateOrderRequest`), `responses.201`, and `security: [{bearerAuth: []}]`. **Security schemes** in `components.securitySchemes` and **operation security requirements** are separate constructs; declaring `bearerAuth` in components alone **does not make operations require tokens**.

### 6.1. OpenAPI 3.0 and 3.1 Have Different Schema Semantics

OpenAPI 3.1 aligns closer with modern JSON Schema; for instance, nullable strings are written:

~~~yaml
type:
  - string
  - "null"
~~~

OpenAPI 3.0 commonly uses `nullable: true`. Never convert 3.1 JSON Schema into 3.0 merely by changing `openapi: 3.1.0` to `openapi: 3.0.3`. If partners or codegen tools lack full 3.1 support, configure 3.0 output **if supported by your springdoc version**, then **validate the generated spec and test the actual client generator**.

### 6.2. Bean Validation Does Not Express Every Business Rule

`@NotBlank`/`@Min` describe simple constraints and do not enforce org quotas, approval rights, or checked-out carts. Business rules require dedicated response codes, documentation, and tests.

### 6.3. Never Expose Internal Models in Documentation

Use **public DTOs**, never exposing JPA entities with password hashes or internal fields. `@Schema(hidden = true)` only hides fields **in documentation**, not during serialization; `@Hidden` only hides operations from the spec, not from HTTP access. Runtime security remains mandatory.

## 7. Securing Swagger UI and Documentation Endpoints

Documentation can reveal API structure and internal fields. Classify clearly into **public**, **partner**, and **internal-only**.

### 7.1. Separating Local Environments from Production

A common pattern allows doc access in **local/dev** while disabling UI/specs on public production:

~~~yaml
# application-prod.yml
springdoc:
  api-docs:
    enabled: false
  swagger-ui:
    enabled: false
~~~

The two switches are **independent**: disabling UI does not disable `/v3/api-docs`. If docs must be published in production, serve them through an authenticated gateway/portal or publish verified static artifacts.

### 7.2. Spring Security for Doc-Serving Environments

In a **network-restricted** local/dev setup, you can permit doc resources while requiring authentication on business endpoints:

~~~java
@Configuration
@Profile("local")
class LocalSecurityConfig {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(
                "/v3/api-docs/**",
                "/swagger-ui.html",
                "/swagger-ui/**"
            ).permitAll()
            .anyRequest().authenticated()
        );
        http.oauth2ResourceServer(oauth -> oauth.jwt(
            Customizer.withDefaults()
        ));
        return http.build();
    }
}
~~~

This is an **illustrative config for the `local` profile**; supply imports and full Resource Server/JWT config, plus appropriate `SecurityFilterChain` beans for other profiles. Never copy `permitAll` for docs into production if policy requires protecting docs. For session/cookie apps instead of stateless Bearer auth, design **CSRF and session security** suited to the client; springdoc does not configure those.

The `Authorize` button only assists `Try it out`; **it does not protect UI/specs**. Servers/gateways must enforce both doc read permissions **and** API invocation permissions.

### 7.3. Reverse Proxies, Context Paths, and Browser Security

With `server.servlet.context-path=/shop`, doc/UI URLs gain the `/shop` prefix. Only trust forwarded headers from **trusted proxies**. Restrict CORS, never paste production tokens into untrusted Swagger UIs, and be cautious with `Try it out` on side-effecting POSTs.

## 8. Diagnosing Version and Configuration Failures

| Symptom | Root Cause to Check First | Verification / Fix |
|---|---|---|
| Startup `NoSuchMethodError` / `NoClassDefFoundError` on Spring or Swagger | springdoc branch mismatches Boot, mixed transitive deps | Check compatibility matrix, inspect dependency tree, drop bad manual overrides |
| Boot 3.x using springdoc 3.x | Confused library major with OpenAPI 3 | Switch to springdoc **2.x** matching Boot minor |
| Boot 4.x using springdoc 2.x | Spring Framework/Boot APIs belong to different generation | Use springdoc **3.x** matching Boot minor |
| `GET /v3/api-docs` returns 404 | Missing starter, docs disabled, context path/custom path | Check dependencies and properties, hit right base URL |
| Docs return 401/403 | Security filter/gateway blocks access | Check docs policy; never blindly disable authentication |
| Swagger UI loads HTML but "Failed to load API definition" | JSON docs errored, UI fetches wrong URL/path, CORS, or proxy | Open network tab and call `/v3/api-docs` directly |
| JSON docs return 500 | Converters, schema introspection, version mismatch, custom config | Read server stack trace, check springdoc/Boot versions and converters |
| Path parameter shows wrong name | Java lacks parameter-name metadata or ambiguous mapping | Compile with `-parameters`, check `@PathVariable("id")` |
| Endpoint missing from spec | `packages-to-scan` / `paths-to-match`, `@Hidden`, profile/conditional beans | Check runtime endpoints and doc filters |
| UI uses wrong scheme/host behind proxy | Inconsistent context path and forwarding | Check trusted proxy, `Forwarded` headers, UI config URL |
| Spec runs but generated client gets nullable/type wrong | OpenAPI 3.0 vs. 3.1 differences, unsupported codegen | Validate schemas and run controlled codegen/contract tests |

### 8.1. Do Not "Fix" Classpath Errors by Adding Random JARs

If `/v3/api-docs` returns 500, adding arbitrary versions of `swagger-core` or `swagger-annotations` just to "supply classes" often introduces new runtime conflicts. Establish **one consistent version matrix**, inspect dependencies pulled by the starter, and locate any **BOM or dependency override** forcing another version.

A solid diagnostic sequence: identify Boot version → identify springdoc starter/version → print dependency tree → call JSON docs directly → read stack trace → build a minimal integration test. Override a dependency only after identifying the root cause, and keep a regression test.

### 8.2. Parameter Discovery on Spring Boot 3.2+

Springdoc documentation notes changes in **parameter name discovery** starting in Spring Boot 3.2. For Java, compile with `-parameters` metadata. Maven example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
~~~

Or Gradle:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
~~~

Also declare explicit names like `@PathVariable("orderId")` / `@RequestParam("page")` when it improves readability. If parameters vanish from docs, do not immediately blame the springdoc version—check annotations, compiler metadata, and path filters together.

## 9. Contract Testing and Controlled Upgrades

Do not stop at **Swagger UI opening cleanly**. A regression can quietly alter `required`, media types, security requirements, nullable fields, or response statuses, breaking partner SDKs while Java builds stay green.

### 9.1. Testing the Spec Actually Generated by the Application

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("local") // Local profile enables API docs
class OpenApiContractTest {
    @Autowired MockMvc mvc;

    @Test
    void generatedSpecificationContainsOrderContract()
            throws Exception {
        mvc.perform(get("/v3/api-docs"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.openapi").exists())
            .andExpect(jsonPath("$.info.title")
                .value("Order Service API"))
            .andExpect(jsonPath(
                "$.paths['/v1/orders'].post.responses['201']")
                .exists())
            .andExpect(jsonPath(
                "$.paths['/v1/orders'].post.security[0].bearerAuth")
                .isArray())
            .andExpect(jsonPath(
                "$.components.securitySchemes.bearerAuth.scheme")
                .value("bearer"));
    }
}
~~~

This snippet needs JUnit/MockMvc/`jsonPath` imports and the sample application; `@ActiveProfiles("local")` assumes `local` security allows reading docs. If your product uses another policy, supply proper credentials in tests. Avoid asserting `openapi` must always equal `3.1.0` if the project allows 3.0 output configuration.

**Minimum test suite when changing springdoc or Boot:**

| Case | Verification |
|---|---|
| V01 | Application starts; `/v3/api-docs` returns valid JSON |
| V02 | Every critical public operation keeps its path, method, request/response schemas |
| V03 | 201/202/204, 400/401/403/409, and Problem Details match the contract |
| V04 | Both security scheme **and** security requirements appear on the right operations |
| V05 | `required`, enums, nullability, `format`, constraints, and content types do not drift |
| V06 | UI loads schemas cleanly through context paths/proxies if enabled |
| V07 | Runtime API still rejects unauthorized callers regardless of hidden operations in specs |
| V08 | Production never exposes UI/docs outside policy; no internal DTOs leaked |

Save an **approved baseline spec**, run an OpenAPI validator/linter, and use **semantic diffing** to catch breaking changes—especially valuable before releasing SDKs. Testing `/v3/api-docs` is an **integration test**; controller unit tests cannot verify converters, auto-configuration, and the real classpath.

### 9.2. Upgrading Spring Boot Without Breaking Contracts

When upgrading Boot 3.5 → 4.1: verify JDK/framework requirements → switch springdoc **2.x → 3.x** accordingly → review migration notes → inspect dependency tree → run OpenAPI/security tests → diff specs before/after → verify Swagger UI and client SDKs. If something fails, **do not simply roll back the springdoc version alone** while ignoring Boot/Security/serialization upgrades made alongside it.

## 10. Version Selection and Troubleshooting Exercises

**Scenario A:** a **Spring Boot 3.5.x** project uses `springdoc-openapi-starter-webmvc-ui:3.2.0`. Hitting `/v3/api-docs` returns 500; a developer plans to switch `springdoc.api-docs.version` from OpenAPI 3.1 to 3.0.

**Answer:** fix the **springdoc branch from 3.x → 2.x**, selecting a version tested with Boot 3.5 such as **2.10.0**. Changing the OpenAPI specification version **does not fix** framework incompatibility. Then inspect the dependency tree, startup logs, and generated spec.

**Scenario B:** a **Spring Boot 4.1.x** project wants Swagger UI and `/v3/api-docs`. Choose the dependency.

**Answer:** for Spring MVC, use `org.springdoc:springdoc-openapi-starter-webmvc-ui:3.2.0` per the published matrix; for WebFlux, pick `-webflux-ui` on the same branch/version. If only JSON/YAML is needed, choose the `-api` starter. Re-verify the right patch version at implementation time.

**Scenario C:** Swagger UI renders, yet fails to load the spec; browser requests to `/v3/api-docs` get 403.

**Answer:** check `SecurityFilterChain`/gateway rules, doc read permissions, context path, and cookies/tokens. Never add `permitAll("/**")` as a "quick fix"; that can expose business endpoints. Grant deliberate permissions for docs or disable UI in restricted environments.

**Scenario D:** Springdoc generates the POST path cleanly, yet omits 409 responses and does not reflect tenant permissions. Should we change the springdoc version?

**Answer:** Not enough reason to switch versions. Add `@ApiResponse(409)`, document Problem Details and business policies, and test real behavior. Tenant authorization **must be enforced in the service**, not merely documented in OpenAPI.

## 11. Release Checklist

- [ ] Identified **Boot major/minor**, MVC/WebFlux stack, and app JDK.
- [ ] Selected **springdoc 2.x for Boot 3 / 3.x for Boot 4**, verified against the current matrix and patches.
- [ ] Used `-api` or `-ui` starter as needed without mixing legacy/v1/Springfox JARs.
- [ ] `/v3/api-docs` emits valid JSON/YAML; Swagger UI loads when enabled.
- [ ] Spec reflects URIs, methods, DTOs, validation, media types, and **actual HTTP statuses**.
- [ ] Documented bearer/OAuth2 **per operation** without confusing it with Spring Security runtime enforcement.
- [ ] Documented rules that cannot be inferred automatically: tenant ACLs, cursors, idempotency, async workflows.
- [ ] Docs/UI gated per environment; internal details never exposed by default.
- [ ] Checked context path/proxies, `-parameters`, and converters if docs are missing fields or returning 500.
- [ ] Spec integration tests, runtime security tests, and contract diffs run before version upgrades.

**Official references:** [springdoc v2 for Boot 3](https://springdoc.org/v2/), [springdoc 3.x for Boot 4](https://springdoc.org/), [Getting started v2](https://springdoc.org/v2/getting-started.html), [Migration v1 → v2](https://springdoc.org/v2/migrating-from-springdoc-v1.html), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0), [Springdoc properties v2](https://springdoc.org/v2/properties.html).

**Conclusion:** choose springdoc based on **Spring Boot version and web stack first**, then select the UI/API starter and emitted OpenAPI version. A trustworthy contract requires **working doc endpoints, business-accurate schemas, enforced security, and drift-catching tests**—not merely a pretty Swagger UI page.
