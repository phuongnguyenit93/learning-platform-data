# Periodic Access Reviews: Protecting Personal Data with Least Privilege and Audit Evidence

> **Chapter:** Assessment and Audits  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and data subject rights to Privacy by Design, sharing governance, retention, data deletion, and privacy impact assessments.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what **periodic access reviews (access recertification)** are, why they must specifically address personal data, and how they differ from login logging.
2. Determine **who, with which permissions, can access which data, for what purpose, and for how long**, including indirect permissions via groups, roles, APIs, tokens, and service accounts.
3. Design a **risk-based** review scope and cadence, prioritizing sensitive data, children's data, export permissions, and privileged accounts.
4. Orchestrate collecting effective permissions, validating business need with data owners, deciding retain/reduce/revoke, and verifying changes took effect.
5. Detect orphaned accounts, departed personnel, lingering entitlements, segregation-of-duties conflicts, external shares, and emergency access.
6. Retain verifiable audit evidence **without creating unnecessary new personal data stores**, and measure remediation effectiveness after each cycle.

## 2. What is a periodic access review?

Someone may be granted valid access today yet no longer need it after changing roles, finishing a project, ending a contract, or shifting a data processing purpose.

A **periodic access review** is a planned process to re-examine existing permissions against current duties, processing purposes, data classifications, and policies; then **record decisions and verify that permissions were actually modified or revoked**.

It must answer five questions:

- **Who?** Employees, support staff, vendors, end users, service accounts, bots, integrated apps, or machine identities?
- **What can they do?** Read, modify, download, bulk export, share, delete, grant permissions, decrypt, view logs, or run queries.
- **On which data?** Account profiles, location, health, contacts, HR records, children's data, payment details, backups, or pseudonymized data.
- **Why and until when?** Specific business task, valid purpose, approver, expiration, and termination triggers.
- **How is it verified?** Effective permission configs, access test results, approval logs, remediation tickets, and audit trails.

A review is not merely sending spreadsheets to managers and asking them to sign "reviewed." If broad permissions remain active in systems after the sign-off, risk has not dropped.

### 2.1. Significance for privacy

A support agent authorized to open full customer profiles may not need every field to resolve a ticket. A vendor holding location-data download access may have finished their contract. An analytics team might be viewing raw personal records when aggregate figures would suffice.

Access reviews therefore operationalize **purpose limitation, data minimization, need-to-know, least privilege**, and accountability; they also limit blast radius when an account is compromised.

## 3. Distinguishing commonly confused activities

| Activity | Core question | Output |
|---|---|---|
| **Initial provisioning** | Who needs which permissions to start a duty? | Request, approval, and granted access |
| **Periodic access review** | Are current permissions still justified by duties and risks? | Retain/reduce/revoke decisions, enforcement proof |
| **Event-driven revocation (JML)** | When someone joins, moves, or leaves, which access must change immediately? | Timely permission updates triggered by events |
| **Continuous access monitoring** | Are there suspicious, anomalous, or threshold-breaching behaviors? | Alerts, investigations, and responses |
| **Access control audit** | Are processes and controls designed and operating effectively? | Findings, conclusions, recommendations, and evidence |
| **Purpose and retention review** | Do we still need to collect or keep this data? | Data reduction, updated retention/deletion policies |
| **DPIA / PIA** | What risks does processing pose to individuals, and what controls are needed? | Impact analysis, safeguards, and residual risk |

**A quarterly review cannot replace disabling access immediately when a user leaves.** Conversely, clean offboarding does not prove entitlements accumulated over years remain justified.

## 4. Scope by data, not solely by system name

A review checking only primary application logins may overlook data in secondary stores, support tools, exports, or vendor systems.

### 4.1. Data map and entitlement surfaces

| Surface | Data and permissions to check | Common traps |
|---|---|---|
| **Business applications** | Support and admin roles, view/edit/export profiles | A `viewer` role still has an unprotected export endpoint |
| **Databases / data warehouses** | Table, view, schema, query, and admin rights | Permissions inherited from shared groups; views leaking PII via joins |
| **Object storage and backups** | Read files, list buckets, create links, download snapshots, restore rights | Non-app users can still download data copies |
| **IAM / SSO and identity groups** | Direct/nested groups, temporary roles, conditional policies | Managers certify parent groups while missing child entitlements |
| **Support tools / CRM** | Personal profiles, call recordings, attachments, exports | Contractors retain accounts after contracts end |
| **Logs, APM, and search tools** | Logs holding IPs, pseudonymous IDs, sensitive data, or URLs | Monitoring tools grant wider visibility than operational data |
| **APIs, tokens, service accounts** | Scoped read/write, bulk APIs, long-lived keys | Credentials lack accountable owners or expiration |
| **SaaS and vendors** | External users, vendor support accounts, delegated admins | Limited visibility into actual partner-side permissions |
| **File shares and collaboration tools** | Public links, shared folders, PII-bearing exports | Link-based or guest permissions forgotten |
| **Analytics / AI models** | Training sets, feature stores, prompt logs, query access | Derived datasets remain linkable to individuals |

