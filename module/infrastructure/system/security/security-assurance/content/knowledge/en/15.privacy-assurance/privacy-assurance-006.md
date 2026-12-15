# Purpose limitation: Restricting data processing purpose and Privacy Assurance evidence

## 1. Why must "using data for the right purpose" be proven?

An HR SaaS service collects names, contact numbers, payroll bank accounts, and employee records to **manage human resources, calculate, and disburse payroll**. Sometime later, the product team wants to use the same dataset to **train an employee attrition prediction model**, marketing wants to segment customers to send ads, and support wants to view payroll records to handle technical tickets.

All of these activities can occur after users have logged in validly and the database is encrypted. However, **data read permissions and technical access capability do not automatically grant authority to use data for a new purpose**. An employee authorized to run payroll reports is not necessarily permitted to feed that data into marketing or behavioral analytics.

**Purpose limitation** is the governance principle requiring **collecting and processing personal data for clearly defined, permitted, and transparent purposes under applicable requirements**, while controlling **further processing** so it does not silently expand into unauthorized purposes. An organization must know:

1. **For what purpose** data was collected, with what basis source and accountable owner.
2. Each use/sharing/transformation activity **serves which approved purpose**.
3. When a new purpose arises, whether **assessment, approval, and related obligations** must be completed before processing.
4. Whether the system has **security/privacy controls and actual evidence** enforcing purpose boundaries, or merely promises.

Within the **Privacy assurance** chapter of module **SECURITY_SECURITY_ASSURANCE**, this lesson links the purpose principle to **evidence-based assessment that the system meets security objectives**, spanning risk, requirements, security controls, testing, auditing, finding deviations, remediation, and continuous monitoring in development/operations.

> **Legal scope:** concepts such as "specified purpose", "compatible further processing", "processing basis", "consent", "data subject rights", and notice duties have different rules depending on jurisdiction, data types, relationships between parties, and applicable laws/contracts. This lesson teaches design and assurance methodology, **not asserting that any single legal provision applies to every system**. In real deployments, Legal/Privacy must confirm current obligations and record basis sources in the file.

**Learning outcomes:** after this lesson, you can design a purpose register, bind purposes to data flows and secondary processing, distinguish purpose from legal basis/consent, evaluate purpose changes under applicable requirements, design purpose-aware controls, gather provenance-backed evidence, and assess residual risk.

## 2. How purpose limitation differs from adjacent concepts

| Concept | Question to answer | Example | What it does not prove on its own |
|---|---|---|---|
| **Purpose specification** | Why is data collected/processed? | Payroll calculation under Tenant A's service contract. | That data is used for the right purpose at runtime. |
| **Purpose limitation** | Is processing kept within permitted purposes, including further use? | Payroll data does not automatically flow to marketing. | That all other security controls pass. |
| **Lawful basis / authorization to process** | Which legal/contractual basis or condition permits processing? | Basis determined per purpose and circumstance. | That a vague purpose automatically becomes specific. |
| **Consent** | When consent is required/applied, how did the subject choose? | Agreeing to use data for an optional feature. | That every purpose necessarily relies on consent; or consent unlocks all access. |
| **Transparency/notice** | What activities are data subjects informed about? | Understandable info on processing, sharing, and duration per obligations. | That notice text matches running data pipelines. |
| **Data minimization** | For a purpose, is data collected/read/returned excessive? | Only employee ID and amount needed for reconciliation. | That the processing purpose was approved. |
| **Access control** | Who/which unit may perform operations on resources? | Support views profiles only with a valid ticket. | That every technically valid access serves a valid purpose. |
| **Storage limitation/retention** | Until what time/condition is data kept? | Delete or restrict data when purpose ends, barring other valid retention bases. | That every use during retention matches purpose. |
| **Security assurance** | Are controls designed, implemented, and operated per criteria with evidence? | Negative tests block out-of-purpose analytics jobs. | Unilateral determination of legal requirements without applicable sources. |

**A system can pass encryption and authorization yet still fail purpose limitation.** For example, an analytics team holds DB read rights granted by an admin, yet uses HR data for commercial research outside permitted purposes.

Conversely, a valid processing purpose **does not eliminate** security requirements: payroll APIs must still isolate tenants, restrict privileges, protect data in transit/at rest, log appropriate audits, and support recovery.

### 2.1. How specific must "purpose specification" be?

Phrases like "data analytics", "improve service quality", or "business needs" easily become **overbroad blank checks** without explanation, boundaries, and approval mechanisms. A verifiable purpose must answer:

- **Business outcome:** payroll calculation, appointment reminders, anomaly detection, complaint handling.
- **Subjects and data:** which records, which fields, belonging to which individuals/tenants?
- **Operations:** collect, look up, aggregate, train models, share, retain, delete.
- **Actors/recipients:** internal teams, providers, or which tenants?
- **Scope and conditions:** environments, transaction types, timeframes, operation limits.
- **Authorization source and obligations:** who determined it, applicable conditions, notice/consent or other mechanisms if needed.

A purpose is not **the name of a microservice**. The same reporting service may execute payroll calculation, operational stats, and product analytics under different requirements.

## 3. Components of a verifiable processing purpose

An organization should maintain a **purpose catalog/register** with stable identifiers. Example:

| Field | What to record | Hypothetical example |
|---|---|---|
| `purpose_id` | Unique, versioned identifier. | `PUR-HR-PAYROLL-01`. |
| `purpose_name` | Clear, non-overbroad description. | Calculate payroll and generate payouts for Tenant A. |
| `purpose_owner` | Person accountable for need and processing limits. | HR service owner. |
| `data_subject_groups` | Relevant groups of individuals. | Employees managed by the tenant. |
| `data_categories` | Necessary data types/fields. | Employee ID, pay period, payout amount, payout account. |
| `operations` | In-scope processing actions. | Lookup, compute, transmit payout details, reconcile. |
| `systems_and_flows` | Applications, source/target data, and where copies are made. | HR DB, payroll job, bank integration, audit logs. |
| `recipients` | Substantiated recipients or recipient categories. | Disbursement unit, approved processing partner. |
| `legal_policy_basis_ref` | Determination of applicable basis/conditions by authorized role. | `LEGAL-HR-01`, `POL-PRIVACY-02`. |
| `notice_consent_refs` | Related notices and choices where required. | Notice version, choice, and effective date. |
| `retention_rule_ref` | Storage/retention/deletion criteria for the purpose. | `RET-PAYROLL-01`. |
| `allowed_roles_and_clients` | Subjects/services allowed to process, by duty. | Payroll operator and approved job. |
| `restrictions` | Other purposes disallowed by default from using the data. | No automatic use of payroll data for ads. |
| `evidence_and_review` | Tests, audits, owner, expiry, and triggers. | `EV-PUR-01`; when data flows or recipients change. |

**Do not let `purpose_id` become an arbitrary client-supplied string trusted by default.** A catalog provides structure for control and accountability; proper purpose use also depends on **requesters, processing flows, data, and effective policies**.

### 3.1. One dataset can serve multiple purposes

Employee birth dates can serve benefits calculation, eligibility checks, and HR statistics. Yet each case has different **objectives, accessor sets, needed data granularity, retention, and permission conditions**. Do not label "dataset HR approved" and grant free access to all teams.

### 3.2. One purpose can span multiple components

Payroll calculation may traverse API → database → queue → job → storage → bank connection → audit. Protecting only the ingress API without inspecting CSV copies, service accounts, or third-party export flows leaves evidence lacking **coverage**. Whenever a system adds integrations, update the purpose register and data lineage.

## 4. Starting from data inventory and actual usage flows

**Purposes written in policies** do not guarantee every data store complies. To produce evidence, identify **sources, copies, transformations, recipients, and currently attached purposes for each flow**.

### 4.1. Data scope to inspect

