# Measuring Streaming Milestones When Required Data Is Present in Spring AI

> **Chapter:** Streaming and Asynchronous Processing  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests; simultaneously monitor metrics, traces, cost, and latency to detect quality regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Design a **milestone contract** for a streaming flow: which events to measure, where they originate, conditions for an event to exist, and how to bind them to the right request/model call.
2. Compute a duration **only when both matching milestones are observed**; distinguish `NOT_APPLICABLE`, `NOT_OBSERVED`, `UNAVAILABLE`, and a measured value of 0.
3. Record RAG, tool calling, and generation milestones such as `final_context_ready`, `model_subscribed`, `first_nonblank_content`, `last_content`, `terminal`, and `client_first_visible` without conflating them.
4. Write Java/Project Reactor instrumentation for `Flux` using a monotonic clock, capturing completed/error/cancel and avoiding fake observations or durations for unsubscribed streams.
5. Emit conditional milestones to Micrometer, test with `StepVerifier`, and read traces to distinguish slow retrieval, slow model generation, buffering, retries, or missing telemetry.
6. Connect latency with **quality** (relevance, groundedness, citations, completeness), usage, and cost when comparing Spring AI versions.

## 1. Only Measure a Milestone When a Real Event and Sufficient Data Exist

In streaming, not every request passes through every milestone. A request may return no RAG documents, a model stream may emit zero chunks, a tool may fail, a client may cancel before content is generated, and a provider may omit usage at the end.

If a system defaults every missing milestone to **0 ms**, dashboards easily produce false conclusions:

- A stream cancelled before its first chunk gets reported as **time to first content = 0 ms**: it looks instantaneous even though the user saw nothing.
- A provider omitting token usage gets reported as **cost = 0**: underestimating the cost of failed attempts.
- A retriever finishing with no relevant documents gets reported as **time to evidence = 0**: hiding missing data.
- A model finishing while the client lost its connection gets reported as **end-to-end success**: hiding delivery failures.

**Core principle of this lesson:** A measurement is valid only when **measurement conditions hold**, **both endpoints exist**, **boundaries match**, **units match**, and **data status is explicitly declared**.

```mermaid
flowchart TD
    R["User request"] --> Q["Retrieval / tool work"]
    Q --> E["Context ready / evidence available?"]
    E --> S["Model stream subscribe"]
    S --> X{"First content present?"}
    X -->|Yes| F["first_content timestamp"]
    X -->|Not yet| N["first_content: NOT_OBSERVED"]
    F --> T{"Terminal signal"}
    N --> T
    T -->|Complete| C["completion duration"]
    T -->|Error| ER["time to error"]
    T -->|Cancel| CA["time to cancel"]
    C --> M["Emit conditional metric + status"]
    ER --> M
    CA --> M
```

In this diagram, **context ready** means context assembly finished; **evidence available/sufficient** is a **separate content evaluation decision**. An assembled context that is empty still reaches `context_ready`, yet cannot claim to have sufficient evidence to answer.

## 2. Milestone Catalog and Presence Conditions

For a Spring AI Q&A application, divide milestones into three layers: request/pipeline, model subscription, and client delivery.

| Milestone | Recording Boundary | Presence Condition | When Missing |
| --- | --- | --- | --- |
| `request_accepted` | HTTP/controller or orchestration | A real request was accepted | No request to evaluate |
| `retrieval_started` | Before vector/tool query | Pipeline includes retrieval | `NOT_APPLICABLE` if not executed |
| `retrieval_completed` | Search returns success or empty | Call finished successfully | Failures must record `retrieval_error`, never completed |
| `first_candidate_received` | Retrieval stage | An actual candidate was returned | `NOT_APPLICABLE` when search succeeded but returned empty |
| `final_context_ready` | After filter/rerank/select/truncate, before model | Context assembly completed, even if empty | `NOT_OBSERVED` if stopped before this step |
| `sufficient_evidence_verified` | Evidence gate/evaluator | Final context verified to cover required facts | Never emit before evaluation runs |
| `model_subscribed` | Subscription to model publisher | An actual subscriber subscribed | Absent when `Flux` is merely assembled |
| `first_content` | First `onNext` satisfying content predicate | A valid chunk arrived | N/A if stream ended with no chunks |
| `first_citation_observed` | Streaming output citation parser | Parser confirms a complete citation marker | N/A if output does not require citations |
| `last_content` | Last valid chunk observed | At least one chunk arrived | N/A when no content ever arrived |
| `stream_terminal` | `doFinally` | Subscription ended via complete/error/cancel | Absent while still active |
| `client_first_visible` | UI or client renderer | UI rendered useful text | Never infer from server `onNext` |
| `client_completed` | Client confirms end received | Client received completion signal | Absent on disconnect/cancel |

