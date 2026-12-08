# Data Classification and Storage Location Selection

> **Chapter:** Data and Secrets Protection  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Building, deploying, and operating applications on Alibaba Cloud, from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, monitoring, security, and cost control.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify **data assets** and assign **sensitivity levels** based on the impact of unauthorized access, alteration, loss, or disclosure.
2. Separate three decisions: **what type the data is**, **which service stores it**, and **which region/AZ holds it**.
3. Select OSS, ApsaraDB RDS/PolarDB, NAS, Tablestore, ECS disks, and specialized services according to access patterns, consistency, and data lifecycle.
4. Evaluate storage locations against **legal requirements, user proximity, application networking, recoverability, feature limits, cost, and cross-border data transfer risks**.
5. Design protection layers using **RAM, VPC, encryption, KMS, backups, logging, retention, and deletion** matched to sensitivity levels.
6. Practice classifying an online store system, building a **data inventory/data flow**, and justifying storage decisions before provisioning resources.

**Running scenario:** An e-commerce application runs Spring Boot on ECS/ACK, using ALB, ApsaraDB RDS for orders, OSS for images and attachments, Simple Log Service (SLS) for logs, and KMS for key management. Most buyers are in Vietnam, yet one cannot assume every dataset is allowed in any region based solely on customer location. Architects must know where each dataset resides, who can read it, and what happens during backups or cross-region transfers.

## 2. Three Decisions That Must Be Separated

**Data classification** answers: how critical is this data, who may use it, and what controls are required?

**Storage medium selection (service/type)** answers: is the data relational, object, shared file, cache, or log; what latency, queries, transactions, capacity, and recovery times does the app need?

**Geographic and availability placement (region/AZ)** answers: where is the data physically hosted, where can it be replicated, where do apps and users connect from, and what legal constraints restrict transfer/storage?

Never use a single sentence like "sensitive data should go on OSS Archive in Singapore" as a complete conclusion. **Sensitivity** governs access control and safeguards; **Archive** governs access frequency and retrieval latency; **Singapore** is a geographic and jurisdictional placement decision.

~~~mermaid
flowchart TD
    A["Identify data and owner"] --> B["Classify: confidentiality, integrity, availability"]
    B --> C["Define requirements: transactions, read/write, RPO/RTO, retention"]
    C --> D["Select storage type: RDS / OSS / NAS / Tablestore / ..."]
    D --> E["Select region, AZ, and network path"]
    E --> F["Design IAM, encryption, backup, logging, and deletion"]
    F --> G["Verify & document"]
    G --> H["Review periodically as data or products evolve"]
~~~

One product can hold multiple data types with **different permissions and lifecycles**; not everything belongs in the same bucket or storage class.

## 3. Building a Data Inventory Before Implementation

A **data inventory** is the minimum catalog to avoid overlooking copies and leak paths. For every dataset, record:

| Attribute | What to Record |
| --- | --- |
| **Asset / dataset ID** | Stable name such as `orders-db`, `customer-uploads`, or `prod-app-logs` |
| **Business owner** | Group deciding processing purposes and access rights |
| **Technical custodian** | Team operating platform, database, storage, or application |
| **Purpose & legal basis** | Usage purpose and legal basis under applicable regulations |
| **Data subjects / source** | Customers, employees, partners; user-entered or ingested elsewhere |
| **Fields / format** | Field names, JSON, SQL, PDF, images, logs, or event payloads |
| **Sensitivity** | Public, Internal, Confidential, Restricted per internal policy |
| **Read/write pattern** | QPS, object sizes, transactions, real-time vs. rare reads |
| **Primary location** | Alibaba Cloud account, region, service, bucket/instance/table |
| **Derived copies** | Snapshots, backups, replicas, exports, ETL pipelines, logs, caches |
| **Retention & deletion** | Retention period, mandatory holds, subject deletion rights |
| **Recovery** | Acceptable data loss (RPO) and recovery time objective (RTO) |
| **Access & encryption** | Authorized principals, encryption method, keys, and key custodians |
| **Cross-border flows** | Source/destination locations, rationale, approvals, and transferred scope |

**Inventory scope must include secondary data.** Error screenshots, CSV exports sent to customer support, SQL slow queries, logs containing emails, test copies, ticket attachments, analytics tables, and backups can carry the same sensitive data as the source system.

## 4. Building a Data Classification Scale

No single four-tier scale applies universally by default across every enterprise. The table below is an **organization-defined training model**; if another statutory framework, contract, or internal standard applies, map to it accordingly.

