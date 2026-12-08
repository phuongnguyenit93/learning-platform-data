# Observability and Logging

## 1. Observability in DSL Execution

A DSL (*Domain-Specific Language*) is typically executed by an interpreter, virtual machine, rule engine, or workflow runtime. When a DSL program runs, operators need to know which steps it took, why a rule was selected, which data led to the result, where time was spent, and where errors occurred.

**Observability** is the ability to infer the internal state and behavior of a system from the signals it emits. In a DSL runtime, observability helps answer questions such as:

- Which execution is running and on which DSL version?
- Which rules or workflow steps were evaluated?
- Did a rule's condition evaluate to true or false?
- Which actions were invoked and how long did they take?
- Which data was read or modified?
- Why did an execution fail, retry, time out, or get cancelled?
- Was a slow request caused by the parser, semantic evaluation, host service, or database?
- Which user or system modified a rule and deployed that version?

Three commonly used signals are **logs, metrics, and traces**:

| Signal | Question Answered | Example in DSL |
|---|---|---|
| Logs | What happened at a point in time? | Rule `discount-rule` evaluated and returned false |
| Metrics | How does behavior change over time? | Run counts, error rates, p95 execution duration |
| Traces | Which components did a request traverse? | API → DSL runtime → rule → inventory service |

The three signals complement one another. Logs provide detailed events, metrics reveal trends and magnitudes, and traces show timing relationships across steps within a single request.

Observability and logging are part of runtime design. If logging is added only after an incident occurs, execution IDs, source mappings, or version info needed to reconstruct behavior may already be missing.

## 2. Distinguishing Logs, Metrics, Traces, and Audits

### 2.1. Logs

A log is a record of an event or state at a point in time. Example:

~~~json
{
  "timestamp": "2026-11-15T10:30:00Z",
  "level": "INFO",
  "event": "rule.evaluated",
  "execution_id": "exec-7f31",
  "rule_id": "large-order",
  "result": true,
  "duration_ms": 2.4
}
~~~

Logs typically contain a timestamp, severity, event name, context, and descriptive data. Structured logs store data in fields so they can be filtered and queried.

### 2.2. Metrics

Metrics are numerical measurements aggregated over time or by group. Examples:

- DSL executions per minute.
- Execution success rate.
- Error counts by rule ID.
- Rule evaluation duration.
- Retry counts.
- Queue depth.
- Active execution count.

Metrics are typically stored as time series. Metric labels should not use unboundedly varying values such as execution ID or user ID, because the number of time series can grow without bound (*high cardinality*).

### 2.3. Traces

A trace represents the journey of a request or execution across multiple components. A trace consists of spans; each span has start and end times, parent-child relationships, and metadata.

Example:

~~~text
HTTP request
  └── DSL execution
       ├── Parse / load compiled rule
       ├── Evaluate rule: eligibility
       ├── Call inventory service
       └── Evaluate rule: apply-discount
~~~

Traces help pinpoint where time is consumed and which executions are impacted by downstream failures.

### 2.4. Audit Records

Audit records capture significant actions requiring accountability, such as:
- Who created or edited a rule.
- Who approved and deployed a new version.
- Which version was activated or rolled back.
- Who modified capabilities or permissions.
- Which execution requested a sensitive business action.

Auditing serves accountability and investigation. It carries different integrity, access-control, and retention requirements than ordinary operational logs.

Ordinary logs should not be treated as a trustworthy audit trail if they can be modified or deleted without controls.

## 3. Observability Goals at the DSL Runtime Level

The runtime should emit enough signals for users and operations teams to understand behavior without reading the entire implementation source code.

Key goals:

1. **Lifecycle tracking:** know when executions start, finish, fail, time out, or are cancelled.
2. **Decision explanation:** know which rules were considered, what conditions produced, and which branches were taken.
3. **Error localization:** link exceptions to rules, expressions, source files, and line/column numbers.
4. **Performance measurement:** distinguish time spent parsing, evaluating, calling host functions, and doing I/O.
5. **Side-effect tracking:** know which capabilities were called and their outcomes at a permitted recording level.
6. **Audit support:** tie critical actions to actors, versions, and executions.
7. **Anomaly detection:** recognize spikes in error rates, timeouts, retries, or resource usage.
8. **Incident reproduction:** persist enough metadata to reconstruct execution conditions when incidents happen.

