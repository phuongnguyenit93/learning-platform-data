# Tracking Integration Errors, Latency, and State in Asynchronous Processing Flows

## 1. Why Do Asynchronous Workflows Need Observability?

In a learning platform, a course enrollment request may arrive over HTTP, save an `Enrollment`, write an event to an outbox, travel through a message broker, call a payment provider, and then update state via another consumer. The initial HTTP request may return before the entire workflow finishes. When a learner reports “I paid, but I don't see the course,” a single HTTP request log line is not enough to find the root cause.

Observability helps answer three questions:

- **What happened?** Structured logs and traces show which step ran, which dependency failed, and which requests/messages were involved.
- **How is the system performing?** Metrics show error rates, latency, queue age, consumer lag, and how many workflows are stuck.
- **What state is a specific workflow in?** Workflow state/read models show whether it completed, is retrying, is compensating, or needs human intervention.

In Clean Architecture, the Domain does not depend on logging SDKs, tracing SDKs, or monitoring vendors. The Application owns the workflow state and required business identifiers; adapters/workers instrument infrastructure calls, emit telemetry, and carry context across message boundaries.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish logs, metrics, traces, and business workflow state.
2. Propagate correlation, causation, and trace context across messages.
3. Measure queue age, processing latency, end-to-end duration, and consumer lag.
4. Design structured logs without exposing sensitive data.
5. Monitor retries, outboxes, dead-letter queues, and stuck workflows.
6. Set alerts based on SLOs and actionable conditions.
7. Test telemetry and traceability across adapters.

## 2. Distinguishing Logs, Metrics, Traces, and Workflow State

| Signal | Answers Question | Used For |
| --- | --- | --- |
| Log | What detailed event just occurred? | Investigating a single failure or workflow |
| Metric | How are aggregate numbers changing? | Dashboards, SLOs, and alerting |
| Trace | Which services/spans did an operation traverse? | Finding slow or failing dependencies in a journey |
| Workflow state | Which step has the business process reached? | Showing progress, retries, compensation, and operations |

Do not replace workflow state with logs. Logs can expire or be sampled; workflow state must be stored durably if the application needs to resume after restarts or answer progress queries.

For example: a trace shows the consumer timed out calling the payment provider; metrics show timeout rates rising; logs record the error code and attempt; workflow state shows the payment is `UNKNOWN` and requires reconciliation. Each signal solves a different part of the problem.

## 3. Designing Context to Connect Asynchronous Steps

A workflow can span multiple processes and separate traces. Distinguish these identifiers:

| Identifier | Scope |
| --- | --- |
| `traceId` | A single distributed trace; links spans within one propagated execution |
| `correlationId` | A business journey that must be searchable across multiple requests/messages |
| `causationId` | ID of the command/event that directly caused the current message |
| `workflowId` / `sagaId` | Identifier of the durable progress record |
| `eventId` / `messageId` | Identifier of a single message for deduplication |

These IDs do not replace one another. A workflow lasting several hours may generate multiple `traceId`s as workers process messages at different times, while keeping `correlationId` and `workflowId` stable.

Example envelope:

~~~ts
export type WorkflowMessage<T> = Readonly<{
  messageId: string;
  eventType: string;
  occurredAt: string;
  correlationId: string;
  causationId?: string;
  workflowId: string;
  traceparent?: string;
  data: T;
}>;
~~~

When creating the next command, keep `correlationId` and `workflowId`, set `causationId` to the `messageId` just processed, generate a new `messageId`, and propagate trace context using OpenTelemetry/W3C Trace Context propagation. If a batch processes multiple independent messages, consider separate spans or span links rather than forcing them into an artificial parent-child chain.

Do not include access tokens, session cookies, card information, or unnecessary personal data in the envelope. IDs aid traceability, yet log/trace access controls must still be enforced.

## 4. Measuring Latency at the Right Places

An asynchronous workflow has multiple types of latency:

| Metric | Calculation | Meaning |
| --- | --- | --- |
| Queue age | Time consumer starts minus time message was enqueued | How long the message waited |
| Processing latency | Time handler ends minus time handler starts | How long the consumer took to process |
| Dependency latency | Time external call ends minus time it starts | Where provider/database/broker is slow |
| End-to-end duration | Time workflow reaches terminal state minus start time | How long the user had to wait |
| Consumer lag | Distance between consumer position and latest stream/partition position | Whether consumers keep up with message rate |

Do not use one generic `latency` metric for everything. High queue age with low processing latency usually points to insufficient workers or a backlog; high processing latency can come from a slow handler or dependency. High end-to-end duration can be caused by retries/backoff even when each individual attempt is fast.

Track histograms and percentiles such as p50, p95, and p99 instead of only looking at averages. Averages can mask a small group of workflows stalled for a very long time. Define clear units, buckets, and time windows.

## 5. Structured Logs for Each Step

Logs should be records with stable fields, not just free-form text sentences. Example:

~~~json
{
  "level": "error",
  "event": "workflow.step.failed",
  "workflow_type": "course_registration",
  "workflow_id": "wf-8d21",
  "correlation_id": "corr-51a2",
  "step": "capture_payment",
  "dependency": "payment_provider",
  "attempt": 2,
  "error_code": "PROVIDER_TIMEOUT",
  "duration_ms": 1800
}
~~~

Useful fields:

- workflow type, workflow ID, and correlation ID.
- step, dependency, outcome, and attempt.
- standardized error code, duration, and timestamp.
- `traceId`/`spanId` if the logger integrates with tracing context.

Log start/completion only at milestones with diagnostic value. Avoid logging the full payload on every retry; excessive logging both raises costs and increases data-exposure risk. Do not log tokens, passwords, payment details, emails, or full request bodies without a clear reason and protection policy.

### 5.1. Logger Is an Adapter Detail

The Application can emit business events or update workflow state. Logging SDKs and JSON formatting belong to adapters. A worker decorator can attach context and log before/after the handler without injecting a logger into every Domain Entity.

~~~ts
export interface StructuredLogger {
  info(event: string, fields: Record<string, unknown>): void;
  error(event: string, fields: Record<string, unknown>): void;
}

type SafeIntegrationCode =
  | "PROVIDER_TIMEOUT"
  | "PROVIDER_UNAVAILABLE"
  | "INVALID_PROVIDER_RESPONSE";

export class IntegrationError extends Error {
  constructor(readonly code: SafeIntegrationCode, message: string) {
    super(message);
  }
}

function toSafeErrorCode(error: unknown): string {
  if (error instanceof IntegrationError) return error.code;
  return "UNEXPECTED_INTEGRATION_ERROR";
}

function safeLog(write: () => void): void {
  try {
    write();
  } catch {
    // Telemetry failure must not replace the workflow result/error.
  }
}

export async function runWorkflowStep<T>(
  logger: StructuredLogger,
  context: {
    workflowId: string;
    correlationId: string;
    workflowType: string;
  },
  step: string,
  action: () => Promise<T>,
): Promise<T> {
  const startedAt = performance.now();
  safeLog(() => logger.info("workflow.step.started", {
    ...context, step,
  }));

  try {
    const result = await action();
    safeLog(() => logger.info("workflow.step.completed", {
      ...context,
      step,
      durationMs: performance.now() - startedAt,
    }));
    return result;
  } catch (error) {
    safeLog(() => logger.error("workflow.step.failed", {
      ...context,
      step,
      durationMs: performance.now() - startedAt,
      errorCode: toSafeErrorCode(error),
    }));
    throw error;
  }
}
~~~

This is an illustrative decorator at the worker/adapter layer. `toSafeErrorCode` maps errors to controlled codes; do not log arbitrary provider messages directly because they may contain sensitive data. `safeLog` prevents logger failures from masking business results. Use a monotonic clock such as `performance.now()` to measure duration, as wall clocks can be adjusted mid-execution.

## 6. Tracing Across Message Brokers and External Dependencies

A useful distributed trace shows the relationship across producer, broker, and consumer:

~~~mermaid
sequenceDiagram
  participant API as HTTP Adapter
  participant APP as Application
  participant DB as Database / Outbox
  participant W as Outbox Worker
  participant B as Broker
  participant C as Consumer
  participant P as Payment Provider
  API->>APP: Register request
  APP->>DB: Save state + outbox
  DB-->>APP: Commit
  W->>DB: Claim outbox message
  W->>B: Publish with trace context
  B->>C: Deliver message
  C->>P: Capture payment
  P-->>C: Result / timeout
  C->>DB: Save workflow result
~~~

The producer should inject trace context into message headers/envelopes; the consumer extracts context before creating a processing span. With a transactional outbox, capture propagation headers in the request's context when creating the outbox row and store them alongside the row; later, the dispatcher publishes those stored headers. If the dispatcher injects its own current context instead, the trace starts at the worker and loses its link to the request that created the event. With OpenTelemetry, use the propagation API rather than manually concatenating `traceId` strings. Keep `correlationId` separate for business searches even when a trace splits into multiple traces due to delays or schedulers.

Example context inject/extract in an adapter:

~~~ts
import {
  context,
  propagation,
  ROOT_CONTEXT,
  trace,
  SpanStatusCode,
} from "@opentelemetry/api";

const tracer = trace.getTracer("registration-worker");

export function createMessageHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  propagation.inject(context.active(), headers);
  return headers;
}

export async function processWithTrace<T>(
  headers: Record<string, string>,
  workflow: { workflowId: string; step: string },
  handler: () => Promise<T>,
): Promise<T> {
  const extracted = propagation.extract(ROOT_CONTEXT, headers);
  return context.with(extracted, () =>
    tracer.startActiveSpan("message.process", async (span) => {
      span.setAttribute("app.workflow.id", workflow.workflowId);
      span.setAttribute("app.workflow.step", workflow.step);
      try {
        return await handler();
      } catch (error) {
        span.recordException(
          error instanceof Error ? error : new Error("Unknown failure"),
        );
        span.setStatus({ code: SpanStatusCode.ERROR });
        throw error;
      } finally {
        span.end();
      }
    }),
  );
}
~~~

Place instrumentation inside message adapters/workers. If a broker has its own header structure, a mapper adapts the carrier to and from those headers. For batch processing, consider span links per message rather than chaining independent messages into an artificial parent-child sequence.

Spans should have names and attributes with reasonable cardinality, such as workflow type, step, dependency, and outcome. Workflow ID and message ID can be trace/log attributes for investigating a single case, but do not use them as metric labels because their values are virtually unbounded.

## 7. Metrics for Integration Failures and Backlogs

A pragmatic metric set can include:

| Metric | Type | Unit | Suggested Labels |
| --- | --- | --- | --- |
| `workflow.started` | Counter | `{count}` | `workflow_type` |
| `workflow.completed` | Counter | `{count}` | `workflow_type`, `outcome` |
| `workflow.step.failures` | Counter | `{count}` | `workflow_type`, `step`, `dependency`, `error_class` |
| `workflow.step.duration` | Histogram | `ms` | `workflow_type`, `step`, `dependency` |
| `workflow.duration` | Histogram | `ms` | `workflow_type`, `outcome` |
| `message.queue.age` | Histogram | `ms` | `queue` |
| `outbox.pending` | Gauge | `{message}` | `outbox` |
| `outbox.oldest.pending.age` | Gauge | `ms` | `outbox` |
| `consumer.dlq.messages` | Gauge | `{message}` | `consumer` |
| `workflow.active` | Gauge | `{workflow}` | `workflow_type`, `status` |

Labels must have a finite set of values. Do not add `workflowId`, `correlationId`, `userId`, `email`, or `messageId` as labels; high cardinality can overload the metrics system and drive up costs. Those IDs fit better in access-controlled logs or traces.

### 7.1. Measuring Queue Age and Processing Latency

~~~ts
import { metrics } from "@opentelemetry/api";

