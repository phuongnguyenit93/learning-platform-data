# Access review completion in PAM

## 1. What does this metric tell us?

**Access review completion** is the degree to which access reviews within a defined scope have been completed. In Privileged Access Management (PAM), that scope may cover server administrative rights, shared account access via a vault, database administrator roles, JIT activation eligibility, or privileges to operate a service account.

An access review campaign typically requires an authorized reviewer to answer: **does this principal still need this privilege on this resource, with its current scope and duration?**

Completion rate helps managers track decision progress. It does not by itself prove that decisions were accurate, excess privileges were removed, or the system meets all audit requirements.

For example, a campaign has 200 items to review and 150 valid decisions have been recorded:

```text
Decision completion = 150 / 200 × 100% = 75%
```

The figure 75% does not tell us:

- How many decisions were made before the deadline.
- Whether reviewers had sufficient authority and evidence or merely rubber-stamped approvals.
- Whether privileges marked for revocation have actually disappeared on target systems.
- Whether uninventoried accounts were left outside the campaign.

Therefore, in this lesson, **completion defaults to completion of valid review decisions**. Executing privilege changes is measured separately via remediation completion and end-to-end lifecycle closure rate. Organizations may choose a different definition, provided it is explicitly stated in the metric contract and applied consistently.

## 2. Defining the counting unit before setting targets

### 2.1. Do not equate one account with one review item

One account can hold multiple privileges across multiple systems. If counting only accounts, approving one privilege could inadvertently make the entire account appear finished.

A privileged review item should tie to a sufficiently specific entity, such as:

```text
Campaign
  + principal or accountable party
  + account / identity
  + privilege or role
  + target resource
  + applicable scope of the privilege
```

This is a reference model, not a mandatory key for every platform. Organizations must adapt it to actual provisioning structures and assign a stable `review_item_id` to each item.

Examples:

| Item | Identity | Privilege under review | Target system | Question to decide |
|---|---|---|---|---|
| R-101 | Operator A | Right to use admin account via vault | Production server cluster | Is account usage access still needed? |
| R-102 | Operator A | Eligibility to activate JIT role | Production database | Are scope, conditions, and duration still appropriate? |
| R-103 | Service account B | Application admin role | Integration system | Does the application need this entire role? |
| R-104 | Vendor group C | Privilege to open privileged sessions | Network devices | Are the contract and support window still active? |

Completing R-101 does not complete R-102. For service accounts, lacking a direct human login does not remove review responsibility; the application owner or service owner must carry appropriate accountability.

### 2.2. Group-based privileges, JIT privileges, and shared accounts

Counting must reflect the actual path leading to special privileges:

- **Group-based privileges:** specify whether reviewing group membership, role assignments to groups, or both layers. Do not merge both layers into one ambiguous denominator.
- **JIT:** review eligibility to request or activate privileges, allowed scope, and approval policies. Do not treat every individual activation as a periodic access review item unless the campaign is explicitly designed that way.
- **Shared accounts:** review both parties authorized to use the account and account ownership responsibilities within campaign scope. Do not substitute the number of credentials in the vault for the number of people holding access rights.
- **Service accounts:** review business justification, owner, effective privileges, and application dependencies. A rotated credential does not mean the privilege has been reviewed.
- **Inherited privileges:** display exact scope and inheritance chains so reviewers do not approve a role label without understanding impacted resources.

The counting unit must be granular enough to drive corrective actions, without arbitrary splitting designed to inflate completion percentages.

## 3. Building an accountable denominator

### 3.1. Locking campaign scope

Before launching review requests, specify:

1. Environments, resources, account types, and privilege types in scope.
2. Inventory sources: IAM, directories, vault, JIT systems, and privilege state at targets.
3. Data snapshot timestamp, time zone, deadlines, and applicable policy.
4. Deduplication and entity identification rules.
5. Decision owners, delegation workflows, and ownerless-item handling.
6. Conditions for a decision to count as valid.
7. Handling of privileges created, modified, or disappearing while the campaign runs.

If scope includes only accounts inside the vault, the dashboard must say so explicitly. Do not rebrand it as "all enterprise privileges" without reconciling against non-PAM privilege discovery sources.

### 3.2. Fixed denominator vs. rolling denominator

Two common implementations exist:

| Measurement approach | Characteristics | Control points |
|---|---|---|
| Snapshot-based campaign | Eligible item list is frozen at a point in time | Track new privileges via supplemental flows; do not silently delete hard-to-handle items |
| Continuous review | Items are added by events, privilege age, or periodic timers | Fix cohort selection rules and publish item entry/exit counts each period |