Detail level should depend on the environment. Development can enable per-expression tracing; production typically uses event logs and selective tracing to control cost and data volume.

## 4. Lifecycle of an Execution

A DSL execution can pass through these states:

~~~text
CREATED
   |
   v
QUEUED
   |
   v
STARTED
   |
   v
RUNNING
   |--------------------|
   v                    v
SUCCEEDED             FAILED
   |
   +----> CANCELLED (if cancelled while running)
~~~

Depending on the runtime, states like `RETRYING`, `TIMED_OUT`, `REJECTED`, or `PARTIALLY_COMPLETED` may also exist. Terminal states and valid state transitions must be clearly defined.

An event log for a lifecycle:

~~~json
{"event":"execution.created","execution_id":"exec-7f31"}
{"event":"execution.started","execution_id":"exec-7f31","dsl_version":"3.2"}
{"event":"execution.succeeded","execution_id":"exec-7f31","duration_ms":18.7}
~~~

Each execution needs a stable identifier to correlate events. If one request spawns multiple child executions, a parent execution ID or trace ID should be included.

### 4.1. Execution ID

The execution ID identifies a specific run. Do not use a rule name as an execution ID because the same rule can run concurrently many times.

The ID can be generated at the API gateway or DSL runtime. It must propagate across components and appear in logs, traces, and error reports.

### 4.2. Trace ID and Span ID

A Trace ID links spans belonging to the same distributed request. A Span ID identifies a specific operation. Execution ID is a DSL domain identifier; Trace ID is an observability identifier. The two IDs can be linked, though they should not be assumed identical by default.

### 4.3. Parent-Child Executions

A workflow can invoke sub-workflows or other rules. In that case:
- Parent execution ID identifies the calling execution.
- Child execution ID identifies the child execution.
- Trace parent span establishes timing relationships.
- Rule/workflow version identifies which content ran.

This distinguishes nested calls from independent executions.

## 5. Designing an Event Model for a DSL

Rather than logging free-form sentences everywhere, the runtime should define a set of events with stable names and schemas.

Common events:

| Event | When Emitted | Useful Fields |
|---|---|---|
| `execution.created` | Execution created | `execution_id`, `actor`, `request_id` |
| `execution.started` | Execution starts | `dsl_version`, `runtime_version` |
| `execution.completed` | Execution finishes | `status`, `duration_ms` |
| `execution.failed` | Execution fails | `error_code`, `phase`, `source_location` |
| `rule.matched` | Rule pattern matches | `rule_id`, `match_count` |
| `rule.evaluated` | Condition evaluated | `rule_id`, `result`, `duration_ms` |
| `step.started` | Workflow step starts | `step_id`, `attempt` |
| `step.completed` | Step finishes | `step_id`, `duration_ms` |
| `capability.called` | Host capability called | `capability`, `duration_ms` |
| `state.changed` | State mutated | `entity_type`, `changed_fields` |
| `execution.cancelled` | Execution cancelled | `reason`, `actor` |
| `resource.limit_exceeded` | Limit exceeded | `limit_name`, `observed_value` |

Event names must stay consistent across runtime versions. When schemas change, versioning or compatibility policies are needed so consumers do not break.

### 5.1. Events Are Not Synonymous with Log Lines

An event is structured data with stable meaning. It can be sent to a logger, tracing system, message broker, or audit store. A log line is merely one representation of an event.

Designing the event model first lets the runtime swap logging backends without changing DSL semantics.

### 5.2. Do Not Log Every Node by Default

An AST can contain thousands of nodes. Writing a log entry for every node in production generates massive data volume, raises latency, and inflates storage costs.

Choose appropriate instrumentation levels:
- Execution-level events for every run.
- Rule/step events for diagnostically valuable points.
- Expression-level traces enabled only via sampling, debug mode, or targeted executions.

## 6. Structured Logging

### 6.1. Why Structured Logs?

Plain-text logs:

~~~text
Rule large-order evaluated true in 2.4ms for execution exec-7f31
~~~

