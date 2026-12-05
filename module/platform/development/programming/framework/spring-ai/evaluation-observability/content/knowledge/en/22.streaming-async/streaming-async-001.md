# Observation Lifecycle from Subscription to Completion or Cancellation in Spring AI

> **Chapter:** Streaming and Asynchronous Processing  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — learn to evaluate Spring AI application quality using datasets, relevance criteria, fact checking, RAG testing, and tool calling; and monitor metrics, traces, tokens, cost, and latency to detect quality regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Accurately describe the difference between **creating a publisher**, **registering a subscription**, **emitting the first data chunk**, and **ending a subscription** when Spring AI returns streaming data.
2. Distinguish Reactor's three termination paths `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`, and understand why observing only `doOnComplete` misses requests.
3. Place Micrometer `Observation` `start` and `stop` points corresponding to a single subscription, even when the user disconnects or downstream cancels the stream.
4. Measure time to first chunk, total stream duration, chunk count, and termination status; distinguish these measurements from **actual token usage, provider duration, client-side TTFT**, and cost.
5. Write tests with Reactor `StepVerifier` for complete/error/cancel, and reason about the impact of `retry`, `timeout`, `take`, backpressure, hot/cold publishers, and reactive context propagation.
6. Combine streaming data with traces, metrics, prompt/model/pipeline versions, and RAG evaluations to isolate faults across retrieval, content generation, and infrastructure.

## 1. From One API Call to Multiple Asynchronous Signals

In synchronous applications, an operation like `ChatModel.call(...)` typically returns a single result or throws an exception. A streaming call—for example, some Spring AI versions provide `ChatClient.prompt().user(...).stream().content()`—typically returns a `Flux<String>`. **Receiving a `Flux` does not mean the model has finished generating or even that a request has been sent to the provider.**

With a *cold* publisher, the typical flow is:

```mermaid
flowchart TD
    A["Create Flux / assembly"] --> B["subscribe()"]
    B --> C["onSubscribe(Subscription)"]
    C --> D["request(n) / backpressure"]
    D --> E["onNext(chunk) 0..N times"]
    E --> F{"Termination path"}
    F -->|onComplete| G["ON_COMPLETE"]
    F -->|onError| H["ON_ERROR"]
    F -->|cancel| I["CANCEL"]
    G --> J["doFinally: record outcome, stop observation"]
    H --> J
    I --> J
```

The `onComplete` and `onError` signals are terminal signals from the publisher to the subscriber; `cancel()` is an operation sent upstream from the subscriber to the `Subscription` to stop receiving data. **Cancel is not a normal `onComplete` event.**

In Reactor, `Flux.doFinally(...)` receives a `SignalType` when terminating via complete, error, or cancel. This is the appropriate aggregation point when an observation needs to be stopped even if the client has disconnected.

### An Illustrative Timeline

```text
t=0 ms      Service builds Flux and returns it to the HTTP layer
t=12 ms     HTTP layer subscribes -> starts the subscription observation
t=20 ms     Connection/provider call starts
t=180 ms    onNext("Pol")
t=201 ms    onNext("icy")
t=240 ms    onNext(" ...")
t=430 ms    onComplete -> doFinally(ON_COMPLETE) -> stop observation
```

In this example:

- **Flux assembly time:** not generation time, and should not be attributed as model latency.
- **Subscription duration:** roughly from t=12 to t=430, approximately 418 ms.
- **Time to first non-empty chunk:** roughly from t=12 to t=180, approximately 168 ms.
- **Chunk count:** 3 non-empty data emissions, **not synonymous** with 3 tokens.
- **Outcome:** completed; if the client disconnects at t=260, the outcome at the downstream point may be cancelled with no `onComplete`.

The numbers above are illustrative only and do not reflect the default latency of Spring AI or any specific provider.

## 2. Choosing the Measurement Unit: Request, Attempt, or Subscription?

One HTTP request does not necessarily correspond to exactly one subscription:

| Unit | Example | Diagnostic Meaning |
| --- | --- | --- |
| **User request** | A "Send" click in the UI | End-to-end latency, the result the user receives |
| **Subscription** | A subscriber registering on a `Flux` | Complete/error/cancel paths are actually observed at this boundary |
| **Model attempt** | A connection/call to the provider | Usage, provider errors, retries, incurred cost |
| **Tool attempt** | Calling retrieval, SQL, HTTP API, or tool | Latency/errors specific to the data source |
| **RAG pipeline run** | Retrieval → rerank → context → generation | Answer quality and evidence lineage |

For example, a request with `retry(2)`: the first call fails, the second fails, and the third succeeds. Depending on where instrumentation is attached, you might observe **three upstream subscriptions/attempts** and **one final completed request**. If all three are collapsed into "one error-free success", dashboards will hide the provider error rate and retry cost.

### Identifier Conventions

You should include:

- `request_id`: links all work for a single user request.
- `call_id` or `model_call_id`: one specific model call.
- `attempt_id` or `attempt_number`: one retry attempt.
- `subscription_id`: when multiple subscribers, multicasting, or replay need to be distinguished.
- `trace_id`: distributed trace identifier when tracing is enabled.

