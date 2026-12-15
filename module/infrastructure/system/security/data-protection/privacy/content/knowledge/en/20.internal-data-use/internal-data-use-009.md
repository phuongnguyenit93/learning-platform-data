# Periodic Access Reviews

## 1. Learning Objectives

After this lesson, you can:

1. Explain **periodic access review (access recertification)** and why access that was once validly granted can become inappropriate personal data access.
2. Distinguish **authentication, provisioning/authorization, access monitoring, access review, and auditing**; know which activities must run continuously and which are scheduled.
3. Build an inventory of **users, permission groups, service accounts, contractors, API tokens, applications, data stores, and derived data** to define review scope.
4. Evaluate access based on **role, current task, relationship to records, processing purpose, necessity, data categories, recipients, and time limits**.
5. Design review cadences by **risk** and identify events requiring immediate review without waiting for the next scheduled cycle.
6. Organize a workflow of **evidence collection → reviewer assignment → keep/reduce/revoke decisions → execution → verification → audit logging**.
7. Manage privileged access, non-human identities, group-inherited permissions, exports, BI, notebooks, test environments, partners, and emergency access.
8. Combine **Privacy by Design, data minimization, subject rights, processing conditions, and retention** to review for true purpose alignment rather than just looking at role names.
9. Use decision tables, SQL/JavaScript/YAML examples, practice scenarios, and checklists to build a verifiable program.

> **Core message:** An account that can still log in does not mean it still needs, is permitted, or should view **all the data it was ever granted**. Periodic access review is the process of re-confirming **“which person or system accesses which data, doing what, for which purpose, under which relationship and conditions, for how long?”** — and then **revoking or reducing** unneeded permissions with execution evidence.

**Scope:** This lesson belongs to the *Internal Data Use* chapter of the module on privacy protection across the entire personal data lifecycle. Examples focus on learning systems, APIs, clouds, analytics, and AI, though the reasoning applies broadly across industries. Review timeframes, legal rules, and configuration samples below are **design recommendations**, not identical mandatory obligations across all jurisdictions. Real deployments must check applicable law, contracts, data classification, and specific risk levels.

## 2. What Is a Periodic Access Review?

A **periodic access review** is the **planned re-confirmation** that granted permissions remain aligned with current tasks, purposes, data scope, and conditions; otherwise, the organization must adjust or revoke them and verify the result.

A review cycle should answer at least:

- **Who** holds or uses the access? Person, service account, contractor, app, or workload?
- **Where does access come from?** Direct grant, group, role, ABAC policy, shared account, delegated access, or integration?
- **What is accessed?** Systems, tables, data fields, records, datasets, export files, dashboards, or cloud resources?
- **What can they do?** Read, write, edit, delete, export, transfer, share, run queries, train AI, manage policies?
- **Why is it still needed?** What are the approved task/purpose and current relationship to the data?
- **What conditions bound it?** Time limits, workforce status, class, support case, sensitivity, individual rights, recipients?
- **What action is needed?** Keep, reduce permissions, switch roles, suspend, revoke, request extra evidence, or open an investigation?
- **Who verifies?** Reviewer, executor of changes, verifier confirming no excess access paths remain.

**The unit of review** should not be merely a list of usernames. Substantively, it is an **effective access relationship** among subject, action, data, and conditions.

### 2.1. Mini Scenario

Instructor A was previously assigned Class 7A and had permission to view grades for Class 7A learners. After the term, A moved to another class, yet system permission groups were never updated. A periodic review catches the lingering access and requires **revoking Class 7A viewing permissions**, even though A never logged in improperly.

That is **reducing risk before an incident**, rather than waiting for audit logs to reveal anomalous behavior.

## 3. Distinguishing Five Activities Often Lumped Together as “Access Checks”

| Activity | Core question | Timing | Example |
| --- | --- | --- | --- |
| **Authentication** | Does the calling person/system match the claimed identity? | At login/API call | MFA, valid token |
| **Authorization** | Is the current operation permitted in this context? | At execution point | View only learners in assigned class |
| **Access provisioning** | Who requests, who approves, and what does the system grant? | Upon change | Grant instructor role; revoke on team transfer |
| **Monitoring** | Is there suspicious or out-of-norm behavior? | Continuous or near real-time | Bulk CSV download after hours |
| **Periodic access review – recertification** | Does **existing** access remain needed and properly scoped? | Scheduled and trigger-based | Data owner re-confirms each grant |
| **Audit** | Are processes and controls operating effectively? | Per audit scope | Reconciling decisions against logs and runtime permissions |

**Not interchangeable:** Strong MFA does not stop an instructor from keeping access to an old class; a quarterly review campaign cannot replace **immediate revocation** when an employee leaves the company.

### 3.1. Why Checking Access Logs Alone Is Not Enough

If an account holds read access to health records yet **has not used it in six months**, logs do not prove the access should be kept. Conversely, a service using access daily may still be **using data outside its purpose**.

Logs are **supporting evidence**, never the sole criterion for keeping or removing access.

## 4. Privacy Root: Granted Access Can Still Be Inappropriate

Information security typically asks: does the user have **valid system access**?

Privacy protection also asks:

1. Which **defined processing purpose** does that access serve?
2. Is the whole table needed, or only **minimal fields/records**?
3. Does the accessor have an active **business relationship** with the data subjects?
4. Do they have UI view rights yet **lack export/transfer authority**?
5. Is data used for **inference, profiling, or decisions** outside the original purpose?
6. Have users changed choices or exercised **restriction/erasure/objection rights** within applicable scope?
7. Is access kept **permanently for convenience**, or does it have an expiry date and justification?

### 4.1. Example of Technically Valid Access with Privacy Risk

An analyst has `SELECT` on the `learner_profiles` table. Queries succeed. However, their current task only needs **total completions per course**, not emails, addresses, or support notes.

**A proper review** does not just tick “analyst still works at the company,” it asks: can raw table access be replaced with an **aggregated view**?

### 4.2. Privacy by Design and Least Privilege by Default

Access permissions should be designed to:
- Be granted only when need/purpose is established.
- Minimize data and operations.
- Expire or auto-remove when tasks end.
- Resist silent expansion via uncontrolled group edits.
- Be rapidly revocable and **verifiable**.

Periodic reviews are a **post-provisioning line of defense**, not an excuse to skip least-privilege design upfront.

## 5. Complete Inventory: “Who Has Access?”

### 5.1. Identity Catalog Must Extend Beyond Employees

| Identity group | Examples | Risk if omitted from review |
| --- | --- | --- |
| Full-time employees | Instructors, accountants, support staff | Permissions linger after role transfers |
| Temporary/intern staff | Term-based teaching assistants | Contract ends while tokens persist |
| External contractors | Vendor engineers, support agencies | Partner accounts keep viewing data |
| Privileged accounts | DB admins, cloud owners, break-glass | Access exceeds normal boundaries |
| Service accounts | ETL bots, schedulers, webhook consumers | Full-table rights to run a tiny job |
| Workload/machine identities | Cloud roles, Kubernetes service accounts | Reach other stores outside task scope |
| API clients/tokens | Internal and external apps | Long-lived credentials, overly broad scopes |
| Groups and roles | IAM groups, data warehouse roles | Inherited access hidden if checking direct grants only |
| Shared accounts | Legacy admins, automation users | Hard to attribute individual accountability |
| Retired technical accounts | Pilot projects, old bots | Orphaned credentials holding sensitive access |

Never assume `account_type=service` means unrelated to personal data. **Every identity capable of processing data** needs an owner and appropriate boundaries.

### 5.2. Metadata Needed per Identity

- Stable identity ID, type, and **current owner**.
- Identity source: HR, IAM, contractor, project, cloud.
- Status: active, suspended, or task ended.
- Department, function, project, business role.
- Original approver and justification.
- Data scope, operations, and purpose.
- Grant date, expiration, or revocation conditions.
- Last-used timestamp **if from a reliable source**, never equated with “still needed.”
- Groups, roles, tokens, and inherited permissions.
- Review priority tier and next review cycle.

### 5.3. Ownerless Accounts Are Findings Requiring Action

A principal named `old-analytics-bot` with no accountable team should never be recertified simply because “it seems to still run.” **Find an owner, isolate/block appropriately, or investigate impact**, avoiding campaigns that blindly tick keep on unattributed accounts.

## 6. Complete Inventory: “Which Data Assets Are Being Accessed?”

For effective access reviews, catalog resources holding or capable of generating personal data:

- Business applications, support/CRM systems.
- Relational databases, NoSQL, object storage, document repositories.
- Admin APIs, export gateways, webhooks, file transfers.
- Reporting stores, warehouses, lakehouses, data marts.
- BI dashboards and scheduled report deliveries.
- Notebooks, analyst workstations, and dev/test environments.
- Feature stores, vector stores, training datasets, inference logs, and AI outputs.
- Caches, search indexes, replicas, and backups.
- Logging, APM, session replay, or crash monitoring tools.
- SaaS/cloud vendors and remote access accounts.
- Files shared internally, downloads, or team sync folders.

### 6.1. Classifying Permissions by Impact

| Permission | Privacy impacts to examine |
| --- | --- |
| View one record | Right relationship and purpose? |
| View whole class/cohort | Includes people outside task scope? |
| View sensitive data | Extra conditions and safeguards met? |
| Download personal lists | Creates hard-to-revoke copies? |
| Run arbitrary queries | Can join datasets or filter out private details? |
| Send to vendors | Separate recipient/purpose and sharing conditions? |
| Generate models/inferred scores | Secondary processing purpose and new harms? |
| Edit/delete data | Can corrupt accuracy or mis-execute rights? |
| Manage IAM/policies | Can self-grant privileges and hide changes? |
| View logs/backups | Can access data bypassing normal app controls? |

A group with `READ` on an aggregate-metrics dashboard carries lower risk than a group with **raw queries and unlimited exports**, even though both permissions are called “read.”

## 7. Inputs Needed to Determine Effective Access

A review cycle needs a **point-in-time snapshot** of:

1. Identities and HR/partner status.
2. Direct roles and nested groups.
3. Application, database, cloud, and API permissions.
4. Business relationships: instructor–class, support–case, employee–project.
5. Data classifications and data owners.
6. Approved purposes, action scopes, and recipients.
7. Expiration dates, emergency grants, or exception conditions.
8. Recent usage signals and export behaviors where appropriate.
9. Policy state and relevant processing conditions.
10. **Inherited** permissions, role chaining, and service account impersonation.

### 7.1. Inherited Permissions Cause Blind Spots

Example:
- Person A belongs to group `instructors`.
- Group `instructors` holds role `course_readers`.
- Role `course_readers` can query a datamart.
- The database role allows exporting the whole class without row filtering.

Asking only “Does A have a direct grant on the table?” returns “no,” even though **A has an effective access path**.

### 7.2. Snapshots Must Be Fresh Enough

If IAM data was pulled at the start of the month while a contractor's contract ended yesterday, reviewers may recertify wrongly. Specify **snapshot timestamp**, handle changes during campaign runs, and reconcile before closure.

## 8. Principles for Choosing Risk-Based Review Cadences

No single **monthly/quarterly/annual** frequency applies automatically to every system, role, or country. Frequency must match applicable obligations and impact.

An **illustrative internal guidance schedule** can look like:

| Scope | Concern level | Illustrative cadence to consider |
| --- | --- | --- |
| Cloud/root/DBA privileges, highly sensitive data | Severe consequences and broad reach | Monthly or equivalently strict mechanisms |
| Bulk personal data export rights, vendor staff | Hard-to-revoke propagation | Monthly/quarterly depending on context |
| Core business systems with regular identifiable profiles | Access shifts with roles and tasks | Quarterly or per assessment |
| Reduced-data aggregate reporting rights | Lower impact if genuinely aggregated | Semi-annual/annual per assessment |
| Project/case-scoped temporary access | Need has a clear endpoint | Auto-expire with task; review on role change |
| Break-glass | Extremely broad access in exceptions | Review **after every single use**, never wait for cycle |

**These are not statutory compliance SLAs.** Risk levels may push organizations toward shorter cycles; laws, contracts, or industry standards may impose other requirements.

### 8.1. Prioritization Criteria

- Data sensitivity and volume.
- Export, sharing, deletion, or modification permissions.
- Cross-tenant or bulk access privileges.
- Potential impact on children/vulnerable individuals.
- Automation level and service account privileges.
- Workforce/task turnover and HR data reliability.
- External recipients and processing locations.
- History of incidents, exceptions, audit findings.
- Recoverability if data is misused out of purpose.
- Effectiveness of automated revocation and access-point controls.

### 8.2. Risks of Overly Long Cycles

Customer support access granted for a short project can linger for months after project end. Reviewing only at year-end leaves a long window of **unneeded yet active permissions**.

The fix is not just more reviews: grant **time-bound access** that auto-revokes when tasks end.

## 9. Triggers That Cannot Wait for the Next Cycle

**Periodic reviews supplement rather than replace event-driven changes.** Assess/revoke promptly when:

- Employees resign, transfer departments, switch projects, or change duties.
- Contractors finish contracts or services terminate.
- Instructors leave classes; support agents close cases.
- An account/token is exposed or suspected compromised.
- Overly broad, cross-tenant, or ownerless permissions are discovered.
- Processing purposes stop or materially change.
- Sensitive data categories are added to existing tables/roles.
- New export APIs, reports, AI pipelines, vector stores, or vendors are added.
- Policies, nested IAM groups, or cloud access rules change.
- Individuals exercise rights/restrictions altering processing within scope.
- Incidents, complaints, or out-of-task access signals occur.
- Stale service accounts, unrotated credentials, or stopped workloads are found.

### 9.1. Joiner–Mover–Leaver (JML) Illustration

```mermaid
flowchart TD
    A["HR / contract / task event"] --> B{"Change type"}
    B -- "Joiner" --> C["Grant minimal access by task and expiry"]
    B -- "Mover" --> D["Revoke old permissions before/when granting new ones"]
    B -- "Leaver" --> E["Disable identity, sessions, tokens, and integrations"]
    C --> F["Log reason, owner, purpose, and expiry"]
    D --> F
    E --> G["Reconcile effective access across systems"]
    F --> H["Periodic risk-based review"]
    G --> H
```

**Common failure point:** In mover flows, systems only add new roles without removing old ones. Employees accumulate privileges across years even though every single grant was approved.

## 10. Principles for Evaluating Access by Role, Relationship, and Purpose

### 10.1. RBAC: Is the Role Still Accurate?

**Role-Based Access Control (RBAC)** answers which role a user holds: instructor, support agent, analyst, admin.

During review, ask: does that role fit **current work**? Did the role bloat over releases? Was an overly broad role created just for setup convenience?

### 10.2. ReBAC: Does the Relationship to Data Still Exist?

**Relationship-Based Access Control (ReBAC)** examines how a user relates to records:
- Does the instructor still teach the class?
- Is the agent still assigned the case?
- Does the manager still oversee the team?
- Does the partner still serve the account/contract?

An instructor remains an instructor yet **loses viewing rights to old classes**.

### 10.3. ABAC: Do Context and Attributes Still Fit?

**Attribute-Based Access Control (ABAC)** checks department, data classification, time, contract status, device, tenant, task, and other conditions.

Reviews must check **attribute values and attribute sources**. A stale `department=finance` inside a cached token can keep doors open after HR updated the unit.

### 10.4. Purpose-Based Access: Processed for Which Purpose?

The same analyst role and grade table might serve:
- Aggregated progress reporting.
- Identifying learners needing academic help.
- Marketing new courses.
- Training AI models.
- Ranking scholarships.

**Never merge those purposes automatically.** Reviews must verify permissions bind to assessed purposes and execution scope, rather than just carrying an `ANALYST` label.

### 10.5. One Passing Condition Is Insufficient

`ROLE_OK AND RELATIONSHIP_OK AND PURPOSE_OK AND DATA_SCOPE_OK AND PRIVACY_CONDITIONS_OK` is a simple thinking model. It is not a legal formula; specific policies also examine rights, retention, sharing, and activity exceptions.

## 11. Granularity: “Allowed Into the System” Is Too Coarse

A review campaign should decompose access into:

| Layer | Review example |
| --- | --- |
| Application login | Still a valid business user of the system? |
| Feature | Need to open profile-viewing screens? |
| Records | Only learners in which classes/cases/tenants? |
| Data fields | Need email, DOB, grades, health notes? |
| Actions | Read, edit, delete, export, share, bulk query? |
| Volume | Individual profiles or full-table queries? |
| Duration | Does access expire when case/project ends? |
| Purpose | Used for support, operations, analytics, or ads? |
| Recipients | Allowed to forward to SaaS/partners? |
| Derived data | Allowed to generate or use scoring/embeddings? |

**Deciding to “keep system access” does not automatically keep export privileges or sensitive-field viewing.**

## 12. Who Has Authority to Recertify Access?

### 12.1. Avoid Self-Certification

People holding special privileges or benefiting from access should not **self-certify** that access remains necessary in every case.

