# Data Flow Map and Related Systems

In the **Data Discovery and Mapping** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, a foundational question is: **where does personal data originate, through which systems and recipients does it travel, and where is it transformed and stored?** Privacy cannot be protected across the full lifecycle if you only know the name of the primary database without knowing the paths, copies, and derived outputs.

A **data flow map** represents **collection source → processing step → storage location → usage/sharing destination → where data continues to exist or reaches end of lifecycle**. The map enables product, engineering, security, and privacy teams to share one view of a process: what types of data are collected, for what purpose, to whom they are sent, whether inferred data is created, how long they are kept, and where actions are needed when a data subject requests to access, rectify, or delete data.

Suppose a learner completes a lesson. An event may travel from the browser to an API, be written to a progress store, synced to a reporting store, exported to an instructor, sent as a notification via an email provider, and backed up. If the map only draws "browser → API → database", the remaining flows are easily forgotten when assessing sharing or data deletion.

> **Principle:** A good map reflects **actual processing flows and accountability at every point**, including logs, caches, queues, exports, third parties, and generated data. Drawing a diagram does not by itself prove that a data flow is processed validly.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish a data flow map from an architecture diagram, a data inventory, data lineage, and a record of processing activities.
2. Identify sources, processes, data stores, directed flows, recipients, and trust boundaries in a system.
3. Draw a data flow map at a high level and expand it down to individual systems or risky transmission paths.
4. Attach metadata on data categories, purpose, recipients, access protection, retention, and data subject requests to each flow.
5. Use the map to detect over-collected data, out-of-purpose flows, ungoverned copies, and correction/deletion bottlenecks.
6. Maintain the map when features, analytics models, or vendors change, and use it as input for Privacy by Design and privacy impact assessments.

## 2. What is a data flow map?

A data flow map describes **the movement and transformation of data** between actors, processes, and storage locations. In a privacy context, the data of concern is information relating to identified or identifiable individuals, including observed data, computed data, inferred labels, and behavioral profiles.

A map may consist of a DFD (Data Flow Diagram) and supplementary tables. The diagram shows paths; the supplementary table answers questions the diagram cannot easily hold:

- From **which source** is data transferred to **which destination**?
- What **fields or data categories** are involved, and do they relate to an identifiable person?
- **For what purpose** is it processed, and under what conditions requiring assessment?
- Does it only pass through or **get stored, combined, computed, or inferred** into new data?
- **Who operates and who receives** the data at each point, and are third-party systems involved?
- What are the **retention period, backups, and deletion**?
- Which locations are affected by a data subject's request for **access, rectification, restriction, or deletion**?

### 2.1. Differences from architecture diagrams and data lineage

| Tool | Primary question | Value | What is missing if used alone? |
| --- | --- | --- | --- |
| **Data inventory / data catalog** | Which datasets exist, in which stores, owned by whom? | Lists assets, fields, data classification. | May not show how data moves between systems. |
| **Data flow map / DFD** | Where does data go from and to, and how is it processed? | Shows transmission paths, processing nodes, stores, recipients. | May lack column-level lineage and legal metadata if only drawn visually. |
| **Data lineage** | From which sources and transformations was a result generated? | Traces back to source data, jobs, and outputs. | Does not inherently tell processing basis, notice, or individual rights. |
| **Architecture / network diagram** | How do services and resources connect? | Understands deployment, protocols, segmentation, availability. | Connections may exist without clarifying data types and purposes. |
| **Record of processing activities** | Who processes which data categories, for what purpose, and for whom? | Governs accountability, recipients, retention, assessments. | Often lacks how data actually moves via APIs, queues, logs, and jobs. |
| **Threat model** | At which boundaries can a flow be attacked or exposed? | Assesses security risks. | Does not replace purpose specification, minimization, and data subject rights. |

The documents above **complement one another**. A data map useful for privacy needs to connect business purposes with technical paths and actual data storage locations.

### 2.2. Basic units of a map

A diagram typically contains **nodes**, **directed edges (flows)**, and **boundaries**.

