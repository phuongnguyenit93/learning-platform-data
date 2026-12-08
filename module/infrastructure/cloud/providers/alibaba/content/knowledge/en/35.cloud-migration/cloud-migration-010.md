# Migration Rollback and Controlled Legacy Infrastructure Decommissioning

Migrating systems to Alibaba Cloud does not end when DNS is flipped or when a migration job reports **Completed**. Once users start writing data into the new system, reverting to the old environment can cause **lost orders, duplicate transactions, inventory discrepancies, or split data sources**. Conversely, keeping old infrastructure running too long forces the enterprise to pay double, maintain accounts, and patch security across two environments while raising the risk of misrouted traffic.

This lesson belongs to the **Migrating Systems to Alibaba Cloud** chapter of the `CLOUD_PROVIDERS_ALIBABA` module. Learners apply knowledge of accounts and RAM, VPC, ECS, OSS, ApsaraDB RDS, ACK, event integration, operational observability, and cost optimization to design a **measurable cutover, conditional rollback, and gate-controlled decommissioning of legacy infrastructure**.

**Distinguishing three concepts:**

- **Cutover:** shifting applications, users, or the primary write authority to the target Alibaba Cloud system.
- **Rollback:** restoring serving state on the pre-change system. Rollback may involve merely switching app versions or routes; once a database accepts new writes, **rollback is also a data consistency problem**.
- **Decommission:** disabling use, revoking permissions, archiving evidence, and only then releasing unneeded source infrastructure following approval and retention rules.

> **Core principle:** keep a single authoritative data writer at any point in time, verify the rollback path *before* shifting traffic, and never tear down old infrastructure without proof of target stability, tested backups/restores, and accountable sign-off.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **application/traffic** rollback from **database, object storage, and side-effect** rollback.
2. Define **reversibility** milestones, RPO/RTO, point of no return, rollback windows, go/no-go criteria, and one-way write locking.
3. Build a cutover workflow from source to ECS/ACK, RDS, OSS, and ALB on Alibaba Cloud with monitoring and data checkpoints.
4. Correctly use **Server Migration Center (SMC)** and **Data Transmission Service (DTS)** mechanisms; understand incremental migration and reverse migration/synchronization.
5. Design DNS/GTM/ALB, session, job, and external integration transitions to minimize impact and prevent split-brain.
6. Author rollback runbooks for failures at different stages, including after data has been written to the target.
7. Plan phased legacy decommissioning: observation, isolation, permission revocation, archiving, release/disposal, and cost verification.
8. Rehearse recovery, prove data correctness, and execute auditable sign-offs.

## 1. Migration Scenario: From Legacy System to Alibaba Cloud

Assume an e-commerce platform operates in an old data center with:

- Linux VMs running `gateway`, `order-service`, and `payment-service` (Spring Boot).
- Self-managed MySQL database, object/file server, and an order queue.
- Public DNS, old load balancer, TLS certificates, scheduled jobs, and partner webhooks.
- Internal dependencies like SMTP, Identity Provider, invoicing system, and ERP.

Target system on Alibaba Cloud:

- `ALB` receives traffic; `ACK` or `ECS` runs applications.
- `ApsaraDB RDS for MySQL` holds transactional data; `OSS` holds files/images/invoices.
- `DTS` migrates schema/full/incremental data where source type and engine are supported.
- `SMC` creates ECS images or migrates servers when preserving OS/application runtimes.
- `CloudMonitor`, `ARMS`, `SLS`, and `ActionTrail` monitor resources, requests, traces, logs, and admin actions.
- `Cloud Backup`/snapshots, RAM/KMS/VPC, and dedicated backups protect recoverability.

~~~mermaid
flowchart LR
  U[Client / Web / Mobile] --> D[DNS or GTM]
  D --> OLD[Old LB and old apps]
  D --> NEW[Alibaba Cloud ALB / ACK / ECS]
  OLD --> ODB[(Source MySQL)]
  OLD --> OF[(Old files / objects)]
  NEW --> NDB[(ApsaraDB RDS)]
  NEW --> NF[(OSS)]
  ODB -->|DTS forward incremental| NDB
  NDB -. DTS reverse when configured .-> ODB
  OF -->|Copy / delta sync| NF
  SMC[SMC image migration] -. migrate VM .-> NEW
  OBS[CloudMonitor / ARMS / SLS] -. SLI .-> NEW
  OBS -. observe .-> OLD
~~~

The diagram shows both DTS directions to **explain the options**, **not to imply enabling two bidirectional streams simultaneously without conditions**. The primary writer must be controlled; deploy reverse streams only at the right moment per DTS-supported designs and pre-testing. If both sides write uncoordinatedly, CDC cannot resolve application conflicts on its own.

### 1.1. Ownership and Accountability

| Role | Pre-Cutover Duties | Rollback / Decommission Duties |
|---|---|---|
| **Incident Commander / Migration lead** | Confirm go/no-go, maintenance window, and rollback cutoff. | Issue stop, rollback/roll-forward orders, status updates, and sign-offs. |
| **Application owner** | Lock release, health checks, idempotency, client configs. | Verify APIs, user workflows, and side effects after rerouting. |
| **DBA / Data owner** | DTS tasks, schema mapping, CDC lag, backups, write freeze. | Govern single writer, reverse sync, data reconciliation, and integrity. |
| **Network/DNS owner** | VPC, VPN/Express Connect, ALB, DNS/GTM, firewalls. | Shift traffic under monitoring, prevent split traffic, clean old routes. |
| **Security/IAM** | Roles, secrets, encryption, TLS, and audit. | Revoke source rights, verify zero credentials remain in use. |
| **Operations/SRE** | ARMS/SLS dashboards, alerting, rollback rehearsals. | Post-cutover monitoring, runbooks, and evidence preservation. |
| **FinOps/Asset owner** | Old cost baseline and new infrastructure budget. | Verify old resources stop billing and contracts close on time. |
| **Business/Product owner** | Accept downtime, RPO/RTO, business testing. | Approve any data-loss risk and sign off migration closure. |

One person may wear multiple hats in smaller teams, but **someone with permission to delete databases/backups should not unilaterally decide acceptable data loss**. Rollback after new writes is both a business and technical decision.

## 2. Rollback Capability Map: Which Resources Can Revert?

### 2.1. Classifying Data and Side Effects

| Component | Before Target Receives Writes | After Target Receives Writes | Rollback Conditions |
|---|---|---|---|
| **Stateless ECS/ACK apps** | Can revert to old image/config/release. | Can roll back code/routes, provided schema and generated data remain compatible. | Old release still runs; secrets/certs and API contracts compatible. |
| **RDS/MySQL** | Old source keeps authoritative data, backups, and forward CDC suffices. | New data may exist only at target. | Valid reverse incremental sync or approved replay/reconciliation workflow. |
| **OSS/files** | Source files intact, delta copy verified. | Newly uploaded/deleted/updated files may exist only in OSS. | Controlled reverse sync, manifests/checksums, versioning, or explicit mapping. |
| **Queues/events** | No new events yet or old consumers remain authoritative. | Messages partially processed at target; might replay on rollback. | Event IDs/idempotency, DLQ/replay plan, checkpoints/offsets, and owners. |
| **Payments/partners** | Old system continues managing side effects. | External transactions finalized; **cannot be "undone" via DNS**. | Reconcile with provider, never re-charge; business compensation if needed. |
| **DNS/ALB routing** | Point back to old endpoint while old stays healthy. | Some clients still cache new endpoint; sessions/tokens split across both. | Drain/TTL/connection handling; never assume instant network-wide cutover. |
| **Schema migrations** | Old schema has no breaking changes yet. | Target schema may break the old app version. | Expand/contract migrations, schema-compatibility tests, or approved DB restore plan. |
| **External callbacks/jobs** | Old webhook/job paths still operational. | Callbacks registered on new env or already processed there. | Routing, credentials, webhook ownership, dedup/replay, and schedule control. |

**Keeping the old VM alive is not sufficient proof of rollback readiness.** You can roll back app code without being able to roll back payment state, database records, or webhooks. Conversely, for issues that do not corrupt data (such as a bad ALB health check), fixing at the target and **rolling forward** is often safer than reverting the entire system.

### 2.2. RPO, RTO, and Rollback Window

- **RPO:** maximum data loss acceptable during recovery. For payments/orders, expectations are typically very tight; obtain targets from business owners rather than inventing them.
- **RTO:** maximum time to restore service, including fault detection, decision-making, traffic switching, data handling, and validation.
- **Rollback window:** how long the old system remains kept in a state *able to accept traffic and valid data writes*; **not synonymous with backup retention**.
- **Point of no return:** the time or event when the originally planned rollback stops being valid—such as breaking schema changes, expired binlogs for reverse CDC, deleting source DB, rotating keys so source can no longer decrypt data, or writing to target without a reverse data path.