Organizations with many systems need not expand everywhere at once, but must **maintain an inventory and manage exclusions/uncovered areas**. Omitting a system from review does not mean it holds no personal data.

### 4.2. Effective permissions differ from direct grants

*Effective permissions* can stem from:

- Nested groups: A belongs to group B, and group B can read dataset C.
- Roles inherited from projects, folders, or tenants.
- Application-layer permissions combined with API/database rights.
- Policies based on attributes (ABAC), time, network, device, subject, or customer state.
- API keys, OAuth tokens, machine accounts, and delegated app permissions.
- Temporary privileged roles and emergency (*break-glass*) access.

Reading only a `role_name` column in a user table cannot guarantee full visibility into active permissions. Reviews must trace **grant paths down to sensitive resources and actions**.

## 5. Selecting risk-based review frequency

No single cycle fits every data type, industry, and system. Specific requirements may arise from laws, contracts, standards, audit commitments, or internal policies. Absent fixed mandates, base schedules on the likelihood and impact of inappropriate access.

| Illustrative scope | Priority | Implementation suggestion |
|---|---|---|
| Privileged accounts, data admin keys, bulk export rights | Very high | Continuous event monitoring, shorter review cycles, and verification of permission activations |
| Sensitive data, children's data, precise location, health records | High | More frequent reviews, purpose-scoped access, clear accountability |
| Time-bound contractor and partner accounts | High | Revoke on contract end date; periodic reviews to catch missed cases |
| Routine access to necessary personal data | Medium | Schedule aligned appropriately with JML events |
| Tools holding public info and minimal PII access | Lower | Schedule driven by risk and configuration changes |

For example, an organization might review privileged access monthly and other access quarterly or semi-annually. **These intervals illustrate methodology only**, not legal thresholds or universal sufficiency certifications. Decisions must record rationale and policy approvals.

### 5.1. Triggers for immediate out-of-cycle reviews

- Users change departments, leave projects, resign, or finish contracts.
- Guardians, caregivers, or customer relationships change for children's data.
- Data expands into sensitive categories or adds new processing purposes.
- New vendors, export APIs, sharing features, or remote access methods are introduced.
- Discovery of unauthorized data views, cross-tenant access, or account compromise.
- DPIA/PIA results mandate tighter permission bounds or control efficacy.
- Major changes to IAM/SSO configs, groups, or role models.

Scheduled reviews are a **complement** to event-driven governance, never an excuse to delay obvious revocations.

## 6. Preparing a review with clear scope and accountability

Before asking teams to certify access, owners should align on:

1. **Cycle ID and snapshot timestamp** (*snapshot/as-of*) to reproduce lists if access changes mid-review.
2. **Inventory of systems and resources**, data classifications, and processing purposes.
3. **Entitlement sources**, e.g., IAM, applications, databases, SaaS, and token lists.
4. **People status sources**, such as HR records, contracts, assignments, partner ties, or valid guardians.
5. **Appropriately independent reviewers**: data owners, app owners, or managers familiar with needs; never solely self-certification by the access holder.
6. **Decision options and criteria**: retain, reduce, revoke, clarify, or time-bound exception.
7. **Deadlines and escalation paths** for non-responses or high-risk findings.
8. **Verification gate**: how to prove permission changes were applied in live systems.
9. **Evidence storage and retention**: minimize personal data and safeguard audit records.

### 6.1. Who is accountable?

| Role | Responsibilities |
|---|---|
| **Data owner / processing activity owner** | Confirms purpose and who genuinely needs the data |
| **Application / system owner** | Interprets live permissions, supports config updates and effectiveness proof |
| **Line manager** | Verifies personnel duties, roles, and assignment end dates |
| **IAM / IT Operations** | Extracts entitlements, applies changes, disables tokens/accounts |
| **Privacy / DPO or equivalent** | Evaluates personal data permissions, purpose limits, exceptions, and impacts |
| **Security** | Oversees privileges, alerts, SoD, non-human identities, incidents |
| **Audit / independent assessor** | Inspects completeness, evidence samples, and finding resolution |

Small organizations may combine roles, yet must prevent **one person from self-granting, self-reviewing, and self-approving all of their own sensitive permissions** without compensating controls.

## 7. Collecting effective permissions and account statuses

