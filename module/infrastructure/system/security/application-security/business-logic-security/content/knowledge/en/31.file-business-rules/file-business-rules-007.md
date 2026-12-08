# File action audit

## 1. What Does Auditing File Actions Protect?

In the **File Business Rules** chapter of the business logic security module, *file action audit* is the creation and protection of evidence for business-meaningful actions on files: uploading, replacing, attaching to records, approving, sharing, downloading, revoking, or deleting.

Auditing must help answer concrete questions:

- Who requested the action, who was authorized to act on behalf of whom, and which component executed it?
- Which file, which version, and in which tenant did the action target?
- Which permission and state conditions were checked?
- Was the request denied, merely accepted, or did it produce effects?
- Which effects were confirmed, and which remain indeterminate?

For example, an employee issues a delete command for an approved document inside a credit record. The API returns `202 Accepted`; a worker deletes the object later. A log line `user deleted file` written upon receiving the request misrepresents reality: at that moment the request may only have been recorded, while the object has not yet been deleted or the command was blocked because the file is under retention hold.

Auditing does not replace authorization, transactions, or state machines. It provides evidence to verify those controls, investigate abuse, and recover when outcomes are ambiguous. A system that logs heavily while still allowing unauthorized value changes has not protected business rules.

## 2. Defining Actions at the Business Level

Never record everything generically as `FILE_UPDATED`. The exact same database update can carry completely different meanings: renaming, replacing content, approving usage, or transferring ownership.

| Action | Objects to Identify | Critical Evidence |
|---|---|---|
| Initialize upload | Upload session, sender, tenant | Who was allowed to bring data into which scope |
| Accept content | File ID, content version | Which content completed upload and was accepted by the system |
| Replace file | Old and new versions | Replace permissions; whether prior approvals stay valid or were invalidated |
| Attach or detach from record | File and business record | Permissions on both objects; before and after relationships |
| Approve or reject | File, version, approval scope | Approver, conditions, and exact approved content |
| Share or grant access | File, recipient, scope, duration | Grantor; exact recipient; effective permissions granted |
| Download or preview | File version, download session | Allow decision and observed data transfer extent |
| Revoke | Grant, share link, or usage right | Effective revocation point and blocked scope |
| Request deletion | File, version, reason | Deletion permission, holds, committed state |
| Delete in storage | Managed object/version | Storage-side outcome; never generalize to all copies |
| Restore | Restored version, re-attachment target | Current permissions and post-restore state |

Systems only need the action types matching their business domain. What matters is that each event name has an explicit definition and a well-defined emission point.

### 2.1. Never Merge File Permissions With Record Permissions

A user may have permission to read a file without permission to attach it to another customer's record. Someone managing a record may not be permitted to replace signed documents inside that record.

A `FILE_ATTACHED` audit event must identify both the file and the target record, along with results of tenant and data-scope relationship checks. Storing only `fileId` leaves investigations into misattached documents lacking crucial facts.

## 3. Writing Invariants for Auditing

| Code | Invariant | Consequence If Violated |
|---|---|---|
| A1 | Every committed business mutation requiring auditing has corresponding durable evidence | Data changes with no trace of who performed it |
| A2 | Events never assert an effect occurred before the effect is confirmed | Log reports deleted when request was only queued |
| A3 | File, version, tenant, and related objects come from trusted facts | Client logs audit for file A while actually modifying file B |
| A4 | Requester, delegated principal, and executing service are never conflated | Worker exercises broad privileges yet actions get blamed on users or generic system accounts |
| A5 | Retries create no extra business effects, yet attempts remain distinguishable when needed | Impossible to tell whether one action or multiple actions occurred |
| A6 | State transition ordering for an object is verifiable | File content replaced post-approval while audit still looks like valid approval |
| A7 | Unauthorized users cannot edit, delete, or read audits out of scope | Audits become a data leak vector or get erased to cover tracks |
| A8 | Audit data omits credentials or unnecessary sensitive contents | Logs become a repository of leaked tokens, signed URLs, or documents |
| A9 | Indeterminate outcomes stay marked indeterminate until reconciled | Timeouts get misclassified as having had no effect |
| A10 | Audit-write failures have defined behavior per action type | System silently proceeds with operations that mandate evidence |

