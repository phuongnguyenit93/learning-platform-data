# Mapping Data Across Service Boundaries

> **Chapter:** Data Discovery and Mapping  
> **Scope:** Identifying, describing, and controlling personal data as it moves across boundaries between software services, data stores, event queues, operational teams, and external vendors. This lesson is part of protecting privacy across the entire personal data lifecycle.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **service boundary** is and why privacy must be tracked on every data flow crossing that boundary.
2. Distinguish **service map**, **Data Flow Diagram (DFD)**, **data inventory**, **data lineage**, and record of processing activities; know how to combine them into a usable map.
3. Compile a complete list of **ingress points, egress points, copies, and destinations** of personal data via APIs, event buses, databases, logs, caches, analytics stores, backups, and outsourced services.
4. Specify **processing purpose, data fields, data subjects, sender, recipient, processing location, applicable basis and conditions, retention period, owner, and controls** for each flow.
5. Use the data map to design **Privacy by Design**, data minimization, transparency, data subject rights handling, and privacy impact assessments.
6. Organize ongoing map maintenance to reflect architectural changes and detect unintended data flows.

## 1. What is a service boundary and why does crossing it create risk?

A **service boundary** is a boundary of responsibility or control of a software component. It may lie between two microservices, between frontend and backend, between transactional and analytics systems, or between an enterprise and an external vendor.

Example in an online learning platform:

- `Account Service` stores account profiles and emails.
- `Learning Service` stores learning progress.
- `Recommendation Service` suggests courses using authorized data.
- `Analytics Service` receives events to produce operational statistics.
- `Notification Service` sends requests to an email provider.

When `Learning Service` sends `learner_id`, `course_id`, and `completion_time` to `Analytics Service`, the data has **crossed a service boundary**. The recipient may have a different business owner, purpose, access mechanism, and retention duration than the sender.

Boundaries do not necessarily align with a host, Kubernetes namespace, or VPC. Two services running in the same cluster can still serve two distinct processing purposes. Conversely, a service distributed across multiple clusters may be one logical component yet have multiple data stores and jurisdictions to review.

**Key point:** transmitting data across a boundary is not automatically wrong. The issue is whether the organization **knows the exact flow, proves necessity, limits scope, and controls the entire lifecycle**.

### Security and privacy protections at every boundary

| Question | What security typically examines | What privacy also needs to examine |
| --- | --- | --- |
| Who calls the service? | Authentication, mTLS, OAuth, service identity | Is the caller authorized to process this data for the current purpose? |
| Is data safe in transit? | TLS, signatures, anti-eavesdropping, integrity checks | Are too many fields sent or is data sent to an unneeded recipient? |
| What can the recipient access? | ACLs, RBAC/ABAC, scopes, and network policies | Are purpose limitation, retention limits, and corresponding rights requests enforced? |
| Can it be logged? | Audit trail, errors, and tracing | Do traces/logs inadvertently copy emails, tokens, or sensitive data? |
| Can it be resent on error? | Retries, idempotency, queues, DLQ | How long are copies kept in queues, DLQs, caches, and retry histories? |
| Is it transferred to another vendor? | Key management, security contracts, connection checks | Have users been properly informed, and have processing basis/recipients and data obligations been defined? |

A system can use mTLS, strict authentication, and full transport encryption, yet still have a privacy issue if it copies learner profiles to many services when each service only needs a couple of fields.

## 2. How does a data map differ from an architecture diagram?

Related artifacts are often used side-by-side:

| Tool | Primary question answered | What is missing if used alone |
| --- | --- | --- |
| **Service map** | Which services depend on and communicate with each other? | Does not necessarily list data fields, purposes, or retention durations. |
| **Data Flow Diagram (DFD)** | Which processes, stores, actors, and trust boundaries does data traverse? | Can remain overly generic if labeled only "user data". |
| **Data inventory / data catalog** | Which datasets exist, where are they, who owns them, and how sensitive are they? | Does not fully show transmission directions and resulting copies. |
| **Data lineage** | Which data was transformed from which sources and goes to which data products? | May omit purpose, processing basis, and data subject rights. |
| **Record of processing activities** | Purpose, data/subject categories, recipients, retention, and related safeguards? | Often lacks operational details like topics, endpoints, queues, logs, and actual systems. |