### 7.1. What fields belong in a review list?

A reviewer worksheet might include:

| Field | Purpose |
|---|---|
| `review_id`, `snapshot_at` | Ties entitlement to cycle and point in time |
| `principal_ref` | Internal account identifier; avoid sharing emails broadly as keys |
| `principal_type` | Employee, contractor, guest, service, automation |
| `resource_ref` and `data_category` | Data scope and sensitivity class |
| `effective_actions` | Read, export, update, delete, grant |
| `grant_path` | Direct grant, group, role, token, policy |
| `business_purpose` | Approved duty and processing purpose |
| `approver_ref`, `owner_ref` | Certifier and accountable owner |
| `expires_at` or end trigger | Time boundary |
| `last_used_at` (if reliable) | Reference signal, never sole evidence |
| `decision`, `decision_reason` | Outcome and rationale |
| `remediation_ref`, `verified_at` | Change ticket and verification timestamp |

Extract **only fields needed to decide**. Do not pull national IDs, home addresses, or customer profile contents into an access report just to tell whether an account has read access.

### 7.2. Distinguishing configured roles from exercisable actions

A user may sit in `support_viewer` while an export API lets them download all records; or the UI hides the export button while a token can still call the endpoint. Inspect:

- IAM-level grants.
- Application RBAC/ABAC policies.
- Record/tenant, purpose, and contextual permissions.
- APIs, databases, query tools, and export paths.
- Elevated access via admin roles, *impersonation*, or support tooling.
- Access across copies, caches, and secondary systems.

**Never rely on UI visibility as sole proof** that data cannot be accessed via APIs.

### 7.3. Unused accounts are not automatically unneeded

`last_used_at` may miss logs, be sampled, or ignore token activity. Conversely, an emergency account might rarely log in yet remain necessary under approved scenarios. Check duties, owners, scope, and risk before concluding.

## 8. Evaluating necessity by purpose and data

Reviewers should not merely ask "is this person still in department X?" Demand justification **per data category and action**.

### 8.1. Required review questions

- Is this account used by the **right accountable person or service**?
- Which duty requires this access? Will it remain valid through the next review cycle?
- Do they need to **view all profiles**, or only assigned cases?
- Do they need **raw fields** (e.g., full bank account number), or masked values?
- Do they need **download/export** rights, or controlled in-app viewing?
- Do they need **edit/delete/grant** rights, or read-only?
- Can standing access drop to **per-session, on-demand, or time-bound** access?
- Are shared accounts or unowned credentials in use?
- Does the access serve a new purpose not yet assessed in Privacy by Design / DPIA?

### 8.2. Example least-privilege decision

Customer support agents may need delivery status without seeing payment card numbers or months of location history. An appropriate decision might be:

> Retain viewing of **assigned** orders and delivery status; revoke bulk customer CSV export; mask unneeded fields; restrict elevated support actions to logged, per-ticket requests.

That is a **scope-reduction** decision, not a binary "keep" or "delete" account choice.

## 9. End-to-end review and remediation workflow

~~~mermaid
flowchart TD
    A["Define risk-based scope, data, and cadence"] --> B["Snapshot effective permissions and HR/partner status"]
    B --> C["Assign reviewers by data owner and accountability"]
    C --> D{"Enough context to decide?"}
    D -->|No| E["Add purpose, grant path, and exercisable actions"]
    E --> D
    D -->|Yes| F{"Access still needed and proportional?"}
    F -->|Retain| G["Record rationale, expiration, approver"]
    F -->|Reduce| H["Request downgrade / record-level scoping"]
    F -->|Revoke| I["Disable role, group, token, or access"]
    F -->|Exception| J["Escalate, approve time-bound exception"]
    H --> K["Apply changes on live systems"]
    I --> K
    J --> K
    K --> L["Re-measure effective rights and test access"]
    G --> M["Reconcile full list and exceptions"]
    L --> M
    M --> N{"Overdue or unverified rights remain?"}
    N -->|Yes| O["Escalate and handle per policy"]
    O --> L
    N -->|No| P["Close cycle, store minimal evidence, monitor risk"]
~~~

The proposed workflow uses **three distinct gates**: decision by an accountable reviewer, technical execution, and technical verification. A ticket marked "Closed" does not self-prove access was revoked.

### 9.1. Execute in batches without dropping items

Across many systems, reviews can run by data group, app, or business unit. However, every entitlement row must reach a **meaningful final state**: certified, modified and verified, active time-bound exception, or escalated unfinished item. Never treat non-responses from reviewers as implicit approval to retain access.

### 9.2. Access changing mid-review

