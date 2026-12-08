# Surveying Current Applications, Dependencies, and Infrastructure

> **Chapter:** Migrating Systems to Alibaba Cloud  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Learn how to build and operate applications on Alibaba Cloud, from accounts/RAM, VPC, ECS, OSS, and RDS to containers, serverless, and event integration; ensuring security, scalability, monitoring, and cost control.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between **discovery**, **assessment**, and **migration planning**; avoid starting by picking an ECS instance type before understanding the application.
2. Create an **application catalogue and infrastructure asset inventory** including owner, purpose, lifecycle, SLA, technical configuration, cost, and data held.
3. Draw and verify a **dependency map** across clients, DNS, load balancers, applications, databases, caches, files, message queues, external APIs, IAM, and monitoring systems.
4. Collect **network links, bandwidth, latency, peak load, capacity, IOPS, and growth rate** from actual usage data rather than guessing from server specs.
5. Evaluate **OS/JDK/framework/driver, licenses, security, data residency, backup/DR, RPO/RTO**, and incompatibilities before selecting target services.
6. Understand the role and limitations of **Alibaba Cloud Migration Hub (CMH)**, **Server Migration Center (SMC)**, **Data Transmission Service (DTS)**, and hybrid connectivity options.
7. Estimate preliminary **migration difficulty, downtime, cost, bandwidth, and migration wave ordering**, clearly stating unverified assumptions.
8. Produce an output dossier clear enough for others to design a rehost, replatform, refactor, or retain plan for workloads.

**Running Scenario:** An e-commerce enterprise operates a retail application in its own data center. A Spring Boot backend runs on Linux VMs, accessing MySQL, Redis, and NFS; externally, there are a reverse proxy, DNS, and TLS certificates. At the same time, the system uses a payment gateway, an SMS service, and reporting jobs. The enterprise wants to move most workloads to Alibaba Cloud ECS/ACK, RDS, OSS/NAS, and managed services. **Before migrating, the team must know exactly what exists, who depends on whom, where the data lives, and what will break when a component changes IP or stops operating.**

## 2. Why Discovery Determines the Success or Failure of Cloud Migration

A cloud migration project is not simply copying virtual machines. Target resources can work fine in terms of CPU/RAM yet the application still fails because:

- The machine moved to a new VPC, but connections to the on-premises database are blocked by firewalls or DNS.
- The order system calls a payment API using an old **IP allowlist**; after cutover, the new NAT/EIP causes callbacks to fail.
- The application has an upload directory on an **NFS mount** that the team assumed only held temporary cache.
- A nightly cron job updates inventory directly in the database; surveying only business-hours traffic misses it.
- Parameters such as **timezone, locale, character set, MySQL version, JDBC driver, or TLS** differ from the old environment.
- Measuring only low average CPU and picking an undersized ECS, ignoring p99 latency during promotional hours.
- Infrastructure has backups, but restores were never tested; migration requires a rollback without being able to restore data to before the change.
- An external API has a quota or a license bound to a MAC address/server hostname and cannot be moved as-is.

**Principle:** Gather evidence before making assumptions. A server list does not automatically form an **application map**; a CPU chart does not prove **sizing** or an RTO target either.

### 2.1. How Discovery, Assessment, and Planning Differ

| Activity | Question | Output |
| --- | --- | --- |
| **Discovery** | What systems/resources exist, how are they configured, and how do they connect to each other? | Asset inventory, application catalogue, dependency map, data flow |
| **Assessment** | What is compatible, what are the risks, business objectives, and costs? | Readiness score, gap list, BIA/RPO/RTO, preliminary TCO |
| **Planning** | Which approach, in what order, and when should we migrate? | Migration waves, landing-zone requirements, runbook, cutover/rollback |
| **Execution** | Copy servers/data, configure target services, and test? | SMC/DTS tasks, infrastructure, test results |
| **Validation** | Does it run correctly for the business and can it be supported/recovered after cutover? | Smoke/E2E, performance, data reconciliation, monitoring, acceptance |

This lesson focuses on **the first three activities**, especially discovery. Do not deploy straight to production just because an automated tool has listed all the machines.

## 3. Defining Discovery Scope and Ownership

Before running scripts/agents, a **discovery charter** is needed specifying:

- **In-scope:** which systems, prod/staging/dev environments, data centers, accounts/clouds, locations, and survey timeframe.
- **Out-of-scope:** unrelated systems, personal machines, sensitive networks, or sources without authorization.
- **Business sponsor:** person accountable for objectives, budget, and risk-acceptance decisions.
- **Application owner:** confirms business flows, peak schedules, dependencies, and quality requirements.
- **Infrastructure/network owner:** authorizes collecting host, network, firewall, DNS, and flow log configurations.
- **Database/data owner:** responsible for schema, data, classification, PITR, RPO, and storage location requirements.
- **Security/legal/compliance:** approves collection tools, where inventory is stored, and personal data handling.
- **Migration architect/PM:** normalizes inventory, identifies gaps, prioritizes, and manages issues.
- **Change approver:** approves any non-read-only operations, especially agents, scans, and impact tests.

### 3.1. Minimum Inputs for a Discovery Engagement

| Source | Data to Collect | Limitations |
| --- | --- | --- |
| CMDB / asset register | Host, IP, owner, application | May be outdated, duplicated, or incomplete |
| Hypervisor / cloud inventory | VM, CPU, disk, network, image | Does not automatically explain business purpose |
| Monitoring / APM | CPU, RAM, QPS, DB latency, errors | Depends on retention period and instrumentation |
| Load balancer / reverse proxy | Virtual host, backend pool, TLS, health checks | Misses calls to internal services |
| Firewall / flow logs | Source/destination, protocol, byte count | Does not show business meaning or encrypted payloads |
| DNS / PKI | Zone, TTL, certificates, ownership | Records may still exist even though unused |
| Database / storage | Engine, size, tables, IOPS, backup | Sensitive data must not be arbitrarily exported |
| CI/CD / config repository | Runtime, image, secret references | Secrets must be managed separately |
| Team interviews | Nightly jobs, SLAs, manual handoffs, vendors | Requires corroborating evidence |

**Survey across at least one full business cycle.** If the enterprise has end-of-month payroll, weekly flash sales, or quarterly batches, observing for a few hours will miss time-dependent dependencies.

## 4. Deliverables: Not Just a Server List File

A minimally sufficient discovery dossier includes:

1. **Application catalogue**: applications, business owners, functions, criticality, runtime, lifecycle.
2. **Infrastructure inventory**: physical/VM/container, OS, CPU/RAM, storage, network, location.
3. **Dependency graph**: which component calls which, protocol/port, direction, synchronous/asynchronous nature.
4. **Data inventory/flow**: datasets, owners, classification, storage locations and copies, retention.
5. **Performance baseline**: peak, average, p95/p99, storage throughput/IOPS, growth.
6. **Security/compliance baseline**: identity, network, TLS, KMS/secrets, audit, data residency conditions.
7. **Availability/recovery requirements**: SLA/SLO, RPO/RTO, blackout windows, and rollback plan.
8. **Readiness/risks log**: blockers, assumptions, confidence, remediation owner, and due date.
9. **Migration grouping/wave proposal**: dependent groups that must move together, testing order, and cutover points.
10. **Cost/sizing assumptions**: source measurements, planned target services, data transfer fees, dual-run costs.

### 4.1. Recording Information Quality

Do not just write "port 3306 is in use." Each finding should include:

| Field | Example |
| --- | --- |
| `fact_id` | `DEP-022` |
| `finding` | `shop-api → mysql-prod TCP/3306` |
| `evidence_source` | `APM trace + flow logs` |
| `observed_window` | `7 days, including weekend peak hours` |
| `confidence` | `high / medium / low` |
| `verified_by` | `app-owner + DBA` |
| `last_verified` | `2026-11-29` |
| `action` | `Need to confirm DNS and VPC permissions before cutover` |

