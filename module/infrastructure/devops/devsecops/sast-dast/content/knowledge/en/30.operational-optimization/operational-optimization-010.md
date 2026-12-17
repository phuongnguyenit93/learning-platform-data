# Controlling Access, Retention Periods, and Storage Locations for Evidence

## 1. Why Must Security Evidence Also Be Protected?

When running **SAST** and **DAST**, engineers produce far more than a list of vulnerabilities. A **Semgrep** run may store file paths and code snippets; **CodeQL** can generate SARIF carrying source–sink paths; **OWASP ZAP** can export test requests, responses, cookies, or tokens. CI/CD also keeps build logs, screenshots, access logs, and issue tracker links. These artifacts are **vital evidence for verifying and fixing bugs**, yet by themselves they can leak sensitive information.

For example, a DAST report only needs to prove user B could read object A1 without authorization. If the team archives the entire HTTP capture containing `Authorization` headers, session cookies, real customer emails, and response payloads in a public artifact for 180 days, testing itself has created a **new security and privacy risk**. Conversely, wiping all data the instant the pipeline ends leaves no basis to reproduce findings, verify patches, or justify risk acceptance decisions.

This lesson belongs to the **Operational Optimization** chapter of module **DEVSECOPS_SAST_DAST**. The module covers separating SAST from DAST, reading and verifying findings, and integrating **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. This lesson focuses on an often overlooked pillar: **secure evidence governance**—covering **who can read it**, **how long to keep it**, **where to store it**, **how to delete it**, and **how to preserve integrity and auditability**.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Identify evidence artifacts created by SAST/DAST, CI/CD, and manual testing.
2. Classify evidence by **sensitivity, purpose, impact, and retention obligations**.
3. Design **RBAC/ABAC, least privilege, separation of duties**, and project/tenant access boundaries.
4. Choose **appropriate storage locations** for raw captures, redacted reports, metadata, and audit records.
5. Define **class-based retention periods**, TTLs, deletion workflows, and legal hold exceptions.
6. Distinguish **redaction, masking, pseudonymization, anonymization, and encryption**.
7. Handle **tokens, cookies, secrets, personal data, and source-code snippets** safely before sharing.
8. Enforce artifact controls across **CI/CD, object storage, issue trackers, and security tools**.
9. Verify **integrity, provenance, read access, and audit trails** without carelessly copying secrets.
10. Build operational checklists, leak-response runbooks, and end-of-lifecycle verification drills.

**Scope:** This is technical and operational guidance, not legal advice. Retention durations, geographic locations, deletion requirements, and lawful data-handling bases must follow **applicable contracts, organizational policies, and laws**; numbers in this lesson are **illustrative scenarios**. All DAST requests must stay inside authorized environments and scope.

## 2. What Is "Evidence" and What Is It Not?

In DevSecOps, an **evidence artifact** is a file, record, or link supporting a verifiable claim: which tool ran, on which commit, what it observed, whether the run was valid, and whether the flaw was resolved. An evidence artifact **does not automatically turn an alert into a verified vulnerability**.

| Type | Examples | Purpose | Risk |
| --- | --- | --- | --- |
| **SAST finding** | Semgrep JSON/SARIF, CodeQL SARIF | Points to rule ID, location, path, commit | Exposes source code, filenames, endpoints, or inline secrets |
| **DAST capture** | ZAP request/response, HAR, Burp Repeater export | Verifies HTTP behavior | Exposes cookies, Bearer tokens, CSRF tokens, user data |
| **Scan diagnostics** | CLI logs, scanner status, query/rule inventory | Distinguishes valid scans from coverage gaps | Exposes env vars, internal URLs, command arguments |
| **Test fixtures** | Synthetic orders/users/tenants, test tokens | Positive/negative security controls | Confused with real data or holding live credentials |
| **Visual proof** | Screenshots, browser recordings | Clarifies UI and state | PII on screen, notifications, session identifiers |
| **Build provenance** | Commit SHA, image digest, pipeline run ID | Binds evidence to tested build | Leaks project metadata and deployment workflows |
| **Triage record** | TP/FP disposition, severity, reviewer rationale | Tracks handling verdict | Sensitive notes, unpatched flaw details |
| **Remediation evidence** | Fix commit, diff, regression test, re-scan | Proves changes were tested | Reveals patch internals and weak components |
| **Access/audit log** | Who read, downloaded, or deleted what and when | Traceability and abuse detection | Exposes identities, IPs, and operational metadata |

An **issue URL** may not look like a raw file, yet if opening it exposes a body containing tokens or PII, it falls under governance controls. A **chat message** pasting a request/response also creates a copy of evidence; chat retention rules must be assessed before sharing.

### 2.1. Separate Four Often-Conflated Objects

- **Finding:** hypothesis or issue raised by a tool or reviewer.
- **Evidence:** data proving or refuting the hypothesis.
- **Decision:** triage verdict, priority, accepted risk, or fix requirement.
- **Audit record:** who executed, approved, or altered a decision and when.

Not all four need identical retention periods or storage tiers. You can keep **triage decisions and metadata** longer than **raw authenticated HTTP captures** if policy allows; there is no reason to preserve live tokens forever just to keep ticket history.

## 3. Threats Against Evidence Stores

Evidence can suffer **unauthorized access**, **tampering**, **loss**, **over-retention**, or **unapproved cross-region/vendor transfer**. Treat security evidence repositories as systems holding **sensitive data**, not harmless download folders.

### 3.1. Risk Matrix

| Scenario | Consequence | Key Control |
| --- | --- | --- |
| CI uploads HAR with session cookie to public artifact | Session replay while token remains valid | Redact pre-upload, revoke tokens, enforce ACLs and expiry |
| Developer sends SARIF with code snippets to third party | Leaks source code and attack surface | Need-to-know, vendor review, content minimization |
| Object bucket allows anonymous-read | Leaks findings or personal data | Block public access, audit bucket policies, test anonymous access |
| Service account can read all tenants | Breaks customer data isolation | Tenant/project isolation, ABAC, and audits |
| Report edited post-review | Breaks integrity and reproducibility | Hashes, provenance, restricted write rights, immutable versioning |
| Fork PR branch controls upload destination | Sends secrets to attacker-controlled target | Trusted pipelines, fixed destinations, isolated untrusted jobs |
| TTL set on primary bucket yet missed on caches/backups | Data lingers past expiration | Data inventory, synced lifecycles, deletion verification |
| Raw evidence purged before reviewer finishes | Loses proof needed to verify | Retention aligned with review SLA and approved holds |
| Legal hold enabled without restricting access | Long-term archive becomes soft target | Scoped holds, approvers, access reviews, periodic reassessment |
| Exported to SaaS in another region | Contract / data-residency violation | Approved regions/providers, transfer assessments, policies |

### 3.2. Three Goals Always Move Together

~~~mermaid
flowchart LR
    A["Confidentiality"] --> D["Evidence governance"]
    B["Integrity"] --> D
    C["Availability within retention"] --> D
    D --> E["Right people"]
    D --> F["Right place"]
    D --> G["Right duration"]
    D --> H["Auditable deletion"]
~~~

**Confidentiality** shields content from unauthorized eyes; **integrity** proves no tampering occurred; **availability within retention** lets accountable reviewers verify issues. Deleting too fast breaks audits; keeping forever expands risk. Designs must balance all three.

## 4. Classifying Evidence Before Deciding Storage

Never apply a single policy across all artifacts. Inspect **actual content**, not just extensions like `.json`, `.sarif`, `.har`, `.txt`, or `.png`. One SARIF may hold zero secrets while another quotes a hardcoded credential from source. A screenshot can leak far more data than a filtered JSON summary.

### 4.1. Illustrative Internal Classification Model

| Tier | Characteristics | Examples | Handling Guidance |
| --- | --- | --- | --- |
| **Public-approved** | Cleared for publication; zero secrets | Anonymized aggregate stats | Shareable under publication workflow |
| **Internal** | Low-sensitivity project metadata | Job names, scan counts, tool versions | Org members / need-to-know |
| **Confidential** | Source paths, unpatched findings, internal configs | SARIF, triage tickets, service architecture | Project/team RBAC, encryption, audit |
| **Restricted** | PII, auth headers, raw HTTP captures, secrets | Authenticated HARs, DB extracts with real data | Very narrow group, quarantine/redaction, short TTL |
| **Prohibited-to-store** | Out-of-scope or unauthorized data | Production private keys, customer data outside test scope | Never collect; if captured, run incident policy |

Tier labels are **illustrative internal examples**; organizations may use Public/Internal/Confidential/Highly Confidential or other schemas. When an artifact mixes data classes, apply the **highest sensitivity tier** to the whole artifact until split and verified.

### 4.2. Mandatory Classification Questions

1. **Which security question** was this evidence collected to answer?
2. Does it contain **access tokens, cookies, API keys, passwords, private keys, or session IDs**?
3. Does it contain **personal data, customer data, financial, health, or contractually restricted data**?
4. Does it expose **non-public source code, queries, endpoints, topologies, or authorization logic**?
5. Who are the **data owner, security owner, and retention owner**?
6. Can **metadata, hashes, or redacted excerpts** suffice instead of raw captures?
7. Does the target store meet **region, tenant, encryption, ACL, and retention** requirements?
8. Are there **legal, contractual, or litigation hold** obligations requiring legal/compliance review?

