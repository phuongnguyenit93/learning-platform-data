# Data Access Review

Organizational data typically resides in many places: operational databases, data warehouses, analytics platforms, cloud services, SaaS applications, document management systems, and APIs. Users may require different permissions depending on their duties; technical accounts or vendors may also need access to operate services. As staff, roles, projects, or systems change, access permissions can become outdated. Dormant accounts remain active, temporary permissions go unrevoked, or user groups gain broader data visibility than job duties require.

**Data access review** is a periodic or event-driven inspection to verify who currently holds access to which data, whether that access remains necessary and appropriate, whether it was properly approved, and whether it meets data protection principles. Review outcomes may keep, modify, revoke, or require further verification of permissions.

Access reviews are a core component of data governance and Identity and Access Management (IAM). This activity helps organizations enforce least privilege, reduce unauthorized access risk, support security obligations, and produce audit evidence. Reviews are only valuable when input data is complete, reviewers understand user roles and data sensitivity, decisions are executed on time, and revocations are verified.

## Learning Objectives

After this lesson, learners can:

- Explain the purpose, scope, and principles of data access reviews.
- Identify identity types, permission types, and data assets to include in reviews.
- Assign responsibilities across data owners, managers, IAM, and information security.
- Design review cycles based on data sensitivity and risk.
- Evaluate access permissions based on duties, purpose, scope, and duration.
- Identify excessive permissions, privileged access, segregation of duties conflicts, and unneeded accounts.
- Manage exceptions, revoke access, and verify outcomes.
- Establish evidence, metrics, and continuous improvement for review activities.

## 1. What is a data access review?

A data access review is the process of confirming whether current access to data aligns with business needs, data classification, organizational policies, and obligations. Reviews may target a dataset, a system, a user group, a permission type, or all access within a defined scope.

For example, the customer data owner reviews the list of users able to view or export data. They confirm customer care staff view only fields needed for their tasks, analytics teams receive minimized or pseudonymized data where appropriate, and vendor accounts hold access only for approved support windows.

### 1.1. Purpose

- **Maintain least privilege:** ensure users hold only permissions necessary for assigned duties.
- **Reduce residual privileges:** detect access no longer needed after staff change roles, leave, or finish projects.
- **Protect sensitive data:** control who can view, edit, download, share, or delete data.
- **Detect anomalous permissions:** identify privileged accounts, direct permissions, overly broad groups, or external access.
- **Support compliance:** demonstrate the organization reviews permissions per policy and applicable obligations.
- **Increase accountability:** identify approvers, reviewers, and revocation executors.
- **Improve data governance quality:** uncover datasets lacking clear owners or classifications.

### 1.2. Access review differs from access provisioning

| Activity | Objective | Key question |
|---|---|---|
| Access request | Request new or modified access | What access does the user need and why? |
| Access provisioning | Execute granting, changing, or revoking access | Has the permission been configured correctly? |
| Data access review | Confirm existing access remains appropriate | Does the user still need this permission? |
| Access monitoring | Monitor how access is used | How is the permission used; is there anomalous behavior? |
| Access audit | Independently assess control design and effectiveness | Do processes and controls meet criteria? |

A timely approved access request does not prove that access will remain appropriate forever. Job roles evolve, projects conclude, and data gets reclassified. Thus, reviews must re-evaluate granted access against current states.

### 1.3. Reviews do not replace operational monitoring

Access reviews typically inspect permission states at a point in time or within a period. They may miss abuse occurring between review cycles. Organizations still require access logs, alerts, anomaly detection, and incident investigations.

Conversely, log monitoring does not confirm every existing permission is valid. An account holding excessive unused permissions remains a risk. The two activities complement each other.

## 2. Scope of access requiring review

Scope must be defined by data and how data is accessed, not merely by employee rosters or app lists. Someone can access data through multiple paths: application UIs, direct queries, APIs, reporting tools, shared folders, or technical accounts.

### 2.1. Data objects

Depending on the environment, scope may include:

- Customer, HR, financial, and transaction databases.
- Data warehouses, data lakes, data marts, and analytics platforms.
- Files, shared folders, document repositories, and cloud storage systems.
- Reports, dashboards, spreadsheets, and data export tools.
- SaaS apps and collaboration platforms.
- APIs, integration services, queues, and machine accounts.
- Backups, copies, test environments, and development environments.
- Data hosted by vendors or subprocessors.

Do not overlook data copies. Someone might lose permissions in the source app yet retain an exported copy on a shared drive or personal device. Review scope must consider meaningful copying and sharing channels.