Not every audit event needs to sit inside a business transaction. For instance, recording a denial has no business mutation to commit alongside it. Still, different evidence classes need matching durability guarantees rather than calling `logger.info()` everywhere and assuming it suffices.

## 4. Designing the Event Envelope and Sources of Truth

An audit event typically needs these fact groups:

| Group | Illustrative Fields | Rules |
|---|---|---|
| Event identity | `eventId`, `eventType`, `schemaVersion` | System-generated; never use request ID as the sole identifier for all events |
| Timestamps | `occurredAt`, `recordedAt` | Occurrence time and ingestion time may differ |
| Scope | `tenantId`, `businessObjectType`, `businessObjectId` | Derived from verified context and actual objects |
| File content | `fileId`, `contentVersion`, `contentDigest` | Identifies exact version, not just filename |
| Subjects | `initiatedBy`, `onBehalfOf`, `executedBy` | Separates initiator, delegation, and executing component |
| Authorization decision | `authorizationDecision`, `policyVersion`, `reasonCode` | Structured decision; never store authentication tokens |
| Outcome | `outcome`, `stateBefore`, `stateAfter` | Records only after-state confirmed within event's scope |
| Flow links | `requestId`, `correlationId`, `causationId`, `operationId` | Connects steps, not proof of authorization |
| Concurrency | `aggregateVersion`, `attemptId`, `workerEpoch` | When verifying ordering and fencing stale workers |

### 4.1. Request Actor vs. Worker Actor

A valid delegation example may be:

```text
initiatedBy = user U17
onBehalfOf = business team authorized via delegation D8
executedBy = file-retention-worker
```

Never take `onBehalfOf` blindly from headers or client-filled form fields. If delegation exists, the server must verify it and store a reference to the corresponding delegation decision.

For automated policy-driven tasks, the business actor may be a policy or service rather than the original uploader. Blaming every automated deletion event on the file's creator misattributes responsibility.

### 4.2. Filenames and Network Addresses Are Untrusted Inputs by Default

Filenames can contain newline characters or strings mimicking log entries. Use structured logging and proper encoding; never concatenate filenames directly into plain-text lines meant for visual inspection or regex parsing.

IP addresses from forwarding headers are trustworthy only per trusted proxy configuration. IPs and user agents are corroborating signals; they do not prove a specific human acted. Never use them to replace authenticated session identities.

### 4.3. Structured Event Example

```json
{
  "eventId": "evt-901",
  "schemaVersion": 1,
  "eventType": "FILE_DELETE_REQUESTED",
  "occurredAt": "2026-11-22T03:15:00Z",
  "tenantId": "tenant-A",
  "fileId": "file-117",
  "contentVersion": 4,
  "aggregateVersion": 12,
  "initiatedBy": {"kind": "USER", "id": "user-17"},
  "executedBy": {"kind": "SERVICE", "id": "file-api"},
  "authorizationDecision": "ALLOW",
  "policyVersion": "file-policy-8",
  "outcome": "COMMITTED",
  "stateBefore": "AVAILABLE",
  "stateAfter": "DELETE_PENDING",
  "reasonCode": "AUTHORIZED_OWNER_REQUEST",
  "operationId": "delete-op-83",
  "requestId": "req-215"
}
```

This event proves the deletion request and state transition committed. It does not assert the object vanished from storage, backups, or caches. Identifiers merely illustrate structure, not secrets or client-accessible storage paths.

## 5. Distinguishing Intent, Decision, and Effect

An action can pass through multiple observation points:

```text
Receive request
  → authenticate
  → evaluate permissions and invariants
  → commit mutation or accept job
  → execute asynchronously
  → confirm external system effect
```

Never apply a single `SUCCESS` label across the entire chain.

