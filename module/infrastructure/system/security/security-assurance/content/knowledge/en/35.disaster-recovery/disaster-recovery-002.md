# DR Architecture: Designing Verifiable Disaster Recovery Architectures

## Learning Objectives

After this lesson, learners can:

1. Explain **disaster recovery (DR) architecture** and distinguish DR from high availability, backup, business continuity, and incident response.
2. Translate business requirements and Business Impact Analysis (**BIA**) into **RTO, RPO**, service scope, dependencies, and measurable recovery criteria.
3. Choose among **backup and restore, pilot light, warm standby, hot standby, and active-active**, while evaluating the cost, risks, and assurance conditions of each model.
4. Design recovery layers covering data, compute, networking, IAM, encryption keys, DNS, secrets, CI/CD, monitoring, and external dependencies.
5. Analyze data consistency, replication lag, split-brain, failover/failback, ransomware, and recovery from clean points.
6. Build test plans, collect evidence, and reach assurance conclusions based on **security objective → architecture control → test → evidence → finding → retest**.

## 1. What Problem Does DR Architecture Solve?

**DR architecture** is the system structure, failure domains, redundant data, compute capacity, management plane, and switching mechanisms required to **restore service to an acceptable level after a severe incident**. A sound DR architecture must support both restoring **availability** and verifying the **integrity, security, and operability** of the recovered system.

For example, an application cluster and database reside in region A. An outage makes all of region A unavailable. The system has a database replica in region B, but encryption keys, DNS, certificates, container images, and administrative privileges still depend solely on region A. Even though the data may remain intact, the service may not be recoverable. DR architecture must cover the **end-to-end dependency chain**.

In the **SECURITY_SECURITY_ASSURANCE** module, a claim such as "the transaction system can recover within 60 minutes with at most 15 minutes of data loss" is meaningful only when scope, test conditions, timing, and evidence are defined. Having replicas or backups is **evidence that a mechanism exists**, not proof that recovery objectives are met.

### 1.1. Distinguishing Concepts

| Concept | Core Question | Example |
|---|---|---|
| **High availability (HA)** | How does a service withstand common faults with minimal interruption? | Multiple replicas, load balancers, multi-AZ. |
| **Disaster recovery (DR)** | When a large failure domain or operating environment fails, how is recovery performed and how long does it take? | Switching to a standby region/site, restoring databases from a consistent point. |
| **Backup** | Are copies of data or state retained for recovery? | Snapshots, periodic backups, transaction log archives. |
| **Business continuity (BC)** | How do essential business operations continue while systems are unavailable? | Temporary manual processes, service prioritization, customer communications. |
| **Incident response (IR)** | How are security incidents detected, investigated, contained, and eradicated? | Isolating compromised accounts, collecting forensic evidence. |
| **Cyber recovery** | How do we recover from a clean point after an attack that may have corrupted both primary and copies? | Isolated recovery environment, immutable backups, scanning and verifying data before going live. |

**HA does not replace DR.** Multi-AZ can protect against an availability zone failure, but does not automatically handle losing an entire region, logical data deletion, compromised credentials, or destructive actions synchronized across all replicas.

**Backups do not equal recoverability.** Backups must still be readable, have decryption keys, cover sufficient data, be restorable with matching software/dependencies, and meet committed time objectives.

### 1.2. Security Properties During Recovery

| Property | Verification Question in DR |
|---|---|
| **Availability** | Does the system return to providing essential functions within RTO? |
| **Integrity** | Is recovered data consistent, uncorrupted, untampered, and free of duplicate transactions? |
| **Confidentiality** | Are backup data, replicas, secrets, and recovery paths protected from unauthorized access? |
| **Authenticity** | Do artifacts, images, configurations, and backups used for recovery come from trusted sources? |
| **Accountability** | Is there evidence of who triggered failover, which privileges were used, what actions were performed, and when? |
| **Recoverability** | Can dependencies actually be rebuilt and the service confirmed operational post-recovery? |

An architecture that prioritizes recovery time alone while granting overly broad admin privileges or restoring from compromised data can amplify incident impact.

## 2. Starting from BIA, Risk Assessment, and Recovery Objectives

**Business Impact Analysis (BIA)** assesses what happens over time when a business function is disrupted: revenue, customer obligations, safety, operations, legal, reputation, and cascading impacts. BIA outputs help define necessary recovery levels before selecting technology.

### 2.1. RTO, RPO, and Time Boundaries

- **RTO (Recovery Time Objective):** the maximum target duration to restore a defined service or function to an acceptable level after an agreed incident milestone.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, expressed as the time window of unpreserved data at the moment of the incident.
- **MTPD/MAO:** the maximum tolerable period of disruption a business operation can endure as defined by the BIA; often used to check whether RTO aligns with business impact.
- **Recovery validation time:** the time spent verifying data, functionality, security, and transactions before declaring the service recovered; must be included in RTO if RTO criteria require verified functionality.
- **Actual recovery time and actual recovery point:** real measurements from an exercise or incident, compared against objectives.

**RTO and RPO are targets, not automatic outcomes of buying a cloud service.** Milestones must be precisely defined and measured with evidence from an actual recovery.

Example:

| System | Illustrative RTO | Illustrative RPO | What Must Be Clarified |
|---|---:|---:|---|
| Order API | 60 minutes | 15 minutes | What level of functionality is acceptable upon return? |
| Order database | 45 minutes | 5 minutes | Committed data, transaction states, and reconciliation? |
| Daily analytics reports | 24 hours | 24 hours | Can it be reprocessed from upstream sources? |
| Internal IAM/SSO | 30 minutes | Per nature of data | If the IdP is down, who has authority to initiate DR? |

**Numbers are educational examples only**, not universal SLAs. When multiple systems are chained, each component's target must be compatible with the end business function's objective.

