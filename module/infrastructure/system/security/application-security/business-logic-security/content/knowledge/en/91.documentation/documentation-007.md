# Rule change history

In the **Documentation** chapter of the business logic protection module, **rule change history** is a structured record of how a rule changed, why it changed, who had authority to approve it, which scope it applies to, and from which milestone. This history helps explain a past business decision without guessing from current code or configuration.

For business logic security, changing limits, object-level permissions, approval step counts, state machines, or idempotency semantics can all alter which actions are allowed. Without preserving history and links to execution decisions, developers struggle to distinguish a transaction valid under an old policy from an action that bypassed controls, or a policy change from an implementation bug.

This lesson uses a refund approver-count policy as a composite example. The timestamps, identifiers, thresholds, and versions below serve as illustrations; they are not mandatory policies for every financial system. Actual change decisions must be confirmed by an authorized business owner.

## 1. What questions must rule history answer?

### 1.1. From a changelog line to a reproducible decision

A line saying "strengthened refund controls" is insufficient. The record must answer:

- Which rule changed, and what were the prior and new versions?
- Where did mandatory content change; which conditions continue to apply?
- Which risk, business requirement, or discrepancy did the change address?
- Who proposed, who approved, and who/what mechanism activated it?
- What is the scope: which tenant, account type, currency, channel, or action?
- Which milestone selects the version: intent creation, approval, execution acceptance, or command dispatch?
- How do in-flight intents, old approvals, retries, and callbacks continue?
- Which release, config, schema, evidence, and tests support deployment?
- If stopping/rolling back is needed, how are conditions and data consequences handled?

Good history lets you trace from **a concrete action → applied rule version → version selection basis → approved content → corresponding implementation and evidence**.

### 1.2. Do not substitute for other history sources

| Source | Primary content | What cannot be inferred automatically |
|---|---|---|
| Rule catalog | Meaning and structure of rules across managed versions | Does not yet tell which version a real action actually used |
| Rule change history | Diff, rationale, authority, effectiveness, and transition rules | Does not prove every node enforced the exact version |
| Deployment history | Which software was deployed to which scope | Deploying supporting code does not mean the policy activated |
| Configuration history | How parameters/configs changed | A diff does not itself prove the change was authorized |
| Business audit | Subject, object, decision, and effect of a specific action | An `ALLOW` log does not prove the right or full rule was applied |
| Design decision records | Why a defense was chosen and trade-offs | Does not replace tests and operational evidence |

Link sources by identifiers and versions instead of copying a summary and losing the trace back to primary evidence.

## 2. Distinguishing business changes from implementation bug fixes

### 2.1. Different change types must be recorded differently

| Type | Example | What must be described |
|---|---|---|
| Policy change | Lowering two-approver threshold from above 50,000 to above 30,000 VND | New permitted behavior, effective milestone, scope, and transition |
| Rule addition | Requiring object-level permission for a new business operation | Purpose, action/resource, data sources, and enforcement paths |
| Implementation bug fix | Code checked only `APPROVED`, skipping snapshot binding that was already mandatory | Existing correct rule, fix release, and set of potentially violating actions |
| Technical change | Switching from row locks to conditional updates while preserving the same invariant | Evidence of unchanged semantics, concurrency tests, and transaction boundaries |
| Documentation clarification | Adding threshold-boundary examples without changing approved meaning | Clarified section and basis that no policy change occurred |
| Historical record correction | Adding a late-recorded activation event | Actual event timestamp, recording timestamp, and verification source |

Do not turn every bug into "the old rule allowed it." If policy already required approvals to match the amount yet code skipped it, wrong-amount transactions may have violated policy right then. The patch release is not the milestone when bad behavior first became forbidden.

Conversely, if a new threshold takes effect only starting today, do not retroactively use that threshold to label all prior transactions as violations. Evaluate against the exact contract effective at that time alongside other mandatory controls.

### 2.2. Keeping meaning, parameters, and implementation separate

