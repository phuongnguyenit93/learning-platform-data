# Error Handling and Logging Requirements — Verifiable Error Handling and Recording

## 1. Objective and Scope

Error handling governs how a system responds when an operation cannot complete as expected. Logging records information for operations, investigation, and verification. These two mechanisms are tightly coupled: a single error may require user feedback alongside audits, metrics, and diagnostic data at differing levels of detail.

Unclear design can return stack traces to clients, write tokens into logs, mask side effects that already occurred, or halt the whole system when log sinks temporarily fail. Therefore, requirements cannot simply say "catch all exceptions" and "log everything."

In the **Verification framework** chapter, this lesson turns information security objectives and threat models into concrete, measurable, verifiable error handling and logging requirements. Requirements connect to authentication, authorization, data, architecture, test criteria, and recovery across the development lifecycle.

After this lesson, learners will be able to:

- Design error contracts that leak no sensitive data while remaining actionable.
- Distinguish diagnostic logs, audits, metrics, and traces.
- Specify logged fields, access permissions, integrity, and retention.
- Define system reactions when mandatory evidence cannot be recorded.
- Write verification criteria for errors, log injection, alerting, and recovery.

Thresholds and schemas in this lesson are project examples, not mandatory standard values. When mapping to a verification framework, lock the version and exact requirement references; IDs below are illustrative internal IDs.

## 2. Distinguishing Outputs of a Single Event

### 2.1. One Event May Need Multiple Representations

| Output | Consumer | Purpose | Appropriate Data |
| --- | --- | --- | --- |
| Error response | Client or user | Know operation did not complete and next steps | Stable error code, safe message, correlation ID |
| Diagnostic log | Authorized developers and ops | Identify technical root cause | Component, error category, filtered context |
| Audit | Authorized investigators or verifiers | Trace who did what to which object and outcome | Logical identity, action, object, status, and timestamp |
| Metric | Monitoring systems | Measure frequency, latency, and resource usage | Bounded labels, counters, and histograms |
| Trace | Operators tracking execution flow | Correlate steps across components | Correlation IDs and minimal metadata |

Never feed a raw exception straight into every output. Details needed for diagnostics may be prohibited for clients or dashboard viewers.

### 2.2. Audit Differs from Debug Logs

Audits must capture events and decisions carrying accountability significance. Debug logs typically support technical troubleshooting and may vary across code versions.

A line saying "called create-order function" does not prove the order succeeded. Distinguish:

- Request received.
- Authenticated or denied.
- Permission decided.
- Operation started.
- Change committed.
- Outcome pending or unknown.
- Retried or reconciled.

Do not let disabling debug logging accidentally turn off mandatory audits. Nor dump entire requests/responses as audits merely because that is easy to implement.

### 2.3. Not All Information Should Be Logged

"Log as much as possible" risks data leaks, raises costs, and buries key signals. Every field needs purpose, classification, access permissions, and retention limits.

Data groups needing strict control include passwords, OTPs, keys, tokens, cookies, credentialed connection strings, customer payloads, and free-form user input.

## 3. Threat Model and End-to-End Example

Suppose a refund service has an API, worker, and test payment-provider integration. Users submit requests, the system checks permissions, records the operation, and executes asynchronously.

Invariants to protect:

- Authentication or authorization failures trigger zero refund side effects.
- Clients receive no secrets or internal structures outside contract.
- Timeouts are never misread as guaranteed absence of side effects.
- Each critical operation has an audit reflecting exact status.
- Client data cannot forge fake audit events.
- When log pipelines fail, the system enforces chosen per-operation policies.
- Unauthorized actors cannot read, modify, or delete evidence.

| Threat or Failure | Impact | Requirement Direction |
| --- | --- | --- |
| Returning raw exceptions | Leaks paths, queries, credentials, or stack traces | Minimal public error contract |
| Logging full bodies and headers | Tokens and personal data enter multiple systems | Field allowlists and multi-layer filtering |
| Data with control chars or markup | Log forgery or breaking viewer tools | Structured encoding and limits |
| Logging success pre-commit | False evidence of side effects | Audit tied to durable state |
| Sink failure causes unbounded retries | Memory, disk, or thread exhaustion | Buffering, backpressure, and budgets |
| Dropping audits when sink fails | Untraceable transactions | Durable storage or blocking policy |
| App admins deleting relevant logs | Loss of investigative capability | Separation of duties and evidence-store protection |
| Restoring logs or data lacking context | Wrong ordering and false conclusions | Reconcile timestamps, states, and origins |

