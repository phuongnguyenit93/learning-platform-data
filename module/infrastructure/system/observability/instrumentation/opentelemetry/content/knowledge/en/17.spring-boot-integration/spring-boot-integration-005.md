# Configuring the Agent and Its Limitations Reading Spring-Specific Configuration

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain why the OpenTelemetry Java agent does not automatically read Spring Boot-specific property sources.
- Distinguish JVM/agent configuration from Spring Environment configuration.
- Choose environment variables, system properties, or an agent properties file to configure telemetry per environment.
- Understand the roles of `application.yml`, profiles, ConfigMap, Secret, and Spring Cloud Config.
- Distinguish the Java agent from the Spring Boot starter and an application-initialized SDK.
- Avoid creating two SDKs or two active instrumentation layers in one application.
- Design a reliable way to supply service name, endpoint, sampler, and propagators in Spring Boot deployments.
- Diagnose cases where Spring configuration holds a value that the Java agent does not use.

## 1. Two Configuration Systems with Different Purposes

A Spring Boot application typically has many configuration sources: `application.yml`, `application.properties`, profile-specific files, environment variables, system properties, command-line arguments, ConfigMaps, Secrets, and Spring Cloud Config. Spring merges these sources into an `Environment` accessed by beans, controllers, and application components.

The OpenTelemetry Java agent has its own configuration mechanism. The agent is loaded into the JVM with `-javaagent` and reads the configuration sources it supports, primarily:

- JVM system properties, e.g., `-Dotel.service.name`.
- Environment variables, e.g., `OTEL_SERVICE_NAME`.
- A Java properties file specified for the agent.
- Extensions or SPIs specific to OpenTelemetry autoconfiguration.

Both configuration systems may receive values from the same deployment platform, yet they do not automatically share all property sources with each other.

For example, when Spring reads `spring.datasource.url` from `application-prod.yml`, that does not mean the Java agent can also read an `otel.exporter.otlp.endpoint` property placed in the same file. Spring `Environment` and the agent's configuration mechanism are two separate reading paths.

## 2. Why Doesn't the Java Agent Read application.yml?

The Java agent is attached to the JVM via the `-javaagent` option. The agent starts and installs instrumentation during the JVM lifecycle, before Spring Boot finishes creating the `ApplicationContext` and merging the application's property sources.

At the stage when the agent configures the SDK, it does not use Spring `Environment` as a default configuration source. It does not boot Spring to read `application.yml`, does not query `@ConfigurationProperties`, and does not wait for Spring Cloud Config to fetch configuration.

~~~text
JVM starts
   |
   +--> loads OpenTelemetry Java agent
   |       |
   |       +--> reads system properties
   |       +--> reads environment variables
   |       +--> reads agent properties file
   |       +--> configures instrumentation / SDK
   |
   v
Application main
   |
   v
Spring Boot initializes
   |
   +--> loads application.yml
   +--> selects Spring profile
   +--> merges Spring Environment
   +--> creates beans and @ConfigurationProperties
~~~

Therefore, the following declaration in `application.yml` does not configure the Java agent automatically:

~~~yaml
otel:
  service:
    name: order-service
  exporter:
    otlp:
      endpoint: http://otel-collector:4318
~~~

Spring can read these YAML keys if the application has beans or an integration binding them. However, the Java agent does not automatically treat them as agent configuration simply because the key names resemble OpenTelemetry properties.

Do not infer from a Spring instrumentation being installed in the agent that the agent can access the entire Spring `Environment`. Framework-aware instrumentation and autoconfiguration property reading are separate capabilities.

## 3. Which Spring Configurations Do Not Automatically Become Agent Configuration?

With the standalone Java agent, do not assume the agent automatically reads these sources:

| Spring source | Example | Does the agent read it automatically? |
|---|---|---|
| `application.yml` | `otel.exporter.otlp.endpoint` | No |
| `application.properties` | `otel.service.name` | No |
| Profile-specific file | `application-prod.yml` | No |
| Spring profile | `spring.profiles.active=prod` | Not used to select an agent properties file |
| `@Value` | Spring's `@Value` | No |
| `@ConfigurationProperties` | Beans with `otel` prefix | No |
| Spring `Environment` | `environment.getProperty(...)` | No |
| Spring Cloud Config | Properties loaded from config server | No |
| Environment variables | `OTEL_SERVICE_NAME` | Yes, if the name and value match supported agent configuration |
| JVM system properties | `-Dotel.service.name=order-service` | Yes |
| Agent Java properties file | `otel.service.name=order-service` | Yes, when specified properly |

A single source can be used by both Spring and the agent if the platform supplies it to both. For example, Kubernetes can set `OTEL_SERVICE_NAME` as a container environment variable; Spring also sees that environment variable, while the agent reads `OTEL_*` directly.

The key point is that the agent reads the process environment variables, not values transformed or merged by Spring inside `Environment`.

## 4. Configuring the Agent with Environment Variables

In containers, Kubernetes, or PaaS platforms, environment variables are usually the cleanest way to supply per-environment agent configuration.

Example:

~~~bash
JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar"
OTEL_SERVICE_NAME="order-service"
OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2"
OTEL_TRACES_EXPORTER="otlp"
OTEL_METRICS_EXPORTER="otlp"
OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"
OTEL_EXPORTER_OTLP_ENDPOINT="http://otel-collector:4318"
OTEL_PROPAGATORS="tracecontext,baggage"
~~~

The JVM reads `JAVA_TOOL_OPTIONS` to load the agent. The `OTEL_*` variables are read by the agent when configuring OpenTelemetry. Setting `OTEL_SERVICE_NAME` without loading the agent or having any OpenTelemetry component read that variable means the variable exists but produces no telemetry by itself.

For Spring Boot, these variables can be declared in container configuration or deployment manifests. There is no need to place them in `application.yml` just for the Java agent to see them.

## 5. Configuring with System Properties

System properties work well when you want to pass configuration directly through the JVM command:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.traces.sampler=parentbased_traceidratio \
  -Dotel.traces.sampler.arg=0.10 \
  -jar application.jar
~~~

The `-javaagent` and `-D` options must appear before `-jar`. If placed after `-jar`, they become program arguments passed to Spring Boot rather than JVM configuration.

System properties can also be set via `JAVA_TOOL_OPTIONS` or the platform's launch mechanism. When the same property appears in multiple sources, check the agent's precedence order; avoid declaring the same setting in multiple places unless intending an override.

## 6. Using a Dedicated Agent Properties File

When there are many properties, you can group them into a Java properties file dedicated to the agent. This file is not `application.yml` and is not processed by Spring.

Example `/etc/otel/agent.properties`:

~~~properties
otel.service.name=order-service
otel.resource.attributes=service.namespace=commerce,deployment.environment.name=production

otel.traces.exporter=otlp
otel.metrics.exporter=otlp
otel.logs.exporter=otlp

otel.exporter.otlp.protocol=http/protobuf
otel.exporter.otlp.endpoint=http://otel-collector:4318

otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
otel.propagators=tracecontext,baggage
~~~

Specify the file to the agent using a system property:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.javaagent.configuration-file=/etc/otel/agent.properties \
  -jar application.jar
~~~

Or use the corresponding environment variable:

~~~bash
OTEL_JAVAAGENT_CONFIGURATION_FILE=/etc/otel/agent.properties
~~~

The agent properties file uses Java properties syntax. Do not rename the extension to `.yml` and put YAML inside. Nor should you assume Spring-style placeholders will be interpolated as in `application.yml`. If per-environment substitution is needed, supply environment variables/system properties or have the deployment platform render the properties file before the JVM starts.

The file must exist and be readable when the agent initializes. In containers, it can be mounted from a ConfigMap or volume; avoid placing credentials directly into files stored in source control.

## 7. Configuration Precedence and Override Mistakes

The Java agent applies its own precedence order across sources. For common settings, system properties take higher precedence than environment variables, and environment variables take higher precedence than the agent properties file. Autoconfiguration extensions may add or customize configuration through their own APIs.

Example:

| Source | Value |
|---|---|
| `agent.properties` | `otel.service.name=orders` |
| Environment | `OTEL_SERVICE_NAME=order-service` |
| JVM | `-Dotel.service.name=order-api` |

When the sources above configure the same key, the highest-precedence system property value takes effect. Therefore, when Spring displays one value in `Environment` while the backend Resource shows a different value, check the agent's independent configuration sources.

Do not use Spring `Environment` to infer the agent's final effective values. Inspect the JVM command, actual container environment variables, mounted agent properties file, and agent startup logs.

## 8. Spring Profiles Do Not Automatically Select Agent Configuration

Spring profiles allow the application to load files like `application-dev.yml` or `application-prod.yml`. Profiles are selected by Spring during `Environment` initialization.

The Java agent does not automatically map `spring.profiles.active` to a corresponding agent file. For example, setting:

~~~bash
SPRING_PROFILES_ACTIVE=production
~~~

does not cause the agent to look for `agent-production.properties` or `application-production.yml`.

To configure the agent per environment, you can:

- Set distinct `OTEL_*` environment variables in each Deployment.
- Pass different system properties in the startup command per environment.
- Mount an environment-specific `agent.properties` and point to it via `OTEL_JAVAAGENT_CONFIGURATION_FILE`.
- Use a configuration management system to render environment variables or the agent properties file before the Java process starts.

Spring profiles can still be used for business settings, datasources, logging, and application beans. Simply keep clear what belongs to Spring and what belongs to the agent.

## 9. ConfigMap, Secret, and Spring Cloud Config

Kubernetes ConfigMaps and Secrets are deployment-level configuration sources. They are not native property sources exclusive to either the Java agent or Spring; the application and agent only see values when the platform injects them into the process or mounts them as files.

Deployment example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  template:
    spec:
      containers:
        - name: application
          image: example/order-service:1.4.2
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-javaagent:/opt/otel/opentelemetry-javaagent.jar"
            - name: OTEL_SERVICE_NAME
              value: "order-service"
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: "http://otel-collector:4318"
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: "http/protobuf"
~~~

In real configurations, `envFrom` can load multiple variables from a ConfigMap or Secret. Only store non-sensitive values in ConfigMaps. Tokens, API keys, and credentials belong in Secrets or a secret manager.

If Spring Cloud Config delivers a value solely into Spring `Environment`, the Java agent does not automatically read that value. To supply it to the agent, deliver it to the process as an environment variable, system property, or agent properties file before the agent initializes.

Avoid building a mechanism where a Spring bean reads a config server and attempts to mutate agent configuration after the agent is already running, unless using an integration explicitly designed and supported for that purpose.

## 10. What Role Does application.yml Still Have?

`application.yml` remains the right place for Spring Boot application configuration. Example:

~~~yaml
spring:
  application:
    name: order-service
  profiles:
    active: production

management:
  endpoints:
    web:
      exposure:
        include: health,info

app:
  inventory:
    timeout: 800ms
  feature:
    show-delivery-estimate: true
~~~

These Spring keys configure Spring and the application. If you want the service name in the OpenTelemetry agent to be `order-service`, set `OTEL_SERVICE_NAME` explicitly or use a documented integration mechanism of your chosen solution. Do not rely on assuming `spring.application.name` is always automatically converted to `service.name` by the Java agent.

If a specific starter or integration supports deriving the service name from the Spring application name, verify the version and actual behavior by checking the exported Resource. Explicit `OTEL_SERVICE_NAME` configuration makes the outcome less dependent on integration behavior.

## 11. Distinguishing Java Agent, Spring Boot Starter, and Self-Configured SDK

There are multiple ways to integrate OpenTelemetry into Spring Boot, with different configuration boundaries.

| Integration approach | Initializing component | Configuration sources | Scope |
|---|---|---|---|
| Java agent | Agent loaded into the JVM | System properties, environment variables, agent properties, and supported SPIs | Instrumentation external to the application |
| Spring Boot starter | Starter auto-configuration in Spring | Properties supported by the starter, optionally integrated with Spring `Environment` depending on version | Integrated with the Spring lifecycle |
| Self-configured SDK | Application beans or code | Sources actively read by the application and passed into the SDK | Directly controlled by the application |

