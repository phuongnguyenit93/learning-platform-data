# Special category data

## 1. Concept and learning objectives

**Special category data** is a term commonly encountered in privacy governance—especially under the **European Union's General Data Protection Regulation (GDPR)**—referring to specific **groups of personal data requiring special processing conditions and safeguards**. They can reveal attributes carrying risks of discrimination, privacy intrusion, reputational harm, or severe impact on individuals if misused.

In the **Classification Levels** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, identifying special category data supports accurate sensitivity labeling and appropriate minimization policies. The module scope spans data inventory, defining usage purposes and sharing scope, masking, limiting collection, retention, deletion, and protecting logs, copies, and test data across the lifecycle.

One crucial point: **"special category" is a regulatory grouping under applicable law; "Confidential/Restricted" are protection labels defined by the organization**. The two classifications relate but are not interchangeable. Data outside the legal "special category" definition may still demand ultra-high protection—such as passwords or secret keys.

After this lesson, learners will be able to:

1. Recognize typical special category data groups and cases requiring contextual review.
2. Distinguish **regulatory data groups**, **internal classification tiers**, and **risk of a specific processing activity**.
3. Identify sensitive **direct, inferred, and derived** data, even without a personal name field.
4. Apply labels, elevation rules, sharing controls, and purpose-based minimization.
5. Design protections across APIs, analytics systems, logs, testing, backups, retention, and deletion.
6. Build an authoritative decision record, evidence, and review workflow when data sources or purposes change.

## 2. Which data groups can be special category data?

In the context of **GDPR Article 9**, special categories of personal data include data revealing or concerning:

| Group in GDPR context | Illustrative examples | Points to note |
| --- | --- | --- |
| **Racial or ethnic origin** | Declared field or data inferring an individual's ethnic origin | Do not collect merely for convenient customer segmentation; requires valid purpose and conditions |
| **Political opinions** | Records showing an individual's political views or activities | Even behavioral inferences can reveal sensitive information |
| **Religious or philosophical beliefs** | Information reflecting specific religious beliefs | A service preference choice can reveal beliefs depending on context |
| **Trade union membership** | Data identifying a person as a union member | HR files, fee deductions, or benefit groups can leave traces |
| **Genetic data** | Genetic traits obtained from sample analysis | May relate to biological relatives, not only the sample provider |
| **Biometric data for unique identification** | Facial or fingerprint templates processed to identify/authenticate a person | Ordinary portrait photos do not automatically fall here in every use; purpose and processing method decide |
| **Health data** | Diagnoses, treatment status, lab metrics linked to an individual | Can include info indirectly revealing health status |
| **Data concerning sex life or sexual orientation** | Private information on these topics | Unauthorized disclosure can cause severe harm |

The list above describes **GDPR terminology**, not a list automatically applicable in every country. Other legal frameworks and internal policies may categorize differently; for example, financial data, location, national IDs, or children's data may carry extra requirements even though they sit outside GDPR Article 9's exact list.

### 2.1. Easily confused groups

| Data type | Automatically special category under GDPR Article 9? | Practical handling |
| --- | --- | --- |
| **Passwords, tokens, API keys** | Not merely because they are secrets | Protect strictly as authentication secrets; never log or share unnecessarily |
| **ID numbers, emails, phone numbers** | Not automatically | Still identifiable data; classify by context and applicable requirements |
| **Payment history or banking data** | Not automatically | Can be highly sensitive, subject to separate regulations and policies |
| **Location and movement history** | Not automatically | Can infer clinics visited, beliefs, or private habits; evaluate inference potential |
| **Criminal convictions and offenses data** | Not in the same Article 9 group; GDPR has a separate article for this | Do not treat as "ordinary"; apply dedicated processing safeguards when needed |
| **Portrait photos** | Not necessarily | If processed biometrically to uniquely identify, evaluate under that category |
| **Children's data** | Not automatically by age alone | May trigger additional protection requirements per applicable laws and risk |
| **Aggregated statistical reports** | Depends on linkability to individuals | Must check overly small groups, overlapping queries, and re-identification risk |

