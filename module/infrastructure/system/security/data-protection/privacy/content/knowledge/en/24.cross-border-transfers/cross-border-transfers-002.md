# Identifying Where Data Is Stored and Processed

> **Chapter:** Cross-Border Data Transfers  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose, collection minimization, transparency, and data subject rights to Privacy by Design, sharing, retention, deletion, and impact assessments.  
> **Focus:** Identifying and verifying the **actual locations** where personal data is stored, read, computed, forwarded, replicated, backed up, or accessed, including operations of cloud providers, SDKs, subprocessors, and remote support teams. The output is an auditable data-flow map and location record, not merely a line saying “hosted in region X” in a contract.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **storage location**, **processing location**, **access location**, and **transit paths**.
2. Explain why a **cloud region**, vendor headquarters, IP address, DNS domain, and encryption key location **do not by themselves fully answer** where data is stored/processed.
3. Distinguish **data residency**, **data localization**, **data sovereignty**, and **international/cross-border transfer** in technical and legal contexts.
4. Build a location catalog by **processing purpose, data category, system, recipient, subprocessor, activity type, country/region, retention duration, and evidence source**.
5. Trace data paths from browser/mobile to APIs, databases, queues, search, warehouses, CDNs, logs/APM, backups/disaster recovery, and vendors.
6. Understand the risks of **replication, failover, managed services, remote administration, SDK auto-collection, support access, and file exports** across national boundaries.
7. Use infrastructure configurations, audits, network observations, data contracts, contracts, and vendor confirmations to **reconcile promises against actual operations**.
8. Design location constraints using policy-as-code, change control, egress control, and testing, while recognizing the limits of each measure.
9. Assess transfer obligations under **applicable laws**, using GDPR Chapter V and the Vietnamese context as examples, without inferring legal conclusions solely from a technical map.
10. Apply location mapping to privacy notices, DPIA/PIA, data subject rights, retention/deletion, incident response, and vendor transitions.

## 1. Opening Scenario: Does Choosing the Singapore Region Mean Data Stays Only in Singapore?

The hypothetical online learning platform **LearningHub** provides services for schools in Vietnam. The infrastructure team configures the primary database in **Singapore** and documents: “All learner data is stored and processed in Singapore.”

Later, the Privacy team reviews the architecture and discovers:

- The primary database is in Singapore, but a **disaster recovery replica** is proposed in another region.
- A **crash monitoring** tool receives emails or personal paths from application errors.
- A web analytics SDK sends events to an international endpoint operated by a vendor.
- The **CDN** may cache certain responses containing personal information if misconfigured.
- Backups/snapshots, search indexes, and data warehouses may use separate locations.
- Vendor support staff have **remote access** capabilities to the production environment.
- Exported CSV reports are downloaded to employee laptops and shared with other customers via a portal.
- Gateway logs contain IPs, tokens, or URL data and are shipped to a separate observability service.

The statement “everything is only in Singapore” no longer has sufficient basis, even though the primary database is indeed there.

> **Principle:** To answer “where is the data?”, you must identify **which data**, **in what state**, **what operation is performed**, **by whom**, **at which source/destination/intermediary**, **for what duration**, and **based on what evidence**.

A data location map is an input for privacy, security, contractual, and legal decisions. It **does not by itself determine whether a data transfer activity is lawful**.

## 2. “Storage Location” and “Processing Location” Are Not Synonymous

| Term | Question | Examples |
| --- | --- | --- |
| **Storage at rest** | On which infrastructure do bytes/records/files reside? | Primary database, object storage, snapshots, backups. |
| **Processing in use** | Where is data read, computed, transformed, or inferred? | Analytics jobs, AI inference, search workers, ETL. |
| **Data in transit** | Through which systems/networks and to which endpoints does data travel? | Mobile → API → vendor. |
| **Administrative/remote access** | Which person or service can view, decrypt, or act on data from which location? | Support staff in another region reading profiles. |
| **Replication and recovery** | Where are copies/recovery capabilities located? | Read replicas, cross-region backups, disaster recovery. |
| **Recipient or downstream processing** | Which party receives, stores, or creates derived data? | Analytics processor, email provider, data warehouse. |
| **Temporary or transient data** | Where does data exist temporarily on disk, cache, RAM, or queues? | Worker temp files, message brokers, edge caches. |
| **Control plane** | What metadata does the control component process and where? | Cloud console, support tickets, diagnostic telemetry. |

A task can process data in a location **different from where it is stored**. For example, data from a DB in Singapore is streamed to an analytics worker in the EU, and results return to Singapore. Source records remain in Singapore, but **processing and disclosure** do not occur solely there.

### 2.1. Legal Entity Location Differs from Processing Location

A vendor headquartered in the United States does not prove all data resides in the United States; conversely, a vendor with a legal entity in Singapore does not prove staff and subprocessors access data only in Singapore. You must investigate **the executing legal entity, specific services, data centers, and actual access permissions**.

### 2.2. Location Layers Often Differ

- **User location:** learners accessing from Vietnam, Japan, or other countries.
- **Device location:** information stored in app/browser cache.
- **First point of receipt:** CDN edge, gateway, API endpoint.
- **Business processing location:** applications, workers, and compute jobs.
- **Primary storage location:** DB/object storage.
- **Redundancy location:** replicas, snapshots, and backups.
- **Recipient processing location:** vendors and subprocessors.
- **Administrative location:** support staff, cloud admins, and control systems.

Therefore, describe these layers **instead of just a single `country` field**.

## 3. Residency, Localization, Sovereignty, and Cross-Border Transfer

These four concepts are related but **cannot be used interchangeably**.

| Concept | Practical Meaning | Common Misconception |
| --- | --- | --- |
| **Data residency** | Geographic location/region where data is stored, or storage/processing scope per specific service and commitment | Selecting a DB region does not cover backups, support, or telemetry. |
| **Data localization** | Requirement to place/store/process certain data in a specific location when mandated by law or contract | Do not assume all data categories in all countries must be localized. |
| **Data sovereignty** | Legal rights and obligations, jurisdiction, or control relating to data | Having a server in one country does not automatically exclude laws/roles of other countries. |
| **Cross-border/international transfer** | Activity of transferring or making data available across legal boundaries under applicable law conditions | Cannot be determined solely by whether packets traverse a router in another country. |

### 3.1. Law Is Not a Network Diagram

A request flow passing through international network infrastructure **does not automatically establish** a “transfer” under the specific definitions of every statute. Conversely, **remote access** or disclosure to an organization abroad may trigger obligations even without creating a new file copy, depending on the framework.

### 3.2. “All in One Region” May Be a Narrowly Scoped Commitment

A provider may commit only **customer content at rest** to a selected region, while technical support, control metadata, logs, or subprocessors are governed by different rules/scopes. Read the **exact definition of the commitment**, do not extrapolate.

### 3.3. Do Not Use “Local” Before Defining Scope

A claim “data in Vietnam” must specify: **raw learner records**, backups, analytics, metadata, AI processing, admin access, or only the primary database? Otherwise, learners and partners may misunderstand.

## 4. Defining the Unit to Map: Data and Processing Activities

Listing “AWS, email provider, analytics vendor” is not enough. Each location must be tied to **data categories, purposes, and operations**.

### 4.1. Sample Data Units

