# Privileged Access Review

An organization may tightly restrict standard user permissions and still face major risk if administrative accounts, service accounts, or cloud roles are overly broad and left unreviewed. An administrator who transferred departments may retain database access; a vendor account may remain active after the contract ends; a service account may use the same long-standing password; or one person may both create and approve critical transactions. These permissions often allow modifying configurations, data, identities, or operations across multiple systems.

**Privileged access review** is the systematic verification that accounts, identities, and permissions carrying high privilege levels remain necessary, are assigned to the right person or workload, have an accountable owner, match job duties, are adequately protected, and are approved per policy. Reviews must examine both direct permissions and permissions inherited through groups, roles, policies, or trust relationships.

In the **SECURITY_GOVERNANCE_RISK** module, privileged access review is a critical IAM governance control to reduce the risk of privilege abuse, account compromise, unauthorized changes, sensitive data access, and segregation of duties violations. This activity connects identity inventories, access lifecycle management, PAM, cloud governance, vendor controls, residual risk assessments, and audit evidence. A review campaign has value only when the population is complete, authorized personnel make justified decisions, revocation actions are completed, and results are retained.

## 1. What is privileged access?

**Privileged access** is access enabling an identity to perform high-impact actions against systems, data, configurations, accounts, services, or processes. These permissions may allow creating/deleting users, granting access, altering security configurations, accessing sensitive data, deploying code, administering infrastructure, or controlling critical services.

Privilege is not limited to accounts named `administrator` or `root`. An identity can become privileged through roles, groups, inherited permissions, cloud resource permissions, CI/CD deployment rights, database administration rights, or business approval authorities.

Examples of privileged access:

- Administering operating systems, servers, hypervisors, or network devices.
- Administering IAM systems, assigning roles, or resetting authentication factors.
- Administering cloud tenants, subscriptions, projects, billing accounts, or policies.
- Directly accessing production data, customer data stores, or HR databases.
- Administering security platforms such as EDR, SIEM, firewalls, DLP, KMS, or backup systems.
- Modifying deployment pipelines, signing artifacts, managing secrets, or releasing software to production.
- Altering application configurations, API permissions, or workload identities.
- Executing sensitive transactions, approving payments, or modifying master data.

A permission might not be considered privileged in isolation yet become sensitive when combined with others. For example, reading a data store combined with exporting data allows bulk extraction; creating accounts combined with approving access can break segregation of duties.

## 2. What is privileged access review?

Privileged access review is the periodic or event-driven process of confirming that privileged rights remain appropriate. Reviewers need to know who or what workload holds the permission, what the permission allows, where it is used, whether the business justification remains valid, and whether it should continue to be retained.

Reviews must not merely ask, "does this account belong to a current employee?" They must also check:

- Does the identity have a clear accountable person or owner?
- Is the permission tied to current duties and concrete needs?
- Does the permission level exceed the minimum necessary?
- Was the permission granted, approved, and recorded via proper workflows?
- Does it conflict with other duties or create a toxic combination?
- Are there shared, orphaned, dormant, or ownerless accounts?
- Can temporary access, JIT, or scoped permissions replace standing privileges?
- Are authentication, monitoring, and logging mechanisms commensurate with the privilege level?
- Are exceptions and emergency access still necessary, valid, and controlled?

The outcome for each permission or entitlement should be explicitly decided: retain, reduce, transfer owner, convert to temporary access, disable, revoke, or investigate further. Never conclude a review with merely a "viewed" status without a concrete decision.

## 3. Governance objectives of privileged access review

Privileged access review supports multiple governance goals:

- **Enforce least privilege:** maintain only permissions needed for work within appropriate boundaries.
- **Reduce attack surface:** limit accounts, roles, and access paths capable of causing major impact.
- **Prevent abuse and errors:** detect outdated permissions, overly broad rights, and conflicting permission combinations.
- **Manage identity lifecycle:** ensure access updates upon hiring, role changes, contract updates, or termination.
- **Protect critical assets:** control access to production, sensitive data, security platforms, and shared infrastructure.
- **Strengthen accountability:** identify owners, reviewers, approvers, and implementers of changes.
- **Support compliance and audit:** generate evidence that permissions were confirmed, acted upon, and verified.
- **Reduce vendor risk:** detect third-party access that is no longer needed or exceeds contract scope.
- **Improve IAM/PAM operations:** identify permission groups to migrate to JIT, vaulting, session controls, or automation.

