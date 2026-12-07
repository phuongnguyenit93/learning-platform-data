# Preventing Duplicate Measurements When the Framework Already Observes an Operation

Spring Boot and Micrometer can automatically observe many operations such as server-side HTTP requests. Applications can also add instrumentation via annotations like `@Timed`, `@Counted`, or `@Observed` and their corresponding AOP aspects. If both layers measure the same event for the same purpose, data may be recorded twice or dashboards may sum two meters describing the exact same set of events.

To avoid duplication, before adding an annotation you must determine what the framework already observes, where the start/end boundaries lie, and what question the new metric will answer. An HTTP request and a payment operation inside that request can be measured separately because they have different boundaries. However, if the goal is solely to count total HTTP requests, do not use both the framework's automatic meter and an extra `@Counted` annotation or `increment()` call for that same request.

## Two Types of Duplication to Distinguish

Duplicate instrumentation can happen in two ways:

1. **Recording the same event multiple times:** a single completed request increments two counters with the same meaning—for instance, the built-in HTTP observation already counts the request while the controller also calls `Counter.increment()` for the same request.
2. **Overlapping measurements on the same boundary:** two differently named meters both measure total HTTP request duration, such as `http.server.requests` and a `@Timed` placed on the controller. Both meters may be technically valid, yet if a dashboard sums their counts or compares them as two independent request groups, the results are misinterpreted.

Not every meter along the same execution flow is a duplicate. An HTTP observation can measure the entire request, while a separate `Timer` measures the call to a payment provider. These two measurements provide complementary perspectives when named, tagged, and interpreted according to their true scope.

| Scenario | Assessment | Resolution |
|---|---|---|
| Built-in HTTP timer and `@Timed` both placed on a controller to measure full request time | Overlapping boundaries | Keep the built-in HTTP timer; remove the redundant annotation |
| Built-in HTTP observation and `@Counted` on a controller both counting requests | Same event counted in two meters | Choose a single source for request counts |
| `@Observed` and `@Timed` wrapping the same service method for the same latency goal | Two instrumentations observing one method | Pick one mechanism or separate goals and metric names |
| HTTP timer and a `Timer` specifically for calling a payment provider | Different boundaries | Keep both, with distinct names and interpretations |
| `@Counted` and `Counter.increment()` both running in one method for the same event | Likely double-counted | Keep only the annotation or manual update |

## The Framework Already Automatically Observes HTTP Requests

When a Spring Boot application uses Actuator and a supported web stack, Spring Boot integrates Observation to measure server-side requests. With a Micrometer metrics registry, that observation typically creates the `http.server.requests` `Timer` meter.

This meter already records duration and completed request counts along with dimensions such as method, URI template, status, and outcome. The exact tag set depends on the Spring Boot version and web stack. You can inspect it at `/actuator/metrics/http.server.requests` or your backend's exposition endpoint.

Therefore, a controller like the following usually does not need an added `@Timed` just to measure HTTP duration:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public OrderResponse get(@PathVariable String id) {
        return orders.find(id);
    }
}
~~~

The built-in observation wraps the request at the web layer. Adding `@Timed` to `get(...)` causes an aspect to create an extra timer for the controller method. The two timers may have different names and avoid a `Meter.Id` collision, yet they measure nearly identical intervals. When dashboards add the counts of both or treat them as two kinds of requests, figures are effectively doubled in interpretation.

If your goal is measuring only the business processing time of `OrderService`, place instrumentation on the service method with its own name and interpret it as internal processing time. Do not add that business timer to the HTTP timer to compute total requests.

## Distinguishing `Observation`, `Timed`, and `Counted`

Each annotation mechanism serves a distinct role:

| Mechanism | Purpose | Things to Note |
|---|---|---|
| Built-in HTTP Observation | Automatically observes server-side request lifecycle | Already includes timer and HTTP tags on supported web stacks |
| `@Observed` | Creates an `Observation` around a method or operation | Can feed metrics and tracing via `ObservationHandler` |
| `@Timed` | Records method duration | Requires `TimedAspect` to be registered when using AOP annotations |
| `@Counted` | Counts method invocations | Requires `CountedAspect`; avoid recounting the same event with a manual `Counter` |
| `Timer`/`Counter` API | Manual recording at a business point | Best when exact boundaries and recording conditions are needed |