Rollback readiness decays over time. Keeping old servers around for 14 days **does not guarantee** rollback on day 10 if reverse DTS stopped on day 2.

### 2.3. Migration State Model

~~~mermaid
stateDiagram-v2
  [*] --> PREPARED
  PREPARED --> REHEARSED: Restore + cutover/rollback tested
  REHEARSED --> FROZEN: Freeze changes, prep write freeze
  FROZEN --> CUTTING_OVER: Stop source writes, wait CDC
  CUTTING_OVER --> PROBATION: Shift traffic; target is single writer
  CUTTING_OVER --> ROLLED_BACK: Zero new writes, revert to source
  PROBATION --> ROLLED_BACK: Freeze target writes + reverse reconcile
  PROBATION --> ACCEPTED: Meets SLO/reconciliation in observation window
  ACCEPTED --> QUARANTINED: Disable legacy traffic and source writes
  QUARANTINED --> DECOMMISSIONED: Approvals, backups, retention, proof met
  ROLLED_BACK --> PREPARED: Fix root cause and reschedule
  DECOMMISSIONED --> [*]
~~~

These states are a **recommended governance workflow**, not a built-in DTS/SMC state machine. In production, track state in change tickets with clear owners rather than a local file on a CI runner that can vanish on restart.

## 3. Pre-Cutover Go/No-Go Decision

A migration requires **quantitative** criteria and formal approval. Never switch traffic just because a copy progress bar reached 100%.

### 3.1. Minimum Verification Matrix

| Item | Pre-GO Evidence | If Unmet |
|---|---|---|
| **Inventory & dependencies** | List of domains, backends, DBs, OSS, queues, certs, secrets, scheduled jobs, IP allowlists, and callbacks. | NO-GO: fill gaps and verify connectivity. |
| **Data consistency** | Full load done, incremental DTS stable, scoped counts/key samples/checksums verified; zero skipped tables. | NO-GO: reconcile and fix mapping/CDC. |
| **Write freeze** | Verified plan to stop writes from web, batch, cron, queue consumers, admin/APIs, and connectors. | NO-GO if single writer cannot be guaranteed. |
| **Data rollback** | Reverse CDC/task or backup/replay rehearsed on real engine/schema; source state preserved beforehand. | NO-GO for critical transactions. |
| **Target infra** | ECS/ACK ready, RDS connections/capacity adequate, OSS policies, ALB healthy, VPC/DNS/SSL active. | NO-GO; fix target in staging. |
| **Capacity & quotas** | CPU/RAM, RDS/API limits, scaling policies, peak budget, partner links sufficient. | NO-GO or reduce scope. |
| **Monitoring** | SLIs/SLOs, synthetic probes, ARMS/CloudMonitor/SLS dashboards, alert receivers, and no-data alerts. | NO-GO if blind to impact. |
| **Runbooks** | Cutover, rollback, freeze, and decommission runbooks with owners, access, and lab-tested commands. | NO-GO without safe procedures. |
| **Backups & security** | Source/target backups, restore tests, least-privilege RAM, ActionTrail, KMS/key access, incident escalation. | NO-GO if data is unprotected. |
| **Business** | Maintenance window, customer messaging, acceptable RPO loss, and stuck-order handling approved. | NO-GO without risk sign-off. |

### 3.2. Sample GO/NO-GO Form

~~~yaml
# Illustrative GOVERNANCE schema; not an Alibaba Cloud API config.
migration:
  change_id: "CHG-LAB-2026-01129"
  service: "shop-platform"
  source: "on-premises-vm-and-mysql"
  destination: "alibaba-cloud-ack-rds-oss"
  target_region: "ap-southeast-1"
  cutover_window_utc: "2026-12-05T01:00:00Z/2026-12-05T03:00:00Z"
  business_owner: "shop-product-owner"
  migration_lead: "platform-sre"
  db_owner: "database-team"
  objectives:
    rpo_minutes: 0
    rto_minutes: 60
    max_error_rate_percent: 1.0
  prerequisites:
    source_backup_restored_in_lab: true
    reverse_cdc_tested: true
    source_write_freeze_tested: true
    target_smoke_test_passed: true
    monitoring_and_alert_routing_passed: true
    rollback_owner_available: true
  decision: "GO" # Confirmed by authorized human approver
  rollback_deadline_utc: "2026-12-05T02:30:00Z"
  evidence: ["<approved-dashboard>", "<test-report>", "<change-record>"]
~~~

Values are illustrative. `rpo_minutes: 0` is a **business goal**, not an automatic zero-loss guarantee; prove it via write freezes and sync/reconciliation. Never set `reverse_cdc_tested: true` unless reverse CDC was genuinely tested safely.

### 3.3. Choosing Canary, Blue/Green, or Full Cutover

- **Read-only canary:** route a small share of **read-only** traffic to target to test the path without creating new source-of-truth state.
- **Blue/green with shared DB:** gradually shift traffic between old/new apps sharing **one governed DB**, if APIs, schemas, networking, and data access permit. App rollback is simpler, though shared-DB risk needs review.
- **Two DBs with CDC:** splitting **write** traffic across two systems with independent DBs is hard; never assume a "10% write canary" is harmless without a single primary DB or an approved multi-writer architecture.
- **Per-domain/tenant cutover:** viable when data is cleanly partitioned with clear per-tenant ownership and safeguards against both sides accepting writes for the same tenant.
- **Big-bang:** sometimes unavoidable when DB writers cannot be split; requires a maintenance window and tested rollback, not treated as an ideal default.

**Principle:** if you cannot prove each order has only one authoritative writer, avoid traffic splitting on write endpoints with side effects.

## 4. Cutover and Data Rollback with DTS

### 4.1. DTS Is a Data Stream, Not a Time Machine

Alibaba Cloud **Data Transmission Service (DTS)** supports multiple database migration/sync models, including schema, full data, and incremental data per published source/target compatibility. For source MySQL and target ApsaraDB RDS for MySQL, the typical flow is:

1. Migrate compatible schemas and initial data.
2. Sync incremental changes from binlog/CDC while the app continues running at source.
3. Freeze source writes and wait for all final changes to land at target.
4. Switch the app to write at target.
5. If rolling back **after target received new writes**, you need a **reverse** path from target back to source or approved reconciliation/replay.

Never assume an **existing DTS task** automatically creates a reverse stream. **Data migration**, **data synchronization**, and **two-way synchronization** are distinct features/workflows; never turn on opposing streams without checking instance types, schemas, key conflicts, and engine versions. DTS docs warn that writes outside DTS into the **destination database while migration runs** can overwrite or collide with data. Write flows must be strictly governed.

### 4.2. Cutover Following Official Guidance

Alibaba Cloud's `DTS – Switch workloads` doc (updated Oct 2026) outlines the standard sequence applicable in supported scenarios:

~~~mermaid
sequenceDiagram
    participant A as Old App
    participant S as Source DB
    participant F as DTS forward
    participant T as Target RDS
    participant R as DTS reverse
    participant N as New App
    Note over A,T: Before cutover: SOURCE is sole writer
    A->>S: Production transactions
    S-->>F: Binlog / CDC
    F->>T: Apply changes
    Note over A,S: Enable maintenance, stop writes, drain transactions
    Note over F,T: Wait for stable latency = 0 / validate
    Note over F: Pause forward migration per procedure
    Note over R,T: Create reverse incremental from TARGET to SOURCE
    T-->>R: New target changes post-cutover
    R->>S: Apply reverse changes
    Note over N,T: Switch app to TARGET; TARGET is sole writer
    N->>T: New transactions
    Note over S,T: Old app stays blocked from writing; target has new writes
~~~

**Step-by-step execution checklist:**