are readable but hard to query reliably. If formatting changes, log parsers can break.

Structured logs store distinct fields:

~~~json
{
  "event": "rule.evaluated",
  "execution_id": "exec-7f31",
  "rule_id": "large-order",
  "result": true,
  "duration_ms": 2.4
}
~~~

You can filter by rule ID, count true/false outcomes, or aggregate durations without parsing prose.

### 6.2. Standard Fields

A runtime log schema may include:

| Field | Meaning |
|---|---|
| `timestamp` | Time of event |
| `level` | Severity level |
| `event` | Stable event name |
| `service` | Service or runtime emitting the event |
| `environment` | `dev`, `staging`, `production` |
| `execution_id` | DSL run |
| `trace_id` | Distributed trace |
| `span_id` | Current span |
| `parent_execution_id` | Parent execution if any |
| `dsl_version` | Language or module version |
| `rule_id` | Rule being processed |
| `step_id` | Workflow step |
| `source_uri` | Source file or resource |
| `source_range` | Location in source |
| `duration_ms` | Duration |
| `status` | Outcome |
| `error_code` | Stable error code |

Not every event needs every field. Schemas should require core fields and allow controlled optional fields.

### 6.3. Context Propagation

Context includes information that must propagate across calls:
- Execution ID.
- Trace/span context.
- Tenant or workspace ID in an authorized identifier form.
- Actor or service identity.
- DSL version.
- Deadline and cancellation signal.

When the DSL calls host functions, context should propagate automatically or through an explicit API. Individual helpers should not regenerate execution IDs, which breaks log correlation.

### 6.4. Correlation ID

A Correlation ID links logs of a business request across multiple services. It can be read from request headers or generated at the system edge.

Client-supplied IDs must be validated and length-bounded. Do not insert arbitrary unescaped or unvalidated strings directly into logs, as that enables log injection.

## 7. Log Levels and Usage Policies

Common levels:

| Level | When Used | Example |
|---|---|---|
| `TRACE` | Very fine-grained step details | Intermediate expression values during debugging |
| `DEBUG` | Development diagnostics | Rule matches and scope lookups |
| `INFO` | Normal operational events | Execution completed |
| `WARN` | Unusual situation that continues | Rule skipped due to missing optional field |
| `ERROR` | An operation failed | Execution failed due to capability timeout |
| `FATAL` | Runtime cannot continue serving | Critical runtime initialization failure |

Do not log every false rule evaluation at `WARN`. A false condition can be completely normal business rule behavior. Log levels reflect abnormality or actionability, not Boolean outcomes.

A sensible policy:
- `INFO` for execution lifecycle and significant actions.
- `DEBUG` for rule decisions and scope details.
- `TRACE` for expression-level details.
- `WARN` for retries, fallbacks, or recoverable missing configuration.
- `ERROR` for failed executions or operations.

Log levels can vary by environment, yet must never alter program semantics.

## 8. Observing Rule Engines

A rule engine needs to explain why a rule was selected or not selected.

Example:

~~~text
rule "eligible-customer" {
    when customer.active and customer.balance > 0
    then grantBenefit(customer)
}
~~~

A detailed trace can record:
- Rule ID and version.
- Evaluation start time.
- Outcome of each predicate when debug is enabled.
- Combined condition outcome.
- Whether the action was invoked or skipped.
- Evaluation duration.
- Diagnostics if an expression fails.

### 8.1. Rule Matched vs. Rule Fired

Two concepts must be distinguished:
- **Matched:** the pattern or lookup condition matched data so the rule is considered.
- **Fired:** the rule's action actually executed.

A rule may match without firing due to a false guard, priority, conflict resolution, or salience policies. Logs should indicate the specific stage so operators understand why the action did not run.

### 8.2. Explaining Conditions

An execution explanation can be provided:

~~~text
Rule: eligible-customer
customer.active = true
customer.balance > 0 = false
overall condition = false
action = skipped
~~~

This explanation helps debug business rules. However, data values can be sensitive; production should prefer recording outcomes and field names, displaying raw values only when authorized.

### 8.3. Priority and Conflict Resolution

