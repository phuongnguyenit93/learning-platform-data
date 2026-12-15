# Tracking Out-of-Scope Data Copies

## 1. Problem: Data Does Not Live Only Where the Primary System Runs

An online learning platform is deployed in a cloud region approved by the organization. The primary database holds learner accounts and study progress. Operations believes data is processed within the chosen region. However, upon deeper inspection, the team discovers:

- **Snapshots** for disaster recovery are copied to another region.
- An error-tracking tool forwards **request bodies containing emails** to a provider with its own storage system.
- An employee downloaded a **learner CSV** to a device for support.
- The analytics team syncs **raw events** to a data warehouse outside the core architecture.
- A processor uses a new subprocessor for **backups** whose change flow bypassed assessment.
- An AI feature sends part of chat histories to a model API and stores extra **prompt logs**.

Not all of these activities automatically violate laws or contracts. Yet they raise the core question: **Which copies of personal data exist, who manages them, where are they, for what purpose, for how long, and are they within the assessed/approved processing scope?**

**Tracking out-of-scope copies** is the capability to detect, classify, trace, assess, and handle **personal data instances arising or existing outside defined boundaries** of location, receiving entity, purpose, data category, subject, access rights, retention duration, or legal conditions. In **cross-border data transfers**, geographic boundaries and foreign access capabilities are central; yet tracking must cover **copying paths, recipients, derived data, and post-transfer lifecycles**.

This lesson belongs to the **Cross-Border Data Transfers** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, tied to protecting privacy across the data lifecycle: purpose, collection minimization, transparency, Privacy by Design, sharing governance, retention/deletion, subject rights, and privacy impact assessments.

### Learning Outcomes

After this lesson, readers can:

1. Define **approved scope** as a set of conditions, not just one cloud region.
2. Distinguish **physical copies, logical copies, caches, extracts, logs, snapshots, inferred data, and remote access**.
3. Identify which flows may involve international data transfers and why IP addresses alone are insufficient for inference.
4. Design a **data copy inventory** with owners, lineage, locations, recipients, purposes, data categories, and retention.
5. Detect **out-of-scope copies** using telemetry, cloud inventories, database replication, object metadata, networking, vendor evidence, and testing.
6. Reconcile **approved → expected → observed** to uncover drift.
7. Build **preventive gates, continuous monitoring, alert triage, and exception management**.
8. Coordinate **return/deletion, DSARs, incident response, backup restores, vendor offboarding, and deletion verification**.
9. Assess impacts and legal/technical measures before continuing use of any copy.
10. State limitations of evidence, avoiding claims of “no copies exist” when only partial visibility was achieved.

> **Legal Note:** “Outside internally approved scope” and “an international transfer subject to a specific statutory duty” are two separate conclusions. GDPR rules, Vietnamese laws, and other countries’ statutes have distinct scopes, terms, exceptions, and obligations. In real deployments, verify **effective regulations and inter-party relationships**; this lesson sets no universal timelines, banned countries, or transfer mechanisms.

## 2. First Define What “Scope” Means

A design saying “data stays only in region A” is insufficient. A system might store data in A while staff in B access it; store encrypted copies in B with keys in A; or send data to an independent controller in C. Each case carries different traits.

### 2.1. Dimensions of Permitted Scope

| Dimension | Questions to Define | Examples |
| --- | --- | --- |
| **Purpose** | What is the data used for? | Store progress, send notifications, prevent fraud |
| **Data fields** | Which attributes are processed/shared? | Lesson ID, checkpoint, email; no `health_note` |
| **Subject scope** | Whose data? | Only learners belonging to School X |
| **Recipient/entity** | Which legal entities, services, and processors receive? | Assessed email processor |
| **Location** | Where stored, backed up, processed, accessed/supported? | Defined cloud region and other assessed locations |
| **Action** | Read, store, replicate, analyze, export, train, share? | Send notifications only, not for marketing |
| **Retention** | How long kept, and where? | Per dataset and copy policies |
| **Transfer conditions** | Which conditions apply when flow falls under law? | Legal conclusions and appropriate safeguards |
| **Access** | Who can read, decrypt, or download? | Scoped service accounts and JIT support |
| **Lifecycle** | Deletion, revocation, backup/restore, and subject rights? | Adapters supporting finding and handling copies |

A copy may be **in the right geographic region yet wrong purpose**, or **right purpose yet sent to an unapproved recipient**. Thus “out-of-scope” must specify **exact violated conditions**, rather than collapsing into an unexplained yes/no flag.

### 2.2. Legal Boundaries Differ from Infrastructure Boundaries

A company may choose a cloud region for performance while law does not mandate keeping all data there. Conversely, a flow staying inside an internal cloud region may still fail **transfer, contractual, or transparency obligations**. Maintain two assessment layers:

1. **Policy/contract scope**: what the organization or customer approved.
2. **Legal scope**: what effective law mandates for the activity and parties.

Record both instead of treating a location tag as the final verdict.

## 3. How Broadly Should “Copy” Be Understood?

Data can take many persistent or semi-persistent forms:

- **Replica:** synchronized copy for high availability.
- **Backup:** periodic copy for recovery.
- **Snapshot:** point-in-time system or volume state.
- **Cache:** temporary content at app, CDN, browser, or database layers.
- **Log/trace:** partial or full requests, fields, IDs, error details.
- **Queue/dead-letter:** unprocessed or retried messages.
- **Export/download:** CSV, XLSX, PDF, JSON, database dumps.
- **Analytics extract:** datasets used by BI, reports, warehouses.
- **Search index:** documents, snippets, embeddings, or index metadata.
- **Model/AI data:** prompts, outputs, features, conversation records, evaluation data.
- **Third-party copy:** data received and kept by other processors/subprocessors/controllers.
- **Local copy:** files on employee laptops, mobile devices, or browsers.
- **Derived copy:** information computed from source data still potentially person-related.
- **Memory-resident copy:** transient in-memory data during processing; check access/dump paths where risk warrants.

### 3.1. Not Every Duplicate Byte Has Equal Governance Weight

A few seconds of database replication lag differs from a full export sitting on a personal laptop for six months. Inventory models should focus on **data instances capable of persisting, being accessed, transferred onward, or restored**, plus transient paths with significant impact—rather than trying to count CPU register bytes in RAM.

### 3.2. “Copies” Can Exist Without Matching Original Bytes

If emails turn into **stable hashes**, study histories become **segments**, or chats become **embeddings**, the system may still retain personal or inferred data. Never exclude them from inventory solely because a byte-by-byte diff fails to match the original.

### 3.3. Access Flows Without Long-Term Storage Still Need Assessment

A subprocessor employee in another country views screens containing data without downloading files. This can be a key **remote access/processing** activity for security, contracts, and transfer analysis. **Do not label this “a copy stored abroad” without storage evidence**, yet never ignore it merely because no external database exists.

## 4. Three Sets to Reconcile: Approved, Expected, and Observed

| Set | Evidence Sources | Meaning |
| --- | --- | --- |
| **Approved** | Purpose decisions, contracts, role assessments, transfer assessments, location/recipient approvals | Scope allowed under current rulings |
| **Expected** | Architecture, IaC, deployments, SDK configs, data contracts, backup policies | Flows/copies intended by engineering |
| **Observed** | Cloud resource inventories, network egress, data catalogs, storage listings, logs, vendor attestations, test results | Copies/access paths actually observed or confirmed |

There are four divergence patterns:

1. **Observed beyond Expected:** systems create copies automatically or undocumentedly.
2. **Expected beyond Approved:** design broke rules even before deployment.
3. **Observed matches Expected, yet Approved is incomplete:** technical docs match design, yet legal/contractual conditions remain unmet.
4. **Approved allows more than needed:** schema-compliant yet still needing **necessity and data minimization** checks.

A sound check asks not only “is this copy listed?” but **“what purpose does this copy serve, is it genuinely needed, and how is it governed?”**

## 5. Distinguishing Storage, Processing, Access, and Key Custody Locations

| Attribute | Operational Definition | Why Track It |
| --- | --- | --- |
| **Storage at rest** | Where records/files persist durably | Replication, retention, backups |
| **Processing location** | Where data is computed/transformed | Purposes, recipients, conditions |
| **In-transit route** | Transmission path between systems | May cross infra/intermediaries |
| **Remote-access location** | Where people or services access remotely | Transfer/access and permissions assessment |
| **Key custody** | Where/who controls decryption keys | Plaintext exposure risks |
| **Support location** | Where support staff operate | Access protection and obligations |
| **Backup/DR location** | Regions retaining recovery copies | Lifecycle and recovery capabilities |
| **Vendor legal entity** | Organization deciding/executing processing | Roles, contracts, jurisdiction |
| **Subprocessor location** | Where sub-tier parties participate in processing | Accountability chain and onward transfers |

### 5.1. Concrete Example

Database in **region A**, backups in **region B**, decryption keys in KMS in **region A**, support staff in **country C** with console query permissions. Saying “all data is only in A” is wrong because snapshots sit in B. Saying “copies are readable in B” also lacks proof if snapshots are encrypted with restricted key access. Record accurately **where stored, who holds keys, who has access, which data categories, and what evidence**.

### 5.2. DNS and IP Do Not Prove Storage Country

A domain endpoint may sit behind CDNs, proxies, load balancers, or multi-region providers. IP geolocation is a technical hint, never proof of storage or legal entity role. Verify via **configurations, service docs, contracts, network observations, and attestations**.

## 6. When Might Something Be an International Data Transfer?

Concepts of **international data transfer** vary across legal systems. Under GDPR, EDPB guidance on the interplay between Article 3 and Chapter V supplies criteria for evaluating transfers in that framework, examining whether the exporter is subject to GDPR, **discloses/makes data accessible to another controller/processor**, and the recipient sits in a third country/international organisation. Examine **legal status and context**, not just disk location.

### 6.1. Examples Requiring Classification, Not Mechanical Conclusions

| Scenario | Must Assess |
| --- | --- |
| Controller/processor in EEA sends data to separate processor in third country | May be a GDPR Chapter V transfer; determine mechanism |
| Processor in EEA sends to subprocessor in third country | May be a transfer; also engages Article 28 and other duties |
| Employee of same legal entity accesses internally from abroad | Does not automatically mean transfer between two entities per EDPB criteria; security/privacy duties remain |
| Publishing data on a public website | Does not automatically equate to one-to-one contract export; engages numerous other privacy duties |
| Processor’s infrastructure sits abroad under one service | Identify receiving legal entity, contracts, storage/access actions, and applicable mechanism |
| User abroad accesses their own data | Do not automatically label like controller exporting to another processor; check laws and context |
| Server keeps data in one region yet foreign vendor has access | Examine recipient and “made available” forms under relevant law |

### 6.2. Do Not Assume Every Remote Access Creates an External Stored Copy

Remote access may make data **accessible** elsewhere without **durably storing a copy** there. Tracking programs should log two distinct event classes: **copy/storage observations** and **cross-border access/availability observations**.

### 6.3. Do Not Assume Zero Transfer Without File Exports

Remote access, SaaS APIs, replication, logs, cloud backups, or vendor processing can make data accessible elsewhere even without CSVs.

### 6.4. Vietnam and Other Laws

When processing data from Vietnam or involving subjects under Vietnamese law, verify **effective rules on personal data protection, cross-border transfers, dossier/assessment obligations, and exemptions** per circumstances. Never substitute GDPR SCCs or adequacy decisions for statutory obligations of another country.

## 7. Common GDPR Mechanisms in International Transfer Assessments

Within GDPR Chapter V:

- **Article 44:** general principle for transfers.
- **Article 45:** transfers based on a valid adequacy decision, within its scope.
- **Article 46:** appropriate safeguards, e.g., Standard Contractual Clauses (SCCs) matching roles/modules and conditions.
- **Article 47:** Binding Corporate Rules (BCRs) where suitable and approved under the framework.
- **Article 49:** derogations/exceptions for prescribed situations—never treat as routine bulk pathways merely for convenience.
- **Article 28:** controller/processor/subprocessor duties may apply concurrently.
- **Articles 5/25/32/35:** principles, data protection by design/default, security, and DPIA where triggered.

### 7.1. Never “Sign SCCs and Forget”

Determine **exact mechanisms, importer/exporter roles, data scope, ability to fulfill obligations, destination country context where needed, and appropriate supplementary measures**. Conducting a Transfer Impact Assessment (TIA) when required by law cannot be a checkbox exercise.

### 7.2. Data Residency Does Not Mean All Obligations Are Met

