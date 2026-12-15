# Access Review Evidence

An access review is a periodic activity verifying that every user, service account, and operations group holds only the permissions necessary to perform their job. For systems storing password hashes, salts, peppers, and authentication data, the review must cover the primary database, backups, administrative tools, secret managers, KMS/HSM, deployment pipelines, and the compliance evidence repository.

An exported list of permissions does not by itself prove permissions were reviewed. Review evidence must demonstrate that system scope was complete, identities and permissions were reconciled against job duties, an authorized owner made decisions, exceptions are time-bound, and excess permissions were revoked. Evidence must also be reliable enough for an independent reviewer to reconstruct who reviewed what, when, and with what outcome.

In the password hashing module, access review has direct bearing on offline guessing risks. Anyone with read access to the database can extract password hashes to guess passwords outside the login flow. Anyone with access to the pepper or protection keys can weaken an additional layer of defense. Anyone with read access to backups or snapshots can obtain data from a copy less heavily monitored than production. Therefore, reviews must examine effective permissions across every data path, not merely application-level permission groups.

After this lesson, learners will be able to:

- Identify the systems, data, and identities that must be included in an access review cycle.
- Evaluate permissions for users, groups, service accounts, vendors, and emergency accounts.
- Collect complete, traceable, and verifiable evidence.
- Record decisions to retain, modify, revoke, or approve exceptions with clear justification.
- Track remediation and verify permissions were actually changed.
- Protect review evidence so compliance records themselves do not become a source of credential leakage.

## 1. What Risks Does an Access Review Control?

An access review answers the question: "Who can access this asset, is that access still needed, and who confirmed it?" This activity detects permissions lingering too long after staff transfer teams, orphaned service accounts, overly broad administrative privileges, unrevoked vendor access, or accounts able to read authentication data unnecessarily for their role.

For password hashing, the consequences of access depend on the data and the ability to combine permissions:

| Asset | Permissions to Review | Risk if Overly Broad |
|---|---|---|
| Account database | SELECT on users/credentials tables; dump, export, backup rights; schema admin rights | Extract password hashes, salts, auth metadata, or personal data for offline guessing |
| Read replicas and analytics stores | Read access to replicas, data lakes, staging tables, and reporting datasets | Copies may hold the same sensitive data under weaker controls |
| Backups, snapshots, object storage | List, read, download, share, create snapshots, and modify policies | Exfiltrate entire database via backup path |
| Secret manager | Read, write, create versions, delete, and grant secret permissions | Expose peppers, API keys, or service credentials |
| KMS/HSM | Key usage, decrypt, sign, modify policy, key administration | Unlock encrypted data or alter secret protection |
| Login and admin systems | View auth config, change policy, reset accounts, impersonate identities | Alter password verification or take over accounts |
| CI/CD and operations systems | Read env vars, pipeline secrets, deploy code, run migrations | Extract secrets or deploy code to exfiltrate data |
| Compliance evidence store | Read, download, edit, delete, and share reports, logs, config screenshots | Expose sensitive data in evidence or tamper with approved records |

Not all permissions carry the same risk level. Read access to an aggregate dashboard differs from direct read access to the credentials table. Permission to use a key for a specific operation differs from permission to administer the key's policy. Access reviews must specify what actions can be performed, the impacted asset, and the data scope exposed by those actions.

### How Does an Access Review Differ from Audit Logs?

Audit logs record events that occurred—for example, a principal reading a table, downloading an object, or changing a permission. An access review examines what permissions are available, why they are needed, and the accountable owner's decision. The two activities complement each other:

- An access review can catch an account that still has database read permission even if it has never used it.
- Audit logs can show a legitimately authorized account using its access at an unusual time, source, or volume.
- Combined, reviewers can compare granted permissions against actual behavior to spot excess access or suspicious usage.

"No usage events seen" does not automatically mean a permission can be ignored. Unused permissions can still be abused if the account is compromised. Conversely, frequent usage by an account does not prove the permission still aligns with current job duties.

## 2. Defining Review Scope and Cadence

Before each review cycle, define the objective, data cutoff timestamp, assets, environments, identity types, and approvers. Scope should be derived from the actual asset inventory and data flows.

For an authentication system, trace the data from account creation through storage, verification, backup, and deletion:

1. Registration or password change application generates the password hash.
2. Database stores the hash, salt, and algorithm metadata.
3. Password verification service reads the record to verify login.
4. Secret manager or HSM holds the pepper if the system uses one.
5. Backups, snapshots, and replicas copy the data.
6. Analytics, support, and operational pipelines may access portions of data or metadata.
7. Monitoring systems and evidence stores retain configurations, logs, or test results.

