# Startup Overhead and Limitations in Native Image Environments

OpenTelemetry Java agent automatically instruments applications running on the JVM by intercepting class loading and modifying bytecode at runtime. This approach provides Java/Spring Boot applications with traces, metrics, and logs without major edits to business code, yet the agent also requires initialization time, memory, and CPU resources to load instrumentation, monitor classes, and process telemetry.

GraalVM Native Image builds an executable by analyzing the application and compiling it ahead-of-time (AOT). A native executable does not run on a standard JVM, so it lacks JVM runtime mechanisms like the Java Instrumentation API to load the OpenTelemetry Java agent via the -javaagent option. This is an important architectural limitation: you can run the Java agent in a Spring Boot application on the JVM, but you cannot attach that agent to a native executable the way you do when starting a JVM.

This lesson belongs to module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, chapter Java agent. It analyzes agent overhead on the JVM, limitations when moving to native images, distinguishes the OpenTelemetry Java agent from the GraalVM tracing agent, and covers suitable instrumentation options for native applications.

## 1. Two Different Execution Models

Before comparing overhead, distinguish an application running on the JVM from a native executable.

| Characteristic | JVM with OpenTelemetry Java agent | GraalVM Native Image |
|---|---|---|
| Execution mode | Bytecode running on JVM | Code compiled AOT into an executable |
| Java agent | Loaded at JVM startup via -javaagent | No JVM runtime to load an agent that way |
| Instrumentation | Can transform bytecode as classes load | Most structure is decided during the build |
| Reflection/class loading | JVM supports broad dynamic behavior | Requires reachability metadata for many dynamic features |
| JIT | Has JIT and warm-up | No HotSpot JIT in native executable |
| Startup | Incurs JVM and agent initialization overhead | Typically starts faster |
| Runtime telemetry customization | Agent offers rich config and extensions | Typically requires native-compatible instrumentation/API/SDK integrated before build |

~~~mermaid
flowchart TD
    A["Java application"] --> B{"Runtime model"}
    B --> C["JVM"]
    B --> D["Native Image"]
    C --> E["JVM starts"]
    E --> F["-javaagent loads"]
    F --> G["Instrument classes at runtime"]
    G --> H["Application + OpenTelemetry SDK"]
    D --> I["Native Image AOT build"]
    I --> J["Native executable"]
    J --> K["Instrumentation integrated at build time"]
    K --> L["Application + native-compatible SDK"]
~~~

Both models can provide telemetry, but their integration mechanisms differ. Do not take JVM agent deployment instructions and apply them verbatim to a native executable.

## 2. What Does the OpenTelemetry Java Agent Do at JVM Startup?

When running the JVM with the agent, the Java agent option is processed before invoking the application's main method. The agent registers instrumentation with the JVM, loads configuration, and prepares matching instrumentation modules.

Example:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar orders-service.jar
~~~

During startup, the agent may perform these tasks:

1. Initialize premain and read configuration.
2. Set up class transformers and instrumentation mechanisms.
3. Load helper classes, instrumentation modules, and required dependencies.
4. Register hooks to detect matching classes when the JVM loads them.
5. Initialize or configure the OpenTelemetry SDK, propagators, exporters, and related components.
6. Prepare the export pipeline to receive telemetry once the application starts running.

Not every instrumentation transforms every class immediately at JVM startup. Many transformers act when the corresponding classes are loaded. Therefore, overhead may appear spread across startup and when the application handles its first requests of each type.

## 3. Sources of Overhead in the Java Agent

Overhead is not solely the execution time of premain. Consider the entire lifecycle.

### 3.1 Startup and Class Loading

The agent must load configuration, instrumentation modules, and helper classes. When frameworks or libraries are loaded, transformers check whether classes match instrumentation rules and may generate transformed bytecode.

Impact depends on:

- Number of enabled instrumentations.
- Frameworks and libraries used by the application.
- Number of classes loaded during startup.
- Number of classes matching instrumentation.
- Versions of the JVM, agent, and dependencies.
- Configuration of exporters, resource detectors, and propagators.

Spring Boot applications with many auto-configurations and libraries may have a different startup profile than a small Java application. There is no fixed overhead figure applicable to every service.

### 3.2 Runtime CPU

When instrumentation is active, certain calls may create spans, record attributes, inject/extract context, or record metrics. These operations consume CPU and can increase allocations.

For example, a request passing through HTTP server, Spring MVC, JDBC, and HTTP client can create multiple spans. The number of spans, attributes, events, and log records affects processing and export cost.

