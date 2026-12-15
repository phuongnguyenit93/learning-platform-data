# Recovery structured logging

## 1. How does structured logging help explain the recovery flow?

An account recovery flow may pass through APIs, risk checks, evidence verification, credential updates, session revocation, and notification delivery. When an error occurs, a message like "recovery failed" does not tell which step failed, whether the result was committed, or which dependency encountered an issue.

Structured logging records events as fields with stable names, data types, and meanings. Operators can filter by step, outcome, reason code, and correlation identifier without having to parse arbitrary descriptive strings.

Compare two illustrative records:

```text
Recovery failed for user alice, token=..., error=...
```

```json
{
  "event_name": "recovery.evidence_verification",
  "outcome": "DENIED",
  "reason_code": "EVIDENCE_INVALID",
  "recovery_request_ref": "rr_example_27",
  "duration_ms": 18.4
}
```

The second record expresses the verification result without recording the token or username. However, merely switching to JSON format does not guarantee logs are safe or informative enough. You must also design the schema, data sources, emission points, and sensitive-data handling.

The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#event-attributes) guides recording sufficient information about when, where, who, and what happened. For account recovery, those categories must accurately reflect verification boundaries and the actual state of the workflow.

## 2. Distinguish observability logs from audit and business data

The following three sources can be linked, but do not replace one another:

| Source | Primary question | Limitations to remember |
| --- | --- | --- |
| Business data | What state are the request, token, and credential currently in? | The authoritative source driving actions by design, not merely a log line |
| Security audit | Who performed which sensitive change, on which object, with what result? | Requires an appropriate retention and protection contract |
| Observability logs | Which step is slow, where did an error occur, how are components interacting? | May be delayed, dropped, duplicated, or reduced in detail by configuration |

A log line saying "token consumed" is not the mechanism preventing token reuse. Single-use enforcement must be protected at the authoritative state handler.

Similarly, JSON logs sent to an observability platform do not automatically become durable audit records. If observability logs are sampled or expire early, the absence of a log line cannot be used to conclude a change never happened.

The same underlying schema or event identifiers may be shared across sources, but you must explicitly define which stream is responsible for mandatory security evidence and which serves diagnostics.

## 3. Build a schema contract

An illustrative schema can be organized into the following groups:

| Group | Example fields | Meaning |
| --- | --- | --- |
| Version | `schema_version` | Helps consumers interpret the structure accurately |
| Time | `timestamp`, `observed_timestamp` | Event occurrence time and observability collection time |
| Emitter | `service.name`, `service.version`, `environment` | Component and version emitting the log |
| Event type | `event_name`, `step` | Work or processing boundary being described |
| Result | `outcome`, `reason_code` | Distinguishes business outcome and reason |
| Severity | `severity` | Operational priority level per policy |
| Correlation | `interaction_ref`, `recovery_request_ref`, `event_id` | Links interactions, workflows, and events |
| Trace | `trace_id`, `span_id` | Links to trace context when available |
| Actor | `actor.kind`, `actor.principal_ref` | Actor type and known identity |
| Step measurement | `duration_ms`, `attempt_number` | Processing duration and execution attempt of the operation |
| Dependency | `dependency.name`, `dependency.result` | Result of calling an external component, if any |

This is a proposed schema for this article, not a standard field set across all platforms.

The [OpenTelemetry Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/) distinguishes `Timestamp` from `ObservedTimestamp` and includes trace context, severity, body, and attributes. When mapping an application schema to OpenTelemetry, preserve field semantics; do not assume the JSON names in examples are the exact OTLP wire names or encodings.

Choose explicit data types: `duration_ms` is numeric, `attempt_number` is an integer—not a number in one place and a string `"18 ms"` in another. Use fixed units and define how unknown fields are represented.

Event names and reason codes should have managed value sets. Do not generate a new event name per account, URL, or exception message.

## 4. Log at meaningful business boundaries

There is no need to log every local variable or every database read. Pick boundaries that explain the workflow:

- Receiving a recovery interaction.
- Completing risk evaluation at the relevant step.
- Accepting or denying an evidence verification attempt.
- Granting bounded recovery authority.
- Committing a password, MFA, or passkey binding change.
- Recording or completing session revocation effects per design.
- Accepting, retrying, or failing notification delivery.
- Detecting infrastructure failures that leave the processing outcome unknown.

Event names and outcomes must match the boundary actually reached. For example:

| What actually happened | Appropriate logging | Misleading logging |
| --- | --- | --- |
| Request was enqueued | `outcome=ACCEPTED` for the intake step | `recovery.completed` |
| Evidence was not accepted | `outcome=DENIED` with internal reason code | Marking every case as a system error |
| Credential committed | Event for the committed change | Success logged before transaction finishes |
| Session revocation command pending | Accepted or pending outcome | "All sessions have been revoked" |
| Connection lost while awaiting commit ack | Unknown outcome matching known state | Asserting guaranteed rollback |
| Email provider accepted request | Provider-accepted outcome | "Account owner read notification" |