Day-one snapshots go stale if a user changes groups on day three. Before closing the cycle, reconcile **the initial snapshot against the latest effective permissions** and inspect entitlements created mid-review. Significant new grants must pass proper provisioning reviews rather than slipping by as "out of cycle."

## 10. Reviewer decision templates and outcomes

| Status | Meaning | Required evidence |
|---|---|---|
| **Retain** | Access necessary for current purpose and duty | Approver, rationale, data/scope, timestamp, next review date |
| **Reduce** | Only a subset of permissions remains needed | Old/new entitlements, ticket, proof of reduction |
| **Revoke** | Purpose ended or no accountable owner | Ticket or automated action, deactivation timestamp, verification |
| **Suspend** | Temporary block due to risk or missing basis | Blocked scope, decision-maker, follow-up deadline |
| **Needs review** | Missing info on account, entitlement, purpose, or reviewer | Missing items, owner, deadline, escalation path |
| **Time-bound exception** | Does not meet standard criteria yet has authorized justification | Risk assessment, compensating controls, approver, expiration date |

**Never use "retain" for access with an unclear purpose merely because a manager failed to reply.** Where mandatory law or policy forbids an entitlement, internal exceptions cannot waive the obligation.

## 11. Special scenarios: offboarding, role changes, and external users

### 11.1. Joiner–Mover–Leaver (JML)

- **Joiner:** New entitlements must match approved roles, resources, and purposes.
- **Mover:** Revoke prior-duty permissions; never just pile new roles onto old ones.
- **Leaver:** Disable access on timelines matching security procedures across SSO, sessions, VPN, SaaS, tokens, API keys, and indirect rights.

An ex-employee missing from HR rosters who still holds an active API token is a case reviews must catch and fix; locking only the web login is not completion.

### 11.2. Vendors and external users

Contractor, partner, or guest accounts require an **internal sponsor**, purpose, visible data scope, relevant contract/accountability, and end date. During reviews, check:

- Is the account still tied to a live contract/project?
- Does the recipient need raw data, or can fields be reduced or mocked?
- Can external users export data or invite more accounts?
- Do permissions from shared links, delegated admins, and federated vendor identities expire properly?
- Is there a revocation and verification mechanism inside the vendor's systems at contract end?

### 11.3. Children's data and guardian relationships

A representative's access to a child's data requires basis and **a valid contextual relationship**, not just a `guardian` role label. When guardianship or caregiving changes, access to location/study schedules may need timely updates. Processes must account for protecting children from abusive actors; never auto-share location with every adult in a "family group."

## 12. Privileged accounts and emergency access

Accounts able to **export entire datasets**, grant permissions to others, decrypt data, or read backups carry far higher impact than single-record viewers. Privileged reviews must look deeper than role titles.

### 12.1. Checking real administrative power

- Who can add users to admin groups?
- Who manages IAM, storage configs, databases, audit logs, and encryption keys?
- Who can impersonate users, disable policies, edit TTLs, or run bulk exports?
- Are privileges used via separate, temporary, traceable accounts?
- Is *segregation of duties* (SoD) or compensating control enforced where one person can both approve and execute?
- Are there break-glass accounts for SSO outages? Do they have owners, activation triggers, and periodic checks?

### 12.2. Ephemeral and Just-in-Time access

For sensitive yet rare duties, consider task-based grants with short durations, separate approvals, and automated revocation. Even though ephemeral access shrinks exposure windows, verify **which permissions activated, who triggered them, and whether revocation actually completed**.

### 12.3. Emergency access must not become a permanent bypass

A break-glass account might never log in all quarter—that is no reason to delete it, nor an excuse to leave it unlocked continuously. Maintain an accountable owner, strong protection, activation rules, usage audits, and proper recovery testing.

## 13. Non-human identities: service accounts, tokens, and automation

In modern systems, personal data read access often belongs to **apps, workloads, integrations, ETL jobs, and machine tokens**, not just staff.

| Type | Example | What to review |
|---|---|---|
| **Service account** | Notification worker | Owner, purpose, API scopes, field read rights, expiration |
| **Long-lived API key** | CRM or partner integration | Key holder, effective permissions, lifecycle, active secret usage? |
| **OAuth client / refresh token** | User- or admin-authorized app | Granted scopes, users/tenants, revocation, offline access |
| **ETL / warehouse pipeline** | Job copying data to reporting store | Purpose still valid, can lower-granularity data be used? |
| **CI/CD and automation** | Deploy pipeline reading secrets or DBs | Granted production data access beyond need? |
| **Tool-enabled bot / AI agent** | Customer profile lookup tool | Accountable owner, data limits, per-task authorization method |

An unowned service account or one lacking a defined task must be treated as **unjustified access**, never blindly retained out of fear of breaking systems.

