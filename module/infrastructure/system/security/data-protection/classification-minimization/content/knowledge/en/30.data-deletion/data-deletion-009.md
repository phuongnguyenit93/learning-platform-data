# Delete export

In the **Data deletion** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Delete export** is the process of **ceasing to provide and handling the deletion of exported data artifacts** (*export artifacts*), along with copies and derived data within governance scope, when they are no longer permitted or no longer needed for the approved purpose. An export can be CSV, XLSX, PDF, JSON, compressed archives, document bundles, images, files downloaded from BI, files placed in object storage, email attachments, data transferred to partners, or query results saved as downloads. **Deleting an export does not automatically delete source data**; conversely, deleting a source record does not automatically delete files that were previously sent out.

An obvious example: the delivery support team generates a CSV containing customer names, phone numbers, and addresses to handle an incident. The task ends, yet the file still remains on laptops, cloud drives, share links, email attachments, and partner copies. If the application only deletes rows in the orders table or simply hides the Download button, **these exported copies can still exist**. The Delete export process must identify subjects and recipients, download/share status, retention or deletion basis, execution authority, controllable copies, and actual received evidence.

This content ties directly to the module description: inventorying and classifying data, minimizing collection and sharing, masking/redaction, retention and deletion, and protecting logs, copies, and test data across the entire lifecycle. **There is no single retention period, deletion technology, or legal obligation common to all systems.** The policies, thresholds, roles, and examples below are for learning purposes; retention periods and processing grounds must be approved by the data owner and authorized authorities according to the real context.

> **Principle:** An export is **a data asset with its own lifecycle**. Before exporting, you must know *who, why, which fields, which records, which channels, which recipients, and until when to retain*; when deleting, you must know *whose access has been terminated, where copies were deleted, what copies remain, and what evidence/limitations apply*. Never claim "completely deleted" just because a file disappeared from a list or a link was revoked.

## 1. Learning objectives

After this lesson, learners can:

1. Explain **Delete export** and distinguish it from **delete source record, revoke link, expire signed URL, hide UI, delete object, delete version, purge cache, redact file**.
2. Identify types of exports created from APIs, BI, data warehouses, logs, reports, email, cloud storage, partners, and AI.
3. Design an **export registry** containing owner, business purpose, record/field scope, classification, recipients, lineage, timestamps, expiration, and deletion state.
4. Identify **triggers** for export deletion based on task closure, retention expiry, access revocation, data correction/deletion requests, policy changes, and incidents.
5. Handle justifiable retention exceptions such as **approved retention obligations, legal hold, active dispute**, while avoiding indefinite retention.
6. Design the **revoke → locate copies → evaluate holds → delete eligible copies → verify → record outcomes** flow with clear states.
7. Distinguish **logical deletion, physical erasure, object version deletion, and cryptographic erasure** and the limits of each mechanism.
8. Handle links, CDNs, browser caches, local downloads, email attachments, spreadsheets, shared drives, backups, partner copies, and derived datasets.
9. Protect deletion metadata, logs, and evidence so they do not create additional sensitive copies.
10. Build pseudocode, YAML policies, SQL, and Java/Spring Boot for export deletion, idempotency, safe retries, and concurrency.
11. Write tests covering authorization, tenants, retention, versioning, partial failure, pending external confirmation, restore/replay, and audit.
12. Evaluate success by **verified scope**, rather than equating a "Delete" request with deletion everywhere.

## 2. An export is an asset, not just a Download button

An application can generate an export by running a report job, serializing query results, and returning a file to the browser. However, the moment the server creates the file is only the **first step of the lifecycle**:

- The export is created in memory, a temp directory, or object storage.
- The backend writes a job record and issues a download URL or streaming response.
- The browser downloads it to a machine or saves it in download history.
- Users place the file into cloud drive, email/chat, or a BI workspace.
- Partners receive it and may create new copies.
- A scheduler may cache, duplicate, snapshot, or back up the export.
- The file or data is re-imported into another system.
- A link or permission may outlive the purpose.

**Governance boundaries change at every step.** The system that generated the export can delete the original object and revoke its own link, but it usually cannot automatically delete copies a user saved on an unmanaged device or copies created by a partner.

### 2.1. Need to inventory output types

| Export type | Where it commonly appears | Risk |
|---|---|---|
| CSV/TSV | Browser Downloads, object storage, cloud drive | Opened by many tools; easy to copy |
| XLSX | Devices, mailbox, shared folder, BI | Hidden worksheets, formulas, cached values |
| PDF | Download, email, print, case system | Text layer, metadata, attachments, version history |
| JSON/JSONL | API client, job artifact, data lake | Raw fields/nested objects, logging |
| ZIP/archive | Bundled archives, partner transfer | Multi-file data, encrypted/uninspectable |
| Query snapshot | BI warehouse, temp table/materialized view | Queried and re-copied without looking like a file |
| Image/screenshot | Chat, support tickets, session replay | Contains displayed data |
| Message/attachment export | Email, chat, ticket | Recipients can forward |
| ML/AI export | Prompt/context snapshot, dataset, vector index | Separate recipient/provider and retention |
| Log/debug export | Incident ticket, CI artifact | Secrets and personal data outside purpose |

### 2.2. Exports may contain non-displayed data

A UI table may display only a masked phone number, yet the grid library's Export button may pull the raw row model. Therefore, **deleting exports does not replace preventing unnecessary export creation at the source**. Someone granted only VIEW_MASKED does not automatically have EXPORT_RAW permission.

### 2.3. A reused export is a new copy

A CSV that is downloaded and then imported into another spreadsheet or uploaded to SaaS creates a new lineage branch. When handling deletion, management scope and permissions related to that branch must be examined.

## 3. How does Delete export differ from other actions?

| Action | What it actually does | What it does not prove |
|---|---|---|
| **Hide Download button** | No longer shows UI action | Old object/URL has been disabled |
| **Revoke share ACL** | Recipients may no longer open the link | Downloaded copies have been deleted |
| **Expire signed URL** | Access token expires per mechanism | No other file copies remain |
| **Delete export job row** | Removes job metadata from table | Blob or file has been deleted |
| **Delete current object** | Deletes the currently pointed version | Previous versions/replicas have been deleted |
| **Delete all eligible versions** | Processes permitted versions | Backups/caches/recipient copies are gone |
| **Purge CDN/cache** | Clears cache within supported scope | Browser/local/offline copies are gone |
| **Delete local file** | Deletes on a controllable device | Other copies exist or physical recovery is impossible |
| **Delete source data** | Processes data at the source | Previously created exports have been recalled |
| **Redact exported document** | Creates a data-reduced copy for release | Original export is gone |
| **Crypto-erasure** | Destroys keys to make ciphertext unreadable under defined conditions | No plaintext/key backup/copies exist |
| **Delete export end-to-end** | Orchestrates deletion and reconciles copies in scope | Absolutely every viewed/downloaded copy was deleted |

### 3.1. Unlink is not secure erase by default

Deleting a path or database reference may make a file inaccessible via the old path, but bytes, backups, version history, or blocks may remain. The level of proof depends on platform, storage semantics, applicable requirements, and verification conditions.

### 3.2. Blocking access is a separate step

When there is a valid deletion request or incident, it is often necessary to **block new download creation and revoke permissions** as early as appropriate, before the job deletes copies. This reduces ongoing exposure but is not enough to report disposed.

### 3.3. Do not delete source data just because an export expired

A CSV report may expire in retention while the source transaction still has other retention obligations. Deleting an export by TTL does not automatically grant permission to delete source tables.

## 4. Export state machine from creation to disposition

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Generating: actor/purpose/scope verified
    Generating --> Ready: payload + manifest verified
    Generating --> Failed: generation failure
    Ready --> Shared: approved delivery
    Ready --> Expired: export TTL reached
    Shared --> Expired: sharing purpose ended
    Shared --> RevocationPending: revoke or incident
    Expired --> RevocationPending: scheduled cleanup
    RevocationPending --> CopiesDiscovered: revoke grants and enumerate
    CopiesDiscovered --> HoldReview: evaluate retention/hold
    HoldReview --> DeletionPending: eligible copies
    HoldReview --> Held: approved scoped hold
    Held --> HoldReview: hold released / reevaluate
    DeletionPending --> VerifyDeletion: execute idempotently
    VerifyDeletion --> PartiallyDeleted: some copies unconfirmed
    PartiallyDeleted --> DeletionPending: retry / follow up
    VerifyDeletion --> Disposed: all in-scope deletions verified
    Disposed --> [*]
~~~

### 4.1. States that must be distinguished

- **Expired**: reached expiration per policy, deletion not yet proven.
- **AccessRevoked**: prevented access through controlled channels, file not yet deleted.
- **DeletionPending**: job accepted and not yet completed.
- **Held**: part or all of the export has retention grounds per case/record scope.
- **PartiallyDeleted**: some copies deleted, some pending/unverified.
- **DisposedWithinVerifiedScope**: identified copies within controlled scope have been processed and verified per policy.
- **UnknownExternalCopies**: copies may remain outside governance; must not be recorded as 0 copies.

