# Separating Identifying Data From Business Data

A learning platform stores a `student_records` table containing `full_name`, `email`, `phone`, `date_of_birth`, `school`, `course_id`, `quiz_score`, `attendance`, `support_note`, and `learning_risk_score`. The analytics team wants to compute course completion rates, yet queries routinely export the entire table including contact details. The course recommendation engine copies emails into a feature store; support staff look up grades by name; a partner CSV export uses `email_hash` as its identifier key. If a single copy leaks, attackers can directly link identities with learning progress, grades, and behavior.

One architectural pattern is **separating identifying data** (*identity data*) from **business/domain data**, retaining only sufficient reference keys while placing access permissions and identity-linking flows behind a policy enforcement gate. This is a control for **curbing unnecessary linkage**, frequently serving as a building block of *pseudonymization* that supports purpose-based data minimization, sharing governance, retention management, and blast-radius reduction if one store leaks. **It does not inherently yield anonymous data**: wherever mapping tables, join keys, or sufficiently distinctive attributes remain to identify someone, the data can still constitute personal data.

This lesson belongs to the **Pseudonymization and Anonymization** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It situates data-separation engineering within privacy across the lifecycle: Privacy by Design, collection minimization, processing purpose, notice, consent and choice, subject rights, third-party governance, retention, deletion/destruction, impact assessments, and accountability. **Proper design is more than splitting tables**—it must guard **join keys, join permissions, derived copies, replicas, logs, backups, and queries capable of inferring identity**.

> **Core takeaway:** *Separate identifying attributes from business logic → minimize where both are visible simultaneously → gate joins by purpose and authority → test linkage/re-identification potential → sustain data subject rights and data lifecycles*. If engineers merely split into two tables while every service holds unrestricted `JOIN` privileges, the linkability-reduction goal fails.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **direct identifiers, indirect identifiers, sensitive attributes, business data, metadata, tokens, pseudonyms, and genuinely anonymous data**.
2. Explain why splitting tables or hashing emails **does not automatically** make data anonymous; understand re-identification via auxiliary data or join keys.
3. Architect **Identity Vault / Subject Registry / Domain Data Store / Linking Service** models scoped by purpose, tenant, and role.
4. Decide which services need direct identities and which need only **opaque, scoped subject references** or aggregate statistics.
5. Select reference keys avoiding email/phone as primary keys, avoiding easily linkable global IDs, and avoiding misattribution when one person uses multiple accounts/tenants.
6. Understand **tokenization, keyed HMAC, random mappings, encryption, and hashing**: scopes, reversibility, risks, and key/lookup governance.
7. Design dereferencing authorization, JOIN controls, query/export/BI/log boundaries, and processor access controls.
8. Build registration, academic ops, learner support, notifications, statistical analytics, certificates, and AI flows where **only services genuinely needing names/emails receive them**.
9. Handle DSARs, rectification/erasure/restriction requests, consent withdrawal, email changes, account merges/splits, multi-person records, and legal holds without losing required mappings.
10. Produce **dataflows, threat models, evidence/monitoring, retention schedules, and test suites** catching unauthorized re-linking.

## 2. Identifying Data, Business Data, and Linkability

| Category | Examples | Why It Matters |
| --- | --- | --- |
| Direct identifiers | Name, email, phone number, personal ID number, identifiable facial photos | Can identify or contact subjects directly in context |
| System identifiers | Account ID, SSO subject, cookie ID, device ID, IP, student ID | Can link to a person across systems or auxiliary data |
| Indirect identifiers | Institution combinations, rare classes, postal code, birth date, study hours | Can pinpoint someone when joined with external sources |
| Business data | Enrollments, submissions, scores, progress, certificates, support requests | Constitutes personal data when tied to or inferable back to a subject |
| Sensitive data | Health data, certain academic/profile categories protected by law | Requires contextual legal and risk inspection |
| Relational data | Learner–class, learner–guardian, group-project members | Joining can expose multiple individuals |
| Metadata | Logs, timestamps, edit histories, devices, access locations | May be distinctive enough to deduce identity |
| Inferred data | Dropout risk, predicted aptitude, behavioral segments | Does not become anonymous merely because a model generated it |
| Tokens / pseudonyms | Random UUIDs, HMAC codes, mapped IDs | Re-linkable via mapping tables, keys, or joins |
| Qualified aggregates / anonymous sets | Statistics unattributable to individuals under contextual assessment | Must verify group sizes, side info, and inference risk |

### 2.1. "Business Data" Does Not Mean "Non-Personal Data"

A record `score=96, course=AdvancedCryptography, date=2026-11-01` holds no email yet points to one learner if only one person took that course that term. **Classification depends on linkage paths and reasonable identifiability**, not column names or whether the immediate reader knows the name.

### 2.2. Separation Limits Simultaneous Exposure

The practical goal is ensuring **staff reading scores do not routinely see phone numbers**, and **email dispatchers lack full assignment histories**. Done well, it shrinks exposure surfaces and misuse risk—though policies, access controls, and privacy reviews remain mandatory.

## 3. Distinguishing Pseudonymization and Anonymization

**Pseudonymization** processes personal data so it cannot be attributed directly to a specific subject **without additional information**, provided that additional information is kept separately and protected by technical/organizational measures against unauthorized attribution. In GDPR, this appears in **Article 4(5)**.

**Anonymization** produces information no longer relating to an identified or identifiable natural person under applicable legal criteria. Per **GDPR Recital 26**, assess all means **reasonably likely to be used** by the controller or others to identify someone, including singling out; assessment considers context, technology, cost, time, and auxiliary data availability. No column-renaming trick guarantees anonymity everywhere.

| Criterion | Pseudonymized Data | Data Assessed as Anonymous |
| --- | --- | --- |
| Subject reference | Controlled tokens/linkage paths remain | No longer attributable under applicable criteria and real assessment |
| Identifiable with added keys? | Typically yes, if accessing mappings/keys | Cannot be deduced that way under the evaluated model |
| DSAR execution by ID | Possible via trusted linking service | Usually cannot isolate one individual if genuinely anonymous |
| Does GDPR apply? | **Remains personal data** while identifiable | Genuinely anonymous info under Recital 26 falls outside GDPR |
| Data-combination risk | High with shared tokens or rare attributes | Still requires disclosure/linkability checks rather than slogans |
| Example | Grade table using `subject_ref`, vault holding mappings | Aggregate report passing formal evaluation, incapable of inferring learners |

**Splitting into two databases linked by `learner_ref` is only part of pseudonymization when backed by real enforcement.** If analysts hold read access to both, or datasets hold rare identifying attribute combinations, never call it anonymous.

## 4. What Data Separation Does Not Solve Automatically

1. Anyone holding permissions in both stores can still join names with grades.
2. Global IDs still link one person's activities across tenants and products.
3. One HMAC key shared across partners lets parties join each other's datasets.
4. One-person cohorts still leak in tables lacking any ID column.
5. Names inside free text or submitted files remain after moving `full_name`.
6. Logs, event payloads, caches, search indexes, or backups may store profiles alongside grades.
7. Recipients holding public sources can deduce who owns which token.
8. Broad IAM misconfigurations grant one service access to both vault and domain DB.
9. Broken deletion workflows strand domain records after prematurely dropping mappings.
10. Separation never legitimizes new purposes or longer retention.
11. Encrypted ciphertexts remain personal data within key-access reach.
12. Repeated statistical queries leak individuals via **differencing attacks**.
13. Temporary joined exports undo source-level separation.
14. Random tokens alone do not eliminate inference or linkability risks.

**Data separation is a risk-reduction control** requiring access controls, contextual assessment, minimal logging, data minimization, testing, and lifecycle/rights execution.

## 5. Legal Grounding and Methodological Limits

### 5.1. Vietnam

**Personal Data Protection Law No. 91/2025/QH15** (effective **January 1, 2026**) and **Decree 356/2025/NĐ-CP** (effective **January 1, 2026**) are key texts when classifying personal data, subject rights, processing, and safeguards. **Article 14 of the Law** addresses **deletion, destruction, and de-identification of personal data** under specified scenarios/conditions; review all relevant clauses, implementing guidance, and sector regulations as they apply.

**Never infer** "we swapped names/IDs so it is no longer personal data and needs no processing basis." Whenever re-attribution or contextual inference remains possible, proper governance continues. Legal terminology and conditions for **de-identification** (*khử nhận dạng*) under Vietnamese law must be checked against authoritative texts—never blindly equated with every GDPR pseudonymization or anonymization technique.

Sector duties across **education, certificates, accounting records, cybersecurity, and children's data** alter what may be retained, disclosed, or deleted. Require activity-specific legal review rather than inventing universal timelines or exemptions.

### 5.2. GDPR Where Applicable

- **Article 4(1)** defines personal data; **Article 4(5)** defines pseudonymization.
- **Recital 26** guides assessing identifiability, separating anonymous info from personal data.
- **Article 5(1)(b)(c)(e)(f):** purpose limitation, data minimization, storage limitation, integrity and confidentiality; **Article 5(2)** accountability.
- **Articles 6 and 9:** lawfulness of processing, including special categories where applicable; separation does not waive these obligations.
- **Articles 13/14:** transparent information to data subjects under conditions.
- **Articles 15–22:** data subject rights and applicable conditions/exemptions.
- **Article 25:** data protection by design and by default.
- **Articles 28/32:** processor governance and risk-appropriate security, naming pseudonymization as one candidate measure.
- **Article 35:** data protection impact assessments where processing is likely to result in high risk per statutory criteria.

**Pseudonymization is neither an independent lawful basis nor an escape hatch from GDPR.** Anonymization must be assessed on outputs and usage context—never declared merely from encryption or vault separation.

### 5.3. Guidance and Technical Standards

ENISA publishes pseudonymization techniques and practices; NIST Privacy Framework offers risk-management structures; OWASP details authorization and cryptographic storage. These inform control design **yet never replace legal determinations** or contextual re-identification testing.

## 6. Before Splitting Tables: Build a Purpose-Driven Data Inventory

Separation starts by asking **which service genuinely needs which fields**.

| Business Flow | Information Needed to Flow | Information Typically **Not** Needed |
| --- | --- | --- |
| Sign-in | Credential/SSO identifier, account status, tenant | Quiz scores, support notes |
| Viewing own courses | Scoped subject ID, enrollment, course/permissions | Phone number, email at progress query tier |
| Grading | Submission ref, rubric, submission, identity if grader authorized | Marketing lists, payment tokens |
| Sending schedule-change emails | Permitted contact route, template/notification state | Full submissions and grading histories |
| Completion rate statistics | Aggregates/counts, qualifying cohorts | Name/email/ID number or direct IDs |
| Certificate verification | Certificate ref, issue/revoke events, authorized verification data | Marketing profile and debug events |
| Helpdesk | Contact info needed for case, representative authority | Full warehouse and ML features |
| Fraud / security | Purpose-fit signals, scoped refs | Arbitrary free text if unneeded |
| AI learning assistant | Approved minimal inputs/features | Default full contact + raw private notes |
| Partner sharing | Contracted/lawful dataset and schema | Entire identity vault |
| Rights-based erasure | Subject mapping/refs, scope, orders, and evidence | Exporting full contents to operators |
| Retention | Data class, triggers, policies, owners, resource refs | Retaining profile copies merely to prove expiry |

### 6.1. Adopt a "Need-to-Know" Rule

Never expose names/addresses to someone simply calculating `AVG(quiz_score)`. When business workflows genuinely need to contact a learner, call a **Contact Service enforcing runtime authorization** instead of handing callers the entire mapping table.

### 6.2. Separate Immediately Upon Collection

If an enrollment API ingests name/email alongside grades in one payload, a gateway or identity service can **route identifying fields into the vault** and forward only a controlled reference to domain services. Design transactions/outboxes, rollback handling, and log scrubbing—never assume batch ETL cleanup later secures raw intake safely.

## 7. Analyzing Dataflows and Trust Boundaries

```mermaid
flowchart TD
    U["Subject / Client"] --> GW["API Gateway / Policy Enforcement"]
    GW --> I["Identity Service: account, authentication"]
    GW --> D["Domain Service: enrollment, grades, progress"]
    I --> V[("Identity Vault: contact, direct identifiers")]
    I --> M[("Scoped Mapping Registry: protected references")]
    D --> B[("Business DB: learner_ref, enrollment, grades")]
    D --> EV["Purpose-scoped event stream"]
    EV --> AN["Analytics pipeline: minimized projections"]
    AN --> AG[("Aggregates / validated anonymous outputs when justified")]
    D --> N["Notification Orchestrator"]
    N --> CR["Contact Resolution Gate"]
    CR --> M
    CR --> V
    CR --> P["Approved email processor: minimal destination"]
    R["Privacy/Rights Service"] --> M
    R --> V
    R --> B
    R --> AN
    R --> P
```

**Arrows denote permissions as well as data flow**, never unrestricted default wiring. `Domain Service` knows `learner_ref` yet cannot directly query `Identity Vault`. Only `Contact Resolution Gate`, given a verified purpose, returns a minimal contact route.

