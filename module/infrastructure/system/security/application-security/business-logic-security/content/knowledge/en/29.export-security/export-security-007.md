# Export audit event

## 1. What must export auditing answer?

A data export feature can execute valid SQL queries yet still violate business rules: an employee exports another branch's data, bypasses approval, reuses a link issued before permissions were revoked, or submits duplicate requests to exceed quotas. When an incident happens, an `export success` log line is insufficient to determine what was permitted and which data may have left the system.

An **export audit event** is a structured record of a security-significant action, decision, or change in the data export lifecycle. It must link the requester, export object, data scope, authorization decision, outcome, and related steps.

For example, a useful event sequence can tell you:

> User `user-42` in `tenant-17` requested an order report export; the system accepted only the permitted branch scope; another manager approved that exact request revision; a worker generated a file containing 1,240 rows; later, a download attempt was denied because the user's permissions had been revoked.

This information supports abuse detection, explaining decisions, and investigations. **Auditing does not replace access control, transactions, or state machines**: logging an unauthorized export does not make that export safe.

In this lesson, the design sits within application business logic security, specifically business invariants, object-level authorization, transactions, and idempotency. Event names, schemas, and illustrative policies are design choices for the example system, not a mandatory standard.

Per the [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), import/export activities and abnormal business logic behavior are event types to consider capturing in security logging.

## 2. Start from business invariants

Suppose a sales management system allows CSV exports by tenant, branch, time range, and column group. Some exports require approval when containing sensitive data or exceeding size thresholds. Users download files via the application or a time-limited access link.

Before designing auditing, lock down these invariants:

| Invariant | Enforcement point | Evidence needed in audit |
|---|---|---|
| Every export belongs to the exact authenticated tenant | When creating, executing, and accessing jobs/files | Trusted tenant, job ID, authorization decision |
| Executed scope never exceeds granted and approved scope | At request normalization, approval, and before execution | Scope version, decision reference, scope fingerprint |
| Sensitive column groups appear only when authorized | When building projection and checking before file publication | Column-set code, masking config version, classification |
| No self-approval when business requires separation of duties | At the approve command | Requester, approver, decision, and denial reason |
| One logical request does not spawn multiple jobs on retry | At request intake and idempotency reservation | Original job ID, replay/conflict events, per-interaction IDs |
| Stale workers do not publish after job cancellation or revocation | At claim and completion | Attempt ID, state version, rejected-completion event |
| Downloads happen only with sufficient current permissions and valid files | At download grant issuance and system-controlled serving | Downloader, grant ID, outcome, expiration, and reason code |
| Files are not published before persisting mandatory evidence | When transitioning to downloadable state | Event committed together with publication state |

Audits must describe **the decision made**. For instance, logging role `MANAGER` does not prove that person was allowed to export everything. Decisions also depend on tenant, branch, object relationship, column set, usage purpose, and approval state.

Data scope also requires clear semantics. A report may use a snapshot at request time, or live data at execution time. The two models yield different results; audits should record `dataAsOf` or a snapshot reference only if the system genuinely provides that guarantee. Never label a query reading changing data as a "snapshot".

## 3. Distinguish events across the export lifecycle

### 3.1. Do not collapse every step into "success"

| Illustrative event | Exact meaning | What it does NOT prove yet |
|---|---|---|
| `EXPORT_REQUESTED` | A job was accepted and durably stored | Not yet approved, no file generated |
| `EXPORT_REQUEST_DENIED` | A request attempt was denied | Not necessarily tied to an existing job |
| `EXPORT_REQUEST_REPLAYED` | Valid retry received the prior request's job | Not a new export |
| `EXPORT_IDEMPOTENCY_CONFLICT` | Previously used key resent with different payload | Must not alter the old job with the new payload |
| `EXPORT_APPROVED` | Authorized approver approved a request revision | Does not allow silently changing filters or columns post-approval |
| `EXPORT_APPROVAL_DENIED` | An invalid approval attempt | Does not necessarily move job to `REJECTED` |
| `EXPORT_STARTED` | Worker claimed processing rights for an attempt | No complete file yet |
| `EXPORT_READY` | File finished and was published as downloadable by the system | Does not prove anyone downloaded it |
| `EXPORT_FAILED` | Job failed per defined handling policy | A single attempt error may just trigger retry, not final failure |
| `EXPORT_CANCELLED` / `EXPORT_REVOKED` | Business change cancelled or revoked export usability | Does not prove the physical file was deleted |
| `EXPORT_DOWNLOAD_GRANTED` | System granted download permission or capability | Does not prove the link was used |
| `EXPORT_DOWNLOAD_DENIED` | A download request or access attempt was denied | Should not return sensitive details to client |
| `EXPORT_DOWNLOAD_STARTED` | Observing component began serving a download | Does not prove client received all contents |
| `EXPORT_DOWNLOAD_RESPONSE_COMPLETED` | Serving component finished the response per published semantics | Does not prove user saved, opened, or read the file |
| `EXPORT_ARTIFACT_DELETED` | Artifact deletion confirmed within tracked scope | Does not guarantee all backup copies were deleted |

