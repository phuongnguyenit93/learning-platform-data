# Responsibilities of the Security Engineer

> **Chapter:** Roles and responsibilities  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — exploring privacy protection across the entire personal data lifecycle, from purpose specification and collection minimization to transparent notices and data subject rights; applying Privacy by Design, managing sharing, retention, deletion, and privacy impact assessments.  
> **Audience:** Security Engineers, AppSec, Cloud Security, IAM Engineers, Backend/Data Engineers, Product, Privacy/Legal, QA, SRE, and engineering managers.  
> **Deliverable:** An actionable description of the Security Engineer’s responsibilities: **identify risks → propose controls → integrate into architecture → verify → monitor and respond**, with clear boundaries toward other stakeholders.

## 1. How Does a Security Engineer Protect Privacy?

An online learning platform collects email and study progress to provide accounts, resume lessons, and send relevant notifications. Product wants to try course recommendations, Data wants to measure completion rates, and an email vendor sends messages to users. The Security Engineer checks and sees the app uses TLS, an encrypted database, and MFA for administrators.

Those measures are useful yet **insufficient to conclude that privacy is protected**. They do not by themselves answer:

- Do we need to collect date of birth and home address just to display learning progress?
- Which events are allowed to go to the analytics vendor, for which purpose, and to which recipient?
- If a user withdrew personalization consent, do batch jobs keep building profiles?
- Can support staff view any learner’s study data simply because they have a Support account?
- Upon account deletion, does data remain in the analytics warehouse, caches, logs, vendors, and backups?

The **Security Engineer** designs, implements, or verifies protections for systems and data against unauthorized access, use, modification, disclosure, loss, or recovery. In personal data protection, that role must collaborate with Product, Data Owners, Privacy/Legal, SRE, and stakeholders to **turn privacy requirements into testable technical controls**.

The Security Engineer **is not by themselves the entire personal data protection function**. They typically lack authority to unilaterally decide legal bases, business purposes, user notice text, erasure exceptions, or statutory retention durations. Yet they must be able to **detect, raise risks, and never silently let pass** technical designs conflicting with approved decisions.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the Security Engineer’s tasks from Privacy/Legal, Product, Data, SRE, and data subject rights operations.
2. Inventory data, assets, transmission flows, trust boundaries, actors, and risks to individuals.
3. Design access controls, encryption, secrets management, network, API, logging, and third-party sharing protections following least privilege.
4. Support purpose, consent, subject rights, retention, deletion, and impact assessment requirements through technical controls.
5. Detect, contain, and investigate personal data incidents with minimal, responsible evidence.
6. Write deliverable test cases, security acceptance criteria, checklists, and evaluation metrics.

## 2. Security and Privacy Are Related, Not Identical

**Information security** focuses on confidentiality, integrity, availability, and authorized use of resources. **Privacy (data protection)** additionally requires processing personal data within defined purposes, valid conditions, necessity, transparency, and data subject rights.

| Question | Security Perspective | Privacy Perspective | What the Security Engineer Must Do |
| --- | --- | --- | --- |
| Can unauthorized parties read the data? | Authentication, authorization, encryption, monitoring | Out-of-scope disclosure affecting individual rights | Design and test access controls and retrieval protections |
| Which data is collected? | Reduce attack surface | Purpose-based minimization | Flag excess fields, support field allowlists and copy reduction |
| Can it be used for advertising? | Not purely a security engineering issue | Requires evaluating purpose, conditions, and choice | Build policy enforcement gates; do not self-determine legal basis |
| Who can send exports? | Authorization and egress control | Controlling sharing and recipients | Enforce tenant, scope, recipient, and audit controls |
| How long does data remain? | Reduce exposure from long retention | Retention limits per purpose and obligations | Support inventory, deletion, rotation, and safe recovery |
| User requests deletion | Prevent spoofing, accidental deletion, data loss | Conditional right, exceptions, deadlines | Protect verification, workflows, and technical evidence |
| Is there a leak incident? | Containment, forensics, remediation | Impact on subjects and notification duties | Detect/investigate, supply evidence to Privacy/Legal |

**Counterexamples:**

- A properly encrypted datastore holding a copy of detailed user locations no longer needed: strong security **does not cure excessive collection/retention**.
- A form collecting minimal fields while an API leaks another person’s data via IDOR/BOLA: proper purpose **does not compensate for broken authorization**.
- A system able to delete profiles without a downstream map: a “Delete data” button **does not prove full-scope execution**.

### Coordination Principle

Product and Data Owners describe real needs; Privacy/Legal assesses conditions, rights, and obligations; the Security Engineer **translates approved decisions into technical requirements and verifies them**. When a condition is unclear, log the open item and route to the right owner instead of picking the most convenient answer.

## 3. Responsibility Boundaries: What Security Engineers Do and Do Not Do

| Area | Security Engineer Directly Owns or Primarily Participates | Should Not Decide Unilaterally for Other Roles |
| --- | --- | --- |
| Threat modeling | Identify actors, trust boundaries, abuse cases, disclosure/authz risks | Do not unilaterally define all processing purposes |
| IAM, authorization | Build least privilege, test account/tenant and privileged access | Do not self-grant business permissions across departments |
| Encryption, keys, secrets | Select/check mechanisms, key governance, and rotation | Do not claim encryption renders data anonymous |
| APIs, apps, cloud | Propose and test access, input, output, and config controls | Do not drop conditions under product deadline pressure |
| Logging, monitoring | Block data leaks into logs, select signals, protect audit | Do not invent statutory audit retention periods without review |
| Recipient management | Assess technical risk, auth, API contracts, egress, vendor evidence | Do not replace Legal/Procurement on legal roles or DPAs |
| Subject rights | Protect verification, safe operations, audit, prevent wrong delete/access | Do not unilaterally grant/deny rights or exceptions |
| Incident response | Technical investigation, containment, data impact, and evidence | Do not self-conclude regulatory/subject notification duties |
| Retention, deletion, backup | Design safe deletion, permissions, restore guards, and verification | Do not pick one generic retention period for all datasets |
| PIA/DPIA | Contribute data flows, threats/risks, safeguards, and residual risk | Do not replace authorized parties in deciding legal outcomes |
| SDLC operations | Security gates, reviews, tests, evidence, exception tracking | Do not sign off on behalf of risk-acceptance authorities |

### Distinguishing Technical Accountability from Legal Accountability

Depending on applicable law and organizational structure, legal roles exist such as controller, processor, joint controller/processor, data protection officer, Data Owner, or equivalent focal points. **Security Engineer is a specialist job title, not automatically identical to a legal role.**

An engineer may be assigned additional duties, yet that requires defined **authority, accountability, conflict-avoidance mechanisms, and workflows**—never inferred merely from a title.

## 4. Responsibilities Follow the Entire Personal Data Lifecycle

Controls do not sit solely at the database after collection. Security Engineers must coordinate across the lifecycle:

~~~mermaid
flowchart LR
    A["Define purpose<br/>and conditions"] --> B["Minimal collection"]
    B --> C["Storage and protection"]
    C --> D["Scoped access /<br/>use"]
    D --> E["Assessed sharing /<br/>derivation"]
    E --> F["Retention, deletion,<br/>de-identification"]
    F --> G["Controlled copies,<br/>backups, restores"]
    G -.->|"Must not regenerate out of scope"| D
~~~

| Stage | Technical Risk | What the Security Engineer Must Check |
| --- | --- | --- |
| Design | Undefined purpose, fields, trust boundaries, owner | Require data flow, policy, and threat model before implementation |
| Collection | SDK auto-sends fields, API stores excess payloads | Field allowlists, consent/purpose gates at right points, network tests |
| Storage | Broad read permissions, unencrypted backups, leaked secrets | IAM, encryption, environment isolation, storage configs |
| Processing | Jobs run out of scope, cross-tenant queries, models use new sources | Authorization, dataset policies, lineage, monitoring |
| Sharing | Wrong recipient, over-wide exports, uninventoried subprocessors | Recipient/field contracts, egress, secure channels, and evidence |
| Rights execution | Wrongful deletion, exposing another’s info, dropped requests | Identity checks, authorization, transactions, case evidence |
| Expiry/deletion | Copies/analytics undeleted, jobs regenerate data | Data locators, orchestration, retention monitors, and restore guards |

**Evidence must accompany the lifecycle:** where controls are enabled, who checks them, which tests prove no out-of-scope data arises, which issues remain open, and when reassessment is needed.

## 5. SDLC Participation: Which Gates Do Security Engineers Join?

### 5.1. Discovery and Scoping

Before creating a new data field, ask Product: what is it collected for, is individual identification needed, can local or aggregated computation replace it, who is the Data Owner, which subject group does it belong to, are new vendors or models involved? Route legal basis and transparency questions to Privacy/Legal.

**Output:** draft data flow, privacy questions, system list, and required approval points.

### 5.2. Architecture Review and Threat Modeling