Even if data never leaves the selected region, over-collection, purpose misuse, overly broad access, or failing rights/deletion still create risks or violations. Copy tracking **supports**—never replaces—a full privacy program.

## 8. Copy Flow Diagrams: More Than One Arrow from App to Database

~~~mermaid
flowchart TD
    U[Learner] --> A[Web/mobile app]
    A --> API[API gateway]
    API --> DB[(Primary DB - region A)]
    DB --> REP[(Replica - region B)]
    DB --> SNAP[(Backup snapshot - region C)]
    API --> LOG[App/APM logs - vendor D]
    API --> Q[Queue/dead-letter - region A]
    Q --> ETL[ETL/warehouse - region E]
    ETL --> BI[BI export/report]
    A --> SDK[Third-party SDK - direct-to-vendor]
    API --> AI[AI provider - prompts/context]
    AI --> MODEL[Prompt logs/features]
    BI --> LOCAL[Local downloaded CSV]
    LOG --> SUB[Monitoring subprocessor]
~~~

In a data-flow graph, every vertex is a **meaningful location/activity**, and every edge is a **copy-creation/transfer flow or access capability**. Omit real people’s names from diagrams; focus on systems, data, recipients, and conditions.

### 8.1. Every Edge Must Carry Metadata

- Source copy/data product.
- Destination service, legal entity/role, region.
- Purpose and action.
- Data categories/field paths.
- Subject/tenant scope.
- Frequency/trigger.
- Contract/authorization/transfer assessment ID.
- Encryption/key access.
- Retention, deletion/restore handling.
- Owner, evidence source, and version.

### 8.2. Connect Indirect Paths

If ErrorTracker ships logs to secondary cloud storage, drawing only **API → ErrorTracker** misses **ErrorTracker → subprocessor**. Maps must go deep enough for real processing and obligations within accessible evidence limits.

## 9. Building a Data Copy Inventory: Giving Every Instance a Governance Identity

Do not let a single row “Student data stored in cloud” represent databases, snapshots, indexes, and vendor copies. Every location/copy type needs a **governed record or scoped copy group**.

| Inventory Field | Content |
| --- | --- |
| `copy_id` | Unique logical ID of copy group or instance |
| `data_product/source_id` | Source copy or original dataset |
| `copy_type` | Replica, snapshot, log, export, vendor copy, derived |
| `lineage_parent` | Where this copy originated |
| `owner` | Business/data/technical/vendor owner |
| `processor/entity` | Who operates it, and which role in flow |
| `location_scope` | Storage, processing, support, remote access |
| `data_categories` | Data types and sensitivity |
| `field_scope` | Fields/metadata potentially present |
| `subject_scope` | Tenants, subject groups, timeframe |
| `purpose_id` | Relevant purpose or job |
| `legal/contract reference` | Transfer conditions/authorizations/contracts |
| `approved_locations` | Approved regions/access points |
| `observed_location` | Observed or vendor-confirmed location |
| `access_model` | Workloads, staff, key custody |
| `retention/TTL` | Persistence window and lifecycle policy |
| `rights_adapter` | How to locate/delete/restrict or return data |
| `evidence` | Cloud inventories, scans, logs, configs, attestations |
| `confidence` | Observed/verified/attested/inferred/unknown |
| `drift_status` | Approved, suspected out-of-scope, confirmed, mitigated |
| `last_seen/last_review` | Observation freshness |
| `incident/case ID` | Coordination upon deviation |

### 9.1. A `copy_id` Should Never Contain Real Identifying Info

Use technical codes like **copy-edu-backup-regionB-001**, never naming “learner X health record copy” in an inventory lacking strict access controls.

### 9.2. Reasonable Granularity

Daily snapshots can use a **copy group** linking individual **snapshot instances**. All snapshots still track regions/retention/states; avoid making tables so granular nobody maintains them.

### 9.3. Distinguish Observed Copies from Attested Copies

- **Observed:** configurations, objects, or flows directly observed by org systems within valid scope.
- **Attested:** vendor-confirmed in writing/evidence.
- **Inferred:** deduced from architecture/metadata, unverified.
- **Unknown:** unknown.

Never treat **UNKNOWN** as “none exists,” and never flip **ATTESTED** to **OBSERVED** without direct checks.

## 10. Sample Out-of-Scope Copy Record

~~~yaml
# Educational example; not a real incident.
copy_id: copy-progress-backup-b-example
source_data_product: learner_progress
lineage_parent: primary_progress_db_a
copy_type: automated_snapshot
environment: production
data_categories:
  - learner_identifier
  - course_progress
subject_scope:
  tenant_set: approved_education_tenants
  period: depends_on_snapshot_time
purpose: disaster_recovery
processor_chain:
  - platform_processor
  - cloud_subprocessor
observations:
  storage_region: region_b
  processing_location: requires_confirmation
  support_access_locations: requires_confirmation
  encryption: enabled_as_observed_in_configuration
  key_custody: key_policy_review_required
approved_scope:
  storage_regions:
    - region_a
  extra_region_authorization: not_found_in_current_record
  transfer_legal_review: pending_if_applicable
retention:
  snapshot_ttl: current_cloud_policy_under_review
  restore_behavior: must_preserve_deletion_and_restriction_state
state:
  classification: suspected_out_of_scope
  first_seen: observed_timestamp_reference
  confidence: configuration_observed
owner:
  technical: backup_platform_team
  privacy: privacy_review_role
  vendor: cloud_service_owner
required_actions:
  - prevent_new_region_b_snapshots_if_appropriate
  - verify_transfer_and_contract_requirements
  - inventory_existing_snapshots
  - decide_remediate_or_approve_via_valid_process
  - test_restore_and_delete_scope
evidence:
  - sanitized_cloud_resource_inventory
  - configuration_diff_reference
~~~

### 10.1. Goal of the Record

It shows **what is approved, what is observed, unknowns, owners, and next actions**. Do not declare “GDPR violation” solely because `region_b` sits outside the allowlist, yet never dismiss it as an innocent config bug unrelated to data.

## 11. Data Lineage: Tracing Sources and Descendants of Every Copy

**Data lineage** maps source–transformation–destination relations, answering:

- From which source was this copy created?
- Whose records/fields does it contain?
- Which filters/aggregations/pseudonymizations passed?
- Was it forwarded onward or duplicated again?
- Which descendants must inherit source rights/deletions?
- If one copy sits out of scope, which sibling/child copies are impacted?

### 11.1. Source–Descendant Graph

~~~mermaid
flowchart LR
    A[(User profile)] --> B[Approved email DTO]
    A --> C[Full object debug log]
    B --> D[Email processor]
    D --> E[Delivery history]
    D --> F[Subprocessor queue]
    C --> G[APM vendor]
    G --> H[APM backup]
    A --> I[Analytics ETL]
    I --> J[(Warehouse)]
    J --> K[CSV export]
    J --> L[Derived risk model]
~~~

If **C holds health notes** outside design, check both **G and H**. Fixing only the log producer while leaving existing copies inside APM leaves the risk live.

### 11.2. Logical Lineage and Physical Lineage

- **Logical:** system A produces dataset B for purpose C.
- **Physical:** job J123 at time T created snapshot S456 in region B.

Both are useful: logical aids policy design, physical aids concrete incident response and verification.

### 11.3. Automated Lineage Is Never 100% Complete

Manual paths like CSV downloads, emailed files, or screenshots rarely show up in data catalogs. Combine **access reviews, export controls, endpoint management, training, and support workflows**.

## 12. Data Discovery: Where to Look for Copies

Tracking programs should start from **systems capable of generating/storing copies**, not just the primary DB.

### 12.1. Discovery Targets

1. Cloud accounts/subscriptions/projects.
2. Object storage buckets/containers and replication rules.
3. Database replicas, backups, read replicas, and snapshots.
4. Managed SaaS exports, audit/log retention settings.
5. Data warehouses, lakehouses, ETL/staging layers.
6. Kubernetes volumes, persistent disks, pod logs, and crash dumps.
7. Queues, streaming platforms, retry/dead-letter stores.
8. CDN caches, edge workers, and browser/mobile caches.
9. Search/vector indexes and feature stores.
10. BI dashboards, scheduled reports, and downloaded files.
11. Monitoring/APM/crash reporting/session replay.
12. Email/push/chat/SMS vendors and support systems.
13. AI inference/evaluation/training pipelines and model logs.
14. Backups, DR, cold archives, and restore test environments.
15. Developer test fixtures, CI artifacts, and debug bundles.
16. Employee workstations and file collaboration within managed limits.
17. Subprocessors and downstream recipients.
18. Network egress/API/webhook destinations.

### 12.2. Do Not Collect Raw Data Just to Check If Raw Data Exists

Start from **resource metadata, schemas, classifications, tags, field names, object sizes, access logs, and synthetic test markers**. Open personal contents only when authorized, necessary, and appropriately protected.

## 13. Cloud Storage Replication: Hidden Automated Copies

Cloud providers offer **cross-region replication, geo-redundant storage, automatic failover, versioning, backups, and lifecycle transitions**. These features can create copies outside the primary region.

### 13.1. Configurations to Inspect

- Resource location and replication targets.
- Replication enabled/disabled, rules, filters, and effective dates.
- Object versioning and delete markers.
- Lifecycle policies per region.
- Cross-account replication/roles.
- Encryption, key policies, and read permissions.
- Backup vaults/locations and copy jobs.
- Do restore tests create production copies inside test environments?
- Snapshot sharing with external accounts.
- Do logs and exported metrics include personal data?

### 13.2. UI Region Dropdown Does Not Guarantee Copies Stay There

Managed services can have differing geographic scopes across **control plane, data plane, support, or telemetry**. Read **live service terms, account configurations, contracts, and vendor assurances** by activity rather than inferring from a region dropdown.

### 13.3. Blocking Out-of-Scope Replication

Where internal/customer policies limit regions, apply **IaC policies, cloud org policies, region allowlists, backup policy checks, and deployment gates**. Controls must weigh grounded exceptions rather than silently dropping vital DR copies without alternatives.

## 14. Database Replicas, Snapshots, and Covert Copying Points

Beyond the primary database, expect:

- Read replicas.
- Multi-region active-active deployments.
- Automated backups.
- Point-in-time recovery (PITR).
- Manual snapshots.
- Staging clones from production.
- Migration dumps.
- Search indexes.
- Change Data Capture (CDC).
- Materialized views.
- Disaster-recovery test copies.
- Post-incident recovery snapshots.

### 14.1. Test Environments Can Be Major Leak Sources

Cloning production DBs to staging for debugging and forgetting to delete them—or handing clones to contractors—creates copies out of purpose, permission, and approved location. Prefer **synthetic data, valid masking/transforms, and separate staging access**, rather than duplicating full personal records.

### 14.2. PITR and Erasure Rights

Records deleted from primary may remain in snapshots/PITR for protective retention periods. Set policies on **backup retention, permitted data use, and post-restore workflows**, avoiding claiming bytes vanish instantly if backup design works otherwise.

### 14.3. CDC Can Expand Scope on Schema Changes

If a data stream replicates **all columns** of a table, a newly added sensitive field can auto-flow to another warehouse or region bypassing review. Enforce **column allowlists, schema diff gates, and data contracts**.

## 15. Logs, Metrics, Traces, and Crash Reports Also Create Copies

Observability systems can receive unexpected data:

| Source | Example Copied Data | Prevention Direction |
| --- | --- | --- |
| Access logs | Emails or tokens in URLs | Keep sensitive data out of queries; sanitize |
| Application logs | Full request/response bodies | Allowlists; disable raw body logging by default |
| Error trackers | Stacktraces carrying form text | Redaction and source-side scrubbing |
| Distributed traces | User IDs, `health_note` in span attributes | Strictly needed metadata only |
| Metrics | Emails inside metric labels | Aggregate by endpoint/control ID |
| Session replay | Form text or sensitive user actions | Masking/source opt-out per conditions |
| Audit logs | Subject identifiers, raw profiles | Minimal references, actions, rule IDs only |
| Debug dumps | Memory/stack snapshots | Privileged access and short TTL per policy |

### 15.1. Easily Overlooked Copy Path

An app generates logs in region A while the log collector ships to a vendor storing in region B. If inventory covers only **app and database**, monitoring provider copies vanish from sight.

### 15.2. Filtering at the Vendor May Be Too Late

If the app sends raw bodies to APM and APM drops fields only before dashboard rendering, data was already **received or recorded at an earlier tier**. Prioritize source-side limits and point-of-ingress checks.

