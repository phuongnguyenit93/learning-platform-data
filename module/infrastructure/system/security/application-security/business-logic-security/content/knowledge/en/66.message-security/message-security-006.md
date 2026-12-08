# Message dead letter handling — Handling failed messages without breaking business rules

## 1. Objectives and scope

In the **Message Security** chapter, dead letter handling covers receiving, classifying, protecting, investigating, and deciding how to dispose of messages that cannot continue along the normal processing path. A dead-letter queue, commonly written as **DLQ**, is a system-level quarantine mechanism; it does not by itself decide whether a message is business-valid or permitted to replay.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on protecting business rules against skipped approval steps, unauthorized operations, parameter tampering, and duplicate effects. Within message flows, the key boundaries are business invariants, state machines, object-level authorization, transactions, idempotency, and logic-attack testing.

After this lesson, you can:

- Distinguish transient failures, poison messages, authorization errors, expirations, and unknown effect outcomes.
- Design DLQ handling as a controlled recovery flow rather than an admin-privileged resend button.
- Replay while preserving business identifiers, provenance, and deduplication.
- Protect payloads, audits, and operational permissions per tenant or object.
- Test races, crashes, and abuse scenarios through DLQ handling tools.

## 2. Scenario: resending from DLQ creates a second refund

A consumer receives a refund command, calls a provider, and then updates the database. The provider executes the refund, but the response is lost. After several failures, the message lands in the DLQ.

An operator clicks "Replay." The tool mints a new message with a new ID, and the worker uses that ID as the idempotency key when calling the provider. The provider treats this as a separate refund.

```text
First attempt:
  business request = refund R
  message ID = M1
  provider key = M1
  provider executed, application timed out

Replay:
  business request = still refund R
  message ID = M2
  provider key = M2
  provider executes a second time
```

Every message may conform to the schema, every connection may be authenticated, and the person clicking replay may be authorized to access the ops dashboard. The bug lies in recovery creating a new business effect for an old request.

Another variant is a message that was once allowed, yet by now the actor has lost permissions, the schedule has been cancelled, or the approval has expired. Replaying via an all-privileged worker can resurrect an action that is no longer allowed.

Guiding principle throughout this lesson:

> Entering a DLQ grants no additional authority to a message. Replay must never expand the meaning, scope, or execution count of the original request.

## 3. A DLQ is a transport mechanism, not a business conclusion

### 3.1. Causes that can send a message to quarantine

Depending on the broker and application, a message may be quarantined due to consumer rejection, exceeded retry count, timeout, decoding failure, schema violation, or another transport policy. Do not assume all platforms share the same dead-letter semantics.

The fact "entered DLQ" only indicates the message did not continue along one specific processing path. It does not prove:

- The message was never processed.
- The external effect definitely failed.
- The payload was authenticated.
- Permissions or approvals are still valid.
- Everyone viewing the DLQ is allowed to read or replay every payload inside.

### 3.2. Concepts to separate

| Concept | Meaning | Must not be misunderstood as |
| --- | --- | --- |
| Retry | Re-attempting a processing step per policy | Automatically granting fresh authority to an old request |
| Dead letter | A message leaving the normal processing flow | Business proof that no effect occurred |
| Quarantine | Isolating to prevent uncontrolled execution or access | A default safe place for all admins to read data |
| Redrive or replay | Re-introducing a request into an allowed processing flow | Editing the payload and treating it as the original message |
| Reconciliation | Cross-checking to determine effect state | Blindly resending to see if it succeeds this time |
| Compensation | A compensating operation with its own permissions and rules | Deleting a message and assuming the effect was reversed |

## 4. Classifying before deciding to replay

### 4.1. Classification matrix

