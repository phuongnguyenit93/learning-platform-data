# Context Data, Root Causes, and Error Chains

A message like "unable to load data" tells what the user saw, yet fails to explain why the operation failed. The cause could lie in DNS, network connectivity, authentication, a dependent service, input data, or a runtime error. As errors traverse multiple layers, each layer may add details, convert error types, or create a new error. If initial context is lost, operators are left with a generic message and struggle to trace where the incident truly began.

This lesson belongs to the **Error Handling and Recovery** chapter of the **RUNTIME_FUNDAMENTALS — Exploring Runtimes Independently of Programming Languages** module. Within this module, a runtime comprises the mechanisms supporting programs and software in general during execution, not tied to any single programming language. This lesson focuses on preserving and propagating error context across program layers, distinguishing symptoms from root causes, representing causal relationships, and combining logs, traces, and metadata to trace an error back from the point of user observation to its origin.

After this lesson, you will be able to:

- Distinguish observed errors, symptoms, proximate causes, contributing factors, and root causes.
- Identify what kinds of context must be preserved when an operation fails.
- Distinguish call stacks, exception chains, causal chains, and distributed traces.
- Wrap or translate errors while preserving original causes and diagnostic data.
- Propagate correlation IDs, trace/span context, and operation metadata across async boundaries.
- Design structured logs, error codes, and error boundaries.
- Aggregate multiple errors without losing root or secondary errors.
- Protect sensitive data within error information.
- Use evidence chains to identify root causes and choose recovery actions.

## 1. Why Is a Single Error Message Rarely Enough?

An error is often observed at a different layer from where it originated. For example:

- The user sees a report-loading request fail.
- The API returns an unsuccessful status.
- The runtime logs that a service call timed out.
- The HTTP client reports failing to connect to the host.
- The resolver cannot resolve the service name.
- Deployment DNS configuration points to the wrong address.

The API-layer message is a user-facing symptom. It helps describe the outcome, yet it is insufficient to locate what needs fixing.

### 1.1. Four Questions to Answer

When investigating an error, separate:

1. **What failed?** Which operation, request, task, or resource failed to achieve the expected outcome?
2. **Where was the error detected?** Which component directly received or recorded the first observable error?
3. **What caused it?** Which technical or business condition led to the failure?
4. **Why did that condition exist?** Which configuration, design, change, resource limit, or process is the root cause?

Not every incident has a single root cause. Multiple factors may combine; record confidence levels instead of forcing every incident into an overly simple answer.

### 1.2. Context Turns Errors Into Evidence

A "connection failed" message has low value without:

- Target service or dependency type.
- Operation being executed.
- Timestamp and duration.
- Configured timeout.
- Retry budget and current attempt number.
- Relevant environment, version, and configuration.
- Trace/correlation ID to find related logs.

Context connects an isolated error to the execution path that led to it.

## 2. Distinguishing Symptoms, Proximate Errors, and Root Causes

These concepts describe different positions in a causal chain.

| Concept | Meaning | Example |
|---|---|---|
| **Symptom** | Observable manifestation | User cannot load the report |
| **Observed error** | Error directly received or logged by a component | API receives a timeout from the service client |
| **Proximate cause** | Nearest condition causing the operation to fail | TCP connection was not established before deadline |
| **Contributing factor** | Condition making the incident more likely or severe | Concurrent retries exhausted the connection pool |
| **Root cause** | Underlying condition that can be addressed to prevent recurrence | Misconfigured service discovery after a deployment |

### 2.1. The Root Cause Is Not Always Deepest in the Stack

A stack trace might end at `read`, `connect`, or a driver call. That is where the error was detected along the call path, not necessarily the root cause.

For example, `connect` can fail due to:

- Invalid hostname.
- Stale DNS address.
- Firewall blocking the connection.
- Target service not yet started.
- Ephemeral port or network resource exhaustion.
- Timeout too short for current load.

A stack trace shows the call path within the program; it does not explain network configuration or external service state on its own.

### 2.2. Root Causes Can Lie Outside the Process

A runtime error can originate from:

- Environment configuration.
- Operating system or drivers.
- Hardware devices or filesystems.
- Network services or databases.
- Identity and access permissions.
- Data or schema changes.
- Client or upstream system behavior.

Therefore, investigating errors requires combining evidence across related systems rather than reading only the failing process's exceptions.

## 3. What Does Error Context Include?

Error context is the set of information explaining the conditions under which an operation failed. Not every error needs all fields; choose details that support diagnosis and recovery.

