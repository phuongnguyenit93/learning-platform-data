# Observing Batch Evaluation Pipelines

An evaluation run can comprise thousands of cases, split into multiple batches and processed in parallel by many workers. Each case may invoke a retriever, model, tool, and judge; some cases succeed immediately, while others retry, time out, or complete only partially. Observing only an individual HTTP request or trace makes it difficult for operations teams to answer critical questions: how far has the run progressed, which batch is stalled, which case consumes the most tokens, is the judge slower than the candidate model, and do the quality results represent the whole dataset?

This lesson belongs to the **Custom Observability** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. The module focuses on evaluating Spring AI application quality with datasets, relevance, fact checking, and RAG/tool-calling tests; while measuring metrics, traces, cost, and latency to pinpoint causes of degradation across prompt, model, and pipeline versions. For batch pipelines, observability must connect operational state with evaluation results and per-run provenance.

After this lesson, you will be able to:

- Model telemetry across run, batch, case, and attempt levels.
- Define lifecycles and states for batch evaluation.
- Instrument metrics for progress, throughput, queues, latency, errors, tokens, and cost.
- Design trace hierarchies and context propagation across asynchronous workers.
- Observe partial failures, retries, cancellation, checkpoints, and resumption.
- Analyze quality scores by slice, model, prompt, and rubric.
- Build actionable dashboards, alerts, and run summaries.
- Bound cardinality and protect prompts, answers, evidence, and tool arguments.

## 1. Why Does Batch Evaluation Need Dedicated Observability?

Synchronous evaluation for a single request usually has a short lifecycle. Batch evaluation has a much longer lifecycle:

1. Receive a request to run a dataset.
2. Resolve the candidate, baseline, rubric, and dataset snapshot.
3. Split cases into batches.
4. Enqueue the batches.
5. Workers claim batches and execute each case.
6. Each case invokes retrieval/model/tool/judge steps.
7. Retry or mark failures per policy.
8. Persist per-case results and aggregate metrics.
9. Finalize the run, or stop partially due to cancellation, budget, or deadline.

A run can last minutes or hours. During that window, some workers may crash, queues may back up, providers may throttle, and results may be only partially persisted. Therefore, a “run started” log and a “run finished” log are not enough to operate the system.

### 1.1. Operational Questions to Answer

| Category | Question |
|---|---|
| Progress | How many cases were selected, executed, remaining, or skipped? |
| Queue | How long are batches waiting? Do workers have enough capacity? |
| Throughput | How many cases/minute and model calls/minute are running? |
| Latency | Is time spent in the queue, retrieval, model, judge, or persistence? |
| Reliability | Where are timeouts, 429s, invalid outputs, and retries concentrated? |
| Cost | How much do candidate models, judges, embeddings, and retries spend? |
| Quality | In which slice/model/prompt did scores drop? |
| Completeness | Do aggregate results have enough coverage to draw conclusions? |
| Recovery | Can a run resume safely after a worker crash? |
| Privacy | Does telemetry accidentally contain raw prompts, answers, or secrets? |

### 1.2. Separating Pipeline Operations from Answer Quality

An evaluation case can have two independent outcomes:

- **Execution outcome:** did the worker execute the operation and obtain valid output?
- **Quality verdict:** did the output satisfy the rubric?

For example, the judge completes normally yet scores the answer FAIL: execution succeeded, quality failed. If the judge times out: execution failed, and there is no valid verdict. Never merge both into a single error counter.

### 1.3. A Finished Run Does Not Mean Every Case Succeeded

A run can terminate with:

- All cases PASS.
- Some quality FAIL verdicts, yet all cases were scored.
- Some execution ERROR/TIMEOUT outcomes.
- Some SKIPPED/NOT_RUN_BUDGET cases.
- Run CANCELLED or ABORTED.

Run status must reflect aggregate operational state and coverage. Do not use `COMPLETED` to imply that quality passed or that every case succeeded.

## 2. Telemetry Data Model: Run → Batch → Case → Attempt

Before creating metrics or spans, establish a stable identity model. Every piece of telemetry must trace back to the exact run and candidate configuration.

### 2.1. Four Levels

| Entity | Scope | Example |
|---|---|---|
| `Run` | One evaluation execution for a candidate/dataset/rubric | `run-2026-11-27-a91f` |
| `Batch` | A group of cases processed by a worker | `batch-0042` |
| `Case` | One sample in the dataset | `case-rag-017` |
| `Attempt` | One execution of a case or external operation | `attempt-2` |

A case can have multiple attempts due to retries. An attempt can contain multiple operation spans: retrieval, model generation, tool execution, and judge. Distinguish a retry of the entire case from an HTTP request retry inside the case.

### 2.2. Hierarchy

```text
Evaluation Run
  |
  +-- Batch 001
  |     +-- Case 001
  |     |     +-- Attempt 1
  |     |     |     +-- Retrieval
  |     |     |     +-- Model generation
  |     |     |     +-- Judge
  |     |     +-- Attempt 2 (retry)
  |     |
  |     +-- Case 002
  |
  +-- Batch 002
        +-- Case 003
              +-- Attempt 1
                    +-- Retrieval
                    +-- Tool execution
                    +-- Model generation
                    +-- Judge
```

### 2.3. Run Manifest

A run manifest should record the versions needed for reproducibility:

```yaml
run:
  run_id: "run-2026-11-27-a91f"
  trigger: "nightly"
  started_at: "2026-11-27T20:00:00Z"
  dataset_id: "policy-assistant-regression"
  dataset_version: "v18"
  rubric_version: "groundedness-v6"
  evaluator_version: "judge-adapter-v4"

candidate:
  prompt_version: "answer-v21"
  model_provider: "provider-a"
  model_id: "model-revision-2026-11"
  pipeline_version: "rag-tool-pipeline-v12"
  embedding_version: "embed-v5"
  index_snapshot: "policy-index-2026-11-26"

execution:
  selected_cases: 1200
  batch_size: 40
  max_concurrency: 8
  max_cost_usd: 25.00
  deadline_seconds: 7200
```

Never put API keys, raw prompts, raw answers, or customer identifiers in the manifest. Store those in an access-controlled artifact store if they truly need to be saved.

### 2.4. Candidate Fingerprint

Compute a fingerprint from the configurations that affect output:

\[
F = hash(prompt, model, parameters, retriever, index, tools, rubric, evaluator)
\]

Store the fingerprint in run metadata and result records. Do not use the fingerprint as a metric label if it changes on every commit; store it in the result store or trace attributes per policy.

### 2.5. Identifiers Are Not Metric Dimensions

`run_id`, `batch_id`, `case_id`, and `attempt_id` are needed to look up artifacts, but should not become metric labels. Their cardinality can approach the number of records and rapidly overload the metrics backend.

## 3. Defining Run Lifecycles and States

Run statuses must have unambiguous semantics. A state machine keeps the UI, scheduler, workers, and aggregator aligned.

### 3.1. Run Lifecycle

```text
CREATED
   |
   v
VALIDATING
   |
   v
QUEUED
   |
   v
RUNNING
   | \
   |  +----> CANCELLING ----> CANCELLED
   |
   +----> FINALIZING
              |
              +----> COMPLETED
              +----> COMPLETED_WITH_ERRORS
              +----> FAILED
              +----> ABORTED
```

Meanings:

| State | Meaning |
|---|---|
| `CREATED` | Run record has been created |
| `VALIDATING` | Validating dataset, config, budget, and dependencies |
| `QUEUED` | Ready, waiting for worker capacity |
| `RUNNING` | Batches are actively being processed |
| `CANCELLING` | Cancel requested, stopping active work |
| `FINALIZING` | Aggregating, persisting summary, and closing artifacts |
| `COMPLETED` | Completed per contract with no execution errors requiring separate classification |
| `COMPLETED_WITH_ERRORS` | Finished, but some cases had execution errors/timeouts |
| `FAILED` | Run could not finish due to a run-level failure |
| `CANCELLED` | Stopped by user or policy request |
| `ABORTED` | Unplanned system stop, e.g., deadline, budget, or fatal infrastructure failure |

