# Standing privilege count: counting persistent privileged access in PAM

## 1. What does this metric tell us?

**Standing privilege** is a special privilege that a principal retains continuously on standby for use, rather than being granted only for a specific task within a short, controlled time window. For example, an account permanently attached to a production administrative group holds a standing privilege even if the user has not logged in for weeks.

**Standing privilege count** measures the volume of persistent privileged access according to an agreed counting unit. This metric helps a Privileged Access Management (PAM) program answer: "Within the measured scope, how many powerful permissions remain continuously ready for identities to use?"

A decreasing number can indicate that the organization has shifted from fixed administrative rights to Just-in-Time (JIT), narrowed permissions, or removed unneeded privileges. However, that number is meaningful only when scope, normalization rules, and data completeness remain consistent.

In this lesson, the primary unit is a **normalized effective standing privilege relationship**, shortened to *standing entitlement*. At the same time, we report the number of identities holding at least one standing entitlement to see how many principals hold those privileges. This is an illustrative measurement contract; during implementation, confirm the exact unit used by the organization and its PAM tooling.

> Ten administrative accounts, ten role assignments, and ten effective permissions are three different quantities. Do not use them interchangeably under the same label.

## 2. Distinguishing standing privileges, access sessions, and credentials

An account may have no active sessions yet still retain persistent administrative privileges. Therefore, "no sessions" does not mean "no standing privilege."

Similarly, credential lifetime and privilege lifetime are two distinct factors:

- A short-lived credential issued continuously to a workload with fixed administrative rights does not by itself turn that privilege into JIT.
- A password managed and rotated regularly by a vault may protect the credential better, yet the account's administrative rights may still exist continuously.
- A grant with a distant expiration date can still be considered standing under policy if the privilege remains persistently available, unbound to a task and a short access window.
- A role eligible for activation but not yet activated differs from an effective grant.

JIT must also be substantiated by actual state. Grants labeled "temporary" that auto-renew indefinitely, fail to revoke, or leave behind fixed administrative paths require investigation. Do not automatically exclude every grant with an `expires_at` field from the metric.

For a JIT grant currently within a valid window, tied to an explicit task, and subject to enforced expiration, this lesson records it as an **active temporary privileged grant**, not a standing entitlement. A separate metric must track active JIT grants and overdue grants to avoid creating blind spots.

## 3. Locking down the measurement contract before counting

An operationally usable definition requires at least the following components.

| Component | Question to settle | Example in this lesson |
|---|---|---|
| Scope | Which systems, environments, and tenants are measured? | Payments business unit production |
| Timestamp | What point in time does the snapshot represent? | 09:00 UTC, simulated measurement day |
| Principal | Are humans, workloads, or both counted? | Humans, service accounts, and break-glass |
| Privilege | Which actions are powerful enough to count? | System administration, production deployment, reading admin secrets |
| Standing condition | What criteria separate standing from JIT? | Persistently maintained privilege per approved classification policy |
| Unit | Count identities, grants, or entitlements? | Effective entitlements after deduplication |
| Scope normalization | How are wildcards, organizations, and single resources normalized? | Use managed scope keys, preserving breadth metadata |
| Inheritance paths | Are nested groups, roles, and policies resolved? | Yes, within the capabilities of each source |
| Data quality | How are missing or undetermined data represented? | Separate `UNKNOWN`; do not convert to 0 |
| Version | Can the definition change between periods? | `standing-count-v1` |

The values in the table are illustrative choices, not mandatory thresholds for every system.

### 3.1. Identities must have stable keys

Do not use display names as primary keys. Two accounts with the same name in different tenants can be two distinct principals. Conversely, one account appearing under multiple aliases in the same system should not automatically become multiple identities.

The principal key should include the source namespace, tenant or domain, and an immutable identifier provided by the source. If mapping multiple accounts to one human user, report the person count separately; keep the privileged account count because each account is a surface that must be managed.

For workloads, distinguish the logical identity from runtime replicas. If a workload spawns thousands of pods that all use the same privileged identity, do not let the pod count artificially inflate the standing entitlement count. Conversely, genuinely independent runtime identities must be handled according to the agreed contract.

