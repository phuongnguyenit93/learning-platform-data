# Entitlement decision audit: preserving evidence for usage-right decisions

## 1. Audits must explain decisions, not just log a line

In the **Entitlement Rules** chapter, entitlement decision auditing is the recording of evidence showing how the system decided whether a subject was allowed to use a product capability. That evidence must answer: **who requested, on which object, based on which entitlement sources and conditions, what the outcome was, and what the system actually did afterward**.

For instance, a log line `premium check passed` is insufficient to explain why U17 was allowed to export report P1. It reveals nothing about tenant, entitlement version, resource scope, validity period, quota, or whether the final file was ever published.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on protecting business rules from skipped checks, unauthorized operations, and duplicate requests. Audits support detecting, investigating, and verifying those controls; auditing itself does not replace authorization checks or business-protecting transactions.

After this lesson, you need to:

- Distinguish an allow decision from command acceptance and completed effect.
- Design audit records sufficient to explain an entitlement decision.
- Preserve accurate evidence amidst rollbacks, retries, stale caches, and background jobs.
- Protect audit data from tampering, information leakage, or cross-tenant abuse.
- Test completeness and consistency across the chain from decision to effect.

## 2. Three distinct kinds of truth to separate

An entitlement may permit a user to export reports, yet a specific export may still be blocked because the resource lies outside scope or quota is exhausted. Even after allowing, the worker can still fail while generating the file.

| Information layer | Question | Example |
| --- | --- | --- |
| Grant source | What was the subject granted? | Grant G21 version 4 for U17 to export reports in P1 |
| Decision | Was this request permitted at evaluation time? | D301 allowed exporting R8 because grant matched, unexpired, and quota remained |
| Actual effect | What did the system accept or complete? | Operation O91 reserved quota; later file F7 was published |

Grant changes are entitlement-administration events. They do not replace per-request evaluation records. Conversely, an `ALLOW` decision does not prove a file was generated or downloaded by the user.

Distinguish business audits from adjacent data types:

- Application logs assist troubleshooting and typically vary in detail and retention.
- Traces describe call paths across services without providing complete authorization grounds.
- Metrics report aggregate allows, denials, or errors without explaining a specific case.
- Source records like grants, memberships, and seats describe state that may have changed after the decision.

These data types can be linked via appropriate identifiers, yet an arbitrary trace ID or log line is not complete entitlement evidence.

## 3. Running scenario

Suppose a data analytics platform has the following scenario:

| Component | Illustrative value |
| --- | --- |
| Tenant | Organization A |
| Caller | U17, active member of A |
| Action | `REPORT_EXPORT / EXPORT_CSV` |
| Resource | Report R8 belonging to project P1 |
| Entitlement source | Grant G21 version 4, issued via seat S5 |
| Validity | Currently valid at command acceptance |
| Quota | Allowed to reserve up to 200 rows in window Q12 |
| Operation | O91, representing one export intent |

The execution sequence may proceed as:

```text
T1: D301 allows accepting O91; reserves quota and persists command.
T2: Admin revokes grant G21, producing a new state version.
T3: Worker re-evaluates before running O91, producing D302.
T4: D302 denies because rights were revoked; O91 does not publish a file.
```

Two differing decisions are not necessarily contradictory. They were evaluated at different times using different data. Audits must prove that difference rather than storing only current grant state and assuming the old decision was wrong.

This lesson's model requires entitlements to remain eligible at command acceptance, prior to execution, and prior to result publication or access at each checkpoint. If a product grandfathers commands accepted prior to revocation, record the policy version and exception reason explicitly rather than letting that behavior happen simply because workers skipped checks.

## 4. Audit invariants to protect

These invariants turn audits into verifiable evidence:

1. Every protected effect must link to an appropriate allow decision at the enforcement point required by policy.
2. Decisions bind to exact tenant, actor, beneficiary, action, resource, and command content; they cannot be reused for another request.
3. Records clearly distinguish verified facts, client-claimed inputs, and indeterminate facts.
4. Audits never claim business state committed if the corresponding transaction rolled back.
5. Retrying the same audit delivery never creates a duplicate fake business decision.
6. A genuine re-evaluation creates a new decision linked to the same operation and prior decision when needed.
7. Finalized records are never altered to hide bugs; append or clarify via explicitly linked events.
8. Audit readers cannot exceed permissions to view data of other tenants or subjects.