| Context Group | Example Fields | Question Answered |
|---|---|---|
| **Operation** | operation name, component, resource type | What was being executed? |
| **Input/reference** | request ID, record key, normalized file path | Which entity was involved? |
| **Execution** | process, worker, task, thread, runtime version | Where was it executing? |
| **Environment** | host, region, container, deployment version | In what environment? |
| **Time** | timestamp, duration, deadline, timeout | When did it occur and how long did it take? |
| **Dependency** | service name, endpoint class, dependency version | Which dependency was involved? |
| **Retry** | attempt, retry policy, backoff | Which attempt number was this? |
| **Causality** | correlation ID, trace ID, span ID, parent operation | Which activity does this error link to? |
| **Outcome** | error code, category, retryable, partial result | What is the result and how to handle it? |

### 3.1. Keep Meaningful Context, Do Not Collect Everything

Logging entire request bodies, tokens, personal info, or buffers risks data leaks, inflates costs, and clutters logs. Log instead:

- Reference IDs instead of full payloads.
- Data types and sizes instead of sensitive contents.
- Endpoint/service aliases instead of URLs containing credentials.
- Authentication status instead of access tokens.
- Specific fields explicitly allowlisted by data policy.

### 3.2. Context Must Match the Time of Failure

If a task is retried, migrated across workers, or runs across configuration changes, you need to know which attempt failed and under which config version. Do not log only current state if it no longer reflects conditions at the moment of failure.

## 4. Error Chains and Causal Chains

An operation may traverse multiple layers, each receiving an error from below and enriching context or converting its representation.

Example:

~~~text
Report API
  └─ LoadReport operation failed
       └─ DataRepository could not fetch record
            └─ HTTP client request failed
                 └─ Connection attempt timed out
                      └─ Network path unavailable
~~~

The hierarchy above is an **error chain** from the software perspective: errors propagated across layers. A **causal chain** describes broader causality, potentially spanning configuration, load, deployment changes, or system states outside the call stack.

### 4.1. Not Every Layer Creates a New Error

A layer may:

- Forward the error as-is.
- Wrap the error in a richer contextual error type.
- Translate a low-level error into a business error code.
- Aggregate multiple errors.
- Log and continue with a fallback.
- Mask the error with a default result.

Each choice affects traceability. If translating errors, preserve a link to the preceding error.

### 4.2. Higher-Level Errors Should Add Context

For example, a low-level error says "connection refused". The repository can add the dependency name and operation; the service can add the report ID; the API boundary can add the request ID and client error classification.

Upper layers should add information only they know, without duplicating entire stacks or emitting redundant logs.

## 5. Call Stacks, Exception Chains, and Distributed Traces

These three structures answer three different questions.

| Structure | Description | Helps Answer |
|---|---|---|
| **Call stack** | Active function call frames at a point in time | What code path led to this point? |
| **Exception/cause chain** | Relationship between the current error and what caused it | Which layer wrapped/translated which lower error? |
| **Distributed trace** | Spans linking operations across processes/services | Which systems did the request traverse and where did it wait? |

### 5.1. Call Stacks

A call stack usually shows the chain of calls within a thread/task when the error is captured. It may be truncated, optimized, or missing frames across native/async boundaries. A callback resuming after a continuation may no longer have the original invocation's call stack.

### 5.2. Exception Chains

An exception chain stores the current error alongside its predecessor, typically via a `cause`, `inner exception`, or equivalent field. It preserves the original error when upper layers craft messages tailored to their abstraction.

### 5.3. Distributed Traces

Traces follow an operation across multiple components. Each span can record start/end timestamps, service, operation, parent relationship, and status. Traces show whether a request spent time in DNS, connection setup, database queries, or queues.

Traces do not replace error chains: a span can fail without an exception crossing process boundaries; an exception chain can exist entirely inside a single process without distributed tracing.

## 6. Wrapping Errors and Preserving Causes

When a layer converts a low-level error into one meaningful at its layer, **wrap** the error and preserve the prior cause.

Pseudocode:

~~~text
function load_report(report_id):
    try:
        return repository.fetch(report_id)
    catch error:
        raise ReportLoadError(
            report_id = report_id,
            cause = error
        )
~~~

The new error adds `report_id` and operation context; the `cause` field retains the repository error.

### 6.1. When Should You Wrap?

Wrap when the current layer can add useful details or translate the error to a suitable abstraction. Examples:

- Driver error into storage error.
- HTTP client error into dependency error.
- Repository error into business error.
- Operation error into request error at an API boundary.

### 6.2. When Should You Forward Unchanged?

If the current layer adds no information and has no reason to switch abstractions, forwarding unchanged may be cleaner. Wrapping at every single function call creates verbose chains, duplicated messages, and log noise.

### 6.3. Never Lose the Cause

A high-level error keeping only a new message while dropping the original error loses:

- Low-level error codes.
- Original stack traces.
- Protocol/driver details.
- Error classification needed for retry decisions.
- Context where the error was detected.

If the platform lacks cause-chain support, store a nested error struct or equivalent reference field.

### 6.4. Do Not Replace the Original Stack Trace with the Wrapper's Stack

The stack trace where the wrapper was created has value, yet you must keep the original stack/cause. Recording only the new stack shows investigators where the error was converted rather than where it originated.

## 7. Error Taxonomy and Error Codes

A system should classify errors by semantics and handling rather than relying solely on prose messages.

Example error categories:

- **Validation/input:** input data is invalid.
- **Not found:** resource does not exist or is invisible under current permissions.
- **Permission/authentication:** identity or privileges are insufficient.
- **Conflict/state:** current state prohibits the operation.
- **Transient dependency:** dependency error that may be temporary.
- **Timeout:** did not complete within the deadline.
- **Resource exhaustion:** out of memory, handles, connections, or quota.
- **Internal defect:** invariant violation or unexpected program error.
- **Cancelled:** operation ended due to a cancellation request.

### 7.1. Error Codes Are More Stable Than Messages

Messages serve human readers and can change across versions/languages. Error codes or categories can drive:

- Retry decisions.
- HTTP/API response mapping.
- Dashboards and alerts.
- Trend analysis.
- Automated routing to owning teams.

Never couple control logic to string matching on error messages.

### 7.2. Retain Origin-Layer Error Codes

When wrapping errors, you can preserve both:

- Current-layer error category.
- Source-layer error code.
- Cause chain.
- Retryability for the current operation.

A low-level error may be retryable while the higher-level operation is unsafe to retry due to already executed side effects. Retryability must evaluate business context, not just error codes.

## 8. Propagating Context Across Asynchronous Boundaries

When work moves from one thread to another worker, or resumes after an I/O completion, thread-local state may no longer be valid. If trace IDs, tenants, deadlines, or identities live only in thread-local storage, context can be lost.

### 8.1. Context Propagation

The runtime or application can propagate a context attached to the task:

- Correlation ID or trace context.
- Deadline/cancellation context.
- Authenticated tenant/request identity.
- Locale or relevant processing settings.
- Metadata needed for logging and diagnostics.

Context should be passed explicitly or via context-local mechanisms with clear semantics, rather than assuming tasks always run on the same OS thread.

### 8.2. Asynchronous Flow Example

~~~mermaid
flowchart TD
    A["Receive request"] --> B["Create trace/request context"]
    B --> C["Task A"]
    B --> D["Task B"]
    C --> E["Submit I/O"]
    D --> F["Worker pool"]
    E --> G["Completion callback"]
    F --> H["Task resumes"]
    G --> I["Log/trace with context"]
    H --> I
~~~

Every branch must keep the same trace/correlation context or create properly parented child spans. If each worker generates unlinked IDs, querying the entire request becomes difficult.

### 8.3. Context Is Not a Dumping Ground for All Data

Do not stuff entire request objects, large payloads, or credentials into context. Context should stay small, have a clear lifecycle, and hold only metadata needing propagation. Business data should pass via parameters or schema-defined messages.

## 9. Correlation IDs, Trace IDs, and Span IDs

These IDs are often used interchangeably, yet serve distinct roles.

| ID | Scope | Purpose |
|---|---|---|
| **Request ID** | A single request/API operation | Look up logs and responses for one request |
| **Correlation ID** | A related flow of work | Link logs/events across multiple components |
| **Trace ID** | A distributed trace | Link spans belonging to the same trace |
| **Span ID** | A child operation in a trace | Identify a specific execution segment |
| **Operation/Job ID** | A background job or business task | Track work across multiple runs |

A request can have its own request ID and trace ID; a trace can contain multiple spans. A background job can outlive the request that spawned it and need its own job ID linked back to the initiating trace.

### 9.1. Do Not Substitute IDs for Causal Information

IDs help locate related records, yet do not describe causality on their own. Trace parent-child links, event causation IDs, or equivalent metadata show which operation spawned which.