Do not put these unique IDs into **metric tags** (very high cardinality). You can store them in traces/logs or access-controlled audit stores; metric labels should only use `outcome`, pipeline group, model family, or other bounded values.

## 3. Why Not Start the Observation When Creating the Flux?

Most Reactor publishers are lazy: building the operator chain has not yet executed the data-producing logic. The snippet below has **no subscription**:

```java
Flux<String> stream = Flux.just("hello ", "world");
// subscribe has not been called yet, no onNext, not completed.
```

A common mistake:

```java
// DO NOT DO THIS: Observation starts when the service method is called
// even though no one may ever subscribe to the Flux.
Observation observation = Observation
        .createNotStarted("app.ai.stream", observationRegistry)
        .start();
return chatClient.prompt().user(question).stream().content()
        .doOnComplete(observation::stop);
```

The problems:

1. If the caller **never subscribes**, the observation is started and never stopped.
2. If the caller **cancels**, `doOnComplete` is not invoked.
3. If the publisher signals **onError**, `doOnComplete` is not invoked.
4. If there are **multiple subscriptions**, subscribers share a single `observation`; `stop` may be called incorrectly or individual runs cannot be distinguished.

The right approach is to create the observation inside `Flux.defer(...)` (or at an equivalent subscription lifecycle hook with managed state), and end it in `doFinally(...)` **belonging to that same subscription**.

### When to Place an Observation at the Request Rather Than the Subscription?

Not every measurement should start at subscribe. An **end-to-end HTTP** observation can start when the server receives the request to include authentication, payload construction, and serialization. A **stream subscription** observation starts at subscribe to measure the lifecycle of a specific stream. Both can coexist and form parent–child spans when tracing is properly configured.

Do not rename both measurements to the same `request_duration` and arbitrarily add or subtract them. They have different start times, scopes, and termination conditions.

## 4. Terminal Signals: Complete, Error, Cancel

| Signal in `doFinally` | Typically Occurs When | Outcome to Record | What Cannot Be Inferred |
| --- | --- | --- | --- |
| `SignalType.ON_COMPLETE` | Publisher sends `onComplete`, model stream reaches normal end at the measurement boundary | `completed` | That the user has seen all content on screen |
| `SignalType.ON_ERROR` | Publisher signals an error, such as provider timeout or malformed payload | `error`, plus allowed error category | That the provider definitely did not bill for already-generated output |
| `SignalType.CANCEL` | Subscriber cancels due to client disconnect, `take`, downstream timeout, UI navigation, or shutdown | `cancelled` | That the provider immediately stopped processing or refunded usage |

Placing an observation **upstream** or **downstream** of operators can yield different results:

```text
upstream source ---- [doFinally(A)] ---- timeout ---- [doFinally(B)] ---- subscriber

If timeout emits an error:
  A may see CANCEL because timeout cancels upstream.
  B may see ON_ERROR because timeout turns silence into TimeoutException.
```

Therefore, reports should not state only "stream outcome" without the **measurement point**. You can record `subscription_outcome` for the observed layer, `provider_attempt_outcome`, and `http_delivery_outcome` separately.

### Differences Between Reactor Hooks

| Hook | Useful For | Limitations |
| --- | --- | --- |
| `doOnSubscribe` | Knowing a subscription was established | Does not capture any terminal path |
| `doOnRequest` | Observing demand/backpressure | Demand count is not the number of chunks sent |
| `doOnNext` | Counting chunks, recording first-chunk timestamp | Not invoked if the publisher emits no items |
| `doOnComplete` | Knowing the stream completed normally | Does not run on error/cancel |
| `doOnError` | Recording errors and classifying exceptions | Does not run on pure cancel |
| `doOnCancel` | Knowing cancellation was requested | Does not replace completion/error measurement |
| `doFinally` | Aggregating complete/error/cancel and cleanup | Requires understanding operator placement; runs after terminal/cancel |
| `doOnTerminate` | Observing completion or error | **Does not cover cancellation** |

To capture complete outcomes, you typically use `doOnError` to record error details and `doFinally` to aggregate stats/stop. Do not rely solely on `doOnTerminate`.

## 5. Spring AI + Micrometer Example: One Observation per Subscription