1. **Before maintenance:** confirm DTS is in incremental migration; inspect delay, error events, database/table lists, and schema mappings. Cutover docs use `< 5 seconds` latency as an initial benchmark, though **that alone is not enough to open target writes**.
2. **Stop source writes:** block data-creating/editing APIs, background jobs, scheduled imports, admin tools, queue consumers, webhooks/ETL, and direct DB writers. A frontend maintenance page **cannot stop** an internal service still writing.
3. **Check DB sessions:** on MySQL, inspect `SHOW FULL PROCESSLIST` or `SHOW PROCESSLIST` with an authorized account to check active sessions/transactions per policy. This is supporting evidence paired with app- and privilege-level controls.
4. **Wait for DTS catch-up:** current guidance requires waiting for `0 milliseconds` latency plus **1–3 minutes** to ensure it is not a transient zero; review error logs, row counts, and checksum/diff validations.
5. **Pause original migration:** once target data is consistent, pause the task via the supported **DTS UI and state**. Docs warn **against resuming a paused task**, as doing so once target accepts writes causes data inconsistency.
6. **Configure reverse migration:** while apps remain stopped, prepare DB accounts/networking and create a **new task from target RDS back to source DB**, selecting **incremental data migration only** per rollback guidance; verify `Running` status, permissions, and lag. Source DB may need to allow writes from reverse DTS—**never** re-enable old application writers.
7. **Switch applications:** update connection endpoints/configs/secrets so the new app writes **solely to target RDS**. Resume traffic/jobs in sequence while watching DB errors, consumer lag, and real transactions.
8. **Maintain the reverse task** through the rollback window, ensuring replication backlogs stay bounded and source data remains ready to resume traffic if needed.
9. **After observation and sign-off:** stop/release unused DTS tasks, revoke high-privilege DB accounts, and clean up temporary connections/roles.

Older docs sometimes name statuses `Undelayed` and actions `Pause`/`Stop` differently. **Verify exact labels on your live DTS instance/console version.** `Stop` may move a task to `Completed` where it cannot resume, unlike **Pause** used in rollback-preserving workflows. Never click Stop/Terminate solely because progress hit 100% if unapproved by the runbook.

### 4.3. Strictly One Writer: Guardrails Against Split-Brain

The old app stopping external DNS requests does not prove the source DB sees zero writes. Inventory and lock down all write paths:

| Write Path | Recommended Control |
|---|---|
| Public API | Maintenance mode/feature flag; block POST/PUT/PATCH/DELETE except special semantics without accidentally blocking health endpoints. |
| Internal APIs | Pause workers and service-to-service writes to source; update network/role allowlists as appropriate. |
| Queue consumers | Pause consumers/checkpoint offsets; block replay during switchover. |
| Cron/batch/ETL | Disable schedules per change ID; record state and last successful watermark. |
| Admin tools/BI | Block batch imports and direct data edits; enforce read-only accounts. |
| Webhooks and partners | Buffer in a queue/relay or return temporary error per contract; avoid dropping or duplicating callbacks. |
| DTS and CDC | Verify apply direction, status, and who can stop/resume tasks. |
| External payments | Allow only one component to trigger side effects; use idempotency and status queries. |

**At any moment, only one primary database accepts application writes.** During reverse sync, the source DB may accept **writes from reverse DTS** while rejecting writes from the old app. If the legacy app quietly keeps writing to source, two truths emerge, causing primary key conflicts, overwrites, or missing records. If split-brain is detected, **halt all writers immediately and escalate to DBAs** rather than hoping bidirectional sync merges them.

### 4.4. Rollback When Target Already Has New Transactions

Suppose migration shifted traffic at 01:00, an app bug surfaced at 01:20, and target RDS already recorded 3,000 new orders in those 20 minutes. Simply flipping DNS back to the old server makes those 3,000 orders **disappear for users**, even though they sit in target RDS.

**Safe procedure:**

1. IC declares a write freeze on the **target** (feature flags, queue/batch pause, endpoint restrictions, drain transactions). Never open writes on the old app first.
2. DBAs verify the **reverse task** is healthy, binlogs/CDC intact, schemas compatible, and zero non-DTS writers hit source.
3. Wait for reverse replication lag to hit target (ideally stable 0 where measurable), reconciling **transaction watermarks**, batch IDs, new record counts, and critical tables—not just glancing at a "Running" badge.
4. For financial operations, pull authoritative third-party payment transaction IDs/side effects. Ensure rollback never re-charges, re-invoices, or duplicates emails.
5. Record the **cutback point**, traffic-switch plan, and expected outcome; DBA/Data owner confirms zero divergence beyond RPO.
6. Point the app back to the **source DB** (running a compatible app version) and switch routes/DNS/ALB; reopen source writes only once traffic and pools stabilize.
7. Monitor clients still caching the new endpoint; keep the target app in read-only or maintenance so it **never** accepts writes.
8. Verify user journeys, order counts/IDs, sample checksums, latency, error rate, realized RPO, and post-rollback queue/event control.

If the reverse task **cannot catch up, was not configured, or is unsupported**, evaluate **roll-forward** (fixing at target) or **controlled restore/replay** of source data. Any rollback losing new data requires an **explicit business-owner decision**, reporting exact loss scope and notification obligations if applicable.

### 4.5. Schemas, Foreign Keys, Sequences, and Non-DB Data

Reverse CDC does not solve every conflict:

- **Incompatible schemas:** target gained new columns/types, triggers, or stored procedures absent at source; reverse sync may fail to apply new rows.
- **Primary key/unique constraints:** dual writers or stale data can collide.
- **AUTO_INCREMENT, sequences, timestamps:** keys generated across two sources can expose errors when switching back and forth.
- **Foreign keys/transaction order:** multi-table changes or schema mappings may leave state unreadable by the old app version.
- **Data types/collations/charsets:** mappings across engines/versions can lose precision or alter comparison semantics; test Unicode/decimal/timezone values.
- **Non-DB side effects:** captured payments, sent emails/SMS, OSS blobs, caches, search indexes, and queue messages **do not roll back** with MySQL.

Without **expand-contract schema migrations** or bidirectional version compatibility, never promise app rollback by merely swapping a connection string. Design multi-phase migrations and test backward compatibility.

### 4.6. Read-Only Diagnostic and Reconciliation Queries

MySQL examples to run only on **authorized databases**; illustrative only—never infer full CDC health from a single query:

~~~sql
-- Inspect active sessions; requires proper privileges.
SHOW FULL PROCESSLIST;

-- Reconcile record counts on an approved table
-- after ensuring consistent snapshot/transaction boundaries.
SELECT COUNT(*) AS order_count FROM orders;

-- Check business watermark on test data;
-- never use MAX(updated_at) as sole proof of completeness.
SELECT MAX(updated_at) AS max_order_update FROM orders;
~~~

Matching row counts **do not prove identical data**: one side could be missing 10 orders and hold 10 different ones. Verify **primary keys, batch hashes/checksums, monetary totals, statuses, reference IDs, foreign-key consistency, and payment-provider reconciliation**. At large scale, stratify sampling on critical slices combined with full comparisons where RPO demands it. Never paste PII/secrets into incident tickets when sharing diffs.

## 5. SMC: Server Rollback Differs from Database Rollback

**Server Migration Center (SMC)** moves OS/servers from physical machines, VMs, or other clouds into ECS images/instances. Per SMC docs (2026), the flow usually runs full migration first, then scheduled incremental syncs creating updated custom images or updating the migration target.

### 5.1. Checklist When Moving Servers from Legacy to ECS

1. **Keep the source server intact** during the rollback window; do not release IPs, licenses, or system disks yet.
2. Run full migration and launch a test ECS image/instance to verify OS boot, services, JVM flags, certificate stores, env vars, cron/agents, and security controls.
3. If using incremental migration, schedule periodic syncs creating point-in-time images. Data created mid-sync may wait until the **next sync cycle**.
4. Before final cutover, stop **writers and services on the source server** and run the **final incremental sync** properly; wait for SMC `Completed` and verify filesystem/app integrity.
5. Launch the target ECS from the final image; check VPC/vSwitch/Security Groups, IPs, routes, ALB health, TLS, external connectivity, and startup behavior.
6. Shift traffic once the new app is Ready while managing any separate DB/queue data plane; SMC is **not** reverse replication for RDS.
7. On rollback, return traffic to the preserved source server, while explicitly reconciling data and side effects **created on the new ECS** per system.

**Important limitation:** SMC incremental migration **does not sync new state backward** from ECS to the source server. Each incremental run from source produces a new image; once you finalize the incremental job, it closes and cannot resume. Docs also note verifying images by launching instances and, where supported, using OOS template `ACS-SMC-CreateAndVerifyInstance` to test boot. `Migration Completed` does not mean every business service is healthy.

### 5.2. IP, DNS, and Identity Changes Post-Migration

- Target public IPs may change; hardcoded IPs, firewall allowlists, and partner callbacks must update or sit behind ALB/DNS.
- Private IPs are assigned within VPC/ENI rules and do not carry over automatically from on-prem; **overlapping CIDRs** over VPN/Express Connect cause routing ambiguity.
- Machine hostnames, instance IDs, hardware-bound licenses, Windows activation, OS agents, and cert trusts must be checked.
- Never copy expired AccessKeys/SSH private keys/secrets from source images assuming safety; attach least-privilege RAM roles on ECS and rotate per policy.
- Keep the old system read-only/maintenance post-cutover so it never causes **split writers** with the new ECS, especially for stateful apps or cron jobs.

