# Setting Up the OpenTelemetry Spring Boot Starter When Appropriate

The OpenTelemetry Spring Boot starter integrates the OpenTelemetry SDK and compatible instrumentations into a Spring Boot application via auto-configuration. After adding the dependency and configuring the OTLP exporter, the application can create spans for supported requests, propagate trace context through instrumented clients, and send traces to Jaeger v2.

The starter is useful when you need to configure OpenTelemetry directly inside a Spring Boot application, especially with native images, requirements to reduce startup overhead, or environments already running another Java monitoring agent. However, the starter is not the default choice for every Java application. OpenTelemetry documentation recommends the Java agent for most Spring Boot applications because the agent has broader auto-instrumentation coverage. [OpenTelemetry — Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/).

This lesson explains how to evaluate the use case, add dependencies, configure Resource and OTLP, extend business spans, connect to Jaeger v2, and verify data after deployment.

## 1. Understanding the Role of the Spring Boot Starter in Jaeger Architecture

The starter runs inside the application. It initializes the OpenTelemetry SDK, registers instrumentations matching Spring and supported libraries, creates spans, and exports data via OTLP. Jaeger v2 ingests the data through its OTLP receiver, runs the traces pipeline, writes spans to storage, and serves queries via the Jaeger UI.

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Spring Boot application"]
    subgraph APP["Java Application"]
        C["OpenTelemetry Spring Boot starter"]
        D["Instrumentation and custom spans"]
        E["OpenTelemetry SDK"]
        C --> D --> E
    end
    B --> C
    E -->|"OTLP HTTP or gRPC"| J
    subgraph J["Jaeger v2"]
        R["OTLP receiver"]
        P["Traces pipeline"]
        S[("Storage backend")]
        Q["Query API"]
        UI["Jaeger UI"]
        R --> P --> S --> Q --> UI
    end
~~~

Responsibilities are divided as follows:

- **Spring Boot starter:** initializes the SDK, auto-instruments certain Spring components and supported libraries, and provides APIs to create custom spans.
- **OpenTelemetry SDK:** manages Resource, context propagation, sampling, span processors, and exporters.
- **OTLP exporter:** sends spans to the configured endpoint.
- **Jaeger v2:** ingests, processes, stores, and queries traces.
- **OpenTelemetry Collector (if present):** sits between the application and Jaeger to batch, retry, enrich metadata, sample, or route.

The starter does not automatically generate traces for every line of code. It only instruments frameworks, clients, and libraries that have corresponding instrumentation. For custom business logic, you can use annotations or the OpenTelemetry API to create additional spans.

## 2. When Should You Choose the Starter?

OpenTelemetry offers two common paths to instrument Spring Boot: the Java agent and the Spring Boot starter.

| Criterion | OpenTelemetry Java agent | OpenTelemetry Spring Boot starter |
|---|---|---|
| Integration method | Attach agent to JVM at runtime | Add dependency to application |
| Built-in instrumentation | Broader scope, many libraries auto-instrumented | Focused on Spring Boot and starter-bundled instrumentations |
| Source code changes | Usually no application code changes needed | Can add annotations or APIs for business spans |
| Configuration | JVM properties, environment variables, or agent config file | application.properties, application.yaml, environment variables, or programmatic config |
| Native image | Java agent is unsuitable for some native image apps | Can be used with Spring Boot native images |
| Startup overhead | May exceed the application's startup budget | May fit better when reducing agent overhead is needed |
| Other agents in JVM | May conflict with other Java monitoring agents | Can be an option when the environment already runs another agent |
| Suitable use case | Wanting broad library instrumentation with minimal app changes | Needing Spring-based configuration, native images, or app-level integration control |

OpenTelemetry documentation states that the Java agent is the default choice for most Spring Boot applications because it provides more automatic instrumentation. The starter is appropriate when running native images, when the Java agent's startup overhead exceeds requirements, when another Java monitoring agent is present, or when managing configuration via Spring files is preferred. The starter also supports declarative configuration following the OpenTelemetry schema in application.yaml; this feature is marked experimental in current documentation. [Spring Boot instrumentation selection guide](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/).

Choose the starter when the following conditions hold:

- The application is built with Spring Boot and the Spring Boot version falls within the starter's compatibility range.
- The development team wants to manage telemetry dependencies and configuration alongside the application lifecycle.
- Business operations need custom instrumentation using annotations or APIs.
- Native image or startup constraints make attaching a Java agent unsuitable.
- The instrumentation scope supported by the starter satisfies the application's needs.

If you need auto-instrumentation for many Java libraries outside the starter's scope, review the instrumentation list before deciding. You can use the Java agent or combine the starter with extra instrumentation dependencies, but avoid creating two SDKs or two instrumentation sets recording spans for the same operation.

## 3. Checking Compatibility and Managing Versions

Current OpenTelemetry Spring Boot starter documentation lists compatibility with Spring Boot 2.6+ and 3.1+, including Spring Boot native images. Check the documentation and dependency metadata for the exact starter version before adding it to your app, especially when upgrading Spring Boot major versions. [Getting started — OpenTelemetry Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/getting-started/).

The starter is published under the artifact:

- Group: **io.opentelemetry.instrumentation**
- Artifact: **opentelemetry-spring-boot-starter**

Import the OpenTelemetry Instrumentation BOM to align the starter and accompanying OpenTelemetry dependency versions. Official documentation at the time of writing uses BOM **2.34.0**; check Maven Central and compatibility notes when upgrading.

### 3.1. Adding Dependencies with Maven

In pom.xml, declare the BOM inside dependencyManagement. With Maven, import the OpenTelemetry BOM before other BOMs like Spring Boot dependency management so OpenTelemetry versions align properly:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry.instrumentation</groupId>
      <artifactId>opentelemetry-instrumentation-bom</artifactId>
      <version>2.34.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-spring-boot-starter</artifactId>
  </dependency>
</dependencies>
~~~

No separate version is needed on the starter when the BOM manages versions. If the project uses the Spring Boot parent or spring-boot-dependencies BOM, place the OpenTelemetry BOM import before the Spring Boot BOM per OpenTelemetry guidance. [Starter dependency management](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/getting-started/).

### 3.2. Adding Dependencies with Gradle

With Gradle native platform support:

~~~kotlin
dependencies {
    implementation(platform("io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:2.34.0"))
    implementation("io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter")
}
~~~

If the project uses the **io.spring.dependency-management** plugin, import the BOM using a dependencyManagement and mavenBom block rather than simultaneously using a Gradle platform dependency for the same BOM:

~~~kotlin
dependencyManagement {
    imports {
        mavenBom("io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:2.34.0")
    }
}

dependencies {
    implementation("io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter")
}
~~~

Do not mix both Gradle BOM management mechanisms. Pick one matching your existing build configuration. [OpenTelemetry starter — Getting started](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/getting-started/).

## 4. Configuring Resource and OTLP Exporter

When sending traces to Jaeger v2, specify at minimum:

- **service.name:** a stable name so Jaeger groups traces by service.
- **service.version:** the running version to correlate errors across releases.
- **deployment.environment:** the environment such as local, staging, or production.
- **OTLP endpoint:** the receiver address of Jaeger or the Collector.
- **OTLP protocol:** HTTP/protobuf or gRPC, matching the receiver.

The starter's Spring Resource Provider can derive service.name from spring.application.name or build.name in build-info.properties; service.version can be derived from build.version in build-info.properties. Therefore, setting a clear Spring Boot application name is a straightforward way to give the Resource a consistent service name. [SDK configuration — Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/sdk-configuration/).

### 4.1. Configuring in application.yaml

Example sending OTLP/HTTP to Jaeger running on the same machine:

~~~yaml
spring:
  application:
    name: checkout-api

otel:
  traces:
    exporter: otlp
  exporter:
    otlp:
      protocol: http/protobuf
      endpoint: http://localhost:4318
  resource:
    attributes:
      deployment.environment: local
~~~

In this example:

- The Spring Resource Provider uses **checkout-api** as service.name.
- The traces exporter is enabled with value **otlp**.
- Protocol **http/protobuf** uses OTLP/HTTP.
- The endpoint points to Jaeger's HTTP receiver on port 4318.
- The Resource has the **local** environment added.

