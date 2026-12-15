# Secure error handling — Secure error handling specification

## 1. Objectives and scope

Secure error handling is the ability to bring a system to a defined state when a failure occurs, while controlling information disclosure, access permissions, side effects, and forensic evidence. A brief message like "An error occurred" is insufficient if the system still sends data to the wrong person, bypasses authorization checks, or writes tokens to logs.

In the **Error handling** chapter of the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson translates information security objectives and threat models into specific, measurable, and verifiable error-handling requirements. Learners need to specify:

- Information returned to the caller and information intended for operations.
- Behavior when authentication, authorization, or dependencies fail.
- Pre-execution, post-commit, and unknown-outcome states.
- Conditions for retries, idempotency, logging, alerting, and recovery.
- Traceability between risks, control points, and acceptance criteria.

The codes, durations, and thresholds in this lesson belong to **an illustrative design**. When applying them, the team must make selections based on risk level, architecture, and operational commitments. No single error message or catch block satisfies all security requirements.

## 2. End-to-end scenario and threat model

A learning platform serves multiple organizations; each organization is a `tenant`. Authorized administrators can create report export jobs, check status, and download results within their granted scope.

The flow consists of an API, an authorization checker, a database, a queue, a worker, a file store, and a download gateway. Assets to protect are learner data, export artifacts, authentication credentials, and organization metadata.

### 2.1. Survey of failure points

| Failure point | Scenario | Questions to specify |
| --- | --- | --- |
| Request reading | Malformed JSON, oversized body, invalid data types | Does it fail early, bound resources, and avoid reflecting input? |
| Authentication | Invalid token, session store error | Does it deny when identity cannot be established? |
| Authorization | Timeout, missing result, stale permissions | Are any operations performed before sufficient permissions are verified? |
| Job recording | Rollback or commit followed by lost response | Is the actual state reconciled? |
| Worker | Corrupted message, duplicate delivery, process crash | Can it produce duplicate outputs or use revoked permissions? |
| File store | Partial write, failed deletion, issued download link | Can it publish an incomplete file or one outside the authorized scope? |
| Logging | Collector failure, disk full, input containing control characters | Can evidence be lost, data leaked, or logs forged? |
| Recovery | Stale snapshot, message replay | Can it resurrect permissions or re-run side effects? |

### 2.2. Risk catalog

| ID | Risk | Affected asset or property |
| --- | --- | --- |
| R-01 | Stack traces, SQL, or configuration appear in responses | System secrets, data structure |
| R-02 | Inferring accounts or resources via error differences | Identifying information, tenant boundaries |
| R-03 | Causing the authorization checker to fail so requests are allowed through | Confidentiality and access permissions |
| R-04 | Retrying after timeout creates duplicate jobs or transfers data repeatedly | Integrity, privacy, resources |
| R-05 | Tokens, payloads, or personal data appear in logs | Authentication credentials and learner data |
| R-06 | Retry loops, cascading errors, or unbounded logs | Availability |
| R-07 | Loss of audit records or not knowing how far side effects have progressed | Traceability and recovery |
| R-08 | Restoring an old state reactivates permissions | Current access permissions |

Malicious input and operational incidents can trigger the same exception type. Controls must take effect in both cases without waiting to confirm an attack.

## 3. Four dimensions of an error-handling requirement

Every error path should be examined across four dimensions:

1. **Information:** who is allowed to know what?
2. **Permissions:** which operations remain permitted when decision data is missing?
3. **State:** have durable changes occurred or has data already left the boundary?
4. **Operations:** how are failures detected, bounded, and recovered?

For example, the job-creation API commits a transaction, but the connection drops before returning a response. The client observes a timeout; the database still has the job. A requirement stating "on exception, return an error and roll back" misses the fact that the transaction may have already completed and can no longer be rolled back.

| Vague phrasing | Verifiable phrasing |
| --- | --- |
| Do not leak information on error | Every error response in scope contains only approved public fields; no stack traces, SQL, secrets, or internal paths |
| Fail safely on error | Without a valid authorization decision, do not read report data, create exports, or grant new download permissions |
| Log completely | Every failure at the API boundary has a correlation ID, outcome type, and action; only permitted fields are logged |
| Retry when needed | Only retry classified transient errors, within limits on count, duration, and anti-duplication conditions |
| Do not lose jobs | A lost response after commit still allows job reconciliation via a stable identifier within an authorized scope |