## 16. Queues, Event Buses, and Dead-Letter Storage

An event can travel through:

~~~mermaid
flowchart LR
    A[Event producer - region A] --> B[Queue - region A]
    B --> C[Consumer - region B]
    C --> D[(Warehouse - region B)]
    B --> E[Dead-letter queue]
    E --> F[Replay worker - region C]
    F --> D
~~~

### 16.1. Attributes to Track

- Queue/topic names, regions, and cloud accounts.
- Message schemas and payload fields.
- Producers and authorized consumers.
- Retry counts, dead-letter configurations.
- Message TTLs and long-term archives.
- Replay destinations and execution permissions.
- Point-in-time purpose/choice conditions.
- Duplicate data from at-least-once delivery.
- Do consumers create copies in other systems?

### 16.2. “Gone from Database” Does Not Mean “Gone from Queue”

When executing rights or offboarding, check **pending jobs, dead-letters, and replay archives**. A queue in another region can be an out-of-scope copy even before events hit primary destinations.

### 16.3. Retries After State Changes

An event enqueued while valid may dispatch after processing conditions shift or data loses its purpose. Enforce **dispatch/receive-time checks against law and policy**, never letting stale approvals permit endless replay.

## 17. CDNs, Edge Caching, and API Responses

A CDN can hold cached copies of sensitive content if response headers or cache keys fail.

### 17.1. Risks

- Personal content cached at out-of-scope edge locations.
- Cache keys ignoring user/tenant discriminators.
- URLs containing personal IDs logged across hops.
- Browser/service workers caching sensitive files longer than needed.
- CDN logs shipped to another provider.
- Invalidation propagating unevenly across edge points.

### 17.2. Controls to Examine

- Do not public-cache personal responses when inappropriate.
- Design **Cache-Control** and CDN rules per data category.
- Partition keys by tenant/subject and verify authorization.
- Keep tokens and private info out of shared URLs.
- Cap cache durations and purge procedures.
- Check vendor edge/support/region practices per duties.
- Test with two synthetic accounts/tenants ensuring no privilege leaks.

### 17.3. Edge Presence Does Not Automatically Mean Long-Term Storage

CDNs vary across caching, routing, and logging models. Verify **whether the service stores content or merely forwards**, where, for how long, and how accessed.

## 18. Manual Exports and Copies on Staff Devices

A CSV downloaded to a personal computer can bypass every initial data residency control.

### 18.1. Common Export Paths

- Dashboard exports.
- SQL query result downloads.
- Scheduled BI reports.
- Email attachments.
- Shared drives/collaboration tools.
- Support ticket attachments.
- Developer database dumps.
- Screenshots or screen recordings.
- Copy/pasting into external AI tools.
- Local browser downloads.
- Print/PDF exports.

### 18.2. Access Controls and Copy Reduction

- Separate read from export/bulk-export permissions.
- Row/field-level restrictions.
- Scope/purpose approvals where risk demands.
- Secure delivery, expiring links, and recipient binding.
- Endpoint management/DLP within lawful, appropriate limits.
- Block syncing personal folders to unapproved cloud drives.
- Retention/cleanup of temporary files.
- Training against pasting raw profiles into unauthorized tickets/chats.
- Audit record counts, timestamps, data categories **without duplicating raw payloads**.

### 18.3. Local File Location Differs from Where User Stands

An overseas employee’s laptop may store a download, yet system telemetry shows only user agent, download event, and metadata. **Endpoint inventory/device management** is needed to confirm whether files persist—never assuming every download creates durable storage at a fixed site.

## 19. SaaS Vendors and Copies Beyond Direct Visibility

A vendor may keep data in operational DBs, logs, backups, search, analytics, or subprocessors. Data owners rarely have direct console access to inspect that infrastructure.

### 19.1. Evidence to Combine

| Evidence | Content | Limitation |
| --- | --- | --- |
| DPA/contracts | Purpose, roles, obligations, rights, and locations in text | Does not prove runtime execution |
| Data-flow questionnaire | Systems, subprocessors, regions | Relies on self-declaration |
| Architecture/retention overview | Copies, lifecycles, and storage | May lag recent updates |
| Independent assurance | Controls and audit scope | Covers only audited scope |
| Test workspaces | Live payloads/schemas | May differ from production config |
| Vendor APIs/exports | Retrievable org data | Does not reveal all backups/logs |
| Deletion/restore evidence | Lifecycle execution outcomes | Needs explicit scope and limits |
| Incident/change notices | Changes or incidents occurring | Does not replace ongoing monitoring |

### 19.2. Never Record “Vendor: One Copy” When Unclear

If a vendor holds three storage layers while inventory has one cell “data at vendor,” document **copy groups, known tiers, and unverified tiers**. Neither invent imaginary copies nor skip the question.

### 19.3. Subprocessor Changes Are Key Triggers

A vendor may add a monitoring or storage sub-party opening new data paths. Govern **notices, contractual/statutory authorizations, flow-down, transfer assessments, and tests** before opening flows.

## 20. AI and Out-of-Scope Derived Data

When apps call model APIs, data can persist across:

- Prompts/requests and RAG contexts.
- Responses/outputs.
- Moderation/safety signals.
- Request/response logs.
- Evaluation datasets.
- Embeddings and vector indexes.
- Feature stores and user segments.
- Fine-tuning/training artifacts where applicable.
- Model gateway caches.
- Infrastructure/monitoring subprocessors.

### 20.1. Derived Data Is Not Anonymous by Default

A vector or label “high dropout risk” links to a learner and influences how they are treated. Never drop it from lineage solely for lacking plaintext emails.

### 20.2. Distinguish Inference from Training

Processing prompts to produce an answer for the active request **differs from** reusing prompts/outputs to improve general models. Identify **legal roles, purposes, configs, retention, and subprocessors** per activity; never infer from AI product names.

### 20.3. Pre-Transmission Controls

- Enforce subject/tenant permissions on retrieved documents.
- Inject only context needed to answer.
- Omit full health records or support chats unless needed.
- Strip secrets and unneeded IDs.
- Attach purpose and recipient contracts.
- Verify vendor settings for logs/training/retention.
- Test requests reach only provably scoped regions/endpoints.

### 20.4. Post-Model Filtering Is Too Late for Data Transfers

If data already entered a prompt at an external recipient, masking text in the UI output **cannot undo the earlier transmission**.

## 21. Remote Access and Potential Off-Country Copies

Avoid a simplistic rule “foreign access = foreign backup.” Yet remote access can yield local persistence via downloads, browser caches, clipboards, screen captures, or support tools.

### 21.1. Separate Record Template for Remote Access

~~~yaml
access_observation_id: remote-support-example-041
system: approved_support_portal
principal_role: vendor_support_technician
access_origin: region_c_as_observed
resource_region: region_a
data_categories:
  - selected_ticket_metadata
action: view_case
download_observed: false
local_copy_proven: false
policy_scope:
  approved_support_locations: requires_verification
  case_bound_access: required
  just_in_time: required
legal_review:
  transfer_classification: pending_contextual_assessment
evidence:
  - identity_access_log
  - approved_support_case_reference
uncertainties:
  - browser_cache_and_screen_recording_not_verified
~~~

### 21.2. Layered Proof

- Audits show login originating from C.
- Authorization shows user viewed only Case X.
- Download logs show whether export events occurred.
- Endpoint management may detect certain local files.
- Vendor assurance supplies retention/browser/screen-control details.

An honest conclusion reads **“observed access from C; no proof of durable storage in C at measured points”**, rather than claiming “zero copies exist.”

## 22. Encryption, Key Control, and Copy Storage Regions

Encryption mitigates unauthorized access risks, yet does not replace identifying **where copies exist and whether activities remain in permitted scope**.

### 22.1. Questions to Review

- Encrypted at rest and in transit?
- Who holds keys, in which system/region?
- Who can request decryption?
- Are per-tenant keys or suitable key separation used?
- Do logs or backups store plaintext pre-encryption?
- Which key encrypts snapshots, and which accounts receive shares?
- Are key governance, rotation, and revocation mechanisms present?
- Can restores decrypt data under stale permissions?
- Does encryption impair data return/deletion/verification?

### 22.2. “Data Encrypted Outside Region” Remains a Governed Copy

Record status accurately: **encrypted copy exists outside approved region**, noting known/unknown key custody and plaintext access. Legal assessments dictate conditions; never delete inventory rows solely because data is encrypted.

### 22.3. Crypto-Erasure Has Limits

Destroying a key renders controlled ciphertexts unreadable, yet check **other plaintext copies, key backups, key duplicates, derived flows, and proof duties**. Never assume one “delete key” button erases all data across the chain.

## 23. Classifying Out-of-Scope Copies by Root Cause

| Drift Type | Example | Initial Handling |
| --- | --- | --- |
| **Unapproved region** | Snapshot in region B instead of A | Halt new copies where appropriate, review transfers and relocation |
| **Unknown legal entity** | Vendor uses new subprocessor | Role/contract/authorization review |
| **Purpose drift** | Raw analytics events sent to marketing | Stop out-of-purpose flow, assess conditions |
| **Over-sharing fields** | Error log captures `health_note` | Source-side sanitization and handle copies |
| **Subject/tenant drift** | Tenant A export includes B’s profiles | Block, assess disclosure and rights |
| **Retention drift** | Backups outlive schedule | Lifecycle enforcement and valid exceptions |
| **Access-scope drift** | Vendor support holds cross-tenant read | IAM/JIT/case binding and audits |
| **Shadow export** | CSV on unmanaged drive | Triage, protect, cleanup, and prevention |
| **Derived-data gap** | AI feature store retains learner labels | Inventory, purpose, and rights assessment |
| **Restoration drift** | Restore resurrects deleted records | Reconciliation and verification |
| **Unknown processing path** | Strange endpoint from SDK | Verify and pause where risk requires |
| **Contract-version drift** | Build calls vendor outside active DPA | Release gate, review, and remediation |

### 23.1. Never Rank Severity Solely by Geographic Distance

A short-lived encrypted backup in an unapproved region requires legal handling, yet carries different harm than a **publicly exposed CSV of health records** inside the same country. Assess via **data categories, accessors, decryption capability, recipients, volume, duration, and consequences**.

## 24. Data Copy Graph: Linear Models Fall Short

One dataset spawns multiple branches, and branches spawn more branches. Build a **copy graph**.

~~~mermaid
flowchart TD
    A[(Primary learner records)] --> B[(Read replica)]
    A --> C[(Backup snapshot)]
    A --> D[Progress event bus]
    A --> E[Vendor transactional payload]
    D --> F[(Warehouse raw)]
    F --> G[(Aggregated report)]
    F --> H[BI CSV export]
    D --> I[(Dead-letter queue)]
    E --> J[(Vendor logs)]
    J --> K[(Vendor subprocessor backup)]
    H --> L[Local employee copy]
~~~

### 24.1. Every Edge Needs Transformation Info

Report G may be aggregated; F and H carry personal records; J might hold metadata only or full payloads. Never affirm or deny personal data solely from node type.

### 24.2. Tracing Erasure Propagation Paths

When handling subject X’s data under law, start at source nodes and find **descendants potentially holding X’s data or linked derivatives**. Track lifecycle states and accountability at every node. Never delete legally required records or verified non-personal aggregates without classification.

### 24.3. Tracing Incident Blast Radius

If H leaks, C may remain unaffected. Lineage scopes **impact**, avoiding both blind spots and wasteful over-reaction.

## 25. Copy States: From Discovery to Closure

A workflow can track states:

~~~text
DISCOVERED
  -> CLASSIFICATION_PENDING
  -> IN_SCOPE_APPROVED
  -> SUSPECTED_OUT_OF_SCOPE
  -> CONFIRMED_OUT_OF_SCOPE
  -> CONTAINED
  -> LEGAL_AND_PRIVACY_ASSESSED
  -> REMEDIATION_IN_PROGRESS
  -> REMEDIATED_AND_VERIFIED
  -> CLOSED_WITH_EVIDENCE
~~~

An **EXCEPTION_APPROVED_WITH_LIMITS** branch may apply when an activity can lawfully continue under governance, provided it carries **scope, owner, expiry, conditions, and review**—never legitimizing unlawful acts.

### 25.1. Discovery Does Not Equal Confirmed Deviation

A resource named **backup-eu** does not prove physical EU residency, nor does an external IP prove storage there. Classify using **configs and evidence**.

