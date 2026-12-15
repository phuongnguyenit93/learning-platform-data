# Public interest: processing data in the public interest and accountability

## Learning objectives

After this lesson, learners can:

1. Explain **public interest** in data protection and recognize why an activity being "beneficial to the community" does not by itself create a legal ground to process data.
2. Distinguish **public-interest objectives**, **tasks in the public interest assigned by law**, **lawful basis for processing**, **legal obligations**, and **an organization's legitimate interests**.
3. Analyze the necessity and proportionality of a processing activity by purpose, field scope, affected subjects, recipients, and retention period.
4. Design a mapping linking **processing basis**, **purpose ID**, **classification**, **labeling**, **masking**, **sharing**, **retention**, and **deletion**.
5. Describe the accountability evidence and controls required before, during, and after processing.
6. Evaluate real-world scenarios involving public service delivery, epidemiological statistics, contractor processing, AI analytics, and secondary data use.

> **Core question:** Which **public task** is the organization processing data to fulfill, on what **established ground**, and why are **each field, operation, recipient, and time period** necessary?

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this lesson belongs to the **Legal Basis and Accountability** chapter. Decisions on processing grounds must connect to inventory, classification and labeling, collection limits, masking, sharing scope, retention, deletion, logs, copies, and test data across the entire lifecycle.

## 1. What is public interest?

**Public interest** is generally understood as the **benefit of the community or society**, such as public safety, public health, public services, environmental protection, or regulatory functions defined by law.

In data protection, separate at least three layers:

- **Public interest as an objective:** the activity aims toward a specific societal benefit.
- **Public task as authority:** an entity is assigned or permitted to carry out that task under conditions of applicable law.
- **Lawful basis for processing:** the specific condition permitting an activity to process certain data categories for a corresponding purpose, scope, and safeguards.

These three layers are related yet **not identical**. Saying "analyze data to reduce traffic congestion" only states an objective. One cannot conclude from that alone that a company may collect precise movement histories of all users and sell them to third parties.

### 1.1. Familiar example

An agency tasked with coordinating disaster relief wants to know how many households need assistance in each area. The activity may serve the public interest. However, the implementation team must still determine:

1. What **task and authority** does the agency or executing unit have under applicable regulations?
2. Is the actual output **household counts per area** or a **list of households requiring on-site visits**?
3. Are full names, phone numbers, exact street addresses, or individual health details needed?
4. Which units receive personal data and for how long?
5. Which information can be aggregated, masked, deleted, or restricted after completing the task?

Even a public-benefit goal requires data-reduction design and appropriate safeguards.

### 1.2. Why be cautious with the word "public"?

"Beneficial to many people", "supported by media", "state-funded", or "used by a public agency" do not automatically turn every processing operation into a validly grounded public task. The nature of the entity, assigned task, and processing conditions must be verified **for each activity**.

In particular, a private business providing software to a state agency **does not implicitly hold authority to reuse received data for its own purposes**. Roles, agreements, instructions, and grounds must be established for each processing activity.

## 2. Distinguishing legal and governance terms

| Concept | Core question | Confusion to avoid |
|---|---|---|
| **Public interest** | Which societal/community objective is served? | A good objective does not grant right to collect all data |
| **Public task / exercise of official authority** | Which public-interest task or official authority is vested in the entity? | Do not infer merely from being linked to government |
| **Lawful basis** | Which ground permits processing under applicable law? | Not identical to an objective description |
| **Legal obligation** | Which specific legal duty mandates processing? | Distinct from processing to perform a public task |
| **Legitimate interests** | In frameworks with this concept, do a party's interests meet conditions as a basis? | Not automatically public interest |
| **Consent** | Is consent used as the processing condition for the stated purpose? | Not a catch-all solution for all public-task processing |
| **Data necessity / proportionality** | Are these fields and granularity needed to achieve the purpose? | A processing basis does not justify over-collection |
| **Accountability** | Who is accountable and where is execution evidence? | Checking a "compliant" box is insufficient |

### 2.1. GDPR reference example

Under the European Union's **GDPR**, Article 6(1)(e) addresses processing necessary for the performance of a **task carried out in the public interest** or in the **exercise of official authority** vested in the controller. The basis for such processing must be laid down in relevant law pursuant to Article 6(3).

That **differs** from Article 6(1)(f), which concerns **legitimate interests**. These are distinct bases with distinct applicability conditions; do not pick one just because the names sound similar.

