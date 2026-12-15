# Internal Data

## 1. Lesson objectives

Internal data is information that supports organizational operations, is provided to identified audiences, and has not been approved for broad public release. Examples include guides for internal tools, routine maintenance schedules, or work coordination documents that do not contain more sensitive information.

In the **Data Classification** chapter of the security requirements module, the goal is not merely applying an "internal" label. The label must lead to concrete decisions: who may read, who may modify, whether it may leave the organization, what the system must log, and how the data is recovered.

After this lesson, you can:

- Distinguish internal data from public data and data requiring higher protection.
- Identify owners, authorized audiences, and sharing boundaries.
- Specify requirements for authentication, authorization, storage, transmission, logging, and recovery.
- Link requirements to risks, architectural components, and test criteria.
- Handle copies, exports, aggregated information, and classification changes across the data lifecycle.

Classification tier names and time thresholds in this lesson are **illustrative conventions**. Organizations must confirm them against their business goals, impact, and threat model.

## 2. Understanding the "internal" label properly

### 2.1. Internal does not mean every employee has access

"Internal" describes a classification level and intended usage scope. It does not fully answer who has permissions on each specific document.

An organization might allow all active employees to read a meeting room booking guide, while allowing only the operations team to read the team's runbook. Both may be classified as internal if their content and impact fit, while their permitted reader sets differ.

Two pieces of information must be separated:

- **Classification level:** which tier the data belongs to and which group of protections it needs.
- **Access scope:** which specific users, groups, or service identities may perform which actions on specific data.

Logged-in employees who do not belong to the authorized group must still be denied. Office networks, same-domain email addresses, or hard-to-guess URL paths do not by themselves prove access authorization.

### 2.2. Internal is not a catch-all label for everything non-public

Unpublished information can require vastly different protections. A draft of a routine maintenance notice differs from administrative credentials, an unresolved vulnerability report, or individual performance evaluations.

Example of a simple classification scheme:

| Illustrative tier | Usage scope | Conditional examples |
| --- | --- | --- |
| Public | Approved for broad distribution | Published product user guide |
| Internal | Supports organizational operations, restricted to authorized audiences | Internal tool guide containing no secrets or sensitive personal data |
| Confidential | Strict need-to-know scope; significant disclosure impact | Unpublished commercial plans, incident reports with sensitive details |
| Strictly Restricted | Very narrow scope requiring strong controls | Secret keys, high-privilege credentials |

This is not a mandatory classification scheme for every organization. Actual decisions must be based on content, purpose, consequences, and approved policy.

Do not automatically place all emails, source code, personnel lists, or meeting documents into the internal tier. Each group may contain data requiring higher protection.

### 2.3. Classification considers more than theft-by-reading impact

Internal data is often identified first through disclosure restrictions, but integrity and availability also matter.

For instance, an operations runbook containing no secrets may be classified internal regarding disclosure scope. However, if altered erroneously, it could cause operators to run disruptive procedures. That document requires stronger modification controls than an ordinary meeting schedule.

Record separately:

- Impact when unauthorized parties read the content.
- Impact when content or versions are modified without authorization.
- Impact when authorized parties cannot find or access the information in time.

A single "INTERNAL" label must not erase these distinctions.

## 3. Identifying data appropriate for the internal tier

### 3.1. Classification questions

When onboarding a dataset or document, the owner must answer:

1. What activity does the data support?
2. Which parties need to use it, and with what actions?
3. Has the content been approved for broad public release?
4. Does it contain credentials, personal data, security details, or trade secrets?
5. If an outsider obtains it, what are the specific consequences?
6. If it is altered or becomes unavailable, which processes are affected?
7. Does the data originate from higher-classified documents?
8. When parts are combined, is the aggregated information more sensitive than each part?

Select the internal tier only when there is sufficient basis that it fits. If content or impact is unclear, record a pending-verification state and restrict handling per a defined interim policy; never treat unlabeled data as internal by default.

### 3.2. Examples and cases requiring re-evaluation

