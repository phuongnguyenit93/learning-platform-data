# Checking Whether a Data Map Is Outdated

A learning platform may have a very thorough data flow diagram at launch: signup form sends info to an API, API saves to a database, email service sends reminders, and analytics receives only learner IDs. Six months later, Product adds a phone number field; an SDK automatically captures IPs and device IDs; event data feeds a new analytics warehouse; a CRM partner starts receiving registration lists. If documentation still holds the old diagram, the organization **no longer knows accurately where personal data is processed, by whom, and for what purpose**.

This lesson belongs to the **Data Discovery and Mapping** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It guides how to verify **whether a data map still reflects reality**, detect and assess discrepancies (*data-map drift*), verify evidence, update in a controlled manner, and maintain the map as a privacy protection tool across the entire personal data lifecycle. These techniques connect directly to purpose specification, data minimization, transparent notice, data subject rights, *Privacy by Design*, third-party sharing, retention, deletion, and privacy impact assessments.

> **Core principle:** A data map is trustworthy when its declared content **matches live flows and systems, has recent evidence, has accountable owners, and has change-detection mechanisms**. "Updated yesterday" guarantees nothing if the update only bumped a date; "unchanged for a while" does not prove inaccuracy if the system is stable and verified.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the information layers inside a privacy data map and signs showing it is outdated.
2. Distinguish **recency of inspection** from **accuracy against live systems**.
3. Collect evidence from APIs, schemas, events, network connections, data catalogs, access controls, data-minimized logs, ETL jobs, and recipient lists without copying unneeded personal data.
4. Detect changes in data sources, fields, purposes, recipients, storage locations, retention periods, access rights, and deletion mechanisms.
5. Organize a reconciliation workflow, classify risk severity, assign remediation, and re-verify the map.
6. Combine scheduled reviews with product/infra change triggers and automated checks in release pipelines.
7. Design verification criteria, tracking metrics, and a hands-on scenario for a multi-service learning system.

## 2. What Does a "Data Map" in Privacy Governance Consist Of?

Here, a **data map** is not merely an architectural drawing. It is a linkable set of information about **where personal data comes from, where it goes, what purpose it serves, who is accountable, and when processing must end**.

Components typically support each other:

| Component | Primary question | Example |
| --- | --- | --- |
| **Data inventory / catalog** | Which datasets, fields, and data categories exist? | `students.email`, `progress.completion_percent`, `events.device_id` |
| **Data-flow diagram** (DFD) | Between which components and organizations does data move? | Browser → Enrollment API → Database → Email provider |
| **Data lineage** | From which sources and transformations is derived data built? | Learning events → ETL → progress summary table |
| **Record of processing activities** | What purpose, basis, subjects, recipients, and retention does each activity have? | Enrollment, certificate issuance, progress analytics |
| **Permissions and sharing map** | Who can read, edit, export, or receive data? | Instructor role views only learners in own class |
| **Retention / deletion map** | Where does data sit upon expiration or valid requests? | Database, caches, indexes, logs, warehouse, backups, partners |
| **Verification evidence** | Why trust the info above remains true? | Schema version, configs, reviews, tests, live observations |

Everything need not live in a single tool. However, parts must be **traceable across each other via stable IDs** for processing activities, datasets, systems, transmission paths, and accountable owners.

For example, an owner needs to trace: `P-ENROLL` (enrollment activity) → `enrollment.email` → `Enrollment API` → `student_db` → `notification_provider` → retention rule and deletion workflow. If links break, confirming lifecycle control becomes difficult.

## 3. When Is a Map Considered Outdated?

A map becomes **content-outdated** when its description no longer matches active processing state or omits material changes.

| Symptom | Illustration | Privacy consequence |
| --- | --- | --- |
| **Missing source** | Browser SDK collects new events absent from the map | Fails to evaluate all collected data |
| **Missing destination** | Added CRM or partner webhook unrecorded | Misses third-party sharing and review |
| **Wrong schema** | New event includes `phoneNumber` while docs list only `studentId` | Collects/shares beyond documented scope |
| **Wrong purpose** | Support data begins being used for campaign targeting | No longer matches declared purpose and notice |
| **Wrong permissions** | Analytics team gains raw-record export rights | Risk of access beyond necessary scope |
| **Wrong retention** | Expiration job stopped; data kept longer than rules | Fails storage limitation |
| **Wrong storage location** | New data warehouse or deployment region added | Incomplete storage/transfer map |
| **Wrong deletion capability** | Primary table has deletion job yet new search index does not participate | Unable to reconcile end of processing |
| **Missing owner** | Accountable team dissolved | Nobody confirms changes or fixes gaps |
| **Missing evidence** | Only chat confirmations exist, no recent reconciliation | Cannot prove map reflects reality |

### 3.1. Calendar age and actual drift are two different metrics

Distinguish three concepts:

- **Document age:** time elapsed since content was edited.
- **Verification age:** time elapsed since checks reconciled evidence against reality.
- **Drift:** count and severity of differences found between the map and operational state.

A document untouched for 180 days yet successfully reconciled yesterday can be more trustworthy than a document "just updated" without verifying live flows. Record `lastReviewedAt`, `evidenceRef`, `verifiedAgainstVersion`, and discrepancy statuses rather than looking solely at `updatedAt`.

## 4. Four Questions to Begin Checking

For each processing activity, check along four axes:

1. **Scope:** Does the map list all sources, fields, data subjects, processing systems, copies, and recipients?
2. **Semantics:** Are purpose, basis, access permissions, data classification, and subject-impacting actions still accurate?
3. **Lifecycle:** Are retention limits, start triggers, deletion mechanisms, backups, contract termination, and subject-rights handling still executable?
4. **Evidence:** From which configs, source code, schemas, operations, and owner confirmations was this verified, and when?

Checking only whether boxes and arrows look complete misses changes **invisible on diagrams**, such as changes to usage purpose, role permissions, retention limits, or fields inside an existing API.

## 5. Establishing a Comparable Baseline Map

To detect drift, establish a **confirmed baseline** for an approved version or state. The baseline must describe the system in enough detail to compare against future evidence.

Minimal metadata model:

| Field | Meaning | Illustrative example |
| --- | --- | --- |
| `processingActivityId` | Processing activity ID | `P-ENROLL` |
| `purpose` | Approved purpose | Course enrollment |
| `dataSubjectGroup` | Data subject group | Enrolling learners |
| `dataFields` | Minimal field category list | `studentId`, `email`, `courseId` |
| `sourceSystem` | Originating source | Enrollment form |
| `destinationSystems` | Receiving stores/parties | Enrollment API, student DB, mail provider |
| `transformation` | Transformation or identifier reduction | Convert user ID into purpose-scoped event ID |
| `controllerOrOwner` | Controller and business owner | Designated product/data owner |
| `processors` | Involved processing vendors | Mail delivery service |
| `accessPolicy` | Permission scope | Support views only assigned requests |
| `retentionRuleId` | Retention rule | `R-ENROLL` |
| `deletionTargets` | Targets to check on deletion | DB, cache, analytics, processor |
| `review` | Version, date, approver, and evidence | `v3`, review ID, check results |

Conceptual declaration template (contains no real personal data):

```yaml
processingActivityId: P-ENROLL
purpose: enrollment_management
dataSubjectGroup: course_applicants
dataFields:
  - studentId
  - email
  - courseId
dataFlows:
  - from: enrollment_form
    to: enrollment_api
    approvedFields: [studentId, email, courseId]
  - from: enrollment_api
    to: student_database
    approvedFields: [studentId, email, courseId]
  - from: enrollment_api
    to: notification_provider
    approvedFields: [email, courseId]
retentionRuleId: R-ENROLL
deletionTargets: [student_database, search_index, notification_provider]
ownerRole: enrollment_data_owner
lastReviewedAt: "YYYY-MM-DD"
evidenceRef: review-record-id
```

Do not treat a YAML file like this as the sole source of truth: **declarations represent intended state**, requiring reconciliation against live code, schemas, and integrations. Placeholder values must be replaced with real inspection records before use.

## 6. Which Changes Must Trigger a Map Review?

Do not wait only for scheduled review meetings. Establish **change-event triggers**.

| Trigger | Concrete change | Priority checks |
| --- | --- | --- |
| Adding/editing form/API fields | Adding `phoneNumber` to signup | Purpose, minimization, notice, destinations, retention |
| Event schema change | Progress event adds `deviceId` | Purpose, linkability, recipients, and derived data |
| Adding SDK or tracking feature | New SDK sends IP and cookie ID | Source, choice/opt-in, actually collected fields |
| Adding database, bucket, warehouse | Syncing profiles to analytics store | Copies, access control, retention, and deletion |
| Adding webhook / partner | Sending learner list to CRM | Recipients, sharing basis, contracts, and processing region |
| Editing IAM / roles | Instructor role gains export right | Per-class/tenant permissions and exposure risk |
| Changing product policy | Start using progress for ad personalization | Purpose, basis, notice, and impact assessment |
| Changing retention rules | Extending or shortening submission retention | Start trigger, copy handling, legal holds |
| Changing operational region | Service/vendor processes in new location | Processing location and transfer requirements if relevant |
| Switching vendors | Switching email/analytics provider | Delete old copies, new contracts, processor list |
| Incident or failed deletion request | Undiscovered copy uncovered | Update inventory and rights-handling workflow |
| Merging or splitting systems | Multiple tenants share a new source | Scope, permissions, data linkage, and accountability |

**A tiny code change can shift data scope dramatically.** For instance, changing `SELECT course_id, completion` to `SELECT *` can push emails or sensitive notes into analytics flows without adding a single arrow to an architecture diagram.

### 6.1. Purposes can also change without code changing

If operations starts using learning data to score job candidates instead of supporting learners, **processing semantics have changed** even though the API sends identical data. This requires updating the processing activity map, evaluating purpose/basis, notice, and recipients; a simple schema diff will not detect it.

Therefore, triggers must include **business changes**: product requirements, new campaigns, contracts, dashboard usage shifts, analytics decisions, and partner activities.

## 7. Check Frequency: Combining Scheduled and Change-Driven Reviews

An appropriate review schedule should reflect risk and rate of change, rather than forcing the same cadence on every store.

