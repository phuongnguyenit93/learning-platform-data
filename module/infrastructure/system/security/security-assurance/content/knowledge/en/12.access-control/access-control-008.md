# Access recertification: evidence-based re-confirmation of access rights

An employee transfers from operations to data analytics. Production database admin rights should no longer be needed, yet their account still inherits `PROD_DB_ADMIN` through a nested group in the identity system. At quarter-end, the dashboard reads **“100% access reviews completed.”** Upon inspection, the auditor discovers the manager clicked “Approve all,” while the old account can still actually connect to the database.

This scenario highlights a common confusion: **a recorded review decision** does not mean **permissions are right**, and **a requested revocation** does not mean **access ceased to work**. Access control programs must identify all existing rights, route them to authorized reviewers, record justified decisions, execute changes, and verify the final live state.

That activity is called **access recertification**. It is a core governance and operational control in the **Access Control** chapter of `SECURITY_SECURITY_ASSURANCE`. The topic ties directly to building evidence-based security assurance—from risk analysis, security requirements, and security controls to testing, auditing, remediation, and continuous improvement.

> **Core principle:** Organizations must prove not merely that **someone clicked approve**, but that **a specific permission on a specific resource, at a specific point in time**, was decided by the right person and—if marked for removal—**verified revoked on live systems**.

## 1. What is access recertification?

**Access recertification** is a **periodic or change/risk-triggered** process to re-confirm existing access rights of human users and non-human identities (workload/service accounts). Authorized reviewers examine whether permissions still fit job duties, assets, risk levels, and current policies; organizations record decisions, execute adjustments/revocations, and archive evidence.

A complete cycle typically includes:

1. **Define population:** which subjects, permissions, and systems are in scope.
2. **Collect effective access:** what people/subjects can genuinely do, including direct and inherited rights.
3. **Attach context and ownership:** grant rationale, job title, groups, usage history, sensitivity, and resource owners.
4. **Review and attest:** authorized reviewers choose retain, revoke, modify scope, or escalate.
5. **Provisioning/remediation:** IAM, application, or ops teams apply changes.
6. **Verify:** check actual post-change permissions, including paths outside the primary IdP.
7. **Close and improve:** store trails, handle exceptions, findings, residual risk, and reassessment triggers.

This process curbs **privilege creep over time**, uncovers ownerless accounts, duty conflicts, and lingering access after role changes or contract ends. It also supplies governance and audit evidence.

### How does access recertification differ from access review?

In many organizations, *access review*, *access certification*, *entitlement review*, and *access recertification* are used interchangeably. When designing procedures, **define internal terminology** rather than relying solely on vendor tool naming.

| Term | Emphasis | Example |
|---|---|---|
| **Access review** | Examining rights to spot wrong or unneeded access | Manager checks team members’ permissions |
| **Access recertification / certification** | Re-confirming an entitlement set against criteria, authority, and period | Quarterly privileged access campaign with formal decisions and evidence |
| **Initial access approval** | Approving **new** access requests | Owner approves `ORDER_EXPORT` request before granting |
| **Joiner–Mover–Leaver (JML)** | Grant/modify/revoke access as staff join, move, or leave | Revoking `PROD_DB_ADMIN` when employee transfers teams |
| **Continuous access evaluation** | Reacting to events or risk signals near real-time | Invalidating sessions/access when an account is flagged risky |
| **Access testing** | Checking enforcement controls block unauthorized access | API cross-tenant negative test |

**Recertification does not replace JML.** A leaver’s access must never wait until year-end review; JML must trigger revocation within policy timeframes. Conversely, functioning JML does not ensure all inherited or manually granted rights remain justified; recertification catches those drifts.

## 2. Why is recertification needed in security assurance?

Access rights tend to change faster than job descriptions. Identities acquire rights via groups, projects, app roles, cloud accounts, databases, or file shares; some rights do not expire automatically with HR contracts.

Typical risks:

- **Privilege creep:** old rights remain unremoved when users change jobs.
- **Orphaned accounts:** accounts lacking owners or valid links to current staff/apps.
- **Toxic combinations / SoD conflicts:** one subject can both create and self-approve sensitive transactions.
- **Overprivileged workloads:** service accounts, CI runners, or tokens holding excess rights.
- **Cross-tenant access:** roles or ACLs inadvertently exposing out-of-tenant data.
- **Stale temporary access:** emergency/temporary grants persisting past expiry.
- **Unreviewed inherited access:** nested group memberships or app-direct grants absent from IdP reports.
- **Third-party access drift:** ended contractors/partners retaining live credentials and access.

### From risk to a verifiable control

| Element | Example |
|---|---|
| **Risk ID** | `RISK-IAM-08`: subjects retain unneeded production privileges |
| **Security objective** | Confidentiality, integrity, least privilege, and accountability |
| **Security requirement** | `REQ-IAM-08`: sensitive access must have owners, active justification, and periodic re-confirmation per policy |
| **Control** | `CTRL-RECERT-08`: recertification campaign reconciling actual entitlements |
| **Intended effect** | Detect and remove excess rights, shrinking unneeded exposure windows |
| **Evidence** | Permission snapshots, reviewer authority, decisions, revoke tickets, post-check effective access |
| **Residual risk** | Uninventoried rights, reviewers lacking context, post-snapshot grants, or lingering old sessions |

Recertification is primarily a **detective control** uncovering inappropriate existing access; the **revocation, scoping, or adjustment** acts correctively and preventively for subsequent actions. Never treat recertification as a control that automatically blocks every unauthorized request. Authentication, object-level authorization, initial least-privilege provisioning, monitoring, and JML must still operate independently.

## 3. The unit of evaluation is *effective* access

A review has value only if its inputs accurately reflect **who can do what** on **which resource**, through **which grant path**, at **which point in time**.

### 3.1. Co-existing permission layers

