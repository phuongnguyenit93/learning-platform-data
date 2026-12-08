# Credit ledger audit — Auditing the credit movement ledger

## 1. Why audit the credit ledger?

A **credit ledger** is the record of changes to an account's usage entitlements: credit grants, job reservations, consumption, releases, refunds, expirations, or adjustments. A **credit ledger audit** is the process of verifying whether those movements are complete, consistent, and valid according to business rules.

Credits in this lesson are application usage entitlement units. They may be spent to run jobs, generate reports, or call a service; they are not automatically money or loan limits. Regardless of monetary convertibility, credits remain a business asset requiring control.

In the **Credit Rules** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, ledger auditing supports detecting and investigating logic abuse: price tampering, approval bypass, debiting unauthorized accounts, invalid state handling, and generating multiple effects from duplicate requests.

An account whose balance matches the ledger is not necessarily correct. If the system recorded two unauthorized credit refunds and added both to the balance, arithmetic reconciliation still balances. Detecting the flaw requires additionally checking refund caps, original transactions, and execution permissions.

After this lesson, you will be able to:

- Distinguish arithmetic verification from business validity verification.
- Identify data and evidence that must be stored to audit a single movement.
- Design reconciliation for balances, reservations, billable events, and object-level permissions.
- Detect signs of double-charging, over-refunding, history tampering, or missing entries.
- Remediate discrepancies through traceable processes without obscuring root causes.

## 2. Distinguishing the ledger, balances, and audit logs

| Component | Primary responsibility | What it cannot prove on its own |
|---|---|---|
| Ledger | Records structured credit movements with business references | Whether the movement was authorized or used the right price |
| Aggregate balance | Quickly answers how many credits currently remain | The history producing the balance and the basis for each change |
| Reservation | Tracks budget currently earmarked for work | How much valid usage the job actually incurred |
| Security audit log | Records who requested, who executed, permission decisions, and reasons | Completeness of ledger entries or balance reconciliation |
| Usage/job record | Records work performed and usage volume | Whether credits were settled exactly once |

A ledger should not be plain text log lines like `user spent credits`. Such lines lack units, exact amounts, accounts, operation IDs, and links to original business items.

Conversely, a ledger table with exact quantities but lacking actor identity, event origin, or approval references limits investigation. Auditing must join multiple types of evidence via stable identifiers.

A good starting point is a concrete question: **Why did account A decrease by 24 credits at this moment, under whose authority, based on which price and usage, and was any other operation processed for the same billing obligation?**

## 3. Lock down the credit accounting model before reconciling

### 3.1. Minimal model used in this lesson

This lesson uses two balances:

```text
available: credits still usable for new requests
reserved:  credits earmarked for work whose billing obligation has not ended
```

Each ledger entry has two signed deltas:

```text
delta_available
delta_reserved
```

Assuming an account starts at 0 and all opening balances are recorded via opening entries, reconstructed balances are:

```text
reconstructed_available = SUM(delta_available)
reconstructed_reserved  = SUM(delta_reserved)
```

If reconciling only a single period, start from a verified opening balance and add movements within the period. Do not sum only the current month's history and compare it against a multi-month cumulative balance.

### 3.2. Movement rules by operation type

Symbols `q`, `r`, `c`, `f`, `e` below are all non-negative; operations requiring positive values must enforce that additional condition.

| Operation | Core condition | `delta_available` | `delta_reserved` |
|---|---|---:|---:|
| `GRANT` | Valid grant source, amount `q > 0` | `+q` | `0` |
| `RESERVE` | Sufficient balance to hold `r > 0` | `-r` | `+r` |
| `SETTLE` | Reservation allowed to close, charge `0 <= c <= r` | `r - c` | `-r` |
| `RELEASE` | Allowed to release entire held `r` | `+r` | `-r` |
| `REFUND` | Refund `f > 0` from original charge still refundable | `+f` | `0` |
| `EXPIRE` | Valid credit source expired, write off `e > 0` | `-e` | `0` |
| `ADJUST` | Appropriate adjustment reason and permission | Per approved operation | Per approved operation |