A useful **cross-boundary data map** needs to connect these perspectives. It can be represented as a **directed graph**:

- **Nodes** are places processing or storing data: services, applications, databases, data warehouses, topics, partners, backups.
- **Edges** are concrete flows between two nodes: HTTP requests, gRPC, events, ETL syncs, CSV exports, webhooks, direct data-store access.
- **Edge labels** describe data fields and categories, purpose, transfer conditions, frequency, controls, owner, and retention.
- **Node attributes** describe deployment region, operator, stored datasets, retention period, role, and safeguards.

**Simply drawing "Service A → Service B" is insufficient** if viewers do not know what personal data traverses that arrow.

## 3. Identifying what counts as personal data across services

The map must cover both direct and indirect identifiers. In a learning system, all of the fields below require contextual assessment:

| Category | Example fields | Mapping notes |
| --- | --- | --- |
| Direct identifiers | `full_name`, `email`, `phone` | Easily identifies individuals; limit sprawl to unneeded services. |
| Internal identifiers | `user_id`, `learner_id`, `account_ref` | Can link to profiles or multiple events of the same individual. |
| Device/session identifiers | `device_id`, cookie ID, IP address, session ID | Not inherently anonymous; assess linkability. |
| Usage data | `course_id` with `learner_id`, view timestamp, progress, quiz scores | Can reflect an individual's behavior, ability, habits, and schedule. |
| Inferred data | Recommendation scores, dropout risk, behavioral segments | Derived outputs that can continue to be personal data. |
| Contextually sensitive data | Health, biometrics, financial, or sensitive data categories under applicable law | Can increase impact level and processing obligations. |
| Metadata | Trace ID tied to account ID, URL containing email, headers, error messages | Often enters logs or monitoring tools outside business paths. |

**Pseudonymization is not anonymization.** If `learner_id` can join with a profile table, event data carrying that ID remains linkable to the learner. Hashing an email address does not automatically eliminate identifiability, as it can be matched against predictable email lists.

**Aggregate data** reduces granularity in many cases, yet very small group statistics or combined queries can allow individuals to be inferred. When labeling "aggregated" on a map, also record group-size thresholds, query controls, and disclosure controls if any.

## 4. Architecture Example: A Learner Moving Through Multiple Services

Suppose a learner logs in, completes a lesson, and receives a reminder email. A high-level service diagram might look like this:

~~~mermaid
flowchart LR
    U["Learner<br/>Web/Mobile"] --> GW["API Gateway"]
    subgraph CORE["Core services"]
      ACC["Account Service"] --- ACCDB[("Account DB")]
      LEARN["Learning Service"] --- LEARNDB[("Learning DB")]
      EVT["Event Broker"] --- DLQ[("Dead-letter Queue")]
      NOTI["Notification Service"]
    end
    subgraph ANALYSIS["Internal analytics"]
      ANA["Analytics Consumer"] --> WH[("Analytics Warehouse")]
      REC["Recommendation Service"]
    end
    subgraph OUTSIDE["External processor"]
      MAIL["Email Provider"]
    end
    GW -->|"Auth / scoped profile"| ACC
    GW -->|"View and complete lesson"| LEARN
    LEARN -->|"learning.completed"| EVT
    EVT -->|"Events for reporting"| ANA
    EVT -->|"Notification events"| NOTI
    NOTI -->|"Email + template"| MAIL
    REC -->|"Purpose-approved data"| LEARN
    ACC -->|"Minimal contact info"| NOTI
~~~

This diagram clarifies functional relationships but **is not yet a complete privacy map**. It must be expanded with: which fields cross each edge, why, what basis applies, where copies exist, and corresponding retention/deletion policies.

For example, when `Learning Service` emits `learning.completed`, consumers may receive the same payload. If the payload contains the entire learner profile, every consumer becomes a recipient of redundant data. Adding another consumer to the broker expands processing scope without touching signup APIs or source databases.

### 4.1. Field-level flow map

