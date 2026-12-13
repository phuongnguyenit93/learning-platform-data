# Financial control evidence

In the **Compliance** chapter of the business logic security module, **financial control evidence** is evidence that enables an authorized party to verify that a money-related control has been designed, enforced, and monitored within the proper scope. For example: did a refund have proper approval, were limits preserved under concurrent execution, did one intent create duplicate money movement, and were external transactions reconciled?

A summary table with neat balances or a log line saying `ALLOW` is not enough to answer those questions. Evidence must connect **business rule → authorized decision → committed change → actual effect → verification and exception-handling outcome**. This chain must protect object-level authorization, state machines, transactions, and idempotency, while enabling detection of price tampering, approval bypass, unauthorized actions, or duplicate processing.

This lesson focuses on how to construct technical evidence for financial controls in applications. All amounts, schemas, identifiers, and reporting periods are synthetic examples; actual control and retention requirements must be drawn from authoritative policies applicable to the system. An isolated technical evidence package does not by itself establish compliance with all obligations.

## 1. Evidence must bind to a verifiable claim

### 1.1. Distinguishing design, operation, and outcome

| Evidence type | Claim it supports | Example | What remains unproven from this source alone |
|---|---|---|---|
| Control design | The system has defined rules and protective mechanisms | Approval specification bound to amount/version, database constraints | Does not prove every transaction in the period went through the mechanism |
| Control testing | Mechanisms behave properly in tested scenarios | Post-approval amount mutation test, duplicate callback test | Does not prove operational data has no exceptions |
| Period execution | How specific actions were controlled | Approved snapshot, authorization decision, committed transaction/outbox | Does not by itself prove external funds moved successfully |
| Outcome and reconciliation | Internal records match real effects; discrepancies are identified | Provider transaction, posting, reconciliation report, exception record | Does not legitimize a monetary command that lacked authority |
| Review and exception handling | Assigned person/mechanism evaluated and addressed issues | Conclusion, adjustment approval, re-verification evidence | Closing a ticket does not by itself prove the discrepancy is gone |

A control may be well designed yet bypassed in an admin API or batch job. Passing tests may only exercise a single worker while production runs multiple concurrent workers. An evidence package should specify which layer of claim each artifact supports.

### 1.2. Properties of useful evidence

- **Relevant:** directly addresses the control objective, target object, and action type.
- **With provenance:** shows where the data came from, how it was collected, and by whom/which mechanism.
- **Complete in scope:** has a basis for determining the target transaction population, not just convenient rows.
- **Accurate:** amounts, currencies, identities, states, and aggregations are interpreted properly.
- **Point-in-time accurate:** distinguishes occurrence, commit, observation, and extraction timestamps.
- **Traceable:** links summary totals back to detailed transactions and original evidence.
- **Protected:** restricts edits/deletes and access; detects tampering via the chosen mechanism.
- **Repeatable:** a reviewer can reproduce calculations or understand why results change when sources update.

Zero error logs do not mean zero discrepancies. Signatures or hashes also do not by themselves prove input data represents business truth. These properties reinforce one another.

## 2. Running model: refunds with approval and limits

### 2.1. Locking down the rules to prove

Suppose order `order-42` belongs to `tenant-A` and has captured 1,000,000 VND. In this model:

1. Each refund intent has a durable identity and payload consisting of order, tenant, amount, currency, and version.
2. An authorized person must approve the exact content snapshot; the creator cannot self-approve.
3. Upon accepting execution, the system checks object-level authorization, approval validity, and state preconditions per contract.
4. Funds awaiting an outcome are reserved; an indeterminate outcome must not be automatically treated as a terminal failure.
5. The same intent may produce only one successful refund in this model.
6. When the provider confirms success, internal records must reflect that exact transaction, even if the original command is found to violate policy.

Let `R` be the order's total allowed refund limit, `F` be the total recorded successful refunds, and `P` be the total currently reserved:

```text
R = 1,000,000 VND in fixture
F >= 0
P >= 0
F + P <= R
Available to accept additional refunds = R - F - P
```

This is an internal limit-management invariant. `F` must still be reconciled against external effects to detect already-refunded amounts not yet posted, or posted amounts not yet confirmed externally in a matching manner.

### 2.2. An illustrative dataset at cutoff

