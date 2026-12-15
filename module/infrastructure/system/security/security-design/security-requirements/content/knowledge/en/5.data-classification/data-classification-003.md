# Confidential Data

## 1. Lesson objectives

In the **Data Classification** chapter, confidential data is the category of data whose disclosure to unauthorized subjects could cause significant harm to individuals, the organization, or stakeholders. A classification label is useful only when translated into concrete rules on who may view it, for what purpose it may be used, where it may be shared, and what evidence must be retained.

This lesson helps learners:

- Identify confidential data from content, context, and disclosure consequences.
- Distinguish confidentiality levels from data categories, ownership, and integrity or availability requirements.
- Define protection scope across source data, derived data, and copies.
- Translate threat models into requirements for authentication, authorization, encryption, logging, and recovery.
- Write test criteria demonstrating enforcement across the development lifecycle.

Labels, deadlines, and quantitative thresholds in this lesson are **illustrative conventions**, not a universal classification scheme or general obligation. In implementation, use organization-approved policies and the actual constraints of the data.

## 2. Understanding confidential data properly

**Confidential data** is data that may only be accessed by authorized subjects, within a defined scope and purpose, because disclosure outside that scope could cause harm that must be prevented.

Examples may include:

| Data | Context requiring confidentiality | Potential consequences of exposure |
| --- | --- | --- |
| Detailed payroll | Only roles assigned payroll-processing duties may view full records | Privacy violation, impact on labor relations, enabling targeted fraud |
| Purchase prices and private discounts | Commercial terms not authorized for public release | Weakened negotiating position or breach of partner commitments |
| Product launch plans | Not yet at release time and not authorized by owner | Loss of competitive advantage, disruption to business plans |
| Customer records with transaction details | Users have permission only for a subset of records | Disclosure of behavior, business relationships, or personal information |
| Unpublished incident reports | Contains system details and restricted investigation info | Aids vulnerability exploitation or exposes stakeholder information |
| Access keys and tokens | Can be used to perform actions with granted privileges | Unauthorized access, data tampering, or service compromise |

These examples do not mean all data with the same name always receives the same classification level. A validly published price list differs from a private negotiation price sheet. A redacted report may differ from the original.

In this lesson, "confidential" is used in the sense of controlling disclosure in system design. Do not use this term to conclude on its own that data falls under a specific legal classification regime.

### 2.1. Data category and classification level are two different axes

"Personal data," "financial data," and "operational data" describe category or content. "Public," "internal," and "confidential" describe how data must be protected under a specific policy.

Therefore:

- Do not assume all internal data has the same confidentiality level.
- Do not assume only personal data needs to be kept confidential.
- Do not assume encrypted or de-identified data is safe to publish.
- Do not assume an account holder has the right to view all data stored by the same organization.

A single value may have low sensitivity, but when combined with identity, timing, and other information it becomes confidential data. For instance, an amount alone reveals little; attached to an employee ID and pay period, protection needs change.

### 2.2. "Confidential data" is not just passwords and keys

Passwords, private keys, tokens, and account recovery information are **authentication or cryptographic secrets**. They require specialized management mechanisms because anyone obtaining them can gain additional privileges.

Confidential data has a broader scope: a strategy document not used for login still requires disclosure restrictions. Conversely, a signing key should not be protected identically to an ordinary document merely because both carry a "confidential" label.

Classification labels must be combined with data categories. For example:

- Confidential documents need sharing, reading, downloading, and permission-revocation rules.
- Tokens additionally need issuance, lifetime, permission scope, rotation, and invalidation rules.
- Passwords used to verify users require appropriate password-storage mechanisms rather than defaulting to reversible encryption.

### 2.3. Confidentiality does not replace integrity and availability

Three questions must be evaluated independently:

- **Confidentiality:** who is allowed to know the data, under what conditions, and for what purpose?
- **Integrity:** who is allowed to create or modify it, and how are unauthorized changes detected?
- **Availability:** who needs access, when, and how long an outage is tolerable?

Payroll must be kept secret while also remaining accurate and accessible when running business processes. Strong encryption combined with losing the key can render data unusable. Restricting readers while neglecting who can modify classification labels can also create an unauthorized disclosure path.

## 3. Basis for identification and classification

### 3.1. Start from the consequences of disclosure

For each dataset, answer:

1. Who, what, or which activity does the data describe?
2. Who currently holds authority over its use and publication?
3. If an unauthorized party receives the data, what can they do?
4. How do consequences change if one record, the entire dataset, or multiple periods are exposed?
5. Can the data be linked with other sources to infer anything?
6. Does sensitivity change over time or upon specific events?
7. Are there sharing, retention, or usage constraints that must be reflected in requirements?

Answers should be specific: "someone outside payroll processing can read the salaries of all employees" is more useful than "exposure causes reputational damage."

### 3.2. An illustrative classification scale

| Label | Meaning in hypothetical policy | Example |
| --- | --- | --- |
| Public | Authorized by competent party for publication | Released product documentation |
| Internal | Supports internal operations; not permitted externally by default | Routine work guides |
| Confidential | Accessible only to personnel with appropriate duties within a defined scope | Payroll records, private commercial terms |
| Strictly Restricted | Disclosure has particularly severe consequences or grants direct access | Critical private keys, highly sensitive investigation data |

These are not mandatory tier names. An organization may use different labels or fewer tiers. What matters is that each tier has a definition, decision authority, and corresponding handling rules.

Do not place all data into the highest tier just to avoid assessment. Over-classification impedes work, increases exceptions, and makes it harder for users to recognize data that truly needs strict protection.

### 3.3. Classifying at the right unit and in the right context

Classification can occur at several levels:

- **Data field:** salary amount, payment details, tokens.
- **Record:** payroll record of one employee for one period.
- **Dataset:** company-wide payroll table.
- **Document or export package:** file aggregating information from multiple sources.
- **Query result:** result set generated at time of use.

When a document contains multiple tiers without reliable separation mechanisms, the highest protection level among the confidential contents in that document may be applied. This rule must be stated clearly in policy.

An aggregated dataset may require higher protection than its individual components if aggregation creates new inference capabilities. Masking a few fields does not prove the entire dataset has reduced sensitivity.

When information is insufficient, assign a pending-verification state, apply appropriate interim protection, and designate an owner with a resolution deadline. Never treat unlabeled data as public by default.

## 4. What should a classification record contain?

A record sufficient for requirements specification should include:

| Field | Purpose |
| --- | --- |
| Data identifier | Links to requirements, risks, systems, and tests |
| Content and scope description | Precisely defines fields, records, documents, or datasets |
| Data owner | Role responsible for classification and usage decisions |
| Technical custodian | Team implementing storage, access, and operations |
| Label and rationale | Explains disclosure impact and reasoning for tier selection |
| Intended purpose | Limits collection, processing, and sharing |
| Authorized subjects | Roles, organizations, record scope, and access conditions |
| Locations and copies | Primary store, caches, exports, backups, analytics systems |
| Sources and derived data | Traces from raw data to reports or processing outputs |
| Retention period and conditions | Defines when to review, delete, or retain under exception |
| Relabeling conditions | Who decides and what evidence is required |
| Risk, requirement, test links | Turns classification into verifiable inputs |
| Confirmation milestones | Tracks who approved and when re-review is due |

The data owner is a decision-making role within delegated scope, not exempt from all controls. Infrastructure administrators are likewise not automatically authorized to read content for business operations.

Example description:

> DATA-PAY-001 is a detailed payroll dataset by employee and pay period, used for payroll calculation and personal lookup. The owner is the role responsible for payroll operations. The confidential label was chosen because disclosure could expose individual income. Employees view only their own records; payroll processors view only data within their assigned organization. Exporting the full dataset requires separate permission.

This description is not yet a complete requirement, but it provides sufficient input to specify access permissions and tests.

## 5. Tracking confidential data across its entire lifecycle

Data does not live solely in the primary database. It can appear in HTTP requests, memory, caches, queues, logs, temporary files, reports, and backups.

```mermaid
flowchart LR
    A["Collection"] --> B["Transmission and ingestion"]
    B --> C["Processing"]
    C --> D["Primary storage"]
    D --> E["Lookup or export"]
    D --> F["Backup and recovery"]
    C --> G["Cache, logs, derived data"]
    E --> H["Controlled sharing"]
    D --> I["Policy-driven deletion"]
    F --> I
    G --> I
```

Every storage or transit point needs answers regarding permissions, lifetime, and verification method:

| Stage | Disclosure risk | Requirement direction |
| --- | --- | --- |
| Collection | Collecting more than needed for purpose | Define mandatory fields and drop excess data |
| Transmission | Eavesdropping or sending to wrong recipient | Protect transit channels and verify target recipient |
| Processing | Services or operators reading out of scope | Limit permissions per task and enforce access controls |
| Storage | Direct reading of files, snapshots, or databases | Combine access control, encryption, and key management |
| Lookup | Valid users reading others' data | Check permissions on object, field, and organizational scope |
| Export and sharing | Export files or download links forwarded | Restrict recipients, expiration, and download permissions |
| Logging, diagnostics | Error payloads contain confidential data | Define loggable fields and test error paths |
| Backup, recovery | Backups read or deleted data reappears | Protect backups, control recovery, and handle expired data |
| End of use | Temporary files, caches, or copies persist | Define deletion and verification per storage type |

Derived data must be evaluated separately. A report containing "averages only" can still expose income if a group has only one person or if multiple reports can be compared to deduce individual values.

## 6. From threat model to security requirements

Consider a payroll system serving multiple organizations. Each organization is an independent data scope. Employees may view their own payslips, while payroll processors may view only their assigned organizational scope.

Suppose the data includes employee reference ID, pay period, gross income, deductions, and net pay. All values used in the design and testing below are synthetic data.

### 6.1. Protection objectives

- Users cannot read payslips outside their granted scope.
- Bulk exports require separate permission and traceability.
- Copies, logs, and backups must not become less-protected access paths.
- Services can still recover without losing access controls or bringing expired data back into use.

### 6.2. Identifying disclosure paths

| Threat ID | Scenario | Relevant condition or boundary | Outcome to prevent |
| --- | --- | --- | --- |
| T-D01 | User alters payslip ID in request | Boundary between authenticated identity and readable record | Reading someone else's or another organization's payslip |
| T-D02 | Report download link is forwarded to an unauthorized party | Boundary between export job, file storage, and download request | Link recipient reads the entire payroll |
| T-D03 | Cache returns organization A's results to organization B | Data isolation boundary at the cache layer | Cross-organization disclosure even when origin query checks permissions |
| T-D04 | Subject with snapshot-read access obtains data | Boundary between copy storage and decryption key usage | Reading data from copies outside business access paths |
| T-D05 | Error payload is written to logs or sent to support tools | Boundary between business processing and operational observability | Log-only readers view payroll content |
| T-D06 | Copying production to test environment | Boundary between environments and authorized users | Real data reaches personnel authorized only for test data |

Each scenario must lead to corresponding requirements and tests. T-D01 cannot be closed by a requirement stating only "encrypt the database," because the application can still decrypt and return data to the wrong user.

### 6.3. A complete traceability chain

> **Data:** DATA-PAY-001 — detailed payslips.  
> **Classification:** confidential because disclosure exposes personal income.  
> **Threat:** T-D01 — altering record ID to read another payslip.  
> **Risk:** a valid account can harvest other people's data.  
> **Architectural decision:** check authorization in the service before returning the record, based on verified identity and organizational scope.  
> **Requirement:** deny read access when the record is outside granted scope, even if the user knows the record ID.  
> **Test:** use account A to request payslips of A, user B in the same organization, and user C in another organization.  
> **Evidence:** A receives only authorized data; the remaining two requests reveal no content or confidential fields.

Denial events must be logged per audit policy without containing payslip content. If record IDs themselves are sensitive, the audit trail itself must be protected accordingly.

## 7. Designing control groups

### 7.1. Authentication and permission lifecycle

Authentication answers who the subject is; authorization answers which data that subject may read. Both must be specified.

Requirements may include:

- Additional authentication conditions for users permitted to view or export payroll in bulk.
- Dedicated identities for automated services, avoiding shared operator accounts.
- Timing for reviewing, granting, modifying, and revoking permissions when roles change.
- Maximum time for permission changes to take effect across sessions, tokens, and permission caches.
- Handling emergency access with time limits and approval evidence.

For machine identities, do not mechanically apply human authentication methods. Specify identity verification, permission scope, credential lifetime, and invalidation capability.

### 7.2. Object-level and field-level authorization

"View payslip" permission must be qualified with scope:

- View only one's own payslip or view the entire organization?
- View all fields or only aggregate figures?
- Single lookup or bulk export?
- Is permission still valid at both job start and job completion?

