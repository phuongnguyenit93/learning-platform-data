# Setting service.name and Resource Attributes for Java Applications

Jaeger groups traces by the service emitting telemetry. For Java applications, service identity must be declared in the OpenTelemetry Resource, especially the **service.name** attribute. When this attribute is stable and consistent, operators can search traces by the right service, distinguish deployment versions, and identify which instance emitted a span.

The Resource is attached to the TracerProvider and shared across all spans created by that provider. Therefore, **service.name**, namespace, version, and deployment environment describe the running application or instance; they are not per-request data. Attributes that vary per operation—such as HTTP method, route, order ID, or database name—should be placed on the corresponding span.

In Jaeger v2, Java applications typically send traces via OTLP to Jaeger's receiver or an OpenTelemetry Collector in front of Jaeger. Jaeger displays services based on the span's Resource. If the Resource is missing or has an incorrect **service.name**, traces may appear under an unidentifiable default name, making search and service dependency analysis difficult.

## 1. Distinguishing Resource, Span Attributes, and Instrumentation Scope

OpenTelemetry divides metadata into distinct scopes:

- **Resource** describes the entity emitting telemetry: service, instance, environment, container, host, or Kubernetes cluster.
- **Span attributes** describe a specific operation: HTTP method, route, query type, status code, or business properties.
- **Instrumentation scope** identifies the library or instrumentation component creating telemetry, typically including instrumentation name and version.

For example, a checkout service has three replicas. All three replicas share **service.name=checkout**, but each replica has its own **service.instance.id**. A request span might carry **http.request.method=POST** and **url.route=/checkout**; these values vary by operation, so they belong to the span, not the Resource.

| Attribute | Scope | Example | Meaning |
| --- | --- | --- | --- |
| **service.name** | Resource | checkout | Stable logical name of the service |
| **service.namespace** | Resource | commerce | Group or domain containing the service |
| **service.instance.id** | Resource | pod UID or UUID | Identifier of a specific instance |
| **service.version** | Resource | 2.4.1 | Running version of the application |
| **deployment.environment.name** | Resource | production | Deployment environment |
| **http.request.method** | Span | POST | HTTP method of the request |
| **url.route** | Span | /checkout | Route being handled |
| **db.system.name** | Span | postgresql | Database management system for the operation |

Do not place Pod names, hostnames, or container IDs into **service.name**. If every replica has a different service name, Jaeger will display one logical service as many separate services. Keep the service name stable and use **service.instance.id** to differentiate individual instances.

## 2. Choosing an Appropriate Set of Resource Attributes

Resource attributes should reflect the identity and runtime location of the application. A baseline set typically includes:

- **service.name**: mandatory and should be explicitly set; use a short, stable, recognizable name such as **checkout** or **inventory**.
- **service.namespace**: groups related services, such as **commerce** or **payments**. Combining namespace and name helps distinguish identically named services in different domains.
- **service.instance.id**: unique for each instance within the same service. Use the Pod UID, container instance ID, or a UUID generated at process startup.
- **service.version**: deployed application or build version. Do not use this value in place of the service name.
- **deployment.environment.name**: environment such as **development**, **staging**, or **production**.

If running on Kubernetes, you can add **k8s.namespace.name**, **k8s.pod.name**, **k8s.deployment.name**, and **k8s.container.name**. If running on cloud infrastructure, attributes like **cloud.provider**, **cloud.region**, and **cloud.availability_zone** help analyze where failures originate.

Only add attributes useful for querying or diagnostics. Do not put emails, phone numbers, access tokens, session IDs, or personal data in the Resource. The Resource is repeated across many spans and may be retained long-term; adding high-cardinality data also increases storage size and distinct value counts in the backend.

## 3. Quick Configuration with the OpenTelemetry Java Agent

For Java applications packaged as a JAR, the fastest way to start is attaching the OpenTelemetry Java Agent to the startup command. The agent automatically instruments supported libraries and configures the Resource from environment variables or system properties.

Key variables:

| Environment Variable | Purpose |
| --- | --- |
| **OTEL_SERVICE_NAME** | Sets the service.name value |
| **OTEL_RESOURCE_ATTRIBUTES** | Declares additional Resource attributes |
| **OTEL_EXPORTER_OTLP_ENDPOINT** | Shared OTLP endpoint |
| **OTEL_EXPORTER_OTLP_PROTOCOL** | Export protocol, e.g., grpc or http/protobuf |

