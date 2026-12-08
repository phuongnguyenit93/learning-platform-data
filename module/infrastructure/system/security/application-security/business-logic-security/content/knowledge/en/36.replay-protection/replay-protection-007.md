# Replay incident handling

## 1. What is a replay incident?

Replay occurs when a previously sent request, message, or proof is used again. Not every repeated submission is an attack: a client may retry after a timeout, a broker may redeliver a message, or an operator may replay a job. A **replay incident** must be handled when replaying exceeds acceptance limits, leaks data, or breaks business invariants.

In business logic security, the decisive question is not just "how many duplicate requests arrived", but "what additional effects did those requests create and what remains undetermined".

Running example: an approval allows issuing only one promotional voucher. The system receives 12 requests referencing the approval; after a failover, three vouchers exist instead of one. One voucher has been redeemed, and the remaining two are unused. The incident requires blocking further issuance, preserving traces, and handling the two erroneously generated vouchers without breaking valid transactions.

This lesson describes response at the application and business levels. It does not assume accounts were compromised or signing keys leaked: replayed valid requests can also exploit trace storage bugs, race conditions, or retry procedures.

## 2. Classifying signals before jumping to conclusions

| Signal | What could it be? | What to check next |
|---|---|---|
| Multiple requests with same key or nonce | Valid retry, buggy client, or intentional replay | Links to operation, state, and actual effects |
| Multiple requests yet one correct effect | Deduplication mechanism is working | Source of load spike, potential proof leak, and availability impact |
| Same nonce yet different content | Client bug, canonicalization bug, or payload tampering | Signature binding, fingerprint, and operation scope |
| Multiple nonces for same single-use approval | Bypassed business constraint or caller trying repeatedly | Operation ledger and limits by `approval_id` |
| One request yet multiple effects | Worker re-run, duplicate callback, or coordination bug | Execution schedule, leases, checkpoints, and external services |
| Expired request still accepted | Time-check bug or path bypassing validation | Time source, authenticated proof, and all related endpoints |
| No response yet effect exists | Connection drop after commit or unknown external effect | Durable state and reconciliation capability |

Do not conclude a user has malicious intent solely from retry counts. At the same time, do not dismiss an incident just because signatures are valid: a signature does not prove proof was used only once.

Separate two metrics: **submission count** and **effective effect count**. A system can receive thousands of duplicate requests while preserving invariants; conversely, just two requests are enough to cause unauthorized privilege grants or voucher issuance.

## 3. Locking down invariants, scope, and impact

### 3.1. Stating the violation in business terms

In the voucher-issuance example:

- Each approval allows at most one voucher issuance within the defined scope.
- Every voucher must belong to the approved tenant and target object.
- Retries must not increase voucher count or change the beneficiary.
- Remediation actions must not cancel a valid voucher or create duplicate compensating effects.
- Evidence of voucher issuance, redemption, and remediation must remain for reconciliation.

Explicitly writing down invariants prevents treating only symptoms. Blocking one nonce is insufficient if the caller can obtain a new nonce for the already-used approval.

### 3.2. Assessing by effect, not just request volume

| Factor | Assessment question |
|---|---|
| Authorization and data | Were extra permissions granted, results leaked, or cross-tenant access occurred? |
| Business effect | Were vouchers issued, points deducted, orders created, or states changed violating rules? |
| Ongoing exposure | Is the exploit path still open, queues still redelivering, or old workers still running? |
| Certainty | Is the effect confirmed, or do we only know an external call timed out? |
| Reversibility | Is the effect still unused, has it acquired dependencies, or did it reach external systems? |
| Breadth | One operation, one tenant, one endpoint, or multiple flows sharing the mechanism? |

Initial scope can be narrowed or expanded as evidence arrives. Record assumptions and data completeness; do not treat the first alert timestamp as proof that the incident only started then.

## 4. First actions: containing effects and preserving evidence

An application-level response sequence can include:

1. Record signals, timestamps, suspected violated invariants, and initial scope.
2. Identify paths creating effects and apply appropriate server-side blocks.
3. Preserve necessary evidence before cleanup, config changes, or restarts destroy data.
4. Separate operations confirmed succeeded, unexecuted, and unknown-outcome.
5. Assign technical investigation, business reconciliation, and recovery decisions.

Steps can run in parallel when ownership is clear. If effects are still occurring, do not wait for a complete investigation before blocking; simultaneously record applied controls to aid reconciliation.

### 4.1. Blocking along the effect-creation scope

You can pause confirmation of affected approvals, stop new issuance for an action type, pause a consumer group, or route sensitive actions to manual review. Blocking points must sit on authoritative write paths, not merely hiding UI buttons.

If a worker already picked up a job before blocking config changed, it may still continue. Check state and processing ownership at appropriate write boundaries while identifying in-flight external calls. Pausing acceptance does not recall requests already sent externally.

Keep authorized lookup paths open so clients and operators can determine outcomes. Blindly blocking all callbacks or endpoints can sever reconciliation channels and increase operations with unknown outcomes.

### 4.2. Actions that can worsen the incident

- Clearing the entire nonce cache to "clean state".
- Resetting all jobs to unrun and letting workers reprocess them.
- Changing idempotency keys to bypass duplicate errors without resolving old outcomes.
- Marking all timed-out requests as `FAILED` even though effects may have committed.
- Deleting vouchers or transaction records before saving evidence and checking dependencies.
- Restoring the entire database to an old backup without accounting for effects persisting elsewhere.

These actions can reopen consumed proofs, break investigation links, or create more duplicate effects.

## 5. Collecting sufficient evidence to reconstruct the effect chain

### 5.1. Linking requests to operations and effects

An investigation record typically needs these data groups:

| Group | Useful data |
|---|---|
| Request or event | Request ID, event ID, trusted source, receipt time, endpoint, nonce digest, fingerprint |
| Authorization context | Tenant, principal, target object, action type, approval ID, and related version |
| Acceptance and processing | Operation ID, state, revision, worker, lease/epoch, checkpoint |
| Local effects | Voucher or ledger ID, transaction/commit reference if available, current state |
| Cross-system effects | Outbox, inbox, delivery attempts, acknowledgments, receiver references, and lookup results |
| Infrastructure and changes | Failover, eviction, restarts, deployments, TTL changes, config edits, or key rotation |

Do not copy entire requests containing secrets into the case file. Keep minimal identifiers and evidence in appropriately access-controlled locations; protect tokens, sensitive nonces, and personal data.

If data must be kept longer than normal cleanup intervals for investigation, manage retention scope and duration per system procedure. Do not turn off all cleanup indefinitely without knowing storage growth and what data is retained.

### 5.2. Distinguishing log timestamps from business ordering

Clocks across machines can drift. A log line saying "started processing" does not prove commit succeeded, and an earlier log timestamp is not necessarily the first valid effect.

Prioritize durable links, revisions, states, and commit evidence when reconstructing order. Note time sources and uncertainty. Selecting the valid record must rely on approval and business chains rather than simply picking the row with the smallest timestamp.

### 5.3. Missing evidence is itself a finding

If the anti-replay store suffered eviction or was restored from an older backup, document that data completeness cannot be proven. "Absent from store" then does not mean "never executed".

Cross-check the operation ledger, business data, queues, and external references. When evidence remains insufficient, keep status as needing reconciliation or manual handling; do not infer a convenient outcome just to close the incident.

## 6. Scoping and reconciling before modifying data

### 6.1. Investigating across multiple identifier axes

Do not search only for rows with the same nonce. Cross-reference by:

- Nonce or request key within the authenticated scope.
- Operation ID and business intent identifier.
- Approval, beneficiary, and permitted quantity.
- External event or effect identifier.
- Tenant, deployment version, and processing locations sharing the same buggy mechanism.

This uncovers cases where an attacker changed nonces, message wrappers, or endpoints while still reusing the same approval. It also distinguishes two valid distinct intents that share similar content.

