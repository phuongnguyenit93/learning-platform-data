# Timeouts and Handling Interrupted Streams

In the **SPRING_AI_CORE** module, a Spring Boot application can use `ChatClient` or `StreamingChatModel` to receive AI content incrementally instead of waiting for the entire answer. Streaming lets the UI display content early, yet a stream can run long, stall mid-way, hit a network error, or be cancelled when the user leaves the page. Therefore, the application must set appropriate timeouts and clearly distinguish completed streams, failed streams, and cancelled streams.

A streaming response that has emitted a few chunks is not yet a complete answer. If the connection drops, the content already sent may only be a fragment. The application must report the accurate status, release resources, record the cause, and avoid saving or executing incomplete content as a successful result.

After this lesson, you will be able to:

- Distinguish connect timeout, response/read timeout, idle timeout, and overall deadline.
- Apply timeouts to a `Flux` stream from `ChatClient.stream()`.
- Recognize completion, error, and cancellation signals in Reactor.
- Handle client disconnects, provider failures, and mid-stream interruptions.
- Design streaming events that explicitly express `chunk`, `complete`, and `error` states.
- Perform bounded retries without accidentally concatenating outputs from two different generation attempts.
- Test timeouts, cancellation, and observability for streaming.

## 1. Lifecycle of a Streaming Flow

With `ChatClient`, the application starts streaming via `.stream()` and selects the data to receive—for instance, `.content()` to receive text segments:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Explain how Spring manages beans step by step.")
    .stream()
    .content();
```

`Flux<String>` emits zero or more chunks and then terminates in one of three key states:

| State | Meaning | Application Behavior |
|---|---|---|
| Complete | Publisher ended normally after emitting all data. | Can mark the stream completed; still validate content and business rules. |
| Error | Publisher ended with an error, e.g., timeout or provider error. | Record the error, mark result incomplete, and send an appropriate error status if the connection is still active. |
| Cancel | Subscriber cancelled the subscription, typically due to client disconnect or the task no longer needing the result. | Stop upstream work if possible, release resources, and record cancellation. |

```mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Streaming: Receive first chunk
    Waiting --> Failed: Error before first chunk
    Streaming --> Streaming: Receive more chunks
    Streaming --> Completed: Stream terminates normally
    Streaming --> Failed: Timeout / provider error
    Streaming --> Cancelled: Client disconnect / cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Do not equate `Cancelled` with `Completed`. When the client cancels, the application has no proof that the model finished generating the answer. Likewise, a stream that emitted several chunks before failing is still an incomplete result.

## 2. Distinguishing Types of Time Limits

A model call traverses multiple network and processing layers. Each layer may need its own timeout:

| Timeout Type | What Does It Limit? | Example Scenario |
|---|---|---|
| Connect timeout | Time to establish the connection to the provider. | Unable to open TCP/TLS connection within the allowed time. |
| Response/first-byte timeout | Time waiting for the provider to begin responding after sending the request. | Request sent, but provider has not yet emitted initial data. |
| Read/idle timeout | Maximum interval without receiving further data. | Stream is active, yet the provider or network stops emitting chunks for too long. |
| Overall deadline | Total duration for the entire call or business task. | A stream emits chunks steadily yet runs beyond the product's maximum limit. |

Exact names and configuration mechanisms depend on the HTTP client, provider starter, Spring AI version, and deployment platform. Do not apply a single timeout value across all layers.

For example, a 3-second connect timeout does not mean the answer must finish in 3 seconds. It only caps connection establishment. Similarly, a 20-second idle timeout lets a stream run for several minutes as long as a new chunk arrives at least every under-20 seconds.

## 3. Configuring Timeouts at the HTTP/Provider Layer

HTTP-client timeouts cap how long the client waits for connections and responses from the provider. Depending on the starter and Spring AI version, the application can configure provider properties or supply a customized HTTP client to the corresponding implementation.

When designing configuration, define at least:

- Maximum time to establish a connection.
- Maximum time to wait for the initial response.
- Read timeout between data arrivals, if supported by the HTTP client.
- Overall request timeout limit, if supported by the client/provider.
- Reverse proxy, API gateway, and load balancer timeouts between clients and the application.

Do not copy timeout property names from one provider to another. Check documentation for the exact starter in use and verify the timeout applies to streaming responses rather than only non-streaming requests. Some HTTP client `responseTimeout` settings have different semantics depending on the implementation.

Illustrative configuration in `application.yml` for application-managed limits:

```yaml
app:
  ai:
    streaming:
      idle-timeout: 25s
      overall-deadline: 2m
      max-retry-attempts: 1
```

