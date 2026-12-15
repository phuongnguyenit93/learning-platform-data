# Data flow

## 1. What is data flow and why map it?

An online learning app collects an email address when a learner signs up. The email initially arrives in an API request, then may enter the accounts table, email delivery system, event queue, customer support tool, analytics service, and even logs. If engineering inventories only the `users.email` column in the database, they miss live copies and transmission paths. When a user requests deletion or sharing policies change, the team does not know where to act.

**Data flow** describes how data is created or ingested, moved, transformed, stored, used, shared, and retired across components. **Data flow mapping** is the activity of identifying and recording those paths so an organization can answer:

- Which data flows through the system, at the field, record, file, or dataset level?
- Where does the data come from; which components, stores, or third parties does it go to?
- Who or which service processes the data, for what purpose, and how?
- At which steps is data transformed, minimized, labeled, copied, cached, logged, or exported?
- Which transmission paths cross trust, organizational, network, or legal boundaries?
- How long is data kept, where is it deleted, and which copies could resurrect it?

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, data flow is a core element of **data inventory**. Flow maps serve as the basis for designing classification and minimization policies, sensitivity labeling, defining usage purposes and sharing scope, implementing masking, limiting collection, retention, deletion, and protecting logs, copies, and test data across the lifecycle.

### Learning objectives

After this lesson, learners can:

1. Distinguish an asset catalog, data flow diagram, data lineage, and deployment architecture diagram.
2. Represent a system as sources/destinations, processes, data stores, flows, and trust boundaries.
3. Record metadata sufficient to answer **what data – from where – to where – why – who receives – how long – how protected**.
4. Trace personal data across APIs, services, databases, events, analytics, logs, caches, backups, and third parties.
5. Detect redundant flows, lost labels, over-transmitted fields, and hard-to-delete copies.
6. Use flow maps as inputs for access control, masking, retention, deletion, and change reviews.

## 2. Three layers of information not to confuse

| Concept | Primary objective | Example |
| --- | --- | --- |
| **Data inventory / data catalog** | Know which data assets exist, where they sit, who owns them, and how sensitive they are | `users` table, document bucket, `registration-events` topic, stats dashboard |
| **Data flow diagram / flow map** | Know which components data moves across and under what conditions | Browser → Registration API → DB; API → email provider |
| **Data lineage** | Trace origins, transformations, and dependencies of derived data | `monthly_active_learners` column aggregated from session events |

An architecture diagram typically answers "which app calls which app." A data flow map must go further: **what data categories and fields travel in that call, for what purpose, and with what retention/sharing consequences**.

Example:

```text
Architecture: Learning API  -->  Notification Service
Data flow:    Learning API  --[email, template_id, request_id]--> Notification Service
              Purpose: send account verification email
              Storage: queue + technical logs under separate policy
              Restriction: do not send password, date of birth, or coursework
```

Writing only a single arrow `Learning API --> Notification Service` leaves reviewers unable to tell whether that edge carries personal data or confidential content.

### 2.1. Every flow is a "data contract"

A flow can be described using this set of attributes:

```text
Flow = {
  source,
  destination,
  data_categories / fields,
  action / transformation,
  business_purpose,
  owner,
  identity / access conditions,
  classification,
  retention / deletion,
  protection,
  evidence
}
```

This is a conceptual model, not a mandatory schema standard. Fields may be unknown during discovery; mark them `UNKNOWN` with an owner assigned to investigate rather than assuming the data is safe.

### 2.2. Nodes and edges

For clarity, model the map as a **directed graph**:

- **Node:** data generation point, processing component, data store, recipient, or external actor.
- **Edge:** act of transmitting or granting data access from one node to another.
- **Transformation:** operation altering data such as field filtering, encryption, decryption, aggregation, masking, or tokenization.
- **Trust boundary:** boundary where control level or administrative identity changes, e.g., browser ↔ API, app ↔ partner, production ↔ development.

Read interactions are also flows, even without creating persistent copies. A read path from database to service and response back to the browser can expose personal information and must be represented.