| Activity | Data Group | Purpose | Persistence Forms |
| --- | --- | --- | --- |
| `course_progress` | Learner ID, class, completed lessons, scores | Resume learning, progress reporting | DB, replicas, cache, warehouse, reports. |
| `authentication` | Account, session metadata, IP where appropriate | Login and access protection | IAM, auth logs, security pipeline. |
| `optional_analytics` | Usage events, device metadata | Optional feature analytics | SDK buffer, collector, broker, vendor, warehouse. |
| `learning_recommendation` | Progress, preferences, inferred features | Conditional learning recommendations | Feature store, AI service, inference logs. |
| `support_case` | Ticket content, attached documents | Support issue resolution | Helpdesk, email, support console, attachments. |
| `certificate_export` | Name, certificate, timestamp | Providing shared certificates/records | PDF, object storage, CDN, recipient device. |
| `backup_restore` | Copies from multiple sources | Service recovery | Snapshots, archives, DR environment. |

### 4.2. Maps Must Include Derived Data

A warehouse may compute a `risk_of_dropout` score from learning history; embeddings or vectors from submissions may still link back to a learner. When data is **transformed**, record its origin and re-linkability; do not assume loss of personal nature by default.

### 4.3. Employee Personal Data Is Also in Scope

Access logs, support recordings, and DLP telemetry may contain data of **employees and contractors**, not just learners. Sending them to a monitoring tool in another country requires separate purpose and impact assessment.

## 5. End-to-End Map from Device to Storage and Processing

~~~mermaid
flowchart LR
    U["Learner in country A<br/>Web / Mobile"] --> EDGE["CDN / Edge / Gateway<br/>variable location"]
    EDGE --> API["Learning API<br/>app region"]
    API --> DB[("Primary DB<br/>primary storage region")]
    DB --> REP[("Read Replica / DR<br/>secondary region")]
    DB --> BAK[("Backup / Snapshot<br/>retention target")]
    API --> BROKER["Message Broker"]
    BROKER --> WH[("Warehouse / ETL<br/>analytics region")]
    BROKER --> V["Analytics / AI Vendor<br/>separate processing region"]
    API --> LOG["APM / Security Logs<br/>monitoring service"]
    U --> SDK["SDK / Crash Reporter"]
    SDK --> V
    API --> OBJ[("Object Storage / Files")]
    OBJ --> CDN["Download Edge / CDN"]
    V --> SUB["Subprocessor / Remote Support"]
    WH --> BI["BI / Export"]
    BI --> REC["Recipient / other devices"]
~~~

The diagram is illustrative. **Each node may involve multiple countries/regions**, and status must be investigated: some locations are certain, some permitted by configuration, some only accessible, some observed, and some unverified.

### 5.1. Add an “Who Can Access?” Layer

Alongside physical locations, map **access rings** for:

- End users.
- Organization operations staff.
- Vendor support staff.
- Subprocessors or control-service providers.
- API/service accounts.
- Competent authorities in scenarios with assessed requests.

Capability to access does not prove access occurred; distinguish **potential access** from **observed access**.

## 6. Cloud Regions, Availability Zones, and Managed Service Boundaries

A cloud region is typically a geographic area defined by the provider. An **Availability Zone (AZ)** is an availability partitioning unit within a region as implemented by the provider. However, the region of **each service** can be configured differently.

### 6.1. Questions for Each Service

| Service | Locations That Must Be Checked |
| --- | --- |
| Managed database | Primary, read replicas, automated backups, snapshots, PITR logs. |
| Object storage | Bucket location, versioned objects, replication, lifecycle destinations. |
| Compute/container | Cluster/node region, worker jobs, image build logs, temp disks. |
| Serverless functions | Execution region, triggers, event destinations, logs. |
| Queues/streaming | Broker region, retention, DLQ, cross-region mirroring. |
| Search | Index region, replicas, ingest pipelines, snapshots. |
| Warehouse | Compute region, storage region, data shares, exports, connected notebooks. |
| Secret manager/KMS | Where secrets/key material reside and which services actually read/decrypt. |
| Observability | Logs/metrics/traces ingest, storage, querying, and authorized viewers. |
| Identity/control plane | Account metadata, auth logs, support data, and provider processing scope. |

### 6.2. “Project Region” Does Not Necessarily Cover All Resources

An app may deploy its backend in region X while its object bucket, telemetry exporter, or backup vault sits in region Y. **Inspect each resource**, especially services with defaults/separate region rules.

### 6.3. Examining Resources Without Clear Locations

Some services are global, multi-region, or edge-based. Do not force a single country value onto them. Record:

- The location scope **published by the provider**.
- The **configured location for customer data**.
- Categories of metadata/operations **outside the commitment**.
- Unprovable parts and governance plans.

## 7. Primary, Replicas, Snapshots, Backups, and Disaster Recovery

Choosing a primary DB in one region does not dictate where copies reside.

### 7.1. One Table Can Exist in Many Forms

| Copy | When Generated | Locations to Record |
| --- | --- | --- |
| Primary database | Normal transactions | Region of primary cluster. |
| Read replica | Performance/availability scaling | May differ in AZ or region. |
| Logical replication/CDC | Streaming to other systems | Source, connector, broker, sink. |
| Automated backup | Scheduled backups | Backup storage/retention region per service policy. |
| Manual snapshot | Ad hoc backup before migration | Selected bucket/account and region. |
| Disaster recovery copy | Failover during incidents | Secondary location or failover site. |
| PITR/WAL logs | Point-in-time recovery | Transaction log store, TTL, and restore capability. |
| Export/migration dump | Testing/provider change | Worker temp, files, import destination. |

### 7.2. Cross-Region Backup Is a Separate Flow

A “cross-region backup” option can create a **new copy of personal data**. It must be reviewed in the data map, contracts, transfer conditions, and retention; not just DR documentation.

### 7.3. Failover Changes the Actual Processing Location

If an incident triggers failover to a secondary region, data and workloads may **be processed** in a different location than normal. Mapping should record:

- `normal_location` and `failover_location`.
- Trigger conditions.
- Which services fail over together.
- Access permissions and encryption.
- Drill evidence.
- Failback and cleanup procedures.

### 7.4. Restores Can Reintroduce Deleted Data

An old snapshot may contain data already deleted or whose consent was withdrawn. Beyond location, **replay/reconciliation of newer rights states** is required before restoring into normal processing.

## 8. CDN, Edge Caching, and Browser-Returned Content

CDNs distribute data through network points close to users. For public static content, this is usually less sensitive. However, responses containing personal data can be cached or logged at the edge.

### 8.1. Layers to Check

- Edge receives requests and can see **IP, URL, headers**.
- Cache may retain files or responses.
- CDN may log request metadata.
- Edge functions may execute logic.
- Responses may pass through bot protection/WAF and analytics.
- Image/video features may transform content at the edge.
- File download links may be previewed/scanned by third parties.

### 8.2. Cache Bug Example

An API `GET /me/progress` returns personal data, but the CDN is configured to cache publicly by URL. Subsequent users may receive the previous user’s content, or copies may be served across multiple countries.

Remediation requires **authorization, cache key/scope, cache-control, configuring not to cache private data without safe mechanisms**, and real testing. Do not rely solely on changing hostnames.

### 8.3. “Not Stored Long” Can Still Be Processing

Transient data at the edge or in RAM can still be part of a processing activity. Assess by purpose, conditions, and legal scope, rather than only asking whether data persists on disk for more than a day.

## 9. Telemetry, Analytics SDKs, Crash Reporting, and Logs

