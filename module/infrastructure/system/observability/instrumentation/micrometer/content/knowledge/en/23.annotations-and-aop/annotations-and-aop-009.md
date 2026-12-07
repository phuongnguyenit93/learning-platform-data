# Asynchronous and Reactive Support Limits of Each Aspect

Micrometer provides aspects for the **@Timed**, **@Counted**, and **@Observed** annotations to automatically record durations, execution counts, or Observations around a method. For synchronous methods, an aspect can start measuring before invoking the method and finish when the method returns or throws an exception. For asynchronous methods, the moment the method returns is not necessarily when the work finishes. Therefore, you must understand which return types each aspect recognizes.

Among Micrometer's standard aspects, **CompletionStage** is the explicitly supported asynchronous type: the `Timer`, `Counter`, or `Observation` finishes when the stage completes normally or exceptionally. Plain **Future**, Reactor **Mono**/**Flux**, and Kotlin **suspend** do not automatically share those same semantics. If an aspect only measures when a method creates a publisher or returns an unrecognized future, the numbers will reflect method invocation time rather than actual processing time.

This lesson belongs to the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module and focuses on the asynchronous and reactive limitations of **TimedAspect**, **CountedAspect**, and **ObservedAspect**. It also guides you on instrumenting the right lifecycle, avoiding under-measurement or miscounting, and testing completion, error, and cancellation behavior.

## 1. Why Does the Return Type Determine When Measurement Ends?

Consider a method that immediately returns an object representing work that will run later:

~~~java
public CompletableFuture<Order> loadOrder(String id) {
    return CompletableFuture.supplyAsync(() -> repository.load(id));
}
~~~

`loadOrder()` may return just a few milliseconds after starting, while the repository query takes hundreds of milliseconds. If the aspect stops the `Timer` as soon as the method returns, metrics will only reflect creating and returning the future, not loading the order.

To measure accurately, the aspect needs to know that the returned object has an unfinished lifecycle and a way to register a callback when that lifecycle completes. **CompletionStage** provides the `whenComplete()` callback, allowing Micrometer to stop the measurement at completion time. Standard aspects inspect the method's declared return type to decide whether to wait for the stage.

This is the difference between two milestones:

- **Method return**: method code has returned the object representing the work.
- **Async completion**: the work has succeeded, failed, or terminated according to a supported lifecycle.

Not every type representing asynchronous work provides a completion API compatible with Micrometer's aspects.

## 2. `CompletionStage` Is Supported by All Three Aspects

Current standard aspects handle `CompletionStage` as follows:

| Aspect | Purpose | When Method Returns `CompletionStage` |
|---|---|---|
| `TimedAspect` | Records duration with `Timer` or `LongTaskTimer` | Stops `Timer` when stage completes; async errors recorded with `exception` tag |
| `CountedAspect` | Counts executions and outcomes | Increments `Counter` when stage completes; failed stages classified as failure |
| `ObservedAspect` | Creates `Observation` connecting metrics, tracing, or other handlers | Stops `Observation` when stage completes; errors recorded on `Observation` |

`CompletableFuture` implements `CompletionStage`, so it is supported. The declared return type also matters: declare `CompletionStage<T>` or `CompletableFuture<T>` directly. If a method declares `Future<T>` yet returns a `CompletableFuture` at runtime, the aspect will not necessarily recognize it because it checks the method's return type.

### Example of `@Timed` with `@Async`

~~~java
import java.util.concurrent.CompletableFuture;

import io.micrometer.core.annotation.Timed;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class InvoiceService {

    @Async
    @Timed(value = "invoice.generate")
    public CompletableFuture<Invoice> generate(String orderId) {
        Invoice invoice = createInvoice(orderId);
        return CompletableFuture.completedFuture(invoice);
    }

    private Invoice createInvoice(String orderId) {
        // Generate invoice or call external service.
        return new Invoice(orderId);
    }
}
~~~

With a supported return type, the `Timer` is recorded when the `CompletableFuture` completes, including exceptional completions. Duration covers the wait from start until stage completion, not just the time to run the future-creation code.

In a Spring application, `@Async` must be enabled and the method must be called through a Spring proxy. If the method returns `void`, the caller receives no `CompletionStage` for the aspect to await. In that case, do not assume an outer `Timer` will measure until background work finishes; return a `CompletableFuture`/`CompletionStage` or instrument directly inside the task.

## 3. Configuring Aspects in Spring

When configuring Micrometer aspects manually, register the beans as follows:

~~~java
import io.micrometer.core.aop.CountedAspect;
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.aop.ObservedAspect;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsAspectConfiguration {

    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }

    @Bean
    CountedAspect countedAspect(MeterRegistry registry) {
        return new CountedAspect(registry);
    }

    @Bean
    ObservedAspect observedAspect(ObservationRegistry registry) {
        return new ObservedAspect(registry);
    }
}
~~~

These aspects require AOP to be enabled and target objects to be called through proxies or an appropriate weaving mechanism. Merely putting an annotation on a method does not guarantee the aspect runs. Micrometer Spring Boot does not automatically apply `@Timed` to arbitrary service methods; you can register `TimedAspect`/`CountedAspect` explicitly as shown. Spring Boot versions supporting annotation scanning can also enable `management.observations.annotations.enabled=true` along with the appropriate AOP dependency; check documentation for your exact version to avoid configuring both instrumentation paths.

Do not unintentionally enable multiple instrumentation mechanisms on the same method. For instance, an HTTP controller may already be auto-instrumented by Spring Boot; adding `@Observed` or `@Timed` plus a separate aspect can produce duplicate Observations or `Timer` metrics. Choose one owner responsible for measuring each business boundary.

## 4. Specific Limitations of `@Timed` and `TimedAspect`

`TimedAspect` measures synchronous methods from initial interception until method exit. For methods returning `CompletionStage`, the aspect attaches a callback to stop the `Timer` when the stage completes. It does not automatically track every kind of async handle.

Cases to watch out for:

- Methods returning `CompletableFuture<T>` or `CompletionStage<T>`: the aspect can wait for completion.
- Methods returning plain `Future<T>`: no `whenComplete()` callback exists in the `CompletionStage` contract; the aspect has no equivalent completion-waiting semantics.
- Methods returning `Mono<T>` or `Flux<T>`: publishers are typically lazy; the method returns the publisher before subscription and data processing begin. `TimedAspect` measures publisher creation, not the entire stream.
- Methods returning `void` while submitting work to an executor: the aspect can only measure the scope of the method it intercepts; it cannot infer when the background task finishes.

With `@Timed(longTask = true)`, the aspect uses a `LongTaskTimer` yet still needs to know which lifecycle marks completion. `LongTaskTimer` does not resolve return-type limitations by itself; for `CompletionStage`, it stops when the stage completes, while `Publisher` still needs dedicated reactive instrumentation.

## 5. Specific Limitations of `@Counted` and `CountedAspect`

`CountedAspect` counts execution outcomes. By default, the aspect records both successes and failures. You can configure `recordFailuresOnly = true` if you only care about error counts.

~~~java
import io.micrometer.core.annotation.Counted;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    @Counted(value = "payment.authorize")
    public AuthorizationResult authorize(PaymentRequest request) {
        return gateway.authorize(request);
    }

    @Counted(
            value = "payment.reconciliation",
            recordFailuresOnly = true
    )
    public void reconcile(String batchId) {
        reconciliationJob.run(batchId);
    }
}
~~~

For synchronous methods, the aspect records when the method returns or throws an exception. For `CompletionStage`, it waits until the stage completes before incrementing the `Counter`; exceptional results are classified as failures. This makes counts reflect the final outcome of asynchronous work.

For `Mono` or `Flux`, the method may return a publisher successfully before any subscription happens. `CountedAspect` does not wait for the publisher to complete or error. In that case, the `Counter` may count how many times the pipeline was constructed rather than how many times it was subscribed to, completed, or failed. These are different questions and require separate meters if both matter.

If you want to count subscriptions or stream outcomes, place a `Counter` inside the reactive pipeline using appropriate operators, or use `reactor-core-micrometer` to instrument the stream.

## 6. Specific Limitations of `@Observed` and `ObservedAspect`

`@Observed` creates an `Observation`. Depending on registered `ObservationHandler` instances, an `Observation` can produce a `Timer`, spans, logs, or multiple signals simultaneously.

For methods returning `CompletionStage`, `ObservedAspect` keeps the `Observation` open until the stage completes and marks an error if it completes exceptionally. However, the current `Observation` scope is only opened around the initial method call; keeping the `Observation` alive does not mean a `ThreadLocal` context is automatically opened on whichever thread completes the stage.

Example:

~~~java
import java.util.concurrent.CompletableFuture;

import io.micrometer.observation.annotation.Observed;
import org.springframework.stereotype.Service;

@Service
public class RiskService {