### 2.2. Analyzing Dependencies Before Selecting DR

An ordering service typically depends on:

- DNS, TLS certificates, CDN/WAF, API gateways, and network paths to users.
- Compute, container runtime, image registry, schedulers, and configuration.
- Transactional databases, object storage, message brokers, caches.
- IdP/IAM, service accounts, secret managers, KMS, and resource creation permissions.
- Payments, email/SMS, partner systems, and external APIs.
- CI/CD, Infrastructure as Code (IaC), policies, signed artifacts, and registries.
- Logs/metrics/traces, health checks, alerting, and incident coordination systems.

~~~mermaid
flowchart TD
    U["Users"] --> DNS["DNS / Traffic routing"]
    DNS --> EDGE["WAF / Gateway / TLS"]
    EDGE --> APP["Order API"]
    APP --> DB["Transactional database"]
    APP --> MQ["Message broker"]
    APP --> OBJ["Object storage"]
    APP --> AUTH["IAM / Secrets / KMS"]
    MQ --> WORKER["Background workers"]
    WORKER --> PAY["Payment provider"]
    APP --> MON["Logs / Metrics / Alerts"]
    IAC["IaC / Image registry / Policy"] --> APP
    IAC --> DB
~~~

Every arrow is a **dependency to test in a disaster scenario**. Replicating only APP and DB to site B does not ensure site B operates if the gateway, KMS, broker, or admin privileges still belong to a common point of failure.

### 2.3. Threat Model for DR

| Scenario | Impacted Boundary | Design Questions |
|---|---|---|
| Loss of a node or AZ | Compute or intra-region AZ | Does HA handle it adequately, or must DR activate? |
| Loss of entire region/site | Regional infrastructure and part of control services | Does the recovery site have sufficient resources, data, network, IAM, and autonomy? |
| Cloud account compromise | Management plane, delete/modify rights across resources | Are DR backups and accounts outside the attacker's privilege boundary? |
| Ransomware / logical data deletion | Data sources and potentially replicas | Are there clean, isolated, tamper/delete-resistant recovery points? |
| Erroneous application writes | Business logic, replication | Are PITR, event journals, reconciliation, and recovery point decision mechanisms available? |
| DNS / IdP / KMS outage | Shared dependencies | Are switchover paths available and secure when these components fail? |
| Network partition between two sites | Quorum, sync, and routing | Is there a risk of both sites accepting writes causing split-brain? |
| Third-party provider outage | Payment, email, identity federation | How can minimum functionality operate or degrade gracefully? |

Designs must state **protection scope and uncovered cases**. For instance, a multi-region setup within one cloud account may handle regional faults yet still be vulnerable if an attacker compromises the entire account and deletes both regions.

## 3. Common DR Architecture Patterns

### 3.1. Comparing Options

| Pattern | State at Recovery Site | Pros | Cons / Risks |
|---|---|---|---|
| **Backup and restore** | Primarily stores backups; infrastructure may have to be built fresh. | Usually low running cost, simple compute footprint. | Long build/restore time, tool and volume dependent, RPO governed by backup/log archive frequency. |
| **Pilot light** | Keeps minimal components, especially core data and platform; compute mostly off or minimal. | Balances cost and faster rebuild than backup-only. | Must scale and wire dependencies during incident; less tested at real load. |
| **Warm standby** | Application and data environments run at reduced scale. | Can scale up / shift traffic relatively quickly. | Continuous running cost; capacity, state, and config can drift from production. |
| **Hot standby / active-passive** | Recovery site nearly ready with capacity to serve quickly, usually not serving most write traffic. | Fast switchover if all dependencies work. | High cost; complexity in data, DNS, privileges, and monitoring. |
| **Active-active** | Multiple sites actively serve traffic. | Can cut switchover time on site loss, utilizes capacity. | Highest complexity for write consistency, conflicts, idempotency, sessions, and split-brain. |

This is an architectural spectrum, not tiers with **fixed RTO/RPO**. A well-tested warm standby may recover faster than a misconfigured hot standby. **RTO/RPO are confirmed only by detailed design, data completeness, and exercise results**.

### 3.2. Backup and Restore

~~~mermaid
flowchart LR
    P["Primary workload + DB"] --> B["Versioned backup / PITR archive"]
    B --> V["Privilege-separated vault with integrity checks"]
    V --> R["Restore to recovery environment"]
    I["IaC + trusted artifacts"] --> R
    R --> T["Test and open traffic"]
~~~

Key conditions:

- Backups contain all required data parts: DB, objects, configs, schemas, transaction logs, metadata.
- Recovery infrastructure is built from trusted IaC/software images and configurations.
- Decryption keys, vault read permissions, and suitable quotas/capacity exist when primary is down.
- Restoration, consistency, application behavior, and recovery times have been tested at near-realistic scale.
- Backups do not share a delete/modify boundary with environments exposed to compromise.

Suitable when longer downtime is accepted by the BIA or data can be regenerated. For very short RTOs, restoring multi-terabyte databases from backups may be unsuitable.

### 3.3. Pilot Light and Warm Standby

**Pilot light** maintains a core capable of scaling post-incident, such as a DB replica, data platform, and minimal configuration; applications are built or scaled when DR activates.

**Warm standby** keeps applications running at low capacity while keeping data and configs updated. On failover, it must scale, pass load checks, open traffic, and handle backlogs.

Risks to test:

- Are capacity and quotas at site B sufficient when the full primary load shifts over?
- Do node images, registries, artifacts, and dependencies match versions/compatibility?
- Does autoscaling work when the primary region's control plane or APIs fail?
- How caught-up is the data replica? Can it recover consistently?
- Does the standby site share the same security baseline for RBAC, network segmentation, secrets, logging, and policies?

### 3.4. Active-Active