Do not emit `sufficient_evidence_verified` merely because the retriever returned more than 3 documents or similarity exceeded 0.9. That is a **content decision** requiring a rubric, gold facts, or an appropriate evaluator.

### Distinguishing "First" Milestones

- **First byte:** May be HTTP headers or an SSE heartbeat, with no answer text.
- **First model event:** May contain role/metadata without text.
- **First nonblank content:** Contains meaningful characters per the chosen service predicate.
- **First citation:** First marker confirmed by the parser; does not prove the claim is correct.
- **First supported claim:** A **complete statement supported by evidence**; requires a claim-level parser and evaluator, not synonymous with the first chunk.
- **First visible content:** The UI actually displays content to the user.

There is no reason for every product to measure all of these. Pick the milestones that answer your diagnostic questions, then document their **trigger conditions**.

## 3. Distinguishing Not Applicable, Not Observed, and Unavailable

A production metric should carry a **data status**, not just a number.

| Status | Meaning | Example | How to Use |
| --- | --- | --- | --- |
| `OBSERVED` | Valid event received and measured | Subscribe to first chunk = 180 ms | Safe to include in distributions |
| `NOT_APPLICABLE` | Milestone is not part of this case's contract | Pipeline did not invoke retrieval | Exclude from that metric's sample pool |
| `NOT_OBSERVED` | Milestone could occur but has not been recorded yet | Stream still running; no chunk yet | Keep pending status |
| `UNAVAILABLE` | System knows data may exist, but no reliable source provides it | Provider returns no token usage after cancel | Report missing-data rate |
| `INVALID` | Timestamps use incompatible clocks/boundaries or invalid order | End before start from mismatched events | Do not compute latency; fix instrumentation |

**True zero vs. missing:** A 0 duration can be valid in tests with a fake clock or coarse clock resolution, but only when **both milestones were genuinely recorded** and subtracting them yields 0. Never use `0` as a sentinel for a missing value.

An illustrative event schema:

```json
{
  "request_id": "req-003",
  "call_id": "req-003-model-2",
  "milestone": "first_nonblank_content",
  "observation_boundary": "service_content_flux",
  "source": "reactor_doOnNext",
  "observed": true,
  "elapsed_nanos_since_subscription": 180000000,
  "clock_domain": "service-process-monotonic",
  "status": "OBSERVED"
}
```

Never treat `System.nanoTime()` as a UTC timestamp. It is suitable for **taking the difference of two timestamps in the same clock domain**, and cannot be directly combined with timestamps from a browser or another server without a synchronization method.

### When Is Computing Latency Valid?

A duration is valid to compute only if:

1. The **start milestone** is present and valid.
2. The **end milestone** is present and valid.
3. Both timestamps share the **same clock domain** or a reliable clock-alignment mechanism.
4. End is not before start; event ordering conforms to the contract.
5. The metric name clearly states its **scope** (request, provider attempt, model subscription, client).

If any condition is missing, output `N/A`/status; **never interpolate** a number just to fill a report column.

## 4. Multi-Milestone RAG Timeline: From Evidence to Stream Completion

Suppose a policy query requires two facts from documents. The timestamps below are **hypothetical**, all measured on the same service clock relative to request acceptance:

| Time | Event | Meaning |
| ---: | --- | --- |
| 0 ms | `request_accepted` | Start of server end-to-end measurement |
| 25 ms | `retrieval_started` | Auth/routing finished |
| 145 ms | `retrieval_completed` | Search finished, candidates returned |
| 195 ms | `rerank_completed` | Sources ranked |
| 225 ms | `final_context_ready` | Context assembled after filtering/truncation |
| 235 ms | `sufficient_evidence_verified` | Evidence gate verified sufficient facts |
| 250 ms | `model_subscribed` | Start of stream subscription measurement |
| 430 ms | `first_content` | First chunk containing content |
| 600 ms | `first_citation_observed` | Parser observed a complete citation marker |
| 1,040 ms | `last_content` | Last chunk containing content |
| 1,090 ms | `stream_terminal = complete` | Model publisher ended normally |

Meaningful calculations:

\[
\operatorname{retrievalLatency} = 145-25 = 120\text{ ms}
\]

\[
\operatorname{timeToContextReady} = 225-0 = 225\text{ ms}
\]

\[
\operatorname{evidenceVerificationLatency} = 235-225 = 10\text{ ms}
\]

\[
\operatorname{serviceTTFC} = 430-250 = 180\text{ ms}
\]

\[
\operatorname{subscriptionCompletion} = 1090-250 = 840\text{ ms}
\]

\[
\operatorname{tailAfterFirstContent} = 1090-430 = 660\text{ ms}
\]

\[
\operatorname{requestToFirstContent} = 430-0 = 430\text{ ms}
\]