| Content | When can it be internal? | What can change the classification? |
| --- | --- | --- |
| Room booking system guide | Describes routine operations only | Includes shared accounts, access codes, or unnecessary employee data |
| Maintenance schedule | States only times and support channels | Adds vulnerability details or plans to disable controls |
| Coordination meeting minutes | Contains routine task assignments only | Includes personnel evaluations, sensitive transactions, or incidents |
| Internal report template | Uses dummy data or low-sensitivity info | Inserts real data with a narrower usage scope |
| Request handling guide | Describes process without customer data | Attaches real records, screenshots, or logs with private data |
| Tool usage statistics | Granularity and recipient group evaluated | Capable of inferring individual behavior or unpublished plans |

A filename is only a hint. A file named `huong-dan-noi-bo.pdf` can still contain content unsuitable for the internal tier.

### 3.3. Data owners and administrators have different roles

**Data owners** are responsible for purpose, classification, authorized audience, and publication decisions. **System administrators** implement access controls, storage, logging, and recovery according to confirmed requirements.

Technical administrative privilege does not automatically equate to permission to use data for arbitrary purposes. Cases where administrators must read content for support require defined scope and audit trails.

Document authors may propose a classification, but decisions to downgrade or publish must follow defined authority.

## 4. A classification record sufficient to derive requirements

A concise yet clear record prevents teams from interpreting the internal label differently.

| Field | Illustrative example | Purpose |
| --- | --- | --- |
| Dataset ID | DATA-INT-01 | Links to risks, requirements, and tests |
| Name and purpose | Learning tool operations guide library | Identifies usage need |
| Owner | Training operations team | Identifies who approves scope and changes |
| Classification level | INTERNAL | Selects baseline handling rules |
| Content scope | Operational guides; excludes keys, passwords, and learner records | Prevents out-of-scope data from entering the same tier |
| Reader audience | Active members of operations collaborator group | Defines authorized user set |
| Editor audience | Designated editorial group | Separates read and modification rights |
| Approver audience | Owner or delegated authority | Controls content with business impact |
| External sharing | Disabled in normal flows | Defines behavior to reject |
| Processing systems | Document portal, file store, search index | Covers locations where content is stored and served |
| Integrity impact | High for critical operational runbooks | Selects versioning and approval requirements |
| Recovery targets | Per confirmed targets for the document service | Ties data to availability needs |
| Retention policy | By document type and version | Defines when to keep, archive, or delete |
| Review triggers | Changes in content, recipient group, or usage purpose | Triggers reassessment |

Retention period is not automatically derived from the internal label. An active guide and an obsolete announcement may share the same classification level yet require different retention durations.

A label and access scope can be represented via metadata as follows:

```json
{
  "datasetId": "DATA-INT-01",
  "classification": "INTERNAL",
  "ownerGroup": "training-operations",
  "readerGroups": ["operations-collaborators"],
  "editorGroups": ["guide-editors"],
  "externalSharing": false,
  "retentionPolicyId": "INTERNAL-GUIDE-V1"
}
```

This is an example of policy metadata. The label does not prevent access on its own. The system must authenticate users, retrieve permission groups from a trusted source, and enforce authorization at the point content is served. Never trust browser-supplied fields to make authorization decisions.

## 5. Handling rules across the data lifecycle

### 5.1. Creation and ingestion

Creators must select data type, owner, and usage scope. If a document is copied from a higher-classified source, do not automatically downgrade it simply because it was moved to an internal folder.

For externally imported data, identify origin and usage rights before re-sharing. If classification metadata is missing, the system must have a clear handling flow: for instance, storing in a staging area accessible only to the uploader and designated classifiers.

A default value can assist workflow, but does not replace content evaluation.

### 5.2. Storage and access

Internal data should reside in systems where the organization can manage identity, access rights, and lifecycle. Requirements may include:

- Block anonymous access on APIs, file stores, and download paths.
- Authorize by group and action; restrict edit, delete, and export permissions.
- Protect data in transit and at rest according to approved policy.
- Manage keys and secrets separately from document content.
- Control backups, temporary files, previews, and search indexes.

Encryption does not replace authorization. Unauthorized users must still be denied even when data resides on an encrypted disk.

### 5.3. Sharing and collaboration

A sharing request must specify recipient, purpose, data scope, and expiration if needed. Authorized external collaborators may exist, but they need identities and permissions compliant with policy; a partner email address does not grant access automatically.

Before enabling a new sharing path, decide:

- Are copies allowed to be sent, or only access via the document portal?
- Do recipients have download or bulk export rights?
- Does the link re-verify identity and permissions on every use?
- When permissions are revoked, how are links, sessions, and system-controlled caches handled?
- Is there a trail of who granted access and which data was shared?

Once a user has downloaded a copy to a device, the source system generally cannot guarantee revocation of that copy merely by deleting server permissions. Requirements must accurately state the scope of control and consider download restrictions when risk warrants it.

### 5.4. Use in external tools

Data can leave the system through routine actions: sending email, pasting into support tools, attaching to support tickets, uploading to AI tools, or syncing to personal apps.

For each tool, determine:

- Is the tool approved to process this data tier?
- Who can access the data after submission?
- How is the data retained and deleted?
- Are additional copies, indexes, or data for other purposes created?
- Does the owner authorize that scope of use?

Do not infer a tool is approved merely because users can sign in with a corporate account.

### 5.5. Retention, deletion, and recovery

Retention requirements must align with document type, purpose, and version. Deletion must consider primary content, attachments, previews, indexes, and system-managed copies.

Backups may have separate expiration schedules. Do not claim instant deletion from all backups if the system does not support it. Instead, specify access restrictions, expiration timing, and how deleted data is handled if an older backup is restored.

Recovery must reapply current permissions. Do not allow restoring an old version to resurrect terminated accounts, revoked links, or removed permissions.

## 6. Places commonly overlooked

### 6.1. Search, titles, and previews

Full content is not the only thing with value. Titles, snippets, filenames, result lists, and total document counts can also disclose information.

If someone lacks permission to read a document, requirements must define whether they may know the document exists. In the example library, out-of-scope users must not see the title or snippet of that document.

Hiding results in the UI is insufficient. Search APIs, preview APIs, and file download paths must enforce the exact same policy.

### 6.2. Caches and temporary copies

A document protected at the origin server can still be served erroneously via a shared cache. Identify which caches may hold content, keys distinguishing access permissions, and how entries expire or invalidate when permissions change.

Do not use filename alone as a cache key if multiple users have different permissions for the same path. Cache policies must align with authorization checks and set revocation targets.

### 6.3. Exports and aggregated data

An export is a new data object requiring control. An export file containing many internal documents can carry higher impact than each individual document.

Appropriate rules include:

- Preserve classification and usage restrictions matching the source content.
- When mixing tiers, protect by default at the highest required tier of included items, unless an approved assessment and sensitivity-reduction process has occurred.
- Re-evaluate when aggregation increases inference potential or blast radius.
- Authorize bulk export operations separately if consequences differ from reading single documents.

Removing a label from a file does not make the content public. Conversely, removing just a few fields does not prove an aggregate is safe to publish.

### 6.4. Logs and monitoring data

Logs can inadvertently become copies of internal data. Do not log full document contents, queries, sensitive titles, or parameters containing tokens by default.

Prefer document IDs, event IDs, identities, actions, and results sufficient for investigation. If extra fields must be logged, define the purpose, access scope, and retention period.

## 7. End-to-end example: training operations document portal

### 7.1. Context and assumptions

A learning platform operates a document portal serving employees and authorized operations collaborators. The portal holds tool usage guides, routine operational assignments, and maintenance schedules. This content is not approved for publication.

The organization defines:

- Data ID: **DATA-INT-01**.
- Classification: **INTERNAL**.
- Permitted readers: active members of the corresponding operations group.
- Permitted editors: designated editors.
- Critical operational guides require an approver before taking effect.
- Keys, passwords, learner records, and sensitive incident reports are outside this dataset's scope.
- The system does not enable anonymous or external sharing in routine flows.

Illustrative thresholds confirmed for this scenario:

| Item | Illustrative target |
| --- | --- |
| Permission revocation | Within 15 minutes of the change taking effect in the designated identity and authorization source |
| Audit event delivery to central store | Within 5 minutes after the operation |
| Data recovery | RPO no greater than 24 hours |
| Document service recovery | RTO no greater than 4 hours in the defined drill scenario |

**RPO** expresses the target for the time window of data that could be lost prior to an incident. **RTO** expresses the target duration to restore service between agreed start and end milestones. These are distinct targets, not commitments automatically implied by enabling backups.

### 7.2. Related architecture

```mermaid
flowchart LR
    U[User] --> P[Document portal]
    P --> I[Identity service]
    P --> A[Document API]
    A --> Z[Authorization check]
    A --> D[Content and version store]
    A --> S[Search and preview]
    A --> E[Document exporter]
    A --> L[Audit store]
    D --> B[Backup]
    B --> R[Recovery environment]
    R --> Z
```

In this architecture, content, search, export, and recovery must all share the same meaning of classification and permissions. Direct file download paths must also be controlled, even if the diagram does not draw every endpoint.

## 8. Linking to the threat model

Risks must be stated with concrete actions and consequences:

| ID | Threat scenario | Consequence |
| --- | --- | --- |
| R-INT-01 | Outsider obtains a link and calls the API or file store directly | Reads documents not approved for publication |
| R-INT-02 | Employee uses another group's document ID to access content | Exceeds assigned job scope |
| R-INT-03 | User with revoked permissions continues using old sessions or system caches | Access persists after permissions expire |
| R-INT-04 | Read-only user edits guides or publishes an unapproved version | Incorrect content is used in operations |
| R-INT-05 | Search or preview components fail to enforce authorization like the main API | Leaks content via titles, snippets, or preview images |
| R-INT-06 | Export function allows bundling data outside the caller's permission scope | Exposes many documents in a single operation |
| R-INT-07 | Permission changes lack evidence or logs contain full content | Hard to investigate or creates additional data-leak locations |
| R-INT-08 | Restoring an old backup restores revoked permissions | Re-opens access outside current scope |
| R-INT-09 | Data needing higher protection is stored under the internal label | Applies weaker controls than required |

The internal label is an input for setting rules. Risk depends on access paths, actions, and enforcement capability in the actual architecture.

## 9. Specifying testable security requirements

### 9.1. Requirement template

A requirement should contain:

> For [data scope], [component or actor] must [behavior] when [condition], achieving [outcome or threshold]. Verify via [test] and retain [evidence].

Add requirement ID, rationale, related risks, implementing team, and acceptance owner.

"Only internal people can view" is insufficiently clear because it does not define valid identities, permission groups, access paths, or revocation latency.

### 9.2. SEC-INT-01 — Authentication and read permissions

Every request to read DATA-INT-01 via UI, API, search, preview, export, or file download must carry an authenticated identity and valid read permission for the target document. Permission groups must come from an authoritative source; the system must not use client-supplied labels or group lists as authorization evidence.

- Risks: R-INT-01, R-INT-02, R-INT-05.
- Implementation: identity service, authorization layer, and all content-serving endpoints.
- Testing: unauthenticated users, users from other groups, and users spoofing group fields in requests must receive no protected content, titles, or snippets.
- Positive testing: authorized readers receive the correct document without being granted extra edit permissions.
- Evidence: role matrix, identity integration configuration, and test results across every access path.

Authentication policy must additionally specify MFA conditions if applicable, session lifetime, and account status checks. These conditions must be decided explicitly from context, not inferred solely from the word "internal."

### 9.3. SEC-INT-02 — Time-bounded permission revocation

