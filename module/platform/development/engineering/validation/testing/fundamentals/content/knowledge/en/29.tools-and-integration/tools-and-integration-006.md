# Logs, Stack Traces, and Reports for Reproducing or Localizing Issues

An automated test reports `FAIL` at the payment status confirmation step. The report states only “expected SUCCESS, actual PENDING.” A developer opens the logs and finds dozens of lines saying “request received,” “processing,” and “operation failed,” with no way to tell which line belongs to the failing request. The API gateway, payment service, and worker run on separate machines, each logging timestamps in a different format. The stack trace appears only on the worker, while the test report omits the request ID and worker build version. The team has to re-run the test several times before hitting a similar failure—and the retry may not reproduce the original conditions.

Testing delivers value only when results can be understood and investigated. When a test fails, the team must be able to link **test case → test run → request/operation → log/trace → exception or invalid state → evidence**. Logs tell what events occurred; stack traces show the call path leading to an exception; test reports record the objective, conditions, expected/actual values, and execution outcome. When these sources are structured and linked, the team can reproduce or localize issues much faster.

**Observability evidence** is the information collected to understand system behavior and state. In this lesson, the focus is on structured logs, stack traces, correlation IDs, timestamps, build/environment metadata, and test reports. These artifacts need enough context for investigation while being collected selectively, protecting sensitive data, and avoiding excessive noise.

This lesson belongs to the **Tools and Integration** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure through verification, validation, test levels and types; learners design test cases, prepare data and environments, choose manual vs. automated testing, report defects, and evaluate risk-based coverage. This lesson teaches how to use logs, stack traces, and test reports to reproduce and localize failures based on evidence.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of logs, stack traces, distributed traces, and test reports.
2. Explain why a single isolated log line is rarely sufficient to reproduce a failure.
3. Design structured logs with appropriate event names, severities, timestamps, and context.
4. Use correlation IDs, request IDs, trace IDs, and span IDs to connect events across components.
5. Record consistent timestamps and understand timezones, clock skew, and event ordering.
6. Collect build, version, environment, configuration, and test data metadata.
7. Read exception chains and stack traces to identify throw sites, catch sites, and related causes.
8. Specify the fields a test report needs to support triage.
9. Redact secrets and personal data before storing or sharing evidence.
10. Distinguish useful logs from noise, overlogging, and common observability pitfalls.
11. Follow an investigation workflow from test failure to the component likely at fault.
12. Write a reproducible, verifiable report ready to hand off to the development team.

## 1. Three Primary Evidence Sources and Their Roles

Logs, stack traces, and test reports are related yet do not replace one another.

| Source | Question answered | Typical contents | Limitations |
| --- | --- | --- | --- |
| Log | What events did the system record, where, and under what conditions? | Event, severity, timestamp, context, IDs | May miss events, apply sampling, or fail to link requests |
| Stack trace | Which functions/locations did the exception pass through? | Exception type, message, frames, cause chain | Reflects only the exception path; does not describe the full workflow |
| Test report | Which test ran, with what objective and data, and what was the outcome? | Test ID, run, expected/actual, status, build, artifacts | Cannot explain root cause alone without logs/traces or environment context |

### 1.1. Logs

A log is an event record emitted by an application, runtime, platform, or tool. A useful log usually answers:

- What event occurred?
- Which component recorded it?
- When did it occur?
- Which request, operation, or test run did it belong to?
- What was the associated result or state?
- What details assist further investigation?

For example, a log event named `payment.authorization_declined` carrying `payment_id`, `request_id`, `reason_code`, and `service_version` is far more useful than a generic text line saying “Payment failed.”

### 1.2. Stack Traces

A stack trace is the sequence of stack frames describing the call path at the moment an exception is created or captured. It can reveal:

- Exception type and message.
- Involved functions/methods.
- Files and line numbers when symbols/source maps exist.
- Cause chains or wrapped exceptions.
- Boundaries where the exception was thrown, caught, or translated.

A stack trace does not prove on its own that the top frame is the root cause. An exception may be thrown at a low layer, wrapped at a higher layer, or triggered as a consequence of an earlier error.

### 1.3. Test Reports

A test report records the outcome of a test case or test run. It needs to show:

- Which test ran and what it was verifying.
- Which build and environment were used.
- Which inputs, fixtures, and preconditions applied.
- How expected and actual results differed.
- Whether the test was PASS, FAIL, SKIP, BLOCKED, or flaky.
- Where artifacts, logs, traces, or defect reports live.

A solid test report lets the recipient recreate the conditions before reading thousands of log lines.

### 1.4. What Do Distributed Traces Add?

