# Describing Processing Activities in DPIA and PIA

Before evaluating whether a personal data processing activity is necessary, proportionate, and secure, the team must know **what actually happens to the data**. A description like "the app collects customer info to provide the service" is insufficient for a privacy assessment: it does not state which fields are collected, when, who can view them, which systems receive them, whether they are shared externally, or when they are deleted.

In the **DPIA and PIA** chapter, the *description of processing activities* is the foundation for conducting a **Data Protection Impact Assessment (DPIA)** or **Privacy Impact Assessment (PIA)**. This lesson belongs to the **SECURITY_DATA_PROTECTION_PRIVACY** module, emphasizing privacy protection across the personal data lifecycle: purpose specification, collection minimization, transparent notice, Privacy by Design, sharing controls, retention/deletion, and data subject rights.

**Central principle:** The processing description must be specific enough to reconcile against the real system and trace back to evidence sources. The description is an **input to risk assessment**, not a conclusion that the activity is compliant or secure enough.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Define the **scope, purposes, parties, and stages** of a processing activity for inclusion in a DPIA/PIA.
2. Inventory **data subjects, data categories, collection sources, purpose per field group, recipients, and storage locations**.
3. Map data flows across system, organizational, and national boundaries; including synchronous/asynchronous flows, logs, backups, and vendors.
4. Describe access conditions, linkability, retention periods, processing termination grounds, data deletion, and subject rights execution.
5. Distinguish **verified facts, assumptions, design decisions, and evidence gaps**.
6. Use description templates to transition into assessing necessity, proportionality, and residual risks.

## 2. What Is a DPIA/PIA and Where Does the Description Fit?

**DPIA** is typically a structured assessment of the impact of personal data processing on human rights and freedoms, tied to requirements of the applicable legal regime. **PIA** is a broader term across many governance frameworks to assess privacy impacts of systems, products, policies, or processes.

Terminology, mandatory thresholds, timing, dossier templates, approvers, and consultation duties **vary by law and organization**. One must not infer that every PIA replaces a mandatory DPIA dossier, or that a generic form satisfies all legal requirements.

A typical execution workflow:

```mermaid
flowchart TD
    A["Identify change/product to assess"] --> B["Screen obligations and scope"]
    B --> C["Describe actual processing activity"]
    C --> D["Assess necessity, proportionality, and subject rights"]
    D --> E["Identify and estimate risks"]
    E --> F["Mitigation measures and residual risk"]
    F --> G{"Conditions met for decision?"}
    G -- "No" --> H["Supplement design, evidence, or consultation"]
    H --> C
    G -- "Yes" --> I["Approve and monitor changes"]
```

At the **description** step, practitioners focus on what **exists**, what **is planned**, and what **is unknown**, avoiding mixing in premature conclusions such as "low risk," "anonymized," or "fully legal."

### 2.1. Distinguishing Related Artifacts

| Artifact | Primary Question | Relationship to Processing Description |
|---|---|---|
| **Architecture diagram** | How do technical components connect? | Clarifies transmission paths but often lacks purpose, legal basis, subject rights, and retention. |
| **Data inventory / data catalog** | What datasets and fields exist? | Provides field lists; may not describe activities and flows. |
| **Record of Processing Activities (RoPA)** | What processing activities is the organization performing and what governance info applies? | Input data may be reused; scope and legal requirements do not automatically match DPIA. |
| **Processing description in DPIA/PIA** | Who processes what data, why, how, where, for how long, with whom, and at what scale? | Combines data map, purposes, roles, technology, and lifecycle. |
| **Risk assessment** | What could cause harm, and at what likelihood and impact level? | Uses the description as a baseline; cannot be replaced by generic statements. |
| **Privacy notice** | What information must be explained to users about processing? | Must align with verified reality without disclosing all sensitive internal details. |

## 3. Defining the Unit of Assessment and Scope Boundaries

An organization may have dozens of systems, yet a DPIA/PIA usually needs to describe **one processing activity or group of activities tied to a defined purpose**, rather than copying the entire enterprise architecture.

### 3.1. Scope Definition Template

| Field | Question to Answer | Example |
|---|---|---|
| **Activity name** | Short name usable for record management? | In-app medical appointment reminders. |
| **Business purpose** | User or business outcome to achieve? | Enable representatives to view and receive reminders for booked appointments. |
| **Starting point** | Where does data enter the flow? | Representative books an appointment in the app. |
| **Ending point** | When does the activity conclude? | Appointment has passed; notifications and post-audit processing completed per policy. |
| **Participating channels** | Web, mobile, API, intake desk, call center? | Mobile app and clinic system. |
| **In-scope components** | Which systems and vendors process data? | App, API, scheduling DB, SMS provider, logging, backup. |
| **Out of scope and rationale** | Which related systems are assessed separately? | Clinical medical treatment records, if described in an independent processing workflow. |
| **Status** | Design, testing, production, major change? | New design planned for rollout. |
| **Owner** | Who is responsible for confirming the description? | Product owner together with data owner and privacy team. |