### 3.3 Memory

Memory consumption sources can include:

- Classes and helper classes loaded by the agent.
- Instrumentation state and metadata.
- Active spans along with attributes/events.
- Batch queues of span/log processors.
- Metric aggregation state and cardinality.
- Export buffers, retry state, and temporary objects.

If exporter queues are too large or attributes have high cardinality, memory usage can rise significantly. Monitor heap, allocation rate, queue utilization, and dropped telemetry.

### 3.4 Network and Collector

The agent sends telemetry via exporters. Data volume depends on span count, attribute sizes, sampling policy, metric collection, and logging configuration. Exporters can add network traffic and serialization CPU cost.

The Collector also needs resources to receive, batch, transform, tail-sample, and export. Optimizing only on the application side without monitoring the Collector can shift the bottleneck into the telemetry tier.

## 4. Distinguishing Startup Overhead, Warm-Up, and Steady State

When measuring overhead, do not collapse everything into a single metric.

- **Process startup:** time from process launch until the application is ready to accept traffic.
- **First request latency:** latency of initial requests; may include class loading, lazy initialization, and JIT compilation.
- **Warm-up:** phase where the JVM optimizes code via JIT and caches warm up.
- **Steady state:** behavior once the application has stabilized under representative load.

The Java agent can increase startup and first-request latency due to loading instrumentation. In steady state, overhead depends on the number of actually triggered instrumentations and the telemetry volume recorded.

Native images typically reduce startup time and do not require JVM-style JIT warm-up, yet that does not mean every native request is faster under all workloads. Native code lacks adaptive runtime JIT optimizations; steady-state performance must be measured separately.

### 4.1 Metrics Table to Measure

| Metric | How to Measure | Purpose |
|---|---|---|
| Startup-to-ready | Time from process start to readiness success | Assess readiness time |
| First-request p50/p95 | Send requests immediately after readiness | Measure class loading/lazy initialization cost |
| Steady-state throughput | Sustained load over a sufficiently long window | Compare processing capacity |
| Request p95/p99 | Measure latency under identical load profile | Detect tail latency |
| CPU usage | CPU time or process CPU | Assess instrumentation overhead |
| RSS and heap | Process memory, heap, and allocations | Assess footprint |
| GC activity | Pause, frequency, and allocation pressure | Identify memory pressure impact |
| Telemetry volume | Span/record counts, exported bytes, queue drops | Assess observability cost |
| Collector load | CPU, memory, queues, and export errors | Detect downstream bottlenecks |

## 5. Designing a Fair Benchmark

A useful benchmark compares configurations under identical conditions.

You can create three groups:

1. JVM without agent.
2. JVM with OpenTelemetry Java agent.
3. Native Image with instrumentation integrated in a native-compatible manner.

Keep business logic, datasets, endpoints, dependencies, load profiles, and environment settings as identical as possible. Note that telemetry configuration in the native group may differ from the JVM agent, so results compare two deployment models rather than isolating a single variable.

Procedure:

1. Build the artifact and native executable from the same source revision.
2. Use the same dependency versions and service identity configuration.
3. Run each group with equivalent CPU/memory resources.
4. Measure startup-to-ready multiple times, excluding anomalous cold build/environment runs per a defined rule.
5. Send representative workloads for both first-request and steady-state phases.
6. Record throughput, p50/p95/p99, CPU, RSS, heap/GC, and telemetry volume.
7. Repeat enough times to see variance; report median and spread rather than a single run.
8. Verify telemetry data is complete and equivalent in coverage before comparing.
9. Incrementally increase/decrease instrumentation or sampling to pinpoint cost sources.
10. Record JVM/GraalVM, agent, SDK, Collector versions, and build flags.

Do not disable exporters or lower sampling in one group without noting it explicitly. If one setup exports fewer spans, it may run faster simply because it does less observability work; such a comparison does not reflect the overhead of equivalent telemetry.

## 6. Limitations of the Java Agent in Native Image

OpenTelemetry Java agent relies on the JVM's Java agent mechanism and the ability to instrument bytecode when classes load at runtime. A Native Image executable does not run under a standard JVM and does not provide the same runtime Instrumentation mechanism to attach an agent.

Therefore, the launch method for the JVM:

~~~bash
java -javaagent:opentelemetry-javaagent.jar -jar app.jar
~~~

does not apply to a native executable:

~~~bash
./app-native -javaagent:opentelemetry-javaagent.jar
~~~