One change can affect multiple layers simultaneously:

```text
rule ID and rule version:        meaning of mandatory conditions
policy/config version:         applied values and scope
schema/snapshot version:       how data is represented for evaluation
code release:                  implementation reading and enforcing those versions
activation event:              confirmation of application in actual scope
business decision reference:   which action used the corresponding combination
```

Do not use a bare Git commit or release number to replace all layers. One release can support multiple policies; one policy can be activated per tenant at different times.

## 3. Pinning down time types and effective scope

### 3.1. Commonly confused milestones

| Milestone | Meaning |
|---|---|
| `proposedAt` | Change was proposed |
| `approvedAt` | Authorized party approved the change |
| `deployedAt` | Supporting code/config reached the deployment scope |
| `effectiveFrom` | Start of effectiveness per chosen contract |
| `decisionAt` | Evaluation milestone stored with the business decision |
| `committedAt` | Local change commit milestone, per available observation mechanism |
| `recordedAt` | Historical record written to the management system |
| `observedAt` | An evidence source was observed/collected |

An approved proposal does not mean deployed; deployed does not mean activated. `recordedAt` is also not automatically the time the rule began taking effect.

State time zones and window semantics explicitly, e.g. `[effectiveFrom, effectiveToExclusive)`. Timestamps across systems may drift or reflect receipt time rather than occurrence time. Where available, use version/sequence and causal relationships to supplement, while preserving uncertainty.

### 3.2. Precisely identifying the version selection milestone

In the lesson's example, the version is selected by `decisionAt` from an authoritative time source, obtained when evaluating conditions inside the execution-acceptance transaction. The selected version and input snapshot are stored with the durable decision. Client-sent timestamps, draft creation times, or queue-enqueue times do not substitute for this milestone.

`decisionAt` differs from observed response or commit time. A transaction may evaluate before the effectiveness boundary and commit afterward. Under this illustrative contract, explain it using the stored evaluation milestone rather than switching versions based on response receipt time.

If the business requires every commit after a milestone to use the new policy, design appropriate coordination/validity checks at that boundary and document that exact contract. Renaming a timestamp to `acceptedAt` does not by itself create concurrency guarantees between policy activation and all transactions.

### 3.3. Version selection scope must be unambiguous

Describe tenant, action, object type, currency, channel, and precedence relationships among policies if any. If both global rules and tenant overrides exist, there must be deterministic selection and tests for overlaps/missing configs.

Do not pick "highest version" or "most recently written record" while ignoring time and scope. If two configurations both claim to apply and the contract cannot resolve the conflict, that is a configuration exception, not a reason to pick a less restrictive version.

## 4. Running example: changing the approver-count threshold

### 4.1. Before and after content

The rule has durable ID `BLS-REF-APPROVAL-COUNT`, applying to the VND refund execution-acceptance action for `tenant-A`:

| Item | Version 1 | Version 2 |
|---|---|---|
| Single-approver threshold | `0 < amount <= 50,000` | `0 < amount <= 30,000` |
| Above threshold | Requires at least two authorized independent approvers | Requires at least two authorized independent approvers |
| Snapshot binding | Every counted approval must approve exact content/version | Keep this requirement unchanged |
| Separation of duties | Creator cannot be counted as an approver | Keep this requirement unchanged |
| Version selection milestone | `decisionAt` inside acceptance transaction | Keep same milestone, use new validity window |

"Two people" must be determined by effective business identity and system delegation/separation-of-duties rules, not just two approval rows or two sessions. Approver permissions and limits require evidence at the milestones mandated by the contract.

Version 2 takes effect at `2026-11-01T10:00:00Z` for the illustrative scope. Amounts use exact 1-VND representation in the fixture. Rules for object permissions, monetary limits, state machine, and deduplication still apply; having enough approvers does not replace them.

### 4.2. Transition for existing intents and approvals

Transition contract chosen in the example:

1. Intents not yet accepted for execution must satisfy the version at `decisionAt` of the acceptance decision.
2. Old approvals may count if matching the snapshot and meeting approver conditions still permitted by the contract; version 2 does not automatically delete or alter historical approvals.
3. Intents already accepted under version 1 keep that snapshot and decision version as workers continue processing.
4. Retries looking up/re-fetching an old acceptance result do not turn into a new decision under version 2; permission to access results must still be checked.
5. Any new money command, content edit, or exception handling must follow the contract for its corresponding action, never invoking an old version for blanket permissions.

Therefore, a 40,000 intent with one approval not yet accepted before the milestone will need to meet version 2 conditions. A 40,000 intent already accepted under version 1 before the milestone does not automatically become unauthorized merely because a worker runs late.

If an organization wants to halt even already-accepted-but-unsent intents, that is a different transition contract requiring explicit specification: which check blocks dispatch, how reservations are handled, and what happens when the provider already received the command. One cannot assume changing a threshold revokes effects already sent externally.

### 4.3. Illustrative timeline

| UTC time | Event | Conclusion under example contract |
|---|---|---|
| 09:00 | Threshold change approved | Authority to change exists; does not prove activation |
| 09:30 | Code supporting version 2 deployed | Ready to execute; active version still follows effectiveness/scope |
| 09:59:58 | Acceptance decision for `refund-A` 40,000, one valid approval, uses v1 | May be accepted if all other rules also pass |
| 10:00:00 | Validity window of v2 starts for `tenant-A` | New decisions at this milestone use v2 |
| 10:00:01 | `refund-B` 40,000 unaccepted, has only one approval | Insufficient approver count under v2; no execution work created |
| 10:02 | Worker processes accepted snapshot of `refund-A` | Keeps v1 decision, spawns no new intent or reservation |

This is an illustrative order in the fixture's time source. When reconstructing real history, evidence of evaluation milestones, versions, and activation is needed—not just sorting log lines across machines.

## 5. Structure of a change record

### 5.1. Required fields

| Group | Content |
|---|---|
| Identity | Change ID, rule ID, prior/new version, link to superseded rule |
| Content | Before/after statements, parameter diff with units, threshold-equality condition, related unchanged fields |
| Rationale | Source risk/requirement/incident, change type, and expected objective |
| Authority | Proposing, approving, and activating person/role and permission basis |
| Effectiveness | Version selection milestone, validity window, timezone, tenant/action/currency/channel |
| Transition | In-flight intents, old approvals, retries/callbacks, missing data, and exceptions |
| Deployment | Release, config/schema version, activation method, multi-version compatibility, and rollback conditions |
| Verification | Test IDs, results, activation evidence, and post-change monitoring |
| Traceability | Primary record, recording timestamp, recorder/mechanism, evidence references, and related corrections |

Do not copy all logs into the record. References must be specific enough for authorized people to open corresponding sources; avoid putting credentials, tokens, or unnecessary personal data into history.

### 5.2. Illustrative composite record

```json
{
  "changeId": "RULE-CHANGE-27",
  "ruleId": "BLS-REF-APPROVAL-COUNT",
  "changeType": "POLICY_CHANGE",
  "fromRuleVersion": 1,
  "toRuleVersion": 2,
  "scope": {
    "tenantId": "tenant-A",
    "action": "ACCEPT_REFUND_EXECUTION",
    "currency": "VND"
  },
  "parameterChange": {
    "name": "singleApproverLimitMinor",
    "before": 50000,
    "after": 30000,
    "comparison": "amount <= limit"
  },
  "selectionPoint": "decisionAt inside acceptance transaction",
  "approvedAt": "2026-11-01T09:00:00Z",
  "effectiveFrom": "2026-11-01T10:00:00Z",
  "recordedAt": "2026-11-01T10:02:00Z",
  "reasonRef": "risk-decision-14",
  "approvalRef": "policy-approval-19",
  "releaseRef": "refund-service-release-27",
  "configVersion": "refund-policy-config-12",
  "transitionContractRef": "refund-transition-27",
  "activationEvidenceRef": "activation-tenant-A-27",
  "verificationRefs": ["rule-test-run-27", "post-activation-check-27"]
}
```

