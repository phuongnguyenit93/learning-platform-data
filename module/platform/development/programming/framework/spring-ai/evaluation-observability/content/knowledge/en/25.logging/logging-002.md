# Logging Business Events, Configuration, and Actionable Errors

An evaluation run of a Spring AI application finishes with 12 failed cases. The dashboard only shows that the error rate increased, while the logs record generic lines like “Request failed” or “Invalid response”. The on-call operator does not know which cases were affected, whether the error occurred during retrieval or the model call, whether it can be retried or requires a configuration fix, or who needs to handle it next.

A solid logging system needs to record three distinct categories of meaningful information: **business events** describing application state and decisions; **configuration events** explaining which settings the system is running with and how those settings change; and **actionable error events** indicating what broke, the severity of impact, and what next step should be taken.

With Spring AI, these three categories help link evaluation results to prompt/model/pipeline versions, track configuration activations, explain tool authorizations, classify provider errors, and route alerts to the right owners. Logs must be structured and include correlation IDs, without becoming a place to store raw prompts, secrets, or full user payloads.

This lesson belongs to the **SPRING_AI_EVALUATION_OBSERVABILITY** module. It focuses on event contract design, recording business lifecycles, effective configuration, error taxonomy, retry semantics, outbox patterns, Spring Boot/SLF4J, and testing. Examples use Java and Spring in a provider-neutral way; property names and event schemas are sample application conventions, not mandatory Spring AI APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between business events, diagnostic logs, configuration events, audit events, metrics, and traces.
2. Design an event envelope with event ID, schema version, timestamp, producer, and correlation metadata.
3. Record business state transitions for evaluation runs, cases, prompt rollouts, and tool operations.
4. Distinguish logs for observability from events that must be persisted durably and emitted to consumers.
5. Use a transactional outbox to prevent losing business events when transactions commit.
6. Record startup configuration and configuration changes without leaking secrets.
7. Distinguish desired configuration from the effective configuration actually running.
8. Build an error taxonomy with severity, stage, retry disposition, and operator action.
9. Classify transient, permanent, quota, authorization, timeout, and unknown outcome errors.
10. Design safe logs using SLF4J, Logback, and allowlisted fields.
11. Link events with run/case/attempt, trace ID, span ID, and evidence references.
12. Test event schemas, redaction, outbox idempotency, and error classification.
13. Establish an investigation workflow that leads from logs to concrete remediation actions.

## 2. Four Event Categories to Distinguish

The word “event” is often used for many kinds of data. Without distinguishing their purpose, teams easily misuse logs as message queues, metrics as business history, or treat quality failures as technical errors.

| Type | Purpose | Example | Appropriate Storage |
| --- | --- | --- | --- |
| Diagnostic log | Explain an internal operation | Vector search took 120 ms | Log backend |
| Business event | Record a business fact that occurred | Evaluation run completed | Event store/outbox or domain event pipeline |
| Configuration event | Record configuration loaded/changed | Prompt release v8 activated | Audit/config event store and structured log |
| Error event | Record an incident and how to handle it | Provider returned 429, retryable after 2 seconds | Structured log, error stream, or incident system |
| Audit event | Prove a sensitive/controlled action | Authorized user approved prompt release | Audit store with separate permissions and retention |

Metrics and traces are two other telemetry types:

- Metrics aggregate counts, rates, histograms, or statuses over time.
- Traces describe which operations and spans a request passed through.
- Events/logs record a specific occurrence and metadata for investigation.

### 2.1. Business Events vs. Log Messages

A business event describes a fact that occurred in the domain, such as EvaluationRunCompleted. Consumers can use it to update reports, send notifications, or trigger the next step.

A log message like “Finished evaluation run” is merely diagnostic information. It may be sampled, expire per retention, or be lost if the log collector fails. Do not use log messages as integration contracts between services.

### 2.2. Error Events Are Not Always Business Events

A case with a FAIL verdict is a valid evaluation result. A tool authorization DENY can be proper security behavior. A provider timeout is a technical failure. These three scenarios should not be collapsed into a single ERROR event.

Separate outcomes by meaning:

- execution outcome: whether the operation completed.
- business outcome: what business state was reached.
- quality verdict: AI content PASS/FAIL/NOT_EVALUATED.
- security decision: ALLOW/DENY.
- technical failure: system or dependency error.

## 3. Unified Event Envelope

Every event should share a common envelope so consumers know who produced it, when it occurred, which flow it belongs to, and which schema version to parse it with.

| Field | Type | Meaning |
| --- | --- | --- |
| eventId | UUID/ULID | Unique identifier of the event |
| eventName | string | Stable event name |
| eventVersion | integer | Schema version |
| occurredAt | timestamp UTC | When the event actually occurred |
| recordedAt | timestamp UTC | When the system persisted it |
| producer | string | Service/component emitting the event |
| environment | string | Runtime environment |
| subjectType | string | Related aggregate/entity type |
| subjectId | string | ID of the aggregate/entity |
| runId/caseId/attemptId | string | Business correlation if applicable |
| traceId/spanId | string | Distributed tracing context if available |
| causationId | string | Event/command that directly caused this event |
| correlationId | string | Groups messages within the same workflow |
| payload | object | Allowlisted business data |

Envelope example:

~~~json
{
  "eventId": "01JVB8K8M4Y7W8N1",
  "eventName": "evaluation.run.completed",
  "eventVersion": 1,
  "occurredAt": "2026-05-18T10:30:00Z",
  "recordedAt": "2026-05-18T10:30:00.018Z",
  "producer": "evaluation-service",
  "environment": "staging",
  "subjectType": "EvaluationRun",
  "subjectId": "support-eval-v5",
  "correlationId": "workflow-81",
  "causationId": "evaluation-command-81",
  "traceId": "actual-trace-id",
  "spanId": "actual-span-id",
  "payload": {
    "status": "COMPLETED",
    "selectedCases": 100,
    "completedCases": 100,
    "reportRef": "artifact://reports/support-eval-v5"
  }
}
~~~

Values are illustrative. Not every event requires every field. The schema may allow trace IDs to be absent if tracing is disabled or the event is emitted outside a request context. Do not fabricate trace IDs to fill fields.

### 3.1. occurredAt and recordedAt

occurredAt captures when the domain event happened; recordedAt captures when the event was written to a store or broker. The two timestamps can differ if the outbox dispatcher runs with delay or an event is replayed.

Use UTC timestamps and synchronize clocks across nodes. If ordering within an aggregate matters, use aggregate sequence/version numbers; do not rely solely on timestamps because clock skew and concurrency can invert order.

### 3.2. eventId and Idempotency

eventId must remain stable when the same outbox record is republished. Consumers use eventId for deduplication. If a producer creates a new event for the same business transition, a new eventId makes sense; a command/operation idempotency key is a separate concept.

### 3.3. Event Version

Adding backward-compatible optional fields usually does not require bumping the major event version if the contract permits. Changing types, altering semantics, or removing required fields are breaking changes; create a new version and plan consumer migration.

Never keep an old version while silently changing the meaning of status or timestamps.

## 4. Naming Business Events After Facts That Occurred

Event names should describe facts that have happened, typically using past tense or forms like completed/activated/denied. Avoid vague names like process, update, or doAction.

Examples for an evaluation system:

| Event name | Fact Recorded |
| --- | --- |
| evaluation.run.started | A run has started |
| evaluation.case.started | A case attempt has started |
| evaluation.case.completed | Case execution has finished |
| evaluation.verdict.recorded | An evaluator verdict has been saved |
| evaluation.report.published | Report artifact has been published |
| prompt.version.activated | A new prompt version has been activated |
| model.route.changed | Model routing policy has changed |
| tool.authorization.denied | A tool operation was denied |
| tool.operation.reconciled | An unknown outcome has been reconciled |
| evaluation.run.cancelled | Run was cancelled |