This Java 17+ example uses common API concepts: Spring AI `ChatClient`, Project Reactor `Flux`, Micrometer `ObservationRegistry`, and `MeterRegistry`. **Exact Spring AI and observability library signatures should be verified against your project's dependency versions when implementing.** The snippet illustrates how to **wrap the subscription lifecycle**, without assuming Spring AI's default span names.

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public final class ObservedAiStreamingService {
    private final ChatClient chatClient;
    private final ObservationRegistry observationRegistry;
    private final MeterRegistry meterRegistry;

    public ObservedAiStreamingService(
            ChatClient chatClient,
            ObservationRegistry observationRegistry,
            MeterRegistry meterRegistry) {
        this.chatClient = chatClient;
        this.observationRegistry = observationRegistry;
        this.meterRegistry = meterRegistry;
    }

    public Flux<String> answerStream(String question) {
        // Each subscriber enters the defer supplier independently.
        // Do not create/start Observation outside defer.
        return Flux.defer(() -> {
            Observation observation = Observation
                    .createNotStarted("app.ai.stream.subscription",
                            observationRegistry)
                    .lowCardinalityKeyValue("pipeline", "rag-answer")
                    .start();

            long startedAtNs = System.nanoTime();
            AtomicBoolean firstNonEmptyChunkSeen = new AtomicBoolean(false);
            AtomicLong emittedChunks = new AtomicLong(0);

            Flux<String> source;
            try {
                // Place upstream assembly inside defer so synchronous exceptions
                // are represented as onError and pass through doFinally.
                source = chatClient.prompt()
                        .user(question)
                        .stream()
                        .content();
            } catch (RuntimeException ex) {
                source = Flux.error(ex);
            }

            return source
                    .doOnNext(chunk -> {
                        if (chunk != null && !chunk.isEmpty()) {
                            emittedChunks.incrementAndGet();
                            if (firstNonEmptyChunkSeen
                                    .compareAndSet(false, true)) {
                                long ttfcNs =
                                        System.nanoTime() - startedAtNs;
                                Timer.builder("app.ai.stream.first_chunk")
                                        .tag("pipeline", "rag-answer")
                                        .register(meterRegistry)
                                        .record(Duration.ofNanos(ttfcNs));
                            }
                        }
                    })
                    .doOnError(observation::error)
                    .doFinally(signal -> {
                        String outcome = switch (signal) {
                            case ON_COMPLETE -> "completed";
                            case ON_ERROR -> "error";
                            case CANCEL -> "cancelled";
                            default -> "other";
                        };

                        observation.lowCardinalityKeyValue(
                                "outcome", outcome);
                        observation.lowCardinalityKeyValue(
                                "had_chunk",
                                Boolean.toString(
                                        firstNonEmptyChunkSeen.get()));
                        try {
                            long durationNs =
                                    System.nanoTime() - startedAtNs;
                            Timer.builder("app.ai.stream.duration")
                                    .tag("pipeline", "rag-answer")
                                    .tag("outcome", outcome)
                                    .register(meterRegistry)
                                    .record(Duration.ofNanos(durationNs));

                            DistributionSummary.builder(
                                            "app.ai.stream.chunks")
                                    .baseUnit("chunks")
                                    .tag("outcome", outcome)
                                    .register(meterRegistry)
                                    .record(emittedChunks.get());

                            Counter.builder("app.ai.stream.terminated")
                                    .tag("outcome", outcome)
                                    .register(meterRegistry)
                                    .increment();
                        } finally {
                            // Still stop even if metric recording throws an error.
                            observation.stop();
                        }
                    });
        });
    }
}
```

### Reading the Example Accurately

1. `Flux.defer` creates **a separate observation for each subscription**; if no one subscribes, `answerStream` only returns a publisher without starting an observation.
2. `doFinally` stops the observation on **completed, error, or cancelled**. Do not rely on `doOnComplete` as the sole cleanup location.
3. `doOnError(observation::error)` records the exception on the observation at the measurement point; it **does not swallow the error**. The error still propagates downstream unless a downstream operator alters it.
4. `first_chunk` measures **time to the first non-empty chunk observed in the service**, not the exact TTFT/first token at the provider or the moment the browser actually renders it.
5. `emittedChunks` is the **count of non-empty `onNext` items**, not the token count. A string such as `"hello world"` may consist of multiple tokens, and a single token may be split across multiple transport chunks.
6. `duration` is measured from when the `defer` supplier runs until termination at the measurement boundary, which may include prompt/advisor construction if those steps execute at subscribe time; it does not necessarily include the time the HTTP request waited before subscription.
7. When `retry` wraps this method externally, each new attempt may create an additional subscription and observation. Count attempts separately rather than reporting the observation count as the number of user submissions.

**Code limitations:** This is an instrumentation example and does not yet handle storing audit metadata, retry policies, exporter failures, access-controlled logging, or parent–child trace integration across threads. In production, reuse/pre-configure meters to avoid rebuilding builders on every chunk and verify accuracy against an actual running pipeline. The code uses `ObservationRegistry` and `MeterRegistry`; for metrics/traces to be exported, appropriate handlers, registries, and exporters must be configured.

### Why Not Keep `Observation.Scope` Open Across the Stream?

With asynchronous processing, `onNext`, `onError`, and `doFinally` signals can run on **different threads**. You should not do this:

```java
// Avoid this pattern: Scope may be opened on thread A,
// then closed in doFinally running on thread B.
Observation.Scope scope = observation.openScope();
return flux.doFinally(signal -> scope.close());
```

`Observation.Scope` is typically bound to the active thread/context. Opening and closing a scope on different threads can produce **incorrect traces**, leaks, or lost context. Use a **Reactor Context + Micrometer Context Propagation** mechanism compatible with your runtime versions if you want parent observations/spans to stay attached across asynchronous boundaries.

## 6. Reactive Context, Parent–Child Spans, and Asynchrony

An observation defines the scope of work being measured; **trace propagation** determines whether spans emitted by retrieval, model calls, and tool calls belong to the same trace.

A request may have the following desired structure:

```text
HTTP request span
  └── RAG pipeline observation
        ├── vector search span
        ├── rerank span
        └── stream subscription observation
              ├── provider model attempt
              └── stream chunks / termination
