# Orphan Account Count in IAM: Detecting, Reconciling, and Handling Unowned Access

**Orphan account count** is an **IAM metrics** indicator used to track existing accounts for which the organization **cannot confirm a valid subject or accountable owner**, or cannot prove a basis for continued access authorization under published rules. Such accounts easily become blind spots during provisioning, periodic access reviews, incident response, and access revocation.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this metric ties to **Joiner–Mover–Leaver (JML)** identity lifecycle management: new joiners receive identities and accounts; role movers require permission updates; leavers require timely disablement and access revocation. At the same time, the **Identity Provider (IdP)**, **Single Sign-On (SSO)**, **SCIM**, **RBAC/ABAC**, and service accounts form the data sources that must be reconciled. Relying solely on the IdP user list can miss local accounts, technical accounts, API keys, or still-effective permissions in target applications.

This article presents how to define **confirmed orphan accounts**, distinguish them from *unlinked*, *inactive*, or *residual-access-after-Leaver* accounts, determine counting units, compute KPIs, write queries, classify scenarios, and remediate safely with audit evidence.

## 1. What is an orphan account?

An **account** is a record used by a system to authenticate or attach access permissions—for example, an account in a SaaS application, database, operating system, cloud platform, source code repository, or internal service. An **identity** is a digital subject requiring lifecycle management. One identity can own multiple accounts, and one technical account may be used by multiple processes under the accountability of a designated owner.

In this article, a **confirmed orphan account under the primary definition** is an in-scope account that **still has access capability or effective permissions**, yet after reconciliation is confirmed to **lack a valid subject/accountable owner and lack an approved exception** at the cutoff timestamp.

Both factors matter:

1. **Effective access capability:** the account can still authenticate, use credentials/tokens, or have its permissions accepted by the system under its mechanisms. Simply being `enabled` in a database does not by itself prove the account is usable; a policy evaluating status per system is needed.
2. **Accountability and valid basis:** having a trusted identity or owner, remaining within authorized usage scope, and being able to explain its purpose, permissions, and end-of-lifecycle revocation process.

For an account that is **completely locked** yet retains a record due to retention policies, the organization can track it in a cleanup backlog rather than necessarily counting it in the **still-accessible** orphan metric. If an account is locked in the IdP yet can still log in through a local application path, actual access capability must be evaluated.

### Easily confused concepts

| Concept | Signal | Automatically an orphan account? |
|---|---|---|
| **Unlinked account** | No link found from account → canonical identity or owner in mapping tables | **Not yet**; may be due to slow sync, changed IDs, or missing connectors |
| **Confirmed orphan account** | Still has access capability, lacks valid identity/owner and lacks valid exception after reconciliation | **Yes**, under the primary definition |
| **Dormant/inactive account** | No activity observed over a period of time | **Not yet**; may be a valid standby account |
| **Residual access after Leaver** | Account still has access capability past required revocation time | Risk requiring remediation; **measured separately**, unless policy specifies merging |
| **Stale account** | Long unused, not updated, or past expected lifecycle | Review signal; insufficient alone to prove missing owner |
| **Shared/service account** | Multiple people or workloads use one technical account | **No**, if it has an owner, purpose, approval, and appropriate controls |
| **Break-glass account** | Administrative account for emergency situations | **No**, if approved, tightly governed, and audited |
| **Guest/federated account** | External user, identified in another tenant/IdP | **No**, if sponsor, contract, and lifecycle remain valid |

**Do not treat a missing `canonical_identity_id` field in a data export as proof of a confirmed orphan account.** Other keys such as SCIM `externalId`, immutable user IDs, cross-tenant link IDs, or service account registries may be needed. Missing mapping creates an investigation **candidate**, not a final conclusion.

## 2. Choosing the KPI definition and classification

In practice, enterprises may use the word *orphan* in two senses:

- **Narrow definition (recommended for primary KPI):** an account with remaining access capability where **no valid subject/accountable owner can be confirmed** after investigation. The finding must have classification evidence.
- **Broad definition:** combining accounts without a valid owner **with** accounts still accessible after a Leaver event or approval expiration, even if still mapped to an identity. This merge should be used only if internal regulations clearly define it and reports break out the component groups.

This article uses the **narrow definition** for `confirmed_orphan_count` and measures **residual-access-after-Leaver** separately. To create a combined risk metric, take the **union over unique accounts** to avoid double-counting accounts belonging to both groups.

Minimum classification in the reconciliation queue:

| Label | Operational meaning | Included in primary KPI? |
|---|---|---|
| `confirmed_orphan` | Verified missing valid subject/owner or basis for use lost per rules, account still has access capability | Yes |
| `suspected_unlinked` | Unmapped, missing info, or investigation incomplete | No, but backlog must be reported |
| `legitimate_human` | Mapped to a valid, in-scope human identity | No |
| `legitimate_nonhuman` | Service/workload account with owner, purpose, and approved permissions | No |
| `approved_exception` | Exception case with approver, limits, and expiration date | No while valid |
| `disabled_retained` | Actually disabled, record retained for operations/archiving | No in accessible-account KPI |
| `residual_leaver` | Account still accessible past Leaver revocation milestone | Reported separately; may overlap orphan group |

Never drop an account from the queue simply because a reviewer has not yet identified who is accountable: that is a reason for **escalation**, not an automatic exception.

## 3. Scope, counting unit, and cutoff timestamp

For metrics to be comparable, publish:

1. **System scope:** primary IdP, secondary tenants, SaaS apps, databases, cloud, servers, legacy systems, admin networks, and in-scope partner applications.
2. **Account types:** employees, contractors, guests, admins, service accounts, bots, workload/service principals, integration accounts, emergency accounts.
3. **Access state:** enabled accounts, valid tokens/credentials, local logins, federated logins, temporary or archived accounts.
4. **Unique counting key:** `(target_system_id, tenant_id, account_native_id)` or an equivalent key invariant under username/email changes.
5. **Snapshot timestamp:** `snapshot_at`, time zone, data version, sync latency, and classification policy.

A person with four accounts across four apps, where two accounts are genuinely orphaned by definition, increases the **orphan account count by 2**, not 1. Conversely, one account appearing three times in logs or observed by multiple connectors is still counted **once** if the account identifier key proves it is the same entity.

Do not use email as the unique key: emails can change, be reused, or be shared aliases. Nor should you sum `orphan_count` across multiple applications if the same account can appear twice during source merging without deduplication.

### Formulas

At time \(t\), let:

- \(A(t)\): set of **unique accounts currently having access capability** and within monitoring scope.
- \(O(t)\): subset of \(A(t)\) **confirmed orphaned** per rules and evidence.
- \(P(t)\): set of **suspected/insufficient-evidence** accounts in \(A(t)\).

Then:

\[
\boxed{N_{\mathrm{orphan}}(t)=|O(t)|}
\]

Confirmed orphan account rate within the monitored set:

\[
R_{\mathrm{orphan}}(t)=
\frac{|O(t)|}{|A(t)|}\times100\%
\]

Two accompanying metrics that should be published are **\(|P(t)|\)** and **reconciliation discovery coverage**:

\[
R_{\mathrm{coverage}}=
\frac{\text{Accessible accounts included in inventory}}
     {\text{Total accessible accounts required to be inventoried in scope}}
\times100\%
\]

If the total mandatory inventory is not yet reliably known, **do not self-report coverage = 100%** simply because all accounts currently in the report were processed. When the denominator is 0, display **N/A** instead of defaulting to 0% or 100%.

**Note:** the orphan rate over \(A(t)\) can be **artificially low** if \(|P(t)|\) is large due to inability to confirm owners. You can additionally report \(\text{reviewed count}\) and \(\text{candidate count}\) to reflect reliability; never automatically flip candidates to legitimate or orphaned.

## 4. Complete statistical example

Suppose an organization has **1,000 currently accessible accounts** across in-scope systems, cut off on November 23, 2026. Tools detect **40 accounts not yet clearly mapped** to a canonical identity/owner. The IAM team investigates all 40 and obtains:

| Reconciliation outcome of 40 suspected accounts | Accounts | Handling |
|---|---:|---|
| Confirmed lacking valid owner/subject, still accessible | **15** | `confirmed_orphan` |
| Guest with valid sponsor and expiration | 8 | `legitimate_human` |
| Service account with valid owner/approval not yet synced to registry | 7 | `legitimate_nonhuman` |
| Real identity link exists, ID key sync bug fixed | 10 | Valid after reconciliation |
| **Total candidates resolved** | **40** | **15 confirmed orphans** |

Results under the **narrow definition**:

\[
N_{\mathrm{orphan}}=15
\]

\[
R_{\mathrm{orphan}}=\frac{15}{1000}\times100\%=1.5\%
\]

The IAM team also checks Leaver events and finds **6 accounts still accessible past the revocation deadline**. Of these, **2 accounts** also belong to the 15 confirmed orphan accounts; the **remaining 4 accounts** still link to departed employees yet failed revocation at target applications.

Therefore:

- **Confirmed orphan count (narrow): 15**.
- **Residual-access-after-Leaver count: 6**.
- **Union of both risk groups, counting unique accounts: \(15+6-2=19\)**.

Do not report a total of **21** by directly adding 15 and 6, as that double-counts the two overlapping accounts. Notably, the four Leaver accounts still linked to former employees **still carry risk requiring immediate remediation**, even though they do not meet the missing-owner criterion of the narrow KPI.

The 1.5% rate reflects only the **1,000 accounts in monitored scope**. If many legacy applications remain uninventoried, disclose coverage limitations publicly; do not extrapolate the figure enterprise-wide.

## 5. Why do orphan accounts arise across Joiner–Mover–Leaver?

### Joiner: duplicate creation, bad sync, or missing links

When a person joins, HR or a partner system verifies eligibility, the IdP creates a canonical identity, SSO supports authentication, and SCIM/APIs provision accounts in target apps. If a system creates accounts by email without storing a persistent key like `externalId`, a later name/email update can create a second record or break the account–identity link.

**Example:** HRIS establishes employee `H-204`, yet the CRM automatically creates `crm-user-88` without recording `H-204` in mapping. This is first an **unlinked account**. Only after reconciling subject, source data, permissions, and owner can it be concluded valid or orphaned.

For accounts created via **just-in-time (JIT) provisioning**, a record may appear on first login before reconciliation processes update. Monitor latency and mapping rules; do not automatically treat every newly appeared JIT account as orphaned.

### Mover: transferring department, tenant, or contract type

An identity may change departments, owning units, RBAC roles, or ABAC attributes. If a target system creates a new account without closing or transferring ownership of the old account, an unowned account can arise. In another case, the account retains a valid owner yet **keeps excessive old permissions**; that is **excessive permission / residual entitlement**, not necessarily an orphan account.

**Example:** A contractor converts to a full-time employee. The contractor portal account is not linked/closed; a new IdP account is created for the employee. Check whether the old contractor account remains accessible and who is accountable. If eligibility has ended, accessible accounts must be handled per policy; never merge two accounts based solely on display name.

### Leaver: slow revocation or missed applications

When an employee/contractor leaves, the source system emits a Leaver event and the IdP typically disables the identity. Target applications must revoke accounts, sessions, tokens, and permissions per defined workflows. SCIM lag, local accounts, API keys, or non-SSO login paths can leave access active.

**A departed employee whose application account stays active is a sign of residual access**, even when historical owner info remains. If internal policy treats all accounts remaining effective after Leaver as orphans, state that extended rule explicitly; the primary measurement method in this article **keeps them separate** to avoid mixing owner-governance issues with revocation failures.

### Service accounts, bots, and workloads

Non-human identities may lack HRIS links yet remain valid. An account for a pipeline, application, or workload must have a **technical owner / business owner**, purpose, environment, dependencies, least-privilege permissions, and end-of-lifecycle rules. Failing to find an `employee_id` is insufficient to conclude it is orphaned.