| Failure type | Example | Primary handling direction |
| --- | --- | --- |
| Transient, no effect yet | Database unreachable before operation acceptance step | Bounded retry after verifying preconditions |
| Invalid payload or schema | Missing required field, unsupported version | Quarantine, fix producer or adapter; never disable validation |
| Unverified provenance | Invalid signature, issuer unauthorized for that command type | Security quarantine; no automatic redrive |
| Wrong tenant, permission, or object | Command uses another tenant's grant | Reject per policy; never run under admin privileges to bypass |
| Expired or state changed | Schedule cancelled, approval expired, order no longer allows action | Re-evaluate under business contract; may require a new request |
| Duplicate request | Operation already committed or has an outcome | Return or link existing operation; cause no new effect |
| Unknown external effect | Timeout after request may have reached provider | Reconcile by operation and stable idempotency key |
| Consumer logic bug | Wrong consumer version or miscomputed invariant | Fix root cause and assess blast radius before redrive |

A generic error code like `PROCESSING_FAILED` is rarely enough to decide. You need to know whether the failure happened before or after business acceptance, before or after the external call, and what evidence was already committed.

### 4.2. Do not trust all metadata equally

Distinguish metadata supplied by the broker or a trusted ingestion component from headers that a producer or client can self-declare. Fields such as `retry_count`, `original_tenant`, `verified`, or `dead_letter_reason` are not trustworthy merely for being in headers.

Record information provenance explicitly:

```text
transport_observation = observed by broker or adapter
producer_claim       = declared by producer, must be verified
application_evidence = durably persisted operation, inbox, audit
```

When messages pass through bridges or get re-wrapped, track which metadata remains protected and which is only a copy. Copying a `verified = true` string does not replace source verification or querying trusted evidence.

### 4.3. Poison messages can cause operational incidents

A poison message is one that repeatedly makes consumers fail, such as an unparseable payload or a data combination triggering a logic error. Unlimited auto-replay creates loops, increases cost, and starves valid messages of resources.

Enforce bounds on size, structural depth, parse time, and allowed content types. Never load classes or execute code specified by the payload. For messages that cannot be processed safely, ingestion can store only bounded data or a reference in a protected area alongside minimal metadata per policy.

Never share the same retry budget across all error categories. Authentication errors or tenant mismatches do not become valid simply by waiting another 30 seconds.

## 5. Business invariants of DLQ handling

### 5.1. Preserving request semantics

```text
original tenant never changes across replay
target object and action never widen across replay
amount and currency are not altered under the guise of retry
authority grounds are evaluated under the operation's exact contract
```

If amount, recipient, or target object must change, that is typically a new request with separate authorization and approval. Keep a link to the old case for investigation, without pretending the exact original request was replayed.

### 5.2. Never double decisions or effects

```text
One valid business_request_key -> at most one corresponding operation
One operation -> same idempotency key for the same external effect
One redrive request -> does not produce extra replays beyond the approved plan
```

These invariants must be enforced with appropriate data models and constraints, not merely operator runbooks. A new broker message ID must never confer authority to trigger a new effect.

### 5.3. Separating operational permissions

Actions to consider separating permissions for:

```text
DLQ_READ_METADATA
DLQ_READ_PAYLOAD
DLQ_CLASSIFY
DLQ_REQUEST_REDRIVE
DLQ_APPROVE_REDRIVE
DLQ_RECONCILE
DLQ_DISCARD
```

Dashboard viewing rights do not inherently include downloading payloads or replaying. Redrive permission also does not replace the original request's business authority. High-impact actions may require independent requester and approver under policy.

Every permission must be scoped appropriately by tenant, message type, or object. Never let a shared DLQ page become a way to read data across all customers.

## 6. Case model and source evidence

### 6.1. A case is not just a message copy

```text
DeadLetterCase
  id
  tenant_ref
  source_system
  source_destination
  capture_key
  original_message_id
  raw_payload_ref
  raw_payload_digest
  content_type
  schema_version_claim
  observed_failure_code
  failure_stage
  provenance_status
  business_request_key_ref
  operation_ref
  state
  replay_count
  replay_budget
  version
  captured_at
  retention_until
```

`tenant_ref`, `schema_version_claim`, or `operation_ref` taken from an unverified payload must be marked as untrusted data. Never use them to grant access or route execution before checking against authoritative sources.