Models must address both untrusted inputs and inadvertent faults in middleware, libraries, proxies, or configurations.

## 4. Specifying Error Responses

### 4.1. Error Contracts Must Be Stable and Minimal

> **ERR-PUBLIC-01:** Every public error response must conform to an approved schema, containing no secrets, stack traces, queries, or out-of-purpose internal details. Disclosed details must match the caller's permissions.

Example:

```json
{
  "code": "OPERATION_NOT_COMPLETED",
  "message": "Unable to complete operation right now. Please check status or contact support.",
  "correlationId": "req-example-42"
}
```

This schema is illustrative and does not require identical codes for every error. Messages should guide next steps without revealing sensitive causes.

Error codes should stay stable for client handling. Avoid naming codes after internal exceptions or package paths if doing so leaks internals and creates brittle coupling.

### 4.2. Mapping Error Categories per Contract

| Category | Applicable Representation | What Must Be Verified |
| --- | --- | --- |
| Invalid input | Validation error code and allowed field names | No reflection of sensitive data or dangerous raw payloads |
| Missing or invalid auth | Protocol-aligned auth failure response | Grants no default principal or session |
| Insufficient permissions | Denial per policy | Returns no data and causes no pre-denial side effects |
| Nonexistent or existence-hidden | Response per object contract | No leaks via alternate paths or metadata |
| State conflict | Controlled business error code | Does not push retries that cause duplicate effects |
| Temporary dependency failure | Incomplete or temporarily unavailable result | Preserves exact state and safe retry guidance |
| Unexpected failure | Generic message and correlation ID | Details restricted to permissioned filtered channels |

Specific HTTP codes must be locked consistently. Do not map every error to HTTP 200 or every exception to one status code that erases handling semantics.

If using 404 to hide object existence, check response bodies, timing, headers, and related paths. One status code alone does not eliminate all side channels.

### 4.3. Responses Must Not Expand Attack Surface

Inspect:

- Framework, proxy, and server error pages.
- Errors before or after auth middleware.
- Validation and parser messages.
- Admin ports, internal APIs, and other protocols.
- Debug modes across environments.
- Cache headers and policies on sensitive responses.

Never enable verbose debug pages in environments with real data just for quick troubleshooting. If dedicated diagnostic channels exist, enforce permissions, audits, and scope.

Sensitive responses must not enter shared caches against policy. Inspect both application and proxy configurations; intended headers fail if intermediaries override them.

### 4.4. Correlation IDs Are Not Access Permissions

Correlation IDs link support inquiries to evidence. They are neither credentials nor proof callers may view logs.

> **ERR-CORR-01:** Correlation IDs must follow bounded formats and lengths, be handled safely, and contain no sensitive data. Client-sent values must never establish identity, trust level, or authorization conditions.

Systems may mint fresh IDs at trust boundaries or accept only validated formats. Never interpolate arbitrary header values directly into filenames, queries, or rendered outputs.

Error-lookup interfaces still require authentication, authorization, and tenant isolation.

## 5. Error Handling Must Preserve State and Permissions

### 5.1. Never Fail Open on Mandatory Controls

> **ERR-SEC-01:** Errors or indeterminate results from authentication, authorization, integrity checks, and mandatory controls must never turn into allows. Degradation behavior must be defined per operation.

Failing to load policy must not grant all roles access. Failing to fetch keys must not skip signature checks.

Blocking one sensitive business flow need not shut down the whole system. Isolated capabilities can continue if they still satisfy requirements with appropriate evidence.

### 5.2. Timeouts Do Not Equal Absence of Side Effects

In refund calls, the provider may have received and executed the request even if the app never received a response. Returning "failed" and letting clients retry with a fresh key risks duplicate refunds.

> **ERR-STATE-01:** Error handling must distinguish confirmed failure, in-progress, and unknown outcomes. Never convert an unknown outcome into a confirmed no-effect conclusion without evidence.

Design idempotency, durable states, and reconciliation. Retries apply only to defined error classes, counts, and budgets.

