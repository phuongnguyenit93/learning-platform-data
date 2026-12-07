# `@Timed` and Configuring `TimedAspect` When the Framework Does Not Provide Built-in Support

Micrometer provides the `@Timed` annotation to declare that a method's execution time should be measured. The annotation describes the metric name, description, extra tags, and histogram options. It does not execute the measurement itself: an aspect must detect the annotation, wrap the method call, and record the duration in `MeterRegistry`.

In Spring, `TimedAspect` is Micrometer's AOP component that performs this work. When an application does not yet have auto-configuration supplying the aspect, register a `TimedAspect` bean and ensure Spring AOP is enabled. You also need to understand proxy limitations: internal calls within the same object usually do not pass through the proxy, so the annotation may not be applied even though it is present on the method.

## 1. How Does `@Timed` Declare a Measurement?

`@Timed` belongs to the `io.micrometer.core.annotation` package. You can place the annotation on a method to declare a `Timer` for that method's execution time.

~~~java
import io.micrometer.core.annotation.Timed;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {

    @Timed(
        value = "catalog.product.lookup",
        description = "Time taken to look up a product in the catalog"
    )
    public Product findProduct(String productId) {
        return repository.findById(productId)
            .orElseThrow(ProductNotFoundException::new);
    }
}
~~~

Main attributes:

- `value`: the registered metric name.
- `description`: describes the meaning of the `Timer`.
- `extraTags`: additional static tag key/value pairs.
- `histogram`: requests histogram configuration for duration distribution.
- `percentiles`: requests client-side percentiles if supported by the implementation and configured accordingly.
- `serviceLevelObjectives`: duration thresholds to track when supported by the registry.

Do not use metric names or tag values that vary per invocation. An annotation may be executed millions of times; names and tags must remain stable so the registry reuses the same meter.

Example of adding low-cardinality tags:

~~~java
@Timed(
    value = "catalog.product.lookup",
    description = "Product lookup duration",
    extraTags = {"operation", "lookup", "component", "catalog"},
    histogram = true
)
public Product findProduct(String productId) {
    return repository.findById(productId)
        .orElseThrow(ProductNotFoundException::new);
}
~~~

Here, the tags are fixed in code. Do not put `productId`, `userId`, `requestId`, or arbitrary input values into `extraTags`. Those values can create a new time series for every request and cause cardinality to grow rapidly.

## 2. `@Timed` Requires `TimedAspect` to Execute

An annotation is only metadata. Without a component to read the annotation and wrap the call, the method still executes normally, but the `Timer` may never be created.

Micrometer provides `TimedAspect` in the `io.micrometer.core.aop` package. This aspect accepts a `MeterRegistry` and processes methods annotated with `@Timed`.

In a Spring application, you can register the bean:

~~~java
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsAopConfiguration {

    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }
}
~~~

When Spring creates the `TimedAspect` bean, eligible methods can be measured through the AOP proxy. The registry is injected from Spring Boot Actuator or the application's Micrometer configuration.

There should only be one `TimedAspect` applying to the same group of methods. If you declare the bean manually while another framework or library already provides an equivalent aspect, inspect the application context to avoid duplicate measurements or registering multiple aspects for the same pointcut.

## 3. Required Dependencies in Spring Boot

A commonly used Gradle configuration:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-aop")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Roles:

- `spring-boot-starter-actuator` provides Actuator and Micrometer integration in a Spring Boot application.
- `spring-boot-starter-aop` provides Spring AOP and the AspectJ components needed for proxy-based aspects.
- `micrometer-registry-prometheus` provides the registry that exports data to Prometheus.

The Spring Boot version manages compatible Micrometer versions through dependency management. Do not pin a different `micrometer-core` or registry version outside the BOM without verifying compatibility.

Not every framework or Spring Boot setup creates `TimedAspect` automatically. Check your application context and active configuration. If no bean exists yet, declare one as shown in the previous section. If equivalent support is already present, do not register a second aspect.

