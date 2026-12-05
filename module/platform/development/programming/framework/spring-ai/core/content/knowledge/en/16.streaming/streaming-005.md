# Distinguishing Time to First Content from Total Processing Time

When a Spring Boot application uses streaming to display answers progressively, two key metrics to measure are **time to first content** (Time to First Token/Time to First Content, TTFT) and **total processing time** (total latency). TTFT tells you how long the user must wait before seeing the first part of the answer. Total time tells you how long it takes for the entire stream to complete. A request with low TTFT can still take a long time to finish generating; conversely, a request with relatively short total time can still feel slow if the first part arrives late.

In Spring AI, streaming methods typically return a response stream such as a Reactor `Flux`. The application can measure when the first chunk arrives and when the stream ends, then compare those with when the user actually receives data over HTTP/SSE. Measurement boundaries must be clearly defined because timings at the model layer, application layer, and browser layer are not identical.

## 1. Two Different Performance Questions

Consider an AI assistant generating a long answer. If the system starts sending content after 700 ms but takes another 6 seconds to finish, the user can read the beginning right away while waiting for the rest. If the system takes 5 seconds to send the first content and finishes after 5.5 seconds, total time is shorter, yet the initial waiting experience is worse.

| Metric | Question Answered | Ending Milestone |
|---|---|---|
| TTFT | How long until the first content appears? | First chunk with displayable content |
| Total latency | How long until the request/stream completes? | Complete event or end of response |
| Inter-chunk latency | What is the interval between consecutive content chunks? | Two consecutive chunks |
| Output throughput | Once generation starts, how fast does the model produce content? | Token count divided by the corresponding generation time |

TTFT focuses on initial delay. Total latency reflects completion time. Inter-chunk latency and throughput help explain what happens between those two milestones.

## 2. Defining Time Milestones

To compare runs, start and end points must be agreed upon. For a streaming call in an application, you can define:

- **t0 – Request start:** when the backend receives the request or starts processing the use case.
- **t1 – Model call start:** when the application has prepared the prompt/context and begins calling the provider.
- **t2 – First content:** when the application receives the first chunk containing text content.
- **t3 – Stream complete:** when the stream terminates normally after the last chunk.
- **t4 – Client complete:** when the browser receives the completion event or determines the response has finished.

From these, we have the intervals:

\[
\text{TTFT}_{model}=t_2-t_1
\]

\[
\text{TTFT}_{end-to-end}=t_{\text{client-first-content}}-t_{\text{client-submit}}
\]

\[
\text{Total}_{server}=t_3-t_0
\]

\[
\text{Total}_{end-to-end}=t_4-t_{\text{client-submit}}
\]

If measured only from t1, data retrieval and prompt preparation time before calling the model are excluded from TTFT. If measured from t0, those steps are included in the request experience. Both approaches are useful, but they must be named clearly so metrics with different boundaries are not compared directly.

~~~mermaid
flowchart LR
    A["t0: receive request"] --> B["Retrieve data / build prompt"]
    B --> C["t1: call model"]
    C --> D["t2: first content chunk"]
    D --> E["Subsequent chunks"]
    E --> F["t3: stream completes"]
    F --> G["t4: client receives completion"]
~~~

TTFT is not necessarily equal to the time when the model begins generating tokens inside its runtime. It is a time measured at an observable boundary. It may include provider queueing, prompt processing (prefill), the initial decoding step, network transit, and adapter conversion before the application receives the chunk.

## 3. Distinguishing TTFT, TTFB, and Time to Token

Commonly confused terms:

| Term | Practical Definition | Notes |
|---|---|---|
| TTFB (Time to First Byte) | Time from starting an HTTP request to receiving the first response byte | Can occur before the model emits any content |
| TTFT (Time to First Token) | Time to the model's first token/content at the chosen measurement boundary | In applications, usually measured at the first chunk with content |
| First content latency | Time until the first piece of content the client can display | Depends on flushing, proxies, network, and client |
| Total latency | Time until the entire request or stream ends | Must specify whether measured on the server or client |

For example, a server may send HTTP headers or an SSE comment to keep the connection alive before the model returns content. TTFB has occurred at that point, yet the user still sees no answer. A first chunk might also contain only metadata or an empty string. When measuring TTFT oriented toward user experience, choose the **first chunk with actually displayable content**, excluding heartbeats, headers, or empty chunks.