**Never equate "not special category" with "free to publish."** For instance, an access token granting system control may demand the highest protection even though it is not health, union, or genetic data.

## 3. Sensitivity depends on both content and processing method

A system should not rely solely on column names to detect special data. There are at least three ways sensitive info appears:

1. **Direct:** a `medical_diagnosis` field explicitly states a diagnosis; `union_membership` records union status.
2. **Indirect or inferred:** participant lists for a specialized treatment program, models predicting health conditions, or behavioral classification outputs revealing sensitive traits.
3. **By combination:** appointment times, locations, and identifiers that look low-sensitivity alone can reveal an individual visited a medical facility or participated in a private activity.

### 3.1. Biometrics example

A portrait photo stored to display an avatar is personal data needing contextual protection. When that same photo is converted into a **biometric template** and processed to **uniquely identify** a user, the usage changes the risk nature and may fall under special category data under GDPR.

When inventorying, beyond a **biometric** tag, record the **purpose**: displaying a photo, one-to-one authentication, or one-to-many identification—because purpose affects data categorization and processing obligations. One cannot conclude solely from a `.jpg` extension or image size.

### 3.2. Derived health data example

A medical appointment app has these fields:

~~~json
{
  "appointmentId": "APT-204",
  "patientRef": "P-018",
  "department": "Specialist Unit",
  "appointmentTime": "2026-12-02T09:00:00+07:00"
}
~~~

Even without a diagnosis, **the clinic department or service type** can reveal health information when linked to a person. Replacing names with `patientRef` is **pseudonymization** in many scenarios and does not automatically make the data anonymous.

Classification teams must consider **what a recipient can reasonably infer**, even when the source substitutes codes for names. A statistics dashboard granular down to individuals or tiny groups can also leak derived data.

### 3.3. Public data and user-provided data

The fact that an individual shared sensitive info online **does not automatically allow** any organization to scrape, profile, join, and reuse it arbitrarily. Some regulations provide specific exemptions or conditions for data manifestly made public by the individual, yet teams must verify the **exact applicable conditions**, purpose, necessity, and processing scope.

**Being visible does not mean permitted for any purpose.** Classification and controls must follow impact if info is misused or disclosed to unauthorized parties, not merely whether a webpage is accessible.

## 4. Protection classification: from legal groups to internal labels

Organizations typically maintain label scales such as Public, Internal, Confidential, and Restricted. Labels reflect **consequences** if data is disclosed, altered, misused, or unavailable; special category tags reflect **data nature and regulatory processing conditions**. Both attributes should be managed **independently yet linked** in the catalog.

Example illustrative scale:

| Internal level | Label | General characteristics | Typical actions |
| --- | --- | --- | --- |
| **L0** | Public | Approved for publication, low disclosure impact | Protect integrity, manage versions and publish permissions |
| **L1** | Internal | Internal use only, limited disclosure impact | Restrict access by identity; no free sharing |
| **L2** | Confidential | Personal/business info that could cause significant harm if compromised | Task-based permissions, masking, protection at rest/in transit, export controls |
| **L3** | Restricted | Incidents could cause very severe harm, including many special data groups or critical secrets | Least privilege, specific approvals, strict auditing, limits on copies and recipients |

This is an **illustrative organizational framework for learning policy design**, not levels prescribed by GDPR. Organizations must define their own baseline floors and elevation rules while meeting specific obligations of applicable law.

### 4.1. Tiering rules for special category data

In a sample policy, a **strict default protection tier (e.g., L3)** can be set for special category data **linkable to individuals**, requiring owner and privacy/security case-by-case review rather than letting an engineer self-downgrade to build a report.

Determining the tier may depend on:

- **Impact on individuals:** risk of discrimination, stigma, financial/emotional harm, or loss of control over private info.
- **Identification and linkage:** direct names, surrogate IDs, mapping keys, metadata, or external sources enabling re-identification?
- **Scope and granularity:** single record, large dataset, long history, multi-dimensional data, or small-group data.
- **Purpose:** direct care delivery, regional statistics, or individual inference profiling.
- **Recipients:** attending physicians, dispatch systems, technology vendors, advertising teams, or other third parties.
- **Mandatory conditions:** legal obligations, contracts, internal policies, and constraints that cannot be bypassed by business approval alone.

**Use the highest substantiated impact dimension** to assess protection level. Encryption, access controls, and internal network storage reduce risk in one scenario but **do not alter the inherent nature of the source data**.

### 4.2. Separate evaluation for derived data

For a monthly count table of healthcare service users:

- If rows/columns, filters, or tiny groups still enable identifying or inferring an individual, continue treating it as sensitive person-linked data.
- If sufficiently aggregated, reasonable linkability removed, and approved per policy, the output dataset can be assigned its own label.
- If mapping keys remain elsewhere, pseudonymized tables generally remain **personal data**, because reverse linkage exists.
- If granularity increases or external sources are joined, **re-evaluate labels and purposes**, even if the table previously held a lower tier.

## 5. Special category data and processing conditions

In the GDPR context, processing **Article 9** categories generally falls under a **dedicated prohibition regime with specific exceptions**, while still requiring a **lawful basis under Article 6** where applicable. One cannot merely write "business interest" in a ticket and assume special category processing is allowed.

Regulated condition examples may involve explicit consent in suitable circumstances, legal obligations, protecting vital interests under defined conditions, healthcare provision, substantial public interest, or research with mandatory safeguards; **each condition carries its own requirements**. Never pick exceptions simply because their names sound close. Processing involving employment, health, public data, or research must have scope and applicability confirmed by competent authorities/teams.

In Vietnam or other jurisdictions, **definitions of sensitive personal data, processing bases, and protection duties may differ**, and can evolve with current legislation. Technical designs should therefore store **references to approved legal reviews for the exact applicable jurisdiction**, rather than hardcoding one country's exception list globally.

### 5.1. Four decisions that must not be merged into one

| Decision | Question | Who checks in a typical workflow? |
| --- | --- | --- |
| **Is processing needed?** | Is the purpose specific, is the field genuinely needed, and is there a less data-heavy option? | Business owner, data steward, data owner |
| **Is processing permitted?** | Are legal bases, special conditions, notices, or applicable obligations satisfied? | Privacy/legal/compliance and competent authorities |
| **What protection level is needed?** | What harm occurs if disclosed or misused? | Data owner with security and steward |
| **Who gets actual access?** | On the current request, do identity, role, purpose, and record match scope? | IAM/API policies, application, and custodian |

**Individual consent**, even when valid in a given situation, **does not replace** minimization, system security, purpose limitation, or other obligations. Similarly, data owner approval cannot create a valid legal basis on its own.

### 5.2. Impact assessment and large-scale processing

When activities pose high risk, organizations may need data protection impact assessments or equivalent processes under applicable rules. Warning triggers include: large-scale processing of special data; joining multiple sources for inference; monitoring, profiling, or making decisions significantly affecting individuals; sending data to multiple vendors; moving storage regions or introducing new purposes.

An impact assessment is a **process to identify, mitigate, and document risk**, not a license to bypass processing conditions. If residual risk exceeds acceptable thresholds or mandatory conditions are unmet, adjust the activity or escalate to proper authority before launch.

## 6. Inventory: detecting special data at both field and flow levels

The starting point is the **data inventory**: systems, logical data, sources, tables/fields, APIs, copy points, owners, purposes, and recipients. A note stating "health data exists in database A" does not prove the same data is absent from logs, queues, backups, or reports.

### 6.1. Commonly overlooked locations

