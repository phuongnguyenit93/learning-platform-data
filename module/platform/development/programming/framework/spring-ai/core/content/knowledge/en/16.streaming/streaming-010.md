# Bounding Buffers and Avoiding Blocking on Reactive Threads

## Lesson Objectives

After this lesson, you will be able to:

- Explain backpressure and why buffers must be bounded in reactive pipelines.
- Identify operators that can accumulate data or increase memory usage.
- Choose buffer, drop, or latest strategies according to data semantics.
- Avoid calling blocking APIs on the event loop or non-blocking threads.
- Offload blocking tasks to an appropriate scheduler when reactive APIs are unavailable.
- Design Spring AI streaming pipelines with concurrency limits, timeouts, and cancellation handling.
- Test backpressure, cancellation, and behavior when resource limits are exceeded.

## Why Must Buffers Be Bounded and Blocking Avoided?

Streaming with Spring AI typically returns `Flux<String>` or `Flux<ChatResponse>`. Data is emitted while the model generates the answer and can be forwarded through services, controllers, the HTTP server, and on to the browser. If one layer receives data faster than the next layer can process it, data can accumulate in queues or buffers.

If buffers are unbounded, a slow client or an overly long generation stream can hold large amounts of data in memory. When many concurrent requests run, total memory grows with the number of active streams. In worst cases, the application can suffer GC pressure, increased latency, or heap exhaustion.

Blocking on reactive processing threads causes a similar problem. In a Spring WebFlux application, the event loop typically serves many connections. If a handler invokes synchronous JDBC, `Thread.sleep()`, or `.block()`, the event loop must wait and cannot process other signals during that time. A single blocking operation can slow down many unrelated requests.

Therefore, pipelines need two principles: control how much data can wait in memory, and ensure blocking work never occupies threads meant for non-blocking processing.

## What Is Backpressure?

Reactive Streams provides backpressure so a subscriber can tell a publisher how many elements it is ready to receive. The subscriber signals requests via demand; the publisher should only emit elements corresponding to the requested demand.

In Reactor, `Flux` and `Mono` implement this model. A subscriber can request one element at a time, batches of elements, or an unbounded amount. Intermediate operators can adjust demand and use internal queues to decouple upstream and downstream speeds.

```mermaid
flowchart LR
    A[Chat model / provider] --> B[Spring AI Flux]
    B --> C[Service operators]
    C --> D[HTTP response]
    D --> E[Client]
    E -. demand / consumption rate .-> D
    D -. regulate demand .-> C
    C -. regulate demand .-> B
```

Backpressure does not mean every layer immediately stops generating when a client is slow. The provider may have internal buffers; the adapter may read events from sockets into queues; the HTTP server or proxy may also buffer data. Verify how the actual adapter and transport handle demand.

Backpressure helps reactive components coordinate rates, yet applications still need limits on memory, concurrency, and stream lifetime.

## Where Data Can Accumulate

Not all buffers live inside an `onBackpressureBuffer` operator. In a Spring AI application, data can be held across multiple layers:

| Layer | Examples | Risks |
|---|---|---|
| Provider/model | Events or chunks waiting to cross the connection. | Provider may retain data before the adapter reads it. |
| Adapter and HTTP client | Event receive queues, byte buffers, or response decoders. | Buffering depends on libraries and configuration. |
| Reactor operators | `publishOn`, `onBackpressureBuffer`, `buffer`, `collectList`. | Queues or collections grow with element count. |
| Application | `StringBuilder`, caches, message lists, log queues. | Unbounded content accumulation over time. |
| Web server and proxy | Response write buffers, gateways, or reverse proxies. | Data may be batched before reaching the browser. |
| Client | JavaScript holding all received content. | Tabs may consume heavy memory during very long streams. |

Limiting one layer does not automatically limit all other layers. For example, `spring.codec.max-in-memory-size` adjusts the data limit some WebFlux codecs can aggregate in memory; it is not a universal limit for all Reactor queues, provider buffers, or entire model answers.

