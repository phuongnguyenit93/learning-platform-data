# Controlling Drift Between Configuration and Code

In a Spring Boot application structured with Spring Modulith, source code may strictly obey *application module* boundaries, yet the system still behaves differently across developer machines, staging, and production. For instance, the module diagram shows `orders → inventory`, while an event listener is instantiated in staging yet disappears in production due to a profile setting. In another case, events are published, yet tracing fails to link spans because the async flow lacks **context propagation**.

The lesson **Controlling Drift Between Configuration and Code** belongs to the **Environment Configuration** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. It combines Spring Modulith for documenting application module boundaries, Spring Boot Actuator for inspecting runtime state, Micrometer for observing event metrics and tracing, and a deployment configuration verification workflow. The goal is to turn differences between **expected architecture**, **loaded configuration**, and **actual behavior** into something verifiable, explainable, and monitorable.

> Packages, services, URLs, YAML files, and values in examples are for learning purposes only. Depending on the Spring Boot/Spring Modulith release line, artifact names and ways of enabling endpoints or instrumentation may differ; keep dependencies aligned within the same version family. Java examples assume Spring Boot 3.x, Jakarta Bean Validation, and a JDK supporting `record`. Never put real passwords or tokens in docs or logs.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish which architectural aspects must be enforced in code versus which may vary via environment configuration.
2. Identify sources of *configuration drift*: profiles, property sources, environment variables, ConfigData, bean conditions, endpoint exposure, sampling, and deployment mechanisms.
3. Use `ApplicationModules.verify()` to check static boundaries and Spring context tests to verify which beans actually exist in each environment.
4. Compare generated module graphs/canvases from code against Actuator, event metrics, and tracing at runtime.
5. Diagnose scenarios where architectural docs look right yet cross-module tasks do not run or traces break.
6. Define acceptance criteria for configuration changes before promoting to production.

## 2. Why Can Configuration Diverge from Code?

Three complementary layers of truth exist:

```mermaid
flowchart TD
    A["Java source code and packages<br/>@ApplicationModule, @NamedInterface"] --> B["ApplicationModules<br/>verify + module graph"]
    A --> C["Spring ApplicationContext"]
    D["Runtime configuration<br/>profiles + properties + env + secrets"] --> C
    C --> E["Instantiated<br/>Beans/Listeners/Adapters"]
    C --> F["Actuator + observability<br/>metrics / tracing"]
    E --> G["Actual business behavior"]
    G --> F
    B -. "Compare with runtime" .-> F
```

**Static architecture layer:** Spring Modulith analyzes packages and declarations such as `@ApplicationModule`, `@NamedInterface`, or `allowedDependencies` rules. This model answers "which modules exist, what APIs do they expose, and which modules may depend on which?"

**Runtime configuration layer:** Spring Boot merges property sources, active profiles, and bean conditions to construct the `ApplicationContext`. This layer answers "which adapters, listeners, executors, and exporters are **actually instantiated** in the running process?"

**Operational layer:** Spring Modulith Actuator, Micrometer meters, traces, logs, and business checks answer "were requests/events processed, how long did they take, and which step failed?" Operational telemetry does not replace static boundary checks.

Key takeaway: **a passing `verify()` does not guarantee runtime configuration is right**, and **a successful business call does not prove the module dependency graph is valid**. Both must be checked.

### 2.1. Common Types of Drift

| Drift Type | Example | Impact |
|---|---|---|
| Architecture/code drift | A class in `orders` imports a class in `inventory.internal` | Boundary violation even though code compiles |
| Detection drift | Test/CI and runtime use different module detection strategies | Module graph, Actuator, and instrumentation scope diverge |
| Configuration drift | Staging enables a listener, production disables it via a property | Event is published yet no consumer handles it |
| Wiring drift | A `@ConditionalOnProperty` bean is omitted from the context | Missing adapter or wrong implementation active |
| Observability drift | Sampling/registry/exporter differs between environments | Business logic runs yet traces or meters are missing |
| Infrastructure drift | Collector, broker, firewall, credentials, or DNS differ | Modules are fine yet integration/operations fail |
| Documentation drift | Diagrams were generated from an older commit | Docs no longer describe the deployed binary |

