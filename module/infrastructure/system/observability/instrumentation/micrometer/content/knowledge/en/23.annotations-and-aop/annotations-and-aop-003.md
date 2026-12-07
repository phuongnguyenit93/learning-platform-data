# `@Counted` and Configuring `CountedAspect` for Execution Counts

`@Counted` lets you record how many times a method is invoked without manually writing `Counter.increment()` inside the method body. Micrometer provides `CountedAspect` to intercept annotated calls, run the business logic, and increment the corresponding counter when the method completes or throws an exception.

The annotation only declares measurement intent; it does nothing without an AOP aspect handling it. In a Spring application, you need Spring AOP support, a `CountedAspect` bean declaration, and calls passing through a Spring proxy. When configured properly, a single counter can distinguish successful and failed calls using the `result` and `exception` tags.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `@Counted` is suitable for counting business executions such as order validation, payment processing, or message handling. It only measures invocation counts; if you need to measure duration, use `@Timed`, `Timer`, or Observation.

## 1. What Problem Does `@Counted` Solve?

When recording a counter manually, each method must call `increment()` in the right places. With multiple return branches or exceptions, code can easily miss recording certain paths:

```java
public void validateOrder(Order order) {
    validationCounter.increment();
    // Validate data and possibly throw an exception.
}
```

If you need to separate success and failure, manual code also has to manage tags and ensure it does not record twice. `@Counted` delegates this work to the aspect:

```java
@Counted("orders.validation.calls")
public void validateOrder(Order order) {
    // Business logic.
}
```

`CountedAspect` creates a counter for intercepted calls. By default, both successful and failed invocations are recorded. If the method throws an exception, the aspect records the failure status and rethrows the exception so business behavior is preserved.

## 2. Adding Spring AOP and Registering `CountedAspect`

`@Counted` and `CountedAspect` live in the `micrometer-core` module. Spring Boot Actuator typically already brings Micrometer Core into the dependency graph. To allow Spring AOP to detect and apply the aspect, add the AOP starter:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-aop'
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
```

`spring-boot-starter-aop` provides Spring AOP and the AspectJ Weaver needed to process the aspect. With Spring Boot, AOP auto-configuration enables proxies when the appropriate dependencies are present. When using standalone Spring Framework, configure AOP with `@EnableAspectJAutoProxy` or corresponding XML and ensure AspectJ Weaver is on the classpath.

Declare `CountedAspect` as a bean and inject `MeterRegistry`:

```java
import io.micrometer.core.aop.CountedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CountedConfiguration {
    @Bean
    CountedAspect countedAspect(MeterRegistry registry) {
        return new CountedAspect(registry);
    }
}
```

This step is mandatory for `@Counted` to be handled by Spring AOP. Simply adding the annotation to a method without registering the aspect will not create a counter. Use the Spring Boot-managed `MeterRegistry` so the counter goes into the same registry as other metrics.

## 3. Marking Methods with `@Counted`

Example of a service counting order validation attempts:

```java
import io.micrometer.core.annotation.Counted;
import org.springframework.stereotype.Service;

@Service
public class OrderValidationService {
    @Counted(
            value = "orders.validation.calls",
            description = "Number of order validation attempts",
            extraTags = {"operation", "validate"})
    public void validate(Order order) {
        if (order.items().isEmpty()) {
            throw new IllegalArgumentException("Order must contain an item");
        }
        // Other validation steps.
    }
}
```

Main attributes of `@Counted`:

| Attribute | Meaning |
| --- | --- |
| `value` | Counter name; defaults to `method.counted` |
| `description` | Description of the counter's meaning |
| `extraTags` | Array of additional key/value pairs; elements must be paired |
| `recordFailuresOnly` | If `true`, only failed invocations are recorded |

Set `value` explicitly so the metric name describes the business operation. If multiple methods share the default name `method.counted`, they may be distinguished by default class/method tags, but dashboards become harder to understand and can end up with an undesirable schema.

`extraTags` are fixed string pairs in the annotation. For example, `{"operation", "validate"}` adds the tag `operation=validate` to every call of that method. Do not put request data, user IDs, or order IDs into `extraTags`; the annotation is not the place for per-request dynamic tags.

## 4. How Is the Counter Tagged?

`CountedAspect` automatically adds tags describing the execution outcome:

| Tag | Value | Meaning |
| --- | --- | --- |
| `result` | `success` | Method completed normally |
| `result` | `failure` | Method threw an exception or completed asynchronously with an error |
| `exception` | `none` | Successful invocation, no exception |
| `exception` | Simple exception class name | Exception type causing failure |

With the common `new CountedAspect(registry)` constructor, the aspect also adds `class` and `method` tags to identify the invocation site. Any `extraTags` in the annotation are merged with these tags.

An example logical metric might be represented in Prometheus roughly as:

```text
orders_validation_calls_total{
  class="com.example.OrderValidationService",
  method="validate",
  operation="validate",
  exception="none",
  result="success"
} 12