### 7.1. Key Trust Boundaries

1. **Browser ↔ Gateway:** clients cannot self-assert authorization over `subject_ref`.
2. **Gateway ↔ Identity Service:** tokens verified; tenant and resource-level authorization exact.
3. **Identity Vault ↔ Domain DB:** distinct IAM/network/DB credentials; zero shared superuser.
4. **Domain ↔ Analytics:** strictly approved projections and purposes; never clone the vault.
5. **Notification ↔ Processor:** recipient scope, notification category, consent/rights, contracts.
6. **Internal logs ↔ Observability vendor:** logs can equally leak identifying fields.
7. **Backup/restore ↔ Production:** restores must never reopen revoked permissions or stale mappings.
8. **DSAR service ↔ All targets:** rights-lookup privileges never authorize bulk data exports.

## 8. Architectural Model: Identity Vault + Business Store

Physical vs. logical separation depends on scale and threat model, yet a baseline design uses four components:

| Component | What It Stores | Who Accesses It? |
| --- | --- | --- |
| **Identity Vault** | Names, contacts, verified identifiers, needed contact history | Identity/Support scoped by purpose, never broad grants |
| **Subject Mapping Registry** | Internal person ref ↔ tenant/purpose-scoped pseudonyms, versions | Authorized linking services and DSAR |
| **Business Store** | Enrollments, courses, grades, progress, certificate refs tagged `subject_ref` | Domain services per tenant/resource |
| **Resolution Gateway** | Stores no full profiles by default; checks purpose and returns minimal fields | Callers with verified identity, purpose, permissions, audit |

**Separate secrets, permissions, and networks**—not just table names. Even when vault and business DB share one server, enforce least privilege via schemas, DB roles, views, and APIs. Still, evaluate achieved isolation: a DBA holding dual-schema read rights or cluster-wide snapshots crosses that boundary.

### 8.1. When to Separate Physically?

- Independent processing teams create cross-access risks.
- Warehouses/AI ingest high volumes of business data without needing identities.
- Direct identifiers require distinct encryption keys and retention rules.
- Operations must block exports and backups bundling vault plus domain data.
- Multi-tenant workloads or independent processors raise mapping-leak stakes.

**Physical separation is not universally superior**: excessive cross-system sync jobs multiply copies and drift. Decide based on risk, permissions, operational maturity, and subject-rights support.

## 9. Refactoring Example: From "One Monolithic Table"

### 9.1. Initial Design

```sql
-- Example NOT recommended for most analytics/domain services.
CREATE TABLE app.student_records (
    tenant_id       TEXT,
    email           TEXT,
    full_name       TEXT,
    phone           TEXT,
    course_id       TEXT,
    quiz_score      NUMERIC,
    learning_stage  TEXT,
    risk_score      NUMERIC,
    updated_at      TIMESTAMPTZ
);
```

Flaws: `email` acts as join key, contact fields leak into score queries, analytics copies full rows, and IAM cannot easily isolate access. Shared family emails or email updates also corrupt identity mapping.

### 9.2. Separated Design

```sql
-- Illustrative model only; not a production-ready migration.
CREATE SCHEMA IF NOT EXISTS identity_private;
CREATE SCHEMA IF NOT EXISTS business;

CREATE TABLE identity_private.subjects (
    person_ref      UUID PRIMARY KEY,
    full_name       TEXT,
    contact_email   TEXT,
    contact_phone   TEXT,
    contact_version BIGINT NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL
);

CREATE TABLE identity_private.subject_scopes (
    tenant_ref          TEXT NOT NULL,
    person_ref          UUID NOT NULL
        REFERENCES identity_private.subjects(person_ref),
    purpose_ref         TEXT NOT NULL,
    scoped_subject_ref  UUID NOT NULL,
    mapping_version     BIGINT NOT NULL,
    PRIMARY KEY (tenant_ref, purpose_ref, scoped_subject_ref),
    UNIQUE (tenant_ref, person_ref, purpose_ref)
);

CREATE TABLE business.enrollments (
    enrollment_ref    UUID PRIMARY KEY,
    tenant_ref        TEXT NOT NULL,
    scoped_subject_ref UUID NOT NULL,
    course_ref        TEXT NOT NULL,
    enrolled_at       TIMESTAMPTZ NOT NULL,
    completed_at      TIMESTAMPTZ
);

CREATE TABLE business.assessments (
    assessment_ref    UUID PRIMARY KEY,
    tenant_ref        TEXT NOT NULL,
    scoped_subject_ref UUID NOT NULL,
    enrollment_ref    UUID NOT NULL,
    quiz_score        NUMERIC,
    evaluated_at      TIMESTAMPTZ
);
```

**Important note:** this example places **two schemas in the same DB**, so **physical isolation is not yet achieved** and anyone with DB-wide access reads both. Production needs DB roles, permissions, row-level isolation, authorized APIs, backup/export controls, and separate databases/clusters when risk warrants.

### 9.3. Foreign Keys Need Tenant/Purpose Scope

For simplicity, the snippet omitted cross-service foreign keys on `scoped_subject_ref`. In real systems, enforce **integrity and tenant-binding at write time** via contracts/registries. Use compound keys or tenant-scoped constraints inside shared DBs; never trust random UUIDs alone to block cross-tenant leaks. An `assessment_ref` must belong to an enrollment of the **same tenant and subject** to prevent misattributing scores.

## 10. Random IDs Do Not Equal Anonymity

A UUIDv4 or opaque token reduces identity guessing compared to emails, yet:

- Using the **same ID** across academics, health, marketing, and partners enables broad linkage.
- Exposing IDs in public URLs, logs, or analytics alongside readable mappings reveals people.
- Rare attributes (timestamps, locations, courses) allow inferring individuals without mappings.
- Multi-year persistent tokens enable longitudinal behavioral tracking.
- Sequential UUIDs or timestamp-embedded keys leak metadata.
- Resolution services ignoring purpose negate "opaque" isolation.
- IDs deterministically derivable from unkeyed emails fall to dictionary attacks.

**Random IDs reduce direct exposure—they never certify anonymization.** Govern mapping access, data joining, quasi-identifier inference, and ID duplication.

## 11. Tenant-Scoped, Purpose-Scoped, and Rotating Pseudonyms

| Generation Strategy | Pros | Trade-offs / Risks |
| --- | --- | --- |
| One global ID per person | Easy cross-system joins | Cross-tenant/cross-purpose linkability |
| Per-tenant ID | Isolates schools A and B | Hard to authorize legitimate unification; needs secure mapping |
| Per-purpose ID | Blocks joining marketing with grades | Complex domain flows; requires resolution gate |
| Per-term / per-session ID | Curbs long-term tracking | Hard to track retention/lifecycle lacking lineage |
| Random ID + vault | Unpredictable from contacts | Lookup scaling, backups, consistency management |
| Context-scoped deterministic HMAC | Controlled reproducibility when needed | Identical key/context enables linking; strict key custody |
| Plain email/phone hash | Easy to recompute | Vulnerable to dictionary attacks; not recommended alone |

### 11.1. Never Rotate Tokens in Ways That Corrupt Data Integrity

A learner changing emails or switching classes must not lose submissions from unmigrated `scoped_subject_ref` changes. Token rotation needs **mapping versions**, verified permission links, downstream synchronization, and tests confirming no cross-person merges. When historical linkage is unneeded, sever future linking conditionally—**never accidentally erase academic records under retention duties**.

### 11.2. Never Reuse Tokens Across Partners

Sending identical tokens to two ad or analytics partners allows them to correlate activities despite lacking names. Prefer **recipient-specific tokens** or aggregates where sufficient; for email processors needing real addresses, supply strictly minimal fields per instructions, never the vault.

## 12. Join Keys: Designing by Relationship and Context

Business data may need to connect learners with submissions **without needing names**. Keys should operate in tiers:

```text
Private person_ref          : known solely to Identity/Mapping Service.
Scoped subject_ref          : tenant + purpose + version context.
Business resource_ref       : enrollment, submission, assessment.
Export pseudonym            : dedicated to recipient + release purpose.
Anonymous aggregate output  : lacks subject_ref if passing assessment.
```

**Never let analysts grab `person_ref` to join every domain** merely for convenience. Tasks genuinely requiring multi-purpose joins (e.g., subject rights responses) must run through **specific purpose checks, approvals, policies, and audits**.

### 12.1. Minimal Data Contract

- `tenantRef` and `purposeRef` define scope, never supplied arbitrarily by clients.
- `scopedSubjectRef` holds no direct PII; issued by registry.
- `resourceRef` and `sourceVersion` preserve correctness.
- `dataClass` and `sensitivity` govern permissions and retention.
- `controllerRef`/role clarifies processing decision authority.
- `retentionRuleRef` and `rightsStateRef` drive lifecycle and DSARs.
- `sourceEventId`/watermarks prevent replays from recreating stale mappings.
- `recipientRef` isolates partner exports from internal tokens.

## 13. Logical, Physical, and Permission Separation Are Three Distinct Layers

**Logical separation:** schemas, tables, models, or API boundaries. **Physical separation:** distinct DBs/clusters/accounts/regions, keys, and backups. **Organizational separation:** teams, approvers, auditors, staff permissions, and contracts. Never assume one layer replaces the rest.

| Control | Benefit | Limitation |
| --- | --- | --- |
| Separate schemas | Organizes tables, simplifies role grants | Broad DBAs still access both |
| Dedicated DB users | Blocks unauthorized queries | Compromised apps expose service grants |
| API resolution gate | Checks purpose, minimization, audits | Endpoints returning full profiles remain risky |
| Network segmentation | Shrinks direct access paths | Does not replace row-level or tenant checks |
| Key separation | Limits blast radius of one leaked key | Plaintext still lingers in exports/logs |
| HSM / KMS | Manages keys and crypto access | Cannot verify lawful business purpose |
| Independent vault/cluster | Clear infrastructure boundary | Increases ops, sync, and backup overhead |
| DLP / egress policy | Curbs improper exports | Misses internal joins/inference |
| Query/result minimization | Exposes fewer fields | Does not replace source-store protection |
| Approvals & auditing | Accountability over joins | Audits containing PII need protection too |

### 13.1. A "Separated" Architecture That Fails

If an analyst holds account `reader_all` and runs:
```sql
SELECT * FROM identity_private.subjects s
JOIN identity_private.subject_scopes m ON m.person_ref = s.person_ref
JOIN business.assessments a ON a.scoped_subject_ref = m.scoped_subject_ref;
```

table splitting adds mere syntax. **Real barriers** are permissions, policies, approvals, result minimization, and denying join paths to unauthorized roles. Production queries must also filter `tenant_ref` and `purpose_ref`; the snippet above **lacks tenant predicates** and is unsafe for general users.

## 14. Minimal Design Principle: Identity Flows Through Checked Gates

When a service legitimately needs to display a learner's name, rather than joining tables everywhere, it invokes a scoped **ResolveSubjectContact** or **GetDisplayName** endpoint:

```mermaid
sequenceDiagram
    participant O as Authorized operator
    participant A as Domain Application
    participant G as Contact/Identity Resolution Gate
    participant P as Trusted Policy + IAM
    participant M as Scoped Mapping Registry
    participant V as Identity Vault
    O->>A: View profile within valid tenant
    A->>G: scopedRef + requested fields + purpose
    G->>P: AuthN/AuthZ tenant, purpose, resource, consent/rights
    alt Conditions not met
        P-->>G: Deny
        G-->>A: No identity disclosure
    else Conditions met
        P-->>G: Scoped allowance
        G->>M: Lookup mapping matching tenant/purpose/version
        G->>V: Fetch only permitted fields
        V-->>G: Minimal identity attributes
        G-->>A: Field-minimized response
    end
    G->>G: Minimal audit decision (no raw PII)
```

### 14.1. Conditions Checked at Call Time

1. Caller **is authenticated** with a trusted purpose ID, never arbitrary client values.
2. **Object/resource authorization:** caller holds rights over this learner/course/tenant.
3. **Allowed data fields:** display name may pass while phone/ID document stays blocked.
4. **Rights/consent state:** did any restriction or withdrawal just take effect?
5. **Recipient/destination:** internal UI vs. external vendor transfer?
6. **Rate/quota:** block bulk enumeration or inference probing.
7. **Evidence:** avoid copying names/emails into audits needlessly.
8. **Caching:** cache strictly scoped by permissions, TTL, and versions with invalidation.
9. **Break-glass:** emergency overrides need strict triggers, expiration, and post-review.
10. **Failure behavior:** if policy services fail, never "fail open" into full vault reads.

## 15. Enrollment and Grading Flows Without Repeating Identity

### 15.1. New Learner Enrollment

Suppose someone enrolls in a course at School A:

1. Client sends name/email to **Identity Intake** over protected channels with notice and processing checks.
2. Identity Service verifies identity proportionate to real need, avoiding excessive ID documents.
3. Vault stores contact details and creates a private `person_ref`.
4. Mapping Registry issues `scoped_subject_ref` for `tenant=A` and academic purpose.
5. Domain Service receives **only the scoped ref**, saving `enrollment_ref` and `course_ref`.
6. Analytics events carry strictly allowlisted fields, omitting emails.
7. Notification systems sending emails call the Resolution Gate authorizing purpose and recipient.
8. Upon account merges/splits or deletion, systems propagate via versions and lineage per scope.

### 15.2. Grading and Processing Submissions

Authorized graders may see display names **upon verified permissions**; AI graders and analytics pipelines rarely need names/emails. Store work under `submission_ref` and `scoped_subject_ref` with tenant-scoped `course_ref`. If essays self-disclose `"My name is Nguyen..."` or photos show IDs, **metadata separation does not remove embedded content PII**; assess per use case and apply contextual minimization/redaction.

### 15.3. Preserving Business Integrity

Separation must never break **referential integrity**: submissions must bind to same-tenant enrollments and rightful subjects; grade-edit and certificate histories remain traceable under authority. Separating data never prevents lawful operations—it makes **attaching names to grades a governed permission**.

## 16. Sending Email/SMS: Per-Task Identity Resolution

Academic notifications need the **final contact address**, not full domain histories or permanent mapping copies.

```mermaid
sequenceDiagram
    participant L as Learning Service
    participant N as Notification Orchestrator
    participant R as Rights & Purpose Policy
    participant I as Identity Resolution Gate
    participant V as Vault
    participant E as Approved Email Processor
    L->>N: Send schedule change: tenant, enrollmentRef, template
    N->>R: Verify purpose, role, recipient, consent as applicable
    alt Denied / withdrawn / restricted
        R-->>N: No send
    else Authorized
        R-->>N: Allow scoped notification
        N->>I: Resolve permitted route for scoped subject
        I->>V: Read only current email needed
        V-->>I: Address (no score/support details)
        I-->>N: Destination + short-lived routing context
        N->>E: Minimal address and template variables
        E-->>N: Dispatch outcome
    end
```

### 16.1. Preventing Leaks Through Templates

With template `"Your test score is 5"`, even if vendors see only `email + score`, recipients still link identity to grades. That constitutes **identified personal data processing and disclosure**, needing valid subject conditions and purpose—never call it pseudonymized simply because upstream used a token.

### 16.2. Stop Broadcasting Contact Tables to Every Consumer

A common pattern streams `UserRegistered {email, name, phone, grades...}` to every topic. Replace with **purpose- and field-separated events**, letting notification services resolve routes on demand. Balance latency and reliability using outboxes/queues rather than stuffing lingering emails into event streams merely to save one API call.

### 16.3. Sending to Guardians and Representatives

Messaging parents/guardians requires **verified relationships and authority**, never guessing from phone numbers seen in old tickets. Learners may have messages permissible for themselves yet restricted from representatives in certain contexts; verify per-case policy.

## 17. Support and Minimal Disclosure Workflows

Support agents need accurate verification to resolve tickets without accessing every sensitive record and grade.

### 17.1. Authorization Flow

- **Verification step:** prove requester rights over tenant and resource rather than relying solely on claimed emails.
- **Query step:** Support inspects ticket metadata via `ticket_ref`/`scoped_subject_ref`.
- **Resolution step:** if email/name is genuinely needed, call the approved gate for minimal fields.
- **Handling step:** share needed details solely with resolving teams without copying the full vault into tickets.
- **Closure step:** minimize uploaded ID photos/sensitive files once resolved per retention/rights.
- **Audit step:** record case ID, purpose, fieldset, and access outcomes without dumping full PII.

### 17.2. Free Text and Attachments

A support note `"Learner A has illness..."` can be sensitive data despite living in a business table. If ops wants ticket-quality analytics, apply **classification, minimization/redaction, and model restrictions**—swapping `learner_ref` for a UUID alone fails to sanitize unstructured text.

## 18. Data Subject Rights: Preserving Legitimate Data Discovery

If identity tables and grade tables sit fully apart, how can learners exercise access, rectification, or erasure rights? Sound designs let an **authorized DSAR/rights service** traverse scoped mappings without handing join tools to every analyst.

### 18.1. Orchestration Steps

1. Verify subject/representative identity, authority, and conditions; never leak mappings during failed verification.
2. Query Identity Vault to locate **`person_ref` and valid aliases**.
3. Mapping Registry returns scoped refs across authorized tenants/purposes.
4. Data maps/lineage locate records in domain DBs, search, analytics, AI, vendors, and backups.
5. Privacy Service determines **right type and scope**: access/rectification/restriction/erasure or consent withdrawal under conditions.
6. Execute per purpose; where statutory retention exceptions apply, record basis/expiry and restrict processing.
7. Reconcile targets carefully to avoid mixing other people's data into exports.
8. Reply transparently with accountable ownership and minimal evidence.

```mermaid
flowchart TD
    A["Verified DSAR identity + authority"] --> B["Vault: person_ref & current aliases"]
    B --> C["Protected mapping: tenant / purpose scoped refs"]
    C --> D["Data discovery in business systems and downstream"]
    D --> E{"Right, conditions and exceptions"}
    E -->|"Access/correction"| F["Prepare scoped response or correction"]
    E -->|"Erase/restrict"| G["Stop purpose / scoped deletion graph"]
    E -->|"Retain separate lawful subset"| H["Restrict minimum lawful record"]
    F --> I["Reconcile evidence and rights response"]
    G --> I
    H --> I
```

### 18.2. Losing Mappings Can Break Subject Rights

If `person_ref ↔ scoped_ref` is hastily deleted while raw domain records survive, organizations **can no longer find whose data is whose** to honor rights. Never use this as an excuse to retain mappings indefinitely: design **retention, permissions, mapping-reduction workflows, and evidence** matching residual obligations. For truly qualified anonymous data, locating individuals may no longer be possible—never promise DSARs by regenerating non-existent mappings.

### 18.3. Pseudonymization Does Not Erase Rights

Pseudonymized data remains potential personal data, so subject rights, security, data protection, and processor duties **still require assessment** under applicable law. **Never say "we lack names in this table so rights do not apply"** while reasonable linkage paths persist.

## 19. Email Changes, Identity Updates, Account Merges/Splits, and History

Users change emails, legally change names, switch schools, hold multiple accounts, or get merged erroneously. Using email as a primary key triggers **broken links or misattributed records**.

### 19.1. Email Changes Do Not Change the Subject

When emails change:

- Update contact records in the vault under verified authority and sources.
- Keep `person_ref` stable for the same subject; never spawn a new person per email change.
- Avoid creating duplicate business records needlessly.
- Review downstream consumers holding old emails: notification vendors, support, search, and logs.
- Handle old contact history **only if needed and permitted**; never retain prior emails forever by default.
- Stop emitting `email_hash(old)` to analytics after purpose expiry.

### 19.2. Wrong Merges Are Worse Than Duplicate Accounts

If two learners share a family email, a naive `"same email = same person"` rule leaks grades and sensitive records to the wrong person. Require **verified identifiers and identity-resolution confidence**, never relying on one mutable contact field. Support reversible merges via minimal version/event audits and cross-tenant collision tests.

### 19.3. Splits and Consent/Rights

Upon discovering wrongly merged accounts, split permissions, enrollments, tickets, and consent/rights histories accurately. A marketing deletion for A **must never wipe B's grades**. Mapping Registries need **auditable, versioned reassignment** rather than manual CSV edits.

## 20. Tokenization: Replacing Identifying Values With Controlled Tokens

Tokenization replaces sensitive fields with **tokens carrying no direct source content**, while mappings or detokenization mechanisms stay isolated. Tokens may be **random opaque identifiers** or controlled deterministic tokens. The aim is **minimizing how many systems hold raw identifiers**, not making columns look tidy.

### 20.1. Illustrative Flow

```text
Input: user contact details
    -> Privacy intake: allowed purpose, minimal validation
    -> Identity Vault: encrypted/protected contact record
    -> Token issuance: per-tenant / per-purpose scoped ref
    -> Domain services: only scoped ref + business fields
    -> Controlled resolution: purpose + authorization + rate + audit
```

### 20.2. Never Embed Secrets Inside Tokens

`base64(email:phone)` **is zero protection**, trivially decoded. Signed JWTs holding plaintext personal info in payloads remain unprotected too—signatures verify integrity rather than hiding contents. Tokens must never expose direct identifiers/secrets, enforcing scopes and anti-guessing/anti-linkage rules.

### 20.3. Random Tokens and Mapping Registries

- Generate via proper CSPRNG preventing collisions.
- Enforce mapping uniqueness by tenant/purpose and version.
- Restrict who/what reads or reverses mappings.
- Support revoking/expiring tokens per policy and retention.
- Never expose batch detokenization on public APIs.
- Protect mapping backups and restores on par with identity data.
- Rate-limit, audit, and block enumeration on tokenization services.
- Tokens linked to domain records still require retention and rights handling.

## 21. Context-Scoped HMAC Identifiers: Pros and Risks

In specific scenarios (e.g., authorized dedup within **one clear purpose**), deterministic pseudonyms can use **keyed HMAC** with **domain separation**. This is conditional, never the default choice everywhere.

```text
pseudonym = HMAC-SHA256(
    context_key,
    normalized_input + context_fields
)
context_fields = tenant + purpose + recipient + version
```

**Critical conditions:**

1. Secret HMAC key with high entropy, managed via KMS/HSM/secrets manager.
2. Encode context **unambiguously** via length-prefixed/canonical formats; avoid naive concatenation collisions.
3. Enforce strict email/phone normalization rules; avoid arbitrary stripping that merges distinct people.
4. Shared keys across parties create **linkability**; enforce real key derivation/domain separation.
5. HMAC outputs remain personal data while mappings or recomputation exist.
6. Key leaks expose low-entropy inputs like emails to dictionary attacks.
7. Plan rotation impacts on joins, DSARs, retention, and downstream copies.
8. When deterministic joins are unneeded, **random opaque refs** curb linkability more cleanly.
9. HMAC neither proves anonymization nor replaces authorization/lawful purpose.
10. Never embed secrets/keys in YAML, code, logs, or vendor payloads.

### 21.1. True Domain Separation

Do not concatenate `tenant+"|"+purpose+"|"+email` hoping delimiters never appear; use canonical typed/length-prefixed encoding, KDFs, or reviewed schemes. Scope/version changes need authorized migrations/lookups to prevent creating phantom "new people".

### 21.2. HMAC Still Produces Tracking IDs

Sending identical codes daily lets recipients build longitudinal activity profiles. **Hiding emails does not block event correlation via persistent tokens.** Evaluate purpose, retention, and stability needs before picking deterministic mode.

## 22. Hashing, Salting, Peppering, Encryption, and Anonymization: Never Equate Them

| Method | Key Trait | Risks / When Insufficient |
| --- | --- | --- |
| Unkeyed `SHA-256(email)` | Same input → same hash | Dictionary-probeable emails; cross-dataset linkage |
| Per-record random salt | Curbs direct duplicate matching | Salts are often public; neither anonymizes nor supports stable joins |
| Secret-keyed HMAC | Deterministic per key/context | Key exposure and token linkability; still pseudonymous |
| Random opaque ID + vault | Mapping kept separately; unpredictable | Vault leaks or join leaks still identify |
| Symmetric encryption | Recoverable plaintext via key | Ciphertext typically remains personal data while decryptable |
| Field-level encryption | Curbs DB/log field leaks when designed well | Apps/roles with decrypt grants still read plaintext |
| Format-preserving encryption | Preserves field format for compatibility | Pattern leakage and key governance need review |
| Generalization / suppression | Reduces attribute granularity | Deducible via side info/quasi-identifiers |
| Aggregation | Group metrics instead of rows | Small groups/repeated queries disclose |
| Differential privacy | Quantified statistical bounds under specific assumptions | Does not anonymize raw DBs; needs privacy budget management |

**Encryption at rest/in transit** defends against certain unauthorized access yet **never replaces purpose authorization**, nor makes data anonymous while keys exist. **Password hashing** solves credential verification—never apply password hashes and declare PII anonymous.

## 23. Requirements for a Secure Mapping Vault

### 23.1. Access Control

- Business services hold **zero read credentials** for the vault.
- Resolution Services return strictly **allowlisted fields** per purpose and resource.
- Analytics services lack bulk detokenization rights.
- Block cross-tenant lookups even when callers guess valid `scoped_subject_ref` values.
- Separate write/create/rotate/revoke permissions; issuing tokens differs from reading emails.
- Enforce break-glass policies with oversight and post-audits.
- Log access reason and outcome **without streaming full token mappings** to SIEMs.
- Alert on mass lookups, ID scanning, and anomalous timing/roles.
- Review IAM/network/DB grants periodically; avoid group-wide `SELECT *`.

### 23.2. Integrity and Consistency