| Suggested Tier | Store Example | Impact If Exposed / Altered / Lost | Typical Controls |
| --- | --- | --- | --- |
| **Public** | Product descriptions, approved marketing images, published store policies | Low confidentiality impact; still requires protection against tampering | Release approval workflow, CDN/cache, write controls, sensible backups |
| **Internal** | Operational runbooks, system reports stripped of customer data, aggregated stats | Impacts operations or internal activities | Authorized employees only, access logs, environment separation |
| **Confidential** | Customer emails/phones, shipping addresses, contracts, detailed revenue reports | Privacy, financial, or legal impact | Least privilege, encryption, private networking, retention, auditing, masking |
| **Restricted** | API keys, private keys, long-lived tokens, authentication data, payment secrets, or specially regulated data | Can enable account takeover, fraud, or severe harm | Secret manager/KMS, dedicated roles, export restrictions, rotation, logging/auditing, access approval |

**Two common misconceptions:**

- **Public does not mean anyone can modify it.** Reading product images may be public, yet bucket write permissions must remain restricted.
- **"Data without person names" is not automatically anonymous.** Device IDs, IP addresses, location data, field combinations, or embeddings can enable re-identification. Evaluate context and re-identification risk.

### 4.1. Classifying Across Confidentiality, Integrity, and Availability

Evaluate each dataset along three dimensions:

| Dimension | Question | Example |
| --- | --- | --- |
| **Confidentiality** | What happens if an unauthorized party reads it? | Leaked customer addresses or payment tokens |
| **Integrity** | What happens if it is covertly modified? | Altered prices or order statuses |
| **Availability** | What happens if access is lost for hours? | Unable to check out, unable to view invoices |

For example, a **product catalog** may be Public for confidentiality yet **high for integrity and availability**. **Payment partner secrets** have very high confidentiality despite being only bytes long. **Order records** may be both Confidential and high-integrity because they tie to financial ledgers.

### 4.2. Sensitivity Inheritance Rules

- **Copies/backups/snapshots** inherit at least the sensitivity level of their source data until assessed otherwise.
- **JOIN tables** or multi-source CSV exports generally assume the **highest classification** among their sources unless verified de-sensitization occurred.
- **Masking** such as showing the last 4 digits does not automatically turn an entire dataset into Public; check whether remaining fields still identify individuals.
- **Derived data** (customer scores, vector embeddings, behavioral logs) must be re-evaluated—never assume safety merely because it differs structurally from source tables.
- When in doubt, temporarily mark higher and ask the **data owner** to reclassify rather than defaulting to Public.

## 5. Store Data Classification Example

| Dataset | Fields or Examples | Suggested Tier | Suggested Storage Service |
| --- | --- | --- | --- |
| Approved catalog | SKU, product name, public images | Public | RDS/PolarDB for metadata; OSS Standard for images |
| Unpublished CMS content | Upcoming banners, promo schedules | Internal/Confidential depending on context | RDS or private OSS |
| Customer profiles | Full name, phone number, address | Confidential | RDS in VPC, encrypted backups |
| Orders and transaction history | Order ID, total amount, shipping address | Confidential, high integrity | RDS/PolarDB with transactions, HA, and PITR if supported |
| Payment partner tokens/secrets | Client secrets, transaction signing credentials | Restricted | KMS Secrets Manager / appropriate secret manager; never plaintext in Git or DB |
| Customer-uploaded ID photos | Images containing identity documents | Restricted or Confidential per policy | Private OSS, encryption, short-lived access URLs |
| Access logs | IP, session ID, paths, error codes | Internal/Confidential depending on content | SLS with retention and masking |
| DB backups | Copies of order/customer data | At least Confidential | RDS backup mechanisms, controlled backup vault |
| Aggregated KPI reports | Daily total revenue, no personal identifiers | Internal (post-review) | Analytics store/SLS/OSS depending on format |
| Machine learning data | Browsing history and embeddings | Confidential if linkable to users | Private data warehouse/OSS per purpose and permissions |

**Payment card data:** prefer an appropriate **payment service provider** for tokenization and minimizing the sensitive data scope you handle directly. Never store CVVs or card data outside permitted boundaries. Industry standards may mandate dedicated controls beyond this four-tier scale.

## 6. Choosing a Storage Service by Data Access Pattern

Selecting storage type is an **application architecture** decision made after identifying data characteristics. Alibaba Cloud offers products with distinct behaviors:

| Need Pattern | Typical Options | Why | Security Notes |
| --- | --- | --- | --- |
| Relational tables & ACID transactions | **ApsaraDB RDS, PolarDB** | SQL, indexes, transactions, constraints, consistency | VPC, least-privilege DB accounts, encryption, backups |
| Objects/images/videos/PDFs/exports | **Object Storage Service (OSS)** | Key/API access, massive capacity, multiple storage classes | Private bucket, Block Public Access, encryption, lifecycle |
| Shared files across servers | **File Storage NAS** | File/NFS/SMB interfaces per service, mountable | VPC and mount/ACL policies, file-level protection |
| Block storage for OS/apps | **Elastic Block Storage / cloud disk** | Disks for ECS or volumes for supported workloads | Snapshots, encryption, OS access, disk lifecycle |
| Key-value or wide-row data | **Tablestore** | Key/range queries or suitable NoSQL models | Verify query/throughput support per product |
| Temporary cache/sessions | **Tair/Redis** | Low-latency access, TTL | Never treat cache as durable source-of-truth by default |
| Logs and events | **Simple Log Service (SLS)** | Collection, querying, indexing, retention | Block secrets/PII, scope query and export permissions |
| Analytical/ETL | **MaxCompute, Hologres, AnalyticDB, or OSS data lake** | Analytical queries, big data | Partition datasets, control exports, track data lineage |
| Credentials or keys | **KMS and Secrets Manager** | Key/secret management, authorization, and rotation | Scope key usage, avoid logging secrets |

This table is an **initial selection guide**, not a promise every feature is available in all regions. Check exact product versions, availability, SLAs, and pricing before deciding.

### 6.1. When Not to Use a Storage Type

- **OSS does not directly replace RDS** if the system needs multi-record transactions, JOINs, or concurrent updates with strict constraints.
- **ECS disks** lack built-in managed database backup/HA workflows. Critical files on local filesystems can be lost on instance replacement/termination without separate volume and backup strategies.
- **Redis/Tair caches** are not the sole storage for orders or persistent secret keys unless backed by verified consistency, durability, and persistence designs.
- **Archive/Deep Cold Archive** is unsuitable for product page images needing instant reads or incident-response logs needed within minutes.

## 7. Choosing Regions: Geographic Placement of Data

A **Region** is a geographic deployment scope for resources. A **Zone (AZ)** is an isolated availability zone within a region. Choosing the right region matters for security, cost, performance, and compliance.

### 7.1. Questions to Answer Before Picking a Region

1. **Legal and contractual:** which datasets have restrictions on storage, replication, access, or transfer outside a country/territory? Is legal or DPO review needed?
2. **Application location:** are ECS/ACK and the DB over private networking in the same region? What are inter-region bandwidth, RTT, and transfer fees?
3. **User location:** where do customers connect from? Can CDN/ESA serve static public content closer to users?
4. **Service availability:** does the region offer the required ECS types, RDS editions, OSS redundancy, KMS/HSM, and audit services?
5. **Durability and recovery:** must the system survive one AZ failure or an entire region outage? What are the real RPO/RTO targets?
6. **Secondary data flows:** do backups, logs, monitoring, cross-region replication, technical support, AI services, or SaaS integrations send data elsewhere?
7. **Cost:** how do storage/IOPS, retrieval, and egress/cross-region prices differ?

**Never infer data residency requirements solely from user nationality.** A dataset of Vietnamese customers may be governed by varying rules depending on industry, entity, processing purpose, and data category. Before using a region outside Vietnam or transferring data cross-border, verify exact legal obligations and contract terms with qualified counsel; never treat a provider's region option as automatic proof of legal compliance.

### 7.2. Conditional Region Decision Example

An online shop primarily serving Vietnamese buyers might evaluate **Singapore** as a nearby regional option for its web tier, yet must verify **legal/cross-border requirements**, service features, costs, and measured latency. If one dataset must stay elsewhere, you may need **separate pipelines or different platforms/locations** rather than letting services replicate freely.

For transactional data, **co-locate applications and primary DBs in the same region** to avoid cross-region latency/transfer fees and simplify private networking. CDNs place copies of **approved public content** closer to users without changing where the primary DB lives. Edge caches are still data copies requiring lifecycle and geographic distribution oversight.

### 7.3. Regions Are Hard to Change

Per OSS documentation updated in 2026, **a bucket's region cannot be changed after creation**. Changing regions requires creating a destination bucket, moving/copying objects, and updating application/access configurations. RDS also fixes its **region at instance creation**; moving AZs within the same region may be an option depending on product.

Consequently, region choice should be a **documented and approved architectural decision**, not just the first default selected in the console.

## 8. Choosing AZs, Redundancy, and Recoverability

Geographic placement ties directly to **fault tolerance**. Distinguish:

- **High availability (HA):** system keeps serving or fails over quickly when a node/AZ fails.
- **Durability:** probability data remains intact over long periods.
- **Backup:** a copy usable to restore prior versions/systems after an incident.
- **Disaster recovery (DR):** procedures to recover from wide-scale failures with defined RPO/RTO targets and drills.

**HA does not replace backups.** If records are accidentally deleted or ransomware encrypts source data, synchronous replication mirrors that damaged state too. **Backups do not automatically provide HA either:** restoring from backups takes time.