`@Observed` is not merely another `Timer`. It creates an `Observation`, which can be handled by multiple handlers such as metrics and tracing. When `ObservationRegistry` is configured with a metrics handler, the `Observation` can produce a meter for the operation. If `@Observed` and `@Timed` wrap the same method, `TimedAspect` creates an additional separate timer covering almost the same interval. For the same latency goal, pick one mechanism. If you need to measure a sub-section, keep `@Observed` on the outer method and use `Timer.record(...)` around the inner section.

Annotations do not work merely by being present on a method. The corresponding aspects must be configured and the method must be called through an AOP proxy. Check your application configuration and Micrometer/Spring Boot version before assuming annotations are being processed.

## Choosing One Source of Truth for HTTP Requests

If built-in HTTP observation already supplies request count, latency, status, and URI template, HTTP dashboards should use this source as the canonical metric. There is no need to add `@Counted` on controllers to count requests again.

Example of what not to add:

~~~java
import java.util.List;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {
    private final Counter requests;
    private final OrderService orderService;

    public OrderController(MeterRegistry registry, OrderService orderService) {
        this.requests = registry.counter("http.requests");
        this.orderService = orderService;
    }

    @GetMapping("/orders")
    public List<OrderResponse> list() {
        requests.increment();
        return orderService.findAll();
    }
}
~~~

The snippet above only counts requests entering `list()`, whereas the built-in HTTP timer already counts requests at the web layer. If a dashboard sums `http.server.requests` and `http.requests`, the same request appears in both groups. Moreover, if the method throws an exception before returning, the `Counter` has still been incremented even though the request may be classified as an error; that might fit an attempt metric, not a success metric.

Instead, use `http.server.requests` for overall request volume. If you need to measure how often the list-search business operation executes, choose a clear business name like `orders.search.executions` and define it as use-case invocations, which may differ from HTTP requests due to internal retries or multiple callers.

## Measuring Business Sub-Operations with Separate Metrics

An HTTP request can invoke multiple components. Measuring a payment operation separately helps isolate whether latency originates in application logic or a dependency:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {
    private final Timer paymentTimer;
    private final PaymentGateway gateway;

    public PaymentService(MeterRegistry registry, PaymentGateway gateway) {
        this.gateway = gateway;
        this.paymentTimer = Timer.builder("checkout.payment.duration")
                .description("Duration of payment gateway call")
                .tag("operation", "authorize")
                .register(registry);
    }

    public PaymentResult authorize(PaymentRequest request) {
        return paymentTimer.record(() -> gateway.authorize(request));
    }
}
~~~

In this case, `http.server.requests` measures the entire request, while `checkout.payment.duration` measures only the `gateway.authorize(...)` call. Both timers can coexist because they cover different scopes. Dashboards should place them side-by-side for comparison rather than summing counts or durations as if they were two independent requests.

The `operation` tag in the example has a fixed value set. Do not use `orderId`, `customerId`, `requestId`, or parameterized gateway URLs as tags.

## Avoiding Double Counting Between `@Counted` and `Counter.increment()`

If using `@Counted`, `CountedAspect` records method invocations per the annotation configuration. Do not add a `Counter.increment()` inside the same method for that exact same event.

Annotation example:

~~~java
import io.micrometer.core.annotation.Counted;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    @Counted(value = "inventory.reservation.calls",
             description = "Number of inventory reservation use-case calls")
    public Reservation reserve(ReservationCommand command) {
        return reservationRepository.reserve(command);
    }
}
~~~

If `CountedAspect` is registered, every call passing through the proxy is counted. Do not simultaneously write:

~~~java
public Reservation reserve(ReservationCommand command) {
    reservationCalls.increment();
    return reservationRepository.reserve(command);
}
~~~

with the same meaning on the same execution path. Choose the annotation when applying a counting policy at a method boundary; choose the `Counter` API when you need precise control over which branch is counted, such as counting only after commit or only successful outcomes.

Specifically, clarify whether an annotation counts attempts or successes. `@Counted` on a method typically reflects invocations observed by the aspect, without knowing whether a business transaction committed. If you need to count post-commit successes, place `increment()` in an `AFTER_COMMIT` event/listener or update the counter under controlled business logic.