### 2.2. Identity types

| Identity type | Examples | Points to watch |
|---|---|---|
| Internal users | Employees, managers, specialists | Role, unit, duties, and employment status |
| External users | Customers, partners, contractors | Data scope, duration, and contract terms |
| Vendors | Third-party support or engineering staff | Approval, access window, monitoring, and revocation |
| Privileged accounts | Database, system, or warehouse admins | High privilege, session control, and enhanced approval |
| Service accounts | Applications, background jobs, integrations | Technical owner, purpose, secrets, and least privilege |
| Workload identities | VMs, containers, pipelines, or cloud services | Automated permission scope and workload lifecycle |
| Shared accounts | Group accounts or shared operational logins | Accountability and tracking individual users |

Reviewing only human users misses service accounts, machine identities, and vendor access. Non-human identities need dedicated technical owners, purposes, authentication mechanisms, permission scopes, and review cycles.

### 2.3. Permission types

Permissions must be evaluated by executable actions:

- Read or view data.
- Create, add, or ingest data.
- Edit or update data.
- Delete or destroy data.
- Export, download, or copy data.
- Share data or grant access to others.
- Manage data structures, schemas, or policies.
- Modify access permissions and groups.
- Access raw data, sensitive data, or backups.

Role labels like "viewer", "analyst", or "administrator" do not always accurately reflect actual rights. Effective permissions created by groups, roles, direct grants, inherited policies, and multi-layer configurations must be understood.

### 2.4. Review boundaries and scope

Before starting, document:

- Included systems, datasets, and environments.
- Relevant legal entities, units, and locations.
- User groups and identity types.
- Permission types and data actions under review.
- Timeframe or extraction point-in-time.
- Permission sources unable to be included and reasons.
- Person accountable for confirming data completeness.

If a system cannot produce a complete permission list, record the limitation and assess impact. Do not conclude all permissions were reviewed based solely on an export from a primary system.

## 3. Data access governance principles

Reviews must rest on consistent principles so reviewers can make and justify decisions.

### 3.1. Least privilege

Users should hold only permissions necessary to perform assigned tasks. If a job requires viewing data only, do not retain edit or export permissions without an approved need.

Least privilege must apply at appropriate granularity: dataset, table, field, row, function, API, or action. For example, support staff may view contact info and ticket status without needing full payment details.

### 3.2. Need-to-know and intended purpose

Access must tie to job duties and defined purposes. Being in the same department does not mean someone needs access to all departmental data. Data owners must check purpose, scope, and duration needed.

### 3.3. Segregation of duties

Certain tasks must be separated to reduce errors or abuse risk. For instance, someone creating transactions should not simultaneously hold full approval authority; someone managing permissions should not self-approve all their own privileged access.

Reviews must check permission combinations that create conflicts, not just individual permissions. Conflicts can be managed via role separation, supplemental approval, monitoring, or compensating controls.

### 3.4. Time-bound access

Temporary access needs a start date, expiration date, rationale, and approver. Upon expiry, systems should auto-revoke if feasible; otherwise, maintain tracking lists and manual verification.

### 3.5. Data owner accountability

The data owner is accountable for determining access requirements aligned with purpose, classification, and sensitivity. IAM or IT may implement configurations, but should not decide business needs on the data owner's behalf.

### 3.6. Evidence and traceability

Every decision to keep, modify, or revoke access requires a reviewer, timestamp, rationale, and execution status. Evidence must allow tracing from permission to identity, dataset, approver, and remediation outcome.

## 4. Roles and responsibilities in data access reviews

Access reviews typically require cross-role coordination. Clear division prevents excluding people who understand the data or letting technical implementers self-approve business needs.

| Role | Responsibilities |
|---|---|
| Data Owner | Defines classification, purpose, access scope, and decides keep/revoke within authority |
| Data Steward | Maintains data descriptions, usage rules, classifications, and explains context |
| Direct Manager | Confirms staff remain on the team and still have a business need |
| Application/System Owner | Supplies effective permission lists and explains configurations |
| IAM/IT Team | Extracts data, coordinates campaigns, and executes permission changes |
| Information Security | Defines risk criteria, reviews sensitive permissions, and monitors exceptions |
| Legal/Compliance/Privacy | Advises on data obligations and restrictions |
| Reviewer | Inspects permissions and logs justified decisions |
| Verifier | Checks permissions were adjusted or revoked properly |

For certain datasets, data owners and direct managers may review jointly: managers confirm business need, while data owners confirm appropriate privilege level. Privileged access or highly sensitive data may require additional approval.