Example running the application on a development machine, sending OTLP/gRPC to a locally running Jaeger v2:

~~~bash
OTEL_SERVICE_NAME=checkout \
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=development \
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317 \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
java -javaagent:opentelemetry-javaagent.jar -jar checkout.jar
~~~

On Windows PowerShell, set the environment variables before running:

~~~powershell
$env:OTEL_SERVICE_NAME = "checkout"
$env:OTEL_RESOURCE_ATTRIBUTES = "service.namespace=commerce,service.version=2.4.1,deployment.environment.name=development"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
java -javaagent:opentelemetry-javaagent.jar -jar checkout.jar
~~~

In the example, **OTEL_SERVICE_NAME** sets the logical name to checkout; the remaining attributes add namespace, version, and environment. The **localhost:4317** endpoint works when Jaeger publishes the gRPC port on the host machine itself. If the application runs in Docker or Kubernetes, use the Service DNS and internal port reachable from that workload, such as **jaeger:4317** on a Compose network.

When both **OTEL_SERVICE_NAME** and **service.name** inside **OTEL_RESOURCE_ATTRIBUTES** are declared, **OTEL_SERVICE_NAME** takes higher precedence. To avoid confusing configuration, set the service name in one clear place and use **OTEL_RESOURCE_ATTRIBUTES** only for additional Resource attributes.

## 4. Declaring Resource Attributes in the Java SDK

If the application initializes the OpenTelemetry SDK directly instead of using the Java Agent, create the Resource once when initializing the TracerProvider. The Maven example below uses the BOM to align all OpenTelemetry libraries to the same version:

~~~xml
<properties>
    <otel.version>1.50.0</otel.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
~~~

Choose a stable OpenTelemetry Java version and align the BOM with your project's dependencies. The illustrative version can be updated according to the application's dependency policy.

Java example creating a Resource and configuring an OTLP/gRPC exporter:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.api.common.Attributes;

import java.time.Duration;
import java.util.UUID;

public final class Telemetry {
    private static final String SERVICE_NAME = "checkout";

    public static SdkTracerProvider createTracerProvider() {
        String instanceId = System.getenv()
            .getOrDefault("SERVICE_INSTANCE_ID", UUID.randomUUID().toString());

        Resource applicationResource = Resource.create(
            Attributes.builder()
                .put(AttributeKey.stringKey("service.name"), SERVICE_NAME)
                .put(AttributeKey.stringKey("service.namespace"), "commerce")
                .put(AttributeKey.stringKey("service.instance.id"), instanceId)
                .put(AttributeKey.stringKey("service.version"), "2.4.1")
                .put(AttributeKey.stringKey("deployment.environment.name"), "development")
                .build()
        );

        Resource resource = Resource.getDefault().merge(applicationResource);

        OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://localhost:4317")
            .setTimeout(Duration.ofSeconds(10))
            .build();

        return SdkTracerProvider.builder()
            .setResource(resource)
            .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
            .build();
    }