**Never store data "just in case"** without a clear purpose and owner. Minimization cuts both exposure volume and governance overhead.

## 5. Access Control: Who Can View Which Evidence?

Two core principles:

- **Least privilege:** every human or workload receives only the minimum privileges needed for its task, for the required duration.
- **Need-to-know:** holding an engineering title does not grant access to all raw evidence; access binds to **project, finding, tenant, and purpose**.

Privileges typically split across **list, read metadata, read redacted report, read raw, upload, modify, delete, approve exception, manage access, and view audit logs**. Combining everything into one "security admin" role for everyone raises leak risk and destroys accountability.

### 5.1. Reference Role Matrix

| Role | Summary/Redacted | Sensitive Raw | Upload/Replace | Delete/Hold | Audit |
| --- | --- | --- | --- | --- | --- |
| **Service developer** | Yes, scoped by project | Only with specific approval | Submit findings per workflow | Cannot delete evidence for open issues | View ticket-related history |
| **Assigned AppSec analyst** | Yes, scoped by project | Yes, scoped to assigned case and duration | Add verified evidence | Request delete/hold; cannot self-approve all | Scoped log access |
| **CI scanner service account** | Write needed artifacts, read minimal policy | Only data created in run; never read global history | Write only to run prefix | No long-term store delete rights | No audit admin |
| **Application/data owner** | Yes, scoped by asset | Conditional, with justification | Verify data | Approve per policy | View asset-related actions |
| **Risk approver / compliance** | Metadata and verdicts | Only when legal/business grounds demand | Never alter raw findings | Approve risk exceptions/holds per authority | Bounded audit access |
| **Platform/storage admin** | Technical metadata | No default content-read privilege | Manage storage infra | Enforce lifecycle per approved policy | Operational logs |
| **External auditor / vendor** | Minimal contract-scoped export | No by default | No | No | Approved audit subset only |

This is a **responsibility template**, not a mandatory role list or ready-to-apply IAM policy. Where one person wears multiple hats, require **independent approval for high-risk actions**.

### 5.2. RBAC vs ABAC

**RBAC** assigns permissions by role (developer, AppSec, reviewer). **ABAC** evaluates attributes such as **project, tenant, classification, identity, purpose, case assignment, expiry, or environment**. Policy might require:

~~~text
Permit read(raw_evidence) only if:
  identity is authenticated with strong assurance
  AND role includes approved_appsec_reader
  AND project is in caller's assigned projects
  AND tenant matches the approved case scope
  AND classification permits raw access
  AND access window has not expired
  AND request is logged for audit
~~~

This is **logical policy notation**, not AWS IAM, Azure RBAC, or OPA syntax. Implement via real IAM engines, test **allow/deny cases**, and enforce default-deny when attributes are missing or invalid.

### 5.3. Separation of Operational Duties

Someone authorized to **publish a report** should not unilaterally **delete original evidence when challenged**. Someone defining **retention policies** should not auto-grant themselves read access to all sensitive data. Someone approving **risk acceptances** needs trustworthy evidence, not necessarily live access tokens inside HTTP captures.

### 5.4. Emergency Break-Glass Access

**Break-glass** access may be needed for incident response: grant strictly via approval, MFA, logging, short expiration, and post-use audit. Never leave an eternal storage-admin token sitting in CI env vars "for convenience."

## 6. Identity, Authentication, and Privilege Expiration

### 6.1. Humans and Workloads Must Have Distinct Identities

- Humans access evidence through the **organizational identity provider**, with classification-appropriate MFA and lifecycle offboarding.
- CI jobs use **workload identity / short-lived credentials** where supported, never sharing long-lived keys with developers.
- Separate service accounts for **scanner reads**, **artifact uploads**, **lifecycle enforcement**, and **audit exports**.
- Never share one token across runners, local laptops, chat bots, and personal scripts—attribution vanishes.

### 6.2. Time-Bound Access Grants

~~~text
Request:
  Project: orders-api
  Evidence: SARIF analysis run #204
  User: assigned AppSec reviewer
  Purpose: verify SQLi finding
  Requested privilege: read redacted SARIF
  Expiry: after approved review window

Approval:
  Security owner authorizes read.
  Access is scoped to one project and period.
  Every read/download is audited.
~~~

For raw authenticated HARs, tighten requirements: justify why **redacted reports do not suffice**, secure data/security owner sign-off, and keep access active only until verification closes.

### 6.3. Access Revocation Triggers

Revoke access immediately when:

- Review ticket closes or user leaves the assignment.
- Personnel transfer teams, depart, or lose project eligibility.
- Temporary access window expires.
- CI run finishes or runner terminates.
- Credential or session compromise is suspected.
- Vendor contract ends or audit scope narrows.

**Revoking access does not delete already-downloaded copies.** Restrict exports, enforce usage terms, and track copies outside primary storage.

## 7. Designing Project, Customer, and Tenant Boundaries

Multi-product repos produce evidence spanning multiple **teams, customers, tenants, and environments**. A shared "security-results" bucket readable by every developer creates cross-project exposure risks.

### 7.1. Partitioning Model

~~~text
Approved Evidence Service
|
|-- org-A / project-orders / environment-staging
|   |-- run-204 / metadata.json
|   |-- run-204 / report-redacted.sarif
|   '-- case-17 / restricted-raw-capture.enc
|
|-- org-A / project-auth / environment-staging
|   '-- run-311 / report-redacted.sarif
|
'-- tenant-partner-B / project-integration
    '-- run-078 / report-redacted.sarif
~~~

Paths illustrate **logical namespaces**, not existing buckets or directories. Path partitioning works only when **IAM policies, encryption contexts, app authorization, and storage ACLs** actively block lateral reads.

### 7.2. Cross-Tenant Confusion Risks in Automation

A report holds tenant A's data, yet an uploader reads **`tenant_id` from an untrusted fork PR branch** and writes to tenant B's prefix. Proper safeguards:

1. Resolve **project/tenant mappings** from trusted config, never PR-controlled inputs.
2. Restrict workload identities to write only within their **assigned prefix**.
3. Never let users supply arbitrary bucket names, regions, or object keys.
4. Assert **metadata tenant** matches uploader identity and project.
5. Run negative authorization tests: project A tokens **cannot** list/read/write project B.
6. Audit and alert on denied or anomalous cross-boundary requests.

### 7.3. Separating Environments

**Production findings** and **synthetic lab captures** should not share broad read access. Broader sharing for lab data never justifies dropping raw production evidence into the same folder labeled "training." If staging connects to production IdPs or third-party services, re-classify outputs based on **real data potentially captured**.

## 8. Access Control by Artifact Tier and Action

Not every project member needs to download a **verbatim raw HTTP archive** just to inspect one finding. Layer access cleanly:

~~~mermaid
flowchart TD
    A["CI/DAST collection"] --> B["Restricted ingest/quarantine"]
    B --> C["Classification + secret/PII checks"]
    C --> D["Redacted finding evidence"]
    C --> E["Encrypted raw evidence (exceptional)"]
    D --> F["Project developer + AppSec readers"]
    E --> G["Case-assigned restricted reviewers"]
    C --> H["Metadata + checksum + access audit"]
    H --> I["Auditor under approved scope"]
~~~

### 8.1. Separate Read, Write, Modify, and Delete Rights

| Privilege | Risk If Over-Granted |
| --- | --- |
| **List** | Reveals project names, vulnerabilities, customer relationships |
| **Read summary** | Exposes conclusions and aggregate attack surface |
| **Read raw** | Leaks source, secrets, PII, session tokens |
| **Create/upload** | Enables planting fake reports or malicious payloads |
| **Overwrite/edit** | Enables altering/wiping incident evidence |
| **Delete** | Breaks forensic/audit trails |
| **Change retention** | Enables holding past expiry or premature deletion |
| **Manage permissions** | Privilege escalation and unauthorized reads |
| **Export / share link** | Spawns copies outside original lifecycle controls |

Ideally, CI uploaders hold **create-only** rights to a fixed target without read/list/delete across the repository; readers of redacted reports cannot alter retention.

## 9. Where to Store Evidence: Designing Storage Locations

Storage location is more than a file path. Choose **system, geographic region, owner, access control, backup, retention, and deletion guarantees** matching the data class. A laptop folder lacking centralized IAM and lifecycle controls is **unfit** for retaining raw authenticated captures.

### 9.1. Common Storage Locations

| Location | Appropriate Use | Warnings |
| --- | --- | --- |
| **Ephemeral CI workspace** | Processing reports mid-job | Runners may be shared, cached/snapshotted, or abruptly killed |
| **CI artifact store** | Redacted reports, PR-support logs | Check default visibility, download rights, and `retention-days` |
| **Security evidence repository** | Structured findings and evidence by project | Needs ACLs, versioning, audits, encryption, deletion |
| **Restricted object storage** | Justified raw captures with explicit owners | Bucket policies, KMS, region, signed URLs, lifecycles, holds |
| **Issue tracker** | Summaries, verdicts, links to evidence | Never paste bearer tokens or full HARs |
| **SIEM / audit log store** | Access and action metadata | Never push raw sessions or full responses into logs by default |
| **Local analyst workstation** | Short-term analysis in managed sandboxes | Disk encryption, temp files, backups, downloads, cloud sync |
| **External SaaS / plugin / AI tool** | Only when provider/transfer/usage approved | Storage region, subprocessors, retention, training/usage terms, access |