**Do not crop scope to hide risks.** If the app sends an appointment ID to a notification service, that transmission path and recipient belong in the processing map, even if they do not directly drive core business logic. If two activities have different purposes, recipients, or retention, they can be split into separate descriptions while showing their links.

### 3.2. Recording Sufficiently Specific Purposes

Overly generic purposes like "improve experience" or "serve business" are hard to use for assessing necessity.

More specific purpose examples:

- Confirm appointments created by a representative.
- Send a reminder notification before the appointment time per appropriate choice.
- Allow assigned staff to view shift schedules to prepare intake.
- Record audit logs for viewing/editing sensitive appointments.
- Aggregate cancellation rates using low-identifiability metrics, if that is a distinct defined purpose.

Each purpose must indicate the **required dataset**, processing parties, usage timing, and retention rules. Do not use a single purpose to automatically justify marketing, behavioral analytics, or sharing data with a new partner.

## 4. Listing Data Subjects and Processing Context

A DPIA/PIA must know **whose data is processed** and their relationship to the product.

| Subject Group | Example Data Potentially Involved | Notes |
|---|---|---|
| Primary users | Account ID, contact info, notification preferences. | What choices and actions do they have? |
| Children / persons needing special protection | Record ID, appointments, care-related info. | Vulnerability, representation authority, sensitivity level, and applicable exceptions. |
| Representatives or contacts | Contact authority, phone number, verified relationship. | Does not automatically permit access to every field. |
| Executing staff | Staff ID, shift roster, action audit. | Employee data in logs is also personal data. |
| Third parties with indirect data | Notification recipients, individuals mentioned in notes. | They do not always provide info directly. |

In addition to subject categories, record expected scale (subject count, record volume, frequency), geography, access channels, expected duration, regularity/high volume, and whether behavioral analysis, systematic monitoring, or automated decisions occur.

**Scale is an input to assessment**, not a conclusion on risk level. A small dataset containing extremely sensitive info or belonging to vulnerable groups still requires careful scrutiny.

## 5. Inventorying Data by Field and Purpose

List actual processed fields; avoid using one generic "personal info" bucket for every system.

| Field Group | Illustrative Examples | Potentially Appropriate Purpose | Items to Verify |
|---|---|---|---|
| **Identifiers** | `account_ref`, `appointment_ref`. | Link requests to the authorized account/appointment. | Can codes be traced back or joined across systems? |
| **Contact** | Recipient phone number or email address. | Send reminders via chosen channel. | Does it need to be sent to every processor? |
| **Transactional** | Appointment time, clinic location. | Schedule and send reminders. | Which details reveal health conditions? |
| **Special/sensitive data** | Medical service category or support needs. | Only when a specific feature genuinely needs it. | Can it be omitted from notifications and logs? |
| **Representation authority** | `representative_relation_ref`, verification status. | Permit operations for the right subject. | Validity, revocation, disclosure restrictions? |
| **Device/telemetry** | Device ID, IP, application logs. | Security and troubleshooting as needed. | Auto-collected by which SDK, retained how long? |
| **Derived data** | Cancellation rate tier, category code. | Justified operational statistics. | Does small-group identifiability remain? |

### 5.1. Questions Template for Each Field

1. **Where** is this field obtained: user input, another system response, partner feed, or inferred?
2. Which **purpose** and specific business step does it serve?
3. Does that step truly need the current granularity?
4. Is the field **considered personal or sensitive data** under context and applicable law?
5. Does it enter payloads, tokens, logs, caches, search indexes, analytics, or backups?
6. Who receives it, who accesses it, and who can trace identity back?
7. When does the field cease to be needed and what is the concrete **deletion/rectification** path?

Fields sharing the same purpose/path may be grouped reasonably, but do not lump email, health data, and technical IDs under one "user data" label because sensitivity levels and controls differ.

### 5.2. Distinguishing Raw, Inferred, and Pseudonymous Data

For instance, `appointment_ref` replaces a patient's name yet links to the appointment on the server. This remains a **reference linkable to an individual** in real-world context. Hashing or swapping IDs does not automatically render data anonymous. Aggregated data must also be checked for inference risk from small cells, differencing queries, or joining multiple sources.

The description must list not only client-supplied fields, but also **system-generated data** such as scores, segment labels, predictions, access logs, transaction IDs, and behavioral profiles where present.

## 6. Identifying Processing Roles and Responsibilities

Distinguish **legal roles in determining purposes/means of processing** from **technical infrastructure administration roles**. Specific terminology depends on the applicable legal regime.

| Role / Stakeholder | Content to Record | Check Questions |
|---|---|---|
| Entity deciding purposes/means | Entity name, duties, contact point. | Who decides why to collect, data fields, retention? |
| Entity processing under instructions | Cloud, messaging, operational support services when processing on instruction. | Which party processes data, under what instructions/contract? |
| Jointly deciding entities, if any | Decisions genuinely made jointly by multiple parties. | Are purposes/means decided jointly? |
| Independent data recipients | Third parties using data under their own role and purposes when valid. | Who is the recipient and what is the onward purpose? |
| Internal teams | Customer care, specialists, operations, security. | Who only needs metadata, who views raw data? |
| Subjects and representatives | Information providers, authorized representatives under proper conditions. | How is authority verified and updated? |