This is a reserve-then-full-settlement model. If a product settles incrementally, tops up reservations, or transfers credits between accounts, define additional operation types and invariants. Never force data from a different model into the table above.

In `SETTLE`, `r` is the amount held immediately before closing, not an arbitrary lookup of the initial estimate if the reservation was validly modified.

### 3.3. Never mix different units

Every reconciliation must group by at least the appropriate dimensions:

```text
tenant_id + account_id + credit_unit
```

If credits are restricted by lot, promotional campaign, or feature, check those dimensions too. An account with 50 report credits and 50 notification credits does not have 100 credits usable arbitrarily for any task.

System-wide sums can mask discrepancies: account A over-debited by 10 and account B over-credited by 10 leave the global sum unchanged. Auditing must start from the affected entities before aggregating.

### 3.4. Gross versus net consumption

In this model, gross consumption comes from `SETTLE` operations; refunds come separately from `REFUND`. Net consumption can be calculated as:

```text
net_consumption = gross_settled_credits - refunded_credits
```

A refund does not erase the original charge. Never both reduce gross consumption and subtract refunds in the same report, as that counts the refund twice. Reporting policy—by occurrence time or posting time—must also be explicitly stated.

## 4. Data needed to audit an operation

### 4.1. Distinguishing operations from ledger entries

An **operation** represents a business intent, such as settling job J. One operation can produce multiple **ledger entries** if it allocates across multiple credit lots or multiple accounts.

Therefore, seeing two ledger rows with the same `operation_id` is insufficient to conclude double-charging. Check whether they are valid allocation lines or duplicate creations of the same line.

A reference model:

```text
credit_operation
  tenant_id
  operation_id
  operation_kind
  business_event_id
  original_operation_id
  reservation_id
  quantity
  credit_unit
  request_fingerprint
  actor_id
  executed_by
  authorization_ref
  approval_ref
  pricing_version
  usage_ref
  reason_code
  recorded_at
  effective_at

credit_ledger_entry
  tenant_id
  entry_id
  operation_id
  line_no
  account_id
  credit_unit
  source_lot_id
  account_version
  delta_available
  delta_reserved
```

Not every field applies to every operation kind. For instance, `original_operation_id` is needed for refunds, while `pricing_version` helps for settlements. Required fields should be enforced per `operation_kind`, avoiding a schema where every critical reference can remain null.

### 4.2. Evidence and trust boundaries

| Evidence | Audit question | Notes |
|---|---|---|
| `actor_id`, `executed_by` | Who initiated and which service executed? | Workers acting on behalf of users must preserve both identities |
| `authorization_ref` | Which relationship justified the permission decision? | Never infer historical authority solely from current roles |
| `approval_ref` | Was mandatory approval completed? | Must bind to exact object, amount, and approved scope |
| `pricing_version` | Which pricing rules were locked? | Storing only a version name is insufficient if version contents get overwritten |
| `usage_ref` | Which source reported the usage? | Usage sources must be authenticated and stored per event contract |
| `original_operation_id` | Which charge is being refunded or corrected? | Must check same tenant, account, and matching unit |
| `request_fingerprint` | Did retries preserve the same business intent? | Does not replace permission checks or event-level deduplication |

An approval code proves nothing if the caller can fabricate it or reuse an approval meant for another action. Likewise, a `usage_ref` string without source proof is merely text.

You do not need to store access tokens, passwords, or full sensitive payloads to remain auditable. Store minimal necessary data, stable references, and enforce appropriate access control and retention policies.

### 4.3. Two types of timestamps

- `recorded_at`: when the system recorded the operation.
- `effective_at`: when the business action is defined to take effect.

A late callback may be recorded today while reflecting yesterday's usage. Reports must distinguish these two timestamps, and only authoritative sources may establish effective time. Never let clients backdate timestamps to exploit expired prices or credits.

## 5. Five audit layers working together

### 5.1. Structural validity

Verify required fields, numeric types, units, references, and cross-tenant relationships. For example:

- Entries must point to an existing operation in the same tenant.
- Account and credit lot must have valid ownership relationships.
- Quantities are non-negative or strictly positive per operation kind.
- Calculations do not overflow and do not vary in precision across layers.
- Each operation kind only produces its defined delta patterns.

When using foreign keys, model multi-tenant relationships so an object cannot link across tenants merely because an ID exists.

### 5.2. Arithmetic consistency

Reconstruct balances from the ledger and compare against the aggregate balance table. Simultaneously check rules such as non-negative balances in no-overdraft models.

Checking only the final balance is insufficient. An account might have dipped to −50 credits before receiving a 100-credit grant and returning positive. If overdraft is forbidden, check running balances after every movement in system-guaranteed order.

### 5.3. State machine validity

Reconcile operations against the reservation lifecycle:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Valid credit hold
    RESERVED --> SETTLED: Settle
    RESERVED --> RELEASED: Release
    SETTLED --> [*]
    RELEASED --> [*]
```

In this single-termination model:

- A reservation must never be both `SETTLED` and `RELEASED`.
- Never settle again after termination.
- Post-settlement refunds are new operations referencing the original charge.
- Total remaining holds must match the `reserved` balance per account and unit.

If pending-expiration or cancellation states exist, include them in the real model. Auditing must not assume timing out automatically permits a full release.

### 5.4. Validity of the billing obligation

Verify operations have real grounds and amounts follow rules:

```text
credits to charge
  = locked_pricing_function(valid_usage, unit, product_conditions)