Worker retries can emit additional `EXPORT_ATTEMPT_FAILED` events. Emit `EXPORT_FAILED` only when the job truly enters terminal failure. If using a single generic event name, include fields distinguishing `attemptOutcome` and `jobState` so readers do not misunderstand.

### 3.2. Distinguish the state machine from action logs

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: approved or exemption verified
    REQUESTED --> REJECTED: request rejected
    REQUESTED --> CANCELLED: request cancelled
    APPROVED --> RUNNING: valid attempt claimed
    APPROVED --> CANCELLED: cancelled before running
    RUNNING --> READY: checks completed and committed
    RUNNING --> FAILED: terminal failure
    RUNNING --> CANCELLED: cancelled while running
    READY --> EXPIRED: expired
    READY --> REVOKED: usability revoked
```

This is a simplified model; worker retries and leases can be managed via a separate attempt table. Approval exemptions must record the policy basis, never assign a fake "approver" or log as though a human approved it.

Download attempts are usually a separate entity because one file can have multiple downloaders, multiple tries, and multiple HTTP range requests. A denied download does not move a job from `READY` to `FAILED`. Likewise, an unauthorized approval attempt requires auditing, yet does not mean the business request itself was rejected.

## 4. Design an investigable schema

### 4.1. Information groups

Every event needs a schema version so producers and consumers evolve safely. Fields can be grouped as follows:

| Group | Illustrative fields | Purpose |
|---|---|---|
| Event identity | `eventId`, `eventType`, `schemaVersion` | Distinguish events, validate format, deduplicate redeliveries |
| Timestamps | `occurredAt`, `ingestedAt` | Distinguish when event happened from when audit system received it |
| Origin | `producerService`, `producerVersion`, `environment` | Identify which component is responsible for the statement |
| Initiator | `initiator.subjectId`, `initiator.type` | Know who initially requested the business action |
| Acting subject | `actor.subjectId`, `actor.type` | Know who performed the current action, including workers |
| Delegation context | `effectiveSubjectId`, `delegationRef`, `impersonationRef` when applicable | Distinguish the actor from the person represented |
| Targets | `tenantId`, `exportJobId`, `artifactRef`, `downloadGrantId` | Link resources without putting capabilities in logs |
| Authorization | `decisionId`, `policyVersion`, `reasonCode`, `approvalRef` | Explain check basis and outcome |
| Scope | `scopeVersion`, `scopeFingerprint`, `columnSetId`, `classification` | Bind evidence to approved scope and column set |
| Outcome | `outcome`, `stateBefore`, `stateAfter`, `rowCount`, `byteCount` | Describe observed outcome; use only fields fitting the event type |
| Correlation | `interactionId`, `correlationId`, `causationId`, `attemptId` | Trace a single interaction, entire workflow, and direct cause |
| Ordering | `jobVersion` or `transitionSequence` | Reconcile state transition ordering for a job |

Not every field is mandatory in every event. Requests denied before job creation may lack `exportJobId`; unauthenticated callers lack `subjectId`; grant issuance events do not yet have transferred byte counts. Never fabricate fake IDs or put `0` when the real value is unknown.

OWASP recommends logging full context regarding time, origin, subject, and action, while distinguishing event time from log ingestion time. The groups above apply that principle to exports. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

### 4.2. Example `EXPORT_READY` event

The values below are synthetic data. The event represents a worker completing a job; it does not represent a download action.

```json
{
  "schemaVersion": 1,
  "eventId": "e0524a5c-a2a7-43da-a50e-07e5d7a443ef",
  "eventType": "EXPORT_READY",
  "occurredAt": "2026-11-22T03:10:26.418Z",
  "producerService": "sales-export-worker",
  "environment": "production",
  "tenantId": "tenant-17",
  "exportJobId": "export-901",
  "jobVersion": 4,
  "attemptId": "attempt-2",
  "initiator": {
    "type": "USER",
    "subjectId": "user-42"
  },
  "actor": {
    "type": "SERVICE",
    "subjectId": "sales-export-worker"
  },
  "authorization": {
    "decisionId": "decision-684",
    "policyVersion": "export-policy-v7",
    "reasonCode": "SCOPE_AND_APPROVAL_VALID",
    "approvalRef": "approval-112"
  },
  "scope": {
    "version": 2,
    "fingerprint": "hmac-sha256:k3:8c91...",
    "columnSetId": "orders-masked-v3",
    "classification": "INTERNAL_RESTRICTED",
    "dataAsOf": "2026-11-22T03:09:00Z"
  },
  "artifact": {
    "ref": "artifact-550",
    "rowCount": 1240,
    "byteCount": 238144,
    "expiresAt": "2026-11-22T04:10:26.418Z"
  },
  "outcome": "SUCCESS",
  "stateBefore": "RUNNING",
  "stateAfter": "READY",
  "interactionId": "worker-interaction-76",
  "correlationId": "workflow-390",
  "causationId": "event-export-started-58"
}
```

The fingerprint string is shortened for illustration; real systems store the full value. `dataAsOf` is meaningful only because the example assumes the engine genuinely read the corresponding snapshot. `ingestedAt` may be added by the ingestion pipeline outside the producer payload.

`rowCount` is the actual number of data rows written to the artifact, by convention excluding header rows. `byteCount` must specify whether it measures stored artifacts, uncompressed data, or transferred bytes; this example measures the stored artifact. Accurate counts do not prove accurate scope: a 1,240-row file can still contain wrong-tenant data.

## 5. Source facts from the server and minimize sensitive data

### 5.1. Do not let clients self-assert security outcomes

Clients may propose filters or export purposes. The server must determine identity, permitted tenant, effective scope, state, permission check outcomes, and actual row counts from trusted sources.

A payload containing `tenantId`, `approvedBy`, `rowCount`, or `exportedBy` does not make those values true. For multi-tenant administrative tools, the target tenant must still be verified via specific delegation permissions; never simply copy client-sent tenants into events.

Source address info also has trust boundaries. Headers like `X-Forwarded-For` are trustworthy only when processed per trusted proxy configuration. Trace IDs and correlation IDs help link records, yet are not proof of authentication or authorization.

Workers must preserve the initiator from protected job metadata. If every event lists only `export-worker` as actor, investigations cannot tell who requested the export. Conversely, putting the initiator as the actor on every step obscures which component actually built or published the file.

### 5.2. Audit metadata, do not copy exported data

Per the [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), access tokens, passwords, and sensitive personal data typically need to be stripped or protected before logging.

For exports, maintain an allowlist of fields permitted to be logged:

| Log when appropriate | Do not log directly |
|---|---|
| Internal IDs of artifacts and grants | Presigned URLs, bearer tokens, cookies, authorization headers |
| Column-set code and masking version | Individual row contents or sample CSV rows |
| Reason codes such as `TENANT_SCOPE_DENIED` | Entire request bodies or error messages containing customer data |
| Reference to separately access-controlled scope | Full SQL queries containing sensitive literals |
| Subject IDs necessary for investigation | Names, emails, phone numbers if not needed for audit purposes |
| Protected request fingerprints | Raw idempotency keys or filters containing personal identifiers |

If exact approved scope must be inspected, store the normalized representation in a more tightly restricted evidence store and record `scopeEvidenceRef` in the audit event. Define that store's retention so references do not become broken links during investigation windows.

Fingerprints support checking "whether two requests shared the same scope"; they do not reconstruct scope on their own. Plain hashes of low-cardinality filters can be brute-forced. HMAC with protected keys and key version IDs is an option for comparison while hindering external guessing; it still does not turn metadata into safe public data.

Do not use an HMAC scope fingerprint to conclude the artifact was generated correctly. That still depends on the executed query, projection, mapping, and scope checks. To identify exact file versions, store the artifact digest in a trusted metadata store; digests do not replace read permission checks either.

### 5.3. Prevent log content spoofing

Fields such as report names, purposes, and user agents are untrusted data. Bound sizes, validate types, use JSON serializers, and encode properly in audit viewer UIs. Never concatenate strings to build JSON or allow newline characters to forge a new event.

A malformed optional field can be dropped or replaced with a safe placeholder carrying an error flag; do not let it drop the entire security event. For core fields such as tenant or identity, block the action if mandatory context cannot be established. These two cases carry different impact levels.

## 6. Write reliable audits using transactions and outbox

### 6.1. Two patterns prone to gaps

Suppose an application updates a job in the database and sends an event to the audit system:

```text
commit job -> send audit
```

If the process crashes after commit, the job exists without an event.

Reversing the order fails to solve it either:

```text
send "job created" audit -> commit job
```

If the transaction rolls back, the audit claims a change that never occurred. A `logger.info(...)` call inside a database transaction does not automatically participate in that transaction either.

### 6.2. Persist the job and event-emission intent in the same transaction

With a transactional outbox, the business change and event record are stored in **the same transaction of the same database resource**. A relay delivers committed records to the audit store.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Export API
    participant D as Database
    participant R as Outbox relay
    participant S as Audit store
    U->>A: Request export
    A->>A: Authenticate and evaluate permissions
    A->>D: BEGIN
    A->>D: Save job and idempotency record
    A->>D: INSERT outbox EXPORT_REQUESTED
    A->>D: COMMIT
    A-->>U: Job accepted
    R->>D: Read committed events
    R->>S: Send stable eventId
    S-->>R: Confirm durable storage
    R->>D: Mark delivered
```