## 3. Components of a data flow diagram

### 3.1. Data source

Sources may include:

- Users filling forms, uploading documents, providing location, or selecting preferences.
- Devices or browsers generating telemetry, cookies, session identifiers.
- Internal systems generating logs, business events, or derived data.
- Partners supplying transaction info, verification results, or data files.
- Manual imports, batch jobs, or migrations from legacy data.

When inventorying, explicitly record **provenance and intake basis**, especially when data comes from third parties. Data not entered directly by a user can still be personal data requiring control.

### 3.2. Process

A process is a component that reads, decides on, or transforms data: APIs, registration logic, payment services, event processors, ETL/ELT, analytics tasks, sync jobs, search engines.

Avoid generic names like "backend." If one backend serves three distinct purposes with three datasets, splitting it into three logical processes reveals where to restrict fields, permissions, and retention. Each logical process on the diagram need not be a separately deployed microservice.

### 3.3. Data store

Data stores are not only relational tables. Inventory every place data may persist:

| Storage location | Examples | Commonly missed risks |
| --- | --- | --- |
| Primary databases | SQL/NoSQL, operational stores | Broad query permissions, long retention |
| Caches and sessions | Redis, app caches, session stores | Misconfigured TTLs, data outliving logout |
| Object/file storage | ID scans, CSV exports, attachments | Shareable URLs, file copies, download rights |
| Event bus/queues/DLQs | Kafka topics, broker queues, dead-letter queues | Payloads retained long, uncontrolled consumers |
| Analytics/search | Data warehouses, BI, search indexes | Re-querying and joining across multiple sources |
| Logs/traces/APM | Access logs, exceptions, request traces | Leaked tokens, phone numbers, unexpected payloads |
| Backups/snapshots | DB snapshots, object versions, backups | Hard to verify deletion, restoring old copies |
| Development/test | Environment snapshots, fixtures, dumps | Copying production data to lower-control zones |
| Devices/clients | Browser local storage, downloaded files | Data leaving server-controlled boundaries |

Not every flow uses an intermediate store: data may be processed in memory with only results persisted. Still, middleware, proxies, or monitoring tools might capture payloads; verify against reality.

### 3.4. Recipients and external systems

Recipients may be other users, internal departments, infrastructure providers, shipping partners, email systems, payment providers, or audit firms. Explicitly record **controlling entity and receiving role**, rather than lumping everyone into one "third party" node.

For each external party, verify data contracts, purpose, transmitted fields, retention, onward transfer to subcontractors, and deletion mechanisms upon offboarding. Exact obligations depend on agreements and applicable regulations.

### 3.5. Trust boundaries

Diagrams must mark where data crosses out of the current control perimeter:

- Browser/mobile ↔ API: clients can be tampered with and can store data locally.
- Public API gateway ↔ internal services: requires authentication, authorization, and data limits.
- Service ↔ database: workload identities and table/field-level permissions.
- Internal system ↔ partner: change of governing organization and usage purpose.
- Production ↔ test/analytics: change of user groups and protection levels.
- Different deployment regions/countries: may trigger separate legal or data transfer requirements.

**Transport encryption** is an important control, yet it does not prove that data crossing the boundary is necessary or that the recipient may use it for arbitrary purposes.

## 4. Data Flow Diagram (DFD) patterns

A common approach models DFDs at two levels:

1. **Context level:** the system under inventory and external actors/systems; suited for scoping.
2. **Detailed level:** separates collection, processing, storage, analytics, sharing, deletion, and key boundaries. High-risk flows can be decomposed further.

### 4.1. Context-level example

```mermaid
flowchart LR
  LEARNER["Learner"] -->|"Registration, learning progress"| LMS["Learning platform"]
  LMS -->|"Email verification"| MAIL["Email provider"]
  LMS -->|"Controlled payments"| PAY["Payment provider"]
  LMS -->|"Aggregated learning metrics"| BI["Internal reporting"]
  ADMIN["Support staff"] <-->|"Authorized support requests"| LMS
```

