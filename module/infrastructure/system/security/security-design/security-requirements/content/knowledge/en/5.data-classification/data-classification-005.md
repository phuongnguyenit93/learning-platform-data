# Sensitive Data

## 1. Understanding sensitive data properly in security requirements design

**Sensitive data** is data whose unauthorized access, disclosure, modification, or use outside permitted purposes could cause significant impact to individuals, the organization, or system operations. Sensitivity depends on content, usage context, recipients, combinability with other sources, and potential consequences.

A password is sensitive data because it can open access to a system. An unpublished price list can be sensitive because it affects negotiations. A set of coordinates without names can still be sensitive if movement history allows inferring a person's residence or identity.

In data classification, identifying sensitive data is an input to deciding protection levels. In security requirements design, you must go beyond the classification label: specify clearly who may do what with the data, via which paths, under what conditions, and how to verify it.

The required workflow chain is:

**Identify data → determine impact and threats → classify → specify requirements → place controls in architecture → verify.**

After this lesson, you should be able to:

- Identify directly sensitive data and data that becomes sensitive through combination or inference.
- Distinguish personal data, business confidential data, and authentication credentials.
- Define protection scope across primary data, copies, logs, exports, and test environments.
- Write requirements for authentication, authorization, data masking, retention, logging, and recovery with clear pass criteria.
- Link each requirement to risks, owners, and verification evidence.

This lesson uses governance and technical perspectives. The term "sensitive data" here has a broad scope; legal terms with similar names must be identified separately according to actual obligations applicable to the organization.

## 2. Categories of data that commonly require review

Do not look only for government ID numbers or account numbers and conclude all sensitive data has been identified. Business information, system secrets, and activity traces can also create major risks.

| Category | Examples | Impacts to consider |
|---|---|---|
| Identifying and contact data | Full name, phone number, address, customer ID linkable to a person | Impersonation, fraud, out-of-purpose contact, identity disclosure |
| Private or high-impact personal data | Health records, biometrics, private life details | Privacy harm, discrimination, hard-to-reverse impacts |
| Transaction and financial data | Purchase history, payment info, reconciliation data | Fraud, transaction discrepancies, exposure of business operations |
| Credentials and cryptographic material | Passwords, tokens, API keys, private keys, recovery codes | Privilege takeover, service spoofing, unauthorized decryption or signing |
| Business confidential info | Negotiated pricing, product strategy, unpublished contracts | Loss of competitive advantage, breach of confidentiality commitments |
| Operational and architectural info | Internal configs, database dumps, access permission maps | Assists attacks, expands intrusion scope |
| Behavioral and location data | Login, access, search, and movement histories | Tracking, inferring personal traits or relationships |
| Inferred data and metadata | Risk assessment labels, filenames, export timestamps, group memberships | Reveals information even without containing original content |

Categories can overlap. A backup may simultaneously contain personal data, transaction info, and technical secrets. A token may link to a person while its primary risk is also the ability to use it to perform actions.

Column names do not suffice to determine sensitivity. A `note` or `description` column may contain free-form private information; an `id` column may be a random string meaningless outside the system or an identifier shared across multiple parties.

### 2.1. Personal data does not encompass all sensitive data

Data about an individual may need protection even if it is not a trade secret. Conversely, an application release signing key or a corporate acquisition plan can be highly sensitive even though it describes no individual.

Therefore, classification questions should not stop at "is there personal data?". Also ask:

- Does the data allow access, spoofing, or system modification?
- Does the data expose decisions, operations, or competitive advantages of the organization?
- Could the data cause harm if combined, published, or misused?

### 2.2. Public data may still require integrity and availability protection

An announcement approved for publication may have low confidentiality sensitivity. However, altering that announcement into fake payment instructions or making it unavailable still causes harm.

Classification by confidentiality level does not replace evaluating:

- **Confidentiality:** who is permitted to know or use the data?
- **Integrity:** how accurate, complete, and tamper-resistant must the data be?
- **Availability:** when is the data needed, and how long an outage causes impact?

