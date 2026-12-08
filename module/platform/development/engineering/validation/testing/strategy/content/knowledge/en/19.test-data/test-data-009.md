# Defining Access Permissions, Management Responsibilities, and Sharing Boundaries

Test data frequently passes through many roles and tools: business analysts, developers, test engineers, operations teams, service providers, and CI systems. Without clearly defining who may view, create, edit, copy, or share data, teams can accidentally expose sensitive information, misuse data, or lose traceability.

Test data management therefore requires three tightly linked decisions: **who gets access**, **who holds management responsibility**, and **where data is allowed to go under what conditions**. Access permissions must match job duties; responsibilities must have clear owners; sharing boundaries must be defined by sensitivity level, intended purpose, environment, and organizational requirements.

## 1. Why Manage Permissions and Sharing Boundaries?

Test data can contain or allow inference of information about customers, employees, transactions, accounts, health, location, finances, system configurations, or internal operations. Even when data is copied to a test environment, it can retain the same sensitivity as the original data.

Risk does not come only from an unauthorized person reading data. A legitimate account with overly broad permissions, an export sent over an unapproved channel, or a dataset left lying around long after a project ends can all cause incidents.

Good permission and sharing management helps:

- Ensure only people needing data for their duties can access it.
- Reduce exposure risks via copies, logs, screenshots, artifacts, or external tools.
- Clarify who is responsible for approving, provisioning, reviewing, and revoking access.
- Maintain integrity and traceability of test data.
- Meet security, privacy, contractual, and retention policy requirements.
- Shorten investigation time when anomalous access or accidental sharing occurs.

These principles apply to synthetic data, mock data, and production-derived data alike. Synthetic data may be less sensitive, yet still requires controls if it contains secrets, internal information, or structures revealing system design.

## 2. Classifying Data Before Granting Access

Reasonable access permissions cannot be defined without knowing what level of protection data requires. Teams should classify data per organizational policy, considering content, identifiability, exposure impact, contractual obligations, and intended use.

An illustrative classification:

| Data category | Example | Controls typically worth considering |
| --- | --- | --- |
| Public | Content cleared for public release, public demo data | Can be shared broadly under license and usage terms |
| Internal | Test product codes, non-sensitive configs, internal synthetic data | Share only within the organization or authorized groups |
| Confidential | Business data, internal reports, unpublished operational info | Restrict by role and purpose; control exports and storage |
| Highly sensitive | Personal info, financial data, credentials, health data, or critical trade secrets | Least-privilege access, explicit approval, enhanced protection, strict monitoring |

This is an example classification and does not replace the organization's formal taxonomy. If the organization uses labels like Restricted, Confidential, or Internal, apply those exact definitions and processes.

### Classifying by Identifiability

For data involving individuals, evaluate whether a person can be identified directly or indirectly:

- **Directly identifying data:** name, phone number, email, ID number, or specific street address.
- **Indirectly identifying data:** combinations of date of birth, location, occupation, transaction timestamp, or rare attributes.
- **Pseudonymized data:** identifying fields replaced with codes or surrogate values, yet still linkable if keys or mapping tables exist.
- **Anonymized data:** processed so individuals cannot be identified by reasonable means in the usage context; requires re-identification risk assessment rather than merely deleting names.

Pseudonymization does not equal anonymization. If a mapping table remains or data can be linked with other datasets, it must still be protected at the appropriate level. Removing names while retaining full birthdates, addresses, and detailed transaction histories can still enable identification.

### Classifying All Copies and Outputs

Classification does not apply only to source databases. Also review:

- CSV files, JSON files, database dumps, and backups.
- Screenshots, test videos, and bug reports.
- Logs, traces, requests/responses, and telemetry data.
- CI-generated artifacts, coverage reports, and attachments.
- Copies on personal machines, shared folders, chats, or collaboration tools.
- Data in sandbox, staging, demo, and training environments.

If an artifact contains sensitive data, it must be controlled according to that sensitivity level even if automatically generated or used temporarily.

## 3. Defining Purpose and Minimum Required Data Level

Before requesting access or sharing data, specify the exact purpose. For example: testing fee calculation rules, reproducing a bug, verifying a migration, testing authorization, or evaluating performance.

Use only the fields and record volumes needed for that purpose. This is the principle of data minimization. If a test only needs to verify amount formatting and transaction status, use synthetic data rather than copying customer names, addresses, and contact details.

Questions to answer before granting access:

1. What is the specific test objective?
2. Which datasets or fields are strictly required?
3. Can synthetic, mock, pseudonymized, or masked data be used instead?
4. What record count and timeframe are necessary?
5. Who needs access and for how long?
6. Where will data be stored, through which tools, and is export permitted?
7. When must data be deleted or permissions revoked?

Do not request access to all of production merely because extracting a small subset is convenient. The more specific the purpose, the easier it is to bound permissions and data scope.

## 4. Defining Management Roles and Responsibilities

Data governance must distinguish who decides the purpose, who manages business stewardship, who operates technical infrastructure, and who consumes data. Role titles may vary across organizations, but responsibilities must not be left unassigned.

| Role | Key responsibilities | Example decisions or tasks |
| --- | --- | --- |
| Data owner | Accountable for purpose, classification level, usage rights, and sharing decisions | Approves using customer data for a specific testing activity |
| Data steward | Maintains definitions, quality, labels, usage rules, and data lifecycle | Confirms which fields need masking and which datasets remain valid |
| Data custodian | Protects infrastructure, storage, backups, technical permissions, and audit logs | Provisions database permissions per approval, configures encryption and backups |
| Data requester | States purpose, scope, users, duration, and required safeguards | Submits a test data provisioning request for a project |
| Approver | Confirms access and sharing per delegated authority | Approves sensitive data access or sharing with a vendor |
| Data consumer | Uses data solely for approved purpose, protects copies, reports incidents | Queries only needed fields, never sends files outside authorized channels |
| Security / Privacy / Compliance | Advises on or audits security, privacy, contractual, and regulatory requirements | Assesses third-party data-sharing risks |

One person may wear multiple hats in smaller teams, yet decision authority versus execution duties must stay clear. Database administrators are not automatically authorized to approve data usage purposes. A tester permitted to read a dataset is not automatically permitted to share it with others.

### Data Owner and System Owner

The system owner is responsible for the application or platform; the data owner is responsible for using data according to defined purposes and rules. Both roles may sit in the same group, yet should not be assumed identical.

For example, the payments team owns the transaction service, while customer data may be governed by a separate data or business unit. Introducing a dataset into a test environment must satisfy both technical system requirements and data usage authority.

## 5. Applying the Least-Privilege Principle

Least privilege requires that every user, service account, or tool holds only the permissions needed to complete assigned tasks, within an appropriate scope and timeframe.

Permissions should be bounded across multiple dimensions:

- **Object:** specific database, schema, table, bucket, file, topic, or dataset.
- **Action:** read, create, edit, delete, export, share, or administer.
- **Record/field scope:** only required rows or columns.
- **Environment:** development, test, staging, or production.
- **Duration:** standing role-based access or temporary access with expiration.
- **Context:** managed device, network, access location, or authentication conditions per policy.

Never grant admin rights if a user only needs to read test data. Likewise, database read access should not automatically include permission to export entire datasets or create copies on personal devices.

### Role-Based Access Control (RBAC)

RBAC assigns permissions to roles, then assigns users to appropriate roles. Examples:

| Role | Illustrative permissions |
| --- | --- |
| Test data viewer | Read approved synthetic datasets in test environments |
| Test data contributor | Create and update test data in assigned namespaces |
| Test data steward | Manage dataset metadata, labels, quality, and lifecycle |
| Test environment operator | Manage storage configs and provision technical permissions per approval |
| Data approver | Approve purpose, scope, or sharing requests per authority |

RBAC is straightforward to manage when responsibilities are relatively stable. However, overly broad roles can grant excessive permissions for a specific project.

### Attribute-Based Access Control (ABAC)

ABAC determines permissions based on attributes of the user, data, action, and context. For example, a test engineer may read a pseudonymized dataset when:

- Belonging to an approved project group.
- Accessing from a managed device.
- Using a registered test environment.
- Access purpose falls within an active validity window.
- Dataset label matches the role.

RBAC and ABAC can be combined. Regardless of model, rules must be enforced where data is accessed; hiding UI buttons does not replace enforcement at APIs, databases, or storage repositories.

## 6. Managing Identities and Service Accounts

Test data access is not performed by humans alone. CI runners, test automation, migration jobs, data generation scripts, and service accounts also read and write data.

Apply these principles:

- Use dedicated identities per application or pipeline when appropriate, avoiding shared personal accounts.
- Never embed passwords, tokens, or access keys directly into source code, test files, or artifacts.
- Store secrets in a secret manager or organization-approved management mechanism.
- Scope permissions strictly to environment and task; test-runner accounts must not hold production rights without separate justification and approval.
- Rotate, revoke, or disable credentials on expiration, role changes, or suspected exposure.
- Record technical owners and purposes for every service account.