## Operators That Easily Increase Memory

Some operators are useful yet require care on long streams:

| Operator/Pattern | Behavior | Things to Watch |
|---|---|---|
| `collectList()` | Collects all elements into a `List` and emits once. | Memory grows with total element count. |
| `buffer()` | Groups elements into collections by size or time. | Each collection uses memory; bounds must be set. |
| `onBackpressureBuffer()` | Holds elements when downstream cannot keep up. | Without a size parameter, creates an unsuitable buffer for long streams. |
| `publishOn(...)` | Introduces a scheduler boundary and queue for downstream. | Prefetch and downstream speed affect internal queue size. |
| `cache()` / `replay()` | Retains emitted data for subsequent subscribers. | Can retain entire streams for a long time. |
| `StringBuilder` accumulating chunks | Joins the entire answer into one string. | Must cap length and retain only when business logic truly requires it. |

The following example collects all chunks before returning a result:

```java
Mono<List<String>> allChunks = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .collectList();
```

This suits small element counts when business logic genuinely needs a list. For long answers, it forfeits progressive forwarding benefits and keeps all chunks in memory. If you only need to forward content to clients, return `Flux<String>` directly.

## Choosing a Backpressure Strategy

Reactor provides several strategies when downstream cannot keep up. The choice depends on element semantics, not performance alone.

### Bounded Buffer

`onBackpressureBuffer(maxSize)` holds elements in a buffer up to a defined maximum. When exceeded, the stream signals an overflow error instead of growing indefinitely.

```java
Flux<String> boundedChunks = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .onBackpressureBuffer(128);
```

`128` is an example; choose based on chunk size, consumption speed, and memory budget. When the buffer overflows, the application must handle the error and report that the stream is incomplete. Never silently treat already-received content as a complete answer.

You can use overloads with an overflow callback or overflow strategy if supported by your Reactor version:

```java
Flux<String> boundedChunks = source.onBackpressureBuffer(
    128,
    dropped -> log.warn("Stream buffer overflow"),
    BufferOverflowStrategy.DROP_OLDEST
);
```

This snippet illustrates Reactor's API; verify exact overloads and the `BufferOverflowStrategy` import for your version. For model-generated text content, dropping chunks typically leaves missing segments in the answer. Only drop elements when they can be discarded without corrupting meaning or when the protocol has an explicit recovery mechanism.

### Dropping New Elements

`onBackpressureDrop()` discards incoming elements when downstream is not ready to receive:

```java
Flux<MetricEvent> metrics = metricSource
    .onBackpressureDrop(event -> recordDroppedMetric(event));
```

This strategy can fit metrics or update events where newer elements do not strictly depend on older ones. It is unsuitable for arbitrarily dropping text chunks of an AI answer, which can leave content incomplete or misleading.

### Keeping the Latest Element

`onBackpressureLatest()` retains only the most recent element when downstream cannot keep pace:

```java
Flux<DashboardState> latestState = stateSource.onBackpressureLatest();
```

This strategy is useful for dashboard states or readings where the latest value matters more than full history. It does not fit model token/chunk sequences because dropping intermediate elements corrupts the answer.

### Regulating Demand with `limitRate`

`limitRate(n)` throttles how subscribers request data from upstream in smaller batches:

```java
Flux<String> chunks = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .limitRate(32);
```

`limitRate` helps regulate demand and prefetch within the Reactor pipeline. It does not cap total answer size, enforce system-wide concurrency limits, or guarantee the provider stops generating when a client is slow. Combine it with token limits, timeouts, and limits on active streams.

## Bounding Memory When Accumulating Answers

Sometimes an application needs to save the complete answer after streaming chunks to the client. You can use a `StringBuilder`, provided you enforce a length limit.

