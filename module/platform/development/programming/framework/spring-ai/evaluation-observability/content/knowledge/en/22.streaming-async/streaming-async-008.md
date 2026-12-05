# Observing Timeouts, Retries, and Stream Cancellation in Spring AI

> **Chapter:** Streaming and Asynchronous Processing  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluate Spring AI application quality using datasets, relevance, fact checking, RAG testing, and tool calling; simultaneously track metrics, traces, tokens, cost, and latency to uncover root causes of regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish connection timeouts, first-content timeouts, inter-chunk idle timeouts, model attempt deadlines, and overall request deadlines.
2. Explain why a Reactor timeout typically cancels upstream and emits `TimeoutException` downstream, whereas a user cancelling a subscription produces `CANCEL`.
3. Design bounded retries with backoff, jitter, error classification, and time budgets; never blindly retry after sending content to the user.
4. Distinguish the states of **request**, **model attempt**, **SDK call**, and **HTTP delivery** across complete/error/timeout/cancel.
5. Wire client disconnects to SDK cancellation APIs, stop timers/spans promptly, and record partial answers together with incomplete usage.
6. Test timeouts, retries, cancellations, and partial output using `StepVerifier`, virtual time, and simulated publishers.
7. Use metrics and traces to explain how retries and timeouts affect relevance, groundedness, completeness, token usage, cost, and latency.

## 1. Why Must You Observe Timeouts, Retries, and Cancellations Together?

A RAG question is sent to Spring AI. The retriever finds documents, the model begins streaming an answer, and the provider slows down. The user waits a few seconds and closes the tab. If you count only failed requests, you cannot tell:

- Did the model fail to emit a first chunk, or did it already stream a partial answer?
- Was the timeout due to connection setup, silence between two chunks, or exceeding the overall request deadline?
- Did the application actively cancel due to a timeout, or did the browser disconnect?
- Did retries spawn additional model calls and incur extra cost?
- Did a side-effecting tool call execute before a retry happened?
- Was a partial answer mistakenly scored as a complete answer?

Each of these signals means something different. A stream can be cancelled at the subscriber while the provider continues processing for some time. A timeout can look like an error downstream while upstream observes cancellation. A retry can turn a failed attempt into a succeeded request, even though the request already spent resources on the earlier attempt.

```mermaid
flowchart TD
    R["Request accepted"] --> A["Model attempt 1"]
    A --> F{"First content?"}
    F -->|Yes| C["Stream chunks"]
    F -->|Expired| T["TimeoutException"]
    C --> I{"Idle gap / deadline?"}
    I -->|Yes| T
    I -->|No| D{"Client still receiving?"}
    D -->|No| X["Cancel upstream"]
    D -->|Yes| E["Complete / error"]
    T --> Q{"Retry allowed?"}
    Q -->|Yes| B["Backoff then next attempt"]
    Q -->|No| Z["Request terminal"]
    B --> A
    X --> Z
    E --> Z
```

**Principle:** Observe the request outcome and each attempt outcome separately; record the exact boundary where timeout/cancel occurred; never collapse incomplete data into a clean success.

## 2. Four Kinds of Timeouts with Distinct Meanings

A label like "10-second timeout" is insufficient for diagnosis. You must state where the clock starts and what resets it.

| Timeout Kind | Starts When | Expires When | Question Answered |
| --- | --- | --- | --- |
| **Connect/transport timeout** | SDK begins opening a connection | Fails to connect or receive transport response in time | Can a connection to the provider be established? |
| **First-content timeout** | Model attempt subscribes/dispatches | No first useful content arrives within budget | How long must the user wait to see the answer begin? |
| **Inter-chunk idle timeout** | A valid content chunk arrives | No next chunk arrives within the allowed gap | Did the stream stall mid-generation? |
| **Attempt deadline** | A model/tool attempt starts | Attempt has not terminated within its total budget | Is one provider invocation taking too long? |
| **Request deadline** | Request is accepted or orchestration starts | Entire pipeline, including retrieval, retries, and backoff, exceeds budget | Did the system fulfill the request within SLA? |

Connect timeouts are typically configured on the HTTP client or provider SDK. Reactor's `timeout` on a publisher watches signals at that publisher's boundary; it does not necessarily measure TCP connect time or internal provider processing time.

### `Flux.timeout(Duration)` Typically Measures Silence Gaps

With `Flux`, `timeout(Duration)` limits the time from subscription to the first signal and thereafter limits the gap between consecutive signals. The timer resets whenever the publisher emits `onNext`.

This has two consequences:

- If a model emits one chunk per second, `timeout(3s)` may never expire even if the total stream runs for a minute.
- If the publisher emits metadata or heartbeats without text, a timer on raw events resets even though the user still sees no content.