Shared accounts erode traceability because logs cannot tell which person or pipeline performed an action. If legacy components make a shared technical account unavoidable, add compensating controls linking each activity to job, initiator, and timestamp.

### Temporary and Emergency Access

Just-in-time temporary access is granted only for specific needs and automatically expires or undergoes review afterward. Emergency access requires a dedicated workflow: justification, approver, duration, scope, monitoring, and post-use review.

Never leave emergency privileges standing permanently. Once an incident or investigation concludes, revoke elevated access and verify any data copies created during the session are properly handled.

## 7. Defining Sharing Boundaries by Recipient and Channel

Data sharing means making data accessible to another person or system—whether by sending files, granting folder access, exposing APIs, creating copies, or displaying data in tools. Every form requires review.

### Internal Sharing

Sharing within the same organization still requires purpose and classification checks. One development team is not automatically permitted to view every business team's data. Verify:

- Does the receiving team have a task requiring the data?
- Can a smaller subset or only required fields be shared?
- Does the recipient have suitable storage and access controls?
- Is there a sharing expiration date and someone responsible for revoking access?

### Sharing with Vendors or Third Parties

Before sharing outside the organization, verify authority and contractual terms. Assessment may cover:

- Processing purpose and permitted data categories.
- Roles and responsibilities of recipient, processor, and controller under applicable agreements.
- Storage locations, processing regions, and data transfer flows.
- Safeguards, encryption, personnel controls, and access logs.
- Retention period, deletion methods, and deletion confirmation upon completion.
- Rights to onward use, copy, or subcontract.
- Incident notification and coordination mechanisms.

Never send real data to a vendor merely because they are helping with testing. Prefer synthetic or appropriately processed data. If sensitive data remains necessary, obtain formal justification, approvals, and safeguards matching policies and legal/contractual obligations.

### Sharing via Tools and Channels

Before placing data into chat, email, ticketing systems, code repositories, cloud storage, analytics tools, or AI platforms, confirm what data classifications that tool is approved to handle.

Never assume that:

- Internal chat channels can safely accept any data type.
- Bug tickets can carry database dumps or tokens attached.
- Private code repositories are suitable places to commit customer data files.
- File-sharing links labeled "private" automatically satisfy policy.
- Screenshots contain no sensitive data merely because names were blurred.

When sharing to reproduce bugs, construct minimal records, mask identifying details, strip secrets, and use approved channels. Grant access only to required recipients and set link or access expirations whenever supported.

## 8. Sharing Boundaries Across Environments

Development, test, staging, and production environments have distinct purposes, permissions, and protection levels. Do not copy data across environments without evaluating purpose and safeguards.

| Environment | Common purpose | Data rules to watch |
| --- | --- | --- |
| Development | Development and debugging | Prefer synthetic/mock data; avoid sensitive production data on personal machines |
| Test / QA | Functional, integration, and regression testing | Use approved datasets, resettable and project-scoped permissions |
| Staging | Pre-release verification under near-release conditions | Protect commensurate with data and config risk; do not treat staging as public |
| Production | Serving real users | Strict permissions, justified access, monitoring, dedicated processes; never use arbitrarily for testing |

Staging being close to production in configuration does not mean copying all production data is required. Use synthetic data with matching distributions and sizes. If a processed copy is required, define the method, approver, storage zone, retention period, and processing verification steps.

### Preventing Test Data from Entering Production

Synthetic data or test accounts must never accidentally enter real systems. Use:

- Separate accounts, keys, endpoints, and networks across environments.
- Clear labels or namespaces for test data.
- Configuration checks prior to running migrations or data-writing jobs.
- Blocking test transactions from reaching real external providers.
- Test data cleanup rules and pre-import validation checks.

In particular, test accounts must not have rights to execute real transactions or send notifications to real users unless separately controlled.

## 9. Choosing Safe Data Generation Methods

Sharing boundaries can be eased by choosing the right data method:

- **Synthetic data:** newly generated per needed rules and distributions. Can simulate boundary values, rare cases, and high load without copying personal records.
- **Data masking:** altering or hiding sensitive fields. Check linked fields and attribute combinations to prevent re-identification.
- **Pseudonymization:** replacing direct identifiers with codes or tokens. If a mapping table exists, protect that table separately.
- **Tokenization:** replacing sensitive values with meaningless tokens; systems holding token vaults or mapping mechanisms need strict controls.
- **Controlled sampling:** selecting a subset with a clear purpose and stripping unnecessary fields; sampling alone does not make data safe.