### 5.3. Do Not Rashly Delete SMC Intermediate Resources

SMC may spin up temporary pay-as-you-go intermediate instances or `SMC_Temp_Disk`. Per docs, intermediate resources are usually auto-released on success, whereas on **failure**, some resources may linger and keep accruing fees.

When cleaning up costs, distinguish:

- **Intermediate resources truly unused by active tasks** and approved by owners.
- **ECS images/snapshots used for verification/rollback** kept per retention until migration sign-off.
- **Old source servers** prohibited from decommissioning while serving as rollback paths or holding required data/licenses/evidence.

Never run scripts like "delete every ECS named SMC" or wildcard snapshot deletes without checking resource IDs, task statuses, owners, and data.

## 6. Safe Traffic Switching: DNS, GTM, ALB, Sessions, and Stale Connections

### 6.1. DNS Is Not an Instant Global Switch

After changing A/CNAME records to the new ALB/EIP, clients can still hit the old IP because:

- Recursive resolvers, OSes, browsers, or libraries cached the record.
- Not all resolvers obey TTL strictly; some cache longer.
- Open HTTP keep-alive/WebSocket connections, mobile apps, or proxies stay connected.
- Partner systems hardcode IPs or cache endpoints from static config.
- Private DNS zones or internal service discovery differ from public DNS.

Hence **DNS rollback only shifts subsequent DNS lookups and new connections gradually**—it does not instantly block requests from hitting the Alibaba Cloud backend. Both environments need safeguards against **concurrent writes** during transition.

Alibaba Cloud **Global Traffic Manager (GTM)** operates at the DNS layer with health checks/failover, not as a per-request HTTP reverse proxy like ALB. GTM docs stress **no guaranteed global switchover time**, because ISP/resolver caching varies. Rollback designs must never assume "60s TTL means zero traffic hits the new system after 60 seconds."

### 6.2. Routing Layer and Single-Writer Principle

~~~mermaid
flowchart TD
  A[Cutover decision] --> B[Block new writes to old]
  B --> C[Drain active sessions and jobs]
  C --> D[Verify CDC / data watermark]
  D --> E[Activate new writer on Alibaba Cloud]
  E --> F[Update DNS/GTM/ALB routing]
  F --> G[Observe old/new ingress and transactions]
  G --> H{Critical SLI and data OK?}
  H -->|Yes| I[Continue observation window]
  H -->|No| J[Freeze writes on new]
  J --> K[Reverse sync / data reconcile]
  K --> L[Switch back to old writer]
~~~

During cutover:

1. Lower TTL ahead of maintenance **within your DNS provider's rules/limits**, without assuming instant propagation.
2. Prepare old and new endpoints, certificates/ciphers, hostnames, callback allowlists, WAF/SG, health checks, private routes, and LB capacity.
3. For write APIs, enforce a **single writer** at app/DB layers; let the old backend return 503/maintenance/read-only after switching rather than accepting uncontrolled writes.
4. Shift cohorts gradually only if your router supports true **weighted routing** backed by one unified data writer. Otherwise use a full maintenance cutover to avoid split data.
5. Watch ingress logs on **both** environments at least through expected cache/connection lifetimes; never kill the old LB right after editing DNS.
6. On rollback, **freeze target writes, reverse sync, and reconcile** before letting the old app write again. GTM failover only moves routing—it performs zero DB transactions.

### 6.3. Sessions, Cookies, and Tokens

- If sessions live in old app memory, cutover logs users out. Adopt an externalized session store or plan user re-login per UX approval.
- Verify shared cookie domain attributes, JWT signing keys/rotation, CSRF, OAuth redirect URIs, and target TLS certs. Transfer secrets securely without broadening access.
- For sticky sessions and long-lived WebSockets, design draining or reconnection; after rollback, some clients may still hit the new ALB.
- External integrations (payment callbacks, webhooks, SMTP, IdPs) may keep calling pre-registered endpoints; coordinate routing, dedup IDs, and auditing.

## 7. Rolling Back OSS, Files, and Caches

Moving files to **Object Storage Service (OSS)** can use copy/migration tools and delta syncs; however, **reverting DNS to the old file server does not copy back objects newly uploaded to OSS post-cutover**.

### 7.1. Defining Object Semantics

| Data Type | Post-Cutover | What Rollback Must Do |
|---|---|---|
| Immutable images/docs (append-only) | New objects may exist only in OSS. | Use object key/checksum manifests to copy back or offer temporary OSS read fallback. |
| Overwritten files at same key | Newer versions/updates may exist only in OSS. | Pick authoritative source and version; never overwrite with stale copies. |
| Delete operations | Files deleted at target still exist at source. | Define deletion tombstones/manifests; distinguish restore from business rollback. |
| Object metadata | `Content-Type`, ACLs, tags, encryption headers, storage classes can differ. | Compare metadata and access permissions, not just byte checksums. |
| In-flight multipart uploads | Uncompleted parts or objects not yet visible as expected. | Drain uploads, complete/abort per policy; avoid deleting valid objects. |
| Signed URLs/ACLs | Old URLs or OSS signed URLs still circulating. | Control expirations, CORS, bucket policies, CDN caches, and access paths. |

**Recommendation:** before cutover, build a **manifest** with object keys (redacting PII if needed), sizes, verifiable checksums/digests, essential metadata, and last successful transfer. Post-cutover, track **new/modified/deleted objects** separately. On rollback, reconcile those changes before letting the old service write again.

Never assume `ETag` equals content SHA-256 in every case: multipart uploads and encryption modes change ETag meaning. For critical integrity, compute/verify checksums supported by OSS and your app.

### 7.2. Object Storage Does Not Share Transactions with RDS

Suppose every order has an RDS record and an OSS PDF invoice:

1. Target DB saves `invoice_id=INV-001`.
2. OSS saves `invoices/INV-001.pdf`.
3. You roll back RDS to source but forget to copy the file back.
4. The source API returns the invoice record, while the user hits 404 downloading the PDF.

This is **cross-system inconsistency**. Because RDS and OSS lack built-in cross-service atomic transactions, implement:

- A stable operation ID/business key linking record and object.
- Outbox/job logs recording successful side effects and object keys/versions.
- Reconciliation steps before/after cutback; if immediate copy-back is impossible, use a time-bound, secured read fallback with clear ownership.
- Checksum and read-permission tests under both old/new identities; never grant `public-read` just to bypass 403 errors.

### 7.3. Caches and Search Indexes

Redis/caches can rebuild from the source of truth if cache misses are tolerable. However, some systems store sessions, idempotency keys, rate-limit counters, or workflow tokens in Redis; flushing all caches during rollback can cause **duplicate payments**, mass logouts, or lost job states.

Search indexes/analytics can rebuild from the DB after cutback, though recovery time and staleness must be documented. Never treat search indexes as the primary transactional source of truth.

## 8. Rolling Back Event-Driven Workflows and External Side Effects

With ApsaraMQ for RocketMQ, Kafka, EventBridge, Function Compute, or cron jobs, **background tasks can keep executing even after HTTP routing reverts to the old system**.

### 8.1. Distinct State Layers

- **Accepted:** API accepted the request, job unfinished.
- **Committed:** DB transaction or outbox persisted successfully.
- **Published:** event pushed to queue.
- **Consumed:** worker received message; side effect may still be incomplete.
- **Completed externally:** third party charged card, sent email, created shipment or invoice.
- **Acknowledged:** broker received ack; guarantees depend on consumer semantics.

Rollback must account for state at **every layer**. An HTTP 504 does not prove DB rolled back; an acked message does not mean email was not sent; a captured payment cannot be reversed by restoring an old MySQL dump.

### 8.2. Queue Ownership Handoff Rules

1. Identify active consumer groups, group IDs, subscriptions, offsets/checkpoints, and idempotency strategies.
2. Pause producers/consumers in the old environment before cutover; check backlogs/queue TTLs and DLQs.
3. Designate one primary message processor post-cutover. Never let old and new workers compete on events with side effects unless designed for it.
4. Every business event needs a durable `event_id` or idempotency key; consumers must deduplicate within real delivery semantics.
5. On rollback, pause target consumers, record checkpoints, reconcile processed events, and transfer consumer authority back to source.
6. Replay only missing events with rate and side-effect controls; avoid blindly replaying an entire DLQ.

### 8.3. Payments and Irreversible Transactions

Suppose an order was created in target RDS and charged at the payment provider. After rollback, the old DB lacks that order while the provider already recorded the charge. If the old app retries charging, the customer is billed twice.

**Correct handling:**
- Query the payment provider using a **stable idempotency key/transaction ID** for final status.
- Import or reconcile order and payment records into the restored DB without ID collisions.
- If a refund is mandatory, execute **business compensation** with approvals/audits; do not call it a DB rollback.
- Never assume authority to replay sensitive transactions unilaterally; Security and Business/Data owners participate in approval.