| Location | How special category data can appear | What to verify |
| --- | --- | --- |
| **Source database** | Health info, lab results, biometrics, and identifiers | Which columns hold data, labels, permissions, retention |
| **APIs and webhooks** | Over-broad payloads accidentally sending diagnoses to unneeded callers | Field contracts, roles, record scopes, recipients |
| **Logs and tracing** | Requests/responses, error reports, headers, or queries holding sensitive info | No-log rules, source redaction, storage/archives |
| **Caches, queues, DLQs** | Temporary copies outliving sessions; uncleaned error payloads | TTLs, payload read permissions, retries, and cleanup |
| **BI, analytics, AI models** | Derived datasets predicting health or inferring sensitive traits | Necessity, decision models, re-identifiability |
| **Search indexes / embeddings** | Indexes of sensitive records or files holding personal names | Query permissions, source linkage, deletion, and output checks |
| **Test environments** | Production snapshots placed in staging | Synthetic data, test secrets, durations, and exceptions |
| **Backups and archives** | Full copies including data deleted at source | Restore permissions, lifecycle, storage region, and post-restore plan |
| **Third parties** | Support SaaS, analytics services, infrastructure providers | Contracts, purpose, storage location, subprocessors, onward sharing, deletion |

### 6.2. Illustrative data flow diagram

~~~mermaid
flowchart TD
    INPUT[User provides appointment details] --> APP[Intake application]
    APP --> DB[(Health records: restricted label)]
    DB --> CARE[Authorized specialist functions]
    APP --> EVENT[Logs: request ID and status]
    DB --> AGG[Verified aggregation processing]
    AGG --> BI[Statistics: no personal identifiers]
    DB --> BACKUP[(Backup with expiration schedule)]
    SYN[Synthetic data] --> TEST[(Test environment)]
    DB --> DELETE[Delete/de-identify when eligible]
~~~

This diagram shows the **intended** architecture. In deployment, test that logs contain no raw health payloads and BI genuinely prevents individual inference. Every copy or recipient must appear in the data map, even if temporary.

## 7. Metadata template for special category data

Never insert real sensitive information into a data catalog to "prove a label." The catalog needs only **descriptions of data category, scope, source, and evidence**. Below is an illustrative schema:

~~~yaml
asset_id: care.appointment_detail
display_name: "Information for specialized appointment scheduling"
data_owner: clinical-operations-owner
data_steward: clinical-domain-steward
technical_owner: care-platform-team
environment: production
personal_data: true
special_category:
  category: health_data
  applies: true
  jurisdiction_review_ref: approved-applicable-rules-review
internal_classification: RESTRICTED
classification_reason: >
  Information is linkable to an individual and may reveal
  use of healthcare services.
fields:
  - name: patient_ref
    purpose: identify_own_appointment
    linkage_risk: true
  - name: department
    purpose: route_appointment_to_appropriate_service
    reveals_sensitive_context: true
  - name: appointment_time
    purpose: schedule_appointment
    linkage_risk: true
approved_purposes:
  - schedule_and_manage_appointment
permitted_recipients:
  - role: authorized-scheduling-staff
    record_scope: assigned_appointments_only
  - role: authorized-clinical-team
    record_scope: assigned_patient_care_only
processing_condition_review_ref: approved-purpose-and-legal-review
controls:
  - server_side_field_and_record_authorization
  - audit_access_without_sensitive_payload
  - encryption_and_managed_key_access
  - restricted_export
  - synthetic_data_for_test
retention_rule_ref: approved-care-record-retention
deletion_workflow_ref: approved-care-erasure-workflow
storage_locations:
  - care-primary-db
  - care-controlled-backup
review_triggers:
  - new_purpose
  - new_recipient
  - new_sensitive_field
  - changed_retention
  - model_inference_added
~~~