Do not lump every issue under "configuration error." Fixing it properly requires knowing which layer drifted.

## 3. Defining the Source of Truth for Each Decision

Before writing configuration, teams must clearly assign which decisions belong to architecture and which may vary at deployment time.

| Decision | Appropriate Source of Truth | How to Enforce |
|---|---|---|
| Which packages are application modules | Code, annotations, consistent detection strategy | `ApplicationModules.of(…).verify()` |
| APIs exposed by a module | Public types, `@NamedInterface`, and contracts | Architecture tests + module canvas review |
| Which modules may call which | `allowedDependencies` and approved architecture | Architecture tests + diagram diffs |
| Which HTTP endpoint an environment uses | ConfigData, deployment environment | Validated `@ConfigurationProperties` + smoke tests |
| Which adapter runs per profile | `@Profile` / `@ConditionalOnProperty` | Profile-specific context tests |
| Whether events must be processed | Business policy and approved config | Listener bean checks + end-to-end event tests |
| Which Actuator endpoints are exposed | Runtime config, network/authorization | Check actual endpoints in the target environment |
| Tracing sampling rate and exporter | Observability and collector config | Trace smoke tests + exporter health |
| Secrets, keystores, tokens | Secret manager / protected env vars | Verify presence and permissions; never print values |

**Design principle:** configuration may vary URLs, timeouts, thresholds, sampling, or environment-specific implementations within **tested behavioral bounds**. Never use profiles to silently alter API contracts or bypass module boundaries. Turning a component into an independent module should be handled as a reviewed architectural change with migration.

## 4. Running Example: Order Application

Suppose an application has three top-level modules:

```text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── package-info.java
│   ├── OrderPlaced.java
│   └── internal/
│       └── OrderService.java
├── inventory/
│   ├── InventoryOperations.java
│   └── internal/
│       └── InventoryService.java
└── fulfillment/
    ├── FulfillmentOperations.java
    └── internal/
        ├── FulfillmentListener.java
        ├── DeliveryGateway.java
        └── HttpDeliveryGateway.java
```

The application is split by business responsibility: `orders` emits events when orders are placed, `inventory` manages stock, and `fulfillment` handles delivery. Spring Modulith verifies dependencies and generates documentation. Listener and gateway beans can be toggled conditionally at runtime.

### 4.1. Defining Boundaries in Code

Example `package-info.java` for the `orders` module:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

This enforces a constraint at the architectural model level: if a class in `orders` begins referencing another module outside allowed dependencies, Spring Modulith checks detect the violation. Depending on design, `allowedDependencies` can be omitted when strict restriction is unnecessary; never use it to mask runtime errors like missing beans or network failures.

Example event published in the API package of `orders`:

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

Place event types in an API package accessible to other modules; never hide cross-module contracts inside `orders.internal`.

Basic bootstrap class:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Placing `ShopApplication` in a consistent root package avoids scanning discrepancies between tests and the running process. If the project uses a custom module detection strategy, register and run it identically in tests and at runtime; never keep core configuration solely in test sources.

### 4.2. Locking Architecture with a Dedicated Test

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test runs against code, verifying module boundaries and dependencies per Spring Modulith's model. It needs no real HTTP endpoints. Passing gives **proof of static architecture**, not proof that listeners, exporters, or gateways are instantiated under the production profile.

## 5. Defining Typed Configuration and Validating Early

Stringly-typed configuration scattered across classes is hard to compare and prone to key typos. Spring Boot encourages grouping properties into typed `@ConfigurationProperties`.

A configuration contract for the `fulfillment` adapter:

```java
package com.example.shop.fulfillment.internal;

import java.time.Duration;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "shop.delivery")
@Validated
public record DeliveryProperties(
        @NotBlank
        @Pattern(regexp = "http|stub")
        String channel,

        @NotNull
        Duration timeout
) {}
```

