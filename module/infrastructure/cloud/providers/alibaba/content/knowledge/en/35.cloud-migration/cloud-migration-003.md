# Planning Migration Waves by Dependency Constraints

> **Chapter:** Migrating Systems to Alibaba Cloud  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — build and operate applications on Alibaba Cloud from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and events; practice designing secure, scalable, observable, and cost-controlled infrastructure.  
> **Scope:** Discover and model dependencies across applications, infrastructure, data, and operations teams; divide work into ordered **migration waves** with capacity and readiness criteria; integrate Server Migration Center (SMC), Data Transmission Service (DTS), Data Online Migration, VPC, VPN/Express Connect, ROS, ECS, OSS, RDS, ACK, monitoring, and cutover/rollback plans. Example schedules, IDs, and thresholds are for learning purposes, not Alibaba Cloud migration schedules or SLAs.

Moving an isolated virtual machine is relatively simple; moving a **running system** is harder because applications connect to other systems. The `orders-api` server may boot on ECS yet fail to create orders because MySQL is still in the data center, firewalls block connectivity, the `auth-api` service sits in an old subnet, or invoice data has not been migrated. If moved out of order, an application may have to run for days over an under-provisioned hybrid link, increasing latency and risk.

A **migration wave** is a set of workloads/resources prepared, migrated, and verified within an execution window with clear ownership boundaries. Wave grouping should not rely solely on VM counts or convenient dates. You must examine the **dependency graph**, latency sensitivity, data ordering, risk level, rollback capability, on-call staffing, and target infrastructure capacity.

## 1. Learning Objectives and Scenario

After this lesson, learners can:

1. Distinguish **migration program**, **migration phase**, **migration wave**, **workload**, **resource**, **dependency group**, and **cutover window**.
2. Collect an inventory with account, region, owner, version, environment, tier, data, and a dependency map from verifiable sources.
3. Model **DEPENDS_ON**, **CALLS**, **READS_FROM**, **WRITES_TO**, **PUBLISHES_TO**, **RESIDES_IN**, **USES_IDENTITY**, and **USES_NETWORK_PATH** relationships and dependency strength.
4. Identify **hard prerequisites**, **soft dependencies**, **co-migration constraints**, **latency constraints**, **data consistency constraints**, **organization/compliance constraints**, and **resource-capacity constraints**.
5. Condense dependency cycles into co-migration groups or compatibility-bridge designs; build a DAG and order migration waves.
6. Tie each wave to hybrid network paths, landing-zone prep, SMC/DTS/OSS plans, owners, go/no-go criteria, and rollback.
7. Estimate data transfer duration, concurrent cutover limits, dual-run costs, and cross-wave risk.
8. Practice building a wave plan for a Java/Spring Boot system with ALB, ECS/ACK, RDS, OSS, Redis, a message queue, and shared identity.

**Running Scenario:** A retail enterprise runs in a data center: reverse proxy, `orders-api` (Java), `catalog-api`, `auth-api`, order MySQL, Redis, object/file storage, report-export batches, and a message broker. They want to migrate to Alibaba Cloud with VPC, ECS/ACK, ApsaraDB RDS, OSS, managed cache/messaging services, and SLS/ARMS monitoring. Operations has only two DBAs, one network engineer, three application engineers, and at most one major production cutover window per weekend. The team must decide **what moves first, what must move together, and when the old data center can be shut down**.

## 2. From Migration Program to Individual Waves

### 2.1. Planning Levels

| Level | Scope | Output |
| --- | --- | --- |
| **Migration program** | Entire application portfolio, environments, budget, and business goals | Strategy, target architecture, governance, multi-month schedule |
| **Phase** | A stage of program execution | Discovery, foundation, pilot, migrations, optimization |
| **Wave** | A group of workloads and shared conditions executed closely together | Wave charter, dependencies, cutover plan, owners, go/no-go |
| **Move group** | Set of constrained components needing joint handling or a compatibility bridge | App + DB or compatible producer + consumer |
| **Task** | Verifiable technical action | Create VPC, run SMC, configure DTS, smoke test |
| **Cutover event** | Shifting traffic serving or primary write authority | DNS/ALB change, DB writer switch, queue producer switch |

**A wave does not mean "move everything overnight."** Preparation tasks like copying terabytes of data, creating ECS replicas, and security checks can start days ahead. **Cutover** is the actual service switch point; it requires its own runbook and go/no-go gates.

Example:

~~~text
Phase 0: Discovery and dependency validation
Phase 1: Landing zone + hybrid connectivity
Wave P : Pilot test application and monitoring tools
Wave 1: Shared identity/config + suitable internal APIs
Wave 2: Catalog service and read-heavy data
Wave 3: Orders domain (DB + application + event handoff)
Wave 4: Batch/reporting, optimization, and source decommissioning
~~~

This is only an illustrative schedule. In any given organization, shared identity may have to stay **hybrid** longer and orders data might preload before all waves. Actual order must derive from the graph, RPO/RTO, and connectivity tests.

### 2.2. Why Splitting Waves by VM Count Is Dangerous

A rule like "20 VMs per wave" ignores that:

- One VM may host a database shared by many applications.
- 20 loosely coupled VMs can move independently, whereas one VM running shared auth has a huge blast radius.
- A low-traffic system making direct calls to 200 APIs/DB objects has complex dependencies.
- An application with a DB, cache, and message broker needs a **data consistency plan**, not just booting VMs.
- Two systems can have a cyclic dependency (A calls B and B calls A), making linear ordering impossible without designing a bridge.
- Bandwidth, RAM permissions, network IPs/CIDRs, business testing, and on-call schedules may cap how many workloads can move in one wave.

**Design conclusion:** Partition by **business capability** and **dependency boundary**, then validate **risk, capacity, and scheduling**.

## 3. Collecting Inventory and Dependency Evidence

### 3.1. What Metadata Does a Workload Need?

| Attribute Group | Minimum Fields | Relevance to Wave Planning |
| --- | --- | --- |
| Identity | `workload_id`, `application`, environment, owner | Accurately identify the workload and accountable owner |
| Runtime | OS, JDK, framework, container/non-container, CPU/RAM/IOPS | Assess whether it can run on ECS/ACK/SAE |
| Network | IP/CIDR, ports, DNS, LB, proxy, ingress/egress, latency | Determine whether hybrid links meet requirements |
| Data | DB engine/version, size, change rate, object/file count, retention | Select DTS, OSS migration, preload window |
| Dependencies | Caller/callee, DB/file/queue, identity, secrets, external endpoints | Create edges and decide co-migration |
| Business | Tier, critical path, peak hours, SLO, compliance | Prioritize waves and pick cutover windows |
| Recovery | RPO, RTO, backup, rollback mechanism, owner approval | Go/no-go conditions and recovery |
| Change constraints | Freeze dates, vendor approvals, licenses, security reviews | Hard/soft schedule constraints |
| Observability | Metrics/traces/logs, synthetic tests, error budgets | Confirm migration success |
| Cost | Baseline, target TCO, network egress, parallel-run duration | Estimate per-wave budget |

**Do not use hostname as the unique key.** Names can collide across dev/prod; one VM can run multiple services. Use a canonical workload ID paired with environment, source account/site, and source VM/resource ID; after migration, store target ECS/ACK/RDS IDs and mappings.

### 3.2. Four Sources for Discovering Relationships

