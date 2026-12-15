# Rotation compliance in PAM

A dashboard displaying "100% rotation jobs succeeded" is insufficient to conclude the system complies with credential rotation policy. A job may have updated only the password in the vault while the target system still uses the old value; applications may not yet have picked up the new credential; or the old credential may remain usable past its revocation deadline.

**Rotation compliance** is the degree to which defined credential rotation requirements are satisfied for a specific asset scope and point in time or measurement period. This metric must connect three elements: the requirement to be met, actual state on the systems, and verification evidence confirming the result.

In Privileged Access Management (PAM), the goal of measurement is pinpointing where privileged credentials live too long, rotations fail to complete, or evidence is insufficient. Percentages are useful only when operations teams can trace back each non-compliant case for remediation.

## 1. Distinguishing rotation, rotation verification, and compliance

Rotation is the process of replacing a credential or credential generation with a new generation. Depending on credential type, this may involve generating a new password, issuing a new API key, replacing SSH keys, issuing a new certificate, or minting a short-lived dynamic credential.

Rotation verification confirms that required outcomes actually occurred. For example, the new credential is accepted by the target system, required consumers have switched to the new generation, and the old credential has been disabled or expired per policy.

Rotation compliance compares verified results against scope, deadline, and completion criteria. Consequently, all three situations can exist:

- Rotation triggered but failed: no evidence meeting the requirement.
- Rotation completed but late: current state may now be remediated, yet the period's on-time obligation was violated.
- Rotation completed on time but outside the measured scope: cannot be added to that scope's numerator.

Do not default to using the vault record update timestamp as the rotation completion time. Completion time must be when all mandatory policy conditions are met and backed by verification evidence.

### Do not apply one uniform schedule to every credential

This lesson does not prescribe a fixed number of rotation days for all systems. Cycles, deadlines, and rotation mechanisms must derive from credential type, privilege level, exposure, integration capability, and organizational policy.

Shared privileged credentials, service secrets, SSH keys, short-lived certificates, and human user accounts have different properties. In particular, do not extrapolate a privileged secret rotation metric into a requirement for periodic forced changes of every human user password.

A policy without clearly defined subjects and completion criteria creates an ambiguous metric, even if the dashboard still calculates a percentage.

## 2. Choosing the right measurement unit

The measurement unit must bind to an object capable of rotating with an independent lifecycle. A common choice is a **logical credential**: a credential belonging to an authoritative authentication system, identified by a stable ID in inventory.

For example, the credential for service account `svc-reporting` on a database cluster may be provisioned to multiple consuming applications. When measuring by credential, it remains one logical credential; the applications are dependencies requiring verification during cutover.

Distinguish between:

| Object | Meaning in measurement |
|---|---|
| Privileged account | Identity granted privileges; may own multiple credentials |
| Logical credential | Lifecycle object to which rotation policy applies |
| Credential generation | Specific version of a password, key, or certificate |
| Vault copy or cache | Storage or distribution copy of a generation; does not create another logical credential |
| Consumer | Application, agent, job, or user utilizing the credential |
| Rotation obligation | Specific requirement with completion criteria and due deadline |
| Rotation attempt | Execution attempt; multiple attempts may exist for one obligation |

An account with two simultaneously active API keys does not necessarily have only one rotation obligation. Policy must specify whether each key has its own lifecycle or both keys are generations within a single cutover workflow.

Conversely, counting every retry as an independent rotation can inflate "success" counts while the number of protected credentials remains unchanged.

For certificates or dynamic credentials, clarify what is controlled: age of each lease, renewal or issuance capability, expiration of old leases, or rotation of the root credential used to mint leases. Do not combine these objects into one rate if they have different pass conditions.

## 3. Defining the measurement contract before building dashboards

A rotation compliance metric definition should answer at minimum:

| Component | Question that must be answered |
|---|---|
| Scope | Which credentials are in PAM scope, which environments, and which systems? |
| Owner | Who is accountable for the credential, consumers, and policy? |
| Periodic requirement | Maximum age or schedule calculated from which baseline timestamp? |
| Event-driven requirement | Which events mandate rotation, and within what response deadline? |
| Completion criteria | Must the target be updated, consumers switched, and old generation disabled? |
| Transition window | How long may two generations coexist simultaneously, if permitted? |
| Evidence | Which sources verify each condition, and does evidence expire? |
| Exceptions | Who approves, which entities are covered, and when do they expire? |
| Missing data | Displayed as unknown or misclassified as passing? |
| Time | Which time zone, cutoff timestamp, and are late-arriving data accepted? |
| Scope changes | How are newly discovered, decommissioned, or transferred credentials recorded? |

Event-driven requirements may include rotation after credential exposure in an access session, suspected secret compromise, third-party access termination, or ownership transfer. Include event triggers in measurement only when organizational policy explicitly defines triggers and completion conditions.

Do not substitute periodic deadlines for event-driven deadlines. A credential with many days remaining before its routine rotation schedule may still be violating an urgent event-driven rotation requirement.

All thresholds in this lesson are illustrative examples, not universal standards or commitments of any PAM product.

## 4. Determining the exact completion timestamp

For a static secret used by multiple applications, a logical workflow can be described as:

```text
Obligation created
  -> new generation created and applied at target system
  -> required consumers receive new generation
  -> verify required access path with new generation
  -> disable old generation per transition conditions
  -> store evidence and confirm completion
```

Exact technical ordering varies by system. For instance, a dual-key model can generate a new key first, migrate consumers, and then revoke the old key. Systems supporting only a single password may require a different update and recovery strategy.

Measurement must track the control conditions, rather than forcing every system into the exact same execution sequence.

### Example: job succeeded but obligation incomplete

A credential is permitted dual active generations during a 15-minute transition window:

| Time | Event |
|---|---|
| 09:00 | Job generates new generation |
| 09:02 | Vault records new value |
| 09:04 | Target system accepts new credential |
| 09:08 | Required consumers switch to new generation and are verified |
| 09:12 | Old generation disabled with confirmation evidence |

If the contract requires all conditions above, completion time is 09:12. Do not pick 09:02 merely because that is when the job returned success.

If the deadline is 09:10, rotation completed two minutes late. If the deadline is 09:15, rotation completed on time. A still-valid transition window does not automatically extend the obligation deadline; policy must clarify the relationship between those two limits.

### Do not verify by putting secrets into the measurement system

The evidence store may save credential IDs, generation IDs, rotation IDs, timestamps, event sources, and verification outcomes. It does not need passwords, private keys, tokens, or secret values.

To confirm the old credential is no longer valid, prefer revocation evidence, lifecycle status, or a controlled verification check per system design. Do not repeatedly attempt logins with old credentials against production, as that can lock accounts, pollute monitoring, or disrupt services.

## 5. Calculating deadlines and evaluating at a point in time

Let the data cutoff timestamp be `T`. Every status in the report must be understood as status at `T`, not the output of a continuously shifting live query.

For periodic requirements, a simple model is:

```text
periodic_due_at = policy_age_baseline_at + max_credential_age
```

`policy_age_baseline_at` must be a policy-accepted timestamp, such as when the current generation was activated and verified. Do not automatically use `discovered_at` or `imported_into_vault_at` without evidence of credential age.

For event-driven requirements:

```text
event_due_at = triggering_event_at + allowed_response_time
```

One credential can hold multiple simultaneous obligations. The most urgent deadline to act upon is the earliest among open obligations, yet dashboards must still preserve each obligation individually to avoid losing history.

When one rotation satisfies multiple obligations, clear links must connect evidence to each obligation. A rotation occurring before a suspected compromise event cannot automatically satisfy the obligation triggered by that event.

### Edge cases requiring explicit handling

**Newly discovered credential with unknown last rotation:** display `UNKNOWN` or a clearly defined onboarding state. Do not default age to zero. If an approved onboarding grace period exists, display it separately so readers know this is not yet routine policy compliance evidence.

**Credential not yet due:** counted compliant at cutoff only if its baseline and required evidence are valid, and no event-driven obligation is in violation. "No error seen yet" is not equivalent to "verified compliant."

**Decommissioned credential:** leaves active scope only after appropriate evidence confirms authentication capability is disabled. Deleting a vault entry does not prove the credential at the target system stopped working.