| Flow ID | From → To | Channel / trigger | Fields traversing | Primary purpose | New copy or storage location |
| --- | --- | --- | --- | --- | --- |
| F01 | Client → Gateway → Account | HTTPS on login | Account ID and required auth credentials | Session authentication | Auth session; minimal logs |
| F02 | Client → Gateway → Learning | HTTPS on lesson completion | `learner_id`, `lesson_id`, `completed_at` | Record progress | Learning DB |
| F03 | Learning → Event Broker | Event `learning.completed` | Learner ref, lesson ref, completion time | Broadcast status to approved consumers | Topic; possible retry/DLQ |
| F04 | Broker → Analytics | Topic consumer | Minimal event field set | Course completion reporting | Staging store and warehouse |
| F05 | Broker → Notification | Topic consumer | Learner ref, event type, course ref | Build service notification | Outbound send queue/outbox |
| F06 | Account → Notification | Internal API on send need | Email and required notification preferences | Determine address and send eligibility | Short-lived cache if truly needed |
| F07 | Notification → Email Provider | HTTPS send API | Email address, template, and minimal variables | Send course-related email | Vendor systems; possible events/logs |
| F08 | Services → Observability | Logs/metrics/traces | Trace ID, error status, and minimal metadata | Monitoring and incident response | Log/trace stores |
| F09 | Database → Backup | Scheduled backup | Data copies within approved scope | Disaster recovery | Backups/snapshots in defined region |

Flows F08 and F09 rarely appear on business service maps, yet may contain personal data. A complete map must document them alongside analytics, event, and integration flows.

### 4.2. Processing boundaries differ from trust boundaries

A **service boundary** shows who owns data and usage conditions. A **trust boundary** shows data moving between zones with different trust levels, identities, or administrative control. A **legal/geographic boundary** may arise when data transfers to another country, processing region, or vendor.

One edge can cross multiple boundary types simultaneously. For example, `Notification Service → Email Provider` typically exits the organization, involves third-party access, carries distinct processing conditions, and may trigger cross-border transfer obligations. Using TLS solves only part of transmission security.

## 5. What metadata must each flow on the map have?

A map is only useful for privacy verification when it carries enough metadata to trace every path.

| Metadata field | Meaning and verification questions |
| --- | --- |
| `flow_id` | Stable identifier linking diagrams, tables, tickets, and reviews. |
| `source` / `destination` | Sender/receiver points and both owners; does it cross organizational boundaries? |
| `interface` | API endpoint, queue/topic, webhook, batch, CDC, export, or other mechanism. |
| `trigger` / `frequency` | When is data transmitted? On demand, real-time, or scheduled? |
| `subject_type` | Whose data: learners, instructors, visitors, employees...? |
| `fields` / `classification` | Specific fields, sensitivity, direct/indirect identifiers, and inferred data. |
| `purpose` / `processing_basis` | Why the recipient needs data and which processing basis applies per approved assessment? |
| `recipient_role` | Does the recipient process on instructions, independently decide purpose, or hold another role per applicable rules? |
| `storage_and_copies` | Recipient storage, caches, retries, logs, DLQ, copies, and related analytics stores. |
| `retention` / `deletion` | Retention rule, expiration event, deletion/anonymization handling, and valid exceptions. |
| `jurisdiction` / `location` | Processing region, backups, and potential transfers across countries/regions. |
| `technical_controls` | Access controls, encryption, payload filtering, monitoring, key management, query controls. |
| `transparency_and_rights` | Notice/contact content and rights-execution mechanisms relevant to the flow. |
| `owner` / `evidence` / `last_verified` | Accountable owner, verification evidence, and review date/trigger. |

Not every organization needs the exact same form, yet **missing source, destination, data categories, purpose, or storage locations** typically renders a map insufficient to answer real requests.

**Note:** `processing_basis` must reflect an appropriate assessment under applicable law, never defaulting to "consent" for every flow. A mandatory operational purpose and an optional advertising purpose may have different bases and control mechanisms.

### Example document describing an edge

~~~yaml
flow_id: F03
source:
  service: learning-service
  owner: learning-engineering
destination:
  service: learning-event-broker
  topic: learning.completed.v1
interface: asynchronous_event
trigger: lesson_completion
subject_type: learner
data_fields:
  - name: learner_ref
    classification: pseudonymous_identifier
    required: true
  - name: lesson_ref
    classification: learning_activity
    required: true
  - name: completed_at
    classification: activity_timestamp
    required: true
purpose: synchronize_learning_completion
processing_basis: refer_to_approved_processing_record
consumers:
  - analytics-consumer
  - notification-consumer
copies:
  - broker_topic
  - broker_retry_queue
  - broker_dead_letter_queue
