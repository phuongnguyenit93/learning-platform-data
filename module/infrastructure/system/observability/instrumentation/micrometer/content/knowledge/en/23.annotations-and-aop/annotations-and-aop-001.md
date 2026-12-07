# The Role of Annotations and the Underlying Measurement Execution Component

Micrometer annotations let you declare measurement intent directly on a method or class. However, an annotation is only metadata. An execution component such as an AOP aspect or annotation scanning mechanism must read the metadata, intercept the method invocation, execute the business logic, and record the result in `MeterRegistry`. Without an execution component, the method may run normally without producing any measurements.

Understanding this separation helps avoid a common mistake: adding `@Timed` or `@Counted` to code and waiting for metrics to appear. You need to clearly identify whether the application uses a `TimedAspect`/`CountedAspect` you configured yourself, Spring Boot's annotation scanning feature, or another framework that handles the annotation. Each mechanism has its own activation conditions and limitations.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module. This module guides you in using Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled tags; integrating with Spring Boot; exporting metrics to monitoring systems; controlling cardinality; testing instrumentation; and interpreting operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Explain that annotations describe measurements rather than executing instrumentation themselves.
- Distinguish between `@Timed`, `@Counted`, `@Observed`, and `@MeterTag`.
- Recognize the roles of `TimedAspect`, `CountedAspect`, and Spring AOP proxies.
- Configure annotation instrumentation in Spring Boot.
- Understand recording timing for synchronous methods and `CompletionStage`.
- Recognize self-invocation and proxy limitations.
- Avoid duplicate measurements with Spring's automatic instrumentation.
- Design low-cardinality tags and test annotations through the Spring context.

## 1. Annotations Are Metadata, Not the Measurement Engine

An annotation attaches information to a class, method, or parameter. For example, `@Timed` describes a method whose execution duration should be measured; `@Counted` describes a method whose invocation count should be recorded.

At compile time, annotations are stored as metadata according to their retention policy. The JVM and frameworks can read this metadata via reflection or weaving/proxy mechanisms. However, an annotation itself does not call `Timer.record()`, does not increment a `Counter`, and does not export data.

A component is needed to read the annotation and execute the measurement:

- An aspect reads the annotation, intercepts the method call, and records the result.
- Spring AOP creates a proxy for the bean so calls pass through the interceptor.
- Spring Boot/Micrometer annotation scanning registers the mechanism to handle observability annotations when enabled.
- `MeterRegistry` receives the `Counter` or `Timer` created by the execution component.

Typical processing flow:

~~~mermaid
flowchart TD
    A["Application calls method on Spring bean"] --> B["AOP proxy receives call"]
    B --> C["Aspect reads annotation"]
    C --> D["Start timing / counting"]
    D --> E["Invoke business method"]
    E --> F{"Method completes?"}
    F -->|"Success"| G["Record success result"]
    F -->|"Throws exception"| H["Record failure result"]
    G --> I["MeterRegistry"]
    H --> I
    I --> J["Registry exporter / backend"]
~~~

If the call does not go through a proxy or there is no component processing the annotation, the aspect step will not happen. Therefore, the presence of an annotation in source code is not sufficient to conclude that a metric has been recorded.

## 2. Common Annotations

| Annotation | Meaning | Data Typically Recorded |
| --- | --- | --- |
| `@Timed` | Measures method execution duration | Timer count, total time, max, histogram or percentiles depending on configuration |
| `@Counted` | Counts method executions | Counter for invocations; can distinguish success and failure |
| `@Observed` | Creates an Observation around an operation | Observation can produce metrics and traces depending on registered handlers |
| `@MeterTag` | Adds a tag from a method parameter or result | Classification dimension for the meter created by the corresponding aspect |

### @Timed

`@Timed` expresses the intent to measure how long a method runs. When the aspect executes, it starts a `Timer.Sample` before invoking the method and records the duration when the method finishes.

A method can declare:

~~~java
import io.micrometer.core.annotation.Timed;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    @Timed(
            value = "checkout.payment.duration",
            extraTags = {"component", "payment"},
            description = "Payment processing duration"
    )
    public PaymentResult pay(PaymentCommand command) {
        // Perform payment
        return PaymentResult.approved();
    }
}
~~~

The metric name is specified via `value`. `extraTags` are static key-value pairs added to the `Timer`. When the method runs through the aspect, the `Timer` records the duration whether the method finishes normally or throws an exception.

If the method returns a `CompletionStage` or a subtype of it, `TimedAspect` can wait for the stage to complete before stopping the `Timer`. This is important for asynchronous methods: the time to return a `Future` object is not necessarily the time to complete the work.