**Unknown** does not mean **non-existent**. Unseen dependencies must be recorded as **unknown / unverified** and become pre-migration verification conditions.

## 5. Surveying the Application Catalogue

An application is a business and operational unit; **one application can run across multiple servers**, and conversely **one server can host multiple applications**.

### 5.1. Data Fields to Collect

| Group | Key Questions |
| --- | --- |
| Identification | App ID, name, environment, description, domain/URL, owner, operations team |
| Business value | What does it do? Does an outage affect revenue, users, or compliance? |
| Architecture | Monolith/microservices, sync/async, stateful/stateless, batch/realtime |
| Runtime | Java/JDK/Spring Boot, Tomcat/Nginx, Docker/Kubernetes, .NET/Python |
| Source code | Are there repositories, build scripts, CI/CD, and reproducible artifacts? |
| Background work | Cron, scheduler, Windows Task Scheduler, queue consumer, daemon |
| Storage | Database, file, cache, object, shared drive, local disk |
| Network | Domain, ingress, egress, partners/APIs, DNS, firewall, TLS |
| Security | SSO/LDAP/AD, users/roles, secrets, certificates, compliance |
| Availability | SLO/SLA, critical path, backup, RPO/RTO, and maintenance windows |
| Transition | Licenses, EOL, unsupported modules, external dependencies |
| Readiness | Readiness level, blockers, and preliminary decision |

**Do not assume that because a service has logs/metrics, it already has an owner or managed source code.** "Shadow IT" applications or scripts running on a VM are often high migration risks.

### 5.2. Example Catalogue

| App ID | Role | Runtime | Criticality | Data Owner | Proposed Survey Group |
| --- | --- | --- | --- | --- | --- |
| `SHOP-WEB` | Customer interface | Nginx + web assets | High | E-commerce | Frontend |
| `SHOP-API` | Ordering/checkout | Spring Boot JDK 17 | Critical | Commerce | Transaction core |
| `PAY-ADAPTER` | Payment integration | Java worker | Critical | Finance | External integration |
| `STOCK-JOB` | Inventory synchronization | Cron + Python | High | Warehouse | Batch |
| `REPORTING` | Business reporting | SQL + ETL | Medium | Analytics | Data/BI |
| `NOTIFY` | Email/SMS | Worker + queue | Medium | Customer ops | Async integration |

**Values are for learning only** and do not reflect an existing system. Prioritize evaluating **critical business journeys** such as successful order placement rather than classifying solely by application name.

## 6. Surveying Servers, Operating Systems, and Runtime

For each host/VM, record:

- **ID and location:** asset tag, hostname, IP address, data center, rack/cluster/VMware host, cloud account/region.
- **OS/kernel/architecture:** Linux distro and version, Windows build, x86_64/aarch64, secure boot, BIOS/UEFI.
- **Capacity:** vCPU, RAM, GPU if present, NUMA, memory pressure, and swap.
- **Disk:** system/data disks, filesystem, mount points, LVM/RAID, encryption, shared/NFS volumes.
- **Network:** NIC/VLAN, subnet/CIDR, default route, static routes, interface bonding, public/private IP.
- **Software:** JDK, Nginx, Java service, middleware, backup agent, monitoring, EDR, cron.
- **Operations:** reboot dependency, startup order, service account, SSH/RDP, patch window.
- **Compatibility:** EOL OS, legacy drivers, hardcoded device paths, privileged containers, machine-bound licenses.

### 6.1. Why Current Specs Alone Are Not Enough to Choose ECS

A source machine with 16 vCPU/64 GiB may use only 5% CPU for days yet still need large RAM for cache or a 10-minute traffic burst; conversely, 4 vCPU might sit at 95% CPU because of one runaway process. **Sizing** requires p95/p99 measurements, CPU steal, RSS, disk IO, queue length, connection pool, and growth.

| Source Condition | Migration Risk |
| --- | --- |
| EOL OS/JDK | No patches; may need OS upgrade before/after migration |
| x86 CPU but ARM target | Native/JNI binaries and dependencies are incompatible |
| App uses hardcoded IP/hostname | Changing VPC/routes breaks connectivity |
| Root filesystem holds uploads | Data loss if only packaging a container image |
| Database on the same app server | Must separate transactions/backup/IO and migrate data separately |
| NFS with specific POSIX locking | Must verify NAS/protocol and semantics |
| USB dongle/MAC-bound license | May not be supported for as-is migration |
| Kernel module or specialized appliance | May have to remain on-premises or replace the solution |

### 6.2. Questions to Ask Before Rehosting

- Are the source machine's OS/kernels supported by SMC and ECS?
- Is there data or a device **prohibited from being snapshotted/copied** by policy?
- Over which network must the source server communicate with SMC and temporary instances?
- Do system/data disk sizes fit target limits and quotas?
- After migrating, do licenses, agents, hostnames, or TLS certs need re-registration?
- If the server runs a DB, should **DTS be used to migrate data separately** and standardize the target service rather than just copying the whole machine?

## 7. Surveying Dependencies: From Guesswork Diagrams to Evidence-Backed Graphs

A dependency is **a directed relationship between two components**, which can be a runtime connection, startup configuration, data dependency, or operational task.

### 7.1. Types of Dependencies to Distinguish

| Type | Example | Consequence if Missed |
| --- | --- | --- |
| **Runtime synchronous** | Shop API → MySQL over TCP/3306 | Checkout times out when DB is unreachable |
| **Runtime asynchronous** | Shop API → MQ → email worker | Order is created but notification is not sent |
| **Startup dependency** | App reads Vault/Config/LDAP at boot | Pod/VM fails to start even when DB is ready |
| **Data dependency** | RDS row references image on NFS | Record exists but file is missing |
| **External dependency** | Payment / SMS / shipping gateway | IP allowlist or callback fails |
| **Identity/security** | AD/LDAP, SSO, certificate authority | Users cannot log in |
| **Scheduling** | Cron syncs inventory at 02:00 | Inventory data is wrong the next morning |
| **Operational** | Monitoring, backup, log collector | Application runs but cannot be observed/recovered |
| **Administrative** | Licensing server, DNS/DHCP/NTP | Failures occur only after reboot/renewal |
| **Shared infrastructure** | Shared NAS, Redis, proxy, firewall | Moving one app affects multiple teams |

### 7.2. Hypothetical Graph of the Shop Application

~~~mermaid
flowchart LR
    U["Customer"] --> DNS["DNS/CDN/TLS"]
    DNS --> LB["Reverse proxy / Load balancer"]
    LB --> WEB["Shop Web"]
    WEB --> API["Shop API - Spring Boot"]
    API --> DB["MySQL orders"]
    API --> CACHE["Redis cache"]
    API --> FILE["NFS uploads"]
    API --> PAY["External payment gateway"]
    PAY -. "Webhook/callback" .-> API
    API --> MQ["Queue"]
    MQ --> NOTIFY["Notification worker"]
    STOCK["Nightly stock job"] --> DB
    API --> AUTH["SSO / identity provider"]
    API --> LOG["APM / log aggregator"]
    FILE --> BACKUP["Backup service"]
    DB --> BACKUP
~~~

**The diagram is hypothetical for learning.** Every edge must be **discovered and verified** via configuration/APM/flow logs and owners. For example, an **inbound** webhook flow from outside will not appear if you only measure outbound connections on the API server.

### 7.3. Describing Each Dependency Edge