| Record | Content | State at cutoff | Expected recording and reservation |
|---|---|---|---|
| `refund-1` | Approved and executed 40,000 VND | Provider succeeded, local `SUCCEEDED` | One refund posting group for 40,000; no remaining reservation |
| `refund-2` | Approved and sent 50,000 VND | External outcome unknown, local `PENDING` | Not recorded as succeeded; 50,000 reserved and reconciliation work open |
| `refund-3` | Approved 20,000 VND | Provider confirmed terminal failure per contract | No successful refund posting; reservation released exactly once |
| Attempt `attempt-denied-4` | Used 40,000 approval to request 400,000 VND | Blocked before execution acceptance | No provider/outbox execution command or reservation generated by this attempt |

At that cutoff, local state must have `F = 40,000`, `P = 50,000`, and 910,000 VND available. The 50,000 with an unknown outcome must neither be added to confirmed successful refunds nor treated as zero obligation and arbitrarily released.

A blocked attempt may only have a request/decision record without creating a refund intent. Therefore, “all intents” is not a complete denominator for a control that records denied attempts.

## 3. Building a control and evidence matrix

### 3.1. From objectives to verification sources

| Control objective | Rule to verify | Primary evidence | Signals requiring investigation |
|---|---|---|---|
| Authorized execution | Subject is authorized for action and exact tenant/resource at the defined point | Authorization decision, permission/delegation history, and object snapshot | `ALLOW` for wrong-tenant resource; missing required authorization basis |
| Approved content integrity | Executed intent/version/amount/currency match the approved snapshot | Approval snapshot and durable execution payload | Approved 40,000 but sent 400,000; used revoked approval |
| Segregation of duties | Creator and approver satisfy the contract | Effective identities, delegation chain, approval decision | Self-approval via unauthorized account or alternate path |
| Within limits | Limit checks and updates are protected against races | Reservation, point-in-time totals, transaction/version, concurrency tests | Negative reservation, `F + P > R`, two workers spending the same limit |
| No duplicate effects | Same intent has the contractually permitted number of monetary transactions | Business identity, attempt, idempotency scope, and provider history | Two successful transactions for one intent |
| Complete and accurate recording | Confirmed effects have corresponding accurate records | Provider transaction, posting group, and source linkage | Unrecorded transaction; posting with wrong amount/currency |
| No missed discrepancies | Reconcile the proper population and handle mismatches | Scope manifest, per-identity results, watermarks, and exceptions | Report lists only matched rows; checkpoint skips unprocessed records |
| Authorized remediation | Adjustments are approved and not applied twice | Exception record, adjustment decision, original transaction link | Retroactive approval edit; deleted posting to hide mismatch |

Each row must define the owner/team, verification method, policy-driven cadence, data scope, and criteria for pass / fail / insufficient evidence. Do not arbitrarily pick a review cadence or retention period and treat it as a universal requirement for every system.

### 3.2. Define conclusion criteria before generating reports

- **Pass within inspected scope:** sufficient evidence exists and control rules are satisfied.
- **Confirmed exception:** evidence shows a condition was violated; must specify identity, impact, and remediation.
- **Insufficient evidence:** missing sources, cutoffs, or links needed to reach a conclusion.
- **Not yet ready for terminal conclusion:** e.g., transaction still in flight within a contractually acceptable window; still verify reservation, record age, and follow-up schedule.

A valid `PENDING` state at cutoff is not automatically a failure of every control. However, a record stuck past policy limits or lacking durable reconciliation work may be an exception. State conditions explicitly rather than painting everything green or treating all intermediate states as errors.

## 4. Generating evidence at the right transaction boundaries

### 4.1. Connecting meaningful identities

```text
tenant + resource + business intent + version
    → approval snapshot + authorization decision
    → transaction/reservation + outbox work
    → attempt + provider/merchant scope + external transaction
    → posting group + reconciliation result
    → exception/remediation decision if applicable
```

Keep requester, approver, execution identity, and adjustment applier distinct. A worker having technical permission to call the provider does not replace the business decision authorizing a refund. If valid delegation or impersonation exists, you must be able to trace the original identity, effective identity, and contractually allowed scope.

Do not use `traceId` as the sole identity of an intent; retries or callbacks may carry different traces. Provider transaction IDs must include the scope within which the ID is unique, such as provider and merchant account.

