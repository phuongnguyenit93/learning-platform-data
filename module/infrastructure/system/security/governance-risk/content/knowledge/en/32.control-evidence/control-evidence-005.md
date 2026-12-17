# Evidence Integrity

In information security risk governance, control evidence holds value only when assessors can trust that the reviewed content accurately reflects the originating source, proper point in time, and has not been altered without authorization. A report may contain all required data fields yet have been edited; a log file may be properly exported yet miss earlier events; a screenshot may fail to indicate which environment it was captured from. Therefore, organizations must protect **evidence integrity** throughout the entire lifecycle of collecting, transmitting, storing, using, and disposing of evidence.

**Evidence integrity** is the ability to maintain and prove that evidence retains the exact content and state recorded, without unauthorized modification, deletion, replacement, or falsification outside authorized processes. For digital evidence, integrity is commonly supported by hashes, digital signatures, timestamps, access controls, tamper-evident/immutable storage, operation logs, and chain of custody. These mechanisms must be designed together; a standalone hash does not fully prove data provenance or authenticity.

This lesson explains how to protect the integrity and provenance of control evidence, how to collect and preserve digital evidence, how to apply hashes, signatures, and timestamps for their intended purposes, and how to build traceable records supporting risk assessment, incident response, and audits.

## 1. What is Evidence Integrity?

Evidence integrity is the attribute ensuring that evidence has not undergone uncontrolled alteration since the time it was created or collected under a defined procedure. When needed, the organization must be able to detect changes and account for every authorized operation affecting the evidence.

Examples:

- Login logs are forwarded from a source system to a central log repository. The organization must ensure records are not altered or deleted without authorization during transit and storage.
- An access review report is exported as control evidence. The organization must save the source query, export time, performer, data scope, and a mechanism confirming the file was not modified post-collection.
- A forensic disk image is created during an incident investigation. The organization must record the source device, tool, performer, timestamp, hash value, and all transfers.
- Change approval records are stored in a change management system. The organization must retain version history, approver identity, and timestamps to prove approval occurred before deployment.

Integrity does not equate to content automatically being accurate. A file may remain bit-for-bit intact since collection while the data inside was already wrong at the source system. Thus, integrity must be distinguished from accuracy, authenticity, and completeness of evidence.

## 2. Distinguishing Integrity, Authenticity, Accuracy, and Completeness

These attributes support one another while answering different questions.

| Attribute | Question | Verification Example |
|---|---|---|
| Integrity | Has the content undergone uncontrolled modification since being recorded? | Does the current hash match the hash stored at collection time? |
| Authenticity | Does the evidence truly come from the declared source or subject? | Was the report actually exported from the stated IAM system? |
| Accuracy | Does the information in the evidence reflect the real fact or inspected state? | Is the system clock accurate; did the query fetch the right fields and values? |
| Completeness | Does the evidence cover the entire required scope? | Did the report omit service accounts or systems outside the filter? |
| Reliability | Are the source and creation method trustworthy enough to support conclusions? | Are logs protected, time-synchronized, and guarded against edit rights? |
| Traceability | Can one trace provenance, operations, handlers, and evidence history? | Are Evidence ID, source, timestamp, collector, and handoff history present? |

For example, a report file stored in tamper-evident storage with an unchanged hash may have strong integrity from storage onward. Yet if the initial report was generated with a wrong filter, accuracy and completeness still fail. Without evidence confirming the export source, authenticity also remains unproven.

Therefore, control conclusions must consider multiple attributes. Never use a single technical mechanism like hashing to replace checking provenance, scope, collection method, and data quality.

## 3. Why Protect Evidence Integrity?

Evidence is commonly used to confirm controls are operating, assess residual risk, investigate incidents, and prove the organization met obligations. If evidence is altered or provenance cannot be verified, decisions based on it can be skewed.

Protecting evidence integrity helps:

1. **Maintain assessment reliability:** assessors have grounds to confirm data was not edited post-collection.
2. **Support incident investigations:** preserve logs, forensic images, configs, and transaction records to reconstruct timelines.
3. **Protect governance decisions:** leadership can rely on evidence with clear provenance and history when accepting or treating risks.
4. **Meet audit and compliance requirements:** the organization can explain who accessed, modified, handed off, or used evidence.
5. **Detect tampering:** anomalous changes, log deletions, or file replacements can be identified and investigated.
6. **Reduce disputes:** records with clear sources, timestamps, and chain of custody help parties align on the same data.
7. **Ensure re-testability:** another assessor can retrieve originals, reproduce methods, and confirm conclusions.