### 6.2. Building an effect-based reconciliation table

| Operation/intent | Authorized entitlement | Confirmed effects | Unknown effects | Interim decision |
|---|---|---|---|---|
| Approval A | One voucher for customer X | Three vouchers, one redeemed | None | Block further issuance; inspect remaining two vouchers |
| Approval B | One voucher for customer Y | One voucher | One external call timed out | Stop resending; query receiver |
| Approval C | One voucher for customer Z | No effect seen yet | No conclusive evidence | Inspect transactions, inbox/outbox, and acceptance state |

This table is illustrative. A "no effect seen yet" row is not yet eligible to re-run, especially when external services exist or post-recovery data is incomplete.

Read-only queries can identify candidates exceeding invariants. For example, in a model where each approval has `allowed_quantity` and active vouchers:

```sql
SELECT a.tenant_id, a.approval_id, a.allowed_quantity,
       COUNT(v.voucher_id) AS active_voucher_count
FROM approval a
JOIN voucher v
  ON v.tenant_id = a.tenant_id
 AND v.approval_id = a.approval_id
WHERE a.tenant_id = :authorized_tenant
  AND v.state IN ('ISSUED', 'REDEEMED')
GROUP BY a.tenant_id, a.approval_id, a.allowed_quantity
HAVING COUNT(v.voucher_id) > a.allowed_quantity;
```

This is illustrative SQL on a hypothetical schema. Use the exact definitions of "active" and permitted quantity in the actual system. Results are only an investigation list: do not automatically delete excess rows from an aggregate query, do not assume every table has a one-row-per-effect relationship, and do not ignore effects not yet synced locally.

### 6.3. Determining the potentially affected time range

The start point may be a buggy deployment, a reduced TTL, a failover that lost traces, or a newly opened API route. The end point is not when a patch ships if old workers, queues, or in-flight requests can still produce effects.

Track request receipt time, durable acceptance time, and effect creation time. An old message replayed after patching may still belong in the reconciliation scope.

## 7. Finding root cause along the control chain

| Control layer | Example root cause | Evidence to look for |
|---|---|---|
| Proof and scope | Signature fails to bind target object, audience, or action type | Authenticated content, canonicalization rules, and verification path |
| Time | Expired request still accepted, client-modifiable timestamp | Acceptance cutoffs, time source, tolerance configuration |
| Trace storage | Local memory used, cache lost data, or short TTL | Storage config, failover, eviction, and remaining records |
| Contention | Read-then-write nonce, two workers execute concurrently | Request schedule, unique constraints, transactions, and worker ownership |
| Commit boundary | Effect committed before writing trace | Operation ledger, commit state, and reproducible fault window |
| Business logic | One approval usable across multiple nonces | Relationship between approval, operations, and effects |
| Cross-system | Receiver forgot key, consumer lacks durable inbox | Deduplication contract, send schedule, and replay horizon |
| Operations | Replayed with new ID, state reset, or incomplete restore | Change history, manual actions, and recovery logs |

An incident can involve multiple combined causes. For example, a failover wiping cache only caused duplicate issuance because the business write path also lacked approval-level constraints. Patching failover without fixing the constraint leaves an abuse path via changing nonces.

If there is evidence that tokens, keys, or accounts were compromised, revoke or rotate them accordingly and check every path still accepting old proofs. However, key rotation does not delete committed effects and does not stop already-accepted commands. It is part of handling a compromised trust model, not a replacement for reconciliation.

## 8. Managing response state and undetermined outcomes

Two separate state layers can be used:

- **Incident state:** containing, reconciling, remediating, monitoring, or closed per criteria.
- **Per-operation/effect state:** confirmed succeeded, confirmed no effect, unknown outcome, needs compensation, compensated, or needs manual handling.

Do not alter business states in bulk merely to make an incident tracker look complete.