You **cannot calculate** when the first text appeared in the browser from this table, because there is no `client_first_visible` event. Nor can you conclude provider TTFT was 180 ms: that value starts at the service subscription and ends at a framework-emitted content chunk.

### What "Required Data" Means

A user asks, "What is the deadline and who approves it?" The retriever finds a source for the deadline at 145 ms, while the approver source arrives only after another tool/fetch call. If the app measures `time_to_first_relevant_document`, that milestone is **not synonymous** with the context having both facts. Record separately:

- `first_relevant_evidence_seen`: first time a relevant passage was found **per labels or evaluation**.
- `required_evidence_ready`: final passage set contains all facts required by the rubric.
- `final_context_ready`: messages assembled even if evidence is missing.

The metric `time_to_required_evidence` is valid only when **gold facts/rubric support it** and `required_evidence_ready` was genuinely recorded. If the question has no supporting evidence in the corpus, this milestone does not exist; track **abstention correctness** instead of assigning 0.

## 5. Checking "First Useful Content" Cannot Look Only at the Opening String

In many applications, an answer begins with "According to the available documents..." and only later states the deadline or exception. `first_nonblank_content` measures the perception of generation starting, but **cannot measure when the user received actionable information**.

A workflow to define `first_supported_claim`:

1. Concatenate chunks in order and detect **complete sentence/claim boundaries**. Do not judge half a sentence cut off at "except in the case of...".
2. Verify the claim against the **actual context sent to that model call**, not merely the retrieved candidate list.
3. Check negations, units, effective scope, conditions, and citations.
4. Record the timestamp when the first claim is confirmed as **SUPPORTED** per the rubric.
5. Keep `judge_version`, `rubric_version`, and the evaluator's own latency if applicable.

This milestone **can be evaluated offline after the run finishes** by replaying chunks with their event timestamps. In that case, `first_supported_claim_time` is the recorded timestamp of the final chunk of that claim, **not** when the judge finished scoring; the two have different meanings and must have distinct names.

**Do not run an LLM judge at the end and claim the user already had the "first useful answer" at the first chunk timestamp**. A claim may only become accurate after an exception or cited source appears in later chunks.

### When a Citation Is Incomplete

A marker may be streamed across three chunks: `"["`, `"D01"`, `"]"`. `first_citation_observed` should only be recorded once the parser has received **the complete marker and a valid mapping**, not upon seeing `[`. Even with a valid marker, semantic citation support still requires checking the claim's content.

## 6. Reactor: A Conditional Milestone Recorder per Subscription

The Java 17+ example below creates isolated state per subscription via `Flux.defer`. It records `firstContent` only when a nonblank chunk arrives, updates `lastContent` on every valid chunk, and retains the terminal outcome and chunk counts. Each duration uses an injected monotonic `LongSupplier` clock for testability.

```java
import java.util.Objects;
import java.util.OptionalLong;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;
import java.util.function.LongSupplier;
import java.util.function.Supplier;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public final class ConditionalStreamMilestones {
    private ConditionalStreamMilestones() {}

    public record Sample(
            SignalType terminalSignal,
            OptionalLong firstContentNs,
            OptionalLong lastContentNs,
            long timeToTerminalNs,
            int totalChunks,
            int nonblankChunks) {}

    public static Flux<String> instrument(
            Supplier<Flux<String>> sourceFactory,
            LongSupplier nanoClock,
            Consumer<Sample> sampleSink) {

        Objects.requireNonNull(sourceFactory, "sourceFactory");
        Objects.requireNonNull(nanoClock, "nanoClock");
        Objects.requireNonNull(sampleSink, "sampleSink");

        return Flux.defer(() -> {
            long start = nanoClock.getAsLong();
            AtomicLong firstNs = new AtomicLong(-1L);
            AtomicLong lastNs = new AtomicLong(-1L);
            AtomicInteger all = new AtomicInteger();
            AtomicInteger nonblank = new AtomicInteger();

            Flux<String> source;
            try {
                source = Objects.requireNonNull(
                        sourceFactory.get(), "source Flux");
            } catch (Throwable ex) {
                // Convert upstream assembly errors to onError
                // so doFinally still records the terminal sample.
                source = Flux.error(ex);
            }

            return source
                    .doOnNext(chunk -> {
                        all.incrementAndGet();
                        if (chunk != null && !chunk.isBlank()) {
                            nonblank.incrementAndGet();
                            long now = nanoClock.getAsLong();
                            long elapsed = Math.max(0L, now - start);
                            firstNs.compareAndSet(-1L, elapsed);
                            lastNs.set(elapsed);
                        }
                    })
                    .doFinally(signal -> {
                        long duration = Math.max(
                                0L, nanoClock.getAsLong() - start);
                        OptionalLong first = firstNs.get() < 0
                                ? OptionalLong.empty()
                                : OptionalLong.of(firstNs.get());
                        OptionalLong last = lastNs.get() < 0
                                ? OptionalLong.empty()
                                : OptionalLong.of(lastNs.get());

                        // sampleSink must not throw exceptions.
                        // Telemetry failures must not alter the response stream.
                        sampleSink.accept(new Sample(
                                signal, first, last, duration,
                                all.get(), nonblank.get()));
                    });
        });
    }
}
```