| Outcome or Milestone | Meaning | What It Does Not Yet Prove |
|---|---|---|
| `ATTEMPTED` | Component observed an attempt | Request was authorized or had an effect |
| `DENIED` | Decision blocked the action | No bypass exists in another component |
| `ALLOWED` | Policy permitted at check point | Mutation committed or file was delivered |
| `COMMITTED` | Change within transaction boundary completed | External database effects completed |
| `STARTED` | A session or task was accepted to begin | User received complete data |
| `FINISHED` | Executor observed completion per definition | User read or saved the file |
| `FAILED` | Error identified within observation scope | No effects occurred or all effects rolled back |
| `OUTCOME_UNKNOWN` | Effect not yet determined | Safe to retry without reconciliation |

Denials must distinguish permission refusals from invariant violations such as active holds, stale versions, or missing approvals. Internal reason codes aid investigation; external responses still follow information-disclosure limits.

## 6. Writing Audits in the Same Transaction as State Transitions

### 6.1. The Check-Then-Log-Separately Flaw

```text
Share permission change commits → process crashes before writing audit
  → permissions expanded with missing evidence.

Audit writes successfully → permission change transaction rolls back
  → audit describes a change that never took effect.
```

For mutations within one database, write local audit records and outbox entries in the same transaction as business state. Post-commit, a relay exports outbox events to the audit store for querying or independent archival.

```mermaid
sequenceDiagram
    participant U as User
    participant A as File service
    participant D as Database
    participant W as Outbox relay
    participant L as Audit store
    U->>A: Request action on file/version
    A->>D: Begin transaction, lock object, and verify preconditions
    A->>D: Write state + local audit + outbox
    D-->>A: Commit
    A-->>U: Confirmed outcome
    W->>D: Read committed outbox
    W->>L: Send eventId and event
    L-->>W: Confirm ingestion
```

If the relay pauses temporarily, local evidence survives inside the committed boundary. Monitor lag and capacity so prolonged outages do not exhaust durable storage.

### 6.2. Java Pseudocode for a Deletion Request

This pseudocode illustrates responsibilities, not copy-paste runnable code. It assumes file metadata, local audits, and outbox share a database; permission and state changes obey proper locking.

```java
DeleteReceipt requestDelete(
        AuthenticatedPrincipal principal,
        VerifiedTenantContext tenant,
        String fileId,
        long expectedAggregateVersion,
        String operationId) {

    return transactions.required(() -> {
        AuthorizationGuard guard = guards.lockForTenant(tenant.id());
        FileRecord file = files.lockByTenantAndId(tenant.id(), fileId)
            .orElseThrow(NotFoundException::new);

        access.requireCurrentDeletePermission(principal, file, guard);
        // Arbitrate operationId within verified scope; altered payload is a conflict.
        DeleteOperation operation = operations.claimOrLoad(
            tenant.id(), principal.id(), operationId,
            file.id(), expectedAggregateVersion);

        if (operation.alreadyCommitted()) {
            return operation.authorizedReceipt();
        }

        file.requireVersion(expectedAggregateVersion);
        file.requireDeletionAllowedByCurrentRules();

        FileState before = file.state();
        file.markDeletePending();
        files.save(file);

        AuditEvent event = auditEvents.deleteRequested(
            principal, tenant, file,
            before, file.state(), file.aggregateVersion(), operation.id());

        auditRepository.appendRequired(event);
        outbox.appendAudit(event.eventId(), event);
        deletionTasks.enqueueInDatabase(file.id(), file.contentVersion(), operation.id());
        operations.complete(operation, file.aggregateVersion());

        return DeleteReceipt.pending(operation.id(), file.aggregateVersion());
    });
}
```

`enqueueInDatabase` writes a job or job outbox row inside the transaction, rather than calling an external queue while assuming atomicity. The claim repository must also enforce deduplication through real arbitration mechanisms, not an unconstrained `SELECT` then `INSERT`.

If `appendRequired` fails, the transaction rolls back alongside file state. Workers only observe committed deletion jobs. Storage object-deletion events are recorded separately once corresponding outcomes arrive.