| Component | Example | How to interpret |
| --- | --- | --- |
| **External actor** | Learner, instructor, partner. | Person or organization providing/receiving data. |
| **Collection point** | Form, API, SDK, webhook, CSV import tool. | Where data enters the process under review. |
| **Process** | Authentication service, progress calculator, analytics job, predictive model. | Data is validated, modified, or produces new results. |
| **Data store** | Database, cache, durable queue, logs, backups, data warehouse. | Data is retained for a period of time. |
| **Output** | Dashboard, report, export API, notification. | Data reaches users or receiving systems. |
| **Vendor** | Email, analytics, storage, customer support service. | External party/system requiring role and sharing assessment. |
| **Flow** | API writes completion status into database. | Arrow showing direction, data category, and purpose. |
| **Boundary** | Browser ↔ server, internal system ↔ vendor. | Where controls, permissions, and accountability may change. |

**Note:** a single system can act as both a processing node and a data store. If multiple data types or access permissions exist within the same service, it can be split into multiple nodes for clear assessment.

## 3. What must flows, stores, and boundaries show?

### 3.1. Every arrow must have direction and content

An arrow "A → B" only shows direction. To make it verifiable, assign an ID such as **F01**, data categories, and meaning.

Example:

- **F01:** learner sends completion event from app to API.
- **F02:** authenticated API writes valid status into progress store.
- **F03:** sync job transfers necessary fields to analytics store.
- **F04:** reporting system returns scoped data to instructor.
- **F05:** notification service sends email to provider.

**Request** and **response** flows may carry different data. If an API accepts a course ID but returns email, progress, and personal information, drawing only the request may miss where data is disclosed.

### 3.2. Commonly forgotten storage locations

Beyond the primary database, inspect:

- Application logs, access logs, monitoring tools, and error alerts.
- Caches, queues, dead-letter queues, retry tasks.
- Data warehouses, data lakes, feature stores, search indexes.
- Exported CSV/Excel reports, shared folders, employee devices.
- Backups, snapshots, disaster recovery stores.
- Test data copied from production.
- Storage at vendors and data they generate themselves, such as email delivery logs.
- Inference results, clustering labels, and AI-generated data if linked to individuals.

**Temporary storage may also require governance.** A short-lived queue can still be accessed without authorization or have its content saved in error logs. Expiration of source records does not automatically delete derived data.

### 3.3. Trust and accountability boundaries

Boundaries indicate where trust levels or governance accountability change:

1. **Device → server:** data from clients must be verified; do not trust client-asserted identity or permissions.
2. **Internal service → internal service:** access control and field limitation are needed even within the same organization.
3. **Organization → vendor:** review roles, contracts, purpose, recipients, and safeguards.
4. **Production → testing:** avoid copying real personal data when unnecessary.
5. **One processing region → another region:** may require assessing storage location, access rights, and transfer requirements under applicable law.
6. **Operational system → users/staff:** access control per resource, class, and task.

**A trust boundary differs from a geographic boundary.** A vendor using the same cloud region still has different accountability and permissions; data moving elsewhere cannot be assessed by hostname alone.

## 4. Drawing at multiple levels of detail

A map that is too high-level misses processing locations; a map that is too detailed becomes unreadable. Start from context and expand critical flows.

### 4.1. Level 0 — Business context

Shows which people/entities exchange data with the process.

~~~mermaid
flowchart LR
    U["Learner"] -->|"F01: login, learning activity"| P["Learning Platform"]
    P -->|"F02: display progress"| U
    P -->|"F03: limited report"| T["Instructor"]
    P -->|"F04: minimal notification data"| V["Email Provider"]
    V -->|"F05: notification"| U
~~~

At this level, stores, jobs, and copies are not visible. The diagram helps align on scope and recipient groups, but is **insufficient for data deletion requests**.

### 4.2. Level 1 — Systems and data stores

Expands the platform into core components:

~~~mermaid
flowchart LR
    U["Learner"] -->|"F01"| WEB["Web/Mobile App"]
    subgraph CORE["Services within platform scope"]
        WEB -->|"F02: authenticated request"| API["Progress API"]
        API -->|"F03: valid status"| DB[("Progress store")]
        DB -->|"F04: changes to sync"| Q[("Queue")]
        Q -->|"F05: scoped events"| ETL["Processing job"]
        ETL -->|"F06: progress metrics"| WH[("Reporting store")]
        API -->|"F07: minimal logs"| LOG[("Operational logs")]
        DB -->|"F08: backup"| BAK[("Backup store")]
        WH -->|"F09"| REPORT["Reporting portal"]
        API -->|"F10"| NOTIFY["Notification integration"]
    end
    REPORT -->|"F11: authorized report"| T["Instructor"]
    NOTIFY -->|"F12: minimal delivery payload"| EMAIL["External email service"]
~~~

Clearly describe boundaries: device/user to API, reporting store to instructor, organization to email provider, and access permissions on logs/backups. The diagram does not itself prove that controls exist on connections.

### 4.3. Level 2 — Fields, transformations, and rights

Zoom into the flow from queue to reporting store. Example:

- Input: learner ID, course ID, lesson ID, completion status, timestamp.
- Validation: is the event valid, duplicated, and is the timestamp reasonable?
- Transformation: count completed lessons; compute percentage over course lesson count.
- Output: learner ID, course ID, completed lesson count/percentage, calculation timestamp.
- Storage: reporting store, dashboard cache if any.
- Recipients: instructor authorized per class/course.
- Purpose: display progress to support learning.
- Rights: when the source is corrected, reports must update or recalculate; when data qualifies for deletion, the reporting store must also be reviewed.

Exact fields and calculation rules must be verified against the actual implementation. Tables can remain at the field level rather than putting every column onto the diagram.

## 5. End-to-end example: learning progress data

**Illustrative scope:** progress viewing and certificate issuance, metric synchronization for instructors, sending related notifications, and backups.

### 5.1. Classification of data appearing

| Category | Example | Key considerations |
| --- | --- | --- |
| Identifiers | Learner ID, email. | Internal IDs can still identify indirectly; do not assume anonymous. |
| Learning events | Lesson completion, update timestamp. | Limit granularity and frequency to what is needed. |
| Computed data | Total lessons completed, progress percentage. | Trace back to source and sync after correction. |
| Reports | Progress by class, term. | Check per-class permissions; very small groups may expose individuals. |
| Notifications | Recipient email, minimal content, delivery status. | Provider may create its own logs and copies. |
| Operational | Correlation ID, error status. | Avoid placing tokens, personal content, or full payloads into logs. |
| Copies | Backups, caches, downloaded CSVs. | Need retention schedules and appropriate request-handling paths. |

### 5.2. Flow list matching the diagram

| ID | Source → destination | Data and purpose | Control points |
| --- | --- | --- | --- |
| **F01–F02** | Learner → app → API | Progress update request. | Appropriate notice, server-side authentication and authorization. |
| **F03** | API → progress store | Validated status. | Idempotency/duplicate write protection, write permission limits, integrity. |
| **F04–F05** | Store → queue → job | Events for syncing. | Transfer only needed fields; manage retention and error paths. |
| **F06** | Job → reporting store | Newly generated progress metrics. | Maintain lineage, separate retention schedule, and correction workflow. |
| **F07** | API → logs | Minimal operational events. | Filter sensitive data, restrict access and retention period. |
| **F08** | Progress store → backup | Recovery copy. | Appropriate encryption/permissions, retention, and restore testing. |
| **F09–F11** | Reporting store → portal → instructor | Job-scoped reports. | Class-level authorization, record-level checks, export controls. |
| **F10–F12** | API → integration → email service | Recipient address, notification content. | Vendor assessment, purpose, contract, storage location, and rights requests. |

Add **response** flows, copies, and actual fields after reconciling against the system. For example, if the provider stores email delivery results and returns error codes containing personal information, that flow must also be recorded.

### 5.3. Detailed record for a flow