From this map, list the accessible assets and identities. Do not review only direct user permissions; include permissions inherited from groups, roles, policies, service principals, workload identities, and temporary grants.

Review cadence should reflect sensitivity, permission churn, and organizational control requirements. Example:

| Scope | Reference Review Cadence | Events Triggering Out-of-Band Review |
|---|---|---|
| Admin access to DB, secret manager, KMS/HSM | Monthly or short cycle defined by organization | Emergency access grant, admin change, suspected secret exposure |
| Read access to DB and credentials tables | Quarterly or more frequently if data/risk is high | Service account change, data migration, access incident |
| Backups, snapshots, object storage, and replicas | Quarterly; verify policies after changes | Bucket permission change, new snapshot, unexpected sharing detected |
| CI/CD, pipelines, and workload identities | Quarterly and after major changes | New runner added, deployment role change, new secret |
| Compliance evidence repository | Quarterly or per records assurance cycle | Auditor change, record sharing request, modification/deletion detected |

This cadence serves as a reference for designing the process. Organizations must adjust it based on data classification, operating model, contractual obligations, and applicable regulations. Certain changes must be handled immediately upon occurrence rather than waiting for the next scheduled cycle.

## 3. Identifying Full Population of Identities and Effective Permissions

A trustworthy access review starts with a complete population: all identities and permissions in scope as of the cutoff point. If the exported list misses inherited roles, legacy accounts, or vendor access, approvers cannot reach a complete conclusion.

### Identity Categories to Include

- **Employees:** user accounts, administrators, customer support, DBAs, security engineers, and operators.
- **Service accounts:** application accounts, backup jobs, migrations, reporting, monitoring, and integrations.
- **Workload identities:** identities for containers, virtual machines, functions, CI/CD runners, or cloud workloads.
- **Vendors and third parties:** support accounts, consultants, outsourced operations, and remote access accounts.
- **Emergency accounts:** break-glass accounts, backup admin accounts, and temporary privilege escalations.
- **Other technical identities:** federated roles, synced groups, automated tokens, system credentials, and non-interactive accounts.

For each identity, collect relevant attributes: unique identifier, account type, owner, unit or workload, active status, creation date, expiration date, last login or usage, grant source, and approver. Do not rely on display names because names can change or collide.

### Direct, Inherited, and Temporary Permissions

Reconcile all of the following:

- Permissions assigned directly to users or service accounts.
- Permissions via groups, roles, nested groups, and policies.
- Administrative permissions capable of granting further permissions.
- Impersonation, assume-role, or delegation rights.
- Temporary permissions granted via just-in-time workflows.
- Data access via APIs, consoles, pipelines, or copies.

Someone might lack direct SELECT permission on the database yet still hold assume-role access to the backup service. An engineer might be unable to read secrets directly yet have permission to edit a pipeline to print secrets to logs. Actual access paths must be traced to evaluate effective permissions.

### Evaluating Permissions Alongside Actual Activity

Usage history provides useful context. You can collect last activity timestamp, action type, connection source, usage count, and accessed assets. Use this data to ask owners:

- What function does this permission serve?
- Does the current role still require this permission?
- Can broad access be narrowed by table, action, or duration?
- Is the account still used by an active workload?
- How can the owner and purpose of a service account be verified?

Do not use "last used" as the sole criterion. A backup account may run only monthly; an emergency account may go unused for months while still needing to exist under strict safeguards. These cases require a documented owner, schedule, or activation condition.

## 4. Executing an Access Review Cycle

A process can be broken down into the following steps:

1. **Lock scope.** Record the control objective, systems, assets, environments, timeframe, identity groups, and approvers.
2. **Collect population.** Export identities, direct permissions, inherited permissions, temporary permissions, and owner relationships from authoritative sources.
3. **Verify completeness.** Reconcile counts of accounts, groups, roles, and permissions against the asset inventory, IAM, and platform configuration. Explain discrepancies.
4. **Classify risk.** Flag administrative privileges, authentication data read access, key usage rights, backup download rights, log modification rights, and evidence management rights.
5. **Route to authorized owners.** System or data owners confirm business need; identity or security owners assist in assessing technical permissions.
6. **Record decisions.** For each permission, choose retain, reduce scope, revoke, reassign owner, or approve a time-bound exception.
7. **Execute remediation.** Create tickets for permissions needing changes, assign owners and due dates; prioritize high-risk permissions.
8. **Verify after change.** Inspect live configuration and test to confirm the identity can no longer perform revoked actions.
9. **Close and archive records.** Store the initial population, decisions, approvals, tickets, completion evidence, exceptions, and verification results.