Error codes can direct clients to check status rather than starting fresh mutations. Messages must accurately reflect the system's level of certainty.

### 5.3. Catching Exceptions Does Not Guarantee Rollback

Mutations may have already committed before response-sending, logging, or downstream-call errors appear. Never assume `catch` blocks undo all side effects.

Document:

- Transaction boundaries.
- Audit recording timing.
- Outbound call intent.
- Side effects already executed.
- Retry or compensation states.
- Irreversible actions.

If using outboxes or equivalents, verify durability and duplicate handling. Never claim exactly-once semantics merely from having a queue.

### 5.4. Success Audits Must Have Exact Meaning

> **LOG-STATE-01:** Success events must reflect defined completion conditions. Intent or start events must never be logged as final success.

For example:

- "Refund request accepted" differs from "refund completed."
- "Written to outbox" differs from "partner received."
- "Callback received" differs from "callback verified and applied."
- "Deletion requested" differs from "all in-scope copies purged."

When audits tie to data mutations, designs should ensure events persist durably with the decision or follow an evaluated consistency mechanism. Best-effort logging at function exit does not automatically meet that requirement.

### 5.5. Centralized Error Handlers with Clear Boundaries

Pseudocode:

```text
handleRequest(request):
    context = createValidatedCorrelationContext(request)
    try:
        result = executeAuthorizedOperation(request, context)
        return mapSuccessfulOutcome(result)
    catch KnownBusinessFailure as failure:
        recordApprovedOutcomeMetadata(failure.code, context)
        return mapToSafeBusinessError(failure.code, context)
    catch UnexpectedFailure as failure:
        diagnostic = extractApprovedDiagnosticFields(failure)
        recordProtectedDiagnostic(diagnostic, context)
        return safeUnexpectedError(context.publicCorrelationId)
```

Never pass raw exceptions into loggers if they might hold headers, queries, or sensitive payloads. Metadata extraction must follow policy, including nested exceptions.

Errors within the logger itself also need bounded handling, avoiding infinite loops of "log error because logging failed" or falling back to returning internal details to clients.

## 6. Log Data Contracts and Preventing Log Injection

### 6.1. Event Schemas Should Be Predefined

Filtered audit example:

```json
{
  "eventId": "evt-example-17",
  "eventType": "refund.request.denied",
  "eventTime": "2027-01-01T00:00:00Z",
  "service": "payment-api",
  "environment": "test",
  "actorRef": "test-actor-3",
  "objectRef": "test-refund-8",
  "action": "refund.create",
  "result": "DENIED",
  "reasonCode": "INSUFFICIENT_PERMISSION",
  "correlationId": "req-example-42",
  "policyRevision": "policy-12"
}
```

Timestamps and identifiers here illustrate format only. Projects must define each field's semantics and trusted source.

Never populate authoritative actors from client-asserted fields. Network source values must also separate direct clients, trusted proxies, and unverified headers.

### 6.2. Allowlists Over Logging Everything Then Redacting a Few Names

> **LOG-DATA-01:** Each event type must specify permitted fields and data handling rules. Credentials, secrets, and out-of-purpose data must never appear in in-scope logs, metrics, traces, or alerts.

Blocklists or token-masking regexes can help, yet are insufficient alone. Secrets can hide inside nested fields, URLs, exceptions, or free-form strings lacking familiar key names.

Inspect all layers:

- Application and libraries.
- Proxies, gateways, and HTTP clients.
- Validation middleware.
- APM and tracing.
- Queues, dead-letter queues, and support tooling.
- Report exports or dashboards.

Hashing an identifier does not automatically make it anonymous data. If using pseudonyms, examine linkability, guessability, and access rights to mapping tables.

### 6.3. Untrusted Data Must Not Forge Events

> **LOG-INJECT-01:** Client or external-system data must not alter event structure, origin identity, severity, or logical record count outside contract. Viewing and exporting logs must handle target formats safely.

Use structured encoders rather than arbitrary string concatenation. Newlines, delimiters, control characters, and markup-like content must be handled safely.

Proper JSON serialization preserves structure, yet viewers may still render unsafe content. Inspect parsers, dashboards, terminals, and export formats.

Do not merely strip a few characters and assume every consumer is safe. Every output format carries distinct rules.