The `app.ai.streaming.*` properties above are application-defined configuration, not standard Spring AI properties. They centralize the feature's timing policy in one place. Provider HTTP configuration must be handled separately according to the actual API and HTTP client.

## 4. Setting an Idle Timeout on Flux with Reactor

Reactor provides the `timeout(Duration)` operator to emit a `TimeoutException` if the publisher does not emit the next signal within the specified duration. For `Flux`, this interval applies before the first signal and between subsequent signals. Thus, it is suitable for detecting streams that go silent too long.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Flux;

public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(25));
}
```

In this example, if the first chunk is not received within 25 seconds or the gap between two chunks exceeds 25 seconds, the publisher emits a timeout error. The 25-second value is purely illustrative; choose based on provider latency, expected generation time, and UX requirements.

**Note:** `Flux.timeout(Duration)` is an idle-gap timeout, not a maximum total duration. If the model emits one chunk every 10 seconds, the stream can run longer than 25 seconds without triggering this operator. To cap total duration, add an overall deadline at the orchestration/HTTP client layer or a controllable, testable subscription cancellation mechanism.

## 5. Tracking Complete, Error, and Cancel

`doOnError(...)` observes errors, `doOnCancel(...)` observes subscriber cancellation, and `doFinally(...)` is invoked when the stream terminates via complete, error, or cancel. You can use them to update metrics and release resources:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public Flux<String> streamAnswer(String requestId, String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(25))
        .doOnError(TimeoutException.class,
            error -> streamMetrics.markTimeout(requestId))
        .doOnCancel(() -> streamMetrics.markCancelled(requestId))
        .doFinally(signal -> {
            if (signal == SignalType.ON_COMPLETE) {
                streamMetrics.markCompleted(requestId);
            }
            else if (signal == SignalType.ON_ERROR) {
                streamMetrics.markFailed(requestId);
            }
            else if (signal == SignalType.CANCEL) {
                streamMetrics.markCancelled(requestId);
            }
        });
}
```

`streamMetrics` is an application-defined component for recording status. The example illustrates both `doOnCancel` and `doFinally`; in production implementations, ensure recording is idempotent so a single cancellation is not counted twice. Do not log the question or full chunk content just to mark status.

If you need to translate Reactor errors into application exceptions, use `onErrorMap(...)`. If using `onErrorResume(...)`, switch to a fallback response only when the product defines that state. Never turn a timeout into a normal-looking answer string like “Processing completed.”

## 6. Client Disconnect and Cancellation

In a Spring WebFlux application, when a client disconnects or a subscriber cancels its subscription, cancellation typically propagates upstream through the reactive chain. This lets the application stop consuming results and request the data source to stop if the implementation supports cancellation.

