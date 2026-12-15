# Data Classification

## Learning Objectives

After this lesson, you will be able to:

- Explain **data classification** and distinguish it from **data discovery, data labeling, data inventory, data categorization, data retention**, and **data loss prevention (DLP)**.
- Establish classification levels aligned with **asset value, data types, potential harm upon disclosure/modification/loss, and applicable obligations**, without treating a single label table as the entire data protection policy.
- Classify learning platform data: public syllabi, accounts, progress, gradebooks, identity verification records, certificates, secrets, logs, backups, and exported data.
- Design the lifecycle **discover -> assign owner -> determine level/label -> enforce controls -> verify -> review -> retain/delete**; handle derived data, copies, and transfers across trust boundaries.
- Write security requirements and design access, encryption, logging, sharing, export, backup, and retention controls based on **classification** and usage context.
- Use Java/Spring Boot to illustrate **obtaining labels from a server-side trusted source**, enforcing resource-level authorization, and testing sensitive data paths.
- Evaluate the effectiveness of a classification program using **Claim - Argument - Evidence**, verification records, findings, remediation, and continuous measurement.

## 1. What Is Data Classification and Why Is It Needed?

**Data classification** is the process of determining **which protection and handling requirements** apply to a dataset or data asset based on its nature, intended purpose, the consequences of unauthorized access, disclosure, modification, loss, or misuse, and applicable constraints. The result is typically expressed as a **classification level**, **label**, **attributes**, and **handling rules** applicable to data copies and data flows.

Examples in the learning platform:

- A course overview page approved for publication may fall under the **public** class.
- Operational guides intended exclusively for staff may be **internal**.
- Learning progress tied to a learner is **personal data**, typically requiring restricted access and must not be treated as public merely because it appears in a report.
- Individual gradebooks or identity verification records may require **higher protection**, depending on risk context and obligations.
- Token signing keys, database passwords, and encryption keys are **secrets**; although not learner data, they may require the strictest protection tier because access to them can cause widespread impact.

Classification does not directly block an unauthorized request. It provides **the rules determining which controls must be applied** and helps reviewers identify **which evidence is required**. A data table labeled `RESTRICTED` that every account can read cannot be considered properly protected.

In the **SECURITY_SECURITY_ASSURANCE** module, classification serves as the bridge between **security objectives, risk assessment, policies/standards, security controls, testing, audit, and remediation**. When concluding that "sensitive data is protected," the team must show which data is in scope, why it received that classification, which controls enforce it, and what verification supports the conclusion.

### 1.1. Related Terms That Are Not Equivalent

| Concept | Question Addressed | Example |
| --- | --- | --- |
| **Data discovery** | Where does the data reside, and through which flows is it created/received? | Finding the `learner_progress` table, CSV exports, caches, logs, and object storage. |
| **Data inventory/catalog** | What data assets exist, who owns them, and where are they used? | A catalog with IDs, owners, environments, sources, copies, and data flows. |
| **Data categorization** | Which group or subject area does the data belong to? | Learner profiles, grades, payment information, secrets, logs. |
| **Data classification** | What protection level and handling restrictions are needed based on impact/constraints? | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. |
| **Data labeling/tagging** | How is the classification result attached so systems and humans can recognize it? | Metadata `classification: CONFIDENTIAL`, cloud tags, or document labels. |
| **Data handling standard** | How may each data type be created, viewed, stored, transmitted, exported, and deleted? | Gradebook CSVs must restrict access and manage download/storage expiry. |
| **DLP** | Can certain data paths leaving the authorized boundary be detected/prevented? | Alerting when a user downloads sensitive data to an unapproved channel. |
| **Retention/disposal** | How long is it retained, and how is it deleted/anonymized once its purpose ends? | Auto-deleting expired exports, managing copies and backups per policy. |

**A label code does not replace understanding the data.** The same `CONFIDENTIAL` label may apply to gradebooks and contract documents, yet their business requirements, processing bases, and actual viewing permissions differ.

## 2. Criteria for Determining the Level of Protection

Evaluate data across multiple dimensions rather than only asking "does it contain PII?" Typical dimensions include:

1. **Confidentiality:** If an unauthorized party views the data, what are the consequences for individuals, the organization, and partners?
2. **Integrity:** If the data is improperly modified, does it affect grades, certificates, access permissions, or business decisions?
3. **Availability:** What disruption does losing data or losing access for a period of time cause?
4. **Privacy and processing purpose:** Can the data be linked to a specific person? Does it fall into a sensitive category or specific processing requirements?
5. **Legal/contractual obligations:** Are there requirements on protection, residency, transfer, retention, deletion, or recipient restrictions?
6. **Combination and inference impact:** Does data that is non-sensitive in isolation become identifiable when combined?
7. **Proprietary/business value:** What harm results from leaking unpublished exam questions, grading algorithms, or product strategy?
8. **Exposure, scale, and lifecycle:** Is the data scheduled for publication, bulk exported, sent to vendors, or stored in logs/backups?

### 2.1. Do Not Collapse All Attributes into a Single Score

A gradebook may have **high confidentiality requirements** due to personal data while also having **very high integrity requirements** because altering grades can impact academic outcomes. Operational backup data may require high **recoverability** even if it is not accessed frequently.

An organization can use a **primary classification level** to represent confidentiality requirements alongside **independent risk attributes** for integrity/availability/privacy:

```text
Data asset: learner-grade-records
Confidentiality class: CONFIDENTIAL
Integrity impact: HIGH
Availability impact: MODERATE
Personal-data flag: YES
Retention rule: linked-to-approved-policy
Owner: academic-records-owner
```