```

If you only call `Observation.start()` inside `Flux.defer` **without propagating the parent observation through the reactive context**, the observation can still record metrics, but child spans will not automatically attach to the right parent. Depending on Micrometer, Reactor, Spring Boot, and instrument configuration, check:

- Where is the context set during request handling (`Reactor Context` or thread-local)?
- Is `io.micrometer:context-propagation` included and configured with the appropriate bridge?
- Is automatic context propagation enabled if supported by your Reactor version and explicitly opted into by the project?
- Do `publishOn`, `subscribeOn`, `flatMap`, `parallel`, or custom schedulers drop context on any branch?
- Do model and retrieval calls create child spans with the **correct trace ID** when executed on another thread?

An example using `Reactor Context` for **non-sensitive** correlation info:

```java
import reactor.core.publisher.Flux;

Flux<String> instrumented = Flux.deferContextual(context -> {
    String correlation = context.getOrDefault(
            "requestCorrelation", "not-provided");
    // Correlation can be linked to access-controlled events/logs.
    // Do not use high-cardinality correlation values as metric tags.
    return service.answerStream(question);
}).contextWrite(ctx -> ctx.put("requestCorrelation", "req-demo"));
```

The example above only illustrates the **Reactor Context mechanism** and does not automatically turn `requestCorrelation` into an active tracing scope. Calling `Hooks.enableAutomaticContextPropagation()` (if supported by your project/version) is a global option that must be tested and placed in an appropriate bootstrap location, not called arbitrarily inside individual requests.

### Verifying Traces in Practice

For a test trace, verify:

1. Do the HTTP/request span and stream subscription span have the correct parent–child relationship?
2. Do retrieval and model call spans correspond to the **correct subscription/call ID**?
3. When cancelled, are spans properly closed instead of left open indefinitely?
4. Do retries create separate attempt spans that remain linked to the request?
5. After scheduler switches, are there orphan spans or request IDs leaked from another thread?

Checking that "a trace ID appears in the console" is not enough; inspect the trace structure and lifecycle.

## 7. Measuring Time to First Chunk, Total Duration, and Cost

Streaming produces multiple timestamps; metric names should describe **exact boundaries**.

| Measurement | Start → End | Used For | Notes |
| --- | --- | --- | --- |
| **Time to first non-empty chunk (TTFC)** | Subscription → first non-empty `onNext` | Initial responsiveness of the service | Not guaranteed to be the first token or bytes reaching the client |
| **Time to first token (TTFT)** | Defined provider boundary → first token reported by provider | Initial responsiveness of the model | Cannot be inferred solely from `Flux<String>` chunks |
| **End-to-end streaming latency** | HTTP request received → client receives end of stream | Full request experience | Must also be measured at client/transport for final receipt time |
| **Subscription duration** | Subscription start → complete/error/cancel | Reactive stream lifecycle | Cancelled runs often have short durations that do not reflect provider cost |
| **Time between chunks** | Previous `onNext` → next `onNext` | Detecting stalls or buffering | Backpressure and transport can affect this |
| **Output token usage** | Token count per provider/report | Billing and resource consumption | Do not substitute chunk count or character length |
| **Estimated cost/request** | Computed from usage and price table/version | Comparing pipelines/models | Cancelled streams may lack final usage |

### Do Not Mix Data Categories

A single stream might emit 20 chunks and 120 output tokens; `chunks=20` is not `output_tokens=20`. When using `ChatClient...stream().content()`, you usually receive only text content with application-level metadata stripped. If you need usage, use the API returning a stream of `ChatResponse` (when supported by your version/provider), response metadata, or provider billing data; **do not assume metadata appears on every chunk**.

If a stream is cancelled mid-flight, the provider may have already processed additional tokens without returning final usage. Report **usage unavailable/partial** or a clearly labeled estimate; do not default cost to 0.

### Reading p95 Correctly

Suppose 1,000 subscriptions have:

| Outcome | Count | Share |
| --- | ---: | ---: |
| `completed` | 700 | 70% |
| `cancelled` | 220 | 22% |
| `error` | 80 | 8% |

If you take the p95 duration of only the **700 completed** runs, that number describes the latency of completed streams, **not** all 1,000 subscriptions. A stream cancelled after 40 ms can make average duration look better while the user actually received no answer. Report p50/p95 broken down by outcome, along with error/cancel rates and completion rate.

Do not assume every cancellation represents a bad experience: users may intentionally stop once they have seen enough information, or the application may intentionally use `take(1)` to fetch the first update. Concluding UX quality requires behavioral context and clear measurement boundaries.

## 8. Cancellation and Backpressure in Practice

### 8.1. Common Causes of Stream Cancellation

- The user clicks **Stop generating**, closes the page, or navigates to another route.
- The HTTP/SSE/WebSocket connection drops; the server cancels the upstream subscription upon detecting disconnect.
- Downstream calls `take(1)`, `next()`, or `takeUntil(...)` after receiving enough data.
- `timeout(...)` emits an error downstream and cancels upstream.
- Cancellation due to shutdown, gateway timeout, reverse proxy, or application policy.

At a single layer, different causes may all show up as `CANCEL`. Do not infer "user clicked stop" from `SignalType.CANCEL`; if classification is needed, record an additional **reason** from a trusted HTTP/UI/tool layer.

### 8.2. Backpressure Is Not an Error

Reactive Streams allows subscribers to call `request(n)` to regulate how many items they wish to receive. When downstream is slow, backpressure-aware publishers can pace data delivery. However, not every transport or model provider supports pausing token generation in lockstep with downstream demand.

You can observe demand:

```java
Flux<String> observed = source
        .doOnRequest(n -> {
            // Demand can be recorded in buckets; do not create high-cardinality
            // metrics for every raw n value on every request.
        })
        .doOnCancel(() -> {
            // Cancellation requested; aggregate outcome in doFinally.
        })
        .doFinally(signal -> {
            // ON_COMPLETE / ON_ERROR / CANCEL.
        });
