# Promotion outcome audit

## 1. What question does outcome auditing answer?

A campaign might report “10,000 successful code redemptions” while only 8,000 orders actually completed, some orders received discounts above policy, and a few customers received benefits twice due to retries. API call counts or `PromotionApplied` events do not prove that offers reached the right people, at the right amounts, and in valid business states.

**Promotion outcome audit** is the process of collecting evidence and reconciling actual promotional benefits against policy-permitted benefits, transaction data, access permissions, and valid state transitions. Audit findings must pinpoint the discrepant object, violated rule, impact magnitude, and evidence needed to investigate or remediate.

In the **Promotions** chapter of the business logic security module, the focus is protecting invariants against condition bypass, price tampering, wrong beneficiaries, duplicate processing, or abuse of cancellation and refund flows. Measuring incremental revenue or marketing ROI may reuse the same data, yet never replaces verifying correctness and security of granted benefits.

After this lesson, you will be able to:

- Distinguish eligibility decisions, holds, committed benefits, and reversed outcomes.
- Design evidence traceable from request through actual business impact.
- Detect over-granting, duplicate granting, wrong beneficiaries, and missing audit data.
- Reconcile outcomes in systems using transactions, queues, and eventual consistency.
- Handle findings without losing history or unintentionally creating new benefits.

The data models and policies below are illustrative lesson designs, not a mandatory standard for every promotion system.

## 2. Choosing the right outcome unit and source of truth

### 2.1. An allow decision is not yet a granted benefit

Distinguish events with different meanings:

| Stage | Meaning | Counted as a granted benefit? |
| --- | --- | --- |
| `EVALUATED` | Conditions evaluated against a data version | Not yet |
| `APPROVED` | Decision allowing application | Not yet; still depends on commitment conditions |
| `RESERVED` | Quota or budget held | Not yet; this is a pending commitment |
| `COMMITTED` | Benefit finalized per business contract | Yes, according to benefit type |
| `RELEASED` | Hold has been released | Neither a grant nor a refund |
| `REVERSED` / `ADJUSTED` | Committed benefit clawed back or adjusted | Subsequent effect; must reference original record |

State names may vary by product. What matters is defining the exact moment value actually becomes a customer benefit and which evidence proves it.

For instance, an instant order discount may finalize upon successful payment; wallet cashback counts as granted only when the wallet credit settles; reward points may wait for delivery. Never use an “issuance requested” event as evidence for “successfully granted.”

### 2.2. Audit units must be stable

In the example, `benefit_effect_id` identifies one logical benefit: one benefit type from one campaign on one transaction object. Retries never create a new benefit effect ID. A single benefit may accumulate multiple history entries, such as an initial grant followed by a partial reversal and then reversal of the remainder.

Identifiers serve distinct purposes:

| Identifier | Used for |
| --- | --- |
| `request_id` / `trace_id` | Linking one technical execution across services |
| `decision_id` | Referencing a policy evaluation and its input facts |
| `reservation_id` | Tracking held quota |
| `benefit_effect_id` | Identifying the logical benefit to audit |
| `operation_id` | Identifying an idempotent grant or adjustment operation |
| `event_id` | Identifying a transmitted or stored event |
| `entry_id` | Identifying a row in the promotional effect ledger |

Never use `trace_id` as a deduplication key: a retry can receive a new trace. Nor assume two different `event_id` values prove two valid benefits; an application bug may emit two fresh events for the same business operation.

### 2.3. Verification sources must reach the real impact

If the calculator miscomputes 90,000 VND and both logs and reports copy that number, having two systems “agree” does not prove policy compliance.

Reconcile at least three layers:

1. **Historical policy and decisions:** which conditions were permitted, which version was active, who could approve exceptions.
2. **Actual business effects:** locked discount lines on orders, wallet ledger entries, reward points, or actual gift fulfillment records.
3. **Evidence and counters:** offer ledger, events, customer usage limits, budgets, and adjustment history.