Without protecting evidence, the organization may be unable to prove controls operated, pinpoint incident timing, or distinguish raw data from processed copies. This can undermine the reliability of the Risk Register, audit reports, and response records.

## 4. Threats to Evidence Integrity

Risks to evidence may stem from deliberate actions, operational errors, or technical failures.

| Threat Group | Scenario | Potential Consequence |
|---|---|---|
| Intentional modification | Privileged user edits or deletes logs to conceal activity | Loss of investigative capability, false conclusions on control effectiveness |
| Automatic deletion or overwrite | Log retention or storage lifecycle misconfigured | Loss of required data before assessment period ends |
| Source spoofing | Manually created file presented as a system report | Assessors trust data lacking a reliable source |
| Transit corruption | Transmission, format conversion, or sync errors alter content | Received copy does not match source copy |
| Time discrepancies | System clock skewed or time zone unrecorded | Wrong event timeline, difficulty ordering operations |
| Overly broad access | Many individuals can edit, replace, or delete evidence | Hard to assign accountability and higher tampering risk |
| Faulty collection tools | Incorrect query, filter, or export script | Evidence missing records, inflated, or wrong scope |
| Storage media failure | Disk failure, filesystem error, or physical damage | Data loss or corruption |
| Malware infection | Evidence encrypted, modified, or replaced by malware | Stored copy unusable as basis |
| Weak version management | New version overwrites old without saving history | Cannot determine content at decision time |
| Uncontrolled handoff | File sent over insecure channel or without confirmation | Unclear who holds which copy and which copy was used |
| Human error | Wrong file selected, original edited, or metadata misrecorded | Evidence no longer intact or loses context |

Organizations must evaluate both internal and external threats. Log repository admins, service providers, automated tools, and storage processes can all impact evidence integrity.

## 5. Principles for Protecting Evidence Across the Entire Lifecycle

Evidence protection does not begin only when a file enters a repository. Integrity must be considered from the moment data is created through retention expiration and disposal.

```text
Data creation at source system
            ↓
Controlled collection / extraction
            ↓
Verify provenance, scope, and timestamp
            ↓
Hash / sign / timestamp when appropriate
            ↓
Logged transmission and handoff
            ↓
Protected, access-controlled storage
            ↓
Logged retrieval, inspection, and usage
            ↓
Retain per schedule / legal hold if applicable
            ↓
Secure disposal and retain disposal evidence
```

Core principles include:

- Keep originals or initial collections in read-only state where appropriate.
- Record source, time, tool, collector, and method.
- Create working copies for analysis; never modify originals.
- Verify integrity at critical checkpoints such as post-collection, post-transit, and pre-usage.
- Restrict access permissions, log operations, and segregate duties.
- Protect evidence with encryption, backups, and tamper-evident storage aligned with sensitivity.
- Manage versions, retention periods, and preservation holds during investigations or disputes.
- Record all exceptions, incidents, and actions affecting evidence.

## 6. Cryptographic Hashes and How to Use Them

A cryptographic hash is a value computed from data content using a hash function. Given the same algorithm and identical content, the hash output is identical. If content changes, the hash output changes with overwhelming probability. Thus, hashes are commonly used to verify whether a file remains identical to a previously recorded version.

For example, when collecting a control report, the collector can compute a SHA-256 hash of the file and store the hash value alongside the Evidence ID and metadata. When the file moves to a repository or is retrieved for audit, recompute the hash and compare it with the stored value.

### 6.1. Basic Hashing Procedure

1. Identify the exact file or dataset to protect.
2. Collect from an approved source and record source, timestamp, and performer.
3. Compute the hash using an organization-approved algorithm, such as SHA-256 or SHA-512.
4. Store the hash value in a manifest or access-controlled evidence record.
5. Protect the manifest and link it to the collection record.
6. Recompute the hash after transit, upon receipt, upon retrieval, or before analysis per procedure.
7. If values differ, preserve all relevant copies, log the mismatch event, and investigate the cause; never overwrite records to make hashes match.

