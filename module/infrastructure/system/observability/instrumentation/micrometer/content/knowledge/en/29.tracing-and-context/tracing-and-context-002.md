# Bridges for OpenTelemetry or Brave and Managing Version Compatibility

Micrometer Tracing provides a unified API for applications to create and manage traces, spans, baggage, and context. This API does not itself decide the specific tracing library or where spans are stored. A bridge connects the Micrometer API to a tracer implementation such as Brave or OpenTelemetry; an exporter/reporter is responsible for sending spans to the receiving system.

When integrating, you must choose exactly one bridge as the primary implementation, select the corresponding exporter, and let dependency management handle compatible versions. Mixing multiple bridges or manually overriding individual tracing libraries easily causes bean conflicts, class loading errors, and runtime failures such as NoSuchMethodError.

## 1. Three Layers in the Micrometer Tracing Architecture

Three components have distinct responsibilities:

| Component | Responsibility | Examples |
| --- | --- | --- |
| Micrometer Tracing API | API used by application code to create spans, obtain the current span, add tags, and manage baggage | Tracer, Span, BaggageManager |
| Bridge | Translates the Micrometer API to a tracer implementation | micrometer-tracing-bridge-brave, micrometer-tracing-bridge-otel |
| Exporter/reporter | Delivers finished spans to a backend or collector | Zipkin reporter, OpenTelemetry OTLP exporter |

Data flow:

~~~mermaid
flowchart LR
    A["Application code / Observation"] --> B["Micrometer Tracing API"]
    B --> C{"Selected bridge"}
    C --> D["Brave tracer"]
    C --> E["OpenTelemetry tracer"]
    D --> F["Zipkin reporter"]
    E --> G["OTLP exporter"]
    F --> H["Zipkin / Collector"]
    G --> H
    H --> I["Tracing backend"]
~~~

A bridge is not synonymous with an exporter. Adding a bridge allows Micrometer to talk to a tracer implementation; the application still needs a reporter/exporter or auto-configuration for spans to reach the backend.

Similarly, an exporter does not replace a bridge. The exporter knows how to send spans using the backend's protocol, while the bridge provides the implementation for the tracing API that Micrometer uses.

## 2. Choosing Brave or OpenTelemetry

Micrometer Tracing supports multiple tracer implementations. The two common choices are Brave and OpenTelemetry.

| Criterion | Brave bridge | OpenTelemetry bridge |
| --- | --- | --- |
| Bridge artifact | micrometer-tracing-bridge-brave | micrometer-tracing-bridge-otel |
| Tracer implementation | Brave | OpenTelemetry SDK |
| Common ecosystem | Zipkin, B3 propagation, and Brave integrations | OpenTelemetry API/SDK, OTLP, Collector, and multiple exporters |
| Common reporter/exporter | Zipkin Reporter | OTLP exporter |
| Suitable when | The system already uses Brave/Zipkin and wants continued compatibility | The system standardizes on OpenTelemetry or sends via an OTel Collector |
| Business API | Can still use Micrometer Tracing/Observation | Can still use Micrometer Tracing/Observation |

Choose based on existing tracing infrastructure, the propagation protocol between services, exporters supported by the backend, and operational requirements. Neither bridge automatically makes an entire distributed system compatible if services use different propagation formats.

### When to Choose Brave?

Brave fits when the existing system uses Zipkin or libraries that already depend on Brave. The bridge lets application code use the Micrometer API while Brave manages spans and context underneath.

If the backend accepts Zipkin, a suitable reporter is needed. For example, the Zipkin Reporter artifact for Brave is:

~~~text
io.zipkin.reporter2:zipkin-reporter-brave
~~~

### When to Choose OpenTelemetry?

OpenTelemetry fits when an organization wants to use the OpenTelemetry API/SDK and ecosystem, send telemetry to an OpenTelemetry Collector, or needs a choice of multiple exporters.

With OTLP, the commonly used exporter is:

~~~text
io.opentelemetry:opentelemetry-exporter-otlp
~~~