Access review is a detective control. It complements preventive controls like pre-provisioning approvals, MFA, PAM, and lifecycle automation; it does not replace them.

## 4. Scope of identities and permissions to review

A reliable review must define the complete population. Pulling a user list from a single directory while omitting cloud accounts, local admins, API keys, or service identities produces a false sense of security.

### 4.1. Human accounts

- OS, database, network, and application administrator accounts.
- Tenant, cloud subscription, project, and SaaS platform administrator accounts.
- Security accounts such as SIEM, EDR, IAM, PAM, DLP, and KMS.
- Production operations, customer support, and data-processing accounts.
- Vendor, consultant, partner, or outsourced personnel accounts.
- Emergency (break-glass) accounts.

### 4.2. Non-human identities

- Service accounts running background jobs or application integrations.
- Workload identities, managed identities, and cloud service principals.
- API keys, access tokens, certificates, and system credentials.
- CI/CD accounts, build agents, deployment bots, and automation identities.
- Backup, monitoring, synchronization, or automated data-access accounts.

Non-human identities require an accountable individual or team owner, purpose, permission scope, target systems, authentication method, secret storage location, and rotation/revocation process. You cannot ask a service account to attest to its own access.

### 4.3. Direct and inherited permissions

Reviews must account for:

- Permissions assigned directly to users or service identities.
- Permissions via nested groups or dynamic groups.
- Permissions via roles, policies, permission sets, or entitlement bundles.
- Permissions inherited from folders, subscriptions, projects, databases, tenants, or resource hierarchies.
- Permissions via trust relationships, federation, delegated administration, or cross-account access.
- Permissions granted via workflows, pipelines, or intermediary management tools.

Looking solely at role names without analyzing effective permissions can miss actual privilege levels. A role named "ReadOnly" may still allow reading sensitive data or accessing logs containing secrets.

### 4.4. Standing and temporary permissions

- **Standing privilege:** permissions maintained continuously, even when unused.
- **Eligible privilege:** identities eligible to activate privileges upon meeting conditions or approvals.
- **Just-in-time (JIT) access:** permissions granted for a brief window upon specific request.
- **Emergency access:** urgent permissions to sustain or restore services when normal processes are unavailable.

Reviews should examine both activated privileges and eligible privileges. Temporary permissions must also be checked for purpose, duration, approver, and usage logs.

## 5. Distinguishing identity, account, role, and entitlement

These concepts are related yet distinct:

| Concept | Meaning | Examples |
|---|---|---|
| Identity | Identity of a person, workload, or system | Employee, service principal, workload identity |
| Account | Sign-in object or identifier within a system | AD account, database account, cloud account |
| Role | Set of permissions defined by function | Database Administrator, Cloud Security Admin |
| Entitlement | Specific permission or capability assigned | Create user, delete snapshot, read customer table |
| Group | Mechanism grouping identities to assign permissions or policies | `prod-admins` group |
| Privilege path | Chain of relationships leading to effective access | User → group → role → project admin permission |

One person may hold multiple accounts across multiple systems; one account may hold multiple roles; one role may contain multiple entitlements. Therefore, account count alone does not reflect privilege exposure. Aggregate by identity and effective access while preserving links to each source system.

## 6. Determining privilege tiers and stratifying reviews

Not all administrative permissions carry the same impact. Organizations should tier privileges based on ability to alter systems, data scope, ability to grant permissions to others, and service criticality.

### Tiering factors

- Can it create, modify, or delete identities and permissions?
- Can it alter security configurations, disable logging, or bypass controls?
- Can it access sensitive data or export bulk data?
- Can it deploy code or modify production systems?
- Does it span multiple systems, tenants, or organizational units?
- Can it alter keys, secrets, backups, or recovery mechanisms?
- Can it approve transactions or self-approve its own actions?
- Does the system support critical services or essential operations?

### Example tiering model

| Tier | Characteristics | Suggested review approach |
|---|---|---|
| Tier 0 / Enterprise critical | Root identity, domain, tenant, or enterprise-wide control plane administration | Frequent review, senior owners, independent checks, continuous monitoring, and JIT where feasible |
| Tier 1 / Critical platform | Production systems, critical databases, core network, or security platform administration | Shorter review cycles, effective permission analysis, and verification of revocation actions |
| Tier 2 / Business application | Business unit application, data, or service administration | Risk-based review, confirmation by app/data owners and BU managers |
| Tier 3 / Limited scope | Narrowly scoped permissions with low impact and no significant escalation paths | General schedule review, checking exceptions and role changes |