~~~yaml
# Internal inventory sample, not an Alibaba Cloud API.
dependency_id: DEP-SHOP-API-DB-01
source: SHOP-API
destination: ORDERS-MYSQL
direction: outbound
kind: synchronous
protocol: TCP
destination_port: 3306
name_resolution: "db-orders.internal.example"
auth_method: "DB service account + TLS"
frequency: "Every checkout request"
critical_path: true
availability_requirement: "DB failure blocks new orders"
observed_from:
  - "APM trace"
  - "service configuration review"
  - "firewall session log"
confidence: high
owner: "database-platform"
migration_action: "Validate VPC route, DNS and RDS credentials"
~~~

This is only an **inventory data template**. Do not copy real passwords, full connection strings containing secrets, or access tokens into YAML.

### 7.4. Do Not Confuse "Currently Connected" with "Mandatory"

- An infrequently called endpoint can be **critically important**, such as end-of-day refunds.
- A long-lived open TCP connection may only be used for **health checks** or test data.
- A dependency could be replaced with a **queue/batch**; however, business analysis is required before deciding to decouple it.
- Seeing no connections in 24 hours **does not mean it can be deleted**, because a scheduler might run weekly or monthly.

## 8. Collecting Dependencies from Multiple Sources and Assigning Confidence

### 8.1. Four Observation Layers

1. **Documentation/owner interviews:** architecture diagrams, API contracts, job schedules.
2. **Configuration inspection:** `application.yml`, redacted JDBC URLs, DNS, service discovery, Nginx upstream, Env/ConfigMap, cron.
3. **Runtime telemetry:** APM distributed traces, service mesh metrics, database sessions, queue lag, log correlation IDs.
4. **Network evidence:** flow logs, firewall rules/hits, LB access logs, DNS query logs, and connection tables.

**Correlating sources:** Flow logs show `10.0.1.10 → 10.0.2.30:3306`, but do not tell whether it is orders or reporting; APM shows services/operations but may miss uninstrumented tasks. Owner interviews fill in schedules and policy constraints.

### 8.2. Weighting Evidence

| Confidence | Suggested Criteria | Action |
| --- | --- | --- |
| **High** | Traffic observed and verified by owner or covered by test runbook | Include in primary dependency map |
| **Medium** | Config present or traffic observed, but purpose not yet verified | Requires testing/owner review |
| **Low** | Mentioned only in old docs or inferred | Do not delete; open verification issue |
| **Unknown** | Missing telemetry or lack of observation permissions | Document blocker/blind spot clearly |

**Do not automate shutdown decisions from low-confidence findings.** Discovery reduces uncertainty rather than eliminating incidents completely.

### 8.3. Detecting Time-Based Dependencies

An application might:

- Query Redis almost continuously.
- Generate PDF reports daily at 01:00.
- Sync HR data from AD on weekends.
- Connect to a tax/reconciliation system once at month-end.
- Access cold archive storage only during incidents.

Therefore, measure across at least **key traffic and batch cycles**; if time is insufficient, mark as **unobserved** and supplement with configuration review/interviews.

## 9. Surveying Networks, DNS, and Hybrid Connectivity

A migration architecture may run **simultaneously in the old data center and Alibaba Cloud** for a period. This is when network dependencies commonly cause failures.

### 9.1. Required Network Inventory

| Item | Attributes to Record |
| --- | --- |
| VLAN/subnet | CIDR, gateway, VLAN ID, segment/zone |
| IP and routes | Private/public IP, NAT, default/static routes, overlapping CIDR |
| Firewall | Source/destination/protocol/port, allow/deny, owner, last hit |
| Load balancer | VIP, upstream, session affinity, health endpoint, timeouts |
| DNS | Zone, CNAME/A/AAAA/SRV, split-horizon, TTL, delegation |
| TLS/PKI | Cert issuer, expiry, SNI, trust store, mTLS, client cert |
| Egress | Public IP, proxy, partner allowlist, NAT policy |
| Ingress | Domain, WAF/CDN, webhook/callback, inbound source |
| Hybrid connectivity | VPN, Express Connect, redundancy, encryption, bandwidth |
| Monitoring | NetFlow/VPC flow logs, firewall logs, DNS query logs |

### 9.2. CIDR Overlap Is a Real Blocker

If on-premises uses `10.10.0.0/16` and the Alibaba VPC also uses `10.10.0.0/16`, routing between the two sides becomes ambiguous. **Do not create a VPC with default CIDRs before surveying the source network and future peering/routes.**

Alibaba Cloud allows connecting a data center to a VPC using **VPN Gateway (IPsec)** or **Express Connect**; for multiple VPCs, CEN/Transit Router can be considered. Selecting connectivity depends on scale, encryption, latency, bandwidth, redundancy, region, and cost. Before designing, verify **non-overlapping CIDRs and bidirectional paths**.

~~~mermaid
flowchart LR
    DC["Data Center 10.10.0.0/16"] --> ROUTER["Firewall / VPN or Express Connect"]
    ROUTER --> VPC["Alibaba VPC 10.30.0.0/16"]
    VPC --> APP["ECS/ACK target"]
    APP --> DB["RDS private endpoint"]
    DC -. "DTS/SMC migration traffic via approved path" .-> VPC
~~~

**Do not assume VPN is free or always faster than the public Internet.** You must measure bandwidth/RTT/loss and account for charges on both ends; for dedicated lines, check provisioning lead time, carrier contracts, and redundancy.

### 9.3. DNS Cutover and IP Allowlists

- Record all hostnames/public endpoints of the application and external services.
- Check current TTLs, client/ISP caching, split-horizon DNS, and certificates.
- List partners that only allow **source egress IPs**; target NAT/EIP addresses must be registered before switching.
- Check webhooks/callbacks from the payment gateway to application domains.
- Do not lower TTL too late and expect **every resolver** to immediately use the new record.
- On rollback, check for DNS/sessions still pointing to the new system and potential dual-write issues.

**A cutover milestone** is not just changing an A record: it is coordinating **traffic, data writer, secrets, firewalls, DB state, and monitoring**.

## 10. Surveying Databases and Storage Before Choosing RDS/OSS/NAS

### 10.1. Database Inventory

| Group | Contents |
| --- | --- |
| Engine & version | MySQL/PostgreSQL/SQL Server/Oracle, minor version, EOL |
| Charset/collation | UTF8/utf8mb4, case sensitivity, sorting |
| Schema objects | Tables/views/triggers/stored procedures/functions/events |
| Constraints | PK/FK, unique/index, partitions, generated columns |
| Capacity | Data + indexes + logs, per-table size, growth rate |
| Workload | QPS/TPS, slow queries, connections, IOPS/latency, peak |
| HA/DR | Primary-replica, backup schedule, PITR, RPO/RTO |
| Integration | ETL, CDC, binlog readers, BI, batch jobs, read replicas |
| Security | DB users/roles, TLS, encryption, data classification |
| Migration readiness | Supported source/target, schema incompatibility, downtime budget |

**DB data is not just tables.** If the system uses triggers/events to update figures, migrating schema and records while omitting triggers can create logic bugs. Identify users/privileges, schedulers, replication configuration, timezone, and transaction isolation.

### 10.2. Initial Target Service Options

| Source | Alibaba Cloud Options to Evaluate | Key Questions |
| --- | --- | --- |
| MySQL/PostgreSQL on VM | Suitable ApsaraDB RDS or PolarDB | Engine/version/extension/SQL compatibility |
| Self-managed Redis | Tair (Redis OSS-compatible) | Data structures, persistence, eviction, replication |
| NFS shared files | File Storage NAS | POSIX/NFS semantics, locks, ACL, throughput |
| Object/media files | OSS | ACL, metadata, lifecycle, consistency, and access patterns |
| Local block disk | ECS cloud disks/ESSD | IOPS, throughput, snapshots, volume attachment |
| Search index | Managed search/Elasticsearch as applicable | Version, plugins, index rebuild, query compatibility |
| Logs | Simple Log Service (SLS) | PII/secret masking, retention, ingestion |
| Queue | Simple Message Queue or suitable MQ | Delivery semantics, idempotency, retry/dead-letter |

