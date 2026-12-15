# Reconciliation Reporting in IAM Identity Lifecycle Management

An employee leaves the organization, HR records status `TERMINATED`, and IAM sends an account deactivation request to a SaaS application. On the admin dashboard, the request shows "succeeded." Yet when checking the application directly, the account remains active because the connector only accepted the request without applying it. If the organization merely tallies commands sent, the report will depict a completed Leaver while **residual access** persists.

A **reconciliation report** is the structured output of **comparing desired IAM state against actual state at target systems**, recording discrepancies, assessing risk levels, assigning remediation, and storing verification evidence. Reporting is not just about counting accounts: it is the mechanism proving **Joiner–Mover–Leaver (JML)** changes actually took effect.

This lesson explains how to design, read, and use reconciliation reports in **Identity and Access Management (IAM)**, connecting HR sources, **IdP, SSO, SCIM, RBAC/ABAC**, privileged accounts, service accounts, and audit processes. The focus is on **report content and quality**: scope, evidence, reconciliation statuses, metrics, and follow-up actions.

## 1. What Are Reconciliation and a Reconciliation Report?

**Account reconciliation** is the activity of collecting information from sources and target systems, comparing existing accounts or access permissions against policy-authorized states, and detecting discrepancies.

A **reconciliation report** is a document, table, or dashboard showing:

1. **Inspection scope:** systems, identity types, and time ranges reconciled.
2. **Target state:** which accounts and entitlements *should* exist per authoritative sources and policy.
3. **Observed state:** which accounts and entitlements *are currently* recognized by target systems.
4. **Discrepancies:** missing, extra, status-mismatched, attribute-mismatched, or inappropriate permissions.
5. **Evidence confidence:** data sources, capture timestamps, coverage limits, and unverified areas.
6. **Risk and priority:** which discrepancies require immediate action, especially privileged rights and Leavers.
7. **Handling outcomes:** owners, tasks, completion deadlines, post-remediation verification, and closure statuses.

Reports may run on schedule, on events, or on audit request. Yet a daily exported CSV **is not automatically reliable reconciliation** if data is incomplete, identities are mis-joined, or discrepancy verification is missing.

### 1.1. Comparing Three State Types

| State type | Question | Example |
|---|---|---|
| **Desired state** | Per authoritative sources and policy, what state *must* the account/permission be in? | Departed employee no longer has CRM access. |
| **Requested/applied state** | Which operations did IAM send or the target accept? | Connector sent `active=false` and received success response. |
| **Observed/actual state** | What does the target system *actually record and allow*? | CRM still records account active and allows direct login. |

The key distinction: **successfully sending a revocation request does not mean revocation succeeded**. Good reports require **readback**—querying state again after changes within the target system's observability limits.

### 1.2. How Does Account Reconciliation Differ from Access Review?

- **Reconciliation:** compares target/desired data/state against observed data/state, catching technical and governance drift.
- **Access review/certification:** authorized reviewers assess the business need of granted access; may mandate revocation even with zero technical drift.
- **Provisioning/deprovisioning:** operations creating, updating, disabling, or deleting accounts/permissions.
- **Audit:** preserving and reviewing evidence of who decided, what happened, and outcomes.

These activities relate without replacing one another. For instance, a role provisioned exactly as approved can become unnecessary months later; access review catches the changing need, IAM updates desired state, and reconciliation verifies the app applied the change.

## 2. Why Are Reconciliation Reports Critical in JML?

Each lifecycle stage generates distinct risks.

| Stage | Typical target state | What the report must detect |
|---|---|---|
| **Joiner** | Valid accounts created in right places, on time, least privilege. | Required accounts uncreated, wrong principal created, excess access, duplicate accounts. |
| **Mover** | New attributes/roles applied; unjustified old rights revoked. | Department changed yet old groups remain, direct grants unremoved, SoD conflicts. |
| **Leaver** | Logins and personal access blocked at effective time; accounts handled per retention. | Account still active, out-of-policy sessions/tokens, admin roles left, failed revocation tasks. |
| **Workload lifecycle** | Service principals exist only when workloads are valid and owned. | Orphan machine accounts, stale credentials, obsolete cloud permissions. |
| **Access review** | Decisions to retain/revoke access enforced. | Permissions flagged for revocation by reviewer yet unremoved at target. |

Common theme: **the goal is not a pretty report, but narrowing the gap between policy and effective access**. Reconciliation must surface discrepancies, assign actions, and verify post-remediation.

### 2.1. Simple Leaver Example

```text
HRIS:
  identity = person-1045
  employmentStatus = TERMINATED
  effectiveAt = 2026-12-01T17:00:00+07:00

IAM:
  target = crm-saas
  expectedAccountState = DISABLED
  requestedOperation = DISABLE_ACCOUNT

CRM readback at 17:08:
  accountId = crm-user-218
  actualAccountState = ACTIVE

Reconciliation:
  findingType = LEAVER_ACTIVE_ACCOUNT
  result = MISMATCH
  severity = CRITICAL (per illustrative policy)
  action = Inspect connector and block access at CRM
```

This record is far more meaningful than "request completed," because it exposes the **remaining access path**, target system, and required action.

## 3. Scope of a Reconciliation Report

Before computing any metric, define **what is being reconciled**.

