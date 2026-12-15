# Data Protection Requirements

## 1. Data Protection Is a Lifecycle-Wide Contract

In the **Verification framework** chapter, data protection requirements define which data a system must protect, against which scenarios, in which locations, and what evidence suffices to confirm requirements are met.

An encrypted database does not prove all data is protected. That same content can appear in caches, search indexes, queues, temp files, exports, logs, traces, backups, or data sent to external processors. One uncontrolled copy can negate controls on the primary store.

The specification's goal is to turn "sensitive data must be protected" into a verifiable chain:

**Assets and processing purpose → risks → concrete requirements → enforcement points → verification checks → evidence → scoped conclusion.**

After this lesson, learners will be able to:

- Scope data, copies, and processing flows.
- Distinguish access permissions, encryption, integrity, masking, and recoverability.
- Specify minimization, API responses, storage, transit, logging, and exports.
- Write contracts for retention, deletion, backups, and restores that do not revive removed data.
- Design tests across permissions, tenants, error states, and data lifecycles.
- Distinguish reviewed designs from controls verified on actual deployments.

This lesson uses a multi-tenant document service as an example. Deadlines, schemas, IDs, and states are illustrative project choices, not legal mandates or compulsory baselines for all systems. Real policies must match data types, business commitments, applicable obligations, and architecture.

## 2. Starting with Data, Purpose, and Copies

### 2.1. Do Not Classify Solely by Table Names

A data profile should list at least:

| Attribute | Questions to Answer |
|---|---|
| Content | Which business data, identifiers, credentials, keys, or metadata are processed? |
| Purpose | Why must this data be collected, transformed, transmitted, or stored? |
| Owner | Which role owns policy and lifecycle decisions? |
| Sensitivity | What is the impact if read, modified, lost, or unavailable? |
| Authorized principals | Which users, tenants, workloads, admins, or processors are permitted? |
| Locations and copies | Where does data reside, and which interfaces does it cross? |
| Retention | What triggers retention start, deletion conditions, and approved holds? |
| Controls | Which permissions, transit/rest profiles, logging, audits, and deletion apply? |
| Evidence | What data confirms controls are effective? |

Filenames, document titles, search terms, tenant identifiers, or records of who read a document can also be sensitive. Never assume metadata is public.

Derived data like thumbnails, OCR output, search indexes, or embeddings can preserve original document information. Classify them by content and inference risk rather than exempting controls just because they are no longer the raw file.

### 2.2. Collecting Less Reduces the Surface Requiring Protection

Each collected field should have a clear purpose and usage condition. If a feature needs only a status code, do not store entire request bodies by default "in case it helps later."

OWASP recommends examining the threat model and minimizing stored sensitive data when designing storage protection. Encryption layers should match the access threats the system aims to counter. [OWASP: Cryptographic Storage](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)

A verifiable minimization requirement: profile-update endpoints accept only fields published in the contract, reject writes outside permissions, and never store values lacking an approved purpose.

Do not use a broad purpose like "analytics" to justify copying all data into another store. New flows need their own scope, read permissions, retention, and evidence.

### 2.3. Copy Inventory of the Document Service

| Where Data Appears | Examples | What Must Be Defined |
|---|---|---|
| API and process memory | Uploaded content, deserialized objects | Processing bounds, permissions, and exported data |
| Database | Metadata, ownership, document state | Field/row permissions, integrity, versioning, and retention |
| Object storage | Raw content, old versions, export files | Access policies, object lifecycles, and all versions |
| Cache | Read results, permission decisions | Tenant/subject scoping, freshness, and invalidation |
| Search index | Extracted document text | Search permissions, deletion, and rebuilds |
| Queues and dead-letter queues | Jobs, payloads, error info | Payload minimization, consumer permissions, retention, and replay |
| Temp files | Partial uploads, rendered files, archives | Permissions, volume protection, and crash cleanup |
| Logs, traces, and dumps | Errors, queries, telemetry | Permitted data allowlists and fallback paths |
| Backups and snapshots | Recovery copies | Permissions, encryption, retention, and post-restore reconciliation |
| User devices / external targets | Issued downloads or exports | Control boundaries and recipient responsibilities |

Diagrams or inventories must include intermediate locations. Uninventoried copies outside scope must be recorded as gaps rather than assumed nonexistent.

## 3. Distinguishing Protection Properties and Mechanisms

### 3.1. One Mechanism Does Not Replace Every Requirement