Active-active can run independent services across multiple sites. However, if both sites accept writes to **the same logical data**, consistency, writer ownership, conflict handling, and partition recovery must be designed.

Options include:

- **Single writer per shard/tenant:** each data partition has a designated writer; avoids concurrent writes on the same shard, though writer handoff requires fencing.
- **Multi-writer with conflict resolution:** requires defined data models, event ordering, and conflict rules; not suitable for all financial data.
- **Synchronous replication/quorum:** can reduce loss of acknowledged writes, but increases latency and may reduce availability during partitions.
- **Asynchronous replication:** accepts lag and risk of un-synced writes, requiring reconciliation procedures.

Never claim "RPO = 0" simply by calling an architecture active-active or using replication. Verify **acknowledgment semantics, commit boundaries, durability states, failure domains, and partition behavior**.

## 4. Designing Failure Domains and Recovery Site Independence

### 4.1. True Fault Separation

Separation tiers have distinct properties:

- **Process/node:** protects against single-component faults; does not solve regional failures or shared IAM.
- **Availability zone:** reduces risk of an independent deployment zone failing; may still share regional services.
- **Region/site:** reduces correlated regional infrastructure faults; global service dependencies still require analysis.
- **Cloud account/project/subscription:** can limit admin blast radius and cascading misconfigurations if governance/IAM is properly separated.
- **Different provider/physical facility:** reduces vendor lock-in/dependency, but increases cost and complexity in data, networking, skills, and consistency.

**Two sites are only as independent as their shared dependencies allow.** Two databases in separate regions that use the same secret manager, DNS, KMS, or deployment pipeline running only from the primary region still share a common point of failure.

### 4.2. Recovery Control Plane

Define who executes DR and how when part of the control plane is unavailable:

| Component | Disaster Risk | Design to Verify |
|---|---|---|
| **IAM/SSO** | Responders cannot log in because IdP or federation fails. | Governed break-glass accounts, appropriate MFA/fallback methods, auditing, and authorized login tests. |
| **KMS/keys** | Backups exist but cannot be decrypted at site B. | Keys/permissions at site B, provisioning and technology-specific decryption tests. |
| **Secret manager** | DR workloads cannot fetch authentication credentials. | Independent secrets/rotation/revocation sufficient for secure startup. |
| **IaC/CI/CD** | Infra pipelines cannot run because runners, repos, or approval services fail. | Tested fallback artifacts, tools, permissions, and build workflows. |
| **Container/image registry** | Images cannot be pulled in the recovery region. | Verified artifacts available at site B, permissions, and digest checks. |
| **DNS/traffic manager** | Routes fail to switch, clients cache old IPs. | Zones/records/health, actual TTLs, routing modification capability, and client testing. |
| **Observability** | Unclear whether DR recovered properly; logs are lost. | Site B local monitoring, centralized logging, or fallback channels. |
| **Network/PKI** | Missing VPN, firewalls, certificates, or private endpoints. | Connectivity, internal DNS, CA/certificates, routes, and policies tested. |

For critical recovery functions, **fallback management paths must work during the exact dependency outage they protect against**. A break-glass account that works only through a broken SSO is a false recovery path.

### 4.3. Reducing Security Incident Propagation

If an attacker can delete backups, disable replication, or use primary admin credentials to alter the DR site, the architecture may fail against security incidents.

Risk-driven measures include:

- Separating accounts/projects and roles protecting backups, restricting delete/retention-change privileges.
- Immutable backups or suitable retention lock mechanisms; keeping offline or isolated copies as required.
- Granting least privilege to replication and recovery automation; auditing sensitive operations.
- Retaining multiple point-in-time recovery checkpoints to address delayed detection of corruption/ransomware.
- Building an isolated recovery environment to verify clean sources, persistence, IAM, and artifacts before reconnecting production.
- Separating credentials and secrets between primary and recovery environments where architecture permits.
- Monitoring for disabled backups, replication changes, privilege escalation, and recovery vault actions.

**Replication is not attack-resistant backup.** If an application deletes data, locks records en masse, or malware encrypts files, that bad state can synchronize to the replica.

## 5. Data Architecture: Replication, Backups, and Consistency

Data is usually the hardest part to recover. Specify **data units, commit points, cross-system consistency, and tolerable loss windows**.

### 5.1. Replication and Recovery Points

| Mechanism | Primary Capability | Risks to Evaluate |
|---|---|---|
| **Synchronous replication** | Waits for replica acknowledgment per system semantics before commit/ack. | High latency, quorum dependence, reduced availability on partition; does not guarantee atomicity across all app layers. |
| **Asynchronous replication** | Primary returns success before data is fully transferred/applied at DR. | May lose acknowledged transactions not yet sent to site B; must measure lag and durability. |
| **Periodic snapshot/backup** | Retains point-in-time recovery copies. | Snapshot intervals, consistency state, decryption/restore capability. |
| **Point-in-time recovery (PITR)** | Combines base backup with logs/journals to restore to supported timestamps. | Log archives may have gaps/corruption; slow restore; must verify point consistency. |
| **CDC/event replication** | Streams changes to other systems, supporting rebuilds/read models. | Lost/duplicate/out-of-order events; consumers and schemas may not be compatible. |

**Actual RPO** must be calculated from **the latest consistently recoverable data point**, not merely the replication lag metric shown on a dashboard.

For example, at disruption time **10:00 UTC**, the latest verified consistent recovery point is **09:53 UTC**. Observed time-based data loss is **7 minutes**. If the service RPO is 5 minutes, that recovery **fails** even if the replication monitor reported 30 seconds of lag before the incident.

### 5.2. Application Consistency

An ordering application may have three components:

- A database storing orders and payment statuses.
- A message broker sending payment processing events.
- Object storage holding invoices and attached documents.