```java
private static final int MAX_CHARS = 100_000;

public Flux<String> streamAndStore(String conversationId, String question) {
    return Flux.defer(() -> {
        StringBuilder completeText = new StringBuilder();

        return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .handle((chunk, sink) -> {
                if (completeText.length() + chunk.length() > MAX_CHARS) {
                    sink.error(new IllegalStateException("AI response exceeded limit"));
                    return;
                }
                completeText.append(chunk);
                sink.next(chunk);
            })
            .concatWith(Flux.defer(() ->
                conversationRepository
                    .saveAssistantMessage(conversationId, completeText.toString())
                    .thenMany(Flux.<String>empty())
            ));
    });
}
```

This example assumes the repository returns `Mono<Void>`. `Flux.defer(...)` creates a separate buffer per subscription; the character cap protects the application against excessively long responses. When exceeded, the stream terminates with an error and does not save the partial text as a complete result.

A character limit is an application-side guardrail, not equivalent to the model's token limit. Also configure output token limits at the provider if supported. If large contents must be retained, consider streaming incrementally to bounded storage instead of holding everything on the heap.

## What Is Blocking in a Reactive Application?

A blocking operation holds the current thread until the work completes. Examples:

- `Thread.sleep(...)`.
- Synchronous JDBC or JPA calls.
- Using `RestTemplate` or a blocking HTTP client.
- Synchronous file reads or slow filesystem access.
- Calling `block()`, `blockFirst()`, or `blockLast()` on a `Mono`/`Flux`.
- Waiting on `Future.get()` or `CompletableFuture.join()`.

In Spring WebFlux, the Netty event loop typically handles many connections on a small number of threads. If a handler blocks, the event loop cannot process other connections assigned to that thread. Consequences include rising latency, falling throughput, and cascading timeouts.

Not every snippet using `Flux` automatically runs on the event loop. Reactor does not spawn a new thread per operator; signals generally execute on the emitting thread until a scheduler boundary is reached. When working with WebFlux, know which thread executes each part of your code.

## Never Call `block()` to Fetch Streaming Results

Avoid doing this in a WebFlux controller:

```java
@GetMapping("/answer")
public String answer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .collectList()
        .block()
        .toString();
}
```

This code blocks a thread waiting for the stream to finish while also gathering every chunk. It destroys streaming benefits and can throw exceptions when called from threads that forbid blocking.

Return the reactive type to WebFlux instead:

```java
@GetMapping(value = "/answer", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Flux<String> answer(@RequestParam String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
```

The framework subscribes and writes data reactively. Services and controllers do not need to call `subscribe()` or `block()` themselves.

## Prefer End-to-End Non-Blocking APIs

If reactive APIs exist across the entire path, keep the pipeline reactive:

- Use `WebClient` instead of blocking HTTP clients.
- Use R2DBC or reactive repositories instead of blocking JDBC/JPA when the architecture requires non-blocking I/O.
- Use `Flux`/`Mono` consistently across controllers and services.
- Return publishers to the framework instead of calling `subscribe()` manually.
- Avoid converting reactive types to `Future` and waiting synchronously.