Roles can be one input alongside record ownership, organization, purpose, and job status. An organization ID supplied by the user must not be treated on its own as sufficient authorization; the service must verify it against the verified identity's scope.

Checks must run on the server side. Hiding buttons or columns in the UI does not prevent users from calling APIs directly.

Nor is the "confidential" label a permission. Two datasets carrying the same label may still belong to completely different organizations and reader groups.

### 7.3. Encryption and key management

Identify in which states data is protected: in transit, in primary storage, in exports, and in backups.

Encryption is only one layer. Specifications must also state:

- Which components may use keys and for which operations.
- Whether users permitted to read storage files are also permitted to decrypt them.
- How key usage is granted, rotated, revoked, and audited.
- How recoverability is maintained during key rotation or incidents.
- How to verify the application does not leak plaintext to logs, temporary files, or other systems.

If the same identity can obtain both backups and decryption keys without additional controls, encryption does not fully address compromise of that identity.

When the application must read data to serve business logic, plaintext may appear during authorized processing. Therefore, application execution rights, diagnostics, and access to related memory or dump files must also be protected.

### 7.4. Exports, download links, and sharing

Exporting creates a copy with its own lifecycle. Permission to view a single record does not implicitly include permission to export the entire dataset.

Specify:

- Who may create export jobs and maximum data scope.
- At which steps of asynchronous jobs permissions are re-checked.
- File storage location, retention duration, and download conditions.
- Recipient identity, revocation capability, and download trail.
- How temporary files are deleted and failed jobs handled.

In this example, a download link does not grant read permission by itself. On download, the system still checks identity and current permissions for the file. Someone outside scope who obtains the URL must still receive no data.

Once a user has legitimately downloaded data to a device, revoking server permissions does not automatically delete that copy. Design must reflect this limitation through appropriate device, sharing, and retention policies.

### 7.5. Logs, caches, and support tools

Define an allowlist of fields permitted for each event type. Avoid logging full requests or responses containing confidential data.

An access event might need subject, action, organizational scope, evaluated reference ID, timestamp, result, and correlation ID. It usually does not need salary amounts or full personal profiles.

For caches:

- Isolate data by organization and appropriate access context.
- Never bypass permission checks merely because data is already in cache.
- Bound storage duration and define invalidation when permissions change.
- If shared caching cannot be proven to honor authorization, choose an approach that does not share sensitive results across those contexts.

Error trackers, customer support systems, and analytics tools are also data sinks. Decisions to send content there must consider readers, vendors, retention periods, and usage purposes.

### 7.6. Development environments and derived data

Prefer synthetic or dummy data for testing. If production-derived data is needed, an approval decision, transformation method, and appropriate verification are required.

Distinguish:

- **UI masking:** changes what users see; original data may still exist in the API or store.
- **Pseudonymization:** replaces identifiers with other values while relationships can still be linked or restored using additional information.
- **Anonymization:** requires assessing re-identification potential in usage context; dropping proper names is not enough to conclude it is achieved.

Classification labels may be downgraded only with justification. Aggregated reports, masked data, or pseudonymized data still require assessment for linkability and inference risks.

## 8. Writing specific, measurable, and verifiable requirements

A specification pattern:

> **When applicable + subject or component + mandatory behavior + outcome or limit + verification method.**

The requirements below belong to the hypothetical payroll system. Durations such as 5 minutes, 24 hours, 4 hours, and 1 hour are set to illustrate measurability; they must be confirmed with business and operations owners before practical use.

