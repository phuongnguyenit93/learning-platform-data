# Evidence preservation in personal data incidents and breaches

## 1. Lesson objectives and context

A system detects a service account abnormally retrieving large numbers of customer profiles. Operations immediately rotates access keys and restarts the application. Those actions may stop ongoing harm, yet they can also wipe active sessions, ephemeral logs, in-memory data, or configuration state at the time of the incident. If evidence is not properly preserved, the organization struggles to determine which data was accessed, when, who is accountable, and whom it must notify.

**Evidence preservation** is the process of identifying, capturing or storing appropriate copies, protecting integrity, documenting provenance, and governing access to information capable of verifying an incident. Within **Data Incidents and Breaches**, evidence may include logs, access records, IAM events, cloud configurations, server state, query outputs, data copies, data-sharing contract records, and response decisions.

This lesson belongs to the **SECURITY_DATA_PROTECTION_PRIVACY** module, where privacy must be protected across the personal data lifecycle: purpose definition, data minimization, transparent notice, subject rights, Privacy by Design, sharing controls, retention, deletion, and privacy impact assessments. Accordingly, **collecting evidence is itself a personal data processing activity**. Preservation must enable investigation without inadvertently creating another uncontrolled store of sensitive data.

After this lesson, learners will be able to:

1. Distinguish among **preservation**, **collection**, **analysis**, and **presentation** of evidence.
2. Identify evidence sources matched to investigative questions and volatility.
3. Design a **chain of custody**, verify integrity, and construct a timeline.
4. Coordinate preservation with containment, system recovery, and data subject privacy rights.
5. Apply protection mechanisms, access restrictions, retention, and deletion of evidence per purpose and applicable rules.

## 2. What questions does evidence preservation answer?

When unauthorized data access or disclosure is suspected, distinguish **what is known**, **what is assumed**, and **what can be verified** with concrete evidence sources.

| Investigative question | Potential evidence sources | Cautions |
|---|---|---|
| When did the event start? | Application logs, logins, API gateway, monitoring systems, config change timestamps | Source clocks may drift; log ingestion time differs from event time |
| Which identity acted? | IAM, sessions, DB audits, tokens/service accounts, MFA | Account name in logs does not always confirm the real human operator |
| Which resources were accessed? | Object storage access logs, query audits, endpoint request IDs, file accesses | Granted permission does not equate to data actually being read |
| Which personal data categories? | Data catalogs, schemas, field classifications, dataset versions, export metadata | Avoid opening/copying entire plaintext datasets if metadata suffices to scope |
| Was data exported externally? | Network flows, API egress, artifact download history, webhooks, proxies, and DLP | A successful request does not prove recipient storage; missing logs do not prove non-occurrence |
| Was data modified or deleted? | Change audits, transaction logs, object versions, snapshots, checksums | Current records may differ from state at incident time |
| What impact did response actions have? | Incident tickets, command history, IAM changes, deploy schedules, operator logs | Investigation and containment actions themselves can alter systems |
| With whom was data shared? | Approval records, contracts, webhook deliveries, recipient logs, artifact IDs | Distinguish routed, received, accessed, and processed recipients |

**Evidence does not draw conclusions by itself.** For instance, a log showing successful file export does not reveal who opened the file or whether data was forwarded. Investigations must state the certainty level of each finding.

### 2.1. Four commonly confused concepts

| Activity | Purpose | Expected outcome |
|---|---|---|
| **Preservation** | Prevent data sources from disappearing, being overwritten, or altered without control | Evidence/sources maintained under controlled conditions |
| **Collection** | Obtain copies, snapshots, or extracts of relevant data via authorized procedures | Artifact with provenance, timestamp, method, and identifier |
| **Analysis** | Correlate evidence to test hypotheses about the incident | Timeline, findings, limitations, and substantiated conclusions |
| **Reporting** | Present findings tailored to target audiences | Technical report, impact assessment, decision record, and notices as needed |

An operational backup is not automatically valid **forensic evidence**: it may lack provenance, timestamps, integrity guarantees, or access history. Conversely, not every incident requires full disk imaging; collection methods depend on risk, volatility, and authorized scope.

## 3. Operational principles upon incident detection

### 3.1. Protecting people and limiting harm comes first

If personal data is actively leaking, do not delay necessary containment just to obtain a pristine snapshot. Response teams must balance **stopping harm, maintaining services, and preserving evidence**. Where feasible, capture volatile evidence under control **before or concurrently with** containment; log the timing and impact of every decision.