    @Observed(
            name = "risk.assessment",
            contextualName = "risk-assessment"
    )
    public CompletableFuture<RiskResult> assess(Transaction transaction) {
        return CompletableFuture.supplyAsync(
                () -> runRiskRules(transaction)
        );
    }

    private RiskResult runRiskRules(Transaction transaction) {
        return new RiskResult();
    }
}
~~~

The `Observation` can be stopped when the future completes. If code inside `supplyAsync()` needs access to trace or `Observation` context, you must configure context propagation suited to your executor/tracing stack. Do not assume the calling thread's scope automatically exists inside worker threads.

With `Publisher`, `ObservedAspect` likewise does not keep the `Observation` open until `onComplete()`, `onError()`, or cancellation. The method returns `Mono`/`Flux` as soon as the pipeline is assembled; the aspect closes the `Observation` around that call. Use Reactor-specific `Observation` support or place the `Observation` lifecycle inside the pipeline if you want to measure full reactive duration.

## 7. `Future`, `CompletionStage`, and `Publisher` Are Not Equivalent

| Return Type | Standard Completion Callback? | Standard Aspect Waits Automatically? | Recommended Approach |
|---|---|---|---|
| Synchronous types (`T`, `void`) | Not needed | Yes, until method returns/throws | Use standard aspect |
| `CompletionStage<T>` | Has `whenComplete()` | Yes | Well suited for `@Timed`, `@Counted`, `@Observed` |
| `CompletableFuture<T>` | Yes, implements `CompletionStage` | Yes | Supported as `CompletionStage` |
| Plain `Future<T>` | No callback in interface | No | Attach callback on concrete implementation or instrument inside task |
| Reactor `Mono<T>` / `Flux<T>` | Has `Publisher` lifecycle signals | No | Use Reactor Micrometer or operators |
| RxJava `Single` / `Observable` | Has library-specific callbacks | No | Use RxJava integration/operators |
| Kotlin `suspend` | Not declared as `CompletionStage` | Cannot assume | Use framework coroutine support or instrument inside coroutine |

The key point is that aspects inspect the return types they understand; they cannot infer lifecycle semantics across arbitrary asynchronous libraries. Just because a type completes in the future does not make it compatible with `CompletionStage`.

## 8. Why Do `Mono` and `Flux` Need Measurement on the Subscription Lifecycle?

Reactor uses a lazy model. Calling a service method returning `Mono` usually just constructs a pipeline. Actual work starts when a subscriber subscribes and ends when the stream emits a terminal signal: complete, error, or cancel.

~~~java
public Mono<Order> findOrder(String id) {
    return repository.findById(id)
            .map(this::enrich);
}
~~~

If you place `@Timed` on the method above and use `TimedAspect`, the measured duration may only cover pipeline construction. It excludes the database query and operators executing after subscription.

Lifecycle to observe:

~~~text
Method call
   |
   v
Build Mono/Flux -------------------> return Publisher
                                         |
                                      subscribe
                                         |
                                   execute operators
                                         |
                       +-----------------+-----------------+
                       |                 |                 |
                    complete           error             cancel
                       |                 |                 |
                       +--------- end of lifecycle --------+
~~~

Reactive instrumentation must hook into subscription to measure actual processing duration while properly handling complete, error, and cancel.

## 9. Using `reactor-core-micrometer` for Reactive Pipelines

Reactor provides the `reactor-core-micrometer` module with the `Micrometer.metrics()` and `Micrometer.observation()` operators. Add the dependency compatible with your Reactor version and supply the appropriate registry.

Example recording metrics for a `Flux`:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Micrometer;

import io.micrometer.core.instrument.MeterRegistry;

public class EventStreamMetrics {
    private final MeterRegistry registry;

    public EventStreamMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Flux<Event> observe(Flux<Event> source) {
        return source
                .name("events.process")
                .tag("source", "kafka")
                .tap(Micrometer.metrics(registry));
    }
}
~~~

`name()` sets the pipeline's metric prefix; `tag()` adds low-cardinality classification dimensions; `tap(Micrometer.metrics(registry))` attaches a metrics collection listener to the stream's lifecycle.

If you need an `Observation` instead of only metrics:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Micrometer;

import io.micrometer.observation.ObservationRegistry;

public class EventStreamObservation {
    private final ObservationRegistry observationRegistry;