retention: refer_to_approved_event_retention_policy
deletion: linked_to_learner_deletion_workflow
transmission_control: authenticated_and_encrypted
privacy_controls:
  - no_email_or_full_profile_in_event
  - limit_consumer_permissions
  - review_new_consumer_before_subscription
owner: learning-product-owner
review_trigger:
  - new_event_field
  - new_consumer
  - new_processing_purpose
~~~

This is a **governance record template**. Values like `refer_to_approved_event_retention_policy` are placeholders where real policies must be filled in; YAML does not by itself enforce processing limits, rights, or retention durations. Topic, field, and consumer names are illustrative assumptions.

## 6. Mapping Process from Discovery to Verification

### Step 1 — Finalize survey scope, data subjects, and purpose

Define which journeys fall within survey scope: registration, authentication, learning, payments (if any), reporting, notifications, support, data export/deletion, and recovery. Specify corresponding **data subjects** and which system is the starting point.

Do not start solely from a database table list, as data may appear in client-side SDKs, application logs, support tools, analytics stores, or vendors without direct database access.

### Step 2 — List nodes and accountable owners

Inventory services, frontends, gateways, identity providers, databases, object storage, caches, queues, topics, consumers, batch jobs, warehouses, BI dashboards, monitoring tools, backups, and third parties. For each node, record:

- Function and technical/business owners.
- Deployment region, operational permissions, processing jurisdiction.
- Personal datasets or copies that may be stored.
- Who can access and under what conditions.
- Retention policy and disposition workflow when data is no longer needed.

Do not assume an "intermediary passthrough service" stores no data; it may log, retry, or cache.

### Step 3 — Find every data transmission edge

Use appropriate evidence sources within authorized scope:

- OpenAPI/gRPC contracts and request/response schemas.
- Publishers/consumers of events, topics, queues, webhooks, and CDC.
- Frontend/mobile SDKs, telemetry events, and analytics tools.
- Scheduled jobs, ETL/ELT, CSV exports, support workflows, partner webhooks.
- API gateway configs, service meshes, service permissions, outbound proxies.
- Data catalogs, vendor contracts, environment configs, minimal traffic logs.
- Backup/restore procedures, test environments, diagnostic copies, and log stores.

**Check the return direction too.** API responses may contain more personal data than requests. A read-only query can also create copies in caches or downloadable exports.

### Step 4 — Record individual fields and purposes per edge

Do not describe payloads with vague phrases like "profile data". List key fields, classifications, individual linkability, purpose, and necessity criteria. If a recipient only needs to know a lesson was completed, do not transmit the entire profile.

A field may serve multiple purposes, but each purpose must be identified and evaluated. For example, `completed_at` serving progress updates does not automatically permit using it to build ad behavioral profiles.

### Step 5 — Trace branches and secondary copies

When a service receives data, keep asking:

1. Which DB, cache, file, log, trace, metric, or message history does it write to?
2. Does it forward data to another API, emit new events, or write to a warehouse?
3. Are there retries, dead-letter queues, outboxes, replays, snapshots, or backups?
4. Do test environments, manual exports, or support tools access it?
5. When source data is deleted/updated, do these copies receive corresponding changes?

One request can **fan out** to many services. The map must trace each branch to its termination point, including those outside the organization.

### Step 6 — Validate against owners and live flows

Reconcile design against system behavior within valid observation scope. For example, the API schema says three fields, yet middleware logs the full request URL containing email; or the event broker lets a new consumer read a topic before docs are updated.

Use **schemas, configs, and controlled traffic evidence** rather than arbitrarily copying payloads with real data into survey docs. When examples are needed, use synthetic or dummy data.

### Step 7 — Assess appropriateness and risks at each boundary

For each edge, check necessity, purpose/basis, transparency, rights, recipients, location, and retention duration. Combine security threat modeling with assessment of impact on individuals. Flows with unclear purpose or uncontrollable copies must be logged as issues for remediation.

### Step 8 — Approve and operationalize the map

Link `flow_id` to design docs, owners, and code/config changes. Set mandatory re-assessment triggers when adding sensitive fields, consumers, topics, vendors, storage regions, or processing purposes.

### Step 9 — Maintain the map over time

