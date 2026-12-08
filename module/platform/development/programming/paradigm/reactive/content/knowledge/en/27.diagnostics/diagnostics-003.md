# checkpoint and Assembly Information for Troubleshooting

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` describe asynchronous pipelines following the `Publisher–Subscriber` contract, complete with demand, cancellation, schedulers, and error signals. When a long pipeline throws an error, a standard stack trace sometimes only shows where the error was observed or where a callback executed. It may not reveal the code snippet that assembled the operator causing the error.

Reactor provides **assembly tracing** to supplement information about where Publishers were created and operators were chained. `checkpoint` marks important locations in a pipeline; `Hooks.onOperatorDebug()` enables broad assembly trace recording. Combining these markers with pipeline names, metadata, and tests helps pinpoint whether an error lies in a transformation step, stream composition, scheduler, or I/O boundary.

## 1. Distinguishing Assembly, Subscription, and Execution

To understand checkpoints, first distinguish three points in a Publisher's lifecycle:

1. **Assembly:** the application calls operators like `map`, `filter`, `flatMap`, and `publishOn` to create a new Publisher. No Subscriber receives data merely because the pipeline has been assembled.
2. **Subscription:** a Subscriber registers with the Publisher. Reactive Streams sets up a `Subscription`, after which the Subscriber can request demand or cancel.
3. **Execution:** `onNext`, `onError`, and `onComplete` signals and actual callbacks run according to the execution schedule of the source and schedulers.

```text
Assembly                         Subscription / Execution
---------                        -------------------------
source                            subscribe()
  .map(...)                            |
  .flatMap(...)                        v
  .publishOn(...)                 onSubscribe
  .checkpoint(...)                    |
       |                              request(n)
       |                              |
       v                              v
  Publisher created               onNext / onError / onComplete
```

An assembly trace answers the question "Where was this Publisher/operator created?". An execution stack trace answers the question "Where is the error being thrown or observed?". The two locations can differ, especially when callbacks run on a different thread or when a pipeline is created in a service and subscribed to in the web layer.

For example, a service assembles a pipeline:

```java
Mono<Invoice> loadInvoice(String id) {
    return invoiceClient.fetch(id)
        .map(this::normalize)
        .flatMap(this::enrich)
        .checkpoint("invoice-service: load and enrich");
}
```

The Publisher is assembled when `loadInvoice` is called. Only when a controller subscribes does execution begin. If an error arises upstream of the checkpoint, assembly information can help trace back to where this operator chain was constructed.

## 2. Standard Stack Traces May Lack Assembly Context

A reactive pipeline can flow through many operators and switch threads via `publishOn` or `subscribeOn`. When a callback throws an exception, the stack trace usually reflects the call path at execution time. Framework and scheduler frames can occupy most of the stack, while the original line of code that built the pipeline no longer stands out clearly.

For example:

```java
Flux<Integer> parsed = Flux.just("12", "not-a-number", "30")
    .map(Integer::parseInt)
    .publishOn(Schedulers.parallel())
    .map(value -> 100 / value);
```

`Integer.parseInt` can throw `NumberFormatException`. Looking only at the execution stack trace, you might see frames from `FluxMap`, fuseable operators, or the scheduler. Assembly tracing adds traces showing where `map` and the related operators were assembled.

An assembly trace does not replace the original stack trace. It supplements information to correlate the runtime error with the code that constructed the Publisher.

## 3. Using checkpoint to Mark Business Boundaries

`checkpoint` is an operator placed in a pipeline to attach assembly information when an error passes through that location. You can give it an easily searchable description:

```java
Flux<Integer> parsed = Flux.just("12", "not-a-number", "30")
    .map(Integer::parseInt)
    .checkpoint("invoice-import: parse amount");