## Avoiding Wrapping the Same Method with Both `@Observed` and `@Timed`

The following example can create two timing measurements wrapping the same method:

~~~java
import io.micrometer.core.annotation.Timed;
import io.micrometer.observation.annotation.Observed;
import org.springframework.stereotype.Service;

@Service
public class ReportService {
    @Observed(name = "reports.generate")
    @Timed(value = "reports.generate.duration")
    public Report generate(ReportRequest request) {
        return reportGenerator.generate(request);
    }
}
~~~

If both `ObservedAspect` and `TimedAspect` are active, the method can be observed by both aspects. Because the meter names differ, the registry stores both, yet both durations reflect almost the entirety of `generate(...)`. If the goal is latency metrics and traces for the same operation, `@Observed` paired with an `ObservationRegistry` configured with metrics/tracing handlers is usually enough; there is no need to add `@Timed` for the same scope.

If you want a `Timer` for a sub-section inside the method, place it on a child method or use `Timer.record(...)` around that specific block with a name reflecting its boundary. Do not stack annotations on the same method just to produce a duplicate copy of latency.

## Configuring Aspects Intentionally

Micrometer provides aspects for several annotations. In a Spring AOP application, register the corresponding beans without creating multiple aspect beans for the same annotation:

If the project lacks Spring AOP infrastructure, add the starter:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-aop")
}
~~~

~~~java
import io.micrometer.core.aop.CountedAspect;
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.aop.ObservedAspect;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsAopConfiguration {
    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }

    @Bean
    CountedAspect countedAspect(MeterRegistry registry) {
        return new CountedAspect(registry);
    }

    @Bean
    ObservedAspect observedAspect(ObservationRegistry observationRegistry) {
        return new ObservedAspect(observationRegistry);
    }
}
~~~

The configuration above is only an example for applications genuinely using all three annotations. If you only use `@Observed`, do not create `TimedAspect` and `CountedAspect`. If you only use `@Timed`, register only `TimedAspect`. Spring Boot may auto-configure some components depending on version and dependencies; inspect the `ApplicationContext` to avoid declaring an aspect that already exists.

With Spring AOP proxies, add `spring-boot-starter-aop` if the project lacks AOP infrastructure. Proxy-based AOP normally intercepts only calls passing through the proxy. Calling an annotated method from another method within the same object (self-invocation) can bypass the aspect. `private` or `final` methods also carry proxy limitations depending on proxy type. These are typically why an annotation fails to record; do not try to fix it by adding a second annotation or aspect.

## Placing Annotations at the Right Boundaries

A practical rule is choosing one owning layer for each type of measurement:

| Boundary | Preferred Measurement Source | Example |
|---|---|---|
| Entire HTTP request | Built-in server Observation | `http.server.requests` |
| Independent business operation | `@Observed` or `Timer` API | `checkout.payment` |
| Use-case invocation count | `@Counted` or `Counter` API | `inventory.reservation.calls` |
| Dependency call duration | `Timer` API or annotation on dedicated gateway method | `payment.gateway.duration` |
| Active running tasks | `LongTaskTimer` | `reports.generation.active` |
| Success after transaction commit | `Counter` API at commit point | `orders.created` |

Do not mechanically annotate controller, service, repository, and client layers for the same metric. Each layer can have its own measurement, provided names and descriptions state clearly what that layer measures.

For annotations on interfaces versus implementations, verify how aspects/proxies read annotations under your version's rules. The safe approach is placing annotations on implementation methods proxied by Spring and writing integration tests verifying the meter is actually created.

## Testing Measurement Counts to Catch Duplication

Unit tests with `SimpleMeterRegistry` help verify manual `Counter` or `Timer` API calls. To test AOP annotations, initialize a Spring context with the aspect and call the bean through its proxy. Example with `@Counted`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CountedServiceTest {
    @Autowired
    InventoryService inventoryService;

    @Autowired
    MeterRegistry registry;

    @Test
    void oneInvocationCreatesOneCountObservation() {
        Counter before = registry.find("inventory.reservation.calls").counter();
        double initialCount = before == null ? 0.0 : before.count();

        inventoryService.reserve(new ReservationCommand("sku-1", 1));

        Counter counter = registry.find("inventory.reservation.calls")
                .counter();

        assertThat(counter).isNotNull();
        assertThat(counter.count()).isEqualTo(initialCount + 1.0);
    }
}
~~~