| ID | Requirement | Acceptance criteria and evidence |
| --- | --- | --- |
| SR-CONF-01 | Before entering production, DATA-PAY-001 must have a confirmed confidential label, owner, purpose, reader groups, and storage inventory | Complete record with approver; reconcile design data flows against declared storage locations |
| SR-CONF-02 | User accounts with payroll processing or bulk export permissions must satisfy multi-factor authentication before using those functions | Accounts not meeting the condition are blocked; qualifying accounts must still pass permission and data-scope checks |
| SR-CONF-03 | Every payslip read must enforce server-side authorization by identity, record, and organizational scope | Test one's own record, another person in the same organization, and another organization; only authorized cases return content |
| SR-CONF-04 | Within at most 5 minutes after permission revocation, all new read or download requests using that permission must be denied, including via existing sessions and caches | Record revocation timestamp and retry across access paths; pending export jobs must re-check before delivering files |
| SR-CONF-05 | Connections carrying DATA-PAY-001 must use policy-approved transport channels and verify peer identity; non-compliant connections must be rejected | Inspect configurations and test unprotected connections and invalid endpoints; must not silently downgrade to weaker channels |
| SR-CONF-06 | Primary stores, snapshots, and backups containing DATA-PAY-001 must be encrypted; permission to read stored copies must not imply permission to decrypt | Inspect configurations; identities with storage-object-read permission only cannot decrypt; decryption access leaves an audit trail |
| SR-CONF-07 | Payroll export files may be issued only to users with export permission and read permission for the corresponding scope; authenticate and re-check permissions on each download | Forwarding URL to another account, revoking permissions before download, and altering file IDs disclose no content |
| SR-CONF-08 | Temporary export files must expire for download and be deleted from temporary storage within at most 24 hours of creation; this area must be excluded from backups | Test download after deadline and reconcile storage area; test succeeded, canceled, and failed jobs; backup config excludes temp area |
| SR-CONF-09 | Business logs, error logs, and data sent to monitoring tools must not contain salary amounts, credentials, or payslip content | Use synthetic values with marker strings, exercise defined success and error paths; none of those values appear in in-scope outputs |
| SR-CONF-10 | Every bulk payroll export job must generate an audit trail of requester, organization, scope, timestamp, result, and file reference; job actors must not have permission to edit or delete this trail | Run allowed and denied jobs; reconcile events; attempts to edit or delete using the job identity must fail |
| SR-CONF-11 | Test environments must not receive real DATA-PAY-001 without a valid exception and approved protective controls | Inspect test data sources and test ingestion workflows; unapproved ingestion paths are blocked |
| SR-CONF-12 | When recovering DATA-PAY-001, appropriate access permissions, required keys, and deleted or expired states must be restored before reopening the service | Drill meets max 4-hour recovery time and max 1-hour data loss per defined milestones; test cross-organization isolation and expired data before opening access |

SR-CONF-12 must define the timer start milestone as when an authorized person declares recovery initiation; the end milestone is when data and minimum functional and access-control checks pass. Data loss is measured from interruption time to the consistent recovered data point, per agreed business scope.

Do not treat illustrative milestones as proven commitments. They become feasible requirements only when backup, key management, data recovery, and actual drills support them.

### 8.1. Error and denial conditions must be clear

Requirements must state what the system does when:

- Classification labels or permission info cannot be found.
- The subject's organization cannot be verified.
- The authorization decision service is unavailable.
- Mandatory audit evidence for an export job cannot be recorded.
- An export job spans past the time permissions are revoked.

In this example, when confidential data read permission cannot be determined, the system must refuse to return content. For bulk export jobs failing to record mandatory trails, the system does not deliver the file and returns a trackable failure status.

These decisions must appear in design and testing rather than letting individual developers invent fallback behavior.

## 9. Example classification record with traceability

The YAML below illustrates a design record only. It contains no real payroll data and is not a mandatory format:

```yaml
dataId: DATA-PAY-001
name: payroll-records
classification: confidential
ownerRole: payroll-data-owner
custodianRole: payroll-platform-team

scope:
  unit: employee-payroll-record
  fields:
    - employeeReference
    - payrollPeriod
    - grossAmount
    - deductionAmount
    - netAmount

rationale:
  disclosureImpact: "Could expose individual income and deductions."
  aggregationConcern: "Multi-employee export files carry a larger blast radius."

purpose:
  - payroll-processing
  - employee-self-service

accessPolicyReferences:
  - POLICY-PAYROLL-SELF
  - POLICY-PAYROLL-OPERATOR
  - POLICY-PAYROLL-EXPORT

storageScope:
  - payroll-primary-database
  - payroll-backup
  - payroll-export-temporary

retentionPolicyReference: RET-PAY-001
reclassificationApprovalRole: payroll-data-owner

riskReferences:
  - RISK-CROSS-TENANT-DISCLOSURE
  - RISK-EXPORT-LINK-DISCLOSURE
  - RISK-LOG-DISCLOSURE

requirementReferences:
  - SR-CONF-03
  - SR-CONF-07
  - SR-CONF-09
  - SR-CONF-12

verificationReferences:
  - TC-PAY-OBJECT-ACCESS
  - TC-PAY-EXPORT
  - TC-PAY-LOGGING
  - TC-PAY-RESTORE
```