### 3.1. Layers to Monitor

| Layer | Inspection target | Discrepancy example |
|---|---|---|
| **Identity** | Identities in registry and authoritative sources. | Identity lacks source record; two records for one person. |
| **Account** | Accounts at IdP, SaaS, internal apps, cloud. | Target account unlinked to identity; Leaver remains active. |
| **Attribute** | Department, manager, status, contract type, expiry date. | Effective HRIS Mover yet IdP keeps old department. |
| **Group / role** | Memberships, direct roles, and inherited roles. | Employee remains in former department group. |
| **Entitlement** | Actions/resources a principal can access. | Direct grant exceeding target permission set. |
| **Privileged access** | Admin roles, PAM/PIM eligible/active, JIT access. | User moved off ops yet can still activate admin. |
| **Credential/session** | Secrets, keys, certificates, and sessions where observable. | Personal SSH key remains valid after Leaver. |
| **Non-human identity** | Service accounts, workload identities, bots, pipeline principals. | Machine account lacks a valid owner or workload. |

Not every connector observes every layer fully. Reports must declare **reconciliation depth**: account-only, account + groups, or including effective access, sessions, and credentials. If a report only has SCIM `User.active`, it cannot claim all tokens or internal admin rights were checked.

### 3.2. System and Subject Scope

Explicitly document:

- Which systems/tenants/projects/regions are in the reporting period.
- Account scope: employees, contractors, guests, service principals, bots, separate admins.
- Which permission groups/roles are deemed sensitive.
- Which lifecycle states are covered.
- Which sources are unintegrated and why they could not be collected.
- Which systems only support manual checks.

**No data** is a state that must be disclosed, never proof of "zero discrepancies."

## 4. Data Sources and Authoritative Sources

Reconciliation reports typically merge data from multiple places:

| Source | Data provided | Role in reconciliation |
|---|---|---|
| **HRIS / contractor systems** | Employment status, effective dates, department, manager, sponsor. | Source of truth for HR relationships per policy. |
| **Identity registry / IGA** | Subject ID, account mapping, target access, exceptions, approvals. | Computes desired state and governs actions. |
| **IdP / directory** | Accounts, attributes, groups, auth state. | Partial observed state and access grant path. |
| **SCIM / app APIs** | `User`/`Group`, account status, connector-supported permission data. | Evidence at target. |
| **Cloud IAM / PAM / PIM** | Role assignments, direct grants, eligible/active privileges. | Catches privileges outside typical group sources. |
| **Secrets manager / PKI / gateway** | Key/certificate metadata, owner, expiry, status if available. | Assesses technical permissions and credentials. |
| **Service catalog / CI/CD** | Valid workloads, environments, owners, deployment states. | Lifecycle source for machine identities. |
| **Audit / tickets / workflows** | Requests, approvals, operations, handling results. | Explains discrepancy origins and proves remediation. |

**Authoritative sources depend on each attribute.** HRIS can confirm an employee's department yet does not know a direct database admin grant. Conversely, a database can report actual roles yet must not decide a user's HR employment status.

### 4.1. Minimum Input Data Model

Reports can normalize inputs into datasets:

1. **Identity snapshot:** `subjectId`, subject type, status, effective time, source version.
2. **Account inventory:** `targetSystem`, `targetAccountId`, mapping to subject, status, observation time.
3. **Desired entitlements:** valid roles/permissions/resources per policy and exceptions.
4. **Actual entitlements:** actual roles/permissions/resources, plus grant paths if available.
5. **Evidence metadata:** query source, run ID, snapshot time, completeness, errors.
6. **Workflow state:** submitted requests, connector outcomes, remediation/review status.

Some apps lack role exports or cannot read sessions. Reports must then separate **account verified** from **permissions unverified**, instead of labeling the whole subject compliant.

### 4.2. Mapping Identities to Accounts

Reports are valuable only when joined accurately:

```text
subjectId: person-1045
  ├── IdP account id: idp-018
  ├── CRM account id: crm-218
  ├── Cloud principal id: cloud-a91
  └── Admin account id: admin-1045
```

Do not auto-join by **name or email** without verification rules: two people can share names, emails can change or be reused, and service accounts can share employee-like names. Store ID namespaces, mapping sources, and link confidence. If mapping is ambiguous, the report must emit a **finding needing verification**, never pick an account and delete it.

## 5. Desired State vs. Actual State Comparison Models

### 5.1. Account Existence/Status Reporting

An initial check matrix:

| Desired account | Observed account | Preliminary interpretation |
|---|---|---|
| Required, ACTIVE | Present, ACTIVE | Account status likely matches; check permissions separately. |
| Required, ACTIVE | Not found | Missing account or collection/mapping error. |
| Must be DISABLED | Present, ACTIVE | Critical discrepancy if subject lost access. |
| Must be DISABLED | Present, DISABLED | Account-level match; does not prove tokens/sessions stopped. |
| Must not remain per delete policy | Present | Residual account or legal hold/exception needing verification. |
| No valid subject/owner | Present | Orphan/unmanaged candidate; verify before acting. |
| Required | Unable to collect target | **`UNKNOWN`**, never treat as certain match or missing. |

### 5.2. Entitlement Reporting