## 4. AOP Configuration and the Proxy Mechanism

Spring AOP typically applies advice using proxies. When one bean is injected into another, the received reference may be a proxy wrapping the target object. Only calls passing through the proxy have the opportunity to be handled by the aspect.

Call flow:

~~~text
Controller / caller
        |
        v
Spring AOP proxy
        |
        | find @Timed and apply advice
        v
TimedAspect
        |
        | start timing
        v
Target method
        |
        | complete or throw exception
        v
TimedAspect records Timer
        |
        v
MeterRegistry
~~~

When using the Spring Boot AOP starter, auto-configuration normally enables the required proxy mechanism. In manually configured Spring applications, you may need to enable AOP proxies with appropriate configuration, such as `@EnableAspectJAutoProxy`. Do not add this annotation mechanically if the starter or existing configuration already enables proxying.

### Self-Invocation Does Not Pass Through the Proxy

An important limitation of proxy-based AOP is that calling a method from another method within the same object normally invokes it directly via `this`, bypassing the proxy.

~~~java
@Service
public class CatalogService {

    public void refreshCatalog() {
        // Internal call, does not go through the Spring proxy.
        rebuildIndex();
    }

    @Timed("catalog.index.rebuild")
    public void rebuildIndex() {
        // Work to rebuild the index.
    }
}
~~~

If `refreshCatalog()` calls `rebuildIndex()` internally, `TimedAspect` typically will not see the `rebuildIndex()` call. The annotation remains on the method, but the advice is not triggered.

How to handle this:

- Move the method to be measured into another Spring bean and inject that bean.
- Call the method through a proxy from another bean.
- Use manual instrumentation with `Timer` if the measurement boundary does not fit proxying.
- Choose weaving or another AOP mechanism if the application genuinely needs to intercept self-invocation.

Do not inject a bean into itself solely to work around self-invocation if you can separate responsibilities into a cleaner service.

### Visibility and `final` Methods

Interface-based proxies only intercept methods invoked through the proxy interface. Subclass-based proxies cannot override `final` or `private` methods. Therefore, methods to be measured should have visibility and structure compatible with the proxy type in use.

If an annotation does not produce metrics, check how the bean is proxied, whether the method is invoked through the proxy, and whether the method is restricted by `final` or `private`.

## 5. Naming Timers and Choosing Stable Tags

Timer names should clearly describe a business or technical operation, for example:

- `catalog.product.lookup`
- `payment.authorization`
- `inventory.reservation`
- `report.export`

Extra tags work well for dimensions with a small set of values:

~~~java
@Timed(
    value = "payment.authorization",
    extraTags = {"provider", "primary", "operation", "authorize"}
)
public AuthorizationResult authorize(Payment payment) {
    return gateway.authorize(payment);
}
~~~

If you need to distinguish providers from a pre-configured set of vendors, a `provider` tag can be useful. If the `provider` value comes from free-form input or can grow without bound, normalize it before using it as a tag.

Avoid:

~~~java
@Timed(
    value = "payment.authorization",
    extraTags = {"payment_id", "dynamic-value"}
)
~~~

A `payment_id` tag can cause every payment to create a separate time series. Metrics are suited for aggregate observation and bounded grouping; use tracing or controlled logging for per-request identifiers.

## 6. Histograms, Percentiles, and SLOs on `@Timed`

`@Timed` can declare distribution settings so the `Timer` produces data suited to operational questions.

~~~java
@Timed(
    value = "catalog.search",
    description = "Catalog search duration",
    histogram = true,
    percentiles = {0.5, 0.9, 0.95, 0.99},
    serviceLevelObjectives = {"100ms", "300ms", "1s"}
)
public SearchResult search(SearchCriteria criteria) {
    return searchService.search(criteria);
}
~~~

Meaning:

- Histogram exports buckets so the backend can aggregate distributions.
- Percentiles are quantiles computed in the registry/process when supported by the implementation.
- SLOs are specific duration boundaries used to count the proportion of observations within thresholds.

