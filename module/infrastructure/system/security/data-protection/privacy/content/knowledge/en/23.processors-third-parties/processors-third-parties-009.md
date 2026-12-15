# Terminating Cooperation and Returning Data

A learning platform engages a SaaS vendor for email delivery and learner support. After two years, the organization switches to a new vendor. The old contract expires; admin accounts are closed; the vendor emails “Service cancellation completed.” Yet learner data can still remain in CRM tables, backups, export files, logs, caches, queues, subprocessors, and training or analytics datasets if previously used out of scope. If accounts close before data are retrieved, the organization may even **lose the ability to fulfill data subject rights or recover legitimate learning records**.

**Terminating cooperation and returning data** (*vendor/processor offboarding, data return and deletion*) is the controlled process of terminating processing authority, returning permitted data to authorized parties, preventing unauthorized onward use, handling remaining copies, and obtaining reconciliation evidence. It is not a “Cancel Subscription” click, not a single `DELETE` statement, and not a license to keep copies indefinitely just in case they are needed later.

This lesson belongs to the **Processors and Third Parties** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. The entire workflow must align with personal data lifecycle privacy: purpose and role specification, collection minimization, transparent notice, Privacy by Design, use/sharing limits, subject rights, retention and deletion, and impact assessment on major changes.

> **Principle:** **Contract ended ≠ data gone; returned ≠ all copies deleted; request acknowledged ≠ completed.** You must know **which data, whose data, who decides, where they sit, where they return, why anything remains kept, when usage stops, who confirms, and what evidence suffices to close the work**.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish service termination, halting processing, data return, deletion/destruction, restriction of processing, and retention under valid obligations.
2. Identify actual roles of **data controller, controller-and-processor, data processor, independent controller, and subprocessor**; know when return/delete instructions apply.
3. Explain core responsibilities of parties under **Vietnam's Personal Data Protection Law** and processing contract requirements under **GDPR Article 28(3)(g)** where applicable.
4. Build an **exit plan** and data inventory spanning databases, SaaS, object stores, logs, queues, caches, exports, analytics, AI, subprocessors, and backups.
5. Decide per dataset: **return, delete, return then delete copies, retain under restriction for legal duty, or process as aggregated/de-identified under conditions**.
6. Design contracts and termination clauses specifying controller choice, formats, SLAs, transition-window access, deletion methods, confirmations, and audit rights.
7. Execute secure exports/migrations ensuring completeness, integrity, accuracy, provenance, and importability into a new vendor.
8. Cut off IAM/API access, tokens, webhooks, service accounts, network routes, subprocessors, and unpermitted ongoing data flows.
9. Handle open subject rights, consent changes/withdrawals, rectification/deletion requests, and unresolved incidents during transition.
10. Test, collect independent evidence, track retention exceptions, and report **partial/verified/blocked** statuses rather than claiming deletion succeeded unverified.

## 2. Concepts That Must Not Be Equated

| Concept | What Actually Happens | What Does **Not** Automatically Happen |
| --- | --- | --- |
| Contract termination | Service relationship changes/ends per agreement | Data do not vanish automatically |
| Closing SaaS account | Users can no longer log in | Backups/logs/subprocessors are not auto-deleted |
| Halting new data sends | Connectors disabled or endpoints blocked | Legacy data at destination remain unhandled |
| Returning data | Authorized party receives scoped dataset | Vendor-side copies are not necessarily deleted |
| Deletion/destruction | Records/copies handled by assessed method | Does not automatically affect all locations |
| Restriction of processing | Data may remain yet cannot be used for restricted purposes | Not identical to total deletion |
| Retaining for legal duty | Strictly needed subset held on valid applicable basis | Cannot be reused for arbitrary other purposes |
| De-identification | Techniques applied to reduce/remove identifiability under conditions | Renaming or hashing IDs is not necessarily anonymous |
| Request completion | Verified results across scoped destinations | Cannot be inferred solely from HTTP 200 |
| Deletion certificate | Executing party supplies confirmation/technical statement | Proves little if scope is vague |

### 2.1. Two Opening Questions

**Who holds authority to decide the fate of the data?** Decision authority cannot be deduced from who owns the servers or who pays invoices. Roles and legal conditions govern who issues instructions, who must execute, and which data fall in scope.

**Where do the data actually live?** A `contacts` table does not represent all exported copies. Without a data map, never issue “all deleted” announcements or sign off on closure.

## 3. First Establish the Correct Party Roles

| Relationship | Learning Example | What to Check on Termination |
| --- | --- | --- |
| **Controller → processor** | School hires platform to process accounts on instructions | Contractual/statutory return/delete terms and copy checks |
| **Controller and processor** | Platform determines purposes and operates directly | Remains directly accountable for each activity and dataset |
| **Independent controller ↔ independent controller** | School and credentialing body use outcomes for separate purposes | Never apply processor clauses mechanically; check separate duties and agreements |
| **Joint controllers (where present)** | Two entities jointly decide essential purposes/means | Allocate duties, subject rights, and post-termination data handling |
| **Processor → subprocessor** | Platform engages email API and cloud storage | Flow-down obligations/measures and completion evidence |
| **Employees/contractors** | Outsourced staff accessing tickets | Revoke access, wipe device copies, enforce post-contract confidentiality |
| **Data seller/sharing partner** | Partner transferred profiles for independent processing | Prove grounds to keep/use; statutory coordination channels |

**Contract titles do not decide everything.** A vendor labeled “processor” that trains proprietary products on learner info for its own purpose may carry different roles and liabilities for that activity. Classify **per specific activity**, not one blanket vendor label.

### 3.1. Who May Issue Return/Delete Instructions?

For a processor acting on a controller's behalf under GDPR, **Article 28(3)(g)** requires contractual terms obligating the processor, **at the choice of the controller**, to delete or return all personal data after processing services end and delete existing copies, unless Union or Member State law requires storage. This provision **is not an automatic right to order an independent controller to delete its own data**.

In Vietnam, inspect the processing agreement, purposes, controller and processor obligations, and current statutes governing deletion, destruction, and retention. **Never assume GDPR clauses apply verbatim to every contract in Vietnam.**

## 4. Vietnamese and GDPR Legal References to Compare

### 4.1. Vietnam Personal Data Protection Law

**Law No. 91/2025/QH15** takes effect from **January 1, 2026**. Provisions worth checking for an offboarding plan:

- **Article 4:** personal data subject rights and related limits/conditions; ending a vendor never terminates subject rights.
- **Article 14:** rules on **deleting, destroying, and de-identifying personal data**, covering cases such as fulfilled processing purpose, expired retention, or valid requests/decisions/agreements meeting legal conditions. Read full clauses and exceptions before applying each ground.
- **Article 15:** provisions on providing personal data; transferring during migration remains an activity requiring check of conditions, purposes, and recipients.
- **Article 19:** conditions for processing without consent; never assume “contract ended, so keep data for research” qualifies as an exception.
- **Article 37:** duties of data controllers, processors, and controller–processors, emphasizing processing agreements, contractual compliance, safeguards, coordination, and protecting subject rights.

**Decree 356/2025/ND-CP** details implementation of the Law. When operationalizing, check current articles covering purposes, impact assessment filings, processing roles, subject rights, sensitive data, transfers, and safeguards if applicable.

**Key academic point:** sector regulations may mandate keeping vouchers, accounting files, transactions, certificates, or records for other duties. Substantiate **legal basis and retention scope per category**, never assuming every log or vendor backup stays forever.

### 4.2. GDPR Where Actually Applicable

- **Article 5:** purpose limitation, minimization, storage limitation, integrity/confidentiality, and accountability.
- **Articles 6/9:** legal bases/conditions if processing continues or shifts.
- **Articles 12–22:** subject rights requiring continued coordination during transition.
- **Article 17:** right to erasure under specific conditions and exceptions; distinct from end-of-processing contract deletion.
- **Article 28(3)(a), (e), (g), (h):** documented instructions, rights assistance, return/delete, and providing compliance/audit information.
- **Article 28(4):** subprocessing and flowing down corresponding contractual obligations.
- **Article 32:** risk-appropriate security across return, deletion, and restricted retention.
- **Chapter V:** if migration/transfers to third countries fall in scope, evaluate corresponding transfer conditions.

**Distinguish two deletion grounds:** deleting at processor contract end under Article 28(3)(g) and fulfilling an individual erasure request under Article 17 can overlap yet **do not replace each other**.

### 4.3. Data Protection Authority Guidance

**EDPB Guidelines 07/2020 on the concepts of controller and processor** explain that the controller should specify the choice between return or deletion in the contract or documented instructions; terms should allow changing that choice pre-termination via defined process; upon deletion, it must happen securely and be confirmed within an agreed timeframe and manner. Remaining copies must respect statutory retention exceptions. This provides a solid blueprint for **verifiable exit clauses**, far beyond a single line saying “vendor shall delete data on termination.”

## 5. Triggers for Offboarding

Offboarding is not triggered solely by contract expiration. Triggers include:

1. Contract expiration or non-renewal.
2. Early termination per contract terms.
3. Changing or closing a processing purpose.
4. Retiring a feature or leaving a vendor over cost/quality.
5. Discovering vendor security or privacy non-compliance.
6. Vendor insolvency, merger, or ownership change.
7. Switching cloud, AI API, email, CRM, LMS, or testing providers.
8. User withdrawing a choice or a dataset's purpose ending.
9. Request or order from a data subject or competent authority.
10. Replacing a subprocessor while the primary processor remains.
11. One tenant/school leaving while other tenants continue.
12. Contract stays active yet one processing workstream must halt.
13. Incident forcing connector shutdown or credential revocation.
14. Team ending an AI pilot while the model/vendor retains sent data.

**A trigger may affect only one purpose, tenant, or dataset**, not every customer or database. Never accidentally delete other organizations' data when only one school exits.

## 6. Full Lifecycle: Design Exit from Contract Signing Day

```mermaid
flowchart LR
    A["Assess vendor and purpose"] --> B["Contract/DPA + exit clause"]
    B --> C["Go-live and update inventory"]
    C --> D["Operations + subject rights"]
    D --> E["Termination / purpose-change notice"]
    E --> F["Choose return / delete / bounded retain"]
    F --> G["Halt new flows + lock scope"]
    G --> H["Export and verify integrity"]
    H --> I["Import/cutover at valid target"]
    I --> J["Delete/restrict old copies, incl. subprocessors"]
    J --> K["Reconcile evidence and exceptions"]
    K --> L["Close access; track statutory retention"]
```

**Common mistake:** waiting until expiration day to ask whether the vendor supports exports; accounts lock out, losing grades, consent histories, or needed logs. Clean exits depend heavily on **clauses and architecture designed upfront**.

### 6.1. Distinguish Milestones

