# Correlating Evaluation Run ID with Request ID or Trace ID

## 1. Why Do We Need to Correlate IDs?

In a Spring AI application, a user request may generate an answer, retrieve documents, invoke tools, and later be scored asynchronously by an evaluator. A single evaluation run can contain hundreds or thousands of evaluation jobs. When an issue occurs, the operations team needs to trace from an anomalous verdict back to the request that produced the answer, the request's trace, the model/tool operations, and the corresponding evaluator execution.

If only a single ID is stored, investigations hit dead ends:

- Request ID helps locate a request in logs or the API gateway, but does not describe full distributed tracing relationships.
- Trace ID queries a distributed trace, but may not exist if the request was not instrumented or the trace was unsampled.
- Evaluation run ID groups a set of evaluation jobs by run, dataset, or experiment.
- Evaluation job ID identifies a specific scoring task for an answer/case/evaluator.
- Evaluation result ID identifies a persisted result record.

The lesson **“Correlating Evaluation Run ID with Request ID or Trace ID”** belongs to the **Custom Observability** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. This module covers evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; as well as tracking metrics, traces, cost, and latency to pinpoint causes of quality degradation across prompt, model, and pipeline versions.

The goal is to design end-to-end correlation from request to evaluation result—even when evaluators run via queues and separate workers—while preserving the exact semantics of each ID type.

## 2. Distinguishing Request ID, Trace ID, Evaluation Run ID, and Job ID

| ID | Scope | Created by | Used for |
| --- | --- | --- | --- |
| Request ID | One business/API request | API gateway or application | Log lookup, support, and request auditing |
| Trace ID | One distributed trace | Tracing SDK/instrumentation | Grouping spans belonging to the same trace |
| Span ID | One operation within a trace | Tracing SDK | Identifying parent/child spans |
| Evaluation Run ID | One evaluation execution spanning multiple cases/jobs | Evaluation orchestrator | Grouping results by experiment/batch |
| Evaluation Job ID | One specific scoring task | Evaluation orchestrator | Retries, leases, state, and idempotency |
| Evaluation Result ID | One result record | Result store/application | Identifying a committed result |
| Dataset Case ID | One case in a dataset | Dataset registry | Comparing the same input across runs |

These IDs are not interchangeable. A request might not spawn an evaluation job; an evaluation job can be re-run on an older answer; a run can span many requests and many jobs. One request can also spawn multiple traces if asynchronous operations split into separate traces.

Trace ID is not a business identifier. Do not use trace ID as the primary key for an evaluation result or as an idempotency key. Traces may be unsampled, altered across system boundaries, or expired under retention policies.

## 3. Relationship Model Between IDs

A common model:

```mermaid
flowchart TD
    ER["Evaluation Run ID"] --> EJ1["Evaluation Job A"]
    ER --> EJ2["Evaluation Job B"]
    ER --> EJ3["Evaluation Job C"]
    R1["Request ID A"] --> T1["Trace ID A"]
    R2["Request ID B"] --> T2["Trace ID B"]
    T1 --> A1["Generated answer A"]
    T2 --> A2["Generated answer B"]
    A1 --> EJ1
    A2 --> EJ2
    EJ1 --> RS1["Evaluation Result A"]
    EJ2 --> RS2["Evaluation Result B"]
    DS["Dataset Case ID"] --> EJ1
    DS2["Dataset Case ID"] --> EJ2
```

In this example, a run contains multiple jobs; each job references an answer produced by a request. Actual relationships should be stored via explicit foreign keys/references, never inferred from ID substrings or nearby timestamps.

If an answer is evaluated multiple times under different rubrics, multiple evaluation jobs can reference the same generation artifact. If a single request produces multiple answers, add a generation artifact ID or response ID to distinguish them.

## 4. Choosing a Correlation Contract Before Implementing

A correlation contract should answer:

1. Who generates the request ID, and are client-supplied IDs accepted?
2. Who generates the trace ID, and how is W3C Trace Context propagated?
3. Does an evaluation run start at an API, scheduler, or experiment orchestrator?
4. Does a job represent one case, one answer, or one evaluator?
5. On retry, is the job ID preserved or regenerated?
6. On rerun with a new rubric/model, how do run ID and job ID change?
7. Which metadata lives in the database, message headers, logs, and spans?
8. Which IDs are allowed to appear in metric labels?
9. How long are correlation metadata and trace data retained?
10. How are requests without a trace or with an unsampled trace handled?