This is a composite summary after an activation event occurred; earlier proposals must be distinguished from actual application evidence. All references in the example are synthetic identifiers, not real deployment outputs.

A history entry also needs defined statuses, such as draft, approved, scheduled, activated, or superseded. Change-management statuses differ from refund intent states; do not share names while dropping semantics.

## 6. Linking history to business decisions

### 6.1. What must be stored at the point of application

For an acceptance decision, enough data is needed to explain the choice:

```text
action/intent identity and tenant/resource
    + action type, amount, currency, contentVersion
    + decisionAt and time source per contract
    + selected rule/policy/config version
    + approval snapshot and related identities/delegations
    + evaluation result and deny/accept reason
    + committed transaction, reservation, and outbox if accepted
```

Storing a full copy of the catalog inside every event is unnecessary. References to managed rule snapshots can be stored, provided that version remains retrievable per policy and is not overwritten in a way that alters meaning.

Storing the version without storing authoritative inputs can still prevent reproducing a decision: amount, tenant relationships, or current approvals may have changed. Storing the client payload without knowing which data the server accepted is also insufficient.

### 6.2. Selecting and recording versions inside the proper boundary

Pseudocode for an acceptance model in one database:

```text
BEGIN TRANSACTION
    verify_action_and_object_access_permissions()
    check_business_identity_and_duplicate_request()
    if this is_lookup_of_committed_decision:
        return_prior_decision_reference_per_contract()
    else:
        read/check_version_of_protected_data()
        decisionAt = get_authoritative_evaluation_milestone()
        policy = select_unique_by_scope_and_decisionAt()
        verify_approval_content_approver_count_state_and_limit()
        store_decision_snapshot_and_policy_version()
        write_reservation_and_outbox_exactly_once()
COMMIT
```

This is a logical protocol needing implementation via appropriate locks/versions/constraints, not a guarantee automatically obtained just by writing `BEGIN TRANSACTION`. If policy resides in another service, consistency, config snapshots, and version-selection evidence across sides must be described. Never treat local transactions as atomic across external services or providers.

When a single mandatory policy cannot be uniquely determined, do not silently pick an older or weaker version. The contract must stipulate denying acceptance/holding appropriately and keeping evidence of the configuration error.

## 7. Reconstructing a past decision using rule history

### 7.1. Read-only review process

To inspect a past action:

1. Identify intent/action/attempt, tenant, resource, and related effects. Do not search solely by `traceId`, amount, or IP.
2. Gather input snapshots and the committed decision, including the version the action recorded using.
3. Fetch effectiveness records, scope, and transition contracts to verify whether that version was the one that should have been used.
4. Read rule text, parameters, and schema of that exact version; check permissions/approvals at the mandated milestones.
5. Reconcile execution outcomes, reservations, outbox, provider, and postings per review goals.
6. Record findings per control, evidence gaps, and exceptions needing handling.

An action recording `ruleVersion=1` itself is evidence of the choice the system logged, not proof that the choice was right. If scope and `decisionAt` required version 2 while the node used version 1, history helps uncover that discrepancy.

Similarly, code having deployed a new build is insufficient to conclude an action used the new policy. Implementation version, configuration, activation, and the specific decision must be linked.

### 7.2. Separating historical reconstruction from hypothetical evaluation

| Activity | Question | How to record result |
|---|---|---|
| Evaluate under rule actually applicable then | Did the action satisfy the contract effective in its scope? | Historical conclusion, with sources and evidence gaps |
| Verify version selection | Did the system pick the right rule/policy by milestone and scope? | Right selection or wrong-selection exception |
| Hypothetical evaluation under new policy | Under the new policy, how would the same data be handled? | Clearly mark as hypothetical, used to support impact analysis |
| Business replay | Re-execute the command or create a new effect? | A separate action needing its own permissions, conditions, and deduplication |

