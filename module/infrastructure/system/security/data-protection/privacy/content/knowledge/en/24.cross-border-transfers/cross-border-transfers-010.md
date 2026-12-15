# Deployment Region Configuration Checks

A learning platform deploys its learner database in a chosen cloud region. The engineering team sees the `region` field in the configuration file matches the target value and the provider dashboard shows the expected region, so they mark **"Data does not leave the deployment region."** Weeks later, they discover the APM system sends logs containing emails to another endpoint, backups replicate to a standby region, an AI feature routes submissions through a separate API, and vendor support staff can access information from another country.

Not all of those activities are automatically prohibited: that depends on **data, party roles, purposes, laws, and applicable transfer mechanisms**. However, the engineering team's initial conclusion **lacks sufficient evidence**. A single `region` parameter describes only one slice of the system; it does not prove that every copy, processing flow, support path, and access right remains within assessed boundaries.

**Deployment region configuration checking** is the process of identifying and evidencing **which service stores or processes which categories of data, in which region, when, via which recipients and access paths**, and reconciling those findings against **approved designs, privacy conditions, and technical controls**. The process spans inventorying, configuration inspection, architectural review, runtime observation, mismatch testing, alerting operations, and change governance.

This lesson belongs to the **Cross-Border Data Transfers** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, within the curriculum on protecting privacy across the data lifecycle: purpose specification, data minimization, transparent notice, subject rights, *Privacy by Design*, sharing and processors, retention/deletion, and privacy impact assessment.

> **Important legal note:** "Data stored domestically," "processed in one region," "accessed from another country," "cross-border data transfer," and "compliant with law" **are not synonymous concepts**. What constitutes a transfer, requirements on storage locations, recipients, contracts, transfer mechanisms, notices, impact assessments, or other duties depend on **current applicable laws and specific contexts**. Regions, countries, config fields, and examples in this lesson **do not establish a legal conclusion that any region is always valid or always prohibited**. Legal/privacy leads must confirm applicable conditions for each flow.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cloud region, availability zone, storage location, processing location, remote access location, and data transfer**.
2. Explain why database region settings **are insufficient** to determine the locations of logs, backups, CDNs, AI, data warehouses, or subprocessors.
3. Map **data – service – environment – purpose – region – recipient – permissions** for a multi-component platform.
4. Identify legal/privacy conditions requiring review **before permitting** a new processing or data-transfer flow.
5. Define approved region lists **by activity and data category**, rather than one global allowlist for all purposes.
6. Audit configurations across **IaC, cloud consoles, database replicas, backups, object storage, queues, logs, KMS, AI workloads, and vendor APIs**.
7. Design guardrails detecting out-of-scope resources or endpoints, with **scoped remediation rights, time-bounded exceptions, and no bypassing of specialist decisions**.
8. Test failover, disaster recovery, restores, cross-region replication, support access, and asynchronous jobs.
9. Use test cases, manifests, runtime evidence, and alerts to catch post-release drift.
10. Solve a scenario where a multi-tenant learning platform deploys in a selected region while auxiliary services span multiple locations.

## 2. Deployment Region Terminology Commonly Confused

### 2.1. Region

In many cloud platforms, a *region* is a geographic unit or infrastructure area defined by the provider. A region may carry a technical code such as `region-a` or a provider-specific identifier.

**Never infer technical regions from place-like names.** Confirm how the provider defines the region, storage locality, and scope for the **specific service**.

### 2.2. Availability Zone (AZ)

An AZ is typically a separate partition or fault domain within a region, as defined by the provider. Multi-AZ **differs from** multi-region. Distributing across AZs improves availability but does not establish that all processing remains inside a specific legal jurisdiction.

### 2.3. Data Residency

*Data residency* refers to **where data resides/is stored** under a defined meaning. Ask whether it applies to **primary storage, replicas, backups, metadata, logs, derived data, or which subset**.

A commitment stating merely "customer content at rest resides in region X" may exclude **telemetry, service-generated data, support staff, or processing pipelines**.

### 2.4. Data Processing Location

Processing location covers where systems **analyze, transform, infer, index, inspect, transmit, or operate upon data**. Compute may reside in a different region from the database.

### 2.5. Remote Access Location

A support engineer or subprocessor may access data over the network from elsewhere without **creating a persistent database copy**. This may still matter for transfer analysis, rights, and security under applicable law.

### 2.6. Data Localization

Some legal regimes or contractual requirements impose conditions to **store or process data in specific locations**. Scope, covered data categories, exceptions, timing, and proof **differ**; do not assume "localization" always forbids every packet, secret, or metadata item from ever leaving a country.

### 2.7. Cross-Border Transfer and Onward Transfer

*Cross-border transfer* generally refers to moving or making data accessible across legal boundaries **as defined by applicable law**. *Onward transfer* is when data moves further to another party or location after the initial recipient.

**A network transmission crossing a border does not by itself determine whether transfer duties exist**; analyze roles, data, recipients, and applicable law.

### 2.8. Pairs to Keep Distinct

| Two concepts | Where do they differ? |
| --- | --- |
| App region and database region | Compute and storage may live in different places. |
| Primary and replica | Replicas may replicate into separate regions. |
| Storage and processing | Data rests in one place while processed elsewhere. |
| Encryption key region and data region | Key location does not prove all data shares that region. |
| Country and cloud region | A region is a provider construct, not a legal conclusion. |
| Endpoint URL and processing location | DNS/proxies/API gateways can route differently than assumed. |
| "No file export" and "no transfer" | API calls, remote access, logs, and support may still apply. |
| Desired config and live state | IaC may diverge from manually created resources or actual service settings. |

## 3. Audits Must Start with Data, Not the Cloud Console

An administrator can inspect every instance in region X and report success; yet **without knowing which services personal data traverses**, that instance inventory lacks meaning.

### 3.1. Six Questions Before Checking Configurations

1. **What data?** Learner profiles, submissions, progress, events, tokens, logs, inferred outputs.
2. **Whose data?** Learners, staff, children, instructors, third parties mentioned in files.
3. **For what purpose?** Learning operations, support, security, analytics, AI, marketing where appropriate.
4. **Through which systems?** Apps, queues, DBs, object stores, search, backups, CDNs, APM, vendors.
5. **Who gains access?** Internal principals, customer admins, vendors, subprocessors, remote support.
6. **What location and transfer conditions are assessed?** Laws, contracts, notices, rights, and scoped internal decisions.

### 3.2. One Data Item Can Have Multiple Flows

For example, a learner's email address may appear in:

- The primary account database.
- Session caches or search indices.
- Requests to an email delivery service.
- Account-creation error traces.
- Support reports with CSV attachments.
- Restored data, snapshots, or backups.
- Analytics data warehouses where permitted.
- Vendor tickets if engineers paste details.

**The origin's location does not determine the location of copies.**

### 3.3. Minimum Inventory Matrix

| Data category | Source and purpose | Intake path | Places to check |
| --- | --- | --- | --- |
| Account email | Login, appropriate notifications | Sign-up API | DB, logs, email vendor, backups, caches. |
| Course progress | Resuming lessons, instructor feedback | Learning API | Primary, replicas, queues, analytics, exports. |
| Submissions/files | Grading/feedback under conditions | Upload | Object store, CDN, scanners, AI if used, backups. |
| Security logs | Operations and incident response | Gateways/agents | APM/SIEM, alerts, support, archives. |
| Inference outputs | Personalization features if assessed | AI adapter | Model API, output store, vector indices, logs. |
| Rights/choice decisions | Enforcing purpose-based activities | Rights/consent service | State store, queues, recipient coordination, backups. |
| Employee data | Enterprise admin/training | Tenant import | HR integrations, reports, exports, vendor support. |

Do not mark "non-personal" merely because a column uses an ID instead of a name. Identifiability must be evaluated by context and combinable sources.

## 4. Mapping Regions Across the Entire Data Lifecycle

### 4.1. Phases to Inspect

A deployment-region data flow typically passes through:

1. **Collection and ingestion:** browser/mobile, DNS, edge, CDN, WAF, API gateway.
2. **Pre-storage processing:** validation, upload scanners, service compute, enrichment.
3. **Primary storage:** databases, object stores, caches, indices.
4. **Post-storage processing:** queues, batches, reporting, ETL, AI.
5. **Further use/sharing:** vendors, partner APIs, admin portals, exports.
6. **Backup/recovery:** snapshots, backups, replicas, DR.
7. **Observability and support:** logs, traces, metrics, alerts, service tickets.
8. **End of lifecycle:** deletion, archiving, lawful evidence retention, offboarding.

### 4.2. Illustrative Data Flow Diagram

~~~mermaid
flowchart TD
    U["Learner / browser"] --> E["Edge, DNS, CDN, WAF"]
    E --> API["Deployment-region API / compute"]
    API --> DB["Primary database"]
    API --> OBJ["Object storage: submissions"]
    API --> Q["Queue / events"]
    DB --> REPL["Replica / search index"]
    DB --> BK["Backup / DR"]
    Q --> JOB["Worker / ETL"]
    JOB --> WH["Warehouse / BI"]
    API --> OBS["Logs, tracing, APM / SIEM"]
    OBJ --> SCAN["Scanner / media processor"]
    API --> AI["AI/vendor API if enabled"]
    AI --> SUB["Subprocessors and vendor logs"]
    S["Purpose / law / privacy / region decisions"] -.-> API
    S -.-> Q
    S -.-> BK
    S -.-> OBS
    S -.-> AI
    I["Identity / support / admin"] --> API
    I --> DB
~~~

**Every node and arrow is a location audit item**, not an assertion that it must exist or sit in another region. Tools can deploy multiple services inside one region; conversely, "global" components may not guarantee scope as expected.

### 4.3. What Should the Data Map Represent?