A distributed trace represents an operation traveling across multiple services via spans with parent/child relationships. A trace can show which branch a request took from gateway to API, database, message broker, and worker, the duration of each leg, and which span failed.

Logs capture detailed events; traces describe cross-component flow; stack traces capture the call stack at one instant; test reports describe the check and outcome. When linked together, they form a much more complete investigative picture.

## 2. The Evidence Chain from Test Failure to Root Details

A single test run can trigger many requests, background jobs, and events. Connecting evidence requires a consistent set of IDs and metadata.

~~~text
Test suite
   |
   v
Test run ID ---- Test case ID
   |
   v
Request / operation ID
   |
   +---- Correlation ID / Trace ID
              |
              +---- Gateway span + log
              |
              +---- API service span + log
              |
              +---- Database / broker span
              |
              +---- Worker span + exception
   |
   v
Test report: expected vs actual + artifact references
~~~

### 2.1. Common Identifier Types

| ID | Scope | Purpose |
| --- | --- | --- |
| Test run ID | One suite or pipeline execution | Groups all results and artifacts of a run |
| Test case ID | One test item | Links the report to the test basis |
| Request ID | One request across a boundary | Looks up logs for a specific request |
| Operation ID | A business operation that may span retries or long workflows | Tracks an operation across multiple requests |
| Correlation ID | A related workflow | Groups related events across services |
| Trace ID | One distributed trace | Connects spans within a trace |
| Span ID | One processing segment within a trace | Identifies a child component/operation |
| Entity ID | A business entity | Inspects state of an order, submission, payment, etc. |

Names and semantics vary across platforms. Do not assume request ID, correlation ID, and trace ID are always identical. Define clearly how each ID is generated, propagated, stored, and used.

### 2.2. Propagating Context Across Boundaries

When service A calls service B, context must travel via standardized headers or metadata. For asynchronous messages, producers should attach correlation/trace context in message metadata so consumers can continue the trace.

If a worker starts a brand-new trace unlinked from the initial operation, investigation loses the trail at the queue boundary. If a workflow starts from a scheduler, assign an operation ID or execution ID to tag the job's logs.

### 2.3. Do Not Use Sensitive Data as IDs

IDs help locate evidence, yet must not directly encode emails, phone numbers, tokens, or personal data. Use random IDs or non-disclosing internal identifiers. If an ID can be linked back to an individual, enforce appropriate access controls and retention policies.

## 3. Structured Logging

### 3.1. Free-Text Logs vs. Structured Logs

Free-text log:

~~~text
Payment failed for user 104. Request took too long.
~~~

Structured log:

~~~json
{
  "timestamp": "2026-12-14T14:37:21.438Z",
  "severity": "ERROR",
  "event_name": "payment.authorization_timeout",
  "service": "payment-api",
  "service_version": "2.8.4",
  "environment": "integration-qa",
  "request_id": "req-7f31",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "operation_id": "op-pay-104",
  "payment_id": "pay-test-104",
  "duration_ms": 3000,
  "error_code": "GATEWAY_TIMEOUT"
}
~~~

Structured logs store data as named, typed fields. Log systems can filter, group, count, and query by field without parsing prose sentences.

### 3.2. Fields to Consider

A log event typically includes:

- `timestamp`: event time in a unified standard, usually UTC.
- `severity` or `level`: `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL` per policy.
- `event_name`: stable, convention-based event name.
- `service`/`component`: component emitting the log.
- `service_version`/`build_id`: running version.
- `environment`: environment and namespace.
- `request_id`, `trace_id`, `span_id`, `operation_id`: linking context.
- `entity_id`: related business object where helpful.
- `duration_ms`: duration if the event reflects an operation.
- `result` or `reason_code`: structured outcome.
- `error.type`, `error.code`, `error.message`: controlled error details.

Not every event needs every field. Pick fields by purpose and avoid logging irrelevant data.

### 3.3. Stable Event Names

Event names should describe the event rather than depending on message wording:

- `submission.created`
- `submission.validation_rejected`
- `payment.authorization_started`
- `payment.authorization_failed`
- `registration.duplicate_detected`
- `report.export_completed`

Avoid generic names like `error`, `failed`, or `something_wrong`. Stable names prevent dashboards and alerts from breaking whenever message text is edited.

### 3.4. Severity Levels

| Level | When to use | Example |
| --- | --- | --- |
| `DEBUG` | Controlled details for development/investigation | Non-sensitive branch values |
| `INFO` | Normal operational milestones worth tracking | Job started/finished |
| `WARN` | Recoverable anomalies or noteworthy conditions | First retry due to transient timeout |
| `ERROR` | An operation failed or needs attention | Unable to write transaction |
| `FATAL`/`CRITICAL` | Component cannot continue or severe incident | Startup failed due to missing required config |