Let \(D\) be the target permission set and \(A\) be the observed permission set within **the same scope, timestamp, and permission identifier schema**. Conceptually:

\[
\text{Missing grants}=D\setminus A
\]

\[
\text{Unexpected grants}=A\setminus D
\]

\[
\text{Matched grants}=D\cap A
\]

However, **effective access** can arise from multiple paths: direct groups, nested groups, direct roles, attribute-based policies, or time conditions. Thus, set subtraction holds only when normalization aligns identical permission semantics.

For instance, a `reports.read` permission stays valid through a second group after the primary group is removed. A **membership reconciliation** report might mark "group removal succeeded," yet an **effective-permission reconciliation** report must still flag that access remains.

### 5.3. Three-State Rule: Match, Mismatch, Unknown

A common reporting flaw is turning query failures into security conclusions.

- **MATCH / COMPLIANT:** sufficient evidence proves the reconciliation check passes within defined scope.
- **MISMATCH / DRIFT:** valid evidence of divergence between desired and actual state.
- **UNKNOWN / INCOMPLETE:** insufficient evidence, e.g., connector failure, API lacking read rights, or overly stale snapshot.

A mature report also tracks **`NOT_APPLICABLE`** when a rule does not apply, without adding it to the audit denominator as a matched record if doing so skews rates.

## 6. Finding Types in Reports

To make findings actionable, each discrepancy needs a **clear type**.

| Finding type | Signal | Typical priority |
|---|---|---|
| `LEAVER_ACTIVE_ACCOUNT` | Subject ended relationship yet target remains active. | High, depending on system and access paths. |
| `RESIDUAL_PRIVILEGED_ACCESS` | Admin/PAM/JIT rights remain without authority. | Very high on sensitive systems. |
| `ORPHAN_ACCOUNT` | Account lacks valid identity or owner. | Needs early verification, avoid accidental deletion. |
| `MISSING_REQUIRED_ACCOUNT` | Eligible Joiner not provisioned needed account. | Impacts onboarding/work readiness. |
| `EXCESS_ENTITLEMENT` | Actual permissions outside target permission set. | Depends on scope and sensitivity. |
| `MISSING_ENTITLEMENT` | Required permission not yet granted. | Operational impact; do not bypass approvals. |
| `STALE_ATTRIBUTE` | Department/manager/status at target lags authoritative source. | Depends on attribute's impact on access. |
| `ROLE_OR_GROUP_DRIFT` | Membership or role assignment differs from target state. | Escalate if leading to privilege elevation. |
| `UNVERIFIED_REVOCATION` | Revoke request sent yet lacks verification evidence. | Monitor SLA and risk. |
| `ACCOUNT_DUPLICATE_CANDIDATE` | Multiple accounts likely belong to one identity. | Verify mapping before merging/deleting. |
| `UNOWNED_SERVICE_PRINCIPAL` | Machine identity exists yet lacks valid owner. | High if holding sensitive credentials/rights. |
| `DATA_COLLECTION_FAILED` | Unable to read target or insufficient scope. | Prioritize fixing coverage; do not mark compliant. |

Finding names above are an **illustrative classification**, not a mandatory standard code set. Enterprises can add findings for SoD, contractor expiry, aging credentials, and self-elevation paths.

## 7. What Sections Should a Report Have?

A useful report lets executives, IAM operations, and auditors find what they need without manually stitching systems together.

### 7.1. Executive Summary

The summary should answer:

- Audit period and scope: e.g., 01/12 snapshot across 4 production apps.
- How many accounts/identities were reconciled and how many systems collected successfully?
- Finding counts **by severity and type**, not merely grand totals.
- How many Leaver/privileged cases have residual access paths?
- Were any targets **uncollectable** or backed by overly stale evidence?
- Resolved, open, and overdue discrepancies.
- Top risks, owners, and decisions needing support.

Never show a green "100% synced" badge if the most sensitive system returned no data. Evidence quality is part of the result.

### 7.2. Coverage and Evidence Sources

This section records:

- List of apps/tenants configured in scope.
- Connectors/APIs run and their corresponding read permissions.
- Per-source snapshot timestamps and aggregation time.
- Targets returning errors or partial data only.
- Percentage of accounts with reliable identity mappings.
- Permission inspection depth: account state, groups, roles, direct grants, sessions, tokens, etc.
- Assumptions that might create false positives/false negatives.

### 7.3. Detailed Findings Table

Columns should suffice to open tickets and verify:

| Column | Meaning |
|---|---|
| `findingId` | Persistent finding ID across runs. |
| `runId` | Period/snapshot and rule version that generated the finding. |
| `subjectId` | Reconciled identity, if mapping confidence is sufficient. |
| `targetSystem`, `accountId` | Path to the account/resource at the target system. |
| `findingType` | Normalized discrepancy type. |
| `desiredState`, `observedState` | Target and actual values within the same comparison scope. |
| `evidenceAsOf` | When target data was observed. |
| `severity`, `reason` | Priority and evaluation rationale. |
| `owner`, `dueAt` | Accountable team and remediation deadline. |
| `remediationStatus` | Open, in progress, awaiting verification, closed, etc. |
| `exceptionId` | Approved exception if any. |
| `verificationEvidence` | Reference to readback or test evidence. |

### 7.4. Remediation and Governance Decisions