### 4.2. Do not delete metadata before completion

If the registry row is deleted early, the service may lose the record of copies, recipients, object versions, and evidence state. Post-deletion metadata still requires minimization and separate retention, but **coordination traces should not be destroyed mid-job**.

### 4.3. The state machine needs idempotency

A delete job can retry after a timeout. Deletion requests for the same object/version must be safe to re-run and must not turn a network error into "deleted" when the API response is unclear.

## 5. Export inventory and data map

To delete, you must first know **which exports may exist and where**. An export inventory is not merely a list of filenames.

### 5.1. Minimum metadata

- Linkable `exportRef` and `sourceAssetRef`.
- Source dataset/schema/version and query/report version.
- Creator, approved purpose, `job`/`approvalRef`.
- Record/field scope or reference to an approved manifest.
- Classification level, compartments, obligation tags.
- Target storage, `objectRef`/version, region/tier.
- Recipients or recipient boundary, `shareRef`/`linkRef`.
- Creation, release, download, and purpose/TTL expiration timestamps.
- Retention rule/clock and legal hold refs.
- Encryption/key policy and deletion method if required.
- Manageable copies: caches, derivatives, replicas, temp, exported BI tables.
- Deletion state, actual outcome, verification evidence, and limitations.

### 5.2. Do not put raw phone/email in filenames or general metadata

A file like `export-0901234567-customer.csv` puts personal data into logs, object listings, and tickets. Use an opaque `exportRef`, scoped `recordRef`, and a protected mapping table.

### 5.3. Copy list must be classified by controllability

| Group | Example | Typical capability |
|---|---|---|
| **Owned/managed** | Application's export blob and staging | Can revoke/delete/verify directly |
| **Managed but separate** | Corporate cloud drive, managed endpoint, BI | Needs connector/owner team and evidence |
| **Recipient-controlled** | Partner SaaS, recipient mailbox | Needs request/confirmation via workflow |
| **Unknown/unmanaged** | File downloaded to personal device, forwarded copies | Hard to verify; report limitation, do not promise deletion |
| **Backup/immutable** | Snapshot or backup rotation | Handled by version/rotation/hold policy |

### 5.4. Export count alone is insufficient

One export can contain millions of records; a small file count does not mean low risk. Conversely, hundreds of exports containing only aggregated metrics have a different risk profile. The registry needs enough metadata for impact and disposal scope without re-collecting raw values.

## 6. Export lineage: the copy graph model

A flow may look like this:

~~~mermaid
flowchart TD
    A["Source orders / governed fields"] --> B["Approved export job"]
    B --> C["Staging artifact"]
    C --> D["Primary export blob"]
    D --> E["Signed link / share grant"]
    D --> F["CDN/cache copy"]
    E --> G["Managed browser download"]
    G --> H["Local managed device"]
    H --> I["Corporate cloud drive"]
    I --> J["Email attachment"]
    J --> K["External recipient / partner"]
    I --> L["Spreadsheet derived report"]
    D --> M["Backup / replicas"]
    L --> N["BI snapshot / analytics"]
    B --> O["Job audit and manifest"]
~~~

### 6.1. An edge is a contextual action

Record data source, destination, timestamp, actor/recipient, action, representation (raw/masked/aggregate), approval, and appropriate retention boundary. It is not necessary to store every screen-view action if it does not serve the purpose, but **distribution/copy creation** should have a trace where feasible.

### 6.2. Lineage can never be 100% complete

Someone can copy using an external device or send a file outside managed channels. The registry is **a model of known/observed and verifiable copies**, not a claim over every copy in the world.

### 6.3. Aggregated outputs still need review

A derived report or pseudonymous data is not Public by default. Linkability, small-group inference, or hidden identifiers in metadata may still remain.

### 6.4. Delete along the graph in order

When there is a deletion request, managed downstream copies must be identified, hold/retention checked per branch, execution results marked per `copyRef`, and unauthorized branches must not be accidentally deleted.

## 7. Principles to reduce risk right at export creation

**The best Delete export is restricting the creation of unnecessary exports.**

### 7.1. Field-level projection

Do not use `SELECT *` or serialize the full entity for a report that only needs order counts. Enforce a DTO/file schema allowlist per actor, purpose, record scope, and recipient.

### 7.2. Choose the right representation

- If only confirming the last digits of a phone number: export masked, if policy allows.
- If only analyzing trends: aggregated metrics after inference review.
- If a field is not needed: omit.
- If raw is needed for a valid task: grant a separate `EXPORT_RAW` action with scope and TTL.
- If a secret/credential is not permitted to be exported: deny, do not merely mask via CSS.

### 7.3. Default expiry and access control

An export should have an approved deadline/retention rule from creation. If policy has not defined one, do not auto-create indefinite raw exports. Links are scoped and exist for the minimum duration needed by the workflow.

### 7.4. Do not pre-generate full exports for every user

A dashboard that only needs to show 20 rows should not automatically materialize an entire raw CSV on every page load. Exports require a separate authorized action and purpose.

### 7.5. Do not treat a masked CSV as anonymous

Data with `orderRef`, last-four phone digits, or time/region combinations can still be linkable; classification and retention are needed for outputs.

## 8. Export classification and post-transformation labels

An export carries the data label from the source or is re-evaluated by the data owner based on transformation and recipient.

### 8.1. Export C/I/A

| Dimension | Question | Decision to consider |
|---|---|---|
| Confidentiality | If the file leaks to unauthorized people, what is the impact? | Encryption, access, scope, deletion |
| Integrity | Could the file be tampered with or miss rows/columns? | Checksums, manifest, version |
| Availability | Is retention mandatory for reconciliation or investigation? | Retention/hold, recovery |
| Obligation | Are there purpose/partner/obligation limits on retention/sharing? | Recipient, deadline, evidence |

### 8.2. Exports can be more sensitive due to aggregation

A raw order view with few fields can be joined into deep identifying data. A table aggregated by small groups may expose information even if individual rows lack direct identifiers. Conduct an inference review before assessing the output label.

### 8.3. Labels are lost when changing formats

CSV downloads typically do not preserve DB custom labels; PDF/ZIP can also strip metadata. The export registry must bind classification in **managed metadata/catalog** and policy enforcement, rather than expecting file contents to safely carry labels themselves.

### 8.4. Unknown label is a condition requiring handling

Do not auto-assign Public to unlabeled files. Evaluate the source, detector, data owner, or apply a conservative baseline per policy.

## 9. Triggers initiating Delete export

An export may need deletion due to various triggers:

| Trigger | Example | What to examine |
|---|---|---|
| **TTL/retention expiry** | Temporary download expires | Policy time, hold |
| **Purpose completed** | Ticket/transaction/reconciliation closes | Does any record family still require retention? |
| **Valid user request** | Request to delete data copy | Identity, scope, exceptions |
| **Access revoked** | Employee changes team, partner contract ends | Revoke link, review copies |
| **Correction** | File contains wrong address/figures | Recall old version, handle replacement |
| **Label raised** | Output is now assessed as Restricted | Narrow permissions, locate copies |
| **Policy change** | Exporting raw new fields is prohibited | Revoke old artifacts, update process |
| **Incident** | Public link leaked | Contain fast, assess exposure |
| **Project closure** | Workspace no longer has a purpose | Disposition by asset type |
| **Retention reconciliation** | Ownerless artifacts discovered | Review and disposition |
| **Provider/offboarding** | Vendor finishes assignment | Confirm deletion/return per agreement |

### 9.1. A trigger does not replace a decision

An employee leaving does not automatically authorize the system to delete evidence under hold. A user clicking Delete also cannot delete a record with valid retention obligations without following workflow.

### 9.2. Trigger events must have a trusted source

A client request containing user-supplied `expiresAt` or `reasonCode` does not establish deletion grounds. The backend must compute from policy, verified workflow, and authority.

### 9.3. TTL has timezone and event semantics

Retention may be counted from export release date, case closure, or delivery completion. Timestamp, timezone, calendar arithmetic, late updates, and policy version must be specified; do not default to `created_at` for every case.

## 10. Retention, legal hold, and conflicts to resolve

**Do not delete an export before verifying whether it falls under a valid retention scope**, and do not retain indefinitely just in case legal requests arise later.

### 10.1. Record families and exports can have different clocks

Source order evidence may still have retention remaining, while a raw CSV downloaded to handle a ticket may expire earlier. **Retention of the source record** and **retention of the export file** must be separated.

### 10.2. Legal holds are scoped

A hold may apply to a specific document set/subject, rather than automatically covering every file and every export in the same tenant. Require `caseRef`, authority, scope, start, review/release, and evidence; a hold does not grant broad read access.

### 10.3. Do not automatically use max(duration)

When multiple obligations or deletion requests conflict, specific evaluation may be needed. Do not use a rule picking the longest duration for all cases while ignoring purpose limitation and scope.