If processing **special categories of data** under the GDPR, **additional** rules must be examined, such as conditional exceptions in Article 9. The notion of **substantial public interest** in Article 9(2)(g) does not mean skipping Article 6 basis requirements, necessity, or safeguards. Contexts like public health or research also carry separate rules and conditions.

This example explains the terminology of one specific framework, **not a list of grounds applying by default in Vietnam or every country**. When designing systems, determine the law, entity type, data type, authority, and rules genuinely applicable to each context. Do not treat a sample statutory code as an actual legal approval.

### 2.2. Three examples to distinguish grounds

- **Public agency assigned to regulate an activity:** may need to evaluate a basis tied to a public task under the applicable legal system.
- **Organization required to file a statutory report:** may need to assess a basis tied to a legal obligation rather than assuming a public task.
- **Business wanting to analyze its service to grow revenue:** business benefit does not become a public task; it must assess another appropriate basis, purpose, and data limits.

**Legal conclusions always depend on circumstances.** The designer's role is to accurately describe the activity and provide evidence for competent functions to assess, then enforce the decision in software.

## 3. Conditions for assessing an activity proposed as in the public interest

When receiving a proposal, use the following question sets.

### 3.1. Verifiable task and authority

- **Who** proposed it and **who** actually decides how processing occurs?
- In which statute/regulation is the task described?
- Which subject groups, regions, and time windows does the task cover?
- Which collection, joining, sharing, or publication operations fall within scope?
- Is the implementing unit the decision-maker or merely a vendor processing on instructions?

If documentation is unclear, mark **NEEDS_LEGAL_REVIEW** or equivalent. Do not open new access paths based solely on "serving the community".

### 3.2. Purpose and outcome must be specific

Write purposes tied to a verifiable outcome:

- "Aggregate accident counts by route and month to prioritize safety measures."
- "Contact eligible households in disaster-warning zones to assist evacuation."
- "Generate regional case-count reports within assigned task scope and applicable rules."

"Use all available data to create social value" is too broad. From an overly broad purpose, you cannot consistently limit collected fields, recipients, or retention periods.

### 3.3. Necessity and proportionality

Ask for each field:

1. If this field is removed, can the task still be completed another way?
2. Can aggregated data, de-identified data, reference IDs, or boolean flags replace plaintext?
3. Is person-level data needed, or only group statistics?
4. Is house-number precision needed, or only district/ward?
5. Is continuous collection needed, or per-wave/per-event?
6. Is access to all records needed, or only subjects within task scope?
7. Must raw data be retained after the processing step completes?

**Proportionality** also requires examining the degree of intrusion and impact on affected individuals relative to the goal, alongside feasible safeguards. A public-benefit objective is not a blanket license for maximum individual surveillance.

### 3.4. Transparency, individual rights, and use limits

Identify notice obligations, exercisable rights, and applicable limits or exceptions under the specific legal framework. Do not assume all rights or exceptions are identical across different processing bases.

Data collected for disaster management does not automatically become usable for advertising, commercial scoring, or training models for other purposes. **Secondary use** must be evaluated separately for compatibility, basis, and safeguards.

### 3.5. Roles and accountability

The decision record must show:

- Who determines the purposes and means of processing?
- Who acts strictly on instructions?
- Who owns the data asset and system?
- Who approves the basis, scope, sharing conditions, and retention?
- Who handles data requests and execution drift?
- Who holds authority to pause, modify, or revoke a processing purpose?

Do not use one generic **owner** label to stand in for every responsibility when actual roles differ.

## 4. Process for checking public interest before deployment

~~~mermaid
flowchart TD
    A["Request to process for public purpose"] --> B["Describe task, output, accountable parties"]
    B --> C["Verify authority and applicable processing conditions"]
    C --> D{"Are basis and scope clear?"}
    D -- "Not yet" --> X["Require legal/policy review; do not open new flow"]
    D -- "Clear" --> E["Inventory sources, data types, recipients"]
    E --> F["Check necessary data and lower-data alternatives"]
    F --> G["Assess risk, classification, and impact"]
    G --> H["Design permissions, masking, sharing, retention, deletion"]
    H --> I{"Owner and competent roles approved?"}
    I -- "No" --> X
    I -- "Yes" --> J["Record in purpose registry and versioned policy"]
    J --> K["Test permissions, excess data, logs, and copies"]
    K --> L["Operate, monitor, audit, and review"]
    L --> M{"Purpose, source, or recipient changed?"}
    M -- "Yes" --> B
    M -- "No" --> L