orders_validation_calls_total{
  class="com.example.OrderValidationService",
  method="validate",
  operation="validate",
  exception="IllegalArgumentException",
  result="failure"
} 2
```

This is an illustrative format; the exported name and suffix depend on the registry and naming convention. The two series share the same metric name but differ in `result` and `exception` tag values.

When the method throws an exception, the aspect records `result=failure` and the simple exception class name, then rethrows the exception. If internal code catches the exception and returns normally, the aspect treats it as a success because it only observes the outcome of the outer invocation.

## 5. Recording All Invocations or Only Failures?

By default, `recordFailuresOnly` is `false`; the aspect records both successes and failures. This is usually the right choice when you want to calculate total calls and error rates:

```java
@Counted(
        value = "payment.authorization.calls",
        extraTags = {"operation", "authorize"})
public AuthorizationResult authorize(Payment payment) {
    // Process payment authorization.
    return gateway.authorize(payment);
}
```

If you only care about errors and do not need a counter for successes, you can set `recordFailuresOnly = true`:

```java
@Counted(
        value = "payment.authorization.failures",
        recordFailuresOnly = true,
        extraTags = {"operation", "authorize"})
public AuthorizationResult authorize(Payment payment) {
    return gateway.authorize(payment);
}
```

In this mode, successful invocations do not increment the counter; failed invocations are still recorded with `result=failure` and the corresponding `exception` tag. If you need an error rate, keep a total counter covering both success and failure or use an independent denominator. You cannot accurately compute an error rate from a `recordFailuresOnly=true` counter alone because it contains no success count.

## 6. Class-Level `@Counted`

`@Counted` can be placed on a class to apply to methods within that class:

```java
import io.micrometer.core.annotation.Counted;
import org.springframework.stereotype.Service;

@Service
@Counted(
        value = "inventory.service.calls",
        extraTags = {"component", "inventory"})
public class InventoryService {
    public void reserve(String sku) {
        // Reserve inventory.
    }

    public void release(String sku) {
        // Release inventory.
    }
}
```

Methods intercepted by the aspect use the declared counter name and are differentiated by the default `method` tag. If an individual method needs its own name or tags, you can place `@Counted` directly on that method. The aspect's pointcut avoids applying class-level advice again to a method that already has `@Counted`, preventing double counting.

Class-level annotations are convenient when every method in the class needs counting. If only certain methods are operationally meaningful, placing the annotation directly on specific methods avoids creating metrics for helper functions or unnecessary getters.

## 7. AOP Proxies Affect Where Annotations Can Be Placed

Spring AOP operates through proxies. Calls from another bean entering a Spring bean through its proxy are intercepted by the aspect. Internal calls within the same object do not go through the proxy and thus do not trigger `CountedAspect`.

A common pitfall:

```java
@Service
public class InvoiceService {
    public void createInvoice() {
        validateInvoice(); // Self-invocation: bypasses the proxy.
    }

