# Checking Changes to the modulith Endpoint

## 1. Problem Statement

In the **Versions** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we learn how to inspect *application module* boundaries and their interactions in a Spring Boot application. Spring Modulith builds the module graph, exposes structure via Actuator, and adds runtime visibility through event metrics, tracing, and context propagation.

Suppose the `shop` application runs Spring Boot 3.5 and Spring Modulith 1.4. After upgrading to Spring Boot 4 and Spring Modulith 2.x, the development team encounters one of the following situations:

- `GET /actuator/modulith` used to return `200 OK`, but now returns `404`, `401`, or `403`.
- The endpoint still returns `200`, yet the module graph is missing a module or shows a new dependency edge.
- The endpoint works, yet metrics/trace dashboards no longer display as before.
- Custom security configuration fails to compile due to changed Spring Boot package names.

To determine whether an **endpoint change actually occurred**, distinguish three contracts:

1. **HTTP contract:** endpoint ID, URL, method, status, access permissions, and endpoint exposure.
2. **Data contract:** JSON structure, module IDs, base packages, dependencies, and dependency types.
3. **Runtime observability contract:** event metrics, spans, tracing, and context propagation to async listeners.

**Objective:** learn how to capture a baseline on the old version, run checks on the new version, compare data semantically, explain discrepancies, and write regression tests. The material uses illustrative application data, as the exact module graph depends on each project's source code.

> Official documentation for both Spring Modulith **1.4.14** and **2.2.0** describes an endpoint with ID `modulith` and default path `/actuator/modulith`. A major version upgrade **does not by itself prove** the endpoint was renamed. We must inspect dependencies, configuration, and data from the running build.

## 2. What Does the `modulith` Endpoint Provide?

Spring Modulith provides the *Application Module Actuator*. When registered and exposed over HTTP, the default URL is:

~~~http
GET http://localhost:8080/actuator/modulith
~~~

The JSON response maps technical module names to module metadata and dependency relationships:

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

Key fields to understand:

| JSONPath | Meaning | What to check after upgrade |
| --- | --- | --- |
| `$.{moduleName}` | Technical ID of the application module | Matches the required set of modules |
| `$.{moduleName}.displayName` | Display name | Unchanged unexpectedly if dashboards rely on it |
| `$.{moduleName}.basePackage` | Root Java package of the module | Unchanged or reviewed during refactoring |
| `$.{moduleName}.dependencies[]` | Outgoing dependencies from the module | Compare as a set of edges |
| `$.{moduleName}.dependencies[].target` | Target module ID | Always references an existing module |
| `$.{moduleName}.dependencies[].types[]` | Dependency types, such as `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER` | Compare as a set, independent of array order |
| `$.{moduleName}.parent` | Parent module, optional | Required only when nested modules exist |
| `$.{moduleName}.nested` | List of nested modules, optional | May be absent when no nested modules exist |

The endpoint describes the **detected architectural model**. It is not the visual output of `Documenter`, not the Event Publication Registry, and does not reflect individual listener execution success. The `module.events.published` metric tracks emitted events; tracing reflects instrumented and sampled interactions. Therefore, these three surfaces must be tested separately.

When Actuator discovery is enabled, `GET /actuator` may include `_links.modulith.href`. However, if discovery is disabled or the endpoint sits on a dedicated management port, the absence of that link at the tested URL is **not enough** to conclude the endpoint does not exist.

## 3. Evidence-Based Version Comparison

As of **2026-11-27**, Spring Modulith **2.2.0** was released on 2026-11-19. The table below summarizes the generations relevant to this lab:

| Modulith generation | Primary Spring Boot baseline for the branch | Points to watch on upgrade |
| --- | --- | --- |
| `1.4.x` (e.g. 1.4.14) | Boot 3.5 | Capture HTTP and graph baseline before moving to Boot 4 |
| `2.0.x` (e.g. 2.0.10) | Boot 4.0 / Framework 7 | Major platform shift, updated event publication lifecycle |
| `2.1.x` (e.g. 2.1.3) | Boot 4.1 | Observability and event/testing enhancements |
| `2.2.0` | Boot 4.2 / Framework 7.1 | Event completion inside listener transaction, `ABANDONED` status, new dependency rules |