For example:

- If an API key is being abused, it may require **immediate revocation**. Before or right after revoking, save audits of the key, permission scope, and related uses if doing so does not delay risk containment.
- If object storage is publicly shared, **close access** to prevent further downloads; simultaneously record before/after configurations, access logs, and object version history.
- If a workload is compromised, consider **network isolation** and collecting volatile state via qualified specialists rather than impulsively rebooting and wiping memory traces.
- If sensitive evidence resides on a user's device, never ask employees to send screenshots or copies over personal email/chat.

**There is no single fixed sequence for every incident.** Plans must be approved by the incident owner based on urgency, capture feasibility, and personal data impact.

### 3.2. Six fundamental principles

1. **Lawful and scoped:** define investigative purpose, collection authority, data subjects, and systems permitted for processing.
2. **Least alteration possible:** prefer collection methods that minimize source changes; document any unavoidable alterations.
3. **Traceable provenance:** every artifact carries an ID, source, collector, timestamp, method, and transfer history.
4. **Verifiable integrity:** use cryptographic hashes, restricted write access, tamper-evident storage, and re-verification mechanisms.
5. **Confidentiality and minimization:** limit viewers; never broadcast documents containing customer data to broad investigation channels.
6. **Time-bound accountability:** preserve on an approved basis, with review processes for ongoing retention and lawful deletion/release once no longer needed.

## 4. Role assignment and access setup

| Role | Primary responsibilities | Important boundaries |
|---|---|---|
| Incident commander | Direct response, balance containment and collection, log decisions | Do not arbitrarily expand personal data viewing scope |
| Response/forensics staff | Collect, build manifests, check hashes, analyze via working copies | Do not alter original evidence outside authorized procedures |
| System owner / SRE | Locate sources, log TTLs, take snapshots, execute recovery | Document side effects of infrastructure changes |
| Data protection / privacy lead | Assess personal data scope, minimization, and subject rights | Restrict proliferation of plaintext records in case files |
| Legal / compliance | Assess duties, special preservation bases, notifications, and evidence holds | Do not assume every incident requires indefinite retention |
| Evidence vault custodian | Manage artifact IDs, viewing permissions, transfer history, and deletion | Separate vault admin rights from arbitrary data-reading rights |
| Service providers / partners | Provide evidence per contracts and lawful rights | Verify scope, timeframe, and reliability of extracts |

In smaller organizations, one person may wear multiple hats, yet records must clearly state **who decides**, **who collects**, **who verifies**, and **who has access**. For children's, financial, or official identity data, tighten access restrictions on originals holding high-risk data.

## 5. Evidence preservation workflow from detection

~~~mermaid
flowchart TD
    A[Detect incident indicator] --> B[Classify urgency and data risk]
    B --> C[Assign owner and authorized scope]
    C --> D[Identify evidence sources, TTLs, and loss risks]
    D --> E{Immediate containment needed to reduce harm?}
    E -->|Yes| F[Contain per runbook and log changes]
    E -->|Safe to capture first| G[Capture volatile evidence]
    F --> G
    G --> H[Collect copies, snapshots, logs, and metadata]
    H --> I[Hash, manifest, chain of custody]
    I --> J[Encrypted, restricted-access evidence vault]
    J --> K[Analyze working copies, correlate multiple sources]
    K --> L[Impact assessment, decisions, and reporting]
    L --> M[Review retention limit, release or lawfully delete]
~~~

### 5.1. From initial indicators to preservation scope

Generate a unique **incident_id** and record:

- Detection time, reporter or detecting system, indicator type, and confidence level.
- Potentially involved systems, tenants, storage regions, applications, and accounts.
- Priority investigative questions; which evidence is required to answer each.
- Whether systems hold personal data and corresponding sensitivity classifications.
- Log retention, rotation, expiration, auto-deletion mechanisms, and snapshot capabilities.
- Individuals authorized to decide containment, collection, and internal/external sharing.

**Initial scope may need expansion** upon new discoveries, yet every expansion must be justified and logged; never cite investigation as a pretext to copy all unrelated customer data.

### 5.2. Priority order by volatility