- Atomic operations or sagas/outboxes binding account creation and enrollment.
- Database unique constraints on token/scope rather than relying purely on randomness odds.
- Mapping rows carry versions and states (`active/revoked/merged/split`).
- Validate matching `tenantRef`/`purposeRef` on every dereference.
- Reject client-supplied cross-tenant mappings.
- Handle orphan records and unresolved references via safe queues.
- Test rollback failures: vault succeeds while business DB fails, and vice versa.
- Keep full mappings out of backups, replicas, support exports, and diagnostic logs.
- Back up strictly for valid recovery obligations; enforce restore runbooks restoring latest rights.

### 23.3. Restrict Reverse Lookups Too

Restrict both **token → identity** and **`email → all tokens`**, as the latter reveals which schools, classes, or campaigns someone joined. Reverse lookup APIs must verify authority and return **strictly authorized scopes**, blocking presence-check oracles for outsiders.

## 24. Defending Against API Inference and Repeated Queries

Even without direct identifiers, APIs leak via **membership inference** or **attribute inference**:

- Calling `GET /students/{token}/grades` with a known token.
- API confirms "email exists" and leaks school rosters.
- Two `COUNT(students)` queries with slightly varied filters deduce one person's grade.
- Single-learner cohorts turn `AVG(score)` into that exact person's score.
- Search autocomplete suggests names from records bearing `scoped_ref`.
- "Anonymized" dashboards permit drilling down to individual learners.
- Resolution endpoints return distinct errors for existing vs. absent tokens, forming an oracle.

### 24.1. Risk-Based Mitigations

1. Enforce object/tenant/purpose authorization on every read/write path, including cache hits.
2. Rate-limit, throttle, and monitor token-resolution APIs.
3. Vet group aggregates and apply **suppression** where risky.
4. Bound query/cross-filter counts per use case to prevent differencing.
5. Enforce SQL/BI row/column-level security rather than UI column hiding.
6. Audit auxiliary datasets recipients could possess.
7. Return uniform errors wherever existence confirmation is sensitive.
8. Never use public `hashed_user_id` values as authorization bearer secrets.
9. Scope tokens by recipient or batch when reducing linkability.
10. Privacy-review search/autocomplete features for person leakage.

## 25. Analytics: Pseudonymization Fails If People Remain Inferable

Academic teams want "exam difficulty per course" without needing names. Design dataflows cleanly:

```text
Operational learning DB: course + scoped user + assessment
    ↓ authorized projection/minimization
Analytics staging: event + course + bounded scoped pseudonym (if needed)
    ↓ aggregate with privacy checks
Dashboard: sufficiently safe grouped result (no direct identity)
    ↓ analyst
No routine access to Identity Vault or cross-purpose mapping
```

### 25.1. Check Identity Needs at Every Step

| Analytical Purpose | Subject Token Needed? | Suggested Approach |
| --- | --- | --- |
| Course visit counts | Not necessarily | Aggregate at source |
| Course completion rate | May need distinct counts | Count on scoped refs; export aggregates only |
| Per-learner intervention progress | Yes, if genuinely needed and lawful | Purpose-scoped IDs; resource-level support access |
| Lesson effectiveness metrics | Usually no names | Aggregate and inspect small groups |
| Inter-school cohort comparison | Usually no identity joins | Scoped summary statistics |
| Individual predictive ML training | May need linked features | Privacy/legal review; tight dataflows and retention |
| Partner reports | Depends on permissions and terms | Recipient-specific exports or aggregates |

### 25.2. Never Ignore Quasi-Identifiers

If one cohort holds a sole learner taking a rare subject at a specific hour, dropping names leaves linkage intact. Evaluate **singling out, linkability, inference**, recipient side info, and overlapping queries. Techniques like k-anonymity, l-diversity, t-closeness, or differential privacy assist specific problems when assumptions hold, yet none universally proves **every dataset** completely anonymous.

### 25.3. Never Copy Raw Tables "For Convenience"

Pipelines from `business.enrollments` to BI must never default to `SELECT *`. Enforce **allowlists + purpose tags + schema versions**, rejecting newly added source contact columns. Test that identifying details never slip through notebooks, vendor observability, or dashboard CSVs.

## 26. AI, Embeddings, Vector Indexes, and Inference Models

AI pipelines multiply copies: prompts, completions, embeddings, feature stores, training sets, checkpoints, eval logs, and vendor traces. Separating emails from business DBs **cannot prevent re-identification** when essays, timestamps, courses, or prompts carry identifying details.

### 26.1. Questions to Answer

- Does the model truly need **subject-level linking**, or can it train on aggregates?
- Can features remain while dropping emails/names/addresses from training sets?
- Do prompts genuinely need full raw support tickets?
- Do vector embeddings retain `document_ref` links back to sources?
- Do contracts and laws permit AI vendors to retain logs or train on inputs?
- Upon rights requests, can lineage locate all linked **embeddings/features/model artifacts**?
- Are memorization and leakage tested proportional to risk?
- Do copies lurk in notebooks, experiments, and checkpoints?
- Are deletion, restriction, and training-exclusion feasible and transparent?
- Is a new model allowed to reuse data collected for an earlier purpose?

### 26.2. Pseudonyms Do Not Eliminate Model Risk

Training sets using `learner_ref=randomUUID` while keeping essays naming the student, class, and address remain identifiable. Models memorize inputs, vector indexes retrieve source chunks, and stable tokens track across batches. **Never claim "the AI completely forgot"** after a dataset delete command lacking verified technical grounds.

### 26.3. Separate Resolution From Model Serving

For personalized support predictions: model serving scores scoped refs; authorized action services (e.g., assigned course advisors) resolve names for the **exact target** after checking purpose/permissions. Never pass the Identity Vault to models for "display convenience" when domain services can decide first and resolve minimal names afterward.

## 27. Sharing and Partners: Severing Linkage by Recipient

When sharing with processors or independent partners, define **roles, purposes, conditions, scope, retention, and combination capability**. Nameless tokens still act as trackers if partners use them persistently or gain mappings later.

| Context | How to Curb Linkage | What to Check |
| --- | --- | --- |
| Email processor | Only email route and needed notification vars | Role, instructions, never copy full grades |
| LMS subprocessor | Tenant-scoped refs and needed data classes | Contract, permissions, subprocessor chain |
| Certificate partner | Datasets/identifiers per verification conditions | Independent controller vs. processor, subject rights |
| Analytics vendor | Aggregates or recipient-scoped tokens | Linkability, consent/notice/basis |
| AI API | Minimized/de-identified prompts | Logs/training/usage rights and deletion |
| Marketing partner | Purpose-specific IDs and preference guards | Never reuse academic tokens |
| Public report | Independently assessed aggregates | Quasi-identifiers and small groups |
| Cloud backup | Permissioned keys/mappings, lifecycle | Restores preserve current rights and deletions |

### 27.1. Never Merge Partner Rights With Internal Permissions

An email processor acting under instructions may receive **permitted recipients' emails**, never permission to enrich its own marketing dataset. Independent controllers carry distinct duties—never apply processor rules mechanically. Pseudonymization never replaces contracts, transparency, or cross-border transfer checks.

### 27.2. Anti-Correlation Across Two Partners

If Partners A and B both receive unkeyed `hashed_email`, they can cross-reference datasets. Distinct public salts do not defeat dictionary probing. Use **per-recipient/per-purpose tokens** with mappings kept in trust zones, or share aggregates when row-level data is unneeded. Test whether timestamps, rare classes, and remaining fields still let them rejoin records.

## 28. Retention, Deletion, and Recovery After Separation

**Splitting data does not erase lifecycle duties**; define purpose/data-class retention across vaults, mappings, and domain stores.

### 28.1. Example Matrix

| Store | Data | Retention / End Action Needed |
| --- | --- | --- |
| Identity Vault | Contacts, direct IDs, aliases | Per purpose/basis; never retain "just in case" for unrelated uses |
| Mapping Registry | `person_ref ↔ scoped tokens`, versions | Minimal retention while active duties/rights need linkage; dispose after |
| Business DB | Enrollments, grades, certificates | Per contract, academic rules, and sector law |
| Notification routing cache | Short-lived contact routes | TTL/invalidate and block serving upon rights shifts |
| BI staging | Pseudonymous events | Purpose, source timestamps, raw-data expiration |
| AI / feature / vector stores | Derived features and references | Classify linkability and purge at purpose end |
| DSAR ledger | Resource refs, decision evidence | Dedicated retention/owner; never duplicate full profiles |
| Processor / subprocessor | Service-delivery copies | DPA/role, return/delete, and evidence |
| Backups | Vault/domain snapshots/keys | Rotation, tight permissions, and rights-aware restores |
| Temp exports | Joined files for approved tasks | Short policy TTL; purge temporary copies |

### 28.2. Deleting Mappings Before Domain Data Breaks Processing

Dropping join keys prematurely leaves `scoped_ref` rows potentially identifiable **via side inference** or external sources while governance loses the ability to locate them for DSARs/corrections. **Sequence rights execution and copy deletion intentionally**—never cite "lost mappings" as proof of anonymity.

### 28.3. Never Keep Mappings Forever Just for DSARs

Tie retention to **ongoing purposes**, erasure triggers, and minimal evidence. Once domain data is properly handled and unneeded mappings carry zero obligations, schedule disposal. Where valid certificates still require identity binding for verification or rights, retain strictly the needed mapping and minimal fields under tight access—never full marketing histories.

### 28.4. Backups and Restores

Old backups preserve vault/mappings predating recent rights decisions. Restoring into authorized environments requires:

1. Isolated restoration with serving disabled.
2. Replaying consent, correction, erasure, and restriction updates newer than the snapshot.
3. Verifying mapping versions without reissuing revoked tokens.
4. Re-aligning scoped refs between vault and domain.
5. Rebuilding caches/indexes under current-state policies.
6. Confirming restricted data cannot be queried.
7. Recording evidence prior to reopening legitimate traffic.

**A technically clean restore that resurrects revoked identity links is a privacy failure.**

## 29. Threat Model: Which Risks Does Identity Separation Defend Against?

Architectures cannot be judged by table counts alone. Model **actors, objectives, auxiliary data, access paths, and harms**.

### 29.1. Actors and Capabilities

| Actor | Potential Permissions / Capabilities | Risks to Prevent |
| --- | --- | --- |
| Internal analyst | Warehouse queries, CSV downloads | Out-of-purpose joins, re-identification |
| Support agent | Case lookups, names, emails | Bulk browsing / accessing unassigned resources |
| Ops engineer / DBA | DB, snapshot, log access | Bypassing API gates, dumping full mappings |
| Compromised app | Service credentials | Bulk vault or token reads |
| Vendor processor | Receives contracted data | Retaining/joining data and sharing outside instructions |
| Independent controller | Holds separate auxiliary datasets | Joining tokens or quasi-identifiers |
| Outsider | Public data or domain dumps | Dictionary/presence probing and linkability |
| Token holder | Sees IDs/URLs/bearers in logs | IDOR and broken authorization |
| Malicious API client | Repeated aggregate/filter queries | Differencing and enumeration |
| Careless developer | Adds email/fields to events/logs | Shadow identifying copies outside inventory |
| Replay / restore job | Replays old data versions | Resurrecting mappings, consent, or profiles |
| QA / testing team | Exports real data to dev | Leaks during validation |

### 29.2. Four Key Attack Patterns

**(a) Direct reversal:** stealing `person_ref ↔ scoped_ref` tables or HMAC secrets to invert tokens.

**(b) Linkability:** two nameless datasets share persistent tokens; attackers match learners' grades with marketing behavior.

**(c) Singling out / inference:** rare course + login time + school combinations identify someone via public calendars.

**(d) Function creep:** data separated for academic support gets exported/joined for ads or unauthorized model training.

Each demands **distinct defenses**. Separating mappings curbs direct reversal without stopping linkability/inference. Per-purpose tokens curb linkability without stopping an analyst permitted to resolve every token out of scope.

### 29.3. Simple Attack Tree

```mermaid
flowchart TD
    A["Goal: bind scores/behavior to a person"] --> B["Grab mappings directly"]
    A --> C["Grab keys / recompute tokens"]
    A --> D["Join auxiliary data"]
    A --> E["Exploit lookup API / query oracle"]
    A --> F["Grab pre-joined exports/logs/backups"]
    B --> B1["Over-broad DB or vault API access"]
    C --> C1["HMAC key leak / shared context"]
    D --> D1["Tiny cohorts, timestamps, rare attributes"]
    E --> E1["IDOR, enumeration, differencing"]
    F --> F1["ETL SELECT *, debug logs, vendor snapshots"]
```

### 29.4. Threat Models Must Stay Current

Whenever adding consumers, partners, dashboards, AI features, regions, rotating keys, altering resolution paths, or revising data contracts, check **whether new join paths opened**. Day-one separation fails three months later if notebooks gain grants to both vault and scores.

## 30. Impact Assessment, Re-identification Risk, and Metrics