1. **Configuration discovery:** CMDB/service catalog, DNS records, load balancers, firewalls, database endpoints, access-control lists, Kubernetes manifests, Spring Boot configs, and queue subscriptions.
2. **Runtime telemetry:** ARMS/OpenTelemetry traces, network flows, access logs, message broker metrics; inspect real calls across **multiple time windows**.
3. **Cloud resource relationships:** Alibaba Cloud Resource Center/Cloud Config for resources already in the cloud; supplement with VPC/ECS/RDS/ACK/ALB APIs.
4. **Owner confirmation:** month-end batch connections, vendors allowlisting only old IPs, license servers, legacy authentication, or dependencies that have not yet generated traffic.

**No trace ≠ no dependency.** A quarter-end batch, DR job, or rarely triggered consumer may not appear in the last 24 hours. Each edge should carry `source`, `observed_at`, `confidence`, and reviewer.

### 3.3. Sample Inventory

~~~yaml
# Internal example schema; NOT an input for SMC/DTS tools.
program: commerce-to-alibaba
source_site: onprem-hcm
target_region: ap-southeast-1
captured_at: "2026-11-29T03:00:00Z"

workloads:
  - id: identity-core
    owner: platform-security
    tier: critical
    runtime: vm-and-directory
    target: hybrid-identity
    data_gb: 60
    rto_minutes: 60

  - id: catalog-api
    owner: commerce-catalog
    tier: standard
    runtime: spring-boot-java21
    target: ack-deployment
    data_gb: 15
    rto_minutes: 120

  - id: catalog-db
    owner: data-platform
    tier: standard
    runtime: mysql
    target: apsaradb-rds
    data_gb: 120
    change_gb_per_day: 2

  - id: orders-api
    owner: commerce-orders
    tier: critical
    runtime: spring-boot-java21
    target: ack-deployment
    data_gb: 25
    rto_minutes: 45

  - id: orders-db
    owner: data-platform
    tier: critical
    runtime: mysql
    target: apsaradb-rds
    data_gb: 800
    change_gb_per_day: 35

  - id: invoices-files
    owner: commerce-orders
    tier: important
    runtime: filesystem
    target: oss-or-nas-per-app-design
    data_gb: 900
    change_gb_per_day: 12

  - id: reporting-job
    owner: finance-data
    tier: standard
    runtime: vm-batch
    target: ecs-or-ack-cronjob
    data_gb: 20
~~~

Figures are for practicing methodology, not parameters of a real system. For instance, `target_region` must be verified for **service availability, legal/data residency, customer latency, pricing, quotas, and connectivity** before approval.

### 3.4. Dependency Maps Must Have Direction and Semantics

Lesson conventions:

- `A DEPENDS_ON B` means **A requires B to perform its defined function**.
- When **moving A before B**, you must prove A can still reach B over the hybrid path and meet latency/consistency/SLO; otherwise, place a constraint to move B first or simultaneously.
- `A CALLS B` only states that a call occurs; frequency and criticality must be added before scheduling waves.
- `A MANAGED_BY C` or `A OWNED_BY Team` is an administrative relationship and **does not automatically create a runtime constraint**.

Example:

~~~mermaid
flowchart LR
    Portal["web-portal"] --> Auth["identity-core"]
    Portal --> Catalog["catalog-api"]
    Portal --> Orders["orders-api"]
    Catalog --> CDB["catalog-db"]
    Catalog --> Cache["redis-cache"]
    Orders --> ODB["orders-db"]
    Orders --> Files["invoices-files"]
    Orders --> MQ["order-events"]
    MQ --> Worker["invoice-worker"]
    Worker --> Files
    Reports["reporting-job"] --> ODB
    Orders --> Auth
    Worker --> Auth
~~~

To analyze blast radius if `orders-db` fails, traverse `DEPENDS_ON` edges **in reverse** to see `orders-api` and affected business flows. To plan waves, consider both **which direction needs prep first** and hybrid feasibility; you cannot mechanically sort all "databases before applications."

## 4. Classifying Dependency Constraints

### 4.1. Hard, Soft, Co-Migrate, and External Constraints

| Type | Practical Meaning | Example | Wave Planning Action |
| --- | --- | --- | --- |
| **Hard prerequisite** | Mandatory condition completed before cutover | VPC/DNS/RAM/ACL and network path ready before app | Place prep work in foundation wave |
| **Co-migration** | Two components must cut over nearly together | Latency-sensitive app + DB without split read/write support | Put in the same move group/window |
| **Soft dependency** | Has fallback and tolerates hybrid operation | Read-only catalog API with cache, SLO acceptable | Can split waves after testing |
| **Latency constraint** | Cross-site latency breaks performance | 50 DB round trips/request at 20 ms extra → +1 s | Co-locate app–DB or redesign |
| **Consistency constraint** | Cross-service transactions/events/state | Orders DB + invoice metadata + queue events | Preload data, choose writer, reconcile |
| **Network/security constraint** | Routes, firewalls, CIDRs, TLS, secrets, IAM unmet | Cloud app cannot reach on-prem LDAP over VPN | Build hybrid path / federated identity first |
| **Capacity constraint** | Insufficient target or deployment staffing | 2 DBAs, 1 concurrent DB cutover | Cap concurrent waves |
| **Calendar/vendor constraint** | External windows and approvals | No billing changes on accounting close day | Set hard blocked dates |
| **Compliance/data location** | Legal limits, data residency, encryption | Not yet permitted to leave country/region | Block wave until compliant |
| **External dependency** | Third-party system outside team control | Partner API allowlists old IP | Obtain approvals and contracts before cutover |

**A hard dependency does not always mean "B moves before A."** If A can use the old B over a stable hybrid path, then **B only needs to be available on one of the two sides** during the wave. This is a major difference between the runtime graph and the **predecessor task** graph.

### 4.2. Standardized Edge Definition

~~~json
{
  "from": "orders-api",
  "to": "orders-db",
  "relation": "DEPENDS_ON",
  "direction": "caller_to_required_service",
  "criticality": "critical",
  "protocol": "mysql-tls",
  "latency_budget_ms": 15,
  "peak_calls_per_second": 120,
  "cross_site_allowed": false,
  "consistency": "single-writer",
  "evidence": "jdbc-config-plus-trace-review",
  "last_verified_at": "2026-11-29T03:00:00Z",
  "verified_by": "commerce-orders",
  "migration_rule": "same-cutover-group"
}
~~~

This is an **illustrative internal schema**, not an Alibaba Cloud JSON config. `latency_budget_ms` is only an example design target and must be measured from actual traces and SLO requirements.

### 4.3. Three Edge Types to Handle Separately

1. **Runtime dependency:** A calls B, reads/writes DB, uses cache, queue, auth; affects availability and performance across sites.
2. **Control-plane dependency:** A needs VPC, subnet, RAM role, ACK namespace, secrets, certificates, DNS, observability to deploy; prepared earlier, not necessarily cut over together.
3. **Migration-process dependency:** SMC full copy before incremental, DTS precheck before full+incremental, app tests before cutover, backup and exit gates before decommission; these are **runbook tasks**, not necessarily application nodes.

Wave scheduling must model all three layers without conflating them in a single unlabeled `DEPENDS_ON` relation.

## 5. Detecting Cycles and Forming Move Groups

### 5.1. Dependency Cycles Break Linear Ordering

Example:

~~~mermaid
flowchart LR
    A["orders-api"] --> B["pricing-api"]
    B --> C["promotion-api"]
    C --> A
    A --> DB["orders-db"]
    B --> Cache["shared-redis"]
~~~

If you demand "move every dependency before its caller" without allowing hybrid links, the cycle `orders-api → pricing-api → promotion-api → orders-api` cannot be topologically sorted. There are three options:

1. **Co-migrate:** Combine the services into one move group and cut them over in the same window when rollback/traffic routing can be controlled.
2. **Design a compatibility layer:** Proxy/gateway, API versioning, forward/backward-compatible clients, temporary routing, accepting cross-site splits during transition.
3. **Refactor/break the cycle:** Split contracts, use event contracts, or remove shared state; evaluate business impact and possibly defer the wave.

Do not assume every graph cycle forces co-migration: **the real condition** is whether that relationship can run stably over hybrid and what latency/consistency it requires.

### 5.2. Strongly Connected Components (SCC)

In the **graph of inseparable hard dependencies**, a **strongly connected component** is a group of nodes where every node has a dependency path to every other node in the group. Each SCC can be collapsed into a **super-node**; the resulting condensation graph is a **DAG**. From the DAG, waves can be ordered by prerequisites.

Thought process:

1. Filter runtime edges where `cross_site_allowed=false` or owners confirmed they cannot be split.
2. Apply Tarjan's or Kosaraju's algorithm to find SCCs.
3. For a multi-node SCC, evaluate whether a single move group fits within the allowed cutover time/risk budget.
4. If the group is too large, schedule refactor/proxy/cache/contract tasks before the wave; do not force it into the schedule just because an algorithm grouped it.
5. Group valid sets and add prerequisite tasks: network, identity, data staging, monitoring.
6. Run topological ordering on **migration readiness requirements**, not solely on the initial runtime graph.

**Direction warning:** If `A DEPENDS_ON B`, when a design requires **B to finish migrating before A**, convert it to precedence edge `B -> A` in the scheduling graph. Reversing the direction puts the entire wave order backward.

### 5.3. Grouping and Wave Pseudocode

~~~text
input:
    workloads, typed_dependency_edges, nontechnical_constraints
    capacity_by_window, resource_availability, owner_approvals

hard_edges = filter(dependencies,
                    cross_site_not_allowed
                    AND no_approved_bridge)

move_groups = strongly_connected_components(hard_edges)

for each group:
    assess_cutover_atomicity(group)
    if size_or_risk_exceeds_window:
        mark BLOCKED
        create_refactor_or_bridge_tasks

task_graph = build_prerequisite_graph(move_groups,
                                      landing_zone_requirements,
                                      data_prep_and_validation,
                                      security_and_vendor_gates)

ready = groups with all predecessor tasks satisfied

while ready not empty:
    candidates = ready_groups_under_capacity_and_risk_limits()
    choose low_risk / high_readiness / useful_business_value
    schedule one migration wave with preparation and cutover windows
    verify exit gates before releasing successors
    update ready groups and remaining capacities

output:
    waves, owners, blockers, move_groups, cross_wave_hybrid_edges
~~~

This is **design pseudocode**, not runnable commands in SMC/ROS. In real execution, keep the rule: **never auto-mark a task complete just because the previous wave's scheduled date arrived**; release successors only after acceptance evidence is recorded.

## 6. Building the Landing Zone and Hybrid Network Before Workload Waves

Every workload wave requires a minimal target foundation. Moving servers before finishing networking, identity, and monitoring creates hard-to-recover downtime.

### 6.1. Minimum Landing Zone

| Capability | Alibaba Cloud Resources/Config | Pre-Wave Exit Gate |
| --- | --- | --- |
| Account/organization | Resource Directory, RAM, tags, resource groups | Owners, least privilege, and audit verified |
| Network segmentation | VPC, vSwitch, Security Groups, route tables | Non-overlapping CIDRs, valid paths and policies |
| Hybrid connectivity | VPN Gateway/IPsec, Express Connect, CEN if needed | Source–target connectivity, TLS, and throughput/latency tested |
| DNS/certificates | Private/public DNS, TLS certificates, TTL/caching | Bidirectional resolution, cutover/revert plan |
| Compute baseline | ECS/ACK/SAE runtimes per workload | Quotas, images, OS/JDK, AMI-equivalent/custom images |
| Data landing | ApsaraDB RDS/PolarDB/OSS/NAS, encryption | Targets ready, backups, access permissions |
| Identity and secrets | RAM roles, federated identity/LDAP bridge, KMS/secret management | Apps retrieve secrets, roles, and certs properly |
| Observability | SLS, ARMS, CloudMonitor, audit trail | Metrics/logs/traces and alert routing usable |
| Infrastructure as Code | ROS/Terraform templates, Git review | Reproducible network/dependencies, change records |
| Billing & security | Tags, cost centers, budgets, Security Center/WAF as needed | Cost owner, security sign-off, and rollback criteria |

Services/features depend on region and requirements. For hybrid network transitions, Alibaba Cloud docs support **VPN Gateway** over the Internet with IPsec encryption or **Express Connect** over dedicated circuits; specific designs must calculate bandwidth, HA, and fees. Verify **non-overlapping** CIDRs before routing VPC–data center.

### 6.2. Hybrid Testing Is a Gate, Not a Promise

Before cloud apps call on-prem DB/identity, measure at minimum:

- DNS resolution from both sides, forward/reverse if needed, and actual cache TTLs.
- TLS handshake, certificate chain, mutual TLS, Java truststore, and hostname verification.
- L4 port reachability; Security Groups, firewalls, route tables, NAT, proxies, allowlists.
- p50/p95/p99 **round-trip latency** under representative load, packet loss, throughput.
- Link failover or losing one tunnel/circuit, ability to continue serving.
- Integration test results and Spring Boot timeouts/retries/circuit breakers.
- Changed egress source IPs to partners or license services requiring allowlisting.

**Example:** If a request makes 40 round trips to the DB and the new link adds 15 ms/round trip, theoretical RTT alone may increase by about **600 ms** (if calls are sequential). This is a simple estimate, excluding batching, pooling, parallelism, and network overhead; verify with traces. When the p95 SLO is 300 ms, splitting app and DB over hybrid like this is unsuitable.

## 7. Selecting the Migration Strategy per Application

### 7.1. Workload Disposition Options

| Strategy | When Suitable | Impact on Waves |
| --- | --- | --- |
| **Rehost** | Move VM largely as-is to ECS via SMC | Wave grouped by VM + dependent network/runtime; fast execution |
| **Replatform** | Switch self-managed MySQL to RDS or app from VM to ACK/SAE containers | Needs compatibility tests and dedicated data sync/cutover |
| **Refactor/re-architect** | Decouple shared state, reduce coupling, introduce queues, API versioning | May require a prerequisite wave prior to migration |
| **Repurchase/replace** | Move to an equivalent third-party service | Requires contracts/data export/API compatibility |
| **Retire** | Application has no remaining owners/consumers after review | Not migrated; shut down per change/decommission runbook |
| **Retain** | Cannot move yet due to compliance, vendor, or risk | Kept at source with a hybrid dependency budget |
| **Relocate** | Move entire environment/VM estate per supported capabilities | Must evaluate capacity/network and true independence |

The "R" terms are an **architectural decision framework**, not a uniform option menu in every Alibaba Cloud console. Each workload's strategy must be signed off by its owner with rationale.

### 7.2. Choosing the Right Target Platform