Strings like `approved-purpose-and-legal-review` and `approved-care-record-retention` are **example references** only. In live systems, they must point to valid assessment records, including jurisdiction and decision version. The template does not demonstrate approval or legal compliance has already occurred.

### 7.1. Multi-dimensional tagging instead of a single flag

A field like `department` can carry:

- **Category tag:** `health_data` or `potentially_health_revealing`.
- **Internal protection level:** `Restricted`.
- **Purpose tag:** `schedule_and_manage_appointment`.
- **Scope tag:** `assigned_appointments_only`.
- **Control tags:** `suppress_in_logs`, `mask_in_support_ui`, `no_test_copy`.
- **Review status:** `confirmed`, `pending_review`, or `requires_privacy_review`.

This structure governs **why data is processed**, rather than merely noting `sensitive=true` on a column. Tags must follow data where it is **transformed and copied**, not only the source table.

## 8. Purpose-based minimization of special data

For special category data, prioritizing **not collecting, not copying, not sharing, or not storing unless necessary** delivers major protective benefits. Examine each dimension:

| Minimization dimension | Question | Illustrative approach |
| --- | --- | --- |
| **Collect at all?** | Does the feature strictly require this health detail? | Do not ask for diagnosis if booking only needs time and service type |
| **How granular?** | Is a verification result needed, or the original document? | Return eligibility status rather than the full record |
| **How many records?** | Does the user need all records or only assigned ones? | Scope by handler, individual, tenant, and time |
| **Who receives it?** | Do support, BI, or vendors need that field? | Split DTOs; hide details by task |
| **Where is it kept?** | Must it go to logs, caches, dashboards, staging? | Do not log payloads; use mock data for tests |
| **How long is it kept?** | Have purpose, record obligations, or recovery windows ended? | Separate retention per original and copy types |

**Minimization does not mean deleting data needed for care, safety, reconciliation, or retention obligations.** Every decision requires purpose, processing basis, and an accountable owner. Yet data needed inside a specialist clinic does not automatically belong in operational dashboards or test environments.

### 8.1. Example of splitting APIs by task

An appointment coordination team only needs:

~~~json
{
  "appointmentId": "APT-204",
  "appointmentTime": "2026-12-02T09:00:00+07:00",
  "checkInStatus": "PENDING"
}
~~~

Meanwhile, authorized clinical staff may need additional health details for the exact assigned record and task. The **server** must verify permissions before returning extra fields; hiding fields on the frontend after receiving the full payload does not reduce data across intermediaries like browsers, proxies, logs, or caches.

### 8.2. Analytics and re-identification risk

For reports counting appointments by specialty, counts can be aggregated by month or region with identifiers dropped. However, when groups are too small or overlapping filters are allowed, statistical counts can still reveal an individual's history. Evaluate anti-inference techniques, viewer scope, export rights, and retention periods.

**Pseudonymization** swaps direct identifiers for codes while remaining linkable; **anonymization** requires assessing re-identification risk in context. Never claim "anonymized" merely for hashing emails, dropping names, or rounding timestamps.

## 9. Corresponding technical safeguards

No single mechanism fits all cases. The following table maps risks to measures:

| Risk | Recommended control | What to verify |
| --- | --- | --- |
| **Staff accessing unassigned records** | Least privilege, assignment relation checks, record limits | Tests confirming unauthorized users cannot read records |
| **APIs returning excess fields to consumers** | Purpose-driven DTOs, server-side field projection, contract tests | Payloads exclude prohibited sensitive fields |
| **Leakage at rest or in transit** | Appropriate encryption, separate key/secret management, service account controls | Decryption permissions, transit paths, operational configs |
| **Logs or traces storing raw data** | Drop payloads/secrets at source, redaction, block uncontrolled debug | Test error paths, tracing, archives, and log access |
| **Bulk exports** | Dedicated export permission, quotas, approvals, anomaly monitoring | Export logs, record limits, recipients, and temp files |
| **Statistical re-identification** | Suitable aggregation, small-group and overlapping-query checks | Probe queries or source combinations that could infer |
| **Copying production to test** | Synthetic data, separate test accounts/secrets | Staging inventory and sensitive-content scans |
| **Backups lingering too long** | Expiration schedules, restore authorization, source-equivalent protection | Lifecycle, restore accounts, and recovery tests |
| **Use past end of purpose** | Purpose-based retention, deletion/de-identification, revoke access | Deletion job results, caches/indexes/downstream/partners |
| **Third-party misuse out of scope** | Contractual terms, pre-sharing review, data and onward-sharing limits | Recipient records, copies, and end-of-contract handling |