### 4.1. Do Not Record Intent as Fact

evaluation.run.started is emitted only after the run is created and transitioned into the started state per the domain contract. evaluation.report.published is emitted only after the report artifact has been persisted and made accessible per policy.

If an operation has only been requested but not executed yet, use a command/request event or a request-received log. Never emit a completed event before the transaction or side effect finishes.

### 4.2. Minimal Event Payload

A business event should only contain data consumers need. For example, evaluation.verdict.recorded needs run/case/attempt IDs, metric name, status, rubric version, judge version, and permitted evidence refs. There is no need to embed full prompts, answers, or context in broker messages.

### 4.3. A New Verdict Does Not Overwrite an Old Verdict

If the judge/rubric changes and an answer is re-scored, create a new evaluation ID and verdict event. Event history must retain the previous verdict to explain previously published reports.

## 5. Event Flow in a Spring AI Application

An evaluation pipeline can simultaneously produce diagnostic logs, metrics, traces, evidence artifacts, and business events.

~~~mermaid
flowchart TD
    A["Evaluation command"] --> B["Run service"]
    B --> C["Case / attempt processing"]
    C --> D["Spring AI: retrieval, model, tools"]
    D --> E["Evaluator + verdict"]
    E --> F["Report persistence"]
    B --> G["Transaction + outbox row"]
    E --> G
    F --> G
    G --> H["Outbox dispatcher"]
    H --> I["Event broker / consumers"]
    C --> J["Structured diagnostic logs"]
    D --> J
    E --> J
    D --> K["Metrics + traces"]
    D --> L["Evidence store"]
    I --> M["Reporting / notification / workflow"]
~~~

This diagram illustrates the logical architecture. A simple application might not need a broker yet; an outbox/event store still helps separate durable business history from diagnostic logs.

### 5.1. Diagnostic Logs Can Be Best-Effort

Logs like “retrieval completed in 46 ms” serve investigation. If the log collector temporarily misses a record, the business transaction can still succeed. Metrics/traces also have their own export pipelines and sampling.

### 5.2. Business Events Need Contracted Durability

If consumers must know which runs completed, events must not be lost simply because a log sink is down. Write the event in the same transaction as the state change, typically via a transactional outbox. If an event is just an unimportant local UI notification, an in-memory Spring application event may suffice; clearly define the guarantee.

## 6. Key Business Events in an Evaluation Workflow

### 6.1. Run Lifecycle

Run events typically include:

- evaluation.run.created
- evaluation.run.started
- evaluation.run.paused
- evaluation.run.resumed
- evaluation.run.completed
- evaluation.run.failed
- evaluation.run.cancelled

Payloads should contain run ID, suite/dataset snapshot, run type, selected case count, initiator/service actor, started/ended timestamps, outcome, and report ref when available.

Do not include the entire dataset in the event. Use an immutable dataset snapshot reference/version.

### 6.2. Case Lifecycle

A case may be retried multiple times. Events must distinguish case ID from attempt ID:

~~~json
{
  "eventId": "event-case-017",
  "eventName": "evaluation.case.completed",
  "eventVersion": 1,
  "subjectType": "EvaluationCase",
  "subjectId": "POLICY-017",
  "correlationId": "support-eval-v5",
  "payload": {
    "runId": "support-eval-v5",
    "caseId": "POLICY-017",
    "attemptId": "POLICY-017-attempt-2",
    "executionStatus": "COMPLETED",
    "qualityStatus": "FAIL",
    "durationMs": 1430,
    "verdictRef": "artifact://verdicts/verdict-17"
  }
}
~~~

Case execution completed with quality FAIL is a valid state. Do not emit evaluation.case.failed merely because the answer content did not satisfy the rubric.

### 6.3. Prompt/Model Rollout

When a prompt version or model routing changes, record:

- Old and new versions (or fingerprints).
- Target environment/tenant/scope.
- User or service initiating the change.
- Approval/change request reference if any.
- Effective timestamp.
- Validation/activation result.
- Rollback event if the change is reverted.

Do not put raw prompts in the event. Use prompt artifact ref/digest, access policy, and version.

### 6.4. Tool Operation

Tool calling can produce side effects. Business events should record operation ID, tool name/schema version, authorization decision, idempotency reference, backend result status, and reconciliation state. Sensitive arguments must be redacted or stored in a secure evidence store.

## 7. Spring ApplicationEventPublisher and Limits of In-Memory Events

Spring provides ApplicationEventPublisher for a component to publish application events to listeners within the same application context.

Example:

~~~java
import java.time.Instant;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public record EvaluationRunCompleted(
        String runId,
        String reportRef,
        int completedCases,
        Instant occurredAt) {}

@Service
public class EvaluationRunService {

    private final ApplicationEventPublisher publisher;

    public EvaluationRunService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Transactional
    public void markCompleted(
            String runId,
            String reportRef,
            int completedCases) {

        // Persist run state and report before announcing completion.
        publisher.publishEvent(new EvaluationRunCompleted(
                runId,
                reportRef,
                completedCases,
                Instant.now()));
    }
}
~~~

This is a simple local event example. ApplicationEventPublisher does not create a durable queue, guarantee delivery to consumers in other services, or provide replay after a process crash.

### 7.1. Transaction-Bound Listeners

If a listener needs to run after a transaction commits, you can use @TransactionalEventListener with phase AFTER_COMMIT. This avoids running the listener before the transaction commits, but an in-memory event can still be lost if the process stops after commit before the listener executes.

Example listener that only updates a projection after the service transaction commits:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class EvaluationProjectionListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onRunCompleted(EvaluationRunCompleted event) {
        // Update a local projection; use an outbox for durable cross-service delivery.
        updateProjection(event.runId(), event.reportRef());
    }

    private void updateProjection(String runId, String reportRef) {
        // Projection persistence is application-specific.
    }
}
~~~

For critical events, a transactional outbox is the more durable choice.

### 7.2. Do Not Perform Heavy Side Effects Inside a Transaction

Do not call providers, send emails, or issue long HTTP requests inside a database transaction just to emit events. Long-running transactions hold locks/connections and may roll back the DB after an external side effect has already succeeded.

Persist business state + outbox record in a short transaction; have the dispatcher publish after commit.

## 8. Transactional Outbox: Never Lose Events After Commit

The dual-write problem occurs when a service both commits to a database and publishes a message to a broker:

1. DB commit succeeds.
2. Process crashes before publishing.
3. Consumers never receive the event even though state changed.

Reversing the order has issues too: a successful publish followed by a DB rollback emits an event for a state that does not exist.

A transactional outbox writes business state and the event record in the same database transaction. A dispatcher reads the outbox and publishes after commit.

~~~mermaid
sequenceDiagram
    participant S as Evaluation Service
    participant DB as Database
    participant O as Outbox Dispatcher
    participant B as Broker
    participant C as Consumer
    S->>DB: Update run state + insert outbox row
    DB-->>S: Commit both atomically
    O->>DB: Claim pending outbox row
    DB-->>O: Event payload + eventId
    O->>B: Publish event
    B-->>O: Broker acknowledgement
    O->>DB: Mark row published
    B->>C: Deliver event (possibly more than once)
    C->>C: Deduplicate by eventId
~~~

### 8.1. Suggested Outbox Table

~~~sql
CREATE TABLE event_outbox (
    event_id          VARCHAR(64) PRIMARY KEY,
    event_name        VARCHAR(160) NOT NULL,
    event_version     INTEGER NOT NULL,
    aggregate_type    VARCHAR(80) NOT NULL,
    aggregate_id      VARCHAR(160) NOT NULL,
    aggregate_version BIGINT,
    occurred_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    payload_json      TEXT NOT NULL,
    publish_status    VARCHAR(24) NOT NULL,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMP WITH TIME ZONE,
    created_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    published_at      TIMESTAMP WITH TIME ZONE
);