The map is a **living document**. Periodically check discrepancies between documentation and reality, especially in analytics services, observability infrastructure, partner integrations, and restore workflows. A map created once and forgotten quickly loses value.

## 7. Transmission Paths Easily Missed

### 7.1. Event buses and multiple consumers

A `learner.completed` event with just three fields can be subscribed to by five consumers. The number of **recipients** grows from one to five without the publisher necessarily knowing. Every consumer must appear in the map with its purpose, subscription permissions, storage, retention, and rights handling.

**Minimal payloads** limit sprawl: if consumers only need a reference ID and status, omit email or full name from the event. Services needing contact info can call a dedicated service subject to evaluated permissions and purposes.

### 7.2. Retries, dead-letter queues, and replay

When a consumer fails, messages may be retried or sit long-term in a DLQ. These remain **copies of personal data** readable by operators. Configure TTLs, access permissions, error handling workflows, deletion when retention conditions expire, and test effects of replaying old events.

If a learner's deletion request has been fulfilled, replaying an old event must not accidentally recreate the profile. Consumers need rules checking current state or applying deletion/restriction events per approved design.

### 7.3. Logs, tracing, APM, and monitoring tools

Observability tools typically receive `trace_id`, routes, headers, URLs, and errors. A trace can connect a client request across services; if the trace links to an account, it can carry personal data even without the learner's name.

Avoid logging tokens, session IDs, request bodies, detailed learning results, and sensitive info. Manage filtering configs, access permissions, retention limits, and third-party-operated observability tools.

### 7.4. Shared databases and direct access

Two microservices reading one database blur ownership boundaries. If `Analytics Service` directly queries `Account Service`'s profile tables, record a **direct-access edge**, its purpose, and read field set; do not omit it just because no network API sits between them.

Where possible, separate least-privilege access via explicit interfaces or field-scoped derived datasets. Architectural changes must weigh both consistency and verifiability.

### 7.5. Data warehouses and BI tools

ELT/CDC can replicate data from multiple sources and join it into richer profiles. A warehouse is not a "terminal destination" if it feeds datasets, dashboards, CSVs, notebooks, or ML models. The map must record **sources, transformations, end users, and re-identification potential**.

### 7.6. External vendors and cross-region transfers

An email tool may store payloads, send history, bounces, click tracking, and error logs. A support vendor may copy ticket contents. Identify actual recipients, subprocessors if any, storage locations, contract terms, and ability to coordinate data requests.

Transferring data across countries/regions may trigger distinct legal obligations; do not infer from the primary database region name that all copies, logs, or backups reside in the same region.

### 7.7. Backups, snapshots, and temporary copies

Backups, debug exports, and test environments may outlive deletion in the active database. Include them as nodes on the map, documenting expiration mechanisms and access restrictions. When restoring old backups, workflows must reconcile so as **not to resurrect** validly deleted or restricted data.

## 8. How to Minimize Data Crossing Service Boundaries

### 8.1. Anti-pattern: passing the entire object

Suppose `Notification Service` only needs an email address and template ID, yet `Account Service` returns the full object:

~~~json
{
  "learnerId": "demo-100",
  "displayName": "Illustrative Learner",
  "email": "learner@example.invalid",
  "phone": "0000000000",
  "dateOfBirth": "2001-01-01",
  "lastLoginIp": "192.0.2.10",
  "learningPreferences": ["security", "privacy"]
}
~~~

The data above is completely fictional; sensitive field names merely illustrate **excess payload scope**. For sending notifications, the service does not need `phone`, `dateOfBirth`, `lastLoginIp`, or full learning preferences.

### 8.2. Better pattern: purpose-scoped contract

~~~json
{
  "recipient": "learner@example.invalid",
  "templateId": "course-reminder",
  "templateData": {
    "courseTitle": "Illustrative Course"
  }
}
~~~

From a privacy standpoint, send only needed fields, identify the recipient, and support opt-out/suppression where applicable. From a security standpoint, restrict authorized callers, encrypt transit, and avoid logging email payloads unnecessarily.

### 8.3. Controlled use of references

An event may carry `learner_ref` instead of email. Services needing email can call the owning service under permission and purpose checks. This reduces broadcast sprawl yet **does not eliminate personal data status**: `learner_ref` remains linkable to the learner.

In return, account for latency, data availability when the source service fails, and risk of a consumer performing bulk lookups. Good design balances performance, security, and privacy simultaneously.