`@Timed` also supports `longTask=true` to create a `LongTaskTimer` for long-running work. A `LongTaskTimer` has different semantics from a regular `Timer`: it observes currently running tasks and their elapsed duration. When you need both individual completion durations and active task status, you can design two measurements with appropriate meter names.

### @Counted

`@Counted` expresses the intent to count how many times a method is executed:

~~~java
import io.micrometer.core.annotation.Counted;
import org.springframework.stereotype.Service;

@Service
public class InvoiceService {

    @Counted(
            value = "invoice.generate.calls",
            extraTags = {"operation", "generate"},
            description = "Number of invoice generation calls"
    )
    public Invoice generate(InvoiceCommand command) {
        // Generate invoice
        return new Invoice();
    }
}
~~~

By default, `CountedAspect` records both successful and failed invocations. Meters are tagged with the result, typically including `result=success` or `result=failure`; failure cases also include an `exception` tag with the exception class name. You can set `recordFailuresOnly=true` if you only want to count failures.

For methods returning `CompletionStage`, `CountedAspect` records when the stage completes. If the stage completes exceptionally, the aspect records a failure; if it succeeds and failure-only mode is not enabled, the aspect records a success.

It is not necessary to add `@Counted` to every method that already has `@Timed`. A `Timer` already exports the count of recorded invocations alongside duration. Only add a separate `Counter` when you need different counting semantics, such as counting a business event that does not correspond one-to-one with a timed method execution.

### @Observed

`@Observed` belongs to Micrometer Observation. This annotation describes an operation that needs an `Observation` created, from which `ObservationHandler` implementations can generate metrics, traces, or other signals.

~~~java
import io.micrometer.observation.annotation.Observed;
import org.springframework.stereotype.Service;

@Service
public class CheckoutWorkflow {

    @Observed(
            name = "checkout.workflow",
            contextualName = "process-checkout"
    )
    public CheckoutResult process(CheckoutCommand command) {
        // Validate, calculate total, and create order
        return CheckoutResult.completed();
    }
}
~~~

`@Observed` is broader than `@Timed`. It creates an `Observation` with a name and context; handlers registered in `ObservationRegistry` decide how to turn the `Observation` into a `Timer`, `Counter`, span, or other signal. In Spring Boot, metrics and traces are often built on Micrometer Observation.

Do not treat `@Observed` as a direct alias for `@Timed`. If you only need a simple `Timer`, `@Timed` may suffice. If you want a single operation to produce both metrics and traces following Observation conventions, `@Observed` is the more suitable choice.

### @MeterTag

`@MeterTag` is used to extract a value from a method parameter or result and add a tag to the meter created by `@Timed` or `@Counted`.

For example, a method can classify by channel:

~~~java
@Timed("checkout.payment.duration")
public PaymentResult pay(
        @MeterTag(key = "channel") String channel,
        PaymentCommand command
) {
    // Process payment
    return PaymentResult.approved();
}
~~~

Reading `@MeterTag` requires a corresponding handler configured on `TimedAspect` or `CountedAspect`. For values needing conversion, you can supply an appropriate `ValueResolver` or `ValueExpressionResolver`.

In a complete Java file, import this annotation from `io.micrometer.core.annotation.MeterTag`. `TimedAspect` does not automatically enable `@MeterTag` processing unless a `MeterTagAnnotationHandler` is configured.

Only use values from a bounded, normalized set. If a parameter is an order ID, email, request ID, or free-form string, do not put that raw value into a tag. Each new value can create a new `Meter.Id` and cause cardinality to grow rapidly.

## 3. Aspects Are the Components That Execute Annotations

Micrometer provides `TimedAspect` and `CountedAspect` in `micrometer-core`. These aspects use AspectJ pointcuts to find methods or classes with the corresponding annotations and then execute the recording logic.

`TimedAspect` is responsible for:

1. Receiving calls to methods annotated with `@Timed`.
2. Creating a `Timer.Sample` before running the method.
3. Invoking the business method.
4. Measuring duration until the method finishes or the `CompletionStage` completes.
5. Recording the `Timer` with appropriate tags, including exception information if present.

`CountedAspect` is responsible for:

1. Receiving calls to methods annotated with `@Counted`.
2. Invoking the business method.
3. Determining whether the method succeeded or failed.
4. Incrementing the corresponding `Counter` and attaching result tags.
5. Waiting for the `CompletionStage` to complete before recording if the method returns a `CompletionStage`.

An aspect does not replace business logic. It wraps the call to add observation behavior without needing to write `Timer.record()` or `Counter.increment()` directly inside the method.