This is an **illustrative structure**, not a mandatory standard. If only a single "sensitivity level" column is used, it must be made clear what it represents and it must not be used as a substitute for evaluating other security objectives.

## 3. Example of a Four-Tier Classification System

An organization may design **four tiers** as shown below, with increasing protection requirements. **Tier names and counts are only examples of an internal taxonomy**, not universal legal rules applicable everywhere.

| Level | Scope Description | Conditional Examples | Handling Principles |
| --- | --- | --- | --- |
| **PUBLIC** | Authorized by the data owner for broad public release; no publication restrictions remain within this scope. | Approved and published course pages/FAQs. | Ensure content integrity and change control; never automatically treat "unlabeled" documents as PUBLIC. |
| **INTERNAL** | Supports operations, not authorized for public sharing; disclosure impact is generally lower than sensitive data. | Internal guides, unpublished rollout schedules. | Restrict to personnel/accounts with a need, using approved sharing channels. |
| **CONFIDENTIAL** | Disclosure or misuse may cause significant impact to individuals or the organization. | Identifiable learning progress, individual gradebooks, customer information depending on context. | Resource-level authorization, export/sharing controls, appropriate protection at rest/in transit, and suitable auditing. |
| **RESTRICTED** | High risk/consequence or subject to special obligations, purposes, and access audiences. | Sensitive identity proofing datasets, signing keys, production secrets, certain critical unpublished data. | Very narrow permissions, sensitive-action controls, key/secret protection, strict monitoring and exception governance. |

### 3.1. Foundational Taxonomy Rules

- **No label does not mean PUBLIC.** Unclassified assets need an `UNCLASSIFIED` or `PENDING_REVIEW` state, with conservative interim handling rules commensurate with risk.
- **PUBLIC must be a valid publication decision:** An unpublished PDF in an internal repository does not automatically become public data.
- **Actors and actions still matter:** `CONFIDENTIAL` data does not mean every signed-in employee can read it; need-to-know, authorization, and purpose are required.
- **Data under special control may require multiple labels:** For example, `CONFIDENTIAL` + `PERSONAL_DATA` + `ACADEMIC_RECORD`.
- **Data owners must understand business context**, not rely solely on tools scanning string patterns or table names.
- **Downgrading only via an approved process**, with risk assessment, purpose, decision-maker, and evidence; do not allow a copy creator to self-assign a lower label to share it.

### 3.2. Classification Examples by Asset

| Data Asset | Suggested Label | Context to Consider Before Finalizing |
| --- | --- | --- |
| Published course title | `PUBLIC` | Approved for publication, not accompanied by unapproved internal details. |
| Unpublished maintenance plan | `INTERNAL` | Does it contain sensitive access paths, infrastructure details, or security schedules? |
| Learner progress data with ID | `CONFIDENTIAL` | Does it contain personal data or re-identification linkability, and what is the record volume? |
| Full-class gradebook CSV file | `CONFIDENTIAL` or higher depending on context | Scale, recipients, data fields, export purpose, and expiry. |
| Identity verification records, sensitive documents | `RESTRICTED` in example | Evidence type, potential harm, retention, and handling constraints. |
| Production JWT signing secret | `RESTRICTED` | Can be used to forge identities/tokens if leaked; must be managed via dedicated secrets management. |
| HTTP access logs | `INTERNAL` or higher | Does it contain user IDs, IPs, tokens, query parameters, or sensitive data? |
| Learner database backup | Based on contained data, typically at least `CONFIDENTIAL` | Backups retain deleted records, keys, indexes, and more rows than UI screens. |
| Aggregated class statistics report | Must be evaluated before calling `PUBLIC` | Group size, risk of inferring identities from small cells or linked data. |

The labels above are **suggestions for learning scenarios**. Asset owners and risk governance stakeholders must decide according to the organization's taxonomy, context, obligations, and methodology.

## 4. Discovering and Inventorying Data Before Labeling

Systematic protection is impossible if an organization does not know **where data resides, how many copies exist, and which systems it traverses**. Data inventory is the foundation for both classification and verification.

### 4.1. Commonly Overlooked Locations

- **Primary databases:** Learner tables, academic results, enrollment relationships, permissions, and audit tables.
- **Secondary services:** Search indexes, caches, analytics stores, data warehouses, and reporting replicas.
- **Object storage:** CSVs, PDFs, profile images, attachments, export files, and files awaiting cleanup.
- **Messages and queues:** Background job payloads, dead-letter queues, and event replay stores.
- **Logs and traces:** URLs containing IDs, request bodies, response bodies, exception stack traces, debug snapshots.
- **Backups and snapshots:** Copies that may outlive active production data.
- **Staff workstations:** Downloaded CSV files, documents sent via email/chat, ticket attachments.
- **Vendors and partners:** Identity verification, analytics, email delivery, storage, and external reporting systems.
- **Development/test environments:** Copies of production data used for testing or analysis.

For each asset, identify the **owner, custodian/operator, processors, classification, source, locations, purpose, retention, copy list, trust boundaries, and transfer points**.

### 4.2. Data Flow Map for an Export Feature

```mermaid
flowchart LR
    U["Instructor / browser"] -->|"Export request"| API["Progress API"]
    API -->|"Class-scoped authz check"| AUTH["Course authorization"]
    API -->|"Read CONFIDENTIAL data"| DB[("Academic database")]
    API -->|"Create labeled job"| Q["Job queue"]
    Q --> W["Export worker"]
    W -->|"Write CSV and metadata"| ST[("Private object storage")]
    U -->|"Download authorized file"| DL["Download endpoint"]
    DL -->|"Check permission, state, expiry"| ST
    API -->|"Minimal audit event"| LOG[("Audit log sink")]
    W -->|"Telemetry without CSV"| LOG
```