These are cross-border export paths frequently overlooked because they do not appear in database diagrams.

### 9.1. On-Device SDKs

An SDK can:

- Send events immediately when the app opens.
- Automatically collect installation ID, device, URL, referrer, or IP via requests.
- Write to a local buffer when offline and send later.
- Use vendor endpoints routed by the vendor itself.
- Forward to other subprocessors for analytics/log management.

Inspect **actual payloads and metadata**, including when users decline optional analytics choices, and distinguish **security/operational** purposes from **product analytics**.

### 9.2. Crash and Error Logs

A stack trace can accidentally contain tokens, emails, lesson names, full URLs, or input content. If sent to a monitoring service in another country, this path creates a new processing location. **Sanitize at source**, restrict fields, and limit retention.

### 9.3. Infrastructure Logs

Gateways/CDN/WAF/APM can generate personal data from IPs, user-agents, trace IDs, and request paths even if the app does not intentionally put those fields in JSON. Inventory **server-observed metadata**, not just business schemas.

### 9.4. Do Not Treat “Anonymized” Labels as Conclusions

Hashed emails, random installation IDs, or small-group aggregates may still link to an individual. Assess linkability with other data and the vendor’s context.

## 10. Data Warehouses, ETL, BI, and AI Services

An analytics pipeline can replicate data from primary storage across multiple regions:

~~~text
Primary learning database (region A)
  -> change data capture connector (region A/B)
  -> event broker (region B)
  -> ETL compute (region C)
  -> analytical warehouse (region C)
  -> dashboard cache (global/edge)
  -> scheduled CSV report (object storage region D)
  -> authorized recipient (country E)
~~~

**Record both compute and storage**. A warehouse may store data in one region while jobs or notebooks run in another region depending on the service and configuration.

### 10.1. AI Inference and Training

For an AI service, distinguish:

- Input prompts, documents, or features sent.
- Where the model processes inference.
- Where logs/telemetry or transient data are kept.
- Whether data is used for training/fine-tuning under service terms.
- Embeddings, vector stores, model outputs, and exports.
- Vendor/support personnel who can access data.
- Subprocessors/GPU providers and processing regions.

A claim “the model is served from region X” does not prove **prompt logs, support, embeddings, and subprocessors** are all exclusively in X.

### 10.2. Derived Data Needs Locations and Retention

If the system generates `learner_risk_score` from learning behavior, it may still be personal data or high-impact data. Do not map locations only for raw events while omitting feature stores, notebook outputs, or model evaluation datasets.

## 11. Remote Access and Where Staff/Vendors Work

A database remains stored in Vietnam, yet an admin in another country can log in and read contents. Technically, data is **made available for access** across a different scope. Specific legal analysis must examine the accessor’s role, data provision flow, and transfer definitions in applicable law.

### 11.1. Common Scenarios

| Scenario | Locations to Check | Distinctions to Maintain |
| --- | --- | --- |
| Employee of same legal entity travels and uses VPN | Access location, device, displayed or cached data | Do not automatically conclude this is a transfer under all laws. |
| Independent processor in another country granted console access | Receiving organization, operating location, viewable data | May involve transfer/disclosure and legal conditions. |
| Vendor support handles ticket containing profile image | Helpdesk, files, access region | Data copied into ticket differs from DB view-only access. |
| Subcontractor investigates incident remotely | Access region, logs, screenshots, file downloads | Risk of creating new copies. |
| On-call uses personal device | Endpoint, local cache, logs | Requires device and permission policies. |

### 11.2. Access Location Does Not Change Record Location

Record separately:

- `physical_storage_location`.
- `compute_execution_location`.
- `authorized_access_locations`.
- `observed_access_locations`.
- `recipient_legal_entity`.

Someone may have access permissions yet **never read** the data. Record **capability** and **actual events** in separate layers.

### 11.3. Appropriate Controls

IAM/least privilege, just-in-time access, session management, export limits, data-minimized logging, managed devices, and verifying approved countries in valid contexts and conditions. IP geo-blocking can help but **is not absolute legal proof** and can be inaccurate due to VPNs/proxies/routing.

## 12. Control Plane, Support Metadata, and System Data

Some services commit on **customer data** while operational metadata is processed elsewhere.

### 12.1. Must Distinguish

- **Data plane:** DB records, object content, runtime request payloads.
- **Control plane:** service configuration metadata, resource names, support console, billing/usage data.
- **Security/observability plane:** audit events, access logs, error traces, threat signals.
- **Support channels:** tickets, emails, screenshots, diagnostic dumps.
- **Identity plane:** administrative accounts, groups/roles, and service user information.

Not all metadata is personal data, but resource names, admin emails, IPs, tenant IDs, or identifiers can relate to individuals.

### 12.2. Read Service Docs by Exact Data Category

A cloud provider may have a region policy for **customer content at rest** different from its support/operations policy. Request versioned documentation, service-specific scope, and metadata terms; do not extrapolate from a generic marketing page.

### 12.3. Avoid Putting Personal Data in Resource Names

For example, a bucket named `reports-email-person@example.test` or a queue containing a learner’s name can cause personal data to appear in the control plane/logs. Use non-meaningful IDs and keep mappings in authorized sources.

## 13. Processors, Subprocessors, and Recipients by Location

Country maps must go alongside **legal entity and role maps**.

| Information | Must Record |
| --- | --- |
| Recipient | Legal entity name and specific service. |
| Role | Processor, independent controller, joint controller, or other category after assessment. |
| Activity | Purpose, data categories, subject groups, actions. |
| Location | Storage, compute, support, backups, subprocessors, and transfer regions. |
| Conditions | Contract/DPA, instructions, transfer mechanism where applicable. |
| Retention | Raw, derived, logs, backups, and durations. |
| Rights | DSAR support, deletion, stopping processing, and audit evidence. |
| Changes | Subprocessor/region notifications, owner, effective date. |
| Evidence | Contract annex, vendor docs, configs, traffic/inventory tests. |

### 13.1. Do Not Only Ask the Vendor “Where Is the Data Center?”

Ask:

- Which regions can customers configure for **data at rest**?
- Does the service process data in other regions?
- Where are logs, metadata, telemetry, backups, and DR located?
- Who can access remotely and from where?
- Which subprocessors handle each data group?
- What changes during region failover?
- Is it possible to restrict processing/support countries?
- How are changes notified, and is approval/objection supported?
- Is there evidence for current configurations and changes?

### 13.2. Do Not Treat a Signed DPA as Operational Proof

A DPA describes obligations but does not prove SDKs, replication, or backups follow boundaries. **Combine clauses, data maps, configurations, and real verification.**

## 14. Building an Auditable “Location and Transfer Register”

A table saying “Region: Singapore” is insufficient. Maintain a **register per activity and copy**.

### 14.1. Suggested Fields

| Field | Purpose |
| --- | --- |
| `record_id` | Stable location/flow ID. |
| `processing_activity_id` / `purpose_id` | Activity and processing purpose. |
| `data_categories` | Data types and sensitivity level. |
| `source_system` / `destination_system` | Data movement step. |
| `recipient_legal_entity` / `role` | Who processes and the assessed role. |
| `action` | Collect, read, store, transmit, analyze, back up, export, delete. |
| `storage_locations` | Primary, replica, and snapshot storage locations. |
| `processing_locations` | Compute/inference/ETL regions. |
| `support_access_locations` | Permitted access regions; separate observed if available. |
| `transit_and_edge_scope` | Endpoints/edge if identifiable. |
| `subprocessors` | Subprocessors and scope. |
| `legal_review_ref` | Transfer/localization requirements assessment where needed. |
| `contract_and_instruction_refs` | DPA, transfer terms, approved instructions. |
| `retention_and_deletion_ref` | Lifecycle and data rights. |
| `evidence_refs` | Docs/configs/tests/monitoring. |
| `confidence` / `unknowns` | Confidence level, unclear items. |
| `owner` / `last_reviewed_at` | Accountability and currency. |