Payment proof alone shows only captured cash. When multiple discounts, taxes, shipping, or other credits exist, never infer promotion amounts solely by subtracting captured cash from list price. Appropriate pricing components and line allocations are required.

## 3. Translating policy into auditable invariants

Consider sample campaign `PROMO10`:

| Attribute | Illustrative policy |
| --- | --- |
| Benefit | 10% off eligible item subtotal, capped at 60,000 VND |
| Minimum threshold | Eligible item subtotal reaches 300,000 VND |
| Scope | Single tenant, designated item group and customer group |
| Usage limit | At most one committed benefit per customer in the campaign |
| Commitment condition | Order reaches payment-succeeded state with locked prices |
| Rounding | Whole VND, `HALF_UP` once over the order's calculation basis |
| Cancel before commit | Release hold; record no granted benefit |
| Refund after commit | Reverse policy-permitted offer slice; do not restore usage count |
| Exceptions | Allowed only with valid approval bound to exact order and version |

Values must come from server-side data. Rates and caps are examples, not trustworthy parameters submitted by browsers.

### 3.1. Right subject and right authorization

Every committed benefit must belong to the exact tenant, customer, order, and campaign; subjects must satisfy conditions at the policy-defined time. Where staff acted, verify object-level authorization and approved limits, not merely a generic role.

A finding that “order belongs to customer B while offer is attached to customer A” must be flagged regardless of whether the monetary amount matches. Mixing tenant data can simultaneously misallocate benefits and leak information inside audit reports.

### 3.2. Right amount and units

Given eligible basis `E` under the sample policy:

```text
If eligible and permitted to commit:
    expected_grant = min(round(E × 0.10), 60,000, E)
If sufficient evidence proves committing is disallowed:
    expected_grant = 0
If data is missing to determine:
    expected_grant = UNKNOWN
```

Never replace `UNKNOWN` with 0. Missing policy versions or unconfirmed states are evidence-quality failures, insufficient to claim a customer received an unauthorized discount.

Store money as integers in minor currency units or exact decimals, always paired with currency and unit rules. Never add VND and USD in one monetary total. Reward points, physical gifts, and free shipping likewise require separate units; convert them only when an explicit conversion model is defined.

### 3.3. Right state and right count

For a single-initial-grant model per logical benefit:

```text
Count of GRANT for a benefit_effect_id <= 1
GRANT must have a valid decision and commitment condition
RELEASE must never count as GRANT or REVERSAL
Sum of REVERSAL referencing a GRANT <= that GRANT's amount
Each operation_id produces at most one business effect
```

If a product allows multi-tranche grants, key the tranche and enforce corresponding limits. Never apply the “single GRANT” constraint to a different model without redefining the benefit unit.

For ledgers recording positive amounts for both grants and reversals:

```text
gross_granted = sum of GRANT amounts
reversed      = sum of valid REVERSAL amounts
net_benefit   = gross_granted - reversed
```

Inspect both individual entries and net totals. Two erroneous grants followed by one reversal can yield the right `net_benefit` while still evidencing a duplicate-grant bug and exposure window.

### 3.4. Right usage limits and budgets

Reconcile limits according to exact contract rather than assuming every counter equals `net_benefit`. The sample policy does not restore uses after refunds, so a customer with `net_benefit = 0` may still have consumed their one use.

Similarly, budgets may count gross granted amounts, net post-reversal amounts, or include active holds. Document counter type, scope keys, and quota periods. Adjustments to prior-day transactions must link to the original period rather than silently mutating counters for the day the audit job happens to run.

## 4. Designing evidence for an outcome

### 4.1. Recording enough data to reconstruct decisions

An outcome record must explain what happened, to whom, where, and when. This aligns with [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), particularly correlating events belonging to the same interaction. The business fields below concretize that requirement for promotions.

