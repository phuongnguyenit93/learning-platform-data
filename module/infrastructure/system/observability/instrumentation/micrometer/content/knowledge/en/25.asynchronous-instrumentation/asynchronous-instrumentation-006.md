# Choosing Reactor's Micrometer Support Based on Your Version

Project Reactor includes metrics integration for Flux, Mono, and Scheduler. The integration changed starting with Reactor 3.5.0: legacy APIs inside reactor-core were deprecated, and a separate module reactor-core-micrometer introduced new APIs based on tap, an explicitly passed registry, and Micrometer Observation.

Therefore, before adding dependencies or copying examples, determine the actual reactor-core version your application runs at runtime. Choosing the wrong API can cause compilation failures, continued use of deprecated APIs, or two instrumentation layers measuring the same pipeline simultaneously.

## 1. Determine the Reactor version first

The version declared directly in pom.xml or build.gradle is not necessarily the final version on the runtime classpath. Spring Boot, the Reactor BOM, or another dependency can manage and override the version.

Inspect the resolved dependencies:

~~~bash
mvn dependency:tree -Dincludes=io.projectreactor:reactor-core,io.projectreactor:reactor-core-micrometer,io.micrometer
~~~

With Gradle:

~~~bash
./gradlew dependencyInsight --dependency reactor-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency reactor-core-micrometer --configuration runtimeClasspath
~~~

On Windows PowerShell, use .\gradlew instead of ./gradlew if needed. Check runtimeClasspath because the compile classpath may differ from the packaging or runtime configuration.

Do not look only at the Spring Boot version and guess the Reactor version. Read the dependency resolution output to know the exact reactor-core and reactor-core-micrometer versions included in the application.

## 2. Version-based API selection table

| Reactor Core version | Integration approach | Main APIs | Recommendation |
| --- | --- | --- | --- |
| 3.4.x and older | Legacy integration inside reactor-core. | Flux.metrics(), Mono.metrics(), Schedulers.enableMetrics(), Metrics.MicrometerConfiguration. | Use to maintain legacy applications; Micrometer must be on the classpath. |
| 3.5.0 | The reactor-core-micrometer module is introduced. | tap(Micrometer.metrics(registry)), tap(Micrometer.observation(observationRegistry)), Micrometer.timedScheduler(...). | Choose the new module for new instrumentation; legacy APIs are deprecated. |
| 3.6.x and later | Continue using the reactor-core-micrometer module. | Micrometer.metrics, Micrometer.observation, and Micrometer.timedScheduler. | Do not design new code around legacy APIs; check Javadoc for your exact version. |
| Current Reactor releases | The new module remains the recommended integration path in the docs. | APIs in reactor-core-micrometer corresponding to the release train. | Use the BOM and verify actual APIs when upgrading. |

The reactor-core-micrometer module was introduced with the 2022.0 release train and Reactor 3.5.0. From that point onward, Flux.metrics(), Mono.metrics(), Schedulers.enableMetrics(), and reactor.util.Metrics were deprecated in favor of the new APIs.

Some Javadocs still list the legacy APIs in newer versions even while noting planned removal as early as 3.6.0. Therefore, do not claim those methods are guaranteed to be removed in every 3.6+ release. Check the Javadoc and compile against the exact version your application uses; even if still present, deprecated APIs are not the choice for new code.

## 3. Reactor 3.4.x: legacy integration in reactor-core

In versions prior to 3.5.0, Reactor provides metrics operators directly on Flux and Mono. Example:

~~~java
import reactor.core.publisher.Flux;

public class LegacyReactorMetrics {

    public void run() {
        Flux.range(1, 10)
                .name("legacy.range")
                .metrics()
                .blockLast();
    }
}
~~~

The name operator names the sequence; metrics enables collecting measurements at that position. If name is not set, Reactor uses the default prefix reactor.

The legacy integration relies on the Micrometer facade being present on the classpath. If Micrometer is missing, the metrics operator may behave as a no-op: the pipeline still runs, but no metrics are recorded. Thus, merely seeing .metrics() in code does not prove data is being exported.

In legacy versions, the registry is configured via Reactor's global registry:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import reactor.util.Metrics;

public class LegacyRegistryConfiguration {

    public void configure(MeterRegistry registry) {
        Metrics.MicrometerConfiguration.useRegistry(registry);
    }
}
~~~