This summarizes **each generation's baseline**, not a guarantee that arbitrary version pairs are compatible. Before upgrading, read the release notes and compatibility documentation for that exact release.

### 3.1. Comparing Spring Modulith 1.4 and 2.2 Documentation

| Item | 1.4.14 | 2.2.0 |
| --- | --- | --- |
| Actuator ID | `modulith` | `modulith` |
| Default URL | `/actuator/modulith` | `/actuator/modulith` |
| Endpoint library | `spring-modulith-actuator` | `spring-modulith-actuator` |
| Starter with Actuator + observability | `spring-modulith-starter-insight` | `spring-modulith-starter-insight` |
| Core JSON fields | `displayName`, `basePackage`, `dependencies` | Still publishes these fields |
| Dependency types | `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER` | Same types documented |
| Standalone observability | Docs use `spring-modulith-observability` | Docs use `spring-modulith-observability-core` and `spring-modulith-observability-api` |

The table is based on the [1.4 documentation](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html) and [2.2 documentation](https://docs.spring.io/spring-modulith/reference/production-ready.html). Changes to observability dependencies **do not imply** the HTTP endpoint changed. Registry features in 2.x also require separate verification with your persistence layer and listeners.

### 3.2. Synchronizing Dependencies

Upgrade Spring Modulith only together with a compatible Spring Boot line. For example, when an application selects Boot 4.2 and Modulith 2.2.0, use the Spring Modulith BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>2.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

`spring-modulith-starter-insight` integrates the Actuator and observability components. If only the endpoint is needed, you can use `spring-modulith-actuator` and `spring-boot-starter-actuator` from the matching release. Do not mix Modulith 1.x and 2.x JARs in the same application.

Verify which dependencies are **actually** placed on the runtime classpath:

~~~powershell
# Maven:
mvn dependency:tree

# Gradle Wrapper on Windows:
.\gradlew.bat dependencies --configuration runtimeClasspath
~~~

A dependency present only in `testImplementation` or the IDE classpath is not guaranteed to exist in the production JAR or container.

## 4. Capturing a Baseline Before Upgrading

A baseline record should include at minimum:

1. Git commit, image/JAR digest, Java version, Boot version, Modulith version.
2. Active profiles; host, `server.port`, `management.server.port`, context path, management base path, and path mapping.
3. Runtime dependencies, exposure/access configuration, Spring Security, and gateway rules.
4. HTTP status, content type, and JSON response body from the endpoint using an authorized account.
5. Module IDs, packages, nested modules, and the normalized dependency graph.
6. `ApplicationModules.verify()` output, plus relevant metrics/traces if the upgrade scope includes observability.

Example moving Actuator onto a dedicated management port:

~~~yaml
management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: "health,info,modulith"
~~~

Here the default URL becomes `http://localhost:9090/actuator/modulith`.

Reading and saving the JSON with PowerShell:

~~~powershell
$endpoint = "http://127.0.0.1:9090/actuator/modulith"
$response = Invoke-WebRequest -Uri $endpoint -UseBasicParsing -ErrorAction Stop

if ($response.StatusCode -ne 200) {
    throw "Expected HTTP 200"
}

$graph = $response.Content | ConvertFrom-Json
$moduleNames = @($graph.PSObject.Properties.Name)
if ($moduleNames.Count -eq 0) {
    throw "Module graph is empty"
}

$response.Content | Set-Content -LiteralPath ".\modulith-before.json" -Encoding UTF8
Write-Host "Recorded $($moduleNames.Count) modules"
~~~

This example runs from an authorized administration host. If the endpoint requires Basic/OAuth/mTLS, supply authentication from secrets or environment variables; never hardcode credentials into scripts or snapshots. Protect the JSON files because they reveal internal package names and dependencies.

To record status codes and headers:

~~~powershell
curl.exe -i "http://127.0.0.1:9090/actuator"
curl.exe -i "http://127.0.0.1:9090/actuator/modulith"
~~~

### 4.1. Verifying Architecture Directly from Source

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithStructureTest {

    @Test
    void verifiesModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);
        modules.verify();
        System.out.println(modules);
    }
}
~~~