Risk rises when the service account creator leaves, a team dissolves, or an application is retired while the account/credentials remain. At that point, the old owner is no longer a valid owner; assign a new accountable owner or execute revocation.

## 6. Designing data sources and reconciliation

A metric aggregation architecture can use these sources:

| Source | Information contributed | Limitations to note |
|---|---|---|
| **HRIS / partners / contracts** | Human subjects, eligibility, Joiner–Mover–Leaver effective dates | Does not cover service accounts or all guests |
| **IdP / directory** | Canonical identity, linking keys, state, groups, and roles | Does not guarantee visibility into all local accounts |
| **SSO / federation** | Authentication bindings, sign-in events, subject claims | Lack of logins does not mean the account is unusable |
| **SCIM / provisioning logs** | Account creation/update/disablement, connector results, mappings, and retries | API success does not always prove final target state |
| **Target applications** | Actual accounts, enabled status, memberships, tokens/credentials, login methods | May lack complete APIs or exports |
| **CMDB / service inventory** | Service owners, workloads, dependent apps, and change windows | Owner records can become stale or no longer accountable |
| **Access reviews / exceptions** | Retain/revoke decisions, sponsors, scope, and expiration dates | A review decision does not mean remediation executed |
| **RBAC/ABAC / policies** | Access conditions, roles, effective permissions, and exceptions | Dynamic policies depend on resource, time, and attributes |

The aggregation flow can be illustrated as:

```mermaid
flowchart TD
    A[HRIS / partner registry / JML source] --> D[Normalize identity and state]
    B[IdP / SSO / SCIM mapping] --> D
    C[Service/workload inventory and owner] --> D
    E[Accounts, tokens, roles in target systems] --> F[Inventory of accessible accounts]
    D --> G[Reconcile identity-account-owner and exceptions]
    F --> G
    H[RBAC/ABAC / approvals / access reviews] --> G
    G --> I{Conclusion}
    I -->|Valid owner/basis| J[Legitimate]
    I -->|Insufficient evidence| K[Suspected: investigate]
    I -->|Confirmed no valid owner| L[Confirmed orphan]
    L --> M[Contain and revoke per policy]
    K --> N[Escalate owner and inspect sources]
    M --> O[Read back target state / audit evidence]
    J --> P[KPI snapshot]
    K --> P
    L --> P
    O --> P
```

**Key takeaway:** inventorying starts from **accounts in target systems**, not solely from the IdP identity list. Pulling only IdP-linked accounts and reconciling from there drops truly unlinked accounts from measurement right at the start.

## 7. Workflow for classifying a suspected account

An iterative daily or near-real-time workflow can be implemented:

1. **Collect the fullest inventory possible:** gather app accounts, local users, service principals, API clients, and credentials by data source; record system, tenant, account-native ID, status, and timestamps.
2. **Normalize and deduplicate:** use immutable account keys; distinguish one account from multiple grants, multiple events, or multiple import sources.
3. **Determine access status:** check enabled status, standalone login methods, sessions/tokens, expiration, and affected resources. If status is unclear, mark unverified.
4. **Map to canonical identity/owner:** match immutable identity IDs, SCIM `externalId`, owner registries, HRIS, guest sponsors, and team/workload owners; check stale mappings or many-to-many relations.
5. **Verify owner validity and usage basis:** is the owner active? Is the contract/partnership valid? Does the service still exist? Does the exception have an authorized approver and valid expiration?
6. **Classify status with evidence:** `legitimate`, `suspected_unlinked`, `confirmed_orphan`, `residual_leaver`, or `disabled_retained`. Separate root causes for proper remediation.
7. **Prioritize risk and create tasks:** admin privileges, critical systems, Internet-exposed access, long-lived tokens, and accounts without MFA usually need high priority.
8. **Revoke/contain per runbook:** notify relevant owners, handle approvals, block access by urgency, transfer ownership if valid, or disable credentials.
9. **Re-verify at target:** verify account and effective permissions, tokens/sessions, and alternative login paths; store `verified_at` and evidence.
10. **Close case with audit trail:** retain before/after snapshots, decision maker, rationale, exceptions, deadlines, and remediation outcomes to prove actual risk reduction.