Here, replays are detected before re-applying version preconditions yet after checking current permissions. Operation keys must bind to request fingerprints, including file ID and expected version. Same key with a different request is a conflict, never grounds to return another operation's receipt.

## 7. Recording Denials and Handling Audit Failures

### 7.1. Denials Cannot Rely on Rolled-Back Transactions

If `FILE_DELETE_DENIED` is written inside a transaction that then throws an exception causing rollback, the audit itself vanishes. Use a suitable independent write path, such as a separate transaction or a collector with durable ingestion guarantees, with clear error handling.

Never catch a generic exception and label every failure `DENIED`. Database errors, stream errors, and authorization errors are distinct events. For unauthenticated requests, never record a client-claimed user ID as a verified actor; log `UNAUTHENTICATED` alongside sanitized request facts.

A denied caller may not be authorized to know whether the file exists. Audits should store the decision and input identifiers in appropriate fields without fabricating metadata for unloaded or unauthorized files.

### 7.2. Defining Behavior When Auditing Fails

Select behavior by action type and system guarantees:

| Scenario | Designable Behavior |
|---|---|
| Permission change mandates audit, database fails to save audit | Roll back mutation; return appropriate error |
| Central audit store unavailable, local outbox stays durable | Continue per policy and alert on export lag |
| Sensitive download start requires proof before serving bytes | Do not start stream if start evidence cannot persist |
| Stream sent partial bytes then end-event write fails | Log incident and reconcile; never claim zero bytes sent |
| Denial write path saturated by attack traffic | Rate-limit, alert, and protect business actions; never relax permissions |

"Fail closed" applies only where the system still controls the effect. Once data has been transmitted or an external service executed, returning an error code does not undo that effect.

If using sampling for high-volume telemetry, separate it from mandatory full auditing. Never silently sample permission-change events while still claiming full traceability of all changes.

## 8. Auditing Downloads and Signed URLs

File downloads are where audits most easily overclaim:

```text
Authorized download ≠ issued URL ≠ started stream
                    ≠ server finished writing response ≠ user read file.
```

With an authorizing gateway controlling the download path, record:

- Grant or denial decision for the exact file/version.
- Started download session and the bound actor.
- Bytes observed transferred by the gateway, stream result, and connection errors.
- Range or resume requests tied to the same session per system contract.

A single file can be downloaded across multiple requests. Never count every Range as a new downloader, and never treat `HEAD` as proof of receiving content. Define `FINISHED` according to what the server can observe.

With direct signed URLs, the application typically knows only that it issued the URL. Knowing whether the URL was used requires logs or events from storage/CDN. Bearer URLs can be forwarded to others, so the URL recipient is not necessarily the actual downloader.

Never log full signed URLs, grant tokens, cookies, or Authorization headers into audits. Correlate via secret-free grant IDs, operation IDs, and controlled internal object/version references. Also verify access logs, reverse proxies, and analytics tools do not inadvertently capture those secrets.

## 9. Asynchronous Workers, Retries, and Actual Deletion Outcomes

### 9.1. One Operation Can Have Multiple Attempts

A deletion flow typically emits events:

```text
FILE_DELETE_REQUESTED
  → DELETE_ATTEMPT_STARTED
  → STORAGE_DELETE_CONFIRMED or DELETE_ATTEMPT_FAILED
  → FILE_DELETION_FINALIZED when business conditions are met
```

Separate stable `operationId` from `attemptId`. Retries due to lost responses preserve the operation identifier to avoid duplicate effects. A failed attempt must never overwrite another attempt's confirmed final outcome.

If storage deleted the object yet the worker missed the response, record an indeterminate outcome and reconcile against the exact object/version. Never infer from a timeout that the object still exists. If "not found" is treated as idempotent success, ensure the worker queried the exact object and deletion policy genuinely accepts that result.

### 9.2. Deletion Confirmation Scope Must Be Specific

`STORAGE_DELETE_CONFIRMED` must be defined per actual storage semantics. In versioned storage, an operation might only place a delete marker on the current version while old versions remain. Origin deletion alone does not prove backups, replicas, thumbnails, or caches were removed.