Visual maps should link to metadata. The YAML example below only illustrates the structure for describing a notification flow and is not approved production data:

~~~yaml
flow_id: F12
name: learning_notification_delivery
source: notification_integration
destination: external_email_provider
data_subject_categories:
  - learner
data_categories:
  - recipient_email
  - minimal_message_content
purpose: deliver_learning_related_notification
trigger: approved_notification_event
transformation: build_message_with_necessary_fields
recipient:
  category: external_service
  legal_role: requires_review
storage:
  at_destination: requires_verification
  retention: follow_approved_schedule
security:
  - authenticated_connection
  - protected_transport
  - scoped_service_credentials
rights_handling:
  identify_access_correction_deletion_paths: true
geographic_processing:
  actual_locations: requires_verification
  transfer_requirements: assess_if_applicable
owner: assigned_notification_service_owner
verification:
  status: pending
  last_verified_at: null
~~~

Fields like "requires_review", "requires_verification", and "pending" must be resolved through actual verification. Do not fill in a legal basis, storage region, or retention period by guesswork just to make the record look complete.

## 6. Eight-step process to build a data flow map

### Step 1 — Define mapping objective and scope boundaries

A good problem statement: "Find every place where **learning progress status and data** are collected, generated, transmitted, stored, and shared to support transparency, rectification, and deletion within applicable scope."

Specify features, data subject groups, data categories, in-scope systems, accountable owners, and required level of detail. If scope is too broad, split into smaller workflows and link them via shared systems.

### Step 2 — List nodes and involved parties

Interview product, engineering, operations, support, data, security, and privacy teams; gather system catalogs, connections, stores, analytics tools, outsourced services, and manual export processes.

Do not only ask "what is the main database?". Ask additionally: **where are error logs**, which SDKs collect events, which scheduled jobs run, do staff export files to laptops, do copies in test environments exist, and when a partner service is discontinued does data remain on their side?

Output: list of nodes, node types, and **owners**.

### Step 3 — List and assign IDs to flows

For each source–destination pair, determine transfer direction and assign a stable flow ID; record fields or data types, purpose, trigger condition, frequency, relative volume, and transformations.

For example, an API named "track" does not prove it sends only lesson status; it might include device ID, URL, exact timestamp, or full payload. Reconcile against actual configuration and behavior.

### Step 4 — Draw stores and copies

Add primary databases, durable queues, caches, logs, analytics data, training stores, exports, backups, and vendor systems. Draw **error-handling, retry, and recovery** flows, as they can create new copies.

Distinguish **data no longer displayed**, **deleted from primary store**, and **related copies handled**. These states are not the same.

### Step 5 — Attach purpose, accountability, and boundaries

Each flow needs a processing purpose, recipients, locations or transfer conditions requiring review, organizational roles, minimal data, safeguards, retention schedule, and rights execution path. Distinguish **who is authorized to operate the system** from **who has authority to use data for a new purpose**.

**Do not infer legal roles solely from a technical diagram.** A vendor's or recipient's responsibility must be evaluated based on actual activities, contracts, and applicable law.

### Step 6 — Walk through a sample transaction

Use a test account or synthetic data to verify the flow:

1. Submit a valid lesson completion event.
2. Locate the record at the API and progress store.
3. Trace the sync queue/job.
4. Check metrics generated in the reporting store.
5. Check whether content shown to the instructor is properly scoped.
6. Find related logs, caches, exports, and copies.
7. Simulate correcting the status and verify whether dependent systems update.
8. Describe the handling path if a data subject makes a valid deletion request.

A walkthrough uncovers flows omitted by old docs or interviews.

### Step 7 — Verify each flow

System owners reconcile the map against API configs, event schemas, jobs, storage metadata, vendor lists, export mechanisms, and operational runbooks; use real data only when authorized and necessary.

Statuses can be assigned:

| Status | Meaning |
| --- | --- |
| **Verified** | Has an accountable owner and evidence matching current implementation. |
| **Needs verification** | Newly identified flow lacking sufficient information or reconciliation. |
| **Changing** | Undergoing changes to fields, purpose, recipients, or architecture. |
| **Decommissioned** | No longer transmitting new data; residual copies or access permissions must still be checked. |