## 9. Timeline-Based Rollback Runbooks

### 9.1. T0: Failure Before Traffic Shifts to Target

**Scenario:** SMC image fails to boot, DTS replication lag is high, ALB health checks fail, or app cannot connect to RDS; users are still served by the old system.

1. **NO-GO:** do not touch DNS/ALB.
2. Keep source writer and old queue consumers running.
3. Preserve evidence: task IDs, error codes, logs, source/target timestamps.
4. Fix target errors in lab or staging; rerun backups/delta migrations as appropriate.
5. No "target data rollback" is needed if target never accepted business writes; clean test resources per procedure while protecting required backups.
6. Reschedule maintenance window and inform stakeholders.

**Success:** source service undisturbed, zero duplicate writes, monitoring and backups healthy.

### 9.2. T1: Source Writes Frozen, Target Writes Not Yet Opened

**Scenario:** business is in maintenance, final DTS/SMC stalls, or target smoke tests fail; target RDS has zero user writes.

1. IC declares **abort cutover**.
2. Confirm all source writers remain blocked during verification.
3. With zero new target writes, restore source writers/services to their known-good state; never resume a paused DTS task if it violates the active procedure.
4. Return traffic to source and open writes on one side only; run synthetic/order/payment checks.
5. Record outage length and any test records written at target, ensuring test records never pollute production.
6. Clean up or reset DTS/SMC task states once the source service stabilizes.

**Success:** source is sole writer, zero dropped data, RPO met.

### 9.3. T2: New Traffic Already Wrote to Target RDS/OSS

**Scenario:** user requests completed on Alibaba Cloud, then p99 latency or payment errors breach thresholds.

1. Trigger incident/rollback gate; **freeze target writes first**.
2. Stop business-mutating queue consumers/cron and let in-flight transactions drain cleanly.
3. DBAs verify reverse CDC lag, conflicts, and commit points; Data owners reconcile DB, OSS, queues, and third-party side effects.
4. If reverse sync is safe: wait for stable lag, verify row counts/keysets/financial totals and unprocessed events; only then re-enable write mode on the old service.
5. Revert traffic to source while keeping target in maintenance/read-only so clients caching the new IP **cannot write back into target RDS**.
6. Measure synthetics, 5xx, p95/p99, DB write rates, consumer lag, and payment reconciliation.
7. If reverse sync cannot finish within RTO: IC evaluates **roll-forward** (shed load/fix target) or **degraded mode**; never silently drop data.

**Success:** user-visible service restored, zero order discrepancies, zero double charges, logs and metrics reflect the true writer.

### 9.4. T3: Migration Accepted, Source Not Yet Decommissioned

If issues appear late in the observation window, **do not promise a quick T1-style rollback**. Check whether reverse CDC is still running, whether source schema stayed compatible, whether credentials or callbacks were rotated, plus backup points and RPO. After enough time elapses, favor controlled **fix-forward** if rolling back loses data or costs more than fixing at target.

### 9.5. T4: Source Already Decommissioned

The old infrastructure is no longer an active rollback path. When the target fails, execute **Alibaba Cloud Disaster Recovery/backup restore/runbooks**—never call it "rolling back migration to source" once the source is deleted or unrecoverable. Returning to the old environment would require a full reverse migration/rebuild project with a new RTO and risk assessment.

### 9.6. Rollback vs. Roll-Forward Decision Table

| Condition | Rollback Makes Sense When | Roll-Forward Makes Sense When |
|---|---|---|
| Config/app-only bug | Old version is data-compatible and fast to restore. | Small tested fix exists; data remains valid. |
| Healthy reverse DTS | Lag 0 / within approved RPO, reconciliation tests pass. | Shifting traffic is complex or fix at target is straightforward. |
| Financial transactions at target | IDs/side effects reconciled, zero data loss. | No safe reversal path and fixing at target carries lower risk. |
| Old source lacks security patches | Still isolated and approved for short-term serving. | Old source too exposed or fails compliance. |
| RTO nearly exhausted | Rollback rehearsed with clear proof it finishes in time. | Roll-forward/degraded mode recovers faster with less data loss. |
| Source already decommissioned | Not an option. | Restore DR/roll forward on target or standby. |

Not every incident has a single clear answer. Report **realized RPO, projected data loss, recovery time, and security risk** to authorized decision-makers.

## 10. Legacy Decommissioning: From Observation to Controlled Disposal

**Decommissioning is not a single `delete` command.** An old server might simultaneously act as a fallback DNS target, license server, audit log store, backup target, partner DB client, and migration control host. Deleting machines without inventorying those roles causes delayed outages days later.

### 10.1. Four Phases of Decommissioning

~~~mermaid
flowchart TD
  A[Cutover accepted] --> B[1. Observation / probation]
  B --> C{SLO and data reconciliation pass?}
  C -->|No| B
  C -->|Yes| D[2. Quarantine: block old writes and inbound traffic]
  D --> E{No remaining dependencies and restore/DR OK?}
  E -->|No| F[Keep isolated, fix dependencies]
  F --> E
  E -->|Yes| G[3. Archive / revoke / contract cleanup]
  G --> H{Owner + Security + Data approval?}
  H -->|No| G
  H -->|Yes| I[4. Release / dispose / verify]
  I --> J[Verify billing, audit, and inventory]
~~~

**Phase 1 — Observation window:**
- New system is primary writer and server; source app accepts **zero** writes.
- Monitor both old/new traffic, logs, queue callbacks, cron, reverse DTS, data, latency, and costs.
- Preserve OS images, DB backups/recovery points, source credentials needed for safe restoration, and network paths per runbook.
- Check daily for late-surfacing workloads: monthly reports, payroll batches, email invoices, dashboards, weekly partner calls.
- Base closure on **critical business cycles** and measured reliability—never simply "ran fine for one day."

**Phase 2 — Quarantine / isolation:**
- Disable **legacy apps at the write layer**, block invalid external traffic, and audit DNS/ALB/VPN rules.
- Retain minimal admin and backup/restore paths, isolating via network and RAM. Never block all networking in ways that prevent reading/auditing archived data.
- Monitor connection attempts to old endpoints to uncover forgotten clients; log IP/user-agent or business identifiers per data policy.
- Disable legacy scheduled tasks and queue consumers, confirming zero remaining callbacks/writes; check weekend/month-end jobs.
- Alert on any write attempts against the source DB from identities outside approved migration channels.

**Phase 3 — Archive and revoke:**
- Lock retention, valid snapshots/backups, and **test restoration** in an isolated environment. Save manifests, checksums, and ownership.
- Export configuration records for audit: IaC revisions, topology, firewall/DNS mappings, asset IDs, licenses, runbooks, incident timelines, DTS migration evidence.
- Revoke API keys, temporary IAM/RAM roles, VPN credentials, SSH keys, backup job accounts, and webhook/callback routes **after** new recovery paths are proven.
- Transfer or close contracts/support/licensing/telecom after dependency checks. Never cancel subscriptions or alter KMS keys if archived data still needs decryption.
- Define physical/log data destruction requirements per contract and regulation; obtain destruction certificates when required.

**Phase 4 — Release and verify:**
- Owners sign off on the exact list of releasable resource IDs; file a change ticket with timing, stop conditions, and accountable owner.
- Delete in dependency order—**never** wildcard batch-delete. Delete only verified IDs free of retention/backup locks.
- For VMs or old storage, execute wiping/secure disposal per standard and platform/contract capabilities; for cloud services, use official lifecycle APIs and capture release evidence.
- Remove DNS records, firewall/SG/VPN/peering rules, certificates, secrets, IAM grants, and monitoring rules **after** proving no valid routes depend on them.
- Verify billing, leftover resources, and inventory dashboards post-completion; log deletion/revocation evidence and close the change.

### 10.2. Per-Asset Condition Matrix

