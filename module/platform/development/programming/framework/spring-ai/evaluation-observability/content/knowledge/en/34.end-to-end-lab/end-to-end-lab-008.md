# Simulating Judge Failures, Exporter Outages, and Streaming Interruptions

## 1. Objective of This Lab

A Spring AI application may still return answers to users while its evaluator fails to grade results, its telemetry exporter fails to ship spans, or its streaming connection drops mid-response. These three failures impact three distinct parts of the system:

- **Judge/evaluator failure:** evaluation results are missing or unreliable.
- **Exporter/Collector outage:** the application may keep serving, yet metrics/traces are delayed or dropped.
- **Streaming interruption:** the user receives only part of an answer or the connection closes before completion.

The lesson **"Simulating Judge Failures, Exporter Outages, and Streaming Interruptions"** belongs to the **End-to-End Lab** chapter of module **SPRING_AI_EVALUATION_OBSERVABILITY**. This module teaches how to evaluate Spring AI application quality with datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; while monitoring metrics, traces, cost, and latency to isolate causes of degradation across prompt, model, and pipeline versions.

After this lab, you will be able to:

1. Stand up a test environment with serving, retrieval, judge, exporter, and result store.
2. Inject controlled faults into the judge model and verify evaluation states.
3. Disrupt the OTLP path to observe queues, retries, drops, and recovery behavior.
4. Interrupt SSE/streaming at different points and verify cancellation/partial result handling.
5. Cross-check metrics, traces, job states, and returned content.
6. Recover the system without producing fake PASS verdicts, duplicate results, or retry storms.

## 2. Scope and Safety Principles

Execute this lab locally or in an isolated staging environment using synthetic data. Never disrupt a production provider, Collector, database, or network to test these scenarios.

Before starting:

- use test API keys or a mock provider;
- never put real prompts, completions, RAG documents, or personal data into fixtures;
- bound tokens, concurrency, run duration, and retries;
- enable fault injection only via a dedicated profile/test configuration;
- verify how to disable faults and restore endpoints;
- record a baseline before injecting faults;
- identify an owner and test window if running on shared staging.

**Golden rule:** enable only one primary fault at a time. After recording results, disable the fault and verify recovery before moving to the next scenario. Enabling multiple faults simultaneously makes it difficult to pinpoint which fault caused which symptom.

## 3. Lab Environment Architecture

Reference model:

```mermaid
flowchart TD
    C["Test client"] --> API["Spring AI API"]
    API --> R["Retriever / VectorStore"]
    R --> G["Generation ChatModel"]
    G --> A["Streaming response"]
    G --> JQ["Evaluation queue"]
    JQ --> E["Evaluator"]
    E --> JM["Judge ChatModel"]
    E --> DB["Evaluation result store"]
    API --> SDK["OTel SDK / Micrometer"]
    E --> SDK
    SDK --> EX["OTLP exporter"]
    EX --> OC["OTel Collector"]
    OC --> BE["Metrics / Trace backend"]
    FI["Fault controller"] -.-> JM
    FI -.-> EX
    FI -.-> API
```

In a small lab, the evaluator can run inside the application for easier observation. In production-like environments, decouple the evaluation worker from the request path. Either way, the three faults must be controlled independently:

| Fault Switch | Component | Expected Impact |
| --- | --- | --- |
| `JUDGE_FAULT` | Judge endpoint/evaluator adapter | Evaluation `ERROR`, `UNKNOWN`, or `RETRY_WAIT` depending on failure |
| `EXPORTER_FAULT` | App-to-Collector or Collector-to-backend path | Export failures, queue growth, or bounded drops |
| `STREAM_FAULT` | Generation stream or client connection | Stream error/cancel, partial response if tokens already emitted |

Avoid building a single global switch that breaks the entire system. A dedicated fault controller lets you test each boundary and recover systematically.

## 4. Components to Prepare