A dedicated section must capture:

- Resolved items and readback outcomes.
- In-progress items, assignees, and timelines.
- Approved exceptions with rationale, scope, and expiry date.
- Discrepancies unconfirmed due to missing data.
- Findings dismissed after investigation due to wrong mappings or inapplicable rules, with justification.

Never "beautify" metrics by deleting findings from history; preserve finding lifecycles for traceability.

## 8. Account Reconciliation Report Example

Suppose an organization runs reconciliation at **18:00 on 2026-12-01** across several target accounts.

### 8.1. Simple Snapshot

| Subject / target | Desired | Observed | Finding | Notes |
|---|---|---|---|---|
| Lan / CRM | DISABLED | ACTIVE | `LEAVER_ACTIVE_ACCOUNT` | Lan is a Leaver; target needs blocking. |
| Binh / Finance SaaS | ACTIVE + reader role | ACTIVE + reader role | MATCH | Matches observed account and role only. |
| Minh / Ticket SaaS | No support role | Still holds support role | `EXCESS_ENTITLEMENT` | Minh transferred departments. |
| Service `invoice-sync` / Cloud IAM | ACTIVE + valid owner | ACTIVE, missing owner | `UNOWNED_SERVICE_PRINCIPAL` | Verify ownership; do not rush deletion. |
| An / Analytics | ACTIVE + viewer role | Unable to read API | `DATA_COLLECTION_FAILED` | `UNKNOWN`; cannot conclude missing. |

Rows illustrate **simulated scenarios**; a real report also requires target IDs, source timestamps, evidence, sensitivity, and assignees.

### 8.2. Reading the Results Properly

Among the 5 example rows:

- **3 confirmed discrepancy findings** (Lan, Minh, service), with differing types and risks.
- **1 matched case** across checked fields (Binh).
- **1 `UNKNOWN` case** due to data collection failure (An).

Computing a match rate solely over rows with complete evidence yields **1/4 = 25%** in this sample. Yet this is **not** an enterprise-wide IAM compliance rate: the sample is tiny, check types differ, and one target is unobserved. Real reports must state **denominator and scope**; better yet, separate account-level and entitlement-level checks.

### 8.3. Sample JSON for One Finding

```json
{
  "findingId": "rec-2026-12-01-0042",
  "runId": "iam-rec-prod-20261201",
  "subjectId": "person-lan",
  "targetSystem": "crm-saas",
  "targetAccountId": "crm-user-218",
  "findingType": "LEAVER_ACTIVE_ACCOUNT",
  "desired": {
    "accountState": "DISABLED",
    "effectiveAt": "2026-12-01T17:00:00+07:00"
  },
  "observed": {
    "accountState": "ACTIVE",
    "observedAt": "2026-12-01T18:00:00+07:00"
  },
  "assessment": {
    "result": "MISMATCH",
    "severity": "CRITICAL",
    "policyVersion": "iam-policy-v7"
  },
  "remediation": {
    "ownerTeam": "iam-operations",
    "status": "OPEN",
    "dueAt": "2026-12-01T18:15:00+07:00"
  },
  "evidenceRef": "evidence/rec-2026-12-01-0042"
}
```

This is an **illustrative schema**, not a mandatory SIEM, IdP, or IGA tool format. The `CRITICAL` severity and deadline in the example reflect **hypothetical policy**, not a standard SLA.

### 8.4. Sample Executive/Operator Summary

```text
RECONCILIATION RUN: iam-rec-prod-20261201
Window / snapshot: 2026-12-01 18:00 +07:00
In-scope systems: CRM, Finance SaaS, Ticket SaaS, Cloud IAM, Analytics

Checked examples:
  MATCH:                 1
  CONFIRMED MISMATCH:    3
  UNKNOWN:               1

Critical actions:
  - Block CRM account still ACTIVE for Leaver
  - Remove Support role no longer valid after Mover
  - Verify owner of service principal

Coverage issue:
  - Analytics API did not return complete data

Note: the values above are illustrative data only, not
reflecting the state of any real system or specific enterprise.
```

## 9. Metrics and Formulas in Reports

Good metrics have **clear denominator definitions**, account for missing data, and separate layered permissions.

| Metric | Formula / perspective | Meaning |
|---|---|---|
| **Account match rate** | MATCH account checks / account checks with complete verification results. | Account status conformance within observed scope. |
| **Unverified coverage** | `UNKNOWN` checks / total planned checks. | Scale of inconclusive blind spots. |
| **Target collection coverage** | Targets with complete snapshots / total in-scope targets. | Collection reach. |
| **Identity correlation coverage** | Accounts reliably mapped to identities / fully observed accounts. | Level of identity-link governance. |
| **Residual access count** | Invalid permissions/accounts still in effect. | Unhandled Leaver/Mover exposure. |
| **Privileged drift count** | Confirmed privileged discrepancies. | Catches high-risk permissions. |
| **Mean time to verify** | Time from event/request to passing readback; split by event type. | Verification efficiency. |
| **Overdue finding count** | `OPEN` findings past remediation SLA. | Backlog carrying active risk. |
| **Repeat finding rate** | Percentage of discrepancies reappearing after being marked resolved. | Remediation and automation quality. |
| **Approved exception age** | Age and count of active or overdue exceptions. | Prevents exceptions from becoming permanent residual access. |