### 4.1. Separating requester, approver, and executor

A sound process separates:

- The requester or proposing manager.
- The data owner or authorized delegate approving the need.
- The technical team executing grants, edits, or revocations.
- An independent party or control owner verifying outcomes.

Not every organization needs four separate people for every permission. However, sensitive and privileged access require controls over conflicts of interest, self-approval, and unauthorized changes.

### 4.2. Illustrative RACI

| Activity | Data Owner | Manager | IAM/IT | InfoSec | Compliance |
|---|---|---|---|---|---|
| Define data scope | A | C | R | C | C |
| Extract permissions | C | I | A/R | C | I |
| Confirm business need | C | A/R | I | I | I |
| Decide data permissions | A/R | C | I | C | C |
| Execute revocation/modification | C | I | A/R | C | I |
| Verify changed permissions | A | C | R | R/C | I |
| Report critical exceptions | A | C | R | R | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This is illustrative; organizations must tailor it to actual structures and authority matrices.

## 5. Preparing data for a review campaign

Review quality depends directly on input data. Lists missing users, inherited permissions, or unclear datasets will lead reviewers to wrong decisions.

### 5.1. Data sources

Common sources:

- Identity management systems or user directories.
- IAM/IGA (Identity Governance and Administration) platforms.
- Business applications and role management systems.
- Databases, data warehouses, and analytics platforms.
- File storage and sharing platforms.
- API management and service account systems.
- Vendor and contract management systems.
- HR records, org charts, and employment statuses.
- Data catalogs, classifications, and owners.

Do not assume a single source holds all permissions. For instance, a directory system may list user groups without reflecting direct table-level permissions or public sharing links on file stores.

### 5.2. Minimum data fields

A review dataset may include:

| Field | Meaning |
|---|---|
| User/Identity ID | Unique identifier of the identity |
| Display name | Helps reviewers recognize the account |
| Identity type | Employee, external, service, workload, or privileged |
| Status | Active, locked, terminated, or unknown |
| Unit/role | Job context |
| Manager | Direct manager |
| Data asset | Dataset or system being accessed |
| Entitlement/Role | Assigned role or permission |
| Effective permission | Actual permission after inheritance and policies |
| Access path | Group, role, direct grant, API, or share link |
| Access level | Read, write, export, delete, admin |
| Approval reference | Approval record or ticket ID |
| Grant date | Date access was granted |
| Expiry date | Expiration date if applicable |
| Last activity | Most recent activity if supported by source |
| Data classification | Data classification tier |
| Owner | Data or system owner |

Unavailable fields must be flagged clearly. Do not populate speculative values for owner, approver, or grant date.

### 5.3. Completeness checks

Before sending lists to reviewers:

1. Reconcile total identity counts against HR or authoritative identity sources.
2. Reconcile total permissions against target system reports.
3. Check nested groups and inherited permissions.
4. Identify direct permissions outside standard groups.
5. Include service accounts, vendor accounts, and privileged accounts.
6. Check sensitive datasets and related copies.
7. Flag duplicate records, ownerless accounts, or unclear statuses.
8. Record extraction timestamps and applied filters.

If completeness cannot be proven, document scope limitations. A campaign may finish procedurally yet fall short of full assurance if key permission sources are missing.

### 5.4. Clarifying effective permissions

Users can gain access via multiple paths: direct assignment, group membership, inherited roles, automated policies, or shared links. Effective permission is the combined set of rights actually usable after evaluating all grant paths and conditions.

For example, a user lacks direct read access to a table yet belongs to the "Data Analysts" group holding read access to the entire schema. Pulling only direct grants misses effective permissions.

## 6. Planning and review frequency

Frequency must reflect sensitivity, impact, permission types, and rate of change. No single cycle fits all data types.

### 6.1. Factors determining frequency

- Data classification and sensitivity level.
- Impact if access is misused.
- Read, edit, export, delete, or admin permissions.
- Count of internal and external users holding access.
- Turnover rate of staff and roles.
- Automation level of provisioning/revocation.
- Prior review outcomes and historical findings.
- Legal, regulatory, contractual, or policy requirements.
- Monitoring and anomaly detection capabilities.

### 6.2. Illustrative risk-based cycles

| Data/permission tier | Examples | Reference cycle |
|---|---|---|
| Highly sensitive or privileged | Sensitive identity data, critical financial records, warehouse admin rights | More frequent, e.g., quarterly or short cycles set by policy |
| Sensitive | Customer data, HR records, restricted business reports | Periodic, e.g., quarterly or semi-annually based on risk |
| Routine internal | Non-sensitive operational docs | Longer cycle, e.g., annually |
| Public | Approved public content | Review upon changes, purpose, and governance policy |