### 10.4. Deletion job encountering a hold

If `copyRef` has an active hold: mark `HELD`, apply restricted permissions, and do not execute destructive delete within the held scope; copies outside the hold are still evaluated/processed separately if valid.

### 10.5. Releasing a hold

When a hold is released, re-evaluate export TTL and remaining obligations. An export whose purpose has expired may need disposition instead of automatically reverting to Active.

## 11. Roles and responsibilities in export deletion

| Actor/role | Responsibility | Not automatically permitted |
|---|---|---|
| Data owner | Approve purpose/retention/scope | Act outside workflow |
| Data steward | Catalog and lineage quality | View raw contents of all exports |
| Export service | Create files per approved request | Export all data via service account |
| Deletion service | Process deletion per policy | Bypass hold or delete out-of-scope assets |
| Security responder | Contain during incidents | Retain forensic copies indefinitely |
| Privacy/Legal reviewer | Evaluate obligations/holds per authority | Grant company-wide read access by default |
| Storage administrator | Manage buckets/versions | Business permission to read all payloads |
| Partner custodian | Handle received copies per obligations | Unilaterally alter source policy |
| Auditor | View appropriate evidence metadata | Download raw exports to "inspect" if unnecessary |

### 11.1. DELETE is a separate action

An actor allowed to view or download a file is not automatically allowed to delete it on behalf of the data owner. Separate VIEW/EXPORT/SHARE/REVOKE/DELETE/OVERRIDE_HOLD and audit each separately.

### 11.2. Multi-tenant isolation

`DELETE /exports/{ref}` must verify that the export belongs to the authorized tenant/scope, rather than trusting client-supplied path IDs or `tenantId`. Never allow a user in tenant A to delete exports of tenant B.

### 11.3. Do not use admin bypass for speed

A service using storage root privileges to bulk-delete can cause cross-tenant incidents. Scope workload identities tightly, separate execution plans, and apply higher review for bulk/cross-tenant actions.

## 12. Export registry: illustrative schema

One dataset can have multiple export artifacts, and one export can have multiple copies.

~~~text
ExportJob
  exportRef
  sourceAssetRef
  sourceVersion / dataSnapshotRef
  actorRef / tenantRef / approvedPurposeRef
  fieldProfileRef / recordScopeRef
  classification / obligations / policyVersion
  createdAt / publishedAt / expiresAt
  state

ExportCopy
  copyRef / exportRef
  destinationType / controlledLocationRef
  objectVersionRef / ownerRef / recipientBoundary
  shareGrantRef / copyCreatedAt
  retentionRuleRef / holdRefs
  knownCopyState / lastVerifiedAt
  deletionOutcome / deletionEvidenceRef

ExportDeletionJob
  deletionRef / exportRef
  triggerType / requestCaseRef
  authorizedActorRef / approvedPolicyVersion
  idempotencyKey
  planState / executionState / completedAt
  limitations / evidenceRef
~~~

### 12.1. Do not store raw data in the registry

A registry table holding all customer phone numbers or JSON payloads for indexing becomes a new copy itself. Use opaque IDs, minimal metadata, and a controlled mapping if lookup by subject is needed.

### 12.2. Track state per copy

Do not record a boolean `deleted=true` for an export if the blob was deleted while the partner copy is unconfirmed and backup is still processing on schedule. Use copy-level outcomes and meaningful roll-ups.

### 12.3. Field labels can change

When a source field's label is upgraded, the registry must help locate older exports containing that field profile to re-evaluate access/deletion, rather than checking only new exports.

## 13. Manifest and origin evidence

A manifest can describe a file without holding raw bytes:

~~~json
{
  "exportRef": "EXP-DEMO-2048",
  "sourceAssetRef": "orders",
  "tenantRef": "TENANT-OPAQUE",
  "purposeRef": "APPROVED_SUPPORT_RECONCILIATION",
  "fieldProfileRef": "MASKED_SUPPORT_V2",
  "schemaVersion": "export-orders-v3",
  "classification": "CONFIDENTIAL",
  "objectRef": "CONTROLLED-OPAQUE-OBJECT",
  "objectVersions": ["OPAQUE-VERSION-1"],
  "copyRefs": [
    "COPY-PRIMARY",
    "COPY-MANAGED-CLOUD"
  ],
  "createdAt": "2026-11-30T08:00:00Z",
  "retentionRuleRef": "APPROVED-EXPORT-TTL",
  "deletionState": "ACTIVE",
  "contentDigestRef": "APPROVED-DIGEST-EVIDENCE"
}
~~~

### 13.1. A manifest does not prove all copies are known

If users can download and forward outside the system, the registry only records actions/copies observed by the system or confirmed by recipients. Destination receipts and contractual obligations can improve traceability, but never guarantee completeness.

### 13.2. Checksums serve integrity, not deletion verification

A matching checksum verifies exact file bytes; it does not verify that all copies were deleted. Deletion requires API outcomes, version enumeration, registry state, and separate policy evidence.

### 13.3. Metadata linkability

Even `exportRef`, `tenantRef`, and `purposeRef` can be sensitive when correlated with the catalog. Enforce permissions on registry queries and apply retention to post-deletion metadata.

## 14. Overall Delete export architecture

~~~mermaid
flowchart TD
    A["Trigger: TTL, case, incident, consent/rights workflow"] --> B["Deletion request intake"]
    B --> C["Authenticate requester and verify purpose"]
    C --> D["Load export registry and current policy"]
    D --> E["Enumerate known copies and lineage"]
    E --> F["Evaluate retention, hold and recipient scope"]
    F --> G{"Decision per copy"}
    G -->|Held / legal constraint| H["Restrict and retain with review"]
    G -->|Delete eligible| I["Revoke links/grants, stop new downloads"]
    G -->|Unknown ownership| J["Review / contact custodian"]
    I --> K["Delete source blob versions and managed copies"]
    K --> L["Purge caches, derivatives, indexes where applicable"]
    L --> M["Verify actual outcomes and pending copies"]
    H --> M
    J --> M
    M --> N["Persist minimal evidence / limitation report"]
    N --> O{"All verified in-scope copies resolved?"}
    O -->|Yes| P["DISPOSED_WITHIN_VERIFIED_SCOPE"]
    O -->|No| Q["PARTIAL / PENDING_EXTERNAL / HELD"]
~~~

### 14.1. Prioritize reducing new exposure

Revoke download links/endpoints and prevent new export jobs from running while handling an incident or valid deletion trigger. However, legal holds and purpose must be checked: certain records must continue to be retained in restricted storage.

### 14.2. Deletion jobs must have a plan and evidence

Do not execute a loop of "delete every objectRef" without policy. Each copy requires intended action, method, scope, status, error/retry, and actual outcome.

### 14.3. Do not delete "at all costs" when facts are missing

If owner/`copyRef` or hold state cannot be determined, trigger review rather than ignoring copies or deleting data subject to retention obligations.

## 15. Source deletion and export deletion are related yet independent

Suppose the source is the orders table and the export is a CSV file.

### 15.1. When deleting only the export

The CSV file expires while the order is still needed for reconciliation. The system deletes eligible files and copies while keeping source data under its separate retention schedule.

### 15.2. When deleting the source

A valid record deletion request may require scanning all exported copies containing that record. The export registry needs record scope/lineage to identify files containing the record, while evaluating independent retention obligations.

### 15.3. When correcting the source

An incorrect phone number was fixed. Old files containing the wrong value need recall/replacement in managed channels, not just a DB fix. If the file went externally, an authorized correction/notification/deletion workflow per scope is required.

### 15.4. When re-exporting a file

A replacement export is a new asset with a new `exportRef`, profile, recipients, and TTL. Do not treat creating the corrected copy as evidence that the erroneous copy was deleted.

## 16. Object storage and versioning: deleting a name is not enough

Object storage may support versioning, delete markers, lifecycle rules, replication, retention locks, and legal holds; semantics vary by platform.

### 16.1. Targets that must be identified

- Current object version.
- Non-current/previous versions.
- Delete markers.
- Multipart upload parts or staging artifacts.
- Replicated object versions.
- Derived thumbnails/previews.
- Storage inventory/cached metadata.
- Archive/cold restore temporary objects.
- Retention/object lock/legal hold state.

### 16.2. Delete markers do not delete version bytes by default

In a versioned bucket, calling DELETE by key may only create a delete marker; previous versions still exist and can be restored with appropriate permissions. A **version-aware deletion plan** and actual API evidence are required.

### 16.3. Replication may not sync deletion state as expected

Cross-region/tenant replication may have distinct semantics for deletion, object lock, and retention. Test on the real topology before claiming deletion across all regions.

### 16.4. WORM and legal hold

If a version is lawfully locked, do not attempt to bypass. Mark `HELD`/`RETENTION_BLOCKED`, narrow access, record owner/schedule, and process when authorized; do not treat inability to delete as a simple technical bug.