### 9.1. Disclosures Required Alongside KPIs

For example, *account match rate* should only be computed across checks where both desired and observed states have full evidence. Yet **`UNKNOWN` must be displayed simultaneously**: a 100% match rate across 10% observable data can be deeply misleading.

Timestamps to separate:

- **Event effective time:** when access should change in business terms.
- **Event received time:** when IAM received the event.
- **Action submitted time:** when the command was sent to the target.
- **Target observed time:** when state was read back.
- **Verified remediation time:** when sufficient evidence confirms the discrepancy is fixed.

If systems have legitimate sync lag, reports should state the **policy grace period** and avoid mixing it with remediation deadlines for sensitive rights.

### 9.2. Avoiding Bad Denominators

Do not add one account-level match, one entitlement-level match, and one access-review certification as three equivalent items. Stratify by tier:

1. **Identity/account scope:** right account and right status?
2. **Assignment scope:** right roles/groups/entitlements granted?
3. **Effective access scope:** which actions can the principal still actually perform?
4. **Credential/session scope:** is there evidence of live access paths?

Indicators must be computed and interpreted **within the same tier and scope**, or follow a published aggregation method.

## 10. Severity Assessment and Remediation Prioritization

A finding can affect **security**, **productivity**, **compliance**, or **data quality**.

Assessment factors:

- **Lifecycle state:** Leaver, Mover, Joiner, temporary account, workload.
- **Privilege level:** admin, secrets, transaction approval rights, sensitive data read rights.
- **Resource scope:** small group, entire tenant, or production.
- **Actual exploitability:** active account, live session, long-lived token, or purely theoretical access.
- **Drift duration:** how long it has existed past effective time?
- **Remediability:** directly blockable or requires manual intervention?
- **Evidence confidence:** direct target confirmation or suspected mapping?
- **Compensating controls:** already blocked at gateway, MFA, or another policy?

For instance, a Leaver holding a **direct production admin grant** normally outranks a Joiner missing read access to documentation. Still, reports should not assign severity strictly by finding name without inspecting access paths and context.

### 10.1. A Discrepancy Is an Action Item, Not Automatically a Security Breach

Finding an extra account does not prove unauthorized use occurred. **Revoke/control access** and, if anomalies appear, investigate relevant logs. Reports should separate:

- **Observation:** state read from target.
- **Policy mismatch:** difference from desired state.
- **Risk assessment:** potential impact.
- **Incident conclusion:** investigative finding, if any, backed by other evidence.

Avoid phrasing like "compromised" or "data breached" solely from an unremoved role.

## 11. Report Generation and Publication Process

A workflow can follow these steps.

### Step 1 — Lock Scope and Reconciliation Period

Select targets/tenants, subject types, and inspection tier; document snapshot timestamps, SLA criteria, and exception lists.

### Step 2 — Collect Desired State

From HRIS, contractor registries, service catalogs, and IAM/IGA, build desired state by **policy version and effective date**. For special access, factor in approvals, JIT, and unexpired exceptions.

### Step 3 — Collect Observed State

Use IdP APIs, SCIM, cloud IAM, PAM, or other connectors to read observable account states, groups, roles, and actual permissions. Every result must include a timestamp and collection completeness status.

### Step 4 — Link Accounts to Identities

Map via stable IDs. Flag unclear mappings instead of speculatively joining by name/email.

### Step 5 — Normalize Data

Translate statuses and roles into a common reporting vocabulary while keeping references to raw values. For instance, app status `suspended` may map to a disabled account type per internal policy; never assume equivalence if actual login behavior is unclear.

### Step 6 — Compare and Classify

Apply rules per account/resource type, generating `MATCH`/`MISMATCH`/`UNKNOWN`, finding types, evidence, and risk severity.

### Step 7 — Transparently Deduct Valid Exceptions

Approved exceptions with scope, expiry, and policy basis can alter **desired state**. Never strip exceptions entirely from reports; display their counts, review deadlines, and access retained under exceptions.

### Step 8 — Create Findings and Assign Owners

Bind findings to target, identity, root cause, priority, deadline, and owning team. Ensure recurring findings across periods are tracked as **one remediation lifecycle** where appropriate, rather than spawning disconnected daily tickets.

### Step 9 — Remediate and Read Back

Send appropriate grant/revoke commands, investigate wrong data, or manage exceptions. Mark **`VERIFIED`** only upon correctly scoped target evidence.

### Step 10 — Publish Reports by Access Control

Deliver summaries to management, detailed reports to IAM operations, and audit evidence to authorized auditors. Protect sensitive account/group info, admin lists, and HR data.

### 11.1. Workflow Diagram

```mermaid
flowchart TD
    A["HRIS / Service catalog / IAM policy<br/>Desired state"] --> N["Normalize and map identities"]
    B["IdP / SCIM / SaaS / Cloud / PAM<br/>Observed state"] --> N
    N --> C{"Evidence complete and fresh?"}
    C -->|"No"| U["UNKNOWN: coverage gap / collection error"]
    C -->|"Yes"| D["Compare desired - actual"]
    D --> E{"Match?"}
    E -->|"Yes"| M["MATCH + evidence"]
    E -->|"No"| F["Finding + severity + owner"]
    F --> R["Remediation / exception approval"]
    R --> V["Target readback"]
    V --> Z{"Target state achieved?"}
    Z -->|"Yes"| X["VERIFIED/CLOSED + audit"]
    Z -->|"No"| F
    U --> K["Fix collection, mapping, API read rights"]
    K --> B
    M --> P["Report summary + detail + coverage"]
    X --> P
    U --> P
```

