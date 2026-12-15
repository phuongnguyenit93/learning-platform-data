# Measuring Standing Privilege Reduction

In Privileged Access Management (PAM), **standing privilege** is special access that already exists continuously so a subject can exercise it without needing to be re-granted access for each work period. Examples include permanently assigned administrative roles for users, special privileges of service accounts, and direct access paths to shared administrative accounts.

The **JIT and JEA** chapter targets two shifts: activating privileges only for the required time using Just-in-Time (JIT), and narrowing permitted capabilities using Just-Enough Administration/Access (JEA). Measuring standing privilege reduction must prove which privileges were removed, which were merely narrowed, and whether temporary privileges actually lose effect on target systems.

This lesson presents measurement methodology applicable to human administrators, service accounts, and sensitive infrastructure. Measurement outputs must trace back to permission inventories, execution data, PAM configurations, and evidence supporting auditing or incident response.

## 1. Which questions must be answered?

A meaningful report must answer:

1. How many identities still hold at least one standing special privilege?
2. Which operations on which resources can those identities still perform?
3. How long do special privileges exist, including temporarily activated privileges?
4. Which access paths bypass PAM, remain uninventoried, or lack proof of revocation?
5. Is the reduction sustainable in actual operations while still getting work done?

The number of accounts onboarded into a vault, password rotation counts, or sessions routed through PAM do not directly answer those questions. Those activities are valuable for credential management and monitoring, yet do not by themselves prove standing privileges decreased.

## 2. Align on definitions before calculating

### 2.1. Distinguish privilege states

| State | Meaning in measurement | How to track |
| --- | --- | --- |
| Standing privilege | Executable permission existing continuously, independent of a bounded activation for a specific task | Counted in standing privilege |
| Eligible privilege | Subject is eligible to request or activate a permission, though executable permission is not active | Track eligible scope and activation conditions separately |
| Active JIT privilege | Executable permission enabled during a granted window | Counted in total privilege exposure time |
| Revoked effective privilege | Enforcement points within measurement scope no longer accept that permission | End exposure interval when evidence exists |
| Unknown state | Data missing to confirm existence or revocation | Report indeterminate, do not default to zero |

Eligible permissions are not added to standing privilege solely because an eligibility record exists. However, the ability to self-activate strong privileges without proper controls remains a distinct risk. Reports should clearly note whether activation requires independent approval, step-up authentication, context constraints, or merely self-request.

A short-lived token also does not automatically equal JIT. If a service account continuously fetches fresh tokens and always holds the same special privilege, effective capability may remain standing across the entire measurement window.

### 2.2. Separate identity, account, and credential

One person may own multiple accounts; one service account may have multiple credentials; one credential may grant access to many resources. Therefore, state the unit being counted explicitly.

- **Identity:** stably identified human or workload.
- **Account/principal:** object used by a platform to assign permissions.
- **Credential:** authentication means, such as password, key, or token.
- **Effective privilege:** capability actually usable after accounting for roles, groups, inheritance, conditions, and platform enforcement mechanisms.

If multiple people use a shared admin account, do not treat having only one account as proof that only one person holds access. Report both the number of privileged principals and the number of subjects able to use those principals, within limits supported by mapping evidence.

Rotating a password changes only the credential. Moving a credential into a vault changes only how credentials are managed or dispensed. Confirming privilege reduction requires examining which access capabilities remain after the change.

### 2.3. Choose system boundaries

Measurement scope must specify:

```text
Subject types: humans, service accounts, workloads, emergency accounts
Resources: inventoried systems, environments, and asset sets
Privileged capabilities: operations categorized by semantics
Access paths: direct, via groups, via roles, via PAM, via delegation
Time window: start and end timestamps, with standard timezone
Evidence sources: IAM, target systems, PAM, asset catalog, and audit store
```

If measuring only one group of production servers, do not present results as organization-wide reduction. If service accounts are not yet measured, state explicitly that portion lacks coverage.

## 3. Build a comparable unit of privilege

Counting role names is usually insufficient. Two roles can share a name across different resources; two different names can grant identical capabilities; one role can split into many smaller roles without changing total permissions.

A useful unit of analysis is the normalized tuple:

```text
(identity, resource, privileged_capability)
```

Attach conditions and validity intervals when they affect executable permissions. Example:

```text
(user:ops-17, cluster:prod-a, service.reload)
(workload:backup-02, database:orders, backup.restore)
```

Normalization must be grounded in actual capability. Do not equate "read health metrics" with "read all data" simply because both contain the word `read`. Similarly, a permission able to load code, edit policies, or mint credentials for a stronger account must be analyzed for privilege expansion capability.

### Effective privileges and grant paths

The same tuple may be granted directly and via a group. When counting effective privileges or exposure duration, count once for the same capability at the same time. Still retain all grant paths in evidence to prove every standing path was eliminated.

Example:

```text
Before change:
  ops-17 -> direct assignment -> admin prod-a
  ops-17 -> group platform-admin -> admin prod-a

After deleting direct assignment:
  ops-17 -> group platform-admin -> admin prod-a
```

Assignment record count dropped by one, yet `ops-17`'s effective admin privilege has not decreased. If one standing path remains, converting another path to JIT has not eliminated standing privilege for that capability either.

## 4. Establish baseline and denominators

A **baseline** is a pre-change reference state with defined timestamp, scope, and data sources. It is more than a single number captured from an admin UI.

A baseline should store:

- List of subjects, resources, and special privileges in scope.
- Group, role, inheritance, and delegation relationships needed to compute effective permissions.
- Direct access paths and currently usable credentials.
- Validity intervals of privileges during the measurement window.
- Data coverage status, indeterminate portions, and exceptions.
- Version of normalization rules and metric formulas.

### 4.1. Use two denominator perspectives

| Perspective | Purpose | What to watch out for |
|---|---|---|
| Fixed baseline cohort | Measure impact on the exact initial set of objects | Subjects or resources removed from scope need reasons and evidence |
| Full operating scope | Detect new privileges, new assets, and growth outside the project | Changing denominator means percentages cannot be compared without absolute numbers |

For instance, migrating 50 legacy accounts to JIT while creating 50 new standing admin accounts can look good on the old cohort with zero improvement system-wide. Both perspectives catch this situation.

### 4.2. Time windows must be comparable

When measuring exposure duration, compare two windows of equal length or normalize by duration. Pick periods with similar operational profiles and note factors like major deployments, incidents, or holidays.

For windows of unequal length, average exposure can be used:

```text
Average effective privilege level = total privilege-minutes / window minutes
```

Do not use fewer activations during a quiet week to conclude policy narrowed privileges. Activation counts and workload volume are supplementary context.

## 5. Core metric suite

### 5.1. Identities retaining standing privileges

Let `N0` be the number of identities holding at least one standing special privilege at baseline, and `N1` be the corresponding count post-change over the agreed comparison scope.

```text
Absolute reduction = N0 - N1
Reduction rate = (N0 - N1) / N0 × 100%
```

If `N0 = 0`, reduction rate is undefined; report `N/A` alongside absolute counts. If privileges grew, reduction rate can be negative and must preserve the negative sign.

This metric is easy to explain, yet hides privilege breadth. An account reduced from cluster-wide admin to reloading only one service still holds one standing special privilege; the count of privileged identities stays unchanged even though JEA drastically narrowed scope.

Separate at least humans, workloads/service accounts, shared accounts, and emergency accounts. For a fixed cohort, also measure **complete elimination** rate of standing privileges: baseline identities confirmed to have zero remaining standing paths, divided by total baseline identities holding privileges.

### 5.2. Standing effective special privileges

Let `G0` and `G1` be the counts of normalized tuples still standing before and after changes.

```text
Standing privilege scope reduction rate = (G0 - G1) / G0 × 100%
```

This metric reflects both migrating permissions to JIT and narrowing permissions via JEA. However, tuple counts cannot express risk value alone: permission to read sensitive data and permission to create admins do not necessarily carry equal impact.

Tuple definitions must stay consistent across measurements. Changing how one capability splits into sub-capabilities alters counts even when actual privileges did not change.

### 5.3. Privilege exposure duration

To measure duration, for each normalized tuple `g`, find the set of intervals during which privilege is genuinely effective within window `W`.

```text
E(g) = length of union of effective intervals of g, clipped to W
E_total = sum of E(g) across tuples
E_standing = total duration belonging to standing paths
```

The unit can be **privilege-minutes**, where one privilege is one normalized tuple. `E_total` must merge intervals across all grant paths for the same tuple before summing, avoiding double counting.