| Scope | Practical suggestion | Considerations |
| --- | --- | --- |
| Sensitive personal data flows or fast-changing integrations | Check on change and periodic review at shorter intervals | Recipient count, scale, sensitivity, re-identifiability |
| Stable systems with limited data | Scheduled review based on risk assessment and upon triggers | Evidence system unchanged, owner still active |
| Third-party services | Review on vendor add/edit, processing-region shift, contract update, and schedule | Subprocessors, purposes, fields transmitted |
| Access permissions and retention | Review on role/rule/job edits and periodic monitoring | New users, privileged roles, overdue deletions |
| Organization-wide map | Aggregate drifts, inspections, and findings across teams | Coverage scope, open defect aging, residual risks |

Exact day intervals are **operational parameters approved by the organization**; no single default number fits all. Even with quarterly or monthly schedules, high-risk changes still need review **before going live** per applicable change workflows.

## 8. Evidence Sources: Declarations, Configurations, and Live Observations

A well-verified map combines **multiple independent sources**. No single tool sees every system and every business purpose.

| Source | What it reveals | Limitations |
| --- | --- | --- |
| API / OpenAPI specs | Endpoints, request/response models, schema changes | Does not guarantee code and live traffic match docs |
| Schema registry / event contracts | Topics, fields, event versions, producers/consumers | Does not state business purpose or consumer copies |
| Database schemas / data catalog | Tables, columns, classifications, owners, registered lineage | May miss data in logs, caches, objects, SaaS |
| Infrastructure as Code / cloud configs | Buckets, databases, regions, services, IAM, network routes | Manually created or out-of-band resources can be missed |
| Code review / CI | Changes in queries, serializers, SDKs, integrations | Does not replace runtime config/behavior checks |
| Data-minimized telemetry | Connection stats, topics, target systems, transfer frequency | May not show data types inside payloads |
| Data-flow analysis / PII discovery | Signs of personal data in fields or stores | False positives/negatives and scan-sample protection requirements |
| DLP, IAM, config audits | Exports, permissions, anomalous activity | Granted permissions do not prove which purpose they served |
| Vendor contracts and catalogs | Recipients, intended purposes, locations, deletion support duties | Contract text may diverge from live transmission paths |
| Interviews with data owners / product / ops | Actual usage, purpose decisions, manual workflows | Needs corroboration rather than trusting verbal claims alone |
| Subject-rights and deletion drills | Where data is retrieved, edited, or deleted | Covers only tested scope; may miss other flows |

### 8.1. Observing without creating new privacy risks

Avoid "to map data, export all user data onto a shared machine". Gathering evidence is itself processing that must be governed.

Prioritize:

- Collecting **metadata**: schema names, field types, source/destination systems, counts, timestamps, versions, permission info, and reconciliation results.
- Detecting data types via scoped methods and approved permissions; do not retain payloads with real data indefinitely.
- Using **synthetic data** or suitably reduced-identifiability data when testing flows.
- Restricting viewing permissions on scan reports, log retention, and evidence storage.
- Keeping tokens, secret keys, ID numbers, ticket contents, and personal info out of incident/PR issues.
- Stating tool coverage clearly; "no personal data detected" does not mean "guaranteed absent".

## 9. Checking Each Layer of the Map

### 9.1. Collection and notice layer

Inspect forms, SDKs, API gateways, mobile endpoints, and event tracking:

- Are new fields collected or attached to payloads despite not appearing on forms?
- Do SDKs automatically capture IPs, cookie/device IDs, behavior, or location?
- Does free-text input contain unexpected personal information?
- Do notices at collection points still reflect actual data, purposes, and recipients?
- Do choice/consent settings where needed match live data-sending flows?

Example: the map says "collects email only for reminders", yet application logs show payloads also carry `fullName` and `deviceId`. Verify which fields actually enter each store and whether collecting them is necessary.

### 9.2. Processing, transformation, and inference layer

Inspect ETL jobs, ML feature pipelines, reports, and analytics:

- Do joins create new data capable of identifying or inferring sensitive info?
- Does a pseudonymous ID become a persistent linking key across multiple purposes?
- Is external data imported without appearing in lineage?
- Do dashboards allow filtering overly small groups or exporting raw records?
- Do algorithm changes or output usages alter purpose/impacts on data subjects?

Maps must cover **derived data**, not only raw fields. A dataset lacking email can still be personal data if linkable back to a person.

### 9.3. Storage and access-control layer

Reconcile live resources against the data inventory:

- Which databases, buckets, search indexes, caches, warehouses, and test/staging environments hold copies?
- Has real data moved onto test environments or personal laptops against policy?
- Do service accounts and staff permissions exceed registered scope?
- Do tenants/business units enforce per-record isolation rather than UI-only filtering?
- Have processing locations or backup methods changed?

Do not assume a location holds personal data solely from a suggestive table or bucket name, yet verify uncertain items and record confidence levels.

### 9.4. Sharing and third-party layer

Inspect live connections to SaaS, webhooks, BI, email gateways, and processors/subprocessors:

- Are there new recipients, endpoints, forwarding rules, or automated integrations?
- Which fields do payloads supply; more than contracts or approved purposes allow?
- Does the recipient have an independent purpose or process on instructions?
- Have vendors notified subprocessor or storage-location changes?
- Do mechanisms exist to delete/return data at contract end?

Transport security does not prove purpose-appropriate sharing. Maps must distinguish **recipients**, **processing roles**, and **data usage scope**.

### 9.5. Retention, deletion, and subject-rights layer

An outdated map may omit new places where data is replicated. This often surfaces only when users request deletion or retention jobs fail.

Check:

- Have retention triggers and durations per purpose changed?
- Are there derived stores, exports, backups, or partners missing from deletion target lists?
- Do deletion/anonymization and processing-restriction jobs work on new schemas/IDs?
- Can backup restores or event replays resurrect deleted data?
- Do access/rectification/deletion workflows on valid requests locate data across all relevant systems?

**A deletion request drill using synthetic data** is often a revealing test for lifecycle maps: if you do not know where to delete or who is accountable, update the map and improve design.

## 10. Reconciling Declarations Against Observations: Drift Detection Method

Check across three state sources:

- **Declared:** what the approved map describes.
- **Observed:** what live configs/runtime/schemas show.
- **Approved change:** whether an approved decision exists that is un-deployed or newly deployed.

Do not flag drift merely because a change sits in an undeployed dev branch; conversely, an actively deployed change must appear in the map for that environment.

```mermaid
flowchart TD
    A["Approved baseline and environment version"] --> C["Reconciler"]
    B["Live metadata: schemas, configs, flows, permissions"] --> C
    D["Approved and rolling-out changes"] --> C
    C --> E{"Unexplained differences?"}
    E -->|"No"| F["Record verification evidence and check timestamp"]
    E -->|"Yes"| G["Classify: missing node/edge, field, purpose, owner, retention, access"]
    G --> H["Assess risk and assign handler"]
    H --> I{"Actual change valid?"}
    I -->|"Yes"| J["Update map, data contracts, and linked docs"]
    I -->|"No or undetermined"| K["Restrict/block risky flow, investigate and remediate"]
    J --> L["Re-reconcile and store evidence"]
    K --> L
```

### 10.1. Flow comparisons must be sufficiently specific

An edge on a DFD should carry attributes:

```text
from = enrollment_api
to = notification_provider
environment = production
purpose = course_reminder
dataFields = [email, courseId]
owner = learning_product
retentionRule = R-NOTIFY
reviewVersion = v3
```

If the system also sends `phoneNumber`, the defect lies in the **field set on an existing edge**, not a missing edge. If a job sends to a new `crm_provider`, the defect is a **missing recipient**. If a job uses the same data for ads, the defect is **wrong purpose**, which may not surface in network metadata. Matching detection mechanisms are required.

### 10.2. Code example: detecting source, destination, purpose, and field changes

The following TypeScript example illustrates reconciling metadata from two flow lists. Inputs should be **reliable manifests** extracted from normalized schemas/configs, not real personal payloads.

```ts
type Flow = {
  source: string;
  destination: string;
  purpose: string;
  fields: readonly string[];
};

type Drift =
  | { kind: "UNDECLARED_FLOW"; key: string }
  | { kind: "MISSING_OBSERVED_FLOW"; key: string }
  | { kind: "UNDECLARED_FIELD"; key: string; field: string };

function flowKey(flow: Flow): string {
  return [flow.source, flow.destination, flow.purpose].join("::");
}

function findFlowDrift(
  declared: readonly Flow[],
  observed: readonly Flow[],
): Drift[] {
  const declaredByKey = new Map(declared.map((f) => [flowKey(f), f]));
  const observedByKey = new Map(observed.map((f) => [flowKey(f), f]));
  const result: Drift[] = [];

  for (const [key, flow] of observedByKey) {
    const expected = declaredByKey.get(key);
    if (!expected) {
      result.push({ kind: "UNDECLARED_FLOW", key });
      continue;
    }
    const allowed = new Set(expected.fields);
    for (const field of flow.fields) {
      if (!allowed.has(field)) {
        result.push({ kind: "UNDECLARED_FIELD", key, field });
      }
    }
  }

  for (const key of declaredByKey.keys()) {
    if (!observedByKey.has(key)) {
      result.push({ kind: "MISSING_OBSERVED_FLOW", key });
    }
  }

  return result;
}

const approved: Flow[] = [{
  source: "enrollment_api",
  destination: "notification_provider",
  purpose: "course_reminder",
  fields: ["email", "courseId"],
}];

const actual: Flow[] = [{
  source: "enrollment_api",
  destination: "notification_provider",
  purpose: "course_reminder",
  fields: ["email", "courseId", "phoneNumber"],
}];

const findings = findFlowDrift(approved, actual);
// -> UNDECLARED_FIELD: phoneNumber
```

**Limitations of this example:** This is an illustrative function and does not handle duplicate keys, environment/tenant dimensions, field renames, contract versions, approvers, evidence confidence, conditional flows, or fields actually transmitted at runtime. `MISSING_OBSERVED_FLOW` may occur because a flow did not fire within the observation window, not proving the flow was deleted. Having a field in a schema also does not prove the system always transmits its value.

In particular, **purpose** in a manifest may reflect declared purpose rather than actual data-consumer purpose. Reconcile against business owners and products/reports actively using the data. Before using in CI, add data normalization, environment versioning, scope checks, error handling, and impact severity classification.

## 11. Classifying Findings and Prioritizing Remediation

Not every drift carries equal risk. A misspelled owner label differs from a flow sending sensitive data to an unapproved third party.

| Illustrative priority | Situation | Appropriate response |
| --- | --- | --- |
| **Urgent / High** | Evidence shows personal data going to an unauthorized recipient, broad permission exposure, or out-of-purpose use causing significant risk | Restrict/halt flow as needed, alert accountable leads, assess scope and response actions |
| **High** | Data store omitted from deletion or retention workflows preventing valid rights fulfillment | Assign remediation, adjust workflow, and check open requests |
| **Medium** | Map lacks new schema field carrying no sensitive data; docs lag an approved integration | Verify purpose, update map, and test prior to/alongside release |
| **Low** | Secondary owner metadata stale while accountable lead exists and flows are verified | Fix documentation, improve update triggers |