`capture_key` prevents duplicate capture during ingestion. Adapters must build it from stable identifiers with defined reliability guarantees. Never assume delivery tags, receipt handles, or all message IDs remain stable across deliveries. If infrastructure lacks a suitable identifier, design an ingestion protocol or deduplication strategy accordingly.

If the same source identifier appears with different content, record a conflict instead of overwriting the old payload. Digests help detect content changes; they do not prove the producer was authorized to send that content.

### 6.2. Durable capture before acknowledging deletion from source

Conceptual flow:

```text
Receive delivery from DLQ
  -> enforce bounds and handle content safely
  -> persist payload or payload reference durably per policy
  -> write case, source trail, and ingestion evidence
  -> commit
  -> acknowledge delivery captured
```

If the process crashes after commit before acknowledgment, the delivery may arrive again; ingestion must handle duplicates safely. If you acknowledge before durable persistence, the message may be lost without an investigation case.

When payloads live in object storage while cases live in a database, they do not inherently share a transaction. Use proper staging, reference verification, and orphan-object cleanup. Never commit a case claiming the payload is stored when object upload has not succeeded per contract.

For payloads exceeding limits or disallowed from storage, define explicit rejection policies and minimum evidence. Never requeue dangerous content indefinitely simply because the full body cannot be stored.

## 7. State machine for case handling

```mermaid
stateDiagram-v2
    [*] --> CAPTURED
    CAPTURED --> CLASSIFIED: Classify and inspect evidence
    CLASSIFIED --> QUARANTINED: Source or content has security issues
    CLASSIFIED --> WAITING_REPAIR: Producer or consumer fix needed
    WAITING_REPAIR --> CLASSIFIED: Re-evaluate after fix
    CLASSIFIED --> READY_FOR_REDRIVE: Eligible for replay
    CLASSIFIED --> RECONCILING: Effect outcome unknown
    READY_FOR_REDRIVE --> REPLAY_REQUESTED: Command approved and durably persisted
    REPLAY_REQUESTED --> REPLAY_DISPATCHED: Confirmed entered processing flow
    REPLAY_DISPATCHED --> RESOLVED: Verify business outcome
    REPLAY_DISPATCHED --> CLASSIFIED: Failed again, still within handling policy
    RECONCILING --> RESOLVED: Conclusion established from evidence
    RECONCILING --> CLASSIFIED: Next step decision needed
    QUARANTINED --> CLOSED: Authoritative closure decision
    CLASSIFIED --> CLOSED: Do not execute per policy
    RESOLVED --> [*]
    CLOSED --> [*]
```

This is a minimal model. The system must define how stuck cases are detected, conditions for returning to evaluation, and state-transition permissions. Returning to `CLASSIFIED` must never reset the replay budget or erase failure history.

`REPLAY_DISPATCHED` only means the request entered the processing path per the corresponding confirmation mechanism. Do not immediately transition to `RESOLVED` if the consumer has not accepted the operation or the external outcome remains unknown.

`CLOSED` can represent deciding not to execute, retaining, or deleting per policy. It does not prove an effect was undone. If a final decision must change, use an authorized workflow and preserve history rather than directly editing state.

## 8. Preconditions before redrive

### 8.1. Verify provenance and integrity

Verify that the producer or issuer is allowed to emit that message type, the destination lies on an authorized path, and the tenant or target object matches authoritative sources. If signatures or content protection exist, verify per system protocol.

Do not edit a signed payload and re-sign it with an admin key to turn an invalid request into a valid one. If schema transformation is required, the adapter must follow an explicit transformation contract, preserve provenance, and never expand business semantics. Store pre- and post-transformation references or digests alongside adapter version when traceability is needed.

A redrive tool must also never let operators pick arbitrary target topics, queues, tenants, or endpoints. Processing destinations are chosen by the server based on message type and approved workflows.

### 8.2. Query current business state

```text
Does an already-accepted operation exist?
Is the operation completed, in progress, or unknown?
Does an unaccepted request still have permissions, approvals, and validity?
Is the target object still in a state permitting the action?
Are monetary, limit, quota, and tenant invariants still satisfied?
```

