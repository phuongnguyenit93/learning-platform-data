# Periodic access certification

Periodic access certification is a process in which accountable individuals review and confirm that access rights held by users, service accounts, or third parties remain aligned with job duties, business purposes, and risk levels at a given point in time. This activity detects excessive privileges, unneeded access, segregation of duties conflicts, ownerless accounts, and prolonged exceptions.

In IAM governance, provisioning access at the right time solves only half the problem. Personnel roles, projects, contracts, systems, and business needs evolve over time. Previously approved permissions can become inappropriate after an employee transfers departments, a vendor finishes a contract, or an application changes functionality. Periodic access certification establishes an accountable checkpoint to verify access remains necessary, properly scoped, and backed by traceable evidence.

For SECURITY_GOVERNANCE_RISK, access certification is a governance control connecting identities, assets, data owners, risks, segregation of duties, and evidence. Outcomes must update actual system permissions, risk registers, and exception logs. A campaign that merely emails reminders asking managers to click "Approve" does not prove control effectiveness; organizations must ensure complete populations, qualified certifiers, justified decisions, and verified revocation of rejected permissions.

## 1. What is periodic access certification?

Periodic access certification is the activity of reviewing granted permissions and requiring authorized individuals to confirm one of the following decisions: retain, modify, revoke, escalate, or request clarification. Reviews occur on a predefined schedule, typically based on system criticality, data sensitivity, privilege type, and exposure level.

For example, a CRM system owner reviews a list of employees holding read, export, and admin rights to customer data. Managers confirm employees still perform duties requiring those permissions; data owners inspect sensitive data access; IAM operators execute revocations for rejected permissions and retain completion evidence.

### 1.1. Distinguishing certification from access requests and access reviews

| Activity | Objective | Timing | Example |
|---|---|---|---|
| Access request / approval | Verify a request to grant or modify access before execution | When a request arises | Manager approves CRM access for a new hire |
| Provisioning | Create or modify permissions in target systems | After request approval | IAM assigns role per ticket |
| Periodic access certification | Re-confirm existing permissions remain appropriate | On a scheduled cycle or campaign | Application owner reviews access quarterly |
| Event-driven access review | Review access triggered by a change event | Upon role transfer, contract end, or duty change | Revoking old permissions when staff transfer units |
| Access monitoring | Track permission usage and access behaviors | Continuously or scheduled | Alerting on anomalous admin privilege usage |
| Access recertification testing | Independently verify certification process quality | Per assurance plan | Sampling decisions and confirming permissions were revoked |

Periodic certification does not replace proper provisioning, event-driven revocation, or activity monitoring. It serves as a complementary control layer to catch inappropriate access missed by other workflows.

### 1.2. Certification is a decision about need, not confirming account existence

Certifiers must answer whether an individual or system still needs a specific permission to perform duties. The fact that an account is active, a user still works at the company, or permissions were previously approved is insufficient justification to retain access.

## 2. Governance objectives and benefits

Periodic access certification helps organizations maintain least privilege and need-to-know across the entire identity lifecycle.

- Detect outdated access after personnel or business changes.
- Identify and remove excessive, overly broad, or unused permissions.
- Detect orphaned accounts, ownerless accounts, and expired vendor accounts.
- Reduce risk of legitimate privilege abuse or account compromise.
- Identify segregation of duties conflicts enabling one person to control an entire transaction.
- Verify access to sensitive data and critical systems.
- Generate evidence of manager and system owner accountability.
- Improve role models, access catalogs, and joiner-mover-leaver processes.
- Support audits, compliance, and residual risk decisions.

Good certification also creates opportunities to simplify access. If users frequently need numerous exception permissions to do their jobs, existing roles may be poorly designed or provisioning workflows overly complex. Certification findings can drive role engineering improvements rather than merely revoking isolated entitlements.

## 3. Certification scope and review subjects

Scope must be defined before launching a campaign. Reviewing user lists from only a central IAM system risks missing local accounts, SaaS application permissions, cloud rights, service accounts, or group-inherited privileges.

### 3.1. Identity groups

