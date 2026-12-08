# Threshold change audit

## 1. Changing a single number can neutralize an entire workflow

A system specifies that disbursements up to 50 million VND require one independent approver; larger disbursements require two independent approvers. An administrator raises the threshold to 500 million, lets a 300 million disbursement pass with only one approver, and then restores the threshold back to 50 million. When inspecting the current configuration, everything looks normal. If history records only "configuration updated", it is very hard to prove which rule changed and which transactions benefited.

**Threshold change audit** is recording, protecting, and reconciling evidence of approval-threshold changes: who proposed, who approved, which values changed, which scopes were affected, when it took effect, and which business decisions used that version.

In business logic security, approval thresholds are part of the decision-authorization policy. They are not merely UI parameters. Anyone able to alter thresholds can indirectly change required headcounts, approval routes, or others' authority limits.

This lesson uses a disbursement approver-count policy by value as its example. Similar principles apply to refund limits, self-approved discount caps, internal credit limits, and management-escalation milestones. Monetary values in examples illustrate system rules only.

> Auditing records and helps detect changes; it does not by itself prevent unauthorized changes. Audit must be combined with object-level authorization, separation of duties, policy versioning, state machines, and atomic transactions.

## 2. Defining the exact meaning of a threshold

### 2.1. Field names must express the rule

The name `limit` is too ambiguous: is it the maximum an approver may sign, or the boundary above which an extra approver is required? The example uses `singleApprovalLimit`:

```text
amount <= singleApprovalLimit:
    requires one independent approver

amount > singleApprovalLimit:
    requires two independent approvers

The disbursement creator cannot count as an independent approver.
Two accounts belonging to the same principal do not automatically form two independent approvers.
```

With a 50.000.000 VND threshold:

| Disbursement value | Approvers required under illustrative policy |
| --- | --- |
| 49.999.999 VND | One |
| 50.000.000 VND | One |
| 50.000.001 VND | Two |

Boundary inclusiveness is part of policy. Changing `<=` to `<`, changing currency, or changing storage unit can alter behavior even when the displayed digits look identical.

### 2.2. Audit policy structure, not just a numeric value

A threshold must be understood alongside its context:

| Attribute | Example | Why is it needed in audit? |
| --- | --- | --- |
| Tenant | Organization A | Prevents editing or reading another organization's policy |
| Policy target | Supplier disbursement | Distinguishes from refunds or discounts |
| Scope | Specific business unit | Same threshold may apply differently across scopes |
| Currency and unit | VND, integer in VND units | Avoids confusing 50M with 50K or wrong currency |
| Boundary operator | `amount <= limit` | Determines behavior at exact threshold |
| Approval requirement | One or two independent people | Shows actual control impact |
| Effectivity and status | Activated version | Distinguishes drafts from active rules in use |
| Inheritance rules | Tenant default or unit override | One change may affect many child objects |

Do not store money as binary floating-point numbers and compare or hash display strings. Use an exact representation: integers with a defined unit, or decimals with explicit scale and rounding rules. For multiple currencies, conversions must use system-controlled rate sources and versions if policy converts; never trust client-supplied converted amounts.

Changing scope from "purchasing department" to "entire tenant" can carry higher risk than nudging a number slightly. Therefore, approved and audited content must cover the entire decision-affecting configuration.

## 3. Threat model for threshold changes

| Action | Gap exploited | Trail or control needed |
| --- | --- | --- |
| Raise threshold, approve payout, restore | Inspecting only final configuration | Immutable version chain and linking decisions to versions |
| Proposer self-approves change | Overly broad admin privileges | Separation of duties and independent principal matching |
| Edit content after approval | Approval bound only to proposal ID | Bind approvals to exact revision and canonical content |
| Two admins edit from one old version | Missing base-version check | Concurrency control and forced re-review when base changes |
| Direct database edit | Bypassing application API and audit | Restricted DB permissions, DB-layer evidence, independent reconciliation |
| Delete or edit audit after change | Audit shares config-edit privileges | Segregated permissions, backups, and protected copies |
| Use service account to hide initiator | Logs record only technical account | Record both `executor` and verified `initiator` |
| Forge reason or inject log lines | Unstructured string-concatenated audit | Schema-defined events, input validation, safe rendering |
| Backdate effective time | Conflating record time and effective time | Separate backdating permission, versioning, full audit |
| Replay activation command | Non-idempotent consumer | Idempotency and state-transition constraints |