Never look solely at the exception from the last processing attempt. An exception while writing a response or acknowledging a message can happen after the operation already committed.

### 8.3. Two distinct recovery modes

| Mode | Basis for execution | Conditions to uphold |
| --- | --- | --- |
| Replaying an unaccepted command | Valid permission, approval, and state per contract at the new acceptance step | Request has not expired, tenant/content unchanged, no duplicate effect |
| Continuing an accepted operation | Durable operation with finalized data and decision | Only complete or reconcile that operation, subject to cancellation and current state policy |

For example, an expired original message must not skip time checks to create a new operation. If a valid previously accepted operation exists, the system can use an internal recovery command referencing that operation, under the recovery workflow's authority. That is a different basis from treating an expired message as still usable.

Similarly, a payload with an invalid signature must not be replayed as a valid command merely because the body contains `operation_id`. To recover a real operation, query trusted sources and use a separately authorized workflow; never use claims inside a bad payload as evidence.

### 8.4. Scope and rate limits

Batch redrives require limits on count, rate, attempt count, and tenant scope. Before a large batch, test conditions on a controlled small set and monitor results before expanding within approved bounds.

These limits protect resources and contain blast radius if the root cause was not actually fixed. They do not replace per-request authorization or invariant checks.

## 9. Java example: creating a controlled redrive request

The snippet below illustrates a Java application service. Repositories, policies, and domain classes are illustrative. The goal is to show transaction boundaries, not a copy-paste library API.

```java
@Transactional
public RedriveReceipt requestRedrive(
        Operator actor, RedriveCommand command) {

    // Scope comes from operational permissions and trusted metadata.
    // Cases with unverified tenant must follow a separate quarantine policy.
    DeadLetterCase incident = cases.lockWithinOperatorScope(
            actor, command.caseId());
    operatorPolicy.requireCanRequestRedrive(actor, incident);

    var previous = redriveCommands.find(
            actor.id(), command.idempotencyKey());
    if (previous.isPresent()) {
        previous.get().requireSamePayload(command);
        return previous.get().receipt();
    }

    incident.requireReadyForRedrive();
    incident.requireReplayBudgetAvailable();

    // Query only durable internal data; never call providers inside a transaction.
    var evidence = operationRegistry.loadVerifiedEvidence(incident);
    Instant decisionAt = databaseTime.wallClockNow();

    RedrivePlan plan = redrivePolicy.requireEligible(
            incident, evidence, actor, decisionAt);

    // Policy forbids blindly replaying an effect currently UNKNOWN.
    // Destination and recovery mode are decided by the server.
    ReplayRequest replay = replayRequests.create(
            incident,
            plan,
            incident.nextReplaySequence(),
            actor.id(),
            command.reason(),
            decisionAt);

    incident.markReplayRequested(replay.id());
    cases.save(incident);

    audit.appendRedriveRequested(incident, replay, actor, plan);
    outbox.appendReplayRequested(replay.id());

    RedriveReceipt receipt = RedriveReceipt.pending(replay.id());
    redriveCommands.recordResult(actor, command, receipt);
    return receipt;
}
```

Conditions accompanying the example:

- Operational permission is verified before returning an idempotent result. Knowing a key does not allow reading an out-of-scope case.
- There is a unique constraint on the defined key scope, including command type and tenant or appropriate isolation scope. The illustrative code omits those scope parameters from the repository signatures.
- Locking the case prevents two people from concurrently spending the same replay slot or altering the plan uncontrollably. Every state transition path needs corresponding concurrency control.
- `markReplayRequested` records the granted slot, increments the sequence, and consumes replay budget per policy. A dispatcher retrying the same replay request must not count as a new redrive command.
- If an independent approval step exists, the plan must reference a valid approval for the exact case, scope, and version. Never accept just `approved = true` from the client.
- Case, replay request, audit, outbox, and command result are written in the same transaction. Unique conflicts or audit failures must roll back all command changes.
- `PENDING` means the replay request was recorded after commit; it does not yet mean the broker accepted it or the business flow succeeded.
- Preconditions at planning time do not replace final checks at the consumer. Permissions, schedules, or object state may change before the message is processed.
- Rejection audits need an appropriate persistence path if the transaction rolls back. Never record a successful redrive before the transaction actually commits.