- **ECS:** For VM/OS apps needing OS control, suitable for rehost and interim steps. **SMC** helps migrate supported system/data disks; OS, driver, licensing, and agent constraints must be checked.
- **ACK:** Suits containerized workloads with manifests, probes, autoscaling, ACR image registry, config/secrets, and rollout/rollback paths. Moving from VM to ACK is **replatform**, not merely copying disks.
- **SAE:** PaaS option for certain Java/container applications per available features; verify networking, runtime, namespaces, and data sources.
- **ApsaraDB RDS/PolarDB:** Managed databases replacing self-managed ones; check compatibility, schemas, extensions, limits, endpoints, backups, and writer-switch mechanisms. **DTS** usually handles data migration between supported source/target pairs, not replacing schema assessment.
- **OSS:** Object storage for images/invoices/backups; if legacy apps expect POSIX semantics, **do not assume OSS acts like NAS**. Keep NAS/migrate to NAS if filesystem semantics are needed.
- **Managed message/Redis:** Requires client protocol compatibility, message ordering, retries, TTL/evictions, persistence, and semantic differences; application configuration may need edits.

The chosen target drives **inter-wave constraints**: apps must update JDBC URLs, SDK endpoints, cache behavior, authorization, filesystem semantics, and release compatibility.

## 8. Example of Scheduling Migration Waves from a Dependency Graph

### 8.1. Finalizing Groups and Conditions

Assume discovery confirmed:

| Move Group | Components | Pre-Cutover Conditions | Special Limits |
| --- | --- | --- | --- |
| `G0 foundation` | Accounts, VPC, VPN, RAM, DNS, logging | Security/network sign-off | No production traffic shifted |
| `G1 pilot` | Internal app with no sensitive data | G0 + monitoring ready | Used to calibrate SMC/CI/CD |
| `G2 identity bridge` | Auth proxy + secret/certificate trust | G0; verify on-prem auth still reachable | Stays hybrid until final wave |
| `G3 catalog` | `catalog-db` + `catalog-api` + dedicated cache | G0, G2; DTS seed and integration tests | Temporary read-only source fallback supported |
| `G4 orders data` | `orders-db` + invoice data prep | G0, G2; target RDS/OSS, DTS/OSS preload, checksums | Do not switch writer while sync lag is unacceptable |
| `G5 orders runtime` | `orders-api` + event producer/consumer compatibility | G4 ready, G2, synthetic tests | Cutover coordinated with G4 writer switch |
| `G6 reporting` | Reporting batch/jobs, analytics consumers | Compatible orders schema/endpoint | Freeze during financial close |
| `G7 retire` | Old reverse proxy, legacy machines and services | Previous wave exit gates met, sufficient observation | Retain data/backups per retention |

**Key point:** `G4 orders data` starts **preloading** days before `G5`, while the **DB writer switch** may have to happen **inside the same G5 cutover window**. Do not confuse "data migration task started" with "database cut over and safe for the app."

### 8.2. Prerequisite Constraints as a DAG

~~~mermaid
flowchart LR
    F["G0 Foundation"] --> P["G1 Pilot"]
    F --> ID["G2 Identity bridge"]
    ID --> C["G3 Catalog"]
    ID --> D["G4 Orders data preload"]
    D --> O["G5 Orders cutover"]
    ID --> O
    O --> R["G6 Reporting"]
    C --> X["G7 Legacy retirement"]
    R --> X
    P --> O
~~~

This graph is a **task readiness graph**, not the full runtime dependency graph. The arrow `G4 → G5` means seeding/syncing is verified before app cutover—**not** that the source DB can be turned off once G4 finishes.

### 8.3. Sample Wave Schedule

| Wave | Simulated Execution Window | Main Workloads/Tasks | Wave Closure Gate |
| --- | --- | --- | --- |
| **W0 Foundation** | Weeks 1–2 | Landing zone, hybrid connectivity, RAM/DNS/SLS/ARMS, quotas | Network/identity/security tests pass |
| **W1 Pilot** | Week 3 | Rehost an internal app to ECS via SMC | Smoke tests, billing/ops/rollback drill pass |
| **W2 Shared & catalog** | Week 4 | Auth bridge, catalog RDS preload, and app cutover | Catalog SLO, JWT/TLS/DB reads, fallback verified |
| **W3 Orders preparation** | Week 5 | DTS full+incremental `orders-db`, object data preload, schema tests, rehearsal | Data parity, lag, backups, app dry-run pass |
| **W4 Orders cutover** | Week 6, night window | Stop source writes, catch up DTS, switch DB writer and `orders-api`/queue | Order create/read, idempotency, p95/5xx, RPO pass |
| **W5 Reporting** | Week 7 | Batch ETL/reporting, consumers, allowlist updates | Reports and close-period checks accurate |
| **W6 Optimize/retire** | Week 8+ | Cost optimization, monitoring, source decommission per approval | Observation period and decommission gates passed |

Milestones are purely for planning practice and **do not** mandate one wave per week. W3 and W4 can belong to the same organizational wave with a separate pre-seed phase. What matters is binding **the same cutover contract** to orders data and the application.

### 8.4. Cross-Wave Dependency Register to Actively Manage

| Migrated Consumer | Dependency Remaining at Source | Temporary Bridge | Conditions to Measure |
| --- | --- | --- | --- |
| `catalog-api` (cloud) | Legacy identity directory | Auth bridge over VPN/Express Connect | Login latency, TLS, outage failover |
| `orders-api` (cloud) | Legacy partner payment API | Stable egress IP, allowlist, TLS | Timeouts, retries, source IP, audit |
| `reporting-job` (not yet moved) | New cloud RDS | Approved read-only hybrid path | Query latency, bandwidth, data permissions |
| `invoice-worker` (cloud) | Old NAS not fully preloaded | Read-only over hybrid or keep worker at source temporarily | File integrity, paths/ACL, latency |
| Legacy monitoring | Cloud application logs | Suitable SLS export/forwarding | Alert ownership, retention, time sync |

Never leave these edges "hidden" in the plan. Every edge needs a **bridge owner**, expiration date, cost/latency budget, and a bridge-closure task upon decommissioning.

## 9. Mapping Each Move Group to Alibaba Cloud Tools

### 9.1. Server Migration Center (SMC) for Servers

**SMC** handles supported server sources (physical machines, VMs on hypervisors, instances from other clouds) and migrates system/data disks to Alibaba Cloud ECS. Per SMC docs updated Oct 2026, you can run **full migration**, followed by **incremental migration** on a configured sync interval, reducing data transferred during cutover.

Recommended workflow:

1. Survey OS/kernel, boot mode, filesystems, disk IDs, mount layout, drivers, licenses, local users, Java runtime, and endpoints.
2. Prepare RAM, snapshot service, target region, VPC/vSwitch/SG, quotas, and network path from source to SMC/target services.
3. Import the migration source, configure the task and target ECS image or instance per source type and support scope.
4. Run full migration then incremental sync, monitoring errors, snapshot/disk scope, and speed.
5. Build a test environment at the target; test boot, Java services, data, DNS, auth, logs, certificates, and filesystems.
6. During the cutover window, quiesce/drain source writes, finish the final delta per the supported mechanism, verify the target, and shift routing.
7. Retain the source for rollback over a controlled period; decommission only after all consumers move and data is verified.