`ShopApplication` represents the main application class. `ApplicationModules.verify()` checks the detected structure; it does not ensure the endpoint is exposed over HTTP. If the application customizes module discovery, apply that same customization in **production source**, not only in tests.

## 5. Post-Upgrade Verification Workflow

~~~mermaid
flowchart TD
    A["Capture old version baseline"] --> B["Select compatible Boot + Modulith"]
    B --> C["Build and run with equivalent configuration"]
    C --> D{"GET modulith returns 200?"}
    D -->|No| E["Dependencies, exposure/access, port/path, security, proxy"]
    D -->|Yes| F["Parse JSON and normalize graph"]
    F --> G{"Graph differs from baseline?"}
    G -->|Yes| H["Inspect code/packages, discovery, release notes"]
    G -->|No| I["Verify metrics, traces, and context propagation"]
    H --> I
    I --> J["Write report and regression tests"]
~~~

Keep business code and configuration as constant as possible when isolating framework impact. If you simultaneously refactor the `orders` package, swap gateways, and upgrade versions, separate each cause before drawing conclusions.

### 5.1. Checking the HTTP Contract

| HTTP status | Interpretation | Action |
| --- | --- | --- |
| `200` with JSON | Endpoint is reachable | Proceed to inspect payload |
| `404` | Wrong URL/port/path, missing endpoint, unexposed, or hidden by proxy | Check dependencies, Actuator, routing |
| `401` | Unauthenticated | Check Basic/OAuth/SSO and roles |
| `403` | Unauthorized or blocked by network policy | Check `SecurityFilterChain`/gateway |
| `302` | Redirected to login | Inspect `Location` header |
| `500` | Endpoint initialization/read error or framework integration failure | Inspect exception and auto-config report |
| Timeout / connection refused | Request never reached HTTP server | Check DNS, port, TLS, firewall |

A reverse proxy may intentionally return `404` instead of `403`. When in doubt, compare the public URL against a direct request to the internal management port.

### 5.2. Checking the JSON Contract

Invariants to verify:

- Body is a non-empty JSON object.
- All required modules remain present.
- `basePackage` is a valid string matching expected boundaries.
- `dependencies[]` is an array where every `target` points to an existing module.
- `types[]` contains meaningful dependency type values.
- `parent`/`nested` are optional; required only when nested modules are used.
- Additional fields do not break clients; JSON key ordering does not matter.

For example, these two JSON snippets have identical semantics:

~~~json
{"notifications":{"displayName":"Notifications",
  "basePackage":"com.example.shop.notifications",
  "dependencies":[{"target":"orders",
    "types":["EVENT_LISTENER","USES_COMPONENT"]}]}}
~~~

~~~json
{"notifications":{"dependencies":[{"types":["USES_COMPONENT","EVENT_LISTENER"],
  "target":"orders"}],
  "basePackage":"com.example.shop.notifications",
  "displayName":"Notifications"}}
~~~

Comparing raw JSON strings causes false failures. Sort module IDs, dependency targets, and dependency types before comparing.

## 6. Normalizing and Comparing Semantic Snapshots

Normalization rules:

1. Extract each module ID and sort them.
2. Record `basePackage`, `displayName`, `parent`, and `nested` if present.
3. For each dependency, record `source -> target : sorted(types)`.
4. Sort edges and compare as sets.
5. Report added/removed modules, changed packages, changed edges, and any consumer-required fields.

Example PowerShell script (run once both baseline files exist):

~~~powershell
function Get-ModuleSignature([string]$filePath) {
    $graph = Get-Content -LiteralPath $filePath -Raw | ConvertFrom-Json

    foreach ($property in $graph.PSObject.Properties) {
        $id = $property.Name
        $module = $property.Value

        $edges = @($module.dependencies | ForEach-Object {
            $types = @($_.types | Sort-Object) -join ","
            "{0}>{1}:{2}" -f $id, $_.target, $types
        } | Sort-Object)

        $nested = @($module.nested | Sort-Object) -join ","
        $signature = "{0}|{1}|{2}|{3}|{4}|{5}" -f $id, $module.basePackage, $module.displayName, $module.parent, $nested, (@($edges) -join ";")

        [pscustomobject]@{ Module = $id; Signature = $signature }
    }
}

