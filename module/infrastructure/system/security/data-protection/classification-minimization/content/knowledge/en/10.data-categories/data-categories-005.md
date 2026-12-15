# Health data: Classifying and Minimizing Health Data

> **Chapter:** Data Categories  
> **Scope:** Identifying health data, assessing sensitivity levels, and defining processing purposes; implementing collection limits, access control, masking, retention, and deletion while protecting APIs, logs, copies, and test data across the entire lifecycle.

## Learning Objectives

After this lesson, learners can:

1. Explain **health data** from a data protection design perspective, including direct information, inferred information, and linked data.
2. Distinguish **health data category** from **sensitivity classification level**, **identifiability**, **processing basis**, and **processing purpose**; avoid mechanical labeling by field name.
3. Inventory health data sources such as care records, measurement results, device logs, appointments, APIs, logs, events, analytics, backups, and test environments.
4. Map each purpose to a set of fields, granularity, recipients, and lifespan that is **sufficient yet not excessive**.
5. Assess risks from data exposure, inaccurate data, lack of availability, and re-identification potential; propose appropriate controls at each stage.
6. Draft API contracts, field-level/record-level authorization, masking, retention policies, and testing mechanisms for health data.
7. Explain the limitations of pseudonymization, tokenization, aggregation, and synthetic data; know when to escalate to owners or specialized teams for review.

## 1. What is health data?

**Health data** is data related to an individual's physical or mental health status, care, examination, treatment, monitoring, or health-related outcomes, depending on how the data is created, combined, and used. In data classification and minimization, what matters is not merely whether a field is named `diagnosis` or `medical_record`, but **what the data reveals or allows inferring about an individual**.

Examples:

- Lab test results linked to a patient are clearly health-related information.
- An `appointment_date` record at a specialty clinic can reveal health context when combined with identity, service type, or facility location.
- Heart rate, sleep, and activity levels from a wearable device can be health data in a health-monitoring activity; similar measurements in another context must be evaluated by content and context.
- A risk score or model inference can disclose a health condition even if the system stores no raw diagnosis.

**Do not equate all data inside a hospital with health data**: service error codes, CPU load metrics, or a routine equipment purchase invoice might not directly describe health status. However, metadata such as timestamps, locations, service codes, department names, or record IDs can become sensitive when linked to an individual.

### 1.1. Why Does This Data Category Require Special Attention?

If health data is misused or disclosed beyond its purpose, data subjects may face privacy harm, stigma, discrimination, psychological distress, or safety risks. If data is tampered with or unavailable when needed, systems may drive inappropriate care or support decisions. Therefore, alongside **confidentiality**, both **integrity** and **availability** must be evaluated.

A `health_data` label merely identifies content; **a label alone does not block access, guarantee accuracy, or determine retention duration**. Effective control requires binding the label to purpose, permissions, sharing boundaries, enforcement mechanisms, and verification workflows.

## 2. Typical Health Data Subcategories

The following table uses an illustrative taxonomy. Organizations must adapt it to their service types, applicable regulations, and actual data.

| Subcategory | Examples | Key Points When Classifying |
| --- | --- | --- |
| **Conditions and medical history** | Medical history, recorded conditions, symptoms, allergies | High sensitivity when tied to identity; requires integrity controls |
| **Diagnoses and clinical assessments** | Professional conclusions, clinical notes, health evaluations | May contain free text and third-party information |
| **Lab tests and measurements** | Lab results, blood pressure, heart rate, vital signs | Must preserve measurement context, units, timestamp, and source |
| **Treatment and interventions** | Treatment plans, prescriptions, procedure records | Risk if altered or missing in relevant workflows |
| **Mental health** | Counseling records, psychological notes, support status | High privacy impact; restrict specific recipients |
| **Genetic/biological data** | Genetic analysis results, related samples/markers | Can reveal info about relatives; hard to remediate if exposed |
| **Biometric data** | Biometric features processed for identification or health inference | Distinguish use for identification vs. inferring health status |
| **Device/app data** | Measurement device logs, heart rate, activity, sleep | Sensitivity can escalate through time series and inference |
| **Care service usage** | Appointments, specialty name, visits, consultation sessions | Metadata can reveal the type of care received |
| **Care-related financial data** | Claim details, service codes, payment records | Combining financial details with service type can reveal health status |
| **Inferred/predicted outputs** | Risk flags, model scores, care cohorts | Sensitivity does not automatically drop just because data is algorithmic |
| **Communications and uploaded documents** | Health support chats, referral letters, images/records | Unstructured data can hold unexpected sensitive fields |

A single record may span multiple categories—for example, a lab record includes **timestamp**, **result**, **identity**, **performing facility**, and **reader**. Table-level labels provide orientation but are often insufficient for field-level or recipient-level control.

## 3. Direct, Derived, and Inferred Health Data

