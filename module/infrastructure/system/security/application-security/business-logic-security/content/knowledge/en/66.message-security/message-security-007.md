# Message audit metadata

## 1. Audit metadata must help explain a business effect

In a message-driven system, a request may travel through an API, an outbox relay, a broker, and multiple consumers before causing a final effect. When an incident occurs, a single "message processed" line is not enough to tell who requested it, which source was trusted, whose tenant data changed, and whether the change actually committed.

**Message audit metadata** is the structured set of information recorded to explain a message's provenance, authorization context, processing lifecycle, and outcome. This metadata helps investigate situations such as:

- A refund request processed multiple times.
- A consumer acting on the wrong object or wrong tenant.
- A worker using broader technical privileges than the initiator held.
- A message bypassing an approval step.
- A success event appearing in logs despite a transaction rollback.
- A message being replayed without enough trail left to identify the prior effect.

In business logic security, audits must connect **initiator → message → authorization decision → operation → durable effect**. Having many fields in logs does not create this link if those fields come from untrusted sources or are recorded at the wrong time.

## 2. Distinguishing audits, transport metadata, and tracing

| Information type | Primary purpose | Limitations |
| --- | --- | --- |
| Transport metadata | Delivery, routing, and broker operations | Does not prove the sender's business authority |
| Trace/span | Observing path, latency, and technical faults | Segments can be missing or sampled; cannot replace audit evidence |
| Audit metadata | Explaining principal, authority, target object, and outcome | Needs durable persistence and its own access controls |
| Business data | Order state, ledger, approval, change history | Serves as reconciliation source of truth; should not be copied wholesale into logs |

Topic, queue, partition, or offset can help locate a message, but they are not an actor identity. Trace IDs help connect steps, but they do not prove an actor had permission to issue a refund.

An application may emit audit events through shared logging or messaging infrastructure. Even then, define durability, retry mechanics, read/write permissions, and reconciliation capability. Never assume stdout or a sampled span satisfies evidence-retention requirements.

### 2.1. Audits do not replace business controls

Fields like `approved: true` or `authorized: true` in metadata do not automatically let a consumer skip checks. You need to know what produced the decision, which action and object it is bound to, and whether it remains valid.

Audits record decisions and supporting evidence. Object-level authorization, state machines, transactions, and idempotency must still be enforced where effects are created.

## 3. Starting from investigative questions

Before choosing fields, identify the questions the system must answer:

1. Who actually initiated the action, and are they acting on behalf of someone else?
2. Which business domain emitted the message, and how was that source verified?
3. What does the message request or assert?
4. Which tenant and resource were verified?
5. Which policy, approval, or operation grounded the allow decision?
6. Is this a fresh execution, a delivery duplicate, or a retry of the same operation?
7. Which effects committed, and which have unknown outcomes?
8. When an error or revocation occurred, which attempt stopped and which continued?

For example, to investigate "a customer wallet was credited twice," a message ID alone is insufficient. You must trace back to the approved refund request, operation ID, ledger entries, attempts, and deduplication records.

### 3.1. Audit trail invariants

| Invariant | Consequence |
| --- | --- |
| Verified identity never comes from self-declared fields | Separate claimed identity from verified identity |
| An effect traces back to its source and operation | Preserve stable identifiers across relays and retries |
| Never assert success before the matching outcome exists | Distinguish received, authorized, committed, and externally confirmed |
| Internal effects carry accompanying durable evidence | Commit audit/outbox in the same transaction when appropriate |
| Duplicates do not inflate reported effect counts | Separate attempts, delivery events, and business effects |
| Audits do not leak sensitive data | Store only needed details, minimize content, and control access |
| Untrusted data cannot corrupt audit access boundaries | Never use a self-declared tenant to grant read access or assign blame |

## 4. Identifier groups: do not use one ID for every purpose

| Identifier | Meaning | Example |
| --- | --- | --- |
| `audit_event_id` | One immutable audit record | `audit-901` |
| `source_message_id` | Original business message within the issuer's namespace | `command-882` |
| `transport_message_id` | ID supplied by the transport layer if any | `broker-msg-42` |
| `delivery_id` | One consumer receipt of a delivery per internal contract | `delivery-31` |
| `attempt_id` | One processing attempt | `attempt-3` |
| `business_operation_id` | Durable business intent | `refund-request-781` |
| `effect_id` | Recorded effect | `ledger-entry-620` |
| `correlation_id` | Group of related work | `support-case-91` |
| `causation_ref` | Reference to the event/command directly causing this step | Parent message's issuer and ID |
| `trace_id`, `span_id` | Technical observability links | ID per the active tracing system |