If the DB recovers to 10:00 while the queue is at 09:50 and object storage is at 09:57, the system may end up with confirmed orders whose payments were never dispatched, reprocessed messages, or missing documents.

Design for business-level consistency:

- Correlate related changes using transaction IDs and event IDs.
- Use **transactional outbox** or suitable mechanisms to reduce event loss between DB and broker.
- Build **idempotent** consumers with deduplication and replay plans.
- Distinguish transactions acknowledged to customers/partners from those still sitting in queues.
- Reconcile data across DB, objects, ledgers, and external services after recovery.
- Establish procedures for handling transactions within the accepted RPO window and compensating actions when needed.

A **crash-consistent snapshot** can be equivalent to sudden power loss and require journal replay. An **application-consistent snapshot** may require coordinated flush/quiesce or DB backup hooks. Both must be verified for each specific system, not assumed from the snapshot's label.

### 5.3. Split-Brain and Exclusive Write Authority

~~~mermaid
flowchart LR
    A["Site A: primary writer"] <-->|"Replication / health"| B["Site B: standby"]
    A --> Q["Quorum / fencing decision"]
    B --> Q
    Q --> W["Only one valid writer for the same data"]
~~~

When site A stops responding to health checks due to a network outage, A may still be accepting writes from a subset of clients. If site B automatically becomes writer without reliable **fencing/quorum/lease** mechanisms, both sites can diverge.

Specify:

1. Who or what has authority to elect/promote a writer?
2. Before promoting B, is there confirmation that A is prevented from accepting writes?
3. What signals govern decisions when communication is lost and quorum is insufficient?
4. When A returns, how is A prevented from continuing writes before reconciliation?
5. Are reconciliation and conflict resolution performed on failback?

Do not enable automatic failover based solely on a simple health check for data that cannot tolerate concurrent writes. Policy may prioritize consistency over availability; the choice must align with BIA and business risk.

### 5.4. Clean Backups After a Cyber Incident

If the incident involves ransomware, credential compromise, or data sabotage, a replica with the "latest" data may also be infected. DR then requires:

- Estimating **time of compromise** and when data modification began, recognizing exact times may remain unknown.
- Selecting a restore point with sufficient evidence of cleanliness within test scope.
- Building an **isolated recovery environment**, restricting inbound/outbound traffic and old credentials.
- Scanning artifacts/configs, checking persistence, integrity, data, and residual compromise indicators.
- Rotating/revoking relevant credentials; verifying the trust chain of images, IaC, and pipelines.
- Opening connectivity to production only after test results satisfy go/no-go criteria.

A backup that "restored successfully" but contains backdoors or manipulated data **is not a secure recovery**.

## 6. Layered Design for a Recoverable System

### 6.1. Workloads and Infrastructure

- IaC defines required networks, compute, storage, service accounts, policies, and resources.
- Artifacts are pinned by version/digest, with provenance verification and appropriate vulnerability checks.
- Capacity, quotas, IP ranges, and cloud service limits at site B are evaluated.
- Scaling mechanics from pilot light/warm standby to target load are defined, including DB connection limits and broker throughput.
- Application, schema, and data version compatibility during site transitions is verified.
- Rollback commands and post-step state verification exist.

Successful IaC deployment proves only the ability to **create resources**; functional, data, and security tests are still required on the built environment.

### 6.2. Networking, DNS, and Traffic Switching

User access paths may include global traffic managers, DNS, CDNs, API gateways, firewalls, WAFs, ingress, private endpoints, VPNs, and certificates. Switching to site B requires:

- Defining health checks that reflect **real application functionality**, not just an open TCP port.
- Checking TTLs, DNS resolver caching, connection reuse, client retries, and session affinity.
- Ensuring TLS certificates, DNS records, domain validations, routes, and firewalls are ready.
- Controlling cutover to avoid sending write traffic to both sites simultaneously.
- Ensuring new session/identity data and existing sessions are handled per policy.
- Measuring when most clients actually reach the new site, not just when an API returns "DNS update succeeded."

Short TTLs do not guarantee every client switches immediately; some resolvers/clients cache longer or keep persistent connections open. Thus, updating DNS is only one step in measuring RTO.

### 6.3. Identity, Keys, Secrets, and Security Baseline

Secure recoverability requires verifying:

- **Break-glass:** emergency accounts are protected, authorized personnel know how to use them, and usage is audited.
- **KMS:** decryption keys/key IDs, policies, and grants at the recovery site; never assume all keys exist automatically in region B.
- **Secrets:** required copies and issuance/rotation processes, avoiding copying compromised credentials into a clean environment.
- **RBAC/IAM:** least-privilege roles for applications and operators; DR execution accounts lack out-of-scope backup deletion rights.
- **Network isolation:** DR segmentation, default-deny for unneeded traffic; do not temporarily open firewalls and forget to restore rules.
- **Host/container hardening:** images, seccomp, admission policies, logging, anti-malware/EDR as applicable.
- **Audit/monitoring:** failover timestamps, logins, restores, and config changes remain logged even if primary collectors are disrupted.

Never trade away the security baseline for recovery speed through uncontrolled broad permissions. Any emergency exception must have scope, owner, expiration, and a post-recovery removal step.

### 6.4. Monitoring DR Itself

DR architecture monitoring must catch **silent failures**:

- Backup/replication jobs not running, or running without usable output.
- Replication lag exceeding the RPO threshold.
- Backup objects deleted, retention altered, KMS keys unusable, vault read permissions changed.
- Site B cluster lacking capacity/quotas, images, or required secrets.
- DR service deployment/configuration drifting from baseline.
- DNS/certificates/traffic routing becoming invalid.
- Exercises overdue, restore tests failing, or findings left unresolved.

A green dashboard showing "backup success" does not prove you can build the app, decrypt data, reconcile records, and serve users.