If the goal is **first visible content**, measure on the content stream after filtering out non-content events, or use a dedicated first-content timer. If the goal is **total request duration**, you need an absolute deadline that does not reset on each chunk.

## 3. Placing Timeouts at the Right Boundaries

A Spring AI request spans multiple layers: HTTP, retrieval, tools, model calls, stream adapters, and client delivery. A timeout at one layer cancels or errors at that layer; never pick a single number and apply it blindly to every operation.

| Boundary | Example Budget | Behavior on Expiration |
| --- | ---: | --- |
| HTTP connect | 1–3 seconds | Transport raises connection error |
| Retrieval | 300–800 ms | Aborts query or returns retrieval error |
| First content | 3 seconds | No initial content arrived in time |
| Inter-chunk idle | 5 seconds | Stream stopped emitting content for too long |
| Model attempt | 15 seconds | Cancels running attempt |
| Request end-to-end | 25 seconds | Stops the whole pipeline and any remaining retries/backoff |

These figures are **illustrative examples**; choose them based on SLA, provider, and dataset difficulty. Sub-budgets must fit within the remaining request deadline; never give each layer 25 seconds and let total request time stretch across minutes.

### Timeouts Along the Pipeline Sequence

```text
request deadline: 25 s (starts at HTTP request)
  retrieval budget:       max 0.8 s
  context assembly:       max 0.2 s
  model attempt 1:        max 10 s
  retry backoff:          max 0.4 s
  model attempt 2:        max 10 s
  response delivery:      remaining budget
```

If retrieval takes 700 ms, roughly 24.3 seconds remain for the request. Do not still grant a full 25 seconds to the model attempt, or the total pipeline will exceed the deadline. An **absolute deadline** can be passed down across steps so each step computes its remaining budget.

### Distinguishing Server Timeouts from Proxy/Client Timeouts

A gateway or browser may close the connection before the model attempt timeout fires. Conversely, the server may hit its deadline and close the HTTP stream first. Record separately:

- `server_request_deadline_exceeded`
- `model_attempt_timeout`
- `http_client_disconnect_observed`
- `sdk_cancel_requested` / `sdk_cancel_observed`

Do not infer that the client cancelled just because the server threw `TimeoutException`; nor infer that the model provider stopped just because the HTTP response closed.

## 4. Reactor Timeouts: First Content and Idle Gaps

For a publisher emitting only text content, you can enforce separate budgets for the first useful chunk and inter-chunk silence:

```java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<String> contentWithIdleLimit(
        Flux<String> source,
        Duration firstContentBudget,
        Duration interChunkIdleBudget) {

    return source
            .filter(chunk -> chunk != null && !chunk.isBlank())
            .timeout(
                    Mono.delay(firstContentBudget),
                    chunk -> Mono.delay(interChunkIdleBudget));
}
```

`firstContentBudget` applies only before the first content signal. After each chunk, `interChunkIdleBudget` governs the wait for the next one. When either timer fires, Reactor cancels upstream and downstream receives `TimeoutException` unless handled by a fallback.

In Spring AI applications, the raw stream may be `Flux<ChatResponse>` containing metadata-only events. The adapter should extract content deltas before applying first-content/idle timeouts if the metric targets display responsiveness. If you also need timeouts for raw provider events, attach a separate probe at the raw event boundary.

### Idle Timeout Is Not a Request Deadline

A publisher emitting one chunk every 2 seconds can run indefinitely without tripping a 5-second idle timeout. You therefore need a separate overall deadline for the request/attempt. Never label a timer backed only by a per-chunk resetting timeout as `request_duration`.

## 5. Absolute Deadlines That Do Not Reset per Chunk

One way to enforce a deadline is to keep a fixed expiration instant using a monotonic clock. The helper below illustrates using `timeout(firstTimeout, nextTimeoutFactory)` to compute **remaining time** after each signal:

```java
import java.time.Duration;
import java.util.Objects;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class AbsoluteDeadline {
    private AbsoluteDeadline() {}

    public static <T> Flux<T> apply(
            Flux<T> source, Duration budget) {

        Objects.requireNonNull(source);
        Objects.requireNonNull(budget);
        if (budget.isNegative() || budget.isZero()) {
            return Flux.error(
                    new IllegalArgumentException("budget must be positive"));
        }

        return Flux.defer(() -> {
            long deadlineNanos =
                    System.nanoTime() + budget.toNanos();
            Mono<Long> firstTimeout = Mono.delay(budget);

            return source.timeout(
                    firstTimeout,
                    value -> {
                        long remaining =
                                deadlineNanos - System.nanoTime();
                        Duration wait = Duration.ofNanos(
                                Math.max(0L, remaining));
                        return Mono.delay(wait);
                    });
        });
    }
}
```

