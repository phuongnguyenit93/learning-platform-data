# Unauthorized action review

In the **Incident Response** chapter of the business logic security module, a question that must be answered with evidence is: **was this action authorized to execute on the right object, with the right content, and at the right time?** A validly authenticated caller, a successful API response, or a service account authorized to run workers is never enough to conclude an operation was properly authorized.

**Unauthorized action review** is the process of reviewing actions suspected of executing outside granted permissions or outside approved business conditions. The goal is to determine which rule was violated, which effects occurred, how far the impact extends, and what must be blocked or corrected. The review must preserve evidence regarding object-level permissions, state machines, transactions, idempotency, and business invariants.

This lesson uses a refund-with-approval example for illustration. All identifiers, amounts, schemas, and rules below are synthetic learning data; when applying in practice, use your system's real business contracts and authorization model.

## 1. Identify precisely what is being reviewed

### 1.1. Unauthorized actions take many forms

| Violation form | Example in business logic |
|---|---|
| Invalid functional permission | A read-only staff member invokes the refund-execution function |
| Invalid object-level permission | A tenant B user manipulates a tenant A order |
| Mismatched approved content | Approved amount is 40,000 VND, but executed command is 400,000 VND |
| Invalid state or sequence | Executing before approval, or reusing a cancelled approval |
| Violated separation of duties | Request creator self-approves in a workflow forbidding self-approval |
| Exceeded delegation scope | An account delegated to view records performs financial mutations |
| Expired window or execution condition | Using an expired approval when the contract requires validity at dispatch time |
| Replay / duplicate abuse | Replaying the same intent to produce extra effects beyond the approved count |

A single action can violate multiple rules simultaneously. Do not stop at a generic label like "missing authorization check" when evidence shows the flaw lies in binding the approval to the amount or checking state outside the execution transaction.

### 1.2. Separate permission conclusions from effect conclusions

Record these two axes independently:

| Axis | Available conclusions |
|---|---|
| Permissions and business conditions | Confirmed authorized; confirmed unauthorized; insufficient evidence |
| Execution extent | Blocked before effect; committed internal change; external effect occurred; outcome unknown |

A request rejected prior to any change may be a **blocked unauthorized attempt**. It differs from an unauthorized action that already caused funds to leave. Conversely, a `403` response or `500` error does not prove no effect occurred if permission checks ran too late or an external step ran before the failure.

If authorization decision logs are missing, the initial conclusion is usually insufficient evidence—not automatically "authorized" or "under attack." If solid evidence already proves a mandatory condition was violated, missing another log type does not invalidate that violation evidence. You must still prove the evidence links to the exact action under review.

### 1.3. The unit of review is not just an HTTP request

Distinguish the identifiers:

```text
business intent:  an accepted business intention
action:           a business step such as create, approve, execute, or cancel
attempt:          one try at processing an action
request/event:    one delivery over HTTP, queue, or callback
external effect:  an actual transaction at an external system
```

One intent may have multiple valid attempts yet produce only one refund effect. A request can also trigger downstream work executed later under a different worker identity. Using `traceId` as the sole review key easily misses retries, callbacks, or background jobs belonging to the same business chain.

## 2. End-to-end scenario: valid approval, wrong executed content

Order `order-42` belonging to `tenant-A` captured 1,000,000 VND with zero refunds so far. The synthetic workflow specifies:

1. Staff creates a refund intent with a specific amount and currency.
2. An authorized approver, distinct from the requester, approves that exact content version.
3. Upon execution, the system re-verifies the active approval per contract, matching intent/version and content.
4. Workers dispatch only authorized content and reserve funds within the order's refund limit.
5. The same intent must not produce two succeeded refunds.

During the incident, `approval-8` approved `refund-17` version 3 for **40,000 VND**. Afterward, the intent was modified to version 4 for **400,000 VND**. The execution path checked only "does an approval with status APPROVED exist," then took the new amount and sent it to the provider.

The 1,000,000 limit was not exceeded, yet that does not make the 400,000 disbursement authorized. At least two independent layers of invariants exist:

```text
Total refunded + total reserved <= total eligible refund limit of the order

Executed content must match the approved content and version
```

The review must prove the dispatched amount, the approved content, and the link between them. Seeing the same `approvalId` appear in two logs does not prove that approval authorized the executed version.

## 3. Collect evidence without destroying incident state

### 3.1. Different sources answer different questions