Do not assume only external attackers pose risk. Users authorized to edit part of the configuration can still overreach scope, misuse delegated rights, or collude with another approver.

Auditing also does not by itself stop splitting disbursements to evade thresholds. Detecting splitting requires linking objects sharing purpose or subject per separate business rules. However, threshold change history helps distinguish splitting from deliberate changes to approval routing.

## 4. Invariants to protect

### 4.1. Content and permission invariants

```text
Only principals authorized for the exact tenant and scope may propose a change.

Configuration approvers must hold authority under current governance policy,
not under the new threshold they are being asked to approve.

If policy requires independence:
    the proposer cannot count among the approvers of that change;
    approvers must be independent principals per defined rules.

Approval is valid only for the exact content, revision, and base version.

An activated version is never mutated in place to alter history.
```

Disbursement approval authority and threshold-change approval authority are distinct permissions. Someone allowed to sign a 500M disbursement is not implicitly allowed to reconfigure the system so every 500M disbursement needs only one signature.

### 4.2. Recording and effect invariants

```text
Every successful activation produces durable audit evidence.

Policy version, current-version pointer, proposal state,
and activation audit are updated atomically at the authoritative source.

before must reflect the version actually being replaced;
after must match the exact new stored version.

One proposal must not activate multiple times due to retries or duplicate delivery.

Every critical business decision records the policy version used.
```

If audit is merely an async log sent post-commit, a change can succeed with zero evidence if the process dies before sending. Design must close that gap, not simply add a `logger.info()` call.

## 5. State machine of a threshold change proposal

Reference lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit locked content
    SUBMITTED --> APPROVED: Sufficient valid approvers
    SUBMITTED --> REJECTED: Rejected
    SUBMITTED --> CANCELLED: Cancelled per permission
    SUBMITTED --> EXPIRED: Review deadline elapsed
    SUBMITTED --> SUPERSEDED: Content or base version no longer valid
    APPROVED --> SCHEDULED: Awaiting effective schedule
    APPROVED --> ACTIVATED: Activate immediately
    APPROVED --> SUPERSEDED: Base version changed
    SCHEDULED --> ACTIVATED: Time reached and conditions met
    SCHEDULED --> CANCELLED: Cancel before effective time
    SCHEDULED --> SUPERSEDED: Activation conditions no longer hold
