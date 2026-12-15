# Primary Data Stores and Copies

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between a **primary data store**, **operational replicas**, **backups**, **cached data**, and copies in analytics systems or partners.
2. Map personal data across data stores, including where copies originate, custodians, purposes, access scope, and lifespans.
3. Identify privacy risks when data is replicated, extracted, synced, restored, or shared across environments.
4. Design processes to retain, rectify, delete, or reduce identifiability while accounting for sync lag, backups, logs, indexes, and external systems.
5. Apply **Privacy by Design**, sharing governance, transparency, data subject rights, and privacy impact assessment to storage architecture.

> **Key takeaway:** Deleting a record in the primary database does not necessarily remove information about an individual from the entire system. To govern privacy across the data lifecycle, an organization needs to know **where data lives, how it is copied, who can use it, how long it exists, and what happens when source data changes or is deleted**.

## 2. Why distinguish primary stores from copies?

In a simple application, a development team might imagine customer data lives only in the `users` table. Yet a single signup activity can send the same email or phone number to many places:

- The account-processing database.
- Read-only replicas serving queries.
- Application and delivery-platform caches.
- Access logs, error logs, and monitoring tools.
- Statistical warehouses or behavioral analytics tools.
- Backups and snapshots for incident recovery.
- CSV files exported by staff for operational tasks.
- Email/SMS providers, customer support systems, or partners performing related functions.

**One individual, many storage locations:** Even though these locations stem from the same user action, they can differ in technology, access permissions, purpose, and retention duration. Some copies serve availability and recovery; some exist due to business requirements; some form unexpectedly through logging configs or ad-hoc extractions.

Therefore, **data discovery and mapping** must go beyond listing database names. System dependencies and paths generating copies must also be identified.

## 3. Core Concepts

### 3.1. Primary data store

A **primary data store** is where an application or business process primarily reads, writes, and manages the current state of a type of information. For example: the account service manages account tables, the order service manages order statuses, and the learning management system manages assignment results.

In multi-service architectures, **there is not necessarily one primary store for all personal data**. The same individual may have an account profile in service A, payment data in service B, and support content in service C; each information type has its own accountable system.

The term **source of truth** or **system of record** usually denotes the system trusted to hold the authoritative value for a data type. However:

- The place holding **primary write authority** right now is not necessarily where the value originally originated.
- An organization may use one database as the authoritative source for account email, while using another system as the authoritative source for transactions.
- Copies, summary tables, and reports can act as **inputs to downstream processes** without becoming the authoritative source for all information.
- In a database cluster, which server holds primary-write role can shift during failover; distinguish **technical role** from **business data ownership**.

### 3.2. Data copy / replica

A **copy** is data replicated or extracted from a source that may still allow identifying the same individual. Copies can be full, partial, point-in-time, transformed, or stripped of some direct identifiers.

For instance, an analytics table containing only `student_id` and `lesson_progress` can still be a copy involving personal data if `student_id` links back to a learner profile.

There are two distinct questions:

1. **Operational:** Was the copy created to speed up queries, survive outages, run analytics, integrate, or retain under an obligation?
2. **Privacy:** Does the copy have an appropriate purpose, processing basis, data scope, authorized users, and lifespan?

Having a valid operational reason for a copy does not automatically resolve the second question.

### 3.3. Backups are not synonymous with query replicas

A **read / high-availability replica** is typically updated continuously or near-real-time to serve queries and support failover. It can quickly propagate both write errors and deletions from the source.

A **backup** is typically an independent point-in-time store or sequence of saves for recovering data/systems after failures, corruption, or accidental deletion. Backups may carry immutability policies, restricted access, and lifecycles separate from operational databases.

> **Remember:** Replicas keep systems running and scale reads; backups let you return to a recoverable state. **Replicas do not automatically replace backups**, and backups are not places where anyone may freely query personal data for analytics.

### 3.4. Derived data and indexes can create additional storage scope

Copies do not always mirror source structure:

- **Search indexes** store searchable fields and sometimes tokenized text content.
- **Materialized views** store precomputed query results.
- **Analytics warehouses** hold cleansed, joined, segmented, or reporting tables.
- **Vector indexes / embedding stores** may hold representations of text, speech, or images.
- **Event streams** and **dead-letter queues** may retain transaction payloads for asynchronous processing and error handling.
- **Caches** hold partial state to reduce latency; data can still be regenerated from the source.

Even without personal names, these artifacts may still relate to individuals or be linked back. When mapping data, explicitly record their relationship to the source and actual identifiability.

## 4. Types of Stores and Copies to Inventory