    @Counted("invoice.validation.calls")
    public void validateInvoice() {
        // Validate invoice.
    }
}
```

If `createInvoice()` calls `validateInvoice()` via implicit `this`, that call is not intercepted by Spring AOP. You can extract the validation logic into a separate bean and inject it into `InvoiceService`, or structure the call flow explicitly through a proxy.

Other considerations:

- Place the annotation on methods of a Spring-managed bean; objects created with `new` outside the container do not have proxies.
- With JDK dynamic proxies, calls must go through methods declared on the proxy interface.
- `private` methods are not intercepted by Spring AOP proxies; `final` methods or `final` classes cannot be overridden by CGLIB subclass proxies either.
- Using `public` methods through bean proxies is the most predictable approach across proxy types.
- Do not put `@Counted` on `static` methods or constructors expecting Spring AOP to handle them like ordinary instance methods.

If metrics do not appear, verify that the method is invoked through a bean proxy before checking the registry or backend.

## 8. Handling Methods Returning `CompletionStage`

`CountedAspect` supports methods returning a `CompletionStage` such as `CompletableFuture`. For this return type, the counter is only incremented when the stage completes:

```java
import io.micrometer.core.annotation.Counted;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class ReportService {
    @Async
    @Counted("reports.generate.calls")
    public CompletableFuture<Report> generate(String reportType) {
        return CompletableFuture.supplyAsync(() -> buildReport(reportType));
    }
}
```

If the stage completes normally, the aspect records `result=success` (unless `recordFailuresOnly=true`). If the stage completes exceptionally, the aspect records `result=failure` and the exception class while preserving the exceptional state of the stage. This ensures the counter reflects the final outcome rather than merely the moment the method returned the future.

This support is specific to `CompletionStage`. Do not assume `Mono`, `Flux`, `Publisher`, or all other asynchronous types are also counted at completion time. For reactive pipelines, use Observation/reactive instrumentation or place measurements at the appropriate completion operator.

## 9. Adding Tags from Parameters with `@MeterTag`

`extraTags` works for fixed tags. If you need to derive tags from parameters or return values, Micrometer provides `@MeterTag`, though you must configure `CountedMeterTagAnnotationHandler` on `CountedAspect` with an appropriate resolver.

Example parameter annotation:

```java
import io.micrometer.core.annotation.Counted;
import io.micrometer.core.aop.MeterTag;

@Counted("catalog.lookup.calls")
public Product findProduct(@MeterTag("category") String category) {
    return catalog.find(category);
}
```

To support `@MeterTag`, call `countedAspect.setMeterTagAnnotationHandler(...)` when configuring the aspect. The handler accepts `ValueResolver` or `ValueExpressionResolver` implementations provided by the application to convert parameters into tag values. Micrometer does not enable this processing automatically just because the annotation is present.

Only convert values normalized to a bounded set into tags. For example, `category=book` or `category=electronics` may be appropriate if categories are controlled. Do not put emails, user IDs, arbitrary SKUs, query strings, or free-form data into metric tags. High-cardinality dynamic tags create many time series and increase storage costs.

If you do not have a specific need for dynamic tags, stick to fixed `extraTags` for simpler configuration and control.

## 10. Checking the Metric in Prometheus

With a Prometheus registry, counters are usually published with a `_total` suffix. You can compute the rate of successful and failed calls over a 5-minute window:

```promql
sum by (result) (
  rate(orders_validation_calls_total[5m])
)
```

Failure ratio within the same metric family:

```promql
sum(rate(orders_validation_calls_total{result="failure"}[5m]))
/
sum(rate(orders_validation_calls_total[5m]))
```

If the denominator has no data or equals 0, the expression produces no useful ratio; dashboards should handle no-data states. For a `recordFailuresOnly=true` counter, do not use that counter itself as the denominator because it only counts failures.

You do not necessarily have to create an extra `Counter` just to count invocations of a method that already has `@Timed`. However, if you need a business metric whose meaning differs from method invocation count, create a separate meter with clear naming and semantics.

## 11. Testing `CountedAspect` with a Spring Context

Tests should verify successful calls, failed calls, and that exceptions are still rethrown. The example below assumes the test application has configured the `CountedAspect` bean as shown earlier and uses `SimpleMeterRegistry`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderValidationCountedTest {
    @Autowired
    OrderValidationService service;

    @Autowired
    MeterRegistry registry;

    @Test
    void countsSuccessfulAndFailedCalls() {
        service.validate(new Order(List.of(new OrderItem("sku-1"))));

        assertThat(registry.get("orders.validation.calls")
                .tag("class", OrderValidationService.class.getName())
                .tag("method", "validate")
                .tag("operation", "validate")
                .tag("exception", "none")
                .tag("result", "success")
                .counter()
                .count()).isEqualTo(1.0);

        assertThatThrownBy(() -> service.validate(new Order(List.of())))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(registry.get("orders.validation.calls")
                .tag("class", OrderValidationService.class.getName())
                .tag("method", "validate")
                .tag("operation", "validate")
                .tag("exception", "IllegalArgumentException")
                .tag("result", "failure")
                .counter()
                .count()).isEqualTo(1.0);
    }
}
```