### 9.1. Keep identifiers separate

```text
original_message_id  = original message identifier if source defines one properly
business_request_key = stable business intent identifier
operation_id         = accepted operation identifier
replay_request_id    = identifier of one replay decision
transport_message_id = new delivery or transport message identifier
```

A redrive may need a new transport message yet keep the same `business_request_key` and `operation_id`. Never copy one key with a different meaning and assume they are equivalent.

When replaying an integrity-protected message verbatim, preserve the protected content per protocol. New operational metadata can sit in a separate controlled envelope with clear provenance and permissions. The new envelope must never be used to mask invalid original content.

### 9.2. No bypass flags to rescue a flow

Options like the following create dangerous privilege escalation paths:

```json
{
  "force": true,
  "skipAuthorization": true,
  "ignoreApprovalExpiry": true,
  "runAsAdmin": true
}
```

If the system has an emergency exception process, it needs its own scope, approval, expiration, and audit. Never attach those privileges implicitly to a generic replay button.

## 10. Consumers must still protect business logic

### 10.1. Redrive is not a privileged consumer lane

The consumer must know the recovery flow type and valid authority basis, yet must never trust any message carrying `from_dlq = true` as already validated.

An unaccepted command flow can follow this model:

```text
Verify transport, envelope, provenance, and content limits
  -> determine tenant and request semantics from valid source
  -> begin transaction
  -> check inbox and fingerprint of known message
  -> look up operation by business request key
  -> if already present: verify matching intent and link existing operation
  -> if absent: check permissions, state, approval, and invariants
  -> write operation, business data, inbox, audit, and outbox
  -> commit
  -> acknowledge message
```

Inbox state in this model indicates the command was accepted or handled per contract at the consumer, not inherently that external effects completed.

Inbox deduplication by message identifier is one defense layer. Unique constraints by business request and operation idempotency keys remain necessary because the same intent can arrive under multiple message IDs.

### 10.2. The commit–ack gap

A consumer can commit and crash before acknowledging the broker. When the message is redelivered, the inbox and operation must resolve the old outcome instead of creating a new effect.

Never acknowledge before committing to avoid losing work. Nor advertise that a database transaction automatically spans the broker or provider. Designs must assume deliveries or responses can repeat, lag, or drop and include corresponding recovery mechanisms.

### 10.3. Unknown external effect outcomes

If an operation already called the provider and the outcome is unknown:

1. Preserve the operation linkage and deduplication key already used.
2. Query status or await evidence per provider protocol.
3. Verify callbacks, binding to the right tenant and operation data.
4. Update outcome and audit within an internal transaction.
5. Re-send only when provider policy and current evidence permit, keeping the appropriate business identifier.

Never treat deleting a message from the DLQ as resolving the operation. Cases must reflect the true conclusion: completed, rejected, closed per policy, or awaiting reconciliation.

## 11. Fixing bugs without secretly altering message meaning

### 11.1. Fixing the consumer or adapter

If the consumer failed on a valid schema version, fix the consumer and re-evaluate affected cases. Redrive decisions must be bound to the fixed version and defined case scope.

If a schema conversion adapter is needed, document which fields are transformed, which must remain unchanged, and which cases must be rejected. A missing value must never default to all tenants, maximum amount, or admin privileges just to push the message through.

Preserve evidence of original content and conversion output per retention policy. Never overwrite the raw payload and destroy the ability to prove what the original message contained.

### 11.2. Changing the business request

If a user genuinely wants to change an amount from 100,000 to 150,000 VND, that is no longer an equivalent retry. The proper flow is usually creating a new request with a new key, authorization, and approval after confirming whether the old request took effect.

Merely changing the key to avoid a conflict without checking prior effects defeats deduplication. The new request should link to the old case or operation where needed so investigators understand why it was created.

### 11.3. Permission changes while messages sit in the DLQ