Requirements must state scope, trigger conditions, behavior, limits, and evidence. Words like "always" or "completely" are only meaningful when the observation scope is clearly defined.

## 4. Error classification and handling decisions

### 4.1. Expected errors and unexpected errors

**Expected errors** have known semantics: missing required fields, expired session, insufficient permissions, version conflict. The system maps them to stable public codes.

**Unexpected errors** include bugs, misconfigurations, or unclassified exceptions. The application boundary returns a generic error, records controlled diagnostics, and delegates recovery to the appropriate component.

Do not turn every exception into an input data error. That approach hides server bugs, skews metrics, and prompts users to fix an otherwise valid request.

### 4.2. Retryability is a separate decision

A server error is not transient by default. A timeout does not prove a request did not execute. The retry decision must account for the operation's state and side effects.

| Category | Example | Illustrative handling |
| --- | --- | --- |
| Invalid, not executed | Malformed filter | Return remediation guidance within the published scope |
| Unauthorized | Lacking export permissions | Deny; do not automatically retry hoping to be allowed through |
| Transient, guaranteed not started | Required component unavailable before job recording | Bounded retry if the contract permits |
| Unknown outcome | Connection lost while awaiting write confirmation | Query status or resend with the same idempotency key |
| Cannot be fixed by retry | Message with invalid schema version | Quarantine; fix the root cause before replaying |
| Unexpected | Bug during report generation | Generic error; investigate per recovery policy |

Do not rely solely on an exception name or HTTP status code to automatically re-run side effects.

## 5. Public error contract

### 5.1. Stable structure, minimal information

Validation error example:

```json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Invalid report filter.",
    "requestId": "req_f7d2a901",
    "fields": [
      {
        "name": "dateRange",
        "code": "INVALID_RANGE"
      }
    ]
  }
}
```

The fields have distinct responsibilities:

- `code` is taken from the public code catalog, not from an exception class name.
- `message` helps the user take action, without describing system internals.
- `requestId` is a correlation ID generated or normalized by trusted infrastructure and grants no access rights.
- `fields` is used only for public validation errors; field names are allowlisted, and input values are not reflected.

Do not use email addresses, tokens, or file store paths as correlation IDs. If an ID is accepted from the client, constrain its format and length before using it in logs or headers.

### 5.2. Mapping table for the illustrative API

| Scenario | HTTP status per example contract | Public code | Information to avoid |
| --- | --- | --- | --- |
| Malformed request | 400 | `INVALID_REQUEST` | Raw body, parser details containing internal paths |
| Not validly authenticated | 401 | `AUTHENTICATION_REQUIRED` | Secret details about tokens or accounts |
| Publicly disclosable permission denial | 403 | `ACCESS_DENIED` | Internal role and policy configurations |
| Resource absent or existence must be hidden | 404 | `RESOURCE_NOT_FOUND` | Distinguishing signals revealing out-of-scope resources |
| State or idempotency key conflict | 409 | `STATE_CONFLICT` | Previous request content or unauthorized data |
| Rate limit exceeded | 429 | `RATE_LIMITED` | Instructions encouraging aggressive retries or bypassing controls |
| Unclassified error | 500 | `INTERNAL_ERROR` | Stack traces, SQL, package names, raw exception messages |
| Required dependency temporarily unavailable | 503 | `SERVICE_UNAVAILABLE` | Guarantees that no side effects occurred |

This is the contract for the example, not a mandatory mapping table for all systems. Implementations must still satisfy corresponding protocol behaviors, including authentication headers or retry guidance where applicable.

Choosing 403 versus 404 to hide resource existence must be decided by endpoint family and threat model. If listing, status-lookup, or file-download endpoints still reveal the resource, changing the status code on the detail endpoint alone is insufficient.

### 5.3. Covering error paths outside the controller

The contract must cover the gateway, parser, authentication middleware, nonexistent routes, and application handlers. Default error pages of proxies or frameworks are also within implementation scope.

For web interfaces, render messages through appropriate output encoding. Do not insert raw input or exception messages into unprocessed HTML.