ID names and formats vary by system. What matters is that each field has a consistent meaning and explicit namespace.

### 4.1. What do retries preserve vs. change?

When the same message is redelivered:

- Keep the source message ID and operation ID.
- Mint a new delivery/attempt ID as defined by the model.
- Each new audit event gets its own audit event ID.
- If a relay resends the exact same audit event, preserve the audit event ID so the receiving store deduplicates it.
- Do not mint a new effect ID if the handling pass only reads an existing result.

One audit event delivered three times differs from three audit events about three attempts. Both also differ from three business effects.

### 4.2. Causation needs explicit kind and namespace

An illustrative chain:

~~~text
API request
  -> approved refund request
  -> command requesting wallet credit
  -> authorization decision audit
  -> committed ledger entry
  -> outcome notification event
~~~

If a generic `parent_id` field fails to indicate whether it refers to a message, audit event, or operation, reconstructing the chain easily becomes ambiguous. Use typed, issuer-scoped references or an agreed namespace convention.

A correlation ID only shows that pieces of work are related. It is insufficient to prove which event directly caused which effect, and must never serve as authorization evidence.

## 5. Identity and scope: record both values and trust basis

### 5.1. Identities to keep separate

| Conceptual field | Content |
| --- | --- |
| Initiating actor | Person or component initiating the operation |
| Effective subject | End user the actor is acting on behalf of, if any |
| Business issuer | Authoritative domain emitting the message per contract |
| Transport publisher | Component connecting and publishing, possibly a relay |
| Execution principal | Worker/consumer executing the effect |
| Approver | Person or mechanism granting approval when business rules require |

Do not record the actor as `system` and erase the initiator simply because the effect ran in a worker. Nor fill in the end user as the execution principal when the worker is the party actually accessing the database.

For scheduled tasks, distinguish who configured the task from what actually triggered the operation. Someone who set up a schedule last month is not necessarily actively executing each run today. Keep `schedule_id`, `configured_by`, and the automated trigger identity to represent the relationship accurately.

### 5.2. Self-declared, attested, and directly authenticated identities

A message containing `actor_id: user-42` does not prove `user-42` performed the action.

Audits should capture the provenance of the assertion, for example:

- Actor authenticated directly at the ingress API.
- Actor attested by a trusted producer under a context-propagation contract.
- Actor appears only in unverified self-declared data.
- Actor unknown, or event has no human actor.

A consumer verifying a producer does not mean the consumer directly re-authenticated the original user. Preserve the evidence and responsibility of whichever party made that assertion.

A model might separate:

~~~text
claimed_issuer
verified_issuer
claimed_actor_ref
initiating_actor_ref
identity_assertion_source
identity_assurance
~~~

Not every event needs every field. When evidence is absent, record an appropriate status such as `UNVERIFIED` or `UNKNOWN` rather than fabricating identities to fill blanks.

### 5.3. Tenant must be verified before assigning responsibility and read access

A tenant declared by the payload must be verified against the source, operation, and resource. An attacker may try writing a victim's `tenant_id` to confuse investigations or inject records into an audit space readable by others.

For messages blocked before tenant verification, store the claimed tenant in a system-managed security-event area. Never automatically place that record into the claimed tenant's history as a verified action.

Audit read permissions must also rely on the properly verified tenant and access policy, never merely on a field value sent by an arbitrary producer.

## 6. Time and ordering must be interpreted accurately

| Illustrative field | Meaning | Limitations |
| --- | --- | --- |
| `source_occurred_at` | Time the source claims the event occurred | Depends on the source's clock and assertion |
| `received_at` | Time the consumer received the message | Not when the original business event occurred |
| `decision_at` | Time policy was evaluated | Does not prove the effect committed |
| `recorded_at` | Time the record was written at the audit source per contract | If generated inside a transaction, may precede commit |
| `ingested_at` | Time the central audit store received the event | Can lag due to relays or outages |
| `committed_at` if any | Commit timestamp from a sufficiently trusted mechanism | Never assign from application clock before commit |

Use a consistent timezone representation, typically UTC, with enough precision for investigative needs. Always know which clock produced each timestamp.