Critical conditions:

1. `outbox.append` genuinely writes in the same transaction as the job, not just to memory or another database.
2. The relay keeps the same `eventId` when redelivering an event and marks it only after durable storage confirms.
3. The consumer enforces a unique constraint on `eventId` within the agreed identifier namespace; storage and deduplication must be consistent.
4. Undelivered outbox records are not deleted by an age-only cleanup schedule.
5. Monitor lag, retry counts, volume, and unprocessable events.

The relay may send successfully and crash before marking sent. On the next run, the event is resent. This is why designs must handle duplicate deliveries and idempotent processing; never claim an entire flow is "exactly once" merely because an outbox is used.

To prevent an independent consumer from seeing `READY` before central auditing receives it, distinguish two guarantees. Outbox guarantees **durable event persistence alongside the state change**, not immediate visibility across all downstream systems. If the business requires central audit store confirmation before allowing downloads, add an acknowledgment wait step and corresponding state, accepting added latency.

### 6.3. Choose behavior when auditing fails

In the illustrative model, creating jobs and publishing files are sensitive operations requiring durable evidence. If mandatory outbox persistence fails, the transaction must not commit and the application must not return success for that operation.

A temporary outage of the central audit store does not necessarily require halting the API immediately if the outbox persists durably and stays within approved operational limits. When backlog crosses limits, the system may pause accepting new exports per policy. Design limits and responses ahead of time, not when the disk fills up.

