# Measuring Time to First Response and Time to Completion

In the **SPRING_AI_CORE** module, a Spring Boot application can call a model via `ChatModel` or `ChatClient` either synchronously or via streaming. To evaluate user experience and processing capacity, measuring only the total request duration is not enough. With streaming, users care about when the first content appears; operations teams also need to know when the entire stream finishes, whether it failed, or whether it was cancelled.

Two key metrics are **time to first chunk** (the time from starting the call until the application receives the first content chunk) and **time to completion** (the time from starting the call until the stream completes normally). Many sources refer to the first metric as time to first token (TTFT), but Spring AI's `Flux<String>` emits chunks whose size depends on the adapter/provider; a single chunk does not necessarily correspond to exactly one token. Therefore, name metrics accurately after what the application actually observes.

After this lesson, learners can:

- Distinguish time to first response, model stream completion time, and end-to-end HTTP duration.
- Understand why `ChatClient.call()` measures total latency but does not provide TTFT.
- Measure the first chunk and terminal state of a `Flux` using a monotonic clock.
- Distinguish completion, error, and cancellation when computing latency.
- Measure at the controller, provider, and client layers to identify real-world latency.
- Record histograms, percentiles, and low-cardinality performance dimensions.
- Analyze causes of high TTFT or prolonged completion time.
- Test measurements with simulated publishers without depending on a real model.

## 1. Timestamps to Distinguish

An AI request goes through multiple stages: the client sends the request, the application receives and authenticates it, the application may wait on a limiter/queue, calls the provider, receives chunks, transfers data over HTTP, and finally the client finishes receiving the response. If you record only one number, it is very hard to tell where latency occurs.

| Milestone | Meaning | Typical Measurement Point |
|---|---|---|
| Request received | The application starts handling the HTTP request. | Filter/interceptor or controller. |
| Model call started | Calling `ChatClient`/provider begins. | Application service or provider adapter. |
| First chunk received | The application receives the first content chunk from the publisher. | `doOnNext` on `Flux<String>`. |
| Model stream completed | The publisher completes normally after emitting all content. | `doOnComplete` or `doFinally(ON_COMPLETE)`. |
| HTTP response completed | The server finishes writing the response. | Web server/HTTP instrumentation. |
| First event observed by client | The client actually receives the first event/chunk. | Browser/mobile/HTTP client. |

These milestones produce different metrics:

- **Application TTFC:** time from starting the model call to the first content chunk received by the application.
- **End-to-end TTFC:** time from when the client sends the request until the client actually receives the first event/chunk.
- **Model stream duration:** time from starting the model call until the publisher completes normally.
- **HTTP total latency:** time from when the request arrives at the application until the HTTP response finishes sending.

Do not conflate these metrics. `doOnNext` measures when a chunk arrives at the application; it does not prove the chunk has been flushed through proxies and rendered in the browser. If you need to measure user experience, you must take measurements on the client side.

## 2. Defining Time to First Token and Time to First Chunk

In model systems, TTFT usually refers to the interval from when a request is sent until the first token is emitted. However, an application's streaming abstraction may group multiple tokens into a single chunk, or a provider may send metadata events before sending text. Therefore, you must define precisely which event counts as "first".

For `Flux<String>` from `ChatClient.stream().content()`, a practical and testable definition is:

\[
TTFC = t_{first\_nonempty\_chunk} - t_{model\_call\_started}
\]

If the adapter provides genuine token deltas and the application observes individual tokens, you can name the metric TTFT. If the adapter emits text chunks, use TTFC or `time_to_first_content_chunk` to avoid claiming precision beyond the available data.

The first chunk should be defined consistently. For example, count only chunks with content (`chunk != null && !chunk.isEmpty()`), skipping metadata events or heartbeats if the pipeline can emit them. Do not use `isBlank()` if whitespace is a valid part of the stream and the metric is defined as the first text chunk.