**Limitation:** Copying a server with SMC while the source stays live **does not mean zero-disruption application migration**. DNS/caches/DB sessions, writer-switch downtime, and OS/app compatibility still require a runbook. SMC does not replace DTS for DB transaction consistency.

SMC is documented as a free service, though ECS, disks, snapshots, public/private networking, or test resources created can still incur charges.

### 9.2. Data Transmission Service (DTS) for Databases

**DTS** supports migrating between published database sources and targets using these task types:

- **Schema migration:** transfers structure, though engine versions, collation/charset, views, triggers, procedures, and compatibility must be checked.
- **Full migration:** transfers existing data; if writes continue without incremental capture, the target misses subsequent changes.
- **Incremental migration:** captures changes from source logs (e.g., MySQL binlogs), syncing post-full-load deltas to shrink disruption.

For a database serving continuous writes, 2026 DTS guidance recommends choosing **schema + full + incremental within a single appropriate task**. Do not create a full-only task and add incremental hours later if you need to preserve changes in between.

| DTS Preflight | What to Confirm |
| --- | --- |
| Compatibility | Source/destination engine, version, table types, PK, DDL, charset, schema |
| Security | RAM/cross-account authorizations, DB accounts, binlog privileges, TLS, whitelists |
| Network | Actual VPN/Express Connect/public connection, routes, firewalls, and peak throughput |
| Source health | CPU/IOPS/connections/transaction log retention during copy and sync |
| Parity | Table row counts, checksums/sample queries, skipped/conflicted records |
| Synchronization lag | Latency during peak hours, not just idle periods |
| Destination writes | Prevent other workloads from writing to objects managed by DTS migration |
| Cutover | Freeze writes, drain jobs, wait catch-up, switch writer, disable/terminate task at the right time |
| Recovery | Backup/PITR, roll-forward/rollback capability, reconciliation once target receives writes |

**Important warning:** A DTS task can overwrite or conflict with target data if another application writes to the same objects. After switching writers, product docs require stopping/releasing the task or revoking DTS write privileges at the right moment; never let an old task auto-resume and affect new production data.

### 9.3. Migrating Objects/Files with OSS, NAS, and Data Online Migration

- **OSS** serves object data like images, PDFs, logs, and archives. Options include `ossutil`, Data Online Migration, and offline transport for massive volumes/low network speed.
- **Data Online Migration** supports many external object storage sources and certain file sources, moving data into Alibaba Cloud OSS. Speed limits can be configured, progress tracked, and metadata/permissions/overwrite policies must be verified.
- **Data Transport** offline migration fits tens of TB to PB when Internet links are constrained; factor in shipping, compliance, security, and data lifecycle.
- **NAS** fits when apps expect filesystem semantics, permissions, and locking/renaming. **Do not** swap a POSIX mount directly to OSS APIs without updating code.

Object preloading workflow:

1. Inventory buckets/paths, object counts, bytes, file sizes, metadata, ACLs, encryption, versioning, and retention/legal hold.
2. Prepare the target OSS bucket, RAM permissions, encryption, region, and network endpoint.
3. Run full copy with appropriate throttling to avoid saturating the source.
4. Repeat delta copies/reconciliation for new/modified files, logging transfer errors.
5. Verify object counts, total bytes, checksums, or sample reads against source metadata.
6. Switch applications to the target with correct SDK endpoints, ACLs/content types, presigned URLs, and path schemes.
7. Retire/delete the source only after app verification, backups, and retention periods.

### 9.4. Tool Mapping by Use Case

| Source/Workload | Suggested Target | Tool/Tactic | Gate |
| --- | --- | --- | --- |
| Legacy Java VM | ECS | SMC full + incremental + test image | Boot, disks, OS/JVM, network, and app pass |
| Container-ready Java | ACK or SAE as needed | CI/CD, ACR, manifests, readiness probes | Rollout, logs, integration, and SLO pass |
| Self-managed MySQL | RDS MySQL | DTS schema/full/incremental if combo supported | Data parity, lag, backups, writer plan |
| Object data | OSS | Data Online Migration/ossutil/offline | Object counts, checksums, metadata, and permissions |
| Shared identity | Hybrid auth bridge/SSO | VPN/Express Connect, certs, federation | Authentication from both sides |
| Queues/events | Suitable managed message service | Versioned contracts, producer/consumer handoff | No lost/duplicated business effects |
| Load balancing | ALB/SLB, DNS | Shadow path, weights/cutover, and drain | Health, TLS, failback path |
| Foundation infra | VPC/RAM/RDS/ACK/OSS | ROS/Terraform and security approvals | Reproducible config with audit |

Tools are **directional guidelines**, not guarantees that every source/engine/version/region is supported. Verify exact product docs before purchasing/creating migration tasks.

## 10. Separating Preload from Cutover

### 10.1. Data Can Copy Early; Write Authority Shifts Only When Ready

~~~mermaid
sequenceDiagram
    participant Source as Source on-prem
    participant Tool as SMC / DTS / OSS task
    participant Target as Alibaba Cloud target
    participant User as App/users
    participant Lead as Wave commander
    Lead->>Tool: Start precheck + full migration
    Source-->>Tool: Initial dataset
    Tool-->>Target: Full load
    User->>Source: Continue requests and writes
    Source-->>Tool: Incremental changes
    Tool-->>Target: Apply deltas
    Lead->>Target: Test target in isolation
    Lead->>Source: Freeze/drain writes in cutover window
    Tool-->>Target: Final catch-up
    Lead->>Target: Data parity + app readiness check
    Lead->>User: Switch writer / ALB / DNS
    User->>Target: Production operations
    Lead->>Target: Observe SLO and close migration task safely
~~~

This is an **orchestration pattern**, not a single shared API across the three tools. Some file objects do not support continuous CDC; delta scans or a write-freeze pause are needed to guarantee parity. The source of truth must be explicitly designated at each point in time.

### 10.2. Write Authority Handoff Table

| Component | Writer Before | Switch Point | Writer After |
| --- | --- | --- | --- |
| `orders-db` | On-prem MySQL | Freeze/drain → DTS catch-up → verify → update JDBC | ApsaraDB RDS |
| `invoice-files` | Old NAS/object store | Manifest parity + freeze file writes | New OSS/NAS |
| `order-events` | Old broker | Drain/stop producers, switch routes/consumers | New broker |
| `orders-api` | Old Java VM | ALB/DNS/ingress switch per approved plan | New ECS/ACK/SAE |
| `identity-core` | Old LDAP | May not switch writer yet | Hybrid auth bridge |

Especially for DBs, **never enable dual writers** without verified multi-master, conflict-resolution, and reconciliation mechanisms. A wave may run workloads in both locations, but only one primary write source per data domain if required by the business contract.

### 10.3. Connection Draining and DNS

- Lowering DNS TTL before cutover only helps partially; client/JVM DNS caches and connection pools can retain old endpoints.
- With ALB/SLB, check listeners/target groups, session affinity, connection draining, long-lived requests, and health checks.
- Freezing writes must include background jobs, consumers, cron tasks, and third-party integrations, not just web requests.
- When changing JDBC URLs, confirm TLS truststores, DB users, connection pools, retries/idempotency, and timeouts.
- Partner services allowlisting IPs must approve new egress IPs **before cutover**, as well as the failback path.

## 11. Wave Charter and Operational Roles

### 11.1. Sample Internal Wave Charter