Classifying solely by directly entered fields overlooks data created during analysis.

### 3.1. Direct

Information provided by users, authorized staff, or devices whose content relates to health: measurement values, symptom notes, prescription records, and care records.

### 3.2. Derived

Data transformed from an original source, such as total counts of monitoring checks, delta between two measurements, or a "needs further review" status. **Derived does not automatically mean anonymous**: reference codes, record links, or combined attributes can still point to one person.

### 3.3. Inferred

Information predicted or deduced from behavior, service usage, location, search queries, activity sequences, or other input variables. Not storing a `diagnosis` column does not guarantee outputs reveal nothing about health.

```mermaid
flowchart LR
    A[Input data: measurements / visits / activity logs] --> B[Transform, aggregate, or model]
    B --> C[Derived or predicted output]
    A --> D[Identity / reference code / other links]
    C --> E{Can it link to a person and reveal health info?}
    D --> E
    E -->|Yes or unclear| F[Assess label, purpose, permissions, and risk]
    E -->|Risk assessed as low| G[Apply commensurate controls]
```

Do not automatically downgrade a label after hashing, tokenizing, or turning a diagnosis into a `true/false` flag. A flag can still disclose sensitive information when paired with an identifier, or serve as a critical health indicator when used in decision-making.

## 4. Distinguishing Health Data Category from Legal and Security Concepts

| Term | Question It Addresses | Notes |
| --- | --- | --- |
| **Health data** | What does the data say about health or care? | Categorization by content and context |
| **Personal data** | Does it relate to an identified or identifiable person? | Pseudonyms or indirect linkability must still be evaluated |
| **Special-category / sensitive data** | Does an applicable legal framework impose heightened requirements? | Criteria and conditions depend on jurisdiction and system |
| **Protected health information (PHI)** | Does a specific framework treat this as protected health info? | Do not impose one country's terminology onto every system |
| **Classification level** | How severe is the impact of exposure, alteration, or misuse? | May be Confidential/Restricted per internal taxonomy |
| **Processing purpose** | What task is the data used to accomplish? | Must be explicitly defined, never inferred from data type |
| **Legal/policy basis** | What condition permits or requires processing? | Not automatically satisfied just because the organization provides care |
| **Authorization** | Which actor may read/write/share the record in what scenario? | Broad roles do not replace record- and purpose-scoped permissions |

Some legal frameworks, such as GDPR, treat an individual's health data as a special category with specific processing conditions; in the US context, the PHI concept falls under HIPAA scope. These examples merely distinguish **concepts**; they do not determine which laws or legal bases apply to a specific organization.

In real deployments, verify **territorial scope, legal roles, activity types, applicable regulations, and exceptions** with specialized teams. Do not attach a `health` label and assume all processing is lawful, nor assume user consent alone permits unlimited data usage.

## 5. Assessing CIA Impact of Health Data

Good design evaluates **confidentiality, integrity, and availability** simultaneously.

| Property | Typical Incident | Consequences to Consider | Directional Controls |
| --- | --- | --- | --- |
| **Confidentiality** | API returns lab results to another account | Health status exposure, privacy violation | Record-level authorization, minimal output, bulk-export restrictions |
| **Integrity** | Measurement altered or matched to wrong person | Decisions made on false information | Source verification, versioning, write controls, auditing, consistency checks |
| **Availability** | System blocks needed data during an authorized workflow | Delayed handling or missing critical context | Redundancy, recovery, error monitoring, safe fallback when data is missing |
| **Purpose misuse** | Care data diverted to advertising without review | Usage beyond expectations and approved scope | Purpose isolation, consumer restrictions, egress checks |
| **Linkage/re-identification** | "Name-stripped" dataset retains codes, rare dates, unique traits | Information re-linked to an individual | Linkage risk assessment, coarsening, release restrictions |
| **Lifecycle drift** | CSVs, logs, backups, DLQs, and tests keep data past need | Expanded exposure surface and deletion gaps | Copy inventory, per-store retention, verification |

Do not invent a blanket rule like "all health data is Restricted" unless organizational taxonomy genuinely dictates it. Labels must reflect impact, identifiability, scale, subjects, context, regulations, and documented assessments. High-sensitivity fields may require strong integrity and availability controls **in addition to** confidentiality safeguards.

## 6. Where Should Health Data Be Inventoried?

Health data is usually more scattered than a single `patients` table. Inventorying must trace **sources, transformation paths, and copies**.