### 6.4. Size and Amplification Limits

For example, a project might cap events at 16 KiB and free-form context fields at 1 KiB post-encoding. These are learning thresholds requiring tuning per need and capacity.

Truncation must keep records valid and preserve mandatory audit fields. Never break encoding or drop `eventId`, action type, and outcome.

Never log full large bodies repeatedly for the same error. Bound retries, repeated stacks, record counts, and processing cost to prevent log amplification.

## 7. Protecting the Full Event Path

### 7.1. Reference Pipeline Architecture

```mermaid
flowchart LR
    U["Untrusted input source"] --> A["Application: authenticate and process"]
    A --> E["Build schema-compliant, filtered event"]
    E --> B["Bounded buffer"]
    B --> C["Authenticated collector"]
    C --> S["Classified log and audit store"]
    S --> Q["Authorized query engine"]
    Q --> V["Safe display or export"]
    S --> D["Detection rules"]
    D --> N["Filtered alert channel"]
    B --> H["Monitor capacity and latency"]
    C --> H
    H --> O["Appropriate independent health channel"]
```

Each stage can drop data, add copies, or alter interpretation. Clarify which stage confirms memory intake, durable persistence, and queryability.

Data written to a local file may not have reached the audit store. A collector returning success is also insufficient if its ack only means receipt into a volatile buffer.

### 7.2. Source Authentication and Write Least Privilege

> **LOG-SOURCE-01:** Log receivers must authenticate sources matching deployment boundaries and assign origin metadata from trusted context. Payloads must never self-assert a different service, environment, or tenant to bypass policies.

Log-shipping credentials should hold rights solely for their assigned scope. Never share one log-store admin credential across all applications.

Cross-boundary connections need transport protection and peer verification per policy. If proxies or TLS termination exist, document downstream hops and trust relationships.

Authenticated sources can still be compromised or emit bad content. Source authentication establishes accountability and scope limits, without proving every event accurately depicts truth.

### 7.3. Read, Search, and Export Permissions

> **LOG-ACCESS-01:** Queries, dashboards, file downloads, and exports must enforce permissions by environment, data class, and tenant scope. Knowing `eventId` or `correlationId` grants no evidence-reading rights.

Check:

- Search APIs, user interfaces, and saved queries.
- Generated export objects or files.
- Shareable URLs and previews.
- Support accounts and admin paths.
- Copies replicated to external analytics tools.

Hiding a dashboard column does not stop the API from returning it. A user-removable tenant filter is not data isolation.

Reading or exporting sensitive audit data should itself be audited appropriately. That audit-access channel must avoid infinite logging loops.

### 7.4. Integrity and Provability

> **LOG-INTEGRITY-01:** Critical evidence must be protected from unauthorized modification, replacement, or deletion via concrete permissions and storage controls. Changes to retention policies, permissions, and log export configs require appropriate independent auditing.

Controls can include separation of duties, append-only writes, versioning, or storage-enforced retention. Assess who can alter policies, delete encryption keys, or tamper with data sources pre-write.

A file labeled "append-only" does not prove admins cannot modify it. Shipping logs to another host is also insufficient if the same credential can delete both copies.

If using hash chains or signatures, specify keys, trust roots, anchors, and gap detection. Hash chains aid tamper detection per design, yet do not prove initial events were truthful or omitted pre-write.

Claims like "immutable" must align with adversary models and real capabilities. Never claim resistance against all admins when they can alter both data and verification mechanisms.

### 7.5. Time and Event Ordering

Distinguish:

- Business or source event occurrence time.
- Application recording time.
- Collector receipt time.
- Durable persistence and search-indexing time.

> **LOG-TIME-01:** Investigative events must record timestamps in a consistent convention, identify sources, and monitor clock skew against project bounds. Late-arriving data must not lose original timestamps or appear as newly occurring events.

UTC works well for storage; UIs can convert to user timezones. Preserve enough context to avoid ambiguity during conversion.

Timestamps across multiple hosts do not guarantee accurate causal ordering. Operations needing reconciliation may require per-object revisions, sequences, or event links. Never infer one effect preceded another solely because one host's clock read lower.

## 8. When Logging Systems Fail

### 8.1. Classifying Data Mandatory Levels