For Bean Validation to run, the project needs a compatible validation dependency such as Spring Boot's validation starter. `@ConfigurationPropertiesScan` on the application registers this record. When `channel` is missing or unsupported, binding/validation can fail startup with a clear configuration error rather than waiting for the first request.

Base configuration `application.yml` can hold **non-secret** defaults:

```yaml
spring:
  application:
    name: shop

shop:
  delivery:
    channel: http
    timeout: 5s

management:
  endpoints:
    web:
      exposure:
        include: health,info
  tracing:
    sampling:
      probability: 0.1
```

In development, `application-dev.yml` may select a stub gateway:

```yaml
shop:
  delivery:
    channel: stub
    timeout: 1s

management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
```

In production, `application-prod.yml` locks down critical behavior:

```yaml
shop:
  delivery:
    channel: http
    timeout: 3s

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

These files only illustrate per-profile properties. Choose tracing sampling rates based on traffic, cost, and diagnostic needs; setting `0.1` does not guarantee every request is traced. `modulith` and `metrics` exist only if corresponding dependencies/auto-configurations are present, and exposure still depends on Actuator security.

### 5.1. Configuration Source Rules

Spring Boot merges sources such as `application.yml`, `application-{profile}.yml`, config imports, environment variables, command-line arguments, and platform-provided sources. Higher-precedence sources override lower ones according to Spring Boot's property source rules.

Consequently, a value in Git **does not equal** the runtime value. For example, `SHOP_DELIVERY_CHANNEL` can override `shop.delivery.channel` if injected by the deployment platform. Inspect effective values in `Environment` or bound configuration while protecting sensitive values.

Furthermore, **the active runtime profile** must be verified directly. Never infer the active profile merely from a deployment folder or hostname. Typically `SPRING_PROFILES_ACTIVE=prod` activates production settings, yet multiple profiles and extra config sources may apply.

### 5.2. Keep Secrets Out of Architectural Documentation

Passwords, tokens, private keys, and sensitive connection details belong in a secret manager or secret-provisioning system. In configuration logs/diffs, record only **key names, config source, presence, and validation status**. When verifying whether two environments share a certificate or secret config, use policy-approved safe metadata like issuer, expiry, or fingerprint; never dump raw values.

## 6. Distinguishing Bean Conditions from Application Module Boundaries

Spring Boot decides which beans exist via `@Profile`, `@ConditionalOnProperty`, `@ConditionalOnClass`, and other conditions. Spring Modulith still treats package/module structure as the architectural boundary.

Example of two implementations for one gateway port:

```java
// Illustrative code: each top-level type goes in its own file
package com.example.shop.fulfillment.internal;

interface DeliveryGateway {
    String transportName();
}

// Adapter for real environments
@org.springframework.stereotype.Component
@org.springframework.boot.autoconfigure.condition.ConditionalOnProperty(
    prefix = "shop.delivery",
    name = "channel",
    havingValue = "http"
)
class HttpDeliveryGateway implements DeliveryGateway {
    @Override
    public String transportName() {
        return "http";
    }
}