Never use timestamps as sole proof of absolute ordering across multiple services. Supplement with causation, object versions, or sequences within a defined scope.

Offsets can establish ordering within the stream scope guaranteed by the broker. Never infer global ordering or commit ordering across different databases from two offsets in different scopes.

Timestamp differences also do not automatically prove an attack: consider clock drift, backlogs, retries, and audit store lag. Conversely, a valid signature over a timestamp does not prove the source's clock was accurate.

## 7. Recording authorization decisions and outcomes as unambiguous events

### 7.1. An allow decision is not a successful effect

| Illustrative event | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| `message.received` | Consumer observed a delivery | Source is valid or operation is allowed |
| `message.validated` | Passed source/schema checks per contract | Business effect committed |
| `message.authorized` | An allow decision was made | Transaction will definitely succeed |
| `business.effect.committed` | Internal effect committed per recording mechanism | External system finished its own step |
| `message.duplicate_detected` | This receipt caused no new effect | Original message succeeded, unless backed by an outcome reference |
| `message.quarantined` | Quarantined per policy | Business action was executed |
| `external.effect.unknown` | External outcome is uncertain | External side did not execute |
| `external.effect.confirmed` | Confirmed per external contract | All subsequent downstream steps completed |

For duplicates, record explicitly which outcome was found or whether only an in-progress attempt was observed. Never lump "contending in flight" and "already completed" into the same success outcome.

### 7.2. Decision grounds must be traceable

You can record:

~~~text
action
resource_type and resource_id
policy_decision_id
policy_version
approval_ref if any
authority_mode
reason_code
resource_version_before / resource_version_after when needed
business_operation_id
~~~

`authority_mode` can distinguish checking current permissions from executing a durably accepted operation. It is not a flag allowing permission bypass; its semantics must be defined by business policy.

Structured reason codes such as `TENANT_MISMATCH`, `APPROVAL_MISSING`, or `REFUND_LIMIT_EXCEEDED` support querying far better than free-form error strings. Store only detail appropriate for the audit reader's permissions.

Policy version helps trace historical grounds, yet cannot by itself reconstruct the entire decision if membership, ownership, or related inputs later changed. For workflows needing deep explainability, store minimal decision references or evidence appropriately without duplicating entire sensitive datasets.

## 8. Example audit event for a refund credit

Suppose the refund service already accepted a refund request via an approval workflow. The wallet consumer receives the command and credits the internal wallet. The original actor is a support agent acting on behalf of a customer.

An illustrative audit event:

~~~json
{
  "audit_schema_version": 1,
  "audit_event_id": "audit-901",
  "event_type": "refund.wallet_credit.committed",
  "phase": "BUSINESS_EFFECT",
  "outcome": "COMMITTED",
  "source_service": "wallet-consumer",
  "source_occurred_at": "2026-11-22T03:10:10Z",
  "received_at": "2026-11-22T03:10:15.100Z",
  "recorded_at": "2026-11-22T03:10:15.125Z",
  "tenant_id": "tenant-a",
  "provenance": {
    "verified_issuer": "refund-service",
    "verification_method": "MESSAGE_SIGNATURE",
    "verification_key_id": "refund-sign-3",
    "source_message_id": "command-882",
    "transport_path": "refund-wallet-commands",
    "trust_policy_version": "message-trust-8"
  },
  "initiator": {
    "actor_id": "support-42",
    "effective_subject_id": "customer-91",
    "assertion_source": "refund-service",
    "assurance": "ATTESTED_BY_TRUSTED_PRODUCER"
  },
  "executor": {
    "principal_id": "wallet-worker",
    "delivery_id": "delivery-31",
    "attempt_id": "attempt-3"
  },
  "authorization": {
    "action": "REFUND_CREDIT_WALLET",
    "decision_id": "decision-72",
    "policy_version": "refund-policy-12",
    "approval_ref": "approval-55",
    "authority_mode": "ACCEPTED_OPERATION"
  },
  "business": {
    "operation_id": "refund-request-781",
    "resource_type": "wallet",
    "resource_id": "wallet-11",
    "effect_id": "ledger-entry-620",
    "amount_minor": 100000,
    "currency": "VND",
    "changed_fields": ["wallet_balance"],
    "idempotency_result": "APPLIED_NEW"
  },
  "links": {
    "correlation_id": "support-case-91",
    "causation_ref": {
      "kind": "MESSAGE",
      "issuer": "refund-service",
      "id": "command-882"
    },
    "trace_id": "trace-501"
  }
}
~~~