## 3. Completion Time Has Multiple Scopes

With streaming, there are at least two completion points:

- **Model stream completion:** the publisher completes normally after the model has emitted all content provided by the integration.
- **HTTP/client completion:** the server or client finishes transmitting/reading the response.

These two points can differ due to serialization, buffering, flushing, network transfer, and client consumption speed. If the publisher errors or the subscriber cancels, that is not a successful completion. You must record outcomes separately so completion percentiles are not mixed with timeouts or cancellations.

With synchronous endpoints using `ChatClient.call()`, the application only receives content once the call finishes. You can measure the total call duration, but you cannot measure the first token/chunk timestamp from this API. To measure TTFC, use a streaming API or provider-layer instrumentation that exposes the first event.

## 4. Using a Monotonic Clock to Measure Duration

Measure durations with `System.nanoTime()`, not by subtracting two `System.currentTimeMillis()` values. `nanoTime()` is a monotonic clock suitable for elapsed intervals; its value is not a wall-clock date/time timestamp and should not be logged as a calendar time.

```java
long startedAt = System.nanoTime();

String answer = chatClient.prompt()
    .user(question)
    .call()
    .content();

long durationNanos = System.nanoTime() - startedAt;
long durationMillis = durationNanos / 1_000_000;
```

The code above measures the duration of the synchronous call from right before `call()` until the content is returned. It does not measure HTTP time from when the client started sending the request, nor does it measure TTFC. If you want to measure end-to-end inside the application, start the clock in a filter/controller and stop it at the appropriate response completion point.

## 5. Measuring Total Latency for ChatClient.call()

For synchronous tasks, you can measure model call duration in the application service:

```java
import java.time.Duration;

public interface AiLatencyRecorder {
    void recordSynchronousCompletion(String requestId, Duration elapsed);
    void recordSynchronousFailure(String requestId, Duration elapsed, String failureKind);
    void recordFirstChunk(String requestId, Duration elapsed);
    void recordStreamCompleted(String requestId, Duration elapsed);
    void recordEmptyStream(String requestId, Duration elapsed);
    void recordStreamFailed(String requestId, Duration elapsed);
    void recordStreamCancelled(String requestId, Duration elapsed);
}
```

This is an observation contract defined by the application. `failureKind` should be a bounded set of failure categories such as `timeout`, `rate_limited`, or `provider_error`, not the verbatim exception message.

```java
import java.time.Duration;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class TimedAssistantService {

    private final ChatClient chatClient;
    private final AiLatencyRecorder latencyRecorder;

    public TimedAssistantService(
            ChatClient chatClient,
            AiLatencyRecorder latencyRecorder) {
        this.chatClient = chatClient;
        this.latencyRecorder = latencyRecorder;
    }

    public String answer(String requestId, String question) {
        long startedAt = System.nanoTime();
        try {
            String answer = chatClient.prompt()
                .user(question)
                .call()
                .content();

            Duration elapsed = Duration.ofNanos(System.nanoTime() - startedAt);
            latencyRecorder.recordSynchronousCompletion(requestId, elapsed);
            return answer;
        }
        catch (RuntimeException exception) {
            Duration elapsed = Duration.ofNanos(System.nanoTime() - startedAt);
            latencyRecorder.recordSynchronousFailure(
                requestId, elapsed, classifyFailure(exception)
            );
            throw exception;
        }
    }
}
```

`AiLatencyRecorder` is an application-defined interface. The code records successes and failures separately so not every call is treated as a successful completion. In a real application, do not pass entire exceptions or prompt contents into metrics; the recorder should only take normalized failure categories.

`classifyFailure(exception)` in the example is an internal application method that maps an exception to a bounded failure category. Do not use the exception message as a metric label because messages can contain per-request variable data or sensitive information.

If the service also performs validation, moderation, or data queries before/after the model, measure those stages separately. Total service time may be longer than provider call time; having both metrics helps isolate the non-model overhead.