Severities must follow team conventions. Do not log every user validation rejection as `ERROR` when it is expected business behavior; doing so destroys the signal of alerts.

### 3.5. Log Events at the Right Boundaries

Emit events when they help answer operational or investigative questions:

- When an operation starts or finishes.
- When key state transitions occur.
- When a dependency is called and returns an abnormal result.
- When retries, fallbacks, or dead-lettering happen.
- When an invariant or policy rejects an action.

You do not need to log every function entry/exit. Overly dense logging drives up cost and buries key events.

## 4. Correlation IDs, Request IDs, and Distributed Tracing

### 4.1. Correlation ID

A correlation ID ties together multiple events belonging to the same workflow. For example, a submission may pass through an API, object storage, a scanner worker, and a notification service. Each component logs the same operation/correlation context so investigators can reconstruct the whole chain.

### 4.2. Request ID

A request ID typically identifies a specific request at a boundary. When a client retries, the second request may carry a different request ID while sharing the same operation ID or idempotency key. Thus, distinguish:

- Two separate requests.
- One retried business operation.
- One created or updated entity.

### 4.3. Trace ID and Span ID

A trace ID identifies the overall trace. A span ID identifies one processing segment within the trace. A span can record:

- Operation name.
- Service/resource.
- Start/end times.
- Parent span.
- Status.
- Controlled attributes.
- Events or exception events.

Example:

~~~text
Trace: op-pay-104
  gateway.receive
    payment-api.authorize
      payment-provider.request
      payment-provider.timeout
    payment-api.map-error
~~~

The tree shows ordering and call relationships. It does not replace detailed logs or stack traces.

### 4.4. Propagating Context Over HTTP and Messaging

Over HTTP, use a platform-supported propagation standard such as W3C Trace Context. Over message brokers, propagate trace context in message metadata/headers via your instrumentation library.

When a consumer receives a message:

- Continue the trace via appropriate parent or link relationships.
- Log the message ID and operation ID.
- Log the consumer group/subscription.
- Log attempt/retry counts if applicable.
- Log ack/nack/dead-letter status.

If a batch processes multiple messages, a span can link to multiple message contexts; do not force a single trace ID if the semantics do not fit.

### 4.5. Do Not Blindly Trust Client-Supplied Correlation IDs

Clients can send duplicate, oversized, or unsafe IDs. Gateways should validate format, cap length, and generate fresh IDs when needed. Never use correlation IDs for authentication or authorization.

## 5. Timestamps, Timezones, and Event Ordering

### 5.1. Use Standardized Timestamps

To merge logs across services:

- Record timestamps in a machine-readable format.
- Prefer UTC or formats with explicit offsets.
- Preserve sufficient precision for the purpose.
- Record the timestamp source and timezone if not UTC.
- Never mix offset-less local times with UTC.

ISO 8601 example:

~~~text
2026-12-14T14:37:21.438Z
2026-12-14T21:37:21.438+07:00
~~~

Both values represent the exact same instant. Logging only `21:37:21` is insufficient for comparing across machines or environments.

### 5.2. Clock Skew

Machines can have skewed clocks. When merging logs, an event on service B with an earlier timestamp than service A does not necessarily mean B ran before A. Clock skew, queue delays, or logging at different points in execution can explain the offset.

Combine:

- Trace parent/child and span timing.
- Request/message IDs.
- Sequence numbers or entity versions.
- Server receive time and processing time.
- Clock synchronization details in distributed investigations.

Never infer causal ordering solely from timestamps unless the system guarantees strict synchronization.

### 5.3. Wall Clock vs. Monotonic Clock

A wall clock records calendar time. A monotonic clock is suited for measuring elapsed duration because it is immune to backward/forward clock jumps. Log durations should come from a monotonic source when provided by the runtime, while event timestamps still record UTC wall clock time.

### 5.4. Test Report Timestamps

Test reports should record:

- Run `started_at` and `finished_at`.
- Timestamp of each failure if available.
- Timezone or UTC convention.
- Execution duration of each test.
- Timestamps/IDs of artifacts and traces.

For deadline or scheduler tests, log the instant simulated by the test clock separately from the runner's real wall-clock time.

## 6. Build and Environment Metadata

A failure occurring on only one build or environment may fail to reproduce elsewhere. Logs and reports must capture enough context to pinpoint exact conditions.

### 6.1. Build Metadata

Details may include:

- Product/service name.
- Semantic version.
- Build ID or pipeline run ID.
- Commit SHA.
- Artifact/container image digest.
- Release/deployment ID.
- Database schema/migration version.
- Dependency/runtime versions.
- Test suite revision.

Mutable tags like `latest` or `staging` cannot guarantee reproducibility if the tag can shift to another artifact. Prefer immutable build IDs/digests.

### 6.2. Environment Metadata

Record as relevant:

- Environment ID: local, CI, integration, staging, UAT.
- Region, cluster, namespace.
- OS/runtime/architecture.
- Browser/device/app version.
- Database, broker, cache, and storage versions.
- Locale/timezone.
- Feature flags and config snapshot/version.
- Network profile or proxy when relevant.

Never log secrets or full configs containing credentials. Use config versions/references and allowlisted fields.

### 6.3. Test Data Metadata

Test reports should include:

- Fixture name/version.
- Namespace/tenant.
- Entity IDs.
- Random test seeds.
- Dataset snapshot/reference.
- Precondition state.
- Cleanup status.

You do not need to attach the entire dataset if a controlled reference suffices to fetch the exact fixture.

### 6.4. Metadata Must Reflect the Component Actually Running

In multi-service systems, recording the API build does not prove the worker runs the same build. Traces or logs should report `service_version` per span/component. During partial rollouts, replicas may run mixed versions; retain instance/pod or deployment identities during investigations.

## 7. Reading Exception Chains and Stack Traces

### 7.1. Exception Types and Messages

Exception types classify error families:

- Validation exception.
- Timeout exception.
- Connection exception.
- Serialization exception.
- Permission exception.
- Database constraint exception.

Messages add detail, yet may change across library versions or contain sensitive data. Use stable error codes for contracts and structured logs; treat messages as supplementary context.

### 7.2. Stack Frames

A stack frame normally identifies:

- Module/package.
- Class and method/function.
- File and line number.
- Call site.

Read from the frame nearest the throw site and trace upward to callers to follow the execution path. Display order and formatting can vary across runtimes.

### 7.3. Exception Causes and Wrapping

A layer may catch a lower-level exception and wrap it in a domain exception:

~~~text
PaymentProcessingError: Authorization could not be completed
  caused by: HttpTimeoutError: provider did not respond within deadline
    caused by: SocketTimeout: read timed out
~~~

The outermost exception describes the failure at the application boundary; the cause chain explains the deeper technical reason. When wrapping exceptions, preserve the original cause whenever the language/runtime supports it. Dropping the cause destroys vital diagnostic evidence.

### 7.4. Caught and Rethrown Exceptions

Code may catch an exception to:

- Translate it into an error response.
- Retry.
- Log it.
- Roll back a transaction.
- Route a message to a dead-letter queue.

If caught and silently swallowed, tests may observe only a downstream timeout or invalid state with zero logs of the root error. When rethrowing, preserve stack/cause properly; avoid re-logging the exact same stack trace at every layer if it was already logged once with sufficient context.

### 7.5. Stack Traces in Async Code

In async/event-driven code, a worker's stack trace rarely contains the original request's call stack. Context propagated via trace/correlation metadata bridges the two execution contexts. Preserve message IDs, operation IDs, and parent/trace links.

### 7.6. Source Mapping and Symbols

Production builds may be minified, stripped of symbols, or omit sources. To keep stack traces usable:

- Archive symbols/source maps matching each build.
- Preserve artifact versions.
- Protect source maps if they expose internal code.
- Never decode a trace using source maps from a different build.

If file/line numbers do not match source code, verify you are viewing the exact commit and artifact before drawing conclusions about code locations.

## 8. Designing Useful Test Reports

### 8.1. Core Fields

| Field | Purpose |
| --- | --- |
| Test run ID | Identifies the execution |
| Suite/test case ID | Identifies the test and test basis |
| Test objective | Behavior/risk being verified |
| Status | `PASS`, `FAIL`, `SKIP`, `BLOCKED`, `FLAKY` as defined |
| Started/finished/duration | Records timing and duration |
| Build/deployment | Reproduces the exact version |
| Environment | Reproduces the exact configuration |
| Preconditions/test data | Reproduces the initial state |
| Expected/actual | Explains the discrepancy |
| Failure location | Assertion, step, request, or component |
| Request/operation/trace IDs | Looks up logs and traces |
| Retry/attempt | Shows whether the test failed then passed |
| Artifacts | Redacted screenshots, videos, logs, traces, dumps |
| Owner/defect link | Hands off investigation |

### 8.2. Expected and Actual Must Be Specific

Avoid reports that simply say `Assertion failed`. Record:

~~~text
Expected: registration_count = 1
Actual:   registration_count = 2
Entity:   student=STU-104, class=CLS-21
Operation: op-reg-104
Trace:     4bf92f3577b34da6a3ce929d0e0e4736
~~~

If `actual` is a response, record the status, error code, and relevant masked fields. If `actual` is asynchronous state, record the observation source and query timestamp.

### 8.3. Retries and Flaky Status

If a test fails on the first attempt and passes on retry, do not report a plain `PASS`. Record:

- Attempt count.
- Outcome of each attempt.
- Failure artifacts from the first attempt.
- Retry reason.
- Retry policy.
- Final status and flaky classification.

Retries can mask race conditions, timeouts, or data contamination. Never discard failed-attempt evidence.

### 8.4. Artifact References

Reports should reference artifacts using IDs/paths with clear access controls and retention. Do not paste giant logs directly into description fields. Store a summary, key lines, and references to the original artifacts.

### 8.5. Automated vs. Manual Reports

Automation can populate run ID, build, environment, duration, status, and artifact links automatically. Testers add objective, preconditions, expected/actual context, impact, and reproduction conditions. Review automated reports to catch missing or inaccurate metadata.

## 9. Redaction and Protecting Data in Evidence

Logs and stack traces can accidentally capture:

- Access tokens, refresh tokens, cookies.
- Passwords or API keys.
- Emails, phone numbers, physical addresses.
- User submission contents or uploaded files.
- Queries containing personal data.
- Connection strings or configuration secrets.

### 9.1. Data Minimization Principle

Log only fields necessary for diagnostics. Substitute synthetic test IDs or dummy values whenever possible. Avoid logging full request/response bodies by default.

### 9.2. Mask, Redact, and Hash

- **Mask:** obscure part of a value when partial recognition is still needed.
- **Redact:** strip sensitive portions completely.
- **Hash/tokenize:** substitute a stable token when records must be correlated without exposing original values.

Do not hash passwords or tokens into logs as a default workaround; hashes can still enable correlation or guessing risks. Follow organizational security and data policies.

### 9.3. Redact Before Storing and Sharing

Best practice is stopping secrets from entering logs at the source. Pipeline redaction filters act as defense in depth, not an excuse to log every payload. Inspect:

- Log messages.
- Structured fields.
- Exception messages.
- Stack traces.
- HTTP headers.
- Test attachments.
- Browser console/network captures.

### 9.4. Access Control and Retention

Evidence may contain internal or production context. Enforce:

- Role- and purpose-based access controls.
- Appropriate retention periods.
- Access auditing for sensitive data.
- Deletion or anonymization once retention expires.
- Never sending logs/traces to unapproved external services.

## 10. Noise, Overlogging, and Common Observability Pitfalls

### 10.1. Logging Too Much

Overlogging drives up storage, ingestion, and query costs while drowning out critical events. Logging every loop iteration, payload, or method entry at `INFO` produces millions of unhelpful lines.

Solutions:

- Select meaningful events.
- Use `DEBUG` for controlled troubleshooting detail.
- Apply appropriate sampling to traces/logs.
- Keep `ERROR`/`WARN` rich in context.
- Eliminate duplicate logs.

### 10.2. Logging Too Little Context

A line saying `operation failed` without service, ID, error code, or timestamp is nearly useless. Include just enough context to pinpoint the request and component.

### 10.3. Logging the Same Exception at Every Layer

If an exception is logged in the service, controller, middleware, and global handler, one failure creates four `ERROR` logs. This inflates noise and skews alert counts.

Designate one layer responsible for logging the full exception. Other layers may enrich context or rethrow without dumping the same stack trace again unless new information is added.

### 10.4. Treating Log Messages as an API Contract

Tests asserting exact log wording break whenever phrasing is edited or localized. Assert error codes, state, or public response contracts where those form the actual contract. Logs support investigation, not default test interfaces.

### 10.5. Inconsistent Timestamps

Offset-less local logs, mismatched timestamp precision, or clock skew create misleading ordering. Standardize timestamps and use traces/IDs to link events.

### 10.6. Dropped Correlation IDs

If the gateway assigns a request ID yet the worker logs no linked ID, the trace breaks. Audit propagation across HTTP, queues, schedulers, and callbacks.

### 10.7. Lost or Improperly Wrapped Stack Traces

Catching an exception and throwing a new one without chaining the cause erases the root error. Conversely, logging the stack trace, rethrowing, and logging again everywhere creates duplicates. Preserve causes and choose a responsible logging boundary.

### 10.8. Reports Missing Build/Environment Context