### 4.2. Recording acceptance intent and evidence alongside local state changes

In a model where related records live in the same database transaction, an acceptance flow can be specified as follows:

```text
BEGIN TRANSACTION
    read/lock or check version of intent and limit data
    verify tenant, authorization, state, and approved snapshot
    check F + P + new_amount <= R
    write execution intent with accepted payload
    write reservation
    write outbox dispatch job
    write durable record/event for acceptance decision
COMMIT

worker reads committed outbox
    → calls provider per identity/idempotency contract
    → records outcome per specified protocol
```

The acceptance event here proves the local decision and data committed when it actually sits inside that transaction; it does not prove the provider refunded the money. Logging `SUCCESS` before commit and then rolling back creates false evidence if reports do not distinguish them.

If audit events are shipped asynchronously to another system, specify the authoritative durable source, replayability, missing-event detection, and lag controls. Outbox entries may be delivered multiple times; consumers must preserve event identities to deduplicate with proper semantics. Never treat “sent a message once” as guaranteeing atomic commit across all storage systems.

For denied requests, the business transaction may roll back or never start. If denial evidence is required by the control, that write path must be designed not to disappear with the rollback. Behavior when minimum evidence cannot be written must have a clear policy, be testable, and never silently degrade auditability.

### 4.3. Collect enough fields to verify, not indiscriminately

An illustrative event for a reconciliation outcome:

```json
{
  "eventId": "recon-event-72",
  "eventType": "REFUND_RECONCILED",
  "schemaVersion": 1,
  "tenantId": "tenant-A",
  "intentId": "refund-1",
  "intentVersion": 3,
  "approvalId": "approval-11",
  "policyVersion": "refund-policy-6",
  "amountMinor": 40000,
  "currency": "VND",
  "providerScope": "provider-X/merchant-A",
  "providerTransactionId": "provider-refund-91",
  "postingGroupId": "posting-refund-1",
  "result": "MATCHED",
  "observedAt": "2026-11-01T02:00:00Z",
  "evidenceRefs": ["provider-extract-91", "posting-snapshot-31"]
}
```

In this fixture, the minor unit used for VND is one dong. For other currencies, take representation rules from the data contract; do not assume every currency has two decimal places. Use exact numeric types or integers in the agreed unit, never floating-point numbers for summing money.

`result: MATCHED` must be accompanied by the ability to re-verify both sides, not just a label. Do not log credentials, tokens, full card data, or unnecessary personal data in events. References to an access-controlled source are usually preferable to copying full sensitive payloads into every log.

## 5. Proving scope and completeness of the dataset

### 5.1. Choose clear transaction populations and timestamps

The populations below can differ:

| Inspection population | Appropriate question |
|---|---|
| Intents accepted in the period | Were the period's acceptance decisions properly authorized/approved? |
| External transactions occurring in the period | Were all monetary effects of the period identified and reconciled? |
| Records open at cutoff, including carry-overs from prior periods | Are reserved funds and unknown obligations properly managed? |
| Denied request attempts in the period | Do denials have evidence and truly produce no side effects? |
| Adjustments applied in the period | Were consequences fixed with proper authority, content, and no duplication? |

Do not take the set of intents created in the period and claim it covers every refund that occurred in the period. Older intents may execute late; external transactions may also lack a local counterpart due to bugs or data recovery.

Define the window—for example `[period_start, period_end)`—timezone, and timestamp semantics used for filtering. Distinguish `occurred_at`, `committed_at`, `observed_at`, and export time. Half-open intervals (inclusive start / exclusive end) avoid double-counting boundary events across periods, but do not by themselves solve late-arriving data or clock skew.

### 5.2. Reconcile in multiple directions, not just listing matched pairs

At minimum, cover the directions relevant to the control objectives:

```text
Local intent → approval/authorization → provider → posting
Provider effect → corresponding local intent and posting
Financial posting → business source and matching effect evidence
Denied request → check for absence of unauthorized side effects
Exception → remediation decision and re-verification result
```

Scanning from local to provider finds outcomes for known intents. Scanning from provider to local detects unrecorded transactions, including cases where local data was lost. Scanning from postings back to sources finds recordings lacking a proper basis. Using a join that returns only matched rows hides from the main report the very discrepancies you need to see.