| Source type | Risk of loss | Actions to consider |
|---|---|---|
| RAM, running processes, open connections | Lost on reboot, process stop, autoscale | Qualified specialist captures volatile state under control if needed and feasible |
| Ephemeral containers/pods/VMs | Replaced by orchestrator or autoscaler | Record IDs, configs, deployments, events, and suitable snapshots before loss |
| Temporary logs, queues, caches, buffers | Short TTL, overwrite, retry, or drain | Immediately save scoped extracts; record rotation rates and conditions |
| Sessions/tokens, IAM events | Altered after revocation or rotation | Save permission history, audits, and revocation timestamps; never paste live tokens into reports |
| Cloud audit/flow logs | Ingest lag, service-defined retention windows | Preserve event sources and verify remaining retrieval window |
| Databases, object storage, exports | Altered or deleted by jobs | Snapshots/versions, export metadata, access logs, and related configurations |
| Backups, records, tickets, deploy history | Longer retention yet still overwritten on schedule | Confirm retention policy, scope, and link to the incident |

Do not treat this volatility table as license to arbitrarily dump live machine memory. Memory capture and sensitive data handling require skilled personnel, authorized privileges, and vetted procedures.

## 6. Properly collecting evidence categories

### 6.1. Application, API, and authentication logs

Prioritize attributes useful for reconstructing events: **event_id, request_id, actor/service reference, tenant, UTC timestamp, action, resource_id, decision, status, record count, and export ID** when available. Avoid pulling full request/response bodies containing personal data unless strictly necessary and approved.

Verification steps:

1. Identify where logs are generated, who administers them, and how long they persist.
2. Log extraction queries: time range, source, filter conditions, format, and operator.
3. Export via reliable mechanisms avoiding content alteration during download; where supported, preserve originals with metadata.
4. Compute artifact hashes immediately after collection; record event count, time range, and coverage gaps.
5. Cross-check against other sources: gateway, WAF, IAM, DB, storage, SIEM, event consumers.

Missing logs at time T may stem from a stopped collector or log expiration; mark this as an **evidence gap**, never inferring "no access occurred."

### 6.2. Databases and stored data

Distinguish **affected records** from **the entire database**. When you only need to determine which rows a query touched, query audits, transaction metadata, or authorization policy records may answer without copying all data.

If snapshots or copies are necessary:

- Record **source, timestamp, snapshot type, consistency, scope**, and operational impact.
- Retain schema version information, transaction logs, and relevant access permissions.
- Avoid running analytical queries that mutate originals; analyze read-only copies or controlled investigation environments.
- Identify encryption key locations, restore rights, and snapshot protections. An encrypted snapshot is not automatically anonymous.
- Note that a snapshot represents a single point in time and **does not prove all prior states**.

For object storage, consider version history, read/download events, bucket permissions, ACLs, policies, public access, signed URL issuance history, and lifecycle state. Disabling public sharing may alter configurations under investigation; record before/after configs when feasible.

### 6.3. Cloud, containers, microservices, and SaaS

A microservice incident may span multiple deployments, pod lifecycles, and service accounts. Useful evidence can include:

- Cloud audits of **who modified IAM**, created tokens/keys, altered policies, or accessed resources.
- Container image digests, deployment versions, secret-free runtime parameters, pod/instance lists, and restart counts.
- Kubernetes events, API audits, namespace configurations, and service account permissions.
- API gateway, service mesh, network flows, DNS/proxy metadata, and trace IDs linking services.
- Artifact creation/deletion events, storage access logs, webhook deliveries, and data export jobs.
- Logs from SaaS providers, retention limits, export versions, and vendor confirmations.

**Vendor-provided evidence** must record source name, extractor, timestamp, retrieval method, format, and coverage limits. Never assume every SaaS platform permits forensic imaging or provides events at the same granularity as self-managed infrastructure.

### 6.4. Devices and volatile memory

Memory can hold keys, tokens, plaintext personal data, and session details. Privacy risks of memory dumps are typically far higher than minimized logs. Capture only when required to test critical hypotheses, by authorized personnel following approved procedures.

For employee or customer devices, evaluate **ownership, inspection rights, labor rules, consent/processing basis, and private data scope**. Never use system admin rights as automatic justification to copy all personal data on a device. When transferring a device to specialists, record custodian handoff, condition, seals, and timestamp.

## 7. Integrity: hashes, tamper controls, and provenance

A **cryptographic hash**, such as SHA-256, produces a digest representing an artifact's byte sequence. Two copies sharing an identical hash verify that bytes have not changed, provided the algorithm is sound and used properly. However:

- A hash **does not prove initial content was truthful**, who created it, or that timestamps are authentic.
- If an attacker controlled the source prior to capture, the artifact may have been altered **before hashing**.
- If an export tool reformats, re-sorts, compresses, or normalizes output, the resulting file's hash verifies only **that export**, not raw source bytes.
- Hashing is an integrity verification control, **not a substitute for encryption** to protect personal data confidentiality.

### 7.1. Basic verification workflow

1. Assign an **evidence_id** and record source, collection method, timestamp, and collector.
2. Compute SHA-256 immediately upon receiving the artifact into the controlled collection zone; store in manifest.
3. Place the artifact into an encrypted vault with restricted access, access monitoring, and tamper/deletion protections.
4. When creating working analysis copies, recompute the copy's hash and compare against the recorded value; if mismatched, log the anomaly and investigate.
5. Avoid analyzing originals directly whenever possible; any derived analysis product receives its own derived artifact ID linked to provenance.

Example command to **read a hash** in Windows PowerShell on a properly collected illustrative file:

~~~powershell
Get-FileHash -LiteralPath "C:\Evidence\incident-demo\api-audit-copy.jsonl" -Algorithm SHA256
~~~

This command only computes the hash of the file at the path. It **does not create a chain of custody**, validate the source, or guarantee the artifact was unaltered prior to collection. Never put paths containing personal details, tokens, or record contents into public reports.

### 7.2. Tamper-resistant storage and time attestation

Some stores support **object lock, WORM, versioning, append-only logs, or signed storage**. These help detect or restrict post-collection modification, yet still require:

- Separation of duties among collectors, analysts, and retention-policy admins.
- Controls over changing retention, deleting objects, revoking keys, and IAM administration.
- Monitoring reads, writes, copies, and permission changes on the evidence vault.
- Documenting clock skew or lag across sources, collectors, and storage.
- Periodic testing of artifact restoration and readability within permitted retention windows.

Never declare evidence "immutable" simply because it was moved to another bucket; verify the **actually enforced** protection policies and admin permissions of that bucket.

## 8. Chain of custody: evidence management and handoff tracking

**Chain of custody** is a continuous record showing when an artifact was created or collected, who controlled it, to whom it was transferred, for what purpose, where it resided, what changed, and its condition. For digital evidence, chain of custody combines:

- **Identification:** incident_id, evidence_id, artifact type, source, and link to incident.
- **Provenance:** host/service, executing account, collection method, tool version if relevant.
- **Timestamps:** event time at source, collection time, vault ingestion time; explicit time zone/UTC.
- **Integrity:** hash, size, format, retention/sealing policy.
- **Transfer history:** sender, recipient, action, timestamp, reason, and approval authority.
- **Transformations:** format conversions, decompression, creating working copies, redaction, or sub-extractions.

### 8.1. Example chain of custody table

The rows below are **purely hypothetical illustrations**.

| Time UTC | Evidence ID | Person/role | Action | Original & integrity | Purpose |
|---|---|---|---|---|---|
| 2026-11-30 03:05 | EV-005 | Authorized SRE | Exported audit by time range, assigned export job | Recorded collector source and extraction query | Preserve logs nearing expiration |
| 2026-11-30 03:08 | EV-005 | Collector | Computed SHA-256 and updated manifest | Original hash logged in controlled vault | Verify initial capture |
| 2026-11-30 03:11 | EV-005 | Vault custodian | Ingested artifact into encrypted storage | Verified ingest hash matches | Protect original copy |
| 2026-11-30 03:40 | EV-005-COPY1 | Investigator | Created analysis copy | Copy hash matches original hash | Analyze without altering original |
| 2026-11-30 04:15 | EV-005-REPORT | Analyst | Produced minimized timeline | Linked derivation to EV-005-COPY1 | Supply findings to incident team |

Do not enter phone numbers, ID numbers, or customer email contents directly in a chain of custody table. Use artifact references and permissioned systems when detail review is needed. If content is masked/redacted, **maintain clear linkage** between the protected original and the minimized report.

### 8.2. Common chain-of-custody breaks