The diagram shows logical flow. Upon detecting a **Leaver with privileged access**, access blocking may need immediate execution per policy without waiting for scheduled report publication.

## 12. Reconciliation Across IdP, SSO, and SCIM

### 12.1. IdP: Attributes and Groups Are Not All Permissions

The IdP usually holds accounts, status, and groups. Yet a person may also hold:

- Direct roles in SaaS not synced from IdP groups.
- Local administrative accounts.
- Direct grants in cloud/databases.
- Roles from nested groups not expanded by the report.
- Ability to activate roles via PAM/PIM.
- Active sessions or tokens.

Thus, reports pulling only IdP data should state **IdP-level reconciliation**, never claim "all access revoked."

### 12.2. SSO: Federated Login Differs from App Session State

**Single Sign-On (SSO)** via SAML/OIDC passes authentication info and claims to apps. Updating `employmentStatus` at the IdP or locking SSO normally affects **new sign-ins**, yet does not automatically terminate all open sessions.

Reports should separate:

- Does the IdP allow or block login?
- Does the target app still have an active account?
- If sessions/tokens are readable, do active paths remain?
- Does the app have local logins or API credentials independent of SSO?

Absence of session data means **unverified at the session layer**, not proof sessions were revoked.

### 12.3. SCIM: Distinguishing User Status from Effective Access

**SCIM** standardizes managing objects like `User` and `Group` on supported systems. Reports can use GET/List to inspect accounts or memberships after provisioning actions.

For example:

- Desired: `active=false` for Leaver's User.
- Observed: SCIM User still `active=true`.
- Finding: account status mismatch needing action.
- After connector update, call readback to verify the new value.

Yet `active=false` **does not mean DELETE User**, and neither proves all tokens, internal roles, or app sessions are blocked. Reports must state this limitation.

### 12.4. RBAC/ABAC Must Look at Actual Permissions

- For **RBAC**, reports should list direct or inherited roles/groups, role-to-action mappings, scopes, and multi-path grants.
- For **ABAC**, reports must check attribute provenance and freshness, policy version, resource/context conditions, and how resource servers evaluate access.

An updated `department=finance` record at the IdP does not prove app ABAC uses the fresh value if tokens hold old claims. ABAC reconciliation may require **testing authorization decisions** across approved contexts or policy engine evidence, not just comparing text fields.

## 13. Inspecting Privileged Access and Service Accounts

### 13.1. Privileged Reconciliation

For administrative access, reports should check at least:

- Admin roles in IdP, cloud, and apps.
- **PAM/PIM eligible and active assignments**.
- Direct grants and rights that can self-grant further rights.
- Access to secrets managers, keys/certificates where inventory data exists.
- Overdue temporary/JIT access.
- Break-glass exceptions and authorized owners.
- Revocation status of Leavers or Movers leaving admin teams.

If an employee has no active admin role yet holds an **eligible role they can activate**, reports reading only active assignments will miss the privilege.

### 13.2. Reconciliation for Machine Identities

Machine identities lack HRIS employee records. Desired state can come from service catalogs, CI/CD systems, workload platforms, or integration contracts.

Questions reports should answer:

- Which app, workload, and environment does this service principal belong to?
- Does the owner team still exist and maintain accountability?
- Is the workload still deployed/valid or decommissioned?
- Do roles and trust policies exceed its purpose?
- Which credentials are nearing expiry or overdue for rotation?
- Are long-unused principals still holding production rights?
- When the engineer who created the service account leaves, were ownership and secrets access handed over?

**Never auto-delete a service account solely because its creator left (Leaver).** An "owner missing" finding must lead to workload verification and ownership transfer or policy-compliant decommissioning.

## 14. Data Freshness, Eventual Consistency, and False Positives

### 14.1. Skewed Snapshot Timestamps Can Create False Drift

Suppose HRIS updates department at 09:00, IdP at 09:02, and the app at 09:05. If a report snapshots HRIS at 09:01 yet snapshots the app at 08:58, comparison may flag drift that does not reflect a valid point-in-time snapshot.

Store **per-source `observedAt`**, reconciliation windows, and acceptable lag. For asynchronous apps, use an observation window long enough for convergence, yet **never apply broad grace periods to privileged Leavers** when policy mandates urgent blocking.

### 14.2. Sources of False Positives

- New events not yet at effective time already factored into desired state.
- Unmapped account ID namespaces; account already exists under another ID.
- App uses `suspended` status while report only understands `disabled`.
- Valid unexpired handover exceptions omitted from desired state.
- Connector reads only one page of results or is API-permission limited.
- Policy/role mapping changes not yet version-synced.
- Target enforces access via nested groups while report reads only direct groups.

### 14.3. Sources of False Negatives