### Role Separation for Accountable Decisions

| Role | Responsibility |
|---|---|
| System / data owner | Confirms whether accounts and permissions serve a valid business need |
| Direct manager or workload owner | Confirms personnel, duties, and service account ownership |
| IAM / DBA / Cloud administrator | Provides accurate permission data and executes approved changes |
| Security or compliance | Sets risk criteria, checks completeness, and tracks exceptions |
| Independent reviewer | Inspects decisions, evidence, and remediation per control requirements |

The person executing permission changes should not self-approve the business justification for those permissions whenever independent segregation is feasible. Privileged access requires separate approval and inspection controls appropriate to the organizational model.

## 5. Evaluating Permissions in a Password Hashing System

Not everyone operating an application needs to read password hashes. Analyzing permissions by component reduces the likelihood that a single compromised account can extract all authentication data.

### Databases and Credentials Tables

Review:

- Who has SELECT access on tables or columns holding password hashes, salts, and metadata?
- Who can run dumps, exports, bulk queries, or create replicas?
- Who has ALTER schema permissions, user creation, role assignment, or audit modification rights?
- Does the application use a dedicated principal with least privilege?
- Can reporting or support accounts read hashes unnecessarily for their duties?
- Is read access restricted by database, schema, table, column, or view?

A login service may need to retrieve hashes to verify passwords. However, customer support accounts usually need only account metadata and verification status; they do not need hashes displayed. Reporting jobs should use data with authentication fields stripped or masked.

### Secret Manager, Pepper, and KMS/HSM

Review read access and administrative access separately. Consumers may need to invoke a verification operation through a service without reading the pepper value. Separate permission to use a secret from permission to view, modify, export, or delete it where the platform supports doing so.

For KMS/HSM, examine:

- Who can invoke decrypt or unwrap operations?
- Who can modify key policies, grant permissions, or create new keys?
- Who can disable, schedule deletion, or alter key states?
- Does any principal have both database read access and access to related keys?
- Is access restricted by workload, key, environment, and network conditions?

When a single identity can read the database and access the pepper, the risk may exceed having either permission alone. Evaluate combined access paths rather than assessing permissions in isolation.

### Backups, Snapshots, and File Exports

Review who can create, read, download, share, delete, or change retention of copies. Identify an owner for each job and allowed storage destination. Backups typically contain more data than an application needs for a single function, so read access to backups must be treated like read access to the entire source dataset.

### CI/CD and Deployment Permissions

A pipeline may access secrets or deploy code capable of reading the database. Review permissions on runners, repository environments, deployment roles, users able to edit pipelines, and users able to approve releases. If someone editing code can alter build steps to exfiltrate secrets, deployment permissions must be treated as a data access path.

### Compliance Evidence Repository

The evidence repository may hold IAM screenshots, access logs, account lists, KMS configs, incident reports, or database metadata. Review:

- Who can view and download records?
- Who can replace, modify, or delete approved evidence?
- Who can share records outside the organization?
- Do auditor or vendor permissions have expiration dates?
- Are accesses and modifications to records logged?

Never place password hashes, peppers, session tokens, API keys, or secret values into an evidence package merely to prove a control exists. Use redacted configurations, metadata, check results, and references to secure secret management systems.

## 6. Recording Decisions, Exceptions, and Remediation

Every permission in the population must have a clear outcome. Never leave statuses blank or write generic notes like "reviewed" without stating whether the permission is accepted.

Common decisions:

| Decision | When Applied | Records to Retain |
|---|---|---|
| Retain | Permission is needed, owner confirms, scope is appropriate | Business justification, approver, and review date |
| Reduce | Permission partially exceeds need | Before/after permissions and change ticket |
| Revoke | Account no longer needed or permission disallowed | Reason, approver, revocation timestamp, and verification result |
| Reassign owner | Service account or asset lacks proper owner | Old/new owner, responsibility, and acceptance confirmation |
| Time-bound exception | Temporary need cannot yet be met via standard permissions | Reason, scope, compensating controls, approver, expiry date, and closure criteria |

Exceptions must be specific. For instance, "DBA needs high privileges" is insufficient; the record should state the required operations, target database, timeframe, work ticket, approver, and monitoring method. Emergency access must be documented after use and included in the next review cycle.

When an ownerless account is discovered, locate the person accountable for the workload or service before retaining permissions long-term. If no owner can be identified, flag the risk and escalate per organizational procedure. Do not arbitrarily assign an individual as owner based solely on the account name.