"Drawn" does not mean "verified". If recipient retention is unknown, mark **unverified** and assign someone to clarify.

### Step 8 — Turn gaps into actions

The map must lead to concrete decisions:

- Remove unnecessary fields, events, or collection flows.
- Assess purpose, processing basis, transparency, and recipients for new flows.
- Add controls on access, transmitted data, logs, or exports.
- Establish retention schedules for stores, copies, and inferred data.
- Complete paths for correction, deletion/restriction, and recovery.
- Initiate or update a PIA/DPIA when risk levels or applicable conditions require.

Each item should have an **owner, priority, and completion criteria**. Fixing lines on a diagram without addressing risky flows does not improve privacy.

## 7. Risks commonly surfaced by mapping

### 7.1. Out-of-purpose data usage

Operations collects progress to support learners; another team wants to copy it to a marketing system. On the diagram, a new path appears from the progress store to a partner.

Ask: has the new purpose been assessed, what data is truly needed, how will the recipient use it, what notice and choices apply, and can less individually linked statistics be sent instead?

### 7.2. Manual exports turning into new data stores

A dashboard allows staff to export CSVs, which are then emailed and kept in shared folders. If the map only draws "database → dashboard", the actual path includes "dashboard → CSV → staff machine → email/folder".

Export permissions, fields, recipients, storage locations, and copy disposition schedules must be managed. Do not assume data leaving the database leaves accountability scope.

### 7.3. Inferences derived from observed data

From access events, the system creates a "dropout likelihood" score. When linked to a learner ID, it can be personal data, even though it is a prediction and may be inaccurate.

Draw **inputs → processing → score/label → usage locations**, attaching purpose, reliability, usage limits, consequences, retention schedule, and handling when source data is wrong.

### 7.4. Error flows leaking or retaining data longer

A queue only needs to hold events briefly, yet error records containing full payloads are shipped to a monitoring tool with a much longer retention schedule.

Draw error and log branches, filter excess data, define access permissions and separate retention schedules. These are often **flows invisible in business diagrams**.

### 7.5. Vendors retaining data and ancillary outputs

An email service may store recipient addresses, message bodies, delivery statuses, error codes, or support requests. Assess what the vendor actually receives, how long they keep it, who has access, and how personal data requests are handled where applicable.

When unverified, record an **information gap** rather than asserting that data has been deleted or never leaves a region.

## 8. Data flow maps across the entire data lifecycle

The map connects **initial design decisions** with responsibilities after data is put into use.

| Stage | How to use the map |
| --- | --- |
| **Purpose specification** | List the purpose of each flow and generated outputs. |
| **Minimization** | Spot forms, SDKs, logs, APIs, or copies receiving more data than needed. |
| **Transparency** | Identify data categories, purposes, and recipients needing appropriate explanation. |
| **Use** | Limit systems/departments accessing data to the right role and right data. |
| **Sharing** | Identify internal transfers, partner transfers, and location-related processing conditions. |
| **Retention** | Apply schedules per store, derived data, logs, caches, exports, and backups. |
| **Correction** | Find calculations, reports, or labels depending on inaccurate data. |
| **Deletion/restriction** | Know which systems and recipients must be reviewed when fulfilling valid requests. |
| **Impact assessment** | Analyze necessity, risks, safeguards, and accountable owners. |

### 8.1. Data access requests

When an individual requests access to personal data under applicable rights, the map helps the team find systems to query: accounts, progress, reports, logs, inferred data, and support systems.

The map **does not by itself determine that all data must be provided**. Requester identity, scope of rights, exceptions, and third-party data still need verification.

### 8.2. Rectification requests

If a learner proves a lesson was completed while data shows "incomplete", fixing the source store may not suffice. Reports, caches, and recommendation scores may still rely on the old state.