A technology vendor is **not automatically always a processor acting on instructions**; verify how they actually use data. Saying "stored in the cloud" is insufficient: identify the provider, service type, storage region, and support access rights.

**Contacts to interview:** product owner, data owner, architect, backend/mobile teams, security, log/backup operations, procurement/vendor management, domain specialists, and privacy/legal.

## 7. Describing Every Stage of the Processing Lifecycle

Do not just write "collect and store." An activity typically spans multiple **operations** with distinct purposes or recipients:

| Stage | Technical/Business Questions | Example |
|---|---|---|
| **Creation/collection** | Who enters it, which source, which subject, mandatory/optional fields? | Representative selects appointment slot in app. |
| **Transmission** | Via which API/TLS/queue? Passed through intermediaries? | App → API gateway → scheduling service. |
| **Verification/matching** | Which source verifies relationships, permissions, and accuracy? | Account system verifies representative. |
| **Storage** | Database, files, cache, app local storage, geographic region? | Appointment DB, mobile cache. |
| **Usage** | Who views/edits data, what decisions are made? | Assigned staff view shift schedules. |
| **Linking/derivation** | Joined with other tables or attributes computed? | Link appointment ID to profile ID. |
| **Sharing** | Recipient, purpose, fields transferred, country? | SMS gateway receives only phone number and minimal reminder. |
| **Logging/audit** | What events are generated, any PII/secrets in logs? | Audit actor ref, action, resource ref, outcome. |
| **Retention/backup** | How long retained in each system, secondary copies? | Primary DB, archive, backup, and retry queue. |
| **Deletion/de-identification** | Trigger, scope, and evidence? | Clear cache on logout, log TTL, delete records per policy. |

### 7.1. Data Flows Must Have Source and Destination

Each data transfer path should be documented as a separate record:

```text
Source -> Destination
Trigger / operation:
Purpose:
Data fields / sensitivity:
Subject categories:
Legal/permission conditions to verify:
Protocol / transfer method:
Authentication / authorization:
Store or transient:
Retention / deletion:
Recipient organization and location:
Evidence / owner:
```

This allows diagrams and inventory tables to reconcile. Do not draw just a "third party" box: name the actual service or role of the recipient once verified.

### 7.2. Boundaries Requiring Attention

- Between user device and backend.
- Between microservices/tenants/environments.
- Between operational stores and analytics or advertising stores.
- Between internal systems and cloud, messaging, crash reporting vendors.
- Between storage regions, countries, or legal jurisdictions.
- Between online data and offline copies, logs, backups, exports, or reports.
- Between processing for the original purpose and a **new purpose**.

Sending data to a vendor is only part of the story. Vendors may keep data in queues, support systems, error logs, or backups on different schedules; the description must state what is verified versus pending confirmation.

## 8. End-to-End Scenario: Pediatric Appointment Reminder Service

**Scenario:** A clinic-operated booking app allows verified representatives to book appointments for children and opt in to SMS reminders. All names, codes, and data below are **fictional**, not representing an existing system.

This example is for **learning how to describe** an activity, not claiming all reminder systems share the same legal basis or must collect identical fields.

### 8.1. Functional Boundaries

**In scope:** create and manage appointments, verify representative authority, store schedules, send SMS reminders when permitted, audit read/edit actions, handle cancellations and data expiry.

**Out of scope but related:** full clinical medical/diagnosis records, billing, advertising, and research. If the reminder flow pulls any data from those systems, the **data intake path** must still be recorded in the description.

### 8.2. Flow Diagram with Control Points

```mermaid
flowchart LR
    A["Representative / App"] -->|"Authorized child ref, slot time"| B["API Gateway"]
    B --> C["Scheduling Service"]
    D["Identity / representation rights"] -->|"Least-privilege permission decision"| C
    C <-->|"Appointment / status"| E[("Scheduling DB")]
    C -->|"Appointment ref, send time, channel"| F["Notification Queue"]
    F --> G["Notification Worker"]
    G -->|"Recipient phone + low-detail message"| H["SMS Provider"]
    C -->|"Event code, outcome, control ref"| I[("Audit Log")]
    E -.->|"Per policy"| J[("Backup")]
    K["TTL / subject request / end of purpose"] -.-> E
    K -.-> F
    K -.-> I
```

The diagram does not yet state which country holds the data, how long the SMS gateway keeps logs, who approves, or how deletion requests execute. **Those details must appear in the flow table and evidence dossier**; a diagram alone is insufficient.

### 8.3. Field Inventory by Purpose