~~~

### Step 1 — Describe the public activity and boundaries

Draft a **purpose statement** specifying the task, output, served population, processing operations, and endpoint. List planned data sources, recipients, and operating areas.

Good example: "Aggregate necessary indicators by area to coordinate relief stations during flooding; provide contact lists of households requiring direct assistance only to assigned response teams."

Weakly grounded example: "Collect all household information to analyze whenever needed."

### Step 2 — Link basis references and confirm authority

Reference the actual statute/mandate, version, scope, and internal competent review decision. Distinguish the task-assigning basis from rules permitting processing of **specific data categories**, especially sensitive data or data carrying extra conditions.

If the basis is unverified, explicitly mark **unapproved**. Never substitute an arbitrary string like "PUBLIC_INTEREST=TRUE".

### Step 3 — Define minimum necessary data

Build a table by **purpose → field → operation → recipient → retention**, marking REQUIRED, CONDITIONAL, NOT_NECESSARY, or NEEDS_REVIEW. Include data in logs, exports, events, backups, and partner systems.

### Step 4 — Classify and assess impact

Evaluate source data sensitivity, identifiability, derived data, linkage risk, scale, and consequences of improper access. If the activity poses high risk under applicable criteria, conduct an impact assessment and required supplemental steps before going live.

Never lower classification just because the purpose serves the community. **Health status or contact addresses in an emergency can still be highly sensitive.**

### Step 5 — Design controls and approve

Enforce field allowlists, task- and record-scoped authorization, masking where sufficient, and restrictions on recipients, purposes, and durations; retain evidence explaining why lower-data options were chosen.

### Step 6 — Test and monitor

Test whether unauthorized users, out-of-region units, or new consumers are blocked; check for excess data in payloads and copies; verify cessation of processing and deletion when conditions end.

## 5. End-to-end example: community disaster relief system

**Academic assumption:** an agency is tasked with organizing resident relief during a natural disaster. A technology contractor is hired to run the relief registration software. Which legal basis applies in reality must be checked by competent authorities under current law; do not infer it from this example.

Proposed features:

- **A — Statistics:** count households needing relief by area to allocate resources.
- **B — On-site coordination:** provide contact details and locations of identified households to assigned field teams.
- **C — Public reporting:** publish regional relief statistics.
- **D — Commercial exploitation:** the contractor wants to use collected phone numbers to advertise its own services.

### 5.1. Defining purposes and data per feature

| Feature | Required outcome | Potentially needed data | Data that can be reduced/excluded |
|---|---|---|---|
| **A. Resource allocation** | Household counts and needs by area | Area code, need category, household count | Do not export phone numbers or street addresses into summary reports |
| **B. On-site assistance** | Locate the right household and contact when needed | Location sufficient to arrive, appropriate contact channel, case ID | Do not show histories of other households; assigned team only |
| **C. Public reporting** | Aggregated metrics for transparency | Grouped figures at reviewed aggregation level | Do not publish individual lists, exact coordinates, or small cells risking identification |
| **D. Contractor marketing** | Send commercial messages | Separate proposal, ungrounded in relief task | Do not reuse phone numbers by default merely because the contractor operates the system |

This example shows **one data source** can yield vastly different processing needs and conditions across features.

### 5.2. Illustrative classification design

An organization might design an internal taxonomy such as:

| Data group | Suggested tier pending assessment | Rationale and controls |
|---|---|---|
| Total household count reports at sufficient scale | INTERNAL or tier per review | Assess inference risk; protect integrity before publication |
| Specific household address and contact channel | CONFIDENTIAL | Access scoped to assigned team; masking when plaintext isn't needed |
| Health conditions or special assistance needs | High tier per assessment, possibly RESTRICTED | Minimal data limits; strictly roles needing to see; check extra conditions |
| System access secrets | RESTRICTED | Secret manager, never logged, lifecycle control |

**PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED** here are strictly internal tier examples, not a classification scale mandated by any law.

For aggregated reports, assess **re-identification risk from small groups, sparsely populated areas, or external dataset linkage** before publishing. Aggregated data is not automatically safe for public release.

### 5.3. Sketching data flows and trust boundaries