| Store / copy type | Common purpose | How copies form | Core privacy questions |
| --- | --- | --- | --- |
| **Operational database** | Store profiles, transactions, app state | Written by API/app | Which fields are needed, what is the authoritative source, how long retained? |
| **Read replica / standby** | Scale reads, availability | Replication from primary store | How are permissions, replication lag, deletion propagation, and failover handled? |
| **Snapshot / backup** | Incident recovery, point-in-time recovery | Backup schedule, snapshots, recovery logs | Who accesses, how encrypted, how long kept, how are deleted records handled on restore? |
| **Cache / CDN** | Accelerate responses | Caching read results, pages, objects | Is sensitive data cached unexpectedly? When does it expire and invalidate? |
| **Search index** | Fast profile/document search | Synced/extracted from source | Does it store private content or unsearched fields? |
| **Data warehouse / lake** | Reports, analytics, models | Batch ETL/ELT, streaming, file imports | Is personal data kept too long, joined out of purpose, or shared too broadly? |
| **Logs / monitoring** | Debugging, attack detection, auditing | Logged from apps, APIs, proxies, SDKs | Do they log emails, tokens, request bodies, IPs, or sensitive data? |
| **Queues / event streams** | Asynchronous system integration | Events, retries, error messages | Do payloads carry excess PII, and how are expiration and retries handled? |
| **Exports / reports** | Handoffs, reconciliation, support | CSV, Excel, PDF, manual extracts | Who downloads, where stored, to whom sent, and when deleted? |
| **Test environments** | Development and QA | Clones/snapshots from production | Is real data used? Can synthetic or dummy data be used instead? |
| **Vendor / partner stores** | Email/SMS, support, payments, fulfillment | APIs, syncs, imports/exports | What does the recipient use it for, where stored, how long kept, onward sharing? |
| **User / staff devices** | Offline use, internal tasks | App sync, downloads, documents | Is local data protected and wiped when device/account changes hands? |

The table above is a **checklist**, not an assumption that every organization deploys every type. Inventorying must be grounded in real systems, running configurations, and active business flows.

## 5. One Data Flow Has Many Copy Creation Points

Suppose a learning platform collects email for account management, lesson results to display progress, and a parent contact number to send notifications for appropriate purposes:

```mermaid
flowchart TD
    A["User submits data"] --> B["Registration and learning API"]
    B --> C["Primary operational store"]
    C --> D["Read replica"]
    C --> E["Backups / snapshots"]
    C --> F["Cache"]
    C --> G["Search index"]
    C --> H["Analytics pipeline"]
    H --> I["Reporting / derived data store"]
    B --> J["Logs / monitoring"]
    B --> K["Event queue"]
    K --> L["Notification provider"]
    C --> M["Support team / exported files"]
```

**Every edge in the diagram must carry meaning:** Which fields travel? When are they sent? Is transmission automated or manual? Who is the recipient? At the receiving point, is data stored further, transformed, or forwarded?

The diagram above only illustrates potential flows. For privacy governance, attach metadata on **processing points, owners, data types, purposes, accessors, safeguards, retention periods, and rights-request handling**.

### 5.1. Why not look only at infrastructure diagrams?

Infrastructure diagrams usually list server, cluster, bucket, and protocol names. They may omit business purposes or personal data details. Conversely, a processing activity inventory may say "use data for course notifications" without specifying copies in caches, queues, and logs.

At least three perspectives must be combined:

1. **Business:** Who decides processing purpose, data types, and recipients?
2. **Logical flow:** Which systems supply, receive, and transform data?
3. **Physical storage:** Databases, buckets, copies, logs, backups, processing regions, and current access permissions.

Mapping data does not mean collecting yet another copy containing all personal data. A **metadata catalog** can usually describe stores and fields without copying real values.

## 6. Distinguishing Logical and Physical Data Maps

### 6.1. Logical map

A logical map describes business relationships between information groups, such as:

- Account holds email and verification status.
- Learning service stores progress by learner ID.
- Notification service receives contact address and message content.
- Aggregate report receives completion counts by course.

A logical map helps answer **why data is processed**, yet does not show every technical copy.

### 6.2. Physical map

A physical map adds:

- System, database, table, bucket, index, topic, queue, or log store names.
- Environments: production, staging, development, disaster recovery.
- Actual storage/processing regions or zones per running configuration.
- Sync replicas, snapshots, backup schedules, exports, and recovery methods.
- Access permissions, service accounts, admin groups, and encryption schemes.
- Places where data is ingested by external vendors or downloaded to devices.

This map may contain sensitive architectural details. Control viewing permissions on the catalog appropriately; internal paths, access keys, or security configs need not be broadly exposed.

### 6.3. Linking the two maps

For example, the "account email" entry in the logical map should link to the `accounts.email` table, account search index, relevant log configs, database backups, and third-party email-sending flows. Thus, when a new purpose or deletion request arises, the organization can identify every place needing inspection rather than editing only one table.

## 7. Process for Discovering Primary Stores and Copies

### Step 1: Define scope and accountability

Define product, user groups, data categories, purposes, and business owner. For example, surveying "learner data in learning and notification features" is clearer than "all company data".