| Field | Where It Appears | Purpose | Minimization Note |
|---|---|---|---|
| `child_ref` | Scheduling service/DB | Bind appointment to the right subject and check permissions. | Linkable ID, do not call anonymous. |
| `representative_ref` | Identity/scheduling | Verify actor and contact authority. | Do not send to SMS gateway if unnecessary. |
| `appointment_ref` | Scheduling, queue, audit | Transaction reference and cancellation/rescheduling handling. | Use appropriate scope, protect traceability. |
| `appointment_time` | Scheduling, notification | Book and remind at the right time. | Send only detail needed for reminder. |
| `clinic_location` | Scheduling/notification when needed | Location guidance. | Do not add illness type/specialty if message does not need it. |
| `contact_phone` | Contact profile/notification worker/SMS gateway | Deliver SMS to authorized recipient. | Load only at send time; exclude from app logs. |
| `message_status` | Minimized notification status/log | Detect send errors and prevent duplicates. | No need to keep full message body in long-term logs. |
| `actor_ref`, `action`, `outcome` | Audit store | Investigate who created/edited/canceled appointments. | Restrict audit access, purpose-based TTL. |

Suppose the product initially requested **full date of birth, home address, and medical history** *just* to create reminders: the team must explain whether each field serves this function. If not, drop it from the request or collect it in a separate clinical workflow with a defined scope.

### 8.4. Execution Flow Table

| Flow ID | Source → Destination | Data | Condition / Action | Verification Point |
|---|---|---|---|---|
| F1 | App → Scheduling API | Child ref, appointment slot | Create booking after checking representative. | Real payloads contain no excess health records. |
| F2 | Scheduling → Identity/Authorization | Actor, resource, action | Verify current relationship and permissions. | Permission data is not self-asserted by client. |
| F3 | Scheduling → DB | Appointment ID, child ID, time, status | Store for appointment management. | Read rights by person/shift, backup, TTL. |
| F4 | Scheduling → Queue → Worker | Appointment ID, send time/channel | Trigger conditional reminder. | Retry, dead-letter, and queue retention. |
| F5 | Worker → SMS provider | Phone number, minimal reminder text | Send notification. | Contract, processing location, recipient logs, content limits. |
| F6 | API → Audit store | Actor ref, action, resource ref, outcome | Trace significant operations. | No record content logged, lookup rights, and duration. |
| F7 | DB → Backup | Selected data copies | Disaster recovery. | Backup region, retention limit, restore/delete conditions. |

Add F8, F9... whenever discovering an analytics SDK, crash reporter, dashboard, staff email, or CSV export also receives data. **Never write "no sharing" without inspecting actual system configurations.**

### 8.5. Minimal Payload Example

```http
POST /api/appointments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "child_ref": "child_demo_17",
  "slot_ref": "slot_demo_2026_12_02_0900",
  "reminder_channel": "sms"
}
```

The server fetches the contact phone from a verified source, confirms representative authority, and checks the appointment slot. If business logic needs entering a new recipient number, there must be a separate verification flow and purpose; do not pass an entire medical record as input to a reminder feature.

**Note:** `child_ref` in the request does not grant authorization by itself. The system must verify the actor is authorized to act for that specific child at that time. `Authorization` contents and phone numbers must not be automatically copied into logs/traces.

### 8.6. Illustrative Audit Entry

```json
{
  "event": "appointment.created",
  "time": "2026-11-30T09:00:00Z",
  "actor_ref": "representative_demo_2",
  "resource_type": "appointment",
  "resource_ref": "appointment_demo_19",
  "action": "create",
  "outcome": "success",
  "policy_version": "v1",
  "request_ref": "req_demo_8"
}
```

The audit log records neither the child's name nor medical condition, and does not automatically copy the API body. However, references can still be personal data; the audit store must be separately protected and never claimed anonymous just for using IDs.

## 9. Describing Processing Basis, Choice, and Transparency

A description must state the **processing basis or conditions identified under applicable law**, along with the verifying party and relevant evidence, rather than simply stating "the user consented."

| Item | Content to Present | Notes |
|---|---|---|
| **Processing conditions** | Which basis under applicable rules supports each purpose? | Do not rely on one single basis for all secondary activities. |
| **Transparent notice** | How are subjects informed of data types, purposes, recipients, retention, and rights? | Notice content must match verified system flows. |
| **Consent (where applicable)** | Who consents, for which purpose, when, how proven/withdrawn? | Consent conditions for children/representatives must reflect law and context. |
| **Opt-out / choice mechanisms** | Does turning off SMS stop the send flow? Does it alter core features? | Choices must take technical effect, not be UI-only. |
| **Subject rights** | Access, rectification, erasure, restriction, or other rights under applicable law? | Define contact point, verification method, system scope, and valid exceptions. |
| **Exceptions / retention duties** | Are there activities requiring retention for clinical or legal obligations? | State data categories, basis, duration; do not promise unconditional deletion. |

In the appointment reminder example, the description dossier must clearly separate managing appointments from sending SMS reminders, and separate further if data is used for analytics or marketing. Never infer that booking an appointment permits using the contact number for advertising.

**Description does not replace legal advice.** Where local regulations require impact assessment dossiers, filings, or special handling for children's/sensitive data or cross-border transfers, specific requirements must be evaluated against effective legal sources applied by the organization.