For each flow: system ID, data category, subject group, purpose, source/destination, desired region, observed region, decision-maker/processor, subprocessors, remote access roles, log locations, backup locations, retention periods, deletion mechanisms, and accountable owner.

## 5. Defining "Permitted Region Scope" Per Activity

### 5.1. Never Build One Global Allowlist and Call It Done

An organization may maintain **multiple location rules** by evaluated data category or purpose. For example, an email service might require different routing and recipients than a submission-storage system.

Designs should separate:

- `storage_region_policy` per data class.
- `processing_region_policy` per workload.
- `backup_and_replication_policy`.
- `support_access_policy`.
- `recipient_and_transfer_policy` for vendors/subprocessors.
- `logging_telemetry_policy`.
- `allowed_fallback_or_dr_regions` under appropriate conditions.

All must be **bound by legal and privacy assessments**, not technical preference alone.

### 5.2. Distinguishing Desired, Approved, and Observed

| State type | Meaning | Evidence |
| --- | --- | --- |
| **Desired** | Intended architecture. | Design docs, ADRs, IaC. |
| **Approved** | Scope authorized under conditions by competent leads. | Decision records, contracts, assessments. |
| **Configured** | Currently declared parameters. | IaC state, cloud console, runtime configs. |
| **Observed** | Where live services actually run/send data. | Resource inventories, network traces, audits, DR tests. |
| **Verified** | Conclusion reconciling conditions with reality within defined scope. | Test results, reviews, and re-assessment deadlines. |

A system where `desired = approved` yet `observed` diverges **cannot be treated as passing**.

### 5.3. Exceptions Need Scope and Expiration

If data moves for emergency recovery or a specific vendor, the decision must record purpose, data categories, conditions, recipients, duration, approver, and monitoring. Never permit an `allow_any_region_forever` exception just to "avoid slowing operations."

## 6. Legal and Privacy Gates Before Configuration Gates

### 6.1. Region Settings Are Technical Controls

Choosing a region can help fulfill an **identified condition**, yet it **does not create legal grounds to process or transfer data**. You must identify sender, recipient, roles, purpose, data, and obligations under applicable law.

### 6.2. Mandatory Contextual Questions

1. Have the processing activity and purpose been defined?
2. Could any data category carry special statutory or contractual obligations?
3. Which senders, recipients, subprocessors, and legal entities participate?
4. What are actual storage, processing, remote support, and onward transfer locations?
5. Which activities count as data transfers under relevant legal regimes?
6. Which legal bases, mechanisms, procedures, or transfer conditions must be reviewed?
7. Have transparency duties, subject rights, and impacts been evaluated?
8. Are separate impact assessments, filings, notices, or approval steps required?
9. If a vendor changes regions or subprocessors, do conditions still hold?
10. If conditions are unmet, can the system **halt, minimize data, or choose another architecture**?

### 6.3. Never Equate Local Storage with Zero Sharing

A database inside one country may still allow remote queries by a vendor elsewhere. Conversely, intra-system network routing is not classified identically across all laws. Perform **specific analysis by role, access location, purpose, and conditions**.

### 6.4. Do Not Wait Until Real Data Hits Cloud Resources Before Asking Legal

Conduct reviews before **real personal data** enters a new flow. Synthetic-data tests assist engineering, yet do not replace production go-live decisions.

## 7. Auditing Default Region Settings in the Cloud

### 7.1. Default Regions Typically Apply to Only One Tool

CLIs, SDKs, IaC providers, or consoles may select a default call region. However:

- Individual resources may override region parameters.
- Certain services have global or multi-region scopes.
- Other tools or accounts carry different defaults.
- New features may fall back elsewhere when config is empty.
- Existing resources do not auto-migrate when defaults change.
- Recipients and log pipelines may run independently of defaults.

**A `DEFAULT_REGION` environment variable does not prove every resource sits in that region.**

### 7.2. Inventory Across Accounts, Projects, Subscriptions, and Environments

Do not inspect only the main production account. Check:

- Do dev/staging/test environments accidentally hold production copies?
- Which regions do AI, BI, security, and support team projects use?
- Do vendor-managed resources appear in separate accounts?
- Were manually provisioned resources outside IaC missed?
- Are there DR/recovery accounts active only during incidents?
- Do multi-tenant/shared infrastructure paths need separate scoping?

### 7.3. Global Services Are Not "Data-Free"

DNS, identity, certificates, monitoring, or management planes may operate globally by provider architecture. Read **service-specific specs** and processed data: record names, IPs, user identifiers, request metadata, tokens, and audits.

Neither claim all global services store personal data out of region, nor assume they automatically satisfy every regional requirement.

### 7.4. Exact Endpoint Configuration

Region-specific endpoints may be needed for APIs or vendors. A hostname like `api.vendor.example` is insufficient proof of processing location. Cross-check **documentation, service configs, live requests, committed processing regions, and secondary paths**.

## 8. Infrastructure as Code and Policy-as-Code

### 8.1. Why Inspect IaC?

IaC describes intent: where compute, databases, storage, queues, KMS, and backups deploy. Pull requests allow pre-creation review of region changes.

However, **IaC is not the sole source of truth**: console edits, autoscaling, managed services, external vendors, and runtime states still happen.

### 8.2. Configuration Checks to Include

- Regions explicitly declared on every required provider/module.
- Disallow wildcard regions when scope demands restriction.
- No personal-data resource created in unapproved regions.
- Database replicas, object replication, and backup targets listed.
- KMS/key services aligned with assessed data and conditions.
- Log exporters, monitoring workspaces, and object archives bound to regions.
- Ephemeral environments free of out-of-scope real data copies.
- DR/failover prevented from auto-engaging unassessed regions.
- Global/multi-region services flagged as **requiring separate assessment**.
- Exceptions carry owners, tickets, scopes, and expirations.

### 8.3. Conceptual Policy-as-Code Example

~~~yaml
# LEARNING EXAMPLE — not real syntax for any specific cloud policy engine.
policy_id: learning-data-location-demo-v1
status: illustrative_not_approved
data_class: learner_personal_records
purpose_scope:
  - learning-service-delivery
environment_scope:
  - production
desired:
  primary_storage_region: region-approved-A
  workload_processing_regions:
    - region-approved-A
  backup_regions:
    - region-approved-A
  telemetry_regions:
    - region-approved-A
  vendor_api_recipients: []
deny_by_default:
  unlisted_new_regions: true
  unreviewed_cross_region_replication: true
  new_vendor_endpoint_without_review: true
review_required:
  - global_service_with_personal_data
  - remote_support_from_unassessed_location
  - new_subprocessor_or_transfer
  - disaster_recovery_region_change
  - new_ai_workload_or_log_sink
approval_ref: pending_real_review
owner: learning-data-governance
example_only: true
~~~

### 8.4. Caution on "Deny by Default"

Blocking unlisted resources reduces misconfiguration, yet **must never break service recovery without fallback options**. Design DR/emergency flows ahead of time with clear scope and conditions rather than opening `allow_all_regions` under stress.

### 8.5. Combine Pre-Deploy and Post-Deploy

- **Pre-deploy:** static IaC analysis, policy evaluation, code review.
- **Deploy-time:** resource creation permissions, region restrictions, resource spec checks.
- **Post-deploy:** live resource inventory, service configs, network and event inspection.
- **Periodic:** drift detection, vendor updates, restore/failover drills.
- **Decommission:** remove temp copies, revoke permissions, verify no data lingers beyond lifecycle.

**Checking only before merge is inadequate when a console edit can shift live state.**

## 9. Databases: Primary, Replicas, Search, and Caches

### 9.1. Primary Database

Inspect **region, instance/cluster, storage, encryption, read endpoints, admin paths, and backup policies**. A primary DB endpoint in the expected region does not prove logs, backups, or replicas share that region.

### 9.2. Read Replicas and Multi-Region Databases

Replicas may exist to lower latency or aid recovery. Determine **where copies actually reside, what replicates, who reads them, and how replication stops**.

Some databases offer global/multi-region features, read caches, or automatic failover. Never enable defaults without knowing real processing scope and applicable conditions.

### 9.3. Search Indices and Vector Databases

Search indices may store names, assignment text, or learner-linked embeddings. Check **index clusters, snapshots, ingest pipelines, query logs, and replication**; never dismiss indices as "just auxiliary data."

### 9.4. Caches and Session Stores

Caches may hold learner objects, tokens, quiz results, or sensitive values in keys/values. Verify region, cross-region caches, TTL, eviction, snapshots, and debug access.

Avoid email/phone cache keys when opaque IDs work; key names themselves leak into logs.

### 9.5. Connection Pooling and Read Routing

A read router may steer queries to an out-of-region replica. Test **actual execution paths across request types**, not writes alone. Also check how failover alters routing.

### 9.6. Useful Verification Signals

- Resource regions and health state.
- Replication topology and destinations.
- Snapshot/backup locations.
- Active connection endpoints.
- Query/slow-log destinations.
- Whether indexed/cached data falls within assessed groups.
- Expiration and read scopes for admin and vendor/support accounts.

## 10. Backups, Snapshots, DR, and Failover

### 10.1. Backup Regions Can Differ from Primary

Recovery is a legitimate organizational goal, yet copying data to a standby region must be **assessed and documented**. Enabling "cross-region backup" cannot be treated as a harmless toggle.

### 10.2. Separating Copy Layers

| Copy layer | Questions |
| --- | --- |
| Automated backups | Storage location, duration, permissions, encryption keys, restore rules? |
| Manual snapshots | Who created them, where stored, were test copies forgotten? |
| Cross-region replication | Which data, scheduled or continuous, how stopped? |
| Disaster recovery standby | Holds live data, readable, or infrastructure-only? |
| Restore to test | Could production data surface in unapproved regions/environments? |
| Long-term retention archives | Which service/region holds long-term archives, and what access policy applies? |