The Collector can receive OTLP and forward spans to one or more backends. This approach couples the application to the collector endpoint rather than to a specific storage backend.

## 3. Do Not Add Both Bridges as Default Implementations Simultaneously

A typical Spring Boot application should select one primary tracer implementation. Adding both the Brave bridge and the OpenTelemetry bridge can cause auto-configuration to create multiple beans of the same type or competing tracing components.

Possible consequences include:

- Ambiguity over which Tracer bean gets injected.
- Auto-configuration failing to match missing-bean conditions.
- Spans being created by a different implementation than the configured exporter.
- Inconsistent propagation or sampling behavior.
- A dependency graph containing two tracing library stacks and multiple transitive versions.

Only integrate both when there is an explicit design for bridging or special compatibility, and you have tested how context, exporters, and beans are managed. This is not the default configuration for an application that simply needs tracing.

If migrating from Brave to OpenTelemetry, replace the bridge and exporter under a controlled plan. Do not add the new bridge before removing or isolating the old implementation without verifying auto-configuration.

## 4. Dependencies for Spring Boot with Brave

With Spring Boot 3 and later, a typical setup uses Actuator, the Brave bridge, and the Zipkin reporter:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-brave")
    runtimeOnly("io.zipkin.reporter2:zipkin-reporter-brave")
}
~~~

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-brave</artifactId>
    </dependency>
    <dependency>
        <groupId>io.zipkin.reporter2</groupId>
        <artifactId>zipkin-reporter-brave</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

When using Spring Boot dependency management, you normally omit explicit versions for BOM-managed dependencies. Boot auto-configuration can create the corresponding tracer, observation handler, and reporter when the required dependencies and properties are present.

Example sampling and Zipkin endpoint configuration:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  zipkin:
    tracing:
      endpoint: http://zipkin:9411/api/v2/spans
~~~

This is a reference configuration for Spring Boot versions that have the corresponding properties. Check the configuration metadata for your exact Boot version to confirm supported prefixes and properties. If using an agent or collector as the Zipkin receiver, adjust the endpoint to match the actual network and path.

## 5. Dependencies for Spring Boot with OpenTelemetry

A typical configuration uses the Micrometer OpenTelemetry bridge and the OTLP exporter:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

With OTLP/HTTP, the traces endpoint typically looks like:

~~~text
http://otel-collector:4318/v1/traces
~~~

With OTLP/gRPC, the collector usually listens on port 4317. The protocol and endpoint must match the configured exporter. Do not put an HTTP URL path into a gRPC configuration or vice versa.

Tracing endpoint configuration properties in Spring Boot vary across Boot generations and exporter integrations. Use the configuration metadata of the exact running version to identify the right property; do not infer tracing properties from metrics properties because the two exporters can have different prefixes and settings.

## 6. Managing Versions with a BOM

Micrometer Tracing depends on multiple version-coupled components:

- Micrometer Observation and Micrometer Tracing API.
- Brave or OpenTelemetry bridge.
- Brave core and related reporter modules, or OpenTelemetry API/SDK.
- Exporter/reporter and transport libraries.
- Spring Boot auto-configuration and Actuator.

These libraries may compile with a given version combination yet fail at runtime if a transitive dependency is overridden.

### When Using Spring Boot

Prefer Spring Boot dependency management/BOM. The BOM selects Micrometer, bridge, and related library versions tested together with that Boot release line.