Tier names are illustrative. Organizations must craft definitions fitting their architecture and governance model. Even a small SaaS permission can belong to a high tier if it manages sensitive data or can grant access to downstream systems.

## 7. Data sources and population completeness

The review population comprises all in-scope identities, accounts, roles, and entitlements for the cycle. Population completeness is a prerequisite: if accounts or permission relationships are missing, reviewers cannot certify total privilege exposure.

### Common data sources

- Identity Providers and directories such as AD/LDAP or SSO platforms.
- IAM/IGA systems and entitlement catalogs.
- PAM, password vaults, session managers, and temporary access systems.
- Cloud control planes, subscriptions, projects, organizations, and IAM policies.
- Operating systems, databases, network gear, and security tooling.
- Business applications, SaaS, ERP, CRM, and data platforms.
- CI/CD platforms, source control, artifact registries, and secret managers.
- HR, contractor, vendor directories, and contract records.
- CMDB, application inventories, service catalogs, and owner registries.
- Provisioning logs, role-change logs, and usage histories.

### Completeness checks

Before distributing lists to reviewers:

1. Define in-scope systems, tenants, environments, and identity types.
2. Reconcile account inventories against identity sources and target systems.
3. Include local accounts, emergency accounts, service identities, and cloud permissions where relevant.
4. Resolve nested groups, inherited roles, and trust relationships.
5. Identify ownerless accounts, orphaned accounts without matching users, or records out of sync with HR/vendor sources.
6. Record extraction date, source, queries, filters, and excluded object types.
7. Confirm counts and variances with system owners.

Never declare a system's review complete if source data is incomplete. Limitations must be documented, impact assessed, and remediation planned.

## 8. Criteria for evaluating each privileged entitlement

Reviewers must make decisions against shared criteria rather than gut feel or simply because a user has held the access for a long time.

### Job need

- Does the person or workload still perform tasks requiring the permission?
- Have roles, projects, contracts, or responsibilities changed?
- Is the permission actually used in operational work?
- Can the work be done with lower privileges?

### Scope and permission level

- Does access exceed necessary resources, data, or environments?
- Is tenant-wide admin granted when only single-project admin is needed?
- Are unnecessary read, write, delete, export, or permission-grant rights included?
- Can it be replaced by a role scoped by resource, time, or conditions?

### Ownership and traceability

- Does the account/identity have a clear owner?
- Are purpose, system, application, and environment documented?
- Are initial approval and provisioning basis available?
- Can activities be traced to an accountable individual?

### Authentication and session controls

- Is MFA or strong authentication enforced?
- Are named individual accounts used instead of shared accounts?
- Are passwords/secrets vaulted and rotated per policy?
- Are session timeouts, source restrictions, and activation conditions enforced?
- Are logging, monitoring, and session recording adequate?

### Segregation of duties

- Does the creator simultaneously hold approval rights?
- Can the user self-grant permissions or alter logs to hide actions?
- Does it conflict with control, reconciliation, or audit duties?
- Are approved compensating controls present if duties cannot be separated?

## 9. Reviewing segregation of duties and toxic combinations

**Segregation of duties (SoD)** prevents one individual from executing all sensitive steps without independent oversight. A **toxic combination** is a set of permissions creating significant conflict or abuse potential.

Examples of combinations to evaluate:

- Creating vendors and approving payments to those vendors.
- Creating transactions and self-approving transactions.
- Granting IAM access and deleting audit logs of provisioning activity.
- Deploying production code and altering test results or release approvals.
- Administering databases and disabling logging/audit trails.
- Managing encryption keys and accessing data independently without oversight.
- Creating admin accounts and approving requests for those same accounts.

### How to review SoD

1. Identify processes and steps carrying conflict risk.
2. Define pairs or sets of entitlements that must not coexist.
3. Aggregate direct, inherited, and group-based permissions.
4. Locate users or workloads holding conflicting combinations.
5. Verify whether permissions actually allow executing the conflicting steps.
6. Assess severity, context, and compensating controls.
7. Separate permissions or establish evidenced independent checks.