Remediation must be tracked until verified by evidence. A ticket marked "Done" does not guarantee the permission was actually revoked. Verify from the authoritative config source, test the blocked action with an appropriate test account, or reconcile post-change logs. For inherited permissions, check the root grant source; deleting a direct grant does not remove access granted via a group.

## 7. Reproducible Access Review Evidence Package

A sound evidence package allows an independent party to reconstruct the entire process. At minimum, include:

1. **Objectives and criteria:** control reviewed, scope, cadence, criteria for appropriate access, and accountable owners.
2. **Point-in-time population:** list of assets, identities, direct and inherited permissions; extraction timestamp; source system and extractor.
3. **Completeness check:** reconciliation against asset inventory, IAM, databases, cloud, and related systems; documented discrepancies and resolution.
4. **Decision log:** identity, asset, permission, owner, retain/modify/revoke/exception outcome, rationale, approver, and timestamp.
5. **Remediation:** ticket, assignee, due date, status, and evidence the permission changed.
6. **Independent verification:** post-change check results, verifier, method, and execution date.
7. **Exceptions:** scope, rationale, compensating controls, expiration date, approver, and tracking status.
8. **Review conclusion:** counts of permissions/accounts reviewed, decision counts, open remediations, residual risks, and cycle sign-off.

### Evidence Attributes

| Attribute | Question to Answer |
|---|---|
| Completeness | Does the population cover all assets and permissions in scope? |
| Accuracy | Is data pulled from authoritative sources at the right timestamp? |
| Traceability | Can we determine who extracted, who reviewed, who approved, and who made changes? |
| Integrity | Can tampering or replacement of records after approval be detected? |
| Timeliness | Were the review and remediation completed within the prescribed cycle? |
| Appropriateness | Are decisions tied to business need and asset risk? |
| Confidentiality | Does evidence avoid containing unnecessary secrets or sensitive data? |

A screenshot can help illustrate a configuration, yet is rarely sufficient on its own. Images may omit filters, timestamps, total record counts, or data sources. Save exports containing metadata, queries or filters used, source info, and supporting screenshots when needed.

### Protecting Integrity and Chain of Custody

Once complete, store records in a repository with write and deletion controls. Record timestamps, creator, source, version, and file integrity hashes if required by procedure. For critical records, use immutable storage or audited versioning to detect alterations. Repository administration privileges should be separated from the access review executor where possible.

Do not keep database dumps or password hash copies in the evidence store merely because they easily show contents. Prefer redacted permission lists, query reports, metadata, and verification results. If a piece of evidence must contain sensitive data, restrict readers, encrypt it, set a retention limit, and define a destruction process.

## 8. Example Access Review for an Authentication Service

Suppose a login service uses Argon2id to store password hashes. Hashes and salts reside in the database; the pepper is kept in a secret manager; backups are stored in object storage; CI/CD pipelines have permission to deploy the application. The review discovers the following permissions:

| Identity | Current Permissions | Initial Assessment | Decision |
|---|---|---|---|
| auth-service | Read account password verification fields | Needed for login flow; owner and workload confirmed | Retain; confirm column and environment restrictions |
| support-analyst | Read entire users table, including password hashes | Hashes unnecessary for support duties | Revoke hash read; switch to view containing support fields only |
| backup-job | Read database and write backups to designated bucket | Needed for recovery; verify download and delete rights | Retain least privilege; restrict destination and review logs |
| ci-runner-prod | Deploy auth-service and read certain runtime secrets | Needed for deployment; runner owner must confirm | Retain conditionally; separate secret read from pipeline edit rights |
| old-report-user | Read database with no active owner | No confirmed business need | Revoke after dependency check and archive evidence |
| security-admin | Administer secret manager and key policies | High-privilege access | Retain under independent approval, MFA, and action monitoring |

The review team collects the population from IAM, database grants, the secret manager, object storage, and pipelines. They reconcile principal counts against the asset inventory, identify that `support-analyst` inherited hash read rights via a group, and find `old-report-user` still exists despite the report being retired.

Decisions are routed to service and data owners. The DBA revokes the support group's read grant on the credentials table; IAM removes the group granting access to the legacy reporting account; the CI/CD team separates pipeline editing permissions from runtime secret access. Each change has a ticket and verifier.

After implementation, the verifier checks effective grants, confirms support accounts can read only the redacted view, confirms the legacy principal cannot access the database, and attempts secret access using a test runner with equivalent permissions. Results, timestamps, executor, and check sources are stored with the review cycle record.

This example illustrates that a "retain" decision still needs clear justification and bounds. `auth-service`'s permissions are necessary for password verification, yet remain restricted to required fields and actions. A CI runner's permissions can create an indirect path to secrets, so they must be assessed alongside pipeline modification capabilities.