For unaccepted commands, current permissions, schedule state, and approval expiration must be checked per the action's contract. Never treat the role at submission time as permanent permission.

For accepted operations, continuation relies on the operation record and its cancellation policy. Redrive permission alone does not let an operator pick whichever model conveniently skips checks.

Example:

```text
Unaccepted refund command + expired approval
  -> do not create a new operation merely by replaying.

Accepted refund operation + lost provider response
  -> reconcile or complete that exact operation per policy.
```

## 12. Protecting the DLQ and operational tools

### 12.1. Failed payloads can still contain sensitive data

A DLQ can hold customer information, orders, financial data, authentication headers, or untrusted input. A rejected message does not thereby become public data.

Controls needed:

- Permissions to read queues, metadata, raw payloads, and exports from DLQ tools.
- Permissions to publish into the DLQ or recovery paths to prevent source spoofing.
- Encryption and key management per system storage requirements.
- Access scoped by tenant or permitted operational boundary.
- Retention limits, controlled deletion, and sensitive data in backups.

Storage encryption does not replace authorization checks when a dashboard opens payloads for a user. Time-limited download URLs are also access capabilities that must be controlled; never issue URLs to someone only authorized to view case counts.

### 12.2. Inspectors must treat content as untrusted data

Render JSON, XML, or text using proper context-appropriate encoding; never render payload-supplied HTML as trusted UI. Bound preview and download sizes.

Never auto-open URLs, fetch attachments, or call endpoints specified by the payload during triage. A message could be crafted to trick investigation tools into probing internal networks or leaking operational environment credentials.

Never concatenate raw message names, errors, or multi-line content into audits and treat them as system-generated events. Clearly distinguish producer-declared data from classifier conclusions.

### 12.3. Avoiding secret leaks via error paths

Exceptions, stack traces, and dashboard screenshots can expose information beyond raw payloads. Use safe error codes in general UIs and restrict access to detailed diagnostics.

Never put bearer tokens, signing secrets, or full payloads into redrive audits. Store references, digests, and facts needed to explain the decision. If a producer is found sending secrets in the wrong place, handle the exposure scope and fix the producer; masking the UI alone does not remove copies sitting in queues, archives, or logs.

## 13. Operational procedure for a DLQ handling run

1. **Define source and scope.** Lock down permitted tenant or tenant group, message types, time window, and affected error paths.
2. **Preserve evidence.** Record durable cases or references before deleting or draining deliveries from the source.
3. **Classify using real data.** Check inbox, operations, audit, consumer version, and target system state; never read only the last exception line.
4. **Contain root causes.** Fix producer, consumer, permission config, or infrastructure fault before launching a large replay.
5. **Choose a plan.** Distinguish command redrive, operation continuation, reconciliation, quarantine, or non-execution closure.
6. **Verify permissions and approvals.** Grounds must match the exact case, version, scope, and mode; never rely solely on dashboard access.
7. **Execute within bounds.** Enforce replay budgets, rate limits, and stop triggers when errors recur or invariant violations are detected.
8. **Track business outcomes.** Separate replayed requests from operations actually completed, rejected, or still unknown.
9. **Close cases with evidence.** Record conclusions, operation links, or non-execution decisions and apply appropriate retention.

For batches, lock the case list or selection criteria and re-verify against policy. Never let an "all current cases" filter accidentally sweep in new tenants or unreviewed new messages while the batch runs.

When an item in a batch ceases to qualify, the system must reject that item or halt the batch per contract. Never silently flip into a check-skipping mode to keep success rates high.

### 13.1. Stop conditions for a redrive run

Example signals to stop or throttle per policy:

- Rate of the same error spikes again right after replay.
- Content conflicts appear under the same business key.
- Signs of duplicate effects or limit violations appear.
- Authorization service or operation store becomes unreachable.
- Audit store, outbox, or DLQ nears capacity limits.
- Count of operations in unknown-outcome state rises rapidly.

Do not wait for the queue to drain before evaluating whether recovery is working properly.

## 14. Auditing, observability, and retention

### 14.1. Auditing recovery decisions