IDs and policy codes are examples only. There is no requirement for every system to use the nested structure above.

### 8.1. Points to interpret accurately in the example

- `source_service` is the emitter of the audit event; `verified_issuer` is the source of the business message. Both values serve distinct roles.
- `MESSAGE_SIGNATURE` is recorded only after the verifier genuinely succeeds and maps the key to the properly scoped issuer.
- An actor attested by the producer per contract is not presented as a principal directly authenticated by the consumer.
- `ACCEPTED_OPERATION` is valid only if business rules truly permit continuing an accepted operation. It does not replace tenant, recipient, amount, and state checks.
- `effect_id` points to a durable ledger entry. A retry reading the existing result does not mint a new ledger entry.
- Amounts should be stored only when needed for audit purposes and permitted by access controls; do not blindly copy every business value into every event.
- `recorded_at` may be generated when inserting the row inside the transaction. The example does not treat it as an exact commit timestamp.

Events marked `COMMITTED` are written in the same transaction as the effect and are only emitted/read through committed data paths. If the transaction rolls back, this event does not exist as committed success evidence.

### 8.2. Do not copy producer-sent metadata verbatim

A consumer may use some producer-supplied information, provided it preserves origin and trust level. Consumer-observed values such as `received_at`, execution principal, attempt ID, and transaction outcome must be established by the consumer or trusted infrastructure.

If a payload pre-populates `outcome: COMMITTED`, the consumer must never use it to assert that its own effect succeeded.

Likewise, the sender must not dictate `verification_method`, `verified_issuer`, the consumer's policy decision, or audit read permissions via message fields.

## 9. Building metadata through a trusted context

### 9.1. Separating self-declared data from verified data

A handling flow may look like:

~~~mermaid
flowchart LR
    R[Raw message and transport context] --> V[Limit, verify source, validate schema]
    V --> C[Context with verified trust basis]
    C --> P[Authorization decision and business checks]
    P --> T[Effect-creating transaction]
    T --> A[Committed audit outbox]
    A --> S[Controlled audit store]
~~~

The trusted-basis context should hold clearly classified values: verified source, who attested the actor, verified tenant, message identifiers, and consumer observations.

Never create a map named `trustedMetadata` by copying all headers. A variable name does not make input trustworthy.

### 9.2. Pseudocode for constructing metadata

~~~java
RawMessage raw = delivery.readWithinLimits();

VerifiedEnvelope verified = sourceVerifier.verify(raw, transportContext);
VerifiedSource source = verified.source();
RefundCommand command = schemas.parseVerifiedRefund(verified);

VerifiedMessageContext messageContext = contextFactory.bind(
        source,
        command,
        delivery.observedReceivedAt(),
        consumerIdentity,
        newDeliveryId(),
        newAttemptId());

AuthorizationDecision decision = policy.requireExecutable(
        messageContext, command);

AuditContext auditContext = AuditContext.fromVerifiedInputs(
        messageContext,
        decision,
        command.businessOperationReference());

// effect and outcome are populated from actual execution results.
// Never take them directly from producer headers/payload.
~~~

This is pseudocode illustrating data boundaries, not a library API. Authorization and state checks may need to sit inside the transaction or be re-checked right before creating the effect to preserve consistency.

Constructors or factories accepting typed, classified inputs reduce the chance of mixing self-declared fields with verified fields. Still, type names do not replace implementing a proper verifier.

### 9.3. Traces and baggage carry only permitted information

Never forward arbitrary caller fields into audits or cross-service baggage. Allow only meaningful fields, bound their lengths, and define clearly which party may set them.

A client-supplied trace ID may be retained as observability context per policy, yet must never be used to look up an actor and grant permissions. Never put credentials, payment details, or private data into traces/baggage merely for debugging ease.

Central audit stores must also verify the audit writer's identity. If any application can emit an event claiming to be the wallet consumer, the centralized trail can be spoofed even when the real consumer behaves properly.

## 10. Tying metadata to transactions and durable outcomes

### 10.1. The gap when writing audits separately after commit

~~~text
1. Consumer credits wallet.
2. Transaction commits.
3. Consumer sends audit to log service.
4. Process crashes before audit is durably stored.
~~~

The wallet changed yet evidence is missing. Conversely, if a "success" audit is sent before commit, the transaction can roll back and leave a false conclusion.