Error responses with user context and file-download flows require appropriate cache policies. Verify actual proxy, browser, and CDN configurations to avoid serving one user's data to another.

## 6. Preventing information disclosure and existence inference

### 6.1. Do not return raw exceptions

Non-compliant example:

```text
HTTP 500
Cannot query learner_report on db-internal-03:
SELECT ... WHERE tenant_id = ...
Stack: com.example.report.ExportRepository...
```

Even without passwords, this information still reveals data structures and topology. Do not use `exception.getMessage()` directly to build responses. Map internal errors to an approved public catalog.

### 6.2. Identical messages do not eliminate all inference channels

The two cases "does not exist" and "no permission" may still differ in HTTP status, body size, headers, redirects, timing, or observable side effects.

Requirements must specify which endpoints hide existence, for which caller groups, and which public attributes must be uniform. Search, listing, status, and download endpoints must all be examined, combined with rate limiting against enumeration probing.

Do not require "strictly equal response times" on distributed systems. For sensitive endpoints, statistical testing over sample sets under stated load conditions helps detect significant differences. A single measurement does not prove the absence of an inference channel; results are valid only within the tested scope.

### 6.3. Support channels also have permission boundaries

Support staff may be permitted to view error codes and job statuses for assigned tenants. Support permissions do not automatically grant access to stack traces, tokens, or full payloads.

Do not enable debug mode via query parameters or arbitrary headers from callers. Diagnostic channels require authentication, task-scoped authorization, access tracking, and appropriate retention periods.

## 7. Failing closed when authentication or authorization fails

### 7.1. Invariant of the data export flow

> Do not read report data, generate exports, or grant download permissions without a valid allow decision for the corresponding identity, tenant, action, and resource.

An authorization checker timeout is a state of **no valid decision**. Error paths must not drop the tenant filter, fall back to a privileged default identity, or switch to an unchecked query.

If the architecture permits cached decisions, requirements must specify the trusted source, scope, maximum staleness, and revocation mechanism. In this example, creating and publishing an export requires a current decision; an expired cache entry does not qualify.

### 7.2. Distinguishing denial from inability to decide

```text
ALLOW       -> proceed within the exact scope of the decision
DENIED      -> terminate per the authorization error contract
UNAVAILABLE -> do not execute the protected operation; return an appropriate error
```

Internally, `DENIED` and `UNAVAILABLE` must be distinguished to detect dependency incidents. Public codes still follow the endpoint's disclosure policy.

Do not initialize `allowed = true` and only flip it upon receiving `DENIED`. That design turns exceptions into access permissions.

If an emergency access mechanism exists, it requires a separate flow with identity, scope, duration, approval, and audit. Never activate that mechanism inside a catch block.

## 8. Transactions, side effects, and unknown outcomes

### 8.1. Distinguishing milestones

| Failure milestone | What can be asserted | Behavior to specify |
| --- | --- | --- |
| Before protected operation | No side effects from that operation have occurred | Return appropriate error and denial evidence |
| Inside uncommitted transaction | In-transaction changes can be rolled back | Roll back; handle out-of-transaction side effects separately |
| Unknown whether commit succeeded | Write outcome is indeterminate from the caller's view | Reconcile using a stable identifier |
| After commit, before response | Durable changes may already exist | Look up or retrieve result via idempotency |
| After data leaves the boundary | The recipient may already have the data | Limit further impact, reconcile, and handle as an incident |

Database rollback cannot retract an email already sent, a file already downloaded, or data already transferred. Compensating actions can reduce impact but cannot prove the recipient never held the data.

### 8.2. Job creation and outbox

The illustrative design writes **the job record and outbox record in the same transaction**. The API reports acceptance only when commit is confirmed. A relay reads the outbox and dispatches the work to the queue.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Authorization checker
    participant D as DB and outbox
    participant W as Worker
    C->>A: Create export + idempotency key
    A->>P: Check permissions by tenant and scope
    P-->>A: Valid decision
    A->>D: Write job and outbox in same transaction
    D-->>A: Commit confirmed
    A-->>C: Accepted + job ID
    Note over A,C: Lost response leaves client with unknown outcome
    D->>W: Relay work, possibly duplicate delivery
    W->>P: Check current conditions
    W->>W: Generate and publish output under controls