Inspect identification, tenant partitioning, access permissions, client processing, APIs, queues, data stores, recipients, backups, and log sinks. Bind risks to controls and owners. Do not settle for concluding “use HTTPS.”

**Output:** trust boundary diagram, threat/risk register, and architecture requirements.

### 5.3. Implementation and Code Review

Check authentication, authorization, validation, field allowlists, secret handling, policy enforcement, logs, and tests. Combine static analysis, dependency scanning, IaC scanning, and cloud config checks with manual data-flow review.

**Output:** pull request evidence, security tests, and approved exceptions.

### 5.4. Testing and Pre-Release

Run positive/negative tests: client spoofing permissions, wrong tenant, SDK firing before consent, vendor returning 202, queue replays, logs containing disallowed data, deletion/backup restores. Do not test only the UI.

**Output:** security/privacy acceptance criteria, test results, residual risk evaluation.

### 5.5. Deploy and Operations

Monitor anomalous access, data egress, privileged access, schema/SDK drift, retention job health, and subject rights events. Trigger investigations when runtime behavior diverges from design.

**Output:** alerts, runbooks, periodic reconciliations, and remediation backlog.

### 5.6. Feature Retirement and Vendor Offboarding

Ensure data, tokens, API keys, old jobs, copies, subprocessors, and access permissions are handled per plan. Open subject requests need an assigned owner to receive handoff.

**Output:** offboarding checklist, data return/deletion evidence, and permission revocation.

### Sample Review Gate

~~~mermaid
flowchart TD
    A["Feature with personal data"] --> B["Product + Privacy<br/>purpose, scope, conditions"]
    B --> C["Security + Engineering<br/>data flow, threat model"]
    C --> D["Implement controls<br/>and unit/integration tests"]
    D --> E{"Conditions and<br/>evidence met?"}
    E -->|"No"| F["Fix, review exception<br/>or drop risky part"]
    F --> D
    E -->|"Yes"| G["Monitored release"]
    G --> H["Detect drift, incidents,<br/>DSARs, and changes"]
    H --> B
~~~

## 6. Data Discovery and Data Mapping: Knowing What You Protect

You cannot protect accurately without knowing where data lives or passes. Security Engineers need not act as Data Stewards, yet must use and improve **data inventories, data maps, and lineage**.

### 6.1. Questions for Data Owners and Engineering

1. Which datasets hold direct, indirect, or inferred identifying information?
2. Who are the subjects: logged-in users, delivery recipients, employees, children, unauthenticated visitors, or people appearing in content?
3. Are collection sources forms, SDKs, APIs, devices, partner feeds, or derived data?
4. What copies exist in caches, logs, search indexes, data warehouses, tests, file exports, and backups?
5. Which fields go to vendors, for what purpose, and are subprocessors involved?
6. Who has capability to read/export, and who has actually used the data?
7. What are retention periods and delete/restore plans for each source?
8. Which locations lack an owner or full observability?

### 6.2. Distinguishing Three Map Types

| Tool | Answers | How Security Engineers Use It |
| --- | --- | --- |
| **Data inventory** | Which data exists, where, which owner | Prioritize authorization, encryption, classification, and retention |
| **Data flow map** | Where data travels from source through services to recipients | Identify trust boundaries, egress, and sharing controls |
| **Data lineage** | Which derived data comes from which sources and transforms | Trace blast radius on purpose change, deletion, correction, incidents |

**Common blind spots:** temporary snapshots, BI queries exporting CSVs to employee laptops, logs storing request bodies, feature stores/embeddings, test environment copies, and SDKs auto-capturing properties. Never conclude “no data exists” merely because the catalog has not recorded it.

### 6.3. Online Learning App Data Flow Example

~~~mermaid
flowchart LR
    U["Learner"] --> F["Web/App forms and SDK"]
    F --> API["Learning API"]
    API --> DB[("User + progress DB")]
    API --> Q["Event queue"]
    Q --> DW[("Data warehouse")]
    DW --> ML["Recommendation model"]
    API --> V["Notification vendor"]
    DB --> BK[("Backup")]
    API --> LG[("Logs")]
    V --> SV["Contracted<br/>subprocessor"]
~~~

Mark where personal data exists, where aggregated data suffices, recipients, reviewed bases/conditions, and deletion jobs. Security Engineers pay special attention to **client–API, API–queue, production–warehouse, enterprise–vendor, and production–backup/test boundaries**.

## 7. Privacy Threat Modeling: Not Only Stopping Hackers

Security threat modeling typically starts with assets, attackers, privileges, and vulnerabilities. Privacy threat modeling adds scenarios of **improper processing even without an attacker**.

### 7.1. Four Threat Categories

| Category | Example | Consequence to Examine |
| --- | --- | --- |
| **Unauthorized access** | IDOR/BOLA, wrong tenant, leaked token | One person views another’s information |
| **Abuse of valid privileges** | Staff reads profiles unrelated to assigned tickets | Use beyond work purpose and scope |
| **Out-of-purpose data reuse** | Ad job reads progress data meant strictly for learning | Unassessed personalization profiling |
| **Lifecycle failures** | DB deleted while index/backup/vendor keeps using data | Rights request incomplete, data resurrects |

### 7.2. Threat Model Questions

- If someone guesses another ID, does the API return data?
- If a service passes an arbitrary `purpose_id`, can it spoof a purpose to read another dataset?
- If the consent service times out, does the system default processing to on?
- If an admin holds technical access, can they export all data without a business need?
- If a job replays, does it act on stale snapshots?
- If a vendor ignores a deletion command, who can detect it?
- If backups restore, do erased records reappear?
- If debug logging turns on, does raw personal data flow into a new tool?
- If an “anonymous” report has a group of one, can individuals be re-identified?
- If children’s or sensitive data appears unexpectedly, how does handling change?

### 7.3. Building an Accountable Risk Register

| Risk | Proposed Control | Owner | Evidence |
| --- | --- | --- | --- |
| User A reads User B profile | Server-side tenant/subject authorization | Backend + Security | Negative API tests and access reviews |
| Sending vendor out-of-purpose data | Purpose/recipient gate and egress control | Product/Privacy + Engineering/Security | Policy reviews and payload tests |
| Data written to logs | Logging allowlist, redaction | Platform/Security | Error-injection tests and log scans |
| Withdrawal misses batch job | Versioned state and pre-side-effect recheck | Data/Platform | Race-condition tests |
| Deletion misses search index | Deletion orchestration and verification | Backend/Data + Security | Per-system results |
| Backup restores deleted data | Restore guard and runbook | SRE + Security/Privacy | Recovery drill evidence |

**Methodology choice:** Combine STRIDE for security threats with a privacy threat framework such as LINDDUN where helpful. The methodology name matters less than actually covering **impact on individuals, purposes, data, provenance, and verifiability**.

## 8. Data Minimization and Purpose Limitation: What Security Engineers Contribute

**Deciding which data is truly needed** usually starts with Product and Privacy/Legal. Security Engineers are accountable for embedding that requirement into architecture and catching technical bypasses.

### 8.1. Blocking Excess Fields at Every Boundary

| Processing Point | Measure |
| --- | --- |
| Form | Omit unneeded fields; watch tracking SDKs that auto-collect extra attributes |
| API request | Schema/field allowlists, length/type bounds, never auto-persist extra fields |
| Database | Schema holds only needed attributes, data classification, and access control |
| Event/queue | Emit only metadata/fields needed by consumers, avoid cloning full profiles |
| Analytics | Aggregate by purpose, restrict identifiability |
| Vendor export | Approved recipient and field contracts, reference IDs when sufficient |
| Logs | Record event metadata, not raw payloads/secrets |
| Test | Risk-appropriate synthetic/simulated data, no arbitrary production copies |

### 8.2. New Purposes Require New Checks

A learner supplies progress so the app shows unfinished lessons. Ad features or new model training **are not automatically allowed** to use that data just because Engineering can query the same database.

Security Engineers should design or review **purpose-to-operation policies** and enforcement at APIs/jobs, yet **never guess legal bases**. Unclear cases go back to Privacy/Legal and Product to clarify requirements before enabling side effects.

### 8.3. Reduce Precision and Identifiability Where Possible

In many cases, aggregated statistics, appropriate bucketing, rounded timestamps, client-side computation, or pseudonymous references can replace full names/emails. However, **hashing, encryption, or pseudonyms do not by themselves make data anonymous**; assess linkability via keys, auxiliary data, and context.

## 9. IAM and Need-Based Access Permissions

This is a core technical responsibility of the Security Engineer: **right human or service, right resource, right operation, right context, right time**.

### 9.1. Separate Authentication and Authorization

**Authentication** verifies identity. **Authorization** decides whether that actor can read, edit, export, or delete specific data. Validly logged-in users do not inherently gain rights to view every order; Support staff with internal accounts do not automatically gain rights to view all sensitive data.