Not every co-occurring permission pair constitutes a violation. Verify practical exploitability, scope, and compensating controls. If an SoD exception is accepted, it requires an owner, approver, expiration, monitoring, and a retirement plan where feasible.

## 10. Review frequency and trigger events

Frequency must reflect privilege level, asset sensitivity, rate of change, and risk level. No single cycle fits all systems.

### Periodic reviews

Illustrative scheduling approach:

| Scope | Reference cycle | Rationale |
|---|---|---|
| Enterprise-level / Tier 0 privileged identities | Monthly or more frequently per policy | Very broad impact if abused |
| Production and critical platform admin accounts | Quarterly or shorter cycles | High privileges and frequent changes |
| Business application admin access | Quarterly or semi-annually by risk | Depends on sensitivity and scale |
| Service accounts and workload identities | Risk-based cycle combined with owner/usage reviews | No direct human user yet may hold long-lived rights |
| Vendor accounts | By contract term, periodically, and upon service changes | Access depends on support scope and third-party status |
| Break-glass accounts | Periodic readiness tests and post-use reviews | Must stay ready yet tightly controlled |

These cycles are illustrative, not legal mandates or universal standards. Policies must set final cadences based on risk assessments, obligations, and operational capacity.

### Event-driven reviews

Do not wait until the next scheduled review when material changes occur. Triggers may include:

- Employee transfer, function change, or termination.
- Contractor or vendor contract end or scope change.
- Decommissioning of a project, application, or environment.
- Anomalous account behavior or suspected compromise.
- Changes to architecture, tenants, trust relationships, or cloud permissions.
- Detection of SoD conflicts, ownerless accounts, or prolonged unused privileges.
- Findings from incidents, audits, or compliance assessments.
- Changes in criticality of data or services.

## 11. Roles and responsibilities in reviews

Privileged access reviews must distinguish those who understand business need, those who understand technical assets, decision-makers, and revocation executors.

| Role | Responsibilities |
|---|---|
| Identity owner | Maintain identifier and link to accountable person/workload |
| Account/technical owner | Confirm purpose, systems, effective access, and technical operation |
| Resource/data owner | Confirm access aligns with asset sensitivity and intended usage |
| Manager/business owner | Confirm current business need and personnel role |
| Privileged access/PAM team | Supply permission lists, manage vaults, JIT, sessions, and support changes |
| IAM/IGA team | Coordinate campaigns, aggregate data, run workflows, send reminders, and report |
| Security/GRC | Define criteria, tier risks, oversee exceptions, and report |
| HR/vendor management | Provide personnel statuses, contracts, and lifecycle events |
| Risk owner | Assess residual risk and propose acceptance within authority |
| Authorized approver | Decide on exceptions, critical privileges, or threshold-exceeding risks |
| Internal audit | Independently evaluate process design and operation; never certify on behalf of business owners |

Reviewers must have sufficient knowledge and authority to confirm need. Never allow the holder of privileged access to self-certify their own privileges. For highly sensitive privileges, obtain confirmation from both business managers and asset owners or independent controls.

## 12. Privileged access review process

A complete process may follow these steps:

### Step 1: Define scope and objectives

Select systems, tenants, environments, identity types, entitlement types, and review period. Define privilege tiers, evaluation criteria, and certifiers.

### Step 2: Collect permission data

Extract accounts, identities, groups, roles, policies, entitlements, activity status, owners, grant timestamps, and change histories from designated sources.

### Step 3: Verify completeness and normalize

Reconcile against asset inventories, HR, vendor, IAM, and target system sources. Resolve inherited permissions, nested groups, and trust relationships. Flag records missing owners or unclear data.

### Step 4: Pre-review risk analysis

Identify ownerless accounts, dormant accounts, overly broad permissions, SoD conflicts, shared accounts, out-of-hours access, or unapproved grants. Prioritize high-impact cases.

### Step 5: Distribute lists to reviewers

Each record must display identity, effective permissions, systems/resources, purpose, history, and criteria so reviewers can decide. Avoid sending bare role names without explaining what permissions allow.

### Step 6: Certify and decide

Reviewers choose retain, reduce, revoke, transfer ownership, investigate, or propose an exception. Decisions require rationale, certifier identity, and timestamp.