| Component | Role in Lab | What to Observe |
| --- | --- | --- |
| Spring AI application | Runs RAG/generation and streaming | API latency, request status, model observations |
| Generation `ChatModel` | Generates answers | Token usage, latency, timeouts, stream completion |
| Judge `ChatModel` | Grades relevance/fact checking | Judge latency, provider errors, verdict status |
| Evaluator worker/queue | Processes evaluations | Queue depth, retries, rejected/expired jobs |
| Result store | Persists evaluation results | Commit/readback, duplicate prevention |
| Micrometer/OTel SDK | Produces metrics and spans | Queues, sampling, dropped spans |
| OTLP exporter | Ships telemetry | Export attempts, failures, duration |
| OTel Collector | Receives and forwards telemetry | Receiver accepted/refused, exporter sent/failed |
| Backend | Stores traces/metrics | Canary freshness and queryability |
| Test client | Sends requests and interrupts streams | First token, received tokens, disconnect time |

Use a small, fixed dataset for before/after comparison—for example, 10 RAG questions with synthetic context covering accurate answers, insufficient evidence, irrelevant answers, and invalid citations.

## 5. Preparing Baseline and Correlation IDs

Before fault injection, send a normal batch of requests and record:

- request ID/correlation ID;
- trace ID;
- application version;
- prompt, retrieval, evaluator, rubric, and judge profile versions;
- generation latency and time-to-first-token;
- stream completion status;
- evaluation job ID and result status;
- judge latency and token usage if returned by the provider;
- exporter success/failure and collector queue;
- result-store commit/readback.

Never put request ID or trace ID into Prometheus labels because cardinality grows per request. Keep them in traces, structured logs, or the result store.

A baseline table:

| Metric | Baseline to Record |
| --- | --- |
| Serving success ratio | Proportion of completed requests |
| API p95/p99 | End-to-end request latency |
| Time to first token | Time until first token arrives |
| Stream completion ratio | Proportion of streams with a terminal event |
| Judge success ratio | Proportion of completed evaluations |
| Evaluation queue age | Age of oldest waiting job |
| Result write success | Proportion of result commits succeeding |
| Export failure/drop | Export failures and dropped telemetry |
| Trace freshness | Time from span creation until queryable |

The baseline is a reference benchmark, not an automatic SLO. Pick a measurement window long enough not to be skewed by a single request.

## 6. Creating a Lab-Only Fault Controller

Create an abstraction to toggle faults in a test profile. Example:

```java
public enum FaultMode {
    NONE,
    TIMEOUT,
    RATE_LIMIT,
    SERVER_ERROR,
    MALFORMED_RESPONSE
}
```

A test-only controller can hold state:

```java
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("fault-lab")
public class FaultSwitch {

    private final AtomicReference<FaultMode> mode =
            new AtomicReference<>(FaultMode.NONE);

    public FaultMode current() {
        return mode.get();
    }

    public void enable(FaultMode next) {
        mode.set(next);
    }

    public void reset() {
        mode.set(FaultMode.NONE);
    }
}
```

Expose switch control endpoints only in test environments and lock them behind authentication or bind exclusively to localhost. Never package a fault controller endpoint into a production artifact without proper safeguards.

In automated tests, inject faults via a mock HTTP server such as WireMock or a fake adapter. If calling a real provider, place the fault controller in a test proxy to simulate timeouts/429/5xx without altering production code paths.

## 7. Scenario A: Judge Model Returns HTTP 429

**Objective:** verify the evaluator responds properly when the judge provider rate-limits calls.

Procedure:

1. Run baseline with `JUDGE_FAULT=NONE`.
2. Create a new evaluation job and confirm the verdict is persisted.
3. Enable `RATE_LIMIT` fault on the judge endpoint.
4. Submit a small batch of evaluation jobs.
5. Record HTTP status, provider request ID, retry count, and wait duration.
6. Check job states while retry budget remains and once exhausted.
7. Disable the fault and wait for valid retries.
8. Verify jobs complete or stay in the error state per policy.

Expected outcomes:

- Already-completed serving requests are not marked failed just because post-hoc evaluation hit 429.
- Evaluations are never marked `PASS` without a valid verdict from the judge.
- Retries are bounded, use backoff, and honor `Retry-After` if supplied by the provider.
- Jobs retain their config snapshot, rubric version, and judge profile.
- Once retry budget is exhausted, jobs transition to `FAILED`/`NEEDS_REVIEW` per policy; no infinite retries.

Not all 429 responses are alike. Some providers signal long-term quota exhaustion while others signal brief rate limits. Classify by response code/body and provider documentation; do not blindly retry every worker at the exact same cadence.

## 8. Scenario B: Judge Model Timeout

**Objective:** simulate the judge failing to respond within the allowed budget.

Procedure:

1. Enable `TIMEOUT` fault on the mock judge or test proxy.
2. Configure a small, known evaluator timeout, e.g., 2 seconds in the lab profile.
3. Submit evaluation requests.
4. Observe worker concurrency, queue depth, and judge in-flight count.
5. Wait for timeout and inspect job state/attempt history.
6. Disable the fault.
7. Allow retry if the job still has deadline and retry budget.
8. Verify the result store contains no verdict fabricated from a timeout.

Expected outcomes:

- Timeouts terminate within the configured time budget.
- Semaphore/worker permits are released even on failure.
- Jobs transition to `RETRY_WAIT` or `FAILED`/`UNKNOWN` per policy.
- No default verdict is stored in place of a judge response.
- The serving path does not block waiting for the judge when evaluation runs post-hoc.

If workers use future/reactive cancellation, verify whether timeouts actually cancel the upstream HTTP request to the provider or merely stop waiting client-side. If upstream keeps processing, costs may still accrue despite the client timeout.

## 9. Scenario C: Judge Returns Malformed Response

**Objective:** verify parsers/structured output do not coerce a schema-violating response into a valid verdict.

Simulated response example:

```json
{
  "score": "very good",
  "passed": "yes",
  "reason": null
}
```

If the contract requires a numeric `score` in `0..1`, a boolean `passed`, and a schema-compliant `reason`, this response must be rejected or routed to `NEEDS_REVIEW`.

Steps:

1. Enable `MALFORMED_RESPONSE` fault.
2. Submit an evaluation job.
3. Inspect parser/schema validation errors.
4. Confirm no bogus aggregate score is recorded.
5. Inspect the error code and redacted raw response reference if storage is permitted.
6. Disable the fault and re-run via a new job or policy-approved retry.

Expected outcomes:

- The parser does not coerce `"yes"` into `true` when the schema forbids it.
- Invalid responses are never treated as `PASS`.
- `JUDGE_PROVIDER_ERROR` is distinguishable from `JUDGE_OUTPUT_INVALID`.
- Retrying malformed output happens only per policy; if a prompt/schema bug is systematic, repeated retries only burn budget.

## 10. Judge Failure Matrix and Evaluation States

| Fault | Retryable? | Suggested Status | Must Never Do |
| --- | --- | --- | --- |
| Transient HTTP 429 | Yes, bounded | `RETRY_WAIT` | Unlimited synchronized retries |
| HTTP 5xx | Yes, bounded | `RETRY_WAIT` | Ignore retry budget |
| Connect/read timeout | Yes, bounded | `RETRY_WAIT`/`UNKNOWN` | Assume provider never processed request |
| HTTP 401/403 | Usually no | `FAILED`/`CONFIG_ERROR` | Continuously retry bad credentials |
| Malformed JSON/schema | Per policy, usually capped | `FAILED`/`NEEDS_REVIEW` | Coerce types and mark `PASS` |
| Judge content refusal | Per domain policy | `INSUFFICIENT_EVIDENCE`/`REVIEW` | Treat refusal as score 0 or default `PASS` |
| Result store failure | Retry persistence | `PERSISTENCE_RETRY` | Re-call judge if response was checkpointed |

Distinguish job status from verdict. A `FAILED` job is an operational state; a `FAIL` verdict is a content evaluation outcome. These two concepts must never share a single field.

## 11. Scenario D: Breaking the Exporter Path from App to Collector

**Objective:** verify the application does not hang when the OTLP Collector is unavailable.

In local/staging environments, you can:

- stop the Collector;
- block app-to-OTLP endpoint traffic with a test proxy;
- configure a wrong endpoint in the lab profile;
- configure the proxy to return connection resets or timeouts.

Never modify production endpoints or block ports on shared machines.

Steps:

1. Record baseline exporter success, queue utilization, and trace freshness.
2. Enable `EXPORTER_FAULT` or stop the test Collector.
3. Send RAG/streaming requests and enqueue evaluation jobs.
4. Observe API latency, queue depth, dropped spans, and exporter failures.
5. Maintain the outage for a brief bounded window.
6. Confirm business requests still complete as designed.
7. Restore the Collector.
8. Monitor queue drain, export retries, and backend trace freshness.

Expected outcomes:

- Export timeouts never block request threads.
- SDK queues have bounded capacity.
- When queues fill, drops follow configured policy and drop counters increment if exposed by the SDK.
- No unbounded heap growth occurs.
- When the Collector recovers, the exporter resumes without triggering a retry storm.
- New canary traces appear in the backend within the freshness window.

## 12. Distinguishing Collector Process Health from Exporter Data-Path Health

A Collector health endpoint returning OK only proves the health extension/process responds. It does not prove the backend is receiving spans.

Observe three layers:

| Layer | Signal | Interpretation |
| --- | --- | --- |
| Application SDK/exporter | Export attempts, failures, queue/drops | Can the app ship telemetry? |
| Collector | Receiver accepted/refused, exporter sent/failed | Is the Collector receiving and forwarding? |
| Backend | Canary trace/metric visible, ingest freshness | Is data queryable? |

If app exports succeed yet the backend lacks traces, inspect the Collector receiver, pipeline, exporter, and indexing. If Collector health is green yet `exporter failed` climbs, it is a data-path failure rather than a process failure.

## 13. Scenario E: Breaking the Collector-to-Backend Path

**Objective:** distinguish app-to-Collector failures from Collector-to-backend failures.

Steps:

1. Ensure the app can still send to the Collector.
2. Block or stop the test backend while keeping the Collector process running.
3. Send requests to generate spans.
4. Observe receiver accepted, exporter failed, and Collector sending queue.
5. Inspect memory limiter, retry budget, and queue capacity.
6. Restore the backend.
7. Monitor backlog drain and export rate.
8. Query canary traces.

Expected outcomes:

- The Collector keeps accepting telemetry while the receiver is healthy and capacity remains.
- The exporter queue grows without exceeding configured limits.
- Retries remain time-bounded.
- If the queue fills, drops appear in self-telemetry/logs depending on version.
- The backend is not overwhelmed by an uncapped backlog burst upon recovery.

If the collector queue is persistent, check disk quota and replay behavior. If the queue is in-memory only, restarting the Collector during an outage loses the backlog; document this as a limitation of the lab configuration.

## 14. Scenario F: Streaming Interrupted Before the First Token

**Objective:** test timeouts before the response stream starts delivering tokens.

Steps:

1. Send a streaming request to the API.
2. Make the generation provider slow or time out before the first token.
3. Observe time-to-first-token and upstream timeout.
4. Check HTTP status if the response has not yet been committed.
5. Check the error event/response body against the API contract.
6. Restore the provider and re-run.

Expected outcomes:

- Timeouts trigger within the configured limit.
- No fake terminal events such as `completed` are emitted.
- The client receives an error response with a correlation ID if supported by the header/body contract.
- The server releases resources and does not leave stream subscriptions dangling.

Once the server has flushed response headers, it can no longer change the HTTP status code like an unstarted response. Therefore, streaming APIs must define how errors are signaled mid-stream or by closing the connection.

## 15. Scenario G: Interrupting Streaming After Receiving Partial Answer

**Objective:** simulate a client disconnect or mid-stream provider disconnect.

There are two variants:

- **Client disconnect:** the client closes the connection after receiving several tokens.
- **Upstream disconnect:** the provider stream resets or emits an error after delivering partial content.

Execution:

1. Send a fixed question over SSE.
2. Wait for 3 to 5 tokens or events.
3. Drop the client connection or trigger upstream disconnect.
4. Record received token count and disconnect timestamp.
5. Observe server cancellation and provider stream termination.
6. Check that response state is marked partial/interrupted.
7. Verify the partial answer is never stored as a completed answer.
8. Send a fresh request to verify the instance continues serving normally.

Expected outcomes:

- Client disconnects produce cancellation, not misclassified provider 5xx errors.
- Upstream disconnects emit a stream error if the client is still connected.
- Once the connection closes, the server stops sending and disposes the subscription.
- Partial output is clearly marked.
- Do not automatically resume from the last token without an explicit resume protocol and sequence semantics.
- Evaluation does not grade partial answers as full answers unless specifically testing partial handling.

## 16. SSE Endpoint Example with Spring WebFlux