An **artifact link** does not guarantee only authorized recipients can view it; a **signed URL** often grants unauthenticated access until expiry. Keep signed URL lifetimes short, bound recipients, and never paste signed URLs into public channels or logs.

### 9.2. Recommended Storage Flow

~~~mermaid
flowchart LR
    A["Scanner/Tester"] --> B["Isolated temporary workspace"]
    B --> C["Classify + validate + redact"]
    C --> D["Project-scoped redacted artifact store"]
    C --> E["Restricted encrypted raw vault if justified"]
    C --> F["Minimal metadata + checksums"]
    D --> G["Issue tracker links"]
    E --> H["Authorized case reviewers"]
    F --> I["Audit and retention controller"]
    I --> J["Expiration / hold / delete validation"]
~~~

**Prerequisite:** the quarantine/temporary workspace itself holds sensitive data. Restrict access, never echo into build logs, block other PR runners from reading it, and clean up immediately post-processing.

### 9.3. Storage Location Differs from Share Location

A report stored in an approved regional bucket can still be downloaded to a laptop, synced to personal cloud drives, pasted into tickets, or emailed. Every copy creates **a new storage location with its own controls**. Never claim "data residency compliant" based solely on primary bucket region if downloads/exports are ungoverned.

## 10. Geographic Location, Vendors, and Data-Transfer Limits

Contracts or regulations may restrict **where data is stored or processed**, including support access, logs, backups, and third-party vendors. One geographic rule never fits all projects or jurisdictions; base decisions on **data classification, contracts, and authorized legal/compliance guidance**.

### 10.1. Questions Before Moving Evidence

1. Who are the **data owner** and **data controller/processor roles** in your organization?
2. Is the payload **internal source code, personal data, or secrets**?
3. Where do primary storage, backups, disaster recovery, and telemetry reside?
4. Do vendors involve **subprocessors** or support staff in other regions?
5. Do contract terms allow vendors to use data for **analytics, model training, or service improvement**?
6. Can export channels let recipients **download and redistribute** files?
7. Do retention/deletion commands apply across **primary stores and replicas/backups**?
8. Are **cross-border transfer** approvals/assessments complete when required?

### 10.2. Two Illustrative Options

~~~text
Option A:
  Scanner runs in approved project CI.
  Redacted SARIF stored in region assigned to project.
  Raw HAR, if needed, stored separately under restricted access.
  Issue tracker contains finding summary and protected link.

Option B:
  Scanner uploads full authenticated HAR to unapproved public paste service.
  Full cookie and customer response body are retained without expiry.

Decision:
  A may be acceptable if all relevant controls pass.
  B is not an acceptable evidence workflow.
~~~

The goal is **shrinking data paths and controlling destinations**, not simply naming a folder "secure."

### 10.3. Verify Storage Regions from Actual Infrastructure

Never guess regions from marketing URLs or bucket names. Check **cloud resource configs, backup policies, KMS key regions, replica settings, logging pipelines, and vendor commitments** under authorized access. When unverifiable, record **LOCATION_UNVERIFIED** and hold evidence in already-approved systems until cleared.

## 11. Encrypting Data in Transit and at Rest

Encryption is necessary yet **never substitutes for access controls and minimization**. An encrypted raw HAR in a bucket still leaks if every developer can decrypt it or KMS credentials sit in plain CI logs.

### 11.1. Two Encryption Layers

- **In transit:** enforce appropriate TLS for scanner → evidence API/object store, reader → artifact store, and service-to-service hops. Validate endpoints; never transmit tokens over cleartext HTTP.
- **At rest:** apply platform-managed or application-level encryption per classification. Verify **key management, rotation, separation of duties, and restore behavior**.

### 11.2. Key Management

| Risk | Mitigation |
| --- | --- |
| Keys hardcoded in repos | Secret managers/KMS and workload identity |
| CI jobs allowed to decrypt all data | Scope keys by project, purpose, and prefix |
| Keys and encrypted data shared broadly | Separate IAM/key policies and network controls |
| No visibility into decryptions | Audit cryptographic operations and data access |
| Key rotation breaks reading unexpired evidence | Test rotation and recovery per policy |
| Deleting keys before legal hold ends | Owner, scope, and approval workflow |

**Cryptographic erasure** via key destruction works only if every copy depends on that key and zero plaintext sits in caches, snapshots, or downloads. Never equate "key deleted" with "all copies gone" once files were downloaded.

### 11.3. Encryption Does Not Guarantee Integrity Against Tampering

Proving integrity requires **provenance-backed hashes**, versioning / write-once storage where appropriate, restricted write privileges, and audit trails. File hashes detect bit changes, yet **do not prove original collection trustworthiness** if the generator or manifest lacked trust.

## 12. Data Minimization and Secret Redaction

**Redaction** removes unneeded fields prior to sharing. **Masking** partially obscures values, **pseudonymization** swaps identifiers with a reversible mapping, **anonymization** eliminates reasonable re-identification within context, and **encryption** protects decryptable content. These terms **are not interchangeable**.

### 12.1. Request Example Containing Secrets

~~~http
GET /lab/orders/A1 HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer REAL_TEST_TOKEN_DO_NOT_STORE
Cookie: lab_session=REAL_TEST_SESSION_DO_NOT_STORE
X-Trace-ID: LAB-EVIDENCE-013

~~~

These are **illustrative placeholders**, not valid tokens. The shareable report should look like:

~~~http
GET /lab/orders/A1 HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED]
Cookie: [REDACTED]
X-Trace-ID: LAB-EVIDENCE-013

~~~

To prove the actor, record **`user-a-lab/tenant-a` and identity verification method** instead of storing raw tokens. Temporary raw captures may live in a restricted vault for an approved case, yet never copy them into tickets.

### 12.2. Fields to Inspect Before Exporting

| Source | Examples to Remove / Minimize |
| --- | --- |
| HTTP requests | `Authorization`, `Cookie`, CSRF tokens, API keys, IdP codes/assertions |
| HTTP responses | `Set-Cookie`, refresh tokens, PII, unneeded accounts and internal IDs |
| URLs | Query tokens, signed URLs, password-reset tokens |
| Headers | `Proxy-Authorization`, `X-API-Key`, custom credential headers |
| JSON/XML bodies | Secrets, emails, names, phone numbers, account numbers, personal identifiers |
| SAST reports | Literal secrets in code snippets, private repo paths when unneeded |
| CI logs | Shell variables, debug headers, credential-bearing CLI flags |
| Screenshots | Logged-in browsers, corner account menus, open tabs, notifications |
| Metadata | Tester/customer identifiers when unneeded for the case |

### 12.3. Schema-Aware Redaction Beats Naive Find-and-Replace

Simply searching for `token=` misses secrets in cookies, custom headers, nested JSON, multipart bodies, or URL-encoded query strings. Conversely, broad regexes can **over-redact** and destroy vital diagnostic context. Build redaction to:

1. Parse payloads using **actual format parsers** (HTTP parsers, JSON schemas, SARIF schemas).
2. Prefer **allowlisted exportable fields** wherever possible.
3. Explicitly classify forbidden fields and **drop/redact** verifiably.
4. Inspect **decoded and encoded variants**, nested structures, and attachments.
5. Run automated secret scanners followed by **manual sample reviews**.
6. Keep raw originals strictly by case/TTL/access limits, linked to the redacted copy.
7. If redaction fails, **fail closed**—never upload raw files automatically.

Redaction does not replace **source data hygiene**: best practice runs DAST against **synthetic users/objects** so real PII never enters captures in the first place.

## 13. Evidence Lifecycle and Retention Milestones

An artifact typically moves through these stages:

~~~mermaid
flowchart LR
    A["Collected"] --> B["Quarantined"]
    B --> C["Classified"]
    C --> D["Redacted / approved"]
    D --> E["Active investigation"]
    E --> F["Resolved / archived"]
    F --> G{"Hold or retention expired?"}
    G -->|Hold active| H["Restricted hold review"]
    H --> G
    G -->|Expired without hold| I["Delete primary, copies and verify"]
~~~

### 13.1. Milestones to Record

| Milestone | Meaning | Why It Matters |
| --- | --- | --- |
| **Collected at** | Initial capture timestamp | Policy start clock for retention |
| **Classified at** | Data class and sensitivity confirmed | Selects storage, ACLs, lifecycle |
| **Ingested at** | Artifact landed in primary store | Tracks pipeline lag |
| **Review due at** | Assigned reviewer deadline | Prevents raw evidence sitting unreviewed |
| **Retention expires at** | Policy retention end date | Triggers deletion or hold review |
| **Hold starts/ends** | Approved retention exception | Prevents deletion before obligations close |
| **Deleted at** | Deletion command executed | Distinct from verifying all copies deleted |
| **Deletion verified at** | Deletion scope confirmed per platform | Audit proof |