No method is automatically suitable for every situation. Mock data may miss real distributions; masked data may still allow re-identification; tokens may be compromised if mappings are unprotected. Assess methods by risk and validate data quality post-processing.

### Checking Data After Processing

Before sharing a processed dataset, verify:

- Direct identifiers have been removed or replaced per requirements.
- Potentially indirectly identifying field combinations have been evaluated.
- Secrets such as tokens, passwords, API keys, and credentials have been removed.
- Referential integrity and consistency needed for testing are preserved.
- Distributions, boundaries, null values, and states remain representative of the objective.
- No sensitive data remains in metadata, comments, logs, or filenames.
- Dataset version, processing method, and approver are traceable.

Do not rely merely on filenames like "masked" or "anonymized" to conclude data is safe. Run verification checks and record outcomes.

## 10. Access Request and Approval Workflow

A clear workflow ensures proper provisioning and avoids ad-hoc requests via untraceable chat messages.

1. **Submit request:** requester states purpose, project, dataset, needed fields, actions, accessors, environment, and duration.
2. **Confirm classification:** data steward or delegate confirms label, sensitivity level, and applicable restrictions.
3. **Evaluate alternatives:** check if synthetic, mock, masked, or smaller datasets suffice.
4. **Obtain approval:** data owner and relevant stakeholders approve per risk level and policy.
5. **Provision access:** custodian or admin applies exact approved permissions, scope, and expiry.
6. **Communicate usage terms:** recipients learn storage rules, sharing channels, expiration, prohibited actions, and incident reporting.
7. **Monitor and review:** check ongoing need, unusual activity, and purpose changes.
8. **Revoke and close:** remove permissions, delete or archive per policy, confirm all copies were handled.

Never provision access first and ask for approval later, except under formally defined emergency procedures. If purpose, recipients, data scope, or duration changes, re-evaluate rather than assuming old approval carries over.

### Access Request Template

```text
REQUEST-ID: TDATA-REQ-024
PROJECT: Checkout regression testing
PURPOSE: Verify payment status mapping and reconciliation
DATASET: Synthetic payment transactions, version 3
CLASSIFICATION: Internal
FIELDS: transaction_id, amount, currency, status, created_at
ACTIONS: Read; create test records in assigned namespace
ENVIRONMENT: Test
REQUESTERS / USERS: Checkout QA group
STORAGE: Approved test database; no local export
VALIDITY: 2027-08-01 through 2027-08-15
ALTERNATIVE REVIEW: Synthetic data is sufficient
APPROVER: Data owner
IMPLEMENTER: Test environment custodian
REVIEW DATE: 2027-08-12
```

This template illustrates how to specify a request. Actual fields and roles should align with organizational workflows.

## 11. Protecting Data at Rest and in Transit

Access control is one layer; data must also be protected at rest and in transit.

### At Rest

- Store data in organization-approved repositories, databases, or buckets.
- Apply encryption at rest per classification and policy.
- Separate read, write, delete, and admin permissions where appropriate.
- Never store copies of sensitive data on personal machines or unmanaged devices.
- Govern backups, snapshots, and temporary copies under the same classification rules.
- Separate secrets and encryption keys from protected data.

### In Transit

- Use approved, properly secured protocols and transmission channels.
- Verify recipients and their permissions before sending.
- Never place sensitive data in URLs, query strings, logs, or filenames.
- Restrict downloads; if unavoidable, protect files and set deletion deadlines.
- Avoid sending passwords or decryption keys over the same channel as data files.
- Log sharing activities per workflow, especially for confidential data or third parties.

### Test Artifacts and Logs

Pipelines can produce logs, screenshots, videos, reports, and crash dumps on failure. Configure them to:

- Mask or strip tokens, cookies, auth headers, and sensitive fields.
- Restrict artifact access to the project group.
- Set retention periods matching investigation needs and policy.
- Avoid attaching full requests/responses when only a subset is needed to reproduce.
- Inspect artifacts before sharing with vendors or attaching to tickets.

For example, when reporting a payment defect, teams usually only need a mock transaction ID, amount, currency, status, and timestamp. There is no need to attach card numbers, access tokens, or real contact info.

## 12. Access Logging and Permission Reviews

