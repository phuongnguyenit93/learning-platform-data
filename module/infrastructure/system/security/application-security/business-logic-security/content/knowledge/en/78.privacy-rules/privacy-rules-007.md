# Privacy decision audit: Auditing private data usage decisions

## 1. Objectives and scope

**Privacy decision audit** is the recording, linking, and verification of evidence regarding decisions to allow, deny, or fail to determine a single usage of private data. The evidence must explain the decision based on who, which purpose, which object, which policy, and which business conditions applied.

In the **Privacy Rules** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, auditing serves business logic protection: detecting wrong-object access, out-of-purpose data usage, bypassed approvals, stale decision reuse, or duplicate effects on retries. It must tie to business invariants, state machines, transactions, and idempotency rather than logging a single “accessed” line.

For example, an agent is permitted to view delivery status to handle an assigned case. We need to know which case and permissions the system checked, which fields were shown, whether output restrictions applied, and which effect actually occurred after the decision.

This lesson focuses on technical evidence for verifying the privacy policy established for the product. Naming an event `privacy.audit` does not by itself prove the policy is complete or the system satisfies all applicable requirements.

After this lesson, you should be able to:

- Distinguish requests, decisions, condition enforcement, and data usage outcomes.
- Design audit events sufficient to explain decisions without over-copying private data.
- Link policy versions, historical context, operations, and retries.
- Preserve evidence across transactions, outboxes, queues, and external effects.
- Investigate wrong decisions or execution paths that bypass decisions.
- Test completeness, integrity, and observability limits of auditing.

## 2. Questions auditing must answer

### 2.1. A decision must be explainable in context

| Question | Evidence typically needed |
| --- | --- |
| Who requested and who executed? | Authenticated actor, workload, delegation relationship if any |
| Which scope does the data belong to? | Tenant, object type, internal ID or scoped reference |
| What was the data used for? | Purpose, action, related case or workflow |
| Why was it allowed or denied? | Policy version, rule ID, reason code, deciding conditions |
| Were object permissions valid? | Assignment, ownership/delegation relation, and context version |
| Was approval required? | Approval ID, revision, verified scope, and status |
| What were the output conditions? | Projection, masking rules, recipient, channel, expiration |
| Were the conditions enforced? | Enforcement events and corresponding effect references |
| What actually happened? | Read outcome, file creation, output release, or receiving-system confirmation |
| Is the evidence complete? | Collection status, gaps, pipeline errors, and retention limits |

HTTP codes, current roles, or a client-sent `purpose` field answer only a tiny part. They do not replace an authoritative chain of evidence.

### 2.2. Distinguishing decision audits from access logs

Access logs can show which endpoint a request hit and what status code it received. Decision audits must show **which rules were evaluated on which facts**. Outcome audits must show **which data or effect crossed the usage point**.

An `ALLOW` event does not prove data was read or sent. A `DENY` event does not prove the system did nothing beforehand. If the application loads the full profile, writes debug logs, and only then denies, data was already used along another path that requires inspection.

### 2.3. Right decision and right enforcement are separate properties

At least four cases can occur:

| Decision | Enforcement | Meaning |
| --- | --- | --- |
| Right | Right | Flow matches applied policy |
| Wrong | Follows wrong decision | Fix policy logic or input facts |
| Right | Ignores decision conditions | Fix enforcement point or context propagation |
| No valid decision | Effect still occurs | Possible bypass path or missing evidence needing investigation |

The last case must distinguish true bypasses from events not yet reaching the audit store. Never conclude a violation solely from one query over partially ingested data.

## 3. Modeling the evidence chain

### 3.1. Separating event types

A minimal chain may include:

```mermaid
flowchart LR
    A[Request and context received] --> B[Evaluate policy]
    B --> C{Decision result}
    C -->|ALLOW| D[Apply mandatory conditions]
    D --> E[Accept or execute effect]
    E --> F[Record observable outcome]
    C -->|DENY| G[Deny and record]
    C -->|INDETERMINATE| H[Handle per policy when undeterminable]
```