The first invariant requires a concrete boundary. Within one database, command acceptance and audit can be bound in the same transaction. Across multiple services or external effects, durable correlation chains and reconciliation are needed; an over-the-network log call does not create atomicity with an effect in another service.

There is no need to pretend every intermediate calculation inside a transaction is an effective decision. Separate **tentative evaluation**, **decision used for processing**, and **execution outcome**. If policy requires keeping evaluations aborted by rollback, design a dedicated write path and mark them clearly as unapplied.

## 5. Decision record model

A record may consist of the following information groups:

| Group | Illustrative fields | Purpose |
| --- | --- | --- |
| Identifiers | `event_id`, `decision_id`, `operation_id`, `request_id` | Separate delivery attempt, evaluation, and business intent |
| Trusted context | Verified tenant, actor, auth type, represented subject | Explain who truly called and on whose behalf |
| Target | Feature, action, resource type and ID, actual project | Bind decision to exact target |
| Grounds | Grant, source, seat, group, versions, and policy | Explain where the right came from |
| Facts | States, validity bounds, quota, object relationships, versions | Explain conditions evaluated |
| Outcome | `ALLOW`, `DENY`, `INDETERMINATE`, reason codes | Separate permitted, blocked, and lacking grounds to conclude |
| Enforcement | Checkpoint, acceptance outcome, commit, rollback, or related effect | Avoid equating allow with completion |
| Freshness | Evaluation time, source versions, cache age, or snapshot reference | Assess stale-data exposure |
| Schema | `schema_version`, evaluator version | Decode and reconcile in the future |

### 5.1. Separating actor and beneficiary

Actor is the person or process making the request. Beneficiary is the subject receiving the entitlement. They differ when a service account runs a task for a user or a delegate acts for an organization.

Records must preserve both and the delegation basis. Storing only `userId` obscures whether a worker used its own privileges or executed someone else's command.

Authoritative tenant fields in records must come from verified context. If a client tries sending tenant B's ID while having access only in A, record that as the requested target or untrusted input—never log the event under tenant B as if the caller had rights there.

For unauthenticated requests or indeterminate tenants, use appropriate ingress or security event streams. Never arbitrarily assign a valid tenant just to fill required fields.

### 5.2. Reason codes must express root causes

A set of reason codes might include:

```text
MATCHING_GRANT
NO_MATCHING_ENTITLEMENT
RESOURCE_OUT_OF_SCOPE
MEMBERSHIP_INACTIVE
SEAT_UNASSIGNED
GRANT_EXPIRED
GRANT_REVOKED
QUOTA_EXCEEDED
POLICY_SOURCE_UNAVAILABLE
STALE_EVIDENCE
IDEMPOTENCY_CONFLICT
```

Machine-readable codes aid aggregation and testing; structured explanations aid investigation. Never store just an unstructured string like `not allowed` or `premium false`.

When multiple causes exist, define primary reason selection and how related conditions are stored. A short-circuiting evaluator failing on the first error must not claim unexecuted checks passed.

Internal details need not be returned to callers. External denial messages can limit detail to avoid disclosing cross-tenant resources, while audits for authorized investigators retain necessary evidence.

## 6. What evidence is needed to explain historical decisions?

### 6.1. Storing only IDs to mutable data is insufficient

If a record contains only `grant_id = G21`, yet G21 changed three times afterward, opening current G21 does not prove the state at T1. Store immutable versions or a minimal snapshot of used facts.

Example evidence set for D301:

```text
grant G21 version 4: ACTIVE, EXPORT_CSV, PROJECT P1
seat S5 version 2: assigned to U17
membership M8 version 7: ACTIVE in tenant A
resource R8 version 11: belongs to project P1
policy entitlement-export version 6
evaluated_at: server timestamp used for validity checks
quota window Q12: reservation 200 accepted
```

Contents can live in a dedicated evidence store referenced by ID and digest. Digests detect tampering when content remains available to verify; digests do not reconstruct a lost snapshot.

Storing an immutable reference also helps only while the reference remains retrievable over the investigation window. Retention of policies, snapshots, and related verification keys/mechanisms must align with evidence lifecycles.

### 6.2. Recording exact permission combinations