### What This Code Measures and Does Not Measure

- **Measures:** time from `defer` subscription to the first nonblank text chunk, last nonblank chunk, complete/error/cancel termination, and observed `onNext` counts.
- **Does not measure:** exact provider TTFT, token-level throughput, HTTP TTFB, client first-visible, cost, or claim correctness.
- **Stream completion is not required for first/last content milestones:** a stream cancelled after a few chunks still populates both milestones and records a `timeToTerminalNs` classified as *time-to-cancel*, not completion latency.
- **If the stream emits no content:** `OptionalLong.empty()`; never record 0 as if a chunk arrived immediately.
- **If no one subscribes:** neither source nor sample is created because `Flux.defer` is lazy.
- **If upstream is shared/hot:** subscriber count may differ from provider call count. Clarify which branch the probe wraps before interpreting counts.

**Telemetry constraint:** In production, `sampleSink` should be a fast callback that neither throws nor blocks the event loop. If writing to a remote audit store, offload events to a bounded asynchronous channel with explicit backpressure policies; avoid letting an exporter failure fail or hang the stream. The snippet above illustrates lifecycle handling and does not separately catch exceptions thrown inside a metric exporter.

### Connecting to Spring AI

Some Spring AI versions provide `ChatClient` content streaming:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.chat.client.ChatClient;

// Inside a service with ChatClient and recorder:
Flux<String> stream = ConditionalStreamMilestones.instrument(
        () -> chatClient.prompt()
                .user(question)
                .stream()
                .content(),
        System::nanoTime,
        sample -> metricsRecorder.record(sample));

// Return stream to the HTTP/WebFlux layer.
// Do not call block()/collectList() just to compute metrics.
```

Exact APIs and whether usage metadata is streamed depend on Spring AI/provider/version. `ChatClient.stream().content()` provides only the text stream; to get token usage or raw `ChatResponse` events, use the corresponding interface when available rather than inferring from chunk counts.

## 7. Measuring Pre-Subscription RAG/Tool Milestones

Streaming milestones are not limited to the model's `onNext`. For RAG tasks, you often need to know how long it takes until **required data** is ready for the model to answer.

Milestones to instrument in application orchestration:

```text
request.accepted
  retrieval.start
  retrieval.done               status=success, candidates=8
  filter.done                  authorized=6
  rerank.done                  selected=4
  final_context.ready          blocks=4, truncated=1
  evidence.check.done          required_facts_covered=2/3
  model.subscription.start
  model.first_nonblank
  model.last_nonblank
  model.terminal               outcome=completed
```

In this example, `evidence.check.done` carries quantitative data yet **lacks sufficient facts**; `required_evidence.ready` is not emitted. That is the difference between *finishing the check* and *meeting the condition*.

### Designing a Milestone Store

When a request spans multiple tool and model call branches, records must be **properly scoped**:

| Field | Role |
| --- | --- |
| `request_id` | Links the entire user request |
| `call_id` | Distinguishes pre-tool and post-tool model calls |
| `attempt_number` | Distinguishes retries |
| `tool_call_id` or `retrieval_step_id` | Keeps individual tool timings separate |
| `stage` and `milestone` | Event names with a clear contract |
| `clock_domain`, `elapsed_ns`, or `start/end` | Computes latency when valid |
| `outcome`, `reason_code` | Completed/error/cancel/no-evidence |
| `evidence_manifest_ref` | Audits the RAG data injected into the prompt |
| `corpus/prompt/model/pipeline_version` | Regression comparison |

These IDs belong in access-controlled logs/traces/audit stores and **should not be used as time-series metric labels**.

### When Sources Appear Only After a Tool Call

```text
call-1: model picks document search tool
tool-1: searchPolicies -> D01
call-2: model requests fetching appendix
tool-2: fetchAppendix -> D03
call-3: model receives D01 + D03, generates answer
```

If the user needs both `D01` and `D03`, `required_evidence_ready` can only be considered **after D03 has entered the context of call-3**. Do not attribute this source to call-1 or treat the first tool returning one document as proof that the query has sufficient grounding.

### Observations and Parent–Child Traces

Micrometer Observation/Tracing can measure retrieval, tools, and model streaming according to configuration, but `Observation.start()` inside Reactor `defer` does not automatically preserve parent–child span relationships across schedulers. Verify **Reactor Context + Micrometer Context Propagation** compatible with your runtime versions. Never open an `Observation.Scope` on thread A and close it in `doFinally` on thread B.

## 8. Emitting Micrometer Metrics Only When Both Milestones Exist

From the `Sample` in section 6, record the first-content timer **only when `OptionalLong` is present**, and the completion timer **only when terminal is complete**. Errors and cancellations have their own durations, which are not successful completions.

Java example using Micrometer `MeterRegistry`:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.SignalType;

public final class ConditionalStreamMetrics {
    private final MeterRegistry registry;

    public ConditionalStreamMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(ConditionalStreamMilestones.Sample sample) {
        String outcome = switch (sample.terminalSignal()) {
            case ON_COMPLETE -> "completed";
            case ON_ERROR -> "error";
            case CANCEL -> "cancelled";
            default -> "other";
        };

        Counter.builder("app.ai.stream.terminal")
                .tag("outcome", outcome)
                .register(registry)
                .increment();

        Timer.builder("app.ai.stream.time_to_terminal")
                .tag("outcome", outcome)
                .register(registry)
                .record(sample.timeToTerminalNs(),
                        TimeUnit.NANOSECONDS);

        sample.firstContentNs().ifPresent(nanos ->
                Timer.builder("app.ai.stream.first_nonblank")
                        .tag("outcome", outcome)
                        .register(registry)
                        .record(nanos, TimeUnit.NANOSECONDS));

        if (sample.terminalSignal() == SignalType.ON_COMPLETE) {
            Timer.builder("app.ai.stream.completed_duration")
                    .register(registry)
                    .record(sample.timeToTerminalNs(),
                            TimeUnit.NANOSECONDS);
        }
    }
}
```