- Forms, browser/mobile apps, API requests/responses, and webhook paths.
- Primary databases, replicas, caches, search indices, data warehouses, and BI.
- Queues, event streams, dead-letter queues, ETL/ELT pipelines, batch jobs.
- CSV/PDF exports, file downloads, object storage, CDNs, and sharing paths.
- Logs, traces, metrics, crash reports, support tickets, and screenshots.
- Backups/snapshots, test environments, and data fixtures.
- SaaS analytics, email/notification systems, payment partners, external providers.
- Datasets used for model training/evaluation, feature stores, embeddings, or outputs that may contain personal data.

### 4.2. Data–purpose lineage diagram

```mermaid
flowchart LR
    E["Employee provides info"] -->|"PUR-HR-PAYROLL"| API["HR API"]
    API --> DB[("HR DB: profiles and payroll")]
    DB -->|"PUR-HR-PAYROLL"| JOB["Payroll job"]
    JOB --> BANK["Approved payout partner"]
    JOB --> EXPORT[("Short-lived CSV export")]
    API -->|"PUR-HR-SUPPORT with ticket"| SUPPORT["Support workflow"]
    DB -->|"Proposed new purpose"| REVIEW{"Privacy review / approval"}
    REVIEW -->|"Unapproved"| DENY["Deny flow"]
    REVIEW -->|"With proper conditions"| AGG["Data-restricted analytics"]
    API --> AUDIT["Data-minimized security audit"]
    DB --> BACKUP[("Lifecycle-managed backup")]
```

The diagram illustrates two business processing purposes, one security audit flow, and an **unapproved further-use path not permitted by default**. In practice, each edge must record source/data, purpose, recipient, duration, conditions, permissions, and evidence. An "approved" arrow on a diagram is a **design decision**, not proof the pipeline runs properly.

### 4.3. Distinguishing data lineage and purpose lineage

**Data lineage** describes where data originates, what transformations it undergoes, and where it goes. **Purpose lineage** connects **each processing step** to a confirmed purpose, applicable notice/basis, and usage conditions. A record can have clean source lineage yet still be used for an unapproved purpose.

Example: a pipeline reads the payroll table, strips names, and computes sums. Data lineage may be complete; however, you must still assess whether the **new analytics purpose**, re-identifiability in small cohorts, timeframe, recipients, and policies are appropriate.

### 4.4. Inventory requires reconciliation

Combine app architecture, schemas, API catalogs, cloud storage inventories, job schedules, BI catalogs, integration registers, tool-discovered data, and owner confirmations. Never take a single team's self-reported list and conclude 100% completeness.

Inaccessible sources must be marked **Unknown/Unverified**, never silently dropped from the denominator. When inventorying uncovers an ownerless legacy pipeline or an out-of-purpose data copy, open a finding to verify and remediate.

## 5. Distinguishing purpose, lawful basis, and data subject choice

### 5.1. Purpose does not create processing basis

A specifically described purpose like "train attrition prediction model" **does not automatically make the activity permitted**. Conversely, holding a certain processing basis **should not mean describing an unbounded purpose** like "any activity beneficial to the company".

Documentation should separate:

1. **Purpose ID and specific objective:** what is performed.
2. **Applicable processing basis/conditions:** who evaluated, which regulation/contract, effectivity, and conditions.
3. **Notice/transparency:** how affected people are informed when required.
4. **Consent/preference:** only when consent/choice mechanisms apply; record scope, version, timestamp, evidence, and choice-change handling.
5. **Controls:** how flows and processing rights are restricted per confirmed conditions.

**Do not assume every personal data processing relies on consent.** Nor assume consent cures any deviation or statutory right; analyze under the applicable legal system and processing relationship. If processing relies on consent, scope, voluntariness, and other consent rules must be verified per relevant regulations.

### 5.2. Why a checkbox alone is insufficient

A UI checkbox can evidence **a user event**, yet assurance requires knowing:

- Who selected it, when, and under which notice/question version?
- Which purpose and data does that option bind to?
- What is the default; did the user genuinely have a choice in the applicable context?
- When choices change or are withdrawn under an effective mechanism, which pipelines must update and within what timeframe?
- Is there data from **other sources** not covered by this choice?

When law/contract requires another mechanism (e.g., notice or right to object), evidence must reflect **the exact identified obligation**, rather than forcing every process into a checkbox.

### 5.3. Multiple processing roles across organizations

In SaaS, enterprise customers, software vendors, and partners may hold different legal/contractual roles per activity. Do not assign one blanket role across all data or all tenants without assessment.

For example, a business may instruct the service to process payroll data, while the vendor wants to use telemetry for its own product development. The latter activity needs **separate purpose, authority, and evaluation conditions**, never assuming all data in the service is fair game.

## 6. Further processing and purpose change

### 6.1. When is it use for a different purpose?

A new processing flow may:

- Use the **same data** yet create a different business product/outcome.
- Add recipients, partners, or receiving teams.
- Create aggregated datasets, ML models, exports, or newly linked data.
- Change evaluated subjects or tenant scope.
- Use data longer, more granularly, or in ways users did not anticipate.

Purely infrastructural changes **do not always create a new purpose** (e.g., switching database providers while performing the exact approved processing); however, recipients, regions, retention, controls, and related obligations still need assessment.

### 6.2. Compatibility thinking, not one-size-fits-all answers

Some legal frameworks examine whether further processing **is compatible with the original purpose** based on factors like links between purposes, collection context, reasonable expectations, data nature, impacts, and safeguards. Application, exceptions, and the role of legal bases **vary by jurisdiction**.

Practical questions for privacy review:

| Factor | Question | Signals to inspect |
|---|---|---|
| **Link between purposes** | Does the new activity connect naturally to the initial purpose or represent a different business outcome? | Purpose catalog, feature description, and output data. |
| **Context/expectations** | In what relationship was data provided; could parties anticipate this usage? | Notices, contracts, choices, collection interactions. |
| **Nature of data** | Is there sensitive data or info on vulnerable individuals? | Classification, data fields, subject groups. |
| **Consequences** | Does new use create profiles, significant decisions, broad sharing, or discrimination risk? | Privacy risk assessment, threat model, impact scenarios. |
| **Safeguards** | Can data be minimized, grouped, genuinely anonymized, and permissions/recipients/duration restricted? | Control design and corresponding tests/evidence. |
| **Permitting conditions** | Is a new basis, updated notice/choice, approval, or processing halt needed? | Authorized privacy/legal conclusion and refs. |

Never conclude "compatible" simply because **data is already available**, new processing benefits the business, or encryption is enabled. Conversely, do not assume every different operation is unlawful; determine context, applicable legal mechanisms, conditions, and evidence.

### 6.3. Decision gate before opening a new flow

**Proposed → Assessed → Approved with conditions / Rejected / Needs more evidence → Implemented → Verified → Monitored.** Activities with distinct legal/contractual significance require conclusions from authorized roles. If basis sources are missing, the status must be **Unverified/hold**, never marked `approved` just because a ticket was created.

For high-risk requests, privacy review may require a **privacy impact assessment** under defined obligations and risk-reduction design prior to deployment. Do not use labels like DPIA/PIA as completion stamps without knowing which assessment form was executed and which actions remain open.

## 7. Designing security/privacy controls to enforce purpose boundaries

### 7.1. Complementary control layers

| Layer | Design condition | Verification check |
|---|---|---|
| **Purpose governance** | Purpose has ID, owner, basis, approval, and version. | Review purpose register, decisions, scope, and triggers. |
| **Data inventory/lineage** | Every source/target/transform binds purpose and recipients. | Reconcile data flows against runtime jobs, storage, and BI inventory. |
| **Access/ABAC** | Principal permitted to act per role, tenant, resource, **and purpose context**. | Negative test: valid role with inappropriate purpose is still blocked. |
| **Data minimization** | Each purpose has minimum data fields/scope. | Schema contract tests, field-level filters, export checks. |
| **Pipeline enforcement** | ETL/jobs read only approved sources and write approved targets under purpose-specific service identities. | Effective IAM/DB grants, pipeline run tests, config drift detection. |
| **Recipient/egress control** | Send only right data to right destinations/partners under conditions. | Destination validation, payload tests, partner inventory, and logs. |
| **Consent/preference enforcement** | Where relevant, choices take effect on the right flows/times. | End-to-end tests of choice changes/withdrawals and pipeline effects. |
| **Retention/deletion** | Data and copies have duration/disposal plans per purpose. | Lifecycle rules, job evidence, and copy inspections. |
| **Audit/detection** | Log sensitive access/use and detect purpose drift. | Event-to-alert tests, rule tuning, and response ownership. |
| **Change/release gate** | New flows, schemas, recipients, use cases pass privacy review per thresholds. | PR/change records, test reports, release decisions, and runtime diffs. |