Logs show who or which system accessed data, what action they took, and when. For sensitive data, record appropriately:

- User or service account identity.
- Dataset, store, table, or resource accessed.
- Action taken, such as read, edit, delete, export, or permission change.
- Timestamp, access source, and environment.
- Request ID or purpose when policy requires.
- Success/failure outcome and anomalous indicators.

Logs must be protected so unauthorized users cannot alter or delete audit trails. Never log sensitive data content merely to track access; log metadata sufficient for investigation.

### Periodic Reviews

Granted permissions can become unnecessary when projects wrap up, staff transfer teams, or purposes change. Review:

- Do members still belong to the project or role?
- Are permissions broader than current duties require?
- Have temporary permissions expired?
- Are any service accounts unused?
- Is there unusual export or access activity?
- Have any datasets reached the end of their useful purpose?

Review frequency should match sensitivity and risk. Permissions on highly sensitive data require more frequent review than read access to internal general synthetic data.

## 13. Managing Lifecycle, Retention, and Data Deletion

Test data should not be retained indefinitely just in case it proves useful later. Define a lifecycle:

1. **Create or ingest:** record origin, purpose, classification, version, and owner.
2. **Use:** enforce permissions, environments, sharing limits, and deadlines.
3. **Review:** confirm data remains needed, accurate, and aligned with purpose.
4. **Archive:** if evidence retention is required, apply appropriate permissions and retention limits.
5. **Delete or destroy:** delete active data and handle copies, backups, or caches per policy.
6. **Confirm closure:** record executor, timestamp, scope, and any exceptions.

Retention periods depend on test objectives, audit requirements, contracts, regulations, and internal policies. Do not set one uniform retention window for every dataset.

### Deleting Data and Copies

When purpose ends, check everywhere data may reside:

- Test databases and schemas.
- Export files, shared folders, and workstations.
- CI artifacts, bug reports, screenshots, and videos.
- Caches, queues, dead-letter queues, and object storage.
- Snapshots, backups, and recovery copies.
- Copies held by vendors or other teams.

Backups may have retention cycles and deletion mechanisms differing from active data. If backups cannot be purged immediately, ensure backups are protected, never reused outside disaster recovery, and expire on a defined schedule. Document exceptions and controls clearly.

## 14. Revoking Access and Handling Sharing Incidents

Permissions must be revoked when:

- Users leave the project, change roles, or no longer require access.
- Approval period expires.
- Intended purpose concludes or changes.
- Account, device, or credential compromise is suspected.
- Data is discovered shared with the wrong person or channel.

When accidental sharing or unauthorized access is suspected:

1. Report immediately per organizational incident procedures.
2. Restrict further access or sharing; revoke links, tokens, or permissions where authorized.
3. Preserve necessary evidence such as timestamp, recipients, data types, and sharing channel; never delete investigation logs on your own.
4. Determine which data was affected, who may have accessed it, and where copies may exist.
5. Coordinate with Security, Privacy, Legal, or accountable teams to assess notification and remediation obligations.
6. Verify corrective actions, delete copies per guidance, and document lessons learned.

Do not send additional data to explain an incident. Notifying recipients, regulators, or external stakeholders must follow organizational procedures and authority.

## 15. Example: Sharing Test Data for a Payment Integration Team

Suppose QA needs to reproduce a payment status mapping bug between Checkout Service and a provider. The initial bug report contains several real-environment requests/responses carrying transaction IDs, timestamps, amounts, and customer identifiers.

The team must not forward raw log files to every team member or the provider. Proceed in order:

1. Define objective: reproduce status mapping and timeout handling.
2. List required fields: fake transaction ID, amount, currency, status, response code, and timestamp.
3. Strip names, emails, phone numbers, addresses, tokens, cookies, card details, and auth headers.
4. Create a synthetic dataset retaining critical states like `PENDING`, `APPROVED`, `DECLINED`, and `UNKNOWN`.
5. Data steward inspects processed data and confirms zero identifiers or secrets remain.
6. Data owner approves purpose, recipients, and duration if external sharing is needed.
7. Custodian stores data in an approved test store and grants read access to QA and write access to a dedicated pipeline.
8. Test results are saved as sanitized artifacts with restricted access and a retention period.
9. Once investigation ends, revoke sharing permissions and delete copies per policy; retain a sanitized report if needed.

In this example, the team still has enough information to verify status rules and timeouts. If verifying a behavior that only reproduces with real data becomes strictly necessary, conduct a separate review of justification, scope, permissions, and safeguards rather than expanding sharing merely because one synthetic set failed to trigger the bug.