This is **not a default one-to-one mapping**: some proprietary software/extensions may require running on ECS or staying on-premises. Discovery informs the decision rather than forcing an immediate solution.

### 10.3. How SMC Differs from DTS

- **Server Migration Center (SMC)** primarily migrates **servers/OS and disks**, for physical, VM, or other cloud sources. The target can be an ECS instance or a custom ECS image depending on the scenario.
- **Data Transmission Service (DTS)** is used for **databases**, supporting published source/target pairs; appropriate schema/full/incremental migration and verification can be selected.
- A VM hosting MySQL may need **SMC for OS/app** and **DTS for the database** if moving to managed RDS.
- **A successful SMC migration does not prove that database transactions, schedulers, or integrations are compatible** with the target architecture.
- **DTS does not automatically migrate every database account/privilege, stored object, or data type** across all configurations; read the exact engine/version documentation.

### 10.4. Data Consistency Is an Acceptance Criterion

The project should define:

- Record/dataset counts migrated, exceptions, schema differences.
- Full/incremental sync lag, binlog/LSN position where applicable.
- Checksums or source-based data verification, not just row count comparisons.
- Transactions free of **dual-write**, missing events, or duplicate processing after cutover.
- OSS/NAS data referenced by DB rows must exist and match the right version.
- Old write freeze point, defining writer authority at each stage.

DTS documentation provides **full/schema/incremental verification** according to capabilities and **conditions**; for example, some checks require a primary key/unique key. **Do not claim "DTS verification PASS" as the sole proof of application consistency.**

## 11. Sensitive Data, Security, and Compliance Requirements

### 11.1. Classification by Value and Impact

| Data | Suggested Level per Enterprise Policy | Decisions Needed |
| --- | --- | --- |
| Public catalogue | Public | Controlled public-read mechanism, integrity |
| Operations documentation | Internal | Owner and read permissions |
| Customer names/emails/addresses | Confidential | Residency, retention, masking, encryption |
| Payment tokens, private keys | Restricted | KMS/Secrets Manager, rotation, no raw data export |
| RDS backups | Matches source data level | Encryption, restore role, location, and retention |
| Application logs | May contain PII/tokens | Redaction, access logging, retention |

These levels are **internal examples** and must follow the organization's laws/contracts/industry rules. Do not infer "customers are in Vietnam so all data must stay in region X" solely from user location; evaluate actual legal requirements and data transfer flows.

### 11.2. Controls to Survey

- Authentication systems: LDAP/AD/SSO, MFA, service accounts, DB privileges.
- Encryption **in transit** and **at rest**; who holds KMS/HSM keys?
- Firewalls, network segmentation, IDS/WAF, bastion/jump servers.
- TLS certificates, client authentication, JWT signing keys, secrets in CI.
- Audit logs, permission changes, data access, and traceability.
- Immutable/retained backups and ability to decrypt in DR.
- Data replicated to staging, BI, SaaS partners, other clouds, or other regions.

**Do not put real credentials, personal data, or private keys into survey files.** Replace them with **secret references**, inventory IDs, and secure locations where owners are granted access.

### 11.3. Discovery Tools Are a Sensitive Operation

Some CMH/SMC tools or agents collect **hostnames, IPs, processes, ports, database configurations, and asset data**. Even when "read-only," the activity can generate traffic, require privileges, or export reports containing sensitive information.

Safe usage procedure:

1. Owners approve the **set of machines/accounts/regions and scan window**.
2. Prefer **read-only identities**, minimal scope, and temporary credentials where supported.
3. Do not store plaintext passwords in scripts/repositories or survey dossiers if safer options exist.
4. If **a tool requires a credential file**, use only tightly controlled admin machines, narrow ACLs, time limits, secure deletion after use, and do not upload the credential file.
5. Evaluate the **scanner's data export path**, report storage location, and security review process before uploading to CMH.
6. For Windows WMI/DCOM or Linux SSH, do not open ports network-wide just for a one-time collection.
7. Do not run port scans/active fault injection on production outside authorized scope.

## 12. Performance Baseline: What to Measure and for How Long?

### 12.1. Core Metric Groups

| Component | Metrics |
| --- | --- |
| Compute | CPU usage p50/p95/peak, steal, run queue, memory RSS/swap |
| Storage | GB used/allocated, growth, read/write IOPS, throughput, await latency |
| Network | In/out Mbps, TCP connections, packet loss, retransmits, RTT |
| Application | Requests/sec, error %, p50/p95/p99 latency, concurrent sessions |
| Database | QPS/TPS, active connections, slow SQL, lock waits, replication lag |
| Cache/queue | Hit ratio, eviction, backlog, oldest message age, retries |
| Batch | Run schedule, duration, data processed, deadlocks, business deadline |
| Availability | Error budget, incidents, maintenance windows, recovery drills |

**Do not rely solely on average CPU/RAM for sizing.** Observe **periodic peaks**; if data is missing, document assumptions tagged with risk and design an authorized load test.

### 12.2. Measurement Windows and Breakdown

- **7–14 days** can provide an initial view for steady systems; insufficient when monthly/quarterly workloads exist.
- Include a **flash sale / month-end / large batch** period if the business has one.
- Analyze by critical endpoint: browse, checkout, payment callback, export report.
- Record **timezone, sampling, data gaps**, and deployment timestamps that alter load.
- Capture a **source** baseline and later re-measure the **target** under the same workload for comparison.
- Raw metrics may be distorted by noisy neighbors/VM sizing; also review capacity reservations and burst behavior.

### 12.3. Initial Sizing Formulas, Not Commitments

~~~text
Observed peak workload
    = measured peak QPS/TPS/IOPS over representative window

Target capacity
    ≈ observed peak / target utilization
       × forecast growth factor

Network transfer time (ideal)
    = data bytes × 8 / effective throughput (bits per second)
~~~

**Illustrative example:** 2 TiB of data (about 2.20 × 10^12 bytes) over an **effective 200 Mbit/s** link takes about **24.4 hours of continuous transfer** under ideal math alone. In practice, there are TCP overhead, encryption, throttling, small files, source disk IO, data changes during copy, and retransmissions. With **incremental migration**, you must also factor in catch-up time for the change rate.

**Do not treat nominal VPN/Express Connect bandwidth as guaranteed throughput.** Measure under real conditions and leave headroom for running services.

## 13. BIA: Business Impact and Cutover Limits

### 13.1. Setting RPO/RTO from Business Needs

- **RPO (Recovery Point Objective):** maximum acceptable data loss interval.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore functionality.
- **Downtime window:** interval during which writes or service can be paused **to execute a planned cutover**, not synonymous with RTO.
- **Maximum Tolerable Downtime (MTD):** maximum outage the business can tolerate under the BIA framework; distinguish from service targets.
- **Consistency boundary:** the set of data that must remain compatible at the same logical point in time during migration.

| Journey | Impact if Broken | Assumed Requirement |
| --- | --- | --- |
| Browse catalogue | Indirect revenue impact | Brief cache degradation acceptable |
| Checkout | Cannot place orders | Very short downtime, no duplicates created |
| Payment callback | Payment status mismatch | No lost events, reconciliation in place |
| Stock batch | Wrong inventory next day | Must finish before store opening |
| Reporting | Delayed reports | Can batch after cutover |
| Admin dashboard | Operational actions slowed | Recover in priority order |

These requirements are examples; they must be signed off by owners. A multi-tier system needs to distinguish **which steps block the business** and **which can run later**.

### 13.2. Identifying Points of "No Rollback"

