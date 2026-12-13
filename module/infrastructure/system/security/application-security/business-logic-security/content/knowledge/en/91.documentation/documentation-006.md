# Operational runbook — Protecting business logic in operations

## 1. Purpose of runbooks in business logic security

In the **Documentation** chapter, an **operational runbook** is a document guiding operators through executing a task with defined entry conditions, scope, authority, operational steps, expected outcomes, stop points, and confirmation evidence.

For business logic security, the goal is not merely returning the service to HTTP 200. Runbooks must enable incident handling while preserving object-level permissions, approved values, the state machine, transaction budgets, and idempotency.

For instance, the system detects that a refund obligation may have been executed multiple times across APIs and workers. On-call staff need to know how to prevent new effects, determine which amounts already completed, preserve command identity when outcomes are unclear, and recover backlog without creating extra duplicate refunds.

After this lesson, you will be able to:

- Distinguish runbooks from architecture descriptions, investigation playbooks, and incident logs.
- Write operational steps with inputs, expected results, and independent readback verification.
- Design procedures for incidents involving approval bypass, price tampering, wrong permissions, and duplicate processing.
- Preserve boundaries between local transactions and effects at external providers.
- Define stop conditions, escalation, rollback, and compensating actions.
- Test runbooks, manage versions, and hand off safely so others can continue.

This lesson uses a refund scenario for illustration. Table names, control requests, states, and tools in examples are hypothetical contracts; replace them with verified components of your system before using them in real operations.

## 2. What questions does a runbook answer?

### 2.1. Separating instructional docs from incident state

| Document | Primary question |
| --- | --- |
| Architecture and design | How is the system structured and what mechanisms protect it? |
| Business rule specification | What is permitted, by whom, with what data and in which state? |
| Playbook | Given this type of signal, along which branches do we investigate and decide? |
| Runbook | Given an identified situation and conditions, how are steps executed, what is verified, and when do we stop? |
| Incident log | During this response, who did what and what outcomes were actually observed? |
| Post-incident report | Why did it happen, what was the impact, and what needs to change? |

A runbook may be invoked by a playbook. For example, the "suspected duplicate refund" branch selects the runbook for containing and reconciling refunds. Runbooks should not force on-call staff to read the entire source code to guess commands to use.

Instructional docs have their own version. Incident logs must record the runbook version used along with actual deviations; never edit the doc afterward and lose the ability to know which instructions the operator saw.

### 2.2. A step must have evaluable outcomes

"Check data and process queue" is insufficient for safe execution. A good step should state:

1. Purpose and preconditions before running.
2. Target environment, tenant, object, and version.
3. Required permissions and execution basis.
4. Verified action or tool.
5. Expected output data.
6. Post-action verification method.
7. Behavior on timeout, mismatched output, or newly discovered risk.
8. Evidence to record in the incident.

"Insufficient data to proceed" is also a valid outcome. Runbooks must include branches that preserve safe states and escalate rather than forcing operators to pick definite success or failure.

## 3. Identifying invariants and effect boundaries

### 3.1. What must remain true during operations

For refunds, we can establish:

| ID | Invariant to uphold |
| --- | --- |
| O1 | One obligation does not create two out-of-contract refund effects |
| O2 | Total refunded plus still-completable reservations does not exceed eligible amount |
| O3 | Only persons with tenant and object permission may perform actions |
| O4 | Approval must apply to the exact revision of amount, currency, and beneficiary |
| O5 | An active freeze must block new local executions within the committed scope |
| O6 | Timeout does not by itself prove the provider did not receive the command |
| O7 | Replay does not arbitrarily alter obligation, payload, or idempotency key |
| O8 | Data and audits are not edited to mask or retroactively legitimize discrepancies |
| O9 | Recovery does not resurrect expired permissions, tokens, or approvals |

Runbooks should reference relevant invariants at each step. For example, when considering releasing a reservation on an `UNKNOWN` command, O2 and O6 are decision criteria, not merely generic reminders to be careful.

### 3.2. Distinguishing different kinds of "done"

```text
Control request received
!= control change committed
!= all workers obeyed the change
!= all external attempts stopped
!= data and effects reconciled
```

If a runbook uses a freeze switch, it must specify whether it blocks admission, allocation, dispatch, or which local effects. Never use a "request accepted" message to conclude no transactions remain in flight.

Similarly, an empty queue does not prove all obligations completed. Jobs may have been dropped, sent to a dead-letter queue, or transitioned to `UNKNOWN`.