## 7. Architecture Example: Order API with 60-Minute RTO and 15-Minute RPO

### 7.1. Context and Scope

Suppose an enterprise runs:

- **Order API** and order-processing workers on Kubernetes.
- **Transactional DB**, message broker, and object storage.
- DNS/gateway, IAM/KMS/secret manager, and monitoring.
- A third-party payment integration.

Per the hypothetical BIA, **basic order creation and lookup** must return within 60 minutes; maximum acceptable loss of committed data is 15 minutes in a single-region loss scenario. Payment transactions require **reconciliation** because an external system may have processed a charge before the internal DB synced.

### 7.2. Selected Model: Warm Standby at Site B

~~~mermaid
flowchart LR
    USERS["Clients"] --> ROUTER["DNS / Global traffic manager"]
    ROUTER --> G1["Gateway A - active"]
    ROUTER -.-> G2["Gateway B - standby"]
    G1 --> APP1["Order API A"]
    G2 --> APP2["Order API B - reduced capacity"]
    APP1 --> DB1["DB A - writer"]
    APP2 --> DB2["DB B - replica"]
    DB1 -->|"Replication + monitored lag"| DB2
    DB1 -->|"Backup + log archive"| VAULT["Protected backup vault"]
    VAULT -.-> DB2
    APP1 --> Q1["Broker A"]
    APP2 --> Q2["Broker B / replay strategy"]
    IAC["Versioned IaC + trusted images"] --> APP1
    IAC --> APP2
    ID["IAM / KMS / Secrets with DR path"] --> APP2
    OBS["Monitoring + audit across sites"] --> G1
    OBS --> G2
~~~

**This diagram illustrates relationships, not an executable configuration.** Normally, A is the writer; B does not accept writes for the same data. Mechanisms ensuring B does not promote while A is still accepting writes must be selected and verified for the specific database.

### 7.3. Illustrative DR Specification

~~~yaml
service: order-platform
scope:
  business_capability: create-and-query-orders
  primary_site: region-a
  recovery_site: region-b
objectives:
  rto_minutes: 60
  rpo_minutes: 15
strategy:
  pattern: warm-standby
  writer_mode: single-writer
  promotion: controlled-with-fencing
  data:
    transactional_db: asynchronous-replica-plus-protected-backup
    object_storage: versioned-replication-plus-restore-tests
    message_broker: durable-events-and-reconciliation
  compute:
    standby_capacity: reduced
    scale_up_required: true
  control_plane:
    independent_recovery_iam_path: required
    restore_key_access: verified
    trusted_artifacts_at_dr_site: required
  observability:
    backup_health: monitored
    replication_lag: monitored
    dr_alert_routing: tested
acceptance:
  core_endpoints: health-create-query-order
  database_consistency: verified
  external_payment_reconciliation: required
  audit_logging_at_dr_site: verified
  rto_and_rpo_evidence: required
~~~

This is a **design specification**, not a Kubernetes or cloud provider schema. Terms like **required** must be translated into controls with owners, tests, and evidence during implementation.

### 7.4. End-to-End RTO Budget

Example planned phases:

| Phase | Budget |
|---|---:|
| Incident detection and assessment | 7 minutes |
| DR activation decision, communications, and authority confirmation | 5 minutes |
| Writer fencing/promotion and resource provisioning | 7 minutes |
| Data recovery/catch-up completion | 15 minutes |
| Application scaling, traffic switching, and route checks | 6 minutes |
| Functional, data, security, and initial reconciliation verification | 10 minutes |
| **Total estimated time** | **50 minutes** |
| **Buffer against 60-minute RTO** | **10 minutes** |

This is a **planning estimate**, not a guaranteed outcome. Exercises must use production-representative data, load, and privilege constraints. If any stage takes longer or detection is delayed, RTO may be missed. A procedure that measures time only from when an operator clicks "failover"—omitting detection and decision time—misreports RTO if the RTO definition starts when service availability is lost.

### 7.5. Checking RPO

Suppose region A fails at **10:00 UTC**. The latest consistent data B recovers is at **09:48 UTC**. Time-based data loss is **12 minutes**; this **meets the 15-minute RPO**, provided committed data up to 09:48 is verified to exist and be consistent post-restore.

If the actual recovery point is **09:42 UTC**, a **18-minute** loss, the result is **FAIL**. Even if dashboards showed low replication lag prior to the incident, that lag figure cannot substitute for a verified recoverable point.

### 7.6. Recovery Steps and Evidence

1. Confirm the incident, supported DR scenario, decision-maker, and RTO start timestamp.
2. Verify site B, key access, backups/replicas, networking, capacity, and management paths meet conditions.
3. Block the old write source using appropriate fencing; if unconfirmable, apply the defined consistency-first policy.
4. Select a safe data point; verify data integrity, readability, and data loss scope.
5. Promote DB / start broker and scale application at site B; verify images, configs, IAM, and schemas.
6. Test order creation/lookup functions; reconcile payment transactions and queues under idempotency rules.
7. Shift traffic with health checks, monitor responses, and verify endpoints from a client perspective.
8. Confirm logging, alerting, IAM, secrets, and policies at site B remain operational.
9. Record recovery timestamps, RTO/RPO pass/fail, gaps, exceptions, and follow-up actions.

## 8. Failover, Failback, and Operating in DR State

### 8.1. Failover Is Not Just Changing DNS

A failover runbook needs:

- **Activation criteria:** functional outage signals, impact scope, disaster type, and data correctness at site B.
- **Decision:** who can activate, when to freeze deployments, contacting dependent teams.
- **Data control:** closing/locking the old writer, choosing recovery point, ensuring consistency before promotion.
- **Infrastructure:** verifying quotas, nodes, images, runtimes, DB, queues, objects, secrets, KMS, and networking.
- **Traffic:** DNS/global traffic routing, health checks, sessions, caches, and sticky clients.
- **Security:** checking privileges, opening/closing temporary permissions, scanning data if a cyber incident is suspected.
- **Validation:** minimum functionality, transaction integrity, performance, monitoring, auditing.
- **Rollback or contingency:** handling failed recovery steps and preventing unauthorized additional writers.

When automating traffic cutover, test **false-positive health check** scenarios. Erroneous automatic promotion can cause more damage than a controlled outage, especially for writable data.

### 8.2. Failback Is a Separate Process

When site A recovers, do not immediately switch traffic back to site A because:

- Data at A may be stale, corrupted, or missing new transactions created at B.
- Queue/event consumers may currently be running at B.
- Configs and schemas may have changed during DR scaling or hotfixes.
- Some clients may still hit B due to caches/connections.
- Permissions, secrets, certificates, and audit settings may have changed during the incident.

Failback procedures should confirm the **new source of truth**, sync/reconcile data, assign write authority, load-test, perform monitored traffic cutover, prepare rollback, and decommission site B's active role only when zero data loss is assured. Staying on B longer may be preferable if failback risk is high.

### 8.3. Degraded Mode Operations

The BIA may permit a documented **degraded mode**, such as allowing order status lookups while blocking writes for the first few minutes. In that case, clearly define:

- Which functions must work to declare "recovered."
- Which data must be strictly consistent and which may tolerate lag.
- Who notifies customers/partners of limitations.
- Criteria to transition from degraded mode to normal service.

Do not count a health endpoint returning 200 as meeting RTO if essential business functions remain unavailable.

## 9. Verifying DR Architecture with Assurance Evidence

### 9.1. Traceability Chain

~~~mermaid
flowchart LR
    R["Threat / BIA"] --> O["RTO, RPO, and security claims"]
    O --> C["DR controls & architecture"]
    C --> T["Test cases / exercise"]
    T --> E["Timestamped evidence"]
    E --> D["PASS / FAIL / INCONCLUSIVE"]
    D --> F["Finding, owner, fix & retest"]
    F --> O
~~~

A claim should be specific, e.g.: **"In a scenario losing region A, Order API restores order creation/lookup in region B within 60 minutes, with committed data loss of at most 15 minutes, while IAM, encryption, audit, and network baselines remain met."**

Do not use generic statements like "DR is in place" as acceptance criteria.

### 9.2. Claim → Test → Evidence Matrix

| Claim | Test and Acceptance Criteria | Evidence |
|---|---|---|
| **C1 — Service RTO meets objective.** | Failover exercise covering all dependencies, verifying essential functions and measuring end-to-end per defined milestones. | Run timeline, timestamps, health, and business transaction results. |
| **C2 — Data RPO meets objective.** | Inject identifiable test transactions before simulated outage; restore and confirm recoverable point. | Commit logs, restore metadata, record IDs, reconciliation reports. |
| **C3 — Restored data is consistent.** | Check foreign keys/constraints, ledger balances, outbox/event dedup, object references, and partner transactions. | Validation queries, counts, appropriate checksums, exception lists. |
| **C4 — Backups remain usable when primary is unavailable.** | Restore from vault in authorized account/site; check keys, permissions, and completeness. | Backup manifests, restore logs, hashes/validation, and IAM/KMS tests. |
| **C5 — No split-brain.** | Exercise network partition or health failures in sandbox; verify fencing and exclusive write authority. | Writer lease/fencing logs, transaction audits, decision records. |
| **C6 — DR preserves security baseline.** | Compare IAM/network/secret/audit/runtime policies at site B against baseline and run negative access tests. | Policy snapshots, audit events, access denial evidence. |
| **C7 — Recovery accounts survive IdP/control plane failure within scope.** | Exercise alternate login and controlled recovery initiation paths. | Runbook execution, authentication/audit records. |
| **C8 — Recovery site has real capacity.** | Run load near essential function levels; measure latency/errors/saturation and dependency limits. | Load tests, autoscaling/quota records, SLO reports. |
| **C9 — Failback causes no lost/duplicate data.** | Exercise returning traffic and writer role; verify sync/reconciliation and rollback rules. | Failback logs, record reconciliation, transaction verification. |
| **C10 — Cyber recovery scenario has a clean point.** | Restore into isolated recovery from selected point; verify integrity, malware/persistence, and permissions before network attach. | Artifact provenance, scan/review, clean-point decision, approval. |

**A passing test is valid only within the executed scope.** A tabletop with diagrams and verbal walkthroughs does not prove RTO; a single DB restore does not prove apps, DNS, IAM, queues, and external integrations work.

### 9.3. Exercise Tiers

| Tier | Content | Evidence and Limitations |
|---|---|---|
| **Tabletop** | Team coordinates simulated incident, reviews decisions and runbooks. | Proves processes and roles are understood; does not prove technical recovery. |
| **Component restore** | Restore a DB/object/config backup in a lab. | Verifies artifacts and component procedures, not end-to-end. |
| **Service recovery** | Provision app, data, and main dependencies at site B. | Tests functionality and service provisioning duration. |
| **Failover exercise** | Shift read/write traffic in a controlled manner and measure live. | Closer to RTO/RPO goals; must define load, scope, and environment. |
| **Full-region / cyber recovery exercise** | Simulate losing an entire site or account compromise within safety bounds. | Tests dependencies, decisions, security, data, and people end-to-end. |
| **Failback exercise** | Resync and switch writer/traffic back to intended state. | Verifies reconciliation, split-brain prevention, and rollback. |

Potentially disruptive tests must have clear environments, scope, and approvals; use test/sandbox data or controlled canaries when appropriate. Testing must not trade off production safety if assurance objectives can be achieved with lower-impact methods.