For example, migrating RDS to a new DB with **schema/data transformation**; after cutover, the target DB starts receiving orders. Pointing DNS back to the old source without reverse synchronization will **lose transactions generated at the target**.

Before designing the migration approach, determine:

1. Who is the **sole writer** at each stage?
2. Does cutover have a **read-only / quiesce writes** window?
3. On rollback, how is data written at the target handled?
4. Is there idempotency/reconciliation for orders, payments, and inventory?
5. How are events/queues/webhooks buffered and replayed during hybrid operation?

**Rolling back servers does not mean rolling back data.** This must be an evaluation criterion from the discovery phase.

## 14. Alibaba Cloud Tools Supporting Discovery and Assessment

### 14.1. Cloud Migration Hub (CMH)

**Cloud Migration Hub** supports **resource surveys, migration plans, and migration progress tracking**. The June 2026 Resource Survey documentation describes:

- **Surveying Alibaba Cloud** by region/AZ/resource types, using the CloudConfig service underneath.
- **Surveying other clouds** using read permissions and supported methods.
- **Surveying offline IDCs** using Linux/Windows tools, or **manual import templates**.
- **Exporting/importing results** to build a resource list and support analysis.
- **Merging duplicate resources** when the same server has multiple addresses/IPs/identifiers.

**Do not assume CMH automatically discovers all business dependencies.** The tool provides resource evidence; application, startup, and batch schedule relationships still require APM, logs, network evidence, and interviews.

**Product update note:** CMH's legacy **TCO Analysis** feature **was discontinued and its entry point removed as of 2026-04-09** per official documentation. Therefore, **do not teach opening the TCO Analysis menu as an active feature**. Cost comparison tables still need to be built using invoices, usage, the pricing calculator, and current FinOps methods; if another Assessment Solution exists, verify its current capabilities separately rather than conflating it with the discontinued feature.

### 14.2. Server Migration Center (SMC)

SMC supports **migrating physical servers, on-prem VMs, and servers from other clouds** to Alibaba Cloud ECS depending on the scenario. Sources are imported via console/command line/client, then migration tasks are created.

Discovery related to SMC must verify:

- Whether source OS/architecture/disks are within the supported scope.
- RAM/SMC permissions, snapshot capability, and ECS quotas.
- System/data disk capacities, growth, throughput, and downtime.
- Internet/VPC path to the migration service and intermediate/destination instances.
- Ability to run a **migration drill** and precheck results.
- Post-migration configurations needing updates: IP, hostname, MAC-bound licenses, service dependencies, app health.

**SMC can perform full followed by incremental data migration**, but you should not conclude "zero business downtime in all cases." Cutover, DNS, database writers, and service startup still need runbooks/testing.

According to SMC documentation, the SMC service **has no separate service charge**, though ECS/snapshots/disks and temporary resources used during migration may incur charges.

### 14.3. Data Transmission Service (DTS)

DTS handles **schema, full, and incremental data migration/synchronization** for supported database pairs. Pre-use survey items:

1. Source engine/version and destination engine/edition.
2. Tables, primary keys, schema objects, triggers/events, privileges, timezone.
3. Prerequisites for capturing change logs/binlogs and log retention duration.
4. Network connectivity, DTS whitelists/CIDRs, TLS.
5. Size, new write rate, and ability to catch up before cutover.
6. Appropriate data verification mode, schema mapping errors, and conflict handling.
7. Ability to stop the source writer and switch the app endpoint at the right time.

Do not treat a **green** migration task as the final outcome if app/queries/foreign keys/business invariants have not been verified.

### 14.4. Hybrid VPC Connectivity

Tools that can be used: **VPC**, **VPN Gateway (IPsec)**, **Express Connect**, **Cloud Enterprise Network/Transit Router** depending on topology. A hybrid link can serve both migration data and temporary application traffic.

**Do not open broad inbound ports to the entire Internet** for tool convenience. Some SMC methods require specific ports to an intermediate instance; open them only from authorized sources and according to the **specific method, region, and guide version**. Close temporary rules after migration.

## 15. Read-Only Technical Collection on Authorized Environments

The examples below are strictly for **host/test scopes approved by owners**. Some commands may reveal IPs, mounts, hostnames, or accounts; **filter/redact data before putting it into inventory or sharing externally**. Do not run from admin accounts on unfamiliar systems.

### 15.1. Linux: Configuration and Resources

~~~bash
# Read-only: store in an access-controlled survey dossier.
hostname
uname -a
cat /etc/os-release
lscpu
free -h
uptime

# Disk usage and filesystem types; do not delete/modify disks.
df -hT
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINT

# Addresses/routes and listening ports (no active network scanning).
ip -brief addr
ip route
ss -lnt
~~~

**Note:** `ip/ss` output may contain internal infrastructure details; do not commit raw output to public repositories. `df` does not show IO latency, `free` does not measure peaks, and `ss -lnt` only shows ports listening **at the moment of execution**.

### 15.2. Linux: Services and Schedules

~~~bash
# List running services without modifying config.
systemctl list-units --type=service --state=running --no-pager

# Check current user crontab (if authorized).
crontab -l

# Read mount/memory stats; do not read config files containing secrets.
mount
vmstat 1 3
~~~

On Windows, checks can use **Task Manager, Resource Monitor, Services, Task Scheduler, PerfMon, and WMI** under approved permissions. WMI scanning tools or agents may require admin privileges, DCOM, or firewall rules; run them only under approved change/security procedures.

### 15.3. SQL: Metadata Instead of Customer Data

Example for a test MySQL or metadata-reader account:

~~~sql
-- Check version and parameters affecting migration.
SELECT VERSION();
SHOW VARIABLES LIKE 'character_set_server';
SHOW VARIABLES LIKE 'collation_server';
SHOW VARIABLES LIKE 'time_zone';

-- Estimate table sizes; do not SELECT personal data.
SELECT table_schema,
       table_name,
       engine,
       table_rows,
       data_length,
       index_length
FROM information_schema.tables
WHERE table_schema = 'shop'
ORDER BY (data_length + index_length) DESC;
~~~

`table_rows` in some engines is an **estimate** rather than an exact row count. Metadata queries still create light load and require permissions; test/coordinate when running on large production databases.

### 15.4. Do Not Export Secrets During Discovery

Avoid commands like dumping `env` for every process, `cat application-prod.yml` if the file holds passwords, `ps -ef` when CLI args contain tokens, dumping all table rows, or exporting key stores. If checking config is mandatory, filter for **non-sensitive parameter names** and use secret references instead of values.

**Do not run broad discovery scripts or active port scans** without clear scope, authorization, and impact controls.

## 16. Normalizing Inventory into a Graph and Handling Duplicates

### 16.1. The Identifier Problem

The same VM may be recorded by:

- Hostname `shop-api-01`.
- Private IP `10.10.1.21`.
- Another public/NAT IP.
- VMware VM UUID.
- Cloud instance ID or MAC address.
- Names in CMDB, logs/APM, and old diagrams.

Using only IP as the primary key turns a server that changes IP into a new resource, while resources behind NAT may be mistakenly merged.

**Solution:** maintain an organization-managed **canonical asset ID** while storing aliases and evidence sources. CMH has a **Merge resources** feature when surveys produce duplicates due to different IPs/identifiers; merge only after verifying they are the same resource.

### 16.2. Node/Edge Data Sample

~~~yaml
# Exchange format between migration teams, not a CMH API.
assets:
  - id: app-shop-api-prod
    kind: application
    name: shop-api
    owner: commerce
    environment: production
  - id: vm-idc-shop-01
    kind: virtual-machine
    host_aliases:
      - shop-api-01
    os: "Linux"
  - id: db-orders-prod
    kind: database
    engine: "MySQL"