**No single "purpose check" middleware guarantees everything.** Data usage also happens in database jobs, warehouses, export files, human teams, and third parties. Multiple layers with appropriate enforcement points are needed, while assessing common failure modes.

### 7.2. Purpose-based control model

Suppose a system has:

- `PUR-PAYROLL`: calculate payroll, using salary levels, payout accounts, and pay periods.
- `PUR-SUPPORT`: ticket-based technical support, prioritizing metadata and masked data.
- `PUR-ANALYTICS`: product usage stats using approved datasets, never pulling raw payroll tables by default.

A service holding `SELECT` on the HR table does not mean it may process for all three purposes. Controls must combine **entitlement, data category, tenant, source/destination, and decision records**; when trusted context cannot be established for sensitive operations, handle safely per policy rather than allowing by default.

### 7.3. Purpose is not a self-declared label

Setting header `X-Purpose: analytics` has no self-proving value. Applications can use **purpose IDs from registered workflows/jobs, bound client/service identities, tickets, or verified decisions** to evaluate policies. Client-supplied payloads are only **proposals** that must be reconciled.

For instance, engineers with log-viewing roles for incident investigation cannot automatically export payroll data to personal machines to build non-investigation dashboards. **Subject, scope, and behavior** all need proper conditions.

## 8. Embedding purpose limitation into data access policies

### 8.1. Distinguishing RBAC and purpose-aware enforcement

**Role-Based Access Control (RBAC)** checks roles. **Attribute-Based Access Control (ABAC)** can add tenant, resource type, action, ticket status, time, and **purpose context**. However, a purpose label only works if you verify:

1. Origin and validity of the purpose ID for the **actual use case**.
2. Permission of the user/service to execute that purpose.
3. Permitted data assets and fields for the purpose.
4. Output/recipient paths, retention, and accompanying conditions.
5. Approval/consent status when applicable, changed, or revoked.
6. Behavior when the policy service is unavailable or info is inconsistent.

### 8.2. Sample decision table

| Principal and scenario | Role | Purpose | Data asset | Expected decision |
|---|---|---|---|---|
| Registered payroll job, Tenant A, current pay period. | Payroll processor | `PUR-PAYROLL` | Tenant A payout fields. | Allow if all other conditions pass; log appropriate audit. |
| Same job sending full employee table to marketing store. | Payroll processor | `PUR-MARKETING` declared by request | Raw payroll data. | Deny unless approved basis/permissions/recipient exist. |
| Support staff handling Tenant A ticket. | Support | `PUR-SUPPORT` | Tenant A diagnostic metadata. | Allow per ticket/TTL and masked-data policy. |
| Support without ticket requesting Tenant B payroll table. | Support | `PUR-SUPPORT` | B's payroll. | Deny; support role alone insufficient. |
| Approved analytics job receiving aggregate metrics only. | Analytics service | `PUR-ANALYTICS` | Evaluated stats dataset. | Allow per approved policy, schema, and recipient. |
| Analytics job directly accessing payroll DB bypassing gate. | Analytics service | `PUR-ANALYTICS` | Raw payroll table. | Deny per IAM/DB policy, emit signal as needed. |

**A decision table is design evidence**, not proof runtime enforces properly. Also check service identities, DB grants, caches, data warehouses, APIs, object storage, and paths bypassing application services.

## 9. Reviewing and verifying a purpose change

```mermaid
flowchart TD
    A["Propose new use case or data flow"] --> B["Map data asset, current purpose, subjects, and recipients"]
    B --> C["Compare against purpose register / policy / notices"]
    C --> D{"Within approved scope?"}
    D -->|"Yes"| E["Check permissions, minimal fields, and conditions"]
    D -->|"No / unclear"| F["Privacy/legal/risk assessment of further processing"]
    F --> G{"Permitting mechanism and conditions clear?"}
    G -->|"No"| H["Hold / reject / request more evidence"]
    G -->|"Yes"| I["Approve purpose/version and conditions, update records"]
    I --> E
    E --> J["Design enforcement, test, and evidence plan"]
    J --> K["Deploy via change control"]
    K --> L["Negative/positive tests, runtime verification, and audit"]
    L --> M{"Meets criteria?"}
    M -->|"No"| N["Finding, reduce exposure, fix, and retest"]
    N --> J
    M -->|"Yes"| O["Assess residual risk and authorized decision"]
    O --> P["Monitor drift, consent/preference, recipients, and retention"]
```

### 9.1. Role split in approvals

- **Business/data owner** states needs, outcomes, and limits.
- **Privacy/legal** determines applicable conditions and obligations, compatibility/consent/notice where relevant.
- **Security architecture/engineering** traces data flows and designs controls.
- **QA/assessor** verifies policy enforcement, completeness, and evidence.
- **Risk owner / delegated authority** decides residual risk within authority bounds; cannot waive mandatory requirements via internal signature.

### 9.2. What must a change record include?

Old/new purpose descriptions, data categories, subject groups, recipients, retention periods, legal/privacy review results, notice/consent plans if needed, control changes, test cases, evidence refs, decisions, and monitoring schedules. Never deem a change eligible just because the requester is the "project owner".

## 10. End-to-end scenario: HR SaaS and six processing purposes

Suppose a multi-tenant HR platform manages profiles, work schedules, and payroll disbursements. Tenant A and Tenant B are independent businesses, each with its own employees, HR operators, and payroll operators. The product includes a database, ETL, warehouse, export API, support system, email provider, and audit store.

### 10.1. Sample purpose register

| ID | Purpose description | Data/recipients | Boundaries and verification |
|---|---|---|---|
| **PUR-01 Payroll** | Calculate and disburse tenant employee payroll. | Payout details, pay period, approved partners. | Scoped to exact period/tenant; job permissions, encryption, export audit, retention. |
| **PUR-02 HR operations** | Manage profiles, contracts, and schedules. | Relevant records and HR roles. | Duty, field, and tenant permissions; access reviews. |
| **PUR-03 Customer support** | Resolve open customer support tickets. | Minimal metadata and masked data, time-bounded support. | Valid ticket, access logs, no raw payroll read by default. |
| **PUR-04 Security monitoring** | Detect unauthorized access, investigate incidents. | Minimized audit events; authorized responders. | Investigation-needed fields only, retention and log permissions per policy. |
| **PUR-05 Product analytics** | Analyze feature usage to improve experience. | Selected usage events, never auto-pulling raw payroll. | Privacy review and applicable transparency/conditions, schema tests, no scope creep. |
| **PUR-06 Employee attrition AI (proposed)** | Predict attrition risk using HR data. | May need profiles, salaries, and sensitive info. | **Not permitted by default**; separate evaluation of purpose, consequences, compatibility, basis, and safeguards. |

**Do not infer PUR-04 or PUR-05 are automatically lawful in every legal system.** The table illustrates categories of purposes needing registration, assessment, and verification under applicable obligations. The "proposed" mark on AI reminds us **technical feasibility does not equal authority to execute**.

### 10.2. Purpose conflict flow

Engineering created job `daily-hr-export` for payroll disbursement. An analyst holding `read_dataset` proposes adding a consumer to load CSVs into the warehouse and build an employee classification model. Without a review gate, the new path would inherit the permissions and data of the payroll purpose.