### 14.2. YAML Example

~~~yaml
record_id: LOCATION-EXAMPLE-042
processing_activity_id: course_progress_reporting
purpose_id: course_management

data:
  categories:
    - learner_reference
    - course_progress
    - released_scores
  classification: PERSONAL_DATA
  subject_groups:
    - registered_learners

flow:
  source_service: learning_api
  destination_service: reporting_warehouse
  operation:
    - replicate
    - aggregate
  recipient_legal_entity_ref: approved_reporting_processor
  recipient_role_assessment_ref: ROLE_REVIEW_REQUIRED

location:
  primary_storage:
    jurisdiction: Singapore
    cloud_region_ref: configured_region_example
    confidence: CONFIG_VERIFIED
  compute_processing:
    jurisdictions:
      - Singapore
    confidence: CONFIG_VERIFIED
  backup_locations:
    - jurisdiction: UNKNOWN_PENDING_VERIFICATION
      confidence: UNCONFIRMED
  authorized_remote_support:
    - jurisdiction: REGION_SET_REQUIRES_VENDOR_EVIDENCE
      confidence: CONTRACT_ONLY
  transient_edge_locations:
    status: GLOBAL_OR_VARIABLE_SCOPE_REQUIRES_REVIEW

governance:
  contract_ref: EFFECTIVE_DPA_REQUIRED
  transfer_assessment_ref: APPLICABLE_LEGAL_REVIEW_REQUIRED
  approved_instruction_ref: APPROVED_WORK_ORDER_REQUIRED
  retention_policy_ref: APPROVED_RETENTION_REQUIRED
  rights_workflow_ref: COURSE_PROGRESS_RIGHTS_FLOW
  accountable_owner: reporting_data_owner

evidence:
  configuration_ref: restricted-cloud-config-snapshot
  vendor_document_ref: latest-verified-service-description
  runtime_observation_ref: restricted-network-test
  evidence_reviewed_at: "2026-11-30T03:00:00Z"

status: INCOMPLETE_REVIEW
open_questions:
  - "Determine backup location and remote support access regions"
  - "Verify data transfer requirements per activity and applicable law"
~~~

Example data **is not real provider configuration information**. Do not change `UNKNOWN_PENDING_VERIFICATION` to Singapore by assumption.

### 14.3. One Activity Can Have Multiple Location Records

You can use **one record per flow edge** or per critical datastore/copy. Avoid cramming an entire pipeline into one `location` field and losing visibility into backups and vendors.

## 15. Confidence Levels and Expressing Unknowns

A good map does not hide gaps. Use statuses showing **how it is known**.

| Suggested Status | Meaning |
| --- | --- |
| `CONFIG_VERIFIED` | Service/resource configuration read from an authorized source with version info. |
| `RUNTIME_OBSERVED` | Destination/flow observed during a test or monitoring window. |
| `VENDOR_ATTESTED` | Vendor confirmed with specific content, scope, and timestamp. |
| `CONTRACT_ONLY` | Contractual commitment exists, lacking full technical evidence. |
| `DOCUMENTATION_ONLY` | General docs describe capability; tenant config unconfirmed. |
| `INFERRED` | Inferred from infrastructure/metadata, not directly verified. |
| `UNKNOWN` | Missing data; must not assume. |
| `CONTRADICTORY` | Configuration, contract, and observations are inconsistent. |
| `STALE` | Evidence predates a change or review expired. |

### 15.1. “Observed” Does Not Mean Seen Everywhere

A 10-minute Web network test does not prove offline mobile, nightly backup jobs, disaster recovery, or vendor consoles do not create other flows. Record **scope and timeframe**.

### 15.2. IP Addresses Are Not Absolute Geographic Proof

An IP may be assigned by registry, anycast, proxy, CDN, or routing differing from compute/storage locations. GeoIP, traceroute, and DNS are **signals to investigate**, insufficient to conclude the processing country of all services or transfer obligations.

### 15.3. Contracts Can Also Become Outdated

Old terms mention region A; the vendor moves workloads or subprocessors after an upgrade. Track **versions, effective dates, change notices, and re-test**.

## 16. Methods to Gather Evidence of Storage/Processing Locations

No single method covers everything. Combine multiple sources:

### 16.1. Infrastructure Configuration

- Cloud resource inventory by account/project/subscription.
- Regions/zones of DBs, buckets, clusters, serverless, queues.
- Replication, snapshots, backup destinations, DR failover.
- KMS/secret manager, logs, telemetry exporters.
- Peering connections, endpoints, and data sharing.
- IaC state/policies and deployment history.

### 16.2. Network and Application Evidence

- Endpoints actually called by SDKs/APIs.
- DNS and hostnames of recipients.
- Egress logs/flow logs within appropriate scope.
- Data-minimized test payloads; no need for real records.
- Retry/offline/batch events outside live observation windows.
- Headers, redirects, or secondary API calls generated by SDKs.

### 16.3. Vendor Records

- Service-specific data residency docs.
- DPA/processing schedules, subprocessor lists.
- Contracts covering regions, remote support, backups, incidents.
- Vendor attestations/assurance reports with specific scope.
- Information request / change notification mechanisms.

### 16.4. Operational Evidence

- Backup/restore runbooks and drill results.
- Job execution regions in restricted logs.
- Data lineage from catalogs and warehouse ETL.
- Access audits from staff/vendors with narrow permissions.
- Data/Privacy/Security/Legal reviews with conclusions and limitations.

**Do not export full logs or personal records merely to illustrate “where data went.”** Use resource IDs, synthetic samples, configurations, and metadata sufficient for verification.

## 17. Policy-as-Code to Restrict Regions

A useful preventive layer is defining **region allowlists and resource creation conditions** for data activities with approved scope.

### 17.1. Illustrative Policy Example

~~~yaml
data_location_policy:
  policy_id: learner_data_region_policy
  version: "2026.11"
  processing_activity_id: course_progress

  allowed_storage_regions:
    - approved_primary_region
    - approved_dr_region

  allowed_compute_regions:
    - approved_primary_region

  backups:
    cross_region_copy: approval_required
    destination_registry_required: true

  third_party_transfer:
    require_recipient_registry: true
    require_purpose_approval: true
    require_legal_review_when_applicable: true

  observability:
    raw_personal_payloads: prohibited_by_default
    destination_approval: required

  deployment:
    block_unapproved_resource_region: true
    require_evidence_on_region_change: true

  governance:
    owner: platform_data_owner
    review_on:
      - new_region
      - new_subprocessor
      - new_sdk
      - new_recovery_target
      - new_sensitive_field
~~~

This is **conceptual YAML**, not direct cloud provider configuration. The `approved_*` values are decisions that must be issued before deployment.

### 17.2. Why Is Policy-as-Code Not Enough?

It can block IaC from creating a DB in the wrong region, but cannot automatically see:

- Vendor SDKs sending data directly.
- Staff exporting CSVs elsewhere.
- Managed services processing metadata under their own rules.
- Remote support granted view access to data.
- Global DNS/CDN or failover.
- Copies created outside managed IaC infrastructure.

**Monitoring, contract governance, data loss controls, and audits** must accompany it.

### 17.3. Do Not Turn “Allow Region” into Automatic Legal Assessment

A region on a technical allowlist does not mean every data transfer to it complies with the law. There may still be requirements regarding **roles, purposes, sharing conditions, transfer mechanisms, transparency notices, and individual rights**.

## 18. Protecting Transit Paths, Endpoints, and Egress Permissions

Once approved recipients are identified, restrict transmissions elsewhere as far as feasible.

| Control | Value | Limitation |
| --- | --- | --- |
| **Egress allowlist** | Reduces connections to unapproved endpoints | Changing endpoints/shared IPs/CDNs complicate control; does not prove storage location. |
| **Private connectivity/endpoints** | Reduces public network exposure in some architectures | Does not automatically define all processing locations of a managed service. |
| **TLS/encryption in transit** | Reduces interception/tampering risks in transit | Does not eliminate recipient processing in other regions. |
| **Schema allowlist** | Blocks personal fields outside purpose | Does not control network metadata or vendor secondary use. |
| **Recipient registry** | Tracks valid recipients and owners | Requires checking SDKs, network, and change events. |
| **DLP** | Helps detect/block sensitive files/payloads per channel | Does not cover all flows and has false positives. |
| **Access control/JIT** | Restricts remote support and exports | Does not fully prevent misuse by authorized users lacking purpose controls. |
| **Audit** | Provides accountability for flows or events | Logs lacking coverage do not prove no transfer occurred. |

### 18.1. Distinguish Transit from Actual Endpoints

Packets traversing a router in a country do not mean content is stored or processed there. A country-named hostname also does not prove the server operates in that country. **Focus on recipients, services, storage/compute, and access permissions**, using network routes as supporting evidence.

### 18.2. Limits Must Be Tested Under Failure

If a destination policy service stops responding, the application might **fail-open** and send to an out-of-scope fallback endpoint. Define safe failure behavior when region/recipient validation errors occur, rather than allowing sensitive data transmission just to “keep features running.”

## 19. Encryption, KMS, and Key Locations Do Not Solve the Problem Alone

Encryption reduces unauthorized access risk, but **does not make data anonymous** and does not determine processing location.

### 19.1. Examine Three Locations Separately

1. **Where ciphertext is stored:** bucket/database region.
2. **Where keys and key management operate:** key management location and authorized principals.
3. **Where data is decrypted/processed:** compute, admin consoles, vendor jobs, or recipient endpoints.

A database in region A with KMS in region A can still be **decrypted and used by a processing service in region B** if architecture and permissions allow.

### 19.2. BYOK/CMEK Does Not Prove Localization

Bring Your Own Key and Customer-Managed Encryption Keys can improve key governance, but do not replace analyzing **storage, compute, replication, and processor access locations**. Do not claim “keys are in Vietnam so data never leaves Vietnam” if actual flows differ.

### 19.3. Evaluating Supplementary Safeguards

Depending on transfer type and applicable law, encryption, pseudonymization, key separation, access limits, or other techniques may be measures to consider. Effectiveness depends on **who can decrypt, whether data needs plaintext processing, purpose, and threat model**.

## 20. GDPR Chapter V and the Concept of “Transfer” Must Be Identified Accurately

For activities subject to the **GDPR**, Chapter V (Articles 44–49) governs personal data transfers to third countries or international organisations when scope conditions are met. Regulated mechanisms include adequacy decisions (`adequacy`), appropriate safeguards (e.g., applicable types of standard contractual clauses), and derogations prescribed for specific situations.

### 20.1. Do Not Assess Transfers Solely by Server Location

To determine if a **GDPR Chapter V transfer** exists, examine current rules and guidance on **data exporters, data importers, disclosure/making available, legal roles, and recipient location**. Scenarios such as “an employee of the same legal entity working from another country” may be classified differently from providing data to a separate processor legal entity in a third country, even though security/privacy risks remain.

### 20.2. Adequacy, Safeguard Tools, and Assessing Practical Conditions

You cannot apply a “SCC signed” label and assume all transfers are lawful. Check:

- Flows and legal entities/roles within exact scope.
- Suitable legal mechanism and currently valid text.
- Supplementary requirements assessment where needed under law/guidance.
- Technical/organizational measures and enforceability.
- Subprocessors and onward transfers.
- Changes in laws or data paths.

### 20.3. Do Not Equate a DPA with a Transfer Mechanism

A controller–processor DPA and transfer-related agreements/measures may both be required, but **do not replace each other**.

### 20.4. Avoid Claiming “Every Remote Access Is a Transfer”

Some remote access activities may meet transfer criteria depending on regulations and actual roles; others do not meet the same criteria. In all cases, **access capabilities and data protection levels** still require governance.

## 21. Vietnamese Context and Multi-Market Operations: Do Not Guess Localization Rules

When processing personal data involving Vietnam, cross-check **Personal Data Protection Law No. 91/2025/QH15**, implementing regulations effective at the time of processing, and other relevant sectoral/contextual rules.

Questions Legal/Privacy must clarify:

- Which organizations and activities fall within statutory scope?
- Which definitions/conditions apply to **transferring data abroad**?
- Are there assessment, dossier, notification, approval, or exemption requirements?
- Are there **domestic storage** requirements applicable to this service/data/organization type?
- Are sectoral rules such as telecommunications, cybersecurity, finance, or children involved?
- How must processing **abroad, by processors, or via remote access** be assessed?
- Do DPAs, customer contracts, and notices accurately reflect reality?
- When multiple laws apply simultaneously, what conflict limits, transfer mechanisms, and liabilities must be handled?

### 21.1. Do Not Use a Blanket Claim “Vietnam Requires All Data to Stay in Vietnam”

That is overly broad without specifying **data type, subject, legal entity, sector, scope, and effective regulations**. Obligations differ across transfer management, domestic storage, system security, and assessment dossiers. Do not extrapolate one specific requirement into a blanket rule for all data.

### 21.2. Difference Between Commercial Commitments and Statutory Requirements

A customer may contractually require “all our data is processed only in country X,” **even when law does not impose an identical condition on every activity**. Commitments still must be honored; if unachievable, do not misrepresent them.

### 21.3. This Is Not Legal Advice

Technical maps help counsel/Privacy make substantiated decisions. They **do not replace** checking current regulations and legally binding dossiers for a specific transaction.

## 22. Transfer Impact Assessment and Privacy Impact Assessment

Depending on law, risk, and transfer mechanism, a **Transfer Impact Assessment (TIA)**, DPIA/PIA, or equivalent assessment may be needed. These assessments serve different purposes:

| Assessment | Primary Question |
| --- | --- |
| **Data location review** | Where is the data, and who can process/access it? |
| **Transfer legal assessment** | Which legal conditions govern transferring/making data available across borders? |
| **TIA (where applicable)** | Risks and safeguards for a transfer under the relevant legal mechanism. |
| **PIA/DPIA** | Privacy risks from purpose, data, technology, subjects, and mitigations. |
| **Vendor risk assessment** | Provider capability to meet contract, security, rights, and operations. |
| **Security architecture review** | Access, encryption, network flow, backup/DR, and IAM risks. |