| Illustrative event | What is asserted | What is not yet asserted |
| --- | --- | --- |
| `PRIVACY_REQUEST_RECEIVED` | System received a request | Whether the request is valid or permitted |
| `PRIVACY_DECISION_EVALUATED` | Engine produced a result from recorded facts | Whether effect occurred or conditions were applied |
| `PRIVACY_OBLIGATION_APPLIED` | A specific condition was applied by enforcer at observed point | Whether all other conditions completed |
| `PRIVACY_EFFECT_RECORDED` | An execution outcome was observed by the source component | Whether all external systems completed as expected |
| `PRIVACY_EFFECT_RECONCILED` | An outcome was reconciled with relevant sources | That no risks remain outside reconciliation scope |

Event names are examples. What matters is clear semantics, versioning, and not turning a log at the start of a function into proof of the outcome at the end.

### 3.2. Decision results must express uncertainty

- `ALLOW`: policy permits within accompanying scope and conditions.
- `DENY`: policy denies based on evaluated facts.
- `INDETERMINATE`: cannot determine due to missing or failing facts, policy service, version, or required context.

When the engine times out, never fabricate a record claiming “policy allowed.” Store the indeterminate result and the enforcer's chosen behavior under the failure policy, such as denying new sensitive exports.

A system may have other granular statuses, yet must distinguish policy denial from inability to decide. Merging both makes it harder for ops to spot infrastructure failures and can mislead audit reviewers on the reason.

### 3.3. Mandatory conditions must be represented explicitly

An **obligation** is a condition the enforcer must apply to exercise an `ALLOW` decision. Examples:

- Read only fields in the permitted projection.
- Mask certain values before placing them in output.
- Send only to approved recipient groups or channels.
- Do not export beyond granted row scope.
- Approval still matches data at effect-acceptance time.

If a mandatory obligation cannot be applied, never proceed as if `ALLOW` were unconditional permission. Audits must reflect the failed obligation and actual operation outcome.

“Data masked” statements must bind to specific outputs or processing steps. UI masking does not prove export files, logs, or downstream messages were also masked.

## 4. Designing audit event contents

### 4.1. Core fields

| Group | Example fields | Notes |
| --- | --- | --- |
| Event identity | `event_id`, `event_type`, `schema_version` | ID stable across redeliveries of the same event |
| Source and timing | `producer`, `occurred_at`, `observed_at` | Receipt time is not occurrence time |
| Processing links | `request_id`, `attempt_id`, `operation_id`, `decision_id` | Each ID type has distinct semantics |
| Subject | `actor_ref`, `workload_id`, `delegation_ref` | Derived from authenticated context |
| Scope | `tenant_id`, `object_type`, `object_ref` | Never trust arbitrary client tenant |
| Purpose and action | `purpose_code`, `action`, `recipient_scope` | Must match effect being executed |
| Decision basis | `policy_version`, `rule_ids`, `reason_codes`, `input_evidence_refs` | Keep enough history to explain |
| Usage limits | `obligations`, `fieldset_id`, `approval_ref` | Separate requirement from applied outcome |
| Outcome | `decision_result`, `effect_outcome`, `error_class` | Do not conflate engine result with business outcome |

Pseudonymous references and internal identifiers can still link to an individual. They reduce direct exposure without automatically making audit logs anonymous data.

### 4.2. Decision event example

```json
{
  "schema_version": 1,
  "event_id": "event-decision-291",
  "event_type": "PRIVACY_DECISION_EVALUATED",
  "producer": "support-api",
  "occurred_at": "2026-10-05T09:00:00.120Z",
  "observed_at": "2026-10-05T09:00:00.180Z",
  "tenant_id": "tenant-demo",
  "actor_ref": "agent-17",
  "workload_id": "support-api",
  "request_id": "request-902",
  "attempt_id": "attempt-1",
  "operation_id": "operation-504",
  "decision_id": "decision-291",
  "purpose_code": "DELIVERY_EXCEPTION_SUPPORT",
  "action": "VIEW_DELIVERY_CONTEXT",
  "object_type": "ORDER",
  "object_ref": "order-781",
  "context_ref": "case-813",
  "context_revision": 8,
  "policy_version": "delivery-support-6",
  "decision_result": "ALLOW",
  "rule_ids": ["assigned-agent-open-case"],
  "reason_codes": ["CONTEXT_AND_SCOPE_VALID"],
  "input_evidence_refs": [
    "case-813@8",
    "agent-assignment-42@3",
    "purpose-catalog@12"
  ],
  "obligations": [
    {
      "obligation_id": "fieldset",
      "profile": "support-delivery-v3"
    },
    {
      "obligation_id": "recipient",
      "scope": "ASSIGNED_SUPPORT_CONSOLE"
    }
  ]
}
```