### 3.2. The privilege catalog must reflect impact

A capability might be `system.administer`, `production.deploy`, or `admin-secret.read`. Capability names are internal examples; what matters is clearly defining what the capability allows.

Permissions to edit policies, add members to administrative groups, or retrieve administrative credentials can create privilege escalation paths even if the role name does not contain "admin." The measurement catalog should include confirmed escalation paths within the analysis scope. If tooling cannot yet evaluate them, state the limitation explicitly instead of claiming to have measured all effective privileges.

Do not split one capability into multiple finer-grained capabilities just to increase granularity and then compare directly against the old time series. Changing the catalog can make the metric rise even when no new grants were issued.

## 4. Set-theoretic definition

At time `t`, let:

```text
E(t) = set of effective privileged entitlements in the measurement scope

Each entitlement is normalized to:
(principal_key, resource_scope_key, capability_key)
```

An entitlement may be derived from multiple grant paths: direct assignment, group, nested group, or role. Under this lesson's counting unit, multiple paths granting the same tuple do not increase the entitlement count.

Let `S(t)` be the subset of entitlements in `E(t)` confirmed as standing under policy:

```text
Standing entitlement count(t) = |S(t)|

Standing privileged identity count(t)
    = number of distinct principal_key values appearing in S(t)
```

These two numbers should be displayed side by side. They answer two questions:

- How many standing privilege relationships exist?
- How many identities hold at least one such relationship?

If one person has administrative rights over three different scopes, standing identity count may be 1 while standing entitlement count is 3. If two different paths both grant one capability on the same scope to that person, the entitlement count remains 1, while the grant-path count may be 2.

### 4.1. "Effective" does not mean merely "has an allow record"

To place a relationship into `E(t)`, examine the factors the platform actually enforces: principal status, membership, policy conditions, resource scope, validity window, and applicable deny or permission-boundary mechanisms.

Do not assume every system shares the same policy precedence order. A collector that merely lists role assignments is insufficient to claim full calculation of effective privileges.

When effectiveness cannot be determined, use the `UNKNOWN` state. Do not assume a record is safe due to lack of usage logs, nor assume every configuration record represents a usable privilege.

### 4.2. Wildcards are not equivalent to single resources

Under the example contract, an entitlement scoped to an entire tenant may count as 1. An entitlement restricted to a single host may also count as 1. Their impact differs dramatically.

Therefore, in addition to the count, report at minimum:

- Number of entitlements with broad or wildcard scopes.
- Distribution by risk level and environment.
- Number of entitlements on critical assets.
- Number of identities with an undetermined owner.

If a metric expanded per individual resource is needed, give it a separate name and fix the resource set used for expansion. When resources grow, the expanded count can rise even if policies remain unchanged. Do not mix that counting method with counting by scope key.

## 5. Data sources and the path from grant to metric

A minimal pipeline can be visualized as follows:

```text
Identity sources + membership + policies + resource state
                         |
                         v
       Determine effectiveness and privilege inheritance paths
                         |
                         v
    Normalize principal / scope / capability, retain provenance
                         |
                         v
           Classify standing / JIT / eligible / unknown
                         |
                         v
              Deduplicate entitlements at snapshot
                         |
                         v
         Count + group + data quality checks
```

This is a logical processing flow. Depending on the system, some steps may already be performed by the source platform; it is important to know which parts are observed data and which are inferred results.

### 5.1. Data to collect

Sources typically include directories or IdPs, operating systems, cloud IAM, databases, container platforms, deployment tools, and vault/PAM. Not every organization is required to use all of these sources; include in scope only those sources that have been declared and inventoried.

Each entitlement should be traceable to evidence:

```text
snapshot_id
observed_at
source_collected_at
source_system
principal_key
principal_type
resource_scope_key
capability_key
effective_state
access_mode
owner_key
evidence_reference
classification_version
```

Additional metadata such as membership paths, policy IDs, expiration dates, asset criticality, and revocation status help explain the numbers. Measurement records do not need to contain passwords, tokens, private keys, or secret contents.

### 5.2. Retain both entitlements and grant paths

Deduplicating in the metric table does not mean deleting provenance.

