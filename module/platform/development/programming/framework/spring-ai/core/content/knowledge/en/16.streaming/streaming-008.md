# Request Cancellation, Disconnection, and Resource Release

Streaming in Spring AI lets an application receive model-generated content incrementally instead of waiting for the entire answer. When a user closes a page, the browser aborts a request, the network drops, or the server enforces a timeout, the stream no longer has a consumer for its result. If the application keeps holding the provider connection, buffers, or per-request resources, the system can waste cost and resources on work that is no longer useful.

In Spring WebFlux and Reactor, cancelling a subscription is represented by a cancellation signal. This signal can propagate upstream through the reactive chain to the source publisher. The Spring AI adapter and HTTP client determine the extent to which cancellation can stop the in-flight request to the provider. Therefore, applications must design streams to handle cancellation, release resources, distinguish complete results from unfinished ones, and test behavior when a subscriber cancels.

This lesson focuses on the lifecycle of a stream, handling client disconnects, using `doOnCancel`, `doFinally`, and `usingWhen`, as well as considerations around timeouts, backpressure, persistence, and runtime observability.

## Learning Objectives

After this lesson, you will be able to:

- Describe the subscription lifecycle of a streaming flow in Reactor.
- Distinguish complete, error, and cancel signals.
- Explain cancellation when a client disconnects in Spring WebFlux.
- Use `doOnCancel` and `doFinally` to observe the request lifecycle.
- Release synchronous and asynchronous resources properly.
- Combine timeouts, cancellation, and error handling without retaining excess resources.
- Avoid saving unfinished stream results as complete answers.
- Test cancellation, cleanup, disconnects, and concurrent requests.

## 1. Lifecycle of a Stream

### From Request to Subscription

With `ChatClient`, you can request streaming content using `.stream().content()`. With `ChatModel`, you can use `chatModel.stream(prompt)` to receive `ChatResponse` elements incrementally, depending on the adapter and version support.

A simple flow:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Server as Spring WebFlux
    participant Reactor as Flux pipeline
    participant AI as Spring AI adapter
    participant Provider as Model provider
    Browser->>Server: HTTP request
    Server->>Reactor: Subscribe
    Reactor->>AI: Request stream
    AI->>Provider: Send prompt
    Provider-->>AI: Chunk 1, chunk 2, ...
    AI-->>Reactor: onNext(chunk)
    Reactor-->>Server: Emit content
    Server-->>Browser: Stream response
    Browser-->>Server: Disconnect / cancel
    Server->>Reactor: Cancel subscription
    Reactor->>AI: Propagate cancellation
    AI->>Provider: Cancel request if transport supports it
```

`Flux` describes an asynchronous sequence of elements. When subscribed to, the pipeline starts executing according to the publisher's mechanism. The subscriber may receive data, receive an error, receive a completion signal, or cancel the subscription before completion.

### Three Terminal Signals to Distinguish

| Signal | Meaning | Typical Appropriate Action |
|---|---|---|
| `ON_COMPLETE` | Publisher terminated normally | Mark stream complete, finalize result if valid |
| `ON_ERROR` | Publisher terminated with an error | Log error, release resources, mark failure |
| `CANCEL` | Subscriber no longer wants further data | Stop stoppable work, release resources, do not treat result as complete |

Cancellation is not necessarily an exception sent down to the subscriber. It is a control signal sent from downstream to upstream. Consequently, you cannot rely solely on `onError` or `onComplete` to detect every case where a user leaves.

### Where Can Cancellation Originate?

- User closes the tab or navigates to another page.
- Frontend explicitly aborts `fetch` or cancels the subscription.
- Browser loses connectivity or device switches networks.
- Reverse proxy or load balancer closes the connection.
- An operator such as `timeout`, `take`, or `switchMap` cancels upstream.
- Server-side code calls `Disposable.dispose()` on a subscription it manages directly.
- The application shuts down or cancels tasks per operational policy.

Not every cancellation means the user explicitly clicked a stop button. When observing, record the signal type and request ID; if you need the specific cause, the application needs separate metadata from the HTTP layer or use case.

## 2. Client Disconnect in Spring WebFlux

When a WebFlux controller returns a `Flux`, the framework subscribes and manages the subscription to write data to the HTTP response. If the client connection closes and the server detects it, the subscription bound to the response can be cancelled. Cancellation then propagates through the reactive pipeline.

Example controller returning a stream:

```java
@RestController
@RequestMapping("/api/assistant")
public class AssistantController {
    private final AssistantStreamingService streamingService;