Audits should distinguish logical deletion, access revocation, deleting one object/version, and completing deletion across committed scope. Never emit `ALL_COPIES_ERASED` merely because one storage API returned success.

### 9.3. Evaluating Conditions at Worker Execution Time

After a deletion request, a file may be placed on hold, approval may be revoked, or the job may be cancelled. Policy must define which decisions stay pinned and which conditions require re-checking at execution.

Workers must record the context evaluated at the decision point rather than copying stale check results as if they were current. If workers use time-bound mandates, audits must link to that mandate rather than inferring rights merely because a message sat in a queue.

With fencing tokens or epochs, log the epoch for investigation while still enforcing checks at relevant mutation boundaries. Auditing shows what a stale worker attempted; logging epochs alone does not stop stale workers from writing data.

### 9.4. Preventing Duplicate Commit Events on Outbox Export

Outbox relays can redeliver the same event. Audit stores must recognize duplicate `eventId` values so one permission change does not appear as multiple independent changes. Same event ID with differing payload is an integrity error requiring investigation, never silent overwriting.

Conversely, distinct retry attempts must carry distinct event IDs linked to the same operation. Deduplicating all events by `operationId` erases the history of attempts, denials, and reconciliations.

## 10. Event Ordering and State Transitions

### 10.1. Timestamps Are Not Absolute Ordering

Services can experience clock skew; relays can deliver late; two events can reach the audit store opposite their commit order. A later `recordedAt` does not prove an action occurred later.

For each file, increment `aggregateVersion` inside the same transaction as metadata changes. Every transition event records the version plus before/after states. If one mutation emits multiple events, distinguish order within the transaction or share a suitable change ID.

```text
file F, aggregateVersion 40: APPROVED, contentVersion 6
file F, aggregateVersion 41: CONTENT_REPLACED, contentVersion 7
file F, aggregateVersion 42: APPROVAL_INVALIDATED, contentVersion 7
```

If business rules require content replacement to simultaneously invalidate approval, the last two mutations must execute atomically or as one transition leaving no window where the new version sits under the old approval. Auditing does not legitimize an invariant-violating window merely by recording it thoroughly.

### 10.2. Approving the Exact Content Version

Approvals should bind to `contentVersion` or a trusted immutable content identifier. An unchanged filename does not mean unchanged content.

Digests help verify matching content, yet do not prove who may read or whether content was properly approved. Content versions and metadata must be managed so objects cannot be swapped beneath one reference while retaining old approval markers.

### 10.3. Causal Links Instead of Time-Only Correlation

A `FILE_SHARE_REVOKED` event should carry a `causationId` linking to the revocation request or triggering policy event. If a subsequent download request is denied, links across grant/file/version and policy state explain the cause without guessing from nearby timestamps.

For multi-object actions like moving a file between two records, share an `operationId` and record state evidence for involved objects. Do not expect simple global total ordering across every tenant and service unless the architecture provides that guarantee.

## 11. Protecting Audits Against Tampering and Missing Events

### 11.1. Restricting Write and Administrative Privileges

Business services should hold only the privileges needed to append events per design. Audit readers do not inherently gain rights to edit audits or download full file contents.

Separate permissions for querying, exporting reports, configuring retention, and managing storage archives. Administrative changes—such as widening audit read scope, altering log export settings, or shortening retention—must also be tracked via sufficiently independent channels to prevent changers from hiding tracks.

An `immutable=true` column or a "never run UPDATE" convention creates no immutability guarantee if credentials can still arbitrarily modify and delete rows. Enforce actual permission boundaries, suitable storage mechanisms, and monitoring of privileged actions.

### 11.2. Tamper Detection Differs From Completeness

Mechanisms to consider based on required assurance:

- Append-only access for normal usage paths; restrict direct update/delete privileges.
- Store copies in an independent administrative domain or archive with corresponding protection policies.
- Use digests, signatures, or hash chains with explicit verification rules.
- Persist independent checkpoints/anchors and reconcile against authoritative state transitions.