| Identity group | Examples | Areas of focus |
|---|---|---|
| Employees | Full-time, temporary, interns | Current role, unit, manager, and duties |
| Contractors / vendors | Support specialists, vendor staff | Contract owner, duration, scope, and internal sponsor |
| Privileged accounts | Administrators, database admins, cloud admins | High-impact rights, emergency rights, and PAM |
| Service accounts | Service accounts, integration accounts | Owner, workload, secrets, machine-to-machine access, and lifecycle |
| Workload identities | Service principals, managed identities, application identities | Purpose, resource scope, credentials, and dependencies |
| Shared accounts | Shared or collective operational accounts | Accountability, vaulting, and justification for existence |
| Emergency accounts | Break-glass / emergency accounts | Usage conditions, post-use controls, and periodic readiness tests |
| Partner accounts | Business partners, B2B customers | Contracts, sponsors, tenants, and data permissions |

Not all identity types can be certified on the same form. Individual users can be reviewed by line managers; service accounts require application/workload owners to confirm purpose and permissions; emergency accounts require checking usability, credential protection, and audit logs.

### 3.2. Permission types

- Application access and business function rights.
- Data read, create, edit, delete, or export permissions.
- System, database, network, and cloud administrative rights.
- Access to source code, pipelines, secrets, and artifacts.
- Remote access or production environment access.
- Group memberships, roles, policies, or inherited entitlements.
- API, token, service principal, and machine-to-machine integration rights.
- Physical access to server rooms or restricted zones where relevant.

### 3.3. Defining scope by system and data

Each campaign must state applications, tenants, environments, units, identity groups, permission types, and data cutoff timestamps. If an application spans multiple tenants or data regions, specify whether all are covered. Critical systems and sensitive data must be prioritized even if account counts are small.

### 3.4. Exclusions require justification

If any account group is excluded from a campaign, document the rationale, approver, and compensating controls. Do not exclude service accounts, privileged accounts, or vendors merely because reviewing them is difficult. Exclusion lists must be reviewed alongside the population to avoid creating blind spots.

## 4. Risk tiering and frequency design

Certification cadence must reflect criticality, permission type, data sensitivity, rate of change, and external requirements. Do not apply one uniform cycle across all systems.

### 4.1. Factors determining frequency

- Criticality of the application or service.
- Data type and impact of unauthorized access.
- Administrative permissions, data export rights, or sensitive transaction execution rights.
- Internet exposure and remote access capabilities.
- Turnover rate of personnel, contractors, and roles.
- History of discrepancies, audit findings, and incidents.
- IAM automation maturity and source data reliability.
- Legal, contractual, standard, or internal policy mandates.

### 4.2. Illustrative tier-based cadence model

| Tier | Characteristics | Reference cadence | Additional requirements |
|---|---|---|---|
| Critical | Critical systems, highly sensitive data, privileged rights | Monthly or quarterly depending on risk | Event-driven triggers, independent verification, and fast escalation |
| High | Significant impact on operations or data | Quarterly or semi-annually | Review special permissions and exceptions |
| Moderate | Moderate impact, limited sensitive access | Semi-annually or annually | Review upon role or scope changes |
| Low | Low-sensitivity systems, limited impact | Annually or per policy | Still must process role changes and terminations by event |

These cadences are policy design examples, not mandatory frequencies for every organization. Specific obligations and risk assessments may require different intervals. Privileged access or access to high-impact data may require shorter cycles than the application's general tier.

### 4.3. Combining periodic and event-driven reviews

Periodic certification must never delay processing resignations, transfers, contract ends, or permission changes. Those events must trigger timely workflows. Periodic campaigns serve as a supplemental verification layer to catch missed events or lingering access.

## 5. Roles and certifiers

Selecting the right certifier is essential. Someone with button-click authority may still lack the context needed to evaluate permissions.

### 5.1. Commonly involved roles

| Role | Responsibilities |
|---|---|
| Business manager | Confirm access needs of staff under their management |
| Application owner | Confirm in-application permissions, functions, and technical scope |
| Data owner | Confirm data access permissions within their scope |
| Role owner | Confirm role definitions, entitlements, and assigned members |
| System owner | Accountable for system scope and certification outcomes |
| IAM team / campaign operator | Build population, coordinate campaigns, run workflows, and update systems |
| Security / GRC | Set criteria, track exceptions, risks, and report |
| HR / Vendor management | Supply personnel statuses, contracts, and related changes |
| Risk owner | Assess residual risk and decide handling within authority |
| Internal Audit / Assurance | Independently evaluate design and operational quality |

### 5.2. Distinguishing managers and entitlement owners