The deadline is initialized inside `Flux.defer`, giving each subscription its own budget. After each `onNext`, the helper computes remaining time against that same deadline; new chunks never extend the total budget. `System.nanoTime()` is suitable for elapsed time within a single process, not for UTC timestamps or cross-host comparisons.

This helper is a technical illustration. In production, pass a deadline object down the pipeline, pick an appropriate scheduler, and handle `TimeoutException`/cancellation explicitly at each boundary. Virtual-time tests must inject clocks/schedulers rather than mixing in the system clock directly.

## 6. Retry: New Subscription, New Attempt

In Reactor, `retry`/`retryWhen` re-subscribes to the upstream publisher when an eligible error occurs. For a streaming model call, this typically means **calling the provider again** if the publisher is lazily constructed.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.util.retry.Retry;

Flux<String> answer = Flux.defer(
        () -> modelClient.streamContent(prompt))
    .timeout(Duration.ofSeconds(10))
    .retryWhen(Retry.backoff(
            2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(this::isTransientFailure));
```

`Retry.backoff(2, ...)` allows at most **two retries after the initial attempt**, i.e., up to three attempts total if both retries fire. `Flux.defer` creates a fresh publisher per subscription; if you hold onto a hot publisher or an already-created response, retries may not dispatch a fresh request as intended.

### Which Errors Are Retryable?

| Error Category | Typically Appropriate Policy |
| --- | --- |
| Network reset / temporary connection failure | Retryable if no content was emitted and deadline remains |
| HTTP 429 / rate limit | Honor `Retry-After` if exposed by SDK; backoff and cap concurrency |
| Transient HTTP 5xx | Bounded retry |
| Timeout before first chunk | Retryable if call is safe and budget remains |
| Invalid API key / 401 / 403 | Never retry blindly; fix credentials/permissions |
| Invalid request / 400 / schema error | Do not retry with identical payload |
| Content policy refusal | Do not retry to bypass policy |
| Tool validation / business error | Retry only under explicit recovery conditions |
| Client cancellation | Do not retry; the subscriber is gone |

`isTransientFailure` must classify exceptions against the real SDK/provider. Avoid retrying every `RuntimeException`: that can repeat programming bugs, repeat side effects, or amplify load during an outage.

### Backoff, Jitter, and Deadlines

Exponential backoff increases wait intervals between attempts; jitter spreads retry timing so concurrent requests do not stampede the provider simultaneously. However, backoff consumes the request deadline. Before each retry, check:

- Is enough time left for a meaningful attempt?
- Is token/cost budget still available?
- Did the provider specify a required wait interval?
- Has the request already emitted content to the user?
- Is the failure recoverable via retry?

If 500 ms remain in the request deadline and the next backoff is 2 seconds, do not schedule a retry only to leave the request hanging until the overall timeout fires.

## 7. Never Blindly Retry After Content Has Been Emitted

This rule is especially critical for streaming. Suppose attempt 1 already sent:

> "Per the policy, the application must be submitted 3 business days in advance..."

Then the connection drops. If you retry the whole call and append attempt 2's chunks onto the same response, the user may see duplicated openings, altered citations, or contradictory statements.

A cautious policy is to auto-retry **only before the first useful content is emitted**:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import reactor.core.publisher.Flux;
import reactor.util.retry.Retry;

Flux<String> retryBeforeVisibleContent(String prompt) {
    return Flux.defer(() -> {
        // Per-request-subscription state preserved across attempts
        // belonging to that single request.
        AtomicBoolean visibleContentEmitted =
                new AtomicBoolean(false);

        Flux<String> attempts = Flux.defer(
                () -> modelClient.streamContent(prompt))
                .doOnNext(chunk -> {
                    if (chunk != null && !chunk.isBlank()) {
                        visibleContentEmitted.set(true);
                    }
                });

        return attempts.retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .filter(error ->
                                !visibleContentEmitted.get()
                                && isTransientFailure(error)));
    });
}
```

The outer `Flux.defer` creates an isolated flag per request subscriber; the flag is not reset when `retryWhen` re-subscribes. Once useful content has been emitted, subsequent errors fail the filter and propagate downstream.

If your product implements a resume protocol with sequence numbers/cursors and client-side deduplication, you can design post-content retries under that explicit contract. Without resume support, the safe option is usually to mark partial/error and request a new turn rather than blindly concatenating new output onto old output.

### Metadata Is Not Displayable Content

If the source is `Flux<ChatResponse>`, an event may carry only usage or finish metadata. Never set `visibleContentEmitted` merely because an event arrived. Set it only when the adapter confirms a non-blank content delta or payload actually sent to the UI.

## 8. Combining Timeouts with Retries: Operator Order Determines What You Measure

Example request with per-attempt idle timeout, bounded retries, and overall deadline:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Flux<String> requestStream(String prompt) {
    return Flux.defer(() -> {
        AtomicInteger attemptNumber = new AtomicInteger();
        AtomicBoolean visibleContentEmitted = new AtomicBoolean(false);

        Flux<String> oneAttempt = Flux.defer(() -> {
            int attempt = attemptNumber.incrementAndGet();
            return modelClient.streamContent(prompt)
                    .doOnNext(chunk -> {
                        if (chunk != null && !chunk.isBlank()) {
                            visibleContentEmitted.set(true);
                        }
                    })
                    .doFinally(signal ->
                            metrics.recordAttemptTerminal(
                                    attempt, signal));
        });

        Flux<String> retried = oneAttempt
                .timeout(
                        Mono.delay(Duration.ofSeconds(3)),
                        chunk -> Mono.delay(Duration.ofSeconds(5)))
                .retryWhen(
                        Retry.backoff(2, Duration.ofMillis(200))
                                .maxBackoff(Duration.ofSeconds(1))
                                .filter(error ->
                                        !visibleContentEmitted.get()
                                        && isTransientFailure(error)));

        return AbsoluteDeadline.apply(
                        retried, Duration.ofSeconds(20))
                .doFinally(metrics::recordRequestTerminal);
    });
}
```

Significance of operator placement:

- `doFinally` inside `oneAttempt` runs for **each attempt**.
- `timeout(first, next)` enforces first-content and idle limits for each subscription; on expiration it cancels upstream and delivers `TimeoutException` to the retry operator.
- `retryWhen` starts a new attempt if the error passes the filter and retry budget remains.
- `AbsoluteDeadline` wraps the entire retry/backoff chain; the total deadline never resets when a new attempt starts.
- The outermost `doFinally` records the **final request outcome** on complete, error, or cancel.

In this example, `AbsoluteDeadline` starts when `requestStream` is subscribed. If retrieval ran earlier and the SLA starts at HTTP request receipt, place the deadline around the **entire orchestration** or pass the expiration instant / remaining budget into `requestStream` rather than restarting a fresh 20 seconds at the model stage.

### Why Can an Attempt See `CANCEL` When the Request Times Out?

When a `timeout` operator expires, it cancels its upstream subscription. Thus `doFinally` on the attempt source may receive `SignalType.CANCEL`, while downstream of `timeout` receives `TimeoutException` (`ON_ERROR`). These two outcomes do not contradict each other: they are observed at **two different boundaries**.

Never classify every upstream `CANCEL` as "user closed tab." To identify the cause, correlate it with the timeout operator, request deadline, or downstream cancellation at the outer boundary.

## 9. Distinguishing Terminal Signals by Boundary

| Measured Boundary | Timeout Fired at Outer Operator | User Cancelled Subscription |
| --- | --- | --- |
| Source / model attempt | Often sees `CANCEL` as timeout cancels upstream | Often sees `CANCEL` propagated down |
| After timeout operator | Receives `TimeoutException` / `ON_ERROR` | Receives `CANCEL` if downstream cancels |
| After retry operator | May complete if later attempt succeeds; errors if retries exhausted | `CANCEL`; retries/backoff aborted |
| HTTP response delivery | May close due to server timeout/error | May observe client disconnect/cancel |
| Provider | Depends on whether SDK sends cancel and provider honors it | Cannot infer from Reactor signal that provider stopped |

### `doOnCancel`, `doOnError`, `doFinally`

- `doOnCancel` runs only when the subscription is cancelled at that operator's position.
- `doOnError` runs when an error crosses the boundary, such as `TimeoutException`.
- `doOnComplete` runs only on normal completion.
- `doFinally` receives `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`, making it suitable for general lifecycle cleanup.

Never rely on `doOnComplete` as the sole place to stop spans or release resources, because error and cancel bypass it. Nor rely solely on `doFinally(CANCEL)` to infer who initiated the cancellation.

## 10. Connecting Cancellation to the SDK and Client Disconnects

In WebFlux, when a client disconnects, the response publisher can receive a cancellation signal. Whether cancellation reaches the SDK depends on whether the adapter wires that signal to the SDK's cancel API.

Illustrative example with an SDK call handle:

```java
import reactor.core.publisher.Flux;

Flux<String> streamFromSdk(SdkClient sdk, Request request) {
    return Flux.defer(() -> {
        SdkCallHandle handle = sdk.startStream(request);
        return Flux.from(handle.publisher())
                .doOnCancel(handle::cancel);
    });
}
```

`SdkCallHandle` is an illustrative interface. Real SDKs may return `Disposable`, `Call`, `CancellableFuture`, or a listener registration. Read the SDK contract to know:

1. Does `cancel()` stop callbacks only, or also abort the underlying network request?
2. Is `cancel()` thread-safe and idempotent?
3. Can the SDK still fire a terminal callback after `cancel()`?
4. Might the provider already have processed/generated extra tokens before receiving the cancel?
5. Will final usage still arrive via callback or billing API?

### Do Not Turn Cancellation Into a Successful Fallback

`onErrorResume` handles errors, not pure Reactor cancellation signals. Do not try to turn every failure into a fallback string so dashboards always report completed. If the user has left the page, a fallback cannot even be delivered; if cancellation came from a server timeout, record the timeout and policy explicitly.

### Cancelling Multiple Resources in One Request

An agent may have an active model stream, tool call, and retrieval running in parallel. When the request cancels, stop unneeded work per policy:

- Cancel the model stream subscription.
- Invoke SDK/provider cancellation if the API supports it.
- Cancel pending tool calls where safe.
- Stop retry/backoff timers.
- Do not cancel mandatory auditing or billing reconciliation if they must finish independently; move them to their own job lifecycle.

## 11. Partial Answers: Storing and Evaluating Properly

When timeout, cancel, or error occurs after several chunks, the response may contain emitted yet incomplete text. Store states separately:

| Field | Example Values | Meaning |
| --- | --- | --- |
| `request_outcome` | `ERROR` / `CANCELLED` / `COMPLETED` | Result at the request boundary |
| `attempt_outcome` | `CANCELLED` / `ERROR` / `COMPLETED` | Result of each model call |
| `content_state` | `EMPTY` / `PARTIAL` / `COMPLETE` / `UNKNOWN` | Completeness of output |
| `termination_reason` | `FIRST_CONTENT_TIMEOUT` / `IDLE_TIMEOUT` / `CLIENT_DISCONNECT` | Observed cause |
| `retry_count` | `1` | Actual number of retries |
| `usage_state` | `FINAL` / `PARTIAL` / `UNAVAILABLE` | Confidence of usage data |
| `evidence_manifest_ref` | `audit://...` | RAG context actually sent to the model |
| `finish_reason` | `stop` / `length` / `tool_calls` / `unknown` | Provider finish reason if available |

### Scoring Quality on Partial Output

- **Complete atomic claims already emitted** can be checked for groundedness if the exact attempt's evidence snapshot is preserved.
- Claims cut off mid-sentence must be marked `NOT_JUDGED`, never automatically flagged as factual errors.
- `full_answer_completeness` must not be scored like a completed response if the stream cancelled or timed out.
- If the model emitted the full answer while HTTP delivery broke, separate provider content completion from client delivery completion.
- Never treat `onComplete` as sufficient content if the provider finish reason is `length` or a tool handoff.

For example, the model emits "The deadline is 3 business days" and then times out before emitting the exception "except in the case of supplemental filings." The first claim may be grounded, yet the overall answer misses a critical condition. Fast first-content latency cannot compensate for degraded completeness.

## 12. Retries and Tool Side Effects

Retrying model generation and retrying tool execution carry very different risks.

| Operation | Risk on Retry | Safeguard |
| --- | --- | --- |
| Pure model generation | Extra tokens/cost, duplicated text if already streamed | Retry only before first content; attempt ID; budgets |
| Vector retrieval | Extra load; results may drift with index updates | Pin index version/query; bound retries |
| Reranker | Extra compute; ordering may shift | Record version and input candidates |
| Read-only tool | Extra load; snapshot may change | Idempotent reads, version/consistency checks |
| Write tool | Duplicate side effects | Idempotency keys, deduplication, transactions/outbox |
| Notification/payment tool | Double send or double charge | Never retry blindly; check status and idempotency |

For side-effecting tools, a timeout does not prove the action did not run. The server may have processed it while the response was lost. Before retrying, query status by operation ID / idempotency key or use a deduplicating workflow.

### Request ID, Call ID, and Attempt ID

One request can make multiple model calls, and each call can have multiple attempts:

```text
request_id = req-008
  call_id = answer-call-1
    attempt_id = attempt-1   timeout before content
    attempt_id = attempt-2   completed
  call_id = tool-planning-call
    attempt_id = attempt-1   completed with tool handoff
  call_id = final-answer-call
    attempt_id = attempt-1   cancelled after partial content
```

Never collapse three model calls into a single attempt. Request cost must sum across attempts actually executed by the provider using their corresponding usage/billing records; if any attempt lacks usage, flag total cost as incomplete.

## 13. Metrics and Traces for Timeouts, Retries, and Cancellations

A useful dashboard separates occurrence counts from time-to-occurrence:

| Suggested Metric | Meaning | Recommended Tags |
| --- | --- | --- |
| `ai.stream.timeout.total` | Total timeouts | `scope=first_content/idle/attempt/request`, `stage` |
| `ai.stream.retry.total` | Retries executed | `reason_class`, `stage` |
| `ai.stream.retry.exhausted` | Requests exhausting retries | `stage`, `provider_family` |
| `ai.stream.cancel.total` | Cancellations at boundary | `boundary=attempt/request/delivery` |
| `ai.stream.partial.total` | Requests ending after emitting partial content | `reason` |
| `ai.stream.time_to_timeout` | Time elapsed until timeout | `scope`, `stage` |
| `ai.stream.backoff.duration` | Wait time between attempts | `provider_family` |
| `ai.stream.attempt.duration` | Duration of each attempt | `outcome`, `stage` |
| `ai.stream.request.duration` | End-to-end duration | `outcome` |
| `ai.stream.usage.coverage` | Share of attempts with final usage | `provider_family`, `outcome` |

These metric names are application-defined examples. Never use `request_id`, `call_id`, `attempt_id`, prompts, or document IDs as metric labels due to high cardinality and data-exposure risks.

### Trace Hierarchy

```text
request span
  retrieval span
  model call span
    attempt 1 span
      first-content timer
      timeout event
    retry backoff span/event
    attempt 2 span
      stream chunks
      terminal completed
  response delivery span
```

Each attempt should have an explicit span or event; retries do not erase prior attempt history. Record the exception/timeout at the boundary where it fired, and record cancellation on the upstream attempt if an operator cancelled it. Do not record two unrelated errors when they are merely two views of a single timeout.

### Usage and Cost

Providers may omit final usage when a stream cancels or times out. Therefore:

- `usage_state=FINAL` only when the provider/adapter confirms final usage.
- `PARTIAL` is a provisional snapshot; never treat it as final billed usage.
- `UNAVAILABLE` does not mean 0 tokens or free.
- Retries create additional attempts; never sum cumulative snapshots within one attempt, and never drop costs from other attempts.
- When billing reconciliation data arrives later, update costs by provider request ID while avoiding double-counting.

## 14. Spring AI: Structuring a Pipeline with Retry and Deadline

The skeleton below uses Reactor. Whether to call `ChatClient.stream().content()` or `.chatResponse()` depends on your Spring AI/provider version; write an adapter matching your project's response type:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.client.ChatClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class StreamingAnswerService {
    private final ChatClient chatClient;
    private final StreamMetrics metrics;

    public Flux<String> answer(String question) {
        return Flux.defer(() -> {
            AtomicInteger attempts = new AtomicInteger();
            AtomicBoolean visible = new AtomicBoolean();

            Flux<String> oneAttempt = Flux.defer(() -> {
                int attempt = attempts.incrementAndGet();
                return chatClient.prompt()
                        .user(question)
                        .stream()
                        .content()
                        .filter(text -> text != null && !text.isBlank())
                        .doOnNext(text -> visible.set(true))
                        .doFinally(signal ->
                                metrics.recordAttempt(attempt, signal));
            });

            Flux<String> retryable = oneAttempt
                    .timeout(
                            Mono.delay(Duration.ofSeconds(3)),
                            chunk -> Mono.delay(Duration.ofSeconds(5)))
                    .retryWhen(
                            Retry.backoff(2, Duration.ofMillis(200))
                                    .maxBackoff(Duration.ofSeconds(1))
                                    .jitter(0.5)
                                    .filter(error ->
                                            !visible.get()
                                            && isTransient(error)));

            return AbsoluteDeadline.apply(
                            retryable, Duration.ofSeconds(20))
                    .doFinally(metrics::recordRequest);
        });
    }

    private boolean isTransient(Throwable error) {
        // Classify against real provider SDK exceptions/statuses.
        return error instanceof java.io.IOException
                || error instanceof TimeoutException;
    }
}
```

This skeleton illustrates the decision flow; add real imports, adapters, metrics recorders, and exception classification. The example retries only before useful content arrives. If `content()` does not carry finish reasons or usage, capture metadata from the response stream inside the same subscription or use an appropriate adapter.

### What to Watch When Placing `doFinally`

`metrics.recordAttempt` sits inside the per-attempt publisher, so it runs on each re-subscription. `metrics.recordRequest` sits outside retry and deadline, so it records one final outcome for the request. If the recorder needs to distinguish timeouts from client cancellations, pass an explicit reason state from the operator/boundary rather than guessing from `SignalType.CANCEL` alone.

## 15. Testing Timeouts with `StepVerifier` and Virtual Time

Virtual time lets you test timeouts without real-time delays. Create the publisher **inside `withVirtualTime`'s supplier** so Reactor uses the virtual scheduler.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamTimeoutTest {

    @Test
    void timesOutBeforeFirstChunk() {
        StepVerifier.withVirtualTime(() ->
                Flux.<String>never()
                        .timeout(Duration.ofSeconds(3)))
                .thenAwait(Duration.ofSeconds(3))
                .expectError(TimeoutException.class)
                .verify();
    }

    @Test
    void idleTimeoutBetweenChunks() {
        StepVerifier.withVirtualTime(() ->
                Flux.concat(
                        Flux.just("first"),
                        Flux.never())
                        .timeout(Duration.ofSeconds(2)))
                .expectNext("first")
                .thenAwait(Duration.ofSeconds(2))
                .expectError(TimeoutException.class)
                .verify();
    }
}
```