```mermaid
flowchart TD
    A[Suspected replayed operation] --> B{Sufficient outcome evidence?}
    B -->|No| C[Reconcile, do not blindly re-run]
    B -->|Yes| D{Valid effect?}
    D -->|Yes| E[Keep outcome, block duplicate execution]
    D -->|No| F{Safe to compensate?}
    F -->|Yes| G[Compensate with identity and condition checks]
    F -->|No| H[Manual handling, keep scope blocked]
    G --> I[Verify and record evidence]
```

A timeout is not proof of no effect. If the external system supports lookup by original reference, use that capability before deciding to resend. If reliable lookup is impossible, preserve the unknown outcome and appropriate handling workflow; do not invent a new key to hunt for a success response.

Final status must reflect what was verified. "Blocked new issuance" does not mean "fixed all erroneous vouchers". "Compensated locally" also does not mean "all external systems completed compensation".

## 9. Remediating via controlled compensating operations

### 9.1. Determining which effects to keep and which to fix

With three vouchers from one approval, verify the valid issuance chain, beneficiary, and usage. Do not default to keeping the smallest ID or cancelling the most recently created voucher based purely on timestamp.

If two excess vouchers are unused, unreserved, and have no blocking dependencies, business policy may allow invalidating them. If an excess voucher has already been redeemed, deleting the voucher does not automatically reverse the order or received benefit. Evaluate related adjustments and obtain approvals per business procedure.

If replay granted permissions, revocation must check whether current permissions still have another valid grant source. Do not restore a raw old user record and accidentally strip permissions validly granted later.

### 9.2. Every remediation action also needs deduplication

A remediation record can include:

```text
incident_id
original_operation_id
original_effect_id
compensation_operation_id
compensation_kind
expected_revision
approval_reference
state
result_reference
```

Duplicate-compensation constraints must anchor on the original effect and compensation semantics. Making only `(incident_id, original_effect_id)` unique may be insufficient if the same effect appears in two different incident records. The model must prevent an effect from being reversed multiple times outside business conditions, while permitting distinct adjustment types if genuinely valid.

Conceptual flow for local data:

```text
begin transaction
    check remediation permissions and approvals
    establish compensating operation by original effect identifier
    check current state, revision, and dependencies
    apply permitted business changes
    record compensation evidence and outbox if needed
commit
```

If revision or state has changed, stop the conflicting item for re-evaluation. Do not drop check conditions to force the operation through. If running in batches, save checkpoints and per-item results so retries do not reverse the same effect twice.

### 9.3. Preserving traces instead of rewriting history to hide bugs

Invalidating vouchers, posting adjustment ledger entries, or revoking a permission should leave links back to the original effect and handling decision. Do not delete duplicate issuance traces just so final row counts match expectations.

Post-commit compensation is a new business operation. It may emit events or affect other systems. When external sends are needed, write durable send intents and handle duplicate deliveries, out-of-order arrivals, or unknown outcomes. Local transaction rollback does not recall a notification or action already processed externally.

## 10. Retrying and replaying work during recovery

The goal is completing only missing work, not re-running everything that passed through the buggy path.

| Work category | Recovery approach |
|---|---|
| Already has valid outcome | Keep outcome; update or restore anti-replay linkage from trusted evidence if needed |
| Confirmed no effect | May continue per state machine, permissions, and still-valid conditions |
| Unknown outcome | Reconcile first; do not create a new identifier to retry |
| Erroneous effect | Remediate per specific effect and check dependencies |
| Duplicate message of already-processed effect | Consumer recognizes via inbox or operation ledger, does not re-execute |
| Expired intent never accepted | Reject or require new intent creation flow, do not extend by editing timestamps |

Preserve original intent and effect identifiers across transmissions. If a replay tool forces creating a new message ID, it must still carry the necessary business reference so the system recognizes the old effect.

Before reopening a batch, run read-only reconciliation to preview lists and per-category decisions. Then process a small scope under observation, verify outcomes, and scale up gradually. Do not use ID swapping or deleting completion states as a recovery mechanism.

A command validly accepted before proof expired may continue processing if the contract allows. Rely on durable acceptance evidence and business execution conditions, rather than treating expired proof as still fresh or reusing it for another intent.