If a standing path already grants access all week, an overlapping JIT activation for the same tuple adds no extra exposure time for that tuple. When isolating temporary-only exposure, take JIT intervals outside intervals already covered by standing privileges.

```text
Exposure reduction rate = (E_total_baseline - E_total_after)
                        / E_total_baseline × 100%
```

Measuring total exposure catches situations where standing privileges dropped in configuration while temporary sessions or tokens remain active nearly continuously.

### 5.4. Weighted exposure

When risk prioritization is needed, assign fixed weights `w(g)` by capability impact and resource sensitivity:

```text
E_weighted = sum [w(g) × E(g)]
```

This is a prioritization index under the chosen model, not incident probability or loss value. Publish the weight scale, selection basis, version, and handling of new permissions. If weights change between periods, recalculate baseline or clearly present the methodological impact.

### 5.5. Coverage and revocation quality metrics

| Metric | Interpretation |
|---|---|
| Inventory coverage | Assets with sufficiently fresh permission data / known in-scope assets |
| Access path coverage | Assessed privileged access paths vs. inventory list; with indeterminate portion |
| Closed-loop activation rate | Activations with evidence of effective start and end / activations requiring verification |
| Revocation latency | Time from required revocation milestone to when privilege is actually no longer accepted |
| Residual privilege | Permissions still usable past expiration or revocation |
| Newly created privilege | Standing privileges added during the period, tracked separately from removed ones |

The inventory denominator reflects only what the organization already knows. High coverage over an incomplete asset catalog can still miss risk zones. Cross-check asset discovery sources and explicitly document this limit.

For revocation latency, report median, high percentiles, and maximum, separating unconfirmed cases. Never drop failed revocations from the sample and conclude revocation speed is good.

## 6. End-to-end calculation example

Numbers below are hypothetical for learning purposes. Scope stays fixed across two seven-day windows, each having:

```text
T = 7 × 24 × 60 = 10,080 minutes
```

### 6.1. Baseline

There are 20 human identities and 10 service identities. Each identity continuously holds a privilege set of **10 normalized special capabilities over the same defined resource scope**.

No duplicate privileges exist across grant paths, no data gaps exist, and all privileges are effective throughout the window.

```text
Identities with standing privileges: 20 + 10 = 30
Normalized standing privileges: 30 × 10 = 300
Baseline exposure: 300 × 10,080 = 3,024,000 privilege-minutes
```

### 6.2. After JIT and JEA deployment

- Among the 20 humans, 3 retain the set of 10 standing privileges under documented exceptions.
- The remaining 17 are eligible only; each activates the 10-privilege set twice during the week, each effective for 30 actual minutes, non-overlapping per person.
- All 10 service identities still hold standing special privileges.
- Within the service group, 4 identities keep 10 privileges; 6 identities are narrowed by JEA from 10 down to 2 special privileges each.
- No other standing access paths exist, and JIT expiration was verified at enforcement points.

### 6.3. Identities with standing privilege

```text
Post-change: 3 humans + 10 services = 13 identities
Absolute reduction: 30 - 13 = 17 identities
Reduction rate: 17 / 30 × 100% ≈ 56.67%
```

For humans alone, reduction is `(20 - 3) / 20 = 85%`. For services alone, identities with standing privilege dropped `0%`, as all 10 retain at least one standing special privilege.

One cannot use the 85% human-group figure to represent all 30 identities.

### 6.4. Normalized standing privileges

```text
Standing humans: 3 × 10 = 30 privileges
Services keeping old set: 4 × 10 = 40 privileges
Narrowed services: 6 × 2 = 12 privileges
Post-change total: 30 + 40 + 12 = 82 privileges

Reduction rate: (300 - 82) / 300 × 100% ≈ 72.67%
```

JEA on the six service identities contributed to privilege scope reduction despite not reducing the count of identities holding standing privilege. Within the service group alone, privileges dropped from 100 to 52, or 48%.

### 6.5. Total exposure duration

```text
Exposure from standing privileges:
  82 × 10,080 = 826,560 privilege-minutes

JIT activation time by identity:
  17 × 2 × 30 = 1,020 identity-minutes

Exposure from JIT:
  1,020 × 10 = 10,200 privilege-minutes

Post-change total:
  826,560 + 10,200 = 836,760 privilege-minutes

Total exposure reduction rate:
  (3,024,000 - 836,760) / 3,024,000 × 100% ≈ 72.33%
```