    public EventStreamObservation(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public Flux<Event> observe(Flux<Event> source) {
        return source
                .name("events.process")
                .tap(Micrometer.observation(observationRegistry));
    }
}
~~~

The `Observation` can be turned into metrics, traces, or other handlers depending on registry configuration. This is the reactive-layer integration rather than expecting `ObservedAspect` to understand `Publisher`.

## 10. Measuring `Mono` or `Flux` Manually with `Timer.Sample` and `doFinally`

When you need custom metrics or tags depending on the terminal signal, place the `Timer` directly inside the pipeline. Use `Mono.defer()` to start a sample per subscription; starting a sample during pipeline assembly can mistakenly include pre-subscription wait time.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.Timer.Sample;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

public class CatalogMetrics {
    private final MeterRegistry registry;
    private final ReactiveCrudRepository<Product, String> repository;
    private final Timer successTimer;
    private final Timer errorTimer;
    private final Timer cancelledTimer;

    public CatalogMetrics(
            MeterRegistry registry,
            ReactiveCrudRepository<Product, String> repository) {
        this.registry = registry;
        this.repository = repository;
        this.successTimer = registry.timer(
                "catalog.lookup", "outcome", "success");
        this.errorTimer = registry.timer(
                "catalog.lookup", "outcome", "error");
        this.cancelledTimer = registry.timer(
                "catalog.lookup", "outcome", "cancelled");
    }

    public Mono<Product> lookup(String id) {
        return Mono.defer(() -> {
            Sample sample = Timer.start(registry);

            return repository.findById(id)
                    .doFinally(signal -> sample.stop(timerFor(signal)));
        });
    }