```

The outbox avoids the gap of "job written but dispatch command lost." It does not by itself provide an end-to-end exactly-once guarantee. The relay may deliver duplicates; the worker and side effects still require separate controls.

### 8.3. Idempotency bound to permissions and scope

The illustrative contract requires:

- Keys are scoped by caller identity, tenant, and operation type.
- Request payloads are canonicalized by fixed rules and fingerprinted to detect same-key, different-payload calls.
- Same key, same payload, and still-valid permissions return the same job ID without creating a second logical job.
- Same key with different payload returns a conflict without disclosing the prior request.
- Concurrent requests are handled atomically, avoiding unprotected two-step "check-then-write" patterns.
- Returning an existing result still checks current permissions; an idempotency key is not an access ticket.

In the example, deduplication metadata is retained for **24 hours**; automatic client retries fall within that window. After 24 hours, the contract does not guarantee recognizing a prior submission by key alone. Callers must reconcile before creating a new job. If longer deduplication is needed, extend retention or use an appropriate durable business identifier.

## 9. Retries, timeouts, and resources on the error path

### 9.1. Enforcing a retry budget

Multiple layers retrying independently can amplify incidents. Three layers, each with up to three attempts, can generate up to 27 calls to the final tier for a single request if uncoordinated.

Illustrative policy for the outbox relay:

| Attribute | Example value | Meaning |
| --- | --- | --- |
| Attempt count | Maximum 5 attempts, including initial attempt | Provides a stopping point for investigation |
| Retry schedule | Increasing backoff with jitter | Prevents multiple jobs from retrying simultaneously |
| Total budget | No more than 10 minutes | Once budget is exhausted, transition to a state requiring intervention |
| Retryable category | Classified transient connection errors | Do not auto-retry schema errors or missing permissions |
| Deduplication | Preserve job ID across attempts | Do not create a new logical job on each attempt |

Attempt count and time are two independent limits. Per-attempt timeouts and an end-to-end deadline are required; do not let a hung downstream call exceed the overall flow budget.

### 9.2. Input and error-output limits

Requirements must cover request size, parser depth, validation error count, log size, queue depth, and concurrency limits. Catching an exception after unbounded memory allocation is insufficient against resource exhaustion.

In the example, public error responses are capped at **2 KiB**, containing at most **10 field errors**. When limits are exceeded, return schema-compliant summary information; do not truncate arbitrarily mid-JSON or mid-encoded string.

Logs must also be bounded, with metrics reporting truncated portions. Do not use request IDs, learner IDs, or free-form messages as metric labels because they can cause unbounded time-series cardinality growth.

### 9.3. Fallbacks must not expand permissions

A circuit breaker can stop calling a failing dependency to protect resources. When open, the protected flow must still obey authorization policy. Do not return out-of-scope cached data or bypass authorization checks to maintain availability.

## 10. Logging, audit, and diagnostics

### 10.1. Separating purposes and data

| Channel | Purpose | Appropriate data |
| --- | --- | --- |
| Public response | Help the caller understand outcome and next steps | Stable code, safe message, correlation ID |
| Operational log | Diagnose failures and performance | Approved error category, component, timestamp, minimal references |
| Mandatory audit | Prove sensitive decisions and operations | Subject reference, tenant, action, decision, outcome, and source |

Internal logs must not contain all data by default. Stack traces are collected only in controlled diagnostic channels; exception cause messages must also be evaluated because drivers or libraries may embed sensitive data in them.

Structured log example:

```json
{
  "eventType": "EXPORT_REQUEST_FAILED",
  "requestId": "req_f7d2a901",
  "operationRef": "exp_4b27",
  "tenantRef": "ten_opaque_31",
  "stage": "AUTHORIZATION",
  "outcome": "NOT_EXECUTED",
  "internalReason": "POLICY_SERVICE_UNAVAILABLE",
  "publicCode": "SERVICE_UNAVAILABLE",
  "severity": "WARN"
}
```

Record `NOT_EXECUTED` only when the observation point has grounds to confirm the protected operation never started. If unknown, use `UNKNOWN` and a reconciliation reference. Do not fabricate success or failure just to satisfy a schema.

### 10.2. Data minimization and log tampering prevention

Do not write tokens, session cookies, passwords, secret keys, report contents, or full requests/responses to routine error logs. Pseudonymous references can still relate to individuals and require protection.

Use structured logging, proper encoding, normalization of control characters, length limits, and field allowlists. Arbitrary string concatenation can allow input to forge lines that look like system events.

Log and audit stores require least-privilege access, integrity protection, retention schedules, and query controls. Access to sensitive diagnostic data must also be monitored.

### 10.3. When evidence recording fails

Do not apply a single behavior across all log types:

- Routine telemetry can use bounded buffers or policy-driven sampling, accompanied by data-loss metrics.
- For export publication in the example, durable audit evidence per design is required before granting new download access.
- If both the primary store and the approved audit buffer fail to record, keep the export unpublished; emit a health signal via an independent channel if still operational.

Do not create a loop where "the logger fails and logs that failure to the same logger infinitely." Buffers must not grow without bound or fall back to a publicly readable location.

## 11. Exception boundaries, workers, and streaming

### 11.1. Responsibilities at the API boundary

The following framework-independent pseudocode describes responsibilities:

```text
handle(request):
    requestId = createOrValidateCorrelationId(request)
    try:
        input = parseAndValidateWithinLimits(request)
        principal = authenticate(request)
        decision = requireCurrentAuthorization(principal, input.scope)
        result = executeWithDeclaredTransactionAndIdempotency(input, decision)
        return successResponse(result, requestId)
    catch KnownPublicFailure failure:
        recordAllowedFailureMetadata(failure, requestId)
        return mapUsingApprovedPublicContract(failure, requestId)
    catch ApplicationException failure:
        recordSanitizedDiagnostic(failure, requestId)
        return genericInternalError(requestId)
    finally:
        releaseOwnedResources()