```

This simplified diagram focuses on core transitions. If post-approval expiration or approval revocation is needed, add explicit states and conditions; never flip an arbitrary flag outside the state machine.

While collecting multiple approvals, the proposal can remain `SUBMITTED`; each decision is stored separately. `APPROVED` occurs only when all conditions are met, not on the first click of agreement.

After submission for approval, freeze content. If amount, scope, effective time, or comparison rules change, create a new revision or proposal and re-evaluate related approvals. Never retain an "approved" mark on altered content.

`ACTIVATED` is a historical event. To restore an old threshold, create a new change referencing the old version and go through the corresponding workflow. Calling an operation "rollback" makes it no less a controlled change requiring full audit.

### 5.1. Change governance policy must be independent of data being edited

Suppose a proposal raises `singleApprovalLimit` from 50M to 500M. The headcount needed to approve that proposal must not be evaluated using the proposed 500M threshold, otherwise unapproved content dictates its own approval requirements.

An authoritative configuration-governance policy is needed: which roles may propose, how many independent approvers are required, which changes escalate, and when extra review applies. That governance policy itself must be protected if editable; never let one group arbitrarily lower controls for themselves.

## 6. What must an audit record answer?

### 6.1. Who, what, where, and under what authority?

| Data group | Illustrative fields | Requirements |
| --- | --- | --- |
| Event identity | `eventId`, `eventType`, `schemaVersion` | Server-generated, deduplicable |
| Scope | `tenantId`, `policyKey`, normalized scope | From permission-checked context |
| Lifecycle links | `proposalId`, `proposalRevision`, `baseVersion`, `newVersion` | Traceable from proposal to activation |
| Actor | `actorPrincipalId`, relevant roles | Never taken from arbitrary headers |
| On-behalf-of | `initiatorId`, `executorId`, proxy info | Distinguishes initiator from execution process |
| Content | `before`, `after`, typed diff | Reflects real persisted data, not just client payload |
| Authority | Approval IDs and governance policy version | Proves activation conditions were met |
| Timestamps | `recordedAt`, `requestedEffectiveAt`, `activatedAt` | Separates recording, schedule, and activation |
| Basis | Change ticket ID, reason, supporting doc | Supports review; does not replace authorization |
| Correlation | `requestId`, `operationId`, trace ref | Connects components without leaking secrets |

IP, device name, or user agent can aid investigation but never replace authenticated identity. Behind proxies, trust forwarding headers only from trusted proxy chains.

For scheduled activation jobs, `executorId` may be a scheduler account. Keep links to the verified proposer and approvers. Never pretend the scheduler granted business approval, and never log everything under a shared generic "admin" account.

### 6.2. Activation event example

This is an abbreviated illustrative schema, not exhaustive for every production system:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-activation-108",
  "eventType": "APPROVAL_THRESHOLD_ACTIVATED",
  "tenantId": "tenant-a",
  "policyKey": "supplier-payment:business-unit-1",
  "proposalId": "change-108",
  "proposalRevision": 2,
  "baseVersion": "policy-v42",
  "newVersion": "policy-v43",
  "initiatorId": "user-102",
  "executorId": "service-policy-activator",
  "approvalIds": ["approval-201", "approval-202"],
  "before": {
    "currency": "VND",
    "amountUnit": "VND",
    "singleApprovalLimit": 50000000,
    "comparison": "LESS_THAN_OR_EQUAL",
    "requiredAboveLimit": 2
  },
  "after": {
    "currency": "VND",
    "amountUnit": "VND",
    "singleApprovalLimit": 500000000,
    "comparison": "LESS_THAN_OR_EQUAL",
    "requiredAboveLimit": 2
  },
  "recordedAt": "2026-12-02T02:00:00Z",
  "activatedAt": "2026-12-02T02:00:00Z",
  "changeRequestRef": "CR-108",
  "reasonCode": "APPROVED_OPERATING_MODEL_CHANGE"
}
```

Approval IDs must reference evidence for the exact revision, content, and base version. A bare list of IDs is insufficient if approval records can be edited or belong to another proposal.

`before` is read from the currently authoritative version under concurrency protection; `after` is constructed from normalized and persisted new configuration. If the client sent `oldLimit=50000000`, that field is not proof that the old threshold was 50 million.

### 6.3. Record each event with exact semantics

Distinguish events such as `CHANGE_SUBMITTED`, `CHANGE_APPROVED`, `CHANGE_REJECTED`, `CHANGE_CANCELLED`, `CHANGE_ACTIVATED`, and `CHANGE_SUPERSEDED`. Inactive proposals must never appear in reports as applied changes.

Unauthorized attempts, base-version conflicts, or transaction errors also need observability, recording accurate failure outcomes. If a transaction rolls back, never emit an independent external `ACTIVATED` event claiming success. Failed attempts can be recorded via a separate mechanism with explicit failure status.

### 6.4. Canonicalized content and hashes

When approvals bind to a content hash, define canonicalization: field names, data types, currency units, scale, nulls, collection ordering, and every decision-affecting attribute. Never hash JSON in a way that depends arbitrarily on key order or display money formatting.

A hash detects mismatch between evaluated content and approved content. It does not prove the approver had permission or genuinely clicked approve. Binding evidence to identity requires reliable authentication and decision storage; if using signatures, protect keys and signing workflows as well.

Free-text reasons need length limits, structured storage, and safe rendering. Never concatenate directly into log lines vulnerable to newline or field injection. Avoid putting tokens, passwords, or unnecessary personal data in audits; internal thresholds themselves may require read-access controls.

## 7. Activation transaction: configuration and audit must travel together

### 7.1. Pattern prone to losing evidence

```java
// Unsafe: gap between configuration change and evidence recording.
policyRepository.updateThreshold(policyId, newLimit);
auditClient.send("threshold changed");
```

If the process crashes after the first statement, configuration changed without an audit record. Reversing order does not solve it: the audit may claim a change happened while the update failed.

Within the same data store, save the new version and activation audit in the same transaction. If audit must travel to an independent store, write an outbox record inside that transaction and relay post-commit.

### 7.2. Java processing sketch