Example combining a streaming AI call with a reactive service:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .filter(chunk -> !chunk.isEmpty())
        .timeout(Duration.ofMinutes(2));
}
```

A timeout terminates the stream if no signal arrives within the configured window per operator semantics. For long streams, distinguish inter-signal timeouts from overall request deadlines; pick operators and policies matching business requirements.

## When You Must Call a Blocking API: Use `boundedElastic`

Not every library provides a reactive API. If you must call a blocking API, isolate that call on a scheduler meant for blocking I/O, typically `Schedulers.boundedElastic()`.

Example wrapping a synchronous `ChatModel.call(...)`:

```java
public Mono<String> askWithBlockingModel(String question) {
    return Mono.fromCallable(() -> {
        Prompt prompt = new Prompt(new UserMessage(question));
        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }).subscribeOn(Schedulers.boundedElastic());
}
```

`fromCallable(...)` defers invocation until subscription. `subscribeOn(boundedElastic())` shifts execution of the callable onto a thread-bounded scheduler intended for blocking work. This avoids starving the event loop, though the call still blocks a thread in `boundedElastic` and still consumes resources.

Do not use `boundedElastic` to hide slow operations unconditionally. Bound concurrency, set timeouts, handle errors, and monitor queues/threads. Whenever an official non-blocking API exists, prefer it.

## Distinguishing `subscribeOn` and `publishOn`

These two operators used to switch schedulers have different scopes:

| Operator | Primary Effect | Common Usage |
|---|---|---|
| `subscribeOn(scheduler)` | Affects where the source is subscribed and starts executing. | Wrapping blocking sources like `fromCallable(...)`. |
| `publishOn(scheduler)` | Switches downstream operators after its position to another scheduler. | Isolating a blocking or CPU-heavy step in the middle of a pipeline. |

Example using `publishOn` for a blocking processing step:

```java
public Flux<String> streamWithLegacyLookup(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .publishOn(Schedulers.boundedElastic())
        .map(chunk -> legacyAuditService.writeAndReturn(chunk));
}
```

In this example, operators downstream of `publishOn` run on `boundedElastic`. However, calling a blocking function per chunk can create many tasks and increase load. In practice, batch or write asynchronously when appropriate; do not shift the entire pipeline onto another scheduler if only one step needs isolation.

If ordering must be preserved while processing chunks asynchronously, consider `concatMap` or a sequential mechanism. `flatMap` may run multiple tasks concurrently and emit results in completion order rather than input order.

## Do Not Use `parallel()` for Blocking I/O

`Schedulers.parallel()` is designed for CPU-bound work, such as pure computations or CPU-intensive data transformations. Never use it to run JDBC, blocking HTTP, or slow file reads.

```java
Flux<Result> results = source
    .publishOn(Schedulers.parallel())
    .map(this::cpuIntensiveTransform);
```

For blocking I/O, use `boundedElastic` or reactive APIs. For CPU-bound work, `parallel` is appropriate, but control worker usage and avoid spawning too many heavy tasks simultaneously.

## Limiting Concurrency Across Multiple Streams

A single streaming request can be lightweight, yet hundreds of simultaneous requests create many provider connections, subscriptions, and buffers. Cap concurrent streams.

When processing multiple questions in one pipeline, `flatMap` accepts a concurrency parameter:

```java
Flux<AnswerChunk> answers = Flux.fromIterable(questions)
    .flatMap(question ->
        chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .map(chunk -> new AnswerChunk(question.id(), chunk)),
        4
    );
```

The parameter `4` limits how many inner publishers are subscribed to concurrently within this pipeline. It is not a global limit across all HTTP requests in the application. For system-wide or per-tenant limits, add a bulkhead, semaphore, rate limiter, or gateway limit.

If question order must be preserved, use `concatMap` or structure streams by conversation. `flatMap` interleaves chunks from multiple questions; attach IDs to distinguish streams.

## Avoid Manual Subscribing Inside Services

A common anti-pattern is calling `subscribe()` inside a service and returning `void`:

```java
public void startAnswer(String question) {
    chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .subscribe(this::sendToClient);
}
```

This prevents the framework from directly managing the request subscription. Client cancellations may not propagate to the model stream; errors are harder to translate into HTTP responses; and the lifecycle is difficult to test.

Return `Flux` to the controller or orchestrator instead:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
```

Only call `subscribe()` at true entry points launching independent background tasks that already have proper lifecycle, error, retry, shutdown, and observability management.

## Subscription Cancellation and Resource Release