## 9. Metrics for Tracking Access Review Quality

Metrics help show whether the process covers the right assets and remediates excess permissions on time:

- Percentage of sensitive assets in the inventory included in reviews.
- Percentage of identities and permissions in the population with confirmed owners.
- Percentage of decisions having an approver and business justification.
- Number of excessive permissions to read credential databases, secrets, or backups.
- Number of service accounts without an owner or re-evaluation date.
- Number of temporary privileged permissions not yet expired or revoked.
- Percentage of remediations completed on time.
- Mean time from revocation decision to verification that access is no longer effective.
- Number of overdue exceptions and recurring identical findings.
- Percentage of evidence packages containing complete population, provenance, timestamps, approvals, and verification.

Do not optimize solely for form completion rate. A review cycle can achieve 100% response rates while failing to catch excess access if owners rubber-stamp approvals in bulk. Sample sensitive permissions to inspect justifications, compare permissions against actual duties, and verify remediation independently.

## 10. Common Pitfalls When Collecting Evidence

- **Exporting only group lists:** effective permissions can originate from nested roles, policies, assumed roles, or temporary grants.
- **Omitting service accounts:** non-interactive accounts can still read databases, backups, or secrets.
- **Guessing owners from account names:** old or descriptive names do not prove current accountability.
- **Checking only last-used timestamps:** rarely used yet high-impact permissions still require review.
- **Allowing grantors to self-approve:** lack of independent review prevents objective assessment of privileged access.
- **Recording "reviewed" without decisions:** makes it impossible to tell which permissions were kept, revoked, or excepted.
- **Closing tickets without verifying configuration:** inherited permissions or alternate credentials may still allow access.
- **Storing raw password hashes or secrets in the evidence repository:** turns compliance records into a copy of sensitive data and expands the attack surface.
- **Failing to track expiring exceptions:** temporary permissions can become permanent without alerts and revocation mechanisms.
- **Skipping population completeness checks:** a clean report can still miss critical systems or identities.

## 11. Practice Exercise

A company reviews access permissions for its authentication system. The IAM list shows 24 identities, yet upon reconciling the database, secret manager, and object storage, the team discovers 3 additional service accounts, 2 assumable roles, and 1 vendor account. A support specialist has read access to the `users` table through an inherited group; a backup account lacks a current owner; a CI/CD engineer can edit pipelines and read runtime secrets. Currently, the evidence store holds only a screenshot of the IAM list and a status of "Reviewed."

Propose how to complete this access review cycle:

1. Which population items must be added, and how do you verify the list is complete?
2. Which permissions should be prioritized for evaluation? Explain the risk of each access path.
3. Who should confirm business need, and who should verify revocation?
4. What evidence must be stored so an independent reviewer can reconstruct decisions?
5. How should the evidence repository be protected so it neither contains nor leaks credentials?

**Suggested Answer:** Add the service accounts, assumable roles, and vendor account to the population; reconcile IAM sources, database grants, secret manager policies, bucket permissions, and the workload inventory. Prioritize `users` table read access, ownerless permissions, and the ability to both edit pipelines and read secrets. Data or service owners confirm need; DBAs/IAM execute changes; an independent party checks grants and access capabilities post-change. Records require a timestamped population, export source, completeness check, per-permission decisions, owners, approvers, tickets, and verification evidence. The evidence repository requires role-based access control, auditing, appropriate versioning or immutability; store only metadata and redacted configurations.

## 12. Review Cycle Completion Checklist

- [ ] Asset scope, environments, and cadence are defined.
- [ ] Population includes users, service accounts, workload identities, vendors, roles, and temporary permissions.
- [ ] Direct, inherited, privileged, and indirect permissions are reconciled.
- [ ] Owners and business justifications are confirmed.
- [ ] Every permission has a decision and rationale.
- [ ] Exceptions have approvers, compensating controls, and expiration dates.
- [ ] Remediations have assignees, due dates, and tickets.
- [ ] Post-change permissions are verified from authoritative sources.
- [ ] Evidence includes provenance, timestamps, population, approvals, and integrity checks.
- [ ] The evidence repository stores no unnecessary secrets or authentication data.
- [ ] Residual risks and overdue actions are reported to owners.

A complete access review evidence cycle proves both the decisions and the outcomes: the organization knows who can access authentication data, why those permissions exist, who approved them, and that inappropriate permissions have been remediated. When records are complete, traceable, and properly protected, access review becomes a substantive control reducing the risk of exposing password hashes, peppers, tokens, and related authentication data.