When external systems have publication latency, define watermarks, lookback windows, and how late updates are detected per contract. Keep unknown records in the tracked population; do not treat a single `NOT_FOUND` as conclusive proof of no effect.

### 5.3. Snapshots and checkpoints are part of the evidence too

Reading intents, reservations, and postings at different times can produce a combination that never actually existed. Use an appropriate internal snapshot or record sufficient version/timestamp data for interpretation. Databases and providers usually lack a shared read transaction, so reports must state the cutoff, latency, and cases not yet ready for final reconciliation.

For batch jobs, checkpoints must show which parts were processed and which work remains durably queued. If a job stops mid-batch, resuming must neither skip identities nor reapply adjustments. Reconcile the expected set of identities, not just total iterations: double-counting one intent can mask dropping another.

## 6. Verifying amounts and postings without over-extrapolating

### 6.1. Distinguish requests, effects, and ledger lines

One intent can have multiple requests due to retries while still producing only one successful refund transaction. One business posting can consist of multiple debit/credit lines. Therefore, clearly specify what is being counted:

- Distinct intents by tenant/business scope.
- Attempts or deliveries.
- Actual successful external transactions by provider/merchant scope.
- Business posting groups and their constituent ledger lines.

Two requests do not automatically mean two refunds; one posting group does not by itself prove only one external transaction occurred. Counting at the right layer is a prerequisite for meaningful reports.

### 6.2. Example query to detect missing postings

Suppose an extract contains `refund_intent` and `refund_posting_group`, with intent identity unique within a tenant. The following illustrative query finds intents accepted in the period that are currently marked succeeded yet lack a successful refund posting group:

```sql
SELECT
    i.tenant_id,
    i.intent_id,
    i.amount_minor,
    i.currency,
    i.accepted_at,
    i.state
FROM refund_intent i
WHERE i.accepted_at >= :period_start
  AND i.accepted_at < :period_end
  AND i.state = 'SUCCEEDED'
  AND NOT EXISTS (
      SELECT 1
      FROM refund_posting_group p
      WHERE p.tenant_id = i.tenant_id
        AND p.intent_id = i.intent_id
        AND p.posting_type = 'REFUND_SUCCESS'
  )
ORDER BY i.accepted_at, i.tenant_id, i.intent_id;
```

This is a read-only query over an aggregated schema using bound parameters and authorized access. `NOT EXISTS` avoids row multiplication when a table holds multiple related records. The query does not prove the amount on existing posting groups is correct, does not catch unrecorded provider transactions, and does not reconstruct period-end state if reading current mutable rows. Historical verification requires snapshots or state history matching the chosen cutoff.

If the posting protocol allows asynchronous steps, a missing posting may be a valid intermediate state within contractual limits. Conclusions must consider record age, job state, and data cutoff before classifying an exception. A query returning zero rows only supports the narrow condition it checked.

### 6.3. Aggregations requiring caution

Never sum across currencies; reporting conversions must use approved rules, rate sources, and valuation timestamps for that purpose. Separate principal, fee, tax, adjustment, and pending/succeeded states per the ledger model rather than forcing every difference into a single “refund amount” column.

Balanced debits and credits do not prove a transaction was authorized: an unauthorized refund can still be booked with balanced entries. Likewise, two opposite errors can make the ending total match. Inspect individual transaction links and details alongside totals.

## 7. Packaging evidence so others can re-verify

### 7.1. An evidence package needs both data and how it was produced

| Component | Contents to preserve |
|---|---|
| Scope and criteria | Control objectives, transaction population, cutoff, timezone, conclusion criteria |
| Extraction sources | Snapshots/versions, source systems, extraction time, watermarks, known limits |
| Detailed data | Identities, approved content, actions, external transactions, posting groups, linkage outcomes |
| Methodology | Query/script versions, parameters, state/currency mappings, counting and aggregation rules |
| Results | Checks executed, totals per layer, passing rows, exceptions, insufficient-evidence records |
| Review | Producer person/mechanism, responsible reviewer, conclusion, decision references |
| Integrity | Artifact inventory, sizes/digests, protection mechanisms, version history |
| Follow-up | Exception owners, action items, policy deadlines, re-verification outcomes |