| Evidence group | Suggested contents |
| --- | --- |
| Scope | Tenant, campaign, customer, order, benefit type |
| Acting principal | Account or executing service; requester if acting on behalf of another |
| Decision | `decision_id`, allow/deny outcome, reason code, policy version |
| Historical inputs | Order version, eligible basis, price source, customer group, and relevant conditions |
| Approval | Approver, authority, amount, target object, version, and approval expiration |
| Hold | `reservation_id`, quota period, amount, and state |
| Effect | `benefit_effect_id`, `operation_id`, `entry_id`, operation type, amount, and currency |
| Real reference | Locked price version, wallet transaction, or other entry proving the benefit |
| Time and ordering | Business timestamp, ingestion timestamp, object version, or source sequence |
| Traceability | `event_id`, `trace_id`, producer, schema version |

There is no need to duplicate full customer profiles into every event. Durable references to managed historical data work, provided references retrieve the exact historical version. A pointer only to current configuration loses value once a campaign is edited.

Example benefit-committed event:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-demo-501",
  "eventType": "PromotionBenefitCommitted",
  "occurredAt": "2026-11-22T02:15:00Z",
  "recordedAt": "2026-11-22T02:15:01Z",
  "producer": "order-service",
  "tenantId": "tenant-demo",
  "promotionId": "PROMO10",
  "customerId": "customer-demo-8",
  "orderId": "order-demo-42",
  "orderVersion": 12,
  "decisionId": "decision-demo-42",
  "policyVersion": "PROMO10-v3",
  "reservationId": "reservation-demo-42",
  "benefitEffectId": "benefit-demo-42-discount",
  "operationId": "commit-demo-42",
  "entryId": "entry-demo-42",
  "entryType": "GRANT",
  "currency": "VND",
  "minorUnitScale": 0,
  "eligibleBaseMinor": 800000,
  "amountMinor": 60000,
  "sourceReference": "order-demo-42/pricing/12",
  "actorType": "SERVICE",
  "actorId": "order-service",
  "traceId": "trace-demo-42"
}
```

This is an illustrative message from an authenticated service, not a payload for browsers to self-report granted discounts. Receivers must authenticate the producer, validate schema, and verify authority to emit that event type. A string `producer` field does not self-prove sender identity.

`amountMinor` is what the source recorded; its equaling 60,000 does not by itself prove the 800,000 basis or historical decision is right. Audit jobs still cross-check linked references and invariants.

### 4.2. Append history instead of mutating audit trails

Effect ledgers should append new entries. A `REVERSAL` row references the original grant's `entry_id` and adjustment reason, rather than overwriting the original grant amount down to 0. Multiple partial reversals need distinct `operation_id` values, and total reversals must never exceed the original grant.

If schemas change, store version and interpretation rules used. Transformations or backfills require clear provenance. Never change the semantics of old events while keeping the same schema version.

Ingestion time differs from business occurrence time. Two events arriving out of order do not suffice to conclude a state machine was bypassed. Use object versions, source sequences, or causal references; wall-clock time only assists analysis.

## 5. Recording outcomes reliably with transactions and idempotency

### 5.1. Avoiding gaps between benefit grant and evidence capture

This flow has a gap:

```text
Write discount on order
COMMIT
Send PromotionBenefitCommitted event
```

If the process crashes after commit before sending, the benefit exists while the audit channel remains blind. Reversing the order creates another hazard: the event claims granted while the transaction actually rolled back.

When data shares one database, the reference pattern writes business state changes, promotion ledger rows, and outbox rows in the same transaction. Relays publish only committed events. This is the outbox pattern described in [AWS Prescriptive Guidance — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html); receivers must still handle duplicate delivery.

```text
BEGIN
  Verify identity, tenant, and authorization on the order.
  Claim operation_id via unique constraint.
  If operation already completed: return prior result.
  Lock/verify order version and reservation.
  Verify commitment conditions, monetary amounts, and active decision.
  Persist actual benefit or committed status in business source.
  Insert GRANT with benefit ID and decision reference.
  Shift reserved/used counters per policy.
  Insert outbox message and operation_id result.