- **Notice date:** formal intent to terminate.
- **Freeze date:** halt new data scope or unscheduled changes.
- **Export window:** right to pull data in defined scope and format.
- **Validation window:** reconcile datasets and verify recoverability.
- **Cutover date:** new system becomes primary source/target.
- **Deletion/return deadline:** old-copy handling complete per agreement and law.
- **Evidence closure:** verifications, exceptions, and owners recorded.
- **Legal retention expiry:** separately retained items expire and undergo final disposal.

Milestones need **owners, amendment rules, and sourced SLAs**, avoiding inventing one statutory deadline for all vendors.

## 7. Data Inventory Before Demanding “Return Everything”

A list of DB tables is insufficient. Know every destination and derived form where data live.

| Data Category | Examples | Possible Residual Targets | Handling to Evaluate |
| --- | --- | --- | --- |
| Learner profiles | IDs, names, emails, classes | CRM, identity DB, SaaS profiles | Return exact fields; delete copies as required |
| Grades & certificates | Scores, cert IDs, grade edits | LMS, exports, data lakes | Provenance, versions, accuracy |
| Consent/preferences | Purposes, statuses, timestamps | Preference services, email vendors | Keep needed proof; sync states |
| Support tickets | Free text, attachments | Helpdesk SaaS, search indexes | May hold multi-person/sensitive data |
| Transactions & records | Payments, invoices | Payment partners, finance | Separate statutory retention obligations |
| Sensitive/children's data | Health notes or age info | Support, file storage | Restrict recipients and apply extra safeguards |
| Analytics raw/aggregate | Events, progress, segments | Warehouse/BI, caches | Check linkability, purpose, retention |
| AI features/embeddings | Vectors, scores, training samples | Feature stores, model logs | Check dataflows, deletion/retirement feasibility |
| Logs/metrics | IPs, emails in errors, payloads | APM, SIEM, vendor observability | Redaction/TTL and lawful exceptions |
| Temporary copies | CSVs, ZIPs, staging, DLQs | Object buckets, notebooks, queues | TTLs, rights, access controls |
| Backups/snapshots | Recovery copies and archives | Cloud regions, secondary regions | Backup lifecycle + restore controls |
| Subprocessor data | Email dispatch, CDN, hosting | Downstream vendor chains | Flow-down and proportionate confirmation |
| Derived outputs | Predictive reports, computed profiles | Product/marketing/AI | May still be personal data |
| Audit/contract evidence | Job IDs, approvals, hashes, records | Compliance systems | Minimization and separate retention |

### 7.1. Data Maps Must Show the Return Path Too

```mermaid
flowchart TD
    C["Controller / customer organization"] --> P["Primary processor: CRM/LMS"]
    P --> DB[("SaaS operational DB")]
    P --> LOG[("Logs, queues, caches")]
    P --> BAK[("Backups / snapshots")]
    P --> S1["Email subprocessor"]
    P --> S2["Cloud subprocessor"]
    P --> S3["Analytics/AI vendor if involved"]
    DB --> EX["Secure scoped export"]
    LOG --> LIFE["Retention/rights controls"]
    BAK --> LIFE
    S1 --> ACK["Subprocessor offboarding evidence"]
    S2 --> ACK
    S3 --> ACK
    EX --> V["Verified destination & import"]
    V --> REC["Reconciliation: returned + remaining copies"]
    LIFE --> REC
    ACK --> REC
```

If a vendor doesn't know which subprocessors or backup regions it uses, that is an **inventory/contract gap** to resolve—never mark “deleted in all locations” on unsupported assertions.

## 8. RACI: Who Decides, Who Executes, Who Confirms?

| Task | Coordinating Lead | Execution Support | Required Evidence |
| --- | --- | --- | --- |
| Termination decision | Business/vendor owner | Procurement, legal | Termination notice |
| Purpose/role classification | Privacy/legal + data owner | Vendor owner | Role/purpose assessment |
| Choose return or deletion | Authorized party per contract/law | Legal, data owner | Documented instruction |
| Build inventory/copy map | Data owner + engineering | Vendor, subprocessors | Datasets, locations |
| Freeze/revoke | Security/IAM | Integration owner, vendor | Token/access closure |
| Export & manifest | Data engineering/vendor | Security | Inventory, schema, digest |
| Import/reconciliation | New platform owner | Data quality, business users | Reconciliation/UAT |
| Handle open DSARs | Privacy/DSAR | Vendor, support | Case mapping/ack |
| Delete old copies | Vendor/lifecycle owner per role | Subprocessors | Scope-specific completion |
| Retention exceptions | Legal/records/privacy | Vendor, data owner | Specific ground, access, expiry |
| Confirm closure | Exit accountable owner | Privacy/security/QA | Evidence bundle and exceptions |

**RACI is a governance tool, not a determinant of statutory duties.** Separate the person executing deletion commands from the person approving retention exceptions where segregation of duties is needed.

## 9. Decision Matrix: Return, Delete, or Retain Under Restriction

One dataset may require combined actions:

| Scope | Example Decision | Verification Rationale |
| --- | --- | --- |
| Learner profiles for active courses | **Return** for platform migration, then handle vendor copies | Continuity, receiving authority, purpose |
| Old email vendor contacts | **Stop using + delete** at processor once open tasks clear | Service purpose ended |
| Records mandated by applicable law | **Keep strictly required subset** under restricted access | Specific clause/scope/duration |
| Marketing prediction data lacking purpose | **Halt and delete/restrict** per conditions | Never retain citing “research” blindly |
| Exported subject-rights copies | **Deliver to verified recipient**; temp files expire | DSAR and third-party protection |
| Logs for open incident | **Retain bounded subset if justified**; block ad use | Investigation/security, expiry |
| Vendor backups | **Handle per valid backup policy**; block restore resurrection | Physical deletion limits and retention |
| Genuinely anonymized dataset post-review | Apply regimes appropriate to law | Verify re-identification resistance first |
| Independent controller data | **Never force processor commands**; assess separate duties | Each side has its own bases and accountability |

### 9.1. Controller Choice Must Be Explicit

Where GDPR Article 28(3)(g) governs a processor relationship, the controller chooses **deletion or return of personal data**, and the processor handles existing copies accordingly unless EU or Member State law mandates retention. Practically, when choosing return, instruct **post-return copy deletion at the processor** per agreement/law, barring valid exceptions. A “data exported” email alone does not finish accountability.

### 9.2. Never Decide by Folder Name

An `archive_2025` bucket may hold learners from three tenants, consent records, and attachments. Never wipe the whole bucket when only School X leaves, nor preserve the whole bucket because one file sits under a legal hold. Partition and inspect **by record/tenant/purpose/retention class**.

## 10. Retention Exceptions: Real Boundaries, Not “Just in Case”

Sometimes portions of data must stay post-termination for statutory obligations or other valid grounds. Under GDPR Article 28(3)(g), the stated exception is when **Union or Member State law requires storage**; commercial wishes like “useful later” never qualify as an exception there. In other legal regimes, check actual statutes and contracts.

An **exception record** should state:

- Specific data categories/records, never vague “all customer data”;
- Affected subjects, accountable owners, legal entity, and tenant;
- Statutory or obligation basis, with verified legal citations;
- Bounded purpose of the retained copy;
- Retention deadline or termination criteria;
- Storage location, authorized viewers, and permitted operations;
- Bans on copying, onward transfers, and general visibility;
- How subject rights are handled during mandatory retention;
- Review schedule and disposal method once the exception expires;
- Evidence of isolation from routine commercial pipelines.

### 10.1. “Cannot Delete Backups Instantly” Is Not a Legal Exception by Itself

Backup architectures may make instant per-file deletion impractical; that is a **technical constraint requiring governance**, not automatic permission to keep using backup data. Enforce appropriate rotation periods, isolation, unauthorized-restore prevention, and post-restore rights/lifecycle re-application before serving data.

## 11. Exit Clauses in Contracts/DPAs Must Be Drafted Upfront

A clause saying “Delete data on termination” is too vague. Agreements must support operations and verification.

| Item | Clause/Criteria to Define | Evidence |
| --- | --- | --- |
| Triggers | Termination, expiry, purpose closure, vendor switch | Notice/case ID |
| Roles | Processor, other controllers, subprocessors | Role/dataflow appendix |
| Right to choose | Who chooses return/delete and how to update choice | Signed documented instruction |
| Scope | Data types, subjects, tenants, systems, copies | Data inventory/version |
| Return format | JSON/CSV/Parquet, schemas, attachments, metadata | Data contract and sample export |
| Secure transfer | Channel, encryption, auth, destination, ACK | Transfer manifest |
| Completeness | Row counts, referential integrity, dates/versions | Reconciliation/UAT |
| Freeze | Write-freeze window or delta sync | Cutover plan |
| Backups/logs | Retention, restrictions, restores, deletion methods | Backup plan, residual register |
| Subprocessors | Flow-down, contacts, and confirmations | Offboarding attestations |
| Security | IAM revocation, key rotation, zero-trust access | Access revocation evidence |
| DSARs | Assistance for open rights requests | Case ledger, handoff |
| Incidents | Notice, investigation help, post-termination handling | Contacts + incident process |
| Deletion/certification | Methods, scope, deadlines, signers, audits | Deletion evidence |
| Verification | Audit rights or confirmations per contract/law | Audit records |
| Exceptions | Statutory retention cases, isolation, expiry | Legal retention schedule |
| Costs | Export fees, migration help, final access window | Clear terms avoiding unreasonable obstruction |
| Disputes/non-cooperation | Escalation and continuity fallbacks | Governance/exit playbook |

**Avoid locking data into proprietary vendor-only formats** wherever feasible, portable, risk-reducing options exist. During procurement, prove sample exports work, check completeness, and test re-import.

## 12. Exit Plan and Execution Milestones

Illustrative **internal timeline** (not statutory deadlines):

| Phase | Deliverable | Gate Before Advancing |
| --- | --- | --- |
| T−60 days | Notice, owners, scope, data map, contract review | Roles and decision authority clear |
| T−45 days | Test export on synthetic data or valid subset | Schema/manifest/import verifiable |
| T−30 days | Cutover, subprocessor, and retention plans | Every destination has an owner |
| T−14 days | Data sync, rights-update evidence | Delta sync and DSAR mapping clear |
| T−7 days | Freeze non-essential edits; narrow integrations | No critical updates lost |
| T0 | Switch service flows; confirm recipients | Business continuity preserved |
| T+7 days | Reconcile gaps; restrict legacy paths | No new permissions issued at old vendor |
| T+30 days | Execute deletion/restriction per contract and law | Evidence complete / exceptions logged |
| Post-T | Track backup/legal retention exceptions to expiry | Never close prematurely |

Adjust milestones to system scale, contracts, law, and risk. **Never wait until contract expiry to start exporting**, yet avoid creating premature backup copies earlier than needed, which widens data exposure.

## 13. Return Data Contracts: Schemas and Metadata Must Be Usable

When returning grades, consent records, and tickets, a single flat CSV can strip **relationships, versions, histories, and semantics**.