If multiple rules match simultaneously, the engine may select by priority or conflict set. Events should record:
- Candidate rules.
- Selected rule.
- Reason other rules were deferred or skipped.
- Execution order if meaningful.

There is no need to log the entire candidate set on every execution under high volume. Detailed tracing can be enabled selectively for executions under investigation.

## 9. Observing Workflows and State Machines

Workflows have multiple steps, transitions, and states. Events should reveal:
- Which step started.
- Which step completed.
- Which transition was taken.
- Retry attempt number.
- Timeout deadline.
- Which compensation was called.
- Which state the workflow is currently in.

Log example:

~~~json
{"event":"step.started","execution_id":"exec-91","step_id":"reserve-stock","attempt":1}
{"event":"step.completed","execution_id":"exec-91","step_id":"reserve-stock","duration_ms":34,"status":"SUCCEEDED"}
{"event":"step.started","execution_id":"exec-91","step_id":"capture-payment","attempt":1}
{"event":"step.failed","execution_id":"exec-91","step_id":"capture-payment","error_code":"PAYMENT_TIMEOUT"}
{"event":"step.started","execution_id":"exec-91","step_id":"release-stock","attempt":1,"kind":"COMPENSATION"}
~~~

### 9.1. Retries

During retries, distinguish:
- A single execution with multiple attempts.
- A single step with multiple attempts.
- Whether a retry creates a new execution ID or keeps the old ID.

Typically, one retains the execution ID, increments the attempt number, and opens a new span per attempt. This enables calculating retry rates and total durations.

### 9.2. Timeouts and Cancellation

Timeouts and cancellations are different causes:
- Timeout: the deadline expired.
- Cancellation: an actor or parent execution requested stopping.

Logs should include reason, deadline, actor, or parent signal if available. Do not log everything generically as "execution failed".

### 9.3. Durable Workflows

A workflow can run for hours or days. Do not keep a single span open continuously for the entire duration if the tracing backend imposes limits. Create spans per execution segment, persist execution state, and correlate via Trace ID or Workflow ID.

## 10. Measuring Performance with Metrics

### 10.1. Core Metrics

| Metric | Typical Type | Meaning |
|---|---|---|
| `dsl_executions_total` | Counter | Total number of executions |
| `dsl_execution_failures_total` | Counter | Total number of failed executions |
| `dsl_execution_duration_seconds` | Histogram | Distribution of run durations |
| `dsl_rule_evaluations_total` | Counter | Number of rule evaluations |
| `dsl_rule_duration_seconds` | Histogram | Rule evaluation duration |
| `dsl_step_retries_total` | Counter | Number of step retries |
| `dsl_active_executions` | Gauge | Currently running executions |
| `dsl_queue_depth` | Gauge | Queued executions |
| `dsl_capability_calls_total` | Counter | Number of capability invocations |
| `dsl_resource_limit_hits_total` | Counter | Number of resource limit hits |

Metrics need clear units and semantics. For example, durations use seconds in metrics systems for easy aggregation and consistency.

### 10.2. Counters, Gauges, and Histograms

- **Counter:** monotonically increasing, e.g., completed execution count.
- **Gauge:** can go up or down, e.g., active execution count.
- **Histogram:** records observation distributions, e.g., execution duration.

Histograms allow computing percentiles like p50, p95, and p99 depending on the system. Averages can hide very slow executions, so tail latency must be monitored.

### 10.3. Cardinality

Metric labels should use bounded or controlled sets of values:
- Environment.
- Runtime version.
- Result status.
- Rule group.
- Error category.

Avoid using execution ID, trace ID, raw user ID, or input values as labels. Those belong in controlled logs or traces.

### 10.4. SLOs and Alerts

An SLO may specify:
- 99.9% of executions complete successfully within a defined window.
- p95 duration stays below a threshold.
- Timeout rate remains below a limit.
- Queue delay does not exceed an allowable duration.

Alerts should tie to concrete operational actions. Alerting on every single failure causes noise; use rates, time windows, and impact thresholds.

## 11. Distributed Tracing and Host Capabilities

DSL runtimes often call host application services or APIs. Tracing connects processing time inside the DSL with time spent in external services.