// Adapter for testing/local runs
@org.springframework.stereotype.Component
@org.springframework.context.annotation.Profile({"dev", "test"})
@org.springframework.boot.autoconfigure.condition.ConditionalOnProperty(
    prefix = "shop.delivery",
    name = "channel",
    havingValue = "stub"
)
class StubDeliveryGateway implements DeliveryGateway {
    @Override
    public String transportName() {
        return "stub";
    }
}
```

In a real project, `HttpDeliveryGateway` needs an HTTP client, proper credentials, and real transport logic. Here both classes simply illustrate condition mechanics. Benefits of this design:

- `shop.delivery.channel=http` selects the HTTP adapter.
- `shop.delivery.channel=stub` instantiates the stub only when `dev` or `test` is active.
- A production profile accidentally configured with `channel=stub` yields no `DeliveryGateway` bean. If a service requires injecting that interface, the app **fails fast at startup** instead of silently running a stub in production.
- Regardless of which bean is created, both implementations remain inside `fulfillment`'s internal area; switching profiles does not create extra application modules.

To actually fail fast, a required consumer must inject the gateway or a test must check adapter bean counts; merely declaring conditions will not trigger an error if nothing requests the bean.

### 6.1. Avoiding Silent Fallbacks

A common mistake is writing:

```java
@ConditionalOnMissingBean(DeliveryGateway.class)
DeliveryGateway defaultGateway() {
    return new NoOpDeliveryGateway();
}
```

If the real bean is missing due to misconfiguration, a fallback lets the app boot and silently skip business work. `NoOpDeliveryGateway` above is just an illustrative name. If a fallback is genuinely intended, document the policy clearly and test it per profile. For mandatory production behavior, prefer explicit startup failure over silent no-ops.

### 6.2. Guarding Against Unsupported Options

Annotating `@Pattern(regexp = "http|stub")` alone does not distinguish environment policies. Production must also enforce `channel=http` and exactly one active adapter. Both invariants should be verified by tests below rather than hoping operators never set the wrong profile.

## 7. Two Test Suites That Must Go Together

### 7.1. Testing Architectural Invariants

Keep the `ApplicationModules.of(ShopApplication.class).verify()` test from Section 4 in CI. When visual documentation is needed, generate the module graph from the same commit build:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void documentVerifiedModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

Artifacts produced by `Documenter` reflect the module model detected from code. Output paths and formats depend on build config/version; store or attach docs as build artifacts tagged with the commit ID. Avoid standalone wiki diagrams whose source commit is unknown.

### 7.2. Testing Wiring per Profile

Add an integration test for the production profile:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.fulfillment.FulfillmentOperations;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(properties = "shop.delivery.channel=http")
@ActiveProfiles("prod")
class ProductionWiringTests {

    @Autowired
    ApplicationContext context;

    @Test
    void fulfillmentApiIsAvailable() {
        assertThat(context.getBeansOfType(
                FulfillmentOperations.class)).hasSize(1);
    }
}
```

This example assumes a bean implementing `FulfillmentOperations` exists, making it a template for a full application. In a minimal lab containing only the gateway interface, replace the assertion to check the gateway bean from a test in an allowed package.

Add tests for `dev` and `prod` under their respective conditions, especially for beans required by critical business flows. Never test only `@ActiveProfiles("test")` and assume it proves production wiring; different profiles activate different conditions.

### 7.3. Distinguishing What Each Test Answers

| Check Type | Question Answered | Limitation |
|---|---|---|
| `verify()` | Are there dependency cycles, internal access, or boundary violations? | Does not know which beans are created in production |
| `@SpringBootTest` + profile | Does the `ApplicationContext` contain the required beans/config? | Does not prove real DNS, brokers, or collectors work |
| `@ApplicationModuleTest` | Does a single module bootstrap and pass within its target scope? | Slice scope may differ from full production context |
| Contract/integration test | Does a cross-module use case work with real adapters? | Does not cover all feature flags and production load |
| Runtime smoke test | Does the running binary satisfy expected behavior and health? | Covers only the exercised paths |

**Principle:** architecture tests do not replace configuration tests; configuration tests do not replace measuring behavior and tracing once deployed.

## 8. Verifying with Actuator and Module Metadata

Spring Modulith provides an Actuator endpoint exposing module model information when compatible dependencies and auto-configuration are present. With Spring Boot Actuator, the endpoint is typically reachable at `/actuator/modulith` when exposed. In an authorized dev/test environment, for example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics,conditions,configprops
```

**Use this broad exposure only in access-controlled environments.** `conditions` and `configprops` can disclose internal application structure and configuration metadata; enforce authentication, authorization, a private management network, and sanitization rules. In production, expose only the minimum required.

Commands to inspect metadata:

```bash
curl --fail --silent \
  http://localhost:8080/actuator/modulith

# Check application health:
curl --fail --silent \
  http://localhost:8080/actuator/health