**Policy change:** store versions and effective timestamps. If maximum age is shortened, do not silently rewrite historical deadlines to alter previously published results.

**Missing connector data:** status must reflect loss of verification capability. Do not extend passing status indefinitely merely because the last sync succeeded.

## 6. Three core measurements

### 6.1. Compliance rate at cutoff

This measurement answers: among in-scope credentials at `T`, how many satisfy baseline policy and hold valid evidence?

```text
Snapshot rotation compliance(T)
  = credentials compliant with policy at T
    / total in-scope credentials at T
    × 100%
```

A compliant credential must satisfy all relevant criteria under the measurement contract—such as not exceeding maximum age, not violating event-driven obligations, and holding still-acceptable verification evidence.

Credentials lacking evidence stay in the overall denominator if in scope. Separate `UNKNOWN` counts to distinguish confirmed non-compliance from inability to assess.

If the denominator is zero, the result is `N/A`, along with the reason no entities exist in scope. Do not display 100% for an empty scope.

### 6.2. On-time completion rate per period

This measurement answers: among obligations due within the measurement period, how many were satisfied on time?

```text
On-time rotation compliance
  = obligations verified complete no later than deadline
    / total obligations due in the period
    × 100%
```

The unit here is obligations, not credentials. One credential can generate multiple obligations in a period; one rotation can satisfy multiple obligations when conditions permit.

Publish boundary rules explicitly, e.g., measurement period is `[period_start, period_end)` and on-time completion is `completed_at <= due_at`.

An obligation completed past deadline remains `LATE_COMPLETED` in the on-time report. Do not convert it to on-time merely because it was remediated before the dashboard was generated.

For an open, unfinished period, compare only obligations already due up to `T`, and label results provisional. Do not mark obligations with future deadlines as failed.

### 6.3. Overdue backlog at cutoff

This measurement answers: how many obligations have passed their deadline without verified completion?

```text
Overdue backlog(T)
  = unsatisfied obligations with due_at < T
```

Segment backlog by overdue duration, risk tier, owner, and root cause. For example:

- Under one day.
- One day to under three days.
- Three days or more.
- Undetermined age due to missing reliable deadline.

The final group is a data problem; do not place it in an arbitrary age bucket. Bucketing thresholds must match policy timelines, especially for emergency obligations with deadlines in minutes or hours.

The three measurements complement each other. Snapshot compliance may recover after a backlog cleanup sprint while the period's on-time rate remains low. Both are valid views of current state and history.

## 7. Exceptions and evidence quality

### 7.1. Approved exceptions do not equal rotated

A legacy system may lack automated rotation support or a service may need deferral to avoid downtime. Exceptions must specify target entity, justification, approver, compensating controls, expiration date, and remediation plan.

To avoid confusion, publish both side by side:

```text
Strict compliance
  = credentials meeting baseline policy / all in-scope credentials

Exception-adjusted compliance
  = credentials meeting baseline policy
    / (all in-scope credentials - credentials with valid exceptions)
```

The second formula is meaningful only when the exception set is consistently defined, in scope, and disjoint from the passing set in the numerator. If an organization uses another definition, publish the exact formula instead of reusing the same metric name.

Expired exceptions must return to standard evaluation. Do not auto-renew or turn them into "not applicable" to avoid generating backlog.

### 7.2. Snapshot example with 100 credentials

Suppose at cutoff there are 100 credentials in scope. The following mutually exclusive categories are used for presentation:

| Group | Count | Contribution to strict numerator |
|---|---:|---:|
| Meets baseline policy with complete evidence | 82 | 82 |
| Fails baseline policy but holds active exception | 5 | 0 |
| Overdue, incomplete, not in other groups | 4 | 0 |
| Insufficient data to determine status | 6 | 0 |
| Unremediated failed rotation result, not in other groups | 3 | 0 |
| Total | 100 | 82 |

Then:

```text
Strict compliance             = 82 / 100 × 100% = 82%
Exception-adjusted compliance = 82 / 95 × 100%  ≈ 86.32%
Known-state coverage          = 94 / 100 × 100% = 94%
```

94% coverage means only that 94 credentials have enough data to classify under this model. It does not mean 94 credentials are compliant or have successful rotation evidence.