The -javaagent flag is an option of the JVM launcher, not an option of the native executable. You cannot enable the OpenTelemetry Java agent by setting an environment variable or placing the JAR file beside the native binary.

### 6.1 Why Does Closed-World Analysis Affect Instrumentation?

Native Image analyzes reachable components and compiles them into an executable. Many dynamic JVM capabilities such as reflection, dynamic class loading, resource lookup, and proxy generation must be known ahead of time or described via metadata.

The Java agent runtime typically relies on observing loaded classes and transforming bytecode after the JVM starts. In a native image, most code is already fixed during the build process. There are no equivalent runtime hooks for the agent to transform classes as on a JVM.

This is an architectural difference, not merely a missing dependency. Adding the agent JAR to the native image classpath does not create an equivalent premain/bytecode transformer mechanism either.

### 6.2 Do Not Confuse with the GraalVM Native Image Tracing Agent

GraalVM provides a tracing agent that can run on a JVM application to observe dynamic accesses—such as reflection, resources, JNI, or proxies—and generate reachability metadata for Native Image builds.

Illustrative example:

~~~bash
java \
  -agentlib:native-image-agent=config-output-dir=./native-config \
  -jar app.jar
~~~

This mechanism differs from the OpenTelemetry Java agent:

| Criterion | OpenTelemetry Java agent | GraalVM Native Image tracing agent |
|---|---|---|
| Purpose | Auto-instrument and export telemetry | Record dynamic accesses to generate metadata for native builds |
| Output data | Traces, metrics, logs via SDK/exporters | Reachability/reflection/resource/proxy configuration |
| Role when running on JVM | Collects telemetry | Observes behavior to assist builds |
| Interchangeable? | No | No |

The GraalVM tracing agent does not generate OpenTelemetry traces, metrics, or logs. Running it also does not make the OpenTelemetry Java agent compatible with native executables.

## 7. Observability Options for Native Applications

Native Image can still emit telemetry if instrumentation and the SDK are integrated into the application before build time, provided the required libraries and exporters are compatible with the native environment in use.

Approaches:

| Approach | Advantages | Limitations / Work Required |
|---|---|---|
| Run JVM with OpenTelemetry Java agent | Broad auto-instrumentation, minimal code edits | Incurs JVM/agent overhead; not a native executable |
| Native Image with OpenTelemetry API/SDK | Explicit control over instrumentation and exporters | Requires verifying native compatibility, reachability metadata, and code instrumentation |
| Spring Boot + Micrometer Observation/Tracing | Integrates with Spring's observability abstraction | Select suitable bridge/exporter; verify native support per version |
| Stdout logs + Collector filelog/container runtime | Simple, fits text/JSON logs | Does not auto-create trace spans; needs correlation fields to link logs |
| Metrics scrape from endpoint | Collector/Prometheus can scrape metric endpoints | Does not replace distributed traces |

No single option provides automatic parity with every instrumentation in the Java agent. Required observability scope must be decided upfront: HTTP server/client, database, messaging, cache, logs, metrics, or business spans.

## 8. Integrating OpenTelemetry SDK Explicitly in a Native Executable

One approach is manually instrumenting critical business boundaries using the OpenTelemetry API and configuring the SDK explicitly. This avoids relying on the agent's runtime bytecode transformation.

Example initializing a tracing provider:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.version"), "1.4.0"
    ))
);

OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setResource(resource)
        .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
        .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();

Tracer tracer = openTelemetry.getTracer("com.example.orders");
~~~

This is a minimal API/SDK example for traces. The application must configure proper shutdown lifecycle hooks to flush the exporter. If using logs and metrics, configure the corresponding LoggerProvider and MeterProvider on the same OpenTelemetrySdk.

With native images, you cannot assume the entire dependency chain is compatible merely because Java code compiles. Verify exporters, gRPC/HTTP transport, Resource detectors, service loading, reflection, and transitive libraries inside the built executable itself.

### 8.1 Prefer Explicit Configuration When Native Is Required

Items to verify:

- Use API/SDK and exporters with versions aligned via BOM.
- Prefer explicit provider initialization if auto-configuration relying on reflection/service loading is unsupported in the build.
- Verify OTLP transport, TLS, and DNS work inside the native executable.
- Supply reachability metadata for reflection, resources, or proxies when libraries require it.
- Verify shutdown hooks and processor flushing within the application lifecycle.
- Test on the exact OS/architecture of the release image.
- Do not infer native compatibility from test runs on the JVM.

