# Error messages for operators

## 1. Error messages must support an operational decision

Operators are the people or teams responsible for monitoring, triaging incidents, and restoring service under assigned permissions. Operator error messages must help them understand what was observed, the blast radius, job state, and next steps.

For example, a service fails to reach the authorization checker. A line saying "Internal error" lacks the information to distinguish that failure from a slow database. Yet dumping full exceptions, tokens, and connection strings into an operational chat channel risks exposing sensitive data.

In a security requirements module, the objective must be specified as a contract:

> For each operationally significant error group, the system provides a stable code, sufficient correlation context, known impact, execution state, and approved guidance; data is exposed only to authorized principals and channels.

An operator needs to answer at least:

- Which action or component is experiencing an issue?
- What was observed and what remains indeterminate?
- Which data, users, or capabilities may be impacted?
- Did the operation not start, fail, or have an unknown outcome?
- Under what conditions may it be retried, and what must be reconciled first?
- Where is evidence stored, and which team receives escalations if unresolved?

OWASP describes the risks of leaking implementation details via error messages and the need for controlled error handling. See the [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html). Operator-facing design must preserve diagnostic utility within an appropriate access boundary.

## 2. Distinguishing recipients and delivery channels

### 2.1. "Internal" is insufficient to determine detail level

Support staff, on-call operations engineers, and security investigators have different needs. Permission to read a dashboard does not automatically grant permission to view customer data, credentials, or full traces.

| Recipient or channel | Information typically needed | Controls to specify |
|---|---|---|
| Client or service user | Actionable message, support code if needed | Return no internal details outside the API contract |
| Support staff | Error code, case impact, processing status | Restrict tenants, fields, and ability to open evidence |
| On-call operator | Service, environment, timestamp, scope, runbook | Authentication, authorization, role-based detail levels |
| Investigative engineer | Technical context and sanitized supplemental evidence | Elevated permissions with scope, expiration, and audit |
| Shared alert channel | Impact summary and protected lookup link | Minimal content, managed channel membership |
| External tools | Data serving an approved purpose | Data-transfer controls, retention, and access controls |

Information appropriate in a restricted investigative store may be inappropriate in pagers, emails, wallboards, or broadly shared tickets.

### 2.2. Separating per-audience representations from one classification

The same failure can have both a public representation and an operational representation. Link both via references, rather than returning both in one response and relying on the UI to hide internal parts.

For example, a public API returns a specified error response, while operators view an event with technical cause codes and runbooks through an authorized service.