| Legacy Asset | Before Disabling | Before Permanent Deletion |
|---|---|---|
| VM/physical server | Zero active requests/sessions/cron; image or backup tested; service owner confirms. | Disks/state no longer sole source; licenses/hardware reclaimed properly. |
| Source database | Old app read-only, reverse CDC finished/intentionally closed, checksums/business state reconciled. | Target RDS backup+PITR drilled, audit retention met, legal hold cleared, data owner signs. |
| File server/object source | No needed uploads/downloads remain, manifests and delta copies verified, old signed URLs/callbacks expired. | Archive holds full metadata/checksums; retention and deletion requests approved. |
| Old DNS/LB | New endpoint healthy; domains, certs, clients/ISPs, and IP allowlists updated. | Zero legitimate queries/traffic within window; emergency path replaced. |
| Queues/brokers | Producers/consumers migrated, backlogs/DLQs cleared, offsets/event IDs archived. | Zero messages left to replay or investigate; audit saved. |
| VPN/Express Connect/CEN routes | No network dependencies or backup/replication still traversing link. | Target network paths, redundancy, logging, and security controls independent of old link. |
| IAM/Secrets | No workloads use old credentials; new break-glass paths tested. | Credentials/roles revoked; audit and key custody preserved for archives. |
| Monitoring/log agents | Target observability complete; required source logs centralized per retention. | Incident evidence and compliance logs protected from unauthorized deletion. |
| Billing/contracts/assets | New costs verified and handed over to owner. | Contractual obligations ended; no orphaned billed resources or unaddressed commitments. |

### 10.3. Proving No Leftover Dependencies with Evidence

A running service does not necessarily have users. Conversely, 24 hours with zero requests **does not prove it can be deleted**—it might run only on the last day of the month.

Combine:

- **Network flows/DNS logs:** are clients still hitting source IPs/domains/ports from VPC/on-prem/partners? Verify log source coverage.
- **Application access logs and traces:** any endpoint traffic or scheduled batch/cron runs? Never log raw secrets/PII.
- **Database users/sessions:** which principals still connect to source, any writes, is DTS role still active?
- **Queue metrics:** producer/consumer groups, oldest message age, DLQ counts, lag, and job schedules.
- **Certificates, callbacks, and integrations:** partner webhooks, SSO redirects, firewall allowlists, ERP, payment callbacks, email gateways.
- **CMDB/IaC and billing:** reconcile resource IDs, tags, and owners; spot VMs/disks/snapshots/network endpoints still accruing charges.
- **Backups and restores:** successful restore drills, encryption keys, and IAM paths verified independent of source.

**Rule:** require **two or more independent verification sources** before deleting any critical asset. If monitoring data is missing, **postpone decommissioning** rather than treating "no logs seen" as "zero dependencies."

## 11. Decommissioning and State Management in IaC

With Terraform/ROS/Ansible or internal IaC, source and target state may live across two repositories or state files. A lingering pipeline running post-cutover could **recreate legacy infrastructure** or destroy new resources by mistake.

### 11.1. Change and State Principles

1. **Inventory state:** map every source/target resource to its Terraform workspace/state, ROS stack, CK infra, or manual management.
2. **Disable old automation at source of truth:** disable legacy CI jobs, deployment schedules, autoscaling, health controllers, and replication jobs once eligible—never delete resources before disabling their controllers.
3. **Plan before destroy:** export IaC plans/changelogs and cross-check resource IDs against CMDB and approvals. For databases/storage, verify deletion protection and retention policies.
4. **Lock apply sessions:** prevent concurrent state edits or console tampering during destruction. Scope permissions by environment/resource in shared accounts.
5. **Never use `terraform state rm` as a cloud deletion tool:** it only removes state tracking; without a plan, resources become **orphaned**, keep billing, and lose owners.
6. **Never run unfiltered `terraform destroy` or ROS stack delete** without inspecting changes and deletion policies; shared networking/services used by target could be wiped.
7. **Close legacy infra via change tickets with an explicit allowlist**, reviewing every resource type and dependency before removal.
8. Post-cleanup, run inventory/billing checks and bring the new platform into baseline governance/backup/security compliance.

### 11.2. Sample Inventory YAML

~~~yaml
# Sample governance manifest, NOT an automated deletion command.
decommission_manifest:
  migration_id: "MIG-2026-SHOP-01"
  stage: "quarantine"
  owner: "platform-sre"
  change_id: "CHG-LAB-2026-1201"
  source_resources:
    - logical_name: "legacy-app-server-01"
      type: "on-prem-vm"
      resource_ref: "<approved-resource-id>"
      last_valid_request_at: "<utc-timestamp>"
      source_writes_disabled: true
      backup_restore_test_passed: true
      dependency_review: "pending"
      disposal_approved: false
    - logical_name: "legacy-mysql"
      type: "database"
      source_writes_disabled: true
      reverse_cdc_required_until: "<approved-utc-date>"
      checksum_reconciliation: "pending"
      legal_retention_review: "pending"
      disposal_approved: false
  required_approvers:
    - "data-owner"
    - "security"
    - "platform"
    - "business-owner"
  postconditions:
    - "no-authorized-legacy-traffic"
    - "target-restore-test-passed"
    - "no-unexpected-billing"
    - "audit-records-retained"
~~~

The manifest intentionally leaves `pending` and `disposal_approved: false` to stress **never executing deletion** before sign-off. Never use a boolean flag editable by any CI runner as sole authorization to delete data.

## 12. Security, Permissions, and Data Post-Migration

### 12.1. Revoking Permissions Without Breaking Recovery Paths

- **RAM:** replace broad migration credentials with least-privilege app RAM roles; separate DTS/SMC log-read rights from task-edit/recovery-point-delete rights.
- **KMS:** inspect keys/ciphertext at source and target; never disable old keys while archives or old encrypted DB backups still depend on them.
- **VPC/network:** close VPN/Express Connect/peering/NAT routes and SG rules only once cross-environment replication, backups, monitoring, and DR no longer need them.
- **DTS accounts:** per docs, migration DB accounts hold read/write privileges; once the reverse window ends, revoke rights or delete identities per service capabilities instead of leaving privileged credentials around.
- **SMC agents:** revoke credentials and remove old agents/credentials once jobs/recovery are done; keep source servers off the public Internet.
- **Secrets/certificates:** rotate credentials migrated from the old environment; update webhook signatures and cert references; never copy private keys loosely.
- **Audit:** retain ActionTrail logs, change tickets, role/policy diffs, and incident-response logs under isolated retention with read-only access as needed.

### 12.2. Compliance and User Data

Decommissioning involves data handling; classify into:

- **Data to retain** for financial, contractual, investigative, warranty, or legal-hold obligations.
- **Data to delete** upon retention expiration or valid data-subject requests.
- **Immutable/backup data** with fixed lifecycles that cannot be purged early; disclose constraints when setting policies rather than promising instant permanent erasure.
- **Data copies** across SLS, OSS, RDS backups, file exports, SIEM, and third parties—not just the primary store.
- **Proof of destruction:** exact asset, approver, tool/method, timestamp, result, and contractual compliance.

Never self-determine local legal rules unilaterally. Legal/data governance teams must define applicable regulations and sign off on retention/disposal.

### 12.3. Preserving Investigation Capability for Late Incidents

If 30 days later an account is found compromised prior to migration, the enterprise still needs timelines from the old system. Never wipe all security logs just because migration closed. Preserve source logs/snapshots with policy-controlled read access, isolated in a separate backup/audit account, while preventing old secrets inside restored images from being reused during analysis.

## 13. Finance: Retiring Source Without Paying Double

During migration, both legacy infrastructure and Alibaba Cloud may bill concurrently. Post-acceptance, leftover old resources often sit idle with zero remaining value.

### 13.1. Overlap Cost Calculation Sample

Suppose over one month (30 days) the enterprise pays:

- Old infrastructure: **$3,000 USD/month**, covering VMs, network, DB, storage, and ops contracts.
- Target Alibaba Cloud: **$2,400 USD/month** per approved architecture.
- Incremental DTS, SMC intermediate resources, network links, replication, backups, dual monitoring: **$300 USD/month** during overlap.

Total overlap cost:

\[
C_{\mathrm{overlap}} = 3{,}000 + 2{,}400 + 300 = 5{,}700\ \mathrm{USD/month}
\]

This is a **simulated example**, not an Alibaba Cloud quote or rate. If retaining the source for 14 days instead of 30, **time-metered legacy costs** may prorate where contracts allow, whereas many licenses, subscriptions, and dedicated circuits carry **fixed term commitments** that do not shrink linearly.

Decommissioning yields more than lower bills: it shrinks the attack surface, stops legacy patching toil, and eliminates misrouting risk. However, never shorten the observation window purely to cut costs if RPO/rollback remains unprotected.

### 13.2. Cost Inventory Checklist

| Component | Post-Migration Check |
|---|---|
| Old ECS/VMs/hosts | Number of hosts actually shut down/released, contracts, and licenses. |
| Cloud disks/snapshots/images | Ownership, retention, backup locks, storage classes, and lingering charges. |
| DTS/SMC | Still-running tasks, auto-renewals, orphaned intermediate resources after failed jobs. |
| VPN/Express Connect/CEN | Which links still serve backups/DR, contracts, and egress. |
| ALB/EIP/NAT/DNS | Unused endpoints, EIP reservation/billing, public DNS. |
| RDS and backups | Whether primary source still bills compute/storage, backup retention, PITR. |
| OSS/archives | Lifecycles, storage classes, object versions, retrievals, replication, and egress. |
| SLS/ARMS/CloudMonitor | Collection from old sources, retention, and stale alerts. |
| External vendors | Payment webhook endpoints, observability SaaS, licenses, certificate renewals. |