Per-instance client-side percentiles cannot be summed or averaged to produce accurate system-wide percentiles. If you need p95/p99 aggregated across multiple instances in Prometheus, configure histograms appropriately and compute quantiles from buckets on the backend.

Configuration in the annotation must be compatible with the active registry and Micrometer version. If centralized distribution policies already exist via `MeterFilter` or Spring Boot properties, avoid conflicting configurations between the annotation and the registry.

Do not enable histograms and many percentiles on every method by default. Each histogram can generate multiple bucket series per tag combination; enable them only when there is a clear need for distribution analysis.

## 7. Measuring Methods That Throw Exceptions

Execution time is still meaningful when a method terminates with an exception. When an aspect wraps the call, it can record the duration of the failed call before propagating the exception back to the caller.

Example:

~~~java
@Timed(
    value = "catalog.product.lookup",
    description = "Product lookup duration"
)
public Product findProduct(String id) {
    return repository.findById(id)
        .orElseThrow(ProductNotFoundException::new);
}
~~~

Check the exact behavior of your Micrometer version and aspect, particularly exception tags or how success/failure outcomes are distinguished. If you need an explicit `outcome` dimension, you can use separate meters or manual instrumentation with bounded tags such as `success`, `not_found`, and `failure`.

Do not put exception messages into tags. Messages often contain IDs or input data and can take infinitely many values.

## 8. Distinguishing `@Timed` from Spring Boot Automatic Metrics

Spring Boot Actuator and Micrometer can automatically record metrics for framework components such as HTTP server requests, JVM, process, datasource, or cache when the corresponding binders are configured.

For example, HTTP server metrics already measure request duration without placing `@Timed` on every controller method. HTTP server metrics typically reflect the request lifecycle at the web layer.

`@Timed` is useful when you want to measure a specific operation in the domain or service layer, for example:

- Order pricing calculation time.
- Duration of a payment processing step.
- Report generation time.
- Search or index update duration.

Do not place `@Timed` on every method just because you can. Many small nested methods can produce semantically overlapping `Timer` metrics and make dashboards harder to read. Choose measurement boundaries that represent operationally meaningful work.

## 9. Measuring Asynchronous Tasks

For methods returning futures or reactive types, decide whether the time you want to measure is the time to create the result object or the time to complete the asynchronous work.

~~~java
@Timed("report.export")
public CompletableFuture<Report> exportAsync(ReportRequest request) {
    return CompletableFuture.supplyAsync(
        () -> reportExporter.export(request),
        exportExecutor
    );
}
~~~

Do not assume every aspect version measures every return type the same way. Asynchronous completion support depends on the Micrometer version and the abstraction type. Check the documentation for your version and write integration tests verifying that the `Timer` only stops at the intended moment.

If you need precise lifecycle control, you can use `Timer.Sample` and stop it when the future completes:

~~~java
import io.micrometer.core.instrument.Timer;

Timer.Sample sample = Timer.start(registry);

return CompletableFuture.supplyAsync(
        () -> reportExporter.export(request),
        exportExecutor
    )
    .whenComplete((result, error) ->
        sample.stop(registry.timer("report.export"))
    );
~~~

In this example, time is measured from before submission until the future completes, including executor queue wait time. If you only want to measure worker execution time, start the `Sample` inside the supplier. Choose the measurement boundary based on the question you need to answer.

## 10. When Should You Use a Manual `Timer`?

Annotations fit well when the measurement boundary matches a method call with static metadata. A manual `Timer` is better suited when:

- Measuring only a section inside a method.
- Needing an `outcome` tag determined after processing finishes.
- Measuring from submission until async completion, or measuring only worker execution time.
- Needing exact control over exceptions and exit branches.
- Grouping multiple methods into a single business operation.

Example:

~~~java
import io.micrometer.core.instrument.Timer;

Timer timer = registry.timer("payment.authorization");