A store may be operated by infrastructure teams while the **party accountable for purpose and retention** is product or business operations. Identify both contacts.

### Step 2: List sources and ingestion flows

Discover data entering from forms, APIs, import files, SDKs, partner integrations, legacy systems, and inferred data. Record fields, reason for use, whether fields can identify a person, and whether an appropriate processing basis exists.

Do not look solely at data users actively type: **IPs, cookies, device IDs, error details, recipient addresses, and file attachment contents** may also appear outside forms.

### Step 3: Identify authoritative stores and replication points

From each business source, trace reads/writes, sync mechanisms, CDC (change data capture), events, ETL/ELT, backups, snapshots, caches, logs, and export workflows.

At this step, check **actual configurations and mechanisms** of inventory-authorized systems. For example, a service with application logging disabled may still log at the reverse proxy or observability service; inspecting a single config file does not prove the entire flow retains nothing.

### Step 4: Classify data at each destination

For each point:

- Does it contain personal data or data linkable to a person?
- Are there direct identifiers, sensitive data, children's data, location data, communication content, or inferred data?
- Does the copy hold the **full profile**, a field subset, statistics, or only metadata?
- Is the data an exact copy, transformed, pseudonymized, or assessed as anonymized?
- Can it join back to identity via a mapping table or auxiliary data?

Do not label something "anonymous" merely because a table dropped the `name` column or is encrypted.

### Step 5: Record authorized accessors and recipients

Distinguish infrastructure operators, content accessors, data exporters, and third-party recipients. An analyst may need only aggregate charts, while a sync service account needs access to a restricted field set.

Review broad permissions such as full-table queries, bucket downloads, snapshot copying, or backup access. **Backups containing real personal data still require access control**, even if unused in daily work.

### Step 6: Attach retention limits and deletion mechanisms

For each store and copy, determine:

- Storage purpose and duration or expiration condition.
- Automated or manual mechanism to delete, invalidate, refresh, aggregate, or reduce identifiability.
- Acceptable synchronization lag.
- What happens to the copy after a valid rectification, erasure, or restriction request.
- How backups and exports that cannot be edited record-by-record immediately are handled.
- How deleted data is prevented from unexpected restoration.

### Step 7: Verify with system owners and operational evidence

Self-declared maps easily miss legacy systems, long-lived exports, or overlooked service accounts. Reconcile against actual maintainers, application flows, and relevant configs.

Prioritize **metadata, schemas, config policies, and permissions**. Scanning real personal data values requires appropriate scope, access authorization, and controls; do not sweep raw data into discovery reports.

### Step 8: Update as systems change

The data map is a living operational document. Review upon feature launches, vendor changes, storage-region moves, new SDKs, new dashboards, verbose logging toggles, or backup-retention changes. Drawing a diagram once and leaving it untouched increases the risk of missed copies over time.

## 8. Store and Copy Inventory Template

A useful catalog record can include the following fields:

| Field | Field purpose | Illustrative example |
| --- | --- | --- |
| `asset_id` | Unique ID of the store or flow | `STORE-LEARNING-01` |
| Store name and type | Understand storage form | Operational database |
| Business owner | Accountable for processing purpose | Learning product team |
| Technical operator | Manages configuration and operations | Platform team |
| Environment and region | Identify storage/processing location | Production, region per actual config |
| Data categories | Inventory fields/information types | Learner ID, progress, email |
| Identifiability | Can it link to a person | Yes, via account ID |
| Purpose | Know why it exists | Display learning progress |
| Upstream sources and flows | Trace copy creation path | Learning API |
| Downstream destinations and flows | Trace further recipients | Read replica, reporting system |
| Access | Identify authorized users and services | Per granted roles |
| Safeguards | Technical risk controls | Encryption, access control, appropriate logging |
| Retention and retention basis | Avoid unbounded storage | Per applicable purpose and obligations |
| Edit/delete rules | Fulfill rights and lifecycle governance | Delete per workflow, sync downstream |
| Verification status | Know when info was verified | Verified, review date |
| External recipients | Manage sharing/partners | Notification service if any |

**Important point:** The inventory table is metadata about storage locations and flows. Never enter real names, ID numbers, or real personal information in example columns to "make it easy to understand". Publishing the catalog across teams may require redacting sensitive technical details.

### 8.1. Metadata structure example

```yaml
asset_id: STORE-LEARNING-01
asset_type: operational_database
data_domain: learning_progress
contains_personal_data: true
primary_business_owner: learning_product_team
processing_purpose: show_student_progress
upstream:
  - learning_api
downstream:
  - read_replica_learning
  - analytics_pipeline_aggregated
  - database_backup
retention_rule: see_approved_retention_policy
deletion_handling: propagate_to_dependent_stores
last_reviewed: 2026-11-30
```