### 13.1. Safe revocation without indefinite delay

For critical integrations, assess operational impact, rotate credentials or narrow scopes, test, and revoke under a risk-controlled plan. When access is clearly dangerous or tied to an active incident, response procedures may dictate immediate blocking.

### 13.2. Key rotation does not remove excess privilege

Periodic API key rotation mitigates leaked-secret risks, but **does not fix scopes reading all customer data** if the new key inherits the same broad access. Reviews must inspect **data objects, actions, and owners**.

## 14. SQL example: finding unowned or expired entitlements

Suppose a team has an inventory schema **with authorized query access**:

- `access_grants(principal_id, resource_id, permission, granted_at, expires_at, active)`.
- `principals(principal_id, principal_type, lifecycle_state, business_owner_id)`.
- `resources(resource_id, data_classification, resource_owner_id)`.

The query below illustrates how to **find candidates for inspection**; it cannot compute exact effective permissions where nested groups, ABAC policies, or token grants exist. Run in a read-only environment on approved data.

~~~sql
-- Illustrative PostgreSQL-style query; does not replace an IAM engine.
SELECT
    g.principal_id,
    p.principal_type,
    p.lifecycle_state,
    p.business_owner_id,
    g.resource_id,
    r.data_classification,
    g.permission,
    g.expires_at,
    CASE
      WHEN p.principal_id IS NULL THEN 'MISSING_PRINCIPAL'
      WHEN p.lifecycle_state IN ('left', 'disabled')
           THEN 'INACTIVE_PRINCIPAL'
      WHEN p.business_owner_id IS NULL
           THEN 'MISSING_OWNER'
      WHEN g.expires_at IS NOT NULL
           AND g.expires_at <= CURRENT_TIMESTAMP
           THEN 'EXPIRED_GRANT'
      ELSE 'REVIEW_REQUIRED'
    END AS review_reason
FROM access_grants AS g
LEFT JOIN principals AS p
  ON p.principal_id = g.principal_id
LEFT JOIN resources AS r
  ON r.resource_id = g.resource_id
WHERE g.active = TRUE
  AND (
      p.principal_id IS NULL
      OR p.lifecycle_state IN ('left', 'disabled')
      OR p.business_owner_id IS NULL
      OR (
        g.expires_at IS NOT NULL
        AND g.expires_at <= CURRENT_TIMESTAMP
      )
  );
~~~

**How to use the output:**

- Grants tied to departed users or unowned accounts need investigation and cleanup.
- Expired grants still flagged active may signal sync or revocation failures.
- Queries do not identify **which grants are justified**; reviewers still need business context and data scopes.
- Never print full subject data, emails, or tokens to terminals/logs; output only fields needed for review.
- In multi-tenant setups, enforce tenant boundaries throughout; never run one combined query and hand all rows to an unauthorized reviewer.

### 14.1. From entitlement lists to effective testing

Example: user A shows `read=FALSE` in the app yet belongs to database group `reporting_admin` with `SELECT` on all tables. The review must catch this via database entitlement sources, trace the grant path, and verify with an authorized test query/action in an appropriate environment.

Never build automated **bulk-revocation** scripts solely from a sample query without checking operational impact, owners, and workflows; certain recovery or security grants need tailored scoping.

## 15. Post-decision verification workflow

A review creates value only when decisions are **applied and verified**.

### 15.1. Three layers of evidence

| Layer | Question | Example evidence |
|---|---|---|
| **Decision** | Did an authorized party choose retain/reduce/revoke? | Reviewer record, rationale, timestamp, scope |
| **Execution** | Did the target system receive the change? | Ticket, change log, API response, config version |
| **Effectiveness** | Did the unwanted permission truly disappear? | Fresh permission snapshot, nested group check, negative access test, tokens/sessions invalidated within scope |

### 15.2. Why group removal alone may fall short

A user removed from an SSO group might retain active login sessions, issued tokens, direct DB permissions, or legacy API keys. Verify **session/token revocation, TTLs, SCIM sync, direct grants, and alternate group memberships** per actual architecture.

Similarly, removing access in an admin screen might fail to sync to a SaaS vendor if a webhook fails. Never assume sending a request equals partner execution.

### 15.3. Testing permissions without exposing real data

Whenever possible, use test accounts and synthetic profiles to check **authorized reads succeed / out-of-scope reads are denied**. Never test by downloading real records under an unrelated employee's account "just to see if it works" without an approved safe procedure. If production verification is needed, use an approved, scoped, audited plan.

## 16. Audit evidence and protecting the review records themselves