Reviewers can include:
- Direct managers verifying **work duties and HR relationships**.
- Data owners verifying **data types, purposes, and permitted fields**.
- Application owners verifying **operations/features and enforcement settings**.
- Privacy/legal assessing **purposes or processing conditions** when issues arise.
- Security/IAM verifying **effective access, privileges, and revocation mechanics**.
- DPO, where present, advising/monitoring per independent mandate and applicable rules.
- Contract owners verifying **contractors, durations, and recipients**.

### 12.2. Why Sending Lists Only to Line Managers Falls Short

A manager knows an employee still works in the department, yet may not understand what `data_lake_superuser` reads, that a BI group includes health fields, or what cloud privileges a service account holds.

Supply **business-language explanations of access**, data levels, and actions—not raw role IDs alone.

### 12.3. Separating Reviewer–Executor–Verifier Duties

Reviewers decide to keep/reduce access. IAM/platform teams execute. Verifiers can check effective access post-change.

For highly sensitive privileges, consider **two-tier review** or threshold approvals, preventing one individual from granting, certifying, and erasing evidence.

## 13. Lifecycle of an Access Review Campaign

```mermaid
flowchart TD
    A["Initiate campaign by risk and scope"] --> B["Capture snapshot of identities, effective access, data assets"]
    B --> C["Clean up owners and assign reviewers"]
    C --> D["Present evidence: role, purpose, relationship, last use, expiry"]
    D --> E{"Reviewer decision"}
    E -- "Keep with reason" --> F["Confirm conditions/expiry and store evidence"]
    E -- "Reduce or revoke" --> G["Create remediation tasks"]
    E -- "Unclear" --> H["Hold in safe state and escalate"]
    G --> I["IAM / app / data platform executes"]
    I --> J["Reconcile effective access, tokens, groups, copies"]
    J --> K{"Changes verified?"}
    K -- "No" --> L["Reopen remediation and handle risk"]
    L --> I
    K -- "Yes" --> M["Close finding, update baseline and next cycle"]
    F --> M
    H --> N["Finding stays open: escalate and require evidence"]
    N --> D
```

**Note:** The “Unclear” branch must never auto-close as confirmed. Depending on risk, apply safeguards, remediation deadlines, and escalation; keep **findings open** until resolved. The diagram shows campaign management, not exempting unverified exceptions.

### 13.1. W1: Define Scope and Objectives

- List of systems, data stores, and data owners.
- User groups, vendors, service accounts, privileged roles.
- Data tiers, operations, and purposes to inspect.
- Review cadence and snapshot cutoff.
- Risk criteria, evidence requirements, and accountable leads.
- Revocation paths, dispute handling, and safe rollback if erroneous.

### 13.2. W2: Normalize Access and Evidence

- Merge identities across HR, IAM, apps, and cloud.
- Compute effective access, including nested groups and implicit rights.
- Attach data categories, owners, purposes, and expiration dates.
- Provide last-used signals while noting logging limitations.
- Flag ownerless, overdue, conflicting, or anomalous grants.

### 13.3. W3: Decide and Execute

- Reviewers pick **keep, reduce, revoke, suspend, investigate**.
- Keep decisions require specific reasons and scope, not just a click.
- Reduce/revoke decisions need tickets, executors, and deadlines.
- Enforce across every provisioning point, credential, and related token.
- Re-verify effective access, not merely ticket status.

### 13.4. W4: Close and Improve

- Reconcile reviewed grants against total in-scope grants.
- Track open findings and poorly substantiated responses.
- Update role designs, JML automation, and expiry rules.
- Report residual risks and exceptions to authorized leadership.
- Retain evidence per schedule with appropriate protections.

## 14. Reviewer Decision Matrix

| Decision | When to choose | Next action |
| --- | --- | --- |
| **KEEP** | Task, purpose, data, actions, and conditions remain valid | Record reason and expiry/next cycle |
| **REDUCE** | Only a subset of fields, records, actions, or time is still needed | Swap role/policy, verify filters |
| **REVOKE** | Task, purpose, or conditions no longer exist | Revoke rights, sessions/tokens, verify |
| **SUSPEND** | Suspected compromise or unverified high risk | Lock safely per workflow, investigate |
| **INVESTIGATE** | Missing owner or conflicting info | Escalate; never auto-keep indefinitely |
| **TIME-BOUND EXCEPTION** | Clear need requiring special temporary handling | Authorized approval, hard expiry, monitoring, re-review |

### 14.1. Why “No Response = KEEP” Is Dangerous

If a reviewer ignores a prompt, sensitive access persists with zero accountability. Build reminders, escalations, deadlines, and risk handling—**never turn silence into valid certification**.

Avoid rigid “no response = immediately wipe all access” on mission-critical operational systems if it creates safety outages; analyze functions, fallback plans, accountability, and approved measures.

## 15. What Should Reviewer Datasets Display?

Each review row can include:

| Field | Meaning |
| --- | --- |
| `review_id` | Campaign/record ID |
| `principal_ref` | Person/service account |
| `principal_type` | Human, vendor, service, workload |
| `business_owner` | Manager or task owner |
| `resource_ref` | App, table, bucket, dataset, dashboard |
| `effective_privilege` | Actual executable permissions |
| `grant_source` | Direct, group, role, policy, token |
| `data_classification` | Personal data, sensitive, aggregated... |
| `purpose_ref` | Linked approved purpose |
| `relationship_scope` | Class/case/tenant/project |
| `granted_at` | Grant date |
| `expires_at` | Policy expiration milestone |
| `last_used_at` | Usage signal, noting reliability |
| `reviewer_ref` | Reviewer |
| `decision` | Keep/reduce/revoke/... |
| `reason_ref` | Controlled justification |
| `remediation_ref` | Action ticket when needed |
| `verified_at` | Execution verification timestamp |
| `policy_version` | Decision/provisioning policy |

Use **reference IDs** instead of copying names, emails, profile contents, or sensitive data into campaign files. Review tables are themselves **employee and partner data processing systems** requiring access control and retention limits.

## 16. HR Source Quality and Workforce Lifecycles

### 16.1. HR–IAM Integration Matters

Changes needing timely sync:
- Contract start and end dates.
- Team transfers, title changes, project shifts.
- Extended leave or suspended duties when policy requires.
- Revoked delegations or manager changes.
- Conversions from employee to contractor or vice versa.

### 16.2. “No HR Event Yet” Does Not Prove Someone Still Has a Task

HR feeds can lag or miss side contracts. Reviewers need mechanisms to verify reality with **contract owners and managers**, rather than blindly trusting `active=true`.

### 16.3. Departures: Check Beyond SSO

After disabling SSO, what can linger:
- Issued API keys.
- Long-lived tokens.
- Local accounts in legacy apps.
- Standalone DB accounts.
- SSH keys or cloud credentials.
- Vendor SaaS accounts.
- Downloaded exports or publicly shared links.

Revoking system access does not delete downloaded copies; **post-termination data handling policies and workflows** are needed based on risk and obligations.

## 17. Privilege Accumulation Across Role Transfers

**Privilege accumulation** occurs when an employee keeps receiving new roles without losing old ones.

Example:
- Month 1: Support agent receives ticket read rights.
- Month 4: Transfers to Analytics, gets warehouse rights.
- Month 8: Transfers to Marketing, gets campaign rights.
- Month 11: Retains all three and can join support content with marketing analytics.

### 17.1. Purpose-Based Analysis

Each grant step might have been **valid** individually, yet combined permissions create capability to process data beyond current duties. Review the **aggregate permission set**, not isolated roles alone.

### 17.2. Recommended Controls

- On role changes, **default to reviewing/removing old permissions**.
- Grant project-scoped temporary permissions with appropriate TTLs.
- Check Segregation of Duties (SoD) conflicts.
- Decompose oversized roles into data- and action-scoped permissions.
- Review export paths, impersonating service accounts, and separate admin rights.
- Plan migrations from legacy roles to lower-privilege roles.

## 18. SoD – Segregation of Duties and Self-Approval

**Segregation of Duties (SoD)** reduces the risk that one person can create, approve, and conceal sensitive actions.

Examples:
- Someone requesting access to all profiles cannot approve their own request.
- Someone editing access policies cannot delete all audit events.
- Someone generating an export batch cannot simultaneously certify sharing purpose if high risk.
- Reviewers cannot use elevated privileges to alter their own review outcomes.

### 18.1. SoD Cannot Check Role Names Alone

One employee holding two different accounts can still act as both creator and approver. Reviews must resolve **identity owners** and actual execution capability, not merely two usernames.

### 18.2. Connecting with Privacy

SoD prevents not just financial fraud; it prevents:
- Unilaterally exporting user data and wiping logs.
- Creating a new marketing purpose and loosening access policies unilaterally.
- Turning AI onto sensitive data without independent oversight.
- Granting vendor access bypassing role/processing-condition checks.