A dataset may need very high protection on one dimension and lower protection on another. Security requirements must reflect those differences.

## 3. Sensitivity depends on context

### 3.1. Content and level of granularity

Published total revenue statistics differ from a per-customer transaction list. A full date of birth typically allows more detailed linking than a broad age bracket. However, reducing granularity does not automatically guarantee safety if the dataset still contains other easily identifiable attributes.

Evaluate the exact data version being used: which fields, what granularity, what time range, and whether free-form data is present.

### 3.2. Scale and combinability

A single record may have limited impact, whereas millions of records increase the number of affected people and behavioral analysis capability. A dataset containing only customer IDs can also become sensitive when combined with a mapping table linking IDs to contact details.

For example:

- Dataset A contains user IDs and access histories.
- Dataset B contains user IDs and contact addresses.
- Someone with permissions on both A and B can link activities to identities.

Evaluating each dataset in isolation while ignoring join permissions can underestimate risk. Authorization must consider datasets a user can access concurrently.

### 3.3. Recipients and purpose

Support staff may need a phone number to contact a customer regarding a ticket. That does not mean they may download a phone number list for arbitrary analysis.

Access permissions should bind to:

**Role + action + data object + approved purpose + usage conditions.**

Conditions may include customers belonging to an assigned group, an active support ticket, an approved access environment, or an unexpired permission window.

### 3.4. Timing and lifecycle

A document may be highly sensitive before its release date and less sensitive after valid publication. Yet publishing a portion does not automatically make appendices, source data, or internal notes public.

Downgrading a classification requires justification, authorized approval, and a specific version scope. Do not automatically lower classification merely because data has existed for a long time or was sent to a partner.

### 3.5. Recoverability after exposure

A token can be revoked and reissued, although consequences during unauthorized use must still be handled. Certain personal characteristics or widely disseminated information are hard to change or recall.

When consequences are hard to reverse, consider limiting collection, reducing copies, and minimizing who can access the data from initial design.

## 4. Distinguishing data transformation methods

Masking, tokenization, encryption, and aggregation serve different purposes. Do not treat them as equivalent ways to turn sensitive data into public data.

| Measure | Meaning | Limitation to include in requirements |
|---|---|---|
| Data masking | Partially hiding or changing how a value is displayed | Original data may still remain in API responses, web pages, or databases |
| Identifier tokenization | Using proxy codes to reduce direct identifier exposure | Mapping tables and remaining attributes may allow re-linking |
| Encryption | Transforming data so only parties with decryption capability can read it | Does not prevent users or apps with decryption rights from misusing data |
| Hashing | Generating output values from input data for checking or matching purposes | Predictable inputs can be guessed; hashing does not automatically create anonymity |
| Aggregation | Combining records into statistics | Small groups or overlapping queries can expose information about an individual |
| Synthetic data generation | Creating data for testing or analytics via a defined method | Must evaluate generation method; does not automatically guarantee source data is not reproduced |
| Anonymization | Processing to reduce individual identifiability to a level assessed as suitable in a defined context | Must consider auxiliary sources, linking methods, and usage conditions; dropping names is not enough |

### 4.1. UI masking is not an access restriction

Suppose the UI shows only `***` in the phone number field, while the API response still contains the full value. Anyone able to open network tools or call the API directly still obtains the original data.

A proper requirement must define data returned from the server side for each permission level. If a user lacks permission to read a field, the system must remove that field or return an approved form before data reaches the client.

### 4.2. Tokenized data still requires protection

The code `cust_demo_042` in examples is synthetic data. In real systems, a code without a name can still link to invoices, logs, emails, or other datasets.

If a mapping table is kept, control that table, authorized identities, and re-linking operations separately. Tokenized datasets should not have protections lowered merely because the full-name column is gone.

### 4.3. Encryption does not replace authorization and key management