### 22.1. Risk Factors to Review

- Identifying data, academic grades, children’s data, or sensitive data.
- Vendor/subprocessor capability to decrypt and access.
- Scale, retention, granularity, and derived data.
- Storage/processing locations, support regions, recipient count, and onward transfer potential.
- Conditions of each legal mechanism, protection levels, and supplementary measures where needed.
- Enforceability of rights, stopping processing, and cross-system deletion.
- Responsibilities during incidents or region policy changes.

### 22.2. Assessments Must Lead to Controls

A signed TIA/DPIA file while the app still sends full GPS via an out-of-scope SDK is a gap. Connect **risk → mitigation → owner → implementation → test/evidence → review**, rather than just keeping a PDF.

## 23. Transparency Notices: Do Not Overstate What Is Verified

Privacy notices, DPAs, or data protection pages may describe storage/sharing locations. Claims must match the **actual map and scope of commitments**.

### 23.1. Phrasing Examples

**Overbroad without evidence:**

> “All personal data of users never leaves Vietnam.”

**More structured and verifiable (illustrative):**

> “Learning records are stored in the infrastructure region designated in the service documentation. Certain support, notification, and analytics functions may use providers or processing locations elsewhere within the applicable scope, conditions, and published disclosures.”

The second statement **is not a complete legal notice**, nor does it replace statutory requirements to disclose specific details when mandated. All actual locations/recipients must be verified and expressed accurately.

### 23.2. Avoid Hiding Secondary Flows

If the notice says “only progress data” yet an SDK sends device identifiers or crash logs elsewhere, evaluate and fix the **actual data flow**; do not merely rewrite wording to legitimize excessive data collection.

### 23.3. Recipient Information Must Be Useful

Depending on applicable law, disclosing recipients or categories of recipients, purposes, transfer conditions, and data subject rights may be required. Listing merely “trusted partners” may fail to provide adequate practical context.

## 24. Data Subject Rights Across Cross-Border Copies

When personal data has reached multiple services and countries, a request for **access, rectification, deletion, withdrawal of consent, objection, or restriction** may affect multiple destinations.

### 24.1. Defining Scope on the Map

For example, a learner data deletion request may cover:

1. Learning DB and read replicas.
2. Search indexes.
3. Data warehouse and feature stores.
4. SDK/analytics vendors within scope.
5. Exported files and reports containing data subject to rights.
6. Logs under applicable conditions and evaluated exceptions.
7. Backup/restore mechanisms.
8. Subprocessors receiving data from processors.

### 24.2. Cross-Vendor Instructions Require Clear States

`REQUEST_SENT` → `ACCEPTED` → `APPLIED_AT_TARGET` → `VERIFIED_IN_SCOPE`, alongside open exceptions/targets. An HTTP 202 response **does not prove complete deletion** across all copies, especially those in other countries.

### 24.3. Avoid Collecting Extra Identifiers to Fulfill Rights

If an analytics event only has a pseudonymous ID, building a new fingerprint to link every event to a learner may increase risk. Workflow design must balance rights fulfillment with **data minimization, reasonable verification, and linkage limits**.

### 24.4. Copy Retention Does Not Automatically Follow Source

Deleting a record in the primary DB does not inherently delete snapshots, vendor events, or exported files. Each system requires **lifecycle policies and reconciliation mechanisms**.

## 25. Region Changes, Failover, and Subprocessors Must Trigger Review

Maps should not be a one-time snapshot for an audit binder and then forgotten.

### 25.1. Events Requiring Review

- Creating new cloud resources.
- Enabling cross-region replicas/backups/DR.
- Migrating compute or databases to another region.
- Enabling CDN edge caching or edge functions.
- Adding SDKs, analytics, crash reporters, or AI providers.
- Vendors adding/moving subprocessors or remote support locations.
- Adding exporters/SFTP/reports/email delivery.
- Data warehouse opening data shares or notebooks in another region.
- Changing retention/backup policies.
- Running migrations or testing with real data in a new region.
- Egress incidents or audit findings.
- Changes in applicable laws/contract terms/transfer conditions.

### 25.2. Detecting Drift

You can use:

- Periodic cloud inventory.
- IaC/config drift detection.
- Network egress alerts.
- Schema registries and endpoint inventories.
- Vendor change notices.
- Contract reviews and Privacy release gates.
- Audit logs for granting remote support access.
- Restore/DR drills and destination checks.

**Do not use a `compliant=true` flag in place of verification.**

### 25.3. Maps Require Review Expiry

Each location record should have `reviewed_at`, `next_review_trigger`, and evidence refs. If a vendor changes architecture, old records should transition to `STALE` until re-verified, not keep showing as valid.

## 26. Incident: Detecting Data Reaching an Unexpected Region/Recipient

A security monitor detects an SDK sending learner events to an endpoint not in the recipient registry. Response should distinguish **indicators**, **actual data sent**, **impact level**, and **legal obligations**.

### 26.1. Investigation Process

1. **Record:** timestamp, endpoint, app/SDK, suspected data categories.
2. **Prevent continuation appropriately:** temporarily block/halt out-of-scope flow when safe and authorized.
3. **Verify actual data:** payloads, server-observed metadata, event count, timeframe, affected individuals.
4. **Identify recipient:** legal entity, service, region, subprocessors, and processing type.
5. **Reconcile map:** purpose, contract/instructions, data contracts, and commitments.
6. **Assess obligations:** Privacy/Legal reviews transfer conditions, incident handling, and notifications/reports under law/contract.
7. **Handle copies:** contact vendor where needed, stop use, delete/return, and gather evidence noting practical limits.
8. **Remediate:** fix SDK config, egress policy, field allowlist, and change control.
9. **Retest:** verify Web/Mobile, offline buffers, batch retries, and backups.
10. **Update register:** status, evidence, unknown areas, and scoped conclusions.

### 26.2. Do Not Infer Solely from GeoIP

An IP geolocated in country X does not guarantee vendor compute/data storage sits in X. Treat it as a **signal requiring verification** with other evidence to avoid inaccurate incident reports.

### 26.3. Do Not Confuse Blocking Access with Deleting Received Copies

Blocking an endpoint stops new transmissions, but data already received by the vendor may still reside in raw logs or backups. Apply lifecycle rules and appropriate rights to handle historical data.

## 27. RACI for Identifying Locations and Data Transfers

| Task | Suggested A | Suggested R | C/I |
| --- | --- | --- | --- |
| Define purpose and data to process | Processing Owner | Product + Data Owner | Privacy, Legal |
| Inventory resources and actual regions | Platform/Infrastructure Owner | SRE/Cloud Engineering | Security, Data Owner |
| Data lineage, replicas, and warehouse | Data Platform Owner | Data Engineering | Processing Owner, Privacy |
| Analyze roles and recipients | Processing/Privacy Owner | Privacy + Vendor Management | Legal, Security |
| Assess transfer/localization conditions | Legal/Privacy Owner | Legal + Privacy | Processing Owner, Vendor Ops |
| Design region/IaC/egress policies | Security/Platform Owner | Platform + Security Engineering | Privacy, Data Team |
| Verify vendor/subprocessor/support locations | Vendor Relationship Owner | Vendor Ops + Procurement | Privacy, Legal |
| Retention, deletion, backup/restore | Data/Service Owner | Operations + Engineering | Privacy |
| Privacy notices and transparency records | Processing Owner | Product + Privacy | Legal, Communications |
| Resolve findings/incidents | Incident Owner | Security + Privacy + Service Owners | Legal, Vendor Ops |
| Review evidence and scoped conclusions | Control/Compliance Owner | Reviewer + Data/Platform Owners | Privacy, Legal |