### 9.2. Generate IDs at Appropriate Boundaries

When receiving a new request lacking trusted context, generate new IDs. When receiving context from a trusted component, validate/check format and apply policies preventing clients from spoofing IDs or polluting tracing.

## 10. Structured Logging for Errors

Structured logs store information as discrete fields rather than concatenating prose sentences. This supports filtering by error code, service, operation, trace ID, or deployment version.

Conceptual JSON example:

~~~json
{
  "timestamp": "2026-12-03T10:15:30Z",
  "level": "ERROR",
  "service": "report-api",
  "operation": "load_report",
  "error_code": "DEPENDENCY_TIMEOUT",
  "dependency": "report-store",
  "attempt": 2,
  "duration_ms": 3000,
  "request_id": "req-example",
  "trace_id": "trace-example",
  "cause_type": "ConnectionTimeout"
}
~~~

Values above illustrate schema only, not real production data.

### 10.1. Recommended Fields

- Timestamp with timezone or unified time standard.
- Severity/level.
- Service/component and version.
- Operation and resource category.
- Error code/category.
- Request/trace/correlation ID.
- Attempt, timeout, and duration if applicable.
- Cause type and stack reference.
- Environment/host/region when needed.

### 10.2. Messages and Fields Have Different Roles

Messages briefly describe the event for human readers. Fields provide machine-filterable and aggregatable data. Avoid burying all metadata inside an unqueryable message string.

### 10.3. Avoid Duplicate Logging Across Every Layer

If every layer logs the same exception and rethrows it, one error produces dozens of identical records. Typically:

- Enrich context when wrapping across layers.
- Log fully at the error boundary responsible for final handling.
- Log in lower layers when independent observable actions occur.
- Use trace/span events to record intermediate steps.

Specific rules depend on architecture; the goal is keeping sufficient evidence without creating noise.

## 11. Traces and Causal Graphs in Multi-Service Systems

In a distributed request, components may call each other sequentially or in parallel. Distributed tracing represents operations as spans with parent-child or link relationships.

~~~mermaid
flowchart TD
    A["API request / root span"] --> B["Authentication span"]
    A --> C["Report service span"]
    C --> D["Database query span"]
    C --> E["Storage read span"]
    D --> F["Database error"]
    E --> G["Storage success"]
    F --> H["Report operation fails"]
    G --> H
    H --> I["API response error"]
~~~

The diagram shows a case with two parallel branches. The database error is a proximate cause; storage succeeding does not negate the failure in the sibling branch.

### 11.1. Traces Localize Issues; They Do Not Prove Root Cause Alone

A trace might reveal the database span timed out and consumed most of the latency. Yet the deeper cause could be:

- Query plan regression.
- Connection pool exhaustion.
- Database lock contention.
- Network congestion.
- A deployment increasing query count.

Traces narrow the investigation scope; correlate with metrics, logs, database diagnostics, and system changes.

### 11.2. Parent-Child vs. Causal Links

Not all related work is a synchronous child of the current request. An enqueued background job executed later may need a causal link to the spawning request rather than keeping the parent span open indefinitely.

When a message is redelivered or processed multiple times, each execution can have its own span sharing the same message/job ID and linking back to the producer.

### 11.3. Sampling Can Leave Missing Traces

Tracing systems may retain only a subset of traces per sampling policies. Not finding a trace does not prove the operation never ran. Use logs/metrics and inspect sampling, propagation, or exporter health during investigations.

## 12. Context Across Retries and Multiple Failures

Retries create multiple attempts for one logical operation. Maintain links across attempts while distinguishing each attempt's failure.

### 12.1. One Operation, Multiple Attempts

~~~text
Operation: fetch_customer
  Attempt 1: connection timeout
  Attempt 2: server busy
  Attempt 3: success
~~~

Logging only the final error can miss signs of service degradation. Logging every attempt without an operation ID makes it hard to group them under one request.

### 12.2. Keep Both the First Error and the Last Error

Useful fields include:

- Operation ID.
- Attempt number.
- Error category per attempt.
- Backoff duration.
- Total elapsed time.
- Final outcome.
- Remaining deadline.

The last error is not always the initial cause. For example, the first attempt failed due to DNS, while subsequent attempts timed out against a stale endpoint.

### 12.3. Successful Retries Do Not Erase Error History

If a request eventually succeeds after retries, the system may still need to record retry counts or metrics to spot unstable dependencies. You do not need to log every retry at ERROR level; use appropriate events/metrics to avoid alert noise.