## 10. Storage Locations, Transfers, and Access Rights

### 10.1. Storage Location Map

| Store / Processing Point | Planned Data | Operating Entity | Location / Jurisdiction | Access Rights and Backup |
|---|---|---|---|---|
| App on device | Minimal appointment cache. | User + app developer. | Device; may back up depending on settings. | Account isolation, session lock, clear on logout. |
| Scheduling DB | Appointments, child ID, status. | Service provider. | Record actual storage region. | Business roles, DB admins, redundant replicas. |
| Notification queue | Data pending send, retry state. | Infrastructure unit/vendor. | Verify queue and DLQ region. | TTL, retry policy, restricted readers. |
| SMS provider | Recipient phone, SMS body, status. | Selected vendor. | Verify processing location and subprocessors. | Terms of use, logs, deletion/contract terms. |
| Audit/monitoring | Access metadata, request refs. | Security/ops team. | Record storage region and provider. | Dedicated investigation access, tamper resistance. |
| Backup/archive | Copies potentially holding raw data. | Ops team/vendor. | Verify backup/restore locations. | Retention limit, encryption, deletion and recovery capability. |

If storage location or processing region is unknown, write **"Unverified" with an owner and verification deadline**. Avoid guessing country names or claiming "data stays in-country only" without inspecting infrastructure, CDNs, APM, subprocessors, and backups.

### 10.2. Who Gets Access?

Describe **authorized user/application groups**, granting conditions, and field scope:

- Valid representatives: only appointments of children under verified relationships; distinguish viewing, editing, canceling, and viewing sensitive data.
- Assigned staff: only schedules serving their shift or unit; do not by default view all medical records.
- Ops administrators: metadata and maintenance operations only; access raw records only when genuinely authorized and controlled.
- Service workers: receive only minimal data to send notifications, no need to query entire profiles.
- Vendor staff: approved, evidenced support access only, if any.

**Access rights must reflect reality:** inspect roles and policies, service accounts, export rights, direct DB queries, analytics tables, and vendor support access. Do not just copy expected permissions from design docs.

## 11. Retention and Deletion Must Have Concrete Rules

A note reading "retained per company policy" is insufficient for DPIA/PIA retention limitation verification.

For each data store, specify:

1. **Start time:** at collection, event creation, transaction completion, or another point?
2. **End-of-necessity condition:** upon appointment cancellation, past appointment time, end of relationship, or legal expiry?
3. **Deletion milestone/condition:** TTL, cleanup job, approved request status; durations may vary by record type.
4. **Executing entity:** which service or team runs deletion?
5. **Copies:** device cache, logs, indexes, queues, dead-letter queues, data warehouse, backups, exports, vendors.
6. **Exceptions:** mandatory retention, disputes, justified investigations; require access and time restrictions.
7. **Evidence:** TTL configs, deletion tests, job logs, verification outcomes across systems.

### 11.1. Conditional Retention Matrix Example

| Dataset | End of Purpose | Rule to Finalize | Gaps to Verify |
|---|---|---|---|
| Active appointments | Appointment completed/canceled. | Define post-audit retention milestone per applicable basis. | Does care history carry separate retention duties? |
| Reminder queue | Sent/canceled or past send window. | Delete payload after processing and limit retries/DLQ. | Does the SMS provider log content? |
| Mobile cache | Logout, account switch, cache TTL, or permission revocation. | Clean per account and block stale cache reads. | Does backup/restore resurrect data? |
| Sensitive action audit | Fulfillment of legitimate proof/investigation purpose. | Choose duration by obligation and risk, protect queries. | Duration differences between audit and app logs? |
| Backup | End of approved backup cycle. | Copy expiration, restore controls, and handling deletion requests. | Is selective deletion supported? |

**Do not invent arbitrary retention day counts** just to fill out a form. If unapproved, mark pending decision, selection rationale, and confirming party. Nor should one claim deleting a DB record means data immediately vanishes from all backups.

## 12. Facts, Plans, and Assumptions Must Be Distinguished

A decision-support document must show readers the **reliability of the information**.

| Status | Meaning | Example |
|---|---|---|
| **Verified** | Backed by evidence from deployment, configs, contracts, or testing. | Gateway config does not log request bodies. |
| **Planned design** | Not yet implemented but backed by design decisions or requirements. | New notification SDK planned to receive only phone and time. |
| **Assumption** | Temporarily used for analysis, needs proof. | Vendor does not retain SMS body after delivery. |
| **Unclear** | Missing critical information. | Storage region of backup queue. |
| **Not applicable** | Clear reason why factor does not belong to the activity. | Location not used if workflow genuinely does not process it. |

An item can follow this format:

```text
Claim: SMS provider does not retain message content past processing window.
Status: UNVERIFIED
Evidence: retention contract / documentation not yet reviewed.
Owner: Vendor Management + Privacy
Action: confirm log data, processing region, subprocessors, and retention.
Decision impact: cannot conclude storage/sharing scope is clear enough.
```