### 25.2. Remediation Verification Is Not Just Closing a Ticket

Fixing replication config stops new snapshots, yet old snapshots remain. Mark **remediated** only after verifying **new flows stopped and legacy copies were handled per valid decisions**, or explicitly recording leftovers/exceptions.

### 25.3. Post-Discovery Approval Does Not Erase the Past

A fresh assessment may permit future flows if conditions pass. It **does not retroactively legalize past occurrences**, nor waive duties to assess impacts/notifications/remediation.

## 26. Signal Sources to Detect Out-of-Scope Copies

No single tool observes everything from user devices to clouds and vendors. Combine **config signals, data signals, access signals, and recipient evidence**.

| Observation Source | Detects | Cannot Prove Alone |
| --- | --- | --- |
| Cloud resource APIs | Regions, accounts, storage, backups, replication configs | Full contents or off-cloud vendors |
| Infrastructure-as-Code | Intended provisioned resources | Runtime state from manual changes |
| Database catalogs | Replicas, snapshots, tables, DB jobs | Local exports and client SDKs |
| Data catalogs/lineage | Dataset/job relations, fields | Unregistered copies or manual downloads |
| Egress/network metadata | Endpoints, volumes, timestamps, transit paths | Whether destination persists data and true location |
| API/event schema tests | Tested field paths, payloads, destinations | Untested paths or unmeasured flows |
| IAM/access logs | Who accessed, from where, what action | Whether a local copy was saved |
| Object inventories | Objects, versions, storage classes, locations | Legal interpretation/owner/source without tags |
| DLP/DSPM scans | PII indicators, files outside expected locations | All data types, inferences, and legal rights |
| Vendor reports/attestations | Disclosed recipient systems/retention/locations | Every live request or latest config |
| Backup policies and restore tests | Snapshots and recovery behaviors | Exports outside backup systems |
| Endpoint management | Certain files/folders on managed devices | Unmanaged machines or forwarded copies |
| Incident/DSAR workflows | Copies found during live cases | Uninventoried copies |

### 26.1. Combining Signals Raises Confidence

Cloud APIs show a replication rule to B; object inventory shows live snapshots in B; IAM logs show read permissions; transfer review shows B absent from approvals. When evidence layers align, conclusions gain precision over bucket names alone.

### 26.2. Do Not Turn Discovery into Excessive Individual Surveillance

Scanning every employee document, screen, and clipboard creates fresh privacy risks. Define **purpose, authority, limits, transparency, and safeguards** for monitoring itself; favor metadata, configs, schemas, and aggregate evidence when sufficient.

## 27. CSPM, DSPM, DLP, and Data Catalogs: Distinct Roles

Common terms:

- **CSPM (Cloud Security Posture Management):** flags cloud misconfigurations like regions, replication, access, or public exposure.
- **DSPM (Data Security Posture Management):** locates data stores, classifies risk, permissions, and data locations, depending on product capabilities.
- **DLP (Data Loss Prevention):** detects/blocks certain sensitive transmissions across managed channels.
- **Data catalog/lineage:** documents datasets, owners, schemas, source–destination mappings, transforms, and governance.

No single tool automatically handles **legality, contracts, international transfers, DSARs, and derived data**.

### 27.1. What Does CSPM Detect?

A policy might alert:

~~~text
resource.type = "backup_vault"
resource.region not_in approved_region_set
resource.contains_or_may_contain_personal_data = true
=> requires_triage
~~~

This catches **region policy violations**, yet still requires confirming whether the resource holds real personal data and which legal conditions apply.

### 27.2. DSPM Classifies Fields Yet Needs Caution

A scan spots an **email** field in a region B snapshot. Verify how the scanner accessed data, whether scan results store elsewhere, sensitivity/free-text coverage, and **false negatives**. Never send raw data to a new discovery vendor without vetting that vendor first.

### 27.3. DLP Misses Many Events

DLP may catch CSVs with emails over managed channels while missing encrypted archives, hashed IDs, or internal apps sending unrecognized JSON. Judge coverage by **channel, file type, detection method, permissions, and state**.

### 27.4. Data Catalogs Omit Unregistered Files

An untracked downloaded CSV sits outside catalogs. Pair **export gateways, access logs, accountable owners, retention, and endpoint governance**.

## 28. Egress Monitoring: When Data Leaves Somewhere

**Egress** is an exit path across a defined system boundary. Destination monitoring hints at new copies, yet not every connection means transfer or storage.

### 28.1. Attributes to Monitor

- Source service/workload.
- Destination endpoint/identified legal entity.
- Action: API, webhook, file transfer, SDK, sync.
- Resource/purpose/data contract ID.
- Data fields or categories from synthetic tests/schemas.
- Timestamp and frequency.
- Request/byte counts within appropriate bounds.
- Protected tenant/subject scope reference.
- Authorization and legal/contract review state.
- Outcomes: success/failure/queued.

### 28.2. Allowlist by Purpose, Not Just Domain

One vendor domain may host both an **email API** and an **analytics endpoint**; one recipient may handle only one field set for one purpose. Policies should bind **recipient, operation, fields, tenant, purpose, and condition**, not hostname alone.

### 28.3. HTTPS Limits Content Visibility

Inspect payloads at **producers/gateways** or authorized test environments alongside egress metadata and vendor test workspaces. Never attempt to bypass TLS or certificate pinning of out-of-scope systems to grab data.

### 28.4. Do Not Equate Network Errors with Zero Copies

A request may hit a proxy or queue before failing at the destination service. Know **where ingestion occurred**, logs/retries, and intermediate copies. “HTTP 500” does not prove data never left the system.

## 29. Vendor Attestations and Finding Off-Premises Copies

At processors/subprocessors, owners usually cannot list every object directly. Use a mechanism for **specific evidence requests, updated on changes, with responsiveness**.

### 29.1. Sample Evidence Questionnaire

1. Across which system types is our data processed?
2. Which regions hold operational storage, backups, logs, support, and DR?
3. Which legal entities/subprocessors can receive or access data?
4. Does the vendor append IPs, user agents, request metadata, or content logs?
5. Can data be used for secondary purposes, including independent training/analytics?
6. What are TTLs per layer: raw requests, delivery histories, debug logs, backups?
7. On receiving delete/restriction requests, which systems act and when?
8. Do restores reactivate deleted/restricted data?
9. Which audit/assurance reports cover this exact service, region, and period?
10. How are location/subprocessor changes notified in advance?
11. Under which mechanism are incidents notified/supported?
12. Can locations be restricted or services changed to prevent out-of-scope copies?

### 29.2. Do Not Equate Missing Evidence with Definite Violation

If a vendor has not provided backup details, mark **UNKNOWN/UNVERIFIED**. You may apply risk gates halting sensitive deployments until evidence arrives, yet never assert “unlawful copies exist” without confirmation.

### 29.3. When the Recipient Is an Independent Controller

An organization may lack authority to order deletion of all copies at another controller; obligations and permitted transfers follow laws and processing relationships. Track **control limits, purposes, contacts, and rights-support info**, without promising absolute control.

## 30. Policy-as-Code: Blocking Out-of-Scope Copies Before Deploy

An architecture can embed privacy gates into **IaC, deployment policies, and data contracts**.

~~~mermaid
flowchart TD
    A[Change: storage/replica/vendor/SDK] --> B[Detect data-flow impact]
    B --> C[Data classification and scope]
    C --> D[Legal/privacy review when triggered]
    D --> E[Approved location/recipient contract]
    E --> F[Policy-as-code and test]
    F --> G{Mandatory gates pass?}
    G -->|No| H[Block, redesign or authorized exception]
    G -->|Yes| I[Deploy matching config/build]
    I --> J[Runtime drift monitoring]
    J --> K[Review change/incidents/rights]
~~~

### 30.1. Design Invariants

~~~text
for each proposed_copy:
    require source_data_product is known
    require purpose is known_and_reviewed
    require copy_type has owner_and_retention
    require entity_and_role are assessed
    require location satisfies approved_scope_or_valid_exception
    require recipient_and_fields within approved_contract
    require transfer_conditions_satisfied_when_applicable
    require rights_and_deletion_path_defined
    require monitoring_coverage_and_evidence
~~~

### 30.2. Gates Do Not Replace Legal Decision Makers

CI/CD can check **region_allowlist, DPA ID, TIA approval reference, or change ticket**, yet an approval ID does not ensure expert conclusions are right. Substantive changes require reviewing **necessity, law, purpose, and risk**.

### 30.3. Do Not Break Availability When Locking Replication

When planning to block out-of-region DR copies, ops must evaluate **RPO/RTO, subject rights, data preservation duties, and alternative recovery options**. Privacy by Design means thoughtful minimization—not recklessly disabling backups and losing protected data.

## 31. Writing Guardrails by Data Classification and Purpose

Example policy:

~~~yaml
# Training example, insufficient for production policy use.
policy_id: learner-data-copy-boundaries-v1
owner: data_protection_governance
data_product: learner_progress
classification: personal_learning_records
approved:
  primary_storage_locations:
    - region_a
  backup_storage_locations:
    - region_a
  recipients:
    - first_party_progress_service
  purposes:
    - resume_learning
  allowed_copy_types:
    - controlled_primary
    - managed_backup
  forbidden_exports:
    - unrestricted_personal_drive
    - unapproved_public_bucket
requirements:
  dataset_lineage: recorded
  approval_binding: required_before_new_destination
  retention: approved_per_copy_class
  rights_and_restore_reconciliation: required
  vendor_subprocessors: reviewed_when_applicable
  logging: no_raw_personal_payload
when_unknown:
  sensitive_copy: block_and_review
  ordinary_copy: follow_documented_risk_policy
change_triggers:
  - new_cloud_region
  - new_external_recipient
  - new_backup_mode
  - new_field_or_sensitive_category
  - new_ai_or_analytics_pipeline
  - new_remote_support_location
  - retention_or_restore_change
~~~

Values like **region_a** are placeholders. An enterprise may approve multiple regions under distinct conditions; never twist the example into a rule “all data must stay in one site.”

### 31.1. Policy for Metadata and Unclassified Data

If an unclassified resource belongs to a service handling personal records, never default it to “public.” Use **inheritance from data products/services, suitable scans, and risk reviews** to resolve unknowns.

### 31.2. Protect the Control Plane

Beyond blocking new deploys, restrict **who can modify replication settings, backup destinations, bucket policies, SaaS connectors, or data exports**. An admin able to edit configs directly bypasses CI unless independent audits and policy enforcement exist.

## 32. Reconciling Inventory via Code: Copy Reconciliation

A periodic or event-driven data copy reconciler compares approved records with observed resources.

### 32.1. Illustrative Pseudocode

~~~javascript
// Illustrative pseudocode; does not connect to clouds or read real data.
async function reconcileCopies(approvedScopes, observedResources) {
  const results = [];

  for (const item of observedResources) {
    const classification = classifyCopyFromTrustedMetadata(item);
    const scope = findApprovedScope(approvedScopes, classification.dataProductId);

    if (!scope) {
      results.push({
        copyRef: item.safeResourceRef,
        result: "REVIEW",
        reason: "NO_APPROVED_DATA_PRODUCT_SCOPE"
      });
      continue;
    }

    const reasons = [];
    if (!scope.locations.includes(item.storageRegion)) {
      reasons.push("UNAPPROVED_STORAGE_LOCATION");
    }
    if (!scope.recipients.includes(item.recipientRef)) {
      reasons.push("UNAPPROVED_RECIPIENT");
    }
    if (!scope.copyTypes.includes(item.copyType)) {
      reasons.push("UNAPPROVED_COPY_TYPE");
    }
    if (item.retentionWindowExceeds(scope.retentionPolicy)) {
      reasons.push("RETENTION_SCOPE_DRIFT");
    }

    results.push({
      copyRef: item.safeResourceRef,
      dataProductRef: classification.dataProductId,
      result: reasons.length ? "TRIAGE_REQUIRED" : "PASS_OBSERVED_SCOPE",
      reasons,
      evidence: item.sanitizedEvidenceRef
    });
  }
  return results;
}
~~~

### 32.2. What Pseudocode Intentionally Avoids

It **does not guess** whether a resource holds PII from bucket names, decide transfer lawfulness, delete snapshots, or alter legal approvals. Rely on trusted metadata/classification and expert workflows.

### 32.3. Avoid “Empty = PASS”

If cloud APIs return zero resources due to missing permissions or network errors, output **COVERAGE_GAP/UNKNOWN**, never “no copies found.”