The retention policy reference must point to an approved decision with clear duration, starting milestone, and scope. An empty reference identifier without content is insufficient as an acceptance criterion.

The record must also be updated if the system adds caches, analytics systems, or new storage locations. Listing the primary store while omitting copies does not reflect the full scope of confidential data.

## 10. Building a test matrix

### 10.1. Testing both valid and prohibited access

A passing positive test proves only that the valid path works under tested conditions. To verify authorization, prohibited combinations must be added.

| Subject and action | Expected result in example | Related requirement |
| --- | --- | --- |
| Employee A views A's payslip | Returns exact allowed fields | SR-CONF-03 |
| Employee A changes ID to view same-organization B's payslip | Returns no content of B | SR-CONF-03 |
| Org A payroll processor views org B data | Denied, no confidential fields leaked | SR-CONF-03 |
| User with personal-view permission only requests full export | Denied | SR-CONF-07 |
| User with export permission lacking additional auth condition | Export function blocked | SR-CONF-02 |
| Authorized user downloads valid file | Receives exact approved scope only | SR-CONF-07 |
| Another person holding the download URL | Receives no file content | SR-CONF-07 |
| Revoked user uses old session | Denied within specified validity limit | SR-CONF-04 |
| Export job canceled after partial file creation | Partial file is not shared; handled per temp-area expiration | SR-CONF-08 |
| Identity permitted only to read backup objects | Cannot decrypt per permission policy | SR-CONF-06 |
| Operations team views error logs | Receives permitted investigation info only, no salary content | SR-CONF-09 |
| Post-recovery service receives cross-organization request | Still denied before reopening real traffic | SR-CONF-12 |

Real access paths must be tested: direct APIs, UI, background jobs, file downloads, and caches if present. A secure UI path does not prove APIs or export functions are also secure.

If the existence of a record must also be kept confidential, specify how responses behave so existence is not leaked through error messages. Whether to hide existence is a decision that must be recorded explicitly per context.

### 10.2. Evidence must be verifiable without exposing real data

Evidence may include:

- Permission configurations, policy IDs, or inspected configuration versions.
- Test results linked to requirements and releases.
- Allow or deny trails with unnecessary confidential content redacted.
- Reconciliation reports comparing data storage locations with the classification record.
- Recovery drill results, including permission and expired-data checks.

Use synthetic data with marker strings to test for leakage into logs or monitoring tools. Never put real data into screenshots, test reports, or tickets just to prove real data was protected.

A "no confidential data found in logs" result must specify which flows were executed and which outputs were inspected. This is evidence within test scope, not a guarantee covering every possible state.

### 10.3. Tracking coverage

One useful metric:

> Percentage of read paths with authorization tests = number of confidential-data read paths having valid and prohibited tests / total identified read paths in the same scope and release.

The denominator must be built by identifying actual read paths, not just from already-written tests. Paths not yet fully known or lacking evidence must be recorded separately.

Additional metrics may include number of storage locations without owners, number of overdue undeleted exports, and number of security requirements lacking tests. Metrics help find gaps; they do not replace evaluating requirement quality.

## 11. Relabeling, retention, and end of lifecycle

### 11.1. Classification changes must have conditions

Data may become less sensitive after an event, such as information authorized for publication. However, publishing a portion does not automatically make the entire source public.

A relabeling process must state:

1. Who may request and who may decide.
2. Exact scope: original data, an edited version, or a result set.
3. Basis: approved for publication, which information was removed, or which purpose changed.
4. Which copies and systems must be updated.
5. Evidence, effective time, and handling if the decision is revoked.

For example, an approved aggregate salary report does not mean detailed payroll is also shareable. If the report contains very small groups, assess personal data inference risk before downgrading.

Classification labels must be protected from unauthorized modification. If a user can simply switch a label from "confidential" to "public" to bypass permissions, the classification mechanism itself becomes a control bypass.

### 11.2. Retention must be tied to purpose and each copy

You cannot simply write "retain data as long as needed" and consider the requirement measurable. Specify:

- Retention period or ending event for each data type.
- Starting point for calculating the period.
- Storage locations and copies in scope.
- Who may approve longer retention and exception conditions.
- How deletion or post-expiration access blocking is confirmed.