## 16. Access and Sharing Permission Matrix Template

A matrix helps review permissions prior to provisioning or sharing data:

| Role / group | Synthetic test data | Sensitive pseudonymized data | Production data | External export / sharing |
| --- | --- | --- | --- | --- |
| Project test engineers | Read/write in assigned namespace | Read with approval and expiry | Not by default; requires separate process | Not by default; requires separate approval |
| Project developers | Read/write per task | Only required fields/scope when approved | Not by default | Not by default |
| Data steward | Manages metadata and quality | Manages per duties and policy | Per data authority | Evaluates and coordinates approval |
| Custodian | Provisions permissions and operates store | Technical provisioning per approval | Per production workflow | Does not independently decide sharing purpose |
| Vendor | Only when contract and approval permit | Only with justification, approval, and safeguards | Not by default | Per contract and specific approval |

This is an illustrative matrix. Actual permissions must derive from data classification, roles, and organizational policies. Do not use sample tables to grant permissions directly without data owner approval.

## 17. Common Governance Mistakes

- **Granting permissions for convenience:** adding users to admin groups to avoid handling granular requests.
- **No clear owner:** nobody accountable for confirming purpose, duration, or data deletion.
- **Sharing accounts:** inability to attribute actions to individuals or pipelines.
- **Treating masked data as public data:** ignoring indirect identification risks or mapping tables.
- **Sharing via unapproved channels:** sending files over chat, personal email, or code repos without review.
- **Uncontrolled artifacts:** screenshots, logs, and reports retaining tokens or personal info.
- **Mixing data across environments:** copying production into development or using test accounts on production.
- **No expiration dates:** permissions and copies outlive their purpose.
- **Deleting only primary copies:** forgetting export files, backups, caches, artifacts, or vendor copies.
- **Not reviewing permissions after staffing changes:** people without current duties retain access.
- **No incident workflow:** when mis-shared, teams do not know whom to notify or how to revoke.

## 18. Checklist Before Provisioning or Sharing Data

- [ ] Usage purpose is specifically described and aligned with duties.
- [ ] Dataset and required fields have been minimized.
- [ ] Data classification and direct/indirect identifiability have been determined.
- [ ] Synthetic, mock, masked, or pseudonymized alternatives were evaluated.
- [ ] Properly authorized data owner and approvers have been identified.
- [ ] Recipients, service accounts, and tools have permissions matching duties.
- [ ] Permissions are bounded by action, resource, environment, and duration.
- [ ] Transmission channels, storage repositories, and processing locations are approved for that data type.
- [ ] Exporting, copying, and onward sharing are explicitly authorized or disallowed.
- [ ] Logs, screenshots, artifacts, and reports are checked to strip secrets/unnecessary data.
- [ ] Retention period, review schedule, revocation method, and copy deletion steps are defined.
- [ ] Appropriate access logging and incident reporting workflows are in place.

## 19. Key Takeaways

- Define access permissions, management responsibilities, and sharing boundaries before introducing data into testing activities.
- Classify data by sensitivity and identifiability; apply rules to copies, logs, and artifacts as well.
- Use only the data and fields required for the specific test objective.
- Distinguish data owners, data stewards, technical custodians, approvers, and consumers.
- Apply least privilege by person, action, resource, environment, and time window.
- Manage human identities and service accounts separately; never embed secrets into code or artifacts.
- Internal sharing, vendor sharing, and tool usage all require justification, proper recipients, and approved channels.
- Pseudonymization is not anonymization; re-identification risk must be assessed.
- Control data at rest, in transit, during export, in logs, in backups, and during deletion.
- Review, revoke permissions, and handle copies when purpose ends or incidents occur.

## Self-Check Questions

1. Why must test data still be classified and protected even after being copied out of production?
2. Distinguish data owner, data steward, and data custodian. Who should approve usage purpose?
3. How does the least-privilege principle apply to test engineers versus CI service accounts?
4. Why is removing names and emails insufficient to conclude a dataset is anonymized?
5. Before sharing data with a vendor, which conditions must the team verify?
6. Propose access permissions for a QA team needing to read pseudonymized transaction data for two weeks. State scope, actions, and revocation method.
7. Which copies need review when a testing project concludes?
8. If a log file containing tokens and customer details is accidentally sent over an unapproved channel, what initial steps must the team take?
9. Draft an access permission matrix for synthetic data, pseudonymized data, and production data in a project you know.