If multiple grants exist, evidence must show which grant produced the decision and which combination rule applied. Never store `feature=true` and `resource=true` separately while losing their link.

For instance, G1 permitting export on P1 and G2 permitting view on P2 do not yield export rights on P2. Good audits preserve enough facts to catch this splicing bug, rather than merely logging that two conditions held true somewhere.

You need not snapshot every grant in the system per request. Store the selected set, mandatory conditions, and search-scope evidence matching required reproducibility. Without proving the entire candidate set was inspected, do not claim exact reconstruction of every reason behind `NO_MATCHING_ENTITLEMENT`.

### 6.3. Replaying history differs from evaluating current state

There are two distinct investigative questions:

1. Given policy and facts at T1, was outcome D301 right?
2. Given current policy and facts, is that same intent still permitted?

The first question uses the historical evaluator, timestamp, and evidence. The second produces a new evaluation. Never run current policy against current data and treat that as evidence about an old decision.

If a condition depended on an external source lacking a verifiable snapshot or response, the audit should state evidence limits rather than claiming fully deterministic replay with missing inputs.

## 7. Structured event example

Below is an illustrative event at command acceptance. All IDs and values are hypothetical:

```json
{
  "schema_version": 1,
  "event_id": "evt_601",
  "event_type": "ENTITLEMENT_DECISION_RECORDED",
  "decision_id": "dec_301",
  "operation_id": "op_91",
  "request_id": "req_77",
  "checkpoint": "COMMAND_ACCEPTANCE",
  "evaluated_at": "2026-12-10T03:00:00Z",
  "tenant_id": "tenant_A",
  "actor": {
    "type": "USER",
    "id": "user_17"
  },
  "beneficiary": {
    "type": "USER",
    "id": "user_17"
  },
  "action": "EXPORT_CSV",
  "feature": "REPORT_EXPORT",
  "resource": {
    "type": "REPORT",
    "id": "report_8",
    "project_id": "project_1",
    "version": 11
  },
  "policy": {
    "id": "entitlement-export",
    "version": 6
  },
  "evidence_refs": [
    { "type": "GRANT", "id": "grant_21", "version": 4 },
    { "type": "SEAT", "id": "seat_5", "version": 2 },
    { "type": "MEMBERSHIP", "id": "membership_8", "version": 7 }
  ],
  "decision": "ALLOW",
  "reason_codes": ["MATCHING_GRANT"],
  "command_fingerprint": "example-digest",
  "quota": {
    "window_id": "quota_12",
    "reservation_id": "reservation_44",
    "reserved_units": 200,
    "unit": "ROW"
  },
  "enforcement": {
    "outcome": "COMMAND_ACCEPTED",
    "execution_completed": false
  },
  "evidence_freshness": {
    "mode": "TRANSACTIONAL_SOURCE",
    "authorization_epoch": 42
  }
}
```

`COMMAND_ACCEPTED` is accurate only once the event and command acceptance have committed per design. Never publish that externally before commit and let the transaction roll back later.

`command_fingerprint` must be computed server-side from canonicalized business contents such as tenant, subject, action, resource, filter, and row limit. Never accept a client-supplied digest as proof of bound content.

If the worker is later blocked due to revocation, emit D302 at the corresponding checkpoint linked to O91. Never mutate D301 from `ALLOW` to `DENY` to make history look consistent with current state.

## 8. Transaction boundaries: never lie about commits and rollbacks

### 8.1. Allowing and accepting commands within the same database

For a protected operation, a single transaction can persist together:

```text
final decision at checkpoint
+ operation or business mutation
+ quota reservation if applicable
+ local audit event
+ outbox to forward audit and processing commands externally
```

If any mandatory step fails, the entire transaction rolls back. Thus, no committed operation lacks mandatory acceptance evidence, and no finalized event claims an operation was accepted when it does not exist.

This requires every effect-producing path to use the same mechanism. An admin endpoint or data-fix tool bypassing the transaction breaks guarantees; govern those paths with appropriate permissions, workflows, and reconciliation.

### 8.2. Denials must not accidentally roll back audits

A common mistake:

```java
@Transactional
public void exportReport(...) {
    audit.insertDenied(...);
    throw new AccessDeniedException("DENIED");
}
```

If the exception triggers transaction rollback, the denial record vanishes too. The API may return the right error while audits lose all evidence.