~~~mermaid
flowchart TD
    R["Valid rectification request"] --> A["Verify source record"]
    A --> B["Update per procedure"]
    B --> C["Consult data flow map and lineage"]
    C --> D["Recalculate dependent outputs if needed"]
    C --> E["Update caches, reports, indexes"]
    C --> F["Review related systems and recipients"]
    D --> G["Verify results, respond"]
    E --> G
    F --> G
~~~

Distinguish **rectifying source data** from **reviewing the appropriateness of inferred results**. A prediction has no absolute "correct answer"; where appropriate it may need to be flagged as stale, recomputed, or restricted from use rather than manually overwritten with an arbitrary value.

### 8.3. Erasure or restriction requests

Paths on the map help identify:

1. Primary source and related tables.
2. Derived data: metrics, labels, behavioral profiles, individually linked reports.
3. Caches, queues, search indexes, logs, and exports.
4. Systems/partners receiving data along with related processing conditions.
5. Backups and re-applying deletion/restriction states upon restore.

Do not claim **immediate deletion of every copy** without checking architecture and retention obligations. Deletion depends on statutory rights, exceptions, and valid procedures; the map helps show where to evaluate, where processing occurred, and where items remain.

### 8.4. Purpose or vendor changes

Adding an SDK, new field, email provider, AI pipeline, or storage region can create **new flows or new recipients**. Every change requires reviewing the map and privacy decisions.

An illustrative workflow:

~~~text
If a change introduces:
    - new personal data or features;
    - a new purpose or new prediction;
    - a new system, store, copy, or recipient;
    - a new processing region or transfer condition;
    - a new retention, correction, or deletion method;
then:
    update the map and metadata;
    assess privacy and information security;
    assign gap remediation before release.
~~~

## 9. Using the map for privacy impact assessment

Privacy impact assessments (PIA/DPIA depending on applicable framework) require understanding actual data and processing activities. The map especially supports analysis involving **sensitive data, behavioral monitoring, children's data, profiling, complex sharing, or high-impact decisions**.

| Observation on the map | Assessment question | Controls to consider |
| --- | --- | --- |
| SDK sends many events | Is every signal necessary for the purpose? | Reduce fields, lower frequency, disable unneeded flows. |
| Merging multiple sources | Can sensitive info be inferred or individuals re-identified? | Limit sources, purposes, granularity, and access rights. |
| Job generates predictive scores | Are scores accurate, appropriate, and how do they affect people? | Check quality, explainability, human review process. |
| Exporting data to partner | What are the recipient, role, contract, and processing conditions? | Review contract, basis, transparency, sharing limits. |
| Analytics store and backups | How long are these copies kept? | Purpose-based retention, verify permissions and restore handling. |
| Flow across trust boundary | Who can read/modify data in transit? | Authentication, authorization, encryption, key management. |
| Deletion path missing targets | Are requests handled across all related systems? | Assign owner, add deletion flow, verify results. |

**Do not infer legal roles solely from technical arrows.** A vendor may process on instructions or hold another role depending on actual activities, contracts, and law. Processing basis, notice obligations, transfer conditions, and PIA/DPIA thresholds must be determined by actual context.

Assessment outcomes should lead to **concrete changes**: removing redundant flows, minimizing fields, restricting recipients, setting retention schedules, protecting exports, or completing rights handling. Record owners and deadlines; do not treat "a map has been drawn" as a risk-reduction outcome.

## 10. Maintaining the map as a living document

A data flow map can go stale as soon as a team adds an analytics tool, changes a pipeline, modifies logging, or switches vendors. Change management mechanisms are needed:

- **Business owner** confirms purpose, recipient groups, necessity, and retention schedule.
- **Technical owner** confirms APIs, stores, queues, logs, SDKs, jobs, and deployment configuration.
- **Security/privacy lead** reviews risky flows or significant changes.
- **Stable flow IDs** link maps, metadata tables, decisions, and open issues.
- **Verification date/version** shows what point in time the diagram reflects.
- **Pre-release review gate** when adding fields, integrations, recipients, purposes, or sharing flows.
- **Post-incident or missed-rights-request review** to fix both the map and operational procedures.