~~~mermaid
flowchart LR
    U["Residents / registration source"] -->|"Fields needed for registration only"| API["Intake gateway"]
    subgraph ORG["Controlled operating zone"]
        API --> CORE["Coordination system"]
        CORE --> DB[("Restricted case store")]
        CORE --> AGG["Aggregation service"]
        CORE --> AUDIT["Data-minimized technical logs"]
    end
    CORE -->|"Cases within assigned area/task"| TEAM["Assigned relief team"]
    AGG -->|"Reviewed aggregated metrics"| PUB["Public report"]
    DB -->|"Controlled backups"| BACKUP[("Backup store")]
    VENDOR["Tech contractor"] -.->|"Access strictly per assigned task"| CORE
~~~

The map should be supplemented with lists of actual systems, APIs, columns, copies, storage regions, and owners. The arrow **contractor → system** illustrates conditional access in the example—it does **not** mean the contractor may use data for its own purposes.

### 5.4. Needs matrix by recipient

| Asset/field | Purpose ID | Recipient | Necessity status | Condition |
|---|---|---|---|---|
| household_case_id | SUPPORT_CASE_MANAGEMENT | Coordination unit | REQUIRED | Handling exact case |
| location_detail | FIELD_ASSISTANCE | Assigned team | CONDITIONAL | Needed for on-site visit; scoped to exact area |
| contact_method | FIELD_ASSISTANCE | Assigned team | CONDITIONAL | Contact needed to deploy |
| support_category | RESOURCE_PLANNING | Aggregation service | REQUIRED at sufficient granularity | Exclude unnecessary personal identifiers from output |
| household_health_note | PUBLIC_SUMMARY | Public report | NOT_NECESSARY | Do not publish in clear |
| household_phone | VENDOR_MARKETING | Contractor | NOT_APPROVED | Do not use for proposed purpose without separate ground |

**NOT_APPROVED** is a policy status, not a classification tier. Data protection tier and per-purpose usage permissibility must be managed separately.

## 6. Assessing necessity: public-benefit goals do not eliminate data minimization

A common design mistake is arguing that **because it serves the community**, the system should store as much as possible "just in case of emergency". That leads to overly broad collection, wide read access, and no endpoint.

Appropriate assessment:

| Question | Over-collection design | Minimization direction |
|---|---|---|
| Need to notify certain households? | Collect all phone numbers across a region | Keep contact channels only for subjects within necessary operational scope |
| Need to allocate resources? | Export person-by-person lists to every manager | Produce regional aggregated demand tables |
| Need to verify eligibility? | Store full raw identity documents across all services | Check whether verification outcomes and minimal allowed evidence suffice |
| Need coordination for a few days? | Grant indefinite plaintext access | Shift/task-scoped permissions with expiration |
| Need to debug software errors? | Log entire requests containing household info | Log error codes, trace IDs, timestamps, and necessary metadata |
| Need load testing? | Copy real resident lists to staging | Synthetic data matching distribution and edge cases |

Even when a field is genuinely needed, you can still reduce **granularity, record count, duration, frequency, and number of recipients**. Minimization is not simply dropping database columns.

### 6.1. Necessary data is conditional

Some fields are needed only when a condition occurs:

- Contact info: **when direct contact is required** and an appropriate channel exists.
- Exact location: **when an on-site visit is needed**; regional planning may need only aggregated zones.
- Special assistance info: **when directly relevant to an authorized aid measure** with extra controls.
- Recipient identifier: needed for a single operational workflow, not necessarily published in public reports.

Therefore, record the relationship **field + purpose + condition + recipient**, avoiding a blanket **necessary=true** label across the whole case store.

### 6.2. Proportionality must be tested

If a tool continuously collects precise coordinates of every resident to draw district-level demand maps, the implementation team must explain why that method is necessary and why less intrusive options fail the task. Without strong justification and suitable conditions, adjust the design before deployment.

## 7. Accountability: what evidence is needed?

**Accountability** is the ability to show that the organization has **identified, approved, implemented, monitored, and reviewed** processing conditions, backed by inspectable evidence. A public-benefit purpose does not relax this requirement; in high-scale, high-impact scenarios, traceability matters even more.

### 7.1. Minimum decision record