Line managers understand employee duties yet may not understand technical application permissions. Application owners understand roles and configurations yet may not know individual business needs. For sensitive permissions, both confirmations may be necessary: managers confirm business need, while application/data owners confirm appropriate privilege levels.

### 5.3. No self-certification

Users must never be the sole certifier of their own permissions. For administrative rights or permissions creating segregation of duties conflicts, independent approvers and additional checks are required. If a system owner also holds privileged access, the organization needs an alternate review path via senior management or an appropriate assurance function.

### 5.4. Certifier training

Certifiers must understand what each permission means, how to read supporting context, and the consequences of retaining or revoking access. Systems should display business-friendly permission descriptions instead of cryptic role codes. For sensitive access, require specific justification and detailed decision logging.

### 5.5. Reference RACI matrix

| Activity | Business manager | Application / data owner | IAM operator | Security / GRC | Risk owner |
|---|---|---|---|---|---|
| Define campaign scope | C | A/R | R | C | I |
| Generate and reconcile population | I | C | A/R | C | I |
| Assign certifiers | A/R for staff | A/R for system/data rights | R support | C | I |
| Certify business need | A/R | C | I | I | I |
| Certify technical/sensitive rights | C | A/R | I | C | I |
| Execute revocation or reduction | I | A | R | C | I |
| Verify outcomes and evidence | C | A | R | R/C | I |
| Handle exceptions and residual risk | C | R/C | I | C | A/R per authority |
| Report campaign results | I | C | R | A/R | C |

R is Responsible (executes), A is Accountable (ultimately answerable), C is Consulted, and I is Informed. When an activity requires both business and technical confirmation, record both decisions and accountable owners separately rather than merging them into a single generic click.

## 6. Preparing population and certification data

The population is the complete set of in-scope accounts and permissions at the cutoff timestamp. If the population is incomplete, all downstream certification decisions may be flawed.

### 6.1. Data sources

Typical sources include:

- IAM/IGA for identities, roles, entitlements, and workflow status.
- Directory/SSO for groups, accounts, and authentication details.
- Target applications for actual permissions and local accounts.
- PAM for privileged accounts and managed access.
- HRIS to verify personnel status, unit, and manager.
- Vendor management or contract registers to verify vendor relationships.
- CMDB/asset inventory to identify owners, criticality, and environments.
- Data catalog to identify data owners and classifications.

### 6.2. Data reconciliation

Reconcile identity source lists against target applications to detect unmanaged permissions. Reconcile HR records against accounts to detect terminated personnel retaining access. Reconcile contracts against vendor accounts to detect expired third-party access.

### 6.3. Required data fields

| Field | Meaning |
|---|---|
| Campaign ID | Certification campaign identifier |
| Identity ID | Stable account identifier |
| Identity type | Employee, contractor, service account, workload identity, etc. |
| Person / owner | Accountable user or owner |
| Manager / sponsor | Manager or internal sponsor |
| Application / asset | Target system or asset |
| Role / entitlement | Specific role and permissions |
| Access level | Read, write, admin, export, or business permission |
| Business purpose | Business justification for access |
| Data classification | Associated data classification level |
| Privileged / SoD flag | Privileged access or segregation of duties flag |
| Last used / activity | Most recent activity if reliable and appropriate |
| Grant reference | Initial access request or approval if available |
| Certifier | Accountable reviewer |
| Decision / rationale | Decision and reasoning |
| Remediation status | Status of modification or revocation |

### 6.4. Verifying completeness

Before launching the campaign, check account counts, entitlement counts, missing systems, excluded groups, and variances from prior cycles. Run sample comparisons directly against target applications or execute reconciliation queries. Retain queries, filters, timestamps, and outputs so the population can be reproduced.

## 7. Periodic access certification process

An effective campaign requires planning, a verified population, qualified certifiers, clear decisions, remediation, and closure verification.

```mermaid
flowchart TD
    A[Define campaign scope and schedule] --> B[Collect population from IAM and apps]
    B --> C[Reconcile, cleanse, and verify completeness]
    C --> D[Map permissions to appropriate certifiers]
    D --> E[Distribute certification requests and guidance]
    E --> F[Certifier reviews each permission]
    F --> G{Decision}
    G -->|Keep| H[Record justification for retention]
    G -->|Modify / Revoke| I[Create remediation task]
    G -->|Clarify| J[Route to owner or request info]
    I --> K[Execute changes in systems]
    J --> F
    H --> L[Verify outcomes and evidence]
    K --> L
    L --> M[Reconcile actual access and report]
    M --> N[Close campaign and track exceptions]
```