| Permission layer | Examples | Why easily missed? |
|---|---|---|
| **Directory/IdP groups** | `ops-admins`, `finance-readers` | Nested groups, app-dependent role mappings |
| **Application-native roles** | `SUPPORT_ADMIN` granted inside SaaS directly | Not synced back to primary IdP |
| **Database privileges** | `SELECT`, `UPDATE`, `DBA`, schema rights | Local accounts/inherited roles |
| **Cloud IAM** | Wildcard roles or workload trust policies | Complex policies, trusts, and effective evaluations |
| **Resource ACLs / sharing** | Files, buckets, projects, reports shared to users/groups | Resource owners share outside standard workflows |
| **Tenant-/object-level rights** | Allowed to view tenant A data, not tenant B | Broad roles fail to express data scope |
| **Privileged access** | PAM, JIT elevation, break-glass | Temporary grants with lingering sessions/tokens |
| **Machine identities** | Service accounts, API keys, workload identities, CI runners | Lack “line managers” like employee accounts |
| **Delegation / impersonation** | Support on-behalf-of or delegated approval rights | Real actor and delegated scope easily confused |
| **Secondary access paths** | Queue consumers, batches, direct backends, export storage | Bypass normal gateways or UIs |

A **direct grant** assigns rights straight to a subject; an **inherited grant** flows through groups/roles/inheritance. When revoking, identify the **granting source**: deleting a direct grant fails if the subject retains identical access via another group.

### 3.2. Entitlement, role, and effective permission

- **Identity:** human/workload identified via an authoritative source.
- **Entitlement:** specific access right, e.g., reading a table, administering servers, or exporting reports.
- **Role:** functional/job grouping of rights; role names do not self-describe all effective rights.
- **Effective access:** actions a subject can truly execute after factoring direct grants, groups, inherited roles, policies, conditions, time, deny rules, and delegation.
- **Access path:** the chain creating access, e.g., `user → group-A → group-B → DB_ROLE_ADMIN`.

**Snapshots showing role names without effective permissions** push reviewers to certify labels they do not understand. If a role named `READ_ONLY` permits updating IAM policies, the role name misleads decision-makers.

### 3.3. Inherited access example

```mermaid
flowchart LR
    U["User: analyst-A"] --> G1["Group: analytics"]
    U --> G2["Group: ops-legacy"]
    G1 --> R1["Role: REPORT_VIEWER"]
    G2 --> G3["Group: prod-db-admins"]
    G3 --> R2["DB role: PROD_DB_ADMIN"]
    R1 --> D1[("Data: reports")]
    R2 --> D2[("Production DB")]
```

The user transferred to analytics yet kept `ops-legacy`; if the campaign queries only `analytics`, `PROD_DB_ADMIN` never appears for review. If a reviewer orders deleting `PROD_DB_ADMIN` as an app role without removing `ops-legacy`, **the database privilege remains active**.

Therefore, reviews should record both **effective entitlements** and **revocable grant paths**. Tools need not calculate effective access perfectly in every case; indeterminable scopes must be flagged as **data gaps** with remediation plans.

## 4. Building an accurate population before launching campaigns

**Population** is the complete set of subject–entitlement pairs in scope for a period. Wrong populations yield 100% completion rates while omitting the highest-risk accounts.

A minimal data row can be expressed as:

```text
AccessGrant = subject ID
            + resource / action
            + scope (tenant, project, environment)
            + granting path
            + owner
            + snapshot time
            + effective status
```

### 4.1. Defining in-scope and out-of-scope

Example production campaign:

| Aspect | Illustrative decision |
|---|---|
| **System scope** | Production databases, cloud IAM, CI/CD deploy, PAM, and sensitive app roles |
| **Identity scope** | Employees, contractors, admin accounts, app/service accounts, vendor access |
| **Entitlement scope** | Admin, sensitive data exports, transaction create/approve, broad PII reads |
| **Timeframe** | Point-in-time snapshot; post-snapshot changes need reconciliation |
| **Data sources** | HR/vendor lifecycle, IdP, IAM, databases, SaaS, PAM, secret/workload inventories |
| **Exclusions** | Allowed only with justification, approver, and clear bounds—e.g., isolated sandbox systems |
| **Population owner** | Control owner and person responsible for connecting source systems |

Never exclude account groups simply because they lack direct line managers. Non-human identities require appropriate **technical, application, or data/system owners**.

### 4.2. Reconciling completeness

To substantiate population reliability:

1. Compare **app/asset inventories** against exported systems; spot unconnected systems.
2. Reconcile active employee/contractor rosters with accounts holding privileges.
3. Reconcile **IdP groups** against local app/database/cloud grants.
4. Resolve nested groups and identify multi-path grants.
5. Reconcile account inventories against PAM, service identities, CI runners, and emergency accounts.
6. Flag duplicate records, ownerless accounts, undescribed roles, and ambiguous `tenantId`s.
7. Record **snapshot timestamps, connector versions, source scopes, record counts, and collection errors**.

An incomplete snapshot does not necessarily invalidate all results, yet **must narrow conclusions** and address missing parts. “100% of records returned by tool” does not equal “100% effective access across all systems.”

### 4.3. Permissions changing mid-campaign

Between snapshot capture and review closure, grants, revocations, or transfers may occur. Unmanaged, decisions rest on stale data.

Specify:

- Snapshot time and reference version per cycle.
- How **delta grants** post-snapshot are captured and reconciled.
- How entitlements removed before reviewer decisions are handled.
- Policy when a reviewer retains access yet the subject later transfers/leaves.
- How final state is re-checked against authoritative sources.
- When to trigger a **mini-review** or mark old results non-representative.

## 5. Classifying access and choosing risk-based cadences

No single recertification interval is universally mandatory across organizations. Cadences follow **asset sensitivity, potential impact, permission churn, obligations, and drift-detection capability**.

| Example group | Characteristics | Organizational options |
|---|---|---|
| **Privileged production access** | Can alter IAM, bulk data, or deploy | Priority cadence—e.g., quarterly and on major changes |
| **Sensitive personal/customer data** | Broad exposure or purpose-violation risk | Cadence set with data owners; verify scope/tenant |
| **Transaction create/approve rights** | Fraud and duty-conflict risk | Review alongside SoD and actual role relations |
| **Service/CI accounts** | Long-lived, may reach secrets/production | Review by app owner, inventory, and workload churn |
| **Temporary/JIT privileges** | Short-term event-driven need | Auto-expiry, post-session reconciliation, high-risk post-review |
| **Low-risk routine access** | Narrow scope, low impact | Longer cycles if risk assessments/policies allow |

Intervals like **quarterly, semi-annual, or annual** are program design examples, **not universal standards**. For immediate-risk rights, periodic reviews never replace blocking requests or immediate revocation upon anomalies.

### Risk factors for prioritization