```

Questions to answer:

- Was the job validly accepted before execution?
- Does usage belong to the authorized job and execution source?
- Do price, rounding, discounts, and caps match the locked version?
- Did multiple operations charge for the same billable event?
- Do total refunds exceed the refundable portion of the original transaction?

These checks catch abuses where balances and ledger still reconcile cleanly.

### 5.5. Authorization and approval ordering

Verify permissions at the time the operation was accepted per system policy. Sufficient evidence is needed for tenant, project, payer account, limits, and approvals where applicable.

A user currently being an admin does not prove they had permission when executing a past operation. Conversely, having permissions revoked today does not automatically make all historical transactions unauthorized.

For service actions, verify both the executing service's permission and the business basis it acted upon. A worker account allowed to update multiple tenants does not make every message the worker receives valid.

## 6. Example: balances match yet refunds exceed limit

An account has this sequence:

| Step | Operation | `delta_available` | `delta_reserved` | `available` after | `reserved` after |
|---|---|---:|---:|---:|---:|
| 1 | Grant 100 | +100 | 0 | 100 | 0 |
| 2 | Reserve 40 for job J | -40 | +40 | 60 | 40 |
| 3 | Settle J, charge 30 | +10 | -40 | 70 | 0 |
| 4 | Refund 20 from charge J | +20 | 0 | 90 | 0 |
| 5 | Refund 20 again from charge J | +20 | 0 | 110 | 0 |

If both refunds were recorded in the ledger and applied to the balance as shown, arithmetic reconciliation yields 110 with zero discrepancy. Nor is any balance negative.

Yet the original charge was only 30, while total refunds hit 40. An invariant was violated:

```text
SUM(refund.quantity for original charge) <= refundable_amount of original charge
```

Assuming all 30 credits were refundable, the second refund could refund at most 10 credits. If two requests for 20 run concurrently, each reading 0 refunded and accepting is a race-condition bug.

Prevention requires atomically protecting the remaining refundable amount, not just adding a read check. Retries with the same idempotency key must return the old outcome; distinct keys must still obey the total refund cap.

To give an extra 10 credits as customer goodwill, use a dedicated grant or adjustment operation with its own permissions and reason. Do not disguise it as a fake refund that corrupts history.

## 7. Designing constraints to prevent drift at the source

Auditing detects issues, while constraints prevent them from occurring. Reference constraints include:

```text
UNIQUE (tenant_id, operation_id)
UNIQUE (tenant_id, operation_id, line_no)
UNIQUE (tenant_id, account_id, credit_unit, account_version)
UNIQUE (tenant_id, operation_kind, business_event_id)
```

The last constraint applies only when each `(operation_kind, business_event_id)` pair legitimately has at most one operation. If a job has multiple valid usage events, assign event IDs per segment; never use `job_id` alone to block subsequent valid charges.

`business_event_id` must be validated against real event sources. Callers changing an ID string must not turn the same obligation into a fresh charge or refund.

For account version numbers in the example, assume each ledger entry for an account and unit receives the next sequential version under the same lock, and the balance row stores the last applied version. If an implementation assigns one version per multi-line operation, define locking and replay logic accordingly rather than copying the constraint above verbatim.

Do not rely on auto-increment IDs or timestamps as reliable commit ordering. IDs can have gaps from rollbacks, and a transaction acquiring an ID earlier might commit later. Only assert gapless continuity when the system truly guarantees a gap-free version sequence across committed changes.

Related updates to balance, reservation, ledger, operation, and deduplication records must share a transaction when inside the same database. Otherwise, audits will continually uncover intermediate states that should have been prevented by design.

## 8. Reconciling on a consistent snapshot

### 8.1. Avoiding false alerts while writes are in flight

Suppose an audit job reads the balance table before a settlement, then reads the ledger after that settlement commits. It may flag a discrepancy even though application transactions worked properly.

Reconciling tables within one database should use a consistent snapshot per engine capabilities and configuration. Verify actual read semantics; sequential `SELECT` queries do not automatically share a single snapshot.

If data spans multiple systems or an analytical store with lag, define cutoffs and pending states. One option uses a watermark declared complete by the source, combined with a grace period and re-checks for late-arriving data.

Never rely solely on `MAX(id)` or client-sent timestamps as proof that all prior transactions committed. For multi-source data, findings may carry a `PENDING_EVIDENCE` status before becoming confirmed discrepancies.

### 8.2. Illustrative balance reconciliation queries

The SQL below assumes:

- `credit_balance` has one row per tenant, account, and unit.
- Every row in `credit_ledger_entry` is committed data, not drafts.
- The ledger starts from 0; opening balances also have entries.
- Both datasets are read in the same consistent snapshot.

```sql
WITH reconstructed AS (
    SELECT tenant_id, account_id, credit_unit,
           SUM(delta_available) AS expected_available,
           SUM(delta_reserved) AS expected_reserved
    FROM credit_ledger_entry
    GROUP BY tenant_id, account_id, credit_unit
)
SELECT b.tenant_id, b.account_id, b.credit_unit,
       b.available, b.reserved,
       COALESCE(r.expected_available, 0) AS expected_available,
       COALESCE(r.expected_reserved, 0) AS expected_reserved
FROM credit_balance b
LEFT JOIN reconstructed r
  ON r.tenant_id = b.tenant_id
 AND r.account_id = b.account_id
 AND r.credit_unit = b.credit_unit
WHERE b.available <> COALESCE(r.expected_available, 0)
   OR b.reserved <> COALESCE(r.expected_reserved, 0);
```

This query checks only accounts that already have balance rows. Check the reverse direction to catch ledger entries missing a projection:

```sql
SELECT DISTINCT l.tenant_id, l.account_id, l.credit_unit
FROM credit_ledger_entry l
LEFT JOIN credit_balance b
  ON b.tenant_id = l.tenant_id
 AND b.account_id = l.account_id
 AND b.credit_unit = l.credit_unit