const meter = metrics.getMeter("registration-worker");
const queueAge = meter.createHistogram("message.queue.age", {
  unit: "ms",
});
const processingDuration = meter.createHistogram(
  "message.processing.duration",
  { unit: "ms" },
);

export function recordQueueAge(
  histogram: {
    record(value: number, attributes: { queue: string }): void;
  },
  message: { enqueuedAt: number; queue: string },
  nowEpochMs: number,
): void {
  histogram.record(
    Math.max(0, nowEpochMs - message.enqueuedAt),
    { queue: message.queue },
  );
}

export async function consume(
  message: { enqueuedAt: number; queue: string },
  handler: () => Promise<void>,
): Promise<void> {
  recordQueueAge(queueAge, message, Date.now());

  const startedAt = performance.now();
  try {
    await handler();
  } finally {
    processingDuration.record(
      performance.now() - startedAt,
      { queue: message.queue },
    );
  }
}
~~~

In real code, `enqueuedAt` must use an agreed timestamp unit; clocks across machines can drift, so queue age is an approximate measure. When a broker exposes its own consumer lag metric, collect that native metric rather than inferring it from timestamps if offset/partition semantics matter.

### 7.2. Testing the Queue-Age Metric

~~~ts
import { it, expect, vi } from "vitest";
import { recordQueueAge } from
  "../src/adapters/messaging/workflow-metrics";

it("records queue age with bounded labels and without message ID", () => {
  const histogram = { record: vi.fn() };
  const message = {
    messageId: "msg-private-1",
    enqueuedAt: 1_000,
    queue: "registration",
  };

  recordQueueAge(histogram, message, 4_500);

  expect(histogram.record).toHaveBeenCalledWith(
    3_500,
    { queue: "registration" },
  );
  expect(JSON.stringify(histogram.record.mock.calls))
    .not.toContain(message.messageId);
});
~~~

This test verifies the measurement and label cardinality at the instrumentation boundary. An integration test with the OpenTelemetry SDK/exporter can confirm the histogram is actually exported with the configured name, unit, and attributes.

## 8. Monitoring Stuck Workflows, Retries, and Dead Letters

A workflow may stop producing new exceptions yet still fail to progress. For example, `COMPENSATING` remains unchanged for hours because the refund provider never responds. You must monitor state age and the timestamp of the last step transition.

Operational indicators:

- Workflow count by status: `RUNNING`, `COMPENSATING`, `COMPLETED`, `REQUIRES_ATTENTION`.
- Age of active workflows and age of the current step.
- Retry count by step/dependency and next retry timestamp.
- Outbox pending count and age of the oldest pending row.
- Consumer lag, queue depth, and oldest message age.
- Dead-letter count/age and replay count.

A dead-letter queue (DLQ) is not the end of the problem. Every message entering a DLQ needs error classification, attempt history, correlation ID, an owner, and a replay/resolution procedure. Replays must preserve idempotency semantics; do not replay a payment command with a new key.

### 8.1. Business State Is the Source of Truth

Dashboards can display workflow progress from a durable table/read model:

~~~ts
export type WorkflowProgress = Readonly<{
  workflowId: string;
  workflowType: "course_registration";
  status:
    | "RUNNING"
    | "COMPENSATING"
    | "COMPLETED"
    | "COMPENSATED"
    | "REQUIRES_ATTENTION";
  currentStep: string;
  attempt: number;
  lastTransitionAt: string;
  nextRetryAt?: string;
  publicMessageCode: string;
}>;
~~~

Metrics tell you how many workflows are stuck; state records tell you which workflow and which step. Public APIs return only fields permitted for learners; operator views can expose more detailed error codes and provider references.

## 9. Designing SLOs and Actionable Alerts

Set SLOs around user experience or business commitments, not only individual service uptime. Examples:

- Percentage of registration workflows reaching a terminal state within the committed deadline.
- p95 end-to-end duration of the confirmation step.
- Payment step error rate after excluding business declines.
- Maximum age of unpublished outbox messages.
- Number of workflows in `REQUIRES_ATTENTION` exceeding an operational threshold.