The first test verifies expiration when no initial signal arrives within 3 seconds; the second verifies expiration when a stream emits a first chunk and then stays silent for 2 seconds. These test operator semantics, not real provider latency.

### Testing Retries and Attempt Counts

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class StreamRetryTest {

    @Test
    void retriesTransientFailureUpToConfiguredLimit() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Flux.defer(() -> {
                    int attempt = attempts.incrementAndGet();
                    if (attempt < 3) {
                        return Flux.error(
                                new IOException("temporary"));
                    }
                    return Flux.just("answer");
                }).retryWhen(
                        Retry.backoff(2, Duration.ofSeconds(1))
                                .jitter(0.0)))
                .thenAwait(Duration.ofSeconds(3))
                .expectNext("answer")
                .verifyComplete();

        assertEquals(3, attempts.get());
    }
}
```

`Retry.backoff(2, ...)` allows at most two retries, so the test succeeds on the third attempt. Real test suites should also cover non-retryable errors, exhausted retry budgets, and request deadlines expiring during backoff.

## 16. Testing Cancellations and No-Retry After Partial Content

### Cancellation Must Record the Right Signal

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class StreamCancelTest {

    @Test
    void downstreamCancelIsRecordedAsCancel() {
        AtomicReference<SignalType> terminal =
                new AtomicReference<>();

        Flux<Long> stream = Flux.interval(
                        java.time.Duration.ofMillis(100))
                .doFinally(terminal::set);

        StepVerifier.create(stream)
                .expectNext(0L)
                .thenCancel()
                .verify();

        assertEquals(SignalType.CANCEL, terminal.get());
    }
}
```