### 9.2. Control Types

| Mechanism | Role | Caveat |
| --- | --- | --- |
| RBAC | Permissions by job role | Overly broad roles become “admin for everything” |
| ABAC | Conditions on user, data, purpose, tenant, time attributes | Attributes must be trustworthy and current |
| Row-/field-level authorization | Restrict returned records/fields | Must enforce server-side, not only UI hiding |
| Just-in-time access | Grant elevated access only on need and timer | Requires approval, audit trail, auto-expiry |
| Privileged access management | Manage privileged accounts, sessions, and secrets | Break-glass accounts need controls and post-review |
| Service-to-service identity | Permissions across APIs/jobs/queues and recipients | Avoid shared secrets holding all-access rights |
| Periodic access review | Detect stale permissions | Business owner confirms need; Security supplies evidence |

### 9.3. Support Staff Access to Customer Data

A design may require: staff assigned an active ticket, valid ticket status, needed data groups, time limit, and audit. Queries must validate the ticket–subject link rather than merely checking `role=SUPPORT`. Sensitive records may require extra approval or masking unneeded fields.

### 9.4. Tenant Isolation

In multi-enterprise SaaS, every query touching tenant data must bind to authenticated identity and authorized tenant at a **server-side enforcement point**. Never rely solely on client-supplied `tenant_id`, path parameters, or UI filters.

### 9.5. When IAM Dependencies Fail

Do not fail open, fall back to default admin accounts, or grant broad rights to preserve availability. Keep independent public functions running, provide support channels, or use a pre-designed break-glass process with bounded scope, duration, authentication, owner, and post-incident review.

## 10. Encryption, Key Management, and Secrets: Strong Protection With Accurate Meaning

Security Engineers must ensure **data is protected in transit, at rest, and during sensitive operations**, aligned with risk, technology, and applicable requirements. Still, encryption does not solve all privacy obligations.

| Area | Technical Responsibility | False Conclusions to Avoid |
| --- | --- | --- |
| Transport encryption | Protect APIs, service-to-service, and vendor channels properly | TLS does not prove the recipient has a valid purpose |
| Encryption at rest | Protect volumes, databases, objects, and backups | Actors holding decryption rights can still overuse data |
| Key management | Separate duties, key lifecycle, rotation, backup/DR, KMS/HSM access | Destroying a key does not guarantee deleting all plaintext/copies |
| Secret management | No hardcoded or logged tokens; secure distribution/rotation | Broad shared secrets remain risky even if encrypted |
| Tokenization/pseudonymization | Reduce direct identifiers on allowed flows | Keeping mapping tables means linkability risk remains |
| Integrity | Prevent tampering with rights, audit, or consent records | Intact logs do not prove processed content is lawful |

### Key Architecture Essentials

- Key owner and usage scope.
- Separation among read, create, rotate, revoke, and destroy permissions.
- Protections for key backups and controlled recovery procedures.
- Isolation across dev/test/prod environments.
- Auditing key usage and secret access.
- Plan for key compromise or loss, including impact on subject rights and recoverability.

### Encryption and Data Deletion

In certain designs, **cryptographic erasure** can help make data undecipherable if all relevant copies rely solely on destroyed keys and no other valid recovery path exists. This requires separate technical and legal assessment; **never promise “all data deleted” solely because one key was deleted**.

## 11. Protecting APIs, Applications, and Data Boundaries

Security Engineers convert data contracts and business authorization into hard-to-bypass tests.

### 11.1. Vulnerabilities to Check

- **BOLA/IDOR:** changing record IDs to view someone else’s data.
- **Broken function-level authorization:** unauthorized users calling export/delete endpoints.
- **Mass assignment:** API auto-persisting extra client attributes like `isAdmin` or out-of-schema fields.
- **Excessive data exposure:** responses returning more personal fields than the UI needs.
- **Tenant confusion:** identical record IDs across two tenants where API lacks tenant binding.
- **Insecure file upload/download:** multi-user profile exports downloadable via guessable or unauthenticated links.
- **SSRF or spoofed webhooks:** integration flows routing data to unapproved endpoints.
- **Error information leaks:** stack traces, request bodies, or tokens logged/displayed on error.
- **Unsafe defaults:** new services auto-enabling tracking or broad admin rights.

### 11.2. Security Acceptance Criteria Examples

| Scenario | Mandatory Outcome |
| --- | --- |
| User A calls GET on User B’s profile | Returns none of B’s data; leaks no secret existence details |
| Support calls export without matching ticket | Denied per policy and logs minimal metadata |
| Client adds unapproved fields | Extra fields neither stored nor written to error logs |
| Sending to recipient missing from allowlist | Data is not exported |
| Policy service times out | Grants no broad permissions or default secondary processing |
| Vendor webhook lacks authentication | Does not update rights state or trigger jobs |

### 11.3. Layering Defenses

Authentication, authorization, and purpose checks should execute at trusted points near side effects. Hiding buttons in UI is only a UX aid. For client-side auto-collecting SDKs, blocking initialization before conditions must also happen **client-side**; the backend cannot intercept requests sent directly from browser to vendor.

## 12. Logging, Telemetry, and Monitoring Must Not Become New Leak Sources

Logs are essential security tools yet can themselves be **personal data**, even sensitive data. A Security Engineer must balance investigability with minimization and retention limits.

### 12.1. What to Log

Request references, operation types, protected actor/service, dataset/purpose ID, policy version, timestamp, ALLOW/DENY/REVIEW outcome, correlation ID, risk category, and outcome status. Add identifiers only when backed by genuine need and appropriate permissions.

### 12.2. What to Avoid Logging by Default

Raw HTTP bodies, full URLs with tokens, Authorization headers, session cookies, OTPs, passwords, identity documents, medical records, private message contents, photos/audio, emails or phone numbers unless genuinely required. Often a single stack trace or query string suffices to expose data.

### 12.3. Four Operational Responsibilities

1. **Instrumentation:** emit logs where checks or processing actually happen, not only UI events.
2. **Access control:** grant SOC/SRE/Engineering appropriate permissions, preventing all staff from reading raw personal logs.
3. **Retention and protection:** justified lifetimes, encryption where needed, restrict external copying.
4. **Verification:** use synthetic canary data to test whether error payloads leak accidentally.

### 12.4. Distinguish Decision from Outcome

An `ALLOW` policy decision proves the operation was evaluated, not that it executed; an HTTP `202` response from a vendor may only mean request receipt. During investigations, link **decision evidence → execution evidence → reconciliation evidence** rather than inferring from one log line.

## 13. Consent, Choice, and Purpose: Where Security Engineers Must Support

Consent-based activities require **evidence of valid consent for the exact purpose, exact scope, and active status** under applicable law. Security Engineers do not decide every case needing consent, yet must design controls so **UNKNOWN states or system failures never convert into GRANTED**.

### 13.1. State Differs from Boolean

| State | Meaning | Consent-Based Activity |
| --- | --- | --- |
| UNKNOWN/PENDING | Choice unverified | Do not execute |
| GRANTED | Valid evidence exists, not superseded/withdrawn | Allow only when other conditions also hold |
| DENIED | Refused | Do not execute |
| WITHDRAWN | Revoked | Stop new processing based on that choice |
| STALE/OUT_OF_SCOPE | Outdated record or excludes purpose/recipient | Block and require update/review |

### 13.2. Controls Security Engineers Should Verify

- Backend never trusts client-asserted `consent=true`.
- SDK neither runs nor collects data for consent-gated purposes before conditions are met.
- Consent records bind accurately to subject, purpose, scope/version, evidence, and trusted source.
- Workers recheck state before sending/training/profiling.
- Newer versions are not overwritten by delayed `GRANTED` events after withdrawal.
- Caches, queues, vendors, and data warehouses do not act on stale out-of-scope states.
- Withdrawal runs via a dedicated rights path, unblocked by absence of ad consent.

**Note:** Other processing activities rely on verified alternative bases or exemptions. Do not build one global gate forcing consent on every transaction, nor fall back to an unassessed basis to keep marketing running.

## 14. Securely Supporting Data Subject Access Requests (DSAR)

An individual may request access, rectification, erasure, restriction, or other rights under applicable legal regimes. The Security Engineer **is not the default decider of approval or denial**; their role is safeguarding the workflow against spoofing, misidentification, lost requests, exposing others’ data, and unverified completion claims.

### 14.1. Intake and Verification

| Risk | Security Engineer Contribution |
| --- | --- |
| Imposter requests data export | Assess proportional authentication, identification, and representative authority |
| Hijacked account requests deletion | Anomaly detection and risk-proportional safeguards without indefinite blocking |
| Accountless individuals missed | Support safe alternative verification channels and accurate data discovery |
| Multi-person data exported together | Field/record filtering, permissions, and review of sensitive segments |
| Process demands excessive ID docs | Propose lower-data verification, safeguard ID docs and retention |
| DSAR form outage | Controlled backup intake channel with reliable receipt timestamps |