dependencies:
  - from: app-shop-api-prod
    to: vm-idc-shop-01
    type: deployed-on
  - from: app-shop-api-prod
    to: db-orders-prod
    type: runtime-read-write
    protocol: "mysql/TCP"
    critical: true
    evidence:
      - "APM"
      - "DB connection config review"
    confidence: high
~~~

Avoid embedding credentials, full connection strings with passwords, or customer identifiers in the graph. **An unverified dependency edge** must remain in a "needs verification" state.

### 16.3. Migration Group Boundaries

If a group of components shares DB transactions, file locking, or requires simultaneous release, they may need to be placed in the same **migration wave**. Conversely, a notification worker can move earlier if the queue protocol, endpoint, and data ownership remain guaranteed.

Do not use a small VM count as a proxy for "easy to move": a single VM with cron jobs touching 12 other systems can be harder than a group of 20 stateless services.

## 17. Assessing Readiness and Migration Strategies

After discovery, the team evaluates approaches commonly called **R-strategies**. This is a general planning framework, **not an automated menu of an Alibaba Cloud tool**.

| Strategy | Meaning | When to Consider |
| --- | --- | --- |
| **Rehost** | Move machine/workload relatively as-is | Speed needed, good VM/OS compatibility |
| **Replatform** | Change operating platform, minimal logic changes | MySQL VM → RDS; NFS → NAS if semantics fit |
| **Refactor/Rearchitect** | Change application structure | Hard-to-scale monolith, local disk reliance, targeting containers/serverless |
| **Repurchase** | Switch to another SaaS product | Legacy app not worth maintaining |
| **Retain** | Keep as-is temporarily/hybrid | Regulatory, license, hardware, or cost constraints |
| **Retire** | Decommission system with no remaining value | Confirmed zero remaining users/dependencies |
| **Relocate** | Move workloads at platform/VM/hypervisor level when supported | Depends on tools and target services |

### 17.1. Simple Readiness Matrix

Score **0–3** per category (0 = blocker, 1 = major risk, 2 = solvable, 3 = ready):

| Axis | Checks |
| --- | --- |
| Technical compatibility | OS, runtime, architecture, middleware |
| Dependency visibility | Runtime/cron/external edges verified |
| Data readiness | Engine, size, consistency, full/incremental |
| Network readiness | CIDR, routes, DNS, partner allowlists |
| Security/compliance | IAM, encryption, residency, licensing |
| Operational readiness | CI/CD, monitoring, backup, rollback drill |
| Business readiness | Owner, downtime, RPO/RTO, blackout windows |

**Do not sum scores mechanically to ignore legal blockers or data loss risks.** For instance, a score of 20/21 still cannot Go if **the source DB has no backup or data is not permitted in the target region**.

## 18. Estimating Data Transfer Time and Downtime Risk

### 18.1. Distinguishing Full Copy, Incremental, and Cutover

| Stage | What Happens | Constraints to Measure |
| --- | --- | --- |
| Full copy | Transfers historical data | Throughput, IOPS, file count, source CPU |
| Incremental sync | Catches up new changes | Change rate, log retention, replication lag |
| Quiesce/freeze writes | Stops or restricts source writers | Downtime and business consistency |
| Final sync | Catches up remaining data | Measured lag, ability to retain logs |
| Cutover | Switches DNS/traffic/config/DB authority | TTL, sessions, external callbacks |
| Verification | Confirms data and business paths work | Synthetic tests, row/hash checks, payment reconciliation |
| Rollback/roll-forward | Reverts if errors occur | Whether the new DB has received writes |

### 18.2. Data Transfer Sizing Example

Assume MySQL is **1.2 TiB**, new write change rate is **2 MiB/s**, effective link throughput is **150 Mbit/s**, and data qualifies for incremental sync:

- An ideal full copy will take many hours; do not commit to a real number without measuring source IO and tooling.
- If the change rate is steady but throughput drops due to encryption/CPU bottlenecks, **incremental lag may fail to shrink**.
- Cutover time is not just the final copy time: it also includes app drain, connection retries, DNS caches, and business verification.
- If the source fails, know which **backup/log point** can be restored rather than relying on the replication task alone.

**Do not promise "zero downtime" just by looking at an online migration feature.** At the business level, a write pause to preserve writer authority may still be necessary.

## 19. Planning Migration Waves Based on Dependencies and Risk

### 19.1. Grouping Principles

1. **Foundation**: accounts, RAM, VPC/CIDR, VPN/Express Connect, DNS, logs/audit, backup, and operational mechanisms.
2. **Pilot**: a low-dependency application with clear owner, metrics, and rollback.
3. **Shared dependencies**: decide strategy for identity, DNS, queues, shared DB/NAS; do not shut down sources while callers remain.
4. **Business core**: checkout/payment/inventory, requiring waves with monitoring and BIA.
5. **Long tail**: reporting, batch, auxiliary systems, or apps needing refactoring.
6. **Decommission**: turn off old sources only after sufficient evidence of zero remaining traffic, valid retention/backups, and recovery plans.

### 19.2. Example Wave Table

| Wave | Components | Why | Verification Points |
| --- | --- | --- | --- |
| 0 | Landing zone/hybrid network | Prerequisites | CIDR, IAM, DNS, audit, billing |
| 1 | Static catalogue/worker test | Low risk | Monitoring, data flow, rollback |
| 2 | NFS attachments / NAS | Has dependencies but low transactionality | Permissions, paths, file consistency |
| 3 | MySQL → RDS with DTS | Data-critical | Schema/full/incremental, consistency |
| 4 | Shop API → ECS/ACK | Depends on prepared DB/network | Read/write, payment callbacks, p95 |
| 5 | Reporting/batch/old VM retirement | Reduce dual-run | Jobs complete, zero callers, cleanup |

This table is **not a mandatory schedule**. For example, an NFS system might have to move together with the backend instead of earlier if source and target cannot share access simultaneously.

### 19.3. Go/No-Go Before Each Wave

- Complete inventory with owners and acceptable dependency confidence.
- Network/TLS/identity/secrets ready.
- Backup and **restore drill** PASS for the required scope.
- Source/destination data sync, tests, and monitoring pass gates.
- Cutover has a **runbook, executors, timing, and rollback conditions**.
- Plan in place for handling **business writes and events** during transition.
- No compliance/data transfer blockers.
- Budget, quotas, and capacity verified.

## 20. Estimating Costs and FinOps Risks from Discovery Data

### 20.1. Commonly Missed Cost Sources

| Category | Examples |
| --- | --- |
| Compute | ECS/ACK nodes, managed database compute, intermediate VMs |
| Storage | Cloud disks, OSS, NAS, backup vaults, snapshots, log retention |
| Network | VPN/Express Connect/circuits, NAT, EIP, egress, cross-region |
| Managed services | ALB/SLB, RDS, Tair, MQ, SLS, APM |
| Migration tooling | DTS instances, temporary SMC ECS/snapshots/disks |
| Dual run | Old and new systems running in parallel for weeks |
| Licensing | Windows/DB/third-party middleware, vendor support |
| Labor/operations | Testing, migration nights, incident response, training |
| Business risk | Downtime, payment errors, data loss, compliance penalties |
| Decommission | Deleting old resources, mandatory retained data, IDC contracts |

### 20.2. TCO Must Rely on Documented Assumptions

~~~text
Current monthly run cost
  = hardware/hosting + software licenses + network + storage
    + backup/DR + operations + expected incident cost

Estimated Alibaba Cloud monthly run cost
  = compute + storage + managed services + network/egress
    + monitoring/security + backups + operations

Migration project cost
  = tooling + temporary infrastructure + people + tests
    + dual-run cost + rollback contingency
~~~