A quality FAIL verdict does not turn the run into FAILED. A run can be COMPLETED even when some answers fail the rubric.

### 3.2. Case Lifecycle

```text
PENDING -> CLAIMED -> RUNNING -> EVALUATING -> PERSISTING -> FINISHED
                  |       |             |
                  |       +-> RETRY_WAIT |
                  |                     +-> ERROR
                  +-> LEASE_EXPIRED

PENDING -> SKIPPED
RUNNING -> CANCELLED
RETRY_WAIT -> RUNNING
```

Case statuses should include `PENDING`, `CLAIMED`, `RUNNING`, `RETRY_WAIT`, `FINISHED`, `QUALITY_FAIL`, `ERROR`, `TIMEOUT`, `INVALID`, `SKIPPED`, `CANCELLED`, and `NOT_RUN_BUDGET`. If using `FINISHED` for execution completion, store the verdict separately to avoid ambiguity.

### 3.3. Attempt Status

An attempt can end as `SUCCEEDED`, `FAILED`, `TIMED_OUT`, `CANCELLED`, or `UNKNOWN`. Store the attempt number and a standardized reason code. Do not record only the final attempt, because earlier attempts may have spent tokens/cost or exposed reliability issues.

### 3.4. State Transitions Must Be Idempotent

Workers may emit events multiple times due to message redelivery or retries. State updates must include:

- Version/sequence number or compare-and-set.
- Event idempotency key.
- Valid transition checks.
- Meaningful source timestamp.
- Actor/source initiating the transition.

Never allow a stale `FINISHED` event to overwrite a newer `CANCELLED` state.

## 4. Event Model for Batch Pipelines

Metrics show trends; events explain why state changed. The event model must be consistent across scheduler, workers, evaluators, and aggregator.

### 4.1. Core Events

| Event | When emitted | Recommended attributes |
|---|---|---|
| `evaluation.run.created` | Run created | trigger, dataset version, candidate fingerprint |
| `evaluation.run.started` | Dispatch begins | selected cases, batch count |
| `evaluation.batch.queued` | Batch enqueued | batch size, queue name |
| `evaluation.batch.claimed` | Worker claims batch | worker pool, lease duration |
| `evaluation.case.started` | Case begins | task type, feature |
| `evaluation.operation.completed` | Model/retrieval/tool/judge finishes | operation, duration, status |
| `evaluation.case.completed` | Case finishes | execution outcome, verdict |
| `evaluation.case.retry_scheduled` | Retry scheduled | attempt, reason, backoff |
| `evaluation.batch.completed` | Batch finishes | completed, failed, skipped counts |
| `evaluation.run.finalized` | Run closes | aggregate counts, quality summary |
| `evaluation.run.cancelled` | Run cancelled | reason, actor |

### 4.2. Event Envelope

Reference envelope:

```json
{
  "event_id": "evt-8f12",
  "event_type": "evaluation.case.completed",
  "occurred_at": "2026-11-27T20:12:18.210Z",
  "run_id": "run-2026-11-27-a91f",
  "batch_id": "batch-0042",
  "case_id": "case-rag-017",
  "attempt": 2,
  "sequence": 19,
  "execution_status": "SUCCEEDED",
  "quality_verdict": "PASS",
  "duration_ms": 1840,
  "input_tokens": 1530,
  "output_tokens": 284
}
```

This is an example event schema, not a mandatory Spring AI API. Use event IDs to deduplicate and sequence/version numbers to handle out-of-order events.

### 4.3. Events Do Not Replace Result Records

The event stream supports progress tracking and auditing. The result store is the authoritative source for per-case final results and aggregates. If an event consumer drops events, progress can be rebuilt from persisted state; if the result store fails to save answers/verdicts, evaluations cannot be reconstructed from logs alone.

### 4.4. Distinguishing Event Time and Processing Time

- `occurred_at`: when the operation actually happened according to the producer.
- `received_at`: when the collector/consumer received the event.
- `processed_at`: when the aggregator processed it.

Differences reveal queue lag, clock skew, and consumer backlog. Synchronize clocks across hosts; use a monotonic clock to measure durations within the same process.

## 5. Core Metrics Suite for Batch Evaluation

Metrics must answer how well the run is progressing and where bottlenecks sit. Group them into progress, throughput, queue, latency, reliability, quality, and resource consumption.

### 5.1. Progress and Throughput

| Metric | Type | Meaning |
|---|---|---|
| `evaluation.runs` | Counter | Runs created/finished by status |
| `evaluation.cases.selected` | Counter/Gauge | Cases selected |
| `evaluation.cases.completed` | Counter | Cases whose execution finished |
| `evaluation.cases.pending` | Gauge | Remaining queued cases |
| `evaluation.cases.in_flight` | Gauge | Currently executing cases |
| `evaluation.cases.skipped` | Counter | Skipped cases |
| `evaluation.case.duration` | Timer/Histogram | Duration of a case |
| `evaluation.case.throughput` | Derived rate | Cases completed per unit time |
| `evaluation.batches.completed` | Counter | Completed batches |

Do not display only `completed / selected`. Separate completed, skipped, not-run, in-flight, and pending cases. A run at 90% completed with 10% critical cases unexecuted may not be ready for a decision.

### 5.2. Queue and Worker Capacity

| Metric | Type | Used for |
|---|---|---|
| `evaluation.queue.depth` | Gauge | Batches waiting in queue |
| `evaluation.queue.wait` | Timer | Time from enqueue to claim |
| `evaluation.worker.active` | Gauge | Workers currently processing |
| `evaluation.worker.available` | Gauge | Available workers |
| `evaluation.worker.lease_expired` | Counter | Expired batch leases |
| `evaluation.worker.restarts` | Counter | Worker process restarts |
| `evaluation.batch.claim.duration` | Timer | Time to claim/initialize a batch |
| `evaluation.batch.size` | DistributionSummary | Number of cases per batch |

Steadily rising queue depth while active workers are at capacity usually signals a capacity or downstream dependency bottleneck. Low queue depth paired with low throughput may mean the scheduler is not dispatching or batches are not being created.

### 5.3. Stage Latency

Measure separate durations for:

- Queue wait.
- Batch claim/setup.
- Retrieval.
- Model generation.
- Tool execution.
- Judge/evaluator.
- Result persistence.
- Aggregation/finalization.

High case duration could come from queue wait or a provider call. With only `evaluation.case.duration`, you cannot tell them apart.

### 5.4. Reliability and Retries

| Metric | Suggested dimensions |
|---|---|
| `evaluation.case.errors` | task type, reason code |
| `evaluation.case.timeouts` | operation, provider alias |
| `evaluation.case.invalid` | output type, validation code |
| `evaluation.case.retries` | dependency, retry reason |
| `evaluation.case.retry_exhausted` | dependency, reason |
| `evaluation.batch.failures` | worker pool, reason |
| `evaluation.run.aborted` | run trigger, abort reason |
| `evaluation.provider.rate_limited` | provider alias, operation |

Do not use exception messages as labels. Standardize reason codes such as `rate_limited`, `connect_timeout`, `read_timeout`, `invalid_schema`, `policy_denied`, `provider_unavailable`.

### 5.5. Quality Metrics

Quality metrics must be computed from the result store, not from sampled traces:

- Verdict counts: PASS/FAIL/INVALID/ERROR.
- Relevance score distribution.
- Groundedness/fact-check score distribution.
- Tool selection and argument validity.
- Abstention correctness.
- Required evidence coverage.
- Per-slice pass rates.

When a rubric produces continuous scores, record the score distribution or histogram. Do not record pass rate alone, since two candidates can share the same pass rate while differing sharply in quality distribution.