### 30.1. Pre-Deployment Assessment Plan

1. Document **processing purpose**, controller/processor roles, data, and subject groups.
2. Identify direct/quasi-identifiers and accessible auxiliary sources.
3. Model realistic attackers: capabilities, resources, contexts, public sources.
4. Enumerate **join paths**: APIs, SQL, logs, CSVs, indexes, keys, recipients, backups.
5. Measure actual risk reduction from splitting/tokenization rather than relying on assertions.
6. Test **singling out, linkability, and inference** on safe samples without leaking real data.
7. Validate cross-tenant and cross-purpose authorization.
8. Inspect children's/sensitive data, third-party data, and small cohorts.
9. Set retention across vault/mapping/domain/derived/backups.
10. Audit rights, consent, notices, and DSAR readiness.
11. Implement monitoring, reviews, incident response, and change controls.
12. Run DPIAs where statutory triggers apply; never skip assessments merely because pseudonyms are used.

### 30.2. Illustrative Risk Matrix

| Scenario | Relative Threat Level | Required Controls |
| --- | --- | --- |
| Names/emails and scores in public dataset | Very high | Block export, lock down access, split sources |
| Domain DB with random tokens, isolated mapping vault, strict IAM | Curbs direct risk | Check attribute inference, backups, logs |
| Single HMAC key reused across all partners | High linkability | Domain separation, per-recipient tokens |
| Single-learner cohort aggregate | Inference risk without tokens | Suppression/statistical safeguards |
| Raw embeddings carrying document IDs | Linkage path back to individuals | Feature/vector lineage and rights |
| Analysts see only assessed aggregates | Lower in assessed context | Periodic side-info and query-control reviews |
| Backup bundling vault and business DB leaks | Breaks separation at backup tier | Key/IAM/backup separation, lifecycle |
| DSAR mappings deleted early | Breaks rights execution on lingering data | Ordered retention/lifecycle |

Never state fabricated numbers like "90% risk reduction" lacking measurement. Metrics **never prove anonymization**; document assumptions, dataflows, and attacker capabilities.

### 30.3. Operational KPIs

| KPI | Observed Value | Misinterpretation Risk |
| --- | --- | --- |
| % domain datasets free of direct IDs | Reduced contact duplication | PII may linger in free text, metadata |
| % resolution calls with purpose/resource approval | Authorization enforcement | Over-broad approved grants remain dangerous |
| Field allowlist violation rate | Detects contract drift | Misses inference risks |
| Roles reading both vault and domain | Trust boundary breadth | DBAs/backups hold bypasses |
| Recipients sharing common tokens | External linkability | Do not count emails alone |
| Anomalous resolution queries | Enumeration/mass lookups | Not automatic proof of malice |
| DSARs missing scoped refs | Identity lineage quality | False merges are equally dangerous |
| Datasets marked "anonymous" unassessed | Classification gaps | Never fix solely by relabeling |
| Vendor/BI exports leaking allowlist-violating PII | Egress risk | Quasi-IDs may still leak |
| % backup restores replaying current rights | Recovery safety | Does not prove anonymity |
| Policies/keys overdue for review | Stale controls | Rotating keys fails to purge past exports |
| Break-glass grants post-audited | Exception governance | Prevent break-glass becoming routine |

**Never optimize KPIs by slapping "anonymous" onto tokenized datasets.** Real control effectiveness means fewer join paths, narrower privileges, and preserved rights execution.

## 31. Illustrative YAML: Identity and Business Data Separation Policy

```yaml
policyId: split-identity-business-data-v1
status: example_not_approved
module: SECURITY_DATA_PROTECTION_PRIVACY
owner:
  privacyLegal: privacy-governance
  data: learning-data-owner
  identity: identity-team
  security: security-team
scope:
  controllerRef: training-platform-demo
  tenantMode: strict_tenant_scoping
  dataClasses:
    identityVault: [name, email, phone, verified_contact]
    business: [enrollment, submission, score, progress]
    indirect: [ip, access_time, cohort, location]
  sensitiveFreeTextReviewRequired: true
purposeRules:
  - purposeId: course_delivery
    domainData: [enrollment, submission, score, progress]
    identityResolution:
      allowedTo: [authorized_course_facilitator]
      fields: [display_name]
      requiresResourceAuthorization: true
  - purposeId: course_notifications
    domainData: [enrollment_ref, notification_type]
    identityResolution:
      allowedTo: [notification_orchestrator]
      fields: [verified_email]
      requiresCurrentRightsCheck: true
  - purposeId: course_analytics
    domainData: [course_ref, completion_state]
    identityResolution:
      allowedTo: []
      fields: []
      aggregateRiskReviewRequired: true
  - purposeId: subject_rights
    domainData: [resource_refs, decision_states]
    identityResolution:
      allowedTo: [verified_privacy_case_service]
      fields: [scoped_subject_links]
      requiresVerifiedCase: true
pseudonymization:
  mode: random_opaque_scoped_references
  scopeDimensions: [tenant_ref, purpose_ref]
  internalMappingRegistry: protected_subject_mapping
  exposePersonRefToDomainServices: false
  exposeMappingToAnalytics: false
  recipientSpecificRefs: true
  tokenRotationRequiresLineageReconciliation: true
identityVault:
  systemRef: protected_identity_vault
  networkBoundary: dedicated_private_access
  readPolicy: explicit_field_and_resource_authorization
  denyMassDetokenization: true
  plaintextInApplicationLogs: forbidden
  secretInSourceOrEventPayload: forbidden
businessStore:
  systemRef: purpose_scoped_business_db
  domainServicesCannotReadVaultDirectly: true
  useTenantAndPurposePolicyAtRead: true
  freeTextAndAttachmentsMayContainPII: true
apiResolution:
  currentPolicyCheck: mandatory
  defaultDecision: deny
  responseFieldAllowlistRequired: true
  rateLimitsAndAnomalyDetection: true
  audit: minimal_case_purpose_fieldset_and_outcome
analytics:
  rawIdentityExport: forbidden_by_default
  allowlistedProjectionOnly: true
  smallGroupSuppressionPolicyRef: PENDING_REVIEW
  anonymizationClaimRequiresAssessment: true
lifecycle:
  retentionScheduleRef: PENDING_REVIEW
  rightsAndConsentLedgerRef: trusted_privacy_decisions
  propagationDestinations: [business, search, cache, analytics, processors, backups]
  restoreRequiresRightsReplay: true
governance:
  legalAssessmentRef: PENDING
  threatModelRef: PENDING
  dpaAndRecipientsReviewRef: PENDING
  nextReviewAt: "2027-03-01"
  approvals:
    privacy: pending
    identity: pending
    security: pending
```

**Unapproved training sample.** Never manually flip `status: example_not_approved` and `PENDING` refs into live configs. Policies require authoritative server-side registries and decisions—never let clients pass `purposeId` or `role=privacy_case_service` to escalate data access. Review dates are illustrative, not legal deadlines.

## 32. SQL: Schema Permissions and Tenant-Scoped Data

PostgreSQL-style examples demonstrating **how to narrow JOIN surfaces**. Never execute directly in production; design and test exact roles, grants, RLS, user mappings, and privilege inheritance separately.

### 32.1. Restricting Direct Vault Reads

```sql
-- Illustrative only; actual enforcement depends on concrete role setup.
REVOKE ALL ON SCHEMA identity_private FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA identity_private FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA identity_private FROM domain_app;
REVOKE ALL ON ALL TABLES IN SCHEMA identity_private FROM analyst_role;

-- Only trusted resolution roles gain access to exact tables.
GRANT USAGE ON SCHEMA identity_private TO identity_resolution_service;
GRANT SELECT ON identity_private.subjects
  TO identity_resolution_service;
GRANT SELECT ON identity_private.subject_scopes
  TO identity_resolution_service;

-- Domain application reads business tables under narrowed grants.
GRANT USAGE ON SCHEMA business TO domain_app;
GRANT SELECT ON business.enrollments TO domain_app;
GRANT SELECT ON business.assessments TO domain_app;
```

**Critical limitation:** `GRANT SELECT` above **is neither object-level nor field-level authorization** and cannot stop `identity_resolution_service` from bulk-querying. Production systems need **controlled stored procedures/views/APIs, column-level grants, row-level security, and active-purpose checks**, restricting raw vault reads strictly to trusted backends. Also audit table owners, superusers, and background jobs.

### 32.2. Tenant Isolation for Business Data

```sql
-- PostgreSQL RLS example; requires tenant_ref on tables.
ALTER TABLE business.enrollments ENABLE ROW LEVEL SECURITY;
ALTER TABLE business.enrollments FORCE ROW LEVEL SECURITY;

CREATE POLICY enrollments_tenant_read
ON business.enrollments
FOR SELECT TO domain_app
USING (
    tenant_ref = current_setting('app.current_tenant_ref', true)
);

ALTER TABLE business.assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE business.assessments FORCE ROW LEVEL SECURITY;

CREATE POLICY assessments_tenant_read
ON business.assessments
FOR SELECT TO domain_app
USING (
    tenant_ref = current_setting('app.current_tenant_ref', true)
);
```

**Security warning:** session variable `app.current_tenant_ref` here **is not intrinsically trustworthy**; if roles can arbitrarily execute `SET`, they bypass tenant filters. Production requires session contexts pinned by trusted middleware/role-bound models, connection pool isolation, policy audits, and avoiding `BYPASSRLS` roles. RLS is **one layer**—backend resource and purpose checks remain mandatory.

### 32.3. Minimal Analytics Query

```sql
-- Execute strictly on sources authorized for analytics purpose.
-- Needs no vault join; returns zero individual-level records.
SELECT
    tenant_ref,
    course_ref,
    COUNT(*) AS enrollment_count,
    SUM(CASE WHEN completed_at IS NOT NULL THEN 1 ELSE 0 END)
        AS completed_count
FROM business.enrollments
WHERE tenant_ref = :authorized_tenant_ref
GROUP BY tenant_ref, course_ref;
```

This query **does not prove outputs safe to publish**: a one-person course or auxiliary datasets still allow inference. Enforce **disclosure/size/rule checks prior to display or sharing**, and never equate RLS with anonymity checks.

## 33. TypeScript: Authorizing Identity Resolution

This code illustrates a **decision gate** consuming backend-trusted inputs prior to touching the vault. It performs no DB queries, cryptographic tokenization, or legal validation, and is insufficient for direct production deployment.

```ts
type IdentityField = "display_name" | "verified_email" | "phone";
type ResolutionPurpose =
  | "course_delivery"
  | "course_notifications"
  | "subject_rights";

type VerifiedPrincipal = {
  authenticated: boolean;
  principalRef: string;
  tenantRef: string;
  allowedPurposeIds: readonly ResolutionPurpose[];
  allowedResourceRefs: readonly string[];
  allowedIdentityFields: readonly IdentityField[];
};

type TrustedPrivacyState = {
  scopedSubjectRef: string;
  tenantRef: string;
  purposeId: ResolutionPurpose;
  mappingVersion: number;
  processingAllowed: boolean;
  resourceRef: string;
  policyVersion: number;
};

type IdentityResolveRequest = {
  tenantRef: string;
  resourceRef: string;
  scopedSubjectRef: string;
  purposeId: ResolutionPurpose;
  requestedFields: readonly IdentityField[];
};

type ResolutionDecision =
  | { allow: false; reason: string }
  | {
      allow: true;
      scopedSubjectRef: string;
      fields: readonly IdentityField[];
      policyVersion: number;
      mappingVersion: number;
    };

function authorizeIdentityResolution(
  principal: VerifiedPrincipal,
  state: TrustedPrivacyState,
  request: IdentityResolveRequest,
): ResolutionDecision {
  if (
    !principal.authenticated ||
    !principal.principalRef ||
    !state.processingAllowed ||
    !Number.isSafeInteger(state.policyVersion) ||
    state.policyVersion <= 0 ||
    !Number.isSafeInteger(state.mappingVersion) ||
    state.mappingVersion <= 0
  ) {
    return { allow: false, reason: "principal_or_policy_inactive" };
  }

  if (
    !request.tenantRef ||
    !request.resourceRef ||
    !request.scopedSubjectRef ||
    request.tenantRef !== principal.tenantRef ||
    request.tenantRef !== state.tenantRef ||
    request.resourceRef !== state.resourceRef ||
    request.scopedSubjectRef !== state.scopedSubjectRef
  ) {
    return { allow: false, reason: "scope_mismatch" };
  }

  if (
    request.purposeId !== state.purposeId ||
    !principal.allowedPurposeIds.includes(request.purposeId)
  ) {
    return { allow: false, reason: "purpose_not_authorized" };
  }

  if (!principal.allowedResourceRefs.includes(request.resourceRef)) {
    return { allow: false, reason: "resource_not_authorized" };
  }

  if (
    request.requestedFields.length === 0 ||
    new Set(request.requestedFields).size !== request.requestedFields.length ||
    request.requestedFields.some(
      (field) => !principal.allowedIdentityFields.includes(field),
    )
  ) {
    return { allow: false, reason: "fields_not_authorized" };
  }

  // Additional policy prevents callers from asking for surplus fields
  // even if a principal has multiple roles elsewhere.
  const fieldPolicy: Readonly<Record<ResolutionPurpose, readonly IdentityField[]>> = {
    course_delivery: ["display_name"],
    course_notifications: ["verified_email"],
    subject_rights: ["display_name", "verified_email", "phone"],
  };

  if (request.requestedFields.some(
    (field) => !fieldPolicy[request.purposeId].includes(field),
  )) {
    return { allow: false, reason: "purpose_field_violation" };
  }

  return {
    allow: true,
    scopedSubjectRef: request.scopedSubjectRef,
    fields: [...request.requestedFields],
    policyVersion: state.policyVersion,
    mappingVersion: state.mappingVersion,
  };
}
```