This diagram helps discuss scope, yet does not show exact fields traversing each path. Decompose it when making classification and minimization decisions.

### 4.2. Detailed example with control points

```mermaid
flowchart LR
  subgraph CLIENT["Learner / device zone"]
    B["Browser or mobile app"]
  end
  subgraph PROD["Organization-controlled production zone"]
    API["API Gateway / Auth"]
    REG["Registration service"]
    DB[("Learner DB")]
    OUTBOX[("Outbox / queue")]
    MIN["Progress aggregator"]
    AUDIT[("Filtered audit / logs")]
  end
  subgraph EXT["External vendor zone"]
    EMAIL["Email provider"]
  end
  subgraph REPORT["Reporting zone"]
    DASH["Aggregated dashboard"]
  end
  B -->|"email, display name"| API
  API -->|"valid fields, identity/context"| REG
  REG -->|"required account data"| DB
  REG -->|"email, required verification code"| OUTBOX
  OUTBOX -->|"verification content"| EMAIL
  DB -->|"progress for computation"| MIN
  MIN -->|"course_id, month, counts"| DASH
  API -->|"request_id, outcome, error code"| AUDIT
  REG -->|"filtered technical events"| AUDIT
```

Boxes represent conceptual trust boundaries. The diagram does not mean all external providers share one network or one policy. Processing contracts must be documented per party.

**Analysis points:** learning reports exclude emails and coursework submissions; the email service excludes full profiles; audit receives filtered technical metadata; fields are selected by purpose before leaving controlled zones.

### 4.3. Reading an edge on the diagram

Consider the edge `Outbox → Email provider`. A complete description should answer:

| Flow attribute | Illustrative value |
| --- | --- |
| Flow ID | `FLOW-EMAIL-01` |
| From → to | `registration-outbox` → `email-provider` |
| Purpose | Send account verification email |
| Data | Email, message template, time-limited verification code/link |
| Not transmitted | Password hash, ID number, learning history |
| Label | E.g., `CONFIDENTIAL` due to contact info; adapt to organization taxonomy |
| Mechanism | API over HTTPS, controlled workload identity |
| Retention | Payload in queue/provider per policy and agreement |
| Accountable owner | Registration feature owner and integration owner |
| Deletion/revocation | Verification code expiration; recipient data deletion mechanism on valid request |
| Evidence | API schema, queue config, provider contract, live flow check |

Never record "0-day retention" without verifying whether the provider retains delivery metadata or technical copies. If unverified, mark as needing verification.

## 5. Gathering information to build a flow map

### 5.1. Step 1 — Lock inventory scope and objective

Make scope verifiable. For example: "all personal data processing paths for registration and free-course learning in production, including the email sender and product dashboard."

List what is in scope: applications, APIs, data systems, environments, and third parties. Also note boundaries deferred for later investigation, avoiding claims that the whole enterprise is mapped after surveying one feature.

Expected output: list of processes, data stores, and initial flow IDs.

### 5.2. Step 2 — Inventory sources, destinations, and data per edge

Combine interviews with data owners, developers, operations, and teams managing receiving systems. Cross-check API schemas, integration configs, queries, pipelines, and safely accessed telemetry.

For each edge, record:

1. **Flow ID** for traceability and versioning.
2. **Source and destination** with owners on both sides.
3. **Data categories/fields** (schema, sensitivity, identifying fields).
4. **Purpose** and action: read, write, sync, aggregate, export, restore.
5. **Trigger/frequency:** on-demand, scheduled, event-driven, near real-time sync.
6. **Transformations:** filtering, masking, normalization, joins, encryption, aggregation.
7. **Controls:** authentication, authorization, rate limits, boundaries, encryption, monitoring.
8. **Retention and deletion** at source, target, queues, backups, caches.
9. **Evidence and confidence:** documentation, configs, tests, or attestation.

**Map accuracy** depends on evidence. Arrows based purely on guesswork must be marked unverified, never assumed as operational truth.

### 5.3. Step 3 — Uncover "invisible" flows

Easy-to-miss flows often sit outside main business logic:

- Access logs, error logs, distributed tracing, and APM tools.
- App analytics SDKs, crash reporting, session replay, email tracking.
- CDC, ETL/ELT, sync schedules, BI connectors, notebooks, ad-hoc queries.
- Dead-letter queues, retry queues, caches, search indexes, fraud engines.
- Snapshots, backups, object versioning, CSV exports, email attachments.
- Data copied for debugging, support ticket contents, screenshots, test data.
- Admin tools with direct database access.
- Downstream systems of partners and subcontractors within inventoryable reach.

A flow ending at "analytics" is incomplete if analytics runs a job re-exporting profiles into broadly shared spreadsheets. Trace through to **recipients, purposes, and controllable lifecycles**.

### 5.4. Step 4 — Flag risk hotspots and data gaps

Prioritize reviewing:

- Edges carrying high-sensitivity labels, identities, or authentication secrets.
- Edges crossing organizational, production, or jurisdictional boundaries.
- Flows joining multiple sources that elevate re-identification risk.
- Bulk export paths, file shares, direct read access, debug, and support paths.
- Nodes lacking owners, TTLs, or deletion support.
- Edges carrying every field (`SELECT *`, full payload events, full object serialization).

Mark `UNKNOWN_CLASSIFICATION`, `UNKNOWN_PURPOSE`, or `RETENTION_UNVERIFIED` as **actionable states needing resolution**; never downgrade them to the lowest label just to permit continued sharing.

## 6. Metadata and structure for a Data Flow Inventory

Visual maps aid communication, yet organizations normally need a **searchable, updatable inventory table**. Two record types work well: *assets* (nodes) and *flows* (edges).

### 6.1. Data asset table (node inventory)

| Field | Content | Example |
| --- | --- | --- |
| `asset_id` | Stable ID | `asset-learner-db` |
| `name`, `type` | Name and asset type | `learner-db`, database |
| `owner` | Accountable team | `learning-platform` |
| `environment` | Production/test/analytics | `production` |
| `classification` | Evaluated data label | `CONFIDENTIAL` |
| `categories` | Data categories / obligations | `personal_data`, `contact_information` |
| `region` | Processing/storage region if needed | `VN` |
| `retention_policy` | Retention rule | `learner-account-policy` |
| `deletion_method` | Expiration handling | Delete primary and orchestrate copies |
| `evidence` | Verification sources | DDL/schema, configs, owner review |

### 6.2. Data flow table (edge inventory)

| Field | Content | Example |
| --- | --- | --- |
| `flow_id` | ID unchanged when rearranging diagram | `flow-register-01` |
| `source_asset_id` | Source node | `browser` |
| `destination_asset_id` | Destination node | `registration-api` |
| `data_elements` | Transferred fields/categories | `email`, `display_name` |
| `purpose` | Business purpose | `create_learner_account` |
| `trigger` | Event/frequency | User submits form |
| `transformation` | Transformation rules | Validation, normalization |
| `classification` | Payload sensitivity | Illustrative `CONFIDENTIAL` |
| `trust_boundary` | Crosses boundary? | `internet_to_production` |
| `recipients` | Authorized groups/services | `registration-service` |
| `controls` | Enforced controls | TLS, rate limit, auth per workflow |
| `retention_destination` | Persisted at target, how long? | Enters account store per policy |
| `evidence` | Evidence | API contract, config, integration test |
| `review_status` | Verification state | `verified`, `needs_review` |

Payload-level labels need not match every nested field; field-level metadata may still be needed. If a file mixes fields without separate access controls, overall file protection generally must reflect its most sensitive component.

### 6.3. Illustrative YAML example

```yaml
assets:
  - id: learner-app
    type: application
    owner: learning-team
    environment: production
  - id: learner-db
    type: database
    owner: data-platform
    environment: production
    classification: CONFIDENTIAL
    categories: [personal_data, contact_information]
    retention_policy: account-lifecycle-policy

flows:
  - id: FLOW-001
    source: learner-app
    destination: learner-db
    purpose: create_learner_account
    trigger: registration_completed
    data_elements: [learner_id, email, display_name]
    classification: CONFIDENTIAL
    transformation: validated_fields_only
    trust_boundary: application_to_database
    controls: [service_identity, least_privilege, encrypted_transport]
    retention_destination: account-lifecycle-policy
    evidence: [registration-api-schema, db-schema]
    review_status: verified
```