Entitlement lists reveal org charts, privileged roles, partners, assignment histories, and personal data access paths. They are **sensitive datasets requiring protection**, even when rows mostly hold IDs and role names.

### 16.1. Sample decision record

~~~yaml
review_id: ACCESS-REVIEW-DEMO-2026-Q4
snapshot_at_utc: "2026-11-30T00:00:00Z"
resource:
  reference: "customer-support:restricted-reports"
  data_classification: "personal-sensitive-context"
principal:
  reference: "internal-principal-042"
  type: "contractor"
  owner_role: "Support operations"
grant:
  actions: ["read", "export"]
  path: "sso-group:external-support-reporting"
  granted_at_utc: "2026-08-01T09:00:00Z"
  planned_end_at_utc: "2026-11-15T23:59:59Z"
review:
  reviewer_role: "Data owner"
  decision: "revoke"
  reason: "Project ended; export no longer required"
  decided_at_utc: "2026-11-30T10:00:00Z"
remediation:
  ticket_reference: "IAM-DEMO-601"
  command_result: "applied"
  verified_at_utc: "2026-11-30T11:00:00Z"
  verification: "effective export permission denied and token revoked"
exception: null
next_action: "Audit any unexpected post-contract access separately"
~~~

This is **synthetic illustrative data**, not a real review outcome or mandatory legal standard.

### 16.2. What is sufficient to retain for audits?

- Scope, list extraction method, snapshot timestamp, and source systems.
- Assigned reviewers and proof of their review, under appropriate access controls.
- Decisions, rationale, and relevant policy versions.
- Changes executed, timestamps, and human/automation actors.
- Final permission verification proof and incomplete items.
- Exceptions, approvers, expiration dates, and compensating controls.

Copying full lists of names, emails, employee IDs, and customer data into every report is unnecessary. Store **references to access-controlled records** alongside PII-free summaries for broader reporting.

### 16.3. Protecting export files

If CSV exports are needed, define recipients, field limits, storage region, encryption, retention/deletion limits, access logs, resharing rules, and recipient accountability. Never attach full exports to tickets or broad group emails.

## 17. Measuring effectiveness and managing exceptions

A cycle with many "approved" rows isn't effective if reviewers simply clicked "Keep all." Measure **coverage, decision quality, turnaround time, and actual reduction of excess privilege**.

| Metric | Meaning | Pitfalls |
|---|---|---|
| **Entitlement coverage** | Reviewed permissions / total expected permissions | Misleading if inventory misses tokens, SaaS, or group grants |
| **Completion rate** | Permissions with clear decisions / in-scope permissions | Does not prove changes were applied |
| **Verified rate** | Remediation decisions with verified effective permissions / total remediation decisions | Ticket "Done" is not proof |
| **Excess rights revoked / reduced** | Actual count or data scope reduced | Never cut legitimate access just to inflate numbers |
| **High-risk turnaround time** | From detection to verified remediation | Must prioritize privileged accounts and sensitive data |
| **Overdue exceptions** | Expired exceptions retaining active access | Repeated exceptions can mask systemic risk |
| **Orphaned accounts** | Accounts/service identities lacking valid owners | Distinguish inventory typos from truly orphaned accounts |
| **Revoked privilege recurrence** | Permissions re-granted out-of-band post-revocation | May indicate faulty group sync or automated policies |

### 17.1. Simple formula

A verified remediation metric:

\[
\text{Verified remediation rate}
=
\frac{\text{Decisions requiring fixes verified effective}}
{\text{Total decisions requiring fixes}}
\times 100\%
\]

Define **cut-off dates** and statuses for open, overdue, or canceled tickets. Never let a high overall metric obscure a lingering admin grant to highly sensitive data.

### 17.2. Exception handling plan

Exceptions require: ID, permission description, why it cannot be revoked yet, impact assessment on individuals, authorized approver, compensating controls, expiration date, and re-evaluation triggers. **Open-ended exceptions** or auto-renewals risk institutionalizing excess privilege.

## 18. Real-world scenario: customer reporting rights lingering post-project

**Hypothetical context:** A company ran a three-month customer support campaign. The project team received view and export rights to relevant customer profiles. Afterward, several contractors departed and an engineer switched projects; systems include a dashboard, a database replica, and a shared CSV folder.

### 18.1. Initial review

An app-extracted list showed:

- 15 employees with `support_viewer`.
- 4 contractors with `report_exporter`.
- 2 service accounts syncing reports.

Inspecting only the app's role table would miss copies and out-of-app permissions. The team expands scope to **SSO, export APIs, database replicas, shared folders, and service accounts**.

### 18.2. Findings