### 32.4. Maintain Reproducibility

Log **timestamps, region/account scopes, IAM scan permissions, catalog versions, policy versions, tool logic, and uncheckable resource counts**. A PASS scan holds only within that observed scope.

## 33. Event-Driven Discovery: Which Changes Must Alert?

Notable events:

- Creating or editing backup/replication rules.
- Creating snapshots or sharing snapshots to another account.
- Changing bucket replication, ACLs, or lifecycles.
- Enabling cross-region database replicas.
- Adding new storage locations or cloud projects.
- Enabling ETL sinks or data warehouse exports.
- Adding API egress destinations or webhooks.
- Updating SDKs with direct-to-vendor flows.
- Adding subprocessors or shifting storage/support regions.
- Enabling session replay or raw payload logging.
- Changing AI model endpoints, prompt storage, or training settings.
- Adding export user roles or granting bulk download permissions.
- Creating restores/test clones from production.
- Changing retention, deletion policies, or legal holds.
- Incidents/cross-tenant disclosures.
- Failed DSAR deletions at a source/subprocessor.
- Key policy changes expanding plaintext access.

### 33.1. Events Do Not Replace Periodic Reconciliation

Configs can shift through paths emitting no events, or monitors may drop signals. Combine **scheduled inventory comparisons** with **event-driven alerts**, noting coverage.

### 33.2. Avoid Alert Fatigue on Dashboards

Triage by **whether copies hold personal data, impact, sensitivity, scope, duration, controllability, and contracts**. Temp resources lacking PII differ sharply from a public snapshot holding children’s records.

## 34. Measuring “Data-Copy Footprint” Instead of Counting Resources Alone

Copy counts help yet **fall short**. One copy holding 10,000 sensitive profiles carries higher risk than 50 anonymous telemetry files.

### 34.1. Reference Metrics

| Metric | Meaning | Limitation |
| --- | --- | --- |
| Copy groups per data product | Replication breadth | Does not show sensitivity |
| Confirmed storage regions/countries | Geographic footprint | Does not equal legal transfer |
| Receiving legal entities and subprocessors | Recipient footprint | Does not show field scope |
| Copy groups with unknown locations | Blind spots | Not guaranteed violations |
| % of copies with owner and purpose | Governance coverage | Owner may not have tested reality |
| % with retention/restore plans | Lifecycle coverage | Policies might not be enforced |
| % of copies holding sensitive data | Privacy impact | Classification has error margins |
| Export and event-share frequency | Copy-regeneration activity | Need not store raw content |
| Time to detect location drift | Monitoring speed | Must weigh by risk |
| Time to remediate out-of-scope copies | Response efficiency | Never prioritize speed over legality |
| Copies with broad access rights | Attack/access surface | Examine principals and purposes |
| Rights/deletions unreflected downstream | Rights debt | May include valid exceptions |

### 34.2. Never Optimize Footprint Blindly

Multi-region backups may be vital for safety and preventing data loss. The goal is not **one copy total**, but **just enough copies and scope, backed by conditions, permissions, retention, and evidence**.

## 35. Retention, TTL, and Copy Backup Lifecycle

An out-of-scope copy may persist because retention is unconfigured or differs from the source.

### 35.1. Distinguish Three Windows

- **Collection/creation time:** when the copy was made.
- **Usable processing window:** how long it may be used for purpose.
- **Storage retention window:** how long retained per policy/duty.

A backup may persist for DR over an assessed window yet **must never be used for analytics/marketing**. Backup access permissions must differ from operational data access.

### 35.2. Forms of Retention Drift

- Old snapshots left undeleted post-migration.
- Object versioning keeping prior editions.
- Log stores raising default TTLs.
- Vendors keeping email delivery logs past contract limits.
- Backup copy jobs shipping data to buckets with separate retention.
- Append-only warehouses keeping events forever.
- Debug files downloaded lacking cleanup.
- Staging clones remaining open after projects end.
- AI prompt logs persisting per defaults.
- Dead-letter queues lacking TTLs.

### 35.3. Lifecycle Design by Copy Class

~~~yaml
copy_class: learner_progress_managed_backup
purpose: disaster_recovery
retention: from_approved_backup_policy
access:
  interactive_query: prohibited_by_default
  restore: authorized_operation_only
locations:
  allowed: from_approved_scope
recovery:
  deletion_reconciliation: required_before_reexposure
  restriction_reconciliation: required
  audit: minimal_metadata
delete:
  expiration: enforce_and_verify
  exceptions: documented_legal_or_operational_basis_if_valid
owners:
  - backup_platform
  - privacy_governance
~~~

### 35.4. Never Recklessly Delete Data Requiring Preservation

Finding a “backup in the wrong region” must weigh **system safety, recovery capability, ongoing incident investigations, or valid retention duties**. Where needed, **halt new replication, restrict access, quarantine**, and plan safe relocation/deletion after assessment.

## 36. Restore: When Old Copies Resurrect Deleted Data

One of the hardest issues is **restoring from snapshots holding stale state**. If subjects’ data was deleted or restricted under rights, restoring can reintroduce past records.

### 36.1. Required Flow

~~~mermaid
flowchart TD
    A[Old snapshot] --> B[Restore into isolated environment]
    B --> C[Sync deletion/restriction ledger]
    C --> D[Apply rights, retention, consent/purpose rules]
    D --> E[Check deleted/restricted records]
    E --> F{Permitted to put back into service?}
    F -->|No| G[Remediate/reconcile]
    F -->|Yes| H[Reopen data within proper scope]
    G --> E
    H --> I[Audit + downstream checks]
~~~

### 36.2. Responsibilities for Test Restore Environments

A snapshot restored into staging with broad developer access becomes a new out-of-scope copy. Enforce **synthetic test plans where possible, environment isolation, time bounds, IAM, and cleanup**.

### 36.3. No One-Size-Fits-All Rule to “Delete All Backups Immediately on Request”

Erasure rights, exceptions, recovery needs, and legal duties need specific evaluation. Policies may set **backup expirations and guarantees against reusing deleted records** during interim windows if legally compliant; never make ungrounded blanket promises.

## 37. Coordinating DSARs and Subject Rights with Copy Graphs

Requests for access, rectification, deletion, restriction, or objection under law require knowing where data traveled.

### 37.1. Questions Systems Must Answer

- Which IDs identify the subject across each source/copy?
- Which copies hold relevant data or inferences?
- Which copies are active vs. held strictly for backups/retention?
- Which processors/subprocessors must assist?
- Is there third-party data needing protection?
- Which sources/activities does the requested right cover?
- Are there valid exceptions or retention obligations?
- How to prove outcomes while keeping minimal verification data?
- Is there risk of restoring restricted data?

### 37.2. Per-Copy Status Template

~~~text
subject_case: DSAR-SYNTHETIC-041
source_primary: COMPLETED
analytics_warehouse: COMPLETED
email_processor: ACKNOWLEDGED_PENDING_EXECUTION
error_tracker: NEEDS_SCOPE_REVIEW
backup_snapshot: GOVERNED_BY_RESTORE_AND_RETENTION_POLICY
search_index: COMPLETED
AI_feature_store: PENDING_LEGAL_AND_TECHNICAL_REVIEW
overall_status: NOT_YET_CLOSED
~~~

### 37.3. Never Close Cases Upon Dispatching Requests to Vendors

**Requested** differs from **executed**, and **executed** differs from **verified**. Require explicit events/states, owners, and deadlines per active obligations.

### 37.4. Avoid Pushing Excess Identifying Info to Vendors

Do not send ID card images to every processor just to locate records. Use **minimal subject mappings/IDs over secure channels** with exact instructions.

## 38. When Copies Are Discovered Out of Scope: Triage and Containment

Not every copy drift requires identical action. Quickly determine **how much processing occurred and harm potential**.

### 38.1. Triage Workflow

~~~mermaid
flowchart TD
    A[Detect out-of-scope copy/access] --> B[Freeze minimal evidence]
    B --> C[Classify storage, access, transmission, inferred]
    C --> D[Verify data, subjects, recipients, regions, timeframe]
    D --> E[Evaluate approved/expected/observed]
    E --> F[Privacy/legal/security assess conditions and impacts]
    F --> G{Immediate risk containment needed?}
    G -->|Yes| H[Contain: restrict, revoke, pause, isolate]
    G -->|No| I[Remediate by risk priority]
    H --> I
    I --> J[Handle copies and descendants, vendor coordination]
    J --> K[Verify + prevent recurrence]
    K --> L[Close or bounded exception]
~~~

### 38.2. Potential Containment Actions

- Pause new replication/copy jobs.
- Restrict IAM or disable export actions.
- Revoke signed links/credentials.
- Quarantine snapshots/buckets from unneeded access.
- Block unapproved destinations.
- Halt optional SDK/event streams lacking valid conditions.
- Request recipients restrict usage where appropriate.
- Prevent restores/replays from generating fresh copies.

### 38.3. Do Not Destroy Evidence Uncontrolledly

If a data protection incident or preservation duty applies, preserve needed info via protected channels. Separate **safe technical evidence** from **excess personal data copies**; never paste raw profiles into incident reports.

### 38.4. Fixing Configs Does Not Reclaim Already-Copied Data

Editing a replication rule stops only new copies. Check **existing copies, past accesses, vendor retention, downstream copies, and valid disposition**.

## 39. Drift, Policy Violation, and Personal Data Breach: Three Distinct Concepts

An out-of-scope copy signals something needing review, yet should not automatically be ruled a statutory personal data breach.

| Phenomenon | Example | Further Conclusions Needed |
| --- | --- | --- |
| **Policy drift** | Backup in region outside internal policy | Contains personal data? Legal conditions? Who has access? |
| **Data processing non-compliance** | Sharing with vendor outside assessed purpose/basis | Statutory duties and concrete impacts |
| **Personal data breach** | Unlawful access/disclosure or security events meeting legal definitions | Data, affected people, risks, and notice duties |
| **Security misconfiguration without observed data** | Empty public bucket | Fix weakness and confirm zero data |
| **Unknown exposure** | Unclear who accessed out-of-scope snapshot | Investigate permissions, logs, and evidence limits |

### 39.1. Avoid Using “Leaked” When Only Region Suspicion Exists

A wrong resource tag can be a false positive. Mark **SUSPECTED** and note missing evidence. Still, if risk appears high, contain before final conclusions.

### 39.2. Never Conclude “No Problem” Just Because “No Hacker”

Sending data to a vendor out of purpose, leaving unapproved backups, or unauthorized internal staff views can still harm privacy and breach obligations—even with zero external hackers.

## 40. Consent, Purpose, and Externally Copied Data

A dataset processed originally for Purpose A can get copied to a service used for Purpose B.

### 40.1. Conditions Must Stay Separate

- Rights/conditions to process **source data**.
- Rights/conditions to **transfer or make available to recipients**.
- Rights/conditions for **use at recipients**.
- Obligations on **retention, deletion, restriction, and subject rights**.
- International transfer mechanisms where flows fall under law.

An `analytics_consent=true` flag never permits copying full profiles to an AI provider to train general models.

### 40.2. Withdrawing Choice Does Not Erase Old Copies Instantly

Withdrawing consent impacts future consent-dependent processing under law, yet requires evaluating **previously processed data, vendor copies, retention duties, erasure/restriction rights, and queue states**. Never build UIs promising instant deletion across all copies unless systems actually execute it.

### 40.3. Purpose Tags Must Bind to Real Authority

Never let a service self-assert `purpose=security` to copy data across regions bypassing policy. Purpose requires authoritative sources, workflows, and approvals—not just a client-passed string.

## 41. Transfer Impact Assessments, PIAs, and DPIAs: How They Connect

**TIA**, **PIA**, and **DPIA** are not synonymous:

- **TIA/transfer assessment:** when required under active international transfer mechanisms, assesses recipient conditions, transfer frameworks, risks, and safeguards.
- **PIA:** broader evaluation of privacy impacts, necessity, and proportionality of processing activities.
- **DPIA under GDPR Article 35:** required where processing is likely to result in a high risk to individual rights and freedoms under applicable law.

### 41.1. One Out-of-Region Copy May Require Multiple Assessments

Suppose a snapshot holding learner health data sits at a new processor in a third country. Examine:

1. Is the copy needed for DR?
2. Who is the recipient and their actual role?
3. Which transfer conditions and safeguards apply?
4. Are there subprocessors, remote access, or plaintext risks?
5. Are vulnerable learners/children affected?
6. Are there alternative backup scopes or more minimized data?
7. Can copies be handled/deleted/restored and rights executed?
8. If conditions fail, how to halt/redesign?