```

Do not call `collectList()` or `blockLast()` inside an HTTP streaming path just to obtain aggregated text for evaluation: doing so defeats streaming benefits, buffers large payloads in memory, or blocks the event loop if used in the wrong context.

### 8.3. Streams Cancelled Before and After the First Chunk

| Scenario | Emitted Chunks | Valid TTFC? | Outcome |
| --- | ---: | --- | --- |
| Model returns full content | Many | Yes | completed |
| Model completes without emitting a chunk | 0 | No; report N/A | completed |
| Client cancels immediately | 0 | No; report N/A | cancelled |
| Client cancels after receiving partial output | Many | Yes | cancelled |
| Provider fails before first chunk | 0 | No; report N/A | error |
| Provider fails after a few chunks | Many | Yes | error |

The table shows that **missing TTFC** does not automatically mean the model was slow: it could have completed empty, errored, or been cancelled before emitting a chunk. When measuring quality/usage, always pair TTFC with the outcome.

## 9. Retry, Timeout, and Fallback Change What Outcome Means

Operators can transform termination paths:

```java
Flux<String> withTimeoutAndRetry = service.answerStream(question)
        .timeout(Duration.ofSeconds(12))
        .retry(2);
```

With this configuration:

1. `retry(2)` can re-subscribe to the source up to two times **after the initial failure**, meaning up to three attempts total.
2. `timeout` emits a `TimeoutException` downstream when exceeded while cancelling the upstream subscription.
3. An observation **inside** `answerStream` may see `CANCEL` when `timeout` cancels upstream, while the final subscriber sees `ON_ERROR` if retries are exhausted.
4. If a retry occurs after chunks have already been sent to the client, the user may receive **duplicated content** or an answer that abruptly switches direction. Do not blindly apply retry to an already-emitting stream without a replay/deduplication strategy.
5. Separate attempts can incur **separate tokens and costs**, even when only the final attempt produces a successful answer.

This is a **mechanism illustration** and not a recommended retry configuration for every application. With non-idempotent providers or side-effecting tools, retries can execute actions multiple times; place retries at a validated level and under vetted error conditions.

### Example of Fallback Changing the Outcome

```java
Flux<String> visible = service.answerStream(question)
        .onErrorResume(ex ->
                Flux.just("Unable to generate an answer right now."));
```

At the `answerStream` boundary, the original attempt may end with **ON_ERROR**. At the `visible` boundary after `onErrorResume`, the subscriber receives the fallback message followed by **ON_COMPLETE**. Both are accurate observations **at two different boundaries**. If a dashboard only counts final completed streams, provider failures will be masked.

## 10. Combining with RAG, Tool Calling, and Quality Evaluation

A streaming RAG request may execute retrieval and tool calls before emitting the first chunk, or perform multiple model call turns. Therefore, a large TTFC is not by default caused by a slow model.

```text
request req-500
  search_documents      80 ms
  rerank                65 ms
  context_assembly      22 ms
  model attempt         subscribe
    first nonempty chunk after 210 ms
    12 chunks emitted
    client disconnect
    doFinally(CANCEL)
  evaluation
    outcome = partial_answer
    full_answer_quality = NOT_JUDGED