### 10.3. Failover Must Not Become a Surprise Privacy Decision

A regional outage can trigger **automatic failover** elsewhere. If the standby region is unassessed, the system may shift data out of scope while responders focus entirely on recovery.

Designs should establish:

1. Assessed DR regions per data category.
2. Runbooks and authorized decision-makers.
3. Review of legal/privacy conditions per scenario.
4. Failover/restore drills using synthetic data or authorized scopes.
5. Monitoring of live transfers/replicas.
6. Safe failback or continuation paths.
7. Post-incident verification of copies and credentials.

### 10.4. Emergencies Do Not Automatically Waive Conditions

Do not assume "losing the primary region" permits moving all data anywhere. Emergencies may invoke specific legal provisions or exceptions, **not assumptions born of operational pressure**.

### 10.5. Backups Can Resurrect Old Decisions

After a restore, revoked grants, deletion requests, choice flags, or ended sharing programs may revert to stale states. Implement a **reconcile-current-decisions** step before serving restored data.

### 10.6. Controlled Drills

DR drills need not restore **full real learner records** in another region. Use synthetic datasets, small permitted subsets, or configuration simulations to validate behavior before touching real data.

## 11. Logs, Metrics, Tracing, APM, and SIEM

### 11.1. "Metadata Only" Can Still Be Personal Data

IPs, user IDs, token fingerprints, lesson URLs, timestamps, and behavioral sequences can link to individuals. Examine **field types, identifiability, and recipients**.

### 11.2. Points Where Logs Easily Escape Chosen Regions

- Agents shipping logs directly to SaaS observability platforms.
- API gateways logging full request/response bodies.
- Error reporting attaching exception payloads.
- Traces carrying URLs or headers with identifiers.
- SIEMs centralizing logs across cloud accounts.
- Alerts dispatched to vendor email/chat/tickets.
- Support session recordings capturing screens with personal data.
- Log archives or object buckets replicated elsewhere.

### 11.3. Required Checks

| Question | Evidence |
| --- | --- |
| Which service/region hosts log sinks? | Agent, exporter, endpoint, account configs. |
| What personal data appears in payloads? | Synthetic-data tests, schema/field inspection. |
| Which vendors/subprocessors access logs? | Contracts, data flows, roles, support models. |
| Where is retention set and enforced? | Consoles/configs, purge verification. |
| Do alerts auto-attach raw data? | Incident/notification tests. |
| How are logs handled on conditional deletion/restriction? | Retention/rights analysis, exceptions, and evidence. |

### 11.4. Do Not "Fix" Gaps by Blindly Disabling All Audits

Audit logs may be essential for security, legal compliance, and incident response. The sensible path is usually **logging only needed metadata, redacting contents, scoping access permissions, restricting storage regions, and setting fitting TTLs**. Where laws require retaining evidence, separate evidentiary purposes from reuse.

## 12. Object Storage, File Uploads, CDNs, and Content Processing

### 12.1. User Files Contain Multiple Data Layers

A submission may carry learner names, classmates' names, photos, internal docs, EXIF metadata, or sensitive info. A properly regioned bucket **does not prove the entire upload pipeline stays in scope**.

### 12.2. Auxiliary Services to Audit

- Virus/malware scanning.
- Document conversion or thumbnailing.
- OCR and text extraction.
- Media transcoding.
- Indexing and search.
- CDN/edge caching.
- Backups/snapshots and object versioning.
- Previews/attachments inside support tickets.
- AI summarization or moderation where used.
- Link-sharing and download mechanisms.

### 12.3. CDNs and Edge

A CDN may serve and cache content across many locations depending on config and service behavior. Distinguish **public files**, **controlled files**, and **uploaded personal data**. Ask about cache locations, policies, TTLs, invalidation, signed URLs, logs, operators, and disabling out-of-scope caching when needed.

Never assume "origin bucket is in region" means **every edge node stays in region**.

### 12.4. Expiring Links Do Not Recall Downloaded Files

A short-lived signed URL limits future downloads; it does not erase files already downloaded onto recipient devices or systems. This matters when mapping **where data may persist out of region**.

### 12.5. Object Metadata

Filenames, paths, tags, content types, EXIF data, and thumbnails can convey personal data. Minimization and region checks must cover **metadata and derivatives**, not merely raw file bodies.

## 13. Queues, Streams, Webhooks, ETL, and Data Warehouses

### 13.1. Message Brokers Can Create Separate Copies

A course-completion event may reside in queues, dead-letter queues, logs, and consumer stores. Audit broker regions, replication, retention, access, replay, and consumer destinations.

### 13.2. Streaming/CDC

Change data capture can continuously push DB edits to warehouses or external services. Enabling one connector creates a **persistent transfer stream**, demanding review of purpose, scope, regions, schema drift, and termination conditions.

### 13.3. Batch ETL and Service Accounts

A job may run in another region from the DB and stage temporary files in object storage. Check **compute regions, read endpoints, staging buckets, job logs, temp files, orchestration, and target warehouses**.

### 13.4. Warehouses and BI

Data warehouses aggregate multiple tenants and detailed behavior. Cross-workspace dataset sharing, scheduled report emails, and data extracts require **separate region/recipient checks**.

### 13.5. When Stopping Data Transfers

When a purpose or contract ends, stopping only the primary scheduler is insufficient. Check **queue backlogs, retries, CDC connectors, API tokens, webhooks, workers, and generated exports** so zero transfers fire past the cutoff.

### 13.6. Event Replay

Old events may replay after permissions or transfer conditions change. For relevant operations, workers must validate **current state** and necessary fields rather than treating historical events as perpetual permission.

## 14. KMS, Secrets, Key Management, and Encrypted Data

### 14.1. Key Region Does Not Prove Data Region

Encryption keys may reside in an approved region while encrypted data replicates elsewhere. **Encryption mitigates certain security risks; it does not render a data transfer nonexistent**.

### 14.2. Factors to Inspect

- In which region is data stored?
- Which keys are used, and who may invoke decrypt?
- Key export/replication rules and multi-region keys if used.
- Whether secret managers hold tokens or sensitive data, and where.
- Where KMS/HSM/secret retrieval logs go.
- Recovery keys, backup secrets, and support access.
- Key revocation mechanisms and backup/DR impact.

### 14.3. Risks of "Encrypt First, Ship Anywhere"

Encrypted data may still be decrypted by recipients via contract/tech or linked to individuals through metadata. Transfer condition reviews depend on **activity and applicable law**, not merely encrypted status.

### 14.4. Backup Keys and Recovery

If backups live in one region while keys are unreachable during DR, recovery fails. Conversely, **syncing keys across regions** must be evaluated alongside data and access permissions—never flipped on purely for convenience.

## 15. Identity, System Administration, and Remote Support

### 15.1. Remote Access Without a Database Copy Still Counts

A support engineer may view a screen from another country. This can constitute **cross-location data access** requiring privacy and legal review even while the DB stays in its chosen region.

### 15.2. Access Matrix Should Cover

| Who | Accesses what | From where | Under what conditions |
| --- | --- | --- | --- |
| Internal SRE | Configs and operational logs. | Managed devices/channels. | Task-based, least privilege, and audited. |
| Support agent | Learner ticket status/metadata. | Organization support tools. | Only relevant record and purpose. |
| Vendor engineer | Infrastructure or diagnostic views. | Assessed regions/channels. | JIT, approval, scoped rights, logged. |
| Database admin | Production records when necessary. | Controlled access paths. | Specific scope/action and post-audit. |
| Account recovery | Admin/account recovery paths. | Standby mechanisms. | Emergency runbook, identity verification, evidence. |

### 15.3. Separate Infrastructure Admin From Content Read Access

Engineers fixing networking or IAM rarely need to read learner submissions. Separate **resource-control permissions** from **personal-data read permissions**.

### 15.4. Break-Glass Is Not a Legal Bypass

Severe incidents may invoke pre-designed emergency paths; they do not automatically authorize arbitrary regions, recipients, or purposes. Enforce **conditions, time limits, monitoring, revocation, and post-event audits**.

### 15.5. Support Recordings

If remote support sessions are recorded, videos may capture personal data and become out-of-region copies. Define **storage location, viewers, purpose, and retention**, and mask or omit unnecessary fields.

## 16. AI, Inference, Embeddings, and External Model Services

### 16.1. Model Endpoints Can Differ From Source Data Locations

A DB sits in region X while AI APIs process prompts in region Y or carry opaque regional scopes. Verify **actual inference location**, logs, files, model providers, and subprocessors.

### 16.2. AI Data Spans Multiple Layers

- User prompts and instructions.
- Retrieved context from lessons, submissions, or docs.
- Request metadata, tokens, user IDs where present.
- Uploaded files, images, audio.
- Model outputs and learner inferences.
- Embeddings/vectors tied to records.
- Safety/abuse logs and telemetry.
- Caches, feedback, model training where applicable.
- Subprocessors or foundation-model providers.

### 16.3. "No Training Use" Alone Is Insufficient

Even when terms bar training, vendors may process or retain **prompts, abuse logs, caches, and metadata** under separate rules. Region checks must inspect **every data layer**.

### 16.4. Retrieval by Tenant and Region

A vector index spanning tenants A and B could inject tenant B snippets into a tenant A prompt if constraints fail. That creates both a privacy breach and an **out-of-scope data transfer** when calling external model APIs.

### 16.5. Lower-Data Alternatives

Courses can be recommended from **topics a learner just selected** instead of shipping full histories, grades, and submissions. Prioritize **not transmitting unneeded data** before evaluating regions and transfer conditions.

### 16.6. Check Feature Regions, Not Just Vendor Accounts