This schema illustrates **the conceptual model**, not a formal standard format. Values like `classification`, `retention_policy`, and `controls` must map to the organization's actual taxonomy and policies. Avoid placing real emails, tokens, or IDs inside inventory files; the inventory itself requires access control because it reveals system structure and sensitive data locations.

## 7. From Data Flow to classification and minimization

A direct benefit of flow diagrams is spotting where to **stop transmitting**, **reduce data**, **change processing**, or **shorten retention**.

### 7.1. Evaluating purpose on each edge

Consider an event emitted when a learner completes a lesson. If the consumer's purpose is counting completions per course, sending the entire `Learner` object with email, date of birth, and home address exceeds need.

**Over-transmitted payload:**

```json
{
  "eventType": "lesson_completed",
  "learner": {
    "id": "L-481",
    "email": "example@example.test",
    "dateOfBirth": "1997-05-02",
    "homeAddress": "example"
  },
  "courseId": "C-17",
  "completedAt": "2026-11-30T10:35:00Z"
}
```

**If only daily counts are needed**, an authorized upstream processor can aggregate and emit:

```json
{
  "metric": "course_lessons_completed",
  "courseId": "C-17",
  "date": "2026-11-30",
  "count": 48
}
```

This is illustrative. If the goal is counting **unique learners**, upstream may need identifier processing to deduplicate before emitting counts; if the goal is issuing individual progress certificates, the operational store still needs per-learner data. Data minimization restricts data **per purpose and per edge**, rather than forcing every business task onto aggregated statistics.

### 7.2. Labeling transformed data

Required rules:

1. Exact copies continue inheriting source labels and protection obligations.
2. Joining multiple sources can increase inference or re-identification risk.
3. Masking, hashing, and pseudonymization do not automatically create `PUBLIC` data.
4. Consider downgrading labels only after assessing transformed outputs, linkability risks, and formal approval.
5. Derived data requires an owner, purpose, retention limit, and source history (`lineage`).

For example, a count-only dashboard can still reveal information about an individual if filters narrow a group down to one person. Thus, moving from "per-person data" to "aggregated reports" requires evaluation; dropping names does not guarantee anonymity.

### 7.3. Checking controls at trust boundaries

An edge carrying personal data across a boundary typically requires reviewing simultaneously:

- **Who is calling?** User or workload authentication, permissions, and session state.
- **Why is it moving?** Processing purpose, operation type, and recipient scope.
- **Which fields are sent?** Projection, row filtering, masking, or reference tokens.
- **How is it transmitted?** In-transit protection, replay or misuse controls as needed.
- **What does the recipient keep?** Caches, queues, metadata, logs, copies, retention.
- **How is it revoked/deleted?** Traceable IDs, expiration policies, contacting recipients when needed.

An HTTPS connection protects data in transit yet can still ship far too much information to the recipient. Transport protection and payload minimization must be designed together.

### 7.4. Mapping flows to Zero Trust

In Zero Trust architectures, access decisions rely on identity, resource attributes, action, and context. Data flow inventories supply **resource labels, intended purposes, access paths, and enforcement points**. For example, a report containing personal data should not be accessible merely because an employee is on the corporate VPN.

When each edge has an owner, field list, and clear boundary, engineering easily identifies where to place controls—API gateways, service authorization, row/column filtering, export limits, and auditing. Policies must be enforced in live systems, not exist only on diagrams.

## 8. Connecting flows to retention, deletion, and copies

Mapping to locate and delete data is not merely scanning the primary database. The same value can live across multiple nodes and edges with distinct lifespans.

### 8.1. Three questions for every data store

For every place data is stored:

1. **Why is it stored?** Primary record, cache, queue, log, recovery copy, analytics copy, or temporary file.
2. **How long is it kept?** Retention duration, start event, exceptions, expiration mechanism, and accountable owner.
3. **What happens on deletion?** Physical delete, logical delete with follow-up policy, evaluated anonymization, or lifecycle expiration of backups.

Exact durations depend on purpose, legal obligations, and technical capabilities—never derive them solely from labels like `RESTRICTED` or `CONFIDENTIAL`.

### 8.2. Deletion is also a data flow

Fulfilling a valid deletion request may require:

```mermaid
flowchart TD
  REQ["Verified deletion request"] --> ORCH["Orchestrate by asset ID / lineage"]
  ORCH --> DB["Operational records"]
  ORCH --> CACHE["Caches and search indexes"]
  ORCH --> EXPORT["Relevant exports and derived data"]
  ORCH --> EXT["External recipients within obligation scope"]
  ORCH --> BACKUP["Backup, expiration, and restore policy"]
  DB --> VERIFY["Evidence and processing status"]
  CACHE --> VERIFY
  EXPORT --> VERIFY
  EXT --> VERIFY
  BACKUP --> VERIFY
```

This diagram does not imply every deletion request deletes all copies instantaneously, as valid retention exceptions and backup technical limits may exist. What matters is **knowing every place data resides, applying the right policy, and reporting status truthfully**. When restoring from backups, expired or deleted data must be prevented from reappearing contrary to current policy.

### 8.3. Data flows for logs, copies, and test data

Inspect especially:

- **Logs:** if request bodies include phone numbers, a `log.info(request)` line creates a copy inside monitoring systems. Log only allowlisted attributes; avoid payloads, tokens, and secrets.
- **Caches:** key TTLs and cached fields; invalidation mechanisms when profiles change or are deleted.
- **Dead-letter queues:** failed payloads may be retained longer than success paths; require permissions and retention.
- **Backups:** storage locations, creation cycles, retention, encryption, restore controls, and expiration handling.
- **Test/dev:** avoid cloning production data; prefer synthetic data, and if transformed data is used, assess re-identification risk.
- **File exports:** CSVs, PDFs, spreadsheets, temporary files on staff laptops; need owners, purposes, recipients, retention, and revocation mechanisms.

A live flow may **not intentionally send data** to an out-of-scope store, yet logging or snapshots still create a new repository. Therefore, the inventory must be reconciled against live runtime configs, not just initial design diagrams.

## 9. Practical scenario: course registration and completion

### 9.1. Context

An online learning platform has:

- Web app and registration/login API.
- Account and progress databases.
- Email provider for account verification and opted-in notifications.
- Event bus distributing learning events.
- Statistics dashboard.
- Helpdesk handling support requests.
- Logging, backup, and test systems.

The team must answer: **where do emails, learning progress, and verification data go, why, and when should they be deleted?**

### 9.2. Initial flow table

| Flow ID | Source → Destination | Data | Purpose | Questions to verify |
| --- | --- | --- | --- | --- |
| F01 | Browser → Registration API | Email, display name | Create account | Are extra fields collected? Do any SDKs capture forms? |
| F02 | Registration API → Account DB | ID, email, display name, required metadata | Maintain account | Labels, column permissions, retention, deletion |
| F03 | Registration → Email provider | Email, verification link/code | Verify account | How long does provider keep payloads/logs? |
| F04 | Learning service → Progress DB | Learner ID, course, status | Track learning/issue certificates | Purpose and progress retention period |
| F05 | Learning service → Event bus | Completion event | Sync/compute metrics | Is full profile forwarded? DLQ/retention? |
| F06 | Aggregator → BI | Course, month, metrics | Aggregated dashboard | Any personal identifiers left? Small-group risk? |
| F07 | API → Logs/APM | Request ID, error code, technical metadata | Operations, incident detection | Any sensitive payloads or tokens? |
| F08 | Production DB → Backups | Production data copy | Recovery | Who manages, retention, post-restore handling? |
| F09 | Helpdesk UI → Support agent | Authorized account/request | Handle assigned ticket | Are records and fields filtered? |
| F10 | Production → Test (if any) | Data extract | Testing | Can it be replaced with synthetic data? |