`operation_id` may be issued to link processing before an operation is accepted. An ID's existence in audit logs alone does not prove a business transaction committed.

Projection `support-delivery-v3` must have a version-immutable definition, e.g., containing only order ID, delivery status, and region needed for the task. If the profile definition changes in place under the same ID, historical audits can no longer explain which dataset was allowed.

### 4.3. Linking to execution outcomes

A subsequent event might record:

```json
{
  "schema_version": 1,
  "event_id": "event-effect-612",
  "event_type": "PRIVACY_EFFECT_RECORDED",
  "producer": "support-api",
  "tenant_id": "tenant-demo",
  "operation_id": "operation-504",
  "decision_id": "decision-291",
  "purpose_code": "DELIVERY_EXCEPTION_SUPPORT",
  "action": "VIEW_DELIVERY_CONTEXT",
  "object_type": "ORDER",
  "object_ref": "order-781",
  "effect_outcome": "RESPONSE_EMITTED",
  "applied_fieldset": "support-delivery-v3",
  "recipient_scope": "ASSIGNED_SUPPORT_CONSOLE",
  "obligation_event_refs": ["event-obligation-610", "event-obligation-611"],
  "occurred_at": "2026-10-05T09:00:00.145Z"
}
```

`RESPONSE_EMITTED` must be defined as a milestone observable by the source component, e.g., handing the response to the transport layer. It does not prove the user received, opened, or read all the data.

For export files or external provider transmissions, use accurate outcomes such as file created, download granted, provider accepted, or reconciled. Never use a generic `SUCCESS` label to obscure differing boundaries.

### 4.4. Do not copy full data to prove decisions

Prefer storing condition outcomes and version references, such as active case, assigned actor, and permitted data profile. If snapshots are needed to explain a decision, retain only required facts under dedicated access and retention policies.

Never put tokens, cookies, passwords, card numbers, full addresses, private communications, or uncontrolled payloads into audits. Even hashes are not always safe: low-entropy inputs can be guessed, and stable hashes allow linking multiple records.

Free-text fields from clients must be treated as untrusted data. Log them structurally, enforce size limits, and sanitize control characters appropriately to prevent log forging or breaking search systems.

## 5. Preserving historical basis for decisions

### 5.1. Policy versions must point to deterministic content

To explain a decision, you must be able to look up the rule set, data profiles, and configurations used at evaluation time. Storing only the string `policy-v6` is insufficient if the content under that name gets overwritten on deployment.

Decision-affecting dependencies must also be identified: purpose catalog version, permission model, evaluator logic, feature flags, and input-fact interpretation. When decisions rely on external services, retain minimal appropriate evidence of the outcomes used.

Exact replay of an old decision is not always possible. If snapshots, source versions, or dependencies are no longer reproducible, audits must surface that limitation. Referencing a current mutable record does not replace lost historical state.

### 5.2. Facts must reflect evaluation time

For instance, an agent no longer assigned to a case today does not prove yesterday's access was unauthorized. Conversely, an agent currently assigned does not make a prior unauthorized read valid.

Facts like case status, assignment relationships, approval scope, and data usage conditions need sufficient history or version evidence. Distinguish:

- Which facts the engine actually received during evaluation.
- Which facts existed at the source at that time.
- Which facts were discovered or corrected only later.

An engine might apply rules correctly to stale cached facts yet produce results violating the product's effective contract. Audits should help pinpoint whether the issue lies in policy, fact sources, or sync mechanisms.

### 5.3. Appending events instead of rewriting history

Recorded decisions should remain as events reflecting what the system evaluated at that moment. On re-evaluation, create a new `decision_id` and link it to the prior decision. When incorrect data is discovered, record a correction event with reason and relevant references.