This is a structural example, not a mandatory YAML format or proof that the system has implemented the stated measures. The content of `retention_rule` must point to an actual approved policy; accountable owners and controls must be verified.

## 9. Synchronization Lag: Why Fixing One Place Is Not Enough

In distributed systems, data may be replicated or transferred on a schedule. A change at the source may reach copies at different times.

| Mechanism | Typical situation | Considerations |
| --- | --- | --- |
| **Near-real-time sync** | Read replicas or database replication | Lag may exist; faulty writes or deletes can also propagate to replicas |
| **CDC / event stream** | Streaming changes from database to search/analytics | Events can arrive late, duplicate, or fail; updates/deletes must be handled |
| **Scheduled batch** | Nightly export to analytics warehouse | Analytics data can be stale between runs |
| **TTL-based cache** | 30-minute profile cache | Stale copy can persist until expiration if not invalidated early |
| **Snapshot / backup** | Point-in-time saved copy | Does not auto-change upon source edit/delete; requires lifecycle/restore process |
| **Manual export file** | CSV sent for reconciliation | Hard to track without recipient, storage location, and expiration date |
| **Partner system** | API sending notification recipient list | Recipient may hold its own copies; requires corresponding update/deletion duties |

**Example:** A user changes their phone number in the app. The primary database updates immediately, yet yesterday's SMS list sits in an exported file, the analytics warehouse has not synced, and a pending messaging job is queued. Without a change-handling process, messages could go to the old number.

### 9.1. Modeling update and deletion flows

```mermaid
flowchart TD
    A["Primary source receives valid edit / delete request"] --> B["Identify data and dependent copies"]
    B --> C["Update / delete per rules at source"]
    C --> D["Sync replicas, search, caches, pipelines"]
    D --> E["Track outcomes, retries, and async errors"]
    B --> F["Review snapshots, backups, exported files"]
    B --> G["Notify / coordinate with recipients when needed"]
    E --> H["Reconcile outcomes and record"]
    F --> H
    G --> H
```

The diagram illustrates governance, not an imposition that every store must delete at the exact same instant. For backups, retention obligations and recovery characteristics may require a distinct plan. What matters is clearly documenting **exceptions, limits, timeframes, and controls against reuse**.

### 9.2. Out-of-order updates and deletions

For example, analytics systems might receive `profile_updated` before `account_deleted`, or vice versa upon failure. Hence, design **idempotency**, proper versioning/change timestamps, retries, and reconciliation to prevent old records from being recreated.

Do not treat "deletion event emitted" as proof that all destinations finished deleting. Statuses or verification mechanisms commensurate with system risk are needed.

## 10. Backups, Snapshots, and Restoration: Special Considerations

### 10.1. Why selective deletion inside backups can be difficult

A backup may hold millions of records at a point in time, compressed, encrypted, or stored as interdependent delta chains. Modifying a single record across every restore point may be infeasible or break reliable recovery.

Thus, governance must be defined by applicable law, backup type, recovery purpose, and actual risk. Controls may include:

- Setting a **finite backup retention period** and policy-driven expiration.
- Restricting who can access backups and restore workflows.
- Encryption, key management, and protecting copies from unauthorized access.
- Prohibiting querying backups for marketing or analytics outside recovery purposes.
- Maintaining a ledger of changes/deletions to re-apply when restoring old data.
- Testing recovery procedures, including post-restore data scrubbing or updating.

Never claim "deleted from all copies" when backups still retain data within a defined lifecycle. Notices and procedures must reflect how the system operates.

### 10.2. Risk of deleted data reappearing after restore

Someone requests profile deletion; the system processes it in the primary store and cache. A month later an outage occurs, and operations restores data from a backup taken before deletion. Without reconciliation, the old profile can **reappear**.

Operational mitigation is managing a list or mechanism recording actions to re-apply after restore, enforcing a mandatory verification gate before serving users, and confirming downstream systems do not re-ingest handled data. That tracking mechanism may itself hold personal data, so it must be **minimized, protected, and time-bounded**.

### 10.3. Backup security is more than encryption

Consider who has permissions to take snapshots, copy across environments, download, decrypt, share links, or restore into new projects. An encrypted snapshot with overly broad access or sharing permissions still poses risk.

Enforce role-based permissions, exception approval workflows, periodic access reviews, and appropriate logging of administrative actions. Do not use real-data snapshots as default test datasets when synthetic or reasonably de-identified data can be used.

## 11. Caches, Logs, Search Indexes, and Exports: Easily Forgotten Copies

### 11.1. Caches

Caches can live in the application, Redis, browsers, proxies, or CDNs. Not saving a field into a new database does not mean it does not exist in cache.

For instance, a profile page containing email, phone number, or grades must not be accidentally cached publicly or shared across users. When users update/delete data, check TTL policies, invalidation, cache keys, and whether stale sources can regenerate the entry.

### 11.2. Operational logs

Logs serve security, debugging, and auditing; however, they can inadvertently capture personal data:

- URLs carrying email or phone numbers in query parameters.
- Full request/response bodies logged in debug mode.
- Auth tokens, cookies, session IDs.
- Error snapshots or messages containing learner names or counseling data.
- IPs, devices, and access-behavior sequences.

Determine which logs are needed for operational goals, **do not log unneeded sensitive fields**, apply masking where appropriate, enforce access control, and set expiration policies. A "log everything for easy debugging" approach often creates excess data, including data of children or vulnerable groups.

### 11.3. Search indexes and derived data

Search indexes can copy names, emails, profile content, or text snippets for fast search. Deleting the source table while forgetting the index can let search continue returning stale data. Review sync triggers, updates, deletions, and query permissions.

### 11.4. Exported files and personal devices

CSVs, spreadsheets, and PDFs rarely have automated expiration mechanisms like databases. Data may sit on staff laptops, synced folders, or email threads. Therefore, establish processes restricting exports, recording recipients, storage locations, purpose, and appropriate deletion deadlines.

Do not assume "internal-only" files fall outside privacy scope. Technically authorized access must still obey purpose and processing scope.

## 12. Limiting Copies Through Privacy by Design

**Privacy by Design** does not mean banning data replication when valid operational reasons exist. The focus is that **every copy exists for a clear purpose, holds only necessary information, is protected, and has a manageable lifecycle**.

### 12.1. Questions before creating a new copy

1. Is the copy necessary to achieve the feature or recovery requirement?
2. Are only certain fields, aggregate metrics, or a separated ID needed rather than a full copy?
3. Can the copy be generated on demand instead of persisted long-term?
4. Can statistics be queried at the source so only less-identifying outputs are transmitted?
5. Which groups are authorized to read or extract?
6. Are retention, refresh, and deletion limits configured from creation?
7. Will data be shared across countries, partners, or new purposes requiring separate review?
8. Who receives notices and holds accountability when the source is updated, deleted, or the purpose ends?

### 12.2. Design comparison examples

| Need | Approach prone to excess copies | Risk-reducing alternative |
| --- | --- | --- |
| Course completion rate reporting | Copy full learner table with name, email, and submissions | Send aggregate counts by course/term when sufficient for goal |
| Class schedule notifications | Export full learner and parent profiles to partner | Transfer only needed contact channel, message, and target recipient |
| Performance testing | Clone production with real profiles into dev | Use synthetic/dummy data or appropriate de-identification techniques |
| In-app name lookup | Build search index containing all private fields | Index only fields truly needed for search; enforce per-record permissions |
| Incident recovery | Keep unbounded snapshots across unmanaged places | Time-bounded backup schedule, access control, tested recovery |
| Error debugging | Log raw requests containing full profiles | Log needed metadata, mask/omit personal data not serving diagnostics |

### 12.3. Do not equate pseudonymization with anonymization

Replacing `email` with `student_id` in an analytics warehouse may prevent staff from seeing emails directly, yet if a mapping table or distinctive behavioral sequence exists, data can still link back to learners. Classify accurately and avoid claiming "anonymous" when only pseudonymization was performed.

## 13. Data Subject Rights When Multiple Copies Exist

Depending on applicable law, data subjects may have rights to be informed, access, rectify, erase, restrict or object to processing, withdraw consent, and other rights under specific conditions.

**A request is not merely a primary-database task.** You must know where the same data or derived data is processed and how requests are handled within applicable rights, obligations, and exceptions.

### 13.1. Example: user updates email

A user updates their verified email. Considerations:

- Update the authoritative source via an appropriate verification workflow.
- Update replicas, indexes, caches, and downstream systems needing the new email.
- Prevent queued notification jobs from sending to the old email after the change.
- Determine which data in logs or backups is retained for valid purposes and timeframes, rather than arbitrarily editing audit records.
- Identify which partners need updated info; limit notifications to appropriate scope.

### 13.2. Example: profile deletion request

After verifying the requester and processing basis, assess:

1. Which data falls within request scope and which has a valid retention basis/exception?
2. Which store is the authoritative source? Which dependent stores hold copies or derivatives?
3. Are deletion/suppression mechanisms available across search, cache, analytics, queues, exports, and partners?
4. Under what lifecycle are backups managed and is there a resurrection risk on restore?
5. What evidence shows the request was handled and which portions remain subject to valid exceptions or technical timeframes?
6. What content must be communicated to the user per applicable rules?

Never **indiscriminately delete every record** if legal retention obligations apply, data involves multiple individuals, or verification is needed. On the other hand, hiding an account in the UI cannot pass as evidence that data was deleted across all processing locations.

### 13.3. Coordination workflow