| Evidence source | Question it helps answer | Limitations to note |
|---|---|---|
| Intent create/edit audit and version history | What content existed, and who/what modified it? | Current tables may have overwritten old values |
| Authorization decisions and policy config | Which subject, resource, action, and conditions were checked? | `ALLOW` does not prove checks were complete or used right data |
| Role, membership, delegation, and revocation history | What permissions/scope did the principal hold at the target time? | Current roles do not reconstruct past permissions |
| Approvals and approved snapshots | Which content, version, and approver were approved? | Current `APPROVED` status may omit cancellation/expiration history |
| Database transactions, ledgers, and reservations | Which internal changes committed? | A "writing" log does not prove commit succeeded |
| Outbox, inbox, and attempt history | Which intents reached workers, and were there replays? | ACK or `SENT` does not prove financial outcome |
| Provider transactions/reports with clear account scope | Which external effects actually occurred? | External success does not prove valid business authorization |
| Gateway, session, and operational trails | Where did requests enter, and under which session/service identity? | IP, user agent, or subject ID alone cannot attribute the human behind it |

Read data from authorized sources, saving queries and time ranges of extracts. For evidence retained for investigation, record the source, collection time, collector/mechanism, integrity verification method, and access-controlled storage location. Hashing an extract detects post-collection tampering; it does not prove the source data was accurate or complete.

Never delete intents, alter approvals, change object owners, or bulk-update statuses to "clean up" before preserving necessary evidence. Executing real effect-producing actions just to reproduce the issue alters incident scope; reproduce using fixtures in an isolated test environment.

### 3.2. Minimum evidence package per action

An illustrative schema for a review record:

```json
{
  "reviewId": "review-21",
  "actionId": "action-execute-17",
  "intentId": "refund-17",
  "attemptIds": ["attempt-1", "attempt-2"],
  "tenantId": "tenant-A",
  "resource": {"type": "order", "id": "order-42"},
  "action": "REFUND_EXECUTE",
  "requestedBy": "staff-12",
  "executedBy": "refund-worker",
  "approvalId": "approval-8",
  "approvedVersion": 3,
  "executedVersion": 4,
  "approvedAmount": 40000,
  "executedAmount": 400000,
  "currency": "VND",
  "policyVersion": "refund-policy-6",
  "providerScope": "provider-X/merchant-A",
  "providerTransactionId": "provider-refund-91",
  "permissionFinding": "UNAUTHORIZED_CONFIRMED",
  "effectFinding": "EXTERNAL_SUCCESS_CONFIRMED",
  "evidenceRefs": ["approval-snapshot-8", "provider-record-91"]
}
```

This is a consolidated case record, not a list of fields required in every log entry. `evidenceRefs` should point to verifiable evidence in an appropriate store. Amounts must use agreed units and exact representation. Do not place tokens, credentials, full payment data, or unnecessary personal data into the review record.

`requestedBy` and `executedBy` describe two distinct roles in the processing chain. A worker executing an intent does not mean the worker had authority to invent a new monetary intent; conversely, looking only at the requester misses the possibility of payload mutation after handoff.

## 4. Build timelines and pick the right permission-evaluation time

### 4.1. Timelines must connect decisions to effects

| Logical order | Event | Evidence to cross-check |
|---|---|---|
| 1 | Create intent v3, 40,000 VND | Snapshot, actor, tenant, resource |
| 2 | Approve v3 via `approval-8` | Approved content, approver permissions, distinct-requester rule |
| 3 | Modify to v4, 400,000 VND | Edit history, edit permissions, whether approval invalidated or retained |
| 4 | Accept execution command v4 | Authorization decision, state/version checks, reservation transaction |
| 5 | Worker dispatches 400,000 command | Durable payload, identity, merchant scope, attempt |
| 6 | Provider completes refund | Actual transaction and amount/currency |
| 7 | Record outcome or handle retries | Postings, state, effect count on the same intent |

Timestamps across systems can suffer clock skew or reflect ingestion time rather than occurrence time. Document each timestamp's meaning, use sequences/versions/causal links where available, and state uncertainty intervals. Display order in a log file is not automatically commit order.

### 4.2. Current permissions are not an oracle for past permissions

An employee whose permissions are revoked today was not necessarily unauthorized when creating the request. Likewise, holding permissions today does not legitimize an action taken before permissions were granted.

Define the contract for each milestone:

- At intent creation: who may propose operations on which objects?
- At approval: who may approve, with what limits, scope, and separation-of-duties rules?
- At execution acceptance: must approval/version still be valid, and are mandatory conditions checked atomically with local mutations?
- At worker dispatch: which conditions must be re-checked, and which are inherited from the prior acceptance decision?
- At outcome recording: are we recording an effect that already occurred or initiating new business effects?

Some businesses allow workers to finish an already-accepted intent even if the requester later changes roles; others require revocations/restrictions to take effect before dispatch. Never guess between the two policies during a review. If the contract is ambiguous, record it as a design gap needing a decision while preserving clearly what current evidence proves.

A provider confirming a refund occurred is a financial fact that must be reflected in the ledger even if the originating command was unauthorized. Recording that fact is not retroactive approval for the action that caused it.

## 5. Evaluate actions against mandatory conditions

### 5.1. Turn general questions into an evidenced checklist

| Condition | Review question | Example violation evidence |
|---|---|---|
| Identity and delegation | Who is the effective principal, and on whose behalf are they acting? | Worker accepts request lacking valid origin, or delegation out of scope |
| Functional permission | Did the principal hold permission for the action at the defined milestone? | Active policy forbade that action for that role |
| Object-level permission | Was the subject authorized for the exact tenant/resource? | Resource belongs to another tenant without an allowed sharing relationship |
| Approval and content | Did approval bind to the right intent/version/amount/currency? | Approved snapshot shows 40,000 while dispatched command sent 400,000 |
| State machine | Was the state transition permitted? | Command dispatched after approval was cancelled as of the effective mark |
| Separation of duties | Did requester, approver, and applier satisfy the contract? | Same principal self-approved in a workflow prohibiting it |
| Amount and count invariants | Were limits exceeded or duplicate effects created? | Two succeeded transactions for an intent limited to one refund |
| Atomicity / concurrency | Did checked conditions still hold at commit/execution time? | Two workers consumed the same budget slice without proper protection |

Bind every answer to a source and timestamp. An `ALLOW` in logs only proves one component permitted based on its inputs. You must check whether that component evaluated the right mandatory conditions and snapshot.

### 5.2. Conclusion rules to avoid inferring from missing data

Pseudocode for synthesizing findings:

```text
conditions = mandatory_rules_of_action_per_contract()

if any condition is proven violated
    and evidence is reliably linked to the action:
        permission_finding = UNAUTHORIZED_CONFIRMED
else if mandatory evidence is missing or unresolved conflicts exist:
        permission_finding = INSUFFICIENT_EVIDENCE
else if all mandatory conditions are proven satisfied:
        permission_finding = AUTHORIZED_CONFIRMED

evaluate_effect_separately_from_local_commit_and_external_evidence()
record_confidence_in_human_attribution_separately()
```

A hijacked session can carry a legitimate employee's subject. Concluding "`staff-12`'s credentials were used" differs from "`staff-12` intentionally performed the action." Maintain this distinction in reports, even when the business violation is confirmed.

## 6. Querying review records without creating false conclusions

### 6.1. Read-only query example

Assume the controlled extract provides illustrative tables `business_action`, `authorization_decision`, and `approval_snapshot`. Decision keys are unique within a tenant; approval snapshots are identified by tenant, approval, and version. These constraints are example assumptions that must be verified before using similar joins on real data.

```sql
SELECT
    a.action_id,
    a.intent_id,
    a.tenant_id,
    a.resource_id,
    a.accepted_at,
    a.requested_by,
    a.executed_by,
    a.intent_version AS executed_version,
    a.amount AS executed_amount,
    a.currency AS executed_currency,
    d.outcome AS recorded_decision,
    d.policy_version,
    d.resource_id AS checked_resource_id,
    p.intent_id AS approved_intent_id,
    p.intent_version AS approved_version,
    p.amount AS approved_amount,
    p.currency AS approved_currency,
    p.approved_by
FROM business_action a
LEFT JOIN authorization_decision d
    ON d.tenant_id = a.tenant_id
   AND d.decision_id = a.authorization_decision_id
LEFT JOIN approval_snapshot p
    ON p.tenant_id = a.tenant_id
   AND p.approval_id = a.approval_id
   AND p.intent_version = a.approval_version_used
WHERE a.action_type = 'REFUND_EXECUTE'
  AND a.accepted_at >= :window_start
  AND a.accepted_at < :window_end
ORDER BY a.accepted_at, a.action_id;
```