Below is Java-style pseudocode focusing on transaction boundaries. Repositories, permission checks, and locking mechanisms must be implemented according to real infrastructure.

```java
ActivationResult activate(TrustedContext ctx, String proposalId) {
    requirePolicyActivationPermission(ctx);

    return transactions.execute(() -> {
        // Every path modifying the same policyKey follows this coordination order.
        ProposalRef ref = proposals.findOwnedReference(ctx.tenantId(), proposalId);
        PolicyHead head = policies.lockHead(ctx.tenantId(), ref.policyKey());
        Proposal proposal = proposals.lockOwned(ctx.tenantId(), proposalId);
        requireObjectPermission(ctx, proposal);

        if (proposal.isActivated()) {
            return proposal.savedActivationResult(); // Do not apply again.
        }

        requireActivatableState(proposal);
        requireSameBaseVersion(head.currentVersion(), proposal.baseVersion());
        requireApprovedExactContent(proposal);
        recheckGovernanceConditions(proposal, ctx);
        requireEffectiveTimeReached(proposal);

        PolicyVersion before = policies.readImmutable(head.currentVersion());
        PolicyConfig normalized = validateAndNormalize(proposal.approvedConfig());
        PolicyVersion after = policies.appendVersion(before, normalized, proposal);

        head.moveTo(after.id());
        proposal.markActivated(after.id());

        AuditEvent event = auditEvents.activation(ctx, proposal, before, after);
        auditRepository.append(event);
        outbox.appendAuditDelivery(event.id());

        return proposal.saveActivationResult(after.id(), event.id());
    });
}
```

Tenant and identity in `TrustedContext` must come from trusted sources. The initial reference must belong to the right tenant; the link between `proposal` and `policyKey` must be immutable after submission so it cannot shift during lock selection. `lock...` functions must operate across processes, not just within one JVM's memory.

Other activations, publications, schedule cancellations, and version edits must obey the same lock ordering or equivalent concurrency control. If using optimistic locking instead of locks, pointer updates require expected-version predicates, rolling back all related writes if the predicate fails.

Conditional update example:

```sql
UPDATE approval_policy_head
SET current_version_id = :new_version_id,
    revision = revision + 1
WHERE tenant_id = :trusted_tenant_id
  AND policy_key = :policy_key
  AND revision = :expected_revision;
```

The application must verify exactly one row was updated. If zero, never commit activation audits and new versions as if they became active policy. Storage of drafts or inactive versions must be clearly separated if supported.

### 7.3. If base version changed, do not auto-reapprove for approvers

Suppose P1 and P2 both build on V42. P1 activates to V43. When P2 runs, never simply swap `baseVersion` to V43 and proceed because "the new value is still valid." P2's approvers may have evaluated a different delta relative to V42.

Report a conflict or transition P2 to require re-review, recompute diff from the new base, and re-collect approvals per policy. Audit must show P2 was not activated rather than hiding that the base changed.

### 7.4. Idempotency covers activation effects

Retried commands or duplicate delivery events must return the saved activation result for the same proposal and revision without performing another threshold change. Same idempotency key with different content must be handled as a conflict.

If a proposal already activated V43 and the system later moved to V44, retrying the old proposal may return only V43's historical result and must never roll the current pointer back to V43. Read-access authorization is still checked before returning stored data.

## 8. Protecting audits from failures and tampering

### 8.1. Append-only is a rule enforced by permissions

A table named `audit_log` does not automatically become immutable. Runtime accounts should lack `UPDATE` or `DELETE` privileges on recorded events if their role only needs append. Operational and storage-admin privileges must be separated, restricted, and monitored.

Nevertheless, a superuser with full DB privileges can bypass application permissions. Consider independent audit replicas, privileged-account controls, tamper-resistant retention storage, and reconciliation. A trigger inside the same database adds a trail for direct edits, but is not tamper-proof against someone controlling both database and trigger.

### 8.2. Transactional outbox and at-least-once forwarding

```text
Source transaction:
    create policy version
    update current pointer
    transition proposal to ACTIVATED
    append source audit
    append outbox referencing event
COMMIT

Post-commit:
    relay forwards event to independent audit store
    receiver deduplicates by eventId
    relay may retry when outcome is unconfirmed
```

Do not promise "exactly once" merely because the relay retries. Assume delivery can duplicate and protect the receiver via stable event IDs. Monitor backlog, unforwarded event age, schema errors, and received event-count discrepancies.