Do not apply one blanket reaction to all logs.

| Data Type | Reaction on Temporary Sink Failure | What Must Never Happen |
| --- | --- | --- |
| Optional debug logs | Can drop or throttle per policy with drop metrics | Exhausting all resources needed by audits |
| Security logs for detection | Buffer and retry within bounds; signal lag or loss | Presenting the system as fully observed |
| Mandatory business audits | Persist durably via approved path or block new mutations | Silently downgrading to best-effort |
| Supplementary metrics/traces | Degrade per design while upholding remaining invariants | Turning observability faults into skipped auth/authz |

Projects must classify which events fall into which group. Never let libraries decide all logging errors are ignorable.

### 8.2. Durable Recording and Forwarding

> **LOG-DURABLE-01:** For operations requiring mandatory auditing, the system must ensure required evidence persists durably per design prior to or atomically with irreversible effects. In-memory acknowledgment alone is insufficient.

One pattern for internal mutations writes the business record and audit intent in the same transaction. A forwarder then delivers the event to the central store.

Verify:

- Failed transactions leave no false success records.
- Committed transactions where the process crashes still deliver events.
- Duplicate deliveries do not misrepresent business effect counts.
- Events not yet in the central store are visible via backlog and lag metrics.
- Buffer permissions and retention also protect data.

Stable `eventId` values assist deduplication or reconciliation. They do not eliminate all duplicate deliveries, so log consumers must understand how to interpret them.

If the effect calls an external system, local transactions do not make external calls and audits atomic together. Durable intents, idempotency, and contracted reconciliation are needed.

### 8.3. Distinguishing Pre-Effect and Post-Effect Failures

This distinction is vital for fail-closed design:

- If no effect occurred yet and mandatory auditing fails, the system may have to reject the new operation.
- If the effect already happened, log-shipping errors do not undo the effect.
- When outcomes are unknown, hold a pending-reconciliation state and discourage retries creating new effects.
- Existing evidence must be preserved as far as practical while signaling via appropriate paths.

Never return "refund not issued" solely because logging errored after the partner already refunded. Responses must reflect confirmed business state alongside clear next steps.

### 8.4. Buffering, Backpressure, and Capacity

> **LOG-CAP-01:** Pipelines must bound memory, disk, queues, retry counts, and timeouts. On reaching limits, enforce per-event-type policies and signal observability loss rather than consuming unbounded resources.

Capacity planning must consider peak traffic, post-encoding size, acceptable outage duration, and catch-up drain rates.

Illustrative assumption: 100 audit events/sec averaging 1 KiB/event needing 30 minutes of buffering. Payload alone is roughly 176 MiB. Real storage still requires overhead, indexes, retries, headroom, and size variance; never treat raw payload math as total disk demand.

Sensitive audit data in buffers also needs access controls and encryption at rest. Ephemeral node disks lacking durability guarantees can lose buffered events when nodes are replaced.

Certain logs may be sampled or dropped per policy, yet never apply that mechanism to mandatory audits. When unable to hold more required audits, react to new operations per locked design.

### 8.5. Preventing Logging Errors from Amplifying Incidents

Use appropriate timeouts, backoff, and jitter for retries. Never let all business threads block indefinitely on a failed sink.

When collectors recover, drain rates must not overload them or starve urgent new events. Prioritization and backlog monitoring are needed.

Parser errors or one schema-invalid event must not trap the whole pipeline in infinite retries. Malformed items can be quarantined in controlled areas with alerts, per policies preserving mandatory evidence.

Error-reporting channels for logging need appropriate independence. If the collector itself is down, logging a warning into that dead collector will not alert anyone. Avoid recursive loops logging logger errors back into the broken path.

## 9. Detection, Alerting, and Measuring Observability

### 9.1. From Risks to Signals

| Scenario | Signal Needed | Verification Question |
| --- | --- | --- |
| Repeated object permission denials | Action type, origin, and filtered outcome | Distinguishable from routine user mistakes? |
| Credential or policy changes | Subject, scope, revision, and outcome | Clear who changed what and what is affected? |
| Unknown refund outcomes | Operation ID, state, and reconciliation attempt | Can operators locate tasks needing follow-up? |
| Audit loss or collector lag | Backlog size, event age, and forwarding errors | Are blind spots detected before buffers overflow? |
| Sensitive log queries or exports | Reader identity, scope, and outcome | Can unauthorized or out-of-need reads be detected? |