### 10.1. Metadata template for a map

~~~yaml
map_id: learner_progress_flow
scope: learner_progress_and_related_reports
version: 1
business_owner: assigned_product_owner
technical_owner: assigned_engineering_owner
privacy_review_status: pending
systems:
  - id: progress_api
    type: processing_service
  - id: progress_db
    type: primary_data_store
  - id: analytics_job
    type: transformation_service
  - id: reporting_db
    type: derived_data_store
  - id: email_provider
    type: external_recipient
flows:
  - id: F03
    from: progress_api
    to: progress_db
    purpose: maintain_authorized_completion_status
    categories: [learner_id, course_id, lesson_id, status]
    retention_ref: approved_progress_data_schedule
  - id: F06
    from: analytics_job
    to: reporting_db
    purpose: create_progress_reports
    categories: [learner_id, course_id, completion_summary]
    rights_handling: update_after_source_correction_if_applicable
  - id: F12
    from: progress_api
    to: email_provider
    purpose: deliver_approved_notifications
    categories: [recipient_email, minimal_message_content]
    recipient_review: required
last_verified_at: null
review_trigger:
  - new_field
  - changed_purpose
  - new_provider
  - new_storage_or_retention_rule
~~~

This template only illustrates **how to document**. Fields such as "pending", "required", and "null" require human verification before using the map for approval; the example does not reflect a real system.

### 10.2. Quality criteria

A map is **fit for the defined assessment purpose** when:

1. Scope, accountable owners, and review date are clear.
2. Collection sources, processing systems, stores, recipients, and critical flows are included.
3. Each flow has an ID, data categories, purpose, and origin/destination.
4. Personal data, derived data, and boundaries are marked.
5. Meaningful caches, logs, exports, and backups are not omitted.
6. Paths exist to trace sources and handle rectification/deletion rights within scope.
7. It has been reconciled against evidence sources and system owners.
8. Unverified parts have a status and an accountable owner.
9. An update workflow exists when actual changes occur.

It is unnecessary to draw **every network packet**. Granularity must be sufficient to answer privacy questions and manage risks appropriate to the feature under review.

## 11. Common errors

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Drawing only network architecture. | Unknown personal data or purpose per flow. | Record data, purpose, and recipients on arrows. |
| Ignoring logs and SDKs. | Fails to identify collection sources or sensitive stores. | Inventory events, logs, error paths, and monitoring tools. |
| Omitting inferred outputs. | Misses behavioral profiles, scores, and usage locations. | Attach input–transformation–output lineage. |
| Grouping all vendors as "cloud". | Cannot distinguish roles, sharing conditions, retention periods. | Separate services and recipients to the extent needed for assessment. |
| Treating internal IDs as anonymous. | Misjudges re-identification risk. | Check linkability to people and auxiliary data. |
| Treating primary DB deletion as complete deletion. | Caches, reports, exports, backups still retain data. | Map storage points and handling for each copy. |
| Drawing only automated flows. | Misses CSVs, emails, manual operations. | Interview operations and support teams. |
| Guessing retention/processing locations. | Map presents false certainty. | Mark as needs verification and assign someone to clarify. |
| Failing to update the map after changes. | Decisions made on stale data. | Tie map review to releases and vendor changes. |

## 12. Hands-on exercise: discovering an omitted flow

A team discovers that every night a scheduled job exports data from the progress store to a third-party analytics tool. The file contains learner ID, email, total active time, and a predicted "needs support" score. This flow has never appeared on any diagram.

### 12.1. What needs to be investigated

- Which job runs, who manages it, and when is it triggered? Is it actually active?
- Which fields does the file contain; is there inferred data or sensitive information?
- What is the purpose of creating the file and using it at the vendor?
- Can email be removed and aggregate statistics used instead of per-person data?
- Where is data stored, who can download it, what is the retention period, and where does actual processing occur?
- Have sharing rights or basis been assessed, and do notices reflect the activity?
- When a learner has data validly rectified or deleted, how are the file and transmitted data handled?
- Can the flow be paused or minimized during assessment?