When a client closes the connection, the subscription can be cancelled. Use `doFinally(...)` to observe termination signals or release resources:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doFinally(signal -> log.debug("AI stream finished: {}", signal));
}
```

`doFinally` can receive signals such as complete, error, or cancel. Do not execute heavy blocking work inside this callback. If status must be written to a blocking database, offload it through an appropriate mechanism and ensure it does not delay stream cleanup.

Reactor cancellation does not guarantee the provider immediately stops generating or billing. Behavior depends on the adapter and provider. Monitor cancelled requests and verify upstream cancellation behavior in real environments.

## Timeouts and Total Resource Limits

A streaming pipeline should enforce appropriate limits:

- **Prompt size:** cap input data and conversation history.
- **Output size:** cap output tokens at the provider and characters in the application if needed.
- **Idle timeout:** cap time without receiving a chunk.
- **Total deadline:** cap total duration of a generation turn.
- **Concurrency:** cap simultaneous streams.
- **Buffer size:** cap application-created queues and buffers.
- **Rate limit:** cap request frequency per user/tenant.

No single timeout or buffer value fits every application. Base settings on chunk size, provider latency, client speed, and resource budgets, then observe and tune.

## Testing Backpressure and Blocking

### Testing Demand and Cancellation

`StepVerifier` can control demand to test a publisher:

```java
StepVerifier.create(aiChatService.streamAnswer("Explain Spring AI."), 0)
    .thenRequest(1)
    .expectNextCount(1)
    .thenCancel()
    .verify();
```

This example subscribes with an initial demand of 0, requests one element, and then cancels. Using a fake `Flux` source lets you test operators and lifecycles without calling a real provider.

### Testing Overflow

With a controlled test source, verify that bounded buffers signal overflow when capacity is exceeded. Confirm the application maps the error to an appropriate state and does not store unfinished content as a complete result.

### Detecting Blocking

You can use BlockHound in tests or development environments to catch certain blocking calls on threads marked non-blocking. This tool helps uncover bugs, though it does not replace reviewing schedulers and load testing.

### Integration Testing

With a real provider, verify:

- The stream emits data incrementally.
- Slow or cancelling clients do not grow queues indefinitely.
- Timeouts and concurrency limits take effect.
- Provider errors do not leak sensitive information.
- Blocking work is isolated and does not stall the event loop.
- Metrics record time to first chunk, completion time, concurrent streams, and overflow errors.

## Pre-Deployment Checklist

- [ ] No calls to `.block()`, `blockFirst()`, `blockLast()`, or `Thread.sleep()` on the event loop.
- [ ] Reactive controllers/services return `Flux` or `Mono` instead of subscribing manually.
- [ ] No `collectList()` or unbounded buffers on long streams.
- [ ] Every application-created buffer has a bound and an overflow policy.
- [ ] Text chunks are not dropped without a way to detect/recover missing data.
- [ ] Blocking I/O is replaced by reactive APIs or isolated on `boundedElastic`.
- [ ] CPU-bound work and blocking I/O use appropriate schedulers.
- [ ] Concurrency, timeouts, prompt size, and output size are bounded.
- [ ] Cancellation propagates and resources are released as supported by the adapter.
- [ ] Tests cover backpressure, overflow, errors, cancellation, and concurrent load.

## Key Takeaways

- Backpressure allows subscribers to regulate demand; it does not guarantee every provider, adapter, server, and client buffer is automatically controlled.
- Use bounded buffers and choose overflow policies based on data semantics. Drop/latest suit certain states or metrics, and usually do not suit text chunks that must remain intact.
- `collectList()`, `buffer()`, `cache()`, and string accumulators can grow memory with stream size.
- Avoid blocking on the event loop; prefer non-blocking APIs and return publishers to the framework.
- When a blocking API must be called, wrap it with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` or isolate downstream segments on an appropriate scheduler.
- `subscribeOn` controls where the source begins executing; `publishOn` switches the scheduler for downstream operators.
- Limit concurrency, timeouts, input/output sizes, and buffers; test demand, overflow, cancellation, and blocking.