Example:

~~~text
HTTP /orders
  └── evaluate DSL
       ├── rule: validate-order
       ├── capability: inventory.reserve
       │    └── HTTP inventory service
       └── capability: payment.capture
            └── HTTP payment service
~~~

### 11.1. Span Boundaries

Create spans for meaningful operations:
- The overall DSL execution.
- Each significant workflow step.
- Each capability call.
- Significant I/O or query operations.

It is unnecessary to create spans for every arithmetic expression because overhead and span counts can become huge.

### 11.2. Context Propagation Across Capabilities

When the runtime invokes a capability, pass trace context to the client library so downstream services continue the same trace. Without context propagation, traces fragment into unrelated pieces.

### 11.3. Exceptions and Span Status

When an operation fails, the span must record status/error per tracing system conventions. Keep error codes stable and avoid placing full sensitive payloads into exception events.

## 12. Source Mapping and Execution Explanations

A useful runtime connects execution data back to locations in DSL source.

Example:

~~~text
rules/pricing.dsl:18:9
rule "large-order"
when order.total >= threshold
     ^^^^^^^^^^^^^^^^^^^^^^^^^
~~~

### 12.1. Source Spans

AST nodes should retain:
- Source URI or file ID.
- Start offset.
- End offset.
- Line and column.
- Optional mappings back to macros or generated source.

When the interpreter evaluates a node, the runtime can attach the source span to events or diagnostics.

### 12.2. Compiled Artifacts

If the DSL compiles to bytecode or native code, debug metadata is needed to map instructions back to source nodes. If an optimizer merges or eliminates nodes, mappings may be many-to-one or lack a direct single position.

### 12.3. Explain API

The runtime can expose an API returning structured explanations:

~~~json
{
  "execution_id": "exec-7f31",
  "rule_id": "large-order",
  "decision": "FIRED",
  "condition_result": true,
  "source": {
    "uri": "rules/pricing.dsl",
    "line": 18,
    "column": 9
  },
  "duration_ms": 2.4
}
~~~

An Explain API is valuable for admin UIs and customer support. It should be separated from raw debug logs to maintain a stable schema and access control.

## 13. Logging Errors and Exceptions

### 13.1. Error Categories

Categorize errors by phase:
- Parse error.
- Semantic validation error.
- Type error.
- Runtime evaluation error.
- Capability error.
- Timeout.
- Cancellation.
- Resource limit exceeded.
- Internal runtime failure.

Error codes should remain stable across versions so dashboards and automation can classify them.

### 13.2. Diagnostic Fields

An error event may include:

~~~json
{
  "event": "execution.failed",
  "execution_id": "exec-7f31",
  "error_code": "DSL-CAPABILITY-004",
  "phase": "CAPABILITY_CALL",
  "rule_id": "reserve-stock",
  "source_uri": "rules/order.dsl",
  "line": 22,
  "column": 5,
  "retryable": true
}
~~~

Full stack traces need not be logged everywhere. Stack traces can leak internal details, file paths, or sensitive data. Store detailed exceptions in a controlled location and log a reference ID.

### 13.3. Root Causes and Cascading Errors

A capability timeout can fail a step, fail a workflow, and cause a request to return an error. If every layer logs independently as an unrelated error, dashboards may count one incident as many errors.

Link the cause chain:
- Root error code.
- Parent operation.
- Child span.
- Retry attempt.
- Final execution status.

One root error event can be logged alongside higher-level status events referencing the same cause ID.

### 13.4. Retryable vs. Non-Retryable

Error events should indicate whether retrying is permitted by runtime policy. However, retries must account for idempotency and side effects. A payment capture that succeeded on the provider side before the response timed out may be unsafe to call again without an idempotency key.

## 14. Privacy and Data Protection in Logs

Logs can inadvertently store personal data, secrets, or sensitive business information. Observability must follow data minimization principles.

### 14.1. Data Minimization

Log only the fields needed for operations and investigation. Examples:
- Log a tokenized customer reference instead of email or phone number.
- Log item count instead of the entire product list.
- Log predicate outcomes instead of the entire input object.
- Log capability name and status instead of request bodies.

### 14.2. Redaction and Masking