### 33.1. Inputs Must Come From Trusted Sources

- `VerifiedPrincipal` must originate from **server-side authenticated sessions/IAM** carrying real tenants and permissions, never client JSON.
- `TrustedPrivacyState` must read from a **current versioned registry** covering rights/consent/retention limits, never letting clients pass `processingAllowed=true`.
- `allowedResourceRefs` here is an explicit verified list; production should query true **resource-level authorization** (without loading millions of refs into memory).
- `subject_rights` is sensitive: require **verified case/identity authority** beyond holding a string role; this sample lacks a full case-authorization contract.
- `fieldPolicy` must come from reviewed, versioned configs unmodifiable by callers.
- Even after approval, vault lookups must re-check mapping version, tenant, purpose, and IAM to prevent TOCTOU races.
- Returned fields must not be freely cached/forwarded/logged; apply TTLs, purpose/recipient bindings, minimization, and auditing.
- Token-resolving services must never bulk-export all identity CSVs.
- Never accept a guessable token in place of caller authentication.
- Legal/emergency overrides need dedicated workflows with approvals and post-audits—never hide them behind an `isAdmin` boolean.

### 33.2. Check Ordering and Outage Handling

If the Rights Service times out, never default to allow; return unavailable or follow an independently assessed fallback aligned with risk and operations. Never "fall back" to direct vault queries from domain services. If mappings are absent, never guess people by near-matching emails. **Fail-closed on identity disclosure** is generally the safest default.

## 34. Illustrative Vitest: Denying Out-of-Scope Identity Resolution

These are **illustrative unit tests** using synthetic data; not executed against this repository.

```ts
import { describe, expect, it } from "vitest";

const principal: VerifiedPrincipal = {
  authenticated: true,
  principalRef: "instructor-demo",
  tenantRef: "school-A",
  allowedPurposeIds: ["course_delivery"],
  allowedResourceRefs: ["enrollment-A1"],
  allowedIdentityFields: ["display_name"],
};

const state: TrustedPrivacyState = {
  scopedSubjectRef: "opaque-A1",
  tenantRef: "school-A",
  purposeId: "course_delivery",
  mappingVersion: 8,
  processingAllowed: true,
  resourceRef: "enrollment-A1",
  policyVersion: 3,
};

const request: IdentityResolveRequest = {
  tenantRef: "school-A",
  resourceRef: "enrollment-A1",
  scopedSubjectRef: "opaque-A1",
  purposeId: "course_delivery",
  requestedFields: ["display_name"],
};

describe("purpose-scoped identity resolution gate", () => {
  it("allows only needed fields for an authorized course", () => {
    expect(authorizeIdentityResolution(principal, state, request))
      .toEqual({
        allow: true,
        scopedSubjectRef: "opaque-A1",
        fields: ["display_name"],
        policyVersion: 3,
        mappingVersion: 8,
      });
  });

  it("rejects another tenant even with the same token", () => {
    expect(authorizeIdentityResolution(
      principal, state, { ...request, tenantRef: "school-B" },
    )).toEqual({ allow: false, reason: "scope_mismatch" });
  });

  it("rejects another subject or resource", () => {
    expect(authorizeIdentityResolution(
      principal, state, { ...request, scopedSubjectRef: "opaque-other" },
    )).toMatchObject({ allow: false });
    expect(authorizeIdentityResolution(
      principal, state, { ...request, resourceRef: "enrollment-A2" },
    )).toMatchObject({ allow: false });
  });

  it("rejects a purpose not authorized by the principal", () => {
    expect(authorizeIdentityResolution(
      principal,
      { ...state, purposeId: "course_notifications" },
      { ...request, purposeId: "course_notifications" },
    )).toEqual({ allow: false, reason: "purpose_not_authorized" });
  });

  it("rejects extra phone/email fields even for valid course access", () => {
    expect(authorizeIdentityResolution(
      principal, state, { ...request, requestedFields: ["display_name", "phone"] },
    )).toMatchObject({ allow: false });
  });

  it("rejects duplicate or empty field lists", () => {
    expect(authorizeIdentityResolution(
      principal, state, { ...request, requestedFields: [] },
    )).toEqual({ allow: false, reason: "fields_not_authorized" });
    expect(authorizeIdentityResolution(
      principal, state,
      { ...request, requestedFields: ["display_name", "display_name"] },
    )).toMatchObject({ allow: false });
  });

  it("does not allow resolution after rights restriction", () => {
    expect(authorizeIdentityResolution(
      principal, { ...state, processingAllowed: false }, request,
    )).toMatchObject({ allow: false });
  });

  it("does not trust an unauthenticated principal", () => {
    expect(authorizeIdentityResolution(
      { ...principal, authenticated: false }, state, request,
    )).toMatchObject({ allow: false });
  });

  it("rejects stale/inactive policy metadata", () => {
    expect(authorizeIdentityResolution(
      principal, { ...state, mappingVersion: 0 }, request,
    )).toMatchObject({ allow: false });
    expect(authorizeIdentityResolution(
      principal, { ...state, policyVersion: 0 }, request,
    )).toMatchObject({ allow: false });
  });

  it("denies calling outside object-level authorization", () => {
    expect(authorizeIdentityResolution(
      { ...principal, allowedResourceRefs: [] }, state, request,
    )).toEqual({ allow: false, reason: "resource_not_authorized" });
  });
});
```

**Limitations:** unit tests prove nothing about DB grants, HMAC key isolation, tenant RLS, privacy basis, re-identification risk, query inference, or export/backup security. Complement them with integration/E2E tests, security tests, privacy reviews, and dataflow audits. Never rehearse using real personal data outside approved bounds.

## 35. Safe Migration From Unified Tables to Separated Architectures

Schema changes can trigger downtime, duplicate records, or erroneous deletions when user IDs are inconsistent. Execute a **milestone-driven strangler migration with evidence** rather than simply running `ALTER TABLE DROP COLUMN email`.

### 35.1. Execution Phases

**Phase A — Inventory and authoritative sources:** locate PII copies across DBs, APIs, events, caches, logs, dashboards, backups, and vendors. Tag data types, purposes, retention, tenants, and owners.

**Phase B — Prepare vault/mapping:** design key strategy, IAM, networking, encryption, RLS, auditing, recovery, schemas, and data contracts. Test identity merges/splits, contact updates, and aliases.

**Phase C — Safe backfill:** create `person_ref` and scoped refs for verified records. Transfer via secure channels without dumping full tables into shared folders. Reconcile rows/foreign keys/tenants, versions, and failures.

**Phase D — Guarded dual read/write:** domain services shift to scoped refs; identity lookups route through checked gateways. If dual-writing, use outboxes/versions/idempotency to prevent drift and set an end date—never keep parallel pipelines indefinitely.

**Phase E — Tighten old grants/paths:** revoke direct vault access from analysts/domains; block new emails/phones in business logs/events; update schemas and tests.

**Phase F — Clean up copies:** purge direct identifiers in old DB columns, search, caches, warehouses, exports, and processors per approved scope and conditions. Govern backup/restore lifecycles and permissions.

**Phase G — Stabilize and measure:** verify legitimate routes function, DSARs locate records, zero cross-tenant leaks occur, login/notifications avoid over-disclosure, and token rotation/restores work over time.

### 35.2. Do Not Drop Columns Before Auditing Downstream Consumers

Legacy jobs may join on email; dropping it abruptly breaks them or tempts teams to **re-export raw CSVs** as workarounds. Map dependencies first and provide permission-appropriate replacements without recreating risk elsewhere.

### 35.3. Never Keep Dual-Write Forever

Dual-writing maintains duplicate direct identities inside domain DBs, defeating minimization. Set cutover windows, detect drift, prepare rollbacks, handle orphans/duplicates, and clean old copies once qualified. "Temporary" lacking owners and deadlines quickly turns permanent.

### 35.4. Migration Acceptance Checklist

- Valid mappings exist for every business row needing linkage, never matched blindly by email equality.
- Zero records misattributed across tenants or individuals during merges/splits.
- Domain services hold zero direct query rights over raw identity vaults.
- Resolution APIs return exact purpose-bound field subsets.
- Analytics lacks join paths to direct identifiers unless separately approved.
- Logs, events, and exports contain zero out-of-scope direct identifiers.
- Rectification/consent histories, DSARs, and retention references remain intact.
- Backup restores never re-enable out-of-policy processing paths.
- Negative tests and real-path probes pass alongside unit tests.
- Evidence and remediation plans cover any lingering out-of-scope copies.

## 36. Matrix of 80 Test Cases for Separating Identifying and Business Data

