# Overriding Configuration with Environment Variables

## Goals and Context

In a Spring Boot application organized into application modules with **Spring Modulith**, the exact same application build can run on developer machines, CI, staging, and production. Each environment needs distinct values for the application name, message broker, trace sampling rate, observability endpoints, and logging verbosity. If you had to edit code or repackage the JAR for every environment change, comparing the module graph, Actuator, and operational metrics would become difficult because each environment might be running a different build.

This lesson belongs to the **Environment Configuration** chapter under **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using Spring Modulith to document application module boundaries and observe interactions via Actuator, event metrics, tracing, and context propagation. The specific topic is **overriding configuration with environment variables**, built on Spring Boot's externalized configuration mechanism.

After studying this lesson, you should be able to:

1. Understand which value wins when the same property appears in `application.yml`, profiles, environment variables, Java system properties, and command-line arguments.
2. Convert property names into environment variables following **relaxed binding** rules; spot cases where hyphens or lists cause confusion.
3. Configure Spring Modulith/Actuator/metrics/tracing across multiple environments using a single artifact.
4. Distinguish direct overrides from YAML placeholders.
5. Verify that configuration is read by the process and actually affects telemetry.
6. Diagnose errors related to precedence, profiles, containers, propagation, and security.

> **Assumptions:** examples use Java 17+, Spring Boot with `application.yml` support, Spring Modulith, and Micrometer. Depending on Spring Boot/Modulith versions, property names or integration activation may differ. Cross-check configuration metadata and documentation for your exact running version; setting an environment variable does not automatically install dependencies or register missing endpoints.

## 1. Real-World Problem

Suppose the `shop-modulith` application has three application modules:

- **orders** publishes the `OrderCompleted` event.
- **billing** processes the event and generates an invoice.
- **shipping** prepares delivery; some events may be externalized to a broker.

Spring Modulith documents boundaries and verifies relationships between modules. At runtime, Spring Boot Actuator, event metrics, and distributed tracing help observe which calls or events actually occur. Runtime environments require different values:

| Property | Local | Staging / Production |
|---|---|---|
| Application name | `shop-local` | `shop-staging` / `shop-prod` |
| Kafka bootstrap servers (if using Kafka) | `localhost:9092` | `kafka.internal:9092` |
| Sampling probability | `1.0` to observe practice labs | For example `0.10` to reduce trace volume |
| Actuator HTTP exposure | `health,info,metrics,modulith` if endpoints available | Only strictly needed endpoints, secured |
| Observability data sources | Test traces, module metrics, and event flows | Traces, metrics, logs, broker/registry per policy |

**Goal:** build one JAR/container image and inject appropriate environment values at startup. Changing sampling does not alter the module graph; it only affects how telemetry is sampled. Changing the Kafka address can affect event externalization, though it does not replace verifying event publish/consume behavior.

## 2. How Spring Boot Prioritizes Configuration Sources

Spring Boot aggregates properties from multiple **PropertySources**. When the same key is declared in multiple sources, the higher-precedence source determines the effective value.

For common sources, remember the order **from lowest to highest**:

1. **Config Data:** `application.yml`, `application.properties`, profile-specific files, and imported config locations. Within this group, dedicated rules apply by file, location, and profile.
2. **OS environment variables**.
3. **Java system properties**, such as `-Dmanagement.tracing.sampling.probability=0.5`.
4. **SPRING_APPLICATION_JSON**, supplying a block of properties as JSON.
5. **Command-line arguments**, such as `--management.tracing.sampling.probability=0.9`, when enabled.

This summarizes common deployment sources; Spring Boot also includes default properties, `@PropertySource`, JNDI/servlet sources, random values, test-specific sources, and DevTools. Test sources can rank higher than the runtime order above. Therefore, when debugging real environments, always check **which source is winning** instead of looking solely at `application.yml`.

Default example:

~~~yaml
# application.yml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 0.10
~~~

Running on Linux/macOS:

~~~bash
SPRING_APPLICATION_NAME=shop-staging \
MANAGEMENT_TRACING_SAMPLING_PROBABILITY=0.25 \
java -jar shop-modulith.jar
~~~