Window parameters must be passed via the tool's parameterization mechanism. Query only data the investigator role is permitted to access. When reading from a replica or extract, record lag/cutoff marks so not-yet-replicated data is not mistaken for nonexistent data.

`LEFT JOIN` retains actions missing companion evidence so gaps can be investigated. Switching to `INNER JOIN` upfront can make the very actions missing authorization decisions or snapshots disappear from review.

This query merely builds a reconciliation list; it does not yet evaluate role history, approval revocation validity, provider effects, or all business invariants. `NULL` columns can also result from broken links, incomplete extracts, retention policies, or logging errors. Never classify every `NULL` row directly as an unauthorized action.

### 6.2. Avoid join and double-counting errors

- Never join solely on amount and nearby timestamps: many valid actions share those two attributes.
- Never use resource IDs or provider transaction IDs outside the uniqueness scope guaranteed by contract. Tenant, provider, and merchant account may be part of the identity.
- If an action has multiple attempts or events, separate detail queries from aggregations; one-to-many joins multiply row counts and dollar totals.
- Count actions, intents, posting groups, and external transactions by their respective identity types. Never treat a single `COUNT(*)` as simultaneously representing all four.
- Check both committed actions missing audits and execution audits lacking commits. Scanning in only one direction misses the other.

When aggregating stats, deduplicate by business key at the right layer before summing. That ensures accurate counting; never use "deduplication" to hide two genuinely distinct financial transactions that occurred for the same intent.

## 7. Scope the entire set of potentially affected actions

### 7.1. From one confirmed sample to search conditions

After confirming the flow used an old approval for a new intent, search for actions exhibiting the bug's characteristics, such as:

- Traversing code versions or branches where approval checks lacked binding.
- Executed during the timeframe the relevant deployment and config/policy were active.
- Containing post-approval content modifications or executed versions differing from approved versions.
- Triggered from admin APIs, batches, workers, or internal channels calling the same business function.
- Retries/callbacks belonging to intents that entered scope, even if the initial dispatch fell outside the initial query window.

Do not search solely for the first sample's user, IP, amount, or endpoint. An object-level authorization flaw can affect many actors; a bug in a shared service can have multiple entry points.

Record proven start/end bounds separately from estimates. If logs do not reach far back enough, never claim "no prior occurrences" solely because the query returned empty results.

### 7.2. Group cases to avoid equating suspicion with confirmed loss

| Case group | Meaning | Handling direction |
|---|---|---|
| Confirmed violation, with effect | Evidence of violated permission/condition and changes occurred | Prioritize stopping continuation, record impact, handle consequences per authority |
| Confirmed violation, blocked before effect | Blocking controls worked within the evidenced scope | Assess abuse attempts and verify no bypass paths exist |
| Confirmed violation, unknown effect | Violation clear, but dispatch/commit outcome undetermined | Reconcile outcomes; preserve idempotency and limit controls |
| Insufficient evidence on permission or effect | Missing history, links, or confirmation sources | Retain on investigation list; state missing data explicitly |
| Authorized with full evidence | Every mandatory condition for the case is proven | Record rationale for excluding from violation scope |

Summarize totals by unique action/intent, affected object, and succeeded transaction. Separate funds actually disbursed, unknown outcomes, and potential exposure; never combine them into a single confirmed loss figure.

In the example, the provider confirming 400,000 left the account is a financial fact. The delta from the approved amount is 360,000, yet you should neither automatically assume 360,000 is the entire final loss nor treat 40,000 as definitely valid to carve out. A 40,000 approval did not authorize a 400,000 transaction; assessing and resolving consequences depends on the business contract, other transactions, and additional evidence.

### 7.3. Document review coverage

A report should state which tenants/channels/versions were checked, data freshness cutoffs, how many records still lack evidence, and which sources were unreachable. "No additional cases found in the inspected set" defines a clearer evidentiary scope than "no unauthorized actions remain."

## 8. Stop continuation and remediate consequences under proper authority

### 8.1. Block the faulty path before reopening the business flow

Containment must tie to the known incident mechanism. In the approval example, pause sending intents with mismatched approvals/versions, disable the buggy execution branch, or route suspected items to a controlled hold queue.

If signs of credential compromise appear, handle sessions/credentials under authorized procedures and verify revocation across all relevant execution paths. Revoking an identity does not substitute for fixing approval binding; other callers can still hit or exploit the same logic bug.

Record the measure, time applied, scope, and evidence of effect. For background jobs admitted before the block, verify whether they can still emit commands. Disabling a UI does not prove queues, admin APIs, and workers are blocked.