Hash chains help detect mid-chain tampering, yet alone do not prove every action was logged. If an attacker truncates the tail of the chain without an independent anchor, auditors may not know the tail ever existed. Assurance drops further if the attacker controls both the data and signing keys.

Hash chains under concurrent writes require ordering rules and append arbitration. Never assume chaining `previousHash` independently inside each process produces a consistent global chain.

### 11.3. Detecting Missing Audits

Reconcile critical metadata mutations against local audits/outbox, monitor export watermarks, and alert on stuck jobs. Reconciliation should cover API paths, admin tools, migrations, and workers mutating the same data.

A gap in sequence numbers does not prove an attack: sequences can skip numbers on rollback. Conversely, zero gaps do not prove completeness if an update path never emitted audits. Understand sequence generation and reconcile against actual mutation sources.

Database triggers can help capture data changes, yet typically lack full business actor, approval, or reason context. If used, design trusted context propagation and avoid treating triggers as complete workflow evidence.

## 12. Protecting Sensitive Data Inside Audits

Audits themselves can be sensitive data. File lists, customer names, user-record relationships, denial reasons, or recipient details can leak business data.

### 12.1. Log Minimally Yet Sufficiently for Investigation

Prefer structured identifiers and reason codes over copying file contents. For permission changes, record necessary before/after permission scopes without dumping entire recipient profiles. For content changes, store versions/digests and change types rather than full bytes.

Do not treat hashes of low-entropy fields like emails or phone numbers as safe anonymization. Values can be guessed and correlated; even pseudonyms can re-link across systems. Choose minimization and protection suited to audit goals.

### 12.2. Query and Export Authorization

Audit lookup endpoints must check tenant, object scope, and history-view permissions. Current file management rights do not necessarily imply rights to read all prior sensitive history; define explicit policy.

A `tenantId` query parameter is not a security boundary. The server must bind the verified tenant and apply filters at the data source. Search, count queries, autocomplete, and audit exports must enforce matching scope.

Audit sensitive audit-read/export actions per policy, while avoiding infinite loops where writing an audit event triggers endless new events. Use distinct administrative event types or dedicated pipelines with explicit rules.

### 12.3. Retention Periods Differ From File Lifetimes

Deleting a business file does not necessarily mean immediately erasing all action evidence on that file. Conversely, retaining audits forever is not automatically appropriate either. Define purpose, retention periods, and hold conditions per system policy.

Audit expiration workflows must be authorized, controlled, and governed with matching administrative evidence. Never let users erase history to make past actions appear never to have occurred, or wipe deduplication ledgers to re-apply effects.

## 13. Action and Audit Testing Matrix

Set up two tenants, authorized and unauthorized users, multiple content versions, an approved file, a held file, a temporarily unavailable audit store, and retry-capable workers.

| Scenario | Evidence to Verify |
|---|---|
| Authorized user updates share permissions | Permission state and commit event coexist; recipient/scope match |
| Unauthorized user requests deletion | State unchanged; denial event recorded via designed path |
| Tenant A uses tenant B's file ID | No unauthorized effects or metadata; actor and tenant recorded accurately |
| Filename contains newline characters | Audit keeps structure; no forged extra log line |
| Client spoofs actor/correlation headers | Actor comes from verified source; correlation never becomes authorization proof |
| Local audit write fails pre-commit | Audit-mandatory action rolls back; no dangling post-transaction jobs |
| Crash after metadata edit before commit | No `COMMITTED` event exists independently of rolled-back change |
| Crash post-commit before response | Existing operation reconciled; retry creates no second business mutation |
| Relay redelivers same event ID | Audit store does not display two independent state transitions |
| Same event ID with altered payload | Integrity violation detected, no silent overwrite |
| Central audit store down | Outbox stays durable; lag alerts and export recovery work |
| Content replaced post-approval | Content/approval links and new state reflect invariant accurately |
| Two updates share expected version | Concurrency resolved cleanly; audit reflects committed transition |
| Signed URL issued but unused | Only issuance evidence exists; never reports user downloaded |
| Stream interrupted mid-transfer | End event reflects error/observed scope; never reports complete file receipt |
| Range or `HEAD` requests | Not equated with full content receipt |
| Delete worker times out post-effect | Indeterminate result reconciled; never asserts storage kept bytes |
| Storage has versioning or caches | Deletion event never claims beyond confirmed scope |
| Stale worker resumes post-epoch bump | Fencing blocks effect; stale attempt remains traceable |
| Cross-tenant audit reader | Cannot read, count, or export out-of-scope data |
| Admin credential alters or deletes audit | Restriction/detection controls fire per designed guarantees |
| Scan logs for secrets | No tokens, cookies, full signed URLs, or unnecessary file contents |