| Field | Role |
|---|---|
| purpose_id, purpose_statement | Identifies concrete purpose and output |
| public_task_reference | Reference to verified task/authority |
| legal_basis_assessment_id | Record assessing basis/conditions under applicable law |
| controller/decision_maker | Party deciding purposes and means under applicable role rules |
| processor/recipient | Party processing on instructions or permitted recipient |
| data_assets, categories | Fields/assets actually involved |
| necessity_by_field | Why each field is REQUIRED, CONDITIONAL, or unnecessary |
| classification, labeling | Protection tier and metadata labels |
| access, masking, sharing | Permissions, visibility level, recipients, and limits |
| retention_policy_id, deletion_rule | Duration and how processing ends |
| risk_assessment_id | Risk/impact assessment outcome where required |
| approvals, effective_at, review_due | Approver, effective date, and review schedule |
| evidence_links | Links to API contracts, configs, tests, data maps, audits |

Do not fill in a string like **PUBLIC_INTEREST_APPROVED** in place of verifying grounds. References must point to real records within appropriate scope and validity windows.

### 7.2. Structured metadata example

The template below **contains no real personal data** and is **not a legally mandated template**:

~~~yaml
purpose_id: DISASTER_FIELD_ASSISTANCE
purpose_statement: "Coordinate direct assistance for households within task scope"
decision_state: APPROVED
task_reference: TASK_REVIEW_EXAMPLE_01
legal_basis_assessment_id: LEGAL_REVIEW_EXAMPLE_01
decision_owner: public_service_data_owner
policy_version: "1.0"
sources:
  - assistance_registration
asset_rules:
  - field: household_case_id
    necessity: REQUIRED
    permitted_operations: [LOOKUP_ASSIGNED_CASE]
  - field: location_detail
    necessity: CONDITIONAL
    required_when: "assigned_team_needs_on_site_visit"
    permitted_operations: [READ_FOR_ASSIGNED_VISIT]
  - field: contact_method
    necessity: CONDITIONAL
    required_when: "approved_direct_contact_needed"
    permitted_operations: [CONTACT_FOR_ASSISTANCE]
excluded_from_public_output:
  - exact_address
  - contact_method
  - sensitive_notes
allowed_recipients:
  - authorized_dispatch_team
  - assigned_field_team
classification: CONFIDENTIAL
retention_policy_id: RET_FIELD_ASSISTANCE_EXAMPLE_V1
change_triggers:
  - NEW_PURPOSE
  - NEW_RECIPIENT
  - NEW_FIELD
  - RETENTION_CHANGE
~~~

The value **APPROVED** merely illustrates status in an approved hypothetical scenario. In real systems, it is meaningful only with real evidence and controls. **Legal basis reference** should be managed separately from purpose decisions; one purpose may involve different processing conditions depending on data types and operations.

### 7.3. Operational trails

Track who **accessed**, **changed labels**, **exported data**, **approved recipients**, **extended retention**, or **terminated a purpose**, within permitted log limits. Audit logs should include object ID, action, timestamp, controlled actor identifier, and outcome; avoid turning audit logs into full copies of sensitive content.

## 8. Roles: decision-makers and entities processing on task

In a public-interest project, the following groups may appear:

| Operational role | Typical responsibilities |
|---|---|
| **Public-task / decision-making entity** | Clarifies task, purpose, scope, and processing conditions per actual legal role |
| **Data owner** | Approves data scope and protection policies inside the organization |
| **System owner** | Verifies systems, interfaces, copies, technical permissions, and operations |
| **Processing contractor** | Operates strictly within instruction/contract scope; safeguards, reports incidents, and supports lifecycle per obligations |
| **Field team / data beneficiary unit** | Processes only data needed to execute assigned tasks |
| **Security/Privacy/Legal/Compliance** | Reviews risks, rules, impact assessments, sharing conditions, and records |
| **Data steward** | Maintains catalog, taxonomy, labels, lineage, and metadata quality |

Internal business role names **do not determine** an organization's legal role. Examine who actually determines purposes and means of processing, who acts on instructions, and inter-party relationships under applicable law.

### 8.1. Contractors have no implicit right to reuse data

Suppose a tech firm processes household lists to support a public agency. The firm cannot cite "public-interest project" to use that list for advertising, product R&D, staff training, or training AI for its own purposes. Every new use requires independent evaluation of roles, basis, agreements, purposes, and necessary data.

When the service contract ends, the data map must show where copies live and how return, deletion, or restricted retention applies per competent decision.

## 9. Enforcing policies by purpose, task, and record

Systems must not use a single **PUBLIC_SERVICE_USER** role to grant read access across the entire database. Combine:

- Authenticated identity.
- Approved task and purpose.
- Assigned region, shift, or cases.
- Permitted operations and genuinely needed data granularity.
- Task validity window and status.
- Classification, labels, and access rules for sensitive data.

Pseudocode:

~~~text
function authorizePublicTaskAccess(actor, asset, purpose, operation, context):
    decision = purposeRegistry.lookup(asset.id, purpose)

    if decision is missing:
        return DENY_AND_REVIEW

    if decision.state != APPROVED or decision.isExpired():
        return DENY_AND_REVIEW

    if not decision.hasVerifiedTaskAndBasisReference():
        return DENY_AND_REVIEW

    if not actor.isAuthenticated or not actor.hasAssignedTask(context):
        return DENY

    if not actor.canPerform(operation, asset, purpose, context):
        return DENY

    if not context.matchesAllowedRegionAndCase():
        return DENY

    allowedFields = decision.fieldProjection(operation, context)
    return ALLOW_WITH_MINIMAL_FIELDS_AND_AUDIT(allowedFields)
~~~

This is **illustrative pseudocode**, not a verbatim deployable library. In real systems, purposes and tasks must come from a **trusted source**—never accept a caller passing a **PUBLIC_INTEREST** string as sufficient to bypass authorization.

### 9.1. Restricting data at outputs

Examples:

| User or system | Needed outcome | Accessible data level |
|---|---|---|
| Resource allocation team | Households needing aid by area | Aggregated tables without identifying info |
| Direct relief team | Assigned case list | Only case ID, location, and needed contact |
| System administrator | Service health and errors | Technical metadata; no default full profile access |
| Public metrics portal | Approved indicators | Statistics checked for re-identification risk |
| Maintenance contractor | Requested debugging | Redacted logs or monitored restricted access |
| External party with no approved purpose | No output permitted | Deny |

Enforcement must span APIs, direct queries, warehouses, BI, export files, event buses, and support tools—not stop at UI screens.

## 10. Retention and deletion when a public task ends

A task may need data while active without needing to keep all data afterward. At the same time, separately defined record-keeping or dispute/audit obligations may exist.

Separate states:

| State | Meaning | Control |
|---|---|---|
| **ACTIVE_TASK** | Task is underway | Assignment-scoped access and minimal data |
| **TASK_ENDED** | Routine processing need has ended | Stop corresponding permissions and processing flows |
| **RESTRICTED_RETENTION** | Identified restricted retention purpose/ground exists | Restrict roles, queries, and time limit |
| **DELETE_OR_DEIDENTIFY** | No retention ground remains for that data subset | Delete/transform per policy and verify |
| **HOLD_EXCEPTION** | Valid preservation requirement with separate scope | Record reason, approver, timeframe, and periodic review |

**Do not invent a universal "30 days" or "7 years" limit** for every system. Each retention policy must rest on purpose, data type, applicable obligations, and actual circumstances. In a multi-purpose system, each derived dataset may have its own lifecycle.

### 10.1. Deletion extends beyond the primary database

The lifecycle map should cover:

- Operational databases and replicas.
- Caches, queues, dead-letter queues, and retry payloads.
- Logs, traces, APM, export files, and shared drives.
- Data warehouses and aggregated tables still capable of linkage.
- Field team devices or apps.
- Contractor/recipient systems and copies.
- Backups, snapshots, archives, and recovery data.
- Staging/test environments and AI training/evaluation datasets if any.

For backups, deletion policies may rely on rotation cycles and procedures ensuring expired data is not reused on restore. Never claim a deletion command at source instantly erases every copy across all systems.

## 11. Sensitive data and additional assessments

A community-service task may involve health data, exact locations, lists of vulnerable individuals, or financial details. Examine data types, applicable rules, sensitivity, and exposure consequences.

Key assessments:

- **Sensitivity:** classify by actual data, not the "public-good" label of the project.
- **Necessity:** must person-level data be processed, or can aggregation work?
- **Scope:** strictly needed subjects, regions, periods, and roles.
- **Combining sources:** does joining a new dataset create a more sensitive profile?
- **Public output:** can individuals be inferred from small cells?
- **Impact:** could inaccurate data or automated decisions omit someone, discriminate, or leak info?
- **Additional conditions:** specially protected data or high-risk activities may require extra assessment/procedural steps.

### 11.1. "Masked" does not mean share arbitrarily