Never flip an `ALLOW` record to `DENY` so history looks clean. Nor delete error outcomes keeping only successful retries. Both the trajectory and final result must remain visible.

“No in-place edits” does not mean storing all audit data forever. Expiration, retention limits, and data-handling policies still apply; designs must preserve historical meaning and clearly state limits once underlying data expires.

### 5.4. Audit decisions are not reusable licenses

Clients or workers must not submit an old `decision_id` in requests to gain permission for new data usage. Enforcers must verify decision source, tenant scope, actor/workload, action, object, recipient, expiration, and conditions that must still hold at usage time.

If the system uses decision tokens as capabilities, design authentication and bounds for those capabilities. An audit record proves only that a decision once existed, not implicitly that it is a valid capability.

## 6. Recording audits alongside transactions and effects

### 6.1. Common gaps

| Recording approach | Evidence risk |
| --- | --- |
| Logging “success” before commit | Transaction may roll back while audit looks as if effect occurred |
| Committing effect then sending non-durable log | Process crash can lose audit outcome |
| Sending data externally before checking permissions | Denial event cannot stop effect already committed |
| Writing audit inside transaction then rolling back all on denial | Can lose evidence of denied attempts |
| Using in-memory buffers and treating them as durable | Process termination creates undetected gaps |

Define exact recording points and their guarantees. Never use a blanket statement “auditing is enabled” in place of this design.

### 6.2. For operations mutating internal data

A transactional outbox model may look like:

```text
Receive and verify request, issue necessary correlation identifiers
Evaluate policy against authoritative context

BEGIN TRANSACTION
    Coordinate or re-check critical revisions at acceptance point
    If conditions changed: re-evaluate or deny per design
    Verify and apply mandatory obligations for this step

    Persist operation and accepted business mutations
    Persist decision reference, policy version, and usage scope
    Persist OPERATION_ACCEPTED event into outbox
COMMIT

Publisher emits outbox event with stable event_id
Consumer ingests and normalizes evidence, handling duplicate deliveries
```

This model binds internal acceptance records to emitted events within the same transaction. It does not make writes to remote audit stores or effects at external providers atomic with that transaction.

Policy evaluation events can exist even if the business transaction later rolls back. That is valid if the event asserts only “evaluated,” while acceptance or outcome audits accurately reflect what followed.

If decisions are computed outside transactions, handle facts that could change before commit. Never store a decision reference and assume all conditions remained protected.

### 6.3. For reads or data delivery

Read paths do not always have a business write transaction to host an outbox. For sensitive data deliveries needing durable auditing, milestones can be designed:

1. Decide on verified context.
2. Durably persist the decision or minimal usage intent before the usage step requiring that evidence.
3. Read permitted projection, applying output conditions.
4. Record ready-to-deliver status under the chosen guarantee mechanism.
5. Deliver data and record observable outcome.

A “ready-to-deliver” record must not be named “user received.” Log commits and network response transmission cannot be assumed atomic.

If a process halts between milestones, audits may prove only intent or an indeterminate outcome. Preserve that state for reconciliation rather than filling in definite success or failure.

### 6.4. When audit or policy infrastructure fails

Distinguish policy engine errors from audit storage errors. The engine may return `ALLOW`, yet the mandatory evidence store is unavailable; the product must specify whether that action may proceed.

For sensitive exports or data transfers, policy may require denying new effects when mandatory evidence cannot be saved. Lower-risk actions may have durable buffering or different continuation policies. This decision must be pre-defined per action rather than left to an implicit system-wide default.

If evidence must be reconstructed after an outage, explicitly document sources, time ranges, and confidence levels. Never reconstruct individual decisions from aggregate counts and present them as original logs.

## 7. Correlating retries, jobs, and event order

### 7.1. Distinguishing identifiers

- `request_id` identifies a transport-layer request; client-supplied values are not proof of identity.
- `attempt_id` distinguishes processing attempts.
- `operation_id` links a business task, which may span multiple attempts.
- `decision_id` identifies a single policy evaluation.
- `event_id` identifies an audit event, remaining unchanged when that exact event is redelivered.
- `job_id` or external references link asynchronous steps and effects in receiving systems.