**Hypothetical finding:** `FIND-PUR-04` — analytics can read raw payroll data via a shared service role, whereas process only approves disbursement reporting. Warehouse encryption does not remediate the risk of **out-of-purpose use**.

**Treatment plan:** restrict/isolate analytics permissions per policy; assess the new purpose with data owner/privacy; determine permitting conditions, scope, and data needs; open the flow only after design/approval/tests. If out-of-scope access already occurred, evaluate triggering incident response and contextual obligations.

### 10.3. Hypothetical inspection outcomes

| Control/test | Observation | Appropriate conclusion |
|---|---|---|
| Payroll API enforces tenant and role. | Positive/negative tests pass on staging build X. | **Pass within test scope**, not concluding all production data flows. |
| Analytics job lacks raw payroll read permission. | Staging IAM blocks; production effective grants not yet reconciled. | **Pass staging / production unverified**. |
| Support views only ticket-scoped metadata. | UI blocks yet direct API returns extra salary fields. | **Failed** for field minimization and purpose scope. |
| Security logs contain no tokens. | Login path test passes; retry error path untested. | **Partial/unverified** for retry path. |
| New AI purpose lacks privacy review. | Planned backlog item, pipeline not running. | **Pending review**, never called approved. |
| Export data processing expiry. | Lifecycle rule declared; old files in secondary region unchecked. | **Implemented, unverified** for full-scope retention. |

Accurate reporting is not "4 of 6 features pass", but **which controls are failing, what consequences exist, which data/tenants/recipients are affected, what evidence is missing, and which owners handle them**.

## 11. Purpose catalog template in YAML

This is a **learning schema**, not runnable config for a specific framework or legal regime. Illustrative IDs, organizations, periods, and content exist solely to learn evidence management.

```yaml
purpose_id: "PUR-HR-PAYROLL-01"
purpose_version: "1.2"
name: "Calculate and disburse payroll"
service: "HR SaaS"
status: "approved_for_defined_scope"
owner:
  business_role: "Payroll product owner"
  privacy_review_role: "Privacy/legal lead"
  implementation_role: "Payroll engineering lead"
scope:
  tenants: ["tenant-A", "tenant-B"]
  data_subjects: ["employee"]
  data_categories:
    - "employee_id"
    - "pay_period"
    - "pay_amount"
    - "approved_payment_destination"
  operations: ["read", "calculate", "generate_payment", "approved_export"]
  systems: ["hr-api", "payroll-db", "payroll-job", "private-export-store"]
  recipients: ["approved-payments-provider"]
  exclusions: ["marketing-model-training", "unapproved-analytics-export"]
governance:
  policy_refs: ["POL-PRIVACY-01", "POL-DATA-PROTECTION-02"]
  legal_basis_assessment_ref: "PRIVACY-ASSESSMENT-PAYROLL-01"
  notice_ref: "NOTICE-HR-01"
  consent_ref: null  # Do not assume this purpose relies on consent
  retention_rule_ref: "RET-PAYROLL-01"
  approval_ref: "DEC-PUR-001"
  effective_from: "2026-11-28"
controls:
  requirement_refs: ["REQ-PUR-01", "REQ-DATA-MIN-01"]
  consumer_identities: ["svc-payroll-prod"]
  tenant_and_resource_authorization: true
  allowed_destination_refs: ["DST-PAYMENT-01"]
  schema_contract_ref: "SCHEMA-PAYROLL-01"
  evidence_refs: ["EV-PUR-01", "EV-AUTH-03"]
review:
  triggers:
    - "New data category/recipient"
    - "Further processing purpose"
    - "Change in tenant model or provider"
    - "Finding or incident"
  next_due: "Per approved cycle and obligations"
```

The template only proves **a descriptive structure and planned decisions**, not that data actually follows the path. For instance, `tenant_and_resource_authorization: true` is a claim; effective permissions and API/job behaviors must be verified. References like `NOTICE-*` or `LEGAL-*` must point to real records in operations, not self-invented ID strings.

### 11.1. Never silently mutate old purposes

When changing a purpose, preserve **versions, decisions, effective ranges, and which data was processed under which version**. Never edit "Payroll" to "Payroll & marketing" and treat previously collected data as automatically permitted for marketing. Transitions must go through further-processing assessment and applicable conditions.

## 12. Java example: checking role, tenant, asset, and purpose context

The example below uses **illustrative Java**, not a verbatim compilable Spring project. `VerifiedPrincipal` is authenticated by the framework; `ApprovedWorkContext` is produced by an approved workflow, not a client-sent `X-Purpose` header; `PurposePolicy` must be implemented and tested against real data/policies.

```java
public EmployeePayrollView getPayroll(
        VerifiedPrincipal actor,
        ApprovedWorkContext work,
        UUID employeeId) {

    EmployeeRecord employee = employeeRepository.findById(employeeId)
        .orElseThrow(() -> new NotFoundException("Not found"));

    // Tenant context from authenticated source and DB resource.
    if (!membership.canRead(actor, employee.tenantId())) {
        throw new AccessDeniedException("Access denied");
    }

    // Purpose must be bound by a verified workflow:
    // never trust an arbitrary purpose string from the request.
    boolean allowed = purposePolicy.permits(
        actor.localPrincipalId(),
        work.verifiedPurposeId(),
        "payroll.read",
        employee.dataCategory(),
        employee.tenantId(),
        work.approvedDestination());

    if (!allowed || !work.isValidNow()) {
        audit.recordPurposeDenied(actor.subjectRef(), employeeId);
        throw new AccessDeniedException("Access denied");
    }

    audit.recordPurposeAllowed(actor.subjectRef(), employeeId);
    return mapper.toMinimalPayrollView(employee);
}
```

**Important boundaries:** checking in this service only protects paths passing through it. DB grants, queues, jobs, export links, data warehouses, and backups require corresponding controls. Also verify **stale policies, approval TTLs, role changes mid-job, caching, minimal returned data, error/log redaction, and no fail-open failures**.

### 12.1. Do not turn purpose ID into a magic password

If users can invoke `work.verifiedPurposeId()` by altering a parameter themselves, the policy check is purely cosmetic. To be meaningful, purpose context must be **bound to approved workflows, service identities, request/job IDs, and validity conditions**; the system may need verification at multiple points such as APIs, job runners, and data export points.

## 13. Testing purpose with positive, negative, and change tests

Every purpose-aware control must have **pass/fail criteria and test cases** from design time. Simply testing "pipeline ran successfully" does not prove the pipeline used only permitted data, right recipients, duration, and purpose.

### 13.1. Risk-scenario test matrix