### 8.4. Aggregate data for reporting

If the need is simply "monthly completion rate", individually identifiable events need not flow to every dashboard. Compute inside a controlled zone and export appropriate aggregate metrics. However, small-group reports and combined queries can still infer individuals; control granularity and re-identification potential.

## 9. Using the Map to Fulfill Data Subject Rights

An access, rectification, erasure, or restriction request affects more than `Account DB`. The map shows where to search, which services and recipients to contact, and what copy types exist.

### 9.1. Example workflow for deleting eligible data

~~~mermaid
sequenceDiagram
    participant U as Learner
    participant R as Privacy Request Service
    participant A as Account Service
    participant L as Learning Service
    participant E as Event / Consumer
    participant W as Analytics Warehouse
    participant P as Relevant Vendor
    U->>R: Submit and verify request
    Note over R: Check scope, basis, and retention exceptions
    R->>A: Process eligible account data
    R->>L: Process eligible learning progress
    R->>E: Sync deletion/restriction processing
    E->>W: Delete/anonymize identified portions
    R->>P: Request coordination per applicable obligations
    A-->>R: Status + outcome
    L-->>R: Status + outcome
    W-->>R: Outcome via tracking mechanism
    P-->>R: Confirmation or exception
    R-->>U: Respond with outcome per workflow
~~~

This diagram is a coordination model and does not impose immediate deletion of all data types. Some data may need to remain under valid obligations; segregate it, restrict purpose, and document applicable exceptions.

### 9.2. Required properties in design

- **Processing target catalog:** identify DBs, caches, topics, DLQs, analytics, search indexes, exports, and third parties holding relevant data.
- **Identifier reconciliation:** understand variants like `account_id`, `learner_ref`, and tokens to locate the right records without deleting the wrong user's data.
- **Verifiable tasks:** each service returns status, timestamp, and failure/exception reasons—not merely an HTTP 200 from the gateway.
- **Idempotency and retries:** handle repeated deletion tasks safely; transient failures must be tracked until resolved.
- **Distinguish active data from backups:** establish backup retention policies and re-application of deletions/edits after restore.
- **Minimal audit trail:** retain evidence needed to demonstrate fulfillment without copying entire personal profiles.
- **Respond within applicable deadlines:** legal/privacy teams determine conditions and obligations under relevant law.

A map stating only "learner → app → database" cannot support the tasks above.

## 10. Retaining Data Per Copy, Not Only the Original

Each service may have different retention policies due to different processing purposes. However, policies must be specific and approved; do not retain indefinitely just because storage is cheap.

| Where data exists | Purpose | Retention/deletion questions |
| --- | --- | --- |
| Account DB | Account operations | On account closure, which fields delete and which remain under valid obligations? |
| Learning DB | Progress tracking | Must progress be kept after service termination? |
| Event topic | Event distribution | How are topic TTL, replay, and consumers restricted? |
| Retry/DLQ | Processing failure recovery | How long are failed messages kept? Are they auto-deleted and operator access restricted? |
| Warehouse | Analytics | Which sets remain individually linked? Retention limits and deletion/anonymization capability? |
| Search index/cache | Query serving | After source edit/delete, when are copies invalidated? |
| Logs/traces | Operations and security | Are sensitive fields masked? Retention limits and investigation purpose? |
| Backups/snapshots | Recovery | Expiration cycle, storage region, and re-applying data requests after restore? |
| External vendors | Outsourced services | Retention terms, subprocessors, deletion at contract end or upon valid request? |

**Crucial rule:** track *the purpose and lifecycle of each destination*. Never assume primary database retention automatically propagates to queues, logs, warehouses, or third parties. A deletion job marked successful must have evidence matching its committed scope.

## 11. Privacy Impact Assessment at Intersections

A service-boundary map is an input for **Privacy Impact Assessments (PIA)** or **Data Protection Impact Assessments (DPIA)** where appropriate. It exposes changes hard to spot in a local pull request: adding a consumer, sending data to a new partner, combining two datasets, or retaining payloads longer.

### Example edge-based risk table