### 8.1. OSS: LRS, ZRS, and Cross-Region Replication

- **LRS (Locally Redundant Storage):** stores multiple copies within a single AZ/local storage unit per product model; should not be treated as resilient against an entire AZ outage.
- **ZRS (Zone-Redundant Storage):** distributes replicas across AZs within the same region where supported by region/storage class; improves availability across a single AZ failure.
- **SRR (Same-Region Replication):** actively replicates to another bucket in the same region.
- **CRR (Cross-Region Replication):** actively replicates to a bucket in another region; **asynchronous**, has lag, and can incur fees/cross-border transfers.

**Be careful with deletions and versioning:** when configuring CRR/SRR, choose whether to replicate **delete markers** or version deletions. If your goal is protection against accidental deletion, replicating every DELETE defeats the backup copy's purpose. Review **versioning and retention/immutability** per product before enabling.

**CRR is not enabled automatically**, and enabling CRR may violate data residency policies even though it helps regional resilience. Replication decisions must be approved by the data owner, security, and legal when required.

### 8.2. RDS: HA and Backups Matched to RPO/RTO

For databases:

1. Select a version/edition supporting HA or multi-zone if required.
2. Enable/tune backups and point-in-time recovery (PITR) where supported by engine and tier.
3. Verify where backups live, how long they are kept, and whether cross-region backup/DR strategies exist.
4. Periodically **test restores into an isolated environment**, verifying data and post-restore permissions.
5. If using read replicas, recognize replication lag and remember a read replica is not a historical backup.

| Example Goal | Solutions to Evaluate |
| --- | --- |
| Avoid outage if one node/AZ fails | Managed DB HA/multi-zone |
| Recover accidentally deleted orders | Backups + PITR per DB capabilities |
| Survive whole-region outage | Cross-region DR, suitable replication/backups, failover runbook |
| Prevent malicious deletion | Isolated backups, least privilege, version/retention protection |

**RPO =** maximum tolerable data loss measured in time. **RTO =** maximum tolerable downtime until service resumes. A 5-minute RPO and 30-minute RTO differ drastically from "nightly backups"; calculate technical feasibility and cost before committing.

## 9. OSS Storage Classes Differ from Regions and Sensitivity Classification

Alibaba Cloud OSS has five main **storage classes**. Per September 2026 documentation:

| OSS Class | Access Behavior | Minimum Billable Duration | Sensible Use Cases |
| --- | --- | --- | --- |
| **Standard** | Real-time reads, frequent access | No minimum duration | Active serving images, hot business objects |
| **Infrequent Access (IA)** | Real-time reads, retrieval fees apply | 30 days | Rarely read files, periodic audit copies |
| **Archive** | Direct read or restore options depending on mode/capabilities | 60 days | Low-frequency archives, occasional access |
| **Cold Archive** | Requires restore before reading; can take hours | 180 days | Cold storage accepting retrieval delay |
| **Deep Cold Archive** | Long restore time, roughly hours to days | 180 days | Long-term archival, very rarely accessed |

**Fee note:** colder classes may incur **retrieval fees, per-request fees, minimum object sizes, and early deletion/transition charges**. Deep Cold Archive is unsuitable for datasets needed immediately during incident response.

**There is no rule saying "Restricted = Deep Cold Archive".** An active credential is Restricted and must be read rapidly, yet belongs in a secrets manager designed for credentials. A rarely read public file might fit Archive depending on needs.

**Lifecycle rules** can transition objects to colder classes by age or delete objects/versions where supported, but must cover **retention and actual deletion**. Changing storage classes does not delete expired data.

## 10. Protection Measures Matched to Each Data Tier

| Control | Public | Internal | Confidential | Restricted |
| --- | --- | --- | --- | --- |
| **Access** | Intentional public reads; controlled writes | Internal groups only | Role-based and task-scoped | Narrowly granted, evaluated per principal |
| **Networking** | CDN/appropriate endpoints | Private resources where possible | Private VPC and authorized endpoints | Network/account isolation when appropriate |
| **Encryption at rest** | Per organizational standard | Enabled by default where supported | Mandatory per policy | Mandatory; strict key governance |
| **Encryption in transit** | HTTPS/TLS | TLS | TLS | TLS plus stricter constraints if required |
| **Access logging** | Log edits and key downloads | Access audit | Read/write/export audit | Detailed audit and anomaly alerts |
| **Backups** | Per RTO/RPO | Per RTO/RPO | Encrypted, restore-tested | Isolated protection, restricted restore rights |
| **Exports** | Per license/process | Authorized personnel only | Approved/masked when needed | Special controls, restrict duplication |
| **Retention** | Per product need | Per internal policy | Per purpose/legal rules | Minimum required, secure destruction workflow |