~~~kotlin
plugins {
    id("org.springframework.boot") version "<boot-version>"
    id("io.spring.dependency-management") version "<plugin-version>"
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

Version placeholders are only placed on the Boot plugins in the example. Do not add individual versions to Micrometer/OTel modules if the BOM manages them, unless there is a reason to upgrade and you have verified compatibility.

### When Not Using Spring Boot

Applications that manage dependencies manually need to keep Micrometer modules on the same release line and choose Brave or OpenTelemetry versions compatible with the bridge. Use the official BOM or version catalog of the respective projects instead of declaring a separate version per module.

Do not take the latest OpenTelemetry SDK version and arbitrarily pair it with an older bridge. A bridge is compiled and tested against a specific API/SDK range; major/minor changes can alter method signatures or behavior.

## 7. Compatibility Matrix to Check

There is no single version number that applies to every application. The baseline must be the project's actual dependency set:

| Layer | What needs to stay aligned |
| --- | --- |
| Spring Boot | Boot release line and managed BOM |
| Micrometer | Observation, Tracing API, and bridge must form a compatible combination |
| Brave | Brave core and Zipkin reporter must be compatible with the Brave bridge |
| OpenTelemetry | OTel API, SDK, and exporter must be compatible with the OTel bridge |
| Java | Bytecode/runtime target must be supported by all dependencies |
| Framework integration | Spring Cloud, messaging, HTTP client, and instrumentation modules must support the same framework line |

### Transition Milestone from Sleuth to Micrometer Tracing

Spring Cloud Sleuth belongs to the Spring Boot 2.x generation. With Spring Boot 3.x, tracing is integrated via Micrometer Tracing and Observation; old Sleuth dependencies should not be carried directly into Boot 3.

When upgrading a major Boot version:

1. Check the migration guide for Spring Boot and the Spring Cloud release train.
2. Remove incompatible Sleuth starters/modules.
3. Choose one Micrometer tracing bridge.
4. Add the corresponding exporter/reporter.
5. Migrate code using old Sleuth APIs to the Micrometer Observation/Tracing API or appropriate replacements.
6. Verify propagation headers and trace continuity across services.

With newer Spring Boot major versions, let that line's BOM determine the Micrometer major version. Do not assume every Boot major release uses the same Micrometer Tracing version.

## 8. Inspecting the Dependency Graph for Conflicts

Declarations in the build file only show direct dependencies. Other libraries can pull a different Brave or OpenTelemetry version onto the runtime classpath.

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer-tracing --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer-observation --configuration runtimeClasspath
./gradlew dependencyInsight --dependency brave --configuration runtimeClasspath
./gradlew dependencyInsight --dependency opentelemetry --configuration runtimeClasspath
~~~

With Maven:

~~~bash
./mvnw dependency:tree -Dincludes=io.micrometer,io.zipkin.brave,io.zipkin.reporter2,io.opentelemetry
~~~

Verify that:

- Only the intended bridge implementation is present.
- Micrometer Observation and Tracing versions do not drift outside the BOM.
- The Brave bridge does not pull multiple versions of Brave core or reporter.
- The OTel bridge, API, SDK, and exporter have compatible versions.
- No legacy Sleuth artifacts remain in a Boot 3 application.
- No dependency exclusion removes a required exporter or SDK.

Errors such as ClassNotFoundException, NoClassDefFoundError, NoSuchMethodError, ClassCastException, or NoUniqueBeanDefinitionException often indicate an inconsistent classpath or auto-configuration.

## 9. Using Observation to Keep Code Bridge-Independent

In most business instrumentation, use Micrometer Observation rather than calling Brave or OpenTelemetry APIs directly. When switching bridges, code that creates Observations can stay unchanged.

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final ObservationRegistry observationRegistry;

    public CheckoutService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        return Observation.createNotStarted(
                "business.checkout",
                observationRegistry
            )
            .lowCardinalityKeyValue("channel", command.channel())
            .observe(() -> performCheckout(command));
    }

    private CheckoutResult performCheckout(CheckoutCommand command) {
        // Business processing.
        return new CheckoutResult();
    }
}
~~~

Observation can be processed simultaneously by a metrics handler and a tracing handler. The metrics handler creates meters; the tracing bridge creates corresponding spans. There is no need to create separate Counters/Timers if the Observation convention already produces the required measurements.

Only use the Tracer API directly when a specialized tracing operation is needed that Observation cannot express well, such as manually creating a span around an integration block or managing specific baggage.

## 10. Using the Tracer API When Manual Spans Are Needed

Micrometer Tracing provides the Tracer and Span abstractions. Example:

~~~java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

public class PartnerClient {

    private final Tracer tracer;