### 8.2 Reachability Metadata

Reachability metadata describes components that static analysis may miss, such as classes accessed via reflection, resources loaded by name, proxies, or JNI. Some libraries ship bundled metadata or provide it via a metadata repository; some cases require additional application configuration.

If metadata is missing, failures may surface only in the native executable, such as:

- Class or constructor invoked via reflection not found.
- Configuration resource omitted from packaging.
- Dynamic proxy/interface not generated.
- Service provider not discovered.
- TLS or native transport missing required components.

Do not indiscriminately add metadata for the entire classpath. Use build output and runtime errors to identify the exact components that need retention.

## 9. Spring Boot Native and Micrometer

Spring Boot supports building native executables via GraalVM Native Image and AOT processing. In Spring applications, Micrometer Observation/Tracing can serve as a suitable abstraction to instrument HTTP, services, and business operations.

An architecture might include:

~~~mermaid
flowchart TD
    A["Spring Boot application"] --> B["Micrometer Observation / Tracing"]
    B --> C["OpenTelemetry bridge / exporter"]
    C --> D["OpenTelemetry Collector"]
    D --> E["Trace / metric backend"]
    A --> F["Structured logs"]
    F --> D
~~~

Select versions of Spring Boot, Micrometer, bridges, and exporters that support native mode per their compatibility matrices. Do not assume every auto-configuration or third-party instrumentation works in native mode merely because the Spring Boot app built successfully.

### 9.1 Distinguishing Auto-Configuration from the Java Agent

Spring or Micrometer auto-configuration runs inside the application and wires beans/SDK through framework mechanisms. The Java agent hooks into the JVM from outside the application and instruments bytecode. The two differ in scope, lifecycle, and limitations.

A native image can run some AOT-processed auto-configurations, but that does not mean the Java agent runtime works too. When choosing Spring integration, check separately:

- Beans created during AOT processing.
- Reflection and resource metadata.
- Exporter transport.
- Per-library instrumentation.
- Trace context propagation across executors and messaging.
- Shutdown/flush.

### 9.2 Preserving Trace Context Across Async

When manually instrumenting a native application, preserve propagation across async boundaries. Thread-local Context does not automatically cross every executor or callback. Use the library/framework's context propagation mechanism or wrap tasks using the OpenTelemetry Context API, and test on the native executable.

Using an explicit SDK does not automatically instrument every library. Spans for business operations and required boundaries must be created via the API or integrated instrumentation.

## 10. Other Limitations When Moving to Native Image

Beyond the Java agent runtime, evaluate additional limitations:

### 10.1 Dynamic Instrumentation and Extensions

Extensions relying on runtime transformers or dynamic class loading may not work in native images. Confirm whether an extension provides native-compatible instrumentation or supports JVM only.

### 10.2 ServiceLoader and Reflection

Some exporters, detectors, or propagators are discovered via ServiceLoader. Native builds may require metadata or build settings to bundle used service descriptors and implementations.

### 10.3 Resource Detection

Resource detectors may read environment variables, system properties, files, or platform metadata. Native executables can still read some of these sources, yet specific detectors must be tested. Not every detector behaves identically in containers, Kubernetes, or serverless environments.

### 10.4 Native Transport and TLS

OTLP exporters may depend on HTTP/gRPC transports, DNS, certificate stores, and native libraries. Test connectivity to the Collector in the exact runtime image, especially when using distroless or minimal images.

### 10.5 Sampling and Export Queues

Head sampling and batch processors can still be used if the SDK/exporter are compatible. However, native process resources and workload profiles may differ from the JVM. Measure queue capacity, export timeouts, dropped spans, and shutdown flushes on the actual executable.

### 10.6 No JIT Warm-Up

Native executables lack HotSpot JIT compilation. This can improve readiness time, though steady-state performance depends on AOT compilation quality, profiles, compiler options, and workload. Do not infer zero instrumentation overhead just because startup is fast.

## 11. Strategies to Reduce Java Agent Overhead on the JVM

If you stay on the JVM because broad auto-instrumentation is needed, optimize layer by layer:

1. Start with the set of instrumentations required for your frameworks and libraries.
2. Disable instrumentations unrelated to the application.
3. Use appropriate sampling to control exported trace volume.
4. Limit the number and size of span attributes/events.
5. Avoid recording large payloads or high-cardinality data.
6. Tune batch processor and exporter timeouts appropriately.
7. Monitor queue drops and export failures.
8. Enable only needed Resource detectors rather than all detectors.
9. Compare overhead before/after each change.
10. Upgrade the agent carefully and re-benchmark when changing versions.