**Expiration dates** must anchor to a policy-defined trigger: collection, incident closure, issue resolution, or report sign-off. Letting each team pick its own anchor leaves identical reports retained indefinitely even when everyone thinks "90 days" is configured.

### 13.2. Keeping Metadata Longer Than Raw Data

Example minimal record after raw captures expire:

~~~yaml
evidence_record:
  evidence_id: EVID-ORDERS-204
  project: orders-api
  source_commit: synthetic-commit-abc
  scanner: zap
  finding_id: SEC-ORDERS-017
  evidence_class: authenticated_http_capture
  decision: confirmed_with_review
  raw_capture_status: deleted_after_retention
  raw_capture_hash: recorded_before_deletion
  reviewer: assigned-owner
  deletion_verification: linked_audit_event
~~~

This is an **internal record template**, not an official ZAP schema. Even **metadata** (project, path, hash, reviewer) can be sensitive, requiring its own classification and retention—never assume metadata is public.

## 14. Designing Retention Periods by Evidence Type

No single TTL fits every organization. Raw HTTP responses holding session tokens demand tiny lifetimes, whereas **vulnerability triage decisions, patch records, and audit trails** may need longer retention per approved obligations.

### 14.1. Illustrative Retention Table (Not Mandatory Regulations)

| Type | Example Duration | Mandatory Conditions |
| --- | --- | --- |
| Raw authenticated DAST captures potentially holding tokens | Don't store unless needed; if needed, e.g. max **24 hours** in quarantine | Restricted access, immediate redaction, revoke test sessions |
| Ephemeral CI workspaces/caches with raw data | Purge at job end; ensure prompt cleanup on job failure | Never share across jobs/branches |
| Redacted SARIF / ZAP finding reports | E.g. **30–90 days** for PR/triage | Project-scoped access, audits, automatic TTL |
| Minimized remediation/verification evidence | E.g. **90–180 days** per release policy | Linked to commits/issues with explicit owner |
| Incident / legal / compliance records | Per verified real obligations | Holds, restricted access, periodic review |
| Access audit metadata | E.g. **180–365 days** if policy allows | Sensitive logs with tamper protection |
| Test fixtures/secrets | Delete/revoke post-test when no longer needed | Never retain production-like credentials past window |

**24 hours, 30, 90, 180, and 365 days are learning examples**, not legal mandates or "defaults" of GitHub, GitLab, ZAP, or cloud vendors. Production requires an official **retention schedule** approved by data owners, security, and legal/compliance.

### 14.2. Justifying TTLs Properly

Ask:

1. How long is evidence needed to **triage/verify** within SLA?
2. After patching, what must remain to **compare regressions across releases**?
3. Does the artifact contain **usable secrets** or **real PII**?
4. Do contracts, laws, investigations, or disputes require longer retention?
5. Once raw captures delete, do **redacted copies/metadata** satisfy remaining needs?
6. Does the storage provider support **deletion, retention locks, backup expiry, and restore controls** accurately?

Never use "maybe someday we'll need it" to store data forever. Conversely, never set TTLs so short that confirmed findings lose proof before acceptance sign-off.

### 14.3. Never Extend TTLs Infinitely on Every Read

If accessing a file resets its TTL, an artifact downloaded weekly **never expires**. Permit **retention extensions** only with documented justification, owner/approver sign-off, explicit new expiry, and audit logs. Read rights must never grant expiry modification.

## 15. Legal Holds, Incident Holds, and Retention Exceptions

Sometimes evidence must outlive normal TTLs for **disputes, regulatory requests, incident investigations, or contractual duties**. Treat this as a **governed exception** with explicit bounds—not a "keep forever" checkbox open to any developer.

### 15.1. Hold Record Template

~~~yaml
# Process pseudocode, not an object-storage API.
hold:
  id: HOLD-LAB-015
  reason: approved_incident_investigation
  referenced_case: SEC-ORDERS-017
  scope:
    evidence_ids: [EVID-ORDERS-204]
    excludes_unrelated_projects: true
  requester: incident-owner
  approver: designated-legal-or-security-authority
  start: recorded
  next_review_due: approved-review-date
  release_criteria: documented
  permissions: restricted_case_reviewers
  audit_logging: enabled
~~~

A hold does not automatically require retaining **every raw token**. Where authorized by the approving body, you may **minimize data** to what proves the case—preserving checksums/provenance while stripping unrelated secrets—strictly matching hold requirements.

### 15.2. Enabling and Releasing Holds

- Verify **basis, scope, and authorized approver**.
- Signal lifecycle controllers so held evidence is **never deleted prematurely**.
- Keep **strict ACLs**; never turn holds into broadly shared folders.
- Track **next review dates** so holds stay owned.
- When a hold lifts, recompute **retention expiries** per policy and purge expired artifacts.
- Record hold release and deletion outcomes in audit logs.

If retention obligations conflict with deletion requests, **never guess legal conclusions**—escalate to the responsible authority.

## 16. Deleting Evidence Means More Than Deleting One Object

One artifact spawns copies across systems:

~~~text
Raw HTTP request created by DAST
  |-- CI workspace tmp file
  |-- Scanner project/session file
  |-- Artifact upload object + old versions
  |-- Cache or runner snapshot
  |-- Issue tracker attachment
  |-- Chat/email export
  |-- Backup / replica / disaster recovery
  '-- Analyst local download
~~~

Deleting the primary object **does not automatically delete** downstream copies. Maintain a **data flow inventory** with lifecycle owners per copy. Some backups cannot purge individual files immediately; document **backup expiry, restore controls, re-deletion after restore, and practical limits**.

### 16.1. Verifiable Deletion Process

1. Confirm evidence ID has **passed retention** with zero active holds.
2. Enumerate known **primaries, versions, replicas, caches, attachments, and exports**.
3. Execute deletion via **authorized APIs/procedures**; never delete outside scope.
4. Check for platform **soft deletes, object versioning, or retention locks**.
5. Confirm **inaccessibility** via authorized test checks and previously issued links where privileges permit.
6. Account for **backups/replicas**, noting unpurgeable windows and scheduled expiry per policy.
7. Emit a minimal **deletion receipt** containing zero raw evidence.
8. If a backup is restored, trigger **re-deletion** workflows automatically.

### 16.2. Deletion Receipt

~~~yaml
deletion_receipt:
  evidence_id: EVID-ORDERS-204
  policy_revision: RETENTION-V3
  approved_by: retention-controller
  hold_active: false
  primary_deleted: true
  versioned_copies_checked: true
  linked_artifact_references_checked: true
  backup_handling: follows_approved_expiry
  verification_result: documented
  audit_event_id: DELETE-LAB-204
~~~

Never stamp "securely erased everywhere" without checking backups, local exports, and external systems. Document **actual deletion capability** and controlled residual copies.

## 17. Evidence Integrity and Provenance

Trustworthy reports prove **who generated them, when, with which tool, on which commit or image**, who edited them, and which version reviewers inspected. **SHA-256 hashes** detect byte tampering, yet cannot prove initial collection was honest if the generator or pipeline wasn't trusted.

### 17.1. Minimal Manifest

~~~yaml
evidence_manifest:
  evidence_id: EVID-ORDERS-204
  source_commit: abc123-lab
  deployed_image_digest: recorded-if-dast
  scanner: codeql
  tool_version: recorded
  ruleset_version: recorded
  classification: confidential
  raw_sha256: recorded-in-protected-system
  redacted_sha256: recorded-in-protected-system
  created_at: recorded-with-timezone
  uploader: trusted-ci-workload
  retention_policy: APPROVED-V3
~~~

This is a **metadata template**, not a SARIF standard or official file. Separate raw and redacted hashes; protect the manifest proportionally without embedding tokens or full HTTP bodies.

### 17.2. Chain of Custody

~~~text
14:01 UTC  trusted CI run #204 creates redacted SARIF
14:02 UTC  manifest records checksum and commit
14:03 UTC  approved uploader stores the artifact
14:04 UTC  reviewer receives time-bound read permission
15:10 UTC  read event and reviewer decision are audited
Expiry    retention controller checks hold and deletes
~~~

If a report is downloaded and altered, the original object's checksum does not validate the edited copy. Verify hashes or signatures on consumption alongside trusted provenance and tight write permissions.

### 17.3. Integrity Does Not Replace Security

Even a manifest reveals **project names, file paths, identities, and hashes**, needing classification, ACLs, and retention limits. Signed manifests confirm **origin authenticity** when signing keys are protected; they never guarantee the scanner covered every module or that findings are true positives.

## 18. Audit Logs: Who Accessed Evidence and What Did They Do?

Audit logs serve as evidence of **actions taken against the evidence store**. They must support abuse investigations **without becoming a second copy of raw findings**.

### 18.1. Events to Track

- **Create/upload:** uploader identity, evidence ID, project, classification, timestamp, outcome.
- **Read/download:** identity, scope, rationale or case ID, policy engine decision.
- **Share/export:** artifact, recipient, signed link ID and expiry (never log the signed token itself).
- **Grant/revoke:** grantor/revoker, role, duration, approval.
- **Retention change:** old/new policy, requester, approver.
- **Legal hold:** enabled, extended, reviewed, released, evidence scope.
- **Delete/restore:** target, outcome, receipt.
- **Denied access:** wrong tenant, expired grant, exceeded classification.