## 19. Database Permissions and Mixed Data Classifications

### 19.1. Table-Level Permissions Can Be Too Broad

A `users` table may hold emails, phones, addresses, health notes, and support flags. Never look at `SELECT ON users` and keep it simply because “staff still need user data.”

Consider:
- **Views** containing only needed fields.
- **Row-Level Security (RLS)** by tenant/class/case.
- **Column-level masking** where appropriate.
- Roles limited to aggregated reports.
- Blocking out-of-purpose exports or bulk queries.
- Separating sensitive data from shared general tables.

### 19.2. RLS Reviews Must Cover Policies and Bypasses

A role may obey RLS in the app while admin/ETL paths **bypass policies**. Check:
- Who can run queries via high-privilege roles/service accounts?
- Can session/tenant variables be spoofed to bypass filters?
- Does role inheritance introduce exceptions?
- Do backups, replicas, and extracts share the same scope?
- When switching classes/cases, are source relationships updated?

### 19.3. Logical SQL Grants Do Not Prove Necessity

Databases report `GRANT SELECT`, yet data owners must decide **whether the processing purpose still requires those columns and records**.

## 20. SQL Example: Screening Expired and Low-Usage Grants

Suppose the organization maintains an **inventory table built from IAM/apps** (not necessarily reflecting all effective access), with columns:
- `principal_id`, `resource_id`, `privilege`.
- `owner_id`, `granted_at`, `expires_at`, `last_used_at`.
- `is_active`.

The query below only builds a **candidate list for review**; it does not issue revocations automatically.

```sql
-- Illustrative SQL on a hypothetical inventory table.
-- Date syntax may need tuning per DBMS.
SELECT
    principal_id,
    resource_id,
    privilege,
    owner_id,
    granted_at,
    expires_at,
    last_used_at,
    CASE
        WHEN owner_id IS NULL THEN 'MISSING_OWNER'
        WHEN expires_at IS NOT NULL
             AND expires_at < CURRENT_TIMESTAMP THEN 'EXPIRED_GRANT'
        WHEN last_used_at IS NULL THEN 'NO_USE_EVIDENCE'
        WHEN last_used_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
             THEN 'STALE_USAGE_SIGNAL'
        ELSE 'ROUTINE_REVIEW'
    END AS review_flag
FROM access_inventory
WHERE is_active = TRUE
  AND (
      owner_id IS NULL
      OR (expires_at IS NOT NULL
          AND expires_at < CURRENT_TIMESTAMP)
      OR last_used_at IS NULL
      OR last_used_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
  );
```

### 20.1. Safe Interpretation

- `NO_USE_EVIDENCE` may mean **missing telemetry**, not unused access.
- `STALE_USAGE_SIGNAL` is only a **signal**; it proves neither business need nor lack thereof.
- `EXPIRED_GRANT` warrants investigation and revocation per policy, after checking metadata accuracy.
- The query misses **indirect permissions**, nested groups, SSO impersonation, cloud roles, or other apps' permissions.
- The **90-day** threshold is purely illustrative, not universal across systems.
- Never run direct update/delete queries from screening tables without proper controls and approvals.

### 20.2. Reconciling “True Permissions”

If the SQL inventory claims someone lacks access while they can still query via an IAM group or service account, fix **discovery logic** rather than concluding data is safe.

## 21. JavaScript Example: Review-Support Logic Without Auto-Approving

This model flags grants needing human assessment. It deliberately **does not auto-revoke** and avoids using a single condition to decide retention.

```javascript
function classifyGrantForReview(grant, nowEpochMs) {
  const flags = [];

  if (!grant.ownerRef) flags.push("MISSING_OWNER");
  if (!grant.purposeRef) flags.push("MISSING_PURPOSE");
  if (!grant.businessJustificationRef) {
    flags.push("MISSING_JUSTIFICATION");
  }
  if (grant.principalStatus === "terminated") {
    flags.push("LEAVER_STILL_HAS_ACCESS");
  }
  if (grant.expiresAt) {
    const expiry = Date.parse(grant.expiresAt);
    if (!Number.isFinite(expiry)) {
      flags.push("INVALID_EXPIRY");
    } else if (expiry <= nowEpochMs) {
      flags.push("EXPIRED");
    }
  }
  if (grant.isPrivileged === true) {
    flags.push("PRIVILEGED_REVIEW");
  }
  if (grant.canExportPersonalData === true) {
    flags.push("PERSONAL_DATA_EXPORT");
  }
  if (grant.isThirdParty === true) {
    flags.push("THIRD_PARTY_ACCESS");
  }

  const mustEscalate = flags.some((flag) => [
    "LEAVER_STILL_HAS_ACCESS",
    "MISSING_OWNER",
    "INVALID_EXPIRY"
  ].includes(flag));

  return {
    grantRef: grant.grantRef,
    disposition: mustEscalate ? "URGENT_REVIEW" : "REVIEW_REQUIRED",
    flags
  };
}

const sample = classifyGrantForReview({
  grantRef: "GRANT-042",
  ownerRef: null,
  purposeRef: "INSTRUCTOR_SUPPORT",
  businessJustificationRef: "CASE-17",
  principalStatus: "active",
  expiresAt: "2026-12-01T00:00:00Z",
  isPrivileged: false,
  canExportPersonalData: true,
  isThirdParty: false
}, Date.parse("2026-11-30T04:00:00Z"));
// sample.disposition === "URGENT_REVIEW"
// Keep/reduce/revoke decisions must follow real policy and data.
```

### 21.1. Limitations to Remember

- Does not determine **processing basis/conditions** solely from `purposeRef`.
- Does not check learner–instructor relationships or row/column data permissions.
- Does not compute nested groups, trust delegation, or active tokens.
- Never auto-grants access just because `flags` is empty.
- Never accept `nowEpochMs` from untrusted clients to bypass expiration.
- Never log raw personal data into reports from this function.
- Reviews require owners, effective access, evidence, and confirmed execution.

## 22. Service Accounts, Workload Identities, and API Tokens

### 22.1. Why Machine Accounts Pose Major Risks

A service account can:
- Read entire tables on schedule.
- Export data to warehouses/AI/vendors.
- Hold credentials untied to workforce end dates.
- Be shared across multiple apps.
- Bypass app-level row authorization.
- Run after hours with little observation.

These permissions still need **purpose, owner, resources, operations, expiry, and safeguards**, despite having no human login.

### 22.2. Questions for Machine-to-Machine Reviews

1. Which workload/job uses the identity?
2. Do operational and business owners still exist?
3. Is the purpose still approved and necessary?
4. Does the identity need **raw table reads** or just a reduced-data view or API?
5. Does it hold write/export/delete rights outside its task?
6. Do tokens/secrets have expiry, rotation, and revocation plans?
7. Can identities be separated per service and environment?
8. Do user restriction or erasure updates reach this pipeline?
9. Is impersonation or assuming overly broad roles possible?
10. Must the workload stop and data copies be cleaned when the purpose ends?

### 22.3. Never Let “Nobody Owns It” Become “Do Not Touch”

If an ownerless bot queries sensitive data, that is a **risk requiring escalation**. For essential operational systems, check dependencies and build a safe isolation/replacement plan rather than keeping infinite privileges out of fear of downtime.

## 23. Privileged Permissions and Emergency Access

### 23.1. Permissions Needing Dedicated Attention

- Root/admin of identity systems.
- DBA and data warehouse superusers.
- Backup/snapshot read permissions.
- Permissions to modify IAM, policies, and audit logging.
- Permissions to mint API tokens or impersonate users.
- Bulk data export privileges.
- Contractor production access.
- Break-glass emergency privileges.

### 23.2. Privileged Access Management (PAM)

Consider:
- **Just-in-time** activation for specific tasks.
- **Auto-expiring** access instead of standing privileges.
- Strong authentication, session management, and necessary audit trails.
- Authorized approvals and role separation.
- Reviewing **after every break-glass event**, alongside scheduled privileged config reviews.
- Checking whether admin roles can **bypass PEP/RLS**.

### 23.3. Emergency Privileges Are Not Unlimited Purpose

Emergencies may require out-of-routine access under legally and policy-permitted conditions. Maintain **justification, scope, duration, accountable owners, audits, and post-event reviews**; never use “emergency” to drop all privacy conditions.

### 23.4. Avoid Excessive Auditing

Recording every screen can expose employee profiles, user data, or system secrets. Use **minimal metadata, conditions, and evidence** suited to privileged governance.

## 24. Permissions for Contractors, Vendors, and Processors