### 9.4. Result Classification

- **PASS:** all mandatory criteria within test scope passed with evidence.
- **FAIL:** valid test but critical criteria failed (e.g., RPO exceeded, backup could not be decrypted).
- **INCONCLUSIVE:** insufficient data to conclude (e.g., unsynchronized clocks, test runner crashed, transaction markers not recorded).
- **NOT RUN:** required test not yet executed; must state reason and target date.
- **EXCEPTION/WAIVER:** risk conditionally accepted by an authorized party; never substituted with a PASS label.

All non-passing or unassessed outcomes require **findings, severity, owner, deadline, remediation plan, and retest**.

## 10. Collecting Evidence for an Exercise

An evidence package may include:

~~~text
assurance/disaster-recovery/order-platform/
  bia-and-scope.md
  dependency-inventory.csv
  architecture-decision-record.md
  dr-contract.yaml
  threat-model-and-risks.md
  exercise-2026-11-28/
    exercise-scope-and-approval.md
    architecture-and-versions.json
    backup-and-replication-health.json
    identity-kms-secret-checks.json
    source-commit-markers.jsonl
    recovery-point-validation.json
    runbook-execution-timeline.csv
    fencing-and-writer-state.json
    traffic-switch-and-client-checks.csv
    business-functional-tests.json
    data-reconciliation-report.csv
    security-baseline-results.json
    monitoring-and-audit-evidence.json
    failback-results.md
    gaps-and-exceptions.md
    reviewer-decision.md
~~~

This structure is **illustrative**. Specific evidence depends on systems, tooling, and data protection policies.

Each test needs sufficient metadata for traceability:

- **Exercise ID, test case ID, scope:** system, region, account, tenant, dataset, and incident type.
- **Design and versions:** IaC commit, image digest, DB engine, backup config, network/IAM policies, runbook.
- **Timestamps:** when service lost functionality, detection/decision times, each failover step, and verified recovery; use UTC or offset timestamps.
- **Data and results:** transaction markers, proven recovery point, functional, security, consistency, and load results.
- **Evidence provenance:** raw logs or extracts with provenance, links to source systems, integrity check results, and sensitive data handling.
- **Accountability:** operator, reviewer, approver, and finding assignee.
- **Limitations:** differences between test and production conditions, untested dependencies, incomplete data, clock assumptions, and unverified results.

Do not put secrets, tokens, or unprotected customer data into DR reports. Store them in repositories with appropriate access controls, integrity/auditing, and retention per policy.

## 11. Measuring DR and Continuous Tracking

### 11.1. Metrics to Manage

| Metric | Definition | Conditions for Accurate Interpretation |
|---|---|---|
| **Achieved RTO** | Time service meets recovery criteria minus defined incident start milestone. | Must include required functional and quality verification steps. |
| **Achieved RPO** | Outage/write-stop time per definition minus latest consistently recovered data point. | Needs commit markers/restore validation; accurate clocks and semantics. |
| **Backup success & restore success** | Jobs succeeding and test restores succeeding, over valid runs. | Backup success cannot substitute for restore success. |
| **Replication lag / freshness** | Delay between source and copy per storage mechanism. | Indicator only; does not equal achieved RPO. |
| **Recovery capacity readiness** | Actual resources/quotas available during failover relative to demand. | Requires load testing, not just capacity inventory. |
| **Dependency readiness** | Percentage of mandatory dependencies with verified recovery paths. | Denominator must come from an up-to-date dependency inventory. |
| **Security control continuity** | Essential security controls verified passing in DR / total controls in scope. | Must cover IAM, secrets, networking, logging, hardening. |
| **Exercise coverage/freshness** | Percentage of priority risk scenarios exercised within defined cadence. | Must distinguish tabletop from full failover. |
| **Unresolved DR findings** | Count of unmet items, aging, severity, and owners. | Few findings does not guarantee no blind spots. |

Averaged RTO/RPO can mask failing runs. Track **individual executions**, threshold breaches, and system context.

### 11.2. Triggers Requiring Architecture Re-Verification

- Adding apps/services, migrating data to new datastores or regions.
- Significant increases in volume, throughput, tenant count, or stricter RTO/RPO requirements.
- Changing replication, backup policies, KMS, key rotation, IAM, or DNS.
- Switching clusters, CNIs, cloud providers, container registries, or build pipelines.
- Modifying DB schemas, message contracts, or event replay/consumer logic.
- Incidents/ransomware revealing propagation risk to replicas or backups.
- Changes in DR on-call staff, service providers, or approval workflows.
- Failed exercises or gaps found during audits.

DR architecture is an **operational capability that must be maintained**, not a diagram signed off once and forgotten.

## 12. Responsibilities, Changes, and Runbooks

| Role | Responsibility |
|---|---|
| **Business owner** | Defines critical services, acceptable RTO/RPO, minimum functionality, and impact. |
| **Architecture/platform team** | Designs failure domains, infrastructure, networking, compute, capacity, automation, and dependencies. |
| **Data owner/DBA** | Selects replication/backups, consistency, restores, reconciliation, and data point verification. |
| **Security/IAM team** | Ensures isolation, recovery privileges, backup vaults, KMS, secrets, and clean verification post-attack. |
| **Incident commander/DR lead** | Activates DR, coordinates execution, makes go/no-go decisions, and manages communications. |
| **Service/application team** | Ensures functionality, schemas, transactions, queues, and apps run at the new site. |
| **Security assurance/auditor** | Verifies claims, test evidence, results, and gap remediation. |
| **Risk owner** | Approves residual risks, exceptions, and BIA alignment decisions. |

Runbooks must remain usable under pressure, when communication channels fail, or when key personnel are unavailable. Ensure documentation and recovery credentials have **secure access paths independent** of systems that may fail. High-risk steps such as writer promotion, routing changes, resource deletion, or privilege revocation require clear owners, stop conditions, and rollback capabilities.