Business records, temporary export files, audit logs, and backups may have different retention periods. One category's retention period does not automatically apply to all categories.

If retention is required for an approved purpose, record scope and responsible party. Never let an open-ended exception become an excuse to keep all copies indefinitely.

### 11.3. Deletion and recovery must be designed together

Deleting a record from the primary store does not mean all copies have vanished. Define handling for caches, search indexes, exports, analytics replicas, and backups.

For backups that do not support per-record deletion, policy must state expiration limits, access restrictions, and how expired data is prevented from returning to service upon recovery. Deletion states or expiration timestamps may need to be stored in a sufficiently durable mechanism to be reapplied before reopening the service.

Deleting encryption keys is meaningful for data accessibility only when key scope, all key copies, and all related plaintext copies are well understood. Never treat disabling one key as proof that all data copies have been deleted.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling everything "sensitive" without definition | Development teams cannot derive required behaviors | Record label, disclosure impact, scope, and owner |
| Equating confidential data with passwords | Misses business documents, reports, and personal data | Evaluate content, context, and consequences |
| Encrypting the database and considering it done | APIs can still return data to the wrong person | Combine encryption with object- and scope-based authorization |
| Checking roles only | Users with the right role may read the wrong organization or wrong record | Also check relationships, organization, and specific permissions |
| Masking data only in the UI | Real content still sits in APIs or downloadable files | Control data at the point responses are built |
| Believing an unguessable URL is enough | Out-of-scope URL recipients can still download | Specify authentication, authorization, expiration, and revocation |
| Removing names and downgrading labels | Remaining fields may still allow re-identification | Assess linkability and inference potential |
| Logging full payloads for easier debugging | Logs become a copy of confidential data | Define loggable fields and test error paths |
| Protecting backups less than primary data | Data can be extracted via recovery paths | Protect read, decryption, and restore operations |
| Deleting primary store without considering recovery | Expired data reappears after an incident | Reapply deletion state and verify before reopening service |
| Testing with production data | Test reports and tools become leak points | Use synthetic data or approved processes |
| Not defining when permission changes take effect | Old sessions or background jobs keep reading data | Set validity limits and test across access paths |

## 13. Practice exercise

An enterprise plans to generate a departmental personnel expense report. Source data includes employee ID, department, and net pay. The report displays only total pay and headcount. Several departments have only one person.

The report is exported to a file and sent via a download link. Currently, the system checks only that the user is logged in when creating the report, without checking permissions at download time. Temporary files are kept indefinitely, and failed jobs write full source data to logs.

Complete the following:

1. Explain why a report without names can still be confidential data.
2. Identify at least four locations or copies that must be included in the classification scope.
3. State three threat scenarios and corresponding consequences.
4. Write three security requirements with acceptance criteria.
5. State what evidence is required before deciding to downgrade the report's classification level.

### Self-check hints

- For single-person departments, total pay reveals individual income. Combining multiple reports over time can also create additional inference potential.
- Scope must consider source store, processing output, temporary export files, error logs, and all backups containing these versions.
- Threats include out-of-scope users using download links, log readers accessing source data, and aggregate-report readers inferring personal information.
- One requirement may enforce checking identity and permitted scope at download time; tests passing the URL to out-of-scope users must be denied.
- Another requirement may set temporary-file expiration and deletion behavior after failed jobs; tests must cover both complete and partially created files.
- A third requirement may restrict logged fields; use synthetic data with marker strings to test error paths and confirm no prohibited content appears.
- Before downgrading, you must know the exact published content, recipients, small-group and inference risks, disclosure-reduction methods, and owner decision. Simply removing names is insufficient.

## 14. Lesson deliverables

After applying this lesson to a dataset, learners should produce:

1. A classification record with scope, label, rationale, and responsible parties.
2. A diagram or table tracking data across processing, storage, and sharing points.
3. A list of disclosure scenarios linked to risks.
4. Requirements for authentication, authorization, encryption, logging, copies, and recovery.
5. A test matrix and acceptance evidence for allowed and prohibited paths.
6. Conditions for relabeling, retention, deletion, and exception handling.

The result must enable the team to answer: **which data needs to be kept confidential, why, who may access it, via which paths, where copies exist, and what evidence confirms protections are in effect**.
