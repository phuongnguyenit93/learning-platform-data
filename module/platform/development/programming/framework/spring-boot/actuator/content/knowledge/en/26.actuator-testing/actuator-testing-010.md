# Testing Observations and spans with Micrometer test utilities

An operation having a timer does not prove it created a span. A span appearing in a test tracer also does not prove HTTP headers propagated properly or a collector received the trace. When testing observability of a Spring Boot Actuator application, choose tools matching the exact behavioral layer you want to verify.

Micrometer provides `TestObservationRegistry` for testing Observations and `SimpleTracer` with assertion helpers for testing tracing logic in memory. Spring Boot provides test observability configuration, yet behavior differs among unit tests, sliced tests, and full application tests. This lesson uses Spring Boot 3.5 as its baseline for Spring Boot configuration notes; Micrometer dependencies must follow your project's compatible version set.

## 1. Four distinct test layers

```text
Instrumented business code
          |
          v
Observation and scope lifecycle
          |
          v
ObservationHandler / tracing bridge
          |
          v
Tracer, SDK, sampling, propagation
          |
          v
Exporter -> collector -> backend
```

| Question | Appropriate tool | What does it not yet prove? |
|---|---|---|
| Are observation name, key-values, and lifecycle right? | `TestObservationRegistry`. | That a real SDK created or exported spans. |
| Did the handler create spans with right name, tags, and errors? | `SimpleTracer` and tracing assertions. | Full behavior of real Brave/OpenTelemetry. |
| Do bridge/SDK create spans and parent-child properly? | Real bridge with a compatible in-memory span collector. | Networking, collector, and final storage work. |
| Do trace headers propagate over HTTP or messaging? | Integration test over real transport or mock server inspecting requests. | Backend stored all data. |
| Did traces reach the backend? | Pipeline testing in a prepared environment. | Every business instrumentation branch is right. |

Pick the lowest layer sufficient to verify the contract. You do not need to boot a tracing backend just to verify the observation name of a synchronous method.

## 2. Dependencies must belong to a compatible set

Commonly used test modules:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-observation-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-test</artifactId>
    <scope>test</scope>
</dependency>
```

Examples assume the Spring Boot BOM or matching dependency management manages versions. Test modules must match the running Observation API, Tracing API, and bridge. Do not pull an arbitrary newer test version just to use an assertion method seen in docs for another line.

Micrometer provides dedicated modules for Observation tests and unit/integration Tracing tests. `SimpleTracer` is a unit-test implementation, not a production tracer. [Micrometer Observation Testing](https://docs.micrometer.io/micrometer/reference/observation/testing.html), [Micrometer Tracing Testing](https://docs.micrometer.io/tracing/reference/testing.html).

Real applications may use Actuator, a Brave or OpenTelemetry bridge, and matching exporters. Those production dependencies are chosen by architecture; these two test dependencies do not build the trace export pipeline on their own.

## 3. Instrumented code under test

Example business class receiving `ObservationRegistry`:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class OrderChecks {

    private final ObservationRegistry observationRegistry;

    public OrderChecks(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void validate(Runnable work) {
        Observation.createNotStarted("orders.validate", observationRegistry)
                .contextualName("validate order")
                .lowCardinalityKeyValue("operation", "validate")
                .observe(work);
    }
}
```

Instrumentation contract in this example:

- Observation has a stable name `orders.validate`.
- Contextual name describes the concrete work with a bounded set of values.
- Key-value `operation=validate` has low cardinality.
- Measurement scope wraps synchronous `work.run()`.
- Observation stops even when the operation throws an exception.
- Caller's scope is restored after the operation finishes.

`observe(...)` manages lifecycle and scope for the wrapped operation. However, if `work` merely schedules asynchronous work and returns, this scope closes before downstream work runs. Synchronous tests must not be used to claim an entire async pipeline was measured.

## 4. Unit-testing Observations with TestObservationRegistry