Questions to ask: **Did the CSV receive the correct label? Does the queue contain actual records? What storage permissions does the worker use? How are files deleted upon expiration? If a download URL is unintentionally shared, is it still accessible?** A label in the DB is insufficient if exporting to object storage strips the metadata.

### 4.3. Automated Discovery and Human Review

Tools can inspect column names, identifier patterns, secret patterns, or file types to **suggest classifications**. However:

- A string resembling an ID number could be test data or real data; tools need context.
- Personal data may not follow a pattern, such as free-form text, images, or combinations of attributes.
- An aggregated report may still reveal a specific individual when groups are too small.
- Data marked low-sensitivity in a source table may become sensitive when joined with another table.

Therefore, combine **scanner/discovery -> suggestion -> owner review -> decision -> labeling -> change monitoring**, rather than letting detection heuristics autonomously decide high-consequence cases.

## 5. Lifecycle Classification and Derived Data

Classification is not a one-time task performed only when creating a new table. It must follow the **actual data** as it is created, copied, transformed, aggregated, stored, shared, and deleted.

### 5.1. Moments When Risk Levels Frequently Shift

| Activity | Classification Risk | Controls to Consider |
| --- | --- | --- |
| Collection | Forms capture additional undeclared sensitive fields. | Purpose/schema review, owner approval for level and retention changes. |
| Internal processing | Joining two datasets creates new identifying attributes. | Re-evaluate derived data and authorized audience. |
| Logging | Debug logs accidentally record ID numbers or tokens. | Log allowlist, masking/redaction, actual payload inspection. |
| Cache/queue | Data stored in locations lacking proper labels, TTL, or permissions. | Configure retention limits, permissions, encryption, and payload controls. |
| Export/download | Copies leave the DB and are downloaded as separate files. | Labeling, job/file-level permissions, URL management, and file lifecycle. |
| Vendor sharing | Trust boundary, data controller/processor, and constraints change. | Vendor vetting, processing contracts/terms, permissions, and auditing. |
| Backup/restore | Copies contain old data/keys and are restored to a lower-trust environment. | Protect backups, test restores, classify target environments. |
| Anonymization/aggregation | Re-identification or inference of individuals may still remain possible. | Evaluate transformation effectiveness, group size, joined data, and usage limits. |
| Retention/deletion | Data outlives its purpose yet remains in snapshots or exports. | Retention/deletion policy, scoped deletion evidence, and valid retention exceptions. |

### 5.2. Rules for Copies and Derived Data

A **useful conservative rule** is: a copy containing sensitive content must inherit at least **the corresponding protection requirements**, unless a qualified assessment and transformation justify assigning a new level. However, you cannot mechanically apply `max(level)` to every transformation:

- **Direct copy:** A CSV containing all grades generally requires protection corresponding to the source records.
- **Combining two sources:** Derived data may be **more sensitive** than each individual source due to increased identity inference capability.
- **Aggregation:** Properly aggregated reports may be less sensitive, but inference/reverse-engineering risks and applicable constraints must be verified.
- **Masking or identifier substitution (pseudonymization):** Can still be re-linked if a mapping key or attribute combination exists; do not automatically call it public.
- **Sufficiently effective anonymization:** May allow reclassification by purpose, but requires assessing reasonable non-identifiability within the relevant data and technology context.

**Do not equate encryption with downgrading classification:** ciphertext protects data in certain scenarios, but decrypted data retains its original handling requirements and risk can return if keys or endpoints are compromised.

### 5.3. Labels Must Follow Data Across Trust Boundaries

A sound system must decide **how labels propagate** from the DB to APIs, job queues, object storage, analytics, and partners. For example, if an API generates a class CSV, the job metadata can retain:

```text
export_id       : internal stable reference
source_asset_id : academic-grades-v1
classification  : CONFIDENTIAL
purpose         : approved-course-report
requester_ref   : trusted authenticated principal
course_scope    : server-validated course ID
expires_at      : approved download/storage expiry
```

Metadata must be **set on the backend from trusted catalogs and policies**, never trusting a client-supplied `classification` field. Storing metadata without enforcing storage permissions, authorization, or TTL remains incomplete protection.

## 6. Mapping Classification to Security Controls

Classification levels are only meaningful when they create measurable differences in **operational behavior and verifiability**. The matrix below is an **example of an internal policy**, not a universal requirement:

| Control | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| **Publication** | Only after a publication decision. | Not publicly exposed by default. | Shared only with approved audience and purpose. | Special restrictions and additional approval per policy. |
| **Access control** | Content change control. | Internal accounts with a business need. | Least privilege, resource- and context-scoped permissions. | Very narrow permissions, privileged monitoring, and consider SoD/JIT. |
| **Data transfer** | Appropriate channels and integrity preservation. | Approved sharing channels. | Protect in transit, verify recipient/destination and scope. | Restrict destinations, heighten source/destination verification and monitoring. |
| **At rest** | Protect integrity and availability as needed. | Appropriate storage controls. | Encryption/access controls aligned with policy and threat model. | Strict key governance, restricted access, and activity monitoring. |
| **Logging** | Log content changes when needed. | Trace administrative actions. | Audit sensitive access/actions; avoid logging unnecessary raw data. | Strict auditing, alerts on out-of-scope access or movement paths. |
| **Export/retention** | Per publication policy. | Per business need. | Time-bound exports, minimal data, sharing and deletion rules. | Export only with approved justification and conditions; special tracking. |
| **Incident handling** | Address content tampering/disruption. | Assess internal exposure. | Prioritize protecting personal data/assets and investigating access. | Escalate and contain impact per high-risk severity. |