RACI is **task coordination**; it does not alter the legal roles of organizations or data processors.

### 27.1. Data Owners Must Know More Than the Primary DB

Business data stewards must coordinate with infrastructure, analytics, logs, vendors, and backups. A Cloud Engineer knows the DB region, but may not know where an SDK sends crash data.

### 27.2. Have a Single Point of Holistic Accountability

Avoid every team saying “that’s another vendor’s responsibility.” Assign an owner for the **end-to-end processing activity map**, alongside owners for individual edges and systems.

## 28. Location Verification and Evidence Matrix

| Scenario | Outcomes to Verify |
| --- | --- |
| Database configured for region A | Actual config/instance is in A, not just project name. |
| Enable read replica | Target region recorded in data map and policy. |
| Automated backup | Backup storage/retention verified per service. |
| DR failover | Compute and copies move to evaluated region; drill evidence exists. |
| Create new object bucket | Region and replication match allowlist. |
| Deploy worker/serverless | Execution region within scope; separate logs checked. |
| Add queue/DLQ | Message retention and storage region match policy. |
| CDC to warehouse | Connector, broker, ETL, and storage locations recorded. |
| New search index | Index/snapshot regions and access permissions checked. |
| CDN serving personal data | No unintended public caching; log/edge scope reviewed. |
| Analytics SDK before user selection | Optional events not sent if processing conditions unmet. |
| SDK offline then reconnects | Endpoint and buffered data re-verified. |
| Crash reporter | No excess tokens/PII sent; vendor/location assessed. |
| Vendor changes subprocessor | Register and legal review triggered prior to change where needed. |
| Vendor support remote access | Actor, scope, potential/observed location, and audit. |
| Export CSV to partner | Recipient, scope, receipt/storage location, retention, and rights checked. |
| KMS in region A, compute in B | Do not assume plaintext is processed only in A. |
| Endpoint IP geolocates to X | Do not automatically conclude data is stored in X. |
| Cloud IaC blocks regions outside allowlist | Policy tests and enforcement at deploy confirmed. |
| Resource created manually outside IaC | Detected by inventory/drift detection. |
| Authz/PDP or region policy service fails | Does not fail-open for out-of-scope processing paths. |
| New AI inference | Input/output/logs, compute, embeddings, and subprocessors scoped. |
| Vendor API returns 202 for deletion | Do not mark Verified when outcome is missing. |
| Restore old snapshot | Does not resurrect altered rights/consent states. |
| Contract or law changes | Triggers reassessment and notice updates where needed. |
| Learner changes access country | Do not infer legal transfer solely from user location. |
| Audit record is `STALE` | Do not use it as evidence for the current release. |
| Temp export folder on worker | Temp files, execution country, TTL, and cleanup reviewed. |
| Support access abroad | Recipient role and applicable conditions assessed, not just IP. |
| Data replicated to test environment | Region, synthetic/reduced data, and permissions controlled. |

### 28.1. “No Transfer Observed” Tests Require Coverage

Observing no events at one proxy does not prove absence of other paths like Mobile SDKs, batch workers, serverless, direct vendor APIs, or backup copies. Define the **set of egress paths**, observation tools, and observation window.

### 28.2. Keep Minimal Evidence

Technical evidence typically needs resource IDs, config versions, services, regions, network endpoint classes, test timestamps, expected/actual, reviewers, and limitations. You do not need to copy real learner data into every audit log.

## 29. End-to-End Case: LearningHub Expands Across Countries

### 29.1. Initial Architecture

LearningHub serves customers in Vietnam and chooses:

- Web app and API in Singapore.
- Progress database in Singapore.
- Object storage holding certificates in Singapore.
- External vendor email delivery and crash reporting outside core infra.
- Event analytics for optional features.
- Periodic backups with unverified target regions.

In product materials, Marketing wants to state: “All data is in Singapore.”

### 29.2. Step 1 — Build Activity-Based Inventory

| Activity | Data Group | Source | Destination | Location Status |
| --- | --- | --- | --- | --- |
| Core learning | Progress, scores | Mobile/Web | API + Primary DB | Singapore per verified config |
| Certificates | Name and certificate | Certificate Service | Object storage | Singapore per config; CDN unreviewed |
| Optional analytics | Events, possible device ID | SDK | Vendor collector | Not fully verified |
| Email | Address and content | Notification Service | Email vendor | Processing region unverified |
| Crash logs | Stack, metadata | Client/API | Error monitoring vendor | Unverified |
| Reporting | Dataset, aggregate | CDC/ETL | Warehouse | Config under review |
| Backups | Snapshots | DB/storage | Backup/DR | Unverified |

**Important:** Mark `UNKNOWN` instead of guessing countries from vendor names.

### 29.3. Step 2 — Audit Payloads and Recipients

Hypothetical test results:

- Primary DB is indeed in Singapore.
- Analytics SDK sends extra device metadata not in the field allowlist.
- Crash reporter logs partial URLs containing emails in query strings.
- CDN may serve certificates across multiple edge nodes.
- Warehouse is located in a different region from the DB in test config.
- Backup destination is omitted from architecture docs.
- Vendor has not provided a complete list of remote support access regions.

These are **real gaps**; do not claim “everything is only in Singapore.”

### 29.4. Step 3 — Analyze Legal Questions

Privacy/Legal must clarify:

1. LearningHub’s role with each customer and activity.
2. Countries/regions of subjects and relevant laws.
3. Which vendor data sharing qualifies as a transfer under applicable frameworks.
4. Which mechanisms/assessments/instructions are needed before allowing new recipients or regions.
5. Whether localization requirements or specific contractual commitments apply.
6. What privacy notices, DPAs, subprocessor lists, and risk assessments require updates.

### 29.5. Step 4 — Fix Design and Commitments

| Gap | Action |
| --- | --- |
| SDK collects unapproved fields | Disable unnecessary autocapture, allowlist at client/collector, test outbound |
| Crash logs contain emails | Sanitize before sending, restrict stacks/URLs |
| CDN certificates lack policy | Design public/private per purpose, cache tests, and access |
| Warehouse elsewhere | Review purpose, conditions, change region if needed and valid |
| Backups unclear | Gather service-specific evidence and configure retention/DR |
| Vendor support location unclear | Request info, permissions/JIT, and assess conditions |
| Notice claims “all Singapore” | Do not publish overbroad claims; describe verified scope accurately |
| Data map omits subprocessors | Add registry, change notification, and owner |

### 29.6. Step 5 — Release Gate

Do not release a new flow solely because resources were created in an allowlisted region. Require:

- Approved data contract/recipient register.
- Privacy/Legal review per applicable law.
- Matching IaC/config and actual resource inventory.
- Outbound tests on Web/Mobile and backend.
- Assessed subprocessors/remote access/backups.
- Executable paths for retention and data rights.
- Evidence of scope, versions, and limitations.
- Critical findings resolved before marking passed.

### 29.7. Step 6 — Honest Explanation to Customers

An auditable conclusion:

> “The primary progress database and certificate store are currently configured in Singapore per resources verified on date X. Analytics, email, crash monitoring, CDN, backups, and support access operate under separate scopes; corresponding locations and conditions are governed per processing records, contracts, and current assessments.”