### Step 7: Independent approval when needed

Critical privileges, SoD exceptions, or above-threshold access require approvers per the authority matrix. Reviewers must not self-approve their own exceptions.

### Step 8: Execute actions

IAM/PAM or system owners implement changes. Create tickets and record implementer, timestamp, system, and status.

### Step 9: Post-change verification

Reconcile effective permissions post-remediation, check inherited access, and confirm no unintended access paths remain. Sensitive access requires independent verification or technical evidence.

### Step 10: Close campaign and report

Summarize completion rates, decisions, open actions, exceptions, data gaps, and residual risks. Mark reviews complete only when closure criteria are satisfied or open items transition to tracked remediation records with owners and deadlines.

```mermaid
flowchart TD
    A[Define scope and criteria] --> B[Collect identities and permissions]
    B --> C[Reconcile, normalize, and check completeness]
    C --> D[Analyze excessive access and conflicts]
    D --> E[Distribute lists to reviewers]
    E --> F[Retain, reduce, revoke, or investigate]
    F --> G{Exception needed?}
    G -->|Yes| H[Route for approval and record conditions]
    G -->|No| I[Generate IAM/PAM action]
    H --> I
    I --> J[Verify effective permissions post-action]
    J --> K[Report and close campaign]
```

## 13. Guidance for reviewers making decisions

Reviewers must evaluate permissions against current work context and risk, rather than merely assuming past grants remain valid.

### Decision options

| Decision | When to use | Next step |
|---|---|---|
| Retain | Access remains needed, appropriate, and owned | Record rationale and next review date |
| Reduce | Access is broader than required | Specify entitlements to remove or constrain |
| Revoke | No longer needed or invalid | Create revocation task and verify |
| Transfer ownership | Account/service identity still needed but owner changed | Identify new owner and confirm accountability |
| Investigate | Insufficient info or anomalous indicators | Apply interim controls, investigate, and set decision deadline |
| Exception/acceptance | Special justification permitted by policy | Route to approver, record scope, compensating controls, and expiration date |

### Questions for each entitlement

1. Which person or workload uses this permission?
2. Which specific actions does this permission enable?
3. Do current duties require those actions?
4. Can it be replaced by lower or temporary permissions?
5. Is access scoped accurately by resource, environment, and time?
6. Does it conflict with other duties?
7. Are owner, approval, and usage evidence appropriate?
8. If retained, what monitoring or conditions are required?

### Handling unresponsive reviewers

Never treat silence as automatic approval. Policies must specify response deadlines, reminders, escalations, and overdue handling. For critical privileges, policies may require temporary suspension or revocation lacking confirmation per approved rules, provided operational impact and fallback options are evaluated. Final decisions must be recorded.

## 14. Managing break-glass and emergency access

Break-glass accounts are special identities used when standard authentication, IAM, or processes are unavailable. These accounts must stay ready for emergencies yet pose major risks if abused.

Break-glass reviews should verify:

- Is the account genuinely necessary with a clear purpose?
- Are account counts minimized and scopes constrained?
- Are credentials stored and protected under appropriate controls?
- Are emergency access, approval, or situational notification procedures defined?
- Do alerts trigger whenever the account is used?
- Does each usage link to an actor, reason, timestamp, and ticket?
- Are credentials rotated after usage or per policy?
- Are periodic tests conducted to confirm readiness without unauthorized alterations?

Account testing must be scheduled carefully to avoid lockouts or service outages. After each use, review activities, resulting changes, and privileges used immediately rather than waiting for the next periodic cycle.

## 15. Reviewing service accounts and workload identities

Service accounts and workload identities follow lifecycles distinct from employee accounts. They often persist long-term, run automatically, and receive broad rights to prevent job failures. Because they lack direct human users, establishing ownership and purpose is central.

### Required information

- Identifier name, account type, and originating system.
- Consuming application, service, or job.
- Technical owner and business owner.
- Purpose, accessed resources, and environments.
- Effective permissions, roles, groups, and trust relationships.
- Authentication method, credential storage location, and rotation mechanism.
- Usage frequency, last used timestamp, and access sources.
- Dependencies, run schedules, and impact if disabled.
- Replacement or revocation plan when the application retires.

### Review criteria