There is no rule stating that public data **needs no security**: integrity of public pages, preventing unauthorized tampering, availability, and preventing distribution of forged content remain critical.

### 6.1. Two Control Layers That Must Be Distinguished

A **classification decision** states "what level of protection this asset requires." An **authorization decision** states "is this subject permitted to perform this action on this asset?" A subject who is an authenticated instructor still has no permission to export grades for another class even though both classes carry the `CONFIDENTIAL` label.

A decision model to consider:

```text
ALLOW = identity_is_trusted
        AND subject_is_authorized_for(resource, action)
        AND classification_handling_rules_are_satisfied
        AND context_is_permitted
```

This is a **decision model**, not complete code. If a service cannot retrieve the label or permission relationship from a trusted source, it must handle `UNKNOWN/INSUFFICIENT_EVIDENCE` according to policy—never default to `PUBLIC` to proceed.

### 6.2. Data Minimization Differs from Classification

Reducing the volume of processed data generally lowers incident impact, yet a highly sensitive data field may still require high protection even for a single record. Conversely, exporting millions of records can increase impact compared to reading one record, even when all records share the same label.

Therefore, combine **classification by data type/impact** with **limits by volume, purpose, recipient scope, and action**.

## 7. Governance, Responsibilities, and Decision Process

### 7.1. Who Does What?

| Role | Primary Responsibility | Evidence and Decisions |
| --- | --- | --- |
| **Data owner / business owner** | Understands purpose, data types, business impact; approves classification and authorized processors within authority. | Classification decision, rationale, authorized user list. |
| **Data steward/custodian** | Maintains catalog, lineage, metadata quality, and distributes handling policies. | Inventory, labels, data updates, and completeness checks. |
| **Security/Risk** | Identifies threat scenarios, policies, risk limits, safeguards, and gaps. | Risk assessment, control mapping, escalation. |
| **Privacy/Legal/Compliance** | Evaluates contextual data processing obligations, purpose limitation, retention/sharing. | Applicable requirements, reviews, and approvals when needed. |
| **Developer/architect** | Designs metadata, access control, export flows, and masking/logging per classification. | Design, code review, integration tests. |
| **Operator/platform** | Manages IAM, bucket policies, encryption, backups, monitoring, and runtime configuration. | IaC, runtime snapshots, drift checks. |
| **Assurance reviewer/auditor** | Verifies classification quality, scope, control effectiveness, and evidence. | PASS/FAIL/insufficient evidence conclusions, findings, test samples. |
| **Risk owner** | Decides residual risk treatment within authority and policy-permitted exceptions. | Risk decision, conditions, and review deadline. |

One individual may hold multiple roles in a small team, but **self-downgrading classification and self-approving broader access** creates a conflict of interest. Appropriate independence and compensating controls aligned with risk are required.

### 7.2. Step-by-Step Classification Process

1. **Identify purpose and asset:** Why is the data created/received, and who has decision authority?
2. **Discover/inventory:** Locate where it exists, copies, data types, flows, receiving systems, and environments.
3. **Assess consequences and obligations:** Confidentiality, integrity, availability, privacy, contracts, and combined data.
4. **Select class/attributes:** According to the approved taxonomy; record rationale and uncertainty.
5. **Review/approve:** Data owner, Security/Privacy, and authorized roles based on severity.
6. **Label and distribute:** Update catalog, dataset/export metadata, and handling guidance for relevant systems.
7. **Map controls:** IAM, authorization, encryption, logging, retention, DLP, backup, and key governance per requirements.
8. **Verify design/runtime:** Tests and actual configurations reflect labels and policies; record evidence by version/environment.
9. **Monitor changes:** Establish triggers when adding fields, changing purpose, creating copies, onboarding vendors, publishing reports, or detecting incidents.
10. **Reclassification/disposal:** Review under authority, handle derived data, copies, and retention, and preserve decision audit trails.

```mermaid
flowchart TD
    A["Discover asset + owner"]
    B["Assess data, impact, obligations"]
    C["Classification + attributes"]
    D["Review and approval"]
    E["Attach label to catalog / systems"]
    F["Controls: IAM, crypto, export, logs, retention"]
    G["Test, audit, and runtime evidence"]
    H{"Protection adequate and evidence sufficient?"}
    I["Monitor drift and data changes"]
    J["Finding / missing evidence / fix / escalate"]
    K["Reclassify or delete per policy"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Yes| I
    H -->|No or unclear| J --> F
    I -->|Purpose, schema, or storage changed| B
    I -->|Retention expired or justified declassification| K
```

## 8. Enforcing Classification in Java/Spring Boot

### 8.1. Business Context

The `learning-progress-api` application exposes `POST /api/courses/{courseId}/grades/exports` for instructors to export gradebooks. Grade data is tagged `CONFIDENTIAL` in the catalog; an identity verification record set may be classified as `RESTRICTED` and must **not** be exported through this feature.

**Illustrative verification requirements:**