- **Privilege level:** admin rights, granting to others, policy edits, or secrets access.
- **Data classification:** sensitivity and reachable record volume.
- **Access breadth:** multi-tenant, multi-system, wildcards, `*`/all-resources.
- **Access origin:** manual grants, nested groups, emergency grants, or partners.
- **Staleness:** inactivity duration, past expiry, or job mismatch.
- **Account lifecycle:** role transfers, expiring contracts, orphaned or inactive accounts.
- **Threat signals:** incidents, suspicious logins, credential leaks, audit findings.
- **Segregation of duties:** ability to create and self-approve the same transaction.

**“Unused for 90 days” is not automatic proof of wrong access.** DR/break-glass rights are rarely used yet essential during outages. Require owners to confirm purpose, governance, and compensating controls rather than deciding solely from `lastLogin`.

## 6. Authorized and well-informed reviewers

A campaign fails even with a clean population if routed to reviewers who **do not understand resources** or face **conflicts of interest**.

### 6.1. Who should review what?

| Access type | Context-appropriate reviewer | Watch-outs |
|---|---|---|
| Employee business access | Manager knowing current duties, paired with app/data owners | Managers may not grasp technical permissions |
| Sensitive data access | Data owner or authorized delegate | Must confirm purpose, data level, and tenant |
| Production admin rights | System/Platform owner plus independent approval line if needed | Never let reviewed admins self-certify key rights |
| Service account rights | App/workload owner plus Platform/Security | Need workload usage evidence and permission scope |
| Vendor/partner access | Contract owner + system/data owner | Reconcile contract, expiry, and accountable sponsor |
| Break-glass | Control owner and authorized post-reviewer | Check who used, when, why, and post-use cleanup |

Reviewers must hold **authority** to retain/revoke within scope or know how to escalate to authorized decision-makers. A manager unqualified to evaluate cloud admin access should **escalate**, not blindly click `Approve`.

### 6.2. Information reviewers need to see

A recertification screen should display:

- Subject ID and identity type; department, title, employment status, or workload owner.
- Resource, action, environment, tenant/project, and sensitivity tier.
- Effective permissions and grant paths (direct, group, nested, role, ACL).
- Grant rationale, prior tickets/approvals, and expiry if any.
- Most recent usage timestamp **with source/limitation explanations**.
- SoD conflicts or sensitive privileges.
- Review history, exceptions, and related findings.
- Available reviewer actions and consequences of each choice.

**Role `ADMIN` without effective resource/permission context** is too weak to demand meaningful attestation.

### 6.3. Preventing rubber-stamping and self-attestation

Ways to raise quality:

1. Assign reviewers by asset ownership and risk, not solely HR org charts.
2. Restrict or specially govern **self-approval**.
3. Avoid contextless `Approve all` for high-risk access; bulk actions need controls and clear rationale.
4. Require justification to retain special privileges or abnormally unused rights.
5. Separate reviewers, revocation executors, and verifiers where policy demands.
6. Monitor campaign behavior—e.g., suspiciously short review times, perpetual 100% retention, or overloaded reviewers.
7. Provide clear **escalation** guidance when entitlements are unclear; never let ignorance default to `RETAIN`.

Reviewer sign-off is **one evidence item**, not proof that all retained rights are valid. Validity hinges on **context, authority, and enforceability**.

## 7. End-to-end recertification workflow

```mermaid
flowchart TD
    A["Select scope, risk tier, cadence/trigger"] --> B["Extract effective entitlements from authoritative systems"]
    B --> C["Reconcile population, owners, nested groups, deltas"]
    C --> D["Route reviewers + prepare context"]
    D --> E{"Reviewer decision?"}
    E -- "RETAIN" --> F["Save rationale + check scope/expiry"]
    E -- "REVOKE / MODIFY" --> G["Create revoke or access-change tasks"]
    E -- "ESCALATE / UNKNOWN" --> H["Escalate, clarify, or address gap"]
    H --> D
    G --> I["Execute in IdP/app/DB/IAM/PAM"]
    I --> J["Verify effective access and sessions/tokens"]
    J --> K{"Access changed accurately?"}
    K -- "No" --> L["Finding / owner / handle error"]
    L --> I
    K -- "Yes" --> M["Close remediation with evidence"]
    F --> N["Compile conclusions and residual risk"]
    M --> N
    N --> O["Archive evidence, report, reassessment triggers"]
```

### Step 1 — Campaign design

Record `campaign_id`, systems, assets, risk tier, reviewer pool, review window and decision deadlines, execution SLAs, escalation paths, compiler, and required evidence.

When using GRC/IGA platforms, verify workflow configs and target connectors; never assume tools automatically revoke every permission.

### Step 2 — Snapshot, reconcile, and route

Pull entitlement populations from authoritative sources; reconcile inventories/JML; resolve inheritance; segment privileged/non-human/vendor items; bind owners and reviewers. Ownerless items must **escalate**, never disappear from denominators.

### Step 3 — Review and decision

Common decisions:

| Decision | Meaning | Next step |
|---|---|---|
| **RETAIN** | Access remains needed and fits scope and policy | Save rationale, duration/conditions if required |
| **REVOKE** | No valid basis remains to keep access | Execute revocation and verify effective access |
| **MODIFY** | Needed yet current scope/role/rights are too broad | Shift to fitting least privilege; verify old/new |
| **ESCALATE** | Reviewer lacks authority or data is unclear | Route to authorized person or investigate evidence |
| **EXCEPTION REQUEST** | Cannot fix immediately yet needs risk governance | Risk owner approves per policy; set expiry and mitigations |

`ESCALATE` **is not** implicit approval. `EXCEPTION` **does not make access compliant**. Procedures must define what happens when reviewers miss deadlines: escalation, risk-based temporary suspension, or other **policy-defined** outcomes—avoiding defaulting everything to keep.

### Step 4 — Execute changes at real privilege sources

For each `REVOKE`/`MODIFY`, identify:

- Target systems and **granting paths** to alter.
- Authorized executors/automation.
- Processing state `OPEN` / `IN_PROGRESS` / `APPLIED` / `FAILED`.
- Dependent rights or production jobs that could break, plus fallback plans if needed.
- Valid sessions/tokens/credentials and how to invalidate them appropriately.
- Timestamps and execution command evidence—not just tickets marked `Done`.