In operational data, one credential may simultaneously have a failed rotation and be overdue. Keep individual root-cause labels alongside a priority rule for selecting the primary display bucket so summary tables do not double-count.

### 7.3. Separating successful verification coverage

If measuring successful rotation evidence is needed, use a dedicated metric such as:

```text
Verified-rotation evidence coverage
  = credentials with policy-accepted rotation evidence
    / credentials requiring that type of evidence
```

Do not rename this metric to compliance without reconciling deadlines, scope, and event-driven obligations.

## 8. Designing traceable data

A rotation compliance pipeline must preserve links across inventory, policy, obligations, executions, and evidence.

The example below is an illustrative structure, not a specific PAM product's schema:

```json
{
  "obligation_id": "obl-demo-0184",
  "credential_id": "cred-demo-reporting-prod",
  "policy_version": "rotation-policy-v3",
  "trigger_type": "SCHEDULED",
  "not_before_at": "2026-10-10T00:00:00Z",
  "due_at": "2026-10-11T00:00:00Z",
  "rotation_id": "rot-demo-0901",
  "generation_ref": "generation-demo-42",
  "new_generation_verified_at": "2026-10-10T22:02:00Z",
  "required_consumers_verified_at": "2026-10-10T22:06:00Z",
  "old_generation_disabled_at": "2026-10-10T22:12:00Z",
  "completed_at": "2026-10-10T22:12:00Z",
  "evidence_state": "ACCEPTED",
  "evaluated_at": "2026-10-11T00:00:00Z"
}
```

`not_before_at` is the earliest timestamp at which an outcome may satisfy the obligation per control definition. For event-driven obligations, this prevents using an earlier pre-event rotation to satisfy the new requirement.

The verification fields are merely an example for one static secret type. If a policy does not require consumer cutover in this manner or old credentials expire automatically, use appropriate evidence rather than fabricating timestamps to fill a schema.

Other critical data include:

- Risk tier and sensitivity of the target system.
- Credential owner and consumer owners.
- Credential type and rotation mechanism.
- Attempt IDs, outcomes, and failure reasons.
- Evidence source, event timestamp, and collection timestamp.
- Exception IDs alongside effective and expiration timestamps.
- Decommission status and disablement evidence.
- Evaluation algorithm version and snapshot timestamp.

Generation IDs are secret-free identifiers issued by the lifecycle system or inventory. Do not hash a weak password to create a public identifier, as that can create extra data aiding password guessing.

### Event time and ingest time

An event may occur before the deadline yet be collected after the deadline. Therefore, distinguish:

```text
event_at     = timestamp when the control action actually occurred
ingested_at  = timestamp when the pipeline received the event
```

Reports can apply a late-data wait window before finalizing. When adding data after publication, record a revision version and reason; do not overwrite reports without an audit trail.

Timestamps from unsynchronized clocks or lacking provenance should not be automatically accepted. Normalizing data to UTC ensures consistent comparison, but cannot fix a wrong source clock.

## 9. SQL example for calculating on-time rate

Suppose the pipeline produces an evaluation table `rotation_obligation_evaluation` with exactly one row per obligation per snapshot. The table has fields:

| Field | Meaning |
|---|---|
| `snapshot_id` | Fixed snapshot identifier |
| `obligation_id` | Unique obligation identifier within snapshot |
| `due_at` | Policy-applied deadline |
| `not_before_at` | Earliest accepted completion time for the obligation |
| `completed_at` | Full completion timestamp per evidence |
| `accepted_evidence` | Pipeline accepted evidence under policy |
| `risk_tier` | Risk tier for analytical slicing |

The following SQL example uses PostgreSQL syntax and illustrative modeled data. It is not a command to run directly against a specific PAM system. Snapshot `demo-2026-11-08` is assumed frozen at 00:00 UTC on 2026-11-08, after all deadlines in the period have passed.