These are policy design examples, not mandatory frequencies. Organizations must set cycles based on risk, obligations, and control capabilities. Privileged access may require continuous monitoring and per-session approval outside periodic review campaigns.

### 6.3. Event-driven reviews

Beyond scheduled cycles, trigger reviews when:

- An employee transfers units or changes roles.
- An employee leaves or a contract ends.
- A project concludes or temporary access expires.
- A vendor changes support staff or service scope.
- A dataset is reclassified or changes ownership.
- An incident, privilege abuse alert, or audit finding occurs.
- Systems are modified, merged, or migrated to new platforms.
- Legal, contractual, or customer requirements alter scope.

Offboarding or access termination events typically require prompt revocation workflows without waiting for the next review cycle.

### 6.4. Campaign planning

Campaign plans must define:

- Objective and scope.
- Datasets and systems.
- In-scope identities and permissions.
- Owners and reviewers.
- Extraction date and completion deadline.
- Decision rules and exception categorization.
- Reminder and overdue escalation mechanisms.
- Executors for permission changes.
- Verifiers and evidence storage methods.

## 7. Executing the access review

Campaigns should run step-by-step with clear guidance so reviewers understand what they are confirming.

### 7.1. Step 1 - Identify identities and permissions

For each record, determine:

- Who or which system holds access?
- Does the permission belong to a user, group, or service account?
- Which datasets and environments are impacted?
- What actions does effective permission allow?
- Through which path was access granted?
- Are approval records, purposes, and durations present?
- Is the identity active and assigned an owner?

### 7.2. Step 2 - Confirm business need

Reviewers evaluate whether the identity still needs the permission for current duties. Check:

- Is the user still employed or in the relevant unit?
- Do their role and duties still require access?
- Does accessed data match the intended purpose?
- Is the permission level broader than needed?
- Has time-bound access expired?
- Are there duplicate permissions or unneeded group memberships?
- Are there segregation of duties conflicts?
- Is there anomalous activity or never-used access requiring investigation?

"Last activity" supports evaluation but should not be the sole criterion. Essential access may be used rarely; conversely, frequently used access may still exceed authorized scope.

### 7.3. Step 3 - Make a decision

Core decisions:

| Decision | When to use | Action |
|---|---|---|
| Keep | Access remains necessary and appropriate | Retain, record rationale or confirm per workflow |
| Modify | Access needed, but level or scope is too broad | Reduce privileges, change role, or restrict data |
| Revoke | No longer needed or invalid | Revoke access and verify |
| Time-bound | Access needed only for a set duration | Assign expiration date and accountable owner |
| Investigate | Insufficient info or anomalous indicators | Hold for verification, escalate by risk |
| Exception | Special business justification eligible for review | Document compensating controls, approver, and expiration |

Do not auto-keep access merely because the reviewer does not recognize the user. Route gaps to managers or data owners for verification. For high-risk permissions, policy may require temporary restriction if unverified within deadlines.

### 7.4. Step 4 - Document rationale

Each decision must capture sufficient detail:

- Reviewed identity and permission.
- Dataset and classification level.
- Reviewer and timestamp.
- Decision.
- Rationale or basis.
- Additional approver if required.
- Execution action and deadline.
- Verification evidence of outcome.

Simply marking "approved" or "keep" without reviewer, timestamp, and scope undermines traceability.

### 7.5. Step 5 - Revoke or adjust permissions

IAM/IT or system owners execute approved changes. Check direct grants, groups, inherited roles, tokens, API keys, active sessions, and related access paths.

Post-revocation, verify:

- Permission is removed from effective configurations.
- User cannot access via alternate groups or paths.
- Legacy tokens, sessions, or keys are handled appropriately.
- Related copies or sharing links are reviewed.
- Change logs and evidence are archived.

### 7.6. Step 6 - Close the campaign

Close a campaign only when:

- Scope and data sources are confirmed.
- All in-scope permissions have decisions.
- Exceptions and unverified records are escalated.
- Modification or revocation actions are completed.
- Critical outcomes are independently verified or validated per mechanism.
- Evidence is archived and reports are issued.

If part of the data or systems could not be reviewed, state those limitations clearly instead of marking the campaign 100% complete.

## 8. Reviewing privileged access and non-human accounts

Privileged permissions can expose large data volumes, alter configurations, or manage other identities. Service accounts and workloads run continuously with less human visibility. Both groups require dedicated review approaches.