A single provider may offer tiers and features with **divergent processing scopes**. Do not apply API A's assurances to API B, or one model/region's guarantees to all models without evidence.

## 17. Placing Data Locations Inside the Subject Rights Lifecycle

### 17.1. Rights May Have to Execute Across Multiple Regions

When learners request access, rectification, deletion, or objection under applicable terms, you must locate their data across **sources, copies, recipients, logs, backups, AI, and relevant regions**.

A location inventory identifies whom to coordinate with; it does not by itself decide legal rights or exceptions.

### 17.2. Deleted in Primary Region, Still Alive in Copies

Running a primary DB delete is insufficient to conclude all copies are handled. Check **replicas, caches, search, queues, object versioning, backups, vendors, and derived data products**, alongside valid retention exceptions.

### 17.3. Distinguish Deletion, Processing Restriction, and Evidence Retention

Some data must be retained for specified legal/conditional purposes. **Retention does not authorize continued syncing to other regions or recipients**. Enforce strict purpose, access controls, and duration.

### 17.4. When Users Withdraw Optional Feature Choices

If a processing/sharing flow truly relies on consent, choice changes must take effect under applicable rules. **Never treat a worker's existing token as proof a flow remains permitted** once purpose state flips.

### 17.5. Third-Party Data Inside Uploaded Files

A learner upload may contain photos, narratives, or identities of others. Moving that file out of region or to external vendors requires assessing **third-party data**, not only the account holder.

## 18. Region Configuration Dossier — Single-Source-of-Truth Sample

A **location register** should describe approved scopes and observed locations, not merely region codes.

~~~yaml
# LEARNING EXAMPLE — not a legal policy or production-ready cloud configuration.
location_review_id: REGION-CHECK-DEMO-010
review_status: draft_not_approved
service_name: SECURITY_DATA_PROTECTION_PRIVACY
system_ref: learning-platform
scope:
  environment: production
  data_categories:
    - learner_account_data
    - learning_progress
    - uploaded_assessments
  purposes:
    - course_delivery
    - teacher_feedback_when_applicable
  tenants_ref: scoped-learning-tenants
decision:
  applicable_law_and_contract_review_ref: pending
  cross_border_transfer_analysis_ref: pending
  notice_and_rights_review_ref: pending
  authorized_approver_ref: null
desired:
  primary_database_region: REGION-APPROVED-A
  object_storage_region: REGION-APPROVED-A
  compute_regions:
    - REGION-APPROVED-A
  backup_regions: []
  replication_regions: []
  monitoring_locations: []
  ai_processing_locations: []
  remote_support_locations: []
  allowed_recipient_refs: []
observed:
  resource_inventory_ref: pending
  network_egress_ref: pending
  support_access_report_ref: pending
  vendor_subprocessor_review_ref: pending
  disaster_recovery_test_ref: pending
controls:
  allow_new_region_only_after_review: true
  failover_region_requires_scope_verification: true
  schema_and_egress_monitoring_required: true
  runtime_location_check_required_for_relevant_dataflows: true
findings:
  - id: REGION-FINDING-DEMO-01
    issue: backup_destination_not_yet_verified
    status: open
    gate: no_unreviewed_production_copy
approval:
  decision: blocked_pending_evidence
  effective_from: null
  effective_until: null
  scope_verified_at: null
example_only: true
~~~

### 18.1. Do Not Infer Real Approval from the Word "Approved"

`REGION-APPROVED-A` is an illustrative placeholder. Real systems must bind **locations, services, data categories, purposes, conditions, accountable leads, evidence, and validity dates**.

### 18.2. Unknown Fields Must Be Findings

If backup destinations are unverified, do not leave `backup_regions: []` and claim no backups exist. Separate **"verified absent"** from **"missing information."**

### 18.3. A Register Does Not Replace Runtime Verification

Records enable comparison, yet do not prove live resources/endpoints comply. Follow up with resource inventories, tests, and drift assessments.

## 19. End-to-End Region Configuration Checking Process

### 19.1. Step 1 — Define Scope

Specify:

- Covered services, cloud accounts, projects, tenants, and environments.
- Which personal data categories may pass through.
- Purposes, sharing flows, and relevant recipients.
- Location scopes already **justified and approved**.
- Who owns policies, who tests, and who signs off residual risk.

Never begin by "moving every region to X" before knowing **whether location X suits the relevant activities**.

### 19.2. Step 2 — Inventory Desired vs. Observed

Compare:

- IaC/configs in source control.
- Live resources in the cloud control plane.
- Live application endpoints/configs.
- Network egress and data sinks.
- Recipients/vendors/subprocessors.
- Backup/DR and recovery scenarios.
- Credentials/support access and usage locations where relevant.

A script listing instances in one account is **part of** an inventory, not proof of system-wide completeness.

### 19.3. Step 3 — Choose Verification Methods

| Audit group | Method |
| --- | --- |
| Resource location | API/console inventories, IaC state, configuration policies. |
| Data location | Data lineage, object metadata, service architectures, testing. |
| Endpoint/recipient | Client configs, egress gateways, network traces, contextual DNS/routes. |
| Vendor processing | Contracts, exact plans/features, subprocessors, support/telemetry docs. |
| Remote access | IAM/PAM, scoped access logs, support models. |
| DR/backup | Replication settings, backup policies, restore/failover drills. |
| Actual sent data | Synthetic payload tests, log masking checks, schema inspection. |
| Legal conditions | Assessment dossiers, scoped decisions, applicable duties. |

### 19.4. Step 4 — Log Findings Rather Than a Simple "X"

For each gap, log: resource/flow, data class, desired, configured, observed, severity, evidence, owner, remediation, blocking conditions, and retest result.

### 19.5. Step 5 — Verify Remediation

Do not close a finding simply because a pull request merged. Confirm **resources changed, live flows match, out-of-scope copies were assessed/handled, and old jobs stopped generating new data**.

### 19.6. Step 6 — Retain Records and Trigger Re-Evaluation

Decisions should hold **version, verification date, covered systems, limits, and review cadence**. Whenever SDKs, services, providers, regions, subprocessors, or data flows change, never assume old evidence stays valid.

## 20. Auditing Cloud Resources and IaC via Matrix

Systems may span multiple clouds or managed services. The table below is a **check-target checklist**, not a claim that every provider exposes identical attributes or APIs.

| Resource | Configs to inspect | Runtime evidence | Common drift |
| --- | --- | --- | --- |
| Compute VM/container/serverless | Region/zone, network, image, env vars. | Workload/instance inventory, deploy events. | New workers using another default region. |
| Database | Primary, replicas, read routing, backups. | Cluster topology, snapshot reports. | Unreviewed replicas/backups out of region. |
| Object store | Bucket region, replication, versioning, lifecycle. | Object metadata and replication status. | Uploads land in region then auto-copy away. |
| Cache | Node region, replicas, snapshots. | Cache cluster and policy. | Session data mirrored out of scope. |
| Search/vector index | Index location, ingest, snapshots, query logs. | Resource inventory, retrieval tests. | Embeddings stored elsewhere from source DB. |
| Queue/stream | Broker region, replication, DLQ, retention. | Broker/consumer inspection. | Events routed via shared cluster in another region. |
| ETL/batch | Runtime, staging, output, orchestration. | Job run records, artifact locations. | Temp exports landing in another project. |
| Monitoring/APM | Collector, exporter, SaaS endpoint, log retention. | Network traces, consoles, redacted log samples. | Email-laden logs going to a global endpoint. |
| CDN/edge | Origin, cache policy, edge behavior, logs. | Synthetic-data tests, vendor assurances. | Personal files cached at out-of-scope edges. |
| KMS/secrets | Key location, replication, access rights. | Key inventory and audits. | Secrets/keys copied into new regions. |
| AI/ML | Inference endpoint, model service, logs, vector indices. | Vendor terms, API configs, traces. | Prompts following default model/routing. |
| Identity/support | IdP, remote operators, session recordings. | Access models, audits/location reviews. | Remote support able to view data. |
| Backup/DR | Snapshot destinations, failover targets, restore regions. | Backup inventories, DR drills. | Automatic failover into unlisted regions. |

### 20.1. Never Substitute One Check for Everything

Cloud API resource checks **miss** HTTP payloads received by vendors. Egress checks **cannot see** where vendors store internal logs. Sources must be **cross-checked**, not substituted.

### 20.2. Low Permissions Cause Incomplete Inventories

If an audit tool lacks permissions to list certain accounts or regions, the honest conclusion is **"insufficient coverage,"** not **"no resources exist."** Record access limits and owners to resolve them.

## 21. Policy-as-Code Blocking Out-of-Scope Regions

### 21.1. Enforcement Points

1. **Source review:** rules on IaC modules.
2. **CI/CD:** block pull requests provisioning resources outside assessed regions.
3. **Cloud governance:** restrict resource creation or modification under fit conditions.
4. **Runtime:** adapters validating endpoints/recipients prior to dispatch.
5. **Configuration drift:** alert when live resources diverge from IaC/decision records.
6. **Data catalog:** attach data class, purpose, and region mandates to data assets.

A policy inspecting only VM `region` attributes misses **backups, logs, CDNs, AI, and remote support**.

### 21.2. Policy Input Shape

~~~json
{
  "request_id": "REGION-POLICY-DEMO-010",
  "environment": "production",
  "data_class": "learner_personal_records",
  "purpose_ref": "course_delivery",
  "resource_type": "database_replica",
  "target_region": "REGION-CANDIDATE-B",
  "approved_region_set_ref": "REGION-APPROVAL-DEMO-V1",
  "resource_owner": "learning-infrastructure",
  "evidence_status": "not_verified",
  "example_only": true
}
~~~

### 21.3. Guardrails Must Validate Full Scope

A sound policy checks **data class + purpose + resource type + target + environment + decision version + validity window**, rather than checking target against one generic region list.

