# Verifying Configuration After Packaging

> **Chapter:** Environment Configuration
>
> **Learning context:** Spring Modulith Documentation & Observability supports generating application module boundary documentation, viewing the module graph, and observing interactions via Actuator, event metrics, tracing, and context propagation. This lesson focuses on verifying that these capabilities **continue working in a packaged Spring Boot application running with real environment configuration**.

## 1. Why Re-Verify After Packaging?

Suppose the `shop` application has three application modules: `orders`, `inventory`, and `payments`. When running inside an IDE, the project reads `application-local.yaml`, tests generate module diagrams cleanly, and logs contain trace IDs. Yet once packaged into an executable JAR and started with the `staging` profile, `/actuator/modulith` returns 404, event metrics show no data, or traces break after an asynchronous step.

These symptoms can stem from **the packaged artifact's classpath**, the active profile, external config files outside the JAR, Actuator access permissions, telemetry exporters, or cross-thread context propagation. Simply running `java -jar` only proves the application boots; it is not enough to prove documentation and observability features are configured properly.

After this lesson, you will be able to:

1. Inspect the exact artifact to be deployed: executable JAR, runtime dependencies, and configuration resources.
2. Determine the **effective configuration** after merging packaged config, profiles, environment variables, and startup arguments.
3. Reconcile the runtime **module graph** against the architecture verified prior to build.
4. Verify Actuator, domain event publication metrics, module-entry spans, and trace context across async boundaries.
5. Design repeatable smoke tests and acceptance criteria to prevent releasing a build that has lost observability.

### Distinguishing Four Verification Layers

| Layer | Question to Answer | Appropriate Evidence |
| --- | --- | --- |
| **Source/build** | Does code obey module boundaries and do doc-generation tests pass? | `ApplicationModules.verify()`, `Documenter`, test results. |
| **Artifact** | Were all classes, resources, and runtime dependencies packaged? | JAR contents, dependency tree, artifact checksum. |
| **Effective configuration** | Which profile is active; where do overrides come from; which port exposes Actuator? | Startup logs, environment config, secured diagnostic endpoints. |
| **Runtime behavior** | Do the module graph, event metrics, and traces actually appear upon requests/events? | Actuator HTTP calls, post-event metrics, traces in collector. |

Two concepts are easy to confuse: the **module graph** describes static dependencies between modules; a **trace** records only interactions emitted during one observed execution. A graph can have edges never exercised by a single request; a trace can miss spans due to sampling, missing instrumentation, or lost context. Both must be checked.

## 2. Preparing the Artifact and Version Boundaries

### 2.1. Aligning Spring Boot and Spring Modulith Versions

Spring Modulith runs on Spring Boot, so compatible dependency versions are essential. The example below illustrates **Spring Modulith 2.2.x with a compatible Spring Boot 4.x application**; if your project is still on Boot 3.x, use a Spring Modulith branch supported for Boot 3.x and consult the matching docs. Never copy example versions blindly into another project.

A minimal Gradle Groovy DSL setup for a runtime test environment:

~~~groovy
dependencies {
    // Illustrative: choose the same Spring Modulith branch across all artifacts.
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')

    // Includes module actuator, instrumentation, and Boot Actuator.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Needed only when exporting metrics in Prometheus format.
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    // Used in tests generating graphs and verifying architecture.
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-docs'
}
~~~

Assume the project already includes the Spring Boot plugin, Spring Boot starter dependencies, and JUnit. `spring-modulith-starter-insight` supplies Modulith's Actuator/observability components; **it does not automatically provision a trace storage backend**. To export traces, add a tracer/exporter and collector address matching your **running Spring Boot version** (such as OpenTelemetry/OTLP or Brave/Zipkin). When only the module structure endpoint is needed, `spring-modulith-actuator` plus `spring-boot-starter-actuator` can be used; when only instrumentation is needed, `spring-modulith-observability-core` can be used.

Check dependencies on the **runtime classpath**, because `compileClasspath` or test classpaths may include libraries absent from the packaged JAR. In Maven/Gradle, pin one unified BOM/version group instead of mixing different versions across Spring Modulith artifacts.