## 13. Common Mistakes

1. **"Multi-AZ is DR for all disasters."** It can mitigate single-AZ faults, but does not address all regional failures, account compromise, or corruption.
2. **"Having a replica means RPO is 0."** Asynchronous replicas have lag and may lack durability; replication also propagates destructive deletions.
3. **"Backup succeeded means we can restore."** Decryption keys, permissions, data completeness, restore throughput, and app behavior remain untested.
4. **"We only need the DB in another region."** Applications still need IAM, DNS, gateways, brokers, secrets, registries, networking, and monitoring.
5. **"RTO is just booting server B."** Must include detection, decisions, data integrity, routing, and business functions per contract.
6. **"Healthy means recovered."** TCP/HTTP health checks can pass even when order creation or payment processing is broken.
7. **"Letting both sites accept writes increases availability for free."** Easily causes split-brain, conflicts, and data corruption without a consistency model.
8. **"The DR site can share global admin privileges without extra controls."** Attackers can destroy both sites and the vault.
9. **"Reusing credentials from a compromised environment speeds up recovery."** May bring the attacker into the new environment and cause reinfection.
10. **"A tabletop exercise proves RTO."** Tabletops only test coordination and runbook understanding; actual restore tests must measure timing.
11. **"Immediately switch back to the old primary after failover."** Failback requires data synchronization, writer checks, and preventing transaction rollback.
12. **"Passing one test is enough."** Volumes, code, data, dependencies, IAM, and operators change continuously.

## 14. Case Exercise

An e-commerce platform has a 30-minute RTO and a 5-minute RPO. Current architecture consists of two availability zones in the same region, an asynchronous DB replica in another region, and once-daily backups. The standby site lacks KMS keys to decrypt snapshots, the secret manager resides in primary, DNS is switched manually, and the image registry exists only in primary. The project team reports "DR ready" because the DB dashboard shows replication lag under 30 seconds.

**Analysis Requirements:**

1. Identify at least six common points of failure or missing dependencies preventing recovery at the standby site.
2. Explain why 30-second replication lag does not prove a 5-minute RPO.
3. Propose priority controls for KMS, secrets, registry, DNS, data consistency, permissions, and protecting backups against corruption/ransomware.
4. Write a short test plan covering consistent recovery point restore, functional failover, achieved RTO/RPO measurement, negative IAM testing, and audit verification at site B.
5. If the exercise takes 47 minutes to restore order creation and the recovered data point is 8 minutes before the incident, assign verdicts for RTO and RPO.
6. Propose at least one way to prevent split-brain and how to reconcile transactions before failback.

**Assessment Hint:** 47-minute RTO exceeds the 30-minute target → **FAIL**; 8-minute RPO exceeds 5 minutes → **FAIL**. Do not alter criteria to turn results into PASS; create findings with owners, remediation plans, and retests.

## 15. DR Architecture Review Checklist

- [ ] BIA defines business functions, disruption tolerance, and data loss tolerance.
- [ ] RTO/RPO specify scope, start/end milestones, and concrete measurement criteria.
- [ ] Threat model covers regional outages, control-plane outages, corruption, ransomware, and compromised privileges.
- [ ] Dependency inventory covers app, DB, objects, broker, DNS, IAM, KMS, secrets, network, registry, monitoring, and third parties.
- [ ] Backup/pilot light/warm/hot/active-active model fits objectives with documented rationale.
- [ ] Failure domains and DR administrative privileges are separated commensurate with risk.
- [ ] Backups, PITR, replicas, retention, keys, and restore capability have been tested.
- [ ] Restored data points are proven consistent, with reconciliation procedures.
- [ ] Mechanisms exist for writer designation/fencing, split-brain handling, and failback.
- [ ] Capacity, quotas, artifacts, IaC, IAM, secrets, TLS/DNS, and routes at DR are verified.
- [ ] Observability and logs/audits continue operating during and after failover.
- [ ] Cyber recovery includes recovering from a clean point and isolating attackers when needed.
- [ ] Runbooks define owners, decision authority, go/no-go criteria, rollback, and contacts.
- [ ] Multi-tier tests exist, including real recovery drills and end-to-end measurement when required by claims.
- [ ] Evidence preserves versions, timestamps, scope, recovery points, business, security, consistency results, and reviewers.
- [ ] FAIL/INCONCLUSIVE/exceptions are recorded as findings and retested after remediation.
- [ ] Re-exercise schedule exists when architecture, data, technology, or risks change.

## 16. Self-Assessment Questions

1. Why are multi-AZ, backups, and DR not three names for the same mechanism?
2. Is a site B containing a DB replica without KMS keys considered capable of recovery? What should be tested?
3. Why should achieved RPO be based on consistently recoverable data rather than looking solely at replication lag?
4. When a network partition causes both sites to think they are primary, what controls prevent concurrent writes?
5. Why might an active-active system still fail data preservation requirements for financial transactions?
6. Why might well-replicated data still be unsafe to restore after ransomware?
7. If switching DNS takes only 30 seconds but the application takes 20 minutes to finish processing transactions, how should RTO be measured?
8. Why does failback require its own testing and decision record?
9. What evidence proves the security baseline at the DR site remains effective when the primary environment is compromised?
10. Pick a familiar system and write a brief BIA, dependency diagram, DR strategy, and five test cases with PASS/FAIL criteria.

**Key Takeaway:** DR architecture is the ability to restore **a complete business service with consistent data and verifiable security**. The presence of backups, replicas, or a second region is only the first step; security assurance requires clear RTO/RPO objectives, separated failure domains and admin privileges, failover/failback testing, data validation, security observability, and sufficient evidence for an independent reviewer to determine what passes and what fails.