For example, Alice holds administrative rights from both a direct grant and the `ProdAdmins` group. The metric counts only one entitlement, but remediation must address both paths. Removing the direct grant and seeing the entitlement remain is the correct outcome, not a counter bug.

Grant-path data can reside in another table with a foreign key linking to the entitlement. This allows answering both "how many privileges exist?" and "where must changes be made for the privilege to actually disappear?"

### 5.3. Snapshots must be sufficiently consistent

If membership is collected at 09:00 but role definitions come from three days earlier, privilege inference can be wrong. Record collection timestamps per source, define acceptable lag, and flag overdue sources.

If a connector is missing, do not drop that source's privileges from the total and announce the drop as an achievement. You may retain the most recent observation to support investigation, but label it stale and do not describe it as the confirmed current state.

## 6. Counting example with inherited privileges and JIT

Suppose snapshot `T0` of Payments production contains the following records. Identity and scope names are simulated data.

| Record | Principal | Capability and scope | Grant path or status | Count as standing? |
|---|---|---|---|---|
| 1 | Alice | `system.administer / vm-prod` | Direct grant, effective | Yes |
| 2 | Alice | `system.administer / vm-prod` | Admin group, effective | Duplicate of row 1 entitlement |
| 3 | Bob | `database.administer / db-payments` | Fixed DBA role | Yes |
| 4 | Bob | `admin-secret.read / vault-payments` | Fixed admin secret read policy | Yes |
| 5 | CI workload | `production.deploy / payments-api` | Fixed deployment role | Yes |
| 6 | Break-glass | `platform.administer / prod-platform` | Emergency account holding standing privilege | Yes |
| 7 | Carol | `system.administer / vm-prod` | Valid JIT for a task, within grant window | No, tracked in JIT metrics |
| 8 | Dave | `database.administer / db-payments` | Eligible only, not activated | Not an effective grant |
| 9 | Eric | `system.administer / vm-prod` | Revocation requested but privilege still effective | Yes |
| 10 | Frank | `database.administer / db-payments` | Expired grant, confirmed no longer effective | No |

Results:

```text
Standing entitlement count(T0) = 6
Standing privileged identity count(T0) = 5

Counted identities: Alice, Bob, CI workload, Break-glass, Eric.
Bob holds 2 entitlements; Alice has 2 grant paths for 1 entitlement.
```

Counting only rows with fixed grants would overcount Alice. Counting only users would lose the distinction between Bob and identities holding a single entitlement. Excluding Eric because a ticket was closed would undercount if the privilege remains usable.

At `T1`, the operations team completes two changes:

1. Revokes both of Alice's standing paths and confirms effectiveness is lost; Alice moves to JIT.
2. Revokes Bob's administrative secret read privilege and confirms loss of access; Bob's DBA role remains.

With unchanged scope and methodology:

```text
Standing entitlement count(T1) = 4
Standing privileged identity count(T1) = 4

Absolute entitlement reduction = 6 - 4 = 2
Relative entitlement reduction = (6 - 4) / 6 × 100% ≈ 33.3%
```

Eric remains counted until effectiveness evidence shows the privilege is gone within the verification scope. If Eric still holds tokens or sessions retaining privileges, the revocation process must examine those; simply deleting a role assignment is insufficient on many platforms.

Do not interpret a 33.3% reduction as "risk decreased by 33.3%." Risk also depends on privilege type, scope breadth, reachability, and asset value.

## 7. Illustrative queries on a normalized snapshot

The SQL examples below only illustrate aggregating a single snapshot. They do not replace the source system's inheritance or policy resolver and do not assume a specific PAM product.

Suppose table `effective_privilege_snapshot` has a unique constraint:

```text
(snapshot_id, principal_key, resource_scope_key, capability_key)
```

Each row is already one normalized privileged entitlement, not one grant path. If deduplication has not been performed on input, that step must happen before using `COUNT(*)`.

Classification columns:

```text
effective_state = EFFECTIVE | INEFFECTIVE | UNKNOWN
access_mode     = STANDING | JIT | ELIGIBLE | NONE | UNKNOWN
principal_type  = HUMAN | WORKLOAD | BREAK_GLASS | OTHER
```