### 13.1. Placing Faults at Exact Boundaries

Integration tests should inject failures pre-commit, post-commit before response, pre-outbox dispatch, and after audit store ingestion before relay confirmation. Each point produces a distinct recovery scenario.

For transactions, inspect business tables, local audits, outbox, and operation ledgers. Mocking `appendAudit()` to return success does not prove real data commits atomically.

For denial audits, confirm events do not roll back alongside business exceptions. For audit-path failures, confirm the system obeys defined policy, especially before releasing sensitive data.

### 13.2. Concurrency and Ordering Tests

Coordinate two requests concurrently editing one file/version or a worker racing against revocation. Verify audits accurately reflect the winner and the blocked attempt; no `COMMITTED` event exists for ineffective changes.

Have the relay deliver events out of order to verify investigation tools still reconstruct transitions via aggregate version and causal links. Never require ingestion order to equal business order if the architecture does not guarantee it.

## 14. Investigation and Logic-Abuse Alerting

An investigative query should start from file ID, content version, or operation ID, then join to request, actor, authorization decisions, and related attempts. Never start by assuming a `success` log line proves every step completed.

Example investigating a replaced approved document:

```text
1. Identify approved contentVersion.
2. Locate operation that replaced content and corresponding aggregateVersion.
3. Check actor, delegation, and authorization decision at replacement time.
4. Verify old approval was invalidated or handled per policy.
5. Locate grants/downloads tied to the new version.
6. Reconcile audits against authoritative state and indeterminate gaps.
```

Useful signals include repeated out-of-scope ID probes, downloads right after permission revocation, content swaps near approval time, shares outside typical groups, deletions blocked by holds, and rising outbox lag.

Alerts should tie to invariants and context. Many retries may reflect network issues; a single file swap under an old approval can be critical. Never gauge severity solely by log volume.

An audit event alone does not establish absolute human identity. Accounts can be compromised, sessions shared, or service credentials leaked. Investigation conclusions must distinguish what the system observed from inferences about the person behind it.

## 15. Design Exercise

A loan application system has these traits:

- Each application holds multiple files, with tenant and assigned staff.
- Approved documents may be used in disbursement steps.
- Upon content replacement, the system currently keeps the filename and `approved=true` flag.
- Deletion API returns success right after enqueueing a message.
- Audits currently log only `userId`, `fileName`, `action=UPDATE`, `success=true`.
- Downloads use signed URLs, and application logs treat issuing the URL as a successful download.

Redesign to satisfy:

1. Approvals bind to the exact content version and are never implicitly reused after file replacement.
2. All permission, record-link, and critical state changes have durable evidence aligned with proper commits.
3. Deletion requests, access revocation, and storage deletion outcomes are cleanly separated.
4. Requesters, delegates, and executing workers trace separately.
5. Retries and relay redeliveries create no extra effects and lose no attempt history.
6. Audit readers see only authorized scope and never receive download secrets.
7. Audit-write failures, lost commit responses, and storage timeouts have explicit handling states.

A sound proposal must define state machines, version identifiers, event envelopes, transactions/outbox, audit read permissions, and reconciliation points. Then use a failure matrix to prove the system never records claims exceeding what it actually knows.

A passing design must answer: **"Who was permitted to do what with which exact file version, which effects were confirmed, and how is that evidence protected?"** The answer must rest on trusted facts and confirmed state, never solely on a generic success log line.