This test assumes no background or concurrent invocations occur during measurement. Because Spring test contexts can be shared across tests, capturing the initial count and comparing deltas avoids dependence on absolute counter values.

To detect duplication between built-in HTTP observation and annotations, invoke the endpoint over real HTTP and verify:

1. The `http.server.requests` count increments by exactly one per request.
2. No extra meter with the same meaning appears from redundant annotations—or if one exists, it is clearly identified as a metric for a different boundary.
3. Dashboards do not sum request-wide meters with method-level meters into an artificial total.

AOP tests should also check self-invocation if code calls annotated methods internally. Test both success and exception paths to confirm whether the annotation counts every invocation or only successful outcomes per aspect configuration.

## Diagnosing Doubled Metrics

When a dashboard shows doubled counts or latency, check in order:

1. Find meter names and all tags to see whether there is one series or multiple series.
2. Search for manual recording calls like `increment()`, `record(...)`, and annotations along the same call path.
3. Check which Observations or built-in meters the framework creates automatically.
4. Check whether `TimedAspect`, `CountedAspect`, or `ObservedAspect` beans are registered twice.
5. Check whether a single method is wrapped by multiple aspects or decorators.
6. Compare timing boundaries: HTTP request, service method, repository call, or dependency call.
7. Check whether dashboards are summing differently named meters covering the same set of events.
8. Write a test confirming that one business event creates the expected number of observations.

When a meter with the same name and tags is registered multiple times, Micrometer typically returns the existing meter from the registry; re-registering with a builder does not create an independent time series. Double counting usually comes from multiple code paths updating the meter or differently named meters describing the same event.

## Common Mistakes

| Symptom | Common Cause | Fix |
|---|---|---|
| HTTP request count exceeds actual traffic | Built-in HTTP metric and `@Counted`/manual `Counter` both count requests | Use built-in HTTP meter as canonical source |
| Controller latency matches HTTP latency but shows two series | `@Timed` overlaps server Observation | Remove `@Timed` if it has no distinct goal |
| `@Timed` produces no meter | Missing `TimedAspect` or method bypasses proxy | Check aspect bean and proxy call path |
| `@Counted` increments twice | `CountedAspect` and `increment()` both record one event | Pick one recording mechanism |
| `@Observed` and `@Timed` emit two similar durations | Two aspects wrap the same method | Pick `Observation` or `Timer` for the same boundary |
| Annotation fails when called within the same class | Self-invocation bypasses Spring proxy | Extract bean or invoke through a proxy |
| Metric counts attempts while dashboard labels them successes | Annotation counts method calls, not transaction commits | Rename/redefine or record `Counter` after commit |
| Differently named meters summed in one panel | Dashboard merges distinct scopes | Group by boundary and sum only compatible metrics |

## Implementation Checklist

- [ ] Checked whether the framework already automatically creates an Observation or meter for the operation.
- [ ] Each event has one authoritative source for overall counting.
- [ ] `@Counted` and `Counter.increment()` are not both counting the same event.
- [ ] `@Timed` does not overlap built-in HTTP timers with the same objective.
- [ ] The same method is not wrapped in both `@Observed` and `@Timed` unless both serve distinct goals.
- [ ] Sub-operation metrics have distinct names and boundaries from request-level metrics.
- [ ] Required aspects are registered exactly once and AOP proxies actually intercept calls.
- [ ] Self-invocation, method visibility, and proxy types have been accounted for.
- [ ] Annotation tags have low cardinality and contain no per-request IDs.
- [ ] Integration tests verify one invocation produces the expected number of observations.
- [ ] Dashboards do not sum meters of different scopes as if they were the same event set.

Preventing duplicate measurements starts by mapping the boundaries already observed by the framework. Keep built-in instrumentation for overall operations, add annotations or manual APIs only when measuring a distinct operation, and test the observation count per event. When metric names accurately reflect their boundaries, data can be compared without double counting or misinterpretation.