For instance, someone holds DB rights via **two groups**. Removing group A while leaving group B fails revocation goals; verify **effective access** after every change.

### Step 5 — Post-remediation verification

This crucially distinguishes *review completion* from *effective recertification*.

Good verification checks:

1. Entitlement is gone from authoritative systems.
2. Inheritance from other groups/roles/ACLs does not re-grant equivalent access.
3. Local accounts, service principals, API keys, and DB roles no longer access out-of-scope targets.
4. Previously issued sessions/tokens/credentials are handled per policy so old sessions do not retain rights.
5. For **MODIFY**, new rights have exact scope and old rights are gone.
6. Confirmation evidence bears timestamps and system names, especially for production.
7. If connectors fail or cannot verify, keep status **`RETEST_PENDING`/`NOT_VERIFIED`**, never auto-close.

Never run unauthorized production access tests in harmful or out-of-bounds ways. Verification may use policy inspection, effective entitlement queries, controlled tests, test accounts, or fitting audit methods.

### Step 6 — Consolidate conclusions and next actions

Campaigns close transparently only when:

- Rights are reviewed and decided by proper authorities.
- `REVOKE`/`MODIFY` items are **verified actually changed**, or tracked open with owners/deadlines.
- `ESCALATE`, missing owners, data gaps, and exceptions are explicitly listed.
- Reports state denominators, sources, periods, rates, and limits—never merging review decisions with revocation effectiveness.
- Risk owners and control owners are informed of residual risk.
- Evidence packages are stored and protected per policy.

## 8. Special cases: privileged access, SoD, and break-glass

### 8.1. Privileged entitlements

Rights able to grant access to others, edit policies, deploy production, or read bulk data need deeper contextual review. Beyond roles, inspect:

- Direct grants and inherited groups, especially wildcards/admins.
- Whether JIT/JEA/PAM applies or standing rights exist.
- Usage times, purposes, approvals, and session records.
- Rights that can **combine** to escalate or bypass controls.
- Backup accounts, local admins, or API credentials acting as bypasses.
- Rights persisting after user transfers or ended contracts.

Reviewers must grasp **which assets are affected**, not just see `Admin` and click keep.

### 8.2. Segregation of Duties (SoD)

Example: an employee holds both `PAYMENT_CREATOR` and `PAYMENT_APPROVER` in one business scope. Each individual right might be legitimate, yet the **combination** violates duty segregation policies.

Recertification should examine **role combinations**, transaction-level constraints, and delegation paths. A UI requiring two signatures can still be bypassed via APIs if the backend omits enforcement. Upon detecting SoD conflicts, decide whether to drop a role, fix workflows, or apply approved compensating controls; keeping both roles without explicit risk governance fails requirements.

### 8.3. Break-glass and emergency access

Emergency rights may go unused for long stretches yet remain vital during primary IdP outages. Recertification must confirm:

- Who owns and who can activate them?
- Qualifying usage rules, authentication, custody, and credential storage?
- Is every use audited, alerted, and post-reviewed?
- Are rights and credentials revoked/rotated post-use per policy?
- Are privileges broader than recovery needs?

Never apply “unused so delete” mechanically. Yet emergency access is no excuse for **total exemption from review**.

## 9. Non-human accounts and third-party access

Access recertification must not stop at HR employee lists. Many incidents originate from **service accounts, API tokens, cloud roles, CI/CD identities, or vendor access**.

### 9.1. Service accounts and workload identities

For workloads, reviewers are typically **application/technical owners**; examine:

| Attribute | Recertification question |
|---|---|
| **Owner** | Is the service active with an accountable owner? |
| **Purpose** | Which job does the account perform? |
| **Permission scope** | Are rights bounded by resource/action/tenant/environment? |
| **Credentials** | Short-lived identity or long-lived secrets? When rotated/revoked? |
| **Trust relationships** | Which workloads may assume roles? Any unintended assume-role paths? |
| **Usage** | Recent usage signals, or DR retention needed? |
| **Lifecycle** | When retiring services, are tokens/roles/secrets revoked? |
| **Deployment paths** | Can untrusted CI runners or branches obtain production access? |

If workloads are retired, revoke identities, secrets, and roles after checking operational impacts. If still active, enforce **least privilege** rather than writing “service account: retain.”

### 9.2. Vendors and third-party accounts

Contractor/partner access must reconcile against **contracts, duties, internal owners, and effective dates**. Risk arises when vendors rotate personnel while local accounts remain active, or permission groups survive project completion.

Workflows should verify internal *sponsors*, approvals, expiries, data scopes, MFA, and disable paths. Vendors cannot be ruled “out of recertification scope” merely because the organization does not run their HR.

## 10. End-to-end example: production access review campaign

Suppose a company runs campaign `CERT-2026-Q4-PRIV` covering:

- `PROD_DB_ADMIN` access for employees and contractors.
- `DATA_EXPORT_ADMIN` role on customer data systems.
- Service accounts with production deploy or secret read rights.
- Break-glass rights needing post-review.

### 10.1. Sample dataset

| Grant ID | Subject | Effective access / granting path | Reviewer | Decision | Required action |
|---|---|---|---|---|---|
| `G-101` | `analyst-A` | `PROD_DB_ADMIN` via `ops-legacy` | DB owner | REVOKE | Remove inherited path, verify DB access |
| `G-102` | `operator-B` | `PROD_DB_ADMIN` per ops role | DB owner | RETAIN | Record need, check scope and policy |
| `G-103` | `service-export` | Read all tenants’ PII | Export service owner | MODIFY | Restrict by resource/tenant, verify |
| `G-104` | `vendor-C` | Production deploy rights | Contract + Platform owner | REVOKE | Check contract, revoke credentials |
| `G-105` | `breakglass-db` | Emergency recovery rights | PAM/DB owner | ESCALATE | Review custody, justification, and post-use |
| `G-106` | `report-viewer-D` | View own-tenant reports | Data owner | RETAIN | Check classification and tenant scope |

Data is **hypothetical**. Reviewers must expand role names into effective rights, justifications, durations, and grant paths. For `G-103`, `MODIFY` must establish new permissions meeting need without opening unrelated tenants.

### 10.2. Example of “revoked” access that persists

Suppose `G-101` is marked for revocation. The IAM team removes `analyst-A`’s direct database role, yet they remain in `ops-legacy`, inheriting privileges via `prod-db-admins`.