```mermaid
flowchart TD
    A["Intake and verify request"] --> B["Determine rights, scope, and exceptions"]
    B --> C["Consult data catalog and dependencies"]
    C --> D["Assign primary store owner"]
    C --> E["Assign replica / analytics / log / backup owners"]
    C --> F["Coordinate with external recipients when needed"]
    D --> G["Execute and verify per store type"]
    E --> G
    F --> G
    G --> H["Reconcile and respond per regulations"]
```

The goal is not forcing every request into a single operation. The goal is having **a map, accountable owners, and verifiable outcomes** across multiple systems.

## 14. Governing Sharing, Vendors, and Storage Transfers

When data is sent to email processors, analytics platforms, storage services, carriers, or other partners, the organization must know **whether the recipient creates additional copies in its systems or subprocessors**, for what purpose it uses them, and how long it retains them.

Points to examine:

- Field scope and necessity for the receiving service.
- Party roles and responsibilities per processing activity.
- Conditions on reuse, onward transfer, remote access, or subcontracting.
- Processing/storage regions and transfer requirements under applicable law.
- Access rights, security, backups, retention periods, and deletion/return processes.
- Coordination mechanisms when source data changes, incidents happen, or individual requests arise.

**Example:** A notification provider needs the recipient address and message content for each send; it does not automatically need full learning results, ID scans, or interaction history. Signing a confidentiality agreement is a governance step, yet does not prove every sent field is necessary.

## 15. Protecting Copies According to Risk Level

Protecting the primary store is insufficient if a full copy sits somewhere with broader access. Determine risk by **data type, scale, identifiability, storage location, and number of potential accessors**.

| Risk | Appropriate controls to consider |
| --- | --- |
| Unauthorized personal data reads | Role-based access control, strong authentication where appropriate, service account controls |
| Bulk queries or exports | Restrict export capabilities, monitor queries and snapshot creation permissions |
| Unprotected data in transit or at rest | Transit protection, encryption, and appropriate key management |
| Unmanaged shadow copies | Data catalog, integration approval workflows, export and storage inventories |
| Logs/queues carrying excessive data | Minimize payloads, mask info, configure retention limits and access permissions |
| Stale copies still serving after edit/delete | Downstream updates and reconciliation, TTLs, invalidation, appropriate retry mechanisms |
| Misused backups | Restrict permissions, retention policies, restore controls, and post-restore actions |
| Copies in test environments | Dummy, synthetic, or de-identified data; commensurate environment protection |
| Over-scoped partner sharing | Restrict fields, purposes, recipients, retention, and request-handling duties |

Some controls serve information security (**security**) and some serve privacy (**privacy**). For instance, encryption reduces unauthorized read risk, whereas deciding **not to transfer the full customer table** directly addresses over-collection and over-sharing. Both must work together.

## 16. When Is a Privacy Impact Assessment Needed?

Creating a technical replica for service availability carries a different risk profile from replicating complete customer profiles into an analytics warehouse, joining across systems, and sharing with third parties.

When a change increases **scale, identifiability, retention duration, accessor scope, or linkability**, consider conducting a Privacy Impact Assessment (PIA) or equivalent review under applicable policies and rules.

Ask:

1. Why create another store or copy? Is there an option processing less data?
2. What data types does the copy hold, and does it include children or high-impact information?
3. Does it create new linkages or inferred outputs for which source data was never previously used?
4. Who can read, link identities, export, or forward the copy?
5. Where is the copy stored, and which partners/subprocessors participate?
6. Are retention limits and deletion conditions clear? What happens if sync fails?
7. When source data is corrected or a rights request arrives, how are copies updated?
8. If a backup is restored, could it resurrect deleted data?
9. Can risk reduction be measured/verified and can post-deployment monitoring be assigned?

Specific obligations regarding **PIA/DPIA**, data transfers, security, retention durations, and individual rights depend on applicable law and actual processing activities. This lesson provides technical and governance review methods rather than dictating a universal statutory timeframe or threshold.

## 17. Practice Scenario: Learning Platform Discovers Multiple Copies

### 17.1. Context

An online learning platform supports registration, coursework, progress tracking, and notifications. The product team believes learner data sits only in the accounts database and lessons database. While preparing to support deletion requests, engineering also discovers:

- A **read replica** used by the admin dashboard.
- A **daily snapshot** retained per infrastructure backup schedule.
- A **search index** holding learner names and class info.
- A **warehouse** holding learner IDs, scores, and activity history.
- **Logs** containing URLs with user emails.
- Several **CSV files** previously sent to the analytics department.
- A **notification vendor** receiving emails and send schedules.

Data is protected in transit and databases have access controls, yet no complete map of copies exists.

### 17.2. Building the data matrix