### 16.5. Do not create raw exports in immutable stores by default

Because exports typically have shorter TTLs than source records, pushing every temporary file into multi-year WORM storage creates lifecycle conflicts. Separate evidentiary records from temporary downloads and design appropriate record families.

## 17. Downloads, browser caches, CDNs, and signed links

When users download an export via a browser, the system generally controls the **server object** and **future download permissions**, but rarely controls copies already saved on the device.

### 17.1. Downloading and revoking are two distinct events

- **Not yet downloaded:** revoking the link before the recipient downloads can prevent issuing a copy via that path.
- **Downloading in progress:** revoking after the response begins does not automatically recall bytes already transmitted.
- **Already downloaded:** deleting the server blob does not delete the file in the recipient's Downloads folder.
- **Already copied:** a new lineage branch requiring separate handling/confirmation.

### 17.2. Multiple cache layers

| Layer | Data that may exist | Control |
|---|---|---|
| Application | Byte array, temporary file | TTL, cleanup |
| Proxy/CDN | Cached HTTP response | Headers, purge, and verification |
| Browser | HTTP cache, download, history | Cache policy; do not promise local copy deletion |
| Service worker | Offline Cache API | Do not cache raw contrary to purpose; verified clear |
| Endpoint | Downloads, sync folder, clipboard | Managed cleanup if feasible |
| Preview | Thumbnail, extracted text | Separate lifecycle and permissions |

### 17.3. HTTP headers do not replace disposition

`Cache-Control: no-store` helps prevent caching responses, but does not guarantee preventing browser extensions, screen recordings, or manual user saves. When deletion is required, inspect actual caches/derivatives.

### 17.4. Signed URLs are bearer capabilities

A tokenized link can be forwarded while valid. Short TTLs, resource scoping, and issuance authorization reduce exposure; during an incident, revocation at the serving endpoint may be needed. Do not log raw bearer URLs in logs or audits.

## 18. Email attachments, mailboxes, and ticket systems

An export sent by email may be stored in Sent, Inbox, mail archives, forwards, local downloads, ticket attachments, and security systems.

### 18.1. Cases to distinguish

- Organization-managed mailbox: approved workflows/admin tools may be used.
- Email sent outside the organization: requires recipient follow-up; cannot force-delete all copies.
- Forwarding occurred: scope may no longer be sufficiently observable.
- Mail compliance archive: has independent retention/hold.
- Ticket copy: previews and attachments may continue to exist.

### 18.2. Email recall is not global remote delete

A recall feature has strict conditions and limits. Do not treat a recall request as proof of deletion from every recipient, device, or backup.

### 18.3. Minimize attachment creation

Where appropriate, use managed links scoped to exact recipients/TTL instead of attaching raw CSVs. However, recipients can still download and create copies; scoped sharing does not replace the full deletion workflow.

### 18.4. Recipient evidence

Store the scoped request, `caseRef`, timestamp, confirming person, confirmed scope, and exceptions. **Recipient-reported deletion** is an evidence tier, not automatic technical verification of every copy.

## 19. Cloud drive, collaboration, and file versions

A file in cloud drive may have current versions, old versions, recycle bin, link grants, sync clients, previews/OCR, and retention policies.

### 19.1. Copy-type checklist

- Exact file ID and versions in scope.
- Shared links, direct grants, inherited group permissions.
- Local synced copies on managed devices.
- Previews/indexes/thumbnails.
- Recycle bin and restore paths.
- Replicas and provider retention.
- Copies created by chat or collaboration tools.

### 19.2. Moving to Trash is not physical erasure

Record the actual outcome, such as `MOVED_TO_TRASH`, `VERSION_DELETED`, `RETENTION_BLOCKED`, or `PENDING_SYNC`. A UI no longer showing the file does not prove bytes were disposed.

### 19.3. Sync may be delayed or incomplete

Cloud services may sync deletions to managed devices, but offline laptops or copies outside sync folders may remain. Combine endpoint controls and confirmation where possible.

### 19.4. Enforce permissions before deletion

If a file is public/anyone-with-link, prioritize containment by narrowing share grants under proper authority, then evaluate deletion and copies. Stopping new downloads does not recall already-downloaded files.

## 20. BI, spreadsheets, and materialized exports

An export can be a workbook, cached extract, query snapshot, or materialized data mart rather than a single file.

| Object | Copies that may remain |
|---|---|
| Scheduled report | Email, file on drive |
| Workbook | Hidden worksheets, pivot caches, formulas |
| BI extract | Workspace cache, local cache |
| Materialized view | Warehouse table/storage |
| Imported CSV | New table in staging/test |
| Notebook | Dataframe, output cells, artifacts |
| PDF preview | Thumbnail, index |
| Dashboard link | Access grants, cached results |

### 20.1. Source data changes do not automatically update old files

A customer updating their phone number in the database does not update previously sent CSVs. When correction/deletion triggers apply, locate exports and downstream copies containing old data and process per basis.

### 20.2. Hidden sheets may hold raw data

A UI showing masked columns does not prove a workbook/CSV contains only masked values. When creating, replacing, or deleting, inspect file structure and caches per scope.

### 20.3. Aggregated outputs still require classification

A small-group report can reveal data via linkage. Never assume anonymity merely because phone/email columns were dropped.

## 21. Partners, vendors, and recipient-controlled copies

When exporting externally, deletion is usually a **scoped request and contractual confirmation**, rather than a technical command guaranteeing deletion everywhere.

### 21.1. Information to govern when sharing

- Identity of the receiving legal entity/workload.
- Exact assets, fields, records, and permitted purpose.
- Channel, dispatch date, and retention/deletion obligations.
- Downstream subprocessors/recipients if any.
- Whether technical deletion verification is supported or only a statement is provided.
- Recipient's hold/retention exception handling mechanism.
- Escalation path when unresponsive.

### 21.2. Scoped request

~~~json
{
  "requestRef": "PARTNER-DELETE-DEMO-2048",
  "exportRefs": ["EXP-DEMO-2048"],
  "recipientRef": "APPROVED-PARTNER-OPAQUE",
  "reason": "APPROVED_PURPOSE_COMPLETED",
  "scope": "APPROVED_EXPORT_ARTIFACTS_AND_DERIVATIVES",
  "responseCaseRef": "CONTROLLED-CASE-OPAQUE"
}
~~~

### 21.3. Confirmation states

Distinguish `REQUESTED`, `ACKNOWLEDGED`, `RECIPIENT_REPORTED_DELETED`, `TECHNICALLY_VERIFIED_IF_SUPPORTED`, `RETENTION_EXCEPTION`, `NO_RESPONSE`, and `UNKNOWN_DOWNSTREAM`. Do not map all outcomes to a simple boolean.

### 21.4. Independent retention obligations

A recipient may have independent recordkeeping obligations. When conflicts occur, require owner/Legal/Privacy review per actual scope; do not unilaterally destroy valid evidence.

## 22. AI, RAG, data science, and training exports

Files sent to providers, notebooks, vector stores, or evaluation datasets are exports or derivatives that must be inventoried.

### 22.1. Common surfaces

- Uploaded files and prompt/context snapshots.
- Tool results or retrieved document chunks.
- Provider logs, traces, data processing stores.
- Embeddings/vector indexes and doc references.
- Notebooks/Parquet/pickle files, model evaluation data.
- Training checkpoints or derived artifacts where applicable.

### 22.2. Deleting an uploaded file does not delete all derivatives

Provider APIs and terms may specify separate data classes and retention rules. Specifically verify files, logs, indexes, evaluation/training artifacts, and downstream recipients; never claim deletion from a model merely from deleting a dataset file.

### 22.3. Minimize before sending

ACLs must be enforced prior to RAG retrieval and model calls. Send only approved fields and necessary purpose; scrub logs/exports within trust boundaries per policy to reduce surfaces requiring deletion later.

### 22.4. Embeddings are not automatically Public

Vectors and reference IDs can carry linkable signals. When deleting source data per policy, examine vector indexes, metadata, caches, and snapshot restoration paths as well.

## 23. Backups, immutable archives, and crypto-erasure

### 23.1. Backups must not be omitted from the data map

A temporary CSV may have been backed up alongside a server or user home directory. At creation, avoid storing raw artifacts in long-term backups unnecessarily; when present, establish rotation/restore controls.

### 23.2. Immutable snapshots do not delete per record

If a snapshot does not support safely deleting a single file, restrict access, manage retention/rotation, and re-apply the deletion registry upon restore under valid policy. Never claim immediate physical deletion without proof.

### 23.3. Legal hold/object lock

A held version requires `HELD` status with `caseRef`, owner/review date; do not attempt unauthorized bypass. Upon hold release, re-evaluate expiry and other obligations.

### 23.4. Conditional crypto-erasure

Destroying keys can render ciphertext undecryptable when all copies rely on the destroyed keys and no plaintext/escrow/backup keys remain. If a shared key protects multiple assets, recklessly destroying the key to delete one export can destroy valid data.