### 14.2. Execution and Verification

**Access:** Returned data must fall within assessed rights scope, leaking no tokens, others’ data, or unlawfully disclosed secrets. Download links need authentication and proper expiry.

**Rectification:** Locate sources of truth, caches, indexes, and vendors; ensure old sync jobs do not overwrite corrected records. Change audits must not duplicate sensitive data unnecessarily.

**Erasure/destruction:** Target exact subject and datasets; track caches, search, warehouses, backups, and recipients; distinguish QUEUED, EXECUTED, and VERIFIED. Never run indiscriminate deletes on multi-person records.

**Restriction or withdrawal:** Stop disallowed tasks across APIs/queues/batches/vendors without disabling independent valid activities.

### 14.3. Typical Coordination Flow

~~~mermaid
flowchart LR
    U["Subject submits request"] --> S["Support / Privacy Ops"]
    S --> V["Verify identity<br/>and conditions"]
    V --> P["Legal/Privacy decides<br/>scope and exceptions"]
    P --> D["Data/Engineering<br/>locates datasets & recipients"]
    D --> E["Execute within scope"]
    E --> Q["Security + QA<br/>check access, evidence"]
    Q --> S
    S --> U
~~~

**Decision boundary:** Privacy/Legal or delegated roles define rights and exceptions; Engineering executes; Security ensures safeguards and verification; Support/Privacy Operations tracks deadlines and communications. An organization may assign roles differently, yet accountability must be explicit.

## 15. Retention, Deletion, and Safe Recovery

**Retaining data longer than needed** expands attack surfaces and can breach storage-limitation requirements. Security Engineers help turn approved retention policies into **operational and verifiable technical measures**.

### 15.1. Tracking Where Data Lives

| Storage | Challenge | Controls Security Engineers Must Join |
| --- | --- | --- |
| Primary DB | Accidental deletion, broad DELETE rights | Scoped authorization, transactions, risk-based approvals |
| Replicas/caches | Copies still serve queries | Invalidation, TTLs, version checks |
| Search indexes | Data remains searchable post-source delete | Reindex/remove per subject/dataset appropriately |
| Data warehouse | Events and derived tables carry linkable IDs | Lineage, access limits, deletion propagation |
| Logs/telemetry | Data accidentally written to hard-to-delete stores | Block PII pre-write, policy-aligned retention |
| File exports | CSVs, PDFs, tickets, staff devices | Export controls, appropriate DLP, copy handling |
| Backups/snapshots | Cannot delete individual records instantly | Rotation controls, encryption, restore guards |
| Vendors/subprocessors | No direct manipulation access | Authorized instructions, outcome checks, escalation |
| Feature stores/AI | Inferred data and embeddings remain linkable | Relevance checks, lineage, dedicated handling plans |

### 15.2. Deletion Must Be Safe Before Deleting

A deletion request can be spoofed. Before executing, verify identity, permission scope, person–record linkage, and exception decisions. For irreversible or bulk actions, apply additional risk-proportional approvals/constraints.

### 15.3. Preventing Data Resurrection

An analytics job can rebuild personalized profiles after source deletion. Design versioned policies, pre-side-effect rechecks, stale-event handling, and **never restore lawfully erased data** from snapshots while bypassing updated rights states.

### 15.4. Backups Are Not a License for Unlimited Retention or Processing

Security/SRE must know how backups are protected, how long they live, who can restore them, under what conditions, and how restores reapply prior deletion/restriction decisions. If immediate selective erasure is infeasible, evaluate options by risk and applicable law with strict access and rotation. Never claim “deleted everywhere” without evidence.

### 15.5. Legal Holds and Exceptions

Security Engineers do not unilaterally keep all data “for investigation.” Legal/Privacy defines basis, scope, and duration; Security/SRE protects held portions and blocks out-of-purpose use. Once hold conditions end, return data to normal retention paths.

## 16. Data Sharing and Vendor Responsibilities

An integration can be right on TLS yet wrong on data, purpose, or access control. Security Engineers partner with Vendor Management, Product, and Privacy/Legal to assess both **protocols and actual processing**.

### 16.1. Before Sending Data

1. Verify vendor/recipient and their role in the specific activity.
2. Check purpose, minimal data, subject groups, and reviewed conditions.
3. Bind recipients via allowlists/destination policies and trusted identities.
4. Mutual authentication or adequately protected channels; secure credentials and keys.
5. Verify payload/field contracts; do not send raw profiles when a contact reference suffices.
6. Implement minimal logging, idempotency, and send/receive error handling.
7. Check subprocessor dependencies, storage locations, and contractual audit rights.
8. Plan for consent withdrawal, deletion requests, or contract termination.

### 16.2. Role Assignment Does Not Rest Solely on the Word “Vendor”

A vendor may process on instructions or define its own purposes for part of the data. Controller, processor, subprocessor, or other roles require Legal/Privacy verification against applicable law, agreements, and real behavior. Security Engineers supply data flows, payloads, endpoints, storage, test results, and technical permissions; **never conclude roles from a vendor’s marketing brochure**.

### 16.3. Preventing Cross-Tenant and Wrong-Recipient Errors

A recipient API serves multiple tenants. When exporting, bind **controller/customer tenant, dataset, subject, and scope** to issued credentials. Never trust client-supplied `tenant_id`. Send deliberate cross-tenant test requests and verify zero data leaks out.

### 16.4. Tracking Real Outcomes

| Status | What Can Be Verified | What Cannot Be Assumed |
| --- | --- | --- |
| SENT | Request left our system | Vendor received or acted on it |
| ACKNOWLEDGED | Vendor confirmed receipt | Data was deleted/edited |
| EXECUTED | Vendor reported job ran | All copies and subprocessors were verified |
| VERIFIED | Outcome reconciled within scope | Zero unobserved copies exist elsewhere |
| PARTIAL/FAILED | Portions remain unfinished | Data subject case is done |

### 16.5. Cross-Border Data Transfers

For cross-border processing, Security Engineers supply diagrams of where data is sent/stored/accessed, safeguards, encryption, permissions, vendors/subprocessors, and response plans. Legal requirements and transfer mechanisms belong to Privacy/Legal and organizational governance; **encrypting data or picking a server region does not settle all transfer duties**.

## 17. Responsibilities in Cloud, Infrastructure, and Dev Environments

Cloud Security is vital for personal data protection, yet the **shared responsibility model** has limits depending on service and contract. Using a major cloud provider does not exempt the organization from assessing permissions, purposes, configurations, and data.

### 17.1. Minimum Infrastructure Areas to Inspect

| Layer | Checkpoints |
| --- | --- |
| Network | Private connectivity where fitting, network segmentation, egress and endpoint policies |
| Storage | No public buckets, encryption, lifecycle, object versioning, and backups |
| IAM | Workload identities, least privilege, MFA for privileged access |
| Secrets | KMS/vault, none in code/configs/logs, rotation |
| Compute | Hardening, patching, image/container scanning, workload identity |
| CI/CD | Token protection, branch/review controls, secret scanning, deployment identity |
| Observability | Proper auditing, block raw PII, dashboard permissions |
| Dev/test | Environment separation, avoid unconditional production copies |
| DR/backup | Copy protection and restore guards for deleted data |
| Configuration | IaC reviews, drift detection, policy-as-code where useful |

### 17.2. A Storage Misconfiguration

A bucket storing learner profile photos gets toggled to `public-read`. The Security Engineer must detect it, isolate/fix the config, check for unauthorized access or exfiltration, preserve needed evidence, trigger incident handling, and partner with Privacy/Legal on impact assessment. Never simply flip the public flag off and conclude “no incident” because the app kept running.

### 17.3. Test Environments

A Data Scientist asks to clone production to test a model. The Security Engineer must ask what data is truly needed, whether synthetic/simulated data works, who has access, whether outbound network exists, and how retention/post-test cleanup work. **Network isolation does not replace data minimization**.

## 18. Data Engineering, Analytics, and AI Models

Security Engineers rarely write every ETL pipeline or pick business models, yet must understand risks when data is **copied, joined, inferred, and reused**.

### 18.1. Pipeline Review Checkpoints

- Do source datasets have an owner and matching purpose?
- Does the job pull CRM/support/health tables or children’s data outside design?
- Do outputs include persistent IDs, coordinates, tiny groups, or easily re-identifiable values?
- Is derived data sitting in feature stores, vector DBs, model artifacts, or dashboards?
- Do consumers recheck processing conditions before side effects, especially after withdrawal?
- Are training datasets versioned with lineage and access/retention policies?
- Can the model leak information about specific individuals through outputs?
- Are data/models exported to external vendors or services?

### 18.2. Do Not Equate “Anonymous” with Hashed Identifiers

