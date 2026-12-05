# Modulith Endpoint Not Found

## 1. Scenario and Diagnostic Objective

In the **Troubleshooting** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, you use Spring Modulith to document *application module* boundaries and observe interactions between parts of a Spring Boot application. Spring Modulith can expose module structure via **Spring Boot Actuator** so you can inspect the module graph at runtime. Other features such as event metrics, tracing, and context propagation provide additional evidence about module behavior during execution.

Suppose the application starts normally; `GET /actuator/health` returns `200 OK`, but `GET /actuator/modulith` returns `404 Not Found`. You need to determine whether the endpoint is not registered, not exposed over HTTP, located at a different URL, or blocked by a security layer/proxy.

**Objectives:** after this lesson, you will be able to (1) identify the correct endpoint name; (2) sequentially inspect dependencies, Actuator configuration, profiles, paths, access permissions, and package structure; (3) interpret different HTTP status codes; (4) verify that the endpoint returns accurate module information; and (5) avoid confusing the architecture-describing endpoint with event metrics/tracing data.

### Key Fact to Know Immediately

In modern Spring Modulith, **the endpoint ID is `modulith`**, so the default HTTP URL is:

~~~http
GET http://localhost:8080/actuator/modulith
~~~

The implementing Java class is named `ApplicationModulesEndpoint` and annotated with `@Endpoint(id = "modulith")`. Do not guess the URL name from the Java class name: `/actuator/applicationmodules` and `/actuator/application-modules` were names that appeared in very old/early development versions, not the default URL of modern releases. When working on a legacy project, consult the documentation for the **exact version** the project runs before drawing conclusions.

The `modulith` endpoint returns **JSON describing the module structure** (module names, packages, dependencies), not a PNG/Mermaid image of the module graph and not a dashboard displaying metrics or traces. Diagram documentation can be generated separately using `Documenter`; event metrics/tracing require separate observability infrastructure.

## 2. Distinguish Symptoms Before Changing Configuration

Run on the machine where the application is running, substituting the port and prefix according to your actual configuration:

~~~powershell
curl.exe -i "http://localhost:8080/actuator/health"
curl.exe -i "http://localhost:8080/actuator"
curl.exe -i "http://localhost:8080/actuator/modulith"
~~~

On Linux/macOS, use the equivalent `curl -i`. Depending on security configuration, `health` may also require authentication. Observe the **HTTP status**, `Location` on redirects, response body, and application logs.

| Symptom | Initial Assessment | Nearest Check |
| --- | --- | --- |
| Both `/actuator/health` and `/actuator` return 404 | Wrong host/port/base path; missing Actuator; HTTP management disabled; proxy not routing | Check Boot Actuator dependency, port, and path |
| `health` is 200 but `modulith` is 404 | Actuator is present, but the endpoint is missing or unexposed, or the `modulith` path was remapped | Check Modulith actuator dependency, `exposure.include`, `exclude`, path mapping |
| `/actuator` is 200, no `modulith` link | Does not prove the endpoint is active; it may be unavailable or unexposed | Check config/beans and test the direct URL |
| `modulith` returns 401 | Endpoint exists or an auth layer intercepts before routing; missing credentials | Check Spring Security/gateway and retry with an authorized account |
| `modulith` returns 403 | Identity lacks permissions, or network/CSRF/gateway policy blocks it | Check permissions in `SecurityFilterChain` or proxy layer |
| `modulith` returns 302 to login page | Form login/SSO is intercepting the request | Inspect `Location` header and authentication mechanism configuration |
| `modulith` returns 500 | An error occurred while processing the endpoint/metadata | Read the root-cause exception in logs; check classpath and package discovery |
| `modulith` returns 200 but expected modules are missing | Endpoint works; module detection or package structure differs from expectations | Check root package, `@Modulithic`, `ApplicationModules` |
| Works internally, returns 404/403 via public domain | Route, path rewrite, firewall, WAF, or auth at proxy/ingress | Compare direct-to-app result against gateway result |