```text
Decision: REVOKE G-101
  |
  +--> Ticket: "Role removed"                  [status: APPLIED]
  |
  +--> Effective access via nested group? YES [verification: FAILED]
  |
  +--> Remediation: remove stale group membership
  |
  +--> Recompute effective DB permissions
  |
  +--> Existing sessions/credentials addressed per policy
  |
  +--> Retest: no production DB admin access   [verification: PASS]
```

If the campaign closes at `status: APPLIED`, evidence proves only that an action ran—**not that revocation succeeded**. Track `VERIFIED` separately with evidence.

### 10.3. Computing metrics transparently

Suppose a campaign has **240 verified in-scope grant records**. **220 grants have valid reviewer decisions**, including **34 REVOKE decisions**, yet only **27 revocations are verified effective**.

```text
Decision completion = 220 / 240 = 91.7% (rounded)

Verified revoke completion = 27 / 34 = 79.4% (rounded)

20 grants still lack valid decisions;
7 revoke decisions still lack verified completion evidence.
```

Reporting “91.7% campaign complete” hides the real picture. Classify unfinished items by **risk, owner, deadline, and handling status**, especially if those seven unrevoked grants are high-risk production privileges.

Another useful KPI is **time from revoke decision to effective revocation verification**. Still, avoid blending reviewer lag, connector lag, and lingering-access lag into one number if each root cause requires different fixes.

## 11. Security assurance: Claim – Argument – Evidence

Each recertification cycle should form an **assurance case** rather than just a “Completed” dashboard.

| Element | Example |
|---|---|
| **Claim** | In-scope production privileges were recertified by authorized reviewers, and revocation decisions were verified effective |
| **Argument** | Population reconciled against authoritative sources; reviewers saw effective permissions; decisions traced; revocations executed and confirmed on target systems |
| **Control** | `CTRL-RECERT-08`: risk-based privileged access recertification |
| **Source evidence** | IdP/IAM/DB/PAM snapshots, HR/vendor statuses, group inheritance, app-native entitlements |
| **Decision evidence** | Reviewer assignments, authority mappings, decisions, rationales, timestamps, escalations |
| **Execution evidence** | Provisioning logs, tickets, IAM/group changes, DB permission diffs |
| **Verification evidence** | Effective access comparisons, appropriate tests, session/credential states, retest reports |
| **Assumptions** | Complete inventories, accurate connector scopes, untampered identity sources and metadata |
| **Limitations** | One SaaS lacked a connector; local service identities uncovered; access logs incomplete |
| **Conclusion** | Effective/ineffective/insufficient evidence by period and scope; accompanying residual risk and findings |

**Claims must mirror inspected scope.** If production DB rights were verified yet sensitive SaaS accounts lacked inventories, you cannot claim “enterprise-wide access recertified.”

### Design, implementation, and operating effectiveness

- **Design effectiveness:** does methodology capture effective access, authorized reviewers, and revocation verification?
- **Implementation effectiveness:** are campaigns/workflows/connectors and rules configured right and covering in-scope systems?
- **Operating effectiveness:** within the period, were rights reviewed under proper conditions with valid decisions and timely verified revocations?
- **Remediation effectiveness:** were root causes creating excess rights resolved, rather than deleting one isolated entitlement?

A permission sheet dated today does not prove last quarter’s campaign worked. An IAM connector integration test does not replace evidence that **real permissions were revoked** per decisions.

## 12. Documenting campaigns and evidence in YAML

The structure below is an **illustrative example**, not a default IGA product schema or real audit record:

```yaml
campaign_id: "CERT-2026-Q4-PRIV"
module: "SECURITY_SECURITY_ASSURANCE"
control_id: "CTRL-RECERT-08"
risk_ids: ["RISK-IAM-08"]
status: "IN_PROGRESS"
scope:
  environment: "production"
  resources: ["production-database", "export-service", "ci-cd"]
  subject_types: ["employee", "contractor", "workload"]
  risk_tier: "HIGH"
snapshot:
  captured_at: "<ISO-8601>"
  source_references:
    - "<idp-entitlement-export>"
    - "<db-effective-grants-snapshot>"
    - "<pam-and-service-identity-inventory>"
  reconciliation_result: "PARTIAL"
  known_missing_sources: ["<legacy-saas-connector>"]
grant_reviews:
  - grant_id: "G-101"
    subject_id: "analyst-A"
    resource: "production-database"
    permission: "PROD_DB_ADMIN"
    granting_path: ["ops-legacy", "prod-db-admins"]
    reviewer_id: "<db-owner-id>"
    reviewer_authority_ref: "<reviewer-mapping>"
    decision: "REVOKE"
    decided_at: "<ISO-8601>"
    justification: "No longer required after role change"
    remediation:
      ticket: "<ticket-id>"
      implementation_state: "APPLIED"
      verification_state: "NOT_VERIFIED"
      effective_access_check: "<pending-evidence-reference>"
exceptions:
  - "<approved-exception-or-none>"
open_findings:
  - "<unreviewed-or-unrevoked-grant-id>"
metrics:
  in_scope_grants: 240
  valid_review_decisions: 220
  revoke_decisions: 34
  verified_revocations: 27
assessment:
  conclusion: "INCONCLUSIVE"
  reason: "Incomplete population and pending revocation checks"
owners:
  control_owner: "<identity-team-owner>"
  business_risk_owner: "<authorized-risk-owner>"
  assessor: "<assigned-reviewer>"
next_review: "<date>"
triggers:
  - "Privileged role change or emergency access"
  - "Identity connector failure or new sensitive application"
```

Be sure to retain **snapshots and grant paths** for later reconciliation. Never include passwords, tokens, secrets, or unnecessary personal data inside campaign files. References to raw evidence need proper access controls, retention periods, and integrity protection.

Records should separate `decision: REVOKE`, `implementation_state: APPLIED`, and `verification_state: VERIFIED`. These are three distinct states. A `REVOKE` entry lacking `VERIFIED` must remain an open remediation or uncompleted evidence item.

## 13. Java 17 example: checking consistency of recertification outcomes

On a Java platform, you can build a guardrail catching **metadata inconsistencies** across permission snapshots, reviewer decisions, and post-processing grant states. Guardrails **do not replace IdP/PAM or authorization**, yet prevent reporting campaigns complete while items remain pending.