```

For RAG quality requirements, distinguish:

- **Retrieval quality:** are the retrieved sources relevant and sufficient according to `Recall@K`, `Precision@K`, and golden labels?
- **Final prompt evidence:** which chunks/passages were actually inserted into the prompt of the **streaming model call turn**?
- **Partial answer:** are the claims emitted prior to cancellation grounded/properly cited? This can only be scored if a sufficient snapshot of the emitted text and an appropriate rubric are available.
- **Final answer:** exists only upon completion; an **incomplete** answer must not be scored for completeness as if it were a finished answer.
- **Tool calling:** tool errors, retries, returned sources, and post-tool model calls must have distinct `call_id`/`tool_call_id` values.

### Classifying Evaluation Results When a Stream Is Incomplete

| Outcome | What Can Be Scored? | What Should Not Be Scored This Way? |
| --- | --- | --- |
| completed | Full answer correctness, completeness, groundedness, citation support | Do not assume quality is good just because it completed |
| cancelled after several chunks | Partial-claim groundedness, emitted length, cancel reason if available | Do not blame the model for "full answer incomplete" if the user intentionally stopped |
| cancelled before first chunk | Pipeline/transport outcome and latency to cancel | Do not assign answer relevance = 0 when no answer existed |
| error after partial content | Partial-claim correctness, failure stage, retry attempts | Do not equate with a valid refusal due to missing evidence |
| error before first chunk | Provider/retrieval/tool failures and availability | Do not auto-score factual correctness |

When scoring streaming answers, you need a **finalization** event (or confirmation of full completion) to know the text is complete. Concatenating all chunks and assuming they form a complete answer will distort metrics on cancelled/errored requests.

## 11. Testing the Lifecycle with Reactor StepVerifier

To test instrumentation without calling a real LLM, first use deterministic fake publishers for completion, error, and cancellation. The snippet below uses Reactor Test (`reactor-test`), JUnit 5, and `SignalType`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

public class StreamingLifecycleSignalsTest {

    @Test
    void completionIsObserved() throws Exception {
        AtomicReference<SignalType> last = new AtomicReference<>();
        CountDownLatch finalized = new CountDownLatch(1);
        Flux<String> flux = Flux.just("a", "b")
                .doFinally(s -> {
                    last.set(s);
                    finalized.countDown();
                });

        StepVerifier.create(flux)
                .expectNext("a", "b")
                .verifyComplete();
        assertTrue(finalized.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.ON_COMPLETE, last.get());
    }

    @Test
    void errorIsObserved() throws Exception {
        AtomicReference<SignalType> last = new AtomicReference<>();
        CountDownLatch finalized = new CountDownLatch(1);
        Flux<String> flux = Flux.<String>error(
                        new IllegalStateException("provider failed"))
                .doFinally(s -> {
                    last.set(s);
                    finalized.countDown();
                });

        StepVerifier.create(flux)
                .expectError(IllegalStateException.class)
                .verify();
        assertTrue(finalized.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.ON_ERROR, last.get());
    }

    @Test
    void cancellationIsObserved() throws Exception {
        AtomicReference<SignalType> last = new AtomicReference<>();
        CountDownLatch finalized = new CountDownLatch(1);
        Flux<String> flux = Flux.<String>never()
                .doFinally(s -> {
                    last.set(s);
                    finalized.countDown();
                });

        StepVerifier.create(flux)
                .thenCancel()
                .verify();
        assertTrue(finalized.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.CANCEL, last.get());
    }
}
```

**Why `CountDownLatch`?** `doFinally` can run after the terminal signal is delivered downstream; a test that verifies with `StepVerifier` and immediately reads `AtomicReference` can occasionally race. The latch makes test results deterministic. The 1-second timeout in the test is only an internal callback wait limit adjustable to the test environment; it is not an application SLA.

### Additional Test Cases

| Test | Publisher/Operator | Expectation |
| --- | --- | --- |
| No subscribe | Build publisher without calling `subscribe` | Observation has not started; no termination metric |
| Single completed subscriber | `Flux.just("a","b")` | One observation started/stopped, outcome completed |
| Two cold subscribers | Subscribe twice to `Flux.defer(...)` | Two independent observations |
| Cancel before first chunk | `Flux.never()` + `thenCancel` | cancelled, chunk count 0, no TTFC |
| Cancel after chunk | `Flux.just("a","b").take(1)` | Upstream may see CANCEL; downstream may see completed |
| Error after first chunk | `Flux.concat(Flux.just("a"), Flux.error(...))` | error; partial chunks present |
| Fallback after error | `onErrorResume` | Distinguish upstream error and downstream completed |
| Timeout | `timeout` with virtual time | Downstream error, upstream cancel; no real-time waiting |
| Retry | `retry(2)` with publisher failing a few times then succeeding | Attempts counted separately, final request may complete |
| Scheduler switch | `publishOn`, `subscribeOn` | Parent trace/correlation preserved and scope not closed on wrong thread |
| Empty stream | `Flux.empty()` | completed, no TTFC |
| Client disconnect | HTTP/WebFlux integration test | Cancellation propagates upstream, observation terminates |

In Reactor Test, `StepVerifier.withVirtualTime(...)` helps simulate delays/timeouts without waiting on a wall clock, provided schedulers and publishers in the test are created inside the supplier so they use virtual time. Do not use virtual time to evaluate real provider latency.

### Testing Stream Observations Independently of Provider APIs