### 2.2. Running Architecture Verification and Doc Generation at Build Time

Example with bootstrap class `com.acme.shop.ShopApplication`:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModulithDocumentationTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }

    @Test
    void generatesDocumentation() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeDocumentation();
    }
}
~~~

`verify()` checks for dependency cycles, illegal internal module access, and declared dependency rules. `Documenter` generates C4/UML diagrams and module canvases for developers, typically written under `spring-modulith-docs` in the build directory. **Documentation files generated during tests do not automatically become HTTP endpoints or get embedded into the executable JAR.** If they must be distributed with a build, define an explicit step to archive/publish documentation as a separate artifact.

Reference build sequence:

~~~bash
# Maven: run tests to verify architecture before packaging.
./mvnw clean verify

# Or Gradle: run tests and build bootJar.
./gradlew clean test bootJar
~~~

Compare the build-time graph/docs against the Actuator module graph served by **the exact packaged artifact**. If you use a custom `ApplicationModuleDetectionStrategy`, place the module detection configuration in **production sources** so runtime sees it; configuration placed only in test sources can produce two divergent models.

## 3. Inspecting Executable JAR Contents

Suppose the release artifact has a fixed name `shop.jar`. For a standard Spring Boot executable JAR:

~~~bash
jar tf shop.jar | grep 'BOOT-INF/classes/application'
jar tf shop.jar | grep 'BOOT-INF/lib/spring-modulith'
jar tf shop.jar | grep 'BOOT-INF/lib/micrometer'
~~~

On PowerShell, replace `grep` with `Select-String`:

~~~powershell
jar tf shop.jar | Select-String 'BOOT-INF/classes/application'
jar tf shop.jar | Select-String 'BOOT-INF/lib/spring-modulith'
jar tf shop.jar | Select-String 'BOOT-INF/lib/micrometer'
~~~

The `BOOT-INF` layout applies to **Spring Boot executable JARs**, not WARs, native images, or custom packaging. Verify:

- Whether expected `application.yaml` / `application-{profile}.yaml` files exist in `BOOT-INF/classes`.
- Whether Spring Modulith Actuator and observability dependencies are on the runtime classpath; starters and transitively resolved dependencies must share consistent versions.
- Whether an actual metrics registry and tracer/exporter exist if Prometheus or trace export is required.
- That the artifact matches the intended build/commit rather than a stale JAR in another directory. Record a SHA-256 hash in deployment logs to cross-check between test and runtime environments.

**Never edit configuration directly inside a released JAR.** Build an immutable artifact and supply environment-specific config externally so you know the exact same code was tested in staging and production. Never embed real secrets, tokens, or passwords inside packaged `application*.yaml` files.

## 4. Running the JAR with Profiles and External Configuration

### 4.1. Understanding Effective Configuration Sources

Spring Boot reads configuration from multiple sources. In typical scenarios, values resolve in ascending precedence as follows:

~~~mermaid
flowchart LR
    A["application.yaml inside JAR"] --> B["application-staging.yaml inside JAR"]
    B --> C["application.yaml outside JAR"]
    C --> D["application-staging.yaml outside JAR"]
    D --> E["OS environment variables"]
    E --> F["Java system properties"]
    F --> G["--property=value flags when running JAR"]
~~~

This diagram shows **a subset of precedence rules** and omits several Spring Boot sources (such as `SPRING_APPLICATION_JSON`, `@PropertySource`, or test sources). `spring.config.import`, location groups, and multi-profile setups follow dedicated loading rules. When diagnosing, consult [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) for your exact version.

Specifically:

- `spring.profiles.active` selects profiles; `application-staging.yaml` has no effect unless `staging` is active.
- `spring.config.additional-location` **adds** config search locations; `spring.config.location` can **replace** default locations and accidentally drop packaged config inside the JAR if misused.
- External config directories and relative paths resolve relative to the **process working directory**, not necessarily the JAR's directory; in Docker/Kubernetes, verify `WORKDIR`, volume mounts, and entrypoints.
- To affect config discovery, very early bootstrap properties such as `spring.config.location` and `spring.config.additional-location` must be passed via environment variables, Java system properties, or command-line arguments.