```

What to inspect:

- Whether the module list and base packages match the verified build.
- Whether `dependencies` and parent/nested module details (if any) match the intended architecture model.
- Whether the running process's version and build match the commit that generated documentation.
- If the endpoint returns 404, verify Spring Modulith Actuator dependencies, exposure settings, management path, and security before concluding "the app has no modules."

**Important limitation:** `/actuator/modulith` shows the module model, not every instantiated bean or effective property. To inspect conditions, check `/actuator/conditions`; to inspect bound properties, use `/actuator/configprops` with strict access control; to prove a real service processes events, run integration/operational tests.

### 8.1. Comparing Environments Without Exposing Secrets

Design an audit snapshot (*configuration evidence*) storing only:

| Field | Example | How to Collect |
|---|---|---|
| Artifact ID | Commit SHA / image digest | Build/deployment metadata |
| Active profiles | `prod` | Controlled app metadata/config |
| Module IDs/dependencies | `orders → inventory` | `ApplicationModules` + Actuator |
| Required bean presence | `fulfillmentListener = present` | Context tests / conditions |
| Config contract | `shop.delivery.channel=http` | Validated `@ConfigurationProperties`; non-sensitive keys only |
| Endpoint exposure | `health, info` | Actuator/discovery per permissions |
| Tracing availability | Exporter reachable / spans ingested | Collector smoke test |
| Event behavior | Publish, consume, failure counts | Metrics/logs/traces per policy |

This snapshot can serve CI, deployments, and audits. Focus on **properties allowed to differ**; do not force every environment to share identical URLs, timeouts, or sampling rates when differences are justified operational choices.

## 9. Event Metrics: Same Code, Different Numbers

Spring Modulith provides observability for module interactions and event publications via Micrometer. Depending on version and registry, it can emit metrics for published events, often illustrated by logical names like `module.events.published` with module/event-type metadata.

When interpreting metrics, verify:

1. Are compatible instrumentation/observability dependencies present?
2. Are the meter registry and exporter initialized under the active profile?
3. Was the event actually published, or merely instantiated as a Java object?
4. Were metrics successfully scraped/shipped to the backend?
5. Were names/tags transformed by the registry on export (for instance, Prometheus naming vs. Micrometer logical names)?
6. Did sampling or filters in the telemetry pipeline drop expected data?

Probe the metrics endpoint where configured and access-controlled:

```bash
curl --fail --silent \
  http://localhost:8080/actuator/metrics

# Use if the corresponding logical meter is registered:
curl --fail --silent \
  http://localhost:8080/actuator/metrics/module.events.published
```

Do not treat an absent meter as proof that "no events occurred"; either no event has been published yet or instrumentation is inactive.

More importantly: **a published-event counter does not prove a listener processed the event successfully**. If configuration excluded the listener from the context, the publisher still increments the counter while the expected business work never runs. Pair publish counters with processing metrics, traces, correlation logs, or business state checks.

## 10. Configuration-Dependent Tracing and Context Propagation

Spring Modulith observability can emit spans at module interaction boundaries when compatible instrumentation is enabled. Micrometer Tracing links spans, and exporters/collectors make them searchable in operations.

Suppose a use case:

```mermaid
sequenceDiagram
    participant API as HTTP API
    participant O as orders
    participant F as fulfillment
    participant Q as Async Executor
    participant C as Tracing Collector

    API->>O: placeOrder()
    O->>O: publish OrderPlaced
    O-->>API: accepted
    O->>Q: schedule event listener
    Q->>F: handle OrderPlaced
    F-->>C: span/observation if context intact
```

In staging, tracing may link `orders` and `fulfillment` spans. In production, running the exact same binary, the listener span might land in a separate trace or fail to reach the collector because:

- The listener runs on a thread pool where **trace context is not propagated** to worker threads.
- The active executor is not the one configured with a task decorator.
- The observability/tracing bridge or exporter differs across environments.
- A low sampling ratio omitted that specific request.
- Collector networking/credentials failed while business logic kept running.
- The call bypassed the instrumented API/bean boundary.

One way to configure a context-propagating executor on supported Spring Framework versions:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncConfig {

    @Bean("businessEventsExecutor")
    ThreadPoolTaskExecutor businessEventsExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.setThreadNamePrefix("business-event-");
        executor.initialize();
        return executor;
    }
}
```