An endpoint can adapt a `ChatClient` stream into Server-Sent Events. Conceptual example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class StreamingController {

    private final ChatClient chatClient;

    public StreamingController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @GetMapping(
        value = "/api/chat/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<ServerSentEvent<String>> stream(
            @RequestParam String question) {

        return chatClient.prompt()
                .user(question)
                .stream()
                .content()
                .map(token -> ServerSentEvent.<String>builder()
                        .event("token")
                        .data(token)
                        .build())
                .concatWithValues(
                        ServerSentEvent.<String>builder()
                                .event("done")
                                .data("completed")
                                .build())
                .onErrorResume(error ->
                        Flux.just(
                                ServerSentEvent.<String>builder()
                                        .event("error")
                                        .data("STREAM_INTERRUPTED")
                                        .build()));
    }
}
```

This is a minimal example. The `ChatClient` stream API and return types must match your project's Spring AI/Spring WebFlux version. In production, add request IDs, timeouts, authorization, validation, token limits, and internal error-code handling.

Important notes:

- `onErrorResume` only runs while the stream still has a subscriber and downstream can still receive events.
- If the client already disconnected, no error event can be delivered to the client; the server can only record cancellation and release resources.
- Never emit a `done` event when a stream is cancelled.
- If an error occurs after emitting partial content, mark it partial/interrupted rather than emitting a complete answer.
- Never automatically retry the entire generation after tokens have already been sent if the client could receive duplicate text. Resumption requires a dedicated protocol with sequence IDs and deduplication.

## 17. Recording Cancellation and Distinguishing It from Errors

In Reactor, `doFinally` observes completion, error, or cancellation signals. Illustrative example:

```java
import reactor.core.publisher.SignalType;

return source
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                // Increment stream cancellation metric.
            }
            else if (signal == SignalType.ON_ERROR) {
                // Record upstream stream failure.
            }
            else if (signal == SignalType.ON_COMPLETE) {
                // Record normal completion.
            }
        });
```

Never increment provider failure metrics when the signal is `CANCEL` due to client departure. Distinguish:

- `stream_completed`;
- `stream_cancelled_by_client`;
- `stream_failed_upstream`;
- `stream_timed_out`;
- `stream_interrupted_after_first_token`;
- `stream_failed_before_first_token`.

These metrics are illustrative application conventions. Use low-cardinality labels such as `outcome` and `operation`; never attach questions, request IDs, or token content as labels.

## 18. Handling Partial Answers and Evaluation Status

An interrupted stream may have delivered partial content. The system must separate transport status from business status:

| Scenario | Stream Status | Answer Status | Evaluation |
| --- | --- | --- | --- |
| Received `done` event | `COMPLETED` | `COMPLETE` | Eligible to enqueue |
| Client cancelled after a few tokens | `CANCELLED` | `PARTIAL` | Do not grade as a complete answer |
| Provider reset mid-stream | `INTERRUPTED` | `PARTIAL`/`FAILED` | `UNKNOWN` or skipped per policy |
| Timeout before first token | `TIMED_OUT` | `EMPTY` | Do not enqueue answer |
| Parser/output validation failure | `FAILED` | `INVALID` | `ERROR`/`NEEDS_REVIEW` |

If partial outputs must be stored for debugging, apply redaction, access controls, and retention. Never write raw partial content to default logs.

## 19. Testing Streaming with curl and Simulated Clients

You can use `curl` to observe SSE:

```bash
curl -N --no-buffer \
  "http://localhost:8080/api/chat/stream?question=Explain%20RAG"