### 12.2. Expanding the diagram

~~~mermaid
flowchart LR
    DB[("Progress store")] -->|"F13: scheduled read"| JOB["Export job"]
    JOB -->|"F14: CSV file"| EXPORT[("Export store")]
    EXPORT -->|"F15: external transfer"| EXT["Analytics service"]
    JOB -->|"F16: minimal run status"| LOG[("Operational logs")]
    EXT -. "F17: outputs if any, needs verification" .-> USE["System using outputs"]
~~~

Arrow F17 is marked **unverified**. Do not assert that the third party sends results back without evidence. After checking actual behavior, update the diagram and corresponding metadata table.

### 12.3. Expected outcome

The output is not merely a diagram with new arrows. It must include flow owner, data, purpose, sharing conditions, recipients, storage locations, retention period, access protection, and rights handling. If an inappropriate processing flow is found, assign remediation actions or stop/restrict the flow through the appropriate process.

## 13. Knowledge self-check

**Question 1.** An application diagram only shows browser, API, and database. The team says that is enough to fulfill all deletion requests. What else do you ask?

**Hint:** Are there analytics, caches, queues, logs, exports, backups, inferred data, or partners? Are retention schedules, exceptions, and request-handling paths established at those points?

**Question 2.** A vendor name appearing on the diagram is enough to know their legal role and sharing basis—true or false?

**Hint:** Not yet. Must evaluate contracts, actual activities, purposes, roles, and applicable law. The diagram helps locate processing points; it does not determine legal authority.

**Question 3.** Why must the completion percentage calculation step be represented, even if it is just a simple division?

**Hint:** The percentage is derived data potentially linked to an individual; need to know its source, calculation, freshness, storage location, and what happens when source data is corrected.

**Question 4.** An SDK lacks clear documentation on transmitted fields. Can you mark it "verified"?

**Hint:** No. Mark status as "needs verification", assign an owner, and define a method to inspect actual configuration/behavior before relying on conclusions.

**Question 5.** Does finishing the map mean privacy is already ensured?

**Hint:** Not yet. Must still check purpose, basis, minimization, transparency, recipients, information security, retention, data subject rights, and actual risk-mitigation measures.

## 14. Checklist

- [ ] Scope, mapping objective, owner, version, and review date are defined.
- [ ] Data subject groups and personal data categories are identified, including observed/inferred data.
- [ ] Collection sources included: forms, APIs, SDKs, webhooks, import files, and third-party sources.
- [ ] Processing systems, stores, caches, queues, logs, exports, backups, and generated data are included.
- [ ] Every arrow has clear direction, ID, data categories, and purpose.
- [ ] Trust, organizational, and processing-region boundaries are included where relevant.
- [ ] Recipients, roles, sharing, and transfer conditions are appropriately assessed.
- [ ] Access permissions, safeguards, and retention metadata are included.
- [ ] Data lineage or a trace path from source to derived outputs is included when needed.
- [ ] Rectification, deletion/restriction, dependent systems, and backup restoration have been considered.
- [ ] At least one end-to-end flow has been verified and necessary evidence sources reviewed.
- [ ] Unclear items are flagged with owners and clarification plans.
- [ ] Risk remediation actions, change management, and next review triggers are defined.

## 15. Takeaways

A **data flow map** shows through which systems and recipients data is **collected, created, transmitted, processed, stored, and shared**. It must combine **nodes, arrows, boundaries, data stores, and metadata**, while linking to the data inventory, data lineage, and record of processing activities when needed.

A usable map must be **verified against real systems, clearly mark uncertainties, and be maintained upon change**. Especially, do not overlook logs, exports, inferred data, vendors, and backups—the places most easily forgotten when someone requests to correct or delete data.

In **SECURITY_DATA_PROTECTION_PRIVACY**, data flow mapping is the foundation of **Privacy by Design**: understanding where data goes and what it generates in order to minimize collection, explain transparently, govern sharing, retain, delete, and assess privacy impacts across the entire lifecycle.