In a snapshot campaign, reassigning a reviewer does not shrink the denominator. An item blocked by missing data still needs resolution; it does not automatically become out of scope.

If duplicate records, pre-snapshot removed privileges, or mis-scoped resources are found, scope adjustments may occur through an approved process. Maintain before/after trails and reasons; do not retroactively alter figures without notice.

A record showing "privilege disappeared" also needs target verification. Depending on policy, it may be closed with verified-removal outcome or recorded as a scope adjustment. These two paths must not be mixed arbitrarily within the same time series.

### 3.3. Count only due items when reporting overdue status

At reporting timestamp `T`, let:

```text
E(T) = set of valid, in-scope items that have reached due date at T
C(T) = subset of items in E(T) with a valid decision at T

Decision completion(T) = |C(T)| / |E(T)| × 100%
```

This denominator fits reporting on due items. To track full-campaign progress ahead of deadlines, use the entire eligible campaign set under a distinct name, such as `campaign_progress`.

Do not compare two dashboards directly when one uses all assigned items and the other uses only due items.

When the denominator equals 0, return **N/A — no eligible items**, rather than 100%. Distinguish "no work required" from "all required work completed."

## 4. What constitutes a valid decision?

### 4.1. Not merely clicking a button

To enter the numerator, an item must satisfy published organizational conditions. For example:

- The reviewed object is clearly identified without confusing privilege versions.
- The reviewer is validly assigned and holds authority under policy.
- A clear outcome exists: retain, revoke, or reduce/modify scope.
- Policy-compliant rationale exists, such as business need, application owner confirmation, or approved exception.
- Mandatory approval layers are complete, if policy requires multi-stage review.
- Completion timestamp and sufficient audit evidence exist.
- No pending requests for additional information or invalidated decision states remain.

For a system with two mandatory approval layers, manager approval without resource-owner approval means the item is not yet complete. Do not count individual approval clicks as independent completed items.

### 4.2. Reference state model

```text
Unassigned / Ownerless
          |
          v
       Assigned
          |
          v
      Under Review
          |
          v
  Needs More Info ---> Return to Review
          |
          v
    Valid Decision
       |- Retain --------------> Close per policy
       |- Revoke -> Execute -> Verify at target -> Close
       \- Reduce -> Execute -> Verify at target -> Close
```

"Valid decision" and "closed" are two distinct milestones. For retain decisions, no technical change may be needed; closure still requires satisfying remaining policy conditions.

An approved exception may justify conditional retention if policy permits and approval workflow finishes. In that case, attach expiration date, owner, and control conditions. A pending exception request is not a completed decision.

### 4.3. Cases not counted as complete

| Scenario | Recording under this lesson's model |
|---|---|
| Reviewer opens the screen or reads reminder email | Incomplete |
| Reviewer reassigns item to someone else | Incomplete; remains in denominator |
| "Retain" selected but mandatory approval layer missing | No valid decision yet |
| Missing owner or effective privilege cannot be determined | Blocked; do not drop from denominator merely because it is hard |
| Revoke decided but target system still holds the privilege | Decision complete; remediation and lifecycle closure incomplete |
| Reduce decided but API only acknowledged request | Remediation not yet verified |
| Exception approval pending | Incomplete |
| Prior decision reopened due to bad data | No longer counts as a valid decision in current state |

If a dashboard uses a single status named `DONE`, it easily conflates the scenarios above. Store decision status, remediation status, and closure status separately.

## 5. Companion metric set

### 5.1. Decision completion rate

```text
Decision completion
  = items with valid decisions
    / eligible items in cohort
    × 100%
```

Retain, revoke, and reduce can all be valid decisions. This rate reflects only decision-process completion, without judging one outcome type as "better" than another.

### 5.2. On-time completion rate

```text
On-time decision completion
  = items with valid decisions completed no later than item deadline
    / eligible due items
    × 100%
```

The denominator is all due items, not only completed items. Dividing on-time decisions by completed decisions yields a different ratio that can hide many unprocessed items.

A decision finished past deadline raises current completion but must not be changed to on-time. If deadlines are extended, retain both original and revised deadlines to report performance against original commitments alongside progress against approved extensions.

### 5.3. Remediation completion

```text
Remediation completion
  = items needing privilege change that were executed and verified satisfactory
    / items with valid decisions requiring privilege change
    × 100%
```