In this example, JIT privileges do not overlap standing privileges on the same tuple, so they can be added directly. With real data, merge intervals before summing.

### 6.6. Interpreting the report

| Metric | Baseline | Post-change | Reduction |
| --- | --- | --- | --- |
| Identities with standing privilege | 30 | 13 | 56.67% |
| Normalized standing privileges | 300 | 82 | 72.67% |
| Total 7-day exposure | 3,024,000 privilege-minutes | 836,760 privilege-minutes | 72.33% |
| Service identities with standing privilege | 10 | 10 | 0% |

The accurate conclusion is that the program substantially reduced privilege scope and lifetime within the measured group, yet 13 identities still hold standing privileges. Six service accounts had permissions narrowed; they have not been converted to temporary access. Seventeen users still retain ability to activate eligible rights, requiring continued monitoring of activation conditions and revocation.

A 72.33% exposure drop does not mean incident risk dropped by exactly 72.33%. Exploitability also depends on identity, device, credentials, activation controls, and each privilege's impact.

## 7. From source data to measurement evidence

### 7.1. Sources to correlate

| Source | Key information | Limits to reconcile |
| --- | --- | --- |
| IAM or identity directory | Principals, groups, roles, eligibility, and assignment history | May not reflect local permissions or target-system application timing |
| Target systems | Local permissions, resource policies, sessions, and access outcomes | Requires accurate mapping of principals and assets |
| PAM/JIT | Requests, approvals, activations, sessions, revocation requests | Closure notification does not by itself prove actual access vanished |
| Vault or credential source | Credential issuance, rotation, revocation | One expired credential does not prove other credentials lost rights |
| Asset catalog | Owners, environments, sensitivity, and asset status | Must verify completeness and freshness |
| Audit store | Timestamped events, correlation IDs, and processing trails | Must detect gaps and protect against unauthorized edits/deletions |

For vaults, distinguish users permitted to request a controlled session from users able to retrieve an admin credential for arbitrary use. Those two access paths carry different controls and standing-privilege evaluations.

### 7.2. Validity interval record sample

The JSON example below illustrates a self-defined data model, not a mandatory format of any PAM product:

```json
{
  "subject_id": "user:ops-17",
  "principal_id": "principal:ops-17-admin",
  "resource_id": "cluster:prod-a",
  "capability_id": "service.reload",
  "grant_type": "jit_active",
  "grant_path_id": "path:activation-5021",
  "activation_id": "ACT-5021",
  "effective_from": "2026-11-03T02:00:00Z",
  "effective_until": "2026-11-03T02:30:00Z",
  "revocation_confirmed_at": "2026-11-03T02:30:00Z",
  "evidence_ref": "audit:access-check-7102",
  "measurement_rule_version": "pam-metrics-v1"
}
```

`effective_until` must reflect when validity ended per accepted evidence, rather than blindly copying requested duration. If revocation cannot be confirmed, store an indeterminate state or continuing observation interval rather than filling in an assumed end timestamp.

A single check proves only the inspected condition at that point and time. If a system has multiple enforcement points or session types, verification methodology must specify what was tested and what remains uncovered.

### 7.3. Time normalization and history

Use one consistent time standard, such as UTC, and half-open windows `[start, end)` to avoid double counting at period boundaries. Distinguish when an event occurred from when data was ingested.

Include a start-of-period state snapshot or enough history to reconstruct privileges existing prior to the window. Reading only "newly granted" events during the week misses standing privileges granted months earlier.

Taking only daily snapshots can miss short activations between captures. Reports must state data resolution and time-estimation bounds; do not present exact minute counts as though observed continuously.

## 8. Computing privilege intervals without double counting

The following pseudocode describes the calculation, not a directly runnable program:

```text
for each normalized_key = (subject, resource, capability, relevant_conditions):
    all_intervals = []
    standing_intervals = []

    for each effective_grant_path of normalized_key:
        interval = intersect(grant_path.effective_interval, measurement_window)
        if interval is valid and nonempty:
            all_intervals.add(interval)
            if grant_path.is_standing:
                standing_intervals.add(interval)

    merged_all = union_of_overlapping_or_adjacent(all_intervals)
    merged_standing = union_of_overlapping_or_adjacent(standing_intervals)

    exposure_total += duration(merged_all)
    exposure_standing += duration(merged_standing)
    exposure_temporary_only += duration(merged_all minus merged_standing)
```