### 23.5. Restores must apply tombstones

An older backup may contain a file already disposed by the live system. During recovery, revalidate the deletion registry, labels, permissions, and retention before publishing; do not automatically re-enable download rights.

## 24. Field-level deletion in multi-purpose exports

An export may combine multiple record families/fields with different retention schedules, complicating scoped deletion.

### 24.1. Separate record families at creation

For example:
- Order completion vouchers: retain per approved schedule.
- Contact export for support: ticket-based TTL.
- Incident evidence: separate case/hold.
- Debug bundle: do not retain raw unless necessary.
- Aggregated report: output risk review.

Do not bundle them all into a single ZIP and apply the longest duration to every field.

### 24.2. Partial export replacement

If a field/record in a file must be deleted while another part has grounds for retention, generate a data-reduced **replacement export**, revoke/dispose the old version, and update recipients and lineage. Where the file must remain intact as evidence, follow authorized correction/addendum and records management processes.

### 24.3. Do not just mask and call it deleted

Replacing phone numbers with asterisks in a new file does not delete the original export, version history, or downloaded copies. Execute disposition for scoped copies.

## 25. Illustrative policy-as-code YAML for Delete export

The following YAML example **is not cloud provider syntax or the module INFO file**; it only describes conditions to implement and test.

~~~yaml
policy_id: DELETE-EXPORT-LIFECYCLE-EXAMPLE
version: 1
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

governance:
  accountable_owner_role: source_data_owner
  operator_role: export_lifecycle_service
  security_review: for_high_risk_incidents
  privacy_legal_review: when_applicable
  independent_review:
    - hold_override
    - cross_tenant_bulk_delete
    - retention_schedule_change

export_generation:
  source_record_and_field_authorization: required
  separate_export_permission: required
  approved_purpose_and_recipient: required
  minimize_projection: true
  forbidden_raw_credential_fields: true
  schema_allowlist: required
  register_each_managed_export: true
  object_names_no_personal_data: true
  link_lifetime: approved_short_duration

known_copy_categories:
  - primary_object_and_versions
  - staging_and_retry_files
  - replica_regions
  - managed_cloud_shares
  - managed_downloads_when_observable
  - cache_preview_and_search_indexes
  - report_bi_and_email_attachments
  - partner_or_model_provider_copies
  - relevant_backup_and_archive_states

retention:
  source_and_export_schedules_separate: true
  export_clock: approved_by_record_family_and_purpose
  unresolved_schedule: HOLD_FOR_OWNER_REVIEW
  approved_hold_scope_required: true
  release_hold_reevaluates_expiration: true

delete_trigger:
  authenticate_and_authorize: true
  enumerate_copies_and_classification: true
  revoke_new_access_where_authorized: true
  recheck_hold_before_destructive_action: true
  execute_idempotently_per_copy: true
  verify_actual_provider_outcome: true
  unresolved_external: PENDING_OR_UNKNOWN
  never_mark_deleted_before_verification: true

storage:
  version_aware_disposition: true
  replication_state_checked: true
  staging_cleanup: true
  cache_and_index_cleanup: when_applicable
  no_raw_payload_or_url_tokens_in_logs: true

recipient_followup:
  track_scoped_request_and_response: true
  distinguish_reported_and_verified: true
  escalate_no_response: by_approved_process

restore:
  deletion_tombstones_before_publish: true
  reapply_current_classification_and_acl: true
  prevent_disposed_exports_from_reappearing: true

result_states:
  - DISPOSED_WITHIN_VERIFIED_SCOPE
  - PARTIALLY_DELETED
  - HELD
  - PENDING_EXTERNAL_CONFIRMATION
  - UNKNOWN_UNMANAGED_COPIES
  - RETRY_REQUIRED
  - FAILED

evidence:
  fields:
    - deletion_ref
    - export_ref
    - copy_ref
    - policy_version
    - actual_outcome
    - verified_at
    - controlled_evidence_ref
    - outstanding_limitations
  default_full_payload: prohibited
  retention_policy: approved_audit_evidence_schedule
  access: restricted_authorized_reviewers

review_triggers:
  - new_export_field_or_format
  - new_recipient_or_provider
  - new_cache_or_replication_location
  - classification_or_obligation_change
  - retention_or_hold_change
  - untracked_copy_incident
~~~

### 25.1. Declarative YAML does not self-delete

Enforcement requires IAM, policy services, provider APIs, durable jobs, per-copy outcomes, and tests. A `delete=true` flag does not replace evidence.

### 25.2. Pending metadata must not drag on indefinitely

If a retention rule is missing, an owner and an appropriate review deadline are required; do not default to keeping files forever just because the policy resolver errored.

## 26. SQL: illustrative registry tables

The structure below is not a complete production migration; add constraints, indexes, types/timestamps, tenant isolation, transaction design, and environment-appropriate audits.

~~~sql
CREATE TABLE export_jobs (
    export_ref          VARCHAR(120) PRIMARY KEY,
    tenant_ref          VARCHAR(120) NOT NULL,
    source_asset_ref    VARCHAR(200) NOT NULL,
    purpose_ref         VARCHAR(200) NOT NULL,
    field_profile_ref   VARCHAR(200) NOT NULL,
    classification      VARCHAR(80) NOT NULL,
    retention_rule_ref  VARCHAR(200) NOT NULL,
    policy_version      VARCHAR(80) NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    expires_at          TIMESTAMP,
    state               VARCHAR(60) NOT NULL
);

CREATE TABLE export_copies (
    copy_ref             VARCHAR(120) PRIMARY KEY,
    export_ref           VARCHAR(120) NOT NULL,
    destination_category VARCHAR(80) NOT NULL,
    controlled_object_ref VARCHAR(240),
    object_version_ref   VARCHAR(200),
    recipient_ref        VARCHAR(160),
    hold_state           VARCHAR(40) NOT NULL,
    deletion_state       VARCHAR(60) NOT NULL,
    last_verified_at     TIMESTAMP,
    evidence_ref         VARCHAR(200),
    FOREIGN KEY (export_ref) REFERENCES export_jobs(export_ref)
);

CREATE TABLE export_deletion_jobs (
    deletion_ref        VARCHAR(120) PRIMARY KEY,
    export_ref          VARCHAR(120) NOT NULL,
    requested_by_ref    VARCHAR(120) NOT NULL,
    trigger_category    VARCHAR(80) NOT NULL,
    policy_version      VARCHAR(80) NOT NULL,
    state               VARCHAR(60) NOT NULL,
    requested_at        TIMESTAMP NOT NULL,
    completed_at        TIMESTAMP,
    FOREIGN KEY (export_ref) REFERENCES export_jobs(export_ref)
);
~~~

### 26.1. Do not store export payloads in the registry

Tables need only refs and metadata. `RecipientRef`/`tenantRef` can still link to individuals and require access restrictions and retention.

### 26.2. Copy state differs from export state

An export may have its primary blob deleted while the partner copy remains PENDING; never flatten that into `export.deleted=true`.

## 27. SQL: selecting expired exports for planning

~~~sql
SELECT
    e.export_ref,
    e.tenant_ref,
    e.source_asset_ref,
    e.policy_version,
    e.expires_at
FROM export_jobs e
WHERE e.tenant_ref = :verified_tenant_ref
  AND e.state IN ('READY', 'SHARED', 'EXPIRED')
  AND e.expires_at IS NOT NULL
  AND e.expires_at <= :trusted_now
  AND NOT EXISTS (
      SELECT 1 FROM export_copies c
      WHERE c.export_ref = e.export_ref
        AND c.hold_state IN ('ACTIVE_HOLD', 'HOLD_UNKNOWN')
  )
ORDER BY e.expires_at, e.export_ref;
~~~

### 27.1. The query only generates candidates

It conservatively skips exports with held copies. A system may delete **non-held copies** via a per-copy plan if policy permits. Do not use a single SELECT as a substitute for full deletion authorization.

### 27.2. Do not compute TTL from created_at for every record

Retention may begin when a ticket closes, a case concludes, or a report is revoked. `expiresAt` must be computed from the approved trigger and schedule.

### 27.3. Revalidation required before deletion

Holds, versions, recipients, or ACLs can change between SELECT and destructive action. Use locking/optimistic concurrency and live policy checks.

## 28. SQL: recording accurate outcomes

~~~sql
UPDATE export_copies
SET deletion_state = 'DELETE_VERIFIED',
    last_verified_at = :verified_at,
    evidence_ref = :controlled_evidence_ref
WHERE copy_ref = :copy_ref
  AND export_ref = :export_ref
  AND deletion_state = 'DELETE_PENDING'
  AND hold_state = 'NO_ACTIVE_HOLD';
~~~

Check the row count and update only after receiving a **verified provider outcome**; SQL transactions do not span object storage or cloud provider APIs.

### 28.1. Do not treat 404 as sole proof

A 404 can stem from missing permissions, wrong region, delete marker, or invalid object ID. Verification must understand provider semantics and exact copy/version.