    public PartnerClient(Tracer tracer) {
        this.tracer = tracer;
    }

    public PartnerResult callPartner() {
        Span span = tracer.nextSpan()
            .name("partner.call")
            .start();

        try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
            return invokeRemoteService();
        } catch (RuntimeException error) {
            span.error(error);
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

Span represents an operation in a trace. withSpan() makes the span the current span within the scope; when SpanInScope closes, the previous current span is restored. span.end() finishes the span. Similar to Observation/Scope, these two operations have separate lifecycles.

Do not keep SpanInScope open across an asynchronous wait on a thread pool. For async work, propagate context via a framework-supported mechanism and open the scope on the callback-executing thread when needed.

## 11. Propagation Between Services

Traces are only useful across services if context is propagated across process boundaries. Common formats:

| Format | Common headers | Notes |
| --- | --- | --- |
| W3C Trace Context | traceparent, tracestate | Widely used standard in OpenTelemetry and modern ecosystems |
| B3 | b3 or X-B3-* headers | Common in the Zipkin/Brave ecosystem |
| Baggage | baggage | Propagates permitted context attributes across service boundaries |

Brave and OpenTelemetry can support multiple propagation formats depending on configuration. Do not assume a bridge automatically chooses a format compatible with every service. Configure a format that all services in the system understand.

When a service receives traceparent or B3, it should continue the existing trace instead of unintentionally starting a new root trace. Check the trace ID on both sides of a call to confirm propagation works.

Do not put sensitive data into baggage. Baggage can be transmitted across multiple services and may appear in logs or telemetry depending on configuration. Only propagate key-values with a clear purpose, small size, and appropriate security policy.

## 12. Sampling and Tracing Cost

Sampling determines which traces are recorded and exported. If sampling probability is too low, traces for test requests may not appear even when instrumentation works. If all traffic is always sampled under high load, CPU, network, storage, and backend costs can increase substantially.

Spring Boot configuration example:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
~~~

A value of 0.10 is only an example corresponding to roughly 10% sampling for probability-based configuration. Properties and semantics can depend on the Boot version and sampler implementation.

When investigating:

- Confirm sampling probability is not 0.
- Check whether another configuration overrides the sampler.
- Check that the backend receives spans and does not drop them per policy.
- For distributed traces, understand parent-based sampling so child services follow the parent trace's decision.
- Do not raise sampling across all of production just to inspect a single request if a test environment or controlled sampling mechanism can be used.

Sampling affects trace export, not disabling metrics instrumentation. Metrics can still be recorded even when the corresponding trace is not sampled.

## 13. Exporter and Backend Must Match the Bridge

| Bridge | Reporter/exporter | Example endpoint | Backend/receiver |
| --- | --- | --- | --- |
| Brave | Zipkin Reporter | http://zipkin:9411/api/v2/spans | Zipkin or Zipkin-compatible receiver |
| OpenTelemetry | OTLP exporter | http://otel-collector:4318/v1/traces | OpenTelemetry Collector |

These are common example endpoints, not mandatory URLs. Deployment environments may use HTTPS, authentication, gateways, or different ports.

With OpenTelemetry, the Collector can receive OTLP and export to multiple backends. With Brave/Zipkin, the reporter normally sends spans in Zipkin format. If the backend only accepts OTLP, a matching exporter or a converting Collector is needed; you cannot simply change the Zipkin reporter URL to an OTLP endpoint.

Verify the entire path:

1. Spans are created and ended in the application.
2. The reporter/exporter is initialized.
3. Export requests reach the right receiver.
4. The receiver accepts the payload and authentication.
5. The pipeline forwards spans to the backend.
6. The backend can query traces by service name or trace ID.

## 14. Verifying Auto-Configuration and Beans

With Spring Boot, the bridge and exporter typically trigger auto-configuration based on classpath and properties. When the Tracer bean is missing or multiple candidates exist:

- Enable the condition evaluation report via debug.
- Check whether the bridge artifact is on the runtime classpath.
- Check whether both Brave and OTel bridges are present simultaneously.
- Check the corresponding exporter/reporter dependency.
- Check whether a custom bean causes default auto-configuration to back off.
- Check for dependency exclusions or version conflicts.

You can verify key beans in an integration test:

~~~java
@SpringBootTest
class TracingConfigurationTest {

    @Autowired
    ApplicationContext context;

    @Test
    void hasOneTracerImplementation() {
        assertThat(context.getBeansOfType(Tracer.class))
            .hasSize(1);
    }
}
~~~

This test uses the Micrometer Tracer abstraction. In a real project, import JUnit, Spring Boot Test, and AssertJ, and configure the appropriate bridge in the test runtime.

## 15. Testing Propagation and End-to-End Export

A unit test that successfully creates a Span does not prove traces travel across the network. Integration tests are needed:

1. Start the application with the right bridge and exporter.
2. Call an endpoint that creates an Observation.
3. Send requests across service boundaries if testing propagation.
4. Record the trace ID at the origin service and receiving service.
5. Confirm the trace ID is preserved across the same distributed trace.
6. Verify the backend/collector receives spans and parent-child relationships.
7. Verify sampling and service/resource attributes.

With W3C propagation, verify the traceparent header is injected and extracted. With B3, verify the appropriate B3 headers are sent and read. Avoid checking only application logs because logs can contain a trace ID even when the exporter fails to send spans.

If using an asynchronous exporter, wait using an appropriate test/flush/shutdown mechanism so the test does not finish before the batch is sent. Do not rely on arbitrary sleeps as sole proof.

## 16. Common Compatibility Issues

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| NoSuchMethodError | Micrometer/Brave/OTel modules have mismatched versions | Dependency insight/tree and BOM |
| NoClassDefFoundError | Missing SDK, bridge, or exporter at runtime | Runtime classpath and dependency scope |
| NoUniqueBeanDefinitionException for Tracer | Multiple tracer implementations or duplicate custom beans | Choose only one default bridge |
| Missing Tracer bean | Missing bridge or auto-configuration did not match | Conditions report and classpath |
| Traces in logs but no spans in backend | Exporter unconfigured or export requests failing | Exporter logs, endpoint, and receiver |
| Each service creates a new trace ID | Propagation headers not injected/extracted | W3C/B3 config and HTTP instrumentation |
| Traces appear inconsistently | Sampling or backend filtering | Probability, parent sampling, and receiver policy |
| Spans lost during async work | Context not propagated or Observation/Span ended at the wrong time | Async instrumentation and terminal lifecycle |
| Duplicate spans | Overlapping instrumentation or manual spans duplicating auto-instrumentation | Inspect Observations, client instrumentation, and custom spans |

## 17. Bridge Selection and Version Management Checklist

- [ ] Selected one primary tracer implementation: Brave or OpenTelemetry.
- [ ] Added the corresponding Micrometer tracing bridge.
- [ ] Added a reporter/exporter matching the backend.
- [ ] Let the Spring Boot BOM or dependency management control versions where possible.
- [ ] Micrometer Observation, Tracing API, and bridge form a compatible combination.
- [ ] Brave core/reporter or OTel API/SDK/exporter are aligned.
- [ ] No legacy Sleuth artifacts remain in a Spring Boot 3 application.
- [ ] Inspected the runtime dependency graph.
- [ ] Auto-configuration creates exactly one Tracer bean.
- [ ] Propagation format is compatible across services.
- [ ] Sampling probability matches requirements and load.
- [ ] Exporter successfully delivers spans to the receiver.
- [ ] Integration tests confirm trace IDs and spans reach the backend.

Micrometer Tracing gives applications a unified API; the bridge selects the tracer implementation and the exporter/reporter delivers spans to the backend. Choose Brave when compatibility with the Brave/Zipkin ecosystem is needed, or OpenTelemetry when standardizing on OTel/OTLP. Let the BOM manage related versions, use only one default bridge, verify propagation across services, and test the entire export path. Organizing tracing this way lets you switch backends or tracer implementations without tightly coupling business logic to a specific tracing library.