This test verifies cancellation at a single Reactor boundary. It does not prove a real SDK/provider received cancellation; integration tests must confirm the adapter calls `handle.cancel()` or the equivalent API.

### No Retry After Partial Answer Emission

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class NoRetryAfterPartialTest {

    @Test
    void doesNotReplayAfterVisibleChunk() {
        AtomicInteger attempts = new AtomicInteger();

        Flux<String> result = Flux.defer(() -> {
            AtomicBoolean visible = new AtomicBoolean();
            return Flux.defer(() -> {
                int attempt = attempts.incrementAndGet();
                if (attempt == 1) {
                    return Flux.concat(
                            Flux.just("partial answer"),
                            Flux.error(new IOException("reset")));
                }
                return Flux.just("new full answer");
            })
            .doOnNext(chunk -> visible.set(true))
            .retryWhen(Retry.backoff(
                    2, Duration.ofMillis(10))
                    .filter(error -> !visible.get()));
        });

        StepVerifier.create(result)
                .expectNext("partial answer")
                .expectError(IOException.class)
                .verify();

        assertEquals(1, attempts.get());
    }
}
```

Here `visible` sits outside the retried publisher yet inside the request-level `Flux.defer`, so it persists across attempts while staying isolated across subscribers. Once the first chunk is emitted, subsequent errors are no longer eligible for retry.

## 17. Operations and Regression Checklist

| Question | Required Evidence |
| --- | --- |
| Which boundary owns the timeout? | Connect/first-content/idle/attempt/request/delivery |
| Does the timer reset on every event or only useful content? | Predicate definition and operator placement |
| Is there an overall deadline? | Deadline starts at request and includes backoff |
| Does retry classify errors? | Retryable statuses/exceptions, max attempts, jitter |
| Does source create a new request on retry? | Lazy publisher/`Flux.defer` and attempt IDs |
| Can post-content retry cause duplicates? | Visible-content gate or resume/dedup protocol |
| Do tools have side effects? | Idempotency keys and operation state checks |
| Does timeout cancel upstream? | Attempt `doFinally(CANCEL)` and downstream `TimeoutException` |
| Does client disconnect reach the SDK? | SDK cancel API invoked and verified via integration test |
| Do spans stop on every terminal path? | Complete/error/cancel tests |
| Is final usage captured? | `FINAL/PARTIAL/UNAVAILABLE`, billing reconciliation |
| Are partial answers scored as full? | `content_state` and evaluation policy |
| Do metrics separate request and attempt? | Outcome counters, durations, and retry counts |
| Is telemetry sampled or missing? | Coverage and sample counts per version |

### Hypothetical Regression Experiment

| Metric | Pipeline A | Pipeline B |
| --- | ---: | ---: |
| p95 first-content latency | 480 ms | 390 ms |
| Request completion rate | 95% | 87% |
| Retry attempts/request | 0.08 | 0.62 |
| Partial response rate | 2% | 9% |
| Final usage coverage | 97% | 71% |
| Groundedness on completed | 0.92 | 0.90 |
| Full-answer completeness | 0.91 | 0.82 |
| Cost per successful answer | 0.012 USD | 0.016 USD |

B achieves faster first content yet lower completion, far more retries, lower usage coverage, and higher cost. Do not conclude B is better from TTFC alone. Investigate timeout policies, provider rate limits, cancellation propagation, post-partial retries, and usage metadata before releasing.

## 18. Practice Exercise

A travel-policy question request has a 20-second overall deadline. The pipeline uses retrieval and model streaming. **Hypothetical** data:

| Milestone | Attempt 1 | Attempt 2 |
| --- | ---: | ---: |
| Attempt start | 600 ms | 4,200 ms |
| First content chunk | None | 4,650 ms |
| Last content chunk | None | 11,000 ms |
| Terminal | Timeout at 4,000 ms | Complete at 11,300 ms |
| Usage | Unavailable | Final: input 1,000, output 180 |

The request is accepted at 0 ms; retrieval/context assembly takes 600 ms before attempt 1. Backoff between attempts is 200 ms. After attempt 2 finishes, the server sends the response and the client receives completion at 11,500 ms. Illustrative pricing: input 0.50 USD / 1M tokens; output 2.00 USD / 1M tokens.

**Questions:**

1. Which terminal signal does attempt 1 observe at the source boundary if the timeout operator cancels upstream? What does downstream of timeout see?
2. Explain how the timeline leads to attempt 2 starting at 4,200 ms relative to request acceptance.
3. Compute time-to-first-content from request acceptance and from attempt 2 start.
4. Compute request duration to server terminal and to client delivery completion.
5. Can request usage/cost be reported as 0 because attempt 1 lacked usage?
6. Compute attempt 2's base cost using the illustrative pricing.
7. If attempt 1 had already emitted one chunk before timing out, should the system automatically retry and append attempt 2?
8. If the client disconnects at 8,000 ms during attempt 2, which outcomes must be recorded?

### Suggested Answers

1. The attempt source typically sees `CANCEL` because the timeout operator cancels upstream. Downstream of timeout sees `TimeoutException` / `ON_ERROR`; these are two signals at two different boundaries.
2. Attempt 1 started at 600 ms after retrieval/context assembly, timed out at 4,000 ms, and waited 200 ms backoff, placing attempt 2's start at 4,200 ms. In a real system, measure each milestone directly rather than inferring from one total.
3. From request: `4,650 ms`. From attempt 2: `4,650 - 4,200 = 450 ms`.
4. Server request terminal: `11,300 ms` from acceptance. Client delivery completion: `11,500 ms`; the two milestones differ by 200 ms.
5. No. Attempt 1's usage is `UNAVAILABLE`; that does not mean 0 tokens or zero cost. Total request cost remains incomplete until billing reconciliation or reliable usage for attempt 1 arrives.
6. Input: `1,000 × 0.50 / 1,000,000 = 0.00050 USD`. Output: `180 × 2.00 / 1,000,000 = 0.00036 USD`. Total **0.00086 USD** for attempt 2, excluding any other fees.
7. Never retry blindly. Once content has been emitted to the client, retrying can duplicate text or create contradictions. Retry only with a designed and tested resume/dedup protocol; otherwise mark partial/error.
8. Request/client boundary records `CANCELLED` or disconnect per the actual signal; attempt 2 may see `CANCEL` if cancellation propagates down. Record `cancel_requested`/`cancel_observed`, partial content, and usage state. Never claim the provider stopped processing or did not bill.

## Takeaways

- **Timeouts require explicit boundaries:** connect, first content, idle gap, attempt, and request deadlines answer different questions.
- **`Flux.timeout(Duration)` measures silence gaps between signals:** it does not cap total duration while chunks keep arriving; metadata-only events can also reset the timer.
- **Retry is a new subscription/attempt:** use lazy publishers, bound attempts, apply backoff and jitter, classify errors, and honor an overall deadline.
- **Never retry blindly after partial content:** output can duplicate, citations shift, and answers contradict; use resume/dedup if continuation is required.
- **Timeouts and cancellations yield different signals per boundary:** downstream timeouts typically surface as `TimeoutException`, while upstream may see `CANCEL`; client cancel is not an ordinary error.
- **Wire cancellation to the SDK:** cancel the subscription, call SDK cancel APIs when available, and record cancel requested/observed separately; providers may still incur usage and cost.
- **Evaluate partial answers properly:** score completed claims when evidence exists, and never score full-answer completeness on incomplete streams.
- **Observe requests and attempts separately:** metrics, spans, usage, cost, retries, and evidence provenance must attach to the exact request/call/attempt to surface RAG quality regressions.