CREATE INDEX idx_outbox_pending
    ON event_outbox (publish_status, next_attempt_at, created_at);
~~~

Schema is illustrative. With PostgreSQL you can use JSONB; choose an appropriate type for other databases. Do not put secrets or raw prompts into payload_json.

### 8.2. At-Least-Once Publishing and Idempotent Consumers

An outbox dispatcher may publish successfully and crash before marking the row PUBLISHED. On restart, it publishes again. Therefore, an outbox typically provides at-least-once delivery; consumers must deduplicate by eventId or handle messages idempotently.

Do not claim exactly-once merely because a transaction is used. End-to-end exactly-once depends on the broker, consumer transactions, and side effects; idempotency is usually still required.

### 8.3. Ordering by Aggregate

If event order matters, store an aggregate version/sequence and ensure the dispatcher/consumer processes events in order within the same aggregate. Do not assume multiple concurrent polling workers preserve ordering automatically.

### 8.4. Retention and Cleanup

Only delete outbox rows that are published and past retention per policy. Retain enough metadata for reconciliation and replay if business requirements demand it. Event stores, broker retention, and audit stores may have different retention periods.

## 9. Logging Startup Configuration and Effective Configuration

A Spring AI application may pull configuration from application.yaml, profiles, environment variables, command-line args, secret managers, or config servers. Effective values are typically the result of precedence across property sources.

To investigate an older run, you must know the **effective configuration** when the run started, not just the default configuration file in the repository.

### 9.1. Which Configuration Should Be Recorded?

For an AI pipeline, useful fields typically include:

| Group | Metadata to Record |
| --- | --- |
| Application | build/commit ID, Spring Boot/Spring AI versions |
| Model | provider, requested/resolved model ID, operation |
| Generation | temperature, max output tokens, response format |
| Prompt | template version/digest, system instruction version |
| Retrieval | VectorStore/index/corpus version, top-k, filter version |
| Embedding | embedding model/version, dimensions if known |
| Tool | tool schema version, authorization policy version |
| Evaluation | rubric, judge model/prompt version, aggregation policy |
| Runtime | timeout, retry policy, concurrency/queue limits |

Not every field needs to be logged on every request. Record a versioned startup/config snapshot, then link runs to the snapshot ID. When configuration changes, emit a new event.

### 9.2. Desired Config vs. Effective Config

- Desired config: values declared in deployment manifests, config repositories, or control planes.
- Effective config: values the application actually binds and uses after precedence, validation, defaulting, and runtime overrides.

For example, the desired model is chat-model-stable, but the provider adapter resolves to a different revision. Record both requested and resolved if the provider exposes it. If no resolved revision is available, record status NOT_EXPOSED.

### 9.3. Do Not Dump the Entire Environment

Spring Environment can contain passwords, API keys, bearer tokens, database URLs, proxy credentials, and secret references. Do not log all property sources or /actuator/env/configprops output to regular logs.

Use a typed configuration snapshot with an allowlist of safe fields. For secrets, record only the logical secret name/version/reference if policy allows; never log secret values.

## 10. Configuration Fingerprints and Snapshots

A config snapshot identifies which configuration a run used. A fingerprint can be computed from selected, canonicalized fields.

Example:

~~~json
{
  "configSnapshotId": "cfg-support-v5-20260518",
  "configSchemaVersion": 2,
  "effectiveAt": "2026-05-18T10:00:00Z",
  "sourceSummary": [
    "application-defaults",
    "staging-profile",
    "deployment-environment"
  ],
  "fingerprint": "sha256:...",
  "ai": {
    "provider": "example-provider",
    "requestedModel": "chat-model-stable",
    "promptVersion": "support-prompt-v7",
    "temperature": 0,
    "maxOutputTokens": 800,
    "corpusVersion": "policy-v3",
    "retrievalTopK": 5,
    "rubricVersion": "support-rubric-v3"
  },
  "secrets": {
    "providerCredential": {
      "reference": "secret://ai/provider-credential",
      "version": "rotation-42",
      "valueCaptured": false
    }
  }
}
~~~

### 10.1. Fingerprints Do Not Replace Snapshots

Fingerprints allow quick comparisons but cannot reconstruct configuration. Store the snapshot or an immutable reference to the snapshot; the fingerprint is merely a supplementary check/lookup aid.

### 10.2. Canonicalization

Before hashing, serialize fields in a deterministic order with deterministic encoding and strip volatile metadata that is not part of config identity. Record the canonicalization version. Never hash a Map with non-deterministic iteration order and expect a stable digest.

### 10.3. Do Not Hash Secrets Directly to Form Fingerprints

Hashing an API key or password can create an oracle to test secret guesses. Exclude secret values from snapshots/fingerprints. If tracking credential rotation is needed, store the secret reference/version issued by the secret manager, not a digest of the secret.

## 11. Java: Typed Configuration Properties and Startup Events

The example uses an application-owned configuration prefix for illustration. The app.ai.* prefix below is a sample application convention, not a default Spring AI property name.

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.ai")
public record AiRuntimeProperties(
        @NotBlank String provider,
        @NotBlank String model,
        @NotBlank String promptVersion,
        @Min(1) @Max(4096) int maxOutputTokens,
        @Min(0) @Max(2) double temperature,
        @NotBlank String corpusVersion,
        @Min(1) @Max(50) int retrievalTopK,
        @NotBlank String rubricVersion) {}
~~~

Register properties via @ConfigurationPropertiesScan or @EnableConfigurationProperties according to your application structure.