Cases **SEP-01 through SEP-80** use synthetic data to test beyond DB diagrams—covering **join permissions, inference potential, derived copies, subject rights, and lifecycles**. Each test specifies **tenant, principal, purpose, subject/resource, policy version, data source, command, outcome, evidence, and owner**. One PASS proves controls solely under tested conditions; it **never certifies an entire dataset as anonymous**.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| SEP-01 | Academic API receives email in payload post-split | Schema rejects or routes through authorized identity intake |
| SEP-02 | New business table includes `full_name` outside data contract | Schema/privacy review fails |
| SEP-03 | Analytics service attempts direct Identity Vault read | IAM/network/DB denies |
| SEP-04 | Domain service uses superuser account to JOIN vault | Least-privilege audit fails |
| SEP-05 | Analyst holds `SELECT` on both mapping and grades | Role review fails; table split deemed insufficient |
| SEP-06 | Token is Base64-encoded email | Rejected as safe pseudonym |
| SEP-07 | Token is unkeyed `SHA-256(email)` | Dictionary attack check flags insufficient |
| SEP-08 | One HMAC key shared across two partners | Cross-recipient linkability detected |
| SEP-09 | Secret-keyed HMAC used yet logs print raw email | Log minimization fails |
| SEP-10 | HMAC domain separation uses ambiguous string concatenation | Canonical encoding/derivation test fails |
| SEP-11 | Secret key committed to Git/YAML | Secret scanning/review fails |
| SEP-12 | Key rotated before legacy mappings migrated | Preserves DSARs without creating phantom people |
| SEP-13 | Random UUID reused globally across marketing and academics | Purpose-linkability review fails |
| SEP-14 | Tenant A token submitted in Tenant B identity lookup | Cross-tenant deny |
| SEP-15 | Two learners share a family email | No merge without sufficient proof |
| SEP-16 | Email changes while `person_ref` stays same subject | Domain records remain bound to rightful person |
| SEP-17 | Erroneous account merge spotted after one month | Scoped split/reconciliation and rights correction |
| SEP-18 | One account enrolled in two schools | Leaks zero presence/activity in the other school |
| SEP-19 | Guessable `subject_ref` used without credentials | Cannot query another person's records |
| SEP-20 | Valid token held without enrollment view permission | Resource authorization denies |
| SEP-21 | Client passes `purposeId=subject_rights` | Cannot gain DSAR rights from client parameters |
| SEP-22 | Client passes `isAdmin=true` | Denies privilege from untrusted payload |
| SEP-23 | Permission service times out | Fails closed on identity disclosure |
| SEP-24 | Mapping lookup returns distinct errors for existing/missing IDs | Prevents enumeration oracle |
| SEP-25 | Authenticated request missing tenant | Resolution gate rejects |
| SEP-26 | Request asks for phone when only `display_name` needed | Field allowlist denies |
| SEP-27 | Request asks for 500 emails at once for class view | Mass lookup controls and quotas trigger |
| SEP-28 | Instructor switches classes while role cache lags | Point-of-use permission check blocks |
| SEP-29 | Contact route cache holds email post-restriction request | Invalidation/current-state gate enforces |
| SEP-30 | Logs capture identity resolution responses | Audit redaction fails |
| SEP-31 | Unhandled exception logs full JWT payload | Log/secret minimization fails |
| SEP-32 | SQL query lacks tenant predicate despite RLS role | Verifies real RLS/session context instead of assuming |
| SEP-33 | Caller spoofs `app.current_tenant_ref` in SQL session | Blocks session-setting spoofing; verifies role binding |
| SEP-34 | Owner/`BYPASSRLS` queries another tenant | Audits privileged admin/runbook paths |
| SEP-35 | Direct DB connection bypasses resolution API | Network/IAM denies |
| SEP-36 | Developer adds email field to CDC event | Event schema allowlist fails |
| SEP-37 | BI pipeline runs `SELECT *` after PII column added | Field contract/schema diff blocks |
| SEP-38 | ETL job holds vault credentials "for debugging" | Over-permissioned grant flagged |
| SEP-39 | Support ticket embeds ID photo in free text/attachment | Data classification/redaction review flags |
| SEP-40 | Essay contains learner name inside text | Record not treated anonymous solely from token |
| SEP-41 | Single-learner cohort returns `AVG(score)` | Inference/small-group check denies or mitigates |
| SEP-42 | Two `COUNT` queries subtract to isolate one learner | Differencing/aggregate query review catches |
| SEP-43 | Nameless dataset contains rare class and exact times | Quasi-identifier risk test catches |
| SEP-44 | Pseudonymized dataset tagged `anonymous=true` | Demands formal assessment, rejects auto-pass |
| SEP-45 | Aggregates linkable with public schedules | Evaluator checks auxiliary sources |
| SEP-46 | Token persists 5+ years tracking one individual | Linkability/retention review flags |
| SEP-47 | Per-recipient token still links via timestamps and rare courses | Multi-attribute inference test catches |
| SEP-48 | Same contact sent to two vendors under shared code | Blocks correlation via shared token |
| SEP-49 | Email processor receives full grades instead of minimal vars | Data minimization/export check rejects |
| SEP-50 | Notification skips consent/rights check for marketing | Current-purpose gate denies |
| SEP-51 | Valid course notice lacks resource permission | Tenant/resource authorization denies |
| SEP-52 | Unverified representative requests grades | Refuses contact/grade disclosure |
| SEP-53 | User withdraws marketing consent while analytics keeps token | Stops/propagates strictly per purpose |
| SEP-54 | DSAR finds only current-key tokens, missing legacy aliases | Identity lineage and search scope review catches |
| SEP-55 | Mappings deleted before downstream rights run | Blocks out-of-order lifecycle and triggers review |
| SEP-56 | Vault keeps mappings forever "for potential DSARs" | Retention necessity review fails |
| SEP-57 | One purpose ends while another retains statutory records | Halts expired purpose, keeps minimal lawful subset |
| SEP-58 | Legal hold for one ticket applied tenant-wide | Narrows scope, blocks over-retention |
| SEP-59 | Legal hold data reused for marketing | Purpose authorization denies |
| SEP-60 | Old backup restore resets rights state | Replays current rights before serving |
| SEP-61 | Stale token version arrives post-mapping rotation | Monotonic/version guard blocks mis-linking |
| SEP-62 | `LearnerCreated v3` event replays after v4 deletion | Blocks unauthorized resurrection |
| SEP-63 | Vault transaction succeeds yet enrollment insert fails | Saga/outbox cleans orphans and logs evidence |
| SEP-64 | Enrollment writes yet mapping lookup fails | Prevents misattribution, triggers partial remediation |
| SEP-65 | Underspecified email normalization merges two people | Rejects/routes to identity review |
| SEP-66 | Token leaks into URL and analytics logs | Linkage/privacy review enforces minimization |
| SEP-67 | API dumps batch names/emails in debug error mode | Production debug-flag policy fails |
| SEP-68 | Analyst exports joined `vault+scores` CSV and shares widely | DLP/approval/egress check fails |
| SEP-69 | Temporary export lacks retention/TTL | Lifecycle/cleanup fails |
| SEP-70 | Cloud backup bundles vault and domain under one key | Blast-radius/key/IAM/backup review flags |
| SEP-71 | Deleting shared HMAC key breaks retained certificate links | Key lifecycle/continuity guard catches |
| SEP-72 | Employee keeps vault access after role transfer | IAM deprovisioning review catches |
| SEP-73 | Independent vendor reuses tokens out of contract | Role/purpose/legal review catches |
| SEP-74 | AI prompt holds email inside text despite split metadata | Prompt classification/redaction fails |
| SEP-75 | Embeddings invert back to source essay | Rejects treating vectors as anonymous |
| SEP-76 | Model output leaks training-set person details | Memorization/leakage test triggers remediation |
| SEP-77 | Pipeline rotates HMAC tokens without syncing DSAR | Versioned lookup/reconciliation fails |
| SEP-78 | Report claims "fully anonymized" while mappings persist | Corrects classification to pseudonymized |
| SEP-79 | New BI table lacks data map/owner/purpose | Release gate blocks or mandates completion |
| SEP-80 | System tests pass while unprotected support export holds vault | Egress/backup/inventory check catches |

### 36.1. Additional Test Axes Required

**Never rely solely on endpoint unit tests:** audit DB grants, real RLS, IAM inheritance, API object checks, caches, event schemas, data lineage, backup restores, vendor callbacks, support attachments, analytics queries, AI prompts, and policy-outage behavior.

**Never test only the "happy path":** test switching tenants, purposes, roles, mapping versions, emails, merges, partial failures, source lag, retries, key rotations, and restores. Identity failures cluster on **edge paths**, not standard flows.

**Never create a breach while testing:** use synthetic subjects/records in authorized environments—never transmit real emails/phones to vendor sandboxes or expose learner data during re-identification trials.

## 37. Case Study: Separating Learner Data for a Multi-School Platform

### 37.1. Context

Platform A serves **School X and School Y**. Learner P studies at both schools, yet each school's purposes and permissions differ. The legacy system stores `students_all`, joining CRM, academics, analytics, and email delivery by email. Analysts want cross-course completion comparisons; support needs learner verification; AI teams want dropout predictions.

Data covers names, emails, phones, birth years, schools, classes, enrollments, grades, certificates, tickets, attachments, behavioral events, marketing choices, and AI risk scores. The legacy table replicates into warehouses and cloud backups; an email vendor holds contacts; a support SaaS stores verification ID photos.

### 37.2. Proposed Design

| Component | Retained Data | What Must Be Proven |
| --- | --- | --- |
| Identity Vault | Contacts, `person_ref`, justified aliases | Narrow read rights, proper storage/encryption |
| Mapping X | `person_ref ↔ scoped_X_ref` per purpose | Cannot resolve backwards from Y |
| Mapping Y | `person_ref ↔ scoped_Y_ref` per purpose | Exposes zero X presence |
| Domain X | X enrollments, grades, progress under X tokens | Zero direct emails |
| Domain Y | Y enrollments, grades, progress under Y tokens | Cross-tenant isolation |
| Notification | Per-task minimal email route | Rights/consent and recipient gates |
| Support | Case metadata + authorized identity resolution | Cannot read arbitrary grades or ID photos |
| Warehouse | Purpose-fit projections/aggregates | Zero raw vault; small-group checks |
| AI feature store | Scoped features, no full profiles | Inference, logging, retention reviews |
| Search / cache | Permitted copies, versions, invalidation | Zero leakage via old aliases/indexes |
| Vendor | Contracted minimal datasets | No cross-purpose merging |
| Backup | Separately permissioned vault/domain snapshots | Restores replay current rights |

### 37.3. Flow: "Learner Just Enrolled in a Course"

**Before:** API writes one row holding email and score; analytics copies full rows; email vendors ingest full records; dashboards join identity tables. **After:** identity service stores contacts and issues separate X/Y scoped refs. Domain services store enrollments/grades strictly by scoped refs. Notification Service calls an approved resolution path per message; analytics receives strictly needed projections. All downstream consumers enforce rights and retention rules.

### 37.4. Flow: "Learner P Withdraws Marketing Consent X"

1. Privacy Service verifies subject and marketing purpose X.
2. Mapping Service locates exact **`scoped_ref` X** and vendor/campaign/BI copies via the data map.
3. Contact Resolution Gate halts serving contact routes for marketing X per decision.
4. Workers update profiles, caches, search, campaign exports, email processors, and in-scope derived sets.
5. Academic notifications for Y and valid certificate records remain intact without blind deletion.
6. Backup/restore guards ensure stale consent never revives upon restoration.
7. Evidence logs any lawfully retained subsets or unverified targets.

### 37.5. Flow: "Learner P Requests Access/Correction of Grades"

- Identity/DSAR verifies authority per tenant X/Y and learner relationship.
- Mapping returns tenant-accurate scoped refs and authorized enrollments.
- Academics supplies grades with source/version; corrections update the source and propagate.
- Exports built for the subject **exclude other learners' scores or out-of-scope third-party text**.
- Lookup privileges remain minimally audited rather than handing Support mass detokenization.

### 37.6. Synthetic Failure Scenario

A former engineer implemented `studentHash = SHA256(lowercase(email))`, sharing it across the warehouse, AI, and email vendors. When School X requested de-linking, the team merely dropped the email column while keeping the hash. Vendor Y hashes emails from its own contact list to join X and Y records, while rare class cohorts expose grades. **This is not anonymous**; the redesign must replace unkeyed shared hashes, partition tokens by purpose/recipient, strip rare traits, and assess inference risk.

### 37.7. Acceptance Criteria

1. Analysts cannot read contacts via warehouse permissions.
2. Instructor X resolves names strictly for assigned School X classes.
3. Support cannot probe whether a learner attends Y via lookups in X.
4. Notification Y never receives X grades or certificates.
5. Cross-tenant tokens prohibit joins, including across exports.
6. Email updates preserve account history; merges/splits never conflate people.
7. DSARs locate rightful copies while mappings remain needed.
8. Consent withdrawal for X never breaks lawful operations in Y.
9. Analytics outputs undergo small-group and auxiliary-data checks pre-release.
10. Mapping keys, tokens, secrets, and profiles stay out of out-of-scope logs/queues.
11. All processors, backups, and search/caches have data lineage, retention, and rights hooks.
12. "Pseudonymized" claims carry evidence; "anonymous" claims require dedicated assessments.

## 38. Implementation and Operational Testing Drill

### 38.1. Preparing Fixtures

Create **two synthetic learners** sharing a simulated email across test tenants X/Y plus another learner in a rare course, each with independent scoped refs. Seed fake progress, grades, tickets, consent states, and email-change histories. Use controlled fake vaults and test services—never place real names or phone numbers into test records.

### 38.2. Drill Scenarios

1. Verify academic tables/events exclude direct emails/names outside approved scope.
2. Connect using domain-service roles and try `SELECT` on identity schemas → must deny.
3. Issue instructor X name request for valid resource → returns strictly `display_name`.
4. Request extra phone/email out of purpose → reject.
5. Try X's token in Y, another learner's token in X, and unauthorized resources → deny.
6. Spoof `app.current_tenant_ref` in SQL test sessions → must not cross tenants.
7. Create a 1-person analytics cohort → suppression/assessment gate engages.
8. Compare unkeyed email hashes across two recipients → joinable, demonstrating risk.
9. Generate recipient/purpose-distinct tokens and verify zero direct linkage lacking mappings.
10. Change one learner's email → domain records stay bound to the right person.
11. Attempt merging two learners sharing an email → identity review blocks.
12. Submit verified DSAR → resolves strictly authorized scoped refs.
13. Withdraw X marketing consent mid-flight for stale events → caller receives no route post-decision.
14. Run analytics pipeline when schema adds email → contract fails.
15. Submit AI prompt holding name/address in free text → privacy guard/review catches.
16. Leak one token into logs → detected, incident review opened, retention checked.
17. Simulate crash between mapping creation and enrollment → idempotent remediation resolves.
18. Restore old backup in isolation; replay rights/corrections prior to serving.
19. Verify temporary exports expired/deleted per simulated TTL.
20. Compile evidence per test: principal, scope, output, reason, node, and owner.

### 38.3. Pass/Fail Criteria

| Axis | Pass | Fail |
| --- | --- | --- |
| Domain isolation | Zero default direct identifiers | Full profiles copied into events |
| Mapping security | Resolution gated by permissions and purpose | Any token resolves directly to email |
| Multi-tenant | Tokens/rows isolated across X/Y | Shared email triggers cross-tenant joins |
| Quasi-identifiers | Risk/disclosure controls active | Labeled anonymous merely from dropping names |
| Contact changes | Accurate versions and lineage | Creates phantom profiles or wrong merges |
| Consent / DSAR | States propagate per scope | Fails to locate data or continues marketing |
| Vendor / AI | Strictly permitted fields and purposes | Raw PII in exports/prompts |
| Key management | Isolated secrets, sound rotation/recovery | Key leaks or broken legitimate links |
| Restore | Current policies applied before serving | Resurrects stale mappings or revoked grants |
| Evidence | Documents real risk reduction and residuals | Unsubstantiated "100% Anonymous" claims |

**Never turn re-identification testing on real data into a new leak.** Run exclusively within authorized boundaries on synthetic/vetted data with strict permissions, secured findings, and evidence retention rules.