One approach is returning a domain result like `DeniedResult`, committing a transaction holding only denial evidence, and letting the HTTP layer map the result to a response after transaction completion. No business mutation occurs in this branch.

Another approach is a separate durable write path for denial events, provided commit boundaries are understood and unnecessary business locks are avoided while writing. Do not simply slap on a new transaction annotation and assume connection, locking, and write-failure risks are solved.

### 8.3. Infrastructure failures differ from policy denials

If the entitlement source is unreachable, the system does not know for sure whether the user lacks rights. It can record:

```text
policy_decision = INDETERMINATE
reason = POLICY_SOURCE_UNAVAILABLE
enforcement_outcome = REQUEST_BLOCKED
```

In this lesson's sensitive data export model, lacking sufficiently fresh evidence prevents protected effects. Yet audits must distinguish missing-fact errors from confirmed `DENY` outcomes. Conflating them makes an infrastructure outage look like abuse or misconfigured permissions.

If mandatory audit storage itself cannot be written, you cannot both allow the effect and claim complete evidence. At checkpoints requiring atomic auditing, the transaction must not commit the effect; use incident monitoring channels and never report audit persistence succeeded without confirmation.

### 8.4. Evaluation returns allow, yet transaction aborts

An evaluation may return `ALLOW` in memory, after which writing quota or operation fails. No committed acceptance decision exists yet.

If recording that sequence is required, an outer coordinator after rollback can persist `EVALUATION_ABORTED` or `ENFORCEMENT_FAILED` linked to the request or intended operation. The event must clarify no business effect was confirmed rather than recording `COMMAND_ACCEPTED`.

Do not persist an allow record prior to the business transaction and treat it as evidence of a completed business action. Two separate commits can sit on opposite sides of a process crash.

## 9. Java pseudocode for local decisions and auditing

The example below accepts an export command, evaluates permissions, and persists outcomes within one database. Tenant and actor are already authenticated prior to entry. The model uses a tenant-level authorization coordination lock; paths modifying decision-affecting data must adhere to the same protocol or an equivalent versioning mechanism.

This is pseudocode illustrating business boundaries, not a complete Java class:

```java
@Transactional
public ExportStartResult decideAndAccept(
        VerifiedContext ctx, ExportCommand command) {

    authorizationGuard.lockTenant(ctx.tenantId());

    var facts = evidence.captureWithinTenant(ctx, command);
    // Includes grant, membership, seat, resource, and policy versions.
    // Missing or insufficient facts are also structured inputs.
    var candidate = policy.evaluate(
        facts, command.action(), clock.instant()
    );
    var fingerprint = fingerprints.forCanonicalCommand(ctx, command);
    var decisionId = ids.newDecisionId();

    if (!candidate.isAllow()) {
        var result = ExportStartResult.blocked(candidate.outcome());
        decisionAudit.append(
            decisionId, ctx, command, facts, candidate,
            "REQUEST_BLOCKED", null
        );
        auditOutbox.appendDecisionRecorded(decisionId);
        return result; // Do not throw to avoid rolling back denial audit.
    }

    var existing = operations.findByKeyForUpdate(
        ctx.tenantId(), ctx.actorId(), command.idempotencyKey()
    );

    if (existing.isPresent()) {
        if (!existing.get().matches(fingerprint)) {
            decisionAudit.appendConflict(
                decisionId, ctx, command, facts, existing.get().id()
            );
            auditOutbox.appendDecisionRecorded(decisionId);
            return ExportStartResult.conflict();
        }

        access.requireCanReadOperation(ctx, existing.get());
        decisionAudit.append(
            decisionId, ctx, command, facts, candidate,
            "EXISTING_OPERATION_RETURNED", existing.get().id()
        );
        auditOutbox.appendDecisionRecorded(decisionId);
        return ExportStartResult.existing(existing.get());
    }

    var operationId = ids.newOperationId();
    var reservation = quotas.tryReserveForUpdate(
        candidate.budgetId(), candidate.quotaWindow(),
        operationId, command.validatedRowLimit()
    );

    if (reservation.isEmpty()) {
        decisionAudit.appendQuotaDenied(
            decisionId, ctx, command, facts, candidate
        );
        auditOutbox.appendDecisionRecorded(decisionId);
        return ExportStartResult.denied("QUOTA_EXCEEDED");
    }

    var operation = operations.createPending(
        operationId, ctx, command, fingerprint,
        candidate.scopeBinding(), decisionId, reservation.get()
    );

    decisionAudit.appendAccepted(
        decisionId, ctx, command, facts, candidate, operation
    );
    auditOutbox.appendDecisionRecorded(decisionId);
    executionOutbox.appendExportRequested(operation.id());

    return ExportStartResult.accepted(operation);
}
```