Status names are design examples. The selected snapshot must be accompanied by its scope manifest and measurement contract version.

### 7.1. Total entitlements and identities

```sql
SELECT
    COUNT(*) AS standing_entitlement_count,
    COUNT(DISTINCT principal_key) AS standing_identity_count
FROM effective_privilege_snapshot
WHERE snapshot_id = :snapshot_id
  AND effective_state = 'EFFECTIVE'
  AND access_mode = 'STANDING';
```

The query does not exclude a privilege simply because it is on an "approved exception" list or has an open revocation ticket. Exceptions are governance context; they do not make the privilege relationship disappear.

### 7.2. Breakdown by identity type

```sql
SELECT
    principal_type,
    COUNT(*) AS standing_entitlement_count,
    COUNT(DISTINCT principal_key) AS standing_identity_count
FROM effective_privilege_snapshot
WHERE snapshot_id = :snapshot_id
  AND effective_state = 'EFFECTIVE'
  AND access_mode = 'STANDING'
GROUP BY principal_type
ORDER BY standing_entitlement_count DESC;
```

Identity types must be normalized consistently. If an emergency account was previously tagged `HUMAN` and later reclassified to `BREAK_GLASS`, that change shifts numbers between groups without necessarily changing the total.

### 7.3. Tracking insufficient data

```sql
SELECT COUNT(*) AS unresolved_entitlement_count
FROM effective_privilege_snapshot
WHERE snapshot_id = :snapshot_id
  AND (
      effective_state = 'UNKNOWN'
      OR (
          effective_state = 'EFFECTIVE'
          AND access_mode = 'UNKNOWN'
      )
  );
```

This only counts records that were discovered but not sufficiently classified. It does not measure undiscovered privileges caused by connector data loss or missing systems in inventory. Therefore, a separate source coverage metric is required.

Example display:

```text
Confirmed standing entitlements: 124
Entitlements with undetermined effectiveness/mode: 17
Sources updated on time: 8/9
Period-over-period comparison status: NOT QUALIFIED
```

Do not mechanically add 17 to 124 and call it the exact standing total; nor silently treat 17 as 0.

### 7.4. Comparing two periods via change lists

Beyond total deltas, reconcile by entitlement key tuple to produce two lists:

```text
Added standing entitlements
    = S(T1) minus S(T0)

Removed standing entitlements
    = S(T0) minus S(T1)
```

Additions and removals can offset each other. An unchanged total does not mean the privilege state remained unchanged.

Each entitlement leaving the standing set should have a reason: revocation, confirmed migration to JIT, approved scope change, classification update, or data fix. Only reasons that genuinely reduce persistent privilege should be credited as remediation outcomes.

## 8. Reading trends without being misled by numbers

### 8.1. Compare across the same scope

Suppose last month measured 100 systems, while this month only has data for 70 systems. Standing entitlements dropping from 500 to 350 does not prove 150 entitlements were eliminated.

The report should show:

- Total within the current scope.
- Changes on the common set of systems present in both periods.
- Increase/decrease caused by adding or removing systems.
- Changes caused by capability catalog or analyzer algorithm updates.
- Changes caused by actual revocation or JIT migration.

If a major definition change occurs, create a new baseline or recompute history under the same definition when sufficient data exists. Do not splice two series with different methodologies without annotation.

### 8.2. Reduction rate requires a valid baseline

The baseline reduction formula is:

```text
Reduction rate
    = (baseline_count - current_count) / baseline_count × 100%
```

Use only when the baseline is greater than 0 and the two numbers are comparable. If the baseline is 0, the rate is undefined; report the absolute increase/decrease rather than dividing by 0 or displaying 100%.

If the current count exceeds the baseline, a negative result indicates an increase under this formula. Do not clamp it to 0 to make charts look nicer.

### 8.3. "Standing ratio" must state its denominator

One can define:

```text
Standing identity ratio
    = number of identities with at least one standing privilege
      / number of identities with at least one effective privilege
      × 100%
```

An identity holding both standing and JIT privileges appears once in the numerator and once in the denominator under this definition.