| Risk | Related flow | Potential impact | Controls to consider |
| --- | --- | --- | --- |
| Email broadcast to all subscribers | Learning → Broker → Consumers | Expands people and systems able to identify learners | Drop email from event; use references and controlled lookups. |
| Warehouse joins learning scores and access history | Learning/Account → Warehouse | Builds behavioral profile beyond purpose or causes adverse inference | Assess purpose, basis, and needed data; limit viewers and retention. |
| DLQ retains messages for years | Service → Queue → DLQ | Personal data persists unexpectedly | TTL, least privilege, backlog monitoring, expire-time deletion. |
| Partner keeps payloads | Notification → Vendor | Loss of control or incomplete deletion requests | Processing agreement, review retention terms and request coordination. |
| Restore resurrects deleted data | DB → Backup → Restore | Reverses individual's rights fulfillment | Record and re-apply deletion/restriction events via verified workflow. |
| Traces log identifiers and detailed URLs | Gateway/Service → APM | Exposes behavior and identity in observability systems | Mask data, strip fields, limit retention and access. |

Assessment must consider **likelihood and severity of impact on individuals**; technical controls like TLS, encryption, and RBAC address only part of the risk. Authorized access used for an improper purpose remains a privacy risk.

**When to re-assess?** When introducing new data types, new purposes, dataset combinations, deeper individual-level analytics, storage region changes, new vendors, new consumers, or changed retention/deletion mechanisms. Whether a DPIA is legally mandatory must be determined per context.

## 12. Quality Governance and Updating Maps with Code Changes

To prevent the map from dying after the initial survey, every change needs a path to update records:

~~~mermaid
flowchart TD
    C["Change to feature, API,<br/>schema, consumer, or vendor"] --> Q{"Changes personal data,<br/>purpose, or destination?"}
    Q -->|"No"| S["Record scope confirmation"]
    Q -->|"Yes"| M["Update nodes, edges,<br/>fields, and metadata"]
    M --> P["Privacy review:<br/>purpose, minimal data,<br/>rights, retention, recipients"]
    M --> T["Security review:<br/>identity, access, transit,<br/>logging, threat model"]
    P --> D{"Risks mitigated<br/>and conditions met?"}
    T --> D
    D -->|"Not yet"| F["Revise design or<br/>reduce processing scope"]
    F --> M
    D -->|"Yes"| R["Approve deployment<br/>and save review trail"]
    R --> O["Operational reconciliation<br/>and periodic review"]
    S --> O
~~~

### 12.1. Technical signals detectable automatically

Not every privacy question can be automated, yet many **structural changes** can be detected:

- API/event schemas add fields like `email`, `phone`, `birth_date`, `address`, or new behavioral data.
- A new consumer subscribes to a topic carrying learner-linked data.
- A new webhook, SDK, outbound domain, or cloud service appears.
- An ETL job creates a new derived table; a view or dashboard gains record-download permissions.
- Log/trace configuration changes cause request/response bodies to be logged.
- Backups add storage regions, change retention, or new copies appear.
- Deletion flows miss a consumer, tasks fail persistently, or restores expose stale states.

These signals should trigger a review or data map update request. They **do not automatically conclude** whether processing is valid or invalid; humans still evaluate purpose and impact.

### 12.2. Useful metrics

| Metric | Interpretation |
| --- | --- |
| Percentage of services with owners and data classification | Component-level data governance coverage. |
| Percentage of edges with clear fields, purpose, destination, and storage | Practical quality of the data map. |
| Number of unreviewed outbound third-party flows | Priority gaps for verifying accountability and obligations. |
| Percentage of topics/queues with TTL and owner | Control over event copies. |
| Number of datasets and copies lacking a retention policy | Unbounded retention risk. |
| Completion rate of deletion requests across relevant targets | Cross-service rights execution capability. |
| Number of schema/consumer changes not yet reflected in the map | Drift between documentation and operations. |

Measure using appropriate ratios, statuses, and technical identifiers; do not build a new telemetry system collecting full personal data just to track compliance stats.

## 13. Case Study Exercise: Adding a "Course Recommendations" Service

The product team wants to build `Recommendation Service` by combining learning progress and browsing behavior. The initial design plans:

1. `Learning Service` sends the full `user_profile` with every completion event.
2. `API Gateway` logs the entire request body to aid debugging.
3. `Analytics Service` writes individual-level events to the warehouse.
4. `Recommendation Service` reads the warehouse and outputs recommendation scores.
5. An external service receives detailed data to test models.
6. When a user deletes their account, only `Account DB` is deleted.