### 8.1. Privileged access

For admin accounts or broad data-modification rights, inspect:

- Business need and owner.
- Permission scope and impactable systems.
- Approval mechanisms and duration.
- Strong authentication and session management.
- Logging, monitoring, and alerting.
- Break-glass accounts and emergency access procedures.
- Separation of standard and admin accounts.
- Independent review and segregation of duties handling.

Privileged access should be granted just-in-time or per-session where possible. Standing privileges must be justified and monitored per risk level.

### 8.2. Service accounts and workloads

Each non-human identity needs:

- Technical owner or accountable team.
- Usage purpose and associated application.
- List of accessed resources and data.
- Least privilege and environment boundaries.
- Authentication mechanism and secrets management.
- Key rotation cycle or credential issuance mechanism.
- Review date or expiration conditions.
- Activity monitoring and anomaly detection methods.

Do not retain ownerless service accounts or accounts for retired apps. Before revoking, verify dependencies to prevent breaking valid jobs.

### 8.3. Shared accounts

Shared accounts weaken accountability when multiple users share credentials. Where not yet eliminated, enforce password vaulting, per-session checkout, tracking of actual individual users, approvals, and tight reviews. Prefer individual identities or traceable privileged access tools.

## 9. Accessing sensitive data

Review rigor must scale when data carries severe consequences if exposed, altered, or deleted. Data classification should dictate permission tiers, approvers, and review frequencies.

### 9.1. Reviewing by data tier

| Data tier | Examples | Review focus |
|---|---|---|
| Public | Approved public docs | Edit, publish, and content change rights |
| Internal | Operational procedures, working docs | Sharing scope, external users, and edit rights |
| Confidential | Business plans, contracts, customer data | Task-based access, downloads, sharing, and monitoring |
| Highly sensitive | Sensitive identity data, financial records, high-impact info | Enhanced approval, field/row limits, monitoring, and frequent reviews |

Tier names must follow organizational data policies. Do not use this table to assign legal classifications; follow applicable definitions and obligations.

### 9.2. Row- and column-level permissions

In many systems, users do not need full tables or profiles. Apply:

- Row-level security to restrict records by unit, customer, or territory.
- Column-level security to hide sensitive fields.
- Data masking when actual values are unneeded.
- Pseudonymization or tokenization when analytics do not need direct identifiers.
- Controlled views or datasets instead of direct source table access.

Reviews must determine effective rights across these layers. A "read-only" role may still expose excessive data or allow exports if other settings are overlooked.

### 9.3. Externally shared and exported data

Download or sharing permissions create copies outside source system controls. Review:

- Who holds export or sharing permissions.
- Channels and target recipients.
- Public or external sharing links.
- Link expirations and revocability.
- Safeguards on downloaded copies.
- Retention, deletion, and data request obligations.

Revoking permissions in the source app does not automatically delete exported copies. Processes must address copies and deletion requests.

## 10. Handling segregation of duties conflicts and anomalous permissions

Access reviews must spot permission combinations enabling abuse or weakening controls.

### 10.1. Segregation of duties (SoD)

Examples:

- One person both creates and approves payment records.
- One person both manages permissions and self-grants privileged rights.
- One person can alter data and delete related audit logs.
- One person can export customer data and alter export control rules.

Organizations need SoD matrices tailored to workflows. Not every combination carries equal risk; evaluate actual roles, system limits, and compensating controls.

### 10.2. Anomalous permissions

Indicators to investigate:

- Admin rights assigned to non-operations accounts.
- Terminated or inactive accounts still holding access.
- Sensitive data access lacking approval records.
- Users holding permissions across unrelated units.
- Vendor accounts with standing or non-expiring access.
- Overly broad access groups or unexplained nested groups.
- Service accounts holding full admin instead of scoped permissions.
- Ownerless public or external sharing permissions.

### 10.3. Distinguishing rarely used from unneeded permissions

Unused permissions over a timeframe warrant investigation, yet do not automatically prove the access is unneeded. Emergency permissions may rarely see use while remaining vital. Reviewers should check purpose, role, alternatives, and activation triggers before revoking.

Conversely, frequently used permissions are not automatically valid. Confirm activities align with duties and policies.

## 11. Exceptions and access retention decisions

Some access may be needed in special cases outside standard models—for instance, support specialists needing temporary incident access or analysts accessing broad datasets for an approved project.

### 11.1. Exception contents

Exception records should state:

- Identity and proposed permission.
- Dataset, system, and permitted actions.
- Purpose and business justification.
- Start and expiration dates.
- Resulting risks.
- Compensating controls and monitoring.
- Requester, approver, and data owner.
- Next review date and revocation conditions.

### 11.2. Acceptance conditions

Exceptions are accepted only when compliant with policy and authority. Check:

- Is there a lesser-privilege alternative?
- Can it be scoped by session or time?
- Can de-identified data or an isolated environment be used?
- Is enhanced monitoring or dual approval required?
- Do legal or contractual obligations restrict access?
- Does residual risk stay within approved thresholds?

Retention decisions need expiration dates or re-evaluation triggers. Do not let temporary exceptions become permanent due to lack of tracking.

### 11.3. Unresponsive reviewers

If data owners or managers fail to respond, never treat silence as approval. Issue reminders, escalate, and handle per approved organizational policy. For high-risk access, policy may require temporary restriction or suspension when verification misses deadlines.

## 12. Verifying permission revocations and modifications

Decisions on review spreadsheets have no effect while live access persists. Separate decision-making from execution and verification.

### 12.1. Execution workflow

1. Receive approved decisions.
2. Identify all associated grant paths.
3. Open change requests in the access management system.
4. Execute permission edits or revocations.
5. Inspect effective permissions post-change.
6. Revoke related tokens, sessions, or keys when needed.
7. Confirm with the data owner or requester.
8. Archive logs and evidence.
9. Close the record after verification.

### 12.2. Checking inherited permissions

When granted via groups, removing a direct grant may leave effective access intact. Check:

- Direct and nested group memberships.
- Roles inherited from departments or job titles.
- Automated provisioning policies.
- Project-group grants.
- Granular sharing permissions on files or folders.
- Tokens, API keys, or service accounts acting on the user's behalf.

### 12.3. Independent verification

For sensitive access, someone other than the implementer should verify outcomes. Evidence may include post-change permission reports, live access checks, change logs, and data owner confirmations.

If revocation threatens operations, coordinate with users and system owners to confirm no valid dependencies remain. However, technical dependencies must not excuse indefinite access; establish workarounds and deadlines.

## 13. Review evidence and records

Records must prove reviewed scope, decision-makers, which rights were kept or revoked, and completion of actions.

### 13.1. Baseline record set

| Record | Contents |
|---|---|
| Campaign plan | Objectives, scope, schedule, roles, and rules |
| Input permission list | Identities, data, permissions, grant paths, and statuses |
| Completeness evidence | Sources, extraction timestamp, reconciliations, and limitations |
| Data classification | Sensitivity tier and owners |
| Review decisions | Keep, modify, revoke, time-bound, investigate, or exception |
| Rationale and approvals | Reviewer, basis, timestamp, and supplemental approvals |
| Access change tickets | Ticket IDs, executors, and statuses |
| Verification evidence | Post-change outcomes, effective permission checks, and logs |
| Exception register | Rationale, compensating controls, expiration, and approver |
| Campaign report | Coverage, outcomes, findings, and open actions |

### 13.2. Evidence quality requirements

Evidence must:

- Clearly state source and timestamp.
- Match reviewed scope and permission versions.
- Link back to identities and data assets.
- Capture reviewer and decision.
- Prove changes were executed, not merely requested.
- Be protected from unauthorized modification or access.
- Carry retention periods per policy and applicable obligations.

Screenshots can help, though they are not always sufficient. For large campaigns, exported reports with IDs, timestamps, generation queries, and change logs provide stronger traceability.

### 13.3. Protecting review information

Permission lists can expose org structures, privileged accounts, sensitive systems, and data holders. Restrict viewers, store in controlled repositories, and avoid sending full lists over insecure channels.

## 14. Effectiveness tracking metrics

Metrics tell the organization whether campaigns cover the right scope, resolve on time, and reduce unneeded permissions.

| Metric | Meaning | Notes |
|---|---|---|
| Percentage of permissions reviewed | Decision coverage | Denominator must be verified in-scope permissions |
| On-time reviewer completion rate | Campaign progress | Does not reflect decision quality |
| Count of permissions revoked or reduced | Privilege adjustment level | Do not set arbitrary high-revocation targets |
| Ownerless privileged permissions | Severe governance gap | Track separately and escalate |
| On-time action completion rate | Decision execution effectiveness | Verify effective permissions |
| Overdue exceptions count | Lingering risk | Track severity, owner, and compensating controls |
| Service accounts with owners | Non-human identity governance | Check purpose and actual permissions |
| Permissions lacking approval records | Provisioning control quality | Distinguish missing paperwork from truly unauthorized access |
| Revocation turnaround time | Decision execution speed | Measure from approval to verified completion |