    public AssistantController(AssistantStreamingService streamingService) {
        this.streamingService = streamingService;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@RequestParam String question) {
        return streamingService.streamAnswer(question);
    }
}
```

The controller simply returns the publisher. Do not call `subscribe()` manually and do not use `block()` to wait for results. Subscribing manually inside a controller detaches the work from the HTTP request lifecycle; the framework no longer manages that subscription the same way, and client disconnects may fail to cancel the background work.

### Not Every Disconnect Is Detected Immediately

The server may only discover that the client left when the next write fails or TCP/proxy detects a closed connection. Intermediate networks may keep connections open for a period. Therefore:

- Do not rely on disconnects as your sole timeout mechanism.
- Configure timeouts and idle timeouts at appropriate layers.
- Check reverse proxy/load balancer and server timeouts.
- Monitor the elapsed time between client departure and cancellation recording.
- Test through the actual deployment topology if the application sits behind a proxy or gateway.

### MVC and WebFlux Have Different Lifecycles

The examples in this lesson use Spring WebFlux and Reactor `Flux`. If the application uses Spring MVC with `SseEmitter` or servlet streaming mechanisms, connection-close callbacks and cleanup patterns differ. Do not copy Reactor operators directly into servlet streams without checking the lifecycle API of the streaming mechanism in use.

## 3. How Far Does Cancellation Propagate to the Provider?

Reactor can cancel the upstream subscription, but that does not automatically guarantee the model provider immediately stops computing or stops billing. The ability to stop a request depends on:

- Which Spring AI provider adapter is used.
- How the HTTP client and transport support request cancellation.
- What stage the request to the provider has reached.
- Whether the provider supports cancelling generation or closing the stream server-side.
- Whether proxies/gateways forward connection closure or continue processing the request.

If the adapter reflects cancellation down to the HTTP transport, the connection may be closed or the request aborted. If the transport/provider does not support cancelling an already-started generation, the model may continue processing server-side even though the application no longer receives chunks. Check the documentation and actual behavior of the adapter/model you deploy.

Therefore, distinguish two goals:

1. **Releasing application-side resources**: stopping the subscription, stopping chunk processing, closing resources, and avoiding holding useless buffers.
2. **Stopping provider-side generation**: depends on the cancellation capabilities of the adapter, transport, and provider.

The application can guarantee the first goal within its pipeline; do not promise the second goal unless verified.

## 4. Using `doOnCancel` and `doFinally`

### `doOnCancel`

`doOnCancel(...)` runs when the subscription is cancelled. It is suitable for observation or simple, non-blocking cleanup:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doOnCancel(() -> log.info("AI stream subscription cancelled"));
}
```

In real applications, log the request ID, task type, and processing duration rather than a generic log message alone. Do not log the question or prompt content if it could contain sensitive data.

`doOnCancel` is not called when the publisher completes normally or terminates with an error. Hence, it does not replace cleanup that must run on all termination paths.

### `doFinally`

`doFinally(...)` receives a `SignalType` when the pipeline ends by complete, error, or cancel. It is suitable for recording the final outcome and performing brief, synchronous cleanup:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doFinally(signal -> {
            switch (signal) {
                case ON_COMPLETE -> metrics.recordCompleted();
                case ON_ERROR -> metrics.recordFailed();
                case CANCEL -> metrics.recordCancelled();
                default -> metrics.recordOtherTermination();
            }
        });
}
```

`doFinally` can run for all three terminal states. Its callback runs synchronously on the thread emitting the signal; do not perform blocking operations or slow network calls inside the callback. If asynchronous persistence is needed, route the event to an appropriate mechanism or use a resource lifecycle operator.

### Operator Placement Affects Observed Signals

Operators can alter the signals observed before and after them. For instance, `timeout` can cancel upstream and then emit `TimeoutException` downstream. A `doFinally` placed before `timeout` may observe `CANCEL`; a `doFinally` placed after `timeout` may observe `ON_ERROR`.

Example:

```java
Flux<String> providerStream = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .doFinally(upstreamSignal ->
        metrics.recordProviderStreamTermination(upstreamSignal));

return providerStream
    .timeout(Duration.ofSeconds(45))
    .doOnError(TimeoutException.class,
        error -> metrics.recordRequestTimeout());
```

Upon timeout, the upstream stream is cancelled while downstream receives a timeout error. Placing metrics at the right points lets you distinguish a provider stream cancelled by an operator from a request that failed at the caller side.

## 5. Releasing Resources with the Proper Lifecycle

A streaming request may hold multiple resources:

- HTTP connection to the provider.
- Concurrency slot or semaphore permit.
- Buffers holding chunks or accumulated content.
- Temporary resources such as files, read streams, or handles.
- Transactions or sessions opened by the application.
- Subscriptions to another publisher.

Resources must be released on completion, error, or cancellation. Closing resources only in `doOnCancel` misses completion and errors. Using only `doFinally` is also unsuitable if cleanup needs asynchronous operations or must wait for completion.

### Simple Synchronous Cleanup

If a resource has a synchronous close operation, `doFinally` can be used:

```java
return source
    .doFinally(signal -> localHandle.close());