```

Interrupt the connection with Ctrl+C after a few events. Inspect server logs and cancellation metrics. In automated tests, use `WebTestClient` or an HTTP client that cancels the subscription after receiving a fixed number of events.

Required assertions:

- `token` events appear before `done` in normal runs;
- `done` appears only when the stream completes;
- client cancellation produces no fake `done`;
- upstream errors deliver an `error` event if the connection remains open;
- partial answers are never saved with status `COMPLETE`;
- subsequent requests after disconnect continue working normally.

Also test slow-reading clients to catch buffer bloat or broken backpressure.

## 20. Metrics and Traces for the Three Fault Groups

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `app.ai.judge.calls` | Judge call count |
| `app.ai.judge.failures` | Judge provider/parser failures |
| `app.ai.judge.retries` | Judge retry count |
| `app.ai.evaluation.jobs.unknown` | Jobs without a deterministic verdict |
| `app.ai.evaluation.queue.age` | Age of queued evaluation jobs |
| `app.ai.export.failures` | Failed telemetry export attempts |
| `app.ai.export.dropped` | Dropped telemetry items |
| `app.ai.stream.first_token` | Time-to-first-token |
| `app.ai.stream.duration` | Stream duration |
| `app.ai.stream.tokens` | Emitted token/event count |
| `app.ai.stream.cancelled` | Client-cancelled streams |
| `app.ai.stream.interrupted` | Upstream stream interruptions |
| `app.ai.stream.completed` | Completed streams |
| `app.ai.result.write_failures` | Result store write failures |

These metric names are application-defined; not all exist out of the box in Spring AI. Specify type, unit, labels, and aggregation clearly. Never use job ID or trace ID as metric tags.

Traces should capture spans/operations for:

- HTTP request;
- retrieval/embedding;
- `ChatModel` generation;
- stream lifecycle;
- evaluation enqueue;
- judge model call;
- result persistence;
- telemetry export/collector path if instrumented.

When evaluators run asynchronously, create a dedicated trace linked to the original request via correlation ID/span link. Never assume an evaluation span is always a child of an already-closed HTTP span.

## 21. Combined Scenario: Three Faults Sequentially

After testing each fault individually, run the combined drill:

1. Run 20 normal RAG requests and record the baseline.
2. Enable judge 429 for new evaluation jobs.
3. Verify serving still answers while evaluation queue/retries grow per policy.
4. Disable the judge fault and confirm jobs retry or settle in expected states.
5. Trigger a brief exporter outage.
6. Send RAG requests and create evaluation jobs.
7. Confirm exporter queues/drops stay bounded and the API does not block.
8. Restore the Collector and check canary trace freshness.
9. Send a streaming request.
10. Disconnect the client after a few tokens.
11. Confirm cancellation and partial answer status.
12. Send a fresh request to confirm the API serves normally.
13. Reconcile request count, evaluation job count, result count, and trace count.
14. Account for differences caused by sampling, cancellation, drops, or unfinished jobs.
15. Disable all fault switches and confirm baseline recovery.

Never trigger all three faults simultaneously on the first run. Run the combined sequence only after understanding each fault independently and identifying expected signals.

## 22. Expected Outcomes Table

| Scenario | Serving | Evaluation | Telemetry | Streaming |
| --- | --- | --- | --- | --- |
| Judge 429 | Normal when judge is post-hoc | `RETRY_WAIT`/`FAILED` per budget | May record judge error | Unaffected |
| Judge timeout | Does not wait on judge | Timeout/`UNKNOWN`, permit released | Judge failure span/metric if export works | Unaffected |
| Judge malformed output | Normal | `INVALID`/`NEEDS_REVIEW` | Categorized parser error | Unaffected |
| App-to-Collector outage | Operates per design | Runs if independent of exporter | Queue/drops/failures rise | Streams if generation healthy |
| Collector-to-backend outage | Operates | Runs | Collector exporter queue/failures rise | Streams |
| Stream timeout before first token | Controlled request error | No answer evaluation created | Records timeout | No fake tokens or `done` |
| Client cancel mid-stream | Other requests unaffected | Partial not graded as complete | Records cancellation | Ends due to cancel |
| Upstream reset mid-stream | Other requests unaffected | `PARTIAL`/`UNKNOWN` | Records interruption | Error event if connection open |

If observed behavior differs from the table, record actual behavior, versions, and evidence. Do not alter expected results merely to pass the lab; analyze the real SDK/provider contract.

## 23. Overall Pass Criteria

<badge color="success">PASS when all mandatory conditions are met</badge>

- Judge errors are never converted into `PASS`.
- 429/5xx/timeouts retry strictly within the configured budget.
- Malformed outputs are validated and categorized distinctly.
- Post-hoc evaluation never breaks serving requests.
- Exporter outages never block request threads.
- SDK/Collector queues are bounded and drops/failures are observable.
- Collector recovery does not cause a retry storm.
- Streaming `done` events appear only upon normal completion.
- Client cancellations are distinguished from upstream failures.
- Partial answers are never stored as complete answers.
- Evaluation jobs/results enforce idempotency and provenance.
- After faults are cleared, serving, judge, exporter, and streaming all return to baseline.
- No fault switches remain active and no backlogs remain unhandled.

## 24. Restoring the Environment After the Lab

Proceed in order:

1. Reset `JUDGE_FAULT` to `NONE`.
2. Reset `EXPORTER_FAULT` and restore the OTLP endpoint.
3. Reset `STREAM_FAULT` and restore the mock generation provider.
4. Confirm all workers/consumers are active.
5. Inspect `RETRY_WAIT`, `NEEDS_REVIEW`, and DLQ jobs.
6. Reconcile jobs against the result store to avoid duplicate judge calls.
7. Confirm Collector queues have drained or document any dropped telemetry.
8. Query fresh canary metrics/traces.
9. Clean up test data per lab retention policy.
10. Disable the test-only fault profile/controller.
11. Record outcomes, versions, timestamps, and test limitations.
12. Confirm no fault-injection endpoints remain exposed.

Do not delete result records before saving the summary needed for the exercise. If using a persistent volume or shared database, clean only the lab namespace/schema.

## 25. Lab Result Report Template

```yaml
labRun:
  id: e2e-fault-lab-001
  environment: local
  applicationVersion: "2.8.1"
  generationProfile: "generation-test"
  judgeProfile: "judge-test"
  rubricVersion: "rag-rubric-v4"
  datasetVersion: "rag-golden-v1"

