# Valid Account Ratio in IAM: Definition, Measurement, and Action

**Valid account ratio** indicates what percentage of accounts within control scope meet the existence and access conditions approved by the organization. This is an important metric in *Identity Lifecycle Management* because it helps identify accounts that remain usable even after the subject has left, service accounts lacking an accountable owner, accounts that cannot be linked to a canonical identity, or access permissions that are no longer appropriate.

In IAM, an **identity** represents a subject (human or non-human entity); an **account** is an account in a specific system; and an **entitlement** is a permission or access capability. One identity can have multiple accounts, and each account can have multiple entitlements. Therefore, the valid account ratio must be based on the **account unit**, not replaced by employee headcount, IdP identity count, SSO session count, or entitlement count.

In the **Joiner–Mover–Leaver (JML)** model, this metric connects verification and account provisioning, RBAC/ABAC role changes, SCIM provisioning, revocation upon departure, service account governance, and audit evidence.

## 1. What makes an account valid?

An **enabled** account means the target system allows the account to be used according to its technical status. That **does not by itself prove** the account is still permitted to exist and be used under IAM policy.

An account is considered **valid at a point in time** when it satisfies all conditions applicable to that account type:

| Condition | Verification question | Commonly used evidence |
|---|---|---|
| **Identity binding** | Can the account be traced to a trusted subject? | Canonical identity ID, account–identity mapping |
| **Active eligibility** | Is the employee, contractor, or workload still permitted access? | HRIS, contract, service inventory, IdP state |
| **Owner** | Is there a clearly accountable person or team? | Manager, service owner, operations team |
| **Need and approval** | Is the business purpose still legitimate and approved? | Access request, ticket, unexpired exception |
| **Appropriate permissions** | Do current roles, permissions, and scopes comply with policy? | RBAC, ABAC, access review, SoD check |
| **Expiration and review** | Have the account and approvals been recertified on schedule? | Expiration date, access review records |
| **Audit and provisioning** | Can how the account was created, changed, and revoked be explained? | JML logs, SCIM/API, application audit logs |

These conditions are **a sample operational rule set**, not a single mandatory standard. Each organization must publish criteria based on account type, system criticality, and exception policy.

Specifically:

- **Human accounts:** must be traceable to a verified identity, active HR/partner eligibility, and authorized permissions.
- **Service, bot, and workload accounts:** do not require an HRIS record like employees, but require a corresponding machine identity or registration record, owner, purpose, permission boundaries, and review mechanism.
- **Privileged or break-glass accounts:** must have dedicated exception rules, an owner, scope, expiration, and usage logs; they should not be automatically grouped with standard accounts.
- **Disabled accounts:** may be retained for auditing or policy-compliant data retention, but are no longer within the **enabled accounts** scope under this article's primary definition.

An account can be completely able to log in yet be **invalid**. Conversely, an account disabled pending deletion per policy can be properly lifecycle-governed even though it no longer has access.

## 2. Defining numerator, denominator, and cutoff timestamp

To focus on residual access risk, this article uses the definition **ratio of enabled accounts that have been verified valid**:

- **Denominator:** the number of **enabled** accounts at target systems, belonging to the in-scope list of applications/tenants/environments, at a defined cutoff timestamp.
- **Numerator:** the number of accounts in the denominator that **simultaneously** pass all mandatory criteria: valid subject, clear identity link, owner where required, valid purpose and approval, appropriate permissions, and not overdue on controls.
- **Counting key:** a unique identifier tuple in the system, for example **(system_id, tenant_id, account_id)**. A user with accounts in three applications is counted as three distinct accounts.

Let \(A(t)\) be the set of in-scope enabled accounts at time \(t\), and \(V(a,t)\) be the validity assessment result of account \(a\):

\[
R_{\mathrm{valid}}(t)
=\frac{|\{a\in A(t): V(a,t)=\mathrm{PASS}\}|}{|A(t)|}\times100\%.
\]

If all accounts are mutually exclusively classified into three states—**PASS**, **FAIL**, and **UNKNOWN**—then:

\[
N_{\mathrm{enabled}}=N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}+N_{\mathrm{UNKNOWN}}.
\]