### 9.1. Pseudocode for purpose-based authorization

~~~python
def can_read_sensitive_record(actor, record, context, policy):
    if not actor.is_authenticated:
        return False
    if not policy.is_active_and_approved:
        return False
    if not policy.legal_and_privacy_review_is_valid:
        return False
    if context.purpose not in policy.allowed_purposes:
        return False
    if actor.role not in policy.allowed_roles:
        return False
    if actor.tenant_id != record.tenant_id:
        return False
    if not actor.is_assigned_to(record.subject_ref):
        return False
    return True

def build_scheduling_response(actor, appointment, context, policy):
    if not can_read_sensitive_record(actor, appointment, context, policy):
        raise PermissionError("Access denied")
    # Provide only the fields serving the coordination task.
    return {
        "appointmentId": appointment.public_id,
        "appointmentTime": appointment.start_time,
        "checkInStatus": appointment.check_in_status,
    }
~~~

This is **control pseudocode**, not an automated legal decision engine. The variable `legal_and_privacy_review_is_valid` must come strictly from **decisions verified by competent authorities/teams**; clients must never pass `true` or self-assert `purpose` to bypass policy. Real implementations must handle multi-tenancy, emergency access, export paths, background jobs, and auditing without writing sensitive data to logs.

### 9.2. Emergency access cases

Some operations may require a **break-glass** mechanism for genuine emergencies. It must never serve as default broad read access. If permitted by the organization, document activation conditions, eligible roles, time limits, monitoring level, mandatory justification, post-hoc review, and applicable obligations. Never infer every emergency claim is valid just because an app has an "Emergency access" button.

## 10. Lifecycle of special category data

### 10.1. Collection and purpose recording

Before adding a special-category field, ensure a **specific purpose**, necessity evidence, reviewed processing conditions, owner, and implementer. Assess whether a boolean result, lower granularity, or isolated component suffices. Do not put "might be useful later" fields onto mandatory forms.

### 10.2. Storage and permissions

Separate permission groups by role and context; for high-severity datasets, special limits may apply to bulk exports, admin queries, and backup restores. Enforce access **at the server** and per record; do not rely solely on on-screen masking.

### 10.3. Sharing and integrations

Every recipient needs a **purpose, suitable basis/conditions, field/record scope, and retention duration**. If a third-party service only needs to know "appointment confirmed," do not pass health details along. Account for SaaS-created copies, support logs, processing regions, and onward sharing.

### 10.4. Logs, caches, and queues

Observability tools are rarely designed to hold raw health data. Logs should favor request IDs, event types, error codes, and durations; caches/queues should hold minimal payloads with appropriate TTLs. If sensitive info accidentally enters logs, **halt emission, determine scope, restrict access, and handle existing records** per incident workflow and retention policy.

### 10.5. Backups and test environments

**Backups** containing special data need source-equivalent protection, restore permissions, and expiration schedules. If immutable backups do not support immediate selective deletion, maintain a management plan through expiration and prevent restores from silently reviving deleted data without control.

**Testing** should use synthetic data or test suites generated around expected distributions and edge cases. Never put real credentials or production snapshots holding health data into staging by default. Exceptions, if any, require rationale, authority, scope, data reduction, and clear deletion deadlines.