Not every event should immediately page on-call staff. Separate audits, actionable alerts, and trend metrics.

### 9.2. Alert Deadlines Must Measure to Destination

> **LOG-ALERT-01:** Every critical alert rule must define condition, window, priority, destination, and delivery deadline. Verification must confirm signals arrive at the designated destination, not merely that the app emitted them.

For example, a project might require alerts on lost mandatory audit capacity to reach the on-call channel within 60 seconds of confirmation. Also specify detection delay if confirmation waits for an observation window.

Arriving at a channel, acknowledgment by notification systems, and human acknowledgment are separate milestones. If human response SLAs are needed, specify them separately with escalation paths.

Notifications should contain only filtered metadata and links to permissioned evidence. Never push secrets or full payloads into broad chat channels for "better context."

### 9.3. Sampling and Deduplication Must Fit Purpose

Debug logs can be reduced or repeated alerts grouped to cut noise. However:

- Mandatory audits must retain full prescribed coverage.
- Alert grouping must not erase scope visibility or occurrence counts.
- Alert rate limits must emit indicators when suppressing or dropping alerts.
- Novel critical signals must not be masked by stale grouped events.

Never use random sampling as evidence that all transactions were audited. If a requirement only needs statistical monitoring, describe that exact assurance level.

### 9.4. Metrics Must Reflect Unobserved Gaps

Monitor:

- Events generated, durably persisted, forwarded, and schema-rejected.
- Retry counts, dropped events by type, and unrecoverable errors.
- Queue sizes, remaining capacity, and age of oldest buffered record.
- End-to-end latency from event occurrence to query availability.
- Missing source heartbeats or silent sources past thresholds.
- Alert delivery errors and backlog drain times.

Never put unbounded `correlationId`, user IDs, free-form URLs, or exception text into metric labels. Investigative details belong in properly permissioned evidence stores.

A dashboard showing zero new errors might simply mean events stopped arriving. Reconcile source health and freshness rather than equating silence with safety.

## 10. Retention, Deletion, and Evidence Recovery

### 10.1. Retention by Data Class

> **LOG-LIFE-01:** Every log and audit group must define purpose, retention period, access controls, deletion mechanisms, and copy handling. Expired data must not persist out of policy merely because it was exported or backed up.

Distinguish search stores, cold archives, buffers, exports, and backups. Deletion schedules on the primary store do not automatically propagate to the rest.

Projects must reconcile retention mandates with deletion obligations. When selecting immutable/WORM storage, evaluate rules before ingesting sensitive data. Never promise both immediate deletion and immutable storage locks in the same scope without resolving the conflict by design.

Exact retention periods must rest on business, investigative, and policy needs. Never pick one arbitrary duration for every event type.

### 10.2. Restores Must Not Corrupt Events or Reopen Permissions

> **LOG-RESTORE-01:** Restoring logs and audits must preserve identifiers, origins, original timestamps, and valid processing states. Restored data must never re-grant revoked read permissions or re-trigger business side effects.

Check:

- Could old `eventId` entries be ingested as brand-new business events?
- Could old notifications re-fire as live alerts?
- Do current permissions and retention apply to restored data?
- Are late-arriving records kept distinct from new ingestion times?
- Do partial restores break correlation chains?
- Can investigators see post-recovery bounds and gaps?

Never replay audit logs as a way to rerun business logic without dedicated controlled design. Event evidence and execution commands are separate data types.

### 10.3. When Secrets Are Found in Logs

Maintain a runbook to:

1. Restrict access and halt copy propagation within affected scope.
2. Identify credential type, time window, and all downstream stores receiving data.
3. Revoke or rotate affected credentials.
4. Preserve minimal evidence in properly restricted areas.
5. Handle copies, exports, and retention per policy.
6. Fix the emitting source and retest all logging paths.
7. Monitor credential usage where relevant evidence exists.

Deleting a line from a dashboard does not revoke secrets already read or copied. Masking values in the UI does not purge raw bytes from backing stores.

Handling evidence must balance investigative needs and data protection under approved policy, never copying full logs out to broader channels.