RFC 9457 describes Problem Details for HTTP APIs and stresses that the format is not a debugging tool for underlying implementations. If used, response content must still be bounded by interface and recipient. See [RFC 9457, Sections 4 and 5](https://www.rfc-editor.org/rfc/rfc9457.html#section-4).

An instance ID or correlation ID is a reconciliation key, not a credential permitting anyone to view error details. Lookup APIs or pages must still enforce authorization.

## 3. Minimum contents of a useful message

### 3.1. Deliberately selected components

| Component | Synthetic example | Semantics to specify |
|---|---|---|
| Error code | `AUTHZ_DEPENDENCY_TIMEOUT` | Stable error category for lookup and automation |
| Summary | "Authorization decision not received within deadline" | States observation; avoids unproven root-cause claims |
| Source | Service, environment, region, deployment version | Pinpoints exact component and scope |
| Timestamps | Occurrence time and observation time | Distinguishes fresh errors from delayed telemetry |
| Impact | Export request rejected before job creation | States known impact without assuming system-wide outage |
| Execution state | `NOT_STARTED`, `FAILED`, `UNKNOWN` | Guides reconciliation or retry decisions |
| Correlation links | Event ID, request ID, trace ID if present | Look up evidence under appropriate permissions |
| Next action | Check dependency health per runbook | Concrete steps and operational boundaries |
| Retry conditions | Only after defined checks pass | Never inferred solely from HTTP status or exception name |
| Owner | On-call rotation or service ID in catalog | Identifies handling team and escalation path |
| Supplemental evidence | Reference to controlled details | Separates large or restricted content from summaries |

Not every event needs every field. Projects need an error-group catalog and matching schemas, including how unknown fields are represented.

### 3.2. Stating the accurate level of certainty

"Timeout calling the authorization service" is an observation. "The authorization database is dead" is a conclusion needing separate evidence. Messages may note hypotheses or suspected dependencies, but must distinguish them from verified causes.

Similarly, seeing no errors on other nodes does not prove impact is isolated to one node. State "observed on node X, service-wide impact indeterminate" when that reflects reality.

Never fill gaps with claims like "no data affected" or "safe to retry" when the system lacks evidence to conclude so.

## 4. Examples of operator error messages

### 4.1. Authorization check timeout scenario

Suppose an application requires an authorization decision before creating an export. The dependency does not reply within the deadline, so the application does not create the job.

A summary message might read:

```text
[ERROR] AUTHZ_DEPENDENCY_TIMEOUT
Service: customer-export / production / region-example-a
Observation: authorization decision not received within 2,000 ms.
Impact: current request rejected before export job creation.
Job state: NOT_STARTED.
Tracking: event-example-104 / request-example-83.
Next step: open runbook AUTHZ-DEP-01, inspect dependency health
and connection errors in the same time window.
Constraint: do not bypass authorization checks to proceed with export.
```

The 2,000 ms timeout is an example assumption. `NOT_STARTED` is used only when the system actually knows no job or related business effect was created.

### 4.2. Structured representation

```json
{
  "schemaVersion": 1,
  "eventId": "event-example-104",
  "errorCode": "AUTHZ_DEPENDENCY_TIMEOUT",
  "severity": "ERROR",
  "summary": "Authorization decision not received within deadline",
  "occurredAt": "2026-11-27T08:00:00Z",
  "service": "customer-export",
  "environment": "production",
  "region": "region-example-a",
  "release": "release-example-17",
  "operation": "CREATE_EXPORT",
  "requestId": "request-example-83",
  "dependency": "authorization-service",
  "timeoutMs": 2000,
  "executionState": "NOT_STARTED",
  "impactCode": "CURRENT_REQUEST_REJECTED",
  "retryPolicyRef": "AUTHZ-RETRY-01",
  "runbookRef": "AUTHZ-DEP-01",
  "ownerRef": "team-example-platform",
  "diagnosticRef": "diagnostic-example-31"
}
```

The schema is an application choice, not a mandatory OpenTelemetry format. Values are synthetic. References must resolve through authorization-enforcing services rather than becoming public tokenized links.

Human-facing prose can be localized; `errorCode` and machine-readable field semantics must remain stable. Never force automation to parse localized sentences to identify error types.

### 4.3. Correlating logs and traces

The OpenTelemetry Logs Data Model distinguishes event time from observed time and includes trace context and severity fields. These concepts can standardize correlation. See [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/).

Trace IDs help locate a call chain but do not guarantee a trace always exists. Sampling, collection failures, or traceless tasks require a defined alternative reconciliation path.

Externally supplied request IDs require format and length validation. Caller identity, tenant, and evidence access rights must come from authenticated context, never inferred from client-supplied IDs.

## 5. Detail levels and data protection

### 5.1. Operators still follow least privilege

Exclude by default from general notifications:

- Passwords, access tokens, session cookies, keys, or connection strings with credentials.
- Raw requests or responses containing personal data.
- Signed URLs, queries containing secrets, or document contents.
- Information about other tenants outside handling scope.
- Environment dumps, full configs, or process memory.

Technical fields like component names, regions, or versions may be necessary for operators. Projects must specify which channels permit them rather than opening all details because a channel is labeled "internal."

### 5.2. Exceptions are not sanitized content

Exception messages can contain SQL, user addresses, endpoints with credentials, or payload snippets. Calling `exception.getMessage()` in Java does not produce a safe message.

Stack traces and nested exceptions also require policy. Sanitized evidence may reside in a restricted-access store referenced from summary notifications. Never blast full chains to every alert channel by default.

Check libraries and middleware that auto-log errors. Application handler sanitization does not clean raw copies already emitted earlier by reverse proxies or SDKs.

### 5.3. Untrusted data and support links

Error messages can hold values supplied by clients or dependencies. Enforce schemas, size limits, channel-appropriate encoding, and sensitive-data stripping rules.

Never render HTML from exceptions as trusted content. Never auto-fetch or open a runbook URL returned by an upstream. Prefer `runbookRef` values from a controlled catalog with access checks.

When truncating content to length limits, strip sensitive data before distribution; truncation is not a security control. Truncated segments must also not be routed verbatim into fallback logs.

## 6. Error classification, severity, and message catalogs

### 6.1. Error codes need durable semantics

A catalog may include:

| Illustrative code | Detection condition | What operators need to know |
|---|---|---|
| `AUTHZ_DEPENDENCY_TIMEOUT` | No permission decision within deadline | Whether action was blocked, blast radius, dependency checks |
| `CREDENTIAL_PROVIDER_UNAVAILABLE` | Cannot obtain valid credential from permitted source | Whether job started; never proceed with default credential |
| `UPSTREAM_RESULT_UNKNOWN` | Side-effecting operation sent, outcome unknown | Reconcile per contract before retrying |
| `EXPORT_ARTIFACT_WRITE_FAILED` | Artifact write did not finish | Whether partial objects exist, download status, cleanup path |
| `AUDIT_DURABILITY_UNAVAILABLE` | Mandatory audit durability condition unmet | Which actions are queued or denied per policy |
| `INTEGRITY_CHECK_FAILED` | Integrity verification evidence failed | How to isolate scope, preserve evidence, and escalate |

Catalogs need owners, meanings, schemas, per-audience views, retry conditions, and runbooks. A code's meaning must not change merely because internal implementation changed.

Unclassified errors still require a fallback with a stable code, reference, and safe content. Never hand raw exceptions to operators in place of an unimplemented branch.

### 6.2. Severity differs from incident priority

An `ERROR`-level event indicates a failure per logging convention. Incident priority also depends on impact, scope, duration, capability, and recoverability.

A recurring error across many requests may warrant grouping into an incident. A single integrity or unauthorized-access error may require dedicated handling. HTTP 500 or exception names alone are insufficient to determine urgency.

Document severity mappings across sources and alerting thresholds. Do not mark every error urgent just to make sure operators notice it.

## 7. Remediation guidance must accompany operation state

### 7.1. Timeouts do not automatically mean non-execution

Suppose a service sent a transaction-creation command to a dependency and received no reply. The dependency might never have received it, might be processing it, might have completed it, or might have failed. From the timeout alone, the caller cannot tell which occurred.

If a message says "transaction failed, recreate immediately," operators may trigger duplicate effects. An appropriate state may be `UNKNOWN`, paired with instructions to reconcile using the prior operation's reference.

| Verified state | Information to report | Conditions for next step |
|---|---|---|
| `NOT_STARTED` | No contract business effect occurred | Retry only per policy after root error condition is addressed |
| `FAILED` | Which step failed and any lingering side effects | Verify rollback or cleanup of incomplete parts if applicable |
| `PARTIAL` | Which targets or segments finished and which did not | Resume via safely re-runnable plan |
| `UNKNOWN` | Operation sent but outcome unconfirmed | Reconcile or use proven idempotency mechanisms |
| `SUCCEEDED_WITH_FOLLOWUP_FAILURE` | Core business action completed; subsequent step failed | Do not replay the whole business action just to fix the follow-up |

State names are illustrative choices. Require evidence to assign a state rather than mechanically inferring from exception classes.

### 7.2. Retries must follow operation semantics

Messages should reference a defined retry policy covering conditions, attempt limits, wait intervals, and load-amplification prevention. For side-effecting jobs, define idempotency and unknown-outcome handling.

RFC 9110 distinguishes idempotent methods and restricts automatically retrying non-idempotent requests unless safety or non-application is established. See [RFC 9110, Section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

A "try again later" header or message does not guarantee business effects will not duplicate. When using idempotency keys, reuse, expiration, and scope must obey the contract; never reflexively mint new keys to bypass an unreconciled prior result.

Messages can carry `retryPolicyRef` or structured fields like `retryMode: RECONCILE_FIRST`. Automation must rely on defined schemas, never free-form prose.

### 7.3. Never instruct bypassing security controls

When authorization fails, never suggest "temporarily allow all users." When keys are unavailable, never write plaintext to disk to keep running. When token signature verification fails, never disable verification to restore traffic.

Runbooks may contain approved emergency-recovery paths, provided they specify conditions, authority, scope, duration, audit, and return to normal state. A message does not itself grant authority to run every action it mentions.

Action buttons in operator dashboards or CLIs also require server-side authorization. Reading a notification does not imply permission to run high-impact recovery actions.

## 8. Designing the message generation and distribution pipeline

### 8.1. An illustrative processing flow

```mermaid
flowchart LR
    A["Observed failure"] --> B["Classify and determine state"]
    B --> C["Extract permitted context"]
    C --> D["Build schema-bound event"]
    D --> E["Bounded public representation"]
    D --> F["Operator representation"]
    F --> G["Authorized logs and dashboards"]
    F --> H["Policy-driven alert summary"]
    F --> I["Reference to restricted evidence"]
```

Pipelines must process data before distribution. Channels can receive distinct field subsets per audience; never send the same full object to APIs, pagers, and investigative stores by default.

### 8.2. Handlers need safe fallbacks

The pseudocode below outlines responsibilities, not a complete implementation:

```text
onFailure(error, trustedContext):
    classification = classifyObservedFailure(error)
    safeFacts = extractApprovedFacts(classification, trustedContext)

    operatorEvent = buildOperatorEvent(safeFacts)
    validateAndBound(operatorEvent)

    publishToApprovedChannels(operatorEvent)
    return buildPublicError(classification.publicCode, safeFacts.requestRef)
```

Extraction does not mean copying every property of an exception. Fields need allowlists, explicit types, and size limits.

If classification or message creation itself fails, fallbacks should contain only a generic code, valid reference, and minimal lookup guidance. Never use raw handler exceptions as fallback responses.

A logging failure must not turn a denial into an allowance. Whether to proceed, hold, or deny an operation when telemetry or audit fails must follow that operation's own contract.

### 8.3. Links must be durable without granting access

Event IDs identify single observations. Request IDs tie steps of a request together. Incident IDs may group multiple events. These IDs do not necessarily share lifecycles or one-to-one mappings.

When traces are absent due to sampling or outages, messages should mention alternative lookup paths. Never display a "view trace" button as if the data definitely exists.

Links inside notifications should point to authorization-enforcing lookup services. Avoid URLs containing tokens or personal data. Users holding an ID must still be authorized for the associated content and tenant.

## 9. From error events to actionable alerts

### 9.1. Separating individual events from incidents

An error may be logged without immediately paging an on-call engineer. An incident may be formed from multiple events, metrics, and impact checks.

Alert summaries should include:

- Affected capability or service and observed scope.
- Timeframe, occurrence count, and data freshness.
- Priority per policy, operation state, and remaining unknowns.
- Owner, runbook, and link to protected details.
- Priority action or escalation conditions.

Google SRE emphasizes alert actionability and the toll of excessive paging on responders. Refer to [Google SRE — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) when designing operator paging conditions.

### 9.2. Grouping and load bounding

Group alerts by error code, service, environment, and region. Never create a distinct group per token, email, or request ID. High-cardinality values both drive up cost and spread sensitive data across monitoring systems.

Grouping must not discard required evidence. Summaries can hold counts, first-seen, last-seen, and authorized references to constituent events.

Control alert storms from cascading errors while keeping dedicated paths for risk-critical immediate alerts. Silencing a group requires scope, duration, and change audit; never accidentally suppress signals across unintended channels.

Do not conclude an incident ended simply because new events stopped arriving. The producer or collector may have stopped working. Recovery state requires design-appropriate health checks.

### 9.3. Runbooks are part of the operational contract

A useful runbook states how to verify the error, known impacts, reconciliation steps, authorized actions, stop conditions, post-recovery checks, and escalation contacts.

References should point to matching versions or version-controlled docs. Runbooks for older deployments can steer operators toward outdated actions.

A single instruction to "restart service" is insufficient if restarting drops unreconciled jobs or erases evidence. Guidance must tie to conditions and business-state verification.

## 10. Configuration, read access, and diagnostic data lifecycle

### 10.1. Never use one debug switch to unlock all details

Specifications must govern log-level changes, extra diagnostics, or stack-trace access. Require dedicated permissions, service scoping, automatic expiration, and auditing.

Supplemental diagnostics must still strip secrets and respect data boundaries. Never allow a flag to make public APIs return configurations or raw exceptions in production.

When investigative mode expires, prove the system reverts to normal collection levels. Data collected beforehand still requires appropriate retention and access controls.

### 10.2. Retention by information class

Summaries, technical details, traces, investigative attachments, and incident reports may need different retention periods. Account for copies across collectors, indices, alert channels, tickets, exports, and backups.

Do not retain every detail indefinitely simply because an incident remains open. Legal or incident holds require defined data scope, owner, and review date.

Even a message holding only references may relate to individuals or sensitive events. Mapping lookup permissions and retention also require management.

### 10.3. Ensuring operational tools do not introduce new failures

Dependency messages and content require proper output encoding on display. Attached files or payloads must never auto-execute, and suggested actions must never run merely by appearing in text fields.

Systems must cap sizes and rates, protecting stores from repeated errors filling disks or queues. Fallback messages must also operate under those constraints within designed scope.

## 11. Sample measurable requirements and acceptance matrix

### 11.1. Context and illustrative thresholds

Suppose an admin portal has a public API, operator dashboard, log store, and on-call channel. The project chooses:

- Each critical error group defines code, owner, schema, operation state, and runbook in the catalog.
- Summaries do not exceed 200 Unicode characters under an agreed counting rule; processed JSON events do not exceed 16 KiB UTF-8.
- Mandatory in-scope events are queryable within 60 seconds of durable source write during normal operation.
- When incident conditions hit paging thresholds in policy, alerts reach the on-call channel within 2 minutes under tested failure models and channels.
- Operational metadata is retained 30 days; detailed diagnostic data is retained 7 days unless separately held.
- Supplemental diagnostics are scoped and auto-expire in 15 minutes per illustrative config.

**These are example choices, not mandatory thresholds from OWASP, OpenTelemetry, or RFCs.** Projects must specify measurements, error types, and applicability conditions, including collection outages.

Size limits must never strip error codes, operation states, or minimal references. If details must be dropped, the event must indicate truncation rather than pretending to be complete.

### 11.2. Matrix of risks, requirements, and evidence

| ID | Risk | Concrete requirement | Acceptance evidence |
|---|---|---|---|
| OE-01 | Operators lack starting guidance | Critical errors carry stable code, observed summary, source, owner, and runbook | Trigger each catalog error; notifications contain required fields and link to right docs |
| OE-02 | Internal details leak to clients | Separate per-audience views; never put restricted operator fields in public responses | Compare API and dashboard for the same request; responses omit stack traces, topology, or restricted details |
| OE-03 | Secrets or personal data logged | Extract only approved fields; cover all channels and fallback paths | Inject synthetic tokens, signed URLs, and marked payloads; zero raw values in prohibited sinks |
| OE-04 | Retries cause duplicate effects | Suggest retries only per state and policy; unknown outcomes require reconciliation | Post-commit dependency timeout yields `UNKNOWN`; message avoids instructing immediate re-creation |
| OE-05 | Recovery bypasses controls | Guidance never grants ad-hoc privileges or disables checks outside approved workflows | Simulate authz, credential, and integrity errors; zero branches suggesting control bypass to succeed |
| OE-06 | Observations cannot be linked | Provide contract event IDs and references; missing traces have alternative lookup paths | Test with and without traces, delayed events, and invalid inbound request IDs |
| OE-07 | Out-of-scope readers open details | Dashboards, diagnostic APIs, and exports verify roles, tenants, and evidence permissions | Holders of diagnostic IDs lacking permissions cannot read contents; switching tenants does not expand scope |
| OE-08 | Forged content corrupts tools | Encode, validate schemas, and bound lengths; action links come from trusted catalogs | CR/LF, HTML, delimiters, and rogue URLs produce no forged lines, scripts, or auto-trusted links |
| OE-09 | Alert storms hide impact | Group and rate-control per policy; retain investigative links to constituent events | Generate burst of same-group errors; grouped alert has accurate counts/timestamps without dropping mandatory events |
| OE-10 | Telemetry failures alter security decisions | Fallbacks never emit raw exceptions or convert denials to allowances | Break serializer, kill collector, fill buffers; inspect responses, job states, and reconciliation paths |
| OE-11 | Diagnostics kept or left open too long | Tiered retention; extra debug auto-expires in 15 minutes with audit | Verify expiration across logs, indices, and policy copies; debug access gone past deadline |
| OE-12 | Messages mislead operators | Distinguish observations, hypotheses, unknown scope, and `UNKNOWN` state | Tabletop/drill on dependency faults with varied outcomes; operators identify right evidence before acting |

Each requirement must bind to enforcement components, owners, and test evidence. Never conclude adequacy from a dashboard screenshot looking "detailed enough."

### 11.3. Acceptance criteria for indeterminate outcomes

```gherkin
Given the dependency recorded a side-effecting operation
And the response was lost before reaching the calling service
When the handler builds an operator notification
Then executionState is UNKNOWN per the flow contract
And guidance requires reconciling the prior operation first
And it does not suggest creating a new operation with a fresh ID to retry immediately
And the notification contains only permitted references and no credentials
```

### 11.4. Acceptance criteria for authorization failures

```gherkin
Given the system requires an authorization decision before creating an export
When the authorization dependency times out
Then no export job is created
And the operator receives code AUTHZ_DEPENDENCY_TIMEOUT with state NOT_STARTED
And the public response contains only API-contract fields
And the runbook does not instruct bypassing permission checks
```

These clauses are criteria for projects to build tests, not claims that any real system passes them.

## 12. Usability testing and change management

### 12.1. Testing beyond the handler's happy path

Plans should cover unclassified errors, exceptions containing sensitive data, nested exceptions, rendering failures, missing traces, delayed messages, retries, partial task completion, and diagnostic service outages.

Verify public APIs, local logs, collectors, dashboards, pagers, tickets, and in-scope exports. Cleaning one channel does not prove all other channels are clean.

Drills can ask operators to identify error code, known scope, job state, runbook, and retry conditions from a single notification. Results show whether messages support real decisions or merely pack in jargon.

### 12.2. Code and runbook changes must be managed

Adding dependencies, shifting transaction boundaries, implementing idempotency, or moving from synchronous handling to background jobs can change state semantics. Update classifiers, messages, schemas, runbooks, and tests accordingly.

If a code previously meant "not started" but failures can now occur post-effect, do not keep old retry instructions. Deployment versions inside events aid historical interpretation.

Owners and runbooks also need updates during organizational shifts. Unowned references increase resolution times even if schemas remain valid.

### 12.3. Specification phrases needing clarification

| Vague phrase | What to add |
|---|---|
| "Log full errors for operators" | Error groups, permitted data, audience, channels, and decision goals |
| "Show detailed exceptions" | Which diagnostic parts are needed, data sanitization, and read permissions |
| "Retry transient errors" | Effect state, idempotency, reconciliation, limits, and retry conditions |
| "Include request ID for support" | ID provenance, input validation, lookup path, and authorization |
| "Page on every error" | Severity, impact, paging conditions, and grouping mechanisms |
| "Runbook guides recovery" | Applicability conditions, permissions, stop criteria, result checks, and escalation |
| "Enable debug during incidents" | Scope, duration, audit, prohibited data, and automatic revert to normal |
| "Safe handler" | Fallback branches, logging failures, untrusted data, and fail-safe security behavior |

An operator error-message specification must connect **error observation → impact and job state → permitted data → recipient → evidence → safe action → testing**. Through this chain, messages help operators restore service while upholding system security requirements.