| Storage location | Possible data present | Legitimate purpose to verify | Required actions |
| --- | --- | --- | --- |
| Accounts database | Email, status, account ID | Manage logins and contact | Identify authoritative source, purpose, permissions, retention |
| Lessons database | Learner ID, scores, progress | Deliver learning features | Identify dependent data and access rights |
| Read replica | Replicated database portion | Speed up dashboards, availability | Verify change sync, restrict read permissions |
| Snapshots / backups | Point-in-time saves | Incident recovery | Check lifecycle, permissions, and restore procedures |
| Search index | Name, class, profile ID | Search learners | Reduce fields, check search permissions and index deletion |
| Warehouse | Activity, scores, learner ID | Analyze learning quality | Check if reports can use aggregate data |
| Logs | URLs and access metadata | Debugging, security | Strip email from URLs/logs if unneeded; set retention |
| Manual CSV exports | Lists, learning metrics | Specific analytics tasks | Inventory locations, recipients, handling limits, delete after purpose ends |
| Notification partner | Email and message body | Deliver course-related info | Review transferred fields, retention terms, and deletion |

### 17.3. How does a deletion request traverse the system?

Suppose a learner submits a data deletion request through support. The workflow should not start by running whole-table deletes. First verify the requester and applicable rights/exceptions. Once scope is determined, the data catalog routes tasks to owners of accounts, lessons, search, analytics, exports, and vendors.

For replicas, proper deletion from the source may propagate via replication, yet must be verified. For caches and search, invalidation or separate handling may be required. For the warehouse, update both individual records and still-linked derived data. For backups, apply appropriate lifecycle policies and restore controls; avoid restoring handled data back into improper use.

The handling team must log **completion status, exceptions, pending tasks, and response content** per procedure. Deleting from the account UI is only one piece of the outcome.

### 17.4. Redesigning to limit unnecessary copies

1. Adjust the application to avoid putting emails into URLs and unnecessary logs.
2. Replace detailed exported reports with aggregate metrics where identities are unneeded.
3. Restrict indexed fields and search permissions by role.
4. Assign owners and expiration policies to exported files, analytics stores, and backups.
5. Define update/deletion flows from source to dependent systems with error monitoring.
6. Re-examine transparency notices and sharing terms with the notification provider.
7. Embed evaluation of new copies into feature release and partner integration workflows.

**Lesson from scenario:** Discovering data stores and copies does not end at finding files or tables. Results must help the organization **decide which data needs to exist, why, where, for how long, and how it is handled when conditions change**.

## 18. Operational Process and Accountability

| Role | Core responsibilities |
| --- | --- |
| **Business / product owner** | Decide purpose, needed data scope, retention limits, and value of copies |
| **Architect / engineer** | Describe source systems, sync mechanisms, caches, queues, indexes, storage/deletion, and reconciliation |
| **Data governance** | Maintain catalog, data classification, lineage maps, owners, and verification statuses |
| **Infrastructure / SRE** | Manage replication, backups, restores, environments, infra permissions, and availability |
| **Security** | Assess access, encryption, export capabilities, monitoring, and incident response |
| **Privacy / legal / compliance** | Review purposes, processing basis, transparency, subject rights, partners, and impact assessments |
| **Operations / support** | Intake, triage, and coordinate requests; log outcomes and respond appropriately |
| **Vendors / partners** | Process only within permitted scope, protect copies, and cooperate on changes, requests, and incidents |

An **end-to-end accountable owner** is needed for each multi-store request; handing tasks to teams individually without reconciling outcomes easily leaves missed copies behind.

### 18.1. Trackable metrics

Useful governance metrics:

- Percentage of stores and flows with verified owner, purpose, and retention limit.
- Number of copies missing expiration schedules or with unknown storage locations.
- Percentage of partner integrations inventoried.
- Number of failed downstream update/deletion tasks and time to remediation.
- Number of obsolete copies or exported files eliminated.
- Percentage of restore tests including a reconciliation step for data handled under rights requests.
- Frequency of catalog reviews when architecture or vendors change.

Use metrics at an operational/aggregate level when sufficient for the purpose; avoid building another individual-level tracking system just to report privacy governance effectiveness.

## 19. Store Inventory and Management Checklist

- [ ] **Primary business store** identified for each data type along with party accountable for processing purpose.
- [ ] Business system of record distinguished from database-level primary/standby roles.
- [ ] Relevant replicas, snapshots, backups, caches, search indexes, logs, queues, warehouses, and exports inventoried.
- [ ] Direct, indirect, sensitive, and derived personal data identified at each point.
- [ ] Sources and destinations recorded for each flow, including CDC, ETL/ELT, SDKs, APIs, and manual syncs.
- [ ] Clear purpose and appropriate processing basis exist for copies and contextual uses.
- [ ] Each storage location has an identified technical custodian and business owner.
- [ ] Read, write, export, snapshot-creation, and service-account permissions reviewed.
- [ ] Transit/storage protections and appropriate access restrictions designed.
- [ ] Update, expiration, or deletion mechanisms in caches, indexes, logs, queues, and warehouses understood.
- [ ] Backups have retention limits, restricted access, and restore procedures minimizing resurrection risk for deleted data.
- [ ] Exports and copies on devices, test environments, or partners have inventory and end-of-purpose handling.
- [ ] Dependent copies identifiable when data subjects request rectification, access, or deletion within applicable rights.
- [ ] Mechanisms exist to log and verify multi-location execution outcomes, including failed tasks.
- [ ] Options evaluated to reduce copies, drop unneeded fields, or share only aggregate statistics.
- [ ] Privacy impact assessed when adding stores, moving storage locations, increasing data combination, or expanding sharing.
- [ ] Catalog carries a review date and updates when products, systems, or recipients change.