You can define an internal interface returning `Flux<String>` or a fake `ChatClient`/adapter to force all three termination modes. Assert `Observation.start/stop` counts and `MeterRegistry` outputs per subscription, including retries. Testing operators individually does not prove that the Micrometer exporter sends spans properly; add an integration test with a real registry/tracing handler.

## 12. HTTP/SSE Streaming: Where Does the Observation End?

In a Spring WebFlux application, a controller can return a `Flux` as Server-Sent Events (SSE). Illustrative example:

```java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class StreamingAnswerController {
    private final ObservedAiStreamingService service;

    public StreamingAnswerController(ObservedAiStreamingService service) {
        this.service = service;
    }

    public record AskRequest(String question) {}

    @PostMapping(
            path = "/api/answer/stream",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> stream(
            @RequestBody AskRequest request) {
        return service.answerStream(request.question())
                .map(text -> ServerSentEvent.builder(text).build());
    }
}
```

Spring WebFlux subscribes to the publisher when handling the response according to the framework's reactive model. When the client disconnects, cancellation **typically** propagates upstream, though detection timing depends on server, proxy, socket, and buffer settings; integration tests should verify actual behavior. `doFinally(CANCEL)` in the service indicates that the upstream subscriber cancelled, **not whether each chunk reached the browser**.

POST SSE requires a client capable of reading streaming responses (such as the Fetch API); native browser `EventSource` typically uses GET. For questions containing private data, POST avoids putting raw question text in the URL; authentication, authorization, and payload protection are still required.

### Two Kinds of Completion Time

1. **Upstream stream finalized:** the service observes complete/error/cancel and stops the observation.
2. **HTTP delivery finalized:** server/client finishes delivering bytes to the user, which may lag behind, fail independently, or be buffered.

To evaluate user experience, cross-reference transport/client telemetry rather than treating the service's `doFinally(ON_COMPLETE)` as conclusive proof that the user read the entire response.

## 13. Streaming Observability and Regressions Across Versions

When changing prompts, models, or the RAG pipeline, do not compare chunk emission speed alone. On the same test suite and requirements, one configuration might achieve lower TTFC while increasing errors/cancellations or degrading answer accuracy.

A suggested per-subscription record:

```json
{
  "run_id": "stream-eval-001",
  "request_id": "req-example-22",
  "call_id": "req-example-22-answer-1",
  "attempt_number": 1,
  "observation_boundary": "reactor_content_subscription",
  "termination_signal": "CANCEL",
  "outcome": "cancelled",
  "had_nonempty_chunk": true,
  "emitted_chunk_count": 12,
  "time_to_first_chunk_ms": 190,
  "subscription_duration_ms": 600,
  "provider_token_usage": null,
  "usage_state": "unavailable_after_cancel",
  "corpus_version": "policy-v3",
  "prompt_version": "answer-v5",
  "model_version": "model-a",
  "pipeline_version": "rag-stream-v2",
  "final_context_manifest_ref": "audit://example/req-22/call-1",
  "evaluation": {
    "partial_claim_groundedness": "NOT_JUDGED",
    "full_answer_completeness": "NOT_APPLICABLE"
  }
}
```

This is an **illustrative schema and sample data**, not a default event emitted automatically by Spring AI. Fields like `request_id` and `call_id` can live in traces/audit logs rather than metric labels. If partial answers contain sensitive data, do not store raw chunks in span attributes; store a reference to an access-controlled, encrypted store if analysis is required.

| Metric on Same Test Suite (Hypothetical) | Version A | Version B | Investigation Question |
| --- | ---: | ---: | --- |
| Completion rate | 94% | 88% | Why does B have more cancellations/errors? |
| Cancellation rate | 3% | 7% | Did UI, timeout, or measurement change? |
| Error rate | 3% | 5% | Provider/tool error or operator-transformed error? |
| p95 TTFC of streams with chunks | 420 ms | 310 ms | B responds faster initially, but on the same population? |
| p95 subscription duration of completed | 2.0 s | 2.5 s | B takes longer to finish |
| Grounded answer rate on completed | 0.89 | 0.86 | Did content quality degrade? |
| Cost per successful answer | 0.012 USD | 0.016 USD | Which step increased retries/reranker/usage? |

Do not draw conclusions from the summary table alone. Version B might emit the first chunk faster yet deliver fewer complete answers to users; correlate errors by stage, client cancellations, provider attempts, and quality data. `Grounded answer rate` on completed streams alone may suffer from **selection bias** if harder questions are cancelled and excluded from evaluation.

### Controlled Comparison Workflow

1. Fix `dataset`, corpus, queries, permissions, prompt, and model if testing transport/streaming changes alone.
2. Record `publisher boundary`, subscription/attempt IDs, terminal reason, time to first chunk, time to terminal, and chunk count.
3. Measure provider/tool calls, input/output tokens, retries, and cost at the layer where they are actually reported.
4. Score **full answers** only on completed outputs; define partial evaluation separately.
5. Separate completed/cancelled/error when reporting latency and quality, including the rate of missing usage.
6. Use consistent instrumentation rules and judge versions when comparing pipeline/model/prompt versions.
7. Inspect cases whose outcome shifted from completed to cancelled/error, especially after changing timeouts, buffers, or reconnect behavior.