### 5.6. Tokens, Cost, and Resource Usage

Separate by role and stage:

| Metric | Role/dimension |
|---|---|
| `evaluation.tokens.input` | candidate, judge, embedding/reranker if applicable |
| `evaluation.tokens.output` | candidate, judge |
| `evaluation.cost` | provider alias, model alias, role, currency |
| `evaluation.model.calls` | provider alias, model alias, role |
| `evaluation.retry.cost` | dependency, retry reason |
| `evaluation.memory` | worker pool |
| `evaluation.cpu` | worker pool |

Cost should be calculated from usage metadata and a pricing snapshot. If it is only an estimate, record the source/precision in the run report; avoid metric names that imply actual billed cost.

### 5.7. Do Not Use Gauge Instead of Counter

Simple rule:

- Counter for cumulative events: completed cases, calls, errors, tokens.
- Gauge for current state: queue depth, in-flight count, remaining budget.
- Timer/Histogram for durations and distributions.
- DistributionSummary for quantities or sizes such as batch size or tokens per case.

Counters can reset on process restart; backends typically compute rates across scrape series. Do not manually sum process-local counters into an inaccurate cumulative total.

## 6. Cardinality and Dimension Policy

Batch pipelines generate many IDs. Putting IDs into metric tags can make time-series counts grow proportionally to cases or runs and overwhelm the monitoring backend.

### 6.1. Allowed Dimensions

Dimensions that typically have low cardinality:

- `environment`: dev/staging/prod.
- `run_type`: pr/nightly/release/manual.
- `feature`: controlled set of features.
- `task_type`: rag/tool/direct/structured.
- `operation`: retrieval/generation/judge/persist.
- `provider_alias`: stable configured alias.
- `model_alias`: bounded alias set.
- `status`: finite enum set.
- `reason_code`: standardized enum.
- `worker_pool`: finite pool set.

### 6.2. Dimensions That Should Not Enter Metrics

- `run_id`, `batch_id`, `case_id`, `attempt_id`.
- Trace ID/span ID.
- Commit SHA or full config fingerprint.
- Prompt text, user query, answer, document ID.
- Raw user-supplied model IDs.
- Tool arguments or exception messages.

These values can live in the result store or trace attributes per policy. Keep them out of metric labels.

### 6.3. Estimating the Series Budget

Suppose a metric has 3 environments, 4 task types, 5 operations, and 6 statuses:

\[
3 \times 4 \times 5 \times 6 = 360
\]

This is the upper bound from the listed dimensions alone, before histogram buckets and other labels. Adding 1,000 case IDs increases series count by orders of magnitude.

### 6.4. Model Version and Prompt Version

Prompt/model versions help compare quality, yet can grow on every commit. Three options exist:

1. Store them in the run result store and query dashboards by run.
2. Put them in trace attributes for drill-down.
3. Use a metric label only with a bounded alias/approved release channel and a series budget.

Do not use a full commit SHA as a label just to filter a dashboard.

## 7. Designing Trace Hierarchies for Asynchronous Workers

Traces connect stages within a case. Because batch processing involves many cases and parallel workers, avoid creating one giant root span spanning the entire run if the run lasts for hours.

### 7.1. Run Spans and Batch Spans

Create short run spans for lifecycle control:

```text
evaluation.run.start
  -> validate manifest
  -> create batches
  -> enqueue batches
  -> return run_id

evaluation.batch.process (worker trace)
  -> claim batch
  -> process cases
  -> persist batch summary

evaluation.run.finalize
  -> reconcile expected/completed counts
  -> aggregate quality
  -> persist final summary
```

A run span does not need to stay open for hours. The run ID in the manifest, events, and result store ties the independent traces together.

### 7.2. One Trace per Batch or One Trace per Case?

Choose based on lifetime and span count:

| Trace boundary | Pros | Cons |
|---|---|---|
| One trace/run | Easy to view whole run | Huge, long-lived, hits limits easily |
| One trace/batch | Shows worker and multiple cases | Large batches produce many spans |
| One trace/case | Easy quality/latency drill-down | Many traces; requires run/batch ID links |
| One trace/attempt | Cleanly separates retries | More traces; requires result store to link attempts |

A practical design uses traces per batch or per case, carrying run/batch/case IDs in attributes and persisted metadata. For very large batches, trace per case to prevent oversized traces.

### 7.3. Span Tree for a Case

```text
evaluation.case
  ├── app.rag.retrieve
  │    ├── retrieval.query_rewrite
  │    └── vector_store.search
  ├── app.ai.model.generate
  │    └── provider.http.request
  ├── app.ai.tool.execute
  │    └── tool.http.client
  ├── evaluation.judge
  │    └── judge.model.generate
  └── evaluation.result.persist
```

If a case uses no tools, do not create dummy tool spans just to make every trace look identical.

### 7.4. Span Attributes

Useful attributes:

| Key | Example | Notes |
|---|---|---|
| `evaluation.run.type` | nightly | Enum |
| `evaluation.batch.size` | 40 | Numeric |
| `evaluation.task.type` | rag | Enum |
| `evaluation.operation` | judge | Enum |
| `evaluation.attempt` | 2 | Numeric |
| `evaluation.execution.status` | succeeded | Enum |
| `evaluation.quality.verdict` | fail | Available only after judge |
| `app.ai.prompt.version` | answer-v21 | Per policy |
| `gen_ai.request.model` | model alias | Use compatible conventions |
| `gen_ai.usage.input_tokens` | 1530 | Numeric |
| `gen_ai.usage.output_tokens` | 284 | Numeric |

Never write raw inputs, answers, or full evidence into span attributes. If content inspection is needed, use an access-controlled opaque artifact reference.

## 8. Context Propagation Across Queues and Workers

HTTP context does not automatically cross a message broker or job queue. When workers process batches in another process, explicitly inject and extract trace context.

### 8.1. Propagation Model

When the scheduler publishes a message:

1. Create a producer span.
2. Inject W3C Trace Context (`traceparent`, `tracestate`) into message headers if using a W3C propagator.
3. Send the message along with opaque run/batch IDs.

When a worker receives a message:

1. Extract context from headers.
2. Create a consumer/process span following the appropriate messaging semantic conventions.
3. Attach allowlisted run/batch metadata.
4. Create case spans under the processing context, or use span links if fan-out is large.

### 8.2. Parent-Child or Span Links?

If one batch message comes from one producer span, the worker span can be a child of the producer context. However, if a worker processes multiple batches or a batch aggregates multiple parent contexts, span links model the relationship better than a single parent-child link.

Never keep a run-long parent span open just to connect every worker. The run ID in the result store remains the business correlation key.

### 8.3. Inject/Extract Example with OpenTelemetry

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;

Map<String, String> headers = new HashMap<>();

TextMapSetter<Map<String, String>> setter =
        (carrier, key, value) -> carrier.put(key, value);

openTelemetry.getPropagators()
        .getTextMapPropagator()
        .inject(Context.current(), headers, setter);

// Publish headers with the batch message.

TextMapGetter<Map<String, String>> getter =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier.get(key);
            }
        };

Context extracted = openTelemetry.getPropagators()
        .getTextMapPropagator()
        .extract(Context.root(), headers, getter);