## 39. Common Anti-Patterns and Replacements

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| "Moved names to another table so it's anonymized" | Mappings and inference remain | Classify pseudonymized; assess re-identification |
| "SHA-256 email hashing is enough" | Dictionary/linkability flaws | Random refs or scoped keyed HMAC with guards |
| "Use one user ID everywhere for convenience" | Correlation and function creep | Scoped subject refs and controlled joins |
| "UUIDs are unguessable so skip authorization" | IDOR once IDs leak | Enforce object/tenant/purpose checks |
| "Split schemas; DBA seeing both is fine" | Cosmetic trust boundary | Least privilege, role/network/backup separation |
| "RLS suffices; let clients set tenant" | Cross-tenant leakage | Trusted tenant context, verify roles/sessions |
| "Give analysts vault access to debug" | Mass linking/over-collection | Resolution service or aggregates |
| "Share HMAC key with vendors" | Dictionary/linkage, key compromise | Recipient-specific keys, key stewardship |
| "Stream full contacts and let consumers drop fields" | Unbounded PII copies | Source-side event field allowlists |
| "Notifications need email so pass full grade rows" | Over-disclosure | Task-level contact resolution |
| "Email change means creating a new learner" | Duplicates/lost history | Stable private `person_ref` + versions |
| "Same email means same person" | Wrong learner merges | Verified identity resolution; no blind overwrites |
| "Data is split so skip DSARs" | Rights violations on linkable records | Protected mappings and rights workflows |
| "Keep mappings forever just for DSARs" | Unjustified PII retention | Retention tied to purpose/real obligations |
| "Dropped direct IDs so AI data is anonymous" | Free text/vectors/models still leak | Classification, risk evaluation, governance |
| "One-learner cohort counts as aggregate stats" | Exposes individual scores | Suppression/disclosure controls |
| "Anonymity is permanent across all partners" | Auxiliary data/tech evolves | Contextual reviews and threat models |
| "Dropped email from DB so it's gone everywhere" | Persists in logs/warehouses/exports | Dataflow copy inventory + cleanup |
| "Rotating HMAC keys erases everything" | Old copies/mappings/key backups persist | Key lifecycle, copy governance, evidence |
| "Support just needs admin role to view all names" | Excess access and enumeration | Object-level scoped resolution |
| "Export data to prove pseudonymization worked" | Creates joined `identity+grades` copies | Minimal metadata/evidence |
| "Backups need no separation since prod is split" | Restores leak stale mappings/grants | Vault/domain backup separation and rights replay |
| "Within one purpose, keep tokens fixed forever" | Unnecessary tracking | Need-based retention and rotation |
| "Add pseudonym complexity for security" | Mapping drift and authz bugs | Design around threat models, tests, and owners |
| "No DPA needed when data uses tokens" | Remains PII with processor duties | Accurate legal roles and agreements |

## 40. Checklist for Designing Identifying Data Separation

- [ ] Controller/processor roles, purposes, scope, and transparency needs defined.
- [ ] Direct identifiers, quasi-identifiers, free text, and derived data inventoried.
- [ ] Data map traces intake through sources, caches, search, warehouses, AI, vendors, and backups.
- [ ] Services not needing identities have **zero direct access/paths** to vaults.
- [ ] Identity Vault and Mapping Registry enforce risk-proportionate IAM, network, and key/backup controls.
- [ ] `person_ref`, `scoped_subject_ref`, and `business_resource_ref` kept distinct.
- [ ] Tokens scoped by tenant/purpose/recipient where curbing linkability.
- [ ] Never treat email/phone/ID numbers, Base64, or unkeyed hashes as "anonymous" IDs.
- [ ] If using HMAC, secret keys, canonical contexts, domain separation, and rotation/recovery designed.
- [ ] Never reuse shared HMAC keys/tokens across multiple partners needlessly.
- [ ] Mappings track versions, uniqueness, audits, merges/splits/corrections, and lifecycles.
- [ ] Resolution API checks authn, resource, tenant, purpose, field allowlists, and rights/consent.
- [ ] Never trust client-supplied `role`, `purposeId`, `approved`, or tenant values.
- [ ] Break-glass mechanisms constrained, monitored, approved, and post-audited.
- [ ] Object-level authorization enforced even when callers know valid tokens.
- [ ] RLS/session contexts verified in practice rather than trusting client-set session vars.
- [ ] Zero full identity mappings or raw PII logged in logs/telemetry.
- [ ] Events/ETL/BI forward strictly allowlisted fields, never default `SELECT *`.
- [ ] Aggregates/small groups checked for inference and side info prior to release.
- [ ] Pseudonymized datasets never self-labeled anonymous.
- [ ] Children's/sensitive data evaluated for dedicated risks and conditions.
- [ ] Notification/Support/DSAR workflows resolve identities strictly when needed and lawful.
- [ ] Account merges/splits, email updates, aliases, and cross-tenant isolation prevent misattribution.
- [ ] Subject rights workflows locate linkable data copies when needed.
- [ ] Consent withdrawals, erasures, corrections, and restrictions propagate per purpose.
- [ ] Retention schedules defined separately for mappings/vaults/business/exports/derived/backups.
- [ ] Mappings never deleted prematurely while stranding duties on lingering records.
- [ ] Mappings never kept overlong merely "just in case".
- [ ] AI prompts, embeddings, training/eval logs, and vendor data treated as potential disclosure surfaces.
- [ ] Vendors bound by contracts, purposes, recipient-specific scopes, and subprocessor controls.
- [ ] Backup restores apply rights/corrections and mapping versions prior to serving.
- [ ] Key rotation/crypto erasure avoids breaking out-of-scope or lawfully retained records.
- [ ] Negative tests cover cross-tenant, purpose escalation, token attacks, inference, and merges/splits.
- [ ] New features/schemas/indexes pass privacy/release gates before spawning PII copies.
- [ ] Owners, SLAs, incident response, minimal evidence, and periodic reviews assigned.
- [ ] Protection/anonymity claims strictly match actual assessments without absolute promises.

## 41. Review Questions and Design Exercises

### 41.1. Self-Check Questions

1. How do direct identifiers differ from indirect identifiers?
2. Can learner scores tagged only with UUIDs still constitute personal data?
3. Why is moving emails into another table insufficient for anonymization?
4. How does GDPR Article 4(5) emphasize the role of "additional information"?
5. Which factors must be weighed under Recital 26 when assessing identifiability?
6. Does a domain service genuinely need names to store assignment submissions?
7. Can a mapping registry contain personal data?
8. Why avoid using email as the primary key for enrollments?
9. How do random tokens differ from deterministic HMAC regarding data linkage?
10. What email attack becomes feasible if an HMAC key leaks?
11. Why do per-recipient/per-purpose tokens curb linkability?
12. What limits tokenization when free text already includes names?
13. How can unkeyed email hashes fall to dictionary attacks?
14. Does encrypting emails at rest make them anonymous?
15. Which conditions must resolution APIs verify prior to returning names?
16. Why is knowing a valid UUID insufficient authorization to view a profile?
17. What risks arise from setting query `tenantId` via client-supplied settings?
18. How can a DBA account weaken two-schema separation?
19. How are DSARs executed when names and scores sit in separate stores?
20. When does deleting mappings prematurely obstruct subject rights?
21. Why avoid keeping mappings indefinitely solely as backups?
22. Must changing an email generate a fresh `person_ref`?
23. When siblings share an email, what is the merge risk?
24. Is a one-person aggregate report safe to publish?
25. How does inference from timestamps and rare subjects affect anonymity claims?
26. Can embeddings and AI features still identify an individual?
27. Does data separation waive consent, retention, or lawful basis obligations?
28. How do you test that a vendor cannot join data across two purposes?
29. Why can old backups resurrect restricted mappings?
30. Which conditions favor aggregates over tokenized individual data?

### 41.2. Design Exercise

A learning platform for Schools A and B currently uses one table:

```text
student_id, full_name, email, phone, birth_year,
school_id, course_id, enrollment_id, grade,
attendance, support_text, consent_marketing,
event_time, device_id, risk_score
```

Data supports: course delivery, notifications, grading, learner advising, completion analytics, predictive AI, certificate verification, and marketing emails. A learner can enroll in both schools. Learners may withdraw marketing consent or request erasure/rectification under applicable law.

**Tasks:**

1. Classify fields into direct identifiers, indirect identifiers, domain, sensitive/contextual, and derived data.
2. Diagram the current dataflow showing at least 8 copies/consumers.
3. Analyze risks of a BI user running `SELECT *` and joining emails with scores.
4. Propose at least four components: **Identity Vault, Scoped Mapping, Business Store, Resolution Gate**.
5. Design `person_ref` and tenant/purpose-distinct tokens; identify where stable joins are vs. are not needed.
6. Design schemas/domain contracts preserving accurate person and tenant integrity.
7. Design enrollment flows and handling when vault creation succeeds while domain insertion fails.
8. Specify a resolution API returning names for authorized instructors without extra emails/phones.
9. Design email notifications using minimal contact routes and current rights states.
10. Design DSAR lookups locating all permitted scoped refs without opening mass detokenization.
11. Explain handling email changes and merging two learners sharing a family email.
12. Analyze risks of sending `SHA256(lowercase(email))` identically to two partners.
13. Propose HMAC or random tokens **per threat model** without claiming anonymity.
14. Draft policies blocking analysts from mapping lookups when aggregates suffice.
15. Write an aggregate query and explain detecting small-group inference.
16. Design tests for a grade dataset belonging to a one-learner class.
17. Explain minimizing PII in AI prompts/training/feature stores and limits on model deletion.
18. Design purpose-based retention for vaults, mappings, domain data, vendors, logs, and backups.
19. Plan a bounded dual-write migration and cleanup of legacy direct identifiers.
20. Write at least **20 negative test cases** (cross-tenant, client purpose spoofing, HMAC dictionary, consent withdrawal, stale rights, restores, support free text).
21. Propose KPIs measuring reduced linkage privileges rather than merely counting dropped columns.
22. Write an assessment summary distinguishing **pseudonymized** from **anonymized** with scope and evidence.

**Criteria:** Solutions must demonstrate **direct data minimization, contextual linkability, auxiliary info and key governance, tenant/purpose/object authorization, subject rights, copy dataflows, and re-identification risk evidence**. "Hash email and delete name column" is unacceptable as complete anonymization.

## 42. Key Takeaways and References

- **Separating identifying data from business data curbs simultaneous access** without rendering data anonymous.
- **Pseudonymized data typically remains personal data** whenever attributable via additional information or reasonable identification paths.
- **Anonymity requires substantive assessment:** examine auxiliary data, group traits, singling out, linkability, and inference.
- **Opaque/scoped tokens and vaults** reduce linkage yet require IAM, key protection, purpose limits, and tenant isolation.
- **IDs are not authorization secrets;** token holders must still pass resource-level verification.
- **Contact resolution occurs strictly when genuinely needed**, returning allowlisted fields with minimal audits.
- **Plain email hashes, shared HMAC keys, and global tokens** enable easier linkage and guessing than intended.
- **Free text, logs, exports, warehouses, embeddings, and backups** leak PII even after splitting business schemas.
- **DSAR, retention, consent, and deletion persist:** maintain protected mappings and lineage to honor rights accurately.
- **Privacy by Design spans the full lifecycle:** intake, business operations, sharing, analytics, AI, account updates, backups, and decommissioning.

**Official Sources and Technical References:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — official text effective January 1, 2026, governing personal data, deletion/destruction/de-identification, and rights.
2. [Decree 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — implementing regulations effective January 1, 2026.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Articles 4(1), 4(5), 5, 6, 9, 12–22, 25, 28, 32, 35, and Recital 26.
4. [EDPB — Guidelines 01/2025 on Pseudonymisation](https://www.edpb.europa.eu/documents/guideline/guidelines-012025-on-pseudonymisation_en) — **v1 adopted for public consultation (Jan 17, 2025)**; conceptual and practical reference, not statute—check latest versions when applying.
5. [ENISA — Pseudonymisation techniques and best practices](https://www.enisa.europa.eu/publications/pseudonymisation-techniques-and-best-practices) — 2019 technical report on actors, threat models, dictionary/brute-force attacks, and encryption/token schemes.
6. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — privacy risk governance framework.
7. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — user/resource/action permissions and deny-by-default.
8. [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — key management and encrypted storage controls.
9. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — keeping PII and secrets out of logs.
10. [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html) — preventing clients from injecting sensitive roles/owners/purposes/approvals.
11. [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — risk-aligned storage sanitization at end-of-life.

This lesson is **educational and systems-design guidance**, not legal compliance certification for any organization. Real deployments require verifying **applicable laws and duties per activity, party roles, re-identification models, processing authority, children's/sensitive data, dataflows, and live test evidence**.

**Final architecture question:** "If someone holding access strictly to **grades and progress** can learn who a learner is via **mappings, tokens, rare fields, logs, BI, vendors, or APIs**—is that linkage path **necessary, lawful, controlled, and monitored**, or does it exist simply because we crammed everything into one table from the start?"