Timer.Sample sample = Timer.start(registry);
try {
    AuthorizationResult result = gateway.authorize(payment);
    sample.stop(timer);
    return result;
} catch (RuntimeException exception) {
    sample.stop(timer);
    throw exception;
}
~~~

If you want to distinguish outcomes, create `Timer` instances with bounded tags or use the appropriate API to stop the `Sample` with a `Timer` selected once the result is known. Do not build tags from exception messages or request data.

## 11. Testing `TimedAspect`

Integration tests should verify that calls passing through the Spring proxy actually create and update the `Timer`. Example:

~~~java
import io.micrometer.core.annotation.Timed;
import org.springframework.stereotype.Service;

@Service
public class CatalogLookupService {

    @Timed("catalog.lookup")
    public String lookup() {
        return "found";
    }
}
~~~

Configure the aspect in the test context:

~~~java
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TestMetricsConfiguration {

    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }
}
~~~

Test:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
@Import(TestMetricsConfiguration.class)
class TimedAspectIntegrationTest {

    @Autowired
    CatalogLookupService service;

    @Autowired
    MeterRegistry registry;

    @Test
    void recordsMethodExecution() {
        service.lookup();

        Timer timer = registry.find("catalog.lookup").timer();

        assertNotNull(timer);
        assertEquals(1L, timer.count());
    }
}
~~~

The test must run in a Spring context with AOP proxying, the service bean, and a `MeterRegistry`. If the application already provides a `TimedAspect` bean, do not import an additional test configuration that creates a second aspect.

Additional cases worth testing:

- Methods called from another bean through a proxy.
- Confirming self-invocation is not measured as expected when bypassing the proxy.
- Methods throwing exceptions still record as expected for your version.
- Tags and histograms are created according to configuration.
- Async methods are measured until the intended completion point.
- No two aspects record the same method twice.

## 12. Common Mistakes

- **Adding only `@Timed` without `TimedAspect`:** the annotation does not create a `Timer` by itself.
- **Registering `TimedAspect` multiple times:** can create duplicate advice and distort measurements.
- **Calling a method internally within the same bean:** the call typically bypasses the proxy.
- **Placing the annotation on `private`/`final` methods:** the proxy cannot intercept them as expected.
- **Beans not managed by Spring:** Spring AOP does not automatically proxy objects created with `new`.
- **Using dynamic tags from method arguments:** cardinality grows with request data.
- **Measuring every small method:** produces metric clutter and makes dashboards hard to understand.
- **Confusing HTTP auto-metrics with `@Timed`:** the two measurement layers have different boundaries and meanings.
- **Assuming async always measures until completion:** verify based on return type and version.
- **Enabling histograms/percentiles too broadly:** increases series count and storage cost.
- **Not checking the actual registry:** the method runs, yet the `Timer` may never be created because the aspect is inactive.

## 13. Implementation Checklist

- [ ] Identify a method representing the operation to measure.
- [ ] Use a stable metric name and description.
- [ ] Use only low-cardinality `extraTags`.
- [ ] Add the Spring AOP dependency if the application needs proxy-based aspects.
- [ ] Verify the application context contains exactly one `TimedAspect`.
- [ ] Inject `MeterRegistry` from Actuator/Micrometer configuration.
- [ ] Ensure the method is called through a Spring proxy.
- [ ] Avoid self-invocation or choose manual instrumentation.
- [ ] Check method visibility and proxy type.
- [ ] Enable histograms, percentiles, and SLOs only when needed.
- [ ] Test success, exception, and async paths.
- [ ] Verify the metric appears in the registry and backend.

`@Timed` lets you declare a measurement directly on a method, while `TimedAspect` turns that annotation into an actual `Timer`. When the framework does not already supply the aspect, register the bean exactly once, enable Spring AOP, and ensure calls go through the proxy. Choose meaningful measurement boundaries, keep tags stable, and test proxy limits so your metrics accurately reflect business execution time.