For internal effects within the same database, write the ledger entry, deduplication result, and audit/outbox in the same transaction:

~~~text
BEGIN
  Claim message/operation per deduplication mechanism.
  Verify tenant, authorization, approval, and invariants.
  If effect already exists:
    Record duplicate event referencing old effect if policy requires.
  If effect does not exist:
    Create ledger entry and update business data.
    Record execution outcome.
    Write audit/outbox for this effect.
COMMIT
After commit, handle ACK per broker protocol.
~~~

If writing mandatory evidence fails, do not let sensitive changes commit. Temporary unavailability of the central audit store does not necessarily block business work if a durable outbox keeps functioning within defined bounds.

Monitor outbox capacity, backlog, and retention limits. Never let a full outbox silently drop audits just to keep effects running when evidence is mandatory.

### 10.2. Relays can redeliver the same audit event

If the audit store saved an event but the acknowledgment was lost, the relay may resend it. The receiving store must deduplicate by namespace and audit event ID.

Do not use the source message ID to deduplicate all audit events: a single message may have a receipt event, an authorization decision, multiple attempts, and one business outcome. Collapsing them by message ID erases legitimate history.

If the same audit event ID appears with different content, block or alert on the conflict. Never silently overwrite with the later arrival.

### 10.3. Duplicate audits must reference the existing effect

Suppose a command already created `ledger-entry-620`, and is then redelivered. The new event may look like:

~~~json
{
  "audit_event_id": "audit-902",
  "event_type": "message.duplicate_detected",
  "phase": "CONSUMPTION",
  "outcome": "ALREADY_APPLIED",
  "source_message_id": "command-882",
  "business_operation_id": "refund-request-781",
  "attempt_id": "attempt-4",
  "effect_id": "ledger-entry-620"
}
~~~

This is a metadata excerpt, not a full schema. It indicates the new attempt references an existing effect, without claiming a new credit occurred.

If only an in-progress operation is observed, record an outcome such as `IN_PROGRESS` per contract rather than recording `ALREADY_APPLIED` without completion evidence.

### 10.4. Rejections and rollbacks need a separate write path

An `APPROVAL_MISSING` event inserted in the same transaction that then rolls back will disappear too. To persist rejections, use an independent write after the transaction ends or a security channel with appropriate durability.

Failure to write an audit must never turn a forbidden request into an allowed one. Report the recording gap rather than pretending every attempt was fully recorded.

A process can crash before writing an error result. For workflows needing proof that a request was received at all, write a durable ingestion event before processing and reconcile cases lacking a final outcome.

An ingestion record without a final outcome only proves the trail is incomplete or the operation has not finished according to available data. It is insufficient by itself to conclude rollback, failure, or no effect.

### 10.5. ACKs are not atomic with ordinary database transactions

After commit, a consumer can crash before ACK and receive the message again. The audit for the effect must still exist; the new attempt must link to the old outcome.

An `ack.attempted` entry only records that sending an ACK was attempted. If the protocol/infrastructure does not provide substantiated confirmation, never turn it into a certainty that the broker recorded the ACK.

Delivery status and business outcome are two separate layers. The fact that a message is still being redelivered does not prove the ledger failed to commit.

### 10.6. External effects require distinct outcomes

An internal database does not make an external refund call atomic with audits. On timeout, record an unknown outcome and operation/key references for reconciliation.

Record `external.effect.confirmed` only when sufficiently trustworthy evidence exists per contract. Never mark "failed" merely because no response arrived and then issue a new request that could duplicate the effect.

## 11. Data minimization and protecting the audit store itself

### 11.1. Metadata can still be sensitive data

User IDs, resources, tenants, amounts, network addresses, and actor–subject relationships can all disclose information. Store only what serves traceability and business verification.

Never record by default:

- Passwords, OTPs, access tokens, refresh tokens, cookies, or signing keys.
- Full headers or full request/response bodies.
- Card data, full payment account details, or personal identity documents.
- Report contents, private messages, or secret fields merely because they appeared in the payload.

Prefer internal references, reason codes, lists of changed fields, and minimized values. If before/after value history is needed, store it in a separate protected area with dedicated read permissions.

Hashing does not automatically anonymize data. Values from a small domain can be guessed and re-hashed. A payload digest also cannot recover content for investigation; decide clearly whether you need comparison or content-evidence retention.

### 11.2. Preventing injection into logs and audit viewers