### 10.6. End of processing and deletion

When purposes end and no retention duty remains, delete or de-identify per policy and applicable requirements. Inspect **databases, caches, search indexes, export files, analytics stores, logs, backups, and partner endpoints**. Never declare completion if rows were only deleted in the primary table while copies remain usable out of scope.

## 11. Review workflow when special data is detected

A practical operational workflow:

~~~mermaid
flowchart TD
    A[Detect field or data source] --> B{Could it reveal sensitive attributes?}
    B -->|Unclear| C[Flag for review; temporarily restrict sharing]
    B -->|Yes| D[Determine category and personal linkability]
    B -->|No| E[Assess standard protection label]
    C --> D
    D --> F[Define purpose and necessity]
    F --> G[Verify processing conditions and authority]
    G --> H{Permitted and necessary?}
    H -->|No| I[Do not collect/use; recall or dispose per workflow]
    H -->|Yes| J[Classify, label, and design controls]
    J --> K[Test API, permissions, logs, backups, retention, test]
    K --> L[Approve deployment and store evidence]
    L --> M[Monitor; re-review on purpose/flow changes]
~~~

### 11.1. Responsibilities by role

| Role | Primary responsibility |
| --- | --- |
| **Data owner** | Accountable for usage scope; approves labels and sharing within delegated authority |
| **Data steward** | Maintains inventory, category tags, purposes, sources, lineage, and review evidence |
| **Business / Product owner** | Explains why processing is needed, required outputs, and lower-data alternatives |
| **Privacy / Legal / Compliance** | Determines jurisdictional requirements, special processing conditions, and other duties |
| **Security** | Evaluates impact, risk, access controls, exposure, and incidents |
| **Engineering / Custodian** | Enforces labels and policies across APIs, DBs, logs, backups, tests, deletion; provides test evidence |
| **Data recipient** | Complies with approved purpose, scope, duration, and onward-sharing limits |

If product demand conflicts with a mandatory condition, **deployment must wait for resolution by the proper authority**. Never use data owner approval to override protection duties or use an "internal" label to downplay data impact.

### 11.2. Events requiring re-assessment

- Adding a new field that could reveal health, religion, opinions, or other special-category info.
- Changing image/voice/face processing from display to biometric recognition.
- Adding a model inferring sensitive traits from behavioral data.
- Sending data to SaaS/partners, opening APIs, or expanding export permissions.
- Combining multiple sources or opening report filters to very small groups.
- Changing storage location, user audience, retention policy, or deletion workflow.
- Discovering sensitive data in logs, exports, old backups, or staging.
- Regulatory changes or security/privacy incidents.

## 12. Common mistakes

| Mistake | Why it is wrong | Proper approach |
| --- | --- | --- |
| "Labeled Internal, so health data needs no review" | Internal labels may understate impact and processing conditions | Attach category tags, elevate per policy, verify conditions |
| "This is only a patient ID, not personal data" | Codes can link to individuals via other sources | Assess re-identifiability and mapping store permissions |
| "Every photo is special category biometric" | Must evaluate processing method and unique identification purpose | Distinguish ordinary photos from biometric templates for ID |
| "Financial data isn't in Article 9, so it isn't sensitive" | Legal categories and internal protection tiers are separate axes | Assess impact and separate obligations |
| "If users consented, we can keep data forever" | Consent does not waive purpose limits, retention, or other conditions | Verify basis/conditions, retention, and deletion duties |
| "Hashing names or emails means anonymous" | Can still be re-linked or inferred | Distinguish pseudonymization from anonymization |
| "It's encrypted, so we can export to any team" | Teams with decryption rights and destinations can still leak it | Restrict fields, records, purposes, and recipients |
| "Only source data needs labeling" | Logs, caches, backups, and derived data can remain sensitive | Track lineage and assess each copy |
| "Tests need accuracy, so copy production" | Most test cases can run on synthetic data | Synthetic data by default; controlled exceptions |
| "BI only has aggregates, so it's definitely public" | Small groups and repeated queries can reveal specific people | Assess inference and approve output label |