~~~yaml
# Self-designed wave management schema, NOT SMC/DTS/ROS YAML.
wave_id: W4-orders-cutover
program: commerce-to-alibaba
status: planned
target_region: ap-southeast-1
cutover_window:
  starts_at: "2026-12-12T16:00:00Z"
  ends_at: "2026-12-12T19:00:00Z"
  timezone: "UTC"
change_ticket: CHG-EXAMPLE-104

scope:
  groups: [G4-orders-data, G5-orders-runtime]
  workloads: [orders-api, orders-db, invoice-files, order-events]
  excluded: [reporting-job, legacy-identity-directory]

prerequisites:
  - network-hybrid-validated
  - identity-bridge-validated
  - dts-full-and-incremental-running
  - invoice-data-preload-verified
  - backup-pitr-and-restore-drill-passed

constraints:
  db_writers_max: 1
  maximum_data_loss_seconds: 60
  maximum_business_downtime_minutes: 45
  concurrent_db_cutovers: 1
  cutover_owner: platform-lead

sequence:
  - freeze-orders-writes
  - drain-jobs-and-event-producers
  - wait-dts-catchup
  - verify-data-parity
  - switch-database-writer-and-secrets
  - redirect-application-and-event-contract
  - switch-alb-dns
  - run-business-smoke-tests

exit_gates:
  - no-double-writers
  - db-and-files-parity-accepted
  - orders-create-read-invoice-passed
  - p95-and-5xx-within-slo
  - security-and-operations-approval

owners:
  dba: data-platform
  application: commerce-orders
  networking: platform-network
  security: platform-security
  business: commerce-operations
rollback_plan_ref: INTERNAL_ROLLBACK_RUNBOOK
evidence_ref: INTERNAL_WAVE_REPORT
~~~

`2026-12-12T16:00:00Z` corresponds to **23:00 on Dec 12 in Vietnam (UTC+7)** or **00:00 on Dec 13 in UTC+8**. Always state timezones clearly when announcing on-call shifts to avoid mixing up nights across date boundaries.

### 11.2. RACI and Human Dependencies

| Role | Before Wave | During Cutover | After Wave |
| --- | --- | --- | --- |
| Wave commander | Finalize scope, lead go/no-go | Coordinate each step, pause/rollback decision | Sign report, track incidents |
| Network owner | VPC, VPN, Express Connect, SG, DNS | Route/ALB/DNS cutover/failback | Monitor remaining hybrid paths |
| DBA/data owner | DTS, PITR, parity, schema compatibility | Freeze writer, catch-up, switch RDS | Verify counts/lag/constraints |
| App owner | Java configs, releases, dependency review | Switch runtime/traffic, smoke tests | Monitor business/errors/latency |
| Security | IAM/RAM, TLS, audit, data location | Review changes/exposure | Retention and compliance proof |
| Business approver | Accept RPO/RTO and window | Decide proceed or no-go | Sign business acceptance |
| FinOps/operations | Estimate dual-run costs | Track billing/network usage | Cleanup, cost optimization |

Do not schedule two production cutovers consuming the entire DBA/network team in the same window. Retain capacity for unplanned incidents instead of allocating 100% of on-call staff on paper.

## 12. Wave Go/No-Go, Acceptance, and Rollback

### 12.1. Entry Gates

Before production cutover, verify:

1. Dependency graph and asset inventory confirmed by owners, including under-observed edges.
2. Hybrid network passes real DNS/TLS/latency/throughput tests, not just ping.
3. Target VPC/SG/RAM/KMS, quotas, backups/PITR, monitoring, and DR ready.
4. SMC/DTS/OSS migration tasks at required state, data parity and lag within thresholds.
5. Contracts, schemas, Java runtime, images/libraries, certificates, and secret versions aligned.
6. Plan in place to **freeze writes, switch writers, and prevent split-brain**.
7. Smoke/integration tests, business acceptance tests, and rehearsals have evidence.
8. Correct staff and shift hours; business owner, security, and vendor approvals obtained.
9. No conflicts with release freezes, financial closing, campaigns, or major incidents.
10. RTO/RPO, rollback, point-of-no-simple-return, and communication plan accepted.

### 12.2. Cutover Runbook

~~~text
[ ] Confirm timestamps in UTC and local time, full staffing present
[ ] Record change ticket, wave ID, target IDs, and current health
[ ] Freeze config changes outside wave scope
[ ] Drain web requests, jobs, queue producers/consumers as planned
[ ] Freeze database/file writes at source
[ ] Verify DTS lag == 0 or within threshold and data consistent
[ ] Verify OSS/NAS delta copy, checksums/metadata
[ ] Switch primary writer/DB endpoints and applications
[ ] Update ALB/DNS/ingress routes or traffic weights
[ ] Smoke test login, browse, order create/read, invoices, events
[ ] Check p95, 5xx, DB pools, queue lag, auth errors, logs
[ ] Record accept / hold / rollback decision and approver
[ ] Maintain observation window and source retention per policy
~~~

### 12.3. Exit Gates

| Layer | Acceptance Evidence | If Failed |
| --- | --- | --- |
| Compute/network | ECS/ACK Ready, healthy routes/DNS/ALB, valid TLS | Hold wave, investigate/shift traffic down |
| Database/data | RDS schema, counts, checkpoints, backups, no double writer | Do not declare complete; follow data runbook |
| Files/events | OSS/NAS integrity, queue replay/idempotency | Reconcile before opening full traffic |
| Application | Spring Boot health + order/invoice/payment sandbox | Fail business gate, halt rollout |
| SLO | 5xx, p95/p99, availability, and queue delay within thresholds | Rollback or roll-forward per decision |
| Security | RAM/SG, secrets, KMS, audit/data residency pass | Do not sign production acceptance |
| Operations | Monitoring, alert routing, owners/runbooks updated | Keep wave in observation |
| Budget | Temporary resources, data transfer, dual-run under cap | File exception/approved adjustment |
| Business | Business owner confirms transactions | Do not decommission source |

### 12.4. Point of No Simple Rollback

Before the destination accepts writes, returning traffic to the source can be relatively simple if the source remains the writer and no in-flight changes occurred. **Once the target receives new transactions**, flipping DNS back to an out-of-sync source will lose or split transactions.

Therefore explicitly state:

- **Before writer switch:** abort wave, app continues using source; inspect running jobs/requests.
- **After writer switch but before writes:** can fail back after confirming source is still valid with zero new transactions.
- **After target writes:** requires supported reverse data migration, business reconciliation/compensation, or **rolling forward at the target**. Never reflexively enable two writers.
- **No feasible data rollback within RTO:** this is a hard risk; redesign or restrict cutover until a mitigation exists.

SMC/DTS do not automatically turn a one-way migration into a safe rollback option for every source.

## 13. Estimating Time, Resources, and Budget

### 13.1. Critical Path and Concurrency

~~~text
wave_duration =
    preparation + prerequisite_tasks + migration_execution
  + verification + cutover + observation

critical_path = longest path through precedence-dependent tasks
~~~

Many preload/testing tasks can run in parallel, but **DB cutovers** may be constrained by 2 DBAs where each cutover needs 2 people. Thus, even if multiple databases finish preloading, the plan may allow only **1 concurrent DB cutover**. This is a capacity constraint, not a runtime dependency.

### 13.2. Estimating Data Transfer

Example: 500 GB of data over a link with **100 Mb/s actual throughput**:

~~~text
500 GB * 8 = 4,000 Gb
100 Mb/s = 0.1 Gb/s
4,000 Gb / 0.1 Gb/s = 40,000 seconds ≈ 11.1 hours
~~~

This is a **decimal-unit theoretical bound** assuming a steady 100 Mb/s, excluding source read speed, target write capacity, encryption, packet overhead, throttling, metadata, retries, file counts, and DB constraints. Data copy can take days in practice. With an incremental daily change rate of 35 GB/day, real throughput must exceed peak data generation so the backlog shrinks before cutover.

### 13.3. Scoring Candidates While Respecting Hard Constraints

| Criterion (1–5 scale) | High Score Means | Illustrative Weight |
| --- | --- | ---: |
| Business value | High value when migrated | 20% |
| Technical readiness | IaC, runtime, tests, owners ready | 20% |
| Dependency simplicity | Few dependencies or approved bridge | 20% |
| Risk/rollback safety | Small blast radius, tested failback | 20% |
| Data readiness | Full copy/lag/parity met | 10% |
| Team/window availability | Sufficient staffing and window | 10% |

~~~text
score = 0.20*value + 0.20*readiness + 0.20*simplicity
      + 0.20*safety + 0.10*data + 0.10*capacity
~~~

**Filter hard blockers before ranking scores.** An app scoring 4.8/5 still cannot migrate if legal data-processing authorization is missing, RDS lacks PITR, or a vendor has not allowlisted the IP.

### 13.4. Hybrid-Phase TCO

~~~text
wave_migration_cost =
    target_compute_storage_and_licenses
  + source_parallel_run_cost
  + transfer_and_migration_task_cost
  + VPN_ExpressConnect_or_CEN_cost
  + backup_restore_test_cost
  + observability_and_security_cost
  + contingency
~~~

This is an **internal cost model**, not an Alibaba Cloud price list. Evaluate ECS/RDS/NAS/OSS fees, data transfer, SMC-created ECS instances, DTS instance/traffic, VPC connectivity, snapshots, and test environments. Apply owner/cost-center/wave tags where supported and inspect bills; never cut bridges before all consumers have moved.

## 14. Governance, Security, and Data Residency

- **Data residency and legal:** Target Region, personal data, encryption, partner rules, and cross-border transfer must be approved before copying.
- **IAM/RAM/STS:** Task-scoped service roles separating operator, approver, backup, rollback, and billing. Never put AccessKeys in runbooks, Git, or logs.
- **KMS/secrets:** Check target keys, TLS certs, Spring Boot configs, DB credentials, secret rotation, and decrypt permissions in DR.
- **Network:** Non-overlapping CIDRs, least-privilege Security Groups, valid routes, private endpoints when possible; avoid opening public DBs just to rush migration.
- **Audit/monitoring:** ActionTrail, SLS/ARMS/CloudMonitor, event logs, migration task IDs, target resource IDs, approval records.
- **Vendor dependencies:** License servers, egress allowlists, partner APIs, SSL/TLS trust, data-processing agreements.
- **Shared services:** Auth, DNS, logging, and corporate proxies must not be shut off while legacy consumers remain; keep bridges with an owner and review date.
- **Data protection:** Backup/PITR and restore drills must be ready before writer cutover; never treat a full copy as a sufficient backup.

## 15. Monitoring Each Wave with Real Telemetry

| Layer | Signals to Track |
| --- | --- |
| Migration engine | SMC/DTS/OSS task status, full progress, incremental lag, retries, error events |
| Network | VPN/Express Connect RTT, packet loss, bandwidth, routes, connection resets |
| Compute | ECS/ACK Ready, CPU, memory, IOPS, container restarts, autoscaling |
| Database | RDS connections, latency, binlog lag, locks, errors, backup/PITR |
| Application | Java/Spring logs, traces, HTTP 5xx, p95/p99, thread/connection pools |
| Business | Order creation, cart views, invoice generation, payment sandbox, invoice/report parity |
| Identity | Auth failures, SSO sessions, secret/cert validity, permissions |
| Cost | Dual-run, egress, DTS, storage, test infrastructure, cleanup backlog |

**Never rely solely on a health endpoint to declare success.** A `/actuator/health` returning 200 can still hide broken order events, unreachable invoices, or a nightly cron job unable to reach the database.

A release/wave marker should carry: `wave_id`, `change_ticket`, `source_target_id_map`, `timestamp`, `writer_switch_time`, `data_cutoff`, `release_id`, `rollback_decision`. Never place arbitrary user IDs or request IDs into high-cardinality metric labels.

## 16. Common Failures and Runbooks

| Symptom | Missed Dependency | Response |
| --- | --- | --- |
| ECS boots but login fails | Identity bridge, DNS, trust/certs | Hold, inspect LDAP/SSO/TLS |
| Java app is much slower | DB in different site, excessive round-trips | Trace/RTT, co-locate or optimize bridge |
| DTS full done but new orders missing | Incremental not enabled in same task | Do not switch writer; fix migration plan |
| RDS schema mismatch | Differing engine/collation/DDL/SQL mode | Compatibility tests, migration and restore plan |
| Consumer keeps reading old queue | Missing producer/consumer handoff | Pause/reconcile, idempotent replay |
| OSS file count matches but reads fail | Wrong ACL/KMS/metadata/path semantics | Check checksums, permissions, SDK endpoints |
| Partner returns 403 after IP change | Egress allowlist unapproved | Keep valid path temporarily, get vendor approval |
| Some clients still hit source | DNS TTL/cache/connection pinning | Inspect both sites' logs, drain and maintain compatibility |
| SMC target missing disk/won't boot | Missing disk/OS/driver compatibility | Check snapshots/images and preflight |
| Reporting fails after VPN cut | Unclosed cross-wave dependency | Restore bridge, update graph |
| Wave exceeds budget | Dual-run, DTS, traffic, NAT/ALB | Cost review, cleanup and exception |
| DNS failback after target writes | Missing reverse data plan | Do not blind-rollback; reconcile or roll-forward |

**Runbook when go/no-go is blocked:** Log blocker and owner, keep source serving, continue incremental sync if safe, fix prerequisites, re-verify data freshness, and reschedule the window with clear communication. Never turn a dashboard green by skipping checks.

**Runbook during cutover outage:** Pause further changes, lock down the current writer, check whether the `point-of-no-simple-return` was crossed, isolate network/data/app layers, decide on data-preserving rollback or roll-forward, confirm via business smoke tests/SLOs, log incident/postmortem, and update the dependency graph.

## 17. Lab Exercise: Planning Migration Waves for a Java System

### 17.1. Problem Statement

Plan the migration of 10 simulated components from a data center to Alibaba Cloud:

| ID | Workload | Dependencies | Constraints |
| --- | --- | --- | --- |
| A | `identity-core` | Legacy LDAP/directory | Maintain hybrid for both cloud and on-prem |
| B | `web-portal` | A, C, D, J | Max downtime 30 minutes |
| C | `catalog-api` | E, A | Temporary hybrid cache/read-only allowed |
| D | `orders-api` | F, G, H, A | Critical; cross-site DB forbidden in prod |
| E | `catalog-db` | Network/data prerequisites | Can preload early |
| F | `orders-db` | DTS full+incremental, 800 GB | Strict RPO, DBA approval |
| G | `invoice-files` | DB metadata and app | 900 GB, verify checksums/ACLs |
| H | `order-events` | Producer/consumer | Zero duplicate business effects |
| I | `reporting-job` | F, auth | Do not migrate on accounting close day |
| J | `payment-adapter` | External partner allowlist | Needs vendor approval and TLS |