An export contract should specify:

1. **Which data:** datasets, tables/objects, subject groups, data classes.
2. **Identifiers:** tenant, source ID, scoped user ID, mappings, dedup/merge rules.
3. **Authoritative provenance:** who created/edited records and which version.
4. **Schemas:** types, required fields, enums, encodings, timezones.
5. **Relationships:** learner ↔ course ↔ submission ↔ grade ↔ certificate.
6. **Histories:** grade changes, consent states, rights logs needed for valid purposes.
7. **Attachments:** safe filenames, true MIME types, checksums, associations, sizes.
8. **Data minimization:** exclude fields outside required return scope.
9. **Batch/delta:** full snapshot, post-snapshot deltas, watermarks, idempotency.
10. **Rights/lifecycle:** restrictions, deletion markers, relevant retention metadata.
11. **Recipient:** authorized party and endpoint/keys.
12. **Return deadlines:** reconciliation checkpoints, temp-file and access expiry.
13. **Errors/exceptions:** missing rows, orphan files, nulls, duplicate IDs.
14. **Attestation:** manifest, signature/hashes, source, and export timestamps.

### 13.1. Never Export Extra Data Just to “Prove Completeness”

If the recipient needs only **valid academic records**, do not export `healthNote`, support notes, API tokens, or millions of debug events. Completeness is measured against the **right scope**, not copying every byte in the SaaS.

## 14. Data Model for a Return Package

```yaml
returnPackageId: VENDOR-EXIT-DEMO-2026-001
source:
  organizationRef: outgoing-provider-demo
  role: processor
  contractRef: DPA-EXAMPLE
  sourceSystem: learning-crm
controllerInstruction:
  instructionRef: EXIT-INSTRUCTION-001
  decision: return_then_delete_existing_copies
  approvalStatus: pending_real_review
scope:
  tenants: [school-A]
  subjectGroups: [enrolled_learners]
  purposes: [course_delivery, essential_support]
  excludedPurposes: [unapproved_marketing]
  datasets:
    - name: learners
      schemaVersion: "learners-v3"
      key: scopedLearnerRef
    - name: enrollments
      schemaVersion: "enrollment-v2"
      key: scopedEnrollmentRef
    - name: grades
      schemaVersion: "grades-v4"
      key: scopedGradeRef
    - name: consent_preferences
      schemaVersion: "preferences-v2"
      key: scopedPreferenceRef
security:
  recipientRegistryRef: authorized-controller-destination
  transport: authenticated_encrypted_transfer
  manifestSignaturePolicyRef: RETURN-MANIFEST-SIGNING
  objectExpiryPolicyRef: RETURN-TEMP-TTL
validation:
  checks:
    - schema_allowlist
    - exact_tenant_scope
    - referential_integrity
    - count_and_digest_reconciliation
    - corrections_and_rights_version
lifecycle:
  downstreamInventoryRef: VENDOR-SUBPROCESSOR-MAP
  deletionInstructionRef: DELETE-OLD-COPIES-AFTER-ACCEPTANCE
  backupExceptionReviewRef: REQUIRED_WHERE_APPLICABLE
  caseHandoffRef: OPEN-DSAR-LEDGER
governance:
  dataOwner: learning-operations
  privacyReviewer: privacy-governance
  securityOwner: security-team
  exceptionRegisterRef: EXIT-EXCEPTIONS
```

**Educational template only.** A YAML entry `decision: return_then_delete_existing_copies` does not prove controller authorization or recipient authority; verify those from governance workflows. Never store live evidence/secrets as plaintext inside easily shared config files in production.

## 15. Choosing Formats: Readable, Importable, and Free of Excess Exposure

| Data Kind | Formats to Consider | Risks to Mitigate |
| --- | --- | --- |
| Basic profiles | JSON Lines or strictly schema'd CSV | Encoding, excess columns, CSV formula injection |
| Multi-table relations | CSV/JSONL + manifest + keys | Orphan rows, mappings, missing versions |
| Submission files | Object exports + structured metadata | Multi-person files, malware, MIME spoofing, path traversal |
| Analytics data | Scoped Parquet/Avro | Row groups, metadata, identity linking |
| Consent & change history | Versioned events/JSON with purpose | Withdrawal/edit semantics, ordering, proof |
| Signed certificates | PDF / verifiable credentials | Signatures, attachments, redaction, metadata |
| Administrative records | Normalized records with version/source | Unit/timezone/date/enum mismatches |
| Reconciliation counts | Manifest with counts/hashes, zero PII | Hashing small domains can allow guessing |

**No format is “inherently safe.”** JSON can hold full PII; Parquet is not encrypted by default; CSV risks formula execution in spreadsheets; PDFs can expose metadata or unredacted layers. Enforce **schema allowlists and live byte/file inspection**.

### 15.1. Portability Differs from Unlimited Return Rights

Returning data to a controller under a processing agreement differs from fulfilling an individual's portability/access request. Never hand a whole-tenant export file to one learner merely because the learner has access rights; never leak other people's data inside personal copies.

## 16. Transmitting Return Data: Confidentiality, Integrity, Authentication

Channels include **HTTPS/TLS, SFTP, or dedicated download portals**, depending on recipient capability and risk. Ensure:

- Recipient verified via **recipient registry**—never swap endpoints from an unverified email.
- Tokens/mTLS/SSH host keys and hostname checks properly enforced.
- Encryption and key management calibrated to personal/sensitive data and transit paths.
- Temp files/private buckets carry TTLs; never log links in public chats/logs.
- Manifest binds batches, schemas, source/destination, and checksums/signatures where needed.
- Verify **receiving entity** beyond bare URL knowledge; signed URLs alone act like bearer tokens.
- Never put archive passwords in the same email as the file without separate protection.
- Multi-org batches never misroute to the wrong tenant/recipient.
- Omit emails, names, or tokens from paths/filenames when unneeded.
- Sender/receiver enforce safe error/retry handling and idempotency.

### 16.1. Distinguish Confirmation Levels

| Status | What Is Proven | What Remains Unproven |
| --- | --- | --- |
| `transport_received` | Endpoint received bytes | Whether data are accurate or complete |
| `integrity_verified` | Bytes match manifest under trust model | Whether all valid records exist |
| `schema_validated` | Structure, fields, tenant checked | Whether all relations/versions match |
| `import_reconciled` | Destination recovered scoped dataset | Whether vendor deleted its copies |
| `source_deletion_verified` | Scoped source handled per evidence | Whether subprocessors/backups cleared |
| `offboarding_closed` | All closure criteria met or approved exceptions tracked | Absolute proof zero bytes exist anywhere on Earth |

**HTTP 200 is not a handover sign-off.** An exported file that fails import can cause permanent loss of valid records if the vendor deletes prematurely.

## 17. Checking Completeness, Accuracy, and Relationships

Returned datasets can be syntactically valid yet missing **an entire month of exam scores** or assigned to the wrong tenant.

Key checks:

1. **Snapshot version:** clear source and cutoff timestamp.
2. **Row/object counts:** per dataset/tenant/period in scope.
3. **Hashes/manifests:** detect corrupted bytes or missing files under trusted models.
4. **Key uniqueness:** no dropped or duplicated IDs during transfer.
5. **Referential integrity:** grades link to exams; certificates link to learners in right courses.
6. **Field-level validation:** types, enums, timezones, decimal precision, Unicode.
7. **Attachment integrity:** complete files, no symlinks/path traversal, valid MIME types.
8. **Consent/rights states:** current states and required histories restored at accurate timestamps.
9. **Rectification state:** corrected grades not overwritten by stale snapshots.
10. **Cross-tenant isolation:** zero records from other schools.
11. **Edge cases:** empty classes, learners with multiple courses/IDs.
12. **Performance:** import finishes within migration window.
13. **Reconciliation exceptions:** missing/duplicate/bad rows have owners, deadlines, and resolution paths.
14. **Sampled business UAT:** verify real behavior using test or permitted scoped data.
15. **No over-collection:** refuse extra columns/objects outside scope merely because the vendor had them.

### 17.1. Two Types of Reconciliation

**Technical reconciliation:** counts, digests, schemas, referential keys. **Business reconciliation:** login, progress, certificate issuance, DSARs, corrected scores, retention limits, and customer features working properly. Both are required in major migrations.

## 18. Cutover: Switching Sources Without Losing Rights

```mermaid
sequenceDiagram
    participant O as Old vendor
    participant C as Controller/Data Owner
    participant N as New vendor / Destination
    participant P as Privacy/Rights Service
    C->>O: Verified instruction: scope and choice
    O->>N: Snapshot over secure channel
    N->>C: Count/digest/schema check
    O->>N: Delta sync by watermark
    P->>N: Consent/rights/correction states
    C->>N: UAT and purpose acceptance
    alt Failed
        N-->>C: Exception list, rollback plan
        C-->>O: Retain essential processing during transition
    else Passed
        C->>O: Confirm switch; instruct handling of old copies
        O-->>P: Deletion/retention evidence
        P-->>C: Reconciliation + residual exceptions
    end
```

### 18.1. Freeze and Delta Sync

- Lock snapshot at watermark, then sync deltas to cutover so late submissions/grade edits aren't lost.
- Avoid **uncoordinated two-way syncs without a source of truth**; concurrent writes at two vendors diverge easily.
- Avoid executing erasure mid-cutover while an old pipeline still replays stale events that resurrect data.
- Test **rollbacks** within valid scope and individual-rights impact.
- Do not sever old vendor credentials before needed data and support handoffs complete.
- Equally, never leave broad access open indefinitely “waiting for disputes”; transition access must be **just-in-time, time-bound, and monitored**.

## 19. Subprocessors: Chains Do Not Stop at the Primary Vendor

If the old processor relied on hosting, email delivery, analytics, or helpdesk subprocessors, termination must address **every relevant branch**.

| Relationship | Potential Residual Data | What to Ask |
| --- | --- | --- |
| Primary processor | Databases, exports, logs, backups | Covered by full exit scope and instructions? |
| Email subprocessor | Contacts, templates, delivery logs | Kept how long; deletion/suppression channels? |
| Cloud hosting | Snapshots, volumes, objects, debug logs | Rotation/retention, restore guards, key management |
| Support subprocessor | Tickets, attachments, chat transcripts | Multi-person or sensitive contents? |
| Analytics provider | Pseudonymous events, profiles | Linkability, proprietary purposes, onward sharing? |
| AI subprocessor | Prompts, logs, embeddings, training data | Check contracts, provenance, real deletion/retraining limits |
| Backup provider | Immutable archives and replicas | Retention limits, isolation, scheduled purge, evidence |
| Incident responder | Investigation artifacts | Retention grounds/scope and end milestone |

Under GDPR **Article 28(4)**, when a processor engages another processor for specific activities, relevant data protection obligations must flow down under prescribed conditions, and the initial processor remains liable to the controller for subprocessor performance. **Never let a primary processor claim “deleted” based solely on its own DB** while subprocessor flows remain unaddressed.