### 4.2. Staging Example with a Dedicated Actuator Port

Inside the JAR, `application.yaml` keeps minimal defaults:

~~~yaml
spring:
  application:
    name: shop

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
~~~

On the deployment host, `./deploy/config/application-staging.yaml`:

~~~yaml
management:
  server:
    port: 19090
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,metrics,prometheus"
  tracing:
    sampling:
      probability: 1.0
~~~

Run the verified JAR:

~~~bash
java -jar shop.jar \
  --spring.profiles.active=staging \
  --spring.config.additional-location=file:./deploy/config/ \
  --server.port=18080
~~~

The external file must exist. Setting `management.server.port=19090` serves Actuator on a management port instead of application port 18080. This does not mean the management port is automatically secured: restrict it internally, require appropriate authentication/authorization, and avoid public exposure.

Here `management.tracing.sampling.probability=1.0` serves an **isolated smoke test** so required traces are not sampled out; in production, set a rate suited to traffic and operational policy. The `prometheus` endpoint works only if the Prometheus registry dependency is included. Spring Boot typically **exposes only `health` over HTTP by default**, so verify exposure, access level, and security configuration together.

### 4.3. Startup Evidence to Capture

After startup, verify that startup logs confirm **active profile `staging`**, application/management ports, and readiness to serve. If the project logs a safe build/version marker, match that marker against the released JAR. Never log the full `Environment` or secret values.

In a secured test environment, Actuator's `env` / `configprops` endpoints can identify property origins and bound values when exposed under strict access control. These endpoints can contain sensitive info and Spring Boot sanitizes many values by default; never enable `show-values=always` on open systems. When configuration differences cause bugs, inspect **effective values and override origins** rather than merely comparing YAML files.

## 5. Verifying the Application Module Actuator Endpoint

Spring Modulith exposes a module-structure endpoint with ID **`modulith`** when compatible dependencies are present and the endpoint is enabled and accessible. In the example setup:

~~~bash
curl -fsS http://localhost:19090/actuator/health
curl -fsS http://localhost:19090/actuator
curl -fsS http://localhost:19090/actuator/modulith
~~~

Illustrative sample response from `/actuator/modulith`:

~~~json
{
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.acme.shop.inventory",
    "dependencies": []
  },
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.acme.shop.orders",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["EVENT_LISTENER", "USES_COMPONENT"]
      }
    ]
  }
}
~~~

**This is purely illustrative data**, not a graph from a specific project. Real responses are keyed by module name; common fields include `displayName`, `basePackage`, `dependencies[].target`, and `dependencies[].types`. Nested modules may also include `parent`/`nested` metadata.

To verify properly after packaging:

1. Check for a successful HTTP status and confirm the response contains all expected modules.
2. Compare **module names, packages, dependency edges, and dependency types** against build-time docs/graphs.
3. Look for missing modules caused by different package scanning, test-only detection configuration, or missing runtime dependencies.
4. If the graph differs from the approved baseline, treat the divergence as an **architectural change requiring explanation**; never "fix" it by arbitrarily widening module access.

This endpoint **publishes the architectural model**; it does not replace running `ApplicationModules.verify()` in CI nor prove every module interaction is traced. Package names and dependency relationships can be architecturally sensitive, so restrict access to authorized operators.

## 6. Verifying Event Metrics After Real Application Activity

Spring Modulith observability supports metrics for domain event publication:

| Micrometer Metric Name | Meaning |
| --- | --- |
| `module.events.published` | Aggregate counter of published domain events. |
| `module.events.published.{moduleIdentifier}.{simpleEventTypeName}` | Counter broken down by module and event type. |

Common tags include `module.identifier`, `module.name`, and `module.event.type` (depending on the metric). Tags containing order IDs, user IDs, or request IDs cause very high cardinality and inflate storage costs, so keep them out of metrics.

A verification workflow with clear causality:

1. Record the initial counter value (if it already exists).
2. Invoke **a test business API** that actually publishes an event, such as creating a valid order in an isolated test environment.
3. Query `/actuator/metrics/module.events.published` after processing.
4. Check the metric count and expected module/event tags; if per-event counters exist, confirm they updated as well.
5. If using Prometheus, read `/actuator/prometheus` from the internal network and verify the metric translated into Prometheus naming conventions.

~~~bash
# After publishing a test event.
curl -fsS http://localhost:19090/actuator/metrics/module.events.published
curl -fsS http://localhost:19090/actuator/prometheus
~~~

**Do not infer a "missing metric" from a counter that has never been initialized:** some meters appear only after the first event is recorded. Verify the event type, emitting module, active registry, `metrics` endpoint exposure, and absence of metric filters. Seeing the counter increment does not prove the listener succeeded; those are two separate steps.

When using the **Event Publication Registry** to back transactional listeners, also inspect completion/failure status of event publications according to your project's registry setup. Never enable `spring.modulith.events.republish-outstanding-events-on-restart` indiscriminately just to make metrics move: replay behavior risks duplicate processing, especially in multi-instance deployments.

## 7. Verifying Tracing and Context Propagation

### 7.1. Conditions for Creating and Seeing Traces

Spring Modulith can instrument Spring components belonging to an **application module's API**, emitting module-entry spans when calls cross module boundaries. Spans can carry attributes such as:

- `module.identifier`: module identifier.
- `module.name`: module name.
- `module.method`: invoked method.
- `module.invocation-type`: Spring bean call or event listener.

A trace observability backend (such as an OTLP collector and trace UI, or Zipkin) **is not created merely by adding Modulith Insight**. You need Micrometer Tracing dependencies, a tracer/exporter, an exporter endpoint configuration, and network connectivity to the collector matching your Spring Boot version. When metrics exist without traces, check the **tracing bridge/exporter** and sampling before suspecting the module graph.

Typical observability flow:

~~~mermaid
sequenceDiagram
    participant C as API client
    participant O as orders module
    participant E as Domain event
    participant I as inventory listener
    participant T as Trace collector
    C->>O: POST order (trace context)
    O->>O: Create order
    O->>E: Publish OrderPlaced
    E-->>I: Delivery (may be async)
    I->>I: Update inventory
    O-->>C: Response
    O-->>T: Export span(s)
    I-->>T: Export span(s)
~~~

This is a sample business diagram; listener timing and parent/child span relationships depend on executor configuration, transactions, sampling, and trace context propagation.

### 7.2. Verifying Across Asynchronous Boundaries

In synchronous same-thread execution, observation/trace context usually lives in `ThreadLocal`. With `@Async`, custom executors, message brokers, or Reactor, context can be lost without proper propagation wiring. Two separate spans may still appear without linking into the same trace, leading to a false diagnosis that "the module did not receive the event."

Verification checklist:

1. Send a test request searchable via a **correlation ID containing no personal data**.
2. Confirm spans in the calling module and receiving module belong to the expected trace; inspect parent/child hierarchy or span links per actual instrumentation mechanics.
3. For custom executors, check **Micrometer Context Propagation** and `ContextPropagatingTaskDecorator`; for Spring Boot auto-configured executors, check propagation properties supported in your Boot branch.
4. For Reactor, check matching context propagation configuration; for HTTP calls, ensure clients are built using tracing-instrumented builders.
5. Cross-check log `traceId`/`spanId`, trace records in the collector, and listener completion timestamps; never rely on a single log line.

Example properties **to verify against your Spring Boot version's documentation**:

~~~yaml
# Depending on Spring Boot version and execution type, these options may be helpful.
spring:
  reactor:
    context-propagation: auto
  task:
    execution:
      propagate-context: true
~~~

These two properties illustrate configuration directions for Spring Boot branches that support them; **do not apply them blindly** if the project defines custom task executors or uses a Boot version that ignores them. When providing your own executor, register a task decorator matching your Spring Framework API and test real thread hops.

### 7.3. Trace Acceptance Criteria