```

Ensure `close()` is fast, safe to call, and does not throw an exception that masks the original outcome. If cleanup can block, do not run it directly on the event loop.

### Asynchronous Cleanup with `usingWhen`

For resources requiring asynchronous acquire/release, Reactor provides `usingWhen`. This operator lets you define release logic for complete, error, and cancel:

```java
public Flux<String> streamWithPermit(String question) {
    return Flux.usingWhen(
        permitService.acquire(),
        permit -> chatClient.prompt()
            .user(question)
            .stream()
            .content(),
        permit -> permit.release(),
        (permit, error) -> permit.release(),
        permit -> permit.release()
    );
}
```

This example assumes `acquire()` returns a `Publisher<Permit>` and `release()` returns an appropriate `Publisher<?>`. `usingWhen` invokes the cleanup branch corresponding to complete, error, or cancel, preventing leaked permits when clients disconnect. In production, ensure `release()` is idempotent or designed to release only once.

Do not acquire a permit before creating the publisher and risk forgetting to release it if the publisher is never subscribed to. Bind acquisition to subscription using `usingWhen` or an equivalent reactive resource management mechanism.

### No Blocking in Cleanup

In WebFlux, the event loop handles many connections. Calling `block()`, waiting on long locks, or performing synchronous I/O inside `doFinally` can stall other requests. If you must call a blocking cleanup API, offload it to a suitable scheduler and consider whether the resource could be managed asynchronously instead.

## 6. Building a Streaming Service with Cancellation Hooks

A service can use `Flux.defer` to create per-subscription prompts and streams. This scopes request data and metric state to each individual subscription:

```java
@Service
public class AssistantStreamingService {
    private final ChatClient chatClient;
    private final StreamMetrics metrics;

    public AssistantStreamingService(
            ChatClient chatClient,
            StreamMetrics metrics) {
        this.chatClient = chatClient;
        this.metrics = metrics;
    }

    public Flux<String> streamAnswer(String question) {
        String validatedQuestion = validate(question);

        return Flux.defer(() -> {
            long startedAt = System.nanoTime();

            return chatClient.prompt()
                .system("Answer in English, clearly and to the point.")
                .user(validatedQuestion)
                .stream()
                .content()
                .doFinally(signal -> metrics.recordTermination(
                    signal,
                    System.nanoTime() - startedAt
                ));
        });
    }