```

This boundary does not replace transaction design. Execution logic must separately define pre-commit, post-commit, and unknown-outcome milestones.

Logging itself can fail; apply the policy in Section 10 and do not let logger errors leak into responses. Resource cleanup must not mask the original error.

Incidents that render a process unreliable, such as severe resource exhaustion, require monitoring and appropriate restarts. Do not promise that a single catch block can recover from every failure.

### 11.2. Messages and asynchronous jobs

Workers have no synchronous HTTP caller to receive errors immediately. The specification must state:

- When a message is acknowledged and when it may be redelivered.
- That the logical job ID stays constant while the attempt ID changes per run.
- That invalid messages are quarantined with a recorded reason and restricted access.
- That sensitive data in dead-letter queues has appropriate retention and permissions.
- That replays must pass validation and current authorization checks.

Dead-letter queues do not fix root causes on their own. They require an owner, handling SLA, reconciliation method, and replay conditions. Status lookup endpoints return only approved public info, never raw failed message payloads.

### 11.3. Streaming and file downloads

Once success headers or partial content have been sent, the server usually cannot switch to a standard JSON error response. The contract needs a way to abort the stream, report status, and detect incomplete output.

For exports, generate files in an unpublished state; publish only after completion, valid permissions, and satisfied audit conditions. Deleting a file after an error does not retract data the user has already downloaded.

## 12. Sample security requirements suite

The following requirements apply to the export creation, processing, status lookup, and download flow. Owners are responsible for coordinating implementation and providing evidence.

| ID | Requirement and measurable criteria | Risk | Owner, enforcement point |
| --- | --- | --- | --- |
| EH-01 | All API error paths in scope use the approved schema; bodies and headers contain no stack traces, SQL, secrets, or internal paths | R-01, R-05 | API team; gateway, parser, middleware, handler |
| EH-02 | Endpoints marked to hide existence use the same code, message, and metadata policy for unauthorized and nonexistent resources | R-02 | Identity and API teams; list, detail, status, download |
| EH-03 | Without a valid current authorization decision, do not read report data, create exports, or grant new download permissions | R-03, R-08 | Authorization team; API, worker, download gateway |
| EH-04 | Validation errors do not reflect input values; responses are at most 2 KiB and at most 10 allowlisted field errors | R-01, R-05, R-06 | API team; parser, error mapper |
| EH-05 | Same idempotency key within the same scope, same payload, and 24-hour window never creates a second logical job, even concurrently | R-04 | Jobs team; transaction and unique constraint |
| EH-06 | Write job and outbox in the same transaction; unknown commit outcomes have a reconciliation path and never assert non-execution | R-04, R-07 | Data team; transaction, status API |
| EH-07 | Dispatcher attempts at most 5 times within 10 minutes, only for defined transient errors; exhausted budget transitions to an intervention state | R-06, R-07 | Integration team; outbox dispatcher |
| EH-08 | Each failure at the API boundary has a correlation ID and outcome classification; only approved fields are logged, with no tokens, cookies, or report contents | R-05, R-07 | Platform team; logger, collector, log store |
| EH-09 | Before granting new download permissions, durable audit evidence per design must exist; otherwise keep unpublished | R-03, R-07 | Export team; release gate, audit store |
| EH-10 | Duplicate messages do not produce duplicate outputs or publications outside the contract; replays check current permissions and state | R-04, R-08 | Worker team; consumer, state store |
| EH-11 | Monitor health of authorization, audit, and reconciliation; mandatory audit errors or gaps alert within 5 minutes of detection | R-03, R-07 | Operations team; health signal, alerting |
| EH-12 | After recovery, unreconciled sensitive jobs are not published; verify permissions, outputs, deduplication, and audit before reopening | R-04, R-07, R-08 | Operations and data teams; runbook |

EH-02 requires a concrete endpoint list in the implementation specification. EH-06 requires an authoritative reconciliation source. EH-09 requires defining the durability guarantee point and the gap between audit write and opening download access; adding a logger call alone is insufficient.

In the example, the reconciler runs at least once every **5 minutes** during normal operation. EH-11 measures alerting time from detection, not as a substitute for detection latency. A stopped reconciler must have its own health alert.

## 13. Acceptance testing via evidence and fault injection

Testing must observe **both responses and side effects**. A 403 or 500 response does not prove the database was unchanged, no message was sent, or no file was published.

Use synthetic data and controlled environments. Fault injection actively creates failures at the boundary under verification; do not merely mock an exception and assert message strings.

| Case | Condition and action | Expected result | Requirement |
| --- | --- | --- | --- |
| AT-01 | Trigger parser, middleware, route, and application errors | Approved schema; no default debug page or stack trace | EH-01 |
| AT-02 | Exception contains synthetic secret marker and fake SQL | No prohibited content in response; logs comply with data policy | EH-01, EH-08 |
| AT-03 | Compare nonexistent resource with another tenant's resource | Public attributes match policy; no leaks via list, status, or download | EH-02 |
| AT-04 | Authorization checker times out or returns invalid result | No report data read, job created, or new download access granted | EH-03 |
| AT-05 | Input contains CR/LF, markup, and many field errors | No log forgery, no markup execution, no response limit breach | EH-04, EH-08 |
| AT-06 | Concurrent requests with same key, scope, and payload | One logical job; contract-compliant responses | EH-05 |
| AT-07 | Same key with changed payload or caller | Conflict or independent scope per contract; no unauthorized results returned | EH-05 |
| AT-08 | Commit succeeds then connection drops before response | Resubmission within window or authorized lookup returns the original job | EH-05, EH-06 |
| AT-09 | Connection lost when commit outcome is unclear | Outcome remains unknown until reconciled; no replacement job auto-created | EH-06 |
| AT-10 | Prolonged dispatcher failure, worker receives duplicate messages | Retry budget not exceeded; no duplicate publication outside contract | EH-07, EH-10 |
| AT-11 | Stop collector then fill mandatory audit buffer | Telemetry degrades within bounds; no new downloads opened without audit | EH-08, EH-09 |
| AT-12 | Worker crashes after file write, before message ack | Unqualified file stays unpublished; next run reconciles prior state | EH-09, EH-10 |
| AT-13 | Revoke permissions while job is queued or before publication | No publication under stale permissions; status lookup reveals no unauthorized data | EH-03, EH-10 |
| AT-14 | Induce audit gap and stop reconciler in two experiments | Detection latency, alerts, and health signals are measurable | EH-11 |
| AT-15 | Restore pre-revocation snapshot then replay messages | No publication prior to reconciliation; stale permissions not resurrected | EH-12 |
| AT-16 | Abort stream or interrupt during file write | Partial output is detectable, not mistaken for complete download or publication | EH-09, EH-10 |

Timing-inference testing requires predefined sample sets, load, and evaluation methods. Non-disclosure testing for secrets should inject synthetic markers across multiple error sources; a single keyword does not represent the entire data policy.

Evidence includes sanitized requests/responses, state, job counts, audit records, and output store verification results. Retain only what is necessary per the test environment's permissions and retention schedule.

## 14. Operations and recovery

### 14.1. Metrics must not be confused with business state

Track error rates by category, dependency latency, count of unknown-outcome jobs, age of jobs awaiting reconciliation, retry counts, and log drop rates.

Do not use 2xx response counts as completed job counts. Do not use 5xx counts as uncreated job counts. Those metrics describe API responses; business state has its own authoritative source.

A single invalid filter input does not carry the same impact as an authorization outage or an export missing mandatory audit. Alerts must reflect impact on security invariants.

### 14.2. Handling indeterminate outcomes

1. Preserve job ID, reconciliation reference, and timestamps; do not ask users to send sensitive data in support channels.
2. Query the durable state store and outbox.
3. Inspect worker state, artifacts, publication permissions, and handoff events.
4. Record the conclusion with the evidence source; if still unknown, preserve that state and limit further impact.
5. Retry or execute compensating actions only when safety conditions are met.

Do not insert fake events to make counts match. Reconstructed records must state the source, reconstruction time, and limits on what can be asserted.

### 14.3. Conditions for reopening after recovery

Snapshots may contain stale permissions, deduplication keys, and jobs. Before reopening sensitive workers, reconcile against current authorization sources and state outside the snapshot such as the file store or external recipients.

If no trustworthy authorization source is available, keep publication locked. If deduplication or audit metadata is missing, do not assume a job never ran and re-execute it. Runbooks must name responsible owners and reopening conditions for each flow.

Temporary files, quarantined messages, and diagnostic data created during incidents also need expiration handling to avoid becoming persistent shadow data stores.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning `exception.getMessage()` | Content driven by low-level layers or input | Map through public catalog |
| Catching all errors and returning 200 with an empty array | Hides incidents, breaks contracts and metrics | Separate valid results, denials, and system errors |
| Allowing requests through when authorization fails | Incidents become privileged access paths | Require valid decision before operation |
| Sending a new request on timeout | Repeats side effects that may already have happened | Idempotency, unknown state, reconciliation |
| Assuming rollback retracts all data | Misses out-of-transaction side effects | Define release milestones and incident handling |
| Using idempotency keys as access tickets | Leaks results to unauthorized callers | Scope keys and verify current permissions |
| Logging full payloads for debugging | Creates additional exposure points for data and secrets | Field allowlists and restricted diagnostic channels |
| Unbounded retries at every layer | Amplifies load during degradation | Coordinate deadlines, attempt counts, and backoff |
| Protecting only controllers | Proxies, parsers, or workers still leak errors | Cover ingress and egress boundaries |
| Assuming no error logs means healthy | Logger or reconciler may be dead | Health signals and freshness checks |

## 16. Applied exercise

A report-export API returns every exception via the raw `message` field. When the authorization checker times out, it uses a cache with no age limit. After a network error, the client retries with a new key. The worker logs all filters and publishes the file before writing audit.

Perform the following:

1. Select at least five risks, identifying the affected assets and corresponding error paths.
2. Write six requirements with IDs, conditions, behaviors, limits, and evidence.
3. Design error codes for validation, authentication, authorization, conflict, and unexpected errors.
4. Diagram the milestones for job recording, commit, enqueueing, file writing, and opening download access; mark where outcomes may be unknown.
5. Specify the scope, duration, and concurrency handling of idempotency, including permission revocation.
6. Propose tests for authorization failure, lost response after commit, duplicate messages, audit write failure, and stale snapshot recovery.

When self-assessing, inspect every error path across four dimensions: information, permissions, state, and operations. Every requirement must link to an enforcement point and sufficient evidence to draw a conclusion within the defined scope.