An identity-based ratio is not equivalent to an entitlement-based ratio. A ratio whose denominator includes JIT privileges also fluctuates as active JIT sessions change. Therefore, absolute counts, ratios, and scope must appear together.

### 8.4. A count of zero does not prove zero attack paths

A result of 0 only states that no confirmed standing entitlements exist within the measured scope and definition.

It can coexist with uninventoried assets, unanalyzable permissions, indirect privilege escalation paths, or eligible roles with overly weak activation conditions. Those issues require additional metrics and checks, and should not be hidden behind a green dashboard tile.

## 9. Privilege groups requiring careful handling

### 9.1. Emergency accounts

Break-glass accounts holding ready-to-use administrative rights still create standing privilege. Sealing credentials, monitoring, and opening only in emergencies are compensating controls.

Report this group separately with owner, justification, usage conditions, and review cycle. If it falls within the measurement scope, keep it in the total; do not exclude it just to claim a "zero standing" target.

### 9.2. Service accounts and workloads

A service may require some continuous privileges to perform its function. The goal is removing excess permissions and narrowing required privileges, not revoking everything and breaking the system.

Distinguish continuous business-function permissions from overly broad administrative rights. For example, a workload needing to update a specific resource does not inherently need tenant-wide administration. Also track scope, credential exposure, owner, and change control mechanisms for the workload.

### 9.3. Eligible roles and self-activation capability

Eligible-only roles, not currently effective, do not belong to standing entitlements in the example. However, if a principal can self-activate continuously, lacks task binding, or has a control bypass path, that risk must still be tracked.

Separate metrics can be used, such as the number of eligible roles lacking proper activation conditions or unusual consecutive extensions. Do not arbitrarily alter the standing definition per case without updating the measurement contract.

### 9.4. Grants undergoing revocation

A workflow may pass through these states:

```text
Discovered -> Revocation approved -> Command sent -> Source accepted
           -> Loss of effectiveness confirmed -> Closed
```

The metric must reflect privilege state, not merely workflow state. For systems with propagation lag, caching, or independent sessions, record when loss of effectiveness was confirmed and what remains unverified.

If after sending the command there is insufficient data to evaluate, move that portion to undetermined per the contract while keeping it in the investigation queue. Do not record a confirmed reduction solely from lack of visibility.

## 10. Turning results into a privilege-reduction plan

A useful remediation list typically includes principal, entitlement, grant source, owner, risk, planned action, and completion evidence.

A practical sequence may be:

1. Confirm the entitlement and remaining effective grant paths.
2. Contact the owner through existing processes to validate business need.
3. Choose the treatment: revoke, narrow scope, replace role, or migrate to JIT/JEA.
4. Execute within the system's appropriate change management process.
5. Verify the old privilege is gone and required access paths still work.
6. Capture a new snapshot, recording why the entitlement left the standing set.

**JEA — Just Enough Administration** can reduce the capability set or scope while leaving certain necessary persistent rights. JIT and JEA act differently: JIT limits time; JEA limits allowable actions. Both mechanisms can be combined.

Prioritize remediation based on impact, not count alone. Removing one production-wide administrative right typically carries different value than removing several narrow permissions on a test system.

Do not auto-revoke straight from a dashboard without a process to assess operational need and impact. Metrics guide and track progress; actions on live systems require context and the organization's deployment mechanisms.

## 11. Dashboards and evidence sufficient to explain the numbers

A lean yet useful operational dashboard can include:

| Component | Content to display |
|---|---|
| Primary count | Standing entitlement count |
| Companion count | Number of identities with standing privilege |
| Breakdown | Human, workload, break-glass; owner; environment |
| Impact level | Broad scopes, critical assets, high-risk capabilities |
| Changes | Added/removed versus prior period and reasons |
| Quality | Sufficient source data, freshness, `UNKNOWN`, collection errors |
| Exceptions | Number of privileges approved for retention and review cycle |
| Contract | Scope, snapshot timestamp, definition version |

For a metric to be verifiable, store the snapshot manifest, collection timestamps, classification version, query or pipeline version, and entitlement evidence references. Retain sufficient data to explain period-over-period variances.