### 19.1. Do Not Demand All PII Logs from Every Subprocessor

Evidence should specify datasets/purposes/recipients, deletion status or retention period, method, and authorized signer—never creating another full copy of learner profiles just for “proof.”

## 20. Independent Controllers: Do Not Apply Processor Instructions Mechanically

Suppose Platform A sends credential verification data to Organization B, and B uses them to validate certificates for independent purposes under its own obligations. On termination, A **cannot unilaterally order** B to erase all records like a processor if the actual legal relationship differs. Examine:

- Under which conditions and exact purposes B received the data;
- Whether B is an independent controller, joint controller, or processor for that activity;
- Sharing agreements, individual notices, rights, and B's statutory duties;
- Which portions lack remaining purpose/basis and require deletion, restriction, or cessation;
- Which portions B must retain under independent valid duties;
- Who handles access, rectification, objection, or erasure at each party;
- Guarantees against out-of-purpose onward transfers or remarketing;
- Which copies/cross-references must be updated on subject-rights requests.

### 20.1. Segregate Flows Inside One Vendor

One SaaS may **send emails under your instructions** while acting as **controller for billing or its own statutory duties**. Offboarding must separate flows:

| Processing Stream | Example | Termination Principle |
| --- | --- | --- |
| Instructed service data | Learning email contents, recipient lists | Per DPA/law; return/delete and copies |
| Vendor's own billing data | Billing contacts, vendor invoices | Determine separate roles, conditions, retention |
| Security records for genuine legal duties | Certain investigation audit events | Bound scope/expiry and access per law |
| Training/model data if generated | Prompts, tickets, embeddings | Check terms/purpose; never retain by default |
| Other tenants' data | Other customers still using SaaS | Untouched when offboarding this tenant |

**Never issue identical deletion commands to every stream** merely because they share one vendor. Equally, never let a vendor cite “partial independent controllership” to hoard all service data without valid grounds.

## 21. Exiting SaaS/Cloud Before Accounts Lock Out

SaaS platforms may purge accounts post-cancellation or restrict export windows. Plans must protect **business continuity and privacy simultaneously**.

### 21.1. Access Window Checklist

1. Learn **export policies**, formats, APIs, rate limits, and contractual fees.
2. Test exports on small datasets before relying on live data.
3. Verify exports include **attachments, edit histories, consents, tickets, and metadata**—not just a contacts CSV.
4. Know exact timestamps when accounts turn read-only versus completely inaccessible.
5. Restrict who can export and store files—never broaden “superadmin” roles.
6. Prepare approved destinations before transferring.
7. Reconcile rows, schemas, missing records, attachments, and rights states.
8. Have contractual rollback/retry plans if exports fail; never extend usage illegally.
9. Revoke API keys, webhook secrets, OAuth grants, and service accounts after transition completes.
10. Collect vendor evidence on residual copies and statutory exceptions.

### 21.2. Cloud IaaS/PaaS Specifics

When deleting a cloud VM or bucket, inspect:

- Object versions, replication, lifecycle rules, and separate snapshots;
- KMS keys, service principals, cross-account grants, and presigned URLs;
- Managed DB backups, point-in-time recovery, and read replicas;
- Search indexes, caches, logs, monitoring, traces, and container layers;
- Data regions, disaster recovery, remote support, and subprocessors;
- Staging/test environments that ever copied production data;
- Cloud shared-responsibility model: customer actions and provider obligations **are not identical**.

**Deleting a resource in the cloud console does not prove provider-side copies vanished immediately**, nor that data safely landed in the new destination.

## 22. Backup Copies and Instant-Deletion Constraints

In backup systems, immutable or append-only archives may prevent instant selective deletion of a single record. Solutions must satisfy **applicable legal obligations, retention policies, and restrictions against further processing**—never letting technical limits override legal duties.

### 22.1. Approach to Evaluate

- Segregate **active data** from **offline/inaccessible backups** architecturally.
- Never query or use backups for analytics or marketing.
- Enforce strict access limits, encryption, monitoring, TTLs, and rotation/purge schedules.
- Keep backups closed to unneeded vendors/subprocessors.
- Document exactly where selective deletion is infeasible, why, and harm-mitigation measures.
- On restore, re-apply **rights decisions, corrections, restrictions, and deletion markers** effective post-snapshot **before serving or exposing data**.
- Rehearse restores using synthetic data or approved environments.
- Check actual replica/snapshot lifespans; never confuse a TTL label with completed purge.
- Assign owners and deadlines for residual items—never close tickets saying “backups follow company standard” vaguely.

### 22.2. Copy Tracking Table

| Copy Type | Selective Deletion? | Retention | Reuse Prevention | Verification |
| --- | --- | --- | --- | --- |
| SaaS active tables | Usually via API/workflow | Per conditions | Tenant/purpose deny | Query/ack |
| Search indexes | Purge/reindex | Per policy | Disable serving | Search probes |
| Caches | Invalidate/TTL | Short by design | Scoped keys/purge | Cache probes |
| Object versions | Lifecycle/object API | Per version/TTL | Private ACL, deny downloads | Version inventory |
| Immutable backups | Often restricted | Approved cycle | No routine serving; restore guards | Rotation/restore drills |
| DLQs/event logs | Platform TTL/purge | Per need | Consumer ACL/replay policy | Queue retention metrics |
| Subprocessor backups | Contract/architecture dependent | Reconcilable TTL | Flow-down/rights controls | Attestations/audits |

**Never claim “deleted everywhere” if any copy group remains unverified.** Reports may state “active copies removed; backups isolated pending scheduled expiry” where factually and legally accurate, with deadlines and inspection rights.

## 23. Cryptographic Erasure and Key-Destruction Limits

**Cryptographic erasure** destroys or revokes access to encryption keys so ciphertext cannot be decrypted under a sound technical model. It is a **conditional measure**, never a shortcut where flipping `key=deleted` automatically proves total data erasure.

Check:

- Are data encryption keys genuinely unique per tenant/dataset/batch, or shared broadly?
- Do plaintext or decrypted copies remain in caches, logs, or exports?
- Do DEK/KEK copies sit in backups, HSMs, escrows, or snapshots?
- Do algorithms, cipher modes, and key-destruction methods meet security models?
- Could destruction harm other tenants or data under valid retention duties?
- Is key-destruction proof and custody integrity trustworthy?
- Could premature key loss destroy valid records before return finishes?

**Deleting keys can render ciphertext unreadable**, yet does not prove lawful processing, scope accuracy, or absence of plaintext elsewhere.

## 24. IAM, Secrets, and Data Pipelines: Offboarding Goes Beyond Datasets

Even after data return, old credentials may still let a vendor call APIs and pull fresh data.

| Access Type | What to Address | Evidence |
| --- | --- | --- |
| Vendor SSO/members | Deprovision accounts, groups, sessions | IAM audit |
| OAuth grants/refresh tokens | Revoke grants, refresh tokens, app registrations | Auth audit |
| API keys/webhook secrets | Rotate/revoke and update destinations | Secret registry/version |
| mTLS certs/SSH keys | Remove trust mappings / rotate as needed | Trust store updates |
| IAM roles/service accounts | Least privilege; revoke service tokens | Cloud audit |
| Bucket shares/signed URLs | ACLs, objects, expiry, recipients | Storage access test |
| Network allowlists/VPN/PrivateLink | Remove routes, tunnels, firewall rules | Network config diff |
| BI/warehouse shares | Revoke query/export permissions | Access review |
| Event consumers/topic ACLs | Disable subscriptions/replays | Broker ACLs |
| Backup/remote support | Revoke console/support sessions | Provider logs |
| Application integrations | Disable connectors/SDKs and scheduled jobs | Runtime dataflow check |

### 24.1. Sequence of Operations Matters

Revoking all keys **before return and reconciliation** can block retrieving data or handling open requests. Leaving keys alive **long after migration** lets the old vendor keep reading new data. Use a **time-bound transition privilege window** (scoped read-only/export where fit) with monitoring, followed by **final revocation** once return and reconciliation pass.

“Disable vendor” must cover **schedulers, retry queues, webhook callbacks, and app registrations**. An active token or retrying pipeline can spawn fresh transfers past contract end.

## 25. Open Data Subject Rights Requests During Vendor Termination

An individual may request access, rectification, consent withdrawal, or erasure right in transition week. Switching systems while dropping old-to-new ID mappings can cripple rights execution.

### 25.1. Handoff Ledger Contents

- Verified request reference, **excluding** arbitrary ID scans;
- Protected subject/tenant keys;
- Right type, purpose, data classes, and scope;
- Accountable controller/processor at each stage;
- Receipt timestamp and deadline under actually applicable law;
- Statuses (`received/verified/in_progress/partial/completed`) and exceptions;
- Execution targets (source, old vendor, new vendor, subprocessors);
- Evidence and completion timestamps per branch;
- Valid response channel to the individual;
- Owners and escalation when the old vendor stalls;
- Separate documentation of any valid retention decision.

### 25.2. Deletion Request Mid-Cutover

```mermaid
sequenceDiagram
    participant U as Data Subject
    participant C as Controller / Privacy
    participant O as Old Vendor
    participant N as New Vendor
    participant R as Rights Ledger
    U->>C: Verified rights request
    C->>R: Record scope, right type, status
    R->>O: Coordinate portion at old vendor
    R->>N: Coordinate portion migrated to new vendor
    O-->>R: Scoped status and evidence
    N-->>R: Scoped status and evidence
    alt One target incomplete
        R-->>C: PARTIAL, owner, and remediation deadline
    else All required targets verified
        R-->>C: Scope verified
    end
    C-->>U: Honest response per conditions
```

Never let active rights **reset** during migration. Where independent retention duties apply, halting one purpose does not erase all records or invalidate legitimate academic credentials.

## 26. Consent, Provenance, and Processing Choices

An email vendor may keep `subscribed=true` without storing notice versions or the latest withdrawal timestamp. Migrating `subscribed=true` blindly to a new vendor can **resume sending emails to opted-out users**.

- **Consent source of truth:** which system holds authoritative status and purpose-scoped proof?
- **Scope:** consent for service updates, marketing, or a single campaign?
- **Timestamps/versions:** could an import overwrite newer records with stale states?
- **Withdrawal events:** could old queues fire post-withdrawal?
- **Suppression lists:** protect do-not-contact lists; never repurpose them.
- **Legality of migration:** is the new recipient permitted to process those fields?
- **Identity mapping:** avoid mis-messaging users holding two emails/IDs.
- **Old copies:** after termination, will the processor reuse contacts for its own ads?

**Never assume switching vendors keeps old consent valid for every new purpose or recipient**; evaluate notices, roles, and legal conditions under applicable law. Conversely, never demand re-collecting consent for activities resting on other valid statutory grounds.