This is an **impact-based prioritization suggestion**, not a mandatory risk matrix. Risk also depends on sensitivity, subject scale, identifiability, recipients, basis, remediability, and actual scope of change.

### 11.1. Distinguishing confirmed drift from unverified alerts

Every finding should record:

- **Description:** which field/flow/permission/rule differs?
- **Evidence source:** schema version, config, scan output, observation timestamp.
- **Environment / scope:** production/staging, tenant, product, observation window.
- **Confidence level:** verified or needs investigation; false-positive likelihood.
- **Impact:** which personal data and data subjects may be affected?
- **Accountable owner:** who confirms business semantics and who fixes technically?
- **Action:** update map, fix system, or both.
- **Status / outcome:** open, in progress, release-blocked, resolved, and reconciled.

An unverified automated alert **is not automatically proof of a violation**, yet should not be ignored if risk is high.

## 12. Step-by-Step Map Verification Process

```mermaid
flowchart TD
    A["Select activity and check scope"] --> B["Lock baseline + environment version"]
    B --> C["Collect minimal metadata/evidence from live sources"]
    C --> D["Compare nodes, edges, fields, purposes, owners, access, retention"]
    D --> E["Verify discrepancies with data owner and engineering"]
    E --> F{"Is actual state valid and approved?"}
    F -->|"Valid"| G["Update map and link dependent docs"]
    F -->|"Invalid"| H["Fix system/sharing/permissions/retention"]
    G --> I["Re-reconcile, test subject rights, and save evidence"]
    H --> I
    I --> J["Publish version, owner, review date, and tracking triggers"]
```

### Step 1 — Define scope

Do not start with an "everything everywhere" scan without a clear target. Select one **processing activity** and trace from sources to recipients alongside lifecycle-related data. Prioritize recently changed flows or sensitive data flows.

### Step 2 — Lock baseline

Retrieve the map, approved version, prior verification date, system list, owners, and retention rules. Specify environment and deployment timestamp to avoid comparing mismatched versions.

### Step 3 — Gather live evidence

Pull metadata from code/configs/schemas/lineage/catalogs combined with owner confirmation of business purpose. Minimize exposure to real personal data; when sample checks are required, follow approved access workflows and store only necessary results.

### Step 4 — Reconcile both technical and semantic aspects

Look for new sources and destinations, new fields, new transformations, linkable IDs, permissions, recipients, storage regions, retention limits, and deletion capabilities. Determine whether differences stem from intentional changes, missing docs, or misbehaving systems.

### Step 5 — Classify risk and assign remediation

For each finding, assign data owner, system owner, and privacy/security teams when needed. High-risk findings require timely risk reduction, not merely editing diagram text.

### Step 6 — Fix where the problem originated

Two fundamental cases exist:

- **System valid, map wrong:** update map, agreements, notices, access matrix, retention/deletion rules, and related docs; re-verify.
- **Approved map/scope right, system wrong:** fix API/SDK/job/permissions/connections, handle over-collected/leaked data, assess impact, and update evidence.

Both map and system may require fixes; never use diagram edits to rubber-stamp an unassessed flow.

### Step 7 — Reconcile and close findings

Close only once system and map are confirmed consistent or an **approved, bounded, time-limited exception** exists. Record version, inspection scope, evidence, and verifier. Set triggers to prevent recurrence.

## 13. When a Map Is Outdated, Which Processes Break?

### 13.1. Data minimization

If the map omits a newly added `phoneNumber` or `deviceId`, product teams struggle to assess whether the field is genuinely necessary. Reviews must trace backward from **purpose → data fields → processing points**, requiring justification for every extra field.

### 13.2. Transparent notice and choice

If notices state "uses email only for reminders" while analytics receives device IDs for another purpose, notices risk failing to reflect reality. Drift detection must trigger review of basis, notice text, choices/consent where applicable, and flow-halting capability.

### 13.3. Access, rectification, deletion, and subject rights

When a map misses a store or recipient, valid user requests may be fulfilled only partially. Map checks must cover all places capable of **retrieval, correction, deletion, or restriction**. Depending on rules and applicable exceptions, not every request leads to immediate deletion of all records; yet you must know where related data resides to act properly.

### 13.4. Retention and end of processing

An unregistered analytics table or sync job can retain data past limits. Checks must inspect retention rules, start triggers, deletion/destruction workflows, backups, restore mechanisms, and controls preventing recreation from old events.

### 13.5. Sharing and privacy impact assessments

If a map misses new recipients or sources, privacy impact assessments can miss data linkability, transfers, or new risks. For significant changes, consider an appropriate impact assessment prior to processing; assessment forms must rely on verified maps.

**One faulty map can break multiple controls simultaneously.** Therefore, link review outcomes to a list of dependent docs/workflows requiring updates rather than editing a single diagram file alone.

## 14. Combining Automated Detection with Human Verification

### 14.1. What can be automated