A pure evaluation function over snapshots can aid reconstruction without issuing money commands. Never rerun handlers with side effects just to see "what would happen last time." In particular, replaying outbox or callbacks can alter data if idempotency or retention guards are no longer as before.

Failing under the new policy is not automatically a past violation. Passing under the old policy also does not negate another violation like wrong tenant, post-approval amount tampering, or creating two effects for one intent.

### 7.3. When version or snapshot is missing

Evidence may be sought from config snapshots, activation logs, deployment history, or related audits to narrow down the version. Record sources, confidence level, and remaining candidate options; never auto-assign the current version to records missing metadata.

If data is insufficient to prove a mandatory condition, conclude insufficient evidence within that scope. If solid evidence already proves another violation tied to that exact action, a version gap does not erase the confirmed violation. Keep proven facts, inferences, and unknowns separate.

## 8. Multi-version deployment and rollback

### 8.1. Preparing compatibility before activation

Before the effective milestone, identify paths capable of admitting business operations: public APIs, admin APIs, batches, internal services, and operational tools. Each path must support the needed version/schema or be blocked in the right scope during transition.

In the threshold-lowering example, an old node knowing only the 50,000 limit could keep letting 40,000 items pass with one approval after the version 2 milestone. Deploying new code to a subset of nodes and updating global policy without compatibility guards produces behavior dependent on whichever node receives the request.

The change record must indicate:

- Which code can read/evaluate each policy and snapshot schema.
- Which scopes are ready and which scopes remain restricted from admission.
- How to confirm actual configuration on execution paths, not just deployment tool status.
- Conditions to begin activation, signals detecting wrong versions, and safe stop methods.
- How workers process intents already accepted under earlier versions.

If rolling out by tenant or cohort, retain activation evidence per scope. A bare `enabled=true` flag without scope or history can make it impossible to reconstruct which tenant applied it at which time.

### 8.2. Technical rollback differs from restoring an old policy

Rolling back a binary does not automatically make policy version 2 ineffective. If the old binary does not support the active policy, a compatibility plan or blocking new admissions in affected scopes is needed; never silently downgrade controls to version 1.

If an authorized party decides to revert policy semantics to the earlier behavior, record a new change with an explicit effective milestone, rationale, and transition rules. Do not delete the version 2 history segment or rewrite actions that used v2 into v1. A next sequential version can represent returning to old behavior while keeping a trace to the policy-restoration decision.

Rollback decisions must also account for new approvals/snapshots, new schemas, existing reservations, and committed messages. Money that already went externally is not undone by database or software rollbacks; reconciliation and authorized remediation operations are required.

### 8.3. Staying safe when admissions must stop

Pausing new acceptance actions does not necessarily mean stopping all callbacks, lookups, or outcome recordings. Necessary paths must stay open to learn the effects of already sent commands and reflect them accurately in the ledger per contract.

Do not release reservations of unknown-outcome intents merely because a policy was turned off. Do not create new keys or intents to "move" an in-flight command to another version. Change records must state which work continues, which is held, and conditions for safe takeover.

## 9. Preserving history integrity and fixing late-recorded info

### 9.1. Keeping originals and adding amendment links

Effective records should be managed to detect unauthorized edits/deletions and preserve provenance. Append-only records, version history, or suitable storage mechanisms may be used; the key is not losing the content and authority of prior decisions.

For example, an activation event actually occurred at 10:00 yet the composite record was only added at 10:07. Record both the verified event time and the 10:07 recording time, with evidence. Do not alter timestamps to make it appear the record existed fully at 10:00.

Two questions must be distinguished:

- Given full evidence now, which rule do we determine was actually effective at 10:03?
- At 10:03 itself, what did the system/reviewers know from records recorded by then?