```

When `NumberFormatException` passes through the checkpoint, Reactor can attach the checkpoint information to the exception as suppressed/assembly information. When logging the full error, the description `invoice-import: parse amount` helps identify the pipeline and business step involved.

Use meaningful and stable names, for example:

- `orders: validate incoming event`
- `payments: call authorization provider`
- `inventory: reserve stock`
- `reporting: aggregate daily totals`

Avoid overly generic descriptions like `checkpoint-1`, as they do not help readers recognize the business boundary.

## 4. Lightweight Checkpoints vs. Checkpoints with Stack Traces

Reactor provides overloads with different costs:

| Call | Additional information | Relative cost |
|---|---|---|
| `checkpoint()` | Records an assembly trace with a stack trace at the assembly site | Higher due to stack trace capture |
| `checkpoint("description")` | Marks the checkpoint with a description, without capturing a full stack trace | Lighter |
| `checkpoint("description", true)` | Includes a description and forces stack trace capture | Higher |

Example using lightweight checkpoints at business boundaries:

```java
Mono<PaymentResult> payment = paymentRequest(command)
    .checkpoint("payment: build request")
    .flatMap(paymentClient::authorize)
    .checkpoint("payment: authorize with provider")
    .flatMap(this::persistResult)
    .checkpoint("payment: persist authorization result");
```

Descriptive checkpoints help identify where an error passed through. If you need the exact call site in code, you can enable a stack trace at a suspected location:

```java
Mono<PaymentResult> payment = paymentRequest(command)
    .flatMap(paymentClient::authorize)
    .checkpoint("payment: provider authorization", true);
```

Do not force stack traces by default on every checkpoint in high-traffic streams. Capturing stack traces incurs CPU and memory costs, so prefer lightweight descriptions or turn on stack traces selectively during investigation.

## 5. Checkpoint Placement Determines Which Errors Are Marked

A checkpoint observes errors passing through its position. Therefore, checkpoint placement affects the range of operators it can help diagnose.

```java
Flux<Order> orders = source
    .map(this::normalize)
    .checkpoint("orders: after normalization")
    .flatMap(this::loadCustomer)
    .checkpoint("orders: after customer lookup")
    .map(this::toView);
```

The first checkpoint can mark errors originating in `source` or `normalize` as they pass through it. The second checkpoint covers the upstream segment including the customer lookup step. An error originating in `toView`, which is a downstream operator after the second checkpoint, does not travel backward through that checkpoint; if you want to mark errors from the entire chain, add a checkpoint at the end:

```java
Flux<OrderView> views = source
    .map(this::normalize)
    .flatMap(this::loadCustomer)
    .map(this::toView)
    .checkpoint("orders: complete view pipeline");
```

A checkpoint at the end of the pipeline is often useful for identifying the assembly call site of the whole chain. Intermediate checkpoints are more useful when narrowing down scope step by step. You do not need to place a checkpoint after every operator; pick meaningful boundaries so error output remains readable.

## 6. Enabling Global Assembly Tracing with Hooks.onOperatorDebug

When you do not yet know which pipeline contains the error, you can enable global debug mode:

```java
Hooks.onOperatorDebug();

// Only then assemble the Mono/Flux pipelines to monitor.
Mono<Result> result = service.loadData()
    .map(this::transform);
```

`Hooks.onOperatorDebug()` instructs Reactor to record assembly information for operators assembled after the hook is enabled. Therefore, activate it early before the application creates the Publishers you want to diagnose. Enabling the hook after a pipeline has already been created does not retroactively add assembly traces to existing Publishers.

Global mode can increase assembly cost and memory usage because stack traces are captured broadly. Use it in development, testing, or controlled investigation sessions; do not leave it unconditionally enabled for all high-throughput production requests.

When you need to turn off the hook in tests or shared environments:

```java
Hooks.resetOnOperatorDebug();
```

Manage enabling and resetting the hook within a clear lifecycle. Avoid letting one test enable the global hook and affect other tests.

## 7. Reading Assembly Information in Exceptions

When an error passes through a checkpoint or assembly-debug hook, Reactor can attach an `OnAssemblyException` to the exception as a suppressed exception. This information typically includes:

- The operator or Publisher that was assembled.
- The assembly trace location in source code if a stack trace was captured.
- The list of descriptive checkpoints traversed.
- The link between the runtime error and the operator chain.

The exact display format may vary across Reactor versions and how the logger prints exceptions. When investigating, log the full exception, including suppressed exceptions, rather than logging only `error.getMessage()`:

```java
Mono<Result> result = service.loadData()
    .checkpoint("reporting: load source data");