Assumptions required in production systems:

- Returned results are mapped to HTTP responses only after the transaction commits cleanly.
- `candidate` is not yet a finalized acceptance decision. Audit writers record final checkpoint outcomes; quota-exhausted branches must show entitlement matched yet budget constraints blocked the command.
- `facts` capture used versions and facts, not merely IDs pointing to freely mutable rows.
- Conditional updates and unique constraints protect idempotency, reservations, and operation links. Doing `find` before `create` does not by itself prevent contention.
- Permission to view old operations is still checked. If this branch denies, route the outcome through the same structured audit mechanism rather than letting an unhandled exception lose evidence.
- Never write raw tokens, full report contents, or unconstrained request bodies into `decisionAudit`.
- Outbox publishes only after commit. Consumers receiving duplicate events do not mint new decisions.
- Example code covers only the acceptance checkpoint. Workers must create decisions at their own checkpoints per policy.

If internal error exceptions trigger rollback, an outer layer can record an aborted-processing event via a separate path. It must never edit a committed event to pretend it rolled back, or vice versa.

## 10. Retries, idempotency, and decision chains in background tasks

### 10.1. Each identifier has one job

| Identifier | Meaning | What not to do |
| --- | --- | --- |
| `request_id` | A single entry into the system | Use as the unique intent ID across all retries |
| `operation_id` | Durable business intent | Mint a new one simply because a worker re-received a message |
| `decision_id` | One evaluation with specific inputs | Reuse the ID when re-evaluating with new facts |
| `event_id` | One formed audit event | Change the ID on each replay of the same event |
| `delivery_attempt_id` | One transport attempt if tracking is needed | Treat every delivery attempt as a new decision |

The same operation can legitimately have multiple decisions: at acceptance, before execution, before publishing, and on download. The same decision can be transported multiple times to the audit store, yet remains one source event.

An HTTP retry may need to check current permissions before returning an old operation. If actually re-evaluating, write a new decision with outcome `EXISTING_OPERATION_RETURNED` or the corresponding blocked outcome; never record that the operation was just newly created again.

### 10.2. Binding decisions to intents and checkpoints

Never let a worker accept any `decision_id` with `ALLOW` and use it for anything. Verify it relates to the exact operation, resource, subject, action, and checkpoint.

An acceptance-time allow decision is not a decision allowing file publication three hours later. A decision permitting a 200-row export also does not allow the worker to change filters and export the whole tenant.

Queue messages should reference the durable operation. Workers read bindings from server sources, create new evaluations if policy demands, and link prior decisions via appropriate relational fields.

### 10.3. Do not use event arrival time as total business ordering

In distributed systems, events can reach the audit store out of order. A completion event may arrive before an acceptance event due to transport lag.

Separate `evaluated_at`, `recorded_at`, effective time, and `ingested_at`. Use source versions, per-operation sequences, or causal links to assemble chains. Clocks of two services do not create a strict total order merely by storing UTC timestamps.

A sequence field is meaningful only when its scope and issuer are known. Per-operation sequences do not prove system-wide ordering; sequences in the receiving store indicate only ingestion order.

### 10.4. Linking to external effects

If a worker creates files in object storage or another service provisions access, local transactions do not cover those external systems. Audits need to link committed commands, external execution identifiers, verified results, and publish-point decisions.

Timeouts mean unknown outcomes in many scenarios. Record `OUTCOME_UNKNOWN` or equivalent state when appropriate, keep reconciling under the same identifier, and never assume "no effect occurred" to spawn a new operation.

For files, intermediate contents must stay private until a valid publish decision occurs. An audit saying "not published" offers zero protection if a public URL was already emitted beforehand.

## 11. Protecting audit integrity and access permissions

### 11.1. Append-only requires layered enforcement