## 14. Instrumentation Mistakes to Avoid

| Implementation Mistake | Consequence | Fix |
| --- | --- | --- |
| Starting observation on publisher creation | Unsubscribed streams leave dangling observations | Start inside `Flux.defer` or subscription lifecycle hook |
| Stopping only in `doOnComplete` | Error/cancel fails to close the observation | Use `doFinally` for cleanup |
| Sharing one observation across subscribers | Mixes latency, outcomes, and spans | Create separate state per subscription |
| Opening Scope on thread A and closing on thread B | Context leak or wrong parent span | Use compatible Reactor context propagation |
| Treating `ON_COMPLETE` as "client read everything" | Overstates user experience | Measure transport/client separately |
| Treating `CANCEL` as always a provider fault | Misdiagnosis | Record boundary, downstream reason, and timeout policy |
| Collapsing retry attempts into one success outcome | Hides provider errors, cost, and latency | Measure each attempt and request-level outcome |
| Treating chunk count as token count | Wrong cost estimates | Use provider usage and missing/partial status |
| Scoring partial answers as full answers | Misjudges completeness | Separate partial quality and full quality |
| Putting request IDs or raw chunks in metric labels | High cardinality, data leakage | Use low-cardinality labels; keep evidence in access-controlled store |
| Forgetting to test cold/hot/`share`/`cache` | Subscription count diverges from provider call count | Document publisher semantics and measurement point |

### Hot Publishers and Shared Subscriptions

With `share()`, multiple subscribers can receive items from **one upstream subscription**; with `cache()`, late subscribers may receive replayed items without triggering a new provider call. Whether an observation sits before or after `share/cache` dramatically changes observed counts and durations.

Therefore ask: **"Are we measuring the UI subscriber, the upstream provider call, or both?"** Place instrumentation at the appropriate boundary and verify with multi-subscriber tests.

## 15. Practice Exercise

Suppose a Spring AI streaming endpoint answers policy questions. Three hypothetical runs:

| Run | Events | Additional Info |
| --- | --- | --- |
| **A** | Subscribed at 0 ms, first chunk at 150 ms, completed at 1,200 ms | 25 chunks, provider usage present |
| **B** | Subscribed at 0 ms, first chunk at 210 ms, client cancelled at 600 ms | 8 chunks, no final usage |
| **C** | Subscribed at 0 ms, provider errored at 800 ms, no chunks emitted | Network error, no answer |

**Questions:**

1. What `SignalType` does `doFinally` receive for A, B, and C?
2. Compute TTFC and subscription duration for each run; when is TTFC `N/A`?
3. Why must B not be scored as "answer missing content" using the same completeness rubric as A?
4. If in B the client timed out while the upstream observation saw `CANCEL`, what signal might downstream observe?
5. If the system implements `retry(2)` for C, what additional data should be recorded?
6. Name three ways to test the lifecycle and two types of telemetry that must be linked to diagnose a spike in cancellations.

### Reference Answers

1. A is `ON_COMPLETE`; B is `CANCEL`; C is `ON_ERROR` **at the subscription boundary shown in the table**.
2. A: TTFC 150 ms, duration 1,200 ms. B: TTFC 210 ms, duration 600 ms. C: TTFC **N/A** because no chunk was emitted, duration 800 ms.
3. B never emitted a final answer; full-answer completeness does not apply in the same sense. You can evaluate groundedness of the already-emitted claims if a partial snapshot and matching rubric are retained.
4. If a downstream `timeout` operator emits `TimeoutException`, downstream may see `ON_ERROR` while upstream is cancelled and sees `CANCEL`.
5. Record `attempt_number`, each terminal signal, errors, subscription duration, usage/cost if available, emitted output, and the request-level outcome; avoid replaying content that causes duplicates on the client.
6. Test `Flux.just` + complete, `Flux.error` + error, and `Flux.never` + cancel with `StepVerifier`; add integration tests for client disconnect and timeout. Link **per-stage/per-attempt traces** with **outcome, latency, and retry metrics**, then compare quality across completed and partial runs.

## Takeaways

- **A publisher is not execution:** cold streams only start running upon subscription; start observations per subscription, not at `Flux` assembly time.
- **Complete/error/cancel are three distinct termination paths:** use `doFinally` to close observations in all three; `doOnComplete` is insufficient.
- **Each boundary has its own meaning:** provider attempt, Reactor subscription, HTTP delivery, and user request can have different outcomes, especially with timeout/retry/fallback.
- **Do not hold a thread-local Scope across asynchronous boundaries:** verify Micrometer–Reactor context propagation and parent–child span relationships.
- **Measure the right quantities:** TTFC differs from TTFT, chunks differ from tokens; cancellation does not guarantee zero cost; break down p95 and quality by outcome.
- **Connect streaming with evaluation:** score full answers only upon completion, evaluate partial answers separately, and link traces, prompt/model/corpus versions, RAG evidence, tokens, cost, and latency to pinpoint the source of regressions.