### 21.4. Never Let Callers Self-Approve Regions in Requests

If a caller can supply `approved=true` or edit `allowed_regions` in the payload to pass the gate, the policy is toothless. Pull decisions from **trusted sources** governed by change controls and separation of duties.

### 21.5. Monitor Beyond Resource Creation

Blocking provisioning helps, yet existing resources can toggle replication via separate APIs or enable new features. Monitor the **entire lifecycle**, not only create events.

## 22. Contextual Region-Check Pseudocode

The TypeScript snippet below shows how systems evaluate **scope for a processing action**. It does not determine applicable law or transfer legality.

~~~typescript
type LocationDecision =
  | { effect: "deny"; reason: string }
  | { effect: "review"; reason: string }
  | {
      effect: "allow";
      policyVersion: string;
      obligation: "minimal_location_audit";
    };

type RegionScope = {
  policyVersion: string;
  status: "draft" | "active" | "suspended" | "revoked";
  dataClass: string;
  purposeId: string;
  permittedDestinations: string[];
  validFromMs: number;
  validUntilMs: number;
};

type TrustedLocationRequest = {
  policy: RegionScope | null;
  dataClass: string;
  purposeId: string;
  destinationId: string;
  nowMs: number;
  applicableConditionsVerified: boolean;
  recipientVerified: boolean;
  dataFlowVerified: boolean;
  unresolvedBlockingFinding: boolean;
};

function evaluateDataLocation(
  input: TrustedLocationRequest
): LocationDecision {
  // Technical logic sample: does not legally classify transfers.
  // Policy, recipient, and timestamp must come from trusted backend sources.
  const p = input.policy;
  if (p === null || p.status !== "active") {
    return { effect: "deny", reason: "location_policy_not_active" };
  }

  if (!input.applicableConditionsVerified) {
    return { effect: "review", reason: "privacy_conditions_unverified" };
  }
  if (!input.recipientVerified || !input.dataFlowVerified) {
    return { effect: "review", reason: "recipient_or_flow_unverified" };
  }
  if (input.unresolvedBlockingFinding) {
    return { effect: "deny", reason: "blocking_finding_open" };
  }
  if (input.nowMs < p.validFromMs || input.nowMs >= p.validUntilMs) {
    return { effect: "deny", reason: "approval_window_invalid" };
  }
  if (p.dataClass !== input.dataClass ||
      p.purposeId !== input.purposeId) {
    return { effect: "deny", reason: "scope_mismatch" };
  }
  if (!p.permittedDestinations.includes(input.destinationId)) {
    return { effect: "deny", reason: "destination_not_in_scope" };
  }

  return {
    effect: "allow",
    policyVersion: p.policyVersion,
    obligation: "minimal_location_audit"
  };
}
~~~

### 22.1. Function Limitations

This function does not confirm whether **destination is truly the final processing location**, nor analyze laws, roles, or identifiability. For live cloud/AI services, maintain verified mappings from **endpoint → service → region/processing terms → subprocessors**.

### 22.2. Execution-Time Checks

A job enqueued while a region was in scope may execute **after approvals expire** or after a vendor switches endpoints. Re-verify conditions immediately prior to writing/sending data to destinations.

### 22.3. Race Conditions and Observation Timing

Even when checked at start, endpoints might re-route between check and send. Examine **pinning/config controls, versioning, and live monitoring** per architecture without claiming absolute control over every network hop.

### 22.4. When Policy Sources Are Unavailable

For sensitive-data flows, never fail open with `allow_any_destination` when policy engines glitch. Emergency bypasses, if needed, must be **pre-designed, conditional, and evidenced**, rather than casually dropping checks.

## 23. Illustrative Terraform/IaC Testing

The snippet below is **hypothetical HCL** pointing out locations to inspect; `hypothetical_database` is not an executable resource type.

~~~hcl
# PSEUDOCODE HCL - NOT DIRECTLY APPLICABLE TO ANY CLOUD PROVIDER.
variable "approved_primary_region" {
  type = string
}

variable "approved_backup_regions" {
  type = list(string)
}

resource "hypothetical_database" "learner_progress" {
  region          = var.approved_primary_region
  data_class      = "learner_personal_records"
  purpose_id      = "course_delivery"
  backup_regions  = var.approved_backup_regions
  enable_global_replication = false
}

resource "hypothetical_log_sink" "api_logs" {
  region = var.approved_primary_region
  redact_fields = ["email", "assessment_content", "auth_token"]
}
~~~

### 23.1. Correct Takeaways

- Individual resource regions should be explicit where relevant.
- Backups/replication require explicit lists and review.
- Log sinks operate independently of databases.
- Data class and purpose can drive policy selection.
- Detect **resources unmanaged by IaC**.

### 23.2. False Inferences to Avoid

Adding `region` and `redact_fields` to HCL does not mean a cloud provider supports those attributes. **Real syntax, service behavior, and regional boundaries must be verified against current provider documentation** and tested live.

### 23.3. Change Control

A pull request updating `approved_backup_regions` should never merge solely on passing syntax checks. Reconcile against **backup-region authorizations and corresponding transfer conditions** prior to rollout.

## 24. Checking Network Egress and Target Endpoints

### 24.1. Reaching a Hostname Does Not Prove Data Location

DNS can resolve varying IPs, and endpoints may sit behind CDNs/proxies or multi-tier SaaS platforms. IP geolocation is only a **coarse hint**, insufficient for legal conclusions or true processing locations.

### 24.2. Combine Multiple Sources

- Vendor API/SDK configs, endpoints, and accounts.
- **Data-minimized** network flows and egress gateway logs.
- Services and regions under scoped contracts/documentation.
- Subprocessor and support/backup/telemetry info.
- Test traces covering upload, error, and retry branches.
- Data lineage showing **which data categories** cross each endpoint.
- Plan-specific vendor region configuration evidence.

### 24.3. Egress Allowlists

Egress policies restricting requests to **evaluated destinations** reduce accidental leaks to out-of-scope endpoints. However:

- Vendor IPs/domains may rotate.
- One domain may serve multiple functions under different purposes.
- HTTPS hides payloads from network middleboxes; inspect payloads at appropriate layers.
- Webhooks/callbacks create inbound/outbound loops.
- Valid endpoints may still receive **excess fields**.

Combine **destinations, service identities, purposes, and data contracts**, not firewalls alone.

### 24.4. Never Log Personal Payloads as Proof

Use synthetic payloads in testing; in operations record **destination ref, policy version, action, data class, and outcome** rather than full request bodies unless essential.

## 25. Runtime Checks: Beyond Reading Desired Configurations

### 25.1. Technical Test Scenarios

Test with representative synthetic data across flows:

- Account sign-up and notification emails.
- Progress saves and replica reads.
- Assignment upload/grading and thumbnail generation.
- Error handling emitting traces.
- Course-completion events crossing queues and BI.
- AI recommendations from user-selected topics.
- Backup/restore or DR drills.
- Simulated vendor support access to a mock resource.
- Conditional deletion/pause and pending-job cleanup.

### 25.2. Evidence to Collect

| Question | Expected evidence |
| --- | --- |
| Where does the primary DB actually live? | Resource inventory / cluster topology. |
| Where do read queries route? | Routing and replica inspection. |
| Are files cached at edges? | CDN behavior tests and verified configs. |
| Where do logs/traces ship? | Exporter configs and network traces. |
| Where do events and DLQs reside? | Broker resources, consumer destinations. |
| Where does AI process requests? | Endpoints, scoped contracts/docs, runtime configs. |
| What remote support rights exist? | Role/access design, protected audits. |
| Where do backups/failover replicate? | Backup inventories and DR drills. |
| Do deletions/restrictions reach relevant places? | Workflow outputs under applicable conditions. |

### 25.3. Do Not Test Everything Using Production Data

Regional audits rarely require **copying real learner files everywhere to watch where they land**. Use synthetic data, test environments, or controlled config checks. If real data inspection is unavoidable, assess purpose, grounds, scope, and safeguards first.

### 25.4. Testing Mechanisms Must Not Expand Permissions

A test script enumerating resource regions needs read-list access to metadata, **not full access to read learner assignments**. Scope script permissions by duty, log metadata, and keep secrets out of reports.

## 26. Negative Test Matrix: Detecting Region Mismatches

| Scenario | Expected outcome |
| --- | --- |
| Provision DB outside approved regions. | Blocked or detected; zero real data admitted until resolved. |
| Enable out-of-scope cross-region replica. | Guardrail denies/blocks relevant data. |
| Enable auto-backup copies to unreviewed destination. | No production copies leave scope. |
| Manual console resource missing from IaC. | Drift inventory alerts; owner and decision required. |
| Worker picks a different default region. | Related data blocked from unapproved target. |
| Unassessed global cloud service used. | Creates finding requiring explanation; never auto-passes. |
| Log agent sends test email to new endpoint. | Egress caught and fixed; zero excess logs allowed. |
| Trace captures raw request body. | Masking/minimization check fails. |
| CDN caches learner files contrary to desired config. | Risky path stopped; cache policy reviewed and fixed. |
| DB routes reads to out-of-region replica. | Test detects and enforces routing limits. |
| AI API switches default model/region. | No unassessed personal data auto-transmitted. |
| Vendor adds a log-processing subprocessor. | Triggers conditional privacy/vendor review. |
| Support logs in from an out-of-scope location. | Access controlled and duties/roles reviewed. |
| Failover shifts to unassessed region. | Prevented/controlled by design; no unbounded exceptions. |
| Backlog queue fires after program revocation. | Re-checks live state and halts flow as required. |
| KMS key sits in region while data backup sits elsewhere. | Finding raised on copy; never passed solely on key region. |
| Restore revives disabled sync setting. | Re-applies current state before serving traffic. |
| Dashboard shows primary region while API lacks secondary-account permissions. | Reports missing coverage, never "no resources exist." |
| Learner cohort switches tenants. | Jobs/exports follow new tenant and conditions, not stale membership. |
| Deletion processed at source while replica keeps rows. | Coordinated per obligations across each store. |
| Vendor claims "EU region" with unclear support/logs. | Require evidence; never auto-accept or draw unlawful conclusions. |
| Endpoint rotates IPs dynamically via CDN. | Do not rely solely on IP geolocation. |