An account assigned to multiple people for handling must not generate multiple `confirmed_orphan` records. All tasks must link to the same `account_key` and use **idempotent** processing so retries do not inflate KPIs.

### Do not shut off accounts unconditionally

An ownerless account is risky yet may run month-end batch jobs, backups, incident response, or uninventoried business workflows. Assess impact and use risk-appropriate actions: temporary lock/quarantine when needed, rotate API keys, reduce permissions, split shared accounts, transfer ownership, or revoke completely.

Emergency disablement procedures for high-risk cases must be pre-approved in runbooks. Do not delay serious incident handling just to finish routine investigation steps, yet never silently delete business data or audit records in a way that destroys valid recovery capability.

## 8. SQL example for orphan account count

Suppose there is a PostgreSQL table `iam_account_assessment_snapshot` containing **exactly one record per unique account at each `snapshot_at`**, with columns:

- `account_key`: stable account identifier key, comprising normalized system/tenant/account native ID.
- `target_system`, `account_type`: system and account type.
- `snapshot_at`, `in_scope`, `access_active`: status at cutoff time.
- `classification`: one of `confirmed_orphan`, `suspected_unlinked`, `legitimate`, `approved_exception`, `disabled_retained`.
- `residual_leaver_confirmed`: indicator of residual access after Leaver verified against an authoritative source.

Important: `classification` is **the outcome of an evidenced reconciliation process**, not merely a `NULL` value in an `identity_id` field. Snapshots must have clear effective timestamps and contain no duplicate records from multiple connectors.

Example aggregating by `account_type` at **14:00 on November 23, 2026 (UTC+7)**:

```sql
WITH accounts AS (
    SELECT
        account_key,
        account_type,
        classification,
        residual_leaver_confirmed
    FROM iam_account_assessment_snapshot
    WHERE snapshot_at = TIMESTAMPTZ '2026-11-23 14:00:00+07'
      AND in_scope = TRUE
      AND access_active = TRUE
),
metrics AS (
    SELECT
        account_type,
        COUNT(*) AS active_account_count,
        COUNT(*) FILTER (
            WHERE classification = 'confirmed_orphan'
        ) AS confirmed_orphan_count,
        COUNT(*) FILTER (
            WHERE classification = 'suspected_unlinked'
        ) AS suspected_unlinked_count,
        COUNT(*) FILTER (
            WHERE residual_leaver_confirmed = TRUE
        ) AS residual_leaver_count,
        COUNT(*) FILTER (
            WHERE classification = 'confirmed_orphan'
              AND residual_leaver_confirmed = TRUE
        ) AS overlap_count,
        COUNT(*) FILTER (
            WHERE classification = 'confirmed_orphan'
               OR residual_leaver_confirmed = TRUE
        ) AS distinct_combined_risk_count
    FROM accounts
    GROUP BY account_type
)
SELECT
    account_type,
    active_account_count,
    confirmed_orphan_count,
    suspected_unlinked_count,
    residual_leaver_count,
    overlap_count,
    distinct_combined_risk_count,
    ROUND(
        100.0 * confirmed_orphan_count
        / NULLIF(active_account_count, 0), 2
    ) AS confirmed_orphan_rate_pct
FROM metrics
ORDER BY account_type;
```

Here `distinct_combined_risk_count` uses **OR per account**, avoiding double counting between orphans and residual Leavers. If a snapshot contains multiple rows for the same `account_key`, **fix the source merge step** before `COUNT(*)`; `COUNT(DISTINCT account_key)` can help check but does not resolve state conflicts across records.

The `confirmed_orphan_rate_pct` percentage is the rate **within the in-scope accessible account set**. To measure coverage system-wide, a corresponding mandatory account catalog/inventory table is required; this query alone **is insufficient** to infer application coverage.