Result after binding:

| Property | Config File | Environment Variable | Effective Value |
|---|---|---|---|
| `spring.application.name` | `shop-modulith` | `shop-staging` | `shop-staging` |
| `management.tracing.sampling.probability` | `0.10` | `0.25` | `0.25` |

Adding `-Dmanagement.tracing.sampling.probability=0.5` to the JVM typically yields `0.5`. Adding `--management.tracing.sampling.probability=0.9` yields `0.9`.

**Sampling probability only governs the sampling strategy** when tracing instrumentation is already present. It does not enable Micrometer Tracing, configure an exporter, or fix lost trace context across async listeners.

## 3. Naming Environment Variables with Relaxed Binding

Spring Boot recommends lowercase canonical property names with words within a segment separated by hyphens (**kebab-case**), such as `management.tracing.sampling.probability`.

When converting a canonical name to an environment variable for the **Spring Boot Binder**:

1. Replace dots `.` with underscores `_`.
2. Remove hyphens `-` inside property segments—**do not replace every hyphen with an underscore**.
3. Convert everything to uppercase.

Example illustrating the official rule:

~~~text
spring.main.log-startup-info
  -> SPRING_MAIN_LOGSTARTUPINFO
~~~

Table applied to Spring Modulith and runtime observability:

| Spring Boot Property | Canonical Environment Variable | Purpose |
|---|---|---|
| `spring.application.name` | `SPRING_APPLICATION_NAME` | Service name |
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` | Active profile selection |
| `spring.kafka.bootstrap-servers` | `SPRING_KAFKA_BOOTSTRAPSERVERS` | Kafka address if using a broker |
| `spring.kafka.template.observation-enabled` | `SPRING_KAFKA_TEMPLATE_OBSERVATIONENABLED` | Enable observation on `KafkaTemplate` when supported |
| `spring.kafka.listener.observation-enabled` | `SPRING_KAFKA_LISTENER_OBSERVATIONENABLED` | Enable observation on Kafka listener containers when supported |
| `management.tracing.sampling.probability` | `MANAGEMENT_TRACING_SAMPLING_PROBABILITY` | Sampling rate |
| `management.endpoints.web.exposure.include` | `MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE` | Actuator endpoints exposed over HTTP |
| `management.metrics.tags.application` | `MANAGEMENT_METRICS_TAGS_APPLICATION` | Common metrics tag |
| `management.otlp.tracing.endpoint` | `MANAGEMENT_OTLP_TRACING_ENDPOINT` | Tracing exporter endpoint on supported Boot versions |

A frequent mistake is writing `SPRING_KAFKA_BOOTSTRAP_SERVERS` by turning the hyphen into an underscore. The name derived **directly from Binder rules** for `spring.kafka.bootstrap-servers` is `SPRING_KAFKA_BOOTSTRAPSERVERS`; similarly, `observation-enabled` becomes `OBSERVATIONENABLED`. If an environment or launcher supplies extra aliases, verify the actually bound value instead of assuming every underscore variant behaves identically.

For lists, a property like `app.targets[0].name` can be written as `APP_TARGETS_0_NAME` when bound with `@ConfigurationProperties`. A list from a higher-precedence source generally replaces the entire lower-precedence list rather than merging elements across sources. Map keys with special characters, logger names, or keys that must preserve dots follow separate rules.

**API note:** `@ConfigurationProperties` uses Spring Boot's Binder. Reading `System.getenv()` or `Environment.getProperty()` directly does not automatically apply all Binder relaxed-binding transformations identically. For business configuration groups, `@ConfigurationProperties` with canonical names is easiest to maintain.

## 4. Default Configuration and Overrides for Observability

An `application.yml` file can provide defaults suitable for local runs:

~~~yaml
spring:
  application:
    name: shop-modulith
  kafka:
    bootstrap-servers: localhost:9092

management:
  endpoints:
    web:
      exposure:
        include: health,info
  tracing:
    sampling:
      probability: 0.10
  metrics:
    tags:
      application: ${spring.application.name}
~~~

In this example:

- Kafka is needed only if the application uses Kafka to send/receive events; omit this block if there is no Kafka integration.
- `health,info` exposes only the most essential endpoints. Viewing `metrics` or `modulith` requires explicit exposure, the corresponding dependencies, and passing access control.
- The common tag `application` reads the application name from Spring Environment. Overriding `SPRING_APPLICATION_NAME` updates that referencing tag as well.
- Without a Micrometer Tracing bridge, tracer, or compatible exporter, changing sampling will not make distributed traces appear in a backend.

### 4.1. Linux/macOS

~~~bash
SPRING_APPLICATION_NAME=shop-dev \
MANAGEMENT_TRACING_SAMPLING_PROBABILITY=1.0 \
MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE=health,info,metrics,modulith \
java -jar shop-modulith.jar
~~~

This syntax passes variables to **a single process**. You can `export` them for the shell session:

~~~bash
export SPRING_APPLICATION_NAME=shop-dev
export MANAGEMENT_TRACING_SAMPLING_PROBABILITY=1.0
java -jar shop-modulith.jar
~~~

### 4.2. Windows PowerShell

~~~powershell
$env:SPRING_APPLICATION_NAME = "shop-dev"
$env:MANAGEMENT_TRACING_SAMPLING_PROBABILITY = "1.0"
$env:MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE = "health,info,metrics,modulith"

java -jar .\shop-modulith.jar

Remove-Item Env:\SPRING_APPLICATION_NAME
Remove-Item Env:\MANAGEMENT_TRACING_SAMPLING_PROBABILITY
Remove-Item Env:\MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE
~~~

Variables set in PowerShell belong to that PowerShell session and its child processes. An application launched from an IDE, a Windows Service, or a separate terminal will not automatically inherit those variables. Always inspect the environment of **the process actually running the application**.

### 4.3. Docker Compose

~~~yaml
services:
  shop:
    image: example/shop-modulith:1.0.0
    environment:
      SPRING_APPLICATION_NAME: shop-staging
      SPRING_PROFILES_ACTIVE: staging
      SPRING_KAFKA_BOOTSTRAPSERVERS: kafka:9092
      MANAGEMENT_TRACING_SAMPLING_PROBABILITY: "0.25"
      MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE: "health,info"
~~~

The `environment:` block passes variables into the container. A `.env` file next to `compose.yaml` primarily performs variable substitution inside Compose configuration; it does not guarantee every key in `.env` automatically appears inside the container. To inject them into the container, use `environment`, `env_file`, or the corresponding deployment mechanism.

Inside a Docker network, `localhost` refers to the container itself. `kafka:9092` is an example where the broker has DNS service name `kafka` reachable from the application container.

### 4.4. Kubernetes

Example `env` section inside a Deployment pod template:

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: shop-modulith
          image: example/shop-modulith:1.0.0
          env:
            - name: SPRING_APPLICATION_NAME
              value: shop-prod
            - name: MANAGEMENT_TRACING_SAMPLING_PROBABILITY
              value: "0.10"
            - name: MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE
              value: health,info
~~~

This is only a fragment, not a complete Deployment manifest. Updating env configuration in Kubernetes requires creating new Pods or triggering a rollout so a fresh JVM reads the values; editing a ConfigMap/Secret does not automatically update environment variables inside an already running process.

## 5. Combining Profiles with Environment Variables

Spring Boot supports profile-specific configuration files:

~~~yaml
# application.yml
spring:
  application:
    name: shop-modulith
management:
  tracing:
    sampling:
      probability: 0.10
~~~

~~~yaml
# application-staging.yml
management:
  tracing:
    sampling:
      probability: 0.20
~~~

Setting `SPRING_PROFILES_ACTIVE=staging` applies the value in `application-staging.yml` according to Config Data rules. Adding `MANAGEMENT_TRACING_SAMPLING_PROBABILITY=0.35` lets the environment variable override the `0.20` value from the profile file.

| Condition | Effective Value |
|---|---|
| `application.yml` only | `0.10` |
| `staging` active, no override | `0.20` |
| `staging` active, OS env `0.35` | `0.35` |
| Same as above plus system property `-D...=0.50` | `0.50` |
| Same as above plus CLI `--management.tracing.sampling.probability=0.80` | `0.80` |

This table highlights an important rule: **a profile selects which config group to load**, while environment variables can override properties across that group. You cannot conclude "running the production profile" guarantees a fixed sampling value if other override sources exist.

## 6. Direct Override vs. YAML Placeholders

There are two ways to pass an external value into Spring Environment.

### 6.1. Direct Override

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
~~~

~~~bash
export MANAGEMENT_TRACING_SAMPLING_PROBABILITY=0.65
java -jar shop-modulith.jar
~~~

The Binder maps `MANAGEMENT_TRACING_SAMPLING_PROBABILITY` to `management.tracing.sampling.probability`, yielding an effective value of `0.65`. No placeholder is needed in YAML.

### 6.2. Using a Placeholder with a Default Value

~~~yaml
management:
  tracing:
    sampling:
      probability: ${TRACE_SAMPLE_RATE:0.10}
~~~

~~~bash
export TRACE_SAMPLE_RATE=0.65
java -jar shop-modulith.jar
~~~

Here `TRACE_SAMPLE_RATE` resolves the placeholder. It is not a variable name directly bound to `management.tracing.sampling.probability`. The part after `:` is the default value when the referenced variable is unset.

If both are set simultaneously:

~~~bash
export TRACE_SAMPLE_RATE=0.65
export MANAGEMENT_TRACING_SAMPLING_PROBABILITY=0.80
~~~

then **`0.80`** on the direct property generally overrides the value in `application.yml` resolved via the placeholder. This is a common reason why setting one variable leaves runtime showing a different value.

**A `.env` file is not loaded automatically by Spring Boot merely by sitting next to the JAR.** Ensure your launcher, container runtime, or CI actually passes the values into the process or uses a supported Config Data mechanism.

## 7. Creating Custom Configuration Groups for Application Modules

Spring Boot's Binder also binds project-defined properties. Example configuration group purely for observability:

~~~yaml
shop:
  observability:
    environment-label: local
    event-audit-enabled: false
~~~

~~~java
package com.example.shop.configuration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "shop.observability")
public record ShopObservabilityProperties(
    String environmentLabel,
    boolean eventAuditEnabled
) {}
~~~

Register the configuration class (if the app does not already use `@ConfigurationPropertiesScan`):

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(ShopObservabilityProperties.class)
class ShopObservabilityConfiguration {}
~~~

Corresponding environment variables:

~~~bash
SHOP_OBSERVABILITY_ENVIRONMENTLABEL=staging \
SHOP_OBSERVABILITY_EVENTAUDITENABLED=true \
java -jar shop-modulith.jar
~~~

**Explanation:** because `environment-label` contains a hyphen, converting it to an environment variable removes the hyphen, producing `ENVIRONMENTLABEL`. The same rule turns `event-audit-enabled` into `EVENTAUDITENABLED`.

The record merely receives bound data; for `eventAuditEnabled` to control logging/observation, another bean's code must **actually read and act on this value**. For required properties, apply Bean Validation on the configuration class to fail fast on invalid values.

For event metrics, use only low-cardinality tags (module, event type, outcome). `eventId`, `orderId`, and `traceId` belong in structured logs or appropriate span attributes; avoid placing them in metric labels where they can trigger time-series explosions.

## 8. What Environment Variables Can and Cannot Change

Spring Modulith provides visibility through two layers of evidence:

- **Module graph and architectural documentation:** reflect application module boundaries, public APIs, and static dependencies. Generated with **Documenter**.
- **Actuator, metrics, logs, and distributed tracing:** reflect operations actually recorded at runtime. They depend on instrumentation, sampling, access controls, and telemetry delivery paths.

| Override | Can Affect | Does Not Guarantee |
|---|---|---|
| `SPRING_APPLICATION_NAME` | Service name and tags/logs referencing it | Changing the module graph or module APIs |
| `MANAGEMENT_TRACING_SAMPLING_PROBABILITY` | Trace sampling rate | Tracer installed, spans exported, or cross-thread trace continuity |
| `MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE` | Which Actuator endpoints are exposed over HTTP | Modulith endpoint exists or caller has authorization |
| `SPRING_KAFKA_BOOTSTRAPSERVERS` | Broker address Kafka clients try to reach | Successful delivery, ordering, or exactly-once semantics |
| `SPRING_KAFKA_TEMPLATE_OBSERVATIONENABLED` | `KafkaTemplate` observation when supported | Consumers always receive propagated context |
| `SPRING_KAFKA_LISTENER_OBSERVATIONENABLED` | Listener observation when supported | Business consumer idempotency on duplicate events |

### 8.1. Event Metrics and Externalization

For example, Spring Modulith may emit a `module.events.published` metric when its observability integration is enabled. This metric tracks **application events published in-process**, not confirmation that messages reached Kafka or were processed successfully by another system.

To investigate errors after changing Kafka bootstrap servers, combine producer errors, Event Publication Registry state (if used), broker metadata, consumer acknowledgements, and logs carrying `eventId`. A correct env var value does not prove the externalization pipeline works.

### 8.2. Sampling Is Not Context Propagation

Suppose an HTTP request publishes `OrderCompleted` and an async listener runs on another thread. Even with sampling at `1.0`, the trace can still split if the executor fails to transfer the current observation/span context across the thread boundary.

Configure the executor actually used by `@Async` or `@ApplicationModuleListener`, such as with Spring Framework's **ContextPropagatingTaskDecorator** or propagation mechanisms supported by your Spring Boot version. Over Kafka, producer/consumer must inject and extract trace headers via compatible instrumentation.

Never rely on a sampling variable to conclude propagation is solved. When an event replays after a restart, the original trace context is usually no longer active; rely on a stable `eventId`/`correlationId` to correlate attempts for the same event.

## 9. Verifying Effective Configuration

Check across four layers:

1. **Process environment:** is the variable actually present inside the running process, or only in an outer shell/CI/Compose file?
2. **Property binding:** did Spring Boot bind the right key, value, and type without another source overriding it?
3. **Corresponding feature:** do the required dependencies and beans exist, and are the endpoint or producer/tracer active?
4. **Runtime behavior:** do Actuator, metrics, spans, logs, brokers, and the publication registry confirm the change?

### 9.1. Inspecting Actuator in Development

Example test run:

~~~bash
SPRING_APPLICATION_NAME=shop-diagnostics \
MANAGEMENT_TRACING_SAMPLING_PROBABILITY=1.0 \
MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE=health,info,metrics,modulith \
java -jar shop-modulith.jar
~~~

When dependencies and access controls are properly configured:

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/modulith
~~~

`/actuator/modulith` exists only when Spring Modulith Actuator support is loaded; listing it in exposure does not create the endpoint. HTTP 401/403 can indicate Spring Security working properly rather than a relaxed binding failure. On HTTP 404, check endpoint registration, exposure, management base-path, and classpath.

`/actuator/env` and `/actuator/configprops` help diagnose property origins and bindings in secured administrative environments. However, these endpoints can reveal sensitive details; never expose them publicly or disable value sanitization just to debug. Nor should you dump the entire environment into production logs.

### 9.2. Minimum Verification Matrix

| ID | Action | Expected Result |
|---|---|---|
| C1 | Set no overrides | Values come from matching Config Data |
| C2 | Set `SPRING_APPLICATION_NAME=shop-test` | Service name/property binds to `shop-test` |
| C3 | Set sampling `0.75` via env | Binding resolves `0.75`; sampling applies if tracer is active |
| C4 | Set `MANAGEMENT_TRACING_SAMPLE_PROBABILITY` (typo) | Does not override target property; test catches mismatch |
| C5 | Set env `0.25` and system property `0.5` | System property wins under standard runtime precedence |
| C6 | Expose `metrics` in test environment | `/actuator/metrics` available if Actuator is present and security allows |
| C7 | Change env in deployment while process runs | Old process ignores change; new process/Pod picks it up after restart/rollout |
| C8 | Change Kafka bootstrap servers and externalize event | Verify real broker, send status, publication registry; not just property value |
| C9 | Raise sampling from `0.1` to `1.0` | More traces appear when instrumentation works; do not infer exact ratio from tiny samples |
| C10 | Publish event to async listener | Verify propagation via real spans/logs independently of sampling |

A test like the following only verifies property binding inside the test environment:

~~~java
@SpringBootTest(properties = {
    "management.tracing.sampling.probability=0.75"
})
class ConfigurationTests {
    // Add assertions on the configuration bean or expected behavior.
}
~~~

It **does not prove** OS environment variable mapping rules, because `@SpringBootTest(properties = ...)` injects a separate test property source. For end-to-end verification, start the actual process/container with real environment variables and inspect the running application.

## 10. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Variable set yet value unchanged | Wrong name or variable set in a different terminal | Check process env and Binder rules |
| Right profile yet wrong value | Env/system/CLI overrides Config Data | Inspect all active PropertySources |
| `.env` file has no effect | Not loaded into the process | Use `environment`/`env_file` in Compose or an appropriate launcher |
| Kubernetes config edited yet app unchanged | Pods not replaced | Perform rollout and inspect new Pods |
| Boolean/numeric property fails startup | Unparseable string or failed validation | Check types and values; use fail-fast validation |
| Actuator `modulith` returns 404 | Missing endpoint support or wrong management path | Check classpath, endpoint registration, exposure |
| Actuator returns 401/403 | Unauthenticated or unauthorized | Check security policy and network access |
| Sampling increased yet traces remain empty | Missing bridge/exporter, broken collector, or unrelated cause | Check tracer, exporter endpoint, instrumentation |
| Trace breaks at listener | Missing context propagation across executor | Check effective executor and span context |
| App event metrics rise yet broker gets no messages | In-app event publication differs from broker acknowledgement | Check externalizer, Kafka errors, and registry |
| Package logger config via env fails | Package names/log levels have special rules | Use config files, system properties, or `SPRING_APPLICATION_JSON` as needed |

### 10.1. Secrets and Operational Safety

Environment variables **are not a default secret vault**: anyone with access to the process/container or log/manifest systems may inspect sensitive values depending on deployment setup. For passwords, access tokens, private keys, and broker credentials, use proper secret management, restrict read permissions, and avoid printing values to logs or Actuator.

Never put `eventId`, `traceId`, or customer data into high-cardinality metric tags. For `/actuator/env`, `/actuator/configprops`, and internal diagnostic endpoints, limit exposure, require authentication, and keep sensitive-value sanitization enabled.

## 11. Practice Exercise

Prepare a Spring Modulith application with at least two application modules `orders` and `billing`, an event flowing from `orders` to `billing`, and active Actuator and tracing instrumentation.

1. Create a shared `application.yml` with service name `shop-modulith`, sampling `0.10`, and Actuator exposing only `health,info`.
2. Run the same JAR locally with `SPRING_APPLICATION_NAME=shop-local`, `MANAGEMENT_TRACING_SAMPLING_PROBABILITY=1.0`, exposing `metrics,modulith` on a secured test network.
3. Run a staging instance using the **exact same artifact** and `SPRING_APPLICATION_NAME=shop-staging`, sampling `0.20`, plus the staging broker address if using Kafka.
4. Check the module graph to confirm `orders`/`billing` are recognized accurately; verify Actuator and event metrics in each environment.
5. Send a request that publishes an event, record traces and logs, and compare behavior before/after enabling context propagation across the executor.
6. Intentionally supply a misspelled variable name and inspect the effective value; fix it according to relaxed binding rules.
7. If externalizing events, intentionally make the broker unreachable, record errors and publication status; restore the broker and verify redelivery does not create duplicate business side effects.

**Acceptance evidence:** a property ↔ environment variable mapping table, redacted config screenshots/logs, Actuator outputs, the module diagram, one normal trace, and one failure/retry scenario. Conclude success only with **runtime evidence**, not merely because YAML or manifests show the desired values.

## References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources and precedence order.
- [Spring Boot — Binding From Environment Variables](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.relaxed-binding.environment-variables): Binder name-conversion rules.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing endpoints.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): tracing, metrics, and context propagation.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Modulith endpoints and module observability.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): architectural documentation from application modules.