Cohort and calculation timestamp must be published. In a snapshot campaign, current privilege-change decisions may be reported overall; for SLA tracking, evaluate remediation actions that have reached their due dates separately.

Privilege revocation in PAM does not always mean deleting an account. Actions may include removing group membership, removing checkout rights, removing target roles, narrowing JIT scope, or ending vendor access. Verify that the exact access path was eliminated.

### 5.4. End-to-end lifecycle closure rate

```text
End-to-end closure
  = items with valid decision meeting all closure criteria
    / eligible items in cohort
    × 100%
```

For retain items, closure criteria may include complete evidence and approval layers. For revoke/reduce items, add successful execution and target verification evidence.

If an organization names end-to-end closure "access review completion," document that clearly; do not mix figures from this model with decision-only figures.

### 5.5. Backlog, aging, and criticality

Alongside percentages, display absolute counts:

- Due items lacking a valid decision.
- Items blocked by missing owners, data, or reviewer conflicts.
- Items with privilege-change decisions whose remediation is incomplete.
- Overdue items grouped by meaningful age buckets, e.g., 1–7 days, 8–30 days, and over 30 days.
- Reopened items, invalidated decisions, or insufficient evidence.

Overdue age is calculated from the item's due date to reporting time, applying only while the target milestone remains unmet. Remediation aging must use its own remediation deadline, not the decision deadline.

Risk-weighted rates can be calculated if weights are predefined:

```text
Weighted completion = sum of weights of completed items / sum of weights of eligible items
```

Do not use weighted rates to replace actual counts entirely. Ad-hoc weights invented after a campaign starts can destroy comparability.

## 6. Complete example: 75% decided is not 75% closed

A privileged access review campaign begins with source data:

```text
240 source records
  - 20 confirmed duplicate records
  = 220 unique items
  - 20 out-of-scope items approved prior to freeze
  = 200 eligible items
```

The 200-item cohort is frozen. At reporting time, all items are due. During the campaign there were 12 reviewer reassignments, which neither create extra items nor shrink the denominator.

Current outcomes:

| Outcome | Item count |
|---|---:|
| Valid retain decision | 110 |
| Valid revoke decision | 30 |
| Valid reduce decision | 10 |
| No valid decision yet | 50 |
| **Total** | **200** |

Among the 150 valid decisions, 130 finished on or before deadline and 20 finished late. Among the 50 incomplete items, 8 lack owner information; those 8 remain in the 200 denominator.

Regarding remediation:

| Change group | Action needed | Executed and verified | Verification pending |
|---|---:|---:|---:|
| Revoke | 30 | 22 | 8 |
| Reduce | 10 | 7 | 3 |
| **Total** | **40** | **29** | **11** |

Assuming all 110 retain items meet closure criteria and the 29 verified change items are closed:

```text
Decision completion         = 150 / 200 = 75.0%
On-time decision completion = 130 / 200 = 65.0%
Remediation completion      = 29 / 40   = 72.5%
End-to-end closure          = 139 / 200 = 69.5%

Decision backlog            = 50 items
Remediation backlog         = 11 items
```

The two backlogs belong to different stages. Undecided items are not yet included in the 40 items with privilege-change decisions.

Reporting "75% safe" could mislead readers into thinking privileges needing revocation were correspondingly removed. A better statement is:

> The campaign has completed decisions for 150/200 items; 130/200 items were decided on time. 11 items have pending privilege-change verifications. In total, 139/200 items have closed the full lifecycle.

Keeping counts alongside ratios clarifies remaining work volume and reduces rounding misunderstandings.

## 7. Data design and reproducible computation

### 7.1. Minimum data

An aggregation record may contain:

| Group | Illustrative fields | Purpose |
|---|---|---|
| Identity | `campaign_id`, `review_item_id`, `assignment_snapshot_key` | Prevent double-counting, link exact snapshot |
| Scope | `target_id`, `environment`, `entitlement_id`, `risk_tier` | Analyze where privileges apply |
| Accountability | `owner_id`, `reviewer_id`, `reviewer_role` | Identify accountability and authority |
| Deadlines | `snapshot_at`, `due_at`, `original_due_at` | Compute cohorts and timeliness |
| Decision | `decision`, `decision_valid`, `decision_completed_at` | Determine numerator |
| Remediation | `remediation_required`, `remediation_due_at`, `target_verified_at` | Separate decision from execution |
| Closure | `closed_at`, `closure_valid` | Measure full lifecycle |
| Evidence | `policy_version`, `evidence_ref`, `event_version` | Traceability and reproducibility |