- Comparing event/API schemas and detecting new fields or type changes.
- Comparing IaC infrastructure, cloud inventories, and new outbound connections.
- Checking IAM permission changes against approved matrices.
- Flagging data sources missing owner/retention metadata.
- Alerting when deletion jobs fail, retention goes overdue, or processors fail to respond.
- Reminding reviews when approved inspection intervals elapse.
- Tagging PRs for privacy review when adding SDKs, endpoints, tables, or integrations.

### 14.2. What requires human semantic verification

- Actual business purpose of a report/analytics flow.
- Necessity and proportionality of each data category.
- Controller/processor roles, processing basis, and notice requirements.
- Re-identification risk from joining sources.
- Retention limits and exceptions under specific obligations.
- Residual risk and release go/no-go decisions.

Automation can spot a new `deviceId`, yet cannot know whether users were properly notified. A manager may claim "we do not share data", while network/configs show the CRM receives a webhook. **Both verification sources must reinforce one another.**

### 14.3. Integrating into software changes

A workflow can operate as follows:

```mermaid
flowchart LR
    PR["Pull request / change request"] --> S["Check schemas, IaC, integrations"]
    S --> C{"Changes flows/data/permissions?"}
    C -->|"No"| T["Run standard tests"]
    C -->|"Yes"| P["Review purpose, minimization, rights, map"]
    P --> M["Update baseline and data contracts"]
    M --> V["Test and approve per risk level"]
    V --> D["Deploy"]
    D --> R["Reconcile live state post-release"]
```

Do not configure CI to "fail everything" requiring manual sign-offs on trivial edits. Instead, set **clear risk-tiered rules**, require appropriate owners to confirm, and store results. Flows expanding sharing or capturing sensitive data require commensurate pre-release controls.

## 15. Practice Example: Data Map of a Course Enrollment System

### 15.1. Initial map

The platform uses an enrollment form, Enrollment API, student database, and email provider. Map version `v2` records:

| From → to | Data | Purpose | Owner |
| --- | --- | --- | --- |
| Form → Enrollment API | Email, course code | Registration | Product Enrollment |
| Enrollment API → Student DB | Email, course code, learner ID | Manage enrollment | Backend / Data Owner |
| Enrollment API → Email Provider | Email, course code | Send confirmation | Notification Owner |
| Student DB → Reporting | Course code, aggregated registrant count | Volume reporting | Analytics Owner |

### 15.2. Findings during review

After a deployment, metadata/configs and owner discussions reveal:

1. API now accepts `phoneNumber` for support callbacks.
2. Analytics SDK sends `deviceId` and granular access timestamps.
3. A new webhook forwards email, phone number, and course to a CRM.
4. Reporting job runs `SELECT *` from registrations, though the dashboard only needs totals.
5. CRM is absent from processing targets when users request deletion.

These changes do not necessarily share identical legal conclusions or risk levels. However, **the map is definitely incomplete against new evidence**; flows must be verified, necessity evaluated, and unapproved activities addressed.

### 15.3. Reconciliation and action table

| Finding | Drift type | Action needed | Closing evidence |
| --- | --- | --- | --- |
| `phoneNumber` on API | New field | Verify support purpose, necessity, notice, and storage | Approved spec/basis, schema, and tests |
| `deviceId` from SDK | Undocumented source and field | Determine actual captured data, purpose, choice rights, and retention | SDK config, inspection results, updated map |
| Webhook to CRM | New recipient | Check sharing basis, payload limits, contract, rights, and deletion | Recipient list, contract test, review decision |
| `SELECT *` in job | Excess processed data | Restrict columns/queries and access to what is needed | Code review, field-set tests |
| CRM missing from deletion | Missing lifecycle | Add handling step and reconciliation per recipient role | Workflow, synthetic-data request drill |

**Never fix this by simply adding every flow onto the map and declaring completion.** If `SELECT *` pushes personal data into an unneeded store, **fix the data flow** and handle already-copied data. The map must reflect **actual state and remediation decisions**, without turning findings into automatic approval.

### 15.4. Illustrating the map after remediation

```mermaid
flowchart LR
    U["Registrant"] --> F["Form with needed fields"]
    F --> API["Enrollment API: allowlist"]
    API --> DB[("Student DB")]
    API --> E["Email provider: minimal payload"]
    DB --> R["Reporting: aggregated"]
    API -. "Webhook only if approved" .-> C["CRM: controlled scope"]
    DB --> X["Retention & rights workflow"]
    E --> X
    C --> X
    R --> X
```

In this diagram, the CRM path is marked **only if approved**: if sharing lacks basis or necessity, the right choice is **not deploying or halting the flow**, rather than keeping it just to make the diagram look neat.

## 16. Owners, Accountability, and Coordination Mechanisms

Maps go stale when updating is dismissed as "documentation team's job", while people modifying systems and people defining purposes stay disconnected.

| Role | Typical responsibilities |
| --- | --- |
| **Activity / Product Owner** | Define purpose, data necessity, and user experience notices |
| **Data Owner** | Approve classification, retention limits, business permissions, and usage scope |
| **Engineering / System Owner** | Maintain API, job, schema, infra, and integration details; provide technical evidence |
| **Data Engineering / Analytics** | Maintain lineage, derived stores, queries, analytics, and deletion operations |
| **Security / Privacy / Legal** | Assess risks, subject rights, obligations, sharing, and impact assessment duties where applicable |
| **Vendor Management / Procurement** | Maintain processor/vendor catalog, contracts, subprocessor changes, and transferred data |
| **QA / Operations** | Test live behavior, resolve drift, monitor retention/deletion jobs, and confirm maps post-change |