try (var scope = extracted.makeCurrent()) {
    processBatch(message);
}
```

This is a skeleton illustrating the OTel API; in Spring Boot you can inject `OpenTelemetry` and use the configured propagator. When using a Micrometer Tracing bridge, use the bridge's propagation API and observation conventions to avoid running two competing context propagation stacks.

### 8.4. Never Trust Trace Headers from Untrusted Messages

Message headers are data crossing system boundaries. Validate size and format, and never use trace context for identity or authorization. Never allow clients to pick arbitrary trace IDs to access other data.

## 9. Instrumentation with Micrometer Observation in Spring Boot

Spring Boot and Micrometer Observation provide a unified instrumentation point for metrics and tracing. Observations can drive Timer/Counter handlers and tracing handlers based on application configuration.

### 9.1. Observation for Batch Processing

A custom observation can wrap each batch:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class BatchProcessor {

    private final ObservationRegistry observations;

    public BatchProcessor(ObservationRegistry observations) {
        this.observations = observations;
    }

    public BatchSummary process(Batch batch) {
        return Observation.createNotStarted(
                        "evaluation.batch.process", observations)
                .lowCardinalityKeyValue(
                        "evaluation.task.type", batch.taskType())
                .lowCardinalityKeyValue(
                        "evaluation.worker.pool", batch.workerPool())
                .observe(() -> processBatch(batch));
    }

    private BatchSummary processBatch(Batch batch) {
        // Claim, execute cases, and persist summary.
        return BatchSummary.empty();
    }
}
```

`batch.id` and `run.id` must not be placed in low-cardinality tags. If trace correlation is needed, use high-cardinality values per policy or log/result metadata.

### 9.2. Observation for Each Case

```java
public CaseResult evaluate(EvaluationCase testCase) {
    return Observation.createNotStarted(
                    "evaluation.case.execute", observations)
            .lowCardinalityKeyValue(
                    "evaluation.task.type", testCase.taskType())
            .lowCardinalityKeyValue(
                    "evaluation.feature", testCase.feature())
            .observe(() -> evaluateCase(testCase));
}
```

When case counts are large, trace sampling may reduce exported spans. Metric handlers still need to preserve counts and durations per the registry's policy. Result persistence must always remain independent of Observation sampling.

### 9.3. Low-Cardinality and High-Cardinality Values

In Micrometer Observation:

- Low-cardinality key-values can become metric tags and span attributes.
- High-cardinality key-values are intended primarily for tracing and do not become metric tags.

Place case/run/batch IDs in high-cardinality context only when truly needed and allowed by policy. Never place them in low-cardinality key-values.

### 9.4. Error Handling

If an operation throws an exception:

- Let the Observation lifecycle finish cleanly.
- Mark the error via the appropriate handler/convention.
- Record a standardized reason code.
- Never record exception messages that might contain prompts or tool arguments.
- Persist the case execution status per the result contract.

A quality FAIL verdict is a business outcome; do not throw an exception just to turn it into an ERROR span.

### 9.5. Registering Counters, Timers, and Gauges for Batches

Observation fits operation lifecycles. Some progress/queue metrics should be recorded directly via MeterRegistry:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.BlockingQueue;

public final class BatchMeters {

    private final Counter completedCases;
    private final Counter failedCases;
    private final Timer batchDuration;

    public BatchMeters(
            MeterRegistry registry,
            BlockingQueue<BatchMessage> queue) {

        this.completedCases = Counter.builder(
                        "evaluation.cases.completed")
                .tag("task.type", "rag")
                .register(registry);

        this.failedCases = Counter.builder(
                        "evaluation.cases.failed")
                .tag("task.type", "rag")
                .register(registry);

        this.batchDuration = Timer.builder(
                        "evaluation.batch.process")
                .publishPercentileHistogram()
                .register(registry);

        Gauge.builder(
                        "evaluation.queue.depth",
                        queue,
                        BlockingQueue::size)
                .register(registry);
    }

    public BatchSummary record(Batch batch) {
        return batchDuration.record(() -> {
            BatchSummary summary = process(batch);
            completedCases.increment(summary.completedCount());
            failedCases.increment(summary.failedCount());
            return summary;
        });
    }

    private BatchSummary process(Batch batch) {
        // Execute and persist the batch.
        return BatchSummary.empty();
    }
}
```

This is a skeleton; substitute your application's `BatchMessage`, `BatchSummary`, and `process` implementations. The queue object must outlive the Gauge registration; creating new queues continuously while keeping references in the registry causes memory leaks.

### 9.6. Avoiding Double-Counting Metrics

If an Observation handler already registers a Timer for `evaluation.batch.process`, do not manually register another Timer with the same name and tags and record the same duration twice. Assign one owner per metric:

- Observation handlers own operation Timers and spans.
- Direct MeterRegistry usage owns queue depth, progress counters, or gauges not tied to a single Observation lifecycle.
- The result store owns authoritative quality verdict counts and denominators.

The completed counter should increment once when a case transitions to a valid terminal state. If a message is redelivered, deduplicate state transitions before incrementing; do not increment every time a worker receives a message.

## 10. Observing the Batch Scheduler and Worker Pool

The scheduler splits runs into batches, queues them, and dispatches them. The worker pool claims, executes, and reports results. Instrument both to distinguish capacity shortages from slow downstream dependencies.

### 10.1. Batch Size Is a Trade-Off

Batches too small:

- Increase message count and scheduler overhead.
- Increase claim/lease/persist operations.
- Produce excessive traces and events.

Batches too large:

- One worker holds many cases for longer.
- A worker crash loses more uncheckpointed progress.
- One slow case delays batch completion.
- Batch retries may re-run completed cases if persistence is not idempotent.

Track `evaluation.batch.size`, batch duration, cases per worker, lease expirations, and retry counts. Choose batch size from case duration distributions and recovery costs, not merely case count.

### 10.2. Queue Wait and Processing Time

Define:

\[
T_{\text{end-to-end}} =
T_{\text{queue-wait}} +
T_{\text{processing}} +
T_{\text{persist}}
\]

If batch queue wait grows while processing time stays flat, increase capacity or tune dispatch. If queue wait stays flat while processing grows, inspect provider latency, retries, or batch size.

### 10.3. Worker Pool Metrics

Observe:

- Active/available worker count.
- Queue depth and oldest message age.
- Batch claim rate and completion rate.
- Worker heartbeat age.
- Lease renewal failures/expirations.
- Worker crash/restart count.
- Processing duration by worker pool.
- Number of cases in-flight.

Oldest message age is often more informative than queue depth alone: a queue might hold only a few batches while one batch has been stuck waiting for a long time.

### 10.4. Worker Heartbeats and Leases

Workers processing long batches need heartbeats or lease renewals. If a lease expires, the scheduler may hand the batch to another worker while the original worker is still running, causing duplicate execution.

Telemetry should record:

- Opaque worker ID or pool identity.
- Lease acquired/renewed/expired events.
- Lease duration.
- Heartbeat age.
- Duplicate claim detection.

Use worker ID only in logs, traces, or worker diagnostics; avoid making it a metric label if workers scale dynamically.

### 10.5. Detecting Stuck Workers

A worker may still emit heartbeats while a single case hangs inside a provider call. Use operation deadlines, case age, and stage durations to detect:

- A RUNNING batch taking longer than normal p99.
- An in-flight case exceeding its deadline.
- No span/event progress over a sustained interval.
- Pending provider requests or tight retry loops.
- Blocked result persistence.

Alerts should include run/batch references so operators can open the corresponding result store and trace.

## 11. Checkpoints, Retries, and Idempotency

Batch workers can crash mid-run. To resume safely, you must know which cases persisted results, which are running, which are retrying, and which attempt is final.

### 11.1. Per-Case Checkpoints

A checkpoint should store:

- run_id, batch_id, case_id.
- Current case status.
- Last completed stage.
- Attempt number.
- Candidate fingerprint.
- Result/artifact reference if already created.
- Lease/worker metadata.
- Updated timestamp and state version.

A checkpoint does not need to store the raw answer; it can point to a protected artifact.

### 11.2. Persist Results Before Acknowledging Messages

Message handling order matters:

1. Claim message/batch.
2. Execute the case.
3. Persist the per-case result idempotently.
4. Update checkpoint/state.
5. Acknowledge the message or mark the case complete.

If you acknowledge before persisting, a worker crash loses results. If you persist before acknowledging, redelivery may happen; an idempotency key prevents duplicate results.

### 11.3. Idempotency Keys

A result key can be structured as:

```text
result_key = (
  run_id,
  case_id,
  candidate_fingerprint,
  rubric_version,
  evaluator_version,
  replicate_id
)
```

If a rerun is a retry of the same logical evaluation, keep the same key and store attempt history separately. If intentionally running replicates to measure variance, use a distinct `replicate_id`.

### 11.4. Distinguishing Retries Across Layers

| Retry level | Example | Telemetry |
|---|---|---|
| Transport retry | HTTP 429/5xx | attempt span/event for the request |
| Model operation retry | Model call timeout, retrying model | operation attempt, per-call tokens/cost |
| Tool retry | Tool service unavailable | tool attempt and side-effect/idempotency key |
| Case retry | Restart whole case from checkpoint | case attempt number |
| Batch redelivery | Message broker redelivers batch | delivery count/lease owner |

Do not collapse everything into one `retry_count`; you need to know which layer retried to measure cost and reliability accurately.

### 11.5. Retries Can Cause Side Effects

For tools with side effects:

- Use an idempotency key at the tool boundary if supported by the service.
- Distinguish timeouts before vs. after side-effect commit.
- Never auto-retry non-idempotent operations when the outcome is unknown.
- Record outcome `UNKNOWN` to flag reconciliation.

A blind retry can create two orders or two mutations if the tool is not idempotent.

### 11.6. Checkpoints and Provenance

Never resume a case under a different candidate fingerprint while keeping attempt history as if it were the same evaluation. If prompt, model, index, rubric, or evaluator changes, start a new run/candidate. Checkpoints only resume identical immutable configurations.

## 12. Cancellation, Deadlines, and Resumption

Long runs need cancellation support. Cancelling means more than flipping a status flag; the scheduler must stop dispatching, workers must stop at safe boundaries, and the aggregator must close the summary with accurate coverage.

### 12.1. Cancellation Flow

```text
User / policy requests cancel
          |
          v