Masking, pseudonymization, tokenization, encryption, or aggregation reduce some risks without automatically making data anonymous. A party with decryption keys, token lookup tables, or auxiliary data can re-link individuals. Classification of derived datasets must reflect actual assessment, not merely the transformation name.

### 11.2. Publishing statistics for transparency

Transparency outputs do not require publishing individual records. When publishing, specify **which indicators are needed**, aggregation level, small-cell inference risk, update cadence, and data integrity controls. Organizations need an output approval workflow separate from source data use decisions.

## 12. Logs, backups, tests, and AI from a public-interest perspective

### 12.1. Logs and monitoring systems

Tracing actions in a public service is an identifiable operational purpose. However, logs should record only necessary items such as **timestamp, action type, result code, trace ID, controlled account identifier, and case reference**. Avoid putting full profile content, addresses, authentication secrets, or health details into logs.

Auditing and observability may have different purposes/retention; evaluate and separate them when appropriate. Never dump plaintext into logs "for future accountability".

### 12.2. Backups

Backups exist for operational recovery; they do not authorize using backups for commercial analytics or model training. Restore permissions, retention limits, encryption, cross-region copies, and post-restore handling must be documented.

### 12.3. Test data

A team testing a relief allocation system does not automatically need names and contact numbers of tens of thousands of real people. Generating **synthetic data** matching structure and edge cases is usually the first option to evaluate. Exceptions using real data require separate purpose, scope, permissions, duration, and approval.

### 12.4. AI and analytics

Using data to aggregate relief demand differs from using full profiles to **train predictive individual-behavior models**. Specifically verify:

- Does the new purpose fall within the established task?
- Are plaintext data, personal identifiers, free text, or full histories needed?
- Does the model provider receive and retain data/prompts/embeddings/checkpoints?
- Could outputs affect benefit allocation or create sensitive inferences?
- Can synthetic data, de-identified subsets, or reduced granularity be used?
- Are there mechanisms for error review, preventing out-of-purpose use, retention, and deleting derived data?

Do not treat embeddings or trained models as exempt from data protection. Evaluate recoverability, linkability, and lifecycle duties appropriately.

## 13. Purpose changes and re-evaluation duties

Changes that should trigger review:

| Change | Questions to check |
|---|---|
| Adding a new analytics purpose | Does it fit the current task and permitted conditions? |
| Adding a partner or contractor | Which fields does the new party receive, under what role and limits? |
| Collecting additional health or location data | Is it genuinely needed and are extra conditions met? |
| Expanding regions/subjects | Do the task scope and decisions cover them? |
| Moving production data to test | Is there a testing purpose and lower-risk data option? |
| Adding an AI/BI system | Are there new flows, recipients, derived sets, and risks? |
| Extending retention period | What need and ground justify keeping data longer? |
| Expanding access from assigned team to all staff | Why is expansion needed and are per-record controls intact? |
| Ending the task | Which permissions must be revoked, and which data deleted or restricted? |

When purpose, authority, or permitted conditions change, **do not just edit a label name**. Update records, policies, data maps, permissions, API schemas, jobs, retention, and related tests.

## 14. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| "Serving the community so no processing basis is needed" | Ignores task/authority and applicability limits | Verify basis, roles, and conditions per activity |
| Confusing public interest with legitimate interests | Picks wrong evaluation logic | Distinguish terms and concrete regulations |
| "Public agency owns the system so any data can be used" | Processes data outside the assigned task | Bind permissions to purpose, operation, and scope |
| Accepting an APPROVED label sent by client | Allows bypassing permissions via arbitrary parameters | Verify workflows and decisions from trusted sources |
| Collecting granular data to make summary reports | Broad intrusion, higher leak risk | Aggregate in a narrow zone; export only needed results |
| Assuming contractor may use data for its own products | Introduces out-of-scope purposes/recipients | Govern roles and limits per agreements/rules |
| Ignoring sensitive data because of "public good" | High risk to affected individuals | Classify/assess extra conditions and safeguard accordingly |
| Attaching a retention ID without deletion | Data persists with no endpoint | Build jobs, monitoring, copy handling, and evidence |
| Putting plaintext in audit logs "for accountability" | Logs become a new sensitive data store | Record only auditable metadata; apply redaction |
| Using production snapshots for testing by default | Replicates real data to broader-access environments | Synthetic data; reviewed and time-limited exceptions |
| Publishing small-group data for "transparency" | Re-identification risk | Pre-publication review; adjust granularity |
| Editing policies without keeping history | Unknown which rule applied during processing | Version, effective dates, audits, and old decisions |