Without build IDs, config versions, or fixture references, results cannot be reproduced. Wire metadata collection into the test harness automatically.

### 10.9. False Confidence from Dashboards

A green dashboard might reflect tests passing only on retry while hiding initial failures—or simply delayed log ingestion. Always check data sources, freshness, and metric semantics.

## 11. Investigation Workflow from a Test Failure

A repeatable workflow:

1. **Read the test report:** identify test ID, objective, expected/actual, run, build, and environment.
2. **Validate the run:** verify fixtures, preconditions, configs, and dependencies.
3. **Grab correlation/request/operation IDs:** isolate the exact failing execution.
4. **Query logs by ID and time window:** start at the ingress component and follow downstream.
5. **Open the distributed trace:** spot slow, failed, or disconnected spans.
6. **Read the exception chain/stack trace:** find throw sites, wrap/catch boundaries, and root causes.
7. **Compare expected/actual against state:** check responses, database/read models, or event evidence where authorized.
8. **Reproduce under control:** hold build, data, config, and trigger conditions constant.
9. **Narrow the scope:** vary one factor deliberately and record results.
10. **File a defect report:** document steps, evidence, impact, reproducibility, and clearly labeled hypotheses.

Do not start by searching the entire system for the keyword `ERROR`. Use IDs and time windows to scope data first, then expand as needed.

## 12. Worked Debugging Trace: Submission Creates Two Records

### 12.1. Symptom in the Test Report

Test case `SUB-IDEMP-07` verifies that retrying with the same operation key does not create duplicate submissions.

~~~text
Run ID: run-ci-20261214-0842
Test: SUB-IDEMP-07
Build: submission-api 3.6.1 / worker 2.9.0
Environment: integration-qa-02
Fixture: submission-retry-v4
Expected: exactly 1 submission for operation op-sub-104
Actual:   2 submissions, IDs sub-501 and sub-502
Status: FAIL
Request IDs: req-1001, req-1002
Operation ID: op-sub-104
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
~~~

The report shows a single operation split across two distinct requests, with API and worker build versions recorded separately.

### 12.2. Logs by Request

~~~json
{
  "timestamp": "2026-12-14T08:42:10.100Z",
  "severity": "INFO",
  "event_name": "submission.create_started",
  "service": "submission-api",
  "service_version": "3.6.1",
  "request_id": "req-1001",
  "operation_id": "op-sub-104",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "fixture_id": "submission-retry-v4"
}
~~~

~~~json
{
  "timestamp": "2026-12-14T08:42:10.145Z",
  "severity": "INFO",
  "event_name": "submission.persisted",
  "service": "submission-api",
  "service_version": "3.6.1",
  "request_id": "req-1001",
  "operation_id": "op-sub-104",
  "submission_id": "sub-501"
}
~~~

~~~json
{
  "timestamp": "2026-12-14T08:42:10.180Z",
  "severity": "WARN",
  "event_name": "submission.response_write_failed",
  "service": "gateway",
  "request_id": "req-1001",
  "operation_id": "op-sub-104",
  "reason_code": "CLIENT_CONNECTION_CLOSED"
}
~~~

~~~json
{
  "timestamp": "2026-12-14T08:42:10.420Z",
  "severity": "INFO",
  "event_name": "submission.create_started",
  "service": "submission-api",
  "service_version": "3.6.1",
  "request_id": "req-1002",
  "operation_id": "op-sub-104",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "retry_attempt": 2
}
~~~

Both requests share the same operation ID and trace context while having distinct request IDs. The first log sequence shows the record persisted before the response was lost. The second request arrived shortly afterward.

### 12.3. Trace and Stack Trace

The trace shows:

~~~text
gateway.receive req-1001
  submission-api.create
    database.insert sub-501
  gateway.response_write_failed

gateway.receive req-1002
  submission-api.create
    database.insert sub-502
~~~

Stack trace from the second request:

~~~text
DuplicateSubmissionDetected: operation already has a persisted submission
  at SubmissionRepository.insert(SubmissionRepository.java:142)
  at SubmissionService.create(SubmissionService.java:88)
  at SubmissionController.post(SubmissionController.java:51)
~~~

Here the exception is thrown in the repository, passes through the service and controller. Check the cause chain and preceding logs to understand why the service failed to return the earlier operation's result. The stack trace shows where the exception occurred, while logs/traces reveal the sequence of requests and persistence.

### 12.4. Controlled Investigation

The team checks:

1. Build and config for both requests are identical.
2. Both requests carry the same operation ID/idempotency key.
3. Initial fixture contained no submission.
4. The first request committed its record before the response connection closed.
5. The second request failed to look up the existing operation prior to inserting.
6. The database lacked a matching unique constraint on the operation key.