COMMIT
```

Constraints and locks must prevent two requests from granting on the same logical benefit simultaneously, even with different request keys. Claiming `operation_id` does not replace that business constraint.

When durable evidence is part of the commitment transaction, failing to write the ledger or outbox prevents committing the transaction. Failures in external diagnostic logging or dashboards are handled via async pipelines and alerts; do not conflate them with losing mandatory business records.

For wallets or gift systems in separate services, a local transaction proves only recorded intent. Downstream idempotent operations and actual outcome confirmation are needed. A “request sent” status does not suffice to establish a completed `GRANT` in the audit model.

### 5.2. Message deduplication must not mask real duplicate grants

Consumers typically store `(consumer_name, event_id)` alongside projection updates in a single transaction. Replaying the same event must not add amounts to reports twice. Marking “processed” first and updating projections later risks losing rows on mid-flight failures.

Distinguish:

- **Message redelivery:** same `event_id` received multiple times, same `entry_id`; projection reflects one ledger entry.
- **True duplicate grant:** two ledger entries or real postings for the same benefit not allowed to be granted multiple times. This finding must be preserved.

Never use `SELECT DISTINCT` over amount, customer, and campaign to “clean” identical rows: that can hide two real postings. Technical deduplication relies on source identifiers; business duplicate detection relies on benefit units and contracts.

## 6. Reconciling with complete, time-consistent data

An audit architecture can be organized as follows:

```mermaid
flowchart LR
    P[Historical policy and decisions] --> E[Permitted outcomes]
    O[Orders or actual benefit ledgers] --> A[Observed effects]
    L[Offer ledger and outbox] --> A
    E --> R[Scope- and watermark-aware reconciler]
    A --> R
    C[Quotas and budgets] --> R
    R --> F[Findings with evidence]
    F --> T[Controlled triage and remediation]