When using `@Async("businessEventsExecutor")` or a matching event multicaster configuration, ensure **the processing flow actually executes on this executor**. This snippet does not automatically alter every listener or replace the Micrometer context-propagation dependency. When using Spring Modulith event publication with its own dispatch mechanics, inspect your running version's actual dispatch and executor configuration.

For events crossing brokers or separate processes, decorating an in-JVM executor is insufficient; propagate context via message headers per your messaging standard/library, without blindly trusting metadata from untrusted origins. Business correlation IDs remain essential when sampling or network faults cause missing traces.

## 11. Practice Case: Module Graph Is Valid Yet Listener Does Not Run in Production

### 11.1. Establishing the Symptoms

The application publishes `OrderPlaced` from `orders`; `fulfillment` has a listener to initiate delivery. After deployment:

- Architecture test `verify()` passes.
- The module graph and `/actuator/modulith` still describe the expected modules.
- In staging, orders create delivery tasks.
- In production, orders are persisted yet no delivery task is created.
- Event publish counters may still rise while no listener processing spans appear.

Code introducing the divergence:

```java
package com.example.shop.fulfillment.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    prefix = "shop.fulfillment",
    name = "listener-enabled",
    havingValue = "true"
)
class FulfillmentListener {

    @EventListener
    void on(OrderPlaced event) {
        // Illustrative: invoke application service to initiate delivery.
        // In a real app, idempotency and error handling are required.
    }
}
```

Staging configuration:

```yaml
shop:
  fulfillment:
    listener-enabled: true
```

Production accidentally receives a deployment override:

```yaml
shop:
  fulfillment:
    listener-enabled: false
```

`@ConditionalOnProperty` prevents `FulfillmentListener` from **being instantiated** in production. The Java dependency between `fulfillment` and the `orders` event API remains in source code, so the module graph and `verify()` stay unchanged.

### 11.2. Evidence-Based Diagnostic Sequence

| Step | Check | Meaning |
|---|---|---|
| 1 | Compare staging and production commit/image digests | If binaries differ, you cannot attribute everything to config |
| 2 | Compare active profiles and effective `shop.fulfillment.listener-enabled` | Confirm the value loaded by Spring Boot |
| 3 | Inspect condition evaluation in context / Actuator `conditions` | Was the listener bean excluded by a condition? |
| 4 | Check event publisher, event type, and transaction boundaries | Was the event actually published in the real flow? |
| 5 | Compare listener bean presence with outcomes, metrics, and traces | Distinguish a missing listener from a failing listener |
| 6 | Replay request with a controlled test order/request ID | Verify behavior before and after fixing |

Once you confirm the listener was omitted because the property is `false`, **do not alter Java package structure** or relax `allowedDependencies`. Restore the approved config/deployment value, ensure it is governed, and rerun tests under the production profile.

### 11.3. Preventing Regressions with a Context Test

Add a test enforcing production policy:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("prod")
class FulfillmentProductionTests {

    @Autowired
    ApplicationContext context;