Suppose grant IDs are stable **within the inspected snapshot**. The function below checks:

- Are decisions present for all in-scope grants?
- Are there duplicate decisions or references to out-of-snapshot grants?
- Is any reviewer self-certifying their own access?
- Have `REVOKE` grants genuinely disappeared from `effectiveGrantIds`?
- Do `RETAIN` decisions include rationales?
- Are `ESCALATE` items mistakenly counted as finished?

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RecertificationChecker {
    private RecertificationChecker() {}

    public enum Choice { RETAIN, REVOKE, ESCALATE }

    public record Grant(
            String id, String subjectId, String resourceId) {}

    public record Decision(
            String grantId, String reviewerId,
            Choice choice, String rationale) {}

    public static List<String> validate(
            List<Grant> snapshot,
            List<Decision> decisions,
            Set<String> effectiveGrantIds) {

        Objects.requireNonNull(snapshot);
        Objects.requireNonNull(decisions);
        Objects.requireNonNull(effectiveGrantIds);

        Map<String, Grant> byId = new HashMap<>();
        List<String> issues = new ArrayList<>();
        for (Grant grant : snapshot) {
            if (byId.putIfAbsent(grant.id(), grant) != null) {
                issues.add("DUPLICATE_SNAPSHOT_GRANT: " + grant.id());
            }
        }

        Map<String, Decision> decisionsByGrant = new HashMap<>();
        for (Decision decision : decisions) {
            Grant grant = byId.get(decision.grantId());
            if (grant == null) {
                issues.add("UNKNOWN_GRANT: " + decision.grantId());
                continue;
            }
            if (decisionsByGrant.putIfAbsent(
                    decision.grantId(), decision) != null) {
                issues.add("DUPLICATE_DECISION: " + decision.grantId());
            }

            if (Objects.equals(
                    grant.subjectId(), decision.reviewerId())) {
                issues.add("SELF_REVIEW: " + grant.id());
            }

            if (decision.choice() == Choice.ESCALATE) {
                issues.add("UNRESOLVED_ESCALATION: " + grant.id());
            } else if (decision.choice() == Choice.RETAIN) {
                if (decision.rationale() == null
                        || decision.rationale().isBlank()) {
                    issues.add("RETAIN_WITHOUT_REASON: " + grant.id());
                }
            } else if (decision.choice() == Choice.REVOKE) {
                if (effectiveGrantIds.contains(grant.id())) {
                    issues.add("REVOKE_NOT_EFFECTIVE: " + grant.id());
                }
            } else {
                issues.add("MISSING_CHOICE: " + grant.id());
            }
        }

        for (Grant grant : snapshot) {
            if (!decisionsByGrant.containsKey(grant.id())) {
                issues.add("UNREVIEWED_GRANT: " + grant.id());
            }
        }
        return issues;
    }
}
```

This snippet has clear assumptions: `snapshot` is a pre-collected input list; `effectiveGrantIds` comes from post-execution reconciliation; inputs contain no null records and grant IDs have stable meaning. Real systems require extra data/format checks. **When duplicate decisions appear, the checker flags them yet keeps evaluating records to surface all issues; duplicates must be resolved before final reporting.**

### JUnit 5: proving the guardrail catches campaign errors

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class RecertificationCheckerTest {
    @Test
    void acceptsReviewedRetainAndVerifiedRevocation() {
        var grants = List.of(
                new RecertificationChecker.Grant(
                        "G-101", "analyst-A", "production-db"),
                new RecertificationChecker.Grant(
                        "G-102", "operator-B", "production-db"));

        var decisions = List.of(
                new RecertificationChecker.Decision(
                        "G-101", "db-owner", 
                        RecertificationChecker.Choice.REVOKE,
                        "Role changed"),
                new RecertificationChecker.Decision(
                        "G-102", "db-owner",
                        RecertificationChecker.Choice.RETAIN,
                        "Required for active on-call operations"));

        var effective = Set.of("G-102"); // G-101 no longer active.

        assertTrue(RecertificationChecker.validate(
                grants, decisions, effective).isEmpty());
    }

    @Test
    void findsUnreviewedAndRevocationNotEffective() {
        var grants = List.of(
                new RecertificationChecker.Grant(
                        "G-101", "analyst-A", "production-db"),
                new RecertificationChecker.Grant(
                        "G-103", "service-export", "customer-data"));

        var decisions = List.of(
                new RecertificationChecker.Decision(
                        "G-101", "db-owner",
                        RecertificationChecker.Choice.REVOKE,
                        "No longer needed"));

        var effective = Set.of("G-101", "G-103");

        var issues = RecertificationChecker.validate(
                grants, decisions, effective);

        assertTrue(issues.contains("REVOKE_NOT_EFFECTIVE: G-101"));
        assertTrue(issues.contains("UNREVIEWED_GRANT: G-103"));
    }

    @Test
    void detectsSelfReviewAndMissingJustification() {
        var grants = List.of(
                new RecertificationChecker.Grant(
                        "G-201", "operator-A", "production-db"));
        var decisions = List.of(
                new RecertificationChecker.Decision(
                        "G-201", "operator-A",
                        RecertificationChecker.Choice.RETAIN, ""));

        var issues = RecertificationChecker.validate(
                grants, decisions, Set.of("G-201"));

        assertTrue(issues.contains("SELF_REVIEW: G-201"));
        assertTrue(issues.contains("RETAIN_WITHOUT_REASON: G-201"));
    }
}
```

**Very important limitation:** whether `effectiveGrantIds` holds accurate IDs still relies on **data from external sources**; this code cannot prove permissions were revoked in live databases, cloud, queues, or sessions. One ID might vanish while equivalent rights persist via **another granting path**. Security assurance requires comparing **real effective permissions**, reviewer authority, scopes, and runtime evidence—not IDs alone. This code illustrates data-quality governance, **not a production-ready access recertification engine**.

## 14. Auditing recertification from an auditor’s perspective

Assurance assessments should distinguish:

| Level | Question | Typical evidence |
|---|---|---|
| **Control design** | Does the process cover critical rights, reviewer authority, revocation, and verification? | Policies, workflow designs, risk-tier matrices, control specs |
| **Implementation** | Do connectors and campaign configs truly pull/push data and enforce design? | IdP/IGA configs, IAM integrations, test samples, source mappings |
| **Operating in period** | Were in-scope permissions consistently reviewed and handled over the period? | Snapshots, decisions, timestamps, approval trails, revoke records |
| **Remediation effectiveness** | Are denied privileges genuinely gone, lacking inherited paths, with recurring flaws tracked? | Effective permission diffs, controlled checks, retests, root-cause actions |