Staffing assumptions: 2 DBAs, 1 network engineer, 3 app engineers, 1 security reviewer. One production cutover maxes out at 3 hours. VPN or Express Connect can be provisioned, but latency and throughput must be tested first.

### 17.2. Tasks

1. Design an **inventory** with workload ID, owner, target runtime, region, data size, criticality, and source/target IDs.
2. Draw a directed `A DEPENDS_ON B` graph; label hard/soft/external, evidence, and latency/consistency budgets.
3. Separate the runtime graph from the prerequisite task graph; ensure landing zone/network/identity act as hard gates before app cutovers.
4. Detect SCCs or co-migration groups; explain why `orders-api` and the `orders-db` writer share a cutover window despite early DB preloading.
5. Select one pilot, at least three production waves, and one retirement wave, including simulated dates, owners, and concurrency limits.
6. Select SMC/DTS/Data Online Migration/ROS/ACK/ECS per workload, stating key tool limitations.
7. Write a wave charter YAML, entry/exit gates, cutover checklist, and rollback plan.
8. Estimate 500 GB over 100 Mb/s, explaining why theoretical math differs from reality.
9. Evaluate `reporting-job` staying at source after RDS migrates: what bridge is needed and when can it close?
10. Simulate the vendor not yet approving the new IP; decide whether it is a hard blocker or has a valid compatibility option.
11. Design a dashboard for DTS/SMC/OSS progress, DB lag, p95/5xx, order business tests, hybrid RTT, and cost.
12. Simulate target receiving new writes followed by DNS rollback to source; describe data-loss risks and remediation.
13. Define conditions to delete old VMs/DBs/NAS and terminate the VPN/CEN bridge, with retention/backup approvals.

### 17.3. Plan Verification Matrix

| Test | Scenario | Required Result |
| --- | --- | --- |
| T01 | C depends on A but hybrid meets SLO | Do not force co-migration when bridge has evidence |
| T02 | D calls F and cross-site is forbidden | F writer cutover and D share the same window |
| T03 | DTS lag still exceeds RPO | Hold wave, do not flip writer |
| T04 | J lacks vendor allowlist | Do not cut over J/B without a valid path |
| T05 | SMC VM fails to boot | Do not treat full task completed as workload ready |
| T06 | OSS object count matches, ACL wrong | Do not close data wave |
| T07 | SCC too big for 3-hour window | Refactor/compatibility task before execution |
| T08 | 2 DB cutovers each require 2 DBAs | Only 1 DB cutover at a time |
| T09 | I still calls new RDS from on-prem | Retain hybrid bridge, test queries |
| T10 | Target has new orders, DNS rolled back | Prevent split-brain; reconciliation/roll-forward |
| T11 | Business checkout fails while health is green | Fail exit gate |
| T12 | Source still has consumers | Do not decommission or cut link |
| T13 | Region violates data residency | Hard blocked regardless of high score |
| T14 | Wave cost exceeds cap | Requires owner/approval/justified fix |
| T15 | Cutover clocks in UTC+7 and UTC+8 | Single canonical timeline with explicit offsets |

### 17.4. Acceptance Criteria

- Inventory/graph includes **dependency direction, confidence, and evidence sources**, including under-observed dependencies.
- After resolving SCCs/bridges, produces a valid **prerequisite DAG** and correctly directed topological wave order.
- Each wave defines scope, move groups, owners, schedule, hard constraints, hybrid edges, budget, and entry/exit gates.
- Preload/incremental/data parity plan separated from cutover, preventing dual writers.
- Includes pilot and rehearsals, business smoke tests, p95/error budgets, and monitoring.
- Rollback **distinguishes before vs. after target receives new data** and names approvers.
- Includes capacity leveling for DBA/network/team instead of stacking all production work in one hour.
- Includes a cross-wave dependency table and criteria for shutting down bridges/decommissioning sources.
- Verifies compliance/RAM/TLS/KMS, data residency, and tool/version limits.

## 18. Mistakes to Avoid

1. Grouping waves by VM count instead of business dependencies.
2. Treating every runtime edge as a hard migration precedence without checking hybrid feasibility.
3. Seeing zero traces and concluding zero dependencies.
4. Reversing `DEPENDS_ON` direction when building the task graph.
5. Ignoring dependency cycles/SCCs and forcing a linear schedule.
6. Cramming an oversized SCC into an insufficient cutover window.
7. Moving Java apps before databases without measuring cross-site latency.
8. Cutting shared identity/VPN while data center consumers still exist.
9. Using SMC instead of database-aware backups/DTS for transactional data.
10. Running DTS full-only while the source keeps accepting writes.
11. Letting apps write to two DBs simultaneously without conflict design.
12. Equating copy completion with row/checksum parity.
13. Using OSS like NAS without updating filesystem semantics.
14. Forgetting vendor IP allowlists/TLS/secret rotation.
15. Scheduling solely by copy duration, omitting testing/approvals/cutover.
16. Lacking RPO/RTO, backup restore drills, and go/no-go gates.
17. Failing to budget dual-run/transfer/cross-region traffic.
18. Cutting bridges too early to save money.
19. Rolling back DNS when the target already has new data without reversing the data.
20. Signing acceptance from health endpoints alone without checking business flows.
21. Failing to version the dependency graph and wave charter.
22. Not verifying quotas, regions, data residency, and engine compatibility.
23. Deleting sources early without observation/backup/retention approval.
24. Using high scores to override legal or security hard blockers.

## 19. Alibaba Cloud References

Links to verify against **region, engine version, account, quota, and current date** before implementation:

- [SMC — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines): server sources, full/incremental migration, and workflow.
- [SMC — Incremental server migration](https://www.alibabacloud.com/help/en/smc/use-cases/migrate-incremental-data-from-a-source-server): migration with delta synchronization.
- [SMC — Quick start](https://www.alibabacloud.com/help/en/smc/user-guide/quick-start): source setup, permissions, ECS/snapshots.
- [DTS — What is DTS](https://www.alibabacloud.com/help/en/dts/product-overview/what-is-dts): data migration, full/incremental, and sync.
- [DTS — Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios): engine compatibility and migration types.
- [DTS — Configure migration](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-migration-task): prechecks, schema/full/incremental, destination-write warnings.
- [DTS — Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task): switchover and closing tasks.
- [DTS — Migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues): destination writes, conflicts, lag, and troubleshooting.
- [VPC — Connect to a data center or another cloud](https://www.alibabacloud.com/help/en/vpc/connect-vpc-to-local-idc-office-terminal-other-cloud): VPN/Express Connect and hybrid networking.
- [VPC — Network planning](https://www.alibabacloud.com/help/en/vpc/vpc-network-planning): CIDR planning, connectivity, VPC/CEN.
- [VPN Gateway — Connect data center to VPC](https://www.alibabacloud.com/help/en/dts/connect-a-data-center-to-a-vpc-using-ipsec-vpn): IPsec path and DTS path.
- [OSS — Data migration overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-migration-overview): ossutil, online/offline migration.
- [Data Online Migration — Implementation](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/migrate-data-to-oss): paths, permissions, overwrite, and throttling.
- [Data Transport — Offline migration FAQ](https://www.alibabacloud.com/help/en/data-transport/support/faq-about-data-migration): large datasets and bandwidth limits.