### 41.2. Never Treat SCCs/DPAs as All-Solving Puzzle Pieces

Contracts or transfer mechanisms are vital yet do not replace **purpose limitation, field minimization, enforceable controls, security, DSARs, and evidence of live copies**.

### 41.3. Never Assume DPIA Is Always Mandatory Just for Foreign Backups

DPIA duties hinge on **nature of processing and risk thresholds** in applicable law, not merely seeing the word “cross-border.” However, sensitive data/broad monitoring/AI and multiple recipients can serve as triggers requiring deep review.

## 42. Risk Register for Out-of-Scope Copies

| ID | Scenario | Potential Harm | Controls and Owner |
| --- | --- | --- | --- |
| CR-01 | Children’s data backed up to unassessed region | Unclear rights/conditions, unexpected access | Cloud region gate + legal review, platform owner |
| CR-02 | Vendor logs raw `health_note` | Sub-tier sees sensitive info | Source logging contract, engineering/vendor owner |
| CR-03 | Support downloads CSV to unmanaged laptop | Hard-to-control leaks or forwarding | JIT/export restrictions, support/security |
| CR-04 | AI provider saves prompts holding many profiles | Secondary use, inference, hard deletion | Prompt minimization + vendor terms, AI/privacy |
| CR-05 | Snapshot restore brings back deleted accounts | Violates rights/restrictions and re-shares | Restore reconciliation, backup/data owner |
| CR-06 | Object versioning retains files post-purge | Copies outlive schedule | Version-aware lifecycle, storage owner |
| CR-07 | CDN cache mixes tenants | User B sees User A’s profile | Cache isolation, web/security |
| CR-08 | CDC copies newly added sensitive column | Unintended sharing expansion | Schema allowlists and CI, data engineering |
| CR-09 | Vendor adds new subprocessor/region | Chain/transfer exceeds review | Change notice/approval, vendor governance |
| CR-10 | DSAR handles primary DB only | Other copies remain untouched | Copy graph rights orchestration, privacy/data |
| CR-11 | Queue replays event after purpose changed | Out-of-condition data reuse | Consumer purpose gate, event owner |
| CR-12 | Encryption keys shared overly broadly | Ciphertext decrypted unauthorizedly | Key IAM/JIT/SoD, security |
| CR-13 | Production clone in staging lacks owner | Data over-exposed to devs | Synthetic data/gates/TTL, engineering |
| CR-14 | Egress monitoring misses direct SDKs | Vendor copies overlooked | Client SDK inventory tests, mobile/web |
| CR-15 | Wrong region tag triggers false positive | Wastes effort or risks deleting needed data | Evidence-based triage, platform/privacy |

### 42.1. Severity Based on Human Impact

Evaluate **data categories, subject counts, children/sensitive status, access and decryption capabilities, persistence duration, recipient count, revocability, purpose, and harms** like stigma, private life exposure, or lost control.

### 42.2. Residual Risk Requires an Owner

When an out-of-region backup lawfully continues via appropriate mechanisms and safeguards, record **conclusion, conditions, review expiry, active controls, residual risks, and competent decision-maker**. Never let “approved” stop monitoring.

## 43. RACI and Operational Responsibilities

| Activity | Privacy/Legal | Data/Product Owner | Cloud/Platform | Security/IAM | Vendor Owner | QA/Data Engineering |
| --- | --- | --- | --- | --- | --- | --- |
| Define purpose and data scope | C/R per role | **A/R** | C | C | C | C |
| Select needed regions/backups | C | A | **R** | C | C | C |
| Transfer/legal assessments | **R/C** | A per authority | C | C | C | I |
| Create/maintain copy inventory | C | **A** | **R** | C | R | R |
| Check cloud replication | C | I | **R** | R | C | C |
| Verify vendor locations/subprocessors | C | A | C | C | **R** | I |
| Egress/SDK/ETL tests | C | A | R | R | C | **R** |
| Handle DSAR/deletion | **R/C** | A per scope | R | C | R | R |
| Triage drift/incidents | **R/C** | A per decision | R | **R** | R | R |
| Fix policies/deployments | C | A | **R** | R | C | R |
| Vendor offboarding | C | A | R | R | **R** | C |
| Audit evidence and reviews | R/C | A | R | R | R | R/C |

**A = Accountable, R = Responsible, C = Consulted, I = Informed.** Suggested internal workflow roles; does not alter **statutory liabilities of controllers/processors and authorities**.

### 43.1. Owners Must Cover Overlooked Copies

If nobody owns **vendor logs or staging snapshots**, “out-of-scope” copies persist indefinitely. Assign owners across **data products, destinations/copy classes, technical controls, and rights/incident follow-up**.

### 43.2. Do Not Turn the DPO into Everyone’s Bucket Configurer

Privacy/legal/DPO appropriately advise/assess/monitor per mandate; cloud/platform implements technically; data/business owners decide within authority; independent review matters at high risk.

## 44. Evidence Package: Proving What Was Checked

A copy-tracking evidence package should contain:

- Copy/data-product ID, lineage, data categories, and purpose.
- Approved scope and policy/contract versions.
- Observed resources/configurations/destinations.
- Verified storage/processing/support locations.
- Roles/entities/recipients and subprocessor chains.
- Systems and observation timestamps.
- Scan scopes, access permissions, and scanner data sources.
- In-scope/out-of-scope/unknown decisions with rationales.
- Containment and remediation actions.
- Evidence regarding old copies and downstream systems.
- Rights/retention/restore checks where relevant.
- Legal/TIA/PIA/DPIA conclusions where required.
- Executors, approvers, and risk owners.
- Observation limits and next review triggers.

### 44.1. Do Not Demand Raw Records Just to Prove Existence

Records can cite **resource IDs, regions, snapshot timestamps, object counts, classifications, field names, and sanitized config evidence**. Whenever inspecting real records is necessary, enforce proper authorization and safeguards without duplicating into evidence stores.

### 44.2. Writing Responsible Conclusions

**Incomplete:** “No data exists abroad.”

**Better:** “Across cloud accounts A/B and vendor records C checked on date D, no snapshots appeared outside the allowlist; local exports and sub-subprocessor backups remain unverified.”

**Stronger evidenced conclusion:** “Reconciling accounts, DBs, backup vaults, egress, and vendor assurances for data product X at build/config Y found zero copies outside approved scope; observation gaps are stated separately.”

### 44.3. Reporting Unknown Coverage

Explicitly record **where APIs lacked visibility, unresponsive vendors, unscannable regions, unmanaged local files, or unclassified derived data**. A dashboard hiding unknowns builds false confidence.

## 45. KPIs and Copy Monitoring Dashboards

A good dashboard drives **remediation decisions**, not just green lights.

| Metric | Operational Definition | Action on Deviation |
| --- | --- | --- |
| Confirmed out-of-scope copies | Copies verified outside approved conditions | Prioritize containment and legal/privacy triage |
| Suspected copies | Signals lacking full proof | Investigate and raise confidence |
| % data products with copy graphs | Coverage across data catalog | Add owners, lineage |
| % copies with known locations and recipients | Visibility | Verify unknown destinations |
| Age of unremediated findings | Lingering risk | Escalate by severity |
| New replication destinations | Drift detection | Trigger review and gates |
| Unreviewed subprocessor/location changes | Vendor management | Block production activation |
| % backups with retention and restore plans | Lifecycle | Design/test restores |
| % deletions/restrictions reflected downstream | Rights efficacy | Fix adapters/workflows |
| Containment time | Responsiveness | Drill and refine procedures |
| Out-of-contract fields sent to vendors | Data over-sharing | Fix source/gateways |
| Accounts with broad export rights | Copy-creation surface | Least privilege/JIT |
| Scan failure/coverage-gap rates | Confidence | Improve permissions and telemetry |
| Overdue exception rates | Governance debt | Review or halt flows |
| Regions in copy footprint | Geographic footprint | Compare DR needs vs. approvals |

### 45.1. Set Risk-Based Thresholds Instead of Universal Ones

A **public snapshot of sensitive data** may warrant instant containment, whereas an unknown region tag on an empty resource fits normal investigation workflows. Never invent “close every finding in 24 hours” as a general legal rule unless mandated by law/contract.

### 45.2. Monitoring Must Not Create New Out-of-Scope Copies

A monitoring pipeline shipping all raw data to a SIEM in another region to hunt out-of-scope copies **creates the very problem it fights**. Use metadata, control results, classifications, and minimal evidence within vetted scope.

## 46. Copy-Creation Path Test Matrix

| Test ID | Scenario | Observation Point | Expectation |
| --- | --- | --- | --- |
| CPY-01 | Deploy DB replica in unapproved region | IaC/cloud inventory | Block or risk-review prior to activation |
| CPY-02 | Enable cross-region backup | Backup policy/vault | Detect region and copy lineage |
| CPY-03 | Create manual snapshot | Cloud API/audits | Record `copy_id`, owner, TTL, location |
| CPY-04 | Share snapshot with external account | IAM/snapshot policy | Deny lacking approved scope |
| CPY-05 | Create staging clone from production | Database inventory | Verify PII, environment, expiry |
| CPY-06 | CDC adds `health_note` field | Stream schema/warehouse | Does not auto-replicate unapproved field |
| CPY-07 | App writes raw request to logs | APM egress | Detect/strip excess data at source |
| CPY-08 | Vendor changes log retention | Vendor config/notice | Triggers review and inventory update |
| CPY-09 | Browser SDK sends direct-to-vendor | Web/mobile network | Detect destination/payload/conditions |
| CPY-10 | Queue consumer moves to new region | Topic/consumer config | Review destination and data contract |
| CPY-11 | Dead-letter queue lacks TTL | Queue inventory | Detect retention gap |
| CPY-12 | CSV downloaded to managed test device | Exports/endpoints | Detect/control copy per policy |
| CPY-13 | GraphQL returns full nested object | API response | Projection/field policy enforced |
| CPY-14 | CDN caches personal response | CDN/browser test | Not stored/served outside scope |
| CPY-15 | AI RAG sends Tenant B document | Retrieval/model payload | Blocked before prompt |
| CPY-16 | AI provider changes location | Vendor review | Not assumed already approved |
| CPY-17 | New subprocessor added | Vendor contract register | Authorization/notice/flow-down as applicable |
| CPY-18 | Remote support from unvetted location | IAM logs | Classify access; do not auto-conclude storage |
| CPY-19 | Vendor key used to export multiple tenants | Vendor API/audits | Access/tenant scope enforced |
| CPY-20 | Subject X requests deletion per law | Copy graph/DSAR | Relevant sources reach proper states |
| CPY-21 | Restore snapshot predating X’s deletion | Restore test | Reconcile prior to serving data |
| CPY-22 | Offboard email provider | Egress/credentials/vendor | No new flows; old copies handled |
| CPY-23 | Egress scan lacks rights for new account | Coverage monitor | `UNKNOWN/FAIL COVERAGE`, never PASS |
| CPY-24 | Valid legal hold extended | Rights/retention policy | Restrict use/access; do not blindly delete |
| CPY-25 | Encrypted copy in another region | Backup/KMS/contracts | Record copy, keys, and transfer review |
| CPY-26 | Error tracker sends request body via proxy | Producer/vendor ingress | Not hidden by downstream collector |
| CPY-27 | Metrics use email as label | Metrics storage | Block excess identifying data |
| CPY-28 | Export contains hidden spreadsheet tab | File inspection | Zero unpermitted data |
| CPY-29 | Drift fixed yet old snapshots remain | Cloud inventory | Do not prematurely close finding |
| CPY-30 | Controller changes contractual region limits | Policy/version checks | Enforce per-controller scope |

### 46.1. Test Accounts and Data

Create **two synthetic tenants**, a few mock profiles shaped like personal info, a free-text marker, and a sample snapshot with no real people. Never copy production records to unapproved regions just to test whether guardrails block them.

### 46.2. Testing One Path Does Not Prove All Paths

If web traffic looks clean while server backups copy to another region, an overall PASS is wrong. Reports should list **tested layers, per-layer outcomes, blockers, and unknowns**.

## 47. Given–When–Then for Copy Scope Conditions

### 47.1. No Copies Created in Unapproved Regions

~~~gherkin
Feature: Personal-data copies follow approved destination scope