result.doOnError(error ->
    log.error("Reactive reporting pipeline failed", error)
);
```

The logger receives the full throwable so it can print the stack trace and suppressed details. If only the message is logged, the assembly trace may not appear in logs.

Do not parse stack trace text to drive business logic. Assembly information is for diagnostics; retry, fallback, or error-mapping logic should rely on exception types and business contracts.

## 8. Combining checkpoint with name and tag

Checkpoints help trace assembly when an error occurs. `name` and `tag` provide metadata to identify a Publisher in introspection or instrumentation tools:

```java
Flux<Event> events = eventSource()
    .name("order-event-stream")
    .tag("component", "order-service")
    .tag("stream", "incoming-events")
    .checkpoint("order-service: consume incoming events");
```

Metadata can be read using `Scannable`:

```java
Scannable scan = Scannable.from(events);

String pipelineName = scan.name();
scan.tags().forEach(tag ->
    log.debug("Pipeline tag {}={}", tag.getT1(), tag.getT2())
);
```

`name` and `tag` do not generate stack traces on their own and do not replace checkpoints. They label the pipeline; checkpoints add assembly information when an error passes the marked location.

Do not put tokens, credentials, personal data, or sensitive payloads into tags or descriptions. Diagnostic metadata can appear in logs, metrics, or observability tools.

## 9. Assembly Traces Alone Do Not Reveal the Root Cause

Checkpoints help find where a Publisher was assembled, but they do not by themselves explain why the error happened. For instance, a checkpoint might show that an error passed through `payments: authorize with provider`; the root cause could still be a timeout, invalid input data, a remote service returning an error, or a bug in a mapper.

When reading an error, combine multiple layers of information:

1. **Root exception:** error type, message, cause, and suppressed exceptions.
2. **Assembly trace:** where the pipeline was assembled and which checkpoints it passed through.
3. **Signal context:** at which step the error appeared, after how many elements, or after how long.
4. **Correlation/trace ID:** which request or event triggered the subscription.
5. **Metrics:** timeouts, retries, cancellations, queues, and latency at the time of the error.

For example, a `TimeoutException` passing through an HTTP client checkpoint only tells you the request did not finish within the deadline. You still need connection pool metrics, connect latency, response latency, and distributed traces to determine whether the request waited on the pool, the network, or the remote service.

## 10. Testing Errors and Checkpoints with StepVerifier

`StepVerifier` helps verify a pipeline's error signals. Avoid coupling tests to the full text of a stack trace because assembly trace formatting can change across Reactor versions.

```java
Flux<Integer> parsed = Flux.just("10", "invalid", "30")
    .map(Integer::parseInt)
    .checkpoint("import: parse integer values");

StepVerifier.create(parsed)
    .expectNext(10)
    .expectError(NumberFormatException.class)
    .verify();
```

The test verifies that the first element is emitted and then the pipeline terminates with `NumberFormatException`. The checkpoint adds assembly context for developers when a test fails or when the full exception is logged.

If you want to check specific diagnostic properties, use `expectErrorSatisfies` to verify the error type, cause, or stable attributes controlled by the application. Avoid asserting exact line numbers or full stack trace strings because they depend on the compiler, library versions, and build structure.

## 11. Safely Testing Global Debug Mode

`Hooks.onOperatorDebug()` is a global hook, so tests must restore state after running. Enable it before assembling the Publisher and reset it in `finally`:

```java
try {
    Hooks.onOperatorDebug();

    Flux<Integer> pipeline = Flux.just("1", "x")
        .map(Integer::parseInt);

    StepVerifier.create(pipeline)
        .expectNext(1)
        .expectError(NumberFormatException.class)
        .verify();
} finally {
    Hooks.resetOnOperatorDebug();
}
```

In test suites running in parallel, a global hook can affect other tests. Isolate this group of tests, avoid toggling the hook while other tests are assembling Publishers, or use local checkpoints if you only need to mark a single pipeline.

## 12. Distinguishing checkpoint from Logging and doOnError

These three mechanisms serve different purposes:

| Mechanism | Question answered | Impact on pipeline |
|---|---|---|
| `checkpoint` | Where was the Publisher/operator assembled? | Attaches assembly information to errors passing through the checkpoint |
| `doOnError` | Which error just passed through this position? | Observes errors; does not recover on its own |
| Logging/metrics | How often do errors occur, and in what context? | Records observability data; callbacks must be short and safe |

They can be combined:

```java
Mono<Receipt> receipt = createReceipt(command)
    .checkpoint("orders: create receipt")
    .doOnError(error ->
        log.error("Create receipt failed, orderId={}", command.orderId(), error)
    );