### 28.2. Partner confirmation levels

`RECIPIENT_REPORTED_DELETED` may suffice to close a contractual step per policy, yet differs from `TECHNICALLY_VERIFIED`. Reports must separate the two tiers.

## 29. Java/Spring Boot: deletion service data contracts

~~~java
import java.time.Instant;
import java.util.List;

public record VerifiedDeletionActor(
    String principalRef, String tenantRef, String purposeRef
) {}

public record DeleteExportRequest(
    String exportRef, String requestCaseRef, String triggerCategory
) {}

public record ExportCopyDescriptor(
    String copyRef, String destinationCategory,
    String controlledLocationRef, String objectVersionRef,
    String retentionRuleRef, String holdState
) {}

public enum CopyDispositionStatus {
    DELETE_VERIFIED,
    HELD,
    PENDING_EXTERNAL_CONFIRMATION,
    UNKNOWN_UNMANAGED,
    RETRY_REQUIRED,
    FAILED
}

public record CopyDispositionResult(
    String copyRef,
    CopyDispositionStatus status,
    String evidenceRef
) {}

public record DeleteExportReport(
    String deletionRef, String exportRef,
    List<CopyDispositionResult> outcomes,
    String overallStatus, Instant evaluatedAt
) {}
~~~

### 29.1. Callers must not decide authority via reasonCode

`RequestCaseRef` and `triggerCategory` must be server-verified against an authorized workflow. `TenantRef` comes from verified identity, never trusting caller-chosen input.

### 29.2. Metadata remains controlled data

`ControlledLocationRef` may point to sensitive files or bearer URLs; do not print raw objects into logs. Audits record only opaque refs and state.

## 30. Java/Spring Boot: illustrative orchestration