Use structured events, length bounds, and context-appropriate output encoding. Never concatenate raw user agents, reasons, or self-declared IDs into log lines in ways that allow forging log entries.

Audit UIs must render untrusted data safely. An HTML string inside metadata must never execute simply because it sits in "internal logs."

Indexed fields also require length and cardinality controls. A producer must not exhaust audit store resources with millions of field names or unbounded values.

### 11.3. Read, write, edit, and export permissions

- Applications may only write through granted paths; never freely alter or delete history.
- Users may only view audits within their permitted scope, even if they know a record ID.
- Bulk export or reading sensitive data may require separate permissions.
- Support staff cannot erase trails of their own actions.
- Changes to administrative privileges and sensitive queries/exports are audited per policy.

Append-only semantics must be enforced at the storage and operational layers. A table named `immutable_audit` or an application flag does not stop an administrator with write privileges from altering data.

Hashes, signatures, or independent checkpoints can help detect tampering under the threat model. They do not by themselves prove application-emitted content is truthful if the audit-emitting source itself was compromised.

### 11.4. Retention periods and schema evolution

Audit retention must match investigative, operational, and applicable requirements. Do not retain indefinitely by default or delete on the same short TTL as traces.

Version the audit schema separately from message schemas. When changing a field's meaning, bump the version or use explicit compatibility mechanisms; never change `message_id` from a business ID to a broker ID while keeping the same name and old reader expectations.

When archiving to cold storage or compacting data, preserve the ability to link operations to effects and provenance within the required retention scope. Test audit store backups and restores, not just the live system.

## 12. Investigation example: refund with three attempts but one effect

Suppose operation `refund-request-781` was approved to credit 100,000 VND to a customer wallet.

| Step | Actual event | Metadata to link |
| --- | --- | --- |
| 1 | Refund service emits valid command | Issuer, source message ID, operation, actor, and approval reference |
| 2 | Wallet consumer receives it | Delivery ID, attempt ID, received time, and execution principal |
| 3 | First attempt hits transient error before commit | Retryable outcome if recordable; no committed effect |
| 4 | Next attempt commits ledger and audit/outbox | Effect ID, operation, source message, authorization decision, and outcome |
| 5 | Worker crashes before ACK | Must not infer rollback from missing ACK |
| 6 | New attempt receives command again | New attempt, yet same source message and operation |
| 7 | Consumer finds existing ledger entry | Duplicate audit referencing old effect; no extra credit |
| 8 | Relay resends an audit event after lost confirmation | Preserves audit event ID; receiving store deduplicates delivery |

An accurate investigation must show:

- One accepted operation.
- Three processing attempts, with distinct observations.
- One actual credit effect.
- One audit event for the effect, possibly delivered multiple times.
- Distinct roles for initiating actor, supported subject, and executing worker.

Counting "successful" attempts or lines containing "processed" easily produces wrong conclusions. Summing amounts across duplicate audit deliveries can likewise double-count reports.

### 12.1. If the payload self-declares an approver

Suppose a message sends `approvedBy: lead-12`, yet the server finds no matching approval for the operation and current content.

The audit must show the request was rejected for missing approval evidence. If `lead-12` is kept for investigation, classify it as a self-declared value, never as the person who actually approved.

Never record `APPROVED` merely because the producer supplied an employee-ID-like string. Approval identifiers must bind to source, operation, and content requiring approval per contract.

### 12.2. Reconciling effects against audit evidence

An illustrative query on normalized data:

~~~sql
SELECT
    e.tenant_id,
    e.operation_id,
    e.ledger_entry_id
FROM wallet_refund_effect e
LEFT JOIN audit_projection a
    ON  a.tenant_id = e.tenant_id
    AND a.business_operation_id = e.operation_id
    AND a.effect_id = e.ledger_entry_id
    AND a.event_type = 'refund.wallet_credit.committed'
    AND a.outcome = 'COMMITTED'
WHERE e.execution_mode = 'MESSAGE'
  AND e.created_at < :cutoff_time
  AND a.audit_event_id IS NULL;
~~~

Table names and placeholders merely illustrate the idea. `cutoff_time` should allow for acceptable delivery lag if the audit projection sits in a central store.

A missing-audit result is a reconciliation signal, not by itself proof that funds were not credited. Check source records, outbox, relay status, and projection errors.

Effect data used for reconciliation must cover all relevant write paths. If an unauthorized write path can bypass both the inspected ledger and audits, joining those two tables does not prove all changes are tracked.