Merge only privileges sharing the same semantics and equivalent validity conditions. A permission valid only in a restricted context should not be blindly merged with an unconditional permission, losing the constraint details.

Records with unknown end times must follow a separate rule. Report confirmed exposure alongside indeterminate exposure; or add a conservative scenario treating the privilege as valid until period end. Clearly label assumptions rather than mixing them into confirmed numbers without explanation.

Do not count every minute of a login session as special privilege if privileges were not activated; nor use session video length as the sole proxy for effective privilege duration at the target.

## 9. Verifying revocation and spotting disguised standing privilege

### 9.1. Expired on PAM yet still effective at target

Possible causes include:

- Active session still uses a token issued with old privileges.
- Group membership or policy changes have not reached all enforcement points.
- Another credential, backup key, or local account remains active.
- Activation created secondary permissions or credentials left uncleaned.
- Long-lived processes or connections retain privileged operation capability.

Therefore, store both policy expiration milestone and loss-of-access confirmation milestone. For a measured privilege interval, residual time is the portion past the required end milestone during which privilege stayed effective. Losing telemetry right after expiration is missing evidence, insufficient to conclude successful revocation.

### 9.2. Near-continuous activation

An identity moved to eligible that continuously re-activates access can still exhibit high exposure. Track:

```text
Identity privileged time ratio
  = union of privileged time in window / window length
```

When analyzing a specific privilege, use that privilege's effective intervals; when analyzing an identity, union intervals having at least one special privilege without double-summing concurrent privileges.

Also examine total time, longest single activation, extension counts, and gaps between activations. Alert thresholds depend on task and system sensitivity; no single percentage threshold fits every environment.

### 9.3. Indirect privilege expansion

An account reduced to "edit config" may still open a path to execute privileged code if the service loads configs that way. Someone lacking direct admin roles who can add themselves to an admin group also holds a major escalation path.

If these paths are not yet fully modeled, report capabilities to alter policy, grant access, and mint credentials separately. Never claim special privileges were removed simply because an admin role name vanished.

## 10. What should a dashboard show?

An operational and audit dashboard should display parallel information groups:

| Information group | Content |
| --- | --- |
| Scope | Asset set, identity groups, measurement period, and rule version |
| Outcomes | Standing identities, standing privileges, total privilege-minutes, and change vs. baseline |
| Remainder | Remaining standing privileges by system, owner, and reason |
| Eligible and activations | Eligible scope, activation conditions, actual duration and frequency |
| Revocation | Latency, residual privileges, and unconfirmed cases |
| Data quality | Freshness, coverage, late events, and gaps |
| Operations | Wait time to grant, failed requests, and impact on work |

Break down by human vs. service identities, production vs. other environments, resource sensitivity, business owner, and exception type. An aggregate figure can mask eliminating many low-impact rights while keeping the strongest ones intact.

Keep absolute numbers next to percentages on the same chart. Trend lines reveal whether standing privileges creep back after migration phases. For missing data, show an indeterminate status instead of a zero bar.

Never set privilege-reduction goals while ignoring job completion capability. Track activation wait times, blocked legitimate operation rates, and emergency access uses. These metrics reveal JIT/JEA designs missing necessary tasks before operators build workarounds.

## 11. Reporting pitfalls that yield misleading conclusions

| Reporting style | Problem | Fix |
| --- | --- | --- |
| "100% of accounts are in the vault so zero standing privilege remains" | Credentials are managed while privileges may stay standing | Measure executable permissions and every credential usage path |
| Counting only deleted role assignments | Misses rights via groups or other roles | Compute effective privileges and retain grant-path trails |
| Measuring only human users | Ignores service accounts and workloads | Separate populations and report unmeasured portions |
| Using current state to represent the whole month | Misses privileges existing between snapshots | Use history and effective intervals, or state estimation limits clearly |
| Treating request expiration as loss of access | Misses tokens, sessions, or failed revocations | Reconcile at enforcement points |
| Dropping exceptions and break-glass from denominators | Conceals remaining standing privilege | Keep in scope and label separately |
| Changing privilege taxonomy mid-period | Reductions may stem from methodology | Freeze rules or recalculate baseline |
| Excluding systems not sending telemetry | Missing data makes metrics look better | Report coverage, indeterminate portion, and impact on conclusions |
| Publishing only reduction percentages | Dropping from 2 to 1 and 2,000 to 1,000 look identical | Pair with absolute counts, scope, and sensitivity |
| Calling exposure drop percentage a risk drop percentage | The two quantities are not equivalent | Explain metric units and limitations |