### Why Not Emit Missing-Milestone Samples as 0?

Because timers describe the **distribution of events that were actually measured**. A stream without first content is a different outcome that should be counted with a counter or status:

```text
stream_terminated_total{outcome="cancelled"} = 120
first_nonblank_samples{outcome="cancelled"} = 30
first_content_missing_total{outcome="cancelled"} = 90
```

If the first timestamp is missing, **do not add a 0 ms observation** into the TTFC histogram. Doing so makes p50/p95 look artificially fast. Also report the `first_content_available` rate to avoid selection bias when computing percentiles only on streams with text.

Metric names in this example are **application-defined**, not default Spring AI names; percentile histograms and SLO bucket configuration depend on your Micrometer registry and monitoring backend.

### Low-Cardinality Labels

Reasonable tags include `outcome`, `stage`, model family, or controlled pipeline version. Avoid attaching questions, `request_id`, `call_id`, `trace_id`, `source_id`, or raw prompts to metrics. Put detailed investigation data in traces or an access-controlled audit store.

## 9. Testing with StepVerifier: Present Milestones, Missing Milestones, and Cancellation

The code below uses JUnit 5, Reactor Test, and a fake clock. It tests **no-data emission**, **conditional emission**, **error**, and **cancel** without calling a provider. `CountDownLatch` prevents reading the `doFinally` callback too early after the test receives the terminal signal.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class ConditionalStreamMilestonesTest {

    @Test
    void recordsFirstOnlyWhenNonblankChunkExists() throws Exception {
        AtomicLong clock = new AtomicLong(1_000_000L);
        AtomicReference<ConditionalStreamMilestones.Sample> value =
                new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);

        var stream = ConditionalStreamMilestones.instrument(
                () -> Flux.just("", "  ", "Hel", "lo")
                        .doOnNext(chunk -> clock.addAndGet(10_000_000L)),
                clock::get,
                sample -> {
                    value.set(sample);
                    done.countDown();
                });

        StepVerifier.create(stream)
                .expectNext("", "  ", "Hel", "lo")
                .verifyComplete();
        assertTrue(done.await(1, TimeUnit.SECONDS));

        var sample = value.get();
        assertEquals(SignalType.ON_COMPLETE,
                sample.terminalSignal());
        assertEquals(30_000_000L,
                sample.firstContentNs().orElseThrow());
        assertEquals(40_000_000L,
                sample.lastContentNs().orElseThrow());
        assertEquals(40_000_000L, sample.timeToTerminalNs());
        assertEquals(4, sample.totalChunks());
        assertEquals(2, sample.nonblankChunks());
    }

    @Test
    void emptyCompletionHasNoFirstOrLastContent() throws Exception {
        AtomicReference<ConditionalStreamMilestones.Sample> value =
                new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);

        var stream = ConditionalStreamMilestones.instrument(
                Flux::empty,
                System::nanoTime,
                sample -> {
                    value.set(sample);
                    done.countDown();
                });

        StepVerifier.create(stream).verifyComplete();
        assertTrue(done.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.ON_COMPLETE,
                value.get().terminalSignal());
        assertTrue(value.get().firstContentNs().isEmpty());
        assertTrue(value.get().lastContentNs().isEmpty());
    }

    @Test
    void errorBeforeContentHasNoTtfc() throws Exception {
        AtomicReference<ConditionalStreamMilestones.Sample> value =
                new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);

        var stream = ConditionalStreamMilestones.instrument(
                () -> Flux.error(new IllegalStateException("provider")),
                System::nanoTime,
                sample -> {
                    value.set(sample);
                    done.countDown();
                });

        StepVerifier.create(stream)
                .expectError(IllegalStateException.class)
                .verify();
        assertTrue(done.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.ON_ERROR,
                value.get().terminalSignal());
        assertTrue(value.get().firstContentNs().isEmpty());
    }

    @Test
    void cancelBeforeContentHasNoTtfc() throws Exception {
        AtomicReference<ConditionalStreamMilestones.Sample> value =
                new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);

        var stream = ConditionalStreamMilestones.instrument(
                Flux::never,
                System::nanoTime,
                sample -> {
                    value.set(sample);
                    done.countDown();
                });

        StepVerifier.create(stream).thenCancel().verify();
        assertTrue(done.await(1, TimeUnit.SECONDS));
        assertEquals(SignalType.CANCEL,
                value.get().terminalSignal());
        assertTrue(value.get().firstContentNs().isEmpty());
    }
}
```

In the test above, the fake clock advances by 10 ms per `onNext` element. The first two chunks are empty/blank, so the first meaningful content occurs at 30 ms and the last content chunk at 40 ms; completion after the final element records 40 ms. This verifies instrumentation logic and **does not simulate real provider latency**.

### Extended Test Suite

| Test | Expectation |
| --- | --- |
| Build `Flux` only, no subscribe | No sample created and source not invoked |
| Subscribe twice to cold publisher | Two independent samples |
| Emit chunks then cancel | First/last exist, outcome CANCEL |
| `timeout` outside probe | Upstream probe may see CANCEL, downstream ON_ERROR |
| `retry(2)` outside probe | Multiple attempt samples, single request outcome |
| `onErrorResume` | Upstream ERROR, downstream may COMPLETE |
| `share()/cache()` | Subscriber count may differ from provider calls |
| Scheduler switch | Valid timestamps, tracing context preserved |
| Telemetry callback throws | Does not break stream once guarded by policy |
| Citation split across chunks | Marks citation only when complete marker arrives |
| Corpus lacks an answer | Does not emit `required_evidence_ready` |

## 10. Retry, Timeout, and Multi-Turn Streaming Alter Milestone Semantics

Suppose:

```java
Flux<String> answer = ConditionalStreamMilestones.instrument(
        () -> sourceFromProvider(),
        System::nanoTime,
        metricsRecorder::record)
        .timeout(java.time.Duration.ofSeconds(8))
        .retry(2);