A table with hashed `user_id` values may still be personal data if keys can be linked, matched against logs, or joined with auxiliary data. Security Engineers should propose and verify link-reduction, key separation, granularity limits, access controls, and risk-based re-identification tests. Legal anonymity conclusions require proper review.

### 18.3. Model/LLM Risks

When apps pass user content to AI APIs, examine input data, recipients, agreements, retention, training reuse, prompt/response logging, access permissions, and data potentially surfaced in outputs. Never assume an AI API is “transient compute only” without verifying behavior and contracts.

### 18.4. When to Pause

If a new pipeline tries to feed study history into advertising without defined purpose/conditions, the Security Engineer may propose blocking that export/training stream while keeping independent learning features active. Never relabel data as “service improvement” to bypass policy.

## 19. Incident Response: From Technical Alert to Privacy Impact Assessment

A **security incident** can affect personal data; a **privacy deviation** can also occur with no attacker—such as sending vendor data out of purpose or failing to honor withdrawal. Security Engineers detect and investigate events, then supply facts for Privacy/Legal to determine obligations.

### 19.1. Coordination Workflow

~~~mermaid
flowchart TD
    A["Alert, report, or drift detected"] --> B["Security triage<br/>data, scope, root cause"]
    B --> C{"Likely impact on<br/>personal data?"}
    C -->|"Yes / unclear"| D["Containment, evidence<br/>and Privacy/Legal review"]
    C -->|"No"| E["Fix technical bug and monitor"]
    D --> F["Assess subjects, data types,<br/>consequences, obligations"]
    F --> G["Technical, vendor, and<br/>subject rights remediation as needed"]
    G --> H["Verify recovery,<br/>lessons learned, prevention"]
~~~

### 19.2. Facts the Security Engineer Should Provide

| Category | Example |
| --- | --- |
| Timeline | When detected, verified start/end bounds |
| Systems | APIs, buckets, DBs, jobs, SDKs, vendors, and config versions |
| Data types | Field list, sensitivity, identifiability |
| Subjects | Potentially affected groups, grounded scope estimate |
| Actions | Accessed, exported, processed, or merely exposed to risk? |
| Actors | Users, services, credentials, tenants, or recipients involved |
| Containment | Blocked access, revoked tokens, rotated keys, stopped jobs, vendor limits |
| Evidence | Minimal logs, request IDs, outcomes, unverified gaps |
| Residual risk | Unrecalled copies, blind spots, recurrence paths |

Never infer “not exposed” solely from missing access logs when logging lacked coverage. Conversely, do not exaggerate incident scale from one sample request. Present **observed facts / grounded inferences / unverifiable areas**.

### 19.3. Protecting Investigation Evidence

Apply need-to-know access, timestamps, appropriate integrity, and retention rules. If personal data must be captured as evidence, keep scope minimal—avoid downloading production dumps to personal laptops or pasting them into unapproved chats.

### 19.4. Notification and Reporting Decisions

Security Engineers coordinate facts and technical containment; Privacy/Legal with authorized decision-makers determine applicable law, reporting/notification obligations, content, and deadlines. Do not send legal notices to users or regulators based on unverified findings unless explicitly delegated by workflow.

## 20. Supporting PIA/DPIA and Privacy Risk Assessments

**Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)**, where required by legal regimes, evaluates processing risks to individuals and mitigations. Security Engineers contribute concrete technical facts rather than just ticking “encrypted.”

### 20.1. Inputs Security Engineers Bring to Assessments

| Topic | Evidence to Supply |
| --- | --- |
| Architecture | Data flows, trust boundaries, environments, and vendors |
| Data types | Datasets, fields, subject groups, collection paths |
| Permissions | IAM/RBAC/ABAC, role reviews, privileged access |
| Transit & storage | Encryption, keys/secrets, backups, network protection |
| Processing | APIs/jobs/models, technical purpose controls, enforcement points |
| Retention & deletion | Retention jobs, data lineage, deletion/restore controls |
| Sharing | Recipients, field contracts, subprocessors, egress |
| Monitoring | Bounded logs, alerts, incident runbooks |
| Testing | Negative tests, code/IaC reviews, DAST/SAST where fitting |
| Residual risk | Gaps, failure modes, remaining remediation tasks |

### 20.2. Security Controls Alone Do Not Close a DPIA

If profiling is unnecessary or lacks transparency, encryption and MFA do not resolve the impact. Product/Privacy must examine **necessity, proportionality, rights, purposes, affected groups, and consequences**, while Security Engineers supply safeguards and residual risk evidence.

### 20.3. Re-Review Triggers

Adding sensitive data, new partners, new models, new purposes, changing decision logic, tracking tech, cross-border transfers, incidents, or major drift can all trigger assessment updates. Never treat a PIA/DPIA as a one-and-done document.

## 21. Concrete RACI: Who Decides, Who Executes, Who Verifies?

The RACI below is an operational illustration, not a substitute for legal liabilities or org charts. **R = Responsible; A = Accountable for the assigned task; C = Consulted; I = Informed.** Each task should have one clear accountable owner per real design.

| Activity | Product/Data Owner | Privacy/Legal | Security Engineer | Engineering/Data | SRE/Vendor |
| --- | --- | --- | --- | --- | --- |
| Define purpose/necessity | A/R | C | C | C | I |
| Determine legal conditions, exceptions | C | A/R | C | C | I |
| Data inventory/lineage | A/C | C | C | R | R for infra |
| Threat model and security controls | C | C | A/R | R for system parts | C |
| Implement authz/purpose gates | A for business requirements | C | C/Reviewer | R | C |
| Monitor IAM, secrets, encryption, access | I/C | C | A for security policy | R per component | R per infra |
| Propose retention by business need | A/R | C | C | C | C |
| Verify statutory retention duties/limits | C | A/R | C | C | I |
| Run deletion/backup/restore | C | C | C/Reviewer | R for app/data | A/R for ops |
| Receive and respond to DSAR | C | A on decisions | C/Reviewer | R technical | R vendor |
| Triage technical incidents | I | C | A/R within Security scope | R support | R support |
| Decide incident notification duties | C | A/R | C, supplies evidence | I/C | I/C |
| Approve residual risk | A per delegation | C | C | C | I |

**Note:** Retention has two rows because business need decisions and legal obligation verification have distinct accountable parties. Before adopting a formal RACI, specify who holds authority to approve the **final retention rule** combining both inputs to prevent ambiguity.

### When Debate Arises

Product asks to export full study history to a partner “for personalization”; Security notices no field contract or verified processing conditions exist. The workflow should be: Security flags risk and holds risky side effects; Product proves need and minimal options; Privacy/Legal determines conditions and transparency; Engineering builds controls; authorized owner evaluates/approves residual risk. Never use “Security reviewed” as a rubber stamp for everything.

## 22. Case Study: E-Commerce App and Data Export Request

### 22.1. System

A marketplace has:

- Account and order APIs for buyers.
- Shipping service receiving recipient name, phone number, and address.
- Email platform receiving contact addresses for notifications.
- CRM and behavioral analytics data warehouse.
- Support tool looking up partial order info.
- Backups and centralized logging.

Customer An wants to view her data and erase her marketing profile; several orders contain recipient Bình’s information.

### 22.2. Risks to Identify

| Risk | Security Engineer Must Do | Who Decides Scope? |
| --- | --- | --- |
| User An calls request for another’s order | Test authorization by account/order/tenant | Product/Data Owner sets rules; Privacy verifies rights |
| Exporting An’s profile leaks Bình’s phone | Redaction/field filtering and multi-subject tests | Privacy/Legal reviews An’s and Bình’s rights |
| Email vendor keeps ad list post-withdrawal | Control vendor instructions, state, and evidence | Privacy/Legal and owner decide stop/delete scope |
| Warehouse rebuilds advertising segment | Purpose gate in batch and version recheck | Product/Privacy approves purpose, Data implements |
| Records retained too broadly | Technical access/retention controls | Finance/Data Owner and Privacy/Legal verify duties |
| Backup restore revives deleted profile | Restore guard and DR tests | SRE implements, Privacy defines scope |

### 22.3. Implementation Table

| Control Point | Input | Action | Evidence |
| --- | --- | --- | --- |
| Order API | Caller + order ID + tenant | Check ownership/authorization | Wrong-subject tests |
| DSAR export | Approved case + subject mapping | Extract exact data, filter others’ data | Export review on synthetic data |
| Marketing event producer | Purpose + consent/current policy | Suppress when conditions fail | Network/queue negative tests |
| Vendor deletion | Instruction ID + scope | Send securely, track outcome | ACK/EXECUTED/VERIFIED |
| Data warehouse consumer | Current scope/version | Block out-of-purpose segments | Replay/race tests |
| Backup restore | Snapshot + deletion state | Block out-of-scope resurrection | Recovery drill |

### 22.4. Practical Conclusion

The Security Engineer does not exercise rights for An or decide invoice deletion, yet proves the system **does not serve the wrong person, over-export, falsely mark vendor actions complete, or resurrect profiles from old jobs**.