In some systems, each chunk does not correspond to exactly one token. Adapters may batch multiple tokens into one chunk or split content in their own way. Therefore, the term “TTFT” is often used operationally to mean time to first content; if you need exact time to the first token inside the runtime, use telemetry from the model server itself.

## 4. What Affects TTFT?

TTFT depends on multiple stages before the user sees content:

1. **Application-side processing:** authentication, data retrieval, RAG, conversation history assembly, and prompt rendering.
2. **Network and gateway:** DNS, TLS, proxies, connection to the provider, and network latency.
3. **Provider queue:** requests waiting for resources or GPUs before being processed.
4. **Prompt prefill:** the model reading and processing the input prompt. Longer prompts generally make this stage take longer.
5. **First token:** the model performs the initial decode step and the adapter/provider sends the first content back to the application.
6. **Buffering:** the server, reverse proxy, or gateway may hold chunks before forwarding them.

If TTFT increases, measure each stage to find the cause. Do not immediately conclude the model is slow: slow RAG queries, overly long prompts, or proxy buffering can also delay the first chunk.

## 5. What Affects Total Time?

Total latency includes TTFT plus the time required to generate the remainder. Common factors:

- **Output length:** more tokens to generate generally increases completion time.
- **Model generation speed:** depends on the model, hardware, batching, system load, and runtime configuration.
- **Inter-token latency:** spacing between tokens/chunks can be uneven.
- **Tool calling:** if the model requests a tool, the application must execute it, send the result back, and possibly invoke the model for another turn.
- **Backpressure and slow clients:** slow consumers reading data can affect pipeline completion time.
- **Network and transport:** buffered chunks, unstable connections, or slow client processing can extend the time until the user receives all content.

For non-streaming tasks, users typically receive the response only after completion, so total latency is the primary experience metric. For streaming, TTFT and total latency must be evaluated together.

## 6. Measuring TTFT and Total Latency with Reactor Flux

In Spring AI 1.x, `ChatModel.stream(Prompt)` can return `Flux<ChatResponse>`. Applications can also use `ChatClient.stream().content()` to receive content segments as `Flux<String>`.

The example below measures when the application receives the first text chunk and when the stream terminates. Use `System.nanoTime()` to measure intervals because it is a monotonic clock suitable for durations; do not use `System.currentTimeMillis()` to subtract performance timings.

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAnswerService {

    private final ChatClient chatClient;

    public StreamingAnswerService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> stream(String question) {
        return Flux.defer(() -> {
            long startedAt = System.nanoTime();
            AtomicBoolean firstContentSeen = new AtomicBoolean(false);

            return chatClient.prompt()
                .user(question)
                .stream()
                .content()
                .filter(chunk -> chunk != null && !chunk.isBlank())
                .doOnNext(chunk -> {
                    if (firstContentSeen.compareAndSet(false, true)) {
                        long ttftNanos = System.nanoTime() - startedAt;
                        long ttftMs = Duration.ofNanos(ttftNanos).toMillis();
                        // Record TTFT metric at the application boundary.
                        System.out.println("ttft_ms=" + ttftMs);
                    }
                })
                .doFinally(signalType -> {
                    long totalNanos = System.nanoTime() - startedAt;
                    long totalMs = Duration.ofNanos(totalNanos).toMillis();
                    // Record total duration along with ON_COMPLETE/ON_ERROR/CANCEL status.
                    System.out.println(
                        "stream_total_ms=" + totalMs
                        + ", signal=" + signalType);
                });
        });
    }
}
~~~

Several important points:

- `Flux.defer(...)` creates a separate timestamp and `firstContentSeen` flag for each subscription. Placing them outside `defer` can cause multiple requests to share state and skew metrics.
- `doOnNext(...)` records TTFT only once, when the first non-blank text chunk arrives.
- `doFinally(...)` runs when the stream completes, errors, or is cancelled. Record the signal as well to distinguish a successful stream from a client-cancelled stream.
- The timing in this example runs from when the `Flux` is subscribed to until the first content is received at the application layer. It does not include time spent by the controller preparing the request before the `Flux` is subscribed.
- `doFinally` measures subscription lifecycle at the operator's position. It does not by itself prove the final byte was rendered by the browser.