A single change may require **two distinct confirmations**: system owner confirms "the new field is actually transmitted" and data owner confirms "that field is necessary for the approved purpose". Never replace those two confirmations with one generic "viewed" checkmark.

### 16.1. Suggested action matrix

| Task | Lead | Must coordinate with | Output |
| --- | --- | --- | --- |
| Detect schema drift | Engineering / Data Engineering | Product / Data Owner | Drift list and evidence |
| Verify purpose change | Product / Data Owner | Privacy / Legal / Security | Decision and processing scope |
| Fix API / events / permissions | Engineering | QA / Security | Code/config and tests |
| Add recipient | Product + Vendor Management | Privacy / Engineering | Recipient, role, payload, and contract |
| Fix retention and deletion | Data Owner + Engineering | Operations / Privacy | Rules, targets, and reconciliation |
| Confirm current map | Data Owner | System Owner / Privacy | Map version, date, and evidence ref |

## 17. Version Management and Evidence Records

A map is a "living document" when change history and active state are provable. A review record should contain:

```yaml
mapId: MAP-LEARNING-ENROLLMENT
environment: production
baselineVersion: v3
reviewId: REVIEW-EXAMPLE-2026-01
reviewedAt: "YYYY-MM-DD"
activityOwner: enrollment_data_owner
technicalOwner: enrollment_system_owner
evidence:
  - schema-contract-reference
  - infrastructure-inventory-reference
  - access-review-reference
  - retention-job-reference
findings:
  - id: DRIFT-001
    kind: UNDECLARED_FIELD
    status: resolved_and_verified
  - id: DRIFT-002
    kind: NEW_RECIPIENT
    status: investigation_required
overallStatus: needs_attention
nextReviewTrigger: deployment_or_vendor_change
```

This template illustrates **evidence structure**, not a mandatory standard. While `investigation_required` remains, never set `overallStatus: verified_current`. Distinguish verified parts, uncertain parts, and residual risks.

### 17.1. Evaluating evidence quality

| Confidence | Example | Limitations |
| --- | --- | --- |
| Strong for specific technical attributes | Actual schema + runtime config + transmission tests on same version | Does not prove business purpose/basis |
| Medium | Approved code and config not yet checked against live deployment | May differ from live environment |
| Weak | Long-unreviewed docs or "probably unchanged" | Insufficient to conclude match with reality |
| Undetermined | SaaS lacking telemetry, missing contracts/evidence | Needs vendor verification and documented limits |

State **which evidence proves which claim**, avoiding blanket claims like "all data is mapped" without matching coverage.

## 18. Metrics to Know Whether the Mapping Program Is Healthy

| Metric | Interpretation | Risk if looking only at the number |
| --- | --- | --- |
| Percentage of activities with owner and map | Registered asset/activity scope | Registered does not mean accurate |
| Percentage of maps verified on schedule | Checked at approved cadence | "Reviewed" may just bump dates |
| Number of undeclared flows/fields | Drift detected against baseline | Low count may reflect poor visibility |
| Time from detection → triage | Ability to spot drift and assign work | Fast yet misclassified triage remains dangerous |
| Age of unresolved findings | Backlog by risk level | Prioritize impact, not just FIFO |
| Percentage of changes updating maps | Link between releases and docs | Diagram updates do not prove valid flows |
| Percentage of deletion requests with complete targets | Lifecycle map coverage | Check execution results, not just lists |
| Number of recipients lacking clear owner/contract | Sharing governance risk | May be missing from catalog because undetected |
| Repeat finding rate | Effectiveness of root-cause fixes and triggers | Drops may come from less checking |

Segment metrics by risk level, environment, and owner. Alert thresholds or remediation SLAs must be **set by internal policy and active obligations**, never arbitrarily treating a number as a privacy guarantee.

### 18.1. Rules for confirming "map remains current"

A map can be marked **verified within defined scope** when:

1. Processing activity owner and purpose are confirmed.
2. In-scope systems, fields, paths, and recipients are reconciled against appropriate evidence.
3. Differences are explained, remediated, or covered by approved, tracked exceptions.
4. Access rules, retention limits, and subject-rights handling are proportionately tested.
5. Version, timestamp, environment, verifier, evidence, and next review trigger are recorded.
6. Coverage limitations and unverified items are transparently disclosed in internal governance records.

You need not claim "no undetected flow exists anywhere"; a good conclusion states clearly **what was checked and what remains unverifiable**.

## 19. Common Anti-Patterns