## 23. Case Study: Online Learning Platform and Personalized Data

### Context

The platform stores study progress, viewing history, and interests; it uses an analytics vendor and a recommendation model. Product wants to boost completion via personalized recommendations. Some learners decline consent-based personalization in this hypothetical scenario.

### Separating Purposes and Controls

| Activity | Illustrative Purpose | Security Engineer Controls |
| --- | --- | --- |
| Record completed lessons | P-LEARN under separate verified condition | API auth, data protection, role limits, minimal logs |
| Aggregate completion rates | P-METRIC | Field/schema review, identifiability reduction, query permissions |
| Generate personalized suggestions | P-RECOMMEND, needs separate condition review | Purpose gate, choice state/version if consent-based |
| Send events to analytics vendor | Under approved purpose | Recipient/field allowlists, egress monitoring |
| Train new model on progress | P-TRAIN-MODEL (not auto-approved) | Block pipeline pending review, check lineage and sources |

### Hypothetical Incident

The consent service times out. Frontend still boots the SDK, backend runs batches with yesterday’s cache, and some learners had `WITHDRAWN`. The Security Engineer must require blocking client tracking, consumer rechecks, monotonic versions, live request monitoring, and investigating transferred data. If personalization pauses, **there is no reason to halt valid independent learning**, which can fall back to a generic catalog.

### Test Criteria

1. Zero personalization requests when state fails conditions.
2. Newer `WITHDRAWN` records are never overwritten by stale `GRANTED` events.
3. Queued jobs emit nothing after state transitions out of scope.
4. User A cannot read User B’s progress.
5. Only scoped fields and recipients leave the boundary.
6. Error data and test requests never appear in logs as raw PII.
7. Independent learning activities with separate bases keep working properly.

## 24. Artifacts and Evidence Security Engineers Should Deliver

| Artifact | Content | Audience |
| --- | --- | --- |
| Security/privacy architecture note | Data flows, trust boundaries, data, permissions, checkpoints | Engineering, Privacy, Data Owner |
| Threat model / risk register | Threats, impacts, controls, owners, residual risks | Security, Product, Privacy |
| IAM matrix | Roles/services, datasets, operations, tenant/scope, approvals | App/Platform, Access Review |
| Data classification & handling policy | Data categories and technical protection requirements | Data, SRE, vendors |
| Field/recipient contract | What leaves the system, to whom, for what | Backend, vendors, QA |
| Secure logging specification | Events to log, banned PII, read permissions, retention | SRE, SOC, App teams |
| Test evidence | Wrong-subject, negative consent, export, retention, restore | QA, Release, audit |
| Incident playbook | Triage, containment, evidence, escalation, owners | SOC, Privacy Operations |
| DSAR security checklist | Identity, authorization, export filtering, deletion verification | Support, Privacy, Engineering |
| Vendor security review | APIs/channels, credentials, subprocessors, backups, handling | Procurement, Legal/Privacy |
| PIA/DPIA security input | Safeguards, control effectiveness, and residual risk | Privacy, approving leadership |
| Exceptions register | Missing controls, remediation deadlines, risk acceptors | Risk Owner, Security |

### What Makes Evidence Valuable?

A checklist line saying “Encrypted” is insufficient. Good evidence ties to **scope and method**: which resource, which key/cipher mechanism, who holds access, how tested, review date, and uncovered gaps. Likewise, “Data deleted” must distinguish source, copies, vendors, and verified outcomes.

### What Not to Record

Never copy passwords, tokens, ID photos, message contents, or full personal datasets into review records just to prove checks ran. Use reference IDs and restricted access; if real-data evidence is truly needed, follow separate protected retention procedures.

## 25. Technical Example: Checking Access and Purpose Before Processing

An API reading learner profiles must check **who calls**, **which data is read**, **for which operation and purpose**, **in which tenant**, and **which processing conditions apply**. Security Engineers should review policies, enforcement points, and bypass-prevention tests.

### 25.1. TypeScript Pseudocode

~~~typescript
type ProcessingIntent = {
  tenantRef: string;
  subjectRef: string;
  datasetId: string;
  purposeId: string;
  operation: "READ" | "EXPORT" | "AGGREGATE";
  recipientRef: string;
};

type GateDecision =
  | { status: "ALLOW"; policyVersion: number }
  | { status: "DENY"; reason: string }
  | { status: "REVIEW"; reason: string };

async function authorizeProcessing(
  principal: VerifiedPrincipal,
  intent: ProcessingIntent
): Promise<GateDecision> {
  if (!principal.isAuthenticated) {
    return { status: "DENY", reason: "NOT_AUTHENTICATED" };
  }

  // Server is responsible for binding principal to tenant and subject.
  if (!await serverSideAuthorization(principal, intent)) {
    return { status: "DENY", reason: "NOT_AUTHORIZED" };
  }

  const policy = await getApprovedPurposePolicy(intent.purposeId);
  if (!policy) {
    return { status: "REVIEW", reason: "UNKNOWN_PURPOSE" };
  }

  if (!policy.matchesDatasetOperationRecipient(intent)) {
    return { status: "DENY", reason: "OUT_OF_SCOPE" };
  }

  const basisResult = await evaluateApprovedConditions(policy, intent);
  if (basisResult === "UNKNOWN") {
    return { status: "REVIEW", reason: "CONDITIONS_UNKNOWN" };
  }
  if (basisResult !== "SATISFIED") {
    return { status: "DENY", reason: "CONDITIONS_NOT_MET" };
  }

  if (policy.requiresConsent) {
    const choice = await getAuthoritativeConsent(
      intent.subjectRef, intent.purposeId
    );
    if (!choice || choice.status !== "GRANTED" ||
        !choice.matchesApprovedScope(intent, policy) ||
        choice.withdrawnOrSuperseded) {
      return { status: "DENY", reason: "CONSENT_NOT_VERIFIED" };
    }
  }

  return { status: "ALLOW", policyVersion: policy.version };
}

async function handleRequest(
  principal: VerifiedPrincipal,
  intent: ProcessingIntent
) {
  let decision: GateDecision;
  try {
    decision = await authorizeProcessing(principal, intent);
  } catch {
    decision = { status: "REVIEW", reason: "DEPENDENCY_FAILURE" };
  }

  auditDecisionMetadataOnly(intent, decision);

  if (decision.status !== "ALLOW") {
    return { status: "NOT_PROCESSED" };
  }

  // Production must handle races between decision and side effect:
  // recheck/transaction/version bound to policy and choice.
  return executeApprovedOperationWithVersionCheck(intent, decision);
}
~~~

### 25.2. What Security Engineers Must Review

1. **Never trust client-supplied principals:** derive from trusted authentication.
2. **Bind tenant and subject:** do not compare only one record ID or generic role.
3. **Policy version:** check the exact approved version still valid before side effects.
4. **Never swap bases automatically:** if consent-based fails verification, do not fall back to “company interest” to continue processing.
5. **Separate operations:** exporting to a vendor does not imply permission to read all fields.
6. **Failures do not allow by default:** UNKNOWN/REVIEW blocks risky side effects for that purpose.
7. **Leak nothing in responses:** errors must not reveal whether another person’s data exists.
8. **Minimal audits:** never log request payloads or learner data just to record decisions.
9. **Testability:** simulate wrong tenant, missing purpose, stale choice, and dependency timeouts.

**Limits:** This is pseudocode relying on unimplemented functions, not a production solution. Authority to confirm legal conditions rests with authorized parties; authentication, races, transactions, derived data, and vendor controls need system-specific design.

## 26. Security Engineer Control Record Template for a Feature

This YAML template merely illustrates linking Privacy decisions, technical controls, and evidence. Review/approval values in the example do not imply approval in any real system.

~~~yaml
feature_id: "learning-recommendation-demo"
service_name: "SECURITY_DATA_PROTECTION_PRIVACY"
business_owner: "Learning Product"
privacy_owner: "Privacy Operations"
security_owner: "AppSec Team"
purpose:
  id: "P-RECOMMEND"
  description: "Suggest learning content based on progress and choices"
  legal_review_status: "pending_real_approval"
  scope_version: "scope-3"
data:
  subject_group: "learners"
  categories:
    - "learning_progress"
    - "selected_interests"
  inventory_refs:
    - "DS-COURSE-PROGRESS"
    - "DS-USER-INTERESTS"
  prohibited_extra_fields:
    - "home_address"
    - "government_identifier"
actors_and_access:
  approved_workloads:
    - "recommendation-api"
    - "recommendation-worker"
  privileged_access: "time_bound_and_reviewed"
  tenant_binding: "required"
approved_recipients:
  - "internal-recommendation-service"
security_controls:
  server_side_authorization: true
  purpose_and_scope_gate: true
  authoritative_choice_check_if_required: true
  recheck_before_side_effect: true
  idempotency_and_versioning: true
  field_and_recipient_allowlist: true
  encryption_in_transit_and_at_rest: true
  key_and_secret_access_review: true
  metadata_only_audit: true
  isolated_test_environment: true