| Origin / Storage Location | Examples | Inventory Questions |
| --- | --- | --- |
| Primary records | Profile tables, exam results, measurement records | Which fields are health-related, who owns them, permissions, and retention? |
| APIs/portals | Record lookup endpoints, result downloads | Which fields are returned per role and state? |
| Integration systems | Messages, partner APIs, record exchanges | What are recipients permitted to fetch; do they keep copies? |
| Devices and apps | Telemetry, wearables data, device files | Accuracy, frequency, source, and lifespan? |
| Communication channels | Chats, emails, tickets, attachments | Is there unlabeled health content? |
| Analytics/warehouse | Analytical tables, cohorts, reports | Are there individual rows, inferred metrics, small groups, or links? |
| Logs/traces | Request bodies, exceptions, correlation IDs | Are raw values or sensitive linkable IDs captured? |
| Caches/events/DLQs | Query results, retry payloads | TTL, consumers, replays, and spawned copies? |
| Backups/archives | Snapshots, object versions, file exports | Permissions, retention schedules, restores, and deletion procedures? |
| Dev/test/staging | Fixtures, snapshots, crash dumps, CI artifacts | Is real data present, who has access, when is it purged? |

### 6.1. Inventory Metadata Template

```yaml
# Illustrative data; not a mandatory configuration.
asset_id: prod/health/observations/measurement_value
environment: production
data_category: health.measurement
potential_identifiability: linkable_to_person
classification:
  level: restricted
  state: requires_owner_confirmation
processing:
  purpose_id: APPROVED_HEALTH_MONITORING
  owner: health_service_data_owner
  allowed_recipients:
    - assigned_care_team
  required_field_contract: approved_measurement_projection
lifecycle:
  retention_rule_ref: reviewed_health_record_schedule
  copies_review_required: true
evidence:
  source: catalog_and_schema_review
  last_verified: pending
```

This record is **not yet fully confirmed**, as reflected by `state` and `last_verified`. Do not fill in guessed retention days or legal bases. Inventories should use asset identifiers and metadata; never attach real people's names, results, or documents to describe data types.

### 6.2. Discovery Scanning Is Also Data Processing

Scanners can suggest labels from schemas, column names, format patterns, and content. However, free text, images, or inferred outputs can be missed. Scanners must have restricted permissions and read volumes, prioritize metadata, and avoid sending raw data to external scanning services unnecessarily. False positives and false negatives require an owner-review mechanism rather than treating automated output as conclusive.

## 7. Defining Clear Purposes Before Selecting Fields

The health data category alone does not specify **why data is used**. Separate example purposes:

1. Display booked appointments to authorized persons.
2. Provide necessary measurement/observation data to staff assigned to a care task.
3. Send notifications about a selected appointment.
4. Aggregate service utilization over time for capacity planning.
5. Investigate technical errors or check unauthorized access.

Each purpose has different fields and recipients:

| Purpose | Potentially Sufficient Fields | Fields Not Needed by Default |
| --- | --- | --- |
| Appointment reminder | Appointment ID, time, chosen contact channel, notification info | Lab results, diagnoses, full medical history |
| Viewing own appointments | Relevant appointment details and status | Other people's records, clinical data outside the feature |
| Viewing assigned observations | Only relevant observations, units, timestamps, source, and needed context | Entire records across all specialties if unrelated to the duty |
| System load statistics | Counts by period, group, and safe aggregation level | Granular rows with identifiers |
| API error diagnostics | Request reference, error code, timestamp, operation type | Raw bodies, health results, tokens, or clinical notes |
| Software testing | Synthetic data covering normal/edge scenarios | Raw production copies or real patient record images |

Actual scope must be confirmed by domain specialists; a user may need more detailed data for a legitimate task, yet **that does not grant access to every system or every employee**.

### 7.1. Sufficient Yet Non-Excessive Datasets

Minimization is not merely stripping every sensitive field. If a task requires a measurement value alongside its unit, timestamp, and source, passing only the number without context can cause misinterpretation. Similarly, if an alert detail is genuinely needed for an active task, deleting it prematurely can cause unintended harm.

Check: *If this field is removed, can the function still execute accurately, safely, and within approved scope? Would a status, region code, count, or partial value suffice?*

## 8. Constraining Collection at Ingress and Storage

### 8.1. Distinct Input Schemas per Business Operation

A booking API does not need to accept an entire health profile:

```json
{
  "serviceRef": "SERVICE-DEMO-01",
  "preferredSlot": "2026-01-15T09:00:00Z",
  "notificationChannel": "IN_APP"
}
```

This is synthetic data. In real systems, the server must determine the user from the authenticated identity and check booking rights and service state. A client sending `purpose=care` does not prove all extra fields are needed.

Control requirements:

- Enforce per-feature schema/DTO allowlists and reject extra fields.
- Avoid requesting medical history, diagnostic files, or ID documents "for possible future use."
- Collect additional info only at steps and conditions with confirmed need.
- Limit upload sizes, accepted formats, temporary file retention, and details returned in errors.
- Keep health data out of URLs/query strings, validation logs, and public error messages unless strictly required.
- Separate free-text inputs from operational metadata; never `log(request)` or `toString()` full entities.

### 8.2. Task-Scoped Queries and Projections

Instead of fetching every profile column, an appointment list query can select only required fields:

```sql
-- Illustrates projection principle; authorization conditions must
-- come from a trusted source in the application/database.
SELECT appointment_ref, scheduled_at, service_display_name, status
FROM appointments
WHERE patient_account_id = :authorized_patient_account_id
  AND scheduled_at >= :from_time
ORDER BY scheduled_at;
```

`:authorized_patient_account_id` must be derived and verified from the authenticated session, **never** trusted if passed directly by the client for another person. For care teams, also verify assigned staff, record relationship, task status, and organizational policy. Projections reduce read and transmitted data, yet **do not replace authorization**.

## 9. Authorization for Health Data: Roles, Records, and Purposes

A role like `DOCTOR`, `NURSE`, or `SUPPORT` should not automatically grant access to the entire health repository. Authorization checks must combine:

| Condition | Question |
| --- | --- |
| **Identity / authentication** | Which user or service is calling? |
| **Role / duty** | Is the role permitted to perform this type of action? |
| **Relationship** | Does an approved duty relationship exist with this specific record? |
| **Purpose** | Does the action belong to a reviewed, approved purpose? |
| **Resource/field** | Which records, fields, or derived views may be read? |
| **Time and workflow state** | Is access still valid during this shift/task? |
| **Recipient and egress** | Where is it going, and does that destination need those exact fields? |
| **Audit and review** | Can we inspect who accessed what, why, and under which policy? |

For example, technical support staff may need appointment IDs and statuses to troubleshoot UI errors; they do not necessarily need lab results. An assigned care team member may need observations, yet should not be able to bulk-export everyone's records.

### 9.1. Emergency Access (*Break-Glass*)

Some systems require special emergency access mechanisms. These must be designed **before incidents occur**, with strong authentication, authorized actor checks, reason capture, record scope, time limits, alerts, logging, and post-access review.

**Never let clients pass `emergency=true` to bypass all authorization checks.** Emergency handling conditions must follow business procedures and applicable legal frameworks, not an arbitrary technical flag.

### 9.2. Masking and Field-Level Output

A scheduling page might need only `HAS_REPORT` or `REVIEW_REQUIRED` status; viewing the original report requires a separate endpoint and authorization criteria. UI masking is insufficient if the API returns raw results in the response readable via browser developer tools.

## 10. Exchanging Data Across APIs, Services, and Care Systems

Systems may use custom APIs, exchange standards like HL7 FHIR, or other contracts. Format standards **aid representation and exchange**, yet do not verify permissions, purpose, or minimal payload scope. In FHIR, resources can represent patients, encounters, observations, conditions, and more; **the ability to return a full resource does not mean the recipient needs every field in it**.

For example, a status API can use a tiny projection:

```json
{
  "appointmentRef": "APT-DEMO-024",
  "status": "CONFIRMED",
  "scheduledAt": "2026-01-15T09:00:00Z"
}
```

An API for staff authorized to view observations may need observation ID, value, unit, timestamp, and appropriate source metadata. If the system exposes a FHIR `Observation`, control **search parameters, scopes, compartment/resource ownership, bundles, include/revinclude, paging, and audits** per actual architecture. Restricting only the URL endpoint without checking fields and linked resources can leak out-of-scope records.

### 10.1. Boundaries and Recipients

```mermaid
flowchart TD
    U[User or assigned team] --> A[Authenticated API + record authorization]
    A --> S[Purpose-scoped service]
    S --> DB[(Classified health data store)]
    S --> P[Sufficient-field projection]
    P --> C[Approved consumer]
    S --> L[Minimal audit / logs]
    DB --> B[Lifecycle- & access-controlled backup]
    S --> E[Event with necessary data only]
    DB --> T[Test: synthetic data]
```

Before sharing, check whether the recipient needs raw data or merely a **status, reference ID, or aggregated result**. Never serialize whole records into events or messages simply because the producer holds that object in memory.

### 10.2. Events and Asynchronous Processing

An appointment status update event may only need:

```json
{
  "eventType": "AppointmentStatusChanged",
  "appointmentRef": "APT-DEMO-024",
  "status": "CONFIRMED",
  "occurredAt": "2026-01-15T08:00:00Z"
}
```

Even `appointmentRef` can link to an individual. Protect brokers, consumers, retries, DLQs, message headers, tracing baggage, retention limits, and replays. Never add lab results or private notes to scheduling events without specific necessity.

## 11. Secure Storage and Record Integrity

Health data may simultaneously require **appropriate encryption**, key management, granular authorization, write controls, and resilience.