```sql
WITH params AS (
    SELECT
        'demo-2026-11-08'::text AS snapshot_id,
        TIMESTAMPTZ '2026-11-01 00:00:00+00' AS period_start,
        TIMESTAMPTZ '2026-11-08 00:00:00+00' AS period_end,
        TIMESTAMPTZ '2026-11-08 00:00:00+00' AS as_of
),
cohort AS (
    SELECT
        e.obligation_id,
        e.due_at,
        CASE
            WHEN e.accepted_evidence IS TRUE
             AND e.completed_at >= e.not_before_at
             AND e.completed_at <= p.as_of
            THEN e.completed_at
            ELSE NULL
        END AS accepted_completion_at
    FROM rotation_obligation_evaluation e
    CROSS JOIN params p
    WHERE e.snapshot_id = p.snapshot_id
      AND e.due_at >= p.period_start
      AND e.due_at < p.period_end
      AND p.as_of >= p.period_end
),
totals AS (
    SELECT
        COUNT(*) AS due_obligations,
        COUNT(*) FILTER (
            WHERE accepted_completion_at <= due_at
        ) AS on_time,
        COUNT(*) FILTER (
            WHERE accepted_completion_at > due_at
        ) AS late_completed,
        COUNT(*) FILTER (
            WHERE accepted_completion_at IS NULL
        ) AS unresolved_at_snapshot
    FROM cohort
)
SELECT
    due_obligations,
    on_time,
    late_completed,
    unresolved_at_snapshot,
    ROUND(
        100.0 * on_time / NULLIF(due_obligations, 0),
        2
    ) AS on_time_compliance_pct
FROM totals;
```

The `as_of >= period_end` condition indicates this report covers a closed period. If used for an open period, a different definition taking only already-due obligations is needed, rather than keeping the same query and interpreting it as a final report.

This query rests on an important premise: `accepted_evidence` has been evaluated against all control conditions. Do not set that flag merely by checking `job_status = 'SUCCESS'`.

Additionally, verify uniqueness of `(snapshot_id, obligation_id)` before aggregating. Joining each obligation to all attempts or all consumers and counting rows will multiply the denominator.

### Reading an illustrative result

A period has:

```text
due_obligations        = 480
on_time                = 432
late_completed         = 24
unresolved_at_snapshot = 24
```

The on-time rate is:

```text
432 / 480 × 100% = 90%
```

456 obligations were completed as of the snapshot, corresponding to 95%. However, 95% is the completion rate at cutoff, not the on-time completion rate. Both numbers must have distinct names and meanings.

When the 24 still-open obligations are resolved in the next period, the current backlog drops. The on-time rate for the closed period remains 90%, unless a valid evidence adjustment is made per published procedure.

Querying by in-period deadlines excludes older backlog whose deadlines preceded the period start. Dashboards must include a separate query for backlog at `T`; otherwise, long-standing control debt can vanish from new-period screens.

## 10. Common distortions

### Using only vault-onboarded credentials as the denominator

The dashboard may show 100% while many privileged credentials remain outside PAM. This rate only demonstrates results across the managed set.

Name the scope explicitly and display management coverage or discovery coverage next to the metric. Do not use results from the onboarded set to represent all privileged credentials in the organization.

### Counting jobs instead of obligations or credentials

One failing credential can generate dozens of retries. Counting successful and failed attempts makes retry-heavy systems skew the percentage in ways unrelated to compliance.

Retain attempts to analyze automation reliability; aggregate compliance by the defined unit.

### Averaging group percentages

Group A achieves 9/10, group B achieves 50/100. The arithmetic mean of 90% and 50% is 70%, whereas the true pooled rate by entity count is:

```text
(9 + 50) / (10 + 100) × 100% ≈ 53.64%
```

To obtain module-wide or org-wide rates, sum numerators and denominators of non-overlapping groups and recompute. If using risk weights, publish a separate metric with explicit weights and calculation rules.

### Turning discovery date into rotation date

Importing an old secret into the vault does not make that secret fresh. Without a reliable baseline, mark data unknown and handle per onboarding policy.

### Verifying only the new generation

A working new credential does not prove the old credential stopped working. For policies requiring revocation, missing revocation evidence means a completion criterion is missing.

### Deleting failing credentials from inventory

A credential still accepted by the target system remains a risk even after deletion from the management tool. Actual decommission evidence is required before removal from active scope; keep history in period reports.

### Using exceptions to improve metrics

Increasing exceptions can raise the exception-adjusted rate without completing a single additional rotation. Always display strict compliance, exception counts, exception ages, and expiration dates.