**Do not turn "unverified" into "none."** Gaps regarding sensitive data types, recipients, or deletion can render a risk assessment unreliable, no matter how nicely the rest is formatted.

## 13. Structured Processing Activity Description Template

Below is a YAML template **for learning and customization**, not a mandatory format of any regulator. Values are illustrative and some fields require verification before use.

```yaml
processing_activity:
  id: "PIA-DEMO-APPOINTMENT-001"
  title: "SMS appointment reminders"
  version: "draft-1"
  status: "DESIGN_REVIEW"
  owner: "Product Owner"
  reviewed_by: ["Data Owner", "Security", "Privacy"]
  business_context: "Booking app, representatives manage appointments for children"
  purposes:
    - id: "P1"
      description: "Create and manage appointments"
      fields: ["child_ref", "slot_ref", "appointment_ref"]
    - id: "P2"
      description: "Send appointment reminders via authorized channel"
      fields: ["contact_phone", "appointment_time"]
  subjects: ["child", "verified_representative", "staff"]
  sensitive_data:
    present: "requires_verification"
    notes: "Review medical information inferred from appointment schedule"
  sources:
    - "mobile_client"
    - "identity_relation_service"
  systems:
    - "api_gateway"
    - "scheduling_service"
    - "scheduling_database"
    - "notification_queue"
    - "sms_provider"
    - "audit_store"
    - "backup"
  recipients:
    - id: "sms_provider"
      fields: ["contact_phone", "minimal_reminder_text"]
      role: "to_be_verified"
      processing_location: "to_be_verified"
      retention: "to_be_verified"
  storage:
    - store: "scheduling_database"
      fields: ["child_ref", "appointment_ref", "appointment_time"]
      retention_rule: "pending_approval"
      deletion_owner: "service_owner"
    - store: "notification_queue"
      fields: ["appointment_ref", "send_state"]
      retention_rule: "delete_after_delivery_or_expiry"
      deletion_owner: "messaging_owner"
  access:
    model: "relation_and_purpose_based"
    summary: "Valid representatives and assigned staff"
  legal_and_notice:
    applicable_requirements: "to_be_assessed"
    transparency_reference: "draft_privacy_notice"
    rights_handling: "to_be_verified"
  evidence:
    - "API contract draft"
    - "Dataflow diagram draft"
  open_questions:
    - "SMS vendor data retention and location"
    - "Backup retention and restore deletion"
  change_triggers:
    - "new_recipient"
    - "new_purpose"
    - "new_sensitive_field"
    - "new_processing_location"
```

The YAML above aligns information across product, engineering, and privacy. It **does not automatically prove compliance**: values like `to_be_verified`, `pending_approval`, and `requires_verification` are real gaps that must be resolved or managed before making appropriate decisions.

### 13.1. Short Table Format for Systems Not Using YAML

| ID | Purpose | Data category | Source | Operation | Destination | Retention | Owner | Evidence |
|---|---|---|---|---|---|---|---|---|
| P1-F1 | Create booking | Child ID + slot time | App + identity | Receive/verify/store | Scheduling DB | Pending approval | Scheduling owner | API schema |
| P2-F1 | Send reminder | Phone + time | Contact service | Send | SMS gateway | Pending verification | Notification owner | Contract/flow |
| P3-F1 | Audit | Actor/resource ref | API | Log event | Audit store | Pending approval | Security owner | Event schema |

This is an abbreviated version of the example; real deployment documentation must add national boundaries, access rights, verification status, and the fields listed above.

## 14. Gathering Evidence via Interviews, Contracts, and Testing

A processing activity usually cannot be described accurately from a single meeting with the product team. Combine multiple evidence types:

| Source | What It Helps Verify | Limitations |
|---|---|---|
| Product requirements and UI flows | Features, purposes, and user actions. | May differ from actual runtime behavior. |
| API contract / schema / SDK config | Fields expected to be sent/received. | Runtime may add metadata or automatic logs. |
| Architecture and dataflow diagrams | Data paths between systems. | Easy to miss queues, caches, backups, background jobs. |
| Authorized log and telemetry inspections | Events, sources, tags, destinations. | Inspection evidence must not expose PII/secrets. |
| Data catalog and database configs | Datasets, tables, fields, and storage locations. | Insufficient to describe each access purpose. |
| IAM/policies and authorization tests | Who accesses data at what level. | Paper permissions may differ from actual permissions. |
| Vendor contracts and docs | Scope, roles, processing regions, subprocessors, retention. | Requires verifying specific implementation/configuration. |
| Deletion/backup/restore tests | Where data remains after lifecycle events. | One test does not prove all cases. |
| Business, security, and privacy interviews | Purposes, bases, accountability, and exceptions. | Must be cross-checked against technical evidence. |

**Do not copy real personal data into DPIA/PIA dossiers** to prove schemas. Use field names, synthetic data, and category descriptions; store configuration evidence and redacted test results. Assessment dossiers also require access control as they may hold system diagrams, vendor lists, and sensitive control details.

### 14.1. Quick Interview Question Set