## 27. Unresolved Data Incidents, Disputes, and Investigations

Ending cooperation never erases coordination duties for open cases.

| Issue Type | Offboarding Risk | Safeguard |
| --- | --- | --- |
| Ongoing breach investigation | Loss of audit/forensic evidence | Preserve justified subset under strict access and chain of custody |
| Incomplete deletion request | Old vendor closes before acting | Case handoff, exceptions, escalation |
| Grade/certificate dispute | Loss of edit history | Export version and source provenance |
| Discovered vendor misuse | Copies spread elsewhere | Inventory, containment, and audits |
| Competent authority order | Wrongly destroying or over-keeping evidence | Legal review of exact authority/scope |
| Consent complaint | Missing notice/version proof | Transfer needed evidence securely |
| Vendor insolvency | Inaccessible data; administrator risks | Continuity, escrow/exit rights, risk review |
| Security-driven exit | Compromised vendor/tokens unsafe | Urgent revocation, privilege cuts, controlled recovery |

### 27.1. Legal Holds Must Be Scoped

A **legal hold** never grants infinite retention of all data across all systems. Specify subjects, datasets, rationale, statutory/legal basis, expiry/release triggers, authorized viewers, and restriction from routine uses. Once lifted, re-apply normal retention and disposal instructions.

**Never destroy incident or dispute evidence** just to hit a “100% deletion” KPI, nor dump sensitive files into open investigation tickets.

## 28. AI Vendors: Training Data, Embeddings, and Models Are Not CSV Files

If an AI vendor received prompts, course files, support transcripts, or learner records, copies may sit in:

- Request/response logs, caches, and backups;
- Vector databases, embeddings, and search indexes;
- Training/fine-tuning datasets;
- Quality-evaluation or subset datasets;
- Model artifacts/checkpoints;
- Compute, monitoring, and storage subprocessors;
- Notebooks, experiment trackers, and object storage extracts.

### 28.1. Questions That Must Be Clarified

1. Was the vendor **permitted to train** or strictly instructed for inference?
2. Which data classes moved, to which regions/subprocessors?
3. Do record-level provenance and dataset deletion exist?
4. To what extent can prompts, vectors, features, fine-tuning inputs, and logs be deleted?
5. Can **model artifacts** expose/regurgitate personal info, and what mitigations are feasible?
6. Does the vendor supply verifiable evidence instead of claiming “AI forgets automatically”?
7. If training effects cannot be fully reversed, are technical limits, risks, and statutory duties documented?
8. Were ingestion pipelines and API keys halted before additional data leaked?

**Never promise deleting an input file erases all influence from every trained model.** Assess methods, scope, model versions, re-identifiability, and proportionate measures per law and real relationships.

## 29. Return and Deletion Evidence: Measure by Scope, Not Assertions

A “certificate of deletion” can help, yet its value hinges on **scope, signer, method, timestamp, and verifiability**.

| Evidence | What It Shows | What It Does Not Replace |
| --- | --- | --- |
| Documented controller instruction | Who chose return/delete and scope | Execution proof |
| Return manifest | Datasets/files/schemas/counts/digests | Successful destination import |
| Recipient ACK | Destination intake and stage checks | Vendor copy deletion |
| Import/reconciliation report | Accurate counts, relations, versions | Vendor-retained residuals |
| Revocation evidence | Keys/accounts/connectors disabled | Old exports or backups |
| Deletion job evidence | Per-store execution and results | Proof all subprocessors acted |
| Subprocessor attestations | Downstream processing status | Full independence if scope missing |
| Backup lifecycle evidence | Snapshots/expiry/restore controls | Active-store deletion |
| Exception register | Retained items, reasons, expiry, owners | Automatic lawful right to keep |
| Audit/inspection result | Independent/contractual review | Zero residual risk guarantee |
| Closure report | Consolidated status | Future post-exit subject rights |

### 29.1. Anatomy of an Adequate Deletion Confirmation

- Executing legal entity and role;
- Contract/processing activity/purpose IDs;
- Tenants, subject groups, datasets/fields/targets;
- Disposal method and execution timestamp;
- Copy scope (active, search, caches, vendor stores, backups);
- Verified outcomes and testing/verification method;
- Valid statutory retention exceptions or incomplete items;
- Expiry/isolation controls on exceptions;
- Authorized confirmer, contact channel, and audit conditions;
- Exclusion of unneeded granular personal records inside the certificate itself.

**Saying “all data deleted” while undisclosed snapshots remain is untruthful.** Conversely, never demand deleted personal records back as “proof” if that recreates out-of-purpose copies.

## 30. State Machine for an Offboarding Plan

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Reviewed: Roles / purpose / data map checked
    Proposed --> Blocked: Missing authority / invalid
    Reviewed --> InstructionIssued: Instruction approved
    InstructionIssued --> TransferRunning: Channel and scope verified
    InstructionIssued --> DeletionRunning: Delete chosen, no return needed
    TransferRunning --> TransferValidated: Import/reconciliation PASS
    TransferRunning --> Partial: Missing data or error
    TransferValidated --> DeletionRunning: Handle legacy copies
    DeletionRunning --> Partial: Unfinished destinations remain
    Partial --> TransferRunning: Supplement scoped data
    Partial --> DeletionRunning: Remediate deletion branch
    DeletionRunning --> EvidenceReview: Outcomes reconciled
    EvidenceReview --> Closed: No open duties or residuals properly governed
    EvidenceReview --> Partial: Insufficient evidence
    Blocked --> Reviewed: Conditions fixed
    Closed --> [*]
```

**Never put a `DONE` state immediately after `ExportComplete`.** Workflows must track destination intake, completeness, copy erasure, subprocessors, backup exceptions, and subject-rights status independently.

### 30.1. Technical States Do Not Replace Governance Authority

A workflow may auto-advance from `TransferValidated` to `DeletionRunning` if the controller pre-issued a **valid documented instruction with concrete acceptance gates**. Never allow engineers to set `approvalStatus=true` in a payload to delete without authority.

## 31. Minimal Audit and Evidence Record

```yaml
exitCaseId: EXIT-LEARNING-CRM-2026-DEMO
contract:
  id: DPA-DEMO-001
  processingRole: processor
  controllerRef: school-A-controller
scope:
  tenantRef: school-A
  datasetRefs: [learners, enrollments, course_grades]
  purposeRefs: [course_delivery]
instruction:
  controllerAuthorizationRef: INSTRUCTION-VERIFY-SERVER-SIDE
  choice: return_then_delete
  status: pending_real_approval
handover:
  snapshotVersion: not_set
  schemaContractRef: RETURN-SCHEMA-V4
  manifestRef: not_set
  verifiedRecipientRef: not_set
  transferState: not_started
  importValidationState: not_started
deletion:
  activeCopies: pending
  cachedCopies: pending
  analyticsCopies: pending
  subprocessors: pending
  backups: review_required
  exceptionRegisterRef: EXIT-EXCEPTION-REGISTER
rights:
  openRequestsRef: VERIFIED-DSAR-LEDGER
  propagationState: pending
security:
  revokePlanRef: IAM-REVOCATION-PLAN
  privilegedTransitionExpiry: not_set
governance:
  businessOwner: vendor-management
  dataOwner: learning-operations
  privacyOwner: privacy-governance
  securityOwner: security-team
  outcome: proposed_only
```

**This is a simulated record.** `controllerAuthorizationRef` must resolve to an authorized governance decision—never self-asserted by vendor/client inputs. IDs may constitute personal data if linkable and require separate access/retention limits.

## 32. TypeScript: Offboarding State-Transition Policy Gate

This snippet illustrates the **technical policy portion** for an instruction approved and sourced from trusted state. It does not establish statutory duties, is not production code, and performs no real deletion.

```ts
type ExitChoice = "return_then_delete" | "delete_without_return";

type ExitInstruction = {
  caseId: string;
  sourceVendorId: string;
  controllerId: string;
  tenantId: string;
  purposeId: string;
  choice: ExitChoice;
  approvedScopeDigestRef: string;
  approved: boolean;
  expiresAtMs: number;
  policyVersion: number;
};

type ExecutionRequest = {
  caseId: string;
  authenticatedVendorId: string;
  authenticatedControllerId: string;
  tenantId: string;
  purposeId: string;
  requestedOperation: "export" | "delete";
  scopeDigestRef: string;
};

type TrustedImportReceipt = {
  caseId: string;
  scopeDigestRef: string;
  status: "verified" | "pending" | "failed";
};

type ExitDecision =
  | { allow: true; policyVersion: number }
  | { allow: false; reason: string };

function canExecuteExitStep(
  instruction: ExitInstruction,
  request: ExecutionRequest,
  receipt: TrustedImportReceipt | null,
  nowMs: number,
): ExitDecision {
  if (!instruction.approved || nowMs >= instruction.expiresAtMs) {
    return { allow: false, reason: "instruction_inactive" };
  }
  if (request.caseId !== instruction.caseId) {
    return { allow: false, reason: "case_mismatch" };
  }
  if (
    request.authenticatedVendorId !== instruction.sourceVendorId ||
    request.authenticatedControllerId !== instruction.controllerId
  ) {
    return { allow: false, reason: "principal_mismatch" };
  }
  if (request.tenantId !== instruction.tenantId) {
    return { allow: false, reason: "tenant_mismatch" };
  }
  if (request.purposeId !== instruction.purposeId) {
    return { allow: false, reason: "purpose_mismatch" };
  }
  if (
    !request.scopeDigestRef ||
    request.scopeDigestRef !== instruction.approvedScopeDigestRef
  ) {
    return { allow: false, reason: "scope_not_bound" };
  }
  if (request.requestedOperation === "export") {
    return instruction.choice === "return_then_delete"
      ? { allow: true, policyVersion: instruction.policyVersion }
      : { allow: false, reason: "export_not_authorized" };
  }
  if (
    instruction.choice === "return_then_delete" &&
    (!receipt ||
      receipt.caseId !== instruction.caseId ||
      receipt.scopeDigestRef !== instruction.approvedScopeDigestRef ||
      receipt.status !== "verified")
  ) {
    return { allow: false, reason: "return_not_verified" };
  }
  return { allow: true, policyVersion: instruction.policyVersion };
}
```

### 32.1. Security Limits to Add in Production

- `approvedScopeDigestRef` belongs in **trusted instructions** sourced from server-side registries or verified signatures—never read from caller payloads. Request `scopeDigestRef` is only matched against it, carrying zero self-authority.
- `TrustedImportReceipt` must come from an **independent server-side verification source**, never JSON sent by the caller. Ensure `verified` means actual scoped import/UAT passed, not merely bytes arriving.
- `approved`, `controllerId`, `tenantId`, and `expiresAtMs` must be versioned trusted values, never self-asserted.
- `canExecuteExitStep` checks only sample gate logic for one scope; it **does not verify** statutory retention duties, other active services, or open DSARs.
- Deletion jobs must bind **exact datasets, tenants, row IDs, destinations, and versions** with replay protection and idempotency.
- Passing `return_then_delete` **does not execute deletion**: execution, copies, and subprocessors still need verification.
- Where a vendor independently decides purposes for separate data, use a distinct workflow and basis—never coerce all vendor datasets through this gate.
- Avoid predictable dataset hashes as independent proof without protecting manifest/scope registries.
- Workers must recheck policies and rights at **execution time**, never treating stale queue approvals as permanent permits.

### 32.2. Cases That Must Be Blocked

1. Another tenant injected into the export.
2. Caller impersonating an approved vendor.
3. Deletion was chosen, yet partner asks to export extra data for a new purpose.
4. Vendor demands immediate deletion before import verifies under return-then-delete.
5. Job expired or controller revoked instruction.
6. Scope/batch changed post-approval.
7. Statutory retention data unclassified.
8. Subprocessor uninstructed yet workflow attempts closure.
9. Vendor connector continues emitting data post-cutoff.
10. Open DSARs unmanaged across state transitions.

## 33. Illustrative Vitest Suite: Pre-Return/Delete Condition Checks

Test examples matching the types above. Scenarios use **synthetic data** with zero operations on real vendors or databases.

```ts
import { describe, expect, it } from "vitest";