Do not treat revocation rate as the sole goal. High revocations may indicate effective reviews, or overly broad initial provisioning, or reviewers lacking context. Examine causes, severity, and trends.

## 15. Practical example: Customer data access review

An organization operates a CRM, an analytics data warehouse, and a shared report folder. Data includes contact details, transaction history, and sensitive fields. The data governance team organizes an access review covering sales, customer care, analytics, and vendor support.

### 15.1. Defining scope

Scope covers:

- CRM application.
- Analytics data warehouse.
- Shared customer report folder.
- Employee accounts, analyst accounts, vendor support accounts, and related service accounts.
- View, edit, export, and admin permissions.

The team extracts permission lists from the three systems, reconciling against HR rosters and vendor catalogs. Nested group inheritance is also inspected.

### 15.2. Illustrative review outcomes

| Identity | Current access | Context | Decision |
|---|---|---|---|
| Customer care rep A | View and export all customer data | Duties require viewing assigned records only | Modify: restrict to customer group, remove export |
| Analyst B | Read de-identified data | Supports trend reporting | Keep: confirm purpose and scope |
| Employee C | Access via legacy sales group | Transferred to another department | Revoke: remove from group and verify effective permissions |
| Vendor support account | Standing access to live environment | Needed only for support tickets | Time-bound: per-session access with approval |
| Reporting service account | Read entire schema | Needs only specific reporting tables | Modify: restrict to necessary views or datasets |

### 15.3. Execution and verification

IAM executes approved changes. For Employee C, removing direct access was insufficient because permissions persisted through group inheritance. IAM checks group memberships and post-change effective permission reports.

For the vendor support account, IAM configures session-based approval, time limits, and logging. For the reporting account, IAM grants read-only access to required datasets and verifies reports still run.

### 15.4. Campaign results

The report states total in-scope permissions, confirmed permissions, modified or revoked permissions, open exceptions, and systems unable to supply complete data. Data owners sign off on outcomes; an independent reviewer spot-checks sensitive permissions post-change.

The campaign also uncovers legacy ownerless groups. The organization opens actions to assign accountable parties and review members before deciding to keep or delete those groups.

## 16. Common mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Reviewing human users but skipping service accounts | Misses identities accessing data | Include non-human identities and workloads |
| Pulling only direct permissions | Misses group or role inheritance | Compute effective permissions and grant paths |
| Failing to identify data owners | Reviewers lack context | Assign owners prior to launching campaigns |
| Managers confirming all permissions alone | May overlook data classification and need | Pair manager review with data owner sign-off |
| Treating silence as approval | Unneeded access persists | Send reminders and escalate per policy |
| Using last activity as sole criterion | Risk revoking rare but critical access | Evaluate purpose, duties, and urgency |
| Logging decisions without verifying | Live access remains intact | Inspect post-change state and inherited paths |
| Skipping exports and share links | Copies escape system controls | Include export/sharing rights and copies in scope |
| Exceptions without expiration dates | Temporary access becomes permanent | Enforce durations and re-approval |
| Skipping completeness reconciliation | Campaign outcomes may be skewed | Reconcile multiple sources and note gaps |
| Setting arbitrary revocation quotas | May disrupt valid duties | Measure decision quality and risk reduction |
| Failing to protect review records | Exposes permission structures and sensitive systems | Restrict access and store securely |

## 17. Practical data access review workflow

Use the following workflow for a campaign:

1. **Define objective:** state data and risks to control.
2. **Define scope:** systems, datasets, identities, permission types, and point-in-time.
3. **Assign roles:** designate data owners, reviewers, IAM, and verifiers.
4. **Extract:** gather permission lists from relevant sources.
5. **Check completeness:** reconcile identities, inherited permissions, service accounts, and external users.
6. **Evaluate:** confirm business need, privilege level, purpose, duration, and SoD conflicts.
7. **Decide:** keep, modify, revoke, time-bound, investigate, or exception.
8. **Execute:** modify permissions per approved decisions.
9. **Verify:** check effective permissions, tokens, groups, and alternate paths.
10. **Report:** summarize outcomes, limitations, exceptions, and open actions.
11. **Archive evidence:** protect records and link decisions to outcomes.
12. **Improve:** clean up ownerless groups, missing sources, and over-provisioning.

## 18. Access review record template

Each permission line item can be recorded using this structure:

```text
REVIEW_ID:
REVIEW_PERIOD:
DATA_ASSET:
DATA_CLASSIFICATION:
DATA_OWNER:
IDENTITY_ID:
IDENTITY_TYPE:
USER_OR_SERVICE_NAME:
MANAGER_OR_TECHNICAL_OWNER:
SYSTEM:
ROLE_OR_ENTITLEMENT:
EFFECTIVE_PERMISSION:
ACCESS_PATH:
ACCESS_PURPOSE:
APPROVAL_REFERENCE:
GRANT_DATE:
EXPIRY_DATE:
LAST_ACTIVITY (IF AVAILABLE):
REVIEWER:
REVIEW_DATE:
DECISION: KEEP / MODIFY / REVOKE / TIME-BOUND / INVESTIGATE / EXCEPTION
DECISION_REASON:
APPROVER:
ACTION_OWNER:
ACTION_DUE_DATE:
IMPLEMENTATION_REFERENCE:
VERIFICATION_EVIDENCE:
VERIFIED_BY:
VERIFICATION_DATE:
FINAL_STATUS:
```

Tailor templates to organizational systems and policies. Never store secret credentials inside review records. If a field has no data, explicitly mark unavailable or N/A rather than guessing.

## 19. Checklist

Before campaign:

- Are objectives, scope, and criteria defined?
- Do datasets have classifications and owners?
- Do permission sources cover direct, inherited, and shared access?
- Are service accounts, vendors, and privileged access included?
- Do reviewers have sufficient context and authority?
- Are deadlines, reminders, and escalations clear?

During campaign:

- Are identities and effective permissions verified?
- Do business needs and usage purposes remain valid?
- Are permissions broader than necessary?
- Are there SoD conflicts or overdue exceptions?
- Do decisions carry rationales and reviewers?

After campaign:

- Were modified or revoked permissions executed?
- Were inherited permissions and alternate paths checked?
- Is verification evidence archived?
- Do pending items and exceptions have assignees?
- Does the report state scope limitations and open gaps?
- Are lessons fed back into provisioning improvements?

## 20. Self-check

### Question 1

An employee lacks direct table access yet belongs to a group holding read access to the entire schema. Is reviewing direct permissions alone sufficient?

**Guidance:** No. Determine effective permissions, including nested groups, inherited roles, policies, and shared access. Otherwise, actual access gets missed.

### Question 2

A service account showed low activity for six months. Should it be revoked immediately?

**Guidance:** Do not decide based solely on last activity. Identify owner, dependent apps, purpose, run schedules, and alternatives. If no longer needed, plan controlled revocation; if still needed, confirm least privilege and monitoring.

### Question 3

A manager fails to respond to the review campaign. Can the employee's access remain because no revocation was requested?

**Guidance:** Do not treat silence as approval. Issue reminders and escalate per procedure. For sensitive permissions, apply temporary restrictions if policy mandates and assess impact before executing.

### Question 4

A user is approved for read access to customer data, yet their job requires viewing only a specific customer segment. How should this be handled?

**Guidance:** Read access may still be overly broad. Restrict by row, customer segment, role, or data view as appropriate, and verify the restriction holds across all relevant access paths.

### Practical exercise

Choose a hypothetical dataset such as customer records, HR data, transaction data, or a reporting warehouse. Design a data access review campaign:

| Item | Requirement |
|---|---|
| Scope | Identify systems, data, environments, and identity types |
| Classification | Determine sensitivity tier and data owner |
| Permissions | List read, edit, export, delete, and admin rights |
| Sources | Identify sources for identities and effective permissions |
| Frequency | Propose review cycles and trigger events |
| Roles | Assign reviewers, approvers, executors, and verifiers |
| Criteria | Define grounds to keep, modify, revoke, or grant exceptions |
| Evidence | Specify inputs, decisions, and post-change verifications |
| Metrics | Select metrics tracking coverage, progress, and exceptions |

Next, create hypothetical records including a transferred employee, an ownerless service account, a vendor needing temporary access, and a user with broad export rights. Make decisions for each case and explain the rationale. Check whether someone else can trace from data to decision and revocation evidence.

## Key Takeaways

Data access reviews verify whether data access remains aligned with duties, purpose, classification, and risk levels. Scope must cover users, privileged accounts, service accounts, vendors, direct grants, inherited grants, and export or sharing capabilities. Data owners decide access needs; IAM/IT implements changes; revocations must be verified against effective permissions. Review cycles are risk-based and supplemented by event-driven reviews. Every decision, exception, and action requires an accountable owner, deadline, and traceable evidence.