This **is not a final privacy notice** and must not be used if the underlying facts remain unverified. It illustrates **stating exact scope** instead of false absolute promises.

## 30. Practical Exercises

### Exercise A — Identify Locations Needing Review

An application has:

- Primary database in country A.
- Read replica in country B.
- Cloud monitoring at another vendor.
- Global CDN.
- Support staff in country C.
- AI inference service in country D, log storage location unknown.
- Mobile SDK sending crash reports automatically.
- Data warehouse with no owner.

Answer:

1. Which points may store data?
2. Which points may **process without retaining long-term copies**?
3. Which parties may access remotely?
4. What data/evidence is needed to verify each point?
5. What must be marked `UNKNOWN` or `CONTRACT_ONLY`?
6. Which changes may require a legal transfer assessment?
7. Is storing encryption keys in A sufficient to prove data is not processed in D?
8. If the CDN only serves public assets, what metadata must be checked?
9. Who is accountable for completing the data map?
10. Which tests must be repeated when the vendor changes subprocessors?

### Exercise B — Complete a Location Register

Given an activity `support_case_resolution` containing learner emails, error logs, and screenshots. The helpdesk belongs to a vendor, and data can be viewed by an on-call team across multiple countries.

Design a record including:

- Processing activity and purpose.
- Personal data and sensitivity level.
- Recipient legal entity and role.
- Data at rest, data in use, access locations, and backups.
- Subprocessors and attachment storage locations.
- Evidence/config/contract basis.
- Retention, DSAR, and deletion.
- Legal review reference where needed.
- Owner, reviewed-at, confidence, and open gaps.

### Exercise C — Evaluate a Claim

A technical director states:

> “Our data never leaves Vietnam because the DB is in Hanoi, DNS returns a Vietnamese IP, and KMS keys are also placed in Hanoi.”

Write a brief critique by checking:

- Backend/worker/AI compute.
- Backups/replicas/DR.
- SDKs, crash logs, analytics vendors.
- CDN/edge and logs.
- File exports and recipient devices.
- Remote admin/support.
- Control plane/metadata services.
- IP-based localization and limits of inference.
- Activity-based legal condition analysis.

### Exercise D — Change Scenario

A vendor announces moving a subprocessor group to another country. The contract includes a change-notification mechanism, but the Product team wants to skip review because “the data is encrypted.”

List verification questions on roles, data flows, decryption capabilities, raw/derived data, transfer conditions, subprocessor flow-down, rights support, and incidents. Propose a release gate and evidence to collect.

## 31. Implementation Checklist for Cross-Border Storage and Processing Mapping

### Scope and Purpose

- [ ] Inventory of processing activities, purpose IDs, data categories, and subjects exists.
- [ ] Distinguishes data at rest, in use, in transit, and remote access.
- [ ] Does not use a single region field to represent the entire system.
- [ ] Derived data, logs, metadata, and export copies inventoried.
- [ ] Roles of legal entities/vendors/subprocessors analyzed by activity.

### Infrastructure and Technical

- [ ] Locations of primary DB, read replicas, snapshots, backups, and DR verified.
- [ ] Compute, serverless, ETL, warehouse, search, brokers/DLQs, object storage have region records.
- [ ] CDN/edge, cache, WAF, and observability have separate scopes.
- [ ] Client SDKs, crash reporters, and telemetry are not omitted.
- [ ] Processing regions of AI inference, logs, embeddings, and training checked per service terms.
- [ ] KMS key storage location separated from data processing/decryption locations.
- [ ] IaC/policy-as-code or equivalent controls and drift detection exist.
- [ ] Egress/recipient controls exist and failure/offline/batch scenarios tested.
- [ ] DNS/GeoIP not treated as sole proof of location.

### Contracts, Transparency, and Legal

- [ ] Vendor provides service-specific region scope, not just marketing docs.
- [ ] DPA, documented instructions, subprocessor register, and remote support permissions reviewed.
- [ ] Legal/Privacy determines laws and transfer conditions based on reality, not inferred solely from region.
- [ ] Localization requirements examined if actually applicable by law/contract.
- [ ] Where GDPR applies, Chapter V distinguished from controller–processor/DPA obligations.
- [ ] Transfer assessments/TIA/PIA/DPIA have owners, measures, and evidence where needed.
- [ ] Privacy notices do not overclaim or omit secondary flows.
- [ ] Review mechanisms exist when changing vendors, subprocessors, regions, backups, or purposes.

### Evidence and Operations

- [ ] Location Register has source, destination, action, purpose, location, and owner.
- [ ] Statuses `VERIFIED`, `CONTRACT_ONLY`, `UNKNOWN`, `STALE`, and open gaps applied properly.
- [ ] Evidence includes versions, timestamps, environments, sources, and scopes; no vague screenshots.
- [ ] Able to reconcile network/config/vendor docs and resolve contradictions.
- [ ] DSAR, deletion, retention, and restore cover copies across relevant locations.
- [ ] Incident workflow knows how to identify unapproved destinations and parties to coordinate.
- [ ] Owners/review cadences and change triggers defined.
- [ ] Real personal data not used unnecessarily just to test locations.
- [ ] Conclusions scoped to known data; unverified areas not concealed.

## Guiding References

- **GDPR — Regulation (EU) 2016/679:** [Official Text at EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), especially Chapter V (Articles 44–49) on transfers within scope, Article 5 principles, Article 28 processor obligations, and Article 32 security of processing.
- **European Data Protection Board (EDPB):** [Guidelines and decisions](https://www.edpb.europa.eu/), reference guidance on interplay between Article 3 and Chapter V, transfer criteria, and supplementary measures in relevant contexts.
- **European Commission:** [Data protection](https://commission.europa.eu/law/law-topic/data-protection_en), reference effective transfer tools, adequacy, and standard contractual clauses where applicable.
- **NIST Privacy Framework:** [NIST Documentation](https://www.nist.gov/privacy-framework) on identifying data activities, risk assessment, and recipient governance.
- **Cloud provider documentation:** **Service-specific** documentation on regions, data residency, backups, support access, and subprocessors of the actual provider; always check versions and commitment scopes.
- **ISO/IEC 27701 and ISO/IEC 27001:** Reference privacy governance, processors, data assets, access security, and control assessment; check relevant standard versions.
- **Vietnam:** Cross-check Personal Data Protection Law No. **91/2025/QH15**, implementing regulations, and sectoral rules effective at the time of processing; do not assume all activities share identical localization or transfer requirements.

These sources are learning references. **Technical location does not automatically determine the lawfulness of a data transfer**; conclusions must rely on roles, data flows, purposes, laws, and applicable dossiers.

## Remember

**“Where is the data?” must be answered across the entire lifecycle and all copies, not just the primary database.** Distinguish **storage, compute, transit, backup, remote access, and recipient processing**; map **SDKs, CDNs, logs, ETL, warehouses, AI, exports, backups, DR, and subprocessors**. Every location needs **an evidence source, timestamp, version, owner, and confidence level**, including `UNKNOWN` when unverified. A cloud region, IP address, contract, or encryption key location **does not automatically prove** all data resides in a single country. Use policy-as-code, egress controls, authorization, data contracts, change reviews, and testing to reduce design drift; connect technical findings to legal assessments, transparency, rights, retention, and incidents. **State only what has been proven within a specific scope**, and keep reviewing when data flows or providers change.