Define the contract in code/schemas and tests. If every service invents its own header name or evaluation ID semantics, correlation breaks down.

## 5. Generating and Validating Request IDs

A request ID is typically created at the gateway or the first service receiving the request. If a client supplies an ID, never trust it blindly; enforce length limits, allowed character sets, and strip values that could cause log injection.

One option is to always generate an internal request ID and store any external correlation ID separately. For example:

- internal request ID: UUID generated by the service;
- client request reference: validated value, if required by business logic;
- trace ID: read from the tracing context after middleware processes traceparent.

Do not use request ID as trace ID. The two IDs have different purposes and lifecycles.

Minimal servlet filter example generating an internal request ID:

```java
import java.io.IOException;
import java.util.UUID;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class RequestCorrelationFilter extends OncePerRequestFilter {

    public static final String ATTRIBUTE = "app.request_id";
    public static final String HEADER = "X-Request-Id";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        request.setAttribute(ATTRIBUTE, requestId);
        response.setHeader(HEADER, requestId);
        chain.doFilter(request, response);
    }
}
```

This example always generates an internal ID for illustration. If your system must preserve a gateway request ID, validate and bound it clearly; avoid letting clients inject arbitrary strings into logs. For WebFlux, use a WebFilter and Reactor Context instead of a servlet filter.

## 6. Reading Trace ID from Tracing Context

Trace IDs are managed by the tracing SDK. In Spring Boot with Micrometer Tracing, you can read the current span via Tracer while inside the request context:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Component;

@Component
public class TraceContextReader {

    private final Tracer tracer;

    public TraceContextReader(Tracer tracer) {
        this.tracer = tracer;
    }

    public TraceReference currentReference() {
        Span span = tracer.currentSpan();
        if (span == null) {
            return TraceReference.empty();
        }

        return new TraceReference(
                span.context().traceId(),
                span.context().spanId());
    }
}
```

Example record:

```java
public record TraceReference(
        String traceId,
        String spanId) {

    public static TraceReference empty() {
        return new TraceReference(null, null);
    }
}
```

Exact APIs depend on the Micrometer Tracing bridge and Spring Boot version. When no current span exists, return an empty/null reference per your schema; never fabricate a fake trace ID. An unsampled request may still carry a trace context depending on the SDK, though the trace backend might not store that trace.

## 7. Creating Evaluation Run and Job IDs

An evaluation run ID should be generated by the orchestrator when starting a meaningful execution: for instance, running a specific dataset version against a specific rubric version. An evaluation job ID is generated for each independent task within the run.

A run manifest may contain:

- run ID;
- experiment ID;
- dataset ID/version/checksum;
- evaluator and rubric version;
- judge model profile/version;
- generation/retrieval version if the run evaluates end-to-end;
- started/completed timestamps;
- trigger (manual, schedule, CI, release gate);
- run status.

A job may contain:

- job ID;
- run ID;
- dataset case ID;
- generation artifact/answer ID;
- source request ID;
- source trace ID/span ID if available;
- evaluator identity;
- config snapshot/checksum;
- attempt count, status, and timestamps.

Do not create a new run ID for every retry. Retries belong to the same job; an intentional rerun creates a new job or run depending on experiment scope and should link back to the original run.

## 8. Designing Correlation Tables

A reference schema can separate run, job, and result:

```sql
CREATE TABLE evaluation_run (
    run_id UUID PRIMARY KEY,
    experiment_id VARCHAR(128),
    dataset_version VARCHAR(128) NOT NULL,
    rubric_version VARCHAR(64) NOT NULL,
    judge_profile VARCHAR(128),
    trigger_type VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ
);