One operation can have multiple decisions: at creation, when a worker executes, and when a user downloads results. Do not deduplicate by `operation_id` and keep only the last decision.

### 7.2. Deduplicating events without deduplicating history

Publishers may resend the same event after losing an acknowledgment. Audit stores should deduplicate matching `event_id` within a defined producer scope to avoid double-counting. However, two distinct attempts with two decision IDs are two real evaluations to preserve, even for the same request or operation.

Raw idempotency keys can contain caller-chosen data. Audits usually need only safely designed references scoped to tenant and managed appropriately. If keyed derived values are used for correlation, manage key versions and access rights; those values can still be sensitive linkable data.

Retries returning stale operation results must not generate another export or send another notification. Current read permissions must also be checked and audited under the corresponding read action.

### 7.3. Jobs must record decisions at points of use

Jobs need to link the decision that accepted the task with subsequent execution decisions. If a case closes, purpose is suspended, or recipient changes, audits must show which contract the worker followed: continuing an already-committed effect, re-evaluating, canceling, or routing to review.

An event from enqueue time does not prove conditions remain valid when building files or sending data. On re-evaluation, generate a new decision ID and preserve links to prior decisions on the same operation.

### 7.4. Never infer causal order from timestamps alone

Source clocks can drift across services; events can arrive out of order at the store. `observed_at` indicates receipt time, not proof of effect ordering.

Use parent-child links, operations, transaction references, revisions, and sequences with designed semantics. An incrementing counter on one producer does not establish a global commit order across all services. If valid sequence gaps exist, distinguish them from lost events.

When building timelines, mark which milestones are confirmed and which are inferred. Never alter timestamps to force events to fit a preconceived narrative.

## 8. Reconciling decisions with actual effects

### 8.1. Finding outcomes unmatched to valid decisions

Suppose the investigation store has two normalized views deduplicated by event identity. `privacy_decision_view` holds evaluation outcomes; `privacy_effect_view` holds observable effects. The compared fields below are mandatory and non-null per the illustrative schema.

```sql
SELECT
    e.event_id,
    e.operation_id,
    e.decision_id,
    e.action,
    e.object_ref,
    e.effect_outcome,
    d.decision_result
FROM privacy_effect_view e
LEFT JOIN privacy_decision_view d
  ON d.tenant_id = e.tenant_id
 AND d.decision_id = e.decision_id
WHERE e.tenant_id = :tenant_id
  AND e.occurred_at >= :window_start_utc
  AND e.occurred_at < :window_end_utc
  AND e.effect_outcome IN (
      'RESPONSE_EMITTED',
      'EXPORT_PUBLISHED',
      'PROVIDER_ACCEPTED'
  )
  AND (
      d.decision_id IS NULL
      OR d.decision_result <> 'ALLOW'
      OR d.operation_id <> e.operation_id
      OR d.action <> e.action
      OR d.object_type <> e.object_type
      OR d.object_ref <> e.object_ref
      OR d.purpose_code <> e.purpose_code
  );
```

Placeholders must be bound via the engine's parameterization mechanism. Query scope and investigator permissions must be checked rather than taking arbitrary tenants from a shared lookup UI.

Do not restrict decisions to the same narrow window as effects: a job might be accepted before the inspection window. In addition, differing retention durations across views or delayed ingestion can cause joins to miss decisions.

Query results form a verification list, not a concluded list of violations. Inspect provenance, ingestion lag, expired data, and decisions valid for the exact execution stage.

### 8.2. A matching ALLOW is still not enough

Once a decision is joined, verify:

- Whether mandatory obligations have proof of successful application at the right usage point.
- Whether actual data fields stayed within granted scope.
- Whether recipients and channels matched permitted scope.
- Whether context conditions remained upheld per contract at effect acceptance.
- Whether approvals bound the exact dataset, purpose, and recipients.

Two differing fieldset IDs do not automatically prove data leakage; the output may be a valid narrower subset. Compare profile semantics by version, not merely string names.

Conversely, a matching profile ID does not prove actual data was right if serializers or exporters ignored the profile. Testing enforcers, output manifests, or other controlled evidence may be required for verification.