Schema-aware redaction can be applied:
- Hide passwords, tokens, and API keys.
- Partially mask emails or account numbers if identification is genuinely required.
- Strip authentication headers.
- Block fields classified as secret.
- Escape newlines and control characters to prevent log injection.

Redaction should happen before data leaves for the log backend, not merely in the dashboard UI.

### 14.3. Access Control

Enforce role-based access:
- Operators view execution statuses and metrics.
- Developers view diagnostics and source mappings.
- Security/audit roles view audit records.
- Tenant users view only executions belonging to authorized tenants.

Do not assume everyone permitted to view logs is permitted to view DSL source or context data.

### 14.4. Retention and Deletion

Specify:
- Operational log retention duration.
- Audit record retention duration.
- How to delete or anonymize data upon valid request.
- How copies in backups and archives are handled.
- How trace links are preserved after detailed data expires.

Retention should match system purpose and data governance policies.

## 15. Log Injection and Untrusted Data

DSL source, identifiers, string literals, and input contexts can be user-supplied. If concatenated directly into log text, newline or escape characters can forge log entries.

For example, an identifier or string containing a newline can inject a fake log line if the logger does not encode it properly.

Mitigations:
- Use structured logging instead of string concatenation.
- Escape control characters.
- Cap field lengths.
- Normalize encoding.
- Omit raw source from logs by default.
- Validate client-supplied data before using it as a correlation ID or label.
- Prevent source text from overwriting system fields like severity or timestamp.

The log backend also needs write restrictions and tamper resistance when audits require integrity.

## 16. Sampling and Cost Control

Detailed traces and debug logs can produce large volumes of data.

### 16.1. Head-Based Sampling

Sampling decisions are made at the start of a trace. For instance, capture a small fraction of successful requests, while always capturing requests matching predefined priority criteria.

The advantage is simplicity and early cost reduction. The limitation is not knowing whether a request will fail before deciding.

### 16.2. Tail-Based Sampling

Decisions are made after the trace has complete data. Priority can favor:
- Traces with errors.
- Traces exceeding latency thresholds.
- Traces with multiple retries.
- Traces belonging to an investigation group.

This is effective, though it requires buffering and resources to hold traces until the decision is made.

### 16.3. Log Sampling

High-frequency repetitive events can be sampled, while retaining:
- Error events.
- Important state transitions.
- Audit records.
- Resource-limit events.
- A sample of successes as a baseline.

Audit records must never be randomly dropped by sampling if policy requires complete recording.

### 16.4. Dynamic Verbosity

The runtime can allow enabling debug logging for:
- A specific execution ID.
- A specific rule ID.
- An approved tenant.
- A short time window.
- An investigation request.

Auto-expiration timeouts and permission limits are required to avoid accidentally leaving verbose tracing enabled system-wide.

## 17. Separating Operational Logs, Debug Traces, and Audits

These three data streams serve distinct purposes:

| Kind | Goal | Characteristics |
|---|---|---|
| Operational logs | Operations and incident handling | Can be sampled, shorter retention |
| Debug traces | Detailed execution analysis | Can be very large, enabled selectively |
| Audit records | Accountability | Integrity-protected, access-controlled, policy-governed retention |

Do not apply the same storage policy to all three. Audits may need append-only storage or integrity protection; debug traces may only need short retention.

## 18. Example: Structured Logging for a DSL Runtime

A conceptual interface:

~~~java
interface DslObserver {
    void onExecutionStarted(ExecutionContext context);
    void onRuleEvaluated(RuleEvent event);
    void onStepCompleted(StepEvent event);
    void onExecutionFailed(ExecutionError error);
}
~~~

The runtime emits events:

~~~java
observer.onExecutionStarted(context);

try {
    RuleResult result = engine.evaluate(rule, context);

    observer.onRuleEvaluated(
        new RuleEvent(
            context.executionId(),
            rule.id(),
            result.matched(),
            result.duration()
        )
    );
} catch (DslException error) {
    observer.onExecutionFailed(
        ExecutionError.from(context, rule, error)
    );
    throw error;
}
~~~