scenarios:
  judgeRateLimit:
    injected: true
    observedStatus: RETRY_WAIT
    retryBounded: true
    falsePass: false
  exporterOutage:
    injected: true
    servingUnaffected: true
    queueBounded: true
    dropObserved: true
    recovered: true
  streamDisconnect:
    injected: true
    partialMarked: true
    cancellationObserved: true
    falseDoneEvent: false

reconciliation:
  evaluationJobsCreated: 20
  completed: 18
  failedOrUnknown: 2
  duplicateResults: 0
  unresolvedJobs: 0

cleanup:
  faultSwitchesReset: true
  testDataHandled: true
  collectorRestored: true
  verifiedAt: "2026-11-27T12:00:00Z"
```

Values are illustrative, not live execution results. When running the lab, fill in actual measurements and attach relevant evidence/query references. If any check has not been verified, write `UNKNOWN` rather than `true`.

## 26. Extended Exercises

1. **Judge 429:** simulate varying `Retry-After` headers and compare retry behavior.
2. **Judge timeout:** prove whether cancellation propagates to the HTTP client or only stops waiting in the worker.
3. **Malformed response:** test the parser with missing fields, wrong types, out-of-range scores, and truncated JSON.
4. **Result persistence:** make the database unavailable after receiving a judge response; recover without re-calling the model if a checkpoint was saved.
5. **Exporter outage:** fill the queue in a controlled way and measure dropped spans.
6. **Collector outage:** distinguish receiver accepted from exporter sent/failed.
7. **Recovery:** restore the backend under a large backlog and cap the drain rate.
8. **Streaming:** interrupt before the first token, mid-stream, and right before `done`.
9. **Client cancellation:** verify whether the worker/model subscription terminates or keeps running in the background.
10. **Partial evaluation:** define policy for interrupted answer streams that already delivered partial content.
11. **Correlation:** link request traces to asynchronous evaluation jobs.
12. **Dashboard:** build panels separating judge failures, exporter failures, and stream cancellations.
13. **Cost:** estimate judge retry costs when timeouts leave unclear whether the provider processed the request.
14. **Security:** verify the fault controller does not exist or is unreachable in the production profile.
15. **Incident drill:** write a handover record when the judge has recovered yet the exporter backlog is still draining.

## References

- [Spring AI 2.1.0 – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI 2.1.0 – Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient` API and streaming.
- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model observations, metrics, and traces.
- [Spring Framework – WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): reactive web stack and streaming responses.
- [Spring Framework – Reactive Streams](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-synchronous.html): `WebClient`/reactive client behavior and cancellation.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, memory limiter, and exporter failures.
- [OpenTelemetry Java – Configuration](https://opentelemetry.io/docs/languages/java/configuration/): SDK exporter and `BatchSpanProcessor` configuration.
- [Prometheus – Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): configuring alerts on operational signals.

> **Implementation Note:** Fault switches, `app.ai.*` metrics, job statuses, and the YAML lab report in this lesson are application design examples. Exact property names, streaming APIs, and exporter configurations depend on your Spring AI, Spring Boot, WebFlux, OpenTelemetry SDK/Collector, and provider versions. Confirm the API/contract for your project version and run in an isolated local/staging environment. This article is a lab guide, not real fault-injection results on a live system.