- Is the service active with an accountable owner?
- Are permissions restricted strictly to necessary resources and jobs?
- Are static credentials used where managed identities or federation are possible?
- Are secrets vaulted and rotated per policy?
- Are unnecessary interactive or direct login permissions enabled?
- Can read/write/admin rights be split by task?
- Do logs and alerts cover anomalous behavior?
- Is the account reviewed when applications or vendors change?

Do not revoke a service account solely for lacking interactive logins. Inspect job histories and dependencies prior to disabling to prevent service disruption. If no owner is identified, escalate and treat as an identity governance risk.

## 16. Reviewing cloud and SaaS administrative access

Cloud and SaaS environments feature diverse role, policy, and inheritance models. One identity may hold permissions spanning multiple accounts, subscriptions, projects, folders, or tenants.

Reviews must examine:

- Permissions granted at organization, tenant, subscription, project, resource group, and resource levels.
- Roles assigned directly, via groups, policies, or federation.
- Permissions to create/assign roles, alter trusts, manage keys, or disable logging.
- Permissions accessing data, snapshots, backups, object storage, and secrets.
- Control plane and data plane permissions.
- Vendor admin accounts or delegated administrators.
- Application admin rights, integrations, OAuth grants, and API tokens in SaaS.
- Permissions in CI/CD, source repositories, package registries, and deployment environments.

Role names alone cannot confirm privilege levels. Analyze actual permissions, wildcards, policy conditions, scope, and combinations with other roles. In cloud environments, inspect privilege escalation paths—for instance, policy-modification rights that allow granting broader admin access.

## 17. Handling excessive privileges, orphaned accounts, and unused permissions

### Excessive privilege

Permissions exceeding job needs must be reduced to least privilege. Before reducing, confirm dependent functions and coordinate with owners to prevent outages. Decisions should specify entitlements to remove, scope, and timing.

### Orphaned account

Accounts lacking valid linked humans or owners. Verify origin, permissions, activity, and dependencies. High-privilege ownerless accounts require prioritized control. They may be temporarily disabled per procedure if no valid need exists, following impact assessment.

### Dormant account

Inactivity over a defined period may suggest access is unneeded, or it may indicate a standby account or scheduled job. Reconcile history, owner, and purpose before revoking.

### Unused permissions

Logs showing no usage during a window support reduction decisions, though they do not automatically prove a permission is useless. Ensure the observation window is sufficiently long, logs are complete, and rare periodic tasks are accounted for.

### Shared accounts

Shared accounts erode accountability. Wherever feasible, migrate to named individual identities and grant access via PAM or individual attribution mechanisms. If a shared account must remain for equipment or technical constraints, enforce ownership, vaulting, session control, logging, and rotation mechanisms.

## 18. Remediation and post-review verification

Reviews matter only when decisions are executed and verified. A campaign may record many decisions while remediation tickets remain incomplete.

### Common remediation actions

- Revoke unneeded entitlements or accounts.
- Reduce permissions or swap broad roles for scoped roles.
- Convert standing privileges to JIT/eligible access.
- Add MFA, vaulting, session recording, or source access restrictions.
- Assign new owners to service accounts or vendor identities.
- Rotate secrets, keys, or credentials per procedure.
- Separate conflicting duties and add independent approvals.
- Disable orphaned accounts after verifying dependencies.
- Investigate activity if signs of abuse or anomalous access appear.
- Update catalogs, role models, onboarding/offboarding flows, and review triggers.

### Action verification

After changes, verify on source systems:

1. Was the entitlement removed or reduced accurately per the decision?
2. Do permissions inherited via groups, policies, or trusts remain active?
3. Were associated tokens, keys, sessions, or credentials revoked/rotated as needed?
4. Do alternate accounts or access paths retain the same privilege?
5. Did the system record the implementer, timestamp, and outcome?
6. Were business operations impacted and are safe adjustments required?

Never close tickets based solely on an implementer's "Done" status. Require technical evidence or independent verification commensurate with risk level.

## 19. Exception management and risk acceptance

Privileged access may occasionally need retention despite failing standard criteria—for example, legacy systems lacking JIT support or urgent access for a rare role. Exceptions must be tightly governed.

Exception records require:

- Affected account, identity, entitlement, and assets.
- Business justification and why standard controls cannot apply.
- Likelihood, impact, and residual risk assessment.
- Scope of permissions, users, environments, and duration.
- Compensating controls such as monitoring, session recording, or dual approval.
- Accountable owner and properly authorized approver.
- Expiration date, re-review criteria, and retirement plan.
- Monitoring evidence and usage history.