- **Encryption in transit and at rest:** protect inter-service links, data on disk, backups, and file transfers; encryption does not remove control requirements once decrypted.
- **Key and secrets management:** use scoped, lifecycle-managed key/secret solutions with separation of duties; avoid hardcoding or logging secrets.
- **Write controls:** verify actors have rights to add/modify each record type; use versioning or overwrite protection to preserve integrity.
- **Change trails:** record who changed what, when, source, and version. Choose audit detail sufficient for traceability without copying sensitive content indefinitely.
- **Domain context:** measurements may require units, timestamps, reliability, source, status, and correction workflows; stripping critical metadata can misrepresent values.
- **Availability:** backups and recovery drills suited to operational targets, with fallback procedures when data is missing or stale.

Distinguish **permission to read data** from **permission to modify data**. Scenarios where health data is corrupted or matched to the wrong person can be severe even if no outsider sees it.

## 12. Masking, Tokenization, and De-identification

| Measure | When Useful | What Not to Assume |
| --- | --- | --- |
| **Redaction / field removal** | Consumer does not need detailed info | Does not prove data was removed from DBs or logs |
| **Display masking** | User only needs to recognize part of an ID/contact | API may still transmit raw values unless filtered server-side |
| **Pseudonymization** | Separating direct identifiers from task datasets | Can still be re-linked via keys or external data |
| **Tokenization** | Replacing identifiers with tokens and gating mapping table access | Tokens are not automatically anonymous; mappings also need protection |
| **Hashing** | Matching suited to data domain and vetted design | Small-domain hashes can be guessed or linked |
| **Aggregation** | Counts, distributions, trends without individual granularity | Small groups/rare traits can still expose individuals |
| **Synthetic data** | Testing, demos, and mock clinical scenarios | Does not guarantee zero leakage if trained on real data and memorizing rare patterns |
| **Coarsening** | Reports needing only month/age bracket/region | Must still check re-identification from combined datasets |

### 12.1. Example of Coarsening for Reporting

A monthly appointment count report can use:

```sql
SELECT service_category,
       DATE_TRUNC('month', scheduled_at) AS month_bucket,
       COUNT(*) AS appointment_count
FROM appointments
WHERE scheduled_at >= :from_time
  AND scheduled_at < :to_time
GROUP BY service_category, DATE_TRUNC('month', scheduled_at);
```

`DATE_TRUNC` syntax varies by database engine. Results can still carry risk if groups are too small or specialties are rare, especially when combined with public data. Assess **group thresholds, linkability, access controls, and release purpose** before downgrading labels or publishing.

### 12.2. Inferred Fields Can Still Be Sensitive

An output like `requires_follow_up=true` may contain no disease name, yet alongside `patientRef` it still discloses a health-related state. Protection levels must reflect the inferred meaning and usage context.

## 13. Logs, Traces, Metrics, and Error Handling

This is one of the easiest places to spawn **unintended health data copies**. Middleware or APM agents may capture request/response bodies, exceptions, headers, URLs, or trace attributes.

Example of a leaner log event:

```json
{
  "event": "observation.lookup.denied",
  "resourceRef": "OBS-DEMO-024",
  "actorRole": "unassigned_support",
  "reasonCode": "NOT_AUTHORIZED",
  "correlationId": "CORR-DEMO-009"
}
```

Reference codes can still link back to patients through internal systems, so audit logs require appropriate permissions and retention. Never inject real names, clinical notes, lab results, tokens, or whole payloads into logs just to troubleshoot errors.

| Leakage Path | Risk | Control |
| --- | --- | --- |
| HTTP URLs/queries | Containing sensitive record IDs, symptom keywords | Avoid health info in URLs where better options exist; limit access logs |
| Raw request logging | Capturing entire forms, uploaded files, results | Loggers with schema allowlists; disable default body capture |
| Exception/error tracking | Messages reflecting measurement values or notes | Use error codes, references, and diagnostic-only metadata |
| Distributed tracing | Spans/baggage containing patient IDs or results | Keep health data out of trace attributes |
| Metrics | Rare labels by individual/condition | Group metrics properly; never use personal IDs as labels |
| DLQ/retry | Persisting detailed payloads repeatedly | Minimal events, permissions and TTL, controlled replays |
| Heap dumps/crash reports | Containing decrypted in-memory data | Control generation, read permissions, lifespan, and deletion |
| Tickets/screenshots | Staff attaching real patient records | Use synthetic data or reduced-detail evidence |

**Masking in a log-viewer UI is too late if the collector already ingested raw data.** Filter at log creation or before data leaves the authoritative processing boundary; test both success and error paths.

## 14. Caches, Sessions, Backups, and Derived Data

A record protected in the primary store can still surface elsewhere:

- **Caches/sessions:** DTOs or responses may be stored under identifying keys; check TTL, invalidation, tenant/user isolation, replication, and persistence.
- **Search indexes:** indexes of clinical notes or scanned documents may hold copies requiring search authorization and separate lifecycles.
- **Analytics:** ETLs and warehouses turn source data into derived tables; every sink needs purpose, labels, and permissions.
- **File exports:** CSVs, PDFs, or temporary objects may bypass database deletion paths; enforce owners, lifespans, and sharing controls.
- **Backups/archives:** needed for recovery, yet require encryption, access limits, retention schedules, and post-restore handling of expired data.
- **Devices/edge:** data stored locally on mobile devices, kiosks, or measurement hardware can also hold health data needing policy governance.
- **Message brokers and DLQs:** originals, retries, and replays are copies with separate lifespans.