Encryption in transit and at rest reduces certain data exposure risks. If an application is permitted to read raw data and returns it to the wrong person, encryption does not fix the authorization flaw.

Requirements must also consider:

- Which identities may request decryption.
- Scope of data decrypted.
- Who administers keys and who uses keys.
- How key usage permissions are rotated or revoked.
- Ability to recover data if key incidents occur.

Do not place decryption keys in the same location and permission scope as every data copy and assume encryption has fully mitigated risk.

## 5. Identifying and profiling sensitive data

### 5.1. Start from data flows and intended uses

Identify where data is collected, which components process it, and which destinations it reaches. Scope is typically broader than the primary database:

- Forms, file uploads, and partner data feeds.
- APIs, queues, caches, and search indexes.
- Databases, analytics warehouses, and read replicas.
- Logs, traces, error messages, and monitoring tools.
- Exports, reports, and notifications over communication channels.
- Backups, long-term archives, and test environments.
- Temporary data on workstations or at vendors.

Pattern-detection tools can assist discovery, but do not replace business understanding. They can miss free-form data, encrypted data, custom-formatted secrets, or information that becomes sensitive only when combined.

To evaluate detection results, a labeled and appropriately protected sample set can be used. Examine both false positives and false negatives rather than counting only total matches found.

### 5.2. Minimal information to record

| Attribute | Questions to answer |
|---|---|
| Dataset and field IDs | Which data and schema version are being described? |
| Content, source, and purpose | Where does data come from, and is it truly needed for approved purposes? |
| Owner and custodian | Who decides protection levels, and who implements and supplies evidence? |
| Classification level and rationale | What impact makes this protection level necessary? |
| Locations, environments, and copies | Where does data reside or get generated? |
| Access paths and recipients | Who can read, edit, export, or share? |
| Retention period and conditions | When must it be deleted, and when must it be placed on hold by competent decision? |
| Relationships and linkability | What join keys, mapping tables, or auxiliary sources exist? |
| Requirements and evidence | Which controls are mandatory, and where are they verified? |
| Review schedule | When is reassessment due, and who confirms the results? |

This record itself can be sensitive because it describes where data lives and access paths. Never put passwords, active tokens, or secret keys into the classification catalog.

### 5.3. Classification at field level and dataset level

Example customer profile dataset with the following fields:

| Field | Characteristics to review | Requirement direction |
|---|---|---|
| `customer_id` | Identifier used to link across sources | Restrict cross-queries, control linking and exports |
| `display_name` | Can identify or assist identification | Return only to roles and workflows needing it |
| `contact_phone` | Direct contact info | Mask or strip per permissions, restrict exports |
| `support_note` | Free-form content; may hold unexpected private info | Limit collection, review content, restrict logging and search |
| `account_status` | May reveal relationship status with the service | Restrict viewers, control integrity |
| `recovery_token` | Information capable of granting access | Exclude from normal business responses; manage per secret lifecycle |

A dataset containing high-protection fields should not have its protection downgraded because most remaining fields are less sensitive. To produce a less sensitive version, describe the transformation, retained fields, linkability, and approval of the output version.

Labels such as "Public," "Internal," "Confidential," and "Restricted" have meaning only when the organization defines criteria and corresponding handling rules. Label names in this lesson are examples, not a mandatory scale.

## 6. End-to-end scenario: customer profile data

Consider a platform with dataset **DATA-CUST-005**, serving customer support. This is a hypothetical scenario; durations and thresholds in the requirements section are illustrative choices requiring reassessment before application.

Scope includes profile data in production, read replicas, approved export files, related logs, and backups. Purely synthetic test data has a separate record; if real data is copied to test environments, that copy remains in protection scope.

- **Owner:** role responsible for customer support operations, tied to the incumbent.
- **Custodian:** application and data operations team per assignment.
- **Purpose:** resolving assigned support tickets.
- **Standard support role:** views status and approved display info of assigned customers.
- **Permission to view full contact info:** granted separately when a valid support need exists.
- **Data export permission:** separated from single-profile viewing, requiring separate approval.
- **Classification level:** "Restricted" per illustrative policy, based on impact to customers if exposed or misused.