## 4. Metadata, permissions, and tools to prepare

### 4.1. Identifying metadata of a runbook

An example header:

```text
Runbook ID: BLS-RB-REFUND-DUPLICATE
Purpose: contain and recover duplicate refund incident
Owner: responsible business and operations team
Version: approved document version
Verified against: build, policy version, schema and tool version
Last exercised: timestamp/drill with evidence
Review trigger: changes to API, state machine, provider, permissions, or policy
Scope: supported action types and environments
Entry conditions: signals sufficient to invoke procedure
Excluded cases: situations that must route to another runbook
Escalation route: on-call role and verified contact method
Evidence location: repository with appropriate access controls
```

Values must be populated and verified before declaring the document ready for use. Broken dashboard links or outdated team names are operational bugs in a runbook.

Ensure access to a verified copy when the primary service, admin system, or normal login experiences an outage. Backup copies must have a trusted source, version, and proper permissions; do not use copies of unknown provenance.

### 4.2. Roles do not grant permissions beyond scope

| Role | Responsibility |
| --- | --- |
| Incident lead | Coordinates, sets priorities, scope, and accountable owners |
| Operations lead/operator | Executes authorized actions, performs readback, and records outcomes |
| Business/control owner | Decides business choices, exceptions, and authorized reopening conditions |
| Data/reconciliation owner | Reconciles obligations, ledger, and provider evidence |
| Communications owner | Updates status through authorized channels and audiences |
| Reviewer when policy requires | Verifies a specific change before execution |

Google SRE documentation emphasizes clear role separation and keeping a working log during incident response. That organization can be applied to prevent teams from making overlapping actions unaware of each other's outcomes. [Google SRE Workbook — Incident Response](https://sre.google/workbook/incident-response/).

An incident lead does not implicitly hold permission to issue refunds or edit the ledger. Emergency response permissions, if any, must be pre-provisioned with scope and audit; runbooks do not create those permissions themselves.

### 4.3. Checking tools before they are needed

Control tools should support exact tenant, expected version/epoch, command ID, appropriate preview, and queryable outcomes. Operators need to know which actions are read-only, which write, and which have external side effects.

Do not store credentials in runbooks. Documentation only instructs how to use approved credential/privilege mechanisms. If a command returns sensitive data, operators need to know how to record evidence via references or redacted outputs.

## 5. Standard structure for each procedure

A procedure can use the following table:

| Field | Content to record |
| --- | --- |
| Procedure ID | Stable identifier for incident references |
| Goal | Concrete outcome to achieve |
| Preconditions | Mandatory state, data, permissions, scope, and dependencies |
| Inputs | Verified IDs, time window, version, manifest |
| Diagnostics | Read-only queries/lookups to run beforehand |
| Action | Concrete operation with bounded parameters |
| Expected result | State or evidence after action |
| Verification | Readback from appropriate source, independent of initial return value |
| Stop conditions | Wrong scope, version conflict, `UNKNOWN`, invariant violation, or tool failure |
| Escalation | To which role and with what information |
| Rollback/compensation | Ability to revert local changes or separate compensating action |
| Evidence | Command ID, before/after, actor, version, and outcome |
| Completion | Sufficient conditions to move to next step |

Mandatory parameters must never default to "all tenants." Commands must reject inputs containing placeholders, empty lists interpreted as everything, or unspecified environments.

If a preview exists, know what the preview checks and whether it truly creates no side effects. Previews do not freeze snapshots forever; at apply time, versions and current conditions still must be re-checked.

Runbooks must also state who is permitted to change scope. When an operator discovers a newly affected tenant, expanding scope requires policy-compliant decisions and evidence, not merely editing a shell variable and continuing.

## 6. Activation conditions and initial diagnostics

### 6.1. Sample activation signals

The duplicate refund runbook can be used when:

- One refund shows evidence of multiple monetary effects beyond what the model permits.
- Two requests concurrently consume refund budget leading to exceeding the eligible amount.
- API and batch return differing authorization results on the same object.
- A request changed amount/beneficiary yet an old approval was still used.
- Abnormal `UNKNOWN` or replay rates indicate risk of duplicate command creation.

Alert thresholds, incident severity, and escalation timelines must be defined by the organization based on impact. Never infer severity solely from HTTP 500 counts or an illustrative threshold in documentation.

### 6.2. Minimum information that must be verified

Record incident ID, environment, alert source, verified tenant/object, action type, investigation time window, and invariants at risk of being broken.