### 7.1. Step 1 – Planning

Define objectives, systems, identity types, permissions, data period, cutoff date, certifiers, response deadlines, remediation SLAs, and escalation paths. Select cadences based on risk tier and system operational calendars.

### 7.2. Step 2 – Collecting and verifying population

Extract data from authoritative sources. Reconcile against HRIS, vendor inventories, and target systems. Resolve duplicate accounts, missing owners, unidentified managers, or unmanaged local permissions.

### 7.3. Step 3 – Mapping certifiers

Assign each account/permission to someone who understands its purpose and holds authority to confirm. Data access requires data owners; application access requires application owners; employee need requires managers. If multi-layer approvals apply, define sequencing and completion rules.

### 7.4. Step 4 – Launching the campaign

Communicate scope, deadlines, responsibilities, permission interpretation guides, decision impacts, and support channels. Avoid sending huge ungrouped lists lacking permission explanations.

### 7.5. Step 5 – Evaluating each entitlement

Certifiers inspect the user, role, effective permissions, business justification, sensitivity, and anomaly flags. Decisions may be keep, reduce, revoke, escalate, or request clarification.

### 7.6. Step 6 – Executing remediation

IAM operators or application owners implement changes. Rejected access requires risk-tiered SLAs, tickets, logs, and confirmation that permissions are removed in target systems.

### 7.7. Step 7 – Verification and reconciliation

Reconcile decisions against actual permission states. Confirm all revocation/reduction decisions were executed, failed items have owners and target dates, and exceptions carry approvals and expirations.

### 7.8. Step 8 – Reporting and closing the campaign

Summarize population, completion rates, decisions, remediation, exceptions, overdue items, and data gaps. Close the campaign only once exit criteria are met or remaining items transfer to tracked workflows with accountable owners.

## 8. Making certification decisions

Decisions must reflect actual need and least privilege. Never retain access simply due to missing information or because the user remains employed.

| Decision | When to use | Next action |
|---|---|---|
| Certify / Keep | Access is needed, properly scoped, and justified | Record rationale or confirm per rules; keep access |
| Modify / Reduce | Access is still needed but current level is excessive | Adjust role, group, or entitlement |
| Revoke / Remove | No longer needed, invalid, or lacks policy basis | Create revocation task and verify on target system |
| Reassign owner | Service account or access lacks a suitable owner | Assign new owner and verify purpose |
| Escalate | Conflict, high risk, or certifier lacks authority | Escalate to management, risk owner, or security |
| Request clarification | Insufficient data to decide | Request info with a deadline; never auto-retain indefinitely |
| Exception / accept | Special justification to retain non-standard access | Create separate exception record, approver, conditions, and expiry |

### 8.1. Rules for non-response

No response does not equal approval. Policies must specify overdue handling: reminders, escalations, temporary suspension, or revocation based on risk level and impact. For critical permissions, policies may enforce restricting uncertified access until confirmed, provided processes and operational needs allow.

### 8.2. When a certifier chooses to keep access

For sensitive, privileged, or SoD-conflicting permissions, require specific justification. Writing "still needed" may be insufficient if it omits the task, data, or process involved. Certifiers need adequate context to decide, yet should never be forced to approve permissions they do not understand.

### 8.3. When an owner cannot be identified

Ownerless permissions signal weak governance. Escalate to application/system owners or asset managers. While accountability is unresolved, apply restrictions aligned with risk tier and policy. Never retain permissions indefinitely merely because no certifier was found.

## 9. Handling rejected permissions and remediation

Certification's value depends on turning decisions into real changes. If a certifier rejects access yet permissions persist, the control has failed.

### 9.1. Creating remediation tasks

Each decision must link to the identity, application, entitlement, campaign, certifier, rationale, and SLA. Tasks require an execution owner, verifier, and outcome evidence.

### 9.2. Risk-based remediation SLAs

Privileged rights, sensitive data access, or access held by departed personnel must be remediated faster than low-impact permissions. Organizations must define concrete SLAs based on risk appetite, obligations, and operational capacity. Avoid setting the same deadline for all remediation.

### 9.3. Verifying permission removal

Verify on the target application, directory, cloud policy, or PAM rather than relying on a "Done" ticket status. If access is inherited via groups, remove the underlying group membership or source entitlement. If caches or active session tokens exist, consider revoking sessions or waiting out token expiry per procedure.