Current Micrometer aspects do not automatically support meta-annotations wrapping `@Timed` or `@Counted`. If you build an internal annotation such as `@Measured` to place on methods, you must verify whether your framework processes that meta-annotation or configure a custom pointcut.

### Manual Aspect Registration

In Spring Boot, you can configure aspects as beans:

~~~java
import io.micrometer.core.aop.CountedAspect;
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsAspectConfiguration {

    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }

    @Bean
    CountedAspect countedAspect(MeterRegistry registry) {
        return new CountedAspect(registry);
    }
}
~~~

For Spring AOP to process aspects, the application needs the appropriate AspectJ weaving API/runtime and proxy creation mechanism. With Spring Boot 3, the commonly used dependencies are:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-aop")
}
~~~

With Spring Boot 4, the AOP starter is reorganized; use the AspectJ starter corresponding to the Boot version you are running. If the application already has Spring AOP configured, you do not need to enable proxying again. In Spring configurations that do not use auto-configuration, you can enable proxies with `@EnableAspectJAutoProxy`.

Do not manually register `TimedAspect` or `CountedAspect` if another annotation scanning mechanism is already handling the same annotations for the same methods. Two mechanisms can produce duplicate measurements.

## 4. Annotation Scanning in Spring Boot

Spring Boot provides a feature to scan and process observability annotations such as `@Observed`, `@Timed`, `@Counted`, `@MeterTag`, and `@NewSpan`. This feature must be explicitly enabled:

~~~properties
management.observations.annotations.enabled=true
~~~

The application also needs the AspectJ weaver dependency corresponding to the Spring Boot version. In Spring Boot 3.x, this dependency is typically provided by `spring-boot-starter-aop`; Spring Boot 4.x uses the AspectJ starter according to the new dependency structure.

When annotation scanning is enabled, Spring Boot/Micrometer sets up the annotation execution mechanism. Check the documentation for your exact Spring Boot version, as starter names and package layouts can change between major versions.

An example configuration:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-aop")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

~~~properties
management.observations.annotations.enabled=true
management.endpoints.web.exposure.include=health,prometheus
~~~

For Boot 4 applications, replace the AOP dependency with the corresponding AspectJ starter. The Prometheus registry is only a metrics export destination; it does not decide which annotations are intercepted.

### Choosing One Consistent Processing Mechanism

There are two common approaches:

| Approach | Configuration | When Suitable |
| --- | --- | --- |
| Manual `TimedAspect`/`CountedAspect` registration | Declare aspect beans and enable Spring AOP | You want control over aspects or use custom Micrometer/Spring setups |
| Spring Boot annotation scanning | Enable `management.observations.annotations.enabled` and add AspectJ dependency | You want to use Boot-supported observability annotation handling |

Do not enable both approaches for the same annotations and methods without explicit skip predicates or exclusion configuration. If both aspects intercept the call, the `Timer` or `Counter` may be recorded twice.

## 5. Spring AOP Proxies Determine Whether Calls Are Measured

Spring AOP typically operates via proxies. A Spring-managed bean may be wrapped by a JDK dynamic proxy or a CGLIB proxy. When another component calls a method through the proxy, the interceptor gets the chance to inspect the annotation and record metrics.

~~~mermaid
flowchart LR
    A["Controller / caller"] --> B["Spring proxy"]
    B --> C["TimedAspect / CountedAspect"]
    C --> D["Target service method"]
    D --> C
    C --> E["MeterRegistry"]
~~~

If the method is called directly on the target object without going through the proxy, the aspect will not run.

### Self-Invocation Bypasses the Proxy

Example:

~~~java
@Service
public class ReportService {

    public void exportAll() {
        exportOne(); // Internal call via this, bypassing the proxy
    }

    @Timed("report.export.one.duration")
    public void exportOne() {
        // Export a single report
    }
}
~~~

When a caller invokes `exportAll()` through the proxy, the proxy only intercepts `exportAll()`. Calling `exportOne()` inside the target object is self-invocation and does not go back through the proxy. Consequently, `@Timed` on `exportOne()` may not create a `Timer`.

The usual remedy is to extract the measured method into another bean and inject that bean:

~~~java
@Service
public class SingleReportExporter {

    @Timed("report.export.one.duration")
    public void exportOne() {
        // Export a single report
    }
}

@Service
public class ReportService {

    private final SingleReportExporter exporter;

    public ReportService(SingleReportExporter exporter) {
        this.exporter = exporter;
    }

    public void exportAll() {
        exporter.exportOne(); // Call goes through the exporter bean proxy
    }
}
~~~

Splitting into separate beans makes measurement boundaries clear and easy to test.

### Proxy Limitations