### 26.1. Tests Must Record Scope

Every test outcome needs **service, build, environment, data class, purpose, date, and tested path**. "Pass" on one endpoint does not certify the whole system.

### 26.2. A Failed Check Does Not Automatically Mean a Legal Violation

Out-of-scope configuration **may represent a configuration risk or an activity needing remediation**. Investigate whether real data actually moved, under what conditions and duties, and decide response actions—never declare a legal breach from a single raw alert alone.

## 27. Illustrative JSON for Region-Check Evidence

~~~json
{
  "check_id": "REGION-CHECK-EVIDENCE-DEMO-010",
  "system_ref": "learning-platform",
  "environment": "synthetic-test",
  "data_class": "learner_personal_records",
  "purpose_ref": "course_delivery",
  "resource_ref": "demo-backup-job",
  "configuration_region": "REGION-APPROVED-A",
  "observed_destination_region": "REGION-CANDIDATE-B",
  "expected_scope_ref": "REGION-APPROVAL-DEMO-V1",
  "result": "requires_review",
  "source": "controlled_configuration_and_runtime_test",
  "payload_personal_data_logged": false,
  "evidence_ref": "SAFE-TEST-TRACE-010",
  "owner": "learning-infrastructure",
  "blocking_effect": "no_unreviewed_production_copy",
  "reviewer_ref": null,
  "verified_at": null,
  "example_only": true
}
~~~

### 27.1. Evidence Must Reflect Uncertainty

`observed_destination_region` may reflect the control-plane resource region without proving a vendor's inner processing location. Where details are inferred, log **evidence sources and limitations**, avoiding phrasing that claims direct measurement.

### 27.2. Never Store Personal Data to Prove Data Stayed Put

Location-policy audits need only resource IDs, data classes, configured/observed regions, timestamps, and policy versions—never full learner assignments or raw query payloads attached to audit events.

## 28. Handling Discovered Region Misconfigurations

### 28.1. Remediation Workflow

1. **Detection:** drift in IaC, resources, vendor endpoints, or runtime.
2. **Data identification:** categories, scale, subjects, timeframe, purposes.
3. **Actual scope:** was an empty resource created, or did real data process/transfer?
4. **Containment:** halt or isolate appropriate flows while preserving evidence safely.
5. **Assessment:** privacy/legal/security/incident owners determine risk and obligations.
6. **Remediation:** update configs, tear down replicas/sinks, purge copies, revoke tokens, notify recipients if needed.
7. **Verification:** retest data flows, inspect remaining copies/backups and queued jobs.
8. **Closure:** document decisions, residual status, and recurrence prevention.

### 28.2. Never Delete Logs or Evidence Arbitrarily

If out-of-scope transfers are suspected, **preserve minimal evidence per procedure and law**. Never wipe records just to make systems look clean.

### 28.3. Remediation Goes Beyond Editing Config Parameters

Moving a primary DB back to the right region does not purge **backups, object copies, logs, caches, or downstream datasets** generated elsewhere. Vendor coordination and copy cleanup may be required.

### 28.4. Never Retroactively Rubber-Stamp Incidents

Data paths that crossed boundaries out of scope must be assessed and handled honestly. Never backdate approvals or flip findings to "pre-approved" to evade investigation.

## 29. Change Control During System Upgrades

### 29.1. Changes That Should Trigger Review

- Creating new regions or cloud accounts.
- Converting databases from single-region to global/multi-region.
- Enabling replication, backup copies, or archives.
- Switching log/APM/SIEM providers.
- Adding CDNs, edge compute, or file scanners.
- Changing email/SMS/push/analytics services.
- Adding AI, models, or inference endpoints.
- Adding data warehouses, vector indices, or search replicas.
- Opening support in new locations or external parties.
- Changing data classes, purposes, tenants, or subject groups.
- Modifying vendor terms, processing regions, or subprocessors.
- Changing DR runbooks or automatic failover.
- Switching test environments from synthetic data to production data.

### 29.2. Do Not Inspect Only Code Diffs

Vendors may change behavior via **service tiers, models, default settings, or terms** without touching platform source code. Track changes across **multiple feeds**, not Git diffs alone.

### 29.3. Change Approvals Must Carry Scope

Approving an extra region for **minimized security logs** does not authorize **submission backups or AI prompts** in that region. Record data classes, purposes, services, and expirations.

### 29.4. Rollback Readiness

Before deploying, verify how region drift triggers **stopping egress, reverting configs, revoking credentials, or cleaning resources**, plus handling already-sent copies. Reverting code alone never deletes downstream data.

## 30. Team Responsibilities and RACI

RACI separates Responsible (**R**), Accountable (**A**), Consulted (**C**), and Informed (**I**). This matrix is an **operational illustration**, not a replacement for statutory organizational roles.

| Activity | Product/Data owner | Cloud/Platform | Privacy/Legal | Security/Vendor | QA/Compliance |
| --- | --- | --- | --- | --- | --- |
| Define data, purposes, and recipients | **A/R** | C | C | C | I |
| Analyze statutory location/transfer rules | C | C | **A/R** specialist | C | I |
| Build data maps and location registers | **A** | **R** | C | C | C |
| Design primary/replica/backup regions | C | **A/R** technical | C | C | C |
| Assess vendor/subprocessor/support locations | C | C | C | **A/R** within scope | C |
| Design policy-as-code, guardrails, IAM | C | **R** | C | **A** by controls | C |
| Run runtime and DR tests | C | **R** | C | C | **A** coordinates results |
| Approve production flow activation | **A** or delegate | C | C | C | R dossier check |
| Handle drift and data incidents | A coordinator or incident owner | R remediation | R privacy duties | R investigation | R evidence |
| Review region/provider changes | A scope | R config | R conditions | R vendor | R tracking |
| Revoke and purge copies at offboarding | **A** | **R** | C | R with vendors | R verification |

### 30.1. Do Not Turn DPO Sign-Off into Liability Shifting

A DPO's role and independence (where present) are defined by applicable law. System owners and processing decision-makers remain accountable for their duties; never treat a DPO as a rubber-stamp approver for unready flows.

### 30.2. Resource Owners Differ from Data Owners

A cloud engineer manages buckets, yet **has no independent authority to move all bucket data to a new region**. Activity owners and authorized leads must approve based on assessed grounds.

## 31. Metrics and Alerts for Region-Control Effectiveness

| Metric / KRI | Meaning | Caveat |
| --- | --- | --- |
| % of resources with verified owner/data class/location. | Inventory coverage. | Having a tag does not prove accuracy. |
| Count of resources outside approved scope regions. | Configuration drift detection. | Verify whether real data entered. |
| Count of egress flows to unreviewed vendors/endpoints. | Unscoped sharing/transfer risk. | IPs alone omit full processing location. |
| Count of backups/replicas lacking clear location/retention. | Lifecycle gaps. | Copies may hide in managed services. |
| Count of global services lacking data-type assessments. | Coverage gaps on wide services. | Global is not automatically unlawful. |
| Count of SDK/AI endpoints altered without review. | Unmonitored flow/location shifts. | Docs must reconcile against runtime. |
| Count of unbounded remote support permissions. | Out-of-scope viewing risk. | Inspect whether support UI exposes data. |
| % of change requests passing region policy gates. | Pre-deploy control coverage. | Console/vendor changes bypass CI. |
| Count of failovers to unassessed targets. | Uncontrolled DR risk. | Avoid automatic legal assumptions. |
| Count of residual copies past termination. | Retention and downstream risk. | Distinguish lawful evidence retention. |
| Count of overdue findings lacking owners. | Weak remediation governance. | Prioritize by data/impact severity. |
| % of runtime tests with recent evidence. | Assessment freshness. | Testing one path ignores others. |

### 31.1. Never Measure Only "100% Deployment in Right Region"

Compute instances may all sit inside approved regions while **APM, AI vendors, or support accounts** open external paths. Track **data flows, recipients, and permissions**, not VM counts alone.

### 31.2. Never Leak More Personal Data Inside Alerts

Alerts need resource IDs, policy IDs, data classes, findings, and owners—never full submissions, emails, or passwords dumped into monitoring chats.

## 32. End-to-End Scenario: Multi-Tenant Learning Platform

### 32.1. Context

A learning platform serves multiple corporate tenants, individual learners, and some youth programs. Data spans:

- Accounts, emails, and contact info.
- Classes/courses and progress.
- Quiz scores and uploaded submissions.
- Support and security logs.
- Cohort reports and analytics events.
- Optional AI recommendation features.
- Individual rights/choices and rights-handling logs.

The organization needs to evaluate a **deployment region scope** for learning operations. This scenario is illustrative: **no real country is picked and no legal obligation is adjudicated**.

### 32.2. Initially Proposed Architecture

| Component | Described setup | Missing questions |
| --- | --- | --- |
| API and primary DB | `REGION-A`. | Are there cross-region replicas, read routing, or backups? |
| Submissions | Bucket in `REGION-A`. | Where are CDN, malware scanning, thumbnails, and previews? |
| Logs/APM | "SaaS observability." | Where are collectors, retention, payloads, processing/support? |
| Event queue | Managed broker. | Which regions host brokers, DLQs, consumers, backups? |
| Warehouse/BI | Analytics team's separate account. | Locations, tenant scopes, exports, recipients? |
| Email service | Third-party vendor. | Recipients, regions, logs, subprocessors? |
| AI recommendations | External model API. | Prompts, inference, logs, subprocessors, inferred data? |
| DR | "Auto failover enabled." | Are failover regions and recovery rules approved? |
| Support | Vendor engineers assist emergencies. | From where, viewing what, JIT, session recordings? |