## 11. Reopening criteria and post-patch verification

A successfully deployed patch does not prove the replay path is closed. Inspect acceptance points, effect-creation sites, old workers, queue paths, and external systems within scope.

Reopening criteria should tie to concrete evidence:

- Atomic arbitration points are active on every path permitted to accept the same proof type.
- Constraints by approval or business intent cannot be bypassed merely with a new nonce or key.
- Remaining write paths do not rely on incomplete caches to conclude an action never happened.
- Acceptance windows and trace retention periods have been verified compatible.
- In-flight, lease-expired, or unknown-outcome jobs have safe continuation/reconciliation paths.
- Data still needed for investigation and recovery is protected from cleanup deletion.
- Tests covering incident triggers and related concurrent schedules produce expected outcomes.

You do not always have to wait for every business adjustment to finish before reopening all features if the remainder is isolated and has clear handling decisions. However, distinguish scope safe to operate from effects still pending resolution; do not declare the entire incident resolved simply because new requests no longer duplicate.

You can reopen incrementally by tenant, action type, or worker group matching existing controls. Early on, monitor effects per intent, conflict errors, unknown outcomes, and queue rates. Blocked replay counts may rise after a patch; that does not by itself prove the system is still creating wrong effects.

If rolling back a patch due to a new bug, the rollback plan must preserve corresponding business blocks. Do not restore the vulnerable path verbatim and treat deployment rollback as returning the system to a safe state.

## 12. Walkthrough: three vouchers for one approval

### 12.1. Signals and containment

An alert detects three vouchers linked to one approval that permits only one voucher. Logs show 12 repeated requests, yet the decisive data is three active voucher-issuance effects.

Operations temporarily blocks new issuance through the affected approval type on the write path. Lookup paths remain operational per authorization. Related consumers are halted in a controlled manner while in-flight external calls are identified. Traces and operation ledgers are preserved before cleanup continues.

### 12.2. Reconciliation and root cause

Investigation confirms voucher A belongs to the valid original operation and has been redeemed. Vouchers B and C arose from the same intent being re-accepted after cache data loss; both are unused, with no reservations or dependencies blocking invalidation per policy. Because the write path lacked approval-level constraints, cache misses led to new issuances.

If the state of B or C were unconfirmed, they would have to remain in the reconciliation group. This example proceeds to compensation only after conditions are verified.

### 12.3. Remediation

An approved plan keeps voucher A and invalidates B and C via two identified compensating operations checking state and revision. Each outcome is recorded alongside local changes. Events needing sync are placed in the outbox and monitored until sufficiently reliable outcomes arrive.

If the remediation tool stops after B commits, re-running must recognize B is already remediated and continue only with the missing part. Do not invalidate A to arbitrarily bring the count down to one.

### 12.4. Reopening and verification

The patch adds a durable arbitration point and a constraint for the approved intent, rather than merely extending cache TTL. Tests for concurrency, cache misses, post-commit crashes, and queue replays confirm no extra vouchers are created.

After verifying impact scope, sync state, and reopening criteria, the system reopens in controlled stages. The incident file preserves links from the approval to A, B, C, and the compensating operations; data is not deleted to erase traces.

## 13. Documentation and coordination

A useful incident record separates known facts from hypotheses and undetermined items. A template can be used:

```text
Incident ID:
Owner and decision scope:
Violated or suspected violated invariant:
Potentially affected tenants/workflows/timeframe:

Confirmed evidence:
Hypotheses under investigation:
Missing data or undetermined outcomes:

Containment controls, start time, and effective scope:
In-flight jobs or external calls still requiring monitoring:
List of operations/effects requiring reconciliation:
Remediation plan, identifiers, and approvals:

Reopening criteria:
Incident closure criteria:
Preventive action items, owners, and completion evidence:
```

Communications to stakeholders should describe which features are affected, what is confirmed, and actions required per their role. Do not include nonces, tokens, personal data, or out-of-scope object details in notifications.