Distinguish expected business rejections (e.g., payment declined) from system errors (timeout, unavailable, invalid schema). Combining both into one failure rate triggers false alerts when users enter invalid payment details.

An alert should include:

1. Clear condition and time window.
2. Impact severity and affected service/workflow.
3. Dashboard or log/trace query for investigation.
4. Next action and owning person/team.

Example alert conditions: oldest outbox age continuously exceeds SLO; DLQ grows; payment timeout rate spikes abnormally; `COMPENSATING` workflow passes deadline. Do not alert solely because a single message enters a retry queue if retrying is normal behavior within budget.

## 10. Protecting Data and Telemetry Cost

Observability may retain data longer than the original request. Before logging a field, ask whether it is needed for investigation and who is allowed to view it:

- Do not log credentials, tokens, cookies, secrets, or payment data.
- Minimize PII; prefer pseudonymous IDs or controlled references.
- Standardize error codes; avoid storing raw provider responses.
- Restrict retention and read permissions for logs/traces.
- Sample traces according to policy; retain error or slow traces as configured.
- Do not use high-cardinality labels in metrics.

Sampling reduces cost but can drop normal traces. Metrics must still remain complete for measuring rates and SLOs; logs/traces can be sampled by policy. For failed workflows needing investigation, store the correlation ID and workflow state to find remaining evidence.

## 11. Testing Observability

Do not check merely that the application “writes logs.” Verify that required signals appear at the right times, preserve context across messages, and do not leak data.

| Test | Evidence |
| --- | --- |
| Wrapper unit test | Success records duration; failure logs error code and rethrows original error |
| Context propagation test | Correlation/causation/workflow IDs are forwarded to the next command |
| Instrumentation integration | Consumer creates a span and marks `ERROR` when dependency fails |
| Metrics test | Failure increments counter with bounded labels; no personal IDs used as labels |
| Workflow monitoring test | Overdue states are detected and escalated to alerts |
| Redaction test | Logs/traces contain no forbidden tokens or PII |

### 11.1. Unit Test for Logs and Errors

~~~ts
import { it, expect, vi } from "vitest";
import {
  IntegrationError,
  runWorkflowStep,
} from "../src/adapters/observability/workflow-step-logger";

it("logs safe error code and rethrows original error", async () => {
  const logger = {
    info: vi.fn(),
    error: vi.fn(),
  };
  const failure = new IntegrationError(
    "PROVIDER_TIMEOUT",
    "provider response contained private data",
  );
  const action = vi.fn().mockRejectedValue(failure);

  await expect(runWorkflowStep(
    logger,
    {
      workflowId: "wf-8d21",
      correlationId: "corr-51a2",
      workflowType: "course_registration",
    },
    "capture_payment",
    action,
  )).rejects.toBe(failure);

  expect(logger.error).toHaveBeenCalledWith(
    "workflow.step.failed",
    expect.objectContaining({
      workflowId: "wf-8d21",
      step: "capture_payment",
      errorCode: "PROVIDER_TIMEOUT",
    }),
  );
  const serialized = JSON.stringify(logger.error.mock.calls);
  expect(serialized).not.toContain("private data");
});
~~~

The test verifies that the logger does not write the raw message and that the original error still reaches the retry/error policy.

### 11.2. Context Propagation Test

~~~ts
// src/application/create-release-seat-command.ts
type CausalContext = {
  messageId: string;
  correlationId: string;
  workflowId: string;
};

export function createReleaseSeatCommand(
  current: CausalContext,
  nextMessageId: string,
) {
  return {
    messageId: nextMessageId,
    eventType: "ReleaseSeat",
    correlationId: current.correlationId,
    workflowId: current.workflowId,
    causationId: current.messageId,
  };
}
~~~

Factory test:

~~~ts
import { it, expect } from "vitest";
import { createReleaseSeatCommand } from
  "../src/application/create-release-seat-command";

