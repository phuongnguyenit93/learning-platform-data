# Data Assets

## 1. What is a Data Asset?

A **data asset** is a set of information that has value to an organization's operations, decisions, or responsibilities and needs to be managed and protected throughout its lifecycle.

The value of data does not lie solely in keeping it confidential. A publicly available price list still needs to be accurate and available. A small permission record can determine who can access the entire system. An operation history may not directly generate revenue, but it is necessary for investigating and recovering from incidents.

Examples of data assets:

- Customer profiles and shipping information.
- Orders, processing states, and change history.
- Permission policies, assignments, and relationships between tenants.
- Cryptographic keys, credentials, and sessions.
- Audit events, logs, and diagnostic data.
- Exports, reports, search indexes, and backups.

Identifying data assets helps answer: **what information to protect, against what consequences, who is responsible, and what evidence is needed to verify protection**.

### 1.1. Distinguishing Data Assets from Data Containers

| Concept | Example | Management Question |
| --- | --- | --- |
| Data asset | Customer shipping information | Who can view it, where can it be used, and how long is it kept? |
| Store or representation | Data table, export file, cache, backup | Where does the data reside, and what copies exist? |
| Processing component | API, worker, reporting service | Who reads, transforms, and forwards the data? |
| Supporting infrastructure | Server, storage cluster, network | Which components sustain processing and storage? |
| Protection measure | Access control, encryption, auditing, recovery | Which controls fulfill the protection obligations? |

"Production database" is important information about infrastructure and storage location, but it does not replace an inventory of the data assets inside it. A single database may contain public data, personal information, permission policies, and authentication secrets with different requirements.

Conversely, a single data asset may have multiple representations: source records, API responses, exports, caches, and backups. Protecting only one representation is insufficient if the data still exits through another path.

### 1.2. Personal Data Is Not the Only Asset

Personal data requires privacy consideration, but data assets also include:

- Approval rules and access control policies.
- Connection configurations and operational parameters.
- Product catalogs or public information that must remain accurate.
- Signing keys, decryption keys, or service credentials.
- Job states and data needed for business recovery.

Organizations must protect them according to the consequences if they are disclosed, modified, lost, or become unavailable.

## 2. Common Data Asset Categories

Categories can be used to discover scope, but a list of categories should not be treated as a mandatory classification scheme.

| Category | Example | Characteristics Requiring Attention |
| --- | --- | --- |
| Business data | Orders, inventory, approval results | Accuracy, consistency, and recoverability |
| Customer or user information | Contacts, addresses, conversations | Access scope, processing purpose, and retention |
| Control data | Roles, permissions, account lock states | A small change can escalate privileges |
| Operational configuration | Endpoints, feature flags, error-handling policies | Misconfiguration can invalidate controls |
| Secrets and cryptographic material | Tokens, keys, service credentials | Usage permissions, blast radius, and replaceability |
| Audit data | Actor, action, resource, outcome | Integrity, correlatability, and read permissions |
| Diagnostic data | Error logs, traces, dumps | May unintentionally copy content or secrets |
| Derived data | Reports, segments, indexes, aggregated results | May remain sensitive or allow inference of source data |
| Copies and recovery data | Exports, temporary files, backups | Access permissions, expiration, and reuse conditions |
| Metadata | Filenames, tenant IDs, resource identifiers, timestamps | May disclose relationships, existence, or behavior |

An object may belong to multiple categories. A backup containing personal information still carries privacy requirements; audit data containing identifiers still carries confidentiality requirements.

### 2.1. Authentication Secrets Are Privilege-Granting Data

Not all disclosed data carries the same consequences. Disclosing a token or key can allow another subject to perform actions, decrypt data, or forge evidence.

When building an inventory, record the secret type, owner, management location, and usage scope. **Do not include actual secret values in the inventory or descriptions.** The inventory can point to the appropriate management system using a reference that does not disclose the secret.

Read permission for a secret must be distinguished from permission to use a secret through a service. A component may be allowed to perform signing or decryption operations without being allowed to retrieve the key value.

### 2.2. Derived Data Does Not Automatically Reduce Protection Levels

Removing names from a report does not guarantee that linkage to individuals is eliminated. A very small statistical group or a result combining multiple sources can reveal more than individual sources alone.

Encryption, compression, format conversion, or hashing also do not automatically make data public. Recoverability, matching, linkage, and recipient permissions must be evaluated.