### 14.1. Checking completeness before sampling

If a campaign exports 240 grants, auditors cannot know that is the **full population** until reconciling against inventories and source systems. Hidden local admin accounts or nested groups can severely skew samples.

Document **population extraction methods**, snapshot timestamps, checked sources, count reconciliations, and data exceptions. When sampling, never project population-wide error rates from non-statistical samples.

### 14.2. Inspecting review decisions

Sample checks should verify:

- Did reviewers hold proper authority and differ from the reviewed subject where policy requires?
- Did they receive sufficient context on effective permissions and assets?
- Were decisions timely at review time and consistent with roles/contracts?
- Were there anomalous `RETAIN` choices, bulk approvals, or missing rationales?
- Were SoD-conflicting permissions resolved or backed by valid exceptions?
- Were `ESCALATE` or no-response items mistakenly counted as completed?

### 14.3. Inspecting remediation independently

Select `REVOKE`/`MODIFY` decisions and trace decision → provisioning → post-change effective access. If `REVOKE` lacks evidence that access ceased, record **pending verification** or a finding per criteria—never assume pass.

A screenshot of a ticket marked `Closed` proves administrative handling only; **it is insufficient** if rights persist through other groups or old credentials.

### 14.4. Reviewing exceptions and reporting limitations

An unrevoked privilege due to legacy systems needs an owner, rationale, scope, risk, compensating controls, authorized approver, expiry, and review schedule. **An approved exception does not mean that access is proven appropriate.**

Audit conclusions must state **scope, period, population, sampling method, deviations, limitations, and residual risk**. If only privileged accounts were reviewed, never claim all general employee access across the organization was certified.

## 15. Sample finding: reviewed access yet unrevoked

Suppose the reviewer selected **REVOKE** for `analyst-A`’s `PROD_DB_ADMIN` access, yet 10 days later privileges remain active via a nested group.

| Finding field | Example |
|---|---|
| **Finding ID** | `FND-RECERT-01` |
| **Criteria** | `REQ-IAM-08`: unneeded privileges must be revoked and verified within policy SLAs |
| **Condition** | `REVOKE` decision exists; DB admin rights persist via `ops-legacy → prod-db-admins` |
| **Evidence** | Campaign decision, provisioning ticket, group membership snapshot, effective DB permissions |
| **Risk** | Admin access exceeds need, vulnerable to abuse or exploitation if identity compromised |
| **Root cause to verify** | Revoke workflow targeted direct entitlements only, ignoring nested groups |
| **Owner** | IAM/Identity and Database owners |
| **Remediation** | Remove all invalid grant paths, fix connector/workflow, and scan for similar grants |
| **Verification** | Before/after effective access diff, session/credential checks, nested-group regression test |
| **Residual risk** | Other systems may harbor similar inherited rights not yet reconciled |

Close findings per agreed criteria once **retesting confirms remediation**. Fixing one isolated permission does not fix systemic connector flaws. Consider **broadening the population** to inspect items sharing the same root cause.

If signs indicate unauthorized usage occurred, trigger **Incident Response** per procedure rather than waiting for the next campaign.

## 16. Governance metrics: avoiding misleading “100% reviewed”

| Metric | Definition / formula | Limitations to note |
|---|---|---|
| **Population coverage** | Extracted/reconciled in-scope access / total identifiable in-scope access | Depends on inventories and authoritative sources |
| **Valid decision completion** | Grants with valid decisions / total in-scope grants | Decisions do not mean revocations executed |
| **Revoke execution completion** | Executed revokes / total revoke decisions | `APPLIED` may not end live access |
| **Verified revoke completion** | Revocations verified to remove effective access / total revoke decisions | Must inspect grant paths and credentials/sessions |
| **Overdue high-risk reviews** | High-risk grants unreviewed past deadline | Counts must reflect impact |
| **Orphan/unknown owner count** | Grants/accounts lacking valid owners | Can skew reviewer routing |
| **Privileged access without rationale** | Special privileges kept with inadequate reasoning | Do not assume all are unauthorized |
| **Outstanding SoD conflicts** | Unresolved conflicting privilege pairs | Weigh scope, exceptions, and transaction checks |
| **Remediation verification latency** | Time from decision to verification | May need breakdown by system and risk tier |
| **Repeated finding rate** | Share of issues recurring post-fix | Agree on definitions and observation windows |

**Metrics can look good while programs still fail:** A campaign with 100% valid decisions that **omits cloud root accounts, service identities, or local admins** cannot prove control over all privileges.

Report at least **three separate layers**: population completeness, review decisions, and remediation verification—plus `PENDING`, `ESCALATED`, `EXCEPTION`, and `FAILED` counts. Prioritize by risk rather than optimizing overall completion percentages.

## 17. Embedding continuous recertification in SDLC and operations

Strong programs combine **periodic reviews** with **event-driven reassessment**, because privileges can shift right after a certification cycle.

| Change/trigger | Appropriate action | Evidence |
|---|---|---|
| **Joiner / role transfer / leaver** | Execute JML, assess new/old rights, revoke promptly | HR events, IAM deltas, post-change checks |
| **New app/tenant created** | Update inventory and access review scope | System onboarding, role matrix, tenant rights |
| **New service identity/CI runner** | Assign owner and scope; add to recertification | IAM/service catalog, credential metadata |
| **Emergency admin grant** | Set expiry, monitor, post-review, confirm expiration | PAM/JIT logs, access reviews |
| **Audit finding on nested groups** | Expand assessment of inherited paths and fix workflow | Mappings, remediation, retests |
| **IdP or cloud IAM change** | Verify completeness and policy interpretation | Connector tests, before/after entitlements |
| **Credential leak incident** | Revoke/rotate per IR; review related access | IR evidence, session revocations, authz reviews |
| **Campaign due date** | Snapshot, review, revoke, verify, and report | Campaign package, exceptions, metrics |

### Sensible automation

IGA, IAM, and workflow tools can help:

- Pull effective entitlements and owner attribution.
- Send timely reviewer reminders, escalations, and SoD conflict flags.
- Auto-revoke entitlements marked `REVOKE` by reviewers.
- Sync execution states and run post-change reconciliations.
- Link grant IDs, decisions, tickets, tests, releases, and evidence to risk/control IDs.
- Alert on failing connectors, newly emerging privileges, and stale certifications.

However, **automation does not fix decision quality**. If managers misunderstand roles or grant data is incomplete, automation just speeds up bad decisions. Govern data quality, reviewer authority, and exception handling.

### Connecting to the assurance program

```mermaid
flowchart LR
    R["Risk: privilege creep / overprivilege"] --> Q["REQ-IAM-08"]
    Q --> C["CTRL-RECERT-08"]
    C --> S["Effective-access snapshot + review"]
    S --> D["Decision: retain/revoke/modify"]
    D --> V["Provisioning + post-change verification"]
    V --> E["Evidence + audit conclusion"]
    E --> F["Finding / exception / residual risk"]
    F --> C
```

## 18. Common misconceptions

| Misconception | Why wrong | Remedy |
|---|---|---|
| “100% review complete = 100% right access.” | Reviewers may rubber-stamp or misunderstand real rights | Provide context, sample-check, require rationales |
| “Recertification replaces leaver workflows.” | Offboarded staff access cannot wait for scheduled reviews | Immediate JML revocation per requirements and verification |
| “IdP export is the full population.” | SaaS, DB, cloud, local accounts, nested roles may sit outside IdP | Reconcile authoritative sources and inventories |
| “Role name accurately describes permissions.” | Roles may contain inherited or wildcard privileges | Display effective permissions and grant paths |
| “REVOKE decision means access is gone.” | Connector may fail or another group re-grants it | Reconcile actual access and sessions/credentials |
| “Closed ticket means remediation passed.” | Tickets do not prove permissions vanished | Retest and verify `VERIFIED` separately |
| “Unused permissions should definitely be deleted.” | DR/break-glass may be rarely used yet valid | Assess need, risk, and owner instead of one metric |
| “Service accounts aren’t human so skip review.” | Workloads can hold vast rights and long-lived tokens | Assign technical owners and review rights/secrets |
| “Every manager self-reviews own access.” | Conflicts of interest, especially for high privileges | Route authorized reviewers, SoD, independent reviews |
| “Approved exception means control PASS.” | Exceptions are risk governance, not compliant permissions | Keep findings/limits, expiry, and mitigations |
| “Quarterly review blocks all privilege abuse.” | Rights can change or be abused between cycles | Pair authorization, PAM, monitoring, JML, and triggers |
| “Zero excess rights means zero authz flaws.” | APIs can have BOLA even with clean entitlement inventories | Test resource- and tenant-level authorization separately |

## 19. Case study exercise

An enterprise runs access recertification for a Java/Spring Boot system and cloud IAM. This quarter’s campaign reports 98% review decisions completed. Yet:

- 2 offboarded employees still log into a SaaS app disconnected from the IdP.
- One service account holds `storage:*` with no current owner.
- One user retains `DB_ADMIN` via a nested group despite a reviewer choosing `REVOKE`.
- The reporting team saved decisions only on the dashboard, omitting entitlement snapshots and post-revocation tests.

**Analyze:**

1. Which **data gaps** exist in the campaign’s population?
2. Which issues belong to **JML**, which to **recertification**, and how do they interact?
3. Who should review the service account, and what must be confirmed?
4. Why can `DB_ADMIN`’s `REVOKE` not yet be declared successful?
5. What evidence is needed for design, implementation, and operating effectiveness?
6. Write a **scoped assurance claim** without extrapolating completion percentages to system-wide security.
7. Propose three remediation actions and how to **verify** each one.

**Self-check hints:** Off-IdP SaaS and ownerless service accounts are population/ownership gaps; active leavers are JML failures needing prompt containment; nested groups cause ineffective revocations; missing snapshots and post-change tests weaken assurance evidence. Proper claims state **reviewed systems/permission types**, gaps, and open revocation statuses.

## 20. Access recertification implementation checklist

- [ ] Defined **risks, policies/requirements, scope, risk tiers, and review periods**.
- [ ] Established `campaign_id`, owners, reviewer authority, SLAs, deadlines, and escalation paths.
- [ ] Population covers **human and non-human identities**, privileged, vendor, and break-glass items in scope.
- [ ] Inventoried IdP, apps, databases, cloud IAM, PAM, CI/CD, and local accounts where fitting.
- [ ] Collected and explained **effective permissions**, direct/inherited grants, nested groups, and tenant/resource scopes.
- [ ] Reconciled against HR/vendor lifecycles, asset inventories, and authoritative sources; logged data gaps.
- [ ] Recorded snapshot times and mid-campaign delta-grant handling.
- [ ] Assigned reviewers by appropriate role with adequate context; restricted self-review and unbacked bulk approvals.
- [ ] Clearly defined `RETAIN`, `REVOKE`, `MODIFY`, `ESCALATE`, `EXCEPTION`; non-response never equals silent approval.
- [ ] Reviewed sensitive rights, SoD, special privileges, service credentials, tenant scopes, and long-unused rights.
- [ ] Decisions include timestamps, rationales, reviewer IDs, sources, and scopes.
- [ ] All revokes/modifies executed along **exact grant paths**, not only inside UIs/tickets.
- [ ] Verified **post-change effective access**, sessions/tokens/credentials as needed; kept `NOT_VERIFIED` where uncertain.
- [ ] Preserved source, decision, provisioning, and verification evidence while protecting sensitive records.
- [ ] Reported population coverage, decision completion, and verified revoke completion separately.
- [ ] Findings/exceptions include owners, impact, compensating controls, deadlines, and proper risk-owner approvals.
- [ ] Triggers re-evaluate upon transfers, offboarding, new rights, new systems, incidents, or connector changes.
- [ ] Assurance conclusions claim only what is **reviewed and verified with evidence**, never over-generalizing scope.

**Key takeaway:** **Access recertification** is not merely asking managers to click “Approve” on permission lists. It is a **risk-, ownership-, and evidence-driven security control** proving access remains appropriate and inappropriate access **was effectively remediated**. The chain **inventory → effective access → reviewer decision → provisioning → verification → audit evidence → finding/remediation → reassessment** turns periodic campaigns into a reliable part of continuous `SECURITY_SECURITY_ASSURANCE`.