## 13. Hands-on scenario: appointments and operational efficiency analytics

**Context:** A medical booking platform has an `appointments` table storing patient ID, full name, contact info, specialty, appointment time, and booking notes. A BI team wants to copy the entire table to an external SaaS to view **monthly appointment counts by specialty**. Operational APIs also log full payloads on errors, and staging uses production snapshots. The product team argues there is no `diagnosis` field, so the data is ordinary and needs no special review.

Answer:

1. Which fields or combinations could reveal health information, directly or indirectly?
2. How should source data and copies be classified/tagged in a sample policy?
3. Do full names, phone numbers, patient IDs, and booking notes need to go to BI?
4. What conditions must be clarified before sharing with the SaaS?
5. How should logs, staging, retention, backups, and deletion operations be fixed?
6. What test evidence proves controls are working?

### 13.1. Guided answer

**Identification:** specialty linked to a patient and booking notes can reveal health status or care needs, even without a `diagnosis` column. Patient IDs remain personally linkable. Assess both direct fields and inference via timestamps, departments, or external data.

**Classification:** attach `health_data` or `potentially_health_revealing` category tags per review; apply strict protection tiers for person-linked records in the illustrative policy model. Backups, exports, snapshots, or logs holding the same data need commensurate controls. Aggregated outputs are re-evaluated separately after checking inference risk.

**BI minimization:** calculate monthly/specialty appointment counts at the source tier or an authorized environment; send only metrics needed for the dashboard. Check for overly small groups. Do not send names, phone numbers, patient IDs, or notes if the business output does not need them.

**Sharing conditions:** specific purpose, necessity assessment, internal approval, processing conditions per applicable regulation, identified recipient, storage location, access permissions, onward sharing, retention/deletion, and matching safeguards. Do not assume a standard SaaS agreement satisfies all obligations.

**Lifecycle protection:** stop logging payloads and remediate exposed log records per workflow; use synthetic data for staging and keep no real secrets; control exports and backups with appropriate retention; delete/de-identify when purpose and retention duties end, covering caches, indexes, and copies.

**Evidence:** contract tests for BI datasets, tests showing no sensitive payloads in error logs, role/record-scope permissions, staging data inventory, backup/lifecycle configs, and deletion verification results. Anything pending approval must stay flagged pending without granting new access.

## 14. Special category data classification checklist

- [ ] Checked **applicable legal definitions in the exact jurisdiction** and potentially relevant data groups.
- [ ] Examined **direct, inferred, joined, and derived data**.
- [ ] Separated **category tags** from internal protection labels and processing risk scores.
- [ ] Determined identifiability/re-identifiability, scale, granularity, and incident consequences.
- [ ] Recorded **specific purpose**, business necessity, and lower-data alternatives.
- [ ] Processing conditions/bases and authorities verified per applicable requirements.
- [ ] Identified data owner, steward, technical owner, and recipients.
- [ ] APIs, background jobs, and exports verify roles, records, purposes, and permitted fields.
- [ ] Logs/tracing exclude special payloads or unneeded secrets; error paths tested.
- [ ] Analytics data checked for small-group and data-combination inference risks.
- [ ] Staging/testing prefer mock data; real copies inventoried with owners.
- [ ] Retention, deletion, and backups have location-appropriate policies, including recovery.
- [ ] Evidence, review dates, change triggers, and incident response workflows exist.

**Remember:** special category data must be recognized by **information type, ability to reveal personal traits, and genuinely applicable regulations**. Good policies manage special data groups, internal sensitivity levels, processing purposes, and access controls in parallel. When data is genuinely necessary and permitted to process, limit fields, recipients, copies, and lifetime; everywhere data remains must be protected and verifiable throughout its lifecycle.