$before = @(Get-ModuleSignature ".\modulith-before.json")
$after = @(Get-ModuleSignature ".\modulith-after.json")
$diff = Compare-Object -ReferenceObject $before -DifferenceObject $after -Property Module,Signature
$diff | Format-Table -AutoSize
if ($diff) {
    throw "Review module graph difference before accepting upgrade"
}
~~~

The script above enforces a relatively strict contract, including `displayName`. If display names are permitted to change, retain only fields truly required by consumers. Never auto-refresh snapshots whenever a test fails; always review the diff.

| Difference | Cause to investigate |
| --- | --- |
| Module `inventory` disappeared | Root package, nested module, or detection strategy changed |
| Edge `notifications -> orders : EVENT_LISTENER` lost | Listener/event type or module structure changed |
| Added `billing -> orders : USES_COMPONENT` | Cross-module bean dependency introduced |
| Only `displayName` changed | Display metadata differs; may impact dashboards |
| Only key or `types` order changed | Serialization order differs; not necessarily breaking |
| Extra JSON field added | Verify whether consumers tolerate additional fields |

Total module count alone is too weak a check: one lost module and one added module leave the count unchanged.

## 7. Differences Commonly Mistaken for Endpoint Version Changes

### 7.1. Missing Dependency or Missing HTTP Exposure

An application with `spring-modulith-starter-core` does not automatically have the Actuator endpoint. When not using `spring-modulith-starter-insight`, add the proper dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
}
~~~

Enable HTTP exposure:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith"
~~~

`management.endpoints.web.exposure.exclude` takes precedence over `include`. If `modulith` is in the exclude list, including it is not enough.

### 7.2. Boot's Endpoint Access Model

In Boot lines supporting `management.endpoints.access.*`, setting access to `none` can remove the endpoint from the context. Example allowing read-only access only to `health` and `modulith`:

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

Also check `management.endpoints.access.max-permitted`; if set to `none` globally, per-endpoint access rules may not override it. Older Boot versions used different enabled/disabled properties; consult documentation for the exact release.

### 7.3. Changed Management Port or URL

~~~yaml
server:
  port: 8080
management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: /manage
      path-mapping:
        modulith: modules
      exposure:
        include: "health,modulith"
~~~

The effective URL becomes `http://localhost:9090/manage/modules`. The endpoint ID **is still `modulith`**. A `404` at `http://localhost:8080/actuator/modulith` is the expected consequence of configuration, not evidence that the JSON schema changed.

If sharing the main application port, check `server.servlet.context-path`; on a separate management port, also check `management.server.base-path`. Inspect gateway/ingress path rewrites as well.

### 7.4. Spring Security Differences When Upgrading Boot

If you receive `401`/`403`, inspect the filter chain and caller permissions. Match Actuator endpoints by ID using `EndpointRequest.to("modulith")` paired with an appropriate role/scope policy.

An example of a **Spring Boot integration API difference**, not an HTTP URL change:

~~~java
// Spring Boot 3.x
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;

// Spring Boot 4.x
import org.springframework.boot.security.autoconfigure.actuate.web.servlet.EndpointRequest;
~~~

Spring Boot may back off default Actuator security auto-configuration when an application defines a custom `SecurityFilterChain`; review all chains and endpoints. Never apply global `permitAll()` just to silence 401/403 responses. The module graph exposes architectural internals, so allow access only over authorized management channels.

### 7.5. Module Discovery Differences After Upgrade

When HTTP returns 200 but the graph changed, inspect:

- The package of `@SpringBootApplication`, `@Modulithic`, and direct subpackages.
- `@ApplicationModule`, named interfaces, and nested module annotations.
- Whether custom module detection is registered in production source or only in tests.
- Refactors switching direct bean calls to events, which change `dependencies[].types`.
- Differences in runtime classpath, AOT/native image, or IDE classpath.
- Module discovery enhancements or bug fixes in the target release notes.

`ApplicationModules.verify()` can pass in tests while the production endpoint reports a different graph if discovery mechanisms or classpaths differ across environments.

## 8. Post-Upgrade Regression Testing