WHERE b.account_id IS NULL;
```

`SUM` data types and overflow limits must fit the database engine. A wider type than per-entry deltas may be required. These queries illustrate the concept and do not replace testing against your specific schema and database.

### 8.3. Checking historical ordering

Once `account_version` has well-defined ordering, you can compute running balances along history:

```sql
WITH replay AS (
    SELECT tenant_id, account_id, credit_unit, account_version,
           SUM(delta_available) OVER (
               PARTITION BY tenant_id, account_id, credit_unit
               ORDER BY account_version
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS available_after,
           SUM(delta_reserved) OVER (
               PARTITION BY tenant_id, account_id, credit_unit
               ORDER BY account_version
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS reserved_after
    FROM credit_ledger_entry
)
SELECT *
FROM replay
WHERE available_after < 0 OR reserved_after < 0;
```

This query assumes a no-overdraft policy and that each version identifies one ordered step. If bounded overdraft is allowed, replace `available_after < 0` with the real condition, incorporating evidence of the limit effective at that time.

## 9. Two-way reconciliation with business records

### 9.1. From ledger to source

For each operation, verify a valid basis exists:

- `GRANT` has an authorized grant event or grant decision.
- `RESERVE` has an accepted job and matching payer account.
- `SETTLE` has a matching reservation, usage, and pricing policy.
- `REFUND` has an original charge, refund permission, and remaining refundable amount.
- `EXPIRE` has a credit lot, expiration, and valid recoverable portion.
- `ADJUST` has a reason, actor, and approval if policy requires.

Checking only that a ledger entry points to an existing ID can still miss IDs from another tenant, another operation type, or unapproved items.

### 9.2. From source to ledger

The reverse direction finds actions that should have recorded credits but did not:

- Jobs that consumed resources without a matching reservation or charge.
- Accepted credit grant events missing a grant entry.
- Terminated reservations still holding reserved credits.
- Refunds reported successful to users without corresponding movements.
- Outbox or inbox marked processed while the credit operation does not exist.

Do not assume every `FAILED` job must be fully released. A failed job may have incurred billable partial usage. Auditing must apply the billing contract, not just compare technical status names.

### 9.3. Double-charging and over-refunding

Duplicate-charging checks should run on the operation table by business-obligation key, avoiding counting multi-line ledger allocations as multiple charges:

```sql
SELECT tenant_id, operation_kind, business_event_id, COUNT(*) AS operation_count
FROM credit_operation
WHERE operation_kind = 'SETTLE'
GROUP BY tenant_id, operation_kind, business_event_id
HAVING COUNT(*) > 1;
```

This query assumes each settlement event may have at most one operation. If the schema includes drafts, rejected, or cancelled records, filter to effective statuses. Unique constraints on the write path should prevent this; auditing remains valuable for catching legacy data or out-of-band mutations.

For refunds, reconcile summed effective refund quantities by `original_operation_id` against the refundable amount. This cap may be less than the charged amount if products have non-refundable portions, backed by explicit policy and evidence.

Never deduplicate solely by identical amounts and close timestamps. Two legitimate purchases can share a price seconds apart; a duplicate charge can arrive hours later via a replayed message.

## 10. Protecting history and limits of tamper-resistance

### 10.1. Append-only writes, restricted updates and deletes

For effective ledger entries, applications should append new entries rather than modifying old amounts. Ledger write permissions should be restricted to controlled execution paths; reporting accounts need no permission to update balances.

Protective layers can include:

- Database privileges limiting arbitrary updates or deletes on ledger tables.
- Separating routine business operations from special adjustments.
- Logging administrative actions and permission changes.
- Storing backups or checkpoints protected independently from the primary write path.
- Testing backup restoration and completeness of audit data.

Merely naming a table `immutable_ledger` does not make data immutable. Know which principals actually have the ability to alter it, including DBAs and maintenance tools.

### 10.2. What can a hash chain detect?

A tamper-detection mechanism can link entries:

```text
entry_hash = H(previous_hash || canonical_entry_payload)
```

The canonical payload should include meaningful fields: account scope, unit, version, operation, deltas, and related identifiers. Serialization must have explicit rules, avoiding ambiguous concatenation across fields.

Hash chains can help detect content altered relative to a trusted checkpoint. However, an attacker able to alter both the chain and the checkpoint within the same privilege domain can recompute hashes. If the tail is truncated without an independent anchor, the remaining prefix still self-verifies.

Therefore, checkpoints need protection and storage matching the threat model. Even with guaranteed cryptographic integrity, an unauthorized refund recorded initially will still have a completely valid hash. Permission and business auditing remain essential.

### 10.3. Do not force a zero-sum rule onto every ledger type

In this lesson's two-delta model, reserving sums to 0, yet grants increase the sum and consumption decreases it. Do not declare a ledger broken merely because the system-wide delta sum is non-zero.

If choosing a double-entry model, fully define contra accounts and balancing rules for each entry group. Never mix double-entry rules with single-account movement ledgers and audit both with one sum check.

## 11. Audit workflow and discrepancy remediation

### 11.1. Running scoped, evidence-backed audits

An audit run should record:

```text
audit_run_id
rule_version
scope: tenant, account, unit, period, or data version
snapshot_or_cutoff_ref
started_at, completed_at
rules_executed
findings
```

Each finding should specify the violated invariant, affected objects, expected versus observed values, source evidence, impact severity, and remediation status.

Reference statuses:

```text
PENDING_EVIDENCE -> CONFIRMED -> REMEDIATING -> RESOLVED
                 -> DISMISSED_WITH_REASON
```

A finding must not be marked resolved merely because subsequent audit runs stop seeing it after data deletion. Link to investigation outcomes and verifiable remediation actions.

### 11.2. Prioritizing by impact

| Finding type | Potential impact | Initial response |
|---|---|---|
| Charged from unauthorized tenant or account | Object-level permission breach | Restrict affected operation path, preserve evidence, investigate scope |
| Double charge or over-refund | Incorrect entitlements and balances | Block recurrence, identify original operation and retries |
| Projection differs from ledger | Credit decisions may be wrong | Identify source of truth and cause of inconsistent updates |
| Dangling reservation | Credits stuck without clear outcome | Verify execution state before releasing |
| Missing approval evidence | Cannot prove operation was authorized | Look up approval source; never infer validity just because balances match |
| Late-arriving source data | May be lag rather than business error | Hold in pending state and re-check within defined SLA |

Containment measures should be appropriately scoped. Do not lock every account over an unverified alert, yet do not keep allowing consumption from a balance known to be untrustworthy if it worsens drift.

### 11.3. Distinguishing projection fixes from business compensation

Two cases require different handling:

1. **Ledger correct, projection wrong:** rebuild the projection from the verified source via a controlled maintenance mechanism. Never create new credits to force balances to match, as that alters business entitlements again.
2. **Wrong business operation:** record an offsetting or adjustment operation referencing the erroneous one, with proper execution authority and reason. Never edit or delete the original charge to hide history.

Projection recovery must coordinate with in-flight updates, such as checking versions and performing atomic swaps. Summing the ledger and overwriting balances while another request reserves credits can introduce a fresh lost-update bug.

An offsetting entry must have a stable operation ID and deduplication. If the remediation tool is retried, the account must not receive compensation twice. Afterward, re-run the relevant rules and store outcome evidence; original violation history remains alongside the remediated state.

### 11.4. Never auto-refund solely from a balance mismatch

If a projection is 20 credits lower than the ledger, do not immediately conclude 20 must be granted. The ledger might have an extra entry, data might have read across snapshots, or a source operation may be unverified.

Automate fixes only when the fault is clearly classified, a trusted source of truth exists, and an authorized repair mechanism applies. Other cases belong in an accountable investigation workflow, avoiding turning the audit job into an unauthorized credit-issuance path.

## 12. Logic-attack test scenarios

The scenarios below are test designs for this lesson, not run results from a specific system. Inspect balances, operations, ledger, reservations, and permission evidence after every case.

| Scenario | Setup condition | Expected verification |
| --- | --- | --- |
| Retry same key | Commit completes then response is dropped | One effective operation, old outcome returned |
| Same business item, different key | Replay same billable event with new key | No extra charge for the same obligation |
| Two concurrent refunds | Two requests together try refunding past remainder | Total refunded stays within limit; atomic check and record |
| Valid multi-line operation | One operation allocates across two credit lots | Not flagged as double-charge just for having two entries |
| Client-side price tampering | Send price lower than policy | Operation uses authoritative price; audit recomputes same value |
| Cross-tenant via reference | Refund points to another tenant's charge | Rejected with no effect on either account |
| Bypass approval | Call adjustment or grant path directly | Blocked at write path; audit flags any historical violations |
| Mid-write failure | Inject failure after balance update, before entry | Full rollback within same transaction |
| Cancel racing settlement | Two operations contend on one reservation | Only one valid termination, never both full release and charge |
| Final balance positive but dipped negative | Seed spend-before-grant sequence in test data | Replay catches historical violation in no-overdraft model |
| Historical ledger tampering | Alter delta in an authorized test environment | Integrity mechanism and reconciliation detect the change |
| Skewed-time reads | Let audit read across two different snapshots | Verify snapshot design prevents false positives |
| Late-arriving usage | Delay callback or data replica | Finding waits in pending evidence then reclassifies accurately |
| Remediation tool retried | Resend same corrective action | Only one compensation, linked to finding and original operation |

Concurrency cases should synchronize requests at the decision point so they truly overlap. For constraints and snapshots, integration tests on a real database engine are far more meaningful than mocked repositories that always execute sequentially.

Besides fixed cases, generate random sequences of grant, reserve, settle, refund, expire, and retry, verifying after every step: valid balances, matching-tenant sources, preserved refund caps, single-effect events per contract, and replay matching projections.

## 13. Discrepancy investigation exercise

An account in tenant T has this data:

```text
O1 GRANT:   delta_available = +200, delta_reserved = 0
O2 RESERVE: delta_available = -80,  delta_reserved = +80
O3 SETTLE:  delta_available = +20,  delta_reserved = -80
O4 REFUND:  delta_available = +30,  delta_reserved = 0
O5 REFUND:  delta_available = +40,  delta_reserved = 0

O3 actually charged 60 credits.
O4 and O5 both reference O3.
Current projection: available = 210, reserved = 0.
```

Assuming the entire O3 charge is refundable with no extra goodwill grant, answer:

1. Does the projection match the ledger sum?
2. Which business invariant was violated?
3. Which evidence is needed to determine whether the bug came from a retry, concurrency, or unauthorized action?
4. Should O5 be deleted or the balance directly edited to 200?
5. How do you ensure the correction is never applied twice?

Calculation shows the ledger reconstructs exact 210 credits, so simple projection reconciliation misses the problem. Total refunds are 70, exceeding the 60 charge by 10 credits.

Check refund event IDs, idempotency key scopes and fingerprints, actor permissions, timestamps, and refundable-balance concurrency versioning. Two requests using different keys can still breach the cap if the check is not atomic.

Never delete O5 or tweak balances arbitrarily. After verification, remediation must follow policy and granted authority, creating an adjustment or offsetting operation referencing the finding and related operations. Clawing back over-granted credits must also handle cases where credits were already spent or held; never force a negative balance outside policy just to hit a neat number.

Stable remediation IDs, deduplication constraints, and transactional updates prevent tool retries from taking effect twice. Findings close only with evidence of proper remediation and confirmation that the faulty path has been fixed within scope.

## 14. Questions to answer before putting auditing into production

- Are credit types, deltas, and operations defined consistently across the app, reports, and audit jobs?
- Do opening balances or period openings have clear evidence and data baselines?
- Does every charge, refund, grant, and adjustment have a stable business ID and valid origin?
- Are multi-line operations distinguished from duplicate operations?
- Are permissions and approvals at execution time traceable?
- Can reservations, usage, pricing, and ledger be reconciled in both directions?
- Does reconciliation read a single snapshot or use defined lag-handling rules?
- Is the ledger protected against arbitrary edits, and does integrity evidence live outside the same privilege domain where needed?
- Do findings track owners, evidence, states, and remediation history?
- Do recovery tools have proper permissions, deduplication, and safe coordination with live traffic?

A credit ledger audit is trustworthy when it connects numbers to business obligations and execution authority. Matching balances are a necessary condition; whether credits were granted, consumed, or refunded with valid grounds, to the right party, and the right number of times determines if that history is valid.