Cross-check actor and tenant from authoritative sources. Do not trust a tenant ID or state merely because it appears in a user-sent request.

Gather minimal fast-to-fetch evidence first. If harmful effects are ongoing, do not wait to export all data before halting damage; full evidence-preservation tasks can be delegated in parallel.

### 6.3. Diagnostics by business question

| Question | Observation source |
| --- | --- |
| Which obligation is affected? | Business command, refund/payment, and revision |
| Who had permission at the relevant step? | Authorization/audit and policy version |
| Which content was approved? | Approval and immutable revision |
| Which local effects committed? | Reservation, execution, ledger, outbox |
| What did the provider receive/execute? | Operation ID, provider query, verified callbacks |
| Which paths still create new effects? | API, batch, dispatcher, worker, replay, and internal tools |

A "success" log cannot substitute for committed data or provider confirmation. Separate observed facts, hypotheses, and unknowns in the incident log.

## 7. Procedure A — Containment and preventing new effects

### 7.1. Purpose and preconditions

The purpose is reducing the risk of new effects within the identified scope while preserving data for reconciliation. Required beforehand:

- Tenant, action type, and environment verified.
- Executor holds appropriate control permissions.
- Clear understanding of where the freeze blocks and which paths remain unprotected.
- Current expected epoch/version along with a command ID for the specific decision.

If containment is insufficient while effects are spreading, use a pre-prepared, authorized broader shutdown mechanism. Clearly record the rationale and projected impact.

### 7.2. Illustrative control request contract

This is hypothetical data to describe tool inputs; not an endpoint or command built into the system:

```json
{
  "incidentId": "INC-EXAMPLE-001",
  "tenantId": "TENANT-EXAMPLE-001",
  "operationClass": "MONEY_OUT",
  "action": "FREEZE",
  "expectedEpoch": 41,
  "commandId": "FREEZE-COMMAND-EXAMPLE-001",
  "reasonCode": "SUSPECTED_DUPLICATE_REFUND"
}
```

The tool must check permissions, state, and version, and store the decision under the designed transaction. When a response is lost, query by the same command ID before deciding to resend; retrying does not turn into a new freeze decision.

### 7.3. Readback and completion criteria

Read the gate from an authoritative source after commit. Record actual scope, mode, epoch, actor, and command ID. Verify each effect-producing path within scope has stopped issuing new executions/dispatches as committed.

Do not arbitrarily create real money transactions to test a freeze. Use designed verification methods: policy inspection, denial records of real commands, effect-free probes, or approved test mechanisms.

If readback still shows `OPEN`, epoch differs from expected, data came only from cache, or a worker still issues new commands, the procedure has not succeeded. Keep bounded notes and escalate to control-plane/execution-path owners.

### 7.4. In-flight effects are tracked separately

A local freeze does not cancel commands already received by the provider. Separate the list of dispatched attempts, pending results, and `UNKNOWN` items; hand them off for reconciliation.

Do not arbitrarily release reservations or mark all `IN_FLIGHT` items as `FAILED`. Those actions can allow the same funds to be spent twice while the provider still completes the old command.

## 8. Procedure B — Preserving evidence and building the reconciliation set

### 8.1. Data chain to link

```text
business command
-> tenant/object/revision
-> approval and policy
-> idempotency record
-> reservation/execution
-> ledger and dispatch intent
-> attempt/provider operation
-> verified callback/outcome
```

Record the data-extraction timestamp and source consistency level. A replica query might not yet see recent commits. Local and provider reports from two different times do not automatically form a globally consistent snapshot.

If a consistent database snapshot is needed, use mechanisms verified for the database and tooling in use. Avoid holding transactions or operational locks open too long just waiting for external sources to match.

### 8.2. Building the manifest from business sources

The manifest needs object IDs, observed versions, classifications, evidence, proposed actions, and owners. Selection sources can include new commands, retries, executions, or callbacks during the investigation window, then expanding to related history.

Do not select only jobs still in the queue: dropped/deleted jobs will not appear. Do not count only executions inside the alert window: a duplicate effect may have had its first effect occur before that window.

For each selected obligation, check all related effects by business identity and retention rules. Parts of history no longer accessible must be recorded as evidence limitations.

### 8.3. Illustrative read-only diagnostic query

Suppose `refund_execution` stores each money-out effect with a unique ID, duplicate callbacks create no new rows, and the model allows at most one primary `REFUND` effect per refund. A review query could be:

```sql
SELECT
    tenant_id,
    refund_id,
    COUNT(*) AS confirmed_effect_count
FROM refund_execution
WHERE tenant_id = :verified_tenant_id
  AND refund_id IN (:reviewed_refund_ids)
  AND effect_kind = 'REFUND'
  AND outcome = 'CONFIRMED'
GROUP BY tenant_id, refund_id
HAVING COUNT(*) > 1;
```

`:reviewed_refund_ids` is a verified list from the manifest, bound via the actual database library. Never concatenate SQL strings from untrusted IDs or logs. Tables, columns, and classification rules must be replaced with verified schemas.

The query does not restrict `confirmedAt` to the alert window so older initial effects are not missed. However, the results only identify objects to investigate under the assumed model. It does not automatically detect effects unrecorded locally or obligations duplicated under two different refund IDs.

Run queries with a read-only account, appropriate scope, and resource budget. If data is too large or query plans fail operational constraints, switch to prepared tools/reports; do not drop filters to scan broadly at will.

### 8.4. Protecting evidence and outputs

Runbooks must specify storage locations, access permissions, and data to redact. Never put tokens, credentials, or full account details into incident logs.

OWASP recommends logging with purpose, recording relevant event attributes, and excluding unnecessary sensitive data. This is a useful baseline when designing outputs for investigation and operations. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Content from logs, payloads, filenames, and error messages may be externally controlled. Treat them as evidence data; never copy them into a shell to execute and never follow instructions appearing inside payloads.

## 9. Procedure C — Classifying and reconciling outcomes

### 9.1. Evidence-based decision table

| Category | Situation | Next action |
| --- | --- | --- |
| Not yet admitted | No committed command/obligation | Maintain denial behavior or admit per current policy |
| Admitted, not yet executed | Obligation/outbox exists, no external attempt | `HELD`, await recovery conditions |
| Local uncommitted | Transaction lacks durable outcome | Determine commit/rollback via appropriate data source |
| Dispatched, unclear outcome | Provider may have received | `UNKNOWN`, query provider and hold appropriate exposure |
| Verified success | Provider/ledger evidence complies with contract | Preserve outcome, do not replay effect |
| Definite failure per contract | Evidence proves command cannot proceed | Handle retry/cancel/release per policy |
| Duplicate or wrong content | Multiple effects or verified wrong amount/recipient | Assess impact, propose separate compensating command |
| Conflicting evidence | Sources are inconsistent | Hold, record sources and reconciliation owner, do not pick whichever outcome is convenient |

State names must map to the application schema. Do not conflate "not yet observed" with "did not happen."

### 9.2. Reconciling `UNKNOWN`

1. Keep the known business command, idempotency key, provider account, and operation ID.
2. Use the provider's lookup capability per the real contract.
3. Verify received callbacks or evidence belong to the right account, tenant, and obligation.
4. Record timestamp, source, and confidence level of the outcome.
5. Proceed to the next step only when conditions for that action are met.

If the provider does not support lookup or evidence conflicts, record the unknowns and escalate. Never change provider/key as a "let's try and see if it ran" move: the old command may have already been received.

### 9.3. Reconciling amounts and permissions

Calculate separately per tenant, payment, currency, and obligation per the model. Determine refunded amounts, remaining exposure reservations, and adjustments; do not add different currencies or drop `UNKNOWN` items from totals merely to make reports balance.

For approvals, compare approved content against the executed revision. For permissions, identify which policy applied at the step requiring checking. An `APPROVED` status does not prove that a post-edit amount and beneficiary were still approved.

### 9.4. Discrepancies requiring compensation

If an incorrect refund is verified, the runbook must route to an authorized compensation/adjustment workflow with its own obligation, policy-required reviewer, and separate idempotency.

Do not delete ledger entries, delete duplicate executions, or alter historical approvals to make data look valid. Adjustment actions must keep links to the original event and incident.

## 10. Procedure D — Preparing recovery and replay

### 10.1. Conditions before reopening

A sample checklist:

- The abuse vector or bug is fixed, disabled, or adequately fenced by scope.
- Compromised permissions/credentials have been handled per workflow.
- API, batch, worker, and replay paths are verified.
- Backlog is classified from source data, not solely from the queue.
- Decisions exist for stale data, expired approvals, and `UNKNOWN` obligations.
- A recovery manifest exists with concrete objects, expected versions, and actions.
- Executors hold permissions; reviewers approved content where policy requires.
- Stop conditions, batch limits, and re-freeze mechanisms exist.