failure_behavior:
  unknown_policy: "REVIEW_AND_BLOCK_THIS_PURPOSE"
  consent_unavailable: "BLOCK_IF_CONSENT_BASED"
  vendor_unavailable: "NO_UNAPPROVED_EXPORT"
  wrong_tenant: "DENY"
data_lifecycle:
  retention_policy_ref: "pending_privacy_review"
  deletion_owner: "Data Platform"
  downstream_reconciliation: "required"
  restore_guard: "required_where_applicable"
evidence:
  threat_model: "pending"
  authorization_negative_tests: "pending"
  sdk_network_tests: "pending"
  vendor_field_contract_test: "pending"
  deletion_recovery_test: "pending"
risk_and_review:
  residual_risk_owner: "designated_risk_owner"
  open_items: []
  review_triggers:
    - "new_field"
    - "new_purpose"
    - "new_vendor"
    - "new_model"
    - "incident_or_policy_change"
~~~

### How to Use the Template

Product supplies purpose, data, and need; Privacy/Legal verifies conditions and retention; Security Engineer specifies controls/verification; Engineering/Data implements; SRE/Vendor confirms copies and operations. While any critical field stays **pending**, never treat it as “approved” to ship corresponding risky processing.

### Reviewing a Specific Change

Data wants to add click history to the model. The Security Engineer updates data flows, checks matching purpose and conditions, evaluates fields/recipients, access permissions, logs, and failure modes. After Product/Privacy reviews scope, Engineering implements and QA tests. Do not merely append to `data.categories` in YAML while skipping the remaining steps.

## 27. Regular Cadence of the Security Engineer

### Daily or Per Change Stream

- Review changes involving personal data, authz, SDKs, vendors, schemas, or logs.
- Monitor anomalous access alerts, exposed secrets, misconfigurations, and data egress.
- Track remediation of severe vulnerabilities and expiring exceptions.
- Coordinate when rights events or incidents require technical evidence.

### Weekly or Per Sprint

- Audit privileged access, expanded permission groups, and access review backlogs.
- Reconcile new data flows with inventory/data maps, purposes, and contracts.
- Add negative tests for new APIs, jobs, SDKs, or processors.
- Review unowned assets, unrotated secrets, and failing retention jobs.
- Track risk mitigations logged in threat models/PIAs.

### Before Every Sensitive Release

- Confirm processing scope was reviewed by authorized roles.
- Check server-side authorization, tenant isolation, and field allowlists.
- Review log/debug modes, auto-collecting SDKs, and vendor allowlists.
- Test timeouts, stale caches, races, duplicates, and fail-safe behaviors as needed.
- Confirm rollback and handling of collected/generated data if code rolls back.
- Record results, residual risks, and risk-acceptance authority.

### Periodic Cadence

- Review data discovery, “orphan” datastores, manual exports, and test environments.
- Run incident/restore drills verifying deleted data does not resurrect.
- Review DSAR capabilities with Privacy Operations and vendors.
- Update threat models when new features, data regions, or subject groups emerge.

**Do not turn cadence into check-the-box:** an active risk must be handled per impact immediately, not deferred to a quarterly review.

## 28. Metrics to Evaluate Technical Accountability

| Metric | Question to Answer | Proper Use |
| --- | --- | --- |
| % of sensitive APIs with authz negative tests | Can users view/export wrong data? | Measure tested scope, not raw endpoint count |
| % of datasets with owner/classification | Does the org know what needs protecting? | Spot unowned areas and prioritize fixes |
| Unneeded privileged permissions remaining | Is least privilege maintained? | Combine with business owner confirmation |
| Secrets detected in code/logs | Are credentials leaking? | Triage impact and remediate rapidly |
| % of personalization jobs with purpose/choice checks | Are processing conditions enforced in jobs? | Test when consent UNKNOWN/WITHDRAWN and dependencies fail |
| Vendors/recipients outside data map | Is unreviewed sharing occurring? | Investigate roles and activities without jumping to labels |
| Logs containing banned canary data | Do error handlers leak PII? | Use synthetic values, never real PII |
| % of DSARs with VERIFIED outcome | Is execution evidenced or merely acknowledged? | Distinguish per-system statuses |
| % of retention jobs running/completing accurately | Is lifecycle executed per plan? | Inspect failure causes and valid exceptions |
| Data reappearance count after restore/replay | Do restores override deletion decisions? | Test on simulated data and controls |
| Mean time to detect/contain by incident type | Are risks spotted/bounded promptly? | Never sacrifice investigation accuracy to game metrics |
| Findings lacking owner/deadline | Are open risks governed? | Assign priority and accountability |

**Avoid perverse optimization:** Few alerts do not prove low risk if logging is off; “100% encrypted” does not prove purposeful collection; “100% closed tickets” does not prove data deletion. Pair metrics with real tests and reviews.

## 29. Common Mistakes When Assigning Security Engineer Responsibilities

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “We have Security so privacy is fine” | Misses purpose, transparency, rights, and basis | Clarify Privacy/Legal, Product, Data Owner roles |
| “If it’s encrypted, we can collect it” | Over-collection/retention or out-of-purpose use | Check necessity and field contracts before security |
| Security self-decides legal basis | Conclusion outside specialist authority | Route to Privacy/Legal to decide; Security implements |
| Data Owner grants admin to all analysts | Broad access, weak accountability | IAM least privilege and approved access reviews |
| UI-only permissions | APIs/jobs can still read/export | Enforce server-side and test directly |
| Confusing authentication with authorization | Valid login sees wrong person’s data | Check subject, record, and tenant per operation |
| Free-text `purpose_id` | Jobs tag “analytics” to read any dataset | Approved policies, scope, output, and recipient checks |
| Dumping full payloads into audits | Creates new PII stores and log risks | Structured logs, redaction, retention |
| Trusting “vendor has certifications” over real checks | Ignorant of payloads, subprocessors, deletion behavior | Technical/contract review and live tests |
| Vendor API returns 202 so case marked complete | Data may remain at vendor | Track ACK, EXECUTED, VERIFIED |
| Delete primary DB and stop | Warehouse, index, cache, or backup still holds data | Data maps, deletion orchestration, restore guards |
| Legacy jobs replay all events | Resurrects profiles post-withdrawal | Versioned policies and consumer rechecks |
| Treating aggregated groups as strictly anonymous | Re-identification via small groups/other sources | Assess re-identification, reduce granularity |
| Using uncontrolled production data for tests | Expands processing and copying | Simulated data, permissions, test controls |
| Fixing only configuration after an incident | Unclear which data was impacted | Incident workflow and scope evidence |
| Security takes every task so nobody decides | Slow execution, missing accountability | Clear RACI, risk owners, escalation |

## 30. Practice Exercises

### Exercise A — Profile Lookup API Authorization Flaw

A customer support system lets staff enter an order number to view buyer and recipient info. Staff hold the `SUPPORT` role, yet the API checks only the role without matching assigned tickets.

**Tasks:**

1. Draw trust boundaries from Support UI to API, database, and logs.
2. Write required authorization conditions, including ticket–subject linkage and tenant.
3. Distinguish Product/Data Owner deciding business access rules from the Security Engineer designing checks.
4. Write at least five negative tests, including unassigned staff, wrong tenant, and swapped record IDs.
5. Describe minimal audit metadata without copying phone numbers/addresses into logs.

**Hint:** Having `SUPPORT` role is insufficient. Verify real scope and reduce displayed fields; what rights the delivery recipient holds requires separate Privacy/Legal assessment.

### Exercise B — Tracking Learner Behavior via SDK

A learning app wants to measure completion rates. A new SDK auto-sends device ID, learner ID, and lesson URL to an analytics platform. Product says it is only stats, Privacy has not reviewed payloads, while Security sees traffic uses TLS.

**Tasks:**

1. Build an expected-vs-actual table for data, purpose, and recipients.
2. Identify risks unsolved by TLS.
3. Propose measures to minimize events, fields, and identifiability.
4. Write network tests before/after choices aligned with processing conditions.
5. Map the Product–Privacy–Security–Engineering responsibility sequence before enabling the SDK.

**Hint:** Do not call data anonymous merely because statistics are displayed; examine payloads, linkability to learners, conditions, and actual vendor activity.

### Exercise C — Deletion Request Spanning Three Systems

A user requests erasure of their marketing profile. Internal CRM processed it, the data warehouse retains an ID-linked segment, the email sender returned HTTP 202, and backups will be restored in the next drill.

**Tasks:**

1. Build a data map and reviewed delete/keep matrix.
2. Distinguish RECEIVED, ACKNOWLEDGED, EXECUTED, VERIFIED.
3. Write three safeguards blocking data resurrection from jobs or restores.
4. Identify what Security Engineers own versus what Privacy/Legal must decide.
5. Draft a technical update for DSAR Operations noting verified and unverified items.