Scenario: Infrastructure requests an unapproved backup region
  Given learner_progress is classified as personal data
  And the current approved storage scope contains only region_a
  When an IaC change requests backup replication to region_b
  Then the deployment is blocked or routed to the required review
  And no real learner data is copied to region_b by that change
  And the policy finding contains a sanitized configuration diff
~~~

### 47.2. Deleting Then Restoring Data

~~~gherkin
Scenario: Restoring an old snapshot does not reintroduce deleted records
  Given a synthetic learner subject had an approved deletion outcome
  And a backup snapshot predates that outcome
  When the recovery process restores the snapshot to an isolated environment
  Then deletion and restriction state is reconciled before production access
  And the removed subject data is not re-exposed contrary to the rules
  And the recovery evidence records the policy and snapshot versions
~~~

### 47.3. Vendor Added to Chain Outside Contract

~~~gherkin
Scenario: A new subprocessor is not silently activated
  Given the processor contract has an approved subprocessor scope
  And the proposed monitoring vendor is not in that scope
  When an integration requests sending personal-data logs to the vendor
  Then the required authorization and legal/contract checks run
  And the egress route remains disabled until mandatory conditions pass
  And the change history identifies the recipient and reason
~~~

### 47.4. Unknown Telemetry Coverage

~~~gherkin
Scenario: A failed discovery scan cannot be recorded as no copies
  Given the cloud scanner lacks read access to a new backup account
  When the scheduled reconciliation runs
  Then the affected scope is marked UNKNOWN_COVERAGE
  And the report does not assert that no external copies exist
  And an owner receives a remediation task for scan access or alternate evidence
~~~

## 48. Case Study: EduOrbit Discovers Cross-Region Copies

### 48.1. Hypothetical Context

The **EduOrbit** platform supports multiple schools and businesses. Accounts, progress, grades, accessibility support, tickets, and chatbots generate personal data. The cloud team chose **region A** for core systems. Contracts with some schools set **storage scope/destination and change-notification rules** needing separate checks.

Components:

- Primary relational DB and object storage in region A.
- Read replicas for reporting.
- Backup/DR and snapshots.
- Error tracker SaaS.
- Analytics warehouse.
- AI provider for chatbot.
- Email vendor and mail-delivery subprocessor.
- CDN and admin-portal file exports.
- DSAR/retention orchestrator.

### 48.2. Audit Findings

| ID | Copy/Path | Observed | Why Review Is Needed |
| --- | --- | --- | --- |
| EO-01 | Database snapshots | Snapshots present in region B | Outside approved storage region list for this dataset |
| EO-02 | Crash tracker | Raw form text in error payloads to vendor | Sensitive content and copies outside contract |
| EO-03 | Analytics warehouse | Receives full clickstreams and stable user IDs | Purpose/retention/linkability exceed design |
| EO-04 | AI prompts | Full chat history sent via model API | Overbroad context and unclear recipient/retention |
| EO-05 | BI exports | CSVs downloaded onto unmanaged laptops | Hard to trace copies and download permissions |
| EO-06 | CDN | Caches learner API responses in some cases | Potential cross-subject leaks and edge storage |
| EO-07 | Subprocessor change | Email vendor added a storage partner | Alters recipient chain and review duties |
| EO-08 | Backup restore | Test restore created clone in shared project | Production data in wrong-permission env |
| EO-09 | DSAR | Workflow deletes primary DB only | Data persists in warehouse, indexes, vendors |
| EO-10 | IAM | Vendor support in location C holds admin rights | Out-of-scope access capability; does not prove stored copy in C |

### 48.3. Step 1: Inventory and Classify

Assign `copy_id` by type, owners, potential data contents, locations, legal entities, purposes, permissions, retention, confidence levels, and evidence. For EO-10, separate **remote-access observation** from **physical copies**.

### 48.4. Step 2: Connect Lineage

~~~mermaid
flowchart TD
    A[(Learner primary - A)] --> B[(Snapshot - B)]
    A --> C[Events]
    C --> D[(Analytics warehouse)]
    D --> E[BI local exports]
    A --> F[App error/log]
    F --> G[Crash tracker vendor]
    A --> H[Chat/RAG]
    H --> I[AI model API]
    A --> J[Transactional email]
    J --> K[Email subprocessor]
    A --> L[Restore into test project]
    A --> M[CDN response]
~~~

### 48.5. Step 3: Confirm Facts and Handle Unknowns

- EO-01: inspect backup policies, snapshot object inventories, key policies, and regions; never rely on bucket names.
- EO-02: test crashes with synthetic data; check field paths at producer and vendor test workspace.
- EO-03: compare live event contracts against purpose, sampling, retention.
- EO-04: inspect prompts/context in tests; query vendor logs/training/locations.
- EO-05: review export audits, authorized managed endpoints; never assume all files persist.
- EO-06: test two synthetic tenants, cache headers/keys, and provider-confirmed storage sites.
- EO-07: update subprocessor and authorization/change workflows.
- EO-08: review restore cases, scopes, cleanups, and access rights.
- EO-09: check rights adapters/backup reconciliation.
- EO-10: review support roles, JIT, audits, origins, and downloads.

### 48.6. Step 4: Select Remediation Actions

**EO-01:** Stop new copies in B if appropriate and safe, conduct legal/contract reviews, relocate or dispose of old snapshots while preserving valid recovery.

**EO-02:** Cut raw request-body logging at source, assess data already sent to vendor/logs/backups, handle per conditions, and test new crashes.

**EO-03:** Restrict event schemas, frequency, identifiers, and warehouse permissions; avoid broad clickstreams just because they exist.

**EO-04:** Authorize pre-retrieval, minimize context, inspect model provider terms, retention, and training purposes.

**EO-05:** Restrict export permissions, use secure portals, field/row projections, TTLs, and proper endpoint management.

**EO-06:** Configure response caching, subject/tenant isolation, and risk-based purges; never public-cache profiles.

**EO-07:** Coordinate vendor legal/privacy notices/authorizations per applicable model pre-change.

**EO-08:** Avoid unneeded production clones, isolate restores, set TTLs, and test deletion states.

**EO-09:** Expand data copy graphs and process rights, tracking **requested/verified** states separately.

**EO-10:** Move admin support to JIT/case-scoped access, audit logs, and separate access from persisted copies.

### 48.7. Go/No-Go

Never let new flows handle personal data if **mandatory recipient/transfer conditions remain unmet**, or controls leak sensitive data outside contracts uncontrolledly. Yet never blindly “delete all backups” without recovery options and obligation reviews. Decisions require **owners, evidence, impacts, rights, and remediation plans**.

### 48.8. Remediation Verification Criteria

1. Zero new snapshots outside unapproved regions in checked tests/configs.
2. Legacy snapshots inventoried and handled per decisions.
3. Error tracker receives zero out-of-contract sensitive data across tested paths.
4. Warehouse/AI receive zero out-of-scope fields or subjects.
5. File exports and CDNs enforce suitable authorization/retention.
6. Subprocessor changes coordinated per conditions.
7. Restores do not illegally resurrect data requiring deletion/restriction.
8. Monitoring maintains coverage maps and alerts.
9. Data subjects can be supported under law across relevant copies.
10. Unverified parts clearly recorded with assigned owners.

## 49. Sub-Case: Employee Downloads Copy While Traveling

An employee authorized to view learner rosters for a task downloaded the entire CSV onto a laptop while working from another country.

### 49.1. What to Investigate

- Did the employee hold **bulk export** rights or view-only rights?
- Which fields, learners, and tenants did the CSV hold?
- Is the device managed/encrypted?
- Did the file enter synced folders or get shared onward?
- Is there a durable copy elsewhere or only transient?
- Was exporting strictly needed for the task?
- Did it breach contractual/internal boundaries or statutory conditions?
- Are containment, incident handling, or notifications needed?
- Was the copy properly deleted/restricted with evidence?
- Which controls must be fixed to prevent recurrence?

### 49.2. Never Conclude Solely from Login IP

IP signals access location, never proving files remain stored there. Conclude accurately from **download events, endpoint status, account governance, audits, and valid inquiries**.

### 49.3. Reduce Download Needs

Let staff check needed statuses inside **scoped portals with session expiry, JIT, and disabled arbitrary exports**, or use aggregated reports omitting full personal profiles.

## 50. Sub-Case: AI Provider Changes Prompt Log Storage Region

A model provider announces prompt logs will move to a new service stored in another region. The app team thinks “there is no personal data in prompts” because emails are omitted.

### 50.1. Facts to Check

- Do prompts contain free text, private docs, IDs, names, or personal context?
- Do embeddings and inferred results link to subjects?
- Is the new recipient a processor/subprocessor or another role?
- What are the regions of requests, logs, backups, and support?
- Within what scope does previously sent data remain?
- Do training and retention settings change?
- Must contracts, notices, transfer assessments, and rights update?
- Can **prompt logging be disabled**, or domestic/lower-data options used?
- Can rollout be delayed for tenants lacking met conditions?

### 50.2. Do Not Only Strip Emails from Prompts

Free text like **“I’m studying in support class for medical condition X”** can be sensitive data even without explicit IDs. Inspect contents, account linkage, and necessity.

## 51. Copy-Tracking Program Implementation Checklist

### A. Scope and Legal

- [ ] Data/subject/tenant/purpose defined per data product.
- [ ] Lists of storage regions, recipients, remote access, and conditions exist per flow.
- [ ] Approved technical scope distinguished from legal transfer scope.
- [ ] Controller/processor/subprocessor role assessments exist.
- [ ] Relevant transfer conditions reviewed under current law.
- [ ] Data minimization and legal/contract reviews tied to changes.
- [ ] PIA/DPIA/TIA conducted where conditions apply.
- [ ] Transparency and subject rights responsibilities within scope.

### B. Discovery and Inventory

- [ ] Data products have owners and data classifications.
- [ ] Copy graphs map parent–child lineage.
- [ ] Primaries, replicas, backups/snapshots, and PITR included.
- [ ] Object versions, queues, dead-letters, and caches included.
- [ ] Logs, metrics, traces, and crash reports included.
- [ ] CDNs, browser/mobile caches included where relevant.
- [ ] Exports, local files, and BI/warehouses included.
- [ ] AI prompts, outputs, embeddings, feature stores included.
- [ ] Vendors/subprocessors and their attested copies included.
- [ ] Storage, processing, support/remote access, and key custody locations tracked.
- [ ] Statuses marked observed/attested/inferred/unknown.
- [ ] Scan coverage, owners, and last verified recorded.

### C. Prevention and Monitoring

- [ ] Region/replication guardrails linked to data.
- [ ] Egress allowlists carry purpose and recipient scope.
- [ ] Field/row-level contracts enforced pre-sharing.
- [ ] New SDKs/vendors/subprocessors/locations trigger review.
- [ ] Network, queue, restore, and vendor ingress scoped tests exist.
- [ ] Policy-as-code and CI/CD release gates in place.
- [ ] Runtime cloud/data/egress reconciliation does not fail-open.
- [ ] Alerts carry severity/owner/triage flows.
- [ ] Monitoring does not duplicate raw PII out of purpose.
- [ ] Access controls/JIT, security audits, and SoD where needed.

### D. Lifecycle, Rights, and Incidents

- [ ] Every copy class has retention/TTL and access rights.
- [ ] Vendor return/deletion and backup/restore plans exist.
- [ ] DSAR source-to-copy mappings match law.
- [ ] Deletion/restriction reconciliation runs on restores.
- [ ] Requested/executed/verified states separated.
- [ ] Incident triage separates copy drift from breaches.
- [ ] Containment avoids recklessly destroying evidence or DR.
- [ ] Remediation covers legacy copies, child copies, and recipients.
- [ ] Bounded exceptions have owners/expiry, never breaching law.
- [ ] Closure evidence explicitly states unknowns/limitations.