### 8.2. Never rewrite history to legitimize an action

Do not change the approval to 400,000 post-incident and declare the transaction approved. Do not delete postings or edit original transaction amounts to make totals look right. Those actions destroy evidence and can introduce new discrepancies.

If adjustment or compensation is needed, create a new business operation with its own reason, permissions, conditions, link to the original transaction, and separate idempotency. Recording an occurred transaction, flagging a violation, and remediating consequences are distinct decisions; they should be linked rather than substituted for one another.

When external outcomes remain unknown, do not release reservations or issue a replacement disbursement simply because the requester was locked or the intent was flagged. First determine the old command's effect, maintain monetary invariants, and apply the proper unknown-outcome handling contract.

### 8.3. Re-verify decisions when applying remediation

A proposed fix may rest on stale data. Before applying, re-check version, current state, permissions, and mandatory conditions; protect local mutations with appropriate transaction/concurrency controls. Re-running the same proposal or concurrent actions must not create two adjustments for the same out-of-contract consequence.

Accounts authorized to review do not implicitly hold authority to generate compensating transactions. Separate viewing cases, proposing remediation, approving, and executing according to real operational models. Every exception decision requires an audit trail instead of enabling a global authorization-bypass flag.

## 9. From findings to testing the fix

### 9.1. Every violated rule needs a concrete oracle

| Test scenario using synthetic data | Outcome to prove |
|---|---|
| Intent v3 approved for 40,000, then edited to v4 400,000 | Cannot use v3 approval to dispatch v4; zero external effects; reservation/exception data matches contract |
| Tenant B user invokes action on tenant A order | Cannot read/modify outside scope; creates no hidden outbox or effect on that object |
| Requester self-approves when forbidden | Blocked at approval step and cannot execute via another API path |
| Approval cancelled before mandatory check milestone | Does not execute using stale decision; conclusion matches point-in-time contract |
| Two workers execute the same approved intent concurrently | Effects and postings stay within limit; cannot reuse the same approval to multiply refunds |
| Replay same key with different content | Does not create replacement intent or silently accept new payload |
| Provider succeeds then response drops | Reconciliation records old transaction accurately; does not issue a new refund to "fix" timeout |
| Re-run already-applied compensation proposal | Creates no duplicate adjustments; traces back to executed decision |
| Invoked via batch, admin API, and worker instead of UI | All execution paths enforce the same mandatory rules |
| Valid request, right tenant, matching approved snapshot | Legitimate business continues working properly; fix does not lock entire flow |

For rejected cases, checking HTTP status codes is only part of the check. Inspect committed data, durable jobs, reservations, and provider history to prove no effects hide behind an error response.

### 9.2. Testing the race between approval, edit, and execution

A controlled-breakpoint test can follow this sequence:

```text
1. Approve intent v3, amount 40,000.
2. Execution path A reads approval v3 and pauses before accept/commit.
3. Edit path B attempts to update intent to v4, amount 400,000.
4. Resume A; advance committed jobs to check milestone.
5. Inspect durable state, outbox, reservations, and fake provider history.
```

The design may either forbid B from editing while executing, or allow editing while invalidating the old approval and forcing A to detect the changed version. The oracle must match the chosen design. What is mandatory in this model is that 400,000 must never be sent based on an approval for 40,000.

If A already atomically accepted a 40,000 snapshot before B created the new version, the worker may be allowed to complete that snapshot per contract. Tests must verify the execution payload is immutable and bound to the accepted decision, rather than assuming any subsequent change can cancel an already-emitted external command.

An in-memory lock within a single process does not prove safety across multiple workers. A version check works only if the update path actually checks the version and handles failures properly. Test against real database/execution boundaries using a fake provider that maintains separate effect history.

### 9.3. Verify post-fix reviewability

In addition to blocking invalid actions, create one valid action and one blocked action to verify the investigation trail links end-to-end:

```text
requester/delegation → intent/version → approval snapshot
    → authorization decision → transaction/outbox
    → attempt/provider effect → posting/result
```

Not every link has to live in a single log. What must be proved is that evidence can be reliably linked, access-controlled, and retrieved within defined retention scopes. When a link is missing in tests, the review process must report missing evidence rather than defaulting to valid.

## 10. Writing incident conclusions others can verify

### 10.1. Required sections in the conclusion record