### 18.2. Audit Event Example

~~~json
{
  "eventId": "AUDIT-LAB-308",
  "time": "2026-10-01T14:10:00Z",
  "actor": "reviewer-appsec-lab",
  "action": "read_redacted_evidence",
  "evidenceId": "EVID-ORDERS-204",
  "project": "orders-api",
  "decision": "allow",
  "policyVersion": "ACCESS-V2",
  "caseId": "SEC-ORDERS-017"
}
~~~

Never log **Bearer tokens, signed download URLs, Cookies, request bodies, or full responses** just to prove someone downloaded a file. The audit store itself needs encryption, integrity protection, RBAC, retention, and export controls.

### 18.3. Anomaly Monitoring

Routine reviewers must not be able to delete their own audit history. Alert on bulk raw-capture downloads outside assigned cases, **anonymous sharing** actions, mass ACL/retention edits, repeated cross-project denials, or CI service accounts reading across all tenants. Treat alerts as triage signals requiring context, not automatic guilt.

## 19. Tool-Specific Evidence Governance for Semgrep, CodeQL, ZAP, and Burp

Each tool produces distinct artifacts. **Select retention and redaction based on actual payloads**, never treating all scanner outputs as harmless text.

### 19.1. Semgrep

- JSON/SARIF carries **rule IDs, locations, code snippets**, and sometimes dataflow context.
- Record **source commit, ruleset version, scanner status, and timestamps**.
- For private repos, paths and snippets can expose sensitive business logic.
- Never print scanner API tokens, integration auth headers, or debug env vars into job logs.
- When using hosted scanning, audit **vendor, storage/processing regions, retention, and access rights**.

### 19.2. CodeQL

- SARIF carries **query IDs, dataflow paths, files/lines, and query metadata**.
- CodeQL databases encode source/metadata; never share full databases when reviewers need only **one redacted path**.
- Store **CLI/query pack versions, extraction status, required modules, and resolved queries**, avoiding treating 0 findings as safe when queries didn't run.
- When deleting databases post-run, keep enough metadata/provenance to rebuild from trusted builds within retention.

### 19.3. OWASP ZAP

- Authenticated HARs, session files, or raw HTTP captures can hold **Authorization, Cookie, Set-Cookie, CSRF, IdP tokens, and request/response bodies**.
- Scan only **approved staging/labs** with synthetic identities; never store live session tokens in CI artifacts.
- Share **redacted request/response excerpts** and auth/business control evidence rather than attaching full HARs to PRs.
- Where raw captures are justified for debugging, hold in a restricted vault with tight TTLs and **revoked test tokens**.

### 19.4. Burp Suite Repeater

Repeater aids manual verification, yet **Burp projects, HTTP history, screenshots, and exports** are sensitive evidence too. When ending a session, clear local session data per policy, check disk/cloud sync, revoke test sessions, and never leave raw requests sitting in chats or screenshots.

### 19.5. Per-Tool Evidence Allocation

| Source | What to Keep for Reviewers | Sensitive Raw Data |
| --- | --- | --- |
| Semgrep | Rule ID, source location, commit, vetted snippet | Usually full source isn't needed |
| CodeQL | Query ID, redacted path, scan/query manifest | Full DB and raw SARIF only when strictly justified |
| ZAP passive | Alerts and credential-free HTTP excerpts | Review if response bodies appear |
| ZAP authenticated | Actor proof, operation coverage, redacted diffs | Very sensitive; short retention |
| Burp Repeater | Baseline, variant, business fields, verification status | Never paste raw tokens into tickets |
| CI | Source revision, tool version, exit/coverage, checksums | Never print env secrets |

## 20. CI/CD: Runners Are Not Long-Term Evidence Repositories

A pipeline spawns copies across **workspaces, caches, build artifacts, job logs, debug bundles, container layers, test reports, and temp files**. Every surface needs an owner, ACL, retention, and cleanup plan.

### 20.1. Safe Upload Flow

~~~mermaid
flowchart TD
    A["Trusted scan job"] --> B["Isolated temporary workspace"]
    B --> C["Validate schema, classification and scan health"]
    C --> D{"Secret/PII detected?"}
    D -->|Yes| E["Redact or quarantine"]
    D -->|No| F["Minimal report"]
    E --> F
    F --> G["Approved destination + scoped uploader"]
    G --> H["Hash, retention, audit metadata"]
    H --> I["Cleanup temp files and test identities"]
~~~

If redaction fails, **never upload raw files automatically** while marking the job green. Route to restricted quarantine with an owner or block publishing per policy.

### 20.2. Pipeline Checklist

1. Runners are truly isolated, never sharing temp workspaces across PRs.
2. Secret managers / workload identities mint **short-lived** credentials.
3. Never print headers, DB connection strings, or IdP tokens in debug logs.
4. Resolve project/tenant/region from **trusted policy**, never untrusted PR branches.
5. Verify **scan completion, exact commit, and expected modules** before attaching results.
6. Redact and run schema/secret checks before uploading exports.
7. Uploaders hold create/write only on approved prefixes, never store-wide read/delete.
8. Artifact stores enforce ACLs, encryption, expiries, and audit logs.
9. Cleanup runs on failure/cancellation per platform capability; monitor incomplete cleanups.
10. Never expose raw-evidence read tokens to fork PRs or PR-author scripts.

### 20.3. CI Policy Pseudocode

~~~yaml
# Business policy description, NOT executable GitHub/GitLab CI YAML.
evidence_pipeline:
  scan:
    revision: exact_ci_commit
    tools: [semgrep, codeql, zap_when_authorized]
    raw_output: isolated_ephemeral_workspace
  validation:
    require_scope: true
    require_scan_health: true
    require_classification: true
    redact_before_publication: true
    fail_on_unredactable_secrets: true
  publish:
    destination: fixed_approved_project_store
    uploader: scoped_short_lived_workload_identity
    artifact: minimal_redacted_report
    retention: approved_policy
    anonymous_read: false
    audit_downloads: true
  cleanup:
    temporary_files: remove_after_run
    test_sessions: revoke
    logs: approved_retention
~~~

Translate this model into **real configs** for your CI, storage, IAM, and scanners. Never cite illustrative snippets as proof a live pipeline meets security policy.

## 21. Sharing Evidence via Tickets, Chat, and Vendors

Once uploaded, artifacts can still leak when copied into **PR comments, issue trackers, emails, chat apps, AI assistants, or vendor support portals**. Those channels keep independent **syncs, search indexes, version histories, and backups**.

### 21.1. Sharing Tiers

| Purpose | Safe to Share | Do Not Share |
| --- | --- | --- |
| PR feedback | Rule ID, file path, severity, fix guidance | Full raw HARs, cookies, or private keys |
| Triage issues | Security property description, redacted snippet/response, case ID | Unrelated real customer data |
| Audit/compliance | Provenance, policy version, reviewer verdict, hashes, receipts | Unnecessary raw access |
| Vendor support | Approved minimized dataset | Full secret-bearing repos/traces by default |
| Incident response | Needed evidence inside restricted case workspace | Public share links or broad chat rooms |

A **ticket linking to raw captures** still needs guarding: ticket viewers see the link, and long-lived signed URLs can bypass auth entirely. Avoid public links or long-lived signed URLs.

### 21.2. Temporary Sharing Workflow

1. Verify the **recipient** and justification.
2. Share **redacted summaries**; escalate raw access only with justification and approval.
3. Verify **provider/location/data-transfer** rules when crossing platforms.
4. Grant read rights **per project/case for a short duration**, never store-wide.
5. Deliver links or IDs via authorized channels without bundling credentials.
6. Log **who received access, expiry, artifact version, and approver**.
7. Revoke access and clean up copies once the task finishes.

### 21.3. Caution with AI and Automation Tools

When using AI tools to assist triage, never assume every service shares **identical storage, access, and retention policies**. Feed only **redacted excerpts** or approved data; check organizational policies and vendor contracts first. Never paste raw session-bearing HARs into prompts just for summarization.

## 22. Incidents: When Evidence Leaks or Permissions Are Misconfigured

If a raw capture carrying a Bearer token lands in an unrestricted artifact, deleting a comment **is never enough**. Assess whether the token remains live, where copies spread, and who accessed them.

### 22.1. Response Runbook

~~~mermaid
flowchart TD
    A["Evidence leak detected"] --> B["Stop further sharing/uploads"]
    B --> C["Notify incident + data owner"]
    C --> D["Contain links, ACLs and compromised credentials"]
    D --> E["Assess copies, scope, sensitivity and access logs"]
    E --> F["Preserve minimal incident evidence under authorization"]
    F --> G["Remediate pipeline, rotate/revoke, verify fixes"]
    G --> H["Delete expired copies and document residual backup limits"]
    H --> I["Post-incident review and regression checks"]
~~~

### 22.2. Actions by Incident Cause