Key threats include:

1. Valid accounts reading profiles outside assigned scope.
2. APIs or logs returning unexpected additional sensitive data.
3. Users exporting many profiles and moving them to unapproved locations.
4. Recovery tokens or credentials written into logs.
5. Copies in test environments or backups lacking commensurate controls.
6. Unauthorized data modification or deletion, disrupting support operations or causing wrong decisions.

Classification identifies protection needs, but is not yet a specification. The next section translates these threats into concrete requirements.

## 7. Translating classification into security requirements

A requirement should state asset, condition, mandatory behavior, limits, accountable party, and verification method. "Sensitive data must be protected" is insufficient to implement or test.

A usable template:

> For [data and scope], when [condition], [component or role] must [behavior]. Limits are [field set, object scope, time, or threshold]. Evidence includes [outputs]. Verify via [method and pass criteria].

The owner approves business need and usage limits; the implementation team builds requirements into the system; verifiers compare actual behavior against the specification. If an exception exists, the decision must record an authorized approver, scope, expiration, and compensating controls.

### 7.1. Identification before release

**SD-INV-01 — Inventory and classification.** Before releasing a new data structure or field change for DATA-CUST-005, update the field list, purpose, classification level, owner, storage destinations, and data sinks. The release pipeline must check classification approval for that schema version.

**Verification:** attempt to release a change adding a field without a corresponding record; the pipeline must block it. Once the record is valid, reconcile the field list against the actual schema and API contracts.

This requirement prevents situations where the system collects new data while permission matrices and log filters still use an old version.

### 7.2. Authentication and permission scope

**SD-AUTH-01 — Authentication for sensitive operations.** Viewing full contact info, exporting data, and administering DATA-CUST-005 must require a personal identity authenticated with multi-factor authentication per scenario policy. Service identities must have separate scoped permissions and must not be used as shared interactive accounts.

**Verification:** exercise each operation across all inventoried paths, including APIs and admin tools; sessions failing authentication conditions must be rejected. Reconcile service identities against the approved business function list.

**SD-ACC-01 — Object- and action-level authorization.** Every request to read or modify a profile must be server-authorized by role, operation, and assigned customer. Read permission does not imply edit or export permission. Client-sent customer IDs or permission labels must not be treated as authorization evidence.

**Verification:** use an account assigned customer A to request profile B, swap object IDs in URLs, and send batch queries containing both A and B. The system must behave per defined contract and not leak out-of-scope fields or object existence via unnecessary error details. Separately test edit and export using a read-only account.

Authorization policy must be enforced on every applicable access path. A direct query path or read replica with broader permissions can nullify API restrictions.

### 7.3. Field limits and minimal collection

**SD-VIEW-01 — Allowlisted response fields.** Responses for standard support roles shall contain only fields approved for that workflow. Full contact fields and recovery tokens must be excluded from such responses on the server side. Adding a field to the storage model must not automatically add it to API responses.

**Verification:** reconcile response contracts against returned data; inspect nested fields, expanded relationships, field-selection parameters, download paths, and error responses. Try adding a hypothetical field to stored data and confirm it does not automatically appear in outputs.

For new collection, owners must answer "which business workflow needs this field?". Without an approved purpose, do not collect merely because it might be useful later.

Free-text note fields need user guidance not to enter unnecessary information. UI warnings are only one part: also restrict where that field is displayed, searched, exported, and logged.

### 7.4. Export and sharing permissions

**SD-EXP-01 — Approved and time-limited exports.** Every bulk export must tie to a request approved by the owner or delegated authority. Approval must specify requester, object set, field set, purpose, and allowed destination. Requesters must not self-approve.

