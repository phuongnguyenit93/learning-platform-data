# Identity Count in IAM: Counting the Right Entities, Understanding the Right Risks

**Identity count** is a foundational metric in Identity and Access Management (IAM). This metric answers: at a given point in time, how many digital identities is the organization managing, what types do they belong to, and what lifecycle states are they in? Although the number seems simple, it is very easy to get wrong if you sum application account counts, omit service accounts, or fail to distinguish departed personnel from deleted identities.

In identity lifecycle management following the **Joiner–Mover–Leaver (JML)** model, identity count helps reconcile employee onboarding, role transitions, access termination, and the detection of residual identities. The metric needs to combine information from authoritative source systems, the Identity Provider (*IdP*), Single Sign-On (*SSO*), provisioning connectors such as *System for Cross-domain Identity Management (SCIM)*, and account stores at target applications.

## 1. Count identities, do not confuse them with account counts

An **identity** is a record identifying a subject that needs to be recognized, lifecycle-managed, and assigned accountability in the IAM system. A subject can be a human or a non-human entity (*non-human identity — NHI*) such as a service, workload, bot, or automated process.

One identity can own multiple **accounts** across the IdP, operating systems, databases, and applications. One account can also be bound to multiple **entitlements** and **roles**. Therefore, these three counts must be kept separate:

| Entity | Question being measured | Example |
|---|---|---|
| **Identity** | How many unique digital subjects are being managed? | One employee with identity ID `H-1042` |
| **Account** | How many accounts have been created across systems? | `H-1042` has accounts in the IdP, Git, and CRM |
| **Role/entitlement** | How many specific roles or permissions are granted to subjects? | The identity above has the `developer` role and report-read permission |

For example, employee An has one HR identity but three application accounts; the **human identity count** dashboard records **1**, while the **account count** dashboard records **3**. If An also has a privileged administrative account, the organization's identity policy must clearly specify whether this is a dependent account of An's identity or an independent privileged identity. Do not arbitrarily change counting rules between reporting periods.

Groups to consider when defining scope:

- **Human identities:** employees, contractors, partners, and external users managed by the organization. A persistent identifier key and a source verifying valid status are required.
- **Non-human identities:** service accounts, workload identities, automation/bots, and identities used by integration flows. Each identity needs a responsible business or technical owner.
- **Privileged and emergency identities:** administrative identities/accounts and break-glass accounts; their relationship to the owning subject must be defined to avoid omission or double counting.
- **Guest/cross-domain federated identities:** may exist across multiple tenants or IdPs; rules are needed to distinguish one person from their linked records.

> **Core rule:** An identity is counted exactly once within a defined scope and point in time, based on a **canonical identity ID**. Total accounts, SSO sessions, token counts, or permission counts must not be used as a direct proxy.

## 2. Lock down definitions before publishing metrics

The same label "identity count" can produce very different results. Every report must publish all four conditions: **scope**, **counting unit**, **counted states**, and **data cutoff timestamp**.

Example conventions for an enterprise:

| Metric | Proposed operational definition | Meaning |
|---|---|---|
| **Registered identity count** | Number of unique `canonical_identity_id` values in `pending`, `active`, or `disabled` state, not permanently deleted | Total identities still within lifecycle management scope |
| **Active identity count** | Number of identities in the `active` lifecycle state at the cutoff time | Scale of subjects marked as currently active |
| **Pending identity count** | Number of identities registered but not yet verified/activated | Workload of the Joiner process |
| **Disabled identity count** | Number of identities currently disabled, suspended, or having completed the disable step on Leaver | Records retained for control, reconciliation, or pending deletion |
| **Human identity count** | Number of identities in the human group, per canonical identity rules | Scale of managed human users |
| **Non-human identity count** | Number of service/workload/bot identities per canonical identity rules | Scale of machine identities requiring an owner, lifecycle, and audit |

The state names above are **examples of a normalized model**, not mandatory state names of every IdP. The organization needs to map states from HRIS, IdP, directories, and applications into a single dictionary before aggregating. A `disabled` state in the IdP does not guarantee that all target accounts have been locked; actual revocation must be verified separately.

Let (I(t)) be the set of unique identities still under management at time (t), after normalization and removal of permanently deleted records. Then:

\[
N_{\mathrm{registered}}(t)=|I(t)|
\]

If (S(i,t)) is the normalized lifecycle state of identity (i), then:

\[
N_{\mathrm{active}}(t)=\left|\{i\in I(t):S(i,t)=\mathrm{active}\}\right|
\]

When the `pending`, `active`, and `disabled` states are **mutually exclusive and collectively exhaustive** over the managed set:

\[
N_{\mathrm{registered}}=N_{\mathrm{pending}}+N_{\mathrm{active}}+N_{\mathrm{disabled}}
\]

If additional states exist such as `suspended`, `expired`, or `quarantined`, the equation must be extended and states must not be implicitly lumped together. **Deleted** identities may retain tombstone audit records, but must not be silently included in the managed total. It must be clearly defined that "active" reflects **lifecycle state**; it is not synonymous with "logged in within 30 days" or "still able to access every application."

## 3. Example of calculating identity count

Suppose at the end of November 22, 2026, an enterprise's canonical identity set is as follows:

| Identity type | Active | Disabled | Pending | Total |
|---|---:|---:|---:|---:|
| Human | 1,000 | 75 | 25 | 1,100 |
| Non-human | 120 | 5 | 5 | 130 |
| **Total** | **1,120** | **80** | **30** | **1,230** |

Then:

- **Registered identity count = 1,230**.
- **Active identity count = 1,120**.
- **Human identity count = 1,100** (including active, disabled, and pending under this convention).
- **Non-human identity count = 130**.

The system might also find **1,470 accounts** across managed applications. Do not add 1,470 to 1,230: multiple accounts can belong to the same identity. If among those accounts there are **6 accounts that can still log in but are not yet mapped to a canonical identity**, this is a group of **unlinked accounts of unclear origin requiring investigation**, not automatically counted as 6 new identities. Concluding that they are *orphan accounts* should only be done after reconciling subjects, data sources, and valid exceptions.

A good dashboard displays the total along with **breakdowns by identity type and state**, not just a single large number. For example, 1,230 identities does not reveal whether the 130 non-human identities have assigned owners or whether the 80 disabled identities have had their target accounts revoked.

## 4. How does identity count change across Joiner–Mover–Leaver?

### Joiner: verify, create identity, provision accounts

When a new employee or contractor arrives, the authoritative source (e.g., HRIS or partner management system) verifies information and creates or matches a `canonical_identity_id`; the IdP creates the corresponding record; SSO and SCIM support connecting and provisioning accounts to applications.

- If the new identity enters the `pending` state, **registered count increases**, while **active count has not yet increased**.
- Upon successful verification and activation, `pending` decreases by one and `active` increases by one; **registered count stays unchanged**.
- If target systems create three accounts for the same person, **identity count still increases by only one**.

A failed account re-provisioning event or repeated IdP/SCIM sync must not turn into a new identity. A canonical identifier key and idempotent sync mechanisms help keep metrics accurate.

### Mover: change role, organizational unit, access policy

When an employee transfers departments or converts from contractor to employee, this typically remains **one identity**. Attribute data changes, **RBAC** (role-based) or **ABAC** (attribute-based) policies are recomputed; old permissions need to be reviewed and revoked.

If the dashboard shows total identities increasing after a large Mover wave, check whether an application/IdP accidentally created new identities due to changes in email, username, unit, or tenant. Cross-tenant scope migrations can change **per-tenant counts**, but cross-tenant aggregation must rely on deduplication rules.

### Leaver: lock access, revoke, retain audit trail, delete per policy

When an employee leaves the organization, the workflow typically disables the identity, terminates valid sessions/tokens, revokes associated permissions and accounts, and then deletes or archives per the approved retention period.

- Transitioning `active` to `disabled`: **active count decreases**, but **registered count usually has not decreased yet**.
- Permanently removing the identity from the managed set: **registered count decreases**; audit evidence can be stored separately.
- If the identity is already `disabled` in the IdP but a target application account remains usable due to SCIM failure or delay, **identity count can be completely accurate while residual access risk still remains**.

Example movement calculation: starting from the snapshot in section 3, the next day has **20 newly activated Joiners**, **15 Movers** changing roles, **8 Leavers** moving from active to disabled, and **1 previously disabled identity** permanently deleted. Assuming no other changes:

| Metric | Start of period | Change | End of period |
|---|---:|---|---:|
| Active | 1,120 | +20 Joiners − 8 Leavers | **1,132** |
| Disabled | 80 | +8 Leavers − 1 deleted | **87** |
| Pending | 30 | Unchanged | **30** |
| Registered | 1,230 | +20 Joiners − 1 deleted | **1,249** |

Do not subtract the 15 Movers from identity count: changing permissions and roles is not deleting an identity. Also do not subtract the 8 Leavers from registered count immediately upon moving to `disabled`.

## 5. Organizing data sources and reconciliation workflow