**Denial** decisions must still take effect even if the audit destination fails. Never turn deny into allow just to avoid logging errors. A durable fallback queue or dedicated alerting can help preserve evidence; if all storage paths fail, acknowledge the visibility gap rather than pretending it was recorded.

## 7. Java pseudocode illustration at the request intake point

The snippet below is Java pseudocode illustrating transaction boundaries, not a complete implementation. Dependencies like `tx`, `policies`, `idempotency`, and `events` represent contracts to implement in real applications.

```java
public ExportReply requestExport(
        VerifiedContext context,
        ExportCommand command) {

    ValidatedCommand validated = commands.validateAndCanonicalize(command);
    String fingerprint = fingerprints.forRequest(validated);

    return tx.required(() -> {
        Instant now = clock.instant();
        ExportDecision decision = policies.evaluateCreate(
                context, validated, now);

        if (!decision.allowed()) {
            outbox.append(events.requestDenied(context, decision, now));
            // Return result so transaction containing audit can commit.
            return ExportReply.denied(decision.publicReason());
        }

        IdempotencySlot slot = idempotency.reserveOrLock(
                context.tenantId(),
                context.subjectId(),
                "CREATE_EXPORT",
                validated.idempotencyKey());

        if (slot.hasResult()) {
            if (!slot.matches(fingerprint)) {
                outbox.append(events.idempotencyConflict(context, now));
                return ExportReply.conflict();
            }

            ExportJob existing = jobs.getInTenant(
                    context.tenantId(), slot.exportJobId());

            ExportDecision replayAccess = policies.evaluateReadJob(
                    context, existing, now);

            if (!replayAccess.allowed()) {
                outbox.append(events.replayDenied(
                        context, existing.id(), replayAccess, now));
                return ExportReply.denied(replayAccess.publicReason());
            }

            outbox.append(events.requestReplayed(
                    context, existing, now));
            return ExportReply.existing(existing.id());
        }

        ExportJob job = ExportJob.requested(
                ids.newJobId(),
                context.tenantId(),
                context.subjectId(),
                decision.permittedScope(),
                decision.policyVersion(),
                now);

        jobs.insert(job);
        slot.complete(fingerprint, job.id());
        outbox.append(events.requested(context, job, decision, now));

        return ExportReply.accepted(job.id());
    });
}
```