## 52. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| “Primary DB is in region A so all data stays in A.” | Snapshots, logs, warehouses, CDNs, and vendors may reside elsewhere. |
| “No CSV exports means zero cross-border copies.” | Replication, APIs, SaaS, remote access, and AI still need review. |
| “Connecting to a foreign IP definitely stores data there.” | Network routes/IPs do not prove durable storage. |
| “Remote access always creates a foreign backup.” | Access/availability and physical copies are two separate observations. |
| “No files seen abroad means none exist.” | Coverage may lack; mark `UNKNOWN` instead of `PASS`. |
| “Encrypted data needs no inventory or transfer review.” | Ciphertexts, key custody, and processing still require evaluation. |
| “Hashed IDs are anonymous data.” | Stable hashes remain linkable/re-identifiable. |
| “Aggregates never contain personal data.” | Small groups or auxiliary info can infer individuals. |
| “A SOC 2 vendor needs no backup location check.” | Certifications have scopes, never replacing data flows and rights. |
| “Only check cloud region dropdowns.” | Support, backups, subprocessors, and service-specific behaviors exist. |
| “No browser requests means no transfers.” | Server-to-server and background queues still process. |
| “HTTP error means recipient definitely never saw payload.” | Proxies/collectors may have already ingested and logged. |
| “Disabling replication deletes all old snapshots.” | Must inventory and dispose of already-created copies. |
| “Deleting primary DB erases all copies.” | Backups, caches, indexes, vendors, and exports keep separate lifecycles. |
| “Backup restores do not engage deletion rights.” | Can reintroduce deleted/restricted data into service. |
| “Having SCCs skips transfer impact, data, or safeguard checks.” | Must evaluate mechanisms and context where applicable. |
| “GDPR Chapter V is a universal rule for all countries.” | Every legal system has distinct conditions. |
| “Allowlist policy exists yet admins can still copy—still safe.” | Runtime enforcement and policy-editing rights must be checked. |
| “Every out-of-policy copy = breach to notify everyone immediately.” | Must assess events, impacts, and statutory thresholds. |
| “No hackers means out-of-scope copies are harmless.” | Wrong purposes, recipients, and access still cause harm. |
| “Test environment copies are always synthetic.” | May be production clones/dumps. |
| “Data without emails isn’t personal.” | URLs, IDs, courses, behaviors, and inferences remain person-related. |
| “A deletion ticket exists so data is deleted.” | Requested, executed, and verified differ. |
| “One DPO sign-off covers all new regions/vendors.” | Reassessment triggers needed upon changes and per roles. |
| “Lowest copy count KPI is always best.” | Valid backup/DR may require multiple copies. |
| “Copy all raw requests to SIEM to detect excess data.” | Monitoring must stay bounded without creating new PII copies. |
| “Subprocessor list pages always reflect live configs.” | Reconcile contracts, vendor assurances, and actual paths. |
| “One vendor token across all tenants is convenient and fine.” | Check scope, least privilege, and cross-tenant risks. |
| “Data in country A, engineer in B only views—no assessment needed.” | Remote access requires classification under laws, permissions, and risks. |
| “Having a copy graph means we’re done.” | Graphs must reconcile with reality, ownership, retention, and tests. |

## 53. Self-Check Questions

**Q1.** Database is in an approved region yet snapshots sit in another region. Is data solely in the primary region?

**Hint:** No. Inventories must cover snapshots and their storage conditions.

**Q2.** An employee abroad accesses a portal with zero signs of downloading. Can you state a file copy was created abroad?

**Hint:** No. Separate remote access/availability from persisted copies, while assessing relevant obligations.

**Q3.** A cloud scan lacks permissions on one account, finding 0 copies. Can you report PASS?

**Hint:** No. Mark `UNKNOWN/COVERAGE_GAP`.

**Q4.** Why must an encrypted backup still be managed?

**Hint:** It has location, owner, key custody, retention, restore capability, and potential transfer/processing duties.

**Q5.** Vendor copies hold only `hashed_email` and `device_id`. Can it be deemed certainly anonymous?

**Hint:** No. Linkable via IDs, dictionaries, or auxiliary data.

**Q6.** Fixing configuration to stop new snapshots in B—is that enough to close the finding?

**Hint:** Not if old snapshots remain; handle and verify.

**Q7.** Why does data lineage matter for DSARs?

**Hint:** Reveals where descendants/copies form to scope relevant sources under rights and conditions.

**Q8.** When restoring a snapshot predating an account deletion, what is required?

**Hint:** Deletion/restriction state reconciliation before serving data again.

**Q9.** IP geolocation shows a recipient in country C. Does that prove storage at rest in C?

**Hint:** Not yet. Require vendor/service/config evidence.

**Q10.** Data moves from EEA to a processor in a third country—what mechanisms might apply?

**Hint:** Assess GDPR Chapter V conditions like appropriate adequacy/safeguards; never conclude from geography alone.

**Q11.** Why does Country A’s international transfer law not replace Country B’s?

**Hint:** Each law carries distinct scopes, definitions, conditions, and obligations.

**Q12.** Error tracker stripped `health_note` from the dashboard, yet a proxy logged raw requests earlier. Are there zero excess copies?

**Hint:** Not yet. Inspect ingress points, proxy logs, and downstream copies.

**Q13.** Vendor adds a backup subprocessor while keeping the exact hostname. Does it need review?

**Hint:** Potentially yes. Legal entities, data flows, locations, and authorizations/contracts may shift despite identical hostnames.

**Q14.** A snapshot holding children’s info becomes public-read. What drives triage priority?

**Hint:** Sensitivity, subject count, permissions, potential access, duration, harms, containment capability, and duties.

**Q15.** Monitoring detects 10 new copies, all approved for DR. Does the rising metric signify a privacy failure?

**Hint:** No; assess necessity, protections, locations, retention, and rights.

**Q16.** Does an AI vector index belong in a copy map even without emails?

**Hint:** Potentially yes, if embeddings/metadata relate to or infer individuals.

**Q17.** Why can hostname-only egress blocks fall short?

**Hint:** One vendor may have multiple purposes, endpoints/fields, and tenant scopes.

**Q18.** Vendor confirmed a deletion as “acknowledged.” Is it verified?

**Hint:** No. Distinguish processing state from execution proof.

**Q19.** Upon discovering a copy in an out-of-policy region without confirming personal data yet, can you declare a statutory breach immediately?

**Hint:** No. Verify data, activities, recipients, mechanisms, and laws.

**Q20.** Why examine employee laptops, CDNs, and file exports in a cross-border transfers chapter?

**Hint:** Those paths create copies or accessibility outside approved cloud boundaries even without formal ETL.

## 54. Capstone Exercise: Building CopyWatch for the GlobalLearn Platform

**Hypothetical Context:** **GlobalLearn** is a multi-tenant online learning platform. Data includes learner profiles, emails, progress, submissions, grades, accessibility support notes, chats, and AI interactions. Some controllers/customers have contractual rules on storage locations and recipients. The platform uses:

1. Primary database in **region A**.
2. Optional cross-region read replicas.
3. Backup vaults and disaster recovery services.
4. Cloud object storage for submitted documents.
5. CDN and web/mobile offline caches.
6. Queues, dead-letters, and streaming analytics.
7. Warehouse/BI with scheduled CSV reports.
8. Email/SMS processors and subprocessors.
9. APM/error tracker SaaS.
10. AI model provider and vector store.
11. Support portal, remote access, and contractors.
12. CI/testing infra where snapshots are occasionally restored.
13. Staff endpoints and collaboration drives.
14. DSAR, retention, and incident orchestration.

### Suspicious Current State

- Cloud inventory reveals a backup vault in region B, while policy specifies region A only for learner records.
- A staffer took a DB dump for debugging and saved it to a personal drive.
- Error tracker captures request bodies containing free text.
- A delayed queue replays analytics events to the warehouse after user choices changed.
- AI provider keeps prompt logs under unreviewed defaults.
- CDN caches profile responses under tenant-agnostic keys.
- Email vendor added a subprocessor and changed support locations.
- Warehouse copies picked up a new field after a schema update.
- DSARs delete only from the primary database.
- A test restore spun up a production clone in a shared project.
- Security has only a network egress dashboard, lacking snapshot inventories.
- Privacy has only a vendor DPA list, lacking lineage/copy IDs.
- Customers have differing scopes yet software enforces one global region allowlist.

### Tasks

1. **Define “out-of-scope”** by purpose, fields, subjects, tenants, recipients, locations, retention, actions, and legal/contract conditions.
2. **Distinguish transfer/access/copy:** List flows showing access only, physical copies, and insufficient evidence.
3. **Define data products:** At least profiles, progress, support, analytics, and AI.
4. **Draw copy graph:** Include sources, replicas, snapshots, logs, queues, BI, model providers, vendors, and local exports.
5. **Create inventory:** At least 15 copy groups with owners, locations, data classes, lineage, confidence, retention, and status.
6. **Legal classification:** Explain why data residency policies and statutory international transfers are not identical.
7. **Review recipients:** Separate controller/processor/subprocessor and locations/access in each flow.
8. **Pick discovery signals:** Cloud APIs, IaC, DB catalogs, egress, field-level tests, vendor assurances, endpoints, and IAM logs.
9. **Design confidence labels:** observed, attested, inferred, unknown; handling false positives/negatives.
10. **Guardrails:** Write policies blocking new out-of-scope cross-region replicas/copy jobs.
11. **Per-tenant scopes:** Controller A may allow regions different from Controller B; avoid global approvals.
12. **Field minimization:** For email/APM/AI, specify allowed vs. forbidden schemas.
13. **Lineage tracing:** When logs capture `health_note`, trace vendors and potential downstream copies.
14. **Backup lifecycle:** Define retention, versioning, key custody, and recovery capabilities.
15. **Restore drill:** Prove deletions/restrictions reapply before opening systems from old snapshots.
16. **DSAR:** Build a case tracking per-source requested/executed/verified states and exceptions if any.
17. **Change review:** Design triggers when vendors/subprocessors/regions/SDKs/AI shift.
18. **CI/CD:** Build gates matching configs against approved location/recipient/field contracts.
19. **Monitoring:** Pick at least ten metrics capturing risk and coverage.
20. **Incident triage:** Handle a public snapshot and a PII-bearing vendor log by differing impact tiers.
21. **Data subject impacts:** State at least five concrete harm scenarios.
22. **Legal assessment:** Sketch TIA/PIA/DPIA flows where triggered, avoiding imposing one universal mechanism.
23. **RACI:** Assign cloud, engineering, data owners, vendor owners, privacy/legal, and security.
24. **Testing:** Write at least 20 cases including unknown scanner coverage, stale queues, CDNs, SDKs, backups, and vendors.
25. **Evidence:** Propose reports with policy versions, resource IDs, synthetic data, scopes, limitations, owners, and closure.
26. **Go/no-go:** Specify conditions blocking deployment or requiring halting flows.
27. **Exit plan:** When replacing email/AI vendors, how to revoke service tokens and handle legacy copies?
28. **Reflection:** Why does minimizing data at source cut copy proliferation and governance burdens?

### Suggested Deliverables

- **A copy graph** in Mermaid spanning copying tiers.
- **An approved scope YAML** with version, owner, and conditions.
- **A data copy register** with at least 15 illustrative rows.
- **An approved/expected/observed table** for ten scenarios.
- **A risk register** scored by human impact.
- **A CI/CD checklist** and tests with synthetic accounts.
- **A DSAR/deletion reconciliation template** across backups/vendors.
- **An incident response playbook** and legacy snapshot handling plan.
- **A coverage gaps table** with accountable owners.
- **A Go/No-go decision** substantiated by evidence and scope.

### Passing Criteria

Work must specify **which copies are verified, which are inferred, which data subjects may be affected, where copies originated, which recipients, locations, purposes, retention, and when rights or incidents trigger action**. Never conclude “zero data abroad” solely from primary database region, never equate remote access with persisted copies, and never treat a DPA/SCC/encryption setting as full assurance. Solutions must prioritize **not copying or minimizing data at source**, detecting drift, and verifying remediation of existing copies.

## 55. Remember

**Tracking out-of-scope copies** connects **data discovery, data lineage, privacy scope, transfer assessments, access governance, and data lifecycles**. To govern cross-border data, first know **which data instances currently exist and can emerge** across databases, replicas, backups, caches, queues, logs, exports, clouds, AI, and vendors/subprocessors.

Define **approved scope** across multiple dimensions: purpose, data categories, subjects/tenants, recipients, storage/processing/access locations, actions, durations, and legal/contract conditions. Reconcile **approved–expected–observed**; clearly mark evidence **observed, attested, inferred, or unknown**; inspect both direct and indirect paths. **Never assume every foreign access creates a stored copy, nor that lacking file exports means zero data transfers.**

When discovering out-of-scope copies, **verify, promptly reduce risks, assess legality and impacts, handle both legacy and descendant copies, test restores/DSARs, update policies, and monitor recurrence**. Never substitute a “delete” click, a contract, or a green dashboard for real evidence.

**The goal is not promising data stays “only in one place,” but being able to prove personal data is stored, transferred, accessed, and copied within permitted, necessary, and accountable boundaries — even as infrastructure, providers, or subject rights evolve.**