- With JDK dynamic proxies, only methods exposed through the proxy's interfaces can be intercepted when callers access the bean via the interface.
- With CGLIB, the class must be subclassable; `final` classes cannot be proxied this way.
- `private` methods cannot be overridden to apply advice with CGLIB.
- `final` methods cannot be overridden to apply advice.
- Methods called from within the same target object bypass the proxy.

If you need to intercept self-invocation or methods that cannot be proxied under these rules, AspectJ compile-time or load-time weaving is another option. This is a bytecode weaving mechanism with its own configuration and operational overhead.

## 6. Measuring Synchronous and Asynchronous Methods

For synchronous methods, the aspect measures from the start of the method call until the method returns or throws an exception.

For methods returning `CompletionStage`, `TimedAspect` and `CountedAspect` can defer recording until the stage completes. For example:

~~~java
@Async
@Timed("invoice.generate.duration")
public CompletableFuture<Invoice> generateAsync(InvoiceCommand command) {
    return CompletableFuture.supplyAsync(
            () -> generateInvoice(command)
    );
}
~~~

When timing an asynchronous method, clearly define the goal:

- Time to create and return the `Future`.
- Time for the entire asynchronous work to complete.
- Time waiting on an external dependency.
- Execution time of individual stages.

`TimedAspect` supports `CompletionStage` to measure until the stage completes. For reactive types like `Mono` or `Flux`, do not assume a regular method aspect will automatically measure the entire subscription lifecycle; use Observation or instrumentation suited to reactive pipelines and your library version.

Additionally, `@Async` and AOP can create multiple proxies or interceptors on the same bean. Test in practice to ensure the `Timer` starts and stops at the intended work boundaries.

## 7. Avoiding Duplicate Metrics

Spring Boot already automatically instruments many components such as HTTP servers, Spring Data repositories, `DataSource`, caches, and executors when corresponding conditions are met.

If you add `@Timed` or `@Observed` to a method that is already auto-instrumented, a single operation may generate multiple observations or `Timer` instances. This doubles counts, fragments histograms, or makes dashboards hard to interpret.

For example, a Spring Data repository invocation may already have automatic metrics. If you add `@Timed` to the same repository method, confirm whether custom measurement is actually needed.

You can handle this in one of the following ways:

- Keep auto-instrumentation and remove redundant annotations.
- Keep the custom annotation while disabling the corresponding auto-instrumentation via properties.
- Use an `ObservationPredicate` to filter out unwanted observations.
- Use the aspect's skip predicate when a group of methods is already handled by another component.

Do not rely solely on comparing metric names to detect duplicates. Check names, tags, recording timing, and the boundaries of the measured operation.

## 8. Tags and Cardinality When Using Annotations

Annotations can add static tags via `extraTags` or dynamic tags via `@MeterTag`. Dynamic tags are convenient, but they are also a source of high cardinality if taken directly from input data.

Use classification dimensions with bounded value sets:

~~~java
@Timed(
        value = "checkout.payment.duration",
        extraTags = {"operation", "authorize"}
)
public PaymentResult authorize(PaymentCommand command) {
    // ...
}
~~~

If you need a tag from a parameter, normalize it before attaching it to the meter. For example, `channel` should only accept values like `web`, `mobile`, or `partner`. Values outside the list can be grouped into `other`.

Do not use the following values as metric tags:

- Order ID, customer ID, or user ID.
- Request ID, trace ID, or session ID.
- Email, phone number, or personal data.
- Raw URL, query string, or payload content.
- Exception messages containing input data.

For errors, use the exception class or a normalized error category instead of arbitrary messages. For requests, use a route template like `/orders/{id}` instead of the raw path.

## 9. Testing Annotation Instrumentation

Testing annotations requires verifying two separate things:

1. The method has the right annotation.
2. The AOP component actually intercepts the call and records the metric into the registry.

Using reflection alone to confirm an annotation is present does not prove the aspect works.

### Testing @Timed Through the Spring Context

Integration test example with `SimpleMeterRegistry`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
        "management.observations.annotations.enabled=true",
        "management.simple.metrics.export.enabled=true"
})
class TimedAnnotationIntegrationTest {

    @Autowired
    PaymentService paymentService;

    @Autowired
    MeterRegistry registry;

    @Test
    void recordsDurationWhenAnnotatedMethodIsCalledThroughProxy() {
        paymentService.pay(new PaymentCommand());

        assertThat(registry.get("checkout.payment.duration")
                .tag("component", "payment")
                .timer()
                .count())
                .isEqualTo(1L);
    }
}
~~~