- Report treats `active=false` as all sessions invalidated.
- Checking only IdP groups, missing direct cloud grants.
- Checking only human accounts, skipping service principals and bots.
- App has local logins while inventory tracks only SSO.
- Access via ABAC/stale claims still permits API calls while tokens remain valid.
- Using overly stale timestamps yet marking data compliant.
- Target API returns an empty list due to missing read rights; report interprets it as "no access."

Trustworthy reports must separate **confirmed drift**, **suspected cases**, and **coverage gaps**, never altering results by ignoring hard cases.

## 15. Remediation Workflows and Finding Lifecycles

Findings should never live disconnected from remediation actions. You can design:

| Status | Meaning |
|---|---|
| `OPEN` | Discrepancy or coverage issue identified. |
| `TRIAGED` | Type, risk, and owner verified. |
| `REMEDIATION_PENDING` | Awaiting action, approval, or effective time. |
| `REMEDIATION_APPLIED` | Command applied/target responded, insufficiently verified yet. |
| `PENDING_VERIFICATION` | Awaiting readback or approved convergence window. |
| `VERIFIED_CLOSED` | Target evidence shows desired state meets criteria. |
| `APPROVED_EXCEPTION` | Difference permitted with scope and expiry date. |
| `FALSE_POSITIVE_CLOSED` | Inspection confirmed finding stemmed from wrong rule/mapping. |
| `BLOCKED_OR_ESCALATED` | Unable to remediate on time; requires risk coordination. |

These statuses are a **design pattern**, not requirements of a specific standard. Crucially, **`REMEDIATION_APPLIED` differs from `VERIFIED_CLOSED`**.

### 15.1. Never Auto-Delete Every Account Flagged as Orphan

"Cannot map identity" may happen because:

- Source identity data is missing or connector failed.
- Account is a valid service account needing a team owner.
- Account belongs to a vendor/partner managed by another system.
- Account is genuinely orphaned post-Leaver.
- Account was temporarily created for incident recovery.

Verify before destructive or outage-causing actions. For privileged accounts with unclear owners, apply risk-workflow access restrictions during investigation.

### 15.2. Preventing Discrepancy Recurrence

After removing a role at the target, if the provisioning source still holds the role in desired state, the connector may **re-grant** it on the next sync. Therefore, remediation must check all four:

1. Is the **policy/desired-state source** corrected?
2. Was the **target change operation** applied?
3. Does **readback** confirm actual permissions changed?
4. Does the **next reconciliation run** show the discrepancy staying gone?

A recurring finding may indicate a source-flow design flaw, not just an isolated operational error.

## 16. Technical Design for Repeatable Reporting

### 16.1. Run ID, Fingerprint, and Versioning

Each run needs a `runId`, time window, target set, policy version, and snapshot time. Each finding needs a **stable identifier or fingerprint** based on discrepancy type, target, account, entitlement, and scope.

Example:

```text
Finding identity (conceptual):
  targetSystem + targetAccountId
  + findingType + resourceScope + entitlementId

Run-specific fields:
  runId + observedAt + desiredState
  + actualState + evidenceRef + policyVersion
```

Thus, the same excess grant can be tracked across periods without spawning 30 unrelated tickets, while each period retains independent snapshots for auditing.

### 16.2. Finding Calculation Pseudocode

```text
reconcile(run):
    scope = loadApprovedScope(run)
    desired = loadDesiredState(scope, run.policyVersion)
    observed = collectActualState(scope)

    for target in scope.targets:
        if not observed[target].collectionComplete:
            emitCoverageFinding(target, "UNKNOWN")
            continue

        mappings = resolveIdentityAccountMappings(target)
        for mapping in mappings:
            if mapping.isAmbiguous:
                emitFinding("AMBIGUOUS_IDENTITY_MAPPING")
                continue

            expected = desired.forAccount(mapping)
            actual = observed[target].forAccount(mapping)
            outcome = compareSameSemantics(expected, actual)

            if outcome == MATCH:
                recordMatchWithEvidence()
            else if outcome == MISMATCH:
                openOrUpdateFindingWithOwnerAndEvidence()
            else:
                recordUnknownReason()

    publishSummaryWithCoverageAndLimitations()
```

This is **pseudocode**, not a directly deployable program. Large datasets require pagination, concurrency, retries, rate limits, policy revisions, API read rights, PII protection, and snapshot consistency mechanisms.

### 16.3. Re-Runs Must Not Make Unauthorized Permission Changes

The **reporting** step itself should prefer read-only behavior. If an **auto-remediation** mode exists, strictly separate permissions and trigger conditions:

- Execute only policy-approved actions.
- Never auto-grant sensitive access due to missing or unverified source data.
- Verify account/target ID, source version, and effective time before editing.
- Require proper approvals, idempotency, and change logs.
- Never restore Leaver access simply because another workflow step failed.
- Read back after editing and keep an inspection-needed status if the target is uncertain.

**Reporting detected discrepancies** and **deciding to auto-fix** are two separate responsibilities.

## 17. Security and Privacy of Reconciliation Reports

A detailed report can expose:

- User lists and HR employment statuses.
- Admin accounts, production roles, and sensitive configs.
- Service principals, integration points, and insufficiently controlled targets.
- Relationships among departments, managers, and resource owners.
- Access grant paths, exceptions, and operational weaknesses.

Therefore:

1. **Role-based viewer restrictions:** leadership sees appropriate summaries; IAM operations sees targets and remediation info; auditors access evidence per authority.
2. **Data minimization:** do not export full HRIS profiles, passwords, private keys, tokens, secrets, or ID documents into reports.
3. **Evidence references:** store IDs and secure paths to detailed data instead of duplicating sensitive records everywhere.
4. **Integrity protection:** log who created/edited/closed findings, policies, and data versions.
5. **Retention limits:** reports and exports must have retention windows matching audit and applicable legal requirements.
6. **Email caution:** detailed privilege reports may be unsuitable for broad distribution as uncontrolled attachments.

Do not attach secrets to alert notifications simply so responders see "everything."

## 18. Practice Scenarios

### Scenario A — Leaver Marked Complete Too Early

An employee left. IAM sent `active=false` to an app via SCIM and received HTTP success. The report recorded "all access revoked," yet the app's API tokens remain accepted.

**Question:** Which states is the report confusing? What evidence must be added?

**Hint:** Distinguish requested/applied from observed/effective access. Inspect the target account, permissions, token/session acceptance mechanisms, and state what cannot be observed.

### Scenario B — Empty API Data

A SaaS app returned an empty group list because the connector token lacked scope to read groups. The report marked all accounts as "no remaining access."

**Question:** Which result is more appropriate: MATCH, MISMATCH, or UNKNOWN?

**Hint:** `UNKNOWN` or `DATA_COLLECTION_FAILED`. Fix query scope/permissions and re-reconcile before concluding.

### Scenario C — Mover Retains Direct Permissions

An employee transferred from Support to Finance. IdP removed the Support group; the report compared only IdP groups and marked `MATCH`. CRM still holds direct role `cases.export`.

**Question:** Which inspection layer is the report missing?

**Hint:** Must collect roles/direct grants inside CRM and evaluate effective entitlements, not just IdP membership.

### Scenario D — Orphan Account Is a Valid Workload

The system flagged a cloud principal unlinked to any employee ID and scheduled auto-deletion. In reality, the principal serves nightly backup pipelines yet lacks an owner in the service catalog.

**Question:** How should the finding be handled?

**Hint:** Verify the workload, authoritative source, and authorized owner; evaluate permission/credential scope. Assign a new owner or decommission if unneeded—do not delete solely for lacking an HRIS record.

### Scenario E — Green Report Yet Low Coverage

The dashboard displays "98% accounts matched," yet only 20% of systems were reconciled because remaining connectors failed.

**Question:** Why is 98% misleading? What metrics and info must be added?

**Hint:** Disclose sample size, per-target/risk coverage, `UNKNOWN` counts, and systems missing data. Do not extrapolate to the 80% uninspected systems.

## 19. Reconciliation Report Design Checklist

Before putting a report into production, verify:

1. Is the **purpose** clear: supporting JML, audit, operations, or privileged access detection?
2. Is **scope** documented with systems, tenants, account types, and reconciliation depth?
3. Are **authoritative sources** for HR status, owners, roles, and policies defined per attribute?
4. Does **identity mapping** use stable IDs, namespaces, and ambiguity rules?
5. Is **desired state** computed accurately for effective dates, approved exceptions, and RBAC/ABAC policies?
6. Is **actual state** collected directly from relevant targets with sufficient read permissions?
7. Are **MATCH, MISMATCH, UNKNOWN, and NOT_APPLICABLE** distinguished?
8. Are **snapshot freshness**, source version, policy version, and eventual consistency limits stated?
9. Does finding classification support Leaver, Mover, Joiner, orphan, extra accounts, extra roles, and direct grants?
10. Are **Administrator, PAM/PIM eligible, JIT, and service accounts** covered as feasible?
11. Is **account status** separated from **effective access**, sessions, and credentials?
12. Do **KPIs** state clear denominators and inspection tiers without counting `UNKNOWN` as compliant?
13. Does every finding have an owner, severity, deadline, evidence, and remediation status?
14. Is there a process for **false positives**, wrong mappings, and approved exceptions without erasing history?
15. Is **readback** performed after fixes and closed only when verification criteria pass?
16. Can recurring findings be tracked across subsequent runs?
17. Do auto-remediation tasks have separate privileges, approvals, idempotency, and pre-edit checks?
18. Does the report minimize sensitive data, containing no tokens, passwords, or secrets?
19. Are logs and evidence traceable, integrity-protected, and retained per policy?
20. Are uncollected systems clearly listed as **coverage gaps** with remediation plans?

## Conclusion

**Reconciliation reporting** is the mechanism for verifying and governing discrepancies between **desired IAM state** and **actual account/permission state** across target systems. A good report does more than count provisioned or revoked accounts—it documents **scope, evidence sources, observation timestamps, discrepancy types, risk levels, owners, remediation progress, and readback outcomes**.

In the **Joiner–Mover–Leaver** model, reporting surfaces unprovisioned accounts, old access lingering after role changes, and unblocked access paths when users depart. **IdP, SSO, SCIM, RBAC/ABAC, PAM**, and applications supply distinct data layers; no single layer guarantees all permissions are verified. When an organization publishes both **match rates and unobservable gaps**, drives every finding to evidence-backed closure, and monitors recurring drift, reconciliation becomes a practical control to curb **residual access** and elevate IAM audit quality.