This table is a **recommended best-practice baseline**, not an official certification standard or default Alibaba Cloud policy.

### 10.1. RAM and Least Privilege

- Prefer **RAM roles / temporary credentials** for apps on ECS/ACK/Function Compute via supported mechanisms.
- Separate permissions for reading public images, writing CMS content, reading customer profiles, administering DBs, and operating backups.
- For private OSS, grant access by **bucket/object prefix, operation, and condition**, instead of broad administrative access across all OSS.
- Periodically review unused principals and grants across bucket policies, RAM policies, access points, and cross-account roles.
- Separate **KMS key administration**, **key usage**, and **data read** permissions when supported; permission to read an object should not guarantee permission to decrypt via a customer-managed key.

### 10.2. Encryption and Key Management

**Object Storage Service** supports **SSE-OSS**, **SSE-KMS**, client-side encryption, and TLS in transit. With SSE-KMS, confirm callers have key permissions needed to read objects. SSE-KMS encrypts **object content**—do not assume it automatically encrypts all **metadata** across the system.

**KMS is a regional service**; software/HSM key options vary by region. When migrating encrypted data or enabling CRR, check key availability at source and destination, replication role permissions, and key recovery plans.

**For RDS**, choose encryption/TDE options per engine, edition, and service support. Encryption at rest **does not replace** DB account controls, SQL privileges, auditing, or keeping sensitive data out of logs.

### 10.3. Secrets Are Not Ordinary Files

AccessKeys, private keys, DB connection passwords, and payment partner credentials require dedicated secrets management. Never use environment variables or source code for durable secret storage when better options exist.

Example access chain pattern:

~~~mermaid
sequenceDiagram
    participant App as Spring Boot / ECS / ACK
    participant RAM as RAM role / STS
    participant KMS as KMS Secrets Manager
    participant DB as RDS private endpoint
    App->>RAM: Obtain temporary identity/credentials
    RAM-->>App: Scoped role permissions
    App->>KMS: Read authorized secret
    KMS-->>App: Current credential
    App->>DB: Connect over TLS and authenticate
    DB-->>App: Business response
~~~

**Conceptual diagram.** Exact APIs, credential fetching methods, and rotation support must be checked against your runtime, SDK, and actual product. Never write secret values to stdout, exceptions, traces, request logs, or reports.

## 11. How Does Data Security Center Support Classification and Controls?

**Data Security Center (DSC)** is an Alibaba Cloud service that discovers and classifies sensitive data across **connected/authorized data assets**. Per 2026 documentation, DSC supports scanning, tagging, viewing classification results, assessing configuration risks, and auditing depending on edition/scope.

Practical steps:

1. **Scope assets** to evaluate: OSS buckets, RDS/PolarDB, MaxCompute, self-managed DBs on ECS, or supported source types.
2. **Grant least privilege** for DSC to scan data; verify supported accounts/regions, pricing model, and query impact.
3. **Select detection templates:** industry templates or custom templates tailored to your enterprise data formats.
4. **Run sensitive data identification tasks** and review suggested data types/sensitivity levels.
5. **Verify false positives/false negatives** with data owners; pattern-based scanners do not understand full business context.
6. **Sync labels** to object tags or governance tools if supported; enforce RAM/bucket policies based on verified labels.
7. **Review periodically** whenever new tables, schemas, buckets, data imports, or integrations appear.

For OSS, DSC docs describe writing the sensitivity tag **SensitiveLevelForSDDP** onto objects post-scan and using RAM conditions based on object tags. **Never use unverified tag names/values to auto-block production**: inspect templates, versions, permissions, scan outputs, and test policy impact first.

Automated discovery only adds value alongside **ownership, remediation, and re-evaluation**. "No PII detected" may merely mean templates missed custom formats or a data source was never connected.

## 12. Data Flows and Cross-Region Copy Risks

Consider this operational pipeline example:

~~~mermaid
flowchart LR
    U["Customer"] --> A["ALB / app (region A)"]
    A --> DB["Orders RDS (region A)"]
    A --> OSS["Customer files OSS (region A)"]
    A --> LOG["SLS logs (region A or custom config)"]
    DB --> BK["RDS backups / snapshots"]
    OSS -. "CRR if enabled" .-> R["OSS replica (region B)"]
    LOG --> AUDIT["Analytics / log export system"]
    DB -. "Controlled ETL export" .-> DWH["Reporting warehouse"]
    BK --> RESTORE["Test restore into isolated env"]
~~~

Data maps must track **regions along paths invisible to end users**:

- **CRR/SRR:** configured per rule; CRR can carry data outside the origin country/region.
- **RDS backups:** inspect default backup locations and cross-region backup/DR options; never assume every backup stays in the same AZ.
- **SLS and security logs:** some integrations create projects/Logstores per region or have a **global log storage region** option; check integration docs and actual config.
- **Monitoring/APM:** request headers, trace attributes, URL queries, and message bodies can contain PII or secrets despite being "just telemetry".
- **Data analytics/AI:** ingesting data into query engines, vector stores, or model services can create secondary copies.
- **Developer tooling:** backups exported to laptops, ticket attachments, CI artifacts, and test environment snapshots are real storage locations.

**For geographically restricted data, define an "allowed region set" per dataset** and govern every copy and access path. A bucket in the right region that auto-replicates via CRR to a disallowed region can still violate policy.

### 12.1. Sample Storage Architectural Decision Record (ADR)

~~~yaml
# Design illustration only: NOT an Alibaba Cloud API config.
dataset_id: customer-orders-prod
data_owner: commerce-team
classification: Confidential
integrity_requirement: High
availability_requirement: High
retention_policy: "Per approved schedule"
primary_store:
  service: ApsaraDB RDS
  region: "<approved region>"
  network: Private VPC
  high_availability: "Choose edition/AZ per RTO"
encryption:
  in_transit: TLS
  at_rest: "Enable engine-appropriate feature"
  key_owner: security-platform
access:
  app_identity: "Least-privilege RAM role/DB account"
  human_access: "Via approval workflow"
backups:
  rpo_target: "15 minutes (hypothetical target)"
  rto_target: "60 minutes (hypothetical target)"
  restore_test: "Quarterly or per policy"
cross_region_replication:
  permitted: false
  exception_process: "Data owner + legal + security approval"
observability:
  logs: "Do not log addresses or tokens"
  audit: "DB access and config changes recorded"
review_date: "Per data governance cycle"
~~~

**RPO/RTO values in the example are scenario targets**, not proof a given RDS tier meets them. Run real restore drills and measure actual times.

## 13. Data Lifecycle: Create, Use, Store, Cold Archive, and Destroy

A storage policy defines a clear lifecycle:

~~~text
Collect/Create
  -> Classify & Label
  -> Store & Encrypt
  -> Use / Update / Share (least privilege)
  -> Retain / Archive (per obligation)
  -> Controlled Restore or Export
  -> Expire / Delete / Verify deletion
~~~

### 13.1. Defining Retention from Purpose and Requirements

Never default to "keep forever". For each dataset:

- Why is the data needed, and **when does that purpose end**?
- Are there statutory/audit minimum retention rules or active legal holds?
- What deletion/correction rights and exceptions apply?
- How long is data retained across **production, backups, replicas, logs, BI, and caches**?
- Who can execute deletion and who can approve exceptions?

In OSS, lifecycle rules can **transition storage classes** or **delete objects/versions** under supported conditions. However, with versioning enabled, deleting the current version may only insert a delete marker while prior versions remain. Check rules for **noncurrent versions**, retention/immutability locks, and replication targets.

### 13.2. Practices for Test Environments

Copying production data into staging to reproduce bugs can expose every customer record. Instead:

1. Use **synthetic** data or verified **masked/anonymized** datasets.
2. Apply least privilege for testers and restrict access outside needed networks.
3. Provision separate accounts, keys, buckets, and RDS instances per environment.
4. Set short lifecycles to auto-purge test data on schedule.
5. Never leave production copies in CI artifacts, build caches, or test logs.

## 14. Gated Decision Framework for Storage Selection

Use 7 gates to approve storage decisions:

| Gate | Question to Answer | Required Output |
| --- | --- | --- |
| **1. Data owner** | What data is it, and who determines purpose? | Data inventory and approver |
| **2. Sensitivity** | Public/Internal/Confidential/Restricted; C/I/A impact? | Labels and control baseline |
| **3. Legal/residency** | Which regions are allowed? Any cross-border flows? | Allowed regions, contract constraints |
| **4. Functional store** | Need SQL/transactions, objects, files, cache, or analytics? | Suitable storage service |
| **5. Access & security** | Who reads/writes? What networking and encryption apply? | RAM, VPC, bucket policies, KMS, audits |
| **6. Resilience & lifecycle** | RPO/RTO, HA, backups, retention, deletion? | Restore plan, lifecycle, DR |
| **7. Cost & validation** | Total cost and config evidence? | Budget estimate, tests, and ADR record |

If Gate 3 fails, **never bypass it for better latency or lower price**. If Gate 4 fails—such as using OSS instead of a transactional database—change the storage service even if the region is right.

### 14.1. Examples of Recommended vs. Avoided Decisions