## 11. Traceability Matrix of Requirements and Verification

IDs in the table belong to this lesson, not clause numbers of a standard version.

| ID | Primary Risk | Enforcement Point | Typical Acceptance Criteria |
| --- | --- | --- | --- |
| ERR-PUBLIC-01 | Error responses leak data | Handlers, proxies, and error pages | Controlled and unexpected errors return only allowed schemas |
| ERR-CORR-01 | Correlation ID spoofing or abuse | Request ingress and lookup tools | Malformed IDs handled; knowing an ID grants no log access |
| ERR-SEC-01 | Control faults open access | Auth, authz, and verification | Timeouts or UNKNOWN never grant permissions or out-of-policy effects |
| ERR-STATE-01 | Timeouts drive duplicate-effect retries | Adapters, state, and reconciliation | Unknown outcomes never reported as confirmed absent |
| LOG-STATE-01 | Success audited at wrong moment | Transactions and state machines | Rollbacks leave no false successes; events match exact milestones |
| LOG-DATA-01 | Secrets or unwanted data logged | Apps, libraries, and pipelines | Canary sensitive values absent from all in-scope outputs |
| LOG-INJECT-01 | Fake logs or unsafe viewer rendering | Encoders, parsers, and viewers | Test payloads create no forged events or unintended execution |
| LOG-SOURCE-01 | Payloads spoof trusted origin | Collectors and sender identities | Source A cannot masquerade as B via payload edits |
| LOG-ACCESS-01 | Unauthorized reads or exports | APIs, dashboards, and export files | Wrong roles or tenants receive zero restricted data |
| LOG-INTEGRITY-01 | Unauthorized evidence modification/deletion | Storage, IAM, and policy | App write rights cannot tamper with, delete, or alter retention |
| LOG-TIME-01 | Misread time or causal ordering | Time sources and schemas | Late events keep original times; clock skew flagged per bounds |
| LOG-DURABLE-01 | Mandatory audits lost after crashes | Transactions, buffers, and forwarders | Committed effects retain durable, reconciled evidence |
| LOG-CAP-01 | Pipelines exhaust resources | Bounds, backpressure, and retries | Sink faults or full buffers trigger policy without unbounded growth |
| LOG-ALERT-01 | Alerts never reach recipients | Detectors and notification channels | Test signals reach exact targets within chosen deadlines |
| LOG-LIFE-01 | Data persists beyond purpose | Retention and copy governance | Expiration verified across all in-scope stores |
| LOG-RESTORE-01 | Restores reopen rights or replay effects | Runbooks and evidence stores | Old data obeys current permissions and never becomes commands |

Each requirement needs owners, scope, priority, and evidence locations. Phrases like "within bounds" or "within deadline" must be filled with concrete criteria in project specifications.

One requirement may need multiple evidence types. Reviewing handler code does not prove proxies will not emit different error pages; inspecting the log store does not prove audits persisted prior to effects.

## 12. Planning Tests and Evaluating Results

### 12.1. Meaningful Test Scenarios

| Scenario | Evidence to Observe |
| --- | --- |
| Parser, validation, or dependency throws unexpected error | Response matches contract; diagnostic channels hold only allowed data |
| Permission check times out | Zero unauthorized effects or default principals |
| Partner accepts operation then response times out | Pending-reconciliation state, idempotent retries, no false success |
| Transaction rolls back after staging intended event | No audit claiming committed effect appears |
| Process crashes post-commit before forwarding | Durable event still ships and links exact effect |
| Same event delivered repeatedly | Not counted as multiple business transactions; forwarding trail clear |
| Inputs containing newlines, control chars, or markup-like text | Log structure, origin, and viewer rendering stay within contract |
| Very long or malformed `correlationId` | Bounded or safely replaced without breaking queries or granting rights |
| Test secrets in headers, URLs, bodies, and nested exceptions | Absent across in-scope logs, metrics, traces, alerts, and exports |
| Other reader or tenant queries or downloads exports | Cannot access restricted data via alternate paths |
| Collector disconnects or buffer disk nears full | Backpressure, alerts, and business reaction obey policy |
| Schema-invalid event stuck in backlog | Does not trap pipeline in infinite loops or silently drop remaining events |
| Skewed clocks or late-arriving events | Origin and receipt timestamps stay separate; skew signal matches design |
| Debug enabled then disabled | Mandatory audits keep flowing without leaking out-of-policy data |
| Restore from old backup | Does not restore revoked rights or replay effects/alerts as new |
| Retention runs across multiple stores | Confirmed deletions or continued holds match scope and deadlines |