Do not treat HTTP 200 as business success. A public endpoint may return a uniform message to limit account enumeration, while internal outcomes differ and require separate protection.

## 5. Structured log record example

The following record illustrates a rejected evidence verification attempt, enriched with observation timestamp at the collection layer:

```json
{
  "schema_version": 1,
  "event_id": "evt_example_603",
  "timestamp": "2026-11-24T10:30:00.000Z",
  "observed_timestamp": "2026-11-24T10:30:00.240Z",
  "severity": "INFO",
  "service": {
    "name": "security-authentication-account-recovery",
    "version": "1.0.0-example"
  },
  "environment": "production",
  "event_name": "recovery.evidence_verification",
  "step": "VERIFY_RECOVERY_EVIDENCE",
  "outcome": "DENIED",
  "reason_code": "EVIDENCE_INVALID",
  "interaction_ref": "int_example_52",
  "recovery_request_ref": "rr_example_27",
  "trace_id": "f47ac10b58cc4372a5670e02b2c3d479",
  "span_id": "a1b2c3d4e5f60718",
  "actor": {
    "kind": "RECOVERY_CLAIMANT",
    "principal_ref": null
  },
  "duration_ms": 18.4,
  "attempt_number": 1,
  "message": "Recovery evidence verification was denied"
}
```

Identifiers and values are synthetic. `message` is an application-controlled sentence for human readability; queries should not depend on parsing text from this sentence.

`actor.principal_ref=null` expresses that this event is not yet tied to an authenticated principal. Do not populate the target account ID into `actor` merely because the caller entered the corresponding email.

`attempt_number` in the example is the execution count of the defined operation, not automatically the total number of times a person has tried recovery. If two distinct quantities need tracking, use two fields with distinct meanings.

The `INFO` level only illustrates an expected denial outcome. Policy may elevate severity when signs of abuse appear; do not treat every wrong code as a critical incident by default.

## 6. Correlate requests, workflows, and traces

A workflow can span minutes or hours across multiple user return visits. Do not collapse all identifiers into a single string.

| Identifier | Illustrative scope |
| --- | --- |
| `interaction_ref` | A single API call or server-received interaction |
| `recovery_request_ref` | Recovery workflow record |
| `event_id` | A logical event for reconciliation and deduplication |
| `trace_id` | Trace context of a technical execution chain |
| `span_id` | A unit of processing within a trace |
| `command_ref` | Asynchronous processing intent or retried operation |

A workflow may involve multiple traces. Keeping a workflow reference connects traces without holding a single span open just while waiting for the user to enter an OTP.

Correlation identifiers are references, not authorization evidence. Knowing `recovery_request_ref` must not permit reading the record or completing recovery.

Externally supplied trace or correlation headers must be handled according to the system's trust boundaries. Never treat a caller-supplied string as proof that two actions belong to the same principal or tenant.

When passing work through a queue, propagate required context under a controlled contract. Workers must bind the proper context for the current run and clear it upon completion; avoid letting the previous job's principal or request reference appear in the next job.

If a trace is not persisted due to sampling, logs still need enough baseline information to be interpreted. A `trace_id` in a log does not guarantee a complete trace is available to open.

## 7. Strip secrets before serialization

The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude) warns against directly logging passwords, access tokens, session identifiers, and sensitive data. For account recovery, apply an allowlist of permitted fields right where logs are constructed.

Data that should not appear in observability logs:

- Old or new passwords.
- OTPs, backup recovery codes, or one-time codes.
- Recovery tokens, cookies, authorization headers, and URLs containing tokens.
- TOTP seeds, setup QR payloads, or authentication method private keys.
- Full identity document images or identity verification payloads.
- Raw requests, responses, or security context objects.

Do not log an invalid token on the grounds that "it cannot be used." The server may not yet know whether the token belongs to another context or remains valid elsewhere.

Do not assume hashing an OTP makes it safe to store. Small value spaces can be brute-forced. A challenge reference and verification result usually suffice for observability without storing the code or a transform of it.

Redaction must occur on both success and error paths. Exceptions, provider URLs, or error description strings can carry sensitive information; never pass raw `exception.message` into a "safe" field simply because that field is named `error`.

Enabling `DEBUG` should not disable secret-stripping constraints. Collector configuration can serve as an additional safeguard, but does not replace avoiding emitting secrets from the application.

## 8. Prevent log injection and keep the schema consistent

A device label, user agent, or caller-entered field may contain newlines, delimiters, or sequences resembling another JSON record. Do not build logs via manual string concatenation.

Pseudocode:

```text
safeEvent = RecoveryLogEvent(
  eventName = RECOVERY_EVIDENCE_VERIFICATION,
  outcome = decision.outcome,
  reasonCode = decision.safeReasonCode,
  recoveryRequestRef = serverContext.recoveryRequestRef,
  durationMs = elapsedTime
)

structuredLogger.emit(safeEvent)
```

`decision.safeReasonCode` is a value mapped from an internal code set, not an arbitrary exception string. `serverContext` must be authoritative context, not a raw copy of the caller's payload.