## 3. Identifying Assets from Activities and Data Flows

A practical approach is to start from what the system does, then trace the data required for each activity.

### 3.1. Moving from Business Functions to Data

For each function, ask:

1. Which data does the business decision or outcome rely on?
2. Who provides the data and who confirms it is accurate?
3. Which components read, modify, or create the data?
4. To whom or which services is the data sent?
5. What copies, derived data, or histories are created?
6. During errors, retries, or recovery, where does the data go?
7. If the data is disclosed, altered, or lost, what are the consequences?

For example, an order export function does not involve only the orders table. It also uses the requester's permissions, filters, job messages, temporary files, output files, job states, and logs.

### 3.2. Tracking Source Records and Representations

~~~mermaid
flowchart LR
    S["Data source"] --> P["Business processing"]
    P --> D["Primary data store"]
    P --> A["API responses"]
    D --> W["Export or reporting job"]
    W --> E["Files and derived data"]
    P --> L["Logs and audit"]
    D --> B["Backup process"]
    B --> K["Backup store"]
    K --> R["Recovery process"]
    R --> D
~~~

The diagram illustrates where an asset may appear. Each system must verify its actual paths; do not assume that having an arrow means the flow is already protected.

The inventory should link a logical asset to its related representations and storage locations. If an export has different permissions, retention periods, or recipients from the source, record those attributes separately so they can be managed.

## 4. Classifying by Protected Consequences

Data asset classification means identifying the attributes and impact levels that matter for protection. Do not simply assign a single "sensitive" label and use that label in place of all requirements.

### 4.1. Three Dimensions: Confidentiality, Integrity, and Availability

| Evaluation Dimension | Question | Example Consequence |
| --- | --- | --- |
| Confidentiality | What if an unauthorized subject reads the data? | Disclosure of shipping information or access secrets |
| Integrity | What if the data is modified, missing, or misattributed? | Wrong delivery, misgranted permissions, incorrect approval |
| Availability | What if the data cannot be used when needed? | Inability to accept orders, inability to look up status |

The three dimensions do not necessarily share the same level:

| Illustrative Asset | Confidentiality | Integrity | Availability | Rationale |
| --- | --- | --- | --- | --- |
| Published product catalog | Low | High | High during service hours | Broad reading is allowed, but wrong values or lookup failure impacts business |
| Shipping address | High | High | Per order-processing step | Disclosure impacts customers; inaccuracy leads to misdelivery |
| Permission policy | High per organizational scope | Very high | High at permission decision points | Incorrect permissions can open access to many other assets |
| Data decryption key | Very high | Very high | Per usage and recovery needs | Disclosure enables decryption; loss can render data unusable |
| Regenerable temporary export | Per source content | High | Can be lower than primary store | Can be regenerated, but must not be disclosed or return wrong data |
| Audit events | Per fields contained in the event | High | Per detection and investigation needs | Missing or altered trails reduce traceability |

These levels are illustrative assessments in a hypothetical context. Organizations must define their own scales and assignment rationales; do not copy the table as a universal policy.

Availability is also not merely "can it be queried?". Data may exist yet lack keys, have an invalid format, or be inconsistent, making it unsafe to use.

### 4.2. Considering Privacy and Lifecycle

For data related to individuals, record the purpose, required fields, recipients, and retention period. A dataset kept confidential can still be used beyond its intended purpose.

Additionally, consider:

- Can the data be regenerated?
- Which source is considered authoritative?
- Is history needed for reconciliation or recovery?
- Are there multiple tenants, environments, or operators?
- How do data volume and concentration change the impact?
- How is expired or permission-revoked data handled?

A low-sensitivity record can become more concerning when combined into a behavioral history across many people. An aggregated store can also cause greater consequences than smaller datasets due to the scope affected.

### 4.3. Classification Labels Must Lead to Handling Rules

If labels such as "public", "internal", "restricted", and "confidential" are used, define:

- Who has authority to assign and change labels.
- Conditions for sharing, exporting, or introducing into test environments.
- Requirements for access permissions and protection in transit and at rest.
- Rules for logging, backup, retention, and disposal.
- How to handle datasets containing multiple levels.

Do not assume every record in a database shares the same level. Classification may be needed at the dataset, field, or resource-group level, depending on whether separation enables policy enforcement.