Run -> CANCELLING
          |
          +--> Stop creating/enqueueing new batches
          |
          +--> Signal workers
          |       |
          |       +--> Stop before next case
          |       +--> Cancel in-flight calls if supported
          |       +--> Persist current outcome/checkpoint
          |
          v
Reconcile active leases and pending messages
          |
          v
Finalize partial summary
          |
          v
Run -> CANCELLED
```

### 12.2. Cancellation Must Be Cooperative

A worker cannot always abort a provider request already in flight. It can:

- Cancel the future/client request if supported by the SDK.
- Skip starting the next case.
- Mark the active attempt `CANCELLED` or `UNKNOWN` depending on outcome visibility.
- Persist usage if a response arrives after cancellation.
- Release the lease or let it expire per policy.

Do not mark an attempt as CANCELLED if the provider may have already processed and billed it while the client missed the response.

### 12.3. Multi-Level Deadlines

Configure:

- Run deadline.
- Batch deadline.
- Case deadline.
- Operation timeout.
- Per-attempt timeout.

Deadlines must stay consistent: an operation timeout cannot exceed the remaining case budget; a case deadline cannot exceed the run deadline. As the deadline nears, avoid dispatching new cases without enough time left per policy.

### 12.4. Resume Semantics

When resuming:

1. Verify the run is not finalized and the candidate fingerprint is unchanged.
2. Read checkpoints and the result store.
3. Identify cases with persisted final results.
4. Check expired leases and attempts in `UNKNOWN` state.
5. Requeue only unfinished cases per retry policy.
6. Preserve prior attempt history and already-incurred cost.

Do not treat already-completed cases as fresh executions unless intentionally running replicates.

### 12.5. Run Budget on Resume

Budget spent before a crash must be preserved. Resuming must never grant a fresh full budget under the same run ID. Store consumed/reserved budget in durable storage and reconcile before dispatching more work.

## 13. Partial Failures and Aggregation

Batch runs frequently have partial failures. The aggregator must summarize accurately without distorting denominators or turning missing results into PASS.

### 13.1. Separating Execution Status and Quality Verdict

Example result schema:

```json
{
  "case_id": "case-rag-017",
  "execution_status": "SUCCEEDED",
  "quality_verdict": "FAIL",
  "quality_scores": {
    "relevance": 0.92,
    "groundedness": 0.41
  },
  "attempt_count": 1,
  "usage": {
    "input_tokens": 1530,
    "output_tokens": 284
  }
}
```

Another case might have `execution_status=TIMEOUT` and no quality verdict. Do not assign a quality score of 0 to a timeout if 0 means the judge scored the answer completely wrong; missing/unknown must have a separate representation.

### 13.2. Explicit Denominators

Report separate denominators:

- Selected: cases chosen for the run.
- Eligible: cases required to run in the tier.
- Started: cases that began execution.
- Executed: cases with an execution result.
- Judged: cases with a valid quality verdict.
- Completed: cases reaching a terminal state.

For example: 100 selected, 100 started, 95 executed, 92 judged, 5 timeouts, and 3 invalid judge outputs. The pass rate over 92 judged cases differs from coverage over 100 selected cases. Reports must show both.

### 13.3. Per-Slice Aggregation

For each slice, report:

- Selected/executed/judged counts.
- Pass/Fail/Invalid/Error/Timeout counts.
- Mean/median and score distribution.
- Confidence interval or uncertainty.
- Cost/case and p50/p95 latency.
- Required evidence coverage.

Never fold small slices into an overall average without stating sample sizes.

### 13.4. Weighted Aggregation

If an overall score is required, weights must be defined upfront:

\[
Q_{\text{overall}} = \sum_{s=1}^{k} w_s Q_s,\qquad
\sum_{s=1}^{k} w_s = 1
\]

Where \(Q_s\) is the score of slice \(s\) and \(w_s\) is the weight determined by product risk, traffic, or evaluation policy. Do not use raw case counts as weights if the dataset over-represents a particular feature.

### 13.5. Late Results and Duplicate Events

A worker might submit a result after its batch was already retried on another worker. The aggregator needs:

- Result idempotency keys.
- An attempt precedence policy.
- Version/sequence checks on updates.
- Rules for handling late responses.
- Audit records whenever two workers complete the same case.

Do not blindly pick the “last writer wins” result. Use attempt state and execution policy to determine the authoritative result.

### 13.6. Finalization Invariants

Before marking a run finalized:

1. All batches are terminal or marked cancelled/aborted.
2. Selected/eligible/started/executed/judged counts are reconciled.
3. No unhandled active leases remain.
4. Pending messages are processed or explicitly marked not-run.
5. Aggregate summary is persisted idempotently.
6. Final run status accurately reflects partial failures and cancellations.

If reconciliation fails, finalization must fail explicitly rather than persisting a misleadingly complete summary.

## 14. Dashboards for Batch Evaluation

Dashboards should be organized around operational questions, not as an uncurated dump of every metric. An operator needs to know whether a run is progressing, stalled, over budget, or sufficiently complete to draw conclusions.

### 14.1. Run Overview

An overview page can show:

- Run status, trigger, start time, elapsed time.
- Candidate fingerprint, dataset/rubric/evaluator versions.
- Selected, eligible, completed, judged, failed, skipped, and pending cases.
- Progress percentage and estimated time remaining.
- Total candidate/judge calls, tokens, and cost.
- Current queue depth and active workers.
- Quality summary and required slice coverage.
- Links to batch list, case failures, and traces.

Progress percentage should be defined clearly:

\[
progress = \frac{terminal\_cases}{eligible\_cases}\times100\%
\]

Where terminal cases comprise the defined terminal states. To show judged coverage, use a separate formula:

\[
judged\_coverage = \frac{judged\_cases}{eligible\_cases}\times100\%
\]

Never use a single progress bar as a proxy for both execution completion and quality coverage.

### 14.2. Throughput and ETA

Throughput can be computed from terminal cases within a time window:

\[
throughput = \frac{\Delta completed\_cases}{\Delta time}
\]

Simple ETA:

\[
ETA = \frac{remaining\_eligible\_cases}{recent\_throughput}
\]

ETA is only an estimate. If throughput varies across slices or provider rate limits, use a rolling window and display uncertainty. Do not display an ETA when throughput is 0 or sample size is insufficient.

### 14.3. Batch/Worker Dashboard

Useful panels:

- Queue depth and oldest queued batch age.
- Queue wait p50/p95.
- Active workers vs. configured capacity.
- Batch duration p50/p95.
- Cases per batch and cases per worker.
- Lease expirations, duplicate claims, worker restarts.
- Completion rate and error rate by worker pool.

### 14.4. Stage Latency Dashboard

Stacked or percentile charts for:

- Queue wait.
- Retrieval.
- Candidate generation.
- Tool execution.
- Judge.
- Persistence.
- Finalization.

Use matching time windows and dimensions for comparisons. If judge p95 spikes while candidate generation stays flat, you do not need to investigate the retriever first.

### 14.5. Quality Dashboard

The quality view should include:

- Overall score and per-slice scores.
- Verdict distribution.
- Groundedness/relevance/correctness histograms.
- Critical case pass/fail.
- Evidence coverage.
- Tool selection/argument validity.
- Candidate vs. baseline comparison.
- Confidence/uncertainty and sample counts.

Display case counts next to every percentage. A slice showing 100% pass over 2 cases is not comparable to 100% over 200 cases.

### 14.6. Cost Dashboard

Separate:

- Candidate model cost.
- Judge cost.
- Embedding/reranker cost.
- Tool/dependency cost if applicable.
- Retry cost.
- Cost per case, batch, feature, and run.
- Budget consumed/remaining.
- Input/output tokens by role.

You can display top cases by cost in the run detail view, sourced from the result store rather than metric labels.

## 15. Instrumenting a Spring AI Evaluation Pipeline End-to-End

A typical pipeline includes retrieval, generation, tool calling, and judging. Each operation needs an observation/span with a stable name and properly propagated run/case context.

### 15.1. Reference Flow

```text
BatchScheduler
  -> publish BatchMessage
      -> EvaluationWorker
          -> CaseExecutor
              -> RAG retriever
              -> Spring AI ChatClient / ChatModel
              -> Tool callback (if selected)
              -> Judge evaluator
              -> ResultRepository
          -> BatchSummaryRepository