| ID | Requirement | Verification |
| --- | --- | --- |
| `DP-CLASS-01` | Every dataset processed in production must have an owner, classification, and purpose managed by a trusted source. | Catalog review and reconciliation against data/runtime. |
| `DP-AUTHZ-02` | Exporting grade data may only be performed by a subject authorized for that specific class and action. | Test assigned/unassigned classes; cross-resource tests. |
| `DP-HAND-03` | `RESTRICTED` datasets must not be exported via standard reporting paths without separate approval conditions. | Denial tests, configuration inspection, and policy approval workflow check. |
| `DP-EXPORT-04` | Exported files are labeled, access-restricted, and retained within approved expiry; no unauthorized public download paths exist. | Storage IAM review, URL/download tests, TTL/cleanup, and logs. |
| `DP-LOG-05` | Audit events must record identifiers and processing outcomes without copying gradebook contents or unnecessary secrets. | End-to-end log test, payload/retention/permission checks. |

These IDs and criteria are **educational examples**, not external standard clauses.

### 8.2. Classification Model and Server-Side Enforcement

Java example illustrating classification levels:

```java
public enum DataClass {
    PUBLIC,
    INTERNAL,
    CONFIDENTIAL,
    RESTRICTED
}

public record DataAssetLabel(
        String assetId,
        DataClass classification,
        String ownerRef,
        String purpose
) {}
```

Actual labels must be stored/read from an **authoritative governance source**. An enum only defines a data type; it does not protect database rows on its own. Spring Security example placing a check at the service layer:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class CourseGradeExportService {
    private final GradeExportJobRepository jobs;

    CourseGradeExportService(GradeExportJobRepository jobs) {
        this.jobs = jobs;
    }

    @PreAuthorize("@gradeExportPolicy.canRequest(authentication, #courseId)")
    public ExportJobId requestExport(long courseId) {
        return jobs.enqueue(courseId);
    }
}
```

`gradeExportPolicy` is an **illustrative bean**; it must not merely check `hasRole('TEACHER')`, but verify class-level, data, label, and action permissions on the server. An illustration of decision logic:

```java
@Component("gradeExportPolicy")
class GradeExportPolicy {
    private final CourseAssignmentRepository assignments;
    private final DataAssetLabelRepository labels;

    GradeExportPolicy(CourseAssignmentRepository assignments,
                      DataAssetLabelRepository labels) {
        this.assignments = assignments;
        this.labels = labels;
    }