Application design can permit only appending events, disallowing updates or deletes via regular APIs. Application writer accounts should be appropriately restricted and separated from audit data administration privileges.

However, calling a table append-only does not stop database administrators from altering data. Higher assurance may require storage with immutability protections, separation of admin domains, independent replicas, and tamper-detection capabilities.

Digests, hash chains, or signatures help detect content tampering if generation, keys, and verification anchors are protected. They do not prove input data was truthful, stop an authorized signing service from writing false evidence, or automatically detect omitted trailing events.

Detecting truncation of an event chain requires verification checkpoints or replicas outside the control of parties able to edit the chain. Never store both the chain and all verification proofs in one arbitrarily editable place and claim absolute tamper-proofing.

### 11.2. Event emitters must be verified

The audit store must not trust `actor_id`, `tenant_id`, or `decision = ALLOW` merely because JSON syntax is valid. Authenticate emitting services, restrict event types they may emit, and retain event provenance.

Request-derived inputs such as self-reported reasons or target IDs need length limits and safe handling. Use structured data fields rather than concatenating unchecked strings into log lines, preventing event-format spoofing or line injection.

### 11.3. Reading audits also requires object-level authorization

Audits often contain user identifiers, resources, group relationships, and usage details. Support staff for one tenant do not automatically get permission to search all tenants or all billing and license histories.

Search, audit export, snapshot viewing, and event-link traversal must all enforce consistent scope checks. Do not filter only the main list while letting another endpoint open any arbitrary `event_id`.

For special investigation roles, define scope, purpose, expiration, and appropriate access trails. Audit-read privileges must not automatically permit editing grants or overriding business outcomes.

## 12. Retaining useful evidence without over-collecting

There is no need to store report contents, full personal profiles, or authentication secrets to prove an entitlement decision. Favor stable identifiers, attributes genuinely participating in decisions, and minimal appropriate snapshots.

Never log into audits:

```text
raw access tokens or refresh tokens
passwords and secret keys
entire file contents just to prove export permissions
payment instrument details unnecessary for the decision
unbounded client-supplied request bodies
```

If using encrypted identifiers or pseudonyms, lookup mechanisms must remain controlled so authorized investigators can still investigate. Simply hashing predictable data does not automatically anonymize it.

Retention periods must match investigative goals and real system needs. Policies, snapshots, identifier mappings, and events need compatible lifecycles; keeping events for ten years while deleting evidence after one day degrades explainability.

Never alter old events to insert a new interpretation without leaving a trace. Append correction or supplemental events referencing the original event and stating who did it, why, and what was clarified.

## 13. Preventing event loss and reconciling completeness

### 13.1. Outbox provides durability, not automatic exactly-once processing

In a local model, the outbox commits alongside the audit event and operation. A forwarder may send multiple times; the receiving store must deduplicate by source event ID within the appropriate source scope.

If a consumer persists an event and disconnects before acknowledging, re-deliveries must resolve to that same event. Never generate a new event ID just to dodge unique errors, or decision metrics will be inflated.

Monitor pending backlogs, retry counts, lag, and dead-lettered events. An outbox row existing does not mean investigators can already see it in the central store.

### 13.2. Bidirectional reconciliation

Check relationships like:

```text
Accepted operation
  → has a matching committed acceptance decision
  → has matching scope binding and quota reservation if needed

Published effect
  → has a valid decision at the publish checkpoint
  → links to the exact operation and execution data

Decision with outcome COMMAND_ACCEPTED
  → locates a matching operation

Local audit event
  → delivered to central store or in clear pending/failed state
```

An event missing from the central store may mean delivery lag rather than never created. Conversely, having an outbox row with wrong source data is still not a valid audit. Reconciliation must separate these layers.

Do not reconcile only `ALLOW` events. Dropping many denial events can hide ID enumeration, scope probing, or quota attacks. Because there is no successful operation to cross-check against, monitor denial write paths and independent ingress signals appropriately.

### 13.3. Prevent audits from being overwhelmed by arbitrary inputs

Abusers can flood invalid requests to fill audit storage or cause resource contention. Bound event sizes, rate-limit at appropriate points, allocate resources, and track latency.

Never silently sample mandatory decision events while claiming complete retention. Diagnostic logs or traffic signals may be sampled under a separate policy, yet must stay distinct from business evidence required for every decision.