For this pattern to be business-correct, these contracts must hold:

- `VerifiedContext` comes from server authentication and tenant verification; never construct it from arbitrary JSON request fields.
- `validateAndCanonicalize` builds a stable representation for business-meaningful fields. Size limits, data types, and idempotency keys are checked before holding database locks.
- `evaluateCreate` determines request creation permission; the new job stays in `REQUESTED`. Execution permissions and approval requirements are evaluated separately. An allow result here never means workers skip approvals.
- `reserveOrLock` has a unique constraint and concurrency handling even when the key does not yet exist. A "SELECT not found then INSERT" pattern without contention handling is insufficient.
- Key constraints include at least tenant, subject, operation type, and client-supplied key. Key retention must cover the retry window promised by the API contract.
- `fingerprint` includes all parameters meaningful for identifying the request: report type, normalized filters, column set, format, and related options. Never include random per-retry timestamps.
- Checking quotas, approvals, and mutable authorization facts requires appropriate consistency: locks, version checks, reservations, or re-checks before sensitive actions. Placing an authorization function inside a transaction does not make it atomic with an external authorization service.
- `slot.complete`, `jobs.insert`, and `outbox.append` share the transaction; commit failures must propagate before the API returns a success response.

A common mistake is throwing an authorization exception after writing audit data inside the same transaction. If the exception rolls back the transaction, the denial event vanishes too. Returning a typed result lets the audit transaction commit, after which the HTTP layer maps it to the proper response. An alternative is an independent audit transaction, though error behavior must be designed carefully to avoid logging uncommitted business outcomes.

Errors occurring before the transaction, such as malformed requests or unauthenticated calls, need a separate event-recording path if they belong to the audited catalog. Never ignore abusive attempts simply because no job exists yet.

## 8. Bind approvals and worker completions to exact versions

### 8.1. Approving concrete content

Approvals should bind at least `jobId`, `scopeVersion`, scope fingerprint, column set, and request revision. If a user adds sensitive columns after approval, the system must create a new revision and require re-approval or reject the change; never keep `approvalRef` as though content stayed unchanged.

Approval events must distinguish:

- Who initiated the request and who performed the approval.
- Which revision was approved and under which policy.
- Whether the approver held sufficient authority for that scope at approval time.
- Actions denied due to self-approval, wrong tenant, invalid state, or changed revision.

For data requiring current permissions, workers re-verify permissions or delegation validity before running and before publishing. If the business permits running on a fixed delegation, that delegation must be an explicit object with scope, expiration, and revocation conditions. Never implicitly treat a user's old session as a perpetual license.

### 8.2. Publishing files after off-database processing

Building CSVs and writing object storage usually sit outside the database transaction. A completion flow may include:

1. Worker receives an attempt with an ID and fencing token or version guarding against stale workers.
2. Worker reads data within granted scope, builds the artifact in a private area, and records the result manifest.
3. Worker verifies the file was saved successfully, along with row counts, column set, scope, and necessary current conditions.
4. A transaction updates the job from `RUNNING` to `READY` using version comparison, binds the artifact, and writes `EXPORT_READY` to the outbox.
5. If the conditional update fails because the job was cancelled, revoked, or the attempt is stale, the artifact is not published. Record the rejected completion and schedule orphan cleanup.

Objects written before `READY` commits must not be downloadable via public paths. Never use public objects hoping job state alone will stop someone who knows the URL.

A unique constraint for state transition events can key on `(exportJobId, jobVersion, eventType)`. However, it does not replace the conditional update guarding the transition itself. Preventing two duplicate events from being written does not mean preventing two workers from causing business side effects.