| Hypothetical finding | Risk | Decision |
|---|---|---|
| 2 expired contractors remain in the export group | Bulk personal data download rights | Revoke immediately per procedure, invalidate tokens, verify in API and storage |
| Transferred engineer retains SELECT on replica | Lingering access beyond new role | Remove direct grant, check inherited grants |
| 1 service account lacks a clear owner | Machine account may retrieve data unchecked | Temporarily scope permissions, find owner, replace/revoke |
| CSV folder retains a campaign sharing link | Exposure outside main application | Revoke unnecessary links, check partners and distributed copies |
| Support staff still need orders, not full national IDs | Viewing/display beyond need | Retain tenant-scoped view, mask fields, drop export |

### 18.3. Post-remediation check

Operations reconciles fresh lists, confirms contractors fail API/export calls, engineer DB access is gone, and old links fail. For the service account, the status may remain **incomplete** until dependent jobs are identified; assign an owner, due date, and temporary restrictions.

### 18.4. Lesson

**Access reviews must drive action and verification.** Having an access dashboard does not prove CSV shares, APIs, and database replicas are equally protected. Every reachable data path must be mapped.

## 19. Access review process test matrix

| Test ID | Scenario | Expected result |
|---|---|---|
| AR-01 | Departed user still has an active SaaS session | Effective access detected, disabled, and verified |
| AR-02 | User switches teams and keeps old role | Unneeded old permissions revoked; not merely appended |
| AR-03 | Nested SSO group grants PII export | Grant path traceable; reviewer sees real export capability |
| AR-04 | UI hides profile view, yet API still returns data | API check/test catches and fixes gap |
| AR-05 | Service account has no owner | Never auto-approved to retain; owner and expiration assigned |
| AR-06 | OAuth token keeps read scope after group removal | Token/session revocation and effective timing tested |
| AR-07 | Reviewer fails to respond | Never auto-certified to retain; escalated and enforced per policy |
| AR-08 | Reviewer certifies their own privileged access | Segregation of duties or compensating controls enforced |
| AR-09 | Expired vendor still holds account or sharing link | External access also revoked and verified |
| AR-10 | Revoked access reappears via sync | Unintended re-provisioning caught; policy source fixed |
| AR-11 | Rarely used break-glass access | Has owner, purpose, safeguards, testing, and proper mode auditing |
| AR-12 | Review lacks snapshot or version | Flagged as missing evidence; cannot declare complete |
| AR-13 | Exported entitlement list shared improperly | Access controls and retention protect evidence itself |
| AR-14 | Guardian account no longer holds valid link to child | Location/profile access stops once relationship ends |
| AR-15 | Database replica rights differ from app rights | Review detects permissions in secondary data stores |
| AR-16 | Revocation ticket closed, yet permission persists | Effectiveness check FAILS; review incomplete for that grant |

### 19.1. Using synthetic data and isolated test permissions

To test profile-reading rights, use synthetic records in a test tenant with dummy records distinguishing valid and invalid roles. Never pull real profiles under an unrelated account "to see if it works" without an authorized safe procedure.

### 19.2. Checking inventory completeness

Compare account counts in IAM/SSO against apps, SaaS, databases, groups, tokens, and machine identities. Unexplained discrepancies are **gaps to resolve**, never assumed valid or harmless.

## 20. Common misconceptions

- **"Access reviews only need managers ticking confirm."** False: must verify effective permissions, purpose, and applied outcomes.
- **"We review quarterly, so departures can wait until next quarter."** False: JML lifecycles and incidents must act on events.
- **"Using SSO means all permissions live in one place."** False: apps, APIs, databases, tokens, and vendors can retain independent grants.
- **"A role named Viewer can only view data."** False: actual rights might allow exports, queries, or cross-tenant reads.
- **"Unused for six months means unneeded."** Not always: verify duties, especially emergency roles; yet long disuse is a strong review signal.
- **"Changing passwords or rotating keys eliminates over-privilege risk."** False: access scopes may remain overly broad.
- **"Pseudonymized data needs no access reviews."** False: data may still be linkable or paired with lookup tables.
- **"Removing a user from a group immediately invalidates old tokens."** False: check platform TTLs and revocation mechanics.
- **"Closed ticket means permission fixed."** False: effectiveness proof is required.
- **"Approved exceptions can stay forever."** False: require bounds, risk reviews, and expiration dates.
- **"Access reports are technical data, safe to share freely."** False: they reveal org details, privileged roles, and data access paths.
- **"The DPO, security, or management alone owns every decision."** False: accountability across data owners, system owners, reviewers, approvers, and advisors must be contextually allocated.

## 21. Practical exercises

### Exercise A — Accumulated rights after role transfer

An employee moves from support to content. Purchase history view rights remain; the new team adds editorial permissions.