| State | Meaning | Included in numerator? |
|---|---|---|
| **PASS** | Sufficient evidence that the account meets applicable conditions | Yes |
| **FAIL** | Evidence that the account violates at least one condition | No |
| **UNKNOWN** | Missing necessary information or verification result is not yet reliable | No; tracked separately |
| **EXCLUDED** | Out of scope or not enabled at cutoff time | Not in denominator |

**Do not merge UNKNOWN into PASS.** Missing mapping, inability to retrieve state from the target application, or stale data does not prove an account is valid. However, not every UNKNOWN should be labeled a confirmed violation either.

If the denominator is **0**, the ratio is undefined (**N/A**); do not default to 100%. The report must clearly state cutoff timestamp, time zone, sync latency, account scope, definition of enabled state, and exception criteria.

### Alternative definition: properly governed account ratio

Some enterprises may measure the **ratio of properly governed accounts across the entire inventory**, including disabled accounts with revocation records within an allowed retention period. This is also a reasonable metric **if the denominator and criteria are consistently redefined**. Do not mix that report with the **valid enabled account** ratio in this article: the two ratios answer different questions.

## 3. Calculation example and interpretation

Suppose an enterprise inventories enabled accounts across CRM, Git, and data systems:

| Account type | Total in scope | PASS | FAIL | UNKNOWN |
|---|---:|---:|---:|---:|
| Human (employees, partners, contractors) | 160 | 144 | 12 | 4 |
| Non-human (services, bots, workloads) | 40 | 28 | 8 | 4 |
| **Total** | **200** | **172** | **20** | **8** |

The valid account ratio is:

\[
R_{\mathrm{valid}}=\frac{172}{200}\times100\%=\boxed{86\%}.
\]

Supporting ratios: **confirmed FAIL 10%** (20/200), **UNKNOWN 4%** (8/200). By account type: human **90%** (144/160) and non-human **70%** (28/40). The overall **86%** is a ratio over total accounts, not the arithmetic average of 90% and 70%.

Example classification of the **20 FAIL accounts** by *a single primary root cause* to avoid double counting:

| Primary root cause | Account count | Remediation path |
|---|---:|---|
| Leaver lost eligibility but target account remains enabled | 6 | Lock, verify session/token revocation and logs |
| Cannot trace to a valid subject or authoritative data source | 5 | Investigate local accounts, mapping, out-of-band accounts |
| NHI missing accountable owner | 4 | Confirm owner and intended purpose |
| Approval or contract expired | 3 | Revoke or re-approve through workflow |
| Entitlements exceed RBAC/ABAC policy | 2 | Revoke excess permissions, check SoD |
| **Total** | **20** | |

One account may violate **multiple** conditions. If a detailed report displays every failure flag, the sum of failures by cause may exceed the number of FAIL accounts; the dashboard must clearly state the calculation method. To assess risk, examine **absolute counts, severity, and ratios together**, because a single invalid privileged account can be more dangerous than dozens of low-privilege accounts.

## 4. Validity across the Joiner–Mover–Leaver lifecycle

### 4.1. Joiner: from verification to provisioning

A new employee starts from an authoritative record in the HRIS or equivalent HR system. Verification creates/links the identity in the IdP, applies initial roles, and provisions accounts via SCIM or target application APIs.

In a secure workflow, an account may be pre-created in a **pending/disabled** state and activated only when identity verification, approval, and entitlement assignment are complete. Accounts not yet enabled **are not in the denominator** under this article's convention. If enabled before sufficient information is present, they must be evaluated as **FAIL** or **UNKNOWN**, rather than defaulting to PASS simply because SCIM reported provisioning success.

**Movement example:** Initially there are 100 enabled accounts and 95 PASS, a 95% ratio. Activating 10 more accounts that are all valid yields a new ratio of \(105/110\approx95.45\%\). If 3 of the 10 new accounts lack approval evidence, only 102 PASS, yielding \(102/110\approx92.73\%\). Account count increased by 10 in both cases, but control quality differs sharply.

### 4.2. Mover: same identity, permissions may no longer fit

When an employee transfers departments or changes duties, the account typically continues to exist. However, old roles and entitlements must be reviewed under **Role-Based Access Control (RBAC)** and **Attribute-Based Access Control (ABAC)** policies:

1. HRIS or HR management source emits a role-change event.
2. IdP updates attributes, groups, and organizational unit info.
3. IAM compares old permissions against permissions needed for the new role.
4. SCIM/API revokes permissions no longer appropriate and grants newly approved permissions.
5. Target system confirms actual state; check for **Separation of Duties (SoD)** conflicts.

If an employee transfers out of Finance yet their account retains payroll-read permission, the account may be evaluated as **FAIL on entitlements**, even though the employee is still active. Thus, identity count stays unchanged while the valid account ratio can drop when Mover changes are not fully processed.

### 4.3. Leaver: IdP disablement does not guarantee target account revocation

When an employee leaves, the source system emits a Leaver event; the IdP stops centralized login; SCIM/provisioning or APIs send lock/delete requests; and the application must apply the result. Common failures include local accounts bypassing SSO, broken SCIM connectors, still-valid tokens/API keys, or delayed sync.

An account still **enabled on the target system** after the subject loses eligibility is **FAIL**, even when the IdP has already disabled the identity. Once the target account is actually locked, it exits the enabled denominator; the remediation event must still be retained for audit.

For example, suppose 50 Leaver accounts require revocation: 48 are disabled and 2 remain enabled. Those two enabled accounts must be investigated and remediated. **On-time Leaver account revocation rate** is a separate metric whose denominator is accounts **requiring revocation in the period**; do not replace the valid account ratio denominator with 50.

## 5. Collecting data from IdP, SSO, SCIM, and applications

An accurate IAM dashboard needs to verify at least two aspects: **whether the subject still has eligibility** and **what state/permissions the account has in the target application**.

~~~mermaid
flowchart TD
    A[HRIS / partner sources] --> D[Canonical identity store]
    B[Service registry / CMDB] --> D
    C[IdP and identity attributes] --> D
    C --> E[SSO / SCIM / API provisioning]
    E --> F[Target system account inventory]
    D --> G[Account-identity reconciliation]
    F --> G
    H[RBAC / ABAC / access review / approval] --> G
    G --> I[PASS / FAIL / UNKNOWN]
    I --> J[Snapshot-based dashboard]
    I --> K[Investigation, revocation, audit evidence]
~~~

| Source | Data used | Limitations to control |
|---|---|---|
| HRIS, contracts, partner registry | Joiner, Mover, Leaver, valid eligibility | Does not adequately represent NHIs |
| IdP | Identity, attributes, state, groups | Does not guarantee local app accounts are locked |
| SSO | Centralized authentication trail | Does not cover all API keys and local logins |
| SCIM/provisioning | Account grant, change, and revocation requests | Result must be confirmed on the target system |
| Target applications | Account ID, enabled, entitlements, activity time | Multiple accounts may exist for the same identity |
| Service registry/CMDB | Owner, workload, purpose, environment | Missing owner is an NHI governance risk |
| Approvals and access reviews | Evidence that permissions remain authorized | Actual permissions can drift from approved decisions |

**Linking keys:** do not assume email, display name, or username are canonical identifier keys because they can change or be reused. For each account, store **system_id**, **tenant_id**, **account_id**, **canonical_identity_id**, mapping source, and link confidence. For SCIM, the **externalId** field can assist linking if the system implements and manages uniqueness properly.

**Effective timestamps:** a Leaver effective at 17:00 versus an account snapshot taken at 16:50 cannot be evaluated from unsynchronized data as if both were at the same timestamp. Use a common reconciliation timestamp, store timestamps from each source, define acceptable latency, and classify as UNKNOWN when essential data is missing.

## 6. Data model and illustrative SQL

Suppose the organization has two normalized snapshot tables:

- **iam_account_snapshot**: one row per account per day, unique key **(snapshot_date, system_id, tenant_id, account_id)**; includes **in_scope**, **enabled**, **account_kind** (**human**/**service**), **canonical_identity_id**, **responsible_team_id**, **business_approval_valid**, **entitlements_policy_valid**, **review_current**, and **account_not_expired**.
- **iam_identity_snapshot**: one row per canonical identity on the cutoff date, including **canonical_identity_id**, **lifecycle_state**, and **source_verified**.

The following PostgreSQL query computes the count of enabled accounts and accounts with **complete PASS evidence**:

~~~sql
WITH assessed AS (
    SELECT
        a.snapshot_date,
        a.system_id,
        a.tenant_id,
        a.account_id,
        CASE
            WHEN a.canonical_identity_id IS NOT NULL
             AND i.canonical_identity_id IS NOT NULL
             AND i.lifecycle_state = 'active'
             AND i.source_verified IS TRUE
             AND a.account_kind IN ('human', 'service')
             AND (
                 a.account_kind = 'human'
                 OR a.responsible_team_id IS NOT NULL
             )
             AND a.business_approval_valid IS TRUE
             AND a.entitlements_policy_valid IS TRUE
             AND a.review_current IS TRUE
             AND a.account_not_expired IS TRUE
            THEN TRUE
            ELSE FALSE
        END AS verified_valid
    FROM iam_account_snapshot AS a
    LEFT JOIN iam_identity_snapshot AS i
      ON i.snapshot_date = a.snapshot_date
     AND i.canonical_identity_id = a.canonical_identity_id
    WHERE a.snapshot_date = DATE '2026-11-22'
      AND a.in_scope IS TRUE
      AND a.enabled IS TRUE
)
SELECT
    snapshot_date,
    COUNT(*) AS enabled_accounts,
    COUNT(*) FILTER (WHERE verified_valid) AS valid_accounts,
    COUNT(*) FILTER (WHERE NOT verified_valid) AS not_verified_valid,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE verified_valid)
        / NULLIF(COUNT(*), 0),
        2
    ) AS valid_ratio_pct
FROM assessed
GROUP BY snapshot_date;
~~~

**Usage preconditions:** tables must have unique keys and a single-identity mapping per account at a given point in time. If joins duplicate rows, **COUNT(*)** will produce incorrect results. Boolean columns must be evaluated from evidence and organizational policy; never default them to TRUE just to "have complete data." Accounts without evidence are excluded from the numerator as in the query above.

The query intentionally groups **FAIL and UNKNOWN** into the **not_verified_valid** column. A production system needs to store the three-state status alongside distinct reason codes; grouping them in the illustrative query does not permit concluding that all non-PASS accounts are violations. If there are no in-scope enabled accounts, **NULLIF** keeps the ratio as NULL, i.e., N/A.

Detecting duplicate accounts before calculating:

~~~sql
SELECT
    snapshot_date, system_id, tenant_id, account_id,
    COUNT(*) AS duplicate_rows
FROM iam_account_snapshot
GROUP BY snapshot_date, system_id, tenant_id, account_id
HAVING COUNT(*) > 1;
~~~

If results are returned, investigate data ingestion or multi-version records. Do not arbitrarily use DISTINCT to mask source errors. Furthermore, the sample query only describes **standard human/service accounts**; break-glass accounts, specially approved shared accounts, or sensitive NHIs require additional verification rules and should not be coerced to achieve PASS.

## 7. Reading trends and controlling coverage

A 98% ratio does not by itself prove IAM is secure if the remaining 2% are privileged accounts, or if the dashboard only inventories a fraction of applications. Track these concurrently:

| Supporting metric | Role |
|---|---|
| **In-scope enabled account count** | Recognize denominator changes across periods |
| **Absolute FAIL and UNKNOWN counts** | Separate confirmed violations from missing evidence |
| **Complete account–identity mapping rate** | Spot local accounts, orphans, or linking errors |
| **Leaver accounts still enabled past SLA** | Reflect residual access due to delayed revocation |
| **NHIs without owner or recertification** | Govern bots, services, and workloads |
| **Time to remediate FAIL** | Track backlog and operational effectiveness |
| **Application/account inventory coverage rate** | Avoid artificially good ratings from missing data |
| **Out-of-policy privileged permissions, SoD conflicts** | Reflect severity of discrepancies |

Break down metrics by tenant, application, production/test, human/NHI, privilege tier, and unit. When integrating additional legacy systems, the ratio may drop because **more uncontrolled accounts are discovered**, not necessarily because new processes became worse. Publishing scope changes alongside results enables fair comparisons.

Alert thresholds must be based on each application's criticality, revocation SLA, risk policy, and detection history. There is no universal mandatory 95% or 99% threshold for every organization. An active Leaver admin account must be prioritized for investigation even if the overall ratio drops very little.

## 8. Handling FAIL/UNKNOWN accounts and retaining audit trails

For a flagged account, the handling workflow should go through these steps:

1. **Verify data:** re-read account state at the target application, cutoff time, identity source, permissions, and exceptions.
2. **Classify:** determine FAIL vs. UNKNOWN, access level, privilege status, production impact, and applicable SLA.
3. **Select action:** revoke Leaver account; remove excess permissions after Mover; add owner for valid services; investigate local/orphan accounts; fix SCIM errors.
4. **Execute with controls:** service accounts may require credential rotation and integration replacement before locking; high-risk accounts must prioritize reducing actual access capability.
5. **Confirm on target system:** verify account state, associated tokens/API keys, or sessions per system capability; successfully sending a disable command **is not enough**.
6. **Retain evidence:** account/identity IDs, failure code, source, timestamp, accountable person, action taken, exception approval, confirmation result, and closure timestamp.

Example audit record:

| Field | Illustrative value |
|---|---|
| Account | **crm/prod/acc-0412** |
| Identity | **employee-247** |
| Finding | **FAIL: LEAVER_STILL_ENABLED** |
| Source | HRIS indicates departed, CRM snapshot still enabled |
| Action | Disabled in CRM, revoked still-valid access capabilities |
| Confirmation | CRM readback disabled; logs and approver saved |
| Tracking | Remediation owner, deadline, and incident ID |

It is precisely the ability to drill down from the aggregate number **to each account, evaluation basis, and remediation status** that makes IAM metrics useful in audits. Retain records of disabled or deleted accounts per evidence retention policy; never delete audit trails just to improve ratios.

## 9. Common mistakes

1. **Using total identities as the denominator:** one identity can have multiple accounts, distorting the unit of measurement.
2. **Assuming enabled means valid:** does not yet prove eligibility, owner, purpose, approval, and permissions.
3. **Treating long login inactivity as automatic FAIL:** inactivity is a review signal; scheduled services or standby accounts can be valid.
4. **Reading only IdP status:** can miss local logins, API keys, and accounts in applications not integrated with SSO/SCIM.
5. **Treating NHIs without HRIS records as orphan accounts:** service identities require a dedicated registry and service owner.
6. **Counting UNKNOWN as PASS:** missing data cannot verify that access remains authorized.
7. **Failing to control duplicate data and snapshot timestamps:** miscalculates the denominator or creates artificial fluctuations.
8. **Looking only at the overall percentage:** misses critical applications, privileged access, actual FAIL counts, and source coverage.
9. **Not retaining revocation evidence:** cannot prove the issue was resolved at the target application.
10. **Changing policies between periods while comparing directly:** the ratios no longer share the same definition.

## 10. Self-check scenarios

**Question 1.** There are 400 in-scope enabled accounts: 350 PASS, 30 FAIL, 20 UNKNOWN. What is the valid account ratio? **Answer:** 350/400 × 100% = **87.5%**; FAIL 7.5%, UNKNOWN 5%.

**Question 2.** An employee has left; the IdP disabled the identity, but a local ERP account remains enabled. Is the ERP account valid? **Answer:** **No**; the subject lost eligibility and the target account has not been revoked. It must be handled directly in the ERP.

**Question 3.** A service account has no HRIS record, but has a service identity, owner, approval, expiration, and appropriate permissions. Can it PASS? **Answer:** **Yes**, if it meets the applicable NHI policy and has evidence.

**Question 4.** A Mover employee keeps the same account but retains permissions from the previous department. Can the identity count stay unchanged while the valid account ratio decreases? **Answer:** **Yes**; inappropriate permissions cause the account to FAIL.

**Question 5.** After inventorying additional legacy applications, the valid ratio drops sharply. Can you conclude that IAM has weakened? **Answer:** **Not yet.** Examine coverage changes, actual FAIL/UNKNOWN counts, severity, and remediation progress.

## Key takeaways

To measure the **valid account ratio**, standardize **which accounts are in the denominator, PASS conditions, counting keys, snapshot timestamps, and data coverage**. Under the valid enabled account definition, only accounts with complete evidence of identity, eligibility, owner, purpose, approval, and permissions are counted in the numerator. Track FAIL/UNKNOWN separately, reconcile IdP–SSO–SCIM with actual accounts at target applications, and link findings to **Joiner–Mover–Leaver** events, **RBAC/ABAC**, service accounts, and audits to reduce residual access.