A redrive decision must link:

- Case, ingestion source, and original message identifier at its established trust level.
- Tenant or isolation scope; verified producer or issuer.
- Payload digest or reference, schema version, and adapter if any.
- Error code, failure stage, and business state evidence used for classification.
- Requester, approver, authority basis, and reason.
- Recovery mode, replay request, sequence, budget, and server-selected route.
- Business request, operation, safely referenced deduplication key, and reconciliation result.
- Before and after states, decision timestamp, and final outcome within known scope.

Distinguish request-recorded events, dispatched events, consumer-accepted events, and confirmed-effect events. A level-ambiguous `REPLAY_SUCCEEDED` entry misleads investigations.

Key source audits should tie into state-transition transactions and outboxes. If a redrive plan rolls back, leave no false evidence claiming it was granted. If rejections must be stored, use a write path that survives business rollbacks.

### 14.2. Metrics to monitor

| Metric | Question to answer |
| --- | --- |
| Count and age of unclassified cases | Is investigation work piling up? |
| Creation rate by source, type, and error group | Is there a deployment bug or producer abuse? |
| Cases quarantined for invalid source or tenant | Are there signs of spoofing or misrouting? |
| Replay requests, dispatched count, and resolved count | Which step is the flow stuck at? |
| Repeat failure rate after redrive | Was the root cause genuinely fixed? |
| Operations with unknown outcome and their age | Is there risk of unreconciled external effects? |
| Replays blocked by permission, expiration, or state | Are old requests trying to execute? |
| Idempotency conflicts or same-ID-different-content counts | Is there a producer bug, payload tampering, or broken deduplication? |
| Outbox age and quarantine storage utilization | Is there risk of losing durable persistence? |

A shrinking DLQ depth is not inherently good: messages might have been deleted unprocessed, shifted to another queue, or produced more erroneous effects. Correlate case counts, operations, and confirmed outcomes.

Never use every message ID or case ID as an unbounded-cardinality metric label. Use controlled logs, traces, or case queries for detailed investigations.

### 14.3. Retention must fit the recovery lifecycle

Retention periods for raw payloads, audits, inbox, operations, and deduplication keys may differ. If a payload was purged per policy, indicate that the case no longer has enough content to replay; never reconstruct missing fields with default values.

A provider may only retain idempotency keys for a bounded window. Resending the same key past that window does not automatically guarantee no new effect occurs. For very old cases, check the provider contract and reconcile with proper evidence before deciding.

Never delete operations or deduplication records merely because a message left the DLQ. Retention decisions must account for retries, reconciliation, late callbacks, and business investigations.

## 15. Attack and failure test matrix

| Scenario | Reproduction | Outcome to prove |
| --- | --- | --- |
| Read another tenant's payload | Actor with T1 metadata rights accesses T2 case | No body, download file, or sensitive details leaked |
| Spoofed tenant in body | Payload self-declares a higher-privileged tenant | Scope not granted from unverified values |
| Invalid signature or source | Alter content or issuer | Quarantined; a replay button cannot turn it into a valid command |
| Altered destination | Client requests replay to a privileged queue | Server rejects or enforces managed route |
| Broken schema | Missing scope-affecting field | Does not default to all objects or bypass validation |
| Expired approval | Unaccepted command sits in DLQ for a long time | Does not create new operation violating contract |
| Cancelled schedule | Replay old message from schedule | Acceptance gate blocks new decision |
| Revoked permission | Original actor loses rights before redrive | Handled per authorization model; does not fall back to full admin rights |
| Completed operation | Replay the same request again | Links or returns old outcome; causes no new effect |
| Provider timeout after effect | Provider executes then response drops | Routes to reconciliation; never invents arbitrary new provider key |
| Two operators concurrently redrive | Same case and version | Locking or version control prevents duplicate plans outside policy |
| Same key, different content | Change case, mode, or critical parameters | Conflict; does not reuse another command's outcome |
| Crash after capture commit | Stop before acknowledging DLQ delivery | Redelivery recognized; no evidence lost |
| Crash before capture commit | Case not saved yet though body received | Not acknowledged as durably captured |
| Crash after saving replay | Stop after commit, before publish | Outbox continues dispatching same replay request; no new slot issued |
| Consumer commits then loses ack | Redeliver already-accepted command | Inbox and business key prevent duplicate operation |
| Same message ID, different body | Send different content under old identifier | Conflict detected; not overwritten or treated as valid replay |
| Repeated poison message | Parse error consistently recurs | Retries and redrives bounded; no infinite loop |
| Data altered after batch approval | Add cases or alter scope | Approved scope not widened; each item re-verified |
| Log-injection content | Body or name contains markup, newlines | Display and audit preserve structure; cannot spoof system events |
| Payload contains credentials | Send test token into error path | Not leaked through audits, shared logs, or under-privileged accounts |
| Replay past deduplication window | Simulate case older than provider key retention | Does not assume same key remains safe; proper reconciliation required |
| Delete case while still UNKNOWN | Attempt direct close or discard | Does not erase duty to track unknown-outcome operation |
| Authorization system unresponsive | Fault while consumer checks new command | Does not flip from unverified to allowed |