Export files may be created only in the designated store, check permissions on every download, and must not be exposed via unauthenticated URLs. Files must be deleted from the export store within at most 24 hours of completion, unless an approved hold applies. Upon permission revocation, subsequent download requests must be denied even if the user still holds the old link.

**Verification:** test requests missing approval, wrong-scope approver, unapproved extra fields, downloading with another identity, downloading after revocation, and downloading after expiration. Check actual file contents and deletion status in the export store, not just UI messages.

Download expiration cannot recall files already downloaded. Therefore, export decisions must also consider storage rights at the destination, forwarding, usage lifetime, and handling evidence at the target. Exported files do not automatically become less sensitive than the source database.

### 7.5. Useful logging without data exposure

**SD-LOG-01 — Structured event logging.** Reading full contact info, modifying data, granting or revoking permissions, and bulk exporting must generate audit events. Events must include request ID, actor identity, action, appropriate object ID, timestamp, result, and approval ID if applicable.

Logs must not contain passwords, tokens, secret keys, full contact values, or full profile contents. In this scenario, audit logs are retained for 30 days; read and edit/delete permissions for logs must be separated by approved roles. Data operators do not automatically have permission to edit or delete audit logs.

**Verification:** trigger each event type and check structure; inject synthetic marker values into headers, URL parameters, request bodies, and error branches to verify they are not written to logs or traces. Attempt to access, edit, and delete logs with unauthorized roles.

An illustrative event using synthetic values only:

```json
{
  "event_type": "customer.contact.read",
  "actor_ref": "staff_demo_017",
  "subject_ref": "cust_demo_042",
  "request_id": "req_demo_103",
  "purpose_ref": "support_case_demo_208",
  "result": "denied"
}
```

Reference IDs aid investigation yet can still link back to a person. Thus, structured logs do not automatically become public data. Do not log full request payloads expecting to scrub sensitive fields later; some fields may have already traversed multiple log collection systems.

### 7.6. Encryption and access secrets

**SD-CRY-01 — Protecting transit, storage, and decryption rights.** Network transfers, primary stores, and backups within DATA-CUST-005 scope must use encryption per the approved design profile. The profile must specify mechanisms, configuration parameters, peer verification methods, key management location, identities permitted to use keys, and key recovery procedures.

Storage resource administration rights must not automatically grant raw data read rights. Roles needing both must be explicitly approved. Passwords, recovery tokens, and API keys must have separate rules for issuance, usage, expiration, revocation, and suspected compromise handling.

**Verification:** compare configurations against the approved profile version; test connections failing protection requirements, identities lacking decryption permission, and failed endpoint verification cases. Inspect backups and permissions in the key management service, not just the primary database.

Never place active secrets in source code, public configurations, or logs. If a secret is exposed, deleting the record containing the secret does not guarantee safety; evaluate invalidation or rotation per incident procedures and investigate usage.

### 7.7. Retention, deletion, and recovery

**SD-RET-01 — Deletion on justified retention schedules.** Each field group must have an owner-approved purpose, retention start trigger event, and duration. In this scenario, data confirmed past retention expiration and not under a hold decision must be deleted from active stores within at most 24 hours after expiration.

Backups have a maximum 30-day retention cycle. Backups not supporting selective deletion must have usage restricted, expire on schedule, and reapply the deletion list before restored data enters service. The deletion list must be protected, contain minimal information for execution, and remain effective while recoverable copies exist.

**Verification:** seed test records with varying expiration milestones, with and without holds; run per defined operational schedule, reconciling database, read replicas, indexes, and caches in scope. Restore from a pre-deletion backup and verify deleted records do not reappear in the service.

Distinguish access permission expiration, source record deletion, and handling of all related copies. They are distinct deliverables and may require distinct verification methods.

**SD-REC-01 — Recovering accurate data and permissions.** In approved incident scenarios, the maximum data loss target RPO is 15 minutes and the service recovery target RTO is 4 hours. Test quarterly and after major changes affecting recovery. Restored data must pass integrity checks and reapply current authorizations and deletion decisions before opening access.