The difference between effective time and recording time helps explain observation errors or late records. It does not permit creating retroactive approvals to legitimize changes that originally lacked authority.

### 9.2. Distinguishing primary data from current indexes

A "currently active policy" page or lookup index may be updated to display the active version. It should not be the sole place storing history. When a new version replaces an old version, effective intervals can be built as a view from transition events, provided source records and view-derivation rules remain traceable.

If a mistyped milestone is found, add a correction linked to the original record, stating old/new values, rationale, authority, and verification source. If the correction alters the set of evaluated actions, produce updated review results linked to the prior conclusion rather than silently deleting exceptions.

### 9.3. Access permissions and integrity have concrete limits

Permission to edit code/config is not implicitly permission to approve policies. Separate propose, approve, activate, record-amendment, and review capabilities per the real control model. Emergency permissions need scope, rationale, audit trails, and post-use review per an authorized workflow.

Digests or signatures help verify integrity/origin per the designed trust mechanism. They do not by themselves prove the policy content is right, the approver had authority, or every node complied. If the same principal can alter both source and reference evidence without a trace, state that limitation and corresponding controls.

History should suffice for reconstruction within the mandated retention window while limiting sensitive data. A link to a deleted snapshot or a file reviewers have no permitted way to access can destroy verifiability.

## 10. Testing changes and traceability

### 10.1. Cases to consider for the threshold-change example

| Scenario | Expected outcome under illustrative contract |
|---|---|
| `decisionAt` right before 10:00, amount 40,000, one valid approval | Selects v1; may accept if all other rules pass |
| `decisionAt` at exact 10:00, amount 40,000, one approval | Selects v2; insufficient approvers, no execution work created from attempt |
| V2, amount exactly 30,000, one approval | Satisfies approver count; check remaining conditions |
| V2, amount 30,001, one approval | Insufficient under new threshold |
| V1, amounts 50,000 and 50,001 | Verifies exact `<=` operator and above-threshold branch of v1 |
| 40,000 intent with one approval pre-milestone yet accepted post-milestone | Selects v2 and requires new conditions; creation/approval time does not shift selection milestone |
| Intent committed under v1, worker runs post-milestone | Uses accepted snapshot/decision; does not reapply threshold as a new action |
| Retry same key/content for v1-committed decision | Looks up same decision per contract; creates no duplicate reservation or effect |
| New key yet same already-accepted intent | Does not use new key to duplicate business operation or change version of old decision |
| Two approvals from same business identity across two sessions | Not counted as two independent people when contract forbids it |
| Tenant outside pilot scope | Applies right scoped version; does not pick up pilot config |
| Two policies match with no valid precedence rule | Conflict detected; does not arbitrarily pick less restrictive version |
| Old and new nodes both receive requests post-activation | Policy selection matches contract or incompatible node blocks acceptance |
| Provider succeeded yet worker lost response during rollout | Keeps identity/reservation and reconciles outcome; sends no replacement command due to policy change |

"Right before/at/right after" milestones must be controlled in fixtures via an appropriate time source. Do not merely change the client clock and assume the server's authoritative evaluation milestone was tested.

### 10.2. Testing history, not just current decisions

After each scenario, check that the stored decision has the right rule/policy/config version, sufficient input snapshot, clear approval links, and matching committed records. For blocked requests, verify no separate reservation/outbox or effect was created from that attempt; asserting error codes alone is insufficient.

Try updating the policy to a subsequent version and reconstructing the old decision from its snapshot. Historical conclusions must remain explainable even when current policy changes. Try omitting snapshots/versions to verify the process reports gaps rather than defaulting to evaluation with the latest version.

Try adding a late-recorded correction. The new report must show grounds and differences, keep the linked old conclusion, and identify actions needing re-review if effective scope changed.

### 10.3. Testing races and interruptions at transition milestones