- Who proposed the activity and who holds decision authority?
- What does each UI step do and which requests does it trigger?
- Are there automated background steps running when the user does not open the app?
- What identifiers does the system use to link users?
- Does data come from the subject directly, a representative, a partner, or inference?
- Is data sent to analytics, logs, alerts, crash reporting, advertising, or support?
- Is the vendor allowed to use data for independent purposes?
- Who can view raw data, bulk-export, or modify permissions?
- Can data be downloaded to devices, put into emails, reports, or backups?
- Who is responsible for TTL cleanup and handling subject requests?
- Are children, sensitive data, large scale, automated decisions, or cross-border transfers involved?
- Did the latest change add new fields, recipients, processing regions, or purposes?

## 15. Collection Limits and Hidden Implicit Flows

Some data streams do not appear in the initial business description yet are still collected:

- Browsers or SDKs attaching cookies, device IDs, advertising IDs, push tokens.
- API gateways logging full URLs, query strings, or `Authorization` headers.
- Tracing and APM automatically capturing parameters, span attributes, or errors containing data.
- Crash reporting capturing screenshots or context containing user information.
- SMS/email services storing notification bodies in status tables or error tickets.
- Databases creating WAL/journals, indexes, snapshots, and recovery replicas.
- Data exported to CSV, BI, data lakes, dashboards, or shared folders.
- Mobile apps retaining offline caches even after account permissions are revoked.

**Verification method:** When describing a "receive then delete" flow, check whether data passes anywhere else during execution. A trimmed payload at the core service does not prove raw data was not logged earlier at the gateway or a library.

## 16. Relationship to Necessity and Risk Assessment

Once the description is complete, the team can move to assessment questions. Do not score risks solely because a field list is finished.

| Description Finding | Question in Subsequent DPIA/PIA Step |
|---|---|
| Collecting exact date of birth to send appointment reminders. | Is day-level precision needed, or can it be omitted from this activity? |
| SMS provider receives content mentioning medical specialty name. | Can a less revealing notification be sent, and who can read the content? |
| Records stored on device and cloud backups. | Do protection and deletion designs cover offline/backup copies? |
| Support staff have permission to query all children's schedules. | Are permissions overly broad for the task and can they be narrowed? |
| Audit retains actor ref/child ref long-term. | Is there risk of behavioral tracking, unauthorized access, or re-identification? |
| Recipients and international storage locations unverified. | Can transfer conditions, sharing, and residual risks be assessed yet? |
| System joins appointments with analytics. | Does the new purpose have proper basis, notice, and minimization? |

Here, **description** provides facts and evidence; **assessment** determines whether processing is necessary/proportionate, what consequences may occur, and which safeguards fit. New data-minimization proposals must become **owned design decisions**, updating the data map and testing post-deployment.

## 17. Version and Change Management

A processing activity description is a living document. Even after an initial DPIA/PIA is approved, systems can change.

### 17.1. Information Requiring Version Control

```text
Activity ID:
Version / status:
Date of snapshot:
Owner and reviewers:
System and API versions:
Purpose and data categories:
External recipients / regions:
Retention and deletion rules:
Evidence references:
Open assumptions:
Decision / next review trigger:
```

Avoid marking a description "always accurate" if only a staging environment was inspected. Specify the inspected environment and timestamp.

### 17.2. Changes That Should Trigger a Review

- Adding purposes such as marketing, model training, scoring, or behavioral analytics.
- Adding sensitive fields, collecting from new sources, or expanding subject groups.
- Adding SDKs/vendors/subprocessors or moving processing/storage regions.
- Shifting from aggregated statistics to individual-level behavioral data.
- Opening new lookup, export, self-service, or permission scopes.
- Extending retention periods or enabling detailed logging/tracing.
- Changing how subject rights, deletion, or backup/restore operate.
- Adding automated processing with significant impact or altering data linkability.
- Discovering data is transferred/logged outside the approved diagram.

Reviews typically start from the **point of change**, then propagate to related components to determine whether updating the assessment or performing additional procedures under law/policy is needed.

## 18. Common Mistakes When Writing Descriptions

| Mistake | Consequence | Fix |
|---|---|---|
| "Collect information to improve the service." | Cannot identify needed fields. | Write purposes per operation and map each field group. |
| Describing only user-visible forms. | Misses SDKs, logs, IPs, IDs, backups, and inferred data. | Inspect technical flows and automated sources too. |
| Drawing only primary DB, omitting queues/caches/exports. | Fails to identify all processing and deletion points. | Dataflow across the entire lifecycle and copies. |
| Calling pseudonymous IDs anonymous data. | Underestimates linkage/trace-back risks. | Record linkability and actual mapping paths. |
| Equating logged-in users with authorized processors. | Misses object-, field-, and purpose-level access controls. | Describe IAM and permissions per operation. |
| Writing "compliant partner" without knowing what they receive. | Cannot evaluate sharing and retention. | Confirm payload, role, processing region, contract, subprocessors. |
| Writing one global TTL for the whole system. | Omits logs, DLQs, archives, backups, and exports. | Retention matrix by store and trigger. |
| Filling every blank cell with "N/A." | Hides information gaps. | Mark unverified status, owner, and next action. |
| Mixing risk conclusions into the description. | Reviewers struggle to verify facts. | Separate facts, assumptions, assessment, and decision. |
| Copying old docs when the product changes. | DPIA/PIA results no longer reflect the system. | Version documents and set review triggers. |
| Putting real user records into assessment docs. | Creates extra copies of sensitive data. | Use field names, sample data, and redacted evidence. |