If a worker loses connectivity right after commit, a retry must read state and see it already completed. Committed events must not be recreated with a new `eventId` merely because the worker missed the acknowledgment.

## 9. Auditing downloads and observability limits

### 9.1. Downloading through the application

For endpoints like `GET /exports/{jobId}/download`, check permissions for the specific job and artifact, tenant, expiration, revocation state, and recipient conditions. Unpredictable IDs do not replace object-level authorization.

The [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) requires enforcing authorization on every request and every object as appropriate. For exports, creating a job does not grant blanket permission for all future download requests.

If policy requires evidence before transferring data, durably record the authorization or download-start event before sending the first byte. Completion is a subsequent event reflecting what the serving layer observed.

There is no standard atomic transaction spanning a database and a network socket. Processes can crash after sending data but before writing completion events. Therefore, a `STARTED` event without `RESPONSE_COMPLETED` may mean an aborted transfer, an observation failure, or a process crash; one cannot conclude for certain the user received no data.

### 9.2. Downloading via object storage or CDN

When an API returns a signed URL, the API reliably observes only **issuing the download capability**. Actual access happens at storage/CDN. Tracking it requires integrating serving-layer access logs or events while understanding latency, potential omissions, caching, and which identifier fields the platform actually provides.

Never log raw signed URLs just to correlate logs. Design correlation using non-secret metadata, such as serving-layer request IDs and internal mappings to artifacts/grants, if supported by infrastructure. Never assume every storage provider puts `downloadGrantId` into access logs.

An issued capability can remain usable after application permissions change. If revocation must take effect immediately, use an online-checked download path or a revocation mechanism genuinely supported by the serving layer. Short-lived URLs only shrink the risk window; they do not guarantee instant revocation or single-use behavior.

### 9.3. A logical download does not always equal one HTTP request

Browsers or download managers may use `Range`, retries, or parallel transfers. Separate `downloadAttemptId` or logical download sessions from individual storage requests. Total response bytes may exceed artifact size due to re-fetched ranges; never sum them to claim how many times the user received the full file.

A "download once only" design must clarify whether that means one grant issuance, one download session, or one request served. Grant consumption must be atomic, while policy must consistently support or reject ranges/resumes. Auditing only records outcomes; it does not make a grant single-use by itself.

## 10. Protecting the audit history itself

Export audits contain information about data structures, user activity, and sensitive scopes. They are also resources requiring object-level and tenant-level authorization.

- Producers should hold only permissions needed to emit events; they must not arbitrarily modify or delete ingested history.
- Tenant users may view only audit records within their granted scope. Lookups by `eventId` or `exportJobId` still require authorization checks.
- Permission to view audit metadata and permission to download artifacts must be granted separately. Knowing a file exists does not automatically allow reading its contents.
- Administrative operations such as changing audit settings, changing retention, viewing sensitive data, or exporting audit history itself must also be audited appropriately.
- Transport channels and stores must protect confidentiality, authenticate emitters, and enforce access controls matching sensitivity.

Application-level "append-only" does not defend against all database administrator accounts. If the threat model demands stronger tamper evidence, use immutable storage or tamper-detection mechanisms with checkpoints held in an independent trust domain.

Hash chains detect certain alterations only with a trusted anchor; anyone able to rewrite the entire chain can recompute hashes without extra protection. Likewise, signatures do not prove producer-reported data is true: a compromised producer can sign a false statement. Combine authorization, independent reconciliation, and monitoring.

Audit retention and artifact lifetime are two separate decisions. Deleting a CSV after an hour should not discard evidence of that export if policy still requires investigation. Conversely, do not keep personal data in audits indefinitely simply because it is labeled "logs". Retention, anonymization, and deletion policies must fit real needs and organizational requirements.

## 11. Using events to detect abuse and lost evidence

A structured event set enables business-aligned detection rules:

| Signal | Correlation | Interpretation and action |
|---|---|---|
| Frequent tenant or scope denials | By actor, trusted tenant, and time window | Possible object probing or buggy client; investigate before concluding attack |
| Export spike after permission change | Correlate permission events with `EXPORT_REQUESTED` and `EXPORT_READY` | Review data hoarding behavior and validity of permission grants |
| `READY` without mandatory approval evidence | Reconcile job, scope revision, and applicable policy | Alert on potential workflow bypass; also check ingestion lag |
| File served after revocation/expiration | Compare decision timestamp with trusted access logs | Possible uninvalidated capability; review promised revocation semantics |
| Frequent idempotency conflicts | By subject and operation type | Possible abuse or client misusing keys |
| Completed job count mismatches completion events | Reconcile business DB, outbox, and audit store | Detect lost records, relay bugs, or mapping flaws |
| Aging outbox, consumer stuck on schema version | By oldest event age and processing errors | Alert on observability degradation before buffers fill |