| Anti-pattern | Why insufficient | How to improve |
| --- | --- | --- |
| "An architecture diagram from go-live is enough" | Flows and purposes evolve continuously | Review by triggers and schedules |
| "Updated today means the map is fresh" | Changing timestamp alone verifies no live behavior | Require evidence ref and reconciliation scope |
| "No new tables means data has not changed" | Fields, purposes, and recipients change inside existing systems | Compare schemas, payload contracts, business use, and recipients |
| "Scan tools found no PII so there is no personal data" | Scanners have blind spots; indirect identifiers are hard to spot | Combine catalogs, lineage, and owner confirmation |
| "All drift just needs a doc edit" | Might be an unauthorized flow requiring stop/fix | Assess validity, fix root cause |
| "Only engineering is accountable" | Code does not fully reveal purpose and basis | Partner product/data/privacy |
| "Only inspect the production database" | Misses SDKs, logs, queues, SaaS, backups, exports | Map across lifecycle and recipients |
| "Mapped data but did not map permissions" | Internal users may access beyond scope | Link permission matrices and test backends |
| "Overdue review means a violation exists" | Age is a check signal, not automatic wrongdoing | Mark unverified and execute reconciliation |
| "Purpose never changes if the API stays unchanged" | Data usage changes via business decisions | Trigger reviews from product/contracts |
| "Zero alerts means safe" | Systems or evidence sources may lack coverage | Measure coverage, test blind spots |
| "Data deletion is unrelated to maps" | Not knowing all copy locations leaves missed deletions | Link maps to retention and subject rights |

## 20. Data Map Review Checklist

Mark **with evidence** for each question:

- [ ] Specific activity scope, data subjects, and environment selected.
- [ ] Approved baseline, version, data owner, and system owner clear.
- [ ] Data collection checked across forms, SDKs, APIs, mobile, and appropriate logs.
- [ ] Live schema fields and events reconciled against declared data catalog.
- [ ] Data lineage and derived stores reflect transformations/joins.
- [ ] Storage destinations, caches, search, queues, backups, exports, and secondary environments reviewed.
- [ ] Recipient, webhook, processor/subprocessor, and processing-location catalogs updated.
- [ ] Access and export permissions reconciled with roles and purposes.
- [ ] Processing purposes, necessity of data types, and transparent notices still fit.
- [ ] Retention rules, exceptions, deletion/anonymization, and subject-rights targets complete.
- [ ] Review triggers exist when adding fields, purposes, recipients, systems, or changing policies.
- [ ] Automated findings verified, risk-classified, and assigned to owners.
- [ ] Map and live systems fixed/reconciled, not merely bumping review dates.
- [ ] Evidence contains no excessive personal data and is appropriately protected.
- [ ] Outcome clearly states status, checked portions, limitations, evidence, and next check time/trigger.

## 21. Self-Check Questions

1. Why is `updatedAt` on a map insufficient to conclude the map remains accurate? Distinguish document age, verification age, and drift.
2. An API keeps its endpoint name yet sends an extra `phoneNumber` to the CRM. Which map components could be wrong?
3. Which evidence sources help check whether an `EnrollmentSubmitted` event added fields or recipients?
4. A data catalog detects no new personal data. Can you infer the system carries no risk? Why or why not?
5. If data usage purpose changes without schema changes, where does the review trigger come from?
6. Is observing `MISSING_OBSERVED_FLOW` during one window enough to delete an edge from the map? Explain time and traffic factors.
7. Why must map freshness checks tie to data subject rights, retention, and backups?
8. A SaaS partner switches subprocessors. Which metadata fields and decisions need review?
9. When should you fix the map, when should you fix the live system, and when do both need fixing?
10. A review was closed with three flows still "unverified". What is a more honest way to describe overall status?

### Practice exercise

Suppose a learning platform has an approved map:

- `learning_web` → `enrollment_api`: `email`, `courseId`;
- `enrollment_api` → `student_db`: `studentId`, `email`, `courseId`;
- `enrollment_api` → `email_provider`: `email`, `courseId`;
- `student_db` → `monthly_dashboard`: aggregated course counts.

A configuration check and discussion with Product uncover: the app added an activity-tracking SDK, the API receives phone numbers, a CRM receives a webhook, the dashboard has a detailed CSV export button, and a new analytics warehouse lacks a deletion job.

Perform the following:

1. Build a **declared vs observed** table for each source, field, path, recipient, purpose, permission, and deletion rule.
2. Mark which findings have sufficient technical evidence and which require asking owners about purpose or vendors.
3. Assess risks and prioritize the three most critical findings; explain using data, data subjects, and potential impact.
4. Propose fixes for the **system**, **map**, or both, plus dependent documents needing updates.
5. Write at least **five pass/fail criteria**, including API payload checks, CRM webhook, export permissions, deletion job, and post-deployment state.
6. Design a review record including map version, environment, owners, evidence, open findings, and next check trigger.

**Evaluation criteria:** Learners must pinpoint **where the map drifted, which evidence proves it, how data and subject rights are impacted, who handles it, what must change, and how alignment with reality is confirmed**.

## 22. Takeaways

- A data map is an **ongoing governance mechanism**, not a one-time launch diagram.
- Checking for staleness requires reconciling **declarations against reality** across sources, destinations, fields, transformations, purposes, permissions, recipients, and lifecycles.
- **Timestamp recency differs from content accuracy.** Clear verification evidence and scope are required.
- Detect drift using **both automation and business confirmation**; scanning tools cannot see every purpose or linkage risk.
- When discrepancies appear, determine whether to **fix the map or fix the live flow**; updating diagrams never legitimizes improper processing.
- A trustworthy map enables data minimization, transparent notices, sharing governance, subject-rights execution, data deletion, and privacy impact assessments.
- Owners, change triggers, appropriate review schedules, testing, and reconciliation evidence prevent maps from becoming stale again.

When reviewing a data diagram, ask: **"If a new field is deployed, a recipient changes, a purpose shifts, or a deletion request arrives today, can we detect where our map no longer matches reality and prove that we handled it?"**