| Scenario | Approach to Consider | Approach to Avoid by Default |
| --- | --- | --- |
| Publicly approved catalog images | OSS Standard + CDN, private bucket if CDN uses origin auth, restricted writes | Public-read-write bucket for all objects |
| Customer-uploaded ID photos | Private OSS + encryption + short-lived signed URLs + audits | Same public bucket as catalog images |
| Orders needing transactions | RDS/PolarDB in VPC, HA + restore-tested backups | Writing JSON files to local ECS disk |
| Audit logs for incident response | SLS in approved region, right retention, stripped secrets | Logging all request bodies and Authorization headers |
| Rarely read backup files | Encrypted backup vault with tested restore times; cold OSS if suitable | Deep Cold Archive for minute-scale recovery targets |
| Partner tokens | KMS Secrets Manager with scoped access/rotation | YAML files holding real tokens in Git |
| Cross-region DR replicas | Enable only after residency approval and failover tests | Enabling CRR blindly for all data without classification |

## 15. Hands-on Lab: Classifying and Choosing Storage for a Shop App

**Conditions:** No paid resources need to be provisioned to complete the design portion. If using an Alibaba Cloud account, test only with dummy data within granted permissions.

### Part A — Inventory and Classification

Create a table covering at least 8 datasets: catalog, product images, customer accounts, orders, shopping carts, attachments, logs, secrets, and backups. For each dataset, record:

- Owner and permitted consumers.
- Classification tier and rationale across confidentiality/integrity/availability.
- Read/update frequency, consistency needs, and projected volume.
- Allowed region scope and whether external replication is permitted.
- Retention, deletion, RPO/RTO, and major cost drivers.

### Part B — Paper Design

1. Pick the **primary storage service** per dataset and justify why.
2. Pick a **conditional region**, listing legal facts to verify and app/user proximity rationale.
3. Choose **AZ/HA/backups** for RDS, plus LRS/ZRS and storage class for OSS.
4. Trace **ingress → ECS/ACK → RDS/OSS → SLS → backup/ETL** and mark every copy creation point.
5. Design an **access matrix** covering at least: end user, app role, support operator, DB admin, backup role, and auditor.
6. Specify where credentials live, how they rotate, and how keys are handled during data migration.

### Part C — Controlled Console Verification

If your account allows, verify using **dev/test** resources:

1. Open OSS Console and inspect/create a **private** bucket in an allowed region. Check **Block Public Access**, bucket ACL, and encryption options. Never upload real data.
2. Observe **Region, Storage Class, LRS/ZRS** settings and confirm region immutability post-creation.
3. Create a dummy text object; test anonymous access and confirm policy denial; then test with an authorized RAM role/user.
4. Inspect **Lifecycle** and **CRR/SRR** in read-only mode. Do not enable replication without confirming target, fees, and data permissions.
5. Inspect DSC if permitted/enabled; test a detection template on a dummy dataset and note results and limitations.
6. If a test RDS exists, inspect engine/edition, region, backup settings, TDE, and network security settings.
7. Clean up test resources per policy and verify no stray objects, versions, or backups remain.

**Never test with real personal data, real credentials, or production buckets.** Console steps vary by region, permissions, and product edition.

### Part D — Report and Passing Criteria

The report should include a **one-page ADR**, data flow diagram, classification table, and protection checklist. Learners pass when they:

- Correctly classify at least 8 datasets and explain **C/I/A impacts**.
- Explain differences between **OSS storage class vs. region/AZ vs. sensitivity classification**.
- Pick a proper transactional database and distinguish object storage from secrets managers.
- Identify at least **3 secondary copies** that could hold sensitive data.
- Explain why **CRR needs residency approval** and differs from ZRS.
- Provide plans for **RAM least privilege, encryption, backup/restore, retention, and deletion**.
- Estimate preliminary impact of cold storage classes on restore times and total cost.

## 16. Common Mistakes and Fixes

| Mistake | Risk | How to Improve |
| --- | --- | --- |
| "Everything in OSS is safe because it's cloud" | Public ACLs, overly broad policies, leaked URLs | Private buckets, Block Public Access, IAM, auditing |
| Confusing **storage class** with **sensitivity tier** | Putting secrets in Archive or public images into complex pipelines | Choose protection controls and access patterns separately |
| Picking region by price while ignoring residency | Regulatory or contract violations | Verify allowed regions before provisioning |
| Assuming ZRS = cross-region DR | Cannot survive an entire region outage | Add controlled cross-region DR/backups |
| Enabling auto CRR for restricted data | Data crosses into disallowed regions | Approve destinations and replication policies |
| Classifying only RDS tables, ignoring logs and CSVs | PII leaks via SLS, exports, and support files | Inventory all flows and copies |
| Storing tokens as config files | Keys leak via Git/backups and snapshots | KMS/Secrets Manager, roles, and rotation |
| Encrypting yet letting everyone decrypt | Fails to reduce unauthorized access risk | Scope keys, data, and networking separately |
| Enabling backups without testing restores | Fails promised RTO/RPO | Run restore drills, verify backups and permissions |
| Picking Deep Cold to save money when instant opens are needed | Breaks support/incident workflows | Forecast retrieval time/fees and keep appropriate hot tiers |
| Deleting objects while ignoring versioning/replicas | Sensitive copies still persist | Verify rules across all versions and targets |
| Using production data in staging | Leaks via dev/test permissions | Synthetic/masked data, separate environments |