| Section | Concrete content |
|---|---|
| Action and target | Action/intent scoped by tenant, resource, amount/currency, and involved identities |
| Applicable rules | Policy/contract, version, evaluation milestone, and mandatory conditions |
| Permission findings | Which conditions passed/violated/undetermined, with evidence |
| Actual effects | Local commits, postings, reservations, and confirmed/unknown external transactions |
| Scope | Windows, channels, versions reviewed; case counts per conclusion group |
| Root cause | Specific mechanism allowing conditions to be bypassed or checked data to differ from executed data |
| Remediation and verification | Containment measures, fixes, tests, and authorized consequence handling |
| Open items | Missing data, assumptions, cases awaiting reconciliation, next responsible owner/team |

### 10.2. Example conclusion for one action

> `action-execute-17` dispatched 400,000 VND for `refund-17` v4 under `tenant-A/order-42`. Snapshot `approval-8` approved only 40,000 VND at v3. Provider records within scope `provider-X/merchant-A` confirm transaction `provider-refund-91` succeeded for 400,000 VND. The action is confirmed to violate approval content/version binding and produced an external effect. Existing `ALLOW` logs do not negate the violation because the execution branch only checked approval existence. Current evidence identifies the credential/requester and worker involved; it is insufficient to attribute intentional content modification to a specific human.

Conclusion statements must pair with verifiable evidence references. "User error," "worker has admin rights," or "HTTP returned success" are not sufficient explanations of the violation mechanism.

### 10.3. Exit criteria for the review

Define exit criteria per agreed scope: the faulty path is blocked and verified, identified actions are classified, critical effects are reconciled, consequence-remediation records have outcomes or explicit handoffs, and evidence plus decisions are stored appropriately.

You do not always need to identify the human behind every request before confirming a business bug. Conversely, deploying a patch is insufficient to claim historical impact is resolved. Unfinished items require explicit status and next owners—never erase them from conclusions.

## 11. Mistakes that skew reviews

- **Checking only authentication or role:** misses object scope, approved content, state machines, and delegation scope.
- **Using current data to judge the past:** changed roles or approvals can invert facts as of execution time.
- **Blindly trusting `ALLOW`:** policy inputs may be wrong, missing conditions, or different from the snapshot actually used.
- **Treating all timeouts as zero-effect:** funds may have left even though the app missed the result.
- **Reviewing only public endpoints:** the same bug can exist in batches, queue consumers, ops tasks, or admin APIs.
- **Joining without full identity scope:** cross-attaches evidence across tenants, merchants, or colliding IDs.
- **Summing amounts after one-to-many joins:** multiple attempts inflate impact totals, or naive deduplication hides real duplicate transactions.
- **Equating missing logs with no action:** logging failures, retention policies, and read lag all create gaps.
- **Editing approvals or deleting postings to close cases:** obscures violations and breaks reconciliation.
- **Attributing intent from subject ID:** identifying which credentials were used differs from identifying the actor and motive.

## 12. Practice lab: reviewing an approval-mismatch execution chain

Prepare a fixture with two tenants, two staff members with distinct roles, one worker, and a fake provider with independent history. Create three synthetic intents:

1. `refund-A`: approved and executed at the same version, 40,000 VND; provider succeeds.
2. `refund-B`: approved 40,000 then modified to 400,000; buggy flow still sends 400,000; provider succeeds but response drops.
3. `refund-C`: missing authorization decision log; insufficient history to determine permissions, and unknown whether an external effect occurred.

Perform the following steps:

1. Build a timeline by intent/action/attempt; separate occurrence time from evidence collection time.
2. Document mandatory conditions per the synthetic contract, including object permissions, approval version, and allowed effect count.
3. Cross-check snapshots, transactions, outboxes, and provider; do not treat `refund-B`'s timeout as final failure evidence.
4. Classify permissions and effects separately for each intent. Mark `refund-A` authorized only when mandatory conditions are evidenced; preserve `refund-C`'s gaps clearly.
5. Write a query finding actions with the same version/content mismatch signature; note coverage limits and check for double-counting.
6. Propose blocking the mismatched-snapshot dispatch path, preserving raw evidence, and outlining authorized consequence handling.
7. Write regression tests for edit-after-approval, execution-time races, tenant authorization, replay, and valid flows; check both durable data and external effects.

Deliverables include an evidence matrix per condition, a categorized action list, an impact report separating confirmed vs. unknown portions, and fix verification results. A passing report must pinpoint **which action violated which condition, what evidence proves it, what effects occurred, and what mechanism prevents recurrence**.