If users must avoid retries or use lookup paths, instructions must be specific and match API behavior. Do not advise "change the key and retry" while the original outcome is unknown. Avoid promising all effects are restored before reconciliation across related systems is complete.

## 14. Testing incident response and recovery

Tests must target more than the replay blocker. Verify whether tools, procedures, and remediation actions preserve invariants under subsequent failures.

| Drill scenario | Outcome to verify |
|---|---|
| Valid retry after lost response | Not treated as new effect; authorized caller can look up outcome |
| Two concurrent requests using same approval | Only permitted number of effects appear, regardless of identical or distinct nonces |
| Cache loses records after failover | Authoritative source still blocks duplicate effects |
| Request times out after commit | Not reset to unrun or retried under a new key |
| Anti-replay store unreachable | Errors not treated as cache misses allowing unprotected sensitive actions |
| Trigger containment while worker is running | Accurately identifies jobs still able to commit and calls already sent |
| Lease expires while old worker is still alive | Two principals cannot both write effects violating protocol |
| Replay dead-letter message with new wrapper | Original business identity still blocks duplicate execution |
| Receiver anti-replay expired | Recovery switches to lookup/reconciliation instead of blind resend |
| Re-run same compensation plan | Does not compensate an effect twice |
| Two incident records target same effect | Constraint on original effect still blocks duplicate reversal |
| Data changes during remediation | Revision/state conditions block overwriting newer changes |
| Excess voucher already has dependencies | Not deleted or invalidated against rules; routed to business decision |
| Cleanup runs during investigation | Required evidence remains preserved within defined scope |
| Account has permissions revoked | Cannot read old results or perform unauthorized remediation |
| Restore old data backup | Persisting external effects are reconciled, not automatically bulk-replayed |
| Partial reopen reveals new bug | Can re-contain needed scope while preserving traces and progress |

Confirmation indicators include active effect counts per intent, dependent data, compensation state, inbox/outbox, and evidence from external systems. Also inspect intermediate states if users can still consume affected resources during remediation.

Do not run load tests or replay requests with real effects outside controlled scopes solely to prove a bug exists. Drill environments need appropriate data and limits; reconciliation on live systems prioritizes read-only queries and authorized remediation actions.

## 15. Post-incident review by invariants and failure windows

Post-incident reports should answer:

- Which proof was reused and which invariant was actually broken?
- Which point accepted an extra operation or created an extra effect?
- Why did business constraints fail to stop it even when nonce traces were lost?
- Which gaps between recording traces, committing, emitting messages, and acknowledging contributed?
- How did TTL, failover, multi-region setup, or operational actions alter guarantees?
- Did alerts distinguish repeated requests from duplicate effects?
- Did remediation tools carry identifiers, authorization checks, and crash-resumability?
- Were other paths sharing the same mechanism checked within the defined scope?

Preventive action items must have verifiable outcomes. Examples: adding intent-level constraints, coupling traces with durable commands, preserving unknown-outcome states, testing post-commit crashes, and fixing replay tools not to drop business identifiers.

"Training everyone not to retry" does not replace retry-safe mechanisms. "Increasing TTL" also does not fix non-atomic arbitration, wrong namespaces, or missing business constraints.

## 16. Closure checklist

Before concluding completion, answer clearly:

- Have erroneous effect-creation paths been blocked or fixed at authoritative locations?
- To what extent is scope determined, what data is missing, and how are unknowns assigned for handling?
- Are valid effects preserved based on evidence, rather than arbitrarily picked from duplicate records?
- Are all compensations complete or are remaining items assigned clear handling decisions and states?
- Can external systems, queues, or old workers still create extra effects?
- Do retries and replay tools preserve identifiers, authorization, and business conditions?
- Are investigation evidence, change history, and remediation results protected?
- Are reopening criteria, monitoring, and owners for remaining items clear?

Replay incident handling must move from evidence of effects to business decisions. Early containment, preserving undetermined states, identified remediation, and verifying every effect-creating boundary keep recovery from becoming a new source of replay.