`Order`, `OrderItem`, and `OrderValidationService` are illustrative domain types; substitute your application's types. Tests must invoke the Spring-injected service rather than instantiating the service with `new`, otherwise the AOP proxy will not run. When using `SimpleMeterRegistry` in tests, provide it via test configuration so you can assert without an external backend.

Additional checks to include:

- Methods without `@Counted` do not unintentionally create counters.
- `recordFailuresOnly=true` does not increment on success but does increment on failure.
- Internal calls within the same bean are not assumed to be intercepted.
- With `CompletableFuture`, the counter only increments after the stage completes.
- The set of tag keys stays consistent and tag values do not grow cardinality unexpectedly.

## 12. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Adding `@Counted` but seeing no counter | `CountedAspect` not registered or missing AOP proxy | Add AOP starter and declare the aspect bean |
| Aspect created but annotation still does not run | Method not called through Spring proxy | Call via injected bean or extract a service |
| Counter only records success | Code catches exceptions internally and does not throw | Place the counting boundary on a method reflecting the true outcome |
| Only failures appear, no successes | `recordFailuresOnly=true` | Switch back to `false` if total calls and error rates are needed |
| One call increments two counters | Duplicate aspect registration or multiple proxy layers handling it | Inspect bean configuration and AOP advisors |
| Missing parameter tags | `CountedMeterTagAnnotationHandler` not configured | Configure handler and resolver for `@MeterTag` |
| Metric generates too many series | Free-form values used as tags | Normalize tag values to a bounded vocabulary |
| Expecting count when `CompletableFuture` is created | Confusing future return time with completion time | Let the aspect handle `CompletionStage` or instrument reactive with appropriate tools |
| Using `@Counted` to measure latency | Counters only count executions | Use `@Timed` or Observation for duration |
| Using a meta-annotation containing `@Counted` | `CountedAspect` does not support meta-annotations | Apply `@Counted` directly or implement a custom aspect |

## 13. Adoption Workflow

When adding `@Counted` to a service, follow these steps:

1. Identify the method or class that meaningfully needs counting.
2. Add `spring-boot-starter-aop` and verify `micrometer-core` is on the runtime classpath.
3. Register a `CountedAspect` bean receiving the Spring-managed `MeterRegistry`.
4. Place `@Counted` directly on the method or class; declare a clear metric name.
5. Choose `recordFailuresOnly` according to dashboard and alert goals.
6. Use `extraTags` or `@MeterTag` only with low-cardinality vocabularies.
7. Ensure calls pass through the Spring proxy; avoid self-invocation and manually constructed objects.
8. Test success, failure, async completion, and tag schema.
9. Check the metrics endpoint or backend to confirm the counter is exported and queried properly.

`@Counted` separates invocation counting from business code, and `CountedAspect` connects the annotation to `MeterRegistry` via AOP. When the aspect is configured properly, methods are called through proxies, and tags are controlled, the application can consistently track success and failure counts. Use `Timer` or Observation when the goal is measuring latency, as counters do not carry duration information.

## References

- [Micrometer 1.18: Counters and @Counted](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Counted Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/annotation/Counted.html)
- [CountedAspect Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/aop/CountedAspect.html)
- [Spring Boot: AOP auto-configuration](https://docs.spring.io/spring-boot/reference/features/aop.html)