### 11.1. Logging the Startup Snapshot

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class AiConfigurationStartupLogger {

    private static final Logger log =
            LoggerFactory.getLogger(AiConfigurationStartupLogger.class);

    private final AiRuntimeProperties properties;

    public AiConfigurationStartupLogger(AiRuntimeProperties properties) {
        this.properties = properties;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void logEffectiveConfiguration() {
        log.atInfo()
                .addKeyValue("event.name", "ai.configuration.loaded")
                .addKeyValue("event.version", 1)
                .addKeyValue("ai.provider", properties.provider())
                .addKeyValue("ai.model.requested", properties.model())
                .addKeyValue("prompt.version", properties.promptVersion())
                .addKeyValue("ai.max_output_tokens",
                        properties.maxOutputTokens())
                .addKeyValue("ai.temperature", properties.temperature())
                .addKeyValue("rag.corpus.version", properties.corpusVersion())
                .addKeyValue("rag.top_k", properties.retrievalTopK())
                .addKeyValue("evaluation.rubric.version",
                        properties.rubricVersion())
                .log("Effective AI configuration loaded");
    }
}
~~~

This snippet logs only allowlisted values from typed properties. It does not access the full Environment and logs no credentials. With multiple model routes/tenants, snapshots should be created per configuration scope and configSnapshotId attached to runs.

### 11.2. Validation Must Occur Before Serving Traffic

If a model ID, timeout, or top-k is invalid, the application should fail startup or reject activation instead of running with wrong implicit defaults. The configuration loaded event should only be logged after configuration is validated and the application is ready.

## 12. Logging Runtime Configuration Changes

Some systems support dynamic refresh or model routing changes without restarting. In that case, log who/what/when/scope and the apply result.

Config change event example:

~~~json
{
  "eventId": "config-change-71",
  "eventName": "ai.configuration.changed",
  "eventVersion": 1,
  "occurredAt": "2026-05-18T12:00:00Z",
  "producer": "configuration-service",
  "payload": {
    "changeId": "change-71",
    "actorRef": "service:release-controller",
    "environment": "staging",
    "scope": "support-assistant",
    "configSnapshotBefore": "cfg-v7",
    "configSnapshotAfter": "cfg-v8",
    "changedKeys": [
      "app.ai.model",
      "app.ai.prompt-version"
    ],
    "approvalRef": "change-request-71",
    "applyStatus": "APPLIED"
  }
}
~~~

### 12.1. Log Only Allowlisted Changed Keys

Do not dump old/new values for every property. Some fields may be secrets or sensitive data. For safe values, old/new values may be logged; for secrets, log a reference/version or just “rotated”.

### 12.2. Distinguish Requested, Validated, and Applied

- REQUESTED: change submitted to the system.
- VALIDATED: schema/policy checks passed.
- APPLIED: runtime is actively using the new configuration.
- REJECTED: validation/policy rejected the change.
- ROLLED_BACK: reverted to a previous snapshot.

Do not emit APPLIED when merely writing a config file or calling a refresh endpoint.

### 12.3. Config Refresh Must Be Versioned

Each config snapshot gets a new ID/fingerprint. An evaluation run records configSnapshotId at start; cases within the same run must follow a consistent policy. If mid-run dynamic changes are allowed, record the snapshot per attempt and mark the run as no longer single-config.

### 12.4. Rollback Is a Separate Event

A rollback does not erase the previous change event. Record who rolled back, from which snapshot to which snapshot, reason code, and activation result. An immutable history helps investigate post-deployment regressions.

## 13. Configuration Events in Spring AI

Configuration changes can directly impact quality and cost.

| Change | Impact to Observe |
| --- | --- |
| Model/provider route | Answer quality, latency, token pricing, rate limit |
| Prompt template | Relevance, instruction following, format |
| Temperature/max tokens | Variance, truncation, cost |
| Corpus/index snapshot | Recall, freshness, groundedness |
| Embedding model/chunking | Retrieval quality, vector compatibility |
| Top-k/filter/reranker | Context size, relevance, latency |
| Tool schema | Tool selection, argument validity |
| Authorization policy | ALLOW/DENY, access control |
| Rubric/judge prompt | Score distribution, evaluator consistency |
| Retry/timeout | Error rate, latency, duplicate side effects |

### 13.1. Run-Level vs. Attempt-Level Snapshots

A run-level snapshot suffices when configuration is immutable throughout the run. If runtime permits per-tenant routing or mid-run config refresh, record snapshot IDs at the attempt level so every result has accurate provenance.

### 13.2. Model Alias vs. Resolved Revision

Store the requested model ID and the resolved model ID if the provider supplies it. If the provider only exposes an alias, clearly record the resolution status. Never assume a stable alias always points to the same implementation.

### 13.3. Do Not Treat Config Files as the Sole Source of Truth

Environment variables, command-line args, remote config, and secret managers can override files. Record a source summary or property origin for allowlisted fields while avoiding dumping the entire environment.

## 14. Designing Actionable Errors

A useful error log contains more than an exception. On-call operators need to know:

- At which stage did the error occur?
- Which service/case/attempt is affected?
- What is the standardized error code?
- Is it retryable? If so, when and under what conditions?
- Are there side effects with unknown status?
- What does the operator need to do?
- Which person/team owns the issue?
- Is there a runbook/incident reference?
- Has the error been handled, retried, reconciled, or is it still open?

An error event might use this schema:

~~~json
{
  "eventName": "ai.operation.failed",
  "eventVersion": 1,
  "error": {
    "code": "AI_PROVIDER_RATE_LIMITED",
    "category": "DEPENDENCY",
    "severity": "WARN",
    "stage": "MODEL_CALL",
    "retryDisposition": "AFTER_RETRY_AFTER",
    "retryable": true,
    "safeMessage": "Provider rate limit reached",
    "operatorAction": "Wait for the retry window and inspect provider quota",
    "owner": "ai-platform"
  },
  "context": {
    "runId": "support-eval-v5",
    "caseId": "POLICY-017",
    "attemptId": "POLICY-017-attempt-1",
    "modelCallId": "model-call-8f31"
  },
  "retry": {
    "attemptNumber": 1,
    "retryAfterMs": 2000,
    "budgetRemaining": 2
  },
  "traceId": "actual-trace-id"
}
~~~

### 14.1. Error Codes Must Be Stable

Do not use exception messages as error codes. Messages can change across SDK versions, contain dynamic values, or vary by locale. Error codes belong to the application contract, such as AI_PROVIDER_RATE_LIMITED or AI_EVIDENCE_PERSISTENCE_FAILED.

### 14.2. Severity Differs from Retryability

A WARN error can still be retryable. An ERROR may not be retryable. Severity expresses operational impact; retry disposition expresses technical action.

### 14.3. Operator Actions Must Be Specific

Avoid messages like “Please investigate”. A better action is “Check provider quota; if Retry-After is still active, keep case in retry-pending status”. Actions must be grounded in the classified error without giving dangerous instructions or unnecessary privilege changes.

## 15. Error Taxonomy for Spring AI

An application taxonomy might include these categories:

| Error code | Category | Retry disposition | Action |
| --- | --- | --- | --- |
| AI_INPUT_INVALID | INPUT | NEVER | Fix dataset/request schema |
| AI_CONFIGURATION_INVALID | CONFIGURATION | NEVER | Fix config and revalidate |
| AI_AUTHENTICATION_FAILED | SECURITY/CONFIG | NEVER | Check credential reference/rotation |
| AI_PERMISSION_DENIED | SECURITY | NEVER | Verify policy and scope |
| AI_PROVIDER_RATE_LIMITED | DEPENDENCY | AFTER_RETRY_AFTER | Respect Retry-After/quota |
| AI_PROVIDER_UNAVAILABLE | DEPENDENCY | IF_IDEMPOTENT | Retry with budget/backoff |
| AI_PROVIDER_TIMEOUT | DEPENDENCY | RECONCILE_FIRST or IF_IDEMPOTENT | Check unknown outcome |
| AI_PROVIDER_QUOTA_EXCEEDED | QUOTA | NEVER or DEFER | Check billing/quota window |
| AI_RESPONSE_MALFORMED | OUTPUT | POLICY_DEPENDENT | Check schema/model response |
| AI_RETRIEVAL_EMPTY | BUSINESS/QUALITY | NEVER by default | Check query/corpus/filter |
| AI_VECTOR_STORE_UNAVAILABLE | DEPENDENCY | IF_IDEMPOTENT | Check VectorStore/service |
| AI_TOOL_ARGUMENT_INVALID | TOOL/INPUT | NEVER or model-correction flow | Check schema/tool prompt |
| AI_TOOL_AUTHORIZATION_DENIED | SECURITY | NEVER | Check permissions per policy |
| AI_TOOL_UNKNOWN_OUTCOME | TOOL/DEPENDENCY | RECONCILE_FIRST | Reconcile operation ID |
| AI_EVALUATOR_TIMEOUT | EVALUATION | IF_IDEMPOTENT | Retry judge within budget |
| AI_EVIDENCE_PERSISTENCE_FAILED | PERSISTENCE | POLICY_DEPENDENT | Do not publish report missing evidence |
| AI_RUN_CANCELLED | CONTROL | NEVER | Keep cancelled status |

Codes are service examples. Empty retrieval is typically a business result to evaluate, not a dependency exception. A query may be valid yet find no documents.

## 16. Retry Disposition and Unknown Outcomes

Not every exception can be retried. Safe retries consider transience, idempotency, deadlines, budgets, and side effects.

| Disposition | Meaning | Example |
| --- | --- | --- |
| NEVER | Do not retry automatically | Invalid input, 401/403 |
| IF_IDEMPOTENT | Retry if operation is safe to repeat | Read-only model call, vector search |
| AFTER_RETRY_AFTER | Wait until provider permits | HTTP 429 |
| RECONCILE_FIRST | Reconcile state before retrying | Order-creation tool timed out |
| DEFER | Move to later queue/schedule | Quota resets after a time window |

### 16.1. A Timeout Does Not Prove the Operation Failed

If a client times out after sending a tool request, the backend may have committed the side effect. Retrying immediately could create duplicate orders/refunds. Record UNKNOWN_OUTCOME, operation ID, and idempotency reference; perform reconciliation first.

### 16.2. Provider Retry-After

When a provider returns Retry-After, honor the header after parsing/validating it. If the delay exceeds the deadline or retry budget, transition to deferred/exhausted status and record an operator action.

If a 429 provider response omits Retry-After, the retry coordinator can use a configured backoff policy; never assume a 0 delay.

### 16.3. Retry Budget and Deadline

Log attempt number, maximum attempts, budget remaining, next eligible time, and total elapsed time. Do not retry simply because an exception is a RuntimeException. Error classifiers need provider-specific adapters to accurately classify status codes and exception wrappers.

### 16.4. Log an Error at the Proper Boundary

Lower layers can add context and rethrow; every layer does not need to log the same stack trace. Emit the complete event at the boundary responsible for deciding retry/fail/return. If lower layers log at debug, avoid duplicate ERROR events.

## 17. Java: Strongly Typed Failure Model

~~~java
import java.time.Duration;
import java.util.Objects;

public enum RetryDisposition {
    NEVER,
    IF_IDEMPOTENT,
    AFTER_RETRY_AFTER,
    RECONCILE_FIRST,
    DEFER
}

public enum FailureSeverity {
    INFO,
    WARN,
    ERROR,
    CRITICAL
}

public record AiFailure(
        String code,
        String category,
        FailureSeverity severity,
        String stage,
        RetryDisposition retryDisposition,
        String safeMessage,
        String operatorAction,
        String owner,
        Duration retryAfter,
        boolean customerVisible) {

    public AiFailure {
        Objects.requireNonNull(code);
        Objects.requireNonNull(category);
        Objects.requireNonNull(severity);
        Objects.requireNonNull(stage);
        Objects.requireNonNull(retryDisposition);
        Objects.requireNonNull(safeMessage);
        Objects.requireNonNull(operatorAction);

        if (retryAfter != null && retryAfter.isNegative()) {
            throw new IllegalArgumentException(
                    "retryAfter must not be negative");
        }
    }
}
~~~

The record does not hold raw exception messages or request payloads. The original exception can stay in memory for handling, while building events/logs requires explicitly selecting safe fields.

### 17.1. Provider Adapter Classifies Errors

Do not let the domain layer depend directly on every provider SDK. Create an adapter that normalizes response metadata:

~~~java
public record ProviderFailureDetails(
        Integer httpStatus,
        String providerCode,
        boolean requestMayHaveReachedProvider,
        boolean operationHasSideEffect,
        String retryAfterHeader) {}
~~~

The adapter extracts metadata from SDK exceptions, normalizes headers, and strips secrets. The domain classifier uses this data to determine disposition.

~~~java
import java.time.Duration;

public final class ProviderFailureClassifier {

    public AiFailure classify(ProviderFailureDetails details) {
        Integer status = details.httpStatus();

        if (status == null) {
            return new AiFailure(
                    "AI_PROVIDER_FAILURE_UNKNOWN",
                    "DEPENDENCY",
                    FailureSeverity.ERROR,
                    "MODEL_CALL",
                    details.operationHasSideEffect()
                            && details.requestMayHaveReachedProvider()
                            ? RetryDisposition.RECONCILE_FIRST
                            : RetryDisposition.IF_IDEMPOTENT,
                    "Provider request failed without a known status",
                    "Inspect provider diagnostics and request correlation",
                    "ai-platform",
                    null,
                    false);
        }

        if (status == 429) {
            return new AiFailure(
                    "AI_PROVIDER_RATE_LIMITED",
                    "DEPENDENCY",
                    FailureSeverity.WARN,
                    "MODEL_CALL",
                    RetryDisposition.AFTER_RETRY_AFTER,
                    "Provider rate limit reached",
                    "Respect Retry-After and inspect provider quota",
                    "ai-platform",
                    parseRetryAfter(details.retryAfterHeader()),
                    false);
        }

        if (status >= 500) {
            return new AiFailure(
                    "AI_PROVIDER_UNAVAILABLE",
                    "DEPENDENCY",
                    FailureSeverity.ERROR,
                    "MODEL_CALL",
                    details.operationHasSideEffect()
                            && details.requestMayHaveReachedProvider()
                            ? RetryDisposition.RECONCILE_FIRST
                            : RetryDisposition.IF_IDEMPOTENT,
                    "Provider service is temporarily unavailable",
                    "Check provider status and retry budget",
                    "ai-platform",
                    null,
                    false);
        }

        if (status == 401 || status == 403) {
            return new AiFailure(
                    "AI_AUTHENTICATION_OR_PERMISSION_FAILED",
                    "SECURITY",
                    FailureSeverity.ERROR,
                    "MODEL_CALL",
                    RetryDisposition.NEVER,
                    "Provider rejected authentication or permission",
                    "Verify credential reference and provider access policy",
                    "platform-security",
                    null,
                    false);
        }

        if (status >= 400) {
            return new AiFailure(
                    "AI_PROVIDER_REQUEST_REJECTED",
                    "INPUT_OR_CONFIGURATION",
                    FailureSeverity.ERROR,
                    "MODEL_CALL",
                    RetryDisposition.NEVER,
                    "Provider rejected the request",
                    "Inspect sanitized request metadata and model parameters",
                    "ai-platform",
                    null,
                    false);
        }

        return new AiFailure(
                "AI_PROVIDER_FAILURE_UNCLASSIFIED",
                "DEPENDENCY",
                FailureSeverity.ERROR,
                "MODEL_CALL",
                RetryDisposition.NEVER,
                "Provider failure could not be classified",
                "Review provider adapter and sanitized diagnostics",
                "ai-platform",
                null,
                false);
    }

    private Duration parseRetryAfter(String value) {
        if (value == null || value.isBlank()) return null;

        try {
            long seconds = Long.parseLong(value.trim());
            if (seconds < 0 || seconds > 3600) return null;
            return Duration.ofSeconds(seconds);
        } catch (NumberFormatException ignored) {
            // HTTP-date form should be parsed by a dedicated adapter.
            return null;
        }
    }
}
~~~

The example only illustrates numeric seconds for Retry-After. HTTP also allows HTTP-date format; a real adapter should support both, account for clock skew, and cap delays by deadline/budget. Do not use this classifier in place of provider-specific error mapping.

The two public enums and record in the example should live in separate Java files in a real project. The classifier only parses integer seconds for Retry-After to keep the example concise; a production adapter must support HTTP-date format as well.

## 18. Structured Logging for Actionable Errors

The SLF4J 2.x fluent API supports key-value fields. Log events should include sanitized error code, stage, retry disposition, and operator action.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AiFailureLogger {

    private static final Logger log =
            LoggerFactory.getLogger(AiFailureLogger.class);

    public void logFailure(
            AiFailure failure,
            String runId,
            String caseId,
            String attemptId,
            int attemptNumber,
            int budgetRemaining) {

        var builder = log.atLevel(toSlf4jLevel(failure.severity()))
                .addKeyValue("event.name", "ai.operation.failed")
                .addKeyValue("event.version", 1)
                .addKeyValue("error.code", failure.code())
                .addKeyValue("error.category", failure.category())
                .addKeyValue("error.stage", failure.stage())
                .addKeyValue("error.retry_disposition",
                        failure.retryDisposition().name())
                .addKeyValue("error.safe_message", failure.safeMessage())
                .addKeyValue("error.operator_action",
                        failure.operatorAction())
                .addKeyValue("error.owner", failure.owner())
                .addKeyValue("run.id", runId)
                .addKeyValue("case.id", caseId)
                .addKeyValue("attempt.id", attemptId)
                .addKeyValue("attempt.number", attemptNumber)
                .addKeyValue("retry.budget_remaining", budgetRemaining);

        if (failure.retryAfter() != null) {
            builder.addKeyValue(
                    "retry.after_ms",
                    failure.retryAfter().toMillis());
        }

        builder.log("AI operation failed");
    }

    private org.slf4j.event.Level toSlf4jLevel(
            FailureSeverity severity) {
        return switch (severity) {
            case INFO -> org.slf4j.event.Level.INFO;
            case WARN -> org.slf4j.event.Level.WARN;
            case ERROR, CRITICAL -> org.slf4j.event.Level.ERROR;
        };
    }
}
~~~

This example does not pass raw exceptions to the logger. If stack traces are needed to debug unexpected exceptions, use an appropriately restricted sink and a sanitizer checking exception messages/causes. Do not log API headers, request bodies, or secrets.

### 18.1. One Event, One Decision

Emit one event when the classifier and retry coordinator have made a decision. If the same exception is logged at the HTTP client, service, controller, and global handler, one failure can generate four alerts. Layers may enrich context, but only the boundary responsible for handling should emit the primary actionable error event.

### 18.2. User-Facing Messages vs. Operator Actions

Users may only need to know “The request could not be completed right now; please try again later.” Operators need to know “Provider returned 429; wait for Retry-After, inspect quota and retry budget.” Never return stack traces or internal hostnames to users.

## 19. Configuration Errors and Validation Failures

Configuration errors usually surface at startup or during refresh. They must point out the property key/scope and remediation without exposing secret values.

Example:

~~~json
{
  "eventName": "ai.configuration.rejected",
  "eventVersion": 1,
  "payload": {
    "configChangeId": "change-91",
    "configSnapshotCandidate": "cfg-v9-candidate",
    "validationStatus": "REJECTED",
    "errorCode": "AI_CONFIGURATION_INVALID",
    "invalidKeys": [
      "app.ai.retrieval-top-k",
      "app.ai.model"
    ],
    "safeReason": "retrieval-top-k must be positive and model must be configured",
    "operatorAction": "Correct the typed configuration and rerun validation"
  }
}
~~~

### 19.1. Fail Fast on Required Config

If model, provider, corpus version, or rubric is required, validate before accepting traffic. Do not silently fall back to a default model, as doing so alters evaluation results without provenance.

### 19.2. Do Not Log Invalid Secret Values

If a secret reference fails to resolve, log the logical key, secret manager, version/reference, and error code. Do not log the received value, even if it appears partially masked.

### 19.3. Config Drift

Compare the desired snapshot with the effective snapshot across allowlisted fields. When drift is detected, emit an event with expected/actual version refs, scope, detection time, and severity. Do not dump the entire config to prove drift.

## 20. Business Events and Error Events Can Co-Occur

A single workflow can emit distinct business events and diagnostic/error events.

Example of a provider timeout during an attempt:

1. ai.model.call.failed: diagnostic error with provider code, duration, and retry disposition.
2. evaluation.case.retry_scheduled: business event once the scheduler actually schedules the next attempt.
3. evaluation.case.completed: business event after the case has a final result.
4. evaluation.verdict.recorded: business event when the verdict is saved.
5. evaluation.run.completed: business event when the entire run finishes.

Do not emit retry_scheduled just because the classifier says the error is retryable. Wait until the scheduler persists the retry schedule. If the budget is exhausted, emit retry_exhausted or case execution failed per domain contract.

### 20.1. An Error Might Not Fail the Business Operation

The first model call may time out while the second retry succeeds. The run still ends COMPLETED. Retain both the attempt failure history and run completion history; do not erase the initial error event.

### 20.2. A Business Event Might Have No Error Log

A normally completed run still needs a business event if consumers need to know. Do not force every event into ERROR/INFO logs based on severity; event streams and logging levels serve two different purposes.

## 21. Audit Events and Sensitive Actions

Certain actions require proof of actor and authorization:

- Who activated a prompt/model version?
- Who modified a tool authorization policy?
- Who accessed raw evidence?
- Who approved a report for release?
- Who requested retention deletion or rollback?

Audit events should contain actor reference, action, target, policy/version, decision, timestamp, and change/approval reference. Use system-managed identity IDs; there is no need to put personal emails or raw identity tokens into logs.

### 21.1. Audit Store vs. Operational Logs

Operational logs may use sampling/short retention. Audit events typically need integrity, access control, and policy-driven retention. Do not claim application logs are a full audit trail without durability and tamper controls.

### 21.2. Append-Only and Correction Events

Never edit historical events to rewrite past decisions. If an error is discovered, emit a correction/reversal event pointing to the prior event with reason and actor. Consumers can build a current view from history while history remains intact.

## 22. Correlation with Traces, Spans, and Evidence

Business/error/config events must link to related telemetry and evidence.

Fields that can be used:

- run.id, case.id, attempt.id for business correlation.
- model.call.id, tool.call.id, evaluation.id for specific invocations.
- trace.id/span.id obtained from OpenTelemetry context.
- evidence.ref for persisted artifacts.
- config.snapshot.id for effective configuration.
- event.id/causation.id/correlation.id for event workflows.

### 22.1. Do Not Fabricate Trace IDs

Trace IDs must come from an active tracing context or configured instrumentation. Events created outside a trace may not have a trace ID. Leave the field absent or record an appropriate trace status; never generate a random string and call it a trace ID.

### 22.2. Span ID Scopes the Operation

A trace typically contains multiple spans. Model calls, retrieval, and tool operations can reside in different spans. Log events should carry the span enclosing the exact operation if available. Do not copy the root span ID onto every event if doing so loses the ability to identify the specific stage.

### 22.3. Traces Do Not Replace Event History

Traces may be sampled or expire per retention. Business events/outbox need contracted durability; log events and evidence refs have their own retention. When traces are unavailable, business state must still be traceable.

### 22.4. Evidence References Are Not Bearer URLs

Use opaque artifact IDs or references with access checks upon access. Do not log signed URLs with long-lived tokens. Report viewers must be authorized at the time they open evidence.

## 23. Protecting Data in Business/Config/Error Events

Event payloads can be replicated across brokers, consumers, search indexes, and archives. Include only necessary data.

| Data | Policy |
| --- | --- |
| Raw prompt/answer/context | Secure evidence store if permitted; do not log by default |
| API keys/passwords/bearer tokens | Never log |
| Secret values | Do not log; secret reference/version only |
| Tool arguments | Allowlist or redacted reference |
| User identity | Pseudonymized reference per policy |
| Document IDs | Assess sensitivity/tenant exposure |
| Error code/stage/retry disposition | Should be logged |
| Config version/fingerprint | Should be logged if free of secret-derived data |
| Approval/actor reference | Log per audit policy |
| Evidence reference | Opaque reference with access control |

### 23.1. Allowlist Per Event Type

Do not use one giant event DTO for all event types. Prompt events, tool events, config events, and error events have different valid fields. Typed DTOs make privacy and schema reviews easier.

### 23.2. Do Not Serialize Raw Exceptions or Config Objects

Calling toString() on exception/config objects can inject secrets, URLs, or raw payloads into messages. Convert them to safe error records and allowlisted config snapshots before serialization.

### 23.3. Purpose-Based Retention

Business history, operational logs, config audits, and raw evidence may have different retention periods. When evidence expires, events can hold an EXPIRED status if policy allows; do not retain raw payloads or token references to evade deletion requirements.

## 24. Java: Business Event Envelope and Outbox Record

A minimal model:

~~~java
import java.time.Instant;
import java.util.Map;
import java.util.Objects;

public record BusinessEventEnvelope(
        String eventId,
        String eventName,
        int eventVersion,
        Instant occurredAt,
        String producer,
        String subjectType,
        String subjectId,
        String correlationId,
        String causationId,
        String traceId,
        String spanId,
        Map<String, Object> payload) {

    public BusinessEventEnvelope {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(eventName);
        Objects.requireNonNull(occurredAt);
        Objects.requireNonNull(producer);
        Objects.requireNonNull(subjectType);
        Objects.requireNonNull(subjectId);
        if (eventVersion < 1) {
            throw new IllegalArgumentException("eventVersion must be >= 1");
        }
        payload = Map.copyOf(payload);
    }
}
~~~

Map.copyOf creates a shallow immutable copy; nested payloads still require immutable/canonical serialization in a real implementation. Schema validation must run before writing to the outbox.

### 24.1. Repository Contract for the Outbox

~~~java
public interface OutboxWriter {
    void append(BusinessEventEnvelope event);
}
~~~

Services call OutboxWriter in the same transaction as domain state updates. The persistence adapter is responsible for serializing the validated schema version and storing the unique event ID.

### 24.2. Illustrative Transactional Service

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EvaluationCompletionService {

    private final EvaluationRunRepository runs;
    private final OutboxWriter outbox;

    public EvaluationCompletionService(
            EvaluationRunRepository runs,
            OutboxWriter outbox) {
        this.runs = runs;
        this.outbox = outbox;
    }

    @Transactional
    public void complete(
            String runId,
            String reportRef,
            int completedCases,
            BusinessEventEnvelope event) {

        var run = runs.getRequired(runId);
        run.markCompleted(reportRef, completedCases);
        runs.save(run);

        // Persist the event in the same transaction as the state change.
        outbox.append(event);
    }
}
~~~

The repository and outbox adapter are illustrative abstractions. Do not publish directly to a broker inside this transaction. The dispatcher publishes after commit.

## 25. Java: Consumer Idempotency

Consumers must record processed event IDs in the same transaction as their internal side effects.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EvaluationReportConsumer {

    private final ProcessedEventRepository processed;
    private final ReportProjectionRepository reports;

    public EvaluationReportConsumer(
            ProcessedEventRepository processed,
            ReportProjectionRepository reports) {
        this.processed = processed;
        this.reports = reports;
    }

    @Transactional
    public void onRunCompleted(BusinessEventEnvelope event) {
        if (processed.exists(event.eventId())) {
            return;
        }

        String runId = event.subjectId();
        reports.markCompleted(runId, event.payload());

        processed.insert(event.eventId());
    }
}
~~~

In a real system, a uniqueness constraint on the event ID is the final defense against concurrent duplicate delivery. Checking existence then inserting separately has a race condition; use insert-on-conflict/unique constraints and handle duplicate keys within the transaction.

## 26. JUnit: Testing Error Classification and Event Contracts

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class ProviderFailureClassifierTest {

    private final ProviderFailureClassifier classifier =
            new ProviderFailureClassifier();

    @Test
    void rateLimitUsesRetryAfterDisposition() {
        var failure = classifier.classify(
                new ProviderFailureDetails(
                        429, "rate_limited", true, false, "2"));

        assertEquals("AI_PROVIDER_RATE_LIMITED", failure.code());
        assertEquals(
                RetryDisposition.AFTER_RETRY_AFTER,
                failure.retryDisposition());
        assertEquals(Duration.ofSeconds(2), failure.retryAfter());
    }

    @Test
    void authenticationFailureIsNeverRetried() {
        var failure = classifier.classify(
                new ProviderFailureDetails(
                        401, "unauthorized", true, false, null));

        assertEquals(
                RetryDisposition.NEVER,
                failure.retryDisposition());
        assertEquals(FailureSeverity.ERROR, failure.severity());
    }

    @Test
    void sideEffectTimeoutRequiresReconciliation() {
        var failure = classifier.classify(
                new ProviderFailureDetails(
                        null, null, true, true, null));

        assertEquals(
                RetryDisposition.RECONCILE_FIRST,
                failure.retryDisposition());
    }

    @Test
    void negativeRetryAfterIsNeverAccepted() {
        var failure = classifier.classify(
                new ProviderFailureDetails(
                        429, "rate_limited", true, false, "-1"));

        assertNull(failure.retryAfter());
    }
}
~~~

These tests illustrate classification checks. Integration tests need to verify that the provider adapter reads real status/headers, the outbox inserts in the same transaction, the dispatcher publishes/acknowledges, consumers deduplicate, and the log encoder serializes the right fields.

### 26.1. Verifying Event Payloads Contain No Secrets

Contract tests should serialize sample event DTOs and assert no sensitive fields/values are present. Do not rely on checking a single regex; verify the schema allowlist and control where raw data is created.

### 26.2. Testing Outbox Rollback

An integration test should fail a transaction after domain state is updated in memory and confirm both the domain row and the outbox row roll back. This proves the outbox writer participates in the proper transaction manager.

## 27. Alerts and Operator Workflows

Actionable errors are only useful when events connect to handling workflows.

An error event should help an alerting system determine:

- Severity/impact.
- Error code and stage.
- Provider/model/tool dependency.
- Occurrence count and scope of affected runs/cases.
- Retryability and retry budget.
- Owner/team.
- Operator action or runbook reference.
- First seen/last seen and recovery state.

### 27.1. Do Not Alert on Every ERROR Log

An evaluation batch may intentionally have many quality FAIL cases. Operational alerts should be driven by error category, rate, impact, SLOs, and persistence/integrity failures. Use metric counters/histograms to detect trends; logs supply incident details.

### 27.2. Alert Deduplication

Use error code, service, provider, environment, and incident fingerprint to group repeated alerts. Avoid using raw user/case IDs as alert grouping keys across thousands of independent cases when unnecessary.

### 27.3. Recovery Events

When a dependency recovers or configuration is fixed, emit a recovery/config-applied event and close the incident per procedure. Do not delete historical error records.

### 27.4. Error Budgets and Evaluation Quality Gates

Technical SLOs (availability/latency) and quality gates (factual correctness/relevance/tool correctness) may both block releases, yet they are two distinct policies. Reports must separate technical errors from quality FAIL/NOT_EVALUATED to avoid distorting denominators.

## 28. Investigating an Incident from Business/Config/Error Events

Example: factual correctness drops after a model rollout.

1. Open evaluation.run.completed to identify the run, dataset snapshot, and report.
2. Filter evaluation.verdict.recorded with status FAIL.
3. Open case/attempt IDs and cross-check prompt/model/config snapshot IDs.
4. Look up ai.configuration.changed and prompt.version.activated around the rollout time.
5. Confirm the APPLIED event and the effective snapshot actually used by the run.
6. Open retrieval/model events and traces to pinpoint the stage.
7. Open evidence refs for effective context, answer, and reference facts.
8. Inspect error events: timeouts, rate limits, malformed responses, or persistence failures.
9. Compare against a baseline run using the previous snapshot.
10. Record the verified root cause, corrective action, and rollback event if needed.

### 28.1. Timeline Example

| Timestamp | Event | Meaning |
| --- | --- | --- |
| 10:00 | ai.configuration.loaded | Service started with cfg-v7 |
| 10:15 | ai.configuration.changed | Config change requested cfg-v8 |
| 10:16 | ai.configuration.applied | Runtime confirmed cfg-v8 effective |
| 10:20 | evaluation.run.started | Run candidate-v5 started with cfg-v8 |
| 10:22 | ai.operation.failed | Provider 429 on an attempt |
| 10:22 | evaluation.case.retry_scheduled | Scheduler scheduled retry |
| 10:25 | evaluation.verdict.recorded | Case received factual FAIL |
| 10:30 | evaluation.run.completed | Report generated |

The timeline is illustrative; real investigations must use actual timestamps/event IDs and account for clock skew. Do not assume config caused a regression merely because the config event preceded it.

### 28.2. Determining the Next Action

If the error is 429, check quota, Retry-After, and concurrency. If config is invalid, roll back or fix config and revalidate. If retrieval is empty, check query/filter/corpus. If evidence persistence fails, keep the report incomplete and resolve storage issues. If a tool has an unknown outcome, reconcile the backend operation before retrying.

## 29. Common Pitfalls

**Using log messages as business events.** Logs can be lost, sampled, and lack consumer contracts.

**Publishing events before transaction commit.** Consumers may observe state that does not exist.

**Using ApplicationEventPublisher as a durable broker.** In-memory events do not guarantee replay after crashes.

**Emitting completed events before operations finish.** Produces inaccurate business history.

**Using exception messages as error codes.** Messages are unstable and may contain secrets.

**Lumping quality FAIL into technical ERROR.** Distorts alerts and metric denominators.

**Retrying every RuntimeException.** Can repeat side effects or mask configuration errors.

**Treating timeouts as definite failures.** The backend may have committed; unknown outcomes and reconciliation are needed.

**Dumping the full Spring Environment.** Risks exposing credentials and secrets.

**Hashing secrets to prove rotation.** Can create a secret-guessing oracle; use secret references/versions.

**Logging only desired config.** Fails to show effective configuration after precedence.

**Logging old/new config values without redaction.** Can leak secrets or sensitive data.

**Not versioning event schemas.** Consumers misinterpret payloads after deploys.

**Not deduplicating consumers.** At-least-once outbox delivery can process events multiple times.

**Not recording recovery events.** Makes incidents hard to close and obscures recovery timing.

**Alerting on every ERROR log.** Normal quality test failures can create alert noise.

## 30. Lab: Logging Business, Config, and Actionable Error Events

**Scenario:** A Spring AI evaluation service runs RAG, model calls, and the getOrderStatus tool. Prompts/models can be rolled out at runtime. Providers occasionally return 429/timeout. The team needs configuration auditing, run state tracking, and error-handling guidance.

### Part A — Define the Event Catalog

Create schemas for:

- evaluation.run.started/completed
- evaluation.case.completed
- evaluation.verdict.recorded
- ai.configuration.loaded/changed/applied/rejected
- ai.operation.failed
- ai.retry.scheduled/exhausted
- tool.operation.reconciled

Each schema includes event ID, version, timestamp, producer, subject, correlation, and allowlisted payload.

**Output:** An event catalog and JSON examples.

### Part B — Record Business Lifecycle

Create a service that updates run state and writes an outbox event in the same transaction. Add a dispatcher publishing after commit. Consumers deduplicate by event ID.

**Output:** A transactional outbox and consumer idempotency tests.

### Part C — Record Configuration Snapshots

Create typed configuration properties for provider/model/prompt/corpus/rubric. Log the startup snapshot and config change events. Record desired/effective versions, changed keys, and source summary. Do not log secrets.

**Output:** Configuration snapshots, fingerprints, and redaction tests.

### Part D — Standardize Actionable Errors

Define error codes, severity, stage, retry disposition, operator action, and owner. Implement a provider adapter for 400/401/403/429/5xx/timeouts. Distinguish retryable from reconcile-first.

**Output:** An error classifier and JUnit tests.

### Part E — Link Telemetry and Evidence

Attach run/case/attempt, real trace/span IDs, config snapshot ID, and evidence refs. Do not fabricate trace IDs; do not put raw payloads in business events.

**Output:** A drill-down-capable incident timeline.

### Part F — Incident Drill

Simulate a config rollout causing a regression, provider 429, tool side-effect timeout, evidence persistence failure, and rollback. Verify operator actions are accurate, alerts are not duplicated, and recovery events are recorded.

**Output:** A runbook, event history, and investigation report.

### Acceptance Checklist

- [ ] Business events, diagnostic logs, config events, error events, and audit events are distinguished.
- [ ] Event envelopes include ID, version, timestamp, and producer.
- [ ] Business events are emitted only after the business fact occurred.
- [ ] Domain state and outbox rows commit in the same transaction.
- [ ] Consumers deduplicate by event ID.
- [ ] Event ordering/aggregate version is defined when needed.
- [ ] Run/case/attempt IDs are preserved across the workflow.
- [ ] Config snapshots describe effective configuration.
- [ ] Config events record changed keys, actor/scope, and apply status.
- [ ] Secrets have only references/versions, never raw values.
- [ ] Error codes are stable and not taken from exception messages.
- [ ] Severity is separated from retry disposition.
- [ ] Quality FAIL is separated from technical failure.
- [ ] Side-effect timeouts have unknown outcome/reconciliation.
- [ ] Retry-After and retry budgets are accurately recorded.
- [ ] Operator actions and owners are understandable and executable.
- [ ] Trace/span IDs come from real tracing contexts.
- [ ] Evidence refs have access control and retention.
- [ ] Consumers/dispatchers have metrics and recovery handling.
- [ ] JUnit/integration tests verify schemas, transactions, and idempotency.

### Self-Check Questions

1. How does a business event differ from a diagnostic log?
2. Why is ApplicationEventPublisher not a durable event broker?
3. How does a transactional outbox solve the dual-write problem?
4. Why does an outbox typically require at-least-once delivery and consumer idempotency?
5. How does occurredAt differ from recordedAt?
6. When does an event schema need its version incremented?
7. Where does desired config differ from effective config?
8. Why must the entire Spring Environment never be dumped?
9. Can a configuration fingerprint replace a snapshot?
10. Why should secret values not be hashed to create fingerprints?
11. Is a model timeout always retryable?
12. When does a tool timeout require RECONCILE_FIRST?
13. How does severity differ from retry disposition?
14. Why is quality FAIL not a technical ERROR?
15. Which fields does an actionable error need so operators know what to do?
16. When is a config change considered APPLIED?
17. Why must a rollback be a new event?
18. How do you link business events with traces/spans and evidence?
19. Why should raw exception messages not be used as error codes?
20. How do you distinguish provider 429 errors from quota exhausted?

## 31. Summary

Logging business events, configuration, and actionable errors helps Spring AI applications produce meaningful history for developers, evaluators, and operators alike. Business events describe state transitions that actually occurred; configuration events capture effective snapshots and changes; actionable errors identify the error, impact severity, retry disposition, owner, and next remediation steps.

Business events require stable contracts, event IDs, schema versions, and appropriate durability. For critical events, a transactional outbox writes domain state and the event in the same transaction; the dispatcher publishes after commit; consumers handle events idempotently since delivery may repeat. ApplicationEventPublisher is useful for local in-memory events but does not guarantee durability on its own.

Configuration snapshots must reflect effective values after precedence, validation, and runtime overrides. Record only allowlisted fields, versions/fingerprints, and secret references; never dump Environment or secret values. Error taxonomies must separate severity, retryability, business outcomes, and quality verdicts. Side-effect timeouts can leave unknown outcomes and must be reconciled before retrying.

When business/config/error events link to run/case/attempt IDs, real trace/span IDs, and access-controlled evidence references, operations teams can determine what happened, which configuration was active, and what action comes next. Logs then become part of an auditable operational workflow rather than isolated lines of text.

### References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties)
- [Spring Framework — Application Events and Listeners](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [SLF4J — Manual](https://www.slf4j.org/manual.html)
- [Logback — Architecture](https://logback.qos.ch/manual/architecture.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [OpenTelemetry — Logs](https://opentelemetry.io/docs/specs/otel/logs/)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