### 9.4. Handling provisioning/deprovisioning failures

If a target system fails to accept commands, log the error, owner, retry timestamp, and interim controls. For high-risk access, lock accounts or restrict direct access during remediation. Never mark remediation complete merely because a command was dispatched.

### 9.5. Rejected access still needed for urgent tasks

If an exceptional business need exists, submit a separate exception request: scope, justification, approver, compensating controls, duration, and review date. Certifiers must not unilaterally flip a "Revoke" decision to "Keep" without proper records and authority.

## 10. Special IAM scenarios

A campaign reviewing only employee accounts misses many high-risk permission types.

### 10.1. Privileged access

Administrative access can alter configurations, create accounts, access data, or disable controls. Review privilege holders, roles, system scope, duration, PAM mechanisms, emergency rights, and real need. Dual confirmation by manager and system owner may be required.

### 10.2. Service accounts and workload identities

Service accounts typically lack interactive human logins, so verify the application/workload owner, purpose, accessed resources, permissions, secrets, rotation schedules, and dependencies. Owners must confirm the workload remains active and permissions remain necessary. Ownerless accounts or retired workloads must be investigated and revoked under control.

### 10.3. Shared accounts

Shared accounts weaken accountability. If they cannot yet be removed, identify justification, manager, authorized user group, vaulting mechanism, individualized logging, and credential change triggers. Certification must confirm both the necessity of the account and the roster authorized to use it.

### 10.4. Emergency / break-glass accounts

Do not certify emergency accounts like standard user accounts. Confirm the account remains needed, credentials are protected, authorized activators are valid, post-use monitoring exists, and periodic readiness tests occurred. Activated emergency access requires an event-driven review.

### 10.5. Vendor and third-party accounts

Reconcile accounts against contracts, internal sponsors, service terms, and statements of work. Permissions must be revoked upon contract or task completion. Departed sponsors must be replaced; sponsorless accounts are exceptions requiring action.

### 10.6. Nested groups and inherited access

A user may gain access through multiple nested groups or inherited roles. Certification reports must display effective permissions and inheritance paths clearly enough for certifiers to understand decision impacts. Listing only direct groups can hide actual permissions.

## 11. Segregation of duties and conflicting access

Segregation of duties (SoD) prevents one individual from executing conflicting steps within the same process without independent controls. Certification provides an opportunity to uncover existing permission conflicts.

For example, holding both vendor creation and payment approval rights enables fraud. Holding both development and direct production deployment rights bypasses independent review.

### 11.1. Reviewing SoD

- Identify conflicting permission pairs or sets by business process.
- Analyze effective access, including inherited and temporary permissions.
- Map identities against roles, groups, and executable transactions.
- Distinguish actual conflicts, potential conflicts, and exception scope.
- Require revoking one of the permissions or implementing verifiable mitigating controls.
- Record approvers, justifications, and expiration dates if exceptions are granted.

### 11.2. Compensating controls for SoD

If duties cannot be separated due to staffing or architectural limits, require independent approval, transaction reviews, value thresholds, enhanced monitoring, or post-transaction checks. Compensating controls require an owner, frequency, evidence, and retirement conditions.

### 11.3. Do not rely solely on static role matrices

Some conflicts emerge only when combining access across multiple systems or examining transaction chains. Combine role matrices with business workflows, transaction data, and effective permissions. Update SoD matrices when functions or workflows change.

## 12. Role-based vs. entitlement-based certification

Two common approaches suit different situations.

| Approach | Content | Advantages | Limitations |
|---|---|---|---|
| Role-based certification | Certifiers confirm whether users still need assigned roles | Easy to understand; reduces decision volume when roles are well-designed | Misses custom permissions or exception entitlements inside roles |
| Entitlement-based certification | Inspects specific permissions or permission groups | Granular; better at detecting excessive privileges and conflicts | High volume; hard to interpret if permission names are technical |
| Risk-based hybrid | Reviews overall roles while drilling down into sensitive or exception rights | Balances volume and depth | Requires good permission classification and supporting data |

For systems with stable standard roles, role-based certification works well for most permissions. Administrative rights, data exports, sensitive data access, and exception rights should be reviewed at a finer level. Verify roles do not contain permissions exceeding their stated purpose.

## 13. Campaign design and certifier experience

Certifiers often face many decisions within tight deadlines. If data is confusing or volumes are overwhelming, they may rubber-stamp approvals without genuine scrutiny.