### 32.3. Initial Mistake

Engineers marked **"Pass"** because the primary DB used `REGION-A`, skipping data maps and checks on logs, queues, backups, and AI. That conclusion **went beyond available evidence**.

### 32.4. Layered Verification Plan

1. **Data owner** catalogs fields and subject groups.
2. **Privacy/Legal** sets evaluation scope, transfer conditions, and locations needing review.
3. **Cloud team** inventories live resources, replicas, backups, and multi-region flags.
4. **Engineering** checks every endpoint/SDK/worker, data contract, and network call.
5. **Vendor management** checks subprocessors, terms, storage/processing/support locations.
6. **Security** audits IAM/JIT, encryption, log minimization, and kill switches.
7. **QA** builds synthetic data verifying uploads, events, errors, AI, and restores.
8. **Authorized leads** approve scoped flows and flag incomplete conditions.

### 32.5. Finding 1 — Error Logs Containing Emails and Submissions

An APM agent ships payloads to a service outside initial assumptions. This is a **data-map, minimization, and location finding**.

Appropriate actions:

- Identify which logs actually held personal data, timestamps, and recipients.
- Assess obligations and risks without dismissing them as "encrypted."
- Mask/strip unneeded bodies and adjust exporter settings where fit.
- Re-verify traces using synthetic data and assess existing copies.
- Update data maps, scopes, and release tests.

### 32.6. Finding 2 — Backups Replicating to an Unreviewed Standby Region

Ops cited "safety if the primary region fails." While valid operationally, it **does not waive transfer condition assessments**.

Actions: verify backup types, schedules, real regions, permissions, and TTL; review legal/contract terms; pick an assessed DR architecture and check active replication.

### 32.7. Finding 3 — AI Library Auto-Selecting Endpoints

An updated SDK routes to a different model endpoint than Product assumed. **Switching models or default routing** triggers recipient, location, input, and log reviews.

Until evidence suffices, keep AI **blocked from receiving real personal data**, without necessarily halting core course delivery if cleanly decoupled.

### 32.8. Finding 4 — CDN Caching Submission Files

Some uploads mention third parties. Audit signed URLs, cache policies, edge regions/behavior, logs, and TTL; consider **disabling caching on personal files** where unnecessary based on service needs and evaluated controls.

### 32.9. Finding 5 — Remote Support

Vendor operators hold diagnostics dashboard access, exposing either metrics or full learner emails/profiles. Verify **actual viewable fields, access regions, roles, contracts, TTLs, session audits, and legal conditions**. Neither equate remote viewing with DB replication nor ignore it.

### 32.10. Final Assessment Summary

| Item | Illustrative learning status | Decision |
| --- | --- | --- |
| Primary DB | Verified within desired scope. | Scope conclusion strictly to primary DB. |
| Backup/DR | Standby region conditions unverified. | Block out-of-scope copies; finalize DR design. |
| APM/logs | Payloads and targets deviate from scope. | Enforce minimization, assess sent data, retest. |
| Personal files on CDN | Missing cache/data-flow evidence. | Adjust design to necessity and assessment. |
| AI model API | Endpoint/region/vendor unverified. | Run synthetic pilot or keep real-data flow disabled. |
| Support access | Permissions and locations unclear. | Review, restrict, and verify. |
| Core course delivery | Ready within verified scope. | Decouple unready auxiliary features where feasible. |

**Not every finding proves a legal breach.** The table shows governance and engineering steps before declaring any flow approved.

### 32.11. When a Learner Requests Deletion

The primary DB is never the sole place to inspect. Rights tickets must locate copies across **backups, files, indices, queues, logs, AI/vendors, BI, and relevant regions**, fulfilling or applying lawful exceptions accurately.

### 32.12. During Disaster Recovery

DR drills must verify **data locations and live rights/choice state**, not merely recovery time objectives (RTO). Successful recovery never retroactively legitimizes copies in unassessed regions.

## 33. Nuanced Edge Cases to Distinguish

### 33.1. Single-Region App Serving Multi-Country Users

User location, collection point, and server processing location may differ. **Never infer all transfer duties solely from user IP addresses**, nor assume data can travel anywhere simply because users connect from abroad.

### 33.2. Requests Passing Through Foreign Network Routers

Transit routing, recipient processing, and storage locations are distinct factors. Evaluate under **exact legal definitions and conditions**, without treating every network hop as an independent transfer.

### 33.3. Vendors Claiming "Customer Data Stays in Region X"

Ask specifically whether **customer data, service-generated data, telemetry, logs, support, backups, and subprocessors** share that commitment. Never confuse a "data residency" marketing feature with complete legal clearance.

### 33.4. Multi-Region Compute Deployment for Latency

Low latency can be a genuine need, yet inspect **what data the edge compute handles, caching, logging, and applicable laws**. Where unsuitable, consider caching only static assets or lowering personal data exposure.

### 33.5. Multi-Region Active-Active

Active-active architectures sync records and session state across regions in real time. Never rely on a single "primary region" flag; inspect **topology, data classes, conflict resolution, caches, and recovery paths**.

### 33.6. Separate-Region Email Providers

Email infrastructure, logs, and sub-providers may run separately from learning services. Separate **essential transactional notices from conditional marketing**, contact addresses, recipients, metadata, and processing sites.

### 33.7. Children's Data Inside Uploaded Submissions

An adult learner might upload files mentioning children. Classify data by **actual or likely contents**, not only the uploader's account age.

### 33.8. Missing Inventory Permissions During Audits

Never conclude "no out-of-scope copies exist" if an audit tool lacked permissions to check backups in another account. State **insufficient evidence** and remediate access.

### 33.9. End-to-End Encrypted Logs

Encryption reduces access exposure, yet never replaces assessing **locations, recipients, decryption capabilities, purposes, and applicable law**.

### 33.10. Vendors Receiving Hashed Data

Fixed hashes or pseudonymous IDs can re-link to individuals via lookup tables or external datasets. **Never assume hashing makes data anonymous** or exempts transfer reviews.

## 34. Common Misconceptions and Typical Mistakes

| Misconception | Why wrong or incomplete? | Remediation |
| --- | --- | --- |
| "Set the DB region and we're done." | Logs, replicas, backups, CDNs, AI, support exist. | Full-system data map and runtime tests. |
| "Different AZ means different country." | Providers define AZs and regions independently. | Verify exact topology and service scope. |
| "Domestic region means all processing stays domestic." | Global services, vendors, and remote access may differ. | Audit storage, processing, access, onward transfers. |
| "Encrypted data isn't a transfer." | Encryption does not remove activities/recipients. | Assess conditions, locations, and key access. |
| "KMS in region means all data sits in region." | Copies/logs can still sit elsewhere. | Audit storage, backups, and egress separately. |
| "Default region governs all resources." | Services/accounts/modules can override it. | Resource-level inventories and policy-as-code. |
| "Global services hold no personal data." | Metadata, IDs, or logs may still apply. | Inspect specific services and payloads. |
| "IP geolocation proves processing location." | Proxies/CDNs/DNS and SaaS routing obscure endpoints. | Combine data flows, vendor terms, and verification. |
| "Security certs suffice for region compliance." | Certs do not substitute transfer analysis. | Legal/privacy scoping + config/runtime evidence. |
| "Only file exports count as transfers." | APIs, support, SDKs, logs may also qualify. | Inspect access and processing paths. |
| "One approval covers all DR regions." | Scopes, data, laws, recipients may diverge. | Review each region and scenario. |
| "Turning off replication deletes old copies." | Backups, snapshots, archives remain. | Inventory and handle existing copies properly. |
| "Not visible in console means nonexistent." | Account permissions or managed services hide items. | Document inventory coverage and gaps. |
| "All cross-border transfers are banned." | Laws and mechanisms vary widely. | Analyze context; avoid absolute claims. |
| "Keeping data in one region guarantees compliance." | Purposes, grounds, or rights may still fail. | Evaluate privacy across the entire lifecycle. |
| "Adding AI doesn't change location since DB stayed put." | Prompts/inference/logs traverse vendor endpoints. | Review every model/API, data contract, output. |
| "Only audit IaC at merge." | Console drift, SDKs, vendors shift outside Git. | Post-deploy, runtime, and periodic checks. |
| "Fixing misconfigured regions means editing one flag." | Previously transmitted copies may remain elsewhere. | Incident, retention, vendor coordination, retest. |
| "Deleting primary DB fulfills all rights." | Replicas, logs, backups, outputs may remain. | Map rights and verify every source. |
| "Break-glass waives all rules." | Emergencies do not create legal bases automatically. | Runbooks, conditions, limits, audits, post-reviews. |

## 35. Self-Check Questions

**Q1.** Why does a database's `region` setting fail to prove the whole system processes data there?

**Hint:** Replicas, backups, logs, CDNs, queues, ETL, AI, vendors, and remote support also handle data.

**Q2.** What is the difference between storage location and processing location?

**Hint:** Data can sit at rest in one place while analyzed, inferred, or processed elsewhere.

**Q3.** Can cross-border transfers be determined solely from an API's IP address?

**Hint:** No. Check the service, roles, data, processing locations, recipients, and applicable statutory definitions.

**Q4.** Is multi-AZ always multi-region?

**Hint:** No. Confirm the specific provider's and service's zone/region definitions.

**Q5.** Does "data residency region X" allow skipping log and support checks?

**Hint:** No. Inspect commitment scopes, data layers, and access paths.