When safe separation is not yet possible, apply handling rules that protect the sensitive components within that scope. When data is transformed, reduce the protection level only after evaluation and an appropriate decision; do not downgrade simply because the filename or format changed.

### 4.4. Asset Classification Differs from Risk Assessment

Classification answers how important the data is and which attributes need protection. Risk assessment additionally examines threat scenarios, vulnerabilities, likelihood, and existing controls.

High-impact data does not imply a vulnerability exists. Low-confidentiality data also does not imply all risks are low: an unauthorized modification to a public price list can cause major damage.

Do not add confidentiality, integrity, and availability labels into a single number without an agreed methodology. An average score can obscure an especially critical attribute.

## 5. Assigning Responsibility for Assets

An inventory that names assets without accountable owners quickly becomes ineffective.

| Role | Typical Responsibilities |
| --- | --- |
| Data owner | Clarify value, purpose, impact level, access rules, and retention needs |
| Data quality or business steward | Maintain definitions, field meanings, quality, and usage rules |
| Technical custodian | Operate stores, configure permissions, backups, protection, and incident handling |
| User or consuming service | Use within granted scope and defined purpose |
| Risk owner | Decide on residual risk treatment within organizational authority |

Role names may vary across organizations; one person may hold multiple roles. What must be preserved is clear accountability and decision authority.

A data owner in governance is not synonymous with the individual described by the data. A server operator also does not automatically have authority to permit arbitrary uses of the data.

In multi-tenant systems, clarify what the subscribing enterprise decides versus what the platform provider is responsible for. Do not infer that the party storing the data may freely use tenant content for other purposes.

## 6. Building a Data Asset Inventory

A record can start concise and then add attributes needed for controls.

| Information Field | Content to Record |
| --- | --- |
| ID and name | Stable identifier, business-meaningful name |
| Description and scope | Record set, key fields, relevant tenants or environments |
| Purpose | Why the data is needed and where it is used |
| Source and authoritative origin | Who creates it, which source resolves conflicts |
| Owner and operator | Who decides, who implements protection |
| Impact assessment | Confidentiality, integrity, availability, and rationale |
| Personal-related data | Related subjects, linkability, and handling requirements |
| Storage locations and representations | Primary store, cache, exports, indexes, logs, backups |
| Users and recipients | People, services, tenants, or vendors |
| Lifecycle | Creation, modification, expiration, retention, disposal, and recovery |
| Dependencies | Permissions, keys, configurations, or assets needed for the data to be usable |
| Protection requirements | Obligations that can be designed and verified |
| Confirmation status | What is known, assumptions, and open questions |
| Review schedule | When the record is confirmed and what triggers updates |

It is not necessary to list every data row as a separate asset. Choose a management granularity sufficient to distinguish owners, impacts, permissions, and lifecycles.

For example, separating "contact information" from "restricted notes" is useful if the two sets have different permissions. Creating one asset per customer is usually unnecessary if the same policy can describe that group.

The inventory itself may contain sensitive information about architecture and data locations. Manage read access to it and avoid recording real secret values or copying actual data into descriptions.

## 7. Example: Data Assets in an Order Management System

Suppose a platform serves multiple enterprises. Each tenant has its own products, customers, orders, and members. The system supports order approval, data export, history viewing, and incident recovery.

### 7.1. Initial Inventory

| ID | Asset | Primary Value or Impact | Illustrative Business Owner |
| --- | --- | --- | --- |
| DATA-01 | Published product catalog | Data must be accurate and accessible within published scope | Tenant product management unit |
| DATA-02 | Orders and status history | Inaccurate or lost data can cause incorrect business execution | Tenant order operations unit |
| DATA-03 | Customer profiles and shipping information | May disclose personal data or cause misdelivery | Tenant customer management unit |
| DATA-04 | Roles, permissions, and assignments | Determines who can read, modify, or approve | Designated permission policy owner |
| DATA-05 | Service secrets and required keys | Can escalate privileges or render data unrecoverable | Unit responsible for protection mechanisms |
| DATA-06 | Audit events | Enables tracing changes and decisions | Business and security audit unit |
| DATA-07 | Order export files | Data copies that are easy to duplicate or share | Source data owner, with assigned technical responsibility |
| DATA-08 | Recovery dataset | Enables restoring orders, permissions, and required configurations | Each dataset's owner together with recovery operations |