### 13.1. Segmenting campaigns

Segment by application, unit, identity type, privilege level, or criticality. Each segment needs suitable certifiers, start dates, deadlines, and escalation rules. Never assign the same list to multiple reviewers without defining who holds final accountability.

### 13.2. Providing context for every permission

Interfaces should display:

- Identity and HR/vendor status.
- Manager, sponsor, and organizational unit.
- Application, role, and business-language permission descriptions.
- Accessible data and functions.
- Privilege level, SoD flags, and criticality.
- Grant date, approval source, and last used date if data is reliable.
- Prior cycle decisions and active exceptions.

"Last login" alone does not prove access is unnecessary. Rarely used access may still support periodic tasks or emergency response. Certifiers must combine usage data with job duties and purpose.

### 13.3. Preventing rubber-stamping

Discourage bulk approvals without review. Require explicit rationales for privileged, sensitive, long-unused, or conflicting permissions. Monitor patterns of abnormally fast completion or unconditional "keep all" behavior to target training or extra checks.

### 13.4. Reminders and escalations

Configure advance notices, reminders, manager escalations, and overdue certifier reports. If a certifier leaves or changes roles, reassign the campaign to another authorized individual and retain history.

## 14. Evidence and audit trail

Evidence must enable assessors to reconstruct the population, decisions, and remediation outcomes.

### 14.1. Input evidence

- List of accounts and permissions at cutoff date.
- Data sources, queries, filters, and record counts.
- Reconciliations against HRIS, vendor registers, asset inventories, and target apps.
- Exclusion lists, justifications, and approvals.
- Certifier matrix and assignment rationale.

### 14.2. Decision evidence

- Campaign ID, open/close timestamps, and certification period.
- Identity ID, application, role, and entitlement.
- Certifier, role, and authority.
- Decisions to keep, modify, revoke, or escalate.
- Rationales and supporting context used.
- Decision timestamps and modification history.

### 14.3. Execution evidence

- Remediation tickets and implementers.
- Provisioning/deprovisioning logs.
- Post-change permission states on target systems.
- Reconciliation results and error logs.
- Exception records and approvals if conditionally retained.

### 14.4. Metadata and integrity

Store timestamps, time zones, source systems, collectors, query versions, record counts, and repository locations. Restrict edit/delete access on records, enable audit trails, and define retention. Screenshots may supplement evidence yet should never serve as the sole proof of population or execution.

## 15. Exception management in certification

Not every permission can be revoked immediately. Some may be needed for operations, emergency support, or legacy compatibility. Exceptions must be governed separately and bounded.

An access exception should capture:

- Specific identity, application, entitlement, and scope.
- Business justification and risk scenario.
- Requester, risk owner, and approver.
- Compensating controls and evidence.
- Start date, expiration date, and review date.
- Early revocation conditions.
- Links to findings or actions if applicable.

If a certifier chooses to keep non-standard access, the system must route to an exception workflow. Never treat a campaign "Keep" decision as indefinite risk acceptance. Upon exception expiration, access must be re-reviewed, revoked, or newly approved with proper authority.

## 16. Automation and IAM/IGA integration

IAM/IGA platforms can automate permission collection, certifier routing, reminders, remediation ticketing, and reconciliation. Automation expands coverage but requires data quality and workflow controls.

### 16.1. Recommended capabilities

- Connectors extracting accounts and permissions from target systems.
- Identity correlation matching accounts accurately to people or workloads.
- Role/entitlement catalogs with business descriptions.
- Risk-based campaigns and certifier mapping.
- Decision workflows, delegation, and escalation.
- Ticket integration for access revocation or adjustment.
- Post-provisioning/deprovisioning reconciliation.
- Exception management and expiry notifications.
- Audit trails, reporting, and evidence export.

### 16.2. Automation risks

If connectors sync incompletely, campaigns miss accounts. If identity correlation errs, one person's permissions get attributed to another. If workflows auto-close tasks on API success while target apps fail to update, reports become inaccurate. Check pagination, partial failures, mappings, local accounts, and data lag.

### 16.3. Guardrails for automated revocation

Auto-revoking rejected access shrinks exposure windows, yet high-impact operational permissions and rollback capability must be weighed. Require extra confirmation for critical system accounts while enforcing clear SLAs. Never let technical exceptions become a mechanism to bypass all revocation decisions.