### 8.3. Pinpointing root causes by layer

| Observation | Hypotheses to test |
| --- | --- |
| Effect lacks decision | Ingestion lag, lost event, expired data, or bypass path |
| Decision allows wrong object | Client tenant/object trusted by mistake, join bug, or bad facts |
| Decision right yet output fields too broad | Wrong projection, full entity serialization, or alternate exporter |
| Worker uses stale decision | Missing re-evaluation, stale cache, or unenforced validity contract |
| One operation causes multiple external effects | Idempotency bug, post-timeout retry, or missing reconciliation |
| Frequent `INDETERMINATE` | Dependency outage, missing versions, or unretrievable facts |

Conclusions must separate observations, inferences, and confirmed findings. If only an evidence gap is proven, document that exact gap alongside next verification steps.

## 9. Protecting the audit system itself

### 9.1. Controlling writers and readers

Event producers must be authenticated and allowed to emit only event types within their granted scope. Ingestion services should validate schemas, sizes, required fields, and alignment with producer identity. Never let clients submit an `ALLOW` JSON and store it as a trusted engine decision.

Fields like actor, tenant, or policy version must have clear origins. Receiving an event from an authenticated workload does not prove every payload value was verified; producers themselves must be built properly.

Audit write permissions should be separate from modify or delete permissions. Read permissions must follow tenant, record type, investigation task, and data scope. Aggregate dashboard viewers do not necessarily get full identifiers or private evidence.

Reading and exporting audits are themselves data usage actions requiring authorization and proper recording. Never log raw lookup results into another audit-access log and create extra unmanaged copies.

### 9.2. Integrity, completeness, and accuracy are three distinct properties

- **Integrity:** have stored events been altered without authorization?
- **Completeness:** were required events recorded and collected across the defined scope?
- **Accuracy:** do event contents truthfully reflect what the system evaluated and executed?

Append-only permissions, configured tamper-evident storage, checksums, signatures, or hash chains can support tamper detection. If using hash chains, design per-stream ordering, checkpoints, and anchor protection; never assume one global chain across all producers.

A checksum on an audit export only checks for tampering after that export was taken. A valid signature indicates content signed by a key in the trust model; it does not prove the producer wasn't buggy or compromised. A hash chain still cannot reveal missing events that were never created.

Therefore, also reconcile against operations, committed data, outboxes, receiving systems, and appropriate independent observers. Never rely solely on self-attestation (“policy applied”) from the very code suspected of bypassing policy.

### 9.3. Limiting sensitive data across all error branches

Filtering data in primary events is insufficient if exception logs, dead-letter queues, or error messages contain raw payloads. Review validation-failure paths, retries, debugging, and support tools too.

Detailed evidence references must be queried via dedicated permissions; never embed public paths or long-lived download links into broadly readable events. Producer accounts should also not hold read access to the entire audit store just because they emit events.

## 10. Retention, corrections, and audit operations

### 10.1. Retaining evidence under specific policies

Each audit group needs an explicit retention period and purpose. Copies, search indexes, extract files, and backups must follow matching lifecycles; never clean only the primary table while leaving copies unmanaged.

Retain policy definitions and context evidence long enough to explain events still within audit scope. Where part of the evidence has expired, records must indicate that explainability or replayability is now limited.

For data deletion or restriction events, audits may need to keep outcomes, scope, and minimal references without keeping all processed data. Pseudonymous references still require assessment and management for linkability; never treat them as automatic justification for indefinite storage.

### 10.2. When wrong decisions are discovered

A handling workflow may include:

1. Preserve relevant evidence within granted investigation scope and authority.
2. Identify the misbehaving rule, version, facts, or enforcer.
3. Bound operations sharing those conditions, separating confirmed effects from potential risk.
4. Restrict ongoing data usage paths if risk continues.
5. Fix policy or code; test failing scenarios and valid flows.
6. Record correction events, reconciliation results, and undetermined parts.

Reviewing history poses two distinct questions: “Given the facts and policy at that time, did the engine decide correctly?” and “Under current policy, would a similar action be allowed?” Never use the second question's answer to rewrite the first.