## 6. Measuring First Chunk and Completion Time with Flux

To measure when the application receives the first chunk, start the clock when subscription actually begins. `Flux.defer(...)` creates a timestamp per subscription, avoiding shared timestamps across multiple subscribers.

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

@Service
public class StreamingAssistantService {

    private final ChatClient chatClient;
    private final AiLatencyRecorder latencyRecorder;

    public StreamingAssistantService(
            ChatClient chatClient,
            AiLatencyRecorder latencyRecorder) {
        this.chatClient = chatClient;
        this.latencyRecorder = latencyRecorder;
    }

    public Flux<String> stream(String requestId, String question) {
        return Flux.defer(() -> {
            long startedAt = System.nanoTime();
            AtomicBoolean firstChunkSeen = new AtomicBoolean(false);

            return chatClient.prompt()
                .user(question)
                .stream()
                .content()
                .doOnNext(chunk -> {
                    if (chunk != null && !chunk.isEmpty()
                            && firstChunkSeen.compareAndSet(false, true)) {
                        Duration ttfc = Duration.ofNanos(
                            System.nanoTime() - startedAt
                        );
                        latencyRecorder.recordFirstChunk(requestId, ttfc);
                    }
                })
                .doFinally(signal -> {
                    Duration elapsed = Duration.ofNanos(
                        System.nanoTime() - startedAt
                    );

                    if (signal == SignalType.ON_COMPLETE) {
                        if (firstChunkSeen.get()) {
                            latencyRecorder.recordStreamCompleted(requestId, elapsed);
                        }
                        else {
                            latencyRecorder.recordEmptyStream(requestId, elapsed);
                        }
                    }
                    else if (signal == SignalType.ON_ERROR) {
                        latencyRecorder.recordStreamFailed(requestId, elapsed);
                    }
                    else if (signal == SignalType.CANCEL) {
                        latencyRecorder.recordStreamCancelled(requestId, elapsed);
                    }
                });
        });
    }
}
```

`AiLatencyRecorder` represents the application's metric/log recorder. Its interface methods must be implemented according to the observability system in use. This example measures the first non-empty chunk and the duration until the publisher terminates. `doFinally` distinguishes `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`; do not record cancellations as successful completions.

If the publisher completes without emitting any chunk, the application records an empty stream and has no TTFC. If the stream errors before the first chunk, record the error without defaulting TTFC to 0. Each subscription has its own timestamp and `AtomicBoolean`, so each retry or new subscriber should have its own attempt ID to avoid merging separate invocations.

## 7. Measuring End-to-End on the Client Side

Measuring in the application service does not fully reflect what the user perceives. For example, the application might receive the first chunk after 800 ms, yet a reverse proxy buffers the response so the browser receives data only after 2 seconds.

With SSE or HTTP streaming, you can measure on the client:

1. Record the timestamp right before sending the request.
2. Record when response headers arrive.
3. Record when the first content event/chunk is read.
4. Record when the complete event is received or the stream closes.
5. Distinguish normal completion, HTTP errors, and client aborts.

In the browser, use `performance.now()` for monotonic duration measurement. When reading a `fetch()` response body, count the first content chunk only after parsing the protocol framing; a single network chunk can contain multiple SSE events or only part of an event. Do not equate TCP chunk boundaries with model chunk boundaries.

If the API uses SSE, you can emit distinct `chunk`, `complete`, and `error` events. The client should mark completion only when receiving the complete event or when the protocol confirms normal termination. Losing the connection without a complete event should be treated as an interrupted state.

## 8. Distinguishing Measurement Intervals Within a Request

A system can record multiple timers for the same request:

| Metric | Formula | Purpose |
|---|---|---|
| `ai.request.duration` | HTTP response complete − request received | Total time the application spends processing the request. |
| `ai.model.call.duration` | Model call complete − model call started | Synchronous provider call duration. |
| `ai.stream.time_to_first_chunk` | First non-empty chunk − model call started | Wait time for first content at the application boundary. |
| `ai.stream.duration` | Stream complete − model call started | Normal stream completion duration. |
| `ai.http.time_to_first_event` | First event observed by client − request sent | Client's experience receiving the first content. |
| `ai.http.response.duration` | Client finished reading − request sent | Total time for the client to receive the entire response. |

Metric names should clearly state their scope. Do not name a timer `ttft` if it starts after authentication or queueing when the operations team understands TTFT to start from when the request is sent. You can store both end-to-end duration and provider duration to isolate pre-model waiting time.

## 9. Recording Retries and Individual Attempts

A single logical request can trigger multiple provider attempts due to retries, fallbacks, or multiple rounds of tool calling. If you record only one total duration, it is hard to know which attempt was slow or caused failures.

At a minimum, record:

- `requestId`: application-level identifier of the logical request.
- `attemptId` or attempt sequence number: distinguishes each provider invocation.
- Actual provider/model used for the attempt.
- Start time, TTFC (if streaming), duration, and outcome.
- Retry/fallback reason and backoff interval.
- Token usage/cost per attempt if available.

The TTFC of a second attempt must not be appended to the first attempt. When aggregating user-facing latency, you can measure from the first request to the first chunk actually displayed, while keeping per-attempt metrics for diagnostics. If an attempt already emitted partial content and then failed, the retry is a fresh generation and must be marked separately.

With tool calling, total duration can include multiple model calls and tool execution time. Measure each span: model attempt, tool execution, follow-up model call, and overall logical request. Do not add up parallel span durations as if they were always sequential.

## 10. Percentiles Are More Meaningful Than Averages

Latency typically has a skewed distribution: most requests are fast, while some are slow due to long prompts, provider queues, model load, or networking. Averages can hide tail latency.

Commonly used percentiles:

- **p50:** half of requests finish within this time; represents the typical level.
- **p90:** 90% of requests have a duration equal to or lower than this.
- **p95:** useful for tracking the majority of slower-than-normal experiences.
- **p99:** reveals tail latency and rare but notable slow cases.

Example dashboard table:

| Metric | p50 | p95 | p99 |
|---|---:|---:|---:|
| Streaming TTFC | 0.9 s | 2.8 s | 5.4 s |
| Model stream duration | 4.2 s | 12.0 s | 24.0 s |
| HTTP end-to-end | 1.3 s | 3.6 s | 6.8 s |

The numbers above only illustrate presentation format and are not benchmarks of Spring AI or any specific provider. Compute percentiles over a window with sufficient data and split by model, feature, modality, and outcome to avoid comparing unlike groups of requests.

## 11. Using Micrometer to Record Timers

In Spring Boot, Micrometer provides `Timer` to record durations and export data to the configured metrics backend. You can create a recorder:

```java
import java.time.Duration;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class MicrometerAiLatencyRecorder implements AiLatencyRecorder {

    private final MeterRegistry registry;

    public MicrometerAiLatencyRecorder(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void recordSynchronousCompletion(String requestId, Duration elapsed) {
        timer("ai.model.call.duration", "outcome", "complete")
            .record(elapsed);
    }

    @Override
    public void recordSynchronousFailure(
            String requestId, Duration elapsed, String failureKind) {
        timer("ai.model.call.duration", "outcome", "error")
            .record(elapsed);
        Counter.builder("ai.model.call.failures")
            .tag("kind", failureKind)
            .register(registry)
            .increment();
    }

    @Override
    public void recordFirstChunk(String requestId, Duration elapsed) {
        timer("ai.stream.time_to_first_chunk", "outcome", "first_chunk")
            .record(elapsed);
    }

    @Override
    public void recordStreamCompleted(String requestId, Duration elapsed) {
        timer("ai.stream.duration", "outcome", "complete")
            .record(elapsed);
    }

    @Override
    public void recordStreamFailed(String requestId, Duration elapsed) {
        timer("ai.stream.duration", "outcome", "error")
            .record(elapsed);
    }

    @Override
    public void recordStreamCancelled(String requestId, Duration elapsed) {
        timer("ai.stream.duration", "outcome", "cancelled")
            .record(elapsed);
    }

    @Override
    public void recordEmptyStream(String requestId, Duration elapsed) {
        timer("ai.stream.duration", "outcome", "empty")
            .record(elapsed);
    }

    private Timer timer(String name, String key, String value) {
        return Timer.builder(name)
            .tag(key, value)
            .publishPercentileHistogram()
            .register(registry);
    }

}
```

`requestId` must not be used as a metric tag because each request has a unique value, causing high cardinality. If you need to trace a specific request, place the ID in controlled logs or traces.

In production, create timers with bounded-cardinality tags such as `provider`, `model_family`, `feature`, `mode`, and `outcome`. Add a model tag only if the model set is managed and does not contain random deployment IDs. Histograms/percentiles can be configured according to your metrics backend and organizational retention policy.

## 12. Factors Affecting TTFC

High TTFC can originate from several stages before the first chunk arrives:

- Overly long prompts/context increasing input processing or prefill time.
- Provider queues or models under heavy load.
- New connections requiring DNS, TCP/TLS handshakes, or HTTP session setup.
- Application waiting on rate limiters, semaphores, or internal queues.
- Tool calls occurring before the model emits user-visible content.
- Provider or adapter buffering a certain amount of content before emitting a chunk.
- Gateway/proxy buffering responses before the client receives data.

To pinpoint the cause, separately measure pre-provider time, time to first chunk at the application boundary, and time to first event at the client. If the application receives chunks quickly while the browser is slow, check proxy buffering, compression, flushing, and protocol behavior. If the provider call starts late, check limiters, queues, and pre-model processing.

## 13. Factors Affecting Completion Time

Completion time usually increases with:

- Number of output tokens to generate.
- Model token generation speed and provider load.
- Number of tool-call rounds or model follow-ups.
- Latency of services invoked by tools.
- Size and transfer speed of media/context.
- Buffering/backpressure when the client reads slowly.
- Retries or fallbacks.

If TTFC is good but completion duration is high, the model may start answering quickly yet generate the remainder slowly, produce overly long output, or invoke many tools. If both TTFC and completion are high, inspect prompt/context, provider queue, networking, and model load. If application completion is fast while HTTP completion is slow, check serialization, networking, and client consumption.

## 14. Fair Measurement When Comparing Models or Providers

Do not compare two providers using a few requests with different prompts and outputs. A meaningful benchmark must hold equivalent conditions:

- Same prompt set and roughly equivalent context sizes.
- Same output token limits and task types.
- Same modalities, number of images/pages, or audio/video duration.
- Same streaming or synchronous mode.
- Explicitly document model/version, region, endpoint, and model options.
- Separate warm-connection requests from cold-connection requests.
- Run enough samples and report p50/p95/p99 alongside error rates.
- Record token usage and cost alongside latency.

Do not exclude slow or failed requests from reports without clearly stating the filtering rule. A model with low TTFC but a high timeout rate does not necessarily deliver a better experience. Latency, reliability, output quality, and cost must be evaluated together.

## 15. Testing Latency Measurements

You can test Reactor logic using `StepVerifier` and simulated publishers without calling a real provider. For example, testing first-chunk timing and completion can use a fake recorder to store recorded durations:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamLatencyMeasurementTest {

    @Test
    void observesFirstChunkAndNormalCompletion() {
        FakeAiLatencyRecorder recorder = new FakeAiLatencyRecorder();

        Flux<String> stream = Flux.defer(() -> {
            long startedAt = System.nanoTime();
            AtomicBoolean firstChunkSeen = new AtomicBoolean();
            return Flux.just("Hello", " world")
                .doOnNext(chunk -> {
                    if (chunk != null && !chunk.isEmpty()
                            && firstChunkSeen.compareAndSet(false, true)) {
                        recorder.recordFirstChunk(
                            "test-request",
                            Duration.ofNanos(System.nanoTime() - startedAt)
                        );
                    }
                })
                .doOnComplete(() -> recorder.recordStreamCompleted("test-request",
                    Duration.ofNanos(System.nanoTime() - startedAt)
                ));
        });

        StepVerifier.create(stream)
            .expectNext("Hello", " world")
            .verifyComplete();

        assertNotNull(recorder.firstChunkDuration());
        assertNotNull(recorder.completionDuration());
    }
}
```

`FakeAiLatencyRecorder` is a project-defined test double; the example illustrates where to place the instrumentation. For production-quality tests, extract the latency-measuring operator into a shared function and separately test completion, error before first chunk, error after first chunk, empty stream, and cancellation. Do not assert exact millisecond numbers in unit tests because schedulers and test machines vary.

With `StepVerifier.withVirtualTime`, you can test timeout logic on publishers using schedulers that support virtual time. However, `System.nanoTime()` does not advance with a virtual scheduler; if you need to test exact durations, inject a simulated `LongSupplier`/monotonic clock or separate duration computation from the operator. Integration tests are what measure real network/provider latency.

## 16. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Calling `.call()` gives no TTFC | Synchronous API returns content only after completion. | Use the streaming API or report total call duration only. |
| TTFT metric is lower than user-perceived time | Measuring chunks at the app while proxy/client buffers. | Measure first event at the client and check flushing/buffering. |
| Completion duration logs cancellations as success | Not distinguishing terminal signals. | Separate `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`. |
| TTFC equals 0 when stream fails early | Assigning a default value when no chunk arrives. | Leave TTFC absent and record the error outcome separately. |
| Retries make latency look unusually fast | Measuring only the last attempt or omitting backoff time. | Record each attempt and end-to-end logical request. |
| Dashboard shows only averages | Using gauge/average instead of histogram. | Use Timer histograms and track p50/p95/p99. |
| Metrics backend has too many series | Using request ID, user ID, or prompt as tags. | Use only low-cardinality tags; put detailed IDs in traces/logs. |
| Unfair model comparison | Different prompts, output limits, modalities, or warm/cold connections. | Normalize workloads and report latency, errors, usage, and quality. |

## 17. Response Time Measurement Checklist

- [ ] Clearly define the start and end milestones of each metric.
- [ ] Distinguish TTFT from TTFC based on what the adapter actually observes.
- [ ] Do not use `ChatClient.call()` to infer first-chunk timing.
- [ ] Use `System.nanoTime()` to measure durations.
- [ ] Start the streaming timer when subscription actually begins.
- [ ] Measure the first non-empty content chunk and record it only once per attempt.
- [ ] Distinguish completion, error, cancellation, and empty stream.
- [ ] Measure provider call, application request, and client-observed latency separately.
- [ ] Record individual attempts, retries, fallbacks, and tool spans.
- [ ] Use histograms/percentiles p50, p95, p99 instead of averages alone.
- [ ] Tag metrics with low-cardinality labels; never use prompts or request IDs as tags.
- [ ] Benchmark with equivalent workloads, model options, and connection conditions.
- [ ] Test completion/error/cancellation/empty stream using simulated publishers.
- [ ] Correlate latency metrics with token usage, output length, errors, and cost.

Measuring time to first response shows how long users wait before seeing content; completion time shows how long the entire stream takes to finish. In Spring AI, measure TTFC on streams at the right application boundary, measure completion by actual terminal signals, and add client-side measurements when reflecting end-to-end experience. By clearly separating milestones, outcomes, and individual attempts, development teams can pinpoint latency causes accurately and compare models/providers more fairly.