## 19. Pre-Risk-Assessment Description Completion Checklist

- [ ] Activity has a name, scope, purpose, start/end points, owner, and version.
- [ ] Subject groups and vulnerable contexts (if any) identified.
- [ ] Data category list includes direct, indirect, sensitive, inferred, and audit/telemetry data.
- [ ] Each field or field group mapped to purpose, source, operation, and recipient.
- [ ] Roles, responsibilities, and processing contacts of involved organizations distinguished.
- [ ] Data flow diagram covers client, API, DB, services, queues, logs, backups, and vendors.
- [ ] Each major transfer path states data fields, purpose, permissions, and destination system.
- [ ] Processing/storage locations and international transfer paths described or marked pending verification.
- [ ] People/groups/services permitted to access, export, modify, and delete data described.
- [ ] Retention durations and deletion conditions recorded per store, including derived copies where applicable.
- [ ] Legal conditions, transparency, choice rights, and subject rights handling have verified owners.
- [ ] Exceptions, children's/sensitive data, monitoring, or automated decisions described if present.
- [ ] Evidence from schemas, configs, contracts, and tests recorded by system/version.
- [ ] Assumptions and information gaps not treated as verified facts.
- [ ] List of changes triggering review and document approvers recorded.
- [ ] DPIA/PIA dossier contains no real personal data when synthetic examples suffice.

## 20. Applied Questions

**Scenario 1 — Analytics outside the diagram.** The product team writes that the app only stores appointments in an internal DB. Engineers discover an analytics SDK sends `appointment_ref`, device ID, and screen-open events to an external party.

*Suggested answer:* Add the SDK, fields, source, recipient, processing region, purpose, linkability, retention, and processing conditions to the description. Do not merely add a sentence saying "has analytics": verify technical flows and contracts, then re-assess necessity and risks.

**Scenario 2 — Unknown vendor retention.** The SMS tool sends notifications successfully, but existing documentation does not disclose how long the vendor retains payloads.

*Suggested answer:* Mark "unverified," specify the owner contacting the vendor, evidence to collect, and impacted decisions. Do not write "deleted immediately" without evidence; review results before completing related assessments.

**Scenario 3 — Appears deleted.** When a user cancels an appointment, the database deletes the record immediately. However, queues and backups retain old payloads.

*Suggested answer:* Add queues, retries, DLQs, backups, and restore mechanisms to the map; describe TTLs, deletion conditions, and subject-request scope for each store. Deleting from the primary DB is not enough to conclude data no longer exists.

**Scenario 4 — New purpose.** Once the system stabilizes, the business wants to use appointments to predict future cancellation likelihood.

*Suggested answer:* This may be a new processing activity or a significant change. Describe the prediction purpose, fields and inferred data, automated decisions (if any), access rights, duration, appropriate basis/notice, and supplemental impact assessment per rules/policy.

**Scenario 5 — Children and representatives.** A parent account can view all of a child's appointments even after representation authority has expired.

*Suggested answer:* Describe in detail the relationship verification source, permission conditions, revocation timing, cache/offline state, remaining access paths, and disclosure conditions. Description results serve as input to examine risks and redesign access controls.

## 21. Core Takeaway

**A good processing activity description enables someone who did not build the system to understand and verify: who processes whose data, what data, for what purpose, through which systems and recipients, where, for how long, under what permissions, and how it is deleted.** Descriptions must include commonly overlooked paths such as logs, caches, events, backups, SDKs, and external vendors.

A complete description does not automatically mean an activity is safe; yet if the description is incomplete, subsequent necessity assessments, risk analyses, and mitigations lack foundation. Keep the document **honest about what is verified versus still unknown**, and update it whenever purposes, technologies, or recipients change.

### Further Reading Orientation

- **GDPR, Article 35(7)(a):** where applicable, DPIA content includes a systematic description of envisaged processing operations and purposes. Other clauses cover necessity assessment, risks, and envisaged measures.
- **ISO/IEC 29134 — Guidelines for privacy impact assessment:** methodological guidance for preparing and conducting a PIA.
- **NIST Privacy Framework:** ways to identify data processing flows, roles, risks, and privacy governance outcomes.
- **Guidance from the competent data protection authority at the deployment location:** check thresholds, dossier templates, obligations to prepare/file/maintain assessments, and special processing cases.

The sources above support methodology. For a specific project, determine **currently effective laws, scope of application, dossier obligations, and organizational approval processes** before concluding that the description and assessment meet requirements.