This is illustrative code. The observer must not alter DSL outcomes. If the log backend fails, the runtime needs a clear policy: drop the event, buffer, bounded retry, or fail the execution. Normally, logging failures should not change business semantics, unless the event is a mandatory audit and the system intentionally fails closed.

### 18.1. Observer Overhead

Instrumentation has costs:
- Allocating event objects.
- Reading clocks.
- Serializing fields.
- Sending over queues.
- Persisting or transmitting over the network.

Measure overhead and use asynchronous exporters with bounded queues. When queues fill, an explicit drop or backpressure policy is needed.

### 18.2. Do Not Alter Semantics

An observer must not:
- Mutate DSL variables.
- Change rule order.
- Re-invoke capabilities.
- Hold long locks that alter concurrency.
- Throw arbitrary exceptions onto the execution path.

If instrumentation could affect timing or side-effect ordering, examine it carefully to avoid changing observable program behavior.

## 19. Observability Architecture for a DSL Runtime

A conceptual architecture:

~~~text
DSL Program
    |
    v
DSL Runtime
    |
    +---- Execution Events ----> Structured Logger ----> Log Store
    |
    +---- Measurements --------> Metrics SDK ----------> Metrics Backend
    |
    +---- Spans ----------------> Tracing SDK ----------> Trace Backend
    |
    +---- Audit Events ---------> Audit Pipeline -------> Protected Store
    |
    +---- Diagnostics ----------> Error API / IDE
~~~

Components:
- **Instrumentation API:** where the runtime emits events, metrics, and spans.
- **Context provider:** manages execution ID, trace context, and versions.
- **Logger/exporter:** serializes and dispatches logs.
- **Metrics recorder:** updates counters, gauges, and histograms.
- **Tracer:** creates spans and links parent-child relationships.
- **Audit pipeline:** stores events requiring integrity guarantees.
- **Diagnostic service:** returns errors to APIs or IDEs.
- **Policy layer:** enforces redaction, sampling, retention, and access control.

OpenTelemetry can serve as a common API and convention for traces, metrics, and logs if the ecosystem supports it. The runtime does not have to couple directly to a single vendor backend.

## 20. Dashboards and Operational Queries

Dashboards should answer specific questions, not just display numerous charts.

Useful dashboards include:

### 20.1. Runtime Overview

- Executions per second.
- Success/error rate.
- p50/p95/p99 duration.
- Active executions.
- Queue depth.
- Resource limit hits.

### 20.2. Rule Performance

- Top rules by total duration.
- Rules with high p95 latency.
- Rules with high error rates.
- Rules evaluated frequently yet rarely firing.
- Cache hit rate if compiled rule caching is used.

### 20.3. Workflow Health

- Step failure rate.
- Retry counts.
- Timeout counts.
- Wait time between steps.
- Compensation executions.
- Stuck or overdue workflows.

### 20.4. Error Investigation

An investigation query typically walks from:
1. Error code or execution status.
2. Execution ID.
3. Trace ID.
4. Rule/step ID.
5. DSL version.
6. Source location.
7. Downstream capability span.

Keep these linking fields consistent so operators can pivot from dashboards to logs and traces without guessing.

## 21. Logging During Parallel Execution

A DSL runtime can run multiple rules or workflow steps concurrently. Logs must preserve relationships without relying on log-line arrival order.

Principles:
- Attach execution ID and span ID to every event.
- Include parent-child relationships.
- Use timestamps of adequate precision.
- Do not assume events reach the backend in emission order.
- Record attempt number and worker ID when needed.
- Use an event sequence number within an execution if logical order matters.
- Avoid sharing a single mutable logging context across threads.

Under concurrency, timestamp order can differ from logical order due to buffering or clock skew. Parent-child traces and sequence metadata are more reliable than sorting log lines by timestamp alone.

## 22. Replay and Incident Reproduction

To reproduce an execution, the following may be needed:
- DSL source or artifact version.
- Runtime version.
- Transformation/compiler version if any.
- Input context persisted per data policy.
- Clock or logical timestamp.
- Random seed if randomness is used.
- External response snapshots or references.
- Capability versions/configuration.
- Execution policies and resource limits.

Not every execution should store full inputs. Store hashes, references to immutable event stores, or redacted data instead.