Use a serializer or encoder that performs proper escaping for the target format. Using logger placeholders alone does not guarantee valid JSON output or safe handling of all control characters.

Bound individual field lengths and total event size. When an auxiliary attribute is invalid, drop that attribute, record a safe schema-error marker, and preserve the required event fields. Do not let an oversized user agent cause a security event to be lost completely.

Schema evolution needs a compatibility strategy. Adding fields is usually easier than changing the meaning or data type of existing fields while dashboards still read them. If changing `outcome` or `reason_code`, evaluate the impact on consumers and alerts.

## 9. Business outcomes, severity, and technical errors

Severity indicates operational priority; outcome indicates what result the operation achieved. They are not the same quantity.

An illustrative policy:

| Scenario | Outcome | Usable severity |
| --- | --- | --- |
| An invalid code under normal conditions | DENIED | INFO |
| A policy condition not yet satisfied | DENIED or PENDING depending on logic | INFO |
| Notable signs of bulk guessing | DENIED or actual outcome | WARN per detection policy |
| Verification provider times out | ERROR for the dependency call | WARN or ERROR by impact |
| Credential change committed | COMMITTED | INFO |
| Commit result indeterminate from current view | UNKNOWN | ERROR or policy-required level |

A timeout is not proof that the user supplied wrong information. Nor does a wrong code prove the system is broken.

In retry flows, distinguish a single call failure from the final operation outcome. For instance, the first notification send times out, but the next is accepted by the provider. Do not delete the initial error log, yet do not let queries treat every timeout as a failed recovery workflow.

Step duration should be measured with an appropriate elapsed-time mechanism. Timestamps used for ordering and correlation do not replace reliable duration measurement; clock skew between two hosts can make timestamp subtraction inaccurate.

Explicitly define whether duration includes queue wait time, dependency call time, or user think time.

## 10. Useful queries and counting limitations

When the schema is stable, queries can focus on business questions. The example below expresses query logic, not the syntax of a specific product:

```text
data scope: tenants and records the querier is authorized to read
filter:
  service.name = account recovery service
  event_name = recovery.evidence_verification
  timestamp within target window
group by:
  outcome, reason_code
compute:
  logical event count after deduplicating by event_id
```

Another query can look for requests that committed a credential change without a notification processing outcome, then reconcile against authoritative workflow data. Missing logs alone are not enough to assert a task never ran; the collector may be lagging or events may have been dropped.

Counting log lines differs from counting logical events. Forwarders may resend the same event; operations may have multiple attempts; sampling may omit data.

If accurate success rates or SLOs are required, define the source, denominator, retry handling, and collection limits. Do not take a sampled log set and interpret it as total traffic without stating the methodology.

Do not turn account references, emails, or request references into unbounded metric label sets. Those identifiers may be needed for controlled log lookups, but carry different costs and risks when used as broad aggregation dimensions.

## 11. Protect and observe the log collection pipeline itself

Structured logging can still fail in encoders, buffers, networks, collectors, or search stores. You need visibility into the collection pipeline's state, not just the recovery flow's state.

An operational design can monitor:

- Events rejected for schema violations or size limit breaches.
- Latency from occurrence to observation or indexing.
- Drop counts, full buffers, and resend attempts.
- Authorization errors or lost connectivity to ingestion endpoints.
- Changes to logging configuration and log levels.
- Drift in emitter fields or schema versions.

Sampling, if used for diagnostics, needs a policy separate from security evidence that must be retained. Do not let a flood of `DEBUG` logs crowd out critical events without an alert signal.

Log read permissions must be scoped by data and purpose, including on dashboards, alerts, and exported files. Internal reason codes can assist attackers if exposed through a public endpoint.

When the log pipeline fails, do not retroactively alter committed business outcomes or allow a consumed token to be reused. If a sensitive step requires durable audit persistence before completion, that condition must be designed in the corresponding audit flow, not assumed from a logger call returning.

Logging resource limits are also part of design: callers must not be able to exhaust disk or memory merely by sending oversized payloads or triggering endless repeated errors.

## 12. Illustrative scenarios

### Expired token

The application logs a denied outcome with an allowed internal reason code, processing step, and request reference when available. It does not log the token or a URL containing it. The public response still follows anti-enumeration disclosure policy.

### Identity verification provider timeout

The log describes the dependency error, duration, attempt number, and correlation context. It does not record that the requester "failed verification" when the system only knows no response was received.

### Password change committed, HTTP response lost

Post-commit logs, workflow data, and operation identifiers enable reconciling the outcome. Do not emit a new completion event each time the client resends the same intent.

### Notification task processed on a different instance

Request and command references connect the steps even across different traces. The worker uses the current task's context, records the actual delivery outcome, and omits recovery tokens from error payloads.

Recovery structured logging helps a system explain what happened using structured data. Its value comes from consistent field semantics, logging at accurate points in time, and clear boundaries on sensitive data, correlation, and inferences drawn from logs.