**Reading historical reports:** querying a *current*-state table can make an account revoked next week disappear when re-querying last week. Use immutable snapshots or reconstruct *as-of state* from event logs, keeping `first_detected_at`, `classification_at`, `remediated_at`, and `verified_at`.

## 9. Metrics to view alongside orphan account count

A low orphan count may be good news, or it may mean the system is not detecting enough. Therefore, pair the KPI with data-quality, remediation-speed, and risk measures:

| Metric | Question answered |
|---|---|
| **Confirmed orphan count** | How many accessible accounts are confirmed to lack a valid owner? |
| **Suspected/unlinked count** | How many accounts remain unmapped or inconclusive? |
| **Identity–account mapping coverage** | How many accounts are linked to a substantiated identity/owner? |
| **Discovery coverage** | How many mandatory systems/accounts have been inventoried? |
| **Orphan detection age** | How long has an account been in suspected or confirmed status? |
| **Remediation completion rate** | How many orphan accounts have been access-blocked or validly transferred to an owner with verification? |
| **On-time remediation rate** | How many cases were handled within SLA after detection/confirmation? |
| **Overdue orphan count** | How many still-accessible cases are past remediation deadlines? |
| **Privileged orphan count** | How many orphan accounts carry admin/privileged rights? |
| **Residual access after Leaver** | How many accounts remain accessible past Leaver revocation deadlines? |
| **NHI without owner** | How many service/workload accounts lack a valid accountable owner? |

Never infer that `0 confirmed orphan` means `0 risk` while hundreds of `suspected_unlinked` accounts remain or many applications are uninventoried. Reports should display absolute account counts, rates, coverage, update latency, under-investigation counts, and remediation status.

### Prioritizing by risk level

In practice, one orphan account with production admin rights can be more severe than many read-only accounts in test environments. Prioritization factors include: privileged access, sensitive data, Internet-exposed login, long-lived sessions/tokens, shared credentials, ability to create new permissions, critical systems, and anomalous access signals.

Tiers such as **critical/high/medium/low** can be used if the enterprise has a clear risk model and approval criteria. Do not assign arbitrary weights or universal alert thresholds without basis. Priority tiers coordinate remediation; **they do not alter how orphan accounts are counted**.

## 10. Remediation paths and case-closure evidence

| Scenario | Appropriate action | Case-closure evidence |
|---|---|---|
| Valid human account missing mapping | Restore canonical ID link, verify sponsor/HRIS | Valid mapping, owner, and permissions verified |
| Guest with active contract and sponsor | Update metadata, expiration, and review schedule | Current sponsor/approval, account within allowed scope |
| Service account with wrong owner or departed creator | Verify need, reassign owner or revoke | New owner accepts accountability, or access blocked |
| Local account with no remaining valid user | Disable and reconcile sessions/credentials per runbook | Target state, disablement log, and proof no access remains |
| Departed employee account still active | Execute Leaver deprovisioning and trace SCIM error | Evidence blocking account/tokens and completion timestamp |
| Privileged account with unconfirmed owner | Urgent escalation, contain per policy, investigate | Authorized decision and verified access status |
| Disabled account with record kept for retention | Transition to controlled retention state | No access capability remains; retention period defined |

When closing a `confirmed_orphan` case, distinguish two outcomes:

- **Revoked:** the account no longer has access capability within required scope; business info and audits are handled per policy.
- **Valid ownership established:** confirmed owner/sponsor, usage need, approval, and appropriate permissions; the account is no longer orphaned by definition, though it may require an **access review** if permissions are overly broad.

Closing simply because a ticket reads `Resolved`, an admin clicked disable, or a SCIM connector reported command dispatch is insufficient. Target-system confirmation is required, accounting for local logins, valid tokens, nested memberships, and alternative authentication mechanisms.

## 11. Common analytical mistakes