This is an **estimation framework**, not a price sheet. Collect **actual usage over time**, choose region/edition/billing models, and verify current pricing. Stop using guides for the **legacy CMH TCO Analysis menu discontinued on 2026-04-09**; build cost comparisons yourself using source invoices, verified Alibaba Cloud mappings, and currently provided pricing/billing tools.

### 20.3. What Data Is Needed for Honest Sizing?

- **Baseline p95 CPU/RAM** and concurrent peaks, not just current core counts.
- **Database capacity, IOPS/TPS, read/write split**, binlog, and growth rate.
- **Inbound/outbound traffic**, partner APIs, daily transfer bytes.
- **Backup/retention data** and cross-region DR.
- **24/7 vs batch/spiky utilization ratio** to select billing options.
- **Security/compliance constraints** that may mandate costlier regions/editions.
- **Dual-run duration** and data transfer costs.

## 21. Lab Exercise: Pre-Migration Discovery of a Shop on Alibaba Cloud

**Objective:** Produce a **discovery dossier** to present at a migration design review. No billable resources or out-of-scope agents are required. Can be completed with the hypothetical data in this lesson.

### Part A — Application Inventory

Assume the current setup has:

- One Nginx public reverse proxy.
- Two Spring Boot app servers on Linux VMs.
- One self-managed MySQL 8.x (1.2 TiB) and one self-hosted Redis.
- One NFS server holding document images and uploaded files.
- One nightly cron job syncing inventory.
- One queue worker processing email/SMS.
- A payment API with callbacks to the shop, using an IP allowlist.
- A read-heavy reporting job at month-end.

Create **asset IDs/owners** for each component. Record runtime/OS, disk, and network; clearly distinguish **assumed data** from real measurements.

### Part B — Dependency Map

1. Draw a **source → destination** graph for at least 12 edges.
2. For each edge, record protocol/port, sync/async, critical path, owner, and confidence.
3. Identify at least three dependencies **invisible from inbound firewall logs**, such as cron, payment callbacks, or license servers.
4. Identify one shared data source used by multiple apps; state the prerequisites to migrate it incrementally.
5. Mark paths that must operate **during the hybrid phase**.

### Part C — Read-Only Inspection

If an authorized lab environment is available:

1. On a test VM, run `uname -a`, `df -hT`, `lsblk`, `ss -lnt`; record non-sensitive metrics.
2. Review a 7-day monitoring baseline or assumed data.
3. From secret-redacted configs, note RDS/Redis/NFS/SaaS endpoints; do not print passwords.
4. Cross-check applications against actual listening ports; note jobs that were inactive during observation.
5. Try CMH **manual import** or inspect the resource survey workflow in read mode; do not run agents on production.
6. List missing evidence that owners must verify.

### Part D — Target Mapping Proposal

| Source Component | Alibaba Cloud Services to Evaluate | Conditions/Assumptions |
| --- | --- | --- |
| Nginx reverse proxy | ALB/WAF/CDN or keep proxy on ECS | TLS, routing, sticky sessions |
| Spring Boot VMs | ECS or ACK | OS/JDK, statelessness, local files |
| MySQL 8.x | ApsaraDB RDS MySQL/PolarDB | Schema, size, engine/edition, DTS readiness |
| Redis | Tair | Data types, memory, TTL, persistence |
| NFS | File Storage NAS or OSS after refactor | POSIX locks and access patterns |
| Queue/worker | SMQ/MQ per semantics or workload on ECS/ACK | Idempotency, retries, DLQ |
| Inventory cron | ACK CronJob/ECS/managed scheduling | Run order, timezone, concurrency |
| Logs/APM | SLS/ARMS/CloudMonitor | Retention, PII, baseline |

Do not conclude an option is right without evaluating **behavioral compatibility and cost**.

### Part E — BIA and Testing Plan

Set assumptions for analysis:

| Item | Assumed Target |
| --- | --- |
| Checkout downtime | No more than 15 minutes at cutover |
| Order RPO | No more than 5 minutes |
| Recovery after cutover failure | 60 minutes |
| Catalogue SLO | p95 under 300 ms |
| NFS files | No lost objects after confirmed upload |
| Payment | No double charges, no lost callbacks |
| Data residency | Region selected only after data-location approval |

Identify the **required evidence** for each item: backup/PITR, DTS lag, checksums, latency, API smoke tests, payment dry-run, DNS/NAT allowlist, and rollback.

### Part F — Handover Dossier

Required outputs:

1. Application catalogue and infrastructure inventory.
2. Dependency graph with types, direction, confidence, and evidence.
3. Baseline table and list of unmeasured items.
4. Data inventory and security/residency constraints.
5. BIA with RPO/RTO and migration blackout windows.
6. List of blockers, mitigations, and owners.
7. Migration wave proposal with rationale.
8. Cost model framework, data sources, and assumptions.
9. Preliminary ADR on rehost/replatform/retain.

**Pass criteria:** Learners identify at least one **hidden dependency**, one **data-consistency blocker**, one **network blocker**, one **security/residency constraint**, and one **FinOps risk**, without mixing verified findings with guesses.

## 22. Sample Assessment Report and Risk Register

### 22.1. Example Executive Summary

~~~markdown
# Migration Discovery Summary — Shop Platform

## Scope
- 6 applications, 9 VMs, 1 MySQL, 1 Redis, 1 NFS, 2 partner systems.
- Observed for 14 days; month-end batch not yet measured (GAP-03).

## Key findings
- SHOP-API uses MySQL via JDBC and NFS via a local mount.
- Payment callback requires updating IP allowlist and TLS.
- DB holds 1.2 TiB of data; DTS throughput not yet benchmarked.
- Inventory cron system has an owner but lacks rollback documentation.

## Decisions needed
- Choose NFS → NAS strategy or refactor to OSS.
- Choose region after data-location requirement review.
- Decide MySQL → RDS based on compatibility and RPO/RTO.

## No-Go Conditions
- No PASS restore drill.
- Payment callback from target address not yet confirmed.
- Peak metrics and month-end batch data missing.
~~~

This is a **sample report using hypothetical data** and does not represent a real survey.

### 22.2. Sample Risk Register

| ID | Risk | Level | Evidence | Owner | Mitigation |
| --- | --- | --- | --- | --- | --- |
| R-01 | Source CIDR overlaps planned VPC | High | IPAM + route dump | Network owner | Design new CIDR before provisioning |
| R-02 | MySQL uses unverified stored events | High | Schema metadata | DBA | Review DTS support and test |
| R-03 | Payment IP allowlist hardcoded | Critical | Partner contract | Payment owner | Approve new egress, test callbacks |
| R-04 | NFS holds customer uploads | High | Mount + owner | Storage owner | Design NAS/OSS and consistency |
| R-05 | Source OS is EOL | Medium/High | OS inventory | Platform | Upgrade/test before migration |
| R-06 | Flash sale load unmeasured | Medium | Monitoring gap | SRE | Add load window/baseline |
| R-07 | Backups never restore-drilled | Critical | Backup policy only | SRE/DBA | Run restore drill test |
| R-08 | Dual-run costs unbudgeted | Medium | Cost model gap | FinOps | Budget on a weekly basis |

**Risk levels are illustrative**; organizations must use an agreed impact/likelihood matrix and risk owners. Each item needs a status and resolution date rather than staying "to be determined" indefinitely.