`assignment_snapshot_key` must remain stable per entitlement item in the snapshot. Do not include the current reviewer inside the identity key, because changing reviewers must not create duplicates of the same item.

Do not place passwords, private keys, tokens, or raw credentials into evidence. Use references to access-controlled evidence stores; identity details on dashboards must also be role-restricted.

### 7.2. SQL aggregation example

The example below uses PostgreSQL-like syntax and assumes table `review_item_as_of` holds **valid state as of the reporting timestamp**, with one row per `review_item_id` per campaign. This is an illustrative model; field names and parameter syntax depend on the actual system.

```sql
WITH due_items AS (
    SELECT review_item_id,
           due_at,
           decision_valid,
           decision_completed_at,
           remediation_required,
           target_verified_at,
           closure_valid,
           closed_at
    FROM review_item_as_of
    WHERE campaign_id = :campaign_id
      AND eligible = TRUE
      AND due_at <= :as_of
),
counts AS (
    SELECT COUNT(*) AS due_count,
           COUNT(*) FILTER (
               WHERE decision_valid = TRUE
                 AND decision_completed_at IS NOT NULL
                 AND decision_completed_at <= :as_of
           ) AS decided_count,
           COUNT(*) FILTER (
               WHERE decision_valid = TRUE
                 AND decision_completed_at IS NOT NULL
                 AND decision_completed_at <= due_at
           ) AS on_time_count,
           COUNT(*) FILTER (
               WHERE decision_valid = TRUE
                 AND decision_completed_at <= :as_of
                 AND remediation_required = TRUE
           ) AS remediation_count,
           COUNT(*) FILTER (
               WHERE decision_valid = TRUE
                 AND decision_completed_at <= :as_of
                 AND remediation_required = TRUE
                 AND target_verified_at IS NOT NULL
                 AND target_verified_at <= :as_of
           ) AS remediated_count,
           COUNT(*) FILTER (
               WHERE decision_valid = TRUE
                 AND decision_completed_at <= :as_of
                 AND closure_valid = TRUE
                 AND closed_at IS NOT NULL
                 AND closed_at <= :as_of
           ) AS closed_count
    FROM due_items
)
SELECT due_count,
       decided_count,
       on_time_count,
       remediation_count,
       remediated_count,
       closed_count,
       ROUND(100.0 * decided_count
             / NULLIF(due_count, 0), 2) AS decision_completion_pct,
       ROUND(100.0 * on_time_count
             / NULLIF(due_count, 0), 2) AS on_time_completion_pct,
       ROUND(100.0 * remediated_count
             / NULLIF(remediation_count, 0), 2) AS remediation_completion_pct,
       ROUND(100.0 * closed_count
             / NULLIF(due_count, 0), 2) AS end_to_end_closure_pct
FROM counts;
```

In this example, remediation is also scoped to the due review items cohort. To report all remediations due under a separate SLA, create a separate remediation cohort and note the difference.

Computation is reliable only if the input data layer ensures:

- Decisions passed all mandatory approval layers before setting `decision_valid = TRUE`.
- `target_verified_at` is set only after reconciling target privilege state, not upon sending the command.
- `closure_valid` verifies all closure requirements, rather than being a manually toggled flag to boost percentages.
- Timestamps are normalized and exclude states occurring after `:as_of`.
- No duplicate rows exist per item due to joining approval or remediation history.

Joining one item with three approval events and using `COUNT(*)` inflates the denominator from one to three. The fix is building a canonical one-row-per-item state before aggregating, rather than slapping `DISTINCT` at the end to mask model defects.

### 7.3. Point-in-time historical reporting

A current-state table cannot accurately answer "how many items were completed on the last day of last month?" if items were later reopened, decisions edited, or deadlines changed.

Use periodic snapshots or versioned event history. When reconstructing a report, select only versions effective at the reporting timestamp while preserving system-recorded timestamps.

For example, an approver decides on the 28th, but the event is ingested only on the 31st:

- Business-time reporting requires rules accepting decision timestamps and evidence.
- "What the system knew on the 30th" reporting requires considering ingest timestamps.
- If late-arriving data changes a published report, publish a revision notice rather than silently editing figures.

Do not trust client-supplied timestamps to prove timeliness without appropriate authentication and validation controls.

## 8. Actionable dashboards

### 8.1. What should be displayed

An operational dashboard should answer: how many items remain, where risk sits, and who needs to act.

Example for the campaign above:

```text
Scope: production privileges in campaign snapshot C-45
Reporting timestamp: published cutoff, with time zone

Valid decisions:              150 / 200  (75.0%)
On-time decisions:            130 / 200  (65.0%)
End-to-end closure:           139 / 200  (69.5%)
Verified privilege changes:    29 / 40   (72.5%)

Undecided:                     50
  Of which missing owner info:  8
Pending remediation verify:    11
```

Useful slices include environment, resource owner, account type, risk tier, reviewer, and overdue age. Expose detailed identity data only to authorized viewers.

### 8.2. Avoid averaging percentages across groups

Suppose:

| Group | Completed | Total items | Rate |
|---|---:|---:|---:|
| A | 9 | 10 | 90% |
| B | 50 | 100 | 50% |

The full-scope rate is:

```text
(9 + 50) / (10 + 100) = 59 / 110 ≈ 53.64%
```

Do not use `(90% + 50%) / 2 = 70%` as the overall completion rate. That average gives a 10-item group the same weight as a 100-item group.

When aggregating across multiple campaigns, clarify whether counting "campaign reviews" or "unique privileges." The same privilege appearing in two periodic cycles represents two valid review obligations, not two distinct privileges.

### 8.3. Analyzing risk behind a high rate

A PAM module may achieve 98% completion, yet the remaining 2% contains all high-level administrative rights or emergency accounts for critical environments.

Therefore, overall reports should include:

- Overdue items in the high-risk group.
- Backlog of privileges belonging to terminated staff or expired vendor contracts.
- Backlog of ownerless service accounts.
- Failed privilege revocations or remaining alternative access paths.
- Resource groups lacking reliable inventory data.

Targets by risk tier, deadlines, and alert thresholds are set by the organization. Illustrative numbers in this lesson are neither legal mandates nor universal thresholds for every system.

## 9. Operating campaigns and handling exceptions

### 9.1. Before launching the campaign

Reconcile sources to discover out-of-PAM privileges, orphaned accounts, and stale owners. Confirm reviewers have sufficient context on effective privileges, relevant usage history, and business justification.

Absence of recent activity is a review signal, not sole proof that a privilege is unneeded. Emergency rights or long-cycle maintenance tasks may see rare use yet still require retention justification and dedicated controls.

Verify execution capability for revoke/reduce decisions before the campaign begins. A fast approval workflow lacking an execution channel simply shifts backlog from decisions to remediation.

### 9.2. While the campaign is running

Send reminders scaled by criticality and remaining time. Route ownerless items into an accountable assignment queue, rather than letting an arbitrary reviewer rubber-stamp them.

When an approver goes on leave or changes roles, record delegation while keeping item IDs and accountability history intact. Do not generate new items with fresh deadlines merely to wipe out overdue status on old items.

For high-risk privileges, priority handling or approved access restrictions may be required. Do not auto-revoke every overdue privilege without assessing application dependencies and appropriate recovery paths.

### 9.3. Post-decision

Execution teams need concrete instructions, not merely a "reject" label. Example:

```text
Item R-103:
- Remove full admin role from the service account.
- Replace with permissions required for necessary tasks within approved scope.
- Check effective privileges on the target system.
- Confirm the application can still perform authorized tasks.
- Save change evidence and verification results.
```

Functional testing does not replace privilege verification, and vice versa. Satisfactory remediation must ensure privilege state matches the decision; accompanying application changes require their own change management process.

If execution fails, keep the item open in remediation stage, recording reason, assignee, and due date. Do not change the decision to "retain" merely to close the ticket.

### 9.4. Closing the campaign

When closing a campaign, archive scope reports, outcomes, open item counts, and approved exceptions. If remaining items transfer to another tracking workflow, preserve linkage so accountability is not lost.

Closing a campaign on the calendar does not mean open obligations vanished. Reports must reflect that clearly.

## 10. Review quality and ways metrics get gamed

### 10.1. High completion but weak control

Warning signs warranting quality assurance review:

- Reviewers approve large batches too quickly relative to the information requiring evaluation.
- All decisions share one generic rationale unrelated to privilege needs.
- Privileges of departed personnel remain retained.
- A reviewer self-approves their own privileges against policy.
- Unusually high retention rates without supporting explanations or audit samples.
- Many decisions are reopened after reconciling effective privileges.
- Long-standing revoke decisions remain where privileges still persist on targets.

These signs are investigation inputs, not automatic proof of fraud or misconduct. A high retention rate may be legitimate if prior provisioning was tightly controlled.