DATA-07 and DATA-08 are managed separately because they have different access permissions, storage locations, and lifecycles from the source. They must still maintain links to the source assets and not be treated as unrelated data.

The table is only a starting point. All responsibilities or protection levels cannot be inferred solely from an owner's name; they must be confirmed against the actual organization.

### 7.2. Detailed Record for DATA-02

~~~text
ID: DATA-02
Name: Orders and status history

Scope:
- Orders belonging to each tenant.
- Customer ID, line items, total amount, status, operation history.
- Shipping fields snapshotted into the order if used by the business flow.

Purpose:
- Receive, track, approve, and fulfill orders.
- Reconcile changes within the defined scope.

Authoritative source:
- Business order store following the selected update rules.
- Exports and reports do not automatically become substitute sources.

Owners:
- Tenant order operations unit.
- Platform operator implementing assigned technical controls.

Impact:
- Confidentiality: high for unpublished content.
- Integrity: high, as improper changes affect business decisions.
- Availability: high within defined service windows.
- Levels must be confirmed by the owner along with rationale.

Representations and storage locations:
- Primary store, read replicas, caches if present.
- API responses, exports, reporting data.
- Backups and recovery data.
- Permitted fields in audit logs; do not log everything by default.

Users:
- Authorized members within the proper tenant and resource scope.
- Services or workers assigned tasks with appropriate limits.

Lifecycle:
- Creation, status updates, history retention, end of active use.
- Retention and disposal periods derived from confirmed policies.
- Recovery must reconcile consistency and permission states.

Dependencies:
- DATA-04 for permission decisions.
- DATA-05 if data or copies are encrypted.
- Business rules and configuration to interpret statuses.
~~~

The record contains no real customer data or key values. Unconfirmed items, such as retention periods, must be assigned to responsible parties for clarification.

### 7.3. Following a Copy to End Use

Suppose a worker generates an export file from DATA-02 and selected fields of DATA-03:

| Step | Data or Copy | What Must Be Managed |
| --- | --- | --- |
| API receives request | Filters, requester, tenant scope | Export permission and acceptance conditions |
| Dispatch job | Job reference and required context | Who can create, read, and replay messages |
| Worker reads data | Permitted orders and customer info | Query scope and permissions at selected checkpoint |
| Generate file | CSV or selected format | Field set, temp files, tenant, and authorized downloader |
| Store result | File content and metadata | Store permissions, expiration, and job reference |
| Download result | Content transferred to recipient | Identity and permissions at download time |
| Clean up or restore | Expired or restored copies | Disposal policy and current permission state |

If an order contains a snapshot of an address, modifying or deleting the source customer profile cannot be assumed to automatically alter every snapshot in orders, export files, and backups. Purpose and handling rules must be defined for each representation.

A file that is renamed or moved to another store still retains the nature of the data inside it. Classification must follow content and usage context.

## 8. Dependencies That Alter Value and Protection Scope

### 8.1. Permissions Are Data Assets Affecting Other Assets

DATA-04 may have fewer records than DATA-02, yet it controls reading and modifying DATA-02. Therefore, examine:

- Who can modify permissions, and are they bounded by tenant?
- Do permission changes leave an audit trail?
- How do revoked permissions propagate to usage points?
- Can old backups revive revoked permissions?
- Do services use stale permission copies when unable to reach the source?

Inventorying only business data while omitting control data leaves out an asset group with wide blast radius.

### 8.2. Encrypted Data Depends on Key Usability

Having a data copy does not mean it can be recovered. Keys, configurations, and information needed to decrypt, interpret, and verify the data are also required.

Conversely, losing control of a key can compromise the confidentiality of multiple copies. The asset record must show:

- Which keys or mechanisms relate to the dataset.
- Which principals may use, manage, or rotate them.
- How historical data and backups are affected when keys change.
- Whether the dependency holds in the incident scenarios under consideration.

Do not record key values to "complete the profile." Use identifiers or appropriately managed references.

### 8.3. Shared Catalogs May Carry Tenant Boundaries

Sharing a single table does not mean every tenant's data belongs to the same permission scope. Describe how records bind to tenants and how data flows through services, caches, exports, logs, or reports.

Similarly, one tenant has multiple distinct roles. Member administration privileges do not automatically imply permission to read every field or export all data.