Risk acceptance does not turn excessive access into compliant access. It simply documents accepting risk under defined conditions and timeframes. Never auto-renew; re-evaluate whenever systems, duties, or risk levels change.

## 20. Review evidence and records

Records must enable others to verify which population was reviewed, who decided, on what basis, and whether actions completed.

| Record category | Suggested fields |
|---|---|
| Review campaign | ID, objectives, scope, period, start/end dates, and coordinator |
| Population | Source, extraction timestamp, counts of identities/accounts/entitlements, and filters |
| Identity | ID, identity type, owner, status, unit, vendor, or workload |
| Permissions | Role, entitlement, scope, resource, effective permissions, and privilege path |
| Justification | Purpose, duties, initial approvals, contracts, and usage history |
| Decisions | Retain, reduce, revoke, transfer, investigate, or exception; rationale and reviewer |
| Approvals | Approver, authority, timestamp, and conditions |
| Actions | Ticket, implementer, deadline, status, and outcome |
| Verification | System evidence, verifier, verification date, and conclusion |
| Exceptions | Risk owner, approver, compensating controls, expiry, and re-review date |
| Campaign results | Completion rate, exceptions, missing data, overdue items, and residual risks |

Evidence must be protected from tampering, retained per policy, and appropriately access-controlled. When exporting permission lists, avoid including secrets or unnecessary sensitive data in review files. If reviewers need detailed views, use controlled systems with access logging.

## 21. Metrics for tracking privileged access reviews

Metrics should reflect population quality, decision effectiveness, and action completion—not merely the count of reminder emails sent.

| Metric | Meaning | Notes |
|---|---|---|
| Privileged account ownership rate | Clarity of accountability | Calculate over fully verified population |
| In-scope entitlement review rate | Review coverage | Distinguish reviewed items from auto-approved items |
| On-time review completion rate | Execution discipline | Track critical systems separately |
| Excessive privileges detected | Overprivilege identification capability | Analyze by severity and origin |
| Orphaned/dormant account count | Identity lifecycle quality | Track age and privilege level |
| Unresolved SoD conflicts | Segregation of duties exposure | Categorize by impact and exceptions |
| Median time to revoke access | Decision execution speed | Measure from decision to system verification |
| Verified action rate | Review closure quality | Do not rely solely on ticket completion |
| Overdue exception count | Backlog of accepted risk | Report owners and approvers |
| Service identity ownership/purpose rate | Non-human identity governance quality | Reconcile catalog with live systems |
| Standing privileges migrated to JIT | Standing privilege reduction | Assess feasibility and operational impact |

Each metric needs a definition, formula, data source, owner, frequency, and escalation threshold. A high review completion rate does not indicate good access governance if reviewers rubber-stamp approvals without checking actual permissions.

## 22. Practical example: Cloud administrative access review

An enterprise runs multiple cloud projects supporting customer and internal systems. The IAM team exports users, groups, service principals, and role assignments from the cloud platform. The review uncovers an engineer who transferred to data analytics yet retained subscription admin access; a legacy project service principal still holding write rights on multiple storage accounts; and a vendor support group holding production access.

### Verifying population and effective access

The team reconciles cloud exports against HR, the application catalog, and vendor lists. They resolve group and role inheritance and map the exact resource scope each role impacts. They check grant dates, owners, recent activity, and approvals.

### Review decisions

- Transferred engineer: reduce subscription admin rights to required read-only data access, and verify no inherited roles remain.
- Legacy project service principal: verify dependencies with the application owner, replace with a scoped identity if still needed, and revoke unnecessary write rights.
- Vendor group: confirm contract and support requests, migrate to time-bound JIT requiring per-session approval and session recording.

### Verification and reporting

IAM/PAM executes the changes. Reviewers inspect post-change role assignments, confirm inherited permissions are gone, and link ticket evidence to the campaign. Remaining exceptions record owners, approvers, and expirations. The report summarizes permissions reduced/revoked, items under investigation, and any data limitations.

## 23. Practical example: Reviewing service accounts and break-glass accounts

A payment platform uses multiple service accounts for reconciliation, backups, and notifications. The system also maintains two break-glass accounts to restore administrative access if SSO fails.