Reliable identity counts must be built from a **canonical identity set**, not by directly summing exports from individual systems. The data flow can be implemented as follows:

```mermaid
flowchart TD
    A[HRIS / HR and partner sources] --> D[Normalize and reconcile identities]
    B[Service / workload owner inventory] --> D
    C[IdP / identity directory] --> D
    D --> E[(Canonical identity store)]
    E --> F[Point-in-time snapshot]
    F --> G[IAM metrics dashboard]
    C --> H[SSO / SCIM / provisioning]
    H --> I[Target application accounts]
    I --> J[Identity ↔ account reconciliation]
    E --> J
    J --> G
```

The implementation flow should clarify the role of each source:

1. **Authoritative sources:** HRIS confirms employment relationships; partner registry confirms external personnel; service inventory/CMDB confirms service identities and accountable owners. A source may only be authoritative for a subset of identities or certain attributes.
2. **IdP and SSO:** provide identity records, authentication state, tenant bindings, and sign-in capability; SSO is generally an authentication flow and does not by itself establish unique person counts.
3. **SCIM and target systems:** provide account provisioning/revocation status; this data is used for reconciliation and detecting residual permissions.
4. **Canonical store and snapshots:** join data by persistent ID, deduplicate, normalize states, preserve timestamps, and output one record per identity per cutoff period.

Minimum recommended fields:

| Field | Role |
|---|---|
| `canonical_identity_id` | Stable, unique key within reporting scope |
| `identity_type` | Human, service/workload/bot, or clearly defined category |
| `authoritative_source`, `source_record_id` | Trace identity-confirming source and prevent duplicate creation |
| `lifecycle_state` | Normalized state, with mapping and source-precedence rules |
| `created_at`, `activated_at`, `disabled_at`, `deleted_at` | Build Joiner–Mover–Leaver history and point-in-time counts |
| `owner_identity_id` or `responsible_team` | Accountable person/team, especially for NHIs |
| `tenant_id`, `environment`, `org_unit` | Scope separation, avoiding double-counting across domains |
| `snapshot_at` | Calculation timestamp, time zone, and update latency |

**Warning on identifier keys:** email, username, display name, and service name are prone to change or reuse. They are suitable as lookup attributes, but should not be used by default as the unique counting key. When one person has multiple records across multiple sources, a link table or verified merge rules with change audit trails are required.

## 6. Example dashboard query and quality controls

Suppose the IAM team already has an `iam_identity_daily` table containing **exactly one row per `canonical_identity_id` per `snapshot_date`**, with `identity_type` taking `human`/`non_human` and `lifecycle_state` taking `pending`/`active`/`disabled`. The following PostgreSQL query computes counts for a cutoff date:

```sql
SELECT
    snapshot_date,
    COUNT(*) AS registered_identities,
    COUNT(*) FILTER (
        WHERE lifecycle_state = 'active'
    ) AS active_identities,
    COUNT(*) FILTER (
        WHERE lifecycle_state = 'pending'
    ) AS pending_identities,
    COUNT(*) FILTER (
        WHERE lifecycle_state = 'disabled'
    ) AS disabled_identities,
    COUNT(*) FILTER (
        WHERE identity_type = 'human'
    ) AS human_identities,
    COUNT(*) FILTER (
        WHERE identity_type = 'non_human'
    ) AS non_human_identities
FROM iam_identity_daily
WHERE snapshot_date = DATE '2026-11-22'
  AND lifecycle_state IN ('pending', 'active', 'disabled')
GROUP BY snapshot_date;
```

**Important preconditions:** uniqueness of `(snapshot_date, canonical_identity_id)` has been verified, deleted records have been excluded from the active snapshot set, and state categories have been normalized. If the table only contains event logs or multiple versions of the same ID, `COUNT(*)` will miscount; the effective record at cutoff time must be selected before calculating.

To detect unmapped data, reconcile existing accounts in parallel against the `account_identity_link` mapping table. For instance, an account without a matching `canonical_identity_id` should be queued for investigation while checking whether the account is within management scope and whether an approved exception exists. Do not automatically add those accounts to the identity count; nor should you assume every unmapped account is currently accessible.

Minimum quality checks:

| Check | Meaning of anomalous result | Action |
|---|---|---|
| Duplicate `canonical_identity_id` in the same snapshot | Double counting or source merge bug | Verify deduplication rules and uniqueness constraints |
| Identity without an authoritative source | Subject/lifecycle cannot be confirmed | Reconcile against HRIS, registry, or service inventory |
| NHI missing owner | Service has no accountable person when revocation/rotation is needed | Assign owner and lifecycle policy |
| Target account not linked to an identity | Possible orphan account, shared account, or missing mapping | Classify and investigate root cause |
| Identity disabled but target account still active | Sign of incomplete revocation or slow sync state | Check SCIM, provisioning APIs, and revocation logs |
| Sum by state does not match registered | Omitted state or duplicate records | Review state dictionary and filters |
| Sudden spike/drop after IdP sync | Possible bulk import, missing source, or ID change | Compare JML events, change lists, and sync errors |

SCIM latency, JIT provisioning mechanisms, batch syncing, or multi-IdP connections can cause two sources to diverge briefly. Display **cutoff timestamp**, **data source**, **update latency**, and **reconciliation status** so viewers can distinguish real changes from technical lag.

## 7. Which risk metrics should be combined with identity count?

Identity count is a useful denominator for IAM analytics, but by itself does not tell how secure the system is. To detect residual access risk, combine it with clearly defined ratios:

**Unowned identity ratio:**

\[
R_{\mathrm{unowned\ NHI}}=\frac{N_{\mathrm{NHI\ missing\ owner}}}{N_{\mathrm{in-scope\ NHI}}}\times100\%
\]

**Account-to-identity mapped ratio:**

\[
R_{\mathrm{mapped\ accounts}}=\frac{N_{\mathrm{accounts\ with\ valid\ identity\ link}}}{N_{\mathrm{accounts\ in\ reconciliation\ scope}}}\times100\%
\]

You can also track **active identities without authentication activity within a defined period**, **accounts still active after a Leaver event**, **privileged identities pending access recertification**, and **time from effective termination event to disablement across all required systems**. The definition of "low activity" must account for services operating via APIs or tokens; an employee `last_login` cannot be applied verbatim to all NHI types.

Tracking daily/weekly/monthly trends helps compare against actual Joiner, Mover, and Leaver counts. Alerts can be triggered when identities spike unexpectedly outside HR plans or when unlinked accounts appear; alert thresholds and SLAs must come from the organization's operational policy—**there is no single universal percentage threshold suitable for every enterprise**.

**RBAC/ABAC and access reviews** fill in the missing piece of counting: a validly existing identity can still hold excessive permissions. Identity records must be combined with entitlement grants, access logs, recertification results, and application revocation status to assess real risk.

## 8. Common mistakes

1. **Summing user counts from each application and calling it identity count:** one person with multiple accounts gets counted multiple times. Normalize by subject ID.
2. **Counting only the primary IdP:** easily omits service identities, workloads, legacy apps, secondary tenants, and external users.
3. **Treating `disabled` as equivalent to `deleted`:** distorts registered totals, loses the ability to explain inventory, and can obscure remaining target accounts.
4. **Treating login activity as identity state:** an active identity may not log in for a long time; a service may use only tokens/APIs.
5. **Counting by email or username:** name changes, email address changes, or username changes can create artificial metric inflation.
6. **Using identity count as a substitute for privilege measurement:** a small count can still hold overly broad permissions; add entitlement inventory and periodic recertification.
7. **Failing to fix scope and point in time:** combining tenant A's numbers today with tenant B's numbers yesterday causes discrepancies; records pending SCIM sync create inconsistent snapshots.

## 9. Self-check scenarios

**Scenario 1.** A contractor has one canonical identity, two application accounts, and one SSO account. How many identities are there? **Answer:** one, if all three accounts link to the same canonical subject under counting rules; the account count is three.

**Scenario 2.** An identity transitions from `active` to `disabled` when an employee leaves. Which metrics change? **Answer:** active decreases by one, disabled increases by one; registered remains unchanged until the identity is deleted from the managed set.

**Scenario 3.** A Mover wave causes 40 accounts to receive new roles and have old roles revoked. Should identity count increase by 40? **Answer:** no, if no new subjects were created; entitlement changes and old-permission revocation rates should be measured separately.

**Scenario 4.** The IdP records 900 active identities, but 12 application accounts remain active after their corresponding subjects left. Can you conclude all access has been revoked solely from the number 900? **Answer:** no. You must reconcile target accounts, SCIM/provisioning status, and revocation evidence.

## Key takeaways

An **identity count** metric is valuable when readers can answer four questions: **which subjects are being counted, by what key, in what states, and at what point in time?** Use canonical IDs to avoid double counting; separate human identities from service identities; report `pending`/`active`/`disabled` states together; and verify identity–account relationships to detect residual access. This is the foundation for evaluating Joiner–Mover–Leaver effectiveness, IdP/SSO/SCIM, RBAC/ABAC policies, and auditing processes in IAM.