When deleting primary records, never claim every bit vanished instantly from immutable backups if mechanisms do not support it. Maintain copy lifecycle policies, usage restrictions, and post-restore checks to prevent resurrecting expired or restricted data.

## 15. Retention and Deletion of Health Data

No single **retention day count** fits all record types, jurisdictions, care models, and purposes. Retention schedules must reflect assessed obligations, business workflows, and data categories.

For each category, document:

| Lifecycle Attribute | Question |
| --- | --- |
| `purpose_id` | Why must this system retain the data? |
| `record_category` | Clinical record, appointment, log, measurement, export, or test copy? |
| `start_event` | Does the clock start at creation, event completion, or another milestone? |
| `retention_rule_ref` | Which policy was approved by accountable owners? |
| `exceptions` | Are there retention obligations, open cases, or other valid holds? |
| `allowed_uses_while_retained` | Does retention allow continued use for analytics/marketing? |
| `end_action` | Delete, coarsen, restrict access, or transform per policy? |
| `copies` | Which stores hold copies and how can execution be verified? |

### 15.1. Keep Only What Is Required, Process the Rest

Suppose a care activity concludes. Some records may require continued retention under valid obligations, yet:

- caches serving active viewing sessions are no longer needed;
- temporary exports and debug snapshots should not default to the same lifespan;
- staging datasets containing real values may require purging per test-environment policy;
- using records for model training or advertising must be assessed as a separate purpose, never assumed from the primary record's existence.

Upon a deletion request, assess **data type, legal conditions, obligations, and applicable exceptions**. Never reject everything simply because some records must be kept, nor delete mandatory clinical records without assessing impact and request validity.

## 16. Health Data in Testing and Development Environments

Testing does not inherently require real records. Prefer **synthetic fixtures** with valid field types, constraints, edge cases, and relational structure.

Example synthetic dataset:

```json
{
  "patientRef": "PATIENT-DEMO-001",
  "appointmentRef": "APT-DEMO-024",
  "observation": {
    "code": "MEASUREMENT-DEMO",
    "value": 42,
    "unit": "UNIT-DEMO",
    "recordedAt": "2026-01-15T08:00:00Z"
  },
  "scenario": "SYNTHETIC_TEST_ONLY"
}
```

This is not a clinically meaningful result; it only illustrates data structure and testing.

Operational requirements:

1. Do not use full production database dumps as default fixtures.
2. Do not use real free-text notes/images from patients for demos, tickets, or screenshots when synthetic data suffices.
3. Verify relational consistency across people, appointments, observations, statuses, and error cases.
4. If generating synthetic data from real data, assess risks of memorizing outlier cases and leaking identifying traits.
5. If an extraordinary exception genuinely requires real data, document purpose, authority, data reduction, access limits, and expiration; never merely rename records and call them anonymous.
6. Clean up temporary files, crash dumps, test logs, CI artifacts, and test-environment backups.

## 17. Secondary Use: Research, Analytics, and AI

Data collected for care or monitoring is not automatically authorized for **research, predictive modeling, marketing, or AI features**. Each new purpose requires evaluating processing basis, recipient scope, granularity, risk, and applicable conditions.

### 17.1. Mandatory Questions

- What is the specific analytical goal; can it be achieved via aggregate statistics or data with reduced identifiability?
- How many records and fields are needed, over what timeframe, and are free text or images required?
- Will data leave the organization to external AI services/vendors? How do they store or reuse inputs, outputs, and logs?
- Does it involve vulnerable groups or heightened-sensitivity details?
- Do new inferred outputs themselves generate new health data?
- Who has access to model outputs, embeddings, vector stores, or linkable analytical outputs?
- When the purpose ends, how are source data, copies, features, and derived artifacts deleted or restricted?

**Encryption, pseudonymization, or labeling a dataset "de-identified" does not replace evaluating re-identification risk, purpose, and processing conditions.** With rare values, small cohorts, or free text, identification risk can remain substantial even after stripping names.

### 17.2. Newly Inferred Data Also Needs an Owner

If a pipeline derives `health_risk_segment` from existing records, it is not just a technical output. Document data type, inferred meaning, recipients, reliability, purpose, retention, provenance, and misuse potential. Never treat predictive outputs as clinical truth without domain workflows and validation.

## 18. Sample Policy: Connecting Health Data to Automation

This is **pseudo policy-as-code** showing how metadata maps to controls; it is not executable syntax for a specific engine or a mandatory specification.