## 23. Common Discovery Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Only listing VMs from hypervisor | Misses application owners and dependencies | Combine CMDB, configs, APM, interviews |
| Sizing ECS from source vCPU/RAM counts | Over/underprovisioning | Baseline peaks, p95/p99, IO, and growth |
| Treating old network diagrams as truth | Misses routes/partners/callbacks | Verify runtime flows/DNS/firewalls |
| Measuring just one day | Misses monthly jobs/flash sales | Observe full business cycle or log gaps |
| Assuming unseen traffic means unused | Deletes rare dependencies | Owner verification + config/job review |
| Using IP as the sole identity | Duplicate assets or lost tracking on IP change | Canonical ID + aliases |
| Dumping full configs/databases into reports | Exposes PII/credentials | Redaction, secret refs, ACLs |
| Installing agents/scanning prod without approval | Impacts services/security | Discovery charter and read-only plan |
| Treating SMC as a tool for migrating any DB | Misses schema/incremental logic | Evaluate DTS or engine-aware DB backups |
| Assuming DTS supports every DB object by default | Triggers/events/privileges dropped | Compatibility matrix + verification |
| Assuming CMH auto-discovers 100% of dependencies | Skips manual verification | Human owners + evidence confidence |
| Teaching legacy CMH TCO Analysis | Feature discontinued on 2026-04-09 | Current cost model, billing/pricing |
| Ignoring CIDR overlap | Hybrid routes fail to work | IPAM and route review before VPC creation |
| Ignoring data residency | Prohibited storage/replication regions | Legal/data owner approval |
| Not testing backup/restore before waves | Rollback unfeasible | Restore drills and runbooks |
| Not blocking dual-write at cutover | Duplicate/lost orders or data drift | Writer authority and reconciliation |
| Omitting double-run and migration traffic | Budget overrun | TCO based on usage + duration |
| Migrating an "easy VM" first ignoring the app | Breaks shared NAS/SSO | Dependency-aware migration waves |
| Equating zero-downtime tool with zero business downtime | Missed SLA commitments | Test cutover, DNS, and app verification |
| Retiring old source as soon as app turns green | Loses rollback/logs and hidden dependencies | Stability observation, owner sign-off |

## 24. Self-Check Questions

1. How do discovery, assessment, and migration planning differ in inputs and outputs?
2. Why is a VM list insufficient to draw a dependency map?
3. How can a cron job that runs only on the last day of the month be missed in a 7-day survey?
4. Does an "observed TCP connection" prove it is a business-critical dependency?
5. What fields are needed to describe an actionable dependency edge?
6. Why can a VM running both Spring Boot and hosting an NFS mount be hard to rehost?
7. What metrics besides CPU/RAM are needed when sizing ECS?
8. Why does picking a VPC CIDR overlapping an on-premises subnet cause problems for VPN/Express Connect?
9. For payment callbacks, what needs to be surveyed regarding inbound/outbound, DNS, and allowlists?
10. How does SMC differ from DTS in resource types, stages, and data?
11. Is a successful DTS Full Data Migration enough to prove the database is right for checkout?
12. Why must database migration check triggers, events, stored procedures, and users?
13. Can you claim zero downtime solely because SMC supports incremental migration?
14. While the source DB still receives writes, how do you predict the risk of incremental sync falling behind?
15. What data/configuration differences can cause an app that works in staging to fail in production?
16. Why does "no listening port connection seen" not mean a server can be deleted?
17. What sensitive information must never be put into a survey report?
18. Does CMH Resource Survey replace owner interviews and APM?
19. Is the legacy CMH TCO Analysis feature still taught as active on the 2026 console?
20. Why is a canonical asset ID needed if a server has multiple IPs?
21. Does rolling back the application after RDS cutover guarantee data rollback?
22. How does RPO differ from downtime window and RTO?
23. Why can data residency laws and licensing cause a No-Go despite a high readiness score?
24. What cost components must be in a cost model besides ECS/RDS?
25. Should a migration wave be grouped by server size or dependency graph?

**Answer hints:** (1) What exists → fit/risks → execution plan. (2) Misses applications/callers. (3) Observation window too short. (4) No; need purpose/owner. (5) Source/destination, protocol, criticality, evidence, confidence. (6) Local/shared state. (7) IOPS, latency, QPS, network, peak/growth. (8) Route overlap. (9) Outbound NAT IP, inbound callback, DNS/TLS. (10) Server/OS-disk vs database. (11) No; need schema, consistency, app tests. (12) Business logic and privileges. (13) No. (14) Measure change rate and throughput/lag. (15) Secrets, DB schema, SSL, permissions. (16) Batch/rare dependencies exist. (17) Passwords, AccessKeys, PII, keys. (18) No. (19) No, discontinued 2026-04-09. (20) Avoid duplicates. (21) No if target DB already accepted new writes. (22) Data loss limit, planned outage window, recovery time. (23) Hard constraints. (24) Network, backup, dual run, migration tooling, licenses, ops. (25) By dependencies and business criticality.

## 25. Official References

The links below are from the **Alibaba Cloud Documentation Center** and were cross-checked against **2026** content. Verify permissions, features, console paths, editions, regions, and pricing at deployment time. Conclusions in this lesson are **survey/assessment guidance** and do not replace decisions by data owners, security, and project architects.

1. [Cloud Migration Hub — Resource survey](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/resource-research-new) — online/offline IDC survey, other clouds, manual import, and exporting results.
2. [Cloud Migration Hub — Create a migration plan](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/create-a-migration-plan) — organizing migration plans and scope.
3. [Cloud Migration Hub — Merge resources](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/support/merge-resources) — handling duplicate assets caused by different identifiers.
4. [Cloud Migration Hub — Migration tools](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/migration-tools) — CMH integration with SMC, DTS, and other tools.
5. [Cloud Migration Hub — TCO Analysis](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/tco-analysis) — notice that the legacy feature was discontinued on 2026-04-09; do not use old steps.
6. [Server Migration Center — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines) — importing migration sources, migration, and drills.
7. [Server Migration Center — Prepare for server migration](https://www.alibabacloud.com/help/en/smc/user-guide/preparing-for-server-migration) — RAM, snapshots, networking, and backups.
8. [Server Migration Center — What is SMC?](https://www.alibabacloud.com/help/en/smc/product-overview/what-is-smc) — migration sources, intermediate instances, custom images.
9. [Server Migration Center — Migration template](https://www.alibabacloud.com/help/en/smc/user-guide/set-up-migration-templates) — prechecks, network, and incremental migration options.
10. [Data Transmission Service — Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios) — supported engines/sources/targets.
11. [Data Transmission Service — Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task) — schema/full/incremental and switchover.
12. [Data Transmission Service — Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification) — schema/full/incremental verification and limitations.
13. [Data Transmission Service — Configure migration task](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console) — migration assessment/prechecks and connectivity conditions.
14. [Virtual Private Cloud — Connect VPC to IDC/other cloud](https://www.alibabacloud.com/help/en/vpc/connect-vpc-to-local-idc-office-terminal-other-cloud) — VPN, Express Connect, and hybrid.
15. [VPN Gateway — What is VPN Gateway?](https://www.alibabacloud.com/help/en/vpn/product-overview/what-is-vpn-gateway) — site-to-site IPsec and connection structure.
16. [DTS — Connect a data center to VPC via VPN](https://www.alibabacloud.com/help/en/dts/connect-a-data-center-to-a-vpc-using-ipsec-vpn) — non-overlapping CIDRs, routes, and DTS IP allowlists.
17. [CMH — Data center migration scenario](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/getting-started/migrate-resources-from-a-data-center-to-alibaba-cloud) — IDC survey, planning, SMC/DTS.
18. [SMC — FAQs and billing](https://www.alibabacloud.com/help/en/smc/support/faq) — source import conditions, migration network, and intermediate resource fees.

---

**Takeaway:** Successful discovery is not "counting all servers," but **clarifying assets, owners, dependencies, data, risks, performance, and operational constraints**. Only when you have verified **who calls whom, where data lives, what the system must satisfy, and how to recover if migration fails** does the team have a sound basis to choose an Alibaba Cloud architecture and plan safe, measurable, cost-controlled migration waves.