## 17. Self-Check Questions

1. Why are **data classification**, **storage class**, and **region** three distinct decisions?
2. Does a Public catalog still need write controls, encryption, or backups? Why?
3. When an aggregate report combines order data and customer info, how do you determine the report's sensitivity tier?
4. An OSS bucket uses ZRS in region A. Is the data safely backed up in region B?
5. What are the differences among RDS backup, read replica, and HA?
6. An Excel file with customer emails is exported from RDS to OSS and sent to support staff. Which locations/copies must enter the inventory?
7. Why doesn't SSE-KMS replace private buckets, RAM least privilege, and auditing?
8. What factors make **Cold Archive/Deep Cold Archive** unsuitable for data needing immediate reads?
9. A Vietnamese customer uses a cross-border service. Is knowing user location alone enough to choose a region?
10. Why can CRR assist DR while simultaneously increasing data-residency violation risk?
11. Why shouldn't "DSC found no sensitive data" be treated as certification that a dataset has zero PII?
12. How do RPO and RTO influence storage choices and budgets?

**Answer hints:** (1) Sensitivity drives controls, storage class drives access characteristics, region drives geographic placement. (2) Yes; public read does not permit tampering or data loss. (3) Assess combined fields, re-identification risk, and highest source sensitivity. (4) No; ZRS stays within one region, while CRR is a separate cross-region mechanism. (5) Point-in-time recovery, read scaling copy, and service availability serve distinct purposes. (6) RDS, OSS, staff workstation CSV, logs, backups/replicas. (7) Encryption at rest does not stop authorized callers from reading plaintext. (8) Restore duration, retrieval fees, and minimum retention periods. (9) No; verify laws, contracts, and actual data flows. (10) Creates copies in a new destination region. (11) Scanners have coverage/template limits and false negatives. (12) Tighter RPO/RTO require stronger recovery mechanisms and higher budgets.

## 18. Official Documentation and Further Reading

Links were cross-checked against **Alibaba Cloud Documentation Center** (2026 documentation). In real deployments, verify product versions, regions, account types, pricing policies, and organizational legal requirements:

1. [Data Security Center — Classify and grade sensitive data](https://www.alibabacloud.com/help/en/dsc/data-security-center/getting-started/quick-start) — identifying sensitive data across connected assets.
2. [Data Security Center — What is DSC](https://www.alibabacloud.com/help/en/dsc/data-security-center/product-overview/) — classification, auditing, and risk assessment capabilities.
3. [DSC — Synchronize sensitivity level tags to OSS objects](https://www.alibabacloud.com/help/en/dsc/data-security-center/user-guide/synchronize-sensitivity-level-tags-to-oss) — syncing tags for access control policies.
4. [Object Storage Service — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4) — region, permissions, and storage class on bucket creation.
5. [Object Storage Service — Storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53/) — Standard, IA, Archive, Cold Archive, and Deep Cold Archive.
6. [OSS — Data redundancy types](https://www.alibabacloud.com/help/en/oss/user-guide/overview-of-storage-redundancy-types/) — LRS and ZRS by region/product.
7. [OSS — Cross-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account) — asynchronous cross-region replication and deletion policies.
8. [OSS — Block public access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access) — blocking unintended anonymous access.
9. [OSS — Server-side encryption](https://www.alibabacloud.com/help/en/oss/user-guide/server-side-encryption-8) — SSE-OSS and SSE-KMS.
10. [ApsaraDB RDS — Regions and zones FAQ](https://www.alibabacloud.com/help/en/rds/support/faq-about-regions-and-zones) — RDS placement, connectivity, and zone changes.
11. [Key Management Service — Supported regions](https://www.alibabacloud.com/help/en/kms/key-management-service/product-overview/supported-regions) — KMS by region and key instance types.
12. [Key Management Service — Manage RAM secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-ram-secrets) — managing and rotating credentials instead of hardcoding.

---

**Remember:** Choosing secure storage starts with **knowing what the data is and who owns it**, followed by choosing **service, region, AZ, storage class, replication paths, and safeguards**. A complete design answers **where data lives, who can read/alter it, why it must be kept, and how to restore or destroy it when needed**.