### 8.4. Authoritative Sources and Derived Data

When a cache, index, or report conflicts with source data, it must be clear which source governs. If a report is used for critical decisions, evaluate its freshness, completeness, and reconciliation method.

Being able to regenerate derived data may reduce its independent recovery priority, but it does not reduce the obligation to keep it confidential or return accurate data while it exists.

## 9. Turning Classification into Security Requirements

Classification is only valuable when it leads to concrete obligations. "DATA-02 is very important" does not tell designers what to build or testers what to observe.

A useful chain is:

**Asset → protected attribute → risk scenario → requirement → implementing component → evidence.**

### 9.1. Illustrative Traceability Matrix

| Asset | Risk Scenario | Protection Requirement | Planned Verification |
| --- | --- | --- | --- |
| DATA-02, DATA-03, DATA-07 | User in tenant A reads or exports tenant B data | A-REQ-01: authenticate and verify permissions by tenant, resource, field, and operation | Test APIs, search, and export downloads using identities across scopes |
| DATA-02, DATA-04 | Unauthorized user changes status or grants permissions | A-REQ-02: verify authority and business conditions before changes | Attempt prohibited paths; inspect both data and asynchronous side effects |
| DATA-05, DATA-06 | Secrets or sensitive content enter logs | A-REQ-03: restrict log fields and readers; exclude prohibited data | Use tagged dummy values, inspect success and error paths |
| DATA-02, DATA-04, DATA-05, DATA-08 | Unable to recover data or old permissions are reopened | A-REQ-04: recover sufficient data, dependencies, and permission state before reopening business operations | Recovery drills, data reconciliation, and testing revoked permissions |
| DATA-07 and copies | Exports remain usable past expiration or outside policy | A-REQ-05: block access and clean up copies per defined scope and expiration | Test around expiration boundary and verify in-scope versions |
| DATA-03, DATA-07 | Data used or shared beyond intended purpose | A-REQ-06: use only defined field sets, recipients, and purposes | Inspect schemas, export flows, service permissions, and destinations |
| DATA-04, DATA-05 | Technical identity can escalate its own permissions or retrieve unnecessary secrets | A-REQ-07: restrict usage, administration, and protection-configuration permissions | Inspect configurations and test using identities lacking corresponding privileges |

The table is an illustrative plan, not proof that a system already complies.

One requirement may protect multiple assets. One asset may need multiple requirements because it simultaneously has confidentiality, integrity, and availability needs.

### 9.2. Example Requirement for Confidentiality

> **A-REQ-01:** Before returning order data or an export, the service must verify the subject's identity and permissions for the target tenant, resource, and field set. If permission is absent or cannot be determined, restricted data content must not be returned.

Acceptance criteria should cover:

- Valid principals within granted scope receive accurate data.
- Principals from another tenant are denied even if they know the resource ID.
- Principals in the same tenant lacking permission cannot exceed their scope.
- List, search, and export endpoints enforce equivalent obligations.
- Permission-check failures do not default to allowing access.
- Error responses do not contain copies of prohibited content.

Hiding a button in the UI or checking only at login is insufficient to demonstrate the requirement.

### 9.3. Example Requirement for Integrity

> **A-REQ-02:** Only principals with corresponding authority may transition order status or modify permissions. The service must verify conditions against the effective state at execution time under the chosen consistency design. Rejected requests must not alter data or trigger business side effects.

Cases where status or permissions change concurrently must be considered. Checking too early may be insufficient if data changes before the write commits.

Evidence must include post-operation data and spawned jobs. An HTTP error code does not prove an operation was blocked if a queue already received a command to execute the business action.

### 9.4. Example Measurable Recovery Requirement

Suppose business owners select illustrative targets for the loss of the primary order store:

> **A-REQ-04:** Given the data scale and recovery resources described in the plan, the system must restore defined service levels within at most 60 minutes from the time of disruption. The interval from the recoverable data point to the disruption time must not exceed 15 minutes. Before reopening sensitive operations, consistency, key usability, and current permission states must be verified.

In the example:

- **RTO — Recovery Time Objective:** recovery time target of 60 minutes.
- **RPO — Recovery Point Objective:** time-based data loss target of 15 minutes.

These numbers are pedagogical assumptions, not automatically derived from a "high availability" label. They must be chosen based on business needs, dependencies, and feasibility.