Evidence points toward an idempotency/persistence defect. This conclusion is grounded in logs, traces, stack traces, and database state in the test environment; verify source code and contracts before recording an official root cause.

### 12.5. Additional Evidence to Archive

- Full test report and run artifacts.
- Redacted requests/responses for both attempts.
- Trace ID, request IDs, operation ID.
- Both submission IDs and authorized query references.
- Build/deployment/schema versions.
- Fixture and fault-injection configuration.
- Stack trace with exception causes.

Do not attach full database dumps or real tokens. Archive only the minimum data needed to prove conditions and consequences.

## 13. Example Log and Test Report Configuration

### 13.1. Log Events in Code

~~~python
def create_submission(command, repository, logger):
    logger.info(
        "submission.create_started",
        extra={
            "event_name": "submission.create_started",
            "operation_id": command.operation_id,
            "assignment_id": command.assignment_id,
            "student_ref": command.student_ref,
        },
    )

    try:
        result = repository.create(command)
        logger.info(
            "submission.created",
            extra={
                "event_name": "submission.created",
                "operation_id": command.operation_id,
                "submission_id": result.id,
            },
        )
        return result
    except RepositoryError:
        logger.exception(
            "submission.create_failed",
            extra={
                "event_name": "submission.create_failed",
                "operation_id": command.operation_id,
                "error_code": "SUBMISSION_PERSISTENCE_FAILED",
            },
        )
        raise
~~~

This is illustrative code; how `extra` is passed and structured logs are formatted depends on the logging framework. Ensure formatters never dump full commands, payloads, or sensitive fields. `logger.exception` typically attaches the stack trace at the catch site; use it only at the layer responsible for logging failures.

### 13.2. JSON Test Report Example

~~~json
{
  "run_id": "run-ci-20261214-0842",
  "test_case_id": "SUB-IDEMP-07",
  "objective": "Retrying with the same operation key does not create duplicate submissions",
  "status": "FAIL",
  "started_at": "2026-12-14T08:42:09.900Z",
  "finished_at": "2026-12-14T08:42:11.010Z",
  "build": {
    "submission_api": "3.6.1",
    "worker": "2.9.0",
    "commit": "4f2a9c1"
  },
  "environment": {
    "id": "integration-qa-02",
    "namespace": "run-ci-20261214-0842",
    "timezone": "UTC"
  },
  "fixture": "submission-retry-v4",
  "expected": "1 submission for operation op-sub-104",
  "actual": "2 submissions: sub-501 and sub-502",
  "operation_id": "op-sub-104",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_ids": ["req-1001", "req-1002"],
  "artifacts": [
    "artifact://run-ci-20261214-0842/logs",
    "artifact://run-ci-20261214-0842/trace",
    "artifact://run-ci-20261214-0842/stacktrace"
  ]
}
~~~

Artifact URIs here merely illustrate referencing. Real reports must use links or IDs issued by the organization's artifact store.

## 14. Practice Exercise: Localizing a Fault via Logs and Stack Traces

An automated test verifies that when an instructor grades an assignment, the score is persisted and the dashboard updates within the contract SLA.

Test report:

~~~text
Run: run-qa-2207
Test: GRADE-ASYNC-03
Build: grading-api 5.2.0, grade-worker 5.1.4
Environment: staging-qa
Expected: grade_status = PUBLISHED within 30 seconds
Actual: grade_status = PENDING after 30 seconds
Status: FAIL
Operation ID: op-grade-88
Trace ID: 8a1f0b2c3d4e5f60718293a4b5c6d7e8
~~~

Log excerpt:

~~~text
14:00:00.010Z INFO grading-api grade.publish_requested operation=op-grade-88
14:00:00.040Z INFO grading-api outbox.recorded event=evt-880
14:00:00.100Z INFO outbox-publisher event.sent event=evt-880
14:00:00.180Z INFO grade-worker message.received event=evt-880
14:00:00.210Z ERROR grade-worker grade.persist_failed event=evt-880
~~~

Stack trace:

~~~text
GradePersistenceException: could not save published grade
  caused by: DatabaseTimeoutException: statement deadline exceeded
    at GradeRepository.updateStatus(GradeRepository.java:91)
    at GradeHandler.handle(GradeHandler.java:57)
    at MessageListener.onMessage(MessageListener.java:34)
~~~

### Questions

1. What key information does the test report already provide?
2. How far did the event travel according to the logs?
3. What location and cause does the stack trace point to?
4. What additional evidence is needed to distinguish a database timeout from worker version incompatibility?
5. Can we conclude the event was lost?
6. Which details must be redacted before sharing?