Metrics should not use arbitrary values like raw client-sent `resource_id` as unbounded labels. Keep granular details in controlled events and use appropriate aggregate dimensions to spot trends.

## 14. Testing audits with attack and failure scenarios

Tests must inspect source records, transport, and links to effects, rather than merely checking whether a log line appeared.

| Scenario | Setup | Evidence required |
| --- | --- | --- |
| Normal allow | U17 exports R8 under G21 scope | Exact tenant, actor, grant version, policy, operation, and quota |
| Out of scope | Switch R8 to a P2 report | `DENY` with matching grounds; no effect created or out-of-scope resource leaked |
| Spoofed tenant | Send tenant B while having rights only in A | Tenant B not recorded as verified context |
| Spoofed entitlement data | Send `isPremium=true` or self-declared grant version | Facts determined from server sources; self-declared inputs never become trusted evidence |
| Revoked after acceptance | D301 allows then G21 revoked before worker runs | New D302 linked to same operation citing changed facts |
| Policy source failure | Make entitlement source unreachable | Distinguishes `INDETERMINATE` from confirmed missing entitlement |
| Audit write failure | Inject audit write failure in acceptance transaction | Does not commit effects needing mandatory audit; does not report write success |
| Denial with rollback | Execute blocked service branch | Denial event persists per design, not lost to exceptions |
| Failure after allow evaluation | Inject failure before operation commit | No finalized event claiming successful acceptance |
| HTTP retry | Same key and payload after timeout | Same operation; audit accurately says old result returned or re-evaluated |
| Changed payload same key | Change report or row limit | Conflict outcome; old decision not used for new intent |
| Outbox replay | Send same event multiple times | One source event in receiving store; no inflated decision counts |
| Genuine re-evaluation | Use new policy or facts for same operation | New decision ID with clear versions and links |
| Out-of-order events | Deliver completion before acceptance | Correlates by links rather than concluding solely from arrival order |
| Audit data leak | Tenant A user opens tenant B event | Blocked across list, detail, snapshot, and export APIs |
| Evidence tampering | Alter snapshot or event in test environment | Verification catches tampering within designed guarantees |
| Log injection | Send reason field with newlines resembling an event | Input bounded and structured; no forged event created |
| Reading after grant edits | Edit G21 then investigate D301 | Version or snapshot at decision time remains retrievable |
| Expired evidence | Simulate deleted snapshot | Tool states limits rather than claiming full replay |

### 14.1. Testing concurrency and commit points

For revocation racing with command acceptance, use independent transactions and synchronization barriers. Test both orders:

- Revocation commits first: acceptance decision must use the right version and disallow relying on stale sources beyond freshness policy.
- Acceptance commits first: audit preserves exact allowed version; subsequent checkpoints evaluate against new state if policy requires.

Simultaneously verify that operation, local audit, reservation, and outbox either all appear or all disappear after commit or rollback. A test checking only that code called `audit.append()` does not prove this durability.

### 14.2. Recovery testing

Kill processes at these points: after commit yet before outbox emission, after consumer persistence yet before acknowledgment, and after external effects yet before recording outcome. After recovery, preserve the same identifiers, avoid duplicating decisions, and represent indeterminate outcomes accurately.

Run reconciliation queries to find operations lacking decisions, accepted decisions lacking operations, or effects lacking matching checkpoints. Such checks complement per-endpoint tests and uncover paths that forgot auditing.

## 15. Design self-review

1. Does an `ALLOW` record mean permitted, accepted, or completed, and are those meanings ever conflated?
2. Can true actor, beneficiary, tenant, action, and resource be determined without trusting self-declared inputs?
3. Can policies and facts be retrieved at the exact versions used, or does only current state remain?
4. Do denial branches accidentally roll back evidence?
5. If mandatory auditing fails to write, does the system still produce protected effects?
6. On retries, which IDs stay fixed for old events and which IDs change for new evaluations?
7. Is there an end-to-end verification chain from operation to decision, effect, and reconciliation?
8. Are audit readers properly restricted by tenant, data sensitivity, and access purpose?

Entitlement decision auditing adds value when preserving the grounds of every decision and linking them to actual effects. A reliable design requires versioned evidence, clear outcome semantics, accurate commit boundaries, and recovery mechanisms that neither drop nor duplicate history.