Taking backups every 15 minutes does not prove a 15-minute RPO. It is necessary to recover a valid backup, determine the actual data point, and reconcile transactions or changes around the incident time.

If a backup contains stale permissions, the procedure must reconcile revocations made after the backup point or re-establish permissions according to an approved plan. Until a trustworthy state is established, sensitive functions must remain blocked.

## 10. Verifying the Inventory and Protection Scope

Inspecting an inventory means verifying that the model reflects real data and responsibilities, not merely checking that all fields are filled.

### 10.1. Reconciling Against an End-to-End Scenario

Pick an operation, such as approving and exporting an order, and trace:

1. Input data and creation source.
2. Permission data used for decisions.
3. Stores read or updated.
4. Messages and background jobs.
5. Files, caches, indexes, or reports created.
6. Logs, audit events, and error data.
7. Backups and dependencies for recovery.
8. Expiration and disposal processes.

At each point, verify whether a corresponding asset or representation, owner, impact level, and related requirement exist.

In a project, evidence can come from data contracts, configurations, processing paths, test observations, and operator confirmations. Clearly state whether describing the intended design or the deployed system.

### 10.2. Checking Both Success and Failure Paths

Failure paths can retain data that success paths do not:

- Failed requests logged in full.
- Messages lingering in dead-letter queues.
- Temporary files left behind after worker crashes.
- Successful exports orphaned from their job links.
- Test restores leaving data copies in less-protected environments.

These copies must be included in the inventory or linked to the source asset. Do not label them "temporary" and ignore read permissions and retention limits.

### 10.3. Evaluating Coverage with Clear Boundaries

You can track:

- Datasets with assigned owners out of total datasets in known scope.
- Assets evaluated across all impact dimensions.
- Representations and storage locations reconciled against data flows.
- Requirements backed by verification evidence matching the target version.
- Open questions and data with unclear lifecycles.

Ratios help manage work; they do not prove the inventory discovered all data or that the system has no remaining risk. Record the denominator, scope, assumptions, and unverified portions.

Do not use many completed low-importance items to obscure a high-blast-radius asset that still lacks an owner or protection approach.

## 11. Common Mistakes When Identifying Data Assets

| Practice | Problem | Remedy |
| --- | --- | --- |
| Listing only database names | Fails to see distinct data and requirements inside | Separate assets by meaning, permissions, impact, and lifecycle |
| Caring only about personal data | Misses permissions, keys, configs, and critical public data | Assess consequences for all data categories |
| Assigning a single "sensitive" level to all attributes | Fails to distinguish confidentiality, integrity, and availability | Record each dimension with rationale |
| Treating backups or logs as purely infrastructure issues | Ignores content, readers, and recovery conditions | Link to source assets and dedicated policies |
| Assuming encrypted or hashed data can immediately be downgraded | Ignores decryption permissions, guessability, and linkage | Re-evaluate by context and authoritative decision |
| Recording real secrets in the inventory | Creates another place where access can leak | Record only type, reference, and usage scope |
| Delegating all decisions to technical administrators | Lacks business value context or usage authority | Separate decision authority from execution |
| Classifying once and leaving it unchanged | Misses changes in fields, recipients, and copies | Review as actual changes occur |
| Treating a complete inventory as complete protection | Lacks obligations, design, and evidence | Connect assets to risks, requirements, and verification |

## 12. Maintaining Records Through the Development Lifecycle

Assets must be reviewed when adding fields, APIs, exports, reporting systems, vendors, service identities, or data environments. Changes in usage can alter impact even if the schema does not change.

For example, a dataset initially used only for order processing gets combined into customer behavioral history. Purpose, linkability, recipients, and retention must then be re-evaluated; do not automatically inherit all old conclusions.

A record sufficient to proceed with security specification should contain:

- Clear asset name and data scope.
- Owner, operator, and risk decision-maker.
- Confidentiality, integrity, and availability assessments with rationale.
- Purpose and personal-data-related requirements if applicable.
- Authoritative source, representations, storage locations, and recipients.
- Lifecycle and dependencies for use or recovery.
- Links to risks, requirements, and evidence to collect.
- Assumptions, open questions, and update triggers.

When the record answers these items, the development team has a basis for selecting controls and tests according to the actual consequences of the data, rather than protecting everything with an unverifiable generic label.