CREATE TABLE evaluation_job (
    job_id UUID PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES evaluation_run(run_id),
    dataset_case_id VARCHAR(128),
    answer_id UUID,
    source_request_id VARCHAR(128),
    source_trace_id VARCHAR(32),
    source_span_id VARCHAR(16),
    evaluator_name VARCHAR(64) NOT NULL,
    config_snapshot_id VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE evaluation_result (
    result_id UUID PRIMARY KEY,
    job_id UUID NOT NULL UNIQUE REFERENCES evaluation_job(job_id),
    verdict VARCHAR(32) NOT NULL,
    score NUMERIC(8, 5),
    result_payload JSONB,
    committed_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_eval_job_run
    ON evaluation_job(run_id);

CREATE INDEX idx_eval_job_request
    ON evaluation_job(source_request_id);

CREATE INDEX idx_eval_job_trace
    ON evaluation_job(source_trace_id);
```

This is an illustrative schema; add indexes, retention, tenant boundaries, access policies, and migrations as needed. Trace ID length and format vary by tracing system; do not assume every trace backend uses the exact same data type if importing from multiple sources. Storing validated strings is often safest.

If a job evaluates multiple answers or multiple evaluators, use a separate join table instead of forcing everything onto a single source_request_id.

## 9. Correlation in Synchronous Flows

In a synchronous request, trace context is usually propagated automatically by framework instrumentation. The request span is the parent of child operations such as retrieval and ChatModel calls.

If an evaluator runs inline during the same request and is genuinely a child operation, it can continue the current trace context. However, synchronous evaluators increase request latency and must be designed deliberately.

Example custom Observation for a synchronous evaluation operation:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class EvaluationObservation {

    private final ObservationRegistry registry;

    public EvaluationObservation(ObservationRegistry registry) {
        this.registry = registry;
    }

    public <T> T observe(String evaluator, String runId,
                         java.util.concurrent.Callable<T> action)
            throws Exception {

        Observation observation = Observation
                .createNotStarted("app.ai.evaluation", registry)
                .lowCardinalityKeyValue("evaluator", evaluator)
                .highCardinalityKeyValue("evaluation.run_id", runId);

        observation.start();
        try (Observation.Scope scope = observation.openScope()) {
            return action.call();
        }
        finally {
            observation.stop();
        }
    }
}
```

This example illustrates attaching metadata to an Observation; verify the Micrometer API against your dependencies. Run ID is unique or low-repetition, so attach it only as high-cardinality trace/span metadata if searchability is needed; never use it as a metric tag. Start the Observation before opening the scope and always stop it in finally.

## 10. Correlating Across Asynchronous Boundaries

When a request has already returned a response and the evaluation job runs later, the request span may already be closed. A worker should not pretend that a job executing minutes later is still a synchronous child span of that request.

There are two common approaches:

1. **Propagate parent context:** suitable for short work dispatched directly where a valid parent-child relationship makes sense in the tracing model.
2. **Start a new trace and add a span link:** suitable for queued, delayed, or fan-in jobs; a span link preserves the link back to the source trace without keeping the completed parent span open.

For asynchronous evaluation workers, the second approach is usually cleaner semantically. The job still stores the source trace ID and request ID in business metadata; the worker starts a new trace and links to the source trace if the SDK supports span links.

Never hold onto a request's thread-local span and reuse it after the request ends. Context propagation must go through supported mechanisms such as message headers, Reactor Context, or an appropriate task decorator.

## 11. Propagating Correlation Metadata Through a Queue

When enqueuing a job, include the IDs in the payload or message headers. Example payload:

```json
{
  "evaluationRunId": "run-2026-11-27-001",
  "evaluationJobId": "job-00042",
  "datasetCaseId": "case-017",
  "answerId": "answer-91",
  "sourceRequestId": "req-8b0d",
  "sourceTraceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "sourceSpanId": "00f067aa0ba902b7",
  "configSnapshotId": "eval-config-v4"
}
```

W3C trace context such as traceparent/tracestate should be propagated via message headers using instrumentation/broker integrations. Business IDs such as run/job/request should be passed separately in schema-versioned message metadata or payloads.

Never stuff evaluationRunId into traceparent. W3C Trace Context has a strict format and semantics; malformed headers can cause tracing SDKs to drop context or break traces.

If a message is retried or redelivered, keep the same evaluationJobId and source correlation references. Each attempt can have its own attempt ID without minting a new job ID.

## 12. Using Span Links for Evaluation Workers

When a worker starts processing a job, it creates a new span. That span can be linked to the source span if both a valid trace ID and span ID are present.

Conceptually:

```text
worker_span = start_new_trace_span("evaluation.process")
worker_span.add_link(
    source_trace_id,
    source_span_id,
    attributes = {
        "evaluation.run_id": evaluation_run_id,
        "evaluation.job_id": evaluation_job_id
    }
)
```

This is pseudocode illustrating the relationship, not copy-pasteable Java API. Actual implementation depends on the OpenTelemetry API/SDK or tracing bridge in use. With OpenTelemetry Java, build a valid SpanContext and call addLink before starting the span; handle cases where the source context is missing or invalid.

Span links are useful when:
- a job starts after a queue wait;
- a batch job aggregates items from multiple requests;
- a worker runs independently of the request lifecycle;
- you do not want to keep a parent trace open for a long duration.

If an evaluation run aggregates many requests, you can link a run-level span to selected source traces or store the full mapping in the result store. Do not attach thousands of links to a single span if your backend handles large link lists poorly; keep detailed relationships in the database and link a representative subset when helpful.

## 13. Correlating One Evaluation Run Across Many Requests

A run can hold many jobs spanning many requests:

- a nightly evaluation run reading a golden dataset;
- a replay run scoring saved answers from past requests;
- a production sampling run scoring a fraction of live traffic;
- a release gate run comparing a candidate prompt/model against a baseline.

Therefore, never assign a single trace ID to an entire run. Run ID groups work at the business layer; each job preserves its own source trace and request ID.

If a run has no source request (for example, an offline golden dataset), leave source_request_id and source_trace_id null. You can create a separate run-level orchestration trace, but never invent fake request IDs.

## 14. Correlation in Streaming and Reactive Pipelines

In Spring WebFlux/Reactor, threads can switch between operators. ThreadLocal is not a reliable place to store correlation metadata in a reactive pipeline.

Use:
- Reactor Context to carry request correlation metadata across reactive chains;
- Micrometer Context Propagation when bridging ThreadLocal and reactive contexts;
- Spring Boot/Micrometer-supported instrumentation to propagate observation/tracing context;
- message headers when crossing a broker.

Do not build a custom static ThreadLocal and assume it survives publishOn/subscribeOn. On cancellation, make sure context and resources are cleaned up properly.

When a stream completes, create the evaluation job from the finished answer. If a stream is cancelled or fails upstream, record a stream status such as PARTIAL/INTERRUPTED and let policy decide whether partial output is evaluated. The job should retain request/trace correlation even if no verdict is produced.

## 15. Adding Correlation to Structured Logs

Structured logs should include helpful fields:

- timestamp;
- service name/version;
- environment;
- request ID;
- trace ID/span ID if present;
- evaluation run ID/job ID;
- evaluator/rubric/judge version;
- attempt number;
- status/error code.

Example log event:

```json
{
  "event": "evaluation.completed",
  "service": "spring-ai-evaluation",
  "request_id": "req-8b0d",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "evaluation_run_id": "run-2026-11-27-001",
  "evaluation_job_id": "job-00042",
  "rubric_version": "rag-rubric-v4",
  "attempt": 1,
  "status": "COMPLETED",
  "duration_ms": 842
}
```

The log example excludes prompts, answers, and context. If payload debugging is needed, use an access-controlled artifact reference with redaction. Do not promote full IDs to metric labels; structured logs are better suited for exact lookup.

## 16. Never Put Unique IDs into Metric Labels

Evaluation run ID, request ID, trace ID, span ID, job ID, and case ID typically have very high cardinality. Using them as Prometheus labels creates a new time series for every new value and consumes excessive backend memory and storage.

| Attribute | Metric label? | Trace/log/result store |
| --- | --- | --- |
| evaluator type | Yes, small value set | Yes |
| rubric version | Possibly, if version count is bounded | Yes |
| model profile | Possibly, if bounded | Yes |
| outcome/status | Yes | Yes |
| evaluation run ID | No | Yes |
| evaluation job ID | No | Yes |
| request ID | No | Yes |
| trace ID/span ID | No | Yes |
| dataset case ID | No | Yes |

Metrics should answer aggregate questions such as completed jobs by evaluator, rubric, and status. Exact lookups by ID belong in trace search, log queries, or database indexes.

## 17. Querying from Request to Evaluation Result

An investigation workflow can proceed in either direction:

**From request to result:**

1. Find the request ID in gateway or application logs.
2. Extract the trace ID/span ID and query the trace backend.
3. Find evaluation jobs matching source_request_id or source_trace_id.
4. Open the evaluation run and config snapshot.
5. Inspect attempt history, judge spans, and the result record.
6. Verify rubric, judge model, and dataset version.

**From result back to request:**

1. Open the result ID or job ID.
2. Read the run ID, source request ID, and source trace reference.
3. Query the trace backend if the trace is still retained.
4. Inspect generation/retrieval/tool spans.
5. Compare answer/context artifacts against the verdict.

Traces may expire before evaluation results do. Therefore, the database must retain request ID, trace ID, and version metadata long enough to preserve the link even after the trace backend purges old spans.

## 18. Correlation During Retries and Reruns

Retries and reruns must have clear semantics:

| Field | Retry of same job | Intentional rerun |
| --- | --- | --- |
| Evaluation run ID | Preserved | May stay if same experiment run, or new run if new experiment |
| Evaluation job ID | Preserved | New ID created |
| Attempt ID | New ID created | New ID created |
| Source request ID | Preserved | Preserved if re-scoring same answer |
| Source trace ID | Source reference preserved | Source reference preserved |
| Worker trace ID | Each attempt may have a new trace | New trace |
| Rubric/config snapshot | Preserved | May differ, must be recorded explicitly |

When rerunning a new rubric against an old answer, preserve the source request/trace references while creating a new job with the new config snapshot. If generation is also re-run, create a new answer ID and link the corresponding request and run.

Never reuse an evaluation job ID for a scoring pass with a different configuration, as doing so breaks idempotency and audit history.

## 19. Security and Trust Boundaries for Correlation Headers

Trace context and request IDs may arrive from clients or external services. Treat them as untrusted input until validated.

- Enforce length and character-set limits on request IDs.
- Disallow CR/LF or control characters in log fields.
- Never put tokens, emails, account numbers, or sensitive data into baggage.
- Consider ignoring trace headers from public clients and starting a fresh trace context at the trust boundary.
- Propagate trace context only across authorized internal services.
- Never let callers supply an arbitrary evaluation run ID to access another tenant's run.
- Enforce tenant ownership checks when looking up jobs/results by ID.
- Never treat trace ID or job ID as a credential; IDs do not replace authorization.
- Redact sensitive payloads from logs and span attributes.
- Apply separate retention policies for business metadata and trace data.

Correlation helps locate data; authorization determines who is permitted to read it.

## 20. Testing the Correlation Contract

Test across multiple boundaries:

| Test | Assertion |
| --- | --- |
| HTTP request | Internal request ID exists, plus trace context if tracing is enabled |
| Synchronous operation | Child span appears inside the request trace |
| Queue publish | Payload contains run/job/request references |
| Trace propagation | W3C traceparent is injected/extracted properly across the broker |
| Async worker | New worker span exists with source link/reference |
| Retry | Job ID/request reference preserved; attempt ID changes |
| Rerun | New job ID, source reference preserved, config snapshot may change |
| Unsampled request | Business correlation persists even if trace cannot be queried |
| Missing trace | No fake trace ID generated; job still processes |
| Tenant boundary | Result cannot be read by ID alone without authorization |
| Metrics | Request/run/job/trace IDs are not emitted as labels |

Integration tests should verify that the trace backend or test exporter actually receives the expected attributes and links, not merely that a header exists.

## 21. Dashboards and Alerts Around Correlation

Aggregate dashboards should focus on bounded-cardinality dimensions:

- evaluator;
- rubric version;
- judge model profile;
- environment;
- status;
- operation;
- deployment version.

Useful panels:

- active evaluation runs;
- job counts by status;
- completed/failed/unknown ratios;
- queue wait and evaluation duration;
- judge latency/error/retry rates;
- result commit failures;
- jobs missing a source request reference;
- rate of jobs missing a trace reference;
- trace freshness and sampling coverage.

Example application-defined metrics:

```promql
sum by (evaluator, status) (
  rate(app_ai_evaluation_jobs_total[5m])
)
```

```promql
sum(rate(app_ai_evaluation_jobs_missing_source_trace_total[5m]))
/
clamp_min(sum(rate(app_ai_evaluation_jobs_created_total[5m])), 1)
```

Metric names must be defined and registered in the application. A missing trace is not necessarily a bug if the request was unsampled or the run was offline; segment by source type and sampling policy before alerting.

## 22. Troubleshooting Missing Traces

An evaluation result with a request ID but no trace may be caused by:

- tracing disabled on the source service;
- sampler dropping the trace;
- trace exporter, Collector, or backend outage;
- trace exceeding its retention window;
- context not propagated across the queue;
- worker saving only the request ID and dropping the source trace reference;
- request originating offline or from a dataset.

Troubleshooting steps:

1. Check whether the result store holds source_request_id and source_trace_id.
2. Check sampling policies and trace flags.
3. Check exporter/Collector health and freshness at the time of the request.
4. Search structured logs for the request ID.
5. Inspect broker headers and context propagation.
6. Determine whether the trace was never created, dropped, or expired.
7. Document the root cause and fix instrumentation if it is a contract bug.

Never fabricate a fake trace retroactively just to fill a gap. You can create a new investigation trace and store a link/reference to the old request/job, clearly marked as a post-hoc investigation trace.

## 23. Step-by-Step Implementation Roadmap

1. **Define identifiers:** align on semantics and formats for request/run/job/result/case IDs.
2. **Update data model:** add correlation fields and appropriate indexes to the job/result store.
3. **Capture request context:** generate request IDs and read trace context at the boundary.
4. **Create run/job:** mint IDs in the orchestrator and persist manifest/config snapshots.
5. **Propagate to queue:** transmit business metadata and W3C trace headers separately.
6. **Instrument worker:** create worker spans, attach run/job attributes, and link to the source trace when appropriate.
7. **Log correlation:** configure structured logging with validated ID fields.
8. **Protect cardinality:** never emit unique IDs as metric labels.
9. **Build lookup path:** support two-way lookups across request ↔ job ↔ result ↔ trace.
10. **Test retries/reruns:** verify ID semantics and idempotency.
11. **Validate security:** enforce tenant authorization, redaction, and trust boundaries.
12. **Roll out:** deploy backward-compatible schemas, canary, and monitor the missing-correlation rate.

If existing tables already hold data, add nullable fields first, deploy compatible readers/writers, and backfill only from verified sources. Never guess a trace ID from a request ID or timestamp.

## 24. Practice Exercises

1. **Identifier semantics:** a nightly run evaluates 1,000 answers from 1,000 requests. How many run IDs, job IDs, and request IDs exist?
2. **Trace lifecycle:** why shouldn't a request span stay open for 20 minutes waiting for evaluation?
3. **Async link:** design a span link from an evaluation worker back to the source trace.
4. **Queue propagation:** identify the business fields and W3C trace headers that must be propagated.
5. **Retry:** which IDs must be preserved when retrying the same evaluation job?
6. **Rerun:** when scoring an old answer with a new rubric, which IDs should be newly created and which preserved?
7. **Unsampled trace:** investigate a request that has a request ID but no trace backend record.
8. **Cardinality:** why must evaluationRunId never be used as a Prometheus label?
9. **Security:** sanitize client-supplied request IDs to prevent log injection and cross-tenant lookups.
10. **Reactive context:** explain why a custom ThreadLocal can lose context when using Reactor.
11. **Database:** design indexes for lookups by run ID, request ID, and trace ID.
12. **Observability:** build a dashboard distinguishing jobs missing a trace due to sampling from jobs that lost context propagation.
13. **Partial streaming:** a stream is cancelled, yet an evaluation job is still created. Which metadata/status should be recorded?
14. **Trace retention:** a trace has expired while the result remains stored. Which references must still be retained?
15. **Contract test:** write a test proving correlation survives from the HTTP request across a broker to the result store.

## References

- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): ObservationRegistry, metrics, tracing, and context propagation.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/): Tracer, Span, baggage, and tracing bridges.
- [Spring Framework – Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): Observation API and instrumentation.
- [OpenTelemetry – Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating trace context across processes and services.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent and tracestate formats.
- [OpenTelemetry – Span Links](https://opentelemetry.io/docs/specs/otel/trace/api/#link): linking a span to another span context without creating a parent-child relationship.
- [OpenTelemetry – Messaging Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/messaging/): attributes and context propagation for messaging.
- [Prometheus – Metric and Label Naming](https://prometheus.io/docs/practices/naming/): cardinality and label design.

> **Implementation Note:** Field names, SQL schemas, `app.ai.*` metrics, and code examples are illustrative designs. Micrometer Tracing, Observation, and span-link APIs depend on your Spring Boot, Micrometer, OpenTelemetry bridge, and broker instrumentation versions. Verify against your actual dependencies, keep business IDs separate from trace context, test async propagation, and never use unique IDs as metric labels. This article is a correlation design guide, not the output of integration tests on a live system.