**F10 is a flow requiring verification**, not an assumption that every system copies production into test. If it does not exist, record the survey outcome and avoid drawing fictional arrows.

### 9.3. Analyzing a change

Suppose the consumer of F05 needs only completion counts per course, yet the current event sends:

```json
{
  "type": "course_completed",
  "learnerId": "L-481",
  "email": "example@example.test",
  "courseId": "C-17",
  "completedAt": "2026-11-30T10:35:00Z",
  "profile": {
    "phone": "example",
    "homeAddress": "example"
  }
}
```

How to handle:

1. Check **actual consumers** before editing the schema: a certificate issuer may need `learnerId`; the dashboard needs neither email nor address.
2. Split flow contracts by purpose: an operational event for authorized consumers and an aggregated flow for BI; drop unneeded fields from each edge.
3. Check historical payload stores: event retention, dead-letter queues, logs, connectors, snapshots, and downstream data.
4. Coordinate versioned schema changes with consumers; update inventory, labels, permissions, and retention.
5. Verify with test data containing no real details: dashboard still counts accurately, certificates still work, and new payloads exclude dropped fields.

Fixing the event schema without addressing historical payload stores leaves scattered data unresolved. Manage both **current flows** and **past data footprints**.

### 9.4. Testing a purpose change

Three months later, the marketing team asks to pull emails of all course completers from the dashboard to send promotional campaigns.

On the data flow map, this is a **new purpose and new recipient**, not an implied permission merely because emails exist in the database. Evaluate lawful/policy basis, data scope, and applicable communication policies; use a dedicated contact-preference management system rather than broadening read access to the progress store or data warehouse.

## 10. Managing map quality and changes

### 10.1. Maps must reflect running systems

Design documents drift when apps release new versions, add providers, turn on new SDKs, or alter pipelines. To curb drift:

- Assign stable `flow_id` and `asset_id`; record owners, review dates, and evidence sources.
- Inspect API/event schemas alongside version releases.
- Periodically review external integrations, batch jobs, connectors, and export paths based on risk.
- Reconcile live consumers and data stores against the inventory, resolving unclear items.
- Add flow updates to release checklists for features handling new data.
- Whenever incidents occur or logs expose sensitive data, update the map to capture actual paths and mitigations.

**Automated discovery** via catalogs, metadata, schema registries, or observability helps, yet cannot infer business purpose and sharing basis on its own. Data owners must still confirm those attributes.

### 10.2. Tagging verification status

Consider using:

| Status | Meaning | Action |
| --- | --- | --- |
| `proposed` | Planned in design, not deployed | Confirm prior to release |
| `observed` | Technical flow detected | Attach owner, purpose, label, and retention |
| `verified` | Reconciled with owner and valid evidence | Re-review when system/purpose changes |
| `needs_review` | Missing information or detected conflict | Investigate and apply safe interim controls |
| `retired` | Flow stopped | Verify remaining stored data and deletion/retention needs |

`retired` does not automatically mean all copies are deleted. Inventory and verify residual data status.

### 10.3. Measuring Data Flow Inventory effectiveness

| Suggested metric | What it reveals |
| --- | --- |
| Share of flows with owner, purpose, and label | Scope of documented governance |
| Share of cross-boundary flows verified | Visibility into higher-risk sharing paths |
| Count of flows missing retention or recipient info | Priority gaps to resolve |
| Count of APIs/events carrying unneeded fields | Data minimization opportunities |
| Count of raw-data copy locations | Dispersion and deletion management cost |
| Share of schema/consumer changes updating inventory | Ability to keep maps current across releases |
| Time to locate all data copies for a valid request | Practical utility of the inventory |

Do not chase higher arrow counts as a goal. A dense map missing purposes, owners, and deletion paths still fails to guide decisions.