RPO measures recoverable data lag relative to incident time; RTO is measured from when the incident renders the selected workflow unresponsive until that workflow operates and passes acceptance checks.

**Verification:** recover in an isolated environment; measure milestones, verify transaction completeness, read/edit permissions, revoked sessions or secrets, and handling of deleted data. Never bring old secrets back into service merely because they exist in a backup.

### 7.8. Copies used for development and testing

**SD-ENV-01 — Controlling non-production data.** Development environments may use only approved synthetic datasets by default. Using production data requires an exception specifying purpose, field set, recipients, duration, transformation method, and target environment controls.

**Verification:** inspect dataset provenance, approval requests, residual data after transformation, and actual access permissions. Also inspect downloads, support screenshots, and error trackers collecting content from that environment.

Moving real data to a test environment does not reduce sensitivity. A less-controlled environment can even increase risk.

## 8. Placing controls at the right architectural points

The diagram below depicts data paths to examine. This is a conceptual diagram, not a deployment configuration.

```mermaid
flowchart LR
    U["Support staff"] --> A["API: authentication and authorization checks"]
    A --> S["Service: field and purpose limits"]
    S --> D["Profile data store"]
    S --> E["Export flow: approval and destination limits"]
    E --> X["Export file store: download permissions and lifetime"]
    A --> L["Log store: filtered events"]
    S --> L
    D --> B["Backups: protection and recovery tests"]
```

Points of attention:

- APIs must enforce authorization before returning data; never delegate this decision solely to the UI.
- Services must construct outputs from an allowed field list, avoiding returning raw storage objects.
- Export flows need separate policy because bulk export carries different impact than viewing single profiles.
- Logs must be filtered at emission, before forwarding to collection systems.
- Data stores, read replicas, and admin tools need matching access policies to prevent bypasses.
- Backups require confidentiality protection, integrity checks, and recovery mechanisms meeting business needs.
- Exports, copies, and logs must be registered as data sinks with clear management accountability.

One requirement may require multiple control points. Conversely, a single mechanism like encryption is insufficient to replace all sensitive data protection requirements.

### 8.1. Illustrative decision logic

```text
When receiving a profile read request:
    Verify identity and session state.
    Determine role and scope from server-side trusted sources.
    Check permission for the requested action and profile.
    If conditions are missing: deny and log an event without raw data.
    If conditions are met:
        Select the allowed field set for the current workflow.
        Build response from that field set.
        Log event per approved schema.
        Return response.

When encountering a field or label missing from policy:
    Do not automatically include that field in output.
    Route to the classification and change-approval process.
```

The above is pseudocode to express requirements. A real implementation must also handle transaction consistency, errors, concurrent access, and permission changes mid-processing.

## 9. Linking risks, requirements, and evidence

A traceability table helps explain why requirements exist and checks which threats remain unaddressed.

| Risk or threat | Primary requirements | Appropriate evidence |
|---|---|---|
| New field exists without classification | SD-INV-01, SD-VIEW-01 | Schema version record, release gate block result, response contract |
| Valid account reads out-of-scope profile | SD-AUTH-01, SD-ACC-01 | Permission matrix, decision logs, object-level tests |
| UI masks while API returns raw data | SD-VIEW-01 | Inspected network responses, nested-field test results |
| Export file widely shared or kept past expiry | SD-EXP-01, SD-RET-01 | Approvals, file contents, export store config, expiration check results |
| Logs leak tokens or profile data | SD-LOG-01 | Event schema, error-branch tests, log collection configs |
| Copies read by someone lacking decryption rights | SD-CRY-01 | Encryption configs, key permissions, denied-access tests |
| Recovery resurrects deleted data or old permissions | SD-RET-01, SD-REC-01 | Recovery report, deletion list reconciliation, current permission checks |
| Production data used arbitrarily in development | SD-ENV-01 | Dataset provenance, exceptions, permissions, and environment check results |