### 13.1. Tasks

Identify all core edges to add to the map, omitted copy types, and unanswered privacy questions.

### 13.2. Suggested approach

| Edge/destination | Gap in initial map | Remediation direction |
| --- | --- | --- |
| Learning → Event Broker | Payload contains entire profile unnecessary for progress updates | Emit only needed fields; define purpose and approved consumers. |
| Gateway → Log/APM | Request body may contain identifiers and learning data | Minimize and mask log data; set retention limits and viewing rights. |
| Broker → Analytics → Warehouse | Copies and transformations lack mapping to final destinations | Record topics, consumers, datasets, permissions, retention, and derived data. |
| Warehouse → Recommendation | Data reused for undefined predictive purpose | Check necessity, processing basis, transparency, and inference impacts. |
| Recommendation → External Model Provider | Unclear recipients, transferred fields, processing region, and deletion terms | Assess vendor, limit payloads, obligations, and appropriate safeguards. |
| Account deletion → Stores/recipients | Primary source deleted while data persists in broker, warehouse, cache, logs, vendor, and backups | Design cross-service deletion workflow, handle exceptions, track, and address restores. |

### 13.3. Adjusted design

- **Purpose limitation:** define which data drives recommendations; consider less-data options like learning progress and user-selected interests.
- **Limit sprawl:** do not publish full profiles to the broker; do not copy emails to analytics services that do not send emails.
- **Transparency and rights:** describe recommendation purpose, recipient roles, and applicable rights mechanisms.
- **Access control:** restrict scopes of consumers, partners, warehouse, APIs, and data access by purpose.
- **Retention:** define rules for events, DLQs, datasets, and recommendation outputs with termination conditions.
- **Impact assessment:** evaluate risks of inaccurate inference, behavioral tracking, and learner impact before increasing personalization.
- **Maintain map:** add `flow_id`, owner, metadata, review evidence, and re-assessment triggers for new data sources/partners.

A "correct-looking" diagram only describes the intended architecture. **Verify against actual implementation** to ensure all copies and transmission paths are identified.

## 14. Checklist for Reviewing a Service Boundary

When designing, reviewing code, or opening a new connection, use these questions:

### Identify flows

- [ ] Sending service, receiving service, API/topic/job, and transmission timing are clearly identified.
- [ ] Every field capable of identifying an individual is classified, including pseudonymous IDs, metadata, and inferred outputs.
- [ ] Response flows, webhook callbacks, retries, DLQs, logs, traces, caches, and derived copies are recorded.
- [ ] It is known which nodes/edges exit the organization or cross processing regions.

### Purpose and privacy design

- [ ] Every flow has a specific, approved purpose and an accountable owner.
- [ ] Processing basis and notice/choice requirements have been assessed under applicable law.
- [ ] Transmitted fields are minimal for the purpose; full objects are not shared for engineering convenience.
- [ ] Recipients do not unilaterally expand purposes or copy data without assessment.
- [ ] Granularity reduction, local processing, aggregate statistics, or appropriate pseudonymization have been considered.

### Controls and lifecycle

- [ ] Authentication, least-privilege authorization, transit/storage protection, and appropriate logging are in place.
- [ ] Where data is kept, for how long, and by whom it is operated are known.
- [ ] Deletion/anonymization or restriction workflows exist at eligible destinations, including processors.
- [ ] Handling exists for backup copies and replayed data after a rights request takes effect.
- [ ] New/changed flows have undergone appropriate risk review and impact assessment.

### Maintenance and evidence

- [ ] The map has stable IDs, owners, review dates, and links to API/schema contracts.
- [ ] Mechanisms exist to detect unexpected new consumers, fields, vendors, or storage locations.
- [ ] Live inspection evidence and an update workflow for architectural changes exist.

## Takeaways

**Mapping data across service boundaries means tracking the journey and purpose of personal data, not merely drawing microservice connections.** A flow must be described from source to every destination—including events, caches, logs, analytics stores, backups, and external vendors—along with data fields, purpose, permissions, retention, deletion, and accountable owners. An accurate map is the foundation for practicing **Privacy by Design**, limiting collection/sharing, providing transparent notices, fulfilling data subject rights, and conducting privacy impact assessments in distributed systems.