| Test | Evidence |
| --- | --- |
| Dependency smoke | Runtime contains Actuator and Modulith actuator or insight starter |
| HTTP endpoint | GET to the proper management URL returns 200 and JSON |
| JSON contract | Module IDs, packages, and dependencies match expected types |
| Semantic snapshot | Key modules and edges match baseline |
| Source architecture | `ApplicationModules.verify()` reports zero violations |
| Access control | Authorized user can read; unauthorized user receives 401/403 |
| Event metrics and traces | Runtime data emitted after triggering business flow; context propagation works |

### Example HTTP Contract Test

The JUnit snippet below assumes the application is running on the configured management port with `orders` and `notifications`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;

class ModulithHttpContractTest {

    @Test
    void returnsExpectedModules() throws Exception {
        String url = System.getProperty(
            "modulith.management.url",
            "http://localhost:9090/actuator/modulith"
        );

        var request = HttpRequest.newBuilder(URI.create(url))
            .GET()
            .build();
        var response = HttpClient.newHttpClient().send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        assertEquals(200, response.statusCode());

        JsonNode graph = new ObjectMapper().readTree(response.body());
        assertTrue(graph.isObject());
        assertTrue(graph.has("orders"));
        assertTrue(graph.has("notifications"));
        assertEquals("com.example.shop.orders",
            graph.path("orders").path("basePackage").asText());

        JsonNode dependencies =
            graph.path("notifications").path("dependencies");
        assertTrue(dependencies.isArray());

        boolean pointsToOrders = false;
        for (JsonNode dependency : dependencies) {
            if ("orders".equals(dependency.path("target").asText())) {
                pointsToOrders = true;
                break;
            }
        }
        assertTrue(pointsToOrders);
    }
}
~~~

This is illustrative code: the Java test requires a running HTTP server, a matching Jackson dependency, and environment authentication if the endpoint is secured. When upgrading to Boot 4, verify Jackson imports/mapping against actual dependencies. In CI, pass the URL via test configuration and never hardcode credentials. This sample verifies minimal invariants, while the snapshot in section 6 validates the full graph.

Recommended scenario matrix:

| Scenario | Expected result |
| --- | --- |
| Old version with proper configuration | 200, baseline captured |
| New version with identical source code | 200, valid schema, equivalent graph if no changes expected |
| Remove `modulith` from exposure | Endpoint unreachable over HTTP |
| Change management port or path mapping | New URL works |
| Unauthorized user | 401/403 per policy |
| Intentionally rename package in test branch | Semantic snapshot detects difference |
| Switch event listener to direct call | Dependency type change detected |
| Disable trace exporter | Endpoint may still return 200 while traces stop reaching backend |
| Async context propagation lost | Endpoint still works, but traces break across threads |

## 9. Playbooks for Typical Failures

### A. Endpoint Returns 404 After Upgrade

1. Verify the correct management host/port using `/actuator/health`.
2. Inspect runtime dependencies, ensuring the dependency is not test-only.
3. Check `exposure.include`, `exclude`, and the endpoint access model.
4. Check management base path, path mapping, context path, and proxies.
5. Review startup logs and the condition evaluation report if the endpoint is still absent.
6. Only once HTTP returns 200 should you proceed to JSON data checks.

### B. Returns 200 but a Module Is Missing

1. Parse JSON and compare module IDs and base packages against the baseline.
2. Compare edges as sets and check dependency types.
3. Inspect package layout, module detection, and named interfaces.
4. Run `ApplicationModules.verify()` with matching configuration.
5. Cross-check source code and release notes; confirm intended changes before accepting a new snapshot.

### C. Graph Unchanged but Metrics/Traces Disappear

Check `spring-modulith-starter-insight` or standalone observability artifacts, the Micrometer registry, tracing bridge and exporter, sampling, and `TaskDecorator`/context propagation for async executors. `module.events.published` counts emitted events, not successful listener processing. Do not touch the `modulith` endpoint if the fault lies in an exporter or event lifecycle.

### D. Custom Actuator Security Breaks After Moving from Boot 3 to Boot 4

Check the `EndpointRequest` package, `SecurityFilterChain` configuration, endpoint access properties, and 200/401/403 tests. The HTTP endpoint ID can remain identical even when Java imports or framework security APIs change.