const instruction: ExitInstruction = {
  caseId: "EXIT-001",
  sourceVendorId: "vendor-old",
  controllerId: "school-A-controller",
  tenantId: "school-A",
  purposeId: "course_delivery",
  choice: "return_then_delete",
  approvedScopeDigestRef: "approved-scope-demo",
  approved: true,
  expiresAtMs: 2000000000000,
  policyVersion: 4,
};

const exportRequest: ExecutionRequest = {
  caseId: "EXIT-001",
  authenticatedVendorId: "vendor-old",
  authenticatedControllerId: "school-A-controller",
  tenantId: "school-A",
  purposeId: "course_delivery",
  requestedOperation: "export",
  scopeDigestRef: "approved-scope-demo",
};

const receipt: TrustedImportReceipt = {
  caseId: "EXIT-001",
  scopeDigestRef: "approved-scope-demo",
  status: "verified",
};

const nowMs = 1900000000000;

describe("vendor exit execution gate", () => {
  it("allows scoped return under a valid instruction", () => {
    expect(
      canExecuteExitStep(instruction, exportRequest, null, nowMs),
    ).toEqual({ allow: true, policyVersion: 4 });
  });

  it("does not delete before verified return when required", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, requestedOperation: "delete" },
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "return_not_verified" });
  });

  it("allows scoped deletion only with trusted receipt", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, requestedOperation: "delete" },
        receipt,
        nowMs,
      ),
    ).toEqual({ allow: true, policyVersion: 4 });
  });

  it("denies another tenant even if source is valid", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, tenantId: "school-B" },
        receipt,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "tenant_mismatch" });
  });

  it("denies changed scope and invalid approval", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, scopeDigestRef: "unapproved-batch" },
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "scope_not_bound" });

    expect(
      canExecuteExitStep(
        { ...instruction, approved: false },
        exportRequest,
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "instruction_inactive" });
  });

  it("denies use of a wrong vendor identity", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, authenticatedVendorId: "another-vendor" },
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "principal_mismatch" });
  });

  it("denies export if documented choice was delete only", () => {
    expect(
      canExecuteExitStep(
        { ...instruction, choice: "delete_without_return" },
        exportRequest,
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "export_not_authorized" });
  });

  it("denies an expired exit instruction", () => {
    expect(
      canExecuteExitStep(
        instruction,
        exportRequest,
        null,
        instruction.expiresAtMs,
      ),
    ).toEqual({ allow: false, reason: "instruction_inactive" });
  });
});
```

**Note:** These examples were not executed in this repository. Production requires **server-side authorization**, controller-sourced decision records, scoped/expiring execution tokens, tamper/replay-resistant job queues, per-record enforcement, trusted import verification, and proper deletion authorization. Logic tests do not replace API, database, cloud, subprocessor, and restore testing.

## 34. SQL and Procedures for Reconciling Returned Data

**Never rely on one total row-count query** as sufficient return proof. Partition by tenant/dataset and version, and verify learner–course–grade links.

### 34.1. Scoped Reconciliation Query Example

```sql
-- Illustrative query on an authorized store using trusted backend bindings.
-- Do not return personal profiles to users authorized only for statistics.
SELECT
    e.tenant_id,
    e.course_id,
    COUNT(*) AS enrollment_rows,
    COUNT(DISTINCT e.learner_ref) AS distinct_learners,
    MIN(e.updated_at) AS oldest_update,
    MAX(e.updated_at) AS latest_update
FROM migration_validated.enrollments AS e
WHERE e.tenant_id = :authorized_tenant_id
  AND e.export_batch_id = :approved_batch_id