### 12.3. Questions for rapid triage

When an anomaly is reported, trace in order:

1. Identify tenant and effect/operation from trustworthy business data.
2. Find the committed-effect audit and verify provenance grounds.
3. Link the source message to all deliveries/attempts.
4. Inspect actor, subject, approval, and authorization decision.
5. Check whether conflicting content arrived under the same ID.
6. Check delivery duplicates, lag, and unknown states.
7. Reconcile final data without altering history to hide discrepancies.

## 13. Testing message audit metadata

Metadata tests must run alongside business effects. Merely checking that a logger was invoked does not prove durable trails or accurate content.

| Scenario | What to verify |
| --- | --- |
| Producer sets unsubstantiated actor/issuer | Does not appear as verified identity |
| Valid source attests actor per contract | Audit preserves exact assertion source and assurance level |
| Message lacks human actor | No human fabricated; preserves source and execution principal |
| Message initiated during impersonation | Keeps real actor and effective subject separate |
| Scheduled job | Distinguishes configurator, trigger source, and worker |
| Payload tenant altered | Does not misassign verified tenant or audit read rights |
| Relay forwards message | Does not lose original issuer or mistake relay for business decision-maker |
| Same message redelivered | Preserves source ID/operation; creates new attempt |
| Same audit event redelivered | Deduplicates by audit event ID in right namespace |
| Same audit event ID with different content | Conflict detected; not silently overwritten |
| Same operation arrives under different message ID | Effect still deduplicated; audit links to operation/effect |
| Two workers process concurrently | Single valid effect; attempts remain distinguishable |
| Over-privileged message or missing approval | No successful effect; rejection outcome recorded per policy |
| Transaction rolls back after creating temp data | No committed-success audit exists for rolled-back changes |
| Mandatory audit/outbox write fails | Sensitive effect does not commit alone |
| Worker crashes after commit before ACK | Effect and audit remain durable; retry references old outcome |
| Unsubstantiated ACK | Does not assert broker definitely recorded ACK from send log alone |
| External system timeout | Audit reflects unknown outcome; does not guess failure or success |
| Trace/span dropped by sampling | Operation and effect still linked via durable audit |
| Skewed source clock or late event | Does not infer wrong ordering from timestamps alone |
| Central audit store temporarily down | Outbox retains evidence and relay resumes within operational bounds |
| Projection schema error | No silent data loss; quarantine/reconciliation path exists |
| Metadata contains tokens or sensitive payload | Minimization rules prevent unnecessary storage |
| String contains newlines/HTML | Cannot forge log lines or execute in audit UI |
| User knows another tenant's audit ID | Cannot read/export out-of-scope records |
| Another app claims to be the audit source | Central ingestion rejects self-declared identities |
| Restore or cold archive | Still explains source–operation–effect linkage within required retention |

For transaction failures, inspect committed data from an independent connection. Reading a newly created object inside the test's own transaction is insufficient to prove durability.

For race conditions, use synchronization barriers to force genuine contention between attempts. For timing, use a controllable clock to test skew, late receipt, and delayed recording.

For data minimization, inspect actual records in audit/outbox and receiving stores. A secondary serializer or exception-catching logger can accidentally dump the full message even when the business audit event is carefully minimized.

For read permissions, test queries, detail pages, and export features. Securing the main UI is insufficient if the audit-report download API still lets callers pick arbitrary tenants.

## 14. Metadata design completion criteria

A design must have concrete answers to the following points:

- Does each ID belong to a message, delivery, attempt, operation, or effect?
- Where do identity and tenant fields come from, and to what assurance level are they verified?
- Are producer, relay, initiator, and consumer kept distinct?
- Which observation does each timestamp reflect, and what can safely be concluded from it?
- Can authorization decisions trace back to policy, approval, and object scope?
- Do outcomes distinguish received, authorized, committed, duplicate, and unknown?
- Is mandatory evidence persisted atomically with internal effects?
- Do retries and redeliveries preserve identifiers without multiplying effect counts?
- Are audits minimized, read/write authorized, and protected against tampering per the threat model?
- Is there a reconciliation mechanism for effects missing audits and audits mismatched with business data?

Useful metadata must enable investigators to trace an effect to the exact source, principal, and decision that produced it. Trail trustworthiness rests on the evidence behind each field, when it was recorded, and the invariants the system upholds when messages are altered, redelivered, or fail.