With OTLP/HTTP, the shared endpoint is normally expanded by the exporter with the signal path, i.e., **/v1/traces**. If using the **OTEL_EXPORTER_OTLP_TRACES_ENDPOINT** environment variable to set a trace-specific endpoint, supply the full signal path. Endpoint rules can differ between shared and signal-specific endpoints; consult SDK documentation when converting configurations.

If Jaeger runs in Docker or Kubernetes, replace localhost with a DNS reachable from the application container or pod. For example, in Kubernetes:

~~~yaml
otel:
  traces:
    exporter: otlp
  exporter:
    otlp:
      protocol: http/protobuf
      endpoint: http://jaeger.observability.svc.cluster.local:4318
~~~

### 4.2. Configuring via Environment Variables

You can use environment variables so the same application image runs in multiple environments without changing application.yaml:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger.observability.svc.cluster.local:4318
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment=production
~~~

When configuring via environment variables, **OTEL_SERVICE_NAME** sets the service name; **OTEL_RESOURCE_ATTRIBUTES** adds other Resource attributes. Deployment environment values can override defaults in application.yaml via Spring and OpenTelemetry SDK binding mechanisms.

If using OTLP/gRPC, change the protocol to **grpc** and the endpoint to port 4317:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger.observability.svc.cluster.local:4317
~~~

Do not send HTTP/protobuf to a gRPC port or gRPC to an HTTP receiver. If there is a Collector in between, the endpoint must point to the Collector; the Collector will forward to Jaeger.

### 4.3. Connecting to Jaeger v2

In a common all-in-one setup, Jaeger v2 receives OTLP/gRPC on port 4317 and OTLP/HTTP on port 4318. Confirm the actual receivers enabled in your deployed Jaeger configuration file.

Data flow:

1. The starter creates spans from instrumented requests or operations.
2. The SDK applies the sampler and processes spans via processors.
3. The OTLP exporter sends spans to the Jaeger receiver or Collector.
4. The Jaeger traces pipeline processes spans and writes them to storage.
5. The query service serves traces to the Jaeger UI.

Jaeger v2 is built on the OpenTelemetry Collector. If you want to centralize retries, batching, metadata enrichment, or tail sampling, you can send from the starter to a standalone Collector before Jaeger. In that model, the application only needs to know the Collector endpoint; Jaeger remains the storage and query backend. [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/).

## 5. Automatic Instrumentation Provided by the Starter

The starter uses Spring Boot auto-configuration to register corresponding instrumentations when required dependencies and frameworks are present. Notable instrumentation groups include:

| Component | Observed Behavior |
|---|---|
| Spring Web MVC | Creates server spans for HTTP request handling and extracts trace context |
| Spring WebFlux | Instruments outbound requests through supported WebClient |
| RestTemplate | Creates spans for outbound requests through RestTemplate beans |
| RestClient | Instruments requests through initialization patterns supported by the starter |
| Kafka client | Integrates instrumentation for Kafka clients when matching dependencies exist |
| JDBC and database clients | Can add corresponding instrumentation depending on dependencies and config |
| Micrometer | Provides a bridge from Micrometer to OpenTelemetry when appropriately integrated |

Spring Web MVC autoconfiguration adds a servlet Filter to create server spans for requests and continue trace context received in HTTP requests. For Spring WebFlux, the starter integrates WebClient instrumentation; RestTemplate, RestClient, and WebClient must be created in ways supported by auto-configuration so interceptors or filters are attached properly. [Out-of-the-box instrumentation](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/out-of-the-box-instrumentation/).

Example using a Spring-managed RestClient Builder:

~~~java
package com.example.checkout;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

@RestController
public class InventoryController {

    private final RestClient restClient;

    public InventoryController(RestClient.Builder builder) {
        this.restClient = builder
            .baseUrl("http://inventory-service")
            .build();
    }

    @GetMapping("/inventory-check")
    public String checkInventory() {
        return restClient.get()
            .uri("/health")
            .retrieve()
            .body(String.class);
    }
}
~~~

When RestClient is built from a Spring-provided Builder, instrumentation can create client spans and propagate trace context to the target service. If you instantiate HTTP clients manually or use a library without matching instrumentation, verify support or add manual instrumentation.

Similarly, with WebClient:

~~~java
package com.example.checkout;

import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