- Collector sends files to colleagues over personal chat apps without recording recipients and spawned copies.
- File is opened and saved in an editor before hashing, then the edited version is treated as original.
- Analyst writes notes directly into the original file or renames it without logging.
- Multiple teams extract separately without unified evidence_ids and queries, making results incomparable.
- Vault allows deleting or replacing originals without auditing.
- Missing capture timestamps, collector lag, schema versions, or time zones.

## 9. Timeline construction and clock skew handling

An event may carry four distinct timestamps:

1. **Event time:** when the source system believes the action happened.
2. **Ingestion time:** when the collector received the log.
3. **Acquisition time:** when investigators collected the artifact.
4. **Analysis time:** when data was analyzed and entered into the timeline.

These timestamps are not interchangeable. For instance, a collector may lag by 8 minutes; recording "access happened at log receipt time" scrambles event ordering.

### 9.1. Timeline construction workflow

| Step | Action | Output to record |
|---|---|---|
| Normalize | Convert displayed times to UTC while keeping raw value and source time zone | Original timestamps preserved |
| Assess reliability | Check NTP sync, clock offset, or queue lag | Uncertainty bounds if exact offset unknown |
| Correlate | Join request_id, trace_id, actor, tenant, resource, and export_id | Activity path across services |
| Reconcile | Compare IAM, DB, gateway, storage, and response audits | Spot conflicting events or gaps |
| Classify | Tag events as "verified," "indicative," or "insufficient evidence" | Never conflate inference with direct evidence |
| Link citations | Tie each timeline row to evidence_id and location in working copy | Conclusions remain verifiable |

Each timeline line should reference artifacts, versions, and query filters; never paste raw personal data into reports just as examples.

## 10. Privacy by Design in evidence collection and handling

Investigating a data leak can itself create secondary leak risks. For instance, to verify how many profiles an API exported, investigators do not need to store plaintext lists of full names, account numbers, national IDs, and medical records by default.

### 10.1. Minimizing by investigative question

| Question | Preferred evidence | When to expand |
|---|---|---|
| How many records were accessed? | Query audits, export metadata, row counts, dataset scope | Only if logs cannot distinguish subject groups |
| Which sensitive data appeared in export? | Schema/data catalog, classification tags, field mapping version | Only when needing to verify actual exported fields, with approval and isolated environment |
| Who downloaded the data? | IAM/sessions, storage access events, request traces | Only if log identities are insufficient and additional authorized data is needed |
| Was data altered? | Transaction logs, object versions, artifact hashes | Only when specific record comparison on controlled copies is required |
| Are children affected? | Profile categories, dataset labels, counts, and attribute relations | When needing to identify subjects per handling duties, keep lists segregated and tightly restricted |

**Keeping originals for investigation does not mean everyone can read originals.** Maintain a restricted evidence vault alongside aggregated, masked, or minimally excerpted reports for other teams making decisions. When creating derived versions, document the method and link to the original artifact.

### 10.2. Access control and analysis environment

- Encrypt appropriately in transit and at rest; keep keys separate from analyst accounts.
- Enforce role- and task-specific access; if plaintext reading is needed, use **just-in-time** access or risk-based approval.
- Avoid copying evidence to personal laptops, public test buckets, or unapproved AI/analytics services.
- Disable or restrict auto-sync, search indexing, and payload logging inside analysis environments.
- Audit all evidence views, shares, extractions, copies, and deletions.
- Control data residency and cross-border transfers where required by law, contract, or policy.
- For children's, health, financial, and official identity data, limit plaintext lists to personnel directly handling them.

### 10.3. Evidence preservation vs. right to erasure

The right to erasure does not always mandate immediately deleting evidence lawfully retained for investigation, legal obligations, or dispute resolution. Conversely, "an incident occurred" cannot justify keeping all personal data forever.

Establish concrete decisions on:

1. **Basis and preservation scope:** which artifacts must be kept and why.
2. **Retention period:** when necessity will be reviewed, and who approves extension or termination.
3. **Access rights:** investigation, privacy, legal teams, and relevant authorized parties.
4. **Subject request handling:** how to verify, respond, and fulfill rights when evidence contains their data.
5. **Closure:** purge working copies, temporary downloads, auxiliary logs, partner copies, and handle originals per policy.

If a **legal hold** or specific preservation duty applies, log the basis, decision-maker, scope, and review milestones. Normal retention policies, deletion workflows, and legal holds must be coordinated to avoid accidental deletion or excessive retention.

## 11. Sample manifest and evidence record