If re-running the evaluator, use an evaluation-only environment emitting no business effects. Clearly state which facts were reconstructed, which were approximated, and limitations of the output.

### 10.3. Metrics must reflect evidence quality too

Useful metrics include:

- Ratio of observed effects linked to valid-scope, valid-stage decisions.
- Ratio of mandatory obligations with proof of application or explicit errors.
- Latency from source events to audit store, backlog size, and ingestion errors.
- Count of `INDETERMINATE` decisions, causes, and resulting enforcer behavior.
- Count of duplicate events, missing correlations, or missing policy versions.
- Count of operations with external effects violating idempotency contracts.

Count decisions after deduplicating events, without stripping real evaluation attempts. Separate per-attempt rates from per-operation rates to avoid misinterpreting spikes during heavy retries.

Coverage ratios reflect only effects the system observes. A data usage path that emits no effect events at all may sit outside the denominator. Cross-check other sources and test coverage rather than concluding completeness from one flattering metric.

Aggregate dashboards should use bounded-cardinality dimensions such as action type, outcome, and error class. Keep granular identifiers in access-controlled logging/tracing systems instead of stuffing every customer ID into time-series labels.

## 11. Case study: export requested before case closure

### 11.1. Example policy

Agent `agent-17` is assigned delivery case `case-813` for `order-781` in `tenant-demo`. The product permits exporting a summary for escalation under these conditions:

- Purpose is `DELIVERY_EXCEPTION_SUPPORT`.
- Agent has export permission and case remains in active handling state.
- Approval matches export scope and recipient group.
- File contains only order ID and delivery status per profile `support-summary-v2`.
- Before using data to build and publish the file, the worker must re-check specified conditions.

The example contract does not treat enqueueing as committed data release. If the case closes before execution, the pending export must stop. A product with a different commitment boundary must be evaluated against its own contract.

### 11.2. Correct evidence chain

| Time | Event | Evidence and meaning |
| --- | --- | --- |
| 09:00:00 | Agent requests export | Has request, actor/workload, and case revision 8 context |
| 09:00:01 | Decision A allows at request acceptance | Policy version, approval revision, and obligations recorded |
| 09:00:02 | Operation accepted, outbox commits | Work queued for processing; no file published yet |
| 09:01:00 | Case closes, transitions to revision 9 | Has state history and change timestamp |
| 09:02:00 | Worker evaluates at execution step | Decision B denies because case is no longer eligible |
| 09:02:01 | Job canceled per policy | Has cancellation outcome; no file or download link published |

For multi-stage workflows, schemas must capture evaluation stage, e.g., `REQUEST_ACCEPTANCE` and `EXPORT_EXECUTION`, or an equivalent representation. Both decisions must link to the same operation while holding distinct IDs.

Decision A was not necessarily wrong: it allowed accepting the request given the state at that time. Decision B represents re-evaluating conditions at another stage. Keeping only a final record or collapsing everything into `operation=DENY` deprives investigators of the trajectory needed to explain events.

### 11.3. Failure branches to detect

Suppose the worker skips re-evaluation and uses Decision A to publish the file after the case closed. A naive join would still find an `ALLOW` with matching object and purpose. You must also check whether the decision matched the stage, remained usable under contract, and had condition evidence at execution time.

Another failure branch is the exporter adding phone numbers to the file even though the decision permitted only two fields. If the exporter still self-reports `applied_fieldset=support-summary-v2`, its log alone cannot disprove a data leak. Inspecting the file generator, manifests, or output evidence within granted scope, alongside schema verification tests on exported data, is required.

When concluding, document separately:

- Which condition or obligation was violated.
- Confirmed impacts: file created, download permission published, or actually downloaded.
- Identified recipients or copies.
- Unknowns, such as lacking evidence on whether the file was opened.
- Containment measures and fixes for the underlying flaw.

Never turn “link created” into “all customer data exposed,” nor treat “no download log seen” as proof the file was never fetched if download paths lack full observability.

## 12. Testing audit accuracy and completeness

### 12.1. Scenario matrix