Tests must prove both effects that **must not happen**: no second operation created, no provider call with a new key for the same operation, and no scope expansion from missing payload fields.

Unit tests suit error classification, fingerprint generation, and sensitive-field checks. Integration tests must verify transactions, unique constraints, inbox, outbox, and state transitions. Fault-injection tests should inject crashes at commit, ack, and external-call boundaries.

For concurrent redrives, use barriers or latches to establish repeatable orderings. Never use long `sleep` calls hoping a race occurs.

## 16. Case analysis: resolving via reconciliation instead of resending

```text
10:00:00  Consumer accepts operation R and commits reservation
10:00:01  Calls provider with R's stable key
10:00:31  Timeout, outcome unknown
10:05:00  Message moves to DLQ flow per system policy
10:10:00  Operator inspects R, sees unknown outcome
10:11:00  Reconciliation confirms provider already created effect E for R
10:11:01  Updates R, monetary records, and audit in a transaction
```

The right conclusion is that operation R already executed and the case is resolved via reconciliation evidence. No new refund command needs to be sent. The presence of a replay button on a dashboard does not mean replay is the right action for every case.

If lookup shows no operation was ever accepted, the plan differs: verify the command is still valid, permissions and approvals are still satisfied, and the object still permits the action before deciding to replay. Two cases can show the exact same timeout error in the UI yet require completely different actions.

## 17. Hands-on exercise

Design a DLQ handling flow for a refund or service-entitlement consumer. Use a simulated broker and provider capable of duplicate delivery, dropped responses, and late results.

Requirements:

1. Create a durable case before acknowledging removal of the message from the quarantine source.
2. Separate producer-declared data, transport metadata, and verified business evidence.
3. Classify errors into retryable, needing fix, permission-rejected, needing quarantine, or needing reconciliation.
4. Scoped redrive with idempotency, replay budget, audit, and outbox; clients cannot pick arbitrary routes or privileged modes.
5. Keep business request and operation stable across new transport messages.
6. Consumers still enforce permissions and invariants at the proper acceptance point, with inbox and business deduplication constraints.
7. Dispatched replay state is never equated with business success; unknown-outcome cases remain tracked.
8. Protect payloads, inspection tools, retention periods, and diagnostic copies.

Self-evaluate using these questions:

- What evidence indicates whether a message in the DLQ caused no effect, caused an effect, or is in an unknown state?
- If the message ID changes on replay, what condition still prevents the same request from causing a second effect?
- If an approval expires or a schedule is cancelled, what in the redrive path ensures lost permissions are not resurrected?
- If an operator edits an amount, why must the system treat it as a change in business intent rather than an equivalent retry?
- If a publisher or consumer crashes after commit, what data enables recovery without losing evidence or duplicating operations?

A design that meets the goal must answer with concrete evidence sources, permissions, states, and transaction boundaries. Moving a message out of a DLQ is only an operational step; proper recovery preserves business rules intact.