### Suggested Solutions

**1. Test report:** provides test/run IDs, objective, expected/actual, builds for both API and worker, environment, operation ID, and trace ID. It reveals that API and worker builds have different versions—a clue worth checking, though not yet a conclusion.

**2. Logs:** the API received the request, recorded the outbox entry, the publisher sent the event, and the worker received the event and logged a persistence error. Current evidence therefore shows the event was published and received by the worker; the issue appears to sit in post-receipt processing/persistence.

**3. Stack trace:** the exception occurs in `GradeRepository.updateStatus`, called from `GradeHandler` and `MessageListener`. The cause is `DatabaseTimeoutException: statement deadline exceeded`. Inspect SQL/transactions and database telemetry.

**4. Additional evidence:** database call span timing and status; database logs/metrics; query duration/lock waits; worker deployment ID and schema version; event schema version; retry counts; consumer offset/ack state; full trace; and migration status. Cross-check builds/versions against the compatibility contract.

**5. Cannot conclude the event was lost:** logs confirm the worker received the event. The event may be retried or unacknowledged; inspect broker acknowledgments and dead-letter state for final delivery status.

**6. Redaction:** access tokens, cookies, connection strings, database credentials, student submission content, emails, or personal info. Keep test IDs and error codes sufficient to correlate evidence.

## 15. Common Mistakes When Using Logs, Traces, and Reports

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Logging only “failed” | Unknown event, component, or cause | Use event names, error codes, and context |
| Missing request/operation ID | Cannot correlate log lines | Propagate context across boundaries |
| Offset-less local timestamps | Out-of-order log merging | Use UTC or offset-aware timestamps |
| Logging full payloads | Data leaks and higher cost | Allowlist fields, redact at source |
| Logging exceptions at every layer | Duplicate stack traces and alert noise | Pick one responsible logging layer |
| Catching exceptions and dropping cause | Lost root cause | Preserve the exception chain |
| Test reports missing build info | Cannot reproduce exact version | Collect build/deployment metadata automatically |
| Retries erasing first failure | Masks flaky/race conditions | Retain artifacts for every attempt |
| Traces not propagated over queues | Broken async workflows | Propagate trace context in messages |
| Asserting on log wording | Tests break on text edits | Assert public state/error codes |
| Overlogging at `INFO` | Critical events get buried | Tune levels, sampling, and meaningful events |
| Delayed dashboard data | Wrong conclusions from stale metrics | Display freshness and source |
| Unvalidated client-supplied IDs | Log injection or colliding IDs | Validate, bound, and regenerate when needed |
| Stack trace mismatched with source | Points to wrong line numbers | Use matching build and symbols/source maps |

## 16. Checklist Before Concluding from Evidence

### Test Report

- [ ] Includes run ID, test case ID, and objective?
- [ ] Includes specific expected/actual values?
- [ ] Records status and every retry attempt?
- [ ] Records build, deployment, and environment?
- [ ] Records fixture, preconditions, and test data references?
- [ ] Includes request/operation/trace IDs and artifact references?

### Logs and Traces

- [ ] Logs contain event name, severity, and component?
- [ ] Timestamps have clear formats and timezones?
- [ ] Context propagates across HTTP, queues, and workers?
- [ ] Traces/spans show boundaries and durations?
- [ ] Can request IDs be distinguished from operation IDs?
- [ ] Logs avoid duplicates and excessive noise?

### Exceptions and Stack Traces

- [ ] Exception type/message recorded?
- [ ] Cause chain preserved?
- [ ] Throw, catch, and translation boundaries identified?
- [ ] Stack trace matches the exact build/source?
- [ ] Async context linked via trace/correlation metadata?

### Security and Evidence Quality

- [ ] Secrets and personal data redacted?
- [ ] Artifacts have proper access controls and retention?
- [ ] Evidence linked to the exact run and attempt?
- [ ] Metadata reflects accurate versions for every component?
- [ ] Hypotheses clearly separated from verified facts?

**Key Takeaway:** Test reports tell you the check and its conditions; logs tell you events; stack traces show the exception call path; distributed traces connect components across an operation. Link them with run, request, operation, correlation, and trace IDs; use standardized timestamps with build/environment metadata; preserve exception causes; record specific expected/actual values; and redact sensitive data before saving or sharing. Structured, well-scoped logs pinpoint failures; overlogging, missing context, or retries discarding evidence obstruct investigation. Conclude a cause only when multiple consistent sources of evidence support that conclusion.