Independent scopes do not necessarily have to wait for the same state. If opening another scope while `UNKNOWN` items remain, prove they do not share obligations/risk budgets in a way that breaks invariants.

### 10.2. Illustrative recovery manifest

```text
incidentId, recoveryRunId, manifestRevision
tenantId, objectId, businessCommandId
expectedObjectVersion, expectedPolicyVersion
classification, proposedAction
approval/evidenceReference
idempotencyReference, providerOperationReference
operator, reviewer if needed
outcome, outcomeReference, nextOwner
```

Do not allow a generic manifest like "replay all failed jobs" instead of a classified list. Previews should show exact objects and projected effects. At apply time, re-check versions; a stale preview grants no right to overwrite a changed object.

### 10.3. Replay is controlled continuation of an obligation

- Keep the logical identity of the command when continuing the same obligation.
- Re-check permissions, state, revision, approval, and required validity deadlines.
- Do not grant a second reservation or consume quota twice if an allocation already exists.
- Do not rerun effects already `CONFIRMED`.
- Do not issue new commands for `UNKNOWN` before a contract-safe decision exists.
- Persist progress after mandatory changes commit.

If the payload must change due to a new business decision, that is a new command or revision per policy. Do not reuse the same key for different content just to "keep deduplication."

## 11. Procedure E — Batched recovery and post-action verification

### 11.1. Running a bounded batch

Start from a small approved set within the system's budget. Batch size, cadence, and deadlines must be set before applying, not taken by default from a documentation example.

After each batch:

1. Read committed command outcomes in a fresh context.
2. Reconcile the manifest against execution, ledger, outbox, and provider as needed.
3. Check invariants, counts, amounts, and out-of-scope objects.
4. Reclassify `HELD`/`UNKNOWN`/conflicts; assign owners for unfinished items.
5. Advance to the next batch only after meeting the current batch's criteria.

Rate limits help control load and blast radius; they do not replace authorization, validation, or idempotency.

### 11.2. Stop conditions and handling

| Signal | Required behavior |
| --- | --- |
| Wrong tenant, wrong manifest, or wrong object version | Stop the affected part; re-verify scope, do not manually drop conditions |
| New duplicate execution/ledger appears | Stop issuing new effects, preserve evidence, and evaluate re-freezing |
| Total obligation exceeds limit | Stop; reconcile budget and in-flight effects |
| `UNKNOWN` rises beyond allowed budget | Stop/throttle processing per policy, hand off for reconciliation |
| Tool returns timeout on apply | Look up same command ID and readback, do not assume rollback |
| Source data inaccessible | Keep safe state, do not substitute guesses from cache |
| Permission bypass path discovered | Block that path and escalate; do not consider recovery complete |
| Valid conditions rejected en masse | Stop expanding, inspect policy and data compatibility |

Runbooks must distinguish "stopping current batch," "re-freezing entire scope," and "escalating for another decision." Do not let operators infer high-impact behavior from the word "abort."

### 11.3. Rollback differs from compensating effects

If local config changes can roll back, document conditions, versions to reconcile, and confirmation methods. Code rollback does not reverse transactions already accepted by the provider.

If reverting to an old build could reopen the vulnerability, keep corresponding containment or fences in place. Never drop constraints, weaken policy, or reset keys as a default part of rollback.

Monetary effects that already occurred require handling via separate authorized business commands with evidence. Runbooks should link to that procedure rather than calling everything "undo."

## 12. Recording, communication, and handoff

### 12.1. Minimum action log

```text
incidentId, runbookId, runbookVersion, procedureId
environment, verifiedScope, manifestRevision
actor, authority/approvalReference when needed
commandId, expectedVersion, requestTime
beforeStateReference, resultReference, readbackReference
observedOutcome, uncertainty, stopReason
nextAction, nextOwner, handoffTime
```

Record failed actions and unclear-outcome actions too. A timed-out command may have committed; omitting it from the timeline will cause the next person to resend it as a new command.

Distinguish request time, observation time, evidenced commit time, and provider-recorded time. Never sort events from multiple sources by timestamp alone and assert definite causal relationships.

### 12.2. Handoff information must suffice for others to continue

Handoffs must state blocked scopes, actual gate epoch, completed steps, active manifest, running commands, remaining `UNKNOWN` items, active emergency permissions, and stop conditions.

The recipient must verify state from appropriate sources before continuing effect-producing actions. Do not rely solely on the previous shift saying "already frozen."