Evidence must substantiate the corresponding requirement. A screenshot of an encryption toggle does not prove users read only assigned profiles. A scan finding no phone numbers does not prove a dataset cannot be linked back to individuals.

When architecture or usage purpose changes, update the traceability table. Adding an analytics tool or support vendor can introduce new data sinks and recipient scopes.

## 10. Common mistakes

| Mistake | Why it is insufficient | Adjustment |
|---|---|---|
| Treating only ID numbers or payment data as sensitive | Misses system secrets, behavioral data, and business secrets | Evaluate impact, purpose, and combinability |
| Assigning a generic label without specifying handling | Produces no technical decisions or test criteria | Tie labels to permission, output, retention, and evidence requirements |
| Dropping names and assuming anonymization | Other attributes can still link to a person | Re-evaluate indirect identifiers and auxiliary sources |
| Hashing predictable identifiers and publishing | Inputs can be guessed or multiple datasets linked | Evaluate guessability, linkability, and publication purpose |
| Encrypting the database with overly broad read permissions | Authorized callers still receive raw data | Combine authorization, field limits, and export controls |
| Masking in UI while keeping raw data in API | Users can still fetch data outside the UI | Filter outputs server-side by permissions |
| Logging full requests for easier debugging | Logs become an uncontrolled sensitive copy | Log structured events keeping only needed fields |
| Assuming view permission includes export permission | Scale and forwarding capability increase risk | Separate permissions and approve exports |
| Deleting only from the primary database | Data remains in replicas, indexes, or exports | Define scope and verify each sink |
| Having backups equals being able to recover | Keys, configs, or current permissions may be missing | Test workflows, permissions, and data post-recovery |
| Shifting total responsibility to vendors | Leaves no internal owner to decide purpose and confirm compliance | Retain internal owner, specify responsibilities, and obtain vendor evidence |

## 11. Practice exercise

A ticket intake system stores these fields:

```text
case_id
customer_id
contact_email
issue_title
issue_description
attachment
assigned_staff_id
resolution_status
created_at
```

Staff may handle only assigned tickets. The analytics team wants data to find common error types. The development team wants data to reproduce bugs. Attachments may contain customer-submitted screenshots.

Complete the following:

1. Identify directly sensitive fields, fields potentially sensitive due to free-form content, and fields linkable to other sources.
2. Diagram the data sinks, including logs, exports, backups, and development-support data.
3. Record owner, custodian, and classification basis for each output dataset.
4. Design a data version for the analytics team matching the stated purpose; explain why each remaining field is necessary.
5. Write requirements for reading by assigned staff, exporting, and keeping raw data out of logs.
6. For each requirement, provide one valid test case, one case that must be denied, and required evidence.
7. Describe how to handle restoring a backup containing a ticket whose retention period has expired.

Self-assessment hints:

- Do not assume attachments or descriptions contain technical info only.
- Do not assume replacing email with an ID suffices to share all free-form content.
- Do not use UI masking to prove the API does not leak data.
- Do not send real data to development environments without a corresponding decision and controls.
- Do not accept "protected" unless behavior, scope, and pass criteria are specified.

## 12. Questions to answer before finalizing requirements

Before accepting a specification for sensitive data, verify you can answer:

- Which data is sensitive, in what context, and what is the impact?
- Who holds authority to decide purpose, classification, and recipients?
- Across which copies, environments, and transit paths does the data exist?
- Who may read, edit, export, or link the data, under what conditions?
- Are new or unclassified fields blocked from unexpected output?
- Are logs and monitoring tools creating additional copies of raw data?
- Are retention, deletion, and recovery mechanisms consistent with one another?
- Does every requirement have appropriate evidence and verification methods?

A useful classification label must lead to concrete protective behavior. Only when sensitive data is connected to risks, decision authority, architecture, and test criteria does the development team have a basis to implement and prove the system meets requirements.