    @Test
    void fulfillmentListenerMustExist() {
        assertThat(context.containsBean("fulfillmentListener"))
                .isTrue();
    }
}
```

The bean name `fulfillmentListener` comes from Spring's default component naming; adjust the test if your app assigns a custom bean name. To catch real deployment drift, supply deployment-equivalent properties or validate rendered manifests/config; **a test running solely against `application-prod.yml` in Git cannot detect a production environment variable overriding it**.

If disabling the listener is an intentional maintenance-mode behavior, document that policy explicitly with dedicated tests. Conversely, if every production deployment must handle the event, block `listener-enabled=false` in the release pipeline.

### 11.4. Separating Listener Errors from Tracing Errors

Once the listener exists, if delivery work succeeds yet traces remain missing, move on to inspect the executor, sampling, instrumentation, and exporter. Fixing the listener flag and fixing tracing are **two separate problems**. Verify fixes with both an observable business outcome (e.g., delivery task created) and matching telemetry evidence.

## 12. Decision Flowchart When Suspecting Config Drift

```mermaid
flowchart TD
    A["Behavior differs between staging and prod"] --> B{"Same binary/commit?"}
    B -- "No" --> C["Diff code, dependencies,<br/>and module graph"]
    B -- "Yes" --> D{"Same module model?"}
    D -- "No" --> E["Check detection strategy,<br/>classpath, and model config"]
    D -- "Yes" --> F{"Required beans created?"}
    F -- "No" --> G["Check profiles, properties,<br/>conditions, and config overrides"]
    F -- "Yes" --> H{"Use case succeeds?"}
    H -- "No" --> I["Check external dependencies,<br/>transactions, event handling"]
    H -- "Yes" --> J{"Telemetry complete?"}
    J -- "No" --> K["Check instrumentation,<br/>sampling, context, exporter"]
    J -- "Yes" --> L["Save evidence and<br/>update baseline"]