## 17. Metrics for tracking certification effectiveness

Metrics must reflect both campaign quality and real permission outcomes. High response rates alone do not prove control effectiveness.

| Metric | Interpretation | Governance significance |
|---|---|---|
| Campaign completion rate | Completed decisions / total decisions required | Measures campaign execution progress |
| On-time certification rate | On-time decisions / total due decisions | Measures response discipline |
| Population reconciliation rate | Percentage of accounts/permissions reconciled with authoritative sources | Measures scope completeness |
| Revocation completion rate | Rejected permissions revoked and verified / total rejected permissions | Measures remediation effectiveness |
| Average revocation time | Time from revocation decision to actual permission removal | Measures residual exposure window |
| Unowned account count | Number of accounts lacking valid owners | Exposes ownership gaps |
| Privileged access review coverage | Percentage of privileged access certified on schedule | Tracks critical permissions |
| Exception age / expiry rate | Exception age and percentage of expired exceptions | Detects lingering non-standard access |
| Rubber-stamping indicator | Rate of bulk-kept or abnormally fast decisions | Signals need to inspect certification quality |
| SoD conflict remediation | Number of conflicts resolved or holding approved mitigations | Measures conflict management outcomes |
| Repeat access finding rate | Rate of recurring findings across cycles | Measures sustainable improvement |

### 17.1. Illustrative formulas

A campaign requires 800 decisions. Certifiers complete 760 decisions before the deadline. Among 120 rejected permissions, 114 are revoked and verified on target systems.

\[
\text{On-time certification rate} = \frac{760}{800} \times 100\% = 95\%
\]

\[
\text{Revocation completion rate} = \frac{114}{120} \times 100\% = 95\%
\]

Identical percentages in this example do not mean equal quality. Certification rate measures certifier responsiveness; revocation rate measures decision execution. Track remaining unrevoked access, turnaround times, and risk levels separately.

### 17.2. Layered reporting

Dashboards should slice by application, tier, identity type, privileged status, certifier, unit, decision, and remediation age. A high aggregate completion rate can mask an incomplete critical system campaign or unrevoked rejected privileges.

## 18. Risks and controls in the certification process

| Risk scenario | Consequence | Controls to consider |
|---|---|---|
| Incomplete population | Out-of-scope access goes unreviewed | Reconcile against target apps, inventories, and HR/vendor sources |
| Unqualified certifier | Keep/revoke decisions lack basis | Map to business owners, data owners, and application owners |
| Rubber-stamping | Excessive privileges persist | Show context, require rationales, and analyze review behavior |
| Non-response | Access remains uncertified past due | Reminders, escalation, and risk-tiered default actions |
| Revocation unexecuted | Rejected permissions stay active | Tickets, SLAs, reconciliation, and target system verification |
| Non-human accounts missed | Uncontrolled service or vendor access persists | Owner attestation, vendor/CMDB mapping, and dedicated reviews |
| Undetected SoD conflicts | One person can execute conflicting steps | Rule analysis, role mining, and independent reviews |
| Non-expiring exceptions | Non-standard access lingers | Expiry alerts, owners, approvers, and auto-escalation |
| Faulty connector or missing data | Certification reports misstate real access | Connector health checks, data quality checks, and sampling |
| Altered or lost evidence | Inability to substantiate decisions | Access-controlled repository, audit trail, and retention |

## 19. Practical example: CRM access certification

An enterprise uses a CRM storing customer records, transaction histories, and support tickets. The system holds 1,200 employee accounts, 35 privileged accounts, and 18 vendor accounts. Some permissions are direct; others are inherited via groups. The goal is to confirm access remains appropriate and revoke unneeded rights.

### 19.1. Planning and population

The system owner classifies the CRM as High tier due to customer data and export features. IAM extracts accounts and entitlements; HRIS supplies personnel statuses; vendor management supplies contracts and sponsors; the CRM supplies actual permissions. The team reconciles sources and flags local accounts or mismatched rights.

### 19.2. Certifier assignment

- Business managers confirm employees still need access for duties.
- CRM application owner confirms roles and technical permissions.
- Data owner reviews customer data export rights.
- Privileged access owner reviews the 35 privileged accounts.
- Vendor sponsors confirm the 18 vendor accounts retain active contracts and needs.

### 19.3. Decisions and remediation