### Keeping dashboards green when telemetry drops

If connectors stop emitting events, results must expose lag and uncertainty. Do not hold green status indefinitely based on stale prior successes.

## 11. From dashboards to operational action

A useful report should allow drilling from summary figures down to the credential or obligation needing action without displaying secrets.

Essential columns for the remediation queue include `credential_id`, target system, owner, risk tier, obligation type, deadline, overdue duration, latest result, missing evidence, and exception ID if present.

Prioritize along three dimensions:

1. Privilege level and impact if the credential is abused.
2. Trigger type, especially suspected compromise events or emergency revocations.
3. Overdue duration and likelihood that the old credential remains active.

Do not prioritize only easy credentials just to boost percentages quickly. One very high-privilege credential can matter far more than many test credentials despite contributing equally to the numerator.

### When rotation fails

Operations teams must identify where the failure occurred: generation creation, target update, consumer distribution, new-generation validation, old-generation revocation, or evidence recording.

Before retrying, check the real state of both generations and affected consumers. Blind retries can spawn extra credential generations, cause state drift between vault and target, or break application access.

For application-side errors, coordinate with consumer owners and use approved change processes. If a temporary exception is needed, log the specific risk and expiration; do not flip failed status to passing.

### When evidence is missing

Restore telemetry sources, reconcile events, or run an authorized verification step. Do not infer success merely because the application is still running: the application may still be using a cached old credential.

### When credential exposure is suspected

Follow incident response procedures and event-driven rotation obligations. Compliance metrics supply the list and evidence, while isolation, session revocation, or investigation decisions follow the organization's incident response scope.

## 12. Verifying measurement accuracy with simulated data

Before using a metric for governance reporting, test it on a small dataset with hand-calculated outcomes. Real credentials are not needed to verify formulas.

Suppose six obligations have deadlines in a closed period:

| Obligation | State at snapshot | On-time classification |
|---|---|---|
| O1 | Valid evidence, completed before deadline | Pass |
| O2 | Valid evidence, completed exactly at deadline | Pass |
| O3 | Valid evidence, completed after deadline | Fail; remediated late |
| O4 | Job reported success, missing required old-credential revocation evidence | Fail; still open |
| O5 | Incomplete, holds temporary exception | Fail baseline policy; track exception separately |
| O6 | Rotation result recorded before event-driven obligation's `not_before` timestamp | Fail; evidence does not satisfy obligation |

Considering only baseline policy in this example:

```text
Total due obligations = 6
On-time               = 2
Late completed        = 1
Unsatisfied           = 3
On-time rate          = 2 / 6 × 100% ≈ 33.33%
```

O5's exception must be published alongside the results. It does not turn O5 into an on-time rotation in the strict metric.

Add edge cases to test the pipeline:

- Two successful attempts referencing the same obligation: numerator increases by only one.
- One credential with two independent obligations: keep both in obligation-based measurement.
- Late-arriving evidence with trustworthy event timestamps: apply report revision rules properly.
- Zero obligations in period: rate is `N/A`.
- Credential changes owner: do not lose deadlines or obligation history.
- Exception expires right at cutoff: apply published validity rules.
- Backlog carried over from prior period: appears in current backlog even though absent from the new period's deadline cohort.
- Missing baseline evidence for current credential: do not automatically count as fresh or compliant.

These checks verify measurement logic. They do not replace integration verification of rotation on target systems.

## 13. Presenting results so readers understand accurately

A rotation compliance report should state scope, measurement unit, cutoff timestamp, policy version, and data status. Example:

> At cutoff, 82/100 in-scope credentials comply with baseline policy. There are 5 active exceptions and 6 credentials lacking sufficient data to classify. During the measurement period, 432/480 due obligations completed on time, corresponding to 90%. Overdue backlog is tracked separately, including obligations from prior periods.

This report conveys both what is verified and what remains unknown, while separating current snapshot status from on-time execution results.

Trustworthy rotation compliance relies on complete inventory, clear deadlines, and evidence tied to real control outcomes. When a non-compliant value appears, operations teams must be able to answer which credential, which obligation, which missing condition, who remediates it, and by when it must finish.