With 100% sampling in a smoke-test environment, a successful request produces spans at the ingress point, instrumented module APIs, and active event listeners as designed. In the collector UI, inspect module tags and span relationships. If the listener runs post-commit/asynchronously, account for processing/export lag; never declare failure solely because a trace is not visible the instant the HTTP response returns.

Traces do not capture every internal call inside a module, nor do they prove the architectural contract is valid. Correlate traces with the module graph and `verify()` results to evaluate behavior across module boundaries properly.

## 8. Repeatable Post-Packaging Smoke Test

Build a small test suite running only in test environments with appropriate backing services. Never use real customer order data or real secrets in fixtures.

~~~text
Input:
  artifact: shop.jar (checksum recorded)
  profile: staging
  external config: ./deploy/config/application-staging.yaml
  application port: 18080
  management port: 19090

Gate 1 - Bootstrap:
  - Process starts cleanly with the expected artifact/profile.
  - No binding errors, missing beans, missing dependencies, or critical exporter failures.

Gate 2 - Configuration:
  - External config is read from the expected location; port/exposure overrides apply.
  - Management endpoints are reachable only via authorized networks/identities.

Gate 3 - Module graph:
  - /actuator/modulith returns a valid response.
  - Module names/packages/dependencies match the approved baseline.

Gate 4 - Observability:
  - Trigger a business call emitting 1 test domain event.
  - module.events.published counter reflects expected data.
  - Trace traverses module API and listener as expected; module tags are present.

Gate 5 - Regression and release:
  - Order and listener processing succeed end-to-end.
  - Sufficient logs/metrics/traces exist for lookup without leaking secrets.
  - Archive gate results alongside release version/config fingerprint.
~~~

### Quick Diagnostic Matrix

| Post-Packaging Symptom | Likely Cause | First Checks |
| --- | --- | --- |
| Runs in IDE, `java -jar` fails to boot | Wrong profile, missing secret, unavailable datasource/broker, external config not loaded. | Startup logs, active profiles, working directory, config locations, runtime dependencies. |
| `/actuator/health` responds, `/actuator/modulith` = 404 | Missing `spring-modulith-actuator`/Insight, unexposed, endpoint disabled, or wrong path/port. | JAR contents, endpoint discovery, management port/base path, access policy. |
| `/actuator/modulith` = 401/403 | Security blocks endpoint. | Authentication, roles, ingress/proxy, and `SecurityFilterChain`. Never disable security on open environments to test. |
| Graph differs from test diagram | Different runtime classpath/package scanning; test-only detection strategy; stale artifact. | Compare build metadata, artifact markers, custom strategy location, dependency versions. |
| `/actuator/metrics` works yet event counter missing | No event emitted yet, missing observability module/registry, metric filters. | Emit a test event and re-check; check registry and runtime dependencies. |
| Counter increments yet listener never finishes | Listener failure, slow async work, transaction rollback, or event registry error. | Exception logs, event publication status, retry mechanism, final business state. |
| Request logs exist yet traces are absent | Sampling, missing tracer/exporter, wrong collector address, or network block. | Test sampling rate, runtime deps, exporter logs, and collector. |
| Trace breaks across `@Async` | Missing context propagation across thread hop. | Executor, task decorator, correlation IDs, and trace linkage. |
| Metrics exist yet Prometheus cannot scrape | Missing Prometheus registry, unexposed endpoint, or firewall/target mismatch. | `/actuator/prometheus` on management port and scrape target config. |

**Distinguishing HTTP status codes:** 404 means missing/unexposed endpoint or wrong path; 401/403 is an authorization issue; connection refused/timeout usually points to port, network, or process issues. When Actuator runs on a dedicated port, make sure you are not querying the business API port by mistake.

## 9. Container Packaging and Operational Configuration

When releasing via Docker/Kubernetes, apply the same **post-build artifact verification** principles to the container image:

- Confirm the image contains the exact JAR and runtime dependencies; keep the image digest immutable between staging and production.
- Check `ENTRYPOINT`, `WORKDIR`, `SPRING_PROFILES_ACTIVE`, `SPRING_CONFIG_ADDITIONAL_LOCATION`, volume mount paths, and read permissions on config directories.
- Query Actuator using the container's port and network namespace; distinguish container ports from host/Service ports.
- Ship logs, metrics, and traces to the environment's collectors; verify collector endpoints, TLS, and network policies.
- Across multiple replicas, compare graphs and effective config between replicas; differing graphs for the same version indicate inconsistent classpaths/images or mismatched config.

Never expose `env`, `configprops`, `modulith`, or deep diagnostic endpoints directly to the Internet. Enforce least privilege, minimal exposure, and keep secrets in a Secret Manager or secure volume. An endpoint reachable only on `localhost` inside a container is not automatically public; conversely, a misconfigured Service/Ingress can accidentally expose the management port.

### Example Environment Variable and Command-Line Verification

~~~bash
# Pass early bootstrap properties via the process environment.
SPRING_PROFILES_ACTIVE=staging \
SPRING_CONFIG_ADDITIONAL_LOCATION=file:/opt/shop/config/ \
java -jar /opt/shop/shop.jar
~~~

In Windows PowerShell, set environment variables in the **current shell process** before starting the JAR:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = 'staging'
$env:SPRING_CONFIG_ADDITIONAL_LOCATION = 'file:C:/shop/config/'
java -jar C:/shop/shop.jar
~~~

Config outside the JAR overrides defaults packaged inside the JAR; if the command line also overrides the same property, command-line arguments generally take higher precedence. Record a **secret-free** "config fingerprint": active profiles, config locations, approved feature flags, dependency versions, and artifact checksum.

## 10. Applied Exercise

**Scenario:** A Spring Boot project generated its module canvas in CI; after deploying `shop.jar` to staging, the ordering API works, yet `/actuator/modulith` returns 404 and traces contain only HTTP spans with no `inventory` spans.

**Exercise requirements:**

1. Do not change business code right away. Check whether the JAR contains `spring-modulith-starter-insight` (or equivalent artifacts) and trace exporter dependencies.
2. Verify the active profile, management port, endpoint exposure/access policies, and actuator path. If a dependency is missing, rebuild the artifact instead of editing config to "rescue" missing classes.
3. Reconcile the `orders` → `inventory` graph from `/actuator/modulith` against CI documentation and `ApplicationModules.verify()` results.
4. Trigger a test event and record `module.events.published` before and after. Inspect listener execution, especially if asynchronous.
5. Check the exporter, collector, and context propagation, then locate a trace containing module-entry spans. If spans exist yet lose linkage across threads, fix the executor/context wiring rather than modifying the module graph.

**Target outcome:** the exact tested JAR boots with valid staging config; the runtime graph matches the baseline; event counters increment upon matching actions; module spans are collected or clearly explained if the path is uninstrumented; Actuator is secured; and verification evidence is archived with the release.

## 11. Key Takeaways

- **Packaged config does not equal effective config:** profiles, external files, OS env vars, and CLI flags can make runtime behavior diverge from the IDE.
- **Generating module docs at build time** and **querying the Actuator graph at runtime** are complementary checks. `Documenter` does not turn diagram files into HTTP endpoints.
- **Actuator `modulith`** requires the right runtime dependencies, endpoint availability/exposure, and access permissions; its response graph reflects the static model.
- **Event metrics** require event publication flows; **module-entry spans** require instrumentation and a tracing stack; **continuous traces** across async boundaries require context propagation.
- Smoke tests should run against **the exact deployable artifact**, checking health, effective config, module graph, metrics, traces, and access controls as a release gate.

### Official Documentation References

1. [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, `/actuator/modulith`, module spans, and event metrics.
2. [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): `Documenter`, UML/C4, and module canvas.
3. [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`.
4. [Spring Modulith — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html): Modulith properties per release branch.
5. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): precedence order and config loading locations.
6. [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): availability, exposure, and security.
7. [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracers, exporters, and sampling.
8. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): propagating observation context in async/reactive flows.

When working on a specific version, follow the documentation pinned to your active Spring Modulith/Spring Boot branch: property keys, starters, and telemetry features can vary between Boot 3.x/4.x and Modulith release lines.