| Scenario | What to verify |
| --- | --- |
| Valid request, policy allows | Decision matches tenant, object, purpose, and version |
| Request denied | Reason and minimal evidence preserved, not lost on rollback |
| Engine timeout or missing facts | Records `INDETERMINATE` and real behavior, not fake `ALLOW` |
| ALLOW with obligation fails enforcement | Does not proceed violating conditions; audit shows failure |
| Transaction rolls back after evaluation | No false successful commit evidence appears |
| Process crashes after commit before emitting event | Outbox preserves event to be emitted per design |
| Publisher resends same event | Deduplicates events while keeping distinct business attempts |
| Worker receives same job again | No duplicate effects; correlates attempt, decision, and operation |
| Case closes between enqueue and execution | Stage-accurate decision and contract-compliant outcome |
| Caller reuses decision ID for another object | Rejected; audit record not treated as blanket license |
| Retrying read of old operation outcome | Checks current read permission; does not rerun export |
| Client spoofs actor, tenant, or purpose in audit payload | Verified sources enforced or event rejected/marked untrusted |
| Events arrive out of order | Correlated cleanly without fabricating causal order |
| Ingestion store experiences lag | Reports evidence-pending status rather than rushing to bypass conclusion |
| Profile or policy edited under same ID | Change detected or prevented to preserve historical meaning |
| File contains fields beyond permitted scope | Inspects actual output, not just producer-asserted fieldset label |
| Error triggers exception or dead-letter message | No private payloads, tokens, or secrets leaked into error branches |
| Audit reader lacks tenant permission | Returns no unauthorized data or exports |
| Evidence past retention period | Shows lookup/replay limits rather than pretending completeness |
| Audit store unavailable | Enforces exact failure policy per action type |

### 12.2. Verify all the way to effect points

Tests should observe committed data, outboxes, audit stores, and mock receiving systems. For exports, inspect file contents and download permissions. For notifications, inspect send counts, recipients, and data types transferred.

Place crash tests at meaningful boundaries: pre-commit, post-commit pre-publish, post-external-send pre-result-save. When a milestone cannot be determined with certainty, audits must preserve the indeterminate state and appropriate reconciliation path.

Concurrency tests should deterministically order context changes against effect acceptance. Merely seeing logs across random runs does not prove there is no window of lost evidence or stale decision reuse.

### 12.3. Testing explainability

Pick a sample operation and attempt to reconstruct answers solely from stored evidence:

```text
Who and which workload requested?
What were the object, tenant, purpose, and action?
Which policy and fact versions were used?
What were the mandatory conditions and where were they applied?
Which decisions occurred at each stage?
Which effects are confirmed and which remain unknown?
Are there gaps from ingestion, retention, or observation sources?
```

If you must ask the code author to recall that day's configuration or look up overwritten data, the audit design fails its explainability goal. Add appropriate minimal evidence without defaulting to logging all data.

## 13. Self-check questions

**Does one `ALLOW` line prove data was used properly?**

No. Scope and stage must match, obligations must be applied, and actual effect evidence is needed. A sound engine whose exporter ignores projections can still leak data.

**If no decision is found when joining audits, can we immediately conclude a bypass occurred?**

No. Check ingestion lag, query scope, identifiers, retention windows, and event sources. That is a signal requiring verification before concluding.

**Why retain both enqueue-time and worker-execution-time decisions?**

Because they evaluate conditions at different stages. Facts can shift during queuing; the product's contract dictates which conditions must be re-evaluated.

**Do hash chains or signatures prove audits tell the truth about everything?**

No. They aid verifying integrity or signing source within the designed trust model. Producers can still write inaccurate data, omit events, or fail to observe an effect.

**Should full personal payloads be kept so later investigations are easier?**

Retain only evidence necessary under policy. Rules, revisions, profiles, condition outcomes, and access-controlled references usually replace full data copies. Excess payloads increase privacy risk inside the audit store itself.

**Does updating a policy today change outcomes of past decisions?**

It does not alter historical events that already occurred. You can re-evaluate and record new results, while preserving the distinction between the policy/facts at that time and evaluation under current policy.

**When does auditing meaningfully help protect business logic?**

When decisions can be linked to exact facts, mandatory conditions, and effects, revealing misuse paths or evidence gaps, and those findings are used to fix underlying permissions, workflows, transactions, and idempotency mechanisms.