A manifest indexes artifacts, supporting integrity checks and retrieval during reviews. The YAML sample below is **hypothetical**, containing no real personal data or live hashes:

~~~yaml
incident_id: INC-DEMO-2026-011
evidence_id: EV-005
title: API access audit for suspicious export window
source:
  system: api-gateway-test
  tenant_scope: tenant_demo
  source_ref: log_stream_demo_08
  time_from_utc: "2026-11-30T02:45:00Z"
  time_to_utc: "2026-11-30T03:10:00Z"
acquisition:
  acquired_at_utc: "2026-11-30T03:12:00Z"
  acquired_by: responder_demo_04
  method: approved_log_export
  query_ref: query_record_demo_13
artifact:
  storage_ref: evidence-vault/INC-DEMO-2026-011/EV-005
  format: jsonl
  byte_count: 204800
  sha256: "<64-hex-chars-of-actual-hash>"
classification: restricted_incident_evidence
purpose: investigate_possible_personal_data_export
retention:
  policy_ref: incident_evidence_policy
  review_due: "2027-01-15"
  legal_hold_ref: null
integrity_verification:
  result: pending
  verified_at_utc: null
related_artifacts: []
~~~

In real systems, hashes must be computed by tooling from actual artifacts; never paste placeholder strings and mark them verified. Manifests themselves are sensitive if identifiers link to user profiles, so protect access and audit views. When an artifact is compressed, decompressed, decrypted, or redacted, a **derived artifact with its own hash and lineage** may be required.

### 11.1. Minimum handoff slip

Each transfer or copy issuance should record:

~~~text
Incident: INC-DEMO-2026-011
Evidence: EV-005 -> EV-005-COPY1
Action: Create read-only analysis copy
From custodian: evidence_manager_demo
To recipient: analyst_demo_02
Authorized purpose: Correlate export activity with IAM audit
Transfer time (UTC): 2026-11-30T03:40:00Z
Integrity check: SHA-256 matched documented source digest
Storage location: approved_analysis_vault
Access expiry / review: 2026-12-07
Notes: No raw customer records copied into the case ticket
~~~

This represents a custody-log data model. Production systems require sender/recipient authentication, approval permissions, and tamper-evident record storage; a standalone text note does not guarantee full evidence governance.

## 12. Common evidence preservation mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Rebooting, redeploying, or deleting pods unrecorded | Volatile data lost and state unrecoverable | Maintain runbooks, containment decisions, and proper pre/post capture |
| Letting logs rotate and expire before capture | Critical access traces lost | Inventory TTLs, set alerts, and grant rapid preservation rights |
| Copying entire DBs "just in case" | Creates high-risk secondary personal data store | Scope capture to investigative questions, encrypt, and restrict access |
| Extracting logs then manually filtering over original file | No intact original remains | Keep controlled originals, work on derived copies |
| Computing hashes only after analysis | Cannot tell whether files changed during processing | Hash immediately at collection, verify upon handoff |
| Assuming a hash proves a file was never altered | False conclusions on provenance and timing | Combine source audits, timestamps, permissions, and independent sources |
| Sharing files in tickets/group chats | Spreads IDs, financial data, or children's info | Share references only; restricted vaults and redacted versions |
| Ignoring cloud/SaaS audits by focusing only on servers | Misses IAM, buckets, APIs, and third-party traces | Map evidence sources across all system boundaries |
| Using non-UTC timestamps without noting time zone | Reconstructs event ordering incorrectly | Retain raw timestamps, normalize to UTC, note uncertainty |
| Equating download link creation with confirmed download | Misjudges exposure severity | Separate REQUESTED, ISSUED, DOWNLOADED, TRANSFERRED |
| Letting every investigation member read originals | Increases secondary leak risk | Grant purpose-bound access, audit views, and use summaries |
| Retaining evidence indefinitely | Conflicts with storage limitation and subject rights | Review retention, specific legal holds, purge with proof |

## 13. Practical scenario: suspected customer data export

### 13.1. Scenario

A customer care service detects an **integration account** calling the contact-list export API at an unusual hour. The file may contain customer names, emails, and phone numbers. The gateway records multiple successful requests, object storage holds a newly created artifact, and IAM recently logged a permission change on the service account.

**Investigation goals:** determine whether unauthorized export occurred; personal data scope, timing, account/mechanism used, download/transfer evidence, partner accessibility, and remediation actions.