On Alibaba Cloud, use **Expenses and Costs**, resource tags, bills/usage details, and Quota Center where available to audit live resources. For on-premises data centers, partner with Finance to reconcile **contracts, power, racks, hardware, bandwidth, and termination notices**—not just cloud invoices.

## 14. Communications During Cutover, Rollback, and Decommissioning

### 14.1. Sample Cutover Status Update

~~~text
Migration: MIG-LAB-01 / order-service
Time (UTC): 2026-12-05 01:20
Phase: PROBATION (Alibaba Cloud active writer)
Traffic: 100% via new ALB, old ingress in maintenance/read-only
Data: DTS forward paused; reverse task Running; current lag 0–2 seconds
Health: checkout success 99.8%, p95 380 ms, 5xx 0.2%
Risks: One partner still calling old URL; under investigation
Next gate: Data and partner check at 01:40 UTC
Rollback condition: failed business journey / data divergence beyond RPO
IC / DBA: platform-oncall / db-oncall
~~~

All numbers are simulated. For unknown items, **write "unverified"** rather than claiming lag=0 or zero data loss. Never put AccessKey Secrets, customer addresses, or card numbers into status updates.

### 14.2. Right Message, Right Audience, Right Time

- **Before cutover:** announce maintenance window, expected impact, on-call roster, and support channels.
- **GO/NO-GO:** IC logs decision, accountable approvers, and evidence of data, backup, and monitoring checks.
- **During cutover:** cadence-based updates stating observed state, actions taken, and next checkpoint.
- **Rollback:** clearly state rollback type (route/app/data), projected RPO, potential missing/duplicate transactions, and reconciliation plan.
- **Post-acceptance:** communicate observation window length and that source remains read-only.
- **Before decommission:** asset owners, security, data/legal, and finance confirm; state clearly that rollback to legacy infra will no longer exist.
- **Post-decommission:** hand over new architecture, DR runbooks, archived records, released asset list, and post-billing-cycle review schedule.

## 15. Lab Exercise: Rehearsing Cutover, Rollback, and Decommissioning

**Lab context:** a Spring Boot ordering app `shop-lab` currently runs on a simulated source VM/MySQL host. Alibaba Cloud targets include ECS/ACK, RDS for MySQL, OSS, and ALB, with DTS running incremental sync in the lab. Learners must prove that switching traffic and rolling back loses zero data and creates zero duplicate transactions, then simulate retiring the old source.

**Safety scope:** use **synthetic data**, an authorized Alibaba Cloud lab account/region, and an approved budget cap. Never alter live production DNS/routes, run destructive SQL, delete servers/DBs owned by others, or hit live payment providers.

### 15.1. Preparing Data and SLO Criteria

Create reconcilable test data:

| Dataset | Pre-Cutover | Added Post-Cutover | Post-Rollback Postcondition |
|---|---:|---:|---|
| `orders` | 10,000 records | 200 records | Restored source holds all 10,200 records with exact IDs/values or approved diff explanation. |
| `order_items` | 24,000 records | 440 records | Zero orphan foreign keys; accurate counts and totals. |
| `payment_events` | 0 real charges | 200 mock events | Each `event_id` produces business effect exactly once. |
| `invoices` in OSS | 500 objects | 20 objects | Source files post-rollback contain the 20 new files or app has an approved valid read path; checksums match. |
| `queue` | 100 pending events | 50 new events | Zero lost events, zero replayed side effects; offsets/IDs reconciled. |

This table is illustrative exercise data and **must never generate real money charges**. Learners must record stable IDs and batch hashes rather than relying solely on `COUNT(*)`.

### 15.2. Rehearsal Timeline

| Simulated Milestone | Activity | Gate |
|---|---|---|
| **T−7 days** | Inventory source/target, network, databases, object manifests, traffic, and owners. | Dependency map and risk register complete. |
| **T−3 days** | Rehearse restore, SMC image, DTS initial sync, and reverse plan in lab. | Restore and rehearsal PASS. |
| **T−1 day** | Freeze schema/deploys, confirm backups and go/no-go docs. | GO approved by business/data/security/IC. |
| **T−30 min** | Run target synthetics, check ALB/ACK/RDS, prepare maintenance. | Dashboards/alerts active. |
| **T0** | Block all source writes, drain queues and transactions. | Source has zero active business writers. |
| **T+5 min** | Wait for stable 0 forward DTS lag, verify snapshots/manifests; pause per runbook. | Data DBA confirms. |
| **T+10 min** | Create/start reverse incremental task while apps remain stopped; verify rights, network, status. | Reverse path ready. |
| **T+15 min** | Switch routing/connections; open target as sole writer. | Synthetics/new orders succeed. |
| **T+25 min** | Inject fault into target app, simulating elevated HTTP 5xx. | IC decides rollback vs. roll-forward. |
| **T+30 min** | Freeze target writes; wait for reverse CDC; reconcile and revert traffic to source. | Zero lost orders among the 200 or 20 invoices. |
| **T+40 min** | Verify rollback and refine runbook. | Source user journeys and payment dedup PASS. |
| **T+N days** | Simulate observation & source quarantine. | Zero valid dependencies remain and recovery tests PASS. |
| **T+M days** | Review decommission manifest; only simulate destructive actions. | Sign-offs and cost verification met. |

Timings are for **structuring the drill**, not promises that DTS/SMC finishes in minutes on real datasets. On large data, measure real bandwidth, CDC throughput, and migration lag to size maintenance windows.

### 15.3. Non-Destructive Connectivity and Data Checks

Illustrative examples for an authorized lab CLI with read rights:

~~~bash
# Verify DNS can return different endpoints across resolvers.
# Replace domain with a lab domain granted by the owner.
nslookup app.example.test

# Check endpoint over HTTP without sending real transactions.
curl --head --max-time 10 https://app.example.test/health

# Compare response code/latency per environment against safe internal URLs.
# Never log Authorization headers or customer bearer tokens.
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} total=%{time_total}\n' \
  --max-time 10 https://app.example.test/ready
~~~

Never use `curl -k` to skip TLS checks and report "healthy"; never run scripts actively altering DNS or deleting resources without approval. For DNS GTM, inspect multiple resolvers and live ingress logs; a single `nslookup` does not prove all clients switched.

### 15.4. Three Incidents to Rehearse

**Case A — Before target writes:** DTS lag stays high and ALB returns 503 before T+15. Learners must declare NO-GO, keep source as writer, avoid creating an unqualified reverse task, and explain why no new-data replay is needed.

**Case B — After target writes:** post-cutover created 200 orders and 20 files before 5xx spiked. Learners freeze target writes, verify reverse CDC catch-up, copy OSS deltas, mark processed messages, and switch back to the old service. Passes when counts/IDs/totals/checksums match with zero duplicate side effects.

**Case C — Late post-observation:** reverse CDC was stopped early, source lacks the new schema, and a month-end job still calls the old endpoint. Learners must recognize **rollback is unsafe**, identify a workaround/roll-forward, update the dependency map, and **refuse to sign off decommission**.

### 15.5. Sample Drill Report

~~~yaml
# Simulated evidence record, NOT a Cloud Migration API config.
migration_drill_result:
  migration_id: "MIG-LAB-SHOP-01"
  environment: "isolated-lab"
  data_sets: ["orders", "order_items", "invoices", "payment_events"]
  initial_source_records: 10000
  target_records_created_after_cutover: 200
  reverse_sync:
    configured: true
    final_lag_seconds: 0
    conflicts_found: 0
  data_checks:
    key_set_match: true
    financial_totals_match: true
    object_checksums_match: true
    duplicate_side_effects: 0
  recovery:
    last_recoverable_point: "<verified-utc-timestamp>"
    measured_rto_minutes: "<measured>"
    realized_rpo_minutes: "<measured>"
    old_system_is_single_writer: true
  decommission:
    source_in_quarantine: true
    backup_restore_test_passed: true
    dependencies_closed: false
    delete_approved: false
  sign_off:
    migration_lead: "<reviewer>"
    data_owner: "<reviewer>"
    security: "<reviewer>"
    business_owner: "<reviewer>"
~~~

`true`/`0` values only illustrate expected outcomes. Submissions must provide corresponding **real evidence**; if reverse CDC failed or data mismatched, mark `FAILED` and block reopening source writes.

### 15.6. Grading Criteria