Using `System.out.println` is only for illustration. Real applications should use Micrometer or a metrics/logging system with appropriate labels, avoiding logging prompt contents or chunks containing sensitive data.

## 7. Measuring Directly at ChatModel

If you want to measure closer to the model call boundary, you can wrap `ChatModel.stream(prompt)`:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;

@Component
public class MeasuredChatModelCall {

    private final ChatModel chatModel;

    public MeasuredChatModelCall(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public Flux<ChatResponse> stream(Prompt prompt) {
        return Flux.defer(() -> {
            long modelCallStartedAt = System.nanoTime();
            AtomicBoolean firstResponseSeen = new AtomicBoolean(false);

            return chatModel.stream(prompt)
                .doOnNext(response -> {
                    if (firstResponseSeen.compareAndSet(false, true)) {
                        long elapsed = System.nanoTime() - modelCallStartedAt;
                        long millis = Duration.ofNanos(elapsed).toMillis();
                        // Record time to first ChatResponse.
                    }
                })
                .doFinally(signal -> {
                    long elapsed = System.nanoTime() - modelCallStartedAt;
                    long millis = Duration.ofNanos(elapsed).toMillis();
                    // Record time from model call until Flux terminates.
                });
        });
    }
}
~~~

This example measures the **first response** at the `ChatModel` abstraction. If the first response has no text or only metadata, it may not represent TTFT with content. To measure first content latency, inspect the output message and mark only when non-empty text is received. Likewise, to know time to the first token inside the model server, use metrics provided by the provider/runtime; `ChatModel.stream` only indicates when the adapter emits a response to the application.

## 8. Exposing Streaming over HTTP and Measuring on the Client

If a controller returns `Flux`, Server-Sent Events (SSE) can be used to push content parts to the browser:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class StreamingController {

    private final StreamingAnswerService answerService;

    public StreamingController(StreamingAnswerService answerService) {
        this.answerService = answerService;
    }

    @GetMapping(value = "/api/ai/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> stream(@RequestParam String question) {
        return answerService.stream(question)
            .map(chunk -> ServerSentEvent.builder(chunk).event("content").build());
    }
}
~~~

This is a minimal example. A production API should use POST if questions are long or contain sensitive data, authenticate users, limit input sizes, and keep personal data out of URLs. Handle client disconnects, timeouts, and mid-stream errors. Reverse proxy infrastructure must also be configured not to buffer streaming responses unintentionally.

Measuring on the backend shows when the application receives chunks from Spring AI. Measuring in the browser shows when the user actually receives content. The two times can differ due to server flushing, proxies, network, SSE parsers, and UI rendering.

On the client side, use a monotonic clock such as `performance.now()` to record:

- When the user submits the question.
- When the first SSE `content` event with data is received.
- When the completion event is received or the stream closes normally.

Do not subtract server timestamps from browser timestamps because the two machines may have clock skew. Compute durations independently on each side, then send duration values with a correlation ID for comparison.

## 9. Inter-Chunk Latency and Generation Speed

Measuring only TTFT and total latency is still insufficient to explain streaming quality. For example, two requests may both have a 500 ms TTFT and 5-second total time, yet one emits smoothly while the other pauses for 2 seconds in the middle. Users will perceive the two streams very differently.

**Inter-chunk latency** is the time between two consecutive content chunks:

\[
\Delta_i=t_i-t_{i-1}
\]

You can track median and percentile chunk intervals, counts of long stalls, and maximum silent gap. Since a chunk is not necessarily one token, name the metric inter-chunk latency if you do not have an exact token counter.

**Output throughput** is commonly expressed as output tokens per second. One way to estimate it:

\[
\text{Output tokens/s}=
\frac{\text{Output token count}}{\text{Generation time after first content}}
\]

If the provider returns reliable token usage, you can use that output token count. Otherwise, counting tokens in the application requires a tokenizer matching the model; counting characters or chunks is not equivalent to counting tokens. When measuring throughput, state the start/end interval and token counting method clearly.

## 10. Analyzing a Slow Request

Suppose the system records:

| Stage | Duration |
|---|---:|
| Receiving request until prompt is ready | 420 ms |
| Calling provider until first chunk on backend | 1,180 ms |
| From first chunk until model stream completes | 4,600 ms |
| From backend emitting last chunk until client receives completion | 160 ms |

In this example:

- TTFT measured from calling the provider is 1,180 ms.
- TTFT measured from receiving the request on the backend is approximately 1,600 ms.
- Model stream duration at the backend layer is approximately 5,780 ms.
- Total end-to-end from receiving the request to client completion is approximately 6,360 ms, excluding the time the user spent composing the question.

These numbers only illustrate how to sum intervals. When implementing, define non-overlapping intervals and use consistent boundaries across measurements.

If TTFT is high while generation time after the first chunk is low, investigate prompt prefill, provider queues, RAG, and network. If TTFT is good while total latency is high, inspect output length, generation speed, tool calls, backpressure, and buffering. If backend metrics look good while the browser receives slowly, check proxies, flushing, and the network between server and client.

## 11. Using Percentiles Instead of Averages Alone

AI timings often vary by prompt length, answer length, model, provider load, and network conditions. A single average can hide very slow requests.

You should track:

- **p50:** the experience of the median request in the distribution.
- **p90/p95:** the tail reflecting commonly occurring slow requests.
- **p99:** rare slow cases that can heavily impact users.
- Rates of timeout, error, cancellation, and empty streams.

Group by provider, model, use case, prompt length, output length, and call type (streaming/non-streaming). Avoid creating high-cardinality metric labels such as user ID, request ID, or full prompts; use correlation IDs in traces/logs rather than as time-series labels.

## 12. Common Measurement Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting the first chunk even if content is empty | Artificially low TTFT | Only record chunks with displayable content |
| Using TTFB instead of TTFT | Measures headers/heartbeats rather than model content | Define HTTP TTFB and first content separately |
| Measuring from the model call yet calling it end-to-end | Ignores RAG, prompt building, and backend processing | Name metrics accurately after their start milestone |
| Using `currentTimeMillis()` to measure duration | Can be affected by system clock adjustments | Use `System.nanoTime()` on the JVM |
| Treating every chunk as one token | Incorrect throughput when adapters group or split chunks | Use appropriate usage/tokenizer or report inter-chunk metrics |
| Failing to distinguish complete, error, and cancel | Cancelled streams counted as successful | Record terminal signal alongside duration |
| Measuring only a single request | Misses load variation and tail latency | Run multiple iterations and report percentiles |
| Comparing two providers with different prompts | Unfair conclusions | Keep inputs, prompts, and test conditions equivalent |

## 13. Streaming Benchmark Process

To compare models or providers, prepare a controlled procedure:

1. Select a representative set of questions, including short/long prompts and short/long outputs.
2. Keep prompt text, retrieved data, and output limits identical across runs.
3. Record TTFT at both the backend and client layers if evaluating real user experience.
4. Record total latency, inter-chunk latency, output token count, and terminal status.
5. Run enough iterations to compute p50, p95, and p99; separate results by model and task type.
6. Log the model ID, configuration, timestamp, prompt version, and test load.
7. Evaluate output quality alongside speed; a fast model that fails quality requirements is not a good choice.

Do not run heavy load benchmarks on production without proper planning and limits. Use a staging environment or a controlled testing window while staying mindful of provider quotas and costs.

## 14. Principles for Improvement

- If TTFT is high, consider shortening prompts, optimizing retrieval, reducing pre-model calls, and inspecting queues/network.
- If total latency is high, consider capping output length, selecting an appropriate model, reducing unnecessary tool-call rounds, and measuring generation speed.
- If chunks arrive unevenly, check the provider, buffering, backpressure, and SSE transport path.
- If backend metrics are good while users still wait, measure on the client and inspect reverse proxies, flushing, network, and UI rendering.
- If reliability is required, do not trade away output quality just to reduce latency; evaluate quality, cost, and speed together.

TTFT and total latency describe two different aspects of the streaming experience. TTFT tells you when users start seeing content; total latency tells you when the entire answer is complete. By additionally measuring inter-chunk latency, throughput, and milestones on both backend and client, teams can pinpoint true bottlenecks and improve streaming in Spring AI applications based on data rather than intuition.