```yaml
policy_id: health_observation_access
policy_version: 1
match:
  data_category: health.measurement
  classification: restricted
purposes:
  - id: APPROVED_HEALTH_MONITORING
    allowed_roles:
      - assigned_care_team
    conditions:
      - actor_authenticated
      - record_relationship_verified
      - active_authorized_workflow
    data_contract_ref: minimal_observation_projection
rules:
  - operation: read
    require_authorization_by_record: true
    audit_metadata_only: true
  - operation: notify_status
    field_allowlist:
      - observation_ref
      - status
  - operation: export
    require_recipient_and_purpose_review: true
  - operation: operational_log
    disallow:
      - raw_observation
      - free_text_notes
      - health_document
  - operation: nonproduction_use
    default: synthetic
lifecycle:
  approved_retention_rule_ref: health_record_schedule
  copies_inventory_required: true
  deletion_exceptions_require_review: true
```

An `allow` decision is valid only when **actor/role, record relationship, purpose, state, and destination** come from trusted sources—never trusting client-supplied headers blindly. Enforcement must exist at APIs/queries/egress; if a policy engine evaluates rules yet an export job ignores it, data can still leave the system.

### 18.1. When Metadata Is Missing or Engines Fail

Define risk-appropriate behavior: e.g., restrict bulk health exports when permissions cannot be verified, route ambiguous cases to review, and provide safe handling for critical workflows. Neither `fail-open` nor `fail-closed` fits every scenario; designs must balance data protection with legitimate operational needs and be tested.

## 19. Testing and Detecting Drift

Testing should verify **actual data flows**, not just catalog label existence.

| Scenario | Expected Outcome |
| --- | --- |
| User views own appointments | Sees only authorized appointments, never others' records |
| Support staff views booking error | Receives only handling metadata, not observations/diagnoses |
| Assigned staff views an observation | Authorized for the exact record and purpose; receives required unit, timestamp, and source |
| Actor without record relationship | Access denied server-side with no leak in error messages |
| API returns appointment status | Does not return full medical history by reusing a serializer |
| New status event | Does not copy exam results, notes, or attachments |
| Logger/APM in debug mode | No raw health bodies in logs, traces, or errors |
| Export file for analytics | Contains only approved fields/granularity; small-group checks enforced |
| Production to test data flow | No automatic copying; uses synthetic data or separate review process |
| Retention rule matures | Checks obligations/exceptions; executes across copy locations |
| Backup restored | Restricted/expired data is not reused out of purpose |
| New column or consumer added | Triggers review of labels, purpose, permissions, recipients, and lifecycle |

A behavioral test:

```text
Given:
  - a health record has private notes and monitoring results
  - actor is a support agent handling appointments only
When:
  - actor calls the appointment list endpoint
Then:
  - response contains appointment ID, time, service, and needed status
  - contains no raw observation, diagnosis, or free_text_note
  - record/user authorization is enforced on the server
  - logs/traces/events do not copy health payloads
  - validation and exception errors do not echo sensitive fields
```

### 19.1. Useful Operational Metrics

- Percentage of health data assets/fields with confirmed owner, purpose, and label.
- Percentage of APIs/events/exports with field allowlists and record-scoped authorization tests.
- Count of health data paths lacking lineage or uninventoried recipients.
- Count of policy bypasses, out-of-scope access, or overly broad permissions detected.
- Count of logs/traces/CI artifacts/test copies containing unauthorized health data.
- Count of failed deletion/reduction jobs, expired copies, and unreviewed retention exceptions.
- Labeling detection quality: false positives and false negatives on safely evaluated samples.

A metric of "100% of fields labeled" does not prove minimization. You must reconcile **approved purposes against fields actually read, stored, and shared**.

## 20. Responding to Exposure or Misuse of Health Data

When health data is found in an inappropriate place (log collectors, file exports, mis-scoped dashboards, test environments):

1. **Verify:** data types, linkage to individuals, egress path, potential blast radius, timeframe, and who could access it; minimize copying data during investigation.
2. **Contain:** stop generating new copies, revoke/restrict access, halt improper exports or consumers where appropriate.
3. **Assess impact:** evaluate privacy, integrity, and safety consequences, likelihood of viewing/tampering, and affected subject count.
4. **Remediate copies:** inspect logs, APM, caches, events, DLQs, exports, backups, and tests; revoke, delete, or restrict per authority and technical feasibility.
5. **Fix root cause:** patch DTOs, authorization, queries, serializers, log policies, event schemas, or pipelines.
6. **Verify:** run tests with synthetic data across success and failure paths, confirming no ongoing leakage.
7. **Accountability:** record metadata evidence, owners, decisions, outcomes, and fulfill applicable notification/remediation duties if required.

Never assert incident reporting deadlines or legal regimes solely from a `health_data` label. Never paste real health records into widely visible investigation tickets when references, redacted summaries, or separately protected evidence suffice.