```

Following this order limits unrelated changes. A missing listener bean is not fixed by raising trace sampling; a broken collector is not fixed by loosening module boundaries.

## 13. Controlled Release Workflow

A practical workflow for Spring Boot/Spring Modulith configuration across multiple environments and teams:

1. **Establish architectural invariants:** keep module lists, APIs, and allowed dependencies in source control. Run `ApplicationModules.verify()` in CI.
2. **Declare configuration contracts:** use `@ConfigurationProperties`, validate values, and separate dev/test-only options from mandatory production options.
3. **Test each profile:** verify critical conditions via context tests, especially adapters, listeners, event publication registries, executors, and HTTP clients.
4. **Generate docs per build:** archive PlantUML/module canvases alongside the commit and version; avoid stale diagrams in release notes.
5. **Inspect rendered config at deploy time:** verify active profiles, keys, and non-sensitive values actually loaded by the deployment system rather than only reviewing raw YAML.
6. **Run runtime smoke tests:** verify health, one cross-module use case, listener/event flow, connectivity, and a trace when instrumentation is enabled.
7. **Reconcile metadata:** where authorized, check `/actuator/modulith`, conditions, and metrics to ensure runtime matches architecture/expectations.
8. **Monitor post-deployment:** watch event-processing errors, inter-module latency, timeouts, queue backlogs, and exporters/collectors. Define rollback thresholds by business impact.
9. **Archive reproducible records:** artifact ID, profile, safe config checksum/metadata, timestamp, test results, and approval record.

**Never copy identical configurations blindly across every environment.** Every valid difference needs a purpose, bounds, and tests. Conversely, any setting affecting business correctness (such as enabling a mandatory listener) must be tested as a requirement rather than treated casually as a "feature toggle."

### 13.1. Minimum Expectations Matrix

| Component | Dev | Staging | Production |
|---|---|---|---|
| Module boundary validation | PASS | PASS | PASS on same binary |
| Module graph vs. code | Matches | Matches | Matches |
| Delivery adapter | `stub` allowed | `http` | `http` required |
| Fulfillment listener | Enabled in integration tests | Enabled | Enabled |
| Actuator Modulith | May expose internally | Restricted exposure | Restricted or disabled over web |
| Trace sampling | Can be high for debugging | Tuned to test needs | Tuned to budget/observability |
| Async trace propagation | Tested if async present | Tested | Tested |
| Credentials and secrets | Test secrets | Staging secrets | Production secrets |

"Restricted exposure" implies network policies and authorization; exposing an endpoint purely to satisfy a checklist without proper access controls is poor design.

## 14. Mistakes to Avoid

**"A green build means production is right."** A green build proves a test suite passed; it cannot see production environment variables, secrets, or brokers. Add startup validation and deployment smoke tests.

**"The module graph changes when beans are toggled."** The graph analyzes code/module structure, whereas bean conditions affect runtime wiring. To inspect active beans, check the Spring context, Actuator `conditions`, or run business probes.

**"Actuator Modulith replaces every other endpoint."** Module metadata does not contain all condition details, secrets, meters, spans, or network status. Combine the right sources: `modulith`, `health`, `metrics`, `conditions`, and authorized logs/traces.

**"A published metric means the event was handled."** Publishing and processing can be decoupled, especially in async flows. Inspect subscriber outcomes, error handling, transactions, and business evidence.

**"No span means the code didn't run."** Sampling, context propagation, and exporters can omit traces. Cross-check request/correlation IDs, business metrics, and controlled logs.

**"Every property must match between staging and production."** Endpoint URLs, secrets, sampling, and timeouts often differ intentionally. Compare **policies and invariants** rather than forcing literal values to match.

**"Switch profiles to fix architecture."** `@Profile` swaps beans, not illegal dependencies or module cycles. Those violations require refactoring code/modules.

## 15. Self-Check Practice Exercise

Using the sample application above:

1. Create `orders`, `inventory`, and `fulfillment` modules with `OrderPlaced` in `orders`'s API. Run `ApplicationModules.verify()` and record the result.
2. Create `dev` and `prod` profiles. Set `shop.delivery.channel=stub` in dev and `http` in prod. Inspect which gateway bean Spring creates in each context.
3. Implement `FulfillmentListener` with `@ConditionalOnProperty` as in Section 11. Enable the listener in staging, disable it in a production test, and describe the discrepancy between the module graph and behavior.
4. Read the `conditions` report (in an authorized environment) and confirm why the listener was excluded from the context. Re-enable it and verify successful event processing.
5. Generate the module graph and module canvas. Verify that toggling the listener leaves module boundaries in code unchanged.
6. Enable instrumentation and process the event on an async executor. Compare traces before and after configuring proper context propagation.
7. Build a dev/staging/prod comparison table recording commit/image version, active profile, required bean presence, and business outcomes. Strip sensitive values before sharing.

### Comprehension Check Questions

- Why can `ApplicationModules.verify()` pass even when a listener is missing from the `ApplicationContext`?
- When `/actuator/modulith` looks identical across two environments yet only one produces traces, which layer should you inspect next?
- If production gets `shop.delivery.channel=stub` via an environment variable, at which stage should that be caught to limit impact?
- Why should you not rely solely on an event publication counter to claim data was fully processed?
- When maintenance mode intentionally pauses a listener temporarily, what must be recorded so the change stays controlled?

## 16. Pre-Handoff Checklist

- [ ] `ApplicationModules.verify()` test exists; module scope and detection strategy are fixed.
- [ ] Module graph/canvas is generated from the exact deployed commit or image.
- [ ] Business-impacting values are bound and validated via `@ConfigurationProperties` or equivalent.
- [ ] No silent stubs/no-ops exist in production where real adapters are required.
- [ ] Critical bean conditions are tested per profile; runtime creates the right listeners, adapters, and executors.
- [ ] Active profiles and override sources are verified in the live environment.
- [ ] Actuator endpoints are access-controlled, expose no secrets, and expose only needed routes.
- [ ] Event metrics are interpreted accurately per publish/processing stages with verified listener outcomes.
- [ ] Tracing/exporter/sampling and context propagation are verified for relevant sync and async flows.
- [ ] Smoke tests, acceptance evidence, baseline, and rollback conditions exist for misconfigurations.

## References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): defining application modules, named interfaces, and boundary rules.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): dependency graph verification.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): generating diagrams and module canvases.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator and observability.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property source precedence, profiles, and `@ConfigurationProperties`.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing endpoints.

**Core takeaway:** module architecture is verified from code, whereas runtime behavior depends on effective configuration and how Spring wires beans. To control drift between the two, combine **module boundary tests + profile context tests + effective configuration checks + runtime metrics/traces observation**. That keeps Spring Modulith documentation aligned with how the Spring Boot system actually operates.