@Service
public class PricingClient {

    private final WebClient webClient;

    public PricingClient(WebClient.Builder builder) {
        this.webClient = builder
            .baseUrl("http://pricing-service")
            .build();
    }

    public String getPrice() {
        return webClient.get()
            .uri("/price")
            .retrieve()
            .bodyToMono(String.class)
            .block();
    }
}
~~~

Using a Spring-managed Builder lets the starter register necessary filters. If constructing WebClient or RestClient differently, consult the starter's instrumentation guide and verify trace context is transmitted across requests.

## 6. Adding Spans for Business Logic

Automatic instrumentation typically describes HTTP requests, client calls, or library queries. It does not understand the meaning of individual business steps like credit checks, fee calculations, promotion decisions, or payment approvals. You can extend traces using annotations or the OpenTelemetry API.

### 6.1. Using @WithSpan and @SpanAttribute

The starter supports annotations:

- **@WithSpan:** wraps a method in a span.
- **@SpanAttribute:** records a method parameter as a span attribute.
- **Span.current():** retrieves the current span to add events or attributes.

For annotations to work, add the Spring Boot AOP starter:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
~~~

Example:

~~~java
package com.example.checkout;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.instrumentation.annotations.SpanAttribute;
import io.opentelemetry.instrumentation.annotations.WithSpan;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    @WithSpan("payment.authorize")
    public void authorize(
            @SpanAttribute("payment.provider") String provider) {
        Span.current().addEvent("payment.authorization.started");

        // Perform payment gateway call step here.

        Span.current().setAttribute("payment.authorization.result", "accepted");
    }

    @WithSpan(value = "payment.gateway.call", kind = SpanKind.CLIENT)
    public void callGateway() {
        // Perform call to payment gateway.
    }
}
~~~

An annotated method creates a span with the specified name; if omitted, it defaults to the class and method name. SpanKind defaults to INTERNAL. You can select CLIENT, SERVER, PRODUCER, or CONSUMER when the operation genuinely plays that role.

Annotations rely on Spring AOP proxies. They only take effect when calls pass through a Spring-managed proxy. If a method in the same class directly calls another method marked with @WithSpan, self-invocation can bypass the proxy and the annotation will not create a span. Place the instrumented method in an appropriate Spring bean and invoke it from another bean, or use the OpenTelemetry API to create spans manually. [OpenTelemetry Spring Boot starter — Annotations](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/annotations/).

Do not put secrets, tokens, card numbers, or personal information into SpanAttributes. Only record values helpful for investigation and vetted for safety.

### 6.2. When to Use the OpenTelemetry API?

Use the API when you need precise control over span lifecycle, creating events, setting status, adding links, or instrumenting asynchronous logic. Annotations suit simple method-level spans; the API suits operations with complex branching where you must explicitly decide when the span ends.

Regardless of approach, keep span names stable by operation type. Do not put per-request variable IDs into span names; if querying is needed, consider attributes with appropriate cardinality and privacy controls.

## 7. Sampling and Span Limits

The starter uses OpenTelemetry SDK Autoconfiguration, so samplers and span limits can be configured via supported SDK properties. Sampling determines which traces are retained before export. If the SDK drops a trace during head sampling, Jaeger will not receive that trace.

Example using a parent-based sampler at a 10% rate for root traces via environment variables:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.1
~~~

Verify property names and samplers supported by the SDK version managed by your BOM. When a service receives a trace context already marked sampled from upstream, the parent-based sampler preserves the parent's decision so services maintain trace consistency.

Do not raise sampling to 100% in production just for testing if traffic is high. You can temporarily increase it in local or staging environments, then evaluate CPU, network, queues, and storage before applying higher rates.

Spans also have limits on the number of attributes, events, links, and string lengths. These limits help control trace size and prevent a single span from carrying excessive data. [SDK configuration — OpenTelemetry Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/sdk-configuration/).

## 8. Deploying on Kubernetes

In Kubernetes, avoid hard-coding the Jaeger endpoint into source code. Use ConfigMaps or environment variables so the application can send traces to a Collector or Jaeger Service depending on the environment.

Example environment variables for a Deployment:

~~~yaml
env:
  - name: SPRING_APPLICATION_NAME
    value: checkout-api
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger.observability.svc.cluster.local:4318
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.version=1.4.0,deployment.environment=production
~~~

If using a Collector gateway, replace the endpoint with the Collector's DNS, for example:

~~~yaml
- name: OTEL_EXPORTER_OTLP_ENDPOINT
  value: http://otel-collector.observability.svc.cluster.local:4318
~~~

The Collector will then forward traces to Jaeger per the configured pipeline. If Jaeger or the Collector requires TLS, configure certificates and endpoints accordingly; do not use insecure mode for connections over untrusted networks.

With multiple replicas of the same application, all should share the same **service.name**. Instance-specific Resource attributes like pod name or instance ID can be supplemented via the Kubernetes Downward API or Collector processors. This enables Jaeger to group the service accurately while still distinguishing individual instances.

## 9. Verifying Traces in the Jaeger UI

After the application starts, send an HTTP request to an instrumented endpoint. Open the Jaeger UI, select the service name configured in Spring Boot, and search for new traces.

Check in order:

1. **Service:** does the service name in Jaeger match spring.application.name or OTEL_SERVICE_NAME?
2. **Server span:** does the incoming request to Spring MVC or WebFlux create a server span?
3. **Client span:** do calls via RestClient, RestTemplate, or WebClient create child spans?
4. **Context propagation:** does the TraceId continue into the target service?
5. **Custom span:** do methods with @WithSpan appear with the expected names?
6. **Attributes:** do Resource and span attributes provide enough information for analysis?
7. **Sampling:** was the trace dropped before export?

A sample trace might look like:

~~~text
checkout-api: GET /checkout/{id}              SERVER
  checkout-api: payment.authorize             INTERNAL
    checkout-api: payment.gateway.call       CLIENT
  checkout-api: GET inventory-service/health CLIENT
    inventory-service: GET /health           SERVER
~~~

If you only see the server span without client spans, check how the client bean is constructed, its instrumentation, and context propagation. If you only see custom spans without request spans, check Spring Web auto-configuration and the web dependencies in use.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| App starts but Jaeger has no traces | Exporter not enabled or wrong endpoint | Check traces exporter, OTLP endpoint, and exporter logs |
| Connection error to Jaeger | Wrong port or protocol | HTTP/protobuf uses HTTP receiver; gRPC uses gRPC receiver |
| Jaeger displays unknown_service | Resource lacks service.name | Set spring.application.name or OTEL_SERVICE_NAME |
| Traces appear only for some requests | Low sampling rate or sampler drops traces | Check sampler and parent context |
| Server span exists but no client span | Client not instrumented or bean created improperly | Use Spring-managed builder and verify client support |
| No spans from @WithSpan | Missing AOP dependency or self-invocation | Add spring-boot-starter-aop and call through Spring proxy |
| Duplicate spans | Java agent and starter both instrumenting the operation | Check JVM launch flags and dependencies; pick one primary instrumentation mechanism |
| Trace split at another service | Context propagation not working | Check W3C Trace Context, HTTP client, and proxy/gateway |
| Traces present but missing attributes | SDK span limits or attributes not attached | Check span limits and instrumentation |
| Data disappears after Jaeger restart | Ephemeral storage backend or data lost before export | Check Jaeger storage and SDK/exporter queue |

### 10.1. Checking Endpoint and Protocol

OTLP/HTTP and OTLP/gRPC use different receivers. For Jaeger v2, common ports are 4318 for HTTP and 4317 for gRPC. Verify the actual receivers in Jaeger's configuration before changing the exporter.

When using OTLP/HTTP with a shared endpoint, the exporter usually adds the signal path automatically. If using a trace-specific endpoint, specify the **/v1/traces** path explicitly. If receiving HTTP 404 or protocol errors, check the endpoint and path before debugging instrumentation.

### 10.2. Checking Overridden Configuration

Spring Boot uses relaxed binding, and environment variables can override values in application.yaml. When local has traces but Kubernetes does not, compare the pod's actual environment variables against the config packaged in the image.

Check:

- OTEL_SERVICE_NAME and OTEL_RESOURCE_ATTRIBUTES.
- OTEL_TRACES_EXPORTER.
- OTEL_EXPORTER_OTLP_PROTOCOL.
- OTEL_EXPORTER_OTLP_ENDPOINT or trace-specific endpoint.
- Sampler properties and sampling arguments.
- TLS, DNS, and NetworkPolicy configuration.