### 13.2. Preservation plan

**Step 1 — Immediate assessment:** the incident commander checks whether the account is still exporting data. If so, prioritize revoking access per authority while logging token revocation and policy change timestamps. Never paste live tokens into chat to "save evidence."

**Step 2 — Capture volatile sources:** identify TTLs of gateway logs, cloud audits, export queues, artifact metadata, and container states. Collect via approved methods. If memory capture is needed, let specialists execute within authorized scope.

**Step 3 — Multi-layer correlation:** pull role/service account history, export request IDs, file-generation queries, storage permission configs, URL-issuance logs, and download/transfer events. Clearly note which events may be missing due to retention or disabled logging.

**Step 4 — Minimize data:** prioritize learning dataset name, schema version, classification labels, record counts, and export timing. Inspect original contents only if metadata cannot establish scope, doing so inside a secured vault with restricted viewers.

**Step 5 — Document:** assign evidence IDs to each source, build manifests and SHA-256 hashes, and store in an audited vault. Management timelines contain only summaries and evidence references.

**Step 6 — Conclude with confidence levels:** for instance, "the service generated a file containing contact fields" can be verified via metadata and schema; "an external party downloaded and saved the file" requires download/transfer evidence and may still lack recipient confirmation. Never merge the two conclusions.

**Step 7 — Follow-up:** coordinate security, privacy, legal, and data owners to evaluate impact, applicable notification duties, partner controls, copy handling, and evidence retention on a review schedule. Upon closure, purge analysis copies no longer needed.

### 13.3. Illustrative evidence set

| Evidence ID | Source | Question supported | Personal data note |
|---|---|---|---|
| EV-101 | IAM audit and permission history | Who/what mechanism could use the integration account? | Exclude keys/tokens from reports |
| EV-102 | API gateway logs | Which requests triggered export, when, and with what scope? | Filter sensitive payloads; keep raw logs in vault |
| EV-103 | Export job metadata | Record count, fields, format, creation timestamp | No need to copy raw CSV by default |
| EV-104 | Storage access logs | Was the artifact downloaded or shared externally? | Separate "URL issued" from "downloaded" |
| EV-105 | Event queue / webhook | Was data forwarded to partners? | Limit payload copies, exclude tokens |
| EV-106 | Incident decision log | Who approved revocation and when? | Record decisions, not customer data |

### 13.4. Assessment question

Suppose gateway logs show a successful response and an issued signed URL, yet storage access logs have expired. Can we conclude the data was downloaded?

**Cannot confirm from that information alone.** There is basis to establish that an export and access capability were created; additional evidence sources are needed or the investigation limit must be documented. Reports must separate **data at risk of exposure** from **verified download/disclosure**.

## 14. Pre-incident preparation

Strong evidence preservation must be designed into product and infrastructure operations upfront.

| Preparation item | Actions required | Benefit during an incident |
|---|---|---|
| Data flow map | Inventory personal data stores, events, APIs, and partners | Quickly locate relevant sources |
| Log and TTL inventory | Document log owners, retention windows, retrieval limits, and rotation | Know which sources need urgent preservation |
| Time synchronization | Verify NTP and UTC logging, track ingestion lag | Build more reliable timelines |
| Containment runbooks | Define when to revoke, how to log changes, and approvers | Reduce accidental evidence loss |
| Evidence vault | Encryption, authorization, auditing, tamper resistance, and proper backups | Protect artifacts right after collection |
| Manifest templates | Standardize evidence IDs, SHA-256, sources, timestamps, chain of custody | Avoid missing critical metadata |
| Partner coordination templates | Contacts and procedures for requesting cloud/SaaS extracts | Reduce log loss while waiting to connect |
| Privacy policies | Plaintext limits, legal holds, retention, subject rights handling | Prevent investigations from becoming a second data breach |
| Exercises | Simulate incidents, test snapshots/exports, verify hashes, and clean up test artifacts | Uncover capability gaps before real incidents |

Do not raise system-wide log retention indefinitely by default. Retention design must balance **monitoring purpose, risk, cost, privacy, and legal requirements**; activate extended preservation only within lawful scope during an incident.

## 15. Metrics for evaluating preservation capability