## 13. Concurrent Failures and Aggregate Errors

An operation can run multiple tasks in parallel. When several tasks fail, the runtime or application might return only the first error, or collect multiple errors into an aggregate structure.

### 13.1. Do Not Lose Secondary Errors

For instance, a report reads three sources. Source A times out, Source B returns permission denied, and Source C succeeds. Keeping only error A may prevent operations from discovering that permissions on B are also misconfigured.

An error aggregate can hold:

- Operation/group ID.
- List of child operations.
- Outcome of each child.
- Original error and cause chain per error.
- Which error triggered fail-fast/cancellation.
- Which tasks were canceled due to sibling failures.

### 13.2. Root Errors vs. Cancellation-Induced Errors

When task A fails and the scope cancels B and C, the canceled status of B and C is a consequence of error A, not necessarily an independent fault. Distinguish:

- Primary failure.
- Secondary failures occurring independently.
- Cancellation induced by sibling failure.
- Cleanup failures during shutdown.

### 13.3. Cleanup Can Also Fail

If the primary operation fails and cleanup fails too, do not silently overwrite the primary error with the cleanup error. Keep the primary error as the primary cause and attach the cleanup error as a suppressed/secondary error.

## 14. Error Boundaries and Layer-Wise Translation

An **error boundary** is where a component receives an error and decides how to handle, transform, or expose it externally.

Common boundaries:

- Driver/runtime boundary: translates OS/driver codes into runtime errors.
- I/O adapter: translates protocol errors into adapter errors.
- Repository/service boundary: enriches resource and operation context.
- API boundary: maps to client-appropriate responses.
- Process boundary: logs unhandled errors and decides shutdown/restart.

### 14.1. Every Boundary Needs a Contract

The contract should state:

- Which errors pass through unchanged.
- Which errors are wrapped or mapped.
- Which causes/stacks are retained.
- Which fields are logged.
- Which errors are retryable.
- Which errors reach the client and at what level of detail.
- Who owns cleanup or rollback.

### 14.2. Do Not Let Abstractions Hide the Nature of Errors

A repository can return **StorageUnavailable** instead of coupling upper layers directly to filesystem codes. Yet the new error still needs causes like network timeout, permission denied, or stale handle so operations knows where to investigate.

### 14.3. Do Not Return Internal Details to Untrusted Clients

Clients usually need only stable error codes, safe messages, and request IDs. Stack traces, internal paths, hostnames, queries, tokens, or sensitive data belong in controlled internal observability channels.

## 15. Security and Privacy in Error Context

Rich context aids investigation yet may contain secrets.

Never log directly:

- Passwords, access tokens, API keys, or cookies.
- Private keys or credentials inside URLs.
- Unnecessary personal data.
- Sensitive file contents or payloads.
- Queries containing secret values.
- Authorization headers or session data.

### 15.1. Redaction and Allowlists

Prefer allowlists of loggable fields. If payloads must be logged for diagnostics, mask or strip sensitive fields by schema, enforce size caps, and restrict access.

### 15.2. Correlation IDs Are Not Authentication Secrets

IDs used to link logs must not serve as bearer tokens or proof of access rights. Knowing a request ID must never allow a user to read logs or access resources.

### 15.3. Logs Are Sensitive Data Requiring Protection

Logs require policies for:

- Role-based access control.
- Retention periods.
- Encryption in transit/at rest where appropriate.
- Access auditing.
- Deletion or anonymization per legal/policy requirements.

## 16. Root-Cause Tracing Workflow

An investigation workflow can follow these steps:

1. **Define scope:** users, requests, operations, time window, environment, and versions.
2. **Gather initial evidence:** error codes, messages, request IDs, trace IDs, and timestamps.
3. **Reconstruct the error chain:** trace cause chains, call stacks, and traces across boundaries.
4. **Locate the first point of origin:** separate original errors from wrapped, retried, or canceled ones.
5. **Correlate system conditions:** metrics, configuration, dependency health, resource limits, and deployment changes.
6. **Formulate hypotheses:** describe causal links plus supporting/contradicting evidence.
7. **Verify:** safely reproduce, compare before/after, or test controlled changes.
8. **Determine actions:** fix causes, reduce recurrence likelihood, and improve detection.

### 16.1. Do Not Conclude from a Single Log Line

A "database timeout" log proves only that the caller timed out waiting for the database. It does not prove the database is the root cause. Check pool wait, DNS, network, server queues, query execution, and deadlines.