The test requires the AspectJ dependency and `PaymentService` to be a Spring bean. If using manual aspects, register `TimedAspect` in the test configuration instead of annotation scanning. Do not enable both mechanisms in the same test.

Names and tags must match the annotation configuration. If the metric does not appear, check the injected registry, annotation scanning property, AspectJ dependency, and whether the call goes through a proxy.

### Testing @Counted

You can verify the call count and result tags:

~~~java
assertThat(registry.get("invoice.generate.calls")
        .tag("operation", "generate")
        .tag("result", "success")
        .counter()
        .count())
        .isEqualTo(1.0);
~~~

For failure tests, create a method that throws a known exception and verify that the counter has `result=failure` along with the corresponding exception class tag. Do not catch and swallow the exception if the test aims to verify that the aspect preserves the method's exception-throwing behavior.

### Testing Self-Invocation

Create two methods in the same bean: an outer method calling an annotated method internally. Compare with calling the method from another bean through a proxy. This test helps catch instrumentation bypassed by self-invocation.

### Testing to Prevent Duplicate Measurements

If the application has auto-instrumentation for controllers or repositories, verify that a single operation produces only the expected number of observations. Tests should assert specific counts and tags rather than only checking that a meter exists.

## 10. Common Mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Adding only `@Timed` and waiting for metrics | Method runs but `Timer` does not appear | Register `TimedAspect` or enable annotation scanning |
| Adding only `@Counted` without `CountedAspect` | Counter does not increment | Configure the execution component |
| Missing AspectJ weaver or AOP proxy | Annotation is not intercepted | Add the dependency and check proxy configuration |
| Calling method via self-invocation | No metric for the internal method | Move method to another bean or use weaving |
| Annotating `private`/`final` methods | Proxy cannot intercept them | Choose methods that can be proxied |
| Enabling both `TimedAspect` and annotation scanning | `Timer` is recorded twice | Use only one mechanism for the same method |
| Annotating controllers that already have HTTP metrics | Duplicate observations appear | Keep a single source of instrumentation |
| Timing a `Future`-returning method as synchronous | Duration may end too early | Use `CompletionStage` support or an appropriate `Observation` |
| Using `@MeterTag` with dynamic IDs | Cardinality grows rapidly | Normalize into enums or bounded groups |
| Assuming `@Observed` only creates a `Timer` | Misses trace generation or other handlers | Understand `ObservationRegistry` and `ObservationHandler` |
| Testing annotations only via reflection | Fails to catch AOP not running | Test through a Spring bean proxy and inspect `MeterRegistry` |

## 11. Annotation and AOP Design Checklist

Before introducing annotation instrumentation into an application, confirm:

1. Does the annotation reflect the right kind of measurement needed?
2. Should you use `@Timed`, `@Counted`, or `@Observed`?
3. Which component executes the annotation: `TimedAspect`, `CountedAspect`, or Boot scanning?
4. Are the AspectJ dependency and Spring proxying configured?
5. Is the method called through a Spring bean proxy?
6. Is there any self-invocation or `private`/`final` method causing interception to be skipped?
7. Are asynchronous methods measured until returning the `Future` or until the `Future` completes?
8. Is any auto-instrumentation already measuring the same operation?
9. Do static and dynamic tags have low cardinality?
10. Do integration tests verify the metric is recorded exactly once?

## Conclusion

Micrometer annotations describe measurement intent. `TimedAspect`, `CountedAspect`, or Spring Boot's annotation scanning mechanism is what actually reads the metadata, intercepts method calls, and writes data to `MeterRegistry`. `@Timed` creates a `Timer`, `@Counted` creates a `Counter`, `@Observed` creates an `Observation` that can be turned into metrics or traces, and `@MeterTag` adds classification dimensions to meters.

Clearly identify the execution mechanism in use, ensure calls pass through proxies, and avoid internal self-calls that bypass aspects. When using annotations alongside auto-instrumentation, check for duplicate measurements; when creating dynamic tags, normalize values to keep cardinality bounded. Testing through the Spring context and `MeterRegistry` confirms that measurements are actually recorded rather than merely existing as annotations in source code.

## References

- [Micrometer: Timers and @Timed](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — `TimedAspect`, recording timing, `CompletionStage`, and `MeterTag`.
- [Micrometer: Counters and @Counted](https://docs.micrometer.io/micrometer/reference/concepts/counters.html) — `CountedAspect`, success/failure results, and `MeterTag`.
- [Spring Boot: Observability annotations support](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — enabling annotation scanning, AspectJ dependencies, and duplicate observation warnings.
- [Spring Framework: Proxying mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html) — JDK proxies, CGLIB, self-invocation, and method limitations.