| Test ID | Scenario | Expected outcome | Mandatory evidence |
|---|---|---|---|
| **PUR-T01** | Approved payroll job reads Tenant A pay-period data. | Only in-scope data/fields; no Tenant B data added. | Test principal, policy version, job/build, expected/actual. |
| **PUR-T02** | Payroll operator tries using same data for marketing dashboard. | Cannot access/push data to marketing sink without proper decision. | Runtime IAM/DB grants, negative pipeline test. |
| **PUR-T03** | Support with Tenant A ticket fetches incident metadata. | Allows minimal fields within ticket duration. | Ticket context, data minimization result, audit event. |
| **PUR-T04** | Support without ticket or requesting Tenant B raw payroll. | Denied, leaking neither payloads nor unneeded metadata. | Negative API test and effective permissions. |
| **PUR-T05** | Analyst sets `purposeId=payroll` in request. | Ineligible; system verifies approved workflow/identity. | Forged purpose context test and decision trace. |
| **PUR-T06** | Analytics job shares service account with payroll. | Cannot read raw payroll via inherited grants. | Effective cloud/DB policy, unauthorized query test. |
| **PUR-T07** | Changing recipient or data sink to external store. | Change gate detects/classifies and blocks without proper approval. | PR/config diff, egress policy, change decision. |
| **PUR-T08** | Adding sensitive field to API/CSV unneeded by contract. | Schema/field test fails; out-of-scope data not released. | Schema diff, output test, and request ID. |
| **PUR-T09** | User changes choice for an optional purpose (if applicable). | Related processing reflects change per obligations and effective-time rules. | Preference event, propagation trace, targeted test. |
| **PUR-T10** | Privacy policy/metadata service unavailable to pipeline. | Sensitive processing does not auto-grant; errors signaled with recovery plan. | Authorized fault-injection, response, and alert. |
| **PUR-T11** | CSV generated and sharing purpose/period ends. | Links and access rights handled per approved retention and policy. | Runtime lifecycle check, negative download test. |
| **PUR-T12** | HR dataset fed into new training pipeline. | Does not run before passing review gate and permitting conditions; proper minimization when approved. | Data lineage, approval, and pipeline gate results. |
| **PUR-T13** | Copies exist in caches, logs, or DLQs from old use case. | Data handled per purpose, retention, and limits for each copy. | Asset-specific checks, deletion/retention evidence. |
| **PUR-T14** | Updating purpose rule version or onboarding new tenant. | Does not auto-grant permissions to other tenant; regression tests run in scope. | Policy/build IDs, tenant tests, reviewer. |
| **PUR-T15** | Aggregated data sample has too few people and is re-identifiable. | Protection/anonymization claim rejected until verified. | Privacy risk review, controlled re-identification assessment. |
| **PUR-T16** | Job found sending wrong data to partner even though main API passes. | Trace finding, halt/restrict flow under authority, fix, and retest. | Partner/destination evidence, job logs, incident decision if applicable. |

**Note:** tests in the table must use **synthetic/controlled** accounts and data; never create unauthorized access to out-of-scope assets just to gather evidence. Fault injection or policy swaps must run in authorized environments with rollback plans and monitoring.

### 13.2. Checking all entry points thoroughly

API testing must cover **list, detail, search, export, download, batch, webhook, cache, and direct access paths when in scope**. Testing application logic alone does not prove IAM/warehouse or third-party pipelines enforce purpose limits.

A test passing on **build X, staging** holds value for that tested scope; if production uses different roles, configs, policy versions, or datasets, additional reconciliation and verification are required before concluding.

### 13.3. Checking explainable decisions

When policy returns `deny`, assessors must know **which rule, which purpose, which actor/resource, and which condition failed** without leaking secrets. When returning `allow`, there must be evidence that critical conditions were genuinely checked; a log entry `PURPOSE_CHECK=SUCCESS` without scope has limited value.

## 14. Evidence specification: beyond ticking "purpose approved"

### 14.1. Four pillars to prove

A credible claim of purpose limitation requires at minimum:

1. **Governed purpose:** clear, authorized source, version, scope, and properly empowered approver.
2. **Traceable data:** known types, sources, transformations, storage locations, copies, and recipients.
3. **Controlled processing behavior:** effective permissions, pipelines, schemas, sharing, retention, and user choices where applicable.
4. **Operational and deviation-handling evidence:** tests, audits, findings, remediation/retests, residual risk, and monitoring schedule.

Missing one corner does not prove a violation in every circumstance, yet can render the conclusion **Unverified/Partial** rather than Pass. In particular, **missing evidence** must be distinguished from **evidence of failure**.

### 14.2. Evidence by category

| Evidence ID/group | Required content | Used to verify | Common limitations |
|---|---|---|---|
| **EV-PUR-REG** | Purpose catalog, versions, owner, scope, legal/privacy review refs. | Purpose is defined and governed. | Does not prove runtime. |
| **EV-PUR-NOTICE** | Notices, versions, effective times, and delivery mechanisms where applicable. | Transparency per defined obligations. | Does not prove users received/understood in all conditions. |
| **EV-PUR-CHOICE** | Scoped consent/preference events if applicable. | Choices and per-purpose states exist. | Checkbox does not prove real flows respect choice. |
| **EV-PUR-INV** | Data inventory, sources/targets, tenants, and reconciliation. | Assets and flows in scope. | Missing legacy sources weakens coverage. |
| **EV-PUR-LINEAGE** | DFD/pipeline lineage, data categories, transforms, recipients. | Processing paths bound to purpose. | Planned diagrams may differ from runtime. |
| **EV-PUR-ACCESS** | Effective IAM/DB/group/service account policies. | Permissions granted per flow and role. | Grants may be broader than single-test behavior. |
| **EV-PUR-TEST** | Positive/negative tests and expected/actual per build/environment. | Controls block wrong purpose in tested scope. | Does not prove all of production. |
| **EV-PUR-SCHEMA** | API/ETL field mappings, minimization contracts, and tests. | Do data fields fit processing need? | Misses exports from untested paths. |
| **EV-PUR-SHARE** | Integration catalog, data-sharing approvals, destination checks. | Recipients/paths governed. | Partners may keep separate copies needing own evidence. |
| **EV-PUR-RET** | Retention rules, lifecycle configs, deletion tests. | Copies handled per approved lifecycle. | Job "success" does not prove all sources deleted. |
| **EV-PUR-AUDIT** | Audit events, alert rules, and response traces. | Detecting/responding to purpose drift. | Logs enabled without triage are insufficient. |
| **EV-PUR-ACTION** | Findings, owners, due dates, remediation, retests, and decisions. | Closing assurance loop, residual risk reviewed. | Ticket Done does not mean control passes. |

### 14.3. Minimum metadata of an evidence item

Each artifact should state **evidence ID, purpose/control/requirement/risk refs, asset and data classification, tenant/recipient, timestamp, environment, build/config version, collection method and source, executor, expected/actual, limitations, and finding references**. When storing sensitive evidence, use permissioned repositories and reference IDs rather than putting raw records/tokens into reports.

**Provenance and integrity differ.** A hash proves an artifact did not change since a trusted hash was computed, yet does not prove the tool exported all data assets or that the reviewer had authority. Inspect source scope, query filters, timestamps, and edit history too.

## 15. Sample evidence manifest for Privacy Assurance

The YAML sample below illustrates **how to manage evidence by use case/purpose**. It is not a schema mandated by law or any vendor. IDs, dates, and statuses are hypothetical:

```yaml
manifest_id: "EVM-PUR-HR-2026-Q4"
assessment_id: "ASSURE-PRIVACY-006"
service: "HR SaaS multi-tenant"
assessment_scope:
  environments: ["production-config-review", "staging-test"]
  tenants: ["tenant-A", "tenant-B"]
  purpose_ids: ["PUR-01", "PUR-03", "PUR-05"]
  data_assets: ["HR-DB", "EXPORT-CSV", "ANALYTICS-WAREHOUSE"]
  period: "2026-Q4"
  exclusions:
    - "A legacy partner pipeline currently lacking runtime access"
data_inventory:
  inventory_ref: "INV-HR-DATA-07"
  lineage_ref: "LINEAGE-HR-03"
  reconciled_at: "2026-11-28T09:00:00+07:00"
  unresolved_assets: ["LEGACY-PARTNER-01"]
artifacts:
  - evidence_id: "EV-PUR-REG-01"
    control_ref: "CTRL-PUR-GOV-01"
    source: "Purpose register and approval record"
    collected_at: "2026-11-28T09:10:00+07:00"
    type: "design_governance"
    result: "pass_for_reviewed_scope"
    storage_ref: "protected-evidence-store:EV-PUR-REG-01"
  - evidence_id: "EV-PUR-TEST-02"
    control_ref: "CTRL-PUR-API-01"
    source: "Negative API test runner"
    environment: "staging"
    build_ref: "HR-BUILD-124"
    executed_at: "2026-11-28T10:00:00+07:00"
    type: "operating_effectiveness"
    result: "fail"
    finding_ref: "FIND-PUR-02"
    storage_ref: "protected-evidence-store:EV-PUR-TEST-02"
  - evidence_id: "EV-PUR-IAM-03"
    control_ref: "CTRL-PUR-PIPELINE-01"
    source: "Production effective IAM and warehouse grants"
    collected_at: "2026-11-28T11:00:00+07:00"
    type: "runtime_configuration"
    result: "unverified"
    limitation: "Lacking read access to policy of a legacy job"
    action_ref: "ACT-PUR-03"
review:
  assessor_role: "Privacy assurance reviewer"
  legal_privacy_role: "Privacy/legal lead"
  risk_owner_role: "HR product risk owner"
  finding_refs: ["FIND-PUR-02"]
  open_actions: ["ACT-PUR-03"]
  decision_ref: "DEC-PUR-006"
  next_review: "Per change triggers or approved cycle"
protection:
  evidence_classification: "restricted"
  access: "Need-to-know review/audit only"
  retention: "Per applicable obligations and policies"
```