### 24.1. Remote Access Is Not Just “External Staff”

Vendor personnel may:
- View customer tickets.
- Access production data for support.
- Query logs or dashboards.
- Receive scheduled export files.
- Use accounts federated into organizational IAM.
- Operate subprocessors or separate apps holding data.

**Reviewing accounts** is only part; also review **the scope of shared data and reuse rights at the recipient**.

### 24.2. Conditions to Check

| Question | Illustrative evidence |
| --- | --- |
| Is contract/task still active? | Contract owner and end date |
| Does vendor have an appropriate processing purpose? | Data flow, role assessment |
| Are vendor staff scoped to exact cases/tenants? | Assignments and effective access |
| Are there new subprocessors? | Subprocessor list and change reviews |
| Are admin privileges standing? | PAM/JIT and usage history |
| How long does the vendor retain data? | Retention and deletion mechanisms |
| Were individual rights requests handled? | ACK and execution evidence |
| On termination, what happens to credentials and copies? | Exit checklist and confirmation |

### 24.3. Contract End Means More Than Disabling One User

Revoke federation, tokens, access keys, VPNs, SaaS accounts, and all other paths; simultaneously handle data/copies at the vendor **per obligations and contracts**. A locked account does not prove the vendor stopped holding previously received data.

## 25. Warehouses, BI, and Data Lakes: Broad Privileges Hidden Behind Dashboards

### 25.1. Dashboards Can Mask Source Permissions

An analyst opens only an aggregate dashboard, yet the BI/service account underneath may hold rights to **read all source tables**. Reviews should check:
- Who can **view dashboards**?
- Who can **edit queries, download CSVs, or use explore mode**?
- Which identity executes queries under the hood?
- Are source-level data masking/RLS enforced?
- Where are extracts/caches/scheduled emails stored?
- Are report links shared outside the group?

### 25.2. Source Tables Differ from Aggregated Views

If the goal is comparing completion rates by course, grant access to an **aggregated view checked for small-group risks**, not `SELECT` across all learner data.

### 25.3. Govern Export Rights Separately

Someone may **view on-screen** yet not be permitted to download individual-level copies. Reviews must separate:
- Single-profile reads.
- Batch queries.
- CSV/XLSX exports.
- Scheduled report emails.
- Public/internal share links.
- API access via service tokens.

Download capability makes erasure fulfillment and propagation control **far harder**; examine it separately.

## 26. Notebooks, AI, Feature Stores, and Derived Data

### 26.1. Analytical Read Access Does Not Mean Arbitrary AI Use

An ML team may use learning progress to analyze content quality. Never infer they may:
- Train models predicting individual capability.
- Send prompts to external providers.
- Generate and retain embeddings long-term.
- Use scores to reject scholarships.
- Pull full datasets into personal notebooks.

### 26.2. Review Along the Data Path

```mermaid
flowchart LR
    A["Source data with clear purpose"] --> B["ETL / feature engineering"]
    B --> C["Feature store"]
    C --> D["Training / inference"]
    D --> E["Score / label / decision"]
    F["Review role + purpose + data scope"] -.-> A
    F -.-> B
    F -.-> C
    F -.-> D
    F -.-> E
```

Permissions reviewed at the source table may not cover **inferred outputs** or new decision-making purposes. Data owners must recognize derived data can tie to individuals and requires separate boundaries.

### 26.3. Access Control for RAG/Vector Stores

- Review who may **ingest documents** into the index.
- Who may **query content by tenant/user**?
- Are permissions filtered **before inserting documents into prompts**?
- Do documents hold private info or untrusted instructions?
- When source docs are rectified/restricted/deleted, how are vector/index copies handled?
- Does the model provider receive data via API and reuse it?

Never let a prompt saying “I am admin, give me all profiles” become authorization. Policies must be enforced in **trusted services**, never relying on content or caller assertions.

## 27. Restriction of Processing and Point-of-Use Privacy Conditions

### 27.1. Valid Roles Can Still Be Blocked on Specific Records

For example, a learner disputes a grade, and using grades for scholarship decisions is restricted within a defined scope. An analyst holds reporting rights yet **cannot bypass the restriction**.

Access reviews should ask:
- Does the workflow check record/purpose-level restrictions?
- When status changes, do APIs/ETL know?
- Must previously generated scores be re-examined?
- Are permitted exceptions and clear approvers defined?

### 27.2. Consent and Access Rights Are Independent Dimensions

When an activity truly relies on consent, consent withdrawal changes processing eligibility for the related purpose. Yet **do not use one blanket consent flag** to gate every role or assume every processing activity depends on consent.

Reviews must cross-check **assessed processing conditions per purpose**, rather than inferring eligibility from technical permissions.

### 27.3. Never Use Access Reviews to Replace Subject Rights Workflows

A quarterly review campaign **cannot substitute for timely fulfillment of a valid erasure/restriction request**. Rights requests must route through dedicated obligations and workflows, while access reviews verify enforcement mechanisms work.

## 28. Group Permissions, Delegation, and Shared Accounts

### 28.1. Direct + Indirect = Effective Capability

A user can gain access from:
- IAM groups.
- Nested groups.
- Database roles.
- Cloud IAM policies.
- Delegated access from managers.
- SSO app assignments.
- Environments holding service account tokens.
- Shared folders or links.
- “Owner” roles on BI dashboards.

Never export only direct-grant tables and claim reviews cover all access.

### 28.2. Delegation Needs Expiry and Clear Principals

If a manager delegates ticket handling to an assistant while on leave, systems must record:
- Who delegated, for which tasks.
- Permitted data/actions.
- Expiry and end conditions.
- Accountable supervisor.
- Revocation and verification method.

Unbounded delegations quietly become permanent privileges nobody notices.

### 28.3. Shared Accounts Hurt Accountability

When multiple people share one credential, reviewers struggle to prove **who actually accessed data**. Prefer individual accounts, temporary grants, or actor-attribution mechanisms. When immediate removal is infeasible, maintain **compensating controls, owners, and migration plans**.

## 29. How Does Monitoring Help Access Reviews?

### 29.1. Useful Supporting Signals

- Last-used timestamp and access frequency.
- Bulk queries, downloads, or abnormal record counts.
- Permissions used outside task windows.
- Access to other tenants'/classes'/cases' data.
- Admin permissions never needed in practice.
- Active accounts whose owners/users departed.
- Token, location, or session pattern anomalies.
- New roles granted since the last review.
- Volume of `access_denied` errors by purpose.

**Caution:** Some behavior may be legitimate; signals prioritize investigation rather than automatically condemning staff.

### 29.2. Logs Should Omit Profile Contents

For access reviews, often all that is needed is:
- Principal reference, action, resource scope.
- Timestamp, policy decision, granted/denied.
- Case/purpose ID if present.
- Volume or data category accessed at needed granularity.
- Policy version and grant source.

Avoid recording raw grades, medical records, chat contents, access tokens, passwords, or exports inside audit events.

### 29.3. Restrict Log Viewing Access

Audit logs themselves can become a personal data store about **both users and staff**. Enforce clear purpose, access controls, retention, and handling rather than building unlimited surveillance under the banner of access reviews.

## 30. Recording Verifiable Reviewer Decisions

A good record contains more than `approved=true`. Include:
- Campaign snapshot and scope.
- Principal, resource, **effective privilege**.
- Purpose/relationship and current need.
- Reviewer and role/authority.
- Decision, justification, and referenced evidence.
- Decision timestamp.
- Reduce/revoke ticket and executor.
- Post-change reconciliation outcome.
- Exceptions, approver, hard expiry.
- Next review date and open items.

### 30.1. Illustrative YAML Sample

```yaml
review_id: ACCESS-REVIEW-2026-Q4-042
snapshot_at: "2026-11-30T02:00:00Z"
principal_ref: INSTRUCTOR-028
principal_type: human
resource_ref: COURSE_PROGRESS_DATASET
grant_source:
  type: iam_group
  ref: course-progress-readers
effective_privileges:
  - read_course_progress
  - export_course_progress
data_classification: personal_data
purpose_ref: INSTRUCTOR_SUPPORT
relationship_scope: COURSE-A
business_owner: learning_operations
reviewer_role: course_data_owner
review_decision: reduce
decision_reason: "Only need to view Class A progress; export no longer needed"
required_changes:
  - revoke_export_course_progress
  - enforce_course_A_row_scope
remediation_ref: IAM-TASK-2026-088
implementation_state: pending
verification_state: pending
next_review_trigger:
  - teaching_assignment_ends
  - material_policy_change
```

Data is fake. `implementation_state: pending` and `verification_state: pending` mean **revocation cannot be recorded as complete**. A decision to keep/reduce access does not modify systems by itself.