## 11. Common mistakes when mapping Data Flows

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Drawing only service architecture without payloads | Unknown which edges carry sensitive fields | Record data categories, schemas, and sample fields |
| Inventorying only primary databases | Misses caches, events, logs, BI, backups, and exports | Trace everywhere copies originate or reside |
| Treating read access as having no flow | Misses displayed/downloaded data | Map API responses, exports, and read privileges |
| "Everything inside the VPC is trusted" | Fails to control workload access and purpose | Define trust boundaries and per-path policies |
| Labeling sources while losing labels downstream | Copies drop protection without justification | Track lineage, inheritance rules, and re-evaluation workflows |
| Emitting full user objects in every event | Over-exposes PII to consumers | Use purpose-scoped event contracts, projections, and aggregates |
| Ignoring retries/DLQs/traces | Payloads persist long in error channels | Inventory error paths and separate retention |
| Marking "deleted" after deleting primary | Data remains in caches, exports, backups | Trace nodes, verify deletion and restore behavior |
| Not managing owners or evidence status | Maps rot and nobody takes responsibility | Assign verifiers, review dates, and review triggers |
| Assuming all aggregates are public | May expose individuals via small groups or joins | Re-evaluate labels and inference risks |

## 12. Applied exercise

A consultation booking system collects email, display name, appointment time, and free-text notes. It sends notices via an email provider, lets specialists view schedules, includes a weekly appointment-count dashboard, and writes error logs. A database copy is occasionally used to debug bugs.

**Requirements:**

1. Draw a context-level DFD with bookers, booking system, specialists, email provider, and dashboard.
2. Draw a detailed DFD with at least these nodes: browser, API, DB, queue, mail provider, dashboard, logs, backups, and test.
3. Assign each edge a `flow_id`, purpose, field list, owner, trust boundary, and retention rules needing verification.
4. Identify edges that can drop `free_text_notes` or replace them with less granular values.
5. Identify where masking, schedule-scoped authorization, and sensitive-data log leakage must be evaluated.
6. Design a deletion scenario for expired appointments, including caches, exports, backups, and partners within obligation scope.

**Verification hints:** the email provider needs only notification data; the weekly count dashboard normally needs neither emails nor notes; specialists need only assigned appointments and consultation details; free-text notes may hold sensitive personal info requiring appropriate labels, permissions, and retention. Test environments should prefer synthetic data rather than copying production by default. Every unverified assumption must be explicitly flagged.

### Data Flow Inventory completion checklist

- [ ] System scope, data sources, and owners are defined.
- [ ] Node list includes actors, processes, data stores, and partners.
- [ ] Each edge has an ID and field/data-category description.
- [ ] Each edge specifies purpose, action, frequency, and recipients.
- [ ] Trust boundaries and protection conditions are marked.
- [ ] Classification labels and lineage are preserved across transformations.
- [ ] Opportunities for field reduction, row filtering, masking, and aggregation are checked.
- [ ] Logs, queues, DLQs, caches, analytics, exports, backups, and test environments are inventoried.
- [ ] Retention, deletion/revocation mechanisms, and owners are set per store.
- [ ] Evidence, verification status, and remaining unknowns are flagged.
- [ ] Review triggers are set for schema, provider, purpose, or recipient changes.

## 13. Takeaway

**Data flow is the map of data movement and lifecycle**, not merely a service call diagram. An inventory delivers value when it pinpoints **which data travels where, for what purpose, who receives it, which labels and controls apply, where it persists, and how it is deleted**.

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, use this map to connect **asset inventory → sensitivity classification → usage purpose → per-flow minimization → access and sharing controls → masking, retention, deletion, and protecting logs, copies, and test data**. Any flow with unclear purpose or missing evidence must be treated as an investigation item, never assumed safe.

**Reference guidance:** Data Flow Diagram and data lineage techniques in data governance; NIST Privacy Framework risk management principles; data minimization and purpose limitation guidance in applicable privacy frameworks; OWASP Logging Cheat Sheet to prevent sensitive data from entering logs. When implementing in production, align with organizational policies and applicable regulations.