    private Timer timerFor(SignalType signal) {
        return switch (signal) {
            case ON_COMPLETE -> successTimer;
            case ON_ERROR -> errorTimer;
            case CANCEL -> cancelledTimer;
            default -> cancelledTimer;
        };
    }
}
~~~

This example uses `doFinally()` to stop the sample for complete, error, and cancel. In production code, you can simplify terminal signals or use tags with a fixed set of values. Do not use exception messages, request IDs, or user IDs as tags.

With `Flux`, this approach measures the entire subscription. If you need to measure per item or per downstream call, place the `Timer` on the corresponding operator. Placing instrumentation before or after `retry()` also changes the meaning:

- Instrumenting inside the retried region: each attempt gets its own measurement.
- Instrumenting outside the entire retry region: a single measurement covers the total duration across attempts and retry backoff delays.

Choose the placement based on the operational question you need to answer.

## 11. Cancellation and Errors Must Be Accounted for Separately

A reactive stream can end in several ways:

- Complete: stream finishes normally.
- Error: stream ends due to an exception.
- Cancel: subscriber cancels consumption before the stream completes.

If you only hook `doOnSuccess` or `doOnComplete`, you can miss errors or cancellations. `doFinally()` receives the terminal signal for all three cases and is generally suitable for ending the overall `Timer`.

Cancellation is not necessarily an application error. For example, a client closing a connection or a user leaving a page can cancel the stream. Keep a separate `outcome` so dashboards do not lump cancellations into `success` or `error` when the two have different operational meanings.

With `CompletionStage`, cancellation typically surfaces as an exceptional/cancelled stage state and is handled by the completion callback as a completion with an error. If you need to distinguish cancellation from ordinary exceptions, inspect the exception and design an appropriate `outcome` tag.

## 12. Kotlin Coroutines and Other Async Types

Kotlin `suspend` functions are not declared to return `CompletionStage`. In JVM bytecode, coroutines use `Continuation` and a state machine; the underlying method may return before the coroutine finishes. Therefore, do not assume `TimedAspect`, `CountedAspect`, or `ObservedAspect` will keep measuring until the coroutine completes.

For coroutines, choose a framework integration that supports coroutines and context propagation, or instrument directly inside the coroutine using an appropriate API. Ensure measurements end inside `finally` so errors and cancellations are included.

Similarly, RxJava `Single`, `Maybe`, `Observable`, and other reactive types have their own lifecycles. Choose library operators or bridges to measure subscribe, completion, error, and cancellation/disposal. Do not force these types through a `CompletionStage` adapter just to make an aspect recognize them.

## 13. AOP Proxying Is Also an Independent Limitation

Even when the return type is supported, an aspect only runs if the call passes through a proxy or is woven with AspectJ.

Common cases where annotations have no effect:

- One method in an object calls another method on the same object directly (self-invocation), bypassing the Spring proxy.
- Objects are instantiated with `new` instead of being managed by Spring.
- AOP dependencies or aspect beans are not configured.
- The proxy type cannot intercept the method/class due to visibility or `final` modifiers.
- The method is already auto-instrumented by the framework and is instrumented a second time by the aspect.

Therefore, when metrics are missing, check both layers: whether the aspect intercepts the method and whether the aspect understands the return type's lifecycle. These are distinct issues requiring different fixes.

## 14. Testing Async and Reactive Lifecycles Properly

Do not merely check that a method returns a future or publisher and assume the `Timer` measured accurately. Tests must check before and after completion.

### Testing `CompletionStage`

Create an incomplete future to verify that the `Timer`/`Counter`/`Observation` has not recorded a final result before the stage completes:

~~~java
CompletableFuture<String> pending = new CompletableFuture<>();

CompletableFuture<String> result = service.processAsync(pending);

assertThat(timer.count()).isZero();

pending.complete("done");

assertThat(result.join()).isEqualTo("done");
assertThat(timer.count()).isEqualTo(1);
~~~

This illustrates the testing idea; `service` must be invoked through a proxy with `TimedAspect`, and `timer` must be the corresponding meter. Add an exceptional completion test to confirm the `exception` tag or failure counter is recorded properly.

### Testing Reactor

Use `StepVerifier` to control subscription and terminal signals:

~~~java
StepVerifier.create(service.lookup("P-100"))
        .expectNextMatches(product -> product.id().equals("P-100"))
        .verifyComplete();

assertThat(registry.get("catalog.lookup")
        .tag("outcome", "success")
        .timer()
        .count()).isEqualTo(1);
~~~

Additional tests to include:

- Publisher emits error: `Timer` records `outcome=error`.
- Subscriber cancels: `Timer` records `outcome=cancelled`.
- Publisher not yet subscribed: no sample created when using `Mono.defer()`.
- Publisher subscribed twice: two measurements recorded if each subscription represents an execution.
- Retry: verify whether measurement sits inside or outside the retry boundary as intended.

### Testing AOP Proxies

Use a Spring context test or `AspectJProxyFactory` to verify that the method is actually intercepted. A unit test calling an unproxied object directly does not test AOP.

## 15. Choosing Instrumentation by Workload Type

| Workload | Suitable Approach |
|---|---|
| Synchronous method | `@Timed`, `@Counted`, `@Observed` via aspect, or manual API |
| `CompletableFuture`/`CompletionStage` | Standard aspect can wait for completion |
| Plain `Future` | Instrument inside task or attach callback via concrete implementation |
| Reactor `Mono`/`Flux` | `reactor-core-micrometer` or `doFinally`/`Observation` in pipeline |
| Kotlin coroutine | Coroutine-aware instrumentation and context propagation |
| `@Async void` | Instrument inside worker task or switch to returning `CompletionStage` to track completion |
| WebFlux server request | Prefer framework automatic Observation for HTTP lifecycle; avoid duplicate instrumentation |

## 16. Checklist Before Using Annotations on Async/Reactive Methods

Before applying aspects, verify:

- The method is invoked through a Spring proxy or AspectJ weaving.
- The corresponding aspect is registered and uses the right registry.
- The return type is declared as `CompletionStage` if the aspect must await completion.
- Plain `Future` or `Publisher` is not confused with `CompletionStage`.
- `Mono`/`Flux` is instrumented on the subscription lifecycle.
- Completion, error, and cancellation are handled per desired semantics.
- Context propagation is configured if async tasks require trace/`Observation` context.
- No duplicate instrumentation with existing HTTP, database, or framework observations.
- Tags have low cardinality and contain no unique IDs.
- Tests verify metric recording before/after completion, error, and cancellation.

Micrometer aspects make instrumenting synchronous methods and `CompletionStage` convenient. They do not automatically understand the lifecycle of every asynchronous abstraction. For reactive `Publisher` types and coroutines, measurements must attach to that library's execution lifecycle. Only by choosing accurate start/end boundaries, handling both errors and cancellations, and verifying proxying and context propagation will metrics reflect true work duration and outcomes.

## References

- [Micrometer Timers and TimedAspect](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer Counters and CountedAspect](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Micrometer Observation Components and ObservedAspect](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Spring Boot Observability and annotation scanning](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Project Reactor - Publisher metrics and Observation](https://projectreactor.io/docs/core/release/reference/metrics.html)
- [Micrometer TimedAspect source](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-core/src/main/java/io/micrometer/core/aop/TimedAspect.java)
- [Micrometer CountedAspect source](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-core/src/main/java/io/micrometer/core/aop/CountedAspect.java)
- [Micrometer ObservedAspect source](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-observation/src/main/java/io/micrometer/observation/aop/ObservedAspect.java)