### 16.2. Separate Evidence from Hypotheses

In an incident report, record:

- **Observed:** what was measured or recorded.
- **Hypothesis:** explanation currently under test.
- **Confirmed cause:** cause backed by strong evidence.
- **Contributing factors:** factors increasing likelihood or severity.
- **Unknowns:** facts not yet determinable.

This prevents initial guesses from becoming official conclusions.

## 17. Comprehensive Example: Report Request Failure

A report-generation request must read data from a database and object storage. The API returns an error after 5 seconds.

### 17.1. Surface Message Only

~~~text
500 Internal Error
Could not generate report
~~~

This message fails to show the error source, which operation timed out, or whether any side effects occurred.

### 17.2. Better Context

~~~text
request_id: req-7f...
trace_id: trace-2a...
operation: generate_report
report_id: rpt-42
deadline_ms: 5000
attempt: 1
database_span: 4800 ms, timeout
storage_span: 120 ms, success
result: failed
~~~

The trace reveals the database span approached the deadline while storage finished normally.

### 17.3. Tracing the Cause Chain

~~~text
ReportGenerationError
  cause: RepositoryQueryError
    cause: DatabaseOperationTimeout
      context: connection pool wait exceeded 4.5 s
~~~

Further investigation shows the connection pool holds 40 connections, all held by long transactions. The report query is merely where the failure manifested; the proximate factor is that the pool had no available connections.

### 17.4. Finding Root Cause and Contributing Factors

A hypothesis might be that a recent change caused transactions to hold connections while calling an external service. Evidence to check:

- Connection hold times before/after deployment.
- Active/idle connection counts and pool wait times.
- Traces of long transactions.
- Code or configuration changes.

If confirmed, the root cause may be improper transaction boundaries; contributing factors include pool sizing and deadlines not reflecting actual wait times. Merely increasing pool size might ease symptoms temporarily without fixing long-held connections.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "An error message states the root cause." | Messages usually describe what was detected; context and causal evidence are needed. |
| "The top/last stack frame is always the root cause." | Stack traces show the call path, not the entire system state. |
| "Wrapping an error is enough; no need to keep the old one." | Wrappers must retain the cause/stack or equivalent structure. |
| "Every layer should log exceptions." | Repeated logging creates noise; pick error boundaries and use traces/spans for intermediate hops. |
| "Correlation ID and trace ID are identical." | They can link together, yet serve different scopes and purposes. |
| "Thread-local context automatically follows tasks." | Tasks may switch workers; explicit context propagation is required. |
| "A successful retry means prior errors need not be tracked." | Retry counts and transient errors signal degrading dependencies. |
| "The first error is the only error." | Parallel tasks can produce multiple independent errors or cleanup errors. |
| "A canceled sibling task is the root cause." | It may merely be a consequence of a root failure in another sibling. |
| "Timeout proves the server never ran the operation." | Responses can be lost after side effects occurred. |
| "Logging more raw data makes debugging easier." | Payloads/credentials increase security risks and noise; filter/redact selectively. |
| "Root cause is always a single line of code." | It can be configuration, resource limits, design, process, or multi-factor interaction. |

## 19. Takeaways and Application

When an operation fails, verify:

1. **What is the symptom?** What did the user or system observe?
2. **Where was the error first detected?** Runtime, driver, library, service, or dependency?
3. **Is context sufficient?** Were operation, resource, timestamp, duration, version, attempt, and environment recorded?
4. **Is the error chain preserved?** Do original causes, error codes, and stacks survive wrapping/translation?
5. **Are components linked?** Are request/correlation IDs, trace IDs, spans, and causal relationships propagated correctly?
6. **Are there multiple errors or retries?** Are primary failures, secondary failures, cancellations, and cleanup errors distinguished?
7. **What evidence confirms the root cause?** Are logs, traces, metrics, configs, deployment changes, and dependency states consistent?
8. **Is context safe?** Have credentials, payloads, and personal data been stripped or redacted?

**Error context** shows the conditions under which an operation failed. **Error chains** preserve relationships between errors across layers. **Causal chains** extend to system conditions leading to the incident. Call stacks, exception causes, and distributed traces offer complementary views; no single structure alone always suffices to prove root cause.

In **RUNTIME_FUNDAMENTALS**, error traceability depends on runtimes and components preserving context across synchronous calls, asynchronous tasks, and service boundaries. Proper error wrapping, context propagation, structured logging, and trace correlation transform a failure message into verifiable evidence chains — independently of programming language.