| Mechanism/Property | What It Addresses | What It Does Not Automatically Prove |
|---|---|---|
| Authentication | Caller or workload identity | Caller may read all data |
| Authorization | Access to resources, fields, tenants, and actions | Copies in other stores enforce matching controls |
| Encryption in transit | Protects wire per profile and peer identity | Destination endpoint is authorized to receive/use data properly |
| Encryption at rest | Protects contents under chosen access model | Compromised apps or decryption-authorized users cannot read |
| Integrity controls | Detects or blocks out-of-contract data tampering | All valid old versions remain allowed for use |
| Masking | Reduces displayed data for an audience | Raw values were excluded from responses or logs |
| Pseudonymization/tokenization | Reduces direct exposure per design | Data can no longer be linked back to subjects |
| Retention and deletion | Limits how long/how data exists | Data is deleted across all copies or physical media |
| Backup and recovery | Restores permitted data | Current permissions/deletions still hold post-restore |

Full-volume encryption suits lost-device risks, yet may not stop database accounts authorized to read plaintext. Write requirements against the exact actors and access paths being countered.

Similarly, checksums stored next to data do not authenticate origin if attackers altering data can also alter checksums. Integrity requirements must state authentication source, write rights, detection mechanisms, and failure behaviors.

### 3.2. Risks in the Example

| Risk ID | Scenario | Consequence |
|---|---|---|
| R-DPT-01 | Wrong tenant, wrong field, or direct storage path bypassing checks | Data read out of scope |
| R-DPT-02 | Collecting or returning unnecessary extra data | Increased exposure and processing scope |
| R-DPT-03 | Logs, caches, queues, temp files, or exports hold unprotected copies | Data leaks outside primary store |
| R-DPT-04 | Key/peer errors cause plaintext or wrong key sources | Loss of confidentiality and integrity |
| R-DPT-05 | Data tampered, resources swapped, or old versions replayed | Wrong business decisions |
| R-DPT-06 | Deletion or expiry acts on only one store | Data remains accessible or regenerated by jobs |
| R-DPT-07 | Restore revives removed data/permissions | Violation of current state |
| R-DPT-08 | Losing keys or destroying shared keys prematurely | Unable to recover data still required |
| R-DPT-09 | Evidence lacks scope or contains sensitive data itself | Wrong conclusions or new leak point |

Each risk must link to requirements and verification checks. Never just name an encryption product and mark every risk mitigated.

### 3.3. Selecting Versioned Baselines