GROUP BY e.tenant_id, e.course_id;
```

Compare against source counts **for the exact same snapshot/version and counting rules**. Enrollment rows do not equal distinct learners if one learner takes multiple courses. Even a 100% row-count match can still fail if records swapped owners, attachments dropped, or recent consent updates were missed.

### 34.2. Reconcile Without Creating Another PII Store

Prefer protected data checksums/manifests, scoped metrics, controlled synthetic/encrypted record IDs, and **permitted UAT samples**. Never paste full CSVs into Slack/tickets for “manual checking.” Temporary files and hashes over predictable inputs also require retention and access controls.

### 34.3. Never Delete Prior to Passing Reconciliation

When `return_then_delete` is chosen, execution waits on an **acceptance gate**: importable dataset, matching rows/relations, transferred rights states, verified recipients, and triaged errors. This gate **must not extend processing at the old vendor indefinitely**; enforce escalation deadlines on import failures alongside contractual/statutory duties.

## 35. Contingency Plan When Vendors Lose Cooperation Capability

Normal offboarding assumes an active, cooperative vendor. Realities include:

- Vendor bankruptcy, merger, or infrastructure shutdown;
- Account lockout due to billing disputes;
- Ransomware rendering exports unsafe;
- Vendor contacts departing, losing data access;
- Data delegated to unreachable subprocessors;
- Vendor dropping legacy export format support;
- Data encrypted under vendor-exclusive keys;
- Vendor refusing deletion evidence.

### 35.1. Prepare Readiness Upfront

At contract signing/renewal, establish:

1. **Periodic scoped exports** or authorized backup mechanisms preventing data lock-in.
2. Documented formats, manifests, independent importability, and decryption keys.
3. Escalation contacts, backups, access rights, and exit windows.
4. Where escrow exists, define **sources, keys, software, and release triggers** without letting escrow itself introduce privacy risks.
5. Core continuity plans when vendor links break.
6. Incident/breach response, justified preservation, and revocation playbooks.
7. Subprocessor reconciliation paths if the primary vendor becomes unresponsive.
8. Procedures for missing data—never fabricate “deleted” status if unverifiable.

### 35.2. “Unverifiable” Status

If verifying vendor copy deletion becomes impossible, record **UNVERIFIED/PARTIAL**, affected data and targets, efforts/measures taken, risk assessment, statutory notification duties, and follow-up owner. **Never erase uncertainty by flipping a ticket to `CLOSED`.**

## 36. Full Offboarding Lifecycle Test Matrix

Test suites should use **synthetic/mock data**, at least two tenants, and multiple purposes. Cases **EXIT-01 through EXIT-80** detect both incomplete returns and lingering out-of-scope copies.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| EXIT-01 | Contract ends yet CRM still receives new contacts | Connector halted per scope and milestone |
| EXIT-02 | Vendor says account closed while DB retains copies | Deletion not marked completed |
| EXIT-03 | Processor instructed to return data chooses delete-only | Invalid deviation blocked; valid choice enforced |
| EXIT-04 | Controller requests deletion; vendor keeps “for analytics” | Commercial wishes rejected as exception |
| EXIT-05 | Two independent controllers treated like controller–processor | Roles reclassified; wrong-model commands blocked |
| EXIT-06 | SaaS holds both processor data and its own billing data | Purpose/role/retention segregated per dataset |
| EXIT-07 | One school exits platform while others remain active | Zero cross-tenant return or deletion |
| EXIT-08 | Exit instruction lacks authorized approver | Critical operations blocked |
| EXIT-09 | Vendor self-sends `approved=true` | Untrusted payload authority ignored |
| EXIT-10 | Scope altered after controller approval | Digest/version guard rejects |
| EXIT-11 | Export routed to new third-party endpoint | Blocked by recipient review and channel auth |
| EXIT-12 | Export sent over plaintext HTTP | Transport security policy fails |
| EXIT-13 | TLS certificate mismatches hostname | Client refuses to bypass certificate check |
| EXIT-14 | SFTP host key changes unexpectedly | Out-of-band identity re-verification triggered |
| EXIT-15 | Signed URL expires while bucket still holds file | Object retention/cleanup continues |
| EXIT-16 | Bearer link forwarded to another person | Portal auth/recipient scoping blocks where needed |
| EXIT-17 | JSON export auto-adds new health field | Field allowlist blocks |
| EXIT-18 | Batch includes learner ID from another tenant | Per-record query/validator fails |
| EXIT-19 | CSV export triggers spreadsheet formula execution | Format sanitization/test fails |
| EXIT-20 | XLSX holds hidden sheet with others' data | Unsanitized file blocked from release |
| EXIT-21 | PDF report masks ID only with visual rectangle | Redaction validation fails |
| EXIT-22 | ZIP extraction triggers path traversal or zip bomb | Sandbox/quota rejects |
| EXIT-23 | Export holds contacts yet misses approved attachments | Reconciliation flags missing dataset |
| EXIT-24 | Corrected grade overwritten by stale score | Version/source-of-truth check fails |
| EXIT-25 | Learner holds two enrollments; distinct count wrong | Rows separated from unique subjects |
| EXIT-26 | Dates shifted across timezones | Schema/precision/timezone validation fails |
| EXIT-27 | Learner ID drops leading zeros | Text key preservation enforced |
| EXIT-28 | Certificates lose learner references post-import | Referential-integrity check fails |
| EXIT-29 | Children's data exported to unapproved recipient | Data-class/recipient gate blocks |
| EXIT-30 | Snapshot complete yet late delta updates missing | Acceptance withheld pending delta reconciliation |
| EXIT-31 | Import returns HTTP 200 without schema check | Not marked returned/verified |
| EXIT-32 | Vendor claims file sent yet destination missed it | Transfer stays unverified |
| EXIT-33 | File digest mismatches manifest | Rejected; integrity investigated |
| EXIT-34 | Digital signature valid yet excludes sidecar files | Signature/manifest coverage checked |
| EXIT-35 | Export job retries with altered version/recipient | Recheck and idempotency block |
| EXIT-36 | Vendor deletes source before controller accepts return | Guard blocks; breach/exception handled |
| EXIT-37 | Export filter drops approved consent fields | Data contract/rights validation fails |
| EXIT-38 | Consent just withdrawn yet new vendor uses old snapshot | Rights/version check at point of use |
| EXIT-39 | Grade edits at old vendor fail to reach new vendor | Correction sync/reconciliation catches |
| EXIT-40 | Open access request when contract terminates | Handoff assigns owner, scope, deadline |
| EXIT-41 | Learner requests deletion; processor only ACKs receipt | Erasure not declared complete |
| EXIT-42 | Group assignment contains multiple learners' content | No out-of-scope deletion/export of others |
| EXIT-43 | Valid legal hold covers small subset yet vendor holds whole tenant | Exception narrowed to exact subjects |
| EXIT-44 | Retention expires; data exception unreviewed | Timely disposal trigger fires |
| EXIT-45 | Active DB cleared yet search index remains | Reconciliation remains incomplete |
| EXIT-46 | Temp file lingers on vendor employee laptop | Device/offboarding controls remediate |
| EXIT-47 | DLQ keeps payloads for months without justification | TTL/ACL audit fails |
| EXIT-48 | Analytics/feature store holds personal profiles | Handled per provenance and scope |
| EXIT-49 | Vector index retains data subject to rights request | Rights/technical limitation review triggered |
| EXIT-50 | AI vendor says “untrained” without describing method | Evidence/technical limits demanded |
| EXIT-51 | Email subprocessor keeps lists after primary exits | Flow-down/attestation and reconciliation |
| EXIT-52 | Vendor used undisclosed subprocessor | Inventory/contract review and remediation |
| EXIT-53 | Immutable backup not yet at rotation cycle | Appropriate retention/isolation/restore guard plan |
| EXIT-54 | Backup restore resurrects deleted data | Rights re-applied before serving |
| EXIT-55 | Cryptographic erase wipes multi-tenant shared key | Deletion blocked from harming out-of-scope data |
| EXIT-56 | Key deleted while plaintext logs persist | Cryptographic erase rejected as sufficient |
| EXIT-57 | Vendor API key still works post-cutover | Final credential revocation test fails |
| EXIT-58 | Refresh token stays valid post-user deletion | OAuth grants/sessions revoked |
| EXIT-59 | Legacy webhook keeps emitting data post-cutoff | Subscriptions/endpoints disabled |
| EXIT-60 | Topic ACL still permits old vendor subscriptions | Broker permissions revoked |
| EXIT-61 | Vendor locks account prior to export retrieval | Exit windows/fallbacks invoked |
| EXIT-62 | New vendor cannot parse proprietary format | Import/UAT test fails pre-cutover |
| EXIT-63 | One person holds two IDs across sources | Scoped identity mapping without reckless merging |
| EXIT-64 | Learner imported into wrong school | Cross-tenant correction and audit |
| EXIT-65 | Export file/manifest leaks API token or secret | Secret minimization/security scan fails |
| EXIT-66 | Audit log stores full CSV “as evidence” | Audit minimization fails |
| EXIT-67 | Vendor deletion ticket omits dataset/tenant | Insufficient scoped evidence |
| EXIT-68 | Deletion certificate signed by unauthorized person | Signer and scope verified |
| EXIT-69 | Deletion job clears one store; subprocessor silent | Workflow stays PARTIAL, not CLOSED |
| EXIT-70 | Vendor keeps data “for potential future sales” | Unapproved new purpose rejected |
| EXIT-71 | Backups pass TTL without running rotation | Alerts/cleanup/owner and evidence triggered |
| EXIT-72 | Rights request arrives post-termination for legally kept data | Coordination/execution channel stays open where applicable |
| EXIT-73 | New vendor receives data outside purpose | Recipient minimization rechecked |
| EXIT-74 | One dataset legally retained while another must delete | Segregated by purpose/retention class |
| EXIT-75 | High export fees stall exit without fallback | Contractual/legal escalation and continuity |
| EXIT-76 | Contract expires during active data incident investigation | Justified preservation prevents unlawful evidence loss |
| EXIT-77 | Vendor uncooperative or insolvent | Marked UNVERIFIED; contingency/risk response |
| EXIT-78 | Unit tests pass while storage share stays public | Runtime/object ACL test fails |
| EXIT-79 | DSAR marked completed with pending branches | Case reconciliation blocks |
| EXIT-80 | Return/delete proof full yet temp access lingers | Cannot close until revoked/exception documented |

### 36.1. Standard Test Case Anatomy

Each test specifies: **initial role/purpose/tenant/data class, contract state, controller instruction, scope version, expectation, retention conditions, operations, all sinks, runtime evidence, and error handler**. Use synthetic data; testing production requires proper approval/scope. **A single table's `delete=success` never replaces subprocessor, object-version, backup, and DSAR tests.**

## 37. Case Study: Migrating a School's Support and CRM System

### 37.1. Context

Platform A supports three schools—X, Y, and Z—via legacy CRM Vendor V. V runs support tickets and service emails; marketing emails follow separate opt-in workflows. Stored data include:

- `contacts`: ID, email, phone;
- `enrollments`: course codes, progress;
- `support_tickets`: contents and attachments;
- `email_events`: deliveries and opt-in statuses;
- `customer_properties`: segments, notes, and derived attributes;
- `crm_exports`: CSV reports downloaded by Support;
- `provider_logs`: requests/responses, account audits;
- `subprocessor_mail`: dispatch logs/contact lists;
- `backup_snapshots`: periodic vendor snapshots.

School X terminates Vendor V while Y and Z stay. A wants to move X's operations to Vendor N without disrupting support or creating out-of-purpose data copies.

### 37.2. Classification Requirements

| Flow/Data | Suggested Action to Assess | Warning |
| --- | --- | --- |
| X's contacts | Return to authorized party; verify latest state | Exclude Y/Z |
| X's tickets | Return in scope; check multi-person/sensitive files | Exclude excess debug logs |
| Service email prefs | Transfer versioned choices without reset | Never default marketing on |
| Separate marketing emails | Review purpose/conditions for new vendor | Do not reuse old consent out of scope |
| Derived CRM features | Check if still individual-linked | Never assume anonymous |
| Y/Z contacts | Do not alter/edit/delete | Prevent shared-account/backup collateral damage |
| V's shared backups | Assess scope separation and controlled TTL | Never promise instant deletion of shared snapshots |
| Vendor independent billing | Assess separate role and duties | Do not apply processor label everywhere |
| Open DSARs for X learners | Coordinate V and N for exact data | Do not drop tickets mid-move |
| Email subprocessor | Halt X flows per contract and role | Coordinate evidence |

### 37.3. Remediation Workflow

**Step A — Set scope.** Business Owner opens `EXIT-X-2026`, Privacy/Legal establishes V's roles per activity, and Data Owner approves datasets and justified exceptions. Never pull full-DB rights just because V's account spans all three schools.

**Step B — Select data and channels.** Engineering builds `tenant=X` field-allowlisted exports with relation keys, schema versions, attachment digests, and watermarks. N's recipient identity, processing contract, and region/location are verified where relevant.

**Step C — Trial transfer and reconciliation.** Using synthetic data, test importing tickets, consent states, email suppressions, grade edits, group assignments, and ID maps. During permitted execution, export snapshot then delta—never delete V before N accepts data if return-then-delete was instructed.

**Step D — Cutover and block new flows.** Stop `X → V`, enable `X → N` once eligible; leave Y/Z untouched. Revoke X's keys/consumers/roles at V per authority; keep time-bound transition support only while valid handover tasks remain.

**Step E — Handle legacy copies.** V executes return/deletion steps across subprocessors, caches, logs, exports, and backups. If shared Y/Z snapshots prevent selective deletion, apply restricted retention and restore guards rather than wiping Y/Z's backups.

**Step F — Evidence-backed closure.** Archive manifests, import reports, DSAR statuses, IAM revocations, deletion/exception registers, and V/subprocessor confirmations. Tickets may stay `PARTIAL/EXCEPTION_MANAGED` while managed residuals remain; never claim “all data erased” if unverifiable.

### 37.4. Acceptance Criteria

1. Zero Y/Z records inside X's packages or at destination N.
2. Needed documents, tickets, and rights proof remain usable legitimately.
3. Withdrawn marketing consents are never resurrected.
4. Exports exclude excess health notes or out-of-scope fields.
5. Import outcomes and subject rights reconciled across snapshot + delta.
6. Subprocessors and backups have handling plans, owners, and conditional deadlines.
7. Zero connectors continue sending X data to V post-cutover.
8. Retained exceptions carry valid grounds and restricted permissions/purposes.
9. Closure reports clearly separate completed items from unverified items.
10. AI/analytics models/systems that used the data are inspected separately.

## 38. KPIs and Operational Evidence

| KPI/Output | Accurate Interpretation | What to Avoid |
| --- | --- | --- |
| % datasets inventoried | Data groups with sources/destinations/owners | Confusing catalog with main DB only |
| % exports schema-validated | Files meeting data contracts | Does not guarantee statutory lawfulness |
| % return packages reconciled | Data received/imported in right scope | Not equal to % deleted at vendor |
| % downstream destinations accounted | Status tracked across known targets | Never claim zero unknown targets exist |
| % privileged access revoked | IAM/keys/tokens revoked | Stale tokens/sessions need runtime tests |
| % DSAR handoffs resolved | Subject rights not forgotten | Tickets closed without evidence |
| % deletion scopes verified | Datasets with execution evidence | Folding pending backups into verified |
| Open retention exceptions | Retained subsets with reason/expiry/owner | Never write “permanent until further notice” |
| Data age in staging | Temp files enforce TTL/cleanup | Copying records just to compute KPIs |
| Unresolved mismatches | Bad rows/relations/attachments | Manual silent fixes lacking audits |
| Vendor response/ack quality | Credible evidence source and authority | Counting HTTP 200 as completion |
| Restore drill effectiveness | Rights states stay intact post-restore | Testing only that backup files exist |

**A “100% data deleted” KPI is untrustworthy if the denominator omits subprocessors, exports, backups, and logs.** Define calculation boundaries, evidence, and unknowns explicitly.

## 39. Anti-Patterns and Replacements

| Anti-Pattern | Consequence | Replace With |
| --- | --- | --- |
| “Cancel subscription finishes deletion” | Data linger in backends/copies | End-to-end exit workflow |
| “Vendor is processor for everything” | Wrongly deletes or keeps by role | Per-purpose role classification |
| “Skip exit clauses until the last day” | Vendor lock-in, data loss | Format/rehearsal from signing day |
| “Returning CSV means full return” | Drops relations/attachments/versions | Data contracts + reconciliation |
| “Matching row counts suffices” | Swapped people/stale states | Referential/quality/rights checks |
| “Controller didn't pull, so just delete” | Destroys valid records | Follow explicit choices and workflows |
| “Returned data, keep a copy for ads” | Exceeds purpose/conditions | Delete/restrict per DPA/law |
| “Legal hold on whole database” | Over-retains data too long | Scoped exceptions by data class |
| “Can't wipe backups, keep forever” | Unbounded retention | Rotation, isolation, restore rights |
| “Delete KMS key means erased everywhere” | Plaintext/caches survive | Sanitization scope and verification |
| “Main vendor said deleted, skip subprocessors” | Downstream copies stay active | Flow-down and audits |
| “Wipe DB before import UAT passes” | Service and record loss | Cutover acceptance gate |
| “Export contacts only, drop consent history” | Resets preferences, mis-sends | Rights/preferences handoff |
| “Turn old pipeline back on to check” | Replays restricted data | Dataflow guards and synthetic tests |
| “Termination leaves DSARs unowned” | Violates subject rights | Case ledger and clear owners |
| “Deleted means skip audit trail” | Lacks accountability | Minimal time-bound metadata |
| “Drop full vendor dump in Slack” | Causes breach | Authenticated portal + minimization |
| “Not in UI means zero data left” | Hidden caches and backups exist | Data maps and store-level checks |
| “Keep old admin role as backup” | Lingering privileged accounts | Time-bound scoped access + revoke |
| “Vendor silent, so close ticket” | False reporting, silent risk | `UNVERIFIED`, escalation, risk owner |
| “AI vendor said untrained, done” | Misunderstands technical limits | Inspect artifacts, logs, scopes |
| “Deletion cert omits exceptions” | Creates false assurance | Scoped attestation + residual register |

## 40. Offboarding and Data Return Checklist

- [ ] Termination trigger and scope set: vendor, tenants, datasets, purposes, services.
- [ ] Controller/processor/subprocessor/independent controller roles verified per activity.
- [ ] Laws and agreements checked rather than forcing one GDPR rule onto every relationship.
- [ ] Authorized documented instruction issued to return, delete, or coordinate.
- [ ] Export terms, formats, costs, access windows, and disputes reviewed.
- [ ] Inventory spans active, derived, logs, exports, caches, queues, backups, subprocessors, AI.
- [ ] Lineage/recipient map and owners assigned per dataset and location.
- [ ] Other tenants' data isolated from accidental deletion or return.
- [ ] Narrow datasets used rather than oversized dumps when tasks require subsets.
- [ ] Export schema/version contracts preserve scoped keys, relations, and attachments.
- [ ] Authoritative versioned states captured for consent, withdrawals, DSARs, restrictions, grade edits.
- [ ] Snapshot + delta plan prevents dropping late-period updates.
- [ ] Recipient registry, transfer auth/encryption, manifests, and integrity checks enforced.
- [ ] Temporary export files isolated with private ACLs, TTLs, and strict downloaders.
- [ ] Technical and business import acceptance completed—never relying on HTTP 200.
- [ ] Source deletion held until import acceptance when return-then-delete applies.
- [ ] Valid statutory retention items segregated with restricted scope and clear expiry.
- [ ] Subprocessor lists, flow-down duties, and scoped attestations tracked.
- [ ] Plans govern backups/immutables, keys, and post-restore rights re-application.
- [ ] Encryption/key destruction never confused with erasing all plaintext and copies.
- [ ] DSAR/consent/rectification coordination bridged across old and new vendors.
- [ ] Children's, sensitive, and third-party data handled properly where present.
- [ ] Dedicated checks run for AI prompts/vectors/training/model logs if ever sent.
- [ ] Runbooks protect open incident/investigation evidence from improper destruction.
- [ ] Revocation plans cover IAM/SSO/OAuth/API keys/certs/webhooks/service accounts.
- [ ] Post-cutover checks confirm old dataflows stopped emitting.
- [ ] Transition permissions tightly time-bound and task-scoped.
- [ ] Audit/reconciliation rights cover deletion certificates and remaining exceptions.
- [ ] Sensitive payloads excluded from tickets, logs, and public manifests.
- [ ] Negative tests cover cross-tenant, source, role, purpose, export, delete, and restore.
- [ ] `PARTIAL/BLOCKED/UNVERIFIED` statuses carry owners and remediation deadlines.
- [ ] Closure reports state exactly which datasets/targets passed and what residuals remain.
- [ ] Post-termination, subject-rights requests still retain a responsive accountable contact per law.

## 41. Self-Check Questions and Exercises

### 41.1. Questions

1. Why does closing a SaaS account not prove data were deleted?
2. Distinguish return, deletion, post-return copy deletion, and restricted statutory retention.
3. Which relationships does GDPR Article 28(3)(g) cover, and who chooses return vs. deletion?
4. When a vendor acts as independent controller for an activity, what changes?
5. Why map backups and subprocessors before issuing deletion commands?
6. Which data easily get missed when exporting only a contacts list?
7. When should snapshot + delta replace a single static export?
8. Why are matching row counts insufficient to verify return completeness?
9. Why must consent preferences migrate with versions and purposes?
10. How do you avoid reactivating marketing when switching email vendors?
11. What roles do manifests, checksums, signatures, and ACKs play in handovers?
12. When a backup cannot support selective deletion, what reuse limits and restore guards are required?
13. Which preconditions must cryptographic erasure meet before being considered effective?
14. Why should a legal hold never blanket an entire database?
15. Why must transition access persist until acceptance yet revoke promptly afterward?
16. Which credentials beyond user accounts must be revoked?
17. If a subprocessor has not confirmed deletion, what should the ticket status be?
18. Why might model embeddings or AI artifacts require post-termination review?
19. What separates “vendor received deletion order” from “deleted within scope”?
20. If a vendor is unresponsive and copies are unverifiable, can closure be reported complete?
21. Why avoid storing full legacy records inside compliance audit archives?
22. Which data stay for valid legal duties, and how must access be bounded?
23. Who answers data subjects while vendors are mid-transition?
24. What distinguishes cutover date from deletion deadline?
25. How do you prove one tenant exited without touching remaining tenants?

### 41.2. Comprehensive Exercise

Learning platform A uses legacy CRM V (processor) for Schools X and Y. X's data include emails, grades, tickets, consent statuses, certificates, marketing segments, and grade-edit logs. V uses subprocessor E for emails and C for backups; an external AI SDK also received some tickets. A is migrating X's services to N while Y stays on V.

V claims:

- “When Tenant X closes, all data disappear automatically.”
- “We can export a contacts CSV; consent histories live in another unsupported export.”
- “Backups follow internal policy—duration unspecified.”
- “Subprocessors bear their own liability; we do not verify them.”
- “Admin accounts close at T0, though old API keys can keep working through quarter-end.”
- “Once the AI model learned, nothing more can be done.”

**Tasks:**

1. Analyze **actual roles and duties** of A, V, E, C, and the AI vendor per activity.
2. Trace data from source to every target (SaaS, exports, caches, logs, E, C, AI).
3. Identify gaps in the DPA/exit clause and draft concrete provisions.
4. Build a **return/delete/restrict/legal-retention matrix** per dataset.
5. Draft an illustrative T−30/T−7/T0/T+7/T+30 timeline with owners and gates.
6. Design an export schema carrying `tenantRef`, `learnerRef`, relations, versions, and consent purposes.
7. Separate fields truly needing return from excess/out-of-purpose fields.
8. Build a manifest with dataset counts, digests, schema versions, and approved recipient.
9. Design checks proving zero Y records sit inside X's export.
10. Describe two import checks: technical and business.
11. Propose how to **preserve consent history and latest withdrawals** when N rejects legacy export files.
12. Design DSAR handoffs and correction events arriving mid-cutover.
13. Plan deleting V's copies and confirming E/C actions; address backup exceptions.
14. Design mechanisms blocking restores or replays from restarting restricted processing.
15. Plan IAM revocation across tokens, OAuth, webhooks, cloud storage, and BI shares.
16. Analyze handling limits for tickets fed to AI without promising total erasure from one command.
17. Write at least **15 negative test cases** with initial state, action, expected deny/partial, and evidence.
18. Draft an honest closure report while Backup C remains unverified.
19. Propose progress metrics avoiding collecting extra personal profiles in audits.
20. Outline contingency actions if V becomes insolvent or locks accounts pre-export.

**Criteria:** Solutions must demonstrate **which data returned completely, who may receive them, transfer conditions, remaining copies, legitimately retained subsets, revoked accesses, reconciled DSARs, and sufficient conclusion evidence**. Never accept “vendor promised deleted” in place of scoped evidence.

## 42. Key Takeaways and References

- **Terminating cooperation transfers processing states and access rights**, not merely stopping payments or logins.
- **Assign roles accurately:** instructed processors differ from independent controllers or joint purpose-makers.
- **GDPR Article 28(3)(g)** governs controller choice of deletion or return at end of processing services and handling existing copies under stated statutory exceptions.
- **Vietnam regulates deletion/destruction/de-identification, data provision, and controller/processor duties**; examine each activity and duty under Law 91/2025/QH15 and Decree 356/2025/ND-CP.
- **Returns must be verifiable:** schemas, recipient identities, integrity, relations, provenance/versions, and rights states.
- **Neither delete too early nor hold forever:** cutovers need acceptance; retention exceptions need legal bases and strict bounds.
- **Never forget subprocessors, backups, logs, AI, and exported copies.** Closing SaaS accounts leaves them behind.
- **Rights/consents cross the migration window:** never reset preferences or drop open requests.
- **Deletion confirmations need scope, methods, accountable signers, timestamps, and exceptions**, not generic slogans.
- **Negative tests and restore drills** catch data-resurrection paths after termination.

**Legal and Technical References:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — see especially Articles 4, 14, 15, 19, 37, and related dedicated provisions.
2. [Decree 356/2025/ND-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — implementing the Personal Data Protection Law; cross-check clauses when establishing records and workflows.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Articles 5, 6, 17, 28(3)(g), 28(3)(h), 28(4), 32, and Chapter V.
4. [EDPB Guidelines 07/2020 on the concepts of controller and processor in the GDPR](https://www.edpb.europa.eu/public-consultations/guidelines-072020-on-the-concepts-of-controller-and-processor-in-the-gdpr_en) — final version, sections on termination of processing and inter-party contracts.
5. [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — official September 2025 release, guidance on programmatic and technical media sanitization.
6. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — voluntary lifecycle privacy risk management reference.
7. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — resource/action authorization and deny-by-default.
8. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — file validation, format checks, and isolation during return/intake.
9. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — standard for securing data-in-transit connections.

This is a **practical design and governance lesson**, not legal advice for specific contracts or vendors. Before confirming completion, always verify **applicable law, party status, authorized instructions, covered data, retention exceptions, recipients, live processes, and technical evidence**.

**Final question when closing a processing contract:** “If tomorrow a learner asks *who received my returned data, which copies remain at the old vendor or subprocessors, why are they held, until when, who can access them, and who handles my rights*—can the organization answer **backed by evidence**, or only point to an email saying ‘service cancelled successfully’?”