A screenshot PDF of a report can aid presentation, but usually lacks the detailed dataset and methodology needed for reproduction. Preserve a traceable path from summary lines down to identities and authorized sources rather than asking reviewers to trust screenshots.

### 7.2. Illustrative manifest

The example below describes a consolidated package for the October period in UTC. The three intents and one blocked attempt from the earlier section sit in this period; provider/local information is collected after cutoff to reconstruct state per the data contract.

```json
{
  "evidencePackageId": "financial-evidence-2026-10-r1",
  "controlSetVersion": "refund-controls-3",
  "periodStart": "2026-10-01T00:00:00Z",
  "periodEndExclusive": "2026-11-01T00:00:00Z",
  "asOf": "2026-11-01T00:00:00Z",
  "generatedAt": "2026-11-01T02:05:00Z",
  "populationRuleVersion": "refund-populations-2",
  "querySetVersion": "financial-evidence-query-7",
  "localSnapshotRef": "local-snapshot-13",
  "providerExtractRef": "provider-extract-13",
  "integrityInventoryRef": "artifact-inventory-13",
  "acceptedIntentCount": 3,
  "deniedRequestCount": 1,
  "confirmedSuccessfulExternalRefundCount": 1,
  "unknownExternalResultIntentCount": 1,
  "openFollowUpRefs": ["follow-up-refund-2"],
  "limitations": [
    "refund-2 had an undetermined external outcome at cutoff"
  ]
}
```

These counts have different denominators and must not be added arbitrarily. One confirmed successful transaction does not mean the final actual successful total is only one: `refund-2` remains unknown. `asOf` differs from `generatedAt`; the report must state which data can reconstruct the cutoff and which parts remain undetermined.

The integrity inventory must list real artifacts and digests computed over the exact stored bytes. If an artifact is transformed for normalization or masking, record the transformation version/rules and relationship to the source. Do not plug in a placeholder hash string and pretend an integrity check exists.

### 7.3. Re-runs must have clear semantics

Re-running on the same snapshot, methodology, and parameters must yield the same business outcomes, except for fields explicitly designated as run metadata. Achieving this requires deterministic ordering, explicit rounding/counting rules, and specified duplicate-record handling.

Re-running on newer data may reveal late callbacks or new provider outcomes. When that happens, create a new package version, explain differences, and link the old package. Never silently overwrite a prior report to make previously recorded exceptions vanish.

## 8. Protecting evidence and restricting access

### 8.1. Integrity is more than adding a hash

A digest detects data changes relative to a trusted reference digest. If the same person can alter both the data and the digest inventory without a trace, that mechanism has clear limitations. Combine access controls, version history, protected reference sources, and appropriate tamper/deletion monitoring.

If digital signatures, timestamps, or write-once retention mechanisms are used for a chosen period, specify the protection scope and verification method per design. These mechanisms support source/integrity verification within their trust model; they do not prove the originally approved amount was right, the dataset was complete, or no off-ledger transactions occurred.

Segregate duties across initiating business actions, modifying operational data, exporting evidence, reviewing, and applying adjustments per the approved control model. For break-glass privileges, record rationale, scope, time of use, and subsequent review; never let one account alter sources, delete trails, and self-certify everything valid without appropriate compensating controls.

### 8.2. Sufficient evidence does not mean copying everything

Reviewers need only the data required for their assigned task. Use masked identifiers or references when sufficient for reconciliation; only appropriately authorized individuals may open sensitive details. Maintain consistent linkage across masked artifacts so reconciliation does not break.

Permission to download summary reports does not implicitly grant permission to download payment payloads or all tenants' data. Check export APIs, file downloads, storage locations, and package sharing permissions. Access logs must also avoid accidentally recording secrets in query parameters or request bodies.

Retention periods, deletion methods, and legal/preservation holds are governed by identified policies and obligations. Apply them consistently to sources, extracts, backups, and derived artifacts. Keeping only a summary whose links to necessary sources have expired can render an evidence package unverifiable.

## 9. Reviewing exceptions and proving remediation

### 9.1. Reports must surface unfavorable results too

The reviewing person or mechanism must verify scope and input quality before reading match rates. If a provider extract misses a merchant account or a job only scanned half the period, a high match rate over the read portion still does not prove the entire scope.

Exceptions should distinguish:

- Missing approval/authorization, or executed content mismatching authorized content.
- External transaction lacking a matching intent/posting.
- Posting lacking a business source or matching effect evidence.
- Mismatch in amount, currency, resource, or merchant scope.
- Multiple successful effects for an intent allowed only one refund.
- Unknown status, overdue reconciliation, or lost follow-up work.
- Missing evidence due to extraction, linkage, retention, or event-recording failures.

Do not lump everything into “reconciliation failed” and store only a count. Each record needs identity, mismatch type, evidence, confidence in impact, and remediation ownership.

### 9.2. Separate financial truth from action validity

Suppose the provider refunded 400,000 even though the approval only authorized 40,000. The system must accurately reflect the 400,000 that actually left per the ledger model and record the violation, rather than altering the ledger to 40,000 to match the approval.

If offsetting or adjustment is needed, create a new authorized business operation with rationale, link to the original transaction, and proper idempotency. Never edit an approval retroactively to make an old transaction look “approved”, delete postings to close exceptions, or trigger clawbacks directly from a report.

A reconciliation result of “provider matched” can coexist with an exception of “original command unauthorized”. Per-control conclusions prevent a `MATCHED` label from masking authorization or approval workflow violations.

### 9.3. Closing exceptions requires re-verification

Closure records must state the root cause, remediation decision, authorized actor/mechanism applying it, actual change, and post-change verification evidence. If part remains unresolved, keep it open or hand it off clearly per policy; never treat “ticket created” as “resolved”.

Before applying a proposed adjustment, re-check version, state, authorization, and current evidence. Two people applying the same proposal or a job re-running must not create two adjustments. Permission to view/review evidence does not implicitly grant permission to execute monetary transactions.

Separate package producer, reviewer, remediation approver, and applier if the model requires it. Review timing must be meaningful: a sign-off timestamped before data cutoff does not prove the final dataset was reviewed.

## 10. Testing the evidence pipeline itself

### 10.1. Both controls and reporting can fail

| Test scenario | What must be proven |
|---|---|
| Acceptance transaction rolls back | No false “accepted/refunded” evidence and no execution outbox from the aborted transaction |
| Commit succeeds but caller loses response | Durable decision can be read back by identity; no replacement intent created solely due to timeout |
| Audit sink temporarily unavailable | Durable source and designed replay lose no events; evidence lag/gaps are detected |
| Outbox/events delivered twice or out of order | Reports do not multiply monetary effects or regress terminal states on stale events |
| Provider succeeds but local result is lost | Evidence package preserves unknown status and updates upon new evidence; does not infer failure from timeout |
| One merchant account missing from extract | Report flags incomplete scope instead of concluding all controls pass |
| Off-ledger transactions and sourceless postings | Reverse scans catch the exact identities without disappearing via inner-join filtering |
| Two discrepancies offset in totals | Detailed checks still catch both even when ending totals appear to match |
| Callback arrives after cutoff | Report applies cutoff/late-arrival rules properly and versions results |
| Job stops after one record before checkpoint | Re-run neither skips identities nor applies duplicate adjustments |
| Artifact tampered with after packaging | Integrity check detects modification per the designed mechanism |
| Tenant B user downloads Tenant A's package | View/export access control blocks out-of-scope access |

The fake provider must maintain independent transaction history to test off-ledger effects. A mock that always echoes the amount from the local database cannot test the ability to detect divergence between two sources.

### 10.2. Use an independent expected set

In the section 2 fixture, the harness knows beforehand there are three accepted intents and one blocked attempt. Verify the set of identities appearing in each list, not just row counts. When deliberately dropping `refund-2` from input or duplicating attempts for `refund-1`, the pipeline must detect the omission or avoid miscounting at the wrong layer.

Verify simultaneously the local values `F = 40,000`, `P = 50,000`, available 910,000, along with evidence of one confirmed 40,000 successful refund. The unknown 50,000 is presented separately with open reconciliation work; do not claim total final external impact is only 40,000.

These oracles come from scenarios constructed independently of the report's aggregation functions. Never use the output of the query under test as the expected oracle for that same query.

### 10.3. Test repeatability and report revisions

Running twice over the same snapshot/methodology must preserve the same identity set, conclusions, and business amounts. Try changing the snapshot by adding the final outcome of `refund-2`; the new report must explain the difference, keep the old version, and retain the trail of the record having previously been indeterminate.