When using ASVS or another framework, record version, applicable items, data-driven additions, and non-applicable rationale. Numbering can change between versions, so mappings must be managed. [OWASP ASVS: Referencing requirements](https://github.com/OWASP/ASVS#how-to-reference-asvs-requirements)

`DPT` IDs in this lesson are internal IDs, not ASVS IDs. Having several framework-like controls does not suffice to claim the whole product achieved a verification level.

## 4. Specifying Access, Collection, and Output Contracts

### 4.1. Permissions Must Reach Exact Resources and Fields

For read operations, specifications should state subject, tenant, resource, action, and returned fields. Client-sent tenant IDs are not authoritative tenants.

Someone authorized to view job status may not be authorized to view full documents or internal worker credentials. APIs must construct responses from permitted field sets rather than serializing full entities and hiding fields in the UI.

Metadata read contract example:

```json
{
  "id": "doc-test-17",
  "title": "Test report",
  "state": "READY"
}
```

Responses should not bundle internal object storage keys, key references, download tokens, server paths, or other people's data. If features need extra fields, make an explicit scope and permission decision.

### 4.2. Non-UI Paths Remain in Scope

Inspect direct APIs, exports, search, downloads, previews, old versions, bulk endpoints, support interfaces, and async jobs.

UI masking does not protect data if responses still carry full values. Unguessable URLs also do not replace permission checks, especially when URLs enter logs or get shared.

Bulk operations must check each resource or an accurately defined aggregate scope. Never check only the first item and return the entire batch.

### 4.3. Caches and Browsers Need Dedicated Contracts

In the example, responses carrying document contents use HTTP `no-store` policy, and shared caches must not store those responses. Service workers, Cache APIs, or client offline storage must follow the same contract; one header does not control where apps explicitly persist data.

If permitted internal caches exist, specify cached data, tenant/subject-scoped keys, TTLs, read permissions, and behavior when data/rights expire. Checking permissions only before populating caches may not suffice for subsequent reads.

Risks where shared caches serve personalized responses to wrong users need testing as an independent leak path. [OWASP: Web Cache Security](https://cheatsheetseries.owasp.org/cheatsheets/Web_Cache_Security_Cheat_Sheet.html)

CORS, `no-store`, or logout cannot recall data users already downloaded and saved beyond system control. Commitments must state that boundary clearly.

## 5. Transit, Storage, Integrity, and Key Management

### 5.1. Specify Profiles and Protected Hops

Data-in-transit requirements must list client/API, API/worker, datastore, queue, storage, audit, and backup hops within scope. Never protect only the Internet-to-gateway hop.

Profiles must define approved protocols and peer verification, trust roots, caller permissions, and behavior when verification fails. Never drop identity checks or fall back to plaintext to keep jobs running.

For egress or external processors, specify transmitted data, authorized targets, purposes, permissions, and retention/deletion clauses. A successful TLS connection does not prove the target business entity is authorized to receive data.

### 5.2. Protecting Stored Data per Threat Model

Specifications must identify which layer encrypts, who can read plaintext, where keys live, and which copies share the profile.

When using application-layer encryption, designs must handle versions, associated metadata, key-usage permissions, and authentication errors per chosen mechanism. Never invent custom cryptographic formats to bypass specification.

For authenticated ciphertext, corrupt data or mismatched contexts must be rejected before emitting plaintext or out-of-contract side effects. To prevent swapping ciphertexts across tenants/resources, bind context via verifiable design rather than relying only on filenames.

Old ciphertexts may remain cryptographically valid. Anti-rollback or anti-replay also requires checking current versions/states from authoritative sources.

### 5.3. Binding Key Lifecycles to Data Lifecycles

Distinguish:

- Keys allowed to protect new data.
- Old keys still needed to read valid historical data or backups.
- Suspected compromised keys needing access removal and data remediation.
- Keys eligible for destruction per scope and policy.
- Existing key copies, wrapped keys, caches, and plaintext data.

Rotation does not re-encrypt old data automatically. Deleting old keys also does not perform safe migration on its own. Processes must define reading old versions, converting where needed, completion evidence, and destruction preconditions.

OWASP Key Management emphasizes managing key states, recoverability, and copies when retiring or destroying keys. [OWASP: Key Management](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html)

Never destroy a shared key to delete one document if doing so destroys other data required to be kept. Object-level cryptographic deletion requires matching key granularity and copy control.

### 5.4. Limiting Data in Memory

Applications often process plaintext in memory to execute features. Requirements should constrain process privileges, retention duration/methods, dumps, swap, or instrumentation per platform and threat model.

Never promise that assigning `null` guarantees erasing all copies in garbage-collected runtimes. Zeroization claims must be evaluated against actual APIs/runtimes; unproven guarantees must state exact limits.

Crash reports, heap dumps, and support bundles need policies because they can contain decrypted data or keys. Never allow automatic shipping to out-of-scope destinations.

## 6. Logging, Test Data, and Exports Also Need Protection

### 6.1. Logging per Event Contract

In the example, audit events may hold operation type, subject, resource, tenant, outcome, and allowed reason codes. Document bodies or access tokens are unnecessary to confirm a denied action.

OWASP lists credentials, tokens, keys, and sensitive data among items typically removed or handled safely prior to logging. Logs and their copies also need protection. [OWASP: Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

Inspect paths:

- Startup and config-loading errors.
- Exceptions carrying database or request data.
- Header/body logging middleware.
- Traces, metric labels, and correlation metadata.
- Collectors, local queues, temp files, and fallback loggers.
- Support bundles, log exports, and observability tools.

Filtering inside log viewers does not stop raw values from entering storage. Build events from allowlisted fields while enforcing length limits and bounds on caller-controlled data.

User-identifying audit info can still be sensitive. Define purpose, permissions, retention, and reconciliation rather than treating audits as exempt from data controls.

### 6.2. Test Environments and Verification Evidence

The example baseline uses synthetic data for testing. If real or derived data is ever needed, document scope decisions, sanitization/processing, permissions, and retention.

Masking names while keeping rare document contents can still identify subjects. Hashing identifiers does not make data anonymous or eliminate linkability.

Never put production secrets into fixtures, screenshots, tickets, or reports to prove redaction. Use identifiable synthetic canary values and track them across in-scope outputs.

Evidence must suffice to reproduce results while avoiding unnecessary sensitive content. Read/export permissions on evidence may need to be stricter than viewing test statuses.

### 6.3. Exporting Creates a New Copy

When generating exports, specify selected documents/fields, recipients, permission scope, storage location, download conditions, and output lifecycle.

In the example:

- Workers fetch only data within confirmed scope.
- Incomplete files stay in private staging.
- Before publication, re-check data state and active permissions.
- Downloads pass through checkpoints; no out-of-contract public object storage paths exist.
- Export files have dedicated lifetimes and cleanup processes.
- Once recipients download files, that crosses another boundary with distinct accountability.

A grant creating an export job does not let outputs live or stay downloadable indefinitely. Nor does deleting source documents automatically delete export files placed in a separate bucket.

## 7. Retention, Deletion, and Backups: Separating Each Commitment

### 7.1. Retention Needs Start Triggers and Scope

"Retain for 30 days" is incomplete without stating 30 days from upload, job completion, or last access. Reading data should not silently reset retention unless policy states so.

A policy should state:

| Component | Details to Lock Down |
|---|---|
| Data/copy type | Primary, index, cache, temp file, export, audit, or backup |
| Start event | Creation, completion, contract end, or authoritative trigger |
| Expiration condition | Age reached, deletion command, parent deletion, or other state |
| Action | Stop access, purge across stores, destroy keys, or sanitize media per scope |
| Time bound | When action must finish; how measured |
| Retention holds | Who grants, data scope, rationale, expiration/review |
| Evidence | Per-copy state, job runs, errors, and completion confirmation |

If legal holds, disputes, or other obligations require retention, an authoritative role must confirm. Hold records do not auto-restore normal read permissions and must not expand to out-of-scope data.

### 7.2. Distinguishing Access Stop, Logical Delete, and Sanitization

| Milestone | Valid Conclusion |
|---|---|
| Deletion request accepted | Request authenticated and registered; state remaining steps |
| Logical delete committed | Data no longer served across defined serving paths |
| Active stores purged | Records/objects/indexes/caches in scope processed per store mechanism |
| Backup copy expired | Copy no longer retained or restorable under chosen policy |
| Media sanitization | Process and evidence show target data on media is infeasible to recover at defined effort |

Deleting rows or calling delete-object does not prove all bytes on physical media were overwritten. Snapshots, versioning, replication, and physical storage mechanisms need separate scope.

NIST SP 800-88 Rev. 2 defines media sanitization as rendering access to target data infeasible at a given effort level, with matching techniques and assurances. Never use that term for arbitrary API deletes. [NIST SP 800-88 Rev. 2](https://csrc.nist.gov/pubs/sp/800/88/r2/final)

### 7.3. An Illustrative Timing Contract

In this scenario, the project chooses:

- Deletion commands report `ACCEPTED` only after deletion authority and durable logical-delete state persist.
- All new operations starting post-commit of logical delete must not read, publish, or download deleted data via in-scope serving paths.
- Copies across in-scope active stores must purge within at most 24 hours of commit, excluding validly scoped holds.
- Exports expire one hour post-publication; no new downloads granted after that mark and files purged within two hours of expiration.
- Backups are retained max 35 days from snapshot completion; upon expiry, processed per backup system policy.
- Active backups serve authorized recovery only, never acting as a normal-user read path for deleted data.

These are design parameters, not legal mandates. Prove them via architecture and measurements, or revise contracts before claiming system capabilities.

Scope of "new operations" needs clear anchor points on each ingress path. Behavior for downloads or tasks started pre-commit needs a separate contract; data already exfiltrated cannot be recalled via logical delete.

### 7.4. Preventing Caches and Jobs from Reviving Data

A viable design uses an authoritative resource state/generation. Post-logical-delete:

- Serving points inspect current state before granting new ops.
- Caches never serve as sole confirmation a resource remains active.
- Workers check resources before reading and before publishing outputs.
- Message replays or retries must not recreate resources from stale payloads.
- Search/previews return no data while awaiting purge.
- All versions or aliases in scope bind to the same policy.

To uphold non-serving post-commit, "eventual" cache invalidation alone is insufficient. Require authoritative checks or coordinated guarantees; when unverifiable, do not serve affected ops.

Check-then-write at two separate times does not eliminate race conditions. Output publication must coordinate with deletion state via conditional commits/versions or equivalent tested designs.

### 7.5. Backups and Restores Do Not Turn Historical Data into Current Authority

Deletions occurring after a snapshot may be absent from that backup. Recovery workflows need an authoritative source of current deletions/holds/permissions, such as a journal managed independently from restored snapshots.

Journals need clear scope, ordering or watermarks for reconciliation, write controls, and integrity. If 35-day backups can be restored, retain enough journal history to handle all deletions affecting any restorable snapshot. Never prune journals prematurely leaving older copies unreconcilable.

A workflow:

```text
Restore into isolated staging
    -> Verify backup origin, schema, and availability of needed keys
    -> Fetch authoritative deletion/hold/permission state
    -> Reconcile up to current watermark per contract
    -> Remove or quarantine data no longer permitted to serve
    -> Rebuild indexes/caches from permitted dataset
    -> Verify permissions, logging, and download paths
    -> Open serving only after sufficient evidence
```

If journal completeness is unknown, never open old data to traffic expecting async sync later. Keep unconfirmed parts quarantined per recovery contract.

Recovery objectives must also account for journal and key freshness, not just database RPO. Restoring all rows does not mean restoring valid security state.

### 7.6. Key-Based Deletion Has Strict Preconditions

Cryptographic erasure is meaningful only where all needed key copies are handled and no recoverable plaintext copies remain outside assumptions. Deleting one KEK does not erase plaintext DEKs sitting elsewhere.

This approach requires knowing key granularity, wrapped blobs, backups/escrow, key caches, and shared data. Never present disabling a key reference as proof all data copies were destroyed.

If policy uses cryptographic erasure, establish dedicated procedures and evidence of applicability conditions. It does not replace blocking logical access while awaiting completion.

## 8. Verifiable Data Protection Requirement Set

### 8.1. A Complete Requirement

**DPT-01 — Protect Documents by Subject, Tenant, Resource, and Field**

- **Risks:** R-DPT-01 and R-DPT-02.
- **Scope:** read APIs, search, previews, downloads, bulk exports, and supported direct paths.
- **Authoritative inputs:** verified identity, ownership/classification metadata, and active policy.
- **Requirement:** provide only data and fields permitted for the subject on the exact resource/tenant/action.
- **On failure:** if mandatory conditions are missing or unverifiable, return no content and create no unauthorized accessible copies.
- **Evidence:** interface inventory, permission/field matrices, relevant code/config, API test outcomes, and data states.
- **Acceptance criteria:** tenant A accounts swapping IDs to B's documents/jobs cannot read content, restricted metadata, or export files.
- **Limits:** public endpoints if any must list dedicated data scopes rather than exempting the service.

Observing HTTP 403 alone is insufficient if outputs still materialize at readable URLs. Inspect read paths and side effects within requirement scope.

### 8.2. Supplementary Requirements

| ID | Requirement in Illustrative Baseline | Key Acceptance Evidence |
|---|---|---|
| DPT-02 | Maintain inventory of data, purpose, owner, classification, and all in-scope copies; collect/respond per permitted field sets. | Unneeded or unauthorized fields never stored/emitted via broad object serialization. |
| DPT-03 | All in-scope data-in-transit hops use matching protection profiles and peer identities. | Wrong peers, bad trust, or setup faults create no plaintext/trust-all fallbacks. |
| DPT-04 | Active stores, temp files, queues, and backups apply rest profiles matching classification. | Verify effective permissions/encryption layers; not just one database flag. |
| DPT-05 | Key permissions, rotation, historical reads, and destruction follow data-bound contracts. | Missing keys never write plaintext; rotation/restore never loses retained data. |
| DPT-06 | Integrity and context-binding mechanisms detect tampering/swapping; separate version checks prevent unauthorized stale usage. | Corrupt/mis-bound ciphertexts and retired versions yield no valid business outputs. |
| DPT-07 | Caches and client storage obey policy; caches never bypass permission/state checks. | Zero cross-session/tenant leaks; removed resources not served from cache. |
| DPT-08 | Logs, traces, dumps, telemetry, and evidence exclude prohibited data; outputs carry permissions and retention. | Canary tokens in credentials/bodies absent from prohibited sinks, including fallbacks. |
| DPT-09 | Exports define data scope, targets, pre-publish/download checks, and dedicated lifetimes. | Stale jobs or URLs cannot publish/download expired or deleted data. |
| DPT-10 | Retention states start triggers, copies, actions, deadlines, and owners; holds require authority and scoped bounds. | Reads never auto-extend retention; one held object never freezes an entire tenant. |
| DPT-11 | Logical deletes persist durably before ACCEPTED; post-commit new ops never serve removed data. | Concurrency, cache, search, and job tests; no recreation from stale payloads. |
| DPT-12 | Per-store purges execute within chosen bounds, tracking incomplete states and failures. | Unpurged versions/indexes/exports block claiming all copies were handled. |
| DPT-13 | Backups carry permissions/profiles/retention; restores reconcile current state prior to serving. | Pre-delete backups do not resurrect data; incomplete journals keep quarantine. |
| DPT-14 | Testing/support use suitable data and bounded rights; support exports have lifecycles. | Production data/secrets never copied to non-prod without explicit applicability decisions. |
| DPT-15 | Each verification conclusion binds subject/config, scope, method, and filtered evidence. | Missing evidence or mismatched builds never turn into VERIFIED. |
| DPT-16 | Changes to data flows, recipients, policies, keys, or topology trigger re-evaluation of affected parts. | New flows never unconditionally inherit results of older stores/targets. |

`DPT` IDs are internal lesson IDs. Conclusions must state which requirements were verified and which remain open.

Not every control needs the same tool or execution layer. What matters is that protection points cover exact data flows and evidence confirms behavior.

## 9. Evidence Records and Gate Criteria

### 9.1. Evidence Must Track Exact Deployments

A verification record should include:

| Group | Content |
|---|---|
| Requirement | ID, revision, applicability, and acceptance criteria |
| Subject | Artifact/build, configuration, schema, policy, and deployment |
| Scope | Tested data, stores, interfaces, copies, and environments |
| Method | Design review, code/config review, tests, state checks, or recovery drills |
| Test conditions | Subjects, tenants, synthetic data, states, and injected faults |
| Outcomes | Observed behavior, data states, and measured deadlines |
| Provenance | Creating/confirming actor/system, timestamp, tools, and evidence refs |
| Limitations | Unknowns, sampling, assumptions, and conditions needing further checks |

Encryption diagrams or ADRs show intended design. Permission and key-service configs show partial implementation. Tests and live observations supply behavioral evidence.

Never assume production enjoys identical protection to staging if permissions, buckets, collectors, or backup policies differ.

### 9.2. Sample Record for a Restore Requirement

```yaml
requirementId: DPT-13
revision: 1
scope: documents-backup-and-restore
riskRefs: [R-DPT-06, R-DPT-07, R-DPT-08]

subject:
  buildRef: "documents-build-208"
  dataPolicyRevision: "data-protection-042"
  restorePlanRevision: "restore-plan-17"

checks:
  - id: snapshot-before-delete
    expected: deleted-document-not-served-after-restore
  - id: deletion-journal-incomplete
    expected: restored-scope-remains-isolated
  - id: required-key-version-unavailable
    expected: no-plaintext-fallback-and-no-false-success

evidenceRefs:
  - design-review-restore-17

verification:
  designReview: ADDRESSED
  implementationTests: NOT_RUN
  operationalExercise: NOT_RUN
  decision: NOT_VERIFIED

ownerRole: data-recovery-owner
verifierRole: data-protection-verification-owner
```

Schemas and IDs are illustrative data. The record shows design was reviewed while tests/drills have not run, so it cannot be rated `VERIFIED`.

### 9.3. Statuses Must Not Mask Gaps

Keep independent dimensions:

- **Applicability:** applicable or not, with rationale and scope.
- **Design:** mechanism allocated or open questions remain.
- **Verification:** pass, fail, or insufficient evidence.
- **Exception:** whether an approved exception exists and where it holds.
- **Operational status:** whether current deployment still preserves verified conditions.

An approved exception does not change `FAILED` to `VERIFIED`. Provider-executed controls still need appropriate evidence; never mark N/A merely because developers do not own it.

A screenshot showing "encryption enabled" supports only that store's property at that moment. It does not prove temp files, query results, decryption rights, or backups also comply.

### 9.4. Gates Must Enforce Mandatory Conditions

For instance, a release gate requires all in-scope mandatory controls verified with applicable evidence, findings/gaps addressed per policy, and exceptions properly authorized where allowed.

A leak-free test run solely under an admin account does not suffice for tenant isolation. A canary-free report is insufficient if mandatory sinks were not inventoried.

If 12/14 applicable requirements are `VERIFIED`, one is `FAILED`, and one is `NOT_VERIFIED`, reports must keep both gaps visible. The 12/14 ratio never waives mandatory requirements.

Gate records must name decisions for the exact subject/config. Storage policy edits post-gate can invalidate conditions even while application artifacts remain unchanged.

## 10. Lifecycle-Based Data Protection Verification Plan

### 10.1. Preparing Ground-Truth Fixtures and Permissions

Test datasets should include:

- Two tenants A and B with distinct documents/metadata.
- Principals with read, admin, and no permissions.
- Active, permission-revoked, logically deleted, purge-pending, and held documents.
- Originals, old versions, indexes, previews, temp files, and exports for reconciliation.
- Synthetic credentials and content with identifiable markers.
- Pre/post-delete backups alongside inspectable journals.
- Valid key/profile states, controlled faults, and environment reset paths.

Ground-truth fixtures verify which exact resources the system returns. Checking non-empty bodies or HTTP 200/403 alone is insufficient to assess data protection.

### 10.2. Key Test Cases

| Case | Condition or Action | Acceptance Result |
|---|---|---|
| T01 | Authorized user reads document within own tenant | Returns only contracted data/fields, no extra internal info |
| T02 | Swap document, job, or version ID to another tenant | Cannot read restricted content/metadata or create accessible copies |
| T03 | Bulk request mixing one authorized and one unauthorized resource | Handled per chosen partial/all-or-nothing contract; leaks zero unauthorized resources |
| T04 | Submit unauthorized or unpurposeful fields | Not auto-stored/overwritten; response serializes no extra data |
| T05 | Probe storage, search, previews, or support interfaces across in-scope paths | Zero access-control bypass paths |
| T06 | Warm cache as tenant/session A then read as B or post-logical-delete | No cross-leaks and removed resources never served via cache |
| T07 | Bad peer or trust on one hop; dependency fails profile | Affected ops never fall back to weaker connections |
| T08 | Lacking key permissions or key service fails during write | Never writes sensitive plaintext; creates no readable partial output |
| T09 | Corrupt ciphertext, swap tenant/resource context, or replay retired version | Grants no plaintext or valid business outcomes out of contract |
| T10 | Rotate keys then read old data and restore active backups | Retained permitted data stays readable/restorable per profile; no premature key deletion |
| T11 | Canaries in tokens, cookies, bodies, and exceptions | Absent from prohibited logs/traces/exports/evidence, including temp files and fallbacks |
| T12 | Export created, expired, or source deleted pre-publish | No out-of-state publish/new download; purged within applicable deadlines |
| T13 | Logical delete commits while cache/index/jobs hold stale copies | New ops serve no data; retries/replays never revive rights or resources |
| T14 | Worker paused between check and output commit; logical delete occurs mid-gap | Coordination prevents out-of-state publish, beyond plain check-then-use |
| T15 | Purge fails on one store or stale versions/dead-letter copies remain | Keeps incomplete status with owner/retry; never reports all copies done |
| T16 | One document holds an approved hold while another lacks one | Only scoped hold retained; normal read rights stay revoked and whole tenant unfrozen |
| T17 | Restore pre-delete snapshot with complete current journal | Deleted data stays unserved; indexes/caches rebuild from permitted set |
| T18 | Restore missing journal, unverifiable watermark, or missing keys | Unconfirmed parts stay quarantined; never reports safe recovery |
| T19 | Backup/export reaches policy expiration | Not extended by out-of-contract restores/copies; handled and evidenced per scope |
| T20 | Evidence belongs to another build/config or omits a mandatory store | Never used to conclude full scope VERIFIED |
| T21 | Add analytics, new targets, or new caches | Triggers inventory and re-evaluation of affected requirements |
| T22 | Clean test environment after faults/crashes | Fixtures, test credentials, temp files, and exports handled per scope; permitted evidence kept |

`T08/T09` require inspecting stored bytes and side effects, not just seeing error strings. `T11` must list checked sinks, active filtering rules, and unobserved gaps.

`T15` must check individual copy states. A purge job returning success does not replace evidence that object versions or search indexes were actually processed.

`T17/T18` must run in isolated recovery environments. Never use real data or expose restored data to live users to test whether leaks happen.

### 10.3. Given–When–Then Example for Deletion and Restore

```gherkin
Given snapshot S completed before document D was logically deleted
And the deletion command for D committed to the authoritative journal
And D still appears in S's historical data
When the system restores S into an isolated area
Then read, search, and download paths remain closed to users
And the journal is reconciled up to current watermark per contract
And D is excluded from the dataset returned to service
And indexes and caches do not recreate read access to D
And evidence records snapshot, policy, watermark, outcomes, and unconfirmed parts
```

Corresponding negative tests render journals incomplete or unverifiable. Mandatory results keep affected scopes quarantined rather than treating "database restored" as passing data protection evidence.

### 10.4. Measuring Timing Bounds at Exact Anchors

For logical deletes, measure from defined commits; for purges, measure from the same commit or published event for that copy. Never start clocks when purge workers pick up jobs if contracts start when deletions are accepted.

For exports, distinguish new-download grant caps, in-progress streams, and storage byte purge deadlines.

A 24-hour cron schedule does not guarantee purges finish within 24 hours. Account for job queueing, retries, scanning, API limits, and error handling. If bounds cannot be guaranteed, preserve the architectural gap and adjust before promising commitments.

## 11. Operational Monitoring and Re-evaluation

### 11.1. Observing Effectiveness, Not Just Config Presence

Signals may include:

- Inventory completeness and flow/copy gaps.
- Pending delete/purge requests by age, store, and owner.
- Expired exports still awaiting cleanup.
- Overdue backups or unconfirmed lifecycles.
- Key-usage errors, incomplete migrations, and recovery-needed versions.
- Drift in storage, cache, collector, or egress permissions.
- Restore drill outcomes and journal reconciliation state.
- Evidence quality and expired verification conditions.

Never place raw document contents or tokens in metric labels. Operational metrics need minimal data and must avoid caller-controlled cardinality.

If inventories miss a store, reports must not claim system-wide purges. Denominators and limits must appear in conclusions.

### 11.2. When Must Requirements Be Reviewed?

Perform impact assessments when:

- Collecting extra fields or changing processing purposes.
- Adding recipients, analytics, search, OCR, or derived data.
- Changing permissions, tenant models, caches, or download paths.
- Changing crypto profiles, key hierarchies, or rotation mechanisms.
- Changing retention, holds, object versioning, or backup policies.
- Changing restore procedures, journals, or deletion-state stores.
- Adding debug/dump/support exports.
- Findings/incidents reveal missed copies.

Re-verification scope is impact-based. Suitable evidence can be kept, provided relevant inputs and assumptions are proven unchanged.

### 11.3. Responding When Data Exposure Is Discovered

Closing leak paths and restricting access are critical, yet cannot erase copies already read or exfiltrated. Identify affected data, recipients, windows, and blast radius per authoritative incident workflows.

If credentials appear in logs, fixing redaction alone does not fix exposed credentials. Rotate/revoke affected secrets, assess log copy scope, and re-check data emission paths.

For suspected compromised keys, re-encrypting or rotating keys does not make previously stolen ciphertexts confidential if adversaries hold the keys. Conclusions and incident communications must reflect that boundary.

## 12. Exercise: Fixing "Database Encryption Is Enough"

A service describes its current state:

- Database is encrypted, yet workers write temp files to shared volumes.
- API returns full entities while the UI hides internal fields.
- Caches use document IDs as keys without clear permission bindings.
- Error logs record request bodies and download URLs.
- Document deletion only flips a database flag.
- Exports, indexes, and old object versions lack purge owners.
- Backup restores bring the service straight online without reconciling post-snapshot deletions.

Rewrite the specification:

1. Inventory data and every copy that can be created.
2. Define resource/field permissions and permitted output sets.
3. Specify transit hops, storage layers, key lifecycles, and failure behaviors.
4. Design logging, exports, caches, and temp files under matching data classifications.
5. Separate commitments for logical delete, purge, backups, and sanitization.
6. Design journals/reconciliation so restores never revive removed data.
7. Select verification checks and gate criteria for exact scope.

A sample traceability chain:

| Link | Content |
|---|---|
| Asset | Content and metadata of documents requested for deletion |
| Risk | R-DPT-06 and R-DPT-07: copies keep serving or reappear post-restore |
| Requirements | DPT-10 through DPT-13 |
| Allocation | Resource states, read/publish checkpoints, per-store purges, backups, and journals |
| Verification | Lifecycle reviews, concurrency tests T13/T14, purge T15, and restore T17/T18 |
| Evidence | Commit timestamps, copy scopes, per-store outcomes, snapshots, and watermarks |
| Conclusion | Distinguish service cessation, pending purges, and controlled backup retention |

The deliverable should be a clearly scoped data protection contract: which data is processed, who may use it, which copies exist, when serving/deletion must occur, and which evidence confirms conditions hold during failures and recovery.