Permission and membership information can be sensitive. Grant only necessary read access to the metric data store; summary reports should not expose credentials or privileged session contents.

If the source supports revocation evidence, store the corresponding reference. A "done" ticket helps process tracking, but does not by itself replace privilege-state evidence.

## 12. Common measurement errors

| Error | Consequence | Remediation |
|---|---|---|
| Counting role assignments as effective entitlements | Inaccurate due to inheritance, duplicate paths, or restrictive policies | Analyze effectiveness, normalize, and retain provenance |
| Counting one administrative group as one identity | Hides the actual number of members receiving privileges | Expand membership within analysis scope |
| Excluding accounts inactive for a long time | Misses privileges that remain ready for use | Use privilege state, not activity, as the sole criterion |
| Treating credential rotation as eliminating standing privilege | Reports success even though privileges did not change | Separate credential metrics from privilege metrics |
| Silently dropping break-glass or exceptions from totals | Leaves the metric incomplete relative to scope | Keep within declared totals and segment separately |
| Dropping privileges as soon as a revoke request is filed | Records reduction before privilege loses effectiveness | Verify state after revocation |
| Changing capability catalog while keeping old baseline | Creates false trends | Version definitions and explain changes |
| Treating a lost connector as count = 0 | Turns collection failures into achievements | Flag missing data status, block invalid comparisons |
| Mixing tenant-wide scopes with single-host scopes without grouping | Count fails to represent impact | Report scope breadth and criticality |
| Looking only at total delta | Misses offsetting additions and removals | Inspect added/removed lists |

## 13. Practice exercise with simulated data

You manage PAM for a production environment with the following data:

- Lan has administrative rights on scope `linux-prod` via two different groups.
- Lan also has administrative rights on scope `database-prod`.
- A workload has continuous deployment rights on scope `api-prod`.
- A break-glass account holds administrative rights on scope `platform-prod`.
- Minh has a valid JIT grant for `linux-prod` during a maintenance window.
- Huy only has an unactivated eligible role for `database-prod`.
- Another IAM source failed to deliver data on time.

Under this lesson's counting unit, on the **confirmed data**, the results are:

```text
Standing entitlement count = 4
Standing privileged identity count = 3

Lan: 2 entitlements.
Workload: 1 entitlement.
Break-glass: 1 entitlement.
```

Lan's two groups both grant the same capability on the same `linux-prod` scope, so they create only one entitlement for that scope. Minh's JIT grant and Huy's eligible role are tracked separately.

However, do not announce "all of production has only 4 standing entitlements left" because one source is missing data. State 4 as the confirmed count within currently available sources, along with incomplete coverage status.

If one of Lan's two memberships is removed:

```text
Standing entitlement count remains 4.
Standing privileged identity count remains 3.
Lan's grant-path count decreases, but the linux-prod entitlement still exists.
```

If the remaining path to `linux-prod` is subsequently revoked and loss of privilege is confirmed:

```text
Standing entitlement count drops from 4 to 3.
Standing privileged identity count remains 3.
```

Lan still holds standing privilege on `database-prod`. This exercise demonstrates why reducing the entitlement count does not necessarily reduce the privileged identity count.

To complete the exercise, build a table with columns: principal, scope, capability, grant paths, effectiveness, access mode, owner, and evidence. Then try changing one grant from standing to JIT, one source from complete to missing, and one scope from single resource to tenant-wide. For each change, explain which counts change, which stay the same, and the interpretation limits.

## 14. Key takeaways

Standing privilege count is meaningful only when specifying **what is counted, in what scope, at what point in time, and based on how complete the underlying data is**.

Under this lesson's contract, entitlements are counted by effective identity–scope–capability tuples; duplicate grant paths do not create additional entitlements. The count of identities with standing privilege is a companion metric, not another name for the same quantity.

Reducing persistent privileges must be verified by post-change state. Vault onboarding, rotation, revocation tickets, and credential lifetimes are related facts, but do not by themselves prove persistent privilege has been removed.

When using metrics to govern PAM, read counts alongside scope breadth, critical assets, identity types, exceptions, and data quality. The goal is reducing unnecessary standing privileges while maintaining controlled, evidence-backed operational capability.