1. **Counting every account without an `employee_id` as orphaned:** service accounts, guests, and federated identities have different verification bases.
2. **Treating missing links as final conclusions:** mapping bugs or slow syncs cause false positives; separate `suspected` from `confirmed`.
3. **Exporting user lists only from the IdP:** misses local accounts and non-SSO access paths.
4. **Using username/email as account keys:** name changes, email reuse, or aliases cause miscounting.
5. **Confusing identity count with account count:** one person has multiple accounts; this KPI counts unique accounts in target systems.
6. **Treating inactive accounts as orphans:** absence of logins does not prove an owner does not exist or permissions are invalid.
7. **Assuming a service account with `created_by` always has an owner:** the creator may have left and no longer hold business accountability.
8. **Merging residual Leavers into orphans without disclosure:** impairs period comparisons and risks double-counting overlapping accounts.
9. **Double-counting accounts across connectors or event retries:** requires unique keys, snapshots, and idempotency.
10. **Arbitrarily excluding hard-to-verify accounts:** makes rates artificially low; unverified groups need backlogs and investigation SLAs.
11. **Ignoring actual token/session capabilities:** IdP disablement does not always mean the app lost access.
12. **Closing cases before reconciling target state:** alternative credentials or grant paths may remain.
13. **Orphan count drops when a connector breaks:** check inventory, latency, and coverage before concluding KPI improvement.
14. **Deleting data or audits just to delete an account:** access revocation and data retention are two separate responsibilities.

## 12. Self-check questions

**Question 1.** A system has 500 accessible accounts, of which 30 cannot yet be mapped to an identity. After investigation, 12 accounts are confirmed to lack a valid owner, and 18 are valid guests/services. What are the orphan account count and in-scope rate?

**Answer:** `confirmed_orphan_count = 12`; rate \(12/500\times100\%=2.4\%\). Do not use 30 as the numerator because 18 accounts were verified valid.

**Question 2.** A departed employee still has a CRM account; the system maps it cleanly to the old identity, yet the app failed to disable it. Should it be ignored because it is not orphaned under the narrow definition?

**Answer:** **No.** This is **residual access after Leaver** requiring urgent deprovisioning. It may sit outside the narrow orphan KPI yet must be measured, alerted on, and handled per revocation SLA.

**Question 3.** A service account lacks an `employee_id`, yet has a technical owner, business owner, usage scope, and valid approval. Is it considered an orphan?

**Answer:** **No.** Reconcile against the service registry and valid owner; lacking human HRIS data does not mean a machine account lacks an owner.

**Question 4.** An account has three rows from three log sources, sharing the same `account_native_id` and tenant. Should it be counted as three accounts?

**Answer:** **No.** Normalize by unique account key within the system/tenant and snapshot to prevent double counting.

**Question 5.** There are 10 confirmed orphans, 7 residual Leavers, and 3 accounts belonging to both groups simultaneously. How many unique accounts are in the union of both risk groups?

**Answer:** \(10+7-3=14\) unique accounts.

**Question 6.** The orphan count dashboard drops from 50 to 8 after a finance application connector stops returning data. Can we conclude remediation succeeded?

**Answer:** **No.** Check source data, coverage, scanned account counts, and case-closure evidence. A missing connector can cause an artificial drop.

**Question 7.** An account is disabled in the IdP, yet an independent application token remains usable. Is marking it `disabled_retained` and dropping it from the KPI guaranteed to be right?

**Answer:** **No.** Verify actual access paths, tokens, and target systems. Still-accessible accounts must be evaluated under corresponding risk and lifecycle policies.

## Key takeaways

**Orphan account count** should be measured as **unique accessible accounts confirmed to lack a valid subject/owner and valid usage basis** at a cutoff timestamp. Inventory starting from **target systems**, map to **IdP/HRIS/service inventories**, reconcile SCIM and non-SSO login paths, and distinguish **unlinked**, **confirmed orphan**, and **residual access after Leaver**. Pair the metric with **discovery coverage, mapping coverage, overdue remediation, privileged orphan count**, and audit evidence to handle accounts properly, preserve required data, and reduce residual access across the entire Joiner–Mover–Leaver lifecycle.