## 10. Change Report and Rollback

A reviewable report should capture:

~~~text
BASELINE:
  Spring Boot: ...
  Spring Modulith: ...
  Commit/image: ...
  Management URL: ...
  GET modulith status: ...
  Graph modules and dependencies: ...

CANDIDATE:
  Spring Boot: ...
  Spring Modulith: ...
  Commit/image: ...
  Management URL: ...
  GET modulith status: ...
  Graph modules and dependencies: ...

DIFF:
  HTTP path and access: ...
  JSON schema: ...
  Added/removed modules: ...
  Dependency edges and types: ...
  Event metrics/tracing/context propagation: ...
  Decision: accept, fix or rollback
~~~

Update the baseline only after the diff has been reviewed. When rolling back a major version upgrade, also evaluate **Event Publication Registry** migrations/schemas and persisted records written by the newer version: the endpoint returning 200 after a rollback **does not prove** event processing and database state are compatible.

## 11. Hands-On Lab

Suppose `com.example.shop` contains three modules—`orders`, `inventory`, and `notifications`—where `notifications` listens to events from `orders`.

1. Run the Spring Modulith 1.4 build with a compatible Spring Boot version, exposing `modulith` on the management network.
2. Capture `modulith-before.json` and runtime metadata.
3. Verify all three modules, their `basePackage` values, and at least one `notifications -> orders : EVENT_LISTENER` edge.
4. Upgrade to a 2.x branch with a compatible Spring Boot version and inspect the runtime classpath.
5. Save `modulith-after.json`, normalize it, and compare against the baseline.
6. Remove `modulith` from exposure and then restore it; explain why the endpoint disappears even though the JSON schema did not change.
7. Change the management port and path mapping; demonstrate that the URL can change while the endpoint ID remains `modulith`.
8. Verify an unauthorized user receives 401/403 while an operations user can read the response.
9. Emit an event between modules, inspect metrics and traces separately, and explain their relationship to the module graph.
10. Write the decision report from section 10, distinguishing framework changes from configuration/architectural changes.

## 12. Self-Assessment Questions

1. Why does upgrading to Spring Modulith 2.x not automatically imply the `modulith` endpoint was renamed?
2. What is the difference between an endpoint ID and the final management URL?
3. When `GET /actuator` lacks a `modulith` link, why is that insufficient to conclude the endpoint was removed?
4. Why can byte-by-byte JSON comparison produce false failures?
5. Why should you verify that `dependencies[].target` references an existing module?
6. If the total module count stays the same while one module disappears, which check catches it?
7. How do `exposure.include`, endpoint `access`, and Spring Security differ?
8. Why can the Java import for `EndpointRequest` change after a Boot upgrade while the HTTP URL stays the same?
9. If the endpoint returns 200 yet tracing shows no data, which components should you inspect?
10. Why does `module.events.published` not prove that listeners processed events successfully?
11. When is it appropriate to accept a new baseline?
12. Why is rolling back code without checking the event registry still risky?

## References

- [Spring Modulith 1.4 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html): endpoint, artifacts, and JSON schema for the 1.4 line.
- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): endpoint and observability for the 2.2 line.
- [Spring Modulith — Compatibility Appendix](https://docs.spring.io/spring-modulith/reference/appendix.html): version cross-reference.
- [Spring Modulith 2.0 GA](https://spring.io/blog/2025/11/21/spring-modulith-2-0-ga-1-4-5-and-1-3-11-released/): Boot 4 / Framework 7 baseline upgrade.
- [Spring Modulith 2.1 GA](https://spring.io/blog/2026/06/11/spring-modulith-2-1-ga-2-0-7-and-1-4-12-released/): 2.1 generation changes.
- [Spring Modulith 2.2 GA](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/): 2.2 generation changes announced on 2026-11-19.
- [Spring Boot 3.4 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.4/reference/actuator/endpoints.html): exposure, access, and security.
- [Spring Boot 4 — Actuator Endpoints](https://docs.spring.io/spring-boot/4.0/reference/actuator/endpoints.html): Actuator security and `EndpointRequest`.
- [Spring Boot — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html): management port and path mapping.