If two runs differ only in row ordering or package generation timestamp, do not mistake that for a financial change. Conversely, identical totals with changed transaction identities or states are still discrepancies that must be inspected.

## 11. Reading an illustrative evidence package

### 11.1. Per-record conclusions

| Record | Required evidence | Reasonable conclusion in fixture |
|---|---|---|
| `refund-1` | Valid 40,000 approval, valid authz/object, provider success, valid posting, reservation cleared | Corresponding controls pass if all mandatory evidence is complete |
| `refund-2` | Valid 50,000 approval, unknown outcome, 50,000 reserved, reconciliation work and age within policy | Reservation/unknown-handling controls may pass; no terminal success conclusion yet |
| `refund-3` | Terminal failure for the exact identity, no successful refund, reservation released once | Terminated as failed per contract; not every business failure is a control failure |
| `attempt-denied-4` | 400,000 payload mismatching 40,000 approval, denial evidence, no side effects from attempt | Content-binding control blocked the invalid case within test scope |

If only `SUCCEEDED` state exists for `refund-1` without required authorization or effect evidence, you cannot mark all controls as passing. If `refund-2` exceeds policy processing limits or loses its work item, the conclusion must appropriately transition to an exception even if limit totals still add up.

### 11.2. Example of a clearly bounded conclusion

> The illustrative package covers three accepted refund intents in the period and one rejected request attempt per the fixture set. One external transaction of 40,000 VND was confirmed matching the corresponding posting group; one 50,000 VND intent remains externally undetermined and reserved, with an active tracking item. Local state at cutoff has 40,000 refunded, 50,000 reserved, and 910,000 VND available. The 400,000 request attempt based on a 40,000 approval was blocked before side effects. Per-control conclusions are based on the sources, snapshots, and limitations listed in the package; there is no terminal success conclusion yet for the 50,000 intent.

Reviewers must be able to open the references to verify these claims. An accurate summary paragraph without the supporting dataset and methodology is still not a complete evidence package.

### 11.3. Signs that commonly invalidate evidence

- Providing only policies or tests with no execution data within the scope under assessment.
- Marking all intermediate states as succeeded, or excluding them from denominators without explanation.
- Using current roles/approvals to conclude on past actions.
- Exporting only matched rows while dropping off-ledger transactions, records lacking evidence, or uncollected tenants.
- Summing amounts after a one-to-many join, summing across currencies, or mixing principal with fees.
- Assuming balanced ledgers, valid hashes, or provider success are sufficient to prove all controls pass.
- Storing `traceId` while lacking business identity, approved snapshot, and required provider scope.
- Overwriting old packages, editing approvals retroactively, or closing tickets without re-verification evidence.
- Letting business initiators modify sources, delete evidence, and self-certify outcomes without proper controls.
- Omitting queries, parameters, data cutoffs, rounding/counting rules, or remaining gaps.

## 12. Hands-on exercise: building an evidence package for the refund flow

Starting from the section 2 fixture, perform these steps:

1. Write a minimal matrix for object-level authorization, content-bound approval, limits, deduplication, posting, and reconciliation.
2. Lock down each inspection population, window/cutoff, and handling for prior-period intents or late-arriving data.
3. Collect consolidated snapshots of intents, approvals, authorization decisions, reservations, outbox, postings, and fake provider history.
4. Reconcile bidirectionally between local/provider and trace from postings back to sources; categorize passing, exceptions, insufficient evidence, and non-terminal items.
5. Generate a manifest, versioned methodology, detailed dataset, and artifact inventory with integrity checks; protect view/export permissions.
6. Deliberately inject a provider transaction without an intent, drop one approval snapshot, and create two attempts for the same intent. Verify each injection is accurately surfaced without double-counting money.
7. Simulate the provider confirming the final outcome of `refund-2`; produce a new package version and explain changes relative to the prior version.
8. Create an exception record requiring adjustment; prove approval/application authority, idempotency, and post-remediation verification per the chosen design.

The deliverable must allow an authorized reviewer to walk from **control claims down to transaction populations, primary evidence, verification checks, and remediation decisions**. The value of financial control evidence lies in the verifiability of that chain, including open unknowns and exceptions requiring ongoing tracking.