Example controller returning a streaming response:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class AssistantStreamController {

    private final AssistantStreamService service;

    public AssistantStreamController(AssistantStreamService service) {
        this.service = service;
    }

    @PostMapping(
        value = "/api/assistant/stream",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(@RequestBody AskRequest request) {
        return service.streamAnswer(request.question());
    }
}

record AskRequest(String question) {}
```

The example uses `POST` to avoid placing the question in the query string, where URLs can appear in access logs or browser history. Depending on the protocol and client, you can return `Flux<ServerSentEvent<...>>` to represent event types explicitly. If using browser `EventSource`, remember that API normally opens GET connections; clients using `fetch` can read a POST response stream.

When a client disconnects:

- Stop writing chunks to a closed response.
- Record cancellation status and elapsed time.
- Let cancellation propagate to the provider if supported by the HTTP client/provider.
- Release subscriptions, buffers, and related resources.
- Never record the answer as completed.

Application-layer cancellation does not guarantee the provider immediately stops billing. Stopping generation on the provider side depends on request cancellation support and network conditions. Monitor actual usage and the behavior of your chosen provider.

## 7. Sending Clear Statuses to the UI

If the UI only receives a sequence of chunks with no completion signal, it cannot easily tell a complete answer from an interrupted one. An event protocol can define three types:

| Event | Payload | Meaning in the UI |
|---|---|---|
| `chunk` | New text segment. | Append to the displayed text with a “generating” state. |
| `complete` | Normal completion signal. | Close the generating state and allow saving the complete result after validation. |
| `error` | Error code and safe message. | Mark result incomplete and show a retry option. |

Example event definition:

```java
record AiStreamEvent(String requestId, String type, String content) {}
```

With Server-Sent Events, each event type can be emitted using `ServerSentEvent`:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

Flux<ServerSentEvent<AiStreamEvent>> events(String requestId, String question) {
    Flux<ServerSentEvent<AiStreamEvent>> chunks = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(25))
        .map(text -> ServerSentEvent.builder(
                new AiStreamEvent(requestId, "chunk", text))
            .event("chunk")
            .build());

    return chunks
        .concatWith(Flux.just(ServerSentEvent.builder(
            new AiStreamEvent(requestId, "complete", ""))
            .event("complete")
            .build()))
        .onErrorResume(TimeoutException.class, error -> Flux.just(
            ServerSentEvent.builder(
                new AiStreamEvent(requestId, "error", "The stream exceeded the timeout."))
                .event("error")
                .build()));
}
```

This code illustrates mapping chunks into events and emitting `complete` only when upstream ends normally. On timeout, `concatWith(...)` does not emit the completion event; `onErrorResume(...)` emits an error event instead. In real deployments, handle non-timeout provider errors as well and use generic messages without exposing exceptions or internal details to clients.

If the client disconnects, the subscription is cancelled, so emitting an `error` or `complete` event cannot be guaranteed. The UI must treat losing connection without receiving `complete` as an indeterminate/incomplete state.

## 8. Distinguishing Idle Timeout and Overall Deadline

These two limits solve two different problems:

- **Idle timeout:** detects when the provider stops emitting data for too long. Use `Flux.timeout(Duration)` to cap silence gaps between signals.
- **Overall deadline:** caps total duration of a generation run, even when chunks arrive steadily. Configure at the HTTP/provider layer if supported, or use a request coordinator capable of cancelling the subscription at the deadline.

For example, an answer might emit its first chunk after 8 seconds and a new chunk every 5 seconds thereafter. A 20-second idle timeout will not fire, yet a 60-second overall deadline still needs to end the request if total time exceeds one minute.

When setting multiple timeouts, define their ordering and purpose:

1. Connect timeout should be short enough to detect unreachable connections.
2. First-byte/response timeout must allow room for the model's initial processing latency.
3. Idle timeout must tolerate reasonable pauses between chunks.
4. Overall deadline must match the feature's SLA and gateway/client timeouts.

Do not set a gateway timeout shorter than the application's limit unintentionally. If the gateway closes the connection first, the application may see only a cancellation while the user receives a truncated response.

## 9. Error Handling and Bounded Retries

Not every error should be retried. Classify first:

| Scenario | Retry? | Notes |
|---|---|---|
| Transient network error before receiving chunks | Possibly, with bounded attempts and backoff. | Verify the request is safe to resend and still within the deadline. |
| Rate limit | Possibly after waiting as instructed by the provider. | Respect `Retry-After` if present and cap total attempts. |
| Authentication/permission error | Do not retry with the same credentials. | Fix configuration or permissions before trying again. |
| Invalid request/unsupported model | Do not retry the exact same request. | Fix payload, model, or options. |
| Safety refusal or insufficient evidence | Do not auto-retry to fish for a different answer. | Preserve refusal/insufficient-info status per policy. |
| Client cancel | Typically do not retry on the backend. | User stopped or left; avoid continuing unintended resource usage. |
| Error after chunks have been emitted | Retry only as a brand-new generation if requested by user or product. | Do not append new content onto the old part as if it were one continuous answer. |

A retry can produce a different result because models are non-deterministic. If part of an answer was already emitted, the UI should mark that part incomplete. When retrying, start a new attempt and replace or separate old content; never merge two generations into one undifferentiated answer.

Do not assume you can resume from the last token. Only support resuming if the provider and API in use have a documented stream-resume mechanism with the required identifiers and conditions. Otherwise, a retry is a brand-new generation.

## 10. Buffer Limits, Backpressure, and Resources

A slow subscriber can cause data to wait in buffers or apply pressure to the system. Consider:

- Avoid buffering all content in memory if the feature only needs to stream chunks to the client.
- If saving the complete result is needed, cap output size and commit only after the stream completes and passes validation.
- Do not use unbounded queues between provider and client.
- Control concurrent streams per user and system-wide.
- Apply appropriate rate limits, concurrency limits, and token budgets.
- When a client is slow or disconnects, cancel upstream when possible instead of continuing pointless generation.

Reactor supports backpressure via Reactive Streams, but whether the provider/HTTP client stops generating immediately when downstream slows down depends on the implementation. Measure active streams, buffers, processing time, and bytes sent.

## 11. Never Treat Partial Output as a Business Result

Streaming is usually great for displaying text as it is generated. However, unverified partial content must never drive side-effecting actions. For example:

- Do not issue a refund just because the first chunk contains “Request eligible.”
- Do not write incomplete JSON into business tables.
- Do not execute a tool call if its payload is incomplete or has not passed permission checks.
- Do not mark a ticket classified before the stream finishes and the DTO passes validation.

If structured output is needed, collect the full stream content into a bounded processing step, wait for completion, parse and validate schema/business constraints, and only then pass it to a domain service. For sensitive data or high-risk actions, prefer synchronous flows or approval workflows if incremental display could mislead users.

## 12. Testing Timeouts and Cancellation

You can test Reactor behavior without calling a real provider. For example, use `StepVerifier` and virtual time to verify an idle timeout:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamTimeoutTest {

    @Test
    void emitsTimeoutWhenNoChunkArrives() {
        StepVerifier.withVirtualTime(() ->
                Flux.<String>never().timeout(Duration.ofSeconds(5)))
            .thenAwait(Duration.ofSeconds(5))
            .expectError(TimeoutException.class)
            .verify();
    }
}
```

Testing cancellation:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamCancellationTest {

    @Test
    void propagatesCancellationToUpstream() {
        AtomicBoolean cancelled = new AtomicBoolean();
        Flux<String> source = Flux.<String>never()
            .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(source)
            .thenCancel()
            .verify();

        assertThat(cancelled).isTrue();
    }
}
```

These two tests verify Reactor behavior at the unit level. Add integration tests with a mocked HTTP client/provider or test environment to verify connect timeout, first-byte timeout, read timeout, provider disconnection after a few chunks, and propagation of client disconnect upstream. Do not use production API keys for unit tests.

## 13. Observing Streaming in Runtime Environments

Every streaming invocation should carry a request ID and attempt ID to correlate logs, metrics, and traces. Useful metrics include:

- Time from receiving the request to the first chunk (*time to first token/chunk*).
- Total time until completion.
- Longest silent gap between chunks.
- Chunks and bytes emitted.
- Rates of completion, timeout, provider error, and cancellation.
- Concurrent streams and throttled streams.
- Token usage and cost if the provider returns final metadata.
- Retry count, retry reason, and final terminating attempt.

Do not use question text, user IDs, or chunk contents as metric labels due to high cardinality and data exposure risks. Log status codes and minimal metadata; mask sensitive content and credentials. For cancelled streams, final usage may be unavailable, so record it as unknown rather than defaulting to 0.

When investigating incidents, cross-reference application logs with gateway, HTTP client, and provider timeouts. A proxy might sever a stream even while the provider keeps generating, or the provider might close the connection before the application's timeout expires. Correlation IDs connect observations across layers.

## 14. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Stream emits no first chunk | Slow provider processing, slow network, or response timeout too short. | Measure time to first chunk and configure timeouts at the right layer. |
| Stream stops mid-sentence | Idle timeout, provider/network error, or client disconnect. | Distinguish error from cancel, mark content partial, and record status. |
| `timeout(Duration)` does not cap total duration | Publisher still emits chunks before each timeout interval elapses. | Set a separate overall deadline at the orchestration/HTTP client layer. |
| Client closes connection yet model keeps running | Cancellation does not propagate to the provider or upstream. | Check HTTP client/provider cancel support and monitor resources. |
| UI displays “completed” even though stream failed | Application lacks explicit complete/error events. | Emit distinct statuses and mark complete only when upstream ends normally. |
| Retry duplicates or contradicts content | Appended new stream onto previous partial content. | Separate attempts, clear/mark old content, and start a fresh answer. |
| Costs rise after user leaves page | Upstream continues generating after downstream cancels. | Propagate cancellation and verify provider request-abort mechanisms. |
| Timeout tests run slow or flaky | Using real wall-clock time instead of virtual time for Reactor logic. | Use `StepVerifier.withVirtualTime` for appropriate unit tests. |

## 15. Streaming Operations Checklist

- [ ] Distinguished connect, first-byte/response, idle, and overall timeouts.
- [ ] HTTP/provider timeouts configured according to the exact starter and client in use.
- [ ] `Flux.timeout(Duration)` understood as an inter-signal idle limit.
- [ ] Overall deadline controlled separately and able to cancel the subscription.
- [ ] Complete, error, and cancel recorded as distinct states.
- [ ] Client disconnect propagates cancellation upstream when supported by the implementation.
- [ ] UI marks complete only upon receiving the complete status.
- [ ] Partial output is never saved or executed as a validated result.
- [ ] Retries are bounded and create a new attempt; two distinct generations are never concatenated.
- [ ] Buffers, concurrency, and rate limits are controlled.
- [ ] Unit tests cover timeout/cancel and integration tests cover provider/network failures.
- [ ] Logs, metrics, and traces do not expose sensitive content.

Properly setting time limits and handling cancellation keeps Spring AI streaming responsive while controlling resources and result states. When an application separates timeouts per layer, tracks complete/error/cancel, and validates content only after valid stream termination, users receive clearer status feedback whenever generation is interrupted.