**Important:** `result: pass_for_reviewed_scope` on one artifact and `result: fail` on another **do not contradict** if they verify different claims. Final conclusions must follow **risk/data paths**, never subtracting Fail counts from Pass counts to form an overall safety score. A manifest holds only references: you must be able to read original artifacts within authorized scope to verify contents.

## 16. Secondary use: analytics, AI models, and statistics

### 16.1. Why transforming data does not validate a new purpose

Many projects reuse raw data as "anonymized", "embeddings", "features", "statistics", or "models". Changing output format **does not decide** whether the activity still involves personal data or aligns with permitted purposes:

- A pseudonymous ID string can still re-link to an individual via a mapping table.
- Statistical cohorts with too few people can reveal member information.
- A model can leak data via outputs, memorization, or attribute inference under certain conditions.
- Training pipeline logs, notebooks, feature stores, and backups may retain raw data even after the primary table deletes it.
- Tenant A's customer data does not automatically become a shared asset for all tenants.

### 16.2. Privacy review questions for AI use cases

| Issue | Mandatory question | Appropriate evidence |
|---|---|---|
| **Purpose** | What outcome do model outputs serve? Is it the initial collection purpose? | Purpose specification and use-case review. |
| **Permissions/conditions** | Does the organization have authority to use that dataset for training/evaluation? | Legal/privacy determination, data source provenance. |
| **Necessity** | Is individual-level data required or can aggregated/synthetic data work? | Data minimization analysis, schema tests. |
| **Tenant/recipient** | Is one tenant's data used to generate outputs for another tenant? | Contract/scope review, controls in training and inference. |
| **Risk/impact** | Do outputs/profiles create consequences for individuals, especially sensitive decisions? | Privacy impact/risk analysis with owner. |
| **Retention/deletion** | When are training data, checkpoints, dataset copies, and logs retained/handled? | Data lineage and lifecycle/deletion evidence. |
| **Security** | Who has access to training data, artifacts, and model endpoints? | IAM, access reviews, negative tests, and output tests. |
| **Transparency** | Which notices and choices must be updated where applicable? | Versioned notices/choices and verified implementation. |

### 16.3. Example of a conditional decision

A team wants statistics on how often users open the work schedule feature. They propose keeping only **feature-open counts across sufficiently large groups**, stripping account info, and never linking outputs back to individuals. This may use less data than pulling **raw payroll tables** for analytics. However, whether processing **is permitted** still depends on purpose, data source, law/contract, and specific design. Assessors must inspect actual datasets, group sizes, recipients, and re-identification risk; never assume "aggregation" guarantees anonymity.

## 17. Retention lifecycle, end of purpose, and data deletion

### 17.1. What happens when a purpose ends?

Completing an activity does not necessarily mean all data must be deleted immediately. There may be **retention obligations, recovery needs, dispute resolution, or another permitted purpose**. Yet avoid reasoning that "because one retention reason exists, every team can keep using the data".

Each purpose needs:

- **Retention rule/trigger:** start/end time or condition under approved basis.
- **State transition:** is data actively used, restricted storage, kept for another obligation, or requiring deletion/anonymization per criteria?
- **Access restriction:** when Purpose A ends yet data is kept for Purpose B, who retains access and for which operations?
- **Backup/replica handling:** lifecycle schedules, permission limits, and how data is handled upon restore.
- **Downstream notification:** how receiving systems, partners, warehouses, exports, and search indices are handled.
- **Evidence:** jobs, asset coverage, reconciliation, results, exceptions, verification, and decisions.

### 17.2. Do not confuse DB deletion with end-to-end flow deletion

```mermaid
flowchart TD
    A["Purpose ends / data handling request"] --> B["Check basis source, scope, and ongoing retention duties"]
    B --> C["Trace data lineage: DB, exports, cache, search, DLQ, partners, backups"]
    C --> D["Execute deletion / restriction / valid retention per location"]
    D --> E["Verify actual state and access permissions"]
    E --> F{"Coverage and criteria met?"}
    F -->|"Met in scope"| G["Save evidence, limits, and decision"]
    F -->|"Not yet / failed"| H["Finding, owner, plan, risk level, and retest"]
    H --> D
```

**Warning:** immutable backups or data retained under obligations may need mechanisms other than direct deletion. Never claim "all copies physically deleted" when copies actually persist; instead report honestly **what was deleted, what is validly retained, how it is restricted, until when, and with what evidence**.

### 17.3. Example: payroll data retained for obligations but barred from marketing

When a customer closes a tenant, certain payroll records may need retention for a confirmed period. **Purpose limitation** requires preventing reuse of those records for new marketing campaigns simply because they are not yet deleted. ACLs and service identities must separate purposes; audits can log remaining valid accesses, and retention/deletion are evaluated per copy type.

## 18. Vendors, cross-tenant data use, and downstream recipients

### 18.1. Purpose does not stop at application boundaries

If an app sends data to email providers, analytics tools, payment systems, or analytics recipients, prove:

1. **Which recipients** are permitted to receive, for what purpose.
2. **Which fields** are actually sent; is there unnecessary data?
3. **Contracts/instructions/responsibilities** defined per relationship and applicable obligations.
4. Whether **data can be onward transferred** to others, under what conditions.
5. How far **transport, API permissions, storage locations, and retention** were assessed and verified.
6. **When changing vendors, stopping integrations, changing purposes, or handling deletion requests**, whether copy and credential governance exists.
7. Whether **vendor evidence** fits scope, timeframe, and organizational audit rights.

A vendor audit report can support conclusions within the **audited service scope**, yet does not prove the organization's integration sent only the right fields, tenant, or purpose.

### 18.2. "Using Tenant A data to improve products for Tenant B" must be evaluated separately

A multi-tenant SaaS may have valid or invalid analytics purposes depending on context, yet **by default** one tenant's data cannot be used for all tenants merely because they share infrastructure. Inspect processing rights/conditions, notices, purposes, data categories, re-identification risk, scope, and recipients. Aggregation/anonymization mechanisms must **be verified**, not merely named "anonymous data".

### 18.3. Evidence to retain

A **data sharing record** contains purpose ID, tenant/source, recipient, fields/schema version, transfer authorization, transport security, retention, test/delivery records, contacts, and approver. If applicable rules include cross-region transfer restrictions, reconcile actual receiving locations against approved bases rather than inferring from vendor names.

## 19. Incidents, findings, remediation, and residual risk

### 19.1. Signs a purpose control failed

- Payroll export appears in an unregistered analytics store.
- Support views raw payroll without a ticket/approval even though API roles permit it.
- Consent/preference changed yet a marketing job keeps using stale state against permitting conditions.
- Data fields exceeding contract sent to a new recipient without privacy review.
- Training datasets persist beyond approved lifecycles.
- Privacy review says approved yet deployed pipeline differs from evaluated data schema or environment.

When discovering **out-of-scope data usage with signs of harm or unauthorized access**, teams must evaluate **triggering incident response**, preserving evidence, and contextual obligations. Do not wait until the review cycle ends to escalate.

### 19.2. What a complete finding should include