    private String validate(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("question must not be blank");
        }
        if (question.length() > 10_000) {
            throw new IllegalArgumentException("question is too long");
        }
        return question.trim();
    }
}
```

`Flux.defer` creates the pipeline upon subscription; `startedAt` is isolated to that subscription. Each new subscription may trigger a new model call and incur new cost depending on how the adapter executes requests. Therefore, never replay the same publisher to multiple subscribers without intentionally designing multicasting/caching and understanding the data, cancellation, and billing implications.

In the example, validation occurs before returning the publisher. If validation should also occur inside the subscription, move it inside `Flux.defer` and emit `Flux.error(...)` on failure. Choose the style consistent with your API contract and controller error handling.

## 7. Timeouts and Cancelling Long-Running Tasks

Cancellation can be triggered by an application-layer timeout:

```java
return chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(45));
```

If no new element arrives within the timeout period, the operator can emit `TimeoutException` and cancel upstream. For streaming, distinguish overall request timeout from inter-chunk timeout (idle timeout). `timeout(Duration)` applies per upstream signal; if a stream emits chunks steadily yet runs too long overall, an idle-style timeout may not cap total duration.

You can enforce a separate total timeout by tracking elapsed time from subscription start or using an appropriate timeout mechanism. Choose values based on the task, provider, proxy, and user experience requirements.

### When a Timeout Happens After Partial Content Is Emitted

The user may have already received several chunks before the timeout. That content is unfinished output, not automatically a complete answer. The API should provide a way to represent the error or end state so the frontend knows the stream stopped.

Do not catch a timeout and emit a string like “Done” if the model did not finish. If a fallback is needed, clearly represent it as a fallback result and preserve the original call status.

### Timeouts Across Multiple Layers

An application can have timeouts at:

- HTTP client calling the provider.
- Provider adapter or SDK.
- Service reactive pipeline.
- Web server and reverse proxy.
- Gateway or load balancer.
- Client/browser.

Timeouts must align. If a proxy closes the connection after 30 seconds while the service times out after 90 seconds, the application may keep working for 60 seconds after the client has left. Define which layer enforces the total limit, which enforces idle timeouts, and how cancellation propagates between them.

## 8. Backpressure and Buffering with Slow Clients

Backpressure is the mechanism by which a subscriber informs a publisher how many elements it is ready to receive. Reactor supports propagating demand through the pipeline, yet the HTTP transport and provider may have their own buffers. Thus, backpressure in the pipeline does not automatically ensure the provider generates at the exact pace the client reads.

Principles:

- Do not collect the entire stream with `collectList()` if the goal is to emit chunk by chunk.
- Avoid `cache()` or `replay()` on streams carrying user data without an explicit requirement.
- Do not use unbounded `onBackpressureBuffer()` for potentially long-running streams.
- Cap buffer sizes when buffering is needed.
- Process chunks quickly and avoid blocking the event loop.
- Monitor chunk counts, buffers, wait times, and consumption rates.
- Consider cancelling the request if downstream can no longer consume within an allowed window.

If using `publishOn` or `subscribeOn`, understand the scheduler and queues created. Switching schedulers alone does not fix an unbounded buffer or a long blocking task.

## 9. Handling Unfinished Data and Persisting Results

A stream can end in three ways: complete, error, or cancel. If the application persists answers to a database, distinguish statuses:

| Status | Meaning | Appropriate Persistence |
|---|---|---|
| `COMPLETED` | Model stream ended normally and output passed validation | Can save complete result |
| `FAILED` | Stream errored or response invalid | Save error status and sanitized diagnostic code |
| `CANCELLED` | Subscriber cancelled before completion | Mark unfinished or discard content depending on policy |
| `TIMED_OUT` | Allowed duration exceeded | Mark timeout; do not treat received chunks as final result |

If you need to keep emitted content to support resuming or auditing, store it as a draft/partial record with an explicit status. Do not pass partial output into downstream business workflows as though the model completed.

### Recording Completion Status

Do not record `COMPLETED` inside `doOnNext`, because each chunk is only part of the content. Record completion only when the publisher ends normally and parsing/validation steps have succeeded. For flows with side effects, ensure commit happens only once.

If cleanup or audit logging must be asynchronous, chain that operation into the pipeline with an appropriate operator instead of launching a fire-and-forget task in `doFinally` and assuming it finished before the request ended.

## 10. Avoiding Unintended Subscriptions and Background Work

A common mistake is calling `subscribe()` inside a service:

```java
// Avoid for HTTP streaming: the service creates a detached subscription.
public void start(String question) {
    chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .subscribe(this::processChunk);
}
```

With this pattern, the caller does not receive a publisher to tie work lifecycle to the HTTP response. Client disconnects will not automatically cancel the detached subscription created by the service. If you genuinely need a background task independent of the client, design a proper job with an ID, status, timeout, cancellation endpoint, persistence, and resource management. Do not accidentally turn a streaming endpoint into an unmanaged background job.

For WebFlux controllers, return `Flux` so the framework subscribes. For services, return the publisher so callers decide how to compose and manage its lifecycle.

## 11. Observing Cancellation and Cleanup

Record metrics such as:

- Counts of streams started, completed, failed, cancelled, and timed out.
- Elapsed time from start to termination.
- Time to first chunk (time to first token/chunk).
- Number of chunks or bytes emitted before cancellation.
- Number of provider requests still active after the HTTP response ends.
- Active permits/connections and cleanup failures.
- Sanitized provider, model, task type, and prompt version.

Attach a request ID or trace ID to correlate controller, service, adapter, and provider calls. Do not log full prompts, API keys, Authorization headers, or personal data merely to diagnose disconnects.

### Distinguishing Cancel and Timeout in Metrics

A timeout operator can cancel upstream while emitting an error downstream. If you only count `CANCEL` in one place, you might not know a timeout occurred. Record the timeout at the timeout operator and record provider stream termination upstream. Use the same request ID to link both events.

### Warning on Metric Cardinality

Do not use question text, user ID, conversation ID, or request ID as metric labels. Those values can have huge cardinality and bloat the metrics system. Put identifiers into controlled logs/traces; metrics should only use bounded label sets such as provider, model family, task type, and outcome.

## 12. Testing Cancellation and Cleanup

### Unit Tests with `StepVerifier`

Reactor Test provides `StepVerifier` to verify that a publisher emits data and reacts when a subscriber cancels.

```java
StepVerifier.create(service.streamAnswer("Explain Spring AI"))
    .expectNextCount(1)
    .thenCancel()
    .verify();