```

Checkpoint provides the assembly location; `doOnError` logs the error and business metadata. If a fallback is needed, use `onErrorResume` at the appropriate position. Do not confuse logging or adding checkpoints with handling errors.

## 13. When to Use Each Diagnostic Level

| Situation | Approach |
|---|---|
| Long pipeline, need to know which business boundary an error crossed | Add `checkpoint("description")` at key boundaries |
| Specific segment suspected of an assembly issue | Use `checkpoint("description", true)` or `checkpoint()` on that segment |
| Unclear which pipeline causes errors in dev/test environments | Enable `Hooks.onOperatorDebug()` before assembling Publishers |
| Need to identify a pipeline for introspection/metrics | Use `name` and `tag` |
| Need error counts, correlation IDs, or request state | Combine logging, metrics, and tracing |
| Need to verify error signals in tests | Use `StepVerifier.expectError...` and assert only stable properties |

A practical strategy is to keep lightweight checkpoints at critical boundaries in code, then selectively enable full assembly traces when deep investigation is needed. That way, diagnostic information remains useful without capturing stack traces for every operator on every request.

## 14. Common Mistakes When Using Checkpoints

| Mistake | Consequence | How to fix |
|---|---|---|
| Enabling `Hooks.onOperatorDebug()` after pipelines were assembled | Existing Publishers lack assembly traces from that hook | Enable the hook before creating the Publishers to monitor |
| Logging only `error.getMessage()` | Loses stack trace and suppressed assembly information | Log the full throwable |
| Placing a checkpoint before the suspected segment | Errors in downstream operators do not pass through that checkpoint | Place the checkpoint after the segment to mark or at the end of the chain |
| Using generic checkpoint descriptions | Hard to identify the pipeline in logs | Use domain, operation, and component names |
| Forcing stack traces on every checkpoint | Increases CPU and memory cost | Use lightweight checkpoints and force traces selectively |
| Treating checkpoint as a retry/fallback mechanism | Errors still propagate downstream | Use `retryWhen` or `onErrorResume` when required by business logic |
| Asserting full stack traces in tests | Tests become brittle across version or build changes | Check error types and stable properties |
| Letting a global hook affect other tests | Test results are not independent | Reset the hook in `finally` and isolate tests |

## 15. Checklist for Diagnosing a Failing Pipeline

When a `Mono` or `Flux` emits an error that is hard to trace, check:

1. In which service, controller, or factory was the Publisher assembled?
2. Did the error occur during assembly, subscription, or execution?
3. Does the full stack trace include causes and suppressed exceptions?
4. Are there descriptive checkpoints at key business boundaries?
5. Is the checkpoint placed after the operator segment being observed so errors pass through it?
6. Is forcing a local stack trace or enabling `Hooks.onOperatorDebug()` needed in an investigation environment?
7. Do `name`/`tag`, correlation ID, and trace ID help identify the pipeline?
8. Is the error a data error, scheduler error, timeout, cancellation, or remote dependency failure?
9. Do metrics show demand, queues, retries, latency, and cancellation counts?
10. Do tests verify error signals with `StepVerifier` without depending on stack trace formatting?
11. Was the global debug hook reset after the test or investigation session?

`checkpoint` and assembly tracing help connect runtime errors with the Publisher creation site in code. Use lightweight descriptive checkpoints at business boundaries, selectively enable stack traces or `Hooks.onOperatorDebug()`, and log full throwables to preserve both causes and suppressed information. Combining assembly traces with `StepVerifier`, metrics, and correlation context makes diagnosing `Mono`/`Flux` pipelines grounded in evidence while keeping observability overhead under control.