| Field | Content |
|---|---|
| `finding_id`, `risk_id`, `requirement_id` | Identifiers and violated clauses. |
| `purpose_id`, `purpose_version` | Intended purpose, new purpose, approval status. |
| Data asset/tenant/subject group | Which data and individuals may be affected. |
| Observed processing | Source, pipeline, recipient, timestamp, and actual behavior. |
| Expected state | What approved requirements and conditions mandate. |
| Evidence refs, confidence | Provenance-backed tests/logs/configs/decisions and limitations. |
| Exposure and consequence | Likelihood data was used/shared out of purpose, consequences, and unknowns. |
| Immediate containment | Restrict permissions, halt flows, revoke credentials, quarantine under authority. |
| Action owner, due date | Assigned fixer, deadline, and escalation path. |
| Verification criteria | Runtime, pipeline, transmitted data, and reprocessing checks required. |
| Risk decision | Approving level, valid exception if any, residual risk, and review triggers. |

### 19.3. Finding closure workflow

1. Confirm scenario and **actual data scope**; if evidence is missing, state clearly.
2. Limit exposure under authority and evaluate incident handling if needed.
3. Fix the **root cause** (e.g., overly broad service IAM, missing purpose gate, wrong tenant mapping), not just deleting one export file.
4. Search for flows/assets sharing the **same failure condition** and re-check.
5. Deploy to exact artifacts/environments; retest positive/negative, effective permissions, data schemas, and recipients.
6. Evaluate required actions under obligations for data already used/shared prior to fix.
7. Update evidence, finding status, and risk register; close only when verified by reviewer and conditions met.

**A merged pull request or "Done" ticket does not prove processing purpose is controlled at runtime.**

### 19.4. Current vs. target residual risk

| State | Current residual | Target residual |
|---|---|---|
| Analytics pipeline reads raw payroll outside approved access. | Reflects active exposed path. | Expected after blocking/fixing IAM, purpose review. |
| New purpose gate designed. | **Not yet reduced.** | Can describe expected level and conditions. |
| Merged/deployed yet production un-retested. | Cannot conclude pass without runtime evidence. | Maintains target after verification. |
| Effective IAM/negative tests and data flow review pass. | Basis to reassess **within tested scope**. | Update per next steps. |
| Uninventoried side job or recipient surfaces. | Reassess under new risk. | Update actions and checks. |

If controls share a single weak identity/policy, never **stack risk-reduction credits as if independent**. When deciding exceptions, never use an internal signature to bypass legal/contractual obligations or non-waivable requirements.

## 20. Decision package and RACI for Privacy Assurance

An illustrative RACI matrix below uses **R = Responsible**, **A = Accountable**, **C = Consulted**, **I = Informed**. Each activity has **one A**; `A/R` means one role both executes and holds final accountability. Organizations must adapt to actual responsibilities, processing relationships, and authorities:

| Activity | Leadership (LD) | Business/Data owner (DATA) | Privacy/Legal (PRIV) | Security/GRC (SEC) | Engineering (ENG) | QA/Assessor (QA) | Platform/Ops (OPS) |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Define business purpose, data, and recipients | I | **A/R** | C | C | R | C | C |
| Determine obligations/basis and conditions for purpose | I | C | **A/R** | C | C | C | I |
| Approve purpose changes within delegated authority | I | **A** | **R** | C | C | C | I |
| Manage purpose register and data lineage | I | **A** | R | C | R | C | R |
| Design controls and access/pipeline boundaries | I | C | C | **R** | **A/R** | C | R |
| Implement IAM, retention, data pipeline controls | I | C | C | C | R | C | **A/R** |
| Test rules, wrong purpose, tenant, schema, and egress | I | C | C | C | R | **A/R** | R |
| Verify completeness and assurance conclusion | I | C | R | **A** | R | **R** | C |
| Remediate application privacy/data pipeline defects | I | C | C | C | **A/R** | R | R |
| Decide residual risk within authority | I | **A** | **R** | R | C | C | C |
| Decisions exceeding authority or major resources | **A** | R | **R** | R | C | C | C |
| Periodic review of program, obligations, and effectiveness | **A** | R | **R** | R | C | C | C |

**Note:** Privacy/Legal confirms specialized legal conditions; risk owners hold risk decision authority within bounds yet **cannot waive mandatory obligations**. In customer–vendor relationships, clarify who holds authority to issue data processing instructions for each purpose. Engineering must not treat technical admin privileges as authority to invent new purposes.

### 20.1. Designing evidence for decisions

Approval records need an actually authorized approver, date, purpose description, applicable conditions, advisory sources, limitations, test/evidence plan, validity period, or reassessment triggers. If approvers do not understand data fields, downstream recipients, or impacts, **add information/reviewers** rather than signing pro forma.

## 21. Measuring Purpose Limitation effectiveness by scope and risk

| Metric | Denominator-based definition | Limitations |
|---|---|---|
| **Processing-to-purpose coverage** | In-scope processing activities bound to approved purpose / total discovered processing activities. | Incomplete inventory creates an artificially low denominator. |
| **Purpose specification completeness** | Active purposes with clear owner, scope, basis/conditions, recipients, and retention / total active purposes. | Having documents does not prove runtime. |
| **Secondary-use review coverage** | Further-use cases assessed/decided pre-deployment / total cases needing review. | Many undeclared new flows may be skipped. |
| **Purpose-enforcement test coverage** | Critical data paths with appropriate negative/positive tests / total in-scope paths. | Testing APIs only while missing ETL/BI. |
| **Runtime purpose access verification** | Critical data assets with verified effective roles/policies and purposes / total assets requiring verification. | IaC or staging alone is insufficient for production. |
| **Consent/preference propagation** | Relevant choice events applied on time per rules / total due events in scope. | Applies only where choices are relevant; not every case needs consent. |
| **Unauthorized use findings** | Open/verified wrong-purpose findings, by consequence and age. | Rising findings may reflect better detection. |
| **Recipient/data sharing coverage** | Integrations with approved purpose/recipient/field maps / total discovered integrations. | Vendor audits do not prove client-side configs. |
| **Purpose-based retention evidence** | Data assets verified expired/closed per purpose rules / total due assets in scope. | Delete job success does not prove all copies. |
| **Unverified or stale evidence** | Controls lacking representative evidence after change / total controls needing assessment. | Missing evidence must never turn into Pass. |
| **Review decision latency** | Time from proposed use case → substantiated decision, segmented by risk. | Fast decisions skipping legal/privacy review are no improvement. |
| **Recurrent wrong-purpose access** | Defects recurring from same root cause post-fix, by use case/team. | Requires root-cause review, not just counting tickets. |

### 21.1. Example of a misleading dashboard

Suppose **40 data flows** exist in inventory, **32 flows** have purpose IDs and approval records; the remaining eight include a legacy payroll export, two partner links, one training pipeline, and several ownerless jobs. You cannot claim "80% privacy compliance" from 32/40 because:

1. **Inventory completeness** is unknown.
2. Assigning an ID does not mean the purpose **is permitted and meets conditions**.
3. Unassessed flows may hold especially sensitive data with major consequences.
4. **Coverage**, runtime effectiveness, findings, and risk must stay separate.

An honest report says: "32/40 discovered flows have purpose mappings; eight lack confirmations with owners/actions prioritized by risk. Among the 32 flows, runtime checks cover only the verified scope. There is insufficient basis to conclude the system fully satisfies purpose limitation."

## 22. Common mistakes when implementing Purpose Limitation