```

This example requires the stream to emit at least one element before cancelling. In real tests, use a controllable fake or mocked provider stream to avoid calling a real model and depending on network speed.

### Verifying Cancellation Propagates Upstream

You can build a test publisher that records a callback when cancelled:

```java
AtomicBoolean upstreamCancelled = new AtomicBoolean();

Flux<String> source = Flux.<String>create(sink -> {
    sink.onCancel(() -> upstreamCancelled.set(true));
});

StepVerifier.create(source)
    .thenCancel()
    .verify();

assertThat(upstreamCancelled).isTrue();
```

This test verifies Reactor behavior on a simulated publisher. It does not prove a real provider stopped generating; that requires integration tests with the active adapter/transport and provider-side observation if possible.

### Testing Cleanup Across All Three Termination Paths

For resources managed with `usingWhen`, write tests for:

- Publisher completes: release is called.
- Publisher errors: error cleanup branch is called.
- Subscriber cancels: cancel cleanup branch is called.

Verify that permits or handles are returned exactly once and that cleanup errors do not mask the original cause if the publisher failed.

### Testing HTTP Disconnects

At the integration level, use a WebFlux test client or near-production test environment to open a stream and then cancel the subscription/close the connection. Verify the controller does not hold tasks indefinitely, cancellation is recorded, and resource counts return to baseline.

Disconnects through a proxy can behave differently from direct disconnects to the server. If production uses a gateway/load balancer, test or verify operations along that exact network path.

### Testing Timeouts and Partial Output

Simulate a publisher that emits several chunks and then stops emitting. Verify the timeout fires, upstream is cancelled, the result is not marked complete, and cleanup still runs. Test both timeout before the first chunk and timeout after partial content has been emitted.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `subscribe()` inside controller/service | Subscription detaches from HTTP lifecycle | Return `Flux` for WebFlux to manage |
| Handling only `onComplete` and `onError` | Misses cancellation | Use `doOnCancel` or `doFinally` |
| Cleaning up only in `doOnCancel` | Leaks resources on complete/error | Use lifecycle cleanup across all three terminal paths |
| Assuming Reactor cancel definitely stops the provider model | Provider generation and costs may continue | Verify adapter, HTTP client, and provider |
| Running blocking cleanup in `doFinally` | Blocks the event loop | Use fast cleanup or asynchronous mechanisms |
| Saving partial output as a complete result | Incomplete data enters business workflows | Track complete/error/cancel statuses |
| Using unbounded buffers | High RAM usage when clients read slowly | Bound buffers and handle backpressure |
| Sharing one publisher across multiple consumers unintentionally | Duplicate calls or improper data sharing | Clarify cold/hot, multicasting, and subscription lifecycle |
| Not testing disconnects through proxies | Resources may linger longer than expected | Test over a production-like network path |

## 14. Implementation Workflow for Cancellable Streams

When implementing a Spring AI streaming feature, follow this order:

1. Determine who owns the subscription: typically Spring WebFlux when the controller returns `Flux`.
2. Create separate prompts and streams per current request/subscription.
3. Avoid storing request data or conversation state in singleton fields.
4. Let cancellation propagate through the pipeline to the provider adapter.
5. Use `doFinally` for complete/error/cancel metrics and `doOnCancel` for cancel-specific handling.
6. Use `usingWhen` or equivalent lifecycle operators for resources needing asynchronous cleanup.
7. Set total and idle timeouts aligned with the provider, server, and proxy.
8. Bound buffers, avoid blocking, and enforce concurrency controls.
9. Clearly mark partial outputs; commit only when the stream completes and output passes validation.
10. Test complete, error, cancel, timeout, disconnect, cleanup, and concurrency.
11. Monitor in-flight requests, cancellations, cleanup duration, and post-disconnect usage.

## Conclusion

In Spring AI streaming, cancellation is a normal part of the request lifecycle. When a client disconnects or an operator cancels a subscription, Reactor can propagate the cancel signal back through the pipeline. `doOnCancel` helps handle cancellation; `doFinally` observes complete, error, and cancel; `usingWhen` manages resources needing asynchronous acquire/release.

Let WebFlux manage subscriptions by returning `Flux` from controllers, avoid manual `subscribe()` for HTTP streams, do not hold request state in singleton beans, and never treat partial outputs as complete results. Cancellation at the Reactor layer does not guarantee the provider stopped generating; verify actual adapter/transport behavior. Test all three termination paths, timeouts, and disconnects through proxies to ensure resources are freed and task statuses are recorded accurately.