```java
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;

import static io.micrometer.observation.tck.TestObservationRegistryAssert.assertThat;

class OrderChecksObservationTest {

    @Test
    void recordsObservationAndClosesScope() {
        TestObservationRegistry registry = TestObservationRegistry.create();
        OrderChecks checks = new OrderChecks(registry);

        checks.validate(() -> {
            // Synchronous work to be observed.
        });

        assertThat(registry)
                .doesNotHaveAnyRemainingCurrentObservation()
                .hasObservationWithNameEqualTo("orders.validate")
                .that()
                .hasLowCardinalityKeyValue("operation", "validate")
                .hasBeenStarted()
                .hasBeenStopped();
    }
}
```

This pattern checks what instrumentation must uphold rather than asserting an exact duration tied to CI machine speed. `TestObservationRegistry` also supports validators catching invalid lifecycle sequences, such as calling stop before start or signaling errors after stop. [Micrometer: Observation Test Registry](https://docs.micrometer.io/micrometer/reference/observation/testing.html).

Do not replace the registry with a Mockito mock and merely verify `start()` was called if the goal is testing real Observation lifecycle. Mocks miss scope, handler, and validation behaviors provided by the dedicated test utility.

### Testing the exception branch

Another test must confirm business errors still propagate while the observation still stops:

```java
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;

import static io.micrometer.observation.tck.TestObservationRegistryAssert.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class OrderChecksFailureObservationTest {

    @Test
    void stopsObservationWhenWorkFails() {
        TestObservationRegistry registry = TestObservationRegistry.create();
        OrderChecks checks = new OrderChecks(registry);
        IllegalStateException failure =
                new IllegalStateException("validation failed");

        assertThatThrownBy(() -> checks.validate(() -> {
            throw failure;
        })).isSameAs(failure);

        assertThat(registry)
                .doesNotHaveAnyRemainingCurrentObservation()
                .hasObservationWithNameEqualTo("orders.validate")
                .that()
                .hasBeenStarted()
                .hasBeenStopped();
    }
}
```

This test checks exception propagation and lifecycle stopping. It does not yet assert how errors turn into spans; that belongs to the handler/tracing test next.

Checking current observation here applies to the running test thread's scope. Do not assume this assertion scans and proves zero context leaks across every application thread.

## 5. Testing span creation from Observations with SimpleTracer

An Observation does not automatically equal a span. A suitable tracing observation handler is required to create, scope, and finish spans.

The example below wires a standard registry with the tracing handler and test tracer:

```java
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.tracing.handler.DefaultTracingObservationHandler;
import io.micrometer.tracing.test.simple.SimpleTracer;
import io.micrometer.tracing.test.simple.TracerAssert;
import org.junit.jupiter.api.Test;

class OrderChecksTracingTest {

    @Test
    void mapsObservationToSpan() {
        ObservationRegistry registry = ObservationRegistry.create();
        SimpleTracer tracer = new SimpleTracer();

        registry.observationConfig().observationHandler(
                new DefaultTracingObservationHandler(tracer));

        new OrderChecks(registry).validate(() -> {
            // Synchronous work inside tracing scope.
        });

        TracerAssert.assertThat(tracer)
                .onlySpan()
                .hasNameEqualTo("validate order")
                .hasTag("operation", "validate");

        org.assertj.core.api.Assertions.assertThat(tracer.currentSpan())
                .isNull();
    }

    @Test
    void recordsFailureOnSpan() {
        ObservationRegistry registry = ObservationRegistry.create();
        SimpleTracer tracer = new SimpleTracer();
        registry.observationConfig().observationHandler(
                new DefaultTracingObservationHandler(tracer));

        IllegalStateException failure =
                new IllegalStateException("validation failed");

        org.assertj.core.api.Assertions.assertThatThrownBy(() ->
                new OrderChecks(registry).validate(() -> {
                    throw failure;
                }))
                .isSameAs(failure);

        TracerAssert.assertThat(tracer)
                .onlySpan()
                .hasNameEqualTo("validate order")
                .assertThatThrowable()
                .isSameAs(failure);

        org.assertj.core.api.Assertions.assertThat(tracer.currentSpan())
                .isNull();
    }
}
```

These tests verify the bridge from observation through handler to test span, including name, tags, and error. Micrometer supplies `TracerAssert` for writing assertions against the span model rather than depending on log formatting. [Micrometer: Tracing Unit Tests](https://docs.micrometer.io/tracing/reference/testing.html).

Do not register multiple tracing handlers handling the same context when only one span is wanted. Duplicate handler registration or mixing automatic and manual instrumentation can produce double spans. When tests see two spans, check handler topology and instrumentation scope first.

### Limitations of SimpleTracer

`SimpleTracer` does not replace verifying:

- Real W3C or B3 propagators.
- Production SDK sampling behavior.
- How baggage and metadata are represented.
- Batch exporter behavior.
- Connectivity to collectors or backends.
- All scope and concurrency specifics of production implementations.

It is a logic-isolation tool, not an in-memory tracing backend carrying every production trait.

## 6. Testing parent-child relationships and scope restoration

When business operations have nested steps, the contract typically looks like:

```text
HTTP server span
       |
       v
orders.validate
       |
       v
HTTP client span to dependency
```

Verify relationships, not just span counts:

- Spans share the same trace when required by contract.
- The child span's parent ID matches the intended parent span.
- Closing a child span does not destroy the active parent scope.
- After closing the outer scope, no current span remains on that thread.

Never assert trace IDs or span IDs against fixed constant strings when randomly generated by an SDK. Assert equality between IDs that must correlate and inequality between distinct spans.

Never assume an observation created later in code is automatically a child of an earlier one. Parenting depends on active scope/context at creation time and the handler in use. Two sequential observations outside an enclosing scope are independent operations.

In an application with extensive auto-instrumentation, total span counts can change as clients or frameworks are added. Filter by name, kind, and context belonging to the tested contract rather than demanding the whole test context produce only a single span. `onlySpan()` fits this example because registry and tracer are created fresh for one test operation.

## 7. Testing real bridges without calling external backends

When verifying Brave or OpenTelemetry integration, use the exact bridge and SDK matching production, collecting spans via in-memory utilities supported by that version.

Test flow:

```text
Real instrumentation
       |
       v
Real ObservationRegistry and handlers
       |
       v
Real bridge + tracer/SDK
       |
       v
In-memory test span collector
       |
       v
Assertions on finished spans
```

For OpenTelemetry, SDK testing utilities provide in-memory span exporters. For Brave, matching test handlers exist. Choose APIs and dependencies matching the active bridge; do not pull Brave classes into tests when the application configures OpenTelemetry only.

Micrometer also provides integration test modules for tracer combinations. Verify module capabilities and APIs by version; do not assume a runner pattern from newer docs works identically with every Spring Boot line. [Micrometer: Tracing Integration Tests](https://docs.micrometer.io/tracing/reference/testing.html).

If exporters/processors work asynchronously, a span finished inside the app may not appear instantly in the collector. Use flush mechanisms or bounded polling supported by the tool, then close test-owned SDKs and resources.

Do not use long fixed sleeps to mask uncertainty about when spans finish processing. Nor should you wait tens of seconds for production export intervals when the goal is checking in-memory span mapping.

## 8. Spring Boot tests do not behave identically to production runs by default

In Spring Boot 3.5, `@SpringBootTest` does not automatically configure external tracing reporting components the way normal app launches do. `@AutoConfigureObservability` is the annotation used when enabling observability configuration for integration tests. Sliced tests may receive a no-op tracer instead of a trace-export pipeline. [Spring Boot: Testing Observability](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

Example annotation usage for this line:

```java
import org.springframework.boot.test.autoconfigure.actuate.observability.AutoConfigureObservability;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@AutoConfigureObservability
class ObservationWiringTest {
    // Configure in-memory collector and assertions per test goal.
}
```

This snippet shows where to enable auto-configuration, not a complete test. The annotation does not add bridges, exporter dependencies, or test collectors on its own. You cannot inject a `TestObservationRegistry` merely by adding the annotation assuming Boot instantiates that class automatically.

If Spring-managed business classes need to use a test registry, explicitly supply the test registry via intentional test configuration and verify it is the exact instance injected. Keep topology clear to avoid accidentally having two independent registries or tracers where tests record into one and assert on another.

Also distinguish enabling observability configuration from permitting external export. `@AutoConfigureObservability` attributes can control metrics and tracing reporting by version. Custom app-defined reporters need appropriate conditional guards; do not assume the annotation suppresses every data-shipping bean written in custom code. [Spring Boot: AutoConfigureObservability API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/actuate/observability/AutoConfigureObservability.html).

Before enabling in CI, check which exporters could activate and swap export destinations for test-scoped collectors.

## 9. Testing HTTP instrumentation and propagation

If the requirement is “requests to dependencies must carry trace context,” calling a Java service directly is insufficient. You need a client executing requests along an instrumented path and a test server inspecting received headers.

A workflow might include:

1. Configure a real bridge and an in-memory span collector.
2. Start a parent span or observation per contract.
3. Call the dependency using a Spring Boot observability-configured client.
4. Mock server records received propagation headers.
5. Verify headers match the chosen format and link to the active trace/span.
6. Verify client span and parent-child relationship.
7. If server instrumentation exists on the receiving side, verify the full correlation chain.

Do not assert “some non-empty header exists” and conclude propagation works. Know whether W3C `traceparent`, B3, or another format is used, and assert ID relationships per that contract.

Clients instantiated manually outside framework configuration may miss instrumentation or customizers. If production uses an injected builder while tests create a raw client from scratch, the two paths may not test the same behavior.

HTTP server span tests should invoke target business routes rather than calling an Actuator probe and assuming all app requests are observed identically. Management endpoints, observation filters, and conventions may carry distinct policies.

## 10. How sampling makes span assertions fluctuate

An integration test inspecting only collected spans may miss a span when sampling drops it. That differs from a bug where Observation never ran.

For tests verifying spans are recorded, configure deterministic sampling in test config, for example in Spring Boot 3.5:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

This is illustrative config for test environments. It does not create tracers or exporters by itself, and it is not a recommendation to keep 100% sampling for all production traffic. Spring Boot provides dedicated sampling settings for tracing. [Spring Boot: Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html).

If sampling policy depends on incoming parent context, test both sampled and unsampled contexts per bridge behavior. Do not merely raise probability to 1.0 and ignore differences between root spans and upstream-propagated traces.

When the goal is pure Observation logic, using a test registry avoids turning that test into an SDK sampling evaluation.

## 11. Async and reactive code require checking context at the right boundary

Scopes commonly rely on thread context or framework context-propagation mechanisms. Spawning a new thread does not automatically carry over the parent span.

A passing synchronous test is insufficient for:

- Submitting tasks to an executor.
- `CompletableFuture` callbacks.
- Reactor pipelines switching schedulers.
- Consumers receiving messages on another thread.

Corresponding tests must:

- Execute work across the use case's real async boundary.
- Wait for completion with a clear deadline.
- Verify trace ID and parent where work actually runs.
- Verify observations/spans close on completion, error, or cancellation per contract.
- Confirm old context does not leak onto subsequent tasks on the same worker.

If configuring context propagation or global accessors, tests must manage state they create and clean up on lifecycle boundaries. Do not repeatedly register a hook per method leaving side effects for subsequent tests.

Never relax assertions to “just require two spans” when parent linkage breaks. That hides the exact propagation defect the application must guard against.

## 12. Key-values, cardinality, and private information

Observations have low-cardinality and high-cardinality key-values. This split helps handlers pick data by purpose, yet is not an automatic privacy sanitizer.

Contracts worth testing:

- Operation names are stable, containing no per-request IDs.
- Metric tags use bounded value sets.
- Traces carry only permitted fields.
- No authorization tokens, passwords, cookies, or sensitive payloads.
- URIs use route templates when keeping cardinality low.

Putting request IDs in high-cardinality does not automatically permit storing them in every backend or environment. Enforce explicit data policies, especially for baggage that can travel across multiple services.

Data-protection tests should assert sensitive fields are absent from output after passing through handlers/bridges rather than inspecting only Observation creation code. Filters or conventions can attach data at later stages.

## 13. Managing test state and resources

For unit tests, creating fresh registries and tracers per test usually cleanly isolates data. Avoid static global registries or shared tracers just to save a few setup lines.

For cached full contexts, adopt explicit strategies:

- Clear test-owned collected data before starting a new operation.
- Do not wipe spans belonging to other tests running in parallel.
- Filter by operation or use-case context instead of relying on global span ordering.
- Close SDKs, exporters, mock servers, and executors created by the test.
- Do not close registries or tracers managed by the application context from a temporary test method.

When using AOP-based annotation instrumentation, invoke beans through their proxies to verify wiring. Direct `new` instantiation or self-invocation bypasses aspects. Conversely, when using manual instrumentation, avoid adding overlapping aspects for the same scope that duplicate telemetry.

## 14. Diagnosing missing observations or spans

| Symptom | Check first |
|---|---|
| No observation in test registry | Is injected registry the same instance asserted on; did code hit instrumented branch? |
| Observation exists yet no span | Is there a tracing handler; is tracer no-op; did predicates/filters drop it? |
| Span name differs from expected | Contextual name, conventions, and which name the handler picks? |
| Span missing tags | When were tags added, which handler maps them, did a filter strip them? |
| Two spans instead of one | Overlapping auto and manual instrumentation, or duplicate handler registration. |
| Wrong parent-child | Active scope, span creation site, and async boundaries. |
| Spans missing intermittently | Sampling, incomplete async work, async processors, or shared test data. |
| Spring test has tracer yet assertions see nothing | Tracer may be no-op or not the tracer observed by the collector. |
| Span in memory yet backend empty | Exporters, collectors, permissions, and ingestion belong to untested stages. |
| Fails only when run in suite | Context caching, scope leaks, global hooks/accessors, or unisolated collectors. |

Failing assertions should retain enough span name, kind, and relationship context for diagnosis. Never print raw baggage or sensitive payloads to CI logs just to see why expectations differed.

## 15. Test matrix by level of need

| Scenario | Recommended tests |
|---|---|
| Adding a manual Observation | Unit test for name, key-values, start/stop, scope, and failure branch. |
| Adding a custom tracing handler | Test with `SimpleTracer` for name, tags, errors, and span kinds needed. |
| Changing bridge or convention config | Integration test with real bridge and compatible collector. |
| Adding HTTP client calling another service | Test header propagation and parent-child across real client path. |
| Changing executor or reactive pipeline | Test context propagation across async lifecycle. |
| Changing collector or exporter | Pipeline test with receiver verifying data at chosen stage. |
| Adding trace or baggage fields | Verify permitted fields and stripped sensitive fields. |

You do not need to repeat every layer for every edit. Pick tests matching the behavioral layer changed while preserving integration tests for critical seams.

## 16. Check your understanding

**`TestObservationRegistry` shows the observation stopped. Does that guarantee the collector received the trace?**

No. That test verifies in-memory Observation lifecycle, not full tracing or export paths.

**Can `SimpleTracer` prove W3C propagation of a production client is right?**

Not sufficient. You need the right client, propagator, bridge, and a receiver inspecting real headers.

**Why can a Spring sliced test have a `Tracer` yet no spans to assert?**

The tracer may be no-op under test defaults. Confirm the tracer type and configuration the test truly requires.

**Why shouldn't you assert trace IDs against a fixed constant string?**

Tracer-generated IDs are normally non-deterministic. Assert relationships among IDs of spans or headers belonging to the same trace.

**Does a span error replace asserting the business exception?**

No. Verify both that errors propagate/handle per contract and that tracing records them properly. The two can fail independently.

**Why can a synchronous test pass yet lose parent context across an executor?**

Context does not cross thread boundaries automatically. You need proper propagation mechanisms and a test exercising that exact boundary.

**Is enabling `@AutoConfigureObservability` enough to test the backend?**

Not yet. Dependencies, bridges, collectors or exporters, sampling, and real data paths still apply. The annotation is part of configuration, not proof the pipeline works.

Observation and tracing tests succeed when tools match what needs proving. Keeping lifecycle, span mapping, propagation, and export distinct produces clear assertions, stable suites, and conclusions strictly bounded by collected evidence.