| Mistake | Why is it insufficient for assurance? | Better practice |
|---|---|---|
| Stating purpose as "for all business operations." | Cannot bound scope or verify in tests. | Specify concrete outcomes, data, recipients, scope, and conditions. |
| Having data already means free to use for new purposes. | Ignores further-use limits and related obligations. | Assess purpose change before opening the flow. |
| Assuming consent is always mandatory, or always sufficient. | Confuses purpose, legal conditions, voluntariness, and other rights. | Privacy/legal determines authority source by context. |
| Letting callers self-set `purpose=approved`. | Label easily spoofed, unbound to workflow. | Verified purpose context and effective policies. |
| Relying solely on RBAC Admin/Analyst roles. | Data permissions unlinked to business outcomes/recipients. | Separate data/tenant/purpose/role/field and conditions. |
| Reviewing only the primary database. | Misses caches, logs, CSVs, backups, warehouses, and partners. | Lifecycle-wide inventory and lineage. |
| Using "encrypted" to justify reuse. | Encryption does not decide permitted purposes. | Purpose governance and actual usage verification. |
| Reviewing UI only, skipping ETL/BI and service accounts. | Background systems can bypass controls. | Effective IAM/DB grants, negative pipeline tests. |
| Treating analytics as anonymous just by dropping names. | Data may be re-linkable or in tiny cohorts. | Re-identification/provenance review and extra safeguards. |
| Not checking third-party sharing purposes. | Data sent to unapproved recipients. | Data sharing records, schema/egress tests, supplier reviews. |
| Keeping only email approvals without tests. | Proves intent, not control effectiveness. | Evidence from runtime, tests, and policy change logs. |
| Marking N/A when unable to inspect legacy datasets. | Hides risk sources from reports. | Unknown/unverified, owner, deadline, and containment. |
| Mutating purpose register without versioning. | Unclear under what conditions old data was collected. | Versioned decisions, effective dates, and migration plans. |
| Closing tickets upon code merge. | Runtime may still hold wrong permissions or pipelines. | Retest in exact environment, record expected/actual. |
| Not separating current and target residual risk. | Expectations counted as actual effectiveness. | Lower current only with appropriate evidence. |
| Storing raw payroll/tokens in test reports. | Evidence becomes a data leak point. | Synthetic data, redaction, and permissioned stores. |

## 23. Practical exercise: purpose mapping for a medical scheduling service

**Scenario:** a SaaS supports appointment booking, sending reminders, storing contact info, and certain health data under approved features. Data traverses APIs, databases, email/SMS queues, support tickets, analytics warehouses, crash logs, and backups. The system plans to send appointment data to an AI vendor to predict cancellation likelihood.

During review, the team observes:

- An API returns health details in reminder payloads even though templates only need time and booking ID.
- Support holds a role to read records, yet the ticket workflow fails to check whether a support request exists.
- Analytics warehouse holds data from two tenants and services share one broad read role.
- Email provider retains payload copies longer than the app expected; contract and retention terms were never reconciled.
- New AI model has not been assessed for purpose, inputs, impacts, and related obligations.
- Consent/preference for optional notifications changed yet a job still uses a stale snapshot.
- Error logs can contain health fields, while data inventory lists only databases.
- Profile deletion pipeline updates only the database, without reconciling caches/warehouses/backups.

### Learning tasks

1. **Define a purpose catalog:** at least five purpose IDs distinguishing booking, reminders, support, security monitoring, analytics, and proposed AI. Specify concrete outcomes, data fields, sources, recipients, owners, conditions, and retention.
2. **Draw data–purpose lineage:** list all copies and arrows; attach purpose/scope to API → DB → queue → provider → warehouse paths.
3. **Analyze the new purpose:** explain why AI prediction requires privacy review, factors for evaluating further use, permission limits, and evidence needed before deployment.
4. **Specify controls:** at least eight controls covering tenant isolation, purpose-aware access, minimization, recipients/egress, consent/preference where applicable, logs, retention, and backups.
5. **Build a test matrix:** at least ten positive/negative cases including wrong tenant, wrong role, forged purpose, no-ticket support, extra fields, partner payloads, stale preferences, deletion, and unapproved AI jobs.
6. **Create an evidence manifest:** state requirement/control/risk refs, assets, collector, source, timestamp, build, environment, result, limitations, and protected storage.
7. **Classify findings:** which are Failed, Partial, Implemented-unverified, and Unknown; avoid a single generic "Compliant" label.
8. **Propose treatments:** owner, containment, remediation, retest, risk owner/decision authority for at least three critical findings.
9. **Executive reporting:** disclose coverage, missing evidence, unverified recipients, and residual risk; explain why "encrypted pipeline enabled" does not conclude proper purpose.
10. **Change scenario:** a new release adds a doctor's notes field to SMS alerts; outline triggers and steps required before release.

**Passing criteria:** an independent reviewer can trace **data asset → purpose → authorization source/conditions → data flow/recipient → control → test/evidence → finding → remediation → residual risk → authorized decision**. No step relies on real tokens, real patient data, or guessing applicable law.

## 24. Self-check questions

**1. Is privacy purpose limitation synonymous with security via encryption?**  
No. Encryption reduces certain data leakage risks; purpose limitation controls **why and under what conditions** data is collected and further used. Both are needed where appropriate.

**2. Should "business development" be listed as the sole purpose for all data?**  
No. Vague purposes are hard to verify and easily mask reuse. Specific outcomes, data groups, recipients, accountable owners, and conditions are required.

**3. Does having a processing basis mean data can automatically be used for any purpose?**  
No. Basis, purpose specification, scope, transparency, and applicable conditions must be examined per activity.

**4. Must all personal data processing use a consent checkbox?**  
Not by default. Permitting mechanisms and obligations vary by legal/contractual scope; when consent is relevant, prove choices are managed and enforced properly.

**5. If an analyst has `SELECT` rights in the database, can they build any report?**  
No. Technical access does not create authority to **use data for any purpose**. Purpose, scope, recipients, and enforcement rules are needed.

**6. Why not trust a self-declared `X-Purpose` header?**  
Because it can be altered. Purpose context must bind to verified workflows/permissions/identities and decisions.

**7. Does changing a database vendor always constitute a new purpose?**  
Not necessarily; the business purpose may stay the same. However, recipients, storage regions, permissions, contractual terms, and changing controls still require review.

**8. Once names are removed from a dataset, is the data definitely anonymous?**  
No. Linkable IDs, tiny cohorts, and re-identification from other sources may persist; evaluate per data/context.

**9. Does a signed privacy approval prove the pipeline runs properly?**  
No. That is governance/design evidence; runtime IAM, schemas, data recipients, logs, and behaviors per build/environment must be checked.

**10. Why check backups when a purpose ends?**  
Because copies may persist and must be handled per applicable policies/obligations. Never claim all copies were deleted while backups remain under valid retention.

**11. If a negative test fails on cross-tenant export while the payroll purpose is approved, can Pass be concluded?**  
No. Approved purpose does not replace authorization. Security findings require fixing and retesting; privacy assurance must state limitations and risks.

**12. When can current residual risk be lowered?**  
When appropriate evidence shows existing controls genuinely operate effectively within required scope and an accountable role reassesses; not just when design is approved or code merged.

**13. When must defined purposes be reviewed?**  
When data, processing logic, use cases, tenants, recipients, vendors, retention, models/analytics, notices/choices, or applicable obligations change, or upon findings/incidents.

**14. Is an evidence package with hashes and nice screenshots sufficient?**  
Not yet. You must know source, covered datasets/flows, method, timestamp, build, effective state, verifier, outcomes, and limitations. Hashes do not prove accuracy or completeness.

## 25. Summary

**Purpose limitation restricts collection and processing purposes, especially when data is further used, shared, transformed, or retained after use cases evolve.** The challenge cannot be solved merely with encryption, role-based access, or a generic notice. You must know **why data is processed, which purposes are defined and permitted under applicable conditions, who decides, whether data goes only to authorized recipients, and whether it includes only necessary fields**.

In **SECURITY_SECURITY_ASSURANCE**, the systematic approach to building evidence is **purpose catalog/versions → data inventory & purpose lineage → privacy/legal review → control design → runtime authorization, minimization, sharing, and retention → positive/negative tests & audits → evidence/provenance → findings/remediation/retests → residual risk → decisions and continuous monitoring**. Only by clearly separating **"declared purpose", "approved", "implemented", and "proven operating properly"** can an organization honestly account for data protection in development and operations.