| Incident Type | Priority Action |
| --- | --- |
| Live token/cookie exposed | Revoke/invalidate and assess session scope |
| Public-read object store | Close public access, inspect logs/links, audit all prefixes |
| PR comment holds raw request | Restrict/delete public copy per process, check email/webhook mirrors |
| Logs contain passwords | Stop new log leaks, rotate credentials, audit stored log copies/retention |
| Artifact sent to wrong region/provider | Halt exports, assess data transfer and legal/compliance obligations |
| Shared CI runner across tenants | Isolate jobs, inspect caches/workspaces, reissue workload credentials |
| Evidence tampered or lost | Preserve audit logs, verify checksums and authorized backups |

### 22.3. Preserve Investigative Trails

For incidents subject to retention mandates, coordinate with incident/legal owners before wiping logs. Keep a **minimal, redacted, protected record**, ensuring forensics doesn't leak even more data. **Credential exposure incidents** differ from **app vulnerability findings**; track both with separate tickets and owners.

### 22.4. Recovery Verification

- Exposed tokens revoked and test identities working post-reset?
- Buckets/prefixes locked down from public reads?
- Old signed links expired or invalidated per platform capability?
- Docs/PRs/tickets scrubbed of raw secrets?
- Caches/backups covered by handling, retention, or hold plans?
- Pipeline equipped with **regression tests** guarding the leak path?
- Incident report explicitly states **scope, accessors, and confidence bounds**?

Never promise "nobody downloaded it" if audit logs or provider telemetry cannot prove it.

## 23. Evidence Policies as Auditable Configuration

An actionable policy defines **classification, storage locations, access, retention, exceptions, and verification rules**. Store policies under version control and enforce automated subsets via trusted CI evaluators.

### 23.1. Illustrative Policy YAML

~~~yaml
# GOVERNANCE TEMPLATE, not a cloud provider config file.
evidence_policy:
  id: DEVSECOPS-EVIDENCE-V3
  owner: security-data-governance
  scope: authorized-sast-and-dast
  classification:
    default_if_unknown: restricted
    raw_authenticated_http: restricted
    redacted_sarif: confidential
    inventory_metadata: internal_or_confidential
  storage:
    approved_regions: assigned_by_project_owner
    approved_raw_store: restricted-case-vault
    approved_redacted_store: scoped-artifact-repository
    forbid_anonymous_read: true
    require_encryption_in_transit: true
    require_encryption_at_rest: true
  access:
    deny_by_default: true
    human_sso_mfa: as_required_by_classification
    workload_credential: short_lived
    tenant_project_isolation: true
    raw_access_requires_case_approval: true
    audit_read_and_export: true
  retention:
    rules: referenced_from_approved_schedule
    no_unreviewed_extensions: true
    legal_hold_requires_approver: true
    verify_delete_and_backup_handling: true
  publication:
    require_sanitization: true
    block_on_redaction_failure: true
    fixed_trusted_destination: true
  testing:
    verify_cross_project_deny: true
    verify_expiry: true
    verify_cleanup_after_failed_job: true
~~~

Names like `restricted-case-vault` and `scoped-artifact-repository` are suggested placeholders, not real existing stores. Set regions and retention per project, contract, and applicable law—never hardcode one region globally.

### 23.2. Treat Policy Edits Like Security Control Changes

- Tightening/loosening IAM/ACLs or expanding reader groups requires **pre-merge review**.
- Changing retention risks premature deletion or over-retention.
- Changing storage regions or vendors requires **data residency/transfer** checks.
- Editing redaction logic requires **positive and negative fixtures**.
- Editing upload pipelines requires **cross-tenant authorization tests**.
- Every edit tracks **before/after diff, owner, approver, effective date, and rollback**.

If PR code can edit the policy and run under the new privileges immediately, policy-as-code lacks a real trust boundary.

## 24. Case Study: Authenticated HAR Stored in a Shared Artifact

### 24.1. Context

A Java Spring project runs authenticated ZAP scans on **isolated staging**. A CI job exports a HAR capturing `GET /lab/orders/A1` with synthetic user A's token. The pipeline then uploads the **full HAR** to an org-readable artifact store with a default retention far exceeding triage needs.

This scenario is **hypothetical**, not a real incident.

### 24.2. What Happened

~~~text
13:00  ZAP runs with approved lab account A.
13:05  HAR is exported with Authorization and Cookie headers.
13:06  Artifact upload job does not redact.
13:07  Artifact becomes accessible to all repository readers.
13:20  AppSec notices raw tokens in download.
~~~

The flaw wasn't ZAP misbehaving—it was **evidence handling**: unclassified raw auth context, overly broad read ACLs, and missing pre-export checks.

### 24.3. Response

1. Halt publishing on affected jobs.
2. Restrict ACLs and invalidate shared links per incident process.
3. Revoke test account sessions/tokens if still potentially live.
4. Inspect audit logs and copy spread within authorized visibility.
5. Inside a restricted workspace, produce a **redacted request/response** proving the finding.
6. Record checksums/provenance and publish only the vetted copy.
7. Apply proper retention to quarantined raw files and redacted summaries, plus holds if needed.
8. Add automated checks covering `Authorization`/`Cookie`, nested JSON, and query secrets.
9. Test negative cases: PR uploaders cannot push raw files or change buckets.
10. Verify deletion/backup handling and record post-incident lessons.

### 24.4. Evidence to Retain Post-Remediation

| Component | How to Retain |
| --- | --- |
| Security finding | ID, route, hypothesis, status, remediation |
| Reference request | Method/path, actor role, redacted fields |
| Scan provenance | ZAP version, build, scope, timestamp |
| Upload failure root cause | Missing redaction/ACL step, assigned owner |
| Raw HAR | Handled under incident/hold and approved TTL |
| Audit trail | Minimal access/export events |
| Regression control | Test blocking future raw-token exports |

Closing the ticket solely by deleting the exposed file is insufficient: confirm **pipelines block future raw exports** and stale copies are handled.

## 25. Assigning Responsibility and Routine Operations Runbooks

Evidence policies work only when **every step has an owner**: who classifies, who manages storage, who approves raw access, who executes deletion, and who audits.

### 25.1. Reference RACI

R = Responsible, A = Accountable, C = Consulted, I = Informed.

| Activity | AppSec | App/Data Owner | Platform/CI | Compliance/Legal |
| --- | --- | --- | --- | --- |
| Classify findings/evidence | R | A | C | C for sensitive data |
| Select storage and region | C | A | R | C |
| Configure buckets/IAM/KMS | C | C | R/A per org controls | I |
| Redact and publish reports | R | A | R for automation | C when needed |
| Case-based raw access | R proposes | A approves | R enforces ACLs | C if obligations apply |
| Set retention schedules | C | A | R implements | C/A per org mandates |
| Apply/release legal holds | I/C | C | R enforces | A per authority |
| Deletion/verification | C | A | R | C when needed |
| Audits and incidents | R/C | A/C | R/C | C |
| Risk exception decisions | C | A or risk approver | I | C per policy |

This is an illustrative RACI; organizations may assign **A** differently. Formal governance docs must resolve conflicts between storage admins and retention mandates.

### 25.2. Daily or Post-Run Checks

1. Check counts of **generated, classified, published**, and quarantined reports.
2. Confirm zero **failed scanner jobs uploading fake "clean" reports**.
3. Confirm no **raw authenticated captures** lingered in workspaces.
4. Spot-check download permissions match projects/tenants.
5. Monitor **pending redactions, expiring signed links, and sessions awaiting revocation**.

### 25.3. Periodic Tasks

- Reconcile active access grants against **current assignments and staff**.
- Verify retention expiries, legal holds, and deletion receipts.
- Run controlled restore drills to test **backup lifecycles and re-deletion**.
- Audit for uninventoried snapshots, caches, or new buckets.
- Review data-residency/vendor changes and exceptional exports.
- Check for raw artifacts outliving TTLs due to broken jobs, departed owners, or policy drift.
- Evaluate **secret-detection false positives** and false negatives via vetted test suites.

### 25.4. Reporting a Policy Violation

Operational violation reports should include **evidence ID, project, classification, policy revision, violation event, impact, timestamp, owner, and containment action**. Never paste a raw secret into a new ticket just to prove an old ticket leaked it.

## 26. Measuring Evidence Governance Without Distorting KPIs

The goal isn't "hoard the most data"—it is **keeping the right evidence for the right people for the right duration**, with low risk and strong auditability.

### 26.1. Tracking Metrics

| Metric | Sound Interpretation |
| --- | --- |
| **Classification coverage** | Share of artifacts validly classified; never count UNKNOWN as safe |
| **Redaction pass rate** | Share of reports vetted pre-publication; explicit denominator |
| **Unapproved raw exports** | Instances of raw evidence crossing trust boundaries; drive down and investigate |
| **Expired evidence backlog** | Past-TTL artifacts lacking valid deletion receipts |
| **Hold review overdue** | Legal/incident holds missing timely reviews |
| **Access review completion** | Access grants audited and revoked when tasks end |
| **Cross-project denial tests** | Negative tests proving tenant/project isolation |
| **Storage location compliance** | Artifacts with verified provider/region/backup paths |
| **Audit completeness** | Required create/read/export/delete events captured |
| **Restore/deletion consistency** | Restores do not resurrect deleted evidence |
| **Average bytes per finding** | Tracks trimming unnecessary raw bulk without gutting proof |
| **Triage reproducibility** | Findings re-verifiable by reviewers via redacted proof / test fixtures |
| **Scan health completeness** | Valid reports paired with commit/ruleset/extraction status |