RunAggregator
  -> reconcile case states
  -> compute quality/cost/latency summaries
  -> finalize run
```

### 15.2. Stable Operation Names

Example names:

- `evaluation.run.validate`
- `evaluation.batch.process`
- `evaluation.case.execute`
- `app.rag.retrieve`
- `app.ai.model.generate`
- `app.ai.tool.execute`
- `evaluation.judge`
- `evaluation.result.persist`
- `evaluation.run.aggregate`

Never put case IDs, queries, or prompt versions into span names. Stable names make grouping and querying straightforward.

### 15.3. Attaching Metadata at the Right Boundary

| Boundary | Appropriate metadata |
|---|---|
| Run | trigger, dataset version, rubric version, candidate fingerprint |
| Batch | batch size, worker pool, queue name, delivery attempt |
| Case | task type, feature, risk tier, case reference per privacy policy |
| Model call | provider/model alias, prompt version, token usage |
| Retrieval | strategy, topK, hit count, index version |
| Tool | tool name, allow/deny outcome, duration |
| Judge | rubric, judge alias, verdict, score |
| Persistence | repository operation, rows affected, duration |

Add only actionable fields. Avoid repeating the same metadata on every span if it already exists on the parent or resource and is unnecessary for queries.

### 15.4. Retrieval Instrumentation

For RAG, record:

- Retrieval strategy (semantic, hybrid, keyword).
- topK requested.
- hit count.
- Index/snapshot version.
- Normalized filter category.
- Retrieval duration.
- Reranker duration/score summary if applicable.

Never record raw queries, document text, or user-supplied filter values. To inspect document-level evidence, use a protected artifact reference.

### 15.5. Model Instrumentation

For candidate and judge calls, separate roles:

- candidate
- judge
- rewrite
- reranker if implemented as a model call

Record provider/model alias, request duration, usage metadata, standardized finish reason, retry attempt, and error type. Do not assume token usage is always present; if the provider returns no usage, mark it as estimated/unknown.

### 15.6. Tool Instrumentation

A tool operation should record:

- Allowlisted tool name.
- Policy outcome: allowed/denied.
- Execution outcome.
- Duration.
- Retry count.
- Side-effect state if reconciliation is required.

Do not record raw arguments/results. If a tool is denied by policy, the trace may contain a policy decision span/event, but should not show a downstream call span if the callback was never dispatched.

### 15.7. Judge Instrumentation

The judge span must distinguish:

- Judge execution status.
- Judge verdict.
- Rubric version.
- Score dimensions.
- Judge model alias.
- Judge tokens/cost/latency.
- Parser/schema validation outcome.

A judge returning a FAIL verdict is a successful execution. A judge timeout or invalid schema is an execution/evaluator failure, not an answer quality FAIL.

## 16. Structured Logs and Correlation

Logs aid detailed event investigation, but require a unified schema to connect with metrics and traces without turning logs into a dump of raw payloads.

### 16.1. Structured Log Fields

A log record might look like:

```json
{
  "timestamp": "2026-11-27T20:12:18.210Z",
  "level": "INFO",
  "event": "evaluation.case.completed",
  "run_id": "run-2026-11-27-a91f",
  "batch_id": "batch-0042",
  "case_id": "case-rag-017",
  "attempt": 2,
  "worker_pool": "evaluation-default",
  "execution_status": "SUCCEEDED",
  "quality_verdict": "PASS",
  "duration_ms": 1840,
  "trace_id": "opaque-trace-reference"
}
```

This is a reference log schema. Never log prompts, answers, API keys, authorization headers, tool arguments, or document content.

### 16.2. Correlation Fields

IDs typically needed in logs:

- run_id.
- batch_id.
- case_id.
- attempt number.
- worker pool.
- trace_id/span_id if tracing is enabled.

IDs should be opaque and contain no customer identifiers. Use them in logs and the result store to locate records; keep them out of metric dimensions.

### 16.3. Log Events Instead of Every Polling Loop

Log state transitions and boundaries:

- batch queued/claimed/completed.
- case started/completed/retry.
- worker lease expired.
- run cancelled/finalized.
- budget exhausted.

Do not log every worker queue poll or every token chunk unless diagnosing a specific issue. Use metrics for high-frequency signals and logs for events that require explanation.

### 16.4. Log Levels

| Level | Example |
|---|---|
| DEBUG | Scheduler/worker details in debug environments |
| INFO | Run/batch/case lifecycle transitions |
| WARN | Retry scheduled, queue lag, partial failure, unknown usage |
| ERROR | Fatal run error, persistence failure, invariant violation |

A quality FAIL verdict is not necessarily an application ERROR. Log it at INFO or WARN per policy while persisting the verdict in the result store.

## 17. Cost Attribution and Reconciliation

Batch evaluations easily undercount cost if they only track the candidate model. Judges, query rewrites, embeddings, reranking, and retries all generate external calls.

### 17.1. Cost by Role

A cost ledger should record each usage entry with:

- run_id, case_id, attempt.
- role: candidate/judge/rewrite/reranker/embedding.
- provider/model alias and revision.
- input/output/cached/reasoning tokens if available.
- pricing snapshot/version.
- estimated cost and actual usage source.
- request reference or trace reference.

The ledger can store run/case IDs because it is structured storage, not metric tags.

### 17.2. Cost Formula

For models with separate input and output pricing:

\[
C = \frac{T_{in}}{10^6}P_{in}
  + \frac{T_{out}}{10^6}P_{out}
\]

If cached input or other token categories apply, add those terms per the pricing contract. Never double-count the same usage record on event redelivery; use a unique usage ID or idempotency key.

### 17.3. Actual, Estimated, and Unknown

Distinguish three states:

- `ACTUAL`: usage metadata from the provider or billing source.
- `ESTIMATED`: token/cost estimate from a tokenizer or historical profile.
- `UNKNOWN`: the provider may have processed the request, but no usage response was received.

Never replace `UNKNOWN` with 0. When a run has unknown usage, the report must indicate cost uncertainty and may need to reserve a conservative budget buffer.

### 17.4. Post-Run Cost Reconciliation

After a run:

1. Sum usage records idempotently.
2. Compare internal estimates with provider usage/billing if available.
3. Break out candidate, judge, embedding, and retry costs.
4. Record the pricing snapshot.
5. Compute cost per judged case and cost per selected case.
6. Attach a discrepancy reason if the ledger and provider bill diverge.

Provider billing may update with a delay. A run summary may show provisional cost and be reconciled later, keeping the update timestamp and source.

### 17.5. Cost Attribution by Batch and Case

Cost per case reveals expensive cases; cost per batch exposes batch skew; cost per run controls total budget. When a single request serves multiple cases (such as batch embedding), allocate cost via an explicit rule such as token count or item count. Document the allocation method so estimates are not mistaken for direct provider billing.

## 18. Symptom-Based and SLO Alerting

Alerts should fire on symptoms affecting the run or release decision, not on every minor metric fluctuation. A good alert states the condition, scope, impact, and first investigation step.

### 18.1. Progress Stalled

Reference conditions:

- Run is in `RUNNING`.
- Remaining eligible cases > 0.
- Completed count has not increased over a defined interval.
- Queue depth or in-flight state shows the run has not finished.

Investigation:

1. Queue depth and oldest message age.
2. Worker active count, heartbeats, and lease expirations.
3. Open case spans or abnormal stage durations.
4. Provider rate limits and timeouts.
5. Result persistence errors.

Do not fire a stalled alert just because a small run completes no cases for a few seconds; base thresholds on run-specific deadlines and expected throughput.

### 18.2. Queue Backlog

Alert when oldest queued batch age or queue wait p95 breaches its SLO. Rising queue depth is a useful symptom, but depth alone does not show how long a specific batch has waited.

Actions:

- Check worker capacity.
- Check provider quotas and downstream latency.
- Check batch size and scheduling fairness.
- Check whether one slow slice is monopolizing worker pool slots.

### 18.3. Error/Retry Spike

Monitor:

- Case execution error rate.
- Provider timeout/429 rate.
- Retry attempts per logical case.
- Retry exhausted count.
- Invalid judge output rate.
- Worker lease expirations and duplicate claims.

Group by provider alias, operation, and reason code. Never alert on raw exception text.

### 18.4. Budget Burn Rate

A run can burn through its budget faster than expected due to retry loops or long prompts/context. Alert when:

- Consumed cost outpaces elapsed time/progress ratio.
- Remaining budget is low while many eligible cases remain.
- Actual usage consistently exceeds estimates.
- Unknown usage rises.

For example, if a run is only 20% through its cases yet has spent 80% of its cost cap, pause further dispatching and investigate before continuing.

### 18.5. Quality Regression

Quality alerts should compare candidate against baseline on the exact same dataset, rubric, and evaluator version. Separate:

- Hard safety/critical failures.
- Relative score drops.
- Per-slice regressions.
- Coverage/evaluator validity.

Never fire a regression alert from an aggregate score if candidate and baseline used incompatible dataset or judge versions.

### 18.6. Finalization Invariant Failure

Alert when:

- Run finalization fails to reconcile counts.
- Active leases remain after run finalization.
- Duplicate final results exceed tolerance.
- Event consumer lag leaves progress stale.
- Run stays in `FINALIZING` too long.

These are integrity failures in the evaluation pipeline that can render quality reports untrustworthy.

## 19. Batch Evaluation Investigation Runbook

A runbook guides operators from symptom to the right telemetry and a safe remediation action.

### 19.1. Run Is Not Progressing

1. Open the run overview and check state and elapsed time.
2. Check pending, in-flight, and completed cases.
3. Check oldest queued item age and active workers.
4. If no workers are active, inspect scheduler and worker health.
5. If workers are active without progress, open batch/case traces.
6. Identify the stalled stage: retrieval, model, tool, judge, or persistence.
7. Pause dispatch or cancel per deadline/budget policy if needed.

### 19.2. Queue Growing While Workers Remain Active

Check worker utilization and stage durations. If model provider p95 latency or 429s are spiking, adding more workers can worsen the problem. Lower concurrency, respect rate limits, and check for retry amplification before scaling up.

### 19.3. Unexpected Cost Spike

1. Compare candidate, judge, and embedding costs.
2. Check input/output tokens per call.
3. Check context size, topK, and prompt version.
4. Check retry attempts and model fallbacks.
5. Check for duplicate events, results, or usage records.
6. Compare the pricing snapshot against the usage source.

Never fix aggregate cost by deleting usage records; fix deduplication or allocation logic and record a reconciliation entry.

### 19.4. Quality Score Drop

1. Confirm candidate and baseline used the same dataset, rubric, and evaluator.
2. Open the per-slice and per-case regression lists.
3. Inspect retrieved evidence and prompt/model versions.
4. Separate execution errors from quality verdicts.
5. Check judge calibration and invalid output rates.
6. Build a reproducer and add a regression case if new behavior is found.

### 19.5. Run Has Many Partial Failures

Check:

- Errors/timeouts by operation.
- Exhausted retries and worker lease expirations.
- Cases stuck in pending/unknown states.
- Queue redeliveries and duplicate claims.
- Persistence failures.
- Provider outages or rate limiting.

If coverage is insufficient, leave the decision as `INCONCLUSIVE`/`COMPLETED_WITH_ERRORS` per contract. Never extrapolate from passing cases to assume unexecuted cases would pass.

### 19.6. Worker Crash and Resume

1. Check whether the worker lease has expired.
2. Check checkpoints and result persistence.
3. Identify cases that already persisted final results.
4. Identify calls with unknown outcomes whose usage may have been billed.
5. Requeue only unfinished cases per policy.
6. Preserve the run fingerprint and consumed budget.
7. Check for duplicate results after resuming.

## 20. Privacy, Security, and Retention

Batch evaluation may store thousands of prompts, answers, retrieved documents, and tool results. Observability must obey data classification and retention policies.

### 20.1. Data That Must Not Be Written to Metrics, Traces, or Logs

- Raw user prompts/queries.
- Full model answers.
- Retrieved document contents.
- Raw tool arguments and tool results.
- API keys, bearer tokens, cookies, auth headers.
- SQL bind values or secrets inside exception messages.
- Customer identifiers or PII.

### 20.2. Use Allowlists and Opaque References

Record only approved attributes:

```text
ALLOWED:
  - evaluation.task.type
  - evaluation.operation
  - evaluation.execution.status
  - evaluation.quality.verdict
  - evaluation.attempt
  - app.ai.prompt.version (bounded policy)
  - gen_ai.request.model (approved alias)