For status updates, use designated people and channels. Content must accurately reflect certainty level: blocking new local executions differs from having reconciled all external effects. Never put sensitive data or unverified hypotheses into broad communications.

### 12.3. Runbook completion criteria

An operational procedure may conclude when defined criteria are met and remaining work is handed off with clear owners. Do not erase uncertainty from reports just to change status.

Sample recovery completion criteria: fences are operating properly, no new violations within the planned observation window, the manifest has outcomes for every item, and open items have tracking decisions.

Closing the incident, closing runbook execution, and completing all remediation tasks may be distinct milestones. Record accurately which milestone was reached.

## 13. Testing and maintaining runbooks

### 13.1. Drilling with real failure scenarios

A readable document is not necessarily executable. Drills are needed to test access permissions, links, queries, parameters, outputs, and error branches.

| Drill scenario | What must be proven |
| --- | --- |
| Freeze command commits yet response lost | Operator looks up same command and reads back, does not arbitrarily send another decision |
| Gate is `FROZEN` yet worker caches `OPEN` | Runbook detects non-compliant path, does not report containment complete |
| Provider receives then times out | Holds `UNKNOWN` and exposure, does not swap key and replay |
| Stale manifest | Apply stops on expected version; does not overwrite new data |
| A job was deleted from queue | Reconciliation from source obligations still detects missing result |
| Approval expired while waiting | Recovery does not treat old approval as a permanent license |
| On-call account lacks write permission | Prepared privilege-grant/escalation branch exists, no arbitrary shared account used |
| Audit or evidence store fails | Does not report fake completion; identifies blocked parts and owner |
| Recovery batch stops midway | Can resume exact uncommitted part without creating duplicates |
| Handoff while `UNKNOWN` remains | Recipient knows precisely which obligations need reconciliation |

Effect-producing drills must run in permitted environments and scopes. Fault injection in real environments is used only with proper planning, bounds, and authority; an illustrative runbook does not grant permission to test on production.

### 13.2. Readiness criteria for documentation

- Someone outside the authoring team can locate the right procedure and complete the drill.
- All mandatory placeholders are mapped or tools reject unfilled placeholders.
- Permissions and escalation routes have been tested.
- Commands/queries match supported build, schema, provider, and policy.
- Every write action has readback, timeout branch, and stop conditions.
- No step relies on deleting history, bypassing permissions, or swapping keys to resolve `UNKNOWN`.
- Drill evidence and a list of known limitations exist.

Do not measure quality merely by length or command count. A concise procedure with clear decisions is usually more useful than long pages forcing operators to guess.

### 13.3. Update triggers and improvement

Update the runbook when changing the state machine, permissions, idempotency scope, schema, provider, control plane, or replay tools. Seemingly minor changes like altering the meaning of status `SENT` can break reconciliation steps.

After an incident or drill, turn unexecutable steps and false assumptions into action items with owners and completion evidence. NIST SP 800-61 Rev. 3 places incident response within broader risk management activities, supporting continuous improvement in detection, response, and recovery over time. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final).

Keep version history to know which procedure was used. When a runbook is no longer suitable, mark its limitations and provide a clear alternative handling path instead of letting an outdated doc appear ready.

## 14. Applied exercise

The system alerts that refund `R1` has two refund effects. Refund `R2` is still `APPROVED` in the queue, yet its approval belongs to an old revision. Refund `R3` was received by the provider, the app timed out, and it is `UNKNOWN`. An operator proposes deleting the failed jobs, resetting idempotency keys, and rerunning the batch.

Build a runbook for this scenario:

1. Write activation conditions, scope, and invariants to uphold.
2. Identify roles, permissions, and data sources requiring access.
3. Draft the freeze procedure with expected epoch, command ID, readback, and external guarantee limits.
4. Build the manifest from business data and describe how not to miss effects occurring before the alert window.
5. Classify `R1`, `R2`, and `R3` and state the data requiring verification for each decision.
6. Design reopening conditions, replay, and compensation actions; preserve obligation identity.
7. Write branches for timeout, stale manifest, missing permissions, and wrong-tenant discovery.
8. Define handoff info and evidence to declare the procedure complete.
9. Drill a committed command with lost response alongside a worker not yet obeying the freeze.

A passing solution enables an appropriately authorized person to execute steps within a clear scope, read back outcomes, and stop when conditions no longer hold. Success is proven by reconciled business states and effects, with remaining unknowns assigned clear accountability.