If source audit write fails, the activation transaction must fail per the chosen invariant. If the independent store is temporarily unavailable while source audit and outbox are durable, operation may continue per operational policy. For stricter control, define when backlog or outage pauses policy changes rather than silently dropping audits.

### 8.3. Tamper detection differs from tamper prevention

Events can be hash-chained, protected checkpoints saved, or event batches signed to support tamper detection. However, if an actor can rewrite the entire chain and the verification anchor, a hash chain in the same store alone does not prove history was unaltered.

The value of such mechanisms depends on where anchors are stored, key protection, event ordering, and independent verification capability. In partitioned systems, define ordering per aggregate or partition; never infer a strict global order from timestamps across multiple machines.

Signatures or hashes prove certain properties of content and provenance under a trust model. They do not by themselves prove a change reason was legitimate, approvers did not collude, or the app logged every event faithfully.

### 8.4. Evidence must remain readable and joinable

Manage schema versions, retention, backups, and restore drills. Deleting a user record or renaming a role must not reduce history to an uninterpretable ID. Retain stable identifiers and necessary context snapshots per data policy while minimizing sensitive info.

Reading audits is also an object-level permission: an admin of tenant A must not implicitly see tenant B's threshold history and payouts. Exporting audit data should be logged and scope-limited as needed.

## 9. Linking policy changes to approval decisions

### 9.1. Configuration audit alone cannot determine business impact

An event showing a threshold rose to 500 million does not tell which disbursements used that threshold. At business decisions, store:

```text
businessObjectId and approved content revision
tenantId, policyKey
policyVersionId or set of versions actually participating in the decision
decisionAt
amount, currency, and routing attributes
required approver count and counted approver evidence
outcome, reason, and operationId
```

If rules involve unit inheritance, expense-type exceptions, or risk-governance layers, storing a single generic "tenant version" may be insufficient. Store references or snapshots needed to reconstruct the exact evaluated rules.

Never recompute history using current configuration. Nor infer approver counts by counting raw callback rows, since one person or event may appear multiple times. Evidence must bind to exact identity, role, content, and decision.

### 9.2. Pending requests when thresholds change

Specify clearly which version governs each stage:

| Option | Meaning | Control point |
| --- | --- | --- |
| Lock version at submission | Case follows rules attached on submit | Never allow creating empty shell records and swapping content to keep old routes |
| Evaluate current version at final decision | Final decision uses active policy | May require extra approvers or re-routing |
| Controlled migration | Cases transition under an approved change | Separate audit of scope and migrated cases |

No single option fits every domain. What matters is publishing and enforcing the choice, especially when new policy tightens controls or revokes permissions.

For example, suppose the system evaluates current policy at final decision. When the threshold drops from 500M to 50M, a 300M disbursement with only one approval must require a second approver if not yet finalized under that rule. Never merely update the version label and treat the case as satisfied.

Conversely, when thresholds rise, do not automatically mark all pending cases approved merely by reducing required signatures. Relaxing requirements or migrating cases must follow explicit, audited policy, especially for flagged or previously rejected cases.

If disbursement content changes after an approval, re-evaluate approval validity. Keeping the same `policyVersionId` does not protect against an amount rising from 40M to 300M after a signer approved.

### 9.3. Case: raise threshold then restore

| Illustrative time | Version or event |
| --- | --- |
| 09:00 | V42: threshold 50M VND |
| 09:05 | Proposal P108 activates V43: threshold 500M |
| 09:07 | Disbursement X, 300M, decision uses V43 and one approver |
| 09:10 | Proposal P109 activates V44: threshold back to 50M |
| 09:12 | Current config is V44; X still references V43 |

If V44 overwrote V42 or audit stored only the final value, the risk window is obscured. With a version chain, investigators can identify P108, P109, initiators, approvers, and every object that used V43.

Illustrative investigative query for a VND-only system:

```sql
SELECT business_object_id,
       object_revision,
       amount_vnd,
       required_approval_count,
       policy_version_id,
       decision_at
FROM approval_decision
WHERE tenant_id = :trusted_tenant_id
  AND policy_version_id = :suspect_policy_version_id
  AND decision_type = 'FINAL_APPROVAL';
```