The service below presents only the **contract between authorization, registry, copy policy, adapters, and audit**. It is not a full production implementation.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public final class ExportDeletionService {
    private final ExportDeleteAuthorizer auth;
    private final ExportDeletionPolicy policy;
    private final ExportCopyRegistry registry;
    private final ControlledCopyRemover remover;
    private final SafeDeletionAudit audit;

    public ExportDeletionService(
        ExportDeleteAuthorizer auth,
        ExportDeletionPolicy policy,
        ExportCopyRegistry registry,
        ControlledCopyRemover remover,
        SafeDeletionAudit audit
    ) {
        this.auth = auth;
        this.policy = policy;
        this.registry = registry;
        this.remover = remover;
        this.audit = audit;
    }

    public DeleteExportReport delete(
        VerifiedDeletionActor actor,
        DeleteExportRequest request
    ) {
        if (!auth.mayDelete(actor, request)) {
            throw new SecurityException("EXPORT_DELETE_DENIED");
        }

        ManagedExportRecord export = registry.findWithinTenant(
            actor.tenantRef(), request.exportRef()
        );

        if (export == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        String deletionRef = registry.startOrResumeJob(
            actor, export, request
        );

        registry.markRevocationPending(export, deletionRef);

        List<CopyDispositionResult> outcomes = new ArrayList<>();

        for (ExportCopyDescriptor copy : registry.knownCopies(export)) {
            CopyDeleteDecision decision = policy.evaluateCurrent(
                actor, export, copy, request
            );

            if (decision.isHeld() || decision.isUnknown()) {
                outcomes.add(new CopyDispositionResult(
                    copy.copyRef(),
                    CopyDispositionStatus.HELD,
                    decision.controlledEvidenceRef()
                ));
                continue;
            }

            if (!decision.mayDelete()) {
                outcomes.add(new CopyDispositionResult(
                    copy.copyRef(),
                    CopyDispositionStatus.FAILED,
                    decision.controlledEvidenceRef()
                ));
                continue;
            }

            CopyDispositionResult actual = remover.deleteAndVerify(
                export, copy, decision, deletionRef
            );
            registry.recordOutcome(deletionRef, actual);
            outcomes.add(actual);
        }

        String aggregate = registry.aggregateConservatively(
            deletionRef, outcomes
        );
        audit.recordMetadataOnly(deletionRef, export.exportRef(), aggregate);

        return new DeleteExportReport(
            deletionRef, export.exportRef(),
            outcomes, aggregate, Instant.now()
        );
    }
}

interface ExportDeleteAuthorizer {
    boolean mayDelete(VerifiedDeletionActor a, DeleteExportRequest r);
}

interface ExportDeletionPolicy {
    CopyDeleteDecision evaluateCurrent(
        VerifiedDeletionActor a, ManagedExportRecord e,
        ExportCopyDescriptor c, DeleteExportRequest r
    );
}

interface ExportCopyRegistry {
    ManagedExportRecord findWithinTenant(String tenantRef, String exportRef);
    String startOrResumeJob(
        VerifiedDeletionActor a, ManagedExportRecord e,
        DeleteExportRequest r
    );
    void markRevocationPending(ManagedExportRecord e, String deletionRef);
    List<ExportCopyDescriptor> knownCopies(ManagedExportRecord e);
    void recordOutcome(String deletionRef, CopyDispositionResult result);
    String aggregateConservatively(
        String deletionRef, List<CopyDispositionResult> results
    );
}

interface ControlledCopyRemover {
    CopyDispositionResult deleteAndVerify(
        ManagedExportRecord e, ExportCopyDescriptor c,
        CopyDeleteDecision d, String deletionRef
    );
}

interface SafeDeletionAudit {
    void recordMetadataOnly(
        String deletionRef, String exportRef, String overallStatus
    );
}

interface ManagedExportRecord {
    String exportRef();
}

interface CopyDeleteDecision {
    boolean isHeld();
    boolean isUnknown();
    boolean mayDelete();
    String controlledEvidenceRef();
}
~~~

### 30.1. Limitations of the example

- `markRevocationPending` only records status; **it does not revoke the grant at the provider**.
- `HOLD` and `UNKNOWN` are safely grouped in the example; production should separate `UNKNOWN_NEEDS_REVIEW`.
- Omits full saga/transactions, rate limits, retries, CSRF, and fine-grained auditing.
- Does not describe per-provider deletion or version/replica verification methods.
- A method named `deleteAndVerify` does not guarantee verification if the implementation only sends an API request.

### 30.2. Crash consistency

If an object was deleted but the process crashes before persisting state, retry must query the provider and reconcile the exact version/`operationRef`; do not fail permanently just because the object no longer exists.

### 30.3. Do not log payloads

Deletion does not need to emit entire raw CSVs into exceptions, audits, or metrics. If verification must read bytes, restrict processing locations, readers, and retention.

## 31. Pseudocode: deleting per copy then rolling up

~~~text
function deleteExport(actor, exportRef, triggerRef):
    principal = authenticate(actor)
    export = registry.loadWithinTenant(
        principal.verifiedTenant, exportRef
    )

    if export.unavailableOrUnauthorized():
        return DENY_OR_NOT_FOUND

    trigger = workflow.resolveApprovedDeletionTrigger(
        principal, export, triggerRef
    )
    if not trigger.authorized():
        return DENY

    job = registry.startOrResumeIdempotently(
        exportRef, trigger.ref, currentPolicy.version
    )

    grants.revokeNewDownloadsAndSharesWhereAuthorized(export)
    graph = lineage.enumerateKnownCopies(export)

    if graph.coverageUnknown():
        job.addLimitation("UNOBSERVED_DOWNSTREAM")

    for copy in graph.copies:
        state = policy.revalidateCurrentCopy(
            copy, trigger, legalHoldRegistry
        )

        if state.hasApprovedHold():
            job.record(copy, "HELD", state.holdRef)
            continue

        if state.requiresRecipientAction():
            job.record(copy, recipientWorkflow.requestDeletion(copy))
            continue

        if not state.isManaged():
            job.record(copy, "UNKNOWN_UNMANAGED")
            continue

        if not state.authorizedToDelete():
            job.record(copy, "REVIEW_REQUIRED")
            continue

        outcome = adapter.deleteVersionAwareAndVerify(copy)
        job.record(copy, outcome.actualState)

    job.aggregateBasedOnEvidence()
    audit.persistMetadataOnly(job)

    if job.hasPendingOrUnknownCopies():
        return PARTIALLY_DELETED_WITH_LIMITATIONS

    return DISPOSED_WITHIN_VERIFIED_SCOPE
~~~

### 31.1. No cross-system atomic transactions

Email, object store, browser, and vendor are independent systems. Durable jobs, per-copy state, audit, and reconciliation are needed; deletion cannot be treated as atomic.

### 31.2. UNKNOWN is a state that must be surfaced

Do not omit unverified copies from the report. Record owner, limitation, and next action rather than claiming all copies were deleted.

## 32. Concurrency, TOCTOU, and idempotency

### 32.1. Hold created after plan generation

Recheck immediately before destructive action using appropriate optimistic locking/transactions. Do not delete an object that transitioned to a valid hold just because initially `hold=false`.

### 32.2. Download in progress

A response may have already sent bytes before revocation. Never assume server-side blocking means the user did not receive the file; correlate access logs/connection events within observable scope.

### 32.3. Object version changes

Delete by exact version/expected metadata to avoid accidentally deleting a new replacement or a different version under the same key.

### 32.4. Two concurrent jobs

TTL cleanup and a privacy deletion request may trigger deletion simultaneously. Use idempotency keys/job locks and reconciliation, avoiding duplicate outcomes or "job A assuming job B already handled it".

### 32.5. Retries do not restore raw exports

If one copy succeeded and retry fails on another copy, do not roll back by recreating sensitive exports. Continue disposition of remaining copies with partial-state evidence.

## 33. Deletion evidence and verification levels

Marking **DELETED** the moment the delete API accepts a request is wrong. Status must reflect the **step that actually occurred**, matching the right copy/version/recipient and observable limits.

| Evidence level | What is known | What cannot be claimed yet |
|---|---|---|
| REQUEST_ACCEPTED | Service received the request | Deletion completed |
| PROVIDER_COMPLETED | Provider reports operation finished | All replicas/versions/copies gone |
| VERSION_VERIFIED | Exact object version verified per provider semantics | Copies outside that version/scope |
| CACHE_INDEX_VERIFIED | Managed entry/preview processed | Browsers and uncontrolled local copies |
| ENDPOINT_REPORTED | Agent on managed device reported outcome | Unmanaged devices |
| RECIPIENT_REPORTED | Partner declared scoped deletion | Technical proof across entire recipient side |
| PENDING_EXTERNAL | Awaiting confirmation | Final result |
| UNKNOWN_UNMANAGED | Outside verification capability | Cannot claim deletion |

### 33.1. Minimum evidence

Record `deletionRef`, `exportRef`, `copyRef`, policy/version, `operatorRef`, action, actual outcome, verification time, and `evidenceRef`. Do not store full CSVs, phone numbers, secrets, or signed URLs to "prove deletion".

### 33.2. Do not confuse access denial with deletion

An actor receiving 404 due to lacking permissions may leave the object intact. Verification needs adequate authorization and a way to distinguish missing object, wrong region, access denied, and delete markers.

### 33.3. Evidence also needs retention

Post-deletion metadata can be retained per approved audit schedule, but not indefinitely by default. Do not keep retaining raw exports for audits when minimal proof suffices.

## 34. Deletion request intake and data subject rights

Requests come from TTL, workflow closure, incidents, data owners, or individuals authorized to request data processing actions. **Authority, identity, scope, and obligations must be verified**, rather than acting blindly on a client button.

### 34.1. Workflow

1. Verify requester and valid trigger.
2. Identify source data/record category and relevant fields/versions.
3. Query the export registry and lineage within granted permissions.
4. Identify manageable copies and external recipients.
5. Evaluate retention, legal holds, active disputes, and exceptions.
6. Generate a per-copy plan with owner, policy version, and limitations.
7. Revoke new access where permitted and required for containment.
8. Process managed copies via adapters and verify.
9. Send requests/confirmations to out-of-scope recipients.
10. Update evidence, remaining copies, SLAs, and next steps.
11. Communicate truthful status through a verified channel.

### 34.2. Subject lookup must not leak information

Do not create an API letting any user look up all exports containing a specific phone/email. Perform controlled lookups inside authorized services returning only permitted refs.

### 34.3. Request for one record in a multi-record export

A replacement with the authorized field/record removed may be needed, along with revoking the old version and handling downstream copies. Do not delete an entire export containing valid vouchers without checking retention/holds.

### 34.4. Report accurately when lacking immediate deletion authority

An export under a valid hold may need access restriction without immediate disposition; outcomes must reflect scope and basis rather than claiming deleted.

## 35. Operational metrics and alerts

| Metric | Why it matters |
|---|---|
| % exports with owner/retention rule | Governance coverage |
| Count of overdue un-disposed exports | Cleanup backlog |
| % downloads/shares revoked after trigger | New exposure reduction |
| % managed copies with verified delete | Technical outcome |
| Count of pending object versions/replicas | Versioning coverage |
| Count of remaining cache/preview/index entries | Derivative cleanup |
| Count of unacknowledged partner deletion requests | External dependency |
| Count of unknown/unmanaged copies | Verification limits |
| Count of unreviewed holds | Over-retention |
| Time from trigger to full in-scope processing | End-to-end reliability |
| Count of restores reviving disposed exports | Tombstone enforcement |
| Count of logs containing raw exports/bearer tokens | Evidence overcollection |
| Count of cross-tenant delete attempts | Authorization monitoring |
| Count of unreviewed export schema changes | Data minimization drift |
| Count of retried/partial deletion jobs | Operations and recovery |

### 35.1. Do not count deleted files alone

One CSV containing 100,000 contacts may matter far more than many synthetic files. Track classification, purpose, recipients, volume bands, and actual outcomes without exposing raw values.

### 35.2. Zero errors does not mean healthy deletion

A halted scheduler can produce 0 errors and 0 deletions. Measure eligible/expired cohorts, job liveness, queue age, and pending record counts.

## 36. Reliability, retries, and per-copy failures

| Failure | Handling approach |
|---|---|
| Provider timeout | Idempotent retry, do not report success |
| Access denied | Do not bypass, fix permissions via change control |
| Copy not found | Verify exact ID/version/region |
| Object lock | `HELD`/`RETENTION_BLOCKED`, owner review |
| Cloud API async accepted | Poll or callback; record Pending |
| CDN purge incomplete | Partial and continue verifying |
| Unresponsive recipient | Escalate per procedure |
| Job crash after delete before DB write | Reconcile provider state |
| Duplicate jobs | Idempotency/locking |
| Unknown copy owner | Review, do not drop from report |
| Backup restore recreates file | Contain/reapply tombstone |
| Schema mismatch | Halt destructive step and review |

### 36.1. Do not drop poison jobs

A copy that repeatedly fails must not silently vanish from the queue. Require retry limits, case owner, reason category, and escalation.

### 36.2. Do not roll back by recreating raw exports

If the primary object was deleted while a replica remains, continue finishing the remaining parts. Recreating sensitive copies to synchronize states is wrong.

### 36.3. State must be durable

Persist provider operation ID, `copyRef`/version, state, retry count, timestamp, and controlled `evidenceRef` to resume after restarts rather than holding only in RAM.

## 37. Unit, integration, and end-to-end testing

### 37.1. Unit

- Retention clock, timezone, and triggers.
- Tenant/resource/action authorization.
- Hold scope and release.
- Copy-level state roll-up.
- Idempotency keys and version consistency.
- Recipient request validation.
- No raw files/signed URLs in logs.
- Missing retention rules and Unknown states.

### 37.2. Integration

- Object store deleting current/noncurrent versions.
- Share revoked while file remains.
- Recycle bin and provider async deletion.
- Delayed CDN cache or search index cleanup.
- Backup/restore and deletion tombstones.
- Unverifiable partner callbacks.
- Concurrent holds/deletions.
- Job crash between API delete and DB outcome.
- Multiple tenants/service accounts.

### 37.3. End-to-end

Use synthetic CSV, XLSX, and JSON with non-real sentinel data; register the export, create managed copies, revoke, delete per version, verify caches/indexes/registry, attempt restore, and verify disposed exports are never re-served. **Never use customer data or production secrets to test deletion.**

### 37.4. Testing rightful retention

An export under a hold or with active purpose/retention must not be wrongly deleted. Test integrity/availability protection alongside non-leakage checks.

## 38. Delete export test matrix

| Test case | Expected result |
|---|---|
| Export passes TTL with no hold | Proper delete plan and verification |
| Source record retains long schedule, export passes TTL | Delete export, keep source |
| Missing retention schedule | Review, do not guess |
| One copy held, another not | Handle per scope |
| Hold released after expiry | Re-evaluate disposition |
| Tenant A actor deletes tenant B export | Deny/NotFound without leaking contents |
| User has VIEW without DELETE | Deny |
| Client self-claims override hold | Do not grant permission |
| Signed URL passes TTL, object remains | Do not claim object deleted |
| Raw file downloaded to unmanaged device | Unknown limitation |
| Partial CDN purge | Partial outcome |
| Service worker cache still holds raw | Test detects cached copy per scope |
| Email attachment forwarded | External copies need follow-up |
| Cloud drive moved to Trash | Do not assume physical erasure |
| Object versioning has noncurrent versions | Do not mark fully deleted |
| Delete marker hides key | Verify version-specific outcome |
| Cross-region replica lags | Pending/partial |
| Valid WORM lock held | `HELD`, no bypass |
| Search index still holds OCR text | Derivative pending |
| XLSX contains hidden worksheet | Inspect file structure |
| BI extract remains after source delete | Lineage remediation |
| Recipient-reported deletion | Correct evidence tier |
| Partner unresponsive | Escalate, do not mark done |
| AI file deleted but embeddings/logs unknown | Report scope limitation |
| Backup contains old file | Rotation/restore controls |
| Restore disposed export | Tombstone blocks publish |
| Delete API Accepted not yet completed | Pending |
| Job crashes after provider delete | Idempotent reconciliation |
| Two jobs target same copy | No race producing wrong state |
| Hold appears mid-job | Revalidate |
| Object version changes during delete | Expected version check |
| Output file contains disallowed raw fields | Test export minimization |
| Audit logs bearer URL | Security regression fail |
| Export registry leaks cross-tenant | Authorization fail |
| Delete one subject in multi-record file | Scope/replace review |
| All managed copies deleted, external unknown | Scoped completion only |
| Expired while legal hold active | No destructive delete |
| Deletion log keeps raw CSV | Test fail |
| TTL timezone skew | Policy-compliant expiration |
| Schema adds confidential field | Review profiles/old exports |
| Provider outage | Retry and truthful status |

### 38.1. Do not test UI only

An on-screen "deleted" banner is insufficient. Test actual API outcomes, exact object versions, backups, caches, recipient states, and registry records.

### 38.2. Testing unverifiable states

Certain copies downloaded to unmanaged devices cannot be proven deleted from the server. UI/case responses must state limitations rather than treating them as an absolute PASS.

## 39. Case study: deleting a delivery support CSV upon ticket closure

### 39.1. Context

Support creates a CSV containing `orderRef`, status, recipient phone, and address for a ticket. The file is placed in object storage, has a download link, a copy in cloud drive, and a copy sent to a partner. Source data remains in Order Service under its own retention schedule.

### 39.2. Flawed design

A cron job deletes the `export_jobs` row when the ticket closes, yet the blob remains, the signed URL is unrevoked, cloud drive still holds the file, the email attachment persists, and backups keep snapshots. The UI displays "deleted" with zero evidence.

### 39.3. Improved design

1. From export time, use a minimal field profile and approved TTL.
2. Record `exportRef`, manifest, source/version, `objectRef`, `copyRefs`, and recipients.
3. A ticket closure event from a trusted source triggers deletion.
4. Check identity/case, retention, and approved holds.
5. Revoke links/stop new downloads if permitted.
6. Delete versions in the managed object store and verify actual state.
7. Process managed cloud copies, preview/search indexes, and staging artifacts.
8. Request scoped deletion from the partner and record confirmation tier.
9. Enforce restore tombstones/backup rotation controls.
10. Record per-copy status; if the partner has not responded, report `PENDING`.
11. Conclude only within verified scope and retain minimal audit records.

### 39.4. Takeaways

Effective deletion depends on **exporting minimal data, registering every known copy, and never hiding limitations**. Deleting source data, deleting files, and stopping recipient downloads are related yet distinct actions.

## 40. Common anti-patterns

| Anti-pattern | Risk | Fix |
|---|---|---|
| Delete registry row first | Loses lineage/copy refs | Durable deletion workflow |
| Hide Download button | Old links remain | Revoke grants |
| Signed URL expired = file deleted | Blob/copies remain | Delete/verify separately |
| Delete current object, leave old versions | Data still exists | Version-aware cleanup |
| Move to Trash then report done | Can be restored | Actual provider status |
| Delete source and assume export deleted | External copies remain | Export registry |
| Delete export and also delete source | Breaks valid retention | Separate lifecycles |
| Skip retention/hold checks | Wrongly deletes evidence | Revalidate per copy |
| Global TTL for all export types | Over-retains or deletes early | Purpose/record family |
| Treat partner acknowledgement as absolute proof | Unverified scope | Evidence levels |
| Delete file but forget BI/AI/index | Derivatives remain | Lineage |
| Only purge cache without local deletion | Downloaded copies remain | State limitation |
| Log raw CSV as proof | Creates new sensitive copy | Metadata-only evidence |
| Put tokens in object keys/logs | Leaks bearer capability | Opaque refs |
| Non-idempotent retries | Conflicting states | Job state and reconciliation |
| Drop failed jobs from queue | Overdue exports persist | Escalation |
| Skip tombstone check on restore | Resurrects deleted files | Restore gate |
| Delete shared KMS key for one file | Destroys other valid data | Key scope review |
| Let client select tenant/hold | BOLA/authorization bypass | Trusted backend context |
| Report universal erasure | Unverified claim | Scoped outcomes |

## 41. Scenario exercises

### A. Link expires while CSV remains in bucket

**Question:** Can we display "export deleted"?

**Hint:** No. The link expired, the file still exists; object/version deletion and verification are required.

### B. XLSX already downloaded, server deletion succeeds

**Question:** Is the copy on an unmanaged laptop guaranteed deleted?

**Hint:** No. Report only managed scope and limitations.

### C. Export contains a record under legal hold

**Question:** Can the entire file be deleted immediately?

**Hint:** Check hold scope, replacement/partial handling feasibility, and authority; do not delete valid evidence.

### D. Provider delete returns 202 Accepted

**Question:** What should the status be?

**Hint:** Pending; poll/callback and verify actual outcome.

### E. Current object version deleted, old version remains

**Question:** Is that complete deletion?

**Hint:** No. Enumerate noncurrent versions, holds, and replicas.

### F. Source updated phone number while old CSV remains in BI

**Question:** What does the correction process need?

**Hint:** Use lineage to find old exports/caches, recall/replace, and follow up with recipients.

### G. Partner says it deleted the file

**Question:** Can it be marked `TECHNICALLY_VERIFIED`?

**Hint:** Only when an appropriate verification mechanism exists; otherwise use `RECIPIENT_REPORTED_DELETED`.

### H. Backup restore revives file

**Question:** What mechanism is missing?

**Hint:** Deletion registry/tombstone and policy revalidation before publishing.

### I. Deletion service writes full export into audit

**Question:** What is the risk?

**Hint:** Audit creates a new copy; store minimal metadata.

### J. AI provider deletes upload but keeps vector index

**Question:** Can full deletion be claimed?

**Hint:** No. Check provider scope/derivatives, logs, and retention.

### K. Job fails then disappears from queue

**Question:** Does governance remain intact?

**Hint:** Durable state, retry/escalation, and evidence are required.

### L. Tenant A user calls DELETE on tenant B export

**Question:** Primary control?

**Hint:** Server verifies tenant, action, record ownership, and purpose; do not trust `exportRef`.

## 42. Delete export implementation checklist

### 42.1. Before exporting

- [ ] Clear asset/field inventory, owner, labels, and purpose.
- [ ] Record/field authorization, separate EXPORT permission.
- [ ] Minimal output projection, no unnecessary raw secrets.
- [ ] Has `exportRef`, object/version refs, and registry/manifest.
- [ ] Has approved retention trigger/expiry and recipient scope.
- [ ] No raw PII/tokens in filenames, links, and logs.
- [ ] Track managed downstream copies and approved partners.

### 42.2. Upon deletion request

- [ ] Verify actor, tenant, action, case, and trigger.
- [ ] Distinguish source vs export deletion, whole file vs field/record.
- [ ] Re-evaluate retention, holds, and obligations per copy.
- [ ] Revoke new downloads/shares per authority.
- [ ] Enumerate primary object, versions, replicas, and staging.
- [ ] Check CDN/cache, managed drive, BI, email, and local copies.
- [ ] Send scoped requests to external recipients when applicable.
- [ ] Implement idempotent jobs, version checks, and safe retries.

### 42.3. Verification

- [ ] Do not treat request accepted as deletion complete.
- [ ] Capture actual per-copy outcomes and `evidenceRef`.
- [ ] Do not rely on permission-denied 404 as sole proof.
- [ ] Distinguish deleted, held, pending, unknown, and failed.
- [ ] Follow up on unresolved copies and review overdue holds.
- [ ] Enforce restore/replay tombstones.
- [ ] Audit metadata does not store raw files or bearer tokens.
- [ ] Report verified scope and limitations truthfully.

### 42.4. Testing and governance

- [ ] Synthetic unit/integration/E2E tests for versioning/cache/recipients.
- [ ] Test cross-tenant access, races with holds, and concurrent jobs.
- [ ] Test provider timeouts, partial copies, and crash recovery.
- [ ] Test that source persists when only the export expires.
- [ ] Test old exports when schemas/labels/recipients change.
- [ ] Track backlog metrics, coverage, and actual outcomes.
- [ ] Maintain an incident runbook and deletion owner.
- [ ] Periodically review retention, backups, and vendor obligations.

---

**Key takeaway:** **Delete export** means deleting or ceasing to process **distributed data artifacts** within permitted scope and obligations. It is not merely hiding a Download button, expiring a link, deleting a row, or deleting source data. Doing it properly requires an **export registry, lineage, classification, minimization, retention/holds, per-copy/version actions, audits, and actual verification**, alongside checking caches, BI, email, backups, AI/providers, and locations where recipients can create new copies. **Only report deletion within evidenced scope; explicitly state copies that are held, pending, or unverifiable, and prevent disposed exports from resurrecting during restore/replay.**