Disabling unnecessary instrumentation can reduce class transformation, span counts, and exported data. However, disabling instrumentation at a critical boundary can omit client/server or database spans that operators need for diagnosis.

## 12. Choosing JVM Agent or Native Image?

| Decision Criterion | Favors JVM + Agent | Favors Native Image + SDK |
|---|---|---|
| Need broad auto-instrumentation | Yes | Must check each integration or instrument manually |
| Very fast startup is a priority | Depends on workload | Usually advantageous |
| Want runtime instrumentation changes | More flexible | Requires rebuild if code/integrations change |
| Many dynamic libraries | JVM is typically easier | Requires evaluating reachability metadata |
| Want to reduce JVM runtime dependency | No | Yes |
| Team accepts manual instrumentation | Not required | Often requires more active effort |
| Exporter native compatibility | Not applicable in same way | Must verify every dependency |

Do not choose native image solely because an empty app benchmarks faster at startup. Measure with the same workload and include instrumentation cost, exporters, Collector, memory, and telemetry completeness.

## 13. Pre-Release Checklist for Native Executables

### Build and Dependencies

- Confirm the Java agent is not used as a runtime agent for the native executable.
- Select OpenTelemetry API/SDK/exporters with appropriate native compatibility.
- Align versions via BOM.
- Verify reachability metadata for reflection, resources, proxies, and service loading.
- Build for the exact OS and architecture of the target release environment.

### Telemetry

- Confirm Resource has appropriate service.name, service.version, and environment.
- Verify traces, metrics, and logs reach the Collector.
- Test OTLP gRPC/HTTP, TLS, and authentication.
- Test sampling and batch processor behavior.
- Verify trace context across HTTP, messaging, and async execution.
- Verify log correlation and metric aggregation.

### Performance and Operations

- Measure startup-to-ready and first-request latency.
- Measure steady-state throughput and p95/p99.
- Monitor RSS, CPU, export queues, and dropped telemetry.
- Verify shutdown flush.
- Compare against the JVM baseline on the same workload.
- Have a rollback plan to JVM deployment if an integration proves native-incompatible.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Native executable ignores -javaagent | This is a JVM launcher option | Integrate SDK/instrumentation into app before native build |
| Agent JAR added to image but no telemetry | Native executable does not run premain like JVM | Use JVM mode or native-compatible instrumentation |
| Native build reports missing reflection metadata | Dependency uses reflection/dynamic access | Add required reachability metadata and rebuild |
| SDK initializes on JVM but fails in native | A dependency is not native-compatible | Narrow dependencies and test native executable |
| Collector receives no spans | Exporter transport, endpoint, TLS, or network error | Check OTLP receiver and exporter in runtime image |
| Logs exist without trace context | Context not propagated across execution boundaries | Check instrumentation and propagation in async flows |
| Native image starts fast but slows under load | AOT code/workload differs from JVM steady state | Benchmark runtime and profile real workload |
| Telemetry is dropped | Queue, memory, or export throughput insufficient | Tune batching, queues, and sampling after measuring |

## 15. Decision and Deployment Workflow

When evaluating the Java agent for a service that might move to native image:

1. Identify auto-instrumentation requirements and libraries needing instrumentation.
2. Benchmark the JVM baseline without the agent.
3. Benchmark the JVM with the agent and intended instrumentation set.
4. Measure startup, first request, steady state, CPU, memory, and telemetry volume.
5. If native image is required, build the executable without attaching a runtime Java agent.
6. Choose native-compatible OTel API/SDK or Spring/Micrometer integration.
7. Add reachability metadata based on actual build errors/analysis.
8. Verify traces, metrics, logs, and propagation on the native executable.
9. Re-measure under the same workload and confirm telemetry meets goals without gaps.
10. Select the deployment model based on total operational cost and diagnostic capability.

The OpenTelemetry Java agent brings convenient auto-instrumentation on the JVM at the cost of startup, memory, and telemetry processing overhead. GraalVM Native Image changes the execution model, preventing standard runtime Java agent loading. When a native executable is needed, integrate compatible OpenTelemetry API/SDK or framework instrumentation before build time, verify reachability metadata, and measure both performance and telemetry completeness. The GraalVM tracing agent only collects metadata for native builds and does not replace the OpenTelemetry Java agent.