## 15. Practical exercise: evaluating a community-service data proposal

A hypothetical local agency wants to design a system **tracking assistance needs during prolonged heatwaves**. The project team proposes collecting: full name, phone number, exact address, age, health information, area code, household size, and app access history.

Three units want to use the system:

1. **Coordination team** needs household counts requiring cooling shelters by area.
2. **Direct relief team** needs to contact and locate specific assigned cases.
3. **Software vendor** wants to use access history and contact details to build location-based advertising.

### Tasks

1. Write two appropriate purpose statements for the coordination team and direct relief team.
2. Explain why the goal "reduce heatwave risk" is insufficient to establish a processing ground; list evidence of authority and conditions requiring verification.
3. Build a table of **REQUIRED**, **CONDITIONAL**, and **NOT_NECESSARY** fields per purpose, with rationales and data-reduction options.
4. Propose classification and access restrictions for health/address information.
5. State how to control the vendor's data usage.
6. Design one authorization test and one data-minimization test.
7. Describe how data and copies are handled when the relief wave ends.

### Reference solution approach

**Purpose 1 — Coordination:** "Aggregate cooling-shelter demand by area during the assigned task period to allocate resources." Outputs prioritize **area codes, need categories, and aggregated counts**; phone numbers, plaintext addresses, and individual health records are typically unnecessary in summary reports.

**Purpose 2 — Direct relief:** "Contact and guide assigned cases to appropriate assistance locations." May require **case ID, location, and contact channel** under specific conditions; health details should be considered only when directly relevant to assistance, under permitted conditions and narrow permissions.

**Basis/authority:** verify actual assigned task, decision-making entity, regulations and conditions for planned data categories, subject/area/time limits, transparency duties, and extra requirements for sensitive data. Do not pick a hypothetical statute or basis without verification.

**Vendor:** must not use data for advertising outside task scope. Separate the proposed purpose, assess a separate basis, and block data egress paths lacking proper approval.

**Illustrative tests:**

~~~text
GIVEN purpose = AREA_RESOURCE_PLANNING
AND   recipient = public_planning_dashboard
WHEN  dashboard requests report
THEN  output contains only approved regional aggregates
AND   excludes phone, exact_address, health_notes

GIVEN purpose = VENDOR_AD_TARGETING
AND   decision_state = NOT_APPROVED
WHEN  vendor_workload requests personal_contact_data
THEN  access is denied
AND   denial is audited
~~~

**Task completion:** revoke shift/task permissions, determine subsets still requiring restricted retention under separate grounds, delete expired subsets in primary systems and copies per policy; inspect queues, logs, exports, backups, test systems, and recipient data. Do not assume all records must be deleted immediately or kept forever; decisions must be established and verified.

## 16. Public interest and accountability checklist

- [ ] Defined a concrete **public purpose**, measurable output, and accountable unit.
- [ ] Verified **task/authority reference and processing basis** under applicable law.
- [ ] Distinguished public-benefit activities, legal obligations, legitimate interests, and other processing conditions.
- [ ] Determined true roles of parties and contractor data-use boundaries.
- [ ] Inventoried sources, assets, fields, copies, recipients, and data lineage.
- [ ] Assessed necessity of every field by purpose, operation, recipient, and actual condition.
- [ ] Tested lower-data alternatives, aggregated data, or reduced granularity.
- [ ] Evaluated classification, sensitive data, re-identification potential, and impact.
- [ ] Maintained metadata labels and purpose registry with owner, version, status, and approval evidence.
- [ ] Scoped access by task, record, region, and time; enforced masking and export allowlists.
- [ ] External recipients receive only necessary data within permitted scope.
- [ ] Retention, deletion, exceptions, and recovery workflows have verification procedures.
- [ ] Logs, telemetry, queues, backups, tests, and AI/analytics are inside review scope.
- [ ] Tested positive flows, denials, excess data, and post-expiry usage.
- [ ] Established re-review triggers when tasks, purposes, recipients, fields, or retention periods change.

**Remember:** Public interest indicates **the community benefit toward which an activity aims**. Processing data additionally requires evidence of **task, authority, legal ground, necessity, proportionality, and practical controls**. Only by connecting those decisions with classification, labeling, minimization, masking, sharing, retention, and deletion across the entire lifecycle can an organization account for why data is used and protected within defined boundaries.