After a person is removed from a DATA-INT-01 reader group at the designated identity and authorization source, all system-managed access paths must stop serving data to that person within at most 15 minutes.

The requirement covers active sessions, valid tokens, permission caches, search, previews, exports, and download links. If an export job is in progress, the system must re-check permissions before delivering the result.

- Risk: R-INT-03.
- Implementation: current authorization check mechanism, session management, caches, and link issuance.
- Testing: log in, access successfully, record revocation timestamp at the authoritative source, then retry across all access paths using the old session.
- Pass criteria: no path serves data after the 15-minute limit.
- Evidence: timestamps, access results, and relevant lifetime configurations.

A 15-minute token lifetime alone does not prove compliance. Synchronization lag, caching, and per-component permission checks must all be accounted for. This requirement does not promise deletion of files a user already downloaded before revocation.

### 9.4. SEC-INT-03 — Preventing unintended publication and out-of-scope sharing

DATA-INT-01 must not be served via anonymous access, public file buckets, or links relying solely on URL possession. In normal workflows, users must not grant permissions to identities outside the approved audience set.

- Risks: R-INT-01, R-INT-06.
- Implementation: sharing policy, file store, export API, and download mechanism.
- Testing: copy URL into an unauthorized session; call download path directly; attempt to grant permission to an out-of-scope identity.
- Pass criteria: data cannot be read and unauthorized permission grants are rejected.
- Evidence: sharing policy, store configuration, and test results.
- If out-of-scope sharing is needed, it must go through an exception workflow or generate an approved public release; never change labels unilaterally to bypass controls.

### 9.5. SEC-INT-04 — Protecting data at rest and in transit

Primary content, attachments, exports, and backups of DATA-INT-01 must be stored in approved systems with encryption enabled per organizational cryptographic policy. In-scope data transmission connections must be protected under the same policy and properly authenticate the receiving endpoint.

- Risk: data exposure from storage media or transmission paths.
- Implementation: storage configuration, connections, certificates, and key management.
- Testing: verify encryption state of every storage location; test access paths failing transport policy; verify applications reject invalid endpoints.
- Evidence: inventory of storage locations, effective configuration, and test results.
- A screenshot of an "encryption enabled" toggle on the primary store is insufficient if exports or backups sit outside the verification scope.

### 9.6. SEC-INT-05 — Controlling edits and version publication

Only designated editors may modify DATA-INT-01. For documents marked as requiring approval, edits must not become the active effective version prior to an approval decision by an authorized role. Every version must record an identifier, actor, and modification timestamp.

- Risk: R-INT-04.
- Implementation: content-editing API, version store, and approval workflow.
- Testing: read-only user attempts edit; editor attempts to make an approval-required draft effective without approval.
- Pass criteria: such operations are rejected; valid versions remain accessible per permissions.
- Evidence: version history, approval decisions, and permission test results.
- The organization must define when an approver distinct from the editor is required if risk demands separation of duties.

### 9.7. SEC-INT-06 — Adequate auditing with log data minimization

Create, edit, delete, export, classification-change, and permission-change operations on DATA-INT-01 must produce audit events containing identity, document ID or export job, action, timestamp, and result. Events must reach the central audit store within at most 5 minutes.

Do not record full content, tokens, or secrets in audit events. Document editors must not be able to alter or delete collected logs. When events cannot be forwarded, appropriate buffering and alerting mechanisms must be specified.

- Risk: R-INT-07.
- Implementation: event sources, forwarders, and audit store.
- Testing: execute allowed and denied operations; reconcile events, measure latency, and attempt to modify logs using an editor account.
- Log data check: use synthetic content containing marker strings to confirm document content is not copied into disallowed fields.
- Evidence: sanitized event samples, latency measurements, and log store access policies.

For document read events, the organization must explicitly define the logging granularity needed based on risk and operational capacity. Do not log every read payload or query by default simply because data is labeled internal.

### 9.8. SEC-INT-07 — Recovery with accurate data and permissions