Do not "fix 404" by disabling all of Spring Security or exposing every actuator endpoint. First identify **which layer returns the error**.

### Decision Diagram

~~~mermaid
flowchart TD
    A["Test the exact URL /actuator/modulith"] --> B{"HTTP status?"}
    B -->|200| C["Inspect JSON and discovered modules"]
    B -->|401 / 403 / 302| D["Check SecurityFilterChain, SSO, gateway"]
    B -->|500| E["Read exception, dependencies, module structure"]
    B -->|404| F["Test /actuator/health and /actuator"]
    F --> G{"Does Actuator respond?"}
    G -->|No| H["Check actuator starter, port, base path, proxy"]
    G -->|Yes| I["Check Modulith actuator runtime, exposure, access, remapping"]
    I --> J["Test directly on management port"]
    J --> K{"Does endpoint exist?"}
    K -->|Yes| L["Fix routing or access permissions"]
    K -->|No| M["Check auto-configuration, version, package scan"]
~~~

The diagram is an investigation sequence, not an absolute inference rule: a proxy may intentionally return `404` for unauthorized resources, and `/actuator` discovery may be disabled. Therefore, combine it with logs and the actual configuration.

## 3. Check Dependencies: Having Spring Modulith Alone Is Not Enough

The most important requirement is that the application must have **Spring Boot Actuator** and **Spring Modulith actuator integration** on the **runtime classpath**. Having only `spring-modulith-starter-core` or dependencies for testing/documentation generation will not make the HTTP endpoint appear.

### 3.1. Minimal Option: Actuator + Modulith Actuator

Gradle example (versions managed by the compatible Spring Boot/Spring Modulith BOM):

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
}
~~~

Equivalent Maven example (with the project already managing the proper BOM):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-actuator</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

You need to import the Spring Modulith BOM or manage versions in an equivalent dependency management mechanism; the snippets intentionally omit individual versions. Choose a release train compatible with the Spring Boot version in use, and do not mix Modulith 1.x/2.x JARs manually.

### 3.2. Integrated Option: Insight Starter

If you also need to observe interactions between modules, you can use:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

`spring-modulith-starter-insight` provides actuator and observability integrations along with the required Actuator initialization for the corresponding release. **You do not need to add `spring-modulith-actuator` again** just to create the endpoint when using this starter. You still need the appropriate exporter library if you want to send traces/metrics to an external observability system; an exporter is not a requirement for the `modulith` endpoint itself to exist.

**Common dependency mistakes:**

- Placing `spring-modulith-actuator` under `testImplementation`, `test`, or in a sub-module not packaged into the actual application.
- Adding only `spring-boot-starter-actuator`, without `spring-modulith-actuator` or `spring-modulith-starter-insight`.
- Following guides for a different Spring Modulith version, resulting in mismatched artifact names or Boot requirements.
- Running a JAR/container built before adding the dependency; the IDE runs a different classpath than the image.
- Excluding transitive dependencies or using build minimization configs that strip auto-configuration at runtime.

**How to verify:** inspect the dependency tree of the **exact executable application module** and verify that `spring-modulith-actuator`/`spring-boot-actuator` are actually present in the runtime artifact. In a multi-module Gradle application, a dependency present only in a child library does not guarantee the runtime app will include it if custom packaging is used.

## 4. Expose the Endpoint Over HTTP

**Having an Actuator bean does not mean the endpoint is exposed over the web.** Spring Boot by default typically exposes only `health` over HTTP. For local testing, configure in `application.yml`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith"
~~~

Restart with the right profile and test:

~~~powershell
curl.exe -i "http://localhost:8080/actuator/modulith"
~~~

If successful, you will receive JSON whose keys are the application module names, for example the following illustrative structure:

~~~json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.shop.orders",
    "dependencies": []
  },
  "notifications": {
    "displayName": "Notifications",
    "basePackage": "com.example.shop.notifications",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
~~~

This is sample data: module names and dependencies must come from the running application's code. Metadata in `dependencies[].types` may contain `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER` depending on actual interactions.

### 4.1. `include`, `exclude`, and `access` Permissions

The configuration below will **not** expose `modulith` even though it appears in `include`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
        exclude: "modulith"
~~~

Because `exclude` takes precedence over `include`. Check config files, profiles, environment variables, and command-line overrides together.

Recent Spring Boot versions include an **endpoint access** management mechanism (for example `management.endpoints.access.default`, `management.endpoint.modulith.access`, and `management.endpoints.access.max-permitted`). If global access is set to `none` or read access is restricted, the endpoint may be excluded from the context even though you added it to `exposure.include`.

Example in a Spring Boot version supporting the `access` property, when the system defaults to `none`:

~~~yaml
management:
  endpoints:
    access:
      default: none
    web:
      exposure:
        include: "health,modulith"
  endpoint:
    health:
      access: read-only
    modulith:
      access: read-only
~~~

Note that `max-permitted: none` at the application-wide level can override individual settings; check global policy as well. For older Spring Boot versions that do not support `access`, use the corresponding `enabled` properties according to the documentation for that exact version, rather than applying new YAML verbatim across all releases.

### 4.2. Do Not Rely Solely on the Discovery Page

`GET /actuator` is the discovery page that can list the `modulith` path under `_links`. However, an application can disable discovery:

~~~yaml
management:
  endpoints:
    web:
      discovery:
        enabled: false
~~~

Or the application may set `base-path: /`, causing discovery to be disabled to avoid mapping conflicts. In these cases, **not seeing a link** at `/actuator` is insufficient to conclude the endpoint is unregistered; access the specific URL based on the path configuration.

## 5. Wrong Host, Port, or Base Path

Many incidents reported as "modulith 404" are actually calling the wrong location.

### 5.1. Changing the Management Port

Example:

~~~yaml
server:
  port: 8080
management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: "health,modulith"
~~~

In this case, the endpoint is normally at:

~~~text
http://localhost:9090/actuator/modulith
~~~

Requests to `http://localhost:8080/actuator/modulith` can return 404 even while the application is running.

### 5.2. Changing the Prefix or Custom Path Mapping

~~~yaml
management:
  endpoints:
    web:
      base-path: /manage
      path-mapping:
        modulith: modules
      exposure:
        include: "health,modulith"
~~~

The corresponding URL is `/manage/modules`; the ID is still `modulith`, so in `exposure.include` you must still write `modulith`, **not `modules`**.

When not using a separate management port, `management.endpoints.web.base-path` is resolved relative to `server.servlet.context-path` (MVC) or `spring.webflux.base-path` (WebFlux). If a separate `management.server.port` is configured, the base path is relative to `management.server.base-path`. For example, in a servlet app with context path `/shop`, the default base path will look like `/shop/actuator/modulith` **when sharing the same port**.

### 5.3. Reverse Proxy, Kubernetes, and Service Mesh

If calling the app directly succeeds but going through the gateway fails:

1. Compare the path sent by the client with the path received by the backend after proxy rewriting.
2. Check whether the route forwards to the management port (if separated), or whether management only binds to `127.0.0.1`.
3. Check whether the ingress/service only exposes the application port and not the management port.
4. Check TLS termination, hostname, context path, gateway auth, and path whitelist/denylist.
5. Compare HTTP status and headers from direct-to-app against those from the external domain.

Do not expose management endpoints to the Internet just to test. In real environments, prefer accessing through a management network or controlled internal path.

## 6. Spring Security May Block Before You See JSON

When Spring Security is present, `401` means missing authentication and `403` usually means the identity lacks sufficient permissions. If form login is used, a browser or `curl -i` may show a `302` redirect to the login page.

In particular, if you define a custom `SecurityFilterChain`, Spring Boot's default automatic Actuator protection may no longer apply as before. Inspect the entire application filter chain, not just `application.yml`.

Example of a dedicated matcher for an Actuator endpoint in a Servlet/Spring Security 6 application:

~~~java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;

// Place inside an appropriate SecurityFilterChain and configure a fallback chain
// protecting other paths according to the application's policy.
http.securityMatcher(EndpointRequest.to("modulith"))
    .authorizeHttpRequests(auth ->
        auth.anyRequest().hasRole("OPS"));
~~~

This example is a configuration snippet illustrating how to match by **endpoint ID** instead of matching the string `/actuator/modulith`. It must be integrated into a complete configuration with an appropriate authentication method, filter chain ordering, and fallback policy for remaining URLs. When the management port is separate or there is a reverse proxy/external security layer, inspect those protection layers as well.

**Security rule:** the `modulith` endpoint can expose package names and internal dependency structures. For production, protect it with an operational account, network isolation, or source access restrictions. Do not use `permitAll()` or `management.endpoints.web.exposure.include: "*"` as a default workaround just to make the error go away.

## 7. Endpoint Returns 200 but Module Graph Is Wrong or Incomplete

Sometimes `/actuator/modulith` returns JSON, yet `orders`, `inventory`, or `notifications` are missing as expected. This is an **application module boundary discovery** issue, no longer a "cannot find endpoint" error.

Spring Modulith typically detects modules from direct sub-packages of the package selected as the application root. Example:

~~~text
src/main/java/
└── com/example/shop/
    ├── ShopApplication.java        // @SpringBootApplication
    ├── orders/                    // orders module
    │   ├── OrderService.java
    │   └── api/OrderConfirmed.java
    ├── inventory/                 // inventory module
    │   └── InventoryService.java
    └── notifications/             // notifications module
        └── OrderEventListener.java
~~~

If `ShopApplication` is located inside `com.example.shop.bootstrap` or the module structure lies outside the root package Modulith uses, the discovered model may differ from expectations. Also check `@Modulithic`, `@ApplicationModule`, named interfaces, nested modules, and the active module detection strategy.

To verify the model at the **code** level, you can create a test or verification task using the core API:

~~~java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithStructureTest {

    @Test
    void verifiesArchitecture() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();
        System.out.println(modules);
    }
}
~~~