A review discovers one service account holds database admin rights despite needing only to read several tables; another account lost its owner after a development team dissolved; and break-glass accounts went unused for a long time with no evidence of recent readiness tests.

The team checks run schedules and dependencies before reducing privileges. The first service account is narrowed to schema-scoped read access; the ownerless account is traced to identify a new owner, confirmed the application retired, and revoked after dependency checks. For break-glass accounts, the team confirms purpose, credential protection, executes a controlled readiness test, verifies alerts, and retains results. When used in testing, credentials are handled per post-use policy.

Review results must separate reduced permissions, revoked accounts, and tested break-glass accounts. Never lump all three distinct outcomes into a single "accounts reviewed" count.

## 24. Common mistakes

- **Reviewing only accounts named admin:** overlooking roles, groups, policies, cloud permissions, API tokens, and workload identities.
- **Inspecting only direct permissions:** ignoring inherited access, nested groups, and trust relationships.
- **Assuming unused means unneeded:** overlooking rare tasks, standby accounts, and incomplete logs.
- **Allowing privilege holders to self-certify:** undermining independence and review accountability.
- **Sending role lists without permission explanations:** reviewers fail to understand actual allowed actions.
- **Auto-approving when reviewers stay silent:** creating baseless approvals.
- **Marking complete upon ticket closure:** failing to verify actual system privileges were revoked or reduced.
- **Neglecting service accounts:** overlooking long-lived non-human identities.
- **Ignoring vendor accounts:** leaving permissions active after contracts or needs end.
- **Skipping SoD checks:** missing permission combinations enabling one person to execute and approve sensitive actions.
- **Leaving exceptions open-ended:** turning temporary access into standing privileges.
- **Skipping population checks:** declaring reviews complete despite missing systems or data sources.
- **Revoking without impact assessment:** risking disruption to critical services or jobs.

## 25. Implementing and sustaining a review program

To build a sustainable privileged access review program, organizations can follow this sequence:

1. **Define policy:** specify privileged access, identity types, tiers, criteria, and frequencies.
2. **Build inventory:** link identities, accounts, roles, entitlements, resources, owners, and source systems.
3. **Verify population:** reconcile sources, resolve inherited permissions, and document exclusions.
4. **Tier risks:** prioritize permissions with wide blast radius, sensitive data, or critical systems.
5. **Design workflows:** assign reviewers, approvers, deadlines, reminders, and escalations.
6. **Standardize decisions:** use retain, reduce, revoke, transfer, investigate, and exception options.
7. **Integrate IAM/PAM:** automate permission extraction, ticket creation, JIT, and change verification where feasible.
8. **Govern exceptions:** enforce owners, justifications, compensating controls, approvers, and expirations.
9. **Track KPIs/KRIs:** measure coverage, excessive privileges, revocation time, SoD conflicts, and overdue exceptions.
10. **Continuously improve:** use audit findings, incidents, and architectural changes to tune scope, cadence, and criteria.

### Self-check checklist

- [ ] Privileged access definition covers inherited permissions and non-human identities.
- [ ] Account, identity, role, and entitlement inventories exist per system.
- [ ] Review population is reconciled against HR, vendor, and asset inventories.
- [ ] Every account/service identity has a clear owner and purpose.
- [ ] Reviewers never self-approve their own privileges.
- [ ] Review criteria cover least privilege, SoD, scope, MFA, and logging.
- [ ] Frequency is risk-tiered with event-driven triggers.
- [ ] Reviewers receive sufficient context to understand effective access.
- [ ] Decisions are recorded and actions carry deadlines.
- [ ] Revocations/reductions are verified on source systems.
- [ ] Break-glass, service accounts, and vendor identities receive tailored handling.
- [ ] Exceptions have owners, approvers, compensating controls, and expiration dates.
- [ ] Evidence is traceable and protected.
- [ ] Metrics reflect review quality and actual remediation.

Privileged access reviews help organizations keep administrative rights aligned with actual need, properly scoped, and accountable. When populations are verified complete, reviewers understand effective permissions, decisions are executed, and revocations are validated, organizations reduce excessive privileges, curb privilege escalation paths, and strengthen control over critical assets. This activity must be sustained both periodically and upon events, integrated with IAM, PAM, continuous monitoring, and risk governance so privileged rights always match real operational requirements.