Do not count received messages as export counts: messages can be redelivered. Deduplicate by `eventId`, then count by job and appropriate state transitions. Conversely, multiple valid downloads are multiple real actions; do not collapse them away just because they share an `exportJobId`.

For out-of-order events, use job version or sequence to reconstruct state transitions within a job. Timestamps remain essential for investigations yet suffer from clock skew and delivery lag; they do not establish a reliable global total order across all services.

Before alerting on "missing events", wait an appropriate lag window and reconcile against durable sources before asserting a workflow bypass. If a producer was compromised, checks relying solely on that same source can fail together; serving-layer access logs or independent evidence stores add another perspective.

## 12. Essential test scenarios

Audit tests must verify both business side effects and evidence, not merely whether a logger was called. The scenarios below are suggested specifications for implementing systems; this lesson does not assume they have already been run.

| Scenario | Business expectation | Audit expectation |
|---|---|---|
| Tenant A user sends tenant B job ID | Returns no unauthorized metadata or file | Denial event with trusted context; internal details protected |
| Requester self-approves when forbidden | Does not transition to approved state | Captures actor, initiator, version, and exact reason code |
| Adding sensitive column post-approval | Denied or requires approving new revision | Old approval is not used to explain new scope |
| Two concurrent requests, same key and payload | Single job; responses converge to same result | One job creation event; replays distinguished if policy records them |
| Same key with different payload | Returns conflict; leaves old job unchanged | Conflict event recorded without leaking keys or sensitive payload |
| Permission revoked before retry or download | Re-checked against current policy | Idempotency record is not used to bypass object authorization |
| Job creation transaction rolls back | No committed job exists | No `EXPORT_REQUESTED` claiming successful creation from that transaction |
| Outbox write fails in audit-mandatory action | Sensitive side effect does not commit | No false success reported; error signaled via available channel |
| Relay resends after lost ACK | No additional business side effects | Audit store retains one logical event per `eventId` |
| Stale worker finishes after job cancellation | Stale attempt's artifact not published | Trail of rejected completion; no false `READY` |
| Process stops after upload before completion commit | Orphan file inaccessible publicly | Does not claim job is `READY`; file reconcilable and cleanable |
| Client aborts download mid-way | Does not claim full file received | Distinguishes started, aborted, or unknown outcome |
| URL issued but unused | Not counted as an observed download | Only grant-issuance evidence unless another observation source exists |
| Report name contains CR/LF or JSON-like strings | Does not forge events | Data safely serialized, bounded, and displayed |
| Payload contains tokens or PII in filters | Still handled per validation and authorization | Does not leak through events, exception logs, gateway logs, or APM |
| Two range requests and one retry | Enforces download/resume rules properly | Does not infer three complete downloads from three requests |

Tests for rollbacks, unique constraints, concurrency, and redelivery require integration environments with corresponding databases or brokers. Mocking an audit-write function cannot confirm those guarantees. Injecting faults at upload, commit, message send, and ACK boundaries helps catch gaps happy paths often miss.

## 13. Decisions to lock down before implementation

An export audit specification is clear enough when it answers:

1. What does each event name state precisely, which component observes it, and what evidence limits apply?
2. Where are requester, approver, executor, and downloader identities sourced?
3. How are scope, column sets, request revisions, and approvals bound together?
4. Which business changes require atomic audit persistence, and how does the app react when writing fails?
5. Which keys distinguish and deduplicate request, worker, and relay retries?
6. Where can files be accessed, and which source observes actual downloads?
7. How does permission revocation affect running jobs, created artifacts, and issued capabilities?
8. Who may read, export, or administer audit history; which metadata is forbidden from logging and retained how long?
9. Which reconciliation mechanism detects jobs missing events, events missing jobs, and undelivered backlogs?

A useful audit system must explain the chain of decisions that moved data outward while clearly stating what went unobserved. Precision around scope, state, permissions, and outcome semantics is what turns export records into evidence serving business logic security.