it("preserves correlation and workflow ID when creating next command", () => {
  const current = {
    messageId: "msg-10",
    correlationId: "corr-51a2",
    workflowId: "wf-8d21",
  };

  const next = createReleaseSeatCommand(current, "msg-11");

  expect(next.correlationId).toBe("corr-51a2");
  expect(next.workflowId).toBe("wf-8d21");
  expect(next.causationId).toBe("msg-10");
  expect(next.messageId).not.toBe("msg-10");
});
~~~

This tests an Application message factory. Broker integration tests must verify that trace context is injected into headers and extracted at the consumer; unit tests do not prove real propagation configuration.

## 12. Common Mistakes

- **Logging only at the HTTP request:** loses track of the workflow once the message is enqueued.
- **Using `correlationId` as `traceId`:** a long-running journey can consist of multiple traces.
- **Putting `workflowId` in metric labels:** creates high cardinality.
- **Measuring only handler duration:** hides how long the message waited in the queue.
- **Watching only queue depth:** does not show how long the oldest message has been waiting.
- **Treating retry/DLQ as business state:** hides whether the workflow completed or needs compensation.
- **Logging raw exceptions/provider payloads:** can leak sensitive data.
- **Alerting on every business decline:** creates noise and drowns out real incident signals.
- **Storing only logs without workflow state:** makes it impossible to resume or report progress after a restart.
- **Pulling monitoring SDKs into the Domain:** couples business policy to infrastructure.

## 13. Implementation Checklist

- [ ] Every workflow has stable `workflowId` and `correlationId`.
- [ ] Messages have `messageId`; `causationId` is set for direct causal links.
- [ ] Trace context is propagated across the broker per standards.
- [ ] Logs are structured with standardized error codes and no extra secrets/PII.
- [ ] Metrics measure failure rate, queue age, processing latency, and end-to-end duration.
- [ ] Metric labels have bounded cardinality.
- [ ] Outbox pending, consumer lag, retries, and DLQ are monitored.
- [ ] Workflow state is persisted durably with `lastTransitionAt`/`nextRetryAt`.
- [ ] Dashboards distinguish business rejections from integration errors.
- [ ] Alerts are tied to SLOs, with an owner and runbook guidance.
- [ ] Tests cover logging, context propagation, metrics, state age, and redaction.
- [ ] Domain does not depend on logging/tracing vendors or SDKs.

## 14. Practice Exercise

A course registration workflow consists of an HTTP request, an outbox worker, a payment consumer, and an `Enrollment` updater. During an incident, the team only sees a “request accepted” log and cannot tell whether payment was captured.

**Requirements:**

1. Design an envelope carrying `messageId`, `correlationId`, `causationId`, `workflowId`, and trace context.
2. Define log fields for each step start, success, failure, and retry.
3. Select metrics to distinguish queue age, processing latency, provider latency, and end-to-end duration.
4. Design a dashboard for workflow state, outbox pending, consumer lag, and DLQ.
5. Propose alerts when payment timeouts spike and when `COMPENSATING` workflows exceed their deadline.
6. Identify sensitive fields to redact and metric labels to avoid.
7. Write a unit test proving failures are logged with a safe error code while still being thrown.
8. Write a test ensuring correlation/workflow IDs are preserved when emitting the next command.
9. Propose an integration test verifying trace context across the broker.

**Self-assessment hints:** given a `workflowId`, an operator should be able to locate related logs/traces and read the current durable state. Dashboards must distinguish backlog, slow handlers, failing dependencies, and stalled workflows. Metrics contain no individual IDs; logs/traces contain no secrets.

## 15. Summary

Monitoring asynchronous workflows requires combining **logs, metrics, traces, and durable business workflow state**. `correlationId` and `workflowId` connect steps of a journey; trace context links spans across processes; metrics reveal trends and SLOs; workflow state shows how far a specific process has progressed.

Measure queue age, processing latency, dependency latency, and end-to-end duration separately; monitor outbox, retries, consumer lag, and DLQ; define alerts with clear thresholds, owners, and actions. Keep observability SDKs in adapters, protect sensitive data, and test context propagation and redaction so the system remains easy to investigate while honoring Clean Architecture's Dependency Rule.