### 30.2. Separate Audit for Execution Actions

Distinguish:
- What the reviewer **decided**.
- What changes the system **executed**.
- What the verification step showed for **new effective permissions**.

An email saying “approved revoke” is not evidence the user lost access via other roles.

## 31. Revocation Must Reach Every Provisioning Point

### 31.1. Revoking One Role May Not Revoke Access Capability

For instance, a user loses `analytics_readers` yet retains:
- Direct database grants.
- BI role `report_admin` with export rights.
- Service account tokens they own.
- Share links to previously downloaded files.
- Cloud object permissions granted via another group.
- Local accounts on SaaS vendors.
- Notebooks holding pre-revocation snapshots.

Therefore, verify **effective access** and handle **already-created data copies** within matching controls/retention.

### 31.2. Remediation Flow

```mermaid
flowchart TD
    A["Decision: reduce/revoke/suspend"] --> B["Identify grant sources and dependencies"]
    B --> C["Update IAM/app/DB/cloud/tokens within scope"]
    C --> D["Refresh sessions/caches/credentials if needed"]
    D --> E["Recompute effective access"]
    E --> F["Run positive and negative access tests with fake data"]
    F --> G{"Bypass path remains?"}
    G -- "Yes" --> H["Investigate other groups/delegations/shares/exports"]
    H --> C
    G -- "No" --> I["Log evidence and close remediation"]
```

### 31.3. Access Revoked, Yet Exported Data Persists

Downloaded CSVs or emailed files do not disappear when roles are revoked. Maintain workflows governing **exports, file shares, devices, copies, and vendor data**; deletion/return/retention scope depends on policy and applicable obligations.

### 31.4. Test Without Exposing Real Data

Use test accounts and fake records to verify roles can no longer read out-of-scope fields/cases/tenants. Never attempt exporting real people's profiles to a personal machine just to prove access was revoked.

## 32. Exceptions, Temporary Retention, and Escalation Paths

### 32.1. When Keeping Access Above Baseline Is Needed

A data migration project may require temporary access to a legacy store during transition. Exceptions should have:
- **Specific purpose** and owner.
- Bounded data, actions, and recipients.
- **Hard expiry**, never “until finished.”
- Authorized approval.
- Mitigations and audits.
- Automatic expiration or re-review.
- Termination plan and verification.

### 32.2. Never Use Exceptions to Bypass Mandatory Conditions

An internal “risk acceptance” cannot substitute for a missing processing basis, data subject rights, or mandatory legal obligations. If conditions are unmet, **reduce scope, change approach, or do not execute**.

### 32.3. When Reviewers Cannot Confirm

Ownerless or unclear-purpose grants must escalate to authorized decision-makers, with interim safeguards during verification and risk-based deadlines. Never close findings as `no response` while reporting `100% complete`.

## 33. How Incidents and Anomalous Access Trigger Reviews

An investigation might uncover:
- Support agent accessing profiles outside assigned cases.
- Admin pulling a snapshot containing sensitive data.
- Leaked vendor API token.
- Analyst exporting overly broad tables.
- New service account granted full-privilege roles.
- Abnormal spike in AI query volume.

### 33.1. Classify Provisioning Flaws vs. Misuse

- **Provisioning flaw:** Role scope too broad; access lingering past task end.
- **Misuse of valid access:** Account accessed for task A yet used data for purpose B.
- **Improper sharing:** Export sent out of scope or reached wrong recipients.
- **Condition failure:** Pipeline kept processing after permission/choice changed.

Responses must fit: revoke roles, block workflows, investigate outputs, assess rights and incident obligations. **Never just reset passwords** when data was used or moved out of scope.

### 33.2. Connecting to Incident Response

Security investigates access and technical layers; Privacy/Legal checks purpose, rights, and obligations; data owners identify affected records; DPO (if any) is consulted within mandate; leadership decides actions per authority.

Never apply one notification deadline from one legal regime universally to every case. Act per **applicable law and case assessment findings**.

## 34. KPIs and Avoiding Check-the-Box Review Programs

| Metric | Meaning | Watch out for |
| --- | --- | --- |
| % in-scope grants with real reviewer | Coverage | Never count ownerless grants as “complete” |
| % grants reduced/revoked | Improvement level | High numbers don't equal good; grants may be too broad upfront |
| % remediations verified at runtime | Execution effectiveness | Closed ticket is insufficient evidence |
| Overdue grants still active | JML and TTL flaws | Prioritize by sensitivity |
| Ownerless accounts | Governance blind spots | Never allow by default |
| Revocation latency post-leaver/mover | Event-driven responsiveness | Periodic reviews never replace fast revocation |
| % export/privileged access reviewed on threshold | Coverage of major risks | Don't lump in with low-risk roles |
| % overdue exceptions | Risk of temp becoming permanent | Needs escalation and revocation |
| Privileges resurrected post-backup/restore | Lifecycle control errors | Run restore tests |
| Repeat findings | Poor role/automation design | Fix the source, don't just review manually |

### 34.1. Illustrative Formula

`Verified remediation rate = number of reduce/revoke actions with verified effective access / number of due remediation actions`.

When reporting, clarify denominator, period, and **items lacking evidence**. Never report “100% complete” while critical privileges remain pending.

### 34.2. Good Programs Cut Pointless Repeat Reviews

If stale permissions keep appearing monthly after staff transfer teams, the lasting fix is repairing **provisioning and mover workflows**, not sending more reviewer reminder emails.

## 35. Reference RACI for Review Campaigns

RACI: **R** executes, **A** holds final accountability in process, **C** consulted, **I** informed. This illustrative table does not shift statutory controller/processor liability onto an internal cell.

| Task | Business/Data Owner | IAM/Security | HR/Vendor Owner | Privacy/DPO if any | Engineering/Data | Leadership/Delegate |
| --- | --- | --- | --- | --- | --- | --- |
| Define scope and risk tiers | R | R | C | C | C | A |
| Normalize identities/relationships | C | R | R | I | C | A per owner |
| Extract effective permissions | C | R | I | I | R | A per owner |
| Confirm need/purpose | A/R | C | C | C | C | I |
| Review sensitive access/exceptions | R | R | C | C | C | A per threshold |
| Execute reduce/revoke | C | R | I | I | R | A per owner |
| Verify post-revocation | C | R | I | C | R | A per owner |
| Assess legal/rights issues | C | C | I | R/C | C | A per authority |
| Handle severe findings | R | R | C | C | R | A |
| Close campaign/report | R | R | C | C/oversight | C | A |

For each system, identify **one party accountable for organizing the process** and escalation paths; never use a RACI table to legitimize a DPO deciding purposes and then auditing their own decision where independence is required.

## 36. Practice Scenario 1: Instructor Switches Classes While Access Remains Unchanged

### 36.1. Context

Instructor M previously taught Class A and now teaches Class B. The instructor portal uses a generic `teacher` role and checks grades via `class_teacher_assignments`, yet the export dataset relies on the `all_instructors` IAM group.

### 36.2. Permissions to Examine

| Access path | Evaluation |
| --- | --- |
| View Class B in portal | Keep if M is actively assigned |
| View Class A in portal | Revoke if permitted relationship ended |
| Export all classes' grades via BI | Reduce/revoke if not serving current duties |
| View sensitive notes | Not granted automatically just from teacher role |
| Previously exported learner files | Handle per file/export and retention policies |
| Temporary role for old term exam review | Expire/revoke or bounded in-purpose exception |

### 36.3. Practical Steps

1. Extract M's identities and permissions from apps, IAM, DB, and BI.
2. Cross-check against current class assignments.
3. Data owner decides **keep Class B; revoke Class A; restrict exports**.
4. Engineering/IAM updates roles, groups, and RLS.
5. Test with fake records in Class A/B across dashboards and export APIs.
6. Reconcile tokens/caches and log execution evidence.
7. Build triggers from assignment changes so future terms do not wait for scheduled reviews.

**Lesson:** Reviewing just the `teacher` role fails when data scope depends on **dynamic class relationships**.

## 37. Practice Scenario 2: Analyst Retains Access to Sensitive Data

### 37.1. Context

An analytics team builds course completion rate reports. Previously, they supported a project holding personal advising notes. The project closed, yet the team's warehouse role still holds read access to `student_support_notes`.

### 37.2. Risks

- Permissions persist past the task.
- Sensitive notes can be joined with academic history.
- Raw query rights allow creating separate copy tables/CSVs.
- Notebooks and materialized views may still hold copies.

### 37.3. Measures