## 21. Practice Scenario: Appointment and Health Tracking Portal

A platform providing scheduling and health metric tracking uses tables `members`, `appointments`, `observations`, and `documents`. The product team labeled `observations` as `restricted`, yet:

- The appointment endpoint shares a serializer with user profiles and includes observation summaries.
- A notification service receives the entire `MemberProfile` plus uploaded documents just to send appointment times.
- An error handler logs full request/response bodies to a third-party log store.
- Operational reports generate individual-level CSVs containing appointment times, clinics, and private notes.
- QA copies production to staging and only renames users to `Test User`.
- Caches retain measurement results longer than screens need; backups are restored without re-running expiration reconciliation.
- A team proposes using those measurements to train a new product prediction model without defining a separate purpose.

**Task:** Identify where health data resides, classification/minimization risks, purposes requiring separation, controls to change, and how to verify.

### 21.1. Classification and Inventory

| Source / Flow | Related Data Types | Issues to Inspect |
| --- | --- | --- |
| `observations` | Measurements + timestamps + reference IDs | Labels, read/write permissions, source, integrity, retention |
| `documents` | Health files and document metadata | Download permissions, temp files, object storage, backups |
| `appointments` | Schedule and service types revealing context | Content returned to right people and recipients |
| Notification payload | Profiles/documents overshared beyond need | Should pass only status/time/channel needed |
| Log collector | Out-of-purpose raw body copies | Control log sources and destinations |
| Report CSV | Individual schedules + notes | Narrow to safe aggregate figures/cohorts |
| Staging | Real data merely renamed | Re-identification risk; prefer synthetic data |
| Cache/backup | Copies with differing lifecycles | TTL, restores, expired records |
| New model pipeline | Health inputs and inferences | Requires evaluating new purpose, conditions, and recipients |

### 21.2. Purpose-Driven Redesign

**Purpose A — Appointment reminders:** Notification service needs only appointment ID, time, and chosen notification channel—not measurements or documents. If notifications go via channels visible to others, consider reducing content to avoid disclosing sensitive service types.

**Purpose B — Viewing authorized tracking info:** Only actors with a valid relationship to the exact record access needed observations; preserve values, units, timestamps, and sources to avoid misinterpretation. Do not share whole-entity serializers across all clients.

**Purpose C — Service load reporting:** Prefer period/group counts over individual CSVs; check small groups and linkability. Private notes are not default inputs.

**Purpose D — Error troubleshooting:** Log operation codes, error types, correlation IDs, and timestamps; avoid raw bodies/health records. Check SDKs, gateways, and APM—not just the main app.

**Purpose E — Testing:** Synthetic fixtures simulating observations, appointments, and mock files; a production copy is not legitimized merely by renaming users.

**Purpose F — New model:** Cannot be used by default. Requires purpose documentation, necessity review, processing conditions, inference risk assessment, and dedicated controls prior to launch.

### 21.3. Verification Criteria

1. Appointment endpoint no longer returns out-of-contract observations/notes.
2. Record/actor authorization is enforced server-side; cross-account attempts fail.
3. Notification payloads, events, and error responses never copy raw health data.
4. Logs/traces/APM receive no raw health bodies on normal or error paths.
5. Operational reports contain no individual-level data outside approved need; small-group risk checked.
6. Test environments use synthetic data or go through a special reviewed exception with permissions and expiration.
7. Caches, exports, backups, and derived data have owners/retention; restores do not reactivate expired data.
8. New model proposal is blocked from production until purpose and processing conditions are evaluated.

### 21.4. Self-Check Questions

1. Why can an appointment with a specialty name constitute health data in this context?
2. Does a `requires_follow_up` flag need protection if the raw diagnosis is removed yet a patient ID remains?
3. Does using FHIR/API standards automatically guarantee each recipient receives only necessary fields?
4. When must measurement units, timestamps, and sources be preserved to avoid distorting a value's meaning?
5. Why is pseudonymization that replaces names while keeping linkage IDs not necessarily sufficient for publishing data?
6. When deleting data from the primary DB, what other locations must be reconciled?
7. Why cannot data collected for care be automatically used to train a new model?
8. How do you prove a fix prevented health data leakage in error-path logs?

## 22. Summary

**Health data** goes beyond direct diagnoses or lab results. It can include care histories, measurements, health-contextualized behaviors, and **derived/inferred outputs** linkable to an individual. Classification must weigh content, identifiability, context, and impacts of exposure, tampering, or unavailability.

Effective design follows the chain: **inventory sources and copies -> define purposes -> select sufficient and necessary data -> classify/label -> authorize by record and task -> restrict APIs/events/logs/analytics/tests -> manage retention/deletion and backups -> test and reconcile in practice**. Protecting health data effectively means cutting unnecessary data and copies **while preserving the accuracy and availability of information genuinely needed for authorized duties**.