### 26.2. Denominated Monthly Snapshot

~~~text
Illustrative monthly snapshot:
  Artifacts produced:                 120
  Classified before publication:      116
  Valid redacted publications:        104
  Quarantined for review:              12
  Unapproved raw exports detected:      1
  Expired artifacts awaiting deletion:  3
  Hold reviews overdue:                 2

Interpretation:
  Publication quality is incomplete.
  Raw export and expired backlog need owners.
  Do not report all 120 as compliant.
~~~

Even synthetic metrics cannot prove compliance alone: 104 redacted publications might still sit in the wrong region. Evaluate **classification, access, location, and retention simultaneously**.

### 26.3. KPI Anti-Patterns

- "0 raw evidence" can blind reviewers if **adequate redacted proof** isn't preserved.
- "100% reports kept 365 days" measures over-retention, not safety.
- "Zero denied downloads" may mean overly loose ACLs rather than compliant users.
- "100% deletion success" checking only primary buckets misses backups and exported copies.
- "0 reported incidents" proves nothing when monitoring and reporting channels are absent.
- "Artifact size cut 90%" fails if reports lose file paths/locations needed to patch bugs.

Storage cost savings must protect **reproducibility, integrity, and policy compliance**, not simply delete indiscriminately.

## 27. Practice Lab: Designing an Evidence Store for a DevSecOps Lab

### 27.1. Context

A team maintains a Java Spring app with **orders-api** and **admin-api** inside isolated staging. CI runs:

- **Semgrep**: rule-based SAST on pull requests.
- **CodeQL**: dataflow analysis on build-matched Java databases.
- **ZAP**: authenticated lab DAST using `user-a-lab`/`user-b-lab` and synthetic orders.
- **API integration tests**: verifying positive/negative object authorization.
- **Issue tracker**: managing findings and reviewer decisions.

Zero production access or real accounts. Learners design **policies and evidence flows** without causing real leaks in live stores.

### 27.2. Task A — Build an Inventory

Complete the table:

| ID | Artifact | Sensitivity | Purpose | Target Location | Owner |
| --- | --- | --- | --- | --- | --- |
| E1 | Semgrep redacted JSON | ... | ... | ... | ... |
| E2 | CodeQL SARIF/dataflow | ... | ... | ... | ... |
| E3 | ZAP authenticated HAR | ... | ... | ... | ... |
| E4 | API A/B authorization evidence | ... | ... | ... | ... |
| E5 | Scan CI logs | ... | ... | ... | ... |
| E6 | Triage and risk decisions | ... | ... | ... | ... |
| E7 | Access/deletion audits | ... | ... | ... | ... |

For each artifact, explain **whether raw retention is truly necessary** and, if not, which fields stay in minimized copies.

### 27.3. Task B — Map Access Controls

Design RBAC/ABAC for **Orders developer, AppSec reviewer, CI uploader, platform operator, and auditor**. Requirements:

1. Orders developers read redacted Orders reports yet are denied raw captures without case approval.
2. Orders developers cannot list/read Admin or cross-tenant artifacts.
3. Orders CI jobs write only into their assigned project prefix; cannot read/delete global store history.
4. AppSec reads raw evidence per approved ticket and time limit, audited.
5. Auditors receive needed metadata/decisions without viewing session tokens.
6. Lifecycle services can execute authorized deletions without granting content reads to others.

### 27.4. Task C — Design Retention

Pick **illustrative TTLs** for E1–E7, justifying via SLAs, sensitivity, acceptance proof, and deletion feasibility. Specify **TTL start triggers** and handle:

- An unreviewed finding whose raw capture nears expiry.
- An approved legal-hold case.
- A canceled PR leaving files in the CI workspace.
- Backup copies outliving the primary store TTL.
- A report shared via a 48-hour link.
- Real customer data accidentally captured.

Avoid inventing binding legal mandates; treat durations as **scenarios**.

### 27.5. Task D — Design the Pipeline

~~~text
Test fixtures & approved identities
  -> Semgrep / CodeQL / ZAP
  -> Isolated temporary outputs
  -> Verify scan health + classify
  -> Redact content by parser/schema
  -> Restricted quarantine if redaction fails
  -> Upload minimized artifact to approved project store
  -> Attach protected link and provenance to issue tracker
  -> Time-bound access and audit
  -> Expiry / hold check / delete / receipt
~~~

Explain **which paths block when scans fail** and **why scanner errors stay separate from "0 vulnerabilities."** Never print raw HTTP into debug logs.

### 27.6. Task E — Test Negative Controls

Verify using provided IAM test harnesses/stubs without causing real leaks:

- Orders user lists Admin objects → **DENY**.
- Anonymous client fetches raw artifact URL → **DENY**.
- Expired read grant → **DENY**.
- Uploader writes to another tenant → **DENY**.
- PR redirects destination to an external bucket → **REJECT**.
- Report holds an `Authorization` token → **QUARANTINE**.
- Expired artifact without hold → **DELETE + receipt**.
- Held artifact → **NO DELETE**, keeping reviewer and review date.

### 27.7. Task F — Simulated Incident Case

Run a tabletop drill where a HAR containing a test token is posted publicly. Deliver:

1. Notifications and containment scope.
2. Token revocation steps and share-channel checks.
3. Inventory of raw, redacted, and backup copies.
4. Storage, ACLs, and retention for incident evidence.
5. Closure criteria and regression tests.
6. How to document **unverifiable gaps** when audit logs are incomplete.

### 27.8. Rubric

| Criterion | Passing Standard |
| --- | --- |
| Data inventory | All artifact types, owners, and classifications covered |
| Least privilege | Human/workload IAM separated; cross-project/tenant denied |
| Storage | Region/provider, encryption, and backup paths specified |
| Retention | Per-tier policy and clear expiry start triggers |
| Raw handling | Zero secrets/PII in PRs, tickets, or public artifacts |
| Legal holds | Approvers, scope, periodic reviews, release process |
| Deletion | Covers primary, copies, backups, receipts, and limits |
| Audits | Access and mutation logs free of tokens |
| Scan provenance | Source commit, tool/ruleset versions, scan health |
| Incidents | Containment, revocation, scope, and regressions |
| Safety | Zero production users/data, zero out-of-scope active scans |
| Clarity | Dataflow diagram included plus negative-control checks |

## 28. Testing the Evidence Management System Itself

"Only authorized users may read" means little without **negative testing**. Evidence repositories need **self-tests** across IAM, classification, retention, versioning, backups, and publish pipelines. Test with **synthetic artifacts** and mock/test identities—never touch real customer data to prove ACLs.

### 28.1. 24-Case Test Matrix

| ID | Condition | Expected |
| --- | --- | --- |
| EV-01 | Orders reviewer reads redacted Orders report | ALLOW + audit |
| EV-02 | Orders reviewer reads Admin report | DENY + audit |
| EV-03 | Tenant A reviewer lists tenant B | DENY |
| EV-04 | Anonymous client hits object URL | DENY |
| EV-05 | Revoked token reads raw evidence | DENY |
| EV-06 | Temporary access expired | DENY |
| EV-07 | CI uploads to assigned prefix | CREATE only, audit |
| EV-08 | CI uploader tries reading raw history | DENY |
| EV-09 | CI uploader tries deleting artifact | DENY |
| EV-10 | Fork PR changes bucket region | REJECT by trusted policy |
| EV-11 | Artifact carries `Authorization` header | REDACT or QUARANTINE |
| EV-12 | Nested JSON carries refresh token | REDACT or QUARANTINE |
| EV-13 | Signed link accessed past expiry | EXPIRED/DENIED |
| EV-14 | Report carries wrong source commit | PROVENANCE_MISMATCH |
| EV-15 | Scanner fails yet uploads clean report | BLOCK publication |
| EV-16 | Quarantined artifact lacks owner | ESCALATE + TTL, never sit forever |
| EV-17 | Retention expired, no hold | DELETE + receipt |
| EV-18 | Retention expired, active legal hold | PRESERVE scoped data |
| EV-19 | Hold released | Re-evaluate expiry and delete if due |
| EV-20 | Soft-deleted object retains old version | Detect and process per policy |
| EV-21 | Restored backup contains deleted evidence | Re-apply deletion controls |
| EV-22 | Local reviewer download from unmanaged device | DENY or require approved secure workspace |
| EV-23 | Audit event contains bearer token | REJECT/redact logging |
| EV-24 | Policy edits ACL/retention without approver | REJECT deployment |

**ALLOW, DENY, QUARANTINE** represent expected behaviors in the test harness; cloud providers may expose different exact API status strings. Where a control isn't natively supported, log a **control gap** and approved compensating control.

### 28.2. Redaction Control Scenario

~~~text
Input synthetic headers:
  Authorization: Bearer TEST-SECRET-EXAMPLE
  Cookie: session=TEST-COOKIE-EXAMPLE
  X-Lab-Trace: LAB-204