Run tests with synthetic data, test credentials, and suitable environments. Never inject production secrets into logs to test filters.

When checking absence of sensitive data, inspect all in-scope paths, not just dashboards. Data may sit in buffers, raw records, or export files.

### 12.2. Separating Evidence Layers

- Design reviews confirm state models, responsibilities, and failure behaviors align.
- Code reviews and unit tests confirm mappings, schemas, and encoders.
- Integration tests confirm side effects, durable audits, and retries.
- Deployment checks confirm permissions, transport channels, configs, and access paths.
- Exercises confirm full buffers, permission revocations, restores, and alert channels.

Mock loggers confirm log calls occurred, not that events persisted durably or reached central stores. Queryable logs also do not prove other copies lack prohibited data.

### 12.3. Conclusions Need Scope and Limitations

Results should distinguish:

- Met criteria within verified scope.
- Failed with concrete evidence.
- Not run or lacking evidence.
- Inconclusive due to environment, timing, or data sources.

An alert arriving at a channel does not prove humans read it. A missing event could stem from loss, lag, bad queries, or wrong permissions. Verify before concluding.

If an unmet requirement carries time-bound risk acceptance, technical status must remain honest. Governance decisions do not turn it into PASS.

## 13. Embedding Requirements in the Development Lifecycle

### 13.1. During Requirements and Design

Inventory events from assets and threat models. Lock error contracts, mandatory audit classifications, and behavior when logging fails.

Identify each field's source, permissions, and retention before adding it to schemas. Design verifiability without opening broad diagnostic endpoints or dumping full configs.

### 13.2. During Development and Integration

Use shared components for error mapping, log encoding, and schema validation where appropriate. Shared libraries promote consistency yet still need inspection of edge paths and effective configs.

Test invariant-breaking scenarios: post-commit faults, dependency timeouts, sensitive data in exceptions, and unresponsive collectors. Do not check merely logger names or presence of log statements.

When schemas change, verify compatibility with collectors, queries, alerts, and retention. Renaming one field can silently break detection rules even while apps continue logging.

### 13.3. Pre-Release and Operations

Bind evidence to exact artifacts, configurations, environments, and policies. Check outer-layer error pages and permissions of any data stores added at deployment.

Monitor freshness, event loss, backlogs, and exceptions. Review debug changes, log levels, export permissions, and retention limits under assigned responsibilities.

When adding services, providers, APMs, or support tools, re-evaluate data paths. Logs filtered in the application may still be captured raw by HTTP clients or proxies.

### 13.4. Managing Changes and Incidents

Link every finding to requirements and enforcement points. Fix root causes across related paths and retest with synthetic data.

If secrets leak, remediate both the credentials and propagated copies; adding a new regex alone never restores safety. If audits are lost, bound the affected window and operations, reconcile where feasible, and record unrecoverable gaps clearly.

## 14. Applied Exercise

A multi-tenant service has an API creating refund requests, workers calling partners, and a support dashboard. The development team proposes returning raw exceptions on error, logging entire requests, and continuing transactions if the log store fails.

Build an alternative specification including:

1. Error contracts for invalid inputs, missing permissions, timeouts, and unknown outcomes.
2. Event inventory across diagnostic logs, mandatory audits, metrics, and traces.
3. Data schemas with trusted sources for key fields.
4. Eight requirements with IDs, owners, enforcement points, and acceptance criteria.
5. Policies for buffering, retries, backpressure, and behavior when audits fail to write.
6. Permissions for querying, exporting, policy changes, and deletion.
7. Plans for alerting, retention, restore, and handling accidentally logged secrets.
8. Three tests covering log injection, post-commit faults, and disconnected collectors.
9. A traceability matrix from risks to requirements, architecture, and evidence.

The specification must clarify what clients learn, what investigators receive, which state audits reflect, and what happens when recording paths fail. When answers bind to risks, enforcement points, and measurable behavior, error handling and logging become verifiable security requirements across the system lifecycle.