| Metric | Reference measurement | Interpret carefully |
|---|---|---|
| Time to identify evidence sources | From incident opening to prioritized source/owner list | Depends on incident complexity and scope |
| Critical sources preserved before TTL | Validly collected sources / collectible and needed sources | Exclude sources without collection authority |
| Artifacts with complete manifests | Artifacts having source, timestamp, method, hash, and custodian | Complete manifest does not prove source was unaltered before collection |
| Hash verification pass rate | Copy checks matching original hash / total checks | Must log failures and causes too |
| Time to preliminary timeline | From activation to timeline with confidence levels | Do not rush at the expense of source verification |
| Unauthorized vault access attempts | Unusual access alerts or denials | Goal is not merely low count, but detection and handling |
| Artifacts reviewed for retention on time | Artifacts with timely keep/delete decisions / total due | Inspect copies and derived artifacts too |

Program quality should never be judged by **bytes of evidence collected**. Over-collection increases privacy risks and slows analysis.

## 16. Evidence preservation checklist for response teams

- [ ] Incident ID created; scope, purpose, and collection authority defined.
- [ ] Coordinator, collector, custodian, and privacy/legal contacts assigned as needed.
- [ ] Ongoing risk assessed and timely containment decided, recording rationale/impact.
- [ ] Volatile sources inventoried: RAM, containers, sessions, short-lived logs, queues, cloud/SaaS audits.
- [ ] Timeframes, time zones, log sources, and coverage limits documented for each artifact.
- [ ] Collection scope tied to investigative questions; no excessive copying of plaintext personal data.
- [ ] Every artifact tagged with evidence ID, collector, timestamp, source, tool/method, and correlation IDs.
- [ ] SHA-256 computed and recorded upon collection; hashes verified during copying, handoffs, and vault ingest.
- [ ] Evidence vault encrypted, access-restricted, access-monitored, and equipped with suitable tamper resistance.
- [ ] Analysis performed on working copies; derived artifacts link to sources with edits logged.
- [ ] Chain of custody tracks every handoff, copy issuance, format conversion, and destruction/deletion.
- [ ] Timeline separates event time, ingest time, and acquisition time; clock skew and gaps marked.
- [ ] Reports distinguish evidenced findings, inferences, and unverified information.
- [ ] Transparency duties, subject rights, sensitive data impacts, and partner sharing assessed per applicable law.
- [ ] Retention, review schedules, legal hold basis (if any), and cleanup of copies/evidence defined when eligible.

## 17. Self-check questions

**Question 1.** Should revoking an abused API key be delayed to guarantee capturing full memory and logs?

**Hint:** Not by default. Prioritize stopping ongoing harm and capturing volatile sources where feasible without delaying urgent mitigation; log the revocation decision and impact.

**Question 2.** If a log file has a SHA-256 hash, does that prove it was unaltered before the investigator downloaded it?

**Hint:** No. A hash verifies integrity **from the point of hashing**, not authenticity of content prior to capture. Combine source audits, timestamps, and multiple independent pieces of evidence.

**Question 3.** An employee downloads the entire customer database and drops it into the incident group chat "so everyone can look things up." What is wrong?

**Hint:** Fails data minimization, purpose limitation, and access control; can cause an additional data breach. Collect within authorized scope and store inside a restricted-access evidence vault.

**Question 4.** Why must both event time and ingestion time be recorded?

**Hint:** Logs can arrive late and system clocks can drift. Confusing the two timestamps makes timelines and event-ordering conclusions unreliable.

**Question 5.** Can we conclude data was downloaded simply because the API successfully issued a signed URL?

**Hint:** Not yet. Issuing a URL shows access capability; storage/network/recipient evidence is needed to evaluate whether download or transmission occurred.

**Question 6.** After closing an incident, can all evidence containing children's details and account numbers be kept indefinitely "in case it's needed again"?

**Hint:** No. There must be a purpose, basis, retention limit, access control, and periodic review; retain under specific legal hold if applicable, then delete/release once conditions expire.

## 18. Key takeaways

**Evidence preservation** means building an evidence trail with clear provenance, integrity, and custody history to accurately determine the impact of a data incident. Effective execution combines **timely containment**, volatile source preservation, hashing and chain of custody, multi-source correlation, explicit inference limits, and evidence vault protection. Within a **Privacy by Design** program, evidence is collected and retained only for necessary purposes, strictly permissioned, safeguarded, periodically reviewed, and appropriately deleted—giving organizations both a solid technical basis for response and accountability while curbing the risk of causing further harm to data subjects during the investigation itself.