The campaign finds 24 transferred employees retaining old roles, 3 vendor accounts lacking sponsors, and 5 export rights lacking current business justification. Certifiers choose reduce or revoke; IAM generates tasks, executes changes, and reconciles against the CRM. Ownerless accounts escalate to assign sponsors and receive interim restrictions.

### 19.4. Verification and reporting

The team verifies actual permissions post-change, confirming the 24 old roles are gone, the 3 vendor accounts are locked or reassigned to approved owners, and the 5 export rights are revoked. Evidence covers population, decisions, tickets, change logs, and reconciliation outputs. Remaining exceptions carry expiration dates and risk owners.

### 19.5. Post-campaign improvement

Analysis reveals lingering access resulted from role-transfer events failing to reach IAM. The organization adds an action integrating HRIS with access-adjustment workflows, updates the role catalog, and expands event-driven reconciliation. Certification insights improve JML instead of repeating manual quarterly cleanups.

## 20. Common mistakes

- **Reviewing only employee accounts:** missing service accounts, workload identities, contractors, and emergency accounts.
- **Using IAM lists without app reconciliation:** missing local accounts or inherited rights.
- **Delegating all decisions to line managers:** managers lack understanding of technical or data permissions.
- **Permitting self-certification:** lacking independence for sensitive permissions.
- **Retaining access on non-response:** turning silence into approval.
- **Relying solely on last login:** rarely used access may be vital; recently used access may be invalid.
- **Skipping rationales:** unable to explain why privileged rights remain necessary.
- **Closing campaigns upon request dispatch:** before decisions or remediation occur.
- **Trusting ticket statuses blindly:** skipping checks on target systems.
- **Failing to track exceptions:** non-standard access persisting across cycles.
- **Ignoring SoD:** individual rights look valid yet create conflicts together.
- **Counting completion without measuring revocation:** hiding active unrevoked access.
- **Failing to improve role models:** repeating the same excessive privilege findings every cycle.

## 21. Periodic access certification quality self-check

Before closing a campaign, ask:

- Are objectives, scope, data cutoff, and system tier clear?
- Does the population cover all accounts, entitlements, inherited permissions, and local accounts?
- Are employees, contractors, service accounts, workload identities, and privileged accounts covered appropriately?
- Was data reconciled against HRIS, vendor registers, CMDB, and target apps?
- Do certifiers hold proper authority and understand what they are certifying?
- Are user, manager, application owner, and data owner roles separated where needed?
- Do retention decisions for sensitive or exception access include rationales?
- Were non-response rules, reminders, and escalations enforced?
- Were rejected permissions revoked or reduced on target systems?
- Were SoD conflicts and ownerless accounts addressed?
- Do exceptions carry owners, mitigations, approvers, and expirations?
- Is evidence complete across population, decisions, remediation, and audit trails?
- Do metrics distinguish completion rates from revocation effectiveness?
- Do recurring findings drive improvements to JML, role models, or connectors?

## 22. Applied exercise

An organization is preparing an ERP access certification. The system holds 900 employee accounts, 40 privileged accounts, 25 service accounts, and 12 vendor accounts. IAM tracks employee data yet does not fully manage local accounts. Last cycle, 92% of decisions completed on time, but only 70% of rejected permissions were verified as revoked. Some certifiers approved entire lists without rationales.

Perform the following:

1. Define scope and data sources needed to assemble a complete population.
2. Categorize identity groups and permission types needing tailored certification methods.
3. Propose certifiers for employees, privileged rights, service accounts, and vendor accounts.
4. Design cadence by risk tier and explain off-cycle triggers.
5. Build a workflow covering Keep, Modify, Revoke, Clarify, and Exception decisions.
6. Propose SLAs, verification methods for removed access, and connector error handling.
7. Explain how to detect rubber-stamping and SoD conflicts.
8. Identify required evidence to retain and metrics to report to leadership.
9. Propose post-campaign improvements to shrink lingering permissions next cycle.

A strong solution must ensure the population covers permissions outside central IAM, assign qualified certifiers, and separate response rates from revocation outcomes. Never declare the control effective merely because 92% of decisions were completed if rejected access remains active in the system.

Periodic access certification is a governance control confirming access rights remain aligned with duties and risk at each checkpoint. When an organization establishes a complete population, authorized certifiers, context-backed decisions, and target-system-verified remediation, excessive privileges and duty conflicts are caught before becoming incidents. Certification outcomes also supply data to strengthen identity lifecycle workflows, role design, and asset owner accountability.