Example hash commands across operating systems:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "evidence-export.csv"
```

```bash
sha256sum evidence-export.csv
```

These commands only compute the file hash at execution time. For evidentiary value, the organization must also protect the hash output, recording who computed it, which source was hashed, and at what time. If someone with privileges can alter both the file and the manifest, the hash ceases to be an independent check.

### 6.2. What Hashes Prove and Do Not Prove

Hashes can help detect content changes relative to a trusted reference value. Hashes do not by themselves prove:

- That the file originated from the declared system.
- That initial content is accurate or complete.
- That the file was created at the time stated in its filename or metadata.
- That the file creator is the confirmed individual.
- That no changes occurred prior to hashing.
- That the hash value itself was not altered.

Hence, hashes must be protected in a controlled system, bound to provenance and time, or combined with digital signatures, timestamps, and handoff logs. A hash is only one link in the evidence chain.

### 6.3. Selecting Hash Algorithms

Use modern cryptographic hash algorithms approved by the organization. Avoid MD5 or SHA-1 for purposes requiring strong collision resistance due to known weaknesses. If legacy system compatibility is required, document the rationale, limitations, and compensating measures. Algorithm selection must align with cryptographic policies and legal/contractual obligations.

## 7. Digital Signatures and Timestamps

Hashes verify whether content matches a reference version. Digital signatures and timestamps add information about the signing subject and the time at which data existed.

### 7.1. Digital Signatures

Digital signatures use a private key to sign data or a hash of data; verifiers use the corresponding public key to check the signature. When procedures and keys are reliably managed, signatures can support:

- Verifying data has not changed since signing.
- Verifying the signature was created with the private key matching a confirmed certificate or identity.
- Binding signing accountability to a subject under key management policies and authentication procedures.

A digital signature does not by itself prove the key holder had authority or understood the content. Inspect identity, authority, certificate status, signing time, key issuance/revocation processes, and private key protection.

### 7.2. Timestamps

A trusted timestamp can confirm data or a signature existed at a given time per a trusted timestamping service. Timestamps are useful when proving a report, log, or decision was created before or after an event.

File date metadata or workstation clocks are not equivalent to trusted timestamps. Users with permissions can edit metadata; system clocks can be wrong. Use managed, synchronized, auditable time sources; for higher assurance needs, use an appropriate timestamping service.

### 7.3. Key and Certificate Management

Digital signatures are only trustworthy when keys are protected. Organizations must manage issuance, storage, usage, rotation, revocation, and expiration of keys/certificates. Evidence-signing keys may require protection in an HSM or suitable key management mechanism, separated approval permissions, and operation logging. If a key is compromised, reassess the reliability of related signatures.

## 8. Chain of Custody

**Chain of custody** is a continuous record documenting collection, control, access, transfer, storage, and handling of evidence. Its goal is to show under whose control evidence resided, where, at what time, and what actions occurred.

Chain of custody is especially critical for evidence serving incident investigations, contested audits, breach handling, or legal requirements. Nevertheless, traceability principles are also valuable for routine control evidence.

A chain of custody record should contain:

| Field | Content |
|---|---|
| Evidence ID | Unique identifier |
| Evidence description | Name, type, format, size, source device, or system |
| Initial source and location | System, account, device, path, or collection site |
| Collector | Identity, role, and unit |
| Timestamp | Date, time, time zone, and clock source if required |
| Method/tool | Command, tool, version, filters, and collection steps |
| Initial hash | Algorithm and hash value of collected copy |
| Handoff | Deliverer, recipient, timestamp, purpose, and confirmation |
| Storage location | Repository, device, or storage system and reference ID |
| Access/handling | Who accessed, reason, timestamp, and actions performed |
| Re-verified hash | Hash value post-handoff or pre-usage |
| End of retention | Rationale, approval, and disposal method if applicable |

Every handoff must be recorded immediately when it occurs. Do not rely on memory to backfill entries in bulk after an investigation concludes. If gaps exist in the chain, explicitly document them, assess impact, and do not conceal omissions.

## 9. Collecting and Preserving Digital Evidence

Collection procedures depend on evidence type. Logs, config reports, emails, disk images, cloud data, and approval records have distinct traits. Still, core principles must be upheld.

### 9.1. Pre-Collection Preparation

- Define objective, scope, timeframe, and questions to answer.
- Identify data sources, owners, and authorized accessors.
- Identify preservation, privacy, legal, and contractual requirements.
- Choose approved tools, methods, formats, and storage locations.
- Prepare Evidence IDs, chain of custody forms, and hash verification methods.
- For volatile or fast-changing data, determine the proper order of collection.

### 9.2. Collecting Originals and Creating Working Copies

When possible, keep initial collections read-only and create copies for analysis. For forensic images, use appropriate procedures and tools to minimize writes to source media; use write blockers when needed. Document if collection might alter source state, such as accessing a live system or exporting data via API.

Bit-by-bit imaging is not always possible. For SaaS services or cloud platforms, evidence may be exported via API or vendor reports. In such cases, save queries, parameters, account identities, timestamps, scope, API versions, and system responses.

### 9.3. Preserving Originals

Store originals in a repository with access controls, encryption, and backups. Restrict write permissions; segregate evidence repository administration from source data generation where possible. Log access and repository configuration changes. If using immutable or WORM storage, define retention lock durations, exception permissions, and post-expiration disposal procedures.

### 9.4. Verification Upon Retrieval

Before analyzing or providing to audit, verify Evidence ID, location, access permissions, hash, and metadata. If files move between systems, compare hashes at sending and receiving points. If hashes mismatch, quarantine affected copies and investigate; do not continue using them as if nothing happened.

## 10. Protecting Logs and Audit Trails

Logs are critical evidence for proving control operations and reconstructing events. Unprotected logs can be altered by administrators, applications, malware, or automated retention processes.

Log protection measures include:

- Forwarding critical logs to a centralized repository isolated from source systems.
- Restricting delete, edit, and log-collection config change permissions.
- Segregating system operations permissions from log repository administration where appropriate.
- Synchronizing time using managed time sources and monitoring drift.
- Logging collector status, forwarding errors, data gaps, and config changes.
- Applying immutable storage or integrity checks commensurate with criticality.
- Protecting logs with encryption, backups, classification, and retention schedules.
- Monitoring anomalous log access or deletion activity.

Never rely solely on logs local to a compromised host to prove what occurred, as actors may have privileges to alter local logs. Centralized logs, independent sources, network logs, identity logs, and vendor evidence support cross-verification.

### 10.1. Time Synchronization

Event ordering can be misinterpreted if systems use different time zones or clocks. Organizations should establish a time standard, sync from approved sources, and explicitly record time zones or use UTC when exchanging data across systems. Monitor drift and log time sync failures.

### 10.2. Log Gaps

If log collection stops or logs are lost, record the timeframe, system, event types, and known cause. Never interpret "no logs" as "no events." A log gap is an evidence limitation and may represent a control finding requiring remediation.

## 11. Tamper-Evident Storage and Segregation of Duties

Immutable storage (WORM) can prevent or restrict data modification over a configured duration. This mechanism is useful for logs, audit records, control reports, and investigation evidence.

When designing, examine:

- Retention periods and data lock conditions.
- Who can create, read, export, modify policies, or delete data post-expiration.
- Whether legal hold or preservation mechanisms exist during investigations/disputes.
- Whether copies exist in independent fault domains and undergo restore testing.
- Whether logs capture every access, policy change, and deletion request.
- Whether data remains readable in usable formats throughout the retention period.
- Whether cost, capacity, privacy, and disposal requirements are balanced.

Immutable storage does not eliminate all risks. If data is wrong initially, the system may immutably retain bad data for a long time. If admin accounts or retention policies are misconfigured, protection weakens. Hence, control creation, verification, repository administration, and disposal end-to-end.

Segregation of duties reduces the risk that one individual can create, alter, and delete evidence undetected. For example, system operators generate reports; evidence custodians receive and store them; independent assessors verify sources and hashes; repository admins cannot arbitrarily alter audit conclusions.

## 12. Integrity Verification During Transit and Handoff

Evidence may pass across multiple systems, teams, and vendors. Each transfer is a checkpoint requiring verification.

A handoff procedure may include:

1. Sender confirms Evidence ID, version, size, and hash.
2. Sender uses an approved, authenticated, encrypted transfer channel.
3. Receiver confirms receipt of the right file and recomputes the hash.
4. Both parties record timestamp, identities, purpose, and handoff status.
5. If hashes mismatch or files fail to open, log an incident and request retransmission from the protected original.
6. Receiver stores evidence in an approved repository and updates the chain of custody.

Never send sensitive evidence via personal accounts, public links, or unapproved sharing services. When providing to auditors or third parties, use time-bound, authenticated, permissioned sharing channels with access logging.

## 13. Version Management and Legitimate Modifications

During assessments, evidence may require annotation, redaction, or format conversion. These operations must occur on working copies, be documented, and preserve originals per policy.

Distinguish:

- **Original:** the copy collected from the source or the designated source record in the process.
- **Preserved copy:** the copy stored with protective safeguards and verification details.
- **Working copy:** the copy used for analysis, filtering, annotation, or redaction.
- **Released copy:** the copy provided to recipients or audit within an approved scope.

Each derivative copy must link to its source via ID, version, timestamp, creator, actions performed, and its own hash. If redacting data, state which fields were redacted and why. Never present an edited copy as an original.

When correcting metadata errors or adding context, create a new version and record history. Never overwrite original files to fix names, dates, or content without leaving an audit trail.

## 14. Protecting Sensitive Evidence and Privacy

Control evidence may contain credentials, personal data, IP addresses, architecture diagrams, security configs, vulnerabilities, and customer info. Protecting integrity must go hand-in-hand with confidentiality and privacy.

Principles to apply:

- Collect only what is strictly needed for assessment objectives.
- Classify evidence by sensitivity level and apply handling labels.
- Encrypt at rest and in transit per cryptographic policy.
- Restrict read, export, download, and sharing permissions.
- Log access and review permissions periodically.
- Mask or pseudonymize data in released copies when raw values are unnecessary.
- Retain per legal, contractual, and policy periods; apply legal holds when required.
- Securely destroy upon expiration when no retention obligation remains.

Redaction alters the content of a released copy, so explicitly label it as a processed copy and maintain linkage to the protected original. Encryption secures confidentiality yet does not by itself guarantee integrity without appropriate authentication or verification mechanisms.

## 15. Evidence from Vendors and Cloud Services

When evidence resides with a vendor, the organization may not directly manage storage infrastructure or log generation processes. Define responsibilities and obtainable evidence based on contracts, service architecture, and criticality.

Questions to ask:

- Which systems does the vendor use to generate and store evidence?
- Who holds permissions to administer, edit, delete, or change retention?
- Are logs protected from service administrators or compromised accounts?
- Are export mechanisms, APIs, signatures, hashes, or integrity reports available?
- Does the vendor log access and changes to the log repository?
- Does evidence cover relevant sub-services or subservice organizations?
- During an incident, what is the SLA for supplying logs and investigation support?
- Upon contract termination, how can the organization export, verify, and destroy copies?

Contracts may specify report access rights, incident notification timelines, log retention periods, export formats, right-to-audit clauses, and evidence preservation duties. Organizations must verify these terms are actually implemented rather than keeping the contract as sole evidence.

## 16. Procedure When Evidence Tampering is Detected

If hashes mismatch, logs are missing, or tampering signs appear, treat it as an event affecting evidence reliability.

1. **Preserve existing copies:** do not delete, overwrite, or try to fix hashes to match; quarantine suspect copies per procedure.
2. **Record the finding:** Evidence ID, source, timestamp, discoverer, hash values, and observed discrepancy.
3. **Restrict access:** temporarily restrict permissions that could further alter data where appropriate and approved.
4. **Verify independent sources:** locate replicas, transfer logs, sent/received copies, snapshots, or secondary sources to reconcile.
5. **Investigate root cause:** determine whether it was a transit error, conversion, misconfiguration, valid action, or unauthorized tampering.
6. **Assess impact:** identify which control conclusions, incident investigations, or decisions rely on the affected evidence.
7. **Notify and escalate:** inform the evidence owner, risk governance, infosec, legal, or management based on severity.
8. **Restore or re-collect:** re-obtain from a trustworthy source if still possible; explicitly log replacement copies and limitations.
9. **Update conclusions:** flag affected evidence as unreliable or insufficient; reassess residual risk if needed.
10. **Remediate root cause:** improve permissions, storage, transit, synchronization, monitoring, or handoff procedures.

Do not delete a discrepant copy after re-collecting a clean copy. The discrepant copy may be critical evidence to determine root cause. Retention, quarantine, or disposal must follow procedures and applicable legal requirements.

## 17. Practical Example: Preserving Access Change Evidence

An organization must prove that all access permission changes to the customer data warehouse are approved and logged. During an audit, assessors request permission change logs, approval tickets, and the current permission list.

### 17.1. Risks to Evidence

Logs are currently stored locally on the application server for 30 days. System administrators have permission to delete logs; server clocks are inconsistently synchronized. Permission reports are manually exported to spreadsheets and sent via email. There are no hashes or version history.

These weaknesses impair the ability to prove logs are complete, timely, and unaltered. Spreadsheets can be edited post-export; emails may hold versions differing from stored copies; clock skew makes reconciliation with approval tickets difficult.

### 17.2. Designing Safeguards

| Risk | Safeguard | Verification Evidence |
|---|---|---|
| Admin deletes local logs | Forward logs to an isolated central repository; restrict delete rights | Forwarder config, log store permissions, admin logs |
| Missing or wrong-time logs | Synchronize clocks and monitor collection health | NTP config, offset reports, collector alerts |
| Spreadsheet altered post-export | Store original read-only, compute SHA-256, and protect manifest | Original, hash, manifest, and intake log |
| Unclear who received evidence | Apply Evidence ID and chain of custody | Handoff form, sender/receiver, timestamp, and hash confirmation |
| Report cannot be reproduced | Save query, filters, tool version, and export timestamp | Query/script, metadata, and reproduction guide |

### 17.3. Audit Period Collection Process

The responsible owner defines the population of permission changes from change management and source logs. Data is exported via a read-only account; queries, timestamps, scope, and source are recorded. The file is hashed immediately upon collection, placed into a controlled evidence repository, and hash-verified upon intake. Assessors reconcile logs against tickets and permission lists, documenting any mismatches.

If logs are found missing from the central repository for a timeframe, record the gap and seek alternative sources such as platform audit logs, snapshots, or vendor copies. Never conclude no changes occurred simply because logs are absent.

## 18. Testing and Monitoring Evidence Protection Effectiveness

Evidence protection mechanisms must themselves be tested like any other control. Organizations should define criteria and frequency based on criticality.

| Control | Testing Method | Expected Result |
|---|---|---|
| Hashes and manifests | Recompute hashes after transit and retrieval | Values match trustworthy stored records |
| Repository permissions | Test with role-based accounts; review write/delete rights | Only authorized personnel perform appropriate actions |
| Immutable storage | Inspect retention policies and attempt edit/delete in test environment | Unauthorized operations blocked or logged as designed |
| Time synchronization | Measure offsets and check alerts when time sources fail | Offsets stay within approved thresholds and errors alert |
| Chain of custody | Sample records to trace all handoffs | Actors, timestamps, purpose, locations, and confirmations complete |
| Evidence repository backups | Perform sample restores and compare hashes | Restored copies are usable and retain identical content |
| Access logs | Inspect access logs and anomalous behavior alerts | Access is logged and investigable |

Trackable metrics:

- Percentage of evidence with complete hashes and metadata.
- Percentage of successful hash verification checks.
- Count of hash mismatches or missing evidence.
- Percentage of complete chain of custody records.
- Count of accounts with edit/delete permissions on the evidence repository.
- Count of log gap incidents exceeding thresholds.
- Pass rate of evidence repository restore tests.
- Count of findings related to retention, access rights, or time synchronization.

Each metric requires a definition, scope, source, frequency, and owner. A high hash-match rate does not by itself prove all evidence is authentic or complete; combine with provenance and scope checks.

## 19. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Control owner | Define required evidence, sources, periods, and acceptance criteria |
| Evidence collector | Collect per procedure, record metadata, generate hashes, and log chain of custody |
| Source system owner | Ensure logs and source data are generated, protected, and supplied within scope |
| Evidence repository admin | Manage storage, permissions, retention, backups, and access logs |
| InfoSec / SOC | Preserve logs, support investigations, check tampering signs, and perform technical verification |
| Risk governance | Link evidence to controls, residual risk, findings, and treatment plans |
| Legal / Compliance | Advise on retention, sharing, legal holds, and relevant obligations |
| Audit / Independent assurance | Inspect provenance, scope, integrity, and evidence limitations |
| Vendor | Preserve and supply evidence per contract; support verification and investigations |

For critical evidence, segregate data creators, repository admins, and verifiers. Admin privileges should not implicitly include altering conclusions or deleting access trails. Exception permissions must be approved and logged.

## 20. Records and Fields for the Evidence Register

The Evidence Register manages the evidence catalog, linking each file or dataset to controls, assessment periods, and conclusions.

| Field | Content |
|---|---|
| Evidence ID | Unique identifier |
| Control ID / Risk ID | Associated control and risk |
| Evidence title/type | Name and category of evidence |
| Source | System, device, vendor, or creator |
| Scope/period | Data scope and period |
| Collected by/at | Collector and timestamp |
| Method/tool | Method, tool, version, query, or filters |
| Original/reference | Original location or preserved copy reference |
| Hash algorithm/value | Hash algorithm and value |
| Signature/timestamp | Signature or timestamp details if applicable |
| Chain of custody | Link to handoff and access records |
| Integrity status | Most recent integrity verification status |
| Sensitivity/access | Data classification and access permissions |
| Retention/legal hold | Retention period and hold status |
| Review conclusion | Supported assertion, limitations, and outcome |
| Version/history | Version and operation history |

The Evidence Register need not contain all raw evidence data. It can store metadata and references to protected storage. Ensure links do not break when renaming, migrating, or changing storage systems.

## 21. Common Mistakes

- **Assuming hashes prove provenance:** hashes only compare content against a reference value; provenance and timing must be verified independently.
- **Storing hashes unprotected alongside files:** if both can be edited by the same person, tamper detection is weakened.
- **Keeping only edited copies:** working or redacted copies do not replace protected originals.
- **Failing to record handoff actors and timestamps:** chain of custody breaks and control over evidence becomes unclear.
- **Relying on file metadata to prove time:** create/modify dates can be altered; appropriate time sources and timestamps are needed.
- **Ignoring time synchronization:** logs from multiple systems can create wrong timelines.
- **Giving source admins full edit rights to the evidence store:** lacks segregation of duties and increases concealment risk.
- **Failing to check population and queries:** evidence may remain intact bit-for-bit yet omit data due to bad filters.
- **Assuming immutable storage is sufficient:** bad data from the source can still be immutably stored; verify before intake.
- **Ignoring hash mismatches:** overwriting or recomputing hashes without investigating destroys tampering traces.
- **Failing to manage retention and legal holds:** evidence may be deleted before investigation concludes or over-retained unnecessarily.
- **Failing to protect confidentiality:** intact evidence exposed to unauthorized users creates new risks.

## 22. Self-Check Exercise

An audit team receives a CSV report of privileged accounts via email. The sender states the file was exported from the IAM system at month-end. The file lacks a hash, saved queries, or filters; the filename includes an export date but lacks a reliable timestamp. Two days later, the sender emails another file with the same name containing different rows, stating they "fixed formatting."

Propose how to handle this:

1. Which evidence attributes remain unproven?
2. What supplemental information and evidence must the audit team request?
3. What should be done with the two received files?
4. How should re-collection and preservation proceed?
5. When can the report be used to draw control conclusions?

**Suggested Answer:**

- Authenticity, integrity, completeness, timeliness, and traceability are not adequately proven. Filenames do not prove timing; two differing versions lack explanatory history.
- Request the source system, exporting account, timestamp and time zone, query/filters, account population, performer, reason for editing, and evidence of changes.
- Retain both files as received copies, assign separate Evidence IDs, hash each copy, and record timestamps/senders; do not overwrite or delete the first copy.
- Request re-export from an approved source using an appropriate account; save query, scope, and metadata; compute hash immediately upon collection; transfer over a secure channel; confirm hash on receipt; store original read-only and create a separate working copy.
- Only use for conclusions after provenance, scope, completeness, and edit history are adequately verified. If unverifiable, document limitations and do not treat the report as sufficient evidence.

## 23. Connecting Evidence Integrity to the Risk Governance Cycle

Evidence integrity protects the data foundation organizations rely on to evaluate controls and make decisions. When evidence has clear provenance, integrity, and history, organizations can verify control effectiveness, assess residual risk, investigate incidents, address findings, and justify outcomes to auditors.

```text
Define control objectives and evidence requirements
                 ↓
      Collect from verified sources
                 ↓
 Record metadata, hash/signature/timestamp
                 ↓
     Handoff per chain of custody
                 ↓
   Controlled storage and access
                 ↓
  Verify integrity and data quality
                 ↓
 Assess controls and residual risk
                 ↓
 Audit, remediate findings, and improve
```

A strong evidence integrity process must answer: where did the evidence originate; who collected it; when was it created and handed off; was it altered; who accessed it; is the data complete and accurate; and which copy supported the conclusion? When these questions are answered through appropriate records and safeguards, evidence reliably and verifiably supports information security risk governance decisions.