This approach uses global static configuration. It makes controlling registries per pipeline or per application less explicit, especially in tests and applications with multiple registries.

### Scheduler metrics in legacy versions

In Reactor 3.4.x, scheduler metrics are enabled with:

~~~java
import reactor.core.scheduler.Schedulers;

public class LegacySchedulerMetrics {

    public void enable() {
        Schedulers.enableMetrics();
    }
}
~~~

This method should be called before the Schedulers to be measured are created. The legacy mechanism applies a decorator to the ExecutorService instances backing many Schedulers. It has global scope and can publish data from schedulers you did not intend to monitor.

If the application is on Reactor 3.4.x, use the API supported by that version's documentation. When planning an upgrade to 3.5+, migrate gradually to reactor-core-micrometer instead of carrying global registry configuration forward into newer versions.

## 4. Reactor 3.5.0+: add the reactor-core-micrometer module

Starting with Reactor 3.5.0, Micrometer support is split into a separate artifact:

~~~xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-core-micrometer</artifactId>
</dependency>
~~~

This module provides the Micrometer entry point and requires passing a registry explicitly. It does not rely on a hidden global MeterRegistry configured inside Reactor.

With Maven, you can use the Reactor BOM to manage compatible artifacts:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.projectreactor</groupId>
            <artifactId>reactor-bom</artifactId>
            <version>${reactor.bom.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-core</artifactId>
    </dependency>
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-core-micrometer</artifactId>
    </dependency>
</dependencies>
~~~

Declare the reactor.bom.version property in pom.xml or replace the placeholder with your chosen GA release train. In the Gradle example, declare reactorBomVersion in gradle.properties or replace it with a specific version. Do not use snapshots or milestones in production unless intentional.

With Gradle:

~~~kotlin
dependencies {
    implementation(platform("io.projectreactor:reactor-bom:$reactorBomVersion"))
    implementation("io.projectreactor:reactor-core")
    implementation("io.projectreactor:reactor-core-micrometer")
}
~~~

Replace reactorBomVersion with a release train compatible with your project's Reactor version. A BOM manages a group of artifacts that may have different version numbers; do not assume reactor-core-micrometer always has the exact same version number as reactor-core.

If the application already uses Spring Boot dependency management, check whether the existing BOM manages the reactor-core-micrometer artifact. Do not blindly add a second BOM because it may override the Reactor version selected by Spring Boot. You can rely on existing dependency management if it covers the artifact; otherwise, choose a compatible version intentionally and verify via the dependency tree.

## 5. Instrumenting Publishers with Micrometer.metrics

The Micrometer.metrics API uses tap to attach a SignalListener to a reactive sequence:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import reactor.core.observability.micrometer.Micrometer;
import reactor.core.publisher.Flux;

public class ReactorPublisherMetrics {

    private final MeterRegistry registry;

    public ReactorPublisherMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Flux<Integer> numbers() {
        return Flux.range(1, 100)
                .name("orders.processing")
                .tag("source", "api")
                .tap(Micrometer.metrics(registry));
    }
}
~~~

The name and tag are placed before tap so the listener can read the sequence metadata. If name is omitted, the module uses the default prefix reactor. For metrics systems requiring a consistent tag schema, set clear names and keep the same tag set for all series sharing a name.

MeterRegistry is passed directly into Micrometer.metrics. This makes it explicit which registry receives the metrics, which is convenient for applications with multiple backends and for testing with SimpleMeterRegistry.

The metrics produced by the listener describe sequence lifecycle and signals, such as duration from subscription to termination/cancellation, latency between onNext emissions, and request counts. Specific meter names and types depend on the module version; consult the meter list for your exact version rather than hard-coding dashboards from another release's documentation.

### Placing tap at the right scope to measure

tap observes signals passing through its position in the pipeline. Therefore, where you place tap determines which segment of the sequence the listener observes.

~~~java
Flux<Order> flow = orderSource()
        .name("orders.enrichment")
        .tag("stage", "enrichment")
        .tap(Micrometer.metrics(registry))
        .map(this::enrich)
        .flatMap(this::persist);
~~~

In the example, instrumentation is attached at a specific point in the chain. If the goal is to measure the entire enrichment and persistence process, place tap at a position encompassing that exact scope according to Reactor signal flow. You can use multiple sequence names for different stages, but keep meter counts and the meaning of each scope under control.

## 6. Choosing Micrometer.metrics vs. Micrometer.observation

The new module offers two common ways to attach instrumentation:

| API | Input | Goal | Characteristics |
| --- | --- | --- | --- |
| Micrometer.metrics(registry) | MeterRegistry | Collect Reactor publisher-specific metrics. | Provides meters on signals and sequence lifecycle. |
| Micrometer.observation(observationRegistry) | ObservationRegistry | Observe the lifecycle of a reactive chain using the Micrometer Observation model. | Can produce metrics, tracing spans, or other handler outputs depending on configuration. |

Example using Observation:

~~~java
import io.micrometer.observation.ObservationRegistry;
import reactor.core.observability.micrometer.Micrometer;
import reactor.core.publisher.Mono;

public class ReactorObservation {

    private final ObservationRegistry observationRegistry;

    public ReactorObservation(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public Mono<String> loadOrder() {
        return Mono.fromSupplier(() -> "order-123")
                .name("orders.load")
                .tap(Micrometer.observation(observationRegistry));
    }
}
~~~

ObservationRegistry is the registry for Micrometer Observation, not MeterRegistry. Do not pass a MeterRegistry to the observation method or vice versa.

Observation fits when the application wants a single observation point for metrics, tracing, and related handlers. Whether it creates timers, spans, or other outputs depends on registered ObservationHandlers and runtime configuration. Simply adding tap observation does not automatically guarantee tracing or metrics backends are configured.

Micrometer.metrics and Micrometer.observation do not produce the same set of meters. The metrics tap provides detailed signal-level visibility; Observation focuses on the lifecycle of the overall observed operation. Choose based on your operational question and avoid attaching both to the same scope just to get more metrics.

## 7. Monitoring Schedulers with Micrometer.timedScheduler

A Scheduler is a key component in a Reactor application because it determines where asynchronous work is scheduled and executed. The new module provides Micrometer.timedScheduler to wrap a specific Scheduler:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import reactor.core.observability.micrometer.Micrometer;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

public class SchedulerInstrumentation {

    public Scheduler create(MeterRegistry registry) {
        Scheduler original = Schedulers.newParallel("orders-worker", 4);

        return Micrometer.timedScheduler(
                original,
                registry,
                "orders.worker",
                Tags.of("role", "order-processing"));
    }
}
~~~

The first argument is the Scheduler to wrap; the second is the MeterRegistry; the third is the prefix for the meters; the last is optional extra tags.

Only tasks submitted through the Scheduler wrapper returned by timedScheduler are measured. If code continues submitting directly to the original Scheduler, those tasks bypass the wrapper and will not be counted by this instrumentation.

This is a deliberate design choice: the application selects which Scheduler to monitor and which registry receives the data. It avoids enabling metrics globally for every executor as the legacy approach did.

Keep a reference to the Scheduler wrapper and manage its disposal according to the application lifecycle. If wrappers share a single underlying Scheduler, agree on which component owns and closes the Scheduler so resources are not disposed while still in use elsewhere.

## 8. Replacing Schedulers.enableMetrics with timedScheduler

In legacy code, an application might call:

~~~java
Schedulers.enableMetrics();
~~~

This method has been deprecated since Reactor 3.5.0. The replacement is to wrap individual Schedulers with Micrometer.timedScheduler and pass a MeterRegistry and prefix.

Do not replace it with a wrapper while still calling Schedulers.enableMetrics elsewhere for the same purpose. Doing so can create two instrumentation mechanisms, obscure meter sources, and increase time series counts or produce duplicate recordings.

If you need to monitor multiple Schedulers, create a wrapper for each Scheduler with a distinct prefix and tags:

~~~java
Scheduler ioScheduler = Micrometer.timedScheduler(
        Schedulers.newBoundedElastic(8, 1000, "io"),
        registry,
        "application.io",
        Tags.of("workload", "blocking-io"));

Scheduler cpuScheduler = Micrometer.timedScheduler(
        Schedulers.newParallel("cpu", 4),
        registry,
        "application.cpu",
        Tags.of("workload", "cpu"));
~~~

Prefixes and tags should reflect stable roles. Do not construct prefixes from request IDs, tenant IDs, or usernames.

## 9. Sequence names and tags must be stable

Reactor can extract metadata from name and tag operators upstream of tap. Example:

~~~java
source()
        .name("payment.authorize")
        .tag("provider", "primary")
        .tag("operation", "authorize")
        .tap(Micrometer.metrics(registry));
~~~

Use names that represent an operation or pipeline, such as:

- orders.load
- orders.enrichment
- payment.authorize
- inventory.reserve
- events.consume

Suitable tags usually have a finite set of values:

- provider: primary, backup.
- operation: authorize, capture, refund.
- source: api, scheduler, message.
- result: success, error, cancelled.

Do not put full URLs, order IDs, user IDs, request IDs, or exception contents into tags. Those values create high cardinality and increase storage costs in the metrics backend.

Some backends require all series with the same metric name to share a consistent set of labels. If pipelines share a name but one branch adds different tags from another branch, data can be hard to aggregate or be rejected by the backend. Standardize tag schemas per operation.

## 10. Distinguishing metrics and Observation in Spring architecture

In a Spring Boot application, MeterRegistry is usually configured alongside Micrometer registry exporters. ObservationRegistry may be configured by Spring Boot Actuator and Observation auto-configuration when the corresponding dependencies are present.

Inspect the actual beans rather than manually creating a global registry:

- Use the injected MeterRegistry for Micrometer.metrics.
- Use the injected ObservationRegistry for Micrometer.observation.
- Keep naming and tag configurations consistent across reactive pipelines.
- Check ObservationHandlers if you want Observation to produce timers or tracing spans.
- Check exporters and endpoints to verify meters are actually exported.

Do not manually call Metrics.MicrometerConfiguration.useRegistry in new code. That API belongs to the legacy integration and does not configure the registry for reactor-core-micrometer.

## 11. Managing the Micrometer version paired with Reactor

reactor-core-micrometer depends on Micrometer. Let your project's dependency management select compatible versions across Reactor, Micrometer Core, and Micrometer Observation.

Guidelines:

1. Use a Reactor BOM matching the release train of reactor-core.
2. Do not guess the reactor-core-micrometer version from the reactor-core version.
3. Do not upgrade Micrometer independently to another major/minor version without checking compatibility with Reactor and Spring Boot.
4. Inspect the dependency tree to detect multiple versions of Micrometer or Reactor appearing together.
5. If using Spring Boot, prefer the version set managed by Boot unless you have a clear reason to override.

When encountering NoSuchMethodError or NoClassDefFoundError in Micrometer/Reactor instrumentation, check runtime dependency resolution first. The error can occur when compiling against one version's API while loading another version at runtime.

## 12. Testing publisher instrumentation

You can use SimpleMeterRegistry to verify tap creates meters after the sequence is subscribed and terminates:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import reactor.core.observability.micrometer.Micrometer;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReactorMetricsTest {

    @Test
    void recordsPublisherMetrics() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Flux<Integer> measured = Flux.range(1, 3)
                .name("numbers")
                .tap(Micrometer.metrics(registry));

        StepVerifier.create(measured)
                .expectNext(1, 2, 3)
                .verifyComplete();

        assertThat(registry.find("numbers.flow.duration").summary())
                .isNotNull();
    }
}
~~~

The test requires the reactor-test dependency in test scope. If meter names or types change across module versions, check the actual registered meters and update assertions per the Javadoc of that exact version. The goal of the test is to verify the pipeline is subscribed and instrumentation records data, not to lock the test onto the entire internal meter list.

You can use StepVerifier to test completion, error, and cancellation alike. These terminations may be distinguished by a status tag in Reactor's metric set. Do not test only the normal completion flow if your application sees frequent cancellations or retries.

## 13. Testing Scheduler instrumentation

For a Scheduler wrapper, verify that tasks submitted through the wrapper produce meters while tasks submitted directly to the original Scheduler are not measured by the wrapper. You can use a small test-dedicated Scheduler and ensure it is disposed after the test ends.

When testing, avoid mutating or disposing global common Schedulers. Use a dedicated Scheduler so tests do not interfere with other tests.

Cases to check:

- Tasks submitted via the wrapper are recorded.
- Completed tasks and failed tasks receive appropriate states.
- Prefixes and tags are applied correctly.
- The Scheduler is disposed when the test ends.
- No two wrappers unintentionally measure the same execution path.

## 14. Migration steps from legacy APIs to the new APIs

When upgrading from Reactor 3.4.x to 3.5.0 or higher, follow this sequence:

1. Check the actual reactor-core version at runtime.
2. Select a compatible reactor-core-micrometer version via the Reactor BOM.
3. Add the new module dependency.
4. Replace Flux.metrics or Mono.metrics with tap(Micrometer.metrics(registry)).
5. Replace Schedulers.enableMetrics with Micrometer.timedScheduler for the Schedulers you want to measure.
6. If tracing/Observation is needed, configure ObservationRegistry and use Micrometer.observation.
7. Standardize name and tag before tap.
8. Remove legacy global registry configuration once no legacy APIs remain in use.
9. Check the dependency tree and compile.
10. Compare meter names, tags, and dashboards before and after migration; metric names may change, requiring updates to PromQL and alerts.

Do not enable both legacy and new APIs simultaneously on the same pipeline just to keep old dashboards working. The two APIs can publish different meter sets and names; plan a dashboard migration rather than double-counting the same pipeline.

## 15. Common pitfalls

| Error | Cause | Resolution |
| --- | --- | --- |
| Micrometer class not found | reactor-core-micrometer has not been added or wrong version chosen. | Check dependency tree and add a compatible artifact. |
| .metrics() compiles but no metrics appear | Micrometer is missing from classpath in legacy integration or pipeline was never subscribed. | Check classpath, subscription, and registry. |
| New APIs not found | reactor-core is older than 3.5.0 or the new module is missing. | Upgrade per plan or use legacy APIs matching the version. |
| Meters written to the wrong registry | Legacy code uses global registry or new API receives the wrong registry. | Inject and explicitly pass MeterRegistry/ObservationRegistry. |
| Scheduler has no metrics | Tasks are still submitted to the original Scheduler instead of the wrapper. | Submit via the Scheduler returned by timedScheduler. |
| Duplicate metrics | Both legacy and new instrumentation are enabled for the same pipeline. | Keep only one mechanism per measurement scope. |
| Dashboard metric names changed after migration | The new module standardizes names and tags differently from legacy APIs. | Inspect exposition and update queries and alerts. |
| Build succeeds but runtime linkage fails | Compile and runtime Reactor/Micrometer versions are incompatible. | Use a BOM and inspect dependencyInsight/dependency:tree. |
| Cardinality grows rapidly | Dynamic tags or request-scoped names are used. | Use operation names and finite tag values. |
| Observation produces no traces/spans | ObservationHandler or tracing bridge is not configured. | Inspect ObservationRegistry and corresponding handlers. |

## 16. Checklist for choosing Reactor support

- [ ] Determined the actual runtime reactor-core version.
- [ ] If using Reactor 3.4.x or older, understood legacy API limitations and the classpath requirement for Micrometer.
- [ ] If using Reactor 3.5.0 or later, added a compatible reactor-core-micrometer.
- [ ] Used the Reactor BOM or explicit dependency management to pick versions.
- [ ] Did not assume the reactor-core-micrometer version equals the reactor-core version.
- [ ] Used Micrometer.metrics with MeterRegistry for publisher metrics.
- [ ] Used Micrometer.observation with ObservationRegistry when Observation/tracing is needed.
- [ ] Used Micrometer.timedScheduler for Schedulers that need measurement.
- [ ] Submitted tracked tasks through the Scheduler wrapper.
- [ ] Placed name and tag before tap with a stable schema and low cardinality.
- [ ] Did not enable legacy and new APIs together for the same measurement scope.
- [ ] Verified the runtime dependency tree and compilation.
- [ ] Tested completion, error, cancellation, and Scheduler lifecycle.
- [ ] Updated dashboards/alerts if meter names or tags changed.

Choosing Reactor's Micrometer support starts from the resolved reactor-core version. On older Reactor releases, understand and maintain the legacy APIs where needed; from Reactor 3.5.0 onward, prefer reactor-core-micrometer with an explicitly passed registry. Choosing appropriately between metrics, Observation, and scheduler instrumentation ensures data accurately reflects reactive pipelines without relying on hidden global configuration.

## References

- [Reactor Reference Guide - Exposing Reactor metrics](https://projectreactor.io/docs/core/release/reference/metrics.html)
- [Reactor Migration Guide - 3.4.x to 3.5.0](https://github.com/reactor/reactor-core/wiki/Migration-Guides)
- [Reactor Reference Guide - BOM and versioning](https://projectreactor.io/docs/core/release/reference/gettingStarted.html)
- [Reactor API - Metrics deprecated in favor of reactor-core-micrometer](https://projectreactor.io/docs/core/release/api/reactor/util/Metrics.html)