PROTECTED / DO NOT EXPORT:
  - raw.prompt
  - raw.answer
  - retrieved.document.content
  - tool.arguments
  - tool.result
  - authorization
  - cookie
  - customer.email
```

This list is illustrative. Review it against your data classification, semantic conventions, and instrumentation libraries. New keys introduced by dependency upgrades should not be exported automatically without review.

### 20.3. Artifact References

When reviewers need to inspect case contents:

- Store artifacts in an access-controlled store.
- Put only an opaque artifact reference in the result record.
- Enforce authorization checks when opening an artifact.
- Set retention limits and audit access.
- Never embed long-lived signed URLs in traces or logs.

### 20.4. Trace Context and Metadata Are Not Authorization

Trace ID and run ID serve only for correlation. Never use them to grant access to artifacts, resume runs, or invoke tools. Every operation needs independent authorization.

### 20.5. Retention by Data Type

Apply differentiated retention windows:

- Aggregate metrics: longer retention for trend analysis.
- Traces: shorter retention, sampled per policy.
- Per-case result metadata: retained as needed for regression and audits.
- Raw prompts/answers/artifacts: shortest feasible retention with strict access control.

Do not retain raw payloads indefinitely just because they might be handy for debugging.

## 21. Hands-On Exercise: Instrumenting a Batch Evaluation Run

**Scenario:** An evaluation service runs a nightly dataset of 1,200 cases for a Spring AI policy assistant. The scheduler splits it into 30 batches of 40 cases each. Eight workers execute in parallel. Each case can invoke retrieval, the candidate model, a tool callback, and a judge. The team wants visibility into progress, latency, quality, and cost, plus safe resumption after worker crashes.

### Part A — Run Model and Events

1. Create a run manifest capturing dataset, prompt, model, index, rubric, and evaluator versions.
2. Generate opaque run/batch/case/attempt IDs.
3. Define run/case/attempt state machines.
4. Emit events on run/batch/case state transitions.
5. Use event IDs and sequences to deduplicate and handle out-of-order delivery.

### Part B — Metrics

1. Create counters for selected/completed/error/retry cases.
2. Create gauges for pending/in-flight/queue depth/active workers.
3. Create timers for queue wait, case duration, and stage durations.
4. Record tokens and cost across candidate, judge, embedding, and retries.
5. Keep run/batch/case IDs out of metric tags.
6. Build progress, worker, latency, quality, and cost dashboards.

### Part C — Tracing

1. Create short run-control spans.
2. Create batch-processing or case-level spans based on scale.
3. Inject W3C trace context into message headers.
4. Extract context at the worker and create consumer/process spans.
5. Instrument retrieval, generation, tools, judge, and persistence.
6. Attach run/batch/case metadata per privacy policy.

### Part D — Recovery and Aggregation

1. Persist case results before acknowledging messages.
2. Create checkpoints keyed by case and candidate fingerprint.
3. Separate transport, model, case, and batch retries.
4. Implement cooperative cancellation and preserve budget on resume.
5. Compute selected/executed/judged/completed denominators.
6. Aggregate per-slice scores and confidence.
7. Finalize only once all counts, leases, and messages are reconciled.

### Part E — Dashboards and Runbook

1. Configure alerts for progress stalled and queue backlog.
2. Configure alerts for provider 429/timeout and retries exhausted.
3. Configure alerts for budget burn rate and unknown usage.
4. Configure alerts for finalization invariant failures.
5. Simulate a worker crash mid-batch.
6. Resume the run and verify no duplicate results or reset budgets occur.
7. Verify canary sensitive values never appear in telemetry or artifacts.

### Self-Check Questions

**1. Why not create a single root span spanning an entire multi-hour run?**  
Because the trace grows too large, becomes difficult to export/query, and suffers from massive worker fan-out. Use run metadata alongside shorter batch/case traces and correlation IDs.

**2. Why must execution status and quality verdict be separated?**  
A judge can execute cleanly yet assign FAIL; a timeout or invalid judge output produces no valid verdict at all. The two carry completely different meanings.

**3. Can case ID be added as a metric tag for drill-down?**  
No, because cardinality scales with the number of cases. Use the result store, logs, or policy-approved trace attributes.

**4. What happens if a worker persists a result and crashes before acknowledging the message?**  
The message may be redelivered. An idempotency key and state version let the second worker detect the existing result and avoid creating duplicates.

**5. Why must consumed budget be preserved upon resume?**  
Because provider calls before the crash may already have been billed. Granting a full budget again could push the run over its cost cap.

**6. Does a timed-out case have a quality score of 0?**  
Not by default. A timeout has no verdict; missing/unknown is distinct from a judge scoring an answer 0.

**7. When is a run finalized?**  
Once batches, leases, and messages are reconciled, case counts and aggregates are persisted idempotently, and the final status accurately reflects partial failures and cancellations.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging only run started/finished | Cannot see which batch is stalled | Progress/queue metrics and case traces |
| One giant trace for the entire run | Oversized, long-running traces | Trace per batch/case, separate run metadata |
| Putting run/case IDs in metric tags | Cardinality explosion | Store IDs in result store, logs, or trace attributes |
| Treating quality FAIL as execution ERROR | Distorts reliability and quality rates | Keep two separate status fields |
| Counting only completed cases | Hides skipped/not-run/invalid cases | Separate selected/eligible/executed/judged/terminal |
| Counting evaluation outcomes from sampled traces | Skewed denominators | Use the result store as source of truth |
| Non-idempotent batch retries | Duplicate model calls/results/side effects | Checkpoints and idempotency keys |
| Acknowledging before persisting | Lost results on worker crash | Persist before acknowledging |
| Resetting full budget on resume | Cost exceeds cap | Durable consumed/reserved budget |
| Using exception messages as reason labels | High cardinality and privacy leaks | Standardized reason codes |
| Measuring only overall case duration | Hides queue/provider/judge bottlenecks | Per-stage timers |
| Tracking queue depth alone | Unknown how long batches waited | Oldest message age and queue wait |
| Assuming active worker means healthy | Workers may be stuck | Heartbeats, leases, case age, and progress |
| Using trace context for authorization | Access control vulnerability | Independent authorization checks |
| Logging raw prompts/answers in traces | Data leak | Allowlists and protected artifact references |
| Finalizing while active leases remain | Late results corrupt summaries | Finalization invariants and reconciliation |
| Coercing missing scores to 0 | Skews quality distributions | Explicit null/unknown/invalid semantics |
| Omitting candidate fingerprint | Run cannot be reproduced | Fingerprints and immutable manifests |

## 23. Key Takeaways

- **Batch observability** must provide visibility across run, batch, case, and attempt levels along with both operational state and quality.
- **Run status** does not equal quality verdict; execution outcome and quality verdict must remain separate.
- **The event model** captures lifecycle and state transitions; the result store is the canonical source for per-case results and aggregates.
- **Metrics** must cover progress, throughput, queues, workers, stage latency, reliability, quality, tokens, and cost.
- **Cardinality policies** keep run/batch/case/attempt IDs out of metric tags.
- **Tracing** should be scoped per batch or per case; run ID connects independent traces in the result store.
- **Context propagation** across queues requires injecting and extracting W3C trace context; span links fit complex fan-out/fan-in topologies.
- **Micrometer Observation** provides unified operation instrumentation for metrics and tracing in Spring Boot.
- **Checkpoints and idempotency** enable safe recovery after worker crashes without duplicate results or side effects.
- **Cancellation and deadlines** require cooperative handling and must not assume in-flight provider requests can always be aborted cleanly.
- **Aggregation** must preserve selected/eligible/executed/judged/completed denominators and break results down by slice.
- **Cost ledgers** separate candidate, judge, embedding, and retry usage, distinguish actual/estimated/unknown, and record pricing snapshots.
- **Dashboards and alerts** focus on stalled progress, queue backlogs, stage latencies, retry spikes, budget burn, and finalization integrity.
- **Privacy** requires allowlists, opaque references, access controls, and distinct retention windows for metrics, traces, results, and raw artifacts.

Observing batch evaluation pipelines gives teams visibility into run progress, stalled workers, latency-heavy stages, cost drivers across models and judges, and quality regressions by slice. When the run lifecycle, event model, metrics, traces, result store, and checkpoints share consistent semantics, batch evaluation becomes safely inspectable and resumable without sacrificing coverage accuracy, cost accounting, or sensitive data protection.