```

This is an **operator illustration**, not a recommendation to retry every stream. If the first attempt times out and the second succeeds:

- For the first attempt, the probe upstream of `timeout` may see `CANCEL` because timeout **cancels upstream**.
- Downstream of `timeout` sees `ON_ERROR`, triggering `retry` to open a new subscription.
- The probe on the second attempt measures TTFC from when the **second attempt subscribed**, excluding the time already spent in the first attempt.
- Request-level first visible must be measured from when the original request was received, not from the last attempt's TTFC alone.
- If the first attempt already streamed chunks to the UI, retrying the entire stream can cause **duplicated text or inconsistent citations**.

In an agent with multi-turn model/tool calls, `first_content` of an individual call is not `first_visible_answer` for the whole request. Two series may be required:

1. **Model call/attempt milestones** keyed by `call_id` and `attempt_number`.
2. **Request/client milestones** keyed by `request_id` and actual UI events.

Never sum all span durations to infer end-to-end latency when tool/model calls run in parallel; inspect the **critical path** and trace milestones.

## 11. Missing Data and RAG Quality: Evaluating the Right Object

A successful streaming milestone is an operational signal, **not proof that the answer is right**. After model completion, score RAG using proper labels:

| Condition | What Can Be Scored | Inference to Avoid |
| --- | --- | --- |
| Completed, sufficient text | Full-answer correctness, groundedness, completeness, citation support | Completion = factual correctness |
| Completed with no content | Availability, empty response, abstention if contract permits | TTFC = 0; content good because stream succeeded |
| Cancelled after a few sentences | Partial-claim groundedness if complete sentences were retained | Full-answer completeness as if complete |
| Cancelled before first chunk | Reliability, time-to-cancel, missing-first rate | Model failed factual correctness when no answer existed |
| Error after partial content | Error stage, emitted portion, usage state | Provider definitely did not bill |
| Retrieval succeeded but missed fact | Retrieval fact coverage, expected abstention | Context sufficient because at least one document returned |
| Tool error before model | Tool availability and transparency | Infinite model TTFC or retrieval recall = 0 |

When a user asks a multi-part question, the "first supported claim" may appear early, whereas **full-answer completeness** can only be evaluated after all required facts arrive and the stream finishes. Do not use time to the first claim as a stand-in for time to the complete answer.

If the corpus contains an outdated policy version, the model can be grounded in the stale policy yet factually incorrect against the active version. Measure groundedness against the **final context of that exact call**, and correctness against an authoritative source scoped by effective date and permissions.

## 12. Traces and Metrics to Pinpoint the Slow Layer

An illustrative RAG streaming trace:

```text
trace = tr-stream-003
  request.accepted             t=0
    auth                        0..25
    retrieval                  25..145
    rerank                    145..195
    context_assembly          195..225
    evidence_check            225..235   result=2/2 facts covered
    model.subscribe           250
       first_nonblank         430
       first_citation         600
       last_nonblank         1040
       terminal_complete     1090
  client_first_visible         NOT_MEASURED