```

### 6.1. Building the target set from both sides

Scanning only rows present in the audit ledger will never catch a discounted order missing a ledger row. Scanning only approved decisions can miss benefits granted without any decision.

The audit set must come from the union of relevant sources: eligible transactions expected to receive grants, actual benefits, reservations, and offer ledgers. Join by defined identifiers and scope, then detect missing or extra records on either side.

Multiple independent checks can be deployed:

| Reconciliation | Discrepancies detectable |
| --- | --- |
| Decisions vs. historical policy | Bypassed rules, wrong version, or unauthorized exceptions |
| Permitted decisions vs. actual benefits | Over-grants, under-grants, wrong beneficiary, or invalid state |
| Actual benefits vs. offer ledger | Missing ledger rows, phantom events, or mismatched amounts |
| Hold ledger vs. counters | Hold leaks, duplicate releases, or corrupted budgets |
| Adjustments vs. original grants | Over-refunding, wrong period, or wrong subject |

### 6.2. Fixing read watermarks and tracking lag

Each run should record `audit_run_id`, tenant/campaign scope, data watermark, audit rule version, and completeness status of each source. Distinguish:

- The business time range under review.
- Data watermarks or processed offsets per source.
- Grace windows waiting for late events.
- Objects awaiting evidence, not yet conclusive.

A grace window is an operational policy tuned to measured lag, not proof that late events cannot arrive. When late data arrives, reprocess overlapping windows or re-evaluate affected objects.

For multiple queries inside one PostgreSQL database, a read-only transaction at `REPEATABLE READ` preserves a consistent snapshot across reads. This guarantee is documented in [PostgreSQL 18 documentation on transaction isolation](https://www.postgresql.org/docs/18/transaction-iso.html). It does not create a shared snapshot across other databases, brokers, or external wallet systems.

Never use `MAX(id)` as proof that all lower-ID records committed and replicated. ID allocation order, commit order, and consumption order can diverge. Read watermarks must rely on source capabilities and guarantees, not a single auto-incrementing field.

### 6.3. Classifying missing data

An entry absent from a projection may be a bug or simply in transit. Auditors should emit distinct statuses:

| Status | Meaning |
| --- | --- |
| `MATCHED` | Sufficient evidence and in-scope checks align |
| `VIOLATION` | Sufficient evidence confirming an invariant violation |
| `PENDING_EVIDENCE` | Before data-completeness watermark or awaiting confirmation |
| `DATA_QUALITY_ERROR` | Missing history, invalid schema, lost source data, or non-reproducible decision |

Never lump the last three statuses together as “fraud.” A confirmed discrepancy may also stem from implementation bugs, misconfiguration, or unmodeled valid operations; root cause and confidence require separate investigation.

## 7. SQL example for amount reconciliation

### 7.1. Preparing datasets before comparison

Assume a run produced two datasets for the same scope and reconciliation watermark:

- `audit_expected_effect`: one unique row per `(run_id, tenant_id, benefit_effect_id, currency)`, with `evidence_complete` and `expected_net_minor`.
- `audit_observed_entry`: grant/reversal rows observed from real impact sources, carrying the same benefit ID, `entry_type`, and `amount_minor`.

`expected_net_minor` is the permitted net benefit at the evaluation watermark, accounting for valid adjustments rather than only the initial discount. When evidence to compute it is missing, mark incomplete rather than substituting 0.

`audit_observed_entry` must include full relevant history for the audited benefits up to the watermark, including original grants from prior days. Fetching only today's reversals while omitting yesterday's grants creates false negative net values.

Duplicates from retransmitting the same `entry_id` have been deduplicated during ingestion. Two distinct `entry_id` values representing two real postings must be retained. Schemas constrain `entry_type` to `GRANT` and `REVERSAL`, valid amounts, and non-null keys/currency; violating rows are flagged as data-quality errors before the query below.

### 7.2. Aggregating each source before joining

The following PostgreSQL SQL reconciles amounts only; `:run_id` is bound by the calling program:

```sql
WITH expected AS (
    SELECT tenant_id, benefit_effect_id, currency,
           evidence_complete, expected_net_minor
    FROM audit_expected_effect
    WHERE run_id = :run_id
), observed AS (
    SELECT tenant_id, benefit_effect_id, currency,
           COUNT(*) AS entry_count,
           SUM(CASE WHEN entry_type = 'GRANT' THEN 1 ELSE 0 END)
               AS grant_count,
           SUM(CASE
                 WHEN entry_type = 'GRANT' THEN amount_minor
                 WHEN entry_type = 'REVERSAL' THEN -amount_minor
               END) AS observed_net_minor
    FROM audit_observed_entry
    WHERE run_id = :run_id
    GROUP BY tenant_id, benefit_effect_id, currency
)
SELECT COALESCE(e.tenant_id, o.tenant_id) AS tenant_id,
       COALESCE(e.benefit_effect_id, o.benefit_effect_id)
           AS benefit_effect_id,
       COALESCE(e.currency, o.currency) AS currency,
       e.expected_net_minor,
       COALESCE(o.observed_net_minor, 0) AS observed_net_minor,
       COALESCE(o.grant_count, 0) AS grant_count,
       CASE
         WHEN e.benefit_effect_id IS NULL THEN 'MISSING_EXPECTATION'
         WHEN e.evidence_complete IS NOT TRUE
              OR e.expected_net_minor IS NULL THEN 'UNKNOWN_EXPECTATION'
         WHEN COALESCE(o.observed_net_minor, 0) <> e.expected_net_minor
              THEN 'AMOUNT_MISMATCH'
         ELSE 'MATCHED_AMOUNT_ONLY'
       END AS amount_status
FROM expected e
FULL OUTER JOIN observed o
  ON o.tenant_id = e.tenant_id
 AND o.benefit_effect_id = e.benefit_effect_id
 AND o.currency = e.currency;