    public boolean canRequest(Authentication auth, long courseId) {
        if (auth == null || !auth.isAuthenticated()
                || auth instanceof AnonymousAuthenticationToken) {
            return false;
        }
        if (!assignments.isActiveTeacher(auth.getName(), courseId)) {
            return false;
        }

        DataAssetLabel label = labels.forCourseGrades(courseId);
        if (label == null || label.classification() == null) {
            return false; // Never treat unclassified data as PUBLIC.
        }

        // Example policy only permits this flow to export CONFIDENTIAL data.
        return label.classification() == DataClass.CONFIDENTIAL;
    }
}
```

These repositories, DTOs, and policies are **illustrative code**, not ready-made APIs. Production systems must consider tenant, role, purpose, authenticated session, stable identity source, account lock status, and download-result authorization. If a dataset is `RESTRICTED`, the example **denies it in the standard flow** rather than "downgrading the label" to allow export.

**Important limitation:** `@PreAuthorize` only protects calls passing through the proxy and the relevant enforcement point; it does not replace authorization checks when a worker processes the job, when downloading the file, or when accessing storage directly. Client-sent metadata such as `classification=PUBLIC` must **never** override catalog labels.

### 8.3. Positive and Negative Testing

Assume fixtures define class `42` as having `CONFIDENTIAL` data, instructor `teacher-a` as assigned, `teacher-b` as unassigned; class `99` contains data outside the standard export scope:

```java
@SpringBootTest
@AutoConfigureMockMvc
class GradeExportClassificationIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void assignedTeacherCanRequestApprovedExport() throws Exception {
        mockMvc.perform(post("/api/courses/42/grades/exports")
                .with(csrf()))
            .andExpect(status().isAccepted());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void anotherTeacherCannotExportClassGrades() throws Exception {
        mockMvc.perform(post("/api/courses/42/grades/exports")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void restrictedDatasetIsNotExportedThroughNormalFlow() throws Exception {
        mockMvc.perform(post("/api/courses/99/grades/exports")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

The example assumes Spring Security/MockMvc, controllers, fixtures, and method security are configured. `csrf()` is a test component when the application uses CSRF protection. For the last test, fixtures must ensure **`teacher-a` actually has permission for class 99** while the dataset is classified `RESTRICTED`; otherwise, the test could return `403` merely due to missing class assignment and **fail to prove the classification gate works**.

Additional test cases are needed: **missing/uncertain** label, recently upgraded data, owner change, batch export, stale jobs, downloading another user's `exportId`, revoked permissions, and expired files. Verify that **no job is created and no data leaks in responses/logs** in denial cases. Application-level tests cannot verify bucket/IAM policies, so infrastructure verification is still required.

## 9. Protecting Logs, Caches, Backups, and Hard-to-See Copies

### 9.1. Logs and Observability

Logs can contain **user identifiers, network addresses, tokens, query strings, request bodies, stack traces, and asset details**. A log sink does not automatically have a low classification simply because it is named `application.log`.

Design practices:

- **Allowlist** required audit fields (subject ref, action, resource ref, outcome, timestamp, correlation ID).
- Avoid logging credentials, tokens, gradebook contents, or proofing documents in raw form.
- Restrict log read/modify/delete permissions by duty; protect log transit and storage.
- Establish retention limits and account for logs in backups, dashboard exports, tickets, and external systems.
- Test from **source event to log sink**, confirming payloads contain no prohibited data and alerting on pipeline failures.

**Masking** helps reduce exposure but does not guarantee anonymization; if records can still be linked to users via IDs, logs may still constitute personal data.

### 9.2. Caches and Queues

An export job queue may carry source data or only resource references. In all cases:

- Classify payloads and metadata according to the data that could be exposed.
- Restrict produce/consume permissions, DLQ, debug viewers, and reprocessing.
- Do not write full payloads to error logs by default.
- Configure appropriate TTL/retention, control replays, and inspect after schema changes.
- Evaluate cases where user permissions change **after a job enters the queue** but before the worker processes it.

### 9.3. Backups and Testing Environments

Backups are **no less sensitive** than source data merely because they are encrypted or stored offline. They may contain records already deleted from the primary system. Apply authorization, encryption/key management, retention, restore testing, and controls against restoring into less-protected environments.

Do not copy raw real learner data into test/staging unnecessarily. Use **synthetic mock data**, self-generated test data, or properly evaluated transformations. If real data is needed for verification, ensure justification, environment isolation, and commensurate controls.

## 10. Encryption, Anonymization, and DLP: Roles and Limitations

### 10.1. Encryption Is Not Classification

Encryption in transit or at rest can reduce the risk of data being read along certain attack paths. However:

- A service holding decryption keys and overly broad permissions can still leak data.
- Encryption does not determine **which recipients** are authorized to receive data.
- Modified data may require separate integrity/authentication mechanisms depending on design, not encryption alone.
- Keys and secrets require owners, authorization, rotation/revocation, auditing, and recovery verification; compromised keys negate encryption benefits.

Thus, **classification determines protection requirements**, while encryption is one of several controls to satisfy them.

### 10.2. Pseudonymization, Anonymization, and Aggregation

| Technique | Example | What Must Be Checked |
| --- | --- | --- |
| **Masking** | Displaying only part of an email address on the UI. | Does the full field still exist in APIs, logs, or exports? |
| **Pseudonymization** | Replacing learner IDs with tokens backed by a separate mapping table. | Can it be re-linked? Who holds the mapping? Can combined data re-identify individuals? |
| **Anonymization** | Transforming data sufficiently to prevent reasonable identification within the assessed context. | Assess re-identification risk, auxiliary sources, and stability over time. |
| **Aggregation** | Computing completion rate statistics by group. | Can small groups or comparing multiple reports infer individual scores? |
| **Synthetic data** | Generating mock profiles for integration testing. | Does generated data accidentally copy real attributes or leak training data? |

**Do not automatically mark data `PUBLIC`** after deleting a `full_name` column. Small classes, grades, timestamps, or codes can enable re-identification. A review tailored to the purpose and risk based on the actual dataset is required.

### 10.3. DLP as a Supplementary Control Layer

DLP can detect or block certain cases of copying/sharing data based on labels, patterns, or channels. However, it may miss encrypted files, images, transformed records, or unobserved business flows. Therefore, **source authorization, data minimization, destination privilege separation, export monitoring, and training/exception handling** remain necessary.

## 11. Classification Records and Audit Evidence

### 11.1. A Managed Metadata Record

The following YAML sample is an **educational example**, not verified scanner output:

```yaml
asset_id: "academic-grades-v1"
name: "Course grades and learner progress"
owner_role: "academic-records-owner"
custodian_roles: ["learning-service-operator", "data-steward"]
classification:
  confidentiality: "CONFIDENTIAL"
  integrity_impact: "HIGH"
  availability_impact: "MODERATE"
  flags: ["PERSONAL_DATA", "ACADEMIC_RECORD"]
  taxonomy_revision: "<approved-taxonomy-version>"
  rationale: "Identifiable course results with academic consequences"
  approved_by_role: "authorized-data-owner"
  approved_at: "<decision-timestamp>"
purpose: "Teaching, assessment and authorized reporting"
systems:
  primary: ["learning-db"]
  derived: ["grade-export-worker", "object-storage-export"]
  inspect_for_copies: ["queue", "cache", "logs", "backup", "analytics"]
allowed_processing:
  - "Authorized learner/progress lookup"
  - "Class-scoped export after server-side authorization"
controls:
  - "Object-level access control"
  - "Private storage and scoped workload IAM"
  - "Audited export and time-bound retention"
retention_policy_ref: "<approved-retention-policy>"
evidence_refs:
  - "<catalog-review-record>"
  - "<authorization-test-artifact>"
  - "<storage-runtime-review>"
open_findings: []
assurance_state: "INSUFFICIENT_EVIDENCE"
uncertainties:
  - "Existing analytics copy not yet classified"
reassess_on:
  - "New fields, export destination or purpose"
  - "Vendor, data flow or retention change"
```

Do not mark `PASS` merely because YAML contains labels. Evidence must **exist** with provenance, timestamp, version, environment, scope, results, and reviewer. Metadata itself may contain sensitive system details; protect read and write permissions appropriately.

### 11.2. Claim - Argument - Evidence

**Claim:** "In release `R` and inventoried flows, learner grade data is classified consistently per approved policy; read, export, file storage, and logging paths have controls aligned with labels and business permissions."

**Argument:**

1. The inventory covers in-scope sources, copies, and data flows, with managed owners and classification decisions.
2. Copies/derived data preserve labels or are re-evaluated with justification, without self-downgrading on export.
3. The application enforces **resource-level authorization** and classification handling rules on the server.
4. Queues, workers, storage, logging, and retention have corresponding controls verified in the target environment.
5. Findings, exceptions, and unclassified data are tracked separately, preventing an overall passing appearance when evidence is lacking.

**Evidence matrix:**

| What Must Be Proven | Suggested Evidence | Limitations to State |
| --- | --- | --- |
| Data coverage | Inventory, discovery sources, schema/asset reconciliation, data flow maps. | Scanners may miss caches, local exports, vendors, or unstructured data. |
| Valid labels/owners | Owner decisions, taxonomy revision, rationale, and change reviews. | Labels can become stale when data is combined or purposes change. |
| Data authorization | Negative/positive authorization tests across user, role, class, tenant, and resource. | Passing tests in staging do not prove production or secondary endpoints. |
| Exports and copies | Job metadata, bucket policies, runtime IAM, URL/download/TTL/cleanup tests. | Files downloaded to user devices have separate handling paths requiring evaluation. |
| Logging/retention | Event-to-sink tests, payload reviews, lifecycle jobs, and deletion results. | Absence of sensitive data in a log sample does not prove all logging paths are safe. |
| Process/decisions | Owner approvals, exceptions, findings, and re-tests. | Signatures/approvals do not replace technical effectiveness checks. |

**Claim limitations:** If the analytics warehouse or all legacy export copies have not been reviewed, do not conclude "all copies of sensitive data are properly classified." Issue a narrow claim for the verified scope and explicitly record `INSUFFICIENT_EVIDENCE` for the remainder.

## 12. Continuous Verification, Audit, and Deviation Management

### 12.1. Distinguishing Design, Implementation, and Operation

| Assurance Layer | Question | How to Verify |
| --- | --- | --- |
| **Design effectiveness** | Do the taxonomy and handling rules appropriately mitigate asset risks? | Risk/threat review, policy mapping, data-flow and control design. |
| **Implementation** | Are labels and controls applied at the points actual data traverses? | Code/config review, metadata propagation, IAM/storage policies. |
| **Operating effectiveness** | In live operation, do unauthorized requests, exports, logs, backups, and retention respond properly? | Security tests, runtime evidence, end-to-end logs, audit sampling. |
| **Continuous assurance** | When schemas, features, vendors, or applicable laws/standards change, are conclusions revisited? | Change triggers, drift detection, findings, remediation, re-test. |

### 12.2. Conclusion States

| State | Meaning | Handling |
| --- | --- | --- |
| **PASS within scope** | Appropriate evidence exists for classification/handling requirements in the tested release and environment. | Record scope, timestamp, residual risk, and continue monitoring. |
| **FAIL** | Verified deviation detected, e.g., a `CONFIDENTIAL` file is publicly accessible. | Create finding, assess impact, contain/remediate under authority, re-test. |
| **INSUFFICIENT_EVIDENCE** | Data is uninventoried, labels are unknown, or test/runtime information is missing. | Identify owner and collect evidence; do not conclude PASS. |
| **EXCEPTION_APPLIED** | Valid internal deviation decision exists within permitted scope and duration. | Track residual risk/compensating controls; do not merge into PASS. |

A `CONFIDENTIAL`-labeled file exposed in a public location is a verified **control failure**; however, one cannot automatically assert that external actors accessed or exploited the data without investigation. Preserve logs, determine the exposure window/scope, and trigger incident response when warranted.

### 12.3. When Must Reclassification or Re-verification Occur?

- Adding new columns, tables, images, records, or data types to the application.
- Merging data sources or changing report generation algorithms that increase identity inference capability.
- Adding exports, caches, queues, analytics, backups, vendors, or storage regions.
- Changing permissions, roles, tenants, IdP, bucket policies, or classification metadata sources.
- Deciding to publish previously internal data or changing the processing purpose.
- Detecting data loss, secrets in logs, IAM drift, or unenforced retention.
- Issuing a new taxonomy, handling standard, or obligation affecting the asset.

Do not rely on classification results from years ago as current conclusions when data flows have changed significantly.

## 13. Measuring the Classification Program

| KPI/KRI | Governance Question | Caution in Interpretation |
| --- | --- | --- |
| % of in-scope assets with approved owner, classification, and purpose | Do we know who is accountable and which policy governs handling? | The percentage is only accurate if inventory coverage is sufficient. |
| Count of `UNCLASSIFIED` or ownerless assets | Where are the governance gaps? | Never default to PUBLIC just to turn KPIs green. |
| % of export flows with metadata/labels and download permission review | Do labels follow data across critical copies? | Having metadata does not prove IAM/TTL actually work. |
| Count of source-label vs. destination-data mismatches | Are labels lost during transformation/transfer? | Distinguish valid declassification from unauthorized drift. |
| % of schema/data-flow changes triggering reclassification review | Does classification keep pace with changes? | Must inspect populations from changes outside Git, such as vendor configs. |
| Count of logs/exports/backups containing out-of-policy data | Are data minimization or handling rules violated? | Scanners have false positives/negatives and require verification. |
| Count of overdue DLP, retention, or IAM findings | Is detection leading to remediation? | Few findings do not prove low risk if detection is weak. |
| % of scoped deletion/retention checks passing | Is data cleaned up properly after purpose expiration? | Must check copies, indexes, queues, backups, and recipients within scope. |
| Count of classification/handling exceptions nearing expiry | Are temporary deviations being tracked? | Exceptions still carry residual risk and do not count as technical PASS. |

Prioritize **actionable metrics**: high-risk unclassified objects, out-of-policy copies, excessive access permissions, and finding remediation times. A dashboard showing "100% assets labeled" is meaningless if it only counts assets easily seen by a scanner.

## 14. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| "Any PII is RESTRICTED, no need to check context." | Taxonomy fails to reflect actual impact, purpose, and controls. | Examine data type, consequences, scale, obligations, and supplementary attributes. |
| "No label means PUBLIC." | Unreviewed data gets broadly shared. | Use `UNCLASSIFIED/PENDING_REVIEW` with conservative interim handling rules. |
| "File/table name determines classification." | Sensitive info missed in payloads/logs without obvious names. | Discover and review actual content/data flows within authorized scope. |
| "Labeling it CONFIDENTIAL means protection is done." | IAM, APIs, and buckets may still leave access open. | Map labels to controls and test effective permissions. |
| "Encryption allows downgrading the label to PUBLIC." | Endpoints with keys or valid users can still expose data. | Retain content handling requirements; evaluate encryption as a separate control. |
| "Exported CSVs no longer fall under DB policies." | Copies lose labels, permissions, or TTL. | Propagate labels, owners, purposes, storage policies, and auditing. |
| "Aggregates are strictly anonymous." | Small groups or combined sources enable re-identification. | Evaluate re-identification contextually and approve reclassification. |
| "Tokens are masked in logs so logs contain no personal data." | IDs, IPs, queries, correlation IDs, and other details still link to individuals. | Inspect payloads, minimize data, and protect log sinks. |
| "Encrypted backups need no access restrictions." | Compromised accounts/keys can expose the entire source dataset. | Apply IAM, key management, retention, restore drills, and monitoring. |
| "Scanner PASS means no sensitive data exists outside the catalog." | Tools do not cover every location or format. | Cross-check discovery, sampling, and business sources. |
| "Source code is fixed so production risk is gone." | Live deployments, cloud policies, or old export files may still be misconfigured. | Verify runtime, remediation, and existing copies. |
| "An approved exception turns a control FAIL into PASS." | Reporting hides residual risk. | Record scoped/time-bound exceptions separately; re-test before confirming remediation. |

## 15. Case Study Exercise: Classifying Data When Adding a Reporting Feature

**Context:** A Spring Boot learning platform stores learner profiles, grades, course enrollments, and certificates. The product team releases an "Instructor Reporting" feature:

1. The grades table in the DB is labeled `CONFIDENTIAL`, but the exported CSV **has no classification metadata**.
2. The API only checks the `TEACHER` role without verifying class assignment; someone can change `courseId` to request another class's report.
3. The export worker writes CSVs to a bucket with broader read permissions than the DB. Download URLs remain valid longer than needed and have no revocation mechanism when an instructor loses assignment.
4. To debug export errors, the application logs the full payload containing learner IDs, grades, and email addresses.
5. The analytics team joins gradebooks with session attendance data, then labels the summary report `PUBLIC` because the full-name column was removed.
6. A production DB copy is moved to staging for testing without a clear owner or retention period.
7. The catalog dashboard still reports "100% classified" because it only counts tables in the primary DB.

### 15.1. Practical Requirements

1. Build a minimal inventory for **DB, API, queue/job, CSV, bucket, logs, analytics, backup, and staging**, identifying owners, data flows, and trust boundaries.
2. Propose classifications and attributes to preserve for each asset; explain why CSV copies or the staging DB do not automatically downgrade.
3. Write at least **five risk scenarios** covering confidentiality, integrity, privacy, data retention, or availability.
4. Redesign **class-scoped** authorization and a classification gate, including handling `RESTRICTED` or unlabeled data.
5. Define verifiable controls for object storage, download URLs, log payloads, queues, and aggregated analytics data.
6. Select at least **six positive/negative tests** and specify required evidence: API authorization, copy labels, runtime IAM, download expiry, logging, deletion, and re-identification review.
7. Draft **Claim - Argument - Evidence** for the assertion "gradebook data is only shared with authorized parties" and explicitly state what remains unproven.
8. Is the "100% classified" dashboard still trustworthy? Redesign the **population denominator** and metrics to cover copies and derived data.
9. If a CSV is discovered in a public bucket, determine the control status, required investigation, and roles to notify. Is there sufficient basis yet to declare an actual data breach?

### 15.2. Self-Check Guidance

- **Source metadata does not automatically propagate to CSVs, queues, logs, or staging**; propagation mechanisms and derived-data reviews are needed.
- `TEACHER` is a functional role and does not prove permission for a specific `courseId`; the server must check active assignment relationships.
- Buckets, download URLs, and worker IAM must be tested **independently of API permissions**; export files persisting after permission revocation pose a distinct risk.
- Removing full names from analytics data is **insufficient to prove anonymization**, especially for small learner cohorts or joined datasets.
- Log payloads containing gradebooks must be handled as sensitive data; `application.log` cannot be treated as low-tier internal data based on its filename.
- A "100%" result is only valid if the **full population** is defined, including copies and downstream receiving systems. Missing copies mean `INSUFFICIENT_EVIDENCE` for a comprehensive coverage claim.
- If a bucket is verified to allow unauthorized public read, that is a **FAIL** of the scoped control; determine the exposure window and investigate access without asserting someone downloaded the file unless evidence supports it.

## Summary

**Data classification** is a justified decision regarding **the protection level and handling conditions of each data asset** based on content, purpose, impact, and obligations. It is only effective when supported by **a reliable inventory -> taxonomy and owners -> labels/attributes -> propagation across data flows -> enforced security controls -> runtime testing/audits -> remediation and reassessment**. In **security assurance**, a `CONFIDENTIAL` label or a "classified" dashboard is only a fraction of the evidence; a credible conclusion must demonstrate that the data and **all in-scope copies** are actually accessed, transmitted, retained, and deleted in accordance with the corresponding requirements.