```

This is an **application-defined** telemetry model, not default span names automatically generated by Spring AI. Tracing helps:

- Separate high `timeToContextReady` (retrieval/rerank/assembly) from high `serviceTTFC` (post-subscription).
- Separate slow model generation from HTTP proxy buffering that delays UI display.
- Determine whether cancellation/errors occurred at the provider attempt or downstream HTTP layer.
- Link each model call to its exact `final_context_manifest_ref`, avoiding attribution of evidence returned by a tool **after** that call.
- Spot a reranker or tool that adds latency without improving coverage or correctness.

**Clock note:** A trace table shares a single timeline only if events come from compatible clocks. `System.nanoTime()` values from two separate processes do not share an origin; combining client and server timings requires synchronized instrumentation or reporting durations separately per side.

### Minimum Dashboard

| Group | Recommended Metrics | Reading Conditions |
| --- | --- | --- |
| First content | p50/p95 TTFC, count of samples with first chunk | Split by outcome; report missing-first rate |
| Completion | p50/p95 subscription completion | Completed only, alongside completion rate |
| Failure | time-to-error/time-to-cancel, timeout/retry counts | Never mix with completed durations |
| Retrieval | p95 retrieval/rerank, Recall@K, fact coverage | Requires matching qrels and corpus version |
| Model | token usage, provider TTFT if available, output length | Never infer usage from chunk count |
| UX | client first-visible, HTTP delivery completion | Requires client/transport instrumentation |
| Quality | groundedness, citation accuracy, completeness | Full-answer metrics on completed streams only |
| Data quality | unjudged, missing usage, invalid milestone pairs | Never hide missing-data cases |

### Safe Storage

Avoid placing raw prompts, RAG documents, personal data, or API keys in metric labels or standard span attributes. Use correlation IDs and `manifest_ref` in traces; store evaluation snapshots in an access-controlled, encrypted audit store with a retention policy. Request/trace IDs are also unsuitable as histogram labels due to high cardinality.

## 13. Regression Experiments Across Milestones and Quality

Suppose a team updates the pipeline to reduce initial response latency. **Hypothetical** metrics on the same benchmark:

| Metric | Baseline A | Version B |
| --- | ---: | ---: |
| First-content availability | 95% | 88% |
| p95 service TTFC (among runs with chunks) | 460 ms | 320 ms |
| p95 completed subscription duration | 2.1 s | 2.5 s |
| Completion rate | 93% | 84% |
| Final-context fact coverage | 0.89 | 0.81 |
| Groundedness on completed | 0.91 | 0.85 |
| Cost per successful answer | 0.014 USD | 0.017 USD |

Version B appears faster when **a first chunk is present**, yet both first-content availability and completion rate dropped; final fact coverage and groundedness are also lower. Do not conclude "B is better" from p95 TTFC alone.

### What Must Be Controlled?

1. **Inputs:** keep the question set, corpus/ACL, effective date, and golden facts constant.
2. **Model/prompt:** when changing one layer, hold the others constant; record `prompt_version`, `model_version`, and sampling settings.
3. **Milestone contract:** keep the first-chunk predicate, measurement point, clock domain, and missing-data policy identical.
4. **Outcomes:** compare completed/error/cancel, retry attempts, and unavailable usage separately.
5. **Output length:** compare output tokens, truncated answers, and completeness; a model generating less text can finish faster while missing points.
6. **Statistics:** report case counts, easy/hard splits, and paired outcomes by `case_id`; inspect paired differences or confidence intervals when sample size allows.
7. **Traces:** inspect requests whose outcome changed or that lost `required_evidence_ready` before tuning the model.

For quality-coupled milestones like `first_supported_claim`, keep the rubric and judge version fixed; do not compare numbers directly if the scoring criteria also changed.

## 14. Checklist for Designing Conditional Measurements

| Question | How to Verify |
| --- | --- |
| Do metrics have a start/end milestone contract? | Document stage and source for every event |
| Are request, subscription, and provider attempt measured? | Correlate `request_id/call_id/attempt` |
| Do conditional milestones emit only when data exists? | Never record 0 for missing |
| Are complete/error/cancel separated? | `doFinally` and outcome tags |
| Does TTFC use the right predicate? | Test empty, whitespace, and partial-text chunks |
| Are clocks synchronized across processes? | Otherwise use per-process relative durations only |
| Does evidence-ready mean sufficient facts? | Separate `final_context_ready` and `required_evidence_ready` |
| Are missing/unavailable counts tracked? | Report first-content availability and missing usage |
| Is there buffering or client delay? | Instrument server and UI separately |
| Do retries count individual attempts? | Per-attempt logs/traces, separate request outcome |
| Are metrics stable and safe? | Low cardinality, no data leaks, non-blocking recorder |
| Is quality evaluated? | Final-context coverage, groundedness, citations, completeness |

## 15. Practice Exercise

A Spring AI streaming system records the following **hypothetical** data:

| Request | Model Subscribe | First Content | Last Content | Terminal | Outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| **A** | 200 ms | 380 ms | 920 ms | 970 ms | completed |
| **B** | 150 ms | None | None | 620 ms | cancelled |
| **C** | 250 ms | 450 ms | 650 ms | 700 ms | error |

All timestamps in the table are relative on the same server clock, measured from `request_accepted = 0`. For A, `final_context_ready = 180 ms` and evidence sufficiency verification finished at 190 ms. For B, retrieval returned no sources; context was still assembled at 130 ms, but the evidence gate marked it `insufficient`. For C, the provider emitted partial output before failing.

**Questions:**

1. Compute `service TTFC` for A, B, and C; which cases have no value?
2. Compute `time-to-terminal` for all three; which one may be called `completion duration`?
3. Compute time from request to context ready and evidence-check completion for A. Do these two milestones prove the answer is correct?
4. If a dashboard records TTFC = 0 ms for B, what false conclusion arises?
5. Should completeness of B and C be scored like a complete answer?
6. If A's client displays the first text at 450 ms, by how much do `client-first-visible` and `service TTFC` differ? Why are they not interchangeable?
7. If a tool must additionally return `D03` to cover all facts for C, when can `required_evidence_ready` be recorded?

### Reference Answers

1. A: `380 - 200 = 180 ms`. B: **N/A** because no chunks were emitted. C: `450 - 250 = 200 ms` even though the stream later errored.
2. A: `970 - 200 = 770 ms`, which is **completion duration**. B: `620 - 150 = 470 ms` is **time-to-cancel**, not successful completion. C: `700 - 250 = 450 ms` is **time-to-error**.
3. A: time to context ready = `180 - 0 = 180 ms`. Evidence check from context ready to verification = `190 - 180 = 10 ms`. These show only that data was prepared and evaluated to have sufficient facts; they do not prove the model generated a correct answer.
4. Recording TTFC = 0 makes B look instantaneous even though the user **received no content**, artificially dragging down the latency distribution.
5. No. B was cancelled before the first chunk, so no full answer exists; C errored after partial streaming, so only complete claims can be scored if a rubric and snapshot exist; full completeness should be **N/A**, not automatically scored 0 as a model failure.
6. Client-first-visible from request = `450 ms`, service TTFC = `180 ms`. They differ by `270 ms` because they measure from **different starting points**; the 270 ms includes pre-subscription stages plus network delivery/rendering and cannot all be blamed on network latency.
7. Only after `D03` actually enters the final context of that model call and a reliable verification step confirms **all required facts are covered**; never record it merely because `D03` appeared in retrieval candidates.

## Takeaways

- **Milestones are conditional:** not every stream has first content, citations, sufficient evidence, or provider usage; compute latency only when real milestones exist in the same clock domain.
- **Missing is not zero:** use `N/A`, `NOT_APPLICABLE`, `UNAVAILABLE`, or `INVALID` explicitly and track missing-data rates.
- **Record at the right scope:** request, model call, provider attempt, Reactor subscription, and client delivery each have distinct timestamps.
- **Instrument Reactor safely:** use `Flux.defer` for per-subscription state, `doOnNext` for first/last content, and `doFinally` for complete/error/cancel.
- **Required data is not the same as fetched data:** emit `required_evidence_ready` only when sufficient evidence is verified in the final context; do not infer it from hit count or similarity score.
- **Evaluate latency together with quality:** pair traces/metrics with evidence provenance, groundedness, citations, completeness, usage, cost, and pipeline version to avoid optimizing speed at the expense of answer quality.