Querying by version is superior to timestamp filtering alone, because clocks drift, events may be delayed in transit, and multiple policy scopes may operate concurrently. Timestamps remain essential for building timelines and anomaly checks.

A raise-and-revert sequence alone does not prove fraud; it may be a legitimate change or incident mitigation. Correlate authority, justification, approved content, and impacted objects. Audits produce evidence, not a substitute for contextual analysis.

## 10. Anomaly detection and controlled recovery

### 10.1. Signals to monitor

- Sharp threshold increases compared to prior levels, especially if reducing required approvers for many pending cases.
- Short-duration raise-and-revert sequences.
- Notable relationships among proposer, config approvers, and disbursement beneficiaries under control rules.
- Out-of-band changes lacking required references or using emergency privileges.
- Repeated proposals built on stale versions, attempts to edit approved content, or invalid activation attempts.
- Policy pointer referencing a version with no matching audit, or activation audit mismatching stored config.
- Gaps in independent audit store, overly delayed forwarding, or failing checkpoint verification.

When assessing increase magnitude, compare within the same currency, unit, and scope. Never compute ratios between numbers with different meanings. Zero old values or special thresholds need dedicated rules rather than dividing to produce undefined metrics.

Permitting changes during maintenance windows does not exempt them from auditing. An allowlisted reason code also does not automatically make a change safe. For high-risk changes, pre-activation controls remain primary; post-hoc alerts are a secondary layer.

### 10.2. When suspicious changes are detected

A response workflow can include:

1. Preserve related proposals, approvals, versions, audits, and events.
2. Restrict ability to create further changes or business effects per incident permissions and procedures.
3. Identify suspect versions and all objects that used them.
4. Create a justified corrective change rather than deleting old versions to hide tracks.
5. Review pending cases and realized effects; remediate according to each business flow's state machine.
6. Reconcile config, source audit, outbox, and independent audit store.

Restoring a numeric threshold does not reverse transferred funds or granted benefits. Compensation, cancellation, or supplemental approvals are separate business operations requiring their own permissions, idempotency, and evidence.

### 10.3. Emergency privileges are not untraceable shortcuts

If the system has an emergency mechanism, predefine scope, duration, identity, reason, and usage conditions. Skipping a normal step must be explicitly represented in evidence rather than fabricating a nonexistent approval.

Emergency privileges may carry mandatory post-hoc independent review per organizational policy. They must never permit deleting audits, altering history, or arbitrarily declaring any change valid. Expiration of emergency privileges does not auto-revert edited policies; if restoration is needed, it must be an explicit state transition or new change.

## 11. Testing logic attack scenarios

Do not check only whether the endpoint returns a success status code. Verify policy state, proposals, audits, and business effects across different event orderings.

| Scenario | Setup | What to assert |
| --- | --- | --- |
| Wrong tenant | Admin A submits proposal ID of B | Neither alters nor leaks B's data; proper error outcome |
| Self-approval | Maker uses own identity to approve | Not counted as an independent approver |
| Two accounts, same principal | One person uses two accounts to reach signature count | Does not multiply independent count if identity model detects relation |
| Insufficient config authority | Disbursement approver tries to approve threshold | Business authority does not translate into policy-governance authority |
| Edit after approval | Change amount, scope, or schedule of approved proposal | Old approvals do not apply to new content |
| Concurrent changes | P1 and P2 both base on V42, both activate | No lost updates; stale-base proposal forced into re-review |
| Activation retry | Send multiple commands for same proposal | One activation and stable historical result |
| Retry after newer version | P108 created V43, current is V44 | Retrying P108 never moves head back to V43 |
| Source audit failure | Force audit append failure | Config change without evidence does not commit |
| Independent store failure | Cut relay path post-commit | Source audit and outbox remain intact; backlog alert triggers |
| Duplicate delivery | Send same event multiple times | Receiver deduplicates without creating bogus changes |
| Direct DB edit | Perform via ops privilege in test environment | Monitoring and reconciliation detect out-of-band path |
| Raise then revert | Create higher V43, approve X, create restoring V44 | X still links to V43; change chain is queryable |
| Exactly at threshold | X equals threshold and one unit above | Approver count matches recorded boundary operator |
| Pending case | Lower threshold while X has one approver | X handled per published version rules |
| Authority revocation | Approver loses rights before activation | Handled per re-check policy; approval not assumed valid forever |
| Backdating | Client sends effective time in the past | Requires separate permission/flow; no silent backdating |
| Different currency/unit | Payload alters currency or scale | Not treated as same config merely because digits match |