## 20. Common Misconceptions

**"Our data only lives in the primary database."** Unlikely. Replication, logs, caches, backups, search, analytics, exports, and vendors may hold personal data or copies.

**"A read replica is a backup, so no separate backup mechanism is needed."** Architecturally wrong in common practice: replicas propagate faulty writes/accidental deletions and do not replace point-in-time recovery plans.

**"Deleted from the `users` table means deletion is done."** Insufficient. Dependent recipients, derivatives, caches, indexes, backups, exports, and partners must be reviewed within applicable obligations.

**"Customer IDs are not personal data because they contain no full names."** Wrong if IDs can look up identities or combine with other data to identify people.

**"Backups must be kept forever to be safe."** Not true as a general principle. Backup retention should rest on recovery needs, applicable obligations, and risk governance.

**"As long as copies are encrypted, we can keep them indefinitely."** Wrong. Encryption addresses part of security risk, not purpose limitation, minimization, and retention limits.

**"Logs are technical data so they have nothing to do with privacy."** Wrong. Logs can hold emails, IPs, tokens, device info, and content capable of identifying people.

**"Internal exports will be managed just like the database."** Cannot assume this. Downloaded files may sit on many devices or folders lacking automated deletion.

**"Having an infrastructure diagram means we have a privacy map."** Insufficient. Architecture must be paired with purposes, data categories, access permissions, retention, recipients, and individual-rights workflows.

**"Copying data into an analytics warehouse is risk-free because it is internal-only."** Wrong. Joining data, overly broad viewing permissions, or over-retention can still impact individuals without any cyberattack.

## 21. Self-Check Questions

1. Why must **system of record** be distinguished from the database server currently acting as primary?
2. Name at least six places personal data may exist outside the original business table.
3. How do replicas and backups differ in purpose and update mechanism? Why does having only a replica fail to guarantee recovery from accidental deletion?
4. The system deleted an email in the primary database yet search still returns the old profile. What control is missing?
5. An analytics store contains only `student_id` and assignment scores. Why cannot you declare the data anonymized?
6. Upon a valid deletion request, why must caches, queues, logs, exports, and partners also be reviewed?
7. An old backup is restored and resurrects deleted profiles. Which operational workflow prevents this?
8. Why include purpose, owner, and retention limits in the data catalog beyond table names and technical paths?
9. If a report only needs total learners completing a lesson, how can individual-level copies be reduced?
10. When integrating a notification provider, what questions must be asked about transferred data, copies, onward recipients, and retention?

**Answer hints:**

1. System of record is logical/business accountability for authoritative values; primary is a technical role that can shift on failover.
2. Read replicas, backups, snapshots, caches, search indexes, warehouses, queues, logs, exports, devices, or partner stores.
3. Replicas generally mirror source state so they can replicate errors/deletions; backups support point-in-time or recovery-chain restoration.
4. Missing deletion/update synchronization and verification of dependent indexes.
5. `student_id` can link back to accounts and scores are information about an individual.
6. They may still retain copies or derived info; requests must be handled per applicable scope and exceptions across the entire chain.
7. Expiration schedules, restore controls, and mechanisms to reconcile/re-apply valid edits and deletions post-restore.
8. To govern why a copy exists, who is accountable, when it expires, and how rights are handled.
9. Aggregate at source and transfer only needed counts; check disclosure risk from very small groups.
10. Minimal fields, purpose, storage region, authorized users, subprocessors, retention limits, and coordination on edits/deletions/incidents.

## 22. Takeaways

- **Primary stores** hold authoritative business state; **copies** come in many forms serving reads, recovery, analytics, search, logs, or integrations. Understand the role and accountability of each type.
- **A copy can still be personal data** even if encrypted, pseudonymized, stripped of names, or holding only part of a profile.
- **Data maps** must connect processing purposes with logical flows and physical storage: source → copy → derived data → recipients → lifecycle.
- **Privacy by Design** prioritizes avoiding unnecessary copies, transferring minimal fields, restricting accessors, and embedding retention/deletion from design time.
- **Data subject rights and retention policies** must be examined across the full dependency chain—paying special attention to sync lag, backups, caches, logs, exports, and partners.
- A well-governed data store can answer: **"Where is this data, why is it there, who may use it, until when, and what happens when the source changes or an individual exercises rights?"**