Additional metrics can track review sample pass rates, invalidated decisions, reopened items, and evidence completeness. Disclose sample sizes and selection methods; do not unconditionally extrapolate a handful of sampled items across the entire campaign.

### 10.2. Common distortions

| Distortion | Consequence | Control |
|---|---|---|
| Removing ownerless items from campaign | Rate rises while risk remains | Keep in denominator, track assignment workflow |
| Mass-deferring deadlines then reporting only new dates | Old overdue items disappear | Store original deadlines, disclose changes |
| Counting email opens or confirmation clicks as complete | Superficial progress | Enforce valid decision conditions |
| Closing immediately upon calling revoke API | Target privilege may remain unchanged | Reconcile actual target state |
| Recreating items upon reviewer change | Double-counting or losing aging | Keep item IDs stable |
| Measuring only vault-onboarded privileges | Misses unmanaged privileges | Measure coverage and inventory quality separately |
| Averaging group rates arithmetically | Distorts overall rate | Sum numerators and denominators in the right cohort |
| Dropping all exceptions from reports | Conceals conditionally retained privileges | Show exception counts, expirations, and owners |
| Reporting percentages alone | Hides backlog scale | Display raw counts alongside |

Completion is a progress metric. **Coverage** indicates how much of the population needing control entered review; **decision quality** reflects decision soundness; **remediation** reflects actual privilege changes. These four dimensions support one another without replacing one another.

## 11. Sample metric contract

A specification like this can guide dashboard implementation:

```yaml
metric: pam_access_review_decision_completion
purpose: Track review decision completion for items that have reached due date
unit: review_item
population:
  scope: Privileged entitlements in the approved campaign snapshot
  cohort: Eligible items with due_at no later than reporting timestamp
numerator:
  rule: Valid current decision completed on or before reporting timestamp
  outcomes:
    - retain
    - revoke
    - reduce
denominator:
  rule: All items in cohort, including blocked or ownerless items
zero_denominator: N_A
timestamps:
  storage: UTC
  display: Time zone published alongside report
controls:
  - Item ID stable across reviewer changes
  - Retain policy versions and scope adjustment history
  - Separate completion from remediation and closure
  - Exclude credentials from evidence
reporting:
  show_counts: true
  show_on_time: true
  show_overdue_by_risk: true
  show_remediation_backlog: true
```

This is an illustrative configuration, not a specific product's schema. In practice, add metric owner, update cadence, data lag, reconciliation procedures, and report correction workflows.

Contracts must remain stable across periods. If definitions change, mark the inflection point or recompute history under the same rules before comparing trends.

## 12. Practice exercise

A campaign has 120 eligible items, all currently due. Results:

- 70 items validly retained, all meeting closure criteria.
- 20 items validly revoked; 15 verified successfully revoked.
- 10 items validly reduced; 6 verified complete.
- 20 items lack valid decisions, including 5 lacking owners.
- 85 valid decisions were completed on or before deadline.
- No decisions were reopened and no unmet extra closure criteria exist on verified items.

Determine decision completion, on-time completion, remediation completion, and end-to-end closure.

**Solution:**

```text
Valid decisions       = 70 + 20 + 10 = 100
Decision completion   = 100 / 120 ≈ 83.33%

On-time completion    = 85 / 120 ≈ 70.83%

Items needing change  = 20 + 10 = 30
Remediation complete  = 15 + 6 = 21
Remediation completion = 21 / 30 = 70.00%

Closed items          = 70 + 15 + 6 = 91
End-to-end closure    = 91 / 120 ≈ 75.83%

Decision backlog      = 20
Remediation backlog   = 30 - 21 = 9
```

The five ownerless items belong to the 20 undecided items and remain in the 120 denominator. Do not subtract them before computing.

If the 5 unverified revocations still hold production administrative privileges, the report must call out that risk group even though decision completion exceeds 80%. Next actions are resolving review ownership for the 20 items and executing and verifying the 9 remaining remediations by criticality.

## 13. Key points to remember

Access review completion is meaningful only when readers know which items are counted, in what scope, up to what timestamp, and what defines a valid decision.

In PAM, completing a revoke decision does not yet mean the privilege was removed. Tracking decisions, timeliness, remediation, and end-to-end closure separately lets operations teams see remaining work at each stage.

Always pair counts with ratios, preserve an accountable denominator, and reconcile actual privileges. Combined with coverage, decision quality, and risk-segmented backlogs, the metric supports least privilege and accountability for special privileges.