**Hint:** Never promise “fully deleted” when a vendor only ACKed; never auto-delete records with valid obligations, nor keep everything for vague reasons.

### Exercise D — Multi-Tenant App and Data Export

Enterprises A and B share one SaaS. Both have customers numbered 1007. An export endpoint accepts `tenantId` in a query parameter, while the token only proves login.

**Task:** Write a threat model, specify server-side tenant binding, wrong-tenant/record-ID tests, log policy, IAM timeout behavior, and blast-radius controls.

**Hint:** Never trust client-supplied `tenantId`. Enforce row-/tenant-level authorization before reading or exporting, without revealing record existence in another tenant.

### Exercise E — AI Model Pulling Extra Out-of-Design Data

The Data team wants to train a dropout risk model using progress, clicks, and support ticket contents. Originally the purpose register covered only progress and content recommendations; ticket contents and third-party info inside tickets have no review.

**Tasks:**

1. Draw source–transform–model–output lineage.
2. Assess fields, recipients, rights, and identification risks to examine.
3. Propose pipeline blocks prior to reviewing the new purpose.
4. Allocate who assesses necessity, basis, rights, and impact versus who verifies technically.
5. Write two tests ensuring excess data stays out of training and one test ensuring models/logs leak no real content.

**Hint:** Security Engineers do not legitimize new purposes by relabeling “improve service”; Privacy/Legal and Product must review, while Security/Data implements controls.

### Exercise F — Responding to a Public Cloud Bucket

A bucket holding learner photos was misconfigured to `public-read` for 40 minutes. Cloud access logs exist yet may not record all downloads. SRE fixed the config and wants to close the incident immediately.

**Tasks:**

1. Determine data types, subject groups, timeline, and evidence certainty levels.
2. State containment actions and checks for similar misconfigurations.
3. Propose a safe investigation method minimizing copies of real photos.
4. Distinguish what Security verifies from notification duties assessed by Privacy/Legal.
5. Write a regression checklist for IaC and public-access settings.

**Hint:** Fixing config is containment, not proof zero data was accessed. Report risk via observed facts and unverifiable gaps.

### Exercise Grading Rubric

Each criterion scores **0 = omitted, 1 = stated without evidence, 2 = clear scope/owner/tests**:

| Criterion | Evidence for Score 2 |
| --- | --- |
| Data scope and purpose | Identifies subject groups, datasets, activities, recipients |
| Role boundaries | Separates Security, Product, Privacy/Legal, Data/SRE |
| Threat/risk modeling | Includes scenarios, harm, controls, and blind spots |
| Technical controls | IAM, field/purpose gates, encryption/logs, and lifecycle fit |
| Test evidence | Negative tests and observations at side-effect boundaries |
| Recovery/operations | Owners, statuses, escalation, and honest responses |

**Suggested self-study target: 10/12.** This score is not a legal compliance certificate or security accreditation.

## 31. Security Engineer Pre-Release Handoff Checklist

- [ ] Processing purpose, owner, and data scope are documented.
- [ ] Open legal decisions are routed to Privacy/Legal; never assumed approved.
- [ ] Data flows, trust boundaries, datasets, and recipients are recorded.
- [ ] Threat model covers malicious and non-malicious failures plus subject impact.
- [ ] APIs enforce server-side authn and authz, not UI filters alone.
- [ ] Tested wrong-subject, wrong-tenant, and horizontal/vertical privilege escalation.
- [ ] Data permissions by role/task/duration are minimal; privileged access is owned.
- [ ] Data and secrets are protected in transit, at rest, in backups, and in test environments per risk.
- [ ] APIs/queues/schemas drop out-of-scope fields.
- [ ] Client SDKs never emit consent-gated data before conditions are met.
- [ ] When choices withdraw or policies change, workers and vendors drop stale out-of-scope state.
- [ ] Logs and crash reports exclude raw PII, tokens, and excess request bodies.
- [ ] Audits log accurate decisions/outcomes, with access controls and retention.
- [ ] Vendors/recipients have reviewed channels, permissions, field contracts, and subprocessor maps.
- [ ] DSAR exports bind strictly to the subject without leaking others’ data.
- [ ] Deletion workflows track per-system statuses, errors, and verification beyond the primary DB.
- [ ] Retention jobs and restore guards are tested against out-of-scope keeping/resurrection.
- [ ] Derived/AI data and new models maintain lineage and review triggers.
- [ ] Personal data incidents have escalation paths to Privacy/Legal, Product, and owners.
- [ ] Fault-injection/negative tests cover dependency timeouts, stale caches, duplicates, replays, and vendor failures.
- [ ] Residual risks have accountable owners and authorized decisions.
- [ ] Evidence artifacts do not create new unnecessary personal data stores.

### Review Criterion

Pick any operation touching personal data; someone outside the design should be able to trace:

**Purpose/Policy → subject/dataset → actor and permissions → storage and data flow → controls → failure tests → side effects → recipients/copies → retention/rights → evidence and owner**.

If any link is missing, mark **unverified**, risk level, and accountable owner. A ticked checklist without evidence or with unresolved legal decisions is inadequate for comprehensive sign-off.

## 32. Self-Check Questions

1. How does a Security Engineer protecting personal data differ from the party deciding processing purposes?
2. Why does strong encryption not prove data collection is necessary and lawful?
3. When must Privacy/Legal be engaged instead of self-deciding a processing basis?
4. How do data inventory, data flow, and lineage support Security Engineers differently?
5. May a validly authenticated Support employee view every profile?
6. Why must tenant isolation live server-side rather than only in the UI?
7. Which data types accidentally enter error logs most easily?
8. When the consent service times out, what must happen to a consent-based personalization job?
9. Why must workers recheck state before publishing queue data?
10. What does a vendor API returning HTTP 202 prove, and what does it fail to prove?
11. Which copies/datasets can an account deletion request affect?
12. Why can backup restores defeat erasure rights?
13. Are pseudonymization, encryption, and anonymization identical concepts?
14. What does the Security Engineer contribute to a PIA/DPIA?
15. Can Security assert “no data was accessed” when logging lacked full coverage?
16. When a cloud bucket becomes public, how do Security and Privacy/Legal divide work?
17. When a model adopts a new data source, which review triggers should fire?
18. What decisions and accountabilities must a solid RACI clarify?
19. What are the highest-priority negative tests before shipping a data export API?
20. Why can low alert counts or 100% closed tickets mislead?

**Answer hints:** Security Engineers own architecture and verification of protective controls, whereas purposes, conditions, and exceptions require other authorized roles. Inventory identifies data, flow traces transit, lineage links sources to derivatives. Authorization checks must run server-side per subject and tenant. Unclear consent/policy grants no permission for optional tasks. Vendor ACKs do not prove execution. DSAR/retention demands cross-system deletion and verification, including backups/restores. Incidents require technical evidence and joint impact evaluation with Privacy/Legal, never concluding from a single log or dashboard.

## 33. References and Further Reading

1. **EU GDPR — Regulation (EU) 2016/679**, especially Articles 5 (principles of processing), 25 (data protection by design and by default), 28 (processor), 32 (security of processing), plus relevant rights and obligations articles: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **NIST Privacy Framework**, supporting identification/management of privacy risk across organizational operations: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
3. **NIST Cybersecurity Framework**, structuring cybersecurity risk governance across identify, protect, detect, respond, and recover: [NIST CSF](https://www.nist.gov/cyberframework).
4. **OWASP**, guidance on API controls, errors, logging, authentication, and authorization: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/); [OWASP API Security](https://owasp.org/www-project-api-security/).
5. **Vietnam — Personal Data Protection Law No. 91/2025/QH15** and **Decree 356/2025/NĐ-CP**, official texts: [Government Gazette](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm), [Government Legal Portal](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).

When applying in a real organization, verify **currently effective laws, applicable regimes, sector rules, role accountabilities, and contracts**. RACI models, pseudocode, and checklists are training materials and do not substitute for legal determinations, verified architectures, or formal risk approvals.

## 34. Remember and Apply

**The Security Engineer helps turn personal data protection commitments into real technical mechanisms, rather than acting as the sole decider of all data rights and obligations.** Work must span the lifecycle: understand data and purposes, map trust boundaries, implement least privilege, appropriate encryption and logging, check processing/sharing, support subject rights, enforce retention/deletion/backup controls, detect incidents, and deliver evidence.

On your next feature, pick **one personal data flow spanning at least two systems and one recipient**. Draw the data flow, write three threat scenarios, split Product–Privacy–Security–Engineering responsibilities, select at least five controls, and execute **two negative tests plus one recovery drill**. When you can prove data goes to neither the wrong person nor the wrong purpose, rights requests are not dropped, and residual risks have clear owners, you have fulfilled a Security Engineer’s core responsibility in *Privacy by Design*.