```

Usage conditions and limitations of this query:

1. `FULL OUTER JOIN` retains both expected benefits missing effects and effects lacking expectations.
2. `COALESCE` of observed totals to 0 is valid only once impact sources are confirmed complete for the audit set. Otherwise, mark the run awaiting data before concluding.
3. Aggregating separately before joining avoids multiplying amounts across one-to-many relationships between decisions, ledger rows, and events.
4. `MISSING_EXPECTATION` calls for investigating broken links or out-of-band grants; it does not automatically prove the recipient was ineligible.
5. `MATCHED_AMOUNT_ONLY` does not mean the full audit passed. Recipient, permissions, states, original grants for each reversal, and grant counts must still be verified.
6. Currency mismatches can surface as two unmatched rows since currency is in the join key. Separately check currency consistency per benefit ID; never auto-convert currencies to force a match.
7. For single-initial-grant models, `grant_count > 1` flags an issue requiring inspection even when net amounts match.

To detect duplicate grants at customer-and-campaign scope, group by the policy's quota key rather than `benefit_effect_id` alone. Abusers or software bugs may create two distinct logical benefits on two orders while still violating “once per customer.”

## 8. Complete reconciliation scenarios

Amounts below are in VND, with complete source data at check time. Each row is an independent case in the sample campaign:

| Case | Evidence and effect | Conclusion to record |
| --- | --- | --- |
| A | Eligible order 800,000; permitted 60,000; actual grant 60,000 | Amount matches; proceed with authorization, state, and quota checks |
| B | Eligible order 500,000; permitted 50,000; actual grant 90,000 | Over-granted 40,000, also exceeding 60,000 cap |
| C | Order cancelled before commit; sufficient evidence only release allowed; actual `GRANT` 60,000 | Benefit granted in invalid state |
| D | Permitted 60,000; two distinct `GRANT` postings of 60,000 | True duplicate grant, total over-grant 60,000 |
| E | One `GRANT` 60,000, same event delivered three times | Not three benefits; projection must reflect one row |
| F | `GRANT` 60,000 then valid `REVERSAL` 20,000; expected net 40,000 | Net matches if references, adjustment authority, and amounts are valid |
| G | Actual grant 60,000 but missing historical policy version | Evidence error; expectation remains indeterminate |
| H | Two `GRANT` 60,000 then one `GRANT` reversed 60,000; expected net 60,000 | Net matches yet duplicate-grant history must be recorded |

In case B, do not look solely at campaign-wide total discounts: an under-grant of 40,000 elsewhere can offset the total and hide discrepancies if reconciling aggregates alone.

In cases D and E, the difference lies in source postings. Two events with different IDs also do not prove two grants by themselves; verify whether they reference one or two real postings. Conversely, a solid deduplicating consumer cannot fix an app bug that already created two postings.

In case H, a subsequent valid adjustment does not erase the original violation. History must reflect the window during which the customer held excess benefits, who detected it, and what operation remediated it.

## 9. Protecting the audit channel itself

### 9.1. Object-level authorization and separation of duties

Audit jobs need read access to the right data for reconciliation without automatically holding permission to modify orders, issue offers, or refund money. APIs viewing findings and exporting reports must also enforce tenant, campaign, and user-authorized scope.

Capabilities can be separated:

| Capability | Suggested scope |
| --- | --- |
| Business services | Write effects and evidence for transactions they own |
| Collectors | Ingest events from authorized producers; never self-approve promotions |
| Reconciler | Read source data, compute findings; never auto-alter benefits |
| Investigators | View evidence within granted scope |
| Remediation workflow | Execute adjustment commands with checks and separate history |

Someone who edits policies or approves exceptions should not simultaneously be able to delete related evidence and findings without trace. Editing audit rule configurations or loosening alert thresholds must also be logged.

### 9.2. Data integrity and security

Audit stores need restricted edit/delete permissions, backups, access monitoring, and retention aligned with the product's refund, dispute, and investigation windows. Protect historical references too; keeping events while deleting referenced policies makes reconstructing past decisions impossible.

Immutable storage or tamper-detection mechanisms can be used where warranted. However, a hash stored alongside the data under the same write permissions does not prevent modifying both. Hash chains also need independent checkpoints or external verification anchors to detect tail truncation.

Credentials, access tokens, sensitive payment data, and secret promo codes should not appear verbatim in reports. Use identifiers or tokenization sufficient for reconciliation. When user-supplied inputs like campaign names or reasons enter logs, structure the data, bound lengths, and sanitize control characters; report viewers must encode output appropriately.

For external data, separate “self-reported source” from “verified source.” Never allow a self-declared payload like `auditPassed=true` or `approvedBy=admin` to become authoritative evidence.

### 9.3. Zero findings does not guarantee zero discrepancies

If the ingestion pipeline stalls and the findings table stops growing, dashboards can look deceptively healthy. Monitor source health, outbox lag, backlogs, events quarantined for schema errors, and counts of objects lacking sufficient evidence separately.

Never sample monetary or benefit postings when the goal is full reconciliation. Diagnostic logs at another layer may be sampled, yet know which data is needed to prove the full transaction set was audited.

## 10. Testing logic attack scenarios and infrastructure faults

Test with synthetic datasets observing source effects, offer ledgers, counters, and findings. A passing test must prove accurate detection or zero false positives per evidence state, rather than merely checking a log line exists.

| Scenario | What to verify |
| --- | --- |
| Client tampers with rate or discount | Amount does not follow self-declared data; if faulty posting is seeded in test data, audit catches it |
| Cross-tenant order or code | Both grant flow and audit APIs block out-of-scope access |
| Bypass eligibility or approval | `GRANT` lacking valid basis is detected |
| Valid approver on stale order version | Audit rejects old exception applied to newer order data |
| Two requests racing for last use | Only one valid commit; reconciler flags if source deliberately contains two outcomes |
| Two idempotency keys for same benefit | Does not create two effects, or flags duplicate grant if seeded in source |
| Same event redelivered multiple times | Source ledger and projection do not inflate amounts from redelivery |
| Two genuine postings with identical content | Not dropped by content-based deduplication |
| Process crashes post-commit, pre-broker send | Outbox retains evidence for replay; audit monitors lag |
| Business transaction rolls back | No commit event or phantom `GRANT` from that transaction |
| Mark event received then projection write fails | Both roll back or retry recovers cleanly without losing rows |
| `REVERSAL` arrives before `GRANT` out of order | Waits or relinks; does not create permanent violations from arrival order |
| Duplicate refund webhook | Never reverses same slice twice; never double-frees quota |
| Policy changed post-transaction | Audit reconstructs using historical version per contract |
| Grant yesterday, reversal today | Net report includes full history without false negative values |
| Wallet or order source stops syncing | Marks evidence incomplete and alerts on pipeline; does not report all matched |
| Two offsetting monetary errors | Still flags each discrepant object individually |
| Re-run same batch with same rules | Does not duplicate amounts, findings, or remediation actions |

Add property-based tests for the reconciler:

```text
Redelivering the same entry_id does not change observed effects.
Adding a genuine GRANT increases gross_granted by that exact amount.
A valid REVERSAL reduces only the referenced benefit.
Missing expectation evidence must never become an expected value of 0.
Group sums equal detail sums within the same unit and scope.
MATCHED_AMOUNT_ONLY never auto-converts to a full audit pass.
Re-runs do not mutate benefit source records.
```

Concurrency tests must deliberately create contention points, such as synchronizing two requests right before slot claim. For late events, test both initial and follow-up runs to verify findings update cleanly without losing history.

## 11. Handling findings and re-reconciling

An actionable finding needs a rule code, object ID, scope, impact magnitude, confidence level, evidence, and the run that detected it. Example:

```json
{
  "findingType": "PROMOTION_AMOUNT_EXCEEDED",
  "ruleVersion": "amount-check-v2",
  "tenantId": "tenant-demo",
  "benefitEffectId": "benefit-demo-77-discount",
  "promotionId": "PROMO10",
  "expectedAmountMinor": 50000,
  "observedAmountMinor": 90000,
  "excessAmountMinor": 40000,
  "currency": "VND",
  "evidenceStatus": "COMPLETE",
  "auditRunId": "audit-demo-20261122-01",
  "status": "OPEN"
}
```

Never place a new `auditRunId` inside the unique key of the same issue and spawn duplicate alerts on every run. Key issues by tenant, rule, benefit, and appropriate scope; subsequent runs append evidence or update progression. If an issue recurs after closure, record a clear recurrence history.

Reference triage workflow:

1. Verify sources and data watermarks, separating lag from confirmed discrepancies.
2. Gather the chain of decisions, approvals, holds, effects, and adjustments.
3. Identify the violated rule, blast radius, and affected transactions.
4. Fix root cause in the benefit-granting path to prevent ongoing leakage.
5. If adjustment is required, issue an authorized business command with reason, original entry reference, and idempotency.
6. Re-reconcile, verify effects and counters, and record resolution state with evidence.

Never directly edit amounts in the audit ledger to make reports balance; that does not change real benefits and destroys the trail. Nor automatically issue refunds, claw back points, or debit wallets merely because a query flagged a mismatch. Remediation flows must check current state, prior adjustments, and permission to execute.

A read-only detector should be separated from adjustment executors. If a product intentionally automates a remediation type, it must be an explicit business rule with bounds, checks, deduplication, and history—not an accidental side effect of re-running an audit.

## 12. Metrics for evaluating the audit system

| Metric | Meaning | Pitfall to avoid |
| --- | --- | --- |
| Conclusive coverage | Share of target objects reaching an evidence-complete conclusion | Using only rows already in the audit store as denominator |
| Objects awaiting evidence | Unreconciled benefits and wait duration | Treating unknown as valid or as fraud |
| Discrepancies by currency | Over-grants, under-grants, invalid reversals; reported separately | Offsetting over-grants with under-grants or mixing currencies |
| Business duplicates | Benefits or effects exceeding permitted counts | Counting message redeliveries as genuine grants |
| Missing links | Effects lacking decisions, ledgers, or origin entries | Skipping via inner joins that keep only matches |
| Source lag | Delay between effect and reconcilability | Treating an empty dashboard as proof of safety |
| Finding resolution time | From detection to stopping recurrence and verifying fix | Closing issues merely because someone was assigned |

Let `N_target` be the count of objects in the target set built from business sources and actual effects. If `N_matched` and `N_violation` are both evidence-complete conclusions:

```text
conclusive_coverage = (N_matched + N_violation) / N_target
```

This metric measures how much was audited, not how safe the system is. Report pending counts, data errors, and violations separately; zero targets must be explicitly interpreted as no objects rather than automatically displaying 100% safe.

Alert thresholds should reflect impact and likelihood of each failure mode. A cross-tenant effect or unauthorized grant can be critical even at small counts. Conversely, high message retries handled cleanly are primarily an operational signal, not proof of benefit leakage.

## 13. Promotion outcome audit design checklist

- [ ] Defined the exact granted-benefit point for every promotion type.
- [ ] Distinct identifiers for benefit unit, operation, ledger row, and event.
- [ ] Historical policy, inputs, and approvals suffice to reconstruct decisions.
- [ ] Verified amounts, permissions, beneficiaries, states, and counts; not totals alone.
- [ ] Benefit-grant evidence persisted durably in transaction or proper distributed protocol.
- [ ] Consumers deduplicate redelivered events without masking real duplicate postings.
- [ ] Audit sets draw from both expectations and source effects, catching gaps on either side.
- [ ] Each run records watermarks, source completeness, and late-event handling.
- [ ] Missing evidence represented as unknown or data error, never defaulted to 0.
- [ ] Reversals link to original grants; quotas and budgets obey restoration policy.
- [ ] Audit view, export, and rule-config channels enforce scoped authorization.
- [ ] Findings carry evidence, resist duplicate creation, and are re-verified after fixes.
- [ ] Audit pipeline has health monitoring independent of violation counts.

Outcome auditing provides proof and detects discrepancies during or after transactions. Critical invariants must still be enforced inline within the benefit-granting flow via object-level authorization, state machines, transactions, and idempotency; a great report cannot prevent an erroneous grant that already happened.