Replay must distinguish:
- **Deterministic replay:** identical inputs and dependency snapshots reproduce identical behavior.
- **Diagnostic replay:** re-running to observe, potentially using mocks or a sandbox.
- **Live retry:** re-invoking live services, which can produce new side effects.

Do not use replay as a business retry without controlling idempotency.

## 23. Testing Observability

Instrumentation must also be tested to avoid missing logs or incorrect context.

Test types:
- Successful executions emit `started` and `completed`.
- Failed executions emit `error` with the right error code.
- Rule `matched` and `fired` are distinguished.
- Trace ID propagates across capabilities.
- Source locations match AST nodes.
- Redaction strips secrets.
- Log fields keep stable schemas and types.
- Metrics counters increment only on matching events.
- Retries carry accurate attempt numbers and parent contexts.
- Observer failures do not alter outcomes if policy mandates non-blocking behavior.
- Sampling never drops mandatory audit records.
- Concurrent executions do not mix contexts.

Use in-memory exporters or test observers to verify emitted events. Avoid asserting on full log sentences if messages can be localized; assert on event names and stable fields instead.

## 24. Common Mistakes

1. **Logging only plain text:** hard to query, aggregate, and correlate across services.
2. **Missing execution IDs:** impossible to group events from the same run.
3. **Using rule ID as execution ID:** concurrent runs get mixed together.
4. **Logging every AST node in production:** creates excessive overhead and data volume.
5. **Dropping source mappings:** runtime errors cannot point back to DSL source.
6. **Conflating `matched` with `fired`:** operators cannot tell why actions did not run.
7. **Using dynamic IDs as metric labels:** causes cardinality explosions.
8. **Logging raw inputs and secrets:** creates data leakage risks.
9. **Not escaping data:** exposes systems to log injection.
10. **Treating ordinary logs as audits:** lacks integrity and access controls.
11. **Not distinguishing timeouts from cancellations:** misleads root-cause investigation.
12. **Not linking root causes:** one downstream failure gets counted as multiple independent errors.
13. **Sampling audits:** loses required accountability evidence.
14. **Letting observers slow or alter execution:** instrumentation affects semantics.
15. **Not measuring overhead:** logging itself becomes a source of latency.

## 25. Implementing Observability and Logging

Implementation can follow these steps:

1. **List operational questions:** determine what developers and operators need to know about executions.
2. **Define execution context:** execution ID, trace ID, parent ID, actor, tenant, and DSL version.
3. **Design event schema:** event names, fields, severities, and versioning.
4. **Pick instrumentation points:** execution lifecycle, rules, steps, capabilities, and error boundaries.
5. **Configure metrics:** counters, gauges, histograms, and cardinality policies.
6. **Integrate tracing:** span boundaries and context propagation.
7. **Design diagnostics:** error codes, source spans, cause chains, and retryability.
8. **Separate audits:** identify mandatory events, integrity, and retention.
9. **Apply privacy controls:** minimization, masking, redaction, access control, and retention.
10. **Configure sampling:** prioritize errors and high latency, preserve audits per policy.
11. **Build dashboards and alerts:** tie to SLOs and actionable steps.
12. **Test instrumentation:** schemas, context, source mapping, concurrency, and observer failures.
13. **Measure overhead:** latency, throughput, memory, and emitted data volume.
14. **Manage compatibility:** version event schemas and keep correlation fields stable.

Starting with lifecycle events, error codes, execution IDs, and a few core metrics usually builds a solid foundation. Detailed rule tracing or sampling can be added later based on investigation needs.

## 26. Conclusion

Observability and logging explain what happens inside a DSL runtime, why rules or workflows produce specific outcomes, and which parts of the system cause errors or latency. Logs record events, metrics measure trends and magnitudes, traces connect steps within an execution, and audit records preserve actions requiring accountability.

Good observability design requires stable execution contexts and IDs, structured event schemas, source mappings, sensible log levels, controlled metric cardinality, trace propagation, clear diagnostics, and data protection policies. Instrumentation must be tested and measured for overhead so it supplies useful visibility without altering DSL behavior or creating additional operational risks.