**Q6.** When should a check record `pending_evidence` instead of `pass`?

**Hint:** Whenever relevant resources, copies, vendors, legal conditions, or access rights remain unverified.

**Q7.** Does storing KMS keys in the approved region legitimize backups in an unapproved region?

**Hint:** No. Key location and data location are separate; encryption does not waive transfer conditions.

**Q8.** Why can an AI API alter location analysis even when the DB stays fixed?

**Hint:** Prompts, retrieved context, logs, and outputs may be processed by vendors/models elsewhere.

**Q9.** Should an IP-based egress allowlist be treated as the sole control needed?

**Hint:** No. IPs, CDNs, domains, and services shift; you also need purposes, recipients, data contracts, and vendor mappings.

**Q10.** When updating a CLI default region, do existing resources move automatically?

**Hint:** No. Check live inventories and per-service/account configurations.

**Q11.** Beyond its region setting, what must be checked for a read replica in a new region?

**Hint:** Replicated fields, readers, permissions, backups, logs, purposes, laws, and stop mechanisms.

**Q12.** Why shouldn't DR drills default to restoring full real learner records?

**Hint:** Synthetic datasets or authorized subsets can validate behavior without creating unneeded personal copies.

**Q13.** A remote support agent views data without downloading files. Can privacy checks be skipped?

**Hint:** No. Remote access still warrants review by role and applicable law.

**Q14.** An inventory lacks permissions to list a secondary account. What is the right conclusion?

**Hint:** Insufficient coverage—never "zero resources exist."

**Q15.** A log exporter ships emails to a new SaaS tool. What must be checked and done?

**Hint:** Identify the flow, scope, and conditions; halt/minimize data, assess prior payloads, and retest.

**Q16.** On a deletion request, is purging only the primary DB sufficient?

**Hint:** Never assume so; check replicas, caches, indices, backups, vendors, AI, and lawful retention exceptions.

**Q17.** When restoring old backups, what states may need re-application?

**Hint:** Permissions, user choices, deletion/restriction orders, grants, and stopped transfer configs.

**Q18.** How can a CDN complicate region checks?

**Hint:** Edge caches, logs, and content copies may sit outside the origin region; verify service behavior.

**Q19.** Why doesn't policy-as-code alone guarantee compliance?

**Hint:** IaC misses runtime/vendors, and valid regions alone never establish legal grounds or purposes.

**Q20.** A job enqueues while a region is approved, yet executes after the policy is revoked. What must happen?

**Hint:** Re-validate live policies before execution where relevant, not solely at enqueue time.

**Q21.** Why avoid `allow_all_regions` when the primary IdP or region fails?

**Hint:** Emergency paths must be pre-designed, assessed, and monitored rather than dropping all controls.

**Q22.** If an out-of-scope resource holds zero real data yet, should it automatically be reported as a statutory breach?

**Hint:** Investigate state, data presence, and conditions; distinguish config risk from actual processing.

**Q23.** When a vendor swaps telemetry subprocessors, what evidence updates?

**Hint:** Recipient data flows, processing locations, terms/contracts, transfer conditions, location registers, and fitting tests.

**Q24.** Why might de-identified data still require location checks?

**Hint:** IDs, metadata, embeddings, or combinable datasets can still identify individuals.

## 36. Practical Checklist for Deployment Region Auditing

### A. Scope and Conditions

- [ ] Identified services, environments, accounts/projects, tenants, and owners.
- [ ] Built data maps by data class, purpose, and data subjects.
- [ ] Analyzed storage, processing, remote access, and recipients.
- [ ] Identified laws, contracts, and conditions specific to each activity.
- [ ] Never equated region selection with permission to process or transfer.
- [ ] Separated desired, approved, configured, observed, and verified states.
- [ ] Recorded scoped, versioned region decisions with approvers and validity dates.
- [ ] Included children's, employee, sensitive, and third-party data where relevant.
- [ ] Evaluated PIA/DPIA duties where conditions or risks demand.
- [ ] Never assumed any country/region is universally valid or prohibited without assessment.

### B. Cloud, Infrastructure, and Copies

- [ ] Checked default regions and per-module overrides.
- [ ] Inventoried live resources across all accounts and environments.
- [ ] Assessed global/multi-region services touching personal data.
- [ ] Audited primary databases and read replicas.
- [ ] Audited object storage, file versioning, and replication.
- [ ] Audited caches, search, vector indices, and snapshots.
- [ ] Audited queues, dead-letter queues, streaming/CDC, and ETL staging.
- [ ] Audited backup regions, retention, and restore locations.
- [ ] Audited DR targets and automatic/manual failover paths.
- [ ] Audited KMS/secret/key replication and decrypt rights.
- [ ] Audited CDNs/edges, file processors, thumbnails, and malware scans.
- [ ] Implemented detection for resources unmanaged by IaC.

### C. Vendors, Networks, and Access Rights

- [ ] Cross-checked endpoints/egress against recipients and data contracts.
- [ ] Refrained from concluding processing locations solely from IPs or domains.
- [ ] Verified vendor services, tiers, models/SDKs, and live versions.
- [ ] Collected subprocessor, log, support, storage, and processing details.
- [ ] Confirmed logs/APM/SIEM/alerts drop excess out-of-scope data.
- [ ] Audited remote support access and session recordings where applicable.
- [ ] Enforced IAM/PAM/JIT/scoped access and tested revocation.
- [ ] Audited AI prompts, retrieval, embeddings, outputs, and model providers.
- [ ] Provided ways to block unapproved endpoints without wildcard bypasses.
- [ ] Tied vendor/region/subprocessor changes to review triggers.

### D. Verification and Incidents

- [ ] Checked IaC and resource policies pre-deploy.
- [ ] Reconciled runtime inventories and network traces post-deploy.
- [ ] Used synthetic data where feasible to test branches.
- [ ] Added negative tests for out-of-region replicas, backups, AI, logs, and CDNs.
- [ ] Tested failover/restore drills verifying data locations.
- [ ] Tested job retries/replays and expired policies.
- [ ] Detected drift from console edits, SDKs, or vendors outside Git.
- [ ] Logged findings with sources, evidence, owners, risk, and blockers.
- [ ] Kept findings open past code merges until out-of-scope copies are resolved.
- [ ] Handled discrepancies honestly under incident/obligation procedures.
- [ ] Logged minimal audit metadata without copying excess personal payloads.

### E. Lifecycle and Re-Evaluation

- [ ] Mapped where data lives when learners exercise rights.
- [ ] Established scoped handling for replicas, backups, caches, indices, queues, and vendors.
- [ ] Avoided equating source deletion with automatic purge of all copies.
- [ ] Defined separate retention rules for data, logs, evidence, and lawful exceptions.
- [ ] Identified flows/recipients to halt when purposes or contracts end.
- [ ] Verified restores never revive stale rights or transfer flags.
- [ ] Scheduled periodic reviews and triggers for new data classes, purposes, regions, vendors, or AI.
- [ ] Assigned clear ownership across data owners, infra, privacy/legal, security, and QA.
- [ ] Stated **verified scope and evidence limitations** explicitly in reports.
- [ ] Marked unclear items pending/review rather than approved.

This checklist is a governance and testing aid, **not a legal compliance certificate**. Deployment region checks must accompany assessments of live processing activities and sharing flows.

## 37. Post-Audit Conclusion Template

A useful conclusion never states merely "Pass: Correct region"; it explicitly records covered scope and missing items.

~~~text
REGION AUDIT SUMMARY — LEARNING EXAMPLE

Service: Learning platform (simulated)
Environment: Synthetic test / synthetic data
Data classes: simulated learner profiles and progress
Purpose: course delivery demo
Dossier version: REGION-APPROVAL-DEMO-V1

Verified:
- Primary DB and app compute per supplied inventory.
- One upload path and one queue path using synthetic data.
- Test-build log exporter.

Unverified:
- Live production backup/restore regions.
- CDN edge caching behavior for learner files.
- AI vendor and downstream processing locations.
- Remote support access locations and conditions.
- Legal obligations for production transfers.

Open findings:
- REGION-FINDING-DEMO-01: backup destination pending.
- REGION-FINDING-DEMO-02: vendor processing location pending.

Conclusion:
Insufficient evidence to confirm all production dataflows remain within
approved region scopes. Do not enable unassessed flows; assign owners
to verify and review prior to release decisions.

Status: NOT_APPROVED_FOR_UNREVIEWED_PERSONAL_DATA_FLOW
~~~

### 37.1. "Insufficient Evidence" Is a Valuable Conclusion

Not every report must force a binary pass/fail. In complex systems, it is vital to **report honestly what was observed, what remains unknown, risk boundaries, and authorized decisions**.

### 37.2. When One Slice Passes

You may **confirm one verified path** (e.g., primary DB and API) while keeping other paths pending. Never extrapolate a partial check into system-wide certification.

## 38. Conclusion

**Deployment region configuration checking** is not reading a single `region` parameter; it is **reconciling assessed designs against real resources, processing flows, copies, recipients, and access rights**. Architectures combining databases, queues, logs, backups, CDNs, AI, support, and DR can scatter data across locations even when the core app targets one region.

A trustworthy program combines **data maps, purpose-scoped approvals, resource and endpoint inventories, IaC guardrails, runtime tests, drift detection, blocking/remediation mechanisms, vendor governance, and change-triggered reviews**. Regions must always be evaluated alongside **processing grounds, transparent notices, subject rights, purpose limitation, minimization, retention/deletion, and impact assessments** under applicable law and contracts.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, the critical question is not **"Which region did we pick?"**, but **"Whose data is stored, processed, replicated, and accessed where; what conditions authorize each flow; what evidence proves live behavior; and how will the system halt, remediate, notify, or re-evaluate when regions or recipients change?"**