Do not log tokens, certificate private keys, or sensitive data during diagnostics.

### 10.3. Avoiding Multiple SDK Initializations

A Spring Boot application should have only one clear OpenTelemetry SDK initialization path. Attaching the Java agent while also adding the Spring Boot starter, or manually initializing the SDK alongside auto-configuration, can lead to duplicate spans, differing Resources, inconsistent context propagation, or multiple exporters sending the same data.

If you need the Java agent for certain specialized instrumentations, explicitly design the instrumentation split and test to ensure the same operation is not double-instrumented. Do not manually instantiate OpenTelemetrySdk in application code when the starter already manages the SDK, unless you have advanced requirements and have disabled or replaced the corresponding auto-configuration.

## 11. Distinguishing the OpenTelemetry Starter from Spring Boot OpenTelemetry Support

Spring Boot can provide its own tracing integration through Micrometer Tracing. Current Spring Boot documentation also lists the **spring-boot-starter-opentelemetry** dependency for OpenTelemetry integration with OTLP. That integration path belongs to Spring Boot and Micrometer; it is distinct from the **io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter** artifact of the OpenTelemetry Java Instrumentation project.

Do not add both starters simultaneously just because their names look similar. Before choosing, decide whether the application wants to use the OpenTelemetry SDK starter directly or the Micrometer Tracing bridge under Spring Boot's observability model. Then choose the matching dependency, property namespace, and APIs. [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).

## 12. Recommended Implementation Workflow

1. **Evaluate options:** compare the Java agent and starter regarding native images, startup overhead, instrumentation coverage, and other JVM agents.
2. **Verify compatibility:** confirm Spring Boot, Java, and starter versions are compatible.
3. **Add BOM and dependency:** align OpenTelemetry versions and avoid scattered version declarations.
4. **Set service identity:** configure spring.application.name, service.version, and deployment environment.
5. **Configure OTLP:** choose HTTP/protobuf or gRPC, Jaeger or Collector endpoint, and TLS.
6. **Verify instrumentation:** trigger HTTP requests and client calls, confirming server/client spans.
7. **Add business spans:** use @WithSpan or the OpenTelemetry API on operations needing deeper analysis.
8. **Configure sampling:** pick a rate suited to traffic and observability goals.
9. **Test deployment:** verify traces in the Jaeger UI, then test under load and connection failures.
10. **Monitor operations:** watch export errors, dropped spans, sampling, queues, and storage backend.

## 13. Completion Checklist

- [ ] Confirmed the starter fits the specific requirements better than the Java agent.
- [ ] Spring Boot and starter versions verified for compatibility.
- [ ] OpenTelemetry BOM imported with unified version management.
- [ ] opentelemetry-spring-boot-starter dependency added properly.
- [ ] spring.application.name or OTEL_SERVICE_NAME set stably.
- [ ] OTLP protocol and endpoint match Jaeger v2 or Collector.
- [ ] Jaeger receiver and traces pipeline are active.
- [ ] Server spans and client spans appear in Jaeger UI.
- [ ] Trace context propagates across inter-service calls.
- [ ] @WithSpan annotations operate through Spring AOP proxies if used.
- [ ] Sampling and Resource attributes fit the environment.
- [ ] No two SDKs or instrumentation mechanisms create duplicate spans.
- [ ] OTLP endpoint and Jaeger UI are protected per network and TLS policies.

## References

- [OpenTelemetry — Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/)
- [OpenTelemetry — Getting started](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/getting-started/)
- [OpenTelemetry — SDK configuration](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/sdk-configuration/)
- [OpenTelemetry — Declarative configuration](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/declarative-configuration/)
- [OpenTelemetry — Out-of-the-box instrumentation](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/out-of-the-box-instrumentation/)
- [OpenTelemetry — Annotations](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/annotations/)
- [OpenTelemetry — OTLP exporter configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Maven Central — opentelemetry-spring-boot-starter](https://central.sonatype.com/artifact/io.opentelemetry.instrumentation/opentelemetry-spring-boot-starter)