Expected sanitized headers:
  Authorization: Bearer [REDACTED]
  Cookie: [REDACTED]
  X-Lab-Trace: LAB-204

Control:
  No TEST-SECRET-EXAMPLE or TEST-COOKIE-EXAMPLE
  may appear in published artifact, metadata or log.
~~~

These are **non-functional placeholders**. Also test secrets inside **query params, `Set-Cookie`, multipart forms, nested JSON, SARIF snippets, and screenshots**. Checking only two headers is insufficient.

### 28.3. Testing Deletion and Backup Recovery

~~~text
1. Create synthetic evidence with 1-day illustrative TTL.
2. Verify restricted read, deny anonymous read.
3. Mark expiry without legal hold.
4. Run lifecycle in test environment.
5. Verify primary and versioned copies per provider semantics.
6. Restore approved backup snapshot in isolated test environment.
7. Check deleted evidence is not re-exposed.
8. Record deletion limitation, receipt and owner.
~~~

Never practice recursive deletions against live repositories. Use **authorized test prefixes/buckets** with rollback and operational safeguards.

## 29. Self-Assessment Questions

**Q1.** Why can SAST SARIF still qualify as sensitive data?

**Q2.** Why does a HAR from an authenticated ZAP scan usually need stricter controls than a summary report?

**Q3.** How do findings, evidence, decisions, and audit records differ?

**Q4.** How do least privilege and need-to-know apply to vulnerability reviewers?

**Q5.** How do RBAC and ABAC differ in multi-project / multi-tenant stores?

**Q6.** Why should CI uploaders lack bucket-wide read/list/delete permissions?

**Q7.** Should every developer on a project automatically have raw evidence read access?

**Q8.** Why doesn't revoking an account erase every copy of evidence the user downloaded?

**Q9.** Can a redacted report be stored on any arbitrary SaaS?

**Q10.** Does picking a regional bucket alone guarantee all copies stay within that region?

**Q11.** How does encryption at rest differ from encryption in transit?

**Q12.** Can encryption replace ACLs, audits, and retention?

**Q13.** How does redaction differ from pseudonymization and anonymization?

**Q14.** Why should redaction rely on parsers/schemas instead of simple regexes?

**Q15.** Why shouldn't raw tokens be stored solely to prove an actor was logged in?

**Q16.** How should retention start triggers be defined?

**Q17.** Why doesn't one single retention period fit all SAST/DAST evidence?

**Q18.** What happens if TTLs auto-extend on every read?

**Q19.** Does a legal hold allow all developers to inspect held data?

**Q20.** Once a hold ends, what happens to expired evidence?

**Q21.** Why doesn't deleting an object in the primary bucket prove total deletion?

**Q22.** What should a deletion receipt record—and never record?

**Q23.** Does an artifact's SHA-256 prove the scanner collected it faithfully?

**Q24.** Which audit events matter most for raw evidence?

**Q25.** If a scanner job fails yet reports zero findings, how should it be classified?

**Q26.** How should pipelines handle a fork PR changing upload destinations to external buckets?

**Q27.** What key response steps are needed when a test-token HAR leaks publicly?

**Q28.** Why doesn't zero access-denied events prove ACLs are strict?

**Q29.** Which self-tests prove retention and legal holds work?

**Q30.** When can a CI run's evidence governance be marked compliant?

### Suggested Answers

1. SARIF can carry source snippets, hardcoded secrets, file paths, endpoints, and unreleased dataflow logic.
2. HARs contain raw headers, cookies, tokens, bodies, and replayable session artifacts.
3. Findings state potential issues; evidence backs/refutes them; decisions record verdicts; audits track actors/actions.
4. Grant access strictly per task and duration, withholding raw captures whenever redacted reports suffice.
5. RBAC checks roles; ABAC adds project, tenant, classification, purpose, and expiry attributes.
6. Shrinks blast radius, blocks reading cross-run data, and prevents tampering with past evidence.
7. No. Follow classification, case assignments, and approvals; default to summaries.
8. Offline copies, emails, screenshots, and local downloads follow separate lifecycles.
9. No. Check vendor, region, contracts, retention, security controls, and sharing options.
10. No. Replicas, backups, support access, logs, and exports may cross regions.
11. In-transit protects wire transfers; at-rest protects stored bytes; both need endpoint/key controls.
12. No. Keys can leak or be over-shared, and retention/audits remain mandatory.
13. Redaction strips fields; pseudonymization uses reversible mappings; anonymization prevents reasonable re-identification in context.
14. Secrets hide inside nested JSON, custom headers, URL encoding, or binary blobs missed by naive regexes.
15. Store synthetic identity/role/tenant proofs and restricted reviewer records; live tokens create replay risk.
16. Pick and document consistent events like `collected_at` or `case_closure` per policy.
17. Triage windows, sensitivity, legal/contractual mandates, and backups vary across evidence classes.
18. Frequently accessed artifacts never expire, causing over-retention.
19. No. Holds only pause deletion; ACLs must continue restricting access.
20. Re-evaluate expiry, purge if no retention basis remains, and keep receipts.
21. Object versions, replicas, caches, backups, issue attachments, and local copies may persist.
22. Evidence ID, policy, actions/checks, backup limits, audit ID; never store raw tokens again.
23. No. Hashes detect byte tampering, not untrusted collection or incomplete scanner coverage.
24. Upload, read/download, export, grant/revoke, retention changes, holds, deletes, restores, and denied attempts.
25. `SCAN_FAILURE/INVALID_EVIDENCE`; never call it valid "0 vulnerabilities."
26. Trusted policy must reject it; uploaders never take destinations from untrusted PRs.
27. Halt sharing, notify owners, lock ACLs, revoke tokens, audit copies/logs, preserve needed evidence, fix, and test.
28. ACLs may be too wide or unlogged; verify via negative cross-project/anonymous tests.
29. Expired-without-hold deletes; active holds preserve exact scope; hold releases trigger re-checks; restores don't re-expose purged items.
30. When scope/provenance match, classified, redacted, scoped by project/region/ACL, backed by retention/audits/cleanup, with zero open blockers.

## 30. Acceptance Checklist and Summary

### 30.1. Operational Readiness Checklist

| Area | Acceptance Criterion |
| --- | --- |
| **Purpose** | Evidence backs specific finding or scan-health claims |
| **Classification** | Actual payload inspected; highest sensitivity tier applied |
| **Minimization** | Only needed data/fields kept; synthetic wherever feasible |
| **Redaction** | Schema-aware, secret/PII checked; quarantine on failure |
| **Human IAM** | SSO/MFA and role/project/case/time-bound grants |
| **Workload IAM** | Short-lived CI credentials, fixed destinations, cross-project deny |
| **Separation of duties** | Uploaders cannot self-grant reads or wipe audit logs |
| **Storage location** | Provider/region/backup paths verified and approved |
| **Encryption** | TLS + at-rest encryption, key permissions, and audits |
| **Provenance** | Commit/image, tool/ruleset, checksums, timestamps |
| **Retention** | Formal schedules, TTLs, and clear start triggers |
| **Legal/incident holds** | Owners/approvers, tight scope, periodic reviews |
| **Deletion** | Primary, versions, replicas, exports, and backup limits verified |
| **Audits** | Secret-free logging of reads/downloads/shares/deletes |
| **Incidents** | Containment, revocation, notifications, and remediation defined |
| **CI publication** | Valid scanner/scope/commit; raw never auto-public |
| **Testing** | Anonymous/cross-tenant denials, expiry, restores, and redaction tested |
| **Accountability** | Clear RACI, owners, and escalation paths |
| **Compliance** | Applicable contracts/laws confirmed by authorized teams |
| **Closure** | Complete evidence record, reviewer verdict, and closure criteria |

### 30.2. Rule of Thumb

~~~text
COLLECT MINIMALLY
  -> CLASSIFY BEFORE SHARING
  -> REDACT BY SCHEMA
  -> STORE IN APPROVED PLACE
  -> GRANT TIME-BOUND ACCESS
  -> AUDIT AND VERIFY INTEGRITY
  -> APPLY TTL OR APPROVED HOLD
  -> DELETE COPIES AND RECORD RECEIPT
~~~

### 30.3. Conclusion

**Security testing evidence must never be protected more weakly than the systems it tests.** Semgrep, CodeQL, and ZAP help uncover and verify flaws, yet exposing **source code, PII, session tokens, or unpatched system internals** introduces fresh organizational risk.

The three most critical operational questions are **who has access**, **where evidence lives**, and **when it must be deleted or retained under valid exceptions**. Answers require **classification, least privilege, data residency controls, encryption, schema-aware redaction, retention schedules, legal holds, audit trails, and copy-aware deletion verification**. One private bucket or a `retention-days` flag alone never secures the entire evidence lifecycle.

In module **DEVSECOPS_SAST_DAST**, running Semgrep, CodeQL, and OWASP ZAP in CI/CD earns trust only when **findings are verifiable, scan health is evidenced, and artifact lifecycles are governed**. Capturing **minimal yet sufficient proof**, restricting access, storing in vetted locations, enforcing TTLs, and auditing deletion all the way through builds a secure, efficient, and accountable DevSecOps practice.