The Java agent does not turn every Spring property into an agent property. The Spring Boot starter may provide its own Spring-based configuration mechanism, though only properties supported by the starter take effect. Check the documentation for the exact artifact and version rather than generalizing from a key starting with `otel`.

If the application builds `SdkTracerProvider`, `SdkMeterProvider`, or `OpenTelemetrySdk` itself, clarify whether the application owns the SDK or the Java agent owns the SDK. Do not create additional providers just to read `application.yml` when the agent already manages the pipeline, as this can lead to two SDKs, two exporters, duplicate spans, or inconsistent data.

## 12. When Should Code Read Spring Configuration?

There are cases where the application needs to read business configuration from Spring `Environment` to enrich custom telemetry. For example, a bean reads `app.inventory.timeout` and records it as an appropriate span attribute or resource attribute.

This is application logic, not evidence that the Java agent read `application.yml`. The application can use a Spring bean and the OpenTelemetry API to record telemetry against the integrated OpenTelemetry instance.

Illustrative example:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;
import java.time.Duration;

@Component
public class InventoryTelemetry {
    private static final AttributeKey<Long> TIMEOUT_MS =
        AttributeKey.longKey("app.inventory.timeout_ms");

    private final long timeoutMillis;

    public InventoryTelemetry(Environment environment) {
        Duration timeout = environment.getProperty(
            "app.inventory.timeout",
            Duration.class,
            Duration.ofMillis(800)
        );
        this.timeoutMillis = timeout.toMillis();
    }

    public void recordConfiguration() {
        Span span = Span.current();
        if (span.isRecording()) {
            span.setAttribute(TIMEOUT_MS, timeoutMillis);
        }
    }
}
~~~

This example only illustrates Spring reading application configuration and business code recording an attribute. Do not call `recordConfiguration` on every request if the attribute is a static setting; record it on relevant spans or use a resource attribute when the value describes the entire service instance.

Do not place secrets or personal data into spans/resources. Do not create a second OpenTelemetry SDK inside this bean; use the API instance provided by the application's primary integration.

## 13. Changing Configuration After the Application Is Running

Many Java agent settings are read when the agent or SDK initializes. Editing `application.yml`, updating Spring Cloud Config, or refreshing beans does not automatically cause the agent to reload all properties.

For instance, when Spring Cloud Config refreshes `app.inventory.timeout`, business beans may pick up the new value if the application supports refresh. However, do not assume `OTEL_EXPORTER_OTLP_ENDPOINT`, sampler, or Java agent instrumentation will change accordingly.

For agent configuration, the safe operational practice is typically:

1. Update the environment variable, system property, or agent properties file at the deployment source.
2. Perform a rollout or restart the JVM per the platform's workflow.
3. Verify the agent picked up the new configuration and telemetry reaches the intended endpoint.

Some components offer dedicated runtime APIs, which does not mean every agent property supports dynamic reload. Rely only on capabilities documented for the exact component and version.

## 14. Avoiding Duplicate Configuration and Overlapping Instrumentation

An application may accidentally combine the Java agent, Spring Boot starter, and a self-configured SDK. If multiple components create spans for an HTTP request or configure exporters simultaneously, the backend may receive duplicate spans, conflicting resources, or doubled metrics.

Before deploying, verify:

- Which component loads automatic instrumentation?
- Which component initializes the OpenTelemetry SDK?
- Which component owns the tracer provider, meter provider, and exporters?
- Which sources supply endpoint, service name, and sampler configuration?
- Which instrumentations are covered by the Java agent versus created by the starter or manual code?

Choose one primary mechanism for the SDK and automatic instrumentation. When combining the agent with manual instrumentation, use the OpenTelemetry API and verify the active instance/provider. Avoid registering equivalent instrumentation in the starter or application code.

## 15. Diagnostic Workflow When Spring Has Configuration That the Agent Ignores

When you see a value in Spring Actuator, `Environment`, or bean logs, yet telemetry does not reflect it, check in order:

1. Confirm the process actually loaded the Java agent via `-javaagent` or `JAVA_TOOL_OPTIONS`.
2. Verify environment variable and system property names match `OTEL_*` / `otel.*` syntax.
3. Inspect system properties, environment variables, and the agent properties file for overrides.
4. Confirm the agent properties file path exists and the agent has read permission.
5. Verify configuration does not live solely in `application.yml` or `application-prod.yml`.
6. Confirm the active Spring profile is not being confused with an agent configuration profile.
7. Check agent startup logs and the exporter endpoint.
8. Inspect actual Resource, exporter, and traces in the Collector/backend.
9. If using the Spring Boot starter, verify whether the property is in the starter's supported configuration list.
10. If a self-configured SDK is present, identify which provider is emitting telemetry.

Do not conclude the agent is broken simply because Spring `Environment` returns a different value. First determine where each configuration system is getting its values.

## 16. Common Troubleshooting Table

| Symptom | Possible cause | Direction for resolution |
|---|---|---|
| `application.yml` has `otel.exporter.otlp.endpoint` but agent sends to a different endpoint | Java agent does not read Spring YAML | Set `OTEL_EXPORTER_OTLP_ENDPOINT` or a system property |
| `application-prod.yml` does not change service name | Spring profile does not select agent properties | Configure the agent separately per Deployment/environment |
| `@Value` reads accurately but agent keeps old sampler | Spring bean is not the source of the agent's sampler config | Supply `OTEL_TRACES_SAMPLER` before startup |
| Spring Cloud Config refreshes but exporter still uses old endpoint | Agent does not refresh from Spring `Environment` | Update agent config source and roll out the JVM |
| Two traces for one HTTP request | Agent and starter/manual instrumentation both create spans | Pick one instrumentation mechanism and re-verify |
| Service name differs from `spring.application.name` | No automatic mapping in current configuration | Set `OTEL_SERVICE_NAME` or configure a supported integration |
| Agent properties file has no effect | Incorrect path or overridden by higher-precedence source | Check `OTEL_JAVAAGENT_CONFIGURATION_FILE` and other sources |
| Spring starter reads property but agent does not | Starter has its own Spring binding mechanism | Distinguish starter from Java agent and check version docs |
| Environment variable changed but running process keeps old settings | Configuration was read at startup | Roll out or restart the JVM |

## 17. Deployment Principles for Java/Spring Boot

With the Java agent, place telemetry configuration where the agent can read it directly: system properties, environment variables, or an agent properties file. Use ConfigMaps/Secrets, container environment variables, or mounted files to provide per-environment values. Do not place agent configuration only in `application.yml` and expect the agent to read it.

Keep `application.yml` for Spring and business configuration. Use Spring profiles for datasources, feature flags, and bean configuration; use `OTEL_*` or dedicated agent properties for service resource, OTLP endpoint, exporters, sampler, and propagators. If using the Spring Boot starter, verify the exact binding mechanism supported by that starter version.

Designate a single component to own the SDK and automatic instrumentation to avoid duplicate providers or spans. If application code needs to read Spring `Environment` to add telemetry, use the OpenTelemetry API from the active integration and record only semantically meaningful data. When changing agent configuration, plan a JVM rollout and verify actual Resource, endpoint, and traces after startup.

## References

- [OpenTelemetry Java agent — Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java agent — Getting started](https://opentelemetry.io/docs/zero-code/java/agent/getting-started/)
- [OpenTelemetry Java SDK — Configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/)
- [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)

## Conclusion

The Java agent and Spring Boot have two separate configuration mechanisms. The agent reads system properties, environment variables, and agent properties files; Spring reads `application.yml`, profiles, `Environment`, `@Value`, and integrated property sources. Because the agent does not automatically read Spring `Environment`, changing a Spring profile or Spring Cloud Config does not automatically update the agent's endpoint, sampler, or instrumentation. Supply agent configuration from runtime sources the agent supports, distinguish the Java agent from the Spring Boot starter and self-configured SDKs, and let only one primary mechanism own the SDK and automatic instrumentation.