**Task:** Name two events that should trigger action, identify accountable owners, and design three completion proofs.

**Hint:** Role-transfer trigger and next periodic review; old/new managers, data owner, and IAM must confirm. Proof includes revocation decision, grant change, and negative access tests in app/API.

### Exercise B — Unowned service account

An ETL job has read access to health data, yet engineering cannot recall who created it. The job shows no recent run traces.

**Task:** Should you auto-delete immediately? Keep indefinitely? What should you do?

**Hint:** Do not rely solely on `last_used_at`. Contain immediate risk per policy, map operational dependencies, find an owner, inspect least privilege, and set a resolution deadline; if no valid purpose exists, revoke with verification evidence.

### Exercise C — Nested group permissions

Someone belongs to `regional-reporters`. That group inherits `all-data-exporters`, allowing them to download multi-region customer reports.

**Task:** Explain why checking direct group names falls short. Which sources must be reconciled?

**Hint:** Must resolve effective grant paths in IAM alongside permissions in reporting systems, APIs, and databases; scope by region/tenant and test export actions.

### Exercise D — Real completion or "paper closure"?

A review covers 300 grants; reviewers revoke 20. IAM opens 20 tickets and closes 19, yet re-checks reveal 3 tokens still active.

**Task:** Can you report 20/20 remediated? Propose metrics and next steps.

**Hint:** No. Count only grants **verified genuinely inactive**. Investigate tokens, revocation mechanisms, grants from alternate sources, prioritize risks, and log exceptions/incomplete items per evidence.

## 22. Checklist before closing a review cycle

- [ ] Scope covers systems and personal data stores, including copies, backups, logs, APIs, and vendors per inventory.
- [ ] Snapshot timestamp, extraction sources, operators, and mid-cycle change rules established.
- [ ] Reviewers understand business duties, data categories, actions, and processing purposes.
- [ ] Inspected **effective** permissions, including inherited grants, nested groups, tokens, and machine accounts.
- [ ] Categorized by risk: privileged, sensitive data, children's data, exports, vendors, and new purposes.
- [ ] Included terminated/transferred accounts, expired partner access, and unowned identities.
- [ ] Examined read, edit, delete, export, decrypt, grant, and impersonation actions.
- [ ] Retain/reduce/revoke decisions cite approver, rationale, and specific scope.
- [ ] Overdue or unresponded items are never implicitly approved.
- [ ] Exceptions carry risk assessments, compensating controls, authorized approvers, and review expiration dates.
- [ ] Applied changes on live systems, not just closed tickets.
- [ ] Verified fresh entitlements, tokens/sessions, and negative access tests within scope.
- [ ] Monitored out-of-band re-provisioning or permissions created mid-cycle.
- [ ] Audit records, logs, and exports protected and governed per retention policies.
- [ ] Metrics measure actual remediation, not merely checkbox clicks.
- [ ] Residual risks and incomplete items escalated to data/privacy/security owners.
- [ ] Next review cadence or trigger and accountable owners established.
- [ ] Completion of access reviews is never treated as replacing transparency, subject rights, data minimization, or DPIA/PIA duties.

## 23. Summary

**Periodic access reviews are the continuous verification that only the right person or service, for the right purpose, performs the right actions on the right data scope for the right duration.** An effective process spans effective permissions across apps, APIs, databases, SaaS, copies, and tokens; supplies business context to judge necessity; logs accountable decisions; executes reductions/revocations; and proves risk actually dropped.

Within **Assessment and Audits**, review results also serve as evidence for Privacy by Design, minimization and purpose limitation, third-party sharing governance, retention and deletion, data subject rights, and privacy impact assessments. **Reviewed permissions that remain unfixed and unverified must never be counted as complete.**

### Guiding references

- **NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations:** AC (Access Control) family and controls covering account governance, access permissions, and accountability. https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final
- **NIST SP 800-63 — Digital Identity Guidelines:** principles for digital identity management, authentication, and identity lifecycles. https://pages.nist.gov/800-63-4/
- **NIST Privacy Framework:** managing privacy risk and organizational accountability. https://www.nist.gov/privacy-framework
- **GDPR — Regulation (EU) 2016/679:** Article 5 (principles), Article 25 (data protection by design and by default), Article 32 (security of processing) where applicable. https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **OWASP Authorization Cheat Sheet:** principles for server-side authorization checks, least privilege, and access testing. https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **ISO/IEC 27001 and ISO/IEC 27002:** information security management standards and control guidance; verify the versions and clauses adopted by the organization.

These references support orientation and practice. No single review cadence or template fits all laws and sectors; verify active obligations, data types, scale, purposes, and organizational policies before live deployment.