`ApplicationModules.of(...)` lets you inspect the discovered modules; `verify()` checks architectural constraints and can report violations such as cyclic dependencies or accesses bypassing a module's API. **A passing structure test does not prove the endpoint is exposed over HTTP**; conversely, `/actuator/modulith` returning 200 does not replace the `verify()` test.

If module structure is customized in test sources without matching customization at runtime, the two results can differ. Place rules required in production inside production sources.

## 8. Diagnosing Auto-Configuration and Initialization Errors

After confirming runtime has the right dependencies, `exposure.include`, and URL, if the endpoint is still absent:

1. Enable the **condition evaluation report** for a diagnostic run (e.g., Spring Boot's `--debug` flag) and search for lines related to Modulith actuator and Actuator endpoint auto-configuration.
2. In an internal environment with appropriate permissions, inspect `/actuator/conditions` to see which auto-configurations matched or did not match. Expose this diagnostic endpoint only temporarily.
3. Inspect the actual classpath, exclusions, running JAR/container, profiles, and conditional annotations on beans.
4. Inspect context startup logs; if there is an exception creating `ApplicationModules` or a class-loading/Jackson error, resolve the **root cause** rather than looking only at HTTP 500.
5. Test a minimal project with the same Boot/Modulith versions. If the minimal project has `modulith` while the main application does not, compare auto-config exclusions, classpath, security, and package structure.

In Spring Boot, an endpoint's availability involves at least three **independent** concerns: whether the library providing the endpoint is actually loaded, whether the endpoint is permitted/exposed, and whether the request reaches the right handler through web/security/gateway layers.

### A Handover-Friendly Diagnostic Log Format

~~~text
Environment: local / staging / prod
Spring Boot version: ...
Spring Modulith version: ...
Active profiles: ...
Main server URL: ...
Management URL: ...
Runtime dependencies: spring-boot-starter-actuator=present,
                      spring-modulith-actuator=present
GET /actuator/health: 200
GET /actuator: 200, modulith link present/absent
GET /actuator/modulith: 404
Endpoint exposure include: health,info,modulith
Endpoint exclude: none
Management port/base-path/path-mapping: ...
Spring Security / proxy response: ...
Auto-configuration report evidence: ...
Root cause and corrective action: ...
Post-fix HTTP response and module count: ...
~~~

The log line "Started ShopApplication" only confirms the context started up to a certain point; it does **not** automatically prove the endpoint is exposed, especially if management port and access rules differ from the application port.

## 9. Scenario-Based Troubleshooting

### Scenario A: Only the Core Starter Is Declared

**Symptom:** `/actuator/health` returns 200, `/actuator/modulith` returns 404; the application has `spring-modulith-starter-core`.

**Likely cause:** missing `spring-modulith-actuator` or `spring-modulith-starter-insight` on the runtime classpath.

**Fix:** add one of the proper choices, rebuild the artifact, and confirm it in runtime; then enable `exposure.include` if not already set.

### Scenario B: Dependency Added but Exposure Forgotten

**Symptom:** runtime has `spring-modulith-actuator`, `/actuator` only has the `health` link, calling `/actuator/modulith` returns 404.

**Likely cause:** `management.endpoints.web.exposure.include` defaults to `health` only.

**Fix:** add `modulith` to the include list, ensuring no `exclude` or `access=none` blocks it.

### Scenario C: Works Locally, Fails in Staging

**Symptom:** same commit; local machine returns 200; staging via main URL returns 404.

**Possible causes:** staging profile alters management port or path mapping, or ingress does not route the management port; container is running an old JAR.

**Fix:** capture the **actual effective configuration** in staging, check the response directly against the app/pod inside the management network, and compare with the ingress. Verify the deployed image digest or version.

### Scenario D: Endpoint Returns 401 or 403

**Symptom:** `modulith` is missing in the observability UI, and calling the URL returns 401/403.

**Possible cause:** Basic auth, JWT, OAuth2, mTLS, or gateway / Spring Security permissions are not satisfied.

**Fix:** check the filter chain and operational scopes/roles, and access with an authorized identity; do not remove access controls.

### Scenario E: Endpoint Returns JSON but Dependency Graph Is Wrong

**Symptom:** `GET /actuator/modulith` returns 200, but only a subset of modules appears.

**Possible causes:** wrong root package, module detection rules, or customizations applied only in tests.

**Fix:** inspect packages, `@SpringBootApplication` / `@Modulithic`, and the output of `ApplicationModules.of(...).verify()`; then re-evaluate the runtime JSON. If you expect a visual diagram, use the documentation generation mechanism instead of looking for a PNG on this endpoint.

## 10. Relationship to Module Graph, Metrics, Tracing, and Context Propagation

The learning objective of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** is to use application module boundaries to verify both design and runtime behavior. The following four information sources answer different questions:

| Source | Primary Question | What Must Not Be Inferred |
| --- | --- | --- |
| `GET /actuator/modulith` | Which modules does the application detect, and what are their dependencies? | Does not prove a specific event ran or a request invoked that module. |
| `ApplicationModules` / `Documenter` | How is the architecture inferred from source and documented in diagrams? | Does not confirm the HTTP endpoint or runtime infrastructure is enabled. |
| `module.events.published` and app metrics | How many events were published; how are rate and business errors measured? | Does not confirm every listener succeeded. |
| Micrometer tracing/spans across modules | Which modules did a request/event traverse, and how long did interactions take? | Missing spans may result from sampling or lost context propagation, not a broken `modulith` endpoint. |

If the `modulith` endpoint outputs valid JSON yet you still see no traces, inspect observability dependencies, the OpenTelemetry/Brave bridge, exporter, sampling, and tracing context propagation across threads/async executors. That is a different diagnostic path from Actuator endpoint registration. If you want to verify event delivery, you also need the event publication registry and per-listener state; `/actuator/modulith` is static architectural data from the runtime model, not an event processing registry.

## 11. Regression Testing and Completion Criteria

After fixing, verify from two angles: **the HTTP endpoint** and **module content**.

### 11.1. HTTP-Level Integration Test (Idea)

With an integration test that boots a real web application, call `GET /actuator/modulith` using an appropriate operational account and assert `200`, `Content-Type: application/json`, and that the JSON contains the expected modules. Ensure the test targets the right management port if separated, and uses a profile with exposure enabled.

A test that only does:

~~~java
var modules = ApplicationModules.of(ShopApplication.class);
modules.verify();
~~~

is useful for architecture but **does not test HTTP**. An Actuator test must start a web environment with the same dependencies and management configuration as the deployment environment.

### 11.2. Verification Checklist

- [ ] Confirm Spring Boot and Spring Modulith are compatible, and Actuator JARs are present in the runtime artifact.
- [ ] Confirm `modulith` is in `management.endpoints.web.exposure.include`, and not disabled by `exclude` or `access` policies.
- [ ] Confirm the actual URL: host, scheme, management port, context path, base path, path mapping.
- [ ] Access directly from the management network and observe HTTP 200 along with the module list JSON.
- [ ] If Spring Security/gateway is used, re-test with proper operational permissions; ensure unauthorized users cannot view metadata.
- [ ] Cross-check the actual module graph against packages and `ApplicationModules` verification results.
- [ ] Re-verify after build/deploy on the target environment; keep logs, version, and curl results as evidence.
- [ ] Keep the endpoint on a secure management channel; do not expose other sensitive endpoints solely for diagnostic purposes.

### Hands-on Exercises

1. Create a Spring Boot application with two direct packages `orders` and `notifications` under the `@SpringBootApplication` package.
2. Add only `spring-boot-starter-actuator`; enable `health` and test `modulith`. Record the HTTP status.
3. Add `spring-modulith-actuator`, enable `exposure.include`, and compare the JSON before/after.
4. Set `management.server.port: 9090`, then set `management.endpoints.web.base-path: /manage`. Explain why the old URL returns 404.
5. Configure Spring Security to require an operational role; compare 401/403 with 200 when using an authorized account.
6. Move `ShopApplication` into an unsuitable sub-package on an experimental branch; observe how module detection changes; then restore it.
7. Enable observability and publish a domain event between two modules. Distinguish the `modulith` JSON, event publish metrics, and the trace for the actual call.

## 12. Self-Assessment Questions

1. Why might a project with `spring-modulith-starter-core` still lack `/actuator/modulith`?
2. What does `@Endpoint(id = "modulith")` indicate about the default URL? Why shouldn't you infer it from the class name `ApplicationModulesEndpoint`?
3. When `/actuator/health` returns 200 but `modulith` returns 404, what are the first three causes to check?
4. How do `management.endpoints.web.exposure.include` and `management.endpoint.modulith.access` differ in purpose?
5. When `management.server.port=9090`, why might calling `http://localhost:8080/actuator/modulith` fail?
6. When receiving 401/403, should you add `permitAll()` or remove Spring Security to make the endpoint appear? Which security approach is more appropriate?
7. If the endpoint returns JSON but is missing a module, how should you inspect package structure and detection mechanisms?
8. Can `GET /actuator/modulith` be used to conclude that an event was successfully handled by a listener? Why?
9. When `GET /actuator` does not list `modulith`, why should you still check the specific URL and discovery configuration?
10. What evidence should be retained to confirm the issue is fixed in the deployment environment, not just on a developer machine?

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator dependency, `modulith` endpoint, JSON structure, and observability.
- [Spring Modulith — Application Modules / Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): package rules, module discovery, and verification.
- [Spring Modulith — ApplicationModulesEndpoint API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/actuator/ApplicationModulesEndpoint.html): `@Endpoint(id = "modulith")`.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, endpoint access, discovery, and security.
- [Spring Boot — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html): port, context path, base path, and path mapping.
- [Spring Modulith — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html): module runtime configuration and detection customization.