Let an acceptance transaction begin before the milestone yet obtain `decisionAt` after the milestone; it must select v2 in this model. Let a transaction obtain `decisionAt` before the milestone and commit after the milestone; verify the exact chosen contract regarding evaluation timing, snapshots, and consistency rather than blindly using response time.

Add breakpoints so policy/config can be updated mid-request. Verify whether the snapshot/version protocol prevents reading thresholds from v1 while saving label v2 or mixing approver counts from two different snapshots. A right version log paired with mixed-version evaluation data is still a discrepancy.

Stop the worker after local commit yet before ACK, then restart with the new release. Verify legacy work remains readable, does not change payload, and creates no extra effects. Keep an independent fake-provider ledger to catch duplicate refunds; resetting both provider and local state destroys the condition under test.

## 11. Reading a change review result

### 11.1. Examples of action classification

| Synthetic action | Evidence | Conclusion that can be drawn |
|---|---|---|
| A: 40,000, one approver, `decisionAt` 09:59:58, v1 | Sufficient evidence of scope, snapshot, permissions, and all other conditions | May be valid under v1; worker running after 10:00 does not make action invalid |
| B: 40,000, one approver, `decisionAt` 10:00:01, v2, blocked | No reservation/outbox/effect from attempt | New threshold control properly blocked insufficient case |
| C: 40,000, one approver, `decisionAt` 10:00:01, v1, accepted | Scope definitely belonged to v2; node used stale config | Confirmed wrong policy selection; assess actual impact and scope of similar actions |
| D: 40,000, missing version and missing permission/approval snapshot | Only current state remains | Insufficient evidence for missing conditions; do not infer validity from state alone |

For C, continue separating the acceptance decision from monetary effects. A reservation may have committed without sending, been sent with an unclear outcome, or succeeded at the provider. Policy history helps identify decision drift; concluding impact still requires transaction and provider evidence.

### 11.2. History-writing habits that easily mislead

- Writing only "v2 is safer" without storing before and after statements/values.
- Using deployment date as the effective milestone for every tenant even when actual activations differ.
- Selecting policy by client timestamp or draft creation time to keep old thresholds.
- Storing only current config, losing the ability to reproduce earlier decisions.
- Logging the right rule version while actually reading parameters from stale caches or mixed snapshots.
- Calling a bug that skipped mandatory checks "old policy," legitimizing violations.
- Retroactively applying a new policy to all old actions without considering transition contracts.
- Treating code rollback as rolling back policy, data, and external effects.
- Editing original records or timestamps to hide late recording/approval.
- Failing to check admin APIs, batches, and workers, causing multiple permission behaviors at the same milestone.

## 12. Practical exercise: building verifiable history

Using the threshold-change fixture from 50,000 down to 30,000 VND:

1. Write v1/v2 content, threshold-equality conditions, scope, and version selection milestone with a clear time source.
2. Build a change record with rationale, authority, relevant release/config/schema, activation evidence, and transition contract.
3. Create intents before/after the milestone, including one v1-accepted intent awaiting a worker and one intent merely approved before the milestone.
4. Check threshold, object permissions, independent approvers, content snapshots, limits, and state machine; do not let threshold changes replace other controls.
5. Perform retries/restarts across the rollout milestone; verify selected version, reservations, outbox, and provider history are neither duplicated nor altered in meaning.
6. Simulate a node using stale config and an action missing version metadata. Produce separate conclusions for confirmed drift and evidence gaps.
7. Add a late-recorded timestamp correction; preserve the original record and state which conclusions must be updated.
8. Plan technical rollback and separate policy-change options, including handling in-flight data/work.
9. Reconstruct action A using its exact historical snapshot, then hypothetically evaluate the same data under v2; clearly label both purposes and produce no side effects.

Deliverables include the change record, effectiveness/activation/recording timeline, table mapping actions to versions and evidence, and transition test results. A usable history must allow authorized reviewers to determine **which rule truly had to apply, which rule the system applied, and what evidence explains the match or divergence between the two**.