## 12. Exceptions, break-glass, and service accounts

Some standing privileges may still need to exist due to technical limits or emergency needs. Inventory them with owner, reason, scope, compensating controls, review date, and remediation plan.

If a break-glass account holds standing admin rights, those rights must still appear in standing privilege reports. Analyze them separately given distinct purpose, but do not omit them from totals and claim the whole system has zero standing privilege.

For service accounts, distinguish three improvement types:

1. **Better credential management:** vaulting, rotation, reduced exposure; not necessarily reducing privileges.
2. **Narrowing standing privileges:** JEA reduces permitted resources or capabilities; may cut scope without cutting privileged identity counts.
3. **Eliminating or time-bounding privileges:** workload gets only task-required rights and loses effective access post-task; requires execution and revocation evidence.

Not every workload must follow the same interactive approval flow as humans. Provisioning can rely on workload identity and trusted pipeline context. What still must be measured is which privileges are usable, for how long, and under what conditions.

## 13. Measurement planning exercise

You are leading the transition of an operations team to JIT/JEA. Draft a measurement design before the migration.

### Step 1: Lock scope and privilege interpretation

List identity groups, resources, access paths, and special capabilities. Pick stable identifiers so renaming accounts or assets does not break history. Identify who confirms each service account and exception.

### Step 2: Build an evidence-backed baseline

Choose measurement window, initial state sources, and change history. Record standing, eligible, temporary, shared accounts, and indeterminate items separately. Reconcile at least critical grant paths across management sources and target systems.

### Step 3: Define metrics and denominators

Select standing identities, normalized privileges, and privilege-minutes as the three core views. Add coverage, revocation, and operational metrics. For each metric, specify formula, unit, data source, and missing-data handling.

### Step 4: Choose how access termination is confirmed

Describe evidence sufficient to close a validity interval, such as target-side revocation status and appropriate access checks in permitted environments. Document limits of each evidence type, especially for long-lived sessions and policy propagation delays.

### Step 5: Report before and after on the same basis

Present absolute numbers alongside rates, separating populations and exceptions. Prove effective privilege reduction rather than assignment-record reduction alone. Report newly created privileges, unmeasured portions, and operational impacts.

### Minimum deliverable package

- Definitions of scope, standing privilege, normalized tuple, and measurement window.
- Baseline, post-change metrics, and calculation rule version.
- Traceability from summary metrics to identities, privileges, resources, and source evidence.
- List of remaining standing privileges, exceptions, and indeterminate items.
- Tracking results for revocation, JIT activity, and work completion capability.

Privilege and identity data can also be sensitive. Restrict access to measurement records, publish only required detail levels, and protect evidence integrity. Summary metrics can be shared more broadly than lists of specific admin accounts and access paths.

## 14. Self-check questions

**1. Does onboarding 100 admin accounts into a vault mean 100 standing privileges were removed?**  
No. A vault may improve credential management while accounts retain standing privileges. Measure effective privileges and subjects able to exercise them.

**2. Why might the count of identities holding standing privilege stay unchanged even if JEA succeeds?**  
An identity may drop from many powerful privileges down to one narrow special privilege. It remains in the standing-privilege group, yet privilege scope and potentially impact decreased.

**3. When is a JIT activation considered ended in exposure measurement?**  
When appropriate evidence shows access is no longer accepted at enforcement points in measurement scope. Request expiration or a PAM session closure notice alone may not suffice.

**4. Can two identical grant paths be summed twice?**  
No when counting effective privileges or exposure time for the same tuple. Merge privileges and intervals, while retaining both paths in evidence to verify elimination.

**5. Can a 72% drop in privilege-minutes be used to conclude risk dropped 72%?**  
No. Privilege-minutes measure privilege existence under a normalized model. Risk also depends on exploitability, privilege power, resource sensitivity, and other controls.

Measuring standing privilege reduction must link permission inventories to enforceability and validity duration. Metrics have value when they clearly show what decreased, what remains, what is unverified, and the evidence behind every conclusion.