For independent identities, tests must reflect real system capabilities. If the system sees only isolated accounts without a principal model, never claim protection against multi-account abuse by one person. Define trust boundaries and account-provisioning policies appropriately.

### 11.1. An end-to-end verifiable scenario

```text
Given:
    V42 has a 50M VND threshold
    threshold changes require two config approvers independent of maker
    P108 proposes a 500M threshold based on V42

When:
    maker submits P108 revision 1
    reviewer A approves revision 1
    maker tries to edit P108 to 800M
    reviewer B submits approval for revision 1 content
    system receives multiple activation commands, including duplicates

Then:
    cannot activate an 800M threshold using two approvals for 500M
    if a new revision was created, approvals are re-evaluated per policy
    audit distinguishes each revision's content and each operation's outcome
    retries neither multiply activations nor corrupt current pointer
```

Use barriers or ordering controls in integration tests to reproduce two competing activations. Running two requests sequentially does not prove protection against lost updates or `before` audit mismatches.

### 11.2. Reconciling via always-true relationships

Verify data invariants such as:

```text
Every activated version has a corresponding proposal and activation audit.
Audit.beforeVersion matches the version replaced at that activation.
Audit.afterVersion matches the new version's content.
Approvals reference the exact proposalRevision and approved content.
Every business decision references an existing policy.
Current pointer never points to a draft or unactivated version.
```

If bootstrap records or historical imports exist, define dedicated event types and reconciliation procedures; never let that exception become a way to legitimize un-sourced versions.

## 12. Misleading implementation assumptions

### "Having a before/after table is enough"

A table can be edited with the same config-edit permissions, written post-commit, or populated with a client-supplied `before`. Protect data provenance, atomicity, tamper resistance, and links to used versions.

### "We already have two signatures"

Two signatures must belong to authorized, policy-independent principals consenting to the exact same content. Two clicks by one person, two technical accounts sharing an owner, or approvals for an old revision do not satisfy that requirement.

### "Restoring the threshold fixes everything"

Current configuration governs only future decisions. Decisions made during the altered-threshold window still exist and need review. Restoration must preserve version history without erasing the exposure window.

### "Hashes make audits uneditable"

Hashes detect changes when paired with a trusted comparison anchor. They do not stop an actor with write access from rewriting both data and hashes. Design must state who controls storage, keys, and anchors.

### "Any change with the same number is identical"

The same 50 million while changing scope from one department to the whole organization, changing currency, flipping boundary operators, or altering required approver counts produces a different policy. Diffs must compare canonicalized configuration semantics.

If new content is genuinely unchanged after canonicalization, the system can return a no-change result per contract. Do not emit a "risky change activated" event solely because number formatting differed; meanwhile, distinguish attempts and outcomes clearly if monitoring requires it.

## 13. Applied exercise

Design a threshold-change mechanism for a multi-tenant disbursement system with these requirements:

1. Thresholds determine when one or two disbursement approvers are required.
2. Threshold changes require a proposer and independent configuration approvers.
3. Supports immediate activation, scheduled activation, and retries on lost responses.
4. Supports pending cases and an independent audit store that may temporarily lose connectivity.
5. Must support investigating a case where a threshold was raised, a disbursement approved, and the threshold reverted.

Provide the proposal and policy-version data model, audit schema, how approved content is locked, concurrent-activation prevention, version-application rules for pending cases, and how business decisions link to change history.

Then construct an event timeline: P1 and P2 both base on one version; P1 activates first; the audit relay disconnects; P2 retries later; a user tries altering the threshold in an already-approved payload. Indicate which operations commit, which require re-review, which evidence remains durable, and which predicates locate the exact affected disbursements.

## 14. Key takeaways

Approval thresholds are part of business-level authorization. Modifying thresholds can weaken controls without touching any individual disbursement directly, so it must be governed as a sensitive operation.

An effective audit mechanism binds the right principal, content, scope, version, and timestamp; persists changes atomically alongside evidence; protects trails against tampering; and links policy versions to affected decisions. That way, raising and restoring thresholds, command retries, or post-approval edits all leave verifiable relationships rather than an unexplainable log line.