In the agreed drill scenario, DATA-INT-01 must be recovered with an RPO of at most 24 hours and the document service must achieve an RTO of at most 4 hours. In the example, RTO is measured from incident declaration until authorized users can read verified recovered versions and current access permissions are enforced.

Before reopening the service, permissions must be reconciled against the current source and deleted or re-restricted documents must be processed. Do not apply permissions stored inside backups as-is if they have changed.

- Risk: R-INT-08 and loss of document availability.
- Implementation: backups, recovery environment, permission synchronization, and service-reopening procedures.
- Testing: create timestamped sample documents; change permissions and delete a document per procedure; restore from a backup taken before those changes.
- Pass criteria: data loss window and recovery time are within limits; revoked accounts cannot read; deleted documents are handled per rule before serving.
- Evidence: drill report, timestamps, content check results, and post-recovery permission matrix.

### 9.9. SEC-INT-08 — Controlling reclassification and creating public versions

Any change reducing protection or expanding the audience of DATA-INT-01 requires a decision from the owner or delegated role, recording the reviewed version and rationale. Public versions must be generated through a publication approval workflow with content checks and a separately managed distribution point.

- Risk: R-INT-09 and unauthorized publication.
- Implementation: metadata management, approval workflow, and release point.
- Testing: unauthorized user attempts downgrade; authorized user attempts publication without meeting approval conditions.
- Pass criteria: publication cannot occur outside the workflow; valid decisions bind to the exact version.
- Evidence: tier-change events, approval records, and published versions.

## 10. Requirements traceability matrix

A traceability matrix prevents a requirement from becoming detached from its rationale and enforcement location.

| Requirement | Primary risks | Architectural points | Acceptance evidence |
| --- | --- | --- | --- |
| SEC-INT-01 | R-INT-01, R-INT-02, R-INT-05 | Identity, authorization checks, data-serving APIs | Permission test matrix by role, document, and access path |
| SEC-INT-02 | R-INT-03 | Sessions, permission caches, links, export jobs | End-to-end revocation measurements within 15 minutes |
| SEC-INT-03 | R-INT-01, R-INT-06 | Sharing, file store, download, and export | Anonymous access and out-of-scope grants rejected |
| SEC-INT-04 | Storage or transit exposure | Stores, backups, connections, and keys | Effective configuration and invalid-connection tests |
| SEC-INT-05 | R-INT-04 | Version store and approval workflow | Readers cannot edit; unapproved versions are not active |
| SEC-INT-06 | R-INT-07 | Audit collection and storage | Events have required fields, meet latency, exclude out-of-scope content |
| SEC-INT-07 | R-INT-08, data loss | Backups and recovery environment | Drill meets RPO/RTO and enforces current permissions |
| SEC-INT-08 | R-INT-09 | Classification and publication | Decisions bound to versions; unauthorized downgrades rejected |

Depending on the system, a requirement may be split into smaller requirements for different teams. When splitting, end-to-end pass criteria—such as revocation time across all read paths—must be preserved.

## 11. Testing by subject and access path

Do not test only the visible buttons in the UI. A minimal test matrix for the example could look like this:

| Subject | Read assigned document | Read out-of-scope document | Edit content | Change permissions |
| --- | --- | --- | --- | --- |
| Unauthenticated | Deny | Deny | Deny | Deny |
| Authorized group reader | Allow | Deny | Deny | Deny |
| Designated editor | Per granted scope | Deny unless granted | Allow within scope | Deny without separate role |
| Revoked user | Deny after revocation window | Deny | Deny | Deny |
| Owner or permission manager | Per granted scope | Per granted scope | Per separate permission | Allow within authority |

Apply this matrix to:

- Detail pages and read APIs.
- Attachments and direct download paths.
- Search results, snippets, and previews.
- Export functions and result download links.
- Old sessions after permission changes.
- Post-recovery environments.

Tests must use synthetic data and cover both valid and invalid operations. Denied results must be checked for both response behavior and absence of content leakage via secondary fields.

## 12. Maintaining classification across the development lifecycle

### 12.1. During design