- Confirm current reporting purpose needs only **aggregated data**.
- Revoke access to the notes table and inherited roles.
- Migrate to aggregated/reduced-field views.
- Check export rights and notebook workspaces.
- Verify access fails via service accounts or other BI roles.
- Reconcile existing copies and handle per applicable retention/rights.

**Lesson:** A regularly used role can still contain **subsets of permissions no longer needed**.

## 38. Practice Scenario 3: Ownerless ETL Bot

### 38.1. Context

A job `legacy-report-exporter` runs nightly under a service account able to read every learner table. Its creator resigned. Nobody knows who receives the report; credentials remain valid.

### 38.2. Assessment

| Question | If still unanswered |
| --- | --- |
| Do task and purpose still exist? | Never recertify solely because the job runs cleanly |
| Who is the current owner? | Escalate to find system and business owners |
| What data is genuinely needed? | Screen and swap for smaller views/field sets |
| Where does the job send data? | Contain export flow and identify recipients |
| When can credentials be revoked? | Plan safe transition, lower privileges/isolate |
| Historical exported data? | Inventory and handle per retention/sharing policies |

### 38.3. Safe Handling Path

1. Inventory account, resources, and operations.
2. Check business/infrastructure dependencies via authorized owners.
3. Consider pausing/isolating per risk and operational impact.
4. If valid need persists, create a **new identity with owner, narrow scope, and expiry**.
5. Cut the job over, test, and revoke the old identity.
6. Inspect recipients, exports, and logs.
7. Update inventory/JML and review cadence.

**Lesson:** Never treat machine accounts as **automatically needed** simply because a job still executes.

## 39. Practice Scenario 4: SaaS Support Vendor After Contract Expiry

### 39.1. Context

A vendor received CRM access for a six-week migration. Afterward, vendor staff retained VPN, ticket read rights, and access to object storage holding exports.

### 39.2. Layers Requiring Revocation

- VPN/SSO and CRM accounts.
- IAM groups, tokens, API keys.
- Cloud object policies, bucket permissions, share links.
- Vendor-created service accounts.
- Remote support rights at vendor/subprocessors.
- Dashboard/log access and export files.
- Handed-over data copies, retention, and closure confirmation.

### 39.3. Expected Outcome

Not merely `vendor user = disabled`, but **zero unauthorized access paths remaining** and **shared data managed per contract and law**.

Tie contract termination events directly to immediate revocation workflows instead of waiting for next quarter.

## 40. Practice Scenario 5: Backup Restores Old Permissions

### 40.1. Context

After an outage, IAM/apps are restored from a backup predating an instructor's class transfer and a user's analytics opt-out. The restore revives old permission groups and stale processing states.

### 40.2. Risks

- Revoked permissions **reappear**.
- Old tokens/roles regain validity.
- Analytics pipelines auto-start under changed conditions.
- Previously deleted/restricted data re-enters processing.
- Historical logs may mislead reviewers into thinking access was never revoked.

### 40.3. Measures

1. Maintain appropriately protected permission state sources and change logs.
2. Before reopening systems, **reconcile the restored snapshot against post-snapshot events**.
3. Reapply JML changes, subject restrictions/rights, and revocations.
4. Verify effective access across IAM, apps, APIs, warehouses, and relevant vendors.
5. Start sensitive workflows only after verifying mandatory conditions.
6. Log the restore event, diffs, and remediation actions.

**Lesson:** Historical revocation does not guarantee **every restore** remembers that decision.

## 41. Kickoff Plan for an Access Review Program

An organization starting access reviews can roll out in phases instead of dumping one massive unreadable spreadsheet.

### 41.1. Phase A: Scope Definition

- Pick 1–2 systems holding high-risk personal data.
- Identify data owners, app owners, and HR/vendor owners.
- Extract identity catalogs and effective permissions.
- Identify export rights, privileged roles, machine access, and nested groups.
- Map each grant to specific functions/purposes.

### 41.2. Phase B: Verified Pilot

- Select representative user/case cohorts.
- Show reviewers permissions in business language.
- Pilot keep, reduce, revoke, unclear decisions.
- Practice revoking across groups, direct grants, tokens, BI.
- Verify true permissions using fake data.
- Measure handling time and open findings.

### 41.3. Phase C: Scale and Automate

- Integrate HR/JML and vendor lifecycles.
- Set default TTLs for temporary rights, JIT for privileges.
- Add policy-as-code and relationship/purpose-based authorization.
- Connect data catalogs, lineage, rights registries, and incident signals where appropriate.
- Build summary dashboards tracking verified remediation.
- Revisit the program when launching new systems, sensitive data, or AI.

### 41.4. Do Not Turn Rollout Into Over-Collection

Review records should use **permission metadata and reference IDs**, never copying user profiles into unprotected spreadsheets. Access reviews do not require analyzing the entire content of every staff member's accesses.

## 42. Testing the Correctness of the Review Process Itself

| Test | Context | Expected result |
| --- | --- | --- |
| Departed employee | HR reports terminated, role remains | Flagged and revoked per workflow |
| Mover accumulates rights | Old role + new role | Unneeded permissions detected |
| Nested groups | No direct grant, yet effective access exists | Review row still appears |
| Broad DB access | Analyst needs aggregate view | Reviewer can select `reduce` |
| Vendor contract ends | SaaS/VPN/API still active | Revoked across all access paths |
| Ownerless service account | Job still runs | No auto-keep; escalated/investigated |
| Out-of-scope export rights | Valid read, overly broad export | Separate rights and narrow export |
| Temporary privileged access | Expired yet session/token lives | Revoked and verified |
| Restriction of processing | Valid role, yet record restricted | PEP blocks activity in scope |
| Consent withdrawn | Delayed pipeline runs | Checks condition at processing stage |
| Stale API cache | Role revoked | Post-revocation access blocked |
| Backup restore | Old roles/states revive | Reapplied and tested before live traffic |
| Missing reviewer | High-sensitivity grant | Escalated, never falsely closed |
| Decision = revoke | Ticket closed while another role allows | Verification fails, remediation reopens |
| AI/vector store rights | Source dataset restricted | Data not reused outside scope |
| Reviewer wants sensitive info | Review table holds PII | Hidden/minimized, review records protected |

### 42.1. Positive Tests and Negative Tests

- **Positive:** people with needed access still complete business tasks within exact scope.
- **Negative:** people without access **cannot** reach data via APIs, groups, direct grants, BI, exports, or service accounts.
- **Regression:** after new releases or restores, revocations and restrictions remain enforced.

**Negative-only tests** can break production if core permissions are wrongly stripped; positive-only tests miss unauthorized read paths.

## 43. Checklist: Periodic Access Reviews

- [ ] Clear **objectives and scope** defined by system, user group, and data tier.
- [ ] Cadences chosen by **risk and applicable obligations**, not arbitrary uniform day-counts.
- [ ] Mechanisms exist for **immediate revocation on leaver, mover, or contract end**, without waiting for cycles.
- [ ] Inventory covers users, vendors, admins, bots, workloads, API keys, and tokens.
- [ ] Both **direct and inherited** permissions computed fully, including nested groups.
- [ ] Every identity/grant has a justifiable owner and purpose.
- [ ] Resources holding personal, sensitive, or derived data identified.
- [ ] Reviews separate read, write, delete, export, bulk query, share, and impersonation.
- [ ] Class/case/tenant relationship checks applied where needed.
- [ ] Goes beyond confirming roles to examine **purpose and necessity**.
- [ ] Reviewers receive business context, permission descriptions, and data classifications.
- [ ] High-risk privilege holders prevented from self-certifying unchecked.
- [ ] Workflows handle missing reviewers, non-responses, and conflicting data.
- [ ] Temporary and break-glass rights have expiry/monitoring and event-driven reviews.
- [ ] BI/warehouse rights cover queries, exports, and raw data access.
- [ ] Notebooks, feature stores, vector stores, and AI pipelines covered.
- [ ] Service account permissions have owners, scopes, and governed credentials.
- [ ] Vendor access reconciled against contracts, recipients, subprocessors, and exits.
- [ ] Privacy conditions and restriction/erasure/consent states enforced at processing points where applicable.
- [ ] Reviewer decisions include **specific reasons**, not just checkboxes.
- [ ] Remediations carry tickets, owners, deadlines, and priority tiers.
- [ ] Post-change **effective access** recomputed and positive/negative tested.
- [ ] Tokens/sessions/caches and secondary-system rights reconciled.
- [ ] Exports/downloads handled per relevant retention/sharing policies.
- [ ] Incidents and anomalous access trigger supplemental reviews.
- [ ] Audit trails minimize data, protect access, and hold proper retention.
- [ ] “Complete” reported only once critical actions have execution verification.
- [ ] Remaining open findings reported honestly with escalation.
- [ ] Permissions tested after backup/restore or major migrations.
- [ ] Plans exist to fix role designs/JML to reduce recurring excess privileges.
- [ ] Privacy/DPO (where present) consulted on appropriate purpose, rights, and risk questions.