- **Clear single writer:** at no instant do old and new business apps write simultaneously to two independent DBs.
- **Correct data:** all 200 new orders intact, zero duplicate payment events, OSS delta checksums match post-rollback.
- **Sound go/no-go:** never shift traffic without backups, monitoring, or a verified reverse/rollback path.
- **Proper DTS/SMC use:** distinguishes file/OS image migration from database CDC and reverse data flows.
- **Safe routing:** handles DNS caches, long-lived connections, old endpoints, and active sessions.
- **Adaptability:** when rollback cannot preserve RPO/RTO, pivots to roll-forward/degraded mode and escalates.
- **Decommission gate:** never releases resources while jobs, logs, API callbacks, licenses, backups, or legal holds remain.
- **Operational proof:** includes actual timestamps, request IDs, runbooks, alert histories, cost estimates, and sign-offs.

## 16. Common Mistakes

**"Flipping DNS back to the old IP completes rollback."** False whenever target RDS holds new rows, OSS holds new files, or payments were captured. Traffic rollback is not state rollback.

**"While DTS runs, let apps write to both databases."** Concurrent writes risk conflicts/overwrites under migration/sync semantics. Enforce one primary writer and supported reverse sync with reconciliation.

**"Seeing DTS delay = 0 once means done."** Delay fluctuates, tables may be skipped, or conflicts may occur. Freeze writes, wait for sustained stability, inspect errors, and reconcile critical data.

**"Pause and Stop in DTS are the same."** In certain migration workflows, Stop terminates the task permanently without resume, whereas Pause preserves cutover rollback options. Picking the wrong action can break your planned rollback path.

**"SMC copied the VM, so the database rolls back automatically."** SMC does not sync new transactions from target RDS/OSS back to source. Match the tool to the data layer.

**"Low TTL guarantees every client switches right after TTL."** DNS caches, open connections, and ISP resolvers stagger transitions; GTM does not solve data consistency.

**"Blue/green sending 10% of POSTs is safe."** Writing across two separate primary DBs without one authoritative writer causes split-brain.

**"Having backups means we can restore anytime."** Backups can be at the wrong timestamp, lack KMS keys or permissions, or break old apps after schema shifts; drill with real data and accounts.

**"Source saw zero traffic for 24 hours, so delete it."** Month-end batches, partner callbacks, license servers, and DR paths may still rely on it; size observation windows around business cycles.

**"Decommissioning saves money immediately."** Network contracts, subscriptions, snapshots, backups, monitoring, and transfer fees may keep billing; verify against live bills and contracts.

**"Deleting Terraform state deletes the server."** State removal only deletes tracking; cloud/on-prem resources keep running ownerless. Manage destruction and inventories separately.

**"Migration accepted, so delete old logs."** Destroys forensic timelines, audit trails, and compliance records; enforce retention and legal review first.

## 17. Pre-Project-Closure Checklists

### Before GO

- [ ] Source/target inventory covers accounts, regions, networks, ECS/ACK, DB, OSS, queues, DNS, webhooks, cron, and dependencies.
- [ ] RPO/RTO, maintenance window, ownership, escalation channels, and change ticket approved.
- [ ] Backup/restore tests, rollback rehearsal, and source/target data validation passed.
- [ ] DTS/SMC tasks and engine versions support the migration/restore flow; status, lag, mappings, quotas, and errors checked.
- [ ] Plan exists to **stop writes from all producers**, not just the frontend.
- [ ] Primary writer clearly designated at every phase, with split-brain guards.
- [ ] **Pre-tested** reverse CDC or data replay/reconciliation plan for post-cutover writes.
- [ ] ALB/DNS/GTM, health checks, TLS, callbacks, sessions, IP allowlists, and network paths verified.
- [ ] CloudMonitor/ARMS/SLS, synthetic probes, error/latency SLOs, reconciliation metrics, and no-data alerts active.
- [ ] GO/NO-GO approvals, stop conditions, rollback deadline, and communication plan in place.

### During Cutover/Rollback

- [ ] Source writes frozen and in-flight transactions drained; background writers verified stopped.
- [ ] DTS lag stably low, data reconciled, errors cleared before pausing per procedure.
- [ ] Reverse path verified before target accepts writes whenever rollback is required.
- [ ] Target app readiness and synthetic tests PASS without duplicate side effects.
- [ ] All request routes, queue consumers, callbacks, and sessions have a single active owner at any moment.
- [ ] On rollback, **freeze target writes first**, reverse/reconcile to source before reopening old writes.
- [ ] Rollback decision logs realized RPO/RTO, business compensation if needed, and data-owner sign-off.
- [ ] Incidents log UTC timelines and before/after evidence with sanitized request/trace IDs.

### Before Decommissioning

- [ ] Observation window covered critical business cycles with zero rollback-triggering defects.
- [ ] Source quarantined while retaining admin/backup access per policy.
- [ ] Zero valid writes, sessions, jobs, webhooks, DNS, queues, clients, or dependencies remain on source.
- [ ] Data reconciled; OSS delta/checksums and async events resolved.
- [ ] Target has backups, restore drills, DR plans, security monitoring, and runbooks independent of source.
- [ ] No DTS reverse/SMC jobs still rely on source; all tasks closed intentionally without losing evidence.
- [ ] Retention, legal holds, archive encryption/KMS keys, and audit access approved.
- [ ] IaC plan/resource ID allowlist, owner/security/data/finance approvals, and data-destruction workflow complete.
- [ ] Post-release checks verify billing/contracts, IAM, VPN/DNS/SG, resource inventory, and leftover assets.
- [ ] Officially communicated that **rolling back to legacy infra is no longer a recovery option**; operations transition to Alibaba Cloud DR.

## 18. References

The links below are Alibaba Cloud or technical references directly relevant to cutover, rollback, and source retirement. Before executing in production, verify update dates, regions, engines/versions, DTS/SMC behavior, and permissions.

1. [Alibaba Cloud DTS — Switch workloads](https://www.alibabacloud.com/help/en/dts/use-cases/switch-workloads-to-the-destination-database) (updated 2026-10-12): stopping source writes, pausing original migration, creating reverse incremental migration, and contextual rollback.
2. [Alibaba Cloud DTS — Workload switchover procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1) (updated 2026-06-20): cutover and reverse migration, checking sessions and incremental status.
3. [Alibaba Cloud DTS — Stop a data migration task](https://www.alibabacloud.com/help/en/dts/user-guide/stop-a-data-migration-task) (updated 2026-09-22): Stop/Completed distinction and warning against stopping mid-full-migration.
4. [Alibaba Cloud DTS — Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task): schema/full/incremental migration, switchover, and task types.
5. [Alibaba Cloud DTS — Data migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues) (updated 2026-10-15): source/destination behavior, overwrites when destination receives external writes, and limits.
6. [Alibaba Cloud SMC — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines) (updated 2026-10-28): VM/server migration workflow, prerequisites, and limits.
7. [Alibaba Cloud SMC — Incremental server migration](https://www.alibabacloud.com/help/en/smc/use-cases/migrate-incremental-data-from-a-source-server) (updated 2026-09-20): final incremental migration, images, verification, and cleaning up intermediate resources.
8. [Alibaba Cloud SMC — Migrate servers in batches](https://www.alibabacloud.com/help/en/smc/user-guide/workgroup-migration): workgroups, stopping services, and finalizing incremental data.
9. [Alibaba Cloud DNS — GTM health checks and access policies](https://www.alibabacloud.com/help/en/gtm/tutorial-overview): DNS-based failover, probes, and routing.
10. [Alibaba Cloud DNS — FAQ for Global Traffic Manager](https://www.alibabacloud.com/help/en/dns/frequently-asked-questions-faq): GTM vs. SLB and DNS propagation delay.
11. [Alibaba Cloud DNS — Implement failover in authoritative DNS](https://www.alibabacloud.com/help/en/dns/pubz-how-to-implement-failover-in-cloud-dns): DNS failover rules and TTLs.
12. [Alibaba Cloud Resource Management — Resource Directory overview](https://www.alibabacloud.com/help/en/resource-management/product-overview/what-is-resource-directory): account and permission governance across old/new systems.
13. [Alibaba Cloud ActionTrail — Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): auditing management changes during migration.
14. [Alibaba Cloud Cloud Backup — Product overview](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/what-is-cloud-backup): backups, restores, retention, and data protection.
15. [Alibaba Cloud ALB — Overview](https://www.alibabacloud.com/help/en/slb/application-load-balancer/product-overview/what-is-alb): ALB routing, backend health, and app architecture.
16. [Alibaba Cloud Expenses and Costs — Overview](https://www.alibabacloud.com/help/en/user-center/product-overview/what-is-expenses-and-costs): billing management, overlap costs, and leftover assets.