Identify storage locations, transformation points, recipients, and export paths. Choose an architecture capable of consistent authorization checks, synchronized revocation, and policy reapplication during recovery.

If the system generates download links without checking identity, resolve that mismatch while designing sharing requirements.

### 12.2. During implementation

Link requirement IDs to data-serving features. Adding an endpoint, search index, cache, or export tool must be treated as a change to the access surface.

Classification metadata must be protected against unauthorized modification. Do not merely display the label in the UI while allowing the API to ignore it.

### 12.3. During operations

Review whenever changes occur in:

- Content or data sources.
- Owners and recipient groups.
- Integrations with new services or tools.
- Download, export, or sharing permissions.
- Usage purpose and aggregation level.
- Incident investigation findings showing information is more sensitive than expected.

There must be a process to handle mislabeled documents: restrict sharing, re-evaluate, update permissions, handle copies within managed scope, and record the decision.

### 12.4. Controlled exceptions

An exception must specify the data, recipients, reason, risk, compensating controls, approver, and expiration date. Upon expiration, a renewal or revocation decision is required.

An exception for one group of documents does not automatically extend to the entire internal repository. Classification labels and decision evidence must continue to be retained for traceability.

## 13. Common mistakes

| Mistake | Resulting problem | Fix |
| --- | --- | --- |
| Equating "logged in" with "allowed to read" | Employees view data outside their duties | Check permissions per document and action |
| Treating everything on the corporate network as safely internal | Ignores compromised identities and untrusted devices | Authenticate and authorize at the data-serving point |
| Defaulting all non-public data to internal | Sensitive information receives weaker protection than needed | Assess content and impact before assigning a tier |
| Protecting only the primary file | Search, preview, export, or cache leaks data | Inspect all copies and access paths |
| Using hard-to-guess paths instead of permissions | Anyone receiving the URL can read | Verify identity and permissions when serving data |
| Assuming encryption solves authorization | Sessions with wrong scope can still read | Test encryption and permissions separately |
| Deleting permissions while forgetting old sessions and links | Revocation is ineffective end-to-end | Measure timing across all access paths |
| Logging full content for easier debugging | Creates an uncontrolled secondary data store | Log only fields with clear purpose and scope |
| Restoring old permissions as-is | Re-grants access to people no longer authorized | Reconcile current permissions before reopening service |
| Changing label to public for quick sending | Bypasses evaluation and publication authority | Use the publication workflow bound to the proper version |

## 14. Practice exercise

A team has 200 work guides. All of them are placed in a folder named "Internal." Inside are tool guides, shift schedules, error screenshots, and incident handling documents. A new feature allows exporting the entire folder as a compressed archive.

Complete the following:

1. Select what information is needed before concluding the entire folder belongs to the internal tier.
2. Identify documents that may need higher protection and explain using consequences.
3. Create a record for the routine guides group, clearly stating owner and reader audience.
4. Write a requirement preventing exports from including documents outside the caller's permissions.
5. Write a permission revocation requirement covering old sessions and pending export downloads.
6. Write an audit requirement that does not copy document content into logs.
7. Design a test for restoring from an old backup without re-granting revoked permissions.
8. Describe the conditions for creating a public version from an internal guide.

Self-check with these questions:

- Does each requirement clearly state data, actor, and action?
- Are measurement thresholds confirmed decisions or assumptions awaiting clarification?
- Do tests call APIs and direct download paths?
- Were edit, export, and sharing rights checked in addition to read rights?
- Does it distinguish system-managed copies from copies already downloaded to devices?
- Can evidence be tied to the exact data and policy version?

## 15. Key takeaways

Internal data serves a defined usage scope and has not been approved for broad public release. An internal label must be accompanied by an owner, authorized audience, permitted actions, and lifecycle rules.

Security requirements must cover primary content, metadata, search, exports, caches, logs, and backups. The value of classification is realized when developers can implement controls, testers can verify behavior, and operations can maintain accurate permissions and data across changes or incidents.