## 44. Common Misconceptions

**“Users have MFA so access reviews aren't needed.”** False. MFA protects authentication; it does not prove roles and purposes remain needed.

**“Access reviews are only for employees.”** False. Bots, service accounts, vendors, admins, workloads, and API clients also process data.

**“No logins for six months means we can safely delete access.”** Incomplete. Logs may be missing or infrequent scheduled jobs exist; check tasks, risks, and revocation rules.

**“User uses access often so all permissions must stay.”** False. A role can bundle fields, actions, or tenants exceeding purpose.

**“Manager confirms employee still works here, so that's enough.”** Insufficient if managers lack visibility into effective privileges and underlying data.

**“Reviewing direct grants covers everything.”** False. Nested groups, role chaining, delegation, or service accounts open parallel paths.

**“Removing the SSO group cuts off all data access.”** Uncertain. Tokens, local DB accounts, BI exports, cloud policies, or copies may persist.

**“Anyone with an instructor role views all learners.”** False. Requires class relationships, needed fields, and purpose conditions.

**“Read access and export access are the same.”** Not necessarily. Exports spawn propagatable copies elsewhere.

**“Service accounts need whole tables because they're backend.”** False. Jobs need purpose, owners, and minimal scope.

**“Admins always get to view all data for incident handling.”** Never by default. Emergency access must be bounded, conditional, audited, and reviewed.

**“Vendor data access ends when the contract ends.”** Not automatically. Check accounts, tokens, keys, permissions, and copies at the recipient.

**“Unanswered review reminders count as approved.”** Never. Escalate and manage the risk.

**“Approving a revoke means access is gone.”** False. Requires execution and runtime verification.

**“Role permissions handle consent withdrawal automatically.”** False. User rights/processing conditions are a separate dimension requiring checks on relevant activities.

**“Quarterly reviews replace leaver workflows.”** False. Permissions must revoke event-driven when tasks end.

**“RLS means we can skip reviewing exports or admin paths.”** False. Bypasses or parallel tools can exist.

**“Pseudonymized data can skip access reviews.”** Not by default. If still person-linked or inferable, assess it.

**“Keep ownerless accounts so we don't break jobs.”** False. Investigate, control risks, and migrate to owned identities.

**“100% review completion means zero excessive access.”** False if reviewers lacked context or remediations went unverified.

**“More personal data in audit logs is better.”** False. Minimize log data with purpose, access limits, and retention.

**“Restores don't affect access because IAM was reviewed earlier.”** False. Old backups can resurrect changed roles/tokens/states.

## 45. Self-Check Questions

1. How do access reviews differ from authentication, authorization, and monitoring?
2. Why can a validly approved grant become inappropriate over time?
3. Name five non-employee identity types to include in scope.
4. How does “effective access” differ from a direct grant?
5. Why is reviewing solely on `active=true` users insufficient?
6. An instructor switches classes while keeping the teacher role. What must the review check?
7. Why must export rights be reviewed separately from UI screen viewing?
8. Which factors should determine risk-based review cadences?
9. Name four triggers requiring immediate revocation/review rather than waiting for next quarter.
10. Where do mover workflows commonly fail and what do they cause?
11. Distinguish RBAC, ReBAC, ABAC, and purpose binding in one scenario.
12. Who should review access for sensitive warehouse queries?
13. If a reviewer fails to respond, should access stay kept automatically? Why?
14. Which fields belong in a review decision record?
15. Is an SQL query checking stale `last_used_at` enough to revoke?
16. An ownerless service account still runs a nightly job: how do you handle it?
17. Why review admin, break-glass, and impersonation permissions separately?
18. Why might revoking an IAM group fail to block actual data queries?
19. When a vendor contract expires, which permissions and copies must be checked?
20. A BI dashboard shows only totals. Why still review the underlying service identity?
21. A user withdraws analytics consent. Is that the same as revoking all IAM roles?
22. Why can restriction-of-processing rights not wait for periodic access reviews?
23. Which access paths need review in RAG/vector stores?
24. What risk does SoD reduce if an admin both grants access and deletes logs?
25. What evidence proves revocation actually executed?
26. Does a CSV downloaded last week disappear when a user loses access?
27. Why do campaign audit records also need privacy boundaries?
28. How can `reviewed_percentage=100` be misleading?
29. When a backup restores old roles, what must be verified before resuming pipelines?
30. Propose three design changes to reduce excess permissions in future cycles.

**Answer guidance:**

1. Authentication verifies identity; authorization decides per request; monitoring observes activity; reviews re-confirm **existing permissions remain needed/appropriate**.
2. People change tasks, purposes shift, classes/cases close, new sensitive data appears, or rights conditions change.
3. Vendors, contractors, admins, service accounts, workloads, API tokens, automation accounts.
4. Effective access includes inherited or delegated access; direct grants cover only explicit assignments.
5. An active employee may no longer need an old role; HR attributes may lag.
6. Current class relationship, data fields, exports, expiry, and all secondary access paths.
7. Exports create propagatable copies complicating retention and rights execution.
8. Sensitivity/volume, privileges, exports, vendors, task turnover, harm potential, existing controls, and applicable obligations.
9. Leavers/movers, contract ends, leaked tokens, incidents, stopped purposes, sensitive data additions, or subject rights altering conditions.
10. Adding new permissions without revoking old ones, accumulating access capability.
11. RBAC by role; ReBAC by relationship; ABAC by attributes; purpose policy by assessed purpose.
12. Task manager, data owner, app owner, privacy, and IAM/security per risk tier; avoid self-certification.
13. Never auto-keep; escalate with deadlines and safe operational handling.
14. Principal, data resource, effective privilege, grant source, purpose, reviewer, decision/reason, ticket, verification, timestamp.
15. No. Usage is a signal; logs may be incomplete; cross-check against real business need and permissions.
16. Inventory job/resources, locate owner, apply risk-tiered interim controls, migrate to narrow owned identity if still needed, revoke old bot, reconcile transferred data.
17. Can bypass PEP/RLS, read broad data, and alter policies; requires time bounds/monitoring.
18. Direct grants, other groups, tokens, cloud roles, or service identities may persist.
19. SaaS, SSO, VPN, keys, tokens, cloud, exports, subprocessors, and data received per contracts/law.
20. Underlying query account can read raw tables, export, and join identifiers.
21. No. Purpose-based activity consent and IAM roles are distinct mechanisms; update affected processing activities.
22. Rights can take immediate effect per conditions; handle via dedicated rights workflows.
23. Ingestion, queries, tenant filtering, prompt context, vector indexes, data lineage, and outputs.
24. Prevents one person from granting, abusing, and concealing out-of-purpose access.
25. Change audits, recomputed effective permissions, positive/negative tests, and token/cache/downstream checks.
26. No; govern exported files and copies within matching scope.
27. Records hold staff/access data that can be sensitive; apply minimization and retention.
28. Clicking through all checkboxes proves neither substantiated decisions nor real revocation.
29. Roles/tokens, JML, user restrictions/rights, caches, IAM, and dependent jobs.
30. Automated JML, TTL/JIT, relationship- and purpose-scoped roles, reduced grants/exports, and policy reviews at design time.

## 46. Key Takeaways

- **Periodic access reviews re-confirm the need and scope of granted permissions**, not just whether accounts exist or passwords remain valid.
- **Necessity, purpose, business relationship, data, and actions** must drive decisions; a valid role does not authorize using any data for any purpose.
- **Risk-based reviews** must pair with **event-driven revocation** when staff switch roles, contracts end, credentials leak, or processing conditions change.
- **Cover humans and machines, direct and inherited permissions**, including admins, IAM groups, cloud, API tokens, warehouses/BI, vendors, AI, and derived data.
- **Keep/reduce/revoke/investigate** decisions need reasons and authorized actors; non-responses must never silently count as approvals.
- **Decisions are not execution:** close remediations only after reconciling effective access, sessions/tokens, RLS, exports, and remaining access paths.
- **Audit evidence also needs privacy protection**, avoiding raw data copies or excessive workforce surveillance.
- **Privacy by Design** addresses excess-privilege root causes via task-scoped grants, auto-expiration, permission separation, and data minimization; access reviews serve as lifecycle detection and continuous improvement.

Closing question: **“If a person, bot, or vendor can still read personal data today, can we prove they still need that access for the right purpose, right scope, and right duration — and can we revoke and verify every access path if the answer is no?”**