    public static void main(String[] args) {
        SdkTracerProvider tracerProvider = createTracerProvider();
        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        Runtime.getRuntime().addShutdownHook(
            new Thread(tracerProvider::close)
        );

        Tracer tracer = openTelemetry.getTracer("com.example.checkout");
        Span span = tracer.spanBuilder("checkout.process").startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", "web");
            span.setAttribute("order.type", "standard");

            Span paymentSpan = tracer.spanBuilder("payment.authorize").startSpan();
            try (Scope paymentScope = paymentSpan.makeCurrent()) {
                paymentSpan.setAttribute("payment.provider", "example-gateway");
            } finally {
                paymentSpan.end();
            }
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

Key points in the example:

1. **Resource.getDefault()** preserves default attributes detected by the SDK, such as process or host information depending on the environment.
2. **merge(applicationResource)** adds service metadata. When both Resources have the same key, values from the merged-in Resource take precedence; thus application values can override defaults.
3. **setResource(resource)** attaches the Resource to the TracerProvider. Every span created by this provider carries the same Resource.
4. **BatchSpanProcessor** batches spans before sending to Jaeger over OTLP/gRPC. When the process terminates, the shutdown hook closes the provider to flush queued data.
5. **getTracer("com.example.checkout")** sets the instrumentation scope. The scope name identifies the instrumentation and does not replace **service.name**.

This snippet illustrates manual SDK creation. If the application already uses the Java Agent or Spring Boot Starter that auto-configures OpenTelemetry, do not create an additional standalone TracerProvider for the same instrumentation pipeline. Multiple providers or multiple SDKs exporting telemetry simultaneously can cause duplicate traces, missing context, or inconsistent Resource configurations.

## 5. Distinguishing Service Name from Instrumentation Name

The name passed to **openTelemetry.getTracer(...)** is the instrumentation scope name. It is typically the package or module name creating telemetry, such as **com.example.checkout**. This name helps identify which instrumentation library created the span.

**service.name**, by contrast, identifies the running service, such as **checkout**. An application may have multiple instrumentation scopes but a single service.name. Likewise, multiple service instances may share the same service.name while each instance has its own service.instance.id.

| Value | Example | Replaces service.name? |
| --- | --- | --- |
| Service name | checkout | This is the service name used to filter services in Jaeger |
| Instrumentation scope | com.example.checkout | No |
| Service version | 2.4.1 | No |
| Service instance ID | pod UID or UUID | No |
| Span name | checkout.process | No |

Avoid using a span name or package name as the service name. Doing so makes it difficult for operators to identify service boundaries when the system has many modules or instrumentation libraries.

## 6. Setting Resource by Deployment Environment

The Resource should remain stable within a process. Values like service name, version, namespace, and environment should be supplied at application startup. Do not change them per request.

Example configuration for three environments:

| Environment | service.name | service.namespace | deployment.environment.name | service.version |
| --- | --- | --- | --- | --- |
| Local | checkout | commerce | development | 2.4.1-SNAPSHOT |
| Staging | checkout | commerce | staging | 2.4.1-rc2 |
| Production | checkout | commerce | production | 2.4.1 |

Keep **service.name** identical across environments so the service name reflects the same logical component. Use **deployment.environment.name** to distinguish deployment targets. If you want to separate queries by environment, filter by that Resource attribute in the UI or supporting analysis systems.

Do not embed hostnames, Pod names, or environment namespaces into service.name to form names like **checkout-prod-pod-123**. This naming pattern grows the service list with replica count and makes comparisons across environments or versions difficult.

## 7. Attaching Kubernetes Metadata to Java Applications

In Kubernetes, the Downward API can provide Pod metadata to containers. These values can be interpolated into **OTEL_RESOURCE_ATTRIBUTES** when running the Java Agent or read to construct the Resource during manual SDK initialization.

Example env section in a Pod template:

~~~yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: OTEL_SERVICE_NAME
    value: checkout
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: "service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production,service.instance.id=$(POD_UID),k8s.pod.name=$(POD_NAME),k8s.namespace.name=$(POD_NAMESPACE)"
~~~

The POD_UID, POD_NAME, and POD_NAMESPACE variables are declared beforehand so Kubernetes can expand them in the OTEL_RESOURCE_ATTRIBUTES value. The Pod UID is suitable as service.instance.id because it uniquely identifies the lifecycle of each Pod; Pod names can be reused after an old Pod is deleted.

When using the Java Agent, OTEL variables are read when the agent initializes. When using the manual SDK, read metadata from the environment or application configuration and include it in the Resource before building the TracerProvider. Do not assume all Kubernetes attributes automatically appear in the Resource merely because the app runs in a Pod; detection depends on resource detectors or configured metadata injection.

For systems with many workloads, you can let the OpenTelemetry Collector enrich Kubernetes metadata using the Kubernetes Attributes Processor. This centralizes telemetry enrichment at the collector layer, though it requires configuring appropriate RBAC permissions and metadata caching. Avoid simultaneously writing conflicting values for the same key in both the application and collector without clear precedence rules.

## 8. Verifying Resource in Jaeger

After launching the Java application with a valid Jaeger or Collector endpoint, generate some requests and inspect:

1. Open the Jaeger UI and select the **checkout** service.
2. Select the time range containing the generated requests and search for traces.
3. Open a trace, select the root span, and inspect the Resource section or attributes displayed alongside the span.
4. Confirm **service.name**, **service.namespace**, **service.version**, and **deployment.environment.name** have expected values.
5. If there are multiple replicas, compare **service.instance.id** to distinguish spans emitted by each instance.
6. Open the child span **payment.authorize** and confirm its Resource still matches the root span, while span attributes may differ.

The Resource is stored alongside the span. When multiple spans in the same trace are created by the same TracerProvider, they typically carry the same Resource. If spans in a trace originate from different services, each group of spans may have a different Resource; this is normal in distributed traces.

## 9. Diagnosing When Jaeger Displays the Wrong Service Name

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Jaeger displays **unknown_service** or default name | Missing service.name in Resource or agent configuration not loaded | Check OTEL_SERVICE_NAME, system properties, or SDK configuration |
| Multiple services share the same name | Multiple applications using the same service.name | Name by logical service boundaries and use service.namespace if grouping is needed |
| Each Pod appears as a separate service | Pod name or instance ID used as service.name | Set stable service.name; move Pod UID to service.instance.id |
| Missing service.version | Resource attribute not declared or config not passed to provider | Check OTEL_RESOURCE_ATTRIBUTES or Resource builder |
| Incorrect environment attribute | Workload environment variable not provided or wrong key name | Check Pod spec, process environment, and deployment.environment.name key |
| Spans from the same app have different Resources | Multiple TracerProviders or SDKs initialized with different configs | Check SDK lifecycle, Java Agent, and auto-configuring libraries |
| Trace appears in Jaeger but service is not in the expected list | Resource lacks service.name or pipeline modifies/deletes attributes | Compare Resource at the app, collector, and data in UI |

When using the Java Agent, verify the agent was actually loaded by reading startup logs. Confirm the correct agent file in the **-javaagent** argument, the presence of OTEL variables in the process, and reachability of the exporter endpoint. When using the manual SDK, confirm the right provider is registered and tracers are retrieved from the same OpenTelemetry instance.

If the Collector has processors modifying the Resource, inspect the processor configuration and pipeline order. A processor can delete, rename, or overwrite attributes; Jaeger will then only show the post-processed result. Do not inspect only the Java application if data is transformed at an intermediate hop.

## 10. Hands-on Exercise

Create a small Java application with a root span **checkout.process** and a child span **payment.authorize**. Run Jaeger v2 in all-in-one mode or an OpenTelemetry Collector forwarding traces to Jaeger.

Perform these steps:

1. Run the application with the Java Agent and set **OTEL_SERVICE_NAME=checkout**.
2. Set **OTEL_RESOURCE_ATTRIBUTES** including namespace, version, and deployment environment.
3. Send a request to create a trace and find the checkout service in the Jaeger UI.
4. Run two application instances with the same service.name but two different service.instance.id values. Confirm Jaeger still groups traces under one logical service.
5. Change service.name to another value and send a new request. Observe the new service appearing.
6. Run the application in Kubernetes and supply Pod UID, Pod name, and namespace via the Downward API. Verify the corresponding attributes on the trace.
7. If using a Collector, add a Resource processing step in the pipeline and compare metadata before and after passing through the Collector.

The expected outcome is that the learner can explain why service.name belongs to the Resource, distinguish service name from instrumentation scope and span name, supply metadata via the Java Agent or SDK, and use the Jaeger UI to verify service identity and the telemetry-emitting instance.

## 11. References

- [OpenTelemetry – Resource SDK](https://opentelemetry.io/docs/specs/otel/resource/sdk/): creating, detecting, and merging Resources.
- [OpenTelemetry – Resource semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/): service, deployment, host, container, and Kubernetes attributes.
- [OpenTelemetry Java – Getting Started](https://opentelemetry.io/docs/languages/java/getting-started/): Java Agent and SDK configuration.
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/): creating tracers, spans, and managing the SDK.
- [OpenTelemetry Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): OTEL_SERVICE_NAME, OTEL_RESOURCE_ATTRIBUTES, and exporter configuration.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): receiving OTLP traces and querying services in Jaeger UI.
- [Kubernetes – Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/): supplying Pod metadata to containers via environment or volume.
